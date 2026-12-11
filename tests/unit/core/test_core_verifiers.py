"""Verifier definitions: discriminated union, per-type validators, composite shorthand, traversal."""

from __future__ import annotations

from typing import Any

import pytest
from core_samples import (
    COMPOSITE_VERIFIER,
    JUDGE_VERIFIER,
    PYTHON_VERIFIER,
    REAL_GYM_DIRS,
    SQL_VERIFIER,
    STATE_DIFF_VERIFIER,
    TOOL_OUTPUT_VERIFIER,
    VERIFIERS_BY_TYPE,
    oracle_task_files,
    read_json,
)
from pydantic import TypeAdapter, ValidationError
from rlgym_core import (
    OPERATORS,
    VERIFIER_TYPES,
    AllowedChange,
    CompositeVerifier,
    ExpectedChange,
    LlmJudgeVerifier,
    PythonVerifier,
    SqlExpect,
    SqlVerifier,
    StateDiffVerifier,
    ToolOutputVerifier,
    Verifier,
    VerifierResult,
    iter_verifiers,
)

ADAPTER: TypeAdapter[Any] = TypeAdapter(Verifier)
CLASSES = {
    "sql": SqlVerifier,
    "python": PythonVerifier,
    "tool_output": ToolOutputVerifier,
    "state_diff": StateDiffVerifier,
    "composite": CompositeVerifier,
    "llm_judge": LlmJudgeVerifier,
}


def _sql(verifier_id: str, **overrides: Any) -> dict[str, Any]:
    return {"id": verifier_id, "type": "sql", "query": "SELECT 1 AS n", "expect": {"values": {"n": 1}}, **overrides}


def _tool(verifier_id: str, **overrides: Any) -> dict[str, Any]:
    return {"id": verifier_id, "type": "tool_output", "tool_name": "get_note", **overrides}


# --------------------------------------------------------------------------- union
def test_verifier_type_constants() -> None:
    assert VERIFIER_TYPES == ("sql", "python", "tool_output", "state_diff", "composite", "llm_judge")
    assert set(CLASSES) == set(VERIFIER_TYPES) == set(VERIFIERS_BY_TYPE)
    assert OPERATORS == ("eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in", "contains", "not_contains", "regex", "is_null", "not_null")


@pytest.mark.parametrize("verifier_type", VERIFIER_TYPES)
def test_type_selects_the_model(verifier_type: str) -> None:
    verifier = ADAPTER.validate_python(VERIFIERS_BY_TYPE[verifier_type])
    assert type(verifier) is CLASSES[verifier_type]
    assert verifier.type == verifier_type


@pytest.mark.parametrize("payload", [{"id": "x"}, {"id": "x", "type": "regex"}, {"id": "x", "type": None}, {"id": "x", "type": "SQL"}, "sql", None, []])
def test_missing_or_unknown_type_is_rejected(payload: Any) -> None:
    with pytest.raises(ValidationError):
        ADAPTER.validate_python(payload)


def test_unknown_type_error_names_the_valid_types() -> None:
    with pytest.raises(ValidationError) as caught:
        ADAPTER.validate_python({"id": "x", "type": "regex"})
    message = str(caught.value)
    assert all(f"'{name}'" in message for name in VERIFIER_TYPES)


def test_fields_of_another_type_are_rejected() -> None:
    with pytest.raises(ValidationError) as caught:
        ADAPTER.validate_python({**_sql("x"), "tool_name": "get_note"})
    assert caught.value.errors()[0]["type"] == "extra_forbidden"


@pytest.mark.parametrize("gym", sorted(REAL_GYM_DIRS))
def test_verifier_library_files_are_valid(gym: str) -> None:
    library = read_json(REAL_GYM_DIRS[gym] / "verifiers" / "library.json")
    parsed = [ADAPTER.validate_python(entry) for entry in library]
    assert len({v.id for v in parsed}) == len(parsed) >= 2
    assert any(isinstance(v, StateDiffVerifier) and v.is_collateral_check for v in parsed)


def test_every_verifier_type_except_python_is_used_by_a_shipped_task() -> None:
    used = set()
    for path in oracle_task_files():
        for entry in read_json(path)["verifiers"]:
            used |= {v.type for v in iter_verifiers([ADAPTER.validate_python(entry)])}
    assert {"sql", "state_diff", "tool_output", "composite"} <= used


# --------------------------------------------------------------------------- common fields
def test_common_defaults() -> None:
    verifier = ADAPTER.validate_python(_sql("x"))
    assert (verifier.required, verifier.weight, verifier.description) == (True, 1.0, "")
    assert verifier.failure_message is None and verifier.timeout_seconds is None


@pytest.mark.parametrize(
    "overrides",
    [{"id": ""}, {"id": "x" * 121}, {"weight": -0.1}, {"timeout_seconds": 0}, {"timeout_seconds": -1}, {"timeout_seconds": 301}, {"required": "sometimes"}],
)
def test_common_field_bounds(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ADAPTER.validate_python({**_sql("x"), **overrides})


@pytest.mark.parametrize("overrides", [{"id": "x" * 120}, {"weight": 0}, {"timeout_seconds": 300}, {"timeout_seconds": 0.001}])
def test_common_fields_at_the_boundaries(overrides: dict[str, Any]) -> None:
    ADAPTER.validate_python({**_sql("x"), **overrides})


# --------------------------------------------------------------------------- sql
def test_sql_verifier_defaults() -> None:
    verifier = SqlVerifier.model_validate(_sql("x"))
    assert verifier.database == "final"
    assert verifier.params == {}
    assert verifier.expect.rows == "first" and verifier.expect.row_count is None


@pytest.mark.parametrize("expect", [{}, {"rows": "all"}, {"row_count": None, "values": None}])
def test_sql_expect_needs_an_expectation(expect: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="expect needs row_count and/or values"):
        SqlExpect.model_validate(expect)


@pytest.mark.parametrize(
    "expect",
    [{"row_count": 0}, {"row_count": {"gte": 1}}, {"values": {"n": 1}}, {"values": {}}, {"row_count": 2, "values": {"n": {"in": [1, 2]}}, "rows": "any"}],
)
def test_valid_sql_expectations(expect: dict[str, Any]) -> None:
    assert SqlExpect.model_validate(expect).model_dump(exclude_unset=True) == expect


@pytest.mark.parametrize("overrides", [{"query": ""}, {"database": "snapshot"}, {"expect": {"values": {"n": 1}, "rows": "last"}}, {"expect": None}])
def test_invalid_sql_verifiers(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        SqlVerifier.model_validate({**_sql("x"), **overrides})


def test_sql_verifier_requires_query_and_expect() -> None:
    for missing in ("query", "expect"):
        payload = _sql("x")
        del payload[missing]
        with pytest.raises(ValidationError):
            SqlVerifier.model_validate(payload)


# --------------------------------------------------------------------------- python
@pytest.mark.parametrize(
    "overrides",
    [{}, {"code": "", "source": ""}, {"code": None, "source": None}, {"code": "def verify(*a): ...", "source": "check.py"}],
)
def test_python_verifier_needs_exactly_one_source(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="exactly one of 'code' or 'source'"):
        PythonVerifier.model_validate({"id": "x", "type": "python", **overrides})


def test_python_verifier_with_inline_code_or_source_file() -> None:
    inline = PythonVerifier.model_validate({"id": "x", "type": "python", "code": "def verify(*a): ..."})
    from_file = PythonVerifier.model_validate(PYTHON_VERIFIER)
    assert inline.entrypoint == "verify" and inline.source is None
    assert from_file.source == "note_is_archived.py" and from_file.code is None


# --------------------------------------------------------------------------- tool_output
def test_tool_output_defaults_to_called_at_least_once() -> None:
    verifier = ToolOutputVerifier.model_validate(_tool("x"))
    assert verifier.called is True and verifier.count is None
    assert verifier.only_successful is True
    assert verifier.arguments_match is None and verifier.result_match is None


@pytest.mark.parametrize("count", [0, 3, {"gte": 2}])
def test_tool_output_count_leaves_called_unset(count: Any) -> None:
    verifier = ToolOutputVerifier.model_validate(_tool("x", count=count))
    assert verifier.called is None and verifier.count == count


def test_tool_output_called_false_is_kept() -> None:
    assert ToolOutputVerifier.model_validate(_tool("x", called=False)).called is False


def test_tool_output_requires_a_tool_name() -> None:
    with pytest.raises(ValidationError):
        ToolOutputVerifier.model_validate({"id": "x", "type": "tool_output"})


# --------------------------------------------------------------------------- state_diff
def test_state_diff_collateral_flag_depends_on_allowed_changes_being_set() -> None:
    assert not StateDiffVerifier.model_validate({"id": "x", "type": "state_diff"}).is_collateral_check
    assert not StateDiffVerifier.model_validate({"id": "x", "type": "state_diff", "allowed_changes": None}).is_collateral_check
    assert StateDiffVerifier.model_validate({"id": "x", "type": "state_diff", "allowed_changes": []}).is_collateral_check
    assert StateDiffVerifier.model_validate(STATE_DIFF_VERIFIER).is_collateral_check


def test_state_diff_defaults() -> None:
    verifier = StateDiffVerifier.model_validate({"id": "x", "type": "state_diff"})
    assert verifier.expected_changes == [] and verifier.allowed_changes is None
    assert verifier.ignore_tables == [] and verifier.ignore_columns == {}


def test_allowed_change_defaults_to_every_operation() -> None:
    allowed = AllowedChange(table="notes")
    assert allowed.ops == ["insert", "update", "delete"]
    assert allowed.pk is None and allowed.columns is None and allowed.where is None
    assert AllowedChange(table="a").ops is not AllowedChange(table="b").ops  # no shared mutable default


@pytest.mark.parametrize("payload", [{"table": "notes", "ops": ["upsert"]}, {"ops": ["insert"]}, {"table": "notes", "pk": "N-001"}])
def test_invalid_allowed_changes(payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        AllowedChange.model_validate(payload)


@pytest.mark.parametrize("op", ["insert", "update", "delete"])
def test_expected_change_operations(op: str) -> None:
    change = ExpectedChange(table="notes", op=op)
    assert change.count is None and change.pk is None and change.where is None and change.fields is None


@pytest.mark.parametrize("payload", [{"table": "notes"}, {"op": "insert"}, {"table": "notes", "op": "upsert"}, {"table": "notes", "op": "insert", "column": "x"}])
def test_invalid_expected_changes(payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ExpectedChange.model_validate(payload)


@pytest.mark.parametrize("pk", ["N-001", 7, ["a", 1], {"id": 1}])
def test_expected_change_accepts_scalar_and_composite_keys(pk: Any) -> None:
    assert ExpectedChange(table="notes", op="delete", pk=pk).pk == pk


# --------------------------------------------------------------------------- composite
@pytest.mark.parametrize("key", ["all_of", "any_of"])
def test_list_shorthand(key: str) -> None:
    verifier = CompositeVerifier.model_validate({"id": "group", "type": "composite", key: [_sql("a"), _tool("b")]})
    assert verifier.op == key
    assert [v.id for v in verifier.verifiers] == ["a", "b"]
    assert verifier.n is None


def test_n_of_shorthand() -> None:
    verifier = CompositeVerifier.model_validate({"id": "group", "type": "composite", "n_of": {"n": 2, "verifiers": [_sql("a"), _sql("b"), _sql("c")]}})
    assert (verifier.op, verifier.n) == ("n_of", 2)
    assert [v.id for v in verifier.verifiers] == ["a", "b", "c"]


def test_not_shorthand_wraps_the_single_child() -> None:
    verifier = CompositeVerifier.model_validate({"id": "never", "type": "composite", "not": _tool("b")})
    assert verifier.op == "not"
    assert [v.id for v in verifier.verifiers] == ["b"]
    assert isinstance(verifier.verifiers[0], ToolOutputVerifier)


def test_shorthand_and_explicit_form_are_equivalent() -> None:
    children = [_sql("a"), _tool("b")]
    shorthand = CompositeVerifier.model_validate({"id": "g", "type": "composite", "any_of": children})
    explicit = CompositeVerifier.model_validate({"id": "g", "type": "composite", "op": "any_of", "verifiers": children})
    assert shorthand == explicit
    assert "any_of" not in shorthand.model_dump()
    assert CompositeVerifier.model_validate(shorthand.model_dump()) == shorthand


def test_shorthand_works_through_the_union_and_nests() -> None:
    payload = {"id": "outer", "type": "composite", "all_of": [{"id": "inner", "type": "composite", "not": _sql("leaf")}, _sql("other")]}
    verifier = ADAPTER.validate_python(payload)
    assert isinstance(verifier, CompositeVerifier)
    assert isinstance(verifier.verifiers[0], CompositeVerifier) and verifier.verifiers[0].op == "not"


def test_shorthand_does_not_mutate_the_input() -> None:
    payload = {"id": "g", "type": "composite", "all_of": [_sql("a")]}
    CompositeVerifier.model_validate(payload)
    assert set(payload) == {"id", "type", "all_of"}


def test_explicit_op_wins_over_shorthand_keys() -> None:
    with pytest.raises(ValidationError) as caught:
        CompositeVerifier.model_validate({"id": "g", "type": "composite", "op": "all_of", "verifiers": [_sql("a")], "any_of": [_sql("b")]})
    assert caught.value.errors()[0]["type"] == "extra_forbidden"


@pytest.mark.parametrize(
    "payload",
    [
        {"op": "n_of", "verifiers": [_sql("a")]},
        {"op": "n_of", "n": 2, "verifiers": [_sql("a")]},
        {"op": "n_of", "n": 0, "verifiers": [_sql("a")]},
        {"n_of": {"n": 3, "verifiers": [_sql("a"), _sql("b")]}},
        {"n_of": {"verifiers": [_sql("a")]}},
        {"n_of": [_sql("a")]},
    ],
)
def test_invalid_n_of(payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        CompositeVerifier.model_validate({"id": "g", "type": "composite", **payload})


@pytest.mark.parametrize("n", [1, 2, 3])
def test_n_of_accepts_every_n_up_to_the_number_of_children(n: int) -> None:
    verifier = CompositeVerifier.model_validate({"id": "g", "type": "composite", "op": "n_of", "n": n, "verifiers": [_sql("a"), _sql("b"), _sql("c")]})
    assert verifier.n == n


def test_not_takes_exactly_one_child() -> None:
    with pytest.raises(ValidationError, match="'not' takes exactly one nested verifier"):
        CompositeVerifier.model_validate({"id": "g", "type": "composite", "op": "not", "verifiers": [_sql("a"), _sql("b")]})


@pytest.mark.parametrize(
    "payload",
    [{"op": "all_of", "verifiers": []}, {"all_of": []}, {"op": "xor", "verifiers": [_sql("a")]}, {"verifiers": [_sql("a")]}, {"op": "all_of"}],
)
def test_invalid_composites(payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        CompositeVerifier.model_validate({"id": "g", "type": "composite", **payload})


def test_composite_children_are_validated() -> None:
    with pytest.raises(ValidationError) as caught:
        CompositeVerifier.model_validate({"id": "g", "type": "composite", "all_of": [{"id": "bad", "type": "sql", "query": "SELECT 1"}]})
    assert caught.value.errors()[0]["loc"][:3] == ("verifiers", 0, "sql")


# --------------------------------------------------------------------------- llm judge
def test_judge_is_optional_by_default() -> None:
    verifier = ADAPTER.validate_python({"id": "j", "type": "llm_judge", "rubric": "Polite?"})
    assert isinstance(verifier, LlmJudgeVerifier)
    assert verifier.required is False
    assert verifier.pass_threshold == 0.7 and verifier.model_id is None


def test_judge_can_never_be_required() -> None:
    with pytest.raises(ValidationError, match="non-deterministic and cannot be required"):
        LlmJudgeVerifier.model_validate({**JUDGE_VERIFIER, "required": True})


@pytest.mark.parametrize("overrides", [{"rubric": ""}, {"pass_threshold": -0.1}, {"pass_threshold": 1.1}])
def test_invalid_judges(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        LlmJudgeVerifier.model_validate({**JUDGE_VERIFIER, **overrides})


# --------------------------------------------------------------------------- traversal
def test_iter_verifiers_walks_depth_first_in_document_order() -> None:
    tree = [
        _sql("a"),
        {
            "id": "b",
            "type": "composite",
            "all_of": [
                _sql("b1"),
                {"id": "b2", "type": "composite", "n_of": {"n": 1, "verifiers": [_tool("b2a"), {"id": "b2b", "type": "composite", "not": _sql("b2b1")}]}},
                _sql("b3"),
            ],
        },
        _tool("c"),
    ]
    verifiers = [ADAPTER.validate_python(entry) for entry in tree]
    assert [v.id for v in iter_verifiers(verifiers)] == ["a", "b", "b1", "b2", "b2a", "b2b", "b2b1", "b3", "c"]


def test_iter_verifiers_on_flat_and_empty_lists() -> None:
    assert list(iter_verifiers([])) == []
    flat = [ADAPTER.validate_python(_sql("a")), ADAPTER.validate_python(_tool("b"))]
    assert list(iter_verifiers(flat)) == flat


def test_iter_verifiers_is_lazy_and_repeatable() -> None:
    verifiers = [ADAPTER.validate_python(COMPOSITE_VERIFIER)]
    walker = iter_verifiers(verifiers)
    assert next(walker).id == "v_composite"
    assert [v.id for v in iter_verifiers(verifiers)] == ["v_composite", "v_nested_sql", "v_nested_not", "v_nested_tool"]


# --------------------------------------------------------------------------- results
def test_verifier_result_defaults() -> None:
    result = VerifierResult(id="x", passed=True, score=1.0)
    assert (result.type, result.weight, result.required, result.deterministic) == ("", 1.0, True, True)
    assert result.error is None and result.children == []


@pytest.mark.parametrize("score", [-0.01, 1.01, 5])
def test_verifier_result_score_is_a_fraction(score: float) -> None:
    with pytest.raises(ValidationError):
        VerifierResult(id="x", passed=True, score=score)


def test_verifier_result_nests_children_and_ignores_unknown_keys() -> None:
    result = VerifierResult.model_validate(
        {
            "id": "group",
            "passed": False,
            "score": 0.5,
            "children": [{"id": "leaf", "passed": True, "score": 1.0, "added_later": 1}],
            "added_later": 2,
        }
    )
    assert result.children[0].id == "leaf"
    assert "added_later" not in result.model_dump()
    assert "added_later" not in result.model_dump()["children"][0]


def test_sample_verifiers_cover_every_documented_field() -> None:
    """The samples used across this directory exercise every field of every verifier type."""
    for verifier_type, payload in VERIFIERS_BY_TYPE.items():
        model = CLASSES[verifier_type]
        unset = set(model.model_fields) - set(payload)
        assert unset <= {"description", "required", "weight", "failure_message", "timeout_seconds", "code", "called"}, (verifier_type, unset)
    assert set(SQL_VERIFIER) == set(SqlVerifier.model_fields)
    assert TOOL_OUTPUT_VERIFIER["only_successful"] is False
