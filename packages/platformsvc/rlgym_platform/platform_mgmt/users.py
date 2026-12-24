"""Users and roles (RBAC: viewer < researcher < admin; annotator and reviewer stand beside that ladder, D-85)."""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import Conflict, Invalid, NotFound
from ..models import ROLES, SFT_ROLES, User
from ..security import hash_password, password_problems

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ROLE_RANK = {role: rank for rank, role in enumerate(ROLES)}
#: Where the two training-data roles stand for everything that is not training data: a reviewer reads like a
#: viewer, an annotator reaches nothing but their own account (they must not see the databases they write on).
ROLE_RANK.update({"reviewer": ROLE_RANK["viewer"], "annotator": -1})
#: Every role an account can have.
ASSIGNABLE_ROLES = (*ROLES, *SFT_ROLES)


def role_at_least(role: str, needed: str) -> bool:
    return ROLE_RANK.get(role, -1) >= ROLE_RANK[needed]


def normalize_email(email: str) -> str:
    email = email.strip().lower()
    if not _EMAIL.match(email) or len(email) > 320:
        raise Invalid("A valid email address is required.", details={"field": "email"})
    return email


def _check_role(role: str) -> str:
    if role not in ASSIGNABLE_ROLES:
        raise Invalid(f"role must be one of {', '.join(ASSIGNABLE_ROLES)}", details={"field": "role"})
    return role


def _check_password(password: str) -> None:
    problems = password_problems(password)
    if problems:
        raise Invalid("Password " + "; ".join(problems) + ".", details={"field": "password"})


async def get_user(session: AsyncSession, user_id: str) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound(f"User {user_id!r} was not found.")
    return user


async def find_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email.strip().lower()))


async def list_users(session: AsyncSession) -> list[User]:
    return list((await session.scalars(select(User).order_by(User.created_at, User.id))).all())


async def create_user(session: AsyncSession, *, email: str, password: str, name: str = "", role: str = "viewer") -> User:
    email = normalize_email(email)
    _check_role(role)
    _check_password(password)
    if await find_by_email(session, email) is not None:
        raise Conflict("A user with this email already exists.", details={"field": "email"})
    user = User(email=email, name=name.strip()[:200], role=role, password_hash=hash_password(password))
    session.add(user)
    await session.flush()
    return user


async def _active_admin_count(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).select_from(User).where(User.role == "admin", User.is_active.is_(True))) or 0)


async def update_user(
    session: AsyncSession,
    user_id: str,
    *,
    name: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    password: str | None = None,
) -> User:
    user = await get_user(session, user_id)
    demoting = (role is not None and role != "admin") or is_active is False
    if user.role == "admin" and user.is_active and demoting and await _active_admin_count(session) <= 1:
        raise Conflict("The last active administrator cannot be demoted or deactivated.")
    if name is not None:
        user.name = name.strip()[:200]
    if role is not None:
        user.role = _check_role(role)
    if is_active is not None:
        user.is_active = is_active
    if password is not None:
        _check_password(password)
        user.password_hash = hash_password(password)
    await session.flush()
    return user


async def bootstrap_admin(session: AsyncSession, email: str, password: str, *, name: str = "Administrator") -> tuple[User, bool]:
    """Create the first administrator (CLI / environment bootstrap). Idempotent for the same email.

    Returns ``(user, created)``. An existing account is never modified, so restarting with the bootstrap
    variables still set cannot reset a password.
    """
    existing = await find_by_email(session, email)
    if existing is not None:
        return existing, False
    return await create_user(session, email=email, password=password, name=name, role="admin"), True


def serialize(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
    }
