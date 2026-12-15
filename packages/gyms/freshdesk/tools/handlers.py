"""Hand-written tools of the Freshdesk gym (everything else is data-driven, see ``bindings.json``).

The original MCP server's code is not part of this package: the behaviour below is reconstructed
from the published tool descriptions and from the data. Three records describe a person —
``users`` (login + e-mail), ``contacts`` (profile, belongs to a user) and ``agents`` (staff, belongs
to a contact) — and most of the code here keeps those three in step.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from rlgym_sdk import conflict, invalid_transition, not_found, validation_error

AGENT_TYPES = {1: "support_agent", 2: "field_agent", 3: "collaborator"}
CONTACT_DEFAULTS = {"active": True, "deleted": False, "language": "en", "contact_type": "Contact", "view_all_tickets": False}
OTHER_COMPANIES = {"table": "contacts_other_companies", "fk": "contact_id", "value": "company_id"}


# --------------------------------------------------------------------------- people
def _user_by_email(tk, email: str) -> dict[str, Any] | None:
    rows = tk.db.query("SELECT * FROM users WHERE LOWER(email) = LOWER(:email) ORDER BY id LIMIT 1", {"email": str(email).strip()})
    return rows[0] if rows else None


def _ensure_user(tk, email: str) -> dict[str, Any]:
    return _user_by_email(tk, email) or tk.insert("users", {"email": str(email).strip(), "is_active": True, "is_admin": False})


def _name_from_email(email: str) -> str:
    local = str(email).split("@", 1)[0]
    return " ".join(part.capitalize() for part in re.split(r"[._\-+]+", local) if part) or local


def _acting_agent_id(tk) -> int | None:
    rows = tk.db.query("SELECT a.id FROM agents a JOIN contacts c ON c.id = a.contact_id WHERE c.user_id = :user ORDER BY a.id LIMIT 1", {"user": tk.principal_id()})
    return rows[0]["id"] if rows else None


def _contact_view(tk, contact_id: Any) -> dict[str, Any]:
    stored = tk.require("contacts", contact_id)
    shown = tk.out("contacts", stored) or {}
    shown["other_companies"] = [row["company_id"] for row in tk.find("contacts_other_companies", {"contact_id": stored["id"]}, order="company_id")]
    avatar = tk.first("contact_avatars", {"contact_id": stored["id"]})
    shown["avatar"] = tk.out("contact_avatars", avatar)
    return shown


def _set_email(tk, contact: dict[str, Any], email: str) -> None:
    """Give a contact this e-mail address (it lives on the user record and must be unique)."""
    owner = _user_by_email(tk, email)
    if owner is not None and owner["id"] != contact.get("user_id"):
        if tk.first("contacts", {"user_id": owner["id"]}) is not None:
            raise conflict("Another contact already uses this email address.", fields=["email"])
        tk.update("contacts", contact["id"], {"user_id": owner["id"]}, touch=False)
    elif contact.get("user_id") is not None:
        tk.update("users", contact["user_id"], {"email": str(email).strip()})
    else:
        user = tk.insert("users", {"email": str(email).strip(), "is_active": True, "is_admin": False})
        tk.update("contacts", contact["id"], {"user_id": user["id"]}, touch=False)


def _set_avatar(tk, contact_id: Any, avatar: dict[str, Any]) -> None:
    url = avatar.get("url") or avatar.get("avatar_url")
    name = avatar.get("name") or (str(url).rsplit("/", 1)[-1] if url else "avatar")
    values = {"avatar_url": url, "name": name, "content_type": avatar.get("content_type"), "size": avatar.get("size")}
    current = tk.first("contact_avatars", {"contact_id": contact_id})
    if current is None:
        tk.insert("contact_avatars", {"contact_id": contact_id, **values})
    else:
        tk.update("contact_avatars", current["id"], values)


def _social_handles(value: Any) -> Any:
    """``[{"type": "twitter", "value": "@x"}]`` is stored the way the data stores it: ``["twitter:@x"]``."""
    if not isinstance(value, list):
        return value
    return [f"{item['type']}:{item['value']}" if isinstance(item, dict) else item for item in value]


def create_contact(tk, **arguments: Any) -> dict[str, Any]:
    """Create a contact (and the user record that holds its e-mail address)."""
    email = arguments.get("email")
    if email and (owner := _user_by_email(tk, email)) is not None and tk.first("contacts", {"user_id": owner["id"]}) is not None:
        raise conflict("A contact with this email address already exists.", fields=["email"])
    if arguments.get("company_id") is not None and arguments["company_id"] in (arguments.get("other_companies") or []):
        raise validation_error("other_companies must not repeat the primary company.", field="other_companies")
    if "social_handler" in arguments:
        arguments["social_handler"] = _social_handles(arguments["social_handler"])
    contact = tk.default(arguments)["contact"]
    if email:
        tk.update("contacts", contact["id"], {"user_id": _ensure_user(tk, email)["id"]}, touch=False)
    if arguments.get("avatar"):
        _set_avatar(tk, contact["id"], arguments["avatar"])
    return {"contact": _contact_view(tk, contact["id"])}


def update_contact(tk, id: int, **changes: Any) -> dict[str, Any]:  # noqa: A002 - the tool's parameter name
    """Update a contact; the e-mail address is changed on its user record."""
    contact = tk.require("contacts", id)
    email = changes.pop("email", None)
    avatar = changes.pop("avatar", None)
    if not changes and email is None and not avatar:
        raise validation_error("Provide at least one field to change on the contact.")
    if "social_handler" in changes:
        changes["social_handler"] = _social_handles(changes["social_handler"])
    if "other_emails" in changes and isinstance(changes["other_emails"], list):
        changes["other_emails"] = [item for item in changes["other_emails"] if item]
    primary = changes.get("company_id", contact.get("company_id"))
    if primary is not None and primary in (changes.get("other_companies") or []):
        raise validation_error("other_companies must not repeat the primary company.", field="other_companies")
    if changes:
        tk.default({"id": id, **changes})
    if email is not None:
        _set_email(tk, contact, email)
    if avatar:
        _set_avatar(tk, contact["id"], avatar)
    return {"contact": _contact_view(tk, contact["id"])}


def add_contact_to_company(tk, contact_id: int, company_id: int, is_primary: bool = False) -> dict[str, Any]:
    """Associate a contact with a company, as its primary company or as an additional one."""
    contact = tk.require("contacts", contact_id)
    tk.require("companies", company_id)
    link = {"contact_id": contact["id"], "company_id": company_id}
    linked = tk.first("contacts_other_companies", link) is not None
    if is_primary:
        if contact.get("company_id") == company_id:
            raise conflict("This company is already the contact's primary company.", fields=["company_id"])
        previous = contact.get("company_id")
        if linked:
            tk.delete("contacts_other_companies", link)
        tk.update("contacts", contact["id"], {"company_id": company_id})
        if previous is not None and tk.first("contacts_other_companies", {"contact_id": contact["id"], "company_id": previous}) is None:
            tk.insert("contacts_other_companies", {"contact_id": contact["id"], "company_id": previous})  # stays associated
    else:
        if linked or contact.get("company_id") == company_id:
            raise conflict("The contact is already associated with this company.", fields=["company_id"])
        tk.insert("contacts_other_companies", link)
    return {"contact": _contact_view(tk, contact["id"])}


# --------------------------------------------------------------------------- agents
def _agent_view(tk, agent_id: Any) -> dict[str, Any]:
    return tk.call("get_agent", agent_id=agent_id)["agent"]


def _new_agent(tk, contact: dict[str, Any], *, occasional: bool, signature: str | None, ticket_scope: int, kind: str, focus_mode: bool, role_ids: Any, group_ids: Any, skill_ids: Any) -> dict[str, Any]:
    if role_ids is not None and not role_ids:
        raise validation_error("At least one role must be associated with the agent.", field="role_ids")
    if role_ids is None:
        default_role = tk.first("roles", {"default": True}) or tk.first("roles", {"name": "Agent"})
        role_ids = [default_role["id"]] if default_role else []
    agent = tk.insert(
        "agents",
        {"contact_id": contact["id"], "available": True, "available_since": tk.now("agents", "available_since"), "occasional": bool(occasional), "type": kind, "ticket_scope": ticket_scope, "signature": signature, "focus_mode": bool(focus_mode)},
    )
    for role_id in dict.fromkeys(role_ids):
        tk.insert("agent_roles", {"agent_id": agent["id"], "role_id": role_id})
    for group_id in dict.fromkeys(group_ids or []):
        tk.insert("agent_groups", {"agent_id": agent["id"], "group_id": group_id})
    for skill_id in dict.fromkeys(skill_ids or []):
        tk.insert("skill_agents", {"skill_id": skill_id, "agent_id": agent["id"]})
    return agent


def make_agent(tk, id: int, occasional: bool = False, signature: str | None = None, ticket_scope: int = 1, skill_ids: list[int] | None = None, group_ids: list[int] | None = None, role_ids: list[int] | None = None, type: str = "support_agent", focus_mode: bool = True) -> dict[str, Any]:  # noqa: A002
    """Turn a contact into an agent (the contact needs an e-mail address; its other e-mails are dropped)."""
    contact = tk.require("contacts", id)
    if tk.from_db("contacts", "deleted", contact.get("deleted")):
        raise invalid_transition("This contact is deleted; restore it before making it an agent.", field="deleted")
    user = tk.get("users", contact["user_id"]) if contact.get("user_id") is not None else None
    if user is None or not user.get("email"):
        raise validation_error("The contact must have an email address before it can become an agent.", field="id")
    if tk.first("agents", {"contact_id": contact["id"]}) is not None:
        raise conflict("This contact is already an agent.", fields=["id"])
    agent = _new_agent(tk, contact, occasional=occasional, signature=signature, ticket_scope=ticket_scope, kind=type, focus_mode=focus_mode, role_ids=role_ids, group_ids=group_ids, skill_ids=skill_ids)
    if tk.from_db("contacts", "other_emails", contact.get("other_emails")):
        tk.update("contacts", contact["id"], {"other_emails": []})
    return {"agent": _agent_view(tk, agent["id"])}


def create_agent(tk, email: str, ticket_scope: int, occasional: bool = False, signature: str | None = None, agent_type: int = 1, focus_mode: bool = True, skill_ids: list[int] | None = None, group_ids: list[int] | None = None, role_ids: list[int] | None = None, language: str | None = None, time_zone: str | None = None) -> dict[str, Any]:
    """Create an agent for this e-mail address; the user and contact are created when they do not exist yet."""
    user = _ensure_user(tk, email)
    contact = tk.first("contacts", {"user_id": user["id"]})
    profile = {key: value for key, value in {"language": language, "time_zone": time_zone}.items() if value is not None}
    if contact is None:
        contact = tk.insert("contacts", {**CONTACT_DEFAULTS, "user_id": user["id"], "name": _name_from_email(email), **profile})
    else:
        if tk.first("agents", {"contact_id": contact["id"]}) is not None:
            raise conflict("An agent with this email address already exists.", fields=["email"])
        if profile:
            tk.update("contacts", contact["id"], profile)
    agent = _new_agent(tk, contact, occasional=occasional, signature=signature, ticket_scope=ticket_scope, kind=AGENT_TYPES.get(agent_type, "support_agent"), focus_mode=focus_mode, role_ids=role_ids, group_ids=group_ids, skill_ids=skill_ids)
    return {"agent": _agent_view(tk, agent["id"])}


def update_agent(tk, agent_id: int, **changes: Any) -> dict[str, Any]:
    """Update an agent; e-mail, language and time zone are changed on the agent's user / contact record."""
    agent = tk.require("agents", agent_id)
    email = changes.pop("email", None)
    profile = {key: changes.pop(key) for key in ("language", "time_zone") if changes.get(key) is not None}
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes and email is None and not profile:
        raise validation_error("Provide at least one field to change on the agent.")
    if "role_ids" in changes and not changes["role_ids"]:
        raise validation_error("At least one role must be associated with the agent.", field="role_ids")
    if changes:
        tk.default({"agent_id": agent_id, **changes})
    contact = tk.require("contacts", agent["contact_id"])
    if email is not None:
        _set_email(tk, contact, email)
    if profile:
        tk.update("contacts", contact["id"], profile)
    return {"agent": _agent_view(tk, agent["id"])}


def modify_agents_in_group(tk, id: int, agents: list[dict[str, Any]]) -> dict[str, Any]:  # noqa: A002
    """Add agents to an admin group, or remove the ones marked ``deleted``."""
    group = tk.require("admin_groups", id)
    if not agents:
        raise validation_error("agents must list at least one agent to add or remove.", field="agents")
    members = list(tk.from_db("admin_groups", "agent_ids", group.get("agent_ids")) or [])
    for entry in agents:
        agent_id = entry.get("id")
        if entry.get("deleted"):
            if agent_id not in members:
                raise validation_error(f"Agent {agent_id} is not in this group, so it cannot be removed.", field="agents", agent_id=agent_id)
            members.remove(agent_id)
        else:
            tk.require("agents", agent_id)
            if agent_id not in members:
                members.append(agent_id)
    return {"admin_group": tk.out("admin_groups", tk.update("admin_groups", group["id"], {"agent_ids": members}))}


# --------------------------------------------------------------------------- SLA policies
def create_sla_policy(tk, name: str, sla_target: dict[str, Any], applicable_to: dict[str, Any], description: str | None = None, position: int | None = None, active: bool = True, is_default: bool = False, escalation: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create an SLA policy with its per-priority targets, applicability conditions and escalations."""
    if tk.first("sla_policies", {"name": name}) is not None:
        raise conflict("An SLA policy with this name already exists.", fields=["name"])
    targets = {key: value for key, value in (sla_target or {}).items() if value}
    if not targets:
        raise validation_error("sla_target needs at least one of priority_1 … priority_4.", field="sla_target")
    conditions = {key: value for key, value in (applicable_to or {}).items() if value}
    if not conditions:
        raise validation_error("applicable_to needs at least one of company_ids, group_ids, sources, ticket_types or product_ids.", field="applicable_to")
    for key, table in (("company_ids", "companies"), ("group_ids", "groups"), ("product_ids", "products")):
        for item in conditions.get(key) or []:
            tk.require(table, item)
    response = (escalation or {}).get("response")
    levels = {key: value for key, value in ((escalation or {}).get("resolution") or {}).items() if value}
    if escalation is not None and not response and not levels:
        raise validation_error("escalation needs 'response' or 'resolution'.", field="escalation")
    for rule in [response, *levels.values()]:
        for agent_id in (rule or {}).get("agent_ids") or []:
            tk.require("agents", agent_id)
    if is_default:
        for other in tk.find("sla_policies", {"is_default": True}):
            tk.update("sla_policies", other["id"], {"is_default": False})
    policy = tk.insert("sla_policies", {"name": name, "description": description, "active": active, "is_default": bool(is_default), "position": position})
    for key in sorted(targets):
        tk.insert("sla_policy_targets", {"policy_id": policy["id"], "priority": int(key.rsplit("_", 1)[1]), **targets[key]})
    tk.insert("sla_policy_applicable_to", {"policy_id": policy["id"], **{key: conditions.get(key) for key in ("company_ids", "group_ids", "sources", "ticket_types", "product_ids") if conditions.get(key)}})
    if response:
        tk.insert("sla_policy_escalation_response", {"policy_id": policy["id"], "escalation_time": response["escalation_time"], "agent_ids": response["agent_ids"]})
    for key in sorted(levels):
        tk.insert("sla_policy_escalation_levels", {"policy_id": policy["id"], "level": int(key.rsplit("_", 1)[1]), "escalation_time": levels[key]["escalation_time"], "agent_ids": levels[key]["agent_ids"]})
    shown = tk.out("sla_policies", tk.require("sla_policies", policy["id"])) or {}
    shown["sla_target"] = tk.out_many("sla_policy_targets", tk.find("sla_policy_targets", {"policy_id": policy["id"]}, order="priority"))
    shown["applicable_to"] = tk.out("sla_policy_applicable_to", tk.first("sla_policy_applicable_to", {"policy_id": policy["id"]}))
    shown["escalation_response"] = tk.out("sla_policy_escalation_response", tk.first("sla_policy_escalation_response", {"policy_id": policy["id"]}))
    shown["escalation_levels"] = tk.out_many("sla_policy_escalation_levels", tk.find("sla_policy_escalation_levels", {"policy_id": policy["id"]}, order="level"))
    return {"sla_policy": shown}


# --------------------------------------------------------------------------- forums, solutions, canned responses
def create_forum(tk, **arguments: Any) -> dict[str, Any]:
    """Create a forum in a category; a forum for specific companies must say which companies."""
    companies = arguments.get("company_ids") or []
    if arguments.get("forum_visibility") == 4 and not companies:
        raise validation_error("company_ids is required when forum_visibility is 4 (users in specific companies only).", field="company_ids")
    for company_id in companies:
        tk.require("companies", company_id)
    return tk.default(arguments)


def list_forums_in_category(tk, id: int) -> dict[str, Any]:  # noqa: A002
    tk.require("forum_categories", id)
    return tk.default({"id": id})


def list_responses_in_canned_response_folder(tk, id: int) -> dict[str, Any]:  # noqa: A002
    tk.require("canned_response_folders", id)
    return tk.default({"id": id})


def create_solution_folder(tk, **arguments: Any) -> dict[str, Any]:
    """Create a folder in a solution category (``id``); a parent folder must be in the same category."""
    category = tk.require("solution_categories", arguments.get("id"))
    if not arguments.get("parent_folder_id"):
        arguments.pop("parent_folder_id", None)  # 0 means "no parent"
    parent = tk.require("solution_folders", arguments["parent_folder_id"], label="parent folder") if arguments.get("parent_folder_id") else None
    if parent is not None and parent.get("category_id") != category["id"]:
        raise validation_error("The parent folder belongs to a different solution category.", field="parent_folder_id")
    result = tk.default(arguments)
    if parent is not None:
        tk.update("solution_folders", parent["id"], {"sub_folders_count": int(parent.get("sub_folders_count") or 0) + 1}, touch=False)
    return result


def create_solution_article(tk, **arguments: Any) -> dict[str, Any]:
    """Create an article in a folder; category, author and path are filled in."""
    folder = tk.require("solution_folders", arguments.get("folder_id"), label="solution folder")
    article = tk.default(arguments)["solution_article"]
    author = _acting_agent_id(tk)
    stored = tk.update(
        "solution_articles",
        article["id"],
        {"category_id": folder.get("category_id"), "agent_id": author, "modified_by": author, "path": f"/support/solutions/articles/{article['id']}"},
        touch=False,
    )
    tk.update("solution_folders", folder["id"], {"articles_count": int(folder.get("articles_count") or 0) + 1}, touch=False)
    return {"solution_article": tk.out("solution_articles", stored)}


def update_solution_article(tk, **arguments: Any) -> dict[str, Any]:
    """Update an article and record who changed it."""
    article = tk.default(arguments)["solution_article"]
    editor = _acting_agent_id(tk)
    if editor is not None:
        article = tk.out("solution_articles", tk.update("solution_articles", article["id"], {"modified_by": editor}, touch=False))
    return {"solution_article": article}


# --------------------------------------------------------------------------- tickets
def _is(tk, ticket: dict[str, Any], flag: str) -> bool:
    return bool(tk.from_db("tickets", flag, ticket.get(flag)))


def _must_be_live(tk, ticket: dict[str, Any]) -> None:
    if _is(tk, ticket, "deleted") or _is(tk, ticket, "spam"):
        raise invalid_transition(f"Ticket {ticket['id']} is deleted or marked as spam; restore it first.", field="deleted", ticket_id=ticket["id"])


def _ticket_view(tk, ticket_id: Any) -> dict[str, Any]:
    return tk.out("tickets", tk.require("tickets", ticket_id)) or {}


def _stats(tk, ticket: dict[str, Any]) -> dict[str, Any]:
    """Timestamps the data does not store: derived from the conversations and the ticket's status."""
    first = tk.db.scalar("SELECT MIN(created_at) FROM conversations WHERE ticket_id = :ticket AND incoming = 0 AND private = 0", {"ticket": ticket["id"]})
    status = ticket.get("status")
    return {
        "first_responded_at": first,
        "resolved_at": ticket.get("updated_at") if status in (4, 5) else None,
        "closed_at": ticket.get("updated_at") if status == 5 else None,
    }


def _requester(tk, arguments: dict[str, Any]) -> dict[str, Any] | None:
    """The contact a ticket is raised for, found by id / e-mail / phone / … and created when it is new."""
    if arguments.get("requester_id") is not None:
        return tk.require("contacts", arguments["requester_id"], label="requester (contact)")
    email = arguments.get("email")
    if email:
        user = _user_by_email(tk, email)
        contact = tk.first("contacts", {"user_id": user["id"]}) if user else None
        if contact is None:
            user = user or _ensure_user(tk, email)
            contact = tk.insert("contacts", {**CONTACT_DEFAULTS, "user_id": user["id"], "name": arguments.get("name") or _name_from_email(email), "phone": arguments.get("phone")})
        return contact
    for field in ("phone", "twitter_id", "unique_external_id"):
        if arguments.get(field):
            contact = tk.first("contacts", {field: arguments[field]})
            if contact is None:
                if not arguments.get("name"):
                    raise validation_error(f"name is required when a new requester is identified by {field} without an email address.", field="name")
                contact = tk.insert("contacts", {**CONTACT_DEFAULTS, "name": arguments["name"], field: arguments[field]})
            return contact
    if arguments.get("facebook_id"):
        rows = tk.db.query(
            "SELECT c.* FROM contacts c WHERE EXISTS (SELECT 1 FROM json_each(CASE WHEN json_valid(c.social_handler) THEN c.social_handler ELSE '[]' END) WHERE LOWER(value) = LOWER(:handle)) ORDER BY c.id LIMIT 1",
            {"handle": f"facebook:{arguments['facebook_id']}"},
        )
        if not rows:
            raise not_found("contact with this facebook_id", arguments["facebook_id"])
        return rows[0]
    return None


def _attachments(tk, table: str, parent: dict[str, Any], attachments: list[Any] | None) -> None:
    for item in attachments or []:
        if not isinstance(item, dict):
            raise validation_error("Each attachment must be an object with a name and/or a URL.", field="attachments")
        url = item.get("resource") or item.get("url") or item.get("file_url") or item.get("attachment_url")
        name = item.get("name") or item.get("file_name") or (str(url).rsplit("/", 1)[-1] if url else None)
        if not name:
            raise validation_error("Each attachment needs a name or a URL ('resource').", field="attachments")
        tk.insert(table, {**parent, "file_name": name, "file_type": item.get("content_type") or item.get("file_type"), "file_url": url, "file_size": item.get("size") or item.get("file_size")})


def create_ticket(tk, **arguments: Any) -> dict[str, Any]:
    """Create a ticket; the requester is looked up (or created) from the id, e-mail, phone or handle given."""
    for field in ("subject", "description"):
        if not arguments.get(field):
            raise validation_error(f"{field} is required.", field=field)
    contact = _requester(tk, arguments)
    if contact is None:
        raise validation_error("Identify the requester with requester_id, email, phone, twitter_id, unique_external_id or facebook_id.", fields=["requester_id", "email", "phone", "twitter_id", "unique_external_id", "facebook_id"])
    user = tk.get("users", contact["user_id"]) if contact.get("user_id") is not None else None
    arguments["requester_id"] = contact["id"]
    arguments.setdefault("name", contact.get("name"))
    if user is not None:
        arguments.setdefault("email", user.get("email"))
    if contact.get("phone"):
        arguments.setdefault("phone", contact["phone"])
    if arguments.get("email_config_id") is not None:
        config = tk.require("email_configs", arguments["email_config_id"], label="email config")
        if config.get("product_id") is not None:
            arguments["product_id"] = config["product_id"]  # the product follows the email config
    elif arguments.get("product_id") is not None:
        primary = tk.first("email_configs", {"product_id": arguments["product_id"], "primary_role": 1}, order="id")
        if primary is not None:
            arguments["email_config_id"] = primary["id"]
    if arguments.get("company_id") is None and contact.get("company_id") is not None:
        arguments["company_id"] = contact["company_id"]
    if arguments.get("parent_id") is not None:
        parent = tk.require("tickets", arguments["parent_id"], label="parent ticket")
        _must_be_live(tk, parent)
        if parent.get("parent_id") is not None:
            raise validation_error("A child ticket cannot be the parent of another ticket.", field="parent_id")
    related = [tk.require("tickets", ticket_id, label="related ticket")["id"] for ticket_id in arguments.get("related_ticket_ids") or []]
    ticket = tk.default(arguments)["ticket"]
    if arguments.get("cc_emails"):
        tk.update("tickets", ticket["id"], {"reply_cc_emails": arguments["cc_emails"]}, touch=False)
    _attachments(tk, "ticket_attachments", {"ticket_id": ticket["id"], "inline": 0}, arguments.get("attachments"))
    result: dict[str, Any] = {"ticket": _ticket_view(tk, ticket["id"])}
    if related:
        result["related_ticket_ids"] = related
        result["note"] = "This helpdesk stores no tracker links: the related tickets were checked but not linked."
    return result


def update_ticket(tk, id: int, **changes: Any) -> dict[str, Any]:  # noqa: A002
    """Update a ticket that is neither deleted nor spam."""
    ticket = tk.require("tickets", id)
    _must_be_live(tk, ticket)
    attachments = changes.pop("attachments", None)
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes and not attachments:
        raise validation_error("Provide at least one field to change on the ticket.")
    if ticket.get("source") == 10 and ("subject" in changes or "description" in changes):
        raise validation_error("The subject and description of an outbound ticket cannot be updated.", fields=["subject", "description"])
    if changes.get("parent_id") == ticket["id"]:
        raise validation_error("A ticket cannot be its own parent.", field="parent_id")
    if "requester_id" not in changes and any(changes.get(field) for field in ("email", "phone", "twitter_id", "unique_external_id", "facebook_id")):
        contact = _requester(tk, changes)
        if contact is not None:
            changes["requester_id"] = contact["id"]
    if changes:
        tk.default({"id": id, **changes})
    _attachments(tk, "ticket_attachments", {"ticket_id": ticket["id"], "inline": 0}, attachments)
    return {"ticket": _ticket_view(tk, ticket["id"])}


def get_ticket_by_id(tk, id: int, include: list[str] | None = None) -> dict[str, Any]:  # noqa: A002
    """A ticket, optionally with its conversations, requester, company and statistics."""
    wanted = list(include or [])
    result = tk.default({"id": id, "include": [name for name in wanted if name != "stats"]})
    if "stats" in wanted:
        result["ticket"]["stats"] = _stats(tk, tk.require("tickets", id))
    return result


def list_all_tickets(tk, **arguments: Any) -> dict[str, Any]:
    """List tickets. Without ``updated_since`` only tickets created in the last 30 days are listed."""
    include = arguments.pop("include", None) or []
    arguments.setdefault("order_by", "created_at")
    arguments.setdefault("order_type", "desc")
    overrides: dict[str, Any] = {}
    recent_only = not arguments.get("updated_since")
    if recent_only:
        overrides["where"] = {"created_at": {"gte": tk.now("tickets", "created_at", shift=timedelta(days=-30))}}
    result = tk.default(arguments, **overrides)
    stored = {row["id"]: row for row in tk.find("tickets", {"id": [row["id"] for row in result["tickets"]]})} if result["tickets"] and ("stats" in include or "requester" in include) else {}
    for row in result["tickets"]:
        if "description" not in include:
            row.pop("description", None)
            row.pop("description_text", None)
        if "requester" in include:
            contact = tk.out("contacts", tk.get("contacts", row.get("requester_id"))) if row.get("requester_id") is not None else None
            row["requester"] = {key: contact.get(key) for key in ("id", "name", "email", "phone", "mobile")} if contact else None
        if "stats" in include:
            row["stats"] = _stats(tk, stored[row["id"]])
    if recent_only:
        result["note"] = "Only tickets created in the last 30 days are listed. Pass updated_since to include older tickets."
    return result


def bulk_update_tickets(tk, bulk_action: dict[str, Any]) -> dict[str, Any]:
    """Apply the same property changes and/or reply to several tickets (done immediately, not as a background job)."""
    ids = list(dict.fromkeys(bulk_action.get("ids") or []))
    properties = {key: value for key, value in (bulk_action.get("properties") or {}).items() if value is not None}
    reply = bulk_action.get("reply") or {}
    if not ids:
        raise validation_error("bulk_action.ids must list at least one ticket.", field="bulk_action.ids")
    if not properties and not reply.get("body"):
        raise validation_error("bulk_action needs 'properties' to change and/or a 'reply' with a body.", field="bulk_action")
    if ("internal_agent_id" in properties or "internal_group_id" in properties) and "status" not in properties:
        raise validation_error("To update internal_agent_id or internal_group_id the request must also include a status.", field="bulk_action.properties.status")
    missing = [ticket_id for ticket_id in ids if tk.get("tickets", ticket_id) is None]
    if missing:
        raise not_found("ticket", missing[0] if len(missing) == 1 else missing)
    from_email = properties.pop("from_email", None)
    properties.pop("skip_close_notification", None)
    for ticket_id in ids:
        if properties:
            tk.call("update_ticket", id=ticket_id, **properties)
        if reply.get("body"):
            tk.call("create_reply_to_ticket", id=ticket_id, body=reply["body"], **({"from_email": from_email} if from_email else {}))
    return {"updated": len(ids), "ticket_ids": ids, "replied": bool(reply.get("body")), "status": "completed"}


def merge_tickets(tk, primary_id: int, ticket_ids: list[int], convert_recepients_to_cc: bool = False, note_in_primary: dict[str, Any] | None = None) -> dict[str, Any]:
    """Merge tickets into a primary ticket: the merged tickets are closed and both sides get a note."""
    primary = tk.require("tickets", primary_id, label="primary ticket")
    _must_be_live(tk, primary)
    others = list(dict.fromkeys(ticket_ids or []))
    if not others:
        raise validation_error("ticket_ids must list at least one ticket to merge.", field="ticket_ids")
    if primary["id"] in others:
        raise validation_error("The primary ticket cannot be merged into itself.", field="ticket_ids")
    merged = [tk.require("tickets", ticket_id) for ticket_id in others]
    for ticket in merged:
        _must_be_live(tk, ticket)
    recipients = list(tk.from_db("tickets", "cc_emails", primary.get("cc_emails")) or [])
    for ticket in merged:
        tk.update("tickets", ticket["id"], {"status": 5})
        _add_conversation(tk, ticket, body=f"This ticket is closed and merged into ticket {primary['id']}.", private=True, incoming=False, source=2)
        if convert_recepients_to_cc:
            for address in [ticket.get("email"), *(tk.from_db("tickets", "cc_emails", ticket.get("cc_emails")) or [])]:
                if address and address != primary.get("email") and address not in recipients:
                    recipients.append(address)
    note = note_in_primary or {}
    body = note.get("body") or f"Merged into this ticket: {', '.join(f'#{ticket_id}' for ticket_id in others)}."
    _add_conversation(tk, primary, body=body, private=bool(note.get("private", True)), incoming=False, source=2)
    if convert_recepients_to_cc and recipients != (tk.from_db("tickets", "cc_emails", primary.get("cc_emails")) or []):
        tk.update("tickets", primary["id"], {"cc_emails": recipients})
    return {"merged": True, "primary_id": primary["id"], "merged_ticket_ids": others, "ticket": _ticket_view(tk, primary["id"])}


def watch_ticket(tk, ticket_id: int, user_id: int) -> dict[str, Any]:
    """Add a user as a watcher of a ticket (once)."""
    tk.require("tickets", ticket_id)
    tk.require("users", user_id)
    return tk.default({"ticket_id": ticket_id, "user_id": user_id})


def _access(tk, ticket_id: Any) -> tuple[dict[str, Any] | None, list[Any]]:
    row = tk.first("ticket_accesses", {"ticket_id": ticket_id})
    return row, list(tk.from_db("ticket_accesses", "user_ids", row.get("user_ids")) or []) if row else []


def add_ticket_access(tk, id: int, user_ids: list[int]) -> dict[str, Any]:  # noqa: A002
    """Give more users access to a ticket (users who already have access keep it)."""
    ticket = tk.require("tickets", id)
    if not user_ids:
        raise validation_error("user_ids must list at least one user.", field="user_ids")
    for user_id in user_ids:
        tk.require("users", user_id)
    row, current = _access(tk, ticket["id"])
    combined = list(dict.fromkeys([*current, *user_ids]))
    if row is None:
        tk.insert("ticket_accesses", {"ticket_id": ticket["id"], "user_ids": combined})
    else:
        tk.update("ticket_accesses", row["id"], {"user_ids": combined})
    return {"ticket_id": ticket["id"], "user_ids": combined}


def get_ticket_access(tk, id: int) -> dict[str, Any]:  # noqa: A002
    ticket = tk.require("tickets", id)
    return {"ticket_id": ticket["id"], "user_ids": _access(tk, ticket["id"])[1]}


# --------------------------------------------------------------------------- conversations
def _support_email(tk, ticket: dict[str, Any]) -> str | None:
    config = tk.get("email_configs", ticket["email_config_id"]) if ticket.get("email_config_id") is not None else None
    config = config or tk.first("email_configs", {"primary_role": 1, "active": True}, order="id") or tk.first("email_configs", order="id")
    return (config or {}).get("reply_email")


def _body_of(body: str | None, structured_body: dict[str, Any] | None) -> str:
    if body:
        return body
    parts = [str((item.get("data") or {}).get("content") or "") for item in (structured_body or {}).get("body_contents") or [] if isinstance(item, dict)]
    text = " ".join(part for part in parts if part)
    if not text:
        raise validation_error("Provide body, or a structured_body with text content.", fields=["body", "structured_body"])
    return text


def _add_conversation(tk, ticket: dict[str, Any], *, body: str, private: bool, incoming: bool, source: int, user_id: int | None = None, structured_body: dict[str, Any] | None = None, from_email: str | None = None, to_emails: list[str] | None = None, cc_emails: list[str] | None = None, bcc_emails: list[str] | None = None, attachments: list[Any] | None = None) -> dict[str, Any]:
    author = tk.require("users", user_id) if user_id is not None else tk.require("users", tk.principal_id())
    support = _support_email(tk, ticket)
    conversation = tk.insert(
        "conversations",
        {
            "ticket_id": ticket["id"],
            "body": body,
            "structured_body": structured_body,
            "user_id": author["id"],
            "incoming": bool(incoming),
            "private": bool(private),
            "source": source,
            "from_email": from_email or support or author.get("email"),
            "support_email": support,
            "to_emails": to_emails,
            "cc_emails": cc_emails,
            "bcc_emails": json.dumps(bcc_emails) if bcc_emails else None,
        },
    )
    _attachments(tk, "conversation_attachments", {"conversation_id": conversation["id"]}, attachments)
    tk.update("tickets", ticket["id"], {"updated_at": tk.now("tickets", "updated_at")}, touch=False)
    return conversation


def create_reply_to_ticket(tk, id: int, body: str | None = None, structured_body: dict[str, Any] | None = None, attachments: list[Any] | None = None, from_email: str | None = None, user_id: int | None = None, cc_emails: list[str] | None = None, bcc_emails: list[str] | None = None) -> dict[str, Any]:  # noqa: A002
    """Add a public reply to a ticket (sent to the requester)."""
    ticket = tk.require("tickets", id)
    _must_be_live(tk, ticket)
    conversation = _add_conversation(
        tk, ticket, body=_body_of(body, structured_body), structured_body=structured_body, private=False, incoming=False, source=0, user_id=user_id,
        from_email=from_email, to_emails=[ticket["email"]] if ticket.get("email") else None, cc_emails=cc_emails, bcc_emails=bcc_emails, attachments=attachments,
    )  # fmt: skip
    return {"conversation": tk.out("conversations", conversation)}


def create_note_to_ticket(tk, ticket_id: int, body: str | None = None, structured_body: dict[str, Any] | None = None, private: bool = True, incoming: bool = False, notify_emails: list[str] | None = None, attachments: list[Any] | None = None, user_id: int | None = None) -> dict[str, Any]:
    """Add a note to a ticket — private unless ``private`` is false."""
    ticket = tk.require("tickets", ticket_id)
    _must_be_live(tk, ticket)
    conversation = _add_conversation(
        tk, ticket, body=_body_of(body, structured_body), structured_body=structured_body, private=private, incoming=incoming, source=2, user_id=user_id,
        to_emails=notify_emails, attachments=attachments,
    )  # fmt: skip
    return {"conversation": tk.out("conversations", conversation)}


def update_conversation(tk, id: int, body: str | None = None, attachments: list[Any] | None = None) -> dict[str, Any]:  # noqa: A002
    """Edit a note (replies cannot be edited)."""
    conversation = tk.require("conversations", id)
    if conversation.get("source") != 2:
        raise invalid_transition("Only notes can be edited; this conversation is a reply.", field="source", current=conversation.get("source"))
    if body is None and not attachments:
        raise validation_error("Provide body and/or attachments to change.")
    if body is not None:
        tk.default({"id": id, "body": body})
    _attachments(tk, "conversation_attachments", {"conversation_id": conversation["id"]}, attachments)
    return {"conversation": tk.out("conversations", tk.require("conversations", id))}


def get_conversations_of_a_ticket(tk, id: int, page: int | None = None) -> dict[str, Any]:  # noqa: A002
    tk.require("tickets", id)
    return tk.default({"id": id, **({"page": page} if page is not None else {})})


def get_archived_ticket_conversations(tk, id: int) -> dict[str, Any]:  # noqa: A002
    ticket = tk.get("tickets", id)
    if ticket is None or not _is(tk, ticket, "archived"):
        raise not_found("archived ticket", id)
    return tk.default({"id": id})


def update_ticket_summary(tk, id: int, body: str, user_id: int | None = None, attachments: list[Any] | None = None) -> dict[str, Any]:  # noqa: A002
    """Write the summary of a ticket (created the first time, edited afterwards)."""
    ticket = tk.require("tickets", id)
    editor = tk.require("users", user_id)["id"] if user_id is not None else tk.principal_id()
    summary = tk.first("ticket_summaries", {"ticket_id": ticket["id"]})
    if summary is None:
        stored = tk.insert("ticket_summaries", {"ticket_id": ticket["id"], "body": body, "user_id": editor, "attachments": attachments or []})
    else:
        changes: dict[str, Any] = {"body": body, "last_edited_user_id": editor, "last_edited_at": tk.now("ticket_summaries", "last_edited_at")}
        if attachments is not None:
            changes["attachments"] = attachments
        stored = tk.update("ticket_summaries", summary["id"], changes)
    return {"ticket_summary": tk.out("ticket_summaries", stored)}


# --------------------------------------------------------------------------- time entries
def _moment(text: str, field: str) -> datetime:
    try:
        moment = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        raise validation_error(f"{field} must be an ISO 8601 date-time such as 2026-03-01T09:30:00Z.", field=field) from None
    return moment.astimezone(UTC).replace(tzinfo=None) if moment.tzinfo is not None else moment


def create_time_entry_for_ticket(tk, ticket_id: int, agent_id: int | None = None, note: str | None = None, time_spent: str | None = None, billable: bool = True, timer_running: bool | None = None, start_time: str | None = None, executed_at: str | None = None) -> dict[str, Any]:
    """Log time on a ticket; without a duration the timer starts running."""
    ticket = tk.require("tickets", ticket_id)
    if agent_id is None:
        agent_id = _acting_agent_id(tk)
        if agent_id is None:
            raise validation_error("agent_id is required: the acting user is not an agent.", field="agent_id")
    else:
        tk.require("agents", agent_id)
    if time_spent is not None and not re.fullmatch(r"\d{1,3}:[0-5]\d", time_spent):
        raise validation_error("time_spent must be hours and minutes as hh:mm, for example 01:30.", field="time_spent")
    if timer_running is None:
        timer_running = time_spent is None or start_time is not None
    if start_time is not None:
        if not timer_running:
            raise validation_error("start_time cannot be given when timer_running is false.", field="start_time")
        if _moment(start_time, "start_time") > tk.ctx.now().astimezone(UTC).replace(tzinfo=None):
            raise validation_error("start_time cannot be later than the current time.", field="start_time")
    if executed_at is not None:
        _moment(executed_at, "executed_at")
    if timer_running and tk.first("time_entries", {"agent_id": agent_id, "timer_running": True}) is not None:
        raise conflict("This agent already has a timer running; one agent can have only one running timer.", fields=["agent_id"])
    now = tk.now("time_entries", "executed_at")
    entry = tk.default(
        {
            "ticket_id": ticket["id"],
            "agent_id": agent_id,
            "note": note,
            "time_spent": time_spent or "00:00",
            "billable": billable,
            "timer_running": bool(timer_running),
            "start_time": start_time or now,
            "executed_at": executed_at or now,
        }
    )["time_entry"]
    if ticket.get("company_id") is not None:
        entry = tk.out("time_entries", tk.update("time_entries", entry["id"], {"company_id": ticket["company_id"]}, touch=False))
    return {"time_entry": entry}


# --------------------------------------------------------------------------- automation rules
def _rule_view(tk, rule: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("automation_rules", rule) or {}
    shown["events"] = tk.out_many("automation_rule_events", tk.find("automation_rule_events", {"rule_id": rule["id"]}, order="position, id"))
    shown["conditions"] = []
    for group in tk.find("automation_condition_sets", {"rule_id": rule["id"]}, order="position, id"):
        entry = tk.out("automation_condition_sets", group) or {}
        entry["properties"] = tk.out_many("automation_condition_properties", tk.find("automation_condition_properties", {"condition_set_id": group["id"]}, order="position, id"))
        shown["conditions"].append(entry)
    shown["actions"] = tk.out_many("automation_rule_actions", tk.find("automation_rule_actions", {"rule_id": rule["id"]}, order="position, id"))
    return shown


def list_automation_rules(tk, automation_type_id: int) -> dict[str, Any]:
    """The rules of one automation type, each with its events, conditions and actions."""
    result = tk.default({"automation_type_id": automation_type_id})
    stored = {row["id"]: row for row in tk.find("automation_rules", {"automation_type_id": automation_type_id})}
    result["automation_rules"] = [_rule_view(tk, stored[row["id"]]) for row in result["automation_rules"]]
    return result


def _known(tk, table: str, item: dict[str, Any], rename: dict[str, str] | None = None) -> dict[str, Any]:
    """The parts of a free-form object this table has columns for."""
    info = tk.table(table)
    values = {}
    for key, value in item.items():
        column = (rename or {}).get(key, key)
        if info.has(column) and column not in ("id", "rule_id", "condition_set_id", "position"):
            values[column] = value if info.columns[column].kind == "json" or value is None or isinstance(value, (str, int, float, bool)) else json.dumps(value)
    return values


def create_automation_rule(tk, automation_type_id: int, name: str, conditions: list[dict[str, Any]], actions: list[dict[str, Any]], description: str | None = None, position: int | None = None, active: bool | None = None, performer: dict[str, Any] | None = None, events: list[dict[str, Any]] | None = None, operator: str | None = None) -> dict[str, Any]:
    """Create an automation rule with its conditions and actions (and, for ticket-update rules, performer and events)."""
    if automation_type_id != 4 and (performer or events):
        raise validation_error("performer and events apply only to ticket-update rules (automation_type_id 4).", fields=["performer", "events"])
    if not conditions:
        raise validation_error("conditions must contain at least one condition set.", field="conditions")
    if not actions:
        raise validation_error("actions must contain at least one action.", field="actions")
    if any(not action.get("field_name") for action in actions):
        raise validation_error("Every action needs a field_name.", field="actions")
    if operator is not None and operator.upper() not in ("AND", "OR"):
        raise validation_error("operator must be AND or OR.", field="operator")
    rule = tk.insert(
        "automation_rules",
        {
            "name": name,
            "description": description,
            "position": position,
            "active": True if active is None else bool(active),
            "automation_type_id": automation_type_id,
            "performer_type": (performer or {}).get("type"),
            "performer_member_ids": (performer or {}).get("members"),
            "operator": operator.upper() if operator else None,
            "outdated": 0,
            "last_updated_by": tk.principal_id(),
            "affected_tickets_count": 0,
        },
    )
    for index, event in enumerate(events or [], start=1):
        tk.insert("automation_rule_events", {"rule_id": rule["id"], "position": index, **_known(tk, "automation_rule_events", event, {"from": "from_value", "to": "to_value"})})
    for index, group in enumerate(conditions, start=1):
        match_type = group.get("match_type") or "all"
        if match_type not in ("all", "any"):
            raise validation_error("A condition's match_type must be 'all' or 'any'.", field="conditions")
        stored = tk.insert("automation_condition_sets", {"rule_id": rule["id"], "position": index, "name": group.get("name"), "match_type": match_type})
        for place, item in enumerate(group.get("properties") or [], start=1):
            tk.insert("automation_condition_properties", {"condition_set_id": stored["id"], "position": place, **_known(tk, "automation_condition_properties", item)})
    for index, action in enumerate(actions, start=1):
        tk.insert("automation_rule_actions", {"rule_id": rule["id"], "position": index, **_known(tk, "automation_rule_actions", action)})
    return {"automation_rule": _rule_view(tk, tk.require("automation_rules", rule["id"]))}
