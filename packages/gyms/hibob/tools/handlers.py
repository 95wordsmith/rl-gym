"""Tools of the HiBob gym.

How this file came to be: the gym was imported from the *published definitions* of 129 tools (names,
descriptions, parameters) and one seed database. The code of the original tool server was not available,
so what each tool does is a reconstruction from those definitions and from the data. Where the
definitions leave something open, the choice made here is written down in import.json ("behaviour").

House rules every tool follows
------------------------------
* **Who acts.** The acting user is a *service user* (the descriptions name the header
  ``X-Hibob-User-Token: Service user token``). What it may do comes from its permission group; the
  platform checks the permissions a tool declares, and a few tools check more in here (a category of an
  employee record, private time off).
* **IDs.** Employee IDs are the numbers of the ``people`` table; a tool accepts them as number or text and
  returns them as text, as HiBob does. An ID that names nothing is ``NOT_FOUND``.
* **Soft delete.** Table entries of an employee (work, employment, salary, equity, ...) are never
  removed: ``soft_delete`` is set and the entry no longer shows. A deleted entry is ``NOT_FOUND``.
* **Nothing leaves the database.** No e-mail is sent, no file or image is fetched, no job runs in the
  background. A tool records what the database can record and says so in its result.
* **Secrets.** Service-user tokens are never read. Bank account numbers and IBANs are stored but only
  ever shown masked (last four characters).
* A tool that fails changes nothing: everything is checked before the first write.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from typing import Any

from rlgym_sdk import conflict, invalid_transition, not_found, permission_denied, validation_error

DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CURRENCY = re.compile(r"^[A-Z]{3}$")
NAME_PUNCTUATION = " ^`-:,.\\/'\""
HOURLY_TYPES = ("hours", "differentDayDurations", "hoursOnRange", "specificHoursDayDurations", "differentSpecificHoursDayDurations")
NOT_SENT = "Recorded in the database only: this environment sends no e-mail and calls no outside service."


# =========================================================================== shared helpers
def _json(value: Any, default: Any = None) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, what: str) -> int:
    if isinstance(value, bool):
        raise validation_error(f"{what} must be a whole number.", value=value)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    text = str(value).strip()
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    raise validation_error(f"{what} must be a whole number.", value=value)


def _number(value: Any, what: str) -> float:
    if isinstance(value, bool):
        raise validation_error(f"{what} must be a number.", value=value)
    if isinstance(value, (int, float)):
        return value
    try:
        return float(str(value).strip())
    except ValueError:
        raise validation_error(f"{what} must be a number.", value=value) from None


def _day(value: Any, name: str, *, required: bool = True) -> str | None:
    if value is None or value == "":
        if required:
            raise validation_error(f"{name} is required (YYYY-MM-DD).", field=name)
        return None
    text = str(value)
    try:
        if not DAY.match(text):
            raise ValueError
        date.fromisoformat(text)
    except ValueError:
        raise validation_error(f"{name}: Input should be a valid date, expected format: YYYY-MM-DD", field=name, value=value) from None
    return text


def _d(stamp: Any) -> str | None:
    """The date part of a stored time stamp."""
    return str(stamp)[:10] if stamp else None


def _text(value: Any, name: str, *, required: bool = True, limit: int | None = None) -> str | None:
    if value is None:
        if required:
            raise validation_error(f"{name} is required.", field=name)
        return None
    if not isinstance(value, str) or not value.strip():
        raise validation_error(f"{name} cannot be empty.", field=name)
    text = value.strip()
    if limit and len(text) > limit:
        raise validation_error(f"{name} can have at most {limit} characters.", field=name)
    return text


def _unwrap(value: Any) -> Any:
    """HiBob wraps field values as {"value": x}; a bare value is accepted too."""
    return value["value"] if isinstance(value, dict) and set(value) == {"value"} else value


def _has(tk: Any, permission: str) -> bool:
    return tk.ctx.principal.has(permission)


def _need(tk: Any, permission: str, what: str) -> None:
    if not _has(tk, permission):
        raise permission_denied(f"{what} needs the permission {permission}.", missing_permissions=[permission], role=tk.ctx.principal.role)


def _actor(tk: Any) -> str:
    """Name of the acting user, for 'who did it' columns."""
    principal = tk.ctx.principal
    return str(principal.record.get("name") or principal.record.get("display_name") or principal.user_ref)


def _actor_ref(tk: Any) -> str:
    principal = tk.ctx.principal
    return str(principal.user_id) if principal.table == "people" else f"service_user:{principal.user_id}"


def _person(tk: Any, ident: Any, what: str = "Employee") -> dict[str, Any]:
    row = tk.get("people", _as_int(ident, f"{what} ID"))
    if row is None:
        raise not_found(what, ident)
    return row


def _lifecycle(person: dict[str, Any]) -> dict[str, Any]:
    return dict(_json(person.get("lifecycle"), {}) or {})


def _is_active(person: dict[str, Any]) -> bool:
    """Everybody who is not terminated: an invited employee, or one whose invitation was revoked, is still an employee."""
    return _lifecycle(person).get("status") != "terminated"


def _details(tk: Any, table: str, entry_id: Any) -> dict[str, Any]:
    row = tk.db.one("SELECT details FROM entry_details WHERE table_name = :t AND entry_id = :i", t=table, i=str(entry_id))
    return dict(_json(row["details"], {}) or {}) if row else {}


def _set_details(tk: Any, table: str, entry_id: Any, values: dict[str, Any], *, replace: bool = False) -> dict[str, Any]:
    """Keep what a table has no column for (reason, custom columns, ...) next to the entry. ``None`` removes a key."""
    merged = {key: value for key, value in {**({} if replace else _details(tk, table, entry_id)), **values}.items() if value is not None}
    where = {"t": table, "i": str(entry_id)}
    exists = tk.db.exists("SELECT 1 FROM entry_details WHERE table_name = :t AND entry_id = :i", **where)
    if not merged:
        if exists:
            tk.db.execute("DELETE FROM entry_details WHERE table_name = :t AND entry_id = :i", **where)
        return {}
    text = json.dumps(merged, ensure_ascii=False, sort_keys=True)
    if exists:
        tk.db.execute("UPDATE entry_details SET details = :d, updated_at = :n WHERE table_name = :t AND entry_id = :i", d=text, n=tk.now(), **where)
    else:
        tk.db.insert("entry_details", {"table_name": table, "entry_id": str(entry_id), "details": text, "updated_at": tk.now()})
    return merged


def _limit(value: Any, default: int, maximum: int, name: str = "limit") -> int:
    if value is None:
        return default
    number = _as_int(value, name)
    if not 1 <= number <= maximum:
        raise validation_error(f"{name} must be between 1 and {maximum}.", field=name, value=value)
    return number


def _page(rows: list[Any], limit: int, cursor: Any) -> tuple[list[Any], str | None]:
    """Cut one page. The cursor is the position of the next row, as text."""
    if cursor in (None, "", "0", 0):
        start = 0
    elif str(cursor).isdigit():
        start = int(str(cursor))
    else:
        raise validation_error("cursor is not valid: pass the cursor of the previous response.", cursor=cursor)
    return rows[start : start + limit], (str(start + limit) if start + limit < len(rows) else None)


def _after(rows: list[dict[str, Any]], limit: int, cursor: Any) -> tuple[list[dict[str, Any]], str | None]:
    """Goal-style paging: the cursor is the ID of the last item already returned."""
    last = 0 if cursor in (None, "", "0", 0) else _as_int(cursor, "cursor")
    rest = [row for row in rows if row["id"] > last]
    return rest[:limit], (str(rest[limit - 1]["id"]) if len(rest) > limit else None)


def _readable(value: Any) -> Any:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, dict):
        return value.get("displayName") or value.get("name") or json.dumps(value, ensure_ascii=False)
    return None if value is None else str(value)


def _site(tk: Any, site: Any = None, site_id: Any = None, *, required: bool = True) -> dict[str, Any] | None:
    """A site by ID (wins) or by name. A site that is not registered is refused."""
    if site_id is not None:
        row = tk.get("sites", _as_int(site_id, "siteId"))
        if row is None:
            raise validation_error(f"Site with ID {site_id} does not exist in the sites table. Register the site first.", field="siteId")
        return row
    if site is None:
        if required:
            raise validation_error("A site is required: give site (its name) or siteId.", field="site")
        return None
    name = _text(site, "site")
    row = tk.db.one("SELECT * FROM sites WHERE lower(name) = lower(:n) ORDER BY id LIMIT 1", n=name)
    if row is None:
        raise validation_error(f"Site '{name}' does not exist in the sites table. Register the site first.", field="site", available=[item["name"] for item in tk.db.query("SELECT name FROM sites ORDER BY id")])
    return row


# =========================================================================== time off
def _policy_type(tk: Any, name: Any) -> dict[str, Any]:
    text = _text(name, "policy type")
    row = tk.db.one("SELECT * FROM policy_types WHERE lower(name) = lower(:n) OR lower(custom_name) = lower(:n) ORDER BY id LIMIT 1", n=text)
    if row is None:
        raise not_found("Policy type", name, available=[item["name"] for item in tk.db.query("SELECT name FROM policy_types ORDER BY id")])
    return row


def _policy_type_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "name": row["name"], "description": row.get("description"), "unit": row.get("unit"), "visibility": row.get("visibility"), "customName": row.get("custom_name"), "createdDate": row.get("created_date"), "updatedDate": row.get("updated_date")}


def get_policy_type_names(tk):
    return {"policyTypes": [row["name"] for row in tk.db.query("SELECT name FROM policy_types ORDER BY id")]}


def get_policy_type_details(tk, policy_type):
    return _policy_type_out(_policy_type(tk, policy_type))


def get_reason_codes(tk, policy_type):
    kind = _policy_type(tk, policy_type)
    rows = tk.find("reason_codes", {"policy_type_id": kind["id"]}, order="id")
    return {"policyType": kind["name"], "reasonCodes": [{"id": row["id"], "code": row["code"], "description": row.get("description"), "status": "active" if row.get("is_active") else "inactive"} for row in rows]}


def add_reason_codes(tk, policyType, reasonCodes):
    kind = _policy_type(tk, policyType)
    if not isinstance(reasonCodes, list) or not reasonCodes:
        raise validation_error("reasonCodes must be a list with at least one code.", field="reasonCodes")
    codes = [_text(code, "reason code", limit=200) for code in reasonCodes]
    lowered = [code.lower() for code in codes]
    repeated = sorted({code for code in codes if lowered.count(code.lower()) > 1})
    if repeated:
        raise validation_error("The request repeats a reason code.", duplicates=repeated)
    existing = {str(row["code"]).lower() for row in tk.find("reason_codes", {"policy_type_id": kind["id"]})}
    taken = [code for code in codes if code.lower() in existing]
    if taken:
        raise conflict(f"Reason code(s) already exist for policy type {kind['name']}: {', '.join(taken)}.", existing=taken)
    created = [tk.insert("reason_codes", {"policy_type_id": kind["id"], "code": code, "description": code, "is_active": True, "created_date": tk.now("reason_codes", "created_date")}) for code in codes]
    return {"reasonCodes": [{"id": row["id"], "displayName": row["code"]} for row in created]}


def _allowance(policy: dict[str, Any]) -> float | None:
    rate = policy.get("accrual_rate")
    if rate is None:
        return None
    per_year = {"monthly": 12, "yearly": 1, "annual": 1, "annually": 1, "quarterly": 4, "weekly": 52}.get(str(policy.get("accrual_period") or "").lower())
    return round(float(rate) * per_year, 2) if per_year else None


def get_policies(tk, policyName):
    name = _text(policyName, "policyName")
    row = tk.db.one("SELECT * FROM policies WHERE lower(name) = lower(:n) ORDER BY id LIMIT 1", n=name)
    if row is None:
        raise not_found("Policy", policyName, available=[item["name"] for item in tk.db.query("SELECT name FROM policies ORDER BY id")])
    kind = tk.get("policy_types", row["policy_type_id"]) or {}
    return {
        "name": row["name"], "policyType": kind.get("name"), "description": row.get("description"), "unit": kind.get("unit"),
        "allowance": _allowance(row), "accrualRate": row.get("accrual_rate"), "accrualPeriod": row.get("accrual_period"),
        "maxBalance": row.get("max_balance"), "carryoverLimit": row.get("carryover_limit"), "yosIncrease": _json(row.get("yos_increase"), []),
        "isActive": bool(row.get("is_active")),
        # The data holds no value for these published fields.
        "minBalance": None, "minTimeOffRequestDuration": None, "bookingWorkDaysOnly": None, "approvalRequired": None,
    }


def get_policy_names(tk, policy_type):
    kind = _policy_type(tk, policy_type)
    return {"policyType": kind["name"], "policies": [row["name"] for row in tk.find("policies", {"policy_type_id": kind["id"], "is_active": True}, order="id")]}


def _request_out(tk: Any, row: dict[str, Any], *, brief: bool = False) -> dict[str, Any]:
    person = tk.get("people", row["person_id"]) or {}
    kind = tk.get("policy_types", row["policy_type_id"]) or {}
    extra = _details(tk, "timeoff_requests", row["id"])
    range_type = row.get("request_range_type") or "days"
    out: dict[str, Any] = {
        "requestId": row["id"], "employeeId": str(row["person_id"]), "employeeDisplayName": person.get("display_name"), "employeeEmail": person.get("email"),
        "policyTypeDisplayName": kind.get("name"), "requestRangeType": range_type, "type": range_type,
        "startDate": _d(row.get("start_date")), "endDate": _d(row.get("end_date")), "status": row.get("status"),
    }
    if range_type == "days":
        out["startDatePortion"] = extra.get("startDatePortion") or row.get("portion") or "all_day"
        out["endDatePortion"] = extra.get("endDatePortion") or row.get("portion") or "all_day"
    for key in ("hours", "minutes", "durations", "dayPortion", "dailyHours", "dailyMinutes", "localStartTime", "localEndTime"):
        if key in extra:
            out[key] = extra[key]
    if brief:
        return out
    code = tk.get("reason_codes", row["reason_code_id"]) if row.get("reason_code_id") is not None else None
    out.update({
        "totalDuration": row.get("days_requested"), "durationUnit": kind.get("unit"), "description": row.get("reason"),
        "reasonCode": {"id": code["id"], "code": code["code"]} if code else None,
        "approvedBy": row.get("approved_by"), "approvedDate": row.get("approved_date"),
        "createdOn": row.get("created_date"), "submittedDate": row.get("submitted_date"), "updatedOn": row.get("updated_date"),
        "cancelledBy": extra.get("cancelledBy"), "cancelledDate": extra.get("cancelledDate"),
    })  # fmt: skip
    return out


def _span(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def _day_hours(tk: Any, person_id: int) -> float:
    """Length of the person's working day: a fifth of the weekly hours of the current employment entry (8 when unknown)."""
    row = tk.db.one("SELECT weekly_hours FROM employment_history WHERE employee_id = :p AND is_current = 1 AND soft_delete = 0 ORDER BY id DESC LIMIT 1", p=person_id)
    weekly = (row or {}).get("weekly_hours")
    return float(weekly) / 5 if weekly else 8.0


def _clock_minutes(value: Any, name: str) -> int:
    if not isinstance(value, str) or not CLOCK.match(value):
        raise validation_error(f"{name} must be a time in HH:MM:SS format.", field=name, value=value)
    parts = [int(part) for part in value.split(":")]
    return parts[0] * 60 + parts[1]


def _hm(hours: Any, minutes: Any, names: tuple[str, str], *, top: int | None = 24) -> float:
    """Hours and minutes of one day as hours; minutes are 0-59 and a day has at most 24 hours."""
    if hours is None or minutes is None:
        raise validation_error(f"{names[0]} and {names[1]} are both required for this request type.")
    whole, part = _as_int(hours, names[0]), _as_int(minutes, names[1])
    if whole < 0:
        raise validation_error(f"{names[0]} must be 0 or more.", field=names[0])
    if not 0 <= part <= 59:
        raise validation_error(f"{names[1]} must be between 0 and 59.", field=names[1], value=minutes)
    total = whole + part / 60
    if total > 24:
        raise validation_error("The time of one day cannot exceed 24 hours.", hours=whole, minutes=part)
    if total == 0:
        raise validation_error("The requested time cannot be zero.")
    return total


def _use_balance(tk: Any, person_id: int, policy_type_id: int, year: int, amount: float) -> None:
    """Book taken time on the year's balance (a negative amount gives it back). No balance row, nothing to book."""
    row = tk.db.one("SELECT * FROM timeoff_balances WHERE person_id = :p AND policy_type_id = :t AND year = :y ORDER BY id LIMIT 1", p=person_id, t=policy_type_id, y=year)
    if row is not None:
        tk.update("timeoff_balances", row["id"], {"used": round(float(row.get("used") or 0) + amount, 4), "balance": round(float(row.get("balance") or 0) - amount, 4)})


def submit_timeoff_request(tk, id, requestRangeType, policyType, startDate, endDate=None, startDatePortion=None, endDatePortion=None, hours=None, minutes=None, durations=None, dayPortion=None, dailyHours=None, dailyMinutes=None, localStartTime=None, localEndTime=None, skipManagerApproval=False, approver=None, description=None, reasonCode=None):  # noqa: A002
    person = _person(tk, id)
    if _lifecycle(person).get("status") == "terminated":
        raise validation_error(f"Person with ID {person['id']} is terminated and cannot request time off.")
    kind = _policy_type(tk, policyType)
    start = _day(startDate, "startDate")
    end = _day(endDate, "endDate", required=requestRangeType != "hours") or start
    if start < tk.today():
        raise validation_error("Dates must be today or in the future.", field="startDate", today=tk.today())
    if end < start:
        raise validation_error("endDate cannot be before startDate.", field="endDate")
    day_hours = _day_hours(tk, person["id"])
    days = _span(start, end)
    extra: dict[str, Any] = {}
    portion = None
    if requestRangeType == "days":
        if startDatePortion not in ("all_day", "afternoon") or endDatePortion not in ("all_day", "morning"):
            raise validation_error("A 'days' request needs startDatePortion ('all_day' or 'afternoon') and endDatePortion ('all_day' or 'morning').")
        if days == 1 and startDatePortion == "afternoon" and endDatePortion == "morning":
            raise validation_error("A one-day request cannot start in the afternoon and end in the morning.")
        amount_days = days - (0.5 if startDatePortion == "afternoon" else 0) - (0.5 if endDatePortion == "morning" else 0)
        amount_hours = amount_days * day_hours
        extra = {"startDatePortion": startDatePortion, "endDatePortion": endDatePortion}
        portion = "all_day" if startDatePortion == endDatePortion == "all_day" else ("afternoon" if days == 1 and startDatePortion == "afternoon" else ("morning" if days == 1 and endDatePortion == "morning" else "mixed"))
    elif requestRangeType == "hours":
        if end != start:
            raise validation_error("For an 'hours' request endDate must equal startDate.", field="endDate")
        amount_hours = _hm(hours, minutes, ("hours", "minutes"))
        extra = {"hours": int(hours), "minutes": int(minutes)}
    elif requestRangeType == "portionOnRange":
        if dayPortion not in ("morning", "afternoon"):
            raise validation_error("A 'portionOnRange' request needs dayPortion ('morning' or 'afternoon').", field="dayPortion")
        amount_hours = days * 0.5 * day_hours
        extra, portion = {"dayPortion": dayPortion}, dayPortion
    elif requestRangeType == "hoursOnRange":
        amount_hours = _hm(dailyHours, dailyMinutes, ("dailyHours", "dailyMinutes")) * days
        extra = {"dailyHours": int(dailyHours), "dailyMinutes": int(dailyMinutes)}
    elif requestRangeType == "specificHoursDayDurations":
        length = _clock_minutes(localEndTime, "localEndTime") - _clock_minutes(localStartTime, "localStartTime")
        if length <= 0:
            raise validation_error("localEndTime must be after localStartTime.")
        amount_hours = length / 60 * days
        extra = {"localStartTime": localStartTime, "localEndTime": localEndTime}
    elif requestRangeType in ("differentDayDurations", "differentSpecificHoursDayDurations"):
        if not isinstance(durations, list) or not durations:
            raise validation_error(f"A '{requestRangeType}' request needs durations: one entry per day.", field="durations")
        amount_hours, seen = 0.0, set()
        for index, item in enumerate(durations):
            if not isinstance(item, dict):
                raise validation_error(f"durations[{index}] must be an object.")
            day = _day(item.get("date"), f"durations[{index}].date")
            if not start <= day <= end or day in seen:
                raise validation_error(f"durations[{index}].date must be a day of the request, named once.", value=day)
            seen.add(day)
            if requestRangeType == "differentDayDurations":
                amount_hours += _hm(item.get("hours"), item.get("minutes"), (f"durations[{index}].hours", f"durations[{index}].minutes"))
                continue
            shape = item.get("dayDuration")
            if not isinstance(shape, dict) or shape.get("dayDurationType") not in ("specificHoursDayDuration", "portionDayDuration"):
                raise validation_error(f"durations[{index}].dayDuration needs dayDurationType 'specificHoursDayDuration' or 'portionDayDuration'.")
            if shape["dayDurationType"] == "specificHoursDayDuration":
                length = _clock_minutes(shape.get("localEndTime"), f"durations[{index}].dayDuration.localEndTime") - _clock_minutes(shape.get("localStartTime"), f"durations[{index}].dayDuration.localStartTime")
                if length <= 0:
                    raise validation_error(f"durations[{index}]: localEndTime must be after localStartTime.")
                amount_hours += length / 60
            elif shape.get("portion") not in ("all_day", "vacant"):
                raise validation_error(f"durations[{index}].dayDuration.portion must be 'all_day' or 'vacant'.")
            elif shape["portion"] == "all_day":
                amount_hours += day_hours
        if amount_hours <= 0:
            raise validation_error("The requested time cannot be zero.")
        extra = {"durations": durations}
    else:
        raise validation_error(f"Unknown requestRangeType {requestRangeType!r}.", field="requestRangeType")
    amount = round(amount_hours if kind.get("unit") == "hours" else amount_hours / day_hours, 2)
    code = None
    if reasonCode is not None:
        code = tk.get("reason_codes", _as_int(reasonCode, "reasonCode"))
        if code is None or code["policy_type_id"] != kind["id"] or not code.get("is_active"):
            raise validation_error(f"Reason code {reasonCode} is not an active reason code of policy type {kind['name']}.", field="reasonCode")
    approved_by = None
    if skipManagerApproval:
        if not _has(tk, "timeoff:skip_approval"):
            raise permission_denied("skipManagerApproval is for administrators only.", missing_permissions=["timeoff:skip_approval"], role=tk.ctx.principal.role)
        if approver is not None:
            approved_by = _person(tk, approver, "Approver")["email"]
    elif approver is not None:
        raise validation_error("approver can only be given together with skipManagerApproval.", field="approver")
    clash = tk.db.one("SELECT id FROM timeoff_requests WHERE person_id = :p AND status IN ('pending', 'approved') AND substr(start_date, 1, 10) <= :e AND substr(end_date, 1, 10) >= :s ORDER BY id LIMIT 1", p=person["id"], s=start, e=end)
    if clash is not None:
        raise conflict(f"The employee already has a time off request ({clash['id']}) in that period.", request_id=clash["id"])
    now = tk.now("timeoff_requests", "created_date")
    status = "approved" if skipManagerApproval else "pending"
    row = tk.insert("timeoff_requests", {
        "person_id": person["id"], "policy_type_id": kind["id"], "request_range_type": requestRangeType,
        "start_date": f"{start}T00:00:00.000000", "end_date": f"{end}T23:59:59.000000", "days_requested": amount, "portion": portion, "status": status,
        "reason": description, "reason_code_id": code["id"] if code else None, "approved_by": approved_by, "approved_date": now if skipManagerApproval else None,
        "created_date": now, "updated_date": now, "submitted_date": now,
    })  # fmt: skip
    if extra:
        _set_details(tk, "timeoff_requests", row["id"], extra)
    if status == "approved":
        _use_balance(tk, person["id"], kind["id"], int(start[:4]), amount)
    return {"id": row["id"], "request_id": row["id"], "status": status, "request": _request_out(tk, row)}


def _request(tk: Any, person_id: Any, request_id: Any) -> dict[str, Any]:
    person = _person(tk, person_id, "Person")
    row = tk.get("timeoff_requests", _as_int(request_id, "request_id"))
    if row is None or row["person_id"] != person["id"]:
        raise not_found("Time off request", request_id, person_id=person["id"])
    return row


def get_timeoff_request(tk, id, request_id):  # noqa: A002
    return _request_out(tk, _request(tk, id, request_id))


def cancel_timeoff_request(tk, id, request_id):  # noqa: A002
    row = _request(tk, id, request_id)
    if row["status"] not in ("pending", "approved"):
        raise invalid_transition(f"Time off request {row['id']} is {row['status']} and cannot be cancelled.", current_status=row["status"])
    tk.update("timeoff_requests", row["id"], {"status": "cancelled", "updated_date": tk.now("timeoff_requests", "updated_date")})
    _set_details(tk, "timeoff_requests", row["id"], {"cancelledBy": _actor(tk), "cancelledDate": tk.now()})
    if row["status"] == "approved":
        _use_balance(tk, row["person_id"], row["policy_type_id"], int(str(row["start_date"])[:4]), -float(row.get("days_requested") or 0))
    return {"request_id": row["id"], "status": "cancelled", "cancelledBy": _actor(tk), "message": f"Time off request {row['id']} was cancelled."}


def _moment(value: Any, name: str) -> datetime:
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        raise validation_error(f"{name} must be an ISO 8601 date or date-time.", field=name, value=value) from None
    return moment.replace(tzinfo=None)  # stored time stamps carry no zone; they are read as UTC


def get_request_changes(tk, since, to=None, includePending=False):
    today = date.fromisoformat(tk.today())
    start = _moment(since, "since")
    if start.date() < today - timedelta(days=183):
        raise validation_error("since must not be more than 6 months in the past.", field="since", earliest=str(today - timedelta(days=183)))
    if to is None:
        end = datetime.combine(today, datetime.max.time())
    else:
        end = _moment(to, "to")
        if len(str(to)) <= 10:
            end = datetime.combine(end.date(), datetime.max.time())
        if end < start:
            raise validation_error("to cannot be before since.", field="to")
        if end.date() > start.date() + timedelta(days=183):
            raise validation_error("to must be within 6 months of since.", field="to")
    changes = []
    for row in tk.db.query("SELECT * FROM timeoff_requests ORDER BY COALESCE(updated_date, created_date), id"):
        changed = _moment(row.get("updated_date") or row.get("created_date"), "change date")
        kind = {"approved": "Created", "pending": "Pending", "cancelled": "Canceled", "canceled": "Canceled", "deleted": "Deleted"}.get(str(row.get("status")))
        if kind is None or not start <= changed <= end or (kind == "Pending" and not includePending):
            continue
        changes.append({"changeType": kind, "changeDate": row.get("updated_date") or row.get("created_date"), **_request_out(tk, row)})
    return {"changes": changes}


def _outs(tk: Any, first: str, last: str, *, hourly: bool, private: bool, pending: bool, site_id: int | None = None) -> list[dict[str, Any]]:
    if private:
        _need(tk, "timeoff_private:view", "Seeing who is out because of a private policy")
    found = []
    rows = tk.db.query(
        "SELECT r.*, t.visibility AS visibility FROM timeoff_requests r JOIN policy_types t ON t.id = r.policy_type_id "
        "WHERE substr(r.start_date, 1, 10) <= :last AND substr(r.end_date, 1, 10) >= :first ORDER BY r.start_date, r.id",
        first=first, last=last,
    )  # fmt: skip
    for row in rows:
        if row["status"] != "approved" and not (pending and row["status"] == "pending"):
            continue
        if (row.get("request_range_type") in HOURLY_TYPES and not hourly) or (row.get("visibility") != "public" and not private):
            continue
        person = tk.get("people", row["person_id"])
        if person is None or not _is_active(person):
            continue
        if site_id is not None and not tk.db.exists("SELECT 1 FROM works WHERE person_id = :p AND is_current = 1 AND soft_delete = 0 AND site_id = :s", p=person["id"], s=site_id):
            continue
        found.append(_request_out(tk, row, brief=True))
    return found


def get_whosout(tk, to, includeHourly=False, includePrivate=False, includePending=False, includeWorkingRequests=True, include_private=False, **period):
    first, last = _day(period.get("from"), "from"), _day(to, "to")
    if last < first:
        raise validation_error("to cannot be before from.", field="to")
    return {"outs": _outs(tk, first, last, hourly=bool(includeHourly), private=bool(includePrivate or include_private), pending=bool(includePending))}


def get_out_today(tk, today=None, includeHourly=False, includePrivate=False, siteId=None):
    day = _day(today, "today", required=False) or tk.today()
    if siteId is not None and tk.get("sites", _as_int(siteId, "siteId")) is None:
        raise not_found("Site", siteId)
    return {"date": day, "outs": _outs(tk, day, day, hourly=bool(includeHourly), private=bool(includePrivate), pending=False, site_id=siteId)}


def _balance_row(tk: Any, person: dict[str, Any], kind: dict[str, Any], year: int) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM timeoff_balances WHERE person_id = :p AND policy_type_id = :t AND year = :y ORDER BY id LIMIT 1", p=person["id"], t=kind["id"], y=year)
    if row is None:
        raise not_found("Time off balance", f"{person['id']}/{kind['name']}/{year}", message=f"Employee {person['id']} has no {kind['name']} balance for {year}.")
    return row


def get_balance(tk, id, policyType, date):  # noqa: A002
    person, kind, day = _person(tk, id), _policy_type(tk, policyType), _day(date, "date")
    row = _balance_row(tk, person, kind, int(day[:4]))
    policy = tk.first("policies", {"policy_type_id": kind["id"], "is_active": True}, order="id")
    balance = float(row.get("balance") or 0)
    return {
        "employeeId": str(person["id"]), "policy": policy["name"] if policy else None, "policyType": kind["name"], "unit": kind.get("unit"),
        "pointInTime": day, "year": row["year"], "totalBalanceAsOfDate": balance, "totalRoundedBalanceAsOfDate": round(balance, 1),
        "totalAccrued": row.get("accrued"), "totalTaken": row.get("used"), "totalAdminAdjustments": row.get("adjusted"),
        "annualAllowance": _allowance(policy) if policy else None, "startingBalanceAsOf": f"{row['year']}-01-01",
        # The data keeps one balance per year, not a history: these published fields have no stored value.
        "startingBalance": None, "totalSystemAdjustments": None,
    }


def create_balance_adjustment(tk, id, adjustmentType, policyType, effectiveDate, amount, reason):  # noqa: A002
    person, kind, day = _person(tk, id), _policy_type(tk, policyType), _day(effectiveDate, "effectiveDate")
    if adjustmentType not in ("balance", "daysUsed"):
        raise validation_error("adjustmentType must be 'balance' or 'daysUsed'.", field="adjustmentType")
    value = _number(amount, "amount")
    if value == 0:
        raise validation_error("amount cannot be zero.", field="amount")
    why = _text(reason, "reason")
    row = _balance_row(tk, person, kind, int(day[:4]))
    created = tk.insert("timeoff_adjustments", {"person_id": person["id"], "policy_type_id": kind["id"], "adjustment_type": adjustmentType, "amount": value, "effective_date": day, "reason": why, "created_by": _actor(tk), "created_date": tk.now()})
    if adjustmentType == "balance":
        changes = {"adjusted": round(float(row.get("adjusted") or 0) + value, 4), "balance": round(float(row.get("balance") or 0) + value, 4)}
    else:
        changes = {"used": round(float(row.get("used") or 0) + value, 4), "balance": round(float(row.get("balance") or 0) - value, 4)}
    after = tk.update("timeoff_balances", row["id"], {**changes, "updated_date": tk.now("timeoff_balances", "updated_date")})
    return {"id": created["id"], "msg": "Balance adjustment created successfully.", "balance": {"year": after["year"], "accrued": after.get("accrued"), "used": after.get("used"), "adjusted": after.get("adjusted"), "balance": after.get("balance")}}


# =========================================================================== attendance
JAVA_TOKENS = (("yyyy", "%Y"), ("MM", "%m"), ("dd", "%d"), ("HH", "%H"), ("hh", "%I"), ("mm", "%M"), ("ss", "%S"), ("a", "%p"))


def _clock_format(pattern: Any) -> list[str]:
    if pattern is None:
        return ["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"]
    text = _text(pattern, "dateTimeFormat").replace("'T'", "T")
    for token, code in JAVA_TOKENS:
        text = text.replace(token, code)
    if re.search(r"(?<!%)[A-Za-z]{2,}", text.replace("T", "")):
        raise validation_error("dateTimeFormat can use yyyy, MM, dd, HH, hh, mm, ss and a.", field="dateTimeFormat", value=pattern)
    return [text]


def import_attendance_data(tk, importMethod, idType, requests, dateTimeFormat=None):
    if importMethod not in ("aggregate", "immediate"):
        raise validation_error("importMethod must be 'aggregate' or 'immediate'.", field="importMethod")
    if idType not in ("bobId", "email", "idInCompany") and not str(idType).startswith("/"):
        raise validation_error("idType must be 'bobId', 'email', 'idInCompany' or a custom field path starting with '/'.", field="idType")
    if not isinstance(requests, list) or not requests:
        raise validation_error("requests must hold at least one attendance event.", field="requests")
    layouts = _clock_format(dateTimeFormat)

    def moment(value: Any) -> datetime | None:
        for layout in layouts:
            try:
                return datetime.strptime(str(value), layout)
            except ValueError:
                continue
        return None

    total = imported = 0
    errors: list[str] = []
    rows: list[dict[str, Any]] = []
    for index, event in enumerate(requests):
        given = [key for key in ("clockIn", "clockOut") if event.get(key) not in (None, "")]
        total += len(given)
        ident = event.get("id")
        if idType == "bobId":
            person = tk.get("people", int(ident)) if str(ident).isdigit() else None
        elif idType == "email":
            person = tk.db.one("SELECT * FROM people WHERE lower(email) = lower(:e)", e=str(ident))
        elif idType == "idInCompany":
            person = tk.db.one("SELECT p.* FROM people p JOIN works w ON w.person_id = p.id WHERE w.is_current = 1 AND w.soft_delete = 0 AND CAST(w.employee_id_in_company AS TEXT) = :i ORDER BY p.id LIMIT 1", i=str(ident))
        else:
            person = None
        problem = None
        entry_type = event.get("entryType") or "work"
        clock_in, clock_out = (moment(event.get(key)) if key in given else None for key in ("clockIn", "clockOut"))
        if person is None:
            problem = f"no employee with {idType} '{ident}'" + (" (custom identifier fields are not part of this database)" if str(idType).startswith("/") else "")
        elif not given:
            problem = "neither clockIn nor clockOut was given"
        elif ("clockIn" in given and clock_in is None) or ("clockOut" in given and clock_out is None):
            problem = "a time stamp does not match the date-time format"
        elif clock_in is not None and clock_out is not None and clock_out < clock_in:
            problem = "clockOut must be greater than or equal to clockIn"
        elif entry_type == "break" and importMethod != "immediate":
            problem = "break entries are supported only with the 'immediate' import method"
        if problem:
            errors.append(f"requests[{index}] (id {ident}): {problem}")
            continue
        imported += len(given)
        rows.append({"employee_id": person["id"], "clock_in": clock_in.strftime("%Y-%m-%dT%H:%M:%S") if clock_in else None, "clock_out": clock_out.strftime("%Y-%m-%dT%H:%M:%S") if clock_out else None, "entry_type": entry_type})
    for row in rows:
        tk.insert("attendance_entries", {**row, "import_method": importMethod, "status": "imported" if importMethod == "immediate" else "awaiting_aggregation", "imported_by": _actor(tk), "created_at": tk.now()})
    result = {"status": "success" if not errors else ("failed" if imported == 0 else "partial_success"), "total": total, "imported": imported, "notImported": total - imported, "errors": errors}
    if importMethod == "aggregate" and imported:
        result["note"] = "The entries are stored with status 'awaiting_aggregation'; no aggregation job runs in this environment."
    return result


# =========================================================================== reports
#: The reports every HiBob account can run. The data holds no saved report definitions and no tool creates one,
#: so the reports offered are these standard ones; every row of a report is read from the employee records.
STANDARD_REPORTS = (
    {"id": 1, "name": "Employee Directory", "description": "Every active employee with e-mail address, job title, department and site.",
     "fields": ["root.id", "root.displayName", "root.email", "work.title", "work.department", "work.site"], "includeInactive": False},
    {"id": 2, "name": "Reporting Lines", "description": "Every active employee with their manager and the number of people who report to them.",
     "fields": ["root.id", "root.displayName", "work.title", "work.reportsTo", "work.isManager", "work.directReports"], "includeInactive": False},
    {"id": 3, "name": "Start Dates and Status", "description": "Every employee, inactive ones included, with start date, time in the company and status.",
     "fields": ["root.id", "root.displayName", "work.startDate", "work.tenureDuration", "root.status"], "includeInactive": True},
)  # fmt: skip


def _report(report_id: Any) -> dict[str, Any]:
    wanted = _as_int(report_id, "reportId")
    for report in STANDARD_REPORTS:
        if report["id"] == wanted:
            return report
    raise not_found("Report", report_id)


def _report_out(tk: Any, report: dict[str, Any]) -> dict[str, Any]:
    last = tk.db.one("SELECT * FROM report_runs WHERE report_id = :r AND status = 'completed' ORDER BY id DESC LIMIT 1", r=report["id"])
    return {**report, "type": "standard", "lastRun": _run_out(last, content=False) if last else None}


def _run_out(row: dict[str, Any], *, content: bool = True) -> dict[str, Any]:
    out = {"runId": row["id"], "reportId": row["report_id"], "fileName": row.get("file_name"), "format": row.get("format"), "status": row.get("status"), "rowCount": row.get("row_count"), "requestedBy": row.get("requested_by"), "createdAt": row.get("created_at"), "completedAt": row.get("completed_at")}  # fmt: skip
    if content:
        out["rows"] = _json(row.get("content"), [])
    return out


def _service_user_only(tk: Any) -> None:
    if tk.ctx.principal.table != "service_users":
        raise permission_denied("Report downloads are supported for service users only.")


def _run_report(tk: Any, report_id: Any, fmt: str, include_info: Any, locale: Any, human: Any) -> dict[str, Any]:
    _service_user_only(tk)
    report = _report(report_id)
    fields = [_field_path(path) for path in report["fields"]]
    rows = []
    for person in tk.db.query("SELECT * FROM people ORDER BY id"):
        if not report["includeInactive"] and not _is_active(person):
            continue
        parts = _employee_parts(tk, person)
        line = {}
        for category, name in fields:
            value = (parts.get(category) or {}).get(name)
            line[f"{category}.{name}"] = _readable(value) if human == "REPLACE" or fmt != "json" and isinstance(value, (list, dict, bool)) else value
        rows.append(line)
    now = tk.now()
    return tk.insert("report_runs", {
        "report_id": report["id"], "report_name": report["name"], "file_name": f"{report['name']}.{fmt}", "format": fmt, "status": "completed", "include_info": bool(include_info), "locale": locale,
        "human_readable": human, "row_count": len(rows), "content": rows, "requested_by": _actor(tk), "created_at": now, "completed_at": now,
    })  # fmt: skip


def read_company_reports(tk):
    return {"success": True, "reports": [_report_out(tk, report) for report in STANDARD_REPORTS]}


def download_report_by_id(tk, reportId, format="csv", includeInfo=False, locale=None, humanReadable=None):  # noqa: A002
    run = _run_report(tk, reportId, format, includeInfo, locale, humanReadable)
    return {"success": True, "run": _run_out(run), "note": "No file is stored in this environment and there is no download URL: the rows of the report are returned here."}


def generate_company_report_async(tk, reportId, format="csv", includeInfo=False, locale=None, humanReadable=None):  # noqa: A002
    run = _run_report(tk, reportId, format, includeInfo, locale, humanReadable)
    return {"success": True, "status": "completed", "run": _run_out(run, content=False), "location": f"/reports/runs/{run['id']}", "note": "No job runs in the background in this environment: the report run was completed at once. Read it with download_report_by_name."}  # fmt: skip


def download_report_by_name(tk, reportName):
    name = _text(reportName, "reportName")
    report = next((item for item in STANDARD_REPORTS if item["name"].lower() == name.lower()), None)
    if report is None:
        raise not_found("Report", reportName)
    run = tk.db.one("SELECT * FROM report_runs WHERE report_id = :r AND status = 'completed' ORDER BY id DESC LIMIT 1", r=report["id"])
    if run is None:
        raise not_found("Completed run of the report", reportName)
    return {"success": True, "run": _run_out(run)}


# =========================================================================== job ads
#: The data has no table of job ads. A job ad is therefore the public face of a position that is being recruited for:
#: a position that is not cancelled and whose recruitment status is "open". Everything shown is read from the position.
JOB_AD_FIELDS = ("id", "applyUrl", "title", "departmentId", "department", "employmentTypeId", "employmentType", "siteId", "site", "country", "languageCode", "description", "requirements", "responsibilities", "benefits", "postedAt")  # fmt: skip
JOB_AD_SQL = "SELECT * FROM positions WHERE lower(recruitmentStatus) = 'open' AND lower(COALESCE(status, '')) != 'cancelled' AND COALESCE(isActive, 1) = 1"


def _job_ad(tk: Any, position: dict[str, Any]) -> dict[str, Any]:
    site = tk.get("sites", position["site"]) if position.get("site") is not None else None
    department = _name_of(tk, "works", position.get("department"))
    item = tk.db.one("SELECT i.id FROM named_list_items i JOIN named_lists l ON l.id = i.list_id WHERE l.name = 'Departments' AND i.value = :v", v=department) if department else None
    opening = tk.db.one("SELECT MIN(createdAt) AS posted FROM position_openings WHERE positionId = :p AND lower(recruitmentStatus) = 'open'", p=position["id"])
    return {
        "id": f"job-{position['id']}", "applyUrl": None, "title": position.get("name"), "departmentId": item["id"] if item else None, "department": department,
        "employmentTypeId": None, "employmentType": position.get("employmentType"), "siteId": site["id"] if site else None, "site": site["name"] if site else None,
        "country": site.get("country") if site else None, "languageCode": "en", "description": position.get("description"), "requirements": None, "responsibilities": None,
        "benefits": None, "postedAt": (opening or {}).get("posted") or position.get("createdAt"),
    }  # fmt: skip


def _path_field(path: Any, prefix: str, known: dict[str, Any], what: str = "Field") -> str:
    text = str(path)
    name = text[len(prefix) :] if text.startswith(prefix) else None
    if name is None or name not in known:
        raise validation_error(f"{what} {text!r} is not valid: use {prefix}<name> with one of {', '.join(sorted(known))}.", value=text)
    return name


def read_all_active_job_ads(tk, fields, filters, preferredLanguage=None):
    if not isinstance(fields, list) or not fields:
        raise validation_error("fields must include at least one /jobAd field.", field="fields")
    known = dict.fromkeys(JOB_AD_FIELDS)
    names = [_path_field(path, "/jobAd/", known) for path in fields]
    ads = [_job_ad(tk, position) for position in tk.db.query(JOB_AD_SQL + " ORDER BY id")]
    for index, item in enumerate(filters or []):
        name = _path_field(item.get("fieldId"), "/jobAd/", known, f"filters[{index}].fieldId")
        values = {str(value) for value in item.get("values") or []}
        if not values:
            raise validation_error(f"filters[{index}].values must include at least one value.")
        operator = item.get("operator")
        if operator in ("equals", "in"):
            ads = [ad for ad in ads if str(ad.get(name)) in values]
        elif operator in ("notEquals", "notEqual", "notIn"):
            ads = [ad for ad in ads if str(ad.get(name)) not in values]
        else:
            raise validation_error(f"filters[{index}].operator must be equals, notEquals, in or notIn.", value=operator)
    ads.sort(key=lambda ad: str(ad.get("postedAt") or ""), reverse=True)
    return {"success": True, "count": len(ads), "job_ads": [{name: ad.get(name) for name in names} for ad in ads]}


def read_job_ads_by_id(tk, id, preferredLanguage=None):  # noqa: A002
    match = re.fullmatch(r"job-(\d+)", str(id).strip())
    position = tk.db.one(JOB_AD_SQL + " AND id = :p", p=int(match.group(1))) if match else None
    if position is None:
        raise not_found("Job ad", id)
    ad = _job_ad(tk, position)
    profile = tk.get("job_profiles", position["jobProfile"]) if position.get("jobProfile") is not None else None
    role = tk.get("job_roles", profile["role_id"]) if profile and profile.get("role_id") is not None else None
    return {"success": True, "job_ad": {
        "job_ad_id": ad["id"], "position_id": position["id"], "title": ad["title"], "status": "published", "department": ad["department"], "job_role": role["name"] if role else None,
        "job_profile": profile["title"] if profile else None, "location": ad["site"], "country": ad["country"], "employment_type": ad["employmentType"],
        "language_code": ad["languageCode"], "description": ad["description"], "requirements": None, "responsibilities": None, "benefits": None, "apply_url": None, "posted_at": ad["postedAt"],
    }}  # fmt: skip


# =========================================================================== job catalog
# field -> (column, type, description, table the value refers to)
JOB_PROFILE_FIELDS = {
    "id": ("id", "number", "Job profile ID", None), "name": ("title", "string", "Job profile name", None), "title": ("title", "string", "Job profile name", None),
    "description": ("description", "string", "What the job is about", None), "code": ("code", "string", "Job code", None), "status": ("status", "enum", "active or inactive", None),
    "jobRoleId": ("role_id", "number", "Job role of the profile", "job_roles"), "jobFamilyId": ("family_id", "number", "Job family of the profile", "job_families"),
    "jobFamilyGroupId": ("family_group_id", "number", "Job family group of the profile", "job_family_groups"),
    "createdAt": ("created_at", "date", "When the profile was created", None), "updatedAt": ("updated_at", "date", "When the profile was last changed", None),
    "assignedEmployees": (None, "number", "Number of employees whose current work entry uses the profile", None),
    "jobLevelRoleId": ("", "number", "Job level of the role (this data holds none)", None),
}  # fmt: skip
CATALOG = {
    "job_roles": ("jobRoles", "jobRole", {"jobFamilyId": ("family_id", "job_families")}),
    "job_families": ("jobFamilies", "jobFamily", {"jobFamilyGroupId": ("group_id", "job_family_groups")}),
    "job_family_groups": ("jobFamilyGroups", "jobFamilyGroup", {}),
}


def _name_of(tk: Any, table: str, key: Any) -> Any:
    row = tk.get(table, key) if key is not None else None
    if row is None:
        return None
    if table == "works":  # a position's department is kept as a work entry of that department
        return row.get("department")
    return row.get("name") or row.get("title") or row.get("display_name")


def read_company_job_profiles(tk, fields, filters, pagination=None, includeHumanReadable=True):
    if not isinstance(fields, list) or not fields or len(fields) > 50:
        raise validation_error("fields must hold between 1 and 50 field IDs.", field="fields")
    names = [_path_field(path, "/jobProfile/", JOB_PROFILE_FIELDS) for path in fields]
    rows = tk.db.query("SELECT * FROM job_profiles ORDER BY id")
    for index, item in enumerate(filters or []):
        name = _path_field(item.get("fieldId"), "/jobProfile/", {key: JOB_PROFILE_FIELDS[key] for key in ("id", "status", "jobRoleId", "jobFamilyId", "jobFamilyGroupId")}, f"filters[{index}].fieldId")
        values = {str(value) for value in item.get("values") or []}
        if not values:
            raise validation_error(f"filters[{index}].values must include at least one value.")
        column = JOB_PROFILE_FIELDS[name][0]
        keep = item.get("operator") == "equals"
        rows = [row for row in rows if (str(row.get(column)) in values) == keep]
    pagination = pagination or {}
    page, cursor = _page(rows, _limit(pagination.get("limit"), 10, 100), pagination.get("cursor"))
    out = []
    for row in page:
        entry = {}
        for name in names:
            column, _kind, _text_, target = JOB_PROFILE_FIELDS[name]
            value = None if column == "" else row.get(column) if column else int(tk.db.scalar("SELECT COUNT(*) FROM works WHERE job_profile_id = :j AND is_current = 1 AND soft_delete = 0", j=row["id"]) or 0)
            entry[f"/jobProfile/{name}"] = {"value": value, "humanReadable": _name_of(tk, target, value) if target else _readable(value)} if includeHumanReadable else {"value": value}
        out.append(entry)
    return {"jobProfiles": out, "response_metadata": {"next_cursor": cursor}}


def _catalog(tk: Any, table: str, cursor: Any, limit: Any, human: Any) -> dict[str, Any]:
    key, _single, links = CATALOG[table]
    page, nxt = _page(tk.db.query(f"SELECT * FROM {table} ORDER BY id"), _limit(limit, 100, 100), cursor)
    out = []
    for row in page:
        item = {"id": row["id"], "name": row.get("name"), "description": row.get("description"), "createdAt": row.get("created_at"), "updatedAt": row.get("updated_at")}
        for name, (column, target) in links.items():
            item[name] = row.get(column)
            if human:
                item.setdefault("humanReadable", {})[name] = _name_of(tk, target, row.get(column))
        out.append(item)
    return {key: out, "response_metadata": {"next_cursor": nxt}}


def get_all_job_roles(tk, cursor=None, limit=None, includeHumanReadable=False):
    return _catalog(tk, "job_roles", cursor, limit, includeHumanReadable)


def get_all_job_families(tk, cursor=None, limit=None, includeHumanReadable=False):
    return _catalog(tk, "job_families", cursor, limit, includeHumanReadable)


def get_all_job_family_groups(tk, cursor=None, limit=None, includeHumanReadable=False):
    return _catalog(tk, "job_family_groups", cursor, limit, includeHumanReadable)


def get_job_profiles_metadata(tk):
    fields = [{"id": f"/jobProfile/{name}", "name": name, "type": kind, "description": text, "referenceTo": target, "filterable": name in ("id", "status", "jobRoleId", "jobFamilyId", "jobFamilyGroupId")} for name, (_column, kind, text, target) in JOB_PROFILE_FIELDS.items() if name != "title"]
    return {"fields": fields, "count": len(fields)}


def _catalog_metadata(table: str) -> dict[str, Any]:
    _key, single, links = CATALOG[table]
    fields = [{"id": f"/{single}/{name}", "name": name, "type": kind, "description": text, "referenceTo": None} for name, kind, text in (("id", "number", "ID"), ("name", "string", "Name"), ("description", "string", "Description"), ("createdAt", "date", "When it was created"), ("updatedAt", "date", "When it was last changed"))]
    fields += [{"id": f"/{single}/{name}", "name": name, "type": "number", "description": f"The {target.replace('_', ' ')[:-1]} it belongs to", "referenceTo": target} for name, (_column, target) in links.items()]
    return {"fields": fields, "count": len(fields)}


def get_job_roles_metadata(tk):
    return _catalog_metadata("job_roles")


def get_job_families_metadata(tk):
    return _catalog_metadata("job_families")


def get_job_family_groups_metadata(tk):
    return _catalog_metadata("job_family_groups")


# =========================================================================== goals
GOAL_STATUSES = ("onTrack", "offTrack", "atRisk", "completed")
GOAL_FIELDS = {"id": "number", "title": "string", "description": "string", "typeId": "number", "owner": "number", "status": "enum", "isPrivate": "boolean", "isActive": "boolean", "startDate": "date", "dueDate": "date", "createdAt": "date", "updatedAt": "date", "alignedGoal": "number", "typeListItem": "string"}
GOAL_TYPE_FIELDS = {"id": "number", "name": "string", "category": "string", "order": "number", "hierarchyLevel": "number", "createdAt": "date", "updatedAt": "date"}
KEY_RESULT_FIELDS = {"id": "number", "goalId": "number", "title": "string", "description": "string", "unit": "string", "measureType": "enum", "target": "number", "currentValue": "number", "currency": "string", "currencySymbol": "string", "createdAt": "date", "updatedAt": "date"}
MEASURE_TYPES = ("number", "percentage", "currency", "boolean")


def _goal_view(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    extra = _details(tk, "goals", row["id"])
    return {**{name: tk.from_db("goals", name, row.get(name)) for name in GOAL_FIELDS if name in row}, "alignedGoal": extra.get("alignedGoal"), "typeListItem": extra.get("typeListItem")}


def _key_result_view(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    extra = _details(tk, "goal_key_results", row["id"])
    return {"id": row["id"], "goalId": row["goalId"], "title": row.get("title"), "description": row.get("description"), "unit": row.get("unit"), "measureType": row.get("measureType"), "target": row.get("target"),
            "currentValue": row.get("currentValue"), "currency": extra.get("currency"), "currencySymbol": extra.get("currencySymbol"), "createdAt": row.get("created_at"), "updatedAt": row.get("updated_at")}  # fmt: skip


def _goal(tk: Any, goal_id: Any) -> dict[str, Any]:
    row = tk.get("goals", _as_int(goal_id, "goalId"))
    if row is None:
        raise not_found("Goal", goal_id)
    return row


def _search(views: list[dict[str, Any]], known: dict[str, str], fields: Any, filters: Any, limit: int, cursor: Any, object_type: str, *, key: str, allowed: tuple[str, ...] | None = None) -> dict[str, Any]:
    if not isinstance(fields, list) or not fields:
        raise validation_error("fields must name at least one field.", field="fields", available=sorted(known))
    names = [str(name).rsplit("/", 1)[-1] for name in fields]
    unknown = [name for name in names if name not in known]
    if unknown:
        raise validation_error(f"Unknown field(s): {', '.join(unknown)}.", available=sorted(known))
    for index, item in enumerate(filters or []):
        name = str(item.get(key) or "").rsplit("/", 1)[-1]
        if name not in (allowed or tuple(known)):
            raise validation_error(f"filters[{index}].{key} {name!r} is not supported.", supported=sorted(allowed or known))
        if item.get("operator", "equals") != "equals":
            raise validation_error(f"filters[{index}].operator: only 'equals' is supported.")
        values = item.get("values")
        if not isinstance(values, list) or not values:
            raise validation_error(f"filters[{index}].values must include at least one value.")
        wanted = {str(value).lower() for value in values}
        views = [view for view in views if str(view.get(name)).lower() in wanted]
    page, nxt = _after(views, limit, cursor)
    return {"items": [{"objectType": object_type, "fields": {name: {"value": view.get(name)} for name in names}} for view in page], "responseMetadata": {"totalCount": len(views), "pageSize": limit}, "nextCursor": nxt, "errors": {}}


def get_goal_type_metadata(tk):
    return {"items": [{"id": row["id"], "name": row["name"], "category": row.get("category"), "hierarchyLevel": row.get("hierarchyLevel")} for row in tk.db.query('SELECT * FROM goal_types ORDER BY "order", id')]}


def get_goals_metadata(tk):
    return {"metadata": [{"id": name, "name": name, "type": kind, "filterable": name in ("status", "isPrivate", "typeId"), "values": list(GOAL_STATUSES) if name == "status" else None} for name, kind in GOAL_FIELDS.items()]}


def get_key_results_metadata(tk):
    return {"metadata": [{"id": name, "name": name, "type": kind, "filterable": name in ("goalId", "id", "measureType"), "values": list(MEASURE_TYPES) if name == "measureType" else None} for name, kind in KEY_RESULT_FIELDS.items()]}


def search_goal_types(tk, fields, filters=None, limit=50, cursor="0"):
    views = [{name: row.get(name) for name in GOAL_TYPE_FIELDS} for row in tk.db.query("SELECT * FROM goal_types ORDER BY id")]
    return _search(views, GOAL_TYPE_FIELDS, fields, filters, _limit(limit, 50, 100), cursor, "goalType", key="field")


def search_goals(tk, fields, filters=None, limit=25, cursor="0"):
    views = [_goal_view(tk, row) for row in tk.db.query("SELECT * FROM goals ORDER BY id")]
    return _search(views, GOAL_FIELDS, fields, filters, _limit(limit, 25, 100), cursor, "goal", key="fieldId", allowed=("status", "isPrivate", "typeId"))


def search_key_results(tk, fields, filters, limit=50, cursor="0"):
    goal_ids = [value for item in filters or [] if str(item.get("fieldId") or "").rsplit("/", 1)[-1] == "goalId" for value in item.get("values") or []]
    if not goal_ids:
        raise validation_error("The filter fieldId = goalId is mandatory.", field="filters")
    for goal_id in goal_ids:
        _goal(tk, goal_id)
    views = [_key_result_view(tk, row) for row in tk.db.query("SELECT * FROM goal_key_results ORDER BY id")]
    return _search(views, KEY_RESULT_FIELDS, fields, filters, _limit(limit, 50, 100), cursor, "keyResult", key="fieldId", allowed=("goalId", "id", "measureType"))


def _stamp(value: Any, name: str) -> str:
    """A goal date: YYYY-MM-DD or a full ISO date-time, stored the way the goals table writes time stamps."""
    text = str(value)
    if DAY.match(text):
        return f"{_day(text, name)}T00:00:00.000000"
    return _moment(text, name).strftime("%Y-%m-%dT%H:%M:%S.%f")


def _goal_values(tk: Any, fields: Any, where: str, *, creating: bool, current: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(fields, dict):
        raise validation_error(f"{where}.fields must be an object.")
    allowed = ("title", "description", "startDate", "dueDate", "typeId", "owner", "isPrivate", "alignedGoal", "typeListItem") + (() if creating else ("isActive",))
    unknown = [name for name in fields if name not in allowed]
    if unknown:
        raise validation_error(f"{where}: field(s) {', '.join(unknown)} cannot be set here." + ("" if creating else " The status is changed with update_goal_status."), allowed=list(allowed))
    given = {name: _unwrap(value) for name, value in fields.items()}
    if creating:
        missing = [name for name in ("title", "startDate", "dueDate", "typeId", "owner", "isPrivate") if given.get(name) is None]
        if missing:
            raise validation_error(f"{where}: missing required field(s) {', '.join(missing)}.")
    values: dict[str, Any] = {}
    extra: dict[str, Any] = {}
    if "title" in given:
        values["title"] = _text(given["title"], f"{where}.title", limit=500)
    if "description" in given:
        values["description"] = given["description"]
    for name in ("startDate", "dueDate"):
        if name in given:
            values[name] = _stamp(given[name], f"{where}.{name}")
    start, due = values.get("startDate") or (current or {}).get("startDate"), values.get("dueDate") or (current or {}).get("dueDate")
    if start and due and str(due)[:10] < str(start)[:10]:
        raise validation_error(f"{where}: dueDate cannot be before startDate.")
    if "typeId" in given:
        values["typeId"] = _as_int(given["typeId"], f"{where}.typeId")
        if tk.get("goal_types", values["typeId"]) is None:
            raise validation_error(f"{where}: goal type {values['typeId']} does not exist.", available=[row["id"] for row in tk.db.query("SELECT id FROM goal_types ORDER BY id")])
    if "owner" in given:
        values["owner"] = _person(tk, given["owner"], "Goal owner")["id"]
    for name in ("isPrivate", "isActive"):
        if name in given:
            if not isinstance(given[name], bool):
                raise validation_error(f"{where}.{name} must be true or false.")
            values[name] = given[name]
    if "alignedGoal" in given:
        extra["alignedGoal"] = None if given["alignedGoal"] is None else _goal(tk, given["alignedGoal"])["id"]
        if current is not None and extra["alignedGoal"] == current["id"]:
            raise validation_error(f"{where}: a goal cannot be aligned to itself.")
    if "typeListItem" in given:
        extra["typeListItem"] = given["typeListItem"]
    return values, extra


def create_goals(tk, items):
    if not isinstance(items, list) or not items:
        raise validation_error("items must hold at least one goal.", field="items")
    plans = []
    for index, item in enumerate(items):
        if not isinstance(item, dict) or item.get("objectType") != "goal":
            raise validation_error(f"items[{index}].objectType must be 'goal'.")
        plans.append(_goal_values(tk, item.get("fields"), f"items[{index}]", creating=True))
    ids = []
    for values, extra in plans:
        row = tk.insert("goals", {**values, "status": "onTrack", "isActive": True})
        if extra:
            _set_details(tk, "goals", row["id"], extra)
        ids.append(row["id"])
    return {"goalIds": ids}


def update_goal_status(tk, goalId, status, comment=None):
    goal = _goal(tk, goalId)
    known = {name.lower(): name for name in GOAL_STATUSES}
    wanted = known.get(str(status).replace(" ", "").replace("_", "").lower())
    if wanted is None:
        raise validation_error(f"status must be one of {', '.join(GOAL_STATUSES)}.", field="status", value=status)
    row = tk.update("goals", goal["id"], {"status": wanted})
    if comment:
        _set_details(tk, "goals", goal["id"], {"statusComment": comment, "statusChangedBy": _actor(tk)})
    return {"goal": {**_goal_view(tk, row), "statusComment": _details(tk, "goals", goal["id"]).get("statusComment")}}


def update_goal(tk, goalId, items):
    goal = _goal(tk, goalId)
    if not isinstance(items, list) or len(items) != 1:
        raise validation_error("items must contain exactly one update object.", field="items")
    if not isinstance(items[0], dict) or items[0].get("objectType", "goal") != "goal":
        raise validation_error("items[0].objectType must be 'goal'.")
    values, extra = _goal_values(tk, items[0].get("fields"), "items[0]", creating=False, current=goal)
    if not values and not extra:
        raise validation_error("Nothing to update: give at least one field.")
    row = tk.update("goals", goal["id"], values) if values else goal
    if extra:
        _set_details(tk, "goals", goal["id"], extra)
    return {"goalId": goal["id"], "goal": _goal_view(tk, row)}


def delete_goal(tk, goalId):
    goal = _goal(tk, goalId)
    for row in tk.find("goal_key_results", {"goalId": goal["id"]}):
        _set_details(tk, "goal_key_results", row["id"], {}, replace=True)
    removed = tk.delete("goal_key_results", {"goalId": goal["id"]})
    for row in tk.db.query("SELECT entry_id FROM entry_details WHERE table_name = 'goals' AND json_extract(details, '$.alignedGoal') = :g", g=goal["id"]):
        _set_details(tk, "goals", row["entry_id"], {"alignedGoal": None})
    _set_details(tk, "goals", goal["id"], {}, replace=True)
    tk.delete("goals", {"id": goal["id"]})
    return {"detail": f"Goal {goal['id']} deleted successfully.", "goalId": goal["id"], "keyResultsDeleted": removed}


def _key_result_values(fields: Any, where: str, *, creating: bool, current: dict[str, Any] | None = None, current_extra: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(fields, dict):
        raise validation_error(f"{where}.fields must be an object.")
    allowed = ("title", "description", "measureType", "target", "currentValue", "currency", "currencySymbol") if creating else ("keyResultId", "title", "description", "measureType", "target", "currency", "currencySymbol")
    unknown = [name for name in fields if name not in allowed]
    if unknown:
        raise validation_error(f"{where}: field(s) {', '.join(unknown)} cannot be set here.", allowed=list(allowed))
    given = {name: _unwrap(value) for name, value in fields.items() if name != "keyResultId"}
    if creating and any(given.get(name) is None for name in ("title", "measureType", "target")):
        raise validation_error(f"{where}: title, measureType and target are required.")
    values: dict[str, Any] = {}
    extra: dict[str, Any] = {}
    if "title" in given:
        values["title"] = _text(given["title"], f"{where}.title", limit=500)
    if "description" in given:
        values["description"] = given["description"]
    if "measureType" in given:
        if given["measureType"] not in MEASURE_TYPES:
            raise validation_error(f"{where}.measureType must be one of {', '.join(MEASURE_TYPES)}.", value=given["measureType"])
        values["measureType"] = values["unit"] = given["measureType"]
    for name in ("target", "currentValue"):
        if name in given:
            values[name] = _number(given[name], f"{where}.{name}")
    for name in ("currency", "currencySymbol"):
        if name in given:
            extra[name] = given[name]
    measure = values.get("measureType") or (current or {}).get("measureType")
    if measure == "currency" and not all(extra.get(name) or (current_extra or {}).get(name) for name in ("currency", "currencySymbol")):
        raise validation_error(f"{where}: currency and currencySymbol are required when measureType is 'currency'.")
    return values, extra


def create_key_results(tk, goalId, items):
    goal = _goal(tk, goalId)
    if not isinstance(items, list) or not 1 <= len(items) <= 25:
        raise validation_error("items must hold between 1 and 25 key results.", field="items")
    plans = []
    for index, item in enumerate(items):
        if not isinstance(item, dict) or item.get("objectType", "keyResult") != "keyResult":
            raise validation_error(f"items[{index}].objectType must be 'keyResult'.")
        plans.append(_key_result_values(item.get("fields"), f"items[{index}]", creating=True))
    ids = []
    for values, extra in plans:
        row = tk.insert("goal_key_results", {"goalId": goal["id"], "currentValue": 0, **values})
        if extra:
            _set_details(tk, "goal_key_results", row["id"], extra)
        ids.append(row["id"])
    return {"goalId": goal["id"], "keyResultIds": ids}


def _key_result(tk: Any, goal: dict[str, Any], key_result_id: Any) -> dict[str, Any]:
    row = tk.get("goal_key_results", _as_int(key_result_id, "keyResultId"))
    if row is None or row["goalId"] != goal["id"]:
        raise not_found("Key result", key_result_id, goalId=goal["id"])
    return row


def update_key_results_progress(tk, goalId, keyResults, comment=None):
    goal = _goal(tk, goalId)
    if not isinstance(keyResults, list) or not keyResults:
        raise validation_error("keyResults must hold at least one key result.", field="keyResults")
    plans = []
    for index, item in enumerate(keyResults):
        row = _key_result(tk, goal, item.get("keyResultId"))
        value = item.get("currentValue")
        if isinstance(value, bool) or str(value).lower() in ("true", "false"):
            if row.get("measureType") != "boolean":
                raise validation_error(f"keyResults[{index}].currentValue: key result {row['id']} is measured as {row.get('measureType')}, not boolean.")
            value = 1 if str(value).lower() == "true" else 0
        plans.append((row, _number(value, f"keyResults[{index}].currentValue")))
    out = []
    for row, value in plans:
        after = tk.update("goal_key_results", row["id"], {"currentValue": value})
        if comment:
            _set_details(tk, "goal_key_results", row["id"], {"progressComment": comment})
        out.append({"keyResultId": after["id"], "currentValue": after["currentValue"], "target": after.get("target")})
    return {"goalId": goal["id"], "keyResults": out, "goalStatus": goal.get("status")}


def update_key_results_details(tk, goalId, items):
    goal = _goal(tk, goalId)
    if not isinstance(items, list) or not 1 <= len(items) <= 25:
        raise validation_error("items must hold between 1 and 25 key results.", field="items")
    plans = []
    for index, item in enumerate(items):
        fields = item.get("fields") if isinstance(item, dict) else None
        if not isinstance(fields, dict) or _unwrap(fields.get("keyResultId")) is None:
            raise validation_error(f"items[{index}].fields.keyResultId is required.")
        row = _key_result(tk, goal, _unwrap(fields["keyResultId"]))
        values, extra = _key_result_values(fields, f"items[{index}]", creating=False, current=row, current_extra=_details(tk, "goal_key_results", row["id"]))
        if not values and not extra:
            raise validation_error(f"items[{index}]: nothing to update.")
        plans.append((row, values, extra))
    ids = []
    for row, values, extra in plans:
        if values:
            tk.update("goal_key_results", row["id"], values)
        if extra:
            _set_details(tk, "goal_key_results", row["id"], extra)
        ids.append(row["id"])
    return {"goalId": goal["id"], "keyResultIds": ids, "keyResults": [_key_result_view(tk, tk.get("goal_key_results", key)) for key in ids]}


def delete_key_result(tk, goalId, keyResultId):
    row = _key_result(tk, _goal(tk, goalId), keyResultId)
    _set_details(tk, "goal_key_results", row["id"], {}, replace=True)
    tk.delete("goal_key_results", {"id": row["id"]})
    return {"deleted": True, "goalId": row["goalId"], "keyResultId": row["id"]}


# =========================================================================== people
PEOPLE_FIELDS = {
    "root": ("id", "firstName", "surname", "email", "displayName", "fullName", "companyId", "avatarUrl", "creationDateTime", "status"),
    "work": ("title", "department", "site", "siteId", "startDate", "isManager", "manager", "reportsTo", "reportsToIdInCompany", "employeeIdInCompany", "directReports", "effectiveDate", "tenureDuration", "workPhone", "workMobile"),
    "about": ("about", "avatar", "superpowers", "hobbies", "foodPreferences", "socialData"),
    "personal": ("honorific", "shortBirthDate", "nationality", "pronouns"),
}  # fmt: skip


def _field_path(path: Any) -> tuple[str, str]:
    """``root.id`` or ``/root/id`` -> ("root", "id")."""
    parts = [part for part in re.split(r"[./]", str(path)) if part]
    if len(parts) != 2 or parts[0] not in PEOPLE_FIELDS or parts[1] not in PEOPLE_FIELDS[parts[0]]:
        raise validation_error(f"Unknown field path {path!r}.", available=[f"{category}.{name}" for category, names in PEOPLE_FIELDS.items() for name in names])
    return parts[0], parts[1]


def _work(tk: Any, person_id: int) -> dict[str, Any] | None:
    return tk.db.one("SELECT * FROM works WHERE person_id = :p AND is_current = 1 AND soft_delete = 0 ORDER BY effective_date DESC, id DESC LIMIT 1", p=person_id)


def _tenure(start: Any, today: str) -> dict[str, Any] | None:
    """Time in the company from the start date until today, in HiBob's three spellings."""
    if not start or str(start)[:10] > today:
        return None
    first, last = date.fromisoformat(str(start)[:10]), date.fromisoformat(today)
    years, months, days = last.year - first.year, last.month - first.month, last.day - first.day
    if days < 0:
        months -= 1
        days += ((last.replace(day=1) - timedelta(days=1)).day)
    if months < 0:
        years -= 1
        months += 12
    words = [f"{count} {unit}{'' if count == 1 else 's'}" for count, unit in ((years, "year"), (months, "month"), (days, "day")) if count]
    return {"periodISO": "P" + "".join(f"{count}{letter}" for count, letter in ((years, "Y"), (months, "M"), (days, "D")) if count) if words else "P0D", "sortFactor": (last - first).days, "humanize": (", ".join(words[:-1]) + " and " + words[-1]) if len(words) > 1 else (words[0] if words else "0 days")}


def _manager_of(tk: Any, work: dict[str, Any]) -> dict[str, Any] | None:
    """The person a work entry reports to."""
    stored = _json(work.get("reports_to"), None)
    if isinstance(stored, dict) and str(stored.get("id") or "").isdigit():
        return tk.get("people", int(stored["id"]))
    if work.get("reports_to_id_in_company") is None:
        return None
    return tk.db.one("SELECT p.* FROM people p JOIN works w ON w.person_id = p.id WHERE w.is_current = 1 AND w.soft_delete = 0 AND w.employee_id_in_company = :c ORDER BY p.id LIMIT 1", c=work["reports_to_id_in_company"])


def _reference(person: dict[str, Any] | None) -> dict[str, Any] | None:
    if person is None:
        return None
    return {"id": str(person["id"]), "firstName": person.get("first_name"), "surname": person.get("surname"), "email": person.get("email"), "displayName": person.get("display_name")}


def _employee_parts(tk: Any, person: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Everything the tools show of an employee, by category - before permissions and field selection."""
    pid = person["id"]
    root = tk.first("roots", {"person_id": pid}, order="id") or {}
    about = tk.first("abouts", {"person_id": pid}, order="id") or {}
    personal = tk.first("personal", {"person_id": pid}, order="id") or {}
    work = _work(tk, pid) or {}
    extra = _details(tk, "works", work["id"]) if work else {}
    manager = _manager_of(tk, work) if work else None
    return {
        "root": {
            "id": str(pid), "firstName": person.get("first_name"), "surname": person.get("surname"), "email": person.get("email"), "displayName": person.get("display_name"),
            "fullName": " ".join(part for part in (person.get("first_name"), person.get("surname")) if part), "companyId": root.get("company_id"),
            "avatarUrl": root.get("avatar_url") or about.get("avatar"), "creationDateTime": person.get("created_at"), "status": _lifecycle(person).get("status"),
        },
        "work": {
            "title": work.get("title"), "department": work.get("department"), "site": work.get("site"), "siteId": work.get("site_id"), "startDate": work.get("start_date"),
            "isManager": bool(work.get("is_manager")) if work else None, "manager": str(manager["id"]) if manager else None, "reportsTo": _reference(manager),
            "reportsToIdInCompany": work.get("reports_to_id_in_company"), "employeeIdInCompany": work.get("employee_id_in_company"), "directReports": work.get("direct_reports"),
            "effectiveDate": work.get("effective_date"), "tenureDuration": _tenure(work.get("start_date"), tk.today()), "workPhone": extra.get("workPhone"), "workMobile": extra.get("workMobile"),
            **({"daysOfPreviousService": extra["daysOfPreviousService"]} if extra.get("daysOfPreviousService") is not None else {}), **({"data": extra["data"]} if extra.get("data") else {}),
        },
        "about": {"about": about.get("about"), "avatar": about.get("avatar") or root.get("avatar_url"), "superpowers": _json(about.get("superpowers"), []), "hobbies": _json(about.get("hobbies"), []),
                  "foodPreferences": _json(about.get("food_preferences"), about.get("food_preferences")), "socialData": _json(about.get("social_data"), {})},
        "personal": {"honorific": personal.get("honorific"), "shortBirthDate": personal.get("short_birth_date"), "nationality": _json(personal.get("nationality"), []), "pronouns": personal.get("pronouns")},
        "metadata": (_json(root.get("data"), {}) or {}).get("metadata") or {},
        "lifecycle": _lifecycle(person),
    }  # fmt: skip


def _employee(tk: Any, person: dict[str, Any], *, fields: Any = None, human: Any = "", categories: tuple[str, ...] = ("work", "about", "personal")) -> dict[str, Any]:
    """An employee in HiBob's shape. Categories the acting user may not view are left out."""
    parts = _employee_parts(tk, person)
    allowed = {category for category in PEOPLE_FIELDS if _has(tk, f"{category}:view")}
    root = parts["root"]
    if fields:
        out: dict[str, Any] = {"id": root["id"]}
        readable: dict[str, Any] = {}
        for category, name in [_field_path(path) for path in fields]:
            if category not in allowed:
                continue
            value = parts[category][name]
            out[f"/{category}/{name}"] = {"value": _readable(value) if human == "REPLACE" else value}
            readable[f"/{category}/{name}"] = _readable(value)
        if human == "APPEND":
            out["humanReadable"] = readable
        return out
    out = {key: root[key] for key in ("id", "fullName", "displayName", "firstName", "surname", "email", "companyId", "avatarUrl", "creationDateTime")} if "root" in allowed else {"id": root["id"]}
    out["lifecycle"] = parts["lifecycle"]
    for category in categories:
        if category in allowed:
            section = parts[category]
            out[category] = {name: _readable(value) if isinstance(value, bool) else value for name, value in section.items()} if human == "REPLACE" else section
    if human == "APPEND":
        out["humanReadable"] = {category: {name: _readable(value) for name, value in parts[category].items()} for category in categories if category in allowed}
    if parts["metadata"]:
        out["metadata"] = parts["metadata"]
    return out


def _person_by(tk: Any, identifier: Any) -> dict[str, Any]:
    """An employee by numeric ID or by e-mail address."""
    if isinstance(identifier, dict):
        identifier = identifier.get("id")
    text = str(identifier if identifier is not None else "").strip()
    if not text:
        raise validation_error("An employee identifier is required.", field="identifier")
    row = tk.get("people", int(text)) if text.isdigit() else (tk.db.one("SELECT * FROM people WHERE lower(email) = lower(:e)", e=text) if "@" in text else None)
    if row is None:
        if not text.isdigit() and "@" not in text:
            raise validation_error("identifier must be a numeric employee ID or an e-mail address.", value=identifier)
        raise not_found("Employee", identifier)
    return row


def people_search(tk, fields=None, filters=None, showInactive=False, humanReadable=""):
    for path in fields or []:
        _field_path(path)
    wanted: dict[str, set[str]] = {}
    for index, item in enumerate(filters or []):
        if item.get("fieldPath") not in ("root.id", "root.email"):
            raise validation_error("fieldPath must be 'root.id' or 'root.email'", field=f"filters[{index}].fieldPath")
        if item.get("operator", "equals") != "equals" or not item.get("values"):
            raise validation_error(f"filters[{index}]: the operator must be 'equals' and values cannot be empty.")
        values = {str(value).strip().lower() for value in item["values"]}
        key = "id" if item["fieldPath"] == "root.id" else "email"
        wanted[key] = wanted[key] & values if key in wanted else values
    employees = []
    for person in tk.db.query("SELECT * FROM people ORDER BY id"):
        if not showInactive and not _is_active(person):
            continue
        if ("id" in wanted and str(person["id"]) not in wanted["id"]) or ("email" in wanted and str(person["email"]).lower() not in wanted["email"]):
            continue
        employees.append(_employee(tk, person, fields=fields, human=humanReadable, categories=("work", "about")))
    return {"employees": employees, "total": len(employees)}


def read_by_identifier(tk, identifier, fields=None, humanReadable=""):
    return {"employees": [_employee(tk, _person_by(tk, identifier), fields=fields, human=humanReadable)]}


def get_profiles(tk):
    return {"employees": [_employee(tk, person) for person in tk.db.query("SELECT * FROM people ORDER BY id") if _is_active(person)]}


def _name(value: Any, field: str) -> str:
    text = _text(value, field, limit=50)
    if not all(char.isalpha() or char in NAME_PUNCTUATION for char in text):
        raise validation_error(f"{field} can only contain letters and ^`-:,.\\/'\"", field=field, value=value)
    return text


def _email(tk: Any, value: Any, *, taken_by_other_than: int | None = None) -> str:
    text = _text(value, "email")
    if not EMAIL.match(text):
        raise validation_error("Invalid email format", field="email", value=value)
    other = tk.db.one("SELECT id FROM people WHERE lower(email) = lower(:e) AND id != :i", e=text, i=taken_by_other_than if taken_by_other_than is not None else -1)
    if other is not None:
        raise conflict(f"The e-mail address {text} is already used by another employee.", employee_id=str(other["id"]))
    return text


def _department(tk: Any, value: Any) -> str:
    """A department must be an item of the Departments list (as the published create rule says)."""
    name = _text(value, "work.department")
    row = tk.db.one("SELECT i.value FROM named_list_items i JOIN named_lists l ON l.id = i.list_id WHERE l.list_id = 'departments' AND i.archived = 0 AND lower(i.value) = lower(:n)", n=name)
    if row is None:
        raise validation_error(f"Department '{name}' is not an item of the Departments list.", field="work.department", available=[item["value"] for item in tk.db.query("SELECT i.value FROM named_list_items i JOIN named_lists l ON l.id = i.list_id WHERE l.list_id = 'departments' AND i.archived = 0 ORDER BY i.sort_order")])
    return row["value"]


def _phone(value: Any, field: str) -> str:
    text = _text(value, field)
    digits = sum(char.isdigit() for char in text)
    if not re.fullmatch(r"[+\d][\d\s\-()]*", text) or not 7 <= digits <= 15:
        raise validation_error(f"{field} must start with a digit or +, contain 7-15 digits and may use spaces, hyphens and parentheses.", field=field, value=value)
    return text


def _social(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise validation_error("about.socialData must be an object.")
    for key, value in data.items():
        if value in (None, ""):
            continue
        is_url = isinstance(value, str) and re.match(r"^https?://", value)
        if key == "twitter" and not (is_url or (isinstance(value, str) and value.startswith("@"))):
            raise validation_error("about.socialData.twitter must be an @handle or a full URL.", value=value)
        if key in ("linkedin", "facebook") and not is_url:
            raise validation_error(f"about.socialData.{key} must be a full URL (http:// or https://).", value=value)
    return data


def _about_values(about: Any) -> dict[str, Any]:
    if not isinstance(about, dict):
        raise validation_error("about must be an object.")
    unknown = [key for key in about if key not in ("about", "avatar", "superpowers", "hobbies", "foodPreferences", "socialData")]
    if unknown:
        raise validation_error(f"about: unknown field(s) {', '.join(unknown)}.")
    values: dict[str, Any] = {}
    for key, column in (("about", "about"), ("avatar", "avatar")):
        if key in about:
            values[column] = about[key]
    for key in ("superpowers", "hobbies"):
        if key in about:
            if not isinstance(about[key], list):
                raise validation_error(f"about.{key} must be a list.")
            values[key] = about[key]
    if "foodPreferences" in about:
        values["food_preferences"] = json.dumps(about["foodPreferences"], ensure_ascii=False) if isinstance(about["foodPreferences"], (list, dict)) else about["foodPreferences"]
    if "socialData" in about:
        values["social_data"] = _social(about["socialData"])
    return values


def _sync_reports_to(tk: Any, person: dict[str, Any]) -> None:
    """Work entries keep a copy of the manager's name and e-mail: bring the copies up to date."""
    reference = json.dumps(_reference(person), ensure_ascii=False)
    for row in tk.db.query("SELECT id, reports_to FROM works WHERE reports_to IS NOT NULL"):
        stored = _json(row["reports_to"], None)
        if isinstance(stored, dict) and str(stored.get("id")) == str(person["id"]) and row["reports_to"] != reference:
            tk.db.execute("UPDATE works SET reports_to = :r WHERE id = :i", r=reference, i=row["id"])


def _recount_reports(tk: Any, company_ids: Any) -> None:
    """``direct_reports`` of a manager's current work entry = people whose current entry reports to them."""
    for company_id in {value for value in company_ids if value is not None}:
        count = tk.db.scalar("SELECT COUNT(*) FROM works WHERE is_current = 1 AND soft_delete = 0 AND reports_to_id_in_company = :c", c=company_id)
        tk.db.execute("UPDATE works SET direct_reports = :n WHERE is_current = 1 AND soft_delete = 0 AND employee_id_in_company = :c", n=int(count or 0), c=company_id)


def update_by_identifier(tk, identifier, firstName=None, surname=None, displayName=None, email=None, personal=None, root=None, about=None, work=None):
    person = _person_by(tk, identifier)
    pid = person["id"]
    people_changes: dict[str, Any] = {}
    root_changes: dict[str, Any] = {}
    if firstName is not None:
        people_changes["first_name"] = _name(firstName, "firstName")
    if surname is not None:
        people_changes["surname"] = _name(surname, "surname")
    if email is not None:
        people_changes["email"] = _email(tk, email, taken_by_other_than=pid)
    shown = displayName if displayName is not None else (root or {}).get("displayName") if isinstance(root, dict) else None
    if shown is not None:
        people_changes["display_name"] = root_changes["display_name"] = _text(shown, "displayName")
    if root is not None:
        if not isinstance(root, dict) or any(key not in ("displayName", "avatarUrl", "data") for key in root):
            raise validation_error("root can hold displayName, avatarUrl and data.")
        if "avatarUrl" in root:
            root_changes["avatar_url"] = root["avatarUrl"]
        if isinstance(root.get("data"), dict):
            stored = tk.first("roots", {"person_id": pid}, order="id") or {}
            root_changes["data"] = json.dumps({**(_json(stored.get("data"), {}) or {}), **root["data"]}, ensure_ascii=False)
    about_changes = _about_values(about) if about is not None else {}
    personal_changes: dict[str, Any] = {}
    if personal is not None:
        if not isinstance(personal, dict) or any(key not in PEOPLE_FIELDS["personal"] for key in personal):
            raise validation_error("personal can hold honorific, shortBirthDate, nationality and pronouns.")
        if "shortBirthDate" in personal and personal["shortBirthDate"] is not None:
            try:
                datetime.strptime(f"2000-{personal['shortBirthDate']}", "%Y-%m-%d")
            except ValueError:
                raise validation_error("personal.shortBirthDate must be in MM-DD format.", value=personal["shortBirthDate"]) from None
        if "nationality" in personal and not isinstance(personal["nationality"], list):
            raise validation_error("personal.nationality must be a list.")
        personal_changes = {column: personal[key] for key, column in (("honorific", "honorific"), ("shortBirthDate", "short_birth_date"), ("nationality", "nationality"), ("pronouns", "pronouns")) if key in personal}
    work_changes: dict[str, Any] = {}
    if work is not None:
        if not isinstance(work, dict) or any(key not in ("title", "department", "site", "startDate", "isManager", "data") for key in work):
            raise validation_error("work can hold title, department, site, startDate, isManager and data.")
        if work.get("data") is not None and not isinstance(work["data"], dict):
            raise validation_error("work.data must be an object.", field="work.data")
        if "title" in work:
            work_changes["title"] = _text(work["title"], "work.title")
        if "department" in work:
            work_changes["department"] = _department(tk, work["department"])
        if "site" in work:
            if work["site"] in (None, ""):
                raise validation_error("work.site cannot be null or empty.", field="work.site")
            site = _site(tk, work["site"])
            work_changes.update({"site": site["name"], "site_id": site["id"]})
        if "startDate" in work:
            work_changes["start_date"] = _day(work["startDate"], "work.startDate")
        if "isManager" in work:
            if not isinstance(work["isManager"], bool):
                raise validation_error("isManager must be a boolean value (true or false), not a string. Use true or false without quotes.", field="work.isManager")
            work_changes["is_manager"] = work["isManager"]
    work_data = (work or {}).get("data") if isinstance(work, dict) else None
    if not (people_changes or root_changes or about_changes or personal_changes or work_changes or work_data):
        raise validation_error("Nothing to update: give at least one field to change.")
    for changes, permission, what in ((people_changes or root_changes, "root:edit", "Changing the name, e-mail or root category"), (about_changes, "about:edit", "Changing the About category"), (personal_changes, "personal:edit", "Changing personal data"), (work_changes or work_data, "work:edit", "Changing the Work category")):
        if changes:
            _need(tk, permission, what)
    current_work = _work(tk, pid)
    if (work_changes or work_data) and current_work is None:
        raise conflict(f"Employee {pid} has no current work entry to update; add one with create_employee_work_entry.")
    if people_changes:
        person = tk.update("people", pid, people_changes)
        _sync_reports_to(tk, person)
    for table, changes in (("roots", root_changes), ("abouts", about_changes), ("personal", personal_changes)):
        if not changes:
            continue
        row = tk.first(table, {"person_id": pid}, order="id")
        if row is None:
            tk.insert(table, {"person_id": pid, **changes})
        else:
            tk.update(table, row["id"], changes)
    if work_changes:
        tk.update("works", current_work["id"], work_changes)
    if work_data:  # free values of the Work category, kept beside the work entry
        _set_details(tk, "works", current_work["id"], {"data": {**(_details(tk, "works", current_work["id"]).get("data") or {}), **work_data}})
    if root_changes or about_changes or personal_changes or work_changes or work_data:
        tk.db.execute("UPDATE people SET updated_at = :n WHERE id = :i", n=tk.now("people", "updated_at"), i=pid)
    return {"employees": [_employee(tk, tk.get("people", pid))]}


def create_person(tk, email, firstName, surname, work, displayName=None, lifecycle=None, metadata=None, root=None, about=None):
    address = _email(tk, email)
    first, last = _name(firstName, "firstName"), _name(surname, "surname")
    if not isinstance(work, dict):
        raise validation_error("work must be an object with site and startDate.", field="work")
    site = _site(tk, work.get("site"), work.get("siteId"))
    start = _day(work.get("startDate"), "work.startDate")
    today = date.fromisoformat(tk.today())
    if not today <= date.fromisoformat(start) < today + timedelta(days=120):
        raise validation_error("work.startDate must be today or later and less than 4 months (120 days) ahead.", field="work.startDate", today=str(today), latest=str(today + timedelta(days=119)))
    is_manager = work.get("isManager", False)
    if not isinstance(is_manager, bool):
        raise validation_error("isManager must be a boolean value (true or false), not a string. Use true or false without quotes.", field="work.isManager")
    manager = manager_work = None
    if work.get("manager") is None and work.get("reportsToIdInCompany") is not None:
        manager = tk.db.one("SELECT p.* FROM people p JOIN works w ON w.person_id = p.id WHERE w.is_current = 1 AND w.soft_delete = 0 AND w.employee_id_in_company = :c ORDER BY p.id LIMIT 1", c=_as_int(work["reportsToIdInCompany"], "work.reportsToIdInCompany"))
        if manager is None:
            raise validation_error(f"No employee has the ID in company {work['reportsToIdInCompany']}.", field="work.reportsToIdInCompany")
    elif work.get("manager") is not None:
        manager = tk.get("people", int(str(work["manager"]))) if str(work["manager"]).isdigit() else None
        if manager is None:
            raise validation_error(f"Manager with ID '{work['manager']}' does not exist.", field="work.manager")
    if manager is not None:
        manager_work = _work(tk, manager["id"])
        if work.get("manager") is not None and work.get("reportsToIdInCompany") is not None and (manager_work or {}).get("employee_id_in_company") != work["reportsToIdInCompany"]:
            raise validation_error("work.manager and work.reportsToIdInCompany name different people.", field="work.reportsToIdInCompany")
        if manager_work is None or not manager_work.get("is_manager"):
            raise validation_error(f"Person with ID '{manager['id']}' cannot be assigned as a manager because their is_manager flag is set to false", field="work.manager")
    title = _text(work.get("title"), "work.title", required=False)
    department = _department(tk, work["department"]) if work.get("department") is not None else None
    phones = {key: _phone(work[key], f"work.{key}") for key in ("workPhone", "workMobile") if work.get(key) is not None}
    if work.get("daysOfPreviousService") is not None:
        if _as_int(work["daysOfPreviousService"], "work.daysOfPreviousService") < 0:
            raise validation_error("work.daysOfPreviousService cannot be negative.", field="work.daysOfPreviousService")
        phones["daysOfPreviousService"] = work["daysOfPreviousService"]
    derived = [key for key in ("directReports", "indirectReports", "secondLevelManager", "tenureDuration") if work.get(key) is not None]
    company_id = work.get("employeeIdInCompany")
    if company_id is not None and tk.db.exists("SELECT 1 FROM works WHERE employee_id_in_company = :c", c=_as_int(company_id, "work.employeeIdInCompany")):
        raise conflict(f"employeeIdInCompany {company_id} is already used by another employee.")
    about_values = {}
    if about is not None:
        _need(tk, "about:edit", "Setting the About category")
        about_values = _about_values(about)
    if root is not None and (not isinstance(root, dict) or any(key not in ("displayName", "avatarUrl", "data") for key in root)):
        raise validation_error("root can hold displayName, avatarUrl and data.")
    stored_metadata: dict[str, Any] = {}
    if metadata is not None:
        if not isinstance(metadata, dict) or not all(isinstance(value, dict) for value in metadata.values()):
            raise validation_error("metadata must be an object of categories, each an object of fields: {category: {field: value}}.")
        categories = {row["category_id"] for row in tk.db.query("SELECT category_id FROM categories")}
        registered = {row["field_id"] for row in tk.db.query("SELECT field_id FROM field_metadata")}
        missing = [f"{category}.{name}" for category, values in metadata.items() for name in values if category not in categories or f"{category}.{name}" not in registered]
        if missing:
            raise validation_error(f"Invalid metadata fields. The following fields do not exist in FieldMetadata: {', '.join(missing)}. Please register these fields first (create_new_field).", fields=missing)
        stored_metadata = metadata
    shown = _text(displayName if displayName is not None else (root or {}).get("displayName"), "displayName", required=False) or f"{first} {last}"
    person = tk.insert("people", {"first_name": first, "surname": last, "email": address, "display_name": shown, "lifecycle": {"status": "active", "hiredDate": start, **(lifecycle if isinstance(lifecycle, dict) else {})}})
    pid = person["id"]
    root_data = {**((root or {}).get("data") or {}), **({"metadata": stored_metadata} if stored_metadata else {})}
    tk.insert("roots", {"person_id": pid, "display_name": shown, "avatar_url": (root or {}).get("avatarUrl") or about_values.get("avatar"), "company_id": tk.db.scalar("SELECT company_id FROM roots ORDER BY id LIMIT 1"), "data": json.dumps(root_data, ensure_ascii=False) if root_data else None})
    tk.insert("abouts", {"person_id": pid, **about_values})
    tk.insert("personal", {"person_id": pid})
    entry = tk.insert("works", {
        "person_id": pid, "is_current": True, "soft_delete": 0, "title": title, "department": department, "site": site["name"], "site_id": site["id"], "start_date": start, "effective_date": start,
        "is_manager": is_manager, "reports_to_id_in_company": manager_work.get("employee_id_in_company") if manager_work else None, "reports_to": _reference(manager),
        "employee_id_in_company": company_id if company_id is not None else pid, "direct_reports": 0,
    })  # fmt: skip
    if phones:
        _set_details(tk, "works", entry["id"], phones)
    tk.insert("lifecycle_history", {"employee_id": pid, "lifecycle_status": "Hired", "employee_status": "Active", "is_current": True, "effective_date": start, "creation_date": tk.now("lifecycle_history", "creation_date")})
    if manager_work:
        _recount_reports(tk, [manager_work.get("employee_id_in_company")])
    created = _employee(tk, tk.get("people", pid))
    if derived:
        created["notes"] = [f"work.{key} is calculated from the reporting lines and the start date; the value given was not stored." for key in derived]
    return created


def _set_lifecycle(tk: Any, person: dict[str, Any], changes: dict[str, Any]) -> None:
    tk.update("people", person["id"], {"lifecycle": {**_lifecycle(person), **changes}})


def invite_employee(tk, employeeId, welcomeWizardId):
    person = _person(tk, employeeId)
    status = _lifecycle(person).get("status")
    if status == "invited":
        raise invalid_transition(f"Person with ID {person['id']} is already invited", current_status=status)
    if status == "terminated":
        raise invalid_transition(f"Person with ID {person['id']} is terminated and cannot be invited.", current_status=status)
    wizard = tk.get("onboarding_wizards", _as_int(welcomeWizardId, "welcomeWizardId"))
    if wizard is None:
        raise validation_error(f"Welcome wizard with ID {welcomeWizardId} does not exist in the onboarding_wizards table. Please provide a valid wizard ID.", field="welcomeWizardId")
    if not wizard.get("is_active"):
        raise validation_error(f"Welcome wizard with ID {wizard['id']} is not active and cannot be used for invitations.", field="welcomeWizardId")
    _set_lifecycle(tk, person, {"status": "invited", "invitedAt": tk.now(), "welcomeWizardId": wizard["id"], "invitedBy": _actor(tk)})
    tk.update("onboarding_wizards", wizard["id"], {"usage_count": int(wizard.get("usage_count") or 0) + 1})
    return {"message": "Invitation submitted successfully.", "employeeId": str(person["id"]), "welcomeWizard": wizard["name"], "delivery": NOT_SENT}


def uninvite_employee(tk, identifier, reason=None):
    person = _person(tk, identifier)
    status = _lifecycle(person).get("status")
    if status == "invitation_revoked":
        raise invalid_transition(f"Person with ID {person['id']} is already uninvited", current_status=status)
    _set_lifecycle(tk, person, {"status": "invitation_revoked", "uninvitedAt": tk.now(), "uninvitedBy": _actor(tk), **({"uninviteReason": reason} if reason else {})})
    return {"message": "Revoke access successful.", "employeeId": str(person["id"])}


def terminate_employee(tk, identifier, terminationDate, noticePeriod=None, lastDayOfWork=None, terminationReason=None, reasonType=None):
    person = _person(tk, identifier)
    status = _lifecycle(person).get("status")
    if status == "terminated":
        raise invalid_transition(f"Person with ID {person['id']} is already terminated", current_status=status)
    day = _day(terminationDate, "terminationDate")
    if day <= tk.today():
        raise validation_error("terminationDate must be greater than the current date.", field="terminationDate", today=tk.today())
    last = _day(lastDayOfWork, "lastDayOfWork", required=False)
    if last is not None and last != day:
        raise validation_error("lastDayOfWork must be equal to terminationDate", field="lastDayOfWork")
    changes: dict[str, Any] = {"status": "terminated", "terminationDate": day, "terminatedAt": tk.now(), "terminatedBy": _actor(tk)}
    if noticePeriod is not None:
        if not isinstance(noticePeriod, dict) or noticePeriod.get("unit") not in ("days", "weeks", "months"):
            raise validation_error(f"noticePeriod.unit must be one of: days, weeks, months. Got: {(noticePeriod or {}).get('unit')!r}", field="noticePeriod.unit")
        if isinstance(noticePeriod.get("length"), bool) or not isinstance(noticePeriod.get("length"), int) or noticePeriod["length"] <= 0:
            raise validation_error("noticePeriod.length: Input should be greater than 0", field="noticePeriod.length")
        changes["noticePeriod"] = {"unit": noticePeriod["unit"], "length": noticePeriod["length"]}
    changes.update({key: value for key, value in (("lastDayOfWork", last), ("terminationReason", terminationReason), ("reasonType", reasonType)) if value})
    _set_lifecycle(tk, person, changes)
    tk.db.execute("UPDATE lifecycle_history SET is_current = 0 WHERE employee_id = :p AND is_current = 1", p=person["id"])
    tk.insert("lifecycle_history", {"employee_id": person["id"], "lifecycle_status": "Terminated", "employee_status": "Inactive", "lifecycle_reason_type": reasonType, "is_current": True, "effective_date": day, "creation_date": tk.now("lifecycle_history", "creation_date")})
    return {"message": "Termination entry added successfully.", "employeeId": str(person["id"]), "terminationDate": day}


def set_start_date(tk, employeeId, startDate, reason=None):
    person = _person(tk, employeeId)
    day = _day(startDate, "startDate")
    if day < tk.today():
        raise validation_error("startDate must be greater than or equal to the current date.", field="startDate", today=tk.today())
    work = _work(tk, person["id"])
    if work is None:
        work = tk.insert("works", {"person_id": person["id"], "is_current": True, "soft_delete": 0, "start_date": day, "effective_date": day, "employee_id_in_company": person["id"], "is_manager": False, "direct_reports": 0})
        previous = None
    else:
        previous = work.get("start_date")
        tk.update("works", work["id"], {"start_date": day, **({"effective_date": day} if work.get("effective_date") == previous else {})})
    extra = _details(tk, "works", work["id"])
    _set_details(tk, "works", work["id"], {"originalStartDate": extra.get("originalStartDate") or previous or day, "activeEffectiveDate": day, **({"startDateReason": reason} if reason else {})})
    return {"message": "Start date was set successfully.", "employeeId": str(person["id"]), "startDate": day, "tenureDuration": _tenure(day, tk.today())}


def _avatar(tk: Any, person: dict[str, Any]) -> dict[str, Any]:
    return {"employeeId": str(person["id"]), "email": person.get("email"), "avatarUrl": _employee_parts(tk, person)["root"]["avatarUrl"]}


def get_avatar_by_email(tk, email):
    if not isinstance(email, str) or not EMAIL.match(email.strip()):
        raise validation_error("Invalid email format", field="email", value=email)
    person = tk.db.one("SELECT * FROM people WHERE lower(email) = lower(:e)", e=email.strip())
    if person is None:
        raise not_found("Employee", email)
    return _avatar(tk, person)


def get_avatar_by_id(tk, employeeId):
    return _avatar(tk, _person(tk, employeeId))


def upload_avatar_by_url(tk, employeeId, url):
    person = _person(tk, employeeId)
    if not isinstance(url, str) or not re.match(r"^https?://\S+$", url):
        raise validation_error("url must start with http:// or https://", field="url", value=url)
    for table, column in (("roots", "avatar_url"), ("abouts", "avatar")):
        row = tk.first(table, {"person_id": person["id"]}, order="id")
        if row is None:
            tk.insert(table, {"person_id": person["id"], column: url, **({"display_name": person.get("display_name")} if table == "roots" else {})})
        else:
            tk.update(table, row["id"], {column: url})
    return {"employees": [{"id": str(person["id"]), "firstName": person.get("first_name"), "surname": person.get("surname"), "email": person.get("email"), "root": {"displayName": person.get("display_name"), "avatarUrl": url}}], "note": "The address is stored as the avatar; the image itself is not fetched in this environment."}


def update_employee_email(tk, id, email):  # noqa: A002
    person = _person(tk, id)
    address = _email(tk, email, taken_by_other_than=person["id"])
    person = tk.update("people", person["id"], {"email": address})
    _sync_reports_to(tk, person)
    return {"employees": [{"id": str(person["id"]), "firstName": person.get("first_name"), "surname": person.get("surname"), "email": person.get("email"), "displayName": person.get("display_name")}]}


# =========================================================================== workforce planning: positions, openings, budgets
# field -> (column, type, description, table the value refers to)
POSITION_FIELDS = {
    "id": ("id", "number", "Position ID", None), "name": ("name", "string", "Position name", None), "title": ("name", "string", "Position name (same as name)", None),
    "description": ("description", "string", "What the position is for", None), "job": ("job", "number", "Job of the position", "jobs"), "jobProfile": ("jobProfile", "number", "Job profile of the position", "job_profiles"),
    "department": ("department", "string", "Department of the position: the name of an item of the Departments list (kept as the ID of a work entry in that department)", "works"), "site": ("site", "number", "Site of the position", "sites"), "employmentType": ("employmentType", "enum", "Permanent, Temporary, ...", None),
    "status": ("status", "enum", "vacant, filled or cancelled", None), "effectiveDate": ("effectiveDate", "date", "Date the position takes effect", None),
    "expectedStartDate": ("expectedStartDate", "date", "Expected start date", None), "positionType": ("positionType", "enum", "growth, replacement, promotion, ...", None),
    "reason": ("reason", "string", "Why the position exists", None), "recruitmentStatus": ("recruitmentStatus", "enum", "open or closed", None),
    "filledBy": ("filledBy", "number", "Employee who fills the position", "people"), "hasOpenRequests": ("hasOpenRequests", "boolean", "Whether requests are open", None),
    "fte": ("fte", "number", "Full-time equivalent", None), "isActive": ("isActive", "boolean", "Whether the position is active", None),
    "createdAt": ("createdAt", "date", "When the position was created", None), "modificationDate": ("modificationDate", "date", "When the position was last changed", None),
    "budget": ("budget", "number", "Position budget", "position_budgets"),
}  # fmt: skip
OPENING_FIELDS = {
    "id": ("id", "number", "Position opening ID", None), "positionId": ("positionId", "number", "Position of the opening", "positions"), "filledBy": ("filledBy", "number", "Employee who fills the opening", "people"),
    "positionOpeningName": ("positionOpeningName", "string", "Name of the opening", None), "name": ("positionOpeningName", "string", "Name of the opening (same as positionOpeningName)", None),
    "status": ("status", "enum", "vacant or filled", None), "expectedStartDate": ("expectedStartDate", "date", "Expected start date", None), "actualStartDate": ("actualStartDate", "date", "Actual start date", None),
    "recruitmentStatus": ("recruitmentStatus", "enum", "open or closed", None), "createdAt": ("createdAt", "date", "When the opening was created", None), "updatedAt": ("updatedAt", "date", "When the opening was last changed", None),
}  # fmt: skip
BUDGET_FIELDS = {
    "id": ("id", "number", "Position budget ID", None), "costCenterId": ("cost_center_id", "number", "Cost center that pays", "cost_centers"),
    "expectedBaseSalaryCurrencyValue": ("expectedBaseSalaryCurrencyValue", "number", "Expected base salary", None), "totalPositionCostCurrencyValue": ("totalPositionCostCurrencyValue", "number", "Total cost of the position", None),
    "salaryPayPeriod": ("salaryPayPeriod", "enum", "Annual, Monthly, ...", None), "currency": ("currency", "string", "Three-letter currency code", None),
    "createdAt": ("created_at", "date", "When the budget was created", None), "updatedAt": ("updated_at", "date", "When the budget was last changed", None),
}  # fmt: skip
READ_ONLY_FIELDS = ("id", "createdAt", "updatedAt", "modificationDate")
CHOICES = {  # (table, column) -> the values the column takes
    ("positions", "status"): ("vacant", "filled", "cancelled"), ("positions", "recruitmentStatus"): ("open", "closed"),
    ("position_openings", "status"): ("vacant", "filled"), ("position_openings", "recruitmentStatus"): ("open", "closed"),
    ("position_budgets", "salaryPayPeriod"): ("Annual", "Monthly", "Weekly", "Daily", "Hourly"),
}  # fmt: skip


def _fields_metadata(kind: str, root: str, known: dict[str, tuple], required: tuple[str, ...]) -> dict[str, Any]:
    fields = [
        {"id": f"{kind}.{name}", "name": name, "type": data_type, "required": name in required, "description": text, "referenceTo": target, "custom": False, "jsonPath": {"root": root, "rawData": f"{root}.{column}"}}
        for name, (column, data_type, text, target) in known.items() if not (name in ("title", "name") and column != name)
    ]  # fmt: skip
    return {"success": True, "count": len(fields), "fields": fields}


def get_all_positions_fields(tk):
    return _fields_metadata("position", "positions", POSITION_FIELDS, ("name",))


def get_all_position_openings_fields(tk):
    return _fields_metadata("position_opening", "position_openings", OPENING_FIELDS, ("positionId", "expectedStartDate"))


def get_all_position_budget_fields(tk):
    return _fields_metadata("position_budget", "position_budgets", BUDGET_FIELDS, ("salaryPayPeriod", "currency"))


def _field_search(tk: Any, table: str, prefix: str, known: dict[str, tuple], fields: Any, filters: Any, human: Any, pagination: Any = None, *, paged: bool = True) -> tuple[list[dict[str, Any]], str | None]:
    if not isinstance(fields, list) or not fields:
        raise validation_error(f"fields must name at least one {prefix}<fieldName>.", field="fields")
    names = [_path_field(path, prefix, known) for path in fields]
    rows = tk.db.query(f"SELECT * FROM {table} ORDER BY id")
    for index, item in enumerate(filters or []):
        column = known[_path_field(item.get("fieldId"), prefix, known, f"filters[{index}].fieldId")][0]
        values = [str(value) for value in item.get("values") or [] if str(value) != ""]
        if not values:
            raise validation_error(f"filters[{index}].values must contain at least one non-empty value.")
        operator = item.get("operator")

        def text(value: Any, column: str = column) -> str:
            stored = tk.from_db(table, column, value)
            return str(stored).lower() if isinstance(stored, bool) else str(int(stored) if isinstance(stored, float) and stored.is_integer() else stored)

        wanted = {value.lower() if value.lower() in ("true", "false") else (value[:-2] if value.endswith(".0") else value) for value in values}
        target = known[_path_field(item.get("fieldId"), prefix, known)][3]

        def matches(row: dict[str, Any], column: str = column, wanted: set[str] = wanted, target: Any = target, values: list[str] = values, text: Any = text) -> bool:
            if text(row.get(column)) in wanted:
                return True
            named = _name_of(tk, target, row.get(column)) if target and target != "position_budgets" else None
            return named is not None and str(named).lower() in {value.lower() for value in values}

        if operator in ("equals", "in"):
            rows = [row for row in rows if matches(row)]
        elif operator in ("notEqual", "notEquals", "notIn"):
            rows = [row for row in rows if not matches(row)]
        elif operator in ("greaterThan", "lessThan"):
            limit = _number(values[0], f"filters[{index}].values[0]")
            rows = [row for row in rows if isinstance(row.get(column), (int, float)) and (row[column] > limit if operator == "greaterThan" else row[column] < limit)]
        else:
            raise validation_error(f"filters[{index}].operator {operator!r} is not supported.")
    cursor = None
    if paged:
        pagination = pagination or {}
        rows, cursor = _page(rows, _limit(pagination.get("limit"), 100, 100), pagination.get("cursor"))
    out = []
    for row in rows:
        entry = {}
        for name in names:
            column, _kind, _text_, target = known[name]
            value = tk.from_db(table, column, row.get(column))
            entry[f"{prefix}{name}"] = {"value": value, "humanReadable": _name_of(tk, target, value) if target and target != "position_budgets" else _readable(value)} if human else {"value": value}
        out.append(entry)
    return out, cursor


def read_company_positions(tk, fields, filters, includeHumanReadable=False):
    rows, _cursor = _field_search(tk, "positions", "/position/", POSITION_FIELDS, fields, filters, includeHumanReadable, paged=False)
    return {"positions": rows, "count": len(rows)}


def read_position_openings(tk, fields, filters, includeHumanReadable=False, pagination=None):
    rows, cursor = _field_search(tk, "position_openings", "/positionOpening/", OPENING_FIELDS, fields, filters, includeHumanReadable, pagination)
    return {"positionOpenings": rows, "next_cursor": cursor}


def read_position_budgets(tk, fields, filters, includeHumanReadable=False, pagination=None):
    rows, cursor = _field_search(tk, "position_budgets", "/positionBudget/", BUDGET_FIELDS, fields, filters, includeHumanReadable, pagination)
    return {"positionBudgets": rows, "next_cursor": cursor}


def _field_values(tk: Any, table: str, prefix: str, known: dict[str, tuple], fields: Any, where: str, *, required: tuple[str, ...] = (), only: tuple[str, ...] | None = None, skip: tuple[str, ...] = ()) -> dict[str, Any]:
    """``{"/position/name": {"value": ...}}`` -> column values, checked against the table."""
    if not isinstance(fields, dict):
        raise validation_error(f"{where}.fields must be an object whose keys start with {prefix}.")
    values: dict[str, Any] = {}
    for path, raw in fields.items():
        if path in skip:
            continue
        name = _path_field(path, prefix, {key: item for key, item in known.items() if key not in READ_ONLY_FIELDS and (only is None or key in only)}, f"{where}: field")
        column, kind, _text_, target = known[name]
        value = _unwrap(raw)
        if value is not None:
            if kind == "date":
                value = _day(value, f"{where}: {path}")
            elif kind == "boolean" and not isinstance(value, bool):
                raise validation_error(f"{where}: {path} must be true or false.")
            elif kind == "number" and target is None:
                value = _number(value, f"{where}: {path}")
            elif (table, column) in CHOICES:
                found = next((choice for choice in CHOICES[(table, column)] if choice.lower() == str(value).lower()), None)
                if found is None:
                    raise validation_error(f"{where}: {path} must be one of {', '.join(CHOICES[(table, column)])}.", field=path, value=value)
                value = found
            elif column == "currency" and not (isinstance(value, str) and CURRENCY.match(value)):
                raise validation_error(f"{where}: {path} must be a three-letter currency code such as USD.", field=path, value=value)
            elif target == "works" and not (isinstance(value, int) and not isinstance(value, bool)) and not str(value).isdigit():
                department = _department(tk, value)
                entry = tk.db.one("SELECT id FROM works WHERE department = :d AND is_current = 1 AND soft_delete = 0 ORDER BY id LIMIT 1", d=department)
                if entry is None:
                    raise validation_error(f"{where}: {path}: nobody works in the department '{department}' yet, so a position cannot be placed in it.", field=path)
                value = entry["id"]
            elif target is not None and tk.get(target, _as_int(value, f"{where}: {path}")) is None:
                raise validation_error(f"{where}: {path} {value} does not exist ({target.replace('_', ' ')}).", field=path)
        values[column] = value
    missing = [f"{prefix}{name}" for name in required if values.get(known[name][0]) in (None, "")]
    if missing:
        raise validation_error(f"{where}: missing required field(s) {', '.join(missing)}.")
    return values


def _position(tk: Any, position_id: Any, *, open_only: bool = False) -> dict[str, Any]:
    row = tk.get("positions", _as_int(position_id, "positionId"))
    if row is None:
        raise not_found("Position", position_id)
    if open_only and row.get("status") == "cancelled":
        raise invalid_transition(f"Position {row['id']} is cancelled.", current_status="cancelled")
    return row


def _items(items: Any, object_type: str, *, most: int) -> list[dict[str, Any]]:
    if not isinstance(items, list) or not 1 <= len(items) <= most:
        raise validation_error(f"items must hold between 1 and {most} entr{'y' if most == 1 else 'ies'}." if most > 1 else "items must contain exactly one entry.", field="items")
    for index, item in enumerate(items):
        if not isinstance(item, dict) or item.get("objectType", object_type) != object_type:
            raise validation_error(f"items[{index}].objectType must be '{object_type}'.")
    return items


def _nested(fields: dict[str, Any], key: str, where: str) -> Any:
    value = fields.get(key)
    if value is not None and not (isinstance(value, dict) and isinstance(value.get("fields"), dict)):
        raise validation_error(f"{where}: {key} must be {{\"fields\": {{...}}}}.")
    return value["fields"] if value else None


def create_positions(tk, items):
    plans = []
    for index, item in enumerate(_items(items, "position", most=10)):
        where = f"items[{index}]"
        fields = item.get("fields") if isinstance(item.get("fields"), dict) else {}
        opening_fields = _nested(fields, "/position/positionOpening", where)
        budget_fields = _nested(fields, "/position/positionBudget", where)
        if opening_fields is None:
            raise validation_error(f"{where}: a position needs an opening: /position/positionOpening = {{\"fields\": {{\"/positionOpening/expectedStartDate\": {{\"value\": \"YYYY-MM-DD\"}}}}}}.")
        position = _field_values(tk, "positions", "/position/", POSITION_FIELDS, fields, where, required=("name",), skip=("/position/positionOpening", "/position/positionBudget"))
        opening = _field_values(tk, "position_openings", "/positionOpening/", OPENING_FIELDS, opening_fields, f"{where} opening", required=("expectedStartDate",), only=("positionOpeningName", "name", "expectedStartDate", "recruitmentStatus"))
        budget = _field_values(tk, "position_budgets", "/positionBudget/", BUDGET_FIELDS, budget_fields, f"{where} budget", required=("salaryPayPeriod", "currency")) if budget_fields is not None else None
        if budget is not None and position.get("budget") is not None:
            raise validation_error(f"{where}: give either /position/budget (an existing budget) or /position/positionBudget (a new one), not both.")
        plans.append((position, opening, budget))
    created: dict[str, list[int]] = {"positionIds": [], "positionOpeningIds": [], "positionBudgetIds": []}
    for position, opening, budget in plans:
        if budget is not None:
            position["budget"] = tk.insert("position_budgets", budget)["id"]
            created["positionBudgetIds"].append(position["budget"])
        row = tk.insert("positions", {"status": "vacant", "isActive": True, "hasOpenRequests": False, "expectedStartDate": opening.get("expectedStartDate"), "recruitmentStatus": opening.get("recruitmentStatus"), **{key: value for key, value in position.items() if value is not None}})
        created["positionIds"].append(row["id"])
        created["positionOpeningIds"].append(tk.insert("position_openings", {"positionId": row["id"], "status": "vacant", **opening})["id"])
    return created


def create_position_openings(tk, positionId, items):
    position = _position(tk, positionId, open_only=True)
    plans = [_field_values(tk, "position_openings", "/positionOpening/", OPENING_FIELDS, item.get("fields"), f"items[{index}]", required=("expectedStartDate",), only=("positionOpeningName", "name", "expectedStartDate", "recruitmentStatus")) for index, item in enumerate(_items(items, "positionOpening", most=10))]
    return {"positionId": position["id"], "positionOpeningIds": [tk.insert("position_openings", {"positionId": position["id"], "status": "vacant", **values})["id"] for values in plans]}


def update_position(tk, positionId, items):
    position = _position(tk, positionId)
    changes: dict[str, Any] = {}
    for index, item in enumerate(_items(items, "position", most=10)):
        changes.update(_field_values(tk, "positions", "/position/", POSITION_FIELDS, item.get("fields"), f"items[{index}]"))
    if not changes:
        raise validation_error("Nothing to update: give at least one /position/ field.")
    if changes.get("status") == "cancelled":
        raise validation_error("A position is cancelled with cancel_position.", field="/position/status")
    if "name" in changes and not changes["name"]:
        raise validation_error("/position/name cannot be empty.")
    tk.update("positions", position["id"], changes)
    return {"positionId": position["id"]}


def _opening(tk: Any, position: dict[str, Any], opening_id: Any) -> dict[str, Any]:
    row = tk.get("position_openings", _as_int(opening_id, "positionOpeningId"))
    if row is None or row["positionId"] != position["id"]:
        raise not_found("Position opening", opening_id, positionId=position["id"])
    return row


def update_position_opening(tk, positionId, positionOpeningId, items):
    position = _position(tk, positionId)
    opening = _opening(tk, position, positionOpeningId)
    item = _items(items, "positionOpening", most=1)[0]
    changes = _field_values(tk, "position_openings", "/positionOpening/", OPENING_FIELDS, item.get("fields"), "items[0]", required=("expectedStartDate",), only=("positionOpeningName", "name", "expectedStartDate", "recruitmentStatus"))
    tk.update("position_openings", opening["id"], changes)
    return {"positionId": position["id"], "positionOpeningId": opening["id"]}


def delete_position_opening(tk, positionId, positionOpeningId):
    position = _position(tk, positionId)
    opening = _opening(tk, position, positionOpeningId)
    tk.delete("position_openings", {"id": opening["id"]})
    return {"positionId": position["id"], "positionOpeningId": opening["id"], "deleted": True}


def create_position_budget(tk, positionId, items):
    position = _position(tk, positionId, open_only=True)
    item = _items(items, "positionBudget", most=1)[0]
    values = _field_values(tk, "position_budgets", "/positionBudget/", BUDGET_FIELDS, item.get("fields"), "items[0]", required=("salaryPayPeriod", "currency"))
    if position.get("budget") is not None:
        raise conflict(f"Position {position['id']} already has budget {position['budget']}; change it with update_position_budget.", positionBudgetId=position["budget"])
    budget = tk.insert("position_budgets", values)
    tk.update("positions", position["id"], {"budget": budget["id"]})
    return {"positionId": position["id"], "positionBudgetId": budget["id"]}


def update_position_budget(tk, positionId, positionBudgetId, items):
    position = _position(tk, positionId)
    budget = tk.get("position_budgets", _as_int(positionBudgetId, "positionBudgetId"))
    if budget is None or position.get("budget") != budget["id"]:
        raise not_found("Position budget", positionBudgetId, positionId=position["id"])
    item = _items(items, "positionBudget", most=1)[0]
    changes = _field_values(tk, "position_budgets", "/positionBudget/", BUDGET_FIELDS, item.get("fields"), "items[0]")
    if not changes:
        raise validation_error("Nothing to update: give at least one /positionBudget/ field.")
    if any(changes.get(column) in (None, "") for column in ("salaryPayPeriod", "currency") if column in changes):
        raise validation_error("/positionBudget/salaryPayPeriod and /positionBudget/currency cannot be emptied.")
    tk.update("position_budgets", budget["id"], changes)
    return {"positionId": position["id"], "positionBudgetId": budget["id"]}


def cancel_position(tk, positionId):
    position = _position(tk, positionId, open_only=True)
    tk.update("positions", position["id"], {"status": "cancelled"})
    return {"positionId": position["id"], "status": "cancelled"}


# =========================================================================== onboarding
def get_onboarding_wizards(tk, active_only=False):
    rows = tk.db.query("SELECT * FROM onboarding_wizards ORDER BY id")
    wizards = [
        {"id": row["id"], "name": row["name"], "description": row.get("description"), "category": row.get("category"), "isActive": bool(row.get("is_active")), "isDefault": bool(row.get("is_default")),
         "tasks": _json(row.get("tasks"), []), "config": _json(row.get("config"), {}), "usageCount": row.get("usage_count"), "createdBy": row.get("created_by"), "createdAt": row.get("created_at"), "updatedAt": row.get("updated_at")}
        for row in rows if row.get("is_active") or not active_only
    ]  # fmt: skip
    return {"wizards": wizards, "total": len(wizards)}


# =========================================================================== employee tables (work, employment, lifecycle, salary, ...)
def _work_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    extra = _details(tk, "works", row["id"])
    return {
        "id": row["id"], "employeeId": str(row["person_id"]), "effectiveDate": row.get("effective_date"), "endEffectiveDate": row.get("end_effective_date"), "isCurrent": bool(row.get("is_current")),
        "title": row.get("title"), "department": row.get("department"), "site": row.get("site"), "siteId": row.get("site_id"), "startDate": row.get("start_date"), "isManager": bool(row.get("is_manager")),
        "reportsTo": _json(row.get("reports_to"), None), "reportsToIdInCompany": row.get("reports_to_id_in_company"), "workChangeType": extra.get("workChangeType"), "reason": extra.get("reason"),
        "customColumns": extra.get("customColumns") or {}, "canBeDeleted": not row.get("is_current"), "creationDate": row.get("created_at"), "modificationDate": row.get("updated_at"),
    }  # fmt: skip


def _employment_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    extra = _details(tk, "employment_history", row["id"])
    return {
        "id": row["id"], "employeeId": str(row["employee_id"]), "effectiveDate": row.get("effective_date"), "isCurrent": bool(row.get("is_current")), "contract": row.get("contract"), "type": row.get("contract_type"),
        "employmentType": row.get("employment_type"), "employmentStatus": row.get("employment_status"), "salaryPayType": row.get("salary_pay_type"), "flsaCode": row.get("flsa_code"), "weeklyHours": row.get("weekly_hours"),
        "fte": row.get("fte"), "reason": extra.get("reason"), "personalWorkingPatternType": extra.get("personalWorkingPatternType"), "actualWorkingPattern": extra.get("actualWorkingPattern"),
        "calendarName": extra.get("calendarName"), "calendarId": extra.get("calendarId"), "customColumns": extra.get("customColumns") or {}, "canBeDeleted": bool(row.get("can_be_deleted")),
        "creationDate": row.get("creation_date"), "modificationDate": row.get("updated_at"),
    }  # fmt: skip


def _lifecycle_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "employeeId": str(row["employee_id"]), "effectiveDate": row.get("effective_date"), "status": row.get("lifecycle_status"), "employeeStatus": row.get("employee_status"),
            "reasonType": row.get("lifecycle_reason_type"), "workChangeType": row.get("work_change_type"), "isCurrent": bool(row.get("is_current")), "creationDate": row.get("creation_date")}  # fmt: skip


def _salary_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    extra = _details(tk, "salary_history", row["id"])
    return {"id": row["id"], "employeeId": str(row["employee_id"]), "effectiveDate": row.get("effective_date"), "isCurrent": bool(row.get("is_current")), "base": {"value": row.get("base_salary"), "currency": row.get("currency")},
            "payPeriod": row.get("pay_period"), "payFrequency": row.get("pay_frequency"), "workChangeType": extra.get("workChangeType"), "reason": extra.get("reason"), "customColumns": extra.get("customColumns") or {},
            "canBeDeleted": bool(row.get("can_be_deleted")), "creationDate": row.get("creation_date")}  # fmt: skip


TABLES = {  # tool family -> (table, employee column, how an entry is shown, what an entry is called)
    "work": ("works", "person_id", _work_out, "Work entry"),
    "employment": ("employment_history", "employee_id", _employment_out, "Employment entry"),
    "lifecycle": ("lifecycle_history", "employee_id", _lifecycle_out, "Lifecycle entry"),
    "salary": ("salary_history", "employee_id", _salary_out, "Salary entry"),
}


def _entries(tk: Any, family: str, person_ids: list[int] | None = None) -> list[dict[str, Any]]:
    table, column, show, _label = TABLES[family]
    live = "soft_delete = 0" if tk.table(table).has("soft_delete") else "1 = 1"
    order = "effective_date DESC, id DESC" if tk.table(table).has("effective_date") else "id"
    rows = tk.db.query(f"SELECT * FROM {table} WHERE {live} ORDER BY {column}, {order}")
    return [show(tk, row) for row in rows if person_ids is None or row[column] in person_ids]


def _bulk(tk: Any, family: str, limit: Any, cursor: Any, employee_ids: Any) -> dict[str, Any]:
    ids = None
    errors: list[dict[str, Any]] = []
    if employee_ids not in (None, ""):
        parts = [part.strip() for part in str(employee_ids).split(",") if part.strip()]
        if len(parts) > 200 or not all(part.isdigit() for part in parts):
            raise validation_error("employeeIds must be a comma separated list of at most 200 numeric employee IDs.", field="employeeIds")
        ids = [int(part) for part in parts]
        errors = [{"employeeId": str(key), "error": "Employee not found"} for key in ids if tk.get("people", key) is None]
    page, nxt = _page(_entries(tk, family, ids), _limit(limit, 50, 200), cursor)
    return {"results": page, "response_metadata": {"next_cursor": nxt}, "errors": errors}


def get_bulk_people_work(tk, limit=None, cursor=None, employeeIds=None):
    return _bulk(tk, "work", limit, cursor, employeeIds)


def get_bulk_lifecycle_history(tk, limit=None, cursor=None, employeeIds=None):
    return _bulk(tk, "lifecycle", limit, cursor, employeeIds)


def get_bulk_employment_history(tk, limit=None, cursor=None, employeeIds=None):
    return _bulk(tk, "employment", limit, cursor, employeeIds)


def get_bulk_payroll_history(tk, limit=None, cursor=None, employeeIds=None):
    return _bulk(tk, "salary", limit, cursor, employeeIds)


def get_employee_work_history(tk, id):  # noqa: A002
    return {"values": _entries(tk, "work", [_person(tk, id)["id"]])}


def get_employee_employment_history(tk, id):  # noqa: A002
    return {"values": _entries(tk, "employment", [_person(tk, id)["id"]])}


def get_employee_lifecycle_history(tk, id):  # noqa: A002
    return {"values": _entries(tk, "lifecycle", [_person(tk, id)["id"]])}


def get_employee_payroll_history(tk, id):  # noqa: A002
    return {"values": _entries(tk, "salary", [_person(tk, id)["id"]])}


def search_actual_payments(tk, filters, pagination=None):
    ids: list[int] | None = None
    earliest = latest = None
    for index, item in enumerate(filters or []):
        path, operator = item.get("fieldPath"), item.get("operator")
        if path == "employeeId":
            values = item.get("values") or ([item["value"]] if item.get("value") is not None else [])
            if operator != "equals" or not values or len(values) > 200:
                raise validation_error(f"filters[{index}]: employeeId takes the operator 'equals' and 1 to 200 values.")
            ids = [_as_int(value, f"filters[{index}].values") for value in values]
        elif path == "payDate":
            day = _day(item.get("value") if item.get("value") is not None else (item.get("values") or [None])[0], f"filters[{index}].value")
            if operator == "greaterThanOrEquals":
                earliest = day
            elif operator == "lessThanOrEquals":
                latest = day
            else:
                raise validation_error(f"filters[{index}]: payDate takes 'greaterThanOrEquals' or 'lessThanOrEquals'.")
        else:
            raise validation_error(f"filters[{index}].fieldPath must be 'employeeId' or 'payDate'.")
    if ids is None:
        raise validation_error("An employeeId filter is required.", field="filters")
    rows = [row for row in tk.db.query("SELECT * FROM actual_payments ORDER BY payment_date, id") if row["employee_id"] in ids and (earliest is None or str(row["payment_date"]) >= earliest) and (latest is None or str(row["payment_date"]) <= latest)]
    pagination = pagination or {}
    page, nxt = _page(rows, _limit(pagination.get("limit"), 50, 200), pagination.get("cursor"))
    results = [{"id": row["id"], "employeeId": str(row["employee_id"]), "payDate": row.get("payment_date"), "amount": {"value": row.get("payment_amount"), "currency": row.get("currency")}, "payType": row.get("payment_type"),
                "paymentMethod": row.get("payment_method"), "payPeriodStart": row.get("pay_period_start"), "payPeriodEnd": row.get("pay_period_end"), "paymentReference": row.get("payment_reference"), "status": row.get("status")} for row in page]  # fmt: skip
    return {"results": results, "response_metadata": {"next_cursor": nxt}}


def get_payroll_history(tk, department=None, showInactive=False):
    employees = []
    for person in tk.db.query("SELECT * FROM people ORDER BY id"):
        if not showInactive and not _is_active(person):
            continue
        work = _work(tk, person["id"]) or {}
        if department is not None and str(work.get("department") or "").lower() != str(department).strip().lower():
            continue
        salary = tk.db.one("SELECT * FROM salary_history WHERE employee_id = :p AND is_current = 1 AND soft_delete = 0 ORDER BY effective_date DESC, id DESC LIMIT 1", p=person["id"])
        employees.append({
            "id": str(person["id"]), "displayName": person.get("display_name"), "email": person.get("email"),
            "work": {"title": work.get("title"), "department": work.get("department"), "site": work.get("site"), "startDate": work.get("start_date")},
            "payroll": {"salary": {"payment": {"value": salary.get("base_salary"), "currency": salary.get("currency")}, "payPeriod": salary.get("pay_period"), "payFrequency": salary.get("pay_frequency"), "effectiveDate": salary.get("effective_date")} if salary else None},
        })  # fmt: skip
    return {"employees": employees, "total": len(employees)}


def _entry(tk: Any, family: str, person: dict[str, Any], entry_id: Any) -> dict[str, Any]:
    """An entry of an employee table. One that is deleted, or belongs to somebody else, does not exist."""
    table, column, _show, label = TABLES[family]
    row = tk.get(table, _as_int(entry_id, "entry_id"))
    if row is None or row[column] != person["id"] or row.get("soft_delete"):
        raise not_found(label, entry_id, message="Requested entry not found. Nothing was changed.", employeeId=str(person["id"]))
    return row


def _place(tk: Any, family: str, person_id: int, effective: str) -> dict[str, Any]:
    """Where a new entry stands in the employee's history.

    An entry that is in effect today and newer than the current one becomes the current entry; the
    entry it replaces is closed. Any other entry (older, or dated in the future) is history.
    """
    table, column, _show, _label = TABLES[family]
    current = tk.db.one(f"SELECT * FROM {table} WHERE {column} = :p AND is_current = 1 AND soft_delete = 0 ORDER BY effective_date DESC, id DESC LIMIT 1", p=person_id)
    takes_over = effective <= tk.today() and (current is None or str(current.get("effective_date") or "") <= effective)
    return {"current": current, "takes_over": takes_over}


def _close(tk: Any, family: str, entry: dict[str, Any] | None, effective: str) -> None:
    if entry is None:
        return
    table = TABLES[family][0]
    changes: dict[str, Any] = {"is_current": False}
    if tk.table(table).has("can_be_deleted"):
        changes["can_be_deleted"] = True
    if tk.table(table).has("end_effective_date"):
        changes["end_effective_date"] = effective
    tk.update(table, entry["id"], changes)


def _manager_reference(tk: Any, reports_to: Any) -> tuple[Any, Any]:
    """``reportsTo`` of a work entry -> (id in company, stored reference). The names come from the manager's own record."""
    if reports_to is None:
        return None, None
    if not isinstance(reports_to, dict) or reports_to.get("id") in (None, ""):
        raise validation_error("reportsTo.id is required when reportsTo is given.", field="reportsTo.id")
    manager = _person(tk, reports_to["id"], "Manager")
    work = _work(tk, manager["id"]) or {}
    return work.get("employee_id_in_company", manager["id"]), _reference(manager)


def _same_day_site(tk: Any, person_id: int, effective: str, site_id: Any, *, other_than: int | None = None) -> None:
    clash = tk.db.one("SELECT id FROM works WHERE person_id = :p AND soft_delete = 0 AND effective_date = :d AND COALESCE(site_id, -1) = COALESCE(:s, -1) AND id != :o ORDER BY id LIMIT 1", p=person_id, d=effective, s=site_id, o=other_than if other_than is not None else -1)
    if clash is not None:
        raise conflict(f"Work entry {clash['id']} already has the effective date {effective} at that site.", entry_id=clash["id"])


def create_employee_work_entry(tk, id, effectiveDate, site=None, siteId=None, title=None, department=None, reason=None, reportsTo=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    effective = _day(effectiveDate, "effectiveDate")
    place = _site(tk, site, siteId)
    department = _department(tk, department) if department is not None else None
    _same_day_site(tk, person["id"], effective, place["id"])
    company_id, reference = _manager_reference(tk, reportsTo)
    spot = _place(tk, "work", person["id"], effective)
    current = spot["current"] or {}
    later = tk.db.scalar("SELECT MIN(effective_date) FROM works WHERE person_id = :p AND soft_delete = 0 AND effective_date > :d", p=person["id"], d=effective)
    if spot["takes_over"]:
        _close(tk, "work", spot["current"], effective)
    row = tk.insert("works", {
        "person_id": person["id"], "is_current": spot["takes_over"], "soft_delete": 0, "title": title, "department": department, "site": place["name"], "site_id": place["id"],
        "start_date": current.get("start_date"), "effective_date": effective, "end_effective_date": None if spot["takes_over"] else later, "is_manager": bool(current.get("is_manager")),
        "reports_to_id_in_company": company_id, "reports_to": reference, "employee_id_in_company": current.get("employee_id_in_company", person["id"]), "direct_reports": current.get("direct_reports") or 0,
        "job_profile_id": None,
    })  # fmt: skip
    _set_details(tk, "works", row["id"], {"reason": reason, "customColumns": customColumns or None})
    if spot["takes_over"]:
        _recount_reports(tk, [company_id, current.get("reports_to_id_in_company")])
    return {"values": [_work_out(tk, tk.get("works", row["id"]))]}


def update_employee_work_entry(tk, id, entry_id, effectiveDate, title=None, department=None, site=None, siteId=None, workChangeType=None, reason=None, reportsTo=None, customColumns=None, patchUpdate=False):  # noqa: A002
    person = _person(tk, id)
    entry = _entry(tk, "work", person, entry_id)
    effective = _day(effectiveDate, "effectiveDate")
    place = _site(tk, site, siteId, required=False)
    department = _department(tk, department) if department is not None else None
    company_id, reference = _manager_reference(tk, reportsTo)
    given = {"title": title, "department": department, "site": place["name"] if place else None, "site_id": place["id"] if place else None, "reports_to_id_in_company": company_id, "reports_to": reference}
    extra = {"workChangeType": workChangeType, "reason": reason, "customColumns": customColumns or None}
    if patchUpdate:  # legacy: keep what is not given
        if place is None:
            given.pop("site"), given.pop("site_id")
        if reportsTo is None:
            given.pop("reports_to_id_in_company"), given.pop("reports_to")
        given = {key: value for key, value in given.items() if value is not None or key in ("reports_to_id_in_company", "reports_to")}
        extra = {key: value for key, value in extra.items() if value is not None}
    _same_day_site(tk, person["id"], effective, given.get("site_id", entry.get("site_id")), other_than=entry["id"])
    tk.update("works", entry["id"], {"effective_date": effective, **given})
    _set_details(tk, "works", entry["id"], extra)  # a key given as None is removed; what the entry holds besides (phones, ...) stays
    if entry.get("is_current"):
        _recount_reports(tk, [given.get("reports_to_id_in_company"), entry.get("reports_to_id_in_company")])
    return {"values": [_work_out(tk, tk.get("works", entry["id"]))]}


def _soft_delete(tk: Any, family: str, employee_id: Any, entry_id: Any) -> dict[str, Any]:
    person = _person(tk, employee_id)
    entry = _entry(tk, family, person, entry_id)
    table, _column, _show, label = TABLES[family]
    deletable = bool(entry.get("can_be_deleted")) if tk.table(table).has("can_be_deleted") else not entry.get("is_current") if tk.table(table).has("is_current") else True
    if not deletable:
        raise conflict(f"{label} {entry['id']} cannot be deleted" + (": it is the employee's current entry." if entry.get("is_current") else "."), entry_id=entry["id"], can_be_deleted=False)
    tk.update(table, entry["id"], {"soft_delete": 1})
    return {"message": f"{label} {entry['id']} of employee {person['id']} was deleted.", "entryId": entry["id"], "employeeId": str(person["id"])}


def delete_employee_work_entry(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "work", id, entry_id)


def _employment_values(contract: Any, kind: Any, pay_type: Any, flsa: Any, weekly_hours: Any, fte: Any) -> dict[str, Any]:
    for name, value in (("weeklyHours", weekly_hours), ("fte", fte)):
        if value is not None and _number(value, name) < 0:
            raise validation_error(f"{name} cannot be negative.", field=name)
    return {"contract": contract, "contract_type": kind, "employment_type": {"Full-Time": "Full-time", "Part-Time": "Part-time"}.get(contract), "salary_pay_type": pay_type, "flsa_code": flsa, "weekly_hours": weekly_hours, "fte": fte}


def _same_day(tk: Any, family: str, person_id: int, effective: str, *, other_than: int | None = None) -> None:
    table, column, _show, label = TABLES[family]
    clash = tk.db.one(f"SELECT id FROM {table} WHERE {column} = :p AND soft_delete = 0 AND effective_date = :d AND id != :o ORDER BY id LIMIT 1", p=person_id, d=effective, o=other_than if other_than is not None else -1)
    if clash is not None:
        raise conflict(f"{label} {clash['id']} already has the effective date {effective}.", entry_id=clash["id"])


def create_employee_employment_entry(tk, id, effectiveDate, reason=None, personalWorkingPatternType=None, contract=None, type=None, salaryPayType=None, flsaCode=None, weeklyHours=None, fte=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    effective = _day(effectiveDate, "effectiveDate")
    values = _employment_values(contract, type, salaryPayType, flsaCode, weeklyHours, fte)
    _same_day(tk, "employment", person["id"], effective)
    spot = _place(tk, "employment", person["id"], effective)
    if spot["takes_over"]:
        _close(tk, "employment", spot["current"], effective)
    now = tk.now("employment_history", "creation_date")
    row = tk.insert("employment_history", {"employee_id": person["id"], "is_current": spot["takes_over"], "can_be_deleted": not spot["takes_over"], "employment_status": (spot["current"] or {}).get("employment_status") or "Active", "effective_date": effective, "creation_date": now, "soft_delete": 0, **values})
    _set_details(tk, "employment_history", row["id"], {"reason": reason, "personalWorkingPatternType": personalWorkingPatternType, "customColumns": customColumns or None})
    return {"values": [_employment_out(tk, row)]}


def update_employee_employment_entry(tk, id, entry_id, effectiveDate, reason=None, personalWorkingPatternType=None, actualWorkingPattern=None, contract=None, type=None, salaryPayType=None, flsaCode=None, weeklyHours=None, fte=None, calendarName=None, calendarId=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    entry = _entry(tk, "employment", person, entry_id)
    effective = _day(effectiveDate, "effectiveDate")
    values = _employment_values(contract, type, salaryPayType, flsaCode, weeklyHours, fte)
    _same_day(tk, "employment", person["id"], effective, other_than=entry["id"])
    row = tk.update("employment_history", entry["id"], {"effective_date": effective, **values})
    _set_details(tk, "employment_history", entry["id"], {"reason": reason, "personalWorkingPatternType": personalWorkingPatternType, "actualWorkingPattern": actualWorkingPattern, "calendarName": calendarName, "calendarId": calendarId, "customColumns": customColumns or None}, replace=True)
    return {"values": [_employment_out(tk, row)]}


def delete_employee_employment_entry(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "employment", id, entry_id)


def _money(amount: Any, name: str, *, positive: bool = True) -> tuple[float, str]:
    if not isinstance(amount, dict) or amount.get("value") is None or amount.get("currency") is None:
        raise validation_error(f"{name} needs both value and currency.", field=name)
    value = _number(amount["value"], f"{name}.value")
    if positive and value <= 0:
        raise validation_error(f"{name}.value must be a positive number.", field=f"{name}.value")
    if not isinstance(amount["currency"], str) or not CURRENCY.match(amount["currency"]):
        raise validation_error(f"{name}.currency must be exactly 3 uppercase letters (USD, EUR, GBP).", field=f"{name}.currency", value=amount["currency"])
    return value, amount["currency"]


def create_employee_salary_entry(tk, id, base, payPeriod, effectiveDate=None, payFrequency=None, workChangeType=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    value, currency = _money(base, "base")
    effective = _day(effectiveDate, "effectiveDate", required=False) or tk.today()
    _same_day(tk, "salary", person["id"], effective)
    spot = _place(tk, "salary", person["id"], effective)
    if spot["takes_over"]:
        _close(tk, "salary", spot["current"], effective)
    row = tk.insert("salary_history", {"employee_id": person["id"], "is_current": spot["takes_over"], "can_be_deleted": not spot["takes_over"], "base_salary": int(value) if float(value).is_integer() else value, "currency": currency, "pay_frequency": payFrequency, "pay_period": payPeriod, "effective_date": effective, "creation_date": tk.now("salary_history", "creation_date"), "soft_delete": 0})
    _set_details(tk, "salary_history", row["id"], {"workChangeType": workChangeType, "customColumns": customColumns or None, "changedBy": _actor(tk)})
    return {"values": [_salary_out(tk, row)]}


def delete_employee_salary_entry(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "salary", id, entry_id)


# --------------------------------------------------------------------------- equity grants
def _equity_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"], "employeeId": str(row["employee_id"]), "effectiveDate": row.get("effective_date"), "equityType": row.get("equity_type"), "quantity": row.get("quantity"), "grantType": row.get("grant_type"),
        "grantNumber": row.get("grant_number"), "grantDate": row.get("grant_date"), "grantStatus": row.get("grant_status"),
        "exercisePrice": {"value": row["exercise_price_value"], "currency": row.get("exercise_price_currency")} if row.get("exercise_price_value") is not None else None,
        "vestingCommencementDate": row.get("vesting_commencement_date"), "vestingTerm": row.get("vesting_term"), "vestingSchedule": row.get("vesting_schedule"), "vestedQuantity": row.get("vested_quantity"),
        "optionExpiration": row.get("option_expiration"), "reason": row.get("reason"), "consentNumber": row.get("consent_number"), "customColumns": _json(row.get("custom_columns"), {}) or {},
        "canBeDeleted": bool(row.get("can_be_deleted")), "creationDate": row.get("created_at"), "modificationDate": row.get("updated_at"),
    }  # fmt: skip


TABLES["equity"] = ("equity_grants", "employee_id", _equity_out, "Equity grant")


def _equity_values(effective: Any, quantity: Any, equity_type: Any, grant_type: Any, grant_number: Any, grant_date: Any, grant_status: Any, price: Any, vesting_start: Any, vesting_term: Any, vesting_schedule: Any, vested: Any, expiration: Any, reason: Any, consent: Any, custom: Any) -> dict[str, Any]:
    amount = _number(quantity, "quantity")
    if amount <= 0:
        raise validation_error("quantity must be a positive number.", field="quantity")
    if vested is not None and not 0 <= _number(vested, "vestedQuantity") <= amount:
        raise validation_error("vestedQuantity must be between 0 and quantity.", field="vestedQuantity")
    if grant_number is not None and not isinstance(grant_number, str) and _number(grant_number, "grantNumber") <= 0:
        raise validation_error("grantNumber must be positive.", field="grantNumber")
    if vesting_schedule is not None and _as_int(vesting_schedule, "vestingSchedule") <= 0:
        raise validation_error("vestingSchedule must be a positive number of months.", field="vestingSchedule")
    price_value, price_currency = _money(price, "exercisePrice") if price is not None else (None, None)
    return {
        "effective_date": _day(effective, "effectiveDate"), "quantity": amount, "equity_type": _text(equity_type, "equityType"), "grant_type": grant_type, "grant_number": None if grant_number is None else str(grant_number),
        "grant_date": _day(grant_date, "grantDate", required=False), "grant_status": grant_status, "exercise_price_value": price_value, "exercise_price_currency": price_currency,
        "vesting_commencement_date": _day(vesting_start, "vestingCommencementDate", required=False), "vesting_term": vesting_term, "vesting_schedule": vesting_schedule, "vested_quantity": vested,
        "option_expiration": _day(expiration, "optionExpiration", required=False), "reason": reason, "consent_number": consent, "custom_columns": custom or None,
    }  # fmt: skip


def get_employee_equity_grants(tk, id):  # noqa: A002
    return {"values": _entries(tk, "equity", [_person(tk, id)["id"]])}


def create_employee_equity_grant(tk, id, effectiveDate, quantity, equityType, grantType=None, grantNumber=None, grantDate=None, grantStatus=None, exercisePrice=None, vestingCommencementDate=None, vestingTerm=None, vestingSchedule=None, optionExpiration=None, reason=None, consentNumber=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    values = _equity_values(effectiveDate, quantity, equityType, grantType, grantNumber, grantDate, grantStatus, exercisePrice, vestingCommencementDate, vestingTerm, vestingSchedule, None, optionExpiration, reason, consentNumber, customColumns)
    row = tk.insert("equity_grants", {"employee_id": person["id"], "can_be_deleted": True, "soft_delete": 0, **values})
    return {"values": [_equity_out(tk, row)]}


def update_employee_equity_grant(tk, id, entry_id, effectiveDate, equityType, quantity, grantType=None, grantNumber=None, grantDate=None, grantStatus=None, exercisePrice=None, vestingCommencementDate=None, vestingTerm=None, vestingSchedule=None, vestedQuantity=None, optionExpiration=None, reason=None, consentNumber=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    entry = _entry(tk, "equity", person, entry_id)
    values = _equity_values(effectiveDate, quantity, equityType, grantType, grantNumber, grantDate, grantStatus, exercisePrice, vestingCommencementDate, vestingTerm, vestingSchedule, vestedQuantity, optionExpiration, reason, consentNumber, customColumns)
    return {"values": [_equity_out(tk, tk.update("equity_grants", entry["id"], values))]}


def delete_employee_equity_grant(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "equity", id, entry_id)


# --------------------------------------------------------------------------- variable payments
def _variable_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "employeeId": str(row["employee_id"]), "effectiveDate": row.get("effective_date"), "amount": {"value": row.get("amount_value"), "currency": row.get("amount_currency")}, "variableType": row.get("variable_type"),
            "paymentPeriod": row.get("payment_period"), "companyPercent": row.get("company_percent"), "departmentPercent": row.get("department_percent"), "individualPercent": row.get("individual_percent"), "reason": row.get("reason"),
            "canBeDeleted": bool(row.get("can_be_deleted")), "changedBy": row.get("changed_by"), "creationDate": row.get("created_at")}  # fmt: skip


TABLES["variable"] = ("variable_payments", "employee_id", _variable_out, "Variable payment")


def get_employee_variable_payments(tk, id):  # noqa: A002
    return {"values": _entries(tk, "variable", [_person(tk, id)["id"]])}


def create_employee_variable_payment(tk, id, effectiveDate, amount, variableType, paymentPeriod, companyPercent=None, departmentPercent=None, individualPercent=None, reason=None):  # noqa: A002
    person = _person(tk, id)
    effective = _day(effectiveDate, "effectiveDate")
    value, currency = _money(amount, "amount")
    if variableType != "amount":
        raise validation_error("variableType: only 'amount' is supported.", field="variableType")
    for name, percent in (("companyPercent", companyPercent), ("departmentPercent", departmentPercent), ("individualPercent", individualPercent)):
        if percent is not None and not 0 <= _number(percent, name) <= 100:
            raise validation_error(f"{name} must be between 0 and 100.", field=name)
    row = tk.insert("variable_payments", {"employee_id": person["id"], "effective_date": effective, "amount_value": value, "amount_currency": currency, "variable_type": variableType, "payment_period": paymentPeriod,
                                          "company_percent": companyPercent, "department_percent": departmentPercent, "individual_percent": individualPercent, "reason": reason, "can_be_deleted": True, "soft_delete": 0, "changed_by": _actor(tk)})  # fmt: skip
    return {"values": [_variable_out(tk, row)]}


def delete_employee_variable_payment(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "variable", id, entry_id)


# --------------------------------------------------------------------------- training records
def _training_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    extra = _details(tk, "training_records", row["id"])
    return {"id": row["id"], "employeeId": str(row["employee_id"]), "name": row.get("training_name"), "description": row.get("training_description"),
            "cost": {"value": row["training_value"], "currency": row.get("training_currency")} if row.get("training_value") is not None else None, "status": row.get("status"), "frequency": row.get("training_frequency"),
            "startDate": row.get("start_date"), "endDate": row.get("end_date"), "documentId": extra.get("documentId"), "customColumns": extra.get("customColumns") or {}}  # fmt: skip


TABLES["training"] = ("training_records", "employee_id", _training_out, "Training record")


def get_employee_training_records(tk, id):  # noqa: A002
    return {"values": _entries(tk, "training", [_person(tk, id)["id"]])}


def create_employee_training_record(tk, id, name=None, description=None, cost=None, status=None, frequency=None, startDate=None, endDate=None, documentId=None, customColumns=None):  # noqa: A002
    person = _person(tk, id)
    value, currency = _money(cost, "cost", positive=False) if cost is not None else (None, None)
    if value is not None and value < 0:
        raise validation_error("cost.value cannot be negative.", field="cost.value")
    start, end = _day(startDate, "startDate", required=False), _day(endDate, "endDate", required=False)
    if start and end and end < start:
        raise validation_error("endDate cannot be before startDate.", field="endDate")
    if documentId is not None and _as_int(documentId, "documentId") < 0:
        raise validation_error("documentId must be a non-negative integer.", field="documentId")
    if all(item is None for item in (name, description, cost, status, frequency, start, end, documentId)) and not customColumns:
        raise validation_error("A training record needs at least one field (name, description, cost, status, frequency, dates, documentId or customColumns).")
    row = tk.insert("training_records", {"employee_id": person["id"], "training_name": name, "training_description": description, "training_value": value, "training_currency": currency, "training_frequency": frequency, "status": status, "start_date": start, "end_date": end, "soft_delete": 0})
    _set_details(tk, "training_records", row["id"], {"documentId": documentId, "customColumns": customColumns or None})
    return {"values": [_training_out(tk, row)]}


def delete_employee_training_record(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "training", id, entry_id)


# --------------------------------------------------------------------------- bank accounts
def _masked(value: Any) -> str | None:
    """Account numbers and IBANs are never shown in full: only the last four characters."""
    if value in (None, ""):
        return None
    text = str(value)
    return "*" * max(len(text) - 4, 4) + text[-4:] if len(text) > 4 else "****"


def _bank_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    more = tk.get("bank_account_details", row["id"]) or {}
    kind = str(row.get("bank_account_type") or "")
    return {"id": row["id"], "employeeId": str(row["employee_id"]), "bankAccountType": kind.capitalize() if kind else None, "accountNumber": _masked(row.get("account_number")), "routingNumber": row.get("routing_number"),
            "accountNickname": row.get("account_nick_name"), "accountHolderName": row.get("account_holder_name"), "bankName": row.get("bank_name"), "branchAddress": row.get("branch_address"), "bicOrSwift": more.get("bic_or_swift"),
            "iban": _masked(more.get("iban")), "allocation": row.get("allocation"), "amount": row.get("amount"), "useForBonus": bool(more["use_for_bonus"]) if more.get("use_for_bonus") is not None else None}  # fmt: skip


TABLES["bank"] = ("bank_accounts", "employee_id", _bank_out, "Bank account")


def _bank_values(tk: Any, given: dict[str, Any], current: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    values: dict[str, Any] = {}
    more: dict[str, Any] = {}
    if given.get("bankAccountType") is not None:
        if given["bankAccountType"] not in ("Checking", "Savings"):
            raise validation_error("bankAccountType must be 'Checking' or 'Savings'.", field="bankAccountType")
        values["bank_account_type"] = given["bankAccountType"].upper()
    if given.get("accountNumber") is not None:
        number = _text(given["accountNumber"], "accountNumber")
        if len(number) < 4:
            raise validation_error("accountNumber must have at least 4 characters.", field="accountNumber")
        values["account_number"] = number
    if given.get("routingNumber") is not None:
        if not re.fullmatch(r"\d{9}", str(given["routingNumber"])):
            raise validation_error("routingNumber must be exactly 9 digits.", field="routingNumber")
        values["routing_number"] = str(given["routingNumber"])
    for key, column in (("accountNickname", "account_nick_name"), ("bankName", "bank_name"), ("branchAddress", "branch_address")):
        if given.get(key) is not None:
            values[column] = _text(given[key], key)
    if given.get("bicOrSwift") is not None:
        if not re.fullmatch(r"[A-Za-z0-9]{8}([A-Za-z0-9]{3})?", str(given["bicOrSwift"])):
            raise validation_error("bicOrSwift must be 8 or 11 alphanumeric characters.", field="bicOrSwift")
        more["bic_or_swift"] = str(given["bicOrSwift"]).upper()
    if given.get("iban") is not None:
        iban = str(given["iban"]).replace(" ", "").upper()
        if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", iban):
            raise validation_error("iban must have 15-34 characters and start with a country code and 2 digits.", field="iban")
        more["iban"] = iban
    if given.get("useForBonus") is not None:
        more["use_for_bonus"] = bool(given["useForBonus"])
    if given.get("allocation") is not None:
        values["allocation"] = given["allocation"]
    if given.get("amount") is not None:
        if _number(given["amount"], "amount") <= 0:
            raise validation_error("amount must be positive.", field="amount")
        values["amount"] = given["amount"]
    allocation = values.get("allocation", (current or {}).get("allocation"))
    amount = values.get("amount", (current or {}).get("amount"))
    if "allocation" in values and allocation in ("percent", "amount") and amount is None:
        raise validation_error(f"amount is required when allocation is '{allocation}'.", field="amount")
    if allocation == "percent" and amount is not None and float(amount) > 100:
        raise validation_error("A percent allocation cannot be more than 100.", field="amount")
    return values, more


def get_employee_bank_accounts(tk, id):  # noqa: A002
    return {"values": _entries(tk, "bank", [_person(tk, id)["id"]])}


def create_employee_bank_account(tk, id, bankAccountType, accountNumber, bankName, branchAddress, routingNumber=None, accountNickname=None, bicOrSwift=None, iban=None, allocation=None, amount=None, useForBonus=None):  # noqa: A002
    person = _person(tk, id)
    values, more = _bank_values(tk, {"bankAccountType": bankAccountType, "accountNumber": accountNumber, "bankName": bankName, "branchAddress": branchAddress, "routingNumber": routingNumber, "accountNickname": accountNickname, "bicOrSwift": bicOrSwift, "iban": iban, "allocation": allocation, "amount": amount, "useForBonus": useForBonus})
    missing = [key for key, column in (("bankAccountType", "bank_account_type"), ("accountNumber", "account_number"), ("bankName", "bank_name"), ("branchAddress", "branch_address")) if column not in values]
    if missing:
        raise validation_error(f"Missing required field(s): {', '.join(missing)}.")
    if tk.db.exists("SELECT 1 FROM bank_accounts WHERE employee_id = :p AND soft_delete = 0 AND account_number = :n", p=person["id"], n=values["account_number"]):
        raise conflict("The employee already has a bank account with that account number.")
    row = tk.insert("bank_accounts", {"employee_id": person["id"], "account_holder_name": person.get("display_name"), "soft_delete": 0, **values})
    if more:
        tk.insert("bank_account_details", {"bank_account_id": row["id"], **more})
    return {"values": [_bank_out(tk, row)]}


def update_employee_bank_account(tk, id, entry_id, bankAccountType=None, routingNumber=None, accountNickname=None, accountNumber=None, bankName=None, branchAddress=None, bicOrSwift=None, iban=None, allocation=None, amount=None, useForBonus=None):  # noqa: A002
    person = _person(tk, id)
    entry = _entry(tk, "bank", person, entry_id)
    values, more = _bank_values(tk, {"bankAccountType": bankAccountType, "accountNumber": accountNumber, "bankName": bankName, "branchAddress": branchAddress, "routingNumber": routingNumber, "accountNickname": accountNickname, "bicOrSwift": bicOrSwift, "iban": iban, "allocation": allocation, "amount": amount, "useForBonus": useForBonus}, entry)
    if not values and not more:
        raise validation_error("Nothing to update: give at least one field to change.")
    if values:
        entry = tk.update("bank_accounts", entry["id"], values)
    if more:
        if tk.get("bank_account_details", entry["id"]) is None:
            tk.insert("bank_account_details", {"bank_account_id": entry["id"], **more})
        else:
            tk.update("bank_account_details", entry["id"], more)
    return {"values": [_bank_out(tk, entry)]}


def delete_employee_bank_account(tk, id, entry_id):  # noqa: A002
    return _soft_delete(tk, "bank", id, entry_id)


# =========================================================================== documents
MIME_TYPES = {"pdf": "application/pdf", "doc": "application/msword", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "xls": "application/vnd.ms-excel",
              "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "csv": "text/csv", "txt": "text/plain", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}  # fmt: skip
NOT_FETCHED = "The document is recorded with the address it was given; the file itself is not fetched in this environment, so its size is unknown."


def get_docs_folders_metadata(tk):
    return {"folders": [{"id": {"value": row["id"]}, "name": {"value": row["name"]}, "folderType": {"value": row.get("folderType")}, "employeeId": {"value": row.get("employeeId")}} for row in tk.db.query("SELECT * FROM folders ORDER BY createdAt, id")]}


def get_docs_for_employee(tk, id):  # noqa: A002
    person = _person(tk, id, "Person")
    rows = tk.db.query("SELECT d.*, f.folderType AS folderType, f.name AS folderName FROM documents d LEFT JOIN folders f ON f.id = d.folderId WHERE d.employeeId = :p AND d.status = 'active' ORDER BY d.id", p=str(person["id"]))
    return {"documents": [{"id": {"value": row["id"]}, "documentName": {"value": row.get("documentName")}, "downloadLink": {"value": row.get("storageUrl")}, "folderType": {"value": row.get("folderType")}, "folderId": {"value": row.get("folderId")}, "tags": {"value": _json(row.get("tags"), [])}} for row in rows]}


def _upload(tk: Any, employee_id: Any, kind: str, name: Any, url: Any, tags: Any, folder_id: Any = None) -> dict[str, Any]:
    if employee_id in (None, ""):
        raise validation_error("id (the employee ID) is required.", field="id")
    person = _person(tk, employee_id)
    title = _text(name, "documentName", limit=255)
    if not isinstance(url, str) or not re.match(r"^https?://\S+$", url):
        raise validation_error("documentUrl must be a direct file URL starting with http:// or https://.", field="documentUrl")
    if tags is not None and (not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags)):
        raise validation_error("tags must be a list of text values.", field="tags")
    if kind == "custom":
        folder = tk.get("folders", str(folder_id))
        if folder is None or folder.get("folderType") != "custom":
            raise not_found("Custom folder", folder_id)
    else:
        folder = tk.db.one("SELECT * FROM folders WHERE folderType = :k AND employeeId = :p ORDER BY id LIMIT 1", k=kind, p=str(person["id"]))
        if folder is None:  # an employee's own Shared / Confidential folder comes into being with its first document
            folder = tk.insert("folders", {"name": kind.capitalize(), "folderType": kind, "employeeId": str(person["id"])})
    file_name = url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1] or title
    return tk.insert("documents", {"folderId": folder["id"], "documentName": title, "fileName": file_name, "mimeType": MIME_TYPES.get(file_name.rsplit(".", 1)[-1].lower()) if "." in file_name else None,
                                  "storageUrl": url, "employeeId": str(person["id"]), "uploadedById": _actor_ref(tk), "status": "active", "tags": tags or [], "ownerId": person["id"],
                                  "fileId": int(tk.db.scalar("SELECT MAX(fileId) FROM documents") or 1000) + 1})  # fmt: skip


def _document_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "employeeId": row.get("employeeId"), "uploadedById": row.get("uploadedById"), "name": row.get("fileName"), "creationDate": row.get("createdAt"), "status": row.get("status"), "tags": _json(row.get("tags"), []),
            "folderId": row.get("folderId"), "mimeType": row.get("mimeType"), "fileId": row.get("fileId"), "documentName": row.get("documentName"), "owner": {"id": row.get("ownerId")},
            "downloadLink": row.get("storageUrl"), "actionRequestDate": row.get("createdAt"), "actionCompleteDate": row.get("createdAt"), "note": NOT_FETCHED}  # fmt: skip


def upload_shared_document(tk, documentName, documentUrl, id=None, tags=None):  # noqa: A002
    row = _upload(tk, id, "shared", documentName, documentUrl, tags)
    return {"id": row["id"], "documentName": {"value": row["documentName"]}, "downloadLink": {"value": row["storageUrl"]}, "folderId": row["folderId"], "note": NOT_FETCHED}


def upload_confidential_document(tk, documentName, documentUrl, id=None, tags=None):  # noqa: A002
    return _document_out(_upload(tk, id, "confidential", documentName, documentUrl, tags))


def upload_custom_document(tk, folderId, documentName, documentUrl, id=None, tags=None):  # noqa: A002
    return _document_out(_upload(tk, id, "custom", documentName, documentUrl, tags, folderId))


def _delete_document(tk: Any, employee_id: Any, doc_id: Any, kind: str, folder_id: Any = None) -> dict[str, Any]:
    person = _person(tk, employee_id)
    row = tk.get("documents", _as_int(doc_id, "docId"))
    folder = tk.get("folders", row["folderId"]) if row and row.get("folderId") else None
    if row is None or row.get("employeeId") != str(person["id"]) or folder is None or folder.get("folderType") != kind or (folder_id is not None and folder["id"] != str(folder_id)):
        raise not_found(f"Document in the employee's {kind} folder", doc_id, employeeId=str(person["id"]))
    tk.delete("documents", {"id": row["id"]})
    return {"message": f"Document {row['id']} ({row.get('documentName')}) was deleted.", "docId": str(row["id"]), "employeeId": str(person["id"])}


def delete_shared_document(tk, id, docId):  # noqa: A002
    return _delete_document(tk, id, docId, "shared")


def delete_confidential_document(tk, id, docId):  # noqa: A002
    return _delete_document(tk, id, docId, "confidential")


def delete_custom_document(tk, id, folderId, docId):  # noqa: A002
    return _delete_document(tk, id, docId, "custom", folderId)


# =========================================================================== company fields
FIELD_TYPES = ("text", "text-area", "number", "date", "list", "multi-list", "hierarchy-list", "currency", "employee-reference", "document")


def get_all_company_fields(tk):
    rows = tk.db.query("SELECT f.*, c.category_id AS category, c.display_name AS category_name FROM field_metadata f LEFT JOIN categories c ON c.id = f.category_id ORDER BY c.id, f.rowid")
    return {"fields": [{"id": row["id"], "fieldId": row.get("field_id"), "category": row.get("category"), "categoryId": row.get("category"), "categoryDisplayName": row.get("category_name"), "name": row.get("name"), "description": row.get("description"),
                        "jsonPath": row.get("json_path"), "type": row.get("type"), "typeData": _json(row.get("type_data"), None), "historical": bool(row.get("historical"))} for row in rows]}  # fmt: skip


def _camel(text: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", text)
    return words[0].lower() + "".join(word[:1].upper() + word[1:] for word in words[1:]) if words else ""


def create_new_field(tk, name, category, type, description=None, historical=False):  # noqa: A002
    label = _text(name, "name", limit=200)
    if type not in FIELD_TYPES:
        raise validation_error(f"type must be one of {', '.join(FIELD_TYPES)}.", field="type")
    if str(category).lower() == "root":
        raise validation_error("Cannot create fields with category 'root'.", field="category")
    group = tk.db.one("SELECT * FROM categories WHERE lower(category_id) = lower(:c)", c=str(category))
    if group is None:
        raise validation_error(f"Category '{category}' does not exist.", field="category", available=[row["category_id"] for row in tk.db.query("SELECT category_id FROM categories WHERE category_id != 'root' ORDER BY id")])
    key = _camel(label)
    if not key:
        raise validation_error("name must contain letters or digits.", field="name")
    field_id = f"{group['category_id']}.{key}"
    if tk.db.exists("SELECT 1 FROM field_metadata WHERE lower(field_id) = lower(:f)", f=field_id):
        raise conflict(f"A field {field_id} already exists.", fieldId=field_id)
    highest = max([int(row["id"][5:]) for row in tk.db.query("SELECT id FROM field_metadata") if re.fullmatch(r"Field\d+", str(row["id"]))] or [0])
    row = tk.insert("field_metadata", {"id": f"Field{highest + 1:03d}", "field_id": field_id, "category_id": group["id"], "name": label, "description": description, "json_path": field_id, "type": type, "historical": bool(historical)})
    return {"id": row["id"], "fieldId": field_id}


def _field(tk: Any, field_id: Any) -> dict[str, Any]:
    row = tk.get("field_metadata", str(field_id))
    if row is None:
        raise not_found("Field", field_id, hint="Use the database ID of the field (the 'id' of get_all_company_fields), not its path.")
    return row


def update_existing_field(tk, fieldId, name=None, description=None):
    row = _field(tk, fieldId)
    if name is None and description is None:
        raise validation_error("Nothing to update: give name or description.")
    changes = {**({"name": _text(name, "name", limit=200)} if name is not None else {}), **({"description": description} if description is not None else {})}
    tk.update("field_metadata", row["id"], changes)
    return {}


def delete_existing_field(tk, fieldId):
    row = _field(tk, fieldId)
    group = tk.get("categories", row["category_id"]) if row.get("category_id") is not None else None
    if not re.fullmatch(r"Field\d+", str(row["id"])) or (group or {}).get("category_id") == "root":
        raise validation_error("Cannot delete Bob default field" + (" in 'root' category" if (group or {}).get("category_id") == "root" else "") + ": only fields created with create_new_field can be deleted.", fieldId=row["id"])
    category, _dot, key = str(row["field_id"]).partition(".")
    for root in tk.db.query("SELECT id, data FROM roots WHERE data IS NOT NULL"):  # the values employees hold for the field go with it
        data = _json(root["data"], None)
        if isinstance(data, dict) and key in ((data.get("metadata") or {}).get(category) or {}):
            del data["metadata"][category][key]
            tk.db.execute("UPDATE roots SET data = :d WHERE id = :i", d=json.dumps(data, ensure_ascii=False), i=root["id"])
    tk.delete("field_metadata", {"id": row["id"]})
    return {}


# =========================================================================== company lists
LIST_USERS = {"departments": (("works", "department"),), "sites": (("works", "site"), ("sites", "name")), "job_titles": (("works", "title"),)}  # where employees hold an item of a list, as text


def _plain(text: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _list(tk: Any, list_name: Any) -> dict[str, Any]:
    wanted = _plain(_text(list_name, "listName"))
    for row in tk.db.query("SELECT * FROM named_lists ORDER BY id"):
        if wanted in (_plain(row["list_id"]), _plain(row["name"])):
            return row
    raise not_found("List", list_name, available=[row["list_id"] for row in tk.db.query("SELECT list_id FROM named_lists ORDER BY id")])


def _list_out(tk: Any, row: dict[str, Any], archived: Any) -> dict[str, Any]:
    items = [item for item in tk.db.query("SELECT * FROM named_list_items WHERE list_id = :l ORDER BY sort_order, id", l=row["id"]) if archived or not item.get("archived")]
    ids = {item["id"] for item in items}

    def node(item: dict[str, Any]) -> dict[str, Any]:
        children = [node(child) for child in items if child.get("parent_id") == item["id"]]
        return {"id": item["id"], "value": item["value"], "name": item["value"], "archived": bool(item.get("archived")), **({"children": children} if children else {})}

    return {"name": row["name"], "listName": row["list_id"], "description": row.get("description"), "items": [node(item) for item in items if item.get("parent_id") not in ids]}


def get_all_company_lists(tk, includeArchived=False):
    return {"lists": [_list_out(tk, row, includeArchived) for row in tk.db.query("SELECT * FROM named_lists ORDER BY id")]}


def get_company_list_by_name(tk, listName, includeArchived=False):
    return _list_out(tk, _list(tk, listName), includeArchived)


def _list_item(tk: Any, group: dict[str, Any], item_id: Any, what: str = "List item") -> dict[str, Any]:
    row = tk.get("named_list_items", str(item_id))
    if row is None or row["list_id"] != group["id"]:
        raise not_found(what, item_id, listName=group["list_id"])
    return row


def _free_name(tk: Any, group: dict[str, Any], name: Any, *, other_than: str | None = None) -> str:
    text = _text(name, "name", limit=200)
    taken = tk.db.one("SELECT id FROM named_list_items WHERE list_id = :l AND lower(value) = lower(:v) AND id != :o", l=group["id"], v=text, o=other_than or "")
    if taken is not None:
        raise conflict(f"The list {group['name']} already has an item named '{text}'.", itemId=taken["id"])
    return text


def add_item_to_list(tk, listName, name, parentId=None):
    group = _list(tk, listName)
    text = _free_name(tk, group, name)
    parent = _list_item(tk, group, parentId, "Parent item")["id"] if parentId is not None else None
    siblings = tk.db.query("SELECT id, sort_order FROM named_list_items WHERE list_id = :l", l=group["id"])
    shapes = [re.fullmatch(r"(.*?)(\d+)", str(item["id"])) for item in siblings]
    prefix, width = (shapes[0].group(1), len(shapes[0].group(2))) if shapes and all(shapes) and len({shape.group(1) for shape in shapes}) == 1 else ("name", 3)
    used = [int(match.group(1)) for match in (re.fullmatch(re.escape(prefix) + r"(\d+)", str(row["id"])) for row in tk.db.query("SELECT id FROM named_list_items")) if match]
    row = tk.insert("named_list_items", {"id": f"{prefix}{max(used or [0]) + 1:0{width}d}", "item_id": re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_"), "list_id": group["id"], "parent_id": parent, "value": text, "archived": False, "sort_order": max([int(item["sort_order"] or 0) for item in siblings] or [-1]) + 1})
    return {"id": row["id"]}


def update_list_item(tk, listName, itemId, name=None, parentId=None):
    group = _list(tk, listName)
    item = _list_item(tk, group, itemId)
    if name is None and parentId is None:
        raise validation_error("You need to provide at least one of: name or parentId.")
    changes: dict[str, Any] = {}
    if name is not None:
        changes["value"] = _free_name(tk, group, name, other_than=item["id"])
    if parentId is not None:
        parent = _list_item(tk, group, parentId, "Parent item")
        above = parent
        while above is not None:
            if above["id"] == item["id"]:
                raise validation_error("An item cannot be moved under itself or under one of its own children.", field="parentId")
            above = tk.get("named_list_items", above["parent_id"]) if above.get("parent_id") else None
        changes["parent_id"] = parent["id"]
    tk.update("named_list_items", item["id"], changes)
    if "value" in changes and changes["value"] != item["value"]:  # employees keep pointing at the renamed item
        for table, column in LIST_USERS.get(group["list_id"], ()):
            tk.db.execute(f"UPDATE {table} SET {column} = :new WHERE {column} = :old", new=changes["value"], old=item["value"])
    return {}


def delete_list_item(tk, listName, itemId):
    group = _list(tk, listName)
    doomed = [_list_item(tk, group, itemId)["id"]]
    for key in doomed:  # the item and everything below it
        doomed += [row["id"] for row in tk.db.query("SELECT id FROM named_list_items WHERE parent_id = :p AND list_id = :l", p=key, l=group["id"]) if row["id"] not in doomed]
    for key in reversed(doomed):
        tk.delete("named_list_items", {"id": key})
    return {}


# =========================================================================== tasks
def _task_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "employeeId": str(row["employee_id"]), "title": row.get("task_name"), "description": row.get("description"), "status": row.get("status"), "dueDate": row.get("due_date"),
            "taskType": row.get("task_type"), "priority": row.get("priority"), "assignedBy": row.get("assigned_by"), "createdAt": row.get("created_at"), "updatedAt": row.get("updated_at")}  # fmt: skip


def read_all_open_tasks(tk):
    return {"tasks": [_task_out(row) for row in tk.db.query("SELECT * FROM employee_tasks WHERE status = 'open' ORDER BY due_date, id")]}


def read_tasks_for_employee(tk, id, task_status=None):  # noqa: A002
    person = _person(tk, id)
    if task_status not in (None, "open", "closed"):
        raise validation_error("task_status must be 'open' or 'closed'.", field="task_status")
    return {"tasks": [_task_out(row) for row in tk.db.query("SELECT * FROM employee_tasks WHERE employee_id = :p ORDER BY due_date, id", p=person["id"]) if task_status is None or row["status"] == task_status]}


def complete_task(tk, taskId):
    row = tk.get("employee_tasks", _as_int(taskId, "taskId"))
    if row is None or row.get("status") != "open":
        return {"toDosUpdated": 0, "reason": "No task with that ID." if row is None else f"The task is already {row.get('status')}."}
    tk.update("employee_tasks", row["id"], {"status": "closed"})
    return {"toDosUpdated": 1}


# =========================================================================== custom tables
def _custom_table(tk: Any, table_id: Any) -> dict[str, Any]:
    row = tk.get("custom_tables", _as_int(table_id, "custom_table_id"))
    if row is None:
        raise not_found("Custom table", table_id)
    return row


def _custom_table_out(tk: Any, row: dict[str, Any]) -> dict[str, Any]:
    columns = tk.find("custom_table_columns", {"table_id": row["id"]}, order="id")
    return {"id": row["id"], "category": row.get("category"), "name": row.get("name"), "description": row.get("description"),
            "columns": [{"id": f"column_{column['id']}", "name": column.get("name"), "description": column.get("description"), "mandatory": bool(column.get("mandatory")), "type": column.get("type"), "typeData": _json(column.get("type_data"), None)} for column in columns]}  # fmt: skip


def get_custom_tables_metadata(tk):
    return {"tables": [_custom_table_out(tk, row) for row in tk.db.query("SELECT * FROM custom_tables ORDER BY id")]}


def get_custom_table_metadata(tk, custom_table_id):
    return {"table": _custom_table_out(tk, _custom_table(tk, custom_table_id))}


def _custom_entry_out(tk: Any, table: dict[str, Any], row: dict[str, Any], human: Any = False) -> dict[str, Any]:
    data = _json(row.get("column_data"), {}) or {}
    columns = tk.find("custom_table_columns", {"table_id": table["id"]}, order="id")
    out = {"id": row["id"], "changedBy": row.get("changed_by"), **{f"column_{column['id']}": data.get(f"column_{column['id']}") for column in columns}}
    if human:
        out["humanReadable"] = {column["name"]: _readable(data.get(f"column_{column['id']}")) for column in columns}
    return out


def _custom_values(tk: Any, table: dict[str, Any], column_data: Any, *, complete: bool) -> dict[str, Any]:
    if not isinstance(column_data, dict) or not column_data:
        raise validation_error("column_data must be an object of column_<id> values.", field="column_data")
    columns = {f"column_{column['id']}": column for column in tk.find("custom_table_columns", {"table_id": table["id"]}, order="id")}
    unknown = [key for key in column_data if key not in columns]
    if unknown:
        raise validation_error(f"Unknown column(s) for table {table['name']}: {', '.join(unknown)}.", available={key: column["name"] for key, column in columns.items()})
    for key, column in columns.items():
        value = column_data.get(key)
        empty = value is None or value == ""
        if column.get("mandatory") and empty and (complete or key in column_data):
            raise validation_error(f"{key} ({column['name']}) is mandatory.", field=key)
        if empty:
            continue
        kind = column.get("type")
        if kind == "date":
            _day(value, f"{key} ({column['name']})")
        elif kind in ("number", "currency"):
            _number(value, f"{key} ({column['name']})")
        elif kind == "list":
            options = (_json(column.get("type_data"), {}) or {}).get("options")
            if options and value not in options:
                raise validation_error(f"{key} ({column['name']}) must be one of {', '.join(options)}.", field=key, value=value)
    return dict(column_data)


def _custom_entry(tk: Any, person: dict[str, Any], table: dict[str, Any], entry_id: Any) -> dict[str, Any]:
    row = tk.get("custom_table_entries", _as_int(entry_id, "entry_id"))
    if row is None or row["employee_id"] != person["id"] or row["table_id"] != table["id"] or row.get("soft_delete"):
        raise not_found("Custom table entry", entry_id, employeeId=str(person["id"]), customTableId=table["id"])
    return row


def get_employee_custom_table_entries(tk, employee_id, custom_table_id, includeHumanReadable=False):
    person, table = _person(tk, employee_id), _custom_table(tk, custom_table_id)
    rows = tk.db.query("SELECT * FROM custom_table_entries WHERE employee_id = :p AND table_id = :t AND soft_delete = 0 ORDER BY id", p=person["id"], t=table["id"])
    return {"values": [_custom_entry_out(tk, table, row, includeHumanReadable) for row in rows]}


def create_custom_table_entry(tk, employee_id, custom_table_id, column_data):
    person, table = _person(tk, employee_id), _custom_table(tk, custom_table_id)
    values = _custom_values(tk, table, column_data, complete=True)
    row = tk.insert("custom_table_entries", {"table_id": table["id"], "employee_id": person["id"], "column_data": values, "changed_by": _actor(tk), "soft_delete": 0})
    return _custom_entry_out(tk, table, row)


def update_custom_table_entry(tk, employee_id, custom_table_id, entry_id, column_data):
    person, table = _person(tk, employee_id), _custom_table(tk, custom_table_id)
    entry = _custom_entry(tk, person, table, entry_id)
    values = {**(_json(entry.get("column_data"), {}) or {}), **_custom_values(tk, table, column_data, complete=False)}
    return _custom_entry_out(tk, table, tk.update("custom_table_entries", entry["id"], {"column_data": values, "changed_by": _actor(tk)}))


def delete_custom_table_entry(tk, employee_id, custom_table_id, entry_id):
    person, table = _person(tk, employee_id), _custom_table(tk, custom_table_id)
    entry = _custom_entry(tk, person, table, entry_id)
    tk.update("custom_table_entries", entry["id"], {"soft_delete": 1})
    return {"message": f"Entry {entry['id']} of table {table['name']} was deleted for employee {person['id']}.", "entryId": entry["id"], "employeeId": str(person["id"])}
