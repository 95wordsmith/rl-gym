"""Customer, group and agent lookup tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

CUSTOMER_SELECT = """
SELECT cu.id, cu.name, cu.email, cu.phone, cu.organization_id, o.name AS organization_name,
       o.plan AS organization_plan, cu.locale, cu.is_vip, cu.created_at
FROM customers cu LEFT JOIN organizations o ON o.id = cu.organization_id
"""


def _customer_view(row: dict) -> dict:
    return {**row, "is_vip": bool(row["is_vip"])}


def get_customer(ctx: ToolContext, *, customer_id: str) -> dict:
    row = ctx.db.one(CUSTOMER_SELECT + " WHERE cu.id = :id", id=customer_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Customer {customer_id!r} was not found.", {"entity": "customer", "id": customer_id})
    visible, params = c.visibility_clause(ctx)
    counts = ctx.db.one(
        "SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN t.status IN ('new', 'open', 'pending') THEN 1 ELSE 0 END), 0) AS open_count "
        f"FROM tickets t WHERE t.customer_id = :id AND {visible}",
        {**params, "id": customer_id},
    )
    return {"customer": _customer_view(row), "open_ticket_count": int(counts["open_count"]), "total_ticket_count": int(counts["total"])}


def search_customers(
    ctx: ToolContext,
    *,
    query: str | None = None,
    email: str | None = None,
    organization_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict = {}
    for index, term in enumerate(c.like_terms(query or "")):
        key = f"q{index}"
        params[key] = term
        where.append(
            f"(LOWER(cu.name) LIKE :{key} ESCAPE '\\' OR LOWER(cu.email) LIKE :{key} ESCAPE '\\' "
            f"OR LOWER(COALESCE(o.name, '')) LIKE :{key} ESCAPE '\\')"
        )
    if email:
        where.append("LOWER(cu.email) = :email")
        params["email"] = email.strip().lower()
    if organization_id:
        where.append("cu.organization_id = :org")
        params["org"] = organization_id
    result = ctx.paginate(
        CUSTOMER_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="customers",
        order_by="cu.name ASC, cu.id ASC",
        page=page,
        page_size=page_size,
    )
    result["customers"] = [_customer_view(row) for row in result["customers"]]
    return result


def get_customer_history(
    ctx: ToolContext,
    *,
    customer_id: str,
    status: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    if ctx.db.get("customers", customer_id) is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Customer {customer_id!r} was not found.", {"entity": "customer", "id": customer_id})
    visible, params = c.visibility_clause(ctx)
    where = [visible, "t.customer_id = :customer_id"]
    params["customer_id"] = customer_id
    if status:
        where.append("t.status = :status")
        params["status"] = status
    result = ctx.paginate(
        c.TICKET_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="tickets",
        order_by="t.created_at DESC, t.id ASC",
        page=page,
        page_size=page_size,
    )
    return {"customer_id": customer_id, "tickets": c.summaries(ctx, result["tickets"]), "_meta": result["_meta"]}


def list_groups(ctx: ToolContext) -> dict:
    mine = c.my_group_ids(ctx)
    rows = ctx.db.query(
        "SELECT g.id, g.name, g.description, g.is_restricted, "
        "(SELECT COUNT(*) FROM agent_groups ag WHERE ag.group_id = g.id) AS member_count "
        "FROM groups g ORDER BY g.name"
    )
    return {
        "groups": [
            {**row, "is_restricted": bool(row["is_restricted"]), "member_count": int(row["member_count"]), "you_are_member": row["id"] in mine}
            for row in rows
        ]
    }


def list_agents(
    ctx: ToolContext,
    *,
    group_id: str | None = None,
    active_only: bool = False,
    query: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict = {}
    if group_id:
        if ctx.db.get("groups", group_id) is None:
            raise ToolError(ErrorCode.NOT_FOUND, f"Group {group_id!r} was not found.", {"entity": "group", "id": group_id})
        where.append("EXISTS (SELECT 1 FROM agent_groups ag WHERE ag.agent_id = a.id AND ag.group_id = :group_id)")
        params["group_id"] = group_id
    if active_only:
        where.append("a.is_active = 1")
    for index, term in enumerate(c.like_terms(query or "")):
        params[f"q{index}"] = term
        where.append(f"LOWER(a.name) LIKE :q{index} ESCAPE '\\'")
    result = ctx.paginate(
        "SELECT a.id, a.name, a.email, a.role, a.is_active FROM support_agents a WHERE " + " AND ".join(where),
        params,
        key="agents",
        order_by="a.name ASC, a.id ASC",
        page=page,
        page_size=page_size,
    )
    agents = []
    for row in result["agents"]:
        groups = ctx.db.query("SELECT group_id FROM agent_groups WHERE agent_id = :a ORDER BY group_id", a=row["id"])
        agents.append({**row, "is_active": bool(row["is_active"]), "groups": [g["group_id"] for g in groups]})
    result["agents"] = agents
    return result
