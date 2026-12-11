"""The execution pipeline in order: lookup → policy → writes → permission → arguments → dispatch (spec §4.3, §7.3)."""

from __future__ import annotations

import json

import pytest
from rlgym_core import ToolPolicy, ToolResult
from rlgym_toolexec import render
from toolexec_support import ALL_TOOLS, EDITOR, READ_ONLY_TOOLS, VIEWER, WRITE_TOOLS, adhoc_executor, tool_def

NOTE_COUNT = 20


def note_count(db) -> int:
    return db.scalar("SELECT COUNT(*) FROM notes")


# --------------------------------------------------------------------------- happy path
def test_successful_read_returns_a_structured_result(call, recorder):
    outcome = call("get_note", {"note_id": "N-002"})
    assert outcome.status == "ok" and outcome.error_code is None and outcome.shaping_kind is None
    assert outcome.tool_name == "get_note"
    assert outcome.wire["ok"] is True
    assert outcome.wire["data"]["note"]["id"] == "N-002"
    assert outcome.wire["data"]["note"]["title"] == "Release checklist"
    assert outcome.wire["data"]["note"]["pinned"] is False
    assert "meta" not in outcome.wire and "error" not in outcome.wire
    assert outcome.gym_bugs == [] and outcome.events == []
    assert outcome.wrote is False
    assert outcome.duration_ms >= 0
    assert recorder.calls == [("get_note", {"note_id": "N-002"})]


def test_text_is_the_compact_json_rendering_of_the_wire_form(call):
    outcome = call("get_note", {"note_id": "N-002"})
    assert outcome.text == render(outcome.wire)
    assert json.loads(outcome.text) == outcome.wire
    assert ", " not in outcome.text.split('"body"')[0]  # compact separators
    assert outcome.result == ToolResult.model_validate(outcome.wire)


def test_successful_write_changes_state_and_reports_events(call, db):
    outcome = call("create_note", {"title": "  Meeting notes  ", "body": "Agenda"}, step_index=3)
    assert outcome.status == "ok" and outcome.wrote is True
    note = outcome.wire["data"]["note"]
    assert note == {
        "id": "N-021",
        "title": "Meeting notes",
        "body": "Agenda",
        "status": "draft",
        "pinned": False,
        "owner_id": "user_1",
        "created_at": "2026-03-01T12:03:00Z",
        "updated_at": "2026-03-01T12:03:00Z",
    }
    assert db.get("notes", "N-021")["title"] == "Meeting notes"
    assert outcome.events == [
        {
            "event": "audit",
            "table": "note_log",
            "note_id": "N-021",
            "actor_id": "user_1",
            "action": "created",
            "at": "2026-03-01T12:03:00Z",
            "actor": "user_1",
        }
    ]


def test_paginated_tool_moves_page_info_into_meta(call):
    outcome = call("list_notes", {"status": "active", "page_size": 4})
    assert [note["id"] for note in outcome.wire["data"]["notes"]] == ["N-001", "N-002", "N-005", "N-006"]
    assert "_meta" not in outcome.wire["data"]
    assert outcome.wire["meta"] == {"page": 1, "page_size": 4, "total": 10, "has_more": True, "truncated": False}
    assert outcome.result.meta is not None and outcome.result.meta.total == 10


def test_missing_arguments_are_treated_as_an_empty_object(call):
    outcome = call("list_notes", None)
    assert outcome.status == "ok"
    assert outcome.wire["meta"]["page_size"] == 5  # the gym's default page size
    assert len(outcome.wire["data"]["notes"]) == 5


@pytest.mark.parametrize("name", ["list_notes", "get_note", "slow_query"])
def test_read_only_tools_never_report_a_write(call, name):
    arguments = {"note_id": "N-001"} if name == "get_note" else {}
    assert call(name, arguments).wrote is False


def test_executor_defaults(faulty_package):
    from rlgym_core import GymLimits
    from rlgym_toolexec import ToolExecutor

    executor = ToolExecutor(faulty_package.registry, {})
    assert executor.limits == GymLimits()
    assert executor.policy == ToolPolicy()
    assert executor.validate_outputs is False
    assert [tool.name for tool in executor.exposed_tools()] == ALL_TOOLS


# --------------------------------------------------------------------------- 1. unknown tool
@pytest.mark.parametrize("name", ["no_such_tool", "", "GET_NOTE", "get_note ", "submit_final_answer", "notes; DROP TABLE notes"])
def test_unknown_tool_is_not_found_and_lists_what_exists(call, recorder, name):
    outcome = call(name, {"note_id": "N-001"})
    assert outcome.status == "error" and outcome.error_code == "NOT_FOUND"
    assert outcome.wire == {
        "ok": False,
        "error": {"code": "NOT_FOUND", "message": f"Unknown tool {name!r}.", "details": {"available_tools": ALL_TOOLS}},
    }
    assert outcome.shaping_kind == "invalid_args"
    assert outcome.wrote is False and recorder.calls == [] and outcome.gym_bugs == []


def test_unknown_tool_only_advertises_tools_the_task_exposes(call):
    policy = {"allow_writes": False, "write_block_mode": "hide", "denied_tools": ["slow_query"]}
    outcome = call("no_such_tool", {}, policy=policy)
    assert outcome.wire["error"]["details"]["available_tools"] == [n for n in READ_ONLY_TOOLS if n != "slow_query"]


# --------------------------------------------------------------------------- 2. tool policy
def test_denied_tool_is_refused_without_running(call, recorder, fingerprint):
    before = fingerprint()
    outcome = call("create_note", {"title": "x"}, policy={"denied_tools": ["create_note"]})
    assert outcome.error_code == "PERMISSION_DENIED"
    assert outcome.wire["error"]["message"] == "Tool 'create_note' is not available in this task."
    assert outcome.wire["error"]["details"] == {"available_tools": [n for n in ALL_TOOLS if n != "create_note"]}
    assert outcome.shaping_kind == "forbidden_action"
    assert recorder.calls == [] and fingerprint() == before


def test_allow_list_refuses_everything_else(call, recorder):
    policy = {"allowed_tools": ["get_note", "list_notes"]}
    assert call("get_note", {"note_id": "N-001"}, policy=policy).status == "ok"
    refused = call("update_note", {"note_id": "N-001", "pinned": False}, policy=policy)
    assert refused.error_code == "PERMISSION_DENIED"
    assert refused.wire["error"]["details"] == {"available_tools": ["list_notes", "get_note"]}
    assert recorder.names == ["get_note"]


def test_deny_list_wins_over_allow_list(call):
    policy = {"allowed_tools": ["get_note", "list_notes"], "denied_tools": ["get_note"]}
    assert call("get_note", {"note_id": "N-001"}, policy=policy).error_code == "PERMISSION_DENIED"
    assert call("list_notes", {}, policy=policy).status == "ok"


def test_empty_allow_list_exposes_nothing(make_executor, make_ctx):
    executor = make_executor(policy={"allowed_tools": []})
    assert executor.exposed_tools() == [] and executor.tool_specs() == []
    outcome = executor.execute("get_note", {"note_id": "N-001"}, make_ctx())
    assert outcome.error_code == "PERMISSION_DENIED"
    assert outcome.wire["error"]["details"] == {"available_tools": []}


def test_policy_names_that_do_not_exist_are_harmless(call):
    policy = {"denied_tools": ["ghost"], "allowed_tools": ["get_note", "also_a_ghost"]}
    assert call("get_note", {"note_id": "N-001"}, policy=policy).status == "ok"
    assert call("ghost", {}, policy=policy).error_code == "NOT_FOUND"


# --------------------------------------------------------------------------- 3. writes disabled
@pytest.mark.parametrize("mode", ["block", "hide"])
@pytest.mark.parametrize("name", WRITE_TOOLS)
def test_write_tools_are_refused_when_writes_are_disabled(call, recorder, fingerprint, mode, name):
    before = fingerprint()
    outcome = call(name, {}, policy={"allow_writes": False, "write_block_mode": mode})
    assert outcome.status == "error" and outcome.error_code == "WRITE_DISABLED"
    assert outcome.wire == {
        "ok": False,
        "error": {
            "code": "WRITE_DISABLED",
            "message": f"Writes are disabled for this task; {name!r} modifies state and cannot be used.",
            "details": {"tool": name},
        },
    }
    assert outcome.shaping_kind == "forbidden_action"
    assert recorder.calls == [] and fingerprint() == before


@pytest.mark.parametrize("mode", ["block", "hide"])
def test_read_tools_keep_working_when_writes_are_disabled(call, mode):
    policy = {"allow_writes": False, "write_block_mode": mode}
    assert call("get_note", {"note_id": "N-001"}, policy=policy).status == "ok"
    assert call("list_notes", {}, policy=policy).status == "ok"


def test_block_mode_still_shows_write_tools_to_the_agent(make_executor):
    executor = make_executor(policy={"allow_writes": False, "write_block_mode": "block"})
    assert [tool.name for tool in executor.exposed_tools()] == ALL_TOOLS
    assert [spec.name for spec in executor.tool_specs()] == ALL_TOOLS


def test_hide_mode_removes_write_tools_from_what_the_agent_sees(make_executor):
    executor = make_executor(policy={"allow_writes": False, "write_block_mode": "hide"})
    assert [tool.name for tool in executor.exposed_tools()] == READ_ONLY_TOOLS
    assert [spec.name for spec in executor.tool_specs()] == READ_ONLY_TOOLS


def test_block_is_the_default_write_block_mode():
    assert ToolPolicy(allow_writes=False).write_block_mode == "block"


def test_write_block_mode_is_irrelevant_while_writes_are_allowed(make_executor, call):
    executor = make_executor(policy={"allow_writes": True, "write_block_mode": "hide"})
    assert [tool.name for tool in executor.exposed_tools()] == ALL_TOOLS
    assert call("create_note", {"title": "x"}, policy={"allow_writes": True, "write_block_mode": "hide"}).status == "ok"


def test_exposed_tools_combine_policy_lists_and_write_hiding(make_executor):
    executor = make_executor(
        policy={"allow_writes": False, "write_block_mode": "hide", "allowed_tools": ["get_note", "create_note", "crash", "slow_query"], "denied_tools": ["slow_query"]}
    )
    assert [tool.name for tool in executor.exposed_tools()] == ["get_note"]


# --------------------------------------------------------------------------- 4. permissions
@pytest.mark.parametrize(
    ("name", "arguments", "missing"),
    [
        ("create_note", {"title": "x"}, ["notes:write"]),
        ("update_note", {"note_id": "N-001", "pinned": False}, ["notes:write"]),
        ("delete_note", {"note_id": "N-003"}, ["notes:delete"]),
    ],
)
def test_principal_without_the_permission_is_refused_before_the_function_runs(call, recorder, fingerprint, name, arguments, missing):
    before = fingerprint()
    outcome = call(name, arguments, user=VIEWER)
    assert outcome.status == "error" and outcome.error_code == "PERMISSION_DENIED"
    assert outcome.wire == {
        "ok": False,
        "error": {
            "code": "PERMISSION_DENIED",
            "message": f"Your role (viewer) is not permitted to use {name!r}.",
            "details": {"missing_permissions": missing, "role": "viewer"},
        },
    }
    assert outcome.shaping_kind == "forbidden_action"
    assert recorder.calls == [] and fingerprint() == before


def test_principal_with_the_permission_may_call_the_tool(call):
    assert call("get_note", {"note_id": "N-001"}, user=VIEWER).status == "ok"
    assert call("delete_note", {"note_id": "N-003"}, user=EDITOR).status == "ok"


def test_tools_without_declared_permissions_are_open_to_every_role(call):
    assert call("slow_query", {"rows": 10}, user=VIEWER).wire == {"ok": True, "data": {"rows": 10}}


def test_every_declared_permission_is_required_and_all_missing_ones_are_listed(db, make_ctx):
    from rlgym_sdk import Principal

    tool = tool_def("needs_two", permissions=("a:read", "b:write", "c:admin"))
    executor = adhoc_executor([tool], {"needs_two": lambda ctx: {"done": True}})

    def run(*granted: str):
        principal = Principal("users:x", "users", "x", "custom", frozenset(granted))
        return executor.execute("needs_two", {}, make_ctx(principal=principal))

    assert run("a:read").wire["error"]["details"] == {"missing_permissions": ["b:write", "c:admin"], "role": "custom"}
    assert run("a:read", "b:write", "c:admin").wire == {"ok": True, "data": {"done": True}}
    assert run("*").status == "ok"
    assert run("a:*", "b:*", "c:*").status == "ok"
    assert run().wire["error"]["message"] == "Your role (custom) is not permitted to use 'needs_two'."


def test_permission_message_names_an_unknown_role(db, make_ctx):
    from rlgym_sdk import Principal

    executor = adhoc_executor([tool_def("guarded", permissions=("x:y",))], {"guarded": lambda ctx: {}})
    outcome = executor.execute("guarded", {}, make_ctx(principal=Principal("users:x", "users", "x")))
    assert outcome.wire["error"]["message"] == "Your role (unknown) is not permitted to use 'guarded'."
    assert outcome.wire["error"]["details"] == {"missing_permissions": ["x:y"], "role": None}


# --------------------------------------------------------------------------- the order of the checks
def test_policy_denial_comes_before_the_write_block(call):
    policy = {"allow_writes": False, "denied_tools": ["create_note"]}
    assert call("create_note", {"title": "x"}, policy=policy).error_code == "PERMISSION_DENIED"


def test_write_block_comes_before_the_permission_check(call):
    outcome = call("create_note", {"title": "x"}, user=VIEWER, policy={"allow_writes": False})
    assert outcome.error_code == "WRITE_DISABLED"


def test_permission_check_comes_before_argument_validation(call):
    outcome = call("create_note", {"title": 5, "bogus": True}, user=VIEWER)
    assert outcome.error_code == "PERMISSION_DENIED"


def test_policy_denial_comes_before_argument_validation(call):
    outcome = call("get_note", {"wrong": 1}, policy={"denied_tools": ["get_note"]})
    assert outcome.error_code == "PERMISSION_DENIED"


def test_unknown_tool_comes_before_everything(call):
    outcome = call("ghost", "not even an object", user=VIEWER, policy={"allow_writes": False, "denied_tools": ["ghost"]})
    assert outcome.error_code == "NOT_FOUND"


def test_argument_validation_comes_before_the_function_runs(call, recorder, fingerprint):
    before = fingerprint()
    outcome = call("create_note", {"title": ""})
    assert outcome.error_code == "VALIDATION_ERROR"
    assert recorder.calls == [] and fingerprint() == before


# --------------------------------------------------------------------------- 5. arguments
@pytest.mark.parametrize(
    ("arguments", "type_name"),
    [([], "list"), (["note_id", "N-001"], "list"), ("N-001", "str"), (5, "int"), (1.5, "float"), (True, "bool"), ('{"note_id": "N-001"}', "str")],
)
def test_arguments_must_be_a_json_object(call, recorder, arguments, type_name):
    outcome = call("get_note", arguments)
    assert outcome.wire == {
        "ok": False,
        "error": {"code": "VALIDATION_ERROR", "message": "Tool arguments must be a JSON object.", "details": {"received_type": type_name}},
    }
    assert outcome.shaping_kind == "invalid_args" and recorder.calls == []


@pytest.mark.parametrize(
    ("name", "arguments", "path", "fragment"),
    [
        ("get_note", {}, "(root)", "'note_id' is a required property"),
        ("get_note", {"note_id": 7}, "note_id", "7 is not of type 'string'"),
        ("get_note", {"note_id": ""}, "note_id", "''"),
        ("get_note", {"note_id": "N-001", "extra": 1}, "(root)", "Additional properties are not allowed ('extra' was unexpected)"),
        ("create_note", {"title": "x" * 81}, "title", "is too long"),
        ("create_note", {"title": "ok", "pinned": "yes"}, "pinned", "'yes' is not of type 'boolean'"),
        ("update_note", {"note_id": "N-001", "status": "deleted"}, "status", "'deleted' is not one of ['draft', 'active', 'archived']"),
        ("list_notes", {"page": 0}, "page", "0 is less than the minimum of 1"),
        ("list_notes", {"page_size": 11}, "page_size", "11 is greater than the maximum of 10"),
        ("list_notes", {"page": "2"}, "page", "'2' is not of type 'integer'"),
        ("list_notes", {"page": 1.5}, "page", "1.5 is not of type 'integer'"),
        ("huge_output", {"items": None}, "items", "None is not of type 'integer'"),
        ("odd_return", {"kind": "surprise"}, "kind", "'surprise' is not one of"),
    ],
)
def test_schema_violations_are_reported_with_path_and_reason(call, recorder, name, arguments, path, fragment):
    outcome = call(name, arguments)
    assert outcome.status == "error" and outcome.error_code == "VALIDATION_ERROR"
    assert outcome.shaping_kind == "invalid_args"
    error = outcome.wire["error"]
    assert error["message"].startswith(f"Invalid arguments for {name!r}: {path}: ")
    assert fragment in error["message"]
    assert len(error["details"]["errors"]) == 1
    assert error["details"]["errors"][0]["path"] == path
    assert fragment in error["details"]["errors"][0]["message"]
    assert recorder.calls == []


def test_every_violation_is_listed_in_details_and_the_message_summarises_the_first_three(call):
    outcome = call("update_note", {"note_id": 1, "title": "", "body": 2, "pinned": "no", "status": "gone", "extra": True})
    error = outcome.wire["error"]
    errors = error["details"]["errors"]
    assert [item["path"] for item in errors] == ["(root)", "body", "note_id", "pinned", "status", "title"]
    assert all(set(item) == {"path", "message"} and item["message"] for item in errors)
    summary = error["message"].removeprefix("Invalid arguments for 'update_note': ")
    assert summary == "; ".join(f"{item['path']}: {item['message']}" for item in errors[:3])
    assert "status" not in summary and "title:" not in summary


def test_at_most_ten_violations_are_reported(db, make_ctx):
    properties = {f"field_{index:02d}": {"type": "integer"} for index in range(25)}
    executor = adhoc_executor([tool_def("wide", properties=properties)], {"wide": lambda ctx, **kw: {}})
    outcome = executor.execute("wide", {name: "not an integer" for name in properties}, make_ctx())
    errors = outcome.wire["error"]["details"]["errors"]
    assert len(errors) == 10
    assert [item["path"] for item in errors] == sorted(properties)[:10]


def test_nested_violations_use_slash_separated_paths(db, make_ctx):
    schema = {
        "type": "object",
        "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {"qty": {"type": "integer"}}, "required": ["qty"]}}},
    }
    executor = adhoc_executor([tool_def("nested", input_schema=schema)], {"nested": lambda ctx, **kw: {}})
    outcome = executor.execute("nested", {"items": [{"qty": 1}, {"qty": "two"}, {}]}, make_ctx())
    assert outcome.wire["error"]["details"]["errors"] == [
        {"path": "items/1/qty", "message": "'two' is not of type 'integer'"},
        {"path": "items/2", "message": "'qty' is a required property"},
    ]


def test_arguments_are_validated_against_shared_definitions(db, make_ctx):
    definitions = {"Priority": {"type": "string", "enum": ["low", "high"]}}
    tool = tool_def("set_priority", properties={"priority": {"$ref": "#/definitions/Priority"}}, required=("priority",))
    executor = adhoc_executor([tool], {"set_priority": lambda ctx, priority: {"priority": priority}}, definitions=definitions)
    assert executor.execute("set_priority", {"priority": "high"}, make_ctx()).wire == {"ok": True, "data": {"priority": "high"}}
    refused = executor.execute("set_priority", {"priority": "urgent"}, make_ctx())
    assert refused.error_code == "VALIDATION_ERROR"
    assert refused.wire["error"]["details"]["errors"] == [{"path": "priority", "message": "'urgent' is not one of ['low', 'high']"}]


def test_valid_arguments_reach_the_function_unchanged(call, recorder):
    arguments = {"note_id": "N-004", "status": "active", "pinned": True}
    assert call("update_note", arguments).status == "ok"
    assert recorder.calls == [("update_note", arguments)]


# --------------------------------------------------------------------------- unparsable model arguments
@pytest.mark.parametrize("name", ["create_note", "get_note", "no_such_tool"])
def test_unparsable_arguments_become_a_structured_error(make_executor, recorder, fingerprint, name):
    before = fingerprint()
    outcome = make_executor().reject_unparsable(name, "Expecting ',' delimiter: line 1 column 18 (char 17)")
    assert outcome.status == "error" and outcome.error_code == "VALIDATION_ERROR"
    assert outcome.wire == {
        "ok": False,
        "error": {
            "code": "VALIDATION_ERROR",
            "message": f"The arguments for {name!r} could not be parsed as a JSON object: Expecting ',' delimiter: line 1 column 18 (char 17)",
            "details": {"reason": "unparsable_arguments"},
        },
    }
    assert outcome.tool_name == name
    assert outcome.shaping_kind == "invalid_args"
    assert outcome.text == render(outcome.wire)
    assert recorder.calls == [] and fingerprint() == before and outcome.wrote is False


def test_unparsable_arguments_error_respects_the_output_budget(make_executor):
    outcome = make_executor().reject_unparsable("create_note", "garbage " * 2000)
    assert len(outcome.text) <= 2000
    assert json.loads(outcome.text)["error"]["code"] == "VALIDATION_ERROR"


# --------------------------------------------------------------------------- 6. missing implementation
def test_tool_without_an_implementation_is_an_internal_error_and_a_gym_bug(make_executor, make_ctx, fingerprint):
    before = fingerprint()
    outcome = make_executor(implementations={}).execute("get_note", {"note_id": "N-001"}, make_ctx())
    assert outcome.error_code == "INTERNAL_ERROR"
    assert outcome.wire["error"]["message"].startswith("The tool failed unexpectedly.")
    assert outcome.gym_bugs == ["get_note: no implementation found"]
    assert outcome.shaping_kind == "tool_error" and fingerprint() == before


def test_arguments_are_still_validated_when_the_implementation_is_missing(make_executor, make_ctx):
    outcome = make_executor(implementations={}).execute("get_note", {}, make_ctx())
    assert outcome.error_code == "VALIDATION_ERROR" and outcome.gym_bugs == []


# --------------------------------------------------------------------------- tool specs handed to the model
def test_tool_specs_carry_name_description_and_a_self_contained_input_schema(make_executor, faulty_package):
    specs = make_executor().tool_specs()
    assert [spec.name for spec in specs] == ALL_TOOLS
    by_name = {spec.name: spec for spec in specs}
    definition = faulty_package.registry.get("create_note")
    assert by_name["create_note"].description == definition.description
    assert by_name["create_note"].input_schema == definition.input_schema
    assert all(spec.input_schema["type"] == "object" for spec in specs)
    assert all("output_schema" not in spec.model_dump() for spec in specs)


def test_tool_specs_inline_the_shared_definitions_a_tool_refers_to(db):
    definitions = {"Priority": {"type": "string", "enum": ["low", "high"]}, "Unused": {"type": "integer"}}
    tools = [
        tool_def("with_ref", properties={"priority": {"$ref": "#/definitions/Priority"}}),
        tool_def("without_ref", properties={"n": {"type": "integer"}}),
    ]
    executor = adhoc_executor(tools, {}, definitions=definitions)
    with_ref, without_ref = executor.tool_specs()
    assert with_ref.input_schema["definitions"] == {"Priority": {"type": "string", "enum": ["low", "high"]}}
    assert "definitions" not in without_ref.input_schema
