"""Alembic environment for the platform metadata database.

Run through the operator CLI (``python -m rlgym_platform.cli migrate``), which supplies the database URL
from ``RLGYM_DATABASE_URL``. New revisions:

    python -m rlgym_platform.cli revision -m "what changed"      # autogenerate against the configured database
"""

from __future__ import annotations

from typing import Any

from alembic import context
from rlgym_platform import models  # noqa: F401 - registers every table on Base.metadata
from rlgym_platform.db import Base, UTCDateTime
from sqlalchemy import engine_from_config, pool, text

config = context.config
target_metadata = Base.metadata

#: Arbitrary constant: serialises concurrent ``migrate`` runs (e.g. two replicas starting together).
MIGRATION_LOCK_ID = 7_302_511_904


def render_item(type_: str, obj: Any, autogen_context: Any) -> str | bool:
    """Render application column types as plain SQLAlchemy types, so revisions never import application code."""
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(config.get_section(config.config_ini_section) or {}, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        is_sqlite = connection.dialect.name == "sqlite"
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=is_sqlite,
            render_item=render_item,
        )
        with context.begin_transaction():
            if connection.dialect.name == "postgresql":
                # Released automatically when the transaction ends.
                connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": MIGRATION_LOCK_ID})
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
