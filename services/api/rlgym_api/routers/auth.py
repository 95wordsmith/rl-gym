"""Sign-in, the current account, API keys and (admin) user management."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Invalid, RateLimited, Unauthorized
from rlgym_platform.models import User
from rlgym_platform.platform_mgmt import auth, users

from ..deps import (
    admin,
    capabilities_of,
    client_ip,
    current_user,
    get_platform,
    log_action,
    origin_allowed,
    permissions_of,
)

router = APIRouter()


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginBody(Body):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class PasswordBody(Body):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


class ApiKeyBody(Body):
    name: str = Field(min_length=1, max_length=120)
    expires_in_days: int | None = Field(None, ge=1, le=3650)


class UserCreateBody(Body):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    name: str = Field("", max_length=200)
    role: str = "viewer"


class UserUpdateBody(Body):
    name: str | None = Field(None, max_length=200)
    role: str | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=1, max_length=1024)


def _account(user: User, method: str | None = None) -> dict[str, Any]:
    return {"user": users.serialize(user), "capabilities": capabilities_of(user.role), "permissions": permissions_of(user.role), "auth_method": method}


async def _auth_rate_limit(platform: PlatformContext, *buckets: str) -> None:
    for bucket in buckets:
        allowed, retry_after = await platform.limiter.hit(bucket, platform.settings.auth_rate_limit_per_minute)
        if not allowed:
            raise RateLimited("Too many sign-in attempts. Please wait a minute and try again.", details={"retry_after_seconds": retry_after})


# --------------------------------------------------------------------------- session
@router.post("/auth/login", tags=["auth"], summary="Sign in with email and password")
async def login(body: LoginBody, request: Request, response: Response, platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    if not origin_allowed(request, platform):
        raise Unauthorized("Sign-in is not allowed from this origin.")
    await _auth_rate_limit(platform, f"login-ip:{client_ip(request) or 'unknown'}", f"login-email:{users.normalize_email(body.email)}")
    try:
        async with platform.session() as session:
            user = await auth.authenticate(session, body.email, body.password)
            await log_action(session, request, "auth.login", actor=user)
    except Unauthorized:
        async with platform.session() as session:
            await log_action(session, request, "auth.login_failed", actor_email=users.normalize_email(body.email)[:320])
        raise
    token, expires = auth.issue_session(platform.secret_key, user, platform.settings.session_ttl_minutes)
    response.set_cookie(
        platform.settings.cookie_name,
        token,
        max_age=platform.settings.session_ttl_minutes * 60,
        httponly=True,
        secure=platform.settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return {**_account(user, "cookie"), "expires_at": expires}


@router.post("/auth/logout", tags=["auth"], summary="Sign out (clears the session cookie)")
async def logout(response: Response, platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    response.delete_cookie(platform.settings.cookie_name, path="/")
    return {"ok": True}


@router.get("/auth/me", tags=["auth"], summary="The signed-in account and its capabilities")
async def me(request: Request, user: User = Depends(current_user)) -> dict[str, Any]:
    return _account(user, getattr(request.state, "auth_method", None))


@router.post("/auth/password", tags=["auth"], summary="Change your own password")
async def change_password(body: PasswordBody, request: Request, user: User = Depends(current_user), platform: PlatformContext = Depends(get_platform)) -> dict[str, bool]:
    await _auth_rate_limit(platform, f"password:{user.id}")
    async with platform.session() as session:
        try:
            await auth.authenticate(session, user.email, body.current_password)
        except Unauthorized:
            raise Invalid("The current password is not correct.", details={"field": "current_password"}) from None
        await users.update_user(session, user.id, password=body.new_password)
        await log_action(session, request, "auth.password_changed", actor=user, target_type="user", target_id=user.id)
    return {"ok": True}


# --------------------------------------------------------------------------- API keys
@router.get("/auth/api-keys", tags=["auth"], summary="List API keys (your own; admins may list everyone's)")
async def list_api_keys(all_users: bool = Query(False, alias="all"), user: User = Depends(current_user), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        keys = await auth.list_api_keys(session, user, all_users=all_users and user.role == "admin")
        return {"items": [auth.serialize_api_key(key) for key in keys]}


@router.post("/auth/api-keys", tags=["auth"], status_code=201, summary="Create an API key (the secret is returned once)")
async def create_api_key(body: ApiKeyBody, request: Request, user: User = Depends(current_user), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        key, plaintext = await auth.create_api_key(session, user, name=body.name, expires_in_days=body.expires_in_days)
        await log_action(session, request, "api_key.created", actor=user, target_type="api_key", target_id=key.id, detail={"name": key.name})
        return {"key": auth.serialize_api_key(key), "secret": plaintext}


@router.delete("/auth/api-keys/{key_id}", tags=["auth"], summary="Revoke an API key")
async def revoke_api_key(key_id: str, request: Request, user: User = Depends(current_user), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        key = await auth.revoke_api_key(session, user, key_id)
        await log_action(session, request, "api_key.revoked", actor=user, target_type="api_key", target_id=key.id)
        return {"key": auth.serialize_api_key(key)}


# --------------------------------------------------------------------------- users (admin)
@router.get("/users", tags=["users"], summary="List users (admin)")
async def list_users(_: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": [users.serialize(user) for user in await users.list_users(session)], "roles": list(users.ASSIGNABLE_ROLES)}


@router.post("/users", tags=["users"], status_code=201, summary="Create a user (admin)")
async def create_user(body: UserCreateBody, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        user = await users.create_user(session, email=body.email, password=body.password, name=body.name, role=body.role)
        await log_action(session, request, "user.created", actor=actor, target_type="user", target_id=user.id, detail={"email": user.email, "role": user.role})
        return users.serialize(user)


@router.patch("/users/{user_id}", tags=["users"], summary="Change a user's name, role, status or password (admin)")
async def update_user(user_id: str, body: UserUpdateBody, request: Request, actor: User = Depends(admin), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    changes = body.model_dump(exclude_unset=True)
    async with platform.session() as session:
        user = await users.update_user(session, user_id, **changes)
        detail = {key: value for key, value in changes.items() if key != "password"}
        if "password" in changes:
            detail["password_reset"] = True
        await log_action(session, request, "user.updated", actor=actor, target_type="user", target_id=user.id, detail=detail)
        return users.serialize(user)
