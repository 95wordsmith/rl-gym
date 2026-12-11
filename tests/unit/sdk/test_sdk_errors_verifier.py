"""Error helpers (stable codes) and the Python-verifier return helpers."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import rlgym_core
import rlgym_sdk
from rlgym_core import STANDARD_ERROR_CODES, ErrorCode
from rlgym_sdk import (
    ToolError,
    conflict,
    invalid_transition,
    limit_exceeded,
    not_found,
    permission_denied,
    validation_error,
    verifier_result,
)
from rlgym_sdk.verifier import normalize_verifier_return


# --------------------------------------------------------------------------- ToolError
def test_tool_error_carries_code_message_and_details():
    error = ToolError(ErrorCode.CONFLICT, "Already archived.", {"note_id": "N-1"})
    assert (error.code, error.message, error.details) == ("CONFLICT", "Already archived.", {"note_id": "N-1"})
    assert str(error) == "CONFLICT: Already archived."
    assert isinstance(error, Exception)


@pytest.mark.parametrize("code", list(ErrorCode))
def test_tool_error_accepts_enum_members_and_their_string_values(code):
    assert ToolError(code, "m").code == code.value
    assert ToolError(code.value, "m").code == code.value
    assert type(ToolError(code, "m").code) is str


def test_tool_error_details_default_to_an_empty_dict_and_are_copied():
    assert ToolError("NOT_FOUND", "m").details == {}
    assert ToolError("NOT_FOUND", "m", None).details == {}
    source = {"a": 1}
    error = ToolError("NOT_FOUND", "m", source)
    source["a"] = 2
    assert error.details == {"a": 1}


def test_tool_error_keeps_a_non_standard_code_verbatim():
    """The executor, not the exception, decides what to do with an unknown code (it records a gym bug)."""
    assert ToolError("TEAPOT", "m").code == "TEAPOT"
    assert "TEAPOT" not in STANDARD_ERROR_CODES


# --------------------------------------------------------------------------- helpers
@pytest.mark.parametrize(
    ("helper", "code"),
    [
        (validation_error, "VALIDATION_ERROR"),
        (permission_denied, "PERMISSION_DENIED"),
        (invalid_transition, "INVALID_TRANSITION"),
        (conflict, "CONFLICT"),
        (limit_exceeded, "LIMIT_EXCEEDED"),
    ],
)
def test_message_helpers_set_the_code_and_pass_details_through(helper, code):
    error = helper("Something specific.", field="title", allowed=["a", "b"])
    assert isinstance(error, ToolError)
    assert error.code == code and code in STANDARD_ERROR_CODES
    assert error.message == "Something specific."
    assert error.details == {"field": "title", "allowed": ["a", "b"]}
    assert helper("No details.").details == {}


def test_not_found_builds_message_and_details_from_entity_and_id():
    error = not_found("Note", "N-999")
    assert error.code == "NOT_FOUND"
    assert error.message == "Note 'N-999' was not found."
    assert error.details == {"entity": "Note", "id": "N-999"}


def test_not_found_with_extra_details_and_non_string_ids():
    error = not_found("Order", 42, hint="check the customer", searched=["open", "closed"])
    assert error.message == "Order 42 was not found."
    assert error.details == {"entity": "Order", "id": 42, "hint": "check the customer", "searched": ["open", "closed"]}


def test_helpers_return_the_error_so_tools_must_raise_it():
    with pytest.raises(ToolError) as caught:
        raise conflict("Busy.", holder="u2")
    assert caught.value.details == {"holder": "u2"}


def test_every_standard_code_has_a_helper_or_is_reserved_for_the_engine():
    produced = {
        validation_error("m").code,
        not_found("e", 1).code,
        permission_denied("m").code,
        invalid_transition("m").code,
        conflict("m").code,
        limit_exceeded("m").code,
    }
    assert produced | {"WRITE_DISABLED", "INTERNAL_ERROR"} == set(STANDARD_ERROR_CODES)
    assert len(STANDARD_ERROR_CODES) == len(ErrorCode) == 8


# --------------------------------------------------------------------------- package surface
def test_sdk_exports_everything_it_documents():
    for name in rlgym_sdk.__all__:
        assert hasattr(rlgym_sdk, name), name
    assert sorted(rlgym_sdk.__all__) == sorted(set(rlgym_sdk.__all__))


def test_sdk_re_exports_the_core_error_codes_and_time_helpers():
    assert rlgym_sdk.ErrorCode is rlgym_core.ErrorCode
    assert rlgym_sdk.to_iso is rlgym_core.to_iso
    assert rlgym_sdk.parse_iso is rlgym_core.parse_iso


# --------------------------------------------------------------------------- verifier_result
def test_verifier_result_defaults_score_from_passed():
    assert verifier_result(True) == {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": ""}
    assert verifier_result(False) == {"passed": False, "score": 0.0, "expected": None, "actual": None, "explanation": ""}


@pytest.mark.parametrize(("passed", "expected"), [(1, True), (0, False), ("yes", True), ("", False), (None, False), ([], False), ({"row": 1}, True)])
def test_verifier_result_coerces_passed_to_bool(passed, expected):
    result = verifier_result(passed)
    assert result["passed"] is expected
    assert result["score"] == (1.0 if expected else 0.0)


def test_verifier_result_keeps_an_explicit_score_and_context():
    result = verifier_result(False, score=0.25, expected="archived", actual="active", explanation="still active")
    assert result == {"passed": False, "score": 0.25, "expected": "archived", "actual": "active", "explanation": "still active"}
    assert isinstance(verifier_result(True, score=1)["score"], float)
    assert verifier_result(True, score=0)["score"] == 0.0  # an explicit zero is not replaced by the default


# --------------------------------------------------------------------------- normalize_verifier_return
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": ""}),
        (False, {"passed": False, "score": 0.0, "expected": None, "actual": None, "explanation": ""}),
        ((True, "looks right"), {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": "looks right"}),
        ((False, 404), {"passed": False, "score": 0.0, "expected": None, "actual": None, "explanation": "404"}),
        ({"passed": True}, {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": ""}),
        (
            {"passed": False, "score": 0.5, "expected": 1, "actual": 2, "explanation": "half"},
            {"passed": False, "score": 0.5, "expected": 1, "actual": 2, "explanation": "half"},
        ),
        ({"passed": 1, "explanation": None}, {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": ""}),
        ({"passed": True, "ignored": "extra"}, {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": ""}),
        (verifier_result(True, explanation="via helper"), {"passed": True, "score": 1.0, "expected": None, "actual": None, "explanation": "via helper"}),
    ],
    ids=lambda value: None,
)
def test_normalize_accepts_the_documented_shapes(value, expected):
    assert normalize_verifier_return(value) == expected


def test_normalize_accepts_objects_with_a_passed_attribute():
    full = SimpleNamespace(passed=True, score=0.75, expected="a", actual="b", explanation="object")
    assert normalize_verifier_return(full) == {"passed": True, "score": 0.75, "expected": "a", "actual": "b", "explanation": "object"}
    bare = SimpleNamespace(passed=False)
    assert normalize_verifier_return(bare) == {"passed": False, "score": 0.0, "expected": None, "actual": None, "explanation": ""}


@pytest.mark.parametrize(("score", "clamped"), [(-1, 0.0), (-0.001, 0.0), (0, 0.0), (0.4, 0.4), (1, 1.0), (1.001, 1.0), (50, 1.0)])
def test_normalize_clamps_the_score_into_the_unit_interval(score, clamped):
    assert normalize_verifier_return({"passed": True, "score": score})["score"] == clamped


def test_normalize_rejects_a_dict_without_passed():
    with pytest.raises(TypeError, match="without 'passed'"):
        normalize_verifier_return({"score": 1.0})
    with pytest.raises(TypeError, match="without 'passed'"):
        normalize_verifier_return({})


@pytest.mark.parametrize(
    "value",
    [None, 1, 0, 1.0, "yes", "", [True], [True, "x"], (True,), (True, "a", "b"), ("yes", "explanation"), (1, "explanation"), {True}, object()],
    ids=lambda value: None,
)
def test_normalize_rejects_unsupported_return_types(value):
    with pytest.raises(TypeError, match="unsupported type"):
        normalize_verifier_return(value)


def test_normalize_does_not_mutate_its_argument():
    source = {"passed": True, "score": 7}
    normalize_verifier_return(source)
    assert source == {"passed": True, "score": 7}
