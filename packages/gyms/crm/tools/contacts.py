"""Contact tools: search, retrieve, create and update."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def _ensure_email_free(ctx: ToolContext, account: dict, email: str, *, ignore_contact_id: str | None = None) -> None:
    """Contact emails are unique per account (the same address may exist on other accounts)."""
    existing = ctx.db.one("SELECT id FROM contacts WHERE account_id = :a AND email = :e", a=account["id"], e=email)
    if existing is not None and existing["id"] != ignore_contact_id:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Account {account['id']} ({account['name']}) already has a contact with the email {email} "
            f"({existing['id']}). Contact emails must be unique within an account.",
            {"account_id": account["id"], "email": email, "existing_contact_id": existing["id"]},
        )


def search_contacts(
    ctx: ToolContext,
    *,
    query: str | None = None,
    account_id: str | None = None,
    email: str | None = None,
    status: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    visible, params = c.account_visibility(ctx, "c.account_id")
    where = [visible]
    if query is not None:
        c.add_search_terms(
            query, "c.first_name || ' ' || c.last_name || ' ' || c.email || ' ' || COALESCE(c.title, '')", where, params
        )
    if account_id is not None:
        c.load_account(ctx, account_id)
        where.append("c.account_id = :account_id")
        params["account_id"] = account_id
    if email is not None:
        where.append("c.email = :email")
        params["email"] = c.normalize_email(email)
    if status is not None:
        where.append("c.status = :status")
        params["status"] = status
    result = ctx.paginate(
        c.CONTACT_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="contacts",
        order_by="lower(c.last_name) ASC, lower(c.first_name) ASC, c.id ASC",
        page=page,
        page_size=page_size,
    )
    result["contacts"] = [c.contact_view(row) for row in result["contacts"]]
    return result


def get_contact(ctx: ToolContext, *, contact_id: str) -> dict:
    row = c.load_contact(ctx, contact_id)
    notes, note_count = c.recent_notes(ctx, "contact", contact_id)
    return {"contact": c.contact_view(row), "recent_notes": notes, "note_count": note_count}


def insert_contact(
    ctx: ToolContext, account: dict, *, first_name: str, last_name: str, email: str, phone: str | None, title: str | None
) -> str:
    """Insert a contact (email already normalised and checked) and write its audit row. Returns the new id."""
    now = ctx.now_iso()
    contact_id = ctx.ids.next("contacts", prefix="con_", width=4)
    ctx.db.insert(
        "contacts",
        {
            "id": contact_id,
            "account_id": account["id"],
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "phone": phone,
            "title": title,
            "status": "active",
            "created_at": now,
            "updated_at": now,
        },
    )
    c.record_activity(
        ctx, "contact_created", "contact", contact_id, account["id"], f"Contact {first_name} {last_name} added."
    )
    return contact_id


def create_contact(
    ctx: ToolContext,
    *,
    account_id: str,
    first_name: str,
    last_name: str,
    email: str,
    phone: str | None = None,
    title: str | None = None,
) -> dict:
    account = c.load_account(ctx, account_id)
    normalized = c.normalize_email(email)
    _ensure_email_free(ctx, account, normalized)
    contact_id = insert_contact(
        ctx,
        account,
        first_name=c.clean_text(first_name, "first_name"),
        last_name=c.clean_text(last_name, "last_name"),
        email=normalized,
        phone=None if phone is None else c.clean_text(phone, "phone"),
        title=None if title is None else c.clean_text(title, "title"),
    )
    return {"contact": c.contact_view(c.load_contact(ctx, contact_id))}


def update_contact(
    ctx: ToolContext,
    *,
    contact_id: str,
    first_name: str | None = None,
    last_name: str | None = None,
    email: str | None = None,
    phone: Any = c.UNSET,
    title: Any = c.UNSET,
    status: str | None = None,
) -> dict:
    contact = c.load_contact(ctx, contact_id)
    updates: dict[str, Any] = {}
    for field, value in (("first_name", first_name), ("last_name", last_name)):
        if value is not None:
            updates[field] = c.clean_text(value, field)
    if email is not None:
        updates["email"] = c.normalize_email(email)
    for field, value in (("phone", phone), ("title", title)):
        if value is not c.UNSET:
            updates[field] = None if value is None else c.clean_text(value, field)
    if status is not None:
        updates["status"] = status
    if not updates:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide at least one field to update (first_name, last_name, email, phone, title, status).",
            {"reason": "no_fields"},
        )
    changes = c.collect_changes(contact, updates)
    if "email" in changes:
        account = {"id": contact["account_id"], "name": contact["account_name"]}
        _ensure_email_free(ctx, account, updates["email"], ignore_contact_id=contact_id)
    if changes:
        ctx.db.update("contacts", {**{f: new for f, (_, new) in changes.items()}, "updated_at": ctx.now_iso()}, {"id": contact_id})
        c.record_field_changes(ctx, "contact_updated", "contact", contact_id, contact["account_id"], "Contact", changes)
    return {"contact": c.contact_view(c.load_contact(ctx, contact_id)), "changed_fields": sorted(changes)}
