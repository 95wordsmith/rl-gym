"""Tools of the Calendly gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 55 tools
(names, descriptions, parameters) and one seed database. The code of the original tool server was not
available, so what each tool does is a reconstruction from those definitions, from the data and from the
public Calendly API the definitions follow. Where the definitions leave something open, the choice made
here is written down in the README ("How this gym behaves").

House rules that every tool follows
-----------------------------------
* **References.** A record is named by its ``uri`` (``https://api.calendly.com/<kind>/<uuid>``). Wherever a
  tool asks for a ``uuid`` or a ``uri`` both spellings are accepted; ``me`` names the acting user where a
  user is asked for. A reference that names nothing is ``NOT_FOUND``.
* **One organization.** The acting user works inside their own organization (``users.current_organization``).
  A record of another organization is ``PERMISSION_DENIED`` - it is never shown and never changed.
* **Roles.** The role is the one stored in ``organization_memberships.role``. Owners and admins manage the
  whole organization; a member with the role ``user`` works on their own event types, schedules, busy
  times, webhooks and the events they host.
* **Results look like Calendly's API.** One record is ``{"resource": {...}}``; a list is
  ``{"collection": [...], "pagination": {"count", "total", "next_page_token", "previous_page_token"}}`` cut by
  ``count`` (1-100, default 20) and continued with ``page_token``.
* **Time.** Moments are stored in UTC without a zone suffix (``2025-12-05T18:50:56.000000``). Tools accept
  ISO-8601 moments with ``Z``, with an offset, or without a zone (read as UTC). "Now" is the episode clock.
* **Nothing leaves the environment.** No e-mail is sent and no webhook is delivered; what the database can
  record is recorded and the result says so.
* A tool that fails changes nothing.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

from rlgym_sdk import conflict, invalid_transition, not_found, permission_denied, validation_error

API = "https://api.calendly.com"
SITE = "https://calendly.com"
ADMIN_ROLES = ("owner", "admin")
MANAGE = "organization:manage"
WEEKDAYS = ("sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday")
LOCATION_KINDS = (
    "physical", "ask_invitee", "custom", "outbound_call", "inbound_call", "google_conference",
    "gotomeeting_conference", "microsoft_teams_conference", "webex_conference", "zoom_conference",
)  # fmt: skip
WEBHOOK_EVENTS = ("invitee.created", "invitee.canceled", "invitee_no_show.created", "invitee_no_show.deleted", "routing_form_submission.created")
WEBHOOK_SCOPES = ("organization", "user", "group")
LOCALES = ("de", "en", "es", "fr", "it", "nl", "pt", "uk")
PERIOD_TYPES = ("available_moving", "moving", "fixed", "unlimited")
USER_FIELDS = ("uri", "name", "slug", "email", "scheduling_url", "timezone", "time_notation", "avatar_url", "locale", "current_organization", "resource_type", "created_at", "updated_at")
NOT_DELIVERED = "Recorded only: this environment sends no e-mail or text message and delivers no webhook."

_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SLUG = re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_CLOCK = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MOMENT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?)?\s*(Z|z|[+-]\d{2}:?\d{2})?$")
_EMPTY_WORDS = ("", "null", "none", "n/a")

# Time zones: minutes east of UTC in winter and the daylight-saving rule. The table is part of the gym so that
# the tools never read the machine's time-zone files (the result of a tool must not depend on the machine).
_ZONES: dict[str, tuple[int, str | None]] = {
    "UTC": (0, None), "Etc/UTC": (0, None), "Etc/GMT": (0, None),
    "America/New_York": (-300, "US"), "America/Toronto": (-300, "US"), "America/Detroit": (-300, "US"),
    "America/Chicago": (-360, "US"), "America/Winnipeg": (-360, "CA"), "America/Denver": (-420, "US"),
    "America/Edmonton": (-420, "CA"), "America/Boise": (-420, "US"), "America/Los_Angeles": (-480, "US"),
    "America/Vancouver": (-480, "CA"), "America/Anchorage": (-540, "US"), "America/Halifax": (-240, "US"),
    "America/Phoenix": (-420, None), "Pacific/Honolulu": (-600, None), "America/Mexico_City": (-360, None),
    "America/Bogota": (-300, None), "America/Lima": (-300, None), "America/Sao_Paulo": (-180, None),
    "America/Buenos_Aires": (-180, None), "America/Argentina/Buenos_Aires": (-180, None),
    "Europe/London": (0, "EU"), "Europe/Dublin": (0, "EU"), "Europe/Lisbon": (0, "EU"),
    "Europe/Paris": (60, "EU"), "Europe/Berlin": (60, "EU"), "Europe/Madrid": (60, "EU"), "Europe/Rome": (60, "EU"),
    "Europe/Amsterdam": (60, "EU"), "Europe/Stockholm": (60, "EU"), "Europe/Zurich": (60, "EU"),
    "Europe/Brussels": (60, "EU"), "Europe/Vienna": (60, "EU"), "Europe/Copenhagen": (60, "EU"),
    "Europe/Oslo": (60, "EU"), "Europe/Prague": (60, "EU"), "Europe/Warsaw": (60, "EU"), "Europe/Budapest": (60, "EU"),
    "Europe/Athens": (120, "EU"), "Europe/Helsinki": (120, "EU"), "Europe/Bucharest": (120, "EU"),
    "Europe/Kyiv": (120, "EU"), "Europe/Kiev": (120, "EU"), "Europe/Istanbul": (180, None), "Europe/Moscow": (180, None),
    "Africa/Cairo": (120, "EG"), "Africa/Lagos": (60, None), "Africa/Johannesburg": (120, None), "Africa/Nairobi": (180, None),
    "Asia/Dubai": (240, None), "Asia/Karachi": (300, None), "Asia/Kolkata": (330, None), "Asia/Calcutta": (330, None),
    "Asia/Mumbai": (330, None), "Asia/Dhaka": (360, None), "Asia/Bangkok": (420, None), "Asia/Jakarta": (420, None),
    "Asia/Singapore": (480, None), "Asia/Shanghai": (480, None), "Asia/Hong_Kong": (480, None), "Asia/Manila": (480, None),
    "Asia/Tokyo": (540, None), "Asia/Seoul": (540, None), "Australia/Perth": (480, None), "Australia/Brisbane": (600, None),
    "Australia/Sydney": (600, "AU"), "Australia/Melbourne": (600, "AU"), "Pacific/Auckland": (720, "NZ"),
}  # fmt: skip


# ======================================================================================================
# Small helpers
# ======================================================================================================
def _j(value: Any, fallback: Any = None) -> Any:
    """A JSON column as a Python value."""
    if isinstance(value, (dict, list)):
        return value
    if value in (None, ""):
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _text(value: Any, field: str, *, required: bool = True, limit: int | None = None) -> str | None:
    """A trimmed text argument; an empty one is ``None`` (or an error when it is required)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise validation_error(f"{field} must not be empty.", field=field)
        return None
    if not isinstance(value, str):
        raise validation_error(f"{field} must be text.", field=field)
    text = value.strip()
    if limit is not None and len(text) > limit:
        raise validation_error(f"{field} must be at most {limit} characters long.", field=field, length=len(text))
    return text


def _one_of(value: Any, allowed: tuple[str, ...], field: str) -> str:
    text = str(value).strip().lower() if value is not None else ""
    if text not in allowed:
        raise validation_error(f"{field} must be one of: {', '.join(allowed)}.", field=field, value=value, allowed=list(allowed))
    return text


def _email(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if not _EMAIL.match(text):
        raise validation_error(f"{field} must be an e-mail address.", field=field, value=value)
    return text


def _ref(value: Any, kinds: str | tuple[str, ...], field: str) -> str:
    """The id inside a reference: a bare uuid, or a URI of one of ``kinds`` (``users``, ``event_types``, ...)."""
    text = _text(value, field) or ""
    kinds = (kinds,) if isinstance(kinds, str) else kinds
    if "://" not in text:
        return text
    cleaned = text.rstrip("/")
    for kind in kinds:
        prefix = f"{API}/{kind}/"
        if cleaned.startswith(prefix) and "/" not in cleaned[len(prefix):]:
            return cleaned[len(prefix):]
    raise validation_error(f"{field} must be a uuid or a URI such as {API}/{kinds[0]}/<uuid>.", field=field, value=value)


# ---------------------------------------------------------------------------------------------- time
def _utc(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def _stamp(moment: datetime) -> str:
    """A moment the way the data stores it: UTC, microseconds, no zone suffix."""
    return _utc(moment).strftime("%Y-%m-%dT%H:%M:%S.%f")


def _zulu(moment: datetime) -> str:
    return _utc(moment).strftime("%Y-%m-%dT%H:%M:%SZ")


def _now(tk) -> str:
    return _stamp(tk.ctx.now())


def _moment(value: Any, field: str) -> datetime:
    """An ISO-8601 moment as an aware UTC datetime. A moment without a zone is read as UTC."""
    match = _MOMENT.match(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise validation_error(f"{field} must be an ISO-8601 moment such as 2025-12-08T09:00:00Z.", field=field, value=value)
    year, month, day, hour, minute, second, fraction, zone = match.groups()
    try:
        moment = datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0), int((fraction or "0").ljust(6, "0")), tzinfo=UTC)
    except ValueError:
        raise validation_error(f"{field} is not a real date and time.", field=field, value=value) from None
    if zone and zone not in ("Z", "z"):
        digits = zone[1:].replace(":", "")
        shift = timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
        moment = moment - shift if zone[0] == "+" else moment + shift
    return moment


def _stored(value: Any) -> datetime | None:
    """A stored moment (``2025-09-28T21:17:35.005122``) as an aware UTC datetime."""
    match = _MOMENT.match(value.strip()) if isinstance(value, str) else None
    if match is None:
        return None
    year, month, day, hour, minute, second, fraction, _zone = match.groups()
    return datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0), int((fraction or "0").ljust(6, "0")), tzinfo=UTC)


def _day(value: Any, field: str) -> date:
    if not isinstance(value, str) or not _DAY.match(value.strip()):
        raise validation_error(f"{field} must be a date written YYYY-MM-DD.", field=field, value=value)
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise validation_error(f"{field} is not a real date.", field=field, value=value) from None


def _zone(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if text not in _ZONES:
        raise validation_error(f"{field} must be an IANA time zone this environment knows, such as America/New_York, Europe/Berlin or Asia/Tokyo.", field=field, value=value)
    return text


def _nth_weekday(year: int, month: int, weekday: int, nth: int) -> date:
    """The ``nth`` (1-based, ``-1`` = last) ``weekday`` (Monday = 0) of a month."""
    if nth > 0:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (nth - 1))
    last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _offset_minutes(zone: str, local: datetime) -> int:
    """Minutes east of UTC that ``zone`` keeps at the local wall time ``local`` (a naive datetime)."""
    standard, rule = _ZONES.get(zone, (0, None))
    year = local.year
    at = lambda day, hour: datetime(day.year, day.month, day.day) + timedelta(hours=hour)  # noqa: E731
    if rule == "US":
        summer = at(_nth_weekday(year, 3, 6, 2), 2) <= local < at(_nth_weekday(year, 11, 6, 1), 2)
    elif rule == "CA":
        # Manitoba, Alberta and British Columbia follow the US rule until March 2026 and keep summer time from then on.
        summer = local >= at(_nth_weekday(2026, 3, 6, 2), 2) or at(_nth_weekday(year, 3, 6, 2), 2) <= local < at(_nth_weekday(year, 11, 6, 1), 2)
    elif rule == "EU":
        shift = timedelta(minutes=standard)
        summer = at(_nth_weekday(year, 3, 6, -1), 1) + shift <= local < at(_nth_weekday(year, 10, 6, -1), 1) + shift + timedelta(hours=1)
    elif rule == "AU":
        summer = local >= at(_nth_weekday(year, 10, 6, 1), 2) or local < at(_nth_weekday(year, 4, 6, 1), 3)
    elif rule == "NZ":
        summer = local >= at(_nth_weekday(year, 9, 6, -1), 2) or local < at(_nth_weekday(year, 4, 6, 1), 3)
    elif rule == "EG":
        summer = at(_nth_weekday(year, 4, 4, -1), 0) <= local < at(_nth_weekday(year, 10, 3, -1), 24)
    else:
        summer = False
    return standard + (60 if summer else 0)


def _local_to_utc(zone: str, local: datetime) -> datetime:
    return (local - timedelta(minutes=_offset_minutes(zone, local))).replace(tzinfo=UTC)


# -------------------------------------------------------------------------------------------- paging
def _count(count: Any, *, default: int = 20, minimum: int = 1) -> int:
    if count is None:
        return default
    if isinstance(count, bool) or not isinstance(count, int) or not minimum <= count <= 100:
        raise validation_error(f"count must be a whole number from {minimum} to 100.", field="count", value=count)
    return count


def _token(offset: int) -> str:
    return base64.urlsafe_b64encode(f"offset:{offset}".encode("ascii")).decode("ascii").rstrip("=")


def _offset(page_token: Any) -> int:
    if page_token in (None, ""):
        return 0
    try:
        text = base64.urlsafe_b64decode(str(page_token) + "=" * (-len(str(page_token)) % 4)).decode("ascii")
        if not text.startswith("offset:"):
            raise ValueError(text)
        offset = int(text[7:])
        if offset < 0:
            raise ValueError(text)
    except (ValueError, UnicodeError):
        raise validation_error("page_token must be a next_page_token or previous_page_token returned by this tool.", field="page_token") from None
    return offset


def _collection(rows: list[Any], count: Any, page_token: Any, *, default: int = 20, minimum: int = 1) -> dict[str, Any]:
    """One page of ``rows`` in the shape of a Calendly collection."""
    size = _count(count, default=default, minimum=minimum)
    start = _offset(page_token)
    page = rows[start : start + size]
    return {
        "collection": page,
        "pagination": {
            "count": len(page),
            "total": len(rows),
            "next_page_token": _token(start + size) if size and start + size < len(rows) else None,
            "previous_page_token": _token(max(0, start - size)) if start > 0 and size else None,
        },
    }


def _sort(value: Any, allowed: dict[str, str], default: str, field: str = "sort") -> str:
    """``field:direction`` (or a list of them) as an ORDER BY fragment over the ``allowed`` fields."""
    parts = value if isinstance(value, list) else [value]
    parts = [part for part in parts if part not in (None, "")] or [default]
    clauses = []
    for part in parts:
        name, _, direction = str(part).strip().partition(":")
        direction = (direction or "asc").strip().lower()
        if name.strip() not in allowed or direction not in ("asc", "desc"):
            raise validation_error(
                f"{field} must be written field:asc or field:desc, with one of the fields: {', '.join(allowed)}.", field=field, value=value
            )
        clauses.append(f"{allowed[name.strip()]} {direction.upper()}")
    return ", ".join(clauses)


# ------------------------------------------------------------------------------- who is acting, and where
def _actor(tk) -> dict[str, Any]:
    """The acting user, their organization and their role in it (read once per call)."""
    cached = getattr(tk, "_calendly_actor", None)
    if cached is not None:
        return cached
    me = tk.get("users", tk.principal_id())
    if me is None:
        raise permission_denied("The acting user does not exist.")
    organization = me.get("current_organization")
    membership = tk.first("organization_memberships", {"user_uri": me["uri"], "organization_uri": organization}) if organization else None
    if membership is None:
        raise permission_denied("The acting user is not a member of an organization.")
    actor = {"me": me, "org": organization, "role": membership["role"], "membership": membership}
    tk._calendly_actor = actor
    return actor


def _is_admin(tk) -> bool:
    return _actor(tk)["role"] in ADMIN_ROLES and tk.principal.has(MANAGE)


def _admin(tk, what: str) -> dict[str, Any]:
    actor = _actor(tk)
    if not _is_admin(tk):
        raise permission_denied(f"Only an owner or admin of the organization can {what}.", role=actor["role"], required_roles=list(ADMIN_ROLES))
    return actor


def _same_org(tk, organization: Any, label: str) -> None:
    if organization != _actor(tk)["org"]:
        raise permission_denied(f"This {label} belongs to another organization.")


def _own_org(tk, value: Any, field: str) -> dict[str, Any]:
    """The acting user's organization, named by ``value`` (uuid or URI)."""
    ident = _ref(value, "organizations", field)
    row = tk.get("organizations", ident)
    if row is None:
        raise not_found("organization", value)
    _same_org(tk, row["uri"], "organization")
    return row


def _user(tk, value: Any, field: str = "user") -> dict[str, Any]:
    """A user of the acting user's organization (``me`` = the acting user)."""
    actor = _actor(tk)
    if isinstance(value, str) and value.strip().lower() == "me":
        return actor["me"]
    row = tk.get("users", _ref(value, "users", field))
    if row is None:
        raise not_found("user", value)
    _same_org(tk, row.get("current_organization"), "user")
    return row


def _self_or_admin(tk, user: dict[str, Any], what: str) -> None:
    actor = _actor(tk)
    if user["id"] != actor["me"]["id"] and not _is_admin(tk):
        raise permission_denied(f"Only the user themselves, an owner or an admin can {what}.", role=actor["role"])


def _user_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("users", row) or {}
    return {key: shown.get(key) for key in USER_FIELDS}


def _log(tk, namespace: str, action: str, details: dict[str, Any]) -> None:
    """An entry in the organization's activity log, written the way the stored entries are."""
    actor = _actor(tk)
    now = _now(tk)
    ident = tk.new_id("activity_log_entries")
    tk.insert("activity_log_entries", {
        "id": ident, "uri": f"{API}/activity_log_entries/{ident}", "occurred_at": now, "namespace": namespace, "action": action,
        "fully_qualified_name": f"{namespace}.{action}", "details": details, "organization": actor["org"],
        "actor_uri": actor["me"]["uri"], "actor_display_name": actor["me"]["name"], "actor_email": actor["me"]["email"],
        "actor_role": actor["role"], "created_at": now, "updated_at": now,
    })  # fmt: skip


# ======================================================================================================
# Users
# ======================================================================================================
def get_user(tk, uuid):
    return {"resource": _user_out(tk, _user(tk, uuid, "uuid"))}


def get_current_user(tk):
    return {"resource": _user_out(tk, _actor(tk)["me"])}


def create_user(tk, uri, name, slug, email, scheduling_url, timezone, avatar_url, current_organization, resource_type, locale, time_notation="12h"):
    actor = _admin(tk, "add a user")
    organization = _own_org(tk, current_organization, "current_organization")
    uri = _text(uri, "uri") or ""
    ident = uri[len(f"{API}/users/"):] if uri.startswith(f"{API}/users/") else ""
    if not _UUID.match(ident):
        raise validation_error(f"uri must be written {API}/users/<uuid> with a new lower-case uuid.", field="uri", value=uri)
    name = _text(name, "name", limit=255)
    slug = _text(slug, "slug", limit=100) or ""
    if not _SLUG.match(slug):
        raise validation_error("slug may hold lower-case letters, digits, hyphens and underscores only.", field="slug", value=slug)
    email = _email(email, "email")
    if _text(scheduling_url, "scheduling_url") != f"{SITE}/{slug}":
        raise validation_error(f"scheduling_url must be {SITE}/<slug>, here {SITE}/{slug}.", field="scheduling_url", value=scheduling_url)
    timezone = _zone(timezone, "timezone")
    time_notation = _one_of(time_notation, ("12h", "24h"), "time_notation")
    if _text(resource_type, "resource_type") != "User":
        raise validation_error("resource_type must be User.", field="resource_type", value=resource_type)
    locale = _text(locale, "locale", limit=10)
    avatar = _text(avatar_url, "avatar_url", required=False, limit=500)
    if avatar is not None and not re.match(r"^https?://\S+$", avatar):
        raise validation_error("avatar_url must be an http(s) address (or empty for no picture).", field="avatar_url", value=avatar_url)
    if tk.get("users", ident) is not None:
        raise conflict("A user with this uri already exists.", field="uri", value=uri)
    if tk.db.exists("SELECT 1 FROM users WHERE LOWER(email) = :v", v=email.lower()):
        raise conflict("A user with this e-mail address already exists.", field="email", value=email)
    if tk.db.exists("SELECT 1 FROM users WHERE LOWER(slug) = :v", v=slug.lower()):
        raise conflict("This slug is already taken by another user.", field="slug", value=slug)
    user = tk.insert("users", {
        "id": ident, "uri": uri, "name": name, "slug": slug, "email": email, "scheduling_url": f"{SITE}/{slug}", "timezone": timezone,
        "time_notation": time_notation, "avatar_url": avatar, "locale": locale, "current_organization": organization["uri"], "resource_type": "User",
    })  # fmt: skip
    member_id = tk.new_id("organization_memberships")
    membership = tk.insert("organization_memberships", {
        "id": member_id, "uri": f"{API}/organization_memberships/{member_id}", "role": "user", "user_uri": uri, "organization_uri": organization["uri"],
    })  # fmt: skip
    _log(tk, "User", "Add", {"user": email})
    return {"resource": _user_out(tk, user), "organization_membership": tk.out("organization_memberships", membership), "added_by": actor["me"]["uri"]}


def export_user(tk, uuid, access_token, format="json"):  # noqa: A002 - the published parameter name
    user = _user(tk, uuid, "uuid")
    _text(access_token, "access_token")  # accepted, never checked against anything, never stored or shown
    _self_or_admin(tk, user, "export this user")
    kind = _one_of(format, ("json", "csv", "formatted"), "format")
    data = _user_out(tk, user)
    if kind == "json":
        return {"format": "json", "user": user["uri"], "data": data}
    if kind == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(list(data))
        writer.writerow(["" if value is None else value for value in data.values()])
        return {"format": "csv", "user": user["uri"], "data": buffer.getvalue()}
    width = max(len(key) for key in data)
    lines = [f"User export: {data['name']}", "=" * (13 + len(str(data["name"])))]
    lines += [f"{key.replace('_', ' ').capitalize().ljust(width)} : {'-' if value is None else value}" for key, value in data.items()]
    return {"format": "formatted", "user": user["uri"], "data": "\n".join(lines)}


# ======================================================================================================
# Scheduled events and invitees
# ======================================================================================================
_ORG_EVENTS = "FROM scheduled_events s JOIN event_types e ON e.uri = s.event_type JOIN users u ON u.uri = e.profile_owner"
_HOSTED_BY = "EXISTS (SELECT 1 FROM json_each(s.event_memberships) j WHERE json_extract(j.value, '$.user') {test})"


def _event_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("scheduled_events", row) or {}
    location = shown.get("location")
    if isinstance(location, dict) and isinstance(location.get("data"), dict) and "password" in location["data"]:
        # The passcode of a video meeting is a secret; it is never part of a tool result.
        shown["location"] = {**location, "data": {key: value for key, value in location["data"].items() if key != "password"}}
    return shown


def _hosts(event: dict[str, Any]) -> list[str]:
    return [member.get("user") for member in _j(event.get("event_memberships"), []) if isinstance(member, dict)]


def _event_owner(tk, event: dict[str, Any]) -> dict[str, Any]:
    """The owner of the event's event type - the organization of an event is the owner's organization."""
    owner = tk.db.one("SELECT u.* FROM event_types e JOIN users u ON u.uri = e.profile_owner WHERE e.uri = :uri", uri=event["event_type"])
    if owner is None:
        raise permission_denied("This scheduled event belongs to another organization.")
    return owner


def _event(tk, value: Any, field: str = "uuid") -> dict[str, Any]:
    """A scheduled event the acting user may see: any event of the organization for owners and admins, hosted events otherwise."""
    actor = _actor(tk)
    row = tk.get("scheduled_events", _ref(value, "scheduled_events", field))
    if row is None:
        raise not_found("scheduled event", value)
    _same_org(tk, _event_owner(tk, row).get("current_organization"), "scheduled event")
    if not _is_admin(tk) and actor["me"]["uri"] not in _hosts(row):
        raise permission_denied("Only the hosts of an event, owners and admins can work with it.", role=actor["role"])
    return row


def _invitee(tk, value: Any, field: str = "invitee") -> tuple[dict[str, Any], dict[str, Any]]:
    """An invitee (by uuid or by its URI ``.../scheduled_events/<event>/invitees/<uuid>``) and its event."""
    text = _text(value, field) or ""
    event_id = None
    if "://" in text:
        match = re.match(rf"^{re.escape(API)}/scheduled_events/([^/]+)/invitees/([^/]+)/?$", text)
        if match is None:
            raise validation_error(f"{field} must be a uuid or a URI such as {API}/scheduled_events/<event uuid>/invitees/<uuid>.", field=field, value=value)
        event_id, text = match.group(1), match.group(2)
    row = tk.get("invitees", text)
    if row is None or (event_id is not None and row["event"] != f"{API}/scheduled_events/{event_id}"):
        raise not_found("invitee", value)
    return row, _event(tk, row["event"], field)


def _recount(tk, event: dict[str, Any]) -> dict[str, Any]:
    """The event's invitee counter, counted again from its invitees (the limit is kept)."""
    counter = _j(event.get("invitees_counter"), {}) or {}
    counter["total"] = tk.count("invitees", {"event": event["uri"]})
    counter["active"] = tk.count("invitees", {"event": event["uri"], "status": "active"})
    return counter


def list_events(tk, count=None, invitee_email=None, status=None, organization=None, user=None, group=None, min_start_time=None, max_start_time=None, sort=None, page_token=None):
    actor = _actor(tk)
    named = [name for name, value in (("organization", organization), ("user", user), ("group", group)) if value not in (None, "")]
    if len(named) > 1:
        raise validation_error("Give only one of organization, user and group.", fields=named)
    where = ["u.current_organization = :org"]
    params: dict[str, Any] = {"org": actor["org"]}
    if organization not in (None, ""):
        _own_org(tk, organization, "organization")
        _admin(tk, "list every event of the organization")
    elif user not in (None, ""):
        host = _user(tk, user, "user")
        _self_or_admin(tk, host, "list this user's events")
        where.append(_HOSTED_BY.format(test="= :host"))
        params["host"] = host["uri"]
    elif group not in (None, ""):
        team = _group(tk, group, "group")
        _admin(tk, "list the events of a group")
        where.append(_HOSTED_BY.format(test="IN (SELECT m.user_uri FROM group_relationships r JOIN organization_memberships m ON m.uri = r.membership_uri WHERE r.groups = :team)"))
        params["team"] = team["uri"]
    elif not _is_admin(tk):
        where.append(_HOSTED_BY.format(test="= :host"))
        params["host"] = actor["me"]["uri"]
    if status not in (None, ""):
        where.append("s.status = :status")
        params["status"] = _one_of(status, ("active", "canceled"), "status")
    if invitee_email not in (None, ""):
        where.append("EXISTS (SELECT 1 FROM invitees i WHERE i.event = s.uri AND LOWER(i.email) = :email)")
        params["email"] = _email(invitee_email, "invitee_email").lower()
    if min_start_time not in (None, ""):
        where.append("s.start_time >= :low")
        params["low"] = _stamp(_moment(min_start_time, "min_start_time"))
    if max_start_time not in (None, ""):
        where.append("s.start_time <= :high")
        params["high"] = _stamp(_moment(max_start_time, "max_start_time"))
    order = _sort(sort, {"start_time": "s.start_time"}, "start_time:asc")
    rows = tk.db.query(f"SELECT s.* {_ORG_EVENTS} WHERE {' AND '.join(where)} ORDER BY {order}, s.id", params)
    return _collection([_event_out(tk, row) for row in rows], count, page_token)


def get_event(tk, uuid):
    return {"resource": _event_out(tk, _event(tk, uuid))}


def cancel_event(tk, uuid, reason=None):
    actor = _actor(tk)
    event = _event(tk, uuid)
    reason = _text(reason, "reason", required=False, limit=10000)
    if event["status"] != "active":
        raise invalid_transition("This event is already canceled.", status=event["status"])
    owner = _event_owner(tk, event)
    now = _now(tk)
    cancellation = {"canceled_by": actor["me"]["name"], "reason": reason, "canceler_type": "host", "created_at": now}
    invitees = tk.find("invitees", {"event": event["uri"], "status": "active"})
    for invitee in invitees:
        tk.update("invitees", invitee["id"], {"status": "canceled", "cancellation": cancellation})
    tk.insert("cancellations", dict(cancellation))
    for invitee in invitees:
        body = f'Your event "{event["name"]}" has been canceled.' + (f" Reason: {reason}" if reason else "")
        tk.insert("outgoing_communications", {
            "type": "email", "to": invitee["email"], "from": "notifications@calendly.com", "subject": f"Event Canceled: {event['name']}", "body": body,
            "sender_uri": owner["uri"], "sender_email": owner["email"], "organization_uri": actor["org"], "event_type_uri": event["event_type"],
            "event_uri": event["uri"], "scheduling_url": f"{API}/event/{event['id']}", "sent_at": None, "created_at": now, "resource_type": "OutgoingCommunication",
        })  # fmt: skip
    counter = _recount(tk, event)
    updated = tk.update("scheduled_events", event["id"], {"status": "canceled", "cancellation": cancellation, "invitees_counter": counter})
    return {
        "resource": cancellation,
        "event": _event_out(tk, updated),
        "invitees_canceled": len(invitees),
        "notifications": {"recorded": len(invitees), "delivered": 0, "note": NOT_DELIVERED},
    }


def list_event_invitees(tk, event_uuid, count=None, email=None, status=None, sort=None, page_token=None):
    event = _event(tk, event_uuid, "event_uuid")
    where = ["event = :event"]
    params: dict[str, Any] = {"event": event["uri"]}
    if email not in (None, ""):
        where.append("LOWER(email) = :email")
        params["email"] = _email(email, "email").lower()
    if status not in (None, ""):
        where.append("status = :status")
        params["status"] = _one_of(status, ("active", "canceled"), "status")
    order = _sort(sort, {"created_at": "created_at"}, "created_at:asc")
    rows = tk.db.query(f"SELECT * FROM invitees WHERE {' AND '.join(where)} ORDER BY {order}, id", params)
    return _collection(tk.out_many("invitees", rows), count, page_token)


def get_event_invitee(tk, event_uuid, invitee_uuid):
    event = _event(tk, event_uuid, "event_uuid")
    invitee, owner_event = _invitee(tk, invitee_uuid, "invitee_uuid")
    if owner_event["id"] != event["id"]:
        raise not_found("invitee", invitee_uuid, event=event["uri"])
    return {"resource": tk.out("invitees", invitee)}


# ======================================================================================================
# Activity log
# ======================================================================================================
def list_activity_log_entries(tk, organization, action=None, actor=None, namespace=None, count=None, search_term=None, min_occurred_at=None, max_occurred_at=None, sort=None, page_token=None):
    home = _own_org(tk, organization, "organization")
    _admin(tk, "read the activity log")
    where = ["organization = :org"]
    params: dict[str, Any] = {"org": home["uri"]}

    def among(column: str, values: Any, name: str, convert=lambda value, _name: _text(value, _name)) -> None:
        if values in (None, "", []):
            return
        items = values if isinstance(values, list) else [values]
        marks = []
        for index, item in enumerate(items):
            params[f"{name}{index}"] = convert(item, name)
            marks.append(f":{name}{index}")
        where.append(f"{column} IN ({', '.join(marks)})")

    among("action", action, "action")
    among("namespace", namespace, "namespace")
    among("actor_uri", actor, "actor", lambda value, name: f"{API}/users/{_ref(value, 'users', name)}")
    term = _text(search_term, "search_term", required=False)
    if term:
        params["term"] = "%" + term.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        columns = ("actor_display_name", "actor_email", "namespace", "action", "fully_qualified_name", "details")
        where.append("(" + " OR ".join(f"LOWER(COALESCE({column}, '')) LIKE :term ESCAPE '\\'" for column in columns) + ")")
    if min_occurred_at not in (None, ""):
        where.append("occurred_at >= :low")
        params["low"] = _stamp(_moment(min_occurred_at, "min_occurred_at"))
    if max_occurred_at not in (None, ""):
        where.append("occurred_at <= :high")
        params["high"] = _stamp(_moment(max_occurred_at, "max_occurred_at"))
    fields = {"occurred_at": "occurred_at", "action": "action", "namespace": "namespace", "actor.display_name": "actor_display_name"}
    order = _sort(sort, fields, "occurred_at:desc")
    rows = tk.db.query(f"SELECT * FROM activity_log_entries WHERE {' AND '.join(where)} ORDER BY {order}, id", params)
    result = _collection(tk.out_many("activity_log_entries", rows), count, page_token)
    result["total_count"] = len(rows)
    result["last_event_time"] = max((row["occurred_at"] for row in rows), default=None)
    return result


# ======================================================================================================
# Busy times and no-shows
# ======================================================================================================
_NOT_CANCELED = "NOT EXISTS (SELECT 1 FROM scheduled_events s WHERE s.uri = b.event_uri AND s.status = 'canceled')"


def _range(start_time: Any, end_time: Any, *, days: int | None = 7) -> tuple[datetime, datetime]:
    start, end = _moment(start_time, "start_time"), _moment(end_time, "end_time")
    if end <= start:
        raise validation_error("end_time must be after start_time.", fields=["start_time", "end_time"])
    if days is not None and end - start > timedelta(days=days):
        raise validation_error(f"The time range must not be longer than {days} days.", fields=["start_time", "end_time"])
    return start, end


def list_user_busy_times(tk, end_time, start_time, user):
    person = _user(tk, user, "user")
    _self_or_admin(tk, person, "see this user's busy times")
    start, end = _range(start_time, end_time)
    rows = tk.db.query(
        f"SELECT b.* FROM user_busy_times b WHERE b.user_uri = :user AND b.start_time < :high AND b.end_time > :low AND {_NOT_CANCELED} ORDER BY b.start_time, b.id",
        {"user": person["uri"], "low": _stamp(start), "high": _stamp(end)},
    )
    return {"collection": tk.out_many("user_busy_times", rows)}


def create_user_busy_time(tk, type, start_time, end_time, event, user_uri, buffered_start_time=None, buffered_end_time=None):  # noqa: A002
    person = _user(tk, user_uri, "user_uri")
    _self_or_admin(tk, person, "block this user's time")
    kind = _one_of(type, ("calendly", "external", "reserved"), "type")
    start, end = _range(start_time, end_time, days=None)
    buffered_start = _moment(buffered_start_time, "buffered_start_time") if buffered_start_time not in (None, "") else start
    buffered_end = _moment(buffered_end_time, "buffered_end_time") if buffered_end_time not in (None, "") else end
    if buffered_start > start or buffered_end < end:
        raise validation_error("The buffered times must enclose the busy time: buffered_start_time at or before start_time, buffered_end_time at or after end_time.")
    event_uri = None
    if kind == "calendly":
        meeting = _event(tk, event, "event")
        if meeting["status"] != "active":
            raise invalid_transition("A canceled event does not keep anybody busy.", status=meeting["status"])
        if person["uri"] not in _hosts(meeting):
            raise validation_error("A busy time of type calendly belongs to a host of the event; this user does not host it.", field="user_uri")
        event_uri = meeting["uri"]
        if tk.first("user_busy_times", {"event_uri": event_uri, "user_uri": person["uri"]}) is not None:
            raise conflict("This user already has a busy time for this event.", event=event_uri)
    elif str(event or "").strip().lower() not in _EMPTY_WORDS:
        raise validation_error(f"A busy time of type {kind} is not tied to a Calendly event: pass an empty text for event (only type calendly names an event).", field="event")
    row = tk.insert("user_busy_times", {
        "type": kind, "start_time": _stamp(start), "end_time": _stamp(end), "buffered_start_time": _stamp(buffered_start),
        "buffered_end_time": _stamp(buffered_end), "event_uri": event_uri, "user_uri": person["uri"],
    })  # fmt: skip
    return {"resource": tk.out("user_busy_times", row)}


def _no_show(tk, value: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    row = tk.get("invitee_no_shows", _ref(value, "invitee_no_shows", "uuid"))
    if row is None:
        raise not_found("no-show record", value)
    invitee, _event_row = _invitee(tk, row["invitee"], "uuid")
    return row, invitee


def get_invitee_no_show(tk, uuid):
    row, _invitee_row = _no_show(tk, uuid)
    return {"resource": tk.out("invitee_no_shows", row)}


def create_invitee_no_show(tk, invitee):
    person, event = _invitee(tk, invitee, "invitee")
    if tk.first("invitee_no_shows", {"invitee": person["uri"]}) is not None:
        raise conflict("This invitee is already marked as a no-show.", invitee=person["uri"])
    if person["status"] != "active" or event["status"] != "active":
        raise invalid_transition("Only an active invitee of an active event can be marked as a no-show.", invitee_status=person["status"], event_status=event["status"])
    if (event.get("start_time") or "") > _now(tk):
        raise invalid_transition("An invitee can be marked as a no-show only after the event has started.", start_time=event["start_time"])
    ident = tk.new_id("invitee_no_shows")
    row = tk.insert("invitee_no_shows", {"id": ident, "uri": f"{API}/invitee_no_shows/{ident}", "invitee": person["uri"], "created_at": _now(tk)})
    tk.update("invitees", person["id"], {"no_show": {"uri": row["uri"], "created_at": row["created_at"]}})
    return {"resource": tk.out("invitee_no_shows", row)}


def delete_invitee_no_show(tk, uuid):
    row, person = _no_show(tk, uuid)
    tk.delete("invitee_no_shows", {"id": row["id"]})
    tk.update("invitees", person["id"], {"no_show": None})
    return {"deleted": True, "uri": row["uri"], "invitee": person["uri"]}


# ======================================================================================================
# Availability schedules
# ======================================================================================================
def _intervals(value: Any, field: str) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise validation_error(f"{field} must be a list of {{from, to}} times.", field=field)
    found: list[dict[str, str]] = []
    for index, item in enumerate(value):
        start = item.get("from") if isinstance(item, dict) else None
        end = item.get("to") if isinstance(item, dict) else None
        if not (isinstance(start, str) and isinstance(end, str) and _CLOCK.match(start.strip()) and _CLOCK.match(end.strip())):
            raise validation_error(f"{field}[{index}] needs from and to written HH:MM on the 24-hour clock.", field=field, value=item)
        start, end = start.strip(), end.strip()
        if start == end:
            raise validation_error(f"{field}[{index}] must end at another time than it starts.", field=field, value=item)
        found.append({"from": start, "to": end})
    plain = sorted((item["from"], item["to"]) for item in found if item["from"] < item["to"])
    if any(later[0] < earlier[1] for earlier, later in zip(plain, plain[1:], strict=False)):
        raise validation_error(f"The intervals of {field} must not overlap.", field=field)
    return found


def _rule(kind: Any, wday: Any, day: Any, intervals: Any, field: str) -> dict[str, Any]:
    """One availability rule, checked: a weekday rule names a weekday, a date rule a date."""
    kind = _one_of(kind, ("wday", "date"), f"{field}.type" if field != "rule" else "type")
    weekday = None if str(wday or "").strip().lower() in _EMPTY_WORDS else str(wday).strip().lower()
    on = None if str(day or "").strip().lower() in _EMPTY_WORDS else str(day).strip()
    if kind == "wday":
        if weekday not in WEEKDAYS:
            raise validation_error(f"A wday rule needs wday, one of: {', '.join(WEEKDAYS)}.", field="wday", value=wday)
        if on is not None:
            raise validation_error("A wday rule has no date: leave date empty.", field="date", value=day)
    else:
        if on is None:
            raise validation_error("A date rule needs date, written YYYY-MM-DD.", field="date")
        on = _day(on, "date").isoformat()
        if weekday is not None:
            raise validation_error("A date rule has no wday: leave wday empty.", field="wday", value=wday)
    return {"type": kind, "wday": weekday, "date": on, "intervals": _intervals(intervals if intervals is not None else [], "intervals")}


def _rules(value: Any, field: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise validation_error(f"{field} must be a list of rules.", field=field)
    found = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise validation_error(f"{field}[{index}] must be an object with type, wday or date, and intervals.", field=field)
        found.append(_rule(item.get("type"), item.get("wday"), item.get("date"), item.get("intervals"), f"{field}[{index}]"))
    keys = [(rule["type"], rule["wday"] or rule["date"]) for rule in found]
    if len(set(keys)) != len(keys):
        raise validation_error(f"{field} names the same weekday or date more than once.", field=field)
    return found


def _schedule_rules(tk, schedule_id: Any) -> list[dict[str, Any]]:
    rows = tk.find("availability_rules", {"schedule_id": schedule_id})
    rows.sort(key=lambda row: (row["type"] != "wday", WEEKDAYS.index(row["wday"]) if row.get("wday") in WEEKDAYS else 7, row.get("date") or "", row["id"]))
    return rows


def _schedule_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("user_availability_schedules", row) or {}
    shown["rules"] = tk.out_many("availability_rules", _schedule_rules(tk, row["id"]))
    return shown


def _schedule(tk, value: Any, field: str, what: str) -> dict[str, Any]:
    row = tk.get("user_availability_schedules", _ref(value, ("user_availability_schedule", "user_availability_schedules"), field))
    if row is None:
        raise not_found("availability schedule", value)
    owner = tk.first("users", {"uri": row["user_uri"]})
    _same_org(tk, owner.get("current_organization") if owner else None, "availability schedule")
    _self_or_admin(tk, owner, what)
    return row


def _add_rules(tk, schedule_id: Any, rules: list[dict[str, Any]]) -> None:
    for rule in rules:
        tk.insert("availability_rules", {"schedule_id": schedule_id, **rule})


def list_user_availability_schedules(tk, user):
    person = _user(tk, user, "user")
    _self_or_admin(tk, person, "see this user's availability schedules")
    rows = tk.db.query("SELECT * FROM user_availability_schedules WHERE user_uri = :user ORDER BY is_default DESC, name, id", user=person["uri"])
    return {"collection": [_schedule_out(tk, row) for row in rows]}


def get_user_availability_schedule(tk, uuid):
    return {"resource": _schedule_out(tk, _schedule(tk, uuid, "uuid", "see this availability schedule"))}


def create_user_availability_schedule(tk, uri, name, user, timezone, default, rules):
    person = _user(tk, user, "user")
    _self_or_admin(tk, person, "add an availability schedule for this user")
    uri = _text(uri, "uri") or ""
    prefix = f"{API}/user_availability_schedule/"
    ident = uri[len(prefix):] if uri.startswith(prefix) else ""
    if not _UUID.match(ident):
        raise validation_error(f"uri must be written {prefix}<uuid> with a new lower-case uuid.", field="uri", value=uri)
    name = _text(name, "name", limit=255) or ""
    timezone = _zone(timezone, "timezone")
    if not isinstance(default, bool):
        raise validation_error("default must be true or false.", field="default", value=default)
    checked = _rules(rules, "rules")
    if tk.get("user_availability_schedules", ident) is not None:
        raise conflict("An availability schedule with this uri already exists.", field="uri", value=uri)
    if tk.db.exists("SELECT 1 FROM user_availability_schedules WHERE user_uri = :user AND LOWER(name) = :name", user=person["uri"], name=name.lower()):
        raise conflict("This user already has an availability schedule with this name.", field="name", value=name)
    if default:
        for other in tk.find("user_availability_schedules", {"user_uri": person["uri"], "is_default": True}):
            tk.update("user_availability_schedules", other["id"], {"is_default": False})
    row = tk.insert("user_availability_schedules", {"id": ident, "uri": uri, "is_default": default, "name": name, "user_uri": person["uri"], "timezone": timezone})
    _add_rules(tk, ident, checked)
    return {"resource": _schedule_out(tk, row)}


def create_availability_rule(tk, schedule_id, type, wday, date, intervals):  # noqa: A002
    schedule = _schedule(tk, schedule_id, "schedule_id", "change this availability schedule")
    rule = _rule(type, wday, date, intervals, "rule")
    same = {"schedule_id": schedule["id"], "type": rule["type"], "wday": rule["wday"]} if rule["type"] == "wday" else {"schedule_id": schedule["id"], "type": "date", "date": rule["date"]}
    if tk.first("availability_rules", same) is not None:
        raise conflict(f"This schedule already has a rule for {rule['wday'] or rule['date']}.", schedule=schedule["uri"])
    row = tk.insert("availability_rules", {"schedule_id": schedule["id"], **rule})
    tk.update("user_availability_schedules", schedule["id"], {"updated_at": _now(tk)})
    return {"resource": tk.out("availability_rules", row), "schedule": schedule["uri"]}


def list_user_meeting_locations(tk, user):
    person = _user(tk, user, "user")
    _self_or_admin(tk, person, "see this user's meeting locations")
    rows = tk.db.query("SELECT * FROM meeting_locations ORDER BY kind, id")
    return {"collection": tk.out_many("meeting_locations", rows), "user": person["uri"]}


# ======================================================================================================
# Event types
# ======================================================================================================
def _event_type(tk, value: Any, field: str = "event_type", *, change: str | None = None, bookable: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    """An event type of the organization and its owner. ``change`` (what is about to be done) also checks who may do it."""
    row = tk.get("event_types", _ref(value, "event_types", field))
    if row is None:
        raise not_found("event type", value)
    owner = tk.first("users", {"uri": row["profile_owner"]})
    _same_org(tk, owner.get("current_organization") if owner else None, "event type")
    if change:
        _self_or_admin(tk, owner, change)
        if row.get("deleted_at"):
            raise invalid_transition("This event type was deleted and cannot be used any more.", deleted_at=row["deleted_at"])
    if bookable and (row.get("deleted_at") or not row.get("active")):
        raise invalid_transition("This event type is not active, so nothing can be booked on it.", active=bool(row.get("active")), deleted_at=row.get("deleted_at"))
    return row, owner


def _locations(tk, value: Any, field: str, *, positions: bool = False) -> list[dict[str, Any]]:
    """Location settings, checked against the kinds Calendly knows and the conferencing tools that are connected."""
    if not isinstance(value, list):
        raise validation_error(f"{field} must be a list of locations.", field=field)
    connected = {row["kind"]: row["connected"] for row in tk.db.query("SELECT kind, connected FROM meeting_locations")}
    found = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise validation_error(f"{field}[{index}] must be an object with a kind.", field=field)
        unknown = sorted(set(item) - {"kind", "location", "additional_info", "phone_number", "position"})
        if unknown:
            raise validation_error(f"{field}[{index}] has unknown keys: {', '.join(unknown)}. Use kind, location, additional_info, phone_number, position.", field=field)
        kind = _one_of(item.get("kind"), LOCATION_KINDS, f"{field}[{index}].kind")
        if connected.get(kind) is not None and not connected[kind]:
            raise validation_error(f"{kind} is not connected for this account (see list_user_meeting_locations); choose a connected kind.", field=field, kind=kind)
        entry: dict[str, Any] = {"kind": kind}
        if kind in ("physical", "custom", "gotomeeting_conference") or item.get("location") is not None:
            entry["location"] = _text(item.get("location"), f"{field}[{index}].location", required=kind in ("physical", "custom"), limit=255)
        entry["additional_info"] = _text(item.get("additional_info"), f"{field}[{index}].additional_info", required=False, limit=255)
        entry["phone_number"] = _text(item.get("phone_number"), f"{field}[{index}].phone_number", required=kind == "inbound_call", limit=40)
        if positions:
            position = item.get("position", index)
            if isinstance(position, bool) or not isinstance(position, int) or position < 0:
                raise validation_error(f"{field}[{index}].position must be a whole number from 0.", field=field)
            entry["position"] = position
        found.append(entry)
    return found


def _durations(duration: Any, options: Any, *, current: int | None = None) -> tuple[int | None, list[int] | None]:
    """``duration`` and ``duration_options`` checked together: 1-720 minutes, at most four different options."""
    if duration is not None and (isinstance(duration, bool) or not isinstance(duration, int) or not 1 <= duration <= 720):
        raise validation_error("duration must be a whole number of minutes from 1 to 720.", field="duration", value=duration)
    if options is not None:
        if not isinstance(options, list) or any(isinstance(item, bool) or not isinstance(item, int) or not 1 <= item <= 720 for item in options):
            raise validation_error("duration_options must be a list of whole numbers of minutes from 1 to 720.", field="duration_options", value=options)
        if len(options) > 4 or len(set(options)) != len(options):
            raise validation_error("duration_options takes at most four different durations.", field="duration_options", value=options)
        chosen = duration if duration is not None else current
        if options and chosen is not None and chosen not in options:
            if duration is None:
                duration = options[0]
            else:
                raise validation_error("duration must be one of duration_options.", field="duration", value=duration, duration_options=options)
        elif options and chosen is None:
            duration = options[0]
    return duration, options


def _slug(tk, name: str) -> str:
    """A slug for a new event type: the name in lower case with hyphens, numbered when it is taken."""
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "event"
    slug, number = base, 1
    while tk.db.exists("SELECT 1 FROM event_types WHERE slug = :slug", slug=slug):
        number += 1
        slug = f"{base}-{number}"
    return slug


def _description(text: str | None) -> dict[str, Any]:
    if text is None:
        return {"description": None, "description_plain": None, "description_html": None}
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return {"description": text, "description_plain": text, "description_html": f"<p>{escaped}</p>"}


def _event_type_fields(tk, *, name=None, description=None, duration=None, duration_options=None, locations=None, color=None, locale=None, current: dict[str, Any] | None = None) -> dict[str, Any]:
    """The checked columns an event type gets from the arguments that were given."""
    values: dict[str, Any] = {}
    if name is not None:
        values["name"] = _text(name, "name", limit=255)
    if description is not None:
        values.update(_description(_text(description, "description", required=False, limit=10000)))
    existing = _j(current.get("duration_options"), []) if current and duration_options is None else None
    length, options = _durations(duration, duration_options, current=current.get("duration") if current else None)
    if existing and length is not None and length not in existing:
        raise validation_error("duration must be one of the event type's duration_options (or pass new duration_options).", field="duration", value=length, duration_options=existing)
    if length is not None:
        values["duration"] = length
    if options is not None:
        values["duration_options"] = options
    if locations is not None:
        values["locations"] = _locations(tk, locations, "locations")
    if color is not None:
        if not isinstance(color, str) or not _COLOR.match(color.strip()):
            raise validation_error("color must be a hex colour such as #fff200.", field="color", value=color)
        values["color"] = color.strip()
    if locale is not None:
        values["locale"] = _one_of(locale, LOCALES, "locale")
    return values


def _new_event_type(tk, owner: dict[str, Any], values: dict[str, Any], *, one_off: bool = False) -> dict[str, Any]:
    """Store a new event type of ``owner`` with everything an event type in the data carries, and book it on the owner's default schedule."""
    ident = tk.new_id("event_types")
    slug = _slug(tk, values["name"])
    position = tk.db.scalar("SELECT MAX(position) FROM event_types WHERE profile_owner = :owner AND deleted_at IS NULL", owner=owner["uri"])
    row = {
        "id": ident, "uri": f"{API}/event_types/{ident}", "slug": slug, "scheduling_url": f"{SITE}/d/{ident[:4]}-{ident[4:8]}/{slug}" if one_off else f"{owner['scheduling_url']}/{slug}",
        "booking_method": "instant", "active": False, "profile_owner": owner["uri"], "resource_type": "EventType", "duration": 30, "duration_options": [],
        "kind": "solo", "pooling_type": None, "classification": "StandardEventType", "color": "#8247f5", "internal_note": None, "secret": False,
        "custom_questions": [], "deleted_at": None, "admin_managed": False, "locations": [], "position": 0 if position is None else int(position) + 1,
        "locale": "en", "profile_type": "User", "profile_name": owner["name"], **_description(None), **values,
    }  # fmt: skip
    stored = tk.insert("event_types", row)
    schedule = tk.first("user_availability_schedules", {"user_uri": owner["uri"], "is_default": True})
    if schedule is not None:
        tk.insert("event_type_availability_schedules", {"event_type": stored["uri"], "availability_setting": "host", "schedule_uri": schedule["uri"], "created_at": _now(tk)})
    _log(tk, "EventType", "Create", {"event_type": stored["name"], "duration": stored["duration"]})
    return stored


def list_users_event_types(tk, admin_managed=None, organization=None, user=None, user_availability_schedule=None, active=None, count=None, page_token=None, sort="name:asc"):
    actor = _actor(tk)
    where = ["u.current_organization = :org", "e.deleted_at IS NULL"]
    params: dict[str, Any] = {"org": actor["org"]}
    if organization not in (None, ""):
        _own_org(tk, organization, "organization")
    if user not in (None, "") or organization in (None, ""):
        person = _user(tk, user, "user") if user not in (None, "") else actor["me"]
        where.append("e.profile_owner = :owner")
        params["owner"] = person["uri"]
    if user_availability_schedule not in (None, ""):
        schedule = _schedule(tk, user_availability_schedule, "user_availability_schedule", "filter by this availability schedule")
        where.append("EXISTS (SELECT 1 FROM event_type_availability_schedules x WHERE x.event_type = e.uri AND x.schedule_uri = :schedule)")
        params["schedule"] = schedule["uri"]
    for column, value in (("active", active), ("admin_managed", admin_managed)):
        if value is not None:
            if not isinstance(value, bool):
                raise validation_error(f"{column} must be true or false.", field=column, value=value)
            where.append(f"e.{column} = :{column}")
            params[column] = int(value)
    order = _sort(sort, {"name": "e.name COLLATE NOCASE", "position": "e.position", "created_at": "e.created_at", "updated_at": "e.updated_at"}, "name:asc")
    rows = tk.db.query(f"SELECT e.* FROM event_types e JOIN users u ON u.uri = e.profile_owner WHERE {' AND '.join(where)} ORDER BY {order}, e.id", params)
    return _collection(tk.out_many("event_types", rows), count, page_token)


def get_event_type(tk, uuid):
    row, _owner = _event_type(tk, uuid, "uuid")
    return {"resource": tk.out("event_types", row)}


def create_event_type(tk, owner, name, active=False, description=None, duration=None, duration_options=None, locations=None, color=None, locale=None):
    person = _user(tk, owner, "owner")
    _self_or_admin(tk, person, "create an event type for this user")
    if not isinstance(active, bool):
        raise validation_error("active must be true or false.", field="active", value=active)
    values = _event_type_fields(tk, name=name, description=description, duration=duration, duration_options=duration_options, locations=locations, color=color, locale=locale)
    values["name"] = _text(name, "name", limit=255)
    return {"resource": tk.out("event_types", _new_event_type(tk, person, {**values, "active": active}))}


def update_event_type(tk, uuid, active=None, name=None, description=None, duration=None, duration_options=None, locations=None, color=None, locale=None):
    row, _owner = _event_type(tk, uuid, "uuid", change="change this event type")
    values = _event_type_fields(tk, name=name, description=description, duration=duration, duration_options=duration_options, locations=locations, color=color, locale=locale, current=row)
    if active is not None:
        if not isinstance(active, bool):
            raise validation_error("active must be true or false.", field="active", value=active)
        values["active"] = active
    if not values:
        raise validation_error("Give at least one field to change: active, name, description, duration, duration_options, locations, color or locale.")
    shown = tk.out("event_types", row) or {}
    changed = [key for key, value in values.items() if key not in ("description_plain", "description_html") and shown.get(key) != value]
    if not changed:
        return {"resource": shown, "changed": []}
    updated = tk.update("event_types", row["id"], values)
    _log(tk, "EventType", "Update", {"fields_changed": changed})
    return {"resource": tk.out("event_types", updated), "changed": changed}


def _one_off(tk, event_type_uri: str) -> dict[str, Any] | None:
    return tk.first("one_off_event_types", {"event_type": event_type_uri})


def list_event_type_hosts(tk, event_type, count=None, page_token=None):
    row, owner = _event_type(tk, event_type)
    hosts = [owner["uri"]]
    extra = _one_off(tk, row["uri"])
    hosts += [uri for uri in _j(extra.get("co_hosts"), []) if uri not in hosts] if extra else []
    people = [tk.first("users", {"uri": uri}) for uri in hosts]
    collection = [
        {"event_type": row["uri"], "role": "host" if index == 0 else "co_host", "user": _user_out(tk, person)}
        for index, person in enumerate(people) if person is not None
    ]  # fmt: skip
    return _collection(collection, count, page_token)


def create_one_off_event_type(tk, host, name, duration, date_setting, timezone=None, co_hosts=None, location=None):
    person = _user(tk, host, "host")
    _self_or_admin(tk, person, "create a one-off event type for this user")
    title = _text(name, "name", limit=55)
    length, _options = _durations(duration, None)
    if length is None:
        raise validation_error("duration is required.", field="duration")
    if not isinstance(date_setting, dict) or date_setting.get("type") != "date_range":
        raise validation_error("date_setting must be {type: date_range, start_date, end_date}.", field="date_setting")
    start, end = _day(date_setting.get("start_date"), "date_setting.start_date"), _day(date_setting.get("end_date"), "date_setting.end_date")
    today = _utc(tk.ctx.now()).date()
    if end < start or end < today or (end - start).days > 365:
        raise validation_error("date_setting must run from start_date to a later end_date that is not in the past, over at most 365 days.", field="date_setting", today=today.isoformat())
    zone = _zone(timezone, "timezone") if timezone not in (None, "") else person["timezone"]
    partners: list[str] = []
    for index, item in enumerate(co_hosts or []):
        partner = _user(tk, item, f"co_hosts[{index}]")
        if partner["uri"] == person["uri"] or partner["uri"] in partners:
            raise validation_error("co_hosts must name other users than the host, each once.", field="co_hosts")
        partners.append(partner["uri"])
    if len(partners) > 9:
        raise validation_error("A one-off event type takes at most nine co-hosts.", field="co_hosts")
    values: dict[str, Any] = {
        "name": title, "duration": length, "active": True, "secret": True, "classification": "AdhocEventType",
        "kind": "group" if partners else "solo", "pooling_type": "collective" if partners else None,
    }  # fmt: skip
    if location:
        if not isinstance(location, dict):
            raise validation_error("location must be an object with a kind.", field="location")
        values["locations"] = _locations(tk, [location], "location")
    stored = _new_event_type(tk, person, values, one_off=True)
    setting = tk.insert("one_off_event_types", {
        "event_type": stored["uri"], "host": person["uri"], "co_hosts": partners, "timezone": zone,
        "start_date": start.isoformat(), "end_date": end.isoformat(), "created_at": _now(tk),
    })  # fmt: skip
    resource = tk.out("event_types", stored) or {}
    resource.update({"host": person["uri"], "co_hosts": partners, "timezone": zone, "date_setting": {"type": "date_range", "start_date": setting["start_date"], "end_date": setting["end_date"]}})
    return {"resource": resource}


# ---------------------------------------------------------------------------- when an event type can be booked
def _event_type_schedules(tk, event_type_uri: str) -> list[dict[str, Any]]:
    return tk.db.query(
        "SELECT x.id AS link_id, x.availability_setting, x.created_at AS linked_at, a.* FROM event_type_availability_schedules x "
        "JOIN user_availability_schedules a ON a.uri = x.schedule_uri WHERE x.event_type = :uri ORDER BY x.created_at, x.id",
        uri=event_type_uri,
    )


def _open_windows(tk, schedule: dict[str, Any], start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    """The stretches (in UTC) between ``start`` and ``end`` in which a schedule is open.

    A date rule replaces the weekday rule of that date; times are wall-clock times in the schedule's time
    zone; an interval that ends before it starts runs past midnight.
    """
    zone = schedule["timezone"] if schedule.get("timezone") in _ZONES else "UTC"
    by_weekday: dict[str, list[dict[str, str]]] = {}
    by_date: dict[str, list[dict[str, str]]] = {}
    for rule in _schedule_rules(tk, schedule["id"]):
        target, key = (by_weekday, rule.get("wday")) if rule["type"] == "wday" else (by_date, rule.get("date"))
        if key:
            target[key] = _j(rule.get("intervals"), []) or []
    windows = []
    day = (start - timedelta(days=2)).date()
    while day <= (end + timedelta(days=1)).date():
        intervals = by_date[day.isoformat()] if day.isoformat() in by_date else by_weekday.get(WEEKDAYS[(day.weekday() + 1) % 7], [])
        for interval in intervals:
            if not (isinstance(interval, dict) and _CLOCK.match(str(interval.get("from", ""))) and _CLOCK.match(str(interval.get("to", "")))):
                continue
            opens = datetime(day.year, day.month, day.day, int(interval["from"][:2]), int(interval["from"][3:]))
            closes = datetime(day.year, day.month, day.day, int(interval["to"][:2]), int(interval["to"][3:]))
            if closes <= opens:
                closes += timedelta(days=1)
            window = (_local_to_utc(zone, opens), _local_to_utc(zone, closes))
            if window[1] > start and window[0] < end:
                windows.append(window)
        day += timedelta(days=1)
    return windows


def list_event_type_available_times(tk, event_type, start_time, end_time):
    row, owner = _event_type(tk, event_type, bookable=True)
    start, end = _range(start_time, end_time)
    now = _utc(tk.ctx.now())
    if start < now:
        raise validation_error("start_time must not be in the past.", field="start_time", now=_zulu(now))
    length = timedelta(minutes=int(row["duration"]))
    step = length if length <= timedelta(minutes=30) else timedelta(minutes=30)
    hosts = [owner["uri"]]
    one_off = _one_off(tk, row["uri"])
    schedules = _event_type_schedules(tk, row["uri"])
    windows = [window for schedule in schedules for window in _open_windows(tk, schedule, start, end)]
    if one_off:
        hosts += [uri for uri in _j(one_off.get("co_hosts"), []) if uri not in hosts]
        zone = one_off["timezone"] if one_off.get("timezone") in _ZONES else "UTC"
        first, last = date.fromisoformat(one_off["start_date"]), date.fromisoformat(one_off["end_date"]) + timedelta(days=1)
        low = _local_to_utc(zone, datetime(first.year, first.month, first.day))
        high = _local_to_utc(zone, datetime(last.year, last.month, last.day))
        windows = [(max(opens, low), min(closes, high)) for opens, closes in windows if closes > low and opens < high]
    marks = ", ".join(f":host{index}" for index in range(len(hosts)))
    busy = [
        (_stored(item["buffered_start_time"] or item["start_time"]), _stored(item["buffered_end_time"] or item["end_time"]))
        for item in tk.db.query(
            f"SELECT b.* FROM user_busy_times b WHERE b.user_uri IN ({marks}) AND b.end_time > :low AND b.start_time < :high AND {_NOT_CANCELED}",
            {**{f"host{index}": uri for index, uri in enumerate(hosts)}, "low": _stamp(start - timedelta(days=1)), "high": _stamp(end + timedelta(days=1))},
        )
    ]
    starts: set[datetime] = set()
    for opens, closes in windows:
        slot = opens
        while slot + length <= closes:
            if start <= slot < end and not any(taken[0] and taken[1] and taken[0] < slot + length and taken[1] > slot for taken in busy):
                starts.add(slot)
            slot += step
    collection = [{"status": "available", "start_time": _zulu(slot), "scheduling_url": f"{row['scheduling_url']}/{_zulu(slot)}"} for slot in sorted(starts)]
    return {"collection": collection, "event_type": row["uri"], "duration": int(row["duration"]), "schedules": [schedule["uri"] for schedule in schedules]}


def list_event_type_availability_schedules(tk, event_type, count=None, page_token=None, sort=None):
    row, _owner = _event_type(tk, event_type)
    order = _sort(sort, {"created_at": "x.created_at"}, "created_at:asc")
    links = tk.db.query(f"SELECT x.* FROM event_type_availability_schedules x WHERE x.event_type = :uri ORDER BY {order}, x.id", uri=row["uri"])
    collection = []
    for link in links:
        shown = tk.out("event_type_availability_schedules", link) or {}
        schedule = tk.first("user_availability_schedules", {"uri": link["schedule_uri"]})
        shown["schedule"] = _schedule_out(tk, schedule) if schedule else None
        collection.append(shown)
    return _collection(collection, count, page_token)


def update_event_type_availability_schedule(tk, event_type, availability_rule, availability_setting=None):
    row, owner = _event_type(tk, event_type, change="change the availability of this event type")
    if not isinstance(availability_rule, dict) or "rules" not in availability_rule:
        raise validation_error("availability_rule must be an object with rules (and optionally timezone).", field="availability_rule")
    unknown = sorted(set(availability_rule) - {"timezone", "rules"})
    if unknown:
        raise validation_error(f"availability_rule has unknown keys: {', '.join(unknown)}. Use timezone and rules.", field="availability_rule")
    rules = _rules(availability_rule["rules"], "availability_rule.rules")
    links = _event_type_schedules(tk, row["uri"])
    setting = _one_of(availability_setting, ("host", "all"), "availability_setting") if availability_setting not in (None, "") else (links[0]["availability_setting"] if links else "host")
    zone = _zone(availability_rule["timezone"], "availability_rule.timezone") if availability_rule.get("timezone") not in (None, "") else (links[0]["timezone"] if links else owner["timezone"])
    now = _now(tk)
    own = None
    if len(links) == 1 and not links[0]["is_default"] and not tk.db.exists(
        "SELECT 1 FROM event_type_availability_schedules WHERE schedule_uri = :uri AND event_type != :event", uri=links[0]["uri"], event=row["uri"]
    ):
        own = links[0]  # the event type already has a schedule of its own: change it in place
    if own is not None:
        tk.delete("availability_rules", {"schedule_id": own["id"]})
        _add_rules(tk, own["id"], rules)
        schedule = tk.update("user_availability_schedules", own["id"], {"timezone": zone, "updated_at": now})
        tk.db.update("event_type_availability_schedules", {"availability_setting": setting}, {"id": own["link_id"]})
    else:
        # The schedules a user keeps are shared by their event types, so the event type gets a schedule of its own.
        ident = tk.new_id("user_availability_schedules")
        base, name, number = f"{row['name']} hours", f"{row['name']} hours", 1
        while tk.db.exists("SELECT 1 FROM user_availability_schedules WHERE user_uri = :user AND LOWER(name) = :name", user=owner["uri"], name=name.lower()):
            number += 1
            name = f"{base} ({number})"
        schedule = tk.insert("user_availability_schedules", {
            "id": ident, "uri": f"{API}/user_availability_schedule/{ident}", "is_default": False, "name": name, "user_uri": owner["uri"], "timezone": zone,
        })  # fmt: skip
        _add_rules(tk, ident, rules)
        tk.delete("event_type_availability_schedules", {"event_type": row["uri"]})
        tk.insert("event_type_availability_schedules", {"event_type": row["uri"], "availability_setting": setting, "schedule_uri": schedule["uri"], "created_at": now})
    tk.update("event_types", row["id"], {"updated_at": now})
    return {"resource": {"event_type": row["uri"], "availability_setting": setting, "schedule": _schedule_out(tk, schedule)}}


# ======================================================================================================
# Scheduling links and shares
# ======================================================================================================
def _new_link(tk, event_type: dict[str, Any]) -> dict[str, Any]:
    ident = tk.new_id("scheduling_links")
    return tk.insert("scheduling_links", {
        "id": ident, "booking_url": f"{SITE}/d/{ident[:4]}-{ident[4:8]}/{event_type['slug']}", "owner": event_type["uri"], "owner_type": "EventType", "max_event_count": 1,
    })  # fmt: skip


def create_single_use_scheduling_link(tk, owner, max_event_count, owner_type="EventType"):
    if owner_type != "EventType":
        raise validation_error("owner_type must be EventType.", field="owner_type", value=owner_type)
    if isinstance(max_event_count, bool) or max_event_count != 1:
        raise validation_error("max_event_count must be 1: a single-use link books one event.", field="max_event_count", value=max_event_count)
    row, _owner = _event_type(tk, owner, "owner", change="create a scheduling link for this event type", bookable=True)
    link = _new_link(tk, row)
    return {"resource": {"booking_url": link["booking_url"], "owner": link["owner"], "owner_type": link["owner_type"]}, "scheduling_link": tk.out("scheduling_links", link)}


def create_share(tk, event_type, name=None, duration=None, duration_options=None, period_type=None, start_date=None, end_date=None, max_booking_time=None, hide_location=None, location_configurations=None, availability_rule=None):
    row, owner = _event_type(tk, event_type, change="share this event type", bookable=True)
    title = _text(name, "name", required=False, limit=55) or row["name"]
    allowed = _j(row.get("duration_options"), []) or []
    length, options = _durations(duration, duration_options)
    length = length if length is not None else int(row["duration"])
    if options is None:
        if allowed and length not in allowed and length != row["duration"]:
            raise validation_error("duration must be one of the event type's duration options.", field="duration", value=length, duration_options=allowed)
        options = [length]
    elif not options:
        options = [length]
    period = _one_of(period_type, PERIOD_TYPES, "period_type") if period_type not in (None, "") else "unlimited"
    first = last = booking = None
    if period == "fixed":
        if start_date in (None, "") or end_date in (None, ""):
            raise validation_error("period_type fixed needs start_date and end_date.", fields=["start_date", "end_date"])
        first, last = _day(start_date, "start_date"), _day(end_date, "end_date")
        if last < first:
            raise validation_error("end_date must not be before start_date.", fields=["start_date", "end_date"])
    elif start_date not in (None, "") or end_date not in (None, ""):
        raise validation_error("start_date and end_date belong to period_type fixed only.", fields=["start_date", "end_date"])
    if period in ("moving", "available_moving"):
        if isinstance(max_booking_time, bool) or not isinstance(max_booking_time, int) or max_booking_time < 1:
            raise validation_error(f"period_type {period} needs max_booking_time, a whole number of days from 1.", field="max_booking_time", value=max_booking_time)
        booking = max_booking_time
    elif max_booking_time is not None:
        raise validation_error("max_booking_time belongs to period_type moving and available_moving only.", field="max_booking_time")
    if hide_location is not None and not isinstance(hide_location, bool):
        raise validation_error("hide_location must be true or false.", field="hide_location", value=hide_location)
    if location_configurations:
        places = _locations(tk, location_configurations, "location_configurations", positions=True)
    else:
        places = [{"kind": item.get("kind"), "location": item.get("location"), "additional_info": item.get("additional_info"), "phone_number": item.get("phone_number"), "position": index}
                  for index, item in enumerate(_j(row.get("locations"), []) or []) if isinstance(item, dict)]  # fmt: skip
    if availability_rule:
        if not isinstance(availability_rule, dict):
            raise validation_error("availability_rule must be an object with timezone and rules.", field="availability_rule")
        schedules = _event_type_schedules(tk, row["uri"])
        zone = _zone(availability_rule["timezone"], "availability_rule.timezone") if availability_rule.get("timezone") not in (None, "") else (schedules[0]["timezone"] if schedules else owner["timezone"])
        availability = {"timezone": zone, "rules": _rules(availability_rule.get("rules") or [], "availability_rule.rules")}
    else:
        schedules = _event_type_schedules(tk, row["uri"])
        availability = None
        if schedules:
            rules = [{"type": rule["type"], "wday": rule.get("wday"), "date": rule.get("date"), "intervals": _j(rule.get("intervals"), [])} for rule in _schedule_rules(tk, schedules[0]["id"])]
            availability = {"timezone": schedules[0]["timezone"], "rules": rules}
    position = tk.db.scalar("SELECT MAX(position) FROM shares WHERE event_type = :uri", uri=row["uri"])
    share = tk.insert("shares", {
        "event_type": row["uri"], "name": title, "duration": length, "duration_options": options, "period_type": period,
        "start_date": first.isoformat() if first else None, "end_date": last.isoformat() if last else None, "max_booking_time": booking,
        "hide_location": bool(hide_location), "position": 0 if position is None else int(position) + 1,
        "kind": places[0]["kind"] if places else None, "locations": places, "availability_rule": availability,
    })  # fmt: skip
    link = _new_link(tk, row)
    return {"resource": {"share": tk.out("shares", share), "scheduling_links": [{"booking_url": link["booking_url"], "owner": link["owner"], "owner_type": link["owner_type"]}]}}


# ======================================================================================================
# Webhook subscriptions
# ======================================================================================================
def _group(tk, value: Any, field: str = "group") -> dict[str, Any]:
    row = tk.get("groups", _ref(value, "groups", field))
    if row is None:
        raise not_found("group", value)
    _same_org(tk, row["organization"], "group")
    return row


def _webhook_scope(tk, organization: Any, scope: Any, user: Any, group: Any, what: str) -> dict[str, Any]:
    """What a webhook subscription listens to: the organization, one user or one group - and whether the acting user may use it."""
    home = _own_org(tk, organization, "organization")
    scope = _one_of(scope, WEBHOOK_SCOPES, "scope")
    target: dict[str, Any] = {"organization": home["uri"], "scope": scope, "user": None, "group": None}
    if scope == "user":
        if user in (None, ""):
            raise validation_error("scope user needs user, the URI of the user.", field="user")
        person = _user(tk, user, "user")
        _self_or_admin(tk, person, what)
        target["user"] = person["uri"]
    elif user not in (None, ""):
        raise validation_error("user belongs to scope user only.", field="user")
    if scope == "group":
        if group in (None, ""):
            raise validation_error("scope group needs group, the URI of the group.", field="group")
        target["group"] = _group(tk, group, "group")["uri"]
    elif group not in (None, ""):
        raise validation_error("group belongs to scope group only.", field="group")
    if scope != "user":
        _admin(tk, what)
    return target


def _webhook(tk, value: Any, what: str) -> dict[str, Any]:
    actor = _actor(tk)
    row = tk.get("webhook_subscriptions", _ref(value, "webhook_subscriptions", "webhook_uuid"))
    if row is None:
        raise not_found("webhook subscription", value)
    _same_org(tk, row["organization"], "webhook subscription")
    if not _is_admin(tk) and actor["me"]["uri"] not in (row.get("user") if row["scope"] == "user" else None, row.get("creator")):
        raise permission_denied(f"Only its creator, the user it listens to, an owner or an admin can {what}.", role=actor["role"])
    return row


def get_webhook_subscription(tk, webhook_uuid):
    return {"resource": tk.out("webhook_subscriptions", _webhook(tk, webhook_uuid, "see this webhook subscription"))}


def list_webhook_subscriptions(tk, organization, scope, count=None, group=None, user=None, page_token=None, sort=None):
    target = _webhook_scope(tk, organization, scope, user, group, "list these webhook subscriptions")
    where = ["organization = :organization", "scope = :scope"]
    params: dict[str, Any] = {"organization": target["organization"], "scope": target["scope"]}
    for column in ("user", "group"):
        if target[column]:
            where.append(f'"{column}" = :{column}')
            params[column] = target[column]
    order = _sort(sort, {"created_at": "created_at"}, "created_at:asc")
    rows = tk.db.query(f"SELECT * FROM webhook_subscriptions WHERE {' AND '.join(where)} ORDER BY {order}, uuid", params)
    return _collection(tk.out_many("webhook_subscriptions", rows), count, page_token)


def create_webhook_subscription(tk, url, events, organization, scope, user=None, group=None, signing_key=None):
    actor = _actor(tk)
    target = _webhook_scope(tk, organization, scope, user, group, "create this webhook subscription")
    address = _text(url, "url", limit=2000) or ""
    if not re.match(r"^https://[^\s/]+\.[^\s/]+(/\S*)?$", address):
        raise validation_error("url must be an https address.", field="url", value=url)
    if not isinstance(events, list) or not events:
        raise validation_error(f"events must name at least one of: {', '.join(WEBHOOK_EVENTS)}.", field="events")
    names = [_one_of(item, WEBHOOK_EVENTS, "events") for item in events]
    if len(set(names)) != len(names):
        raise validation_error("events names the same event more than once.", field="events")
    if "routing_form_submission.created" in names and target["scope"] != "organization":
        raise validation_error("routing_form_submission.created can be subscribed to with scope organization only.", field="events")
    if signing_key is not None:
        _text(signing_key, "signing_key")  # a secret: checked for presence, never stored and never shown
    same = {"callback_url": address, "organization": target["organization"], "scope": target["scope"], "user": target["user"], "group": target["group"]}
    if tk.first("webhook_subscriptions", same) is not None:
        raise conflict("A webhook subscription with this url already exists for this scope.", url=address, scope=target["scope"])
    ident = tk.new_id("webhook_subscriptions")
    row = tk.insert("webhook_subscriptions", {
        "uuid": ident, "uri": f"{API}/webhook_subscriptions/{ident}", "callback_url": address, "retry_started_at": None, "state": "active",
        "events": names, "scope": target["scope"], "organization": target["organization"], "user": target["user"], "group": target["group"],
        "creator": actor["me"]["uri"],
    })  # fmt: skip
    note = NOT_DELIVERED + (" The signing key was accepted and is not kept, because nothing is ever signed here." if signing_key is not None else "")
    return {"resource": tk.out("webhook_subscriptions", row), "note": note}


def delete_webhook_subscription(tk, webhook_uuid):
    row = _webhook(tk, webhook_uuid, "delete this webhook subscription")
    tk.delete("webhook_subscriptions", {"uuid": row["uuid"]})
    return {"deleted": True, "uri": row["uri"], "callback_url": row["callback_url"]}


def get_sample_webhook_data(tk, event, organization, scope, user=None, group=None):
    actor = _actor(tk)
    name = _one_of(event, WEBHOOK_EVENTS, "event")
    target = _webhook_scope(tk, organization, scope, user, group, "read sample data for this scope")
    if name == "routing_form_submission.created" and target["scope"] != "organization":
        raise validation_error("routing_form_submission.created exists for scope organization only.", field="scope")
    params: dict[str, Any] = {"org": target["organization"]}
    hosted = ""
    if target["scope"] == "user":
        hosted = " AND " + _HOSTED_BY.format(test="= :host")
        params["host"] = target["user"]
    elif target["scope"] == "group":
        hosted = " AND " + _HOSTED_BY.format(test="IN (SELECT m.user_uri FROM group_relationships r JOIN organization_memberships m ON m.uri = r.membership_uri WHERE r.groups = :team)")
        params["team"] = target["group"]
    in_scope = f"JOIN scheduled_events s ON s.uri = i.event JOIN event_types e ON e.uri = s.event_type JOIN users u ON u.uri = e.profile_owner WHERE u.current_organization = :org{hosted}"
    created_at = None
    if name == "routing_form_submission.created":
        found = tk.db.one(
            "SELECT x.* FROM routing_form_submissions x JOIN routing_forms f ON f.id = x.routing_form_uuid WHERE f.organization = :org ORDER BY x.created_at DESC, x.id LIMIT 1", params
        )
        payload = _submission_out(tk, found) if found else None
        created_at = found["created_at"] if found else None
    elif name.startswith("invitee_no_show."):
        found = tk.db.one(f"SELECT n.*, i.id AS invitee_id FROM invitee_no_shows n JOIN invitees i ON i.uri = n.invitee {in_scope} ORDER BY n.created_at DESC, n.id LIMIT 1", params)
        payload = None
        if found:
            invitee = tk.get("invitees", found["invitee_id"])
            payload = {**(tk.out("invitees", invitee) or {}), "scheduled_event": _event_out(tk, tk.first("scheduled_events", {"uri": invitee["event"]}))}
            created_at = found["created_at"]
    else:
        status = "active" if name == "invitee.created" else "canceled"
        found = tk.db.one(f"SELECT i.* FROM invitees i {in_scope} AND i.status = :status ORDER BY i.created_at DESC, i.id LIMIT 1", {**params, "status": status})
        payload = {**(tk.out("invitees", found) or {}), "scheduled_event": _event_out(tk, tk.first("scheduled_events", {"uri": found["event"]}))} if found else None
        created_at = (found["created_at"] if status == "active" else found["updated_at"]) if found else None
    if payload is None:
        raise not_found("record to build a sample from", name, scope=target["scope"], reason="The data of this scope holds no record that such a webhook would report.")
    return {
        "event": name, "created_at": created_at, "created_by": actor["me"]["uri"], "payload": payload,
        "note": "A sample built from the most recent matching record of this scope. Nothing was sent to any address.",
    }  # fmt: skip


# ======================================================================================================
# Data compliance
# ======================================================================================================
def _forget_invitees(tk, invitees: list[dict[str, Any]]) -> dict[str, int]:
    """Remove invitees and what hangs on them: no-show records, links from routing form submissions and from rescheduled invitees."""
    counts = {"invitees": 0, "no_shows": 0}
    for invitee in invitees:
        counts["no_shows"] += tk.delete("invitee_no_shows", {"invitee": invitee["uri"]})
        tk.db.execute("UPDATE routing_form_submissions SET submitter = NULL, submitter_type = NULL WHERE submitter = :uri", uri=invitee["uri"])
        tk.db.execute("UPDATE invitees SET old_invitee = NULL WHERE old_invitee = :uri", uri=invitee["uri"])
        tk.db.execute("UPDATE invitees SET new_invitee = NULL WHERE new_invitee = :uri", uri=invitee["uri"])
        counts["invitees"] += tk.delete("invitees", {"id": invitee["id"]})
    return counts


def delete_invitee_data(tk, emails):
    actor = _admin(tk, "delete invitee data")
    if not isinstance(emails, list) or not emails:
        raise validation_error("emails must name at least one e-mail address.", field="emails")
    wanted = sorted({_email(item, "emails").lower() for item in emails})
    counts = {"invitees": 0, "no_shows": 0, "communications": 0, "event_guests": 0}
    found: list[str] = []
    events: dict[str, dict[str, Any]] = {}
    for address in wanted:
        rows = tk.db.query(f"SELECT s.* {_ORG_EVENTS} WHERE u.current_organization = :org AND EXISTS (SELECT 1 FROM invitees i WHERE i.event = s.uri AND LOWER(i.email) = :email)", {"org": actor["org"], "email": address})
        invitees = tk.db.query(
            f"SELECT i.* FROM invitees i WHERE LOWER(i.email) = :email AND i.event IN (SELECT s.uri {_ORG_EVENTS} WHERE u.current_organization = :org) ORDER BY i.id",
            {"org": actor["org"], "email": address},
        )
        removed = _forget_invitees(tk, invitees)
        counts["invitees"] += removed["invitees"]
        counts["no_shows"] += removed["no_shows"]
        messages = tk.db.execute('DELETE FROM outgoing_communications WHERE organization_uri = :org AND LOWER("to") = :email', {"org": actor["org"], "email": address})
        counts["communications"] += int(messages or 0)
        guests = 0
        for event in tk.db.query(f"SELECT s.* {_ORG_EVENTS} WHERE u.current_organization = :org AND LOWER(s.event_guests) LIKE :like", {"org": actor["org"], "like": f"%{address}%"}):
            kept = [guest for guest in _j(event.get("event_guests"), []) if not (isinstance(guest, dict) and str(guest.get("email", "")).lower() == address)]
            dropped = len(_j(event.get("event_guests"), [])) - len(kept)
            if dropped:
                tk.db.update("scheduled_events", {"event_guests": json.dumps(kept)}, {"id": event["id"]})
                guests += dropped
                rows.append(event)
        counts["event_guests"] += guests
        events.update({row["id"]: row for row in rows})
        if invitees or messages or guests:
            found.append(address)
    for event in events.values():
        tk.db.update("scheduled_events", {"invitees_counter": json.dumps(_recount(tk, event))}, {"id": event["id"]})
    return {"deleted": counts, "emails_with_data": found, "emails_without_data": [address for address in wanted if address not in found], "events_touched": len(events)}


def delete_scheduled_event_data(tk, start_time, end_time):
    actor = _admin(tk, "delete scheduled event data")
    start, end = _range(start_time, end_time, days=None)
    now = _utc(tk.ctx.now())
    if end > now:
        raise validation_error("The time range must lie in the past: end_time must not be after the current time.", field="end_time", now=_zulu(now))
    if end - start > timedelta(days=731):
        raise validation_error("The time range must not be longer than 24 months.", fields=["start_time", "end_time"])
    events = tk.db.query(
        f"SELECT s.* {_ORG_EVENTS} WHERE u.current_organization = :org AND s.start_time >= :low AND s.start_time <= :high ORDER BY s.start_time, s.id",
        {"org": actor["org"], "low": _stamp(start), "high": _stamp(end)},
    )
    counts = {"events": 0, "invitees": 0, "no_shows": 0, "busy_times": 0, "communications": 0, "cancellations": 0}
    for event in events:
        removed = _forget_invitees(tk, tk.find("invitees", {"event": event["uri"]}))
        counts["invitees"] += removed["invitees"]
        counts["no_shows"] += removed["no_shows"]
        counts["busy_times"] += tk.delete("user_busy_times", {"event_uri": event["uri"]})
        counts["communications"] += tk.delete("outgoing_communications", {"event_uri": event["uri"]})
        cancellation = _j(event.get("cancellation"))
        if isinstance(cancellation, dict) and cancellation.get("created_at"):
            match = tk.first("cancellations", {"canceled_by": cancellation.get("canceled_by"), "reason": cancellation.get("reason"), "created_at": cancellation["created_at"]})
            if match is not None:
                counts["cancellations"] += tk.delete("cancellations", {"id": match["id"]})
        counts["events"] += tk.delete("scheduled_events", {"id": event["id"]})
    return {"deleted": counts, "start_time": _stamp(start), "end_time": _stamp(end)}


# ======================================================================================================
# Organization, groups, invitations, memberships
# ======================================================================================================
def get_organization(tk, uuid):
    return {"resource": tk.out("organizations", _own_org(tk, uuid, "uuid"))}


def get_group(tk, group_uuid):
    return {"resource": tk.out("groups", _group(tk, group_uuid, "group_uuid"))}


def list_groups(tk, organization, count=None, page_token=None):
    home = _own_org(tk, organization, "organization")
    rows = tk.db.query("SELECT * FROM groups WHERE organization = :org ORDER BY name COLLATE NOCASE, id", org=home["uri"])
    return _collection(tk.out_many("groups", rows), count, page_token)


def get_group_relationship(tk, uuid):
    row = tk.get("group_relationships", _ref(uuid, "group_relationships", "uuid"))
    if row is None:
        raise not_found("group relationship", uuid)
    _same_org(tk, row["organization"], "group relationship")
    return {"resource": tk.out("group_relationships", row)}


def list_group_relationships(tk, organization=None, group=None, owner=None, count=None, page_token=None):
    actor = _actor(tk)
    where = ["organization = :org"]
    params: dict[str, Any] = {"org": actor["org"]}
    if organization not in (None, ""):
        _own_org(tk, organization, "organization")
    if group not in (None, ""):
        where.append("groups = :team")
        params["team"] = _group(tk, group, "group")["uri"]
    if owner not in (None, ""):
        where.append("membership_uri = :owner")
        params["owner"] = _membership(tk, owner, "owner")["uri"]
    rows = tk.db.query(f"SELECT * FROM group_relationships WHERE {' AND '.join(where)} ORDER BY groups, created_at, id", params)
    return _collection(tk.out_many("group_relationships", rows), count, page_token)


def _invitation(tk, org_uuid: Any, uuid: Any) -> dict[str, Any]:
    home = _own_org(tk, org_uuid, "org_uuid")
    _admin(tk, "work with the organization's invitations")
    text = _text(uuid, "uuid") or ""
    if "://" in text:
        prefix = f"{home['uri']}/invitations/"
        if not text.startswith(prefix):
            raise validation_error(f"uuid must be a uuid or a URI such as {prefix}<uuid>.", field="uuid", value=uuid)
        text = text[len(prefix):].rstrip("/")
    row = tk.get("organization_invitations", text)
    if row is None or row["organization_uri"] != home["uri"]:
        raise not_found("organization invitation", uuid)
    return row


def get_organization_invitation(tk, org_uuid, uuid):
    return {"resource": tk.out("organization_invitations", _invitation(tk, org_uuid, uuid))}


def list_organization_invitations(tk, uuid, count=None, email=None, page_token=None, sort=None, status=None):
    home = _own_org(tk, uuid, "uuid")
    _admin(tk, "list the organization's invitations")
    where = ["organization_uri = :org"]
    params: dict[str, Any] = {"org": home["uri"]}
    if email not in (None, ""):
        where.append("LOWER(email) = :email")
        params["email"] = _email(email, "email").lower()
    if status not in (None, ""):
        where.append("status = :status")
        params["status"] = _one_of(status, ("pending", "accepted", "declined"), "status")
    order = _sort(sort, {"created_at": "created_at"}, "created_at:asc")
    rows = tk.db.query(f"SELECT * FROM organization_invitations WHERE {' AND '.join(where)} ORDER BY {order}, id", params)
    return _collection(tk.out_many("organization_invitations", rows), count, page_token)


def invite_user_to_organization(tk, org_uuid, email):
    home = _own_org(tk, org_uuid, "org_uuid")
    _admin(tk, "invite people to the organization")
    address = _email(email, "email")
    if tk.db.exists("SELECT 1 FROM users WHERE LOWER(email) = :email AND current_organization = :org", email=address.lower(), org=home["uri"]):
        raise conflict("This person is already a member of the organization.", email=address)
    if tk.db.exists("SELECT 1 FROM organization_invitations WHERE LOWER(email) = :email AND organization_uri = :org AND status = 'pending'", email=address.lower(), org=home["uri"]):
        raise conflict("This person already has a pending invitation to the organization.", email=address)
    ident = tk.new_id("organization_invitations")
    now = _now(tk)
    row = tk.insert("organization_invitations", {
        "id": ident, "uri": f"{home['uri']}/invitations/{ident}", "organization_uri": home["uri"], "email": address, "status": "pending",
        "created_at": now, "updated_at": now, "last_sent_at": now, "user": None,
    })  # fmt: skip
    return {"resource": tk.out("organization_invitations", row), "note": NOT_DELIVERED}


def revoke_organization_invitation(tk, org_uuid, uuid):
    row = _invitation(tk, org_uuid, uuid)
    if row["status"] != "pending":
        raise invalid_transition(f"Only a pending invitation can be revoked; this one is {row['status']}.", status=row["status"])
    tk.delete("organization_invitations", {"id": row["id"]})
    return {"revoked": True, "uri": row["uri"], "email": row["email"]}


def _membership(tk, value: Any, field: str = "uuid") -> dict[str, Any]:
    row = tk.get("organization_memberships", _ref(value, "organization_memberships", field))
    if row is None:
        raise not_found("organization membership", value)
    _same_org(tk, row["organization_uri"], "organization membership")
    return row


def _membership_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("organization_memberships", row) or {}
    person = tk.first("users", {"uri": row["user_uri"]})
    shown["user"] = _user_out(tk, person) if person else None
    return shown


def get_organization_membership(tk, uuid):
    return {"resource": _membership_out(tk, _membership(tk, uuid))}


def list_organization_memberships(tk, count=None, email=None, organization=None, page_token=None, user=None, role=None):
    actor = _actor(tk)
    where = ["m.organization_uri = :org"]
    params: dict[str, Any] = {"org": actor["org"]}
    if organization not in (None, ""):
        _own_org(tk, organization, "organization")
    if user not in (None, ""):
        where.append("m.user_uri = :user")
        params["user"] = _user(tk, user, "user")["uri"]
    if email not in (None, ""):
        where.append("LOWER(u.email) = :email")
        params["email"] = _email(email, "email").lower()
    if role not in (None, ""):
        where.append("m.role = :role")
        params["role"] = _one_of(role, ("owner", "admin", "user"), "role")
    rows = tk.db.query(
        f"SELECT m.* FROM organization_memberships m JOIN users u ON u.uri = m.user_uri WHERE {' AND '.join(where)} "
        "ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, u.name COLLATE NOCASE, m.id",
        params,
    )
    return _collection([_membership_out(tk, row) for row in rows], count, page_token, minimum=0)


def remove_user_from_organization(tk, uuid):
    actor = _admin(tk, "remove a member from the organization")
    row = _membership(tk, uuid)
    if row["role"] == "owner":
        raise permission_denied("The owner of an organization cannot be removed.", role=row["role"])
    if row["id"] == actor["membership"]["id"]:
        raise permission_denied("You cannot remove yourself from the organization.")
    if row["role"] == "admin" and actor["role"] != "owner":
        raise permission_denied("Only the owner can remove an admin.", role=actor["role"])
    person = tk.first("users", {"uri": row["user_uri"]})
    groups = tk.find("group_relationships", {"membership_uri": row["uri"]})
    for link in groups:
        tk.db.execute("UPDATE groups SET member_count = MAX(COALESCE(member_count, 0) - 1, 0) WHERE uri = :uri", uri=link["groups"])
    tk.delete("group_relationships", {"membership_uri": row["uri"]})
    webhooks = tk.db.execute('DELETE FROM webhook_subscriptions WHERE organization = :org AND scope = \'user\' AND "user" = :user', {"org": row["organization_uri"], "user": row["user_uri"]})
    tk.delete("organization_memberships", {"id": row["id"]})
    if person is not None:
        tk.update("users", person["id"], {"current_organization": None})
    return {
        "removed": True, "membership": row["uri"], "user": row["user_uri"], "group_relationships_removed": len(groups), "webhook_subscriptions_removed": int(webhooks or 0),
        "note": "The user keeps their account, event types and schedules, but is outside the organization now.",
    }  # fmt: skip


# ======================================================================================================
# Routing forms and outgoing communications
# ======================================================================================================
def _form_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("routing_forms", row) or {}
    questions = tk.db.query("SELECT * FROM routing_form_questions WHERE routing_form_id = :form ORDER BY created_at, id", form=row["id"])
    shown["questions"] = tk.out_many("routing_form_questions", questions)
    return shown


def _form(tk, value: Any, field: str) -> dict[str, Any]:
    row = tk.get("routing_forms", _ref(value, "routing_forms", field))
    if row is None:
        raise not_found("routing form", value)
    _same_org(tk, row["organization"], "routing form")
    return row


def _submission_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = tk.out("routing_form_submissions", row) or {}
    shown["routing_form"] = f"{API}/routing_forms/{row['routing_form_uuid']}"
    answers = tk.db.query("SELECT * FROM routing_form_submission_answers WHERE submission_id = :submission ORDER BY created_at, id", submission=row["id"])
    shown["questions_and_answers"] = [
        {"question_uuid": answer["question_uuid"], "question": answer["question"], "answer": _j(answer["answer"], answer["answer"])} for answer in answers
    ]
    return shown


def list_routing_forms(tk, organization, count=None, page_token=None, sort=None):
    home = _own_org(tk, organization, "organization")
    order = _sort(sort, {"created_at": "created_at"}, "created_at:asc")
    rows = tk.db.query(f"SELECT * FROM routing_forms WHERE organization = :org ORDER BY {order}, id", org=home["uri"])
    return _collection([_form_out(tk, row) for row in rows], count, page_token)


def get_routing_form(tk, uuid):
    return {"resource": _form_out(tk, _form(tk, uuid, "uuid"))}


def list_routing_form_submissions(tk, form, count=None, page_token=None, sort=None):
    row = _form(tk, form, "form")
    order = _sort(sort, {"created_at": "created_at"}, "created_at:asc")
    rows = tk.db.query(f"SELECT * FROM routing_form_submissions WHERE routing_form_uuid = :form ORDER BY {order}, id", form=row["id"])
    return _collection([_submission_out(tk, item) for item in rows], count, page_token)


def get_routing_form_submission(tk, uuid):
    row = tk.get("routing_form_submissions", _ref(uuid, "routing_form_submissions", "uuid"))
    if row is None:
        raise not_found("routing form submission", uuid)
    form = tk.get("routing_forms", row["routing_form_uuid"])
    _same_org(tk, form["organization"] if form else None, "routing form submission")
    return {"resource": _submission_out(tk, row)}


def list_outgoing_communications(tk, organization, count=None, min_created_at=None, max_created_at=None, page_token=None):
    home = _own_org(tk, organization, "organization")
    _admin(tk, "list the organization's outgoing communications")
    where = ["organization_uri = :org"]
    params: dict[str, Any] = {"org": home["uri"]}
    if min_created_at not in (None, ""):
        where.append("created_at >= :low")
        params["low"] = _stamp(_moment(min_created_at, "min_created_at"))
    if max_created_at not in (None, ""):
        where.append("created_at <= :high")
        params["high"] = _stamp(_moment(max_created_at, "max_created_at"))
    rows = tk.db.query(f"SELECT * FROM outgoing_communications WHERE {' AND '.join(where)} ORDER BY created_at DESC, id", params)
    return _collection(tk.out_many("outgoing_communications", rows), count, page_token)
