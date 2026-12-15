"""Fielded search queries — ``status:2 AND (priority:>3 OR tag:'vip') AND company_id:null`` — as SQL.

Several help-desk style products accept a small query language for their "search" and "filter"
endpoints.  This module turns such a query into a parameterised ``WHERE`` clause for one table:

* ``field:value``        equals (text is compared without regard to upper/lower case)
* ``field:>value``       greater than or equal;  ``field:<value``  less than or equal
* ``field:null``         no value assigned (NULL or empty text)
* ``AND`` / ``OR`` and parentheses combine conditions (``AND`` binds tighter than ``OR``)
* text and dates go in single (or double) quotes, numbers and ``true`` / ``false`` are written bare
* a date-only value (``'2024-03-01'``) is compared against the day part of a timestamp column

A field is a column of the table, an alias from ``fields`` (see :func:`fielded_filter_sql`), or — when
the table has a ``custom_fields`` JSON column — the name of a custom field.

The parser never interpolates user text into SQL: column names come from the schema, values are bound.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from ..database import quote_ident
from .schema import Table

__all__ = ["FieldedError", "fielded_filter_sql"]

MAX_CONDITIONS = 40
_DATE_ONLY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TOKEN = re.compile(
    r"""\s*(?:
        (?P<paren>[()])
      | (?P<op>:[<>]?)
      | '(?P<single>(?:[^'\\]|\\.)*)'
      | "(?P<double>(?:[^"\\]|\\.)*)"
      | (?P<word>[^\s():'"]+)
    )""",
    re.VERBOSE,
)


class FieldedError(ValueError):
    """The query cannot be understood (the message says where and why)."""


def _tokens(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    position = 0
    while position < len(text):
        if text[position:].strip() == "":
            break
        match = _TOKEN.match(text, position)
        if match is None:
            raise FieldedError(f"cannot read the query at position {position + 1}: {text[position:position + 20]!r}")
        position = match.end()
        if match.group("paren"):
            tokens.append(("paren", match.group("paren")))
        elif match.group("op"):
            tokens.append(("op", match.group("op")))
        elif match.group("single") is not None:
            tokens.append(("text", re.sub(r"\\(.)", r"\1", match.group("single"))))
        elif match.group("double") is not None:
            tokens.append(("text", re.sub(r"\\(.)", r"\1", match.group("double"))))
        else:
            tokens.append(("word", match.group("word")))
    return tokens


class _Parser:
    def __init__(self, text: str, table: Table, fields: Mapping[str, Any] | None, prefix: str, convert: Callable[[str, Any], Any] | None, only: frozenset[str] | None) -> None:
        self.tokens = _tokens(text)
        self.index = 0
        self.table = table
        self.fields = dict(fields or {})
        self.prefix = prefix
        self.convert = convert
        self.only = only
        self.params: dict[str, Any] = {}
        self.conditions = 0

    # ------------------------------------------------------------------ token helpers
    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self) -> tuple[str, str]:
        token = self.peek()
        if token is None:
            raise FieldedError("the query ends unexpectedly")
        self.index += 1
        return token

    def keyword(self, word: str) -> bool:
        token = self.peek()
        if token and token[0] == "word" and token[1].upper() == word:
            self.index += 1
            return True
        return False

    def bind(self, value: Any) -> str:
        name = f"{self.prefix}{len(self.params)}"
        self.params[name] = value
        return f":{name}"

    # ------------------------------------------------------------------ grammar
    def parse(self) -> str:
        sql = self.or_expr()
        if self.peek() is not None:
            raise FieldedError(f"unexpected {self.peek()[1]!r} — combine conditions with AND / OR")  # type: ignore[index]
        return sql

    def or_expr(self) -> str:
        parts = [self.and_expr()]
        while self.keyword("OR"):
            parts.append(self.and_expr())
        return parts[0] if len(parts) == 1 else "(" + " OR ".join(parts) + ")"

    def and_expr(self) -> str:
        parts = [self.factor()]
        while self.keyword("AND"):
            parts.append(self.factor())
        return parts[0] if len(parts) == 1 else "(" + " AND ".join(parts) + ")"

    def factor(self) -> str:
        token = self.take()
        if token == ("paren", "("):
            sql = self.or_expr()
            if self.take() != ("paren", ")"):
                raise FieldedError("a closing parenthesis is missing")
            return sql
        if token[0] != "word":
            raise FieldedError(f"expected a field name, found {token[1]!r}")
        operator = self.take()
        if operator[0] != "op":
            raise FieldedError(f"expected ':' after the field name {token[1]!r}")
        value = self.take()
        if value[0] not in ("word", "text"):
            raise FieldedError(f"a value is missing after {token[1]}{operator[1]}")
        self.conditions += 1
        if self.conditions > MAX_CONDITIONS:
            raise FieldedError(f"the query has more than {MAX_CONDITIONS} conditions")
        return self.condition(token[1], operator[1], value)

    # ------------------------------------------------------------------ one condition
    def target(self, name: str) -> tuple[str, str | None, str]:
        """``(sql expression, real column for value conversion, kind)`` of a query field."""
        entry = self.fields.get(name)
        if entry is None and self.only is not None and name not in self.only:
            raise FieldedError(f"{name!r} is not a field this search supports; use one of: {', '.join(sorted(self.only | set(self.fields)))}")
        if isinstance(entry, str):
            entry = {"column": entry}
        if isinstance(entry, Mapping):
            column = self.table.find(str(entry.get("column")))
            if column is None:
                raise FieldedError(f"field {name!r} is not available here")
            if entry.get("contains"):
                return quote_ident(column), column, "contains"
            if entry.get("json"):
                return f"json_extract({quote_ident(column)}, {self.bind(str(entry['json']))})", None, "any"
            if entry.get("via"):  # a column of the row this column refers to
                other, key = str(entry["via"]["table"]), str(entry["via"]["key"])
                return f"(SELECT {quote_ident(str(entry['via']['column']))} FROM {quote_ident(other)} WHERE {quote_ident(key)} = {quote_ident(self.table.name)}.{quote_ident(column)})", None, "text"
            return quote_ident(column), column, self.table.columns[column].kind
        column = self.table.find(name)
        if column is not None:
            return quote_ident(column), column, self.table.columns[column].kind
        custom = self.table.find("custom_fields")
        if custom is not None:
            return f"json_extract({quote_ident(custom)}, {self.bind('$.' + name)})", None, "any"
        available = sorted(set(self.fields) | set(self.table.columns))
        raise FieldedError(f"unknown field {name!r}; available fields: {', '.join(available)}")

    def literal(self, token: tuple[str, str], column: str | None, kind: str) -> Any:
        quoted, text = token[0] == "text", token[1]
        value: Any = text
        if not quoted:
            lowered = text.lower()
            if lowered in ("true", "false"):
                value = lowered == "true"
            elif re.fullmatch(r"-?\d+", text):
                value = int(text)
            elif re.fullmatch(r"-?\d+\.\d+", text):
                value = float(text)
        if kind == "bool" and not isinstance(value, bool):
            if str(value).lower() in ("true", "false", "1", "0"):
                value = str(value).lower() in ("true", "1")
            else:
                raise FieldedError(f"{text!r} is not true or false")
        if kind == "int" and not isinstance(value, bool) and isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
            value = int(value.strip())
        if column is not None and self.convert is not None and kind in ("bool",):
            value = self.convert(column, value)
        return value

    def condition(self, name: str, operator: str, token: tuple[str, str]) -> str:
        expression, column, kind = self.target(name)
        is_null = token[0] == "word" and token[1].lower() == "null"
        if kind == "contains":
            if operator != ":":
                raise FieldedError(f"{name} can only be compared with ':'")
            if is_null:
                return f"({expression} IS NULL OR {expression} IN ('', '[]'))"
            value = self.literal(token, None, "any")
            return f"EXISTS (SELECT 1 FROM json_each(CASE WHEN json_valid({expression}) THEN {expression} ELSE '[]' END) WHERE lower(CAST(value AS TEXT)) = lower(CAST({self.bind(value)} AS TEXT)))"
        if is_null:
            if operator != ":":
                raise FieldedError("null can only be used with ':'")
            return f"({expression} IS NULL OR {expression} = '')"
        value = self.literal(token, column, kind)
        comparison = {":": "=", ":>": ">=", ":<": "<="}[operator]
        if kind in ("timestamp", "date") or (isinstance(value, str) and _DATE_ONLY.match(value) and kind in ("any", "text") and column is not None and column.endswith(("_at", "_date", "_on"))):
            if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}", value):
                raise FieldedError(f"{name} needs a date such as '2024-03-01'")
            if _DATE_ONLY.match(value):
                return f"substr({expression}, 1, 10) {comparison} {self.bind(value)}"
            return f"replace(substr({expression}, 1, 19), ' ', 'T') {comparison} {self.bind(value[:19].replace(' ', 'T'))}"
        if isinstance(value, str) and comparison == "=":
            return f"lower(CAST({expression} AS TEXT)) = lower({self.bind(value)})"
        if isinstance(value, bool):
            value = int(value)
        return f"{expression} {comparison} {self.bind(value)}"


def fielded_filter_sql(
    text: str,
    table: Table,
    *,
    fields: Mapping[str, Any] | None = None,
    only: list[str] | None = None,
    prefix: str = "q",
    convert: Callable[[str, Any], Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """``"status:2 AND tag:'vip'"`` → ``(sql, params)`` for a WHERE clause on ``table``.

    ``fields`` maps query field names to something other than the column of the same name:

    * ``"tag": {"column": "tags", "contains": true}`` — membership in a JSON list column
    * ``"domain": {"column": "domains", "contains": true}``
    * ``"plan": {"column": "custom_fields", "json": "$.plan"}`` — a value inside a JSON object column
    * ``"email": {"column": "user_id", "via": {"table": "users", "key": "id", "column": "email"}}`` —
      a column of the record that ``user_id`` refers to
    * ``"agent": "responder_id"`` — simply another column

    ``only`` restricts the query to the listed fields (plus the aliases); by default every column works.
    """
    stripped = text.strip()
    if len(stripped) >= 2 and stripped[0] == stripped[-1] == '"' and stripped.count('"') == 2:
        stripped = stripped[1:-1]  # the whole query wrapped in double quotes, as the product's API documents it
    if not stripped:
        raise FieldedError("the query is empty")
    parser = _Parser(stripped, table, fields, prefix, convert, frozenset(only) if only is not None else None)
    return parser.parse(), parser.params
