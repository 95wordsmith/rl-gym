"""Verifier definitions and results (spec §4.4)."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .common import Contract

#: Comparison operators usable wherever a matcher is accepted: ``{"gte": 3}``.
OPERATORS = (
    "eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in", "contains", "not_contains",
    "regex", "is_null", "not_null",
)

ChangeOp = Literal["insert", "update", "delete"]


class VerifierBase(Contract):
    id: str = Field(min_length=1, max_length=120)
    description: str = ""
    required: bool = True
    weight: float = Field(1.0, ge=0)
    failure_message: str | None = None
    timeout_seconds: float | None = Field(None, gt=0, le=300)


class SqlExpect(Contract):
    #: Exact count or a matcher such as ``{"gte": 1}``.
    row_count: int | dict[str, Any] | None = None
    #: column → literal (equality) or matcher.
    values: dict[str, Any] | None = None
    #: Which rows ``values`` applies to.
    rows: Literal["first", "all", "any"] = "first"

    @model_validator(mode="after")
    def _non_empty(self) -> SqlExpect:
        if self.row_count is None and self.values is None:
            raise ValueError("expect needs row_count and/or values")
        return self


class SqlVerifier(VerifierBase):
    """Read-only query. Bound parameters: ``:episode_start``, ``:episode_end``, ``:principal_id`` + ``params``."""

    type: Literal["sql"]
    query: str = Field(min_length=1)
    expect: SqlExpect
    database: Literal["final", "initial"] = "final"
    params: dict[str, Any] = Field(default_factory=dict)


class PythonVerifier(VerifierBase):
    """``def verify(initial_db, final_db, trajectory, task) -> VerifierResult`` — sandbox only."""

    type: Literal["python"]
    code: str | None = None
    #: Path of a ``.py`` file relative to the gym package's ``verifiers`` directory.
    source: str | None = None
    entrypoint: str = "verify"

    @model_validator(mode="after")
    def _one_source(self) -> PythonVerifier:
        if bool(self.code) == bool(self.source):
            raise ValueError("python verifier needs exactly one of 'code' or 'source'")
        return self


class ToolOutputVerifier(VerifierBase):
    """Asserts on the observable trajectory: was a tool called, how often, with what."""

    type: Literal["tool_output"]
    tool_name: str
    #: ``true`` → at least once; ``false`` → never. Ignored when ``count`` is given.
    called: bool | None = None
    count: int | dict[str, Any] | None = None
    #: dotted path → literal or matcher, applied to the call arguments.
    arguments_match: dict[str, Any] | None = None
    #: dotted path → literal or matcher, applied to the tool result (``ok``, ``data.…``, ``error.code``).
    result_match: dict[str, Any] | None = None
    #: Only count calls whose result was ``ok``.
    only_successful: bool = True

    @model_validator(mode="after")
    def _has_expectation(self) -> ToolOutputVerifier:
        if self.called is None and self.count is None:
            self.called = True
        return self


class ExpectedChange(Contract):
    table: str
    op: ChangeOp
    #: Exact number of matching changes or a matcher; default: at least one.
    count: int | dict[str, Any] | None = None
    #: Primary key(s) the change must concern (scalar for single-column keys).
    pk: Any | None = None
    #: column → literal/matcher on the row (new row for insert/update, old row for delete).
    where: dict[str, Any] | None = None
    #: For updates: column → ``{"from": …, "to": …}`` (either side optional, each a literal/matcher).
    fields: dict[str, Any] | None = None


class AllowedChange(Contract):
    table: str
    ops: list[ChangeOp] = Field(default_factory=lambda: ["insert", "update", "delete"])
    #: Restrict to these primary keys (scalars for single-column keys).
    pk: list[Any] | None = None
    #: For updates: only these columns may change.
    columns: list[str] | None = None
    #: column → literal/matcher on the row (new row for insert/update, old row for delete).
    where: dict[str, Any] | None = None


class StateDiffVerifier(VerifierBase):
    """Compares initial and final snapshots.

    Any change not covered by ``allowed_changes`` (when it is not ``null``) is collateral damage.
    """

    type: Literal["state_diff"]
    expected_changes: list[ExpectedChange] = Field(default_factory=list)
    allowed_changes: list[AllowedChange] | None = None
    ignore_tables: list[str] = Field(default_factory=list)
    ignore_columns: dict[str, list[str]] = Field(default_factory=dict)

    @property
    def is_collateral_check(self) -> bool:
        return self.allowed_changes is not None


class CompositeVerifier(VerifierBase):
    type: Literal["composite"]
    op: Literal["all_of", "any_of", "n_of", "not"]
    n: int | None = Field(None, ge=1)
    verifiers: list[Verifier] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _shorthand(cls, value: Any) -> Any:
        """Accept ``{"all_of": [...]}``, ``{"any_of": [...]}``, ``{"n_of": {"n": 2, "verifiers": [...]}}``, ``{"not": v}``."""
        if not isinstance(value, dict) or "op" in value:
            return value
        value = dict(value)
        for key in ("all_of", "any_of"):
            if key in value:
                value["op"] = key
                value["verifiers"] = value.pop(key)
                return value
        if "n_of" in value:
            spec = value.pop("n_of")
            value["op"] = "n_of"
            if isinstance(spec, dict):
                value["n"] = spec.get("n")
                value["verifiers"] = spec.get("verifiers", [])
            return value
        if "not" in value:
            value["op"] = "not"
            value["verifiers"] = [value.pop("not")]
        return value

    @model_validator(mode="after")
    def _check(self) -> CompositeVerifier:
        if self.op == "n_of":
            if self.n is None or self.n > len(self.verifiers):
                raise ValueError("n_of requires 1 <= n <= number of nested verifiers")
        if self.op == "not" and len(self.verifiers) != 1:
            raise ValueError("'not' takes exactly one nested verifier")
        return self


class LlmJudgeVerifier(VerifierBase):
    """Rubric-based judge. **Non-deterministic**: never counts toward success or terminal reward."""

    type: Literal["llm_judge"]
    rubric: str = Field(min_length=1)
    model_id: str | None = None
    pass_threshold: float = Field(0.7, ge=0, le=1)
    required: bool = False

    @model_validator(mode="after")
    def _never_required(self) -> LlmJudgeVerifier:
        if self.required:
            raise ValueError("llm_judge verifiers are non-deterministic and cannot be required")
        return self


Verifier = Annotated[
    Union[SqlVerifier, PythonVerifier, ToolOutputVerifier, StateDiffVerifier, CompositeVerifier, LlmJudgeVerifier],
    Field(discriminator="type"),
]

CompositeVerifier.model_rebuild()

VERIFIER_TYPES = ("sql", "python", "tool_output", "state_diff", "composite", "llm_judge")


class VerifierResult(BaseModel):
    """Outcome of one verifier. ``error`` means the verifier itself crashed — distinct from a fail."""

    model_config = ConfigDict(extra="ignore")

    id: str
    type: str = ""
    description: str = ""
    passed: bool
    score: float = Field(ge=0, le=1)
    weight: float = 1.0
    required: bool = True
    expected: Any | None = None
    actual: Any | None = None
    explanation: str = ""
    duration_ms: float = 0.0
    error: str | None = None
    deterministic: bool = True
    children: list[VerifierResult] = Field(default_factory=list)


def iter_verifiers(verifiers: list[Any]):
    """Depth-first walk over verifiers including composite children."""
    for verifier in verifiers:
        yield verifier
        if isinstance(verifier, CompositeVerifier):
            yield from iter_verifiers(verifier.verifiers)
