"""Seed SQL handling: tokenising, freezing the clock, and loading a script under an authorizer.

Seed scripts come from two places: gym packages (trusted for built-in gyms) and uploads through the
platform (never trusted). Both go through this module so that

* the result is **deterministic** – ``CURRENT_TIMESTAMP`` / ``datetime('now')`` are replaced by the
  seed database's frozen start time before anything runs, and
* an untrusted script can only do what a data file should do – change rows in the gym's own tables.
  It cannot attach files, change the schema, switch pragmas or call unsafe functions, and
* a load cannot run away: it has a time limit that is checked at every statement, the database
  cannot grow beyond a page count that SQLite itself enforces, and one value cannot exceed
  :data:`MAX_VALUE_BYTES`.
"""

from __future__ import annotations

import re
import sqlite3
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from rlgym_core import INTERNAL_TABLE_PREFIX, ensure_utc

#: One token of SQLite SQL. Order matters: comments and quoted text first.
_TOKEN = re.compile(
    r"""
      (?P<comment>--[^\n]*|/\*.*?\*/)
    | (?P<string>'(?:[^']|'')*')
    | (?P<quoted>"(?:[^"]|"")*"|`[^`]*`|\[[^\]]*\])
    | (?P<word>[A-Za-z_][A-Za-z0-9_$]*)
    | (?P<number>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
    | (?P<space>\s+)
    | (?P<punct>.)
    """,
    re.VERBOSE | re.DOTALL,
)
_TIME_FUNCTIONS = {"date", "time", "datetime", "julianday", "unixepoch", "strftime", "timediff"}
_CLOCK_WORDS = {"CURRENT_TIMESTAMP": "%Y-%m-%d %H:%M:%S", "CURRENT_DATE": "%Y-%m-%d", "CURRENT_TIME": "%H:%M:%S"}
_NEEDS_FREEZE = re.compile(r"CURRENT_(?:TIMESTAMP|DATE|TIME)|'now'", re.IGNORECASE)
_INSERT_HEAD = re.compile(
    r"^\s*(?:INSERT(?:\s+OR\s+\w+)?|REPLACE)\s+INTO\s+(?P<table>\"[^\"]+\"|`[^`]+`|\[[^\]]+\]|[A-Za-z_][\w$]*)\s*(?:\((?P<columns>[^()]*)\))?",
    re.IGNORECASE,
)

_UNSAFE_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer", "zipfile", "sqlar_uncompress"}
_ALLOWED_PRAGMAS = {"foreign_keys", "defer_foreign_keys"}
_DATA_ACTIONS = {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE}
_PASSIVE_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_TRANSACTION,
    sqlite3.SQLITE_SAVEPOINT,
    getattr(sqlite3, "SQLITE_RECURSIVE", 33),
}
_SCHEMA_ACTIONS = {
    sqlite3.SQLITE_CREATE_TABLE,
    sqlite3.SQLITE_CREATE_INDEX,
    sqlite3.SQLITE_CREATE_VIEW,
    sqlite3.SQLITE_CREATE_TRIGGER,
    sqlite3.SQLITE_DROP_TABLE,
    sqlite3.SQLITE_DROP_INDEX,
    sqlite3.SQLITE_DROP_VIEW,
    sqlite3.SQLITE_DROP_TRIGGER,
    sqlite3.SQLITE_ALTER_TABLE,
    sqlite3.SQLITE_ANALYZE,
    sqlite3.SQLITE_REINDEX,
}

DEFAULT_LOAD_TIMEOUT_SECONDS = 180.0
MAX_REPORTED_ERRORS = 20
#: Largest single text or binary value an untrusted script may produce (SQLite's own default is 1 GB).
MAX_VALUE_BYTES = 64 * 1024 * 1024
#: Virtual-machine steps between two looks at the clock inside one long statement.
_PROGRESS_STEPS = 200


class SeedSqlError(Exception):
    """The script could not be loaded. ``problems`` lists what went wrong, in plain words."""

    def __init__(self, problems: list[str] | str) -> None:
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


# --------------------------------------------------------------------------- tokenising
def split_statements(sql: str) -> Iterator[tuple[int, str]]:
    """Yield ``(line_number, statement)`` for every statement of ``sql`` (comments removed)."""
    parts: list[str] = []
    line = 1
    start_line = 1
    has_content = False
    for match in _TOKEN.finditer(sql):
        kind = match.lastgroup
        text = match.group()
        if kind == "comment":
            line += text.count("\n")
            parts.append(" ")
            continue
        if kind == "punct" and text == ";":
            if has_content:
                yield start_line, "".join(parts).strip()
            parts, has_content = [], False
            continue
        if kind != "space" and not has_content:
            has_content = True
            start_line = line
        line += text.count("\n")
        parts.append(text)
    if has_content:
        yield start_line, "".join(parts).strip()


def insert_target(statement: str) -> tuple[str, list[str] | None] | None:
    """``(table, column list or None)`` when ``statement`` is an ``INSERT``; otherwise ``None``."""
    match = _INSERT_HEAD.match(statement)
    if match is None:
        return None
    table = match.group("table").strip("\"`[]")
    columns = match.group("columns")
    if columns is None:
        return table, None
    return table, [column.strip().strip("\"`[]") for column in columns.split(",") if column.strip()]


def freeze_time(sql: str, moment: datetime) -> str:
    """Replace every reference to the wall clock by the literal ``moment`` (UTC).

    ``CURRENT_TIMESTAMP`` / ``CURRENT_DATE`` / ``CURRENT_TIME`` and the ``'now'`` argument of SQLite's
    date functions would otherwise make two builds of the same seed differ.
    """
    if not _NEEDS_FREEZE.search(sql):
        return sql
    moment = ensure_utc(moment)
    now_literal = "'" + moment.strftime("%Y-%m-%d %H:%M:%S") + "'"
    out: list[str] = []
    calls: list[str] = []  # function name (lower case) for every open parenthesis
    last_word = ""
    for match in _TOKEN.finditer(sql):
        kind = match.lastgroup
        text = match.group()
        if kind == "word":
            upper = text.upper()
            if upper in _CLOCK_WORDS:
                out.append("'" + moment.strftime(_CLOCK_WORDS[upper]) + "'")
                last_word = ""
                continue
            last_word = text.lower()
        elif kind == "punct":
            if text == "(":
                calls.append(last_word)
            elif text == ")" and calls:
                calls.pop()
            last_word = ""
        elif kind == "string":
            if text.lower() == "'now'" and calls and calls[-1] in _TIME_FUNCTIONS:
                text = now_literal
            last_word = ""
        elif kind not in ("space", "comment"):
            last_word = ""
        out.append(text)
    return "".join(out)


# --------------------------------------------------------------------------- restricted execution
def _authorizer(mode: str):
    """Authorizer for untrusted SQL. ``mode``: ``"data"`` (rows only) or ``"schema"`` (DDL allowed)."""

    def allow(action: int, arg1: str | None, arg2: str | None, _database: str | None, _source: str | None) -> int:
        if action in _PASSIVE_ACTIONS:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_DENY if (arg2 or "").lower() in _UNSAFE_FUNCTIONS else sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_PRAGMA:
            return sqlite3.SQLITE_OK if (arg1 or "").lower() in _ALLOWED_PRAGMAS else sqlite3.SQLITE_DENY
        if action in _DATA_ACTIONS:
            name = arg1 or ""
            if name == "sqlite_sequence":  # AUTOINCREMENT counters, written by ordinary dumps
                return sqlite3.SQLITE_OK
            if name.startswith("sqlite_"):  # the schema table: only DDL may touch it
                return sqlite3.SQLITE_OK if mode == "schema" else sqlite3.SQLITE_DENY
            if name.startswith(INTERNAL_TABLE_PREFIX):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        if action in _SCHEMA_ACTIONS:
            return sqlite3.SQLITE_OK if mode == "schema" else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY

    return allow


@dataclass
class LoadReport:
    """Outcome of :func:`run_script`. With ``errors`` the target database must be thrown away."""

    statements: int = 0
    errors: list[str] = field(default_factory=list)
    error_count: int = 0
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return self.error_count == 0


def _explain(exc: sqlite3.Error) -> str:
    message = str(exc)
    if "not authorized" in message.lower():
        return "this statement is not allowed in a seed (schema changes, ATTACH, PRAGMA, unsafe functions)"
    if "string or blob too big" in message.lower():
        return f"a single value is larger than {MAX_VALUE_BYTES // (1024 * 1024)} MB"
    return message


def _is_full(exc: sqlite3.Error) -> bool:
    return getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL or "database or disk is full" in str(exc).lower()


class _Limits:
    """Time and size limits of one load, enforced on one connection.

    * **Time** – the clock is read while every statement is compiled (through the authorizer, so a
      script of a million short statements is stopped as surely as one endless statement) and every
      :data:`_PROGRESS_STEPS` steps inside a running statement.
    * **Size** – ``max_page_count`` makes SQLite itself refuse to grow the database file; the
      script cannot change it back because pragmas are not open to untrusted SQL.
    * **Value size** – one string or blob may not exceed :data:`MAX_VALUE_BYTES`.
    """

    def __init__(self, connection: sqlite3.Connection, *, restricted: str | None, deadline: float, timeout_seconds: float, max_bytes: int | None) -> None:
        self.connection = connection
        self.restricted = restricted
        self.deadline = deadline
        self.timeout_seconds = timeout_seconds
        self.max_bytes = max_bytes
        self.reason = ""
        self._allow = _authorizer(restricted) if restricted is not None else None
        self._previous_pages: int | None = None
        self._previous_length: int | None = None

    def expired(self) -> bool:
        if not self.reason and time.monotonic() > self.deadline:
            self.reason = f"loading took longer than {self.timeout_seconds:g} seconds"
        return bool(self.reason)

    def full(self) -> str:
        self.reason = f"the database grew beyond {(self.max_bytes or 0) // (1024 * 1024)} MB"
        return self.reason

    def _progress(self) -> int:
        return 1 if self.expired() else 0

    def _authorize(self, action: int, arg1: str | None, arg2: str | None, database: str | None, source: str | None) -> int:
        if self.expired():
            return sqlite3.SQLITE_DENY
        assert self._allow is not None
        return self._allow(action, arg1, arg2, database, source)

    def __enter__(self) -> _Limits:
        connection = self.connection
        if self.max_bytes is not None:
            page_size = int(connection.execute("PRAGMA page_size").fetchone()[0]) or 4096
            self._previous_pages = int(connection.execute("PRAGMA max_page_count").fetchone()[0])
            connection.execute(f"PRAGMA max_page_count = {max(1, self.max_bytes // page_size)}")
        connection.set_progress_handler(self._progress, _PROGRESS_STEPS)
        if self.restricted is not None:
            current = connection.getlimit(sqlite3.SQLITE_LIMIT_LENGTH)
            self._previous_length = connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, min(current, MAX_VALUE_BYTES))
            connection.set_authorizer(self._authorize)
        return self

    def __exit__(self, *_exc: object) -> None:
        connection = self.connection
        connection.set_progress_handler(None, 0)
        if self.restricted is not None:
            connection.set_authorizer(None)
            if self._previous_length is not None:
                connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, self._previous_length)
        if self._previous_pages is not None:
            try:
                connection.execute(f"PRAGMA max_page_count = {self._previous_pages}")
            except sqlite3.Error:
                pass  # a connection left in a failed state is thrown away by the caller anyway


def run_script(
    connection: sqlite3.Connection,
    sql: str,
    *,
    restricted: str | None = None,
    freeze_at: datetime | None = None,
    timeout_seconds: float = DEFAULT_LOAD_TIMEOUT_SECONDS,
    max_bytes: int | None = None,
    database_path: Path | None = None,
    diagnose: bool = True,
) -> LoadReport:
    """Execute ``sql`` on ``connection`` and report what happened.

    ``restricted`` is ``None`` (trusted package SQL), ``"data"`` or ``"schema"``. The whole script
    runs at once. If it fails, it is replayed statement by statement on an in-memory copy of the
    database as it was *before* the script, so the report names every failing statement and its
    line. The real database is then partially loaded and must be discarded by the caller.

    ``max_bytes`` caps the size of the database (see :class:`_Limits`); ``database_path`` is accepted
    for callers written against the older, polling implementation and is no longer needed.
    """
    del database_path
    started = time.monotonic()
    report = LoadReport()
    if freeze_at is not None:
        sql = freeze_time(sql, freeze_at)
    deadline = started + timeout_seconds

    baseline: sqlite3.Connection | None = None
    if diagnose:
        if connection.in_transaction:
            connection.commit()
        baseline = sqlite3.connect(":memory:")
        connection.backup(baseline)
    try:
        limits = _Limits(connection, restricted=restricted, deadline=deadline, timeout_seconds=timeout_seconds, max_bytes=max_bytes)
        try:
            with limits:
                connection.executescript(sql)
                connection.commit()
        except sqlite3.Error as first:
            if limits.reason:
                report.errors, report.error_count = [limits.reason], 1
            elif max_bytes is not None and _is_full(first):
                report.errors, report.error_count = [limits.full()], 1
            else:
                if baseline is not None:
                    # The copy is diagnosed under the same limits: statements after the first
                    # failure run here for the first time.
                    again = _Limits(baseline, restricted=restricted, deadline=deadline, timeout_seconds=timeout_seconds, max_bytes=max_bytes)
                    with again:
                        _replay(baseline, sql, report, again)
                if report.error_count == 0:  # the script as a whole failed but no single statement did
                    report.errors.append(_explain(first))
                    report.error_count = 1
    finally:
        if baseline is not None:
            baseline.close()
        report.seconds = round(time.monotonic() - started, 3)
    return report


def _replay(connection: sqlite3.Connection, sql: str, report: LoadReport, limits: _Limits) -> None:
    """Statement-by-statement execution that records every failure (only used after a failed load)."""
    connection.execute("PRAGMA foreign_keys = OFF")
    connection.execute("BEGIN")
    for line, statement in split_statements(sql):
        head = statement[:20].upper()
        if head.startswith(("BEGIN", "COMMIT", "END", "ROLLBACK")):
            continue
        if limits.expired():
            break  # what was found so far is reported; the diagnosis simply ends here
        report.statements += 1
        try:
            connection.execute(statement)
        except sqlite3.Error as exc:
            if limits.reason or (limits.max_bytes is not None and _is_full(exc)):
                break
            report.error_count += 1
            if len(report.errors) < MAX_REPORTED_ERRORS:
                target = insert_target(statement)
                where = f"line {line}" + (f", table {target[0]!r}" if target else "")
                report.errors.append(f"{where}: {_explain(exc)}")
    connection.set_authorizer(None)  # once the time is up the authorizer refuses everything, the rollback included
    connection.rollback()
