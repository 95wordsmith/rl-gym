"""Environment initialisation hook (optional).

``on_reset(ctx)`` runs once per episode, after the isolated database copy was created. Whatever it returns is
shown to the agent as part of the first observation. Keep it read-only.
"""

from __future__ import annotations


def on_reset(ctx) -> dict:
    mine = ctx.db.scalar("SELECT COUNT(*) FROM tasks WHERE assignee_id = :me AND status != 'done'", me=ctx.principal.user_id)
    return {"your_unfinished_tasks": int(mine or 0), "today": ctx.now().date().isoformat()}
