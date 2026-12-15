"""The data-driven tool engine: bindings → working tools on a real SQLite database."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from rlgym_envruntime.sqlite_backend import DbHandle
from rlgym_sdk import FrozenClock, Principal, ToolContext, ToolError
from rlgym_sdk.declarative import (
    BindingError,
    ToolSet,
    odata_filter_sql,
    plural,
    read_schema,
    singular,
    snake,
)
from rlgym_sdk.declarative.toolkit import Toolkit, format_moment

SCHEMA = """
CREATE TABLE users (user_id TEXT PRIMARY KEY, first_name TEXT, last_name TEXT, email TEXT UNIQUE, active BOOLEAN DEFAULT 1, role TEXT);
CREATE TABLE groups (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE group_members (member_id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL REFERENCES groups(id), user_id TEXT NOT NULL REFERENCES users(user_id), created_at TIMESTAMP);
CREATE TABLE incidents (
    incident_id TEXT PRIMARY KEY,
    number TEXT UNIQUE,
    short_description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    priority TEXT,
    caller_id TEXT REFERENCES users(user_id),
    assignment_group INTEGER REFERENCES groups(id),
    tags JSON,
    resolved BOOLEAN DEFAULT 0,
    opened_on DATE,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
CREATE TABLE notes (id TEXT PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES incidents(incident_id), body TEXT, position INTEGER);
INSERT INTO users VALUES
    ('USR001', 'Ada', 'Lovelace', 'ada@example.com', 1, 'admin'),
    ('USR002', 'Bob', 'Stone', 'bob@example.com', 1, 'agent'),
    ('USR003', 'Cy', 'Young', 'cy@example.com', 0, 'agent');
INSERT INTO groups VALUES (1, 'Service Desk'), (2, 'Network');
INSERT INTO group_members (group_id, user_id, created_at) VALUES (1, 'USR001', '2026-01-01 08:00:00'), (1, 'USR002', '2026-01-02 08:00:00');
INSERT INTO incidents VALUES
    ('INC-0001', 'INC0000001', 'Printer jam', 'new', 'low', 'USR002', 1, '["hardware","printer"]', 0, '2026-01-05', '2026-01-05 09:00:00', '2026-01-05 09:00:00'),
    ('INC-0002', 'INC0000002', 'VPN down', 'in_progress', 'high', 'USR001', 2, '["network"]', 0, '2026-01-10', '2026-01-10 10:30:00', '2026-01-11 08:00:00'),
    ('INC-0003', 'INC0000003', 'Password reset', 'resolved', 'low', 'USR002', 1, '[]', 1, '2026-02-01', '2026-02-01 12:00:00', '2026-02-02 12:00:00'),
    ('INC-0004', 'INC0000004', 'Laptop will not boot', 'new', 'critical', 'USR003', NULL, NULL, 0, '2026-02-10', '2026-02-10 07:15:00', '2026-02-10 07:15:00');
INSERT INTO notes VALUES ('N1', 'INC-0001', 'first', 1), ('N2', 'INC-0001', 'second', 2), ('N3', 'INC-0002', 'only', 1);
"""


def tool(name: str, required: tuple[str, ...] = (), paginated: bool = False, **properties: Any) -> dict[str, Any]:
    return {
        "name": name,
        "description": f"Test tool {name} used by the engine tests.",
        "paginated": paginated,
        "input_schema": {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False},
    }


S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}  # noqa: E741
A = {"type": "array", "items": {"type": "string"}}

DEFINITIONS = [
    tool("get_user", ("user_id",), user_id=S),
    tool("get_user_using_email", ("email",), email=S),
    tool("get_user_using_name", ("first_name", "last_name"), first_name=S, last_name=S),
    tool("list_users", role=S, active=B, limit=I, offset=I, order_by=S, order_direction={"type": "string", "enum": ["asc", "desc"]}),
    tool("find_incident_by_number", ("number",), number=S),
    tool("get_incident", ("incident_id",), incident_id=S, expand=S),
    tool(
        "list_incidents",
        paginated=True,
        status=S, priority=A, caller_id=S, assignment_group_id=I, resolved=B, created_after=S, created_before=S,
        short_description_like=S, q=S, tag=S, page=I, page_size=I, sort_by=S,
    ),
    tool("create_incident", ("short_description", "caller_id"), short_description=S, caller_id=S, priority=S, assignment_group=I, tags=A, resolved=B, notes={"type": "array", "items": {"type": "object"}}),
    tool("update_incident", incident_id=S, number=S, short_description=S, status=S, priority=S, tags=A),
    tool("resolve_incident", ("incident_id",), incident_id=S, note=S),
    tool("delete_incident", ("incident_id",), incident_id=S),
    tool("add_group_member", ("group_id", "user_id"), group_id=I, user_id=S),
    tool("remove_group_members", group_id=I, user_id=S, member_id=I),
    tool("count_incidents_by_priority", priority_list=A),
    tool("count_open", status=S),
    tool("odata_incidents", filter=S, orderby=S, top=I, skip=I, select=S, expand=S, count=B),
    tool("my_incidents"),
    tool("escalate", ("incident_id",), incident_id=S),
]

BINDINGS = {
    "tables": {
        "incidents": {"auto": {"number": {"prefix": "INC", "width": 7}}, "search": ["short_description", "number"]},
        "notes": {"order": "position"},
    },
    "tools": {
        "get_user": {"op": "get", "table": "users"},
        "get_user_using_email": {"op": "get", "table": "users"},
        "get_user_using_name": {"op": "get", "table": "users"},
        "list_users": {"op": "list", "table": "users"},
        "find_incident_by_number": {"op": "get", "table": "incidents"},
        "get_incident": {"op": "get", "table": "incidents", "include": {"notes": {"table": "notes", "fk": "incident_id"}, "caller": {"table": "users", "via": "caller_id", "on_request": True}}},
        "list_incidents": {"op": "list", "table": "incidents", "args": {"tag": {"column": "tags", "cmp": "json_contains"}}, "order": "created_at DESC"},
        "create_incident": {
            "op": "create", "table": "incidents", "defaults": {"status": "new", "opened_on": "$today"},
            "args": {"notes": {"children": {"table": "notes", "parent": "incident_id", "position": "position"}}},
        },
        "update_incident": {
            "op": "update", "table": "incidents", "key": ["incident_id", "number"],
            "transitions": {"status": {"new": ["in_progress", "resolved"], "in_progress": ["resolved"], "resolved": []}},
        },
        "resolve_incident": {"op": "action", "table": "incidents", "when": {"status": ["new", "in_progress"]}, "set": {"status": "resolved", "resolved": True}, "ignore": ["note"]},
        "delete_incident": {"op": "delete", "table": "incidents", "cascade": ["notes.incident_id"]},
        "add_group_member": {"op": "create", "table": "group_members", "unique": [["group_id", "user_id"]]},
        "remove_group_members": {"op": "delete", "table": "group_members", "match": "filters"},
        "count_incidents_by_priority": {"op": "aggregate", "table": "incidents", "group_by": ["priority"], "measure": "count"},
        "count_open": {"op": "count", "table": "incidents", "where": {"resolved": False}},
        "odata_incidents": {"op": "list", "table": "incidents", "odata": True, "result": "value"},
        "my_incidents": {"op": "list", "table": "incidents", "where": {"caller_id": "$principal.id"}},
    },
}


def escalate(tk: Toolkit, incident_id: str) -> dict[str, Any]:
    incident = tk.require("incidents", incident_id)
    updated = tk.update("incidents", incident_id, {"priority": "critical"})
    return {"incident": tk.out("incidents", updated), "was": incident["priority"], "open": tk.run({"op": "count", "table": "incidents", "where": {"resolved": False}})["count"]}


@pytest.fixture()
def toolset() -> ToolSet:
    return ToolSet({"tools": DEFINITIONS}, BINDINGS, {"escalate": escalate})


@pytest.fixture()
def ctx(tmp_path: Path, open_db: Callable[..., DbHandle]) -> ToolContext:
    path = tmp_path / "declarative.sqlite"
    raw = sqlite3.connect(path)
    raw.executescript(SCHEMA)
    raw.commit()
    raw.close()
    handle = open_db(path)
    principal = Principal(user_ref="users:USR002", table="users", user_id="USR002", role=None, permissions=frozenset({"*"}), record={"user_id": "USR002", "first_name": "Bob"})
    return ToolContext(db=handle.db, clock=FrozenClock(datetime(2026, 3, 1, 12, 0, tzinfo=UTC), 60, 3), principal=principal, seed=7)


@pytest.fixture()
def call(toolset: ToolSet, ctx: ToolContext) -> Callable[..., Any]:
    tools = toolset.callables()
    return lambda name, **arguments: tools[name](ctx, **arguments)


def error(call: Callable[..., Any], name: str, **arguments: Any) -> ToolError:
    with pytest.raises(ToolError) as caught:
        call(name, **arguments)
    return caught.value


# --------------------------------------------------------------------------- naming helpers
@pytest.mark.parametrize(("raw", "expected"), [("personId", "person_id"), ("$filter", "filter"), ("ID", "id"), ("HTTPCode", "http_code"), ("already_snake", "already_snake")])
def test_snake(raw: str, expected: str) -> None:
    assert snake(raw) == expected


@pytest.mark.parametrize(("name", "one"), [("order_items", "order_item"), ("companies", "company"), ("addresses", "address"), ("status", "status"), ("people", "person"), ("hr_case", "hr_case")])
def test_singular_and_plural(name: str, one: str) -> None:
    assert singular(name) == one
    assert singular(plural(one)) == one


# --------------------------------------------------------------------------- every binding fits
def test_all_bindings_fit_the_database(toolset: ToolSet, ctx: ToolContext) -> None:
    assert toolset.problems(ctx) == []
    lines = toolset.describe(ctx)
    assert lines["get_user"] == "get users: by user_id"
    assert lines["escalate"] == "handler escalate"
    assert "created_at>created_after" in lines["list_incidents"] and "assignment_group=assignment_group_id" in lines["list_incidents"]


def test_unmapped_parameter_is_a_binding_error(ctx: ToolContext) -> None:
    broken = ToolSet({"tools": [tool("list_users", shoe_size=I)]}, {"tools": {"list_users": {"op": "list", "table": "users"}}})
    assert broken.problems(ctx) == ["list_users: parameter 'shoe_size' matches no column of 'users' — map it under 'args' or list it under 'ignore'"]
    with pytest.raises(BindingError):
        broken.callables()["list_users"](ctx)


def test_missing_table_column_and_handler_are_reported(ctx: ToolContext) -> None:
    broken = ToolSet(
        {"tools": [tool("a"), tool("b", x=S), tool("c"), tool("d")]},
        {"tools": {"a": {"op": "list", "table": "nope"}, "b": {"op": "list", "table": "users", "args": {"x": "ghost"}}, "c": {"op": "handler"}}, "tables": {"gone": {}}},
    )
    problems = broken.problems(ctx)
    assert "a: table 'nope' does not exist in this database" in problems
    assert "b: args.x refers to column 'ghost', which table 'users' does not have" in problems
    assert "c: handler 'c' is not defined in tools/handlers.py" in problems
    assert "d: no binding in tools/bindings.json and no handler function" in problems
    assert "bindings.json → tables: 'gone' does not exist in this database" in problems


# --------------------------------------------------------------------------- get
def test_get_by_primary_key_and_other_columns(call: Callable[..., Any]) -> None:
    assert call("get_user", user_id="USR001")["user"]["email"] == "ada@example.com"
    assert call("get_user", user_id="USR003")["user"]["active"] is False
    assert call("get_user_using_email", email="ADA@Example.com")["user"]["user_id"] == "USR001"
    assert call("get_user_using_name", first_name="Bob", last_name="Stone")["user"]["user_id"] == "USR002"
    assert call("find_incident_by_number", number="INC0000002")["incident"]["incident_id"] == "INC-0002"


def test_get_missing_row_is_not_found(call: Callable[..., Any]) -> None:
    failure = error(call, "get_user", user_id="USR999")
    assert failure.code == "NOT_FOUND" and failure.details == {"entity": "user", "id": "USR999"}


def test_get_includes_children_and_optional_expansions(call: Callable[..., Any]) -> None:
    plain = call("get_incident", incident_id="INC-0001")["incident"]
    assert [note["body"] for note in plain["notes"]] == ["first", "second"] and "caller" not in plain
    assert plain["tags"] == ["hardware", "printer"] and plain["resolved"] is False
    expanded = call("get_incident", incident_id="INC-0001", expand="caller")["incident"]
    assert expanded["caller"]["first_name"] == "Bob"
    assert error(call, "get_incident", incident_id="INC-0001", expand="ghost").code == "VALIDATION_ERROR"


# --------------------------------------------------------------------------- list
def test_list_filters_ranges_search_and_json(call: Callable[..., Any]) -> None:
    ids = lambda **arguments: [row["incident_id"] for row in call("list_incidents", **arguments)["incidents"]]  # noqa: E731
    assert ids() == ["INC-0004", "INC-0003", "INC-0002", "INC-0001"]
    assert ids(status="new") == ["INC-0004", "INC-0001"]
    assert ids(priority=["low", "critical"]) == ["INC-0004", "INC-0003", "INC-0001"]
    assert ids(assignment_group_id=1) == ["INC-0003", "INC-0001"]
    assert ids(resolved=True) == ["INC-0003"]
    assert ids(created_after="2026-01-10T10:30:00Z") == ["INC-0004", "INC-0003"]
    assert ids(created_before="2026-01-10") == ["INC-0001"]
    assert ids(short_description_like="pass") == ["INC-0003"]
    assert ids(q="0000002") == ["INC-0002"]
    assert ids(tag="network") == ["INC-0002"]
    assert ids(sort_by="-priority") == ["INC-0001", "INC-0003", "INC-0002", "INC-0004"]
    assert ids(sort_by="status desc, number") == ["INC-0003", "INC-0001", "INC-0004", "INC-0002"]


def test_list_pagination_and_meta(call: Callable[..., Any]) -> None:
    first = call("list_incidents", page=1, page_size=3)
    assert len(first["incidents"]) == 3 and first["total"] == 4 and first["has_more"] is True
    assert first["_meta"] == {"page": 1, "page_size": 3, "total": 4, "has_more": True}
    second = call("list_incidents", page=2, page_size=3)
    assert [row["incident_id"] for row in second["incidents"]] == ["INC-0001"] and second["has_more"] is False
    users = call("list_users", limit=1, offset=1, order_by="first_name", order_direction="desc")
    assert [row["first_name"] for row in users["users"]] == ["Bob"] and users["total"] == 3 and "_meta" not in users
    assert [row["user_id"] for row in call("list_users", active=False)["users"]] == ["USR003"]


@pytest.mark.parametrize(
    "arguments",
    [{"page": 0}, {"page_size": 0}, {"page_size": 5000}, {"sort_by": "nope"}, {"created_after": "yesterday"}],
)
def test_list_rejects_bad_paging_sorting_and_dates(call: Callable[..., Any], arguments: dict[str, Any]) -> None:
    assert error(call, "list_incidents", **arguments).code == "VALIDATION_ERROR"


def test_fixed_where_uses_the_acting_user(call: Callable[..., Any]) -> None:
    assert [row["incident_id"] for row in call("my_incidents")["incidents"]] == ["INC-0001", "INC-0003"]
    assert call("count_open") == {"count": 3}
    assert call("count_open", status="new") == {"count": 2}


def test_aggregate_groups_and_filters(call: Callable[..., Any]) -> None:
    assert call("count_incidents_by_priority") == {
        "results": [{"priority": "critical", "count": 1}, {"priority": "high", "count": 1}, {"priority": "low", "count": 2}],
        "total": 4,
    }
    assert call("count_incidents_by_priority", priority_list=["low"]) == {"results": [{"priority": "low", "count": 2}], "total": 2}


# --------------------------------------------------------------------------- OData
def test_odata_filter_orderby_select_expand_and_count(call: Callable[..., Any]) -> None:
    def ids(**arguments: Any) -> list[str]:
        return [row["incident_id"] for row in call("odata_incidents", **arguments)["value"]]

    assert ids(filter="status eq 'new'") == ["INC-0001", "INC-0004"]
    assert ids(filter="status eq 'new' and priority ne 'low'") == ["INC-0004"]
    assert ids(filter="(priority eq 'high' or priority eq 'critical') and not resolved eq true") == ["INC-0002", "INC-0004"]
    assert ids(filter="contains(shortDescription,'down') or startswith(number,'INC0000001')") == ["INC-0001", "INC-0002"]
    assert ids(filter="createdAt ge 2026-02-01T00:00:00Z") == ["INC-0003", "INC-0004"]
    assert ids(filter="assignmentGroup eq null") == ["INC-0004"]
    assert ids(filter="priority in ('high','critical')", orderby="createdAt desc") == ["INC-0004", "INC-0002"]
    assert ids(filter="caller/firstName eq 'Ada'") == ["INC-0002"]
    assert ids(filter="tolower(status) eq 'resolved'") == ["INC-0003"]
    assert ids(top=2, skip=1) == ["INC-0002", "INC-0003"]
    selected = call("odata_incidents", select="incidentId,status", top=1, expand="caller")["value"][0]
    assert selected == {"incident_id": "INC-0001", "status": "new", "caller": selected["caller"]} and selected["caller"]["user_id"] == "USR002"
    for bad in ("status eq", "nope eq 1", "status === 'x'", "status eq 'new' and", "contains(status)"):
        assert error(call, "odata_incidents", filter=bad).code == "VALIDATION_ERROR", bad
    assert error(call, "odata_incidents", orderby="ghost").code == "VALIDATION_ERROR"


def test_odata_filter_sql_binds_values() -> None:
    import sqlalchemy

    engine = sqlalchemy.create_engine("sqlite://")
    with engine.connect() as connection:
        connection.exec_driver_sql("CREATE TABLE t (id INTEGER PRIMARY KEY, full_name TEXT)")
        from rlgym_sdk import GymDatabase

        table = read_schema(GymDatabase(connection)).tables["t"]
    sql, params = odata_filter_sql("fullName eq 'O''Brien; DROP TABLE t'", table)
    assert sql == '"t"."full_name" = :o0' and params == {"o0": "O'Brien; DROP TABLE t"}


# --------------------------------------------------------------------------- create
def test_create_fills_id_number_timestamps_and_children(call: Callable[..., Any], ctx: ToolContext) -> None:
    created = call("create_incident", short_description="Screen flickers", caller_id="USR001", priority="high", tags=["hardware"], resolved=False, notes=[{"body": "seen twice"}, {"body": "after update"}])["incident"]
    assert created["incident_id"] == "INC-0005" and created["number"] == "INC0000005"
    assert created["status"] == "new" and created["opened_on"] == "2026-03-01" and created["tags"] == ["hardware"]
    assert created["created_at"] == "2026-03-01 12:03:00" == created["updated_at"]
    assert ctx.db.query("SELECT body, position FROM notes WHERE incident_id = 'INC-0005' ORDER BY position") == [
        {"body": "seen twice", "position": 1},
        {"body": "after update", "position": 2},
    ]
    assert call("create_incident", short_description="Second", caller_id="USR001")["incident"]["incident_id"] == "INC-0006"


def test_create_checks_references_and_uniqueness(call: Callable[..., Any]) -> None:
    missing = error(call, "create_incident", short_description="x", caller_id="USR404")
    assert missing.code == "NOT_FOUND" and missing.details["field"] == "caller_id"
    member = call("add_group_member", group_id=2, user_id="USR003")["group_member"]
    assert member["member_id"] == 3 and member["created_at"] == "2026-03-01 12:03:00"
    duplicate = error(call, "add_group_member", group_id=1, user_id="USR001")
    assert duplicate.code == "CONFLICT" and duplicate.details["fields"] == ["group_id", "user_id"]
    assert error(call, "add_group_member", group_id=99, user_id="USR001").code == "NOT_FOUND"


# --------------------------------------------------------------------------- update / action
def test_update_by_either_key_with_transitions(call: Callable[..., Any]) -> None:
    updated = call("update_incident", number="INC0000001", status="in_progress", priority="high")["incident"]
    assert (updated["incident_id"], updated["status"], updated["priority"]) == ("INC-0001", "in_progress", "high")
    assert updated["updated_at"] == "2026-03-01 12:03:00" and updated["created_at"] == "2026-01-05 09:00:00"
    refused = error(call, "update_incident", incident_id="INC-0003", status="new")
    assert refused.code == "INVALID_TRANSITION" and refused.details["allowed"] == []
    assert error(call, "update_incident", status="resolved").code == "VALIDATION_ERROR"
    assert error(call, "update_incident", incident_id="INC-0001").code == "VALIDATION_ERROR"
    assert error(call, "update_incident", incident_id="INC-9999", priority="low").code == "NOT_FOUND"
    assert error(call, "update_incident", incident_id="INC-0002", number="INC0000001").code == "NOT_FOUND"


def test_action_checks_state_then_sets_fields(call: Callable[..., Any]) -> None:
    done = call("resolve_incident", incident_id="INC-0002", note="fixed")["incident"]
    assert done["status"] == "resolved" and done["resolved"] is True
    again = error(call, "resolve_incident", incident_id="INC-0002")
    assert again.code == "INVALID_TRANSITION" and again.details["current"] == "resolved"


# --------------------------------------------------------------------------- delete
def test_delete_by_key_cascades_and_by_filters(call: Callable[..., Any], ctx: ToolContext) -> None:
    assert call("delete_incident", incident_id="INC-0001") == {"deleted": True, "incident_id": "INC-0001"}
    assert ctx.db.scalar("SELECT COUNT(*) FROM notes WHERE incident_id = 'INC-0001'") == 0
    assert error(call, "delete_incident", incident_id="INC-0001").code == "NOT_FOUND"
    assert error(call, "remove_group_members").code == "VALIDATION_ERROR"
    assert call("remove_group_members", group_id=1) == {"deleted": 2, "ids": [1, 2]}
    assert error(call, "remove_group_members", group_id=1).code == "NOT_FOUND"


def test_delete_of_a_referenced_row_is_a_conflict(ctx: ToolContext) -> None:
    plain = ToolSet({"tools": [tool("delete_incident", ("incident_id",), incident_id=S)]}, {"tools": {"delete_incident": {"op": "delete", "table": "incidents"}}})
    with pytest.raises(ToolError) as caught:
        plain.callables()["delete_incident"](ctx, incident_id="INC-0001")
    assert caught.value.code == "CONFLICT"


# --------------------------------------------------------------------------- handlers & toolkit
def test_handler_uses_the_toolkit(call: Callable[..., Any]) -> None:
    result = call("escalate", incident_id="INC-0001")
    assert result["was"] == "low" and result["incident"]["priority"] == "critical" and result["open"] == 3


def test_toolkit_id_patterns_and_time_formats(toolset: ToolSet, ctx: ToolContext) -> None:
    ctx.db.connection.exec_driver_sql("CREATE TABLE uuids (id TEXT PRIMARY KEY, at TEXT)")
    ctx.db.connection.exec_driver_sql("INSERT INTO uuids VALUES ('0b9e1f8a-1111-4222-8333-444455556666', '2026-01-01T10:00:00.000Z')")
    ctx.db.connection.exec_driver_sql("CREATE TABLE wids (wid TEXT PRIMARY KEY, created_at TEXT)")
    ctx.db.connection.exec_driver_sql("INSERT INTO wids VALUES ('0123456789abcdef0123456789abcdef', '2026-01-01T10:00:00+00:00')")
    tk = toolset.toolkit(ctx)
    assert tk.new_id("users") == "USR004" and tk.new_id("groups") == 3 and tk.new_id("notes") == "N4"
    fresh = tk.new_id("uuids")
    assert len(fresh) == 36 and fresh.count("-") == 4 and fresh != "0b9e1f8a-1111-4222-8333-444455556666"
    assert len(tk.insert("wids", {})["wid"]) == 32
    assert tk.insert("wids", {})["created_at"] == "2026-03-01T12:03:00+00:00"
    assert tk.now("uuids", "at") == "2026-03-01T12:03:00.000Z"
    assert tk.now("incidents", "opened_on") == "2026-03-01" and tk.now() == "2026-03-01T12:03:00Z"
    assert format_moment(datetime(2026, 5, 6, 7, 8, 9, 123456, tzinfo=UTC), "space||3") == "2026-05-06 07:08:09.123"


def test_toolkit_conversions_and_errors(toolset: ToolSet, ctx: ToolContext) -> None:
    tk = toolset.toolkit(ctx)
    assert tk.to_db("users", "active", "yes") == 1 and tk.to_db("incidents", "tags", ["a"]) == '["a"]'
    assert tk.from_db("incidents", "tags", '{"a": 1}') == {"a": 1} and tk.from_db("users", "active", 0) is False
    with pytest.raises(ToolError) as bad_bool:
        tk.to_db("users", "active", "maybe")
    assert bad_bool.value.code == "VALIDATION_ERROR"
    with pytest.raises(ToolError) as duplicate:
        tk.insert("users", {"user_id": "USR001", "email": "new@example.com"})
    assert duplicate.value.code == "CONFLICT"
    with pytest.raises(ToolError) as missing:
        tk.insert("groups", {})
    assert missing.value.code == "VALIDATION_ERROR" and missing.value.details == {"field": "name"}
    with pytest.raises(RuntimeError, match="unknown column"):
        tk.insert("users", {"nickname": "x"})
    assert tk.count("incidents", {"status": ["new", "resolved"]}) == 3 and tk.first("incidents", {"assignment_group": None})["incident_id"] == "INC-0004"
