"""Hand-written tools of the ITSM gym (everything else is data-driven, see ``bindings.json``).

Two things need code here:

* a few tools that do more than read or write one record (bulk linking, an average over counts, a
  generated login name);
* parent/child incidents. The data keeps that relationship in two places — the ``parent_incident``
  column of an incident and one row per child in ``child_incident`` — and both always agree. Every
  tool that can change the relationship therefore updates both.
"""

from __future__ import annotations

import re
from typing import Any

from rlgym_sdk import conflict, not_found, validation_error


# --------------------------------------------------------------------------- users
def add_new_user(tk, **arguments: Any) -> dict[str, Any]:
    """Create a user; the login name defaults to ``first.last`` (made unique with a number if taken)."""
    if not arguments.get("user_name"):
        base = re.sub(r"[^a-z0-9.]+", "", f"{arguments.get('first_name', '')}.{arguments.get('last_name', '')}".lower()) or "user"
        candidate, counter = base, 1
        while tk.first("users", {"user_name": candidate}, scoped=False) is not None:
            counter += 1
            candidate = f"{base}{counter}"
        arguments["user_name"] = candidate
    return tk.default(arguments)


# --------------------------------------------------------------------------- parent / child incidents
def _check_pair(tk, parent_id: str, child_id: str, *, ignore_mapping: str | None = None) -> None:
    """A child has one parent, an incident is not its own ancestor, and both belong to this organisation."""
    tk.require("incident", parent_id)
    tk.require("incident", child_id)
    if parent_id == child_id:
        raise validation_error("An incident cannot be its own parent.", field="child_incident")
    existing = tk.first("child_incident", {"child_incident": child_id})
    if existing is not None and existing["child_incident_mapping_id"] != ignore_mapping:
        raise conflict("This incident already has a parent incident; remove that link first.", fields=["child_incident"])
    seen, current = set(), parent_id
    while current and current not in seen:
        seen.add(current)
        if current == child_id:
            raise validation_error("That link would make an incident its own ancestor.", field="parent_incident")
        row = tk.get("incident", current)
        current = row.get("parent_incident") if row else None


def _mirror_parent(tk, child_id: str) -> None:
    """Make the ``child_incident`` rows of one incident match its ``parent_incident`` column."""
    parent_id = (tk.require("incident", child_id).get("parent_incident")) or None
    rows = tk.find("child_incident", {"child_incident": child_id})
    for row in rows:
        if row["parent_incident"] != parent_id:
            tk.delete("child_incident", {"child_incident_mapping_id": row["child_incident_mapping_id"]})
    if parent_id and not any(row["parent_incident"] == parent_id for row in rows):
        tk.insert("child_incident", {"parent_incident": parent_id, "child_incident": child_id})


def add_child_incident(tk, parent_incident: str, child_incident: str) -> dict[str, Any]:
    """Link one child incident to a parent incident."""
    _check_pair(tk, parent_incident, child_incident)
    result = tk.default({"parent_incident": parent_incident, "child_incident": child_incident})
    tk.update("incident", child_incident, {"parent_incident": parent_incident})
    return result


def add_child_incidents(tk, parent_incident: str, child_incidents: list[str]) -> dict[str, Any]:
    """Link several child incidents to one parent in a single call (all or nothing)."""
    if not child_incidents:
        raise validation_error("child_incidents must list at least one incident id.", field="child_incidents")
    if len(set(child_incidents)) != len(child_incidents):
        raise validation_error("child_incidents lists the same incident more than once.", field="child_incidents")
    created = [tk.call("add_child_incident", parent_incident=parent_incident, child_incident=child)["child_incident"] for child in child_incidents]
    return {"child_incidents": created, "created": len(created)}


def update_child_incident(tk, child_incident_mapping_id: str, parent_incident: str, child_incident: str) -> dict[str, Any]:
    """Point an existing parent/child link at another parent or another child."""
    mapping = tk.require("child_incident", child_incident_mapping_id, label="child incident mapping")
    _check_pair(tk, parent_incident, child_incident, ignore_mapping=child_incident_mapping_id)
    result = tk.default({"child_incident_mapping_id": child_incident_mapping_id, "parent_incident": parent_incident, "child_incident": child_incident})
    if mapping["child_incident"] != child_incident:
        tk.update("incident", mapping["child_incident"], {"parent_incident": None})
    tk.update("incident", child_incident, {"parent_incident": parent_incident})
    return result


def remove_child_incident(tk, child_incident_mapping_id: str | None = None, parent_incident: str | None = None, child_incident: str | None = None) -> dict[str, Any]:
    """Remove parent/child links by mapping id, by parent, by child, or by a combination."""
    where = {
        column: value
        for column, value in (("child_incident_mapping_id", child_incident_mapping_id), ("parent_incident", parent_incident), ("child_incident", child_incident))
        if value not in (None, "")
    }
    if not where:
        raise validation_error("Give the mapping id, the parent incident or the child incident of the link to remove.")
    rows = tk.find("child_incident", where)
    if not rows:
        raise not_found("parent/child incident link", " / ".join(where.values()), **where)
    for row in rows:
        tk.delete("child_incident", {"child_incident_mapping_id": row["child_incident_mapping_id"]})
        tk.update("incident", row["child_incident"], {"parent_incident": None})
    ids = [row["child_incident_mapping_id"] for row in rows]
    return {"deleted": len(ids), "ids": ids}


def create_incident(tk, **arguments: Any) -> dict[str, Any]:
    """Create an incident; a parent given at creation also gets its child link."""
    parent = arguments.get("parent_incident") or None
    if parent:
        tk.require("incident", parent)
    result = tk.default(arguments)
    if parent:
        _mirror_parent(tk, result["incident"]["incident_id"])
    return result


def update_incident(tk, **arguments: Any) -> dict[str, Any]:
    """Update an incident; changing its parent keeps the child link in step."""
    incident_id = arguments.get("incident_id")
    if "parent_incident" in arguments and incident_id:
        before = tk.require("incident", incident_id)
        parent = arguments["parent_incident"] or None
        if parent and parent != (before.get("parent_incident") or None):
            mapping = tk.first("child_incident", {"child_incident": incident_id})
            _check_pair(tk, parent, incident_id, ignore_mapping=mapping["child_incident_mapping_id"] if mapping else None)
    result = tk.default(arguments)
    if "parent_incident" in arguments and incident_id:
        _mirror_parent(tk, incident_id)
    return result


# --------------------------------------------------------------------------- statistics
def average_notifications_by_incident(tk, incident_id: list[str] | None = None) -> dict[str, Any]:
    """Average number of notifications per incident (only incidents that have notifications count)."""
    counts = tk.call("count_notifications_by_incident", **({"incident_id": incident_id} if incident_id else {}))
    rows = [row for row in counts["results"] if row.get("incident_id") is not None]
    total = sum(int(row["count"]) for row in rows)
    return {"average": round(total / len(rows), 2) if rows else 0, "incidents": len(rows), "notifications": total}
