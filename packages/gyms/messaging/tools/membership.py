"""Channel membership tools: who is in a channel, joining, leaving, adding, removing, admin flags."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def list_channel_members(
    ctx: ToolContext,
    *,
    channel_id: str,
    query: str | None = None,
    admins_only: bool = False,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    channel = c.load_channel(ctx, channel_id)
    where = ["cm.channel_id = :channel_id"]
    params: dict = {"channel_id": channel["id"]}
    if query is not None:
        if not query.strip():
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        c.add_text_search(where, params, query, ["u.name", "u.handle", "u.title", "u.team"])
    if admins_only:
        where.append("cm.is_admin = 1")
    result = ctx.paginate(
        "SELECT u.id AS user_id, u.name, u.handle, u.title, u.team, u.company, u.role, u.is_active, u.is_bot, "
        "cm.is_admin, cm.joined_at FROM channel_members cm JOIN users u ON u.id = cm.user_id WHERE " + " AND ".join(where),
        params,
        key="members",
        order_by="u.name ASC, u.id ASC",
        page=page,
        page_size=page_size,
    )
    result["members"] = [
        {**row, "is_active": bool(row["is_active"]), "is_bot": bool(row["is_bot"]), "is_admin": bool(row["is_admin"])}
        for row in result["members"]
    ]
    return {"channel_id": channel["id"], "channel_name": channel["name"], **result}


def join_channel(ctx: ToolContext, *, channel_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_active(channel, "join it")
    if c.membership(ctx, channel["id"], c.me(ctx)) is not None:
        return {"channel": c.channel_detail(ctx, channel["id"]), "joined": False}
    # load_channel only lets non-members through for public channels, so this is always a public channel.
    ctx.db.insert(
        "channel_members", {"channel_id": channel["id"], "user_id": c.me(ctx), "is_admin": 0, "joined_at": ctx.now_iso()}
    )
    c.record_event(ctx, channel["id"], "member_joined", target_user_id=c.me(ctx))
    return {"channel": c.channel_detail(ctx, channel["id"]), "joined": True}


def _require_not_last_admin(ctx: ToolContext, channel: dict, user_id: str, action: str) -> None:
    """A channel that still has other members must keep at least one admin."""
    admins = c.channel_admins(ctx, channel["id"])
    if [admin["user_id"] for admin in admins] == [user_id] and c.member_count(ctx, channel["id"]) > 1:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"{action} would leave {c.label(channel)} without an admin. Make another member an admin first (set_channel_admin).",
            {"channel_id": channel["id"], "reason": "last_admin", "user_id": user_id},
        )


def leave_channel(ctx: ToolContext, *, channel_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_active(channel, "leave it")
    mine = c.membership(ctx, channel["id"], c.me(ctx))
    if mine is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"You are not a member of {c.label(channel)}.",
            {"entity": "channel_member", "channel_id": channel["id"], "user_id": c.me(ctx)},
        )
    if mine["is_admin"]:
        _require_not_last_admin(ctx, channel, c.me(ctx), "Leaving")
    ctx.db.delete("channel_members", {"channel_id": channel["id"], "user_id": c.me(ctx)})
    c.record_event(ctx, channel["id"], "member_left", target_user_id=c.me(ctx))
    return {"channel_id": channel["id"], "left": True, "member_count": c.member_count(ctx, channel["id"])}


def add_channel_member(ctx: ToolContext, *, channel_id: str, user_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_active(channel, "add members to it")
    if not c.has_admin_rights(ctx, channel["id"]):
        c.require_member(ctx, channel, "add other people to it")
    user = c.require_addable_user(ctx, channel, user_id)
    added = c.membership(ctx, channel["id"], user_id) is None
    if added:
        ctx.db.insert(
            "channel_members", {"channel_id": channel["id"], "user_id": user_id, "is_admin": 0, "joined_at": ctx.now_iso()}
        )
        c.record_event(ctx, channel["id"], "member_added", target_user_id=user_id)
    return {
        "channel_id": channel["id"],
        "user_id": user_id,
        "user_name": user["name"],
        "added": added,
        "member_count": c.member_count(ctx, channel["id"]),
    }


def _load_member(ctx: ToolContext, channel: dict, user_id: str) -> tuple[dict, dict]:
    user = c.load_user(ctx, user_id)
    row = c.membership(ctx, channel["id"], user_id)
    if row is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"{user['name']} ({user_id}) is not a member of {c.label(channel)}.",
            {"entity": "channel_member", "channel_id": channel["id"], "user_id": user_id},
        )
    return user, row


def remove_channel_member(ctx: ToolContext, *, channel_id: str, user_id: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_active(channel, "remove members from it")
    c.require_channel_admin(ctx, channel, "remove members from a channel")
    if user_id == c.me(ctx):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "You cannot remove yourself with remove_channel_member; use leave_channel instead.",
            {"field": "user_id", "reason": "cannot_remove_self"},
        )
    user, row = _load_member(ctx, channel, user_id)
    if row["is_admin"]:
        # Reachable for workspace admins, who have admin rights without holding the channel's admin flag.
        _require_not_last_admin(ctx, channel, user_id, "Removing this member")
    ctx.db.delete("channel_members", {"channel_id": channel["id"], "user_id": user_id})
    c.record_event(ctx, channel["id"], "member_removed", target_user_id=user_id)
    return {
        "channel_id": channel["id"],
        "user_id": user_id,
        "user_name": user["name"],
        "removed": True,
        "member_count": c.member_count(ctx, channel["id"]),
    }


def set_channel_admin(ctx: ToolContext, *, channel_id: str, user_id: str, is_admin: bool) -> dict:
    channel = c.load_channel(ctx, channel_id)
    c.require_active(channel, "change its admins")
    c.require_channel_admin(ctx, channel, "grant or revoke channel-admin rights")
    user, row = _load_member(ctx, channel, user_id)
    changed = bool(row["is_admin"]) != bool(is_admin)
    if changed and is_admin:
        if user["role"] == "guest" or user["is_bot"] or not user["is_active"]:
            reason = "guest" if user["role"] == "guest" else "bot" if user["is_bot"] else "user_deactivated"
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"{user['name']} ({user_id}) cannot be a channel admin (guests, bots and deactivated users are not eligible).",
                {"user_id": user_id, "reason": reason},
            )
        ctx.db.update("channel_members", {"is_admin": 1}, {"channel_id": channel["id"], "user_id": user_id})
        c.record_event(ctx, channel["id"], "admin_granted", target_user_id=user_id)
    elif changed:
        _require_not_last_admin(ctx, channel, user_id, "Revoking this admin")
        ctx.db.update("channel_members", {"is_admin": 0}, {"channel_id": channel["id"], "user_id": user_id})
        c.record_event(ctx, channel["id"], "admin_revoked", target_user_id=user_id)
    return {
        "channel_id": channel["id"],
        "user_id": user_id,
        "is_admin": bool(is_admin),
        "changed": changed,
        "admins": c.channel_admins(ctx, channel["id"]),
    }
