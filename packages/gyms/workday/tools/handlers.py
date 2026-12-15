"""Tools of the Workday gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 85 tools
(names, descriptions, parameters) and a seed database. The code of the original tool server was not
available, so what each tool does is a careful reconstruction from those definitions and from the data.
Where the definitions leave something open, the choice made here is written down in the README.

House rules that every tool follows
-----------------------------------
* **IDs.** Wherever an ID is asked for, four spellings are accepted: the stored ID exactly as the tools
  return it; a reference ID from ``reference_id_mappings`` (``eventStep=STEP_011``); the bare code of
  such a reference (``STEP_011``); and, for stored IDs that carry a prefix (``ADMIN_<32 hex>``), the
  32-character tail. An ID that names nothing is ``NOT_FOUND``; in a *filter* it simply matches nothing.
* **One person, two worker IDs.** The data keeps every person twice (``worker=WRK_001`` and
  ``workerItem=WRK_001``). Both IDs are accepted everywhere and name the same person; a tool writes the
  kind of ID its table already holds.
* **Results look like Workday's REST API.** A reference is ``{"id", "descriptor"}``; a collection is
  ``{"total", "data"}`` cut by ``limit`` / ``offset``; dates are ``YYYY-MM-DD`` and moments
  ``YYYY-MM-DDTHH:MM:SSZ``.
* **Who may do what.** Everybody can read. Records that belong to a worker (a step assigned to somebody,
  an expense report, ...) can be changed by that worker and by administrators and HR managers.
* A tool that fails changes nothing.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime
from typing import Any

from rlgym_sdk import conflict, invalid_transition, not_found, permission_denied, validation_error

HEX32 = re.compile(r"[0-9a-f]{32}")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
STAMP = "%Y-%m-%d %H:%M:%S"
OPEN_STEP = ("pending", "in_progress", "delayed")
CLOSED_EVENT = ("completed", "denied", "cancelled", "canceled")
# The three things that can be done with a questionnaire step (IDs published in the tool description).
QUESTIONNAIRE_ACTIONS = {
    "133d5c88baa64136aab041c1d2e9ed53": ("SUBMIT", "Submit"),
    "d9e41a8c446c11de98360015c5e6daf6": ("SAVE_FOR_LATER", "Save for Later"),
    "d9e4231a446c11de98360015c5e6daf6": ("SKIP", "Skip"),
}
# The column a record is called by when it is shown as {"id", "descriptor"}.
NAMES = {
    "organizations": "organization_name", "positions": "position_title", "job_profiles": "job_title", "pay_groups": "pay_group_name",
    "leave_types": "leave_type_name", "absence_plans": "plan_name", "suppliers": "supplier_name", "projects": "project_name",
    "project_phases": "phase_name", "project_tasks": "task_name", "project_roles": "role_name", "billing_statuses": "status_name",
    "countries": "country_name", "locations": "location_name", "items": "item_name", "spend_categories": "category_name",
    "units_of_measure": "unit_name", "commodity_codes": "code_name", "reason_codes": "reason_name", "requisition_types": "type_name",
    "contacts": "contact_name", "addresses": "address_line1", "supplier_contracts": "contract_name", "order_from_connections": "connection_name",
    "worktags": "worktag_name", "tax_codes": "tax_code_name", "feedback_badges": "badge_name", "feedback_questions": "question_text",
    "feedback_question_choices": "choice_text", "feedback_question_types": "type_name", "fulfillment_sources": "source_name",
    "inventory_sites": "site_name", "external_systems": "system_name", "requisition_templates": "template_name",
    "requisitions": "requisition_number", "purchase_orders": "po_number", "users": "full_name", "expense_reports": "report_name",
    "analytics_buckets": "bucket_name", "lot_serial_info": "lot_number", "template_types": "type_name",
}  # fmt: skip


# ======================================================================================================
# Small helpers
# ======================================================================================================
def _cache(tk) -> dict:
    """Look-ups that are read once per tool call (names of people, reference codes)."""
    cache = getattr(tk, "_workday_cache", None)
    if cache is None:
        cache = {}
        tk._workday_cache = cache
    return cache


def _has(tk, table: str) -> bool:
    return table in tk.schema.tables


def _j(value: Any, default: Any) -> Any:
    """A JSON column as a Python value."""
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _text(value: Any, field: str, *, most: int | None = None, required: bool = False) -> str | None:
    if _blank(value):
        if required:
            raise validation_error(f"{field} is required and cannot be blank.", field=field)
        return None
    text = str(value).strip()
    if most is not None and len(text) > most:
        raise validation_error(f"{field} can have at most {most} characters.", field=field, max_length=most)
    return text


def _number(value: Any, field: str, *, least: float | None = None, most: float | None = None, above: float | None = None) -> float | None:
    """A number the caller gave as a number or as text ("12.50")."""
    if _blank(value):
        return None
    try:
        if isinstance(value, bool):
            raise ValueError
        number = float(str(value).strip())
        if number != number or number in (float("inf"), float("-inf")):
            raise ValueError
    except ValueError:
        raise validation_error(f"{field} must be a number, for example 12.5.", field=field, value=value) from None
    if least is not None and number < least:
        raise validation_error(f"{field} must be {least:g} or more.", field=field, value=value)
    if above is not None and number <= above:
        raise validation_error(f"{field} must be more than {above:g}.", field=field, value=value)
    if most is not None and number > most:
        raise validation_error(f"{field} must be {most:g} or less.", field=field, value=value)
    return number


def _whole(value: Any, field: str, *, least: int = 1) -> int | None:
    number = _number(value, field)
    if number is None:
        return None
    if number != int(number) or number < least:
        raise validation_error(f"{field} must be a whole number of {least} or more.", field=field, value=value)
    return int(number)


def _money(value: Any) -> float | None:
    return None if value is None else round(float(value), 2)


def _moment(value: Any, field: str) -> datetime | None:
    """A date or a date and time from the caller, as a plain (zone-less, UTC) moment."""
    if _blank(value):
        return None
    text = str(value).strip()
    try:
        if DAY.fullmatch(text):
            return datetime.combine(date.fromisoformat(text), datetime.min.time())
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00").replace(" ", "T", 1))
    except ValueError:
        raise validation_error(
            f"{field} must be a date such as 2026-03-02, or a date and time such as 2026-03-02T09:30:00Z.", field=field, value=value
        ) from None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def _day(value: Any, field: str, *, required: bool = False) -> str | None:
    """The day (YYYY-MM-DD) of a date or date-time given by the caller."""
    moment = _moment(value, field)
    if moment is None:
        if required:
            raise validation_error(f"{field} is required.", field=field)
        return None
    return moment.strftime("%Y-%m-%d")


def _strict_day(value: Any, field: str, *, required: bool = False) -> str | None:
    """A date that must be written exactly as yyyy-mm-dd."""
    if _blank(value):
        if required:
            raise validation_error(f"{field} is required.", field=field)
        return None
    text = str(value).strip()
    try:
        if not DAY.fullmatch(text):
            raise ValueError
        date.fromisoformat(text)
    except ValueError:
        raise validation_error(f"{field} must be a date in yyyy-mm-dd format, for example 2026-03-02.", field=field, value=value) from None
    return text


def _range(first: str | None, last: str | None, first_field: str, last_field: str) -> None:
    if first and last and first > last:
        raise validation_error(f"{first_field} cannot be after {last_field}.", field=first_field, **{first_field: first, last_field: last})


def _midnight(day: str | None) -> str | None:
    return None if day is None else f"{day} 00:00:00"


def _d(stored: Any) -> str | None:
    """A stored date or time stamp as YYYY-MM-DD."""
    return None if _blank(stored) else str(stored)[:10]


def _ts(stored: Any) -> str | None:
    """A stored time stamp as YYYY-MM-DDTHH:MM:SSZ."""
    if _blank(stored):
        return None
    text = str(stored).strip()
    if DAY.fullmatch(text):
        return text + "T00:00:00Z"
    text = re.sub(r"\.\d+", "", text.replace(" ", "T", 1))
    return text if text.endswith("Z") or re.search(r"[+-]\d{2}:?\d{2}$", text) else text + "Z"


def _now(tk) -> str:
    """The episode's current time, written the way this database writes time stamps."""
    return tk.ctx.now().strftime(STAMP)


def _in(values: Any, name: str = "v") -> tuple[str, dict[str, Any]]:
    """``IN (...)`` for a list of values."""
    values = list(values)
    if not values:
        return "(NULL)", {}
    return "(" + ", ".join(f":{name}{index}" for index in range(len(values))) + ")", {f"{name}{index}": value for index, value in enumerate(values)}


def _first(tk, sql: str, **params: Any) -> dict[str, Any] | None:
    rows = tk.db.query(sql, params)
    return rows[0] if rows else None


def _norm(value: Any) -> str:
    """How codes are compared: without the ``key=`` part, case, spaces, dashes and underscores."""
    text = str(value if value is not None else "").strip()
    if "=" in text:
        text = text.split("=", 1)[1]
    return re.sub(r"[\s_\-/]+", "_", text).strip("_").lower()


def _words(code: Any) -> str:
    return str(code).replace("_", " ").strip()


def _val(stored: Any) -> dict[str, str] | None:
    """A status or type that is stored as a word, shown as a Workday value: {"id": "In_Progress", "descriptor": "In Progress"}."""
    return None if _blank(stored) else {"id": str(stored), "descriptor": _words(stored)}


def _page(rows: list, limit: Any, offset: Any, *, default: int = 20, most: int = 100) -> dict[str, Any]:
    size = default if limit is None else limit
    start = 0 if offset is None else offset
    if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= most:
        raise validation_error(f"limit must be a whole number from 1 to {most}.", field="limit", max=most)
    if isinstance(start, bool) or not isinstance(start, int) or start < 0:
        raise validation_error("offset must be 0 or more.", field="offset")
    return {"total": len(rows), "data": rows[start : start + size]}


def _wid(tk, table: str, prefix: str = "") -> str:
    """A new 32-character Workday ID for ``table`` (with the prefix some tables put in front)."""
    key = tk.table(table).key
    for _ in range(50):
        candidate = prefix + tk.ctx.ids.token(f"{table}.{key}", 32)
        if not tk.db.query(f'SELECT 1 FROM "{table}" WHERE "{key}" = :v LIMIT 1', {"v": candidate}):
            return candidate
    raise RuntimeError(f"could not generate an unused id for {table}")


def _own_id(tk, table: str, value: Any, field: str = "id") -> str | None:
    """An ID the caller chose for a new record: 32 hex characters that are not in use."""
    if _blank(value):
        return None
    text = str(value).strip()
    if not HEX32.fullmatch(text):
        raise validation_error(
            f"{field} must be a 32-character Workday ID (lowercase hex) when it is given; leave it out to have one generated.", field=field, value=value
        )
    if tk.get(table, text, scoped=False) is not None:
        raise conflict(f"The id {text} is already in use.", field=field, id=text)
    return text


# ======================================================================================================
# IDs and references
# ======================================================================================================
def _codes(tk) -> dict[str, str]:
    """Stored ID -> its reference ID (``eventStep=STEP_011``), for showing next to the ID."""
    cache = _cache(tk)
    if "codes" not in cache:
        best: dict[str, tuple[bool, str]] = {}
        if _has(tk, "reference_id_mappings"):
            for row in tk.db.query("SELECT reference_code, wid FROM reference_id_mappings ORDER BY reference_code"):
                code, wid = str(row["reference_code"]), row["wid"]
                plain = code.split("=", 1)[-1] == wid  # a code that only repeats the ID says nothing
                if wid not in best or (best[wid][0] and not plain):
                    best[wid] = (plain, code)
        cache["codes"] = {wid: code for wid, (plain, code) in best.items() if not plain}
    return cache["codes"]


def _code(tk, key: Any) -> str | None:
    return _codes(tk).get(key)


def _resolve(tk, table: str, value: Any) -> Any:
    """The stored key of the row of ``table`` that ``value`` names, or None (see the house rules for the spellings)."""
    if _blank(value) or not _has(tk, table):
        return None
    text = str(value).strip()
    key = tk.table(table).key

    def stored(candidate: Any) -> Any:
        rows = tk.db.query(f'SELECT "{key}" AS k FROM "{table}" WHERE "{key}" = :v LIMIT 1', {"v": candidate})
        if rows:
            return rows[0]["k"]
        if isinstance(candidate, str) and HEX32.fullmatch(candidate):  # ADMIN_<id>, SUPINV<id>, ...
            rows = tk.db.query(f'SELECT "{key}" AS k FROM "{table}" WHERE "{key}" LIKE :v AND length("{key}") > 32 LIMIT 2', {"v": "%" + candidate})
            if len(rows) == 1:
                return rows[0]["k"]
        return None

    found = stored(text)
    if found is not None:
        return found
    code = text.split("=", 1)[1] if "=" in text else text
    candidates: list[Any] = [code] if code != text else []
    if _has(tk, "reference_id_mappings"):
        candidates += [row["wid"] for row in tk.db.query("SELECT wid FROM reference_id_mappings WHERE reference_code = :c", {"c": text})]
        escaped = code.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        candidates += [
            row["wid"]
            for row in tk.db.query("SELECT wid FROM reference_id_mappings WHERE reference_code LIKE :c ESCAPE '\\' ORDER BY reference_code", {"c": "%=" + escaped})
        ]
    for candidate in candidates:
        found = stored(candidate)
        if found is not None:
            return found
    return None


def _need(tk, table: str, value: Any, label: str, field: str | None = None) -> Any:
    found = _resolve(tk, table, value)
    if found is None:
        if _blank(value):
            raise validation_error(f"{field or label} is required.", field=field or label)
        raise not_found(label, value, **({"field": field} if field else {}))
    return found


def _same_record(tk, table: str, given: Any, key: Any, field: str) -> None:
    """An optional ID in the request body that repeats the ID of the call must name the same record."""
    if not _blank(given) and _resolve(tk, table, given) != key:
        raise validation_error(f"{field} names a different record than the one this call is about; leave it out or give the same ID.", field=field, value=given)


def _id_of(reference: Any) -> Any:
    """The id inside a ``{"id": ...}`` reference object (None when there is none)."""
    return reference.get("id") if isinstance(reference, dict) else reference


def _ref(tk, table: str, key: Any) -> dict[str, Any] | None:
    """A record as {"id", "descriptor"}."""
    if _blank(key):
        return None
    row = tk.get(table, key, scoped=False) if _has(tk, table) else None
    column = NAMES.get(table)
    name = row.get(column) if row and column else None
    return {"id": key, "descriptor": str(name) if not _blank(name) else str(key)}


def _uref(tk, user_id: Any) -> dict[str, Any] | None:
    return _ref(tk, "users", user_id)


# ======================================================================================================
# People
# ======================================================================================================
def _people(tk) -> dict[str, Any]:
    cache = _cache(tk)
    if "people" not in cache:
        by_code: dict[str, list[str]] = {}
        if _has(tk, "reference_id_mappings"):
            for row in tk.db.query("SELECT reference_code, wid FROM reference_id_mappings WHERE entity_type IN ('worker', 'worker_item') ORDER BY reference_code"):
                by_code.setdefault(str(row["reference_code"]).split("=", 1)[-1], []).append(row["wid"])
        group = {wid: {"code": code, "ids": wids} for code, wids in by_code.items() for wid in wids}
        names: dict[str, str] = {}
        for row in tk.db.query("SELECT worker_id, first_name, last_name FROM worker_personal_info"):
            names[row["worker_id"]] = " ".join(part for part in (row["first_name"], row["last_name"]) if part)
        for row in tk.db.query("SELECT worker_id, full_name FROM users WHERE worker_id IS NOT NULL"):
            names.setdefault(row["worker_id"], row["full_name"])
        cache["people"] = {"group": group, "names": names}
    return cache["people"]


def _same(tk, worker_id: Any) -> list[Any]:
    """Every worker ID of the person ``worker_id`` belongs to (``worker=`` kind first)."""
    entry = _people(tk)["group"].get(worker_id)
    return list(entry["ids"]) if entry else [worker_id]


def _name(tk, worker_id: Any) -> str | None:
    if _blank(worker_id):
        return None
    people = _people(tk)
    for wid in (worker_id, *_same(tk, worker_id)):
        if people["names"].get(wid):
            return people["names"][wid]
    entry = people["group"].get(worker_id)
    return f"Worker {entry['code']}" if entry else str(worker_id)


def _wref(tk, worker_id: Any) -> dict[str, Any] | None:
    return None if _blank(worker_id) else {"id": worker_id, "descriptor": _name(tk, worker_id)}


def _fit(tk, worker_id: Any, table: str, column: str = "worker_id") -> Any:
    """The ID of the same person in the kind of worker ID that ``table.column`` holds."""
    mine = _same(tk, worker_id)
    if len(mine) < 2:
        return worker_id
    used = [row["v"] for row in tk.db.query(f'SELECT "{column}" AS v, COUNT(*) AS n FROM "{table}" WHERE "{column}" IS NOT NULL GROUP BY 1 ORDER BY n DESC, 1')]
    for wid in used:
        if wid in mine:
            return wid
    groups = _people(tk)["group"]
    for wid in used:  # nobody of this person yet: follow the kind of ID most rows use
        entry = groups.get(wid)
        if entry and entry["ids"].index(wid) < len(mine):
            return mine[entry["ids"].index(wid)]
    return worker_id


def _user(tk) -> dict[str, Any]:
    cache = _cache(tk)
    if "user" not in cache:
        cache["user"] = tk.get("users", tk.principal_id(), scoped=False) or {}
    return cache["user"]


def _me(tk, table: str | None = None, column: str = "worker_id") -> Any:
    """The acting user's worker ID (in the kind ``table.column`` holds)."""
    base = _user(tk).get("worker_id")
    if _blank(base):
        raise permission_denied("The signed-in user has no worker record, which this tool needs.")
    return _fit(tk, base, table, column) if table else base


def _is_me(tk, worker_id: Any) -> bool:
    base = _user(tk).get("worker_id")
    return not _blank(base) and not _blank(worker_id) and worker_id in _same(tk, base)


def _privileged(tk) -> bool:
    user = _user(tk)
    return str(user.get("role") or "").lower() in ("admin", "hr_manager") or bool(user.get("is_global_admin"))


def _may_act(tk, worker_id: Any, what: str) -> None:
    """Records of a worker are changed by that worker, an administrator or an HR manager."""
    if not _privileged(tk) and not _is_me(tk, worker_id):
        raise permission_denied(f"Only the worker concerned, an administrator or an HR manager can {what}.")


def _worker(tk, value: Any, field: str, table: str | None = None, column: str = "worker_id") -> Any:
    """A worker named by the caller (NOT_FOUND when unknown), in the kind of ID ``table.column`` holds."""
    worker_id = _need(tk, "workers", value, "worker", field)
    return _fit(tk, worker_id, table, column) if table else worker_id


def _worker_filter(tk, values: Any) -> set[Any]:
    """Every worker ID of the people a filter names (unknown names add nothing)."""
    found: set[Any] = set()
    for value in values if isinstance(values, (list, tuple)) else [values]:
        worker_id = _resolve(tk, "workers", value)
        if worker_id is not None:
            found.update(_same(tk, worker_id))
    return found


# ======================================================================================================
# Time off and leave
# ======================================================================================================
def _balance_view(tk, row: dict) -> dict[str, Any]:
    leave = tk.get("leave_types", row["leave_type_id"], scoped=False) if row.get("leave_type_id") else None
    plan = tk.get("absence_plans", row["absence_plan_id"], scoped=False) if row.get("absence_plan_id") else None
    title = (leave or {}).get("leave_type_name") or (plan or {}).get("plan_name") or "Balance"
    return {
        "id": row["balance_id"],
        "descriptor": f"{title} - {_name(tk, row['worker_id'])}",
        "referenceId": _code(tk, row["balance_id"]),
        "worker": _wref(tk, row["worker_id"]),
        "absencePlan": _ref(tk, "absence_plans", row.get("absence_plan_id")),
        "leaveType": _ref(tk, "leave_types", row.get("leave_type_id")),
        "category": _val((plan or {}).get("plan_type")),
        "quantity": row["balance_amount"],
        "effectiveDate": _d(row["effective_date"]),
        "expirationDate": _d(row["expiration_date"]),
    }


def get_balance(tk, worker, category=None, effectivedate=None, limit=None, offset=None):
    worker_id = _need(tk, "workers", worker, "worker", "worker")
    as_of = _strict_day(effectivedate, "effectivedate")
    marks, params = _in(_same(tk, worker_id))
    rows = tk.db.query(f"SELECT * FROM absence_balances WHERE worker_id IN {marks} ORDER BY effective_date, balance_id", params)
    if as_of:
        rows = [row for row in rows if (_d(row["effective_date"]) or "") <= as_of and (_blank(row["expiration_date"]) or _d(row["expiration_date"]) >= as_of)]
    if not _blank(category):
        leave, plan, table = _resolve(tk, "leave_types", category), _resolve(tk, "absence_plans", category), _resolve(tk, "absence_tables", category)
        organization = (tk.get("absence_tables", table, scoped=False) or {}).get("organization_id") if table else None

        def fits(row: dict) -> bool:
            if leave is not None and row.get("leave_type_id") == leave:
                return True
            if plan is not None and row.get("absence_plan_id") == plan:
                return True
            own = tk.get("absence_plans", row["absence_plan_id"], scoped=False) if row.get("absence_plan_id") else None
            if own and organization is not None and own.get("organization_id") == organization:
                return True
            return bool(own) and _norm(own.get("plan_type")) == _norm(category)

        rows = [row for row in rows if fits(row)]
    return _page([_balance_view(tk, row) for row in rows], limit, offset)


def get_balance_by_id(tk, ID):
    return _balance_view(tk, tk.get("absence_balances", _need(tk, "absence_balances", ID, "balance", "ID"), scoped=False))


def get_leave_status(tk, limit=None, offset=None):
    """The time off requests with the status each one has reached."""
    views = []
    for row in tk.db.query("SELECT * FROM time_off_requests ORDER BY start_date, request_id"):
        leave = _ref(tk, "leave_types", row.get("leave_type_id"))
        views.append(
            {
                "id": row["request_id"],
                "descriptor": f"{(leave or {}).get('descriptor') or 'Time off'}: {_d(row['start_date'])} to {_d(row['end_date'])} ({_name(tk, row['worker_id'])})",
                "referenceId": _code(tk, row["request_id"]),
                "worker": _wref(tk, row["worker_id"]),
                "leaveType": leave,
                "startDate": _d(row["start_date"]),
                "endDate": _d(row["end_date"]),
                "status": _val(row["status"]),
                "requestedOn": _ts(row["requested_at"]),
                "approvedOn": _ts(row["approved_at"]),
                "approvedBy": _uref(tk, row.get("approved_by")),
                "rejectionReason": row.get("rejection_reason"),
                "comment": row.get("comments"),
            }
        )
    return _page(views, limit, offset, default=1000, most=1000)


def get_time_off_status(tk, limit=None, offset=None):
    """The statuses a time off request can be in (the ones this database uses), with how many requests have each."""
    rows = tk.db.query("SELECT status, COUNT(*) AS n FROM time_off_requests WHERE status IS NOT NULL GROUP BY status ORDER BY status")
    return _page([{**_val(row["status"]), "requestCount": row["n"]} for row in rows], limit, offset, default=1000, most=1000)


# ======================================================================================================
# Workers and their compensation
# ======================================================================================================
def _terminated(row: dict) -> bool:
    return _norm(row.get("worker_status")) == "terminated" or row.get("active") in (0, False)


def _left_on(tk, row: dict) -> Any:
    """The day a person left: the termination date of whichever of their worker records carries one."""
    if not _blank(row.get("termination_date")):
        return row["termination_date"]
    marks, params = _in(_same(tk, row["worker_id"]))
    found = _first(tk, f"SELECT termination_date AS t FROM workers WHERE worker_id IN {marks} AND termination_date IS NOT NULL ORDER BY termination_date LIMIT 1", **params)
    return found["t"] if found else None


def _worker_status(tk, row: dict) -> Any:
    """A worker record's status; Terminated as soon as any record of the same person is."""
    return "Terminated" if not _terminated(row) and _inactive(tk, row["worker_id"]) else row.get("worker_status")


def _primary_job(tk, worker_id: Any) -> dict[str, Any] | None:
    marks, params = _in(_same(tk, worker_id))  # the job hangs on one of the person's two worker records
    return _first(
        tk,
        f"SELECT * FROM worker_position_assignments WHERE worker_id IN {marks} "
        "ORDER BY (lower(assignment_status) = 'active') DESC, (assignment_type = 'Primary') DESC, start_date DESC, assignment_id LIMIT 1",
        **params,
    )


def _worker_view(tk, row: dict) -> dict[str, Any]:
    wid = row["worker_id"]
    job = _primary_job(tk, wid) or {}
    position = tk.get("positions", job["position_id"], scoped=False) if job.get("position_id") else None
    marks, params = _in(_same(tk, wid))
    contact = _first(tk, f"SELECT * FROM worker_work_contact_info WHERE worker_id IN {marks} ORDER BY work_contact_info_id LIMIT 1", **params) or {}
    codes = _codes(tk)
    return {
        "id": wid,
        "descriptor": _name(tk, wid),
        "referenceId": codes.get(wid),
        "otherWorkerIds": [{"id": other, "referenceId": codes.get(other)} for other in _same(tk, wid) if other != wid],
        "workerType": row.get("worker_type"),
        "workerStatus": _worker_status(tk, row),
        "active": bool(row.get("active")) and not _inactive(tk, wid),
        "hireDate": _d(row.get("hire_date")),
        "terminationDate": _d(_left_on(tk, row)),
        "businessTitle": (position or {}).get("position_title"),
        "primaryJob": _ref(tk, "positions", job.get("position_id")),
        "primarySupervisoryOrganization": _ref(tk, "organizations", job.get("organization_id")),
        "primaryWorkEmail": contact.get("work_email"),
        "primaryWorkPhone": contact.get("work_phone"),
        "primaryWorkAddressText": contact.get("work_address_text"),
        "location": _ref(tk, "locations", contact.get("work_location_id")),
    }


def _compensation_view(tk, row: dict) -> dict[str, Any]:
    wid = row["worker_id"]
    marks, params = _in(_same(tk, wid))
    jobs = tk.db.query(f"SELECT * FROM worker_position_assignments WHERE worker_id IN {marks} ORDER BY assignment_id", params)
    active = [job for job in jobs if _norm(job.get("assignment_status")) == "active"]
    primary = _primary_job(tk, wid) or {}
    position = tk.get("positions", primary["position_id"], scoped=False) if primary.get("position_id") else None
    paid = [job for job in active if job.get("salary_amount") is not None]
    return {
        "id": wid,
        "descriptor": _name(tk, wid),
        "referenceId": _code(tk, wid),
        "workerType": row.get("worker_type"),
        "workerStatus": _worker_status(tk, row),
        "hireDate": _d(row.get("hire_date")),
        "primaryPosition": _ref(tk, "positions", primary.get("position_id")),
        "organization": _ref(tk, "organizations", primary.get("organization_id")),
        "payGroup": _ref(tk, "pay_groups", (position or {}).get("pay_group_id")),
        "totalBasePay": {"amount": _money(sum(float(job["salary_amount"]) for job in paid)), "currency": paid[0].get("currency_code")} if paid else None,
        "assignments": [
            {
                "id": job["assignment_id"],
                "position": _ref(tk, "positions", job.get("position_id")),
                "organization": _ref(tk, "organizations", job.get("organization_id")),
                "assignmentType": job.get("assignment_type"),
                "assignmentStatus": job.get("assignment_status"),
                "startDate": _d(job.get("start_date")),
                "endDate": _d(job.get("end_date")),
                "percentOfPosition": job.get("percent_of_position"),
                "salaryAmount": job.get("salary_amount"),
                "currency": job.get("currency_code"),
            }
            for job in jobs
        ],
    }


def _worker_list(tk, view: Any, include_terminated: Any, search: Any, limit: Any, offset: Any) -> dict[str, Any]:
    rows = [row for row in tk.db.query("SELECT * FROM workers ORDER BY worker_id") if _blank(row.get("deleted_at"))]
    if not include_terminated:  # a person who has left is left out with both of their worker records
        rows = [row for row in rows if not _inactive(tk, row["worker_id"])]
    views = [view(tk, row) for row in rows]
    words = [word.lower() for word in str(search or "").split() if word]
    if words:

        def hay(item: dict) -> str:
            parts = [item.get(name) for name in ("id", "descriptor", "referenceId", "businessTitle", "primaryWorkEmail", "workerType", "workerStatus")]
            return " ".join(str(part) for part in parts if part).lower()

        views = [item for item in views if any(word in hay(item) for word in words)]
    views.sort(key=lambda item: (str(item["descriptor"]).lower(), str(item["id"])))
    return _page(views, limit, offset)


def get_workers(tk, include_terminated=False, search=None, limit=None, offset=None):
    return _worker_list(tk, _worker_view, include_terminated, search, limit, offset)


def get_compensation_workers(tk, include_terminated=False, search=None, limit=None, offset=None):
    return _worker_list(tk, _compensation_view, include_terminated, search, limit, offset)


def get_compensation_worker_by_id(tk, ID):
    return _compensation_view(tk, tk.get("workers", _need(tk, "workers", ID, "worker", "ID"), scoped=False))


# ======================================================================================================
# Jobs, pay groups and minimum wages
# ======================================================================================================
def _job_view(tk, row: dict) -> dict[str, Any]:
    holders = tk.db.query(
        "SELECT worker_id FROM worker_position_assignments WHERE position_id = :p AND lower(assignment_status) = 'active' ORDER BY (assignment_type = 'Primary') DESC, start_date, assignment_id",
        {"p": row["position_id"]},
    )
    return {
        "id": row["position_id"],
        "descriptor": row.get("position_title"),
        "referenceId": _code(tk, row["position_id"]),
        "businessTitle": row.get("position_title"),
        "jobProfile": _ref(tk, "job_profiles", row.get("job_profile_id")),
        "status": _val(row.get("position_status")),
        "supervisoryOrganization": _ref(tk, "organizations", row.get("organization_id")),
        "fullTimeEquivalent": row.get("fte"),
        "scheduledWeeklyHours": row.get("scheduled_hours_per_week"),
        "payGroup": _ref(tk, "pay_groups", row.get("pay_group_id")),
        "workers": [_wref(tk, holder["worker_id"]) for holder in holders],
    }


def _pay_group_view(tk, row: dict) -> dict[str, Any]:
    return {
        "id": row["pay_group_id"],
        "descriptor": row.get("pay_group_name"),
        "referenceId": _code(tk, row["pay_group_id"]),
        "payFrequency": row.get("pay_frequency"),
        "organization": _ref(tk, "organizations", row.get("organization_id")),
        "description": row.get("description"),
    }


def _job(tk, ID: Any) -> dict[str, Any]:
    return tk.get("positions", _need(tk, "positions", ID, "job", "ID"), scoped=False)


def get_jobs(tk, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM positions ORDER BY position_title, position_id")
    return _page([_job_view(tk, row) for row in rows], limit, offset)


def get_job_by_id(tk, ID):
    return _job_view(tk, _job(tk, ID))


def get_pay_group_for_job(tk, ID, effectivedate=None, limit=None, offset=None):
    job = _job(tk, ID)
    _strict_day(effectivedate, "effectivedate")
    group = tk.get("pay_groups", job["pay_group_id"], scoped=False) if job.get("pay_group_id") else None
    return _page([_pay_group_view(tk, group)] if group else [], limit, offset)


def get_pay_group_by_id(tk, ID, subresourceID):
    job = _job(tk, ID)
    group_id = _need(tk, "pay_groups", subresourceID, "pay group", "subresourceID")
    if job.get("pay_group_id") != group_id:
        raise not_found("pay group of this job", subresourceID, field="subresourceID", job=job["position_id"])
    return _pay_group_view(tk, tk.get("pay_groups", group_id, scoped=False))


def _country_code(tk, value: Any) -> str:
    """The two-letter code of the country ``value`` names (an ID, a reference ID, a code or a name); '' when unknown."""
    text = str(value).strip()
    row = _first(tk, "SELECT country_code FROM minimum_wage_countries WHERE id = :v OR lower(descriptor) = lower(:v)", v=text)
    if row:
        return str(row["country_code"]).upper()
    key = _resolve(tk, "countries", text)
    code = text.split("=", 1)[1] if "=" in text else text
    row = _first(
        tk,
        "SELECT country_code FROM countries WHERE country_id = :k OR upper(country_code) = upper(:c) OR upper(alpha3_code) = upper(:c) OR lower(country_name) = lower(:c)",
        k=key,
        c=code,
    )
    if row:
        return str(row["country_code"]).upper()
    return code.upper() if re.fullmatch(r"[A-Za-z]{2}", code) else ""


def get_minimum_wage_rates(tk, asOfDate=None, country=None, includeLocalTaxAuthorities=False, taxAuthority=None, limit=None, offset=None):
    as_of = _strict_day(asOfDate, "asOfDate") or tk.today()
    wanted = [_norm(value) for value in (taxAuthority or []) if not _blank(value)]
    if _blank(country) and not wanted:
        raise validation_error("Give a country or at least one tax authority: minimum wage rates are only listed for one of them.", field="country")
    code = None if _blank(country) else _country_code(tk, country)
    authorities = tk.db.query(
        "SELECT a.*, r.descriptor AS region_name, r.country_code AS country_code FROM minimum_wage_tax_authorities a "
        "LEFT JOIN minimum_wage_country_regions r ON r.id = a.country_region_id ORDER BY a.id"
    )
    rank = {"federal": 0, "state": 1, "local": 2}
    views = []
    for authority in authorities:
        named = _norm(authority["id"]) in wanted
        if wanted and not named:
            continue
        if code is not None and str(authority.get("country_code") or "").upper() != code:
            continue
        if not named and _norm(authority.get("tax_authority_type")) == "local" and not includeLocalTaxAuthorities:
            continue
        rate = _first(
            tk,
            "SELECT * FROM minimum_wage_instances WHERE tax_authority_id = :a AND substr(effective_date, 1, 10) <= :d ORDER BY effective_date DESC, id LIMIT 1",
            a=authority["id"],
            d=as_of,
        )
        if rate is None:
            continue
        nation = _first(tk, "SELECT * FROM minimum_wage_countries WHERE upper(country_code) = upper(:c)", c=authority.get("country_code") or "")
        views.append(
            {
                "id": rate["id"],
                "descriptor": f"{authority.get('descriptor')}: {rate['rate']:g}",
                "rate": rate["rate"],
                "effectiveDate": _d(rate["effective_date"]),
                "taxAuthority": {
                    "id": authority["id"],
                    "descriptor": authority.get("descriptor"),
                    "taxAuthorityType": authority.get("tax_authority_type"),
                    "payrollAuthorityTaxCode": authority.get("payroll_authority_tax_code"),
                },
                "countryRegion": {"id": authority.get("country_region_id"), "descriptor": authority.get("region_name")} if authority.get("country_region_id") else None,
                "country": {"id": (nation or {}).get("id"), "descriptor": (nation or {}).get("descriptor"), "countryCode": authority.get("country_code")},
            }
        )
    views.sort(key=lambda item: (rank.get(_norm(item["taxAuthority"]["taxAuthorityType"]), 9), str(item["taxAuthority"]["descriptor"])))
    return _page(views, limit, offset)


# ======================================================================================================
# Business processes: approval and questionnaire steps
# ======================================================================================================
def _step_view(tk, row: dict) -> dict[str, Any]:
    event = tk.get("business_process_events", row["event_id"], scoped=False) or {}
    people = _people(tk)
    comments = []
    for entry in _j(row.get("comments"), []):
        author = entry.get("author")
        known = author in people["group"] or author in people["names"]
        comments.append({"id": entry.get("id"), "text": entry.get("text"), "author": _wref(tk, author) if known else {"id": author, "descriptor": author}, "timestamp": _ts(entry.get("timestamp"))})
    view = {
        "id": row["step_id"],
        "descriptor": f"{_words(row.get('step_type'))} - Step {row.get('step_order')}",
        "referenceId": _code(tk, row["step_id"]),
        "stepType": _val(row.get("step_type")),
        "order": row.get("step_order"),
        "status": _val(row.get("status")),
        "businessProcess": {
            "id": row["event_id"],
            "descriptor": _words(event.get("process_type") or "Business process"),
            "referenceId": _code(tk, row["event_id"]),
            "status": _val(event.get("status")),
            "initiator": _wref(tk, event.get("initiated_by")),
            "initiatedOn": _ts(event.get("initiated_at")),
            "completedOn": _ts(event.get("completed_at")),
        },
        "assignedTo": _wref(tk, row.get("assigned_to")),
        "creationDate": _ts(row.get("created_at")),
        "dueDate": _d(row.get("due_date")),
        "delayedDate": _d(row.get("delayed_date")),
        "completedOn": _ts(row.get("completed_at")),
        "comments": comments,
    }
    if _norm(row.get("step_type")) == "questionnaire":
        view["questionnaire"] = [
            {"id": item["questionnaire_id"], "descriptor": item.get("question_text"), "referenceId": _code(tk, item["questionnaire_id"]), "answer": item.get("response_text"), "answeredOn": _ts(item.get("responded_at"))}
            for item in tk.db.query("SELECT * FROM questionnaires WHERE step_id = :s ORDER BY rowid", {"s": row["step_id"]})
        ]
    return view


def get_event_steps(tk, businessProcess=None, createdOnOrAfter=None, createdOnOrBefore=None, dueDateOnOrAfter=None, dueDateOnOrBefore=None, stepType=None, limit=None, offset=None):
    created_from, created_to = _strict_day(createdOnOrAfter, "createdOnOrAfter"), _strict_day(createdOnOrBefore, "createdOnOrBefore")
    due_from, due_to = _strict_day(dueDateOnOrAfter, "dueDateOnOrAfter"), _strict_day(dueDateOnOrBefore, "dueDateOnOrBefore")
    _range(created_from, created_to, "createdOnOrAfter", "createdOnOrBefore")
    _range(due_from, due_to, "dueDateOnOrAfter", "dueDateOnOrBefore")
    rows = tk.db.query("SELECT * FROM event_steps ORDER BY created_at, event_id, step_order, step_id")
    if businessProcess:
        kinds = {_norm(value) for value in businessProcess if not _blank(value)}
        events = {_resolve(tk, "business_process_events", value) for value in businessProcess} - {None}
        events |= {row["event_id"] for row in tk.db.query("SELECT event_id, process_type FROM business_process_events") if _norm(row["process_type"]) in kinds}
        rows = [row for row in rows if row["event_id"] in events]
    if stepType:
        types = {_norm(value) for value in stepType if not _blank(value)}
        types |= {_norm(row["step_type_name"]) for row in tk.db.query("SELECT step_type_id, step_type_name FROM step_types") if _norm(row["step_type_id"]) in types}
        rows = [row for row in rows if _norm(row.get("step_type")) in types]
    if created_from:
        rows = [row for row in rows if (_d(row.get("created_at")) or "") >= created_from]
    if created_to:
        rows = [row for row in rows if not _blank(row.get("created_at")) and _d(row["created_at"]) <= created_to]
    if due_from:
        rows = [row for row in rows if (_d(row.get("due_date")) or "") >= due_from]
    if due_to:
        rows = [row for row in rows if not _blank(row.get("due_date")) and _d(row["due_date"]) <= due_to]
    return _page([_step_view(tk, row) for row in rows], limit, offset)


def get_event_step_by_id(tk, ID):
    return _step_view(tk, tk.get("event_steps", _need(tk, "event_steps", ID, "event step", "ID"), scoped=False))


def _step_to_act_on(tk, ID: Any, kind: str, verb: str, other_tool: str) -> dict[str, Any]:
    """The step ``ID`` if it is of ``kind`` and it is its turn; the matching tool error otherwise."""
    step = tk.get("event_steps", _need(tk, "event_steps", ID, "event step", "ID"), scoped=False)
    if _norm(step.get("step_type")) != _norm(kind):
        raise validation_error(
            f"This is a {step.get('step_type')} step, and only {kind} steps can be {verb} with this tool. {other_tool}", field="ID", step_type=step.get("step_type")
        )
    if _norm(step.get("status")) not in OPEN_STEP:
        raise invalid_transition(
            f"This step is already {step.get('status')}; only a step that is Pending, In_Progress or Delayed can be {verb}.", status=step.get("status")
        )
    event = tk.get("business_process_events", step["event_id"], scoped=False) or {}
    if _norm(event.get("status")) in CLOSED_EVENT:
        raise invalid_transition(f"The business process this step belongs to is already {event.get('status')}.", business_process_status=event.get("status"))
    marks, params = _in(OPEN_STEP, "s")
    earlier = _first(
        tk,
        f"SELECT step_order, step_type, status FROM event_steps WHERE event_id = :e AND step_order < :o AND lower(status) IN {marks} ORDER BY step_order LIMIT 1",
        e=step["event_id"],
        o=step.get("step_order") or 0,
        **params,
    )
    if earlier:
        raise invalid_transition(
            f"Step {earlier['step_order']} ({earlier['step_type']}) of this business process is still {earlier['status']} and has to be finished first.",
            waiting_for_step=earlier["step_order"],
        )
    _may_act(tk, step.get("assigned_to"), "act on a step that is assigned to somebody else")
    return step


def _with_comment(tk, step: dict, text: str) -> list[dict[str, Any]]:
    """The step's comments plus a new one by the acting user."""
    highest = 0
    for row in tk.db.query("SELECT comments FROM event_steps WHERE comments IS NOT NULL"):
        for entry in _j(row["comments"], []):
            match = re.fullmatch(r"COMMENT_(\d+)", str(entry.get("id") or ""))
            highest = max(highest, int(match.group(1)) if match else 0)
    author = _fit(tk, _user(tk)["worker_id"], "event_steps", "assigned_to") if not _blank(_user(tk).get("worker_id")) else str(_user(tk).get("full_name") or "SYSTEM")
    stamp = tk.ctx.now().strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return [*_j(step.get("comments"), []), {"id": f"COMMENT_{highest + 1:03d}", "text": text, "author": author, "timestamp": stamp}]


def _settle_event(tk, event_id: Any, *, denied: bool = False) -> None:
    """After a step was dealt with: send waiting notifications and close the business process when nothing is left."""
    now = _now(tk)
    if denied:
        tk.update("business_process_events", event_id, {"status": "Denied", "completed_at": now})
        return
    for step in tk.db.query("SELECT * FROM event_steps WHERE event_id = :e ORDER BY step_order, step_id", {"e": event_id}):
        if _norm(step.get("status")) not in OPEN_STEP:
            continue
        if _norm(step.get("step_type")) != "notification":
            break
        tk.update("event_steps", step["step_id"], {"status": "Completed", "completed_at": now})  # a notification goes out by itself once it is its turn
    marks, params = _in(OPEN_STEP, "s")
    left = tk.db.scalar(f"SELECT COUNT(*) FROM event_steps WHERE event_id = :e AND lower(status) IN {marks}", {"e": event_id, **params})
    if left:
        tk.update("business_process_events", event_id, {"status": "In_Progress"})
    else:
        tk.update("business_process_events", event_id, {"status": "Completed", "completed_at": now})


def _decide_step(tk, ID: Any, id: Any, comment: Any, status: str, verb: str) -> dict[str, Any]:
    step = _step_to_act_on(tk, ID, "Approval", verb, "Questionnaire steps are handled with complete_questionnaire_event_step.")
    _same_record(tk, "event_steps", id, step["step_id"], "id")
    changes: dict[str, Any] = {"status": status, "completed_at": _now(tk)}
    note = _text(comment, "comment")
    if note:
        changes["comments"] = _with_comment(tk, step, note)
    tk.update("event_steps", step["step_id"], changes)
    _settle_event(tk, step["event_id"], denied=status == "Denied")
    return _step_view(tk, tk.get("event_steps", step["step_id"], scoped=False))


def approve_event_step(tk, ID, id=None, comment=None, eventStatus=None):
    return _decide_step(tk, ID, id, comment, "Approved", "approved")


def deny_event_step(tk, ID, id=None, comment=None, eventStatus=None, stepAction=None, descriptor=None):
    return _decide_step(tk, ID, id, comment, "Denied", "denied")


def _questionnaire_action(tk, value: Any) -> tuple[str, str, str]:
    text = str(value or "").strip()
    wid = text
    if text not in QUESTIONNAIRE_ACTIONS and _has(tk, "reference_id_mappings"):
        row = _first(tk, "SELECT wid FROM reference_id_mappings WHERE reference_code = :c", c=text)
        wid = row["wid"] if row else text
    if wid not in QUESTIONNAIRE_ACTIONS:
        word = {"save": "SAVE_FOR_LATER"}.get(_norm(text), _norm(text).upper())
        wid = next((known for known, (code, _label) in QUESTIONNAIRE_ACTIONS.items() if code == word), "")
    if wid not in QUESTIONNAIRE_ACTIONS:
        raise validation_error(
            "stepAction.id must be 133d5c88baa64136aab041c1d2e9ed53 (Submit), d9e41a8c446c11de98360015c5e6daf6 (Save for Later) or "
            "d9e4231a446c11de98360015c5e6daf6 (Skip); action=SUBMIT, action=SAVE_FOR_LATER and action=SKIP work too.",
            field="stepAction.id",
            value=value,
        )
    return (wid, *QUESTIONNAIRE_ACTIONS[wid])


def _answer(answer: dict, where: str) -> str:
    if not _blank(answer.get("answerText")):
        return str(answer["answerText"]).strip()
    choices = [str(choice.get("descriptor") or choice.get("id") or "").strip() for choice in answer.get("answerMultipleChoices") or [] if isinstance(choice, dict)]
    if any(choices):
        return ", ".join(choice for choice in choices if choice)
    if answer.get("answerNumeric") is not None:
        return str(answer["answerNumeric"])
    if not _blank(answer.get("answerDate")):
        return _day(answer["answerDate"], f"{where}.answerDate")
    raise validation_error(f"{where} needs an answer: answerText, answerNumeric, answerDate or answerMultipleChoices.", field=where)


def complete_questionnaire_event_step(tk, ID, stepAction, questionnaireResponse=None):
    step = _step_to_act_on(tk, ID, "Questionnaire", "completed", "Approval steps are handled with approve_event_step and deny_event_step.")
    wid, action, label = _questionnaire_action(tk, _id_of(stepAction))
    questions = tk.db.query("SELECT * FROM questionnaires WHERE step_id = :s ORDER BY rowid", {"s": step["step_id"]})
    own = {question["questionnaire_id"] for question in questions}
    answers = (questionnaireResponse or {}).get("questionnaireAnswers") or []
    now = _now(tk)
    if action == "SKIP":
        if answers:
            raise validation_error("Leave questionnaireResponse out when the questionnaire is skipped.", field="questionnaireResponse")
    else:
        if not answers:
            raise validation_error(f"questionnaireResponse.questionnaireAnswers is required for {label}.", field="questionnaireResponse.questionnaireAnswers")
        given: dict[Any, str] = {}
        for index, answer in enumerate(answers):
            where = f"questionnaireResponse.questionnaireAnswers[{index}]"
            reference = _id_of(answer.get("questionItem"))
            question = _resolve(tk, "questionnaires", reference)
            if question not in own:
                raise validation_error(f"{where}.questionItem.id does not name a question of this step.", field=f"{where}.questionItem.id", value=reference, questions=sorted(own))
            if question in given:
                raise validation_error(f"{where} answers a question that is answered earlier in the same call.", field=f"{where}.questionItem.id", value=reference)
            given[question] = _answer(answer, where)
        if action == "SUBMIT":
            missing = [question["questionnaire_id"] for question in questions if question["questionnaire_id"] not in given and _blank(question.get("response_text"))]
            if missing:
                raise validation_error("Every question of the step needs an answer before the questionnaire can be submitted.", field="questionnaireResponse.questionnaireAnswers", unanswered=missing)
        for question, text in given.items():
            tk.update("questionnaires", question, {"response_text": text, "responded_at": now})
    if action == "SAVE_FOR_LATER":
        tk.update("event_steps", step["step_id"], {"status": "In_Progress"})
    else:
        tk.update("event_steps", step["step_id"], {"status": "Completed", "completed_at": now})
    _settle_event(tk, step["event_id"])
    return {**_step_view(tk, tk.get("event_steps", step["step_id"], scoped=False)), "stepAction": {"id": wid, "descriptor": label}}


# ======================================================================================================
# Performance scorecards
# ======================================================================================================
def _scorecard_view(tk, row: dict) -> dict[str, Any]:
    extra = _first(tk, "SELECT * FROM scorecard_result_details WHERE scorecard_id = :s", s=row["scorecard_id"]) or {}
    evaluation = extra.get("evaluation_date") or row.get("period_end_date")
    template = row.get("template_scorecard_id")
    return {
        "id": row["scorecard_id"],
        "descriptor": extra.get("descriptor") or f"{template or 'Scorecard'} result for {_name(tk, row.get('worker_id')) or 'nobody'} ({_d(evaluation) or 'no evaluation date'})",
        "referenceId": _code(tk, row["scorecard_id"]),
        "evaluationDate": _d(evaluation),
        "scorecardID": {"id": f"Compensation_Scorecard_ID={template}", "descriptor": template} if not _blank(template) else None,
        "worker": _wref(tk, row.get("worker_id")),
        "periodStartDate": _d(row.get("period_start_date")),
        "periodEndDate": _d(row.get("period_end_date")),
        "totalScore": row.get("total_score"),
        "status": _val(row.get("status")),
        "reviewer": _uref(tk, row.get("reviewer_id")),
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
        "scores": [
            {"id": score["score_id"], "metric": score.get("metric_name"), "score": score.get("score_value"), "maxScore": score.get("max_score"), "weight": score.get("weight"), "comments": score.get("comments")}
            for score in tk.db.query("SELECT * FROM scorecard_scores WHERE scorecard_id = :s ORDER BY rowid", {"s": row["scorecard_id"]})
        ],
        "goalsResults": [
            {"id": goal["goals_result_id"], "resultType": goal.get("result_type"), "weightedFundingPercent": goal.get("weighted_funding_percent")}
            for goal in tk.db.query("SELECT * FROM scorecard_goals_results WHERE scorecard_id = :s ORDER BY result_type, goals_result_id", {"s": row["scorecard_id"]})
        ],
    }


def get_scorecard_results(tk, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM scorecard_results ORDER BY created_at, scorecard_id")
    return _page([_scorecard_view(tk, row) for row in rows], limit, offset)


def get_scorecard_result_by_id(tk, ID):
    return _scorecard_view(tk, tk.get("scorecard_results", _need(tk, "scorecard_results", ID, "scorecard result", "ID"), scoped=False))


def create_scorecard_result(tk, evaluationDate, scorecardID, id=None, descriptor=None):
    day = _strict_day(evaluationDate, "evaluationDate", required=True)
    reference = _id_of(scorecardID)
    if _blank(reference):
        raise validation_error("scorecardID.id is required.", field="scorecardID.id")
    existing = _resolve(tk, "scorecard_results", reference)
    if existing is not None:  # "the scorecard this result uses"
        template = tk.get("scorecard_results", existing, scoped=False).get("template_scorecard_id")
    else:
        known = {_norm(row["t"]): row["t"] for row in tk.db.query("SELECT DISTINCT template_scorecard_id AS t FROM scorecard_results WHERE template_scorecard_id IS NOT NULL")}
        template = known.get(_norm(reference))
        if template is None:
            raise not_found("compensation scorecard", reference, field="scorecardID.id", known=[f"Compensation_Scorecard_ID={name}" for name in sorted(known.values())])
    new_id = _own_id(tk, "scorecard_results", id)
    worker = _me(tk, "scorecard_results")
    marks, params = _in(_same(tk, worker))
    twin = _first(
        tk,
        f"SELECT r.scorecard_id FROM scorecard_results r LEFT JOIN scorecard_result_details d ON d.scorecard_id = r.scorecard_id "
        f"WHERE r.worker_id IN {marks} AND r.template_scorecard_id = :t AND substr(COALESCE(d.evaluation_date, r.period_end_date), 1, 10) = :d",
        t=template,
        d=day,
        **params,
    )
    if twin:
        raise conflict(f"There already is a result of scorecard {template} for {_name(tk, worker)} with evaluation date {day}.", id=twin["scorecard_id"])
    row = tk.insert("scorecard_results", {"scorecard_id": new_id or _wid(tk, "scorecard_results"), "worker_id": worker, "template_scorecard_id": template, "status": "Draft"})
    tk.insert("scorecard_result_details", {"scorecard_id": row["scorecard_id"], "descriptor": _text(descriptor, "descriptor", most=200), "evaluation_date": _midnight(day)})
    return _scorecard_view(tk, row)


# ======================================================================================================
# Expenses
# ======================================================================================================
LOCKED_ENTRY = ("submitted", "approved")
MIME = {"pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "tif": "image/tiff", "tiff": "image/tiff", "gif": "image/gif", "txt": "text/plain", "csv": "text/csv"}


def _content_type(reference: Any, file_name: Any) -> str | None:
    """The MIME type behind a contentType reference (``application/pdf``, ``contentType=PDF``, ...) or the file's extension."""
    text = str(_id_of(reference) or "").strip()
    value = text.split("=", 1)[1] if "=" in text else text
    if "/" in value:
        return value.lower()
    if value.lower().lstrip(".") in MIME:
        return MIME[value.lower().lstrip(".")]
    extension = str(file_name or "").rsplit(".", 1)[-1].lower() if "." in str(file_name or "") else ""
    return MIME.get(extension) or (value or None)


def _expense_types(tk) -> dict[str, str]:
    return {_norm(row["t"]): row["t"] for row in tk.db.query("SELECT DISTINCT expense_type AS t FROM expense_entries WHERE expense_type IS NOT NULL")}


def _expense_type(tk, reference: Any) -> str | None:
    """The expense type an expenseItem names: a type by name (``expenseItem=Meals``) or the type of an existing entry (``expenseItem=EXP_001``)."""
    if reference is None:
        return None
    given = _id_of(reference)
    if _blank(given):
        raise validation_error("expenseItem.id is required when expenseItem is given.", field="expenseItem.id")
    known = _expense_types(tk)
    if _norm(given) in known:
        return known[_norm(given)]
    entry = _resolve(tk, "expense_entries", given)
    if entry is not None:
        return tk.get("expense_entries", entry, scoped=False).get("expense_type")
    label = reference.get("descriptor") if isinstance(reference, dict) else None
    if not _blank(label) and _norm(label) in known:
        return known[_norm(label)]
    raise not_found("expense item", given, field="expenseItem.id", known=[f"expenseItem={name.replace(' ', '_')}" for name in sorted(known.values())])


def _attachment_view(row: dict) -> dict[str, Any]:
    return {
        "id": row["attachment_id"],
        "descriptor": row.get("file_name"),
        "fileName": row.get("file_name"),
        "fileLength": row.get("file_size"),
        "contentType": {"id": row.get("file_type"), "descriptor": row.get("file_type")} if not _blank(row.get("file_type")) else None,
        "uploadedOn": _ts(row.get("uploaded_at")),
    }


def _entry_view(tk, row: dict) -> dict[str, Any]:
    entry_id = row["entry_id"]
    extra = _first(tk, "SELECT * FROM expense_entry_details WHERE entry_id = :e", e=entry_id)
    line = _first(tk, "SELECT report_id FROM expense_report_lines WHERE entry_id = :e ORDER BY rowid LIMIT 1", e=entry_id)
    report = tk.get("expense_reports", line["report_id"], scoped=False) if line else None
    kind = row.get("expense_type")
    amount = _money(row.get("amount"))
    return {
        "id": entry_id,
        "descriptor": f"{kind or 'Expense'} on {_d(row.get('transaction_date'))}" + (f": {amount:.2f} {row.get('currency_code') or ''}".rstrip() if amount is not None else ""),
        "referenceId": _code(tk, entry_id),
        "date": _d(row.get("transaction_date")),
        "amount": amount,
        "currency": row.get("currency_code"),
        "expenseItem": {"id": "expenseItem=" + re.sub(r"\s+", "_", str(kind).strip()), "descriptor": kind} if not _blank(kind) else None,
        "merchant": (extra or {}).get("merchant"),
        "memo": extra.get("memo") if extra else row.get("description"),
        "status": _val(row.get("status")),
        "worker": _wref(tk, row.get("worker_id")),
        "expenseReport": {"id": report["report_id"], "descriptor": report.get("report_name"), "status": _val(report.get("status"))} if report else None,
        "attachments": [_attachment_view(item) for item in tk.db.query("SELECT * FROM expense_attachments WHERE entry_id = :e ORDER BY uploaded_at, attachment_id", {"e": entry_id})],
        "hasOCRReceipt": None if not extra or extra.get("has_ocr_receipt") is None else bool(extra["has_ocr_receipt"]),
        "scanStatus": {"id": extra["scan_status_id"], "descriptor": _words(str(extra["scan_status_id"]).split("=", 1)[-1])} if extra and not _blank(extra.get("scan_status_id")) else None,
        "createdOn": _ts(row.get("created_at")),
        "lastUpdatedOn": _ts(row.get("updated_at")),
    }


def _entry(tk, ID: Any, field: str = "ID") -> dict[str, Any]:
    return tk.get("expense_entries", _need(tk, "expense_entries", ID, "expense entry", field), scoped=False)


def _editable_entry(tk, ID: Any, verb: str) -> dict[str, Any]:
    entry = _entry(tk, ID)
    if _norm(entry.get("status")) in LOCKED_ENTRY:
        raise invalid_transition(f"This expense entry is {entry.get('status')} and can no longer be {verb}.", status=entry.get("status"))
    _may_act(tk, entry.get("worker_id"), "change somebody else's expense entry")
    return entry


def _new_attachment(tk, entry_id: Any, item: dict, where: str) -> dict[str, Any]:
    name = _text(item.get("fileName"), f"{where}fileName", most=255, required=True)
    size = item.get("fileLength")
    if size is not None and (isinstance(size, bool) or not isinstance(size, int) or size < 0):
        raise validation_error(f"{where}fileLength must be a whole number of bytes, 0 or more.", field=f"{where}fileLength", value=size)
    new_id = _wid(tk, "expense_attachments")
    return tk.insert(
        "expense_attachments",
        {"attachment_id": new_id, "entry_id": entry_id, "file_name": name, "file_path": f"/attachments/{new_id}_{name}", "file_size": size, "file_type": _content_type(item.get("contentType"), name), "uploaded_at": _now(tk)},
    )


def _attach(tk, entry_id: Any, attachments: Any) -> None:
    """Put the listed files on an entry: an ``id`` names an attachment that exists, anything else becomes a new one."""
    for index, item in enumerate(attachments or []):
        where = f"attachments[{index}]."
        if not isinstance(item, dict):
            raise validation_error(f"attachments[{index}] must be an object.", field=f"attachments[{index}]")
        if _blank(item.get("id")):
            _new_attachment(tk, entry_id, item, where)
            continue
        existing = tk.get("expense_attachments", _need(tk, "expense_attachments", item["id"], "expense attachment", f"{where}id"), scoped=False)
        if not _blank(existing.get("entry_id")) and existing["entry_id"] != entry_id:
            raise conflict("That attachment already belongs to another expense entry.", field=f"{where}id", attachment=existing["attachment_id"], entry=existing["entry_id"])
        tk.update("expense_attachments", existing["attachment_id"], {"entry_id": entry_id})


def get_expense_entries(tk, entryType=None, expenseEntryStatus=None, fromDate=None, toDate=None, limit=None, offset=None):
    first, last = _strict_day(fromDate, "fromDate"), _strict_day(toDate, "toDate")
    _range(first, last, "fromDate", "toDate")
    rows = tk.db.query("SELECT * FROM expense_entries ORDER BY transaction_date, entry_id")
    if not _blank(entryType):
        rows = [row for row in rows if _norm(row.get("expense_type")) == _norm(entryType)]
    if not _blank(expenseEntryStatus):
        rows = [row for row in rows if _norm(row.get("status")) == _norm(expenseEntryStatus)]
    if first:
        rows = [row for row in rows if (_d(row.get("transaction_date")) or "") >= first]
    if last:
        rows = [row for row in rows if not _blank(row.get("transaction_date")) and _d(row["transaction_date"]) <= last]
    return _page([_entry_view(tk, row) for row in rows], limit, offset)


def get_expense_entry_by_id(tk, ID):
    return _entry_view(tk, _entry(tk, ID))


def create_expense_entry(tk, date, expenseItem=None, amount=None, merchant=None, memo=None, attachments=None, hasOCRReceipt=None, scanStatus=None):
    day = _day(date, "date", required=True)
    kind = _expense_type(tk, expenseItem)
    value = _number(amount, "amount", least=0)
    shop, note = _text(merchant, "merchant", most=200), _text(memo, "memo", most=1000)
    worker = _me(tk, "expense_entries")
    marks, params = _in(_same(tk, worker))
    usual = _first(tk, f"SELECT currency_code FROM expense_entries WHERE worker_id IN {marks} AND currency_code IS NOT NULL GROUP BY 1 ORDER BY COUNT(*) DESC, 1 LIMIT 1", **params)
    entry = tk.insert(
        "expense_entries",
        {
            "entry_id": _wid(tk, "expense_entries"),
            "worker_id": worker,
            "transaction_date": _midnight(day),
            "amount": value,
            "currency_code": (usual or {}).get("currency_code") or "USD",
            "expense_type": kind,
            "description": note or shop,
            "status": "Draft",
        },
    )
    scan = _id_of(scanStatus)
    tk.insert("expense_entry_details", {"entry_id": entry["entry_id"], "merchant": shop, "memo": note, "has_ocr_receipt": hasOCRReceipt, "scan_status_id": None if _blank(scan) else str(scan).strip()})
    _attach(tk, entry["entry_id"], attachments)
    return _entry_view(tk, entry)


def update_expense_entry(tk, ID, date=None, expenseItem=None, amount=None, merchant=None, memo=None, attachments=None):
    entry = _editable_entry(tk, ID, "changed")
    if all(value is None for value in (date, expenseItem, amount, merchant, memo)) and not attachments:
        raise validation_error("Give at least one thing to change: date, expenseItem, amount, merchant, memo or attachments.")
    changes: dict[str, Any] = {}
    if date is not None:
        changes["transaction_date"] = _midnight(_day(date, "date", required=True))
    if expenseItem is not None:
        changes["expense_type"] = _expense_type(tk, expenseItem)
    if amount is not None:
        changes["amount"] = _number(amount, "amount", least=0)
    extra = _first(tk, "SELECT * FROM expense_entry_details WHERE entry_id = :e", e=entry["entry_id"])
    if merchant is not None or memo is not None:
        shop = _text(merchant, "merchant", most=200) if merchant is not None else (extra or {}).get("merchant")
        note = _text(memo, "memo", most=1000) if memo is not None else (extra.get("memo") if extra else entry.get("description"))
        if extra:
            tk.update("expense_entry_details", entry["entry_id"], {"merchant": shop, "memo": note})
        else:
            tk.insert("expense_entry_details", {"entry_id": entry["entry_id"], "merchant": shop, "memo": note})
        changes["description"] = note or shop
    if changes:
        tk.update("expense_entries", entry["entry_id"], changes)
    _attach(tk, entry["entry_id"], attachments)
    line = _first(tk, "SELECT report_id FROM expense_report_lines WHERE entry_id = :e LIMIT 1", e=entry["entry_id"])
    if line and "amount" in changes:  # the report line and the report's total follow the entry
        tk.db.execute("UPDATE expense_report_lines SET line_amount = :a, updated_at = :n WHERE entry_id = :e", {"a": changes["amount"], "n": _now(tk), "e": entry["entry_id"]})
        _retotal_report(tk, line["report_id"])
    return _entry_view(tk, tk.get("expense_entries", entry["entry_id"], scoped=False))


def delete_expense_entry(tk, ID):
    entry = _editable_entry(tk, ID, "deleted")
    line = _first(tk, "SELECT report_id FROM expense_report_lines WHERE entry_id = :e LIMIT 1", e=entry["entry_id"])
    if line:
        report = tk.get("expense_reports", line["report_id"], scoped=False) or {}
        raise conflict(f"This expense entry is a line of the expense report '{report.get('report_name')}' and cannot be deleted.", report=line["report_id"])
    tk.delete("expense_attachments", {"entry_id": entry["entry_id"]})
    tk.delete("expense_entry_details", {"entry_id": entry["entry_id"]})
    tk.delete("expense_entries", {"entry_id": entry["entry_id"]})
    return {"id": entry["entry_id"], "deleted": True}


def create_expense_attachment(tk, contentType, fileLength=None, fileName=None, descriptor=None, href=None, id=None):
    entry_id = None
    if not _blank(id):  # the entry the file belongs to
        entry_id = _editable_entry(tk, id, "given new attachments")["entry_id"]
    row = _new_attachment(tk, entry_id, {"fileName": fileName, "fileLength": fileLength, "contentType": contentType}, "")
    return {**_attachment_view(row), "entry": {"id": entry_id} if entry_id else None}


def _report_view(tk, row: dict) -> dict[str, Any]:
    lines = []
    for line in tk.db.query("SELECT * FROM expense_report_lines WHERE report_id = :r ORDER BY line_order, line_id", {"r": row["report_id"]}):
        entry = tk.get("expense_entries", line["entry_id"], scoped=False) if line.get("entry_id") else None
        lines.append(
            {
                "id": line["line_id"],
                "lineOrder": line.get("line_order"),
                "amount": _money(line.get("line_amount")),
                "entry": {"id": entry["entry_id"], "descriptor": f"{entry.get('expense_type') or 'Expense'} on {_d(entry.get('transaction_date'))}", "date": _d(entry.get("transaction_date")), "status": _val(entry.get("status"))} if entry else None,
            }
        )
    return {
        "id": row["report_id"],
        "descriptor": row.get("report_name"),
        "referenceId": _code(tk, row["report_id"]),
        "worker": _wref(tk, row.get("worker_id")),
        "status": _val(row.get("status")),
        "totalAmount": _money(row.get("total_amount")),
        "currency": row.get("currency_code"),
        "submittedOn": _ts(row.get("submitted_at")),
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
        "lines": lines,
    }


def _retotal_report(tk, report_id: Any) -> None:
    total = tk.db.scalar("SELECT COALESCE(SUM(line_amount), 0) FROM expense_report_lines WHERE report_id = :r", {"r": report_id})
    tk.update("expense_reports", report_id, {"total_amount": round(float(total or 0), 2)})


def _draft_report(tk, ID: Any, verb: str) -> dict[str, Any]:
    report = tk.get("expense_reports", _need(tk, "expense_reports", ID, "expense report", "ID"), scoped=False)
    if _norm(report.get("status")) != "draft":
        raise invalid_transition(f"This expense report is {report.get('status')}; only a Draft report can be {verb}.", status=report.get("status"))
    _may_act(tk, report.get("worker_id"), "change somebody else's expense report")
    return report


def create_expense_report_lines(tk, ID, date=None, travelBookingRecord=None, expenseItem=None, quickExpense=None, memo=None, totalAmount=None, creditCardTransaction=None):
    report = _draft_report(tk, ID, "given new lines")
    for field, reference in (("travelBookingRecord", travelBookingRecord), ("creditCardTransaction", creditCardTransaction)):
        if reference is not None:  # this database holds no such records, so none can be named
            raise not_found(_words(re.sub(r"([A-Z])", r" \1", field)).lower(), _id_of(reference), field=f"{field}.id")
    amount = _number(totalAmount, "totalAmount", least=0)
    note = _text(memo, "memo", most=1000)
    if quickExpense is not None:
        entry = _entry(tk, _id_of(quickExpense), "quickExpense.id")
        if entry.get("worker_id") not in _same(tk, report.get("worker_id")):
            raise validation_error("The quick expense belongs to another worker than the expense report.", field="quickExpense.id")
        used = _first(tk, "SELECT report_id FROM expense_report_lines WHERE entry_id = :e LIMIT 1", e=entry["entry_id"])
        if used:
            raise conflict("That quick expense is already a line of an expense report.", field="quickExpense.id", report=used["report_id"])
        if amount is None:
            amount = entry.get("amount")
        if amount is None:
            raise validation_error("The quick expense has no amount; give totalAmount.", field="totalAmount")
    else:
        day = _day(date, "date")
        if day is None or amount is None:
            raise validation_error("A line that is not based on a quick expense needs a date and a totalAmount.", field="date" if day is None else "totalAmount")
        entry = tk.insert(
            "expense_entries",
            {
                "entry_id": _wid(tk, "expense_entries"),
                "worker_id": _fit(tk, report["worker_id"], "expense_entries"),
                "transaction_date": _midnight(day),
                "amount": amount,
                "currency_code": report.get("currency_code") or "USD",
                "expense_type": _expense_type(tk, expenseItem),
                "description": note,
                "status": "Draft",
            },
        )
        tk.insert("expense_entry_details", {"entry_id": entry["entry_id"], "memo": note})
    order = int(tk.db.scalar("SELECT COALESCE(MAX(line_order), 0) FROM expense_report_lines WHERE report_id = :r", {"r": report["report_id"]}) or 0) + 1
    line = tk.insert("expense_report_lines", {"line_id": _wid(tk, "expense_report_lines"), "report_id": report["report_id"], "entry_id": entry["entry_id"], "line_amount": amount, "line_order": order})
    _retotal_report(tk, report["report_id"])
    stored = tk.get("expense_reports", report["report_id"], scoped=False)
    return {
        "id": line["line_id"],
        "descriptor": f"Line {order} of {stored.get('report_name')}",
        "lineOrder": order,
        "date": _d(tk.get("expense_entries", entry["entry_id"], scoped=False).get("transaction_date")),
        "amount": _money(amount),
        "memo": note,
        "quickExpense": {"id": entry["entry_id"], "descriptor": _entry_view(tk, tk.get("expense_entries", entry["entry_id"], scoped=False))["descriptor"]},
        "expenseReport": _report_view(tk, stored),
    }


def submit_expense_report(tk, ID, expenseReport):
    report = _draft_report(tk, ID, "submitted")
    reference = _id_of(expenseReport)
    if _blank(reference) or _resolve(tk, "expense_reports", reference) != report["report_id"]:
        raise validation_error("expenseReport.id must name the same expense report as ID.", field="expenseReport.id", value=reference)
    if not tk.db.scalar("SELECT COUNT(*) FROM expense_report_lines WHERE report_id = :r", {"r": report["report_id"]}):
        raise validation_error("An expense report needs at least one line before it can be submitted.", field="ID")
    now = _now(tk)
    tk.update("expense_reports", report["report_id"], {"status": "Submitted", "submitted_at": now})
    tk.db.execute(
        "UPDATE expense_entries SET status = 'Submitted', updated_at = :n WHERE entry_id IN (SELECT entry_id FROM expense_report_lines WHERE report_id = :r) AND lower(status) IN ('draft', 'pending', 'rejected')",
        {"n": now, "r": report["report_id"]},
    )
    return _report_view(tk, tk.get("expense_reports", report["report_id"], scoped=False))


# ======================================================================================================
# Countries and contact changes
# ======================================================================================================
def _country(tk, ID: Any) -> dict[str, Any]:
    key = _resolve(tk, "countries", ID)
    if key is None and not _blank(ID):
        code = str(ID).strip().split("=", 1)[-1]
        row = _first(tk, "SELECT country_id FROM countries WHERE upper(country_code) = upper(:c) OR upper(alpha3_code) = upper(:c)", c=code)
        key = row["country_id"] if row else None
    if key is None:
        raise not_found("country", ID, field="ID")
    return tk.get("countries", key, scoped=False)


def _country_view(tk, row: dict) -> dict[str, Any]:
    return {
        "id": row["country_id"],
        "descriptor": row.get("country_name"),
        "referenceId": _code(tk, row["country_id"]),
        "alpha2Code": row.get("country_code"),
        "alpha3Code": row.get("alpha3_code"),
        "enabledForAddressLookup": bool(row.get("enabled_for_address_lookup")),
    }


def get_countries(tk, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM countries ORDER BY country_name, country_id")
    return _page([_country_view(tk, row) for row in rows], limit, offset)


def get_country_by_id(tk, ID):
    return _country_view(tk, _country(tk, ID))


def _component_type(tk, table: str, code: Any) -> dict[str, Any] | None:
    if _blank(code):
        return None
    row = _first(tk, f'SELECT descriptor FROM "{table}" WHERE type_code = :c', c=code) if _has(tk, table) else None
    return {"id": code, "descriptor": (row or {}).get("descriptor") or _words(code)}


def get_country_address_components(tk, ID, addressConfigurationFormat=None, currentAddress=None, useWesternScript=None, limit=None, offset=None):
    country = _country(tk, ID)
    rows = [] if _blank(addressConfigurationFormat) else tk.db.query(
        "SELECT * FROM address_components WHERE country_id = :c AND address_configuration_format = :f ORDER BY component_order, component_id",
        {"c": country["country_id"], "f": addressConfigurationFormat},
    )
    views = [
        {
            "id": row["component_id"],
            "descriptor": row.get("component_name"),
            "label": row.get("component_name"),
            "componentType": _component_type(tk, "address_component_types", row.get("component_type")),
            "webServiceAlias": row.get("web_service_alias"),
            "required": bool(row.get("is_required")),
            "order": row.get("component_order"),
            "type": row.get("component_data_type"),
            "addressConfigurationFormat": row.get("address_configuration_format"),
        }
        for row in rows
    ]
    return _page(views, limit, offset)


def get_country_name_components(tk, ID, currentName=None, nameConfigurationFormat=None, useWesternScript=None, limit=None, offset=None):
    country = _country(tk, ID)
    rows = [] if _blank(nameConfigurationFormat) else tk.db.query(
        "SELECT * FROM name_components WHERE country_id = :c AND name_configuration_format = :f ORDER BY component_order, component_id",
        {"c": country["country_id"], "f": nameConfigurationFormat},
    )
    views = [
        {
            "id": row["component_id"],
            "descriptor": row.get("component_name"),
            "label": row.get("label") or row.get("component_name"),
            "componentType": _component_type(tk, "name_component_types", row.get("component_type")),
            "webServiceAlias": row.get("web_service_alias"),
            "required": bool(row.get("is_required")),
            "order": row.get("component_order"),
            "maxLength": row.get("max_length"),
            "showDisplayOnlyOnPreferred": bool(row.get("show_display_only_on_preferred")),
            "nameConfigurationFormat": row.get("name_configuration_format"),
        }
        for row in rows
    ]
    return _page(views, limit, offset)


def get_home_contact_change(tk, ID):
    row = tk.get("home_contact_information_changes", _need(tk, "home_contact_information_changes", ID, "home contact change", "ID"), scoped=False)
    return {
        "id": row["change_id"],
        "descriptor": f"{row.get('change_type')} change for {_name(tk, row.get('worker_id'))}",
        "referenceId": _code(tk, row["change_id"]),
        "worker": _wref(tk, row.get("worker_id")),
        "changeType": _val(row.get("change_type")),
        "oldValue": row.get("old_value"),
        "newValue": row.get("new_value"),
        "effectiveDate": _d(row.get("effective_date")),
        "status": _val(row.get("status")),
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
    }


# ======================================================================================================
# Feedback
# ======================================================================================================
def _badge_view(tk, row: dict) -> dict[str, Any]:
    return {
        "id": row["badge_id"],
        "descriptor": row.get("badge_name"),
        "referenceId": _code(tk, row["badge_id"]),
        "name": row.get("badge_name"),
        "description": row.get("badge_description"),
        "icon": {"id": row.get("icon_id"), "descriptor": row.get("icon_descriptor")} if not _blank(row.get("icon_id")) else None,
        "active": bool(row.get("is_active")),
    }


def get_feedback_badges(tk, is_active=None, limit=None, offset=None):
    wanted = True if is_active is None else bool(is_active)
    rows = [row for row in tk.db.query("SELECT * FROM feedback_badges ORDER BY badge_name, badge_id") if bool(row.get("is_active")) == wanted]
    return _page([_badge_view(tk, row) for row in rows], limit, offset)


def get_feedback_badge_by_id(tk, ID):
    return _badge_view(tk, tk.get("feedback_badges", _need(tk, "feedback_badges", ID, "feedback badge", "ID"), scoped=False))


def _feedback_label(feedback_type: Any) -> str:
    """ "Performance" -> "Performance feedback"; "360_Feedback" -> "360 Feedback"."""
    words = _words(feedback_type or "Feedback")
    return words if words.lower().endswith("feedback") else f"{words} feedback"


def _feedback_questions(tk, feedback_type: Any) -> list[dict[str, Any]]:
    return [row for row in tk.db.query("SELECT * FROM feedback_questions WHERE is_active = 1 ORDER BY question_id") if _norm(row.get("feedback_type")) == _norm(feedback_type)]


def _question_view(tk, question: dict) -> dict[str, Any]:
    return {
        "id": question["question_id"],
        "descriptor": question.get("question_text"),
        "questionType": _ref(tk, "feedback_question_types", question.get("question_type_id")),
        "choices": [
            {"id": choice["choice_id"], "descriptor": choice.get("choice_text"), "value": choice.get("choice_value")}
            for choice in tk.db.query("SELECT * FROM feedback_question_choices WHERE question_id = :q ORDER BY choice_order, choice_id", {"q": question["question_id"]})
        ],
    }


def _feedback_view(tk, row: dict) -> dict[str, Any]:
    comments = []
    for answer in tk.db.query("SELECT * FROM feedback_responses WHERE event_id = :e ORDER BY rowid", {"e": row["event_id"]}):
        question = tk.get("feedback_questions", answer["question_id"], scoped=False) if answer.get("question_id") else None
        comments.append(
            {
                "id": answer["response_id"],
                "feedbackQuestion": _ref(tk, "feedback_questions", answer.get("question_id")),
                "questionType": _ref(tk, "feedback_question_types", (question or {}).get("question_type_id")),
                "response": answer.get("text_response"),
                "numericAnswer": answer.get("numeric_answer"),
                "dateAnswer": answer.get("date_answer"),
                "multipleChoiceAnswers": [_ref(tk, "feedback_question_choices", answer["choice_id"])] if not _blank(answer.get("choice_id")) else [],
                "feedbackDeclined": bool(answer.get("is_declined")),
                "feedbackDeclineReason": answer.get("decline_reason"),
            }
        )
    return {
        "id": row["event_id"],
        "descriptor": f"{_feedback_label(row.get('feedback_type'))} about {_name(tk, row.get('requester_id'))} from {_name(tk, row.get('responder_id'))}",
        "referenceId": _code(tk, row["event_id"]),
        "feedbackType": _val(row.get("feedback_type")),
        "status": _val(row.get("status")),
        "overallStatus": row.get("overall_status"),
        "requestedBy": _wref(tk, row.get("requester_id")),
        "aboutWorker": _wref(tk, row.get("requester_id")),
        "responder": _wref(tk, row.get("responder_id")),
        "requestedOn": _ts(row.get("requested_at")),
        "dueDate": _d(row.get("due_date")),
        "expirationDate": _d(row.get("expiration_date")),
        "respondedOn": _ts(row.get("responded_at")),
        "feedback": row.get("feedback_text"),
        "feedbackPrivate": bool(row.get("feedback_private")),
        "feedbackConfidential": bool(row.get("feedback_confidential")),
        "comment": row.get("business_process_comment"),
        "feedbackComments": comments,
        "questions": [_question_view(tk, question) for question in _feedback_questions(tk, row.get("feedback_type"))],
    }


def get_feedback_given_events(tk, worker_id=None, responder_id=None, status=None, from_date=None, to_date=None, limit=None, offset=None):
    first, last = _day(from_date, "from_date"), _day(to_date, "to_date")
    _range(first, last, "from_date", "to_date")
    rows = tk.db.query("SELECT * FROM feedback_events ORDER BY requested_at, event_id")
    if not _blank(worker_id):
        about = _worker_filter(tk, worker_id)
        rows = [row for row in rows if row.get("requester_id") in about]
    if not _blank(responder_id):
        responders = _worker_filter(tk, responder_id)
        rows = [row for row in rows if row.get("responder_id") in responders]
    if not _blank(status):
        rows = [row for row in rows if _norm(status) in (_norm(row.get("status")), _norm(row.get("overall_status")))]
    if first:
        rows = [row for row in rows if (_d(row.get("requested_at")) or "") >= first]
    if last:
        rows = [row for row in rows if not _blank(row.get("requested_at")) and _d(row["requested_at"]) <= last]
    return _page([_feedback_view(tk, row) for row in rows], limit, offset)


def get_feedback_given_event_by_id(tk, ID):
    return _feedback_view(tk, tk.get("feedback_events", _need(tk, "feedback_events", ID, "feedback event", "ID"), scoped=False))


def _feedback_answer(tk, event: dict, questions: list[dict], item: dict, where: str) -> dict[str, Any]:
    """One entry of feedbackComments as a row for ``feedback_responses``."""
    reference = _id_of(item.get("feedbackQuestion"))
    if _blank(reference):
        if len(questions) != 1:
            raise validation_error(f"{where}.feedbackQuestion.id is required: say which question is answered.", field=f"{where}.feedbackQuestion.id", questions=[q["question_id"] for q in questions])
        question = questions[0]
    else:
        key = _resolve(tk, "feedback_questions", reference)
        question = next((candidate for candidate in questions if candidate["question_id"] == key), None)
        if question is None:
            raise validation_error(
                f"{where}.feedbackQuestion.id is not a question of {_feedback_label(event.get('feedback_type'))}.", field=f"{where}.feedbackQuestion.id", value=reference, questions=[q["question_id"] for q in questions]
            )
    row: dict[str, Any] = {"question_id": question["question_id"], "choice_id": None, "numeric_answer": None, "text_response": _text(item.get("response"), f"{where}.response", most=4000), "date_answer": _day(item.get("dateAnswer"), f"{where}.dateAnswer"), "is_declined": 0, "decline_reason": None}
    if item.get("feedbackDeclined"):
        return {**row, "is_declined": 1, "decline_reason": _text(item.get("feedbackDeclineReason"), f"{where}.feedbackDeclineReason", most=1000)}
    choices = tk.db.query("SELECT * FROM feedback_question_choices WHERE question_id = :q ORDER BY choice_order, choice_id", {"q": question["question_id"]})
    picked = None
    for chosen in item.get("multipleChoiceAnswers") or []:
        key = _resolve(tk, "feedback_question_choices", _id_of(chosen))
        picked = next((choice for choice in choices if choice["choice_id"] == key), None)
        if picked is None:
            raise validation_error(f"{where}.multipleChoiceAnswers names a choice that this question does not offer.", field=f"{where}.multipleChoiceAnswers", value=_id_of(chosen), choices=[choice["choice_id"] for choice in choices])
        break
    number = _number(item.get("numericAnswer"), f"{where}.numericAnswer")
    if picked is None and number is not None and choices:
        picked = next((choice for choice in choices if choice.get("choice_value") is not None and float(choice["choice_value"]) == number), None)
        if picked is None:
            raise validation_error(f"{where}.numericAnswer is not one of the values this question offers.", field=f"{where}.numericAnswer", value=item.get("numericAnswer"), values=[choice.get("choice_value") for choice in choices])
    if picked is not None:
        row["choice_id"] = picked["choice_id"]
        number = picked.get("choice_value") if number is None else number
    row["numeric_answer"] = number
    if picked is None and number is None and row["text_response"] is None and row["date_answer"] is None:
        raise validation_error(f"{where} needs an answer (multipleChoiceAnswers, numericAnswer, response or dateAnswer) or feedbackDeclined.", field=where)
    return row


def update_feedback_given_event(tk, ID, requestedBy=None, aboutWorker=None, feedbackComments=None, businessProcessParameters=None, feedbackPrivate=None, feedbackConfidential=None, descriptor=None, id=None):
    event = tk.get("feedback_events", _need(tk, "feedback_events", ID, "feedback event", "ID"), scoped=False)
    if not _is_me(tk, event.get("responder_id")):
        raise permission_denied("Only the worker who was asked for this feedback (the responder) can give it.", responder=event.get("responder_id"))
    if _norm(event.get("status")) != "requested":
        raise invalid_transition(f"This feedback is already {event.get('status')}; only requested feedback can still be given or changed.", status=event.get("status"))
    _same_record(tk, "feedback_events", id, event["event_id"], "id")
    for field, reference in (("requestedBy", requestedBy), ("aboutWorker", aboutWorker)):
        if reference is not None and _worker(tk, _id_of(reference), f"{field}.id") not in _same(tk, event.get("requester_id")):
            raise validation_error(f"{field} cannot be changed: this feedback was requested by, and is about, {_name(tk, event.get('requester_id'))}.", field=f"{field}.id")
    parameters = businessProcessParameters or {}
    questions = _feedback_questions(tk, event.get("feedback_type"))
    answers = [_feedback_answer(tk, event, questions, item, f"feedbackComments[{index}]") for index, item in enumerate(feedbackComments or [])]
    if len({answer["question_id"] for answer in answers}) != len(answers):
        raise validation_error("feedbackComments answers the same question twice.", field="feedbackComments")
    changes: dict[str, Any] = {}
    if feedbackPrivate is not None:
        changes["feedback_private"] = bool(feedbackPrivate)
    if feedbackConfidential is not None:
        changes["feedback_confidential"] = bool(feedbackConfidential)
    if not _blank(parameters.get("comment")):
        changes["business_process_comment"] = _text(parameters.get("comment"), "businessProcessParameters.comment", most=2000)
    if not answers and not changes:
        raise validation_error("Give at least one thing to change: feedbackComments, feedbackPrivate, feedbackConfidential or businessProcessParameters.comment.")
    for answer in answers:
        stored = _first(tk, "SELECT response_id FROM feedback_responses WHERE event_id = :e AND question_id = :q", e=event["event_id"], q=answer["question_id"])
        if stored:
            tk.update("feedback_responses", stored["response_id"], answer)
        else:
            tk.insert("feedback_responses", {"response_id": _wid(tk, "feedback_responses"), "event_id": event["event_id"], **answer})
    later = _norm(_id_of(parameters.get("action"))) in ("save", "save_for_later", "draft")
    done = {row["question_id"] for row in tk.db.query("SELECT question_id FROM feedback_responses WHERE event_id = :e", {"e": event["event_id"]})}
    if answers and not later and all(question["question_id"] in done for question in questions):
        now = _now(tk)
        texts = [row["text_response"] for row in tk.db.query("SELECT text_response FROM feedback_responses WHERE event_id = :e AND text_response IS NOT NULL ORDER BY rowid", {"e": event["event_id"]})]
        changes.update({"status": "Completed", "overall_status": "Completed", "responded_at": now, "feedback_given_date": now, "feedback_text": " ".join(texts) or event.get("feedback_text")})
    else:
        changes.setdefault("overall_status", "In Progress")
    tk.update("feedback_events", event["event_id"], changes)
    return _feedback_view(tk, tk.get("feedback_events", event["event_id"], scoped=False))


# ======================================================================================================
# Prism Analytics buckets
# ======================================================================================================
NEW_BUCKET_STATS = {"processsedFiles": 0, "wBucketSize": 0, "totalRowCount": 0, "errorRowCount": 0, "producedEncodedFilesSize": 0}  # spelled as the data spells it
LOCKED_BUCKET = ("completed", "success", "processing")


def _bucket_view(tk, row: dict, detail: Any = "full") -> dict[str, Any]:
    extra = _first(tk, "SELECT * FROM analytics_bucket_details WHERE bucket_id = :b", b=row["bucket_id"]) or {}
    view = {
        "id": row["bucket_id"],
        "name": row.get("bucket_name"),
        "displayName": extra.get("display_name") or row.get("bucket_name"),
        "referenceId": _code(tk, row["bucket_id"]),
        "description": row.get("description"),
        "state": {"id": f"Bucket_State={row.get('status')}", "descriptor": row.get("status")},
        "operation": {"id": row.get("operation_id"), "descriptor": row.get("operation_descriptor")} if not _blank(row.get("operation_id")) else None,
        "targetDataset": {"id": row.get("table_name"), "descriptor": row.get("dataset_name")},
        "owner": _uref(tk, row.get("owner_id")),
        "createdBy": _uref(tk, row.get("creator_id")),
        "createdMoment": _ts(row.get("created_at")),
        "updatedMoment": _ts(row.get("updated_at")),
    }
    if str(detail or "full") == "full":
        view.update({"documentation": extra.get("documentation"), "schema": _j(row.get("schema_data"), {"fields": []}), "stats": _j(row.get("stats_data"), {}), "files": _j(row.get("files_data"), [])})
    return view


def _bucket(tk, value: Any, field: str) -> dict[str, Any]:
    return tk.get("analytics_buckets", _need(tk, "analytics_buckets", value, "bucket", field), scoped=False)


def _bucket_schema(schema: Any) -> dict[str, Any]:
    fields = (schema or {}).get("fields") or []
    for kind, label in (("name", "name"), ("ordinal", "ordinal")):
        seen = [str(item.get(kind)).lower() for item in fields]
        if len(set(seen)) != len(seen):
            raise validation_error(f"schema.fields: every field needs its own {label}.", field="schema.fields")
    return schema


def _bucket_changes(tk, current: dict | None, name: Any, description: Any, state: Any, operation: Any, schema: Any, targetDataset: Any) -> dict[str, Any]:
    changes: dict[str, Any] = {}
    if name is not None:
        text = _text(name, "name", most=255, required=True)
        twin = _first(tk, "SELECT bucket_id FROM analytics_buckets WHERE lower(bucket_name) = lower(:n)", n=text)
        if twin and twin["bucket_id"] != (current or {}).get("bucket_id"):
            raise conflict(f"There already is a bucket named {text}.", field="name", id=twin["bucket_id"])
        changes["bucket_name"] = text
    if description is not None:
        changes["description"] = _text(description, "description", most=2000)
    if state is not None:
        wanted, now = _norm(state.get("descriptor") or state.get("id")), _norm((current or {}).get("status") or "New")
        if wanted != now:
            raise validation_error(f"A bucket is {'created' if current is None else 'kept'} in state {(current or {}).get('status') or 'New'}; the state only changes with complete_prism_bucket.", field="state")
    if operation is not None:
        label = _text(operation.get("descriptor"), "operation.descriptor", most=100, required=True)
        known = next((row for row in tk.db.query("SELECT DISTINCT operation_id, operation_descriptor FROM analytics_buckets WHERE operation_id IS NOT NULL") if _norm(label) in (_norm(row["operation_descriptor"]), _norm(row["operation_id"])) or (not _blank(operation.get("id")) and _norm(operation["id"]) == _norm(row["operation_id"]))), None)
        changes["operation_id"] = known["operation_id"] if known else (str(operation["id"]).strip() if not _blank(operation.get("id")) else "OP_" + _norm(label).upper())
        changes["operation_descriptor"] = known["operation_descriptor"] if known else label
    if schema is not None:
        changes["schema_data"] = _bucket_schema(schema)
    if targetDataset is not None:
        changes["table_name"] = _text(targetDataset.get("id"), "targetDataset.id", most=255, required=True)
        changes["dataset_name"] = _text(targetDataset.get("descriptor"), "targetDataset.descriptor", most=255, required=True)
    return changes


def _bucket_extra(tk, bucket_id: Any, displayName: Any, documentation: Any) -> None:
    if displayName is None and documentation is None:
        return
    values = {}
    if displayName is not None:
        values["display_name"] = _text(displayName, "displayName", most=255)
    if documentation is not None:
        values["documentation"] = _text(documentation, "documentation", most=4000)
    if _first(tk, "SELECT bucket_id FROM analytics_bucket_details WHERE bucket_id = :b", b=bucket_id):
        tk.update("analytics_bucket_details", bucket_id, values)
    else:
        tk.insert("analytics_bucket_details", {"bucket_id": bucket_id, **values})


def list_prism_buckets(tk, name=None, type="summary", limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM analytics_buckets ORDER BY bucket_name, bucket_id")
    if not _blank(name):
        rows = [row for row in rows if str(row.get("bucket_name") or "").lower() == str(name).strip().lower()]
    return _page([_bucket_view(tk, row, type or "summary") for row in rows], limit, offset)


def get_prism_bucket(tk, id, type="full"):
    return _bucket_view(tk, _bucket(tk, id, "id"), type or "full")


def create_prism_bucket(tk, id=None, name=None, displayName=None, description=None, documentation=None, state=None, operation=None, schema=None, targetDataset=None):
    if _blank(name):
        raise validation_error("name is required: a bucket cannot be created without a name.", field="name")
    new_id = None
    if not _blank(id):
        new_id = str(id).strip()
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,64}", new_id):
            raise validation_error("id may only have letters, digits, underscores and dashes (64 at most); leave it out to have one generated.", field="id", value=id)
        if tk.get("analytics_buckets", new_id, scoped=False) is not None:
            raise conflict(f"The id {new_id} is already in use.", field="id", id=new_id)
    values = _bucket_changes(tk, None, name, description, state, operation, schema, targetDataset)
    if "operation_id" not in values:
        usual = _first(tk, "SELECT operation_id, operation_descriptor FROM analytics_buckets WHERE operation_id IS NOT NULL GROUP BY 1, 2 ORDER BY COUNT(*) DESC, 1 LIMIT 1") or {}
        values.update({"operation_id": usual.get("operation_id") or "OP_INSERT", "operation_descriptor": usual.get("operation_descriptor") or "Insert Data"})
    values.setdefault("schema_data", {"fields": []})
    user = tk.principal_id()
    row = tk.insert("analytics_buckets", {"bucket_id": new_id or _wid(tk, "analytics_buckets"), "status": "New", "owner_id": user, "creator_id": user, "stats_data": NEW_BUCKET_STATS, "files_data": [], **values})
    _bucket_extra(tk, row["bucket_id"], displayName, documentation)
    return _bucket_view(tk, row)


def update_prism_bucket(tk, bucket_id, id=None, name=None, displayName=None, description=None, documentation=None, state=None, operation=None, schema=None, targetDataset=None):
    bucket = _bucket(tk, bucket_id, "bucket_id")
    _same_record(tk, "analytics_buckets", id, bucket["bucket_id"], "id")
    if _norm(bucket.get("status")) in LOCKED_BUCKET:
        raise invalid_transition(f"This bucket is {bucket.get('status')} and can no longer be changed.", status=bucket.get("status"))
    changes = _bucket_changes(tk, bucket, name, description, state, operation, schema, targetDataset)
    if not changes and displayName is None and documentation is None:
        raise validation_error("Give at least one thing to change: name, displayName, description, documentation, operation, schema or targetDataset.")
    if changes:
        tk.update("analytics_buckets", bucket["bucket_id"], changes)
    _bucket_extra(tk, bucket["bucket_id"], displayName, documentation)
    return _bucket_view(tk, tk.get("analytics_buckets", bucket["bucket_id"], scoped=False))


def complete_prism_bucket(tk, bucketId):
    bucket = _bucket(tk, bucketId, "bucketId")
    if _norm(bucket.get("status")) != "new":
        raise invalid_transition(f"This bucket is {bucket.get('status')}; only a bucket in state New can be completed.", status=bucket.get("status"))
    return _bucket_view(tk, tk.update("analytics_buckets", bucket["bucket_id"], {"status": "Completed"}))


# ======================================================================================================
# Helpers shared by the areas below
# ======================================================================================================
def _actor(tk, table: str | None = None, column: str = "worker_id") -> Any:
    """The acting user's worker ID (in the kind ``table.column`` holds), or None for a user without a worker record."""
    base = _user(tk).get("worker_id")
    if _blank(base):
        return None
    return _fit(tk, base, table, column) if table else base


def _inactive(tk, worker_id: Any) -> bool:
    """True when the person has left: any of their worker records is terminated."""
    marks, params = _in(_same(tk, worker_id))
    return any(_terminated(row) for row in tk.db.query(f"SELECT * FROM workers WHERE worker_id IN {marks}", params))


def _active_worker(tk, value: Any, field: str, table: str | None = None, column: str = "worker_id") -> Any:
    worker_id = _need(tk, "workers", value, "worker", field)
    if _inactive(tk, worker_id):
        raise validation_error(f"{_name(tk, worker_id)} is no longer an active worker.", field=field, worker=worker_id)
    return _fit(tk, worker_id, table, column) if table else worker_id


def _pick(tk, table: str, reference: Any, label: str, field: str) -> Any:
    """The key that a reference object ({"id": ...}) names; None when the object is not given."""
    if reference is None:
        return None
    return _need(tk, table, _id_of(reference), label, field)


def _named(tk, table: str, values: Any) -> set[Any]:
    """The keys of ``table`` that a list filter names (a value that names nothing adds nothing)."""
    return {key for key in (_resolve(tk, table, value) for value in values or []) if key is not None}


def _flag(value: Any) -> bool | None:
    return None if value is None else bool(value)


def _num(value: Any) -> float | None:
    """A stored amount, which some tables keep as text ("2.50"), as a number."""
    try:
        return None if _blank(value) else round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _worktag(tk, worktag_id: Any) -> dict[str, Any]:
    row = tk.get("worktags", worktag_id, scoped=False) or {}
    return {"id": worktag_id, "descriptor": row.get("worktag_name") or str(worktag_id), "worktagType": row.get("worktag_type")}


def _worktags(tk, table: str, column: str, key: Any) -> list[dict[str, Any]]:
    return [_worktag(tk, row["worktag_id"]) for row in tk.db.query(f'SELECT worktag_id FROM "{table}" WHERE "{column}" = :k ORDER BY worktag_id', {"k": key})]


def _address(tk, address_id: Any) -> dict[str, Any] | None:
    if _blank(address_id):
        return None
    row = tk.get("addresses", address_id, scoped=False) or {}
    parts = [row.get("address_line1"), row.get("city"), row.get("state")]
    return {"id": address_id, "descriptor": ", ".join(str(part) for part in parts if not _blank(part)) or str(address_id)}


def _file_view(row: dict, key: str = "attachment_id") -> dict[str, Any]:
    return {
        "id": row[key],
        "descriptor": row.get("file_name"),
        "fileName": row.get("file_name"),
        "fileLength": row.get("file_size"),
        "contentType": {"id": row.get("file_type"), "descriptor": row.get("file_type")} if not _blank(row.get("file_type")) else None,
        "uploadedOn": _ts(row.get("uploaded_at")),
    }


def _file_length(value: Any, field: str) -> int | None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
        raise validation_error(f"{field} must be a whole number of bytes, 0 or more.", field=field, value=value)
    return value


def _company_of(tk, worker_id: Any) -> Any:
    """The company a worker belongs to (None when the data does not say)."""
    if _blank(worker_id):
        return None
    marks, params = _in(_same(tk, worker_id))
    row = _first(tk, f"SELECT organization_id AS o FROM users WHERE worker_id IN {marks} AND organization_id IS NOT NULL ORDER BY user_id LIMIT 1", **params)
    if row is None:
        row = _first(tk, f"SELECT org_id AS o FROM worker_organizations WHERE worker_id IN {marks} ORDER BY active DESC, id LIMIT 1", **params)
    return row["o"] if row else None


# ======================================================================================================
# Procurement: purchase orders, requisition templates and requisitions
# ======================================================================================================
def _po_buyer(tk, po_id: Any) -> Any:
    """The buyer of a purchase order: the sourcing buyer of the requisition it was made from."""
    row = _first(
        tk,
        "SELECT d.sourcing_buyer_id AS b FROM requisitions r JOIN requisition_details d ON d.requisition_id = r.requisition_id "
        "WHERE r.converted_to_po_id = :p AND d.sourcing_buyer_id IS NOT NULL ORDER BY r.requisition_id LIMIT 1",
        p=po_id,
    )
    return row["b"] if row else None


def _po_view(tk, row: dict) -> dict[str, Any]:
    lines = []
    for line in tk.db.query("SELECT * FROM purchase_order_lines WHERE po_id = :p ORDER BY line_order, line_id", {"p": row["po_id"]}):
        detail = _first(tk, "SELECT * FROM purchase_order_line_details WHERE line_id = :l ORDER BY detail_id LIMIT 1", l=line["line_id"]) or {}
        lines.append(
            {
                "id": line["line_id"],
                "lineOrder": line.get("line_order"),
                "itemName": detail.get("item_name"),
                "itemDescription": line.get("item_description"),
                "quantity": line.get("quantity"),
                "unitCost": _money(line.get("unit_price")),
                "extendedAmount": _money(line.get("line_amount")),
                "spendCategory": _ref(tk, "spend_categories", detail.get("spend_category_id")),
                "unitOfMeasure": _ref(tk, "units_of_measure", detail.get("unit_of_measure_id")),
                "taxCode": _ref(tk, "tax_codes", detail.get("tax_code_id")),
                "taxApplicability": detail.get("tax_applicability"),
                "shipToLocation": _ref(tk, "locations", detail.get("location_id")),
                "deliveryType": detail.get("delivery_type"),
                "leadTimeDays": detail.get("lead_time_days"),
                "supplierItemIdentifier": detail.get("supplier_item_id"),
                "memo": detail.get("memo"),
                "worktags": _worktags(tk, "purchase_order_line_worktags", "line_id", line["line_id"]),
            }
        )
    source = _first(tk, "SELECT requisition_id, requisition_number FROM requisitions WHERE converted_to_po_id = :p ORDER BY requisition_id LIMIT 1", p=row["po_id"])
    return {
        "id": row["po_id"],
        "descriptor": row.get("po_number"),
        "referenceId": _code(tk, row["po_id"]),
        "poNumber": row.get("po_number"),
        "status": _val(row.get("status")),
        "documentDate": _d(row.get("order_date")),
        "expectedDeliveryDate": _d(row.get("expected_delivery_date")),
        "supplier": _ref(tk, "suppliers", row.get("supplier_id")),
        "company": _ref(tk, "organizations", _company_of(tk, row.get("requester_id"))),
        "submittedBy": _wref(tk, row.get("requester_id")),
        "buyer": _wref(tk, _po_buyer(tk, row["po_id"])),
        "totalAmount": _money(row.get("total_amount")),
        "currency": row.get("currency_code"),
        "taxAmount": _money(row.get("tax_amount")),
        "freightAmount": _money(row.get("freight_amount")),
        "otherCharges": _money(row.get("other_charges")),
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
        "receivedBy": _uref(tk, row.get("receiver_id")),
        "receivedOn": _ts(row.get("received_at")),
        "requisition": {"id": source["requisition_id"], "descriptor": source["requisition_number"]} if source else None,
        "lines": lines,
    }


def get_purchase_orders(tk, buyer=None, company=None, excludeCanceled=False, excludeClosed=False, fromDate=None, orderFromConnection=None, status=None, submittedBy=None, supplier=None, toDate=None, limit=None, offset=None):  # fmt: skip
    first, last = _strict_day(fromDate, "fromDate"), _strict_day(toDate, "toDate")
    _range(first, last, "fromDate", "toDate")
    rows = tk.db.query("SELECT * FROM purchase_orders ORDER BY order_date, po_number, po_id")
    if excludeCanceled:
        rows = [row for row in rows if _norm(row.get("status")) not in ("canceled", "cancelled")]
    if excludeClosed:
        rows = [row for row in rows if _norm(row.get("status")) != "closed"]
    if status:
        wanted = {_norm(value) for value in status}
        rows = [row for row in rows if _norm(row.get("status")) in wanted]
    if supplier:
        keys = _named(tk, "suppliers", supplier)
        rows = [row for row in rows if row.get("supplier_id") in keys]
    if orderFromConnection:
        sellers = {tk.get("order_from_connections", key, scoped=False).get("supplier_id") for key in _named(tk, "order_from_connections", orderFromConnection)}
        rows = [row for row in rows if row.get("supplier_id") in sellers]
    if submittedBy:
        people = _worker_filter(tk, submittedBy)
        rows = [row for row in rows if row.get("requester_id") in people]
    if buyer:
        people = _worker_filter(tk, buyer)
        rows = [row for row in rows if _po_buyer(tk, row["po_id"]) in people]
    if company:
        keys = _named(tk, "organizations", company)
        rows = [row for row in rows if _company_of(tk, row.get("requester_id")) in keys]
    if first:
        rows = [row for row in rows if (_d(row.get("order_date")) or "") >= first]
    if last:
        rows = [row for row in rows if not _blank(row.get("order_date")) and _d(row["order_date"]) <= last]
    return _page([_po_view(tk, row) for row in rows], limit, offset)


def get_purchase_order_by_id(tk, poId):
    return _po_view(tk, tk.get("purchase_orders", _need(tk, "purchase_orders", poId, "purchase order", "poId"), scoped=False))


def _template_view(tk, row: dict) -> dict[str, Any]:
    template_id = row["template_id"]
    kind = _first(tk, "SELECT type_id FROM template_type_assignments WHERE template_id = :t", t=template_id)
    currency = _first(tk, "SELECT currency_code FROM template_currencies WHERE template_id = :t ORDER BY is_default DESC LIMIT 1", t=template_id)
    goods, services = [], []
    for line in tk.db.query("SELECT * FROM requisition_template_goods_lines WHERE template_id = :t ORDER BY line_order, line_id", {"t": template_id}):
        detail = _first(tk, "SELECT * FROM template_goods_line_details WHERE line_id = :l", l=line["line_id"]) or {}
        goods.append(
            {
                "id": line["line_id"],
                "lineOrder": line.get("line_order"),
                "itemName": line.get("item_name"),
                "itemDescription": line.get("item_description"),
                "quantity": _num(line.get("quantity")),
                "unitCost": _num(line.get("unit_cost")),
                "extendedAmount": _num(line.get("extended_amount")),
                "spendCategory": _ref(tk, "spend_categories", line.get("spend_category_id")),
                "unitOfMeasure": _ref(tk, "units_of_measure", line.get("unit_of_measure_id")),
                "supplierItemIdentifier": line.get("supplier_item_identifier"),
                "memo": line.get("memo"),
                "supplier": _ref(tk, "suppliers", detail.get("supplier_id")),
                "shipToLocation": _ref(tk, "locations", detail.get("location_id")),
                "deliveryType": detail.get("delivery_type"),
                "taxCode": _ref(tk, "tax_codes", detail.get("tax_code_id")),
                "taxApplicability": detail.get("tax_applicability"),
                "leadTimeDays": detail.get("lead_time_days"),
                "fulfillmentSource": _ref(tk, "fulfillment_sources", detail.get("fulfillment_source_id")),
                "orderFromConnection": _ref(tk, "order_from_connections", detail.get("order_from_connection_id")),
                "worktags": _worktags(tk, "template_goods_line_worktags", "line_id", line["line_id"]),
            }
        )
    for line in tk.db.query("SELECT * FROM requisition_template_service_lines WHERE template_id = :t ORDER BY line_order, line_id", {"t": template_id}):
        detail = _first(tk, "SELECT * FROM template_service_line_details WHERE line_id = :l", l=line["line_id"]) or {}
        services.append(
            {
                "id": line["line_id"],
                "lineOrder": line.get("line_order"),
                "itemName": line.get("item_name"),
                "itemDescription": line.get("item_description"),
                "extendedAmount": _num(line.get("extended_amount")),
                "spendCategory": _ref(tk, "spend_categories", line.get("spend_category_id")),
                "startDate": _d(line.get("start_date")),
                "endDate": _d(line.get("end_date")),
                "memo": line.get("memo"),
                "supplier": _ref(tk, "suppliers", detail.get("supplier_id")),
                "shipToLocation": _ref(tk, "locations", detail.get("location_id")),
                "taxCode": _ref(tk, "tax_codes", detail.get("tax_code_id")),
                "taxApplicability": detail.get("tax_applicability"),
                "fulfillmentSource": _ref(tk, "fulfillment_sources", detail.get("fulfillment_source_id")),
                "orderFromConnection": _ref(tk, "order_from_connections", detail.get("order_from_connection_id")),
                "worktags": _worktags(tk, "template_service_line_worktags", "line_id", line["line_id"]),
            }
        )
    return {
        "id": template_id,
        "descriptor": row.get("template_name"),
        "referenceId": _code(tk, template_id),
        "name": row.get("template_name"),
        "description": row.get("description"),
        "templateType": _ref(tk, "template_types", (kind or {}).get("type_id")),
        "currency": (currency or {}).get("currency_code"),
        "createdBy": _uref(tk, row.get("creator_id")),
        "shipToLocations": [_ref(tk, "locations", item["location_id"]) for item in tk.db.query("SELECT location_id FROM template_locations WHERE template_id = :t ORDER BY location_id", {"t": template_id})],
        "worktags": _worktags(tk, "template_worktags", "template_id", template_id),
        "totalAmount": round(sum(line["extendedAmount"] or 0 for line in [*goods, *services]), 2),
        "goodsLines": goods,
        "serviceLines": services,
    }


def get_requisition_templates(tk, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM requisition_templates ORDER BY template_name, template_id")
    return _page([_template_view(tk, row) for row in rows], limit, offset, default=50)


def get_requisition_template_by_id(tk, templateId):
    key = _need(tk, "requisition_templates", templateId, "requisition template", "templateId")
    return _template_view(tk, tk.get("requisition_templates", key, scoped=False))


def _requisition_line_view(tk, line: dict) -> dict[str, Any]:
    detail = tk.get("requisition_line_details", line["line_id"], scoped=False) or {}
    lot = tk.get("lot_serial_info", detail["lot_serial_info_id"], scoped=False) if not _blank(detail.get("lot_serial_info_id")) else None
    return {
        "id": line["line_id"],
        "lineOrder": line.get("line_order"),
        "itemDescription": line.get("item_description"),
        "quantity": line.get("quantity"),
        "unitCost": _money(line.get("unit_price")),
        "extendedAmount": _money(line.get("line_amount")),
        "item": _ref(tk, "items", detail.get("item_id")),
        "supplier": _ref(tk, "suppliers", detail.get("supplier_id")),
        "spendCategory": _ref(tk, "spend_categories", detail.get("spend_category_id")),
        "unitOfMeasure": _ref(tk, "units_of_measure", detail.get("unit_of_measure_id")),
        "commodityCode": _ref(tk, "commodity_codes", detail.get("commodity_code_id")),
        "shipToAddress": _address(tk, detail.get("ship_to_address_id")),
        "shipToContact": _ref(tk, "contacts", detail.get("ship_to_contact_id")),
        "deliverToLocation": _ref(tk, "locations", detail.get("deliver_to_location_id")),
        "supplierContract": _ref(tk, "supplier_contracts", detail.get("supplier_contract_id")),
        "orderFromConnection": _ref(tk, "order_from_connections", detail.get("order_from_connection_id")),
        "supplierItemIdentifier": detail.get("supplier_item_identifier"),
        "memo": detail.get("memo"),
        "requestedDeliveryDate": _d(detail.get("requested_delivery_date")),
        "startDate": _d(detail.get("start_date")),
        "endDate": _d(detail.get("end_date")),
        "writeInGoods": bool(detail.get("write_in_goods")),
        "writeInService": bool(detail.get("write_in_service")),
        "noCharge": bool(detail.get("no_charge")),
        "rfqRequired": bool(detail.get("rfq_required")),
        "lotSerialInformation": {"id": lot["info_id"], "descriptor": lot.get("lot_number"), "lotNumber": lot.get("lot_number"), "serialNumber": lot.get("serial_number")} if lot else None,
        "warningCustomValidations": detail.get("warning_custom_validations"),
        "criticalCustomValidations": detail.get("critical_custom_validations"),
        "worktags": _worktags(tk, "requisition_line_worktags", "line_id", line["line_id"]),
    }


def _requisition_view(tk, row: dict) -> dict[str, Any]:
    key = row["requisition_id"]
    detail = tk.get("requisition_details", key, scoped=False) or {}
    event = _first(tk, "SELECT * FROM requisition_events WHERE requisition_id = :r ORDER BY submitted_at DESC, event_id LIMIT 1", r=key)
    return {
        "id": key,
        "descriptor": row.get("requisition_number"),
        "referenceId": _code(tk, key),
        "requisitionNumber": row.get("requisition_number"),
        "status": _val(row.get("status")),
        "documentDate": _d(row.get("created_at")),
        "requester": _wref(tk, row.get("requester_id")),
        "company": _ref(tk, "organizations", _company_of(tk, row.get("requester_id"))),
        "requisitionType": _ref(tk, "requisition_types", detail.get("requisition_type_id")),
        "reasonCode": _ref(tk, "reason_codes", detail.get("reason_code_id")),
        "totalAmount": _money(row.get("total_amount")),
        "currency": row.get("currency_code"),
        "highPriority": bool(detail.get("high_priority")),
        "comments": detail.get("comments"),
        "internalMemo": detail.get("internal_memo"),
        "deliverToLocation": _ref(tk, "locations", detail.get("deliver_to_location_id")),
        "shipToAddress": _address(tk, detail.get("ship_to_address_id")),
        "shipToContact": _ref(tk, "contacts", detail.get("ship_to_contact_id")),
        "sourcingBuyer": _wref(tk, detail.get("sourcing_buyer_id")),
        "externalSystem": _ref(tk, "external_systems", detail.get("external_system_id")),
        "externalSourceableId": detail.get("external_sourceable_id"),
        "submittedBy": _wref(tk, event.get("submitted_by")) if event else None,
        "submittedOn": _ts(event.get("submitted_at")) if event else None,
        "submitComment": event.get("comment") if event else None,
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
        "purchaseOrder": _ref(tk, "purchase_orders", row.get("converted_to_po_id")),
        "worktags": _worktags(tk, "requisition_worktags", "requisition_id", key),
        "lines": [_requisition_line_view(tk, line) for line in tk.db.query("SELECT * FROM requisition_lines WHERE requisition_id = :r ORDER BY line_order, line_id", {"r": key})],
        "attachments": [_file_view(item) for item in tk.db.query("SELECT * FROM requisition_attachments WHERE requisition_id = :r ORDER BY uploaded_at, attachment_id", {"r": key})],
    }


def _people_of_person(tk, value: Any) -> set[Any]:
    """Worker IDs of the person a ``person`` ID (or a worker ID) names."""
    text = str(value).strip()
    person = text.split("=", 1)[-1]
    if _has(tk, "reference_id_mappings"):
        row = _first(tk, "SELECT wid FROM reference_id_mappings WHERE entity_type IN ('person', 'person_item') AND (reference_code = :c OR substr(reference_code, instr(reference_code, '=') + 1) = :p)", c=text, p=person)
        person = row["wid"] if row else person
    found: set[Any] = set()
    for row in tk.db.query("SELECT worker_id FROM workers WHERE person_id = :p", {"p": person}):
        found.update(_same(tk, row["worker_id"]))
    return found | _worker_filter(tk, value)


def get_requisitions(tk, externalSourceableId=None, externalSystemId=None, fromDate=None, requester=None, requisitionType=None, submittedBy=None, submittedByPerson=None, submittedBySupplier=None, toDate=None, limit=None, offset=None):  # fmt: skip
    first, last = _strict_day(fromDate, "fromDate"), _strict_day(toDate, "toDate")
    _range(first, last, "fromDate", "toDate")
    rows = tk.db.query("SELECT * FROM requisitions ORDER BY created_at, requisition_number, requisition_id")
    details = {row["requisition_id"]: row for row in tk.db.query("SELECT * FROM requisition_details")}

    def detail(row: dict, column: str) -> Any:
        return (details.get(row["requisition_id"]) or {}).get(column)

    if not _blank(externalSourceableId):
        rows = [row for row in rows if str(detail(row, "external_sourceable_id") or "").lower() == str(externalSourceableId).strip().lower()]
    if not _blank(externalSystemId):
        system = _resolve(tk, "external_systems", externalSystemId)
        rows = [row for row in rows if system is not None and detail(row, "external_system_id") == system]
    if requisitionType:
        kinds = _named(tk, "requisition_types", requisitionType)
        rows = [row for row in rows if detail(row, "requisition_type_id") in kinds]
    if not _blank(requester):
        people = _worker_filter(tk, requester)
        rows = [row for row in rows if row.get("requester_id") in people]
    for value, people_of in ((submittedBy, _worker_filter), (submittedByPerson, _people_of_person)):
        if not _blank(value):  # a requisition is submitted by its requester; a Draft has not been submitted by anybody
            people = people_of(tk, value)
            rows = [row for row in rows if row.get("requester_id") in people and _norm(row.get("status")) != "draft"]
    if submittedBySupplier:  # every requisition in this data comes from a worker, none from a supplier
        rows = []
    if first:
        rows = [row for row in rows if (_d(row.get("created_at")) or "") >= first]
    if last:
        rows = [row for row in rows if not _blank(row.get("created_at")) and _d(row["created_at"]) <= last]
    return _page([_requisition_view(tk, row) for row in rows], limit, offset)


def _draft_requisition(tk, ID: Any, verb: str) -> dict[str, Any]:
    requisition = tk.get("requisitions", _need(tk, "requisitions", ID, "requisition", "ID"), scoped=False)
    if _norm(requisition.get("status")) != "draft":
        raise invalid_transition(f"This requisition is {requisition.get('status')}; only a Draft requisition can be {verb}.", status=requisition.get("status"))
    _may_act(tk, requisition.get("requester_id"), "change somebody else's requisition")
    return requisition


def _requisition_summary(tk, requisition_id: Any) -> dict[str, Any]:
    row = tk.get("requisitions", requisition_id, scoped=False)
    count = tk.db.scalar("SELECT COUNT(*) FROM requisition_lines WHERE requisition_id = :r", {"r": requisition_id})
    return {"id": requisition_id, "descriptor": row.get("requisition_number"), "status": _val(row.get("status")), "totalAmount": _money(row.get("total_amount")), "currency": row.get("currency_code"), "lineCount": count}


def create_requisition_attachment(tk, ID, contentType=None, fileLength=None, fileName=None, descriptor=None, href=None, id=None):
    requisition = _draft_requisition(tk, ID, "given attachments")
    new_id = _own_id(tk, "requisition_attachments", id)
    name = _text(fileName, "fileName", most=255, required=True)
    size = _file_length(fileLength, "fileLength")
    now = tk.ctx.now()
    row = tk.insert(
        "requisition_attachments",
        {
            "attachment_id": new_id or _wid(tk, "requisition_attachments", "REQ"),
            "requisition_id": requisition["requisition_id"],
            "file_name": name,
            "file_path": f"/requisitions/{now:%Y/%m}/{name}",
            "file_size": size,
            "file_type": _content_type(contentType, name),
            "uploaded_at": now.strftime(STAMP),
        },
    )
    return {**_file_view(row), "requisition": _requisition_summary(tk, requisition["requisition_id"])}


def _line_worktags(tk, worktags: Any, where: str) -> list[Any]:
    found: list[Any] = []
    for index, tag in enumerate(worktags or []):
        field = f"{where}worktags[{index}]"
        key = _resolve(tk, "worktags", tag.get("id")) if not _blank(tag.get("id")) else None
        if key is None and _blank(tag.get("id")) and not _blank(tag.get("descriptor")):
            kind = tag.get("worktagType") or {}
            matches = [
                row["worktag_id"]
                for row in tk.db.query("SELECT worktag_id, worktag_type FROM worktags WHERE lower(worktag_name) = lower(:n) ORDER BY worktag_id", {"n": str(tag["descriptor"]).strip()})
                if not kind or _norm(row["worktag_type"]) in (_norm(kind.get("id")), _norm(kind.get("descriptor")))
            ]
            key = matches[0] if len(matches) == 1 else None
        if key is None:
            raise not_found("worktag", tag.get("id") or tag.get("descriptor"), field=field)
        if key in found:
            raise validation_error(f"{field} repeats a worktag that is already on the line.", field=field)
        found.append(key)
    return found


def _add_requisition_line(tk, requisition: dict, line: dict, where: str) -> dict[str, Any]:
    get = line.get
    item = tk.get("items", _pick(tk, "items", get("item"), "item", f"{where}item.id"), scoped=False) if get("item") is not None else None
    goods, service = bool(get("writeInGoods")), bool(get("writeInService"))
    if goods and service:
        raise validation_error(f"{where}writeInGoods and {where}writeInService cannot both be true.", field=f"{where}writeInService")
    if item and (goods or service):
        raise validation_error("A write-in line has no purchase item: leave item out, or leave writeInGoods and writeInService out.", field=f"{where}item")
    description = _text(get("itemDescription"), f"{where}itemDescription", most=500) or (item or {}).get("item_description") or (item or {}).get("item_name")
    if not description:
        raise validation_error("A requisition line needs an item or an itemDescription.", field=f"{where}itemDescription")
    quantity = _number(get("quantity"), f"{where}quantity", above=0)
    unit = _number(get("unitCost"), f"{where}unitCost", least=0)
    extended = _number(get("extendedAmount"), f"{where}extendedAmount", least=0)
    _number(get("itemRanking"), f"{where}itemRanking", least=0)
    free = bool(get("noCharge"))
    if free:
        if (unit or 0) > 0 or (extended or 0) > 0:
            raise validation_error("A no-charge line cannot have a unitCost or an extendedAmount above 0.", field=f"{where}noCharge")
        unit, extended = 0.0, 0.0
    quantity = 1.0 if quantity is None else quantity
    if unit is None and extended is None and item is not None and item.get("unit_cost") is not None:
        unit = float(item["unit_cost"])
    if unit is None and extended is None:
        raise validation_error("A requisition line needs a unitCost or an extendedAmount (or an item that has a catalogue price).", field=f"{where}unitCost")
    if unit is None:
        unit = round(extended / quantity, 4)
    if extended is None:
        extended = round(quantity * unit, 2)
    elif abs(extended - quantity * unit) > 0.011:
        raise validation_error(
            f"{where}extendedAmount ({extended:g}) is not quantity x unitCost ({quantity:g} x {unit:g} = {quantity * unit:g}).", field=f"{where}extendedAmount"
        )
    start, end = _day(get("startDate"), f"{where}startDate"), _day(get("endDate"), f"{where}endDate")
    _range(start, end, f"{where}startDate", f"{where}endDate")
    address = _pick(tk, "addresses", get("shipToAddress"), "address", f"{where}shipToAddress.id")
    address_too = _pick(tk, "addresses", get("shipToAddressReference"), "address", f"{where}shipToAddressReference.id")
    if address and address_too and address != address_too:
        raise validation_error(f"{where}shipToAddress and {where}shipToAddressReference name different addresses.", field=f"{where}shipToAddressReference.id")
    supplier = _pick(tk, "suppliers", get("supplier"), "supplier", f"{where}supplier.id")
    if item and supplier and not _blank(item.get("supplier_id")) and item["supplier_id"] != supplier:
        seller = _ref(tk, "suppliers", item["supplier_id"])["descriptor"]
        raise validation_error(f"The item '{item.get('item_name')}' is supplied by {seller}, not by the supplier given.", field=f"{where}supplier.id")
    supplier = supplier or (item or {}).get("supplier_id")
    connection = _pick(tk, "order_from_connections", get("orderFromConnection"), "order-from connection", f"{where}orderFromConnection.id")
    contract = _pick(tk, "supplier_contracts", get("supplierContract"), "supplier contract", f"{where}supplierContract.id")
    for table, key, field in (("order_from_connections", connection, "orderFromConnection"), ("supplier_contracts", contract, "supplierContract")):
        if key is None:
            continue
        owner = tk.get(table, key, scoped=False).get("supplier_id")
        if supplier and owner and owner != supplier:
            raise validation_error(f"{where}{field} belongs to another supplier than the line's supplier.", field=f"{where}{field}.id")
        supplier = supplier or owner
    if supplier and (tk.get("suppliers", supplier, scoped=False) or {}).get("is_active") in (0, False):
        raise validation_error(f"The supplier {_ref(tk, 'suppliers', supplier)['descriptor']} is inactive and cannot be ordered from.", field=f"{where}supplier.id", supplier=supplier)
    _pick(tk, "organizations", get("lineCompany"), "company", f"{where}lineCompany.id")
    tags = _line_worktags(tk, get("worktags"), where)
    key = requisition["requisition_id"]
    line_id = _wid(tk, "requisition_lines", "REQ")
    order = int(tk.db.scalar("SELECT COALESCE(MAX(line_order), 0) FROM requisition_lines WHERE requisition_id = :r", {"r": key}) or 0) + 1
    stored = tk.insert(
        "requisition_lines",
        {"line_id": line_id, "requisition_id": key, "item_description": description, "quantity": int(quantity) if float(quantity).is_integer() else quantity, "unit_price": unit, "line_amount": extended, "line_order": order},
    )
    tk.insert(
        "requisition_line_details",
        {
            "line_id": line_id,
            "item_id": (item or {}).get("item_id"),
            "supplier_id": supplier,
            "spend_category_id": _pick(tk, "spend_categories", get("spendCategory"), "spend category", f"{where}spendCategory.id"),
            "unit_of_measure_id": _pick(tk, "units_of_measure", get("unitOfMeasure"), "unit of measure", f"{where}unitOfMeasure.id") or (item or {}).get("unit_of_measure_id"),
            "commodity_code_id": _pick(tk, "commodity_codes", get("commodityCode"), "commodity code", f"{where}commodityCode.id"),
            "ship_to_address_id": address or address_too,
            "ship_to_contact_id": _pick(tk, "contacts", get("shipToContact"), "contact", f"{where}shipToContact.id"),
            "deliver_to_location_id": _pick(tk, "locations", get("deliverToLocation"), "location", f"{where}deliverToLocation.id"),
            "supplier_contract_id": contract,
            "order_from_connection_id": connection,
            "supplier_item_identifier": _text(get("supplierItemIdentifier"), f"{where}supplierItemIdentifier", most=100),
            "memo": _text(get("memo"), f"{where}memo", most=2000),
            "requested_delivery_date": _midnight(_day(get("requestedDeliveryDate"), f"{where}requestedDeliveryDate")),
            "start_date": _midnight(start),
            "end_date": _midnight(end),
            "catalog_item": 1 if item and item.get("is_catalog_item") else 0,
            "web_item": 1 if item and item.get("is_web_item") else 0,
            "write_in_goods": goods,
            "write_in_service": service,
            "no_charge": free,
            "rfq_required": bool(get("rfqRequired")),
            "service_requisition_line": 1 if service else 0,
            "item_url": (item or {}).get("item_url"),
            "web_item_image_url": (item or {}).get("image_url"),
            "lot_serial_info_id": _pick(tk, "lot_serial_info", get("lotSerialInformation"), "lot or serial number", f"{where}lotSerialInformation.id"),
            "warning_custom_validations": _text(get("warningCustomValidations"), f"{where}warningCustomValidations", most=2000),
            "critical_custom_validations": _text(get("criticalCustomValidations"), f"{where}criticalCustomValidations", most=2000),
        },
    )
    now = _now(tk)
    for tag in tags:
        tk.db.insert("requisition_line_worktags", {"line_id": line_id, "worktag_id": tag, "created_at": now, "updated_at": now})
    return stored


def create_requisition_lines(tk, ID, bulk=False, data=None, **fields):
    requisition = _draft_requisition(tk, ID, "given new lines")
    single = {name: value for name, value in fields.items() if value is not None}
    if bulk:
        if not data:
            raise validation_error("data is required when bulk is true: list the lines to create (20 at most).", field="data")
        if len(data) > 20:
            raise validation_error("data can hold 20 lines at most.", field="data", count=len(data))
        if single:
            raise validation_error("With bulk=true the lines go into data; do not give line fields next to it.", field=sorted(single)[0])
        specs = [(f"data[{index}].", item or {}) for index, item in enumerate(data)]
    else:
        if data:
            raise validation_error("Set bulk=true to create the lines listed in data.", field="bulk")
        specs = [("", single)]
    created = [_add_requisition_line(tk, requisition, item, where) for where, item in specs]
    key = requisition["requisition_id"]
    total = tk.db.scalar("SELECT COALESCE(SUM(line_amount), 0) FROM requisition_lines WHERE requisition_id = :r", {"r": key})
    tk.update("requisitions", key, {"total_amount": round(float(total or 0), 2)})
    views = [_requisition_line_view(tk, line) for line in created]
    summary = _requisition_summary(tk, key)
    return {"total": len(views), "data": views, "requisition": summary} if bulk else {**views[0], "requisition": summary}


def submit_requisition_event(tk, ID, autoComplete=None, comment=None, descriptor=None, id=None):
    requisition = _draft_requisition(tk, ID, "submitted")
    key = requisition["requisition_id"]
    _same_record(tk, "requisitions", id, key, "id")
    if not tk.db.scalar("SELECT COUNT(*) FROM requisition_lines WHERE requisition_id = :r", {"r": key}):
        raise validation_error("A requisition needs at least one line before it can be submitted.", field="ID")
    event = tk.insert(
        "requisition_events",
        {
            "event_id": _wid(tk, "requisition_events"),
            "requisition_id": key,
            "event_type": "Submit",
            "comment": _text(comment, "comment", most=2000),
            "auto_complete": _flag(autoComplete),
            "submitted_by": _actor(tk, "requisitions", "requester_id") or requisition.get("requester_id"),
            "submitted_at": _now(tk),
        },
    )
    tk.update("requisitions", key, {"status": "Submitted"})
    return {
        "id": event["event_id"],
        "descriptor": f"Requisition Event: {requisition.get('requisition_number')}",
        "status": _val("Submitted"),
        "comment": event.get("comment"),
        "autoComplete": _flag(event.get("auto_complete")),
        "submittedBy": _wref(tk, event.get("submitted_by")),
        "submittedOn": _ts(event.get("submitted_at")),
        "requisition": _requisition_view(tk, tk.get("requisitions", key, scoped=False)),
    }


# ======================================================================================================
# Mentorships
# ======================================================================================================
TYPE_TAIL = re.compile(r"_[0-9a-f]{32}$")


def _mentor_types(tk) -> dict[str, str]:
    """The mentor types this database knows: plain code -> stored ID (``tech`` -> ``TECH_da65...``)."""
    rows = tk.db.query("SELECT DISTINCT mentor_type_id AS t FROM mentorships WHERE mentor_type_id IS NOT NULL ORDER BY 1")
    return {_norm(TYPE_TAIL.sub("", str(row["t"]))): str(row["t"]) for row in rows}


def _mentor_type(tk, value: Any, field: str) -> str:
    types = _mentor_types(tk)
    text = str(value or "").strip()
    stored = text if text in types.values() else types.get(_norm(text))
    if stored is None:
        raise not_found("mentor type", value, field=field, known=sorted(types.values()))
    return stored


def _mentorship_view(tk, row: dict) -> dict[str, Any]:
    closure = _first(tk, "SELECT * FROM mentorship_closures WHERE mentorship_id = :m", m=row["mentorship_id"])
    kind, status = row.get("mentor_type_id"), _norm(row.get("status"))
    return {
        "id": row["mentorship_id"],
        "descriptor": f"{_name(tk, row.get('mentor_id'))} mentoring {_name(tk, row.get('mentee_id'))}",
        "referenceId": _code(tk, row["mentorship_id"]),
        "mentor": _wref(tk, row.get("mentor_id")),
        "mentee": _wref(tk, row.get("mentee_id")),
        "mentorType": {"id": kind, "descriptor": _words(TYPE_TAIL.sub("", str(kind))).title()} if not _blank(kind) else None,
        "status": _val(row.get("status")),
        "inProgress": status == "active",
        "closed": status == "closed",
        "startDate": _ts(row.get("start_date")),
        "endDate": _ts(row.get("end_date")),
        "purpose": row.get("description"),
        "comment": row.get("comment"),
        "event": {"id": row.get("event_id")} if not _blank(row.get("event_id")) else None,
        "closeMentorshipReason": {"id": closure["close_reason_id"], "descriptor": closure.get("close_reason_descriptor")} if closure else None,
        "closedOn": _ts(closure.get("closed_at")) if closure else None,
    }


def _mentorship(tk, mentorship_id: Any) -> dict[str, Any]:
    return tk.get("mentorships", _need(tk, "mentorships", mentorship_id, "mentorship", "mentorship_id"), scoped=False)


def _new_mentorship(tk, mentor: Any, mentee: Any, kind: str, startDate: Any, endDate: Any, purpose: Any, comment: Any) -> dict[str, Any]:
    start, end = _moment(startDate, "startDate"), _moment(endDate, "endDate")
    if start is None:
        raise validation_error("startDate is required.", field="startDate")
    if end is not None and end <= start:
        raise validation_error("endDate must be after startDate.", field="endDate")
    if set(_same(tk, mentor)) & set(_same(tk, mentee)):
        raise validation_error("Mentor and mentee are the same person; a worker cannot mentor themself.", field="mentorId")
    mentors, mentor_params = _in(_same(tk, mentor), "a")
    mentees, mentee_params = _in(_same(tk, mentee), "b")
    twin = _first(tk, f"SELECT mentorship_id, status FROM mentorships WHERE mentor_id IN {mentors} AND mentee_id IN {mentees} AND lower(status) != 'closed'", **mentor_params, **mentee_params)
    if twin:
        raise conflict(f"{_name(tk, mentor)} already mentors {_name(tk, mentee)} in a mentorship that is {twin['status']}.", id=twin["mentorship_id"])
    highest = 0
    for row in tk.db.query("SELECT event_id FROM mentorships WHERE event_id IS NOT NULL"):
        match = re.fullmatch(r"MENTOR_EVENT_(\d+)", str(row["event_id"]))
        highest = max(highest, int(match.group(1)) if match else 0)
    row = tk.insert(
        "mentorships",
        {
            "mentorship_id": _wid(tk, "mentorships"),
            "mentor_id": _fit(tk, mentor, "mentorships", "mentor_id"),
            "mentee_id": _fit(tk, mentee, "mentorships", "mentee_id"),
            "status": "Pending",
            "start_date": start.strftime(STAMP),
            "end_date": end.strftime(STAMP) if end else None,
            "description": _text(purpose, "purpose", most=2000),
            "comment": _text(comment, "comment", most=2000),
            "mentor_type_id": kind,
            "event_id": f"MENTOR_EVENT_{highest + 1:03d}",
        },
    )
    return _mentorship_view(tk, row)


def create_mentorship_for_me(tk, startDate, mentorId, mentorTypeId, endDate=None, purpose=None, comment=None, workerId=None):
    if _blank(workerId):
        mentee = _me(tk)
        if _inactive(tk, mentee):
            raise validation_error(f"{_name(tk, mentee)} is no longer an active worker.", field="workerId", worker=mentee)
    else:
        mentee = _active_worker(tk, workerId, "workerId")
        _may_act(tk, mentee, "ask for a mentor on behalf of another worker")
    mentor = _active_worker(tk, mentorId, "mentorId")
    return _new_mentorship(tk, mentor, mentee, _mentor_type(tk, mentorTypeId, "mentorTypeId"), startDate, endDate, purpose, comment)


def create_mentorship_for_worker(tk, startDate, mentorId, mentorTypeId, menteeId, endDate=None, purpose=None, comment=None):
    mentor, mentee = _active_worker(tk, mentorId, "mentorId"), _active_worker(tk, menteeId, "menteeId")
    if not _privileged(tk) and not _is_me(tk, mentor) and not _is_me(tk, mentee):
        raise permission_denied("Only an administrator, an HR manager, the mentor or the mentee can set up this mentorship.")
    return _new_mentorship(tk, mentor, mentee, _mentor_type(tk, mentorTypeId, "mentorTypeId"), startDate, endDate, purpose, comment)


def list_mentorships(tk, closeMentorshipReason=None, closed=None, inProgress=None, limit=None, mentee=None, mentor=None, mentorType=None, offset=None):
    rows = tk.db.query("SELECT * FROM mentorships ORDER BY start_date, mentorship_id")
    if closed is not None:
        rows = [row for row in rows if (_norm(row.get("status")) == "closed") == bool(closed)]
    if inProgress is not None:
        rows = [row for row in rows if (_norm(row.get("status")) == "active") == bool(inProgress)]
    if mentor:
        people = _worker_filter(tk, mentor)
        rows = [row for row in rows if row.get("mentor_id") in people]
    if mentee:
        people = _worker_filter(tk, mentee)
        rows = [row for row in rows if row.get("mentee_id") in people]
    if mentorType:
        types = _mentor_types(tk)
        wanted = {str(value).strip() if str(value).strip() in types.values() else types.get(_norm(value)) for value in mentorType}
        rows = [row for row in rows if row.get("mentor_type_id") in wanted]
    if closeMentorshipReason:
        wanted = {_norm(value) for value in closeMentorshipReason}
        reasons = {row["mentorship_id"]: _norm(row["close_reason_id"]) for row in tk.db.query("SELECT mentorship_id, close_reason_id FROM mentorship_closures")}
        rows = [row for row in rows if reasons.get(row["mentorship_id"]) in wanted]
    return _page([_mentorship_view(tk, row) for row in rows], limit, offset)


def get_mentorship_by_id(tk, mentorship_id):
    return _mentorship_view(tk, _mentorship(tk, mentorship_id))


def close_mentorship(tk, mentorship_id, startDate, closeMentorshipReasonId, endDate, comment=None):
    row = _mentorship(tk, mentorship_id)
    if _norm(row.get("status")) == "closed":
        raise invalid_transition("This mentorship is already Closed.", status=row.get("status"))
    if not _privileged(tk) and not _is_me(tk, row.get("mentor_id")) and not _is_me(tk, row.get("mentee_id")):
        raise permission_denied("Only the mentor, the mentee, an administrator or an HR manager can close this mentorship.")
    start, end = _moment(startDate, "startDate"), _moment(endDate, "endDate")
    if start is None or end is None:
        raise validation_error("startDate and endDate are required.", field="startDate" if start is None else "endDate")
    if end < start:
        raise validation_error("endDate cannot be before startDate.", field="endDate")
    reason = str(closeMentorshipReasonId or "").strip()
    if not re.fullmatch(r"\S{1,100}", reason):
        raise validation_error("closeMentorshipReasonId must be an ID without spaces, for example closeMentorshipReason=GOALS_ACHIEVED.", field="closeMentorshipReasonId")
    changes: dict[str, Any] = {"status": "Closed", "start_date": start.strftime(STAMP), "end_date": end.strftime(STAMP)}
    note = _text(comment, "comment", most=2000)
    if note:
        changes["comment"] = note
    tk.update("mentorships", row["mentorship_id"], changes)
    tk.insert(
        "mentorship_closures",
        {
            "mentorship_id": row["mentorship_id"],
            "close_reason_id": reason,
            "close_reason_descriptor": _words(reason.split("=", 1)[-1]).title(),
            "comment": note,
            "closed_by": _actor(tk, "mentorships", "mentor_id"),
            "closed_at": _now(tk),
        },
    )
    return _mentorship_view(tk, tk.get("mentorships", row["mentorship_id"], scoped=False))


# ======================================================================================================
# Projects: time transactions, plan phases, plan tasks and new projects
# ======================================================================================================
CLOSED_PROJECT = ("completed", "cancelled", "canceled", "closed")


def _open_project(tk, project_id: Any) -> dict[str, Any]:
    project = tk.get("projects", project_id, scoped=False)
    if _norm(project.get("project_status")) in CLOSED_PROJECT:
        raise invalid_transition(
            f"The project '{project.get('project_name')}' is {project.get('project_status')}; nothing can be added to it any more.", project_status=project.get("project_status")
        )
    return project


def _may_plan(tk, project: dict) -> None:
    if not _privileged(tk) and not _is_me(tk, project.get("project_manager_id")):
        raise permission_denied("Only the project's manager, an administrator or an HR manager can change this project.")


def _time_transaction_view(tk, row: dict) -> dict[str, Any]:
    project = tk.get("projects", row["project_id"], scoped=False) or {}
    hours = row.get("hours_worked")
    return {
        "id": row["transaction_id"],
        "descriptor": f"{hours if hours is None else format(hours, 'g')} h on {project.get('project_name')} by {_name(tk, row.get('worker_id'))} ({_d(row.get('transaction_date'))})",
        "referenceId": _code(tk, row["transaction_id"]),
        "project": _ref(tk, "projects", row.get("project_id")),
        "worker": _wref(tk, row.get("worker_id")),
        "task": _ref(tk, "project_tasks", row.get("task_id")),
        "projectRole": _ref(tk, "project_roles", row.get("project_role_id")),
        "billingStatus": _ref(tk, "billing_statuses", row.get("billing_status_id")),
        "hours": hours,
        "transactionDate": _d(row.get("transaction_date")),
        "memo": row.get("description"),
        "includeCost": bool(row.get("include_cost")),
        "standardCostRate": row.get("standard_cost_rate"),
        "rateToBill": row.get("rate_to_bill"),
    }


def get_ad_hoc_project_time_transactions(tk, projectOrProjectHierarchy=None, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM project_time_transactions ORDER BY transaction_date, transaction_id")
    if not _blank(projectOrProjectHierarchy):
        project = _resolve(tk, "projects", projectOrProjectHierarchy)
        hierarchy = _resolve(tk, "organizations", projectOrProjectHierarchy)  # a project hierarchy is the organization a project belongs to
        projects = {project} if project is not None else {row["project_id"] for row in tk.db.query("SELECT project_id FROM projects WHERE organization_id = :o", {"o": hierarchy})}
        rows = [row for row in rows if row.get("project_id") in projects]
    return _page([_time_transaction_view(tk, row) for row in rows], limit, offset)


def get_ad_hoc_project_time_transaction_by_id(tk, transactionId):
    key = _need(tk, "project_time_transactions", transactionId, "project time transaction", "transactionId")
    return _time_transaction_view(tk, tk.get("project_time_transactions", key, scoped=False))


def create_ad_hoc_project_time_transaction(tk, project, projectRole, billingStatus, worker, hours, transactionDate, task=None, memo=None, includeCost=None, standardCostRate=None, rateToBill=None):  # fmt: skip
    plan = _open_project(tk, _pick(tk, "projects", project, "project", "project.id"))
    role = tk.get("project_roles", _pick(tk, "project_roles", projectRole, "project role", "projectRole.id"), scoped=False)
    billing = tk.get("billing_statuses", _pick(tk, "billing_statuses", billingStatus, "billing status", "billingStatus.id"), scoped=False)
    for label, row, field in (("project role", role, "projectRole.id"), ("billing status", billing, "billingStatus.id")):
        if row.get("is_active") in (0, False):
            raise validation_error(f"That {label} is inactive.", field=field)
    person = _active_worker(tk, _id_of(worker), "worker.id", "project_time_transactions")
    spent = None if isinstance(hours, bool) else _number(hours, "hours", above=0, most=24)
    if spent is None:
        raise validation_error("hours is required: a number above 0 and at most 24.", field="hours", value=hours)
    day = _strict_day(transactionDate, "transactionDate", required=True)
    if day > tk.today():
        raise validation_error(f"transactionDate cannot be in the future (today is {tk.today()}).", field="transactionDate", value=transactionDate)
    job = _pick(tk, "project_tasks", task, "project task", "task.id")
    if job is not None and tk.get("project_tasks", job, scoped=False).get("project_id") != plan["project_id"]:
        raise validation_error("That task belongs to another project.", field="task.id")
    if not _privileged(tk) and not _is_me(tk, plan.get("project_manager_id")) and not _is_me(tk, person):
        raise permission_denied("Only the worker concerned, the project's manager, an administrator or an HR manager can enter this time.")
    row = tk.insert(
        "project_time_transactions",
        {
            "transaction_id": _wid(tk, "project_time_transactions"),
            "project_id": plan["project_id"],
            "worker_id": person,
            "task_id": job,
            "transaction_date": _midnight(day),
            "hours_worked": spent,
            "description": _text(memo, "memo", most=2000),
            "project_role_id": role["role_id"],
            "billing_status_id": billing["status_id"],
            "standard_cost_rate": _number(standardCostRate, "standardCostRate", least=0),
            "rate_to_bill": _number(rateToBill, "rateToBill", least=0),
            "include_cost": bool(includeCost),
        },
    )
    return _time_transaction_view(tk, row)


def _task_view(tk, row: dict) -> dict[str, Any]:
    extra = _first(tk, "SELECT * FROM project_plan_task_details WHERE task_id = :t", t=row["task_id"])
    more = extra or {}
    return {
        "id": row["task_id"],
        "descriptor": row.get("task_name"),
        "referenceId": _code(tk, row["task_id"]),
        "project": _ref(tk, "projects", row.get("project_id")),
        "phase": _ref(tk, "project_phases", row.get("phase_id")),
        "order": more.get("task_order"),
        "status": _val(row.get("status")),
        "assignedTo": _wref(tk, row.get("assigned_to")),
        "startDate": _d(more.get("start_date")),
        "endDate": _d(more.get("end_date") or row.get("due_date")),
        "percentComplete": more.get("percent_complete"),
        "utilization": _flag(more.get("utilization")),
        "billableTask": _flag(more.get("billable_task")),
        "milestone": _flag(more.get("milestone")),
        "fromQuoteTask": _flag(more.get("from_quote_task")),
        "memo": more.get("memo") if extra else row.get("description"),
    }


def _phase_view(tk, row: dict) -> dict[str, Any]:
    extra = _first(tk, "SELECT * FROM project_plan_phase_details WHERE phase_id = :p", p=row["phase_id"]) or {}
    return {
        "id": row["phase_id"],
        "descriptor": row.get("phase_name"),
        "referenceId": _code(tk, row["phase_id"]),
        "project": _ref(tk, "projects", row.get("project_id")),
        "phase": {"id": row["phase_id"], "descriptor": row.get("phase_name")},
        "order": row.get("phase_order"),
        "status": _val(row.get("status")),
        "startDate": _d(row.get("start_date")),
        "endDate": _d(row.get("end_date")),
        "parentPhase": _ref(tk, "project_phases", extra.get("parent_phase_id")),
        "topLevelPhase": _blank(extra.get("parent_phase_id")),
        "fromQuotePhase": _flag(extra.get("from_quote_phase")),
        "tasks": [_task_view(tk, task) for task in tk.db.query("SELECT * FROM project_tasks WHERE phase_id = :p ORDER BY due_date, task_id", {"p": row["phase_id"]})],
    }


def get_project_plan_phases(tk, filterBy=None, filterCondition=None, parent=None, project=None, topLevelPhase=None, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM project_phases ORDER BY project_id, phase_order, phase_id")
    parents = {row["phase_id"]: row["parent_phase_id"] for row in tk.db.query("SELECT phase_id, parent_phase_id FROM project_plan_phase_details WHERE parent_phase_id IS NOT NULL")}
    if not _blank(project):
        key = _resolve(tk, "projects", project)
        rows = [row for row in rows if key is not None and row.get("project_id") == key]
    if not _blank(parent):
        key = _resolve(tk, "project_phases", parent)
        rows = [row for row in rows if key is not None and parents.get(row["phase_id"]) == key]
    if topLevelPhase is not None:
        rows = [row for row in rows if (row["phase_id"] not in parents) == bool(topLevelPhase)]
    if filterBy:
        how = _norm(filterCondition or "include")
        if how not in ("include", "exclude"):
            raise validation_error("filterCondition must be include or exclude.", field="filterCondition", value=filterCondition)
        named = _named(tk, "project_phases", filterBy)
        named |= {tk.get("project_tasks", key, scoped=False).get("phase_id") for key in _named(tk, "project_tasks", filterBy)}
        rows = [row for row in rows if (row["phase_id"] in named) == (how == "include")]
    return _page([_phase_view(tk, row) for row in rows], limit, offset)


def _order(value: Any, taken: dict[Any, Any], least: int = 0) -> int:
    """The place of a new phase or task: the number given (when it is free) or the next one."""
    if _blank(value):
        return max([int(number) for number in taken if number is not None] + [least]) + 1
    number = _whole(value, "order")
    if number in taken:
        raise conflict(f"Order {number} is already used by '{taken[number]}'.", field="order", order=number)
    return number


def create_project_plan_phase(tk, project, phase, fromQuotePhase=None, parentPhase=None, order=None, descriptor=None, id=None):
    if not _blank(id) or not _blank((phase or {}).get("id")):
        raise validation_error("The phase ID is generated automatically; leave id and phase.id out.", field="id" if not _blank(id) else "phase.id")
    plan = _open_project(tk, _pick(tk, "projects", project, "project", "project.id"))
    _may_plan(tk, plan)
    name = _text((phase or {}).get("descriptor"), "phase.descriptor", most=255) or _text(descriptor, "descriptor", most=255)
    if not name:
        raise validation_error("phase.descriptor is required: it is the name of the new phase.", field="phase.descriptor")
    twin = _first(tk, "SELECT phase_id FROM project_phases WHERE project_id = :p AND lower(phase_name) = lower(:n)", p=plan["project_id"], n=name)
    if twin:
        raise conflict(f"The project '{plan.get('project_name')}' already has a phase named '{name}'.", field="phase.descriptor", id=twin["phase_id"])
    above = _pick(tk, "project_phases", parentPhase, "project plan phase", "parentPhase.id")
    if above is not None and tk.get("project_phases", above, scoped=False).get("project_id") != plan["project_id"]:
        raise validation_error("The parent phase belongs to another project.", field="parentPhase.id")
    number = _order(order, {item["phase_order"]: item["phase_name"] for item in tk.db.query("SELECT phase_order, phase_name FROM project_phases WHERE project_id = :p", {"p": plan["project_id"]})})
    row = tk.insert("project_phases", {"phase_id": _wid(tk, "project_phases"), "project_id": plan["project_id"], "phase_name": name, "phase_order": number, "status": "Not_Started"})
    tk.insert("project_plan_phase_details", {"phase_id": row["phase_id"], "parent_phase_id": above, "from_quote_phase": _flag(fromQuotePhase)})
    return _phase_view(tk, row)


def create_project_plan_task(tk, phase, order=None, startDate=None, endDate=None, utilization=None, percentComplete=None, billableTask=None, milestone=None, customTaskName=None, fromQuoteTask=None, memo=None, descriptor=None, id=None):  # fmt: skip
    if not _blank(id):
        raise validation_error("The task ID is generated automatically; leave id out.", field="id")
    stage = tk.get("project_phases", _pick(tk, "project_phases", phase, "project plan phase", "phase.id"), scoped=False)
    plan = _open_project(tk, stage["project_id"])
    _may_plan(tk, plan)
    name = _text(customTaskName, "customTaskName", most=255) or _text(descriptor, "descriptor", most=255)
    if not name:
        raise validation_error("customTaskName is required: it is the name of the new task.", field="customTaskName")
    twin = _first(tk, "SELECT task_id FROM project_tasks WHERE phase_id = :p AND lower(task_name) = lower(:n)", p=stage["phase_id"], n=name)
    if twin:
        raise conflict(f"The phase '{stage.get('phase_name')}' already has a task named '{name}'.", field="customTaskName", id=twin["task_id"])
    start, end = _day(startDate, "startDate"), _day(endDate, "endDate")
    _range(start, end, "startDate", "endDate")
    done = _number(percentComplete, "percentComplete", least=0, most=100)
    siblings = tk.db.query(
        "SELECT t.task_name, d.task_order FROM project_tasks t LEFT JOIN project_plan_task_details d ON d.task_id = t.task_id WHERE t.phase_id = :p", {"p": stage["phase_id"]}
    )
    number = _order(order, {item["task_order"]: item["task_name"] for item in siblings if item["task_order"] is not None}, least=len(siblings))
    note = _text(memo, "memo", most=2000)
    row = tk.insert(
        "project_tasks",
        {
            "task_id": _wid(tk, "project_tasks"),
            "project_id": plan["project_id"],
            "phase_id": stage["phase_id"],
            "task_name": name,
            "status": "Completed" if done == 100 else "In_Progress" if done else "Not_Started",
            "due_date": _midnight(end),
            "description": note,
        },
    )
    tk.insert(
        "project_plan_task_details",
        {
            "task_id": row["task_id"],
            "task_order": number,
            "start_date": _midnight(start),
            "end_date": _midnight(end),
            "utilization": _flag(utilization),
            "percent_complete": done,
            "billable_task": _flag(billableTask),
            "milestone": _flag(milestone),
            "from_quote_task": _flag(fromQuoteTask),
            "memo": note,
        },
    )
    return _task_view(tk, row)


PROJECT_TEXTS = ("objective", "overview", "problemStatement", "inScope", "outOfScope", "measuresOfSuccess", "externalLink", "externalProjectReference")
PROJECT_FLAGS = ("billable", "capital", "inactive", "includeProjectIDInName", "cpqProjectAndOpportunityOpen", "displayProjectInOpportunityMarketplace")
PROJECT_CHOICES = ("projectState", "priority", "riskLevel", "successRating", "importanceRating", "customer")
PROJECT_AMOUNTS = ("estimatedBudget", "estimatedRevenueSavings", "realizedRevenueSavings")


def _project_view(tk, row: dict) -> dict[str, Any]:
    extra = _first(tk, "SELECT * FROM project_details WHERE project_id = :p", p=row["project_id"]) or {}
    code = _code(tk, row["project_id"])
    return {
        "id": row["project_id"],
        "descriptor": row.get("project_name"),
        "referenceId": code,
        "Project_ID": extra.get("project_code") or (code.split("=", 1)[1] if code else None),
        "name": row.get("project_name"),
        "status": _val(row.get("project_status")),
        "startDate": _d(row.get("start_date")),
        "endDate": _d(row.get("end_date")),
        "owner": _wref(tk, row.get("project_manager_id")),
        "primaryHierarchy": _ref(tk, "organizations", row.get("organization_id")),
        "description": row.get("description"),
        **_j(extra.get("details"), {}),
    }


def create_project_event(tk, name, startDate, primaryHierarchy, **fields):
    get = fields.get
    title = _text(name, "name", most=255, required=True)
    twin = _first(tk, "SELECT project_id FROM projects WHERE lower(project_name) = lower(:n)", n=title)
    if twin:
        raise conflict(f"There already is a project named '{title}'.", field="name", id=twin["project_id"])
    start, end = _day(startDate, "startDate", required=True), _day(get("endDate"), "endDate")
    _range(start, end, "startDate", "endDate")
    hierarchy = _pick(tk, "organizations", primaryHierarchy, "project hierarchy (organization)", "primaryHierarchy.id")
    owner = _active_worker(tk, _id_of(get("owner")), "owner.id", "projects", "project_manager_id") if get("owner") is not None else _actor(tk, "projects", "project_manager_id")
    new_id = _own_id(tk, "projects", get("id"))
    statuses = {_norm(row["s"]): row["s"] for row in tk.db.query("SELECT DISTINCT project_status AS s FROM projects WHERE project_status IS NOT NULL")}
    status = "Planning"
    if get("status") is not None:
        status = statuses.get(_norm(_id_of(get("status"))))
        if status is None:
            raise not_found("project status", _id_of(get("status")), field="status.id", known=sorted(statuses.values()))
    taken = {row["c"].split("=", 1)[1] for row in tk.db.query("SELECT reference_code AS c FROM reference_id_mappings WHERE reference_code LIKE 'projectItem=%'")}
    taken |= {row["c"] for row in tk.db.query("SELECT project_code AS c FROM project_details WHERE project_code IS NOT NULL")}
    code = _text(get("Project_ID"), "Project_ID", most=64)
    if code is None:
        numbers = [int(match.group(1)) for match in (re.fullmatch(r"PROJ_(\d+)", item) for item in taken) if match]
        code = f"PROJ_{max(numbers or [0]) + 1:03d}"
    elif not re.fullmatch(r"[A-Za-z0-9_\-]+", code):
        raise validation_error("Project_ID may only have letters, digits, underscores and dashes.", field="Project_ID", value=code)
    elif code in taken:
        raise conflict(f"The project ID {code} is already in use.", field="Project_ID")
    details: dict[str, Any] = {}
    for field in PROJECT_TEXTS:
        if not _blank(get(field)):
            details[field] = _text(get(field), field, most=4000)
    for field in PROJECT_FLAGS:
        if get(field) is not None:
            details[field] = bool(get(field))
    for field in ("percentComplete", "probabilityOfSuccess"):
        if get(field) is not None:
            details[field] = int(_number(get(field), field, least=0, most=100))
    for field in PROJECT_CHOICES:
        if get(field) is not None:
            choice = str(_id_of(get(field)) or "").strip()
            if not choice:
                raise validation_error(f"{field}.id is required when {field} is given.", field=f"{field}.id")
            details[field] = {"id": choice, "descriptor": get(field).get("descriptor") or _words(choice.split("=", 1)[-1])}
    for field in PROJECT_AMOUNTS:
        if get(field) is not None:
            details[field] = get(field)
    if get("currency") is not None:
        money = str(_id_of(get("currency")) or "").split("=", 1)[-1].strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", money):
            raise validation_error("currency.id must be a three-letter currency code such as USD.", field="currency.id", value=_id_of(get("currency")))
        details["currency"] = {"id": money, "descriptor": money}
    if get("company") is not None:
        details["company"] = _ref(tk, "organizations", _pick(tk, "organizations", get("company"), "company", "company.id"))
    if get("worktags"):
        details["worktags"] = [_worktag(tk, _need(tk, "worktags", tag.get("id"), "worktag", f"worktags[{index}].id")) for index, tag in enumerate(get("worktags"))]
    if get("projectDependencies"):
        details["projectDependencies"] = [_ref(tk, "projects", _need(tk, "projects", item.get("id"), "project", f"projectDependencies[{index}].id")) for index, item in enumerate(get("projectDependencies"))]
    if get("optionalHierarchies"):
        details["optionalHierarchies"] = [
            _ref(tk, "organizations", _need(tk, "organizations", item.get("id"), "project hierarchy (organization)", f"optionalHierarchies[{index}].id")) for index, item in enumerate(get("optionalHierarchies"))
        ]
    if get("groups"):
        details["groups"] = [{"id": str(item.get("id")), "descriptor": item.get("descriptor") or str(item.get("id"))} for item in get("groups")]
    row = tk.insert(
        "projects",
        {
            "project_id": new_id or _wid(tk, "projects"),
            "project_name": title,
            "project_status": status,
            "start_date": _midnight(start),
            "end_date": _midnight(end),
            "project_manager_id": owner,
            "organization_id": hierarchy,
            "description": _text(get("description"), "description", most=4000) or details.get("overview"),
        },
    )
    event = tk.insert(
        "project_details",
        {"project_id": row["project_id"], "project_code": code, "event_id": tk.ctx.ids.token("project_details.event_id", 32), "event_status": "Completed", "created_by": _actor(tk, "projects", "project_manager_id"), "details": details},
    )
    tk.insert("reference_id_mappings", {"reference_code": f"projectItem={code}", "wid": row["project_id"], "descriptor": f"Project Item {code}", "entity_type": "project_item"})
    _cache(tk).pop("codes", None)
    return {"id": event["event_id"], "descriptor": f"Project Create Event: {title}", "status": _val(event["event_status"]), "project": _project_view(tk, row)}


# ======================================================================================================
# Recruiting: interviews and interview feedback
# ======================================================================================================
INTERVIEW_STATUSES = ("AWAITING_ME", "COMPLETED", "FEEDBACK_COMPLETE", "NOT_SCHEDULED", "PENDING_FEEDBACK", "SCHEDULED", "SUBMITTED_FEEDBACK", "MAKE_INTERVIEW_DECISION")
RECOMMENDATION = {5: "Strong_Yes", 4: "Yes", 3: "Maybe", 2: "No", 1: "Strong_No"}  # how the data words a rating


def _mine(tk) -> set[Any]:
    """Every worker ID of the acting user (empty for a user without a worker record)."""
    base = _user(tk).get("worker_id")
    return set() if _blank(base) else set(_same(tk, base))


def _interview_view(tk, row: dict) -> dict[str, Any]:
    person = tk.get("candidates", row["candidate_id"], scoped=False) if not _blank(row.get("candidate_id")) else None
    candidate = " ".join(str(part) for part in ((person or {}).get("first_name"), (person or {}).get("last_name")) if part) or None
    position = _ref(tk, "positions", row.get("position_id"))
    interviewers = _j(row.get("interviewers_data"), []) or ([_wref(tk, row["interviewer_id"])] if not _blank(row.get("interviewer_id")) else [])
    return {
        "id": row["interview_id"],
        "descriptor": f"Interview: {candidate or 'candidate'} for {(position or {}).get('descriptor') or 'a position'}",
        "referenceId": _code(tk, row["interview_id"]),
        "interviewDate": _ts(row.get("interview_date")),
        "interviewType": row.get("interview_type"),
        "status": _val(row.get("status")),
        "interviewStatuses": [{"id": item.get("id"), "descriptor": item.get("descriptor")} for item in _j(row.get("interview_statuses"), [])],
        "candidate": {"id": row["candidate_id"], "descriptor": candidate or row["candidate_id"]} if not _blank(row.get("candidate_id")) else None,
        "jobApplication": _j(row.get("job_application_data"), None),
        "jobRequisition": _j(row.get("job_requisition_data"), None),
        "position": position,
        "interviewers": interviewers,
        "workersPendingFeedback": _j(row.get("workers_pending_feedback"), []),
        "location": row.get("location"),
        "notes": row.get("notes"),
        "overallRating": row.get("overall_rating"),
        "overallComment": row.get("overall_comment"),
        "hasCompetenciesQuestionnaires": bool(row.get("has_competencies_questionnaires")),
        "giveInterviewFeedbackLink": row.get("give_interview_feedback_link"),
        "feedbackCount": tk.db.scalar("SELECT COUNT(*) FROM interview_feedback WHERE interview_id = :i", {"i": row["interview_id"]}),
    }


def _interview(tk, ID: Any) -> dict[str, Any]:
    return tk.get("interviews", _need(tk, "interviews", ID, "interview", "ID"), scoped=False)


def get_interviews(tk, interviewStatus=None, limit=None, offset=None):
    rows = tk.db.query("SELECT * FROM interviews ORDER BY interview_date, interview_id")
    if interviewStatus:
        wanted = {str(value).strip().upper() for value in interviewStatus}
        unknown = sorted(wanted - set(INTERVIEW_STATUSES))
        if unknown:
            raise validation_error(f"interviewStatus has an unknown status: {', '.join(unknown)}.", field="interviewStatus", allowed=list(INTERVIEW_STATUSES))
        mine = _mine(tk)

        def statuses(row: dict) -> set[str]:
            found = {str(item.get("id") or "").upper() for item in _j(row.get("interview_statuses"), [])}
            pending = {item.get("id") for item in _j(row.get("workers_pending_feedback"), [])}
            given = {item["interviewer_id"] for item in tk.db.query("SELECT interviewer_id FROM interview_feedback WHERE interview_id = :i", {"i": row["interview_id"]})}
            if pending & mine:
                found.add("AWAITING_ME")
            if given & mine:
                found.add("SUBMITTED_FEEDBACK")
            if given and not pending:
                found.add("FEEDBACK_COMPLETE")
            return found

        rows = [row for row in rows if statuses(row) & wanted]
    return _page([_interview_view(tk, row) for row in rows], limit, offset)


def get_interview_by_id(tk, ID):
    return _interview_view(tk, _interview(tk, ID))


def _interview_feedback_view(tk, row: dict) -> dict[str, Any]:
    rating = row.get("rating")
    return {
        "id": row["feedback_id"],
        "descriptor": f"Interview feedback by {_name(tk, row.get('interviewer_id'))}",
        "referenceId": _code(tk, row["feedback_id"]),
        "interview": {"id": row.get("interview_id")},
        "interviewer": _wref(tk, row.get("interviewer_id")),
        "overallRating": {"id": str(rating), "descriptor": f"{rating} out of 5"} if rating is not None else None,
        "comment": row.get("comments"),
        "recommendation": row.get("recommendation"),
        "dateSubmitted": _ts(row.get("submitted_at")),
    }


def get_interview_feedback(tk, ID, limit=None, offset=None):
    interview = _interview(tk, ID)
    rows = tk.db.query("SELECT * FROM interview_feedback WHERE interview_id = :i ORDER BY submitted_at, feedback_id", {"i": interview["interview_id"]})
    return _page([_interview_feedback_view(tk, row) for row in rows], limit, offset)


def get_interview_feedback_by_id(tk, ID, subresourceID):
    interview = _interview(tk, ID)
    key = _resolve(tk, "interview_feedback", subresourceID)
    row = tk.get("interview_feedback", key, scoped=False) if key is not None else None
    if row is None or row.get("interview_id") != interview["interview_id"]:
        raise not_found("feedback on this interview", subresourceID, field="subresourceID", interview=interview["interview_id"])
    return _interview_feedback_view(tk, row)


def _rating(reference: Any) -> int:
    if reference is None:
        raise validation_error('overallRating is required: give the rating as {"id": "4"} (1 is the lowest, 5 the highest).', field="overallRating")
    words = {_norm(word): number for number, word in RECOMMENDATION.items()}
    for text in (reference.get("id"), reference.get("descriptor")):
        value = str(text or "").strip().split("=", 1)[-1]
        if _norm(value) in words:
            return words[_norm(value)]
        match = re.search(r"(?<![\d.])([1-5])(?![\d.])", value)
        if match:
            return int(match.group(1))
    raise validation_error('overallRating.id must be a rating from 1 (lowest) to 5 (highest), for example "4".', field="overallRating.id", value=reference.get("id"))


def create_interview_feedback(tk, ID, overallRating=None, comment=None, dateSubmitted=None, descriptor=None, id=None):
    interview = _interview(tk, ID)
    key = interview["interview_id"]
    _same_record(tk, "interviews", id, key, "id")
    mine = _mine(tk)
    interviewers = [item.get("id") for item in _j(interview.get("interviewers_data"), [])] + [interview.get("interviewer_id")]
    who = next((worker for worker in interviewers if worker in mine), None)
    if who is None:
        raise permission_denied("Only an interviewer of this interview can give feedback on it.")
    if _norm(interview.get("status")) in ("no_show", "cancelled", "canceled"):
        raise invalid_transition(f"This interview is {interview.get('status')}: it did not take place, so there is no feedback to give.", status=interview.get("status"))
    now = tk.ctx.now().replace(tzinfo=None)
    planned = _moment(interview.get("interview_date"), "interviewDate")
    if planned is not None and planned > now:
        raise invalid_transition(f"This interview has not taken place yet (it is planned for {_ts(interview.get('interview_date'))}).", status=interview.get("status"))
    marks, params = _in(mine)
    twin = _first(tk, f"SELECT feedback_id FROM interview_feedback WHERE interview_id = :i AND interviewer_id IN {marks}", i=key, **params)
    if twin:
        raise conflict("You already gave feedback on this interview.", id=twin["feedback_id"])
    rating = _rating(overallRating)
    note = _text(comment, "comment", most=4000)
    when = _moment(dateSubmitted, "dateSubmitted") or now
    if when > now:
        raise validation_error("dateSubmitted cannot be in the future.", field="dateSubmitted", value=dateSubmitted)
    row = tk.insert(
        "interview_feedback",
        {"feedback_id": _wid(tk, "interview_feedback"), "interview_id": key, "interviewer_id": who, "rating": rating, "comments": note, "recommendation": RECOMMENDATION[rating], "submitted_at": when.strftime(STAMP)},
    )
    waiting = [item for item in _j(interview.get("workers_pending_feedback"), []) if item.get("id") not in mine]
    changes: dict[str, Any] = {"workers_pending_feedback": waiting}
    if waiting:
        changes.update({"status": "Pending", "interview_statuses": [{"id": "PENDING_FEEDBACK", "descriptor": "Pending", "href": None}]})
    else:
        ratings = [item["rating"] for item in tk.db.query("SELECT rating FROM interview_feedback WHERE interview_id = :i AND rating IS NOT NULL", {"i": key})]
        changes.update(
            {
                "status": "Completed",
                "interview_statuses": [{"id": "COMPLETED", "descriptor": "Completed", "href": None}],
                "overall_rating": int(sum(ratings) / len(ratings) + 0.5),
                "overall_comment": note or interview.get("overall_comment"),
            }
        )
    tk.update("interviews", key, changes)
    return {**_interview_feedback_view(tk, row), "interview": {"id": key, "status": _val(changes["status"]), "workersPendingFeedback": waiting}}


# ======================================================================================================
# Job changes and organization assignment changes
# ======================================================================================================
CHOICES = (  # request field -> the pair of columns it fills (<prefix>_id, <prefix>_descriptor)
    ("payRateType", "pay_rate_type"),
    ("workersCompensationCodeOverride", "workers_comp_code"),
    ("positionWorkerType", "position_worker_type"),
    ("timeType", "time_type"),
    ("assignmentType", "assignment_type"),
    ("workStudy", "work_study"),
)


def _staffing(tk, what: str) -> None:
    if not _privileged(tk):
        raise permission_denied(f"Only an administrator or an HR manager can {what}.")


def _job_change(tk, ID: Any) -> dict[str, Any]:
    return tk.get("job_changes", _need(tk, "job_changes", ID, "job change", "ID"), scoped=False)


def _job_change_view(tk, row: dict) -> dict[str, Any]:
    option = _first(tk, "SELECT option_id FROM administrative_options WHERE job_change_id = :c ORDER BY option_id LIMIT 1", c=row["change_id"])
    new = tk.get("positions", row["new_position_id"], scoped=False) if not _blank(row.get("new_position_id")) else None
    return {
        "id": row["change_id"],
        "descriptor": f"{row.get('change_type') or 'Job change'}: {_name(tk, row.get('worker_id'))}",
        "referenceId": _code(tk, row["change_id"]),
        "worker": _wref(tk, row.get("worker_id")),
        "reason": _val(row.get("change_type")),
        "status": _val(row.get("status")),
        "effectiveDate": _d(row.get("effective_date")),
        "requestedOn": _ts(row.get("requested_at")),
        "currentPosition": _ref(tk, "positions", row.get("old_position_id")),
        "proposedPosition": _ref(tk, "positions", row.get("new_position_id")),
        "currentOrganization": _ref(tk, "organizations", row.get("old_organization_id")),
        "proposedOrganization": _ref(tk, "organizations", row.get("new_organization_id")),
        "businessTitle": (new or {}).get("position_title"),
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
        "administrative": {"id": option["option_id"]} if option else None,
    }


def _administrative_view(tk, row: dict) -> dict[str, Any]:
    def choice(prefix: str) -> dict[str, Any] | None:
        key = row.get(f"{prefix}_id")
        return None if _blank(key) else {"id": key, "descriptor": row.get(f"{prefix}_descriptor") or key}

    view: dict[str, Any] = {"id": row["option_id"], "descriptor": "Administrative options", "jobChange": {"id": row.get("job_change_id")}}
    view.update({field: choice(prefix) for field, prefix in CHOICES})
    view.update(
        {
            "fte": row.get("fte"),
            "workingFte": row.get("working_fte"),
            "paidFte": row.get("paid_fte"),
            "defaultWeeklyHours": row.get("default_weekly_hours"),
            "specifyWorkingFte": bool(row.get("specify_working_fte")),
            "specifyPaidFte": bool(row.get("specify_paid_fte")),
            "firstDayOfWork": _d(row.get("first_day_of_work")),
            "notifyBy": _d(row.get("notify_by")),
            "endEmploymentDate": _d(row.get("end_employment_date")),
            "expectedAssignmentEndDate": _d(row.get("expected_assignment_end_date")),
            "companyInsiderTypes": _j(row.get("company_insider_types"), []),
        }
    )
    return view


def _administrative(tk, change: dict, subresourceID: Any) -> dict[str, Any]:
    key = _resolve(tk, "administrative_options", subresourceID)
    row = tk.get("administrative_options", key, scoped=False) if key is not None else None
    if row is None or row.get("job_change_id") != change["change_id"]:
        raise not_found("administrative options of this job change", subresourceID, field="subresourceID", job_change=change["change_id"])
    return row


def get_job_change(tk, ID):
    return _job_change_view(tk, _job_change(tk, ID))


def get_job_change_administrative(tk, ID, limit=None, offset=None):
    change = _job_change(tk, ID)
    rows = tk.db.query("SELECT * FROM administrative_options WHERE job_change_id = :c ORDER BY option_id", {"c": change["change_id"]})
    return _page([_administrative_view(tk, row) for row in rows], limit, offset)


def get_job_change_administrative_by_id(tk, ID, subresourceID):
    return _administrative_view(tk, _administrative(tk, _job_change(tk, ID), subresourceID))


def get_job_change_business_title(tk, ID, limit=None, offset=None):
    change = _job_change(tk, ID)
    new = tk.get("positions", change["new_position_id"], scoped=False) if not _blank(change.get("new_position_id")) else None
    old = tk.get("positions", change["old_position_id"], scoped=False) if not _blank(change.get("old_position_id")) else None
    title = {
        "id": change["change_id"],
        "descriptor": (new or {}).get("position_title"),
        "businessTitle": (new or {}).get("position_title"),
        "currentBusinessTitle": (old or {}).get("position_title"),
        "position": _ref(tk, "positions", change.get("new_position_id")),
        "jobProfile": _ref(tk, "job_profiles", (new or {}).get("job_profile_id")),
    }
    return _page([title] if new else [], limit, offset)


def update_job_change_administrative(tk, ID, subresourceID, **fields):
    change = _job_change(tk, ID)
    row = _administrative(tk, change, subresourceID)
    _staffing(tk, "change the administrative options of a job change")
    if _norm(change.get("status")) not in ("pending", "draft"):
        raise invalid_transition(
            f"This job change is {change.get('status')}; its administrative options can only be changed while it is Pending, that is before it is submitted.", status=change.get("status")
        )
    given = {name: value for name, value in fields.items() if value is not None}
    if not given:
        raise validation_error("Give at least one administrative option to change.")
    changes: dict[str, Any] = {}
    for field, prefix in CHOICES:
        if field in given:
            key = _text(given[field].get("id"), f"{field}.id", most=100, required=True)
            changes[f"{prefix}_id"] = key
            changes[f"{prefix}_descriptor"] = _text(given[field].get("descriptor"), f"{field}.descriptor", most=200) or key
    for field, column in (("fte", "fte"), ("workingFte", "working_fte"), ("paidFte", "paid_fte")):
        if field in given:
            changes[column] = _number(given[field], field, above=0, most=1)
    if "defaultWeeklyHours" in given:
        changes["default_weekly_hours"] = _number(given["defaultWeeklyHours"], "defaultWeeklyHours", above=0, most=168)
    for field, column in (("specifyWorkingFte", "specify_working_fte"), ("specifyPaidFte", "specify_paid_fte")):
        if field in given:
            changes[column] = bool(given[field])
    for field, column in (("firstDayOfWork", "first_day_of_work"), ("notifyBy", "notify_by"), ("endEmploymentDate", "end_employment_date"), ("expectedAssignmentEndDate", "expected_assignment_end_date")):
        if field in given:
            changes[column] = _midnight(_day(given[field], field))
    if "companyInsiderTypes" in given:
        changes["company_insider_types"] = [item if isinstance(item, dict) else {"id": str(item), "descriptor": str(item)} for item in given["companyInsiderTypes"]]
    first = changes.get("first_day_of_work", row.get("first_day_of_work"))
    for field, column in (("endEmploymentDate", "end_employment_date"), ("expectedAssignmentEndDate", "expected_assignment_end_date")):
        last = changes.get(column, row.get(column))
        if not _blank(first) and not _blank(last) and _d(last) < _d(first):
            raise validation_error(f"{field} cannot be before the first day of work ({_d(first)}).", field=field)
    return _administrative_view(tk, tk.update("administrative_options", row["option_id"], changes))


def submit_job_change(tk, ID):
    change = _job_change(tk, ID)
    _staffing(tk, "submit a job change")
    if _norm(change.get("status")) not in ("pending", "draft"):
        raise invalid_transition(
            f"This job change is {change.get('status')}; only a job change that is Pending (prepared, not yet submitted) can be submitted.", status=change.get("status")
        )
    if _blank(change.get("new_position_id")) or _blank(change.get("effective_date")):
        raise validation_error("A job change needs a proposed position and an effective date before it can be submitted.", field="ID")
    return _job_change_view(tk, tk.update("job_changes", change["change_id"], {"status": "Submitted"}))


def _org_change_view(tk, row: dict) -> dict[str, Any]:
    old, new = _ref(tk, "organizations", row.get("old_organization_id")), _ref(tk, "organizations", row.get("new_organization_id"))
    process = _first(tk, "SELECT * FROM business_process_instances WHERE change_id = :c ORDER BY process_id LIMIT 1", c=row["change_id"])
    view: dict[str, Any] = {
        "id": row["change_id"],
        "descriptor": f"Organization change for {_name(tk, row.get('worker_id'))}: {(old or {}).get('descriptor')} to {(new or {}).get('descriptor')}",
        "referenceId": _code(tk, row["change_id"]),
        "worker": _wref(tk, row.get("worker_id")),
        "currentOrganization": old,
        "proposedOrganization": new,
        "status": _val(row.get("status")),
        "effectiveDate": _d(row.get("effective_date")),
        "requestedOn": _ts(row.get("requested_at")),
        "approver": _uref(tk, row.get("approver_id")),
        "approvedOn": _ts(row.get("approved_at")),
        "comments": row.get("comments"),
        "businessProcess": None,
    }
    if process:
        view["businessProcess"] = {
            "id": process["process_id"],
            "descriptor": process.get("process_type"),
            "overallStatus": process.get("overall_status"),
            "initiator": _wref(tk, process.get("initiated_by")),
            "initiatedOn": _ts(process.get("initiated_at")),
            "completedOn": _ts(process.get("completed_at")),
            "actions": [
                {"id": item["action_id"], "action": {"id": item.get("action_type_id"), "descriptor": item.get("action_descriptor")}, "performedBy": _wref(tk, item.get("performed_by")), "performedOn": _ts(item.get("performed_at")), "comment": item.get("comment")}
                for item in tk.db.query("SELECT * FROM business_process_actions WHERE process_id = :p ORDER BY performed_at, rowid", {"p": process["process_id"]})
            ],
            "statuses": [
                {"id": item["status_id"], "status": {"id": item.get("status_type_id"), "descriptor": item.get("status_descriptor")}, "setBy": _wref(tk, item.get("set_by")), "setOn": _ts(item.get("set_at"))}
                for item in tk.db.query("SELECT * FROM business_process_statuses WHERE process_id = :p ORDER BY set_at, rowid", {"p": process["process_id"]})
            ],
        }
    return view


def submit_org_assignment_change(tk, ID, businessProcessParameters=None, status=None, descriptor=None, id=None):
    key = _need(tk, "organization_assignment_changes", ID, "organization assignment change", "ID")
    change = tk.get("organization_assignment_changes", key, scoped=False)
    _same_record(tk, "organization_assignment_changes", id, key, "id")
    if _norm(change.get("status")) != "draft":
        raise invalid_transition(f"This organization assignment change is {change.get('status')}; only a Draft can be submitted.", status=change.get("status"))
    _may_act(tk, change.get("worker_id"), "submit somebody else's organization assignment change")
    if _blank(change.get("new_organization_id")) or change.get("new_organization_id") == change.get("old_organization_id"):
        raise validation_error("The change needs a new organization that differs from the current one before it can be submitted.", field="ID")
    parameters = businessProcessParameters or {}
    note = _text(parameters.get("comment"), "businessProcessParameters.comment", most=2000)
    if note is None:
        texts = [entry.get("comment") for entry in parameters.get("comments") or [] if isinstance(entry, dict) and not _blank(entry.get("comment"))]
        note = _text(texts[0], "businessProcessParameters.comments[0].comment", most=2000) if texts else None
    now = _now(tk)
    process = _first(tk, "SELECT * FROM business_process_instances WHERE change_id = :c ORDER BY process_id LIMIT 1", c=key)
    if process is None:
        starter = _fit(tk, change["worker_id"], "business_process_instances", "initiated_by")
        process = tk.insert("business_process_instances", {"process_id": f"BP_{key}", "change_id": key, "process_type": "Change Organization Assignment", "overall_status": "In Progress", "initiated_by": starter, "initiated_at": now})
    else:
        tk.update("business_process_instances", process["process_id"], {"overall_status": "In Progress"})
    tk.insert(
        "business_process_actions",
        {
            "action_id": _wid(tk, "business_process_actions"),
            "process_id": process["process_id"],
            "action_type_id": "submit_action_001",
            "action_descriptor": "Submit Organization Assignment Change",
            "performed_by": _actor(tk, "business_process_actions", "performed_by"),
            "performed_at": now,
            "comment": note,
        },
    )
    tk.insert(
        "business_process_statuses",
        {
            "status_id": _wid(tk, "business_process_statuses"),
            "process_id": process["process_id"],
            "status_type_id": "submitted_status_001",
            "status_descriptor": "Submitted",
            "set_at": now,
            "set_by": _actor(tk, "business_process_statuses", "set_by"),
        },
    )
    return _org_change_view(tk, tk.update("organization_assignment_changes", key, {"status": "Pending", "requested_at": now}))


# ======================================================================================================
# Time tracking: time clock events and attestation prompts
# ======================================================================================================
CLOCK_TYPES = {"check_in": "Check_In", "clock_in": "Check_In", "in": "Check_In", "check_out": "Check_Out", "clock_out": "Check_Out", "out": "Check_Out", "meal": "Meal", "break": "Break"}
WORKTAGS = {  # request field -> column of time_clock_events
    "location": "location", "region": "region", "jobProfile": "job_profile", "businessUnit": "business_unit", "costCenter": "cost_center", "fund": "fund",
    "grant": "grant", "gift": "gift", "program": "program", "allocationPool": "allocation_pool", "appropriation": "appropriation",
}  # fmt: skip
CUSTOM_WORKTAGS = {
    **{f"customOrganization{number:02d}": f"custom_organization_{number:02d}" for number in range(1, 11)},
    **{f"customWorktag{number:02d}": f"custom_worktag_{number:02d}" for number in range(1, 16)},
}
CODED = {"timeEntryCode": "time_entry_code", "project": "project", "projectPlanTask": "project_plan_task", "currency": "currency", **WORKTAGS, **CUSTOM_WORKTAGS}


def _mapping(tk, value: Any, prefix: str) -> dict[str, Any] | None:
    """The reference code (``timeZone=UTC``) of kind ``prefix`` that ``value`` names by code, by value or by Workday ID."""
    text = str(value or "").strip()
    if not text or not _has(tk, "reference_id_mappings"):
        return None
    for row in tk.db.query("SELECT reference_code, wid, descriptor FROM reference_id_mappings WHERE reference_code LIKE :p ORDER BY reference_code", {"p": prefix + "=%"}):
        if text in (row["reference_code"], row["wid"]) or _norm(text) == _norm(row["reference_code"]):
            return row
    return None


def _clock_type(tk, value: Any, field: str) -> tuple[str, Any]:
    """An event type as the data words it (Check_In, Check_Out, Meal, Break) and its Workday ID."""
    row = _mapping(tk, value, "eventType")
    word = CLOCK_TYPES.get(_norm(row["reference_code"] if row else value))
    if word is None:
        raise not_found("time clock event type", value, field=field, known=["eventType=Check_In", "eventType=Check_Out", "eventType=Meal", "eventType=Break"])
    own = _first(tk, "SELECT wid FROM reference_id_mappings WHERE reference_code = :c", c=f"eventType={word}") if _has(tk, "reference_id_mappings") else None
    if own is None:
        own = _first(tk, "SELECT event_type_id AS wid FROM time_clock_events WHERE event_type = :t AND event_type_id IS NOT NULL LIMIT 1", t=word)
    return word, (own or {}).get("wid")


def _time_zone(tk, value: Any, field: str) -> str:
    row = _mapping(tk, value, "timeZone")
    if row:
        return row["reference_code"].split("=", 1)[1]
    used = {_norm(item["z"]): item["z"] for item in tk.db.query("SELECT DISTINCT time_zone AS z FROM time_clock_events WHERE time_zone IS NOT NULL")}
    if _norm(value) in used:
        return used[_norm(value)]
    raise not_found("time zone", value, field=field, known=sorted(f"timeZone={zone}" for zone in used.values()))


def _tag(tk, reference: Any, column: str) -> str | None:
    """What a worktag column keeps for a reference: the code behind a Workday ID or reference ID, spelled the way the column already spells it."""
    given = str(_id_of(reference) or "").strip()
    if not given:
        return None
    row = _first(tk, "SELECT reference_code FROM reference_id_mappings WHERE wid = :v OR reference_code = :v ORDER BY reference_code LIMIT 1", v=given) if _has(tk, "reference_id_mappings") else None
    code = row["reference_code"] if row else given
    code = code.split("=", 1)[1] if "=" in code else code
    for item in tk.db.query(f'SELECT DISTINCT "{column}" AS v FROM time_clock_events WHERE "{column}" IS NOT NULL'):
        if _norm(item["v"]) == _norm(code):
            return str(item["v"]).strip()
    return code


def _clock_stamp(value: Any) -> str:
    try:
        return datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%S.%f").strftime(STAMP)
    except ValueError:
        raise validation_error("dateTime must be a real date and time written as yyyy-mm-ddThh:mm:ss.sss, for example 2026-02-27T09:00:00.000.", field="dateTime", value=value) from None


def _clock_values(tk, given: dict) -> dict[str, Any]:
    """The columns behind the optional fields of a time clock event."""
    chosen = [name for name in ("timeEntryCode", "project", "projectPlanTask") if name in given]
    if len(chosen) > 1:
        raise validation_error("Give only one of timeEntryCode, project and projectPlanTask.", field=chosen[1], given=chosen)
    values: dict[str, Any] = {column: _tag(tk, given[field], column) for field, column in CODED.items() if field in given}
    if "position" in given:
        values["position"] = _pick(tk, "positions", given["position"], "position", "position.id")
    if "overrideRate" in given:
        values["override_rate"] = _number(given["overrideRate"], "overrideRate", least=0)
    if "comment" in given:
        values["comment"] = _text(given["comment"], "comment", most=2000)
    return values


def _clock_twin(tk, worker_id: Any, kind_id: Any, stamp: str, except_id: Any = None) -> None:
    marks, params = _in(_same(tk, worker_id))
    twin = _first(tk, f"SELECT event_id FROM time_clock_events WHERE worker_id IN {marks} AND event_type_id IS :t AND event_timestamp = :s AND event_id IS NOT :x", t=kind_id, s=stamp, x=except_id, **params)
    if twin:
        raise conflict(f"{_name(tk, worker_id)} already has a time clock event of this type at {stamp}.", id=twin["event_id"])


def _clock_reference(tk, value: Any, except_id: Any = None) -> str | None:
    reference = _text(value, "reference_ID", most=100)
    if reference and _first(tk, "SELECT event_id FROM time_clock_events WHERE reference_id = :r AND event_id IS NOT :x", r=reference, x=except_id):
        raise conflict(f"The reference ID {reference} is already used by another time clock event.", field="reference_ID")
    return reference


def _clock_event_view(tk, row: dict) -> dict[str, Any]:
    zone, stamp = row.get("time_zone"), str(row.get("event_timestamp") or "")
    zone_row = _first(tk, "SELECT wid FROM reference_id_mappings WHERE reference_code = :c", c=f"timeZone={zone}") if zone and _has(tk, "reference_id_mappings") else None
    view = {
        "id": row["event_id"],
        "descriptor": f"{_words(row.get('event_type'))} at {stamp[:16]} - {_name(tk, row.get('worker_id'))}",
        "referenceId": _code(tk, row["event_id"]),
        "worker": _wref(tk, row.get("worker_id")),
        "eventType": {"id": row.get("event_type_id"), "descriptor": _words(row.get("event_type"))},
        "dateTime": stamp.replace(" ", "T", 1)[:19] + ".000" if stamp else None,
        "timeZone": {"id": (zone_row or {}).get("wid") or f"timeZone={zone}", "descriptor": zone} if zone else None,
        "timeEntryCode": row.get("time_entry_code"),
        "project": row.get("project"),
        "projectPlanTask": str(row.get("project_plan_task") or "").strip() or None,
        "position": _ref(tk, "positions", row.get("position")),
        "currency": row.get("currency"),
        "overrideRate": row.get("override_rate"),
        "comment": row.get("comment"),
        "reference_ID": row.get("reference_id"),
    }
    view.update({field: row.get(column) for field, column in WORKTAGS.items()})
    view.update({field: row[column] for field, column in CUSTOM_WORKTAGS.items() if not _blank(row.get(column))})
    view["workerTimeAttestations"] = [
        _j(item["attestation"], {}) for item in tk.db.query("SELECT attestation FROM time_clock_event_attestations WHERE event_id = :e ORDER BY position, attestation_id", {"e": row["event_id"]})
    ]
    view["attestationPromptCount"] = tk.db.scalar("SELECT COUNT(*) FROM time_attestation_prompts WHERE event_id = :e", {"e": row["event_id"]})
    return view


def _clock_event(tk, ID: Any) -> dict[str, Any]:
    return tk.get("time_clock_events", _need(tk, "time_clock_events", ID, "time clock event", "ID"), scoped=False)


def get_time_clock_events(tk, fromDate=None, toDate=None, worker=None, limit=None, offset=None):
    first, last = _strict_day(fromDate, "fromDate"), _strict_day(toDate, "toDate")
    _range(first, last, "fromDate", "toDate")
    rows = tk.db.query("SELECT * FROM time_clock_events ORDER BY event_timestamp, event_id")
    if worker:
        people = _worker_filter(tk, worker)
        rows = [row for row in rows if row.get("worker_id") in people]
    if first:
        rows = [row for row in rows if str(row.get("event_timestamp") or "")[:10] >= first]
    if last:
        rows = [row for row in rows if not _blank(row.get("event_timestamp")) and str(row["event_timestamp"])[:10] <= last]
    return _page([_clock_event_view(tk, row) for row in rows], limit, offset)


def get_time_clock_event_by_id(tk, ID):
    return _clock_event_view(tk, _clock_event(tk, ID))


def create_time_clock_event(tk, worker, eventType, dateTime, timeZone, **fields):
    given = {name: value for name, value in fields.items() if value is not None}
    person = _active_worker(tk, _id_of(worker), "worker.id", "time_clock_events")
    _may_act(tk, person, "record time for another worker")
    kind, kind_id = _clock_type(tk, _id_of(eventType), "eventType.id")
    stamp = _clock_stamp(dateTime)
    zone = _time_zone(tk, _id_of(timeZone), "timeZone.id")
    values = _clock_values(tk, given)
    _clock_twin(tk, person, kind_id, stamp)
    reference = _clock_reference(tk, given.get("reference_ID"))
    notes = given.get("workerTimeAttestations") or []
    if any(not isinstance(item, dict) or not item for item in notes):
        raise validation_error("Every entry of workerTimeAttestations must be an object with the attestation's details.", field="workerTimeAttestations")
    new_id = _wid(tk, "time_clock_events")
    row = tk.insert(
        "time_clock_events",
        {"event_id": new_id, "worker_id": person, "event_type": kind, "event_type_id": kind_id, "event_timestamp": stamp, "time_zone": zone, **values, "reference_id": reference or f"REF_{new_id}"},
    )
    for position, item in enumerate(notes, start=1):
        tk.insert("time_clock_event_attestations", {"attestation_id": tk.ctx.ids.token("time_clock_event_attestations.attestation_id", 32), "event_id": new_id, "position": position, "attestation": item})
    return _clock_event_view(tk, row)


def update_time_clock_event(tk, ID, **fields):
    event = _clock_event(tk, ID)
    _may_act(tk, event.get("worker_id"), "change another worker's time clock event")
    given = {name: value for name, value in fields.items() if value is not None}
    if not given:
        raise validation_error("Give at least one thing to change.")
    changes = _clock_values(tk, given)
    if "worker" in given:
        changes["worker_id"] = _active_worker(tk, _id_of(given["worker"]), "worker.id", "time_clock_events")
        _may_act(tk, changes["worker_id"], "record time for another worker")
    if "eventType" in given:
        changes["event_type"], changes["event_type_id"] = _clock_type(tk, _id_of(given["eventType"]), "eventType.id")
    if "dateTime" in given:
        changes["event_timestamp"] = _clock_stamp(given["dateTime"])
    if "timeZone" in given:
        changes["time_zone"] = _time_zone(tk, _id_of(given["timeZone"]), "timeZone.id")
    if "reference_ID" in given:
        changes["reference_id"] = _clock_reference(tk, given["reference_ID"], event["event_id"])
    after = {**event, **changes}
    if {"worker_id", "event_type_id", "event_timestamp"} & set(changes):
        _clock_twin(tk, after["worker_id"], after.get("event_type_id"), str(after.get("event_timestamp")), event["event_id"])
    return _clock_event_view(tk, tk.update("time_clock_events", event["event_id"], changes))


def _count(value: Any) -> Any:
    """A position the data keeps as text ("1") as a number."""
    return int(value) if isinstance(value, str) and value.strip().isdigit() else value


def _prompt_view(tk, row: dict) -> dict[str, Any]:
    event = tk.get("time_clock_events", row["event_id"], scoped=False) or {}
    return {
        "id": row["prompt_id"],
        "descriptor": row.get("prompt_text"),
        "referenceId": _code(tk, row["prompt_id"]),
        "order": _count(row.get("order")),
        "timeClockEvent": {"id": row.get("event_id"), "descriptor": f"{_words(event.get('event_type'))} at {str(event.get('event_timestamp') or '')[:16]}"},
        "worker": _wref(tk, event.get("worker_id")),
        "responseRequired": bool(row.get("response_required")),
        "blocking": bool(row.get("blocking")),
        "requiresComment": bool(row.get("requires_comment")),
        "timeRemaining": row.get("time_remaining"),
        "response": row.get("response_text"),
        "respondedOn": _ts(row.get("responded_at")),
        "responseOptions": [
            {"id": item["response_option_id"], "order": _count(item.get("order")), "descriptor": item.get("descriptor"), "hasFollowupPrompt": bool(item.get("has_followup_prompt")), "requiresComment": bool(item.get("requires_comment"))}
            for item in tk.db.query('SELECT * FROM time_attestation_prompt_response_options WHERE prompt_id = :p ORDER BY "order", response_option_id', {"p": row["prompt_id"]})
        ],
    }


def get_time_attestation_prompts(tk, dateTime=None, eventType=None, timeZone=None, worker=None, limit=None, offset=None):
    events = tk.db.query("SELECT * FROM time_clock_events WHERE event_id IN (SELECT event_id FROM time_attestation_prompts)")
    if not _blank(worker):
        people = _worker_filter(tk, worker)
        events = [event for event in events if event.get("worker_id") in people]
    if not _blank(eventType):
        row = _mapping(tk, eventType, "eventType")
        word = CLOCK_TYPES.get(_norm(row["reference_code"])) if row else None
        events = [event for event in events if event.get("event_type_id") == eventType or (word is not None and CLOCK_TYPES.get(_norm(event.get("event_type"))) == word)]
    if not _blank(timeZone):
        row = _mapping(tk, timeZone, "timeZone")
        zone = _norm(row["reference_code"]) if row else None
        events = [event for event in events if zone is not None and _norm(event.get("time_zone")) == zone]
    if not _blank(dateTime):
        moment = _moment(dateTime, "dateTime")
        events = [event for event in events if str(event.get("event_timestamp") or "")[:10] == moment.strftime("%Y-%m-%d")]
    keep = {event["event_id"] for event in events}
    rows = tk.db.query('SELECT * FROM time_attestation_prompts ORDER BY event_id, "order", prompt_id')
    return _page([_prompt_view(tk, row) for row in rows if row["event_id"] in keep], limit, offset)


# ======================================================================================================
# Supplier invoice requests
# ======================================================================================================
SCAN_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".tiff", ".tif")


def _codes_in(tk, column: str) -> dict[str, str]:
    """The codes the data uses in a column of supplier_invoice_requests: compared form -> stored spelling."""
    return {_norm(row["v"]): str(row["v"]) for row in tk.db.query(f'SELECT DISTINCT "{column}" AS v FROM supplier_invoice_requests WHERE "{column}" IS NOT NULL')}


def _one_of(tk, reference: Any, column: str, label: str, field: str, also: tuple[str, ...] = ()) -> str:
    given = _id_of(reference)
    known = _codes_in(tk, column)
    for value in also:
        known.setdefault(_norm(value), value)
    found = known.get(_norm(given)) if not _blank(given) else None
    if found is None:
        raise not_found(label, given, field=field, known=sorted(known.values()))
    return found


def _code_ref(code: Any) -> dict[str, Any] | None:
    return None if _blank(code) else {"id": code, "descriptor": _words(code).title() if str(code).isupper() and len(str(code)) > 3 else str(code)}


def _invoice_request_view(tk, row: dict, full: bool = True) -> dict[str, Any]:
    key = row["request_id"]
    lines = tk.db.query("SELECT * FROM supplier_invoice_request_lines WHERE request_id = :r ORDER BY line_order, line_id", {"r": key})
    view = {
        "id": key,
        "descriptor": f"{row.get('request_number')}: {row.get('suppliers_invoice_number')}",
        "requestNumber": row.get("request_number"),
        "href": f"/supplierInvoiceRequests/{key}",
        "status": _code_ref(row.get("status")),
        "company": _ref(tk, "organizations", row.get("company_id")),
        "supplier": _ref(tk, "suppliers", row.get("supplier_id")),
        "currency": {"id": row.get("currency_id"), "descriptor": row.get("currency_id")} if not _blank(row.get("currency_id")) else None,
        "requester": _wref(tk, row.get("requester_id")),
        "invoiceDate": _d(row.get("invoice_date")),
        "dueDate": _d(row.get("due_date")),
        "invoiceReceivedDate": _d(row.get("invoice_received_date")),
        "suppliersInvoiceNumber": row.get("suppliers_invoice_number"),
        "referenceNumber": row.get("reference_number"),
        "referenceType": _code_ref(row.get("reference_type_id")),
        "paymentTerms": _code_ref(row.get("payment_terms_id")),
        "controlTotalAmount": _money(row.get("control_total_amount")),
        "taxAmount": _money(row.get("tax_amount")),
        "freightAmount": _money(row.get("freight_amount")),
        "memo": row.get("memo"),
        "lineCount": len(lines),
        "attachmentCount": tk.db.scalar("SELECT COUNT(*) FROM supplier_invoice_request_attachments WHERE request_id = :r", {"r": key}),
    }
    if full:
        view["lines"] = [
            {
                "id": line["line_id"],
                "lineOrder": line.get("line_order"),
                "itemDescription": line.get("item_description"),
                "memo": line.get("memo"),
                "quantity": line.get("quantity"),
                "unitCost": _money(line.get("unit_cost")),
                "extendedAmount": _money(line.get("extended_amount")),
                "taxAmount": _money(line.get("tax_amount")),
                "spendCategory": _ref(tk, "spend_categories", line.get("spend_category_id")),
                "unitOfMeasure": line.get("unit_of_measure_id"),
                "billable": _flag(line.get("billable")),
            }
            for line in lines
        ]
    return view


def _invoice_request(tk, ID: Any) -> dict[str, Any]:
    return tk.get("supplier_invoice_requests", _need(tk, "supplier_invoice_requests", ID, "supplier invoice request", "ID"), scoped=False)


def get_supplier_invoice_requests(tk, company=None, requester=None, supplier=None, status=None, fromInvoiceDate=None, toInvoiceDate=None, fromDueDate=None, toDueDate=None, limit=None, offset=None):  # fmt: skip
    invoice_from, invoice_to = _strict_day(fromInvoiceDate, "fromInvoiceDate"), _strict_day(toInvoiceDate, "toInvoiceDate")
    due_from, due_to = _strict_day(fromDueDate, "fromDueDate"), _strict_day(toDueDate, "toDueDate")
    _range(invoice_from, invoice_to, "fromInvoiceDate", "toInvoiceDate")
    _range(due_from, due_to, "fromDueDate", "toDueDate")
    rows = tk.db.query("SELECT * FROM supplier_invoice_requests ORDER BY invoice_date, request_number, request_id")
    if not _blank(company):
        key = _resolve(tk, "organizations", company)
        rows = [row for row in rows if key is not None and row.get("company_id") == key]
    if not _blank(supplier):
        key = _resolve(tk, "suppliers", supplier)
        rows = [row for row in rows if key is not None and row.get("supplier_id") == key]
    if not _blank(requester):
        people = _worker_filter(tk, requester)
        rows = [row for row in rows if row.get("requester_id") in people]
    if not _blank(status):
        rows = [row for row in rows if _norm(row.get("status")) == _norm(status)]
    for column, first, last in (("invoice_date", invoice_from, invoice_to), ("due_date", due_from, due_to)):
        if first:
            rows = [row for row in rows if (_d(row.get(column)) or "") >= first]
        if last:
            rows = [row for row in rows if not _blank(row.get(column)) and _d(row[column]) <= last]
    return _page([_invoice_request_view(tk, row, full=False) for row in rows], limit, offset, default=100, most=1000)


def get_supplier_invoice_request_by_id(tk, ID):
    return _invoice_request_view(tk, _invoice_request(tk, ID))


def get_supplier_invoice_request_attachments(tk, ID):
    request = _invoice_request(tk, ID)
    rows = tk.db.query("SELECT * FROM supplier_invoice_request_attachments WHERE request_id = :r ORDER BY uploaded_at, attachment_id", {"r": request["request_id"]})
    return {"total": len(rows), "data": [_file_view(row) for row in rows]}


def _invoice_spend_category(tk, reference: Any, field: str) -> Any:
    given = _id_of(reference)
    key = _resolve(tk, "spend_categories", given)
    if key is None and not _blank(given):
        row = _first(tk, "SELECT spend_category_id AS k FROM supplier_invoice_request_lines WHERE spend_category_id = :v LIMIT 1", v=str(given).strip())
        key = row["k"] if row else None
    if key is None:
        raise not_found("spend category", given, field=field)
    return key


def _value(amount: Any, field: str, **rules: Any) -> float | None:
    """The number inside a {"value": ...} amount object."""
    return None if amount is None else _number(amount.get("value") if isinstance(amount, dict) else amount, f"{field}.value", **rules)


def create_supplier_invoice_request(tk, invoiceDate, suppliersInvoiceNumber, company, supplier, currency, controlTotalAmount, referenceType, invoiceReceivedDate=None, dueDate=None, referenceNumber=None, memo=None, taxAmount=None, freightAmount=None, requester=None, paymentTerms=None, lines=None):  # fmt: skip
    day = _strict_day(invoiceDate, "invoiceDate", required=True)
    number = _text(suppliersInvoiceNumber, "suppliersInvoiceNumber", most=100, required=True)
    firm = _pick(tk, "organizations", company, "company", "company.id")
    seller = _pick(tk, "suppliers", supplier, "supplier", "supplier.id")
    if tk.get("suppliers", seller, scoped=False).get("is_active") in (0, False):
        raise validation_error("This supplier is not active, so no invoice can be requested for it.", field="supplier.id", supplier=seller)
    mapped = _mapping(tk, _id_of(currency), "currency")
    listed = tuple(row["c"].split("=", 1)[1] for row in tk.db.query("SELECT reference_code AS c FROM reference_id_mappings WHERE reference_code LIKE 'currency=%'"))
    money = _one_of(tk, {"id": mapped["reference_code"]} if mapped else currency, "currency_id", "currency", "currency.id", also=listed)
    total = _number(controlTotalAmount, "controlTotalAmount", least=0)
    if total is None:
        raise validation_error("controlTotalAmount is required.", field="controlTotalAmount")
    kind = _one_of(tk, referenceType, "reference_type_id", "reference type", "referenceType.id")
    terms = _one_of(tk, paymentTerms, "payment_terms_id", "payment terms", "paymentTerms.id") if paymentTerms is not None else None
    who = _active_worker(tk, _id_of(requester), "requester.id", "supplier_invoice_requests", "requester_id") if requester is not None else _actor(tk, "supplier_invoice_requests", "requester_id")
    prepared, orders = [], set()
    for index, line in enumerate(lines or []):
        where = f"lines[{index}]"
        extended = _value(line.get("extendedAmount"), f"{where}.extendedAmount", least=0)
        if extended is None:
            raise validation_error(f"{where}.extendedAmount.value is required: every line needs an extended amount.", field=f"{where}.extendedAmount.value")
        order = line.get("lineOrder")
        if order is None:
            order = max(orders or {0}) + 1
        elif isinstance(order, bool) or not isinstance(order, int) or order < 1:
            raise validation_error(f"{where}.lineOrder must be a whole number of 1 or more.", field=f"{where}.lineOrder", value=order)
        if order in orders:
            raise validation_error(f"{where}.lineOrder repeats the order of another line.", field=f"{where}.lineOrder", value=order)
        orders.add(order)
        prepared.append(
            {
                "line_order": order,
                "line_order_text": str(order),
                "memo": _text(line.get("memo"), f"{where}.memo", most=2000),
                "quantity": _value(line.get("quantity"), f"{where}.quantity", above=0),
                "unit_cost": _value(line.get("unitCost"), f"{where}.unitCost", least=0),
                "extended_amount": extended,
                "tax_amount": _number(line.get("taxAmount"), f"{where}.taxAmount", least=0),
                "spend_category_id": _invoice_spend_category(tk, line["spendCategory"], f"{where}.spendCategory.id") if line.get("spendCategory") is not None else None,
            }
        )
    due, received = _strict_day(dueDate, "dueDate"), _strict_day(invoiceReceivedDate, "invoiceReceivedDate")
    if due and due < day:
        raise validation_error("dueDate cannot be before invoiceDate.", field="dueDate", value=dueDate)
    highest = 0
    for row in tk.db.query("SELECT request_number FROM supplier_invoice_requests WHERE request_number IS NOT NULL"):
        match = re.search(r"-(\d+)$", str(row["request_number"]))
        highest = max(highest, int(match.group(1)) if match else 0)
    request = tk.insert(
        "supplier_invoice_requests",
        {
            "request_id": _wid(tk, "supplier_invoice_requests", "SUPINV"),
            "request_number": f"REQ-{tk.ctx.now().year}-{highest + 1:04d}",
            "company_id": firm,
            "supplier_id": seller,
            "currency_id": money,
            "requester_id": who,
            "invoice_date": _midnight(day),
            "due_date": _midnight(due),
            "invoice_received_date": _midnight(received),
            "suppliers_invoice_number": number,
            "reference_number": _text(referenceNumber, "referenceNumber", most=140),
            "control_total_amount": total,
            "tax_amount": _number(taxAmount, "taxAmount", least=0),
            "freight_amount": _number(freightAmount, "freightAmount", least=0),
            "memo": _text(memo, "memo", most=2000),
            "status": "DRAFT",
            "payment_terms_id": terms,
            "reference_type_id": kind,
        },
    )
    for line in sorted(prepared, key=lambda item: item["line_order"]):
        tk.insert("supplier_invoice_request_lines", {"line_id": _wid(tk, "supplier_invoice_request_lines", "REQ"), "request_id": request["request_id"], **line})
    return _invoice_request_view(tk, request)


def send_supplier_invoice_attachments_for_scanning(tk, ocrSupplierInvoices):
    if not ocrSupplierInvoices:
        raise validation_error("ocrSupplierInvoices needs at least one invoice.", field="ocrSupplierInvoices")
    now = _now(tk)
    container_id = tk.ctx.ids.token("ocr_supplier_invoice_containers.container_id", 32)
    count = len(ocrSupplierInvoices)
    tk.insert(
        "ocr_supplier_invoice_containers",
        {"container_id": container_id, "descriptor": f"OCR Supplier Invoice Container: {count} invoice{'' if count == 1 else 's'}", "invoice_count": count, "submitted_by": tk.principal_id(), "submitted_at": now},
    )
    seen: set[str] = set()
    views = []
    for index, invoice in enumerate(ocrSupplierInvoices):
        where = f"ocrSupplierInvoices[{index}]"
        files = invoice.get("attachments") or []
        if not files:
            raise validation_error(f"{where}.attachments needs at least one attachment.", field=f"{where}.attachments")
        reference = _text(invoice.get("supplierInvoiceReferenceID"), f"{where}.supplierInvoiceReferenceID", most=100)
        if reference:
            used = reference.lower() in seen or _first(
                tk,
                "SELECT 1 AS n FROM ocr_supplier_invoices WHERE lower(invoice_reference) = lower(:r) UNION ALL SELECT 1 FROM supplier_invoices WHERE lower(invoice_number) = lower(:r) "
                "UNION ALL SELECT 1 FROM supplier_invoice_requests WHERE lower(suppliers_invoice_number) = lower(:r) LIMIT 1",
                r=reference,
            )
            if used:
                raise conflict(f"The supplier invoice reference {reference} is already in use; it must be unique.", field=f"{where}.supplierInvoiceReferenceID")
            seen.add(reference.lower())
        extras = invoice.get("additionalFields") or []
        firm = _pick(tk, "organizations", invoice.get("company"), "company", f"{where}.company.id")
        if extras and firm is None:
            raise validation_error(f"{where}.company is required when additionalFields are given.", field=f"{where}.company")
        source = _pick(tk, "external_systems", invoice.get("externalSupplierInvoiceSource"), "external supplier invoice source", f"{where}.externalSupplierInvoiceSource.id")
        if source is not None:
            system = tk.get("external_systems", source, scoped=False)
            if system.get("is_active") in (0, False) or "workday" in f"{system.get('system_name')} {system.get('system_type')}".lower():
                raise validation_error(f"{where}.externalSupplierInvoiceSource must be an active source that is not owned by Workday.", field=f"{where}.externalSupplierInvoiceSource.id")
        assignee = _active_worker(tk, _id_of(invoice["assignee"]), f"{where}.assignee.id") if invoice.get("assignee") is not None else None
        prepared = []
        for position, item in enumerate(files):
            spot = f"{where}.attachments[{position}]"
            name = _text(item.get("fileName"), f"{spot}.fileName", most=255, required=True)
            if not name.lower().endswith(SCAN_EXTENSIONS):
                raise validation_error(f"{spot}.fileName must end in one of {', '.join(SCAN_EXTENSIONS)}.", field=f"{spot}.fileName", value=name)
            prepared.append({"file_name": name, "file_size": _file_length(item.get("fileLength"), f"{spot}.fileLength"), "file_type": _content_type(item.get("contentType"), name)})
        invoice_id = tk.ctx.ids.token("ocr_supplier_invoices.ocr_invoice_id", 32)
        tk.insert(
            "ocr_supplier_invoices",
            {
                "ocr_invoice_id": invoice_id,
                "container_id": container_id,
                "invoice_reference": reference,
                "received_date": _midnight(_strict_day(invoice.get("receivedDate"), f"{where}.receivedDate")),
                "assignee_id": assignee,
                "company_id": firm,
                "high_priority": bool(invoice.get("ocrHighPriority")),
                "external_reference": _text(invoice.get("externalReference"), f"{where}.externalReference", most=255),
                "external_source_id": source,
                "work_queue_notes": _text(invoice.get("workQueueNotes"), f"{where}.workQueueNotes", most=2000),
                "additional_fields": extras,
                "status": "Sent for scanning",
                "submitted_at": now,
            },
        )
        attachments = []
        for item in prepared:
            stored = tk.insert("ocr_supplier_invoice_attachments", {"attachment_id": tk.ctx.ids.token("ocr_supplier_invoice_attachments.attachment_id", 32), "ocr_invoice_id": invoice_id, **item})
            attachments.append({"id": stored["attachment_id"], "fileName": stored["file_name"], "fileLength": stored.get("file_size"), "contentType": {"id": stored.get("file_type"), "descriptor": stored.get("file_type")}})
        views.append(
            {
                "id": invoice_id,
                "descriptor": f"OCR Supplier Invoice: {reference or attachments[0]['fileName']}",
                "supplierInvoiceReferenceID": reference,
                "receivedDate": _strict_day(invoice.get("receivedDate"), f"{where}.receivedDate"),
                "assignee": _wref(tk, assignee),
                "company": _ref(tk, "organizations", firm),
                "ocrHighPriority": bool(invoice.get("ocrHighPriority")),
                "externalReference": invoice.get("externalReference"),
                "externalSupplierInvoiceSource": _ref(tk, "external_systems", source),
                "workQueueNotes": invoice.get("workQueueNotes"),
                "additionalFields": extras,
                "status": "Sent for scanning",
                "attachments": attachments,
            }
        )
    return {"id": container_id, "descriptor": f"OCR Supplier Invoice Container: {count} invoice{'' if count == 1 else 's'}", "ocrSupplierInvoices": views}
