"""Sales team directory."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ToolContext

from . import _common as c


def list_sales_reps(
    ctx: ToolContext,
    *,
    query: str | None = None,
    team: str | None = None,
    role: str | None = None,
    region: str | None = None,
    active_only: bool = False,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict[str, Any] = {}
    if query is not None:
        c.add_search_terms(query, "s.name || ' ' || s.email || ' ' || s.title", where, params)
    for column, value in (("team", team), ("role", role), ("region", region)):
        if value is not None:
            where.append(f"s.{column} = :{column}")
            params[column] = value
    if active_only:
        where.append("s.is_active = 1")
    result = ctx.paginate(
        "SELECT s.* FROM sales_reps s WHERE " + " AND ".join(where),
        params,
        key="sales_reps",
        order_by="lower(s.name) ASC, s.id ASC",
        page=page,
        page_size=page_size,
    )
    result["sales_reps"] = [c.rep_view(row) for row in result["sales_reps"]]
    return result
