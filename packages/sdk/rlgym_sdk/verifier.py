"""Helpers for Python verifiers (they run only inside the sandbox).

    def verify(initial_db, final_db, trajectory, task):
        row = final_db.one("SELECT status FROM tickets WHERE id = :id", id="T-1042")
        return verifier_result(row and row["status"] == "solved", expected="solved", actual=row and row["status"])

``initial_db`` / ``final_db`` are read-only :class:`rlgym_sdk.GymDatabase` handles on *copies* of the
state. ``trajectory`` is a list of step dicts (``type``, ``tool_name``, ``arguments``, ``result`` …)
and ``task`` is the task definition as a dict (without its verifiers or oracle solution).
"""

from __future__ import annotations

from typing import Any


def verifier_result(
    passed: Any,
    *,
    score: float | None = None,
    expected: Any = None,
    actual: Any = None,
    explanation: str = "",
) -> dict[str, Any]:
    ok = bool(passed)
    return {
        "passed": ok,
        "score": float(score) if score is not None else (1.0 if ok else 0.0),
        "expected": expected,
        "actual": actual,
        "explanation": explanation,
    }


def normalize_verifier_return(value: Any) -> dict[str, Any]:
    """Accept ``bool``, ``(bool, explanation)``, a dict, or an object with ``passed``."""
    if isinstance(value, dict):
        if "passed" not in value:
            raise TypeError("verify() returned a dict without 'passed'")
        result = verifier_result(
            value["passed"],
            score=value.get("score"),
            expected=value.get("expected"),
            actual=value.get("actual"),
            explanation=str(value.get("explanation") or ""),
        )
    elif isinstance(value, bool):
        result = verifier_result(value)
    elif isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], bool):
        result = verifier_result(value[0], explanation=str(value[1]))
    elif hasattr(value, "passed"):
        result = verifier_result(
            value.passed,
            score=getattr(value, "score", None),
            expected=getattr(value, "expected", None),
            actual=getattr(value, "actual", None),
            explanation=str(getattr(value, "explanation", "") or ""),
        )
    else:
        raise TypeError(f"verify() returned unsupported type {type(value).__name__}")
    result["score"] = min(1.0, max(0.0, float(result["score"])))
    return result
