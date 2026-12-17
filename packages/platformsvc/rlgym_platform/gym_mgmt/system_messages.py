"""The system message that new tasks and chats of a gym start from (D-67).

Three sources, first match wins: a text saved on this platform, the text the gym's author ships
(``environment/system_message.md``), and a general one built from the gym's name and description.
"""

from __future__ import annotations

from typing import Any

from rlgym_envruntime import GymPackage
from sqlalchemy.ext.asyncio import AsyncSession

from ..errors import Invalid
from ..models import Setting, User

MAX_CHARS = 20_000


def _key(gym_id: str) -> str:
    return f"system_message:{gym_id}"


def general_message(package: GymPackage) -> str:
    """For gyms whose author wrote none: true for any gym, with the gym's own description."""
    manifest = package.manifest
    about = manifest.description.strip().rstrip(".")
    return (
        f"You work in {manifest.name}." + (f" {about}." if about else "") + "\n\n"
        "How to work:\n"
        "- Look things up before you act. Confirm records by their identifiers instead of guessing.\n"
        "- Follow the rules of this environment, and read an error message before you try again.\n"
        "- Change only what was asked for. If something you need is missing or not permitted, say so plainly.\n\n"
        "When you are done, summarise in a few sentences what you found and what you changed."
    )


async def describe(session: AsyncSession, package: GymPackage) -> dict[str, Any]:
    default = package.system_message or general_message(package)
    row = await session.get(Setting, _key(package.id))
    custom = row.value if row is not None else None
    return {
        "gym_id": package.id,
        "content": custom or default,
        "source": "platform" if custom else "gym" if package.system_message else "general",
        "gym_default": default,
        "updated_at": row.updated_at if custom else None,
    }


async def save(session: AsyncSession, package: GymPackage, content: str | None, actor: User | None) -> dict[str, Any]:
    """Keep a text of your own as the gym's default; ``None`` goes back to the one the gym ships."""
    key = _key(package.id)
    row = await session.get(Setting, key)
    text = (content or "").strip()
    if len(text) > MAX_CHARS:
        raise Invalid(f"A system message can have at most {MAX_CHARS} characters.", details={"field": "content"})
    if content is not None and not text:
        raise Invalid("The system message is empty. Restore the gym's own text instead.", details={"field": "content"})
    if not text or text == (package.system_message or general_message(package)):
        if row is not None:
            await session.delete(row)
    elif row is None:
        session.add(Setting(key=key, value=text, updated_by=actor.id if actor else None))
    else:
        row.value, row.updated_by = text, actor.id if actor else None
    await session.flush()
    return await describe(session, package)
