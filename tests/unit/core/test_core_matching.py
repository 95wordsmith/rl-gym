"""Matcher semantics shared by verifiers and tool test cases."""

from __future__ import annotations

import re
from typing import Any

import pytest
from rlgym_core import OPERATORS, SqlExpect
from rlgym_core.matching import (
    ALL_OPERATORS,
    EXTRA_OPERATORS,
    apply_operator,
    evaluate_sql_expect,
    get_path,
    is_matcher,
    match_fields,
    match_row,
    matches,
)

#: (operator, actual, operand, expected verdict)
OPERATOR_CASES: list[tuple[str, Any, Any, bool]] = [
    # eq / neq --------------------------------------------------------------
    ("eq", 1, 1, True),
    ("eq", 1, 2, False),
    ("eq", "a", "a", True),
    ("eq", "a", "A", False),
    ("eq", 1, 1.0, True),
    ("eq", "1", 1, False),
    ("eq", None, None, True),
    ("eq", None, 0, False),
    ("eq", [1, 2], [1, 2], True),
    ("eq", [1, 2], [2, 1], False),
    ("eq", {"a": 1}, {"a": 1}, True),
    ("eq", 1, True, True),
    ("eq", 0, False, True),
    ("eq", True, 1, True),
    ("eq", 2, True, False),
    ("eq", "true", True, False),
    ("eq", 1.0, True, False),
    ("eq", None, False, False),
    ("neq", 1, 2, True),
    ("neq", 1, 1, False),
    ("neq", None, 1, True),
    ("neq", None, None, False),
    ("neq", 1, True, False),
    # ordering --------------------------------------------------------------
    ("gt", 2, 1, True),
    ("gt", 1, 1, False),
    ("gt", 0, 1, False),
    ("gte", 1, 1, True),
    ("gte", 0, 1, False),
    ("lt", 1, 2, True),
    ("lt", 2, 2, False),
    ("lte", 2, 2, True),
    ("lte", 3, 2, False),
    ("gt", 1.5, 1, True),
    ("gte", "2026-01-15T09:00:00Z", "2026-01-15T09:00:00Z", True),
    ("gt", "2026-01-16T00:00:00Z", "2026-01-15T09:00:00Z", True),
    ("lt", "apple", "banana", True),
    ("gt", None, 1, False),
    ("lt", None, 1, False),
    ("gte", 1, None, False),
    ("lte", None, None, False),
    ("gt", "10", 9, False),
    ("lt", "10", 9, False),
    ("gte", [1], 1, False),
    # in / not_in -----------------------------------------------------------
    ("in", "open", ["new", "open"], True),
    ("in", "closed", ["new", "open"], False),
    ("in", None, ["new", None], True),
    ("in", None, ["new"], False),
    ("in", 1, [True], True),
    ("in", "x", [], False),
    ("in", "x", None, False),
    ("not_in", "closed", ["new", "open"], True),
    ("not_in", "open", ["new", "open"], False),
    ("not_in", "x", [], True),
    ("not_in", "x", None, True),
    ("not_in", 0, [False], False),
    # contains / not_contains / icontains -----------------------------------
    ("contains", "hello world", "lo wo", True),
    ("contains", "hello world", "LO WO", False),
    ("contains", "order 66", 66, True),
    ("contains", ["a", "b"], "a", True),
    ("contains", ["a", "b"], "c", False),
    ("contains", ("a", "b"), "b", True),
    ("contains", {"a", "b"}, "b", True),
    ("contains", [1, 2], True, True),
    ("contains", {"key": 1}, "key", True),
    ("contains", {"key": 1}, 1, False),
    ("contains", None, "a", False),
    ("contains", 12345, "23", False),
    ("contains", ["ab"], "a", False),
    ("not_contains", "hello", "xyz", True),
    ("not_contains", "hello", "ell", False),
    ("not_contains", ["a"], "a", False),
    ("not_contains", None, "a", True),
    ("icontains", "Hello World", "lo wo", True),
    ("icontains", "hello", "HELLO", True),
    ("icontains", "hello", "bye", False),
    ("icontains", None, "a", False),
    ("icontains", ["Hello"], "hello", False),
    ("icontains", ["Hello"], "Hello", True),
    # regex -----------------------------------------------------------------
    ("regex", "T-1107", r"^T-\d{4}$", True),
    ("regex", "T-11", r"^T-\d{4}$", False),
    ("regex", "see ticket T-1107 please", r"T-\d+", True),
    ("regex", "Hello", "hello", False),
    ("regex", "Hello", "(?i)hello", True),
    ("regex", 1107, r"^\d+$", True),
    ("regex", None, ".*", False),
    ("regex", "", "^$", True),
    # null checks -----------------------------------------------------------
    ("is_null", None, True, True),
    ("is_null", None, False, False),
    ("is_null", 0, True, False),
    ("is_null", "", False, True),
    ("not_null", "x", True, True),
    ("not_null", None, True, False),
    ("not_null", None, False, True),
    ("not_null", 0, False, False),
]


#: Index-based ids: reprs of sets differ between xdist workers (hash randomisation).
CASE_IDS = [f"{index:03d}-{case[0]}" for index, case in enumerate(OPERATOR_CASES)]


def test_operator_vocabulary() -> None:
    assert EXTRA_OPERATORS == ("icontains",)
    assert ALL_OPERATORS == set(OPERATORS) | {"icontains"}
    assert {case[0] for case in OPERATOR_CASES} == ALL_OPERATORS, "every operator has at least one case in the table"


@pytest.mark.parametrize("case", OPERATOR_CASES, ids=CASE_IDS)
def test_apply_operator(case: tuple[str, Any, Any, bool]) -> None:
    op, actual, operand, expected = case
    assert apply_operator(op, actual, operand) is expected


@pytest.mark.parametrize("case", OPERATOR_CASES, ids=CASE_IDS)
def test_matches_with_a_single_operator_object(case: tuple[str, Any, Any, bool]) -> None:
    op, actual, operand, expected = case
    assert matches(actual, {op: operand}) is expected


@pytest.mark.parametrize("op", ["equals", "", "GT", "startswith", "between"])
def test_unknown_operator_raises(op: str) -> None:
    with pytest.raises(ValueError, match="unknown operator"):
        apply_operator(op, 1, 1)


@pytest.mark.parametrize("pattern", ["(", "[a-", "*abc", "(?P<n>"])
def test_invalid_regex_raises_re_error(pattern: str) -> None:
    with pytest.raises(re.error):
        apply_operator("regex", "anything", pattern)
    with pytest.raises(re.error):
        matches("anything", {"regex": pattern})


# --------------------------------------------------------------------------- literals vs matchers
@pytest.mark.parametrize(
    ("expected", "verdict"),
    [
        ({"gte": 1}, True),
        ({"gte": 1, "lt": 5}, True),
        ({"icontains": "x"}, True),
        ({"in": []}, True),
        ({}, False),
        ({"gte": 1, "unit": "days"}, False),
        ({"status": "open"}, False),
        ("gte", False),
        (["gte"], False),
        (None, False),
        (3, False),
    ],
)
def test_is_matcher(expected: Any, verdict: bool) -> None:
    assert is_matcher(expected) is verdict


@pytest.mark.parametrize(
    ("actual", "expected", "verdict"),
    [
        ("open", "open", True),
        ("open", "closed", False),
        (3, 3, True),
        (3, 3.0, True),
        (None, None, True),
        (1, True, True),
        (0, False, True),
        (False, 0, True),
        ("1", True, False),
        ([1, 2], [1, 2], True),
        ({}, {}, True),
        ({"a": 1}, {}, False),
        ({"gte": 1, "unit": "days"}, {"gte": 1, "unit": "days"}, True),
        ({"status": "open"}, {"status": "open"}, True),
        ({"status": "open"}, {"status": "closed"}, False),
    ],
)
def test_literals_are_compared_by_equality(actual: Any, expected: Any, verdict: bool) -> None:
    assert matches(actual, expected) is verdict


@pytest.mark.parametrize(
    ("actual", "expected", "verdict"),
    [
        (3, {"gte": 1, "lt": 5}, True),
        (5, {"gte": 1, "lt": 5}, False),
        (0, {"gte": 1, "lt": 5}, False),
        ("T-1107", {"regex": "^T-", "not_in": ["T-0001"], "not_null": True}, True),
        ("T-0001", {"regex": "^T-", "not_in": ["T-0001"]}, False),
        (None, {"is_null": True, "neq": 1}, True),
        ("urgent", {"in": ["high", "urgent"], "neq": "high"}, True),
        ("high", {"in": ["high", "urgent"], "neq": "high"}, False),
    ],
)
def test_several_operators_must_all_hold(actual: Any, expected: dict[str, Any], verdict: bool) -> None:
    assert matches(actual, expected) is verdict


# --------------------------------------------------------------------------- paths
DOC: dict[str, Any] = {
    "ok": True,
    "data": {
        "ticket": {"id": "T-1", "priority": "urgent", "tags": ["a", "b", "c"], "assignee": None},
        "items": [{"id": "i0"}, {"id": "i1", "children": [[1, 2], [3]]}],
        "empty": [],
        "count": 2,
        "text": "hello",
        "pair": ("x", "y"),
    },
}


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("ok", True),
        ("data.ticket.priority", "urgent"),
        ("data.ticket.tags.0", "a"),
        ("data.ticket.tags.2", "c"),
        ("data.ticket.tags.-1", "c"),
        ("data.ticket.tags.#", 3),
        ("data.items.#", 2),
        ("data.items.1.id", "i1"),
        ("data.items.1.children.0.1", 2),
        ("data.items.1.children.#", 2),
        ("data.items.1.children.1.#", 1),
        ("data.empty.#", 0),
        ("data.text.#", 5),
        ("data.ticket.#", 4),
        ("data.pair.1", "y"),
        ("data.ticket.assignee", None),
        ("data..ticket.id", "T-1"),
        (".data.count.", 2),
        ("", DOC),
    ],
)
def test_get_path(path: str, expected: Any) -> None:
    assert get_path(DOC, path) == expected


@pytest.mark.parametrize(
    "path",
    [
        "missing",
        "data.missing",
        "data.ticket.missing.deeper",
        "data.items.5",
        "data.items.5.id",
        "data.items.first",
        "data.items.1.5",
        "data.count.value",
        "data.count.#",
        "ok.#",
        "data.ticket.assignee.name",
        "data.text.0",
    ],
)
def test_get_path_returns_the_default_for_unreachable_paths(path: str) -> None:
    sentinel = object()
    assert get_path(DOC, path) is None
    assert get_path(DOC, path, sentinel) is sentinel


def test_get_path_distinguishes_a_null_value_from_a_missing_key() -> None:
    sentinel = object()
    assert get_path(DOC, "data.ticket.assignee", sentinel) is None
    assert get_path(DOC, "data.ticket.reviewer", sentinel) is sentinel


def test_get_path_on_non_container_roots() -> None:
    assert get_path(None, "a") is None
    assert get_path(5, "a", "fallback") == "fallback"
    assert get_path([10, 20], "1") == 20
    assert get_path("abc", "#") == 3


# --------------------------------------------------------------------------- field and row matching
def test_match_fields_reports_every_failure_with_expected_and_actual() -> None:
    failures = match_fields(
        DOC,
        {
            "data.ticket.priority": "low",
            "data.ticket.tags.#": {"gte": 3},
            "data.items.0.id": {"regex": "^x"},
            "data.missing": {"not_null": True},
            "ok": True,
        },
    )
    assert failures == [
        "data.ticket.priority: expected 'low', got 'urgent'",
        "data.items.0.id: expected {'regex': '^x'}, got 'i0'",
        "data.missing: expected {'not_null': True}, got None",
    ]


@pytest.mark.parametrize("expectations", [None, {}])
def test_match_fields_without_expectations(expectations: Any) -> None:
    assert match_fields(DOC, expectations) == []


def test_match_fields_treats_a_missing_path_as_null() -> None:
    assert match_fields(DOC, {"data.nope": None}) == []
    assert match_fields(DOC, {"data.nope": {"is_null": True}}) == []
    assert match_fields(None, {"anything": 1}) == ["anything: expected 1, got None"]


@pytest.mark.parametrize(
    ("expectations", "verdict"),
    [
        (None, True),
        ({}, True),
        ({"status": "open"}, True),
        ({"status": "open", "priority": {"in": ["high", "urgent"]}}, True),
        ({"status": "open", "priority": "low"}, False),
        ({"is_public": False}, True),
        ({"is_public": 0}, True),
        ({"is_public": True}, False),
        ({"assignee_id": None}, True),
        ({"assignee_id": {"is_null": True}}, True),
        ({"missing_column": None}, True),
        ({"missing_column": {"not_null": True}}, False),
        ({"subject": {"icontains": "REFUND"}}, True),
    ],
)
def test_match_row(expectations: Any, verdict: bool) -> None:
    row = {"status": "open", "priority": "urgent", "is_public": 0, "assignee_id": None, "subject": "Refund request"}
    assert match_row(row, expectations) is verdict


# --------------------------------------------------------------------------- sql expectations
ROWS = [{"id": "a", "n": 1, "status": "open"}, {"id": "b", "n": 2, "status": "open"}, {"id": "c", "n": 3, "status": "closed"}]


@pytest.mark.parametrize(
    ("expect", "passed"),
    [
        ({"row_count": 3}, True),
        ({"row_count": 2}, False),
        ({"row_count": {"gte": 1}}, True),
        ({"row_count": {"gt": 3}}, False),
        ({"row_count": {"in": [0, 3]}}, True),
        ({"values": {"id": "a"}}, True),
        ({"values": {"id": "b"}}, False),
        ({"values": {"id": "a", "n": {"lte": 1}}}, True),
        ({"values": {"id": "a", "n": 2}}, False),
        ({"values": {"status": "open"}, "rows": "first"}, True),
        ({"values": {"status": "open"}, "rows": "all"}, False),
        ({"values": {"n": {"gte": 1}}, "rows": "all"}, True),
        ({"values": {"status": "closed"}, "rows": "any"}, True),
        ({"values": {"status": "pending"}, "rows": "any"}, False),
        ({"values": {"id": "c", "n": 3}, "rows": "any"}, True),
        ({"values": {"id": "c", "n": 1}, "rows": "any"}, False),
        ({"row_count": 3, "values": {"id": "a"}}, True),
        ({"row_count": 4, "values": {"id": "a"}}, False),
        ({"row_count": 3, "values": {"id": "z"}}, False),
        ({"values": {}}, True),
    ],
)
def test_evaluate_sql_expect(expect: dict[str, Any], passed: bool) -> None:
    verdict, actual, explanation = evaluate_sql_expect(ROWS, SqlExpect(**expect))
    assert verdict is passed
    assert actual["row_count"] == 3
    assert (explanation == "query result matches the expectation") is passed


def test_evaluate_sql_expect_on_an_empty_result() -> None:
    assert evaluate_sql_expect([], SqlExpect(row_count=0)) == (True, {"row_count": 0}, "query result matches the expectation")
    passed, actual, explanation = evaluate_sql_expect([], SqlExpect(values={"n": 1}))
    assert passed is False
    assert actual == {"row_count": 0, "values": None}
    assert explanation == "values: the query returned no rows"


def test_evaluate_sql_expect_reports_missing_columns() -> None:
    passed, actual, explanation = evaluate_sql_expect(ROWS, SqlExpect(values={"id": "a", "priority": "low", "owner": "x"}))
    assert passed is False
    assert explanation == "values: query did not return column(s) priority, owner"
    assert actual["values"] == {"id": "a", "priority": None, "owner": None}


def test_evaluate_sql_expect_explains_the_first_failing_row() -> None:
    passed, actual, explanation = evaluate_sql_expect(ROWS, SqlExpect(values={"status": "open", "n": {"lt": 3}}, rows="all"))
    assert passed is False
    assert explanation == "values (all row): status: expected 'open', got 'closed'; n: expected {'lt': 3}, got 3"
    assert actual["values"] == [{"status": "open", "n": 1}, {"status": "open", "n": 2}, {"status": "closed", "n": 3}]


def test_evaluate_sql_expect_first_row_actual_values() -> None:
    passed, actual, explanation = evaluate_sql_expect(ROWS, SqlExpect(values={"n": 5}))
    assert passed is False
    assert actual == {"row_count": 3, "values": {"n": 1}}
    assert explanation == "values (first row): n: expected 5, got 1"


def test_evaluate_sql_expect_combines_row_count_and_value_problems() -> None:
    passed, _actual, explanation = evaluate_sql_expect(ROWS, SqlExpect(row_count={"lte": 1}, values={"id": "zzz"}))
    assert passed is False
    assert explanation == "row_count: expected {'lte': 1}, got 3; values (first row): id: expected 'zzz', got 'a'"


def test_evaluate_sql_expect_caps_the_listed_rows() -> None:
    rows = [{"n": index} for index in range(50)]
    passed, actual, _explanation = evaluate_sql_expect(rows, SqlExpect(values={"n": {"lt": 0}}, rows="any"))
    assert passed is False
    assert actual["row_count"] == 50
    assert len(actual["values"]) == 20


def test_evaluate_sql_expect_bool_and_integer_columns_are_interchangeable() -> None:
    rows = [{"is_public": 1, "pinned": 0}]
    assert evaluate_sql_expect(rows, SqlExpect(values={"is_public": True, "pinned": False}))[0] is True
    assert evaluate_sql_expect(rows, SqlExpect(values={"is_public": False}))[0] is False
