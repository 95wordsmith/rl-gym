"""``gymctl import-mcp``: a folder of tool definitions and seed files becomes a working gym package."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from rlgym_agent.cli import resolve_gym_path
from rlgym_agent.gymcheck import validate_gym
from rlgym_agent.importer.build import (
    ImportProblem,
    apply_input_corrections,
    clean_input_schema,
    convert_definitions,
    import_gym,
    load_mcp_tools,
    normalize_name,
    published_output,
)
from rlgym_agent.importer.schema import read_header
from rlgym_core import InitialStateRef
from rlgym_envruntime import EnvManager, GymPackage, GymRegistry
from rlgym_envruntime.testing import coverage_problems, run_tool_suite

OPTIONAL_TEXT = {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None}
PRINCIPAL = {"user_ref": "agents:agt_1", "role": "admin", "fallback_query": "SELECT id FROM agents ORDER BY id LIMIT 1"}


def tool(name: str, description: str, properties: dict[str, Any], required: tuple[str, ...] = ()) -> dict[str, Any]:
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": properties, "required": list(required)}}


TOOLS = [
    tool("list_tickets", "List tickets, optionally filtered by status or priority.", {"status": dict(OPTIONAL_TEXT), "priority": dict(OPTIONAL_TEXT)}),
    tool("get_ticket", "Get one ticket by its id.", {"ticket_id": {"type": "string", "description": "The ticket id"}}, ("ticket_id",)),
    tool(
        "create_ticket",
        "Create a ticket for a customer.",
        {"subject": {"type": "string"}, "customer_id": {"type": "string"}, "priority": {"type": "string", "enum": ["low", "normal", "high"], "default": "normal"}},
        ("subject", "customer_id"),
    ),
    tool("update_ticket", "Update the status or priority of a ticket.", {"ticket_id": {"type": "string"}, "status": dict(OPTIONAL_TEXT), "priority": dict(OPTIONAL_TEXT)}, ("ticket_id",)),
    tool("delete_ticket", "Delete a ticket.", {"ticket_id": {"type": "string"}}, ("ticket_id",)),
    tool("list_customers", "List customers.", {}),
    tool("get_customer", "Get one customer by id.", {"customer_id": {"type": "string"}}, ("customer_id",)),
]


def seed_sql(name: str, database_id: str, created: str, customers: int, tickets: int) -> str:
    lines = [
        f"-- Database Seed Data for: {name}",
        f"-- Database ID: {database_id}",
        "-- MCP Server: deskly-test",
        f"-- Created: {created}",
        "-- Description: Synthetic data for importer tests",
        "",
        "PRAGMA foreign_keys=OFF;",
        "BEGIN TRANSACTION;",
        "INSERT INTO \"agents\" (\"id\", \"name\", \"email\", \"role\", \"created_at\") VALUES ('agt_1', 'Ada Agent', 'ada@deskly.example', 'admin', '2026-01-02T08:00:00Z');",
        "INSERT INTO \"agents\" (\"id\", \"name\", \"email\", \"role\", \"created_at\") VALUES ('agt_2', 'Bo Agent', 'bo@deskly.example', 'agent', '2026-01-03T08:00:00Z');",
    ]
    for index in range(1, customers + 1):
        lines.append(
            f"INSERT INTO \"customers\" (\"id\", \"name\", \"email\", \"created_at\") VALUES ('cus_{index}', 'Customer {index}', 'c{index}@mail.example', '2026-01-{index % 27 + 1:02d}T09:00:00Z');"
        )
    statuses, priorities = ["open", "pending", "closed"], ["low", "normal", "high"]
    for index in range(1, tickets + 1):
        day = f"2026-02-{index % 27 + 1:02d}"
        lines.append(
            'INSERT INTO "tickets" ("id", "subject", "status", "priority", "customer_id", "agent_id", "created_at", "updated_at") VALUES '
            f"('tkt_{index}', 'Problem number {index}', '{statuses[index % 3]}', '{priorities[index % 3]}', 'cus_{index % customers + 1}', 'agt_{index % 2 + 1}', '{day}T10:00:00Z', '{day}T11:00:00Z');"
        )
    return "\n".join([*lines, "COMMIT;", ""])


def make_source(directory: Path, tools: list[dict[str, Any]] | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "deskly-tools.json").write_text(json.dumps(tools if tools is not None else TOOLS, indent=2), encoding="utf-8")
    (directory / "db_100_aaa_seed.sql").write_text(seed_sql("deskly_main", "db_100_aaa", "2026-03-01 09:00:00+00:00", 12, 40), encoding="utf-8")
    (directory / "db_200_bbb_seed.sql").write_text(seed_sql("deskly_small", "db_200_bbb", "2026-03-05 09:00:00+00:00", 4, 9), encoding="utf-8")
    return directory


def make_dest(directory: Path, **settings: Any) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    config = {"id": "deskly", "name": "Deskly Support", "description": "A tiny support desk used to test the importer.", "principal": PRINCIPAL, **settings}
    (directory / "import.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    return directory


@pytest.fixture(scope="module")
def imported(tmp_path_factory: pytest.TempPathFactory):
    """One import shared by the read-only tests of this module: ``(source, dest, result)``."""
    root = tmp_path_factory.mktemp("importer")
    source = make_source(root / "source")
    before = {path.name: path.read_bytes() for path in source.iterdir()}
    dest = make_dest(root / "deskly")
    result = import_gym(source, dest)
    assert {path.name: path.read_bytes() for path in source.iterdir()} == before  # the source folder is only ever read
    return source, dest, result


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- the whole import
def test_an_export_becomes_a_gym_package(imported) -> None:
    _source, dest, result = imported
    assert result.ok and result.problems == [] and result.unresolved == {}
    assert (result.gym_id, result.tools, result.tables, result.seeds) == ("deskly", 7, 3, ["db_100_aaa", "db_200_bbb"])
    assert set(result.bound) == {definition["name"] for definition in TOOLS}
    assert result.suite is not None and (result.suite.passed, result.suite.failed) == (18, 0)
    assert "deskly: 7 tools, 3 tables, 2 seed database(s)" in result.summary() and "18 passed, 0 failed" in result.summary()
    for expected in ("gym.json", "import.json", "README.md", "IMPORT_REPORT.md", "database/schema.sql", "tools/tools.json", "tools/bindings.json", "tools/handlers.py", "tests/tool_cases.json"):
        assert (dest / expected).is_file(), expected
    assert sorted(path.name for path in (dest / "database" / "seeds").iterdir()) == ["db_100_aaa.sql", "db_200_bbb.sql"]


def test_every_seed_file_becomes_a_seed_database_with_its_own_start_time(imported) -> None:
    _source, dest, _result = imported
    database = read(dest / "gym.json")["database"]
    assert [(seed["id"], seed["name"], seed["default"], seed["initial_time"]) for seed in database["seeds"]] == [
        ("db_100_aaa", "deskly_main", True, "2026-03-01T09:00:00Z"),
        ("db_200_bbb", "deskly_small", False, "2026-03-05T09:00:00Z"),
    ]
    assert database["seeds"][0]["source"] == {"database_id": "db_100_aaa", "server": "deskly-test", "exported": "2026-03-01T09:00:00Z", "file": "db_100_aaa_seed.sql"}
    assert read(dest / "gym.json")["environment"]["acting_principal"] == PRINCIPAL


def test_the_table_layout_is_worked_out_from_the_data(imported) -> None:
    _source, dest, _result = imported
    schema = (dest / "database" / "schema.sql").read_text(encoding="utf-8")
    assert 'CREATE TABLE "tickets"' in schema and '"id" TEXT PRIMARY KEY' in schema
    assert '"customer_id" TEXT REFERENCES "customers"("id")' in schema and '"agent_id" TEXT REFERENCES "agents"("id")' in schema
    assert '"created_at" TIMESTAMP' in schema
    assert "Do not edit by hand" in schema


def test_tools_are_bound_to_tables_and_published_unchanged(imported) -> None:
    _source, dest, _result = imported
    bindings = read(dest / "tools" / "bindings.json")["tools"]
    assert {name: (binding["table"], binding["op"]) for name, binding in bindings.items()} == {
        "list_tickets": ("tickets", "list"),
        "get_ticket": ("tickets", "get"),
        "create_ticket": ("tickets", "create"),
        "update_ticket": ("tickets", "update"),
        "delete_ticket": ("tickets", "delete"),
        "list_customers": ("customers", "list"),
        "get_customer": ("customers", "get"),
    }
    published = {definition["name"]: definition for definition in read(dest / "tools" / "tools.json")["tools"]}
    for definition in TOOLS:
        ours = published[definition["name"]]
        assert ours["input_schema"]["properties"] == definition["inputSchema"]["properties"]  # parameters exactly as published
        assert ours["input_schema"]["additionalProperties"] is False
    assert published["get_ticket"]["read_only"] is True and published["delete_ticket"]["read_only"] is False
    assert (dest / "source" / "mcp-tools.json").is_file()  # the original definitions are kept for reference


def test_the_generated_package_loads_and_its_tools_work_on_every_seed_database(imported, tmp_path: Path) -> None:
    _source, dest, _result = imported
    package = GymPackage.load(dest, trusted=True)
    assert sorted(package.load_implementations()) == sorted(package.registry.names())
    assert coverage_problems(package) == []
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(tmp_path / "data", registry)
    for seed in package.manifest.database.seed_databases():
        report = run_tool_suite(
            package,
            lambda: manager.create("deskly", kind="test"),
            seed_id=seed.id,
            initial_state=InitialStateRef(type="seed_database", seed_id=seed.id),
            cleanup=lambda instance: manager.delete(instance.instance_id),
        )
        assert (report.passed, report.failed, report.skipped) == (18, 0, 0), [str(result) for result in report.results if not result.passed]

    env = manager.create("deskly", kind="test")
    try:
        env.reset(initial_state=InitialStateRef(type="seed_database", seed_id="db_200_bbb"))
        listed = env.step({"tool_name": "list_tickets", "arguments": {"status": "open"}}).observation.data
        assert listed["ok"] and listed["data"]["total"] == 3 and [ticket["id"] for ticket in listed["data"]["tickets"]] == ["tkt_3", "tkt_6", "tkt_9"]
        created = env.step({"tool_name": "create_ticket", "arguments": {"subject": "Printer on fire", "customer_id": "cus_2"}}).observation.data
        assert created["ok"] and created["data"]["ticket"]["priority"] == "normal"  # the published default was applied
        assert created["data"]["ticket"]["created_at"] == "2026-03-05T09:00:01Z"  # this seed's own frozen clock, not today's date
        missing = env.step({"tool_name": "create_ticket", "arguments": {"subject": "Ghost", "customer_id": "cus_999"}}).observation.data
        assert not missing["ok"] and missing["error"]["code"] == "NOT_FOUND" and missing["error"]["details"]["field"] == "customer_id"
        assert env.db.query("SELECT COUNT(*) AS n FROM tickets")[0]["n"] == 10
    finally:
        env.close()
        manager.delete(env.instance_id)


async def test_validation_runs_the_cases_on_every_seed_database_and_asks_for_tasks(imported, tmp_path: Path) -> None:
    """The importer never invents practice tasks: a freshly imported gym is complete except for those."""
    _source, dest, _result = imported
    package = GymPackage.load(dest, trusted=True)
    registry = GymRegistry(None, None)
    registry.add(package)
    report = await validate_gym(package, EnvManager(tmp_path / "data", registry))
    statuses = {check.id: check.status for check in report.checks}
    assert statuses["tool_cases"] == "pass" and statuses["tool_case_coverage"] == "pass"
    other = report.check("tool_cases_other_seeds")
    assert other is not None and other.status == "pass" and other.detail == "db_200_bbb: 18 passed."
    assert report.stats["tool_cases"] == 18 and report.stats["tool_cases_skipped"] == 0
    assert report.stats["tool_cases_other_seeds"] == {"db_200_bbb": {"passed": 18, "failed": 0, "skipped": 0}}
    assert all({"id", "tool", "passed", "skipped", "reason", "problems"} <= set(entry) for entry in report.tool_case_results)
    failed = [check.id for check in report.checks if check.blocking and check.status != "pass"]
    assert failed == ["oracle_tasks_present"] and not report.valid


# --------------------------------------------------------------------------- settings and re-imports
def test_the_importer_asks_who_the_agent_acts_as(tmp_path: Path) -> None:
    source = make_source(tmp_path / "source")
    with pytest.raises(ImportProblem, match="'principal' is required"):
        import_gym(source, tmp_path / "deskly")


def test_missing_or_unreadable_inputs_are_explained(tmp_path: Path) -> None:
    with pytest.raises(ImportProblem, match="does not exist"):
        import_gym(tmp_path / "nowhere", tmp_path / "out")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ImportProblem, match="no tool definition file"):
        import_gym(empty, make_dest(tmp_path / "a"))
    (empty / "tools.json").write_text(json.dumps(TOOLS), encoding="utf-8")
    with pytest.raises(ImportProblem, match="no seed file"):
        import_gym(empty, make_dest(tmp_path / "b"))
    (empty / "tools.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ImportProblem, match="not valid JSON"):
        import_gym(empty, make_dest(tmp_path / "c"))
    (empty / "tools.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ImportProblem, match="no tool definitions found"):
        import_gym(empty, make_dest(tmp_path / "d"))
    broken = make_dest(tmp_path / "e")
    (broken / "import.json").write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ImportProblem, match="must be a JSON object"):
        import_gym(make_source(tmp_path / "source"), broken)


def test_importing_again_keeps_what_people_wrote_and_regenerates_the_rest(tmp_path: Path) -> None:
    source = make_source(tmp_path / "source")
    dest = make_dest(tmp_path / "deskly")
    import_gym(source, dest, self_test=False)
    settings = (dest / "import.json").read_text(encoding="utf-8")
    handlers = dest / "tools" / "handlers.py"
    handlers.write_text(handlers.read_text(encoding="utf-8") + "\n# a hand-written note that must survive\n", encoding="utf-8")
    (dest / "database" / "schema.sql").write_text("-- edited by hand\n", encoding="utf-8")

    again = import_gym(source, dest)
    assert again.ok
    assert (dest / "import.json").read_text(encoding="utf-8") == settings
    assert "a hand-written note that must survive" in handlers.read_text(encoding="utf-8")
    assert 'CREATE TABLE "tickets"' in (dest / "database" / "schema.sql").read_text(encoding="utf-8")  # generated files are rebuilt


def test_tools_the_importer_cannot_place_are_reported_not_guessed(tmp_path: Path) -> None:
    mystery = tool("recalculate_quarterly_forecast", "Recalculate the forecast for the quarter.", {"quarter": {"type": "string"}}, ("quarter",))
    source = make_source(tmp_path / "source", [*TOOLS, mystery])
    result = import_gym(source, make_dest(tmp_path / "deskly"), self_test=False)
    assert not result.ok and list(result.unresolved) == ["recalculate_quarterly_forecast"]
    assert "UNRESOLVED (1): recalculate_quarterly_forecast" in result.summary()
    report = (tmp_path / "deskly" / "IMPORT_REPORT.md").read_text(encoding="utf-8")
    assert "recalculate_quarterly_forecast" in report

    dropped = import_gym(source, make_dest(tmp_path / "trimmed", drop_tools=["recalculate_quarterly_forecast"]), self_test=False)
    assert dropped.ok and dropped.tools == 7


def test_a_binding_in_the_settings_says_what_an_unclear_tool_does(tmp_path: Path) -> None:
    lookup = tool("find_requester", "Find the person who asked for help.", {"customer_id": {"type": "string"}}, ("customer_id",))
    source = make_source(tmp_path / "source", [*TOOLS, lookup])
    unplaced = import_gym(source, make_dest(tmp_path / "unplaced"), self_test=False)
    assert unplaced.unresolved == {"find_requester": ["no table matches the tool's name and parameters"]}

    dest = make_dest(tmp_path / "deskly", tools={"find_requester": {"table": "customers", "op": "get"}})
    result = import_gym(source, dest)
    assert result.ok and result.bound["find_requester"] == "configured" and result.bound["get_customer"].startswith("auto")
    binding = read(dest / "tools" / "bindings.json")["tools"]["find_requester"]
    assert (binding["table"], binding["op"]) == ("customers", "get")
    assert any(result.tool == "find_requester" and result.passed for result in result.suite.results)

    typo = import_gym(source, make_dest(tmp_path / "typo", tools={"find_requestor": {"table": "customers", "op": "get"}}), self_test=False)
    assert any("mentions tool(s) the gym does not have: find_requestor" in problem for problem in typo.problems) and not typo.ok


# --------------------------------------------------------------------------- pieces
def test_both_common_tool_file_formats_are_read(tmp_path: Path) -> None:
    mcp = tmp_path / "mcp.json"
    mcp.write_text(json.dumps({"tools": TOOLS}), encoding="utf-8")
    assert [item["name"] for item in load_mcp_tools(mcp)] == [definition["name"] for definition in TOOLS]
    openai = tmp_path / "openai.json"
    functions = [{"type": "function", "function": {"name": item["name"], "description": item["description"], "parameters": item["inputSchema"]}} for item in TOOLS]
    openai.write_text(json.dumps(functions), encoding="utf-8")
    loaded = load_mcp_tools(openai)
    assert [item["name"] for item in loaded] == [definition["name"] for definition in TOOLS]
    assert loaded[1]["inputSchema"] == TOOLS[1]["inputSchema"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [("getTicketById", "get_ticket_by_id"), ("List Open-Tickets!", "list_open_tickets"), ("9lives", "tool_9lives"), ("already_fine", "already_fine"), ("", "tool_")],
)
def test_normalize_name(name: str, expected: str) -> None:
    assert normalize_name(name) == expected


def test_input_schemas_become_strict_objects() -> None:
    cleaned = clean_input_schema({"$schema": "http://json-schema.org/draft-07/schema#", "properties": {"a": {"type": "string"}}, "required": ["a", "ghost"]})
    assert cleaned == {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"], "additionalProperties": False}
    assert clean_input_schema(None) == {"type": "object", "properties": {}, "additionalProperties": False}
    assert "required" not in clean_input_schema({"properties": {"a": {}}, "required": ["ghost"]})


def test_definitions_are_renamed_and_deduplicated_with_a_note() -> None:
    notes: list[str] = []
    definitions = convert_definitions(
        [
            {"name": "getTicket", "description": "Get one ticket by its id.", "inputSchema": {}},
            {"name": "get_ticket", "description": "Second definition of the same tool.", "inputSchema": {}},
            {"name": "ping", "description": "Ping", "inputSchema": {}},
        ],
        notes,
    )
    assert [definition["name"] for definition in definitions] == ["get_ticket", "ping"]
    assert definitions[1]["description"] == "Ping (tool ping of this gym)"  # too short to be useful on its own
    assert any("renamed to 'get_ticket'" in note for note in notes) and any("defined twice" in note for note in notes)


def test_input_corrections_change_only_what_they_name_and_keep_the_reason() -> None:
    definitions = convert_definitions(
        [tool("create_case", "Create a case for a person in the company.", {"number": {"anyOf": [{"type": "string", "pattern": "^HRC\\d{7}$", "maxLength": 8}, {"type": "null"}]}, "lines": {"type": "array", "items": {"type": "object", "properties": {"sku": {"type": "string", "minLength": 9}}}}})],
        [],
    )
    problems: list[str] = []
    applied = apply_input_corrections(
        definitions,
        [
            {"tool": "create_case", "parameter": "number", "set": {"maxLength": 10}, "reason": "A pattern of ten characters  cannot fit a limit of eight."},
            {"tool": "create_case", "parameter": "lines[].sku", "set": {"minLength": None}, "reason": "The gym's own data holds shorter SKUs."},
            {"tool": "create_case", "parameter": "ghost", "set": {"maxLength": 1}, "reason": "x"},
            {"tool": "nope", "parameter": "number", "set": {"maxLength": 1}, "reason": "x"},
            {"tool": "create_case", "parameter": "number", "set": {"maxLength": 12}},
        ],
        problems,
    )
    properties = definitions[0]["input_schema"]["properties"]
    assert properties["number"]["anyOf"][0] == {"type": "string", "pattern": "^HRC\\d{7}$", "maxLength": 10}
    assert properties["lines"]["items"]["properties"]["sku"] == {"type": "string"}
    assert applied == [
        {"tool": "create_case", "parameter": "number", "before": {"maxLength": 8}, "after": {"maxLength": 10}, "reason": "A pattern of ten characters cannot fit a limit of eight."},
        {"tool": "create_case", "parameter": "lines[].sku", "before": {"minLength": 9}, "after": {"minLength": None}, "reason": "The gym's own data holds shorter SKUs."},
    ]
    assert len(problems) == 3
    assert "has no parameter 'ghost'" in problems[0] and "has no tool 'nope'" in problems[1] and "needs 'tool', 'parameter', 'set'" in problems[2]


def test_published_output_shapes_are_unwrapped_from_the_sources_envelope() -> None:
    shape = {"type": "object", "properties": {"id": {"type": "string"}}}
    assert published_output({"type": "object", "properties": {"data": {"anyOf": [shape, {"type": "null"}]}, "error": {"type": "string"}}}) == shape
    assert published_output({"$schema": "x", "type": ["object", "null"], "properties": {"id": {"type": "string"}}}) == shape
    assert published_output({"type": "array", "items": shape}) == {"type": "array", "items": shape}
    assert published_output({}) is None and published_output(None) is None and published_output({"description": "anything"}) is None


def test_seed_file_headers_are_read(tmp_path: Path) -> None:
    file = tmp_path / "db_1_seed.sql"
    file.write_text(seed_sql("My Data", "db_1", "2026-03-01 09:00:00+00:00", 1, 1), encoding="utf-8")
    header = read_header(file)
    assert header["database id"] == "db_1" and header["mcp server"] == "deskly-test" and header["created"].startswith("2026-03-01")


# --------------------------------------------------------------------------- gymctl
def test_gymctl_accepts_a_folder_or_the_id_of_a_built_in_gym(imported) -> None:
    _source, dest, _result = imported
    assert resolve_gym_path(str(dest)) == dest
    helpdesk = resolve_gym_path("helpdesk")
    assert helpdesk.name == "helpdesk" and helpdesk.parent.name == "gyms" and (helpdesk / "gym.json").is_file()
    with pytest.raises(SystemExit, match="neither a gym folder"):
        resolve_gym_path("no-such-gym")
