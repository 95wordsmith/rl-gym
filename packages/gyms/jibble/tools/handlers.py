"""Hand-written tools of the Jibble gym (everything else is data-driven, see ``bindings.json``).

The original MCP server's code is not part of this package: the behaviour below is reconstructed
from the published tool descriptions and from the data. The central fact about the data is that
every clock-in ("In" entry) is paired with the clock-out that ends it, and the clock-in carries the
length of the session (``durationSeconds``). "Tracked time" everywhere in this file is the sum of
those lengths over entries that are not archived — exactly what the stored pay periods add up to.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from rlgym_sdk import conflict, invalid_transition, validation_error

UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
LATEST_ENTRY = "SELECT * FROM time_entry WHERE personId = :person AND status = 'ACTIVE' ORDER BY time DESC, rowid DESC LIMIT 1"
STAMP = "%Y-%m-%dT%H:%M:%S.%f"
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
PAY_PERIOD_MOVES = {
    "APPROVED": ("OPEN", "SUBMITTED", "REOPENED"),
    "REJECTED": ("SUBMITTED",),
    "REOPENED": ("APPROVED", "REJECTED", "SUBMITTED"),
}


# --------------------------------------------------------------------------- small helpers
def _clock(tk) -> datetime:
    """The episode's current time without a zone, like the stored timestamps."""
    return tk.ctx.now().astimezone(UTC).replace(tzinfo=None)


def _moment(text: Any, field: str) -> datetime:
    try:
        moment = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        raise validation_error(f"{field} must be an ISO 8601 date-time such as 2026-01-15T17:30:00Z.", field=field) from None
    return moment.astimezone(UTC).replace(tzinfo=None) if moment.tzinfo is not None else moment


def _day(text: Any, field: str) -> date:
    try:
        return date.fromisoformat(str(text).strip()[:10])
    except ValueError:
        raise validation_error(f"{field} must be a date written YYYY-MM-DD.", field=field) from None


def _list(tk, table: str, column: str, row: dict[str, Any]) -> list[Any]:
    """A JSON list column as a Python list."""
    value = tk.from_db(table, column, row.get(column))
    return list(value) if isinstance(value, list) else []


def _new_uuid(tk, *parts: Any) -> str:
    """A repeatable UUID: the same call in the same episode state gives the same value."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "jibble:" + ":".join(str(part) for part in parts)))


def _pick(record: dict[str, Any], select: str | None, param: str = "select") -> dict[str, Any]:
    """Keep only the fields a comma-separated ``select`` names."""
    if not select:
        return record
    wanted = [name.strip() for name in str(select).split(",") if name.strip()]
    by_lower = {key.lower(): key for key in record}
    unknown = [name for name in wanted if name.lower() not in by_lower]
    if unknown:
        raise validation_error(f"{param}: unknown field(s) {', '.join(unknown)}.", field=param, available=sorted(record))
    return {by_lower[name.lower()]: record[by_lower[name.lower()]] for name in wanted}


def _ids(tk, table: str, values: Any, param: str) -> list[Any]:
    """A list-of-ids filter, checked so that a typo is reported instead of quietly matching nothing."""
    if values in (None, "", []):
        return []
    items = values if isinstance(values, list) else [values]
    for item in items:
        tk.require(table, item)
    return list(items)


# --------------------------------------------------------------------------- people and roles
def change_users_role(tk, userRoles: list[dict[str, Any]]) -> dict[str, Any]:
    """Give members another role. ``userId`` may be the member's id or the id of their user account."""
    if not userRoles:
        raise validation_error("userRoles must list at least one assignment.", field="userRoles")
    planned = []
    for item in userRoles:
        role = tk.require("roles", item.get("roleId"), label="role")
        person = tk.get("people", item.get("userId")) or tk.first("people", {"userId": item.get("userId")})
        if person is None:
            tk.require("people", item.get("userId"), label="person")
        planned.append((person, role))
    changed = [tk.out("people", tk.update("people", person["id"], {"roleId": role["id"], "role": role["name"]})) for person, role in planned]
    return {"updated": len(changed), "people": changed}


def create_person(tk, **arguments: Any) -> dict[str, Any]:
    """Add a member: invited (not yet active), with the organisation's default schedule and a kiosk PIN."""
    role_name = tk.spelled("people", "role", arguments.get("role") or "Member")
    role = tk.first("roles", {"name": role_name})
    if role is None:
        raise validation_error(f"role must be one of: {', '.join(row['name'] for row in tk.find('roles'))}.", field="role")
    if arguments.get("id") is not None and not UUID.fullmatch(str(arguments["id"])):
        raise validation_error("id must be a UUID.", field="id")
    invite = bool(arguments.pop("SendInviteEmail", False))
    arguments["role"] = role_name
    person = tk.default(arguments)["person"]
    default_schedule = tk.first("schedules", {"default": True})
    digest = int(hashlib.sha256(str(person["id"]).encode()).hexdigest(), 16)
    number = 1000 + digest % 9000
    while tk.first("people", {"code": f"EMP{number}"}) is not None:  # employee codes are EMP + digits, one per member
        number += 1
    extra: dict[str, Any] = {
        "roleId": role["id"],
        "status": "PENDING_INVITATION",
        "code": f"EMP{number}",
        "userId": _new_uuid(tk, "user", person["id"]),
        "pinCode": f"{digest % 10000:04d}",
        "invitedAt": tk.now("people", "invitedAt") if invite else None,
        "scheduleId": default_schedule["id"] if default_schedule else None,
        "projects": [],
        "managers": [],
        "kiosks": [],
    }
    for column, value in (("IPersonSetting_SendInviteEmail", int(invite)), ("IPersonSetting_AccountVerified", False), ("hasEmbeddings", False)):
        if tk.table("people").has(column):
            extra[column] = value
    return {"person": tk.out("people", tk.update("people", person["id"], extra, touch=False))}


def update_person(tk, id: str, **changes: Any) -> dict[str, Any]:  # noqa: A002 - the tool's parameter name
    """Update a member. Setting the status to Removed archives the member."""
    person = tk.require("people", id, label="person")
    locations = changes.pop("locations", None)
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes and not locations:
        raise validation_error("Provide at least one field to change on the person.")
    checked = [tk.require("locations", (item or {}).get("locationId"), label="location")["id"] for item in locations or []]
    extra: dict[str, Any] = {}
    if "status" in changes:
        status = tk.spelled("people", "status", changes["status"])
        if status == "REMOVED" and person.get("status") != "REMOVED":
            extra["removedAt"] = tk.now("people", "removedAt")
        elif status != "REMOVED" and person.get("status") == "REMOVED":
            extra["removedAt"] = None
    if changes:
        tk.default({"id": id, **changes})
    if extra:
        tk.update("people", person["id"], extra, touch=False)
    result: dict[str, Any] = {"person": tk.out("people", tk.require("people", person["id"]))}
    if checked:
        result["note"] = "Members have no location list of their own in this organisation: the locations were checked but not stored."
    return result


def archive_person(tk, id: str, status: str = "Removed") -> dict[str, Any]:  # noqa: A002
    """Archive a member (status Removed). The history of the member stays."""
    if tk.spelled("people", "status", status) != "REMOVED":
        raise validation_error("status must be 'Removed' to archive a person.", field="status")
    return tk.default({"id": id})


def delete_person(tk, id: str) -> dict[str, Any]:  # noqa: A002
    """Delete a member for good, together with their time entries, time off, pay periods and kiosk access."""
    person = tk.require("people", id, label="person")
    if person["id"] == tk.principal_id():
        raise validation_error("You cannot delete the account you are signed in with.", field="id")
    for table, columns in (("groups", ("managers", "firstApprovers", "secondApprovers")), ("people", ("managers", "managedUnits"))):
        for column in columns:
            if not tk.table(table).has(column):
                continue
            for row in tk.db.query(f'SELECT * FROM "{table}" WHERE "{column}" LIKE :needle', {"needle": f"%{person['id']}%"}):
                kept = [item for item in _list(tk, table, column, row) if item not in (person["id"], person.get("userId"))]
                tk.update(table, row["id"], {column: kept}, touch=False)
    return tk.default({"id": id})


def add_person_to_project(tk, units: list[dict[str, Any]]) -> dict[str, Any]:
    """Put members (or whole groups) on projects. A unit that is already on the project is left as it is."""
    if not units:
        raise validation_error("units must list at least one assignment.", field="units")
    planned = []
    for item in units:
        project = tk.require("projects", item.get("projectId"), label="project")
        unit_id = item.get("unitId")
        if tk.get("people", unit_id) is not None:
            planned.append(("people", unit_id, project["id"]))
        elif tk.get("groups", unit_id) is not None:
            planned.append(("groups", unit_id, project["id"]))
        else:
            tk.require("people", unit_id, label="person or group")
    added = []
    for table, unit_id, project_id in planned:
        current = _list(tk, table, "projects", tk.require(table, unit_id))
        is_new = project_id not in current
        if is_new:
            tk.update(table, unit_id, {"projects": [*current, project_id]})
        added.append({"unitId": unit_id, "unitType": "person" if table == "people" else "group", "projectId": project_id, "added": is_new})
    return {"assignments": added, "added": sum(1 for item in added if item["added"])}


# --------------------------------------------------------------------------- clocking in and out
def _latest(tk, person_id: Any) -> dict[str, Any] | None:
    rows = tk.db.query(LATEST_ENTRY, {"person": person_id})
    return rows[0] if rows else None


def _new_entry_id(tk, value: Any) -> str:
    if not UUID.fullmatch(str(value)):
        raise validation_error("id must be a new UUID, for example 3f2b8c1e-5d47-4a0b-9c1d-7e8f9a0b1c2d.", field="id")
    if tk.get("time_entry", str(value)) is not None:
        raise conflict("A time entry with this id already exists; use a new UUID.", fields=["id"])
    return str(value)


def _clock_in(tk, *, id: str, personId: str, activityId: str, projectId: str, type: str = "In", clientType: str = "Web", platform: Any = None, coordinates: Any = None, locationId: str | None = None, autoClockOutTime: str | None = None) -> dict[str, Any]:  # noqa: A002
    if str(type).strip().lower() != "in":
        raise validation_error("type must be 'In' for a clock-in.", field="type")
    entry_id = _new_entry_id(tk, id)
    person = tk.require("people", personId, label="person")
    if person.get("status") == "REMOVED":
        raise invalid_transition("A removed member cannot clock in.", field="status", current="REMOVED")
    activity = tk.require("activities", activityId, label="activity")
    project = tk.require("projects", projectId, label="project")
    for record, what in ((activity, "activity"), (project, "project")):
        if record.get("status") == "INACTIVE":
            raise validation_error(f"The {what} {record.get('name')!r} is inactive and cannot be clocked into.", field=f"{what}Id")
    if locationId is not None:
        tk.require("locations", locationId, label="location")
    current = _latest(tk, person["id"])
    if current is not None and current.get("type") == "In":
        raise invalid_transition(f"{person.get('fullName')} is already clocked in (since {current.get('time')}); clock out first.", field="type", current="In")
    auto_out = None
    if autoClockOutTime is not None:
        when = _moment(autoClockOutTime, "autoClockOutTime")
        if when <= _clock(tk):
            raise validation_error("autoClockOutTime must be later than the current time.", field="autoClockOutTime", now=tk.now())
        auto_out = when.strftime(STAMP)
    now = tk.now("time_entry", "time")
    entry = tk.insert(
        "time_entry",
        {
            "id": entry_id,
            "personId": person["id"],
            "organizationId": person.get("organizationId"),
            "type": "In",
            "time": now,
            "localTime": now,
            "belongsToDate": tk.today(),
            "projectId": project["id"],
            "activityId": activity["id"],
            "clientId": project.get("clientId"),
            "groupId": person.get("groupId"),
            "locationId": locationId,
            "scheduleId": person.get("scheduleId"),
            "coordinates": coordinates,
            "clientType": clientType,
            "platform": platform,
            "autoClockOutTime": auto_out,
            "billableRate": person.get("IPersonSetting_BillableRate"),
            "status": "ACTIVE",
        },
    )
    tk.update("people", person["id"], {"latestTimeEntryTime": now}, touch=False)
    return {"time_entry": tk.out("time_entry", entry)}


def clock_in_basic(tk, **arguments: Any) -> dict[str, Any]:
    """Clock a member in on a project and an activity."""
    return _clock_in(tk, **arguments)


def clock_in_with_location(tk, **arguments: Any) -> dict[str, Any]:
    """Clock a member in at one of the organisation's locations."""
    return _clock_in(tk, **arguments)


def clock_in_with_auto_out(tk, **arguments: Any) -> dict[str, Any]:
    """Clock a member in and note when the session should end by itself."""
    return _clock_in(tk, **arguments)


def clock_out(tk, id: str, personId: str, type: str = "Out", clientType: str = "Web", platform: Any = None) -> dict[str, Any]:  # noqa: A002
    """Clock a member out: ends the open session and records how long it lasted and what it is worth."""
    if str(type).strip().lower() != "out":
        raise validation_error("type must be 'Out' for a clock-out.", field="type")
    entry_id = _new_entry_id(tk, id)
    person = tk.require("people", personId, label="person")
    opened = _latest(tk, person["id"])
    if opened is None or opened.get("type") != "In":
        raise invalid_transition(f"{person.get('fullName')} is not clocked in, so there is nothing to clock out of.", field="type", current=(opened or {}).get("type"))
    now = tk.now("time_entry", "time")
    seconds = max(0.0, (_clock(tk) - _moment(opened["time"], "time")).total_seconds())
    rate = opened.get("billableRate")
    tk.update("time_entry", opened["id"], {"durationSeconds": seconds, "billableAmount": round(float(rate) * seconds / 3600.0, 2) if rate is not None else None})
    entry = tk.insert(
        "time_entry",
        {
            "id": entry_id,
            "personId": person["id"],
            "organizationId": person.get("organizationId"),
            "type": "Out",
            "time": now,
            "localTime": now,
            "belongsToDate": tk.today(),
            **{column: opened.get(column) for column in ("projectId", "activityId", "clientId", "groupId", "locationId", "scheduleId", "billableRate")},
            "clientType": clientType,
            "platform": platform,
            "status": "ACTIVE",
        },
    )
    tk.update("people", person["id"], {"latestTimeEntryTime": now}, touch=False)
    return {"time_entry": tk.out("time_entry", entry), "session": {"clockInId": opened["id"], "clockedInAt": opened["time"], "durationSeconds": seconds}}


def delete_time_entry(tk, timeEntryId: str, status: str = "Archived") -> dict[str, Any]:
    """Archive a time entry (entries are never removed for good)."""
    if tk.spelled("time_entry", "status", status) != "ARCHIVED":
        raise validation_error("status must be 'Archived' to delete a time entry.", field="status")
    return tk.default({"timeEntryId": timeEntryId})


def get_latest_time_entry(tk, personId: str) -> dict[str, Any]:
    """The newest time entry of a member that is not archived (``null`` when there is none)."""
    person = tk.require("people", personId, label="person")
    return {"time_entry": tk.out("time_entry", _latest(tk, person["id"]))}


def _recent(tk, personId: str, count: int, table: str, column: str) -> list[dict[str, Any]]:
    person = tk.require("people", personId, label="person")
    rows = tk.db.query(
        f'SELECT "{column}" AS ref, MAX(time) AS last_used, COUNT(*) AS entries FROM time_entry '
        f'WHERE personId = :person AND status = \'ACTIVE\' AND "{column}" IS NOT NULL GROUP BY "{column}" ORDER BY last_used DESC, ref LIMIT :count',
        {"person": person["id"], "count": int(count)},
    )
    found = []
    for row in rows:
        record = tk.out(table, tk.get(table, row["ref"]))
        if record is not None:
            found.append({**record, "lastUsedAt": row["last_used"], "timeEntries": row["entries"]})
    return found


def get_recent_activities(tk, personId: str, count: int = 10) -> dict[str, Any]:
    """The activities a member tracked time on most recently, newest first."""
    activities = _recent(tk, personId, count, "activities", "activityId")
    return {"activities": activities, "total": len(activities)}


def get_recent_projects(tk, personId: str, count: int = 10) -> dict[str, Any]:
    """The projects a member tracked time on most recently, newest first."""
    projects = _recent(tk, personId, count, "projects", "projectId")
    return {"projects": projects, "total": len(projects)}


def list_people_with_recent_activities(tk, select: str | None = None) -> dict[str, Any]:
    """Every member who has tracked time, with their newest time entry and its project and activity."""
    rows = tk.db.query(
        "SELECT p.id AS person_id, e.id AS entry_id FROM people p JOIN time_entry e ON e.id = "
        "(SELECT x.id FROM time_entry x WHERE x.personId = p.id AND x.status = 'ACTIVE' ORDER BY x.time DESC, x.rowid DESC LIMIT 1) "
        "ORDER BY e.time DESC, p.fullName"
    )
    people = []
    for row in rows:
        person = tk.require("people", row["person_id"])
        entry = tk.require("time_entry", row["entry_id"])
        project = tk.get("projects", entry["projectId"]) if entry.get("projectId") else None
        activity = tk.get("activities", entry["activityId"]) if entry.get("activityId") else None
        record = {
            "id": person["id"],
            "fullName": person.get("fullName"),
            "email": person.get("email"),
            "status": person.get("status"),
            "latestTimeEntryTime": entry.get("time"),
            "latestTimeEntry": {"id": entry["id"], "type": entry.get("type"), "time": entry.get("time"), "belongsToDate": entry.get("belongsToDate")},
            "projectId": entry.get("projectId"),
            "projectName": (project or {}).get("name"),
            "activityId": entry.get("activityId"),
            "activityName": (activity or {}).get("name"),
        }
        people.append(_pick(record, select))
    return {"people": people, "total": len(people)}


def list_people_clocked_in(tk, filter: str | None = None, select: str | None = None) -> dict[str, Any]:  # noqa: A002
    """Members who are clocked in right now (their newest time entry is a clock-in)."""
    arguments = {"select": select or "id,fullName"}
    if filter:
        arguments["filter"] = filter
    return tk.default(arguments)


def get_current_totals(tk, kioskId: str | None = None, personFullName: str | None = None, groupId: str | None = None, locationId: str | None = None, scheduleId: str | None = None, scope: str = "everyone") -> dict[str, Any]:
    """How many members are clocked in and out right now. This organisation records no breaks, so that count is 0."""
    conditions = ["p.status != 'REMOVED'"]
    params: dict[str, Any] = {}
    if kioskId is not None:
        params["kiosk"] = tk.require("kiosks", kioskId, label="kiosk")["id"]
        conditions.append("EXISTS (SELECT 1 FROM kiosk_people k WHERE k.person_id = p.id AND k.kiosk_id = :kiosk)")
    if groupId is not None:
        params["grp"] = tk.require("groups", groupId, label="group")["id"]
        conditions.append("p.groupId = :grp")
    if scheduleId is not None:
        params["schedule"] = tk.require("schedules", scheduleId, label="schedule")["id"]
        conditions.append("p.scheduleId = :schedule")
    if personFullName:
        params["name"] = f"%{str(personFullName).strip().lower()}%"
        conditions.append("LOWER(p.fullName) LIKE :name")
    latest = "(SELECT e.{column} FROM time_entry e WHERE e.personId = p.id AND e.status = 'ACTIVE' ORDER BY e.time DESC, e.rowid DESC LIMIT 1)"
    if locationId is not None:
        params["location"] = tk.require("locations", locationId, label="location")["id"]
        conditions.append(f"{latest.format(column='locationId')} = :location")
    if scope == "me":
        params["me"] = tk.principal_id()
        conditions.append("p.id = :me")
    elif scope == "managedByMe":
        me = tk.require("people", tk.principal_id())
        params["me"] = me["id"]
        params["my_user"] = me.get("userId")
        managed = [str(item) for item in _list(tk, "people", "managedUnits", me)]
        own = "EXISTS (SELECT 1 FROM json_each(CASE WHEN json_valid(p.managers) THEN p.managers ELSE '[]' END) m WHERE m.value IN (:me, :my_user))"
        if managed:
            names = []
            for index, item in enumerate(managed):
                params[f"unit{index}"] = item
                names.append(f":unit{index}")
            own += f" OR p.id IN ({', '.join(names)}) OR p.groupId IN ({', '.join(names)})"
        conditions.append(f"({own})")
    rows = tk.db.query(f"SELECT {latest.format(column='type')} AS state FROM people p WHERE {' AND '.join(conditions)}", params)
    clocked_in = sum(1 for row in rows if row["state"] == "In")
    return {"in": clocked_in, "out": len(rows) - clocked_in, "break": 0, "total": len(rows), "scope": scope}


# --------------------------------------------------------------------------- kiosks
def create_kiosk(tk, **arguments: Any) -> dict[str, Any]:
    """Set up a kiosk at a location and say who may use it."""
    pin = str(arguments.get("masterPinCode") or "")
    if not re.fullmatch(r"\d{4}", pin):
        raise validation_error("masterPinCode must be exactly four digits.", field="masterPinCode")
    tk.require("locations", arguments.get("locationId"), label="location")
    people = arguments.get("people") or []
    person_ids = list(dict.fromkeys(tk.require("people", (item or {}).get("personId"), label="person")["id"] for item in people))
    arguments["people"] = [{"personId": person_id} for person_id in person_ids]
    result = tk.default(arguments)
    kiosk_id = result["kiosk"]["id"]
    for person_id in person_ids:
        current = _list(tk, "people", "kiosks", tk.require("people", person_id))
        if kiosk_id not in current:
            tk.update("people", person_id, {"kiosks": [*current, kiosk_id]}, touch=False)
    return result


# --------------------------------------------------------------------------- time off
def _time_off_values(tk, values: dict[str, Any]) -> dict[str, Any]:
    """Check a time-off request and work out its length and the public holidays inside it."""
    person = tk.require("people", values.get("personId"), label="person")
    policy = tk.require("time_off_policies", values.get("policyId"), label="time off policy")
    if policy.get("status") == "INACTIVE":
        raise validation_error(f"The time off policy {policy.get('name')!r} is inactive.", field="policyId")
    kind = tk.spelled("time_off_intervals", "kind", values.get("kind"))
    if policy.get("kind") and policy["kind"] != kind:
        raise validation_error(f"The policy {policy.get('name')!r} is for {policy['kind']} time off, not {kind}.", field="kind", policy_kind=policy["kind"])
    if not values.get("startDate"):
        raise validation_error("startDate is required.", field="startDate")
    start = _day(values["startDate"], "startDate")
    end = _day(values["endDate"], "endDate") if values.get("endDate") else start
    if end < start:
        raise validation_error("endDate cannot be before startDate.", field="endDate")
    times: dict[str, Any] = {"startTime": None, "endTime": None}
    if kind == "HOURS":
        for field in ("startTime", "endTime"):
            text = str(values.get(field) or "")
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?", text):
                raise validation_error(f"{field} is required for time off in hours, written HH:MM (24-hour clock).", field=field)
            times[field] = text if len(text) == 8 else f"{text}:00"
        if start == end and times["endTime"] <= times["startTime"]:
            raise validation_error("endTime must be later than startTime.", field="endTime")
    holidays = [
        row["date"]
        for row in tk.db.query(
            "SELECT DISTINCT substr(date, 1, 10) AS date FROM holidays WHERE calendarId = :calendar AND substr(date, 1, 10) BETWEEN :start AND :end ORDER BY 1",
            {"calendar": person.get("calendarId"), "start": start.isoformat(), "end": end.isoformat()},
        )
    ]
    return {"kind": kind, "startDate": start.isoformat(), "endDate": end.isoformat(), **times, "duration": (end - start).days + 1, "holidays": holidays}


def create_time_off_request(tk, **arguments: Any) -> dict[str, Any]:
    """Ask for time off for a member. The request starts as pending."""
    computed = _time_off_values(tk, arguments)
    request = tk.default({**arguments, **{key: computed[key] for key in ("kind", "startDate", "endDate")}, **{key: computed[key] for key in ("startTime", "endTime") if computed[key]}})
    stored = tk.update("time_off_intervals", request["time_off_request"]["id"], {"duration": computed["duration"], "holidays": computed["holidays"], "startTime": computed["startTime"], "endTime": computed["endTime"]}, touch=False)
    return {"time_off_request": tk.out("time_off_intervals", stored)}


def edit_time_off_request(tk, time_off_id: str, **changes: Any) -> dict[str, Any]:
    """Change a time-off request that is still pending."""
    current = tk.require("time_off_intervals", time_off_id, label="time off request")
    if current.get("status") != "PENDING":
        raise invalid_transition(f"Only pending time off requests can be edited; this one is {current.get('status')}.", field="status", current=current.get("status"))
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes:
        raise validation_error("Provide at least one field to change on the time off request.")
    merged = {**{key: current.get(key) for key in ("kind", "personId", "policyId", "startDate", "endDate", "startTime", "endTime")}, **changes}
    if "startDate" in changes and "endDate" not in changes and _day(changes["startDate"], "startDate") > _day(current["endDate"], "endDate"):
        merged["endDate"] = changes["startDate"]  # a one-day request moved to a later day
    computed = _time_off_values(tk, merged)
    stored = tk.update("time_off_intervals", current["id"], {**{key: value for key, value in changes.items() if key in ("personId", "policyId", "note")}, **computed})
    return {"time_off_request": tk.out("time_off_intervals", stored)}


# --------------------------------------------------------------------------- pay periods
def _daily(tk, person_id: Any, start: date, end: date) -> list[dict[str, Any]]:
    """One line per day of a range for one member: tracked seconds, first clock-in, last clock-out."""
    rows = tk.db.query(
        "SELECT substr(belongsToDate, 1, 10) AS day, "
        "SUM(CASE WHEN type = 'In' THEN COALESCE(durationSeconds, 0) ELSE 0 END) AS seconds, "
        "MIN(CASE WHEN type = 'In' THEN time END) AS first_in, MAX(CASE WHEN type = 'Out' THEN time END) AS last_out, COUNT(*) AS entries "
        "FROM time_entry WHERE personId = :person AND status = 'ACTIVE' AND substr(belongsToDate, 1, 10) BETWEEN :start AND :end GROUP BY 1",
        {"person": person_id, "start": start.isoformat(), "end": end.isoformat()},
    )
    by_day = {row["day"]: row for row in rows}
    days = []
    for offset in range((end - start).days + 1):
        day = (start + timedelta(days=offset)).isoformat()
        row = by_day.get(day) or {}
        days.append({"date": day, "trackedTimeSeconds": int(row.get("seconds") or 0), "firstIn": row.get("first_in"), "lastOut": row.get("last_out"), "timeEntries": int(row.get("entries") or 0)})
    return days


def get_pay_period_details(tk, payPeriodId: str, select: str | None = None) -> dict[str, Any]:
    """A pay period of one member with its day-by-day breakdown."""
    period = tk.require("pay_period_summaries", payPeriodId, label="pay period")
    person = tk.get("people", period.get("personId")) if period.get("personId") else None
    record = tk.out("pay_period_summaries", period) or {}
    record["person"] = {"id": person["id"], "fullName": person.get("fullName"), "email": person.get("email")} if person else None
    record["days"] = _daily(tk, period.get("personId"), _day(period["startDate"], "startDate"), _day(period["endDate"], "endDate"))
    return {"pay_period": _pick(record, select)}


def change_pay_period_status(tk, payPeriodId: str, newStatus: str) -> dict[str, Any]:
    """Approve, reject or reopen a member's pay period. Approved periods are locked."""
    period = tk.require("pay_period_summaries", payPeriodId, label="pay period")
    target = tk.spelled("pay_period_summaries", "status", newStatus)
    if target not in PAY_PERIOD_MOVES:
        raise validation_error("newStatus must be Approved, Reopened or Rejected.", field="newStatus")
    current = period.get("status")
    if current == target:
        raise invalid_transition(f"This pay period is already {current}.", field="status", current=current)
    if current not in PAY_PERIOD_MOVES[target]:
        raise invalid_transition(
            f"A pay period that is {current} cannot be set to {target}; that needs it to be {' or '.join(PAY_PERIOD_MOVES[target])}.",
            field="status",
            current=current,
            allowed=list(PAY_PERIOD_MOVES[target]),
        )
    stored = tk.update("pay_period_summaries", period["id"], {"status": target, "locked": target == "APPROVED"})
    return {"pay_period": tk.out("pay_period_summaries", stored)}


# --------------------------------------------------------------------------- timesheets and reports
def _range(tk, period: str, day: date, end: date | None = None) -> tuple[date, date]:
    if period == "Day":
        return day, day
    if period == "Week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    if period == "Month":
        start = day.replace(day=1)
        following = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        return start, following - timedelta(days=1)
    return day, end or day


def get_timesheets(tk, date: str, period: str, count: bool | None = False, expand: str | None = None, orderby: str | None = None, skip: int | None = 0, top: int | None = 20, searchTerm: str | None = None, filter: str | None = None) -> dict[str, Any]:  # noqa: A002
    """Timesheets of the members for the day, week (Monday to Sunday) or month that contains ``date``."""
    start, end = _range(tk, period, _day(date, "date"))
    arguments: dict[str, Any] = {"top": 20 if top is None else top, "skip": skip or 0, "count": True}
    if filter:
        arguments["filter"] = filter
    if orderby:
        arguments["orderBy"] = orderby
    spec = {"op": "list", "table": "people", "odata": True, "default_limit": 20, "where": {"status": {"ne": "REMOVED"}},
            "args": {"filter": {"role": "odata_filter", "computed": {"personId": "people.id"}}, "top": {"role": "size"}, "skip": {"role": "offset"}, "count": {"role": "total"}, "orderBy": {"role": "odata_orderby"}}}  # fmt: skip
    properties = {"filter": {"type": "string"}, "top": {"type": "integer"}, "skip": {"type": "integer"}, "count": {"type": "boolean"}, "orderBy": {"type": "string"}}
    if searchTerm:
        needle = f"%{str(searchTerm).strip().lower()}%"
        spec["where_sql"] = "(LOWER(people.fullName) LIKE :needle OR LOWER(people.email) LIKE :needle)"
        spec["where_params"] = {"needle": needle}
    listed = tk.run(spec, arguments, properties=properties)
    wants_person = bool(expand) and "person" in str(expand).lower()
    timesheets = []
    for person in listed["people"]:
        daily = _daily(tk, person["id"], start, end)
        sheet: dict[str, Any] = {"personId": person["id"], "fullName": person.get("fullName"), "trackedTimeSeconds": sum(item["trackedTimeSeconds"] for item in daily), "daily": daily}
        if wants_person:
            sheet["person"] = person
        timesheets.append(sheet)
    result: dict[str, Any] = {"from": start.isoformat(), "to": end.isoformat(), "period": period, "timesheets": timesheets}
    if count:
        result["total"] = listed.get("total", len(timesheets))
    return result


def get_timesheets_summary(tk, period: str, date: str, endDate: str | None = None, personIds: list[str] | None = None) -> dict[str, Any]:  # noqa: A002
    """Tracked time per day for a range, over all members or the ones listed."""
    first = _day(date, "date")
    if period == "Custom":
        if not endDate:
            raise validation_error("endDate is required when period is Custom.", field="endDate")
        last = _day(endDate, "endDate")
        if last < first:
            raise validation_error("endDate cannot be before date.", field="endDate")
        if (last - first).days > 30:
            raise validation_error("A custom period can cover at most 30 days from the start date.", field="endDate")
        start, end = first, last
    else:
        if endDate:
            raise validation_error("endDate is only allowed when period is Custom.", field="endDate")
        start, end = _range(tk, period, first)
    people = _ids(tk, "people", personIds, "personIds")
    params: dict[str, Any] = {"start": start.isoformat(), "end": end.isoformat()}
    condition = ""
    if people:
        names = []
        for index, person_id in enumerate(people):
            params[f"p{index}"] = person_id
            names.append(f":p{index}")
        condition = f" AND personId IN ({', '.join(names)})"
    rows = tk.db.query(
        "SELECT substr(belongsToDate, 1, 10) AS day, SUM(CASE WHEN type = 'In' THEN COALESCE(durationSeconds, 0) ELSE 0 END) AS seconds, "
        "COUNT(DISTINCT personId) AS people, COUNT(*) AS entries FROM time_entry "
        f"WHERE status = 'ACTIVE' AND substr(belongsToDate, 1, 10) BETWEEN :start AND :end{condition} GROUP BY 1",
        params,
    )
    by_day = {row["day"]: row for row in rows}
    days = []
    for offset in range((end - start).days + 1):
        day = (start + timedelta(days=offset)).isoformat()
        row = by_day.get(day) or {}
        days.append({"date": day, "trackedTimeSeconds": int(row.get("seconds") or 0), "people": int(row.get("people") or 0), "timeEntries": int(row.get("entries") or 0)})
    return {"from": start.isoformat(), "to": end.isoformat(), "period": period, "trackedTimeSeconds": sum(item["trackedTimeSeconds"] for item in days), "days": days}


GROUPINGS = {
    "Date": ("substr(e.belongsToDate, 1, 10)", None, None),
    "Member": ("e.personId", "people", "fullName"),
    "Client": ("e.clientId", "clients", "name"),
    "Project": ("e.projectId", "projects", "name"),
    "Activity": ("e.activityId", "activities", "name"),
}
REPORT_FILTERS = (("personids", "people", "personId"), ("projectids", "projects", "projectId"), ("activityIds", "activities", "activityId"), ("clientIds", "clients", "clientId"),
                  ("groupIds", "groups", "groupId"), ("locationIds", "locations", "locationId"), ("scheduleIds", "schedules", "scheduleId"))  # fmt: skip


def get_tracked_time_report(tk, from_date: str, to_date: str, groupBy: str, subGroupBy: str, expand: str | None = None, **filters: Any) -> dict[str, Any]:
    """Tracked time between two moments, grouped (and optionally sub-grouped) by date, member, client, project or activity."""
    start, end = _moment(from_date, "from_date"), _moment(to_date, "to_date")
    if end < start:
        raise validation_error("to_date cannot be before from_date.", field="to_date")
    if subGroupBy == groupBy:
        raise validation_error("subGroupBy must differ from groupBy (use None for no nested grouping).", field="subGroupBy")
    params: dict[str, Any] = {"start": start.strftime(STAMP), "end": end.strftime(STAMP)}
    conditions = ["e.status = 'ACTIVE'", "e.type = 'In'", "replace(substr(e.time, 1, 19), ' ', 'T') >= substr(:start, 1, 19)", "replace(substr(e.time, 1, 19), ' ', 'T') <= substr(:end, 1, 19)"]
    for param, table, column in REPORT_FILTERS:
        chosen = _ids(tk, table, filters.get(param), param)
        if chosen:
            names = []
            for index, item in enumerate(chosen):
                params[f"{column}{index}"] = item
                names.append(f":{column}{index}")
            conditions.append(f"e.{column} IN ({', '.join(names)})")
    outer = GROUPINGS[groupBy]
    inner = GROUPINGS.get(subGroupBy) if subGroupBy != "None" else None
    select = f"{outer[0]} AS outer_key" + (f", {inner[0]} AS inner_key" if inner else "")
    rows = tk.db.query(
        f"SELECT {select}, SUM(COALESCE(e.durationSeconds, 0)) AS seconds, SUM(COALESCE(e.billableAmount, 0)) AS amount, COUNT(*) AS sessions "
        f"FROM time_entry e WHERE {' AND '.join(conditions)} GROUP BY {'1, 2' if inner else '1'}",
        params,
    )
    wanted = {piece.split("(")[0].strip().lower() for piece in str(expand or "").split(",") if piece.strip()}

    def describe(grouping: tuple[str, str | None, str | None], kind: str, key: Any) -> dict[str, Any]:
        entry: dict[str, Any] = {"key": key, "name": key}
        if grouping[1] is not None:
            record = tk.get(grouping[1], key) if key is not None else None
            entry["name"] = (record or {}).get(grouping[2]) if record else None
            if record and (kind.lower() in wanted or grouping[1] in wanted or (kind == "Member" and "person" in wanted)):
                entry[kind.lower()] = tk.out(grouping[1], record)
        return entry

    groups: dict[Any, dict[str, Any]] = {}
    for row in rows:
        group = groups.setdefault(row["outer_key"], {**describe(outer, groupBy, row["outer_key"]), "trackedTimeSeconds": 0, "billableAmount": 0.0, "sessions": 0, **({"subGroups": []} if inner else {})})
        group["trackedTimeSeconds"] += int(row["seconds"] or 0)
        group["billableAmount"] = round(group["billableAmount"] + float(row["amount"] or 0), 2)
        group["sessions"] += int(row["sessions"] or 0)
        if inner:
            group["subGroups"].append({**describe(inner, subGroupBy, row["inner_key"]), "trackedTimeSeconds": int(row["seconds"] or 0), "billableAmount": round(float(row["amount"] or 0), 2), "sessions": int(row["sessions"] or 0)})
    ordered = sorted(groups.values(), key=lambda item: (str(item["key"]) if groupBy == "Date" else "", -item["trackedTimeSeconds"], str(item["name"] or ""), str(item["key"])))
    for group in ordered:
        if inner:
            group["subGroups"].sort(key=lambda item: (str(item["key"]) if subGroupBy == "Date" else "", -item["trackedTimeSeconds"], str(item["name"] or ""), str(item["key"])))
    return {
        "from": params["start"],
        "to": params["end"],
        "groupBy": groupBy,
        "subGroupBy": subGroupBy,
        "trackedTimeSeconds": sum(item["trackedTimeSeconds"] for item in ordered),
        "billableAmount": round(sum(item["billableAmount"] for item in ordered), 2),
        "groups": ordered,
    }


def start_attendance_report_export(tk, fileFormat: str, from_date: str, to_date: str, doIncludeIndividualReports: bool = False, doIncludeRawTimeEntries: bool = False, doIncludeRawTimesheets: bool = False, doIncludeSummaryByDate: bool = False, groupIds: list[str] | None = None, personIds: list[str] | None = None, scheduleIds: list[str] | None = None) -> dict[str, Any]:
    """Queue a time-and-attendance export. The file itself is not produced in this environment: the job stays in progress."""
    if str(fileFormat).strip().lower() != "xlsx":
        raise validation_error("fileFormat must be Xlsx (the only format available).", field="fileFormat")
    start, end = _day(from_date, "from_date"), _day(to_date, "to_date")
    if end < start:
        raise validation_error("to_date cannot be before from_date.", field="to_date")
    request = {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "individual": bool(doIncludeIndividualReports),
        "entries": bool(doIncludeRawTimeEntries),
        "timesheets": bool(doIncludeRawTimesheets),
        "byDate": bool(doIncludeSummaryByDate),
        "groups": sorted(_ids(tk, "groups", groupIds, "groupIds")),
        "people": sorted(_ids(tk, "people", personIds, "personIds")),
        "schedules": sorted(_ids(tk, "schedules", scheduleIds, "scheduleIds")),
    }
    me = tk.require("people", tk.principal_id())
    fingerprint = json.dumps(request, sort_keys=True)
    already = tk.count("export_logs")
    export = tk.insert(
        "export_logs",
        {
            "id": _new_uuid(tk, "export", already, fingerprint),
            "personId": me["id"],
            "organizationId": me.get("organizationId"),
            "name": "Time Attendance Report",
            "fileName": f"report_{start.isoformat()}_{end.isoformat()}.xlsx",
            "status": "InProgress",
            "requestParametersHashId": _new_uuid(tk, "request", fingerprint),
            "jobId": _new_uuid(tk, "job", already, fingerprint),
        },
    )
    return {"exportLogId": export["id"], "export": tk.out("export_logs", export)}


# --------------------------------------------------------------------------- schedules
def _duration_hours(text: Any, field: str) -> float:
    match = re.fullmatch(r"PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+)M)?(?:(\d+)S)?", str(text or "").strip().upper())
    if not match or not any(match.groups()):
        raise validation_error(f"{field} must be an ISO 8601 duration such as PT8H or PT7H30M.", field=field)
    return float(match.group(1) or 0) + int(match.group(2) or 0) / 60 + int(match.group(3) or 0) / 3600


def _time_of_day(text: Any, field: str) -> str:
    value = str(text or "").strip()
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?", value):
        raise validation_error(f"{field} must be a time written HH:MM:SS.", field=field)
    return value if len(value) == 8 else f"{value}:00"


def _hours_between(start: str, end: str) -> float:
    first, last = (int(part[0:2]) * 3600 + int(part[3:5]) * 60 + int(part[6:8]) for part in (start, end))
    return (last - first) / 3600


def _schedule_parts(arrangement: str, day_schedules: list[dict[str, Any]] | None, breaks: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Day settings and breaks the way the data stores them (``from_`` becomes ``from``), plus the weekly hours."""
    parts: dict[str, Any] = {}
    if day_schedules is not None:
        days, hours, seen = [], 0.0, set()
        for item in day_schedules:
            day = item.get("day")
            if day not in DAYS:
                raise validation_error(f"daySchedules: day must be one of {', '.join(DAYS)}.", field="daySchedules")
            if day in seen:
                raise validation_error(f"daySchedules lists {day} more than once.", field="daySchedules")
            seen.add(day)
            if arrangement == "FIXED":
                start, end = _time_of_day(item.get("from_", item.get("from")), "daySchedules.from_"), _time_of_day(item.get("to"), "daySchedules.to")
                if end <= start:
                    raise validation_error(f"daySchedules: on {day} 'to' must be later than 'from_'.", field="daySchedules")
                days.append({"day": day, "from": start, "to": end})
                hours += _hours_between(start, end)
            else:
                hours += _duration_hours(item.get("duration"), "daySchedules.duration")
                days.append({"day": day, "duration": str(item["duration"]).strip().upper()})
        parts["daySchedules"] = sorted(days, key=lambda entry: DAYS.index(entry["day"]))
        parts["weeklyHours"] = round(hours, 2)
    if breaks is not None:
        stored = []
        for item in breaks:
            _duration_hours(item.get("duration"), "breaks.duration")
            entry: dict[str, Any] = {"id": item.get("id"), "name": item.get("name"), "duration": str(item["duration"]).strip().upper()}
            if item.get("allowToBeTakenFromTo"):
                entry["allowToBeTakenFromTo"] = True
                entry["from"] = _time_of_day(item.get("from_", item.get("from")), "breaks.from_")
                entry["to"] = _time_of_day(item.get("to"), "breaks.to")
            stored.append(entry)
        parts["breaks"] = stored
    return parts


def create_schedule(tk, **arguments: Any) -> dict[str, Any]:
    """Create a work schedule; the weekly hours are worked out from the days."""
    arrangement = tk.spelled("schedules", "workArrangement", arguments.get("workArrangement"))
    parts = _schedule_parts(arrangement, arguments.get("daySchedules") or [], arguments.get("breaks") or [])
    schedule = tk.default({**arguments, "daySchedules": parts["daySchedules"], "breaks": parts["breaks"]})["schedule"]
    stored = tk.update("schedules", schedule["id"], {"weeklyHours": parts["weeklyHours"], "autoDeductions": [], "locations": []}, touch=False)
    return {"schedule": tk.out("schedules", stored)}


def update_schedule(tk, schedule_id: str, **changes: Any) -> dict[str, Any]:
    """Change a work schedule. Changing the work arrangement needs new day settings in the same call."""
    current = tk.require("schedules", schedule_id, label="schedule")
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes:
        raise validation_error("Provide at least one field to change on the schedule.")
    arrangement = tk.spelled("schedules", "workArrangement", changes.get("workArrangement") or current.get("workArrangement"))
    if arrangement != current.get("workArrangement") and "daySchedules" not in changes:
        raise validation_error("Changing workArrangement needs daySchedules for the new arrangement in the same call.", field="daySchedules")
    parts = _schedule_parts(arrangement, changes.get("daySchedules"), changes.get("breaks"))
    tk.default({"schedule_id": schedule_id, **changes, **{key: parts[key] for key in ("daySchedules", "breaks") if key in parts}})
    if "weeklyHours" in parts:
        tk.update("schedules", current["id"], {"weeklyHours": parts["weeklyHours"]}, touch=False)
    return {"schedule": tk.out("schedules", tk.require("schedules", current["id"]))}
