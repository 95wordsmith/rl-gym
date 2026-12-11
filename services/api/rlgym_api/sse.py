"""Server-Sent Events helpers."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import Request
from fastapi.responses import StreamingResponse


def format_event(*, event: str | None = None, data: Any = None, event_id: int | str | None = None, comment: str | None = None, retry_ms: int | None = None) -> str:
    lines: list[str] = []
    if comment is not None:
        lines.append(f": {comment}")
    if retry_ms is not None:
        lines.append(f"retry: {retry_ms}")
    if event_id is not None:
        lines.append(f"id: {event_id}")
    if event:
        lines.append(f"event: {event}")
    if data is not None:
        # One JSON document per event; json.dumps never emits raw newlines, so a single data line is enough.
        lines.append("data: " + json.dumps(data, default=str, separators=(",", ":"), ensure_ascii=False))
    return "\n".join(lines) + "\n\n"


def last_event_id(request: Request, after: int | None) -> int:
    """Resume position: the ``Last-Event-ID`` header sent by a reconnecting EventSource wins over ``?after=``."""
    header = request.headers.get("last-event-id", "").strip()
    if header.isdigit():
        return int(header)
    return max(0, after or 0)


def sse_response(stream: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
