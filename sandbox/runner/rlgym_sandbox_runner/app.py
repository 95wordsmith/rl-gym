"""Sandbox runner service: the only component with access to the container runtime.

    POST /v1/run   {"request": {...JSON-RPC request...}, "timeout": 30}   →  the harness response
    GET  /health

Callers authenticate with a shared bearer token and can only pick an operation and send data; the
container flags are fixed in :mod:`rlgym_sandbox_runner.docker`.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from .docker import ALLOWED_OPERATIONS, DockerSandbox, SandboxLimits

logger = logging.getLogger("rlgym.sandbox.runner")


def _limits_from_env() -> SandboxLimits:
    env = os.environ
    return SandboxLimits(
        memory=env.get("RLGYM_SANDBOX_MEMORY", "512m"),
        cpus=float(env.get("RLGYM_SANDBOX_CPUS", "1.0")),
        pids=int(env.get("RLGYM_SANDBOX_PIDS", "128")),
        work_tmpfs=env.get("RLGYM_SANDBOX_WORK_SIZE", "512m"),
        max_timeout_seconds=float(env.get("RLGYM_SANDBOX_MAX_TIMEOUT", "900")),
    )


def create_app(*, sandbox: DockerSandbox | None = None, token: str | None = None, max_containers: int | None = None) -> FastAPI:
    token = token if token is not None else os.environ.get("RLGYM_SANDBOX_TOKEN", "")
    if not token:
        raise RuntimeError("RLGYM_SANDBOX_TOKEN must be set: the sandbox runner never runs unauthenticated")
    sandbox = sandbox or DockerSandbox(os.environ.get("RLGYM_SANDBOX_IMAGE", "rlgym-sandbox:latest"), limits=_limits_from_env())
    slots = asyncio.Semaphore(max_containers or int(os.environ.get("RLGYM_SANDBOX_MAX_CONTAINERS", "8")))
    app = FastAPI(title="RL Gym sandbox runner", docs_url=None, redoc_url=None, openapi_url=None)

    def authorize(request: Request) -> None:
        header = request.headers.get("authorization", "")
        supplied = header[7:] if header.lower().startswith("bearer ") else ""
        if not hmac.compare_digest(supplied.encode(), token.encode()):
            raise HTTPException(status_code=401, detail="invalid sandbox token")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        status = await asyncio.to_thread(sandbox.status)
        return {"status": "ok" if status["docker"] and status["image_present"] else "unavailable", **status}

    @app.post("/v1/run")
    async def run(request: Request) -> JSONResponse:
        authorize(request)
        body = await request.json()
        payload = body.get("request") if isinstance(body, dict) else None
        if not isinstance(payload, dict) or payload.get("op") not in ALLOWED_OPERATIONS:
            raise HTTPException(status_code=422, detail="request.op must be one of: " + ", ".join(sorted(ALLOWED_OPERATIONS)))
        try:
            timeout = float(body.get("timeout") or 30.0)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="timeout must be a number") from None
        async with slots:
            response = await asyncio.to_thread(sandbox.call, payload, timeout=timeout)
        return JSONResponse(response)

    return app
