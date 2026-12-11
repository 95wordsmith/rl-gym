"""Shared helpers for the Project Management tools."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError, placeholders

OPEN_STATUSES = ("todo", "in_progress", "in_review", "blocked")
#: Workflow: todo → in_progress → in_review → done, with ``blocked`` as a side state and reopening from ``done``.
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "todo": ("in_progress", "blocked"),
    "in_progress": ("in_review", "blocked", "todo"),
    "in_review": ("done", "in_progress", "blocked"),
    "blocked": ("todo", "in_progress"),
    "done": ("todo",),
}
PRIORITY_ORDER = "CASE i.priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END"
ISSUE_KEY = re.compile(r"^([A-Z][A-Z0-9]{1,9})-([1-9][0-9]*)$")
#: Project roles ordered by what they allow: viewer (read + comment) < member (issue work) < lead (members, sprints).
PROJECT_ROLE_RANK = {"viewer": 1, "member": 2, "lead": 3}
LEAD_ELIGIBLE_ROLES = ("project_lead", "admin")

ISSUE_SELECT = """
SELECT i.*, p.name AS project_name, a.name AS assignee_name, r.name AS reporter_name, s.name AS sprint_name
FROM issues i
JOIN projects p ON p.key = i.project_key
JOIN users r ON r.id = i.reporter_id
LEFT JOIN users a ON a.id = i.assignee_id
LEFT JOIN sprints s ON s.id = i.sprint_id
"""
SUMMARY_FIELDS = (
    "key", "issue_type", "title", "status", "priority", "assignee_id", "assignee_name", "parent_key", "sprint_id", "due_date", "created_at",
)
ISSUE_FIELDS = (
    "key", "project_key", "project_name", "issue_type", "title", "description", "status", "priority", "reporter_id", "reporter_name",
    "assignee_id", "assignee_name", "parent_key", "sprint_id", "sprint_name", "due_date", "blocked_reason", "created_at", "updated_at",
    "completed_at",
)
SPRINT_SELECT = """
SELECT s.*,
       (SELECT COUNT(*) FROM issues i WHERE i.sprint_id = s.id) AS issue_count,
       (SELECT COUNT(*) FROM issues i WHERE i.sprint_id = s.id AND i.status <> 'done') AS open_issue_count
FROM sprints s
JOIN projects p ON p.key = s.project_key
"""
SPRINT_FIELDS = (
    "id", "project_key", "name", "goal", "state", "start_date", "end_date", "started_at", "completed_at", "issue_count", "open_issue_count",
)
MEMBER_SELECT = """
SELECT pm.project_key, pm.user_id, u.name, u.email, u.title, t.name AS team_name, pm.role, u.is_active, pm.added_at,
       (SELECT COUNT(*) FROM issues i WHERE i.project_key = pm.project_key AND i.assignee_id = pm.user_id AND i.status <> 'done') AS open_assigned_issues
FROM project_memberships pm
JOIN users u ON u.id = pm.user_id
LEFT JOIN teams t ON t.id = u.team_id
"""


# --------------------------------------------------------------------------- small utilities
def like_terms(query: str) -> list[str]:
    """Lower-cased LIKE patterns, one per word, with wildcards escaped."""
    terms = []
    for word in query.lower().split():
        escaped = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        terms.append(f"%{escaped}%")
    return terms


def today(ctx: ToolContext) -> str:
    return ctx.now().date().isoformat()


def clean_text(value: str, field: str, *, max_length: int) -> str:
    text = value.strip()
    if not text:
        raise ToolError(ErrorCode.VALIDATION_ERROR, f"{field} must not be empty.", {"field": field})
    if len(text) > max_length:
        raise ToolError(ErrorCode.VALIDATION_ERROR, f"{field} must be at most {max_length} characters.", {"field": field, "max_length": max_length})
    return text


def parse_date(value: str, field: str) -> str:
    """Return ``value`` as a canonical ``YYYY-MM-DD`` string or raise a validation error."""
    try:
        return date.fromisoformat(value.strip()).isoformat()
    except ValueError:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR, f"{field} must be a real calendar date in the form YYYY-MM-DD, got {value!r}.", {"field": field, "value": value}
        ) from None


def check_due_date(due_date: str, created_at: str, issue_key: str | None = None) -> str:
    """A deadline must fall on or after the day the issue was created."""
    due = parse_date(due_date, "due_date")
    created_on = created_at[:10]
    if due < created_on:
        subject = f"issue {issue_key}" if issue_key else "the issue"
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"due_date {due} is before the day {subject} was created ({created_on}); a deadline cannot be earlier than the creation date.",
            {"field": "due_date", "reason": "before_creation", "due_date": due, "created_on": created_on},
        )
    return due


# --------------------------------------------------------------------------- permissions and visibility
def is_admin(ctx: ToolContext) -> bool:
    return ctx.principal.role == "admin"


def membership_role(ctx: ToolContext, project_key: str, user_id: str | None = None) -> str | None:
    row = ctx.db.one(
        "SELECT role FROM project_memberships WHERE project_key = :p AND user_id = :u", p=project_key, u=user_id or ctx.principal.user_id
    )
    return row["role"] if row else None


def visible_projects_clause(ctx: ToolContext, alias: str = "p") -> tuple[str, dict[str, Any]]:
    """SQL condition for the projects the acting user may see: public ones plus private ones they belong to."""
    if is_admin(ctx):
        return "1 = 1", {}
    clause = (
        f"({alias}.visibility = 'public' OR EXISTS (SELECT 1 FROM project_memberships vis "
        f"WHERE vis.project_key = {alias}.key AND vis.user_id = :viewer_id))"
    )
    return clause, {"viewer_id": ctx.principal.user_id}


def load_project(ctx: ToolContext, project_key: str, *, need: str | None = None, for_write: bool = False) -> dict:
    """Fetch a project the acting user may see.

    ``need`` is the minimum project role required for the action (``viewer`` / ``member`` / ``lead``);
    administrators pass every role check. ``for_write`` additionally rejects archived projects.
    """
    key = project_key.strip().upper()
    project = ctx.db.one("SELECT * FROM projects WHERE key = :k", k=key)
    if project is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Project {key!r} was not found.", {"entity": "project", "id": key})
    role = membership_role(ctx, key)
    if project["visibility"] == "private" and role is None and not is_admin(ctx):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Project {key} is private; only its members can access it.",
            {"project_key": key, "reason": "private_project"},
        )
    if need is not None and not is_admin(ctx) and PROJECT_ROLE_RANK.get(role or "", 0) < PROJECT_ROLE_RANK[need]:
        actions = {"viewer": "comment in", "member": "create or change issues in", "lead": "manage the members and sprints of"}[need]
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"You need the project role '{need}' or higher to {actions} project {key}; your project role is {role or 'none (not a member)'}.",
            {"project_key": key, "required_project_role": need, "your_project_role": role, "reason": "insufficient_project_role"},
        )
    if for_write and project["status"] == "archived":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Project {key} is archived and read-only.",
            {"project_key": key, "reason": "project_archived"},
        )
    project["your_role"] = role
    return project


def load_issue(ctx: ToolContext, issue_key: str, *, need: str | None = None, for_write: bool = False) -> tuple[dict, dict]:
    """Fetch ``(issue, project)`` for an issue the acting user may see (same checks as :func:`load_project`)."""
    key = issue_key.strip().upper()
    match = ISSUE_KEY.match(key)
    if match is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR, f"{issue_key!r} is not a valid issue key; keys look like WEB-123.", {"field": "issue_key", "value": issue_key}
        )
    if ctx.db.one("SELECT 1 AS x FROM projects WHERE key = :k", k=match.group(1)) is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Issue {key!r} was not found.", {"entity": "issue", "id": key})
    project = load_project(ctx, match.group(1), need=need, for_write=for_write)
    issue = ctx.db.one("SELECT * FROM issues WHERE key = :k", k=key)
    if issue is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Issue {key!r} was not found.", {"entity": "issue", "id": key})
    return issue, project


def load_user(ctx: ToolContext, user_id: str) -> dict:
    user = ctx.db.get("users", user_id)
    if user is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"User {user_id!r} was not found.", {"entity": "user", "id": user_id})
    return user


def load_sprint(ctx: ToolContext, sprint_id: str, *, need: str | None = None, for_write: bool = False) -> tuple[dict, dict]:
    """Fetch ``(sprint, project)`` for a sprint of a project the acting user may see."""
    sprint = ctx.db.get("sprints", sprint_id)
    if sprint is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Sprint {sprint_id!r} was not found.", {"entity": "sprint", "id": sprint_id})
    project = load_project(ctx, sprint["project_key"], need=need, for_write=for_write)
    return sprint, project


def require_assignable(ctx: ToolContext, project_key: str, user_id: str) -> dict:
    """An assignee must be an active user who belongs to the project as member or lead."""
    user = load_user(ctx, user_id)
    if not user["is_active"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user_id}) is deactivated and cannot be assigned issues.",
            {"user_id": user_id, "reason": "user_inactive"},
        )
    role = membership_role(ctx, project_key, user_id)
    if role is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user_id}) is not a member of project {project_key}; only project members can be assigned its issues.",
            {"user_id": user_id, "project_key": project_key, "reason": "not_project_member"},
        )
    if role == "viewer":
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user_id}) is only a viewer of project {project_key}; assignees need the project role member or lead.",
            {"user_id": user_id, "project_key": project_key, "reason": "viewer_cannot_be_assigned"},
        )
    return user


def require_sprint_for_issue(ctx: ToolContext, sprint_id: str, project_key: str) -> dict:
    """A sprint an issue is planned into must belong to the issue's project and must not be closed."""
    sprint = ctx.db.get("sprints", sprint_id)
    if sprint is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Sprint {sprint_id!r} was not found.", {"entity": "sprint", "id": sprint_id})
    if sprint["project_key"] != project_key:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Sprint {sprint_id} belongs to another project, not to {project_key}; issues can only be planned into sprints of their own project.",
            {"sprint_id": sprint_id, "project_key": project_key, "reason": "sprint_project_mismatch"},
        )
    if sprint["state"] == "closed":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Sprint {sprint_id} ({sprint['name']}) is closed; issues cannot be added to a closed sprint.",
            {"sprint_id": sprint_id, "reason": "sprint_closed"},
        )
    return sprint


def normalize_labels(ctx: ToolContext, labels: list[str] | None) -> list[str]:
    """Lower-case, de-duplicate and check that every label exists in the label catalogue."""
    cleaned: list[str] = []
    for label in labels or []:
        value = label.strip().lower()
        if value and value not in cleaned:
            cleaned.append(value)
    if not cleaned:
        return []
    names, params = placeholders("lb", cleaned)
    known = {row["name"] for row in ctx.db.query(f"SELECT name FROM labels WHERE name IN ({names})", params)}
    unknown = [label for label in cleaned if label not in known]
    if unknown:
        available = [row["name"] for row in ctx.db.query("SELECT name FROM labels ORDER BY name")]
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"Unknown label(s): {', '.join(unknown)}. Labels come from a fixed catalogue; see list_labels.",
            {"entity": "label", "id": unknown[0], "unknown": unknown, "available": available},
        )
    return cleaned


# --------------------------------------------------------------------------- views
def labels_for(ctx: ToolContext, issue_keys: list[str]) -> dict[str, list[str]]:
    if not issue_keys:
        return {}
    names, params = placeholders("ik", issue_keys)
    rows = ctx.db.query(f"SELECT issue_key, label FROM issue_labels WHERE issue_key IN ({names}) ORDER BY label", params)
    result: dict[str, list[str]] = {key: [] for key in issue_keys}
    for row in rows:
        result[row["issue_key"]].append(row["label"])
    return result


def summaries(ctx: ToolContext, rows: list[dict]) -> list[dict]:
    labels = labels_for(ctx, [row["key"] for row in rows])
    return [{**{field: row[field] for field in SUMMARY_FIELDS}, "labels": labels.get(row["key"], [])} for row in rows]


def issue_view(ctx: ToolContext, issue_key: str) -> dict:
    row = ctx.db.one(ISSUE_SELECT + " WHERE i.key = :k", k=issue_key)
    assert row is not None
    return {**{field: row[field] for field in ISSUE_FIELDS}, "labels": labels_for(ctx, [issue_key])[issue_key]}


def sprint_view(ctx: ToolContext, sprint_id: str) -> dict:
    row = ctx.db.one(SPRINT_SELECT + " WHERE s.id = :id", id=sprint_id)
    assert row is not None
    return {field: row[field] for field in SPRINT_FIELDS}


def member_view(row: dict) -> dict:
    return {**row, "is_active": bool(row["is_active"])}


def member_row(ctx: ToolContext, project_key: str, user_id: str) -> dict:
    row = ctx.db.one(MEMBER_SELECT + " WHERE pm.project_key = :p AND pm.user_id = :u", p=project_key, u=user_id)
    assert row is not None
    return member_view(row)


def comment_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "issue_key": row["issue_key"],
        "author_id": row["author_id"],
        "author_name": row.get("author_name"),
        "body": row["body"],
        "created_at": row["created_at"],
    }


def open_issues_of(ctx: ToolContext, project_key: str, user_id: str) -> list[str]:
    """Keys of the unfinished issues assigned to ``user_id`` in ``project_key`` (ordered by number)."""
    rows = ctx.db.query(
        "SELECT key FROM issues WHERE project_key = :p AND assignee_id = :u AND status <> 'done' ORDER BY number", p=project_key, u=user_id
    )
    return [row["key"] for row in rows]


def open_subtasks(ctx: ToolContext, issue_key: str) -> list[dict]:
    return ctx.db.query(
        "SELECT key, title, status FROM issues WHERE parent_key = :k AND status <> 'done' ORDER BY number", k=issue_key
    )


# --------------------------------------------------------------------------- mutations
def record(ctx: ToolContext, project_key: str, action: str, *, issue_key: str | None = None, field: str | None = None, old: Any = None, new: Any = None) -> None:
    """Write the activity-log row every mutation must leave behind."""
    ctx.audit(
        "activity_log",
        {
            "id": ctx.ids.next_int("activity_log"),
            "project_key": project_key,
            "issue_key": issue_key,
            "actor_id": ctx.principal.user_id,
            "action": action,
            "field": field,
            "old_value": None if old is None else str(old),
            "new_value": None if new is None else str(new),
            "created_at": ctx.now_iso(),
        },
    )


def touch(ctx: ToolContext, issue_key: str, **values: Any) -> None:
    ctx.db.update("issues", {**values, "updated_at": ctx.now_iso()}, {"key": issue_key})


def next_issue_key(ctx: ToolContext, project_key: str) -> tuple[str, int]:
    """Deterministic ``PROJ-123`` key: the project's counter continues after its highest existing number."""
    prefix = f"{project_key}-"
    number = ctx.ids.next_int(f"issues:{project_key}", table="issues", column="key", prefix=prefix)
    return f"{prefix}{number}", number


def insert_issue(
    ctx: ToolContext,
    project_key: str,
    *,
    issue_type: str,
    title: str,
    description: str | None,
    priority: str,
    assignee_id: str | None,
    labels: list[str],
    due_date: str | None,
    sprint_id: str | None,
    parent_key: str | None,
) -> str:
    """Validate the shared creation rules, insert the issue with its labels and audit rows, return the new key."""
    clean_title = clean_text(title, "title", max_length=200)
    now = ctx.now_iso()
    if assignee_id is not None:
        ctx.require("issues:assign", message="Your role may create issues but not assign them; omit assignee_id.")
        require_assignable(ctx, project_key, assignee_id)
    clean_labels = normalize_labels(ctx, labels)
    due = check_due_date(due_date, now) if due_date is not None else None
    if sprint_id is not None:
        require_sprint_for_issue(ctx, sprint_id, project_key)
    issue_key, number = next_issue_key(ctx, project_key)
    ctx.db.insert(
        "issues",
        {
            "key": issue_key,
            "project_key": project_key,
            "number": number,
            "issue_type": issue_type,
            "title": clean_title,
            "description": (description or "").strip(),
            "status": "todo",
            "priority": priority,
            "reporter_id": ctx.principal.user_id,
            "assignee_id": assignee_id,
            "parent_key": parent_key,
            "sprint_id": sprint_id,
            "due_date": due,
            "blocked_reason": None,
            "created_at": now,
            "updated_at": now,
            "completed_at": None,
        },
    )
    record(ctx, project_key, "created", issue_key=issue_key, field="parent_key" if parent_key else None, new=parent_key)
    if assignee_id is not None:
        record(ctx, project_key, "assigned", issue_key=issue_key, field="assignee_id", new=assignee_id)
    for label in clean_labels:
        ctx.db.insert("issue_labels", {"issue_key": issue_key, "label": label})
    return issue_key


def insert_comment(ctx: ToolContext, issue: dict, body: str) -> dict:
    text = clean_text(body, "body", max_length=4000)
    comment = {
        "id": ctx.ids.next("comments", prefix="cmt_"),
        "issue_key": issue["key"],
        "author_id": ctx.principal.user_id,
        "body": text,
        "created_at": ctx.now_iso(),
    }
    ctx.db.insert("comments", comment)
    touch(ctx, issue["key"])
    record(ctx, issue["project_key"], "comment_added", issue_key=issue["key"], field="comment_id", new=comment["id"])
    return comment_view({**comment, "author_name": ctx.principal.record.get("name")})


def apply_status_change(ctx: ToolContext, issue: dict, target: str, blocked_reason: str | None) -> str:
    """Validate and apply a workflow transition. Returns the previous status."""
    key, current = issue["key"], issue["status"]
    base = {"issue_key": key, "current_status": current, "requested_status": target}
    if target == current:
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Issue {key} is already in status {current}.",
            {**base, "allowed": list(TRANSITIONS[current]), "reason": "same_status"},
        )
    if target not in TRANSITIONS[current]:
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot move issue {key} from {current} to {target}; allowed from {current}: {', '.join(TRANSITIONS[current])}.",
            {**base, "allowed": list(TRANSITIONS[current]), "reason": "not_allowed"},
        )
    reason = (blocked_reason or "").strip()
    if target == "blocked" and not reason:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "blocked_reason is required when an issue is moved to blocked.",
            {"field": "blocked_reason", "reason": "blocked_reason_required"},
        )
    if target != "blocked" and blocked_reason is not None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "blocked_reason may only be given when the new status is blocked.",
            {"field": "blocked_reason", "reason": "blocked_reason_not_allowed"},
        )
    if target == "done":
        pending = open_subtasks(ctx, key)
        if pending:
            raise ToolError(
                ErrorCode.INVALID_TRANSITION,
                f"Issue {key} cannot be done while it has {len(pending)} open subtask(s): {', '.join(row['key'] for row in pending)}. Finish them first.",
                {**base, "reason": "open_subtasks", "open_subtasks": pending},
            )
    if current == "done" and issue["parent_key"]:
        parent = ctx.db.one("SELECT key, status FROM issues WHERE key = :k", k=issue["parent_key"])
        if parent is not None and parent["status"] == "done":
            raise ToolError(
                ErrorCode.INVALID_TRANSITION,
                f"Subtask {key} cannot be reopened while its parent {parent['key']} is done. Reopen the parent first.",
                {**base, "reason": "parent_done", "parent_key": parent["key"]},
            )
    if current == "done" and issue["sprint_id"]:
        sprint = ctx.db.get("sprints", issue["sprint_id"])
        if sprint is not None and sprint["state"] == "closed":
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Issue {key} belongs to the closed sprint {sprint['id']} ({sprint['name']}), and a closed sprint may only contain done "
                "issues. Move the issue to the backlog or to an open sprint with update_issue first, then reopen it.",
                {**base, "reason": "in_closed_sprint", "sprint_id": sprint["id"]},
            )
    values: dict[str, Any] = {"status": target, "blocked_reason": reason if target == "blocked" else None}
    if target == "done":
        values["completed_at"] = ctx.now_iso()
    elif current == "done":
        values["completed_at"] = None
    touch(ctx, key, **values)
    record(ctx, issue["project_key"], "status_changed", issue_key=key, field="status", old=current, new=target)
    return current
