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


SFT_REVISIONS = ["0003_sft_authoring", "0004_sft_safety", "0005_sft_review", "0006_sft_datasets", "0007_sft_drafts", "0008_sft_model_reviews"]


def sft_tables(engine) -> set[str]:
    return {name for name in inspect(engine).get_table_names() if name.startswith("sft_")}


def test_the_training_data_migrations_go_forward_and_back_one_by_one(config):
    """Each SFT migration only adds tables: what was stored before stays, and every step can be taken back."""
    command.upgrade(config, "0002_chat_reviews")
    engine = create_engine(config.get_main_option("sqlalchemy.url"))
    before = set(inspect(engine).get_table_names())
    assert not sft_tables(engine)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO settings (key, value, updated_at) VALUES ('kept', '1', '2026-12-01 00:00:00')"))
    seen = 0
    for revision in SFT_REVISIONS:
        command.upgrade(config, revision)
        assert len(sft_tables(engine)) > seen, revision
        seen = len(sft_tables(engine))
    # Client projects come after the training data and add three tables of their own.
    command.upgrade(config, "head")
    assert {"client_projects", "client_batches", "client_batch_items"} <= set(inspect(engine).get_table_names())
    command.check(config)
    command.downgrade(config, SFT_REVISIONS[-1])
    assert not {name for name in inspect(engine).get_table_names() if name.startswith("client_")}
    for revision in [*reversed(SFT_REVISIONS[:-1]), "0002_chat_reviews"]:
        command.downgrade(config, revision)
        assert len(sft_tables(engine)) < seen, revision
        seen = len(sft_tables(engine))
    assert set(inspect(engine).get_table_names()) == before
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM settings WHERE key = 'kept'")).scalar() == 1
    command.upgrade(config, "head")
    command.check(config)
    engine.dispose()


def test_migrate_says_where_the_database_is_and_never_goes_back(tmp_path: Path, monkeypatch, capsys):
    """The operator command only moves forward. With a target behind the database it must not claim a step back."""
    import argparse

    from rlgym_platform import cli

    settings = make_settings(tmp_path, HELPDESK.parent, database_url=f"sqlite+aiosqlite:///{(tmp_path / 'platform.db').as_posix()}")
    monkeypatch.setattr(cli, "get_settings", lambda: settings)

    head = cli._revisions(cli.alembic_config(settings))[1]
    assert head and head != "0002_chat_reviews"

    assert cli.cmd_migrate(argparse.Namespace(revision="0002_chat_reviews")) == 0
    assert f"database is at revision: 0002_chat_reviews (head is {head})" in capsys.readouterr().out
    assert cli.cmd_migrate(argparse.Namespace(revision="head")) == 0
    assert f"database is at revision: {head} (head)" in capsys.readouterr().out
    assert cli.cmd_migrate(argparse.Namespace(revision="0002_chat_reviews")) == 0
    out = capsys.readouterr().out
    assert f"database is at revision: {head} (head)" in out
    assert "nothing was taken back" in out
    assert cli._revisions(cli.alembic_config(settings))[0] == head
