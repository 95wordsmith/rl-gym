"""``Principal`` and ``ToolContext``: permissions, pagination, logging."""

from __future__ import annotations

import dataclasses

import pytest
from rlgym_core import ErrorCode, GymLimits
from rlgym_sdk import IdGenerator, Principal, ToolContext, ToolError, page_meta


def principal(*permissions: str, role: str | None = "editor") -> Principal:
    return Principal(user_ref="users:u1", table="users", user_id="u1", role=role, permissions=frozenset(permissions))


# --------------------------------------------------------------------------- Principal.has
@pytest.mark.parametrize(
    ("granted", "asked", "expected"),
    [
        ((), "notes:read", False),
        (("notes:read",), "notes:read", True),
        (("notes:read",), "notes:write", False),
        (("notes:read", "notes:write"), "notes:write", True),
        (("*",), "notes:read", True),
        (("*",), "anything at all", True),
        (("*",), "", True),
        (("notes:*",), "notes:read", True),
        (("notes:*",), "notes:delete", True),
        (("notes:*",), "notes:sub:scope", True),
        (("notes:*",), "tickets:read", False),
        (("notes:*",), "notes", True),  # a bare scope is covered by its wildcard
        (("notes:*",), "notesX:read", False),
        (("notes:read",), "notes:*", False),  # asking for the wildcard itself needs the wildcard
        (("notes:*",), "notes:*", True),
        (("notes:read",), "NOTES:READ", False),  # case-sensitive
        (("notes:read",), "notes:read ", False),
        (("notes",), "notes:read", False),
        (("notes:re*",), "notes:read", False),  # only a whole-scope wildcard is understood
        (("*:read",), "notes:read", False),
        (("tickets:read", "notes:*", "users:read"), "notes:write", True),
    ],
)
def test_has(granted, asked, expected):
    assert principal(*granted).has(asked) is expected


def test_principal_is_immutable():
    who = principal("notes:read")
    with pytest.raises(dataclasses.FrozenInstanceError):
        who.role = "admin"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        who.permissions = frozenset({"*"})  # type: ignore[misc]
    with pytest.raises(AttributeError):
        who.permissions.add("*")  # type: ignore[attr-defined]


def test_principal_defaults():
    who = Principal(user_ref="users:u9", table="users", user_id="u9")
    assert who.role is None and who.permissions == frozenset() and dict(who.record) == {}
    assert who.has("anything") is False


def test_to_dict_is_json_friendly_and_sorted():
    who = Principal("users:u1", "users", "u1", "editor", frozenset({"b:write", "a:read", "c:*"}), {"name": "Ada", "age": 36})
    assert who.to_dict() == {
        "user_ref": "users:u1",
        "table": "users",
        "user_id": "u1",
        "role": "editor",
        "permissions": ["a:read", "b:write", "c:*"],
        "record": {"name": "Ada", "age": 36},
    }


def test_from_dict_round_trip():
    who = Principal("users:u1", "users", "u1", "editor", frozenset({"b:write", "a:read"}), {"name": "Ada"})
    again = Principal.from_dict(who.to_dict())
    assert again == who
    assert isinstance(again.permissions, frozenset)
    assert Principal.from_dict(again.to_dict()).to_dict() == who.to_dict()


def test_from_dict_fills_optional_fields():
    who = Principal.from_dict({"user_ref": "users:u2", "table": "users", "user_id": "u2"})
    assert (who.role, who.permissions, dict(who.record)) == (None, frozenset(), {})
    nulls = Principal.from_dict({"user_ref": "users:u2", "table": "users", "user_id": "u2", "role": None, "permissions": None, "record": None})
    assert nulls == who


def test_from_dict_requires_the_identity_fields():
    with pytest.raises(KeyError):
        Principal.from_dict({"user_ref": "users:u2", "table": "users"})


def test_to_dict_copies_the_record():
    record = {"name": "Ada"}
    who = Principal("users:u1", "users", "u1", record=record)
    dumped = who.to_dict()
    dumped["record"]["name"] = "changed"
    assert who.record["name"] == "Ada"


# --------------------------------------------------------------------------- ToolContext basics
def test_context_defaults(db, editor):
    from datetime import UTC, datetime

    from rlgym_sdk import FrozenClock

    ctx = ToolContext(db=db, clock=FrozenClock(datetime(2026, 3, 1, 12, 0, tzinfo=UTC)), principal=editor)
    assert ctx.db is db and ctx.principal is editor
    assert ctx.seed == 0 and ctx.step_index == 0
    assert ctx.limits == GymLimits()
    assert isinstance(ctx.ids, IdGenerator)
    assert ctx.events == []


def test_context_uses_the_gym_limits_it_is_given(make_ctx):
    limits = GymLimits(max_tool_output_chars=500, default_page_size=3, max_page_size=7)
    assert make_ctx(limits=limits).limits is limits


# --------------------------------------------------------------------------- require
def test_require_passes_when_every_permission_is_held(make_ctx):
    ctx = make_ctx()
    assert ctx.require("items:read") is None
    assert ctx.require("items:read", "items:write") is None
    assert ctx.require() is None


def test_require_raises_permission_denied_listing_only_what_is_missing(make_ctx):
    ctx = make_ctx()
    with pytest.raises(ToolError) as caught:
        ctx.require("items:delete", "items:read", "admin:all")
    error = caught.value
    assert error.code == ErrorCode.PERMISSION_DENIED.value == "PERMISSION_DENIED"
    assert error.details == {"missing_permissions": ["items:delete", "admin:all"], "role": "editor"}
    assert error.message == "Your role (editor) is not allowed to do this."


def test_require_accepts_a_custom_message(make_ctx):
    with pytest.raises(ToolError) as caught:
        make_ctx().require("items:delete", message="Only admins may delete items.")
    assert caught.value.message == "Only admins may delete items."
    assert caught.value.details["missing_permissions"] == ["items:delete"]


def test_require_names_an_unknown_role(make_ctx):
    with pytest.raises(ToolError) as caught:
        make_ctx(principal=principal(role=None)).require("items:read")
    assert caught.value.message == "Your role (unknown) is not allowed to do this."
    assert caught.value.details == {"missing_permissions": ["items:read"], "role": None}


@pytest.mark.parametrize("granted", [("*",), ("items:*",), ("items:read", "items:delete")])
def test_require_honours_wildcards(make_ctx, granted):
    make_ctx(principal=principal(*granted)).require("items:delete")


# --------------------------------------------------------------------------- page_args
@pytest.mark.parametrize(
    ("page", "page_size", "expected"),
    [
        (None, None, (1, 20, 0)),
        (1, None, (1, 20, 0)),
        (2, None, (2, 20, 20)),
        (None, 5, (1, 5, 0)),
        (3, 5, (3, 5, 10)),
        (1, 1, (1, 1, 0)),
        (7, 1, (7, 1, 6)),
        (1, 100, (1, 100, 0)),
        (10, 100, (10, 100, 900)),
        ("2", "5", (2, 5, 5)),  # tolerant of numeric strings
    ],
)
def test_page_args_with_default_limits(make_ctx, page, page_size, expected):
    assert make_ctx().page_args(page, page_size) == expected


def test_page_args_use_the_gym_limits(make_ctx):
    ctx = make_ctx(limits=GymLimits(default_page_size=5, max_page_size=10))
    assert ctx.page_args(None, None) == (1, 5, 0)
    assert ctx.page_args(4, None) == (4, 5, 15)
    assert ctx.page_args(2, 10) == (2, 10, 10)


@pytest.mark.parametrize("page", [0, -1, -100])
def test_page_must_be_at_least_one(make_ctx, page):
    with pytest.raises(ToolError) as caught:
        make_ctx().page_args(page, None)
    assert caught.value.code == "VALIDATION_ERROR"
    assert caught.value.message == "page must be >= 1."
    assert caught.value.details == {"page": page}


@pytest.mark.parametrize(("page_size", "maximum"), [(0, 100), (-1, 100), (101, 100), (10**6, 100), (11, 10), (0, 10)])
def test_page_size_must_be_within_the_gym_maximum(make_ctx, page_size, maximum):
    ctx = make_ctx(limits=GymLimits(default_page_size=min(20, maximum), max_page_size=maximum))
    with pytest.raises(ToolError) as caught:
        ctx.page_args(1, page_size)
    assert caught.value.code == "VALIDATION_ERROR"
    assert caught.value.message == f"page_size must be between 1 and {maximum}."
    assert caught.value.details == {"page_size": page_size}


def test_page_is_checked_before_page_size(make_ctx):
    with pytest.raises(ToolError) as caught:
        make_ctx().page_args(0, 0)
    assert "page must be" in caught.value.message


# --------------------------------------------------------------------------- paginate
ALL_THINGS = "SELECT id, name FROM things"


def page_ids(result) -> list[int]:
    return [row["id"] for row in result["things"]]


def test_paginate_returns_rows_under_the_key_plus_meta(make_ctx):
    result = make_ctx().paginate(ALL_THINGS, key="things", order_by="id", page=1, page_size=5)
    assert set(result) == {"things", "_meta"}
    assert result["things"][0] == {"id": 1, "name": "thing 01"}
    assert page_ids(result) == [1, 2, 3, 4, 5]
    assert result["_meta"] == {"page": 1, "page_size": 5, "total": 12, "has_more": True}


@pytest.mark.parametrize(
    ("page", "size", "ids", "has_more"),
    [
        (1, 5, [1, 2, 3, 4, 5], True),
        (2, 5, [6, 7, 8, 9, 10], True),
        (3, 5, [11, 12], False),
        (4, 5, [], False),
        (99, 5, [], False),
        (1, 12, list(range(1, 13)), False),
        (1, 11, list(range(1, 12)), True),
        (2, 11, [12], False),
        (1, 100, list(range(1, 13)), False),
        (12, 1, [12], False),
        (11, 1, [11], True),
        (2, 6, [7, 8, 9, 10, 11, 12], False),
    ],
)
def test_paginate_pages(make_ctx, page, size, ids, has_more):
    result = make_ctx().paginate(ALL_THINGS, key="things", order_by="id", page=page, page_size=size)
    assert page_ids(result) == ids
    assert result["_meta"] == {"page": page, "page_size": size, "total": 12, "has_more": has_more}


def test_pages_partition_the_result_without_gaps_or_overlap(make_ctx):
    ctx = make_ctx()
    seen: list[int] = []
    page = 1
    while True:
        result = ctx.paginate(ALL_THINGS, key="things", order_by="id", page=page, page_size=5)
        seen += page_ids(result)
        if not result["_meta"]["has_more"]:
            break
        page += 1
    assert seen == list(range(1, 13)) and page == 3


def test_paginate_defaults_come_from_the_gym_limits(make_ctx):
    ctx = make_ctx(limits=GymLimits(default_page_size=4, max_page_size=6))
    result = ctx.paginate(ALL_THINGS, key="things", order_by="id")
    assert page_ids(result) == [1, 2, 3, 4]
    assert result["_meta"] == {"page": 1, "page_size": 4, "total": 12, "has_more": True}
    with pytest.raises(ToolError) as caught:
        ctx.paginate(ALL_THINGS, key="things", order_by="id", page_size=7)
    assert caught.value.code == "VALIDATION_ERROR" and caught.value.details == {"page_size": 7}


def test_paginate_binds_parameters_and_counts_the_filtered_set(make_ctx):
    params = {"grp": "a"}
    result = make_ctx().paginate("SELECT id FROM things WHERE grp = :grp", params, key="things", order_by="id", page=2, page_size=4)
    assert page_ids(result) == [9, 11]
    assert result["_meta"] == {"page": 2, "page_size": 4, "total": 6, "has_more": False}
    assert params == {"grp": "a"}  # the caller's mapping is not polluted with _limit/_offset


def test_paginate_honours_the_order_by(make_ctx):
    ctx = make_ctx()
    assert page_ids(ctx.paginate(ALL_THINGS, key="things", order_by="id DESC", page=1, page_size=3)) == [12, 11, 10]
    by_group = ctx.paginate("SELECT id, grp FROM things", key="things", order_by="grp DESC, id", page=1, page_size=4)
    assert page_ids(by_group) == [2, 4, 6, 8]


def test_paginate_on_an_empty_result(make_ctx):
    result = make_ctx().paginate("SELECT id FROM things WHERE grp = 'none'", key="things", order_by="id")
    assert result == {"things": [], "_meta": {"page": 1, "page_size": 20, "total": 0, "has_more": False}}


def test_paginate_works_with_joins_and_aggregates(make_ctx):
    sql = "SELECT u.id AS id, COUNT(i.id) AS n FROM users u LEFT JOIN items i ON i.owner_id = u.id GROUP BY u.id"
    result = make_ctx().paginate(sql, key="things", order_by="id", page=1, page_size=1)
    assert result["things"] == [{"id": "u1", "n": 2}]
    assert result["_meta"] == {"page": 1, "page_size": 1, "total": 2, "has_more": True}


def test_paginate_rejects_bad_paging_before_touching_the_database(make_ctx):
    with pytest.raises(ToolError) as caught:
        make_ctx().paginate("THIS IS NOT SQL", key="things", order_by="id", page=0)
    assert caught.value.code == "VALIDATION_ERROR"


def test_paginate_is_repeatable(make_ctx):
    ctx = make_ctx()
    first = ctx.paginate(ALL_THINGS, key="things", order_by="name, id", page=2, page_size=5)
    assert first == ctx.paginate(ALL_THINGS, key="things", order_by="name, id", page=2, page_size=5)


@pytest.mark.parametrize(
    ("page", "size", "total", "has_more"),
    [(1, 5, 0, False), (1, 5, 5, False), (1, 5, 6, True), (2, 5, 10, False), (2, 5, 11, True), (3, 5, 11, False), (1, 1, 2, True)],
)
def test_page_meta(page, size, total, has_more):
    assert page_meta(page, size, total) == {"page": page, "page_size": size, "total": total, "has_more": has_more}


# --------------------------------------------------------------------------- log / audit
def test_log_records_a_structured_event_with_time_and_actor(make_ctx):
    ctx = make_ctx(step_index=2)
    ctx.log("note_archived", note_id="N-1", reason="obsolete")
    assert ctx.events == [
        {"event": "note_archived", "note_id": "N-1", "reason": "obsolete", "at": "2026-03-01T12:02:00Z", "actor": "u1"}
    ]


def test_log_accepts_a_mapping_and_keeps_explicit_time_and_actor(make_ctx):
    ctx = make_ctx()
    source = {"event": "custom", "at": "explicit-time", "actor": "system"}
    ctx.log(source, extra=1)
    assert ctx.events == [{"event": "custom", "at": "explicit-time", "actor": "system", "extra": 1}]
    assert source == {"event": "custom", "at": "explicit-time", "actor": "system"}  # not mutated


def test_keyword_fields_override_mapping_fields(make_ctx):
    ctx = make_ctx()
    ctx.log({"event": "x", "value": 1}, value=2)
    assert ctx.events[0]["value"] == 2


def test_events_accumulate_in_order(make_ctx):
    ctx = make_ctx()
    for name in ("first", "second", "third"):
        ctx.log(name)
    assert [event["event"] for event in ctx.events] == ["first", "second", "third"]


def test_each_context_has_its_own_event_list(make_ctx):
    first, second = make_ctx(), make_ctx()
    first.log("only here")
    assert second.events == []


def test_audit_inserts_the_row_and_mirrors_it_on_the_trajectory(make_ctx, db):
    ctx = make_ctx(step_index=1)
    row = {"item_id": "I-001", "action": "archived", "at": ctx.now_iso()}
    ctx.audit("log", row)
    assert db.query("SELECT * FROM log") == [{"item_id": "I-001", "action": "archived", "at": "2026-03-01T12:01:00Z"}]
    assert ctx.events == [
        {"event": "audit", "table": "log", "item_id": "I-001", "action": "archived", "at": "2026-03-01T12:01:00Z", "actor": "u1"}
    ]


def test_audit_into_a_missing_table_fails_and_logs_nothing(make_ctx, db):
    from sqlalchemy.exc import OperationalError

    ctx = make_ctx()
    with pytest.raises(OperationalError):
        ctx.audit("no_such_table", {"x": 1})
    assert ctx.events == []
    db.connection.rollback()


def test_audit_respects_a_read_only_database(make_ctx, handle):
    from rlgym_sdk import GymDatabase, ReadOnlyDatabaseError

    ctx = make_ctx(database=GymDatabase(handle.connection, read_only=True))
    with pytest.raises(ReadOnlyDatabaseError):
        ctx.audit("log", {"item_id": "I-001", "action": "x", "at": "t"})
    assert ctx.events == []
