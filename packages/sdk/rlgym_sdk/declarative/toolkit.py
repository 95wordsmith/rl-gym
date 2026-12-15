"""``Toolkit`` — the helpers shared by data-driven tool operations and hand-written handlers.

A handler receives a toolkit instead of a bare context::

    def cancel_order(tk, order_id, reason=None):
        order = tk.require("orders", order_id)
        if order["status"] != "CREATED":
            raise invalid_transition("Only a created order can be cancelled.", status=order["status"])
        return {"order": tk.update("orders", order_id, {"status": "CANCELLED", "cancel_reason": reason})}

The toolkit takes care of the dull but error-prone parts: value conversion (booleans, JSON columns),
new identifiers that continue the pattern already used in the table, timestamps written in the format
the table already uses, and turning broken references into clear tool errors.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from rlgym_core import ErrorCode
from sqlalchemy.exc import IntegrityError

from ..context import ToolContext
from ..database import GymDatabase, quote_ident
from ..errors import ToolError, conflict, not_found, validation_error
from .schema import DbSchema, Table, snake

CREATED_COLUMNS = ("created_at", "created_on", "created", "create_time", "created_time", "date_created", "sys_created_on")
UPDATED_COLUMNS = ("updated_at", "updated_on", "updated", "update_time", "updated_time", "date_updated", "last_updated", "sys_updated_on", "modified_at", "last_modified")


def stamp_columns(info: Table, names: Sequence[str]) -> list[str]:
    """The table's audit columns among ``names``, in any spelling (``updated_at``, ``updatedAt``, ``UpdatedAt``)."""
    wanted = set(names)
    return [column for column in info.columns if column in wanted or snake(column) in wanted]


_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_HEX32 = re.compile(r"^[0-9a-f]{32}$")
_PREFIXED = re.compile(r"^(?P<prefix>.*?)(?P<number>\d+)$")
_UNSET: Any = object()
_TRUE = {"true", "1", "yes", "y", "on"}
_FALSE = {"false", "0", "no", "n", "off"}


class Toolkit:
    def __init__(
        self,
        ctx: ToolContext,
        schema: DbSchema,
        options: Mapping[str, Any] | None = None,
        *,
        engine: Any = None,
        tool: str | None = None,
        scope: Mapping[str, Any] | None = None,
    ) -> None:
        self.ctx = ctx
        self.db: GymDatabase = ctx.db
        self.schema = schema
        #: Per-table options from ``bindings.json`` → ``tables`` (id strategy, hidden columns, labels, …).
        self.options: Mapping[str, Any] = options or {}
        #: The gym's :class:`~rlgym_sdk.declarative.engine.ToolSet` and the tool being executed.
        self.engine = engine
        self.tool = tool
        #: Tenant scope from ``bindings.json`` → ``scope``: ``{"column": "org_id", "value": "$principal.org_id"}``.
        #: Every table that has the column only shows (and receives) rows of the acting user's tenant.
        self.scope: Mapping[str, Any] = scope or {}
        self._scope_value: Any = _UNSET
        self._formats: dict[tuple[str, str], str] = {}

    # ------------------------------------------------------------------ tenant scope
    def scope_of(self, table: str) -> tuple[str, Any] | None:
        """``(column, value)`` every row of ``table`` must carry for the acting user — or ``None``."""
        if not self.scope:
            return None
        info = self.schema.tables.get(table)
        if info is None or table in (self.scope.get("except") or ()):
            return None
        only = self.scope.get("tables")
        if only and table not in only:
            return None
        column = info.find(str(self.scope.get("column") or ""))
        if column is None:
            return None
        if self._scope_value is _UNSET:
            raw = self.scope.get("value")
            if raw == "$principal.id":
                self._scope_value = self.principal_id()
            elif isinstance(raw, str) and raw.startswith("$principal."):
                self._scope_value = self.ctx.principal.record.get(raw.split(".", 1)[1])
            else:
                self._scope_value = raw
        return (column, self._scope_value) if self._scope_value is not None else None

    def scope_condition(self, table: str, bind: Any, alias: str = "") -> str | None:
        """The SQL condition a row of ``table`` must meet to belong to the acting user's tenant.

        ``bind`` turns a value into a placeholder. A table that carries the tenant column is compared
        directly; a table without it (a link table such as ``child_incident``) belongs to the tenant
        when the records it points to do.
        """
        prefix = f"{alias}." if alias else ""
        scope = self.scope_of(table)
        if scope:
            return f"{prefix}{quote_ident(scope[0])} = {bind(scope[1])}"
        info = self.schema.tables.get(table)
        if not self.scope or info is None or table in (self.scope.get("except") or ()):
            return None
        parts = []
        for column, (target, target_key) in info.fks.items():
            parent = self.scope_of(target) if target != table else None
            if parent:
                ident = prefix + quote_ident(column)
                parts.append(f"({ident} IS NULL OR {ident} IN (SELECT {quote_ident(target_key)} FROM {quote_ident(target)} WHERE {quote_ident(parent[0])} = {bind(parent[1])}))")
        return " AND ".join(parts) or None

    def _scope_clause(self, table: str, params: dict[str, Any], prefix: str = "scope") -> str | None:
        def bind(value: Any) -> str:
            name = f"{prefix}_{len(params)}"
            params[name] = value
            return f":{name}"

        return self.scope_condition(table, bind)

    # ------------------------------------------------------------------ generic operations from handlers
    def default(self, arguments: Mapping[str, Any], **overrides: Any) -> Any:
        """Run the binding declared for the current tool (for handlers that only add to it).

        Keyword arguments replace parts of that binding for this call, e.g.
        ``tk.default(arguments, where_sql="status = 2", order="created_at DESC")``.
        """
        return self.engine.call(self.tool, self.ctx, arguments, generic=True, overrides=overrides or None)

    def call(self, tool: str, **arguments: Any) -> Any:
        """Run another tool of this gym, exactly as an agent would (minus input-schema validation)."""
        return self.engine.call(tool, self.ctx, arguments)

    def run(self, spec: Mapping[str, Any], arguments: Mapping[str, Any] | None = None, *, properties: Mapping[str, Any] | None = None) -> Any:
        """Run an ad-hoc generic operation, e.g. ``tk.run({"op": "list", "table": "orders"}, {"status": "NEW"})``."""
        return self.engine.run(self, spec, arguments or {}, properties=properties)

    def matching(self, spec: Mapping[str, Any], arguments: Mapping[str, Any] | None = None, *, properties: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
        """Every stored row a generic ``list`` binding would match — unpaged, for bulk handlers.

        ``tk.matching({"table": "hr_profile"}, {"position": "QA", "created_before": "2024-01-01"})``
        """
        return self.engine.rows(self, spec, arguments or {}, properties=properties)

    def principal_id(self) -> Any:
        """Primary key of the acting user, in the type the users table stores."""
        principal = self.ctx.principal
        table = self.schema.tables.get(principal.table)
        if table is not None and table.key and table.columns[table.key].kind == "int" and str(principal.user_id).lstrip("-").isdigit():
            return int(principal.user_id)
        return principal.user_id

    # ------------------------------------------------------------------ small conveniences
    @property
    def principal(self):  # noqa: ANN201 - Principal
        return self.ctx.principal

    def table(self, name: str) -> Table:
        try:
            return self.schema.table(name)
        except KeyError as exc:
            raise RuntimeError(str(exc)) from None

    def table_options(self, table: str) -> Mapping[str, Any]:
        return self.options.get(table) or {}

    def label(self, table: str) -> str:
        return self.table_options(table).get("label") or self.table(table).label

    # ------------------------------------------------------------------ value conversion
    def vocabulary(self, table: str, column: str) -> list[str] | None:
        """The closed list of words a column may hold (table option ``vocab``), if it has one."""
        words = (self.table_options(table).get("vocab") or {}).get(column)
        return [str(word) for word in words] if isinstance(words, list) and words else None

    def spelled(self, table: str, column: str, value: Any) -> Any:
        """A vocabulary word the way the database spells it: ``FullDay`` and ``full day`` are ``FULL_DAY``.

        Anything that is not one of the column's words is a validation error that lists them.
        """
        words = self.vocabulary(table, column)
        if words is None or value is None:
            return value
        wanted = plain_word(value)
        for word in words:
            if plain_word(word) == wanted:
                return word
        raise validation_error(f"{column} must be one of: {', '.join(words)}.", field=column, value=value, allowed=words)

    def to_db(self, table: str, column: str, value: Any) -> Any:
        """Convert a tool argument into what the column stores."""
        if value is None:
            return None
        if isinstance(value, str) and (self.table_options(table).get("vocab") or {}).get(column):
            return self.spelled(table, column, value)
        kind = self.table(table).columns[column].kind
        if kind == "bool":
            if isinstance(value, bool):
                return int(value)
            if isinstance(value, (int, float)):
                return int(bool(value))
            text = str(value).strip().lower()
            if text in _TRUE:
                return 1
            if text in _FALSE:
                return 0
            raise validation_error(f"{column} must be true or false.", field=column, value=value)
        if kind == "json":
            if isinstance(value, str):
                try:
                    json.loads(value)
                    return value
                except ValueError:
                    return json.dumps(value, ensure_ascii=False)
            return json.dumps(value, ensure_ascii=False)
        if kind == "int":
            if isinstance(value, bool):
                return int(value)
            if isinstance(value, int):
                return value
            if isinstance(value, float) and value.is_integer():
                return int(value)
            text = str(value).strip()
            if re.fullmatch(r"-?\d+", text):
                return int(text)
            return value  # leave it to the caller / the database (ids of text type declared INTEGER, …)
        if kind == "float":
            if isinstance(value, bool):
                return float(value)
            if isinstance(value, (int, float)):
                return value
            try:
                return float(str(value).strip())
            except ValueError:
                raise validation_error(f"{column} must be a number.", field=column, value=value) from None
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        if isinstance(value, bool):
            return int(value)
        if kind in ("text", "datetime", "date") and isinstance(value, (int, float)):
            return str(value)
        return value

    def from_db(self, table: str, column: str, value: Any) -> Any:
        """Convert a stored value into what a tool returns."""
        if value is None:
            return None
        info = self.table(table).columns.get(column)
        if info is None:
            return value
        if info.kind == "bool" and isinstance(value, (int, float)):
            return bool(value)
        if info.kind == "json" and isinstance(value, str):
            try:
                return json.loads(value)
            except ValueError:
                return value
        return value

    def out(self, table: str, row: Mapping[str, Any] | None) -> dict[str, Any] | None:
        """A row as tools return it: booleans and JSON decoded, hidden columns removed."""
        if row is None:
            return None
        options = self.table_options(table)
        hidden = set(options.get("hide") or ())
        info = self.table(table)
        shown = {key: self.from_db(table, key, value) if key in info.columns else value for key, value in row.items() if key not in hidden}
        for name, lookup in (options.get("lookup") or {}).items():
            # A read-only column taken from the record this row refers to (never stored here).
            via = info.find(str(lookup.get("via")))
            target = lookup.get("table") or (info.fks.get(via or "") or (None, None))[0]
            if via is None or not target or name in shown:
                continue
            other = self.get(target, row.get(via), scoped=False) if row.get(via) is not None else None
            shown[name] = self.from_db(target, str(lookup["column"]), other.get(str(lookup["column"]))) if other else None
        return shown

    def out_many(self, table: str, rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
        return [self.out(table, row) or {} for row in rows]

    # ------------------------------------------------------------------ time
    def _column_format(self, table: str, column: str) -> str:
        key = (table, column)
        if key not in self._formats:
            sample = self.db.scalar(
                f"SELECT {quote_ident(column)} FROM {quote_ident(table)} WHERE {quote_ident(column)} IS NOT NULL AND {quote_ident(column)} != '' LIMIT 1"
            )
            self._formats[key] = _timestamp_format(sample, self.table(table).columns[column].kind)
        return self._formats[key]

    def now(self, table: str | None = None, column: str | None = None, *, shift: Any = None) -> str:
        """The episode's current time (plus ``shift``), written the way ``table.column`` already writes timestamps."""
        moment = self.ctx.now() + shift if shift is not None else self.ctx.now()
        if table is None or column is None or not self.table(table).has(column):
            return self.ctx.now_iso() if shift is None else format_moment(moment, "iso|Z|0")
        return format_moment(moment, self._column_format(table, column))

    def today(self) -> str:
        return self.ctx.now().strftime("%Y-%m-%d")

    # ------------------------------------------------------------------ identifiers
    def new_id(self, table: str, column: str | None = None) -> Any:
        """A new primary key that continues the pattern the table already uses."""
        info = self.table(table)
        column = column or info.key
        if column is None:
            raise RuntimeError(f"table {table!r} has no single-column primary key; pass the key explicitly")
        strategy = dict((self.table_options(table).get("id") or {}) if column == info.key else {})
        return self._generate(table, column, strategy)

    def next_number(self, table: str, column: str = "number", **strategy: Any) -> Any:
        """Next business number such as ``INC0010042`` — continues the highest existing one."""
        return self._generate(table, column, dict(strategy))

    def _generate(self, table: str, column: str, strategy: dict[str, Any]) -> Any:
        info = self.table(table)
        kind = strategy.get("strategy") or ("prefix" if "prefix" in strategy else None)
        name = f"{table}.{column}"
        ident_t, ident_c = quote_ident(table), quote_ident(column)
        if kind is None or strategy.get("detect"):
            # Continue whatever pattern this database really uses (seed databases of one gym may
            # number their records differently); the configured prefix is only the fallback.
            samples = [row["v"] for row in self.db.query(f"SELECT {ident_c} AS v FROM {ident_t} WHERE {ident_c} IS NOT NULL ORDER BY rowid DESC LIMIT 40")]
            if samples or kind is None:
                found, detected = _detect_id_strategy(samples, info.columns[column].kind)
                if kind is None or (found == "prefix" and detected.get("prefix")):
                    kind = found
                    strategy = {**strategy, **detected} if strategy.get("detect") else {**detected, **strategy}
        if kind == "int":
            return self.ctx.ids.next_int(name, table=table, column=column, start=int(strategy.get("start", 1)))
        if kind == "uuid":
            return self._unused(table, column, lambda: _as_uuid(self.ctx.ids.token(f"id:{name}", 32)))
        if kind == "hex":
            return self._unused(table, column, lambda: self.ctx.ids.token(f"id:{name}", int(strategy.get("length", 32))))
        prefix = str(strategy.get("prefix", ""))
        width = int(strategy.get("width", 0))
        return self.ctx.ids.next(name, prefix=prefix, width=width, table=table, column=column, start=int(strategy.get("start", 1)))

    def _unused(self, table: str, column: str, make: Any) -> Any:
        for _ in range(50):
            candidate = make()
            if not self.db.exists(f"SELECT 1 FROM {quote_ident(table)} WHERE {quote_ident(column)} = :v", v=candidate):
                return candidate
        raise RuntimeError(f"could not generate an unused {table}.{column}")

    # ------------------------------------------------------------------ reads
    def get(self, table: str, key: Any, *, column: str | None = None, scoped: bool = True) -> dict[str, Any] | None:
        """One row by primary key (or by ``column``), as stored. Rows of other tenants do not exist."""
        info = self.table(table)
        column = column or info.key
        if column is None:
            raise RuntimeError(f"table {table!r} has no single-column primary key; pass column=")
        if key is None:
            return None
        sql = f"SELECT * FROM {quote_ident(table)} WHERE {quote_ident(column)} = :key"
        params = {"key": self.to_db(table, column, key)}
        scope = self._scope_clause(table, params) if scoped else None
        if scope:
            sql += f" AND {scope}"
        rows = self.db.query(sql + f" ORDER BY {self.default_order(table)} LIMIT 1", params)
        return rows[0] if rows else None

    def require(self, table: str, key: Any, *, column: str | None = None, label: str | None = None, scoped: bool = True) -> dict[str, Any]:
        """Like :meth:`get`, but a missing row is a ``NOT_FOUND`` tool error."""
        row = self.get(table, key, column=column, scoped=scoped)
        if row is None:
            raise not_found(label or self.label(table), key)
        return row

    def where_sql(self, table: str, where: Mapping[str, Any] | None, prefix: str = "w", *, scoped: bool = True) -> tuple[str, dict[str, Any]]:
        """``column → value`` (list = IN, ``None`` = IS NULL) as a SQL condition plus its parameters."""
        params: dict[str, Any] = {}
        clauses = []
        scope = self._scope_clause(table, params, f"{prefix}_scope") if scoped else None
        if scope:
            clauses.append(scope)
        for index, (column, value) in enumerate((where or {}).items()):
            ident = quote_ident(column)
            if value is None:
                clauses.append(f"{ident} IS NULL")
            elif isinstance(value, (list, tuple, set, frozenset)):
                names = []
                for position, item in enumerate(value):
                    params[f"{prefix}{index}_{position}"] = self.to_db(table, column, item)
                    names.append(f":{prefix}{index}_{position}")
                clauses.append(f"{ident} IN ({', '.join(names)})" if names else "1 = 0")
            else:
                params[f"{prefix}{index}"] = self.to_db(table, column, value)
                clauses.append(f"{ident} = :{prefix}{index}")
        return " AND ".join(clauses) or "1 = 1", params

    def find(self, table: str, where: Mapping[str, Any] | None = None, *, order: str | None = None, limit: int | None = None, scoped: bool = True) -> list[dict[str, Any]]:
        """Rows matching ``where`` (column → value, list = IN, ``None`` = IS NULL), as stored."""
        condition, params = self.where_sql(table, where, scoped=scoped)
        sql = f"SELECT * FROM {quote_ident(table)} WHERE {condition} ORDER BY {order or self.default_order(table)}"
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        return self.db.query(sql, params)

    def first(self, table: str, where: Mapping[str, Any] | None = None, *, order: str | None = None, scoped: bool = True) -> dict[str, Any] | None:
        rows = self.find(table, where, order=order, limit=1, scoped=scoped)
        return rows[0] if rows else None

    def count(self, table: str, where: Mapping[str, Any] | None = None, *, scoped: bool = True) -> int:
        condition, params = self.where_sql(table, where, scoped=scoped)
        return int(self.db.scalar(f"SELECT COUNT(*) FROM {quote_ident(table)} WHERE {condition}", params) or 0)

    def display_columns(self, table: str) -> list[str]:
        """The column(s) that name a record for people (``tables.<t>.display``, or the usual suspects)."""
        return display_columns_of(self.table(table), self.table_options(table), self.label(table))

    def keys_by_name(self, table: str, text: Any, *, columns: Sequence[str] | None = None, partial: bool = False) -> list[Any]:
        """Primary keys of the records called ``text`` (case-insensitive; ``partial`` = contains)."""
        info = self.table(table)
        columns = list(columns or self.display_columns(table))
        if not columns or info.key is None:
            raise RuntimeError(f"table {table!r} has no display column; set tables.{table}.display in bindings.json")
        lookups = self.table_options(table).get("lookup") or {}

        def piece(column: str) -> str:
            if not info.has(column) and column in lookups:  # a looked-up column: read it from the referenced record
                rule = lookups[column]
                via = info.find(str(rule.get("via"))) or str(rule.get("via"))
                other = rule.get("table") or (info.fks.get(via) or (None, None))[0]
                other_key = self.table(other).key
                return f"COALESCE((SELECT {quote_ident(str(rule['column']))} FROM {quote_ident(other)} WHERE {quote_ident(other_key)} = {quote_ident(table)}.{quote_ident(via)}), '')"
            return f"COALESCE({quote_ident(column)}, '')"

        expression = " || ' ' || ".join(piece(column) for column in columns)
        wanted = " ".join(str(text).split()).lower()
        params: dict[str, Any] = {}
        if partial:
            params["name"] = "%" + wanted.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            condition = f"LOWER({expression}) LIKE :name ESCAPE '\\'"
        else:
            params["name"] = wanted
            condition = f"LOWER(TRIM({expression})) = :name"
        scope = self._scope_clause(table, params)
        sql = f"SELECT {quote_ident(info.key)} AS k FROM {quote_ident(table)} WHERE {condition}{' AND ' + scope if scope else ''} ORDER BY {self.default_order(table)}"
        return [row["k"] for row in self.db.query(sql, params)]

    def default_order(self, table: str) -> str:
        """A total order for deterministic results: the configured order, then the primary key."""
        info = self.table(table)
        parts = []
        configured = self.table_options(table).get("order")
        if configured:
            parts.append(str(configured))
        parts += [quote_ident(column) for column in info.pk] or ["rowid"]
        return ", ".join(parts)

    # ------------------------------------------------------------------ writes
    def check_references(self, table: str, values: Mapping[str, Any]) -> None:
        """Every foreign key in ``values`` must point at an existing row (``NOT_FOUND`` otherwise)."""
        info = self.table(table)
        for column, value in values.items():
            target = info.fks.get(column)
            if target is None or value is None:
                continue
            ref_table, ref_column = target
            if ref_table not in self.schema.tables or not ref_column:
                continue
            sql = f"SELECT 1 FROM {quote_ident(ref_table)} WHERE {quote_ident(ref_column)} = :v"
            params = {"v": value}
            scope = self._scope_clause(ref_table, params)
            if scope:
                sql += f" AND {scope}"
            if not self.db.query(sql + " LIMIT 1", params):
                raise ToolError(
                    ErrorCode.NOT_FOUND,
                    f"{column}={value!r} does not match any {self.label(ref_table)}.",
                    {"entity": self.label(ref_table), "field": column, "id": value},
                )

    def insert(self, table: str, values: Mapping[str, Any]) -> dict[str, Any]:
        """Insert a row and return it (as stored).

        Missing pieces are filled in: the primary key (continuing the table's id pattern) and the
        created/updated timestamps. Unknown columns are an error in the handler, not silently dropped.
        """
        info = self.table(table)
        unknown = [column for column in values if column not in info.columns]
        if unknown:
            raise RuntimeError(f"insert into {table!r}: unknown column(s) {', '.join(unknown)}")
        row = {column: self.to_db(table, column, value) for column, value in values.items()}
        scope = self.scope_of(table)
        if scope and row.get(scope[0]) is None:
            row[scope[0]] = scope[1]
        row.update(self._derived(table, row))
        key = info.key
        if key and row.get(key) is None:
            row[key] = self.new_id(table)
        for column, strategy in (self.table_options(table).get("auto") or {}).items():
            if not info.has(column) or row.get(column) is not None:
                continue
            if (strategy or {}).get("strategy") == "next":
                # The next position in a list: one more than the highest so far (optionally per group).
                condition, params = self.where_sql(table, {name: row.get(name) for name in strategy.get("within") or []}, scoped=False)
                highest = self.db.scalar(f"SELECT MAX({quote_ident(column)}) FROM {quote_ident(table)} WHERE {condition}", params)
                row[column] = int(highest or 0) + 1
            else:
                row[column] = self._generate(table, column, dict(strategy or {}))
        for column in stamp_columns(info, (*CREATED_COLUMNS, *UPDATED_COLUMNS)):
            if row.get(column) is None and info.columns[column].kind in ("datetime", "date", "text"):
                row[column] = self.now(table, column)
        self.check_references(table, row)
        self._write(lambda: self.db.insert(table, row), table)
        if key:
            return self.db.get(table, row[key], column=key) or dict(row)
        return self.first(table, {column: value for column, value in row.items() if value is not None}) or dict(row)

    def update(self, table: str, key: Any, changes: Mapping[str, Any], *, column: str | None = None, touch: bool = True) -> dict[str, Any]:
        """Update one row by primary key and return it (as stored). ``touch`` refreshes ``updated_at``."""
        info = self.table(table)
        column = column or info.key
        if column is None:
            raise RuntimeError(f"table {table!r} has no single-column primary key; pass column=")
        unknown = [name for name in changes if name not in info.columns]
        if unknown:
            raise RuntimeError(f"update of {table!r}: unknown column(s) {', '.join(unknown)}")
        current = self.require(table, key, column=column)
        values = {name: self.to_db(table, name, value) for name, value in changes.items()}
        values.update(self._derived(table, values))
        values = {name: value for name, value in values.items() if current.get(name) != value}
        if not values:
            return current
        self.check_references(table, values)
        if touch:
            for name in stamp_columns(info, UPDATED_COLUMNS):
                if name not in values:
                    values[name] = self.now(table, name)
        stored_key = current[column]
        self._write(lambda: self.db.update(table, values, {column: stored_key}), table)
        return self.db.get(table, values.get(column, stored_key), column=column) or {**current, **values}

    def _derived(self, table: str, values: Mapping[str, Any]) -> dict[str, Any]:
        """Copies kept next to a reference (``tables.<t>.derive``): ``service_display`` ← name of ``service``."""
        info = self.table(table)
        found: dict[str, Any] = {}
        for column, rule in (self.table_options(table).get("derive") or {}).items():
            if rule.get("text_of"):  # the plain-text twin of an HTML column
                source_column = rule["text_of"]
                if source_column in values and column not in values and info.has(column):
                    found[column] = html_to_text(values[source_column])
                continue
            via = rule.get("via")
            if via not in values or column in values or not info.has(column):
                continue
            target = rule.get("table") or (info.fks.get(via) or (None, None))[0]
            if target is None or target not in self.schema.tables:
                continue
            source = self.get(target, values[via], column=rule.get("key"), scoped=False) if values[via] is not None else None
            found[column] = source.get(rule["column"]) if source else None
        return found

    def delete(self, table: str, where: Mapping[str, Any], *, scoped: bool = True) -> int:
        """Delete rows; rows still referenced elsewhere produce a ``CONFLICT`` tool error."""
        if not where:
            raise RuntimeError("delete() needs a condition; use a full-table SQL statement on purpose if that is what you mean")
        condition, params = self.where_sql(table, where, scoped=scoped)
        return int(self._write(lambda: self.db.execute(f"DELETE FROM {quote_ident(table)} WHERE {condition}", params), table) or 0)

    def _write(self, action: Any, table: str) -> Any:
        try:
            return action()
        except IntegrityError as exc:
            raise integrity_error(exc, self.label(table)) from exc


# --------------------------------------------------------------------------- helpers
_BLOCK_END = re.compile(r"<\s*(br\s*/?|/p|/div|/li|/h[1-6]|/tr)\s*>", re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")


def plain_word(text: Any) -> str:
    """Spelling-insensitive form of a vocabulary word: ``FullDay``, ``full day`` and ``FULL_DAY`` are equal."""
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


def html_to_text(value: Any) -> Any:
    """``<div>Hello<br>there</div>`` → ``Hello there`` (tags removed, entities decoded, spacing tidied)."""
    if not isinstance(value, str):
        return value
    text = _TAG.sub("", _BLOCK_END.sub(" ", value))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def display_columns_of(info: Any, options: Mapping[str, Any] | None, label: str) -> list[str]:
    """Columns that name a record of this table for people: configured ``display`` or a conventional guess."""
    configured = (options or {}).get("display")
    if configured:
        names = [configured] if isinstance(configured, str) else list(configured)
        return [info.find(str(name)) or str(name) for name in names]
    for candidates in (["name"], [f"{label}_name"], ["title"], ["display_name"], ["full_name"], ["first_name", "last_name"]):
        found = [info.find(name) for name in candidates]
        if all(found):
            return [str(name) for name in found]
    named = [name for name in info.columns if name.lower().endswith("name") and name.lower() not in ("user_name", "username")]
    if len(named) == 1:
        return named
    for candidates in (["user_name"], ["username"], ["subject"], ["email"]):
        found = [info.find(name) for name in candidates]
        if all(found):
            return [str(name) for name in found]
    return []


def integrity_error(exc: IntegrityError, label: str) -> ToolError:
    """Turn a database constraint failure into the tool error an agent can act on."""
    message = str(getattr(exc, "orig", exc))
    lowered = message.lower()
    if "unique constraint failed" in lowered or "primary key" in lowered:
        columns = message.split(":", 1)[1].strip() if ":" in message else ""
        fields = [part.split(".")[-1].strip() for part in columns.split(",") if part.strip()]
        return conflict(f"A {label} with the same {', '.join(fields) or 'key'} already exists.", fields=fields)
    if "not null constraint failed" in lowered:
        column = message.split(":", 1)[1].strip().split(".")[-1] if ":" in message else "a required field"
        return validation_error(f"{column} is required.", field=column)
    if "foreign key constraint failed" in lowered:
        return conflict(f"This {label} is linked to other records (or refers to a record that does not exist), so the change was refused.")
    if "check constraint failed" in lowered:
        return validation_error(f"The values are not allowed for a {label}: {message.split(':', 1)[-1].strip()}.")
    return conflict(f"The change to this {label} violates a data rule: {message}.")


def _detect_id_strategy(samples: Sequence[Any], column_kind: str) -> tuple[str, dict[str, Any]]:
    values = [value for value in samples if value is not None]
    if not values:
        return ("int", {}) if column_kind == "int" else ("prefix", {"prefix": "", "width": 0})
    if all(isinstance(value, int) and not isinstance(value, bool) for value in values):
        return "int", {}
    texts = [str(value) for value in values]
    if all(_UUID.match(text) for text in texts):
        return "uuid", {}
    if all(_HEX32.match(text) for text in texts):
        return "hex", {"length": 32}
    matches = [_PREFIXED.match(text) for text in texts]
    if all(matches):
        prefixes = {match.group("prefix") for match in matches if match}
        if len(prefixes) == 1:
            widths = {len(match.group("number")) for match in matches if match}
            return "prefix", {"prefix": prefixes.pop(), "width": widths.pop() if len(widths) == 1 else 0}
    if all(re.fullmatch(r"[0-9a-f]+", text) for text in texts) and len({len(text) for text in texts}) == 1:
        return "hex", {"length": len(texts[0])}
    return "prefix", {"prefix": "", "width": 0}


def _as_uuid(token: str) -> str:
    return f"{token[0:8]}-{token[8:12]}-{token[12:16]}-{token[16:20]}-{token[20:32]}"


def _timestamp_format(sample: Any, kind: str) -> str:
    """A compact description of how a column writes timestamps (``iso``/``space``/``date`` + options)."""
    if not isinstance(sample, str) or not sample:
        return "date" if kind == "date" else "iso|Z|0"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sample):
        return "date"
    separator = "iso" if "T" in sample else "space"
    fraction = 0
    match = re.search(r"\.(\d+)", sample)
    if match:
        fraction = len(match.group(1))
    zone = ""
    if sample.endswith("Z"):
        zone = "Z"
    elif re.search(r"[+-]\d{2}:\d{2}$", sample):
        zone = "+00:00"
    elif re.search(r"[+-]\d{4}$", sample):
        zone = "+0000"
    return f"{separator}|{zone}|{fraction}"


def format_moment(moment: datetime, layout: str) -> str:
    moment = moment.astimezone(UTC)
    if layout == "date":
        return moment.strftime("%Y-%m-%d")
    parts = layout.split("|")
    separator = "T" if parts[0] == "iso" else " "
    zone = parts[1] if len(parts) > 1 else ""
    fraction = int(parts[2]) if len(parts) > 2 and parts[2] else 0
    text = moment.strftime(f"%Y-%m-%d{separator}%H:%M:%S")
    if fraction:
        text += "." + f"{moment.microsecond:06d}"[:fraction].ljust(fraction, "0")
    return text + zone
