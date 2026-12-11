"""Workspace and people lookup tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def list_workspaces(ctx: ToolContext, *, page: int | None = None, page_size: int | None = None) -> dict:
    visible = c.visible_channel_clause(ctx)
    result = ctx.paginate(
        "SELECT w.id, w.name, w.description, w.created_at, wm.joined_at AS you_joined_at, "
        "(SELECT COUNT(*) FROM workspace_members x WHERE x.workspace_id = w.id) AS member_count, "
        f"(SELECT COUNT(*) FROM channels c WHERE c.workspace_id = w.id AND {visible}) AS visible_channel_count, "
        "(SELECT COUNT(*) FROM channels c JOIN channel_members cm ON cm.channel_id = c.id AND cm.user_id = :me "
        " WHERE c.workspace_id = w.id) AS your_channel_count "
        "FROM workspaces w JOIN workspace_members wm ON wm.workspace_id = w.id AND wm.user_id = :me",
        {"me": c.me(ctx)},
        key="workspaces",
        order_by="w.name ASC, w.id ASC",
        page=page,
        page_size=page_size,
    )
    return result


def search_users(
    ctx: ToolContext,
    *,
    query: str | None = None,
    workspace_id: str | None = None,
    role: str | None = None,
    active_only: bool = False,
    include_bots: bool = True,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = [c.VISIBLE_USER]
    params: dict = {"me": c.me(ctx)}
    if query is not None:
        if not query.strip():
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        c.add_text_search(where, params, query, ["u.name", "u.handle", "u.email", "u.title", "u.team", "u.company"])
    if workspace_id is not None:
        c.require_workspace(ctx, workspace_id)
        where.append("EXISTS (SELECT 1 FROM workspace_members fw WHERE fw.user_id = u.id AND fw.workspace_id = :workspace_id)")
        params["workspace_id"] = workspace_id
    if role is not None:
        where.append("u.role = :role")
        params["role"] = role
    if active_only:
        where.append("u.is_active = 1")
    if not include_bots:
        where.append("u.is_bot = 0")
    result = ctx.paginate(
        "SELECT u.* FROM users u WHERE " + " AND ".join(where),
        params,
        key="users",
        order_by="u.name ASC, u.id ASC",
        page=page,
        page_size=page_size,
    )
    result["users"] = c.user_views(ctx, result["users"])
    return result


def get_user_profile(ctx: ToolContext, *, user_id: str) -> dict:
    row = c.load_user(ctx, user_id)
    user = c.user_views(ctx, [row])[0]
    user["deactivated_at"] = row["deactivated_at"]
    user["created_at"] = row["created_at"]
    workspaces = ctx.db.query(
        "SELECT w.id, w.name, ua.joined_at FROM workspace_members ua "
        "JOIN workspace_members ub ON ub.workspace_id = ua.workspace_id AND ub.user_id = :me "
        "JOIN workspaces w ON w.id = ua.workspace_id WHERE ua.user_id = :u ORDER BY w.name, w.id",
        u=user_id,
        me=c.me(ctx),
    )
    shared_channels = ctx.db.scalar(
        "SELECT COUNT(*) FROM channel_members a JOIN channel_members b ON b.channel_id = a.channel_id AND b.user_id = :me "
        "WHERE a.user_id = :u",
        u=user_id,
        me=c.me(ctx),
    )
    return {"user": user, "workspaces": workspaces, "shared_channel_count": int(shared_channels or 0)}
