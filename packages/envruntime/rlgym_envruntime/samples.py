"""Ready-made arguments for every tool (D-66).

Before someone calls a tool by hand they need two answers: *what does a correct call look like on this
database*, and *what can go wrong*. Both already exist in every gym: its tool test cases (and the author's
examples) are calls that are known to work, with values looked up in whatever database is at hand.

:func:`tool_samples` turns them into a short list of argument objects. The first one is what an editor is
filled with. When the gym's code may run in this process, each sample is *rehearsed* — run for real and
undone (``Environment.rehearse``) — so a sample marked ``works`` succeeds as it stands.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

from rlgym_sdk import GymDatabase, Principal

from .environment import Environment
from .package import GymPackage
from .testing import LookupUnresolved, resolve_lookups

MAX_SAMPLES = 8
#: Upper bound on trial calls per request (each one is a normal tool call that is rolled back).
MAX_REHEARSALS = 24
#: Optional parameters tried one by one when they do not work all together.
_MAX_OPTIONAL = 14
_MAX_DEPTH = 6


class LookupSource(Protocol):
    """Where look-ups read from: an :class:`Environment`, or a seed database plus its acting user."""

    @property
    def db(self) -> GymDatabase: ...

    @property
    def principal(self) -> Principal: ...


@dataclass
class DatabaseSource:
    """A database without an episode (the tool catalogue shows samples for a gym's seed database)."""

    db: GymDatabase
    principal: Principal


@dataclass
class ToolSample:
    label: str
    #: ``author`` (written by the gym's author), ``test_case`` or ``generated`` (derived from the schema).
    origin: str
    arguments: dict[str, Any]
    #: True: tried on this database and it succeeded. False: tried and refused. None: not tried.
    works: bool | None = None
    note: str = ""
    #: Calls that have to succeed first (the database does not contain what this call needs yet).
    before: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class Trial:
    """What happened when a call was tried (and undone)."""

    works: bool
    #: Why it was refused, in the tool's own words.
    reason: str = ""


# ------------------------------------------------------------------------------- values from a JSON Schema
_FORMATS = {
    "email": "person@example.com",
    "uri": "https://example.com/page",
    "url": "https://example.com/page",
    "date": "2026-01-15",
    "date-time": "2026-01-15T09:00:00Z",
    "time": "09:00:00",
    "uuid": "00000000-0000-4000-8000-000000000001",
}


#: Query options of OData-style list tools: expressions that hold for every record.
_ODATA = {"filter": "id ne null", "filter_param": "id ne null", "select": "id", "orderby": "id"}


def _resolve(schema: Any, root: dict[str, Any]) -> dict[str, Any]:
    """Follow ``$ref`` and merge ``allOf``; pick the first non-null branch of ``anyOf`` / ``oneOf``."""
    seen = 0
    while isinstance(schema, dict) and seen < 10:
        seen += 1
        if "$ref" in schema:
            target: Any = root
            for part in str(schema["$ref"]).lstrip("#/").split("/"):
                target = target.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(target, dict) else {}
            schema = {**(target if isinstance(target, dict) else {}), **{k: v for k, v in schema.items() if k != "$ref"}}
            continue
        if "allOf" in schema:
            merged = {key: value for key, value in schema.items() if key != "allOf"}
            for part in schema["allOf"]:
                part = _resolve(part, root)
                merged = {**part, **merged, "properties": {**part.get("properties", {}), **merged.get("properties", {})}}
                merged["required"] = [*merged.get("required", []), *[n for n in part.get("required", []) if n not in merged.get("required", [])]]
            schema = merged
            continue
        branches = schema.get("anyOf") or schema.get("oneOf")
        if branches and "type" not in schema and "properties" not in schema and "enum" not in schema:
            chosen = next((branch for branch in branches if isinstance(branch, dict) and branch.get("type") != "null"), None)
            if chosen is None:
                return schema
            schema = {**{k: v for k, v in schema.items() if k not in ("anyOf", "oneOf", "default") or (k == "default" and v is not None)}, **chosen}
            continue
        break
    return schema if isinstance(schema, dict) else {}


def _quoted_example(schema: dict[str, Any]) -> str | None:
    """The example a parameter's own description gives: "Filter expression (e.g., 'isActive eq true')"."""
    found = re.search(r"e\.g\.?,?:?\s*['\"`“]([^'\"`”]{1,120})['\"`”]", str(schema.get("description") or ""), flags=re.IGNORECASE)
    return found.group(1) if found else None


def _text(name: str, schema: dict[str, Any]) -> str:
    fmt = str(schema.get("format") or "").lower()
    quoted = _quoted_example(schema)
    if quoted and not schema.get("pattern"):
        value = quoted
    elif name.lstrip("$").lower() in _ODATA and not schema.get("pattern"):
        value = _ODATA[name.lstrip("$").lower()]
    elif fmt in _FORMATS:
        value = _FORMATS[fmt]
    elif "email" in fmt:
        value = _FORMATS["email"]
    elif "country" in fmt:
        value = "US"
    elif "language" in fmt:
        value = "en-US"
    elif "date" in fmt:
        value = _FORMATS["date"]
    else:
        value = f"Example {name.replace('_', ' ').strip()}".strip() if name else "Example"
    pattern = schema.get("pattern")
    if pattern:
        for candidate in (value, "Example", "example", "EXAMPLE1", "1", "12", "123", "1234567890", "US", "USD", "en-US", "10.00", "2026-01-15", "2026-01-15T09:00:00Z", "a1", "A1B2C3D4E5F6G7H8J"):
            try:
                if re.search(pattern, candidate) and schema.get("minLength", 0) <= len(candidate) <= schema.get("maxLength", 10**6):
                    return candidate
            except re.error:
                break
    if len(value) < schema.get("minLength", 0):
        value = value.ljust(schema["minLength"], "x")
    return value[: schema["maxLength"]] if schema.get("maxLength") else value


def sample_value(schema: Any, root: dict[str, Any], *, name: str = "", everything: bool = False, depth: int = 0) -> Any:
    """A plausible value for ``schema``: its own default or example where it has one, else built from its type."""
    schema = _resolve(schema, root)
    for key in ("const", "default", "example"):
        if schema.get(key) is not None:
            return schema[key]
    if schema.get("examples"):
        return schema["examples"][0]
    if schema.get("enum"):
        return next((option for option in schema["enum"] if option is not None), None)
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = next((item for item in kind if item != "null"), "null")
    if kind is None:
        kind = "object" if schema.get("properties") else "string"
    if kind == "boolean":
        return True
    if kind in ("integer", "number"):
        low = schema.get("minimum")
        if low is None and schema.get("exclusiveMinimum") is not None:
            low = schema["exclusiveMinimum"] + 1
        value = max(1, low) if low is not None else 1
        if schema.get("maximum") is not None:
            value = min(value, schema["maximum"])
        return int(value) if kind == "integer" else value
    if kind == "array":
        if depth >= _MAX_DEPTH:
            return []
        item = sample_value(schema.get("items") or {}, root, name=name.rstrip("s"), everything=everything, depth=depth + 1)
        return [item] * max(1, min(int(schema.get("minItems") or 1), 3))
    if kind == "object":
        return sample_object(schema, root, everything=everything, depth=depth + 1) if depth < _MAX_DEPTH else {}
    if kind == "null":
        return None
    return _text(name, schema)


def sample_object(schema: Any, root: dict[str, Any] | None = None, *, everything: bool = False, depth: int = 0) -> dict[str, Any]:
    """An object with the required properties of ``schema`` (or with every property)."""
    root = root if root is not None else (schema if isinstance(schema, dict) else {})
    schema = _resolve(schema, root)
    required = set(schema.get("required") or [])
    return {
        key: sample_value(spec, root, name=key, everything=everything, depth=depth)
        for key, spec in (schema.get("properties") or {}).items()
        if everything or key in required
    }


# ---------------------------------------------------------------------------------- samples from test cases
def _clean(text: str) -> str:
    text = re.sub(r"^generated:\s*", "", text.strip(), flags=re.IGNORECASE).rstrip(".")
    return text[:1].upper() + text[1:]


def _case_label(case: dict[str, Any], tool_name: str) -> str:
    if case.get("description"):
        label = _clean(str(case["description"]))
        return "Typical call" if label.lower() == "a valid call succeeds" else label
    case_id = str(case.get("id") or "")
    rest = case_id[len(tool_name):] if case_id.startswith(tool_name) else case_id
    words = rest.replace("_", " ").strip()
    return "Typical call" if words in ("", "ok") else _clean(words)


def _resolve_partly(arguments: dict[str, Any], source: LookupSource, schema: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Resolve look-ups; a value that does not exist yet becomes a placeholder and its name is reported."""
    resolved: dict[str, Any] = {}
    missing: list[str] = []
    for name, value in arguments.items():
        try:
            resolved[name] = resolve_lookups(value, source)
        except LookupUnresolved:
            resolved[name] = sample_value((schema.get("properties") or {}).get(name) or {}, schema, name=name)
            missing.append(name)
    return resolved, missing


def _candidates(package: GymPackage, tool_name: str, source: LookupSource) -> list[ToolSample]:
    tool = package.registry.get(tool_name)
    assert tool is not None
    schema = package.registry.input_schema(tool_name) or {}
    found: list[ToolSample] = [
        ToolSample(label=_clean(example.output_summary) if example.output_summary else "Typical call", origin="author", arguments=dict(example.input))
        for example in tool.examples
    ]
    later: list[ToolSample] = []
    for case in package.tool_cases():
        if case.get("tool") != tool_name or not (case.get("expect") or {}).get("ok"):
            continue
        sample = ToolSample(label=_case_label(case, tool_name), origin="test_case", arguments={})
        if case.get("principal"):
            sample.note = f"Works for another acting user: {case['principal'].get('user_ref')}."
        if not case.get("setup"):
            try:
                sample.arguments = resolve_lookups(case.get("arguments") or {}, source)
            except LookupUnresolved:
                continue  # this database has no row for it
            (later if sample.note else found).append(sample)
            continue
        sample.arguments, missing = _resolve_partly(case.get("arguments") or {}, source, schema)
        for step in case["setup"]:
            step_schema = package.registry.input_schema(step["tool"]) if package.registry.get(step["tool"]) else {}
            arguments, _ = _resolve_partly(step.get("arguments") or {}, source, step_schema or {})
            sample.before.append({"tool_name": step["tool"], "arguments": arguments})
        if missing:
            names = ", ".join(f"`{name}`" for name in missing)
            sample.note = f"{names} {'is' if len(missing) == 1 else 'are'} a placeholder: the record is created by the call(s) to run first."
        later.append(sample)
    return found + later


def tool_errors(package: GymPackage, tool_name: str) -> list[dict[str, Any]]:
    """The ways this tool is known to refuse a call, taken from its test cases: ``[{code, when: [...]}]``."""
    errors: dict[str, list[str]] = {}
    for case in package.tool_cases():
        expect = case.get("expect") or {}
        if case.get("tool") != tool_name or expect.get("ok") or not expect.get("error_code"):
            continue
        when = errors.setdefault(str(expect["error_code"]), [])
        label = _case_label(case, tool_name)
        if label not in when and len(when) < 4:
            when.append(label)
    return [{"code": code, "when": when} for code, when in errors.items()]


def tool_samples(
    package: GymPackage,
    tool_name: str,
    source: LookupSource,
    *,
    rehearse: Callable[[dict[str, Any]], Trial | None] | None = None,
) -> dict[str, Any]:
    """Argument objects for ``tool_name`` that fit its schema and, where possible, this very database.

    ``rehearse(arguments)`` tries a call and undoes it (``None`` = it cannot be tried). The first sample is
    the one to show: it works, and it is not empty when the tool has parameters.
    """
    registry = package.registry
    if registry.get(tool_name) is None:
        raise KeyError(tool_name)
    schema = registry.input_schema(tool_name) or {}
    properties: dict[str, Any] = _resolve(schema, schema).get("properties") or {}
    budget = MAX_REHEARSALS

    def check(arguments: dict[str, Any]) -> Trial | None:
        nonlocal budget
        if rehearse is None or budget <= 0:
            return None
        budget -= 1
        return rehearse(arguments)

    def works(arguments: dict[str, Any]) -> bool | None:
        trial = check(arguments)
        return None if trial is None else trial.works

    samples: list[ToolSample] = []
    pool: dict[str, Any] = {}
    seen: set[str] = set()
    for sample in _candidates(package, tool_name, source):
        key = json.dumps(sample.arguments, sort_keys=True, default=str)
        if registry.validate_input(tool_name, sample.arguments) and not sample.before:
            continue  # e.g. a case that relies on another acting user's data
        if key in seen or len(samples) >= MAX_SAMPLES:
            continue
        seen.add(key)
        if sample.before and not sample.note and works(sample.arguments):
            sample.before, sample.works = [], True  # what it needs already exists in this database
        elif not sample.before and (trial := check(sample.arguments)) is not None:
            sample.works = trial.works
            if trial.works:
                sample.note = ""
            else:
                sample.note = f"Refused as it stands: {trial.reason}. {sample.note}".strip()
        if not sample.before:
            for name, value in sample.arguments.items():
                pool.setdefault(name, value)
        samples.append(sample)

    # Working samples first, ones that need other calls before them last.
    samples.sort(key=lambda sample: (bool(sample.before), {True: 0, None: 1, False: 2}[sample.works]))
    if not samples or samples[0].works is False or samples[0].before:
        generated = ToolSample(
            label="From the schema: required parameters", origin="generated", arguments=sample_object(schema),
            note="Built from the parameter types. Replace the example values with ones that exist in the database.",
        )
        if not registry.validate_input(tool_name, generated.arguments):
            generated.works = works(generated.arguments)
            if generated.works or not samples:
                samples.insert(0, generated)
        elif not samples:
            samples.append(generated)

    full = _with_optional(tool_name, registry, schema, properties, samples, pool, works)
    if full is not None:
        # An empty object teaches nothing: show the filled one when the typical call has no arguments.
        samples.insert(0 if not samples[0].arguments and full.works is not False else len(samples), full)
    return {"tool_name": tool_name, "samples": [asdict(sample) for sample in samples], "errors": tool_errors(package, tool_name)}


def _with_optional(
    tool_name: str,
    registry: Any,
    schema: dict[str, Any],
    properties: dict[str, Any],
    samples: list[ToolSample],
    pool: dict[str, Any],
    check: Callable[[dict[str, Any]], bool | None],
) -> ToolSample | None:
    """The first sample plus as many optional parameters as work together."""
    base = samples[0]
    missing = [name for name in properties if name not in base.arguments][:_MAX_OPTIONAL]
    if not missing or base.before:
        return None
    values = {name: pool[name] if name in pool else sample_value(properties[name], schema, name=name) for name in missing}

    def fits(arguments: dict[str, Any]) -> bool:
        return not registry.validate_input(tool_name, arguments)

    everything = {**base.arguments, **values}
    works: bool | None = None
    if fits(everything):
        works = check(everything)
    if works is not True:
        # Not all at once (parameters can exclude each other): keep the ones that do work together.
        everything, works = dict(base.arguments), base.works
        for name in missing:
            attempt = {**everything, name: values[name]}
            if not fits(attempt):
                continue
            outcome = check(attempt)
            if outcome is False:
                continue
            everything, works = attempt, outcome
    if len(everything) <= len(base.arguments):
        return None
    ordered = {name: everything[name] for name in properties if name in everything} | {k: v for k, v in everything.items() if k not in properties}
    return ToolSample(
        label="With optional parameters", origin="generated", arguments=ordered, works=works,
        note="Shows parameters you can leave out. Remove the ones you do not need.",
    )


def environment_samples(env: Environment, tool_name: str) -> dict[str, Any]:
    """:func:`tool_samples` for a live environment: every call is tried on its current state and undone."""

    def rehearse(arguments: dict[str, Any]) -> Trial | None:
        outcome = env.rehearse(tool_name, arguments)
        if outcome is None:
            return None
        if outcome.status == "ok":
            return Trial(True)
        error = outcome.wire.get("error") or {}
        return Trial(False, f"{str(error.get('message') or 'no reason given').rstrip('.')} ({outcome.error_code})")

    return tool_samples(env.package, tool_name, env, rehearse=rehearse)
