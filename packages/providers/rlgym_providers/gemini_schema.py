"""JSON Schema -> the schema subset that Gemini function declarations accept.

``FunctionDeclaration.parameters`` is an OpenAPI-3.0-style ``Schema`` object, not full JSON Schema
(reference: https://aistudio.google.com/api-reference/caching, "Schema"). :func:`to_gemini_schema`
returns a new structure and never mutates its input:

* ``$ref`` to ``#/$defs/X`` or ``#/definitions/X`` is replaced by the referenced schema (keywords next
  to the ``$ref`` win). A recursive or unresolvable reference becomes a plain ``OBJECT``.
* ``allOf`` is merged into its parent; ``oneOf`` becomes ``anyOf``.
* Type arrays and ``null`` alternatives become ``nullable: true`` (``["string", "null"]`` ->
  ``STRING`` + ``nullable``); several non-null types become ``anyOf``. Type names are emitted in
  Gemini's upper-case enum form.
* ``const`` becomes a one-value ``enum``. Gemini enums are string-only, so an enum with other value
  types is dropped and its values are listed in the description instead.
* ``format`` is kept only where Gemini defines one (``date-time`` / ``enum`` for strings, ``float`` /
  ``double`` for numbers, ``int32`` / ``int64`` for integers).
* Every keyword outside the subset is dropped: ``additionalProperties``, ``$schema``, ``$id``,
  ``exclusiveMinimum``, ``exclusiveMaximum``, ``multipleOf``, ``uniqueItems``, ``patternProperties``,
  ``examples``, ... The tool runtime still validates arguments against the original schema.
* ``required`` keeps only names that exist in ``properties``; an empty ``properties`` is omitted.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from typing import Any

_TYPES = {
    "string": "STRING",
    "number": "NUMBER",
    "integer": "INTEGER",
    "boolean": "BOOLEAN",
    "array": "ARRAY",
    "object": "OBJECT",
    "null": "NULL",
}
_FORMATS = {"STRING": {"date-time", "enum"}, "NUMBER": {"float", "double"}, "INTEGER": {"int32", "int64"}}
_COPIED = (
    "title",
    "description",
    "default",
    "example",
    "minItems",
    "maxItems",
    "minProperties",
    "maxProperties",
    "minimum",
    "maximum",
    "minLength",
    "maxLength",
    "pattern",
    "propertyOrdering",
)
_REF_PREFIXES = ("#/$defs/", "#/definitions/")


def to_gemini_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
    """Convert a tool's JSON Schema into a Gemini ``Schema`` (see the module docstring for the rules)."""
    definitions: dict[str, Any] = {}
    for key in ("definitions", "$defs"):
        if isinstance(schema.get(key), Mapping):
            definitions.update(schema[key])
    return _convert(schema, definitions, ())


def _type_name(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return _TYPES.get(value.lower())


def _merge(target: dict[str, Any], source: dict[str, Any]) -> None:
    """Fold ``source`` into ``target``: properties and required are united, other keywords are replaced."""
    for key, value in source.items():
        if key == "properties" and isinstance(target.get("properties"), dict):
            target["properties"] = {**target["properties"], **value}
        elif key == "required" and isinstance(target.get("required"), list):
            target["required"] = target["required"] + [name for name in value if name not in target["required"]]
        else:
            target[key] = value


def _resolve(reference: Any, definitions: Mapping[str, Any], stack: tuple[str, ...]) -> dict[str, Any]:
    name = next((reference[len(prefix) :] for prefix in _REF_PREFIXES if str(reference).startswith(prefix)), None)
    if name is None or name not in definitions or name in stack:
        return {"type": "OBJECT"}
    return _convert(definitions[name], definitions, (*stack, name))


def _infer_type(out: Mapping[str, Any]) -> str | None:
    if "properties" in out or "required" in out:
        return "OBJECT"
    if "items" in out or "minItems" in out or "maxItems" in out:
        return "ARRAY"
    if "enum" in out or "pattern" in out or "minLength" in out or "maxLength" in out:
        return "STRING"
    if "minimum" in out or "maximum" in out:
        return "NUMBER"
    return None


def _convert(node: Any, definitions: Mapping[str, Any], stack: tuple[str, ...]) -> dict[str, Any]:
    if not isinstance(node, Mapping):
        return {}
    out: dict[str, Any] = {}
    nullable = node.get("nullable") is True

    if "$ref" in node:
        _merge(out, _resolve(node["$ref"], definitions, stack))
    for part in node.get("allOf") or []:
        _merge(out, _convert(part, definitions, stack))

    # ---- type
    declared = node.get("type")
    names = [declared] if isinstance(declared, str) else [item for item in declared or [] if isinstance(item, str)]
    if "null" in names and len(names) > 1:
        nullable = True
        names = [name for name in names if name != "null"]
    kinds = [kind for kind in (_type_name(name) for name in names) if kind]
    if len(kinds) == 1:
        out["type"] = kinds[0]
    elif len(kinds) > 1:
        out.pop("type", None)
        out["anyOf"] = [{"type": kind} for kind in kinds]

    # ---- plain keywords
    for key in _COPIED:
        if key in node:
            out[key] = copy.deepcopy(node[key])

    # ---- enum / const
    values = node["enum"] if isinstance(node.get("enum"), list) else ([node["const"]] if "const" in node else None)
    if values is not None:
        if None in values:
            nullable = True
            values = [value for value in values if value is not None]
        if values and all(isinstance(value, str) for value in values):
            out["enum"] = list(values)
        elif values:
            allowed = "Allowed values: " + ", ".join(json.dumps(value) for value in values) + "."
            out["description"] = f"{out['description'].rstrip()} {allowed}" if out.get("description") else allowed

    # ---- structure
    if isinstance(node.get("properties"), Mapping):
        properties = {name: _convert(sub, definitions, stack) for name, sub in node["properties"].items()}
        if properties:
            _merge(out, {"properties": properties})
    if isinstance(node.get("required"), list):
        _merge(out, {"required": [name for name in node["required"] if isinstance(name, str)]})
    items = node.get("items", node.get("prefixItems"))
    if isinstance(items, Mapping):
        out["items"] = _convert(items, definitions, stack)
    elif isinstance(items, list) and items:
        out["items"] = {"anyOf": [_convert(item, definitions, stack) for item in items]}

    # ---- alternatives
    alternatives = node.get("anyOf") if isinstance(node.get("anyOf"), list) else node.get("oneOf")
    if isinstance(alternatives, list) and alternatives:
        branches = [_convert(branch, definitions, stack) for branch in alternatives]
        kept = [branch for branch in branches if branch.get("type") != "NULL"]
        nullable = nullable or len(kept) != len(branches)
        if len(kept) == 1:
            own_description = out.get("description")
            _merge(out, kept[0])
            if own_description:
                out["description"] = own_description
        elif kept:
            out.pop("type", None)
            out["anyOf"] = kept

    # ---- finishing touches
    if "type" not in out and "anyOf" not in out:
        inferred = _infer_type(out)
        if inferred:
            out["type"] = inferred
    if isinstance(out.get("required"), list):
        known = out.get("properties", {})
        out["required"] = [name for name in out["required"] if name in known]
        if not out["required"]:
            del out["required"]
    declared_format = node.get("format")
    if isinstance(declared_format, str) and declared_format in _FORMATS.get(out.get("type", ""), ()):
        out["format"] = declared_format
    if nullable or out.get("nullable") is True:
        out["nullable"] = True
    return out
