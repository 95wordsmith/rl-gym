"""Tools of the DoorDash gym.

The original MCP server's code is not part of this package: every tool below is reconstructed from
the published tool definitions (names, descriptions, parameters and output shapes) and from the
data. Each function returns the fields the tool's published output schema names; the platform lays
the result out in exactly that shape (``"outputs": "published"`` in ``bindings.json``), so a field a
function does not supply is returned as ``null`` and extra fields are dropped.

Rules that hold everywhere in this file:

* Every table has a ``deleted_at`` column. A row with a value there does not exist for the tools.
* "The authenticated user" of the descriptions is the acting principal of the episode. An admin may
  work on any user's records; everyone else only on their own.
* Money is whole cents. A cart line costs ``quantity × (unit price + chosen modifiers)``; tax is 10 %
  of the discounted subtotal (the average rate of the stored checkouts); the delivery fee is the
  store's own fee.
* Nothing here talks to the outside world: no card network, no webhook delivery, no geocoder.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from rlgym_sdk import conflict, invalid_transition, not_found, permission_denied, validation_error

STAMP = "%Y-%m-%dT%H:%M:%S.%f"
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
#: Standard-time offsets of the time zones the data uses (no daylight saving: the same answer everywhere).
UTC_OFFSET_HOURS = {
    "America/Los_Angeles": -8, "America/New_York": -5, "America/Chicago": -6, "Asia/Kolkata": 5.5, "America/Sao_Paulo": -3,
    "America/Denver": -7, "America/Anchorage": -9, "Europe/Berlin": 1, "Europe/Paris": 1, "America/Toronto": -5, "UTC": 0,
    "America/Mexico_City": -6, "America/Phoenix": -7, "America/Vancouver": -8, "Australia/Perth": 8, "Pacific/Honolulu": -10,
    "Australia/Melbourne": 10, "Asia/Tokyo": 9, "Australia/Sydney": 10, "Europe/London": 0,
}  # fmt: skip
ORDER_STATUSES = ("PENDING", "CONFIRMED_BY_STORE", "PREPARING", "PICKUP_READY", "DRIVER_ASSIGNED", "EN_ROUTE", "DELIVERED", "CANCELLED")
ONBOARDING_STATUSES = ("PENDING_ONBOARDING", "PENDING_MENU", "MENU_VALIDATED", "APPROVED", "REJECTED")
TICKET_STATUSES = ("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED")
DISPUTE_STATUSES = ("OPEN", "IN_REVIEW", "RESOLVED", "REJECTED")
WEBHOOK_STATUSES = ("PENDING", "SENT", "FAILED", "RETRYING")
INGEST_STATUSES = ("PENDING", "PROCESSING", "COMPLETED", "FAILED")
ORDER_EVENTS = ("ORDER_CREATED", "ORDER_UPDATE", "ORDER_CANCELLED", "ORDER_CONFIRMED", "ORDER_DELIVERED")
USER_TYPES = ("customer", "merchant", "admin", "partner", "system", "guest")
CHANNELS = ("in_app", "push", "email", "sms")
FILE_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp",
    ".svg": "image/svg+xml", ".pdf": "application/pdf", ".txt": "text/plain", ".log": "text/plain", ".json": "application/json",
    ".xml": "application/xml", ".mp4": "video/mp4", ".mov": "video/quicktime", ".avi": "video/x-msvideo", ".webm": "video/webm",
}  # fmt: skip
TAX_PERCENT = 10
CHECKOUT_MINUTES = 30
CART_HOURS = 24
LIST_CAP = 50
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


# --------------------------------------------------------------------------- small helpers
def _clock(tk) -> datetime:
    """The episode's current time without a zone, like the stored timestamps."""
    return tk.ctx.now().astimezone(UTC).replace(tzinfo=None)


def _stamp(tk, **shift: float) -> str:
    return (_clock(tk) + timedelta(**shift)).strftime(STAMP)


def _token(*parts: Any, length: int = 12) -> str:
    """Random-looking text that is the same every time for the same record (never taken from a secret)."""
    return hashlib.sha256(("doordash:" + ":".join(str(part) for part in parts)).encode()).hexdigest()[:length]


def _rows(tk, sql: str, **params: Any) -> list[dict[str, Any]]:
    return tk.db.query(sql, params)


def _one(tk, sql: str, **params: Any) -> dict[str, Any] | None:
    rows = tk.db.query(sql, params)
    return rows[0] if rows else None


def _number(tk, sql: str, **params: Any) -> int:
    return int(tk.db.scalar(sql, params) or 0)


def _live(tk, table: str, key: Any, label: str) -> dict[str, Any]:
    """The row with this key, unless it is missing or soft-deleted."""
    row = tk.get(table, key) if key not in (None, "") else None
    if row is None or row.get("deleted_at"):
        raise not_found(label, key)
    return row


def _soft_delete(tk, table: str, key: Any) -> str:
    stamp = _stamp(tk)
    tk.update(table, key, {"deleted_at": stamp})
    return stamp


def _text(value: Any, field: str, *, least: int = 1, most: int | None = None) -> str:
    text = str(value if value is not None else "").strip()
    if len(text) < least:
        raise validation_error(f"{field} must not be empty.", field=field)
    if most is not None and len(text) > most:
        raise validation_error(f"{field} must be at most {most} characters.", field=field, length=len(text))
    return text


def _whole(value: Any, field: str, *, least: int | None = None, most: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise validation_error(f"{field} must be a whole number.", field=field)
    if least is not None and value < least:
        raise validation_error(f"{field} must be at least {least}.", field=field, value=value)
    if most is not None and value > most:
        raise validation_error(f"{field} must be at most {most}.", field=field, value=value)
    return value


def _strings(value: Any, field: str, *, most: int | None = None) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise validation_error(f"{field} must be a list of non-empty texts.", field=field)
    if most is not None and len(value) > most:
        raise validation_error(f"{field} may hold at most {most} entries.", field=field, count=len(value))
    return [item.strip() for item in value]


def _page(limit: Any, offset: Any, default: int, most: int = 100) -> tuple[int, int]:
    return (default if limit is None else _whole(limit, "limit", least=1, most=most)), (0 if offset is None else _whole(offset, "offset", least=0))


def _point(lat: Any, lng: Any) -> tuple[float, float]:
    for name, value, bound in (("lat", lat, 90), ("lng", lng, 180)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or abs(value) > bound:
            raise validation_error(f"{name} must be a number between -{bound} and {bound}.", field=name)
    return float(lat), float(lng)


def _km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance between two points on the earth, in kilometres."""
    first, second = math.radians(lat1), math.radians(lat2)
    a = math.sin((second - first) / 2) ** 2 + math.cos(first) * math.cos(second) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(min(1.0, a)))


def _day(text: Any, field: str) -> date:
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        raise validation_error(f"{field} must be a date written YYYY-MM-DD.", field=field) from None


def _window(params: dict[str, Any], *, required: bool = False) -> tuple[date | None, date | None]:
    """The ``from`` / ``to`` dates of a tool call (both days included)."""
    if required:
        for name in ("from", "to"):
            if params.get(name) in (None, ""):
                raise validation_error(f"{name} is required.", field=name)
    first = _day(params["from"], "from") if params.get("from") not in (None, "") else None
    last = _day(params["to"], "to") if params.get("to") not in (None, "") else None
    if first and last and first > last:
        raise validation_error("from must not be after to.", field="from")
    return first, last


def _in_window(column: str, first: date | None, last: date | None, params: dict[str, Any]) -> str:
    sql = ""
    if first is not None:
        sql += f" AND substr({column}, 1, 10) >= :first_day"
        params["first_day"] = first.isoformat()
    if last is not None:
        sql += f" AND substr({column}, 1, 10) <= :last_day"
        params["last_day"] = last.isoformat()
    return sql


def _moment(text: Any, field: str) -> datetime:
    try:
        moment = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        raise validation_error(f"{field} must be an ISO 8601 date-time such as 2025-11-20T21:00:00Z.", field=field) from None
    return moment.astimezone(UTC).replace(tzinfo=None) if moment.tzinfo is not None else moment


def _loads(value: Any, fallback: Any = None) -> Any:
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value) if value not in (None, "") else fallback
    except ValueError:
        return fallback


def _like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# --------------------------------------------------------------------------- who is acting
def _me(tk) -> dict[str, Any]:
    row = tk.get("users", tk.principal_id())
    if row is None or row.get("deleted_at"):
        raise permission_denied("The acting user does not exist.")
    return row


def _is_admin(tk) -> bool:
    return _me(tk)["user_type"] == "admin"


def _admin_only(tk) -> dict[str, Any]:
    me = _me(tk)
    if me["user_type"] != "admin":
        raise permission_denied("This tool requires the admin role.", required_role="admin", role=me["user_type"])
    return me


def _subject(tk, user_id: Any) -> dict[str, Any]:
    """Whose records a tool works on: admins name the user, everyone else is always themselves."""
    me = _me(tk)
    if me["user_type"] != "admin":
        return me
    if user_id in (None, ""):
        raise validation_error("user_id is required when the acting user is an admin.", field="user_id")
    return _live(tk, "users", user_id, "user")


def _owned(tk, row: dict[str, Any], label: str, column: str = "user_id") -> None:
    me = _me(tk)
    if me["user_type"] != "admin" and row.get(column) != me["user_id"]:
        raise permission_denied(f"This {label} belongs to another user.")


def _store_manager(tk, store: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk)
    if me["user_type"] != "admin" and store.get("owner_user_id") != me["user_id"]:
        raise permission_denied("Only an admin or the store's owner can change this store.")
    return me


# --------------------------------------------------------------------------- stores
def _names(tk, sql: str, **params: Any) -> list[str]:
    return [row["name"] for row in tk.db.query(sql, params)]


def _store_tags(tk, store_id: Any) -> list[str]:
    return _names(tk, "SELECT t.name FROM store_tags s JOIN tags t ON t.tag_id = s.tag_id WHERE s.store_id = :id AND s.deleted_at IS NULL AND t.deleted_at IS NULL ORDER BY t.name", id=store_id)


def _store_cuisines(tk, store_id: Any) -> list[str]:
    return _names(tk, "SELECT c.name FROM store_cuisines s JOIN cuisines c ON c.cuisine_id = s.cuisine_id WHERE s.store_id = :id AND s.deleted_at IS NULL AND c.deleted_at IS NULL ORDER BY c.name", id=store_id)


def _item_tags(tk, item_id: Any) -> list[str]:
    return _names(tk, "SELECT t.name FROM item_tags i JOIN tags t ON t.tag_id = i.tag_id WHERE i.item_id = :id AND i.deleted_at IS NULL AND t.deleted_at IS NULL ORDER BY t.name", id=item_id)


def _link_names(tk, link: str, owner: str, owner_id: Any, table: str, key: str, names: list[str], extra: dict[str, Any] | None = None) -> list[str]:
    """Make ``names`` the tags (or cuisines) of one store or menu item; unknown names are created."""
    chosen: dict[Any, str] = {}
    for name in names:
        text = _text(name, f"{table} name", most=100)
        found = _one(tk, f"SELECT {key} AS id, name FROM {table} WHERE lower(name) = lower(:name) AND deleted_at IS NULL ORDER BY {key} LIMIT 1", name=text)
        if found is None:
            found = {"id": tk.insert(table, {"name": text, **(extra or {})})[key], "name": text}
        chosen.setdefault(found["id"], found["name"])
    tk.db.execute(f"DELETE FROM {link} WHERE {owner} = :owner", owner=owner_id)
    for other in chosen:
        tk.insert(link, {owner: owner_id, key: other})
    return sorted(chosen.values())


def _hours(tk, store_id: Any) -> tuple[str | None, list[dict[str, Any]], str | None]:
    rows = _rows(tk, "SELECT h.*, z.name AS zone FROM store_hours h LEFT JOIN timezones z ON z.timezone_id = h.timezone_id WHERE h.store_id = :id AND h.deleted_at IS NULL ORDER BY h.day_of_week", id=store_id)
    hours = [
        {
            "day": DAYS[row["day_of_week"]],
            "open": None if row["is_closed"] else (str(row["open_time"] or "")[:5] or None),
            "close": None if row["is_closed"] else (str(row["close_time"] or "")[:5] or None),
            "is_closed": bool(row["is_closed"]),
        }
        for row in rows
        if isinstance(row["day_of_week"], int) and 0 <= row["day_of_week"] <= 6
    ]
    updated = max((str(row["updated_at"] or row["created_at"] or "") for row in rows), default="") or None
    return (rows[0]["zone"] if rows else None), hours, updated


def _open_now(tk, zone: str | None, hours: list[dict[str, Any]]) -> bool:
    """Whether the store is open at the episode's current time (a store without stored hours counts as closed)."""
    local = _clock(tk) + timedelta(hours=UTC_OFFSET_HOURS.get(zone or "UTC", 0))
    today = next((entry for entry in hours if entry["day"] == DAYS[local.weekday()]), None)
    if today is None or today["is_closed"] or not today["open"] or not today["close"]:
        return False
    return today["open"] <= local.strftime("%H:%M") <= today["close"]


def _hours_input(hours: Any) -> list[tuple[int, str, str]]:
    if not isinstance(hours, list) or not 1 <= len(hours) <= 7:
        raise validation_error("hours must list between 1 and 7 days.", field="hours")
    seen: set[str] = set()
    parsed: list[tuple[int, str, str]] = []
    for entry in hours:
        if not isinstance(entry, dict):
            raise validation_error("Each hours entry must be an object with day, open and close.", field="hours")
        day = str(entry.get("day") or "")
        if day not in DAYS:
            raise validation_error(f"day must be one of {', '.join(DAYS)}.", field="hours.day", value=day)
        if day in seen:
            raise validation_error(f"{day} is listed twice.", field="hours.day", value=day)
        seen.add(day)
        times = []
        for name in ("open", "close"):
            text = str(entry.get(name) or "")
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text):
                raise validation_error(f"{name} must be a time written HH:MM (00:00-23:59).", field=f"hours.{name}", value=text)
            times.append(text)
        if times[0] >= times[1]:
            raise validation_error(f"On {day} the opening time must be before the closing time.", field="hours", day=day)
        parsed.append((DAYS.index(day), times[0], times[1]))
    return parsed


def _write_hours(tk, store_id: Any, zone_id: Any, parsed: list[tuple[int, str, str]]) -> None:
    tk.db.execute("DELETE FROM store_hours WHERE store_id = :id", id=store_id)
    for day, opens, closes in sorted(parsed):
        tk.insert("store_hours", {"store_id": store_id, "timezone_id": zone_id, "day_of_week": day, "open_time": f"{opens}:00", "close_time": f"{closes}:00", "is_closed": False})


def _zone(tk, name: Any) -> dict[str, Any]:
    name = "Asia/Kolkata" if name in (None, "") else str(name)
    zone = _one(tk, "SELECT * FROM timezones WHERE name = :name AND deleted_at IS NULL", name=name)
    if zone is None:
        raise validation_error(f"Unknown timezone {name!r}.", field="timezone", known=_names(tk, "SELECT name FROM timezones WHERE deleted_at IS NULL ORDER BY name"))
    return zone


def _images(tk, table: str, column: str, owner_id: Any) -> list[dict[str, Any]]:
    rows = _rows(tk, f"SELECT * FROM {table} WHERE {column} = :id AND deleted_at IS NULL ORDER BY sort_order, image_id", id=owner_id)
    return [{"image_id": row["image_id"], "url": row["url"], "alt_text": row["alt_text"], "sort_order": row["sort_order"], "uploaded_at": row["created_at"]} for row in rows]


def search_stores(tk, lat, lng, radius_km=None, cuisine=None, max_delivery_time=None, min_rating=None, price_level=None, sort_by=None, limit=None, offset=None):
    lat, lng = _point(lat, lng)
    radius = 5.0 if radius_km is None else float(radius_km)
    if not 0 < radius <= 100:
        raise validation_error("radius_km must be greater than 0 and at most 100.", field="radius_km")
    limit, offset = _page(limit, offset, 20)
    if min_rating is not None and not 0 <= min_rating <= 5:
        raise validation_error("min_rating must be between 0 and 5.", field="min_rating")
    if price_level is not None:
        _whole(price_level, "price_level", least=1, most=4)
    if max_delivery_time is not None:
        _whole(max_delivery_time, "max_delivery_time", least=1)
    wanted = str(cuisine).strip().lower() if cuisine not in (None, "") else None
    found = []
    stores = _rows(tk, "SELECT s.*, a.formatted AS address_text, r.rating_count FROM stores s LEFT JOIN addresses a ON a.address_id = s.address_id LEFT JOIN rating_aggregate r ON r.store_id = s.store_id WHERE s.deleted_at IS NULL AND s.lat IS NOT NULL AND s.lng IS NOT NULL")
    for store in stores:
        distance = _km(lat, lng, store["lat"], store["lng"])
        if distance > radius:
            continue
        if max_delivery_time is not None and (store["delivery_time_min"] is None or store["delivery_time_min"] > max_delivery_time):
            continue
        if min_rating is not None and (store["rating_avg"] or 0) < min_rating:
            continue
        if price_level is not None and store["price_level"] != price_level:
            continue
        cuisines = _store_cuisines(tk, store["store_id"])
        if wanted and wanted not in [name.lower() for name in cuisines]:
            continue
        found.append((distance, store, cuisines))
    if sort_by == "rating":
        found.sort(key=lambda entry: (-(entry[1]["rating_avg"] or 0), entry[0], entry[1]["store_id"]))
    elif sort_by == "fee":
        found.sort(key=lambda entry: (entry[1]["delivery_fee_cents"] or 0, entry[0], entry[1]["store_id"]))
    else:
        found.sort(key=lambda entry: (entry[0], entry[1]["store_id"]))
    results = []
    for distance, store, cuisines in found[offset : offset + limit]:
        zone, hours, _updated = _hours(tk, store["store_id"])
        image = _one(tk, "SELECT url FROM store_images WHERE store_id = :id AND deleted_at IS NULL ORDER BY sort_order, image_id LIMIT 1", id=store["store_id"])
        results.append(
            {
                **store,
                "cuisines": cuisines,
                "address": store["address_text"],
                "distance_meters": round(distance * 1000),
                "rating_count": store["rating_count"] or 0,
                "is_open": _open_now(tk, zone, hours),
                "tags": _store_tags(tk, store["store_id"]),
                "image_url": image["url"] if image else None,
            }
        )
    query = {"lat": lat, "lng": lng, "radius_km": radius, "cuisine": cuisine, "max_delivery_time": max_delivery_time, "min_rating": min_rating, "price_level": price_level, "sort_by": sort_by or "distance"}
    return {"query": query, "results": results, "total": len(found), "limit": limit, "offset": offset}


def get_store(tk, store_id):
    store = _live(tk, "stores", store_id, "store")
    address = tk.get("addresses", store["address_id"]) if store.get("address_id") else None
    zone, hours, _updated = _hours(tk, store_id)
    aggregate = tk.get("rating_aggregate", store_id)
    return {
        **store,
        "address": {"address_id": address["address_id"], "formatted": address["formatted"], "lat": address["lat"], "lng": address["lng"]} if address else None,
        "cuisines": _store_cuisines(tk, store_id),
        "rating_count": (aggregate or {}).get("rating_count") or 0,
        "tags": _store_tags(tk, store_id),
        "hours": hours,
        "is_open": _open_now(tk, zone, hours),
        "images": _images(tk, "store_images", "store_id", store_id),
    }


def get_store_images(tk, store_id):
    _live(tk, "stores", store_id, "store")
    return {"store_id": store_id, "images": _images(tk, "store_images", "store_id", store_id)}


def get_store_hours(tk, store_id):
    _live(tk, "stores", store_id, "store")
    zone, hours, updated = _hours(tk, store_id)
    return {"store_id": store_id, "timezone": zone, "hours": hours, "last_updated": updated}


def check_store_serviceability(tk, store_id, lat, lng):
    store = _live(tk, "stores", store_id, "store")
    lat, lng = _point(lat, lng)
    distance = _km(lat, lng, store["lat"], store["lng"])
    radius = float(store["delivery_radius_km"] or 0)
    inside = distance <= radius
    note = store["serviceability_note"] or (None if inside else f"The location is {distance:.1f} km from the store, outside its {radius:g} km delivery radius.")
    return {
        "store_id": store_id,
        "point": {"lat": lat, "lng": lng},
        "is_serviceable": inside,
        "delivery_radius_km": radius,
        "estimated_delivery_time_min": int(store["delivery_time_min"] or 0) + math.ceil(distance * int(store["delivery_time_per_km_min"] or 0)) if inside else None,
        "delivery_fee_cents": store["delivery_fee_cents"] if inside else None,
        "note": note,
    }


def create_store(tk, name, address, cuisines, price_level, delivery_time_min, delivery_fee_cents, hours, description=None, delivery_radius_km=None, delivery_time_per_km_min=None, serviceability_note=None, tags=None):
    me = _me(tk)
    if me["user_type"] not in ("admin", "merchant", "partner"):
        raise permission_denied("Only admins, merchants and partners can onboard a store.", role=me["user_type"])
    name = _text(name, "name", most=255)
    if not isinstance(address, dict):
        raise validation_error("address must be an object with formatted, lat and lng.", field="address")
    formatted = _text(address.get("formatted"), "address.formatted", most=500)
    lat, lng = _point(address.get("lat"), address.get("lng"))
    cuisines = _strings(cuisines, "cuisines")
    if not cuisines:
        raise validation_error("cuisines must name at least one cuisine.", field="cuisines")
    radius = 8.0 if delivery_radius_km is None else float(delivery_radius_km)
    if not 1 <= radius <= 50:
        raise validation_error("delivery_radius_km must be between 1 and 50.", field="delivery_radius_km")
    values = {
        "name": name,
        "description": _text(description, "description", least=0, most=1000) if description is not None else None,
        "lat": lat,
        "lng": lng,
        "price_level": _whole(price_level, "price_level", least=1, most=4),
        "delivery_time_min": _whole(delivery_time_min, "delivery_time_min", least=5, most=180),
        "delivery_fee_cents": _whole(delivery_fee_cents, "delivery_fee_cents", least=0),
        "delivery_radius_km": radius,
        "delivery_time_per_km_min": 2 if delivery_time_per_km_min is None else _whole(delivery_time_per_km_min, "delivery_time_per_km_min", least=1, most=10),
        "serviceability_note": _text(serviceability_note, "serviceability_note", least=0, most=255) if serviceability_note is not None else None,
        "owner_user_id": me["user_id"],
        "onboarding_status": "PENDING_ONBOARDING",
    }
    parsed = _hours_input(hours)
    tags = _strings(tags, "tags")
    place = tk.insert("addresses", {"user_id": me["user_id"], "label": "Store", "raw": formatted.replace("\n", ", "), "formatted": formatted, "lat": lat, "lng": lng, "is_deliverable": True})
    store = tk.insert("stores", {**values, "address_id": place["address_id"]})
    _link_names(tk, "store_cuisines", "store_id", store["store_id"], "cuisines", "cuisine_id", cuisines)
    if tags:
        _link_names(tk, "store_tags", "store_id", store["store_id"], "tags", "tag_id", tags, {"category": "store"})
    _write_hours(tk, store["store_id"], _zone(tk, None)["timezone_id"], parsed)
    return {"store_id": store["store_id"], "name": store["name"], "address_id": place["address_id"], "status": store["onboarding_status"], "created_at": store["created_at"]}


def update_store(tk, store_id, description=None, delivery_fee_cents=None, price_level=None, tags=None):
    store = _live(tk, "stores", store_id, "store")
    _store_manager(tk, store)
    changes: dict[str, Any] = {}
    if description is not None:
        changes["description"] = _text(description, "description", least=0, most=1000)
    if delivery_fee_cents is not None:
        changes["delivery_fee_cents"] = _whole(delivery_fee_cents, "delivery_fee_cents", least=0)
    if price_level is not None:
        changes["price_level"] = _whole(price_level, "price_level", least=1, most=4)
    if not changes and tags is None:
        raise validation_error("Give at least one of description, delivery_fee_cents, price_level or tags.")
    if tags is not None:
        _link_names(tk, "store_tags", "store_id", store_id, "tags", "tag_id", _strings(tags, "tags"), {"category": "store"})
        changes["updated_at"] = _stamp(tk)
    store = tk.update("stores", store_id, changes)
    return {**store, "tags": _store_tags(tk, store_id)}


def delete_store(tk, store_id):
    _admin_only(tk)
    _live(tk, "stores", store_id, "store")
    return {"store_id": store_id, "deleted": True, "deleted_at": _soft_delete(tk, "stores", store_id)}


def update_store_hours(tk, store_id, hours, timezone=None):
    store = _live(tk, "stores", store_id, "store")
    _store_manager(tk, store)
    zone = _zone(tk, timezone)
    _write_hours(tk, store_id, zone["timezone_id"], _hours_input(hours))
    stamp = _stamp(tk)
    tk.update("stores", store_id, {"updated_at": stamp})
    _zone_name, stored, _updated = _hours(tk, store_id)
    return {"store_id": store_id, "timezone": zone["name"], "hours": stored, "updated_at": stamp}


# --------------------------------------------------------------------------- personas
def _persona_view(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "persona_name": row["name"]}


def _persona_of(tk, persona_id: Any, user: dict[str, Any]) -> dict[str, Any]:
    persona = _live(tk, "personas", persona_id, "persona")
    if persona["user_id"] != user["user_id"]:
        raise validation_error("This persona belongs to a different user.", field="persona_id")
    return persona


def _persona_name(tk, user_id: Any, name: Any, skip: Any = None) -> str:
    text = _text(name, "persona_name", most=100)
    clash = _one(tk, "SELECT persona_id FROM personas WHERE user_id = :user AND lower(name) = lower(:name) AND deleted_at IS NULL AND persona_id != :skip", user=user_id, name=text, skip=skip or "")
    if clash:
        raise conflict(f"This user already has a persona named {text!r}.", persona_id=clash["persona_id"])
    return text


def _persona_defaults(tk, user: dict[str, Any], address_id: Any, payment_method_id: Any) -> dict[str, Any]:
    changes: dict[str, Any] = {}
    for column, key, table, label in (("default_address_id", address_id, "addresses", "address"), ("default_payment_method_id", payment_method_id, "payment_methods", "payment method")):
        if key is None:
            continue
        row = _live(tk, table, key, label)
        if row["user_id"] != user["user_id"]:
            raise validation_error(f"{column} must be one of the user's own {table.replace('_', ' ')}.", field=column)
        changes[column] = key
    return changes


def create_persona(tk, persona_name, user_id=None, default_address_id=None, default_payment_method_id=None):
    user = _subject(tk, user_id)
    values = {"user_id": user["user_id"], "name": _persona_name(tk, user["user_id"], persona_name), **_persona_defaults(tk, user, default_address_id, default_payment_method_id)}
    return _persona_view(tk.insert("personas", values))


def get_personas(tk, user_id=None):
    user = _subject(tk, user_id)
    rows = _rows(tk, "SELECT * FROM personas WHERE user_id = :id AND deleted_at IS NULL ORDER BY created_at, persona_id", id=user["user_id"])
    keep = ("persona_id", "persona_name", "default_address_id", "default_payment_method_id", "created_at", "updated_at")
    return {"user_id": user["user_id"], "personas": [{key: _persona_view(row)[key] for key in keep} for row in rows]}


def update_persona(tk, persona_id, user_id=None, persona_name=None, default_address_id=None, default_payment_method_id=None):
    user = _subject(tk, user_id)
    persona = _persona_of(tk, persona_id, user)
    changes = _persona_defaults(tk, user, default_address_id, default_payment_method_id)
    if persona_name is not None:
        changes["name"] = _persona_name(tk, user["user_id"], persona_name, skip=persona["persona_id"])
    if not changes:
        raise validation_error("Give at least one of persona_name, default_address_id or default_payment_method_id.")
    return _persona_view(tk.update("personas", persona_id, changes))


def delete_persona(tk, persona_id, user_id=None):
    user = _subject(tk, user_id)
    _persona_of(tk, persona_id, user)
    return {"persona_id": persona_id, "deleted": True, "deleted_at": _soft_delete(tk, "personas", persona_id)}


# --------------------------------------------------------------------------- addresses
def _address_view(row: dict[str, Any]) -> dict[str, Any]:
    return {**row, "is_deliverable": bool(row["is_deliverable"])}


def _deliverable(tk, lat: float, lng: float) -> bool:
    """An address can be delivered to when at least one store's delivery radius reaches it."""
    stores = _rows(tk, "SELECT lat, lng, delivery_radius_km FROM stores WHERE deleted_at IS NULL AND lat IS NOT NULL AND lng IS NOT NULL")
    return any(_km(lat, lng, store["lat"], store["lng"]) <= float(store["delivery_radius_km"] or 0) for store in stores)


def validate_address(tk, raw, user_id=None):
    user = _subject(tk, user_id)
    text = str(raw if raw is not None else "")
    if not text.strip():
        raise validation_error("raw must not be empty.", field="raw")
    row = _one(tk, "SELECT * FROM addresses WHERE user_id = :user AND raw = :raw AND deleted_at IS NULL ORDER BY address_id LIMIT 1", user=user["user_id"], raw=text)
    if row is None:
        raise not_found("address", text, user_id=user["user_id"])
    return {**_address_view(row), "serviceability_notes": row["notes"], "validated_at": _stamp(tk)}


def create_address(tk, label, formatted, lat, lng, user_id=None, notes=None):
    user = _subject(tk, user_id)
    lat, lng = _point(lat, lng)
    formatted = _text(formatted, "formatted", most=500)
    row = tk.insert(
        "addresses",
        {
            "user_id": user["user_id"],
            "label": _text(label, "label", most=100),
            "raw": formatted.replace("\n", ", "),
            "formatted": formatted,
            "lat": lat,
            "lng": lng,
            "is_deliverable": _deliverable(tk, lat, lng),
            "notes": _text(notes, "notes", least=0, most=500) if notes is not None else None,
        },
    )
    return _address_view(row)


def get_address(tk, address_id):
    row = _live(tk, "addresses", address_id, "address")
    _owned(tk, row, "address")
    return _address_view(row)


def search_addresses(tk, lat, lng, radius=None):
    lat, lng = _point(lat, lng)
    radius = 5.0 if radius is None else float(radius)
    if not 0.1 <= radius <= 50:
        raise validation_error("radius must be between 0.1 and 50 km.", field="radius")
    me = _me(tk)
    sql = "SELECT * FROM addresses WHERE deleted_at IS NULL AND lat IS NOT NULL AND lng IS NOT NULL"
    rows = _rows(tk, sql) if me["user_type"] == "admin" else _rows(tk, sql + " AND user_id = :me", me=me["user_id"])
    found = sorted(((_km(lat, lng, row["lat"], row["lng"]), row) for row in rows), key=lambda entry: (entry[0], entry[1]["address_id"]))
    results = [{**_address_view(row), "distance_meters": round(distance * 1000, 1)} for distance, row in found if distance <= radius]
    return {"query": {"lat": lat, "lng": lng, "radius_km": radius}, "results": results[:LIST_CAP], "total": len(results)}


def delete_address(tk, address_id):
    row = _live(tk, "addresses", address_id, "address")
    _owned(tk, row, "address")
    store = _one(tk, "SELECT store_id, name FROM stores WHERE address_id = :id AND deleted_at IS NULL LIMIT 1", id=address_id)
    if store:
        raise conflict(f"This is the address of the store {store['name']!r} and cannot be deleted.", store_id=store["store_id"])
    stamp = _soft_delete(tk, "addresses", address_id)
    tk.db.execute("UPDATE personas SET default_address_id = NULL, updated_at = :now WHERE default_address_id = :id", now=stamp, id=address_id)
    return {"address_id": address_id, "deleted": True, "deleted_at": stamp}


def list_addresses(tk):
    me = _me(tk)
    rows = _rows(tk, "SELECT * FROM addresses WHERE user_id = :id AND deleted_at IS NULL ORDER BY created_at, address_id", id=me["user_id"])
    keep = ("address_id", "user_id", "label", "formatted", "lat", "lng", "is_deliverable", "notes", "created_at")
    return {"addresses": [{key: _address_view(row)[key] for key in keep} for row in rows], "total": len(rows)}


# --------------------------------------------------------------------------- menu
def _modifiers(tk, item_id: Any) -> list[dict[str, Any]]:
    rows = _rows(tk, "SELECT * FROM item_modifiers WHERE item_id = :id AND deleted_at IS NULL ORDER BY name, modifier_id", id=item_id)
    return [
        {"modifier_id": row["modifier_id"], "name": row["name"], "price_cents": row["price_cents"], "min_select": row["min_select"], "max_select": row["max_select"], "is_required": bool(row["is_required"])}
        for row in rows
    ]


def _item_view(tk, item: dict[str, Any]) -> dict[str, Any]:
    return {
        **item,
        "is_available": bool(item["is_available"]),
        "tags": _item_tags(tk, item["item_id"]),
        "modifiers": _modifiers(tk, item["item_id"]),
        "images": [{key: image[key] for key in ("image_id", "url", "alt_text", "sort_order")} for image in _images(tk, "item_images", "item_id", item["item_id"])],
    }


def get_store_menu(tk, store_id):
    _live(tk, "stores", store_id, "store")
    categories, stamps, currencies = [], [], []
    for category in _rows(tk, "SELECT * FROM categories WHERE store_id = :id AND deleted_at IS NULL ORDER BY sort_order, name, category_id", id=store_id):
        items = _rows(tk, "SELECT * FROM menu_items WHERE store_id = :store AND category_id = :id AND deleted_at IS NULL ORDER BY name, item_id", store=store_id, id=category["category_id"])
        stamps += [str(item["updated_at"] or item["created_at"] or "") for item in items]
        currencies += [item["currency"] for item in items if item["currency"]]
        categories.append({"category_id": category["category_id"], "name": category["name"], "sort_order": category["sort_order"], "items": [_item_view(tk, item) for item in items]})
    return {"store_id": store_id, "updated_at": max(stamps, default="") or None, "currency": currencies[0] if currencies else "USD", "categories": categories}


def get_menu_item(tk, item_id):
    return _item_view(tk, _live(tk, "menu_items", item_id, "menu item"))


def search_menu_items(tk, q, store_id=None, is_available=None, price_max_cents=None):
    words = [word for word in re.split(r"\s+", str(q if q is not None else "").strip().lower()) if word]
    if not words:
        raise validation_error("q must contain at least one word.", field="q")
    sql = "SELECT m.* FROM menu_items m JOIN stores s ON s.store_id = m.store_id WHERE m.deleted_at IS NULL AND s.deleted_at IS NULL"
    params: dict[str, Any] = {}
    if store_id is not None:
        _live(tk, "stores", store_id, "store")
        sql += " AND m.store_id = :store"
        params["store"] = store_id
    if is_available is not None:
        sql += " AND m.is_available = :available"
        params["available"] = int(bool(is_available))
    if price_max_cents is not None:
        sql += " AND m.price_cents <= :price"
        params["price"] = _whole(price_max_cents, "price_max_cents", least=0)
    for index, word in enumerate(words):
        sql += f" AND (lower(m.name) LIKE :w{index} ESCAPE '\\' OR lower(COALESCE(m.description, '')) LIKE :w{index} ESCAPE '\\')"
        params[f"w{index}"] = _like(word)
    scored = []
    for item in tk.db.query(sql, params):
        name = str(item["name"] or "").lower()
        # A word found in the name counts fully, one found only in the description counts half.
        score = round(sum(1.0 if word in name else 0.5 for word in words) / len(words), 2)
        scored.append((-score, len(name), name, item["item_id"], item))
    scored.sort(key=lambda entry: entry[:4])
    results = []
    for entry in scored[:20]:
        item = entry[4]
        image = _one(tk, "SELECT url FROM item_images WHERE item_id = :id AND deleted_at IS NULL ORDER BY sort_order, image_id LIMIT 1", id=item["item_id"])
        results.append({**item, "is_available": bool(item["is_available"]), "tags": _item_tags(tk, item["item_id"]), "image_url": image["url"] if image else None, "score": -entry[0]})
    query = {"q": q, "store_id": store_id, "is_available": is_available, "price_max_cents": price_max_cents}
    return {"query": query, "results": results, "total": len(scored), "limit": 20, "offset": 0}


def _upload_modifiers(tk, item_id: Any, groups: Any) -> None:
    """The item's modifiers become the uploaded ones (the data keeps modifiers flat: a group gives its limits to each)."""
    if not isinstance(groups, list):
        raise validation_error("modifiers must be a list of modifier groups.", field="modifiers")
    keep: set[Any] = set()
    for group in groups:
        if not isinstance(group, dict):
            raise validation_error("Each modifier group must be an object.", field="modifiers")
        low = _whole(group.get("min_select", 0), "modifiers.min_select", least=0)
        high = _whole(group.get("max_select", 1), "modifiers.max_select", least=max(low, 1))
        for modifier in group.get("modifiers") or []:
            if not isinstance(modifier, dict):
                raise validation_error("Each modifier must be an object.", field="modifiers")
            modifier_id = _text(modifier.get("modifier_id"), "modifier_id", most=64)
            values = {"item_id": item_id, "name": _text(modifier.get("name"), "modifier name", most=255), "price_cents": _whole(modifier.get("price_cents"), "modifier price_cents", least=0), "min_select": low, "max_select": high, "is_required": low > 0}
            current = tk.get("item_modifiers", modifier_id)
            if current is not None and current["item_id"] != item_id:
                raise conflict(f"Modifier {modifier_id!r} belongs to another menu item.", modifier_id=modifier_id)
            if current is None:
                tk.insert("item_modifiers", {"modifier_id": modifier_id, **values})
            else:
                tk.update("item_modifiers", modifier_id, {**values, "deleted_at": None})
            keep.add(modifier_id)
    for row in _rows(tk, "SELECT modifier_id FROM item_modifiers WHERE item_id = :id AND deleted_at IS NULL", id=item_id):
        if row["modifier_id"] not in keep:
            _soft_delete(tk, "item_modifiers", row["modifier_id"])


def _upload_images(tk, item_id: Any, name: str, images: Any) -> None:
    if not isinstance(images, list):
        raise validation_error("images must be a list.", field="images")
    stamp = _stamp(tk)
    tk.db.execute("UPDATE item_images SET deleted_at = :now, updated_at = :now WHERE item_id = :id AND deleted_at IS NULL", now=stamp, id=item_id)
    for position, image in enumerate(images, start=1):
        filename = _text((image or {}).get("filename") if isinstance(image, dict) else image, "images.filename", most=255)
        if "/" in filename or "\\" in filename:
            raise validation_error("images.filename must be a plain file name.", field="images.filename")
        tk.insert("item_images", {"item_id": item_id, "url": f"https://cdn.doordash.io/items/{filename}", "alt_text": name, "sort_order": position})


def _upload_item(tk, store_id: Any, category_id: Any, item: Any, currencies: set[str], counts: dict[str, int]) -> None:
    if not isinstance(item, dict):
        raise validation_error("Each menu item must be an object.", field="categories.items")
    item_id = _text(item.get("item_id"), "item_id", most=64)
    currency = str(item.get("currency") or "").upper()
    if currency not in currencies:
        raise validation_error(f"Unknown currency {item.get('currency')!r}.", field="currency", item_id=item_id)
    if not isinstance(item.get("is_available"), bool):
        raise validation_error("is_available must be true or false.", field="is_available", item_id=item_id)
    values: dict[str, Any] = {
        "store_id": store_id,
        "category_id": category_id,
        "name": _text(item.get("name"), "item name", most=255),
        "price_cents": _whole(item.get("price_cents"), "price_cents", least=0),
        "currency": currency,
        "is_available": item["is_available"],
    }
    if item.get("description") is not None:
        values["description"] = _text(item["description"], "description", least=0, most=2000)
    if item.get("inventory") is not None:
        values["inventory"] = _whole(item["inventory"], "inventory", least=0)
    current = tk.get("menu_items", item_id)
    if current is not None and current["store_id"] != store_id:
        raise conflict(f"Menu item {item_id!r} belongs to another store.", item_id=item_id)
    if current is None:
        tk.insert("menu_items", {"item_id": item_id, "inventory": 0, **values})
        counts["items_created"] += 1
    else:
        tk.update("menu_items", item_id, {**values, "deleted_at": None})
        counts["items_updated"] += 1
    if item.get("tags") is not None:
        _link_names(tk, "item_tags", "item_id", item_id, "tags", "tag_id", _strings(item["tags"], "tags"), {"category": "item"})
    if item.get("modifiers") is not None:
        _upload_modifiers(tk, item_id, item["modifiers"])
    if item.get("images") is not None:
        _upload_images(tk, item_id, values["name"], item["images"])


def upload_store_menu(tk, store_id, categories):
    store = _live(tk, "stores", store_id, "store")
    me = _store_manager(tk, store)
    if not isinstance(categories, list) or not categories:
        raise validation_error("categories must list at least one category.", field="categories")
    currencies = {row["code"] for row in _rows(tk, "SELECT code FROM currencies WHERE deleted_at IS NULL")}
    counts = {"categories_created": 0, "categories_updated": 0, "items_created": 0, "items_updated": 0}
    for position, category in enumerate(categories, start=1):
        if not isinstance(category, dict):
            raise validation_error("Each category must be an object.", field="categories")
        category_id = _text(category.get("category_id"), "category_id", most=64)
        name = _text(category.get("name"), "category name", most=255)
        current = tk.get("categories", category_id)
        if current is not None and current["store_id"] != store_id:
            raise conflict(f"Category {category_id!r} belongs to another store.", category_id=category_id)
        if current is None:
            tk.insert("categories", {"category_id": category_id, "store_id": store_id, "name": name, "sort_order": position})
            counts["categories_created"] += 1
        else:
            tk.update("categories", category_id, {"name": name, "deleted_at": None})
            counts["categories_updated"] += 1
        if not isinstance(category.get("items"), list):
            raise validation_error("Each category needs an items list.", field="categories.items")
        for item in category["items"]:
            _upload_item(tk, store_id, category_id, item, currencies, counts)
    stamp = _stamp(tk)
    ingest = tk.insert("menu_ingests", {"store_id": store_id, "status": "COMPLETED", "menu_version": stamp, "submitted_at": stamp, "completed_at": stamp, "submitted_by": me["user_id"]})
    summary = f"{counts['categories_created']} categories created, {counts['categories_updated']} updated; {counts['items_created']} items created, {counts['items_updated']} updated"
    return {"store_id": store_id, "status": ingest["status"], "submitted_at": stamp, "message": f"Menu ingest {ingest['ingest_id']} applied: {summary}. Items that were not part of the upload are unchanged."}


def update_menu_item(tk, item_id, name=None, description=None, price_cents=None, is_available=None, inventory=None, tags=None):
    item = _live(tk, "menu_items", item_id, "menu item")
    _store_manager(tk, _live(tk, "stores", item["store_id"], "store"))
    changes: dict[str, Any] = {}
    if name is not None:
        changes["name"] = _text(name, "name", most=255)
    if description is not None:
        changes["description"] = _text(description, "description", least=0, most=2000)
    if price_cents is not None:
        changes["price_cents"] = _whole(price_cents, "price_cents", least=0)
    if is_available is not None:
        changes["is_available"] = bool(is_available)
    if inventory is not None:
        changes["inventory"] = _whole(inventory, "inventory", least=0)
    if not changes and tags is None:
        raise validation_error("Give at least one of name, description, price_cents, is_available, inventory or tags.")
    if tags is not None:
        _link_names(tk, "item_tags", "item_id", item_id, "tags", "tag_id", _strings(tags, "tags"), {"category": "item"})
        changes["updated_at"] = _stamp(tk)
    item = tk.update("menu_items", item_id, changes)
    return {**item, "is_available": bool(item["is_available"]), "tags": _item_tags(tk, item_id)}


# --------------------------------------------------------------------------- reviews
def _review_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    photos = [photo["photo_url"] for photo in _rows(tk, "SELECT photo_url FROM review_photos WHERE review_id = :id AND deleted_at IS NULL ORDER BY rowid", id=row["review_id"])]
    return {**row, "photos": photos, "would_recommend": None if row["would_recommend"] is None else bool(row["would_recommend"])}


def get_store_reviews(tk, store_id, sort, limit=None, offset=None):
    _live(tk, "stores", store_id, "store")
    limit, offset = _page(limit, offset, 10)
    order = "helpful_count DESC, created_at DESC, review_id" if sort == "helpful" else "created_at DESC, review_id"
    rows = _rows(tk, f"SELECT * FROM reviews WHERE store_id = :id AND deleted_at IS NULL ORDER BY {order}", id=store_id)
    average = round(sum(row["rating"] for row in rows) / len(rows), 2) if rows else None
    return {"store_id": store_id, "total_reviews": len(rows), "avg_rating": average, "limit": limit, "offset": offset, "reviews": [_review_view(tk, row) for row in rows[offset : offset + limit]]}


def get_user_reviews(tk, user_id, limit=None, offset=None):
    user = _live(tk, "users", user_id, "user")
    _owned(tk, user, "review history")
    limit, offset = _page(limit, offset, 10)
    rows = _rows(tk, "SELECT * FROM reviews WHERE user_id = :id AND deleted_at IS NULL ORDER BY created_at DESC, review_id", id=user_id)
    return {"user_id": user_id, "total": len(rows), "limit": limit, "offset": offset, "reviews": rows[offset : offset + limit]}


def get_store_ratings(tk, store_id):
    """The stored rating summary of the store, plus the star breakdown of the reviews that are on file."""
    store = _live(tk, "stores", store_id, "store")
    aggregate = tk.get("rating_aggregate", store_id) or {}
    rows = _rows(tk, "SELECT rating, created_at FROM reviews WHERE store_id = :id AND deleted_at IS NULL", id=store_id)
    since = _stamp(tk, days=-30)
    recent = [row["rating"] for row in rows if str(row["created_at"] or "") >= since]
    return {
        "store_id": store_id,
        "avg_rating": aggregate.get("avg_rating") if aggregate else store["rating_avg"],
        "rating_count": aggregate.get("rating_count") or 0,
        "breakdown": {str(stars): sum(1 for row in rows if row["rating"] == stars) for stars in (1, 2, 3, 4, 5)},
        "recent_avg_30d": round(sum(recent) / len(recent), 2) if recent else None,
        "last_review_at": max((str(row["created_at"] or "") for row in rows), default="") or None,
        "calculated_at": _stamp(tk),
    }


def submit_review(tk, store_id, order_id, rating, comment=None, photos=None, would_recommend=None):
    me = _me(tk)
    _live(tk, "stores", store_id, "store")
    order = _live(tk, "orders", order_id, "order")
    if order["store_id"] != store_id:
        raise validation_error("This order was not placed at this store.", field="store_id", order_store_id=order["store_id"])
    if me["user_type"] != "admin" and order["user_id"] != me["user_id"]:
        raise permission_denied("You can only review your own orders.")
    if order["status"] != "DELIVERED":
        raise invalid_transition(f"Only delivered orders can be reviewed; this order is {order['status']}.", current=order["status"], allowed=["DELIVERED"])
    existing = _one(tk, "SELECT review_id FROM reviews WHERE order_id = :id AND deleted_at IS NULL", id=order_id)
    if existing:
        raise conflict("This order has already been reviewed.", review_id=existing["review_id"])
    photos = _strings(photos, "photos", most=10)
    if any(not re.match(r"https?://", url) for url in photos):
        raise validation_error("photos must be http(s) URLs.", field="photos")
    review = tk.insert(
        "reviews",
        {"order_id": order_id, "user_id": order["user_id"], "store_id": store_id, "rating": _whole(rating, "rating", least=1, most=5), "comment": _text(comment, "comment", least=0, most=5000) if comment is not None else None, "would_recommend": would_recommend, "helpful_count": 0},
    )
    for url in photos:
        tk.insert("review_photos", {"review_id": review["review_id"], "photo_url": url})
    aggregate = tk.get("rating_aggregate", store_id)
    count = int((aggregate or {}).get("rating_count") or 0)
    average = round((float((aggregate or {}).get("avg_rating") or 0) * count + rating) / (count + 1), 2)
    stamp = _stamp(tk)
    if aggregate:
        tk.update("rating_aggregate", store_id, {"avg_rating": average, "rating_count": count + 1, "last_updated": stamp})
    else:
        tk.insert("rating_aggregate", {"store_id": store_id, "avg_rating": average, "rating_count": 1, "last_updated": stamp})
    tk.update("stores", store_id, {"rating_avg": average})
    return _review_view(tk, review)


# --------------------------------------------------------------------------- carts
def _chosen_modifiers(tk, table: str, column: str, owner_id: Any) -> list[dict[str, Any]]:
    return _rows(
        tk,
        f"SELECT x.modifier_id, m.name, x.price_cents, x.quantity FROM {table} x LEFT JOIN item_modifiers m ON m.modifier_id = x.modifier_id "
        f"WHERE x.{column} = :id AND x.deleted_at IS NULL ORDER BY m.name, x.modifier_id",
        id=owner_id,
    )


def _cart_lines(tk, cart_id: Any) -> list[dict[str, Any]]:
    lines = _rows(tk, "SELECT * FROM cart_items WHERE cart_id = :id AND deleted_at IS NULL ORDER BY rowid", id=cart_id)
    return [
        {
            "line_id": line["line_id"],
            "item_id": line["item_id"],
            "name": line["name_snapshot"],
            "quantity": line["quantity"],
            "unit_price_cents": line["unit_price_cents"],
            "line_total_cents": line["line_total_cents"],
            "modifiers": _chosen_modifiers(tk, "cart_item_modifiers", "line_id", line["line_id"]),
        }
        for line in lines
    ]


def _cart_view(tk, cart: dict[str, Any]) -> dict[str, Any]:
    return {**cart, "items": _cart_lines(tk, cart["cart_id"])}


def _cart(tk, cart_id: Any, *, editable: bool = False) -> dict[str, Any]:
    cart = _live(tk, "carts", cart_id, "cart")
    _owned(tk, cart, "cart")
    if editable and cart["status"] != "ACTIVE":
        raise invalid_transition(f"Only ACTIVE carts can be changed or checked out; this cart is {cart['status']}.", current=cart["status"], allowed=["ACTIVE"])
    return cart


def _resubtotal(tk, cart_id: Any) -> dict[str, Any]:
    subtotal = _number(tk, "SELECT COALESCE(SUM(line_total_cents), 0) FROM cart_items WHERE cart_id = :id AND deleted_at IS NULL", id=cart_id)
    return tk.update("carts", cart_id, {"subtotal_cents": subtotal, "updated_at": _stamp(tk)})


def _sellable(tk, store_id: Any, item_id: Any, quantity: int) -> dict[str, Any]:
    """The menu item, if this many can be sold now. ``store_id`` (when given) is the store whose menu it must be on."""
    item = _live(tk, "menu_items", item_id, "menu item")
    if store_id is not None and item["store_id"] != store_id:
        raise validation_error(f"{item['name']} is not on this store's menu.", field="item_id", item_id=item_id)
    if not item["is_available"]:
        raise conflict(f"{item['name']} is currently unavailable.", item_id=item_id)
    if item["inventory"] is not None and quantity > item["inventory"]:
        raise conflict(f"Only {item['inventory']} of {item['name']} left.", item_id=item_id, inventory=item["inventory"])
    return item


def _add_line(tk, cart_id: Any, store_id: Any, item_id: Any, quantity: Any, modifiers: Any = None) -> None:
    quantity = _whole(quantity, "quantity", least=1)
    item = _sellable(tk, store_id, item_id, quantity)
    chosen: list[dict[str, Any]] = []
    for entry in modifiers or []:
        modifier_id = entry.get("modifier_id") if isinstance(entry, dict) else entry
        modifier = _live(tk, "item_modifiers", modifier_id, "modifier")
        if modifier["item_id"] != item["item_id"]:
            raise validation_error(f"Modifier {modifier['name']!r} does not belong to {item['name']}.", field="modifiers", modifier_id=modifier_id)
        if any(other["modifier_id"] == modifier["modifier_id"] for other in chosen):
            raise validation_error(f"Modifier {modifier['name']!r} is listed twice.", field="modifiers", modifier_id=modifier_id)
        chosen.append(modifier)
    extras = sum(int(modifier["price_cents"] or 0) for modifier in chosen)
    line = tk.insert(
        "cart_items",
        {"cart_id": cart_id, "item_id": item["item_id"], "name_snapshot": item["name"], "quantity": quantity, "unit_price_cents": item["price_cents"], "line_total_cents": quantity * (int(item["price_cents"] or 0) + extras)},
    )
    for modifier in chosen:
        tk.insert("cart_item_modifiers", {"line_id": line["line_id"], "modifier_id": modifier["modifier_id"], "price_cents": modifier["price_cents"], "quantity": 1})


def _set_quantity(tk, cart: dict[str, Any], line: dict[str, Any], quantity: int) -> None:
    _sellable(tk, None, line["item_id"], quantity)  # the line is already in the cart: only stock is checked again
    extras = _number(tk, "SELECT COALESCE(SUM(price_cents * quantity), 0) FROM cart_item_modifiers WHERE line_id = :id AND deleted_at IS NULL", id=line["line_id"])
    tk.update("cart_items", line["line_id"], {"quantity": quantity, "line_total_cents": quantity * (int(line["unit_price_cents"] or 0) + extras)})


def create_cart(tk, user_id, store_id, items, persona_id=None, notes=None):
    me = _me(tk)
    user = _live(tk, "users", user_id, "user")
    if me["user_type"] != "admin" and user["user_id"] != me["user_id"]:
        raise permission_denied("You can only create a cart for yourself.")
    _live(tk, "stores", store_id, "store")
    if persona_id is not None:
        _persona_of(tk, persona_id, user)
    if not isinstance(items, list) or not items:
        raise validation_error("items must list at least one item.", field="items")
    cart = tk.insert(
        "carts",
        {"user_id": user["user_id"], "persona_id": persona_id, "store_id": store_id, "status": "ACTIVE", "subtotal_cents": 0, "currency": "USD", "notes": _text(notes, "notes", least=0, most=1000) if notes is not None else None, "expires_at": _stamp(tk, hours=CART_HOURS)},
    )
    for entry in items:
        if not isinstance(entry, dict):
            raise validation_error("Each item must be an object with item_id and quantity.", field="items")
        _add_line(tk, cart["cart_id"], store_id, entry.get("item_id"), entry.get("quantity"), entry.get("modifiers"))
    return _cart_view(tk, _resubtotal(tk, cart["cart_id"]))


def get_cart(tk, cart_id):
    return _cart_view(tk, _cart(tk, cart_id))


def update_cart_items(tk, cart_id, ops):
    cart = _cart(tk, cart_id, editable=True)
    if not isinstance(ops, list) or not ops:
        raise validation_error("ops must list at least one operation.", field="ops")
    for index, op in enumerate(ops):
        kind = op.get("op") if isinstance(op, dict) else None
        field = f"ops[{index}]"
        if kind == "add":
            if op.get("item_id") in (None, "") or op.get("quantity") is None:
                raise validation_error("An 'add' operation needs item_id and quantity.", field=field)
            quantity = _whole(op["quantity"], f"{field}.quantity", least=1)
            plain = _one(
                tk,
                "SELECT c.* FROM cart_items c WHERE c.cart_id = :cart AND c.item_id = :item AND c.deleted_at IS NULL "
                "AND NOT EXISTS (SELECT 1 FROM cart_item_modifiers m WHERE m.line_id = c.line_id AND m.deleted_at IS NULL) ORDER BY c.rowid LIMIT 1",
                cart=cart_id,
                item=op["item_id"],
            )
            if plain:  # the same item again: one line, more of it
                _set_quantity(tk, cart, plain, plain["quantity"] + quantity)
            else:
                _add_line(tk, cart_id, cart["store_id"], op["item_id"], quantity)
        elif kind in ("update", "remove"):
            if op.get("line_id") in (None, ""):
                raise validation_error(f"An {kind!r} operation needs line_id.", field=field)
            line = _one(tk, "SELECT * FROM cart_items WHERE line_id = :id AND cart_id = :cart AND deleted_at IS NULL", id=op["line_id"], cart=cart_id)
            if line is None:
                raise not_found("cart line", op["line_id"], cart_id=cart_id)
            if kind == "remove":
                _soft_delete(tk, "cart_items", line["line_id"])
            else:
                if op.get("quantity") is None:
                    raise validation_error("An 'update' operation needs quantity.", field=field)
                _set_quantity(tk, cart, line, _whole(op["quantity"], f"{field}.quantity", least=1))
        else:
            raise validation_error("op must be 'add', 'update' or 'remove'.", field=field)
    return _cart_view(tk, _resubtotal(tk, cart_id))


def update_cart(tk, cart_id, notes=None, persona_id=None):
    cart = _cart(tk, cart_id, editable=True)
    changes: dict[str, Any] = {}
    if notes is not None:
        changes["notes"] = _text(notes, "notes", least=0, most=1000)
    if persona_id is not None:
        changes["persona_id"] = _persona_of(tk, persona_id, _live(tk, "users", cart["user_id"], "user"))["persona_id"]
    if not changes:
        raise validation_error("Give at least one of notes or persona_id.")
    return tk.update("carts", cart_id, {**changes, "updated_at": _stamp(tk)})


def delete_cart(tk, cart_id):
    cart = _cart(tk, cart_id)
    if cart["status"] in ("COMPLETED", "EXPIRED"):
        raise invalid_transition(f"A {cart['status']} cart cannot be deleted.", current=cart["status"], allowed=["ACTIVE", "CHECKOUT_IN_PROGRESS"])
    stamp = _stamp(tk)
    pending = _open_checkout(tk, cart_id)
    if pending:  # an unfinished checkout goes with the cart, and its payment hold is released
        tk.update("checkouts", pending["checkout_id"], {"status": "EXPIRED"})
        tk.db.execute("UPDATE payment_authorizations SET status = 'EXPIRED', updated_at = :now WHERE checkout_id = :id AND status = 'AUTHORIZED'", now=stamp, id=pending["checkout_id"])
    tk.update("carts", cart_id, {"status": "EXPIRED", "expires_at": stamp, "deleted_at": stamp})
    return {"cart_id": cart_id, "deleted": True, "deleted_at": stamp}


def list_carts(tk):
    me = _me(tk)
    if me["user_type"] == "merchant":
        raise permission_denied("Carts are not accessible to merchants.", role="merchant")
    where = "deleted_at IS NULL" if me["user_type"] == "admin" else "deleted_at IS NULL AND user_id = :me"
    params = {} if me["user_type"] == "admin" else {"me": me["user_id"]}
    total = int(tk.db.scalar(f"SELECT COUNT(*) FROM carts WHERE {where}", params) or 0)
    rows = tk.db.query(f"SELECT * FROM carts WHERE {where} ORDER BY COALESCE(updated_at, created_at) DESC, cart_id LIMIT {LIST_CAP}", params)
    keep = ("cart_id", "user_id", "persona_id", "store_id", "status", "currency", "subtotal_cents", "notes", "created_at", "updated_at")
    carts = [{**{key: row[key] for key in keep}, "item_count": _number(tk, "SELECT COALESCE(SUM(quantity), 0) FROM cart_items WHERE cart_id = :id AND deleted_at IS NULL", id=row["cart_id"])} for row in rows]
    return {"carts": carts, "total": total}


# --------------------------------------------------------------------------- coupons, checkout and payment
def _coupon(tk, code: Any) -> dict[str, Any]:
    text = _text(code, "coupon_code", most=64)
    coupon = _one(tk, "SELECT * FROM coupons WHERE upper(code) = upper(:code) AND deleted_at IS NULL ORDER BY coupon_id LIMIT 1", code=text)
    if coupon is None:
        raise not_found("coupon", text)
    return coupon


def _coupon_check(tk, coupon: dict[str, Any], subtotal: int) -> tuple[str | None, int]:
    """Why the coupon cannot be used on this subtotal (``None`` when it can), and the discount in cents."""
    now = _stamp(tk)
    if not coupon["is_active"]:
        return "This coupon is not active.", 0
    if coupon["valid_from"] and now < str(coupon["valid_from"]):
        return "This coupon is not valid yet.", 0
    if coupon["valid_to"] and now > str(coupon["valid_to"]):
        return "This coupon has expired.", 0
    if coupon["usage_limit"] is not None and int(coupon["used_count"] or 0) >= coupon["usage_limit"]:
        return "This coupon has reached its usage limit.", 0
    if coupon["min_order_cents"] and subtotal < coupon["min_order_cents"]:
        return f"This coupon needs a subtotal of at least {coupon['min_order_cents']} cents; the cart has {subtotal}.", 0
    value = int(coupon["value"] or 0)
    return None, (subtotal * value // 100 if coupon["type"] == "percentage" else min(value, subtotal))


def _cart_coupon(tk, cart_id: Any) -> dict[str, Any] | None:
    """The coupon that ``apply_coupon`` put on this cart, if it still exists."""
    return _one(
        tk,
        "SELECT c.* FROM cart_coupons x JOIN coupons c ON c.coupon_id = x.coupon_id WHERE x.cart_id = :id AND x.deleted_at IS NULL AND c.deleted_at IS NULL",
        id=cart_id,
    )


def _totals(tk, cart: dict[str, Any], discount: int) -> dict[str, Any]:
    store = tk.get("stores", cart["store_id"]) or {}
    subtotal = int(cart["subtotal_cents"] or 0)
    fee = int(store.get("delivery_fee_cents") or 0)
    tax = ((subtotal - discount) * TAX_PERCENT + 50) // 100
    return {"subtotal_cents": subtotal, "discount_cents": discount, "delivery_fee_cents": fee, "tax_cents": tax, "total_cents": subtotal - discount + fee + tax, "currency": cart["currency"] or "USD"}


def _open_checkout(tk, cart_id: Any) -> dict[str, Any] | None:
    """The cart's checkout that is authorized and has not become an order yet."""
    return _one(
        tk,
        "SELECT k.* FROM checkouts k WHERE k.cart_id = :id AND k.status = 'AUTHORIZED' AND k.deleted_at IS NULL "
        "AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.checkout_id = k.checkout_id) ORDER BY k.created_at DESC, k.rowid DESC LIMIT 1",
        id=cart_id,
    )


def _authorization(tk, checkout_id: Any) -> dict[str, Any] | None:
    return _one(tk, "SELECT * FROM payment_authorizations WHERE checkout_id = :id AND deleted_at IS NULL ORDER BY created_at DESC, rowid DESC LIMIT 1", id=checkout_id)


def _payment_method_of(tk, payment_method_id: Any, user: dict[str, Any]) -> dict[str, Any]:
    method = _live(tk, "payment_methods", payment_method_id, "payment method")
    if method["user_id"] != user["user_id"]:
        raise validation_error("payment_method_id must be one of the user's own payment methods.", field="payment_method_id")
    now = _clock(tk)
    if method["exp_year"] and (int(method["exp_year"]), int(method["exp_month"] or 12)) < (now.year, now.month):
        raise validation_error("This card has expired.", field="payment_method_id", exp_month=method["exp_month"], exp_year=method["exp_year"])
    return method


def _authorize(tk, checkout: dict[str, Any], method: dict[str, Any], *, capture: bool, order_id: Any = None) -> dict[str, Any]:
    key = tk.new_id("payment_authorizations")
    stamp = _stamp(tk)
    provider = str(method["provider"] or "card")
    return tk.insert(
        "payment_authorizations",
        {
            "payment_authorization_id": key,
            "checkout_id": checkout["checkout_id"],
            "payment_method_id": method["payment_method_id"],
            "order_id": order_id,
            "status": "CAPTURED" if capture else "AUTHORIZED",
            "amount_cents": checkout["total_cents"],
            "currency": checkout["currency"] or "USD",
            "provider": provider,
            "provider_transaction_id": f"{re.sub(r'[^a-z]', '', provider.lower())[:3].upper() or 'PAY'}_{_token(key, 'transaction')}",
            "authorized_at": stamp,
            "captured_at": stamp if capture else None,
            "idempotency_key": str(uuid.uuid5(uuid.NAMESPACE_URL, f"doordash:authorization:{key}")),
        },
    )


def _checkout_view(tk, checkout: dict[str, Any]) -> dict[str, Any]:
    authorization = _authorization(tk, checkout["checkout_id"])
    preview = {key: checkout[key] for key in ("subtotal_cents", "discount_cents", "delivery_fee_cents", "tax_cents", "total_cents", "currency")}
    return {**checkout, "order_preview": preview, "payment_authorization_id": authorization["payment_authorization_id"] if authorization else None}


def create_checkout(tk, cart_id, user_id, address_id, payment_method_id, persona_id=None, coupon_code=None):
    cart = _cart(tk, cart_id, editable=True)
    user = _live(tk, "users", user_id, "user")
    if cart["user_id"] != user["user_id"]:
        raise validation_error("This cart belongs to a different user.", field="user_id")
    if not _number(tk, "SELECT COUNT(*) FROM cart_items WHERE cart_id = :id AND deleted_at IS NULL", id=cart_id):
        raise validation_error("The cart is empty.", field="cart_id")
    _live(tk, "stores", cart["store_id"], "store")
    if persona_id is not None:
        _persona_of(tk, persona_id, user)
    address = _live(tk, "addresses", address_id, "address")
    if address["user_id"] != user["user_id"]:
        raise validation_error("address_id must be one of the user's own addresses.", field="address_id")
    if not address["is_deliverable"]:
        raise validation_error("This address cannot be delivered to.", field="address_id")
    store = tk.get("stores", cart["store_id"]) or {}
    if None not in (store.get("lat"), store.get("lng"), address["lat"], address["lng"], store.get("delivery_radius_km")):
        distance = _km(address["lat"], address["lng"], store["lat"], store["lng"])
        if distance > float(store["delivery_radius_km"]):
            raise validation_error(
                f"This address is {distance:.1f} km from the store, outside its {float(store['delivery_radius_km']):g} km delivery radius.",
                field="address_id",
                distance_km=round(distance, 1),
                delivery_radius_km=store["delivery_radius_km"],
            )
    method = _payment_method_of(tk, payment_method_id, user)
    coupon, discount = None, 0
    if coupon_code not in (None, ""):
        coupon = _coupon(tk, coupon_code)
        problem, discount = _coupon_check(tk, coupon, int(cart["subtotal_cents"] or 0))
        if problem:
            raise validation_error(problem, field="coupon_code", coupon_code=coupon["code"])
    else:  # no code given: the coupon applied to the cart earlier counts, as long as it can still be used
        coupon = _cart_coupon(tk, cart_id)
        if coupon is not None:
            problem, discount = _coupon_check(tk, coupon, int(cart["subtotal_cents"] or 0))
            if problem:
                coupon, discount = None, 0
    key = tk.new_id("checkouts")
    checkout = tk.insert(
        "checkouts",
        {
            "checkout_id": key,
            "cart_id": cart_id,
            "user_id": user["user_id"],
            "payment_method_id": method["payment_method_id"],
            "coupon_id": coupon["coupon_id"] if coupon else None,
            **_totals(tk, cart, discount),
            "status": "AUTHORIZED",
            "idempotency_key": str(uuid.uuid5(uuid.NAMESPACE_URL, f"doordash:checkout:{key}")),
            "expires_at": _stamp(tk, minutes=CHECKOUT_MINUTES),
        },
    )
    _authorize(tk, checkout, method, capture=False)
    tk.update("carts", cart_id, {"status": "CHECKOUT_IN_PROGRESS", **({"persona_id": persona_id} if persona_id is not None else {})})
    return _checkout_view(tk, checkout)


def get_checkout(tk, checkout_id):
    checkout = _live(tk, "checkouts", checkout_id, "checkout")
    _owned(tk, checkout, "checkout")
    return _checkout_view(tk, checkout)


def _luhn(number: str) -> bool:
    total = 0
    for index, digit in enumerate(reversed(number)):
        value = int(digit) * (2 if index % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def _brand(number: str) -> str:
    if number.startswith("4"):
        return "Visa"
    if number[:2] in ("34", "37"):
        return "American Express"
    if 51 <= int(number[:2]) <= 55 or 2221 <= int(number[:4]) <= 2720:
        return "Mastercard"
    if number.startswith(("6011", "65")):
        return "Discover"
    return "Card"


def _method_view(row: dict[str, Any]) -> dict[str, Any]:
    """A payment method the way it may be shown: never the token, never more than the last four digits."""
    last4 = str(row["last4"])[-4:] if row.get("last4") not in (None, "") else None
    keep = ("payment_method_id", "user_id", "provider", "brand", "exp_month", "exp_year", "created_at")
    return {**{key: row[key] for key in keep}, "last4": last4, "is_default": bool(row["is_default"])}


def tokenize_payment_method(tk, card):
    me = _me(tk)
    if not isinstance(card, dict):
        raise validation_error("card must be an object.", field="card")
    number = re.sub(r"[\s-]", "", str(card.get("number") or ""))
    if not re.fullmatch(r"\d{13,19}", number) or not _luhn(number):
        raise validation_error("card.number is not a valid card number.", field="card.number")
    month = _whole(card.get("exp_month"), "card.exp_month", least=1, most=12)
    year = _whole(card.get("exp_year"), "card.exp_year", least=2000, most=2100)
    now = _clock(tk)
    if (year, month) < (now.year, now.month):
        raise validation_error("This card has expired.", field="card.exp_year")
    if not re.fullmatch(r"\d{3,4}", str(card.get("cvc") or "")):
        raise validation_error("card.cvc must be 3 or 4 digits.", field="card.cvc")
    _text(card.get("name"), "card.name", most=255)
    if card.get("billing_address_id") is not None:
        address = _live(tk, "addresses", card["billing_address_id"], "address")
        if address["user_id"] != me["user_id"]:
            raise validation_error("card.billing_address_id must be one of your own addresses.", field="card.billing_address_id")
    key = tk.new_id("payment_methods")
    first = not _number(tk, "SELECT COUNT(*) FROM payment_methods WHERE user_id = :id AND deleted_at IS NULL", id=me["user_id"])
    # Only what a real vault would keep: an opaque token (made from the new record's id, not from the card), the brand and the last four digits.
    row = tk.insert(
        "payment_methods",
        {"payment_method_id": key, "user_id": me["user_id"], "provider": "stripe", "payment_token": f"tok_{_token(key, 'vault', length=24)}", "brand": _brand(number), "last4": number[-4:], "exp_month": month, "exp_year": year, "is_default": first},
    )
    return _method_view(row)


def get_payment_method(tk, payment_method_id):
    row = _live(tk, "payment_methods", payment_method_id, "payment method")
    _owned(tk, row, "payment method")
    return _method_view(row)


def charge_payment(tk, checkout_id, payment_method_id, amount_cents, currency=None, capture=None):
    checkout = _live(tk, "checkouts", checkout_id, "checkout")
    _owned(tk, checkout, "checkout")
    method = _payment_method_of(tk, payment_method_id, _live(tk, "users", checkout["user_id"], "user"))
    wanted = str(currency or "USD").upper()
    if wanted != str(checkout["currency"] or "USD").upper():
        raise validation_error(f"This checkout is in {checkout['currency']}.", field="currency")
    if amount_cents != checkout["total_cents"]:
        raise validation_error(f"amount_cents must equal the checkout total of {checkout['total_cents']}.", field="amount_cents", total_cents=checkout["total_cents"])
    current = _authorization(tk, checkout_id)
    if current is not None and current["status"] == "CAPTURED":
        raise invalid_transition("This checkout has already been paid: its payment is CAPTURED.", current="CAPTURED", payment_authorization_id=current["payment_authorization_id"])
    if current is not None and current["status"] == "AUTHORIZED":
        if not capture:
            raise conflict("This checkout already has an authorized payment; pass capture=true to capture it.", payment_authorization_id=current["payment_authorization_id"])
        if current["payment_method_id"] != method["payment_method_id"]:
            raise validation_error("The authorized payment was made with a different payment method.", field="payment_method_id", payment_method_id=current["payment_method_id"])
        return tk.update("payment_authorizations", current["payment_authorization_id"], {"status": "CAPTURED", "captured_at": _stamp(tk)})
    # No usable payment (none yet, or the last one FAILED / EXPIRED): pay again with this method.
    order = _one(tk, "SELECT order_id FROM orders WHERE checkout_id = :id AND deleted_at IS NULL", id=checkout_id)
    row = _authorize(tk, checkout, method, capture=bool(capture), order_id=order["order_id"] if order else None)
    tk.update("checkouts", checkout_id, {"status": "AUTHORIZED", "payment_method_id": method["payment_method_id"], "expires_at": _stamp(tk, minutes=CHECKOUT_MINUTES)})
    return row


def _refunded(tk, authorization_id: Any) -> int:
    return _number(tk, "SELECT COALESCE(SUM(amount_cents), 0) FROM refunds WHERE payment_authorization_id = :id AND status IN ('SUCCESS', 'PENDING') AND deleted_at IS NULL", id=authorization_id)


def _order_payment(tk, order_id: Any) -> dict[str, Any] | None:
    return _one(tk, "SELECT * FROM payment_authorizations WHERE order_id = :id AND deleted_at IS NULL ORDER BY (status = 'CAPTURED') DESC, created_at DESC, rowid DESC LIMIT 1", id=order_id)


def _refund(tk, order: dict[str, Any], authorization: dict[str, Any] | None, amount: int, reason: str, method: str, dispute_id: Any = None) -> dict[str, Any]:
    if authorization is None:
        raise invalid_transition("This order has no payment that could be refunded.", current=None)
    if authorization["status"] != "CAPTURED":
        raise invalid_transition(f"Only captured payments can be refunded; this payment is {authorization['status']}.", current=authorization["status"], allowed=["CAPTURED"])
    left = int(authorization["amount_cents"] or 0) - _refunded(tk, authorization["payment_authorization_id"])
    if amount > left:
        raise validation_error(f"amount_cents is more than what can still be refunded ({left} cents).", field="amount_cents", refundable_cents=left)
    key = tk.new_id("refunds")
    return tk.insert(
        "refunds",
        {
            "refund_id": key,
            "order_id": order["order_id"],
            "payment_authorization_id": authorization["payment_authorization_id"],
            "dispute_id": dispute_id,
            "amount_cents": amount,
            "currency": authorization["currency"] or order["currency"] or "USD",
            "status": "SUCCESS",
            "reason": reason,
            "refund_method": method,
            "processed_by": tk.principal_id(),
            "provider_refund_id": f"re_{authorization['provider'] or 'psp'}_{_token(key, 'refund', length=8)}",
            "refunded_at": _stamp(tk),
        },
    )


def refund_payment(tk, order_id, payment_authorization_id, amount_cents, reason=None):
    me = _me(tk)
    order = _live(tk, "orders", order_id, "order")
    authorization = _live(tk, "payment_authorizations", payment_authorization_id, "payment authorization")
    store = tk.get("stores", order["store_id"]) or {}
    if me["user_type"] != "admin" and store.get("owner_user_id") != me["user_id"]:
        raise permission_denied("Refunds are issued by an admin or by the merchant who owns the store.")
    if authorization["order_id"] != order_id:
        raise validation_error("This payment does not belong to this order.", field="payment_authorization_id")
    return _refund(tk, order, authorization, _whole(amount_cents, "amount_cents", least=1), _text(reason, "reason", least=0, most=500) or "Refund issued", "ORIGINAL")


def validate_coupon(tk, coupon_code, cart_id):
    coupon = _coupon(tk, coupon_code)
    cart = _cart(tk, cart_id)
    problem, discount = _coupon_check(tk, coupon, int(cart["subtotal_cents"] or 0))
    return {"coupon_code": coupon["code"], "valid": problem is None, "discount_cents": discount, "min_order_cents": coupon["min_order_cents"], "applies_to_store_id": None, "expires_at": coupon["valid_to"]}


def apply_coupon(tk, coupon_code, cart_id):
    """Puts the coupon on the cart, and on the cart's open checkout when there is one.

    A coupon on a cart is used by the next ``create_checkout`` that names no other code. When the
    cart is already being checked out, the checkout's totals and its payment hold change at once.
    """
    coupon = _coupon(tk, coupon_code)
    cart = _cart(tk, cart_id)
    if cart["status"] not in ("ACTIVE", "CHECKOUT_IN_PROGRESS"):
        raise invalid_transition(f"A coupon cannot be applied to a {cart['status']} cart.", current=cart["status"], allowed=["ACTIVE", "CHECKOUT_IN_PROGRESS"])
    problem, discount = _coupon_check(tk, coupon, int(cart["subtotal_cents"] or 0))
    if problem:
        raise validation_error(problem, field="coupon_code", coupon_code=coupon["code"])
    if tk.get("cart_coupons", cart_id) is None:
        tk.insert("cart_coupons", {"cart_id": cart_id, "coupon_id": coupon["coupon_id"]})
    else:
        tk.update("cart_coupons", cart_id, {"coupon_id": coupon["coupon_id"], "deleted_at": None})
    totals = _totals(tk, cart, discount)
    checkout = _open_checkout(tk, cart_id)
    if checkout is not None:
        tk.update("checkouts", checkout["checkout_id"], {"coupon_id": coupon["coupon_id"], **totals})
        tk.db.execute("UPDATE payment_authorizations SET amount_cents = :amount, updated_at = :now WHERE checkout_id = :id AND status = 'AUTHORIZED'", amount=totals["total_cents"], now=_stamp(tk), id=checkout["checkout_id"])
    return {"cart_id": cart_id, "coupon_code": coupon["code"], "applied": True, **totals}


# --------------------------------------------------------------------------- orders
def _audit(tk, order_id: Any, action: str, actor_id: Any, metadata: dict[str, Any]) -> None:
    tk.insert("order_audit_log", {"order_id": order_id, "action": action, "actor_id": actor_id, "metadata_json": metadata})


def _notify(tk, user_ids: list[Any], kind: str, title: str, body: str, data: dict[str, Any] | None = None, channels: list[str] | None = None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {"title": title, "body": body, "data": data or {}, "channels": channels or ["in_app"], **(extra or {})}
    notification = tk.insert("notifications", {"type": kind, "payload": payload, "sent_at": _stamp(tk)})
    for user_id in user_ids:
        tk.insert("user_notifications", {"notification_id": notification["notification_id"], "user_id": user_id, "is_read": False})
    return notification


def _order_lines(tk, order_id: Any) -> list[dict[str, Any]]:
    lines = _rows(tk, "SELECT * FROM order_items WHERE order_id = :id AND deleted_at IS NULL ORDER BY rowid", id=order_id)
    return [
        {
            "order_item_id": line["order_item_id"],
            "item_id": line["item_id"],
            "name": line["name_snapshot"],
            "quantity": line["quantity"],
            "unit_price_cents": line["unit_price_cents"],
            "line_total_cents": line["line_total_cents"],
            "modifiers": _chosen_modifiers(tk, "order_item_modifiers", "order_item_id", line["order_item_id"]),
        }
        for line in lines
    ]


def _charges(order: dict[str, Any]) -> dict[str, Any]:
    fee, tax, discount, total = (int(order[key] or 0) for key in ("delivery_fee_cents", "tax_cents", "discount_cents", "total_cents"))
    return {"subtotal_cents": total - fee - tax + discount, "discount_cents": discount, "delivery_fee_cents": fee, "tax_cents": tax, "total_cents": total, "currency": order["currency"]}


def _audit_rows(tk, order_id: Any) -> list[dict[str, Any]]:
    rows = _rows(tk, "SELECT * FROM order_audit_log WHERE order_id = :id AND deleted_at IS NULL ORDER BY created_at, rowid", id=order_id)
    return [{**row, "metadata": _loads(row["metadata_json"], {})} for row in rows]


def _history(tk, order_id: Any) -> list[dict[str, Any]]:
    history = []
    for row in _audit_rows(tk, order_id):
        status = row["metadata"].get("new_status") or row["metadata"].get("status")
        if status:
            history.append({"status": status, "at": row["created_at"], "actor_id": row["actor_id"], "note": row["metadata"].get("reason")})
    return history


def _tracking(tk, order_id: Any) -> dict[str, Any] | None:
    delivery = _one(tk, "SELECT * FROM deliveries WHERE order_id = :id AND deleted_at IS NULL ORDER BY created_at DESC, rowid DESC LIMIT 1", id=order_id)
    if delivery is None:
        return None
    driver = tk.get("drivers", delivery["driver_id"]) if delivery["driver_id"] else None
    spot = _one(tk, "SELECT lat, lng, timestamp FROM delivery_locations WHERE delivery_id = :id AND deleted_at IS NULL ORDER BY sequence_number DESC, timestamp DESC LIMIT 1", id=delivery["delivery_id"])
    return {
        **{key: delivery[key] for key in ("delivery_id", "status", "provider", "provider_delivery_id", "eta_minutes", "pickup_eta", "dropoff_eta")},
        "driver": {key: driver[key] for key in ("driver_id", "name", "phone", "vehicle_type")} if driver else None,
        "last_location": spot,
    }


def _order(tk, order_id: Any) -> dict[str, Any]:
    order = _live(tk, "orders", order_id, "order")
    me = _me(tk)
    if me["user_type"] != "admin" and order["user_id"] != me["user_id"]:
        store = tk.get("stores", order["store_id"]) or {}
        if store.get("owner_user_id") != me["user_id"]:
            raise permission_denied("This order belongs to another user.")
    return order


def place_order(tk, checkout_id, cart_id, delivery_instructions=None, requested_delivery_time=None):
    checkout = _live(tk, "checkouts", checkout_id, "checkout")
    _owned(tk, checkout, "checkout")
    cart = _live(tk, "carts", cart_id, "cart")
    if checkout["cart_id"] != cart["cart_id"]:
        raise validation_error("This checkout was created for a different cart.", field="cart_id", checkout_cart_id=checkout["cart_id"])
    if checkout["status"] != "AUTHORIZED":
        raise invalid_transition(f"Only AUTHORIZED checkouts can become an order; this checkout is {checkout['status']}.", current=checkout["status"], allowed=["AUTHORIZED"])
    existing = _one(tk, "SELECT order_id FROM orders WHERE checkout_id = :id AND deleted_at IS NULL", id=checkout_id)
    if existing:
        raise conflict("An order has already been placed with this checkout.", order_id=existing["order_id"])
    now = _stamp(tk)
    if checkout["expires_at"] and str(checkout["expires_at"]) < now:
        raise invalid_transition("This checkout has expired; create a new one.", current="EXPIRED", expired_at=checkout["expires_at"])
    authorization = _authorization(tk, checkout_id)
    if authorization is None or authorization["status"] not in ("AUTHORIZED", "CAPTURED"):
        raise conflict("This checkout has no authorized payment; pay for it with charge_payment first.")
    store = _live(tk, "stores", cart["store_id"], "store")
    lines = _rows(tk, "SELECT * FROM cart_items WHERE cart_id = :id AND deleted_at IS NULL ORDER BY rowid", id=cart_id)
    if not lines:
        raise validation_error("The cart is empty.", field="cart_id")
    instructions = _text(delivery_instructions, "delivery_instructions", least=0, most=500) if delivery_instructions is not None else None
    minutes = int(store["delivery_time_min"] or 30)
    arrival = _clock(tk) + timedelta(minutes=minutes)
    if requested_delivery_time not in (None, ""):
        arrival = _moment(requested_delivery_time, "requested_delivery_time")
        if arrival < _clock(tk):
            raise validation_error("requested_delivery_time must be in the future.", field="requested_delivery_time", now=now)
    for line in lines:  # stock is taken at the moment the order is placed
        item = tk.get("menu_items", line["item_id"])
        if item is None or item["deleted_at"] or not item["is_available"]:
            raise conflict(f"{line['name_snapshot']} is no longer available.", item_id=line["item_id"])
        if item["inventory"] is not None:
            if item["inventory"] < line["quantity"]:
                raise conflict(f"Only {item['inventory']} of {item['name']} left.", item_id=item["item_id"], inventory=item["inventory"])
            tk.update("menu_items", item["item_id"], {"inventory": item["inventory"] - line["quantity"]}, touch=False)
    key = tk.new_id("orders")
    order = tk.insert(
        "orders",
        {
            "order_id": key,
            "checkout_id": checkout_id,
            "cart_id": cart_id,
            "user_id": checkout["user_id"],
            "store_id": store["store_id"],
            "status": "PENDING",
            "placed_at": now,
            "estimated_delivery_time": arrival.strftime(STAMP),
            **{column: checkout[column] for column in ("total_cents", "currency", "delivery_fee_cents", "tax_cents", "discount_cents")},
            "store_confirmation_id": f"STORE-{_token(key, 'store', length=8).upper()}",
            "request_notes": cart["notes"],
            "delivery_instructions": instructions,
            "idempotency_key": f"order_{_clock(tk):%Y%m%d}_{_token(key, 'order')}",
        },
    )
    for line in lines:
        copy = tk.insert("order_items", {"order_id": key, **{column: line[column] for column in ("item_id", "name_snapshot", "quantity", "unit_price_cents", "line_total_cents")}})
        for modifier in _rows(tk, "SELECT * FROM cart_item_modifiers WHERE line_id = :id AND deleted_at IS NULL ORDER BY rowid", id=line["line_id"]):
            tk.insert("order_item_modifiers", {"order_item_id": copy["order_item_id"], "modifier_id": modifier["modifier_id"], "price_cents": modifier["price_cents"], "quantity": modifier["quantity"]})
    tk.update("payment_authorizations", authorization["payment_authorization_id"], {"order_id": key, "status": "CAPTURED", "captured_at": authorization["captured_at"] or now})
    tk.update("carts", cart_id, {"status": "COMPLETED"})
    if checkout["coupon_id"]:
        tk.db.execute("UPDATE coupons SET used_count = COALESCE(used_count, 0) + 1, updated_at = :now WHERE coupon_id = :id", now=now, id=checkout["coupon_id"])
    delivery = tk.new_id("deliveries")
    tk.insert(
        "deliveries",
        {
            "delivery_id": delivery,
            "order_id": key,
            "provider_delivery_id": f"INT-{_token(delivery, 'delivery', length=10).upper()}",
            "provider": "internal",
            "status": "REQUESTED",
            "eta_minutes": minutes,
            "pickup_eta": (_clock(tk) + timedelta(minutes=minutes // 2)).strftime(STAMP),
            "dropoff_eta": arrival.strftime(STAMP),
        },
    )
    _audit(tk, key, "order.created", checkout["user_id"], {"status": "PENDING", "total_cents": order["total_cents"], "store_id": store["store_id"], "store_confirmation_id": order["store_confirmation_id"]})
    _notify(tk, [checkout["user_id"]], "ORDER_CREATED", "Order Confirmed", f"We've received your {lines[0]['name_snapshot']} order. Sit tight!", {"order_id": key})
    return order


def get_order(tk, order_id):
    order = _order(tk, order_id)
    return {**order, "items": _order_lines(tk, order_id), "charges": _charges(order), "status_history": _history(tk, order_id), "tracking": _tracking(tk, order_id)}


def cancel_order(tk, order_id, reason=None):
    order = _order(tk, order_id)
    if order["status"] != "PENDING":
        raise invalid_transition(f"Only PENDING orders can be cancelled; this order is {order['status']}.", current=order["status"], allowed=["PENDING"])
    reason = _text(reason, "reason", least=0, most=500) if reason is not None else ""
    now = _stamp(tk)
    tk.update("orders", order_id, {"status": "CANCELLED"})
    tk.db.execute("UPDATE deliveries SET status = 'CANCELLED', updated_at = :now WHERE order_id = :id AND deleted_at IS NULL AND status != 'DELIVERED'", now=now, id=order_id)
    authorization = _order_payment(tk, order_id)
    refunded, refunded_at = 0, None
    if authorization is not None and authorization["status"] == "CAPTURED":
        refunded = int(authorization["amount_cents"] or 0) - _refunded(tk, authorization["payment_authorization_id"])
        if refunded > 0:
            refunded_at = _refund(tk, order, authorization, refunded, reason or "Order cancelled", "ORIGINAL")["refunded_at"]
    elif authorization is not None and authorization["status"] == "AUTHORIZED":
        tk.update("payment_authorizations", authorization["payment_authorization_id"], {"status": "EXPIRED"})  # the hold is released, nothing was charged
    for line in _rows(tk, "SELECT item_id, quantity FROM order_items WHERE order_id = :id AND deleted_at IS NULL", id=order_id):
        tk.db.execute("UPDATE menu_items SET inventory = inventory + :quantity WHERE item_id = :id AND inventory IS NOT NULL", quantity=line["quantity"], id=line["item_id"])
    _audit(tk, order_id, "order.cancelled", tk.principal_id(), {"old_status": "PENDING", "new_status": "CANCELLED", "reason": reason or "Cancelled on request"})
    _notify(tk, [order["user_id"]], "ORDER_UPDATE", "Order Cancelled", "Your order has been cancelled" + (" and refunded in full." if refunded else "."), {"order_id": order_id})
    message = f"The order was cancelled and {refunded} cents were refunded to the original payment method." if refunded else "The order was cancelled; nothing had been charged."
    return {"order_id": order_id, "cancellation_accepted": True, "status": "CANCELLED", "refunded_amount_cents": refunded, "refunded_at": refunded_at, "message": message}


def reorder(tk, order_id):
    order = _order(tk, order_id)
    _live(tk, "stores", order["store_id"], "store")
    cart = tk.insert("carts", {"user_id": order["user_id"], "store_id": order["store_id"], "status": "ACTIVE", "subtotal_cents": 0, "currency": order["currency"] or "USD", "expires_at": _stamp(tk, hours=CART_HOURS)})
    skipped = []
    for line in _rows(tk, "SELECT * FROM order_items WHERE order_id = :id AND deleted_at IS NULL ORDER BY rowid", id=order_id):
        item = tk.get("menu_items", line["item_id"])
        if item is None or item["deleted_at"] or not item["is_available"] or (item["inventory"] is not None and item["inventory"] < line["quantity"]):
            skipped.append(line["name_snapshot"])
            continue
        kept = [row["modifier_id"] for row in _rows(tk, "SELECT x.modifier_id FROM order_item_modifiers x JOIN item_modifiers m ON m.modifier_id = x.modifier_id WHERE x.order_item_id = :id AND x.deleted_at IS NULL AND m.deleted_at IS NULL AND m.item_id = :item", id=line["order_item_id"], item=item["item_id"])]
        _add_line(tk, cart["cart_id"], None, item["item_id"], line["quantity"], kept)  # whatever was ordered before may be ordered again
    if not _number(tk, "SELECT COUNT(*) FROM cart_items WHERE cart_id = :id AND deleted_at IS NULL", id=cart["cart_id"]):
        raise conflict("None of this order's items can be ordered any more.", unavailable=skipped)
    cart = _resubtotal(tk, cart["cart_id"])
    return {"old_order_id": order_id, "new_cart_id": cart["cart_id"], "store_id": cart["store_id"], "items": _cart_lines(tk, cart["cart_id"]), "subtotal_cents": cart["subtotal_cents"], "currency": cart["currency"], "created_at": cart["created_at"]}


def list_orders(tk):
    me = _me(tk)
    total = _number(tk, "SELECT COUNT(*) FROM orders WHERE user_id = :id AND deleted_at IS NULL", id=me["user_id"])
    rows = _rows(tk, f"SELECT * FROM orders WHERE user_id = :id AND deleted_at IS NULL ORDER BY placed_at DESC, order_id LIMIT {LIST_CAP}", id=me["user_id"])
    keep = ("order_id", "user_id", "store_id", "status", "placed_at", "estimated_delivery_time", "delivered_at", "total_cents", "currency")
    return {"orders": [{key: row[key] for key in keep} for row in rows], "total": total}


# --------------------------------------------------------------------------- admin: orders, stores, money
def search_orders(tk, **params):
    _admin_only(tk)
    first, last = _window(params)
    limit, offset = _page(params.get("limit"), params.get("offset"), 50)
    bind: dict[str, Any] = {}
    where = "o.deleted_at IS NULL" + _in_window("o.placed_at", first, last, bind)
    status = params.get("status")
    if status not in (None, ""):
        if status not in ORDER_STATUSES:
            raise validation_error(f"status must be one of {', '.join(ORDER_STATUSES)}.", field="status", value=status)
        where += " AND o.status = :status"
        bind["status"] = status
    if params.get("min_total_cents") is not None:
        where += " AND o.total_cents >= :least"
        bind["least"] = _whole(params["min_total_cents"], "min_total_cents", least=0)
    total = int(tk.db.scalar(f"SELECT COUNT(*) FROM orders o WHERE {where}", bind) or 0)
    rows = tk.db.query(
        "SELECT o.*, (SELECT p.status FROM payment_authorizations p WHERE p.order_id = o.order_id AND p.deleted_at IS NULL ORDER BY (p.status = 'CAPTURED') DESC, p.created_at DESC LIMIT 1) AS payment_status "
        f"FROM orders o WHERE {where} ORDER BY o.placed_at DESC, o.order_id LIMIT :limit OFFSET :offset",
        {**bind, "limit": limit, "offset": offset},
    )
    query = {"from": params.get("from"), "to": params.get("to"), "status": status or None, "min_total_cents": params.get("min_total_cents"), "limit": limit, "offset": offset}
    return {"query": query, "total": total, "orders": rows}


def get_order_details(tk, order_id):
    _admin_only(tk)
    order = _live(tk, "orders", order_id, "order")
    authorization = _order_payment(tk, order_id) or _authorization(tk, order["checkout_id"])
    payment = None
    if authorization is not None:
        method = tk.get("payment_methods", authorization["payment_method_id"]) if authorization["payment_method_id"] else None
        refunds = _rows(tk, "SELECT refund_id, amount_cents, currency, status, reason, refund_method, refunded_at FROM refunds WHERE order_id = :id AND deleted_at IS NULL ORDER BY created_at, rowid", id=order_id)
        payment = {
            **{key: authorization[key] for key in ("payment_authorization_id", "status", "amount_cents", "currency", "provider", "provider_transaction_id", "authorized_at", "captured_at")},
            "payment_method": _method_view(method) if method else None,
            "refunds": refunds,
            "refunded_cents": sum(int(refund["amount_cents"] or 0) for refund in refunds if refund["status"] == "SUCCESS"),
        }
    audit = _audit_rows(tk, order_id)
    actions: dict[str, int] = {}
    for row in audit:
        actions[row["action"]] = actions.get(row["action"], 0) + 1
    summary = {"entries": len(audit), "actions": actions, "last_action": audit[-1]["action"] if audit else None, "last_action_at": audit[-1]["created_at"] if audit else None}
    return {**order, "items": _order_lines(tk, order_id), "charges": _charges(order), "payment": payment, "fulfillment": _tracking(tk, order_id), "audit_summary": summary}


def list_store_onboarding(tk, onboarding_status=None, limit=None):
    _admin_only(tk)
    limit, _offset = _page(limit, None, 50)
    where, bind = "s.deleted_at IS NULL", {}
    if onboarding_status not in (None, ""):
        if onboarding_status not in ONBOARDING_STATUSES:
            raise validation_error(f"onboarding_status must be one of {', '.join(ONBOARDING_STATUSES)}.", field="onboarding_status", value=onboarding_status)
        where += " AND s.onboarding_status = :status"
        bind["status"] = onboarding_status
    total = int(tk.db.scalar(f"SELECT COUNT(*) FROM stores s WHERE {where}", bind) or 0)
    rows = tk.db.query(f"SELECT s.*, u.partner_id FROM stores s LEFT JOIN users u ON u.user_id = s.owner_user_id WHERE {where} ORDER BY s.created_at, s.store_id LIMIT :limit", {**bind, "limit": limit})
    stores = []
    for row in rows:
        documents = _rows(tk, "SELECT document_id, document_type, document_url FROM store_documents WHERE store_id = :id AND deleted_at IS NULL ORDER BY document_type, document_id", id=row["store_id"])
        stores.append({**row, "documents": documents})
    return {"total": total, "stores": stores}


def process_refund(tk, order_id, amount_cents, currency, reason, refund_method):
    _admin_only(tk)
    order = _live(tk, "orders", order_id, "order")
    if str(currency).upper() != str(order["currency"] or "USD").upper():
        raise validation_error(f"This order is in {order['currency']}.", field="currency")
    if refund_method not in ("ORIGINAL", "STORE_CREDIT"):
        raise validation_error("refund_method must be ORIGINAL or STORE_CREDIT.", field="refund_method")
    refund = _refund(tk, order, _order_payment(tk, order_id), _whole(amount_cents, "amount_cents", least=1), _text(reason, "reason", most=500), refund_method)
    return {**refund, "processed_at": refund["refunded_at"]}


def update_store_onboarding(tk, store_id, onboarding_status=None, notes=None):
    """Stores the new onboarding status and/or note. (The published parameter text says the status
    "will remain unchanged in database"; this gym does store it, otherwise the tool could not do
    what its own description promises.)"""
    me = _admin_only(tk)
    _live(tk, "stores", store_id, "store")
    changes: dict[str, Any] = {}
    if onboarding_status not in (None, ""):
        if onboarding_status not in ONBOARDING_STATUSES:
            raise validation_error(f"onboarding_status must be one of {', '.join(ONBOARDING_STATUSES)}.", field="onboarding_status", value=onboarding_status)
        changes["onboarding_status"] = onboarding_status
    if notes is not None:
        changes["status_note"] = _text(notes, "notes", least=0, most=1000)
    if not changes:
        raise validation_error("Give onboarding_status, notes or both.")
    store = tk.update("stores", store_id, {**changes, "updated_at": _stamp(tk)})
    return {"store_id": store_id, "onboarding_status": store["onboarding_status"], "updated_by": me["user_id"], "updated_at": store["updated_at"]}


def get_admin_metrics(tk, **params):
    _admin_only(tk)
    first, last = _window(params, required=True)
    granularity = params.get("granularity") or "daily"
    if granularity not in ("daily", "weekly", "monthly", "yearly"):
        raise validation_error("granularity must be daily, weekly, monthly or yearly.", field="granularity")
    bind: dict[str, Any] = {}
    rows = tk.db.query("SELECT substr(o.placed_at, 1, 10) AS day, o.status, o.total_cents FROM orders o WHERE o.deleted_at IS NULL AND o.placed_at IS NOT NULL" + _in_window("o.placed_at", first, last, bind) + " ORDER BY o.placed_at", bind)
    buckets: dict[str, dict[str, Any]] = {}
    revenue = paid = 0
    for row in rows:
        day = date.fromisoformat(row["day"])
        start = {"daily": day, "weekly": day - timedelta(days=day.weekday()), "monthly": day.replace(day=1), "yearly": day.replace(month=1, day=1)}[granularity].isoformat()
        bucket = buckets.setdefault(start, {"date": start, "count": 0, "revenue_cents": 0})
        bucket["count"] += 1
        if row["status"] != "CANCELLED":  # a cancelled order is counted, but brings no revenue
            bucket["revenue_cents"] += int(row["total_cents"] or 0)
            revenue += int(row["total_cents"] or 0)
            paid += 1
    metrics = {"total_orders": len(rows), "total_revenue_cents": revenue, "avg_order_value_cents": revenue // paid if paid else 0, "orders_per_day": [buckets[key] for key in sorted(buckets)]}
    return {"from": first.isoformat(), "to": last.isoformat(), "metrics": metrics, "generated_at": _stamp(tk)}


def export_reports(tk, report_type, format, filters):  # noqa: A002 - the tool's parameter is called "format"
    me = _admin_only(tk)
    if not isinstance(filters, dict):
        raise validation_error("filters must be an object.", field="filters")
    _window(filters)
    stamp = _stamp(tk)
    # There is no background worker in a gym: the request is recorded and stays QUEUED.
    row = tk.insert("report_exports", {"report_type": report_type, "format": format, "status": "QUEUED", "filters": filters, "requested_by": me["user_id"], "requested_at": stamp})
    return {"export_id": row["export_id"], "status": row["status"], "requested_at": stamp, "download_url": None}


def get_export_report_status(tk, export_id):
    _admin_only(tk)
    return _live(tk, "report_exports", export_id, "report export")


def _actor_type(tk, actor_id: Any) -> str:
    if actor_id in (None, ""):
        return "system"
    user = tk.get("users", actor_id)
    if user is not None:
        return str(user["user_type"])
    for table, kind in (("stores", "store"), ("drivers", "driver"), ("support_agents", "support_agent")):
        if tk.get(table, actor_id) is not None:
            return kind
    return "system"


def get_order_audit(tk, order_id):
    _admin_only(tk)
    _live(tk, "orders", order_id, "order")
    entries = [
        {"audit_id": row["audit_id"], "action": row["action"], "actor_id": row["actor_id"], "actor_type": _actor_type(tk, row["actor_id"]), "metadata": row["metadata"], "timestamp": row["created_at"]}
        for row in _audit_rows(tk, order_id)
    ]
    return {"order_id": order_id, "audit_entries": entries}


def list_disputes(tk, status=None, limit=None, offset=None):
    _admin_only(tk)
    limit, offset = _page(limit, offset, 50)
    where, bind = "deleted_at IS NULL", {}
    if status not in (None, ""):
        wanted = str(status).strip().upper()
        if wanted not in DISPUTE_STATUSES:
            raise validation_error(f"status must be one of {', '.join(DISPUTE_STATUSES)}.", field="status", value=status)
        where += " AND status = :status"
        bind["status"] = wanted
    total = int(tk.db.scalar(f"SELECT COUNT(*) FROM disputes WHERE {where}", bind) or 0)
    rows = tk.db.query(f"SELECT * FROM disputes WHERE {where} ORDER BY submitted_at DESC, dispute_id LIMIT :limit OFFSET :offset", {**bind, "limit": limit, "offset": offset})
    return {"total": total, "disputes": rows}


def resolve_dispute(tk, dispute_id, resolution, amount_cents=None, notes=None):
    me = _admin_only(tk)
    dispute = _live(tk, "disputes", dispute_id, "dispute")
    if dispute["status"] not in ("OPEN", "IN_REVIEW"):
        raise invalid_transition(f"This dispute is already {dispute['status']}.", current=dispute["status"], allowed=["OPEN", "IN_REVIEW"])
    if resolution not in ("REFUND", "REJECT", "STORE_CREDIT"):
        raise validation_error("resolution must be REFUND, REJECT or STORE_CREDIT.", field="resolution")
    refund = None
    if resolution == "REJECT":
        if amount_cents not in (None, 0):
            raise validation_error("amount_cents must be 0 or left out when a dispute is rejected.", field="amount_cents")
    else:
        if amount_cents is None:
            if resolution == "REFUND":
                raise validation_error("amount_cents is required for a REFUND.", field="amount_cents")
            amount_cents = dispute["amount_cents"]
        amount = _whole(amount_cents, "amount_cents", least=1)
        if amount > int(dispute["amount_cents"] or 0):
            raise validation_error(f"amount_cents may not be more than the disputed amount ({dispute['amount_cents']} cents).", field="amount_cents", disputed_cents=dispute["amount_cents"])
        order = _live(tk, "orders", dispute["order_id"], "order")
        authorization = tk.get("payment_authorizations", dispute["payment_authorization_id"]) if dispute["payment_authorization_id"] else _order_payment(tk, order["order_id"])
        refund = _refund(tk, order, authorization, amount, str(dispute["reason"] or "Dispute resolved"), "ORIGINAL" if resolution == "REFUND" else "STORE_CREDIT", dispute_id)
    changes: dict[str, Any] = {"status": "REJECTED" if resolution == "REJECT" else "RESOLVED", "resolution": resolution, "resolved_by": me["user_id"], "resolved_at": _stamp(tk)}
    if notes is not None:
        changes["notes"] = _text(notes, "notes", least=0, most=2000)
    dispute = tk.update("disputes", dispute_id, changes)
    return {**dispute, "refund_id": refund["refund_id"] if refund else None}


def reconcile_payments(tk, **params):
    """Orders against what the payment providers settled, for orders placed in the period.

    ``orders_total_cents`` adds up the orders that were not cancelled; ``psp_settled_total_cents`` is
    what was captured minus what was refunded to the original payment method. The differences
    explain the gap exactly: they add up to settled minus orders.
    """
    _admin_only(tk)
    first, last = _window(params, required=True)
    bind: dict[str, Any] = {}
    window = _in_window("o.placed_at", first, last, bind)
    rows = tk.db.query(
        "SELECT o.order_id, o.status, o.total_cents, "
        "(SELECT p.status FROM payment_authorizations p WHERE p.order_id = o.order_id AND p.deleted_at IS NULL ORDER BY (p.status = 'CAPTURED') DESC, p.created_at DESC LIMIT 1) AS payment_status, "
        "(SELECT p.amount_cents FROM payment_authorizations p WHERE p.order_id = o.order_id AND p.deleted_at IS NULL ORDER BY (p.status = 'CAPTURED') DESC, p.created_at DESC LIMIT 1) AS payment_cents, "
        "(SELECT COALESCE(SUM(r.amount_cents), 0) FROM refunds r WHERE r.order_id = o.order_id AND r.status = 'SUCCESS' AND r.refund_method = 'ORIGINAL' AND r.deleted_at IS NULL) AS refunded_cents "
        f"FROM orders o WHERE o.deleted_at IS NULL{window}",
        bind,
    )
    orders_total = captured = 0
    gaps = {"authorized_not_captured": 0, "payment_failed_or_missing": 0, "captured_on_cancelled_orders": 0, "refunds_to_original_payment": 0, "captured_amount_differs_from_order": 0}
    for row in rows:
        total, paid, refunded = int(row["total_cents"] or 0), int(row["payment_cents"] or 0), int(row["refunded_cents"] or 0)
        cancelled, is_captured = row["status"] == "CANCELLED", row["payment_status"] == "CAPTURED"
        gaps["refunds_to_original_payment"] -= refunded
        if is_captured:
            captured += paid
        if cancelled:
            if is_captured:
                gaps["captured_on_cancelled_orders"] += paid
            continue
        orders_total += total
        if is_captured:
            gaps["captured_amount_differs_from_order"] += paid - total
        elif row["payment_status"] == "AUTHORIZED":
            gaps["authorized_not_captured"] -= total
        else:
            gaps["payment_failed_or_missing"] -= total
    settled = captured + gaps["refunds_to_original_payment"]
    differences = [{"reason": reason, "amount_cents": amount} for reason, amount in gaps.items() if amount]
    return {"from_date": first.isoformat(), "to_date": last.isoformat(), "orders_total_cents": orders_total, "psp_settled_total_cents": settled, "differences": differences, "generated_at": _stamp(tk)}


def search_users(tk, query=None, role=None, limit=None, offset=None):
    _admin_only(tk)
    limit, offset = _page(limit, offset, 20)
    where, bind = "deleted_at IS NULL", {}
    if query not in (None, ""):
        where += " AND (lower(email) LIKE :q ESCAPE '\\' OR lower(name) LIKE :q ESCAPE '\\')"
        bind["q"] = _like(str(query).strip().lower())
    if role not in (None, ""):
        where += " AND user_type = :role"
        bind["role"] = str(role)
    total = int(tk.db.scalar(f"SELECT COUNT(*) FROM users WHERE {where}", bind) or 0)
    rows = tk.db.query(f"SELECT user_id, email, name, user_type, created_at FROM users WHERE {where} ORDER BY name, user_id LIMIT :limit OFFSET :offset", {**bind, "limit": limit, "offset": offset})
    return {"total": total, "users": [{**row, "roles": [row["user_type"]]} for row in rows]}


def _channel_list(value: Any) -> list[str]:
    names = list(dict.fromkeys(_strings(value, "channels")))
    unknown = [name for name in names if name not in CHANNELS]
    if unknown:
        raise validation_error(f"Unknown channel(s): {', '.join(unknown)}.", field="channels", allowed=list(CHANNELS))
    return names


def broadcast_notification(tk, segment, title, body, channels):
    _admin_only(tk)
    if not isinstance(segment, dict):
        raise validation_error("segment must be an object.", field="segment")
    unknown = sorted(set(segment) - {"min_orders", "user_type"})
    if unknown:
        raise validation_error(f"segment does not know: {', '.join(unknown)}.", field="segment", allowed=["min_orders", "user_type"])
    title, body = _text(title, "title", most=200), _text(body, "body", most=2000)
    channels = _channel_list(channels)
    if not channels:
        raise validation_error("channels must name at least one channel.", field="channels")
    where, bind = "u.deleted_at IS NULL", {}
    if segment.get("user_type") not in (None, ""):
        kind = str(segment["user_type"]).strip().lower()
        if kind not in USER_TYPES:
            raise validation_error(f"segment.user_type must be one of {', '.join(USER_TYPES)}.", field="segment.user_type")
        where += " AND lower(u.user_type) = :kind"
        bind["kind"] = kind
    if segment.get("min_orders") is not None:
        where += " AND (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.user_id AND o.deleted_at IS NULL) >= :orders"
        bind["orders"] = _whole(segment["min_orders"], "segment.min_orders", least=0)
    recipients = [row["user_id"] for row in tk.db.query(f"SELECT u.user_id FROM users u WHERE {where} ORDER BY u.user_id", bind)]
    if not recipients:
        raise validation_error("No user matches this segment.", field="segment")
    notification = _notify(tk, recipients, "BROADCAST", title, body, None, channels, {"segment": segment})
    return {"broadcast_id": notification["notification_id"], "status": "QUEUED", "queued_at": notification["sent_at"], "estimated_recipients": len(recipients)}


def get_config(tk):
    rows = _rows(tk, "SELECT * FROM app_config WHERE is_active = 1 AND deleted_at IS NULL ORDER BY config_key")

    def value(row: dict[str, Any]) -> Any:
        raw = row["config_value"]
        if row["config_type"] == "boolean":
            return str(raw).strip().lower() == "true"
        return _loads(raw, raw) if row["config_type"] in ("array", "object", "json") else raw

    settings = {row["config_key"]: value(row) for row in rows}

    def first(*names: str) -> Any:
        return next((settings[name] for name in names if name in settings), None)

    locales = first("supported_locales", "supported_languages")
    if isinstance(locales, str):
        locales = [part.strip() for part in locales.split(",") if part.strip()]
    return {
        "client_version_required": first("client_version_required", "min_client_version", "minimum_app_version"),
        "feature_flags": {row["config_key"]: settings[row["config_key"]] for row in rows if row["category"] == "feature_flags"},
        "supported_locales": locales or [],
        "static_assets_base": first("static_assets_base", "static_assets_base_url", "brand_assets_url"),
        "help_center_doc_url": first("help_center_doc_url", "help_center_url", "customer_support_guide_url"),
        "fetched_at": _stamp(tk),
    }


# --------------------------------------------------------------------------- support
def _attachments(value: Any, field: str = "attachments") -> list[tuple[str, str, str]]:
    files = []
    for path in _strings(value, field, most=10):
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        extension = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if extension not in FILE_TYPES:
            raise validation_error(f"{name!r} is not an allowed attachment type.", field=field, allowed=sorted(FILE_TYPES))
        files.append((path, name, FILE_TYPES[extension]))
    return files


def _for_user(tk, user_id: Any, what: str) -> dict[str, Any]:
    me = _me(tk)
    user = _live(tk, "users", user_id, "user")
    if me["user_type"] != "admin" and user["user_id"] != me["user_id"]:
        raise permission_denied(f"You can only {what} for yourself.")
    return user


def create_support_ticket(tk, user_id, subject, description, priority, contact_method, order_id=None, attachments=None):
    user = _for_user(tk, user_id, "open a ticket")
    subject, description = _text(subject, "subject", most=200), _text(description, "description", most=5000)
    if order_id in (None, ""):
        order_id = None
    elif _live(tk, "orders", order_id, "order")["user_id"] != user["user_id"]:
        raise validation_error("This order belongs to a different user.", field="order_id")
    files = _attachments(attachments)
    millis = int(tk.ctx.now().timestamp() * 1000)
    while _one(tk, "SELECT ticket_id FROM support_tickets WHERE ticket_number = :number", number=f"tk_{millis}"):
        millis += 1
    ticket = tk.insert(
        "support_tickets",
        {"ticket_number": f"tk_{millis}", "user_id": user["user_id"], "order_id": order_id, "subject": subject, "description": description, "priority": priority, "status": "OPEN", "contact_method": contact_method},
    )
    message = tk.insert("support_ticket_messages", {"message_number": "msg_1", "ticket_id": ticket["ticket_id"], "author_type": "USER", "author_id": user["user_id"], "body": description})
    for path, name, kind in files:
        tk.insert("support_ticket_message_attachments", {"message_id": message["message_id"], "file_path": path, "file_name": name, "content_type": kind})
    return {**ticket, "message": f"Support ticket {ticket['ticket_number']} was created."}


def get_support_ticket(tk, ticket_id):
    ticket = _live(tk, "support_tickets", ticket_id, "support ticket")
    _owned(tk, ticket, "support ticket")
    messages = []
    for row in _rows(tk, "SELECT * FROM support_ticket_messages WHERE ticket_id = :id AND deleted_at IS NULL ORDER BY created_at, rowid", id=ticket_id):
        files = _rows(tk, "SELECT attachment_id, file_name, file_path, content_type FROM support_ticket_message_attachments WHERE message_id = :id AND deleted_at IS NULL ORDER BY rowid", id=row["message_id"])
        messages.append({**{key: row[key] for key in ("message_id", "message_number", "author_type", "author_id", "body", "created_at")}, "attachments": files})
    return {**ticket, "messages": messages}


def update_support_ticket(tk, ticket_id, status=None, assigned_to=None, agent_note=None):
    me = _admin_only(tk)
    ticket = _live(tk, "support_tickets", ticket_id, "support ticket")
    changes: dict[str, Any] = {}
    if status not in (None, ""):
        if status not in TICKET_STATUSES:
            raise validation_error(f"status must be one of {', '.join(TICKET_STATUSES)} (uppercase).", field="status", value=status)
        changes["status"] = status
    if assigned_to not in (None, ""):
        agent = _live(tk, "support_agents", assigned_to, "support agent")
        if not agent["is_active"]:
            raise validation_error("This support agent is not active.", field="assigned_to")
        changes["assigned_to"] = agent["agent_id"]
    note = _text(agent_note, "agent_note", least=0, most=5000) if agent_note is not None else ""
    if not changes and not note:
        raise validation_error("Give at least one of status, assigned_to or agent_note.")
    if note:
        count = _number(tk, "SELECT COUNT(*) FROM support_ticket_messages WHERE ticket_id = :id", id=ticket_id)
        author = changes.get("assigned_to") or ticket["assigned_to"] or me["user_id"]
        tk.insert("support_ticket_messages", {"message_number": f"msg_{count + 1}", "ticket_id": ticket_id, "author_type": "AGENT", "author_id": author, "body": note})
    return tk.update("support_tickets", ticket_id, {**changes, "updated_at": _stamp(tk)})


def submit_feedback(tk, user_id, category, message, subject=None, platform=None, app_version=None, attachments=None, contact_email=None):
    user = _for_user(tk, user_id, "submit feedback")
    if app_version is not None and not re.fullmatch(r"\d+\.\d+\.\d+", str(app_version)):
        raise validation_error("app_version must be written X.Y.Z (for example 1.3.2).", field="app_version")
    if contact_email is not None and not EMAIL.fullmatch(str(contact_email).strip()):
        raise validation_error("contact_email is not a valid e-mail address.", field="contact_email")
    files = _attachments(attachments)
    row = tk.insert(
        "feedback",
        {
            "user_id": user["user_id"],
            "category": category,
            "subject": _text(subject, "subject", least=0, most=200) if subject is not None else None,
            "message": _text(message, "message", most=5000),
            "platform": platform,
            "app_version": app_version,
            "contact_email": str(contact_email).strip() if contact_email is not None else None,
            "status": "RECEIVED",
        },
    )
    for path, name, kind in files:
        tk.insert("feedback_attachments", {"feedback_id": row["feedback_id"], "file_path": path, "file_name": name, "content_type": kind})
    return {"feedback_id": row["feedback_id"], "status": row["status"], "message": "Thank you, your feedback was received.", "submitted_at": row["created_at"]}


def get_faq(tk):
    sections = []
    for section in _rows(tk, "SELECT * FROM faq_sections WHERE is_active = 1 AND deleted_at IS NULL ORDER BY sort_order, section_id"):
        items = _rows(tk, "SELECT faq_id, question, answer, COALESCE(updated_at, created_at) AS updated_at FROM faq_items WHERE section_id = :id AND is_active = 1 AND deleted_at IS NULL ORDER BY sort_order, faq_id", id=section["section_id"])
        sections.append({"section_id": section["section_id"], "title": section["title"], "items": items})
    return {"sections": sections, "fetched_at": _stamp(tk)}


def get_documentation(tk, doc_id):
    if not UUID.fullmatch(str(doc_id or "")):
        raise validation_error("doc_id must be a UUID such as 550e8400-e29b-41d4-a716-446655440000.", field="doc_id")
    row = _live(tk, "help_docs", doc_id, "document")
    if not row["is_active"]:
        raise not_found("document", doc_id)
    return row


# --------------------------------------------------------------------------- webhooks
def _log_inbound(tk, event: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """Record an event a partner sent us. It is stored as received (PENDING); nothing else changes."""
    event_id = event.get("id")
    if event_id in (None, ""):
        event_id = tk.new_id("webhook_events")
    else:
        event_id = _text(event_id, "event.id", most=64)
        if tk.get("webhook_events", event_id) is not None:
            raise conflict("An event with this id has already been received.", event_id=event_id)
    if event.get("timestamp") not in (None, ""):
        _moment(event["timestamp"], "event.timestamp")
    payload = {"event": {**event, "id": event_id, "timestamp": event.get("timestamp") or _stamp(tk)}, "data": data}
    tk.insert("webhook_events", {"event_id": event_id, "payload": payload, "status": "PENDING", "attempts": 0})
    return {"received": True, "event_id": event_id}


def receive_order_webhook(tk, event, data):
    if not isinstance(event, dict) or not isinstance(data, dict):
        raise validation_error("event and data must be objects.", field="event")
    kind = str(event.get("type") or "")
    if kind not in ORDER_EVENTS:
        raise validation_error(f"event.type must be one of {', '.join(ORDER_EVENTS)}.", field="event.type", value=kind)
    order = _live(tk, "orders", data.get("order_id"), "order")
    if data.get("store_id") != order["store_id"]:
        raise validation_error("data.store_id is not the store of this order.", field="data.store_id", order_store_id=order["store_id"])
    if data.get("status") not in ORDER_STATUSES:
        raise validation_error(f"data.status must be one of {', '.join(ORDER_STATUSES)}.", field="data.status", value=data.get("status"))
    return _log_inbound(tk, event, data)


def receive_menu_webhook(tk, event, data):
    if not isinstance(event, dict) or not isinstance(data, dict):
        raise validation_error("event and data must be objects.", field="event")
    _text(event.get("type"), "event.type", most=64)
    ingest = _live(tk, "menu_ingests", data.get("ingest_id"), "menu ingest")
    if data.get("store_id") != ingest["store_id"]:
        raise validation_error("data.store_id is not the store of this menu ingest.", field="data.store_id", ingest_store_id=ingest["store_id"])
    if data.get("status") not in INGEST_STATUSES:
        raise validation_error(f"data.status must be one of {', '.join(INGEST_STATUSES)}.", field="data.status", value=data.get("status"))
    if data.get("errors") is not None and not isinstance(data["errors"], list):
        raise validation_error("data.errors must be a list.", field="data.errors")
    return _log_inbound(tk, event, data)


def _event_names(tk, events: Any) -> list[str]:
    names = list(dict.fromkeys(_strings(events, "events")))
    if not names:
        raise validation_error("events must name at least one event type.", field="events")
    known = sorted({row["event_type"] for row in _rows(tk, "SELECT DISTINCT event_type FROM webhook_subscription_events")} | set(ORDER_EVENTS))
    unknown = [name for name in names if name not in known]
    if unknown:
        raise validation_error(f"Unknown event type(s): {', '.join(unknown)}.", field="events", known=known)
    return names


def _set_events(tk, subscription_id: Any, names: list[str]) -> None:
    tk.db.execute("DELETE FROM webhook_subscription_events WHERE subscription_id = :id", id=subscription_id)
    for name in names:
        tk.insert("webhook_subscription_events", {"subscription_id": subscription_id, "event_type": name})


def _subscription(tk, sub_id: Any) -> dict[str, Any]:
    _admin_only(tk)
    return _live(tk, "webhook_subscriptions", sub_id, "webhook subscription")


def _subscription_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    """A subscription as it may be shown: its signing secret is never returned."""
    failed = _one(tk, "SELECT COUNT(*) AS count, MAX(COALESCE(sent_at, updated_at)) AS latest FROM webhook_events WHERE subscription_id = :id AND status = 'FAILED' AND deleted_at IS NULL", id=row["subscription_id"]) or {}
    events = [entry["event_type"] for entry in _rows(tk, "SELECT event_type FROM webhook_subscription_events WHERE subscription_id = :id AND deleted_at IS NULL ORDER BY event_type", id=row["subscription_id"])]
    return {
        "subscription_id": row["subscription_id"],
        "name": row["name"],
        "target_url": row["url"],
        "events": events,
        "active": row["status"] == "ACTIVE",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "last_success_at": row["last_success_at"],
        "last_failure_at": failed.get("latest"),
        "failure_count": failed.get("count") or 0,
    }


def create_webhook_subscription(tk, name, target_url, events, secret, content_type=None, active=None):
    _admin_only(tk)
    name = _text(name, "name", most=255)
    if not re.fullmatch(r"https?://\S+", str(target_url or "")):
        raise validation_error("target_url must be an http(s) URL.", field="target_url")
    if len(str(secret or "")) < 8:
        raise validation_error("secret must be at least 8 characters.", field="secret")
    if content_type not in (None, "", "application/json", "application/x-www-form-urlencoded"):
        raise validation_error("content_type must be application/json or application/x-www-form-urlencoded.", field="content_type")
    clash = _one(tk, "SELECT subscription_id FROM webhook_subscriptions WHERE lower(name) = lower(:name) AND deleted_at IS NULL", name=name)
    if clash:
        raise conflict(f"A webhook subscription named {name!r} already exists.", subscription_id=clash["subscription_id"])
    names = _event_names(tk, events)
    row = tk.insert("webhook_subscriptions", {"name": name, "url": target_url, "secret": secret, "status": "ACTIVE" if active is None or active else "INACTIVE"})
    _set_events(tk, row["subscription_id"], names)
    return _subscription_view(tk, row)


def get_webhook_subscription(tk, sub_id):
    return _subscription_view(tk, _subscription(tk, sub_id))


def update_webhook_subscription(tk, sub_id, active=None, events=None):
    row = _subscription(tk, sub_id)
    if active is None and events is None:
        raise validation_error("Give active, events or both.")
    if events is not None:
        _set_events(tk, sub_id, _event_names(tk, events))
    changes: dict[str, Any] = {"updated_at": _stamp(tk)}
    if active is not None:
        changes["status"] = "ACTIVE" if active else "INACTIVE"
    return _subscription_view(tk, tk.update("webhook_subscriptions", row["subscription_id"], changes))


def delete_webhook_subscription(tk, sub_id):
    _subscription(tk, sub_id)
    return {"subscription_id": sub_id, "deleted": True, "deleted_at": _soft_delete(tk, "webhook_subscriptions", sub_id)}


def list_webhook_events(tk, **params):
    _admin_only(tk)
    first, last = _window(params)
    limit, offset = _page(params.get("limit"), params.get("offset"), 20)
    bind: dict[str, Any] = {}
    where = "e.deleted_at IS NULL" + _in_window("e.created_at", first, last, bind)
    if params.get("status") not in (None, ""):
        status = str(params["status"]).strip().upper()
        if status not in WEBHOOK_STATUSES:
            raise validation_error(f"status must be one of {', '.join(WEBHOOK_STATUSES)}.", field="status", value=params["status"])
        where += " AND e.status = :status"
        bind["status"] = status
    if params.get("subscription_id") not in (None, ""):
        where += " AND e.subscription_id = :subscription"
        bind["subscription"] = params["subscription_id"]
    wanted = params.get("event_type") or None
    events = []
    rows = tk.db.query(f"SELECT e.*, s.url AS target_url FROM webhook_events e LEFT JOIN webhook_subscriptions s ON s.subscription_id = e.subscription_id WHERE {where} ORDER BY e.created_at DESC, e.event_id", bind)
    for row in rows:
        payload = _loads(row["payload"], {})
        payload = payload if isinstance(payload, dict) else {}
        about, details = payload.get("event") or {}, payload.get("data") or {}
        kind = about.get("type") if isinstance(about, dict) else None
        if wanted and kind != wanted:
            continue
        outbound = bool(row["subscription_id"])
        events.append(
            {
                **{key: row[key] for key in ("event_id", "subscription_id", "target_url", "status", "attempts", "response_code")},
                "direction": "outbound" if outbound else "inbound",
                "source": "platform" if outbound else "partner",
                "event_type": kind,
                "payload_preview": {"event": about, "data": dict(list(details.items())[:4]) if isinstance(details, dict) else details},
                "received_at": row["created_at"],
                "processed_at": row["sent_at"],
                "last_attempt_at": row["updated_at"] if row["attempts"] else None,
            }
        )
    return {"total": len(events), "limit": limit, "offset": offset, "events": events[offset : offset + limit]}


def replay_webhook_event(tk, event_id):
    me = _admin_only(tk)
    event = _live(tk, "webhook_events", event_id, "webhook event")
    if not event["subscription_id"]:
        raise validation_error("This is an inbound event: there is no subscriber to send it to again.", field="event_id")
    subscription = tk.get("webhook_subscriptions", event["subscription_id"])
    if subscription is None or subscription["deleted_at"] or subscription["status"] != "ACTIVE":
        raise conflict("The subscription this event belongs to is not active.", subscription_id=event["subscription_id"], status=(subscription or {}).get("status"))
    if event["status"] in ("PENDING", "RETRYING"):
        raise invalid_transition(f"This event is already waiting to be sent ({event['status']}).", current=event["status"], allowed=["SENT", "FAILED"])
    stamp = _stamp(tk)
    tk.update("webhook_events", event_id, {"status": "PENDING", "attempts": int(event["attempts"] or 0) + 1, "updated_at": stamp})
    return {"event_id": event_id, "replay_requested_by": me["user_id"], "status": "PENDING", "queued_at": stamp}


# --------------------------------------------------------------------------- notifications
def send_notification(tk, recipients, type, title, body, data=None, channels=None, ttl_seconds=None):  # noqa: A002 - the tool's parameter is called "type"
    _admin_only(tk)
    user_ids = list(dict.fromkeys(_strings(recipients, "recipients")))
    if not user_ids:
        raise validation_error("recipients must name at least one user.", field="recipients")
    missing = [user_id for user_id in user_ids if (tk.get("users", user_id) or {"deleted_at": "missing"}).get("deleted_at")]
    if missing:
        raise not_found("user", missing[0], missing=missing)
    if data is not None and not isinstance(data, dict):
        raise validation_error("data must be an object.", field="data")
    channels = _channel_list(channels) or ["in_app"]
    ttl = 86400 if ttl_seconds is None else _whole(ttl_seconds, "ttl_seconds", least=1)
    notification = _notify(tk, user_ids, _text(type, "type", most=64), _text(title, "title", most=200), _text(body, "body", most=2000), data, channels, {"ttl_seconds": ttl})
    return {"notification_id": notification["notification_id"], "recipients": user_ids, "channels": channels, "status": "SENT", "sent_at": notification["sent_at"]}


def get_notifications(tk, user_id=None, limit=None, offset=None):
    user = _subject(tk, user_id)
    limit, offset = _page(limit, offset, 20)
    rows = _rows(
        tk,
        "SELECT n.notification_id, n.type, n.payload, n.created_at, u.is_read FROM user_notifications u JOIN notifications n ON n.notification_id = u.notification_id "
        "WHERE u.user_id = :id AND u.deleted_at IS NULL AND n.deleted_at IS NULL ORDER BY n.created_at DESC, n.notification_id",
        id=user["user_id"],
    )
    notifications = []
    for row in rows[offset : offset + limit]:
        payload = _loads(row["payload"], {})
        payload = payload if isinstance(payload, dict) else {}
        notifications.append(
            {"notification_id": row["notification_id"], "type": row["type"], "title": payload.get("title"), "body": payload.get("body"), "channels": payload.get("channels") or ["in_app"], "data": payload.get("data") or {}, "is_read": bool(row["is_read"]), "created_at": row["created_at"]}
        )
    return {"user_id": user["user_id"], "total": len(rows), "limit": limit, "offset": offset, "notifications": notifications}


def mark_notification_read(tk, notification_id, is_read=None):
    me = _me(tk)
    link = _one(tk, "SELECT * FROM user_notifications WHERE notification_id = :id AND user_id = :me AND deleted_at IS NULL", id=notification_id, me=me["user_id"])
    if link is None:  # users only ever see their own notifications
        raise not_found("notification", notification_id)
    read = True if is_read is None else bool(is_read)
    stamp = _stamp(tk)
    tk.db.execute(
        "UPDATE user_notifications SET is_read = :read, read_at = :at, updated_at = :now WHERE notification_id = :id AND user_id = :me",
        read=int(read),
        at=stamp if read else None,
        now=stamp,
        id=notification_id,
        me=me["user_id"],
    )
    return {"notification_id": notification_id, "is_read": read, "read_at": stamp if read else None}


# --------------------------------------------------------------------------- geocoding
def get_lat_and_lng(tk, address):
    """Offline stand-in for the geocoding service the description names.

    A gym has no internet access, so this answers from the addresses the gym already holds: a full
    address gives that address's coordinates; a city or other part of an address gives the centre of
    all stored addresses that contain it. Anything else is NOT_FOUND.
    """
    text = _text(address, "address", most=500)

    def flat(value: Any) -> str:
        return re.sub(r"[\s,]+", " ", str(value or "").lower()).strip()

    wanted = flat(text)
    rows = _rows(tk, "SELECT raw, formatted, lat, lng FROM addresses WHERE deleted_at IS NULL AND lat IS NOT NULL AND lng IS NOT NULL ORDER BY address_id")
    for row in rows:
        if wanted in (flat(row["raw"]), flat(row["formatted"])):
            return {"formatted": row["raw"] or row["formatted"], "lat": row["lat"], "lng": row["lng"]}
    partial = [row for row in rows if wanted and (wanted in flat(row["raw"]) or wanted in flat(row["formatted"]))]
    if not partial:
        raise not_found("location", text, hint="This gym has no internet access: only places that appear in its own addresses can be located.")
    return {"formatted": text, "lat": round(sum(row["lat"] for row in partial) / len(partial), 6), "lng": round(sum(row["lng"] for row in partial) / len(partial), 6)}
