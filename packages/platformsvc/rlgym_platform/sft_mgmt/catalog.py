"""What a person needs to choose where a conversation takes place - and nothing a model would not be told (D-85).

The pages of the platform about gyms, databases and tasks show table contents, verifiers and worked
solutions. An annotator must not see those, so the form for a new trajectory reads from here: the gyms, their
seed databases by name, their tools by name, and of a task only its environment and its prompt.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..gym_mgmt import service as gyms
from ..models import Task
from ..task_mgmt import service as tasks

#: The parts of a task that set up its environment and say what the user wants.
TASK_FIELDS = ("gym", "initial_state", "episode", "acting_principal_override", "tool_policy", "system_message", "user_prompt")
MAX_TASKS = 500


async def list_gyms(session: AsyncSession) -> list[dict[str, Any]]:
    return [
        {"id": gym["id"], "name": gym["name"], "description": gym.get("description"), "active_version": gym.get("active_version")}
        for gym in await gyms.list_gyms(session)
    ]


async def gym(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> dict[str, Any]:
    detail = await gyms.gym_detail(platform, session, gym_id, version)
    environment = detail.get("environment") or {}
    return {
        "id": detail["id"],
        "name": detail["name"],
        "version": detail["version"],
        "description": detail.get("description"),
        "active_version": detail.get("active_version"),
        "versions": [{"version": item["version"], "status": item["status"]} for item in detail.get("versions") or []],
        "tools": [{"name": tool["name"], "read_only": tool.get("read_only")} for tool in detail.get("tools") or []],
        "system_message": {"content": (detail.get("system_message") or {}).get("content")},
        "environment": {
            "initial_time": environment.get("initial_time"),
            "acting_principal": environment.get("acting_principal"),
            "roles": environment.get("roles") or {},
        },
        "database": {
            "seeds": [
                {
                    "id": seed["id"],
                    "name": seed.get("name"),
                    "default": bool(seed.get("default")),
                    "origin": seed.get("origin"),
                    "source": {"label": (seed.get("source") or {}).get("label")},
                }
                for seed in (detail.get("database") or {}).get("seeds") or []
            ]
        },
    }


async def list_tasks(session: AsyncSession, gym_id: str) -> list[dict[str, Any]]:
    rows = (await session.scalars(select(Task).where(Task.gym_id == gym_id, Task.archived.is_(False)).order_by(Task.name, Task.id).limit(MAX_TASKS))).all()
    return [{"id": row.id, "name": row.name, "difficulty": row.difficulty} for row in rows]


async def task(session: AsyncSession, task_id: str) -> dict[str, Any]:
    """A task as a starting point: its environment and its prompt. Not how it is checked, and not its solution."""
    row = await tasks.get_task(session, task_id)
    definition = row.definition or {}
    return {"id": row.id, "name": row.name, "definition": {field: definition.get(field) for field in TASK_FIELDS}}
