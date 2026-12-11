"""Statement validation for read-only SQL (verifiers, query console).

This is defence in depth: the connection itself is also read-only.
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


class SqlGuardError(ValueError):
    """The statement is not a single read-only query."""


_FORBIDDEN_NAMES = (
    "Insert", "Update", "Delete", "Merge", "Create", "Drop", "Alter", "AlterTable", "TruncateTable", "Command",
    "Pragma", "Attach", "Detach", "Copy", "Set", "Transaction", "Commit", "Rollback", "Use", "Grant", "Analyze",
    "LoadData", "Into",
)
_FORBIDDEN = tuple(getattr(exp, name) for name in _FORBIDDEN_NAMES if hasattr(exp, name))
_QUERY_ROOTS = tuple(
    getattr(exp, name) for name in ("Select", "Union", "Intersect", "Except", "SetOperation", "Subquery", "Values") if hasattr(exp, name)
)


def assert_read_only_sql(sql: str, dialect: str = "sqlite") -> None:
    """Raise :class:`SqlGuardError` unless ``sql`` is exactly one SELECT-style statement."""
    if not sql or not sql.strip():
        raise SqlGuardError("the query is empty")
    read = "postgres" if dialect.startswith("postgres") else "sqlite"
    try:
        statements = [s for s in sqlglot.parse(sql, read=read) if s is not None]
    except SqlglotError as exc:
        raise SqlGuardError(f"the query could not be parsed: {str(exc).splitlines()[0]}") from exc
    if len(statements) != 1:
        raise SqlGuardError("exactly one statement is allowed")
    statement = statements[0]
    if not isinstance(statement, _QUERY_ROOTS):
        raise SqlGuardError(f"only SELECT queries are allowed (got {statement.key.upper()})")
    for node in statement.walk():
        if isinstance(node, _FORBIDDEN):
            raise SqlGuardError(f"only SELECT queries are allowed (found {node.key.upper()})")
