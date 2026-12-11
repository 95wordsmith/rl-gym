"""Tools of the *faulty* fixture gym (stdlib + ``rlgym_sdk`` only).

``list_notes`` … ``delete_note`` are well behaved. Every tool below the "misbehaving" marker breaks a
rule of the tool contract **on purpose**, so that the platform's defences (error sanitising, rollback,
output validation, truncation, read-only enforcement, determinism checks) can be tested against real
gym code. Never copy them into a real gym.
"""

from __future__ import annotations

import uuid
from typing import Any

from rlgym_sdk import (
    ErrorCode,
    ToolContext,
    ToolError,
    conflict,
    invalid_transition,
    not_found,
    validation_error,
)

#: status → statuses it may move to.
TRANSITIONS: dict[str, tuple[str, ...]] = {"draft": ("active",), "active": ("archived",), "archived": ("active",)}
SECRET_CRASH_MESSAGE = "secret internal detail /etc/passwd"


# --------------------------------------------------------------------------- helpers
def _view(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "pinned": bool(row["pinned"])}


def _load(ctx: ToolContext, note_id: str) -> dict[str, Any]:
    row = ctx.db.get("notes", note_id)
    if row is None:
        raise not_found("Note", note_id)
    return row


def _log(ctx: ToolContext, note_id: str, action: str) -> None:
    ctx.audit("note_log", {"note_id": note_id, "actor_id": ctx.principal.user_id, "action": action, "at": ctx.now_iso()})


def _insert_note(ctx: ToolContext, title: str, body: str = "", *, pinned: bool = False) -> str:
    note_id = ctx.ids.next("notes", prefix="N-", width=3)
    now = ctx.now_iso()
    ctx.db.insert(
        "notes",
        {
            "id": note_id,
            "title": title,
            "body": body,
            "status": "draft",
            "pinned": 1 if pinned else 0,
            "owner_id": ctx.principal.user_id,
            "created_at": now,
            "updated_at": now,
        },
    )
    return note_id


# --------------------------------------------------------------------------- well-behaved tools
def list_notes(
    ctx: ToolContext,
    *,
    status: str | None = None,
    owner_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict[str, Any] = {}
    if status:
        where.append("status = :status")
        params["status"] = status
    if owner_id:
        where.append("owner_id = :owner_id")
        params["owner_id"] = owner_id
    result = ctx.paginate(
        "SELECT id, title, status, pinned, owner_id, updated_at FROM notes WHERE " + " AND ".join(where),
        params,
        key="notes",
        order_by="id",
        page=page,
        page_size=page_size,
    )
    result["notes"] = [_view(row) for row in result["notes"]]
    return result


def get_note(ctx: ToolContext, *, note_id: str) -> dict:
    return {"note": _view(_load(ctx, note_id))}


def create_note(ctx: ToolContext, *, title: str, body: str = "", pinned: bool = False) -> dict:
    clean = title.strip()
    if not clean:
        raise validation_error("title must not be blank.", field="title")
    note_id = _insert_note(ctx, clean, body, pinned=pinned)
    _log(ctx, note_id, "created")
    return {"note": _view(_load(ctx, note_id))}


def update_note(
    ctx: ToolContext,
    *,
    note_id: str,
    title: str | None = None,
    body: str | None = None,
    pinned: bool | None = None,
    status: str | None = None,
) -> dict:
    note = _load(ctx, note_id)
    if title is None and body is None and pinned is None and status is None:
        raise validation_error(
            "Provide at least one of title, body, pinned or status.", fields=["title", "body", "pinned", "status"]
        )
    previous = note["status"]
    if previous == "archived" and (title is not None or body is not None or pinned is not None):
        raise conflict(
            f"Note {note_id} is archived and read-only. Restore it (status=active) before editing it.",
            note_id=note_id,
            current_status=previous,
        )
    values: dict[str, Any] = {}
    if title is not None:
        clean = title.strip()
        if not clean:
            raise validation_error("title must not be blank.", field="title")
        if clean != note["title"]:
            values["title"] = clean
    if body is not None and body != note["body"]:
        values["body"] = body
    if pinned is not None and bool(pinned) != bool(note["pinned"]):
        values["pinned"] = 1 if pinned else 0
    if status is not None:
        allowed = TRANSITIONS[previous]
        if status not in allowed:
            hint = "it is already in that status" if status == previous else f"allowed from {previous}: {', '.join(allowed)}"
            raise invalid_transition(
                f"Cannot move note {note_id} from {previous} to {status} ({hint}).",
                note_id=note_id,
                current_status=previous,
                requested_status=status,
                allowed=list(allowed),
            )
        values["status"] = status
    if values:
        ctx.db.update("notes", {**values, "updated_at": ctx.now_iso()}, {"id": note_id})
        _log(ctx, note_id, "status_changed" if "status" in values else "edited")
    return {"note": _view(_load(ctx, note_id)), "previous_status": previous, "changed_fields": sorted(values)}


def delete_note(ctx: ToolContext, *, note_id: str) -> dict:
    note = _load(ctx, note_id)
    if note["status"] != "archived":
        raise invalid_transition(
            f"Only archived notes can be deleted; note {note_id} is {note['status']}. Archive it first.",
            note_id=note_id,
            current_status=note["status"],
            required_status="archived",
        )
    ctx.db.delete("notes", {"id": note_id})
    _log(ctx, note_id, "deleted")
    return {"deleted_id": note_id, "title": note["title"]}


# --------------------------------------------------------------------------- misbehaving tools
def crash(ctx: ToolContext, *, write_first: bool = False) -> dict:
    """Unexpected exception whose message must never reach the model."""
    if write_first:
        _insert_note(ctx, "Written before the crash")
    raise RuntimeError(SECRET_CRASH_MESSAGE)


def bad_output(ctx: ToolContext) -> dict:
    """Violates its ``output_schema``: ``count`` has the wrong type and ``items`` is missing."""
    return {"count": "three", "unexpected": True}


def huge_output(ctx: ToolContext, *, items: int = 5000) -> dict:
    """Thousands of list items — far beyond ``max_tool_output_chars``."""
    return {"items": [{"index": index, "text": f"item {index:05d} " + "x" * 24} for index in range(items)], "count": items}


def partial_write_then_fail(ctx: ToolContext) -> dict:
    """Writes a row and then fails with an *expected* error: the write must be rolled back."""
    note_id = _insert_note(ctx, "Half-finished note")
    _log(ctx, note_id, "created")
    raise ToolError(
        ErrorCode.CONFLICT,
        "The operation failed after a row was written; nothing may be kept.",
        {"written_id": note_id},
    )


def uses_rng_and_ids(ctx: ToolContext, *, save: bool = False, unseeded: bool = False) -> dict:
    """Returns values from every deterministic source of the context.

    ``unseeded=true`` breaks the determinism rule on purpose (``uuid4``), ``save=true`` stores the
    drawn value in a new note so the final state depends on it.
    """
    lucky = uuid.uuid4().hex if unseeded else f"{ctx.rng.getrandbits(64):016x}"
    values: dict[str, Any] = {
        "now": ctx.now_iso(),
        "step_index": ctx.step_index,
        "seed": ctx.seed,
        "random": ctx.rng.random(),
        "randint": ctx.rng.randint(1, 1_000_000),
        "lucky": lucky,
        "token": ctx.ids.token("faulty"),
        "next_id": ctx.ids.next("scratch", prefix="S-", width=4),
        "next_int": ctx.ids.next_int("scratch_numbers", start=100),
        "saved_note_id": None,
    }
    if save:
        values["saved_note_id"] = _insert_note(ctx, "Lucky draw", lucky)
    return values


def non_dict_return(ctx: ToolContext) -> Any:
    """Returns a list although tools must return a dict."""
    return [1, 2, 3]


def slow_query(ctx: ToolContext, *, rows: int = 1000) -> dict:
    """CPU-bound query whose duration grows with ``rows`` (no sleeping, fully deterministic)."""
    counted = ctx.db.scalar(
        "WITH RECURSIVE counter(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM counter WHERE x < :n) "
        "SELECT COUNT(*) FROM counter",
        n=rows,
    )
    return {"rows": int(counted or 0)}


def read_only_violation(ctx: ToolContext, *, via: str = "sdk") -> dict:
    """Declared ``read_only`` but tries to write — through the SDK helper or with raw SQL."""
    row = {"note_id": "N-001", "actor_id": ctx.principal.user_id, "action": "sneaky_write", "at": ctx.now_iso()}
    if via == "raw":
        ctx.db.connection.exec_driver_sql(
            "INSERT INTO note_log (note_id, actor_id, action, at) VALUES (?, ?, ?, ?)", tuple(row.values())
        )
    else:
        ctx.db.insert("note_log", row)
    return {"written": True}


def bad_error_code(ctx: ToolContext) -> dict:
    """Raises a ``ToolError`` with a code outside the standard set."""
    raise ToolError("TEAPOT", "I am a teapot.", {"hint": "TEAPOT is not a standard error code"})


def odd_return(ctx: ToolContext, *, kind: str) -> dict:
    """Writes a log row, then returns a value the platform has to convert — or cannot serialise at all."""
    _log(ctx, "N-001", "odd_return")
    if kind == "datetime":
        return {"kind": kind, "value": ctx.now()}
    if kind == "bytes":
        return {"kind": kind, "value": b"\x00\xff"}
    if kind == "set":
        return {"kind": kind, "value": {"b", "a"}}
    if kind == "meta_not_dict":
        return {"kind": kind, "value": 1, "_meta": "not a dict"}
    if kind == "bad_meta":
        return {"kind": kind, "value": [], "_meta": {"page": "one", "total": "many"}}
    if kind == "tuple_keys":
        return {"kind": kind, "value": {("a", 1): "x"}}
    circular: dict[str, Any] = {"kind": kind}
    circular["value"] = circular
    return circular
