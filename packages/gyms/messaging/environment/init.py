"""Environment initialisation hook for the Messaging gym."""

from __future__ import annotations


def on_reset(ctx) -> dict:
    """Runs once per episode after the isolated database copy is created. Read-only here."""
    me = ctx.principal.user_id
    workspaces = ctx.db.query(
        "SELECT w.id, w.name FROM workspace_members wm JOIN workspaces w ON w.id = wm.workspace_id "
        "WHERE wm.user_id = :me ORDER BY w.name, w.id",
        me=me,
    )
    counts = ctx.db.one(
        "SELECT COUNT(*) AS joined, COALESCE(SUM(cm.is_admin), 0) AS admin_of "
        "FROM channel_members cm JOIN channels c ON c.id = cm.channel_id WHERE cm.user_id = :me AND c.is_archived = 0",
        me=me,
    )
    return {
        "your_workspaces": workspaces,
        "active_channels_joined": int(counts["joined"]),
        "channels_you_administer": int(counts["admin_of"]),
    }
