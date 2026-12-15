"""The tool-test runner: look-ups, one case, a whole suite on one database, and cheap change detection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from envruntime_support import FAULTY_DIR, copy_gym, load, read_json, write_json
from rlgym_core import InitialStateRef
from rlgym_envruntime import Environment, EnvManager, EpisodeStateError, GymPackage, GymRegistry, state_hash
from rlgym_envruntime.diff import ChangeTracker, table_hashes
from rlgym_envruntime.sqlguard import SqlGuardError
from rlgym_envruntime.testing import (
    CaseResult,
    LookupUnresolved,
    SuiteReport,
    resolve_lookups,
    run_tool_case,
    run_tool_cases,
    run_tool_suite,
    select_cases,
)

SMALL_TEAM = """
INSERT INTO users (id, name, email, role) VALUES ('user_1', 'Ada Editor', 'ada@small.example', 'editor'), ('user_9', 'Zed Viewer', 'zed@small.example', 'viewer');
INSERT INTO notes (id, title, body, status, pinned, owner_id, created_at, updated_at) VALUES
  ('S-001', 'Plan', 'Ship it.', 'active', 1, 'user_1', '2026-04-01T09:00:00Z', '2026-04-01T09:00:00Z'),
  ('S-002', 'Ideas', 'Later.', 'draft', 0, 'user_9', '2026-04-02T09:00:00Z', '2026-04-02T09:00:00Z');
"""

#: Cases written with look-ups: they name no row of any particular database.
PORTABLE_CASES = [
    {
        "id": "get_first_active_note",
        "tool": "get_note",
        "arguments": {"note_id": {"$sql": "SELECT id FROM notes WHERE status = 'active' ORDER BY id LIMIT 1"}},
        "expect": {"ok": True, "data": {"note.status": "active", "note.title": {"$sql": "SELECT title FROM notes WHERE status = 'active' ORDER BY id LIMIT 1"}}},
    },
    {
        "id": "list_my_notes",
        "tool": "list_notes",
        "arguments": {"owner_id": {"$principal": "id"}, "page_size": 10},
        "expect": {"ok": True, "meta": {"total": {"$sql": "SELECT COUNT(*) FROM notes WHERE owner_id = :principal_id"}}},
    },
    {
        "id": "delete_an_archived_note",
        "tool": "delete_note",
        "arguments": {"note_id": {"$sql": "SELECT id FROM notes WHERE status = 'archived' ORDER BY id LIMIT 1"}},
        "expect": {"ok": True, "unchanged": False},
    },
    {"id": "get_note_missing_id", "tool": "get_note", "arguments": {}, "expect": {"ok": False, "error_code": "VALIDATION_ERROR"}},
]


def case(tool: str, arguments: dict[str, Any], expect: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"id": extra.pop("id", f"{tool}_case"), "tool": tool, "arguments": arguments, "expect": expect, **extra}


@pytest.fixture()
def portable(tmp_path: Path) -> tuple[GymPackage, EnvManager]:
    """The fixture gym with look-up based cases and a second, smaller seed database called ``small``."""
    gym = copy_gym(FAULTY_DIR, tmp_path / "gym")
    write_json(gym / "tests" / "tool_cases.json", {"state_machine_tools": [], "cases": PORTABLE_CASES})
    package = load(gym)
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(tmp_path / "data", registry)
    seed_file = tmp_path / "small.sql"
    seed_file.write_text(SMALL_TEAM, encoding="utf-8")
    manager.seeds.add(package, seed_file, seed_id="small")
    return package, manager


def suite(package: GymPackage, manager: EnvManager, **kwargs: Any) -> SuiteReport:
    return run_tool_suite(package, lambda: manager.create(package.id, kind="test"), cleanup=lambda instance: manager.delete(instance.instance_id), **kwargs)


# --------------------------------------------------------------------------- look-ups
def test_sql_lookups_take_the_first_column_of_the_first_row(env: Environment) -> None:
    assert resolve_lookups({"$sql": "SELECT id, title FROM notes WHERE status = 'archived' ORDER BY id"}, env) == "N-003"


def test_lookups_are_resolved_anywhere_inside_a_value(env: Environment) -> None:
    value = {
        "note_id": {"$sql": "SELECT id FROM notes ORDER BY id LIMIT 1"},
        "filters": [{"owner": {"$principal": "id"}}, "literal", 7],
        "nested": {"deep": {"count": {"$sql": "SELECT COUNT(*) FROM users"}}},
    }
    assert resolve_lookups(value, env) == {"note_id": "N-001", "filters": [{"owner": "user_1"}, "literal", 7], "nested": {"deep": {"count": 4}}}


@pytest.mark.parametrize(
    ("lookup", "expected"),
    [
        ({"$sql": "SELECT COUNT(*) FROM notes", "as": "string"}, "20"),
        ({"$sql": "SELECT '42'", "as": "integer"}, 42),
        ({"$sql": "SELECT '2.5'", "as": "number"}, 2.5),
        ({"$sql": "SELECT pinned FROM notes WHERE id = 'N-001'", "as": "boolean"}, True),
        ({"$sql": "SELECT 'no'", "as": "boolean"}, False),
        ({"$sql": "SELECT '[1, {\"a\": 2}]'", "as": "json"}, [1, {"a": 2}]),
        ({"$sql": "SELECT NULL", "as": "integer"}, None),
    ],
)
def test_lookup_conversions(env: Environment, lookup: dict[str, Any], expected: Any) -> None:
    assert resolve_lookups(lookup, env) == expected


def test_unknown_conversion_is_an_error(env: Environment) -> None:
    with pytest.raises(ValueError, match="unknown look-up conversion 'date'"):
        resolve_lookups({"$sql": "SELECT 1", "as": "date"}, env)


def test_matches_picks_the_first_value_of_the_shape_the_tool_accepts(env: Environment) -> None:
    lookup = {"$sql": "SELECT id FROM notes ORDER BY id DESC", "matches": "^N-00[1-3]$"}
    assert resolve_lookups(lookup, env) == "N-003"
    with pytest.raises(LookupUnresolved, match="no value of the shape the tool accepts"):
        resolve_lookups({"$sql": "SELECT id FROM notes", "matches": "^TICKET-"}, env)


def test_a_lookup_without_a_row_is_unresolved_unless_it_has_a_default(env: Environment) -> None:
    with pytest.raises(LookupUnresolved, match="no row for: SELECT id FROM notes WHERE status = 'deleted'"):
        resolve_lookups({"$sql": "SELECT id FROM notes WHERE status = 'deleted'"}, env)
    assert resolve_lookups({"$sql": "SELECT id FROM notes WHERE status = 'deleted'", "default": "none"}, env) == "none"
    assert resolve_lookups({"$sql": "SELECT id FROM notes WHERE status = 'deleted'", "default": None}, env) is None


def test_principal_lookups_and_the_principal_id_binding(env: Environment) -> None:
    assert resolve_lookups({"$principal": "id"}, env) == "user_1"
    assert resolve_lookups({"$principal": "email"}, env) == "ada@notes.example"
    assert resolve_lookups({"$principal": "no_such_field"}, env) is None
    assert resolve_lookups({"$sql": "SELECT name FROM users WHERE id = :principal_id"}, env) == "Ada Editor"
    # A colon inside text or a cast is not a binding.
    assert resolve_lookups({"$sql": "SELECT '12:30' AS t"}, env) == "12:30"


def test_lookups_cannot_write(env: Environment) -> None:
    before = state_hash(env.db)
    for sql in ("DELETE FROM notes", "UPDATE notes SET title = 'x'", "INSERT INTO users VALUES ('u', 'n', 'e', 'viewer')", "DROP TABLE notes", "SELECT 1; DELETE FROM notes"):
        with pytest.raises(SqlGuardError):
            resolve_lookups({"$sql": sql}, env)
    assert state_hash(env.db) == before


def test_a_dict_that_only_looks_like_a_lookup_is_left_as_data(env: Environment) -> None:
    value = {"$sql": "SELECT 1", "comment": "extra keys make this ordinary data"}
    assert resolve_lookups(value, env) == value
    assert resolve_lookups("plain", env) == "plain" and resolve_lookups(5, env) == 5 and resolve_lookups(None, env) is None


# --------------------------------------------------------------------------- one case
def test_a_passing_case_reports_outcome_and_the_arguments_it_used(make_env) -> None:
    result = run_tool_case(make_env(), PORTABLE_CASES[0])
    assert isinstance(result, CaseResult)
    assert (result.passed, result.skipped, result.status, result.outcome) == (True, False, "passed", "ok")
    assert result.arguments == {"note_id": "N-001"} and result.problems == [] and result.duration_ms > 0
    assert str(result) == "get_first_active_note [get_note] ok"
    assert result.to_dict()["status"] == "passed" and result.to_dict()["arguments"] == {"note_id": "N-001"}


def test_an_expected_error_passes_and_reports_its_code(make_env) -> None:
    result = run_tool_case(make_env(), case("get_note", {"note_id": "N-999"}, {"ok": False, "error_code": "NOT_FOUND", "error_details": {"id": "N-999"}}))
    assert result.passed and result.outcome == "NOT_FOUND"


def test_a_case_whose_lookup_finds_nothing_is_skipped_not_failed(make_env) -> None:
    result = run_tool_case(make_env(), case("get_note", {"note_id": {"$sql": "SELECT id FROM notes WHERE title = 'no such note'"}}, {"ok": True}))
    assert (result.passed, result.skipped, result.status) == (True, True, "skipped")
    assert result.reason.startswith("no row for: SELECT id FROM notes") and result.outcome == ""
    assert str(result).startswith("get_note_case [get_note] skipped: no row for")


def test_wrong_expectations_are_reported_one_by_one(make_env) -> None:
    result = run_tool_case(
        make_env(),
        case("get_note", {"note_id": "N-002"}, {"ok": True, "data": {"note.status": "archived", "note.title": "Release checklist", "note.owner_id": "user_3"}}),
    )
    assert not result.passed and result.status == "failed" and len(result.problems) == 2
    assert all(problem.startswith("data.note.") for problem in result.problems)
    assert "FAILED" in str(result)

    wrong_outcome = run_tool_case(make_env(), case("get_note", {"note_id": "N-999"}, {"ok": True}))
    assert wrong_outcome.problems[0].startswith("expected ok=True, got ok=False NOT_FOUND")
    wrong_code = run_tool_case(make_env(), case("get_note", {"note_id": "N-999"}, {"ok": False, "error_code": "CONFLICT", "error_message_contains": "zebra"}))
    assert wrong_code.problems[0].startswith("expected error code CONFLICT") and "does not contain 'zebra'" in wrong_code.problems[1]


def test_malformed_cases_fail_before_anything_runs(make_env) -> None:
    env = make_env()
    result = run_tool_case(env, {"id": "typo", "tool": "get_note", "argumnets": {}, "expect": {"okay": True}})
    assert not result.passed
    assert result.problems == ["unknown key(s) in case: argumnets, expect.okay", "expect.ok is required"]
    with pytest.raises(EpisodeStateError):  # the environment was never even reset
        _ = env.status


def test_a_failing_setup_step_fails_the_case(make_env) -> None:
    result = run_tool_case(
        make_env(),
        case("delete_note", {"note_id": "N-002"}, {"ok": True}, setup=[{"tool": "update_note", "arguments": {"note_id": "N-999", "status": "archived"}}]),
    )
    assert not result.passed and result.problems[0].startswith("setup[0] update_note failed:")


def test_setup_steps_prepare_the_state_and_may_use_lookups(make_env) -> None:
    setup = [{"tool": "update_note", "arguments": {"note_id": {"$sql": "SELECT id FROM notes WHERE status = 'active' ORDER BY id LIMIT 1"}, "status": "archived"}}]
    result = run_tool_case(make_env(), case("delete_note", {"note_id": "N-001"}, {"ok": True, "data": {"deleted_id": "N-001"}, "unchanged": False}, setup=setup))
    assert result.passed, result.problems


def test_unexpected_and_missing_state_changes_are_caught(make_env) -> None:
    wrote = run_tool_case(make_env(), case("create_note", {"title": "Surprise"}, {"ok": True, "unchanged": True}))
    assert not wrote.passed and wrote.problems[0].startswith("state changed although it must not")
    idle = run_tool_case(make_env(), case("update_note", {"note_id": "N-002", "title": "Release checklist"}, {"ok": True, "unchanged": False}))
    assert not idle.passed and idle.problems == ["state did not change although expect.unchanged is false"]
    # By default an error must leave no trace - the fixture gym's tool that writes and then fails is rolled back.
    rolled_back = run_tool_case(make_env(), case("partial_write_then_fail", {}, {"ok": False}))
    assert rolled_back.passed, rolled_back.problems


def test_state_checks_run_read_only_sql_after_the_call(make_env) -> None:
    good = [{"sql": "SELECT COUNT(*) AS n FROM notes WHERE owner_id = :principal_id AND title = 'Fresh'", "expect": {"values": {"n": 1}}}]
    assert run_tool_case(make_env(), case("create_note", {"title": "Fresh"}, {"ok": True, "state": good})).passed
    wrong = [{"sql": "SELECT COUNT(*) AS n FROM notes", "expect": {"values": {"n": 99}}}]
    failed = run_tool_case(make_env(), case("create_note", {"title": "Fresh"}, {"ok": True, "state": wrong}))
    assert not failed.passed and failed.problems[0].startswith("state[0] ")
    writing = [{"sql": "DELETE FROM notes", "expect": {"values": {"n": 0}}}]
    refused = run_tool_case(make_env(), case("create_note", {"title": "Fresh"}, {"ok": True, "state": writing}))
    assert not refused.passed and refused.problems[0].startswith("state[0] could not be evaluated: SqlGuardError")


def test_a_case_can_act_as_another_user_and_under_a_policy(make_env) -> None:
    viewer = run_tool_case(make_env(), case("create_note", {"title": "No"}, {"ok": False, "error_code": "PERMISSION_DENIED"}, principal={"user_ref": "users:user_2"}))
    assert viewer.passed and viewer.outcome == "PERMISSION_DENIED"
    read_only = run_tool_case(make_env(), case("create_note", {"title": "No"}, {"ok": False, "error_code": "WRITE_DISABLED"}, policy={"allow_writes": False}))
    assert read_only.passed


def test_a_crashing_case_is_a_failing_case(make_env) -> None:
    result = run_tool_case(make_env(), case("get_note", {"note_id": "N-001"}, {"ok": True}, principal={"user_ref": "users:nobody"}))
    assert not result.passed and result.problems[0].startswith("case crashed: ")


# --------------------------------------------------------------------------- a whole suite
def test_the_fixture_gyms_own_cases_all_pass(faulty_package: GymPackage, shared_manager: EnvManager) -> None:
    seen: list[tuple[int, int, str]] = []
    deleted: list[str] = []

    def cleanup(instance: Environment) -> None:
        deleted.append(instance.instance_id)
        shared_manager.delete(instance.instance_id)

    report = run_tool_suite(
        faulty_package,
        lambda: shared_manager.create("faulty", kind="test"),
        seed_id="default",
        cleanup=cleanup,
        progress=lambda index, total, result: seen.append((index, total, result.status)),
    )
    assert report.ok and (report.passed, report.failed, report.skipped) == (49, 0, 0)
    assert [entry[0] for entry in seen] == list(range(1, 50)) and {entry[1] for entry in seen} == {49} and {entry[2] for entry in seen} == {"passed"}
    assert len(deleted) == 49 and len(set(deleted)) == 49  # every case ran on its own instance, and none is left behind
    assert not [info for info in shared_manager.list_instances() if info.instance_id in deleted]

    data = report.to_dict()
    assert data["gym_id"] == "faulty" and data["seed_id"] == "default" and data["ok"] is True and data["error"] is None
    assert data["totals"] == {"cases": 49, "passed": 49, "failed": 0, "skipped": 0, "tools": 15, "tools_passed": 15, "tools_failed": 0, "tools_untested": 0}
    assert [entry["tool"] for entry in data["tools"]] == sorted(entry["tool"] for entry in data["tools"])
    assert next(entry for entry in data["tools"] if entry["tool"] == "update_note") == {"tool": "update_note", "passed": 10, "failed": 0, "skipped": 0, "status": "passed"}
    assert len(data["cases"]) == 49 and "cases" not in report.to_dict(cases=False)


def test_a_suite_can_be_limited_to_tools_or_cases(faulty_package: GymPackage, shared_manager: EnvManager) -> None:
    def run(**kwargs: Any) -> SuiteReport:
        return run_tool_suite(faulty_package, lambda: shared_manager.create("faulty", kind="test"), cleanup=lambda instance: shared_manager.delete(instance.instance_id), **kwargs)

    by_tool = run(tools={"get_note", "delete_note"})
    assert {result.tool for result in by_tool.results} == {"get_note", "delete_note"} and len(by_tool.results) == 9
    by_id = run(only={"get_note_ok", "create_note_ok"})
    assert [result.case_id for result in by_id.results] == ["get_note_ok", "create_note_ok"]
    both = run(tools={"get_note"}, only={"get_note_ok", "create_note_ok"})
    assert [result.case_id for result in both.results] == ["get_note_ok"]
    nothing = run(tools={"no_such_tool"})
    assert nothing.results == [] and nothing.ok and nothing.to_dict()["totals"]["cases"] == 0

    assert [item["id"] for item in select_cases(faulty_package, only={"get_note_ok"})] == ["get_note_ok"]
    assert len(select_cases(faulty_package)) == 49 and len(select_cases(faulty_package, tools={"list_notes"})) == 7
    listed = run_tool_cases(faulty_package, lambda: shared_manager.create("faulty", kind="test"), cleanup=lambda instance: shared_manager.delete(instance.instance_id), only={"get_note_ok"})
    assert [result.case_id for result in listed] == ["get_note_ok"] and listed[0].passed


def test_cases_written_with_lookups_run_on_every_seed_database(portable: tuple[GymPackage, EnvManager]) -> None:
    package, manager = portable
    default = suite(package, manager, seed_id="default")
    assert (default.passed, default.failed, default.skipped) == (4, 0, 0)
    assert next(result for result in default.results if result.case_id == "delete_an_archived_note").arguments == {"note_id": "N-003"}

    small = suite(package, manager, seed_id="small", initial_state=InitialStateRef(type="seed_database", seed_id="small"))
    assert small.ok and (small.passed, small.failed, small.skipped) == (3, 0, 1)
    by_id = {result.case_id: result for result in small.results}
    assert by_id["get_first_active_note"].arguments == {"note_id": "S-001"}  # found in *this* database
    assert by_id["delete_an_archived_note"].skipped and "status = 'archived'" in by_id["delete_an_archived_note"].reason
    summary = {entry["tool"]: entry["status"] for entry in small.by_tool()}
    assert summary == {"delete_note": "skipped", "get_note": "passed", "list_notes": "passed"}
    totals = small.to_dict(cases=False)["totals"]
    assert (totals["tools"], totals["tools_passed"], totals["tools_untested"]) == (3, 2, 1)
    assert manager.list_instances() == []


def test_cases_that_name_rows_of_one_database_fail_honestly_on_another(tmp_path: Path) -> None:
    gym = copy_gym(FAULTY_DIR, tmp_path / "gym")
    cases = [item for item in read_json(gym / "tests" / "tool_cases.json")["cases"] if item["id"] in ("get_note_ok", "get_note_not_found")]
    write_json(gym / "tests" / "tool_cases.json", {"cases": cases})
    package = load(gym)
    registry = GymRegistry(None, None)
    registry.add(package)
    manager = EnvManager(tmp_path / "data", registry)
    seed_file = tmp_path / "small.sql"
    seed_file.write_text(SMALL_TEAM, encoding="utf-8")
    manager.seeds.add(package, seed_file, seed_id="small")

    report = suite(package, manager, seed_id="small", initial_state=InitialStateRef(type="seed_database", seed_id="small"))
    assert not report.ok and (report.passed, report.failed, report.skipped) == (1, 1, 0)
    failed = next(result for result in report.results if not result.passed)
    assert failed.case_id == "get_note_ok" and failed.outcome == "NOT_FOUND"  # N-002 does not exist in this database
    assert report.by_tool() == [{"tool": "get_note", "passed": 1, "failed": 1, "skipped": 0, "status": "failed"}]


def test_a_tool_counts_as_failed_as_soon_as_one_of_its_cases_fails() -> None:
    report = SuiteReport(gym_id="g", gym_version="1", seed_id=None)
    report.results = [
        CaseResult("a", "alpha", True),
        CaseResult("b", "alpha", False, ["boom"]),
        CaseResult("c", "alpha", True, skipped=True, reason="no row"),
        CaseResult("d", "beta", True, skipped=True, reason="no row"),
        CaseResult("e", "gamma", True),
    ]
    assert {entry["tool"]: entry["status"] for entry in report.by_tool()} == {"alpha": "failed", "beta": "skipped", "gamma": "passed"}
    assert (report.passed, report.failed, report.skipped, report.ok) == (2, 1, 2, False)
    report.results = [result for result in report.results if result.passed]
    assert report.ok
    report.error = "the database could not be built"
    assert not report.ok and report.to_dict()["error"] == "the database could not be built"


# --------------------------------------------------------------------------- cheap change detection
def test_table_hashes_add_up_to_the_state_hash_semantics(env: Environment) -> None:
    hashes = table_hashes(env.db)
    assert set(hashes) >= {"users", "notes", "note_log"} and all(len(value) == 64 for value in hashes.values())
    assert table_hashes(env.db, only={"notes"}) == {"notes": hashes["notes"]}
    env.db.execute("UPDATE notes SET title = 'changed' WHERE id = 'N-001'")
    after = table_hashes(env.db)
    assert after["notes"] != hashes["notes"] and after["users"] == hashes["users"] and after["note_log"] == hashes["note_log"]


def test_the_change_tracker_knows_which_tables_were_written(env: Environment) -> None:
    before = table_hashes(env.db)
    whole = state_hash(env.db)
    tracker = ChangeTracker(env.db)
    assert tracker.supported and tracker.touched() == set() and tracker.changed(before) is False
    assert state_hash(env.db) == whole  # installing the tracker is invisible to the logical state

    env.db.query("SELECT * FROM notes")
    assert tracker.touched() == set()
    env.db.execute("UPDATE notes SET title = title WHERE id = 'N-001'")  # a write that changes nothing
    assert tracker.touched() == {"notes"} and tracker.changed(before) is False
    env.db.execute("INSERT INTO note_log (note_id, actor_id, action, at) VALUES ('N-001', 'user_1', 'viewed', 't')")
    assert tracker.touched() == {"notes", "note_log"} and tracker.changed(before) is True


def test_the_change_tracker_forgets_rolled_back_writes(env: Environment) -> None:
    before = table_hashes(env.db)
    tracker = ChangeTracker(env.db)
    with pytest.raises(RuntimeError):
        with env.db.transaction():
            env.db.execute("DELETE FROM note_log")
            raise RuntimeError("undo")
    assert tracker.touched() == set() and tracker.changed(before) is False


def test_a_tracker_whose_connection_was_replaced_compares_everything(env: Environment) -> None:
    """A sandboxed gym closes the connection and brings back a new database file: the notes cannot be trusted."""
    before = table_hashes(env.db)
    tracker = ChangeTracker(env.db)
    env.release()  # what a sandboxed environment does before it hands the database to a container
    assert tracker.changed(before, env.db) is False  # nothing changed, and nothing crashed on the closed connection
    env.db.execute("UPDATE notes SET title = 'written by another connection' WHERE id = 'N-001'")
    assert tracker.changed(before, env.db) is True
    assert tracker.touched() is None  # asked directly, the tracker admits it cannot tell


def test_the_change_tracker_leaves_nothing_in_the_database_file(env: Environment, make_env) -> None:
    ChangeTracker(env.db)
    names = [row["name"] for row in env.db.query("SELECT name FROM sqlite_master")]
    assert not [name for name in names if "touch" in name]
    other = make_env()
    other.reset()
    assert state_hash(other.db) == state_hash(env.db)
