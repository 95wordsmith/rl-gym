"""The database migrations: run on an empty database, they give exactly the tables that the program expects."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from platform_fixtures import HELPDESK, make_settings
from rlgym_platform.cli import alembic_config
from sqlalchemy import create_engine, inspect, text


@pytest.fixture
def config(tmp_path: Path):
    return alembic_config(make_settings(tmp_path, HELPDESK.parent, database_url=f"sqlite+aiosqlite:///{(tmp_path / 'platform.db').as_posix()}"))


def test_a_migrated_database_matches_the_program(config):
    command.upgrade(config, "head")
    command.check(config)  # raises when a table or column of the program is missing in the migrations


def test_an_upgrade_keeps_what_was_stored(config):
    command.upgrade(config, "0001_initial")
    engine = create_engine(config.get_main_option("sqlalchemy.url"))
    assert "chat_sessions" not in inspect(engine).get_table_names()
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO settings (key, value, updated_at) VALUES ('kept', '1', '2026-12-01 00:00:00')"))
    command.upgrade(config, "head")
    assert {"chat_sessions", "chat_events", "chat_messages", "task_reviews"} <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM settings WHERE key = 'kept'")).scalar() == 1
    command.downgrade(config, "0001_initial")
    assert "task_reviews" not in inspect(engine).get_table_names()
    engine.dispose()
