"""Shared helpers for the Helpdesk tools."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError, parse_iso, placeholders, to_iso

ACTIVE_STATUSES = ("new", "open", "pending")
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "new": ("open",),
    "open": ("pending", "solved"),
    "pending": ("open", "solved"),
    "solved": ("closed", "open"),
    "closed": (),
}
PRIORITY_RANK = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
TAG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")

TICKET_SELECT = """
SELECT t.*, c.name AS customer_name, g.name AS group_name, a.name AS assignee_name
FROM tickets t
JOIN customers c ON c.id = t.customer_id
LEFT JOIN groups g ON g.id = t.group_id
LEFT JOIN support_agents a ON a.id = t.assignee_id
"""


def like_terms(query: str) -> list[str]:
    """Lower-cased LIKE patterns, one per word, with wildcards escaped."""
    terms = []
    for word in query.lower().split():
        escaped = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        terms.append(f"%{escaped}%")
    return terms


def my_group_ids(ctx: ToolContext) -> set[str]:
    rows = ctx.db.query("SELECT group_id FROM agent_groups WHERE agent_id = :a", a=ctx.principal.user_id)
    return {row["group_id"] for row in rows}


def hidden_group_ids(ctx: ToolContext) -> list[str]:
    """Restricted groups whose tickets the acting agent may not see."""
    if ctx.principal.role == "admin":
        return []
    mine = my_group_ids(ctx)
    rows = ctx.db.query("SELECT id FROM groups WHERE is_restricted = 1 ORDER BY id")
    return [row["id"] for row in rows if row["id"] not in mine]


def visibility_clause(ctx: ToolContext, alias: str = "t") -> tuple[str, dict[str, Any]]:
    hidden = hidden_group_ids(ctx)
    if not hidden:
        return "1 = 1", {}
    names, params = placeholders("hg", hidden)
    return f"({alias}.group_id IS NULL OR {alias}.group_id NOT IN ({names}))", params


def tags_for(ctx: ToolContext, ticket_ids: list[str]) -> dict[str, list[str]]:
    if not ticket_ids:
        return {}
    names, params = placeholders("tid", ticket_ids)
    rows = ctx.db.query(f"SELECT ticket_id, tag FROM ticket_tags WHERE ticket_id IN ({names}) ORDER BY tag", params)
    result: dict[str, list[str]] = {ticket_id: [] for ticket_id in ticket_ids}
    for row in rows:
        result[row["ticket_id"]].append(row["tag"])
    return result


SUMMARY_FIELDS = (
    "id", "subject", "status", "priority", "customer_id", "customer_name", "group_id", "group_name",
    "assignee_id", "assignee_name", "created_at", "updated_at", "sla_due_at",
)
TICKET_FIELDS = (
    "id", "subject", "description", "status", "priority", "channel", "customer_id", "customer_name", "group_id",
    "group_name", "assignee_id", "assignee_name", "created_at", "updated_at", "sla_due_at", "solved_at", "closed_at",
)


def summaries(ctx: ToolContext, rows: list[dict]) -> list[dict]:
    tags = tags_for(ctx, [row["id"] for row in rows])
    return [{**{field: row[field] for field in SUMMARY_FIELDS}, "tags": tags.get(row["id"], [])} for row in rows]


def ticket_view(ctx: ToolContext, ticket_id: str) -> dict:
    row = ctx.db.one(TICKET_SELECT + " WHERE t.id = :id", id=ticket_id)
    assert row is not None
    return {**{field: row[field] for field in TICKET_FIELDS}, "tags": tags_for(ctx, [ticket_id])[ticket_id]}


def load_ticket(ctx: ToolContext, ticket_id: str, *, for_write: bool = False) -> dict:
    """Fetch a ticket the acting agent may access; optionally require that it is still mutable."""
    row = ctx.db.one("SELECT * FROM tickets WHERE id = :id", id=ticket_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Ticket {ticket_id!r} was not found.", {"entity": "ticket", "id": ticket_id})
    if row["group_id"] in hidden_group_ids(ctx):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Ticket {ticket_id} belongs to a restricted group you are not a member of.",
            {"ticket_id": ticket_id, "group_id": row["group_id"]},
        )
    if for_write and row["status"] == "closed":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Ticket {ticket_id} is closed and can no longer be modified.",
            {"ticket_id": ticket_id, "current_status": "closed"},
        )
    return row


def record_event(ctx: ToolContext, ticket_id: str, event_type: str, field: str | None = None, old: Any = None, new: Any = None) -> None:
    """Write the audit-trail row every ticket mutation must leave behind."""
    ctx.audit(
        "ticket_events",
        {
            "id": ctx.ids.next_int("ticket_events"),
            "ticket_id": ticket_id,
            "actor_id": ctx.principal.user_id,
            "event_type": event_type,
            "field": field,
            "old_value": None if old is None else str(old),
            "new_value": None if new is None else str(new),
            "created_at": ctx.now_iso(),
        },
    )


def touch(ctx: ToolContext, ticket_id: str, **values: Any) -> None:
    ctx.db.update("tickets", {**values, "updated_at": ctx.now_iso()}, {"id": ticket_id})


def sla_due_at(ctx: ToolContext, priority: str, created_at: str) -> str:
    minutes = ctx.db.scalar("SELECT resolution_minutes FROM sla_policies WHERE priority = :p", p=priority)
    return to_iso(parse_iso(created_at) + timedelta(minutes=int(minutes)))


def apply_status_change(ctx: ToolContext, ticket: dict, target: str) -> str:
    """Validate and apply a status transition. Returns the previous status."""
    current = ticket["status"]
    if current == "closed":
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot move a closed ticket to {target}. Closed tickets are immutable.",
            {"ticket_id": ticket["id"], "current_status": current, "requested_status": target, "allowed": []},
        )
    allowed = TRANSITIONS[current]
    if target not in allowed:
        hint = "it is already in that status" if target == current else f"allowed from {current}: {', '.join(allowed)}"
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot move ticket {ticket['id']} from {current} to {target} ({hint}).",
            {"ticket_id": ticket["id"], "current_status": current, "requested_status": target, "allowed": list(allowed)},
        )
    now = ctx.now_iso()
    values: dict[str, Any] = {"status": target}
    if target == "solved":
        values["solved_at"] = now
    elif target == "closed":
        values["closed_at"] = now
    elif target == "open" and current == "solved":
        values["solved_at"] = None
    touch(ctx, ticket["id"], **values)
    record_event(ctx, ticket["id"], "status_changed", "status", current, target)
    return current


def add_comment(ctx: ToolContext, ticket_id: str, body: str, *, is_public: bool) -> dict:
    text = body.strip()
    if not text:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "body must not be empty.", {"field": "body"})
    comment = {
        "id": ctx.ids.next("ticket_comments", prefix="cmt_"),
        "ticket_id": ticket_id,
        "author_type": "agent",
        "author_id": ctx.principal.user_id,
        "body": text,
        "is_public": 1 if is_public else 0,
        "created_at": ctx.now_iso(),
    }
    ctx.db.insert("ticket_comments", comment)
    touch(ctx, ticket_id)
    record_event(ctx, ticket_id, "comment_added", "is_public", None, "public" if is_public else "internal")
    return comment_view({**comment, "author_name": ctx.principal.record.get("name")})


def comment_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "ticket_id": row["ticket_id"],
        "author_type": row["author_type"],
        "author_id": row["author_id"],
        "author_name": row.get("author_name"),
        "body": row["body"],
        "is_public": bool(row["is_public"]),
        "created_at": row["created_at"],
    }


def normalize_tags(tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    for tag in tags:
        value = tag.strip().lower()
        if not TAG_PATTERN.match(value):
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Invalid tag {tag!r}: use lowercase letters, digits, '-' or '_' (max 40 characters).",
                {"tag": tag},
            )
        if value not in cleaned:
            cleaned.append(value)
    return cleaned


def require_group(ctx: ToolContext, group_id: str) -> dict:
    group = ctx.db.get("groups", group_id)
    if group is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Group {group_id!r} was not found.", {"entity": "group", "id": group_id})
    if group["id"] in hidden_group_ids(ctx):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Group {group['name']} is restricted; only its members can route tickets to it.",
            {"group_id": group_id},
        )
    return group


def require_assignable(ctx: ToolContext, agent_id: str, group_id: str | None) -> dict:
    """The assignee must exist, be active and be a member of the ticket's group."""
    agent = ctx.db.get("support_agents", agent_id)
    if agent is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Agent {agent_id!r} was not found.", {"entity": "agent", "id": agent_id})
    if group_id is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "The ticket has no group. Provide group_id together with assignee_id.",
            {"field": "group_id"},
        )
    if not agent["is_active"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Agent {agent['name']} ({agent_id}) is inactive and cannot be assigned tickets.",
            {"agent_id": agent_id, "reason": "agent_inactive"},
        )
    member = ctx.db.exists("SELECT 1 FROM agent_groups WHERE agent_id = :a AND group_id = :g", a=agent_id, g=group_id)
    if not member:
        members = ctx.db.query(
            "SELECT a.id, a.name FROM agent_groups ag JOIN support_agents a ON a.id = ag.agent_id "
            "WHERE ag.group_id = :g AND a.is_active = 1 ORDER BY a.name",
            g=group_id,
        )
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Agent {agent['name']} ({agent_id}) is not a member of group {group_id}; only group members can be assigned its tickets.",
            {"agent_id": agent_id, "group_id": group_id, "reason": "not_group_member", "group_members": members},
        )
    return agent
