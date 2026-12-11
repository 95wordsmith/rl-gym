"""Runtime-adjustable platform settings stored in the database (Settings page)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings
from ..errors import Invalid
from ..models import Setting, User

#: key → (type, minimum, maximum, description)
SCHEMA: dict[str, tuple[type, float | None, float | None, str]] = {
    "retention_days": (int, 0, 3650, "Days a finished run's database is kept before it is garbage-collected (the final snapshot is kept)."),
    "default_batch_concurrency": (int, 1, 64, "Default number of runs a batch executes in parallel."),
    "explorer_instance_ttl_hours": (int, 1, 24 * 90, "Hours an idle Tool Explorer / API environment instance is kept."),
    "include_scripted_by_default": (bool, None, None, "Include scripted (testing-only) runs in dashboards and analytics by default."),
    "max_package_upload_mb": (int, 1, 1024, "Maximum size of an uploaded gym package (ZIP)."),
    "max_database_upload_mb": (int, 1, 8192, "Maximum size of an uploaded SQLite database."),
}


def defaults(config: Settings) -> dict[str, Any]:
    return {
        "retention_days": config.retention_days,
        "default_batch_concurrency": min(4, config.max_batch_concurrency),
        "explorer_instance_ttl_hours": 72,
        "include_scripted_by_default": False,
        "max_package_upload_mb": config.max_package_upload_mb,
        "max_database_upload_mb": config.max_database_upload_mb,
    }


async def get_all(session: AsyncSession, config: Settings) -> dict[str, Any]:
    values = defaults(config)
    for row in (await session.scalars(select(Setting))).all():
        if row.key in SCHEMA:
            values[row.key] = row.value
    return values


async def get_value(session: AsyncSession, config: Settings, key: str) -> Any:
    row = await session.get(Setting, key)
    return row.value if row is not None else defaults(config)[key]


def _coerce(key: str, value: Any) -> Any:
    if key not in SCHEMA:
        raise Invalid(f"Unknown setting {key!r}.", details={"field": key})
    kind, low, high, _ = SCHEMA[key]
    if kind is bool:
        if not isinstance(value, bool):
            raise Invalid(f"{key} must be true or false.", details={"field": key})
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
        raise Invalid(f"{key} must be a whole number.", details={"field": key})
    value = int(value)
    if (low is not None and value < low) or (high is not None and value > high):
        raise Invalid(f"{key} must be between {low:g} and {high:g}.", details={"field": key})
    return value


async def update(session: AsyncSession, config: Settings, changes: dict[str, Any], actor: User | None) -> dict[str, Any]:
    cleaned = {key: _coerce(key, value) for key, value in changes.items()}
    for key, value in cleaned.items():
        row = await session.get(Setting, key)
        if row is None:
            session.add(Setting(key=key, value=value, updated_by=actor.id if actor else None))
        else:
            row.value = value
            row.updated_by = actor.id if actor else None
    await session.flush()
    return await get_all(session, config)


def describe() -> list[dict[str, Any]]:
    return [
        {"key": key, "type": kind.__name__, "min": low, "max": high, "description": description}
        for key, (kind, low, high, description) in SCHEMA.items()
    ]
