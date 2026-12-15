"""What the data-driven tool engine knows about a gym database: tables, columns, keys, links.

Everything is read from the database itself (``PRAGMA table_info`` / ``foreign_key_list``), so the same
tool bindings work on every seed database that has the gym's schema.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from rlgym_core import INTERNAL_TABLE_PREFIX

from ..database import GymDatabase, quote_ident

_SNAKE_1 = re.compile(r"(.)([A-Z][a-z]+)")
_SNAKE_2 = re.compile(r"([a-z0-9])([A-Z])")
_IRREGULAR_SINGULAR = {"people": "person", "children": "child", "statuses": "status", "addresses": "address", "aliases": "alias", "data": "data"}


def snake(name: str) -> str:
    """``personId`` / ``$filter`` / ``ID`` → ``person_id`` / ``filter`` / ``id``."""
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_")
    return _SNAKE_2.sub(r"\1_\2", _SNAKE_1.sub(r"\1_\2", cleaned)).lower()


def singular(name: str) -> str:
    """Best-effort singular of a table name (``order_items`` → ``order_item``)."""
    head, _, last = name.rpartition("_")
    prefix = f"{head}_" if head else ""
    if last in _IRREGULAR_SINGULAR:
        return prefix + _IRREGULAR_SINGULAR[last]
    if last.endswith("ies") and len(last) > 4:
        return prefix + last[:-3] + "y"
    if last.endswith(("sses", "shes", "ches", "xes", "zes")):
        return prefix + last[:-2]
    if last.endswith("s") and not last.endswith(("ss", "us", "is")):
        return prefix + last[:-1]
    return name


def plural(name: str) -> str:
    """Best-effort plural of a singular label (``hr_case`` → ``hr_cases``)."""
    if singular(name) != name:  # already plural
        return name
    if name.endswith("y") and name[-2:-1] not in "aeiou":
        return name[:-1] + "ies"
    if name.endswith(("s", "x", "ch", "sh", "z")):
        return name + "es"
    return name + "s"


def column_kind(declared: str) -> str:
    """Value kind from a declared SQLite type: ``int`` ``float`` ``bool`` ``json`` ``datetime`` ``date`` ``text``."""
    upper = (declared or "").upper()
    if "BOOL" in upper:
        return "bool"
    if "JSON" in upper:
        return "json"
    if "TIMESTAMP" in upper or "DATETIME" in upper:
        return "datetime"
    if upper.startswith("DATE"):
        return "date"
    if "INT" in upper:
        return "int"
    if any(token in upper for token in ("REAL", "FLOA", "DOUB", "NUMERIC", "DECIMAL")):
        return "float"
    return "text"


@dataclass(frozen=True)
class Column:
    name: str
    declared: str
    kind: str
    not_null: bool = False
    has_default: bool = False


@dataclass
class Table:
    name: str
    columns: dict[str, Column]
    pk: list[str]
    #: column → (referenced table, referenced column)
    fks: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: normalised (snake_case) column name → real column name
    by_snake: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.by_snake = {}
        for name in self.columns:
            self.by_snake.setdefault(snake(name), name)

    @property
    def label(self) -> str:
        return singular(self.name)

    @property
    def key(self) -> str | None:
        """The single primary-key column, if the table has exactly one."""
        return self.pk[0] if len(self.pk) == 1 else None

    def has(self, column: str) -> bool:
        return column in self.columns

    def find(self, name: str) -> str | None:
        """Real column for ``name`` — exact, then case/camel-insensitive."""
        if name in self.columns:
            return name
        return self.by_snake.get(snake(name))


@dataclass
class DbSchema:
    tables: dict[str, Table]

    def table(self, name: str) -> Table:
        try:
            return self.tables[name]
        except KeyError:
            raise KeyError(f"table {name!r} does not exist in this database") from None

    def referencing(self, table: str) -> list[tuple[str, str, str]]:
        """``(child table, child column, referenced column)`` for every foreign key that points at ``table``."""
        found = []
        for child in self.tables.values():
            for column, (target, target_column) in child.fks.items():
                if target == table:
                    found.append((child.name, column, target_column))
        return found


def fingerprint(db: GymDatabase) -> str:
    """Stable id of the database's table layout (bindings are resolved once per layout)."""
    if db.dialect != "sqlite":
        raise RuntimeError("data-driven tools support SQLite gym databases only")
    rows = db.query("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    digest = hashlib.sha256()
    for row in rows:
        if row["name"].startswith(INTERNAL_TABLE_PREFIX):
            continue
        digest.update(f"{row['name']}\0{row['sql']}\0".encode())
    return digest.hexdigest()


def read_schema(db: GymDatabase) -> DbSchema:
    tables: dict[str, Table] = {}
    for name in db.table_names():
        quoted = quote_ident(name)
        info = db.query(f"PRAGMA table_info({quoted})")
        columns = {
            row["name"]: Column(
                name=row["name"],
                declared=row["type"] or "",
                kind=column_kind(row["type"] or ""),
                not_null=bool(row["notnull"]),
                has_default=row["dflt_value"] is not None,
            )
            for row in info
        }
        pk = [row["name"] for row in sorted((r for r in info if r["pk"]), key=lambda r: r["pk"])]
        fks: dict[str, tuple[str, str]] = {}
        for row in db.query(f"PRAGMA foreign_key_list({quoted})"):
            fks[row["from"]] = (row["table"], row["to"] or "")
        tables[name] = Table(name=name, columns=columns, pk=pk, fks=fks)
    # A foreign key declared without a target column refers to the target's primary key.
    for table in tables.values():
        for column, (target, target_column) in list(table.fks.items()):
            if not target_column and target in tables and tables[target].key:
                table.fks[column] = (target, tables[target].key or "")
    return DbSchema(tables)
