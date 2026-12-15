"""Guess, for every tool of an imported gym, which operation on which table it performs.

The guess comes from the tool's name (``list_incidents`` → *list* the ``incident`` table) and from how
well its parameters match a table's columns. It is only a starting point: every guess is written to
``tools/bindings.json`` where it can be read, and anything in the gym's ``import.json`` overrides it.
Tools that cannot be matched with confidence are reported, never silently bound.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from rlgym_sdk import GymDatabase
from rlgym_sdk.database import quote_ident
from rlgym_sdk.declarative import (
    BindingError,
    DbSchema,
    Table,
    build_plan,
    column_for,
    is_control_parameter,
    match_column,
    singular,
    snake,
)
from rlgym_sdk.declarative.engine import SIZE_NAMES, Plan

READ_VERBS = {"get", "list", "find", "fetch", "retrieve", "search", "filter", "show", "check", "read", "view", "lookup"}
COUNT_VERBS = {"count", "total", "sum", "avg", "average"}
CREATE_VERBS = {"create", "add", "register", "insert", "new", "record", "link", "map", "send", "post", "onboard", "submit"}
UPDATE_VERBS = {"update", "edit", "modify", "patch", "change", "set", "revise", "rename"}
DELETE_VERBS = {"delete", "remove", "unlink", "destroy"}
ALL_VERBS = READ_VERBS | COUNT_VERBS | CREATE_VERBS | UPDATE_VERBS | DELETE_VERBS
STOP_WORDS = {
    "new", "all", "a", "an", "the", "my", "of", "for", "to", "from", "by", "in", "on", "with", "using", "and", "details",
    "detail", "info", "list", "given", "wise", "per", "id", "name", "number", "sum", "count", "total", "average", "avg",
}


_PARTIAL = re.compile(r"partial(ly)?[ -]match|substring|\bcontains\b|case[- ]insensitive (search|match)|fuzzy|\bkeyword\b", re.IGNORECASE)
_EXACT = re.compile(r"\bexact", re.IGNORECASE)
_UNCHANGED = re.compile(r"idempotency|different from (the )?current|match(es)? (the )?current values?|no changes? (were |was )?(detected|made)", re.IGNORECASE)
_UNIQUE_PARAM = re.compile(r"\bmust be unique\b|\(unique\b|\bunique[,)]|\bunique name\b", re.IGNORECASE)
_UNIQUE_SENTENCE = re.compile(r"([A-Za-z_]+) must be unique", re.IGNORECASE)
_BY_NAME = re.compile(r"\bnames?\b", re.IGNORECASE)
_BY_ID = re.compile(r"\bids?\b|_id\b|\bidentifier\b|\buuid\b", re.IGNORECASE)
_DEFAULT = re.compile(r"\bdefaults?(?: value)?(?: to| is|:| =)\s*[`'\"]?([A-Za-z0-9_.-]+)", re.IGNORECASE)


def merge_binding(base: dict[str, Any], extra: dict[str, Any] | None) -> dict[str, Any]:
    """``extra`` on top of ``base``; the dictionary-valued parts (args, set, defaults, …) are merged key by key."""
    merged = dict(base)
    for key, value in (extra or {}).items():
        if key in ("args", "defaults", "set", "where", "include", "when") and isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        elif value is None:
            merged.pop(key, None)
        else:
            merged[key] = value
    return merged


def _texty(schema: dict[str, Any]) -> bool:
    kind = schema.get("type")
    if kind == "array":
        return (schema.get("items") or {}).get("type") == "string"
    return kind == "string" and not schema.get("enum")


def _has_display(tables: dict[str, Table] | None, target: str, table_options: dict[str, Any] | None) -> bool:
    from rlgym_sdk.declarative.toolkit import display_columns_of

    info = (tables or {}).get(target)
    options = (table_options or {}).get(target) or {}
    return bool(info is not None and display_columns_of(info, options, str(options.get("label") or target)))


def refine_from_text(
    definition: dict[str, Any],
    binding: dict[str, Any],
    table: Table,
    create_defaults: dict[str, Any] | None = None,
    *,
    tables: dict[str, Table] | None = None,
    table_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply the rules a tool states in words: partial-match filters, unique fields, defaults, "nothing changed" errors."""
    op = binding.get("op")
    description = str(definition.get("description") or "")
    properties: dict[str, Any] = (definition.get("input_schema") or {}).get("properties") or {}
    reading = op in ("list", "count", "aggregate") or (op == "delete" and binding.get("match") == "filters")
    args: dict[str, Any] = dict(binding.get("args") or {})
    unique: list[Any] = list(binding.get("unique") or [])
    defaults: dict[str, Any] = dict(binding.get("defaults") or {})
    taken = {group if isinstance(group, str) else tuple(group) for group in unique}
    keys = binding.get("key") or []
    for param, schema in properties.items():
        if not isinstance(schema, dict) or param in args:
            continue
        text = str(schema.get("description") or "")
        column = match_column(table, param)
        if column is None:
            continue
        info = table.columns[column]
        if column in table.fks and op != "get" and param not in keys and _BY_NAME.search(text) and not _BY_ID.search(text) and _texty(schema) and _has_display(tables, table.fks[column][0], table_options):
            # "Assignment group name", "User name in format 'first_name last_name'": the caller names the record.
            entry: dict[str, Any] = {"column": column, "by": "display"}
            if reading and _PARTIAL.search(text) and not _EXACT.search(text):
                entry["cmp"] = "like"
            args[param] = entry
            continue
        if reading and info.kind == "text" and column not in table.fks and _PARTIAL.search(text) and not _EXACT.search(text) and _is_plain(schema, "string"):
            args[param] = {"cmp": "like"}
        if op in ("create", "update") and column not in table.pk and param not in keys and info.kind == "text" and (_UNIQUE_PARAM.search(text)) and column not in taken:
            unique.append(column)
            taken.add(column)
        if op == "create" and column not in defaults:
            if schema.get("default") not in (None, "", [], {}):
                defaults[column] = schema["default"]
            else:
                found = _DEFAULT.search(text)
                value = _default_value(found.group(1), schema) if found else None
                if value is not None:
                    defaults[column] = value
    if op in ("create", "update"):
        for word in _UNIQUE_SENTENCE.findall(description):
            param = next((name for name in properties if snake(name) == snake(word)), None)
            column = match_column(table, param) if param else None
            if column and column not in taken and column not in table.pk and table.columns[column].kind == "text":
                unique.append(column)
                taken.add(column)
    if op == "create":
        # A default also covers a column the tool has an optional parameter for: it applies when the call leaves it out.
        required = {match_column(table, param) for param in (definition.get("input_schema") or {}).get("required") or []}
        for column, value in (create_defaults or {}).items():
            real = table.find(column)
            if real and real not in required and real not in defaults and real not in (binding.get("set") or {}):
                defaults[real] = value
    result = dict(binding)
    if args:
        result["args"] = args
    if unique:
        result["unique"] = unique
    if defaults:
        result["defaults"] = defaults
    if op == "update" and _UNCHANGED.search(description):
        result["reject_unchanged"] = True
    return result


def _is_plain(schema: dict[str, Any], kind: str) -> bool:
    return schema.get("type") == kind and not schema.get("enum")


def _default_value(word: str, schema: dict[str, Any]) -> Any:
    word = word.strip(".")
    kind = schema.get("type")
    if kind == "boolean":
        return {"true": True, "false": False}.get(word.lower())
    if schema.get("enum"):
        return next((value for value in schema["enum"] if str(value).lower() == word.lower()), None)
    if kind == "integer" and re.fullmatch(r"-?\d+", word):
        return int(word)
    return None


@dataclass
class Guess:
    tool: str
    binding: dict[str, Any] | None = None
    plan: Plan | None = None
    confidence: str = "none"  # high | medium | low | none
    notes: list[str] = field(default_factory=list)


def _words(name: str) -> list[str]:
    return [singular(part) for part in snake(name).split("_") if part]


def split_name(name: str) -> tuple[str, list[str]]:
    """``paypal_create_product`` → ``("create", ["product"])`` (a leading product prefix is dropped)."""
    parts = snake(name).split("_")
    if parts and parts[0] not in ALL_VERBS and len(parts) > 1 and parts[1] in ALL_VERBS:
        parts = parts[1:]
    if len(parts) > 2 and parts[0] in READ_VERBS and parts[1] in COUNT_VERBS:
        parts = parts[1:]  # get_count_of_incidents_priority_wise → count …
    return (parts[0] if parts else ""), [singular(part) for part in parts[1:]]


def verb_class(verb: str) -> str | None:
    for kind, verbs in (("read", READ_VERBS), ("count", COUNT_VERBS), ("create", CREATE_VERBS), ("update", UPDATE_VERBS), ("delete", DELETE_VERBS)):
        if verb in verbs:
            return kind
    return None


def _coverage(table: Table, params: list[str], reading: bool) -> float:
    relevant = [param for param in params if not (reading and is_control_parameter(param) and match_column(table, param) is None)]
    if not relevant:
        return 0.0
    return sum(1 for param in relevant if column_for(table, param, reading=reading)) / len(relevant)


def rank_tables(rest: list[str], params: list[str], schema: DbSchema, *, reading: bool) -> list[tuple[float, float, float, Table]]:
    """Tables ordered by how well they fit the tool: ``(score, name score, parameter coverage, table)``."""
    param_words = {word for param in params for word in _words(param)}
    subject = [word for word in rest if word not in STOP_WORDS]
    core = [word for word in subject if word not in param_words] or subject
    ranked = []
    for table in schema.tables.values():
        table_words = _words(table.name)
        best = 0.0
        for words in (core, subject):
            if not words:
                continue
            overlap = len(set(words) & set(table_words))
            score = overlap / len(set(words) | set(table_words))
            if "_".join(words) in ("_".join(table_words), snake(table.label)):
                score = 1.0
            best = max(best, score)
        coverage = _coverage(table, params, reading)
        total = 0.55 * best + 0.45 * coverage if params else best
        ranked.append((round(total, 4), round(best, 4), round(coverage, 4), table))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[3].name))
    return ranked


def _unique_in_data(db: GymDatabase, table: Table, columns: list[str]) -> bool:
    if not columns:
        return False
    rows = int(db.scalar(f"SELECT COUNT(*) FROM {quote_ident(table.name)}") or 0)
    if rows < 2:
        return len(columns) == 1 and (columns[0] in table.pk or snake(columns[0]).endswith(("_id", "number", "email")))
    joined = " || char(31) || ".join(f"COALESCE(CAST({quote_ident(column)} AS TEXT), char(30))" for column in columns)
    distinct = int(db.scalar(f"SELECT COUNT(DISTINCT {joined}) FROM {quote_ident(table.name)}") or 0)
    return distinct == rows


def _numeric_column_in_name(table: Table, rest: list[str]) -> str | None:
    words = [word for word in rest if word]
    for size in range(len(words), 0, -1):
        for start in range(len(words) - size + 1):
            for candidate in ("_".join(words[start : start + size]), "_".join(words[start : start + size]) + "s"):
                column = table.find(candidate)
                if column and table.columns[column].kind in ("int", "float"):
                    return column
    return None


def _group_columns(table: Table, rest: list[str], properties: dict[str, Any]) -> list[str]:
    groups: list[str] = []
    for marker in ("by", "per"):
        if marker in rest:
            tail = rest[rest.index(marker) + 1 :]
            for size in range(len(tail), 0, -1):
                column = match_column(table, "_".join(tail[:size]))
                if column:
                    groups.append(column)
                    break
    if "wise" in rest:
        head = rest[: rest.index("wise")]
        for size in range(1, len(head) + 1):
            column = match_column(table, "_".join(head[-size:]))
            if column:
                groups.append(column)
                break
    if not groups:
        arrays = [param for param, schema in properties.items() if isinstance(schema, dict) and schema.get("type") == "array"]
        if len(arrays) == 1 and match_column(table, arrays[0]):
            groups.append(match_column(table, arrays[0]) or "")
    return list(dict.fromkeys(group for group in groups if group))


_ODATA_OPTIONS = {"select", "expand", "top", "skip", "orderby", "order_by"}


def _speaks_odata(definition: dict[str, Any]) -> bool:
    """A tool whose ``filter`` parameter is an OData expression (``status eq 'Active'``), not a column.

    Recognised by a text ``filter`` parameter next to another OData query option, or by a
    description that says so.
    """
    properties: dict[str, Any] = (definition.get("input_schema") or {}).get("properties") or {}
    names = {snake(name) for name in properties}
    if not names & {"filter", "filter_param"}:
        return False
    described = " ".join(str(spec.get("description") or "") for spec in properties.values() if isinstance(spec, dict)) + " " + str(definition.get("description") or "")
    return bool(names & _ODATA_OPTIONS) or "odata" in described.lower()


def guess_binding(
    definition: dict[str, Any],
    schema: DbSchema,
    db: GymDatabase,
    table_options: dict[str, Any] | None = None,
    *,
    given: dict[str, Any] | None = None,
    create_defaults: dict[str, Any] | None = None,
) -> Guess:
    """Best binding for one tool, verified against the schema.

    ``given`` is what ``import.json`` already says about the tool (a table, an operation, argument
    mappings …): the guess starts from it and it always wins.
    """
    name = definition["name"]
    guess = Guess(tool=name)
    verb, rest = split_name(name)
    kind = verb_class(verb)
    input_schema = definition.get("input_schema") or {}
    properties: dict[str, Any] = input_schema.get("properties") or {}
    required = [param for param in input_schema.get("required") or [] if param in properties]
    params = list(properties)
    given = dict(given or {})
    if "odata" not in given and _speaks_odata(definition):
        given["odata"] = True
    forced_op = given.get("op")
    if forced_op:
        kind = {"get": "read", "list": "read", "count": "count", "aggregate": "count", "create": "create", "update": "update", "action": "update", "delete": "delete"}.get(str(forced_op), kind)
    if kind is None:
        guess.notes.append(f"'{verb}' is not a verb the importer can map — needs an action binding or a handler")
        return guess
    reading = kind in ("read", "count", "delete")
    if given.get("table"):
        if given["table"] not in schema.tables:
            guess.notes.append(f"import.json names table {given['table']!r}, which the database does not have")
            return guess
        score, name_score, coverage, table = 1.0, 1.0, 1.0, schema.tables[given["table"]]
        runner_up = None
    else:
        mapped = set(given.get("args") or {}) | set(given.get("ignore") or [])
        ranked = rank_tables(rest, [param for param in params if param not in mapped], schema, reading=reading)
        if not ranked or ranked[0][0] <= 0 or (ranked[0][1] == 0 and (ranked[0][2] < 0.75 or len(params) < 2)):
            guess.notes.append("no table matches the tool's name and parameters")
            return guess
        score, name_score, coverage, table = ranked[0]
        runner_up = ranked[1] if len(ranked) > 1 else None

    binding: dict[str, Any] = {"table": table.name}
    required_columns = [match_column(table, param) for param in required]
    if kind == "read":
        direct = bool(required) and all(required_columns)
        by_key = direct and len(table.pk) == 1 and table.pk[0] in required_columns
        if by_key or (direct and _unique_in_data(db, table, [column for column in required_columns if column])):
            binding["op"] = "get"
        else:
            binding["op"] = "list"
    elif kind == "count":
        groups = _group_columns(table, rest, properties)
        function = {"total": "sum", "sum": "sum", "avg": "avg", "average": "avg"}.get(verb, "count")
        binding["op"] = "aggregate" if groups or function != "count" else "count"
        if groups:
            binding["group_by"] = groups
        if function != "count":
            column = _numeric_column_in_name(table, rest)
            if column is None:
                guess.notes.append(f"cannot tell which column to {function}")
                return guess
            binding["measure"] = f"{function}:{column}"
    elif kind == "create":
        binding["op"] = "create"
        references = [column for column in required_columns if column and column in table.fks]
        others = [column for column in table.columns if column not in table.pk and column not in table.fks and table.columns[column].kind not in ("datetime", "date")]
        if len(references) >= 2 and len(others) <= 2 and _unique_in_data(db, table, references):
            binding["unique"] = [references]
    elif kind == "update":
        binding["op"] = "update"
        if not any(column in table.pk for column in required_columns if column):
            keys = [param for param in params if (match_column(table, param) in table.pk and len(table.pk) == 1)]
            keys += [param for param in params if param not in keys and snake(param) in ("number", "kb_number") and match_column(table, param)]
            if keys:
                binding["key"] = keys
    elif kind == "delete":
        binding["op"] = "delete"
        if not (len(table.pk) == 1 and table.pk[0] in required_columns):
            binding["match"] = "filters"

    if forced_op and forced_op != binding.get("op"):
        binding = {"table": table.name, "op": forced_op}
    if binding.get("op") == "list":
        # "top: default 10" in the tool definition is the page size callers get when they do not ask for one.
        for param, param_schema in properties.items():
            default = param_schema.get("default") if isinstance(param_schema, dict) else None
            if snake(param) in SIZE_NAMES and isinstance(default, int) and not isinstance(default, bool) and default > 0:
                binding["default_limit"] = default
    binding = merge_binding(binding, given)
    binding = merge_binding(
        refine_from_text(definition, binding, table, create_defaults, tables=schema.tables, table_options=table_options),
        {key: value for key, value in given.items() if key in ("args", "defaults", "unique", "reject_unchanged")},
    )
    try:
        guess.plan = build_plan(name, binding, definition, schema, table_options)
    except BindingError as exc:
        guess.binding = binding
        guess.notes.extend(problem.split(": ", 1)[-1] for problem in exc.problems)
        return guess
    guess.binding = binding
    margin = score - runner_up[0] if runner_up else 1.0
    if name_score >= 0.5 and coverage >= 0.99 and margin >= 0.05:
        guess.confidence = "high"
    elif name_score >= 0.34 and margin >= 0.03:
        guess.confidence = "medium"
    else:
        guess.confidence = "low"
        if runner_up:
            guess.notes.append(f"table is a close call: {table.name} ({score}) vs {runner_up[3].name} ({runner_up[0]})")
    return guess


def detect_numbering(db: GymDatabase, schema: DbSchema) -> dict[str, dict[str, Any]]:
    """Business numbers such as ``INC0012345``: columns whose values share one prefix and end in digits."""
    import re

    found: dict[str, dict[str, Any]] = {}
    pattern = re.compile(r"^(?P<prefix>.*?)(?P<digits>\d+)$")
    for table in schema.tables.values():
        for column in table.columns.values():
            key = snake(column.name)
            if column.name in table.pk or column.kind != "text" or not (key == "number" or key.endswith("_number")):
                continue
            if key in ("phone_number", "account_number", "serial_number", "tracking_number", "lot_number", "po_number") or key.startswith(("supplier", "payroll", "suppliers")):
                continue
            values = [row["v"] for row in db.query(f"SELECT {quote_ident(column.name)} AS v FROM {quote_ident(table.name)} WHERE {quote_ident(column.name)} IS NOT NULL LIMIT 400")]
            matches = [pattern.match(str(value)) for value in values]
            if len(values) < 3 or not all(matches) or len(set(values)) != len(values):
                continue
            prefixes = {match.group("prefix") for match in matches if match}
            widths = {len(match.group("digits")) for match in matches if match}
            if len(prefixes) == 1 and next(iter(prefixes)):
                found.setdefault(table.name, {}).setdefault("auto", {})[column.name] = {"prefix": prefixes.pop(), "width": widths.pop() if len(widths) == 1 else 0, "detect": True}
    return found


def detect_derived(db: GymDatabase, schema: DbSchema) -> dict[str, dict[str, Any]]:
    """Display copies kept next to a reference, e.g. ``service_display`` = the name of ``service``.

    A column ``<ref>_display`` / ``<ref>_name`` / ``<ref>_title`` next to a reference column ``<ref>`` /
    ``<ref>_id`` is treated as a copy when its stored values really equal one text column of the
    referenced table — the copy is then kept up to date automatically on create and update.
    """
    found: dict[str, dict[str, Any]] = {}
    for table in schema.tables.values():
        for column in table.columns.values():
            key = snake(column.name)
            base = next((key[: -len(suffix)] for suffix in ("_display", "_display_name", "_name", "_title") if key.endswith(suffix) and len(key) > len(suffix)), None)
            if base is None or column.kind != "text" or column.name in table.fks:
                continue
            via = next((name for name in (table.find(base), table.find(f"{base}_id")) if name and name in table.fks), None)
            if via is None:
                continue
            target_name, target_key = table.fks[via]
            target = schema.tables.get(target_name)
            if target is None:
                continue
            pairs = int(db.scalar(f"SELECT COUNT(*) FROM {quote_ident(table.name)} WHERE {quote_ident(via)} IS NOT NULL AND {quote_ident(column.name)} IS NOT NULL") or 0)
            if pairs < 1:
                continue
            for candidate in target.columns.values():
                if candidate.kind != "text" or candidate.name == target_key:
                    continue
                same = int(
                    db.scalar(
                        f"SELECT COUNT(*) FROM {quote_ident(table.name)} s JOIN {quote_ident(target_name)} t ON t.{quote_ident(target_key)} = s.{quote_ident(via)} "
                        f"WHERE s.{quote_ident(column.name)} = t.{quote_ident(candidate.name)}"
                    )
                    or 0
                )
                if same == pairs:
                    found.setdefault(table.name, {}).setdefault("derive", {})[column.name] = {"via": via, "column": candidate.name}
                    break
    return found
