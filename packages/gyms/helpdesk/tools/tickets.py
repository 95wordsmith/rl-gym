"""Ticket tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

_UNSET = object()
_SORT_COLUMNS = {
    "created_at": "t.created_at",
    "updated_at": "t.updated_at",
    "sla_due_at": "t.sla_due_at",
    "priority": "CASE t.priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END",
}


def list_tickets(
    ctx: ToolContext,
    *,
    status: str | None = None,
    priority: str | None = None,
    assignee_id: str | None = None,
    unassigned: bool | None = None,
    group_id: str | None = None,
    customer_id: str | None = None,
    tag: str | None = None,
    overdue: bool | None = None,
    sort_by: str = "created_at",
    sort_order: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    if unassigned and assignee_id:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Use either assignee_id or unassigned=true, not both.", {"fields": ["assignee_id", "unassigned"]})
    visible, params = c.visibility_clause(ctx)
    where = [visible]
    if status:
        where.append("t.status = :status")
        params["status"] = status
    if priority:
        where.append("t.priority = :priority")
        params["priority"] = priority
    if assignee_id:
        where.append("t.assignee_id = :assignee_id")
        params["assignee_id"] = assignee_id
    if unassigned:
        where.append("t.assignee_id IS NULL")
    if group_id:
        where.append("t.group_id = :group_id")
        params["group_id"] = group_id
    if customer_id:
        where.append("t.customer_id = :customer_id")
        params["customer_id"] = customer_id
    if tag:
        where.append("EXISTS (SELECT 1 FROM ticket_tags tt WHERE tt.ticket_id = t.id AND tt.tag = :tag)")
        params["tag"] = tag.strip().lower()
    if overdue:
        where.append("t.status IN ('new', 'open', 'pending') AND t.sla_due_at IS NOT NULL AND t.sla_due_at < :now")
        params["now"] = ctx.now_iso()
    if sort_order is None:
        sort_order = "asc" if sort_by == "priority" else "desc"
    direction = "ASC" if sort_order == "asc" else "DESC"
    result = ctx.paginate(
        c.TICKET_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="tickets",
        order_by=f"{_SORT_COLUMNS[sort_by]} {direction}, t.id ASC",
        page=page,
        page_size=page_size,
    )
    result["tickets"] = c.summaries(ctx, result["tickets"])
    return result


def search_tickets(
    ctx: ToolContext,
    *,
    query: str,
    status: str | None = None,
    customer_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    terms = c.like_terms(query)
    if not terms:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
    visible, params = c.visibility_clause(ctx)
    where = [visible]
    for index, term in enumerate(terms):
        key = f"q{index}"
        params[key] = term
        where.append(
            f"(LOWER(t.subject) LIKE :{key} ESCAPE '\\' OR LOWER(t.description) LIKE :{key} ESCAPE '\\' OR EXISTS ("
            f"SELECT 1 FROM ticket_comments tc WHERE tc.ticket_id = t.id AND LOWER(tc.body) LIKE :{key} ESCAPE '\\'))"
        )
    if status:
        where.append("t.status = :status")
        params["status"] = status
    if customer_id:
        where.append("t.customer_id = :customer_id")
        params["customer_id"] = customer_id
    result = ctx.paginate(
        c.TICKET_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="tickets",
        order_by="t.created_at DESC, t.id ASC",
        page=page,
        page_size=page_size,
    )
    result["tickets"] = c.summaries(ctx, result["tickets"])
    return result


def get_ticket(ctx: ToolContext, *, ticket_id: str, include_comments: bool = True, include_events: bool = False) -> dict:
    c.load_ticket(ctx, ticket_id)
    result: dict = {"ticket": c.ticket_view(ctx, ticket_id)}
    if include_comments:
        rows = ctx.db.query(
            "SELECT tc.*, COALESCE(a.name, cu.name) AS author_name FROM ticket_comments tc "
            "LEFT JOIN support_agents a ON tc.author_type = 'agent' AND a.id = tc.author_id "
            "LEFT JOIN customers cu ON tc.author_type = 'customer' AND cu.id = tc.author_id "
            "WHERE tc.ticket_id = :id ORDER BY tc.created_at, tc.id",
            id=ticket_id,
        )
        result["comments"] = [c.comment_view(row) for row in rows]
    if include_events:
        result["events"] = ctx.db.query("SELECT * FROM ticket_events WHERE ticket_id = :id ORDER BY id", id=ticket_id)
    return result


def create_ticket(
    ctx: ToolContext,
    *,
    customer_id: str,
    subject: str,
    description: str,
    priority: str = "normal",
    group_id: str | None = None,
    assignee_id: str | None = None,
    tags: list[str] | None = None,
    channel: str = "web",
) -> dict:
    if ctx.db.get("customers", customer_id) is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Customer {customer_id!r} was not found.", {"entity": "customer", "id": customer_id})
    if group_id is not None:
        c.require_group(ctx, group_id)
    if assignee_id is not None:
        ctx.require("tickets:assign", message="Your role may create tickets but not assign them; omit assignee_id.")
        c.require_assignable(ctx, assignee_id, group_id)
    clean_tags = c.normalize_tags(tags or [])
    now = ctx.now_iso()
    ticket_id = ctx.ids.next("tickets", prefix="T-")
    ctx.db.insert(
        "tickets",
        {
            "id": ticket_id,
            "subject": subject.strip(),
            "description": description.strip(),
            "status": "new",
            "priority": priority,
            "channel": channel,
            "customer_id": customer_id,
            "group_id": group_id,
            "assignee_id": assignee_id,
            "created_at": now,
            "updated_at": now,
            "sla_due_at": c.sla_due_at(ctx, priority, now),
            "solved_at": None,
            "closed_at": None,
        },
    )
    c.record_event(ctx, ticket_id, "created")
    if assignee_id is not None:
        c.record_event(ctx, ticket_id, "assigned", "assignee_id", None, assignee_id)
    for tag in clean_tags:
        if ctx.db.get("tags", tag, column="name") is None:
            ctx.db.insert("tags", {"name": tag, "description": None})
        ctx.db.insert("ticket_tags", {"ticket_id": ticket_id, "tag": tag})
    return {"ticket": c.ticket_view(ctx, ticket_id)}


def update_ticket_status(ctx: ToolContext, *, ticket_id: str, status: str, note: str | None = None) -> dict:
    ticket = c.load_ticket(ctx, ticket_id)
    previous = c.apply_status_change(ctx, ticket, status)
    if note and note.strip():
        c.add_comment(ctx, ticket_id, note, is_public=False)
    return {"ticket": c.ticket_view(ctx, ticket_id), "previous_status": previous}


def assign_ticket(ctx: ToolContext, *, ticket_id: str, assignee_id=_UNSET, group_id: str | None = None) -> dict:
    if assignee_id is _UNSET and group_id is None:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Provide assignee_id and/or group_id.", {"fields": ["assignee_id", "group_id"]})
    ticket = c.load_ticket(ctx, ticket_id, for_write=True)
    previous_assignee = ticket["assignee_id"]
    previous_group = ticket["group_id"]
    new_group = previous_group
    if group_id is not None and group_id != previous_group:
        c.require_group(ctx, group_id)
        new_group = group_id

    if assignee_id is _UNSET:
        # Only the group changes: keep the assignee if they also belong to the new group.
        new_assignee = previous_assignee
        if new_assignee is not None and not ctx.db.exists(
            "SELECT 1 FROM agent_groups WHERE agent_id = :a AND group_id = :g", a=new_assignee, g=new_group
        ):
            new_assignee = None
    elif assignee_id is None:
        new_assignee = None
    else:
        c.require_assignable(ctx, assignee_id, new_group)
        new_assignee = assignee_id

    if new_group != previous_group:
        c.touch(ctx, ticket_id, group_id=new_group)
        c.record_event(ctx, ticket_id, "group_changed", "group_id", previous_group, new_group)
    if new_assignee != previous_assignee:
        c.touch(ctx, ticket_id, assignee_id=new_assignee)
        c.record_event(ctx, ticket_id, "assigned" if new_assignee else "unassigned", "assignee_id", previous_assignee, new_assignee)
    return {
        "ticket": c.ticket_view(ctx, ticket_id),
        "previous_assignee_id": previous_assignee,
        "previous_group_id": previous_group,
    }


def set_ticket_priority(ctx: ToolContext, *, ticket_id: str, priority: str) -> dict:
    ticket = c.load_ticket(ctx, ticket_id, for_write=True)
    previous = ticket["priority"]
    changed = previous != priority
    if changed:
        c.touch(ctx, ticket_id, priority=priority, sla_due_at=c.sla_due_at(ctx, priority, ticket["created_at"]))
        c.record_event(ctx, ticket_id, "priority_changed", "priority", previous, priority)
    return {"ticket": c.ticket_view(ctx, ticket_id), "previous_priority": previous, "changed": changed}


def add_internal_note(ctx: ToolContext, *, ticket_id: str, body: str) -> dict:
    c.load_ticket(ctx, ticket_id, for_write=True)
    return {"comment": c.add_comment(ctx, ticket_id, body, is_public=False)}


def send_customer_response(ctx: ToolContext, *, ticket_id: str, body: str, set_status: str | None = None) -> dict:
    ticket = c.load_ticket(ctx, ticket_id, for_write=True)
    comment = c.add_comment(ctx, ticket_id, body, is_public=True)
    if set_status is not None and set_status != ticket["status"]:
        ctx.require("tickets:write")
        c.apply_status_change(ctx, ticket, set_status)
    return {"comment": comment, "ticket": c.ticket_view(ctx, ticket_id)}


def add_ticket_tags(ctx: ToolContext, *, ticket_id: str, tags: list[str]) -> dict:
    c.load_ticket(ctx, ticket_id, for_write=True)
    wanted = c.normalize_tags(tags)
    existing = c.tags_for(ctx, [ticket_id])[ticket_id]
    added = [tag for tag in wanted if tag not in existing]
    for tag in added:
        if ctx.db.get("tags", tag, column="name") is None:
            ctx.db.insert("tags", {"name": tag, "description": None})
        ctx.db.insert("ticket_tags", {"ticket_id": ticket_id, "tag": tag})
    if added:
        c.touch(ctx, ticket_id)
        c.record_event(ctx, ticket_id, "tags_added", "tags", None, ",".join(added))
    return {"ticket_id": ticket_id, "tags": c.tags_for(ctx, [ticket_id])[ticket_id], "added": added}


def remove_ticket_tags(ctx: ToolContext, *, ticket_id: str, tags: list[str]) -> dict:
    c.load_ticket(ctx, ticket_id, for_write=True)
    wanted = c.normalize_tags(tags)
    existing = c.tags_for(ctx, [ticket_id])[ticket_id]
    removed = [tag for tag in wanted if tag in existing]
    for tag in removed:
        ctx.db.delete("ticket_tags", {"ticket_id": ticket_id, "tag": tag})
    if removed:
        c.touch(ctx, ticket_id)
        c.record_event(ctx, ticket_id, "tags_removed", "tags", ",".join(removed), None)
    return {"ticket_id": ticket_id, "tags": c.tags_for(ctx, [ticket_id])[ticket_id], "removed": removed}
