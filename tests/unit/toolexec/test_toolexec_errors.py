"""What happens after dispatch: error normalisation, sanitising, rollback, output checks (spec §4.3)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from rlgym_core import STANDARD_ERROR_CODES, ErrorCode
from rlgym_sdk import ToolError
from rlgym_toolexec import INTERNAL_ERROR_MESSAGE, render
from toolexec_support import adhoc_executor, tool_def

LEAKS = ["secret", "/etc/passwd", "RuntimeError", "Traceback", "tools/__init__", "line ", "sqlite", "OperationalError", "ReadOnlyDatabaseError"]


def log_count(db) -> int:
    return db.scalar("SELECT COUNT(*) FROM note_log")


def assert_sanitised_internal_error(outcome) -> None:
    assert outcome.status == "error" and outcome.error_code == "INTERNAL_ERROR"
    assert outcome.wire == {"ok": False, "error": {"code": "INTERNAL_ERROR", "message": INTERNAL_ERROR_MESSAGE, "details": {}}}
    assert outcome.text == render(outcome.wire)
    for leak in LEAKS:
        assert leak not in outcome.text
    assert outcome.shaping_kind == "tool_error"
    assert outcome.wrote is False


# --------------------------------------------------------------------------- expected failures (ToolError)
def test_not_found_from_a_tool_is_passed_through(call, fingerprint):
    before = fingerprint()
    outcome = call("get_note", {"note_id": "N-999"})
    assert outcome.wire == {
        "ok": False,
        "error": {"code": "NOT_FOUND", "message": "Note 'N-999' was not found.", "details": {"entity": "Note", "id": "N-999"}},
    }
    assert outcome.status == "error" and outcome.error_code == "NOT_FOUND"
    assert outcome.shaping_kind == "tool_error" and outcome.gym_bugs == [] and outcome.wrote is False
    assert fingerprint() == before


def test_invalid_transition_carries_actionable_details(call):
    outcome = call("update_note", {"note_id": "N-004", "status": "archived"})  # draft → archived is not allowed
    error = outcome.wire["error"]
    assert error["code"] == "INVALID_TRANSITION"
    assert error["message"] == "Cannot move note N-004 from draft to archived (allowed from draft: active)."
    assert error["details"] == {"note_id": "N-004", "current_status": "draft", "requested_status": "archived", "allowed": ["active"]}
    assert outcome.shaping_kind == "tool_error"


def test_conflict_from_a_tool(call):
    outcome = call("update_note", {"note_id": "N-003", "title": "New title"})  # N-003 is archived
    assert outcome.error_code == "CONFLICT"
    assert outcome.wire["error"]["details"] == {"note_id": "N-003", "current_status": "archived"}


def test_validation_error_raised_by_the_tool_counts_as_invalid_arguments(call):
    outcome = call("create_note", {"title": "   "})  # passes the schema, fails the tool's own check
    assert outcome.wire == {
        "ok": False,
        "error": {"code": "VALIDATION_ERROR", "message": "title must not be blank.", "details": {"field": "title"}},
    }
    assert outcome.shaping_kind == "invalid_args"


@pytest.mark.parametrize(
    ("code", "shaping"),
    [
        (ErrorCode.VALIDATION_ERROR, "invalid_args"),
        (ErrorCode.NOT_FOUND, "tool_error"),
        (ErrorCode.PERMISSION_DENIED, "forbidden_action"),
        (ErrorCode.INVALID_TRANSITION, "tool_error"),
        (ErrorCode.CONFLICT, "tool_error"),
        (ErrorCode.LIMIT_EXCEEDED, "tool_error"),
        (ErrorCode.WRITE_DISABLED, "forbidden_action"),
        (ErrorCode.INTERNAL_ERROR, "tool_error"),
    ],
)
def test_every_standard_code_is_normalised_and_classified(db, make_ctx, code, shaping):
    def failing(ctx):
        raise ToolError(code, "Specific message.", {"why": "because"})

    outcome = adhoc_executor([tool_def("failing")], {"failing": failing}).execute("failing", {}, make_ctx())
    assert outcome.wire == {"ok": False, "error": {"code": code.value, "message": "Specific message.", "details": {"why": "because"}}}
    assert outcome.error_code == code.value and outcome.status == "error"
    assert outcome.shaping_kind == shaping
    assert outcome.gym_bugs == []
    assert outcome.result.ok is False and outcome.result.error.code == code.value


def test_non_standard_error_code_is_passed_through_but_recorded_as_a_gym_bug(call):
    outcome = call("bad_error_code")
    assert outcome.wire == {
        "ok": False,
        "error": {"code": "TEAPOT", "message": "I am a teapot.", "details": {"hint": "TEAPOT is not a standard error code"}},
    }
    assert "TEAPOT" not in STANDARD_ERROR_CODES
    assert outcome.gym_bugs == ["bad_error_code: non-standard error code 'TEAPOT'"]
    assert outcome.shaping_kind == "tool_error"


def test_error_details_are_made_json_safe(db, make_ctx):
    def failing(ctx):
        raise ToolError("CONFLICT", "Busy.", {"since": datetime(2026, 3, 1, 12, 0, tzinfo=UTC), "holders": {"b", "a"}, "raw": b"\x01"})

    outcome = adhoc_executor([tool_def("failing")], {"failing": failing}).execute("failing", {}, make_ctx())
    assert outcome.wire["error"]["details"] == {"since": "2026-03-01T12:00:00Z", "holders": ["a", "b"], "raw": {"$bytes": "01"}}
    assert json.loads(outcome.text) == outcome.wire


def test_events_logged_before_an_expected_failure_are_still_reported(db, make_ctx):
    def failing(ctx):
        ctx.log("attempted", target="N-001")
        raise ToolError("CONFLICT", "Busy.")

    outcome = adhoc_executor([tool_def("failing")], {"failing": failing}).execute("failing", {}, make_ctx(step_index=2))
    assert outcome.events == [{"event": "attempted", "target": "N-001", "at": "2026-03-01T12:02:00Z", "actor": "user_1"}]


# --------------------------------------------------------------------------- rollback of partial writes
def test_writes_made_before_an_expected_failure_are_rolled_back(call, db, fingerprint):
    before = fingerprint()
    outcome = call("partial_write_then_fail")
    assert outcome.wire == {
        "ok": False,
        "error": {
            "code": "CONFLICT",
            "message": "The operation failed after a row was written; nothing may be kept.",
            "details": {"written_id": "N-021"},
        },
    }
    assert db.get("notes", "N-021") is None
    assert db.scalar("SELECT COUNT(*) FROM notes") == 20 and log_count(db) == 6
    assert fingerprint() == before
    assert outcome.wrote is False


def test_id_sequences_are_rolled_back_with_the_failed_call(call, db):
    assert call("partial_write_then_fail").wire["error"]["details"] == {"written_id": "N-021"}
    assert call("partial_write_then_fail").wire["error"]["details"] == {"written_id": "N-021"}
    created = call("create_note", {"title": "Real note"})
    assert created.wire["data"]["note"]["id"] == "N-021"
    assert db.scalar("SELECT value FROM _rlgym_sequences WHERE name = 'notes'") == 21


def test_audit_events_of_a_rolled_back_call_stay_on_the_trajectory(call, db):
    """The log row is gone with the transaction, but the event list still documents what was attempted."""
    outcome = call("partial_write_then_fail")
    assert [event["action"] for event in outcome.events] == ["created"]
    assert log_count(db) == 6


def test_writes_made_before_a_crash_are_rolled_back(call, db, fingerprint):
    before = fingerprint()
    outcome = call("crash", {"write_first": True})
    assert_sanitised_internal_error(outcome)
    assert db.scalar("SELECT COUNT(*) FROM notes") == 20
    assert db.scalar("SELECT COUNT(*) FROM notes WHERE title = 'Written before the crash'") == 0
    assert fingerprint() == before


def test_a_failed_call_does_not_disturb_earlier_or_later_successful_calls(call, db):
    assert call("create_note", {"title": "Before"}).wire["data"]["note"]["id"] == "N-021"
    assert call("crash", {"write_first": True}).error_code == "INTERNAL_ERROR"
    assert call("partial_write_then_fail").error_code == "CONFLICT"
    assert call("create_note", {"title": "After"}).wire["data"]["note"]["id"] == "N-022"
    assert [row["title"] for row in db.query("SELECT title FROM notes WHERE id > 'N-020' ORDER BY id")] == ["Before", "After"]


def test_successful_write_is_committed(call, state_path):
    import sqlite3

    assert call("create_note", {"title": "Committed"}).status == "ok"
    other = sqlite3.connect(state_path)
    try:
        assert other.execute("SELECT COUNT(*) FROM notes WHERE title = 'Committed'").fetchone()[0] == 1
    finally:
        other.close()


# --------------------------------------------------------------------------- unexpected exceptions
def test_crash_becomes_a_sanitised_internal_error(call, fingerprint):
    before = fingerprint()
    outcome = call("crash")
    assert_sanitised_internal_error(outcome)
    assert fingerprint() == before


def test_crash_details_are_kept_for_the_operator_as_a_gym_bug(call):
    outcome = call("crash")
    assert outcome.gym_bugs == ["crash: unhandled RuntimeError: secret internal detail /etc/passwd"]
    # ... but never in anything the model sees:
    assert "secret" not in outcome.text and "secret" not in json.dumps(outcome.wire)
    assert outcome.result.error.details == {}


def test_crash_is_logged_with_its_traceback(call, caplog):
    with caplog.at_level("ERROR", logger="rlgym.toolexec"):
        call("crash")
    records = [record for record in caplog.records if record.name == "rlgym.toolexec"]
    assert len(records) == 1 and records[0].getMessage() == "tool crash crashed"
    assert records[0].exc_info is not None and records[0].exc_info[0] is RuntimeError


@pytest.mark.parametrize(
    "error",
    [
        ValueError("bad value with secret token sk-live-123"),
        KeyError("missing_column"),
        ZeroDivisionError("division by zero"),
        AssertionError("invariant broken at /srv/app/gym.py:42"),
        TypeError("unsupported operand"),
        LookupError(),
        OSError(13, "Permission denied: /var/lib/secret"),
    ],
    ids=lambda error: type(error).__name__,
)
def test_any_exception_type_is_sanitised(db, make_ctx, error):
    def failing(ctx):
        raise error

    outcome = adhoc_executor([tool_def("failing")], {"failing": failing}).execute("failing", {}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert outcome.gym_bugs == [f"failing: unhandled {type(error).__name__}: {error}"]


def test_wrong_function_signature_is_a_gym_bug_not_a_model_error(db, make_ctx):
    """The schema accepts ``title`` but the implementation does not take it."""
    executor = adhoc_executor([tool_def("mismatch", properties={"title": {"type": "string"}})], {"mismatch": lambda ctx: {}})
    outcome = executor.execute("mismatch", {"title": "x"}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert len(outcome.gym_bugs) == 1 and outcome.gym_bugs[0].startswith("mismatch: unhandled TypeError:")


def test_database_errors_inside_a_tool_are_sanitised(db, make_ctx, fingerprint):
    def failing(ctx):
        ctx.db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "kept?", "at": "t"})
        ctx.db.insert("notes", {"id": "N-001", "title": "duplicate primary key"})
        return {}

    before = fingerprint()
    outcome = adhoc_executor([tool_def("failing")], {"failing": failing}).execute("failing", {}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert outcome.gym_bugs[0].startswith("failing: unhandled IntegrityError:")
    assert fingerprint() == before


def test_internal_error_message_tells_the_model_it_is_not_its_fault():
    assert INTERNAL_ERROR_MESSAGE == "The tool failed unexpectedly. This is an environment-side error, not a problem with your arguments."


# --------------------------------------------------------------------------- read-only tools cannot write
@pytest.mark.parametrize(("via", "exception"), [("sdk", "ReadOnlyDatabaseError"), ("raw", "OperationalError")])
def test_tool_declared_read_only_cannot_write(call, db, fingerprint, via, exception):
    before = fingerprint()
    outcome = call("read_only_violation", {"via": via})
    assert_sanitised_internal_error(outcome)
    assert len(outcome.gym_bugs) == 1
    assert outcome.gym_bugs[0].startswith(f"read_only_violation: unhandled {exception}:")
    assert db.scalar("SELECT COUNT(*) FROM note_log WHERE action = 'sneaky_write'") == 0
    assert fingerprint() == before


def test_database_is_writable_again_after_a_read_only_tool(call, db):
    assert call("get_note", {"note_id": "N-001"}).status == "ok"
    assert call("read_only_violation", {"via": "raw"}).error_code == "INTERNAL_ERROR"
    assert db.read_only is False
    assert call("create_note", {"title": "Still writable"}).status == "ok"
    assert db.scalar("SELECT COUNT(*) FROM notes") == 21


def test_read_only_tool_may_not_consume_ids_either(db, make_ctx, fingerprint):
    """Even bookkeeping writes (id sequences) are refused while a read-only tool runs."""
    executor = adhoc_executor([tool_def("peek", read_only=True)], {"peek": lambda ctx: {"id": ctx.ids.next("notes", prefix="N-", width=3)}})
    before = fingerprint()
    outcome = executor.execute("peek", {}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert fingerprint() == before


# --------------------------------------------------------------------------- return values
def test_non_dict_return_is_wrapped_and_recorded_as_a_gym_bug(call):
    outcome = call("non_dict_return")
    assert outcome.status == "ok"
    assert outcome.wire == {"ok": True, "data": {"value": [1, 2, 3]}}
    assert outcome.gym_bugs == ["non_dict_return: returned list, expected a dict"]


@pytest.mark.parametrize(
    ("returned", "type_name", "wire_value"),
    [(None, "NoneType", None), ("done", "str", "done"), (42, "int", 42), (True, "bool", True), ((1, "a"), "tuple", [1, "a"]), ([], "list", [])],
    ids=["none", "str", "int", "bool", "tuple", "empty-list"],
)
def test_other_non_dict_returns(db, make_ctx, returned, type_name, wire_value):
    outcome = adhoc_executor([tool_def("odd")], {"odd": lambda ctx: returned}).execute("odd", {}, make_ctx())
    assert outcome.wire == {"ok": True, "data": {"value": wire_value}}
    assert outcome.gym_bugs == [f"odd: returned {type_name}, expected a dict"]
    assert outcome.status == "ok"


def test_non_dict_return_is_flagged_even_outside_validation_mode(call):
    assert call("non_dict_return", validate_outputs=False).gym_bugs != []
    assert call("non_dict_return", validate_outputs=True).gym_bugs[0] == "non_dict_return: returned list, expected a dict"


@pytest.mark.parametrize(
    ("kind", "value"),
    [("datetime", "2026-03-01T12:04:00Z"), ("bytes", {"$bytes": "00ff"}), ("set", ["a", "b"])],
)
def test_values_json_cannot_express_are_converted(call, db, kind, value):
    outcome = call("odd_return", {"kind": kind}, step_index=4)
    assert outcome.status == "ok" and outcome.gym_bugs == []
    assert outcome.wire == {"ok": True, "data": {"kind": kind, "value": value}}
    assert json.loads(outcome.text) == outcome.wire
    assert log_count(db) == 7  # the tool's own write is kept


def test_meta_that_is_not_a_dict_is_dropped(call):
    outcome = call("odd_return", {"kind": "meta_not_dict"})
    assert outcome.wire == {"ok": True, "data": {"kind": "meta_not_dict", "value": 1}}
    assert outcome.result.meta is None


def test_extra_meta_fields_are_kept(db, make_ctx):
    def tool(ctx):
        return {"rows": [], "_meta": {"page": 1, "page_size": 5, "total": 0, "has_more": False, "cursor": "abc", "took_ms": 3}}

    outcome = adhoc_executor([tool_def("with_meta")], {"with_meta": tool}).execute("with_meta", {}, make_ctx())
    assert outcome.wire == {
        "ok": True,
        "data": {"rows": []},
        "meta": {"page": 1, "page_size": 5, "total": 0, "has_more": False, "truncated": False, "cursor": "abc", "took_ms": 3},
    }


def test_empty_meta_is_omitted(db, make_ctx):
    outcome = adhoc_executor([tool_def("t")], {"t": lambda ctx: {"a": 1, "_meta": {}}}).execute("t", {}, make_ctx())
    assert outcome.wire == {"ok": True, "data": {"a": 1}}


def test_return_value_of_the_tool_is_not_mutated(db, make_ctx):
    returned = {"rows": [1], "_meta": {"page": 1, "page_size": 1, "total": 1}}
    adhoc_executor([tool_def("t")], {"t": lambda ctx: returned}).execute("t", {}, make_ctx())
    assert returned == {"rows": [1], "_meta": {"page": 1, "page_size": 1, "total": 1}}


# --------------------------------------------------------------------------- return values that cannot be put on the wire
@pytest.mark.parametrize(("kind", "exception"), [("bad_meta", "ValidationError"), ("tuple_keys", "TypeError"), ("circular", "ValueError")])
def test_unserialisable_return_value_is_a_sanitised_failure_with_rollback(call, db, fingerprint, kind, exception):
    """Regression: these used to escape ``execute()`` as raw exceptions *after* the tool's write was committed."""
    before = fingerprint()
    outcome = call("odd_return", {"kind": kind})
    assert_sanitised_internal_error(outcome)
    assert len(outcome.gym_bugs) == 1 and outcome.gym_bugs[0].startswith(f"odd_return: unhandled {exception}")
    assert log_count(db) == 6, "the log row written before the bad return must be rolled back"
    assert fingerprint() == before
    assert [event["action"] for event in outcome.events] == ["odd_return"]


def test_unserialisable_return_from_a_read_only_tool(db, make_ctx):
    executor = adhoc_executor([tool_def("t", read_only=True)], {"t": lambda ctx: {"value": {(1, 2): "tuple key"}}})
    outcome = executor.execute("t", {}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert db.read_only is False


def test_unserialisable_error_details_do_not_escape_the_executor(db, make_ctx, fingerprint):
    def failing(ctx):
        ctx.db.insert("note_log", {"note_id": "N-001", "actor_id": "user_1", "action": "lost", "at": "t"})
        raise ToolError("CONFLICT", "Busy.", {("tuple", "key"): 1})

    before = fingerprint()
    outcome = adhoc_executor([tool_def("failing")], {"failing": failing}).execute("failing", {}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert len(outcome.gym_bugs) == 1 and outcome.gym_bugs[0].startswith("failing: unhandled TypeError")
    assert fingerprint() == before


def test_executor_never_raises_for_a_broken_schema_reference(db, make_ctx):
    """A ``$ref`` that points nowhere is a gym bug; the model gets a structured error, not a crash."""
    tool = tool_def("dangling", properties={"priority": {"$ref": "#/definitions/DoesNotExist"}})
    executor = adhoc_executor([tool], {"dangling": lambda ctx, **kw: {"ran": True}})
    outcome = executor.execute("dangling", {"priority": "high"}, make_ctx())
    assert_sanitised_internal_error(outcome)
    assert len(outcome.gym_bugs) == 1 and outcome.gym_bugs[0].startswith("dangling: unhandled ")


# --------------------------------------------------------------------------- output schema (validation mode only)
def test_output_schema_is_not_checked_in_normal_runs(call):
    outcome = call("bad_output")
    assert outcome.status == "ok" and outcome.gym_bugs == []
    assert outcome.wire == {"ok": True, "data": {"count": "three", "unexpected": True}}


def test_output_schema_violations_are_gym_bugs_in_validation_mode(call):
    outcome = call("bad_output", validate_outputs=True)
    # The model still gets the tool's answer: schema problems are reported to the gym author, not the agent.
    assert outcome.status == "ok" and outcome.error_code is None
    assert outcome.wire == {"ok": True, "data": {"count": "three", "unexpected": True}}
    assert outcome.gym_bugs == [
        "bad_output: output does not match output_schema at (root): 'items' is a required property",
        "bad_output: output does not match output_schema at count: 'three' is not of type 'integer'",
    ]


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("list_notes", {}),
        ("list_notes", {"status": "archived", "page": 2, "page_size": 3}),
        ("get_note", {"note_id": "N-001"}),
        ("create_note", {"title": "Valid"}),
        ("update_note", {"note_id": "N-004", "status": "active"}),
        ("delete_note", {"note_id": "N-003"}),
        ("uses_rng_and_ids", {"save": True}),
        ("slow_query", {"rows": 100}),
        ("huge_output", {"items": 3}),
    ],
)
def test_well_behaved_tools_pass_validation_mode(call, name, arguments):
    outcome = call(name, arguments, validate_outputs=True)
    assert outcome.status == "ok" and outcome.gym_bugs == []


def test_output_is_validated_against_shared_definitions(call, db):
    db.execute("UPDATE notes SET status = 'draft' WHERE id = 'N-001'")
    db.connection.exec_driver_sql("PRAGMA ignore_check_constraints = ON")
    db.execute("UPDATE notes SET status = 'weird' WHERE id = 'N-002'")
    db.connection.commit()
    outcome = call("get_note", {"note_id": "N-002"}, validate_outputs=True)
    assert outcome.gym_bugs == ["get_note: output does not match output_schema at note/status: 'weird' is not one of ['draft', 'active', 'archived']"]


def test_errors_are_not_checked_against_the_output_schema(call):
    assert call("get_note", {"note_id": "N-999"}, validate_outputs=True).gym_bugs == []


def test_paginated_tool_must_return_page_meta_in_validation_mode(db, make_ctx):
    tool = tool_def("listing", read_only=True, paginated=True)
    implementations = {"listing": lambda ctx: {"rows": [], "_meta": {"page": 1}}}
    strict = adhoc_executor([tool], implementations, validate_outputs=True).execute("listing", {}, make_ctx())
    assert strict.gym_bugs == ["listing: declared paginated but returned no page/page_size/total in _meta"]
    assert strict.status == "ok"
    lenient = adhoc_executor([tool], implementations).execute("listing", {}, make_ctx())
    assert lenient.gym_bugs == []


def test_tool_without_output_schema_is_never_flagged(db, make_ctx):
    executor = adhoc_executor([tool_def("free")], {"free": lambda ctx: {"anything": [1, {"goes": True}]}}, validate_outputs=True)
    assert executor.execute("free", {}, make_ctx()).gym_bugs == []


# --------------------------------------------------------------------------- determinism helpers reach the tool
def test_tool_sees_frozen_time_seed_and_step(call):
    first = call("uses_rng_and_ids", {}, step_index=3, seed=11).wire["data"]
    assert first["now"] == "2026-03-01T12:03:00Z"
    assert (first["step_index"], first["seed"]) == (3, 11)
    assert (first["next_id"], first["next_int"], first["saved_note_id"]) == ("S-0001", 100, None)


def test_same_seed_and_step_give_the_same_values_on_identical_state(faulty_template, tmp_path, faulty_package):
    import shutil

    from rlgym_core import ActingPrincipal
    from rlgym_envruntime import resolve_principal
    from rlgym_envruntime.sqlite_backend import open_sqlite
    from rlgym_sdk import FrozenClock, ToolContext
    from rlgym_toolexec import ToolExecutor

    def run(name: str, seed: int, step: int) -> dict:
        path = tmp_path / name
        shutil.copyfile(faulty_template, path)
        handle = open_sqlite(path)
        try:
            manifest = faulty_package.manifest
            ctx = ToolContext(
                db=handle.db,
                clock=FrozenClock(manifest.environment.initial_time, 60, step),
                principal=resolve_principal(handle.db, manifest, ActingPrincipal(user_ref="users:user_1")),
                seed=seed,
                limits=manifest.limits,
            )
            executor = ToolExecutor(faulty_package.registry, faulty_package.load_implementations(), limits=manifest.limits)
            return executor.execute("uses_rng_and_ids", {}, ctx).wire["data"]
        finally:
            handle.close()

    base = run("a.sqlite", 5, 2)
    assert run("b.sqlite", 5, 2) == base
    other_seed = run("c.sqlite", 6, 2)
    assert {key for key in base if base[key] != other_seed[key]} == {"seed", "random", "randint", "lucky", "token"}
    other_step = run("d.sqlite", 5, 3)
    assert {key for key in base if base[key] != other_step[key]} == {"now", "step_index", "random", "randint", "lucky"}
