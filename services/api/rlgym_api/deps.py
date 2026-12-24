"""Request dependencies: platform context, authentication, RBAC, CSRF protection, rate limits, audit."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Depends, Request
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Forbidden, RateLimited, Unauthorized
from rlgym_platform.models import User
from rlgym_platform.platform_mgmt import audit, auth, users
from rlgym_platform.sft_mgmt import permissions as sft_permissions
from sqlalchemy.ext.asyncio import AsyncSession

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

#: What each role may do, as shown to the frontend (the API enforces roles per route, not from this table).
ROLE_CAPABILITIES: dict[str, list[str]] = {
    "viewer": ["read"],
    "researcher": ["read", "write"],
    "admin": ["read", "write", "admin"],
    "reviewer": ["read"],
    "annotator": [],
}


def capabilities_of(role: str) -> list[str]:
    """What a role may do on the platform, for the frontend. Unchanged by the training-data roles."""
    return list(ROLE_CAPABILITIES.get(role, []))


def permissions_of(role: str) -> list[str]:
    """The training-data permissions a role holds (``sft.read`` …), in a field of their own."""
    return sft_permissions.held_by(role)


def get_platform(request: Request) -> PlatformContext:
    return request.app.state.platform


def client_ip(request: Request) -> str | None:
    # uvicorn rewrites request.client from X-Forwarded-For only for proxies listed in --forwarded-allow-ips.
    return request.client.host if request.client else None


def _credentials(request: Request, cookie_name: str) -> tuple[str, str] | None:
    header = request.headers.get("authorization", "")
    if header[:7].lower() == "bearer " and header[7:].strip():
        token = header[7:].strip()
        return ("api_key" if token.startswith("rlg_") else "bearer", token)
    api_key = (request.headers.get("x-api-key") or "").strip()
    if api_key:
        return "api_key", api_key
    cookie = request.cookies.get(cookie_name)
    if cookie:
        return "cookie", cookie
    return None


def origin_allowed(request: Request, platform: PlatformContext) -> bool:
    """CSRF defence for cookie sessions: a browser always sends ``Origin`` on cross-site unsafe requests."""
    origin = request.headers.get("origin")
    if not origin:
        return True
    if origin in platform.settings.cors_origin_list:
        return True
    host = request.headers.get("host", "")
    return origin in (f"http://{host}", f"https://{host}")


async def current_user(request: Request, platform: PlatformContext = Depends(get_platform)) -> User:
    cached = getattr(request.state, "user", None)
    if cached is not None:
        return cached
    found = _credentials(request, platform.settings.cookie_name)
    if found is None:
        raise Unauthorized("Sign in to continue.")
    method, token = found
    if method == "cookie" and request.method not in SAFE_METHODS and not origin_allowed(request, platform):
        raise Forbidden("This request was blocked because it came from an untrusted origin.")
    async with platform.session() as session:
        if method == "api_key":
            user = await auth.user_from_api_key(session, token)
        else:
            user = await auth.user_from_session_token(session, platform.secret_key, token)
    request.state.user = user
    request.state.auth_method = method
    return user


def require(role: str) -> Callable[..., Awaitable[User]]:
    """Dependency: the caller must hold at least ``role`` (viewer < researcher < admin)."""

    async def dependency(user: User = Depends(current_user)) -> User:
        if not users.role_at_least(user.role, role):
            raise Forbidden(f"This action requires the {role} role.", details={"required_role": role, "role": user.role})
        return user

    return dependency


viewer = require("viewer")
researcher = require("researcher")
admin = require("admin")


def sft(permission: str) -> Callable[..., Awaitable[User]]:
    """Dependency: the caller's role must hold a training-data permission (``sft_mgmt/permissions.py``)."""

    async def dependency(user: User = Depends(current_user)) -> User:
        if not sft_permissions.allows(user.role, permission):
            raise Forbidden(sft_permissions.refusal(permission), details={"required_permission": permission, "role": user.role})
        return user

    return dependency


def limited(bucket: str, role: str = "researcher", *, permission: str | None = None) -> Callable[..., Awaitable[User]]:
    """Dependency for expensive endpoints: role (or training-data permission) check plus a per-user rate limit."""
    role_dependency = sft(permission) if permission else require(role)

    async def dependency(user: User = Depends(role_dependency), platform: PlatformContext = Depends(get_platform)) -> User:
        allowed, retry_after = await platform.limiter.hit(f"{bucket}:{user.id}", platform.settings.expensive_rate_limit_per_minute)
        if not allowed:
            raise RateLimited("Too many requests. Please wait a moment and try again.", details={"retry_after_seconds": retry_after})
        return user

    return dependency


async def log_action(
    session: AsyncSession,
    request: Request,
    action: str,
    *,
    actor: User | None = None,
    actor_email: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """Append an audit-log entry in the caller's transaction."""
    await audit.record(session, action, actor=actor, actor_email=actor_email, target_type=target_type, target_id=target_id, detail=detail, ip=client_ip(request))
