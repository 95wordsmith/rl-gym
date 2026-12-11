"""Application factory: wiring, middleware, error mapping, routers."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from rlgym_envruntime import (
    EpisodeConfigError,
    EpisodeStateError,
    GymNotFound,
    InstanceNotFound,
    SnapshotNotFound,
    SqlGuardError,
    UntrustedPackageError,
)
from rlgym_envruntime.sandboxed import SandboxError
from rlgym_platform.bootstrap import bootstrap
from rlgym_platform.config import Settings, get_settings
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import DomainError, RateLimited, Unauthorized
from rlgym_platform.logging_setup import configure_logging, request_id_var
from rlgym_platform.platform_mgmt import settings as platform_settings
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

from .middleware import BodyLimitMiddleware, RequestContextMiddleware

logger = logging.getLogger("rlgym.api")

API_PREFIX = "/api"
DEFAULT_BODY_LIMIT = 4 * 1024 * 1024
#: Slack on top of an upload limit for the multipart envelope and the form fields next to the file.
_MULTIPART_OVERHEAD = 256 * 1024

DESCRIPTION = """
HTTP API of the RL environment platform: gyms, tools, databases, models, tasks, runs, rollouts,
analytics and exports. Authenticate with the session cookie set by `POST /api/auth/login`, or with an
API key: `Authorization: Bearer rlg_…` (or `X-API-Key`). Errors use one envelope:
`{"error": {"code", "message", "details", "request_id"}}`.
"""


def error_response(status: int, code: str, message: str, details: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "details": details or {}, "request_id": request_id_var.get()}}
    return JSONResponse(body, status_code=status, headers=headers)


def _field_errors(errors: list[Any]) -> list[dict[str, str]]:
    return [{"path": ".".join(str(part) for part in error.get("loc", ())), "message": str(error.get("msg", "invalid value"))} for error in errors]


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_request: Request, exc: DomainError) -> JSONResponse:
        headers: dict[str, str] = {}
        if isinstance(exc, RateLimited):
            headers["Retry-After"] = str(exc.details.get("retry_after_seconds", 60))
        if isinstance(exc, Unauthorized):
            headers["WWW-Authenticate"] = "Bearer"
        return error_response(exc.status_code, exc.code, exc.message, exc.details, headers or None)

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = _field_errors(list(exc.errors()))
        summary = "; ".join(f"{item['path']}: {item['message']}" for item in fields[:3])
        return error_response(422, "VALIDATION_ERROR", f"The request is not valid ({summary})." if summary else "The request is not valid.", {"fields": fields})

    @app.exception_handler(ValidationError)
    async def _model_validation(_request: Request, exc: ValidationError) -> JSONResponse:
        fields = _field_errors(list(exc.errors(include_url=False, include_input=False)))
        return error_response(422, "VALIDATION_ERROR", "The submitted data is not valid.", {"fields": fields})

    @app.exception_handler(StarletteHTTPException)
    async def _http(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        codes = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 413: "PAYLOAD_TOO_LARGE", 429: "RATE_LIMITED"}
        return error_response(exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"), str(exc.detail), headers=dict(exc.headers) if exc.headers else None)

    # ---- safety net for engine errors a service did not translate
    @app.exception_handler(EpisodeStateError)
    async def _episode_state(_request: Request, exc: EpisodeStateError) -> JSONResponse:
        return error_response(409, exc.code, str(exc))

    @app.exception_handler(EpisodeConfigError)
    async def _episode_config(_request: Request, exc: EpisodeConfigError) -> JSONResponse:
        return error_response(422, "EPISODE_CONFIG_ERROR", str(exc))

    @app.exception_handler(SqlGuardError)
    async def _sql_guard(_request: Request, exc: SqlGuardError) -> JSONResponse:
        return error_response(422, "SQL_NOT_ALLOWED", str(exc))

    async def _missing(_request: Request, exc: Exception) -> JSONResponse:
        return error_response(404, "NOT_FOUND", str(exc).strip("'\"") or "Not found.")

    for missing in (GymNotFound, InstanceNotFound, SnapshotNotFound):
        app.add_exception_handler(missing, _missing)

    @app.exception_handler(UntrustedPackageError)
    async def _untrusted(_request: Request, _exc: UntrustedPackageError) -> JSONResponse:
        return error_response(503, "SANDBOX_REQUIRED", "This gym was uploaded and its code only runs inside the sandbox, which is not configured or has not built the gym's database yet.")

    @app.exception_handler(SandboxError)
    async def _sandbox(_request: Request, exc: SandboxError) -> JSONResponse:
        status = 504 if exc.kind == "timeout" else 503
        return error_response(status, f"SANDBOX_{exc.kind.upper()}", exc.message)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred. The request id identifies it in the server logs.")


class UploadLimits:
    """Per-route body limits. Upload sizes are runtime settings, cached briefly to avoid a query per request."""

    TTL_SECONDS = 15.0

    def __init__(self, app: FastAPI, settings: Settings) -> None:
        self.app = app
        self.settings = settings
        self._cached: tuple[float, dict[str, Any]] | None = None

    async def _runtime(self) -> dict[str, Any]:
        now = time.monotonic()
        if self._cached is not None and now - self._cached[0] < self.TTL_SECONDS:
            return self._cached[1]
        values = platform_settings.defaults(self.settings)
        platform: PlatformContext | None = getattr(self.app.state, "platform", None)
        if platform is not None:
            try:
                async with platform.sessions() as session:
                    values = await platform_settings.get_all(session, self.settings)
            except Exception:  # noqa: BLE001 - limits must never take the API down; fall back to defaults
                logger.warning("could not read upload limits from settings; using defaults")
        self._cached = (now, values)
        return values

    def invalidate(self) -> None:
        self._cached = None

    async def __call__(self, scope: Scope) -> int:
        path = scope.get("path", "")
        megabyte = 1024 * 1024
        if path.endswith("/gyms/upload"):
            return int((await self._runtime())["max_package_upload_mb"]) * megabyte + _MULTIPART_OVERHEAD
        if path.endswith("/databases/upload"):
            return int((await self._runtime())["max_database_upload_mb"]) * megabyte + _MULTIPART_OVERHEAD
        if path.endswith("/databases/import"):
            return self.settings.max_sql_dump_mb * megabyte + _MULTIPART_OVERHEAD
        return DEFAULT_BODY_LIMIT


def create_app(settings: Settings | None = None, *, platform: PlatformContext | None = None) -> FastAPI:
    """Build the API. Pass ``platform`` to reuse an already bootstrapped context (tests)."""
    settings = settings or get_settings()
    if platform is None:
        configure_logging(settings.log_level, json_logs=settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if platform is not None:
            yield
            return
        context = await PlatformContext.create(settings)
        app.state.platform = context
        try:
            await bootstrap(context)
            yield
        finally:
            await context.close()

    app = FastAPI(
        title="RL Gym Platform API",
        version="0.1.0",
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    if platform is not None:
        app.state.platform = platform
    app.state.upload_limits = UploadLimits(app, settings)

    # Outermost first: request context → CORS → body limits → routes.
    app.add_middleware(BodyLimitMiddleware, limit_for=app.state.upload_limits)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID", "Last-Event-ID"],
        expose_headers=["X-Request-ID", "Content-Disposition", "Retry-After"],
        max_age=600,
    )
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)

    from .routers import ROUTERS, envs

    for router in ROUTERS:
        app.include_router(router, prefix=API_PREFIX)
    # Spec §3: the environment contract is also served at the root: POST /envs/{id}/reset|step|close.
    app.include_router(envs.router, include_in_schema=False)
    return app
