"""Environment initialisation hook for the Helpdesk gym."""

from __future__ import annotations


def on_reset(ctx) -> dict:
    """Runs once per episode after the isolated database copy is created. Read-only here."""
    open_count = ctx.db.scalar("SELECT COUNT(*) FROM tickets WHERE status IN ('new', 'open', 'pending')")
    groups = ctx.db.query(
        "SELECT g.id, g.name FROM agent_groups ag JOIN groups g ON g.id = ag.group_id WHERE ag.agent_id = :a ORDER BY g.name",
        a=ctx.principal.user_id,
    )
    return {"unresolved_tickets": int(open_count or 0), "your_groups": groups}
