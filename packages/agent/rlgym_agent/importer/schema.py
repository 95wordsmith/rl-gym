"""Work out a gym's table layout from its seed files.

The seed files of an imported gym are *data only* (``INSERT`` statements, no ``CREATE TABLE``). This
module loads every seed into scratch tables and reads the layout off the data:

* **types** from the values (``INTEGER``, ``REAL``, ``TEXT``, ``BOOLEAN``, ``TIMESTAMP``, ``DATE``, ``JSON``);
* **primary keys** from naming and uniqueness (``id`` / ``<thing>_id`` / a unique first column / a
  junction's pair of references);
* **foreign keys** where a column's values are always found among another table's keys *and* the
  names agree (or there is only one possible target);
* the **union** of tables and columns over all seeds, so every seed fits one schema.

Every decision can be overridden in the gym's ``import.json`` (``schema`` section) and is listed in
the import report.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from rlgym_envruntime.seedsql import insert_target, run_script, split_statements
from rlgym_sdk.declarative import singular, snake

_HEADER = re.compile(r"^--\s*(Database Seed Data for|Database ID|MCP Server|Created|Description)\s*:\s*(.*)$", re.IGNORECASE)
_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_BOOLEAN_NAME = re.compile(
    r"^(is|has|can|should|allow|allows|enable|enabled|requires?|needs|was|did)_"
    r"|_(enabled|disabled|active|deleted|archived|verified|required|flag|allowed|visible|default|private|public|read|completed|breached|supported|only|billable|taxable|primary)$"
    r"|^(active|enabled|disabled|deleted|archived|verified|private|public|billable|checked|default|primary|occasional|available|locked|blocked|spam|urgent|read|closed|inactive|incoming|temporary|taxable)$",
    re.IGNORECASE,
)
_KEY_NAME = re.compile(r"(^|_)(id|wid|uuid|guid|key|code)$", re.IGNORECASE)
_UNIQUE_NAME = re.compile(r"^(email|number|sku|slug|username|user_name|serial_number)$", re.IGNORECASE)
_PERSON_TABLE = re.compile(r"^(users?|people|persons?|agents?|workers?|employees?|members?|contacts?|customers?)$", re.IGNORECASE)
_PERSON_COLUMN = re.compile(
    r"(^|_)(by|to|for|owner|manager|approver|assignee|requester|caller|responder|author|creator|reviewer|supervisor|agent|user|member|person|worker|employee|mentor|mentee|buyer|recipient|sender)(_id)?$",
    re.IGNORECASE,
)
_AUDIT_TIME = re.compile(r"^(created|updated|modified|sys_created|sys_updated)(_at|_on|_time|_date)?$|^(create|update)_time$|^last_(updated|modified)(_at|_on|_time)?$", re.IGNORECASE)
SQL_TYPES = ("INTEGER", "REAL", "TEXT", "BOOLEAN", "TIMESTAMP", "DATE", "JSON")
_GENERIC_TOKENS = {
    "info", "detail", "data", "type", "status", "item", "line", "log", "event", "entry", "record", "result", "value",
    "code", "name", "number", "config", "setting", "history", "id", "key", "note", "message", "attachment", "request",
}


@dataclass
class SeedFile:
    path: Path
    id: str
    name: str = ""
    description: str = ""
    created: datetime | None = None
    server: str = ""
    #: table → ordered column names its INSERT statements use
    tables: dict[str, list[str]] = field(default_factory=dict)
    rows: dict[str, int] = field(default_factory=dict)
    latest: datetime | None = None
    connection: sqlite3.Connection | None = None
    #: table → key column the table numbers by itself (never listed in an INSERT)
    implicit_ids: dict[str, str] = field(default_factory=dict)
    implicit_columns: set[tuple[str, str]] = field(default_factory=set)
    or_ignore: set[str] = field(default_factory=set)
    notes: list[str] = field(default_factory=list)


@dataclass
class ColumnInfo:
    name: str
    type: str = "TEXT"
    pk: bool = False
    autoincrement: bool = False
    unique: bool = False
    not_null: bool = False
    default: str | None = None
    fk: tuple[str, str] | None = None
    present_in: set[str] = field(default_factory=set)
    non_null: int = 0
    distinct_everywhere: bool = True
    note: str = ""


@dataclass
class TableInfo:
    name: str
    columns: dict[str, ColumnInfo] = field(default_factory=dict)
    pk: list[str] = field(default_factory=list)
    rows: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return singular(self.name)


@dataclass
class InferredSchema:
    tables: dict[str, TableInfo]
    seeds: list[SeedFile]
    notes: list[str] = field(default_factory=list)
    extra_sql: str = ""

    def to_sql(self) -> str:
        return render_schema(self)


# --------------------------------------------------------------------------- reading seeds
def read_header(path: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    with open(path, encoding="utf-8") as handle:
        for _ in range(40):
            line = handle.readline()
            if not line:
                break
            match = _HEADER.match(line.strip())
            if match:
                found.setdefault(match.group(1).lower(), match.group(2).strip())
    return found


def _parse_created(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone(UTC)


def _unquote(name: str) -> str:
    name = name.strip()
    if len(name) >= 2 and name[0] in "\"`[":
        return name[1:-1]
    return name


def load_seed(path: Path, *, seed_id: str | None = None, freeze_at: datetime | None = None, implicit_ids: dict[str, str] | None = None) -> SeedFile:
    """Parse one seed file and load it into typeless scratch tables (kept open on ``.connection``)."""
    header = read_header(path)
    created = _parse_created(header.get("created"))
    seed = SeedFile(
        path=path,
        id=seed_id or header.get("database id") or path.stem,
        name=header.get("database seed data for") or path.stem,
        description=header.get("description") or "",
        created=created,
        server=header.get("mcp server") or "",
    )
    text = path.read_text(encoding="utf-8")
    for line, statement in split_statements(text):
        target = insert_target(statement)
        if target is None:
            continue
        table, columns = target
        table = _unquote(table)
        if columns is None:
            raise ValueError(f"{path.name}:{line}: INSERT into {table!r} has no column list, so its layout cannot be inferred")
        known = seed.tables.setdefault(table, [])
        if re.match(r"\s*INSERT\s+OR\s+IGNORE", statement, re.IGNORECASE):
            seed.or_ignore.add(table)
        for column in columns:
            column = _unquote(column)
            if column not in known:
                known.append(column)
    freeze = freeze_at or created or datetime(2026, 1, 1, tzinfo=UTC)
    implicit = dict(implicit_ids or {})
    for _attempt in range(12):
        connection = sqlite3.connect(":memory:")
        for table, columns in seed.tables.items():
            cells = [_q(column) for column in columns]
            if table in implicit and implicit[table] not in columns:
                cells.insert(0, f"{_q(implicit[table])} INTEGER PRIMARY KEY AUTOINCREMENT")
            connection.execute(f"CREATE TABLE {_q(table)} ({', '.join(cells)})")
        report = run_script(connection, text, freeze_at=freeze)
        if report.ok:
            break
        # A statement reads a key the INSERTs never mention (``SELECT id FROM t``): the table numbers its own rows.
        missing = {match.group(1) for match in (re.search(r"no such column: (?:\w+\.)?(\w+)", problem) for problem in report.errors) if match}
        added = False
        for column in missing:
            if snake(column) != "id" and not snake(column).endswith("_id"):
                continue
            for table, columns in seed.tables.items():
                if table in implicit or column in columns:
                    continue
                if re.search(rf"(?:FROM|JOIN)\s+[\"`\[]?{re.escape(table)}\b", text, re.IGNORECASE) and (snake(column) == "id" or snake(column) == f"{snake(singular(table))}_id"):
                    implicit[table] = column
                    added = True
        connection.close()
        if not added:
            raise ValueError(f"{path.name}: the seed could not be loaded: " + "; ".join(report.errors[:5]))
    else:
        raise ValueError(f"{path.name}: the seed could not be loaded")
    connection.commit()
    seed.implicit_ids = implicit
    for table, column in implicit.items():
        if column not in seed.tables[table]:
            seed.tables[table].insert(0, column)
            seed.implicit_columns.add((table, column))
    # ``INSERT OR IGNORE`` only makes sense with a key: drop the repeats the original database would have ignored.
    for table in sorted(seed.or_ignore):
        key = next((column for column in seed.tables[table] if snake(column) == "id" and (table, column) not in seed.implicit_columns), None)
        if key is None:
            continue
        removed = connection.execute(f"DELETE FROM {_q(table)} WHERE rowid NOT IN (SELECT MIN(rowid) FROM {_q(table)} GROUP BY {_q(key)})").rowcount
        if removed:
            seed.notes.append(f"{table}: {removed} repeated row(s) skipped, as INSERT OR IGNORE does")
    connection.commit()
    for table in seed.tables:
        seed.rows[table] = int(connection.execute(f"SELECT COUNT(*) FROM {_q(table)}").fetchone()[0])
    seed.connection = connection
    return seed


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


# --------------------------------------------------------------------------- inference
def _column_profile(seed: SeedFile, table: str, column: str) -> dict[str, Any]:
    assert seed.connection is not None
    cursor = seed.connection.execute(f"SELECT {_q(column)} FROM {_q(table)} WHERE {_q(column)} IS NOT NULL")
    types: Counter[str] = Counter()
    values: set[Any] = set()
    count = 0
    flags = {"timestamp": True, "date": True, "json": True, "zero_one": True, "json_seen": False}
    latest: str | None = None
    for (value,) in cursor:
        count += 1
        values.add(value)
        if isinstance(value, bool) or isinstance(value, int):
            types["integer"] += 1
            flags["timestamp"] = flags["date"] = flags["json"] = False
            if value not in (0, 1):
                flags["zero_one"] = False
        elif isinstance(value, float):
            types["real"] += 1
            flags["timestamp"] = flags["date"] = flags["json"] = flags["zero_one"] = False
        elif isinstance(value, str):
            types["text"] += 1
            flags["zero_one"] = False
            text = value.strip()
            if flags["timestamp"] and not _TIMESTAMP.match(text):
                flags["timestamp"] = False
            if flags["date"] and not _DATE.match(text):
                flags["date"] = False
            if (flags["timestamp"] or flags["date"]) and (latest is None or text > latest):
                latest = text
            if flags["json"]:
                if text[:1] in "{[":
                    try:
                        json.loads(text)
                        flags["json_seen"] = True
                    except ValueError:
                        flags["json"] = False
                else:
                    flags["json"] = False
        else:
            types["blob"] += 1
            flags = dict.fromkeys(flags, False)
    return {"types": types, "values": values, "count": count, "unique": len(values) == count, "latest": latest, **flags}


def _decide_type(name: str, profiles: list[dict[str, Any]], boolean_hints: set[str], hints: dict[str, str]) -> str:
    types: Counter[str] = Counter()
    for profile in profiles:
        types.update(profile["types"])
    total = sum(types.values())
    key = snake(name)
    if total == 0:
        if key in hints:
            return hints[key]
        if _AUDIT_TIME.match(key) or key.endswith(("_at", "_on")) and not key.endswith("_reason"):
            return "TIMESTAMP"
        if _BOOLEAN_NAME.search(key) or key in boolean_hints:
            return "BOOLEAN"
        return "TEXT"
    if types.keys() <= {"integer"}:
        if all(profile["zero_one"] for profile in profiles if profile["count"]) and (key in boolean_hints or _BOOLEAN_NAME.search(key)):
            return "BOOLEAN"
        return "INTEGER"
    if types.keys() <= {"integer", "real"}:
        return "REAL"
    if types.keys() <= {"text"}:
        filled = [profile for profile in profiles if profile["count"]]
        if all(profile["date"] for profile in filled):
            return "DATE"
        if all(profile["timestamp"] or profile["date"] for profile in filled):
            return "TIMESTAMP"
        if all(profile["json"] for profile in filled) and any(profile["json_seen"] for profile in filled):
            return "JSON"
        return "TEXT"
    return "TEXT"


def tool_type_hints(tools: list[dict[str, Any]]) -> tuple[set[str], dict[str, str]]:
    """Parameter names that are booleans in every tool that has them, and other name → SQL type hints."""
    seen: dict[str, set[str]] = {}

    def walk(schema: Any, depth: int = 0) -> None:
        if not isinstance(schema, dict) or depth > 4:
            return
        for name, sub in (schema.get("properties") or {}).items():
            if isinstance(sub, dict):
                kind = sub.get("type")
                kinds = [item for item in kind if item != "null"] if isinstance(kind, list) else [kind]
                for option in sub.get("anyOf") or sub.get("oneOf") or []:
                    if isinstance(option, dict) and option.get("type") not in (None, "null"):
                        kinds.append(option.get("type"))
                seen.setdefault(snake(name), set()).update(str(item) for item in kinds if item)
                walk(sub, depth + 1)
                walk(sub.get("items"), depth + 1)

    for tool in tools:
        walk(tool.get("inputSchema") or tool.get("input_schema") or {})
    booleans = {name for name, kinds in seen.items() if kinds == {"boolean"}}
    hints = {name: {"integer": "INTEGER", "number": "REAL", "boolean": "BOOLEAN"}[next(iter(kinds))] for name, kinds in seen.items() if len(kinds) == 1 and next(iter(kinds)) in ("integer", "number", "boolean")}
    return booleans, hints


def _tokens(name: str) -> list[str]:
    return [singular(part) for part in snake(name).split("_") if part and part != "id"]


def _affinity(column: str, target: TableInfo, own: TableInfo) -> int:
    """How strongly the name of ``column`` points at ``target`` (0 = not at all … 3 = it is named after it)."""
    key = snake(column)
    base = key[:-3] if key.endswith("_id") else (key[:-4] if key.endswith("_ids") else key)
    names = {snake(target.name), snake(target.label)}
    if base in names or singular(base) in names:
        return 3
    target_tokens = _tokens(target.name)
    base_tokens = _tokens(base)
    if target is own:
        if any(word in base_tokens for word in ("parent", "child", "related", "original", "duplicate", "master", "root", "previous", "next", "merged")):
            return 2
        return 0
    if target_tokens and base_tokens[-len(target_tokens):] == target_tokens:
        return 2
    if target_tokens and target_tokens[-1:] == base_tokens[-1:] and target_tokens[-1] not in _GENERIC_TOKENS:
        return 2
    label = snake(target.label)
    if len(base) >= 3 and base != label and (label.startswith(base) or any(token.startswith(base) for token in target_tokens[-1:])):
        return 2  # abbreviations: org_id → organization, perm_id → permission
    if _PERSON_TABLE.match(target.name) and _PERSON_COLUMN.search(key):
        return 2
    if set(base_tokens) & set(target_tokens):
        return 1
    return 0


def infer_schema(
    seeds: list[SeedFile],
    *,
    tools: list[dict[str, Any]] | None = None,
    overrides: dict[str, Any] | None = None,
) -> InferredSchema:
    """Combine every seed's layout into one schema. ``overrides`` is the ``schema`` section of ``import.json``."""
    overrides = overrides or {}
    table_overrides: dict[str, Any] = overrides.get("tables") or {}
    boolean_hints, type_hints = tool_type_hints(tools or [])
    schema = InferredSchema(tables={}, seeds=seeds, extra_sql=str(overrides.get("extra_sql") or ""))

    # -- union of tables and columns, in first-seen order ---------------------------------
    for seed in seeds:
        for table, columns in seed.tables.items():
            info = schema.tables.setdefault(table, TableInfo(name=table))
            info.rows[seed.id] = seed.rows.get(table, 0)
            for column in columns:
                entry = info.columns.setdefault(column, ColumnInfo(name=column))
                entry.present_in.add(seed.id)
                if (table, column) in seed.implicit_columns:
                    entry.autoincrement = True
        schema.notes.extend(f"{seed.id}: {note}" for note in seed.notes)

    profiles: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for table in schema.tables.values():
        for column in table.columns.values():
            per_seed = {seed.id: _column_profile(seed, table.name, column.name) for seed in seeds if column.name in seed.tables.get(table.name, [])}
            profiles[(table.name, column.name)] = per_seed
            column.non_null = sum(profile["count"] for profile in per_seed.values())
            column.distinct_everywhere = all(profile["unique"] for profile in per_seed.values())
            column.type = _decide_type(column.name, list(per_seed.values()), boolean_hints, type_hints)

    # -- primary keys ------------------------------------------------------------------------
    for table in schema.tables.values():
        forced = (table_overrides.get(table.name) or {}).get("pk")
        if forced is not None:
            table.pk = [forced] if isinstance(forced, str) else list(forced)
        else:
            table.pk = _guess_pk(table, seeds, profiles, schema)
        for name in table.pk:
            column = table.columns[name]
            column.pk = True
            column.not_null = True
        if len(table.pk) == 1:
            column = table.columns[table.pk[0]]
            seeds_with_table = {seed.id for seed in seeds if table.name in seed.tables}
            if column.autoincrement:
                column.type = "INTEGER"
            elif column.present_in != seeds_with_table:
                if column.type != "INTEGER":
                    table.notes.append(f"key column {column.name!r} is missing from some seeds but is not numeric — rows of those seeds cannot be loaded")
                column.autoincrement = True
                column.type = "INTEGER"
            elif column.type == "BOOLEAN":
                column.type = "INTEGER"
        if not table.pk:
            table.notes.append("no primary key could be identified")

    # -- foreign keys ------------------------------------------------------------------------
    key_values: dict[tuple[str, str], set[Any]] = {}
    for table in schema.tables.values():
        if len(table.pk) == 1:
            for seed_id, profile in profiles[(table.name, table.pk[0])].items():
                key_values[(table.name, seed_id)] = profile["values"]
    forced_fks: dict[str, Any] = overrides.get("fks") or {}
    blocked = set(overrides.get("no_fk") or [])
    for table in schema.tables.values():
        for column in table.columns.values():
            ref = f"{table.name}.{column.name}"
            if ref in forced_fks:
                target = forced_fks[ref]
                if target:
                    target_table, _, target_column = str(target).partition(".")
                    column.fk = (target_table, target_column or schema.tables[target_table].pk[0])
                continue
            if ref in blocked or (column.pk and len(table.pk) == 1) or column.type not in ("INTEGER", "TEXT"):
                continue
            column.fk = _guess_fk(table, column, schema, profiles[(table.name, column.name)], key_values)

    # -- uniqueness, defaults ----------------------------------------------------------------
    for table in schema.tables.values():
        seeds_with_table = {seed.id for seed in seeds if table.name in seed.tables}
        column_overrides: dict[str, Any] = (table_overrides.get(table.name) or {}).get("columns") or {}
        for column in table.columns.values():
            if not column.pk and column.distinct_everywhere and column.non_null >= 20 and _UNIQUE_NAME.search(snake(column.name)) and column.fk is None:
                column.unique = True
            if column.present_in != seeds_with_table and not column.pk:
                if column.type == "TIMESTAMP":
                    column.default = "CURRENT_TIMESTAMP"
                    column.note = "missing from some seeds: filled with the seed's start time"
                else:
                    column.note = "missing from some seeds: empty there"
            forced = column_overrides.get(column.name) or {}
            if "type" in forced:
                column.type = str(forced["type"]).upper()
            if "unique" in forced:
                column.unique = bool(forced["unique"])
            if "default" in forced:
                column.default = forced["default"]
            if "not_null" in forced:
                column.not_null = bool(forced["not_null"])

    # -- when each seed "is" -----------------------------------------------------------------
    for seed in seeds:
        per_table: list[datetime] = []
        for table, columns in seed.tables.items():
            latest: str | None = None
            for name in columns:
                if not _AUDIT_TIME.match(snake(name)):
                    continue
                value = profiles[(table, name)][seed.id]["latest"]
                if value and (latest is None or _comparable(value) > _comparable(latest)):
                    latest = value
            moment = _parse_created(latest.replace(" ", "T") if latest else None)
            if moment is not None:
                per_table.append(moment)
        seed.latest = _latest_activity(per_table)
    return schema


def _latest_activity(per_table: list[datetime]) -> datetime | None:
    """The moment the data "ends": the latest audit timestamp, ignoring a table that is far ahead of all others.

    Generated data sometimes dates one table (holiday calendars, say) a year or more after
    everything else. Taking that as "now" would make every ticket look ancient, so a table whose
    latest record is more than 30 days later than the next table's is left out.
    """
    moments = sorted(per_table, reverse=True)
    while len(moments) > 1 and moments[0] - moments[1] > timedelta(days=30):
        moments.pop(0)
    return moments[0] if moments else None


def _comparable(text: str) -> str:
    return text.replace("T", " ")[:19]


def _guess_pk(table: TableInfo, seeds: list[SeedFile], profiles: dict[tuple[str, str], dict[str, dict[str, Any]]], schema: InferredSchema) -> list[str]:
    names = list(table.columns)

    def usable(name: str) -> bool:
        per_seed = profiles[(table.name, name)]
        if not per_seed:
            return False
        for seed in seeds:
            if table.name not in seed.tables or name not in per_seed.get(seed.id, {"values": None}) and seed.id not in per_seed:
                continue
            profile = per_seed[seed.id]
            if profile["count"] != seed.rows.get(table.name, 0) or not profile["unique"]:
                return False
        return True

    audit = {"created_at", "updated_at", "deleted_at", "created_on", "updated_on", "create_time", "update_time"}

    def junction() -> list[str]:
        """A link table: its reference columns identify the row together."""
        references = [name for name in names if snake(name).endswith("_id")]
        others = [name for name in names if snake(name) not in audit]
        if len(references) < 2 or len(references) < len(others) - 3:
            return []
        for seed in seeds:
            if table.name not in seed.tables or seed.connection is None:
                continue
            if any(name not in seed.tables[table.name] for name in references):
                return []
            joined = " || char(31) || ".join(f"COALESCE({_q(name)}, char(30))" for name in references)
            total, different = seed.connection.execute(f"SELECT COUNT(*), COUNT(DISTINCT {joined}) FROM {_q(table.name)}").fetchone()
            nulls = seed.connection.execute(f"SELECT COUNT(*) FROM {_q(table.name)} WHERE {' OR '.join(f'{_q(name)} IS NULL' for name in references)}").fetchone()[0]
            if total != different or nulls:
                return []
        return references

    def names_other_table(name: str) -> bool:
        return any(other is not table and _affinity(name, other, table) >= 3 for other in schema.tables.values())

    own = [name for name in names if snake(name) == "id"]
    own += [name for name in names if snake(name) in (f"{snake(table.label)}_id", f"{snake(table.name)}_id")]
    # Reference-like columns that are not named after another table are the table's own key.
    own += [name for name in names if _KEY_NAME.search(snake(name)) and name not in own and not names_other_table(name)]
    for name in own:
        if usable(name):
            return [name]
    linked = junction()
    if linked:
        return linked
    # A one-to-one extension of another table (``rating_aggregate.store_id``): its first column is the key.
    if names and _KEY_NAME.search(snake(names[0])) and usable(names[0]):
        return [names[0]]
    if names and usable(names[0]) and snake(names[0]).endswith(("_type", "_name", "name", "_key")) and len(names) > 1:
        return [names[0]]
    return []


def _guess_fk(
    table: TableInfo,
    column: ColumnInfo,
    schema: InferredSchema,
    per_seed: dict[str, dict[str, Any]],
    key_values: dict[tuple[str, str], set[Any]],
) -> tuple[str, str] | None:
    filled = {seed_id: profile["values"] for seed_id, profile in per_seed.items() if profile["count"]}
    key = snake(column.name)
    candidates: list[tuple[int, TableInfo]] = []
    for target in schema.tables.values():
        if len(target.pk) != 1:
            continue
        target_key = target.columns[target.pk[0]]
        if (target_key.type == "INTEGER") != (column.type == "INTEGER"):
            continue
        if target is table and target_key.name == column.name:
            continue
        if filled and not all((target.name, seed_id) in key_values and values <= key_values[(target.name, seed_id)] for seed_id, values in filled.items()):
            continue
        candidates.append((_affinity(column.name, target, table), target))
    if not candidates:
        return None
    best = max(score for score, _ in candidates)
    top = [target for score, target in candidates if score == best]
    if not filled:
        # No data to confirm: only trust a column that is plainly named after a table.
        if best == 3 and len(top) == 1 and key.endswith("_id"):
            return top[0].name, top[0].pk[0]
        return None
    distinct = set().union(*filled.values())
    if best >= 2 and len(top) == 1:
        return top[0].name, top[0].pk[0]
    if column.type == "TEXT" and len(candidates) == 1 and best >= 0:
        id_like = all(isinstance(value, str) and (len(value) >= 6 or any(ch.isdigit() for ch in value)) for value in list(distinct)[:50])
        if id_like and (len(distinct) >= 2 or key.endswith(("_id", "_by", "_to"))):
            return candidates[0][1].name, candidates[0][1].pk[0]
    if best == 1 and len(top) == 1 and key.endswith("_id"):
        return top[0].name, top[0].pk[0]
    return None


# --------------------------------------------------------------------------- output
def render_schema(schema: InferredSchema) -> str:
    lines = [
        "-- Generated by `gymctl import-mcp` from the gym's seed files. Do not edit by hand:",
        "-- change the `schema` section of import.json and run the importer again.",
        "PRAGMA foreign_keys = ON;",
        "",
    ]
    indexes: list[str] = []
    for table in schema.tables.values():
        parts = []
        single = len(table.pk) == 1
        for column in table.columns.values():
            text = f"    {_q(column.name)} {column.type}"
            if column.pk and single:
                text += " PRIMARY KEY" + (" AUTOINCREMENT" if column.autoincrement else "")
            elif column.not_null:
                text += " NOT NULL"
            if column.unique:
                text += " UNIQUE"
            if column.default is not None:
                text += f" DEFAULT {column.default}"
            if column.fk:
                text += f" REFERENCES {_q(column.fk[0])}({_q(column.fk[1])})"
                if not column.pk:
                    indexes.append(f"CREATE INDEX {_q(f'idx_{table.name}_{column.name}')} ON {_q(table.name)}({_q(column.name)});")
            parts.append(text)
        if len(table.pk) > 1:
            parts.append(f"    PRIMARY KEY ({', '.join(_q(name) for name in table.pk)})")
        lines.append(f"CREATE TABLE {_q(table.name)} (")
        lines.append(",\n".join(parts))
        lines.append(");")
        lines.append("")
    lines.extend(indexes)
    if schema.extra_sql.strip():
        lines += ["", "-- Added by import.json → schema.extra_sql", schema.extra_sql.strip()]
    return "\n".join(lines).rstrip() + "\n"


def describe_schema(schema: InferredSchema, *, columns: bool = True) -> str:
    """Compact text digest: one line per table (for reviews and the import report)."""
    lines = []
    for table in schema.tables.values():
        rows = "/".join(str(table.rows.get(seed.id, 0)) for seed in schema.seeds)
        head = f"{table.name} [{rows}] pk={','.join(table.pk) or '-'}"
        if not columns:
            lines.append(head)
            continue
        cells = []
        for column in table.columns.values():
            cell = column.name
            short = {"INTEGER": "i", "REAL": "n", "TEXT": "", "BOOLEAN": "b", "TIMESTAMP": "ts", "DATE": "d", "JSON": "j"}[column.type] if column.type in SQL_TYPES else column.type
            if short:
                cell += f":{short}"
            if column.fk:
                cell += f"→{column.fk[0]}"
            if column.unique:
                cell += "!"
            if column.autoincrement:
                cell += "++"
            cells.append(cell)
        lines.append(f"{head} :: {', '.join(cells)}")
    return "\n".join(lines)
