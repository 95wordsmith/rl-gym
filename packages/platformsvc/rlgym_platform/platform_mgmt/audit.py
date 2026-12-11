"""Audit log (spec §21): auth events, uploads, activations, credential changes, run control, admin actions."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog, User
from ..paging import Page, paginate
from ..security import redact


async def record(
    session: AsyncSession,
    action: str,
    *,
    actor: User | None = None,
    actor_email: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    detail: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        action=action,
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else actor_email,
        target_type=target_type,
        target_id=target_id,
        detail=redact(detail or {}),
        ip=ip,
    )
    session.add(entry)
    await session.flush()
    return entry


async def list_entries(
    session: AsyncSession,
    *,
    action: str | None = None,
    actor: str | None = None,
    target_type: str | None = None,
    since: datetime | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> Page[AuditLog]:
    statement = select(AuditLog).order_by(AuditLog.at.desc(), AuditLog.id.desc())
    if action:
        statement = statement.where(AuditLog.action.like(f"{action}%"))
    if actor:
        statement = statement.where((AuditLog.actor_id == actor) | (AuditLog.actor_email == actor.lower()))
    if target_type:
        statement = statement.where(AuditLog.target_type == target_type)
    if since:
        statement = statement.where(AuditLog.at >= since)
    return await paginate(session, statement, page, page_size)


def serialize(entry: AuditLog) -> dict[str, Any]:
    return {
        "id": entry.id,
        "at": entry.at,
        "actor_id": entry.actor_id,
        "actor_email": entry.actor_email,
        "action": entry.action,
        "target_type": entry.target_type,
        "target_id": entry.target_id,
        "detail": entry.detail,
        "ip": entry.ip,
    }
