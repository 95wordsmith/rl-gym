"""Environment initialisation hook for the CRM gym."""

from __future__ import annotations


def on_reset(ctx) -> dict:
    """Runs once per episode after the isolated database copy is created. Read-only here."""
    me = ctx.principal.user_id
    open_leads = ctx.db.scalar(
        "SELECT COUNT(*) FROM leads WHERE owner_id = :me AND status IN ('new', 'contacted', 'qualified')", me=me
    )
    open_opportunities = ctx.db.scalar(
        "SELECT COUNT(*) FROM opportunities WHERE owner_id = :me AND stage NOT IN ('closed_won', 'closed_lost')", me=me
    )
    open_tasks = ctx.db.scalar("SELECT COUNT(*) FROM tasks WHERE assignee_id = :me AND status = 'open'", me=me)
    return {
        "today": ctx.now().date().isoformat(),
        "your_team": ctx.principal.record.get("team"),
        "your_open_leads": int(open_leads or 0),
        "your_open_opportunities": int(open_opportunities or 0),
        "your_open_tasks": int(open_tasks or 0),
    }
