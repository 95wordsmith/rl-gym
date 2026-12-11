"""CRM gym tools. One function per tool in ``tools.json``; each receives ``ctx`` first."""

from .accounts import get_account, get_account_history, search_accounts, update_account
from .contacts import create_contact, get_contact, search_contacts, update_contact
from .directory import list_sales_reps
from .engagement import add_note, complete_task, list_tasks, log_activity, schedule_follow_up
from .leads import assign_lead, convert_lead, create_lead, get_lead, search_leads, update_lead_status
from .opportunities import (
    create_opportunity,
    get_opportunity,
    search_opportunities,
    update_opportunity,
    update_opportunity_stage,
)

__all__ = [
    "add_note",
    "assign_lead",
    "complete_task",
    "convert_lead",
    "create_contact",
    "create_lead",
    "create_opportunity",
    "get_account",
    "get_account_history",
    "get_contact",
    "get_lead",
    "get_opportunity",
    "list_sales_reps",
    "list_tasks",
    "log_activity",
    "schedule_follow_up",
    "search_accounts",
    "search_contacts",
    "search_leads",
    "search_opportunities",
    "update_account",
    "update_contact",
    "update_lead_status",
    "update_opportunity",
    "update_opportunity_stage",
]
