"""Shared helpers for the Messaging tools.

The visibility and permission rules of the gym live here so that every tool applies them the same way:

* a workspace is visible to its members only;
* a channel is visible when the acting user belongs to its workspace and either is a member of the
  channel or the channel is public and the user's role may browse public channels (guests may not);
* a user is visible when they share at least one workspace with the acting user;
* posting and reacting require channel membership, renaming / archiving / removing members require
  channel-admin rights, and every write on an archived channel is rejected.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError, placeholders

CHANNEL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CHANNEL_NAME_MAX = 80
EMOJI = re.compile(r"^(?=.*[a-z0-9])[a-z0-9_+-]{1,32}$")  # 'thumbsup', 'white_check_mark', '+1'
TEXT_MAX = 4000


# --------------------------------------------------------------------------- small utilities
def me(ctx: ToolContext) -> str:
    return ctx.principal.user_id


def like_terms(query: str) -> list[str]:
    """Lower-cased LIKE patterns, one per word, with wildcards escaped."""
    terms = []
    for word in query.lower().split():
        escaped = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        terms.append(f"%{escaped}%")
    return terms


def add_text_search(where: list[str], params: dict[str, Any], query: str, columns: list[str], prefix: str = "q") -> None:
    """Append one condition per word of ``query``; each word must occur in at least one of ``columns``."""
    for index, term in enumerate(like_terms(query)):
        key = f"{prefix}{index}"
        params[key] = term
        where.append("(" + " OR ".join(f"LOWER({column}) LIKE :{key} ESCAPE '\\'" for column in columns) + ")")


def clean_text(value: str, field: str = "text") -> str:
    text = value.strip()
    if not text:
        raise ToolError(ErrorCode.VALIDATION_ERROR, f"{field} must not be empty.", {"field": field})
    if len(text) > TEXT_MAX:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} is too long ({len(text)} characters; the maximum is {TEXT_MAX}).",
            {"field": field, "max_length": TEXT_MAX},
        )
    return text


def time_bound(value: str | None, field: str) -> str | None:
    """Normalise an ISO date or UTC timestamp filter to the stored ``YYYY-MM-DDTHH:MM:SSZ`` form."""
    if value is None:
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    raise ToolError(
        ErrorCode.VALIDATION_ERROR,
        f"{field} must be a date (YYYY-MM-DD) or a UTC timestamp (YYYY-MM-DDTHH:MM:SSZ), got {value!r}.",
        {"field": field},
    )


def add_time_window(where: list[str], params: dict[str, Any], column: str, since: str | None, until: str | None) -> None:
    lower, upper = time_bound(since, "since"), time_bound(until, "until")
    if lower and upper and lower >= upper:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "since must be earlier than until.", {"since": since, "until": until})
    if lower:
        where.append(f"{column} >= :since")
        params["since"] = lower
    if upper:
        where.append(f"{column} < :until")
        params["until"] = upper


# --------------------------------------------------------------------------- workspaces
def my_workspace_ids(ctx: ToolContext) -> list[str]:
    rows = ctx.db.query("SELECT workspace_id FROM workspace_members WHERE user_id = :me ORDER BY workspace_id", me=me(ctx))
    return [row["workspace_id"] for row in rows]


def require_workspace(ctx: ToolContext, workspace_id: str) -> dict:
    """A workspace the acting user belongs to; anything else does not exist as far as they can tell."""
    row = ctx.db.one(
        "SELECT w.* FROM workspaces w JOIN workspace_members wm ON wm.workspace_id = w.id AND wm.user_id = :me WHERE w.id = :id",
        id=workspace_id,
        me=me(ctx),
    )
    if row is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"Workspace {workspace_id!r} was not found (it does not exist or you are not a member).",
            {"entity": "workspace", "id": workspace_id, "your_workspace_ids": my_workspace_ids(ctx)},
        )
    return row


def in_workspace(ctx: ToolContext, workspace_id: str, user_id: str) -> bool:
    return ctx.db.exists(
        "SELECT 1 FROM workspace_members WHERE workspace_id = :w AND user_id = :u", w=workspace_id, u=user_id
    )


# --------------------------------------------------------------------------- users
VISIBLE_USER = (
    "EXISTS (SELECT 1 FROM workspace_members ua JOIN workspace_members ub ON ub.workspace_id = ua.workspace_id "
    "WHERE ua.user_id = u.id AND ub.user_id = :me)"
)
USER_FIELDS = ("id", "name", "handle", "email", "title", "team", "company", "role", "timezone", "status_text")


def shared_workspaces(ctx: ToolContext, user_ids: list[str]) -> dict[str, list[str]]:
    """user id → ids of the workspaces that user shares with the acting user."""
    result: dict[str, list[str]] = {user_id: [] for user_id in user_ids}
    if not user_ids:
        return result
    names, params = placeholders("uid", user_ids)
    rows = ctx.db.query(
        "SELECT ua.user_id, ua.workspace_id FROM workspace_members ua "
        "JOIN workspace_members ub ON ub.workspace_id = ua.workspace_id AND ub.user_id = :me "
        f"WHERE ua.user_id IN ({names}) ORDER BY ua.user_id, ua.workspace_id",
        {**params, "me": me(ctx)},
    )
    for row in rows:
        result[row["user_id"]].append(row["workspace_id"])
    return result


def user_views(ctx: ToolContext, rows: list[dict]) -> list[dict]:
    workspaces = shared_workspaces(ctx, [row["id"] for row in rows])
    return [
        {
            **{field: row[field] for field in USER_FIELDS},
            "is_bot": bool(row["is_bot"]),
            "is_active": bool(row["is_active"]),
            "workspace_ids": workspaces[row["id"]],
        }
        for row in rows
    ]


def load_user(ctx: ToolContext, user_id: str) -> dict:
    """A user the acting user can see (shares a workspace with)."""
    row = ctx.db.one(f"SELECT u.* FROM users u WHERE u.id = :id AND {VISIBLE_USER}", id=user_id, me=me(ctx))
    if row is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"User {user_id!r} was not found (no such user in your workspaces).",
            {"entity": "user", "id": user_id},
        )
    return row


# --------------------------------------------------------------------------- channels
def visible_channel_clause(ctx: ToolContext, alias: str = "c") -> str:
    """SQL condition (binds ``:me``) selecting the channels the acting user may see."""
    member = f"EXISTS (SELECT 1 FROM channel_members vcm WHERE vcm.channel_id = {alias}.id AND vcm.user_id = :me)"
    workspace = (
        f"EXISTS (SELECT 1 FROM workspace_members vwm WHERE vwm.workspace_id = {alias}.workspace_id AND vwm.user_id = :me)"
    )
    if ctx.principal.has("channels:browse"):
        return f"({workspace} AND ({alias}.is_private = 0 OR {member}))"
    return f"({workspace} AND {member})"


CHANNEL_SELECT = """
SELECT c.id, c.workspace_id, c.name, c.topic, c.purpose, c.is_private, c.is_archived, c.archived_at,
       c.created_by, c.created_at, c.updated_at,
       (SELECT COUNT(*) FROM channel_members x WHERE x.channel_id = c.id) AS member_count,
       (SELECT COUNT(*) FROM channel_members x WHERE x.channel_id = c.id AND x.user_id = :me) AS you_are_member,
       (SELECT COUNT(*) FROM channel_members x WHERE x.channel_id = c.id AND x.user_id = :me AND x.is_admin = 1) AS you_are_admin
FROM channels c
"""


def channel_summary(row: dict) -> dict:
    return {
        "id": row["id"],
        "workspace_id": row["workspace_id"],
        "name": row["name"],
        "topic": row["topic"],
        "purpose": row["purpose"],
        "is_private": bool(row["is_private"]),
        "is_archived": bool(row["is_archived"]),
        "member_count": int(row["member_count"]),
        "you_are_member": bool(row["you_are_member"]),
        "you_are_admin": bool(row["you_are_admin"]),
        "created_at": row["created_at"],
    }


def channel_admins(ctx: ToolContext, channel_id: str) -> list[dict]:
    return ctx.db.query(
        "SELECT u.id AS user_id, u.name FROM channel_members cm JOIN users u ON u.id = cm.user_id "
        "WHERE cm.channel_id = :c AND cm.is_admin = 1 ORDER BY u.name, u.id",
        c=channel_id,
    )


def channel_detail(ctx: ToolContext, channel_id: str) -> dict:
    row = ctx.db.one(CHANNEL_SELECT + " WHERE c.id = :id", id=channel_id, me=me(ctx))
    assert row is not None
    stats = ctx.db.one("SELECT COUNT(*) AS n, MAX(created_at) AS last_at FROM messages WHERE channel_id = :c", c=channel_id)
    return {
        **channel_summary(row),
        "archived_at": row["archived_at"],
        "created_by": row["created_by"],
        "updated_at": row["updated_at"],
        "admins": channel_admins(ctx, channel_id),
        "message_count": int(stats["n"]),
        "last_message_at": stats["last_at"],
    }


def load_channel(ctx: ToolContext, channel_id: str) -> dict:
    """A channel the acting user may see. Private channels they are not in look exactly like missing ones."""
    row = ctx.db.one(
        f"SELECT c.* FROM channels c WHERE c.id = :id AND {visible_channel_clause(ctx)}", id=channel_id, me=me(ctx)
    )
    if row is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"Channel {channel_id!r} was not found (it does not exist or you cannot see it).",
            {"entity": "channel", "id": channel_id},
        )
    return row


def label(channel: dict) -> str:
    return f"#{channel['name']} ({channel['id']})"


def membership(ctx: ToolContext, channel_id: str, user_id: str) -> dict | None:
    return ctx.db.one("SELECT * FROM channel_members WHERE channel_id = :c AND user_id = :u", c=channel_id, u=user_id)


def member_count(ctx: ToolContext, channel_id: str) -> int:
    return int(ctx.db.scalar("SELECT COUNT(*) FROM channel_members WHERE channel_id = :c", c=channel_id) or 0)


def require_active(channel: dict, action: str) -> None:
    """Archived channels are read-only."""
    if channel["is_archived"]:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Channel {label(channel)} is archived and read-only, so you cannot {action}.",
            {"channel_id": channel["id"], "reason": "channel_archived", "archived_at": channel["archived_at"]},
        )


def require_member(ctx: ToolContext, channel: dict, action: str) -> dict:
    row = membership(ctx, channel["id"], me(ctx))
    if row is None:
        can_join = (not channel["is_private"]) and ctx.principal.has("membership:self")
        hint = " It is a public channel: join it first with join_channel." if can_join else ""
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"You are not a member of {label(channel)}, so you cannot {action}.{hint}",
            {"channel_id": channel["id"], "reason": "not_a_member", "can_join": can_join},
        )
    return row


def has_admin_rights(ctx: ToolContext, channel_id: str) -> bool:
    """Channel admins, plus workspace admins (role ``admin``) on every channel they can see."""
    if ctx.principal.has("channels:admin"):
        return True
    row = membership(ctx, channel_id, me(ctx))
    return bool(row and row["is_admin"])


def require_channel_admin(ctx: ToolContext, channel: dict, action: str) -> None:
    if not has_admin_rights(ctx, channel["id"]):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Only channel admins can {action}. You are not an admin of {label(channel)}.",
            {"channel_id": channel["id"], "reason": "not_channel_admin", "channel_admins": channel_admins(ctx, channel["id"])},
        )


def normalize_channel_name(name: str) -> str:
    """Validate a channel name: lowercase letters and digits, words separated by single hyphens."""
    value = name.strip()
    if value.startswith("#"):
        value = value[1:]
    if len(value) > CHANNEL_NAME_MAX or not CHANNEL_NAME.match(value):
        suggestion = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:CHANNEL_NAME_MAX].strip("-")
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Invalid channel name {name!r}: use lowercase letters and digits, words separated by single hyphens "
            f"(max {CHANNEL_NAME_MAX} characters), e.g. 'proj-atlas'.",
            {"field": "name", "reason": "invalid_channel_name", "suggestion": suggestion or None},
        )
    return value


def require_name_available(ctx: ToolContext, workspace_id: str, name: str) -> None:
    """Channel names are unique per workspace, including archived and private channels."""
    existing = ctx.db.one("SELECT id, is_archived FROM channels WHERE workspace_id = :w AND name = :n", w=workspace_id, n=name)
    if existing is None:
        return
    details: dict[str, Any] = {"reason": "name_taken", "workspace_id": workspace_id, "name": name}
    visible = ctx.db.exists(
        f"SELECT 1 FROM channels c WHERE c.id = :id AND {visible_channel_clause(ctx)}", id=existing["id"], me=me(ctx)
    )
    if visible:
        details["existing_channel_id"] = existing["id"]
        details["existing_channel_is_archived"] = bool(existing["is_archived"])
    raise ToolError(
        ErrorCode.CONFLICT,
        f"A channel named #{name} already exists in workspace {workspace_id}. Channel names are unique per workspace "
        "(archived channels keep their name).",
        details,
    )


def require_addable_user(ctx: ToolContext, channel: dict, user_id: str) -> dict:
    """The user must be visible, active and a member of the channel's workspace."""
    user = load_user(ctx, user_id)
    if not in_workspace(ctx, channel["workspace_id"], user_id):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user_id}) is not a member of workspace {channel['workspace_id']} and cannot be added to its channels.",
            {"user_id": user_id, "reason": "user_not_in_workspace", "workspace_id": channel["workspace_id"]},
        )
    if not user["is_active"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user_id}) is deactivated and cannot be added to channels.",
            {"user_id": user_id, "reason": "user_deactivated"},
        )
    return user


def record_event(
    ctx: ToolContext,
    channel_id: str,
    event_type: str,
    *,
    target_user_id: str | None = None,
    old: Any = None,
    new: Any = None,
) -> None:
    """Write the audit-trail row every channel administration or membership change leaves behind."""
    ctx.audit(
        "channel_events",
        {
            "id": ctx.ids.next_int("channel_events"),
            "channel_id": channel_id,
            "actor_id": me(ctx),
            "event_type": event_type,
            "target_user_id": target_user_id,
            "old_value": None if old is None else str(old),
            "new_value": None if new is None else str(new),
            "created_at": ctx.now_iso(),
        },
    )


# --------------------------------------------------------------------------- messages
MESSAGE_SELECT = """
SELECT m.id, m.channel_id, m.user_id, u.name AS user_name, m.text, m.thread_root_id, m.created_at,
       (SELECT COUNT(*) FROM messages r WHERE r.thread_root_id = m.id) AS reply_count,
       (SELECT MAX(r.created_at) FROM messages r WHERE r.thread_root_id = m.id) AS last_reply_at
FROM messages m
JOIN users u ON u.id = m.user_id
"""
MESSAGE_FIELDS = ("id", "channel_id", "user_id", "user_name", "text", "thread_root_id", "created_at")


def reactions_for(ctx: ToolContext, message_ids: list[str]) -> dict[str, list[dict]]:
    """message id → ``[{emoji, count, user_ids}]`` ordered by emoji."""
    result: dict[str, list[dict]] = {message_id: [] for message_id in message_ids}
    if not message_ids:
        return result
    names, params = placeholders("mid", message_ids)
    rows = ctx.db.query(
        f"SELECT message_id, emoji, user_id FROM reactions WHERE message_id IN ({names}) "
        "ORDER BY message_id, emoji, created_at, user_id",
        params,
    )
    for row in rows:
        groups = result[row["message_id"]]
        if groups and groups[-1]["emoji"] == row["emoji"]:
            groups[-1]["user_ids"].append(row["user_id"])
            groups[-1]["count"] += 1
        else:
            groups.append({"emoji": row["emoji"], "count": 1, "user_ids": [row["user_id"]]})
    return result


def message_views(ctx: ToolContext, rows: list[dict], extra: tuple[str, ...] = ()) -> list[dict]:
    reactions = reactions_for(ctx, [row["id"] for row in rows])
    views = []
    for row in rows:
        view = {field: row[field] for field in MESSAGE_FIELDS}
        view["reply_count"] = int(row["reply_count"])
        view["last_reply_at"] = row["last_reply_at"]
        view["reactions"] = reactions[row["id"]]
        for field in extra:
            view[field] = bool(row[field]) if field.startswith("channel_is_") else row[field]
        views.append(view)
    return views


def message_view(ctx: ToolContext, message_id: str) -> dict:
    row = ctx.db.one(MESSAGE_SELECT + " WHERE m.id = :id", id=message_id)
    assert row is not None
    return message_views(ctx, [row])[0]


def load_message(ctx: ToolContext, message_id: str) -> tuple[dict, dict]:
    """A message in a channel the acting user may see → ``(message row, channel row)``."""
    message = ctx.db.get("messages", message_id)
    channel = None
    if message is not None:
        channel = ctx.db.one(
            f"SELECT c.* FROM channels c WHERE c.id = :id AND {visible_channel_clause(ctx)}",
            id=message["channel_id"],
            me=me(ctx),
        )
    if message is None or channel is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"Message {message_id!r} was not found (it does not exist or is in a channel you cannot see).",
            {"entity": "message", "id": message_id},
        )
    return message, channel


def normalize_emoji(emoji: str) -> str:
    value = emoji.strip().strip(":").lower()
    if not EMOJI.match(value):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Invalid emoji name {emoji!r}: use a short name such as 'thumbsup' or 'white_check_mark' (letters, digits, '_', '+', '-').",
            {"field": "emoji"},
        )
    return value
