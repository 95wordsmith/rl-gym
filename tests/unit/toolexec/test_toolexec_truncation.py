"""``fit_result``: tool output stays within the character budget and stays valid JSON (spec §4.3)."""

from __future__ import annotations

import copy
import json

import pytest
from rlgym_core import GymLimits, ToolResult
from rlgym_toolexec import fit_result, render

ITEM = {"id": "N-001", "title": "A note with a reasonably long title", "status": "active"}


def items(count: int) -> list[dict]:
    return [{**ITEM, "id": f"N-{index:04d}"} for index in range(count)]


def ok(data, meta=None) -> dict:
    wire = {"ok": True, "data": data}
    if meta is not None:
        wire["meta"] = meta
    return wire


def error(message: str = "Something failed.", details=None, code: str = "CONFLICT") -> dict:
    return {"ok": False, "error": {"code": code, "message": message, "details": details or {}}}


#: name → wire form that is far larger than any limit used below.
OVERSIZED = {
    "list": ok({"items": items(400), "count": 400}),
    "paginated_list": ok({"notes": items(400)}, {"page": 3, "page_size": 400, "total": 5000, "has_more": True, "truncated": False}),
    "two_lists": ok({"small": items(3), "large": items(300), "label": "x"}),
    "list_of_strings": ok({"lines": ["line " + "x" * 50 for _ in range(300)]}),
    "list_of_one_huge_item": ok({"items": [{"blob": "x" * 20000}]}),
    "nested_list": ok({"report": {"rows": items(300)}}),
    "long_string": ok({"body": "word " * 6000}),
    "many_keys": ok({f"key_{index:04d}": index for index in range(2500)}),
    "deep": ok({"a": {"b": {"c": {"d": ["leaf " * 20] * 300}}}}),
    "scalar_data": ok("s" * 30000),
    "list_data": ok(items(300)),
    "number_list_data": ok(list(range(8000))),
    "null_heavy": ok({"values": [None] * 20000}),
    "unicode": ok({"items": [{"text": "naïve café — 日本語 ✓ " * 3} for _ in range(300)]}),
    "error_long_message": error("m" * 30000),
    "error_big_details": error("Short.", {"rows": items(300)}),
    "error_both": error("m" * 30000, {"rows": items(300)}),
}
LIMITS = [200, 250, 300, 500, 1000, 2000, 8000]


# --------------------------------------------------------------------------- nothing to do
@pytest.mark.parametrize(
    "wire",
    [
        ok({"note": ITEM}),
        ok({"notes": items(3)}, {"page": 1, "page_size": 3, "total": 3, "has_more": False, "truncated": False}),
        ok({}),
        ok(None),
        ok([1, 2, 3]),
        error(),
        error("x", {"field": "title"}),
    ],
    ids=["object", "list", "empty", "null", "bare-list", "error", "error-details"],
)
def test_result_within_the_budget_is_returned_untouched(wire):
    original = copy.deepcopy(wire)
    fitted, text, truncated = fit_result(wire, 2000)
    assert truncated is False
    assert fitted is wire and wire == original
    assert text == render(wire) and json.loads(text) == wire


def test_budget_is_inclusive():
    wire = ok({"body": "x" * 100})
    exact = len(render(wire))
    assert fit_result(wire, exact)[2] is False
    assert fit_result(wire, exact - 1)[2] is True


def test_render_is_compact_and_keeps_unicode():
    assert render({"ok": True, "data": {"a": [1, 2], "s": "é ✓"}}) == '{"ok":true,"data":{"a":[1,2],"s":"é ✓"}}'


def test_length_is_counted_in_characters_not_bytes():
    wire = ok({"text": "é" * 90})
    assert len(render(wire)) < 200 < len(render(wire).encode("utf-8"))
    assert fit_result(wire, 200)[2] is False


# --------------------------------------------------------------------------- the guarantees
@pytest.mark.parametrize("limit", LIMITS)
@pytest.mark.parametrize("shape", sorted(OVERSIZED))
def test_oversized_result_fits_the_budget_and_stays_valid_json(shape, limit):
    wire = OVERSIZED[shape]
    original = copy.deepcopy(wire)
    fitted, text, truncated = fit_result(wire, limit)
    assert truncated is True
    assert len(text) <= limit, f"{shape}: {len(text)} characters for a budget of {limit}"
    assert text == render(fitted)
    assert json.loads(text) == fitted
    assert wire == original, "the input must not be modified"
    # Still a well-formed tool result of the same kind.
    parsed = ToolResult.model_validate(fitted)
    assert parsed.ok is wire["ok"]
    if wire["ok"]:
        assert fitted["meta"]["truncated"] is True
    else:
        assert fitted["error"]["code"] == wire["error"]["code"]
        assert fitted["error"]["details"] == {"truncated": True}


@pytest.mark.parametrize("limit", [g for g in range(200, 421, 20)])
def test_budget_holds_at_every_small_limit_a_gym_may_configure(limit):
    assert GymLimits(max_tool_output_chars=limit).max_tool_output_chars == limit
    for shape, wire in OVERSIZED.items():
        _, text, truncated = fit_result(wire, limit)
        assert truncated is True and len(text) <= limit, f"{shape} at {limit}: {len(text)}"
        json.loads(text)


def test_gym_limits_refuse_budgets_below_200():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        GymLimits(max_tool_output_chars=199)


# --------------------------------------------------------------------------- lists lose items from the end
def test_list_is_cut_from_the_end_and_the_note_says_how_much_is_shown():
    wire = ok({"items": items(400), "count": 400})
    fitted, text, _ = fit_result(wire, 2000)
    kept = fitted["data"]["items"]
    assert 0 < len(kept) < 400
    assert kept == items(400)[: len(kept)], "items are dropped from the end, order and content preserved"
    assert fitted["data"]["count"] == 400, "other fields are kept"
    assert fitted["meta"] == {
        "truncated": True,
        "note": (
            f"Output truncated to fit the 2000-character limit: showing {len(kept)} of 400 items in 'items'. "
            "Narrow the query with filters, request a smaller page_size, or fetch a single record by id."
        ),
    }


def test_as_many_items_as_fit_are_kept():
    wire = ok({"items": items(400)})
    fitted, text, _ = fit_result(wire, 2000)
    kept = len(fitted["data"]["items"])
    one_more = {
        "ok": True,
        "data": {"items": items(400)[: kept + 1]},
        "meta": {**fitted["meta"], "note": fitted["meta"]["note"].replace(f"showing {kept} of", f"showing {kept + 1} of")},
    }
    assert len(text) <= 2000 < len(render(one_more))


@pytest.mark.parametrize("limit", [500, 1000, 2000, 4000, 8000])
def test_larger_budgets_keep_more_items(limit):
    smaller = len(fit_result(ok({"items": items(400)}), limit)[0]["data"]["items"])
    larger = len(fit_result(ok({"items": items(400)}), limit * 2)[0]["data"]["items"])
    assert 0 < smaller < larger


def test_existing_page_meta_is_preserved_next_to_the_truncation_note():
    meta = {"page": 3, "page_size": 400, "total": 5000, "has_more": True, "truncated": False}
    fitted, _, _ = fit_result(ok({"notes": items(400)}, meta), 2000)
    assert {key: fitted["meta"][key] for key in ("page", "page_size", "total", "has_more")} == {
        "page": 3,
        "page_size": 400,
        "total": 5000,
        "has_more": True,
    }
    assert fitted["meta"]["truncated"] is True
    assert "of 400 items in 'notes'" in fitted["meta"]["note"]
    assert meta["truncated"] is False, "the caller's meta dict is not modified"


def test_the_largest_list_is_the_one_that_is_cut():
    wire = ok({"small": items(3), "large": items(300), "label": "x"})
    fitted, _, _ = fit_result(wire, 2000)
    assert fitted["data"]["small"] == items(3)
    assert fitted["data"]["label"] == "x"
    assert 0 < len(fitted["data"]["large"]) < 300
    assert "items in 'large'" in fitted["meta"]["note"]


def test_list_may_be_cut_down_to_nothing_before_the_fallback_is_used():
    wire = ok({"items": [{"blob": "x" * 5000}, {"blob": "y" * 5000}], "summary": "kept"})
    fitted, text, _ = fit_result(wire, 1000)
    assert fitted["data"] == {"items": [], "summary": "kept"}
    assert "showing 0 of 2 items in 'items'" in fitted["meta"]["note"]
    assert len(text) <= 1000


def test_fallback_is_used_when_cutting_the_list_is_not_enough():
    wire = ok({"items": items(5), "essay": "word " * 4000})
    fitted, text, _ = fit_result(wire, 1000)
    assert set(fitted["data"]) == {"truncated_json"}
    assert len(text) <= 1000


# --------------------------------------------------------------------------- everything else: cut-off JSON text
@pytest.mark.parametrize("shape", ["nested_list", "long_string", "many_keys", "deep", "scalar_data", "list_data", "number_list_data"])
def test_data_without_a_top_level_list_falls_back_to_cut_off_json_text(shape):
    wire = OVERSIZED[shape]
    fitted, text, truncated = fit_result(wire, 2000)
    assert truncated is True and len(text) <= 2000
    assert set(fitted) == {"ok", "data", "meta"} and fitted["ok"] is True
    cut = fitted["data"]["truncated_json"]
    assert isinstance(cut, str) and cut
    assert render({"data": wire["data"]}).startswith(cut), "the text is a prefix of the original JSON"
    assert fitted["meta"]["truncated"] is True
    assert fitted["meta"]["note"] == (
        "Output truncated to fit the 2000-character limit. The JSON below is cut off; "
        "narrow the query or request specific fields/records."
    )


def test_fallback_keeps_existing_meta():
    fitted, _, _ = fit_result(ok({"body": "x" * 9000}, {"page": 1, "page_size": 5, "total": 7, "has_more": True}), 2000)
    assert fitted["meta"]["page"] == 1 and fitted["meta"]["total"] == 7 and fitted["meta"]["truncated"] is True


def test_fallback_uses_most_of_the_budget():
    _, text, _ = fit_result(ok({"body": "x" * 9000}), 2000)
    assert 1500 <= len(text) <= 2000


# --------------------------------------------------------------------------- errors
def test_oversized_error_loses_its_details_first():
    wire = error("Short and useful.", {"rows": items(300)})
    fitted, text, truncated = fit_result(wire, 2000)
    assert truncated is True
    assert fitted == {"ok": False, "error": {"code": "CONFLICT", "message": "Short and useful.", "details": {"truncated": True}}}
    assert len(text) <= 2000


def test_oversized_error_message_is_cut_when_dropping_details_is_not_enough():
    fitted, text, _ = fit_result(error("m" * 30000, {"rows": items(300)}), 2000)
    assert fitted["error"]["code"] == "CONFLICT"
    assert fitted["error"]["details"] == {"truncated": True}
    assert fitted["error"]["message"] == "m" * 1800
    assert len(text) <= 2000


def test_error_with_an_absurdly_long_code_still_fits():
    """An untrusted gym controls the error code; it must not be able to blow up the model's context."""
    for limit in (200, 2000):
        fitted, text, truncated = fit_result(error("m", code="X" * 5000), limit)
        assert truncated is True and len(text) <= limit
        assert json.loads(text) == fitted
        assert fitted["ok"] is False and fitted["error"]["code"].startswith("X")
        ToolResult.model_validate(fitted)


def test_error_within_budget_keeps_its_details():
    wire = error("Cannot do that.", {"allowed": ["a", "b"]})
    assert fit_result(wire, 2000) == (wire, render(wire), False)


# --------------------------------------------------------------------------- through the executor
def test_executor_truncates_a_huge_tool_output(call):
    outcome = call("huge_output", {"items": 5000}, validate_outputs=True)
    assert outcome.status == "ok" and outcome.gym_bugs == []
    assert len(outcome.text) <= 2000  # the gym's max_tool_output_chars
    assert json.loads(outcome.text) == outcome.wire
    data, meta = outcome.wire["data"], outcome.wire["meta"]
    assert data["count"] == 5000
    assert [item["index"] for item in data["items"]] == list(range(len(data["items"])))
    assert 0 < len(data["items"]) < 5000
    assert meta["truncated"] is True
    assert meta["note"].startswith(f"Output truncated to fit the 2000-character limit: showing {len(data['items'])} of 5000 items in 'items'.")
    assert outcome.result.meta.truncated is True and outcome.result.data == data


def test_executor_does_not_truncate_what_fits(call):
    outcome = call("huge_output", {"items": 3})
    assert "meta" not in outcome.wire and len(outcome.wire["data"]["items"]) == 3


@pytest.mark.parametrize("limit", [200, 400, 1000, 8000])
def test_executor_honours_the_configured_budget(call, limit):
    outcome = call("huge_output", {"items": 500}, limits=GymLimits(max_tool_output_chars=limit, default_page_size=5, max_page_size=10))
    assert len(outcome.text) <= limit
    assert json.loads(outcome.text) == outcome.wire
    assert outcome.wire["meta"]["truncated"] is True


def test_executor_truncates_oversized_error_details(db, make_ctx):
    from rlgym_sdk import ToolError
    from toolexec_support import adhoc_executor, tool_def

    def failing(ctx):
        raise ToolError("CONFLICT", "Too many conflicting rows.", {"rows": items(500)})

    executor = adhoc_executor([tool_def("failing")], {"failing": failing}, limits=GymLimits(max_tool_output_chars=600))
    outcome = executor.execute("failing", {}, make_ctx())
    assert outcome.wire == {
        "ok": False,
        "error": {"code": "CONFLICT", "message": "Too many conflicting rows.", "details": {"truncated": True}},
    }
    assert len(outcome.text) <= 600 and outcome.error_code == "CONFLICT"


def test_truncated_page_keeps_pagination_meta_so_the_agent_can_page_on(db, make_ctx):
    from toolexec_support import adhoc_executor, tool_def

    def listing(ctx):
        return {"rows": items(200), "_meta": {"page": 1, "page_size": 200, "total": 900, "has_more": True}}

    executor = adhoc_executor([tool_def("listing", read_only=True, paginated=True)], {"listing": listing}, limits=GymLimits(max_tool_output_chars=1500), validate_outputs=True)
    outcome = executor.execute("listing", {}, make_ctx())
    assert outcome.gym_bugs == []
    meta = outcome.wire["meta"]
    assert (meta["page"], meta["page_size"], meta["total"], meta["has_more"], meta["truncated"]) == (1, 200, 900, True, True)
    assert len(outcome.wire["data"]["rows"]) < 200 and len(outcome.text) <= 1500
