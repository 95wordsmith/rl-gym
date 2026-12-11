"""Matcher semantics shared by verifiers and tool test cases.

A matcher is either a literal (equality) or an operator object such as ``{"gte": 3}`` or
``{"in": ["new", "open"]}``. Several operators in one object must all hold.
"""

from __future__ import annotations

import re
from typing import Any

from .verifiers import OPERATORS

_MISSING = object()
EXTRA_OPERATORS = ("icontains",)
ALL_OPERATORS = frozenset(OPERATORS) | frozenset(EXTRA_OPERATORS)


def is_matcher(expected: Any) -> bool:
    return isinstance(expected, dict) and bool(expected) and all(key in ALL_OPERATORS for key in expected)


def _num(value: Any) -> Any:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _eq(actual: Any, expected: Any) -> bool:
    if isinstance(actual, bool) or isinstance(expected, bool):
        # SQLite stores booleans as 0/1.
        if isinstance(actual, (bool, int)) and isinstance(expected, (bool, int)):
            return int(actual) == int(expected)
        return False
    return actual == expected


def _compare(actual: Any, expected: Any, op: str) -> bool:
    if actual is None or expected is None:
        return False
    try:
        if op == "gt":
            return actual > expected
        if op == "gte":
            return actual >= expected
        if op == "lt":
            return actual < expected
        return actual <= expected
    except TypeError:
        return False


def _contains(actual: Any, needle: Any, *, ignore_case: bool = False) -> bool:
    if actual is None:
        return False
    if isinstance(actual, str):
        if ignore_case:
            return str(needle).lower() in actual.lower()
        return str(needle) in actual
    if isinstance(actual, (list, tuple, set)):
        return any(_eq(item, needle) for item in actual)
    if isinstance(actual, dict):
        return needle in actual
    return False


def apply_operator(op: str, actual: Any, operand: Any) -> bool:
    if op == "eq":
        return _eq(actual, operand)
    if op == "neq":
        return not _eq(actual, operand)
    if op in ("gt", "gte", "lt", "lte"):
        return _compare(actual, operand, op)
    if op == "in":
        return any(_eq(actual, item) for item in (operand or []))
    if op == "not_in":
        return not any(_eq(actual, item) for item in (operand or []))
    if op == "contains":
        return _contains(actual, operand)
    if op == "icontains":
        return _contains(actual, operand, ignore_case=True)
    if op == "not_contains":
        return not _contains(actual, operand)
    if op == "regex":
        return actual is not None and re.search(str(operand), str(actual)) is not None
    if op == "is_null":
        return (actual is None) == bool(operand)
    if op == "not_null":
        return (actual is not None) == bool(operand)
    raise ValueError(f"unknown operator {op!r}")


def matches(actual: Any, expected: Any) -> bool:
    """True when ``actual`` satisfies ``expected`` (literal or matcher)."""
    if is_matcher(expected):
        return all(apply_operator(op, actual, operand) for op, operand in expected.items())
    return _eq(actual, expected)


def get_path(obj: Any, path: str, default: Any = None) -> Any:
    """Dotted-path lookup: ``data.ticket.priority``, ``data.items.0.id``, ``data.items.#`` (length)."""
    current = obj
    for part in path.split("."):
        if part == "":
            continue
        if part == "#":
            try:
                current = len(current)
            except TypeError:
                return default
            continue
        if isinstance(current, dict):
            current = current.get(part, _MISSING)
        elif isinstance(current, (list, tuple)):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return default
        else:
            return default
        if current is _MISSING:
            return default
    return current


def match_fields(obj: Any, expectations: dict[str, Any] | None) -> list[str]:
    """Return a description of every expectation that ``obj`` fails (dotted path → matcher)."""
    failures: list[str] = []
    for path, expected in (expectations or {}).items():
        actual = get_path(obj, path)
        if not matches(actual, expected):
            failures.append(f"{path}: expected {expected!r}, got {actual!r}")
    return failures


def match_row(row: dict[str, Any], expectations: dict[str, Any] | None) -> bool:
    """Column → matcher check on a flat row."""
    return all(matches(row.get(column), expected) for column, expected in (expectations or {}).items())


def evaluate_sql_expect(rows: list[dict[str, Any]], expect: Any) -> tuple[bool, dict[str, Any], str]:
    """Check query rows against a ``SqlExpect``. Returns ``(passed, actual, explanation)``."""
    problems: list[str] = []
    actual: dict[str, Any] = {"row_count": len(rows)}
    if expect.row_count is not None and not matches(len(rows), expect.row_count):
        problems.append(f"row_count: expected {expect.row_count!r}, got {len(rows)}")
    if expect.values is not None:
        if not rows:
            actual["values"] = None
            problems.append("values: the query returned no rows")
        else:
            columns = list(expect.values)
            if expect.rows == "first":
                candidates = rows[:1]
            else:
                candidates = rows
            actual["values"] = {column: candidates[0].get(column) for column in columns}
            missing = [column for column in columns if column not in candidates[0]]
            if missing:
                problems.append(f"values: query did not return column(s) {', '.join(missing)}")
            else:
                verdicts = [match_row(row, expect.values) for row in candidates]
                ok = any(verdicts) if expect.rows == "any" else all(verdicts)
                if not ok:
                    if expect.rows != "first":
                        actual["values"] = [{column: row.get(column) for column in columns} for row in candidates[:20]]
                    failing = next(row for row, verdict in zip(candidates, verdicts) if not verdict)
                    details = [
                        f"{column}: expected {expected!r}, got {failing.get(column)!r}"
                        for column, expected in expect.values.items()
                        if not matches(failing.get(column), expected)
                    ]
                    problems.append(f"values ({expect.rows} row): " + "; ".join(details))
    return (not problems), actual, "; ".join(problems) if problems else "query result matches the expectation"
