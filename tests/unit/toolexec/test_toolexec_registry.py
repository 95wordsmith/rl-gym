"""``ToolRegistry``: lookup, self-contained schemas, validation and schema self-checks."""

from __future__ import annotations

import copy
import json

import pytest
from rlgym_core import ToolsFile
from rlgym_envruntime import GymPackage
from rlgym_toolexec import ToolRegistry
from toolexec_support import ALL_TOOLS, FAULTY_DIR, REPO_ROOT, tool_def

DEFINITIONS = {
    "Priority": {"type": "string", "enum": ["low", "normal", "high"]},
    "Ticket": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "priority": {"$ref": "#/definitions/Priority"}, "owner": {"$ref": "#/definitions/User"}},
        "required": ["id"],
    },
    "User": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    "Unused": {"type": "integer"},
}


def registry(*tools, definitions=None) -> ToolRegistry:
    return ToolRegistry(list(tools), DEFINITIONS if definitions is None else definitions)


# --------------------------------------------------------------------------- lookup
def test_registry_of_a_real_gym(faulty_package):
    tools = faulty_package.registry
    assert tools.names() == ALL_TOOLS
    assert len(tools) == 15
    assert [tool.name for tool in tools] == ALL_TOOLS
    assert "get_note" in tools and "ghost" not in tools
    assert tools.get("get_note").read_only is True
    assert tools.get("ghost") is None
    assert set(tools.definitions) == {"NoteSummary", "Note"}


def test_from_tools_file_keeps_file_order_and_definitions():
    data = json.loads((FAULTY_DIR / "tools" / "tools.json").read_text(encoding="utf-8"))
    built = ToolRegistry.from_tools_file(ToolsFile.model_validate(data))
    assert built.names() == [tool["name"] for tool in data["tools"]]
    assert built.definitions == data["definitions"]


def test_empty_registry():
    empty = ToolRegistry([])
    assert len(empty) == 0 and empty.names() == [] and list(empty) == []
    assert empty.definitions == {} and empty.check_schemas() == []


def test_unknown_names_raise_key_errors_on_schema_access():
    tools = registry(tool_def("a"))
    with pytest.raises(KeyError):
        tools.input_schema("ghost")
    with pytest.raises(KeyError):
        tools.validate_input("ghost", {})
    with pytest.raises(KeyError):
        tools.validate_output("ghost", {})


# --------------------------------------------------------------------------- self-contained input schemas
def test_input_schema_without_references_is_returned_as_declared():
    tool = tool_def("plain", properties={"n": {"type": "integer"}})
    assert registry(tool).input_schema("plain") == tool.input_schema
    assert "definitions" not in registry(tool).input_schema("plain")


def test_input_schema_inlines_only_the_definitions_it_uses():
    tool = tool_def("set_priority", properties={"priority": {"$ref": "#/definitions/Priority"}})
    schema = registry(tool).input_schema("set_priority")
    assert schema["definitions"] == {"Priority": DEFINITIONS["Priority"]}
    assert schema["properties"] == {"priority": {"$ref": "#/definitions/Priority"}}


def test_input_schema_follows_references_transitively():
    tool = tool_def("create_ticket", properties={"ticket": {"$ref": "#/definitions/Ticket"}})
    schema = registry(tool).input_schema("create_ticket")
    assert set(schema["definitions"]) == {"Ticket", "Priority", "User"}


def test_input_schema_finds_references_inside_arrays_and_combinators():
    tool = tool_def(
        "bulk",
        properties={
            "tickets": {"type": "array", "items": {"$ref": "#/definitions/User"}},
            "either": {"anyOf": [{"type": "null"}, {"$ref": "#/definitions/Priority"}]},
        },
    )
    assert set(registry(tool).input_schema("bulk")["definitions"]) == {"User", "Priority"}


def test_recursive_definitions_do_not_loop_forever():
    definitions = {"Node": {"type": "object", "properties": {"children": {"type": "array", "items": {"$ref": "#/definitions/Node"}}}}}
    tool = tool_def("tree", properties={"root": {"$ref": "#/definitions/Node"}})
    tools = registry(tool, definitions=definitions)
    assert set(tools.input_schema("tree")["definitions"]) == {"Node"}
    assert tools.validate_input("tree", {"root": {"children": [{"children": []}]}}) == []
    assert tools.validate_input("tree", {"root": {"children": [{"children": "x"}]}}) == [
        {"path": "root/children/0/children", "message": "'x' is not of type 'array'"}
    ]


def test_tool_local_definitions_win_over_shared_ones():
    schema = {
        "type": "object",
        "properties": {"priority": {"$ref": "#/definitions/Priority"}},
        "definitions": {"Priority": {"type": "integer"}},
    }
    tools = registry(tool_def("local", input_schema=schema))
    assert tools.input_schema("local")["definitions"]["Priority"] == {"type": "integer"}
    assert tools.validate_input("local", {"priority": 3}) == []
    assert tools.validate_input("local", {"priority": "high"}) != []


def test_building_schemas_does_not_modify_the_tool_definitions():
    tool = tool_def("create_ticket", properties={"ticket": {"$ref": "#/definitions/Ticket"}}, output_schema={"$ref": "#/definitions/Ticket"})
    declared_in, declared_out, shared = copy.deepcopy(tool.input_schema), copy.deepcopy(tool.output_schema), copy.deepcopy(DEFINITIONS)
    tools = registry(tool)
    tools.input_schema("create_ticket")
    tools.output_schema("create_ticket")
    tools.validate_input("create_ticket", {"ticket": {"id": "T-1"}})
    tools.validate_output("create_ticket", {"id": "T-1"})
    assert (tool.input_schema, tool.output_schema, DEFINITIONS) == (declared_in, declared_out, shared)


def test_output_schema_gets_all_shared_definitions_or_is_none():
    with_schema = tool_def("a", output_schema={"type": "object", "properties": {"ticket": {"$ref": "#/definitions/Ticket"}}})
    without = tool_def("b")
    tools = registry(with_schema, without)
    assert set(tools.output_schema("a")["definitions"]) == set(DEFINITIONS)
    assert tools.output_schema("b") is None


def test_real_gym_schemas_are_self_contained_for_the_model(faulty_package):
    from jsonschema import Draft202012Validator

    for name in faulty_package.registry.names():
        schema = faulty_package.registry.input_schema(name)
        Draft202012Validator.check_schema(schema)
        assert schema["type"] == "object"
        list(Draft202012Validator(schema).iter_errors({}))  # resolvable without the registry


# --------------------------------------------------------------------------- validation
def test_validate_input_returns_no_errors_for_valid_arguments(faulty_package):
    tools = faulty_package.registry
    assert tools.validate_input("get_note", {"note_id": "N-001"}) == []
    assert tools.validate_input("list_notes", {}) == []
    assert tools.validate_input("create_note", {"title": "x", "body": "", "pinned": True}) == []


def test_validate_input_reports_path_and_message_sorted_by_path(faulty_package):
    errors = faulty_package.registry.validate_input("update_note", {"title": 1, "status": "gone", "pinned": "x"})
    assert errors == [
        {"path": "(root)", "message": "'note_id' is a required property"},
        {"path": "pinned", "message": "'x' is not of type 'boolean'"},
        {"path": "status", "message": "'gone' is not one of ['draft', 'active', 'archived']"},
        {"path": "title", "message": "1 is not of type 'string'"},
    ]


@pytest.mark.parametrize("arguments", [None, [], "text", 3, True])
def test_validate_input_rejects_non_objects(faulty_package, arguments):
    errors = faulty_package.registry.validate_input("get_note", arguments)
    assert len(errors) == 1 and errors[0]["path"] == "(root)" and "is not of type 'object'" in errors[0]["message"]


def test_validate_input_caps_the_number_of_reported_errors():
    from rlgym_toolexec.registry import MAX_REPORTED_ERRORS

    properties = {f"f{index:02d}": {"type": "integer"} for index in range(30)}
    tools = registry(tool_def("wide", properties=properties))
    assert MAX_REPORTED_ERRORS == 10
    assert len(tools.validate_input("wide", dict.fromkeys(properties, "x"))) == 10


def test_validate_input_resolves_shared_definitions():
    tools = registry(tool_def("create_ticket", properties={"ticket": {"$ref": "#/definitions/Ticket"}}, required=("ticket",)))
    assert tools.validate_input("create_ticket", {"ticket": {"id": "T-1", "priority": "high", "owner": {"id": "u1"}}}) == []
    assert tools.validate_input("create_ticket", {"ticket": {"id": "T-1", "priority": "urgent", "owner": {}}}) == [
        {"path": "ticket/owner", "message": "'id' is a required property"},
        {"path": "ticket/priority", "message": "'urgent' is not one of ['low', 'normal', 'high']"},
    ]


def test_validators_are_built_once_and_reused():
    tools = registry(tool_def("a", properties={"n": {"type": "integer"}}, output_schema={"type": "object"}))
    tools.validate_input("a", {"n": 1})
    tools.validate_output("a", {})
    first_in, first_out = tools._input["a"], tools._output["a"]
    tools.validate_input("a", {"n": "x"})
    tools.validate_output("a", [])
    assert tools._input["a"] is first_in and tools._output["a"] is first_out


# --------------------------------------------------------------------------- "optional object" parameters
OPTIONAL_ADDRESS = {
    "anyOf": [
        {
            "type": "object",
            "properties": {"city": {"type": "string"}, "zip": {"type": "string", "pattern": "^[0-9]{5}$"}},
            "required": ["city"],
            "additionalProperties": False,
        },
        {"type": "null"},
    ]
}


def test_optional_object_parameters_accept_the_object_and_null():
    tools = registry(tool_def("ship", properties={"address": OPTIONAL_ADDRESS}))
    assert tools.validate_input("ship", {"address": {"city": "Lagos", "zip": "10001"}}) == []
    assert tools.validate_input("ship", {"address": None}) == []
    assert tools.validate_input("ship", {}) == []


def test_a_wrong_optional_object_reports_the_real_cause_not_the_combinator():
    """"... is not valid under any of the given schemas" tells a model nothing about what to fix."""
    tools = registry(tool_def("ship", properties={"address": OPTIONAL_ADDRESS}))
    errors = tools.validate_input("ship", {"address": {"zip": "ABC", "country": "NG"}})
    assert [error["path"] for error in errors] == ["address", "address", "address/zip"]
    messages = " | ".join(error["message"] for error in errors)
    assert "'city' is a required property" in messages
    assert "'country' was unexpected" in messages
    assert "'ABC' does not match" in messages
    assert "is not valid under any of the given schemas" not in messages


def test_a_value_of_the_wrong_type_lists_the_types_that_would_do():
    tools = registry(tool_def("ship", properties={"address": OPTIONAL_ADDRESS, "count": {"anyOf": [{"type": "integer"}, {"type": "null"}]}}))
    assert tools.validate_input("ship", {"address": "Lagos"}) == [{"path": "address", "message": "'Lagos' is not of type 'object' or 'null'"}]
    assert tools.validate_input("ship", {"count": "3"}) == [{"path": "count", "message": "'3' is not of type 'integer' or 'null'"}]


def test_the_closest_of_several_object_alternatives_is_explained():
    schema = {
        "oneOf": [
            {"type": "object", "properties": {"kind": {"const": "card"}, "last4": {"type": "string"}}, "required": ["kind", "last4"]},
            {"type": "object", "properties": {"kind": {"const": "bank"}, "iban": {"type": "string"}, "bic": {"type": "string"}}, "required": ["kind", "iban", "bic"]},
        ]
    }
    tools = registry(tool_def("pay", properties={"method": schema}))
    assert tools.validate_input("pay", {"method": {"kind": "card", "last4": "4242"}}) == []
    errors = tools.validate_input("pay", {"method": {"kind": "card"}})
    assert errors == [{"path": "method", "message": "'last4' is a required property"}]


def test_nested_optional_objects_are_explained_all_the_way_down():
    inner = {"anyOf": [{"type": "object", "properties": {"lat": {"type": "number"}}, "required": ["lat"]}, {"type": "null"}]}
    outer = {"anyOf": [{"type": "object", "properties": {"geo": inner}, "required": ["geo"]}, {"type": "null"}]}
    tools = registry(tool_def("locate", properties={"place": outer}))
    assert tools.validate_input("locate", {"place": {"geo": {"lat": "north"}}}) == [{"path": "place/geo/lat", "message": "'north' is not of type 'number'"}]
    assert tools.validate_input("locate", {"place": {"geo": None}}) == []


def test_validate_output(faulty_package):
    tools = faulty_package.registry
    note = {"id": "N-1", "title": "t", "body": "", "status": "draft", "pinned": False, "owner_id": "user_1", "created_at": "a", "updated_at": "b"}
    assert tools.validate_output("get_note", {"note": note}) == []
    assert tools.validate_output("get_note", {}) == [{"path": "(root)", "message": "'note' is a required property"}]
    assert tools.validate_output("get_note", {"note": {**note, "status": "weird"}}) == [
        {"path": "note/status", "message": "'weird' is not one of ['draft', 'active', 'archived']"}
    ]
    assert tools.validate_output("bad_output", {"count": "three", "unexpected": True}) == [
        {"path": "(root)", "message": "'items' is a required property"},
        {"path": "count", "message": "'three' is not of type 'integer'"},
    ]


def test_validate_output_without_a_declared_schema_accepts_anything():
    tools = registry(tool_def("free"))
    assert tools.validate_output("free", {"anything": object()}) == []
    assert tools.validate_output("free", None) == []


# --------------------------------------------------------------------------- check_schemas
@pytest.mark.parametrize("directory", [FAULTY_DIR, REPO_ROOT / "packages" / "gyms" / "helpdesk"], ids=["faulty", "helpdesk"])
def test_real_gyms_have_no_schema_problems(directory):
    assert GymPackage.load(directory, trusted=True).registry.check_schemas() == []


def test_check_schemas_accepts_valid_tools_with_matching_examples():
    tool = tool_def("ok", properties={"priority": {"$ref": "#/definitions/Priority"}}, examples=({"priority": "low"}, {}))
    assert registry(tool).check_schemas() == []


def test_check_schemas_reports_an_invalid_input_schema():
    tool = tool_def("broken", input_schema={"type": "object", "properties": {"n": {"type": "strng"}}})
    problems = registry(tool).check_schemas()
    assert len(problems) == 1
    assert problems[0].startswith("broken.input_schema: ") and "strng" in problems[0]


def test_check_schemas_reports_an_invalid_output_schema():
    tool = tool_def("broken", output_schema={"type": "object", "required": "not-a-list"})
    problems = registry(tool).check_schemas()
    assert len(problems) == 1 and problems[0].startswith("broken.output_schema: ")


def test_check_schemas_reports_every_broken_tool():
    tools = registry(
        tool_def("one", input_schema={"type": "object", "properties": {"n": {"minimum": "zero"}}}),
        tool_def("two", output_schema={"type": 5}),
        tool_def("fine"),
    )
    problems = tools.check_schemas()
    assert [problem.split(":")[0] for problem in problems] == ["one.input_schema", "two.output_schema"]


def test_check_schemas_reports_examples_that_do_not_match_the_input_schema():
    tool = tool_def(
        "with_examples",
        properties={"n": {"type": "integer"}},
        required=("n",),
        examples=({"n": 1}, {"n": "one"}, {}),
    )
    assert registry(tool).check_schemas() == [
        "with_examples.examples[1]: input does not match input_schema: 'one' is not of type 'integer'",
        "with_examples.examples[2]: input does not match input_schema: 'n' is a required property",
    ]


def test_check_schemas_reports_instead_of_raising_for_an_invalid_schema_with_examples():
    """Regression: validating the example against the broken schema used to raise out of ``check_schemas``."""
    tool = tool_def("broken", input_schema={"type": "object", "properties": {"n": {"type": "strng"}}}, examples=({"n": 1},))
    problems = registry(tool).check_schemas()
    assert problems and all(problem.startswith("broken.") for problem in problems)
    assert any("strng" in problem for problem in problems)


def test_check_schemas_reports_instead_of_raising_for_a_dangling_reference_with_examples():
    tool = tool_def("dangling", properties={"p": {"$ref": "#/definitions/DoesNotExist"}}, examples=({"p": "x"},))
    problems = registry(tool).check_schemas()
    assert len(problems) == 1
    assert problems[0].startswith("dangling.examples[0]: ") and "DoesNotExist" in problems[0]


def test_package_with_a_broken_schema_and_examples_is_rejected_cleanly(tmp_path):
    """``GymPackage.load`` must answer with ``GymPackageError`` (listing the problem), not a jsonschema crash."""
    import shutil

    from rlgym_envruntime import GymPackageError

    target = tmp_path / "faulty"
    shutil.copytree(FAULTY_DIR, target)
    tools_path = target / "tools" / "tools.json"
    data = json.loads(tools_path.read_text(encoding="utf-8"))
    get_note = next(tool for tool in data["tools"] if tool["name"] == "get_note")
    get_note["input_schema"]["properties"]["note_id"] = {"$ref": "#/definitions/NoSuchDefinition"}
    tools_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(GymPackageError) as caught:
        GymPackage.load(target, trusted=True)
    assert any(problem.startswith("get_note.examples[0]") for problem in caught.value.problems)
