"""Channel message tools: reading, searching, posting, threads and reactions."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def _channel_ref(ctx: ToolContext, channel: dict) -> dict:
    return {
        "id": channel["id"],
        "workspace_id": channel["workspace_id"],
        "name": channel["name"],
        "is_private": bool(channel["is_private"]),
        "is_archived": bool(channel["is_archived"]),
        "you_are_member": c.membership(ctx, channel["id"], c.me(ctx)) is not None,
    }


def read_channel_messages(
    ctx: ToolContext,
    *,
    channel_id: str,
    since: str | None = None,
    until: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    channel = c.load_channel(ctx, channel_id)
    where = ["m.channel_id = :channel_id", "m.thread_root_id IS NULL"]
    params: dict = {"channel_id": channel["id"]}
    c.add_time_window(where, params, "m.created_at", since, until)
    result = ctx.paginate(
        c.MESSAGE_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="messages",
        order_by="m.created_at DESC, m.id DESC",
        page=page,
        page_size=page_size,
    )
    result["messages"] = c.message_views(ctx, result["messages"])
    return {"channel": _channel_ref(ctx, channel), **result}


def get_thread(ctx: ToolContext, *, message_id: str, page: int | None = None, page_size: int | None = None) -> dict:
    message, channel = c.load_message(ctx, message_id)
    root_id = message["thread_root_id"] or message["id"]
    result = ctx.paginate(
        c.MESSAGE_SELECT + " WHERE m.thread_root_id = :root_id",
        {"root_id": root_id},
        key="replies",
        order_by="m.created_at ASC, m.id ASC",
        page=page,
        page_size=page_size,
    )
    result["replies"] = c.message_views(ctx, result["replies"])
    return {"channel": _channel_ref(ctx, channel), "root": c.message_view(ctx, root_id), **result}


def search_messages(
    ctx: ToolContext,
    *,
    query: str,
    workspace_id: str | None = None,
    channel_id: str | None = None,
    from_user_id: str | None = None,
    since: str | None = None,
    until: str | None = None,
    include_archived: bool = True,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    if not query.strip():
        raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
    # Only channels the acting user may see are searched; hidden private channels never contribute hits.
    where = [c.visible_channel_clause(ctx)]
    params: dict = {"me": c.me(ctx)}
    c.add_text_search(where, params, query, ["m.text"])
    if workspace_id is not None:
        c.require_workspace(ctx, workspace_id)
        where.append("c.workspace_id = :workspace_id")
        params["workspace_id"] = workspace_id
    if channel_id is not None:
        channel = c.load_channel(ctx, channel_id)
        where.append("m.channel_id = :channel_id")
        params["channel_id"] = channel["id"]
    if from_user_id is not None:
        c.load_user(ctx, from_user_id)
        where.append("m.user_id = :from_user_id")
        params["from_user_id"] = from_user_id
    if not include_archived:
        where.append("c.is_archived = 0")
    c.add_time_window(where, params, "m.created_at", since, until)
    result = ctx.paginate(
        "SELECT m.id, m.channel_id, c.name AS channel_name, c.workspace_id, c.is_archived AS channel_is_archived, "
        "m.user_id, u.name AS user_name, m.text, m.thread_root_id, m.created_at, "
        "(SELECT COUNT(*) FROM messages r WHERE r.thread_root_id = m.id) AS reply_count, "
        "(SELECT MAX(r.created_at) FROM messages r WHERE r.thread_root_id = m.id) AS last_reply_at "
        "FROM messages m JOIN channels c ON c.id = m.channel_id JOIN users u ON u.id = m.user_id WHERE " + " AND ".join(where),
        params,
        key="messages",
        order_by="m.created_at DESC, m.id DESC",
        page=page,
        page_size=page_size,
    )
    result["messages"] = c.message_views(ctx, result["messages"], extra=("channel_name", "workspace_id", "channel_is_archived"))
    return result


def _post(ctx: ToolContext, channel: dict, text: str, thread_root_id: str | None) -> dict:
    """Insert one message after the posting rules have been checked."""
    body = c.clean_text(text)
    c.require_active(channel, "post in it")
    c.require_member(ctx, channel, "post in it")
    message_id = ctx.ids.next("messages", prefix="M-")
    ctx.db.insert(
        "messages",
        {
            "id": message_id,
            "channel_id": channel["id"],
            "user_id": c.me(ctx),
            "text": body,
            "thread_root_id": thread_root_id,
            "created_at": ctx.now_iso(),
        },
    )
    return c.message_view(ctx, message_id)


def send_message(ctx: ToolContext, *, channel_id: str, text: str) -> dict:
    channel = c.load_channel(ctx, channel_id)
    return {"message": _post(ctx, channel, text, None)}


def reply_in_thread(ctx: ToolContext, *, message_id: str, text: str) -> dict:
    parent, channel = c.load_message(ctx, message_id)
    # Threads are one level deep: replying to a reply continues the same thread.
    root_id = parent["thread_root_id"] or parent["id"]
    message = _post(ctx, channel, text, root_id)
    reply_count = ctx.db.scalar("SELECT COUNT(*) FROM messages WHERE thread_root_id = :r", r=root_id)
    return {"message": message, "thread_root_id": root_id, "reply_count": int(reply_count or 0)}


def add_reaction(ctx: ToolContext, *, message_id: str, emoji: str) -> dict:
    name = c.normalize_emoji(emoji)
    message, channel = c.load_message(ctx, message_id)
    c.require_active(channel, "react to its messages")
    c.require_member(ctx, channel, "react to its messages")
    exists = ctx.db.exists(
        "SELECT 1 FROM reactions WHERE message_id = :m AND user_id = :u AND emoji = :e", m=message["id"], u=c.me(ctx), e=name
    )
    if not exists:
        ctx.db.insert(
            "reactions", {"message_id": message["id"], "user_id": c.me(ctx), "emoji": name, "created_at": ctx.now_iso()}
        )
    return {
        "message_id": message["id"],
        "emoji": name,
        "added": not exists,
        "reactions": c.reactions_for(ctx, [message["id"]])[message["id"]],
    }


def remove_reaction(ctx: ToolContext, *, message_id: str, emoji: str) -> dict:
    name = c.normalize_emoji(emoji)
    message, channel = c.load_message(ctx, message_id)
    c.require_active(channel, "change reactions on its messages")
    removed = ctx.db.delete("reactions", {"message_id": message["id"], "user_id": c.me(ctx), "emoji": name})
    if not removed:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"You have no :{name}: reaction on message {message['id']}.",
            {"entity": "reaction", "message_id": message["id"], "emoji": name},
        )
    return {
        "message_id": message["id"],
        "emoji": name,
        "removed": True,
        "reactions": c.reactions_for(ctx, [message["id"]])[message["id"]],
    }
