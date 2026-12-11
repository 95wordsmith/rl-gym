"""JSON Schema -> Gemini ``Schema`` conversion."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from rlgym_providers import to_gemini_schema
from rlgym_providers.gemini_schema import _COPIED

ALLOWED_KEYWORDS = {*_COPIED, "type", "format", "nullable", "enum", "items", "properties", "required", "anyOf"}
GEMINI_TYPES = {"STRING", "NUMBER", "INTEGER", "BOOLEAN", "ARRAY", "OBJECT", "NULL"}
HELPDESK_TOOLS = Path(__file__).resolve().parents[3] / "packages" / "gyms" / "helpdesk" / "tools" / "tools.json"


def assert_gemini_compatible(schema: dict, path: str = "$") -> None:
    assert set(schema) <= ALLOWED_KEYWORDS, f"{path}: unsupported keywords {set(schema) - ALLOWED_KEYWORDS}"
    if "type" in schema:
        assert schema["type"] in GEMINI_TYPES, f"{path}: bad type {schema['type']!r}"
    if "enum" in schema:
        assert all(isinstance(value, str) for value in schema["enum"]), f"{path}: non-string enum"
    if "required" in schema:
        assert set(schema["required"]) <= set(schema.get("properties", {})), f"{path}: required names a missing property"
    for name, sub in schema.get("properties", {}).items():
        assert_gemini_compatible(sub, f"{path}.{name}")
    if "items" in schema:
        assert_gemini_compatible(schema["items"], f"{path}[]")
    for index, sub in enumerate(schema.get("anyOf", [])):
        assert_gemini_compatible(sub, f"{path}|{index}")


def test_types_are_upper_cased_and_unsupported_keywords_dropped() -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:example",
        "type": "object",
        "title": "Search",
        "description": "Search tickets.",
        "properties": {
            "query": {"type": "string", "minLength": 1, "maxLength": 80, "pattern": "^\\S"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10, "exclusiveMinimum": 0, "multipleOf": 1},
            "score": {"type": "number", "format": "float"},
            "since": {"type": "string", "format": "date-time"},
            "email": {"type": "string", "format": "email"},
            "tags": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 5, "uniqueItems": True},
            "open": {"type": "boolean", "examples": [True]},
        },
        "required": ["query", "ghost"],
        "additionalProperties": False,
        "patternProperties": {"^x-": {}},
    }
    assert to_gemini_schema(schema) == {
        "type": "OBJECT",
        "title": "Search",
        "description": "Search tickets.",
        "properties": {
            "query": {"type": "STRING", "minLength": 1, "maxLength": 80, "pattern": "^\\S"},
            "limit": {"type": "INTEGER", "minimum": 1, "maximum": 50, "default": 10},
            "score": {"type": "NUMBER", "format": "float"},
            "since": {"type": "STRING", "format": "date-time"},
            "email": {"type": "STRING"},
            "tags": {"type": "ARRAY", "items": {"type": "STRING"}, "minItems": 1, "maxItems": 5},
            "open": {"type": "BOOLEAN"},
        },
        "required": ["query"],
    }


@pytest.mark.parametrize("keyword", ["$defs", "definitions"])
def test_references_are_inlined(keyword: str) -> None:
    schema = {
        "type": "object",
        "properties": {
            "customer": {"$ref": f"#/{keyword}/Customer", "description": "Who is asking"},
            "watchers": {"type": "array", "items": {"$ref": f"#/{keyword}/Customer"}},
        },
        keyword: {
            "Customer": {
                "type": "object",
                "description": "A customer",
                "properties": {"id": {"type": "string"}, "address": {"$ref": f"#/{keyword}/Address"}},
                "required": ["id"],
                "additionalProperties": False,
            },
            "Address": {"type": "object", "properties": {"city": {"type": "string"}}},
        },
    }
    customer = {
        "type": "OBJECT",
        "description": "A customer",
        "properties": {"id": {"type": "STRING"}, "address": {"type": "OBJECT", "properties": {"city": {"type": "STRING"}}}},
        "required": ["id"],
    }
    assert to_gemini_schema(schema) == {
        "type": "OBJECT",
        "properties": {
            # Keywords next to the $ref win over the referenced definition.
            "customer": {**customer, "description": "Who is asking"},
            "watchers": {"type": "ARRAY", "items": customer},
        },
    }


def test_recursive_and_unknown_references_do_not_loop() -> None:
    schema = {
        "type": "object",
        "properties": {"root": {"$ref": "#/$defs/Node"}, "other": {"$ref": "#/$defs/Missing"}, "remote": {"$ref": "https://example.test/x.json"}},
        "$defs": {"Node": {"type": "object", "properties": {"name": {"type": "string"}, "child": {"$ref": "#/$defs/Node"}}}},
    }
    assert to_gemini_schema(schema) == {
        "type": "OBJECT",
        "properties": {
            "root": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}, "child": {"type": "OBJECT"}}},
            "other": {"type": "OBJECT"},
            "remote": {"type": "OBJECT"},
        },
    }


def test_nullability_is_expressed_with_nullable() -> None:
    schema = {
        "type": "object",
        "properties": {
            "type_array": {"type": ["string", "null"]},
            "pydantic_optional": {"anyOf": [{"type": "integer", "minimum": 0}, {"type": "null"}], "description": "Count", "default": None},
            "nullable_enum": {"type": ["string", "null"], "enum": ["a", "b", None]},
            "several_types": {"type": ["string", "integer", "null"]},
            "one_of": {"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
        },
    }
    assert to_gemini_schema(schema)["properties"] == {
        "type_array": {"type": "STRING", "nullable": True},
        "pydantic_optional": {"type": "INTEGER", "minimum": 0, "description": "Count", "default": None, "nullable": True},
        "nullable_enum": {"type": "STRING", "enum": ["a", "b"], "nullable": True},
        "several_types": {"anyOf": [{"type": "STRING"}, {"type": "INTEGER"}], "nullable": True},
        "one_of": {"anyOf": [{"type": "STRING"}, {"type": "ARRAY", "items": {"type": "STRING"}}]},
    }


def test_const_all_of_and_non_string_enums() -> None:
    schema = {
        "type": "object",
        "properties": {
            "kind": {"const": "refund"},
            "level": {"type": "integer", "enum": [1, 2, 3], "description": "Severity."},
            "flag": {"enum": [True, False]},
            "merged": {
                "allOf": [
                    {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]},
                    {"properties": {"b": {"type": "integer"}}, "required": ["b"]},
                ],
                "description": "Both parts",
            },
            "pair": {"type": "array", "prefixItems": [{"type": "string"}, {"type": "number"}]},
        },
    }
    assert to_gemini_schema(schema)["properties"] == {
        "kind": {"type": "STRING", "enum": ["refund"]},
        # Gemini enums are string-only: the allowed values move into the description.
        "level": {"type": "INTEGER", "description": "Severity. Allowed values: 1, 2, 3."},
        "flag": {"description": "Allowed values: true, false."},
        "merged": {
            "type": "OBJECT",
            "properties": {"a": {"type": "STRING"}, "b": {"type": "INTEGER"}},
            "required": ["a", "b"],
            "description": "Both parts",
        },
        "pair": {"type": "ARRAY", "items": {"anyOf": [{"type": "STRING"}, {"type": "NUMBER"}]}},
    }


def test_missing_types_are_inferred_only_from_explicit_keywords() -> None:
    schema = {"properties": {"name": {"maxLength": 10}, "count": {"minimum": 0}, "list": {"items": {"type": "string"}}, "anything": {"description": "free"}}}
    assert to_gemini_schema(schema) == {
        "type": "OBJECT",
        "properties": {
            "name": {"type": "STRING", "maxLength": 10},
            "count": {"type": "NUMBER", "minimum": 0},
            "list": {"type": "ARRAY", "items": {"type": "STRING"}},
            "anything": {"description": "free"},
        },
    }


def test_input_is_never_mutated_and_output_shares_no_structure() -> None:
    schema = {
        "type": "object",
        "properties": {"mode": {"type": "string", "enum": ["a", "b"], "default": "a"}, "ref": {"$ref": "#/$defs/Thing"}},
        "$defs": {"Thing": {"type": "object", "properties": {"tags": {"type": "array", "items": {"type": "string"}, "default": ["x"]}}}},
    }
    original = copy.deepcopy(schema)
    converted = to_gemini_schema(schema)
    converted["properties"]["mode"]["enum"].append("c")
    converted["properties"]["ref"]["properties"]["tags"]["default"].append("y")
    assert schema == original


def test_non_schema_input_yields_an_empty_schema() -> None:
    assert to_gemini_schema({"properties": {"x": True}}) == {"type": "OBJECT", "properties": {"x": {}}}


def test_every_helpdesk_tool_schema_converts_to_the_supported_subset() -> None:
    tools_file = json.loads(HELPDESK_TOOLS.read_text(encoding="utf-8"))
    definitions = tools_file.get("definitions", {})
    assert tools_file["tools"], "the helpdesk gym should define tools"
    for tool in tools_file["tools"]:
        # The registry hands adapters schemas with the shared definitions inlined under "definitions".
        schema = {**tool["input_schema"], "definitions": definitions}
        before = copy.deepcopy(schema)
        converted = to_gemini_schema(schema)
        assert schema == before
        assert converted.get("type") == "OBJECT", tool["name"]
        assert_gemini_compatible(converted, tool["name"])
        assert set(converted.get("properties", {})) == set(tool["input_schema"].get("properties", {})), tool["name"]
