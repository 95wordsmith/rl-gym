"""Authentication: email/password sessions and API keys."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import Invalid, NotFound, Unauthorized
from ..models import ApiKey, User
from ..security import (
    TokenError,
    api_key_matches,
    api_key_prefix,
    generate_api_key,
    hash_password,
    issue_session_token,
    needs_rehash,
    read_session_token,
    verify_password,
)
from . import users

INVALID_CREDENTIALS = "Invalid email or password."


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await users.find_by_email(session, email)
    # Always run one verification so response time does not reveal whether the account exists.
    ok = verify_password(password, user.password_hash if user else None)
    if user is None or not ok or not user.is_active:
        raise Unauthorized(INVALID_CREDENTIALS)
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = datetime.now(UTC)
    await session.flush()
    return user


def issue_session(secret_key: str, user: User, ttl_minutes: int) -> tuple[str, datetime]:
    return issue_session_token(secret_key, user_id=user.id, ttl_minutes=ttl_minutes)


async def user_from_session_token(session: AsyncSession, secret_key: str, token: str) -> User:
    try:
        user_id = read_session_token(secret_key, token)
    except TokenError as exc:
        raise Unauthorized("Your session is invalid or has expired. Please sign in again.") from exc
    user = await session.get(User, user_id)
    if user is None or not user.is_active:
        raise Unauthorized("Your account is no longer active.")
    return user


async def user_from_api_key(session: AsyncSession, plaintext: str) -> User:
    prefix = api_key_prefix(plaintext)
    denied = Unauthorized("Invalid API key.")
    if prefix is None:
        raise denied
    key = await session.scalar(select(ApiKey).where(ApiKey.prefix == prefix))
    now = datetime.now(UTC)
    if key is None or not api_key_matches(plaintext, key.key_hash) or key.revoked_at is not None:
        raise denied
    if key.expires_at is not None and key.expires_at <= now:
        raise Unauthorized("This API key has expired.")
    user = await session.get(User, key.user_id)
    if user is None or not user.is_active:
        raise denied
    # Coarse "last used" (at most one write a minute per key).
    if key.last_used_at is None or now - key.last_used_at > timedelta(minutes=1):
        key.last_used_at = now
    return user


async def create_api_key(session: AsyncSession, user: User, *, name: str, expires_in_days: int | None = None) -> tuple[ApiKey, str]:
    name = name.strip()
    if not name:
        raise Invalid("A name is required for the API key.", details={"field": "name"})
    generated = generate_api_key()
    key = ApiKey(
        user_id=user.id,
        name=name[:120],
        prefix=generated.prefix,
        key_hash=generated.key_hash,
        expires_at=datetime.now(UTC) + timedelta(days=expires_in_days) if expires_in_days else None,
    )
    session.add(key)
    await session.flush()
    return key, generated.plaintext


async def list_api_keys(session: AsyncSession, user: User, *, all_users: bool = False) -> list[ApiKey]:
    statement = select(ApiKey).order_by(ApiKey.created_at.desc())
    if not all_users:
        statement = statement.where(ApiKey.user_id == user.id)
    return list((await session.scalars(statement)).all())


async def revoke_api_key(session: AsyncSession, user: User, key_id: str) -> ApiKey:
    key = await session.get(ApiKey, key_id)
    if key is None or (key.user_id != user.id and user.role != "admin"):
        raise NotFound("API key not found.")
    if key.revoked_at is None:
        key.revoked_at = datetime.now(UTC)
    await session.flush()
    return key


def serialize_api_key(key: ApiKey) -> dict[str, Any]:
    return {
        "id": key.id,
        "user_id": key.user_id,
        "name": key.name,
        "prefix": f"rlg_{key.prefix}",
        "created_at": key.created_at,
        "last_used_at": key.last_used_at,
        "expires_at": key.expires_at,
        "revoked_at": key.revoked_at,
    }
