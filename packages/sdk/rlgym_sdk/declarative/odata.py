"""A practical subset of OData query options (``$filter``, ``$orderby``) translated to SQL.

Supported in ``$filter``: ``eq ne gt ge lt le``, ``and or not``, parentheses, ``in (…)``,
``contains() startswith() endswith() substringof()``, ``tolower() toupper()``, string / number /
boolean / ``null`` / date-time literals, and one level of navigation (``person/fullName``) through a
foreign key. Property names may be written in camelCase or snake_case.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import Any

from ..database import quote_ident
from .schema import Table, snake


class ODataError(ValueError):
    """The expression cannot be understood. Shown to the agent as a validation error."""


_TOKEN = re.compile(
    r"""\s*(?:
        (?P<string>'(?:[^']|'')*')
      | (?P<guid>[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})
      | (?P<datetime>\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?)
      | (?P<number>-?\d+(?:\.\d+)?)
      | (?P<punct>[(),])
      | (?P<name>[A-Za-z_@$][\w./]*)
    )""",
    re.VERBOSE,
)
_COMPARE = {"eq": "=", "ne": "!=", "gt": ">", "ge": ">=", "lt": "<", "le": "<="}
_BOOLEAN_FUNCTIONS = {"contains", "startswith", "endswith", "substringof"}
_VALUE_FUNCTIONS = {"tolower": "LOWER", "toupper": "UPPER", "trim": "TRIM", "length": "LENGTH", "date": "date"}


def _tokens(text: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    position = 0
    while position < len(text):
        if text[position:].strip() == "":
            break
        match = _TOKEN.match(text, position)
        if not match or match.end() == position:
            raise ODataError(f"unexpected text at position {position + 1}: {text[position:position + 20]!r}")
        kind = match.lastgroup or ""
        found.append((kind, match.group(kind)))
        position = match.end()
    return found


class _Operand:
    def __init__(self, sql: str, *, kind: str = "value", column: str | None = None, value: Any = None, literal: bool = False, owner: str | None = None) -> None:
        self.sql = sql
        self.kind = kind  # column kind ("datetime", "bool", …) or "value"
        self.column = column
        self.owner = owner  # the table a navigated property (person/status) belongs to; None = the listed table
        self.value = value
        self.literal = literal


class _Parser:
    def __init__(
        self,
        text: str,
        table: Table,
        schema_tables: dict[str, Table] | None,
        prefix: str,
        convert: Callable[..., Any] | None,
        computed: Mapping[str, Any] | None = None,
    ) -> None:
        self.items = _tokens(text)
        self.index = 0
        self.table = table
        self.tables = schema_tables or {}
        self.prefix = prefix
        self.convert = convert
        self.computed = {snake(str(name)): value for name, value in (computed or {}).items()}
        self.params: dict[str, Any] = {}

    # -- token helpers ------------------------------------------------------
    def peek(self) -> tuple[str, str] | None:
        return self.items[self.index] if self.index < len(self.items) else None

    def take(self) -> tuple[str, str]:
        item = self.peek()
        if item is None:
            raise ODataError("the expression ends unexpectedly")
        self.index += 1
        return item

    def word(self, *words: str) -> bool:
        item = self.peek()
        if item and item[0] == "name" and item[1].lower() in words:
            self.index += 1
            return True
        return False

    def punct(self, symbol: str) -> bool:
        item = self.peek()
        if item and item[0] == "punct" and item[1] == symbol:
            self.index += 1
            return True
        return False

    def expect(self, symbol: str) -> None:
        if not self.punct(symbol):
            item = self.peek()
            raise ODataError(f"expected {symbol!r}" + (f" before {item[1]!r}" if item else " at the end"))

    def bind(self, value: Any) -> str:
        name = f"{self.prefix}{len(self.params)}"
        self.params[name] = value
        return f":{name}"

    # -- grammar ------------------------------------------------------------
    def parse(self) -> str:
        sql = self.or_expr()
        if self.peek() is not None:
            raise ODataError(f"unexpected {self.peek()[1]!r}")  # type: ignore[index]
        return sql

    def or_expr(self) -> str:
        parts = [self.and_expr()]
        while self.word("or"):
            parts.append(self.and_expr())
        return parts[0] if len(parts) == 1 else "(" + " OR ".join(parts) + ")"

    def and_expr(self) -> str:
        parts = [self.not_expr()]
        while self.word("and"):
            parts.append(self.not_expr())
        return parts[0] if len(parts) == 1 else "(" + " AND ".join(parts) + ")"

    def not_expr(self) -> str:
        if self.word("not"):
            return f"NOT ({self.not_expr()})"
        return self.primary()

    def primary(self) -> str:
        item = self.peek()
        if item is None:
            raise ODataError("the expression ends unexpectedly")
        if item == ("punct", "("):
            self.take()
            sql = self.or_expr()
            self.expect(")")
            return f"({sql})"
        if item[0] == "name" and item[1].lower() in _BOOLEAN_FUNCTIONS and self._next_is("("):
            sql = self.boolean_function()
            # ``contains(name,'x') eq true`` is legal OData.
            if self.word("eq"):
                kind, value = self.take()
                if kind == "name" and value.lower() == "false":
                    return f"NOT ({sql})"
            return sql
        return self.comparison()

    def _next_is(self, symbol: str) -> bool:
        return self.index + 1 < len(self.items) and self.items[self.index + 1] == ("punct", symbol)

    def boolean_function(self) -> str:
        name = self.take()[1].lower()
        self.expect("(")
        first = self.operand()
        self.expect(",")
        second = self.operand()
        self.expect(")")
        if name == "substringof":
            first, second = second, first
        if not second.literal or not isinstance(second.value, str):
            raise ODataError(f"{name}() needs a text value as its second argument")
        text = second.value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = {"contains": f"%{text}%", "substringof": f"%{text}%", "startswith": f"{text}%", "endswith": f"%{text}"}[name]
        return f"{first.sql} LIKE {self.bind(pattern)} ESCAPE '\\'"

    def comparison(self) -> str:
        left = self.operand()
        kind, operator = self.take()
        operator = operator.lower()
        if kind != "name" or (operator not in _COMPARE and operator != "in"):
            raise ODataError(f"expected a comparison (eq, ne, gt, ge, lt, le, in) but found {operator!r}")
        if operator == "in":
            self.expect("(")
            values = [self.operand()]
            while self.punct(","):
                values.append(self.operand())
            self.expect(")")
            return f"{left.sql} IN ({', '.join(self.literal_sql(value, left) for value in values)})"
        right = self.operand()
        if right.literal and right.value is None:
            if operator not in ("eq", "ne"):
                raise ODataError("null can only be compared with eq or ne")
            return f"{left.sql} IS {'NOT ' if operator == 'ne' else ''}NULL"
        if left.literal and not right.literal:
            left, right = right, left
            operator = {"gt": "lt", "ge": "le", "lt": "gt", "le": "ge"}.get(operator, operator)
        if left.kind in ("datetime", "date") and right.literal and isinstance(right.value, str):
            function = "date" if left.kind == "date" else "datetime"
            return f"{function}({left.sql}) {_COMPARE[operator]} {function}({self.bind(right.value)})"
        return f"{left.sql} {_COMPARE[operator]} {self.literal_sql(right, left) if right.literal else right.sql}"

    def literal_sql(self, operand: _Operand, other: _Operand) -> str:
        if not operand.literal:
            return operand.sql
        value = operand.value
        if other.column is not None and self.convert is not None:
            value = self.convert(other.column, value) if other.owner is None else self.convert(other.column, value, other.owner)
        elif isinstance(value, bool):
            value = int(value)
        return self.bind(value)

    def operand(self) -> _Operand:
        kind, value = self.take()
        if kind == "string":
            return _Operand("", value=value[1:-1].replace("''", "'"), literal=True)
        if kind in ("guid", "datetime"):
            return _Operand("", value=value, literal=True)
        if kind == "number":
            return _Operand("", value=float(value) if "." in value else int(value), literal=True)
        if kind != "name":
            raise ODataError(f"unexpected {value!r}")
        lowered = value.lower()
        if lowered in ("true", "false"):
            return _Operand("", value=lowered == "true", literal=True)
        if lowered == "null":
            return _Operand("", value=None, literal=True)
        if lowered in _VALUE_FUNCTIONS and self.punct("("):
            inner = self.operand()
            self.expect(")")
            if inner.literal:
                raise ODataError(f"{value}() needs a field")
            return _Operand(f"{_VALUE_FUNCTIONS[lowered]}({inner.sql})", kind="date" if lowered == "date" else "value")
        return self.property(value.lstrip("$@"))

    def property(self, path: str) -> _Operand:
        derived = self.computed.get(snake(path))
        if derived is not None:
            # A field the table does not store, worked out by an expression the gym package wrote.
            if isinstance(derived, Mapping):
                return _Operand(f"({derived['sql']})", kind=str(derived.get("kind") or "value"))
            return _Operand(f"({derived})")
        column = self.table.find(path) or self.table.find(snake(path.replace("/", "_").replace(".", "_")))
        if column:
            return _Operand(f"{quote_ident(self.table.name)}.{quote_ident(column)}", kind=self.table.columns[column].kind, column=column)
        head, _, tail = path.replace(".", "/").partition("/")
        if tail:
            link = self.table.find(f"{snake(head)}_id") or self.table.find(head)
            if link and link in self.table.fks and self.table.fks[link][0] in self.tables:
                parent = self.tables[self.table.fks[link][0]]
                target = parent.find(tail) or parent.find(snake(tail.replace("/", "_")))
                if target:
                    sql = (
                        f"(SELECT {quote_ident(target)} FROM {quote_ident(parent.name)} "
                        f"WHERE {quote_ident(parent.name)}.{quote_ident(self.table.fks[link][1])} = {quote_ident(self.table.name)}.{quote_ident(link)})"
                    )
                    return _Operand(sql, kind=parent.columns[target].kind, column=target, owner=parent.name)
        raise ODataError(f"{path!r} is not a field of a {self.table.label}")


def odata_filter_sql(
    text: str,
    table: Table,
    *,
    tables: dict[str, Table] | None = None,
    prefix: str = "o",
    convert: Callable[..., Any] | None = None,
    computed: Mapping[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """``"status eq 'Active' and startswith(fullName,'A')"`` → ``(sql, params)`` for a WHERE clause.

    ``convert(column, value)`` turns a literal into what the column stores; for a navigated property
    (``person/status``) it is called as ``convert(column, value, table_name)``. ``computed`` names
    fields the table does not store (``{"isActive": "<SQL expression>"}``); the expressions come from
    the gym package, never from the caller.
    """
    if not text.strip():
        return "1 = 1", {}
    parser = _Parser(text, table, tables, prefix, convert, computed)
    return parser.parse(), parser.params


def odata_orderby_sql(text: str, table: Table) -> str:
    """``"fullName asc, createdAt desc"`` → ``ORDER BY`` terms."""
    parts = []
    for piece in text.split(","):
        words = piece.split()
        if not words or len(words) > 2:
            raise ODataError(f"cannot order by {piece.strip()!r}")
        column = table.find(words[0]) or table.find(snake(words[0].replace("/", "_")))
        if column is None:
            raise ODataError(f"{words[0]!r} is not a field of a {table.label}")
        direction = "ASC"
        if len(words) == 2:
            if words[1].lower() not in ("asc", "desc"):
                raise ODataError(f"order direction must be asc or desc, not {words[1]!r}")
            direction = words[1].upper()
        parts.append(f"{quote_ident(column)} {direction}")
    if not parts:
        raise ODataError("nothing to order by")
    return ", ".join(parts)
