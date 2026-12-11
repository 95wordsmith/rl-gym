"""Saved system-message templates (spec §14-D)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import Invalid, NotFound
from ..models import SystemMessageTemplate, User

DEFAULT_TEMPLATES = [
    (
        "Careful operator",
        "General-purpose instructions for acting inside a business tool.",
        "You are a careful operations assistant working inside a business system.\n"
        "Use the available tools to look up the facts you need before changing anything. "
        "Records can look alike: confirm you have the right one (name, organisation, identifiers) before you modify it.\n"
        "Change only what the task asks for. Do not make unrelated edits.\n"
        "If a tool returns an error, read the message and details, then correct your approach.",
    ),
    (
        "Minimal",
        "A deliberately short system message, useful as a baseline.",
        "You are a helpful assistant. Complete the user's task using the provided tools.",
    ),
    (
        "Read-only analyst",
        "For tasks that only require finding information.",
        "You are an analyst. Answer the user's question using only the information you can retrieve with the tools.\n"
        "Do not modify any data. State the answer precisely and mention the records it is based on.",
    ),
]


def _clean(name: str, content: str) -> tuple[str, str]:
    name = name.strip()
    if not name:
        raise Invalid("A template name is required.", details={"field": "name"})
    if not content.strip():
        raise Invalid("The template content cannot be empty.", details={"field": "content"})
    return name[:160], content


async def list_templates(session: AsyncSession) -> list[SystemMessageTemplate]:
    statement = select(SystemMessageTemplate).order_by(SystemMessageTemplate.name, SystemMessageTemplate.id)
    return list((await session.scalars(statement)).all())


async def get_template(session: AsyncSession, template_id: str) -> SystemMessageTemplate:
    row = await session.get(SystemMessageTemplate, template_id)
    if row is None:
        raise NotFound(f"Template {template_id!r} was not found.")
    return row


async def create_template(
    session: AsyncSession, *, name: str, content: str, description: str = "", actor: User | None = None
) -> SystemMessageTemplate:
    name, content = _clean(name, content)
    row = SystemMessageTemplate(name=name, content=content, description=description.strip(), created_by=actor.id if actor else None)
    session.add(row)
    await session.flush()
    return row


async def update_template(session: AsyncSession, template_id: str, *, name: str, content: str, description: str = "") -> SystemMessageTemplate:
    row = await get_template(session, template_id)
    row.name, row.content = _clean(name, content)
    row.description = description.strip()
    await session.flush()
    return row


async def delete_template(session: AsyncSession, template_id: str) -> None:
    await session.delete(await get_template(session, template_id))
    await session.flush()


async def ensure_defaults(session: AsyncSession) -> None:
    if await session.scalar(select(SystemMessageTemplate.id).limit(1)) is not None:
        return
    for name, description, content in DEFAULT_TEMPLATES:
        session.add(SystemMessageTemplate(name=name, description=description, content=content))
    await session.flush()


def serialize(row: SystemMessageTemplate) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "content": row.content,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }
