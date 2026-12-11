"""Tool implementations of the example gym.

Every tool is a plain function ``tool(ctx, **arguments) -> dict``. The platform has already validated the
arguments against ``tools.json`` and checked the tool's ``permissions`` before calling it, runs it inside a
transaction (rolled back when it raises) and validates the return value against the output schema.

Raise the standard errors from ``rlgym_sdk`` (``not_found``, ``conflict``, ``invalid_transition``,
``validation_error``, ``permission_denied``); anything else is reported to the model as INTERNAL_ERROR.
"""

from __future__ import annotations

from rlgym_sdk import ToolContext, conflict, invalid_transition, not_found, validation_error

# status -> statuses it may move to
TRANSITIONS = {
    "open": {"in_progress", "done"},
    "in_progress": {"open", "done"},
    "done": {"open"},  # reopen first; a finished task cannot jump straight back to "in progress"
}

TASK_COLUMNS = "t.id, t.list_id, l.name AS list_name, t.title, t.notes, t.status, t.priority, t.assignee_id, u.name AS assignee_name, t.due_date, t.created_at, t.updated_at, t.completed_at"
TASK_FROM = "FROM tasks t JOIN lists l ON l.id = t.list_id LEFT JOIN users u ON u.id = t.assignee_id"


def _task(ctx: ToolContext, task_id: str) -> dict:
    row = ctx.db.one(f"SELECT {TASK_COLUMNS} {TASK_FROM} WHERE t.id = :id", id=task_id)
    if row is None:
        raise not_found("task", task_id)
    return row


def _writable_task(ctx: ToolContext, task_id: str) -> dict:
    task = _task(ctx, task_id)
    if ctx.db.scalar("SELECT archived FROM lists WHERE id = :id", id=task["list_id"]):
        raise conflict(f"Task {task_id} belongs to the archived list '{task['list_name']}' and cannot be changed.", list_id=task["list_id"])
    return task


def _event(ctx: ToolContext, task_id: str, event_type: str, old: str | None, new: str | None) -> None:
    ctx.db.insert(
        "task_events",
        {
            "id": ctx.ids.next_int("task_events"),
            "task_id": task_id,
            "actor_id": ctx.principal.user_id,
            "event_type": event_type,
            "old_value": old,
            "new_value": new,
            "created_at": ctx.now_iso(),
        },
    )


# ------------------------------------------------------------------------------------------------ read
def list_lists(ctx: ToolContext, *, include_archived: bool = False) -> dict:
    rows = ctx.db.query(
        """
        SELECT l.id, l.name, l.description, l.archived, o.name AS owner_name,
               (SELECT COUNT(*) FROM tasks t WHERE t.list_id = l.id AND t.status != 'done') AS open_tasks
        FROM lists l JOIN users o ON o.id = l.owner_id
        WHERE (:all = 1 OR l.archived = 0)
        ORDER BY l.name
        """,
        all=1 if include_archived else 0,
    )
    for row in rows:
        row["archived"] = bool(row["archived"])
    return {"lists": rows}


def search_users(ctx: ToolContext, *, query: str | None = None, active_only: bool = True) -> dict:
    rows = ctx.db.query(
        """
        SELECT id, name, email, role, active FROM users
        WHERE (:q IS NULL OR lower(name) LIKE :like OR lower(email) LIKE :like) AND (:active = 0 OR active = 1)
        ORDER BY name, id
        """,
        q=query,
        like=f"%{(query or '').lower()}%",
        active=1 if active_only else 0,
    )
    for row in rows:
        row["active"] = bool(row["active"])
    return {"users": rows}


def search_tasks(
    ctx: ToolContext,
    *,
    query: str | None = None,
    list_id: str | None = None,
    status: str | None = None,
    assignee_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    if list_id is not None and ctx.db.get("lists", list_id) is None:
        raise not_found("list", list_id)
    result = ctx.paginate(
        f"""
        SELECT {TASK_COLUMNS} {TASK_FROM}
        WHERE (:q IS NULL OR lower(t.title) LIKE :like OR lower(t.notes) LIKE :like)
          AND (:list_id IS NULL OR t.list_id = :list_id)
          AND (:status IS NULL OR t.status = :status)
          AND (:assignee IS NULL OR t.assignee_id = :assignee)
        """,
        {"q": query, "like": f"%{(query or '').lower()}%", "list_id": list_id, "status": status, "assignee": assignee_id},
        key="tasks",
        order_by="t.due_date IS NULL, t.due_date, t.id",
        page=page,
        page_size=page_size,
    )
    return result


def get_task(ctx: ToolContext, *, task_id: str) -> dict:
    task = _task(ctx, task_id)
    events = ctx.db.query(
        "SELECT e.event_type, e.old_value, e.new_value, e.created_at, u.name AS actor_name FROM task_events e JOIN users u ON u.id = e.actor_id WHERE e.task_id = :id ORDER BY e.id",
        id=task_id,
    )
    return {"task": task, "events": events}


# ----------------------------------------------------------------------------------------------- write
def create_task(
    ctx: ToolContext,
    *,
    list_id: str,
    title: str,
    notes: str = "",
    priority: str = "normal",
    assignee_id: str | None = None,
    due_date: str | None = None,
) -> dict:
    title = title.strip()
    if not title:
        raise validation_error("title must not be blank.", field="title")
    todo_list = ctx.db.get("lists", list_id)
    if todo_list is None:
        raise not_found("list", list_id)
    if todo_list["archived"]:
        raise conflict(f"The list '{todo_list['name']}' is archived; new tasks cannot be added.", list_id=list_id)
    if assignee_id is not None:
        _assignable(ctx, assignee_id)
    task_id = ctx.ids.next("tasks", prefix="TD-")
    now = ctx.now_iso()
    ctx.db.insert(
        "tasks",
        {
            "id": task_id, "list_id": list_id, "title": title, "notes": notes, "status": "open", "priority": priority,
            "assignee_id": assignee_id, "due_date": due_date, "created_by": ctx.principal.user_id, "created_at": now,
            "updated_at": now, "completed_at": None,
        },
    )
    _event(ctx, task_id, "created", None, title)
    return {"task": _task(ctx, task_id)}


def update_task_status(ctx: ToolContext, *, task_id: str, status: str) -> dict:
    task = _writable_task(ctx, task_id)
    previous = task["status"]
    if previous == status:
        return {"task": task, "previous_status": previous, "changed": False}
    if status not in TRANSITIONS[previous]:
        raise invalid_transition(
            f"A task cannot go from '{previous}' to '{status}'.",
            current_status=previous,
            allowed=sorted(TRANSITIONS[previous]),
        )
    now = ctx.now_iso()
    ctx.db.update("tasks", {"status": status, "updated_at": now, "completed_at": now if status == "done" else None}, {"id": task_id})
    _event(ctx, task_id, "status_changed", previous, status)
    return {"task": _task(ctx, task_id), "previous_status": previous, "changed": True}


def _assignable(ctx: ToolContext, user_id: str) -> dict:
    user = ctx.db.get("users", user_id)
    if user is None:
        raise not_found("user", user_id)
    if not user["active"]:
        raise conflict(f"{user['name']} is no longer active and cannot be assigned tasks.", user_id=user_id)
    if user["role"] == "viewer":
        raise conflict(f"{user['name']} has read-only access and cannot be assigned tasks.", user_id=user_id)
    return user


def assign_task(ctx: ToolContext, *, task_id: str, assignee_id: str | None) -> dict:
    task = _writable_task(ctx, task_id)
    previous = task["assignee_id"]
    if previous == assignee_id:
        return {"task": task, "previous_assignee_id": previous, "changed": False}
    if assignee_id is not None:
        _assignable(ctx, assignee_id)
    ctx.db.update("tasks", {"assignee_id": assignee_id, "updated_at": ctx.now_iso()}, {"id": task_id})
    _event(ctx, task_id, "assigned", previous, assignee_id)
    return {"task": _task(ctx, task_id), "previous_assignee_id": previous, "changed": True}
