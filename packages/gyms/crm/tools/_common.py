"""Shared helpers for the CRM tools: constants, row shaping, loaders, visibility and the audit trail."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError, placeholders

# --------------------------------------------------------------------------- domain constants
LEAD_OPEN_STATUSES = ("new", "contacted", "qualified")
#: Transitions `update_lead_status` may perform. `converted` is only reachable through `convert_lead`.
LEAD_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "new": ("contacted", "disqualified"),
    "contacted": ("qualified", "disqualified"),
    "qualified": ("disqualified",),
    "converted": (),
    "disqualified": (),
}
STAGE_ORDER = ("prospecting", "qualification", "proposal", "negotiation")
CLOSED_STAGES = ("closed_won", "closed_lost")
STAGE_PROBABILITY = {
    "prospecting": 10,
    "qualification": 25,
    "proposal": 50,
    "negotiation": 75,
    "closed_won": 100,
    "closed_lost": 0,
}
#: Stages an opportunity can only be in when it has an amount.
AMOUNT_REQUIRED_STAGES = ("proposal", "negotiation", "closed_won")
#: Roles that can own leads and be assigned follow-ups.
SELLING_ROLES = ("sdr", "sales_rep", "sales_manager")
ENTITY_LABELS = {"account": "Account", "contact": "Contact", "lead": "Lead", "opportunity": "Opportunity"}

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

UNSET: Any = object()

ACCOUNT_SELECT = """
SELECT a.*, r.name AS owner_name
FROM accounts a
JOIN sales_reps r ON r.id = a.owner_id
"""
CONTACT_SELECT = """
SELECT c.*, a.name AS account_name
FROM contacts c
JOIN accounts a ON a.id = c.account_id
"""
LEAD_SELECT = """
SELECT l.*, r.name AS owner_name
FROM leads l
LEFT JOIN sales_reps r ON r.id = l.owner_id
"""
OPPORTUNITY_SELECT = """
SELECT o.*, a.name AS account_name, r.name AS owner_name,
       pc.first_name || ' ' || pc.last_name AS primary_contact_name
FROM opportunities o
JOIN accounts a ON a.id = o.account_id
JOIN sales_reps r ON r.id = o.owner_id
LEFT JOIN contacts pc ON pc.id = o.primary_contact_id
"""
NOTE_SELECT = """
SELECT n.*, r.name AS author_name
FROM notes n
JOIN sales_reps r ON r.id = n.author_id
"""
TASK_SELECT = """
SELECT t.*, r.name AS assignee_name
FROM tasks t
JOIN sales_reps r ON r.id = t.assignee_id
"""
ACTIVITY_SELECT = """
SELECT v.*, r.name AS actor_name
FROM activities v
JOIN sales_reps r ON r.id = v.actor_id
"""


# --------------------------------------------------------------------------- small utilities
def escape_like(text: str) -> str:
    """Escape LIKE wildcards so ``text`` matches literally (use with ``ESCAPE '\\'``)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def like_terms(query: str) -> list[str]:
    """Lower-cased LIKE patterns, one per word, with wildcards escaped."""
    return [f"%{escape_like(word)}%" for word in query.lower().split()]


def add_search_terms(query: str, expression: str, where: list[str], params: dict[str, Any]) -> None:
    """Require every word of ``query`` to occur in ``expression`` (case-insensitive)."""
    terms = like_terms(query)
    if not terms:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
    for index, term in enumerate(terms):
        where.append(f"lower({expression}) LIKE :q{index} ESCAPE '\\'")
        params[f"q{index}"] = term


def clean_text(value: str, field: str) -> str:
    text = value.strip()
    if not text:
        raise ToolError(ErrorCode.VALIDATION_ERROR, f"{field} must not be empty.", {"field": field})
    return text


def normalize_email(value: str, field: str = "email") -> str:
    email = value.strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise ToolError(ErrorCode.VALIDATION_ERROR, f"{value!r} is not a valid email address.", {"field": field})
    return email


def today(ctx: ToolContext) -> date:
    """The current date of the frozen environment clock."""
    return ctx.now().date()


def parse_date(value: str, field: str) -> date:
    try:
        if not DATE_PATTERN.match(value):
            raise ValueError(value)
        return date.fromisoformat(value)
    except ValueError:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} must be a real calendar date in YYYY-MM-DD format, got {value!r}.",
            {"field": field},
        ) from None


def require_not_past(ctx: ToolContext, value: str, field: str) -> str:
    """Validate a date that must be today or later on the environment clock."""
    parsed = parse_date(value, field)
    current = today(ctx)
    if parsed < current:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} {value} is in the past; today is {current.isoformat()} in this environment.",
            {"field": field, "reason": "date_in_past", "today": current.isoformat()},
        )
    return parsed.isoformat()


def allowed_stage_targets(stage: str) -> list[str]:
    """Stages an opportunity in ``stage`` may move to: one step forward, one step back, or closed_lost."""
    if stage in CLOSED_STAGES:
        return []
    index = STAGE_ORDER.index(stage)
    allowed = [STAGE_ORDER[index + 1] if index + 1 < len(STAGE_ORDER) else "closed_won"]
    if index > 0:
        allowed.append(STAGE_ORDER[index - 1])
    allowed.append("closed_lost")
    return allowed


# --------------------------------------------------------------------------- visibility
def hidden_account_ids(ctx: ToolContext) -> list[str]:
    """Confidential accounts the acting rep may not see (not the owner, no accounts:read_confidential)."""
    if ctx.principal.has("accounts:read_confidential"):
        return []
    rows = ctx.db.query(
        "SELECT id FROM accounts WHERE is_confidential = 1 AND owner_id != :me ORDER BY id", me=ctx.principal.user_id
    )
    return [row["id"] for row in rows]


def account_visibility(ctx: ToolContext, column: str) -> tuple[str, dict[str, Any]]:
    """SQL condition excluding rows that belong to a hidden confidential account."""
    hidden = hidden_account_ids(ctx)
    if not hidden:
        return "1 = 1", {}
    names, params = placeholders("hid", hidden)
    return f"({column} IS NULL OR {column} NOT IN ({names}))", params


def _deny_confidential(ctx: ToolContext, account_id: str | None, what: str) -> None:
    if account_id is not None and account_id in hidden_account_ids(ctx):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"{what} belongs to a confidential account; only its owner and sales managers have access.",
            {"account_id": account_id, "reason": "confidential_account"},
        )


# --------------------------------------------------------------------------- loaders
def load_rep(ctx: ToolContext, rep_id: str) -> dict:
    row = ctx.db.get("sales_reps", rep_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Sales rep {rep_id!r} was not found.", {"entity": "sales_rep", "id": rep_id})
    return row


def load_account(ctx: ToolContext, account_id: str) -> dict:
    row = ctx.db.one(ACCOUNT_SELECT + " WHERE a.id = :id", id=account_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Account {account_id!r} was not found.", {"entity": "account", "id": account_id})
    _deny_confidential(ctx, row["id"], f"Account {account_id}")
    return row


def load_contact(ctx: ToolContext, contact_id: str) -> dict:
    row = ctx.db.one(CONTACT_SELECT + " WHERE c.id = :id", id=contact_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Contact {contact_id!r} was not found.", {"entity": "contact", "id": contact_id})
    _deny_confidential(ctx, row["account_id"], f"Contact {contact_id}")
    return row


def load_lead(ctx: ToolContext, lead_id: str) -> dict:
    row = ctx.db.one(LEAD_SELECT + " WHERE l.id = :id", id=lead_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Lead {lead_id!r} was not found.", {"entity": "lead", "id": lead_id})
    return row


def load_opportunity(ctx: ToolContext, opportunity_id: str) -> dict:
    row = ctx.db.one(OPPORTUNITY_SELECT + " WHERE o.id = :id", id=opportunity_id)
    if row is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"Opportunity {opportunity_id!r} was not found.",
            {"entity": "opportunity", "id": opportunity_id},
        )
    _deny_confidential(ctx, row["account_id"], f"Opportunity {opportunity_id}")
    return row


def load_task(ctx: ToolContext, task_id: str) -> dict:
    row = ctx.db.one(TASK_SELECT + " WHERE t.id = :id", id=task_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Task {task_id!r} was not found.", {"entity": "task", "id": task_id})
    _deny_confidential(ctx, row["account_id"], f"Task {task_id}")
    return row


def resolve_entity(ctx: ToolContext, entity_type: str, entity_id: str) -> tuple[dict, str | None]:
    """Load the record a note, activity or follow-up is attached to. Returns ``(row, account_id)``."""
    if entity_type == "account":
        row = load_account(ctx, entity_id)
        return row, row["id"]
    if entity_type == "contact":
        row = load_contact(ctx, entity_id)
        return row, row["account_id"]
    if entity_type == "opportunity":
        row = load_opportunity(ctx, entity_id)
        return row, row["account_id"]
    if entity_type == "lead":
        row = load_lead(ctx, entity_id)
        return row, row["converted_account_id"]
    raise ToolError(ErrorCode.VALIDATION_ERROR, f"Unknown entity_type {entity_type!r}.", {"field": "entity_type"})


def require_open_opportunity(entity_type: str, row: dict, action: str) -> None:
    """Closed opportunities accept notes only."""
    if entity_type == "opportunity" and row["stage"] in CLOSED_STAGES:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Opportunity {row['id']} is {row['stage']} and immutable: only notes can be added. "
            f"Attach the {action} to the account or a contact instead.",
            {"opportunity_id": row["id"], "current_stage": row["stage"]},
        )


# --------------------------------------------------------------------------- row shaping
def rep_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "title": row["title"],
        "role": row["role"],
        "team": row["team"],
        "region": row["region"],
        "manager_id": row["manager_id"],
        "is_active": bool(row["is_active"]),
    }


def account_summary(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "industry": row["industry"],
        "region": row["region"],
        "country": row["country"],
        "city": row["city"],
        "tier": row["tier"],
        "status": row["status"],
        "owner_id": row["owner_id"],
        "owner_name": row["owner_name"],
        "is_confidential": bool(row["is_confidential"]),
    }


def account_view(row: dict) -> dict:
    return {
        **account_summary(row),
        "website": row["website"],
        "phone": row["phone"],
        "employee_count": row["employee_count"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def contact_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "account_id": row["account_id"],
        "account_name": row["account_name"],
        "first_name": row["first_name"],
        "last_name": row["last_name"],
        "name": f"{row['first_name']} {row['last_name']}",
        "email": row["email"],
        "phone": row["phone"],
        "title": row["title"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def lead_summary(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": f"{row['first_name']} {row['last_name']}",
        "company": row["company"],
        "title": row["title"],
        "email": row["email"],
        "status": row["status"],
        "source": row["source"],
        "campaign": row["campaign"],
        "region": row["region"],
        "owner_id": row["owner_id"],
        "owner_name": row["owner_name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def lead_view(row: dict) -> dict:
    return {
        **lead_summary(row),
        "first_name": row["first_name"],
        "last_name": row["last_name"],
        "phone": row["phone"],
        "disqualification_reason": row["disqualification_reason"],
        "converted_account_id": row["converted_account_id"],
        "converted_contact_id": row["converted_contact_id"],
        "converted_opportunity_id": row["converted_opportunity_id"],
        "converted_at": row["converted_at"],
    }


def opportunity_summary(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "account_id": row["account_id"],
        "account_name": row["account_name"],
        "owner_id": row["owner_id"],
        "owner_name": row["owner_name"],
        "stage": row["stage"],
        "probability": row["probability"],
        "amount_cents": row["amount_cents"],
        "close_date": row["close_date"],
        "is_closed": row["stage"] in CLOSED_STAGES,
        "updated_at": row["updated_at"],
    }


def opportunity_view(row: dict) -> dict:
    return {
        **opportunity_summary(row),
        "primary_contact_id": row["primary_contact_id"],
        "primary_contact_name": row["primary_contact_name"],
        "loss_reason": row["loss_reason"],
        "next_step": row["next_step"],
        "created_at": row["created_at"],
        "closed_at": row["closed_at"],
    }


def note_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "entity_type": row["entity_type"],
        "entity_id": row["entity_id"],
        "account_id": row["account_id"],
        "author_id": row["author_id"],
        "author_name": row["author_name"],
        "body": row["body"],
        "created_at": row["created_at"],
    }


def task_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "subject": row["subject"],
        "task_type": row["task_type"],
        "priority": row["priority"],
        "status": row["status"],
        "due_date": row["due_date"],
        "entity_type": row["entity_type"],
        "entity_id": row["entity_id"],
        "account_id": row["account_id"],
        "assignee_id": row["assignee_id"],
        "assignee_name": row["assignee_name"],
        "created_by": row["created_by"],
        "outcome": row["outcome"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
    }


def activity_view(row: dict) -> dict:
    return {
        "id": row["id"],
        "activity_type": row["activity_type"],
        "entity_type": row["entity_type"],
        "entity_id": row["entity_id"],
        "account_id": row["account_id"],
        "actor_id": row["actor_id"],
        "actor_name": row["actor_name"],
        "summary": row["summary"],
        "field": row["field"],
        "old_value": row["old_value"],
        "new_value": row["new_value"],
        "occurred_at": row["occurred_at"],
    }


def recent_notes(ctx: ToolContext, entity_type: str, entity_id: str, limit: int = 5) -> tuple[list[dict], int]:
    """The newest notes on a record plus the total number of notes on it."""
    params = {"t": entity_type, "e": entity_id}
    where = " WHERE n.entity_type = :t AND n.entity_id = :e"
    total = int(ctx.db.scalar("SELECT COUNT(*) FROM notes n" + where, params) or 0)
    rows = ctx.db.query(NOTE_SELECT + where + " ORDER BY n.created_at DESC, n.id DESC LIMIT :lim", {**params, "lim": limit})
    return [note_view(row) for row in rows], total


# --------------------------------------------------------------------------- audit trail
def record_activity(
    ctx: ToolContext,
    activity_type: str,
    entity_type: str,
    entity_id: str,
    account_id: str | None,
    summary: str,
    *,
    field: str | None = None,
    old: Any = None,
    new: Any = None,
    occurred_at: str | None = None,
) -> dict:
    """Append the activity row every mutation (and every logged interaction) leaves in the account history."""
    now = ctx.now_iso()
    row = {
        "id": ctx.ids.next_int("activities"),
        "activity_type": activity_type,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "account_id": account_id,
        "actor_id": ctx.principal.user_id,
        "summary": summary,
        "field": field,
        "old_value": None if old is None else str(old),
        "new_value": None if new is None else str(new),
        "occurred_at": occurred_at or now,
        "created_at": now,
    }
    ctx.audit("activities", row)
    return row


def record_field_changes(
    ctx: ToolContext,
    activity_type: str,
    entity_type: str,
    entity_id: str,
    account_id: str | None,
    label: str,
    changes: dict[str, tuple[Any, Any]],
) -> None:
    """One activity row per changed field: ``changes`` maps field → (old, new)."""
    for field, (old, new) in changes.items():
        shown_old = "empty" if old is None else old
        shown_new = "empty" if new is None else new
        record_activity(
            ctx,
            activity_type,
            entity_type,
            entity_id,
            account_id,
            f"{label} {field} changed from {shown_old} to {shown_new}.",
            field=field,
            old=old,
            new=new,
        )


def collect_changes(current: dict, updates: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    """Fields in ``updates`` (already validated/normalised) whose value differs from ``current``."""
    return {field: (current[field], value) for field, value in updates.items() if current[field] != value}
