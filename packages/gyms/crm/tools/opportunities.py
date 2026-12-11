"""Opportunity tools: search, retrieve, create, field updates and the stage machine."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def _require_contact_on_account(ctx: ToolContext, contact_id: str, account_id: str, field: str) -> dict:
    contact = c.load_contact(ctx, contact_id)
    if contact["account_id"] != account_id:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Contact {contact_id} belongs to account {contact['account_id']} ({contact['account_name']}), "
            f"not to account {account_id}.",
            {"field": field, "reason": "contact_not_on_account", "contact_account_id": contact["account_id"]},
        )
    return contact


def search_opportunities(
    ctx: ToolContext,
    *,
    query: str | None = None,
    account_id: str | None = None,
    owner_id: str | None = None,
    stage: str | None = None,
    state: str | None = None,
    min_amount_cents: int | None = None,
    close_date_before: str | None = None,
    close_date_after: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    visible, params = c.account_visibility(ctx, "o.account_id")
    where = [visible]
    if query is not None:
        c.add_search_terms(query, "o.name || ' ' || a.name", where, params)
    if account_id is not None:
        c.load_account(ctx, account_id)
        where.append("o.account_id = :account_id")
        params["account_id"] = account_id
    if owner_id is not None:
        c.load_rep(ctx, owner_id)
        where.append("o.owner_id = :owner_id")
        params["owner_id"] = owner_id
    if stage is not None:
        where.append("o.stage = :stage")
        params["stage"] = stage
    if state is not None:
        where.append("o.stage IN ('closed_won', 'closed_lost')" if state == "closed" else "o.stage NOT IN ('closed_won', 'closed_lost')")
    if min_amount_cents is not None:
        where.append("o.amount_cents >= :min_amount")
        params["min_amount"] = min_amount_cents
    if close_date_before is not None:
        where.append("o.close_date < :close_before")
        params["close_before"] = c.parse_date(close_date_before, "close_date_before").isoformat()
    if close_date_after is not None:
        where.append("o.close_date >= :close_after")
        params["close_after"] = c.parse_date(close_date_after, "close_date_after").isoformat()
    result = ctx.paginate(
        c.OPPORTUNITY_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="opportunities",
        order_by="o.updated_at DESC, o.id DESC",
        page=page,
        page_size=page_size,
    )
    result["opportunities"] = [c.opportunity_summary(row) for row in result["opportunities"]]
    return result


def get_opportunity(ctx: ToolContext, *, opportunity_id: str) -> dict:
    row = c.load_opportunity(ctx, opportunity_id)
    notes, note_count = c.recent_notes(ctx, "opportunity", opportunity_id)
    return {
        "opportunity": c.opportunity_view(row),
        "allowed_next_stages": c.allowed_stage_targets(row["stage"]),
        "recent_notes": notes,
        "note_count": note_count,
    }


def insert_opportunity(
    ctx: ToolContext,
    account: dict,
    *,
    name: str,
    stage: str,
    owner_id: str,
    amount_cents: int | None,
    close_date: str | None,
    primary_contact_id: str | None,
    next_step: str | None,
) -> str:
    """Insert an open opportunity (arguments already validated) and write its audit row. Returns the new id."""
    now = ctx.now_iso()
    opportunity_id = ctx.ids.next("opportunities", prefix="opp_", width=4)
    ctx.db.insert(
        "opportunities",
        {
            "id": opportunity_id,
            "name": name,
            "account_id": account["id"],
            "primary_contact_id": primary_contact_id,
            "owner_id": owner_id,
            "stage": stage,
            "probability": c.STAGE_PROBABILITY[stage],
            "amount_cents": amount_cents,
            "close_date": close_date,
            "loss_reason": None,
            "next_step": next_step,
            "created_at": now,
            "updated_at": now,
            "closed_at": None,
        },
    )
    c.record_activity(
        ctx,
        "opportunity_created",
        "opportunity",
        opportunity_id,
        account["id"],
        f"Opportunity {name} created in stage {stage}.",
    )
    return opportunity_id


def create_opportunity(
    ctx: ToolContext,
    *,
    account_id: str,
    name: str,
    amount_cents: int | None = None,
    close_date: str | None = None,
    primary_contact_id: str | None = None,
    next_step: str | None = None,
) -> dict:
    account = c.load_account(ctx, account_id)
    if primary_contact_id is not None:
        _require_contact_on_account(ctx, primary_contact_id, account_id, "primary_contact_id")
    opportunity_id = insert_opportunity(
        ctx,
        account,
        name=c.clean_text(name, "name"),
        stage="prospecting",
        owner_id=ctx.principal.user_id,
        amount_cents=amount_cents,
        close_date=None if close_date is None else c.require_not_past(ctx, close_date, "close_date"),
        primary_contact_id=primary_contact_id,
        next_step=None if next_step is None else c.clean_text(next_step, "next_step"),
    )
    return {"opportunity": c.opportunity_view(c.load_opportunity(ctx, opportunity_id))}


def update_opportunity(
    ctx: ToolContext,
    *,
    opportunity_id: str,
    name: str | None = None,
    amount_cents: int | None = None,
    close_date: Any = c.UNSET,
    primary_contact_id: Any = c.UNSET,
    next_step: Any = c.UNSET,
) -> dict:
    opportunity = c.load_opportunity(ctx, opportunity_id)
    if opportunity["stage"] in c.CLOSED_STAGES:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Opportunity {opportunity_id} is {opportunity['stage']} and immutable: only notes can be added.",
            {"opportunity_id": opportunity_id, "current_stage": opportunity["stage"]},
        )
    updates: dict[str, Any] = {}
    if name is not None:
        updates["name"] = c.clean_text(name, "name")
    if amount_cents is not None:
        updates["amount_cents"] = amount_cents
    if close_date is not c.UNSET:
        # Re-sending the stored date is a no-op even when that date has already slipped into the past.
        if close_date is None or close_date == opportunity["close_date"]:
            updates["close_date"] = close_date
        else:
            updates["close_date"] = c.require_not_past(ctx, close_date, "close_date")
    if primary_contact_id is not c.UNSET:
        if primary_contact_id is not None:
            _require_contact_on_account(ctx, primary_contact_id, opportunity["account_id"], "primary_contact_id")
        updates["primary_contact_id"] = primary_contact_id
    if next_step is not c.UNSET:
        updates["next_step"] = None if next_step is None else c.clean_text(next_step, "next_step")
    if not updates:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide at least one field to update (name, amount_cents, close_date, primary_contact_id, next_step). "
            "Use update_opportunity_stage to change the stage.",
            {"reason": "no_fields"},
        )
    changes = c.collect_changes(opportunity, updates)
    if changes:
        ctx.db.update(
            "opportunities", {**{f: new for f, (_, new) in changes.items()}, "updated_at": ctx.now_iso()}, {"id": opportunity_id}
        )
        c.record_field_changes(
            ctx, "opportunity_updated", "opportunity", opportunity_id, opportunity["account_id"], "Opportunity", changes
        )
    return {"opportunity": c.opportunity_view(c.load_opportunity(ctx, opportunity_id)), "changed_fields": sorted(changes)}


def update_opportunity_stage(
    ctx: ToolContext,
    *,
    opportunity_id: str,
    stage: str,
    amount_cents: int | None = None,
    loss_reason: str | None = None,
) -> dict:
    opportunity = c.load_opportunity(ctx, opportunity_id)
    current = opportunity["stage"]
    allowed = c.allowed_stage_targets(current)
    details = {"opportunity_id": opportunity_id, "current_stage": current, "requested_stage": stage, "allowed": allowed}
    if current in c.CLOSED_STAGES:
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Opportunity {opportunity_id} is {current}. Closed opportunities are immutable: only notes can be added.",
            details,
        )
    if stage not in allowed:
        if stage == current:
            hint = "it is already in that stage"
        elif stage == "closed_won":
            hint = "an opportunity can only be won from negotiation"
        else:
            hint = "stages move one step at a time"
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot move opportunity {opportunity_id} from {current} to {stage} ({hint}; allowed from {current}: "
            f"{', '.join(allowed)}).",
            details,
        )
    if stage == "closed_lost" and loss_reason is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "loss_reason is required when moving an opportunity to closed_lost.",
            {"field": "loss_reason", "reason": "loss_reason_required"},
        )
    if stage != "closed_lost" and loss_reason is not None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "loss_reason can only be given when the new stage is closed_lost.",
            {"field": "loss_reason", "reason": "loss_reason_not_applicable"},
        )
    amount = amount_cents if amount_cents is not None else opportunity["amount_cents"]
    if stage in c.AMOUNT_REQUIRED_STAGES and amount is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"Opportunity {opportunity_id} has no amount. An amount is required from the proposal stage on: pass "
            "amount_cents with this call or set it with update_opportunity first.",
            {"field": "amount_cents", "reason": "amount_required", "requested_stage": stage},
        )

    now = ctx.now_iso()
    values: dict[str, Any] = {"stage": stage, "probability": c.STAGE_PROBABILITY[stage], "updated_at": now}
    if amount != opportunity["amount_cents"]:
        values["amount_cents"] = amount
    if stage in c.CLOSED_STAGES:
        values["close_date"] = c.today(ctx).isoformat()
        values["closed_at"] = now
        values["loss_reason"] = loss_reason
    ctx.db.update("opportunities", values, {"id": opportunity_id})
    if "amount_cents" in values:
        c.record_field_changes(
            ctx,
            "opportunity_updated",
            "opportunity",
            opportunity_id,
            opportunity["account_id"],
            "Opportunity",
            {"amount_cents": (opportunity["amount_cents"], amount)},
        )
    suffix = f" (loss reason: {loss_reason})" if loss_reason else ""
    c.record_activity(
        ctx,
        "opportunity_stage_changed",
        "opportunity",
        opportunity_id,
        opportunity["account_id"],
        f"Stage changed from {current} to {stage}{suffix}.",
        field="stage",
        old=current,
        new=stage,
    )
    return {"opportunity": c.opportunity_view(c.load_opportunity(ctx, opportunity_id)), "previous_stage": current}
