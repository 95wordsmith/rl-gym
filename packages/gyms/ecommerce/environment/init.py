"""Environment initialisation hook for the E-commerce gym."""

from __future__ import annotations


def on_reset(ctx) -> dict:
    """Runs once per episode after the isolated database copy is created. Read-only here."""
    rows = ctx.db.query(
        "SELECT status, COUNT(*) AS n FROM orders WHERE status IN ('pending', 'paid', 'fulfilled', 'shipped') GROUP BY status ORDER BY status"
    )
    waiting = ctx.db.scalar("SELECT COUNT(*) FROM refunds WHERE status = 'pending_approval'")
    return {
        "store": "Fernhill Goods",
        "open_orders": {row["status"]: int(row["n"]) for row in rows},
        "refunds_waiting_for_approval": int(waiting or 0),
        "refund_approval_threshold_cents": 50000,
    }
