"""Data-driven tools.

A gym can implement most of its tools without writing code. ``tools/bindings.json`` says, per tool,
*which operation on which table* the tool performs; the engine matches the tool's parameters to the
table's columns by name and does the rest (validation, look-ups, paging, sorting, id generation,
timestamps, clear errors)::

    {"tools": {
        "get_ticket":    {"op": "get",    "table": "tickets"},
        "list_tickets":  {"op": "list",   "table": "tickets"},
        "create_ticket": {"op": "create", "table": "tickets", "set": {"status": "open"}},
        "close_ticket":  {"op": "action", "table": "tickets", "when": {"status": ["open", "pending"]},
                          "set": {"status": "closed", "closed_at": "$now"}}}}

Anything with real business logic is a Python function in ``tools/handlers.py`` that receives a
:class:`~rlgym_sdk.declarative.toolkit.Toolkit` and may still call the generic operations.

Bindings are resolved against the database a call actually runs on, so the same gym works on every
seed database that has its schema.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from ..context import ToolContext, page_meta
from ..database import quote_ident
from ..errors import ToolError, conflict, invalid_transition, not_found, validation_error
from .fielded import FieldedError, fielded_filter_sql
from .odata import ODataError, odata_filter_sql, odata_orderby_sql
from .schema import DbSchema, Table, fingerprint, plural, read_schema, snake
from .toolkit import Toolkit

READ_OPS = frozenset({"get", "list", "count", "aggregate"})
WRITE_OPS = frozenset({"create", "update", "delete", "action"})
OPS = READ_OPS | WRITE_OPS | {"handler"}

PAGE_NAMES = {"page", "page_number", "page_no"}
SIZE_NAMES = {"per_page", "page_size", "limit", "top", "max_results", "page_limit"}
OFFSET_NAMES = {"offset", "skip"}
SORT_NAMES = {"order_by", "sort_by", "sort", "orderby", "sort_field"}
DIRECTION_NAMES = {"order_direction", "order_type", "sort_order", "sort_direction", "direction", "order"}
SEARCH_NAMES = {"q", "query", "search", "term", "search_term", "keyword", "keywords", "search_text"}
SEARCH_COLUMNS = (
    "name", "title", "subject", "short_description", "description", "first_name", "last_name", "full_name",
    "display_name", "email", "number", "code", "label", "summary", "descriptor",
)
#: ``<column><suffix>`` parameters that compare instead of testing equality.
RANGE_SUFFIXES = (
    ("_after", "gt"), ("_before", "lt"), ("_since", "gte"), ("_until", "lte"), ("_from", "gte"), ("_to", "lte"),
    ("_gte", "gte"), ("_lte", "lte"), ("_gt", "gt"), ("_lt", "lt"), ("_min", "gte"), ("_max", "lte"),
    ("_on_or_after", "gte"), ("_on_or_before", "lte"), ("_like", "like"), ("_contains", "like"), ("_not", "ne"),
)
RANGE_PREFIXES = (("min_", "gte"), ("max_", "lte"), ("from_", "gte"), ("to_", "lte"), ("start_", "gte"), ("end_", "lte"))
TIME_COLUMN_FORMS = ("{}", "{}_at", "{}_on", "{}_date", "{}_time", "sys_{}_on", "date_{}", "{}_timestamp")
COMPARISONS = {"eq": "=", "ne": "!=", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}
_TIME_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$")
_SHIFTED = re.compile(r"^\$(?P<base>now|today)(?P<sign>[+-])(?P<n>\d+)(?P<unit>[dhm])$")
_SORT_PART = re.compile(r"^\s*(?P<minus>-)?(?P<name>[A-Za-z_][\w./]*)\s*(?P<dir>asc|desc|ASC|DESC|ascending|descending)?\s*$")


class BindingError(Exception):
    """``bindings.json`` does not fit the tools or the database. A gym bug, never an agent error."""

    def __init__(self, problems: list[str] | str) -> None:
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


# --------------------------------------------------------------------------- plans
@dataclass
class Arg:
    """What one tool parameter means for the operation."""

    param: str
    role: str  # key | filter | set | fields | children | page | size | offset | sort | direction | search | total | select | expand | odata_filter | odata_orderby | ignore
    column: str | None = None
    cmp: str = "eq"
    options: dict[str, Any] = field(default_factory=dict)

    def describe(self) -> str:
        if self.role in ("filter", "key"):
            sign = {"eq": "=", "ieq": "≈", "in": "∈", "like": "~", "prefix": "^", "json_contains": "∋"}.get(self.cmp) or COMPARISONS.get(self.cmp, self.cmp)
            shown = f"{self.column}{sign}{self.param}" if self.column != self.param or self.cmp != "eq" else self.param
            return f"{shown} (by name)" if self.options.get("by") else shown
        if self.role == "set":
            shown = self.param if self.column == self.param else f"{self.column}←{self.param}"
            return f"{shown} (by name)" if self.options.get("by") else shown
        return f"{self.param}:{self.role}"


@dataclass
class Plan:
    tool: str
    op: str
    spec: dict[str, Any]
    table: Table | None = None
    args: dict[str, Arg] = field(default_factory=dict)
    keys: list[str] = field(default_factory=list)
    result: str = "result"
    paginated: bool = False

    def describe(self) -> str:
        if self.op == "handler":
            return f"handler {self.spec.get('handler') or self.tool}"
        groups: dict[str, list[str]] = {}
        for arg in self.args.values():
            group = {"key": "by", "filter": "where", "set": "set", "fields": "set", "children": "children"}.get(arg.role, arg.role)
            groups.setdefault(group, []).append(arg.describe() if group in ("by", "where", "set") else arg.param)
        detail = "; ".join(f"{name} {', '.join(values)}" for name, values in groups.items())
        extra = "".join(f"; {key} {json.dumps(self.spec[key], ensure_ascii=False)}" for key in ("where", "when", "set", "defaults", "group_by", "measure", "soft", "cascade") if self.spec.get(key))
        return f"{self.op} {self.table.name if self.table else '-'}" + (f": {detail}" if detail else "") + extra


def _param_kind(schema: Mapping[str, Any] | None) -> str:
    """``array`` ``object`` ``boolean`` ``integer`` ``number`` ``string`` or ``any`` for a JSON-Schema fragment."""
    if not isinstance(schema, Mapping):
        return "any"
    kind = schema.get("type")
    if isinstance(kind, list):
        kinds = [item for item in kind if item != "null"]
        kind = kinds[0] if len(kinds) == 1 else None
    if kind is None:
        for key in ("anyOf", "oneOf"):
            kinds = {_param_kind(option) for option in schema.get(key) or [] if option.get("type") != "null"}
            if len(kinds) == 1:
                return kinds.pop()
        if "properties" in schema:
            return "object"
        if "items" in schema:
            return "array"
        return "any"
    return str(kind)


def match_column(table: Table, name: str) -> str | None:
    """The column a parameter called ``name`` most plausibly refers to."""
    found = table.find(name)
    if found:
        return found
    key = snake(name)
    if key in ("id", f"{table.label}_id", f"{snake(table.name)}_id") and table.key:
        return table.key
    if key.endswith("_id") and table.find(key[:-3]):
        return table.find(key[:-3])
    if table.find(f"{key}_id"):
        return table.find(f"{key}_id")
    for suffix in ("_list", "_ids", "s", "es"):
        if key.endswith(suffix) and len(key) > len(suffix) + 1:
            base = key[: -len(suffix)]
            for candidate in (base, f"{base}_id"):
                if table.find(candidate):
                    return table.find(candidate)
    if key.endswith("ies") and table.find(key[:-3] + "y"):
        return table.find(key[:-3] + "y")
    return None


def column_for(table: Table, name: str, *, reading: bool = True) -> tuple[str, str] | None:
    """``(column, comparison)`` a parameter would use on ``table`` — or ``None`` if nothing fits."""
    column = match_column(table, name)
    if column is not None:
        return column, "eq"
    return _range_match(table, snake(name)) if reading else None


def is_control_parameter(name: str) -> bool:
    """Paging, sorting, searching and projection parameters: they never name a column."""
    key = snake(name)
    return key in PAGE_NAMES | SIZE_NAMES | OFFSET_NAMES | SORT_NAMES | DIRECTION_NAMES | SEARCH_NAMES | {"count", "select", "expand", "filter", "fields", "include"}


def _time_column(table: Table, base: str) -> str | None:
    for form in TIME_COLUMN_FORMS:
        found = table.find(form.format(base))
        if found:
            return found
    return None


def _range_match(table: Table, key: str) -> tuple[str, str] | None:
    for suffix, cmp in RANGE_SUFFIXES:
        if key.endswith(suffix) and len(key) > len(suffix):
            base = key[: -len(suffix)]
            column = match_column(table, base) or _time_column(table, base)
            if column:
                return column, cmp
    for prefix, cmp in RANGE_PREFIXES:
        if key.startswith(prefix) and len(key) > len(prefix):
            base = key[len(prefix):]
            column = match_column(table, base) or _time_column(table, base)
            if column:
                return column, cmp
    return None


def _explicit_arg(param: str, raw: Any, table: Table | None, tool: str, problems: list[str]) -> Arg | None:
    """An ``args`` override: ``"column"``, ``{"column", "cmp"}``, ``{"role": …}``, ``{"fields": …}`` or ``{"children": …}``."""
    if raw is None or raw is False or raw == "ignore":
        return Arg(param, "ignore")
    if isinstance(raw, str):
        raw = {"column": raw}
    if not isinstance(raw, Mapping):
        problems.append(f"{tool}: args.{param} must be a column name or an object")
        return None
    options = {key: value for key, value in raw.items() if key not in ("column", "cmp", "role")}
    if "fields" in raw:
        role = "fields"
    elif "children" in raw:
        role = "children"
    else:
        role = str(raw.get("role") or ("filter" if "cmp" in raw else ""))
    column = raw.get("column")
    if column is not None and table is not None:
        real = table.find(str(column))
        if real is None:
            problems.append(f"{tool}: args.{param} refers to column {column!r}, which table {table.name!r} does not have")
            return None
        column = real
    if role == "fields" and table is not None:
        for sub, target in (raw["fields"] or {}).items():
            if table.find(str(target)) is None:
                problems.append(f"{tool}: args.{param}.fields.{sub} refers to missing column {target!r} of {table.name!r}")
    return Arg(param, role, column, str(raw.get("cmp") or "eq"), options)


def build_plan(
    tool: str,
    spec: Mapping[str, Any],
    definition: Mapping[str, Any],
    schema: DbSchema,
    table_options: Mapping[str, Any] | None = None,
) -> Plan:
    """Fit one tool's binding to the database. Raises :class:`BindingError` listing every misfit."""
    op = str(spec.get("op") or "")
    if op not in OPS:
        raise BindingError(f"{tool}: unknown op {op!r} (expected one of {', '.join(sorted(OPS))})")
    plan = Plan(tool=tool, op=op, spec=dict(spec), paginated=bool(definition.get("paginated")))
    if op == "handler":
        return plan
    table_name = spec.get("table")
    if not table_name or table_name not in schema.tables:
        raise BindingError(f"{tool}: table {table_name!r} does not exist in this database")
    table = plan.table = schema.tables[table_name]
    input_schema = definition.get("input_schema") or {}
    properties: Mapping[str, Any] = input_schema.get("properties") or {}
    required = set(input_schema.get("required") or [])
    overrides: Mapping[str, Any] = spec.get("args") or {}
    ignored = set(spec.get("ignore") or [])
    problems: list[str] = []
    unknown = [name for name in list(overrides) + list(ignored) if name not in properties]
    if unknown:
        problems.append(f"{tool}: binding mentions parameter(s) the tool does not have: {', '.join(sorted(set(unknown)))}")

    declared_keys = spec.get("key")
    if isinstance(declared_keys, str):
        declared_keys = [declared_keys]
    reading = op in ("list", "count", "aggregate") or (op == "delete" and spec.get("match") == "filters")

    for param, param_schema in properties.items():
        key = snake(param)
        kind = _param_kind(param_schema)
        if param in ignored:
            plan.args[param] = Arg(param, "ignore")
            continue
        if param in overrides:
            arg = _explicit_arg(param, overrides[param], table, tool, problems)
            if arg is None:
                continue
            if not arg.role:
                arg.role = "filter" if reading else "set"
            if arg.role in ("filter", "set", "key") and arg.column is None:
                arg.column = match_column(table, param)
                if arg.column is None:
                    problems.append(f"{tool}: args.{param} needs a 'column'")
                    continue
            if arg.role == "filter" and arg.cmp == "eq" and kind == "array":
                arg.cmp = "in"
            plan.args[param] = arg
            continue
        if declared_keys and param in declared_keys:
            column = match_column(table, param)
            if column is None:
                problems.append(f"{tool}: key parameter {param!r} matches no column of {table.name!r}")
            else:
                plan.args[param] = Arg(param, "key", column, _default_cmp(table, column, kind))
            continue
        if reading or op == "get":
            if key in PAGE_NAMES and kind in ("integer", "number", "any"):
                plan.args[param] = Arg(param, "page")
                continue
            if (key in SIZE_NAMES or (key == "count" and kind == "integer")) and kind in ("integer", "number", "any"):
                plan.args[param] = Arg(param, "size")
                continue
            if key in OFFSET_NAMES and kind in ("integer", "number", "any"):
                plan.args[param] = Arg(param, "offset")
                continue
            if key == "count" and kind == "boolean":
                plan.args[param] = Arg(param, "total")
                continue
            if key in DIRECTION_NAMES and _is_direction(param_schema):
                plan.args[param] = Arg(param, "direction")
                continue
            if key in SORT_NAMES or (key in DIRECTION_NAMES and match_column(table, param) is None):
                plan.args[param] = Arg(param, "odata_orderby" if spec.get("odata") else "sort")
                continue
            if spec.get("odata") and key in ("filter", "filter_param"):
                plan.args[param] = Arg(param, "odata_filter")
                continue
            if key in ("select", "fields") and kind in ("string", "array", "any") and match_column(table, param) is None:
                plan.args[param] = Arg(param, "select")
                continue
            if key in ("expand", "include") and match_column(table, param) is None:
                plan.args[param] = Arg(param, "expand")
                continue
            if key in SEARCH_NAMES and match_column(table, param) is None:
                plan.args[param] = Arg(param, "search")
                continue
        column = match_column(table, param)
        if column is not None:
            if reading:
                plan.args[param] = Arg(param, "filter", column, _default_cmp(table, column, kind))
            elif op == "get":
                plan.args[param] = Arg(param, "key", column, _default_cmp(table, column, kind))
            else:
                plan.args[param] = Arg(param, "set", column)
            continue
        if reading:
            ranged = _range_match(table, key)
            if ranged:
                plan.args[param] = Arg(param, "filter", ranged[0], ranged[1])
                continue
        looked_up = _lookup_arg(param, table, table_options)
        if looked_up is not None and (reading or op == "get"):
            looked_up.role = "filter" if reading else "key"
            plan.args[param] = looked_up
            continue
        problems.append(f"{tool}: parameter {param!r} matches no column of {table.name!r} — map it under 'args' or list it under 'ignore'")

    # -- which parameters identify the row ---------------------------------------------
    if op in ("get", "update", "action") or (op == "delete" and not reading):
        if declared_keys:
            plan.keys = [param for param in declared_keys if param in plan.args]
            for param in plan.keys:
                plan.args[param].role = "key"
        elif op == "get":
            plan.keys = [param for param, arg in plan.args.items() if arg.role == "key"]
        else:
            candidates = [param for param, arg in plan.args.items() if arg.role == "set" and arg.column in table.pk]
            if not candidates:
                candidates = [param for param, arg in plan.args.items() if arg.role == "set" and param in required][:1]
            for param in candidates:
                plan.args[param].role = "key"
                plan.args[param].cmp = _default_cmp(table, plan.args[param].column or "", _param_kind(properties.get(param)))
            plan.keys = candidates
        if not plan.keys and not spec.get("where"):
            problems.append(f"{tool}: cannot tell which parameter identifies the {table.label} — add 'key'")

    for column in list(spec.get("set") or {}) + list(spec.get("defaults") or {}) + list(spec.get("when") or {}) + list(spec.get("where") or {}) + list(spec.get("group_by") or []):
        if not table.has(str(column)):
            problems.append(f"{tool}: column {column!r} is not in table {table.name!r}")
    if any(arg.role == "search" for arg in plan.args.values()) and not _search_columns(plan, table_options):
        problems.append(f"{tool}: has a search parameter but table {table.name!r} has no searchable text column — add 'search'")
    for name, include in (spec.get("include") or {}).items():
        other = include.get("table") if isinstance(include, Mapping) else None
        if other not in schema.tables:
            problems.append(f"{tool}: include.{name} refers to missing table {other!r}")
    for child in spec.get("cascade") or []:
        child_table, _, child_column = str(child).partition(".")
        if child_table not in schema.tables or child_column not in schema.tables[child_table].columns:
            problems.append(f"{tool}: cascade entry {child!r} must be written table.column and name an existing column")
    if problems:
        raise BindingError(problems)

    default_result = table.label if op in ("get", "create", "update", "action") else plural(table.label)
    named = spec.get("result") or (table_options or {}).get(table.name, {}).get("label" if op != "list" else "plural") or default_result
    plan.result = re.sub(r"[^A-Za-z0-9_]+", "_", str(named)).strip("_")  # "time off request" → time_off_request
    return plan


def _lookup_arg(param: str, table: Table, table_options: Mapping[str, Any] | None) -> Arg | None:
    """A parameter named like one of the table's looked-up columns (table option ``lookup``).

    ``contacts`` may show an ``email`` that really lives on the user record ``user_id`` points at;
    a filter or key parameter ``email`` then selects the contacts whose user has that e-mail.
    """
    lookups = ((table_options or {}).get(table.name) or {}).get("lookup") or {}
    entry = lookups.get(param) or next((value for name, value in lookups.items() if snake(name) == snake(param)), None)
    if not isinstance(entry, Mapping):
        return None
    via = table.find(str(entry.get("via")))
    if via is None:
        return None
    target = entry.get("table") or (table.fks.get(via) or (None, None))[0]
    return Arg(param, "filter", via, "eq", {"by": [str(entry["column"])], "table": target, "strict": True})


def _default_cmp(table: Table, column: str, kind: str) -> str:
    if kind == "array":
        return "in"
    name = column.lower()
    if name == "email" or name.endswith("_email"):
        return "ieq"
    return "eq"


def _is_direction(schema: Mapping[str, Any] | None) -> bool:
    values = (schema or {}).get("enum")
    return bool(values) and {str(value).lower() for value in values} <= {"asc", "desc", "ascending", "descending"}


def _search_columns(plan: Plan, table_options: Mapping[str, Any] | None) -> list[str]:
    table = plan.table
    assert table is not None
    configured = plan.spec.get("search") or ((table_options or {}).get(table.name) or {}).get("search")
    if configured:
        return [table.find(str(column)) or str(column) for column in configured]
    return [table.columns[name].name for name in (table.find(candidate) for candidate in SEARCH_COLUMNS) if name and table.columns[name].kind == "text"]


# --------------------------------------------------------------------------- execution helpers
def resolve_value(tk: Toolkit, value: Any, arguments: Mapping[str, Any], table: str | None = None, column: str | None = None) -> Any:
    """``$now`` ``$today`` ``$principal.id`` ``$principal.<field>`` ``$arg.<param>`` ``$null`` — or the literal itself."""
    if not isinstance(value, str) or not value.startswith("$"):
        return value
    if value == "$now":
        return tk.now(table, column)
    if value == "$today":
        return tk.today()
    shifted = _SHIFTED.match(value)
    if shifted:
        amount = int(shifted.group("n")) * (1 if shifted.group("sign") == "+" else -1)
        delta = timedelta(**{{"d": "days", "h": "hours", "m": "minutes"}[shifted.group("unit")]: amount})
        return tk.now(table, column, shift=delta) if shifted.group("base") == "now" else (tk.ctx.now() + delta).strftime("%Y-%m-%d")
    if value == "$null":
        return None
    if value == "$principal.id":
        return tk.principal_id()
    if value.startswith("$principal."):
        return tk.principal.record.get(value.split(".", 1)[1])
    if value.startswith("$arg."):
        return arguments.get(value.split(".", 1)[1])
    return value


class _Where:
    def __init__(self) -> None:
        self.clauses: list[str] = []
        self.params: dict[str, Any] = {}

    def bind(self, value: Any) -> str:
        name = f"p{len(self.params)}"
        self.params[name] = value
        return f":{name}"

    def add(self, clause: str) -> None:
        self.clauses.append(clause)

    @property
    def sql(self) -> str:
        return " AND ".join(f"({clause})" for clause in self.clauses) or "1 = 1"


def _condition(tk: Toolkit, where: _Where, table: Table, column: str, cmp: str, value: Any, param: str) -> None:
    ident = quote_ident(column)
    kind = table.columns[column].kind
    if value is None:
        where.add(f"{ident} IS NULL")
        return
    if cmp == "isnull":
        where.add(f"{ident} IS NULL" if value else f"{ident} IS NOT NULL")
        return
    if cmp == "in" or (cmp in ("eq", "ieq") and isinstance(value, (list, tuple))):
        items = list(value) if isinstance(value, (list, tuple)) else [value]
        if not items:
            return
        names = ", ".join(where.bind(tk.to_db(table.name, column, item)) for item in items)
        where.add(f"{ident} IN ({names})")
        return
    if cmp in ("like", "prefix", "suffix"):
        text = str(value).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = {"like": f"%{text}%", "prefix": f"{text}%", "suffix": f"%{text}"}[cmp]
        where.add(f"{ident} LIKE {where.bind(pattern)} ESCAPE '\\'")
        return
    if cmp == "word_prefix":
        # Autocomplete matching: the text starts the value or one of its words ("jon" finds "John Jonz", "hn" does not).
        text = str(value).strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        first, later = where.bind(f"{text}%"), where.bind(f"% {text}%")
        where.add(f"(LOWER({ident}) LIKE {first} ESCAPE '\\' OR LOWER({ident}) LIKE {later} ESCAPE '\\')")
        return
    if cmp == "json_contains":
        where.add(f"EXISTS (SELECT 1 FROM json_each({ident}) WHERE json_each.value = {where.bind(value)})")
        return
    if cmp == "ieq":
        where.add(f"LOWER({ident}) = LOWER({where.bind(str(value))})")
        return
    if cmp == "date_eq":
        where.add(f"date({ident}) = date({where.bind(str(value))})")
        return
    if cmp not in COMPARISONS:
        raise BindingError(f"unknown comparison {cmp!r} for parameter {param!r}")
    if cmp in ("gt", "gte", "lt", "lte") and kind in ("datetime", "date"):
        if not isinstance(value, str) or not _TIME_VALUE.match(value.strip()):
            raise validation_error(f"{param} must be a date or date-time such as 2026-01-31 or 2026-01-31T09:00:00Z.", field=param, value=value)
        function = "date" if kind == "date" else "datetime"
        where.add(f"{function}({ident}) {COMPARISONS[cmp]} {function}({where.bind(value.strip())})")
        return
    where.add(f"{ident} {COMPARISONS[cmp]} {where.bind(tk.to_db(table.name, column, value))}")


def reference_keys(tk: Toolkit, table: Table, arg: Arg, value: Any, *, partial: bool = False) -> list[Any]:
    """Keys of the record(s) an argument names (``args.<param>.by``).

    Some tools take "Dana Lee" or "IT Support" where the table stores an id. The value is matched
    against the display name of the referenced table (or the column(s) listed under ``by``); a
    value that is already a valid key of that table is accepted as it is.
    """
    column = arg.column or ""
    target_name = arg.options.get("table") or (table.fks.get(column) or (None, None))[0]
    if not target_name or target_name not in tk.schema.tables:
        raise BindingError(f"args.{arg.param}: 'by' needs a column that references another table (or an explicit 'table')")
    target = tk.table(target_name)
    by = arg.options.get("by")
    if isinstance(by, (list, tuple)):
        columns = [target.find(str(name)) or str(name) for name in by]
    elif isinstance(by, str) and by != "display" and target.find(by):
        columns = [str(target.find(by))]
    else:
        columns = tk.display_columns(target_name)
    found: list[Any] = []
    for item in value if isinstance(value, (list, tuple)) else [value]:
        if item is None or item == "":
            continue
        key: Any = None
        if arg.options.get("strict"):
            pass  # the value is always a name (an e-mail address, a code …), never a key
        elif target.key and target.columns[target.key].kind == "int":
            if isinstance(item, int) and not isinstance(item, bool):
                key = item
            elif isinstance(item, str) and item.strip().isdigit():
                key = int(item.strip())
        elif target.key and isinstance(item, str):
            key = item
        if key is not None and tk.get(target_name, key) is not None:
            found.append(key)
            continue
        found.extend(tk.keys_by_name(target_name, item, columns=columns, partial=partial))
    return list(dict.fromkeys(found))


def _one_reference(tk: Toolkit, table: Table, arg: Arg, value: Any) -> Any:
    """Exactly one key per named record, for a value that is about to be stored."""

    def single(item: Any) -> Any:
        keys = reference_keys(tk, table, arg, item)
        target = arg.options.get("table") or table.fks[arg.column or ""][0]
        if not keys:
            raise not_found(tk.label(target), item)
        if len(keys) > 1:
            raise validation_error(f"{arg.param}: {len(keys)} {tk.table_options(target).get('plural') or tk.label(target) + 's'} are called {item!r}; pass the id instead.", field=arg.param, matches=keys[:10])
        return keys[0]

    if isinstance(value, (list, tuple)):
        return [single(item) for item in value]
    return single(value)


def _fixed_where(tk: Toolkit, plan: Plan, where: _Where, arguments: Mapping[str, Any]) -> None:
    table = plan.table
    assert table is not None
    scope = tk.scope_condition(table.name, where.bind)
    if scope:
        where.add(scope)
    _where_block(tk, where, table, {"where": plan.spec.get("where"), "sql": plan.spec.get("where_sql"), "params": plan.spec.get("where_params")}, arguments)


def _where_block(tk: Toolkit, where: _Where, table: Table, block: Mapping[str, Any], arguments: Mapping[str, Any]) -> None:
    """Fixed conditions: ``where`` (column → value, list, or ``{"cmp": value}``) and/or a ``sql`` condition.

    The SQL form is for what column/value pairs cannot say (``OR``, sub-queries); its named
    parameters come from ``params`` and accept the same ``$principal.id`` / ``$now-30d`` / ``$arg.x``
    expressions as everything else. It is part of the gym package, never of a tool call.
    """
    for column, value in (block.get("where") or {}).items():
        cmp = None
        if isinstance(value, Mapping) and len(value) == 1:
            cmp, value = next(iter(value.items()))
        resolved = resolve_value(tk, value, arguments, table.name, column)
        _condition(tk, where, table, column, cmp or ("in" if isinstance(resolved, list) else "eq"), resolved, column)
    sql = block.get("sql")
    for clause in [sql] if isinstance(sql, str) else list(sql or []):
        if ";" in clause:
            raise BindingError("a 'where_sql' condition must be a single SQL expression")
        renamed = str(clause)
        for name, value in (block.get("params") or {}).items():
            bound = where.bind(resolve_value(tk, value, arguments))
            renamed = re.sub(rf":{re.escape(name)}\b", bound, renamed)
        where.add(renamed)


def _preset(tk: Toolkit, where: _Where, table: Table, arg: Arg, value: Any, arguments: Mapping[str, Any], param: str) -> None:
    """A parameter that picks one of several named filters (``"role": "preset"``)."""
    presets: Mapping[str, Any] = arg.options.get("presets") or {}
    if value is None:
        chosen = arg.options.get("default")
    else:
        chosen = presets.get(str(value))
        if chosen is None:
            chosen = next((entry for name, entry in presets.items() if name.lower() == str(value).lower()), None)
        if chosen is None:
            raise validation_error(f"{param} must be one of: {', '.join(presets)}.", field=param, allowed=list(presets))
    if not chosen:
        return
    block = chosen if ("sql" in chosen or "where" in chosen) else {"where": chosen}
    _where_block(tk, where, table, block, arguments)


def _reference_or_condition(tk: Toolkit, where: _Where, table: Table, arg: Arg, value: Any, param: str) -> None:
    if not arg.options.get("by"):
        _condition(tk, where, table, arg.column or "", arg.cmp, value, param)
        return
    keys = reference_keys(tk, table, arg, value, partial=arg.cmp in ("like", "prefix", "suffix"))
    if keys:
        _condition(tk, where, table, arg.column or "", "in", keys, param)
    else:
        where.add("1 = 0")


def _filters(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> tuple[_Where, int]:
    """WHERE clause from the fixed ``where`` plus every supplied filter parameter. Returns it and the count of supplied filters."""
    table = plan.table
    assert table is not None
    where = _Where()
    _fixed_where(tk, plan, where, arguments)
    used = 0
    for param, arg in plan.args.items():
        value = arguments.get(param)
        if arg.role == "preset":
            _preset(tk, where, table, arg, value, arguments, param)
            used += value is not None
            continue
        if value is None:
            continue
        if arg.role in ("filter", "key"):
            _reference_or_condition(tk, where, table, arg, value, param)
            used += 1
        elif arg.role == "search":
            columns = _search_columns(plan, tk.options)
            text = str(value).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            name = where.bind(f"%{text}%")
            where.add(" OR ".join(f"{quote_ident(column)} LIKE {name} ESCAPE '\\'" for column in columns))
            used += 1
        elif arg.role == "fielded_filter":
            try:
                clause, params = fielded_filter_sql(
                    str(value),
                    table,
                    fields=arg.options.get("aliases"),
                    only=arg.options.get("only"),
                    prefix=f"q{len(where.params)}_",
                    convert=lambda column, item: tk.to_db(table.name, column, item),
                )
            except FieldedError as exc:
                raise validation_error(f"{param}: {exc}", field=param) from None
            where.params.update(params)
            where.add(clause)
            used += 1
        elif arg.role == "odata_filter":
            try:
                clause, params = odata_filter_sql(
                    str(value),
                    table,
                    tables=tk.schema.tables,
                    prefix=f"o{len(where.params)}_",
                    convert=lambda column, item, owner=None: tk.to_db(owner or table.name, column, item),
                    computed=arg.options.get("computed"),
                )
            except ODataError as exc:
                raise validation_error(f"{param}: {exc}", field=param) from None
            where.params.update(params)
            where.add(clause)
            used += 1
    return where, used


def _order(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> str:
    table = plan.table
    assert table is not None
    tie = ", ".join(quote_ident(column) for column in table.pk) or "rowid"
    direction = None
    sort_value = None
    for param, arg in plan.args.items():
        value = arguments.get(param)
        if value is None:
            continue
        if arg.role == "direction":
            direction = "DESC" if str(value).lower().startswith("desc") else "ASC"
        elif arg.role == "sort":
            sort_value = (param, value)
        elif arg.role == "odata_orderby":
            try:
                return f"{odata_orderby_sql(str(value), table)}, {tie}"
            except ODataError as exc:
                raise validation_error(f"{param}: {exc}", field=param) from None
    if sort_value is None:
        base = plan.spec.get("order") or tk.table_options(table.name).get("order")
        if base and direction and " " not in str(base).strip():
            return f"{quote_ident(table.find(str(base)) or str(base))} {direction}, {tie}"
        return f"{base}, {tie}" if base else (f"{tie} {direction}" if direction and len(table.pk) == 1 else tie)
    param, raw = sort_value
    sort_map: Mapping[str, str] = plan.spec.get("sort_map") or {}
    parts = []
    for piece in (raw if isinstance(raw, list) else str(raw).split(",")):
        match = _SORT_PART.match(str(piece))
        if not match:
            raise validation_error(f"{param}: cannot sort by {piece!r}.", field=param)
        name = match.group("name")
        way = "DESC" if match.group("minus") or (match.group("dir") or "").lower().startswith("desc") else (direction or "ASC")
        if match.group("dir") and match.group("dir").lower().startswith("asc"):
            way = "ASC"
        if name in sort_map:
            parts.append(f"{sort_map[name]} {way}")
            continue
        column = table.find(name)
        if column is None:
            allowed = sorted(set(sort_map) | set(table.columns))
            raise validation_error(f"{param}: cannot sort by {name!r}.", field=param, allowed=allowed[:40])
        parts.append(f"{quote_ident(column)} {way}")
    return ", ".join([*parts, tie])


def _paging(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """``{"limit", "offset", "page", "mode"}`` from whichever paging parameters the tool has."""
    limits = tk.ctx.limits
    maximum = int(plan.spec.get("max_limit") or limits.max_page_size)
    roles = {arg.role: param for param, arg in plan.args.items() if arg.role in ("page", "size", "offset")}
    size_param = roles.get("size")
    size = arguments.get(size_param) if size_param else None
    if size is None:
        size = plan.spec.get("default_limit") or (limits.default_page_size if roles else maximum)
    size = _whole(size, size_param or "limit")
    if size < 1 or size > maximum:
        raise validation_error(f"{size_param or 'limit'} must be between 1 and {maximum}.", field=size_param, maximum=maximum)
    if "page" in roles:
        raw_page = arguments.get(roles["page"])
        page = _whole(1 if raw_page is None else raw_page, roles["page"])
        if page < 1:
            raise validation_error(f"{roles['page']} must be 1 or more.", field=roles["page"])
        return {"mode": "page", "page": page, "limit": size, "offset": (page - 1) * size}
    offset = 0
    if "offset" in roles:
        raw_offset = arguments.get(roles["offset"])
        offset = _whole(0 if raw_offset is None else raw_offset, roles["offset"])
        if offset < 0:
            raise validation_error(f"{roles['offset']} must be 0 or more.", field=roles["offset"])
    return {"mode": "offset" if "offset" in roles else ("limit" if size_param else "all"), "page": None, "limit": size, "offset": offset}


def _whole(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise validation_error(f"{name} must be a whole number.", field=name)
    try:
        number = float(value)
    except ValueError:
        raise validation_error(f"{name} must be a whole number.", field=name) from None
    if not number.is_integer():
        raise validation_error(f"{name} must be a whole number.", field=name)
    return int(number)


def _selected(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> list[str] | None:
    table = plan.table
    assert table is not None
    for param, arg in plan.args.items():
        value = arguments.get(param)
        if arg.role != "select" or value in (None, "", []):
            continue
        names = value if isinstance(value, list) else [piece.strip() for piece in str(value).split(",") if piece.strip()]
        columns = []
        for name in names:
            column = table.find(str(name))
            if column is None:
                raise validation_error(f"{param}: {name!r} is not a field of a {table.label}.", field=param, available=sorted(table.columns)[:60])
            columns.append(column)
        return columns
    return None


def _expansions(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Related records to attach: the binding's ``include`` plus whatever an ``expand`` parameter asks for."""
    table = plan.table
    assert table is not None
    wanted: dict[str, dict[str, Any]] = {name: dict(value) for name, value in (plan.spec.get("include") or {}).items() if not value.get("on_request")}
    optional: Mapping[str, Any] = {name: value for name, value in (plan.spec.get("include") or {}).items() if value.get("on_request")}
    for param, arg in plan.args.items():
        value = arguments.get(param)
        if arg.role != "expand" or value in (None, "", []):
            continue
        names = value if isinstance(value, list) else _split_top(str(value))
        for piece in names:
            name, _, nested = str(piece).partition("(")
            name = name.strip()
            chosen: dict[str, Any] | None = None
            match = name if name in optional else next((key for key in optional if snake(key) == snake(name)), None)
            if match:
                name, chosen = match, dict(optional[match])
            else:
                column = table.find(f"{snake(name)}_id") or table.find(snake(name))
                if column and column in table.fks:
                    chosen = {"table": table.fks[column][0], "via": column}
                else:
                    child = next((child for child, _column, _target in tk.schema.referencing(table.name) if snake(child) in (snake(name), plural(snake(name)))), None)
                    if child:
                        fk = next(column for other, column, _target in tk.schema.referencing(table.name) if other == child)
                        chosen = {"table": child, "fk": fk}
            if chosen is None:
                available = sorted(optional) + sorted(re.sub(r"(_id|Id|ID)$", "", column) for column in table.fks)
                raise validation_error(f"{param}: {name!r} cannot be expanded for a {table.label}.", field=param, available=available)
            picked = re.search(r"\$?select\s*=\s*([^;)]*)", nested, flags=re.IGNORECASE)
            if picked and picked.group(1).strip():
                other = tk.table(chosen["table"])
                columns = []
                for wanted_column in picked.group(1).split(","):
                    real = other.find(wanted_column.strip())
                    if real is None:
                        raise validation_error(f"{param}: {wanted_column.strip()!r} is not a field of a {other.label}.", field=param, available=sorted(other.columns)[:60])
                    columns.append(real)
                chosen["columns"] = columns
            wanted[name] = chosen
    return wanted


def _split_top(text: str) -> list[str]:
    """Split on commas / semicolons that are not inside parentheses: ``a($select=x,y),b`` → two pieces."""
    pieces: list[str] = []
    depth = 0
    current = ""
    for character in text:
        if character == "(":
            depth += 1
        elif character == ")":
            depth = max(0, depth - 1)
        if character in ",;" and depth == 0:
            pieces.append(current)
            current = ""
        else:
            current += character
    pieces.append(current)
    return [piece.strip() for piece in pieces if piece.strip()]


def attach(tk: Toolkit, table: Table, row: dict[str, Any], stored: Mapping[str, Any], expansions: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Add related records to an output row (``via`` = parent object, ``fk`` = list of children)."""
    for name, include in expansions.items():
        other = include["table"]
        if include.get("via"):
            target = tk.table(other)
            parent = tk.get(other, stored.get(include["via"]), column=include.get("column") or target.key) if stored.get(include["via"]) is not None else None
            row[name] = tk.out(other, parent)
        else:
            source = include.get("from") or table.key
            where = {include["fk"]: stored.get(source), **(include.get("where") or {})}
            children = tk.find(other, where, order=include.get("order"), limit=include.get("limit"))
            if include.get("value"):
                row[name] = [tk.from_db(other, include["value"], child.get(include["value"])) for child in children]
            else:
                row[name] = tk.out_many(other, children)
        columns = include.get("columns")
        if columns and isinstance(row.get(name), dict):
            row[name] = {column: row[name].get(column) for column in columns}
        elif columns and isinstance(row.get(name), list) and not include.get("value"):
            row[name] = [{column: item.get(column) for column in columns} for item in row[name]]
    return row


def _locate(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """The one row the key parameters point at (``VALIDATION_ERROR`` without a key, ``NOT_FOUND`` without a row)."""
    table = plan.table
    assert table is not None
    where = _Where()
    _fixed_where(tk, plan, where, arguments)
    supplied = [param for param in plan.keys if arguments.get(param) is not None]
    if plan.keys and not supplied:
        raise validation_error(f"Provide {' or '.join(plan.keys)} to identify the {tk.label(table.name)}.", fields=plan.keys)
    for param in supplied:
        _reference_or_condition(tk, where, table, plan.args[param], arguments[param], param)
    rows = tk.db.query(f"SELECT * FROM {quote_ident(table.name)} WHERE {where.sql} ORDER BY {tk.default_order(table.name)} LIMIT 2", where.params)
    if not rows:
        shown = arguments[supplied[0]] if len(supplied) == 1 else {param: arguments[param] for param in supplied}
        raise not_found(tk.label(table.name), shown)
    return rows[0]


def _row_key(table: Table, row: Mapping[str, Any]) -> dict[str, Any]:
    return {column: row[column] for column in table.pk} if table.pk else dict(row)


def _collect_values(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> tuple[dict[str, Any], list[tuple[Arg, Any]]]:
    """Column values and child-row requests taken from the supplied parameters."""
    values: dict[str, Any] = {}
    children: list[tuple[Arg, Any]] = []
    for param, arg in plan.args.items():
        if param not in arguments or arguments[param] is None:
            continue
        value = arguments[param]
        if arg.role == "set":
            values[arg.column or param] = _one_reference(tk, plan.table, arg, value) if arg.options.get("by") and plan.table is not None else value
        elif arg.role == "fields":
            if not isinstance(value, Mapping):
                raise validation_error(f"{param} must be an object.", field=param)
            for sub, column in arg.options["fields"].items():
                if value.get(sub) is not None:
                    values[column] = value[sub]
        elif arg.role == "children":
            children.append((arg, value))
    if plan.table is not None:
        # Vocabulary words in the database's spelling, so that state rules and duplicate checks compare like with like.
        for column, value in list(values.items()):
            if isinstance(value, str) and tk.vocabulary(plan.table.name, column):
                values[column] = tk.spelled(plan.table.name, column, value)
    return values, children


def _write_children(tk: Toolkit, plan: Plan, parent: Mapping[str, Any], children: list[tuple[Arg, Any]]) -> None:
    table = plan.table
    assert table is not None
    for arg, value in children:
        options = arg.options["children"]
        child_table = options["table"]
        parent_value = parent.get(options.get("from") or table.key)
        if not isinstance(value, list):
            raise validation_error(f"{arg.param} must be a list.", field=arg.param)
        if options.get("replace", True):
            tk.delete(child_table, {options["parent"]: parent_value})
        for position, item in enumerate(value):
            if options.get("value"):
                row = {options["value"]: item}
            elif isinstance(item, Mapping):
                mapping = options.get("fields")
                row = {mapping.get(key, key) if mapping else (tk.table(child_table).find(key) or key): entry for key, entry in item.items()}
                row = {key: entry for key, entry in row.items() if tk.table(child_table).has(key)}
            else:
                raise validation_error(f"{arg.param}[{position}] must be an object.", field=arg.param)
            row[options["parent"]] = parent_value
            if options.get("position"):
                row[options["position"]] = position + 1
            tk.insert(child_table, {**(options.get("set") or {}), **row})


def _check_unique(tk: Toolkit, plan: Plan, values: Mapping[str, Any], exclude: Mapping[str, Any] | None = None) -> None:
    table = plan.table
    assert table is not None
    for group in plan.spec.get("unique") or []:
        columns = [group] if isinstance(group, str) else list(group)
        if any(values.get(column) is None for column in columns):
            continue
        matches = tk.find(table.name, {column: tk.to_db(table.name, column, values[column]) for column in columns}, limit=2)
        if exclude:
            matches = [row for row in matches if _row_key(table, row) != exclude]
        if matches:
            raise conflict(
                f"A {tk.label(table.name)} with the same {', '.join(columns)} already exists.",
                fields=columns,
                existing=_row_key(table, matches[0]),
            )


def _check_when(tk: Toolkit, plan: Plan, row: Mapping[str, Any]) -> None:
    table = plan.table
    assert table is not None
    for column, allowed in (plan.spec.get("when") or {}).items():
        options = allowed if isinstance(allowed, list) else [allowed]
        current = tk.from_db(table.name, column, row.get(column))
        if current not in options:
            raise invalid_transition(
                plan.spec.get("when_message") or f"This {tk.label(table.name)} is {current!r}; the action needs {column} to be {' or '.join(repr(option) for option in options)}.",
                field=column,
                current=current,
                allowed=options,
            )


def _check_transitions(tk: Toolkit, plan: Plan, row: Mapping[str, Any], changes: Mapping[str, Any]) -> None:
    table = plan.table
    assert table is not None
    for column, rules in (plan.spec.get("transitions") or {}).items():
        if column not in changes:
            continue
        current = tk.from_db(table.name, column, row.get(column))
        target = changes[column]
        if target == current:
            if plan.spec.get("same_state") == "reject":  # "approve" on something already approved
                raise invalid_transition(f"This {tk.label(table.name)} is already {current}.", field=column, current=current, requested=target)
            continue
        allowed = rules.get(str(current), rules.get("*"))
        if allowed is not None and target not in allowed:
            raise invalid_transition(
                f"A {tk.label(table.name)} cannot go from {column} {current!r} to {target!r}.",
                field=column,
                current=current,
                requested=target,
                allowed=allowed,
            )


# --------------------------------------------------------------------------- operations
def op_get(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    stored = _locate(tk, plan, arguments)
    row = tk.out(table.name, stored) or {}
    selected = _selected(tk, plan, arguments)
    if selected:
        row = {column: row.get(column) for column in selected}
    return {plan.result: attach(tk, table, row, stored, _expansions(tk, plan, arguments))}


def op_list(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    where, _used = _filters(tk, plan, arguments)
    order = _order(tk, plan, arguments)
    paging = _paging(tk, plan, arguments)
    source = f"FROM {quote_ident(table.name)} WHERE {where.sql}"
    total = int(tk.db.scalar(f"SELECT COUNT(*) {source}", where.params) or 0)
    stored_rows = tk.db.query(f"SELECT * {source} ORDER BY {order} LIMIT {paging['limit']} OFFSET {paging['offset']}", where.params)
    selected = _selected(tk, plan, arguments)
    expansions = _expansions(tk, plan, arguments)
    rows = []
    for stored in stored_rows:
        row = tk.out(table.name, stored) or {}
        if selected:
            row = {column: row.get(column) for column in selected}
        rows.append(attach(tk, table, row, stored, expansions) if expansions else row)
    result: dict[str, Any] = {plan.result: rows, "total": total}
    shown = paging["offset"] + len(rows)
    if paging["mode"] == "page":
        result.update(page=paging["page"], page_size=paging["limit"], has_more=shown < total)
    elif paging["mode"] == "offset":
        result.update(limit=paging["limit"], offset=paging["offset"], has_more=shown < total)
    elif shown < total:
        result.update(truncated=True, note=f"Showing the first {len(rows)} of {total}. Narrow the filters to see the rest.")
    if plan.paginated:
        result["_meta"] = page_meta(paging["page"] or 1, paging["limit"], total)
    return result


def op_count(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    where, _used = _filters(tk, plan, arguments)
    return {plan.spec.get("result") or "count": int(tk.db.scalar(f"SELECT COUNT(*) FROM {quote_ident(table.name)} WHERE {where.sql}", where.params) or 0)}


def op_aggregate(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    where, _used = _filters(tk, plan, arguments)
    measure = str(plan.spec.get("measure") or "count")
    function, _, column = measure.partition(":")
    if function not in ("count", "sum", "avg", "min", "max") or (function != "count" and not table.has(column)):
        raise BindingError(f"{plan.tool}: measure {measure!r} is not valid for table {table.name!r}")
    expression = "COUNT(*)" if function == "count" else f"{function.upper()}({quote_ident(column)})"
    value_key = str(plan.spec.get("value_key") or (function if function == "count" else f"{function}_{column}"))
    groups = [str(group) for group in plan.spec.get("group_by") or []]
    if not groups:
        return {value_key: tk.db.scalar(f"SELECT {expression} FROM {quote_ident(table.name)} WHERE {where.sql}", where.params) or 0}
    names = ", ".join(quote_ident(group) for group in groups)
    rows = tk.db.query(
        f"SELECT {names}, {expression} AS {quote_ident(value_key)} FROM {quote_ident(table.name)} WHERE {where.sql} GROUP BY {names} ORDER BY {names}",
        where.params,
    )
    results = [{**{group: tk.from_db(table.name, group, row[group]) for group in groups}, value_key: _number(row[value_key])} for row in rows]
    out: dict[str, Any] = {str(plan.spec.get("result") or "results"): results}
    if function == "count":
        out["total"] = sum(int(row[value_key] or 0) for row in results)
    return out


def _number(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 4)
    return value


def op_create(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    values: dict[str, Any] = {column: resolve_value(tk, value, arguments, table.name, column) for column, value in (plan.spec.get("defaults") or {}).items()}
    values = {column: value for column, value in values.items() if value is not None}
    supplied, children = _collect_values(tk, plan, arguments)
    values.update(supplied)
    for column, value in (plan.spec.get("set") or {}).items():
        values[column] = resolve_value(tk, value, arguments, table.name, column)
    for group in plan.spec.get("require_any") or []:
        if all(arguments.get(param) is None for param in group):
            raise validation_error(f"Provide at least one of: {', '.join(group)}.", fields=list(group))
    _check_unique(tk, plan, values)
    stored = tk.insert(table.name, values)
    _write_children(tk, plan, stored, children)
    row = tk.out(table.name, stored) or {}
    return {plan.result: attach(tk, table, row, stored, {name: value for name, value in (plan.spec.get("include") or {}).items() if not value.get("on_request")})}


def op_update(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    current = _locate(tk, plan, arguments)
    _check_when(tk, plan, current)
    changes, children = _collect_values(tk, plan, arguments)
    if not changes and not children and not plan.spec.get("set") and plan.op == "update":
        raise validation_error(f"Provide at least one field to change on the {tk.label(table.name)}.")
    _check_transitions(tk, plan, current, changes)
    if plan.spec.get("reject_unchanged") and changes and not children:
        same = all(tk.to_db(table.name, column, value) == current.get(column) for column, value in changes.items())
        if same:
            raise validation_error(
                f"Nothing to update: every value supplied is already the current value of this {tk.label(table.name)}.",
                fields=sorted(changes),
            )
    for column, value in (plan.spec.get("set") or {}).items():
        changes[column] = resolve_value(tk, value, arguments, table.name, column)
    key = _row_key(table, current)
    merged = {**current, **changes}
    _check_unique(tk, plan, {column: merged.get(column) for group in plan.spec.get("unique") or [] for column in ([group] if isinstance(group, str) else group)} if changes else {}, exclude=key)
    stored = _update_row(tk, table, current, changes) if changes else current
    _write_children(tk, plan, stored, children)
    row = tk.out(table.name, stored) or {}
    return {plan.result: attach(tk, table, row, stored, {name: value for name, value in (plan.spec.get("include") or {}).items() if not value.get("on_request")})}


def _update_row(tk: Toolkit, table: Table, current: Mapping[str, Any], changes: Mapping[str, Any]) -> dict[str, Any]:
    if table.key:
        return tk.update(table.name, current[table.key], changes)
    converted = {column: tk.to_db(table.name, column, value) for column, value in changes.items()}
    tk.db.update(table.name, converted, {column: value for column, value in current.items() if value is not None})
    return {**current, **converted}


def op_delete(tk: Toolkit, plan: Plan, arguments: Mapping[str, Any]) -> dict[str, Any]:
    table = plan.table
    assert table is not None
    if plan.spec.get("match") == "filters":
        where, used = _filters(tk, plan, arguments)
        if not used:
            raise validation_error(f"Provide at least one filter to say which {plural(tk.label(table.name))} to delete.")
        rows = tk.db.query(f"SELECT * FROM {quote_ident(table.name)} WHERE {where.sql} ORDER BY {tk.default_order(table.name)}", where.params)
        if not rows:
            raise not_found(tk.label(table.name), {param: arguments[param] for param in plan.args if arguments.get(param) is not None})
    else:
        rows = [_locate(tk, plan, arguments)]
    for row in rows:
        _check_when(tk, plan, row)
    soft = plan.spec.get("soft")
    for row in rows:
        if soft:
            _update_row(tk, table, row, {column: resolve_value(tk, value, arguments, table.name, column) for column, value in soft.items()})
            continue
        for child in plan.spec.get("cascade") or []:
            child_table, _, child_column = str(child).partition(".")
            tk.delete(child_table, {child_column: row.get(table.key or "")})
        if plan.spec.get("detach"):
            release_references(tk, table.name, row)
        tk.delete(table.name, _row_key(table, row))
    keys = [next(iter(_row_key(table, row).values())) if len(table.pk) == 1 else _row_key(table, row) for row in rows]
    if plan.spec.get("match") == "filters":
        return {"deleted": len(rows), "ids": keys}
    return {"deleted": True, (table.key or "id"): keys[0]}


def release_references(tk: Toolkit, table: str, row: Mapping[str, Any], *, keep: tuple[str, ...] = ()) -> dict[str, int]:
    """Let go of everything that points at ``row`` so that it can be deleted (binding option ``detach``).

    Rows of pure link tables (``agent_groups``: a pair of references and nothing else) are removed,
    optional references are emptied, and a record that cannot exist without this one stops the
    delete with ``CONFLICT`` — list such a table under ``cascade`` to delete it along with the row.
    Returns how many rows of each table were touched.
    """
    touched: dict[str, int] = {}
    for child_name, column, target_column in tk.schema.referencing(table):
        if child_name in keep:
            continue
        value = row.get(target_column)
        if value is None:
            continue
        child = tk.table(child_name)
        where = {column: value}
        count = tk.count(child_name, where, scoped=False)
        if not count:
            continue
        link_table = len(child.pk) >= 2 and column in child.pk and all(part in child.fks for part in child.pk)
        if link_table:
            tk.delete(child_name, where, scoped=False)
        elif not child.columns[column].not_null:
            tk.db.execute(f"UPDATE {quote_ident(child_name)} SET {quote_ident(column)} = NULL WHERE {quote_ident(column)} = :value", {"value": value})
        else:
            raise conflict(
                f"This {tk.label(table)} cannot be deleted: {count} {tk.label(child_name)} record(s) still refer to it.",
                table=child_name,
                count=count,
            )
        touched[child_name] = touched.get(child_name, 0) + count
    return touched


OPERATIONS: dict[str, Callable[[Toolkit, Plan, Mapping[str, Any]], dict[str, Any]]] = {
    "get": op_get,
    "list": op_list,
    "count": op_count,
    "aggregate": op_aggregate,
    "create": op_create,
    "update": op_update,
    "action": op_update,
    "delete": op_delete,
}


# --------------------------------------------------------------------------- the tool set
class ToolSet:
    """All tools of one gym: definitions, bindings and optional Python handlers."""

    def __init__(
        self,
        definitions: Mapping[str, Any] | list[Mapping[str, Any]],
        bindings: Mapping[str, Any] | None = None,
        handlers: Any = None,
    ) -> None:
        tools = definitions.get("tools") if isinstance(definitions, Mapping) else definitions
        self.definitions: dict[str, Mapping[str, Any]] = {tool["name"]: tool for tool in tools or []}
        bindings = bindings or {}
        self.bindings: dict[str, dict[str, Any]] = {name: dict(spec) for name, spec in (bindings.get("tools") or {}).items()}
        self.tables: dict[str, Any] = dict(bindings.get("tables") or {})
        #: Tenant scope (see :class:`Toolkit`); a tool binding with ``"unscoped": true`` opts out.
        self.scope: dict[str, Any] = dict(bindings.get("scope") or {})
        #: ``"outputs": "published"`` — every result is laid out as the tool's own output schema declares it.
        self.published_outputs: bool = bindings.get("outputs") == "published"
        self.handlers: dict[str, Callable[..., Any]] = {}
        if isinstance(handlers, Mapping):
            self.handlers = {name: function for name, function in handlers.items() if callable(function)}
        elif handlers is not None:
            self.handlers = {name: getattr(handlers, name) for name in dir(handlers) if not name.startswith("_") and callable(getattr(handlers, name)) and getattr(getattr(handlers, name), "__module__", None) == getattr(handlers, "__name__", None)}
        self._schemas: dict[str, DbSchema] = {}
        self._plans: dict[tuple[str, str], Plan] = {}

    # ------------------------------------------------------------------ resolution
    def schema(self, ctx: ToolContext) -> tuple[str, DbSchema]:
        key = fingerprint(ctx.db)
        if key not in self._schemas:
            if len(self._schemas) > 16:
                self._schemas.clear()
                self._plans.clear()
            self._schemas[key] = read_schema(ctx.db)
        return key, self._schemas[key]

    def handler_for(self, tool: str) -> Callable[..., Any] | None:
        spec = self.bindings.get(tool) or {}
        if spec.get("op") == "handler":
            return self.handlers.get(str(spec.get("handler") or tool))
        if spec:
            return None
        return self.handlers.get(tool)

    def plan(self, tool: str, schema_key: str, schema: DbSchema) -> Plan:
        key = (schema_key, tool)
        if key not in self._plans:
            spec = self.bindings.get(tool)
            if spec is None:
                raise BindingError(f"{tool}: no binding in tools/bindings.json and no handler function")
            self._plans[key] = build_plan(tool, spec, self.definitions.get(tool) or {}, schema, self.tables)
        return self._plans[key]

    def problems(self, ctx: ToolContext) -> list[str]:
        """Everything that stops a tool from running on this database (empty = all tools fit)."""
        schema_key, schema = self.schema(ctx)
        found: list[str] = []
        for tool in self.definitions:
            if self.handler_for(tool) is not None:
                continue
            spec = self.bindings.get(tool)
            if spec is not None and spec.get("op") == "handler":
                found.append(f"{tool}: handler {spec.get('handler') or tool!r} is not defined in tools/handlers.py")
                continue
            try:
                self.plan(tool, schema_key, schema)
            except BindingError as exc:
                found.extend(exc.problems)
        for table in self.tables:
            if table not in schema.tables:
                found.append(f"bindings.json → tables: {table!r} does not exist in this database")
        return found

    def describe(self, ctx: ToolContext) -> dict[str, str]:
        """One line per tool saying what it does to the database (used for docs and reviews)."""
        schema_key, schema = self.schema(ctx)
        lines: dict[str, str] = {}
        for tool in self.definitions:
            if self.handler_for(tool) is not None:
                lines[tool] = f"handler {getattr(self.handler_for(tool), '__name__', tool)}"
                continue
            try:
                lines[tool] = self.plan(tool, schema_key, schema).describe()
            except BindingError as exc:
                lines[tool] = "UNBOUND: " + "; ".join(exc.problems)
        return lines

    # ------------------------------------------------------------------ execution
    def _scope_for(self, tool: str | None) -> dict[str, Any] | None:
        return None if (self.bindings.get(tool or "") or {}).get("unscoped") else self.scope

    def toolkit(self, ctx: ToolContext, tool: str | None = None) -> Toolkit:
        _key, schema = self.schema(ctx)
        return Toolkit(ctx, schema, self.tables, engine=self, tool=tool, scope=self._scope_for(tool))

    def call(self, tool: str, ctx: ToolContext, arguments: Mapping[str, Any], *, generic: bool = False, overrides: Mapping[str, Any] | None = None) -> Any:
        schema_key, schema = self.schema(ctx)
        tk = Toolkit(ctx, schema, self.tables, engine=self, tool=tool, scope=self._scope_for(tool))
        handler = None if generic else self.handler_for(tool)
        if handler is not None:
            return handler(tk, **arguments)
        spec = self.bindings.get(tool) or {}
        if generic and spec.get("op") == "handler":
            if not spec.get("generic"):
                raise BindingError(f"{tool}: tk.default() needs a 'generic' binding next to the handler")
            if overrides:  # the handler adjusts its own generic binding for this one call
                plan = build_plan(tool, {**spec["generic"], **overrides}, self.definitions.get(tool) or {}, schema, self.tables)
                return OPERATIONS[plan.op](tk, plan, arguments)
            key = (schema_key, f"{tool}#generic")
            if key not in self._plans:
                self._plans[key] = build_plan(tool, spec["generic"], self.definitions.get(tool) or {}, schema, self.tables)
            plan = self._plans[key]
        else:
            plan = self.plan(tool, schema_key, schema)
        if plan.op == "handler":
            raise BindingError(f"{tool}: handler {plan.spec.get('handler') or tool!r} is not defined in tools/handlers.py")
        return OPERATIONS[plan.op](tk, plan, arguments)

    def run(self, tk: Toolkit, spec: Mapping[str, Any], arguments: Mapping[str, Any], *, properties: Mapping[str, Any] | None = None) -> Any:
        """Run an ad-hoc binding (handlers use this through ``tk.run``)."""
        definition = {"input_schema": {"properties": properties if properties is not None else {name: {} for name in arguments}}}
        plan = build_plan(tk.tool or "adhoc", spec, definition, tk.schema, self.tables)
        return OPERATIONS[plan.op](tk, plan, arguments)

    def rows(self, tk: Toolkit, spec: Mapping[str, Any], arguments: Mapping[str, Any], *, properties: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        """All stored rows an ad-hoc ``list`` binding matches, in the table's default order (no paging)."""
        supplied = {name: value for name, value in arguments.items() if value is not None}
        definition = {"input_schema": {"properties": {name: (properties or {}).get(name, {}) for name in supplied}}}
        plan = build_plan(tk.tool or "adhoc", {**spec, "op": "list"}, definition, tk.schema, self.tables)
        assert plan.table is not None
        where, _used = _filters(tk, plan, supplied)
        return tk.db.query(f"SELECT * FROM {quote_ident(plan.table.name)} WHERE {where.sql} ORDER BY {tk.default_order(plan.table.name)}", where.params)

    def callables(self) -> dict[str, Callable[..., Any]]:
        return {name: self._callable(name) for name in self.definitions if name in self.bindings or name in self.handlers}

    def finish(self, tool: str, result: Any) -> Any:
        """The result as the caller sees it (laid out as the published output schema when the gym asks for that)."""
        if not self.published_outputs or (self.bindings.get(tool) or {}).get("shape") is False:
            return result
        return conform(result, (self.definitions.get(tool) or {}).get("output_schema"))

    def _callable(self, name: str) -> Callable[..., Any]:
        def tool(ctx: ToolContext, **arguments: Any) -> Any:
            return self.finish(name, self.call(name, ctx, arguments))

        tool.__name__ = name
        tool.__qualname__ = name
        tool.__doc__ = str((self.definitions.get(name) or {}).get("description") or "")
        return tool


def conform(value: Any, schema: Any) -> Any:
    """``value`` laid out the way ``schema`` declares it.

    Objects keep exactly the declared fields, in the declared order: a field the value does not
    have becomes ``None`` and a field the schema does not declare is dropped. Lists are treated item
    by item. Objects the schema leaves open (no ``properties``) and plain values pass through. This
    is how a gym whose tool definitions publish their output shape (``"outputs": "published"`` in
    ``bindings.json``) returns that shape without every tool spelling it out by hand.
    """
    if not isinstance(schema, Mapping):
        return value
    for key in ("anyOf", "oneOf"):
        alternatives = schema.get(key)
        if isinstance(alternatives, list):
            chosen = next((item for item in alternatives if isinstance(item, Mapping) and item.get("type") != "null"), None)
            return conform(value, chosen) if chosen is not None else value
    if isinstance(value, Mapping):
        properties = schema.get("properties")
        if not isinstance(properties, Mapping) or not properties:
            return dict(value)
        return {name: conform(value.get(name), sub) for name, sub in properties.items()}
    if isinstance(value, (list, tuple)):
        return [conform(item, schema.get("items")) for item in value]
    return value


def load_toolset(anchor: str | Path, handlers: Any = None) -> ToolSet:
    """Read ``tools.json`` and ``bindings.json`` next to ``anchor`` (pass ``__file__`` of ``tools/__init__.py``)."""
    directory = Path(anchor)
    if directory.is_file() or directory.suffix:
        directory = directory.parent
    definitions = json.loads((directory / "tools.json").read_text(encoding="utf-8"))
    bindings_file = directory / "bindings.json"
    bindings = json.loads(bindings_file.read_text(encoding="utf-8")) if bindings_file.is_file() else {}
    return ToolSet(definitions, bindings, handlers)


def load_tools(anchor: str | Path, handlers: Any = None) -> dict[str, Callable[..., Any]]:
    """``TOOLS = load_tools(__file__, handlers)`` — every tool of the gym as a callable."""
    return load_toolset(anchor, handlers).callables()


__all__ = [
    "OPS",
    "READ_OPS",
    "WRITE_OPS",
    "Arg",
    "BindingError",
    "Plan",
    "ToolError",
    "ToolSet",
    "attach",
    "build_plan",
    "conform",
    "column_for",
    "is_control_parameter",
    "load_tools",
    "load_toolset",
    "match_column",
    "resolve_value",
]
