"""Issue tools: tasks, bugs, stories and subtasks."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

_UNSET = object()
_SORT_COLUMNS = {
    "created_at": "i.created_at",
    "updated_at": "i.updated_at",
    "priority": c.PRIORITY_ORDER,
    "due_date": "CASE WHEN i.due_date IS NULL THEN 1 ELSE 0 END, i.due_date",
}
_DEFAULT_ORDER = {"created_at": "desc", "updated_at": "desc", "priority": "asc", "due_date": "asc"}


def _status_clause(status: str, params: dict) -> str:
    if status == "open":
        return "i.status <> 'done'"
    params["status"] = status
    return "i.status = :status"


def list_issues(
    ctx: ToolContext,
    *,
    project_key: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    issue_type: str | None = None,
    assignee_id: str | None = None,
    unassigned: bool | None = None,
    label: str | None = None,
    sprint_id: str | None = None,
    backlog: bool | None = None,
    parent_key: str | None = None,
    overdue: bool | None = None,
    sort_by: str = "created_at",
    sort_order: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    if unassigned and assignee_id:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Use either assignee_id or unassigned=true, not both.", {"fields": ["assignee_id", "unassigned"]})
    if backlog and sprint_id:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Use either sprint_id or backlog=true, not both.", {"fields": ["sprint_id", "backlog"]})
    visible, params = c.visible_projects_clause(ctx)
    where = [visible]
    if project_key is not None:
        project = c.load_project(ctx, project_key)
        where.append("i.project_key = :project_key")
        params["project_key"] = project["key"]
    if status:
        where.append(_status_clause(status, params))
    if priority:
        where.append("i.priority = :priority")
        params["priority"] = priority
    if issue_type:
        where.append("i.issue_type = :issue_type")
        params["issue_type"] = issue_type
    if assignee_id:
        c.load_user(ctx, assignee_id)
        where.append("i.assignee_id = :assignee_id")
        params["assignee_id"] = assignee_id
    if unassigned:
        where.append("i.assignee_id IS NULL")
    if label is not None:
        names = c.normalize_labels(ctx, [label])
        if not names:
            raise ToolError(ErrorCode.VALIDATION_ERROR, "label must not be blank.", {"field": "label"})
        where.append("EXISTS (SELECT 1 FROM issue_labels il WHERE il.issue_key = i.key AND il.label = :label)")
        params["label"] = names[0]
    if sprint_id:
        sprint, _project = c.load_sprint(ctx, sprint_id)
        where.append("i.sprint_id = :sprint_id")
        params["sprint_id"] = sprint["id"]
    if backlog:
        where.append("i.sprint_id IS NULL AND i.parent_key IS NULL AND i.status <> 'done'")
    if parent_key:
        parent, _project = c.load_issue(ctx, parent_key)
        where.append("i.parent_key = :parent_key")
        params["parent_key"] = parent["key"]
    if overdue:
        where.append("i.status <> 'done' AND i.due_date IS NOT NULL AND i.due_date < :today")
        params["today"] = c.today(ctx)
    direction = "ASC" if (sort_order or _DEFAULT_ORDER[sort_by]) == "asc" else "DESC"
    result = ctx.paginate(
        c.ISSUE_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="issues",
        order_by=f"{_SORT_COLUMNS[sort_by]} {direction}, i.project_key ASC, i.number ASC",
        page=page,
        page_size=page_size,
    )
    result["issues"] = c.summaries(ctx, result["issues"])
    return result


def search_issues(
    ctx: ToolContext,
    *,
    query: str,
    project_key: str | None = None,
    status: str | None = None,
    issue_type: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    terms = c.like_terms(query)
    if not terms:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
    visible, params = c.visible_projects_clause(ctx)
    where = [visible]
    for index, term in enumerate(terms):
        name = f"q{index}"
        params[name] = term
        where.append(
            f"(LOWER(i.key) LIKE :{name} ESCAPE '\\' OR LOWER(i.title) LIKE :{name} ESCAPE '\\' OR LOWER(i.description) LIKE :{name} ESCAPE '\\' "
            f"OR EXISTS (SELECT 1 FROM comments cm WHERE cm.issue_key = i.key AND LOWER(cm.body) LIKE :{name} ESCAPE '\\') "
            f"OR EXISTS (SELECT 1 FROM attachments at WHERE at.issue_key = i.key AND LOWER(at.filename) LIKE :{name} ESCAPE '\\'))"
        )
    if project_key is not None:
        project = c.load_project(ctx, project_key)
        where.append("i.project_key = :project_key")
        params["project_key"] = project["key"]
    if status:
        where.append(_status_clause(status, params))
    if issue_type:
        where.append("i.issue_type = :issue_type")
        params["issue_type"] = issue_type
    result = ctx.paginate(
        c.ISSUE_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="issues",
        order_by="i.created_at DESC, i.project_key ASC, i.number ASC",
        page=page,
        page_size=page_size,
    )
    result["issues"] = c.summaries(ctx, result["issues"])
    return result


def get_issue(ctx: ToolContext, *, issue_key: str, include_comments: bool = True, include_activity: bool = False) -> dict:
    issue, _project = c.load_issue(ctx, issue_key)
    key = issue["key"]
    result: dict = {
        "issue": c.issue_view(ctx, key),
        "subtasks": ctx.db.query(
            "SELECT i.key, i.title, i.status, i.priority, i.assignee_id, a.name AS assignee_name, i.due_date FROM issues i "
            "LEFT JOIN users a ON a.id = i.assignee_id WHERE i.parent_key = :k ORDER BY i.number",
            k=key,
        ),
        "attachments": ctx.db.query(
            "SELECT at.id, at.filename, at.content_type, at.size_bytes, at.uploaded_by, u.name AS uploaded_by_name, at.created_at "
            "FROM attachments at JOIN users u ON u.id = at.uploaded_by WHERE at.issue_key = :k ORDER BY at.created_at, at.id",
            k=key,
        ),
    }
    if include_comments:
        rows = ctx.db.query(
            "SELECT cm.*, u.name AS author_name FROM comments cm JOIN users u ON u.id = cm.author_id "
            "WHERE cm.issue_key = :k ORDER BY cm.created_at, cm.id",
            k=key,
        )
        result["comments"] = [c.comment_view(row) for row in rows]
    if include_activity:
        result["activity"] = ctx.db.query(
            "SELECT id, actor_id, action, field, old_value, new_value, created_at FROM activity_log WHERE issue_key = :k ORDER BY id", k=key
        )
    return result


def create_issue(
    ctx: ToolContext,
    *,
    project_key: str,
    title: str,
    issue_type: str = "task",
    description: str | None = None,
    priority: str = "medium",
    assignee_id: str | None = None,
    labels: list[str] | None = None,
    due_date: str | None = None,
    sprint_id: str | None = None,
) -> dict:
    project = c.load_project(ctx, project_key, need="member", for_write=True)
    issue_key = c.insert_issue(
        ctx,
        project["key"],
        issue_type=issue_type,
        title=title,
        description=description,
        priority=priority,
        assignee_id=assignee_id,
        labels=labels or [],
        due_date=due_date,
        sprint_id=sprint_id,
        parent_key=None,
    )
    return {"issue": c.issue_view(ctx, issue_key)}


def create_subtask(
    ctx: ToolContext,
    *,
    parent_key: str,
    title: str,
    description: str | None = None,
    priority: str | None = None,
    assignee_id: str | None = None,
    labels: list[str] | None = None,
    due_date: str | None = None,
) -> dict:
    parent, project = c.load_issue(ctx, parent_key, need="member", for_write=True)
    if parent["parent_key"] is not None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Issue {parent['key']} is itself a subtask of {parent['parent_key']}; subtasks cannot have subtasks.",
            {"parent_key": parent["key"], "reason": "nested_subtask"},
        )
    if parent["status"] == "done":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Issue {parent['key']} is done; a done issue cannot receive new open subtasks. Reopen it first.",
            {"parent_key": parent["key"], "reason": "parent_done"},
        )
    issue_key = c.insert_issue(
        ctx,
        project["key"],
        issue_type="subtask",
        title=title,
        description=description,
        priority=priority or parent["priority"],
        assignee_id=assignee_id,
        labels=labels or [],
        due_date=due_date,
        sprint_id=None,
        parent_key=parent["key"],
    )
    return {"issue": c.issue_view(ctx, issue_key)}


def update_issue(
    ctx: ToolContext,
    *,
    issue_key: str,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    due_date=_UNSET,
    sprint_id=_UNSET,
    add_labels: list[str] | None = None,
    remove_labels: list[str] | None = None,
) -> dict:
    if title is None and description is None and priority is None and due_date is _UNSET and sprint_id is _UNSET and not add_labels and not remove_labels:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Nothing to update: provide at least one of title, description, priority, due_date, sprint_id, add_labels, remove_labels.",
            {"reason": "no_changes"},
        )
    issue, project = c.load_issue(ctx, issue_key, need="member", for_write=True)
    key = issue["key"]
    values: dict = {}
    changes: list[tuple[str, object, object]] = []
    if title is not None:
        new_title = c.clean_text(title, "title", max_length=200)
        if new_title != issue["title"]:
            values["title"] = new_title
            changes.append(("title", issue["title"], new_title))
    if description is not None and description.strip() != issue["description"]:
        values["description"] = description.strip()
        changes.append(("description", None, None))
    if priority is not None and priority != issue["priority"]:
        values["priority"] = priority
        changes.append(("priority", issue["priority"], priority))
    if due_date is not _UNSET:
        new_due = c.check_due_date(due_date, issue["created_at"], key) if due_date is not None else None
        if new_due != issue["due_date"]:
            values["due_date"] = new_due
            changes.append(("due_date", issue["due_date"], new_due))
    if sprint_id is not _UNSET:
        if issue["parent_key"] is not None:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Issue {key} is a subtask; subtasks are not planned into sprints themselves, they follow their parent {issue['parent_key']}.",
                {"issue_key": key, "reason": "subtask_has_no_sprint", "parent_key": issue["parent_key"]},
            )
        if sprint_id is not None:
            c.require_sprint_for_issue(ctx, sprint_id, project["key"])
        if sprint_id != issue["sprint_id"]:
            values["sprint_id"] = sprint_id
            changes.append(("sprint_id", issue["sprint_id"], sprint_id))
    wanted_add = c.normalize_labels(ctx, add_labels)
    wanted_remove = c.normalize_labels(ctx, remove_labels)
    both = [label for label in wanted_add if label in wanted_remove]
    if both:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR, f"Label(s) {', '.join(both)} appear in both add_labels and remove_labels.", {"labels": both, "reason": "label_conflict"}
        )
    existing = c.labels_for(ctx, [key])[key]
    added = [label for label in wanted_add if label not in existing]
    removed = [label for label in wanted_remove if label in existing]
    if values or added or removed:
        c.touch(ctx, key, **values)
    for field, old, new in changes:
        c.record(ctx, project["key"], "updated", issue_key=key, field=field, old=old, new=new)
    for label in added:
        ctx.db.insert("issue_labels", {"issue_key": key, "label": label})
        c.record(ctx, project["key"], "label_added", issue_key=key, field="label", new=label)
    for label in removed:
        ctx.db.delete("issue_labels", {"issue_key": key, "label": label})
        c.record(ctx, project["key"], "label_removed", issue_key=key, field="label", old=label)
    changed_fields = [field for field, _old, _new in changes] + (["labels"] if added or removed else [])
    return {"issue": c.issue_view(ctx, key), "changed_fields": changed_fields}


def update_issue_status(ctx: ToolContext, *, issue_key: str, status: str, blocked_reason: str | None = None, comment: str | None = None) -> dict:
    issue, _project = c.load_issue(ctx, issue_key, need="member", for_write=True)
    previous = c.apply_status_change(ctx, issue, status, blocked_reason)
    result: dict = {"previous_status": previous}
    if comment is not None:
        result["comment"] = c.insert_comment(ctx, issue, comment)
    result["issue"] = c.issue_view(ctx, issue["key"])
    return result


def assign_issue(ctx: ToolContext, *, issue_key: str, assignee_id: str | None) -> dict:
    issue, project = c.load_issue(ctx, issue_key, need="member", for_write=True)
    key = issue["key"]
    previous = issue["assignee_id"]
    if assignee_id is not None:
        c.require_assignable(ctx, project["key"], assignee_id)
    changed = assignee_id != previous
    if changed:
        c.touch(ctx, key, assignee_id=assignee_id)
        c.record(ctx, project["key"], "assigned" if assignee_id else "unassigned", issue_key=key, field="assignee_id", old=previous, new=assignee_id)
    return {"issue": c.issue_view(ctx, key), "previous_assignee_id": previous, "changed": changed}


def add_comment(ctx: ToolContext, *, issue_key: str, body: str) -> dict:
    issue, _project = c.load_issue(ctx, issue_key, need="viewer", for_write=True)
    return {"comment": c.insert_comment(ctx, issue, body)}
