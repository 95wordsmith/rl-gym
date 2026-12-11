"""Account tools: search, retrieve, history and updates."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def search_accounts(
    ctx: ToolContext,
    *,
    query: str | None = None,
    region: str | None = None,
    industry: str | None = None,
    status: str | None = None,
    tier: str | None = None,
    owner_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    visible, params = c.account_visibility(ctx, "a.id")
    where = [visible]
    if query is not None:
        c.add_search_terms(query, "a.name || ' ' || COALESCE(a.city, '') || ' ' || COALESCE(a.country, '')", where, params)
    for column, value in (("region", region), ("industry", industry), ("status", status), ("tier", tier)):
        if value is not None:
            where.append(f"a.{column} = :{column}")
            params[column] = value
    if owner_id is not None:
        c.load_rep(ctx, owner_id)
        where.append("a.owner_id = :owner_id")
        params["owner_id"] = owner_id
    result = ctx.paginate(
        c.ACCOUNT_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="accounts",
        order_by="lower(a.name) ASC, a.id ASC",
        page=page,
        page_size=page_size,
    )
    result["accounts"] = [c.account_summary(row) for row in result["accounts"]]
    return result


def get_account(ctx: ToolContext, *, account_id: str) -> dict:
    row = c.load_account(ctx, account_id)
    notes, note_count = c.recent_notes(ctx, "account", account_id)
    counts = {
        "contacts": ctx.db.scalar("SELECT COUNT(*) FROM contacts WHERE account_id = :a", a=account_id),
        "open_opportunities": ctx.db.scalar(
            "SELECT COUNT(*) FROM opportunities WHERE account_id = :a AND stage NOT IN ('closed_won', 'closed_lost')",
            a=account_id,
        ),
        "open_tasks": ctx.db.scalar("SELECT COUNT(*) FROM tasks WHERE account_id = :a AND status = 'open'", a=account_id),
        "notes": note_count,
    }
    return {
        "account": c.account_view(row),
        "counts": {key: int(value or 0) for key, value in counts.items()},
        "recent_notes": notes,
    }


def get_account_history(
    ctx: ToolContext,
    *,
    account_id: str,
    activity_type: str | None = None,
    entity_type: str | None = None,
    since: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    account = c.load_account(ctx, account_id)
    where = ["v.account_id = :account_id"]
    params: dict[str, Any] = {"account_id": account_id}
    if activity_type is not None:
        where.append("v.activity_type = :activity_type")
        params["activity_type"] = activity_type
    if entity_type is not None:
        where.append("v.entity_type = :entity_type")
        params["entity_type"] = entity_type
    if since is not None:
        where.append("v.occurred_at >= :since")
        params["since"] = c.parse_date(since, "since").isoformat() + "T00:00:00Z"
    result = ctx.paginate(
        c.ACTIVITY_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="activities",
        order_by="v.occurred_at DESC, v.id DESC",
        page=page,
        page_size=page_size,
    )
    return {
        "account_id": account["id"],
        "account_name": account["name"],
        "activities": [c.activity_view(row) for row in result["activities"]],
        "_meta": result["_meta"],
    }


def update_account(
    ctx: ToolContext,
    *,
    account_id: str,
    industry: str | None = None,
    phone: Any = c.UNSET,
    website: Any = c.UNSET,
    city: str | None = None,
    country: str | None = None,
    employee_count: int | None = None,
    tier: str | None = None,
    status: str | None = None,
) -> dict:
    account = c.load_account(ctx, account_id)
    updates: dict[str, Any] = {}
    for field, value in (("industry", industry), ("tier", tier), ("status", status), ("employee_count", employee_count)):
        if value is not None:
            updates[field] = value
    for field, value in (("city", city), ("country", country)):
        if value is not None:
            updates[field] = c.clean_text(value, field)
    for field, value in (("phone", phone), ("website", website)):
        if value is not c.UNSET:
            updates[field] = None if value is None else c.clean_text(value, field)
    if not updates:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide at least one field to update (industry, phone, website, city, country, employee_count, tier, status).",
            {"reason": "no_fields"},
        )
    changes = c.collect_changes(account, updates)
    if changes:
        ctx.db.update("accounts", {**{f: new for f, (_, new) in changes.items()}, "updated_at": ctx.now_iso()}, {"id": account_id})
        c.record_field_changes(ctx, "account_updated", "account", account_id, account_id, "Account", changes)
    return {"account": c.account_view(c.load_account(ctx, account_id)), "changed_fields": sorted(changes)}
