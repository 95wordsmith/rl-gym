"""Lead tools: search, retrieve, create, the status machine, assignment and conversion."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c
from .contacts import insert_contact
from .opportunities import insert_opportunity


def search_leads(
    ctx: ToolContext,
    *,
    query: str | None = None,
    status: str | None = None,
    owner_id: str | None = None,
    unassigned: bool | None = None,
    source: str | None = None,
    campaign: str | None = None,
    region: str | None = None,
    created_before: str | None = None,
    created_after: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict[str, Any] = {}
    if query is not None:
        c.add_search_terms(query, "l.first_name || ' ' || l.last_name || ' ' || l.company || ' ' || l.email", where, params)
    if owner_id is not None and unassigned:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "owner_id and unassigned=true cannot be combined: an unassigned lead has no owner.",
            {"fields": ["owner_id", "unassigned"]},
        )
    if owner_id is not None:
        c.load_rep(ctx, owner_id)
        where.append("l.owner_id = :owner_id")
        params["owner_id"] = owner_id
    if unassigned is True:
        where.append("l.owner_id IS NULL")
    elif unassigned is False:
        where.append("l.owner_id IS NOT NULL")
    for column, value in (("status", status), ("source", source), ("region", region)):
        if value is not None:
            where.append(f"l.{column} = :{column}")
            params[column] = value
    if campaign is not None:
        phrase = " ".join(c.clean_text(campaign, "campaign").lower().split())
        where.append("lower(COALESCE(l.campaign, '')) LIKE :campaign ESCAPE '\\'")
        params["campaign"] = f"%{c.escape_like(phrase)}%"
    if created_before is not None:
        where.append("l.created_at < :created_before")
        params["created_before"] = c.parse_date(created_before, "created_before").isoformat() + "T00:00:00Z"
    if created_after is not None:
        where.append("l.created_at >= :created_after")
        params["created_after"] = c.parse_date(created_after, "created_after").isoformat() + "T00:00:00Z"
    result = ctx.paginate(
        c.LEAD_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="leads",
        order_by="l.created_at DESC, l.id DESC",
        page=page,
        page_size=page_size,
    )
    result["leads"] = [c.lead_summary(row) for row in result["leads"]]
    return result


def get_lead(ctx: ToolContext, *, lead_id: str) -> dict:
    row = c.load_lead(ctx, lead_id)
    notes, note_count = c.recent_notes(ctx, "lead", lead_id)
    return {"lead": c.lead_view(row), "recent_notes": notes, "note_count": note_count}


def create_lead(
    ctx: ToolContext,
    *,
    first_name: str,
    last_name: str,
    company: str,
    email: str,
    source: str,
    phone: str | None = None,
    title: str | None = None,
    campaign: str | None = None,
    region: str | None = None,
) -> dict:
    normalized = c.normalize_email(email)
    duplicate = ctx.db.one(
        "SELECT id, status FROM leads WHERE email = :e AND status IN ('new', 'contacted', 'qualified') ORDER BY id",
        e=normalized,
    )
    if duplicate is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"An open lead with the email {normalized} already exists ({duplicate['id']}, status {duplicate['status']}). "
            "Work that lead instead of creating a duplicate.",
            {"email": normalized, "existing_lead_id": duplicate["id"]},
        )
    first = c.clean_text(first_name, "first_name")
    last = c.clean_text(last_name, "last_name")
    company_name = c.clean_text(company, "company")
    now = ctx.now_iso()
    lead_id = ctx.ids.next("leads", prefix="lead_", width=4)
    ctx.db.insert(
        "leads",
        {
            "id": lead_id,
            "first_name": first,
            "last_name": last,
            "company": company_name,
            "title": None if title is None else c.clean_text(title, "title"),
            "email": normalized,
            "phone": None if phone is None else c.clean_text(phone, "phone"),
            "source": source,
            "campaign": None if campaign is None else c.clean_text(campaign, "campaign"),
            "region": region or ctx.principal.record.get("region") or "north_america",
            "status": "new",
            "owner_id": ctx.principal.user_id,
            "disqualification_reason": None,
            "converted_account_id": None,
            "converted_contact_id": None,
            "converted_opportunity_id": None,
            "converted_at": None,
            "created_at": now,
            "updated_at": now,
        },
    )
    c.record_activity(ctx, "lead_created", "lead", lead_id, None, f"Lead {first} {last} ({company_name}) created.")
    return {"lead": c.lead_view(c.load_lead(ctx, lead_id))}


def update_lead_status(ctx: ToolContext, *, lead_id: str, status: str, reason: str | None = None) -> dict:
    lead = c.load_lead(ctx, lead_id)
    current = lead["status"]
    allowed = list(c.LEAD_TRANSITIONS[current])
    details = {"lead_id": lead_id, "current_status": current, "requested_status": status, "allowed": allowed}
    if status not in allowed:
        if not allowed:
            hint = f"a {current} lead is closed and its status can no longer change"
        elif status == current:
            hint = "it is already in that status"
        else:
            hint = f"allowed from {current}: {', '.join(allowed)}"
        raise ToolError(
            ErrorCode.INVALID_TRANSITION, f"Cannot move lead {lead_id} from {current} to {status} ({hint}).", details
        )
    if status == "disqualified" and reason is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "reason is required when disqualifying a lead.",
            {"field": "reason", "reason": "reason_required"},
        )
    if status != "disqualified" and reason is not None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "reason can only be given when the new status is disqualified.",
            {"field": "reason", "reason": "reason_not_applicable"},
        )
    ctx.db.update(
        "leads", {"status": status, "disqualification_reason": reason, "updated_at": ctx.now_iso()}, {"id": lead_id}
    )
    suffix = f" (reason: {reason})" if reason else ""
    c.record_activity(
        ctx,
        "lead_status_changed",
        "lead",
        lead_id,
        None,
        f"Lead status changed from {current} to {status}{suffix}.",
        field="status",
        old=current,
        new=status,
    )
    return {"lead": c.lead_view(c.load_lead(ctx, lead_id)), "previous_status": current}


def assign_lead(ctx: ToolContext, *, lead_id: str, owner_id: str) -> dict:
    lead = c.load_lead(ctx, lead_id)
    new_owner = c.load_rep(ctx, owner_id)
    previous = lead["owner_id"]
    if lead["status"] not in c.LEAD_OPEN_STATUSES:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Lead {lead_id} is {lead['status']} and can no longer be reassigned.",
            {"lead_id": lead_id, "current_status": lead["status"]},
        )
    if previous == owner_id:
        return {"lead": c.lead_view(lead), "previous_owner_id": previous, "changed": False}
    if previous is not None and previous != ctx.principal.user_id and not ctx.principal.has("leads:reassign"):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Lead {lead_id} is owned by {lead['owner_name']} ({previous}). Only sales managers can reassign a lead "
            "that is owned by another rep; you can reassign your own leads and claim unassigned ones.",
            {"lead_id": lead_id, "current_owner_id": previous, "missing_permissions": ["leads:reassign"], "role": ctx.principal.role},
        )
    if not new_owner["is_active"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{new_owner['name']} ({owner_id}) is no longer active and cannot own leads.",
            {"field": "owner_id", "reason": "rep_inactive"},
        )
    if new_owner["role"] not in c.SELLING_ROLES:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{new_owner['name']} ({owner_id}) has the role {new_owner['role']}; only SDRs, sales reps and sales "
            "managers can own leads.",
            {"field": "owner_id", "reason": "not_a_seller", "role": new_owner["role"]},
        )
    ctx.db.update("leads", {"owner_id": owner_id, "updated_at": ctx.now_iso()}, {"id": lead_id})
    c.record_activity(
        ctx,
        "lead_assigned",
        "lead",
        lead_id,
        None,
        f"Lead reassigned from {lead['owner_name'] or 'unassigned'} to {new_owner['name']}.",
        field="owner_id",
        old=previous,
        new=owner_id,
    )
    return {"lead": c.lead_view(c.load_lead(ctx, lead_id)), "previous_owner_id": previous, "changed": True}


def _conversion_owner(ctx: ToolContext, lead: dict) -> str:
    """Records created by a conversion belong to the lead's owner; unassigned leads and leads of reps who left go to the caller."""
    if lead["owner_id"] is not None:
        owner = ctx.db.get("sales_reps", lead["owner_id"])
        if owner is not None and owner["is_active"]:
            return lead["owner_id"]
    return ctx.principal.user_id


def _account_for_conversion(ctx: ToolContext, lead: dict, account_id: str | None, owner_id: str) -> tuple[dict, bool]:
    """Link the given account, or create one from the lead's company (never a second one with the same name)."""
    if account_id is not None:
        return c.load_account(ctx, account_id), False
    name = lead["company"].strip()
    existing = ctx.db.one("SELECT id, name FROM accounts WHERE lower(name) = lower(:n) ORDER BY id", n=name)
    if existing is not None:
        visible = existing["id"] not in c.hidden_account_ids(ctx)
        raise ToolError(
            ErrorCode.CONFLICT,
            f"An account named {existing['name']!r} already exists"
            + (f" ({existing['id']}). Pass account_id to link the lead to it" if visible else " but is confidential; ask a sales manager to convert this lead")
            + " instead of creating a duplicate account.",
            {"company": name, "existing_account_id": existing["id"] if visible else None},
        )
    now = ctx.now_iso()
    new_id = ctx.ids.next("accounts", prefix="acc_", width=3)
    ctx.db.insert(
        "accounts",
        {
            "id": new_id,
            "name": name,
            "industry": None,
            "region": lead["region"],
            "country": None,
            "city": None,
            "website": None,
            "phone": None,
            "employee_count": None,
            "tier": None,
            "status": "prospect",
            "owner_id": owner_id,
            "is_confidential": 0,
            "created_at": now,
            "updated_at": now,
        },
    )
    c.record_activity(ctx, "account_created", "account", new_id, new_id, f"Account {name} created from lead {lead['id']}.")
    return c.load_account(ctx, new_id), True


def _contact_for_conversion(ctx: ToolContext, lead: dict, account: dict, contact_id: str | None) -> tuple[str, bool]:
    """Link the given contact, reuse the account's contact with the lead's email, or create one from the lead."""
    if contact_id is not None:
        contact = c.load_contact(ctx, contact_id)
        if contact["account_id"] != account["id"]:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Contact {contact_id} belongs to account {contact['account_id']} ({contact['account_name']}), "
                f"not to account {account['id']} ({account['name']}).",
                {"field": "contact_id", "reason": "contact_not_on_account", "contact_account_id": contact["account_id"]},
            )
        return contact_id, False
    existing = ctx.db.one(
        "SELECT id FROM contacts WHERE account_id = :a AND email = :e", a=account["id"], e=lead["email"]
    )
    if existing is not None:
        return existing["id"], False
    new_id = insert_contact(
        ctx,
        account,
        first_name=lead["first_name"],
        last_name=lead["last_name"],
        email=lead["email"],
        phone=lead["phone"],
        title=lead["title"],
    )
    return new_id, True


def convert_lead(
    ctx: ToolContext,
    *,
    lead_id: str,
    account_id: str | None = None,
    contact_id: str | None = None,
    opportunity_id: str | None = None,
    opportunity_name: str | None = None,
    amount_cents: int | None = None,
    close_date: str | None = None,
) -> dict:
    lead = c.load_lead(ctx, lead_id)
    if lead["status"] != "qualified":
        allowed = list(c.LEAD_TRANSITIONS[lead["status"]])
        if lead["status"] in ("converted", "disqualified"):
            hint = f"it is already {lead['status']}"
        else:
            hint = "only qualified leads can be converted; move it through contacted and qualified with update_lead_status first"
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot convert lead {lead_id} from status {lead['status']} ({hint}).",
            {"lead_id": lead_id, "current_status": lead["status"], "requested_status": "converted", "allowed": allowed},
        )
    if contact_id is not None and account_id is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "contact_id can only be used together with account_id (an existing contact lives on an existing account).",
            {"field": "contact_id", "reason": "account_id_required"},
        )
    if opportunity_id is not None:
        if account_id is None:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                "opportunity_id can only be used together with account_id (an existing opportunity lives on an existing account).",
                {"field": "opportunity_id", "reason": "account_id_required"},
            )
        extra = [
            name
            for name, value in (("opportunity_name", opportunity_name), ("amount_cents", amount_cents), ("close_date", close_date))
            if value is not None
        ]
        if extra:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"{', '.join(extra)} only apply when a new opportunity is created; they cannot be combined with opportunity_id.",
                {"fields": extra, "reason": "not_applicable_with_opportunity_id"},
            )
    expected_close = None if close_date is None else c.require_not_past(ctx, close_date, "close_date")
    owner_id = _conversion_owner(ctx, lead)

    account, account_created = _account_for_conversion(ctx, lead, account_id, owner_id)
    linked_contact_id, contact_created = _contact_for_conversion(ctx, lead, account, contact_id)

    if opportunity_id is not None:
        opportunity = c.load_opportunity(ctx, opportunity_id)
        if opportunity["account_id"] != account["id"]:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Opportunity {opportunity_id} belongs to account {opportunity['account_id']} "
                f"({opportunity['account_name']}), not to account {account['id']} ({account['name']}).",
                {"field": "opportunity_id", "reason": "opportunity_not_on_account", "opportunity_account_id": opportunity["account_id"]},
            )
        if opportunity["stage"] in c.CLOSED_STAGES:
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Opportunity {opportunity_id} is {opportunity['stage']} and immutable; a lead cannot be linked to a "
                "closed opportunity. Omit opportunity_id to create a new one.",
                {"opportunity_id": opportunity_id, "current_stage": opportunity["stage"]},
            )
        linked_opportunity_id, opportunity_created = opportunity_id, False
    else:
        name = c.clean_text(opportunity_name, "opportunity_name") if opportunity_name is not None else f"{account['name']} - New Business"
        linked_opportunity_id = insert_opportunity(
            ctx,
            account,
            name=name,
            stage="qualification",
            owner_id=owner_id,
            amount_cents=amount_cents,
            close_date=expected_close,
            primary_contact_id=linked_contact_id,
            next_step=None,
        )
        opportunity_created = True

    now = ctx.now_iso()
    ctx.db.update(
        "leads",
        {
            "status": "converted",
            "converted_account_id": account["id"],
            "converted_contact_id": linked_contact_id,
            "converted_opportunity_id": linked_opportunity_id,
            "converted_at": now,
            "updated_at": now,
        },
        {"id": lead_id},
    )
    c.record_activity(
        ctx,
        "lead_converted",
        "lead",
        lead_id,
        account["id"],
        f"Lead {lead['first_name']} {lead['last_name']} converted (account {account['id']}, contact {linked_contact_id}, "
        f"opportunity {linked_opportunity_id}).",
        field="status",
        old="qualified",
        new="converted",
    )
    return {
        "lead": c.lead_view(c.load_lead(ctx, lead_id)),
        "account": c.account_summary(account),
        "contact": c.contact_view(c.load_contact(ctx, linked_contact_id)),
        "opportunity": c.opportunity_summary(c.load_opportunity(ctx, linked_opportunity_id)),
        "created": {"account": account_created, "contact": contact_created, "opportunity": opportunity_created},
    }
