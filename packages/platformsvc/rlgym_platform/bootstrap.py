"""Start-up tasks shared by the API, the worker and the CLI: schema, built-in gyms, defaults, admin."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import inspect, select

from .context import PlatformContext
from .db import Base
from .errors import DomainError
from .gym_mgmt.sync import sync_builtin_gyms
from .model_mgmt.service import ensure_scripted_model
from .models import User
from .platform_mgmt import users
from .task_mgmt import templates
from .task_mgmt.validation import revalidate_stale

logger = logging.getLogger("rlgym.platform.bootstrap")


async def schema_state(platform: PlatformContext) -> dict[str, Any]:
    """Which tables exist, and whether the schema is managed by Alembic."""
    async with platform.engine.connect() as connection:
        tables = set(await connection.run_sync(lambda sync: inspect(sync).get_table_names()))
    expected = set(Base.metadata.tables)
    return {"missing": sorted(expected - tables), "has_alembic": "alembic_version" in tables, "empty": not (expected & tables)}


async def ensure_schema(platform: PlatformContext) -> str:
    """Make sure the platform tables exist.

    PostgreSQL deployments are migrated with Alembic (``make migrate`` / the ``migrate`` compose service);
    this function refuses to guess there. The SQLite development fallback and the test-suite have no
    migration history to keep, so their tables are created directly from the models.
    """
    state = await schema_state(platform)
    if not state["missing"]:
        return "ready"
    settings = platform.settings
    if settings.uses_fallback_database or settings.env == "test" or settings.effective_database_url.startswith("sqlite"):
        async with platform.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        return "created"
    raise RuntimeError(
        "The platform database is missing tables (" + ", ".join(state["missing"][:5]) + "…). "
        "Run the migrations first: `python -m rlgym_platform.cli migrate`."
    )


async def ensure_admin(platform: PlatformContext) -> str | None:
    """Create the first administrator from RLGYM_ADMIN_EMAIL / RLGYM_ADMIN_PASSWORD (idempotent)."""
    settings = platform.settings
    if not settings.admin_email or not settings.admin_password:
        return None
    try:
        async with platform.session() as session:
            user, created = await users.bootstrap_admin(session, settings.admin_email, settings.admin_password)
    except DomainError as exc:
        # A password that breaks the rules must not keep the platform from starting: say what to do instead.
        logger.error(
            "the administrator account %s was NOT created: %s Correct RLGYM_ADMIN_EMAIL / RLGYM_ADMIN_PASSWORD and start again, "
            "or run: python -m rlgym_platform.cli create-admin <email>",
            settings.admin_email,
            exc,
        )
        return None
    if created:
        logger.info("created the administrator account %s from the environment", user.email)
    return user.email if created else None


async def has_users(platform: PlatformContext) -> bool:
    async with platform.sessions() as session:
        return (await session.scalar(select(User.id).limit(1))) is not None


async def bootstrap(platform: PlatformContext, *, validate_tasks: bool = True) -> dict[str, Any]:
    """Idempotent start-up: schema check, built-in gyms and their tasks, defaults, admin, re-validation."""
    summary: dict[str, Any] = {"schema": await ensure_schema(platform)}
    summary["gyms"] = await sync_builtin_gyms(platform)
    async with platform.session() as session:
        await ensure_scripted_model(session)
        await templates.ensure_defaults(session)
    summary["admin_created"] = await ensure_admin(platform)
    summary["revalidating"] = []
    if validate_tasks:
        try:
            summary["revalidating"] = await revalidate_stale(platform)
        except Exception as exc:  # noqa: BLE001 - e.g. Redis not reachable yet: start anyway, the UI shows "not validated"
            logger.warning("could not queue task validation at start-up: %s", exc)
    for gym_id, problems in (summary["gyms"].get("load_errors") or {}).items():
        logger.error("gym %s could not be loaded: %s", gym_id, problems)
    logger.info(
        "bootstrap finished",
        extra={"gyms": summary["gyms"].get("gyms"), "tasks_changed": len(summary["gyms"].get("tasks_changed") or []), "revalidating": len(summary["revalidating"])},
    )
    return summary
