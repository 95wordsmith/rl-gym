"""Result tables as CSV / JSON (spec §11 "Export", §17)."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterable, Iterator
from datetime import datetime
from typing import Any

RUN_COLUMNS = [
    "id", "status", "success", "terminal_reward", "shaped_reward", "termination_reason",
    "task_id", "task_name", "difficulty", "category", "benchmark",
    "gym_id", "gym_version", "model_id", "model_label", "model_display_name", "provider", "is_scripted",
    "batch_id", "repeat_index", "seed", "steps", "tool_calls", "tokens_in", "tokens_out", "estimated_cost", "duration_ms",
    "created_at", "started_at", "finished_at", "failed_verifiers",
]  # fmt: skip

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def run_row(record: dict[str, Any]) -> dict[str, Any]:
    """Flat row for one run record (see ``run_mgmt.service.load_records``)."""
    row = {column: record.get(column) for column in RUN_COLUMNS}
    row["failed_verifiers"] = ";".join(str(result.get("id")) for result in record.get("verifier_results") or [] if not result.get("passed"))
    return row


def _cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        value = json.dumps(value, default=str)
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        # Spreadsheet formula injection: task names and labels are user-controlled text.
        return "'" + value
    return value


def csv_lines(rows: Iterable[dict[str, Any]], columns: list[str] | None = None) -> Iterator[str]:
    rows = iter(rows)
    first = next(rows, None)
    if columns is None:
        columns = list(first.keys()) if first is not None else []
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")

    def flush() -> str:
        text = buffer.getvalue()
        buffer.seek(0)
        buffer.truncate()
        return text

    writer.writerow(columns)
    yield flush()
    if first is None:
        return
    writer.writerow([_cell(first.get(column)) for column in columns])
    yield flush()
    for row in rows:
        writer.writerow([_cell(row.get(column)) for column in columns])
        yield flush()


def to_csv(rows: Iterable[dict[str, Any]], columns: list[str] | None = None) -> str:
    return "".join(csv_lines(rows, columns))


def flatten_metrics(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Metric breakdown rows → flat rows (nested values such as status counts become JSON text)."""
    flat = []
    for row in rows:
        item: dict[str, Any] = {}
        for key, value in row.items():
            if key == "consistency" and isinstance(value, dict):
                for entry in value.get("pass_at_k", []):
                    item[f"pass_at_{entry['k']}"] = entry["value"]
                for entry in value.get("pass_hat_k", []):
                    item[f"pass_hat_{entry['k']}"] = entry["value"]
            else:
                item[key] = value
        flat.append(item)
    columns: list[str] = []
    for item in flat:
        for key in item:
            if key not in columns:
                columns.append(key)
    return [{column: item.get(column) for column in columns} for item in flat]
