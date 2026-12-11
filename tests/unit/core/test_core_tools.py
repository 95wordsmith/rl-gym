"""Tool definitions (``tools.json``) and the tool result contract."""

from __future__ import annotations

from typing import Any

import pytest
from core_samples import REAL_GYM_DIRS, read_json
from pydantic import ValidationError
from rlgym_core import (
    STANDARD_ERROR_CODES,
    SUBMIT_FINAL_ANSWER_TOOL,
    ErrorCode,
    ToolDefinition,
    ToolErrorPayload,
    ToolMeta,
    ToolResult,
    ToolsFile,
    ToolSpec,
)

OBJECT_SCHEMA: dict[str, Any] = {"type": "object", "properties": {}, "additionalProperties": False}


def _tool(**overrides: Any) -> dict[str, Any]:
    return {"name": "do_thing", "description": "Does the thing.", "input_schema": OBJECT_SCHEMA, **overrides}


# --------------------------------------------------------------------------- definitions
@pytest.mark.parametrize("gym", sorted(REAL_GYM_DIRS))
def test_real_tool_files_are_valid(gym: str) -> None:
    data = read_json(REAL_GYM_DIRS[gym] / "tools" / "tools.json")
    tools_file = ToolsFile.model_validate(data)
    assert [tool.name for tool in tools_file.tools] == [tool["name"] for tool in data["tools"]]
    assert all(tool.input_schema["type"] == "object" for tool in tools_file.tools)
    assert tools_file.definitions.keys() == data.get("definitions", {}).keys()


def test_helpdesk_ships_twenty_tools(helpdesk_tools_data: dict[str, Any]) -> None:
    tools_file = ToolsFile.model_validate(helpdesk_tools_data)
    assert len(tools_file.tools) == 20
    by_name = {tool.name: tool for tool in tools_file.tools}
    assert by_name["list_tickets"].read_only and by_name["list_tickets"].paginated
    assert not by_name["create_ticket"].read_only


def test_tool_definition_defaults() -> None:
    tool = ToolDefinition.model_validate(_tool())
    assert tool.output_schema is None
    assert (tool.read_only, tool.idempotent, tool.paginated) == (False, False, False)
    assert tool.permissions == [] and tool.examples == []


@pytest.mark.parametrize("name", ["a", "get_note", "x1", "a_b_c", "a" * 64])
def test_valid_tool_names(name: str) -> None:
    assert ToolDefinition.model_validate(_tool(name=name)).name == name


@pytest.mark.parametrize("name", ["", "Get", "getNote", "1tool", "_tool", "get-note", "get note", "get.note", "a" * 65, "tool\n", "töol"])
def test_invalid_tool_names(name: str) -> None:
    with pytest.raises(ValidationError) as caught:
        ToolDefinition.model_validate(_tool(name=name))
    assert caught.value.errors()[0]["loc"] == ("name",)


def test_submit_final_answer_is_reserved() -> None:
    assert SUBMIT_FINAL_ANSWER_TOOL == "submit_final_answer"
    with pytest.raises(ValidationError, match="reserved for the platform"):
        ToolDefinition.model_validate(_tool(name=SUBMIT_FINAL_ANSWER_TOOL))


@pytest.mark.parametrize(
    "input_schema",
    [{}, {"type": "array"}, {"type": "string"}, {"properties": {}}, {"type": ["object", "null"]}, {"type": "Object"}],
)
def test_input_schema_must_describe_an_object(input_schema: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="input_schema.type must be 'object'"):
        ToolDefinition.model_validate(_tool(input_schema=input_schema))


@pytest.mark.parametrize("missing", ["name", "description", "input_schema"])
def test_tool_definition_required_fields(missing: str) -> None:
    payload = _tool()
    del payload[missing]
    with pytest.raises(ValidationError):
        ToolDefinition.model_validate(payload)


def test_description_may_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        ToolDefinition.model_validate(_tool(description=""))


def test_tool_definition_rejects_misspelt_flags() -> None:
    with pytest.raises(ValidationError) as caught:
        ToolDefinition.model_validate(_tool(readonly=True))
    assert caught.value.errors()[0]["type"] == "extra_forbidden"


def test_tools_file_accepts_a_bare_list() -> None:
    tools_file = ToolsFile.model_validate([_tool(name="one"), _tool(name="two")])
    assert [tool.name for tool in tools_file.tools] == ["one", "two"]
    assert tools_file.definitions == {}
    assert tools_file.schema_version == "1.0"


def test_tools_file_rejects_duplicate_names() -> None:
    with pytest.raises(ValidationError, match="duplicate tool name 'one'"):
        ToolsFile.model_validate({"tools": [_tool(name="one"), _tool(name="two"), _tool(name="one")]})


def test_tools_file_requires_a_tool_list() -> None:
    with pytest.raises(ValidationError):
        ToolsFile.model_validate({"definitions": {}})
    assert ToolsFile.model_validate({"tools": []}).tools == []


def test_tools_file_reports_the_position_of_a_broken_tool() -> None:
    with pytest.raises(ValidationError) as caught:
        ToolsFile.model_validate({"tools": [_tool(name="fine"), _tool(name="Not Fine")]})
    assert caught.value.errors()[0]["loc"] == ("tools", 1, "name")


# --------------------------------------------------------------------------- error codes
def test_standard_error_codes() -> None:
    assert STANDARD_ERROR_CODES == {
        "VALIDATION_ERROR",
        "NOT_FOUND",
        "PERMISSION_DENIED",
        "INVALID_TRANSITION",
        "CONFLICT",
        "LIMIT_EXCEEDED",
        "WRITE_DISABLED",
        "INTERNAL_ERROR",
    }
    assert {code.value for code in ErrorCode} == STANDARD_ERROR_CODES
    assert all(code.name == code.value for code in ErrorCode)
    assert ErrorCode.NOT_FOUND == "NOT_FOUND"  # str enum: usable wherever a plain code string is expected


# --------------------------------------------------------------------------- results
def test_success_result_wire_form_has_no_null_noise() -> None:
    assert ToolResult(ok=True, data={"x": 1}).to_wire() == {"ok": True, "data": {"x": 1}}


def test_success_result_wire_form_with_meta_drops_unset_keys() -> None:
    result = ToolResult(ok=True, data={"items": []}, meta=ToolMeta(page=1, page_size=5, total=0, has_more=False))
    assert result.to_wire() == {
        "ok": True,
        "data": {"items": []},
        "meta": {"page": 1, "page_size": 5, "total": 0, "has_more": False, "truncated": False},
    }


def test_meta_keeps_additional_keys() -> None:
    meta = ToolMeta.model_validate({"total": 3, "cursor": "abc"})
    assert ToolResult(ok=True, data={}, meta=meta).to_wire()["meta"] == {"total": 3, "truncated": False, "cursor": "abc"}


@pytest.mark.parametrize("meta", [{"page": "one"}, {"total": "many"}, {"has_more": "perhaps"}, {"truncated": "yes?"}, {"page_size": 1.5}])
def test_meta_fields_are_typed(meta: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ToolMeta.model_validate(meta)


@pytest.mark.parametrize(("code", "expected"), [(ErrorCode.NOT_FOUND, "NOT_FOUND"), ("CONFLICT", "CONFLICT"), ("TEAPOT", "TEAPOT")])
def test_failure_result(code: Any, expected: str) -> None:
    result = ToolResult.failure(code, "It failed.", {"id": 1})
    assert result.ok is False and result.data is None and result.meta is None
    assert result.to_wire() == {"ok": False, "error": {"code": expected, "message": "It failed.", "details": {"id": 1}}}


def test_failure_result_details_default_to_an_empty_object() -> None:
    assert ToolResult.failure(ErrorCode.CONFLICT, "nope").to_wire()["error"]["details"] == {}
    assert ToolResult.failure(ErrorCode.CONFLICT, "nope", None).error == ToolErrorPayload(code="CONFLICT", message="nope")


def test_result_models_reject_unknown_keys() -> None:
    with pytest.raises(ValidationError):
        ToolResult.model_validate({"ok": True, "data": {}, "extra": 1})
    with pytest.raises(ValidationError):
        ToolErrorPayload.model_validate({"code": "X", "message": "m", "stack": "Traceback…"})
    with pytest.raises(ValidationError):
        ToolSpec.model_validate({"name": "a", "description": "d", "input_schema": {}, "output_schema": {}})


@pytest.mark.parametrize("data", [None, [], [1, 2], "text", 3, {"nested": {"deep": [1]}}])
def test_result_data_may_be_any_json_value(data: Any) -> None:
    assert ToolResult(ok=True, data=data).to_wire() == {"ok": True, "data": data}
