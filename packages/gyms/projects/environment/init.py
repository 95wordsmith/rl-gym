"""Environment initialisation hook for the Project Management gym."""

from __future__ import annotations


def on_reset(ctx) -> dict:
    """Runs once per episode after the isolated database copy is created. Read-only here."""
    projects = ctx.db.query(
        "SELECT pm.project_key, p.name, pm.role FROM project_memberships pm JOIN projects p ON p.key = pm.project_key "
        "WHERE pm.user_id = :u ORDER BY pm.project_key",
        u=ctx.principal.user_id,
    )
    open_count = ctx.db.scalar("SELECT COUNT(*) FROM issues WHERE assignee_id = :u AND status <> 'done'", u=ctx.principal.user_id)
    return {"your_projects": projects, "open_issues_assigned_to_you": int(open_count or 0)}
