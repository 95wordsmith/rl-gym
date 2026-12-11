"""Keep tool results within ``max_tool_output_chars`` while staying valid JSON (spec §4.3)."""

from __future__ import annotations

import json
from typing import Any


def render(wire: dict[str, Any]) -> str:
    """Text rendering of a tool result for the model."""
    return json.dumps(wire, ensure_ascii=False, separators=(",", ":"), default=str)


def _note(shown: int, total: int, key: str, limit: int) -> str:
    return (
        f"Output truncated to fit the {limit}-character limit: showing {shown} of {total} items in '{key}'. "
        "Narrow the query with filters, request a smaller page_size, or fetch a single record by id."
    )


def fit_result(wire: dict[str, Any], max_chars: int) -> tuple[dict[str, Any], str, bool]:
    """Return ``(wire, text, truncated)`` with ``len(text) <= max_chars``."""
    text = render(wire)
    if len(text) <= max_chars:
        return wire, text, False

    if not wire.get("ok"):
        error = dict(wire.get("error") or {})
        error["details"] = {"truncated": True}
        candidate = {"ok": False, "error": error}
        text = render(candidate)
        if len(text) > max_chars:
            error["message"] = str(error.get("message", ""))[: max(0, max_chars - 200)]
            candidate = {"ok": False, "error": error}
            text = render(candidate)
        if len(text) > max_chars:
            # Only an oversized error *code* can still be too long (codes come from gym code).
            error["code"] = str(error.get("code", ""))[:64]
            candidate = {"ok": False, "error": error}
            text = render(candidate)
        return candidate, text, True

    data = wire.get("data")
    meta = dict(wire.get("meta") or {})

    if isinstance(data, dict):
        list_keys = [key for key, value in data.items() if isinstance(value, list) and value]
        if list_keys:
            key = max(list_keys, key=lambda k: len(render({"v": data[k]})))
            items = data[key]
            total = len(items)

            def build(count: int) -> dict[str, Any]:
                return {
                    "ok": True,
                    "data": {**data, key: items[:count]},
                    "meta": {**meta, "truncated": True, "note": _note(count, total, key, max_chars)},
                }

            low, high = 0, total - 1
            while low < high:
                middle = (low + high + 1) // 2
                if len(render(build(middle))) <= max_chars:
                    low = middle
                else:
                    high = middle - 1
            candidate = build(low)
            text = render(candidate)
            if len(text) <= max_chars:
                return candidate, text, True

    note = (
        f"Output truncated to fit the {max_chars}-character limit. The JSON below is cut off; "
        "narrow the query or request specific fields/records."
    )
    budget = max(0, max_chars - len(note) - 200)
    candidate = {
        "ok": True,
        "data": {"truncated_json": render({"data": data})[:budget]},
        "meta": {**meta, "truncated": True, "note": note},
    }
    text = render(candidate)
    while len(text) > max_chars and budget > 0:
        budget = max(0, budget - (len(text) - max_chars) - 16)
        candidate["data"] = {"truncated_json": render({"data": data})[:budget]}
        text = render(candidate)
    if len(text) > max_chars:
        # Budgets near the 200-character minimum: the long note (plus existing meta) does not fit.
        candidate = {
            "ok": True,
            "data": {"truncated_json": ""},
            "meta": {"truncated": True, "note": f"Output truncated to fit the {max_chars}-character limit."},
        }
        text = render(candidate)
    return candidate, text, True
