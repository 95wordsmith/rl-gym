"""Channel lookup and administration tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def list_channels(
    ctx: ToolContext,
    *,
    workspace_id: str | None = None,
    query: str | None = None,
    membership: str = "any",
    status: str = "all",
    visibility: str = "any",
    member_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = [c.visible_channel_clause(ctx)]
    params: dict = {"me": c.me(ctx)}
    if workspace_id is not None:
        c.require_workspace(ctx, workspace_id)
        where.append("c.workspace_id = :workspace_id")
        params["workspace_id"] = workspace_id
    if query is not None:
        if not query.strip():
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        c.add_text_search(where, params, query, ["c.name", "c.topic", "c.purpose"])
    mine = "EXISTS (SELECT 1 FROM channel_members fm WHERE fm.channel_id = c.id AND fm.user_id = :me)"
    if membership == "member":
        where.append(mine)
    elif membership == "not_member":
        where.append(f"NOT {mine}")
    if status == "active":
        where.append("c.is_archived = 0")
    elif status == "archived":
        where.append("c.is_archived = 1")
    if visibility == "public":
        where.append("c.is_private = 0")
    elif visibility == "private":
        where.append("c.is_private = 1")
    if member_id is not None:
        c.load_user(ctx, member_id)
        where.append("EXISTS (SELECT 1 FROM channel_members om WHERE om.channel_id = c.id AND om.user_id = :member_id)")
        params["member_id"] = member_id
    result = ctx.paginate(
        c.CHANNEL_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="channels",
        order_by="c.workspace_id ASC, c.name ASC, c.id ASC",
        page=page,
        page_size=page_size,
    )
    result["channels"] = [c.channel_summary(row) for row in result["channels"]]
    return result


def get_channel(ctx: ToolContext, *, channel_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    return {"channel": c.channel_detail(ctx, channel["id"])}


def create_channel(
    ctx: ToolContext,
    *,
    workspace_id: str,
    name: str,
    is_private: bool = False,
    topic: str = "",
    purpose: str = "",
    member_ids: list[str] | None = None,
) -> dict:
    workspace = c.require_workspace(ctx, workspace_id)
    clean_name = c.normalize_channel_name(name)
    c.require_name_available(ctx, workspace["id"], clean_name)

    # Validate the people to add before anything is written.
    channel_stub = {"workspace_id": workspace["id"]}
    invitees: list[dict] = []
    seen = {c.me(ctx)}
    for user_id in member_ids or []:
        if user_id in seen:
            continue
        seen.add(user_id)
        invitees.append(c.require_addable_user(ctx, channel_stub, user_id))

    now = ctx.now_iso()
    channel_id = ctx.ids.next("channels", prefix="C-", width=3)
    ctx.db.insert(
        "channels",
        {
            "id": channel_id,
            "workspace_id": workspace["id"],
            "name": clean_name,
            "topic": topic.strip(),
            "purpose": purpose.strip(),
            "is_private": 1 if is_private else 0,
            "is_archived": 0,
            "archived_at": None,
            "created_by": c.me(ctx),
            "created_at": now,
            "updated_at": now,
        },
    )
    ctx.db.insert("channel_members", {"channel_id": channel_id, "user_id": c.me(ctx), "is_admin": 1, "joined_at": now})
    c.record_event(ctx, channel_id, "channel_created", new=clean_name)
    for user in invitees:
        ctx.db.insert("channel_members", {"channel_id": channel_id, "user_id": user["id"], "is_admin": 0, "joined_at": now})
        c.record_event(ctx, channel_id, "member_added", target_user_id=user["id"])
    return {"channel": c.channel_detail(ctx, channel_id), "members_added": [user["id"] for user in invitees]}


def update_channel(
    ctx: ToolContext,
    *,
    channel_id: str,
    name: str | None = None,
    topic: str | None = None,
    purpose: str | None = None,
) -> dict:
    if name is None and topic is None and purpose is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Nothing to update: provide at least one of name, topic or purpose.",
            {"fields": ["name", "topic", "purpose"]},
        )
    channel = c.load_channel(ctx, channel_id)
    c.require_active(channel, "change its details")
    if not c.has_admin_rights(ctx, channel["id"]):
        c.require_member(ctx, channel, "change its details")

    changes: dict[str, str] = {}
    events: list[tuple[str, str, str]] = []
    if name is not None:
        clean_name = c.normalize_channel_name(name)
        if clean_name != channel["name"]:
            # Renaming is reserved for channel admins; topic and purpose are open to every member.
            c.require_channel_admin(ctx, channel, "rename a channel")
            c.require_name_available(ctx, channel["workspace_id"], clean_name)
            changes["name"] = clean_name
            events.append(("channel_renamed", channel["name"], clean_name))
    if topic is not None and topic.strip() != channel["topic"]:
        changes["topic"] = topic.strip()
        events.append(("topic_changed", channel["topic"], topic.strip()))
    if purpose is not None and purpose.strip() != channel["purpose"]:
        changes["purpose"] = purpose.strip()
        events.append(("purpose_changed", channel["purpose"], purpose.strip()))

    if changes:
        ctx.db.update("channels", {**changes, "updated_at": ctx.now_iso()}, {"id": channel["id"]})
        for event_type, old, new in events:
            c.record_event(ctx, channel["id"], event_type, old=old, new=new)
    return {"channel": c.channel_detail(ctx, channel["id"]), "changed_fields": sorted(changes)}


def archive_channel(ctx: ToolContext, *, channel_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_channel_admin(ctx, channel, "archive a channel")
    if channel["is_archived"]:
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Channel {c.label(channel)} is already archived.",
            {"channel_id": channel["id"], "current_state": "archived", "requested_state": "archived", "allowed": ["active"]},
        )
    now = ctx.now_iso()
    ctx.db.update("channels", {"is_archived": 1, "archived_at": now, "updated_at": now}, {"id": channel["id"]})
    c.record_event(ctx, channel["id"], "channel_archived", old="active", new="archived")
    return {"channel": c.channel_detail(ctx, channel["id"])}


def unarchive_channel(ctx: ToolContext, *, channel_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_channel_admin(ctx, channel, "unarchive a channel")
    if not channel["is_archived"]:
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Channel {c.label(channel)} is not archived.",
            {"channel_id": channel["id"], "current_state": "active", "requested_state": "active", "allowed": ["archived"]},
        )
    ctx.db.update("channels", {"is_archived": 0, "archived_at": None, "updated_at": ctx.now_iso()}, {"id": channel["id"]})
    c.record_event(ctx, channel["id"], "channel_unarchived", old="archived", new="active")
    return {"channel": c.channel_detail(ctx, channel["id"])}
