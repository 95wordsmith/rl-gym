"""Notes, logged activities and follow-up tasks."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError, parse_iso, to_iso

from . import _common as c


def add_note(ctx: ToolContext, *, entity_type: str, entity_id: str, body: str) -> dict:
    # Notes are the one thing that may still be added to a closed opportunity or a closed lead.
    _, account_id = c.resolve_entity(ctx, entity_type, entity_id)
    text = c.clean_text(body, "body")
    note_id = ctx.ids.next("notes", prefix="note_", width=4)
    ctx.db.insert(
        "notes",
        {
            "id": note_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "account_id": account_id,
            "author_id": ctx.principal.user_id,
            "body": text,
            "created_at": ctx.now_iso(),
        },
    )
    c.record_activity(ctx, "note_added", entity_type, entity_id, account_id, text[:140], field="note_id", new=note_id)
    row = ctx.db.one(c.NOTE_SELECT + " WHERE n.id = :id", id=note_id)
    return {"note": c.note_view(row)}


def log_activity(
    ctx: ToolContext,
    *,
    entity_type: str,
    entity_id: str,
    activity_type: str,
    summary: str,
    occurred_at: str | None = None,
) -> dict:
    row, account_id = c.resolve_entity(ctx, entity_type, entity_id)
    c.require_open_opportunity(entity_type, row, "activity")
    text = c.clean_text(summary, "summary")
    when = None
    if occurred_at is not None:
        try:
            parsed = parse_iso(occurred_at)
        except ValueError:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"occurred_at must be an ISO-8601 UTC timestamp such as 2026-02-09T15:30:00Z, got {occurred_at!r}.",
                {"field": "occurred_at"},
            ) from None
        if parsed > ctx.now():
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"occurred_at {occurred_at} is in the future (now is {ctx.now_iso()}). log_activity records "
                "interactions that already happened; use schedule_follow_up for something that still has to happen.",
                {"field": "occurred_at", "reason": "in_future", "now": ctx.now_iso()},
            )
        when = to_iso(parsed)
    activity = c.record_activity(ctx, activity_type, entity_type, entity_id, account_id, text, occurred_at=when)
    return {"activity": c.activity_view({**activity, "actor_name": ctx.principal.record.get("name")})}


def schedule_follow_up(
    ctx: ToolContext,
    *,
    entity_type: str,
    entity_id: str,
    subject: str,
    due_date: str,
    task_type: str,
    priority: str = "normal",
    assignee_id: str | None = None,
) -> dict:
    row, account_id = c.resolve_entity(ctx, entity_type, entity_id)
    c.require_open_opportunity(entity_type, row, "follow-up")
    text = c.clean_text(subject, "subject")
    due = c.require_not_past(ctx, due_date, "due_date")
    assignee = assignee_id or ctx.principal.user_id
    if assignee != ctx.principal.user_id:
        if not ctx.principal.has("tasks:manage_all"):
            raise ToolError(
                ErrorCode.PERMISSION_DENIED,
                "Only sales managers can schedule follow-ups for another rep. Omit assignee_id to assign the task to yourself.",
                {"assignee_id": assignee, "missing_permissions": ["tasks:manage_all"], "role": ctx.principal.role},
            )
        rep = c.load_rep(ctx, assignee)
        if not rep["is_active"] or rep["role"] not in c.SELLING_ROLES:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"{rep['name']} ({assignee}) cannot be assigned follow-ups: the assignee must be an active SDR, sales rep "
                "or sales manager.",
                {"field": "assignee_id", "reason": "rep_inactive" if not rep["is_active"] else "not_a_seller"},
            )
    task_id = ctx.ids.next("tasks", prefix="task_", width=4)
    ctx.db.insert(
        "tasks",
        {
            "id": task_id,
            "subject": text,
            "task_type": task_type,
            "priority": priority,
            "status": "open",
            "due_date": due,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "account_id": account_id,
            "assignee_id": assignee,
            "created_by": ctx.principal.user_id,
            "outcome": None,
            "created_at": ctx.now_iso(),
            "completed_at": None,
        },
    )
    c.record_activity(
        ctx,
        "task_scheduled",
        entity_type,
        entity_id,
        account_id,
        f"Follow-up scheduled for {due}: {text}",
        field="task_id",
        new=task_id,
    )
    return {"task": c.task_view(c.load_task(ctx, task_id))}


def list_tasks(
    ctx: ToolContext,
    *,
    status: str | None = None,
    assignee_id: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    due_before: str | None = None,
    due_after: str | None = None,
    overdue: bool | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    assignee = assignee_id or ctx.principal.user_id
    if assignee != ctx.principal.user_id:
        if not ctx.principal.has("tasks:manage_all"):
            raise ToolError(
                ErrorCode.PERMISSION_DENIED,
                "You can only list your own follow-up tasks; sales managers can list the tasks of other reps.",
                {"assignee_id": assignee, "missing_permissions": ["tasks:manage_all"], "role": ctx.principal.role},
            )
        c.load_rep(ctx, assignee)
    if (entity_type is None) != (entity_id is None):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "entity_type and entity_id must be given together.",
            {"fields": ["entity_type", "entity_id"]},
        )
    if overdue and status not in (None, "open"):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "overdue=true only applies to open tasks; it cannot be combined with another status.",
            {"fields": ["overdue", "status"]},
        )
    visible, params = c.account_visibility(ctx, "t.account_id")
    where = [visible, "t.assignee_id = :assignee"]
    params["assignee"] = assignee
    if entity_type is not None and entity_id is not None:
        c.resolve_entity(ctx, entity_type, entity_id)
        where.append("t.entity_type = :entity_type AND t.entity_id = :entity_id")
        params.update({"entity_type": entity_type, "entity_id": entity_id})
    if overdue:
        where.append("t.status = 'open' AND t.due_date < :today")
        params["today"] = c.today(ctx).isoformat()
    elif status is not None:
        where.append("t.status = :status")
        params["status"] = status
    if due_before is not None:
        where.append("t.due_date < :due_before")
        params["due_before"] = c.parse_date(due_before, "due_before").isoformat()
    if due_after is not None:
        where.append("t.due_date >= :due_after")
        params["due_after"] = c.parse_date(due_after, "due_after").isoformat()
    result = ctx.paginate(
        c.TASK_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="tasks",
        order_by="t.due_date ASC, t.id ASC",
        page=page,
        page_size=page_size,
    )
    result["tasks"] = [c.task_view(row) for row in result["tasks"]]
    return result


def complete_task(ctx: ToolContext, *, task_id: str, outcome: str | None = None) -> dict:
    task = c.load_task(ctx, task_id)
    if task["assignee_id"] != ctx.principal.user_id and not ctx.principal.has("tasks:manage_all"):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Task {task_id} is assigned to {task['assignee_name']} ({task['assignee_id']}). Only the assignee or a "
            "sales manager can complete it.",
            {"task_id": task_id, "assignee_id": task["assignee_id"], "missing_permissions": ["tasks:manage_all"], "role": ctx.principal.role},
        )
    if task["status"] != "open":
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Task {task_id} is already {task['status']}; only open tasks can be completed.",
            {"task_id": task_id, "current_status": task["status"], "requested_status": "completed", "allowed": []},
        )
    values: dict[str, Any] = {"status": "completed", "completed_at": ctx.now_iso()}
    if outcome is not None:
        values["outcome"] = c.clean_text(outcome, "outcome")
    ctx.db.update("tasks", values, {"id": task_id})
    c.record_activity(
        ctx,
        "task_completed",
        task["entity_type"],
        task["entity_id"],
        task["account_id"],
        f"Follow-up completed: {task['subject']}",
        field="task_id",
        new=task_id,
    )
    return {"task": c.task_view(c.load_task(ctx, task_id))}
