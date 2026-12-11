"""Fixtures for the gym-author SDK tests: a small seeded SQLite database opened the way the platform opens it."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from rlgym_core import GymLimits
from rlgym_envruntime.sqlite_backend import DbHandle, open_sqlite
from rlgym_sdk import FrozenClock, GymDatabase, Principal, ToolContext, ensure_internal_tables

SCHEMA = """
CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT);
CREATE TABLE items (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    owner_id TEXT REFERENCES users(id),
    qty INTEGER NOT NULL DEFAULT 0,
    tag TEXT,
    tag_0 TEXT
);
CREATE TABLE counters (id INTEGER PRIMARY KEY, label TEXT);
CREATE TABLE things (id INTEGER PRIMARY KEY, name TEXT NOT NULL, grp TEXT NOT NULL);
CREATE TABLE log (item_id TEXT, action TEXT, at TEXT);
INSERT INTO users VALUES ('u1', 'Ada', 'editor'), ('u2', 'Bob', 'viewer');
INSERT INTO items VALUES
    ('I-001', 'alpha', 'u1', 1, 'a', 'z'),
    ('I-002', 'beta', 'u1', 2, 'b', 'z'),
    ('I-003', 'gamma', 'u2', 3, 'z', 'z'),
    ('I-004', 'delta', NULL, 4, 'a', 'q');
INSERT INTO counters VALUES (1, 'one'), (7, 'seven');
INSERT INTO things VALUES
    (1, 'thing 01', 'a'), (2, 'thing 02', 'b'), (3, 'thing 03', 'a'), (4, 'thing 04', 'b'),
    (5, 'thing 05', 'a'), (6, 'thing 06', 'b'), (7, 'thing 07', 'a'), (8, 'thing 08', 'b'),
    (9, 'thing 09', 'a'), (10, 'thing 10', 'b'), (11, 'thing 11', 'a'), (12, 'thing 12', 'b');
"""

INITIAL_TIME = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


def _create(path: Path) -> Path:
    raw = sqlite3.connect(path)
    try:
        raw.executescript(SCHEMA)
        raw.commit()
    finally:
        raw.close()
    return path


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    """A freshly seeded database file (users, items, counters, things, log)."""
    return _create(tmp_path / "sdk.sqlite")


@pytest.fixture()
def make_db_file(tmp_path: Path) -> Callable[[str], Path]:
    """Create further identical databases (for cross-database determinism checks)."""
    return lambda name: _create(tmp_path / name)


@pytest.fixture()
def open_db() -> Iterator[Callable[..., DbHandle]]:
    """``open_db(path, read_only=False)`` → handle with the internal tables present; closed afterwards."""
    handles: list[DbHandle] = []

    def opener(path: Path, *, read_only: bool = False) -> DbHandle:
        handle = open_sqlite(path, read_only=read_only)
        if not read_only:
            ensure_internal_tables(handle.db)
            handle.connection.commit()
        handles.append(handle)
        return handle

    yield opener
    for handle in handles:
        handle.close()


@pytest.fixture()
def handle(db_path: Path, open_db: Callable[..., DbHandle]) -> DbHandle:
    return open_db(db_path)


@pytest.fixture()
def db(handle: DbHandle) -> GymDatabase:
    return handle.db


@pytest.fixture()
def editor() -> Principal:
    return Principal(
        user_ref="users:u1",
        table="users",
        user_id="u1",
        role="editor",
        permissions=frozenset({"items:read", "items:write"}),
        record={"id": "u1", "name": "Ada", "role": "editor"},
    )


@pytest.fixture()
def make_ctx(db: GymDatabase, editor: Principal) -> Callable[..., ToolContext]:
    """``make_ctx(step_index=0, seed=0, limits=None, principal=None, advance=60)`` → ``ToolContext``."""

    def factory(
        *,
        step_index: int = 0,
        seed: int = 0,
        limits: GymLimits | None = None,
        principal: Principal | None = None,
        advance: int = 60,
        database: GymDatabase | None = None,
    ) -> ToolContext:
        clock = FrozenClock(INITIAL_TIME, advance, step_index)
        return ToolContext(db=database or db, clock=clock, principal=principal or editor, seed=seed, limits=limits)

    return factory
