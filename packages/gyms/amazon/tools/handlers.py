"""Tools of the Amazon seller account gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 163 tools
(names, descriptions, parameters) and one seed database. The code of the original tool server was not
available, so what each tool does is a reconstruction from those definitions, from the data and from the
public Selling Partner API the definitions follow. Where the definitions leave something open, the choice
made here is written down in the README ("How the tools behave in this gym").

House rules that every tool follows
-----------------------------------
* **One seller.** The agent acts as one seller (a row of ``sellers``). Records that carry a seller - listings,
  wallet accounts, wallet transactions, transfer schedules, marketplace participations, AWD inbound orders,
  and everything that hangs off them - are only reachable when they are the acting seller's; another seller's
  record is ``NOT_FOUND``. Tables without any link to a seller (reports, feeds, notifications, FBA inbound
  plans, multi-channel fulfilment orders, invoices, the catalog) hold the data of the account as exported and
  are shared.
* **Marketplaces.** A marketplace id must exist in ``marketplaces``. Listing tools require the listing to be
  offered in the marketplace; Seller Wallet tools require the seller to participate in it.
* **Results** hold the stored columns (JSON columns decoded, ``true``/``false`` texts as booleans). A single
  record is returned under its own name, a list under a plural name next to ``pagination``.
* **Time.** Moments are stored in UTC as ``YYYY-MM-DD HH:MM:SS``. Arguments are ISO-8601 with ``Z``, with an
  offset, or without a zone (read as UTC). "Now" is the episode clock.
* **Nothing leaves the environment.** No file is produced, no notification is delivered, no carrier or bank
  is contacted. What the database can record is recorded and the result says what was not really done.
* **Secrets.** Access tokens, tax identifiers and full bank account numbers never appear in a result.
* A tool that fails changes nothing.
"""

from __future__ import annotations

import base64
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from rlgym_sdk import (
    ToolError,
    conflict,
    invalid_transition,
    limit_exceeded,
    not_found,
    permission_denied,
    validation_error,
)

NOT_SENT = "Recorded only: nothing leaves this environment (no file is produced, no notification, carrier, bank or buyer is contacted)."
NO_FILE = "No file is produced in this environment; the content is computed from the database and returned here."
CONDITIONS = ("New", "Used", "Collectible", "Refurbished", "Club")
LISTING_STATUSES = ("ACTIVE", "INACTIVE", "INCOMPLETE")
CHANNELS = ("DEFAULT", "AFN", "MFN")
PROCESSING_STATUSES = ("CANCELLED", "DONE", "FATAL", "IN_PROGRESS", "IN_QUEUE")
SELF_SHIP_COUNTRIES = ("MX", "BR", "EG", "SA", "AE", "IN")
INDIA_MARKETPLACE = "A21TJRUUN4KGV"

#: Columns that hold the words ``true`` / ``false`` as text in the exported data; tools return them as booleans.
_TEXT_FLAGS: dict[str, tuple[str, ...]] = {
    "marketplace_participations": ("is_participating", "has_suspended_listings"),
    "orders": ("is_replacement_order", "is_estimated_ship_date_set", "verification_requires_merchant_action"),
    "order_items": ("is_gift",),
    "shipments": ("are_cases_required",),
    "shipping_configurations": ("is_fulfilled_by_amazon", "is_prime_eligible", "is_national_prime"),
    "currency_exchange_rates": ("is_active",),
    "wallet_fees": ("is_active",),
    "account_status_rules": ("is_active",),
    "awd_prep_category_reference": ("is_active",),
    "awd_owner_reference": ("is_active",),
    "awd_destination_region_reference": ("is_active",),
    "awd_inventory_config": ("is_active",),
    "offer_summary_configurations": ("is_active",),
    "fulfillment_service_levels": ("is_active", "weekend_processing", "holiday_processing"),
    "fulfillment_fee_configurations": ("is_active",),
    "notification_events": ("processed",),
}

_MOMENT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?)?\s*(Z|z|[+-]\d{2}:?\d{2})?$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CODE2 = re.compile(r"^[A-Za-z]{2}$")
_CODE3 = re.compile(r"^[A-Za-z]{3}$")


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


def _dumps(value: Any) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, sort_keys=True)


def _flag(value: Any) -> bool | None:
    """``true`` / ``false`` however the data spells it."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in ("true", "1", "yes", "y")


def _word(value: bool) -> str:
    """A boolean the way the exported text columns write it."""
    return "true" if value else "false"


def _money(value: Any) -> float:
    return round(float(value or 0) + 1e-9, 2)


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
    """One of the allowed words, in the spelling of ``allowed`` (case does not matter)."""
    wanted = str(value).strip().lower() if value is not None else ""
    for word in allowed:
        if word.lower() == wanted:
            return word
    raise validation_error(f"{field} must be one of: {', '.join(allowed)}.", field=field, value=value, allowed=list(allowed))


def _whole(value: Any, field: str, *, minimum: int = 0, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        else:
            raise validation_error(f"{field} must be a whole number.", field=field, value=value)
    if value < minimum or (maximum is not None and value > maximum):
        bound = f"from {minimum} to {maximum}" if maximum is not None else f"{minimum} or more"
        raise validation_error(f"{field} must be {bound}.", field=field, value=value)
    return value


def _amount(value: Any, field: str, *, minimum: float = 0.0, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(str(value))
        except (TypeError, ValueError):
            raise validation_error(f"{field} must be a number.", field=field, value=value) from None
    if value != value or value in (float("inf"), float("-inf")):
        raise validation_error(f"{field} must be a number.", field=field)
    if (positive and value <= 0) or value < minimum:
        raise validation_error(f"{field} must be {'greater than 0' if positive else f'{minimum:g} or more'}.", field=field, value=value)
    return float(value)


def _obj(value: Any, field: str, *, required: bool = True) -> dict[str, Any]:
    if value is None:
        if required:
            raise validation_error(f"{field} is required.", field=field)
        return {}
    if not isinstance(value, dict):
        raise validation_error(f"{field} must be an object.", field=field)
    return value


def _items(value: Any, field: str, *, minimum: int = 1, maximum: int | None = None) -> list[Any]:
    if value is None:
        value = []
    if not isinstance(value, list):
        raise validation_error(f"{field} must be a list.", field=field)
    if len(value) < minimum:
        raise validation_error(f"{field} needs at least {minimum} entr{'y' if minimum == 1 else 'ies'}.", field=field)
    if maximum is not None and len(value) > maximum:
        raise validation_error(f"{field} takes at most {maximum} entries.", field=field, count=len(value))
    return value


def _country(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if not _CODE2.match(text):
        raise validation_error(f"{field} must be a two-letter country code.", field=field, value=value)
    return text.upper()


def _currency(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if not _CODE3.match(text):
        raise validation_error(f"{field} must be a three-letter currency code.", field=field, value=value)
    return text.upper()


def _email(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if not _EMAIL.match(text):
        raise validation_error(f"{field} must be an e-mail address.", field=field, value=value)
    return text


# ---------------------------------------------------------------------------------------------- time
def _moment(value: Any, field: str) -> datetime:
    """An ISO-8601 argument as a UTC moment (no zone means UTC, a bare date means midnight)."""
    match = _MOMENT.match(value.strip()) if isinstance(value, str) else None
    if not match:
        raise validation_error(f"{field} must be an ISO-8601 date-time such as 2025-11-01T00:00:00Z.", field=field, value=value)
    year, month, day, hour, minute, second, fraction, zone = match.groups()
    try:
        moment = datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0), int((fraction or "0").ljust(6, "0")), tzinfo=UTC)
    except ValueError:
        raise validation_error(f"{field} is not a real date.", field=field, value=value) from None
    if zone and zone not in ("Z", "z"):
        sign = 1 if zone[0] == "+" else -1
        digits = zone[1:].replace(":", "")
        moment -= sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
    return moment


def _stamp(moment: datetime) -> str:
    """A moment the way the data stores it: UTC, seconds, no zone suffix."""
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def _when(value: Any, field: str) -> str | None:
    """An optional ISO-8601 argument in the stored spelling."""
    return None if value in (None, "") else _stamp(_moment(value, field))


def _now(tk) -> str:
    return _stamp(tk.ctx.now())


def _later(tk, **delta: Any) -> str:
    return _stamp(tk.ctx.now() + timedelta(**delta))


def _stored(value: Any) -> datetime | None:
    """A stored moment as a UTC datetime."""
    if not value:
        return None
    try:
        return _moment(str(value), "stored value")
    except Exception:  # noqa: BLE001 - a malformed stored value is simply "unknown"
        return None


# -------------------------------------------------------------------------------------------- paging
def _paged(rows: list[Any], page: Any, page_size: Any, key: str, *, default: int = 20, maximum: int = 100) -> dict[str, Any]:
    """One page of ``rows`` for tools that take ``page`` and ``page_size``."""
    number = 1 if page is None else _whole(page, "page", minimum=1)
    size = default if page_size in (None, 0) else _whole(page_size, "page_size", minimum=1, maximum=maximum)
    start = (number - 1) * size
    chunk = rows[start : start + size]
    pages = (len(rows) + size - 1) // size
    return {key: chunk, "pagination": {"page": number, "page_size": size, "total": len(rows), "total_pages": pages, "has_more": start + size < len(rows)}}


def _offset(token: Any, field: str) -> int:
    """A continuation token is the offset of the next record, written as a number."""
    if token in (None, ""):
        return 0
    text = str(token).strip()
    if not text.isdigit():
        raise validation_error(f"{field} must be a token returned by an earlier call of this tool.", field=field, value=token)
    return int(text)


def _tokened(rows: list[Any], token: Any, size: Any, key: str, *, token_name: str = "next_token", size_name: str = "max_results", default: int = 25, maximum: int = 100) -> dict[str, Any]:
    """One page of ``rows`` for tools that continue a list with a token."""
    count = default if size in (None, 0) else _whole(size, size_name, minimum=1, maximum=maximum)
    start = _offset(token, token_name)
    chunk = rows[start : start + count]
    following = str(start + count) if start + count < len(rows) else None
    return {key: chunk, "pagination": {token_name: following, "count": len(chunk), "total": len(rows)}}


# ------------------------------------------------------------------------- who is acting, and where
def _me(tk) -> str:
    """The acting seller's id. Every tool works for this one seller."""
    seller_id = str(tk.principal.user_id)
    if tk.principal.table != "sellers" or tk.get("sellers", seller_id) is None:
        raise permission_denied("These tools act for a seller account; the acting user is not a seller.")
    return seller_id


def _row(tk, table: str, row: dict[str, Any] | None, *, drop: tuple[str, ...] = ()) -> dict[str, Any] | None:
    """A stored row as tools return it: hidden columns removed, JSON decoded, ``true``/``false`` texts as booleans."""
    if row is None:
        return None
    shown = tk.out(table, row) or {}
    for column in _TEXT_FLAGS.get(table, ()):
        if column in shown:
            shown[column] = _flag(shown[column])
    for column in drop:
        shown.pop(column, None)
    return shown


def _rows(tk, table: str, rows: list[dict[str, Any]], *, drop: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    return [_row(tk, table, row, drop=drop) or {} for row in rows]


def _marketplace(tk, marketplace_id: Any, field: str = "marketplace_id") -> dict[str, Any]:
    text = _text(marketplace_id, field) or ""
    row = tk.get("marketplaces", text)
    if row is None:
        raise not_found("Marketplace", text, field=field)
    return row


def _marketplaces(tk, value: Any, field: str = "marketplace_ids", *, minimum: int = 1, maximum: int | None = None) -> list[str]:
    """A list of marketplace ids (or one text with commas): each must exist, duplicates are dropped."""
    if isinstance(value, str):
        value = [part for part in (piece.strip() for piece in value.split(",")) if part]
    found: list[str] = []
    for index, item in enumerate(_items(value, field, minimum=minimum, maximum=maximum)):
        marketplace_id = _marketplace(tk, item, f"{field}[{index}]")["marketplace_id"]
        if marketplace_id not in found:
            found.append(marketplace_id)
    return found


def _participation(tk, marketplace_id: Any, field: str = "marketplace_id") -> dict[str, Any]:
    """The marketplace, which the acting seller must take part in (the rule of the Seller Wallet tools)."""
    marketplace = _marketplace(tk, marketplace_id, field)
    row = tk.first("marketplace_participations", {"seller_id": _me(tk), "marketplace_id": marketplace["marketplace_id"]})
    if row is None or not _flag(row["is_participating"]):
        raise permission_denied(
            f"The seller does not participate in marketplace {marketplace['marketplace_id']} ({marketplace['name']}). Use a marketplace from get_marketplace_participations.",
            marketplace_id=marketplace["marketplace_id"],
        )
    return marketplace


def _in(values: list[Any], prefix: str, params: dict[str, Any]) -> str:
    """Placeholders for an ``IN (...)`` list; the values go into ``params``."""
    names = []
    for index, value in enumerate(values):
        params[f"{prefix}{index}"] = value
        names.append(f":{prefix}{index}")
    return ", ".join(names) or "NULL"


def _uuid(tk, namespace: str) -> str:
    token = tk.ctx.ids.token(f"amazon:{namespace}", 32)
    return f"{token[0:8]}-{token[8:12]}-{token[12:16]}-{token[16:20]}-{token[20:32]}"


def _code(tk, table: str, column: str, prefix: str, width: int) -> str:
    """A new identifier in the style the table already uses (``RPT_779956``): the next number after the highest."""
    return str(tk.next_number(table, column, prefix=prefix, width=width))


def _insert(tk, table: str, values: dict[str, Any]) -> dict[str, Any]:
    """Insert a row; ``created_at`` / ``updated_at`` are written the way the exported data writes them."""
    info = tk.table(table)
    stamps = {name: _now(tk) for name in ("created_at", "updated_at") if info.has(name) and values.get(name) is None}
    return tk.insert(table, {**values, **stamps})


def _update(tk, table: str, key: Any, changes: dict[str, Any]) -> dict[str, Any]:
    """Update a row by primary key; ``updated_at`` is written the way the exported data writes it."""
    if tk.table(table).has("updated_at") and "updated_at" not in changes:
        changes = {**changes, "updated_at": _now(tk)}
    return tk.update(table, key, changes)


def _address(value: Any, field: str, required: tuple[str, ...], optional: tuple[str, ...] = ()) -> dict[str, Any]:
    """An address argument: the required parts must be filled in, unknown parts are refused."""
    given = _obj(value, field)
    unknown = sorted(set(given) - set(required) - set(optional))
    if unknown:
        raise validation_error(f"{field} has unknown part(s): {', '.join(unknown)}.", field=field, unknown=unknown)
    address: dict[str, Any] = {}
    for name in required:
        address[name] = _text(given.get(name), f"{field}.{name}")
    for name in optional:
        text = _text(given.get(name), f"{field}.{name}", required=False)
        if text is not None:
            address[name] = text
    for name in ("country_code", "countryCode"):
        if name in address:
            address[name] = _country(address[name], f"{field}.{name}")
    return address


# ======================================================================================================
# Listings
# ======================================================================================================
_LISTING_NUMBERS = ("price", "buying_price", "regular_price", "business_price", "cost_price")
_LISTING_FIELDS = (
    "catalog_item_id", "title", "description", "price", "quantity", "status", "buying_price", "regular_price", "business_price",
    "quantity_discount_prices", "fulfillment_channel", "fulfillment_availability", "cost_price", "parent_asin", "variation_theme",
)  # fmt: skip


def _listing(tk, sku: Any, field: str = "sku") -> dict[str, Any]:
    """One of the acting seller's listings, by SKU."""
    text = _text(sku, field) or ""
    row = tk.first("listings_items", {"seller_id": _me(tk), "sku": text})
    if row is None:
        raise not_found("Listing with SKU", text, field=field)
    return row


def _listed_in(tk, listing_id: Any) -> list[str]:
    return [row["marketplace_id"] for row in tk.find("listing_marketplaces", {"listing_id": listing_id}, order="marketplace_id")]


def _catalog_brief(tk, catalog_item_id: Any) -> dict[str, Any] | None:
    item = tk.get("catalog_items", catalog_item_id) if catalog_item_id is not None else None
    if item is None:
        return None
    kind = tk.get("product_types", item["product_type_id"]) if item.get("product_type_id") is not None else None
    return {"asin": item["asin"], "item_name": item["item_name"], "brand": item["brand"], "product_type": kind["product_type_name"] if kind else None, "marketplace_id": item["marketplace_id"]}


def _listing_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _row(tk, "listings_items", row) or {}
    shown["marketplace_ids"] = _listed_in(tk, row["id"])
    shown["catalog_item"] = _catalog_brief(tk, row["catalog_item_id"])
    return shown


def _listing_values(tk, given: dict[str, Any], current: dict[str, Any] | None) -> dict[str, Any]:
    """Checked column values for the listing fields that were passed."""
    values: dict[str, Any] = {}
    if "catalog_item_id" in given:
        values["catalog_item_id"] = tk.require("catalog_items", _whole(given["catalog_item_id"], "catalog_item_id", minimum=1), label="Catalog item")["id"]
    if "title" in given:
        values["title"] = _text(given["title"], "title", limit=500)
    if "description" in given:
        values["description"] = _text(given["description"], "description", limit=4000)
    for name in _LISTING_NUMBERS:
        if name in given:
            values[name] = _money(_amount(given[name], name))
    if "quantity" in given:
        values["quantity"] = _whole(given["quantity"], "quantity")
    if "status" in given:
        values["status"] = _one_of(given["status"], LISTING_STATUSES, "status")
    if "fulfillment_channel" in given:
        values["fulfillment_channel"] = _one_of(given["fulfillment_channel"], CHANNELS, "fulfillment_channel")
    if "quantity_discount_prices" in given:
        tiers = []
        for index, tier in enumerate(_items(given["quantity_discount_prices"], "quantity_discount_prices", minimum=0)):
            tier = _obj(tier, f"quantity_discount_prices[{index}]")
            tiers.append({"quantity": _whole(tier.get("quantity"), f"quantity_discount_prices[{index}].quantity", minimum=1), "price": _money(_amount(tier.get("price"), f"quantity_discount_prices[{index}].price"))})
        if len({tier["quantity"] for tier in tiers}) != len(tiers):
            raise validation_error("quantity_discount_prices names a quantity twice.", field="quantity_discount_prices")
        values["quantity_discount_prices"] = sorted(tiers, key=lambda tier: tier["quantity"]) or None
    if "fulfillment_availability" in given:
        entries = [_obj(entry, f"fulfillment_availability[{index}]") for index, entry in enumerate(_items(given["fulfillment_availability"], "fulfillment_availability", minimum=0))]
        values["fulfillment_availability"] = entries or None
    if "parent_asin" in given:
        asin = _text(given["parent_asin"], "parent_asin")
        if tk.first("catalog_items", {"asin": asin}) is None:
            raise not_found("Catalog item with ASIN", asin, field="parent_asin")
        values["parent_asin"] = asin
    if "variation_theme" in given:
        values["variation_theme"] = _text(given["variation_theme"], "variation_theme", limit=100)
    merged = {**(current or {}), **values}
    if merged.get("status") == "ACTIVE" and (not merged.get("title") or merged.get("price") is None):
        raise validation_error("An ACTIVE listing needs a title and a price; add them or use the status INCOMPLETE.", field="status")
    return values


def _set_marketplaces(tk, listing_id: Any, wanted: list[str]) -> None:
    current = _listed_in(tk, listing_id)
    for marketplace_id in current:
        if marketplace_id not in wanted:
            tk.delete("listing_marketplaces", {"listing_id": listing_id, "marketplace_id": marketplace_id})
    for marketplace_id in wanted:
        if marketplace_id not in current:
            _insert(tk, "listing_marketplaces", {"listing_id": listing_id, "marketplace_id": marketplace_id, "created_at": _now(tk)})


def _listing_issues(row: dict[str, Any]) -> list[dict[str, Any]]:
    """What the stored listing itself shows to be missing (there is no separate table of listing issues)."""
    if row["status"] != "INCOMPLETE":
        return []
    missing = [name for name in ("title", "description", "price", "quantity") if row.get(name) in (None, "")]
    return [{"code": "INCOMPLETE_LISTING", "severity": "ERROR", "message": "The listing is incomplete and cannot be bought.", "attribute_names": missing}]


def get_listing_item(tk, sku, marketplace_id):
    marketplace = _marketplace(tk, marketplace_id)
    row = _listing(tk, sku)
    listed = _listed_in(tk, row["id"])
    if marketplace["marketplace_id"] not in listed:
        where = f"it is listed in: {', '.join(listed)}" if listed else "it is not listed in any marketplace yet"
        raise not_found("Listing with SKU", row["sku"], marketplace_id=marketplace["marketplace_id"], listed_in=listed, hint=f"The SKU exists but is not listed in marketplace {marketplace['marketplace_id']}; {where}.")
    listing = _listing_out(tk, row)
    inventory = tk.first("inventory_summaries", {"listing_item_id": row["id"], "marketplace_id": marketplace["marketplace_id"]})
    listing["marketplace"] = {"marketplace_id": marketplace["marketplace_id"], "name": marketplace["name"], "currency_code": marketplace["default_currency_code"]}
    listing["inventory_in_marketplace"] = _row(tk, "inventory_summaries", inventory, drop=("listing_item_id",))
    listing["issues"] = _listing_issues(row)
    return {"listing": listing}


def create_or_update_listing(tk, sku, marketplace_ids, catalog_item_id, **fields):
    seller_id = _me(tk)
    text = _text(sku, "sku", limit=40)
    wanted = _marketplaces(tk, marketplace_ids)
    current = tk.first("listings_items", {"seller_id": seller_id, "sku": text})
    values = _listing_values(tk, {"catalog_item_id": catalog_item_id, **fields}, None)
    # A full replacement: every field that can be passed and was not goes back to its default.
    full = {name: None for name in _LISTING_FIELDS}
    full.update({"quantity": 0, "fulfillment_channel": "DEFAULT"})
    full.update(values)
    if "status" not in values:
        full["status"] = "ACTIVE" if full.get("title") and full.get("price") is not None else "INCOMPLETE"
    if current is None:
        row = _insert(tk, "listings_items", {"seller_id": seller_id, "sku": text, "item_condition": "New", **full})
    else:
        row = _update(tk, "listings_items", current["id"], full)
    _set_marketplaces(tk, row["id"], wanted)
    return {"listing": _listing_out(tk, tk.get("listings_items", row["id"])), "created": current is None}


def update_listing_partial(tk, sku, marketplace_ids=None, **fields):
    row = _listing(tk, sku)
    wanted = _marketplaces(tk, marketplace_ids) if marketplace_ids is not None else None
    values = _listing_values(tk, fields, row)
    if not values and wanted is None:
        raise validation_error("Nothing to update: pass at least one field or marketplace_ids.")
    if values:
        _update(tk, "listings_items", row["id"], values)
    if wanted is not None:
        _set_marketplaces(tk, row["id"], wanted)
    return {"listing": _listing_out(tk, tk.get("listings_items", row["id"])), "updated_fields": sorted(values) + (["marketplace_ids"] if wanted is not None else [])}


def delete_listing_item(tk, sku, marketplace_ids):
    row = _listing(tk, sku)
    wanted = _marketplaces(tk, marketplace_ids)
    listed = _listed_in(tk, row["id"])
    missing = [marketplace_id for marketplace_id in wanted if marketplace_id not in listed]
    if missing:
        raise not_found("Listing with SKU", row["sku"], marketplace_ids=missing, listed_in=listed, hint=f"The SKU is not listed in: {', '.join(missing)}. Nothing was removed.")
    for marketplace_id in wanted:
        tk.delete("listing_marketplaces", {"listing_id": row["id"], "marketplace_id": marketplace_id})
    remaining = _listed_in(tk, row["id"])
    note = "The SKU is no longer listed in the given marketplaces." + ("" if remaining else " It is now listed nowhere; its record, orders and inventory are kept.")
    return {"sku": row["sku"], "removed_from": wanted, "still_listed_in": remaining, "note": note}


def search_listings_items(tk, marketplace_ids, identifier_type, identifier_value, page=None, page_size=None):
    wanted = _marketplaces(tk, marketplace_ids)
    kind = _one_of(identifier_type, ("sku", "asin", "item_name"), "identifier_type")
    value = (_text(identifier_value, "identifier_value") or "").lower()
    params: dict[str, Any] = {"me": _me(tk), "value": value, "like": "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"}
    match = {
        "sku": "LOWER(l.sku) = :value",
        "asin": "LOWER(c.asin) = :value",
        "item_name": "(LOWER(COALESCE(l.title, '')) LIKE :like ESCAPE '\\' OR LOWER(COALESCE(c.item_name, '')) LIKE :like ESCAPE '\\')",
    }[kind]
    rows = tk.db.query(
        "SELECT l.* FROM listings_items l LEFT JOIN catalog_items c ON c.id = l.catalog_item_id "
        f"WHERE l.seller_id = :me AND {match} AND EXISTS (SELECT 1 FROM listing_marketplaces m WHERE m.listing_id = l.id AND m.marketplace_id IN ({_in(wanted, 'mp', params)})) "
        "ORDER BY l.sku, l.id",
        params,
    )
    return _paged([_listing_out(tk, row) for row in rows], page, page_size, "listings", default=20, maximum=100)


# ======================================================================================================
# Orders
# ======================================================================================================
_OWN_ORDER = "EXISTS (SELECT 1 FROM order_items oi JOIN listings_items ol ON ol.id = oi.listing_item_id WHERE oi.amazon_order_id = o.amazon_order_id AND ol.seller_id = :me)"
_ORDER_STATUSES = ("Pending", "Unshipped", "PartiallyShipped", "Shipped", "Canceled", "Unfulfillable", "InvoiceUnconfirmed", "PendingAvailability")
_PAYMENT_METHODS = ("COD", "CVS", "CreditCard", "DebitCard", "AmazonPay", "PayPal", "GiftCard", "StoreCredit", "BankTransfer", "Other")
_EASY_SHIP = {None: ("ReadyForPickup",), "RefusedPickup": ("ReadyForPickup",), "ReadyForPickup": ("PickedUp", "RefusedPickup"), "PickedUp": ()}


def _order(tk, order_id: Any, field: str = "order_id") -> dict[str, Any]:
    """An order of the acting seller: one with at least one item that is the seller's listing."""
    text = _text(order_id, field) or ""
    rows = tk.db.query(f"SELECT o.* FROM orders o WHERE o.amazon_order_id = :id AND {_OWN_ORDER}", {"id": text, "me": _me(tk)})
    if not rows:
        raise not_found("Order", text, field=field)
    return rows[0]


def _order_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    """An order without the restricted parts (the address and the buyer's details have their own tools)."""
    shown = _row(tk, "orders", row, drop=("shipping_address", "regulated_information")) or {}
    marketplace = tk.get("marketplaces", row["marketplace_id"])
    shown["currency_code"] = marketplace["default_currency_code"] if marketplace else None
    return shown


def _order_items(tk, order_id: str) -> list[dict[str, Any]]:
    rows = tk.db.query(
        "SELECT i.*, l.sku AS sku, l.title AS title, l.item_condition AS item_condition, c.asin AS asin FROM order_items i "
        "LEFT JOIN listings_items l ON l.id = i.listing_item_id LEFT JOIN catalog_items c ON c.id = l.catalog_item_id "
        "WHERE i.amazon_order_id = :id ORDER BY i.order_item_id",
        {"id": order_id},
    )
    return [{**(_row(tk, "order_items", {key: row[key] for key in row if key not in ("sku", "title", "asin", "item_condition")}) or {}), "sku": row["sku"], "asin": row["asin"], "title": row["title"], "item_condition": row["item_condition"]} for row in rows]


def _buyer(tk, buyer_id: Any) -> dict[str, Any] | None:
    row = tk.get("buyers", buyer_id) if buyer_id else None
    return {"buyer_id": row["buyer_id"], "name": row["name"], "email": row["email"], "county": row["county"]} if row else None


def get_orders(tk, marketplace_ids, created_after=None, created_before=None, last_updated_after=None, last_updated_before=None, order_statuses=None, fulfillment_channels=None, payment_methods=None, buyer_email=None, page=None, page_size=None):
    params: dict[str, Any] = {"me": _me(tk)}
    clauses = [_OWN_ORDER, f"o.marketplace_id IN ({_in(_marketplaces(tk, marketplace_ids), 'mp', params)})"]
    bounds = {"created_after": ("o.purchase_date", ">", created_after), "created_before": ("o.purchase_date", "<", created_before), "last_updated_after": ("o.last_update_date", ">", last_updated_after), "last_updated_before": ("o.last_update_date", "<", last_updated_before)}
    for name, (column, sign, value) in bounds.items():
        if value not in (None, ""):
            params[name] = _when(value, name)
            clauses.append(f"{column} {sign} :{name}")
    for first, second in (("created_after", "created_before"), ("last_updated_after", "last_updated_before")):
        if first in params and second in params and params[first] >= params[second]:
            raise validation_error(f"{first} must be earlier than {second}.", field=first)
    for name, column, allowed, value in (("order_statuses", "o.order_status", _ORDER_STATUSES, order_statuses), ("fulfillment_channels", "o.fulfillment_channel", ("MFN", "AFN"), fulfillment_channels), ("payment_methods", "o.payment_method", _PAYMENT_METHODS, payment_methods)):
        if value is not None:
            words = [_one_of(item, allowed, f"{name}[{index}]") for index, item in enumerate(_items(value, name))]
            clauses.append(f"{column} IN ({_in(words, name[:3], params)})")
    if buyer_email not in (None, ""):
        params["email"] = _email(buyer_email, "buyer_email").lower()
        clauses.append("EXISTS (SELECT 1 FROM buyers b WHERE b.buyer_id = o.buyer_id AND LOWER(b.email) = :email)")
    rows = tk.db.query(f"SELECT o.* FROM orders o WHERE {' AND '.join(clauses)} ORDER BY o.purchase_date DESC, o.amazon_order_id", params)
    return _paged([_order_out(tk, row) for row in rows], page, page_size, "orders", default=100, maximum=100)


def get_order(tk, order_id):
    row = _order(tk, order_id)
    order = _order_out(tk, row)
    order["item_count"] = tk.count("order_items", {"amazon_order_id": row["amazon_order_id"]})
    order["shipments"] = _rows(tk, "order_shipments", tk.find("order_shipments", {"amazon_order_id": row["amazon_order_id"]}, order="ship_date, id"), drop=("ship_from_address",))
    return {"order": order}


def get_order_buyer_info(tk, order_id):
    row = _order(tk, order_id)
    return {"amazon_order_id": row["amazon_order_id"], "buyer": _buyer(tk, row["buyer_id"]), "shipping_address": _j(row["shipping_address"])}


def get_order_address(tk, order_id):
    row = _order(tk, order_id)
    return {"amazon_order_id": row["amazon_order_id"], "shipping_address": _j(row["shipping_address"])}


def get_order_items(tk, order_id):
    row = _order(tk, order_id)
    items = _order_items(tk, row["amazon_order_id"])
    return {"amazon_order_id": row["amazon_order_id"], "order_status": row["order_status"], "order_items": items, "total": len(items)}


def get_order_items_buyer_info(tk, order_item_id):
    text = _text(order_item_id, "order_item_id") or ""
    item = tk.get("order_items", text)
    if item is None:
        raise not_found("Order item", text)
    try:
        order = _order(tk, item["amazon_order_id"])
    except Exception:  # noqa: BLE001 - an item of somebody else's order does not exist for this seller
        raise not_found("Order item", text) from None
    shown = next(entry for entry in _order_items(tk, order["amazon_order_id"]) if entry["order_item_id"] == text)
    return {"order_item": shown, "amazon_order_id": order["amazon_order_id"], "buyer": _buyer(tk, order["buyer_id"])}


def update_shipment_status(tk, order_id, marketplace_id, shipment_status):
    row = _order(tk, order_id)
    marketplace = _marketplace(tk, marketplace_id)
    status = _one_of(shipment_status, ("ReadyForPickup", "PickedUp", "RefusedPickup"), "shipment_status")
    if marketplace["marketplace_id"] != row["marketplace_id"]:
        raise validation_error(f"Order {row['amazon_order_id']} belongs to marketplace {row['marketplace_id']}, not {marketplace['marketplace_id']}.", field="marketplace_id", order_marketplace_id=row["marketplace_id"])
    if row["fulfillment_channel"] != "MFN":
        raise invalid_transition("The pickup status exists only for merchant-fulfilled (MFN) orders handed to Amazon's logistics; this order is fulfilled by Amazon.", fulfillment_channel=row["fulfillment_channel"])
    if row["order_status"] == "Canceled":
        raise invalid_transition("The order is canceled; its pickup status can no longer change.", order_status=row["order_status"])
    allowed = _EASY_SHIP.get(row["shipment_status"], ())
    if status not in allowed:
        raise invalid_transition(
            f"The pickup status cannot go from {row['shipment_status'] or 'none'} to {status}." + (f" Allowed next: {', '.join(allowed)}." if allowed else " PickedUp is final."),
            current_status=row["shipment_status"], allowed=list(allowed),
        )  # fmt: skip
    updated = _update(tk, "orders", row["amazon_order_id"], {"shipment_status": status, "last_update_date": _now(tk)})
    return {"order": _order_out(tk, updated), "previous_shipment_status": row["shipment_status"]}


def get_order_regulated_info(tk, order_id):
    row = _order(tk, order_id)
    return {
        "amazon_order_id": row["amazon_order_id"],
        "regulated_information": _j(row["regulated_information"]),
        "regulated_order_verification_status": {
            "status": row["verification_status"],
            "requires_merchant_action": _flag(row["verification_requires_merchant_action"]),
            "rejection_reason": row["verification_rejection_reason"],
            "review_date": row["verification_review_date"],
            "external_reviewer_id": row["verification_external_reviewer_id"],
        },
    }


def update_verification_status(tk, order_id, verification_data):
    row = _order(tk, order_id)
    data = _obj(verification_data, "verification_data")
    unknown = sorted(set(data) - {"regulated_order_verification_status", "regulated_information"})
    if unknown:
        raise validation_error(f"verification_data has unknown part(s): {', '.join(unknown)}.", field="verification_data", unknown=unknown)
    change = _obj(data.get("regulated_order_verification_status"), "verification_data.regulated_order_verification_status")
    status = _one_of(change.get("status"), ("Approved", "Rejected", "Pending"), "verification_data.regulated_order_verification_status.status")
    reason = _text(change.get("rejection_reason"), "rejection_reason", required=False, limit=1000)
    if status == "Rejected" and not reason:
        raise validation_error("A rejection needs a rejection_reason.", field="verification_data.regulated_order_verification_status.rejection_reason")
    if status != "Rejected" and reason:
        raise validation_error("rejection_reason belongs to the status Rejected only.", field="verification_data.regulated_order_verification_status.rejection_reason")
    action = change.get("requires_merchant_action")
    if action is not None and not isinstance(action, bool):
        raise validation_error("requires_merchant_action must be true or false.", field="verification_data.regulated_order_verification_status.requires_merchant_action")
    values = {
        "verification_status": status,
        "verification_requires_merchant_action": _word(bool(action) if action is not None else status == "Pending"),
        "verification_rejection_reason": reason,
        "verification_review_date": _now(tk),
        "verification_external_reviewer_id": _text(change.get("external_reviewer_id"), "external_reviewer_id", required=False, limit=100) or "MERCHANT",
        "last_update_date": _now(tk),
    }
    if data.get("regulated_information") is not None:
        values["regulated_information"] = _dumps(_obj(data["regulated_information"], "verification_data.regulated_information"))
    _update(tk, "orders", row["amazon_order_id"], values)
    return get_order_regulated_info(tk, row["amazon_order_id"])


def confirm_shipment(tk, order_id, marketplaceId, packageDetail, codCollectionMethod=None):  # noqa: N803 - published parameter names
    row = _order(tk, order_id)
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")
    if marketplace["marketplace_id"] != row["marketplace_id"]:
        raise validation_error(f"Order {row['amazon_order_id']} belongs to marketplace {row['marketplace_id']}, not {marketplace['marketplace_id']}.", field="marketplaceId", order_marketplace_id=row["marketplace_id"])
    package = _obj(packageDetail, "packageDetail")
    reference = _text(package.get("packageReferenceId"), "packageDetail.packageReferenceId", limit=100)
    shipped_at = _moment(package.get("shipDate"), "packageDetail.shipDate")
    if shipped_at > tk.ctx.now():
        raise validation_error("packageDetail.shipDate is in the future; confirm a shipment once it has left.", field="packageDetail.shipDate")
    lines: dict[str, int] = {}
    for index, entry in enumerate(_items(package.get("orderItems"), "packageDetail.orderItems")):
        entry = _obj(entry, f"packageDetail.orderItems[{index}]")
        item_id = _text(entry.get("orderItemId"), f"packageDetail.orderItems[{index}].orderItemId") or ""
        if item_id in lines:
            raise validation_error(f"Order item {item_id} is named twice in packageDetail.orderItems.", field="packageDetail.orderItems")
        lines[item_id] = _whole(entry.get("quantity"), f"packageDetail.orderItems[{index}].quantity", minimum=1)
    if row["fulfillment_channel"] != "MFN":
        raise invalid_transition("Only merchant-fulfilled (MFN) orders are confirmed by the seller; this order is fulfilled by Amazon.", fulfillment_channel=row["fulfillment_channel"])
    if row["order_status"] not in ("Unshipped", "PartiallyShipped"):
        raise invalid_transition(f"An order with the status {row['order_status']} cannot be confirmed as shipped; it has to be Unshipped or PartiallyShipped.", order_status=row["order_status"])
    items = {item["order_item_id"]: item for item in tk.find("order_items", {"amazon_order_id": row["amazon_order_id"]})}
    for item_id, quantity in lines.items():
        if item_id not in items:
            raise not_found("Order item", item_id, amazon_order_id=row["amazon_order_id"])
        open_quantity = int(items[item_id]["quantity_ordered"] or 0) - int(items[item_id]["quantity_shipped"] or 0)
        if quantity > open_quantity:
            raise validation_error(f"Order item {item_id} has {open_quantity} unit(s) left to ship, not {quantity}.", field="packageDetail.orderItems", order_item_id=item_id, open_quantity=open_quantity)
    if tk.first("order_shipments", {"amazon_order_id": row["amazon_order_id"], "package_reference_id": reference}) is not None:
        raise conflict(f"The order already has a package with the reference {reference}.", package_reference_id=reference)
    ship_from = package.get("shipFrom")
    shipment = _insert(
    tk,
        "order_shipments",
        {
            "amazon_order_id": row["amazon_order_id"],
            "package_reference_id": reference,
            "marketplace_id": row["marketplace_id"],
            "carrier_code": _text(package.get("carrierCode"), "packageDetail.carrierCode", required=False, limit=50),
            "carrier_name": _text(package.get("carrierName"), "packageDetail.carrierName", required=False, limit=100),
            "shipping_method": _text(package.get("shippingMethod"), "packageDetail.shippingMethod", required=False, limit=100),
            "tracking_number": _text(package.get("trackingNumber"), "packageDetail.trackingNumber", required=False, limit=100),
            "ship_date": _stamp(shipped_at),
            "cod_collection_method": _text(codCollectionMethod, "codCollectionMethod", required=False, limit=50),
            "ship_from_supply_source_id": _text(package.get("shipFromSupplySourceId"), "packageDetail.shipFromSupplySourceId", required=False, limit=100),
            "ship_from_address": _obj(ship_from, "packageDetail.shipFrom") if ship_from is not None else None,
        },
    )
    for item_id, quantity in lines.items():
        _insert(tk, "order_shipment_items", {"shipment_id": shipment["id"], "order_item_id": item_id, "quantity_shipped": quantity, "created_at": _now(tk)})
        _update(tk, "order_items", item_id, {"quantity_shipped": int(items[item_id]["quantity_shipped"] or 0) + quantity})
    total = sum(lines.values())
    now_items = tk.find("order_items", {"amazon_order_id": row["amazon_order_id"]})
    left = sum(max(0, int(item["quantity_ordered"] or 0) - int(item["quantity_shipped"] or 0)) for item in now_items)
    updated = _update(
    tk,
        "orders",
        row["amazon_order_id"],
        {
            "order_status": "Shipped" if left == 0 else "PartiallyShipped",
            "number_of_items_shipped": sum(int(item["quantity_shipped"] or 0) for item in now_items),
            "number_of_items_unshipped": left,
            "last_update_date": _now(tk),
        },
    )
    return {
        "order": _order_out(tk, updated),
        "shipment": _row(tk, "order_shipments", shipment),
        "shipped_items": [{"order_item_id": item_id, "quantity_shipped": quantity} for item_id, quantity in lines.items()],
        "units_left_to_ship": left,
        "units_in_this_package": total,
        "note": "The shipment is recorded on the order, and the order's shipped and unshipped counts now follow its items. " + NOT_SENT,
    }


# ======================================================================================================
# FBA inventory
# ======================================================================================================
def _inventory_out(tk, row: dict[str, Any], *, details: bool = False) -> dict[str, Any]:
    listing = tk.get("listings_items", row["listing_item_id"]) or {}
    catalog = _catalog_brief(tk, listing.get("catalog_item_id")) or {}
    shown = {
        "seller_sku": listing.get("sku"),
        "asin": catalog.get("asin"),
        "fn_sku": row["fn_sku"],
        "marketplace_id": row["marketplace_id"],
        "product_name": row["name"],
        "condition": listing.get("item_condition"),
        "total_quantity": row["total_quantity"],
        "last_updated_time": row["last_updated_time"],
    }
    if details:
        shown["inventory_details"] = {
            "listing_status": listing.get("status"),
            "fulfillment_channel": listing.get("fulfillment_channel"),
            "listing_quantity": listing.get("quantity"),
            "fulfillment_availability": _j(listing.get("fulfillment_availability")),
        }
    return shown


def _inventory(tk, sku: Any, marketplace_id: Any, sku_field: str, marketplace_field: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    marketplace = _marketplace(tk, marketplace_id, marketplace_field)
    listing = _listing(tk, sku, sku_field)
    return listing, marketplace, tk.first("inventory_summaries", {"listing_item_id": listing["id"], "marketplace_id": marketplace["marketplace_id"]})


def get_inventory_summaries(tk, granularity_type, granularity_id, marketplace_ids, seller_skus=None, seller_sku=None, details=None, start_date_time=None, next_token=None):
    if str(granularity_type).strip().lower() != "marketplace":
        raise validation_error("granularity_type must be Marketplace.", field="granularity_type", value=granularity_type, allowed=["Marketplace"])
    wanted = _marketplaces(tk, marketplace_ids)
    granularity = _marketplace(tk, granularity_id, "granularity_id")["marketplace_id"]
    if granularity not in wanted:
        raise validation_error("granularity_id must be one of marketplace_ids.", field="granularity_id", value=granularity)
    params: dict[str, Any] = {"me": _me(tk)}
    clauses = ["l.seller_id = :me", f"i.marketplace_id IN ({_in(wanted, 'mp', params)})"]
    if start_date_time not in (None, ""):
        params["since"] = _when(start_date_time, "start_date_time")
        clauses.append("i.last_updated_time >= :since")
    else:
        skus = [_text(item, f"seller_skus[{index}]") for index, item in enumerate(_items(seller_skus, "seller_skus"))] if seller_skus is not None else []
        if seller_sku not in (None, ""):
            skus.append(_text(seller_sku, "seller_sku"))
        if skus:
            clauses.append(f"l.sku IN ({_in(sorted(set(skus)), 'sku', params)})")
    rows = tk.db.query(f"SELECT i.* FROM inventory_summaries i JOIN listings_items l ON l.id = i.listing_item_id WHERE {' AND '.join(clauses)} ORDER BY l.sku, i.marketplace_id, i.id", params)
    result = _tokened([_inventory_out(tk, row, details=bool(details)) for row in rows], next_token, None, "inventory_summaries", default=50)
    return {"granularity": {"granularity_type": "Marketplace", "granularity_id": granularity}, **result}


def create_inventory_item(tk, sellerSku, marketplaceId, productName):  # noqa: N803 - published parameter names
    listing, marketplace, existing = _inventory(tk, sellerSku, marketplaceId, "sellerSku", "marketplaceId")
    name = _text(productName, "productName", limit=500)
    if existing is not None:
        raise conflict(f"SKU {listing['sku']} already has an inventory record in marketplace {marketplace['marketplace_id']}.", seller_sku=listing["sku"], marketplace_id=marketplace["marketplace_id"])
    number = tk.ctx.ids.next_int("inventory_summaries.fn_sku", table="inventory_summaries", column="fn_sku", prefix="X")
    row = _insert(tk, "inventory_summaries", {"listing_item_id": listing["id"], "marketplace_id": marketplace["marketplace_id"], "fn_sku": f"X{number:08d}", "last_updated_time": _now(tk), "total_quantity": 0, "name": name})
    return {"inventory_item": _inventory_out(tk, row)}


def add_inventory(tk, inventory_items):
    seen: set[tuple[str, str]] = set()
    changed = []
    for index, entry in enumerate(_items(inventory_items, "inventory_items", maximum=100)):
        entry = _obj(entry, f"inventory_items[{index}]")
        listing, marketplace, existing = _inventory(tk, entry.get("seller_sku"), entry.get("marketplace_id"), f"inventory_items[{index}].seller_sku", f"inventory_items[{index}].marketplace_id")
        quantity = _whole(entry.get("quantity"), f"inventory_items[{index}].quantity")
        key = (listing["sku"], marketplace["marketplace_id"])
        if key in seen:
            raise validation_error(f"SKU {key[0]} in marketplace {key[1]} is named twice.", field="inventory_items")
        seen.add(key)
        if existing is None:
            raise not_found("Inventory record for SKU", listing["sku"], marketplace_id=marketplace["marketplace_id"], hint="The SKU has no inventory record in this marketplace; create one with create_inventory_item first.")
        updated = _update(tk, "inventory_summaries", existing["id"], {"total_quantity": int(existing["total_quantity"] or 0) + quantity, "last_updated_time": _now(tk)})
        changed.append({**_inventory_out(tk, updated), "quantity_added": quantity, "previous_quantity": existing["total_quantity"]})
    return {"inventory_items": changed, "total": len(changed)}


def delete_inventory_item(tk, seller_sku, marketplace_id):
    listing, marketplace, existing = _inventory(tk, seller_sku, marketplace_id, "seller_sku", "marketplace_id")
    if existing is None:
        raise not_found("Inventory record for SKU", listing["sku"], marketplace_id=marketplace["marketplace_id"])
    tk.delete("inventory_summaries", {"id": existing["id"]})
    return {"deleted": True, "inventory_item": _inventory_out(tk, existing)}


# ======================================================================================================
# Product pricing
# ======================================================================================================
def _batch(requests: Any, run: Any, *, maximum: int) -> dict[str, Any]:
    """Run every request of a batch on its own: a request that is refused is reported, the others still answer."""
    responses = []
    for index, request in enumerate(_items(requests, "requests", maximum=maximum)):
        try:
            body = run(_obj(request, f"requests[{index}]"), index)
            responses.append({"index": index, "status": {"status_code": 200, "reason_phrase": "OK"}, "body": body})
        except ToolError as error:
            status = {"VALIDATION_ERROR": 400, "NOT_FOUND": 404, "PERMISSION_DENIED": 403}.get(str(getattr(error.code, "value", error.code)), 400)
            responses.append({"index": index, "status": {"status_code": status, "reason_phrase": str(getattr(error.code, "value", error.code))}, "error": {"code": str(getattr(error.code, "value", error.code)), "message": error.message, "details": error.details}})
    succeeded = sum(1 for response in responses if "body" in response)
    return {"responses": responses, "succeeded": succeeded, "failed": len(responses) - succeeded}


def _asin_item(tk, asin: Any, field: str = "asin") -> dict[str, Any]:
    text = (_text(asin, field) or "").upper()
    row = tk.first("catalog_items", {"asin": text})
    if row is None:
        raise not_found("Catalog item with ASIN", text, field=field)
    return row


def _offer(tk, listing: dict[str, Any], marketplace: dict[str, Any], *, business: bool = False) -> dict[str, Any]:
    """One listing as an offer in a marketplace (the price a consumer or a business buyer sees)."""
    me = _me(tk)
    price = listing["business_price"] if business and listing["business_price"] is not None else listing["price"]
    shipping = float(listing["shipping_cost"] or 0)
    feedback = tk.first("seller_feedback", {"seller_id": listing["seller_id"], "marketplace_id": marketplace["marketplace_id"]})
    shipping_time = tk.first("shipping_configurations", {"seller_id": listing["seller_id"], "marketplace_id": marketplace["marketplace_id"], "fulfillment_channel": listing["fulfillment_channel"]})
    offer = {
        "seller_id": listing["seller_id"],
        "my_offer": listing["seller_id"] == me,
        "seller_sku": listing["sku"] if listing["seller_id"] == me else None,
        "item_condition": listing["item_condition"],
        "condition_note": listing["condition_note"],
        "fulfillment_channel": listing["fulfillment_channel"],
        "is_fulfilled_by_amazon": listing["fulfillment_channel"] == "AFN",
        "currency_code": marketplace["default_currency_code"],
        "listing_price": _money(price),
        "shipping": _money(shipping),
        "landed_price": _money(float(price or 0) + shipping),
        "seller_feedback_rating": {"positive_feedback_rating": feedback["positive_feedback_rating"], "feedback_count": feedback["feedback_count"]} if feedback else None,
        "shipping_time": {"minimum_hours": shipping_time["minimum_hours"], "maximum_hours": shipping_time["maximum_hours"], "is_prime_eligible": _flag(shipping_time["is_prime_eligible"])} if shipping_time else None,
    }
    if business:
        offer["quantity_discount_prices"] = _j(listing["quantity_discount_prices"], [])
    return offer


def _offers(tk, catalog_item_id: Any, marketplace: dict[str, Any], *, condition: str | None = None, business: bool = False) -> list[dict[str, Any]]:
    """The active offers on a catalog item in a marketplace - of every seller, cheapest landed price first."""
    params: dict[str, Any] = {"item": catalog_item_id, "mp": marketplace["marketplace_id"]}
    sql = (
        "SELECT l.* FROM listings_items l WHERE l.catalog_item_id = :item AND l.status = 'ACTIVE' AND l.price IS NOT NULL "
        "AND EXISTS (SELECT 1 FROM listing_marketplaces m WHERE m.listing_id = l.id AND m.marketplace_id = :mp)"
    )
    if condition:
        params["condition"] = condition
        sql += " AND l.item_condition = :condition"
    if business:
        sql += " AND l.business_price IS NOT NULL"
    offers = [_offer(tk, row, marketplace, business=business) for row in tk.db.query(sql + " ORDER BY l.id", params)]
    return sorted(offers, key=lambda offer: (offer["landed_price"], offer["seller_id"], offer["seller_sku"] or ""))


def _offer_summary(tk, offers: list[dict[str, Any]], marketplace: dict[str, Any]) -> dict[str, Any]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for offer in offers:
        groups.setdefault((offer["item_condition"], offer["fulfillment_channel"]), []).append(offer)
    conditions = sorted({offer["item_condition"] for offer in offers})
    settings = tk.first("offer_summary_configurations", {"marketplace_id": marketplace["marketplace_id"]})
    return {
        "total_offer_count": len(offers),
        "number_of_offers": [{"condition": condition, "fulfillment_channel": channel, "offer_count": len(found)} for (condition, channel), found in sorted(groups.items())],
        "lowest_prices": [{"condition": condition, "fulfillment_channel": channel, "currency_code": found[0]["currency_code"], "listing_price": found[0]["listing_price"], "shipping": found[0]["shipping"], "landed_price": found[0]["landed_price"]} for (condition, channel), found in sorted(groups.items())],
        "buy_box_prices": [
            {"condition": condition, "currency_code": winner["currency_code"], "listing_price": winner["listing_price"], "shipping": winner["shipping"], "landed_price": winner["landed_price"], "seller_id": winner["seller_id"], "my_offer": winner["my_offer"]}
            for condition in conditions
            for winner in [next(offer for offer in offers if offer["item_condition"] == condition)]
        ],
        "marketplace_offer_settings": _row(tk, "offer_summary_configurations", settings, drop=("id", "created_at", "updated_at")),
    }


def _customer(value: Any, field: str = "customer_type") -> bool:
    """``True`` for business buyers."""
    return _one_of(value if value is not None else "Consumer", ("Consumer", "Business"), field) == "Business"


def _reference_price(tk, marketplace: dict[str, Any], base_price: Any) -> dict[str, Any] | None:
    """The competitive reference price of a marketplace: its stored multiplier and shipping applied to a price."""
    defaults = tk.get("competitive_pricing_defaults", marketplace["marketplace_id"])
    if defaults is None or base_price is None:
        return None
    listing_price = _money(float(base_price) * float(defaults["default_price_multiplier"] or 1))
    shipping = _money(defaults["default_shipping_cost"])
    return {
        "currency_code": marketplace["default_currency_code"],
        "condition": defaults["default_condition"],
        "offer_type": defaults["default_offer_type"],
        "quantity_tier": defaults["default_quantity_tier"],
        "listing_price": listing_price,
        "shipping": shipping,
        "landed_price": _money(listing_price + shipping),
        "basis": f"The marketplace's competitive pricing defaults (price multiplier {defaults['default_price_multiplier']}, shipping {defaults['default_shipping_cost']}) applied to the price {_money(base_price)}.",
    }


def _priced_items(tk, marketplace: dict[str, Any], item_type: Any, asins: Any, skus: Any) -> list[tuple[str, dict[str, Any] | None, list[dict[str, Any]]]]:
    """``(identifier, catalog item, the seller's own listings of it in the marketplace)`` per requested item."""
    kind = _one_of(item_type, ("Asin", "Sku"), "item_type")
    given, other, field = (asins, skus, "asins") if kind == "Asin" else (skus, asins, "skus")
    if other:
        raise validation_error(f"item_type {kind} takes {field} only.", field="item_type")
    values = [_text(value, f"{field}[{index}]") or "" for index, value in enumerate(_items(given, field, maximum=20))]
    if len(set(values)) != len(values):
        raise validation_error(f"{field} names an item twice.", field=field)
    me = _me(tk)
    found = []
    for value in values:
        if kind == "Asin":
            item = tk.first("catalog_items", {"asin": value.upper()})
            listings = tk.find("listings_items", {"seller_id": me, "catalog_item_id": item["id"]}, order="sku, id") if item else []
        else:
            listing = tk.first("listings_items", {"seller_id": me, "sku": value})
            item = tk.get("catalog_items", listing["catalog_item_id"]) if listing else None
            listings = [listing] if listing else []
        listings = [row for row in listings if marketplace["marketplace_id"] in _listed_in(tk, row["id"])]
        found.append((value, item, listings))
    return found


def get_pricing(tk, marketplace_id, item_type, asins=None, skus=None, item_condition="New", offer_type="B2C"):
    marketplace = _marketplace(tk, marketplace_id)
    condition = _one_of(item_condition, CONDITIONS, "item_condition")
    business = _one_of(offer_type, ("B2C", "B2B"), "offer_type") == "B2B"
    prices = []
    for value, item, listings in _priced_items(tk, marketplace, item_type, asins, skus):
        offers = []
        for row in listings:
            if row["item_condition"] != condition or (business and row["business_price"] is None):
                continue
            offer = _offer(tk, row, marketplace, business=business)
            offers.append(
                {
                    "seller_sku": row["sku"],
                    "listing_status": row["status"],
                    "item_condition": row["item_condition"],
                    "fulfillment_channel": "AMAZON" if row["fulfillment_channel"] == "AFN" else "MERCHANT",
                    "offer_type": "B2B" if business else "B2C",
                    "buying_price": {"currency_code": offer["currency_code"], "listing_price": offer["listing_price"], "shipping": offer["shipping"], "landed_price": offer["landed_price"]},
                    "regular_price": row["regular_price"],
                    "business_price": row["business_price"],
                    "quantity_discount_prices": _j(row["quantity_discount_prices"], []),
                }
            )
        status = "Success" if listings else "NotFound"
        prices.append({"identifier": value, "status": status, "asin": item["asin"] if item else None, "marketplace_id": marketplace["marketplace_id"], "offers": offers})
    return {"prices": prices, "item_condition": condition, "offer_type": "B2B" if business else "B2C", "note": "An item with the status NotFound is not one of the seller's listings in this marketplace."}


def get_competitive_pricing(tk, marketplace_id, item_type, asins=None, skus=None, customer_type="Consumer"):
    marketplace = _marketplace(tk, marketplace_id)
    business = _customer(customer_type)
    prices = []
    for value, item, listings in _priced_items(tk, marketplace, item_type, asins, skus):
        if item is None:
            prices.append({"identifier": value, "status": "NotFound", "asin": None, "marketplace_id": marketplace["marketplace_id"]})
            continue
        offers = _offers(tk, item["id"], marketplace, business=business)
        conditions = sorted({offer["item_condition"] for offer in offers})
        base = offers[0]["listing_price"] if offers else (listings[0]["price"] if listings else None)
        prices.append(
            {
                "identifier": value,
                "status": "Success",
                "asin": item["asin"],
                "marketplace_id": marketplace["marketplace_id"],
                "competitive_prices": [
                    {"condition": condition, "currency_code": best["currency_code"], "listing_price": best["listing_price"], "shipping": best["shipping"], "landed_price": best["landed_price"], "belongs_to_requester": best["my_offer"]}
                    for condition in conditions
                    for best in [next(offer for offer in offers if offer["item_condition"] == condition)]
                ],
                "number_of_offer_listings": [{"condition": condition, "count": sum(1 for offer in offers if offer["item_condition"] == condition)} for condition in conditions],
                "reference_price": _reference_price(tk, marketplace, base),
            }
        )
    return {"competitive_pricing": prices, "customer_type": "Business" if business else "Consumer"}


def _offers_answer(tk, item: dict[str, Any], marketplace: dict[str, Any], condition: str, business: bool, identifier: dict[str, Any]) -> dict[str, Any]:
    offers = _offers(tk, item["id"], marketplace, condition=condition, business=business)
    return {
        "identifier": {**identifier, "asin": item["asin"], "marketplace_id": marketplace["marketplace_id"], "item_condition": condition, "customer_type": "Business" if business else "Consumer"},
        "summary": _offer_summary(tk, offers, marketplace),
        "offers": offers[:20],
    }


def _listing_offers(tk, seller_sku: Any, marketplace_id: Any, item_condition: Any, customer_type: Any) -> dict[str, Any]:
    marketplace = _marketplace(tk, marketplace_id)
    condition = _one_of(item_condition if item_condition is not None else "New", CONDITIONS, "item_condition")
    business = _customer(customer_type)
    listing = _listing(tk, seller_sku, "seller_sku")
    if marketplace["marketplace_id"] not in _listed_in(tk, listing["id"]):
        raise not_found("Listing with SKU", listing["sku"], marketplace_id=marketplace["marketplace_id"], hint="The SKU is not listed in this marketplace.")
    item = tk.require("catalog_items", listing["catalog_item_id"], label="Catalog item")
    return _offers_answer(tk, item, marketplace, condition, business, {"seller_sku": listing["sku"]})


def _item_offers(tk, asin: Any, marketplace_id: Any, item_condition: Any, customer_type: Any) -> dict[str, Any]:
    marketplace = _marketplace(tk, marketplace_id)
    condition = _one_of(item_condition if item_condition is not None else "New", CONDITIONS, "item_condition")
    return _offers_answer(tk, _asin_item(tk, asin), marketplace, condition, _customer(customer_type), {})


def get_listing_offers(tk, seller_sku, marketplace_id, item_condition, customer_type="Consumer"):
    return _listing_offers(tk, seller_sku, marketplace_id, item_condition, customer_type)


def get_item_offers(tk, asin, marketplace_id, item_condition="New", customer_type="Consumer"):
    return _item_offers(tk, asin, marketplace_id, item_condition, customer_type)


def get_item_offers_batch(tk, requests):
    def run(request: dict[str, Any], index: int) -> dict[str, Any]:
        match = re.fullmatch(r"/products/pricing/v0/items/([A-Za-z0-9]{10})/offers", str(request.get("uri") or ""))
        if not match:
            raise validation_error("uri must be /products/pricing/v0/items/<ASIN>/offers.", field=f"requests[{index}].uri")
        if str(request.get("method") or "").upper() != "GET":
            raise validation_error("Offers are read with the method GET.", field=f"requests[{index}].method")
        return _item_offers(tk, match.group(1), request.get("MarketplaceId"), request.get("ItemCondition"), request.get("CustomerType"))

    return _batch(requests, run, maximum=20)


def get_listing_offers_batch(tk, requests):
    return _batch(requests, lambda request, index: _listing_offers(tk, request.get("seller_sku"), request.get("marketplace_id"), request.get("item_condition"), request.get("customer_type")), maximum=20)


def get_featured_offer_expected_price_batch(tk, requests):
    def run(request: dict[str, Any], index: int) -> dict[str, Any]:
        if str(request.get("method") or "GET").upper() != "GET":
            raise validation_error("The featured offer expected price is read with the method GET.", field=f"requests[{index}].method")
        marketplace = _marketplace(tk, request.get("marketplace_id"), f"requests[{index}].marketplace_id")
        listing = _listing(tk, request.get("sku"), f"requests[{index}].sku")
        location = ((_obj(request.get("segment"), "segment", required=False).get("segment_details") or {}).get("sample_location") or {}).get("postal_code")
        if location and str(location.get("country_code") or "").upper() != marketplace["country_code"]:
            raise validation_error(f"The sample location must be in the marketplace's country ({marketplace['country_code']}).", field=f"requests[{index}].segment")
        item = tk.require("catalog_items", listing["catalog_item_id"], label="Catalog item")
        answer: dict[str, Any] = {"sku": listing["sku"], "asin": item["asin"], "marketplace_id": marketplace["marketplace_id"], "segment": request.get("segment"), "featured_offer_expected_price": None, "competing_featured_offer": None, "current_featured_offer": None}
        if marketplace["marketplace_id"] not in _listed_in(tk, listing["id"]):
            return {**answer, "result_status": "OFFER_NOT_FOUND", "explanation": "The SKU is not listed in this marketplace."}
        if listing["status"] != "ACTIVE" or listing["price"] is None:
            return {**answer, "result_status": "OFFER_NOT_ELIGIBLE", "explanation": f"The listing is {listing['status']}; only an ACTIVE listing with a price can be the featured offer."}
        offers = _offers(tk, item["id"], marketplace, condition=listing["item_condition"])
        answer["current_featured_offer"] = offers[0] if offers else None
        competing = [offer for offer in offers if not offer["my_offer"]]
        if not competing:
            return {**answer, "result_status": "NO_COMPETING_OFFERS", "explanation": "No other seller has an active offer of this condition on the item in this marketplace."}
        target = competing[0]
        expected = _money(max(0.01, target["landed_price"] - float(listing["shipping_cost"] or 0)))
        return {
            **answer,
            "result_status": "VALID_FOEP",
            "competing_featured_offer": target,
            "featured_offer_expected_price": {"currency_code": marketplace["default_currency_code"], "listing_price": expected, "points": None},
            "explanation": "The lowest landed price of the competing offers, less this listing's own shipping cost. Location is not taken into account: the data holds no prices per location.",
        }

    return _batch(requests, run, maximum=40)


def get_competitive_summary_batch(tk, requests):
    def run(request: dict[str, Any], index: int) -> dict[str, Any]:
        included = [_one_of(value, ("featuredBuyingOptions", "referencePrices", "lowestPricedOffers"), f"requests[{index}].includedData") for value in _items(request.get("includedData"), f"requests[{index}].includedData")]
        inputs = _items(request.get("lowestPricedOffersInputs"), f"requests[{index}].lowestPricedOffersInputs", minimum=0, maximum=5)
        if inputs and "lowestPricedOffers" not in included:
            raise validation_error("lowestPricedOffersInputs is only valid when includedData asks for lowestPricedOffers.", field=f"requests[{index}].lowestPricedOffersInputs")
        marketplace = _marketplace(tk, request.get("marketplaceId"), f"requests[{index}].marketplaceId")
        item = _asin_item(tk, request.get("asin"), f"requests[{index}].asin")
        answer: dict[str, Any] = {"asin": item["asin"], "marketplace_id": marketplace["marketplace_id"]}
        offers = _offers(tk, item["id"], marketplace)
        if "featuredBuyingOptions" in included:
            answer["featured_buying_options"] = [
                {"buying_option_type": condition, "segmented_featured_offers": [next(offer for offer in offers if offer["item_condition"] == condition)]} for condition in sorted({offer["item_condition"] for offer in offers})
            ]
        if "referencePrices" in included:
            reference = _reference_price(tk, marketplace, offers[0]["listing_price"] if offers else None)
            answer["reference_prices"] = [{"name": "CompetitivePriceThreshold", **reference}] if reference else []
        if "lowestPricedOffers" in included:
            answer["lowest_priced_offers"] = []
            for position, entry in enumerate(inputs or [{"itemCondition": "New", "offerType": "Consumer"}]):
                entry = _obj(entry, f"requests[{index}].lowestPricedOffersInputs[{position}]")
                condition = _one_of(entry.get("itemCondition"), CONDITIONS, "itemCondition")
                business = _customer(entry.get("offerType"), "offerType")
                answer["lowest_priced_offers"].append({"lowest_priced_offers_input": {"item_condition": condition, "offer_type": "Business" if business else "Consumer"}, "offers": _offers(tk, item["id"], marketplace, condition=condition, business=business)[:20]})
        return answer

    return _batch(requests, run, maximum=20)


# ======================================================================================================
# Catalog and product types
# ======================================================================================================
def _catalog_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _row(tk, "catalog_items", row) or {}
    kind = tk.get("product_types", row["product_type_id"]) if row.get("product_type_id") is not None else None
    shown["product_type"] = kind["product_type_name"] if kind else None
    shown["browse_nodes"] = tk.db.query(
        "SELECT b.browse_node_id, b.display_name, b.marketplace_id FROM catalog_item_browse_nodes x JOIN browse_nodes b ON b.id = x.browse_node_id WHERE x.catalog_item_id = :id ORDER BY b.browse_node_id",
        {"id": row["id"]},
    )
    return shown


def get_catalog_item(tk, asin, marketplace_ids):
    wanted = _marketplaces(tk, marketplace_ids)
    item = _asin_item(tk, asin)
    if item["marketplace_id"] not in wanted:
        raise not_found("Catalog item with ASIN", item["asin"], marketplace_ids=wanted, hint=f"The item is in the catalog of marketplace {item['marketplace_id']}, not of the marketplaces asked for.")
    return {"item": _catalog_out(tk, item)}


def search_catalog_items(tk, marketplace_ids, keywords=None, page_size=None, page=None):
    wanted = _marketplaces(tk, marketplace_ids, maximum=1)
    params: dict[str, Any] = {"mp": wanted[0]}
    clauses = ["c.marketplace_id = :mp"]
    words = [(_text(word, f"keywords[{index}]") or "").lower() for index, word in enumerate(_items(keywords, "keywords", minimum=0, maximum=20))]
    for index, word in enumerate(words):
        params[f"k{index}"] = "%" + word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        clauses.append(f"LOWER(COALESCE(c.item_name, '')) LIKE :k{index} ESCAPE '\\'")
    rows = tk.db.query(f"SELECT c.* FROM catalog_items c WHERE {' AND '.join(clauses)} ORDER BY c.item_name, c.asin", params)
    result = _paged([_catalog_out(tk, row) for row in rows], page, page_size, "items", default=10, maximum=100)
    return {**result, "marketplace_id": wanted[0], "keywords": words}


def search_product_types(tk, keywords):
    words = [(_text(word, f"keywords[{index}]") or "").lower() for index, word in enumerate(_items(keywords, "keywords", maximum=20))]
    rows = tk.find("product_types", {"is_active": 1}, order="product_type_name")
    found = [row for row in rows if any(word in f"{row['product_type_name']} {row['description'] or ''}".lower() for word in words)]
    return {"product_types": _rows(tk, "product_types", found), "total": len(found), "keywords": words, "note": "A product type matches when its name or description contains one of the keywords."}


def get_product_type_definition(tk, product_type):
    name = (_text(product_type, "product_type") or "").upper()
    row = tk.first("product_types", {"product_type_name": name})
    if row is None:
        raise not_found("Product type", name)
    items = tk.find("catalog_items", {"product_type_id": row["id"]})
    attributes: dict[str, int] = {}
    for item in items:
        for key in _j(item["attributes"], {}) or {}:
            attributes[key] = attributes.get(key, 0) + 1
    mappings = tk.db.query(
        "SELECT m.marketplace_id, m.priority, f.category_name, f.referral_fee_rate, f.minimum_referral_fee, f.maximum_referral_fee, f.closing_fee FROM product_category_mappings m "
        "JOIN fee_categories f ON f.id = m.fee_category_id WHERE m.product_type = :name AND m.is_active = 1 AND f.is_active = 1 ORDER BY m.marketplace_id, m.priority, m.id",
        {"name": name},
    )
    return {
        "product_type": _row(tk, "product_types", row),
        "attributes": [{"name": key, "used_by_catalog_items": count, "required": count == len(items)} for key, count in sorted(attributes.items())],
        "catalog_item_count": len(items),
        "fee_categories": mappings,
        "note": "The database holds no attribute schema for product types. The attributes listed are the ones the catalog items of this type carry; 'required' means every one of them has it.",
    }


# ======================================================================================================
# Product fees
# ======================================================================================================
def _fee_category(tk, product_type: str | None, marketplace_id: str) -> dict[str, Any] | None:
    """The fee category of a product type: the mapping of this marketplace first, then a general one; lowest priority number wins."""
    if not product_type:
        return None
    rows = tk.db.query(
        "SELECT f.* FROM product_category_mappings m JOIN fee_categories f ON f.id = m.fee_category_id "
        "WHERE m.product_type = :type AND m.is_active = 1 AND f.is_active = 1 AND (m.marketplace_id = :mp OR m.marketplace_id IS NULL) "
        "ORDER BY CASE WHEN m.marketplace_id = :mp THEN 0 ELSE 1 END, m.priority, m.id LIMIT 1",
        {"type": product_type, "mp": marketplace_id},
    )
    return rows[0] if rows else None


def _price_part(value: Any, field: str, currency: str, *, required: bool = True) -> float:
    if value is None and not required:
        return 0.0
    part = _obj(value, field)
    if _currency(part.get("CurrencyCode"), f"{field}.CurrencyCode") != currency:
        raise validation_error(f"{field}.CurrencyCode must be the marketplace's currency, {currency}.", field=f"{field}.CurrencyCode", expected=currency)
    return _amount(part.get("Amount"), f"{field}.Amount")


def _fees_estimate(tk, id_type: str, id_value: Any, request: Any, field: str) -> dict[str, Any]:
    request = _obj(request, field)
    marketplace = _marketplace(tk, request.get("MarketplaceId"), f"{field}.MarketplaceId")
    identifier = _text(request.get("Identifier"), f"{field}.Identifier", limit=200)
    currency = marketplace["default_currency_code"]
    price = _obj(request.get("PriceToEstimateFees"), f"{field}.PriceToEstimateFees")
    listing_price = _price_part(price.get("ListingPrice"), f"{field}.PriceToEstimateFees.ListingPrice", currency)
    shipping = _price_part(price.get("Shipping"), f"{field}.PriceToEstimateFees.Shipping", currency, required=False)
    amazon_fulfilled = request.get("IsAmazonFulfilled")
    if amazon_fulfilled is not None and not isinstance(amazon_fulfilled, bool):
        raise validation_error("IsAmazonFulfilled must be true or false.", field=f"{field}.IsAmazonFulfilled")
    program = request.get("OptionalFulfillmentProgram")
    if program is not None:
        program = _one_of(program, ("FBA_CORE", "FBA_SNL", "FBA_EFN"), f"{field}.OptionalFulfillmentProgram")
        if not amazon_fulfilled:
            raise validation_error("OptionalFulfillmentProgram applies to offers fulfilled by Amazon only.", field=f"{field}.OptionalFulfillmentProgram")
    if id_type == "SellerSKU":
        listing = _listing(tk, id_value, "seller_sku")
        item = tk.require("catalog_items", listing["catalog_item_id"], label="Catalog item")
    else:
        item = _asin_item(tk, id_value)
    kind = tk.get("product_types", item["product_type_id"]) if item.get("product_type_id") is not None else None
    product_type = kind["product_type_name"] if kind else None
    answer: dict[str, Any] = {
        "fees_estimate_identifier": {"marketplace_id": marketplace["marketplace_id"], "id_type": id_type, "id_value": id_value if id_type == "SellerSKU" else item["asin"], "seller_input_identifier": identifier, "is_amazon_fulfilled": bool(amazon_fulfilled), "price_to_estimate_fees": {"currency_code": currency, "listing_price": _money(listing_price), "shipping": _money(shipping)}},
        "asin": item["asin"],
        "product_type": product_type,
    }
    category = _fee_category(tk, product_type, marketplace["marketplace_id"])
    if category is None:
        return {**answer, "status": "ClientError", "fees_estimate": None, "error": {"code": "NoFeeCategory", "message": f"No active fee category is mapped to the product type {product_type} for marketplace {marketplace['marketplace_id']}, so the fees cannot be estimated."}}
    basis = listing_price + shipping
    referral = min(max(basis * float(category["referral_fee_rate"] or 0), float(category["minimum_referral_fee"] or 0)), float(category["maximum_referral_fee"]) if category["maximum_referral_fee"] is not None else float("inf"))
    details = [{"fee_type": "ReferralFee", "fee_amount": _money(referral), "basis": f"{category['referral_fee_rate']} of {_money(basis)} (price plus shipping), at least {category['minimum_referral_fee']}, at most {category['maximum_referral_fee']}"}]
    if category["closing_fee"]:
        details.append({"fee_type": "VariableClosingFee", "fee_amount": _money(category["closing_fee"]), "basis": "closing fee of the fee category"})
    if amazon_fulfilled:
        fba = tk.first("fulfillment_fee_configurations", {"marketplace_id": marketplace["marketplace_id"], "is_active": "true"})
        level = tk.first("fulfillment_service_levels", {"marketplace_id": marketplace["marketplace_id"], "is_active": "true"})
        if fba is None:
            return {**answer, "status": "ClientError", "fees_estimate": None, "error": {"code": "NoFulfilmentFees", "message": f"Marketplace {marketplace['marketplace_id']} has no active fulfilment fee configuration, so the fees of an offer fulfilled by Amazon cannot be estimated."}}
        weight = float(level["default_item_weight_value"] or 0) if level else 0.0
        parts = {"base_fulfillment_fee": float(fba["base_fulfillment_fee"] or 0), "weight_fee": float(fba["weight_fee_per_unit"] or 0) * weight, "packaging_fee": float(fba["packaging_fee"] or 0), "handling_fee": float(fba["handling_fee"] or 0)}
        details.append({"fee_type": "FBAFees", "fee_amount": _money(sum(parts.values())), "included_fees": {name: _money(value) for name, value in parts.items()}, "basis": f"fulfilment fee configuration of the marketplace; weight fee for the default item weight {weight} {fba['weight_unit']}", "fulfillment_program": program or "FBA_CORE"})
    total = _money(sum(detail["fee_amount"] for detail in details))
    return {**answer, "status": "Success", "fee_category": category["category_name"], "fees_estimate": {"time_of_fees_estimation": _now(tk), "currency_code": currency, "total_fees_estimate": total, "fee_detail_list": details}, "error": None}


def get_my_fees_estimate_for_sku(tk, seller_sku, fees_estimate_request):
    return {"fees_estimate_result": _fees_estimate(tk, "SellerSKU", _text(seller_sku, "seller_sku"), fees_estimate_request, "fees_estimate_request")}


def get_my_fees_estimate_for_asin(tk, asin, fees_estimate_request):
    return {"fees_estimate_result": _fees_estimate(tk, "ASIN", asin, fees_estimate_request, "fees_estimate_request")}


def get_my_fees_estimates(tk, fees_estimate_requests):
    results = []
    for index, entry in enumerate(_items(fees_estimate_requests, "fees_estimate_requests", maximum=20)):
        entry = _obj(entry, f"fees_estimate_requests[{index}]")
        id_type = _one_of(entry.get("IdType"), ("ASIN", "SellerSKU"), f"fees_estimate_requests[{index}].IdType")
        value = _text(entry.get("IdValue"), f"fees_estimate_requests[{index}].IdValue")
        try:
            results.append(_fees_estimate(tk, id_type, value, entry.get("FeesEstimateRequest"), f"fees_estimate_requests[{index}].FeesEstimateRequest"))
        except ToolError as error:
            code = str(getattr(error.code, "value", error.code))
            results.append({"fees_estimate_identifier": {"id_type": id_type, "id_value": value}, "status": "ClientError", "fees_estimate": None, "error": {"code": code, "message": error.message}})
    succeeded = sum(1 for result in results if result["status"] == "Success")
    return {"fees_estimate_results": results, "succeeded": succeeded, "failed": len(results) - succeeded}


# ======================================================================================================
# Reports
# ======================================================================================================
_PERIODS = {
    "PT5M": timedelta(minutes=5), "PT15M": timedelta(minutes=15), "PT30M": timedelta(minutes=30), "PT1H": timedelta(hours=1), "PT2H": timedelta(hours=2),
    "PT4H": timedelta(hours=4), "PT8H": timedelta(hours=8), "PT12H": timedelta(hours=12), "P1D": timedelta(days=1), "P2D": timedelta(days=2),
    "P3D": timedelta(days=3), "PT84H": timedelta(hours=84), "P7D": timedelta(days=7), "P14D": timedelta(days=14), "P15D": timedelta(days=15),
    "P18D": timedelta(days=18), "P30D": timedelta(days=30), "P1M": timedelta(days=30),
}  # fmt: skip


def _kind(value: Any, field: str) -> str:
    """A report, feed or notification type: capital letters, digits and underscores."""
    text = (_text(value, field, limit=120) or "").upper()
    if not re.fullmatch(r"[A-Z0-9_]+", text):
        raise validation_error(f"{field} must consist of letters, digits and underscores, for example GET_MERCHANT_LISTINGS_ALL_DATA.", field=field, value=value)
    return text


def _bare(kind: Any) -> str:
    """A type without the underscores the older spelling puts around it (``_GET_X_`` is ``GET_X``)."""
    return str(kind or "").strip().strip("_").upper()


def _kinds(value: Any, field: str, *, required: bool = False) -> list[str] | None:
    if value is None and not required:
        return None
    return sorted({_bare(_kind(item, f"{field}[{index}]")) for index, item in enumerate(_items(value, field, maximum=10))})


def _matches_marketplaces(row: dict[str, Any], wanted: list[str] | None) -> bool:
    return wanted is None or any(marketplace_id in wanted for marketplace_id in (_j(row["marketplace_ids"], []) or []))


def _created_window(tk, since: Any, until: Any, since_name: str, until_name: str) -> tuple[str, str]:
    start = _when(since, since_name) or _later(tk, days=-90)
    end = _when(until, until_name) or _now(tk)
    if start > end:
        raise validation_error(f"{since_name} must not be later than {until_name}.", field=since_name)
    return start, end


def _statuses(value: Any, field: str) -> list[str] | None:
    return None if value is None else [_one_of(item, PROCESSING_STATUSES, f"{field}[{index}]") for index, item in enumerate(_items(value, field))]


def _report_content(tk, report_type: str, marketplaces: list[str], start: str, end: str) -> dict[str, Any] | None:
    """The rows of a report, computed from the seller's data; ``None`` for a report type the data cannot fill."""
    params: dict[str, Any] = {"me": _me(tk), "start": start, "end": end}
    places = _in(marketplaces, "mp", params)
    kind = _bare(report_type)
    if "LISTINGS" in kind:
        rows = tk.db.query(
            "SELECT l.sku AS seller_sku, c.asin AS asin, l.title AS item_name, l.price AS price, l.quantity AS quantity, l.status AS status, l.fulfillment_channel AS fulfillment_channel, "
            "l.item_condition AS item_condition, m.marketplace_id AS marketplace_id FROM listings_items l JOIN listing_marketplaces m ON m.listing_id = l.id LEFT JOIN catalog_items c ON c.id = l.catalog_item_id "
            f"WHERE l.seller_id = :me AND m.marketplace_id IN ({places}) ORDER BY l.sku, m.marketplace_id",
            params,
        )
        return {"basis": "The seller's listings in the report's marketplaces, as they are now.", "rows": rows}
    if "INVENTORY" in kind and "VENDOR" not in kind:
        rows = tk.db.query(
            "SELECT l.sku AS seller_sku, i.fn_sku AS fn_sku, c.asin AS asin, i.name AS product_name, l.item_condition AS condition, i.total_quantity AS total_quantity, i.marketplace_id AS marketplace_id, "
            "i.last_updated_time AS last_updated_time FROM inventory_summaries i JOIN listings_items l ON l.id = i.listing_item_id LEFT JOIN catalog_items c ON c.id = l.catalog_item_id "
            f"WHERE l.seller_id = :me AND i.marketplace_id IN ({places}) ORDER BY l.sku, i.marketplace_id",
            params,
        )
        return {"basis": "The seller's FBA inventory records in the report's marketplaces, as they are now.", "rows": rows}
    if "ORDERS" in kind:
        rows = tk.db.query(
            "SELECT o.amazon_order_id AS amazon_order_id, o.purchase_date AS purchase_date, o.last_update_date AS last_update_date, o.order_status AS order_status, o.fulfillment_channel AS fulfillment_channel, "
            "o.sales_channel AS sales_channel, o.marketplace_id AS marketplace_id, i.order_item_id AS order_item_id, l.sku AS seller_sku, i.quantity_ordered AS quantity, i.item_price AS item_price, i.item_tax AS item_tax "
            "FROM orders o JOIN order_items i ON i.amazon_order_id = o.amazon_order_id JOIN listings_items l ON l.id = i.listing_item_id "
            f"WHERE l.seller_id = :me AND o.marketplace_id IN ({places}) AND o.purchase_date >= :start AND o.purchase_date <= :end ORDER BY o.purchase_date, o.amazon_order_id, i.order_item_id",
            params,
        )
        return {"basis": "The seller's order items of orders bought in the report's period and marketplaces.", "rows": rows}
    if "SALES" in kind:
        rows = tk.db.query(
            "SELECT substr(o.purchase_date, 1, 10) AS date, o.marketplace_id AS marketplace_id, COUNT(DISTINCT o.amazon_order_id) AS orders, SUM(i.quantity_ordered) AS units_ordered, "
            "ROUND(SUM(i.quantity_ordered * i.item_price), 2) AS ordered_product_sales FROM orders o JOIN order_items i ON i.amazon_order_id = o.amazon_order_id JOIN listings_items l ON l.id = i.listing_item_id "
            f"WHERE l.seller_id = :me AND o.marketplace_id IN ({places}) AND o.order_status <> 'Canceled' AND o.purchase_date >= :start AND o.purchase_date <= :end GROUP BY 1, 2 ORDER BY 1, 2",
            params,
        )
        return {"basis": "Sales of the seller's items per day and marketplace in the report's period (canceled orders left out). The data holds no page views, so the traffic part is absent.", "rows": rows}
    return None


def _report_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _row(tk, "reports", row) or {}


def create_report(tk, report_type, marketplace_ids, data_start_time=None, data_end_time=None, report_schedule_id=None, report_document_id=None, compression_algorithm=None, report_options=None):
    kind = _kind(report_type, "report_type")
    marketplaces = _marketplaces(tk, marketplace_ids, maximum=25)
    now = _now(tk)
    start = _when(data_start_time, "data_start_time") or now
    end = _when(data_end_time, "data_end_time") or now
    for name, value in (("data_start_time", start), ("data_end_time", end)):
        if value > now:
            raise validation_error(f"{name} must not be in the future.", field=name)
    if data_start_time not in (None, "") and data_end_time not in (None, "") and end <= start:
        raise validation_error("data_end_time must be after data_start_time.", field="data_end_time")
    if end < start:
        raise validation_error("data_start_time must not be later than data_end_time (which defaults to now).", field="data_start_time")
    if report_schedule_id not in (None, ""):
        tk.require("report_schedules", _text(report_schedule_id, "report_schedule_id"), label="Report schedule")
    compression = _one_of(compression_algorithm, ("GZIP", "ZIP"), "compression_algorithm") if compression_algorithm not in (None, "") else None
    options = _obj(report_options, "report_options", required=False) or None
    values: dict[str, Any] = {
        "report_id": _code(tk, "reports", "report_id", "RPT_", 6),
        "report_type": kind,
        "marketplace_ids": marketplaces,
        "data_start_time": start,
        "data_end_time": end,
        "report_schedule_id": _text(report_schedule_id, "report_schedule_id", required=False),
        "created_time": now,
        "processing_start_time": now,
        "processing_end_time": now,
        "compression_algorithm": compression,
        "report_options": options,
    }
    if report_document_id not in (None, ""):
        document = tk.require("report_documents", _text(report_document_id, "report_document_id"), label="Report document")
        report = _insert(tk, "reports", {**values, "processing_status": "DONE", "report_document_id": document["report_document_id"], "report_document_url": document["url"]})
        return {"report": _report_out(tk, report), "note": "The report refers to the existing document; no new content was computed."}
    content = _report_content(tk, kind, marketplaces, start, end)
    if content is None:
        report = _insert(tk, "reports", {**values, "processing_status": "FATAL"})
        return {"report": _report_out(tk, report), "note": f"The report is recorded with the status FATAL: this environment has no data from which a report of the type {kind} could be computed (it can compute listings, inventory, orders and sales reports)."}
    document = _insert(
    tk,
        "report_documents",
        {"report_document_id": _code(tk, "report_documents", "report_document_id", "REPDOC_", 6), "compression_algorithm": None, "content": _dumps({"report_type": kind, "marketplace_ids": marketplaces, "data_start_time": start, "data_end_time": end, **content}), "content_type": "application/json", "created_at": now},
    )
    report = _insert(tk, "reports", {**values, "processing_status": "DONE", "report_document_id": document["report_document_id"]})
    return {"report": _report_out(tk, report), "row_count": len(content["rows"]), "note": "The report was computed at once from the database and is DONE; read its rows with get_report_document. " + NO_FILE}


def get_reports(tk, report_types=None, processing_statuses=None, marketplace_ids=None, page_size=None, created_since=None, created_until=None):
    kinds = _kinds(report_types, "report_types")
    statuses = _statuses(processing_statuses, "processing_statuses")
    wanted = _marketplaces(tk, marketplace_ids, maximum=10) if marketplace_ids is not None else None
    start, end = _created_window(tk, created_since, created_until, "created_since", "created_until")
    size = 10 if page_size in (None, 0) else _whole(page_size, "page_size", minimum=1, maximum=100)
    rows = tk.db.query("SELECT * FROM reports WHERE created_time >= :start AND created_time <= :end ORDER BY created_time DESC, report_id", {"start": start, "end": end})
    found = [row for row in rows if (kinds is None or _bare(row["report_type"]) in kinds) and (statuses is None or row["processing_status"] in statuses) and _matches_marketplaces(row, wanted)]
    return {
        "reports": [_report_out(tk, row) for row in found[:size]],
        "pagination": {"page_size": size, "count": min(size, len(found)), "total": len(found), "has_more": len(found) > size},
        "created_since": start,
        "created_until": end,
        "note": "Newest first. This tool has no token to continue a list: narrow the filters or raise page_size (up to 100) when has_more is true. Without created_since only the last 90 days are searched.",
    }


def get_report(tk, report_id):
    return {"report": _report_out(tk, tk.require("reports", _text(report_id, "report_id"), label="Report"))}


def cancel_report(tk, report_id):
    row = tk.require("reports", _text(report_id, "report_id"), label="Report")
    if row["processing_status"] != "IN_QUEUE":
        raise invalid_transition(f"Only a report that is IN_QUEUE can be cancelled; this one is {row['processing_status']}.", processing_status=row["processing_status"])
    return {"report": _report_out(tk, _update(tk, "reports", row["report_id"], {"processing_status": "CANCELLED"}))}


def get_report_document(tk, report_document_id):
    document_id = _text(report_document_id, "report_document_id") or ""
    row = tk.get("report_documents", document_id)
    report = tk.first("reports", {"report_document_id": document_id})
    if row is None and report is None:
        raise not_found("Report document", document_id)
    document = _row(tk, "report_documents", row) if row else {"report_document_id": document_id, "url": report["report_document_url"], "encryption_details": _j(report["encryption_details"]), "compression_algorithm": report["compression_algorithm"], "content": None, "content_type": None}
    content = _j(document.get("content")) if isinstance(document.get("content"), str) else document.get("content")
    document["content"] = content
    document["report_id"] = report["report_id"] if report else None
    if content is None:
        note = "The exported data holds no content for this document, and its URL cannot be fetched from this environment: only the document's details are available."
    else:
        note = "The content holds the report's rows as they were computed when the report was created. " + NO_FILE
    return {"report_document": document, "note": note}


def _schedule(tk, schedule_id: Any) -> dict[str, Any]:
    return tk.require("report_schedules", _text(schedule_id, "report_schedule_id"), label="Report schedule")


def get_report_schedules(tk, report_types):
    kinds = _kinds(report_types, "report_types", required=True) or []
    rows = [row for row in tk.find("report_schedules", order="report_type, report_schedule_id") if _bare(row["report_type"]) in kinds]
    return {"report_schedules": _rows(tk, "report_schedules", rows), "total": len(rows)}


def create_report_schedule(tk, report_type, marketplace_ids, period, report_options=None):
    kind = _kind(report_type, "report_type")
    marketplaces = _marketplaces(tk, marketplace_ids, maximum=25)
    interval = _one_of(period, tuple(_PERIODS), "period")
    options = _obj(report_options, "report_options", required=False) or None
    replaced = []
    for row in tk.find("report_schedules", {"status": ["ACTIVE", "INACTIVE"]}, order="report_schedule_id"):
        if _bare(row["report_type"]) == _bare(kind) and sorted(_j(row["marketplace_ids"], []) or []) == sorted(marketplaces):
            _update(tk, "report_schedules", row["report_schedule_id"], {"status": "CANCELLED", "next_report_creation_time": None})
            replaced.append(row["report_schedule_id"])
    schedule = _insert(
    tk,
        "report_schedules",
        {"report_schedule_id": _code(tk, "report_schedules", "report_schedule_id", "SCHED_", 6), "report_type": kind, "marketplace_ids": marketplaces, "report_options": options, "period": interval, "status": "ACTIVE", "next_report_creation_time": _stamp(tk.ctx.now() + _PERIODS[interval])},
    )
    return {
        "report_schedule": _row(tk, "report_schedules", schedule),
        "replaced_schedule_ids": replaced,
        "note": "The schedule is recorded. Nothing runs on a timer in this environment, so no report is created by it; use create_report for a report now." + (" P1M is counted as 30 days." if interval == "P1M" else ""),
    }


def get_report_schedule(tk, report_schedule_id):
    return {"report_schedule": _row(tk, "report_schedules", _schedule(tk, report_schedule_id))}


def cancel_report_schedule(tk, report_schedule_id):
    row = _schedule(tk, report_schedule_id)
    if row["status"] == "CANCELLED":
        raise invalid_transition("The report schedule is already cancelled.", status=row["status"])
    updated = _update(tk, "report_schedules", row["report_schedule_id"], {"status": "CANCELLED", "next_report_creation_time": None})
    return {"report_schedule": _row(tk, "report_schedules", updated), "previous_status": row["status"]}


# ======================================================================================================
# Notifications
# ======================================================================================================
def _destination(tk, destination_id: Any, field: str = "destination_id") -> dict[str, Any]:
    return tk.require("notification_destinations", _text(destination_id, field), label="Destination")


def create_destination(tk, name, resource):
    label = _text(name, "name", limit=256)
    given = _obj(resource, "resource")
    kinds = {"sqs": "sqs", "eventbridge": "eventBridge", "event_bridge": "eventBridge"}
    found = {kinds[key.lower()]: value for key, value in given.items() if key.lower() in kinds and value is not None}
    unknown = sorted(key for key in given if key.lower() not in kinds)
    if unknown or len(found) != 1:
        raise validation_error("resource must hold exactly one of sqs (with arn) or eventBridge (with accountId and region).", field="resource", unknown=unknown)
    kind, settings = next(iter(found.items()))
    settings = _obj(settings, f"resource.{kind}")
    if kind == "sqs":
        arn = _text(settings.get("arn"), "resource.sqs.arn", limit=1000) or ""
        if not arn.startswith("arn:aws:sqs:"):
            raise validation_error("resource.sqs.arn must be the ARN of an SQS queue (arn:aws:sqs:<region>:<account>:<queue>).", field="resource.sqs.arn")
        stored = {"sqs": {"arn": arn}}
    else:
        account = _text(settings.get("accountId", settings.get("account_id")), "resource.eventBridge.accountId", limit=40)
        region = _text(settings.get("region"), "resource.eventBridge.region", limit=40)
        stored = {"eventBridge": {"accountId": account, "region": region}}
    for row in tk.find("notification_destinations"):
        if _j(row["resource"]) == stored:
            raise conflict(f"Destination {row['destination_id']} already delivers to this resource.", destination_id=row["destination_id"])
    row = _insert(tk, "notification_destinations", {"destination_id": _code(tk, "notification_destinations", "destination_id", "DEST_", 6), "name": label, "resource": stored})
    return {"destination": _row(tk, "notification_destinations", row), "note": "The destination is recorded. " + NOT_SENT}


def get_destinations(tk):
    rows = tk.find("notification_destinations", order="name, destination_id")
    return {"destinations": _rows(tk, "notification_destinations", rows), "total": len(rows)}


def get_destination(tk, destination_id):
    return {"destination": _row(tk, "notification_destinations", _destination(tk, destination_id))}


def delete_destination(tk, destination_id):
    row = _destination(tk, destination_id)
    used = tk.find("notification_subscriptions", {"destination_id": row["destination_id"]}, order="subscription_id")
    if used:
        raise conflict(
            f"Destination {row['destination_id']} still has {len(used)} subscription(s); delete them first.",
            subscriptions=[{"subscription_id": item["subscription_id"], "notification_type": item["notification_type"]} for item in used],
        )
    tk.delete("notification_destinations", {"destination_id": row["destination_id"]})
    return {"deleted": True, "destination": _row(tk, "notification_destinations", row)}


def _subscription(tk, notification_type: Any, subscription_id: Any) -> dict[str, Any]:
    kind = _kind(notification_type, "notification_type")
    key = _text(subscription_id, "subscription_id") or ""
    row = tk.get("notification_subscriptions", key)
    if row is None or row["notification_type"] != kind:
        raise not_found("Subscription", key, notification_type=kind)
    return row


def create_subscription(tk, notification_type, subscription_request):
    kind = _kind(notification_type, "notification_type")
    request = _obj(subscription_request, "subscription_request")
    unknown = sorted(set(request) - {"payload_version", "destination_id", "processing_directive"})
    if unknown:
        raise validation_error(f"subscription_request has unknown part(s): {', '.join(unknown)}.", field="subscription_request", unknown=unknown)
    destination = _destination(tk, request.get("destination_id"), "subscription_request.destination_id")
    version = _text(request.get("payload_version"), "subscription_request.payload_version", required=False, limit=20) or "1.0"
    directive = _obj(request.get("processing_directive"), "subscription_request.processing_directive", required=False) or None
    existing = tk.first("notification_subscriptions", {"notification_type": kind, "destination_id": destination["destination_id"], "payload_version": version})
    if existing is not None:
        raise conflict(f"Subscription {existing['subscription_id']} already delivers {kind} (payload version {version}) to this destination.", subscription_id=existing["subscription_id"])
    row = _insert(
    tk,
        "notification_subscriptions",
        {"subscription_id": _code(tk, "notification_subscriptions", "subscription_id", "SUB_", 6), "notification_type": kind, "payload_version": version, "destination_id": destination["destination_id"], "processing_directive": directive},
    )
    return {"subscription": _row(tk, "notification_subscriptions", row), "note": "The subscription is recorded. " + NOT_SENT}


def get_subscription(tk, notification_type):
    kind = _kind(notification_type, "notification_type")
    rows = tk.find("notification_subscriptions", {"notification_type": kind}, order="payload_version DESC, created_at DESC, subscription_id")
    if not rows:
        raise not_found("Subscription for notification type", kind)
    return {
        "subscription": _row(tk, "notification_subscriptions", rows[0]),
        "subscription_count": len(rows),
        "other_subscription_ids": [row["subscription_id"] for row in rows[1:]],
        "note": "The subscription with the latest payload version, and among those the newest one, is returned." if len(rows) > 1 else None,
    }


def get_subscription_by_id(tk, notification_type, subscription_id):
    return {"subscription": _row(tk, "notification_subscriptions", _subscription(tk, notification_type, subscription_id))}


def delete_subscription_by_id(tk, notification_type, subscription_id):
    row = _subscription(tk, notification_type, subscription_id)
    tk.delete("notification_subscriptions", {"subscription_id": row["subscription_id"]})
    return {"deleted": True, "subscription": _row(tk, "notification_subscriptions", row)}


# ======================================================================================================
# Feeds
# ======================================================================================================
def _pack(state: dict[str, Any]) -> str:
    """A continuation token that carries the filters of the list with it."""
    return base64.urlsafe_b64encode(json.dumps(state, sort_keys=True).encode()).decode().rstrip("=")


def _unpack(token: Any, field: str) -> dict[str, Any]:
    try:
        text = str(token).strip()
        state = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)).decode())
        if not isinstance(state, dict) or not isinstance(state.get("offset"), int) or state["offset"] < 0:
            raise ValueError
        return state
    except Exception:  # noqa: BLE001 - anything unreadable is simply not a token of this tool
        raise validation_error(f"{field} must be a token returned by an earlier call of this tool.", field=field) from None


def _feed(tk, feed_id: Any) -> dict[str, Any]:
    return tk.require("feeds", _text(feed_id, "feedId"), label="Feed")


def _feed_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _row(tk, "feeds", row, drop=("created_at", "updated_at")) or {}


def create_feed_document(tk, contentType):  # noqa: N803 - published parameter name
    content_type = _text(contentType, "contentType", limit=200) or ""
    if not re.fullmatch(r"[\w.+-]+/[\w.+-]+(\s*;\s*[\w-]+=[\w.-]+)*", content_type):
        raise validation_error("contentType must be a media type such as text/xml; charset=UTF-8 or application/json.", field="contentType", value=contentType)
    row = _insert(tk, "feed_documents", {"feed_document_id": _code(tk, "feed_documents", "feed_document_id", "FEEDDOC_", 6), "content_type": content_type, "document_type": "INPUT", "created_at": _now(tk)})
    return {
        "feed_document": _row(tk, "feed_documents", row),
        "expires_at": _later(tk, days=2),
        "note": "The feed document is recorded and can be passed to create_feed for two days. There is no upload URL: nothing can be uploaded from this environment, so the document stays empty.",
    }


def create_feed(tk, feedType, marketplaceIds, inputFeedDocumentId, feedOptions=None):  # noqa: N803 - published parameter names
    kind = _kind(feedType, "feedType")
    marketplaces = _marketplaces(tk, marketplaceIds, "marketplaceIds", maximum=25)
    document_id = _text(inputFeedDocumentId, "inputFeedDocumentId") or ""
    document = tk.get("feed_documents", document_id)
    if document is None:
        raise not_found("Feed document", document_id, field="inputFeedDocumentId")
    if document["document_type"] != "INPUT":
        raise validation_error(f"Feed document {document_id} is a {document['document_type']} document; a feed needs an INPUT document made with create_feed_document.", field="inputFeedDocumentId")
    made = _stored(document["created_at"])
    if made is None or tk.ctx.now() - made > timedelta(days=2):
        raise validation_error(f"Feed document {document_id} has expired: it was created on {document['created_at']} and a feed document can be used for two days. Create a new one.", field="inputFeedDocumentId", created_at=document["created_at"])
    used = tk.first("feeds", {"input_feed_document_id": document_id})
    if used is not None:
        raise conflict(f"Feed document {document_id} was already used for feed {used['feed_id']}.", feed_id=used["feed_id"])
    options = _obj(feedOptions, "feedOptions", required=False) or None
    row = _insert(tk, "feeds", {"feed_id": _code(tk, "feeds", "feed_id", "FEED_", 6), "feed_type": kind, "marketplace_ids": marketplaces, "input_feed_document_id": document_id, "feed_options": options, "processing_status": "IN_QUEUE", "created_time": _now(tk)})
    return {"feed": _feed_out(tk, row), "note": "The feed is recorded and waits IN_QUEUE. Nothing processes feeds in this environment and its document is empty, so it changes no listing, price or order; it can be cancelled with cancel_feed."}


def get_feeds(tk, feedTypes=None, marketplaceIds=None, pageSize=None, processingStatuses=None, createdSince=None, createdUntil=None, nextToken=None):  # noqa: N803 - published parameter names
    if nextToken not in (None, ""):
        if any(value is not None for value in (feedTypes, marketplaceIds, pageSize, processingStatuses, createdSince, createdUntil)):
            raise validation_error("nextToken must be the only argument: it already carries the filters of the list it continues.", field="nextToken")
        state = _unpack(nextToken, "nextToken")
    else:
        start, end = _created_window(tk, createdSince, createdUntil, "createdSince", "createdUntil")
        state = {
            "offset": 0,
            "types": _kinds(feedTypes, "feedTypes"),
            "marketplaces": _marketplaces(tk, marketplaceIds, "marketplaceIds", maximum=10) if marketplaceIds is not None else None,
            "statuses": _statuses(processingStatuses, "processingStatuses"),
            "since": start,
            "until": end,
            "size": 10 if pageSize in (None, 0) else _whole(pageSize, "pageSize", minimum=1, maximum=100),
        }
    rows = tk.db.query("SELECT * FROM feeds WHERE created_time >= :start AND created_time <= :end ORDER BY created_time DESC, feed_id", {"start": state.get("since") or "", "end": state.get("until") or "9999"})
    found = [row for row in rows if (state.get("types") is None or _bare(row["feed_type"]) in state["types"]) and (state.get("statuses") is None or row["processing_status"] in state["statuses"]) and _matches_marketplaces(row, state.get("marketplaces"))]
    offset, size = state["offset"], int(state.get("size") or 10)
    following = _pack({**state, "offset": offset + size}) if offset + size < len(found) else None
    return {"feeds": [_feed_out(tk, row) for row in found[offset : offset + size]], "pagination": {"nextToken": following, "count": len(found[offset : offset + size]), "total": len(found)}, "createdSince": state.get("since"), "createdUntil": state.get("until")}


def get_feed(tk, feedId):  # noqa: N803 - published parameter name
    row = _feed(tk, feedId)
    feed = _feed_out(tk, row)
    feed["result_count"] = tk.count("feed_results", {"feed_id": row["feed_id"]})
    return {"feed": feed}


def cancel_feed(tk, feedId):  # noqa: N803 - published parameter name
    row = _feed(tk, feedId)
    if row["processing_status"] != "IN_QUEUE":
        raise invalid_transition(f"Only a feed that is IN_QUEUE can be cancelled; this one is {row['processing_status']}.", processing_status=row["processing_status"])
    return {"feed": _feed_out(tk, _update(tk, "feeds", row["feed_id"], {"processing_status": "CANCELLED"}))}


def get_feed_document(tk, feedDocumentId):  # noqa: N803 - published parameter name
    document_id = _text(feedDocumentId, "feedDocumentId") or ""
    row = tk.get("feed_documents", document_id)
    as_input = tk.first("feeds", {"input_feed_document_id": document_id})
    as_result = tk.first("feeds", {"result_feed_document_id": document_id})
    if row is None and as_input is None and as_result is None:
        raise not_found("Feed document", document_id)
    feed = as_result or as_input
    document = _row(tk, "feed_documents", row) if row else {"feed_document_id": document_id, "url": None, "encryption_details": None, "compression_algorithm": None, "content": None, "content_type": None, "document_type": "RESULT" if as_result else "INPUT"}
    document["feed_id"] = feed["feed_id"] if feed else None
    if as_result is not None:
        results = _rows(tk, "feed_results", tk.find("feed_results", {"feed_id": as_result["feed_id"]}, order="id"), drop=("feed_id",))
        counts: dict[str, int] = {}
        for result in results:
            counts[result["result_code"]] = counts.get(result["result_code"], 0) + 1
        document["content"] = {"feed_id": as_result["feed_id"], "processing_status": as_result["processing_status"], "messages_by_result_code": counts, "results": results}
        note = "The content is the feed's processing report, put together from the stored processing results of the feed. " + NO_FILE
    else:
        document["content"] = None
        note = "The exported data holds no content for this document, and nothing can be uploaded or fetched from this environment: only the document's details are available."
    return {"feed_document": document, "note": note}


# ======================================================================================================
# Seller account
# ======================================================================================================
def _participations(tk) -> list[dict[str, Any]]:
    found = []
    for row in tk.find("marketplace_participations", {"seller_id": _me(tk)}, order="marketplace_id, id"):
        marketplace = tk.get("marketplaces", row["marketplace_id"]) or {}
        found.append(
            {
                "marketplace": {key: marketplace.get(key) for key in ("marketplace_id", "name", "country_code", "default_currency_code", "default_language_code", "domain_name")},
                "participation": {"is_participating": _flag(row["is_participating"]), "has_suspended_listings": _flag(row["has_suspended_listings"])},
                "wallet_account_id": row["account_id"],
            }
        )
    return found


def get_account(tk):
    seller = tk.require("sellers", _me(tk), label="Seller")
    business = tk.first("businesses", {"seller_id": seller["seller_id"]}, order="id")
    contacts = tk.find("business_contacts", {"seller_id": seller["seller_id"]}, order="is_primary DESC, id")
    primary = next((contact for contact in contacts if _flag(contact["is_primary"])), None)
    return {
        "account": {
            **(_row(tk, "sellers", seller) or {}),
            "business": _row(tk, "businesses", business, drop=("id", "seller_id")),
            "primary_contact": _row(tk, "business_contacts", primary, drop=("id", "seller_id")),
            "other_contacts": _rows(tk, "business_contacts", [contact for contact in contacts if contact is not primary], drop=("id", "seller_id")),
            "marketplace_participations": _participations(tk),
        },
        "note": "The company's tax identification number is kept out of tool results.",
    }


def get_marketplace_participations(tk):
    found = _participations(tk)
    return {"marketplace_participations": found, "total": len(found)}


# ======================================================================================================
# Seller Wallet
# ======================================================================================================
_ACCOUNT_FORMATS = ("IBAN", "BBAN")
_OWNERSHIP = ("THIRD_PARTY", "SELF", "GOVERNMENT")
_BANK_NUMBER_FORMATS = ("BIC", "BASIC")
_HOLDER_STATUSES = ("ACTIVE", "INACTIVE", "UNDER_REVIEW", "VERIFICATION_FAILED")
_FEE_TYPES = ("MISCELLANEOUS_FEE", "TAX", "TRANSACTION_FEE")
_FREQUENCIES = ("DAILY", "WEEKLY", "BIWEEKLY", "MONTHLY")
_WALLET_NOTE = "No bank is contacted and no money moves outside this environment; the transfer exists only as these records."


def _masked(value: Any, keep: int = 4) -> str | None:
    """The last characters of a bank identifier, the rest starred - the way the data itself stores account numbers."""
    text = re.sub(r"\s+", "", str(value or ""))
    return ("****" + text[-keep:]) if text else None


def _general_wallet(tk) -> str:
    """The id under which the exported history names the seller's wallet without a currency."""
    return f"{_me(tk)}_WALLET"


def _associated(tk, account_id: str) -> list[str]:
    rows = tk.find("marketplace_participations", {"seller_id": _me(tk), "account_id": account_id}, order="marketplace_id")
    return [row["marketplace_id"] for row in rows]


def _wallet_out(tk, row: dict[str, Any], *, routing: bool = False) -> dict[str, Any]:
    shown = _row(tk, "seller_wallet_accounts", row, drop=("id",)) or {}
    shown = {name: _money(value) if isinstance(value, float) else value for name, value in shown.items()}
    shown["marketplace_ids"] = _associated(tk, row["account_id"])
    if routing:
        shown["routing_number"] = row["routing_number"]
    return shown


def _wallet(tk, account_id: Any, marketplace: dict[str, Any] | None, field: str = "account_id") -> dict[str, Any]:
    """One of the acting seller's wallet accounts; with a marketplace, the account must be the one used there."""
    text = _text(account_id, field) or ""
    row = tk.first("seller_wallet_accounts", {"seller_id": _me(tk), "account_id": text})
    if row is None:
        raise not_found("Wallet account", text, field=field)
    if marketplace is not None:
        linked = _associated(tk, text)
        if marketplace["marketplace_id"] not in linked:
            where = f"it is used in: {', '.join(linked)}" if linked else "it is used in no marketplace"
            raise not_found("Wallet account", text, field=field, marketplace_id=marketplace["marketplace_id"], marketplace_ids=linked, hint=f"The account is not associated with marketplace {marketplace['marketplace_id']}; {where}.")
    return row


def _history_account(tk, account_id: Any) -> str:
    """An account id whose history the seller may read: a wallet account of theirs or their general wallet id."""
    text = _text(account_id, "account_id") or ""
    if text != _general_wallet(tk):
        _wallet(tk, text, None)
    return text


def _other_accounts(tk, table: str, account_id: str) -> list[dict[str, Any]]:
    rows = tk.db.query(f"SELECT source_account_id AS account_id, COUNT(*) AS records FROM {table} WHERE seller_id = :me AND source_account_id <> :id GROUP BY 1 ORDER BY 1", {"me": _me(tk), "id": account_id})
    return rows


def list_accounts(tk, marketplace_id):
    marketplace = _participation(tk, marketplace_id)
    rows = tk.find("seller_wallet_accounts", {"seller_id": _me(tk)}, order="account_id")
    accounts = [_wallet_out(tk, row) for row in rows]
    for account in accounts:
        account["associated_with_marketplace"] = marketplace["marketplace_id"] in account["marketplace_ids"]
    return {"accounts": accounts, "total": len(accounts), "marketplace_id": marketplace["marketplace_id"], "note": "All wallet accounts of the seller are listed; associated_with_marketplace tells which one is used in the marketplace asked for. Routing numbers are shown by get_seller_wallet only."}


def get_seller_wallet(tk, account_id, marketplace_id):
    marketplace = _participation(tk, marketplace_id)
    return {"account": _wallet_out(tk, _wallet(tk, account_id, marketplace), routing=True)}


def list_account_balances(tk, account_id, marketplace_id):
    marketplace = _participation(tk, marketplace_id)
    row = _wallet(tk, account_id, marketplace)
    currency = row["currency_code"]
    balances = [
        {"balance_type": "AVAILABLE", "balance_currency": currency, "balance_amount": _money(row["available_balance"])},
        {"balance_type": "LOCKED_IN", "balance_currency": currency, "balance_amount": _money(row["pending_balance"])},
        {"balance_type": "TOTAL", "balance_currency": currency, "balance_amount": _money(row["balance"])},
    ]
    return {"account_id": row["account_id"], "account_status": row["account_status"], "balances": balances, "last_update_date": row["updated_at"]}


def _rate(tk, source: str, destination: str, marketplace_id: str) -> dict[str, Any]:
    """The exchange rate for a pair: the active rate of the marketplace, else the most recently updated active one."""
    if source == destination:
        return {"fx_rate_id": "FX_NONE", "base_rate": 1.0, "effective_fx_rate": 1.0, "rate_direction": "BUY", "rate_marketplace_id": None, "last_updated": None}
    rows = tk.db.query(
        "SELECT * FROM currency_exchange_rates WHERE from_currency = :source AND to_currency = :destination AND LOWER(is_active) = 'true' "
        "ORDER BY CASE WHEN marketplace_id = :mp THEN 0 ELSE 1 END, CASE WHEN rate_direction = 'BUY' THEN 0 ELSE 1 END, last_updated DESC, id LIMIT 1",
        {"source": source, "destination": destination, "mp": marketplace_id},
    )
    if not rows:
        pairs = tk.db.query("SELECT DISTINCT from_currency || '>' || to_currency AS pair FROM currency_exchange_rates WHERE LOWER(is_active) = 'true' ORDER BY 1")
        raise not_found("Exchange rate", f"{source}>{destination}", available_pairs=[row["pair"] for row in pairs], hint="The data holds no active exchange rate for this pair of currencies.")
    row = rows[0]
    return {"fx_rate_id": f"FX_{row['id']}", "base_rate": row["base_rate"], "effective_fx_rate": row["effective_rate"], "rate_direction": row["rate_direction"], "rate_marketplace_id": row["marketplace_id"], "last_updated": row["last_updated"]}


def get_transfer_preview(tk, source_country_code, source_currency_code, destination_country_code, destination_currency_code, base_amount, marketplace_id):
    marketplace = _participation(tk, marketplace_id)
    source_country, destination_country = _country(source_country_code, "source_country_code"), _country(destination_country_code, "destination_country_code")
    source, destination = _currency(source_currency_code, "source_currency_code"), _currency(destination_currency_code, "destination_currency_code")
    amount = _money(_amount(base_amount, "base_amount", positive=True))
    rate = _rate(tk, source, destination, marketplace["marketplace_id"])
    where = "No conversion is needed: both accounts use the same currency." if source == destination else (
        f"The rate is the active {source}>{destination} rate of marketplace {rate['rate_marketplace_id']}" + ("." if rate["rate_marketplace_id"] == marketplace["marketplace_id"] else f", the most recently updated one, because marketplace {marketplace['marketplace_id']} has no active rate for this pair.")
    )
    return {
        "transfer_preview": {
            "source": {"country_code": source_country, "currency_code": source},
            "destination": {"country_code": destination_country, "currency_code": destination},
            "base_amount": {"currency_code": source, "currency_amount": amount},
            "fx_rate_details": {key: rate[key] for key in ("fx_rate_id", "base_rate", "effective_fx_rate", "rate_direction")},
            "transfer_amount": {"currency_code": destination, "currency_amount": _money(amount * float(rate["effective_fx_rate"]))},
            "fees": [],
        },
        "rate_marketplace_id": rate["rate_marketplace_id"],
        "rate_last_updated": rate["last_updated"],
        "note": where + " The data holds no tariff of wallet fees (wallet_fees records fees of past transactions), so the preview carries no fees. A preview records nothing.",
    }


def _transaction_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _row(tk, "wallet_transactions", row, drop=("id",)) or {}


def list_account_transactions(tk, account_id, marketplace_id, next_page_token=None):
    marketplace = _participation(tk, marketplace_id)
    account = _history_account(tk, account_id)
    rows = tk.db.query(
        "SELECT * FROM wallet_transactions WHERE seller_id = :me AND (source_account_id = :id OR destination_account_id = :id) ORDER BY transaction_request_date DESC, transaction_id",
        {"me": _me(tk), "id": account},
    )
    result = _tokened([_transaction_out(tk, row) for row in rows], next_page_token, None, "transactions", token_name="next_page_token", default=25)
    return {**result, "account_id": account, "marketplace_id": marketplace["marketplace_id"], "other_account_ids_with_transactions": _other_accounts(tk, "wallet_transactions", account), "note": "Transactions are not narrowed by marketplace: the marketplace only has to be one the seller participates in."}


def _instrument(given: Any, field: str) -> dict[str, Any]:
    """The checked destination of a transfer. The full account number is only compared with its tail and then dropped."""
    instrument = _obj(given, field)
    bank = _obj(instrument.get("bank_account"), f"{field}.bank_account")
    tail = _text(bank.get("bank_account_number_tail"), f"{field}.bank_account.bank_account_number_tail", limit=10) or ""
    number = re.sub(r"\s+", "", _text(instrument.get("bank_account_number"), f"{field}.bank_account_number", limit=64) or "")
    if not number.endswith(tail):
        raise validation_error("bank_account_number_tail is not the end of bank_account_number.", field=f"{field}.bank_account.bank_account_number_tail")
    holder = _text(instrument.get("account_holder_name"), f"{field}.account_holder_name", limit=200)
    status = bank.get("bank_account_holder_status")
    return {
        "account_id": _text(bank.get("account_id"), f"{field}.bank_account.account_id", required=False, limit=100),
        "holder": holder,
        "bank_holder": _text(bank.get("account_holder_name"), f"{field}.bank_account.account_holder_name", required=False, limit=200) or holder,
        "format": _one_of(bank.get("bank_account_number_format"), _ACCOUNT_FORMATS, f"{field}.bank_account.bank_account_number_format"),
        "bank_name": _text(bank.get("bank_name"), f"{field}.bank_account.bank_name", required=False, limit=200),
        "ownership": _one_of(bank.get("bank_account_ownership_type"), _OWNERSHIP, f"{field}.bank_account.bank_account_ownership_type"),
        "routing_number": _text(bank.get("routing_number"), f"{field}.bank_account.routing_number", limit=40),
        "bank_number_format": _one_of(bank.get("bank_number_format"), _BANK_NUMBER_FORMATS, f"{field}.bank_account.bank_number_format"),
        "country": _country(bank.get("account_country_code"), f"{field}.bank_account.account_country_code"),
        "currency": _currency(bank.get("account_currency"), f"{field}.bank_account.account_currency"),
        "tail": tail,
        "masked_number": _masked(number),
        "holder_status": _one_of(status, _HOLDER_STATUSES, f"{field}.bank_account.bank_account_holder_status") if status is not None else "ACTIVE",
    }


def _source_wallet(tk, account_id: Any, marketplace: dict[str, Any], currency: Any, field: str) -> dict[str, Any]:
    account = _wallet(tk, account_id, marketplace, "source_account_id")
    if account["account_status"] != "ACTIVE":
        raise invalid_transition(f"Wallet account {account['account_id']} is {account['account_status']}; only an ACTIVE account can send money.", account_status=account["account_status"])
    if _currency(currency, field) != account["currency_code"]:
        raise validation_error(f"{field} must be the currency of the source account, {account['currency_code']}.", field=field, expected=account["currency_code"])
    return account


def _close(first: Any, second: Any, tolerance: float) -> bool:
    return abs(float(first) - float(second)) <= tolerance


def create_transaction(tk, marketplace_id, source_account_id, destination_transaction_instrument, destination_account_holder_address, source_amount, request_time, transfer_rate_details, dest_account_digital_signature, amount_digital_signature, destination_account_id, transaction_description=None, customer_payment_reference=None):
    marketplace = _participation(tk, marketplace_id)
    amount_part = _obj(source_amount, "source_amount")
    account = _source_wallet(tk, source_account_id, marketplace, amount_part.get("currency_code"), "source_amount.currency_code")
    amount = _money(_amount(amount_part.get("currency_amount"), "source_amount.currency_amount", positive=True))
    target = _instrument(destination_transaction_instrument, "destination_transaction_instrument")
    if target["holder_status"] != "ACTIVE":
        raise validation_error(f"The destination account holder is {target['holder_status']}; money can only be sent to an ACTIVE account holder.", field="destination_transaction_instrument.bank_account.bank_account_holder_status")
    _address(destination_account_holder_address, "destination_account_holder_address", ("address_line1", "city", "postal_code", "country_code"), ("address_line2", "state", "country"))
    destination_id = _text(destination_account_id, "destination_account_id", limit=100)
    for name, value in (("dest_account_digital_signature", dest_account_digital_signature), ("amount_digital_signature", amount_digital_signature)):
        _text(value, name, limit=4000)
    requested = _moment(request_time, "request_time")
    if requested > tk.ctx.now():
        raise validation_error("request_time must not be in the future.", field="request_time")
    description = _text(transaction_description, "transaction_description", required=False, limit=500)
    reference = _text(customer_payment_reference, "customer_payment_reference", required=False, limit=140)

    details = _obj(transfer_rate_details, "transfer_rate_details")
    base = _obj(details.get("base_amount"), "transfer_rate_details.base_amount")
    if _currency(base.get("currency_code"), "transfer_rate_details.base_amount.currency_code") != account["currency_code"] or not _close(_amount(base.get("currency_amount"), "transfer_rate_details.base_amount.currency_amount"), amount, 0.005):
        raise validation_error("transfer_rate_details.base_amount must equal source_amount (same currency and amount).", field="transfer_rate_details.base_amount")
    quoted = _obj(details.get("fx_rate_details"), "transfer_rate_details.fx_rate_details")
    rate = _rate(tk, account["currency_code"], target["currency"], marketplace["marketplace_id"])
    direction = _one_of(quoted.get("rate_direction"), ("BUY", "SELL"), "transfer_rate_details.fx_rate_details.rate_direction")
    if (
        str(quoted.get("fx_rate_id") or "").strip() != rate["fx_rate_id"]
        or not _close(_amount(quoted.get("base_rate"), "transfer_rate_details.fx_rate_details.base_rate"), rate["base_rate"], 1e-6)
        or not _close(_amount(quoted.get("effective_fx_rate"), "transfer_rate_details.fx_rate_details.effective_fx_rate"), rate["effective_fx_rate"], 1e-6)
        or direction != rate["rate_direction"]
    ):
        raise validation_error(
            f"transfer_rate_details.fx_rate_details is not the current rate for {account['currency_code']}>{target['currency']}; take it from get_transfer_preview.",
            field="transfer_rate_details.fx_rate_details", current={key: rate[key] for key in ("fx_rate_id", "base_rate", "effective_fx_rate", "rate_direction")},
        )  # fmt: skip
    transfer = _obj(details.get("transfer_amount"), "transfer_rate_details.transfer_amount")
    expected = _money(amount * float(rate["effective_fx_rate"]))
    if _currency(transfer.get("currency_code"), "transfer_rate_details.transfer_amount.currency_code") != target["currency"] or not _close(_amount(transfer.get("currency_amount"), "transfer_rate_details.transfer_amount.currency_amount"), expected, 0.011):
        raise validation_error(f"transfer_rate_details.transfer_amount must be {expected} {target['currency']}: the source amount at the effective rate, in the currency of the destination account.", field="transfer_rate_details.transfer_amount", expected={"currency_code": target["currency"], "currency_amount": expected})
    fees, fee_total = [], 0.0
    for index, fee in enumerate(_items(details.get("fees"), "transfer_rate_details.fees", minimum=0, maximum=20)):
        where = f"transfer_rate_details.fees[{index}]"
        fee = _obj(fee, where)
        fee_amount = _obj(fee.get("fee_amount"), f"{where}.fee_amount")
        if _currency(fee_amount.get("currency_code"), f"{where}.fee_amount.currency_code") != target["currency"]:
            raise validation_error(f"{where}.fee_amount must be in the currency of the transfer amount, {target['currency']}.", field=f"{where}.fee_amount.currency_code")
        value = _money(_amount(fee_amount.get("currency_amount"), f"{where}.fee_amount.currency_amount"))
        fee_total += value
        fees.append({"fee_id": _text(fee.get("fee_id"), f"{where}.fee_id", limit=100), "fee_type": _one_of(fee.get("fee_type"), _FEE_TYPES, f"{where}.fee_type"), "fee_rate_value": _text(fee.get("fee_rate_value"), f"{where}.fee_rate_value", limit=40), "fee_amount": value})
    final = _money(expected - fee_total)
    if final <= 0:
        raise validation_error("The fees are as high as the transfer amount or higher; nothing would arrive.", field="transfer_rate_details.fees")
    available = float(account["available_balance"] or 0)
    if amount > available + 1e-9:
        raise limit_exceeded(f"The available balance of {account['account_id']} is {_money(available)} {account['currency_code']}; {amount} cannot be sent.", available_balance=_money(available), requested=amount)

    seller = tk.require("sellers", _me(tk), label="Seller")
    now = _now(tk)
    row = _insert(
    tk,
        "wallet_transactions",
        {
            "transaction_id": _code(tk, "wallet_transactions", "transaction_id", "TXN_WLT_", 6),
            "marketplace_id": marketplace["marketplace_id"], "seller_id": seller["seller_id"], "transaction_type": "DEBIT", "transaction_status": "PENDING",
            "transaction_description": " | ".join(part for part in (description, f"payment reference: {reference}" if reference else None) if part) or None,
            "source_account_id": account["account_id"], "source_account_holder_name": account["account_holder_name"], "source_bank_name": account["bank_name"],
            "source_bank_account_format": account["bank_account_number_format"], "source_bank_account_number_tail": account["bank_account_number_tail"],
            "source_bank_account_country_code": account["account_country_code"], "source_bank_currency": account["currency_code"],
            "destination_account_id": destination_id, "destination_account_holder_name": target["holder"], "destination_bank_name": target["bank_name"],
            "destination_bank_account_format": target["format"], "destination_bank_account_number_tail": target["tail"],
            "destination_account_country_code": target["country"], "destination_account_currency": target["currency"],
            "source_currency_code": account["currency_code"], "source_currency_amount": amount,
            "base_amount_currency_code": account["currency_code"], "base_amount_currency_amount": amount,
            "fx_rate_id": rate["fx_rate_id"], "base_rate": rate["base_rate"], "effective_fx_rate": rate["effective_fx_rate"], "rate_direction": rate["rate_direction"],
            "transfer_amount_currency_code": target["currency"], "transfer_amount_currency_amount": expected,
            "final_amount_currency_code": target["currency"], "final_amount_currency_amount": final,
            "fees": fees, "transaction_request_date": now, "last_update_date": now, "request_time": _stamp(requested),
            "requester_name": seller["seller_name"], "transaction_requester_source": "SELLER",
        },
    )  # fmt: skip
    updated = _update(tk, "seller_wallet_accounts", account["id"], {"available_balance": _money(available - amount), "pending_balance": _money(float(account["pending_balance"] or 0) + amount)})
    return {
        "transaction": _transaction_out(tk, row),
        "source_account": {"account_id": updated["account_id"], "currency_code": updated["currency_code"], "available_balance": updated["available_balance"], "pending_balance": updated["pending_balance"], "balance": updated["balance"]},
        "note": "The transaction is recorded as PENDING and its amount is moved from the available to the pending balance of the source account. " + _WALLET_NOTE + " The signatures, the address and the full account number are checked for presence only and are not kept; no screening takes place, and the data gives no completion date.",
    }


def get_transaction(tk, transaction_id):
    text = _text(transaction_id, "transaction_id") or ""
    row = tk.first("wallet_transactions", {"seller_id": _me(tk), "transaction_id": text})
    if row is None:
        raise not_found("Wallet transaction", text)
    return {"transaction": _transaction_out(tk, row)}


def _wallet_schedule(tk, transfer_schedule_id: Any) -> dict[str, Any]:
    text = _text(transfer_schedule_id, "transfer_schedule_id") or ""
    row = tk.first("transfer_schedules", {"seller_id": _me(tk), "transfer_schedule_id": text})
    if row is None:
        raise not_found("Transfer schedule", text)
    return row


def _wallet_schedule_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _row(tk, "transfer_schedules", row, drop=("id",)) or {}
    shown["routing_number_masked"] = _masked(row["routing_number"])
    shown["failures"] = _rows(tk, "transfer_schedule_failures", tk.find("transfer_schedule_failures", {"transfer_schedule_id": row["transfer_schedule_id"]}, order="transfer_schedule_failure_date, id"), drop=("transfer_schedule_id",))
    return shown


def _schedule_timing(information: Any, field: str, current: dict[str, Any] | None) -> dict[str, Any]:
    """Checked timing columns of a transfer schedule; with ``current`` only what was passed changes."""
    given = _obj(information, field)
    values: dict[str, Any] = {}
    for name in ("schedule_start_date", "schedule_end_date"):
        if given.get(name) not in (None, ""):
            values[name] = _when(given[name], f"{field}.{name}")
    expression = _obj(given.get("schedule_expression"), f"{field}.schedule_expression", required=current is None)
    if expression.get("schedule_expression_type") is not None or current is None:
        values["schedule_expression_type"] = _one_of(expression.get("schedule_expression_type"), ("RECURRING", "ONE_TIME"), f"{field}.schedule_expression.schedule_expression_type")
    if expression.get("recurring_frequency") is not None:
        values["recurring_frequency"] = _one_of(expression["recurring_frequency"], _FREQUENCIES, f"{field}.schedule_expression.recurring_frequency")
    if expression.get("schedule_type") is not None or current is None:
        values["schedule_type"] = _one_of(expression.get("schedule_type") or "TIME_BASED", ("TIME_BASED",), f"{field}.schedule_expression.schedule_type")
    merged = {**(current or {}), **values}
    if merged.get("schedule_expression_type") == "ONE_TIME":
        if "recurring_frequency" in values:
            raise validation_error("recurring_frequency belongs to RECURRING schedules only.", field=f"{field}.schedule_expression.recurring_frequency")
        if merged.get("recurring_frequency") is not None:
            values["recurring_frequency"] = None
    elif not merged.get("recurring_frequency"):
        raise validation_error("A RECURRING schedule needs a recurring_frequency (DAILY, WEEKLY, BIWEEKLY or MONTHLY).", field=f"{field}.schedule_expression.recurring_frequency")
    if merged.get("schedule_start_date") and merged.get("schedule_end_date") and str(merged["schedule_end_date"]) <= str(merged["schedule_start_date"]):
        raise validation_error("schedule_end_date must be after schedule_start_date.", field=f"{field}.schedule_end_date")
    return values


def _payment_preference(preference: Any, field: str) -> dict[str, Any]:
    given = _obj(preference, field)
    kind = _one_of(given.get("payment_preference_payment_type"), ("PERCENTAGE", "AMOUNT"), f"{field}.payment_preference_payment_type")
    value = _amount(given.get("value"), f"{field}.value", positive=True)
    if kind == "PERCENTAGE" and value > 100:
        raise validation_error("A percentage must be greater than 0 and at most 100.", field=f"{field}.value", value=value)
    return {"payment_preference_payment_type": kind, "payment_preference_value": round(value, 2)}


def list_transfer_schedules(tk, account_id, marketplace_id, next_page_token=None):
    marketplace = _participation(tk, marketplace_id)
    account = _history_account(tk, account_id)
    rows = tk.find("transfer_schedules", {"seller_id": _me(tk), "source_account_id": account}, order="schedule_start_date DESC, transfer_schedule_id")
    result = _tokened([_wallet_schedule_out(tk, row) for row in rows], next_page_token, None, "transfer_schedules", token_name="next_page_token", default=25)
    return {**result, "account_id": account, "marketplace_id": marketplace["marketplace_id"], "other_account_ids_with_schedules": _other_accounts(tk, "transfer_schedules", account), "note": "Schedules are not narrowed by marketplace: the marketplace only has to be one the seller participates in."}


def create_transfer_schedule(tk, marketplace_id, source_account_id, source_currency_code, destination_account_id, destination_transaction_instrument, transaction_type, transfer_schedule_information, payment_preference, transfer_schedule_status=None):
    marketplace = _participation(tk, marketplace_id)
    account = _source_wallet(tk, source_account_id, marketplace, source_currency_code, "source_currency_code")
    destination_id = _text(destination_account_id, "destination_account_id", limit=100)
    target = _instrument(destination_transaction_instrument, "destination_transaction_instrument")
    kind = _one_of(transaction_type, ("CREDIT", "DEBIT"), "transaction_type")
    timing = _schedule_timing(transfer_schedule_information, "transfer_schedule_information", None)
    preference = _payment_preference(payment_preference, "payment_preference")
    status = _one_of(transfer_schedule_status or "ENABLED", ("ENABLED", "DISABLED"), "transfer_schedule_status")
    row = _insert(
    tk,
        "transfer_schedules",
        {
            "transfer_schedule_id": _code(tk, "transfer_schedules", "transfer_schedule_id", "SCHED_", 9),
            "marketplace_id": marketplace["marketplace_id"], "seller_id": _me(tk), "transaction_type": kind, "transfer_schedule_status": status,
            "source_account_id": account["account_id"], "source_currency_code": account["currency_code"], "destination_account_id": destination_id,
            "destination_bank_account_number": target["masked_number"], "destination_account_holder_name": target["holder"], "bank_account_id": target["account_id"],
            "bank_account_holder_name": target["bank_holder"], "bank_account_number_format": target["format"], "bank_name": target["bank_name"],
            "bank_account_ownership_type": target["ownership"], "routing_number": target["routing_number"], "bank_number_format": target["bank_number_format"],
            "account_country_code": target["country"], "account_currency": target["currency"], "bank_account_number_tail": target["tail"],
            "bank_account_holder_status": target["holder_status"], "schedule_start_date": timing.get("schedule_start_date") or _now(tk), "schedule_end_date": timing.get("schedule_end_date"),
            "schedule_expression_type": timing["schedule_expression_type"], "recurring_frequency": timing.get("recurring_frequency"), "schedule_type": timing["schedule_type"], **preference,
        },
    )  # fmt: skip
    return {"transfer_schedule": _wallet_schedule_out(tk, row), "note": "The schedule is recorded. Nothing runs on a timer in this environment, so it creates no transaction. Of the account number only the last four characters are kept."}


def get_transfer_schedule(tk, transfer_schedule_id, marketplace_id):
    _participation(tk, marketplace_id)
    return {"transfer_schedule": _wallet_schedule_out(tk, _wallet_schedule(tk, transfer_schedule_id))}


def update_transfer_schedule(tk, marketplace_id, transfer_schedule_id, transaction_type, transaction_destination_account, transfer_schedule_failures, transaction_source_account=None, transfer_schedule_status=None, transfer_schedule_information=None, payment_preference=None):
    _participation(tk, marketplace_id)
    row = _wallet_schedule(tk, transfer_schedule_id)
    if row["transfer_schedule_status"] == "DELETED":
        raise invalid_transition("A deleted transfer schedule cannot be changed.", transfer_schedule_status="DELETED")
    values: dict[str, Any] = {"transaction_type": _one_of(transaction_type, ("CREDIT", "DEBIT"), "transaction_type")}
    not_stored: list[str] = []

    def account_part(given: Any, field: str) -> dict[str, Any]:
        part = _obj(given, field)
        return {
            "account_id": _text(part.get("account_id"), f"{field}.account_id", required=False, limit=100),
            "holder": _text(part.get("bank_account_holder_name"), f"{field}.bank_account_holder_name", required=False, limit=200),
            "bank_name": _text(part.get("bank_name"), f"{field}.bank_name", limit=200),
            "format": _one_of(part.get("bank_account_number_format"), _ACCOUNT_FORMATS, f"{field}.bank_account_number_format"),
            "tail": _text(part.get("bank_account_number_tail"), f"{field}.bank_account_number_tail", required=False, limit=10),
            "country": _country(part["bank_account_country_code"], f"{field}.bank_account_country_code") if part.get("bank_account_country_code") else None,
            "currency": _currency(part.get("bank_account_currency"), f"{field}.bank_account_currency"),
        }

    target = account_part(transaction_destination_account, "transaction_destination_account")
    values.update({"bank_name": target["bank_name"], "bank_account_number_format": target["format"], "account_currency": target["currency"]})
    for column, key in (("destination_account_id", "account_id"), ("bank_account_number_tail", "tail"), ("account_country_code", "country")):
        if target[key] is not None:
            values[column] = target[key]
    if target["holder"] is not None:
        values.update({"destination_account_holder_name": target["holder"], "bank_account_holder_name": target["holder"]})
    if target["tail"] is not None and target["tail"] != row["bank_account_number_tail"]:
        values["destination_bank_account_number"] = _masked(target["tail"], keep=len(target["tail"]))
    if transaction_source_account is not None:
        source = account_part(transaction_source_account, "transaction_source_account")
        if source["account_id"] is not None and source["account_id"] != row["source_account_id"]:
            values["source_account_id"] = _wallet(tk, source["account_id"], None, "transaction_source_account.account_id")["account_id"]
        values["source_currency_code"] = source["currency"]
        not_stored = ["transaction_source_account." + name for name, key in (("bank_account_holder_name", "holder"), ("bank_name", "bank_name"), ("bank_account_number_format", "format"), ("bank_account_number_tail", "tail"), ("bank_account_country_code", "country")) if source[key] is not None]
    if transfer_schedule_status is not None:
        values["transfer_schedule_status"] = _one_of(transfer_schedule_status, ("ENABLED", "DISABLED", "EXPIRED", "DELETED"), "transfer_schedule_status")
    if transfer_schedule_information is not None:
        values.update(_schedule_timing(transfer_schedule_information, "transfer_schedule_information", row))
    if payment_preference is not None:
        values.update(_payment_preference(payment_preference, "payment_preference"))
    failures = []
    for index, failure in enumerate(_items(transfer_schedule_failures, "transfer_schedule_failures", minimum=0, maximum=50)):
        failure = _obj(failure, f"transfer_schedule_failures[{index}]")
        failures.append({"transfer_schedule_failure_date": _when(failure.get("transfer_schedule_failure_date"), f"transfer_schedule_failures[{index}].transfer_schedule_failure_date"), "transfer_schedule_failure_reason": _text(failure.get("transfer_schedule_failure_reason"), f"transfer_schedule_failures[{index}].transfer_schedule_failure_reason", limit=1000)})
        if failures[-1]["transfer_schedule_failure_date"] is None:
            raise validation_error("Each failure needs a transfer_schedule_failure_date.", field=f"transfer_schedule_failures[{index}].transfer_schedule_failure_date")
    updated = _update(tk, "transfer_schedules", row["id"], values)
    for failure in failures:
        _insert(tk, "transfer_schedule_failures", {"transfer_schedule_id": row["transfer_schedule_id"], **failure})
    return {
        "transfer_schedule": _wallet_schedule_out(tk, updated),
        "failures_recorded": len(failures),
        "not_stored": not_stored,
        "note": "The schedule has no columns for the source account's bank details, so the parts listed under not_stored were checked and not kept." if not_stored else None,
    }


def delete_schedule_transaction(tk, transfer_schedule_id, marketplace_id):
    _participation(tk, marketplace_id)
    row = _wallet_schedule(tk, transfer_schedule_id)
    shown = _wallet_schedule_out(tk, row)
    removed = tk.delete("transfer_schedule_failures", {"transfer_schedule_id": row["transfer_schedule_id"]})
    tk.delete("transfer_schedules", {"id": row["id"]})
    return {"deleted": True, "transfer_schedule": shown, "failures_removed": removed}


# ======================================================================================================
# FBA inbound: shared pieces
# ======================================================================================================
_OPEN_PLANS = ("ACTIVE", "DRAFT", "IN_PROGRESS", "PACKING_CONFIRMED")
_PLAN_FILTER = {"ACTIVE": _OPEN_PLANS, "VOIDED": ("CANCELLED", "VOIDED"), "SHIPPED": ("SHIPPED", "DELIVERED", "CHECKED_IN")}
_SHIPMENT_STATUSES = ("WORKING", "SHIPPED", "RECEIVING", "CANCELLED", "DELETED", "CLOSED", "ERROR", "IN_TRANSIT", "DELIVERED", "CHECKED_IN")
_CLOSED_SHIPMENTS = ("CANCELLED", "DELETED", "CLOSED")
_PREP_TYPES = (
    "ITEM_BLACK_SHRINKWRAP", "ITEM_BLANKSTK", "ITEM_BOXING", "ITEM_BUBBLEWRAP", "ITEM_CAP_SEALING", "ITEM_DEBUNDLE", "ITEM_HANG_GARMENT", "ITEM_LABELING",
    "ITEM_NO_PREP", "ITEM_POLYBAGGING", "ITEM_RMOVHANG", "ITEM_SETCREAT", "ITEM_SETSTK", "ITEM_SIOC", "ITEM_SUFFOSTK", "ITEM_TAPING",
)  # fmt: skip
_PREP_CATEGORIES = ("ADULT", "BABY", "FC_PROVIDED", "FRAGILE", "GRANULAR", "HANGER", "LIQUID", "PERFORATED", "SET", "SHARP", "SMALL", "TEXTILE", "UNKNOWN", "NONE")
_APPOINTMENT_REASONS = (
    "APPOINTMENT_REQUESTED_BY_MISTAKE", "VEHICLE_DELAY", "SLOT_NOT_SUITABLE", "OUTSIDE_CARRIER_BUSINESS_HOURS", "UNFAVOURABLE_EXTERNAL_CONDITIONS",
    "PROCUREMENT_DELAY", "SHIPPING_PLAN_CHANGED", "INCREASED_QUANTITY", "OTHER",
)  # fmt: skip
_ASYNC_NOTE = "At Amazon this operation runs in the background; here it is carried out at once and recorded as an operation with the status SUCCESS."


def _plan(tk, inbound_plan_id: Any, field: str = "inbound_plan_id") -> dict[str, Any]:
    return tk.require("inbound_plans", _text(inbound_plan_id, field), label="Inbound plan")


def _open_plan(tk, inbound_plan_id: Any, field: str = "inbound_plan_id") -> dict[str, Any]:
    plan = _plan(tk, inbound_plan_id, field)
    if plan["status"] not in _OPEN_PLANS:
        raise invalid_transition(f"Inbound plan {plan['inbound_plan_id']} is {plan['status']}; only a plan that is still open ({', '.join(_OPEN_PLANS)}) can be changed.", status=plan["status"])
    return plan


def _inbound_shipment(tk, shipment_id: Any, field: str = "shipment_id") -> dict[str, Any]:
    return tk.require("shipments", _text(shipment_id, field), label="Shipment")


def _plan_shipment(tk, plan: dict[str, Any], shipment_id: Any, field: str = "shipment_id") -> dict[str, Any]:
    shipment = _inbound_shipment(tk, shipment_id, field)
    if shipment["inbound_plan_id"] != plan["inbound_plan_id"]:
        raise not_found("Shipment", shipment["shipment_id"], inbound_plan_id=plan["inbound_plan_id"], hint=f"The shipment belongs to inbound plan {shipment['inbound_plan_id']}, not to {plan['inbound_plan_id']}.")
    return shipment


def _live_shipment(shipment: dict[str, Any], allowed: tuple[str, ...], what: str) -> None:
    if shipment["shipment_status"] not in allowed:
        raise invalid_transition(f"Shipment {shipment['shipment_id']} is {shipment['shipment_status']}; {what} is possible only while it is {' or '.join(allowed)}.", shipment_status=shipment["shipment_status"])


def _operation(tk, name: str, plan_id: Any, shipment_id: Any = None) -> str:
    row = _insert(tk, "inbound_operations", {"operation_id": _uuid(tk, "operation"), "operation": name, "operation_status": "SUCCESS", "inbound_plan_id": plan_id, "shipment_id": shipment_id, "operation_problems": [], "created_at": _now(tk)})
    return row["operation_id"]


def _plan_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _row(tk, "inbound_plans", row) or {}


def _shipment_items(tk, shipment: dict[str, Any]) -> list[dict[str, Any]]:
    """The contents of a shipment (its ``shipment_items``), with what the plan knows about each SKU."""
    plan_items = tk.find("inbound_plan_items", {"inbound_plan_id": shipment["inbound_plan_id"]}) if shipment.get("inbound_plan_id") else []
    by_sku = {key: item for item in plan_items for key in (item["seller_sku"], item["msku"]) if key}
    found = []
    for entry in _j(shipment["shipment_items"], []) or []:
        known = by_sku.get(entry.get("sku"))
        found.append(
            {
                "shipment_id": shipment["shipment_id"], "seller_sku": entry.get("sku"), "quantity_shipped": entry.get("quantity"),
                "msku": known["msku"] if known else None, "fn_sku": known["fn_sku"] if known else None, "asin": known["asin"] if known else None,
                "prep_instruction": known["prep_instruction"] if known else None, "label_owner": known["label_owner"] if known else None,
            }
        )  # fmt: skip
    return found


def _inbound_shipment_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _row(tk, "shipments", row) or {}
    shown["bill_of_lading_available"] = bool(row["bill_of_lading_download_url"])
    return shown


def _sku_known(tk, msku: str) -> dict[str, Any] | None:
    """What the account knows about a merchant SKU: one of the seller's listings, or an item of an inbound plan."""
    listing = tk.first("listings_items", {"seller_id": _me(tk), "sku": msku})
    if listing is not None:
        catalog = _catalog_brief(tk, listing["catalog_item_id"]) or {}
        return {"msku": msku, "source": "listing", "asin": catalog.get("asin"), "title": listing["title"], "condition": listing["item_condition"], "listing_id": listing["id"], "fn_sku": None, "prep_instruction": None, "label_owner": None}
    rows = tk.db.query("SELECT * FROM inbound_plan_items WHERE msku = :sku OR seller_sku = :sku ORDER BY id", {"sku": msku})
    if rows:
        return {"msku": msku, "source": "inbound plan item", "asin": rows[0]["asin"], "title": rows[0]["item_description"], "condition": None, "listing_id": None, "fn_sku": rows[0]["fn_sku"], "prep_instruction": rows[0]["prep_instruction"], "label_owner": rows[0]["label_owner"]}
    return None


def _mskus(value: Any, field: str, *, maximum: int = 100) -> list[str]:
    found = [_text(item, f"{field}[{index}]", limit=255) or "" for index, item in enumerate(_items(value, field, maximum=maximum))]
    if len(set(found)) != len(found):
        raise validation_error(f"{field} names an MSKU twice.", field=field)
    return found


def _plan_paged(rows: list[Any], token: Any, size: Any, key: str, *, maximum: int = 1000) -> dict[str, Any]:
    return _tokened(rows, token, size, key, token_name="paginationToken", size_name="pageSize", default=10, maximum=maximum)


# ======================================================================================================
# FBA inbound shipments (the earlier v0 operations)
# ======================================================================================================
def get_bill_of_lading(tk, shipment_id):
    shipment = _inbound_shipment(tk, shipment_id)
    if not shipment["bill_of_lading_download_url"]:
        raise not_found("Bill of lading for shipment", shipment["shipment_id"], hint="No bill of lading is on record for this shipment; one exists only for LTL/FTL shipments that have it.")
    return {"shipment_id": shipment["shipment_id"], "download_url": shipment["bill_of_lading_download_url"], "carrier_name": shipment["carrier_name"], "note": "The address is the one on record; the file cannot be fetched from this environment."}


def get_shipment_details(tk, shipment_id):
    shipment = _inbound_shipment(tk, shipment_id)
    return {"shipment": _inbound_shipment_out(tk, shipment), "items": _shipment_items(tk, shipment)}


def _token_query(tk, query_type: str, token: Any, others: dict[str, Any]) -> dict[str, Any] | None:
    """For the tools with QueryType: the state behind a NextToken, or ``None`` when a new query starts."""
    if query_type != "NEXT_TOKEN":
        if token not in (None, ""):
            raise validation_error("NextToken is used with QueryType NEXT_TOKEN only.", field="NextToken")
        return None
    given = [name for name, value in others.items() if value is not None]
    if given:
        raise validation_error(f"With QueryType NEXT_TOKEN pass only MarketplaceId and NextToken, not {', '.join(given)}: the token carries the filters.", field="QueryType")
    if token in (None, ""):
        raise validation_error("QueryType NEXT_TOKEN needs NextToken.", field="NextToken")
    return _unpack(token, "NextToken")


def _date_range(after: Any, before: Any) -> tuple[str, str]:
    if after in (None, "") or before in (None, ""):
        raise validation_error("QueryType DATE_RANGE needs LastUpdatedAfter and LastUpdatedBefore.", field="LastUpdatedAfter")
    start, end = _when(after, "LastUpdatedAfter") or "", _when(before, "LastUpdatedBefore") or ""
    if start > end:
        raise validation_error("LastUpdatedAfter must not be later than LastUpdatedBefore.", field="LastUpdatedAfter")
    return start, end


def get_shipments_fba(tk, QueryType, MarketplaceId, ShipmentStatusList=None, ShipmentIdList=None, LastUpdatedAfter=None, LastUpdatedBefore=None, NextToken=None):  # noqa: N803 - published parameter names
    kind = _one_of(QueryType, ("SHIPMENT", "DATE_RANGE", "NEXT_TOKEN"), "QueryType")
    marketplace = _marketplace(tk, MarketplaceId, "MarketplaceId")["marketplace_id"]
    state = _token_query(tk, kind, NextToken, {"ShipmentStatusList": ShipmentStatusList, "ShipmentIdList": ShipmentIdList, "LastUpdatedAfter": LastUpdatedAfter, "LastUpdatedBefore": LastUpdatedBefore})
    if state is None:
        state = {"offset": 0, "statuses": None, "ids": None, "start": None, "end": None}
        if ShipmentStatusList is not None:
            state["statuses"] = [_one_of(item, _SHIPMENT_STATUSES, f"ShipmentStatusList[{index}]") for index, item in enumerate(_items(ShipmentStatusList, "ShipmentStatusList"))]
        if ShipmentIdList is not None:
            state["ids"] = [_text(item, f"ShipmentIdList[{index}]") for index, item in enumerate(_items(ShipmentIdList, "ShipmentIdList", maximum=999))]
        if kind == "SHIPMENT":
            if state["statuses"] is None and state["ids"] is None:
                raise validation_error("QueryType SHIPMENT needs ShipmentStatusList or ShipmentIdList.", field="QueryType")
            if LastUpdatedAfter is not None or LastUpdatedBefore is not None:
                raise validation_error("The dates are used with QueryType DATE_RANGE only.", field="LastUpdatedAfter")
        else:
            state["start"], state["end"] = _date_range(LastUpdatedAfter, LastUpdatedBefore)
    if state.get("marketplace", marketplace) != marketplace:
        raise validation_error("NextToken belongs to a query for another marketplace.", field="NextToken")
    state["marketplace"] = marketplace
    rows = [
        row
        for row in tk.find("shipments", {"marketplace_id": marketplace}, order="updated_at DESC, shipment_id")
        if (state["statuses"] is None or row["shipment_status"] in state["statuses"]) and (state["ids"] is None or row["shipment_id"] in state["ids"]) and (state["start"] is None or state["start"] <= str(row["updated_at"]) <= state["end"])
    ]
    offset = state["offset"]
    following = _pack({**state, "offset": offset + 20}) if offset + 20 < len(rows) else None
    return {"shipments": [_inbound_shipment_out(tk, row) for row in rows[offset : offset + 20]], "pagination": {"NextToken": following, "count": len(rows[offset : offset + 20]), "total": len(rows)}}


def get_prep_instructions_fba(tk, ShipToCountryCode, SellerSKUList=None, ASINList=None):  # noqa: N803 - published parameter names
    country = _country(ShipToCountryCode, "ShipToCountryCode")
    marketplaces = [row["marketplace_id"] for row in tk.find("marketplaces", {"country_code": country}, order="marketplace_id")]
    if not marketplaces:
        raise not_found("Marketplace in country", country, field="ShipToCountryCode")
    skus = [_text(item, f"SellerSKUList[{index}]") or "" for index, item in enumerate(_items(SellerSKUList, "SellerSKUList", minimum=0, maximum=50))]
    asins = [(_text(item, f"ASINList[{index}]") or "").upper() for index, item in enumerate(_items(ASINList, "ASINList", minimum=0, maximum=50))]
    if not skus and not asins:
        raise validation_error("Pass SellerSKUList or ASINList (or both).", field="SellerSKUList")
    codes = {row["code"]: row["description"] for row in tk.find("awd_prep_category_reference")}

    def guidance(rows: list[dict[str, Any]], stored: dict[str, Any] | None) -> dict[str, Any]:
        instructions = sorted({row["prep_instruction"] for row in rows if row["prep_instruction"]})
        return {
            "prep_instruction_list": [{"prep_instruction": code, "description": codes.get(code)} for code in instructions],
            "label_owners": sorted({row["label_owner"] for row in rows if row["label_owner"]}),
            "prep_details": {"prep_category": stored["prep_category"], "prep_types": _j(stored["prep_types"], [])} if stored else None,
            "prep_guidance": "SeePrepInstructionsList" if instructions else ("SeePrepDetails" if stored else "NoPrepOnRecord"),
        }

    sku_list, invalid_skus = [], []
    for sku in skus:
        rows = tk.db.query("SELECT * FROM inbound_plan_items WHERE seller_sku = :sku OR msku = :sku ORDER BY id", {"sku": sku})
        known = _sku_known(tk, sku)
        if known is None:
            invalid_skus.append({"seller_sku": sku, "error_reason": "DoesNotExist"})
            continue
        stored = tk.first("msku_prep_details", {"seller_id": _me(tk), "msku": sku, "marketplace_id": marketplaces}, order="updated_at DESC, id")
        sku_list.append({"seller_sku": sku, "asin": known["asin"], **guidance(rows, stored)})
    asin_list, invalid_asins = [], []
    for asin in asins:
        rows = tk.find("inbound_plan_items", {"asin": asin}, order="id")
        if not rows and tk.first("catalog_items", {"asin": asin}) is None:
            invalid_asins.append({"asin": asin, "error_reason": "DoesNotExist"})
            continue
        asin_list.append({"asin": asin, **guidance(rows, None)})
    return {
        "ship_to_country_code": country, "sku_prep_instructions_list": sku_list, "invalid_sku_list": invalid_skus, "asin_prep_instructions_list": asin_list, "invalid_asin_list": invalid_asins,
        "note": "Prep instructions are the ones recorded on inbound plan items for the SKU or ASIN, plus prep details saved with set_prep_details_fba for a marketplace of the country. The data holds no prep rules per country.",
    }  # fmt: skip


def get_labels_fba(tk, shipment_id, page_type=None, label_type=None, number_of_packages=None):
    shipment = _inbound_shipment(tk, shipment_id)
    page = _one_of(page_type or "PackageLabel_Letter_6", ("PackageLabel_Letter_6", "PackageLabel_Letter_4", "PackageLabel_A4_6", "PackageLabel_A4_4", "PackageLabel_Plain_Paper"), "page_type")
    kind = _one_of(label_type or "UNIQUE", ("UNIQUE", "PALLET"), "label_type")
    table, word = ("inbound_pallets", "pallets") if kind == "PALLET" else ("inbound_boxes", "boxes")
    on_record = int(tk.db.scalar(f"SELECT COALESCE(SUM(quantity), 0) FROM {table} WHERE shipment_id = :id", {"id": shipment["shipment_id"]}) or 0)
    if number_of_packages in (None, 0):
        if on_record == 0:
            raise validation_error(f"Shipment {shipment['shipment_id']} has no {word} on record, so the number of labels is unknown; pass number_of_packages.", field="number_of_packages")
        count = on_record
    else:
        count = _whole(number_of_packages, "number_of_packages", minimum=1, maximum=999)
    address = _j(shipment["ship_from_address"], {}) or {}
    labels = [{"label_number": number, "of": count, "label_id": f"{shipment['shipment_id']}{'P' if kind == 'PALLET' else 'U'}{number:06d}"} for number in range(1, count + 1)]
    return {
        "shipment_id": shipment["shipment_id"], "label_type": kind, "page_type": page, "number_of_labels": count, f"{word}_on_record": on_record,
        "ship_from": address.get("name"), "ship_to_fulfillment_center": shipment["destination_fulfillment_center_id"], "labels": labels[:50], "labels_shown": min(count, 50),
        "download_url": None, "note": "The label numbers are derived from the shipment id. " + NO_FILE,
    }  # fmt: skip


def get_shipment_items_fba(tk, QueryType, MarketplaceId, LastUpdatedAfter=None, LastUpdatedBefore=None, NextToken=None):  # noqa: N803 - published parameter names
    kind = _one_of(QueryType, ("DATE_RANGE", "NEXT_TOKEN"), "QueryType")
    marketplace = _marketplace(tk, MarketplaceId, "MarketplaceId")["marketplace_id"]
    state = _token_query(tk, kind, NextToken, {"LastUpdatedAfter": LastUpdatedAfter, "LastUpdatedBefore": LastUpdatedBefore})
    if state is None:
        start, end = _date_range(LastUpdatedAfter, LastUpdatedBefore)
        state = {"offset": 0, "start": start, "end": end}
    if state.get("marketplace", marketplace) != marketplace:
        raise validation_error("NextToken belongs to a query for another marketplace.", field="NextToken")
    state["marketplace"] = marketplace
    shipments = tk.db.query("SELECT * FROM shipments WHERE marketplace_id = :mp AND updated_at >= :start AND updated_at <= :end ORDER BY updated_at DESC, shipment_id", {"mp": marketplace, "start": state["start"], "end": state["end"]})
    items = [item for shipment in shipments for item in _shipment_items(tk, shipment)]
    offset = state["offset"]
    following = _pack({**state, "offset": offset + 20}) if offset + 20 < len(items) else None
    return {"item_data": items[offset : offset + 20], "pagination": {"NextToken": following, "count": len(items[offset : offset + 20]), "total": len(items)}, "note": "Items of the shipments of the marketplace that were last updated in the period."}


def get_shipment_items_by_shipment_id_fba(tk, shipment_id, marketplace_id=None, next_token=None, max_results=None):
    shipment = _inbound_shipment(tk, shipment_id)
    if marketplace_id not in (None, ""):
        marketplace = _marketplace(tk, marketplace_id)["marketplace_id"]
        if marketplace != shipment["marketplace_id"]:
            raise not_found("Shipment", shipment["shipment_id"], marketplace_id=marketplace, hint=f"The shipment is for marketplace {shipment['marketplace_id']}.")
    result = _tokened(_shipment_items(tk, shipment), next_token, max_results, "item_data", default=10, maximum=50)
    return {**result, "shipment_id": shipment["shipment_id"], "marketplace_id": shipment["marketplace_id"]}


# ======================================================================================================
# FBA inbound plans (the 2024 workflow): reading
# ======================================================================================================
def list_inbound_plans_fba(tk, status=None, sort_by=None, sort_order=None, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    wanted = _PLAN_FILTER[_one_of(status, tuple(_PLAN_FILTER), "status")] if status is not None else None
    column = {"LAST_UPDATED_TIME": "updated_at", "CREATION_TIME": "created_at"}[_one_of(sort_by or "CREATION_TIME", ("LAST_UPDATED_TIME", "CREATION_TIME"), "sort_by")]
    direction = _one_of(sort_order or "DESC", ("ASC", "DESC"), "sort_order")
    rows = tk.find("inbound_plans", {"status": list(wanted)} if wanted else None, order=f"{column} {direction}, inbound_plan_id")
    result = _plan_paged([_plan_out(tk, row) for row in rows], paginationToken, pageSize, "inbound_plans", maximum=30)
    return {**result, "note": "The status filter groups the stored statuses: ACTIVE = ACTIVE, DRAFT, IN_PROGRESS, PACKING_CONFIRMED; VOIDED = CANCELLED; SHIPPED = SHIPPED, DELIVERED, CHECKED_IN."}


def get_inbound_plan_fba(tk, inbound_plan_id):
    plan = _plan(tk, inbound_plan_id)
    key = {"inbound_plan_id": plan["inbound_plan_id"]}
    shown = _plan_out(tk, plan)
    shown["item_count"] = tk.count("inbound_plan_items", key)
    shown["shipments"] = [{"shipment_id": row["shipment_id"], "shipment_name": row["shipment_name"], "shipment_status": row["shipment_status"]} for row in tk.find("shipments", key, order="shipment_id")]
    shown["packing_group_ids"] = [row["packing_group_id"] for row in tk.find("packing_groups", key, order="packing_group_id")]
    shown["placement_options"] = [{"placement_option_id": row["placement_option_id"], "status": row["status"]} for row in tk.find("placement_options", key, order="id")]
    return {"inbound_plan": shown}


def _boxes(tk, where: dict[str, Any], token: Any, size: Any) -> dict[str, Any]:
    return _plan_paged(_rows(tk, "inbound_boxes", tk.find("inbound_boxes", where, order="created_at, box_id")), token, size, "boxes")


def list_inbound_plan_boxes_fba(tk, inbound_plan_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    return _boxes(tk, {"inbound_plan_id": _plan(tk, inbound_plan_id)["inbound_plan_id"]}, paginationToken, pageSize)


def list_inbound_plan_items_fba(tk, inbound_plan_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inbound_plan_id)
    return _plan_paged(_rows(tk, "inbound_plan_items", tk.find("inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"]}, order="id")), paginationToken, pageSize, "items")


def _packing_group(tk, plan: dict[str, Any], packing_group_id: Any, field: str = "packing_group_id") -> dict[str, Any]:
    group = tk.require("packing_groups", _text(packing_group_id, field), label="Packing group")
    if group["inbound_plan_id"] != plan["inbound_plan_id"]:
        raise not_found("Packing group", group["packing_group_id"], inbound_plan_id=plan["inbound_plan_id"], hint=f"The packing group belongs to inbound plan {group['inbound_plan_id']}.")
    return group


def list_packing_group_boxes_fba(tk, inbound_plan_id, packing_group_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inbound_plan_id)
    return _boxes(tk, {"packing_group_id": _packing_group(tk, plan, packing_group_id)["packing_group_id"]}, paginationToken, pageSize)


def list_packing_group_items_fba(tk, inbound_plan_id, packing_group_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inbound_plan_id)
    group = _packing_group(tk, plan, packing_group_id)
    items = tk.find("inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"]}, order="id")
    if tk.count("packing_groups", {"inbound_plan_id": plan["inbound_plan_id"]}) == 1:
        basis = "The plan has one packing group, so all items of the plan are in it."
    else:
        boxed = {entry.get("msku") for box in tk.find("inbound_boxes", {"packing_group_id": group["packing_group_id"]}) for entry in (_j(box["items"], []) or [])}
        items = [item for item in items if item["msku"] in boxed or item["seller_sku"] in boxed]
        basis = "The plan has several packing groups and the data does not say which item belongs to which; the items listed are those of the boxes entered for this group with set_packing_information_fba."
    return {**_plan_paged(_rows(tk, "inbound_plan_items", items), paginationToken, pageSize, "items"), "packing_group": _row(tk, "packing_groups", group), "basis": basis}


def list_packing_options_fba(tk, inbound_plan_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inbound_plan_id)
    rows = tk.find("packing_options", {"inbound_plan_id": plan["inbound_plan_id"]}, order="created_at, packing_option_id")
    return _plan_paged(_rows(tk, "packing_options", rows), paginationToken, pageSize, "packing_options")


def list_inbound_plan_pallets_fba(tk, inbound_plan_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inbound_plan_id)
    return _plan_paged(_rows(tk, "inbound_pallets", tk.find("inbound_pallets", {"inbound_plan_id": plan["inbound_plan_id"]}, order="created_at, pallet_id")), paginationToken, pageSize, "pallets")


def list_placement_options_fba(tk, inbound_plan_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inbound_plan_id)
    rows = tk.find("placement_options", {"inbound_plan_id": plan["inbound_plan_id"]}, order="id")
    return _plan_paged(_rows(tk, "placement_options", rows, drop=("id",)), paginationToken, pageSize, "placement_options")


def get_shipment_fba(tk, inbound_plan_id, shipment_id):
    plan = _plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    key = {"shipment_id": shipment["shipment_id"]}
    shown = _inbound_shipment_out(tk, shipment)
    shown["selected_delivery_window"] = _row(tk, "delivery_window_options", tk.first("delivery_window_options", {**key, "status": "CONFIRMED"}))
    shown["selected_transportation_option"] = _row(tk, "transportation_options", tk.first("transportation_options", {**key, "status": "CONFIRMED"}))
    shown["self_ship_appointment"] = _row(tk, "self_ship_appointments", tk.first("self_ship_appointments", {**key, "status": "SCHEDULED"}))
    shown["box_count"] = int(tk.db.scalar("SELECT COALESCE(SUM(quantity), 0) FROM inbound_boxes WHERE shipment_id = :id", {"id": shipment["shipment_id"]}) or 0)
    shown["pallet_count"] = int(tk.db.scalar("SELECT COALESCE(SUM(quantity), 0) FROM inbound_pallets WHERE shipment_id = :id", {"id": shipment["shipment_id"]}) or 0)
    return {"shipment": shown}


def list_shipment_boxes_fba(tk, inbound_plan_id, shipment_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    shipment = _plan_shipment(tk, _plan(tk, inbound_plan_id), shipment_id)
    return _boxes(tk, {"shipment_id": shipment["shipment_id"]}, paginationToken, pageSize)


def list_shipment_items_fba(tk, inboundPlanId, shipmentId, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    shipment = _plan_shipment(tk, _plan(tk, inboundPlanId, "inboundPlanId"), shipmentId, "shipmentId")
    return _plan_paged(_shipment_items(tk, shipment), paginationToken, pageSize, "items")


def list_shipment_pallets_fba(tk, inboundPlanId, shipmentId, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    shipment = _plan_shipment(tk, _plan(tk, inboundPlanId, "inboundPlanId"), shipmentId, "shipmentId")
    return _plan_paged(_rows(tk, "inbound_pallets", tk.find("inbound_pallets", {"shipment_id": shipment["shipment_id"]}, order="created_at, pallet_id")), paginationToken, pageSize, "pallets")


def list_shipment_content_update_previews_fba(tk, inbound_plan_id, shipment_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    shipment = _plan_shipment(tk, _plan(tk, inbound_plan_id), shipment_id)
    rows = tk.find("shipment_content_update_previews", {"shipment_id": shipment["shipment_id"]}, order="created_at, content_update_preview_id")
    return _plan_paged(_rows(tk, "shipment_content_update_previews", rows), paginationToken, pageSize, "content_update_previews")


def _preview(tk, shipment: dict[str, Any], preview_id: Any, field: str) -> dict[str, Any]:
    text = _text(preview_id, field) or ""
    row = tk.get("shipment_content_update_previews", text)
    if row is None or row["shipment_id"] != shipment["shipment_id"]:
        raise not_found("Content update preview", text, shipment_id=shipment["shipment_id"])
    return row


def get_shipment_content_update_preview_fba(tk, inbound_plan_id, shipment_id, preview_id):
    shipment = _plan_shipment(tk, _plan(tk, inbound_plan_id), shipment_id)
    return {"content_update_preview": _row(tk, "shipment_content_update_previews", _preview(tk, shipment, preview_id, "preview_id"))}


def _delivery_windows(tk, shipment: dict[str, Any], token: Any, size: Any) -> dict[str, Any]:
    rows = tk.find("delivery_window_options", {"shipment_id": shipment["shipment_id"]}, order="start_date, delivery_window_option_id")
    return _plan_paged(_rows(tk, "delivery_window_options", rows), token, size, "delivery_window_options")


def list_delivery_window_options_fba(tk, shipment_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    return _delivery_windows(tk, _inbound_shipment(tk, shipment_id), paginationToken, pageSize)


def list_delivery_window_options_2024_fba(tk, inbound_plan_id, shipment_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    return _delivery_windows(tk, _plan_shipment(tk, _plan(tk, inbound_plan_id), shipment_id), paginationToken, pageSize)


def list_transportation_options_fba(tk, inboundPlanId, pageSize=None, paginationToken=None, placementOptionId=None, shipmentId=None):  # noqa: N803 - published parameter names
    plan = _plan(tk, inboundPlanId, "inboundPlanId")
    where: dict[str, Any] = {"inbound_plan_id": plan["inbound_plan_id"]}
    if placementOptionId in (None, "") and shipmentId in (None, ""):
        raise validation_error("Pass placementOptionId or shipmentId (or both).", field="placementOptionId")
    if placementOptionId not in (None, ""):
        where["placement_option_id"] = _placement(tk, plan, placementOptionId, "placementOptionId")["placement_option_id"]
    if shipmentId not in (None, ""):
        where["shipment_id"] = _plan_shipment(tk, plan, shipmentId, "shipmentId")["shipment_id"]
    rows = tk.find("transportation_options", where, order="created_at, transportation_option_id")
    return _plan_paged(_rows(tk, "transportation_options", rows), paginationToken, pageSize, "transportation_options")


def _self_ship(tk, inbound_plan_id: Any, shipment_id: Any, plan_field: str = "inbound_plan_id", shipment_field: str = "shipment_id") -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Plan, shipment and marketplace for the self-ship tools, which exist in a few countries only."""
    plan = _plan(tk, inbound_plan_id, plan_field)
    shipment = _plan_shipment(tk, plan, shipment_id, shipment_field)
    marketplace = tk.get("marketplaces", shipment["marketplace_id"]) or {}
    if marketplace.get("country_code") not in SELF_SHIP_COUNTRIES:
        raise validation_error(
            f"Self-ship appointments exist only in the marketplaces of {', '.join(SELF_SHIP_COUNTRIES)}; shipment {shipment['shipment_id']} goes to {marketplace.get('country_code')} ({shipment['marketplace_id']}).",
            field=shipment_field, marketplace_id=shipment["marketplace_id"], country_code=marketplace.get("country_code"),
        )  # fmt: skip
    return plan, shipment, marketplace


def get_self_ship_appointment_slots_fba(tk, inbound_plan_id, shipment_id, pageSize=None, paginationToken=None):  # noqa: N803 - published parameter names
    _, shipment, _ = _self_ship(tk, inbound_plan_id, shipment_id)
    rows = tk.find("self_ship_appointment_slots", {"shipment_id": shipment["shipment_id"]}, order="start_time, slot_id")
    result = _plan_paged(_rows(tk, "self_ship_appointment_slots", rows), paginationToken, pageSize, "slots")
    return {**result, "appointment": _row(tk, "self_ship_appointments", tk.first("self_ship_appointments", {"shipment_id": shipment["shipment_id"], "status": "SCHEDULED"}))}


def list_item_compliance_details_fba(tk, mskus, marketplaceId):  # noqa: N803 - published parameter name
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")["marketplace_id"]
    found = []
    for msku in _mskus(mskus, "mskus"):
        row = tk.first("item_compliance_details", {"seller_id": _me(tk), "marketplace_id": marketplace, "msku": msku})
        known = _sku_known(tk, msku)
        found.append({"msku": msku, "asin": known["asin"] if known else None, "known_msku": known is not None, "tax_details": _j(row["tax_details"]) if row else None, "updated_at": row["updated_at"] if row else None})
    return {"marketplace_id": marketplace, "compliance_details": found, "note": "tax_details is null where nothing was saved with update_item_compliance_details_fba."}


def list_prep_details_fba(tk, marketplaceId, mskus):  # noqa: N803 - published parameter name
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")["marketplace_id"]
    found = []
    for msku in _mskus(mskus, "mskus"):
        known = _sku_known(tk, msku)
        row = tk.first("msku_prep_details", {"seller_id": _me(tk), "marketplace_id": marketplace, "msku": msku})
        if row is not None:
            found.append({"msku": msku, "known_msku": True, "prep_category": row["prep_category"], "prep_types": _j(row["prep_types"], []), "source": "set_prep_details_fba", "updated_at": row["updated_at"]})
        elif known is not None and known["prep_instruction"]:
            found.append({"msku": msku, "known_msku": True, "prep_category": "UNKNOWN", "prep_types": [], "prep_instruction_on_inbound_plan_items": known["prep_instruction"], "label_owner": known["label_owner"], "source": "inbound plan item"})
        else:
            found.append({"msku": msku, "known_msku": known is not None, "prep_category": "UNKNOWN" if known else None, "prep_types": [], "source": None})
    return {"marketplace_id": marketplace, "msku_prep_details": found}


def get_inbound_operation_status_fba(tk, operation_id):
    return {"operation": _row(tk, "inbound_operations", tk.require("inbound_operations", _text(operation_id, "operation_id"), label="Operation"))}


def get_delivery_challan_document_fba(tk, inbound_plan_id, shipment_id):
    plan = _plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    if shipment["marketplace_id"] != INDIA_MARKETPLACE:
        raise validation_error(f"A delivery challan exists for shipments in the India marketplace ({INDIA_MARKETPLACE}) only; this shipment is for {shipment['marketplace_id']}.", field="shipment_id", marketplace_id=shipment["marketplace_id"])
    lines = []
    for item in _shipment_items(tk, shipment):
        compliance = tk.first("item_compliance_details", {"seller_id": _me(tk), "marketplace_id": INDIA_MARKETPLACE, "msku": item["msku"] or item["seller_sku"]})
        lines.append({"seller_sku": item["seller_sku"], "quantity": item["quantity_shipped"], "tax_details": _j(compliance["tax_details"]) if compliance else None})
    transport = tk.first("transportation_options", {"shipment_id": shipment["shipment_id"], "status": "CONFIRMED"})
    return {
        "delivery_challan": {
            "shipment_id": shipment["shipment_id"], "inbound_plan_id": plan["inbound_plan_id"], "consignor": _j(shipment["ship_from_address"]), "consignee_fulfillment_center": shipment["destination_fulfillment_center_id"],
            "carrier_name": shipment["carrier_name"], "tracking_number": shipment["tracking_number"], "shipping_solution": transport["shipping_solution"] if transport else None, "lines": lines,
        },
        "download_url": None,
        "note": "The challan is put together from the shipment, its items and the tax details saved for them. " + NO_FILE,
    }  # fmt: skip


# ======================================================================================================
# FBA inbound plans (the 2024 workflow): changing
# ======================================================================================================
def _placement(tk, plan: dict[str, Any], placement_option_id: Any, field: str) -> dict[str, Any]:
    text = _text(placement_option_id, field) or ""
    row = tk.first("placement_options", {"inbound_plan_id": plan["inbound_plan_id"], "placement_option_id": text})
    if row is None:
        raise not_found("Placement option", text, inbound_plan_id=plan["inbound_plan_id"])
    return row


def _contact(value: Any, field: str, *, required: bool = False) -> dict[str, Any] | None:
    if value is None and not required:
        return None
    given = _obj(value, field)
    return {"name": _text(given.get("name"), f"{field}.name", limit=100), "phone_number": _text(given.get("phone_number"), f"{field}.phone_number", limit=20), "email": _email(given.get("email"), f"{field}.email")}


def create_inbound_plan_fba(tk, plan_name, destination_marketplace_id, ship_from_address, items):
    name = _text(plan_name, "plan_name", limit=100)
    marketplace = _marketplace(tk, destination_marketplace_id, "destination_marketplace_id")
    given = _address(ship_from_address, "ship_from_address", ("name", "address_line_1", "city", "state_or_province_code", "postal_code", "country_code"), ("address_line_2",))
    address = {"name": given["name"], "address_line1": given["address_line_1"], **({"address_line2": given["address_line_2"]} if given.get("address_line_2") else {}), "city": given["city"], "state_or_province_code": given["state_or_province_code"], "postal_code": given["postal_code"], "country_code": given["country_code"]}
    codes = [row["code"] for row in tk.find("awd_prep_category_reference", order="code")]
    lines, seen = [], set()
    for index, entry in enumerate(_items(items, "items", maximum=1000)):
        entry = _obj(entry, f"items[{index}]")
        listing = _listing(tk, entry.get("seller_sku"), f"items[{index}].seller_sku")
        if listing["sku"] in seen:
            raise validation_error(f"SKU {listing['sku']} is named twice in items.", field="items")
        seen.add(listing["sku"])
        prep = entry.get("prep_instruction")
        if prep not in (None, ""):
            prep = _one_of(prep, tuple(codes), f"items[{index}].prep_instruction")
        inventory = tk.first("inventory_summaries", {"listing_item_id": listing["id"], "marketplace_id": marketplace["marketplace_id"]})
        lines.append({"seller_sku": listing["sku"], "msku": listing["sku"], "fn_sku": inventory["fn_sku"] if inventory else None, "asin": (_catalog_brief(tk, listing["catalog_item_id"]) or {}).get("asin"), "quantity": _whole(entry.get("quantity"), f"items[{index}].quantity", minimum=1, maximum=10000), "prep_instruction": prep or None, "label_owner": "SELLER", "item_description": listing["title"]})
    plan = _insert(tk, "inbound_plans", {"inbound_plan_id": _code(tk, "inbound_plans", "inbound_plan_id", "IBP", 7), "name": name, "source_address": address, "status": "ACTIVE", "marketplace_ids": [marketplace["marketplace_id"]]})
    for line in lines:
        _insert(tk, "inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"], **line})
    return {
        "inbound_plan": _plan_out(tk, plan),
        "items": _rows(tk, "inbound_plan_items", tk.find("inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"]}, order="id")),
        "operation_id": _operation(tk, "createInboundPlan", plan["inbound_plan_id"]),
        "note": "The plan is ACTIVE. Next: packing options (generate, confirm), packing information, placement options (generate, confirm), transportation and delivery windows. " + _ASYNC_NOTE,
    }


def update_inbound_plan_name_fba(tk, inbound_plan_id, plan_name):
    plan = _open_plan(tk, inbound_plan_id)
    name = _text(plan_name, "plan_name", limit=100)
    return {"inbound_plan": _plan_out(tk, _update(tk, "inbound_plans", plan["inbound_plan_id"], {"name": name})), "previous_name": plan["name"]}


def cancel_inbound_plan_fba(tk, inbound_plan_id, cancellation_reason=None):
    plan = _open_plan(tk, inbound_plan_id)
    reason = _text(cancellation_reason, "cancellation_reason", required=False, limit=500)
    cancelled = []
    for shipment in tk.find("shipments", {"inbound_plan_id": plan["inbound_plan_id"], "shipment_status": "WORKING"}, order="shipment_id"):
        _update(tk, "shipments", shipment["shipment_id"], {"shipment_status": "CANCELLED"})
        cancelled.append(shipment["shipment_id"])
    updated = _update(tk, "inbound_plans", plan["inbound_plan_id"], {"status": "CANCELLED"})
    return {
        "inbound_plan": _plan_out(tk, updated), "previous_status": plan["status"], "cancelled_shipment_ids": cancelled, "cancellation_reason": reason,
        "operation_id": _operation(tk, "cancelInboundPlan", plan["inbound_plan_id"]),
        "note": "The plan and its shipments that were still WORKING are CANCELLED." + (" The reason is returned here but not kept: a plan has no place for it." if reason else ""),
    }  # fmt: skip


def _measure(value: Any, field: str, parts: tuple[str, ...], units: tuple[str, ...]) -> dict[str, Any]:
    given = _obj(value, field)
    measured = {part: _amount(given.get(part), f"{field}.{part}", positive=True) for part in parts}
    measured["unit"] = _one_of(given.get("unit") or units[0], units, f"{field}.unit")
    return measured


def set_packing_information_fba(tk, inbound_plan_id, packageGroupings):  # noqa: N803 - published parameter name
    plan = _open_plan(tk, inbound_plan_id)
    plan_items = tk.find("inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"]})
    planned = {key: item for item in plan_items for key in (item["msku"], item["seller_sku"]) if key}
    groupings, targets, packed = [], set(), {}
    for index, grouping in enumerate(_items(packageGroupings, "packageGroupings")):
        where = f"packageGroupings[{index}]"
        grouping = _obj(grouping, where)
        group_id, shipment_id = grouping.get("packingGroupId"), grouping.get("shipmentId")
        if (group_id in (None, "")) == (shipment_id in (None, "")):
            raise validation_error(f"{where} needs exactly one of packingGroupId and shipmentId.", field=where)
        target = {"packing_group_id": _packing_group(tk, plan, group_id, f"{where}.packingGroupId")["packing_group_id"], "shipment_id": None} if group_id not in (None, "") else {"packing_group_id": None, "shipment_id": _plan_shipment(tk, plan, shipment_id, f"{where}.shipmentId")["shipment_id"]}
        key = (target["packing_group_id"], target["shipment_id"])
        if key in targets:
            raise validation_error("A packing group or shipment is named twice in packageGroupings.", field=where)
        targets.add(key)
        boxes = []
        for position, box in enumerate(_items(grouping.get("boxes"), f"{where}.boxes", maximum=5000)):
            place = f"{where}.boxes[{position}]"
            box = _obj(box, place)
            source = _one_of(box.get("contentInformationSource"), ("BOX_CONTENT_PROVIDED", "MANUAL_PROCESS", "BARCODE_2D"), f"{place}.contentInformationSource")
            quantity = _whole(box.get("quantity"), f"{place}.quantity", minimum=1, maximum=10000)
            contents = []
            for number, entry in enumerate(_items(box.get("items"), f"{place}.items", minimum=1 if source == "BOX_CONTENT_PROVIDED" else 0)):
                entry = _obj(entry, f"{place}.items[{number}]")
                msku = _text(entry.get("msku"), f"{place}.items[{number}].msku", limit=255) or ""
                if msku not in planned:
                    raise not_found("Item of the inbound plan with MSKU", msku, inbound_plan_id=plan["inbound_plan_id"])
                units = _whole(entry.get("quantity"), f"{place}.items[{number}].quantity", minimum=1, maximum=10000)
                packed[planned[msku]["id"]] = packed.get(planned[msku]["id"], 0) + units * quantity
                contents.append({"msku": msku, "quantity": units})
            boxes.append({"content_information_source": source, "quantity": quantity, "dimensions": _measure(box.get("dimensions"), f"{place}.dimensions", ("length", "width", "height"), ("CM", "IN")), "weight": _measure(box.get("weight"), f"{place}.weight", ("value",), ("KG", "LB")), "items": contents})
        groupings.append((target, boxes))
    for item in plan_items:
        if packed.get(item["id"], 0) > int(item["quantity"] or 0):
            raise validation_error(f"The boxes hold {packed[item['id']]} units of {item['msku'] or item['seller_sku']}, but the plan has {item['quantity']}.", field="packageGroupings", msku=item["msku"] or item["seller_sku"], planned_quantity=item["quantity"])
    saved = []
    for target, boxes in groupings:
        tk.delete("inbound_boxes", {name: value for name, value in target.items() if value is not None})
        for box in boxes:
            saved.append(_insert(tk, "inbound_boxes", {"box_id": _code(tk, "inbound_boxes", "box_id", "BOX", 7), "inbound_plan_id": plan["inbound_plan_id"], **target, **box, "created_at": _now(tk)}))
    return {
        "boxes": _rows(tk, "inbound_boxes", saved), "box_lines": len(saved), "operation_id": _operation(tk, "setPackingInformation", plan["inbound_plan_id"]),
        "note": "The boxes replace those entered before for the same packing group or shipment. " + _ASYNC_NOTE,
    }  # fmt: skip


def generate_packing_options_fba(tk, inbound_plan_id):
    plan = _open_plan(tk, inbound_plan_id)
    if plan["status"] == "PACKING_CONFIRMED":
        raise invalid_transition("A packing option of this plan is already confirmed; no new packing options are generated.", status=plan["status"])
    if tk.count("inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"]}) == 0:
        raise validation_error(f"Inbound plan {plan['inbound_plan_id']} has no items, so there is nothing to pack.", field="inbound_plan_id")
    existing = tk.find("packing_options", {"inbound_plan_id": plan["inbound_plan_id"], "option_type": "MIXED_CASE_CONTENT"}, order="created_at, packing_option_id")
    created = not existing
    if created:
        groups = [row["packing_group_id"] for row in tk.find("packing_groups", {"inbound_plan_id": plan["inbound_plan_id"]}, order="packing_group_id")]
        existing = [_insert(tk, "packing_options", {"packing_option_id": "po" + _uuid(tk, "packing_option"), "inbound_plan_id": plan["inbound_plan_id"], "option_type": "MIXED_CASE_CONTENT", "packing_group_ids": groups})]
    return {
        "packing_options": _rows(tk, "packing_options", existing), "generated": created, "operation_id": _operation(tk, "generatePackingOptions", plan["inbound_plan_id"]),
        "note": ("One packing option was generated: all items of the plan packed as mixed cases in the plan's packing groups. " if created else "The plan already has an open packing option; it is returned and no second one is generated. ") + "The data holds no packing fees or discounts. " + _ASYNC_NOTE,
    }  # fmt: skip


def confirm_packing_option_fba(tk, inbound_plan_id, packingOptionId):  # noqa: N803 - published parameter name
    plan = _open_plan(tk, inbound_plan_id)
    text = _text(packingOptionId, "packingOptionId") or ""
    option = tk.get("packing_options", text)
    if option is None or option["inbound_plan_id"] != plan["inbound_plan_id"]:
        raise not_found("Packing option", text, inbound_plan_id=plan["inbound_plan_id"])
    if option["option_type"] != "MIXED_CASE_CONTENT" or plan["status"] == "PACKING_CONFIRMED":
        raise invalid_transition("This plan already has a confirmed packing option.", option_type=option["option_type"], status=plan["status"])
    groups = [row["packing_group_id"] for row in tk.find("packing_groups", {"inbound_plan_id": plan["inbound_plan_id"]}, order="packing_group_id")]
    created = None
    if not groups:
        created = _insert(tk, "packing_groups", {"packing_group_id": _code(tk, "packing_groups", "packing_group_id", "PG", 7), "inbound_plan_id": plan["inbound_plan_id"], "packing_group_name": "Packing Group 1", "packing_option": "MIXED_SKU"})
        groups = [created["packing_group_id"]]
    option = _update(tk, "packing_options", option["packing_option_id"], {"option_type": "CONFIRMED", "packing_group_ids": groups})
    updated = _update(tk, "inbound_plans", plan["inbound_plan_id"], {"status": "PACKING_CONFIRMED"})
    return {
        "packing_option": _row(tk, "packing_options", option), "inbound_plan": _plan_out(tk, updated), "previous_status": plan["status"],
        "created_packing_group": _row(tk, "packing_groups", created), "operation_id": _operation(tk, "confirmPackingOption", plan["inbound_plan_id"]), "note": _ASYNC_NOTE,
    }  # fmt: skip


def generate_placement_options_fba(tk, inbound_plan_id):
    plan = _open_plan(tk, inbound_plan_id)
    options = tk.find("placement_options", {"inbound_plan_id": plan["inbound_plan_id"]}, order="id")
    if any(option["status"] == "ACCEPTED" for option in options):
        raise invalid_transition("A placement option of this plan is already confirmed; no new placement options are generated.", placement_option_id=next(option["placement_option_id"] for option in options if option["status"] == "ACCEPTED"))
    offered = [option for option in options if option["status"] == "OFFERED"]
    created = not offered
    if created:
        shipments = [row["shipment_id"] for row in tk.find("shipments", {"inbound_plan_id": plan["inbound_plan_id"]}, order="shipment_id") if row["shipment_status"] not in _CLOSED_SHIPMENTS]
        offered = [_insert(tk, "placement_options", {"inbound_plan_id": plan["inbound_plan_id"], "placement_option_id": _code(tk, "placement_options", "placement_option_id", "PL", 8), "status": "OFFERED", "shipment_ids": shipments, "fees": [], "discounts": []})]
    return {
        "placement_options": _rows(tk, "placement_options", offered, drop=("id",)), "generated": created, "operation_id": _operation(tk, "generatePlacementOptions", plan["inbound_plan_id"]),
        "note": ("One placement option was generated: the plan's goods in its open shipments, or in one new shipment that is created when the option is confirmed. The data holds no placement fees, so it carries none. " if created else "The plan already has offered placement options; they are returned and no further one is generated. ") + _ASYNC_NOTE,
    }  # fmt: skip


def confirm_placement_option_fba(tk, inbound_plan_id, placementOptionId):  # noqa: N803 - published parameter name
    plan = _open_plan(tk, inbound_plan_id)
    option = _placement(tk, plan, placementOptionId, "placementOptionId")
    accepted = tk.first("placement_options", {"inbound_plan_id": plan["inbound_plan_id"], "status": "ACCEPTED"})
    if accepted is not None:
        raise invalid_transition(f"Placement option {accepted['placement_option_id']} of this plan is already confirmed.", placement_option_id=accepted["placement_option_id"])
    if option["status"] != "OFFERED":
        raise invalid_transition(f"Placement option {option['placement_option_id']} is {option['status']}; only an OFFERED option can be confirmed.", status=option["status"])
    listed = [str(value) for value in (_j(option["shipment_ids"], []) or [])]
    missing = [shipment_id for shipment_id in listed if tk.get("shipments", shipment_id) is None]
    items = [{"sku": item["seller_sku"], "quantity": item["quantity"]} for item in tk.find("inbound_plan_items", {"inbound_plan_id": plan["inbound_plan_id"]}, order="id")]
    if not listed:
        missing = [_code(tk, "shipments", "shipment_id", "FBA", 8)]
        listed = list(missing)
    taken = {row["shipment_name"] for row in tk.find("shipments", {"inbound_plan_id": plan["inbound_plan_id"]})}
    marketplaces = _j(plan["marketplace_ids"], []) or []
    created = []
    for shipment_id in missing:
        number = 1
        while f"{plan['name']} - shipment {number}" in taken:
            number += 1
        name = f"{plan['name']} - shipment {number}"
        taken.add(name)
        created.append(_insert(tk, "shipments", {"shipment_id": shipment_id, "inbound_plan_id": plan["inbound_plan_id"], "shipment_name": name, "ship_from_address": _j(plan["source_address"]), "marketplace_id": marketplaces[0] if marketplaces else None, "shipment_status": "WORKING", "are_cases_required": "false", "box_contents_source": "NONE", "shipment_items": items if len(missing) == 1 else []}))
    for other in tk.find("placement_options", {"inbound_plan_id": plan["inbound_plan_id"], "status": "OFFERED"}):
        if other["id"] != option["id"]:
            _update(tk, "placement_options", other["id"], {"status": "EXPIRED"})
    option = _update(tk, "placement_options", option["id"], {"status": "ACCEPTED", "shipment_ids": listed})
    note = "The option is ACCEPTED and the other offered options of the plan are EXPIRED."
    if created:
        note += f" {len(created)} shipment(s) were created with the status WORKING" + ("; the new shipment holds all items of the plan." if len(created) == 1 else "; the data does not say how the plan's items are split over them, so they start without items.")
    return {
        "placement_option": _row(tk, "placement_options", option, drop=("id",)), "created_shipments": [_inbound_shipment_out(tk, row) for row in created],
        "shipment_ids": listed, "operation_id": _operation(tk, "confirmPlacementOption", plan["inbound_plan_id"]), "note": note + " The destination fulfilment centre is not known. " + _ASYNC_NOTE,
    }  # fmt: skip


def generate_shipment_content_update_previews_fba(tk, inbound_plan_id, shipment_id):
    plan = _open_plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    _live_shipment(shipment, ("WORKING",), "a content update")
    contents = {"items": _j(shipment["shipment_items"], []) or [], "box_count": int(tk.db.scalar("SELECT COALESCE(SUM(quantity), 0) FROM inbound_boxes WHERE shipment_id = :id", {"id": shipment["shipment_id"]}) or 0)}
    row = _insert(tk, "shipment_content_update_previews", {"content_update_preview_id": "cu" + _uuid(tk, "content_update_preview"), "inbound_plan_id": plan["inbound_plan_id"], "shipment_id": shipment["shipment_id"], "requested_updates": contents, "status": "PENDING"})
    return {
        "content_update_preview": _row(tk, "shipment_content_update_previews", row), "operation_id": _operation(tk, "generateShipmentContentUpdatePreviews", plan["inbound_plan_id"], shipment["shipment_id"]),
        "note": "This tool takes no new contents, so the preview holds the shipment's contents as they are now; confirming it changes nothing in the shipment. " + _ASYNC_NOTE,
    }  # fmt: skip


def confirm_shipment_content_update_preview_fba(tk, inbound_plan_id, shipment_id, contentUpdatePreviewId):  # noqa: N803 - published parameter name
    plan = _open_plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    preview = _preview(tk, shipment, contentUpdatePreviewId, "contentUpdatePreviewId")
    if preview["status"] != "PENDING":
        raise invalid_transition(f"The content update preview is {preview['status']}; only a PENDING preview can be confirmed.", status=preview["status"])
    _live_shipment(shipment, ("WORKING",), "a content update")
    contents = _j(preview["requested_updates"], {}) or {}
    _update(tk, "shipments", shipment["shipment_id"], {"shipment_items": contents.get("items") or []})
    preview = _update(tk, "shipment_content_update_previews", preview["content_update_preview_id"], {"status": "CONFIRMED"})
    return {
        "content_update_preview": _row(tk, "shipment_content_update_previews", preview), "shipment": _inbound_shipment_out(tk, tk.get("shipments", shipment["shipment_id"])),
        "operation_id": _operation(tk, "confirmShipmentContentUpdatePreview", plan["inbound_plan_id"], shipment["shipment_id"]),
        "note": "The contents held by the preview are now the shipment's contents. " + _ASYNC_NOTE,
    }  # fmt: skip


def generate_delivery_window_options_fba(tk, inbound_plan_id, shipment_id):
    plan = _open_plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    _live_shipment(shipment, ("WORKING",), "choosing a delivery window")
    now = tk.ctx.now()
    current = [row for row in tk.find("delivery_window_options", {"shipment_id": shipment["shipment_id"], "status": "OFFERED"}, order="start_date") if str(row["valid_until"]) > _stamp(now)]
    created = not current
    if created:
        for row in tk.find("delivery_window_options", {"shipment_id": shipment["shipment_id"], "status": "OFFERED"}):
            _update(tk, "delivery_window_options", row["delivery_window_option_id"], {"status": "EXPIRED"})
        first = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        for week in range(4):
            current.append(
                _insert(
    tk,
                    "delivery_window_options",
                    {"delivery_window_option_id": "dw" + _uuid(tk, "delivery_window_option"), "inbound_plan_id": plan["inbound_plan_id"], "shipment_id": shipment["shipment_id"], "start_date": _stamp(first + timedelta(days=7 * week)), "end_date": _stamp(first + timedelta(days=7 * week + 7)), "availability_type": "AVAILABLE", "valid_until": _stamp(now + timedelta(days=1)), "status": "OFFERED"},
                )
            )
    return {
        "delivery_window_options": _rows(tk, "delivery_window_options", current), "generated": created, "operation_id": _operation(tk, "generateDeliveryWindowOptions", plan["inbound_plan_id"], shipment["shipment_id"]),
        "note": ("The data holds no receiving calendar of the fulfilment centres. The options follow a fixed rule: four one-week windows starting tomorrow (UTC), valid for 24 hours. " if created else "The shipment still has valid offered windows; they are returned and no new ones are generated. ") + _ASYNC_NOTE,
    }  # fmt: skip


def confirm_delivery_window_options_fba(tk, inbound_plan_id, shipment_id, delivery_window_option_id):
    plan = _open_plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    text = _text(delivery_window_option_id, "delivery_window_option_id") or ""
    option = tk.get("delivery_window_options", text)
    if option is None or option["shipment_id"] != shipment["shipment_id"]:
        raise not_found("Delivery window option", text, shipment_id=shipment["shipment_id"])
    _live_shipment(shipment, ("WORKING",), "choosing a delivery window")
    if option["status"] != "OFFERED":
        raise invalid_transition(f"The delivery window option is {option['status']}; only an OFFERED option can be confirmed.", status=option["status"])
    if str(option["valid_until"]) < _now(tk):
        raise invalid_transition(f"The delivery window option was valid until {option['valid_until']}; generate new options.", valid_until=option["valid_until"])
    for other in tk.find("delivery_window_options", {"shipment_id": shipment["shipment_id"], "status": "CONFIRMED"}):
        _update(tk, "delivery_window_options", other["delivery_window_option_id"], {"status": "REPLACED"})
    option = _update(tk, "delivery_window_options", option["delivery_window_option_id"], {"status": "CONFIRMED"})
    updated = _update(tk, "shipments", shipment["shipment_id"], {"confirmed_need_by_date": str(option["end_date"])[:10]})
    return {
        "delivery_window_option": _row(tk, "delivery_window_options", option), "shipment": _inbound_shipment_out(tk, updated),
        "operation_id": _operation(tk, "confirmDeliveryWindowOptions", plan["inbound_plan_id"], shipment["shipment_id"]),
        "note": "The window is CONFIRMED (an earlier confirmed window of the shipment is REPLACED) and its end is the shipment's confirmed_need_by_date. " + _ASYNC_NOTE,
    }  # fmt: skip


def update_shipment_name_fba(tk, inbound_plan_id, shipment_id, name):
    plan = _open_plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    text = _text(name, "name", limit=200)
    clash = tk.db.query("SELECT shipment_id FROM shipments WHERE inbound_plan_id = :plan AND shipment_id <> :id AND LOWER(shipment_name) = LOWER(:name)", {"plan": plan["inbound_plan_id"], "id": shipment["shipment_id"], "name": text})
    if clash:
        raise conflict(f"Shipment {clash[0]['shipment_id']} of this plan already has the name {text!r}; a name must be unique within the plan.", shipment_id=clash[0]["shipment_id"])
    return {"shipment": _inbound_shipment_out(tk, _update(tk, "shipments", shipment["shipment_id"], {"shipment_name": text})), "previous_name": shipment["shipment_name"]}


def update_shipment_tracking_details_fba(tk, inbound_plan_id, shipment_id, carrier_name, tracking_number, estimated_delivery_date=None):
    plan = _plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    carrier = _text(carrier_name, "carrier_name", limit=100)
    tracking = _text(tracking_number, "tracking_number", limit=50)
    values: dict[str, Any] = {"carrier_name": carrier, "tracking_number": tracking}
    if estimated_delivery_date not in (None, ""):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(estimated_delivery_date)):
            raise validation_error("estimated_delivery_date must be a date in the form YYYY-MM-DD.", field="estimated_delivery_date", value=estimated_delivery_date)
        values["estimated_delivery_date"] = _stamp(_moment(str(estimated_delivery_date), "estimated_delivery_date"))
    if shipment["shipment_status"] in _CLOSED_SHIPMENTS:
        raise invalid_transition(f"Shipment {shipment['shipment_id']} is {shipment['shipment_status']}; its tracking details can no longer change.", shipment_status=shipment["shipment_status"])
    return {"shipment": _inbound_shipment_out(tk, _update(tk, "shipments", shipment["shipment_id"], values)), "note": "The tracking details are recorded. " + NOT_SENT}


def update_shipment_source_address_fba(tk, inbound_plan_id, shipment_id, address):
    plan = _open_plan(tk, inbound_plan_id)
    shipment = _plan_shipment(tk, plan, shipment_id)
    given = _address(address, "address", ("name", "address_line1", "city", "country_code", "postal_code", "phone_number"), ("address_line2", "company_name", "district_or_county", "email", "state_or_province_code"))
    if given.get("email"):
        _email(given["email"], "address.email")
    _live_shipment(shipment, ("WORKING",), "changing the source address")
    updated = _update(tk, "shipments", shipment["shipment_id"], {"ship_from_address": given})
    return {"shipment": _inbound_shipment_out(tk, updated), "operation_id": _operation(tk, "updateShipmentSourceAddress", plan["inbound_plan_id"], shipment["shipment_id"]), "note": _ASYNC_NOTE}


def _prep_scope(tk, msku: str, field: str) -> dict[str, Any]:
    known = _sku_known(tk, msku)
    if known is None:
        raise not_found("MSKU", msku, field=field, hint="An MSKU is one of the seller's SKUs or the MSKU of an inbound plan item.")
    return known


def set_prep_details_fba(tk, marketplaceId, mskuPrepDetails):  # noqa: N803 - published parameter names
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")["marketplace_id"]
    entries, seen = [], set()
    for index, entry in enumerate(_items(mskuPrepDetails, "mskuPrepDetails", maximum=100)):
        where = f"mskuPrepDetails[{index}]"
        entry = _obj(entry, where)
        msku = _text(entry.get("msku"), f"{where}.msku", limit=255) or ""
        if msku in seen:
            raise validation_error(f"MSKU {msku} is named twice.", field="mskuPrepDetails")
        seen.add(msku)
        _prep_scope(tk, msku, f"{where}.msku")
        category = _one_of(entry.get("prepCategory"), _PREP_CATEGORIES, f"{where}.prepCategory")
        kinds = sorted({_one_of(kind, _PREP_TYPES, f"{where}.prepTypes[{position}]") for position, kind in enumerate(_items(entry.get("prepTypes"), f"{where}.prepTypes"))})
        if "ITEM_NO_PREP" in kinds and len(kinds) > 1:
            raise validation_error("ITEM_NO_PREP cannot be combined with other prep types.", field=f"{where}.prepTypes")
        entries.append((msku, category, kinds))
    saved = []
    for msku, category, kinds in entries:
        current = tk.first("msku_prep_details", {"seller_id": _me(tk), "marketplace_id": marketplace, "msku": msku})
        if current is None:
            row = _insert(tk, "msku_prep_details", {"seller_id": _me(tk), "marketplace_id": marketplace, "msku": msku, "prep_category": category, "prep_types": kinds})
        else:
            row = _update(tk, "msku_prep_details", current["id"], {"prep_category": category, "prep_types": kinds})
        saved.append(_row(tk, "msku_prep_details", row, drop=("id", "seller_id")))
    return {"msku_prep_details": saved, "operation_id": _operation(tk, "setPrepDetails", None), "note": _ASYNC_NOTE}


def update_item_compliance_details_fba(tk, marketplace_id, msku, tax_details):
    marketplace = _marketplace(tk, marketplace_id)["marketplace_id"]
    if marketplace != INDIA_MARKETPLACE:
        raise validation_error(f"Compliance details can be saved for the India marketplace ({INDIA_MARKETPLACE}) only.", field="marketplace_id", value=marketplace)
    text = _text(msku, "msku", limit=255) or ""
    _prep_scope(tk, text, "msku")
    given = _obj(tax_details, "tax_details")
    unknown = sorted(set(given) - {"declared_value", "hsn_code", "tax_rates"})
    if unknown or not given:
        raise validation_error("tax_details takes declared_value, hsn_code and tax_rates, at least one of them.", field="tax_details", unknown=unknown)
    details: dict[str, Any] = {}
    if given.get("declared_value") is not None:
        value = _obj(given["declared_value"], "tax_details.declared_value")
        details["declared_value"] = {"amount": _money(_amount(value.get("amount"), "tax_details.declared_value.amount")), "code": _currency(value.get("code"), "tax_details.declared_value.code")}
    if given.get("hsn_code") is not None:
        details["hsn_code"] = _text(given["hsn_code"], "tax_details.hsn_code", limit=1024)
    if given.get("tax_rates") is not None:
        rates = []
        for index, rate in enumerate(_items(given["tax_rates"], "tax_details.tax_rates", minimum=0, maximum=20)):
            rate = _obj(rate, f"tax_details.tax_rates[{index}]")
            entry = {name: _amount(rate[name], f"tax_details.tax_rates[{index}].{name}") for name in ("cess_rate", "gst_rate") if rate.get(name) is not None}
            if rate.get("tax_type") is not None:
                entry["tax_type"] = _one_of(rate["tax_type"], ("CGST", "SGST", "IGST", "TOTAL_TAX"), f"tax_details.tax_rates[{index}].tax_type")
            rates.append(entry)
        details["tax_rates"] = rates
    current = tk.first("item_compliance_details", {"seller_id": _me(tk), "marketplace_id": marketplace, "msku": text})
    if current is None:
        row = _insert(tk, "item_compliance_details", {"seller_id": _me(tk), "marketplace_id": marketplace, "msku": text, "tax_details": details})
    else:
        row = _update(tk, "item_compliance_details", current["id"], {"tax_details": {**(_j(current["tax_details"], {}) or {}), **details}})
    return {"compliance_detail": _row(tk, "item_compliance_details", row, drop=("id", "seller_id")), "operation_id": _operation(tk, "updateItemComplianceDetails", None), "note": "Parts of tax_details that were not passed keep their saved value. " + _ASYNC_NOTE}


def create_marketplace_item_labels_fba(tk, marketplaceId, labelType, mskuQuantities, pageType=None, width=None, height=None, localeCode=None):  # noqa: N803 - published parameter names
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")
    kind = _one_of(labelType, ("STANDARD_FORMAT", "THERMAL_PRINTING"), "labelType")
    pages = ("A4_21", "A4_24", "A4_24_64x33", "A4_24_66x35", "A4_24_70x36", "A4_24_70x37", "A4_24i", "A4_27", "A4_40_52x29", "A4_44_48x25", "Letter_30")
    page = _one_of(pageType, pages, "pageType") if pageType is not None else None
    size = {name: _amount(value, name, minimum=25) for name, value in (("width", width), ("height", height)) if value is not None}
    if any(value > 100 for value in size.values()):
        raise validation_error("width and height are 25 to 100 millimetres.", field="width")
    if kind == "STANDARD_FORMAT" and page is None:
        raise validation_error("STANDARD_FORMAT labels need a pageType.", field="pageType")
    if kind == "THERMAL_PRINTING" and len(size) != 2:
        raise validation_error("THERMAL_PRINTING labels need width and height (in millimetres).", field="width")
    locale = _text(localeCode, "localeCode", required=False, limit=10) or (f"{marketplace['default_language_code']}" if marketplace.get("default_language_code") else None)
    labels, seen = [], set()
    for index, entry in enumerate(_items(mskuQuantities, "mskuQuantities", maximum=100)):
        entry = _obj(entry, f"mskuQuantities[{index}]")
        msku = _text(entry.get("msku"), f"mskuQuantities[{index}].msku", limit=255) or ""
        if msku in seen:
            raise validation_error(f"MSKU {msku} is named twice.", field="mskuQuantities")
        seen.add(msku)
        known = _prep_scope(tk, msku, f"mskuQuantities[{index}].msku")
        fn_sku = known["fn_sku"]
        if known["listing_id"] is not None:
            inventory = tk.first("inventory_summaries", {"listing_item_id": known["listing_id"], "marketplace_id": marketplace["marketplace_id"]})
            fn_sku = inventory["fn_sku"] if inventory else None
        labels.append({"msku": msku, "quantity": _whole(entry.get("quantity"), f"mskuQuantities[{index}].quantity", minimum=1, maximum=10000), "fn_sku": fn_sku, "asin": known["asin"], "title": known["title"], "condition": known["condition"], "barcode_value": fn_sku or known["asin"]})
    return {
        "marketplace_id": marketplace["marketplace_id"], "label_type": kind, "page_type": page, "width": size.get("width"), "height": size.get("height"), "locale_code": locale,
        "labels": labels, "total_labels": sum(label["quantity"] for label in labels), "document_downloads": [],
        "note": "The label data comes from the SKU's records (the FNSKU from its inventory record in the marketplace or its inbound plan item; where there is none the ASIN is the barcode). " + NO_FILE,
    }  # fmt: skip


# ----------------------------------------------------------------------------------- transportation
def generate_transportation_options_fba(tk, inbound_plan_id, placement_option_id, shipment_transportation_configurations):
    plan = _open_plan(tk, inbound_plan_id)
    option = _placement(tk, plan, placement_option_id, "placement_option_id")
    if option["status"] == "EXPIRED":
        raise invalid_transition(f"Placement option {option['placement_option_id']} is EXPIRED.", status=option["status"])
    if tk.first("transportation_options", {"inbound_plan_id": plan["inbound_plan_id"], "status": "CONFIRMED"}) is not None:
        raise invalid_transition("The transportation of this plan is already confirmed; no new transportation options are generated.")
    configurations, seen = [], set()
    for index, entry in enumerate(_items(shipment_transportation_configurations, "shipment_transportation_configurations")):
        where = f"shipment_transportation_configurations[{index}]"
        entry = _obj(entry, where)
        shipment = _plan_shipment(tk, plan, entry.get("shipment_id"), f"{where}.shipment_id")
        if shipment["shipment_id"] in seen:
            raise validation_error(f"Shipment {shipment['shipment_id']} is named twice.", field=where)
        seen.add(shipment["shipment_id"])
        _live_shipment(shipment, ("WORKING",), "planning its transport")
        window = _obj(entry.get("ready_to_ship_window"), f"{where}.ready_to_ship_window")
        ready = _moment(window.get("start_date_time"), f"{where}.ready_to_ship_window.start_date_time")
        if ready < tk.ctx.now():
            raise validation_error("ready_to_ship_window.start_date_time must not be in the past.", field=f"{where}.ready_to_ship_window.start_date_time")
        pallets = []
        for position, pallet in enumerate(_items(_obj(entry.get("freight_information"), f"{where}.freight_information", required=False).get("pallets"), f"{where}.freight_information.pallets", minimum=0, maximum=100)):
            pallet = _obj(pallet, f"{where}.freight_information.pallets[{position}]")
            pallets.append({"quantity": _whole(pallet.get("quantity", 1), f"{where}.freight_information.pallets[{position}].quantity", minimum=1, maximum=1000), "dimensions": pallet.get("dimensions"), "weight": pallet.get("weight"), "stackability": pallet.get("stackability")})
        configurations.append((shipment, _stamp(ready), _contact(entry.get("contact_information"), f"{where}.contact_information"), pallets))
    created = []
    for shipment, ready, contact, pallets in configurations:
        tk.delete("transportation_options", {"shipment_id": shipment["shipment_id"], "placement_option_id": option["placement_option_id"], "status": "OFFERED"})
        tk.delete("inbound_pallets", {"shipment_id": shipment["shipment_id"]})
        for pallet in pallets:
            _insert(tk, "inbound_pallets", {"pallet_id": _code(tk, "inbound_pallets", "pallet_id", "PLT", 7), "inbound_plan_id": plan["inbound_plan_id"], "shipment_id": shipment["shipment_id"], **pallet, "created_at": _now(tk)})
        created.append(
            _insert(
    tk,
                "transportation_options",
                {"transportation_option_id": "to" + _uuid(tk, "transportation_option"), "inbound_plan_id": plan["inbound_plan_id"], "placement_option_id": option["placement_option_id"], "shipment_id": shipment["shipment_id"], "shipping_mode": "FREIGHT_LTL" if pallets else "GROUND_SMALL_PARCEL", "shipping_solution": "USE_YOUR_OWN_CARRIER", "ready_to_ship_window_start": ready, "contact_information": contact, "status": "OFFERED"},
            )
        )
    return {
        "transportation_options": _rows(tk, "transportation_options", created), "operation_id": _operation(tk, "generateTransportationOptions", plan["inbound_plan_id"]),
        "note": "One option per shipment: your own carrier, as freight (LTL) when pallets are named and as small parcel otherwise. The data holds no rates of Amazon-partnered carriers, so no partnered option and no quote is offered. Earlier offered options and pallets of the same shipment are replaced. " + _ASYNC_NOTE,
    }  # fmt: skip


def confirm_transportation_options_fba(tk, inbound_plan_id, transportation_selections):
    plan = _open_plan(tk, inbound_plan_id)
    if tk.first("placement_options", {"inbound_plan_id": plan["inbound_plan_id"], "status": "ACCEPTED"}) is None:
        raise invalid_transition("A placement option of the plan must be confirmed before its transportation can be confirmed.", inbound_plan_id=plan["inbound_plan_id"])
    if tk.first("transportation_options", {"inbound_plan_id": plan["inbound_plan_id"], "status": "CONFIRMED"}) is not None:
        raise invalid_transition("The transportation of this plan is already confirmed.", inbound_plan_id=plan["inbound_plan_id"])
    chosen, seen = [], set()
    for index, entry in enumerate(_items(transportation_selections, "transportation_selections")):
        where = f"transportation_selections[{index}]"
        entry = _obj(entry, where)
        shipment = _plan_shipment(tk, plan, entry.get("shipment_id"), f"{where}.shipment_id")
        if shipment["shipment_id"] in seen:
            raise validation_error(f"Shipment {shipment['shipment_id']} is named twice.", field=where)
        seen.add(shipment["shipment_id"])
        text = _text(entry.get("transportation_option_id"), f"{where}.transportation_option_id") or ""
        option = tk.get("transportation_options", text)
        if option is None or option["shipment_id"] != shipment["shipment_id"]:
            raise not_found("Transportation option", text, shipment_id=shipment["shipment_id"])
        if option["status"] != "OFFERED":
            raise invalid_transition(f"Transportation option {text} is {option['status']}; only an OFFERED option can be confirmed.", status=option["status"])
        chosen.append((option, _contact(entry.get("contact_information"), f"{where}.contact_information")))
    confirmed = []
    for option, contact in chosen:
        for other in tk.find("transportation_options", {"shipment_id": option["shipment_id"], "status": "OFFERED"}):
            if other["transportation_option_id"] != option["transportation_option_id"]:
                _update(tk, "transportation_options", other["transportation_option_id"], {"status": "NOT_SELECTED"})
        confirmed.append(_update(tk, "transportation_options", option["transportation_option_id"], {"status": "CONFIRMED", **({"contact_information": contact} if contact else {})}))
    return {
        "transportation_options": _rows(tk, "transportation_options", confirmed), "operation_id": _operation(tk, "confirmTransportationOptions", plan["inbound_plan_id"]),
        "note": "The chosen options are CONFIRMED; no further transportation options can be generated or confirmed for this plan. " + NOT_SENT + " " + _ASYNC_NOTE,
    }  # fmt: skip


# ------------------------------------------------------------------------------ self-ship appointments
def generate_self_ship_appointment_slots_fba(tk, inboundPlanId, shipmentId, desiredStartDate=None, desiredEndDate=None):  # noqa: N803 - published parameter names
    plan, shipment, marketplace = _self_ship(tk, inboundPlanId, shipmentId, "inboundPlanId", "shipmentId")
    _live_shipment(shipment, ("WORKING", "SHIPPED"), "booking a drop-off appointment")
    now = tk.ctx.now()
    start = _moment(desiredStartDate, "desiredStartDate") if desiredStartDate not in (None, "") else now + timedelta(days=1)
    end = _moment(desiredEndDate, "desiredEndDate") if desiredEndDate not in (None, "") else start + timedelta(days=7)
    if end <= start or end <= now:
        raise validation_error("desiredEndDate must be after desiredStartDate and in the future.", field="desiredEndDate")
    if end - start > timedelta(days=14):
        raise validation_error("The period may span at most 14 days.", field="desiredEndDate")
    hours = next(iter(_active(tk, "fulfillment_service_levels", {"marketplace_id": marketplace["marketplace_id"]})), None)
    used = {row["slot_id"] for row in tk.find("self_ship_appointments", {"shipment_id": shipment["shipment_id"]})}
    for row in tk.find("self_ship_appointment_slots", {"shipment_id": shipment["shipment_id"]}):
        if row["slot_id"] not in used:
            tk.delete("self_ship_appointment_slots", {"slot_id": row["slot_id"]})
    slots = []
    if hours is not None:
        sign, clock = (-1 if str(hours["timezone_offset"]).startswith("-") else 1), str(hours["timezone_offset"]).lstrip("+-").split(":")
        offset = sign * timedelta(hours=int(clock[0]), minutes=int(clock[1]) if len(clock) > 1 else 0)
        day = (start + offset).replace(hour=0, minute=0, second=0, microsecond=0)
        while day - offset < end and len(slots) < 14:
            opens, closes = day + timedelta(hours=int(hours["business_start_hour"])) - offset, day + timedelta(hours=int(hours["business_end_hour"])) - offset
            if (_flag(hours["weekend_processing"]) or day.weekday() < 5) and opens >= max(start, now) and closes <= end:
                slots.append(_insert(tk, "self_ship_appointment_slots", {"slot_id": "sl" + _uuid(tk, "self_ship_slot"), "inbound_plan_id": plan["inbound_plan_id"], "shipment_id": shipment["shipment_id"], "start_time": _stamp(opens), "end_time": _stamp(closes), "expires_at": _stamp(now + timedelta(days=1)), "created_at": _now(tk)}))
            day += timedelta(days=1)
        note = f"One slot per day in the period: the business hours of the marketplace's fulfilment service level ({hours['business_start_hour']}:00-{hours['business_end_hour']}:00, UTC{hours['timezone_offset']}), " + ("weekends included" if _flag(hours["weekend_processing"]) else "weekdays only") + ". Slots can be booked for 24 hours. Slots generated before are replaced."
    else:
        note = f"No slots: marketplace {marketplace['marketplace_id']} has no fulfilment service level on record, so there are no business hours from which slots could be derived."
    return {"slots": _rows(tk, "self_ship_appointment_slots", slots), "total": len(slots), "operation_id": _operation(tk, "generateSelfShipAppointmentSlots", plan["inbound_plan_id"], shipment["shipment_id"]), "note": note + " " + _ASYNC_NOTE}


def schedule_self_ship_appointment_fba(tk, inbound_plan_id, shipment_id, slot_id, reasonComment=None):  # noqa: N803 - published parameter name
    plan, shipment, _ = _self_ship(tk, inbound_plan_id, shipment_id)
    reason = _one_of(reasonComment, _APPOINTMENT_REASONS, "reasonComment") if reasonComment is not None else None
    text = _text(slot_id, "slot_id") or ""
    slot = tk.get("self_ship_appointment_slots", text)
    if slot is None or slot["shipment_id"] != shipment["shipment_id"]:
        raise not_found("Self-ship appointment slot", text, shipment_id=shipment["shipment_id"])
    _live_shipment(shipment, ("WORKING", "SHIPPED"), "booking a drop-off appointment")
    now = _now(tk)
    if str(slot["expires_at"]) < now or str(slot["start_time"]) <= now:
        raise invalid_transition("The slot can no longer be booked (it has expired or already begun); generate new slots.", expires_at=slot["expires_at"], start_time=slot["start_time"])
    current = tk.first("self_ship_appointments", {"shipment_id": shipment["shipment_id"], "status": "SCHEDULED"})
    values = {"slot_id": slot["slot_id"], "start_time": slot["start_time"], "end_time": slot["end_time"], "reason_comment": reason}
    if current is None:
        appointment = _insert(tk, "self_ship_appointments", {"inbound_plan_id": plan["inbound_plan_id"], "shipment_id": shipment["shipment_id"], "status": "SCHEDULED", **values})
    else:
        if current["slot_id"] == slot["slot_id"]:
            raise conflict("The shipment's appointment is already in this slot.", appointment_id=current["appointment_id"])
        if reason is None:
            raise validation_error("The shipment already has an appointment; moving it to another slot needs a reasonComment.", field="reasonComment", appointment_id=current["appointment_id"])
        appointment = _update(tk, "self_ship_appointments", current["appointment_id"], values)
    return {"appointment": _row(tk, "self_ship_appointments", appointment), "rescheduled": current is not None, "note": "The appointment is recorded. " + NOT_SENT}


def cancel_self_ship_appointment_fba(tk, inbound_plan_id, shipment_id, reason_comment=None):
    _, shipment, _ = _self_ship(tk, inbound_plan_id, shipment_id)
    reason = _one_of(reason_comment, _APPOINTMENT_REASONS, "reason_comment") if reason_comment is not None else None
    current = tk.first("self_ship_appointments", {"shipment_id": shipment["shipment_id"], "status": "SCHEDULED"})
    if current is None:
        raise invalid_transition(f"Shipment {shipment['shipment_id']} has no scheduled self-ship appointment to cancel.", shipment_id=shipment["shipment_id"])
    appointment = _update(tk, "self_ship_appointments", current["appointment_id"], {"status": "CANCELLED", **({"reason_comment": reason} if reason else {})})
    return {"appointment": _row(tk, "self_ship_appointments", appointment), "note": "The appointment is CANCELLED. " + NOT_SENT}


# ======================================================================================================
# Multi-channel fulfilment (fulfilment orders that Amazon ships from the seller's stock)
# ======================================================================================================
_MCF_STATUS = {"New": "NEW", "Received": "RECEIVED", "Planning": "PLANNING", "Processing": "PROCESSING", "Cancelled": "CANCELLED", "Complete": "COMPLETE", "CompletePartialled": "COMPLETE_PARTIALLED", "Unfulfillable": "UNFULFILLABLE", "Invalid": "INVALID"}
_MCF_FINAL = ("CANCELLED", "COMPLETE", "COMPLETE_PARTIALLED", "UNFULFILLABLE", "INVALID")
_MCF_CANCELLABLE = ("NEW", "RECEIVED", "PLANNING")
_MCF_SPEEDS = ("Standard", "Expedited", "Priority", "ScheduledDelivery")
_MCF_POLICIES = ("FillOrKill", "FillAll", "FillAllAvailable")
_NO_FEATURES = "The account data lists no Multi-Channel Fulfillment features (such as blank boxes or blocking a carrier), so none is available and no SKU is eligible for one."
# The data holds no table of return reasons; these are the reason codes of the fulfilment API itself.
_RETURN_REASONS = (
    ("UNWANTED_ITEM", "The recipient no longer wants the item."),
    ("ORDERED_WRONG_ITEM", "The recipient ordered the wrong item."),
    ("FOUND_BETTER_PRICE", "The recipient found a better price elsewhere."),
    ("MISSED_ESTIMATED_DELIVERY", "The item arrived after the estimated delivery date."),
    ("DEFECTIVE", "The item is defective or does not work."),
    ("QUALITY_UNACCEPTABLE", "The quality of the item is not acceptable."),
    ("NOT_AS_DESCRIBED", "The item differs from its description."),
    ("MISSING_PARTS", "Parts or accessories are missing."),
    ("DAMAGED_BY_CARRIER", "The item was damaged in transit."),
    ("DAMAGED_BY_FC", "The item was damaged in the fulfilment centre."),
    ("SWITCHEROO", "A different item than the one ordered was delivered."),
    ("NO_REASON_GIVEN", "The recipient gave no reason."),
)


def _active(tk, table: str, where: dict[str, Any], order: str = "id") -> list[dict[str, Any]]:
    """The rows of a configuration table that are switched on (the flag is stored as text or as 0/1)."""
    return [row for row in tk.find(table, where, order=order) if _flag(row.get("is_active")) is not False]


def _ffo(tk, order_id: Any, field: str = "seller_fulfillment_order_id") -> dict[str, Any]:
    return tk.require("fulfillment_orders", _text(order_id, field), label="Fulfillment order")


def _ffo_items(tk, order_id: str) -> list[dict[str, Any]]:
    return tk.find("fulfillment_order_items", {"seller_fulfillment_order_id": order_id}, order="id")


def _ffo_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    order_id = row["seller_fulfillment_order_id"]
    shipments = []
    for shipment in tk.find("fulfillment_shipments", {"seller_fulfillment_order_id": order_id}, order="id"):
        shown = _row(tk, "fulfillment_shipments", shipment, drop=("id",)) or {}
        shown["packages"] = [
            {name: package[name] for name in ("package_number", "carrier_code", "tracking_number", "ship_date", "estimated_arrival_date", "package_status")}
            for package in tk.find("fulfillment_packages", {"amazon_shipment_id": shipment["amazon_shipment_id"]}, order="package_number")
        ]
        shipments.append(shown)
    return {
        "fulfillment_order": _row(tk, "fulfillment_orders", row),
        "fulfillment_order_items": _rows(tk, "fulfillment_order_items", _ffo_items(tk, order_id), drop=("id",)),
        "fulfillment_shipments": shipments,
        "return_items": _rows(tk, "fulfillment_returns", tk.find("fulfillment_returns", {"seller_fulfillment_order_id": order_id}, order="id"), drop=("id",)),
    }


def _mcf_money(value: Any, field: str) -> dict[str, Any] | None:
    if value is None:
        return None
    given = _obj(value, field)
    return {"currency_code": _currency(given.get("currency_code", given.get("currencyCode")), f"{field}.currency_code"), "value": _money(_amount(given.get("value"), f"{field}.value"))}


def _mcf_address(value: Any, field: str) -> dict[str, Any]:
    given = _address(value, field, ("name", "address_line1", "state_or_region", "postal_code", "country_code"), ("address_line2", "address_line3", "city", "district_or_county", "phone"))
    stored = {"name": given["name"], "address_line1": given["address_line1"]}
    for name in ("address_line2", "address_line3", "city", "district_or_county"):
        if given.get(name):
            stored[name] = given[name]
    stored.update({"state_or_province_code": given["state_or_region"], "postal_code": given["postal_code"], "country_code": given["country_code"]})
    if given.get("phone"):
        stored["phone"] = given["phone"]
    return stored


def _mcf_emails(value: Any, field: str) -> list[str] | None:
    if value is None:
        return None
    return [_email(entry, f"{field}[{index}]") for index, entry in enumerate(_items(value, field, minimum=0, maximum=20))]


def _mcf_features(value: Any, field: str) -> list[dict[str, Any]] | None:
    if value is None:
        return None
    constraints = []
    for index, entry in enumerate(_items(value, field, minimum=0, maximum=20)):
        entry = _obj(entry, f"{field}[{index}]")
        name = _text(entry.get("feature_name", entry.get("featureName")), f"{field}[{index}].feature_name", limit=100)
        policy = _one_of(entry.get("feature_fulfillment_policy", entry.get("featureFulfillmentPolicy")) or "NotRequired", ("Required", "NotRequired"), f"{field}[{index}].feature_fulfillment_policy")
        if policy == "Required":
            raise validation_error(f"Feature {name} cannot be required. {_NO_FEATURES}", field=f"{field}[{index}].feature_name", value=name)
        constraints.append({"feature_name": name, "feature_fulfillment_policy": policy})
    return constraints


def _stock(tk, listing: dict[str, Any], marketplace_id: str) -> dict[str, Any] | None:
    return tk.first("inventory_summaries", {"listing_item_id": listing["id"], "marketplace_id": marketplace_id})


def _mcf_timing(tk, marketplace_id: str) -> dict[str, Any]:
    """What the data says about when an order placed now in a marketplace ships and arrives."""
    levels = _active(tk, "fulfillment_service_levels", {"marketplace_id": marketplace_id})
    configurations = tk.find("shipping_configurations", {"seller_id": _me(tk), "marketplace_id": marketplace_id}, order="CASE fulfillment_channel WHEN 'AFN' THEN 0 ELSE 1 END, id")
    timing: dict[str, Any] = {"ship_date": None, "earliest_arrival_date": None, "latest_arrival_date": None, "ship_from_country": configurations[0]["ship_from_country"] if configurations else None, "basis": []}
    ships = tk.ctx.now()
    if levels:
        level = levels[0]
        sign, clock = (-1 if str(level["timezone_offset"]).startswith("-") else 1), str(level["timezone_offset"]).lstrip("+-").split(":")
        offset = sign * timedelta(hours=int(clock[0]), minutes=int(clock[1]) if len(clock) > 1 else 0)
        local = ships + offset
        day = local.replace(hour=0, minute=0, second=0, microsecond=0)
        if local.hour >= int(level["order_cutoff_hour"]):
            day += timedelta(days=1)
        while not _flag(level["weekend_processing"]) and day.weekday() >= 5:
            day += timedelta(days=1)
        ships = day + timedelta(hours=int(level["order_cutoff_hour"])) - offset
        timing["ship_date"] = _stamp(ships)
        timing["basis"].append(f"ships at the next order cut-off of the marketplace's service level ({level['order_cutoff_hour']}:00, UTC{level['timezone_offset']}, " + ("weekends included" if _flag(level["weekend_processing"]) else "weekdays only") + ")")
    else:
        timing["basis"].append("the marketplace has no fulfilment service level on record, so no ship date is known")
    if configurations and timing["ship_date"]:
        timing["earliest_arrival_date"] = _stamp(ships + timedelta(hours=int(configurations[0]["minimum_hours"])))
        timing["latest_arrival_date"] = _stamp(ships + timedelta(hours=int(configurations[0]["maximum_hours"])))
        timing["basis"].append(f"arrives {configurations[0]['minimum_hours']} to {configurations[0]['maximum_hours']} hours later (the seller's {configurations[0]['fulfillment_channel']} shipping configuration in the marketplace)")
    elif not configurations:
        timing["basis"].append("the seller has no shipping configuration in the marketplace, so no arrival dates are known")
    return timing


def _mcf_fees(tk, marketplace_id: str, units: int) -> dict[str, Any] | None:
    """The fulfilment fees of an order, from the marketplace's fee configuration (None when it has none)."""
    configurations = _active(tk, "fulfillment_fee_configurations", {"marketplace_id": marketplace_id})
    if not configurations:
        return None
    fees = configurations[0]
    levels = _active(tk, "fulfillment_service_levels", {"marketplace_id": marketplace_id})
    weight = round(units * float(levels[0]["default_item_weight_value"]), 3) if levels and levels[0]["default_item_weight_value"] is not None else None
    parts = {"base_fulfillment_fee": _money(fees["base_fulfillment_fee"]), "packaging_fee": _money(fees["packaging_fee"]), "handling_fee": _money(fees["handling_fee"]), "weight_fee": _money(float(fees["weight_fee_per_unit"]) * weight) if weight is not None else None}
    return {
        "currency_code": fees["currency_code"], **parts, "total": _money(sum(value for value in parts.values() if value is not None)),
        "estimated_shipping_weight": {"value": weight, "unit": levels[0]["default_weight_unit"]} if weight is not None else None,
        "basis": "base, packaging and handling fee of the marketplace's fee configuration, plus its weight fee per unit of weight on the default item weight of the service level" + ("" if weight is not None else " (no default weight on record, so no weight fee)"),
    }  # fmt: skip


def create_fulfillment_order(
    tk, seller_fulfillment_order_id, displayable_order_id, displayable_order_date, displayable_order_comment, shipping_speed_category, destination_address, items,
    marketplace_id=None, delivery_window=None, delivery_preferences=None, fulfillment_action=None, fulfillment_policy=None, cod_settings=None, ship_from_country_code=None,
    notification_emails=None, feature_constraints=None, payment_information=None,
):  # fmt: skip
    order_id = _text(seller_fulfillment_order_id, "seller_fulfillment_order_id", limit=40) or ""
    if tk.get("fulfillment_orders", order_id) is not None:
        raise conflict(f"Fulfillment order {order_id} already exists.", seller_fulfillment_order_id=order_id)
    speed = _one_of(shipping_speed_category, _MCF_SPEEDS, "shipping_speed_category")
    action = _one_of(fulfillment_action or "Ship", ("Ship", "Hold"), "fulfillment_action")
    policy = _one_of(fulfillment_policy or "FillOrKill", _MCF_POLICIES, "fulfillment_policy")
    address = _mcf_address(destination_address, "destination_address")
    window = None
    if delivery_window is not None:
        given = _obj(delivery_window, "delivery_window")
        start, end = _moment(given.get("start_date"), "delivery_window.start_date"), _moment(given.get("end_date"), "delivery_window.end_date")
        if end <= start or start < tk.ctx.now():
            raise validation_error("delivery_window must lie in the future and end after it starts.", field="delivery_window")
        window = {"start": _stamp(start), "end": _stamp(end)}
    if speed == "ScheduledDelivery" and window is None:
        raise validation_error("A ScheduledDelivery order needs a delivery_window.", field="delivery_window")
    cod = None
    if cod_settings is not None:
        given = _obj(cod_settings, "cod_settings")
        if not isinstance(given.get("is_cod_required"), bool):
            raise validation_error("cod_settings.is_cod_required must be true or false.", field="cod_settings.is_cod_required")
        cod = {"is_cod_required": given["is_cod_required"], **{name: _mcf_money(given[name], f"cod_settings.{name}") for name in ("cod_charge", "cod_charge_tax", "shipping_charge", "shipping_charge_tax") if given.get(name) is not None}}
    preferences = _obj(delivery_preferences, "delivery_preferences", required=False) or None
    payments = []
    for index, entry in enumerate(_items(payment_information, "payment_information", minimum=0) if payment_information is not None else []):
        entry = _obj(entry, f"payment_information[{index}]")
        payments.append({"payment_transaction_id": _text(entry.get("payment_transaction_id"), f"payment_information[{index}].payment_transaction_id"), "payment_mode": _text(entry.get("payment_mode"), f"payment_information[{index}].payment_mode"), "payment_date": _when(entry.get("payment_date"), f"payment_information[{index}].payment_date")})
    lines, seen = [], set()
    for index, entry in enumerate(_items(items, "items", maximum=100)):
        where = f"items[{index}]"
        entry = _obj(entry, where)
        item_id = _text(entry.get("seller_fulfillment_order_item_id"), f"{where}.seller_fulfillment_order_item_id", limit=50) or ""
        if item_id in seen:
            raise validation_error(f"seller_fulfillment_order_item_id {item_id} is used twice.", field=f"{where}.seller_fulfillment_order_item_id")
        seen.add(item_id)
        lines.append({
            "listing": _listing(tk, entry.get("seller_sku"), f"{where}.seller_sku"), "seller_fulfillment_order_item_id": item_id, "quantity": _whole(entry.get("quantity"), f"{where}.quantity", minimum=1),
            "gift_message": _text(entry.get("gift_message"), f"{where}.gift_message", required=False, limit=512), "displayable_comment": _text(entry.get("displayable_comment"), f"{where}.displayable_comment", required=False, limit=250),
            "fulfillment_network_sku": _text(entry.get("fulfillment_network_sku"), f"{where}.fulfillment_network_sku", required=False, limit=50),
            **{name: _mcf_money(entry.get(name), f"{where}.{name}") for name in ("per_unit_declared_value", "per_unit_price", "per_unit_tax")},
        })  # fmt: skip
    if marketplace_id not in (None, ""):
        marketplace = _marketplace(tk, marketplace_id)["marketplace_id"]
    else:
        stocked = [{row["marketplace_id"] for row in tk.find("inventory_summaries", {"listing_item_id": line["listing"]["id"]})} for line in lines]
        candidates = sorted(set.intersection(*stocked))
        if len(candidates) != 1:
            raise validation_error("marketplace_id is needed: without it the order is placed in the one marketplace that holds stock of every item, and here " + (f"{len(candidates)} marketplaces do." if candidates else "no marketplace does."), field="marketplace_id", marketplaces_with_stock=candidates)
        marketplace = candidates[0]
    if marketplace == INDIA_MARKETPLACE and not payments:
        raise validation_error("payment_information is required for an order in the India marketplace.", field="payment_information")
    short = []
    for line in lines:
        stock = _stock(tk, line["listing"], marketplace)
        if stock is None:
            raise validation_error(f"SKU {line['listing']['sku']} has no inventory record in marketplace {marketplace}, so Amazon cannot ship it from there.", field="items", seller_sku=line["listing"]["sku"], marketplace_id=marketplace)
        line["unfulfillable_quantity"] = max(0, line["quantity"] - int(stock["total_quantity"] or 0))
        line["fulfillment_network_sku"] = line["fulfillment_network_sku"] or stock["fn_sku"]
        if line["unfulfillable_quantity"]:
            short.append({"seller_sku": line["listing"]["sku"], "ordered": line["quantity"], "in_stock": int(stock["total_quantity"] or 0)})
    if short and policy == "FillOrKill":
        raise conflict("The order cannot be filled completely and its policy is FillOrKill, so it was not created. Order less, add stock, or use FillAll / FillAllAvailable.", short_items=short, marketplace_id=marketplace)
    order = _insert(tk, "fulfillment_orders", {
        "seller_fulfillment_order_id": order_id, "marketplace_id": marketplace, "displayable_order_id": _text(displayable_order_id, "displayable_order_id", limit=40), "displayable_order_date": _when(displayable_order_date, "displayable_order_date"),
        "displayable_order_comment": _text(displayable_order_comment, "displayable_order_comment", limit=750), "shipping_speed_category": speed, "delivery_window": window, "destination_address": address, "fulfillment_action": action, "fulfillment_policy": policy,
        "cod_settings": cod, "ship_from_country_code": _country(ship_from_country_code, "ship_from_country_code") if ship_from_country_code not in (None, "") else None, "fulfillment_order_status": "RECEIVED", "status_updated_date": _now(tk),
        "notification_emails": _mcf_emails(notification_emails, "notification_emails"), "feature_constraints": _mcf_features(feature_constraints, "feature_constraints"), "delivery_preferences": preferences,
    })  # fmt: skip
    for line in lines:
        listing = line.pop("listing")
        _insert(tk, "fulfillment_order_items", {"seller_fulfillment_order_id": order_id, "seller_sku": listing["sku"], "cancelled_quantity": 0, **line})
    note = "The order is recorded with the status RECEIVED" + (" and is on hold until it is updated with the action Ship" if action == "Hold" else "") + ". Stock is checked against the SKU's inventory record but not reserved or reduced, and no shipment is created: Amazon's fulfilment does not run here. " + NOT_SENT
    if short:
        note += " Units beyond the stock on record are entered as unfulfillable_quantity."
    if payments:
        note += " payment_information was checked but is not kept: a fulfilment order has no place for it."
    return {**_ffo_out(tk, order), "note": note}


def get_fulfillment_order(tk, seller_fulfillment_order_id):
    return _ffo_out(tk, _ffo(tk, seller_fulfillment_order_id))


def list_all_fulfillment_orders(tk, query_start_date=None, next_token=None):
    if next_token not in (None, ""):
        if query_start_date not in (None, ""):
            raise validation_error("next_token must be the only argument: it already carries the start date of the list it continues.", field="next_token")
        state = _unpack(next_token, "next_token")
    else:
        state = {"offset": 0, "since": _when(query_start_date, "query_start_date") if query_start_date not in (None, "") else None}
    rows = tk.db.query("SELECT * FROM fulfillment_orders WHERE status_updated_date >= :since ORDER BY status_updated_date DESC, seller_fulfillment_order_id", {"since": state.get("since") or ""})
    offset, size = state["offset"], 20
    chunk = rows[offset : offset + size]
    following = _pack({**state, "offset": offset + size}) if offset + size < len(rows) else None
    return {"fulfillment_orders": _rows(tk, "fulfillment_orders", chunk), "pagination": {"next_token": following, "count": len(chunk), "total": len(rows)}, "query_start_date": state.get("since")}


def cancel_fulfillment_order(tk, seller_fulfillment_order_id):
    order = _ffo(tk, seller_fulfillment_order_id)
    if order["fulfillment_order_status"] not in _MCF_CANCELLABLE:
        raise invalid_transition(f"Fulfillment order {order['seller_fulfillment_order_id']} is {order['fulfillment_order_status']}; it can be cancelled only while it is NEW, RECEIVED or PLANNING.", status=order["fulfillment_order_status"])
    cancelled = []
    for shipment in tk.find("fulfillment_shipments", {"seller_fulfillment_order_id": order["seller_fulfillment_order_id"], "shipment_status": "PENDING"}, order="id"):
        _update(tk, "fulfillment_shipments", shipment["id"], {"shipment_status": "CANCELLED"})
        cancelled.append(shipment["amazon_shipment_id"])
    for item in _ffo_items(tk, order["seller_fulfillment_order_id"]):
        _update(tk, "fulfillment_order_items", item["id"], {"cancelled_quantity": item["quantity"]})
    updated = _update(tk, "fulfillment_orders", order["seller_fulfillment_order_id"], {"fulfillment_order_status": "CANCELLED", "status_updated_date": _now(tk)})
    return {**_ffo_out(tk, updated), "previous_status": order["fulfillment_order_status"], "cancelled_shipment_ids": cancelled, "note": "The order, its items and its shipments that were still PENDING are cancelled."}


def update_fulfillment_order(
    tk, seller_fulfillment_order_id, marketplace_id=None, displayable_order_id=None, displayable_order_date=None, displayable_order_comment=None, shipping_speed_category=None,
    destination_address=None, fulfillment_action=None, fulfillment_policy=None, ship_from_country_code=None, notification_emails=None, feature_constraints=None, items=None,
):  # fmt: skip
    order = _ffo(tk, seller_fulfillment_order_id)
    order_id = order["seller_fulfillment_order_id"]
    changes: dict[str, Any] = {}
    if marketplace_id is not None:
        changes["marketplace_id"] = _marketplace(tk, marketplace_id)["marketplace_id"]
    if displayable_order_id is not None:
        changes["displayable_order_id"] = _text(displayable_order_id, "displayable_order_id", limit=40)
    if displayable_order_date is not None:
        changes["displayable_order_date"] = _when(displayable_order_date, "displayable_order_date")
    if displayable_order_comment is not None:
        changes["displayable_order_comment"] = _text(displayable_order_comment, "displayable_order_comment", limit=750)
    if shipping_speed_category is not None:
        changes["shipping_speed_category"] = _one_of(shipping_speed_category, _MCF_SPEEDS, "shipping_speed_category")
        if changes["shipping_speed_category"] == "ScheduledDelivery" and not order["delivery_window"]:
            raise validation_error("The order has no delivery window, and this tool cannot set one; ScheduledDelivery is not possible.", field="shipping_speed_category")
    if destination_address is not None:
        changes["destination_address"] = _mcf_address(destination_address, "destination_address")
    if fulfillment_action is not None:
        changes["fulfillment_action"] = _one_of(fulfillment_action, ("Ship", "Hold"), "fulfillment_action")
    if fulfillment_policy is not None:
        changes["fulfillment_policy"] = _one_of(fulfillment_policy, _MCF_POLICIES, "fulfillment_policy")
    if ship_from_country_code is not None:
        changes["ship_from_country_code"] = _country(ship_from_country_code, "ship_from_country_code")
    if notification_emails is not None:
        changes["notification_emails"] = _mcf_emails(notification_emails, "notification_emails")
    if feature_constraints is not None:
        changes["feature_constraints"] = _mcf_features(feature_constraints, "feature_constraints")
    current = {item["seller_fulfillment_order_item_id"]: item for item in _ffo_items(tk, order_id)}
    edits, seen = [], set()
    for index, entry in enumerate(_items(items, "items", minimum=0, maximum=100) if items is not None else []):
        where = f"items[{index}]"
        entry = _obj(entry, where)
        item_id = _text(entry.get("seller_fulfillment_order_item_id"), f"{where}.seller_fulfillment_order_item_id", limit=50) or ""
        if item_id in seen:
            raise validation_error(f"seller_fulfillment_order_item_id {item_id} is named twice.", field=f"{where}.seller_fulfillment_order_item_id")
        seen.add(item_id)
        values: dict[str, Any] = {"quantity": _whole(entry.get("quantity"), f"{where}.quantity", minimum=1)}
        for name, limit in (("gift_message", 512), ("displayable_comment", 250), ("fulfillment_network_sku", 50), ("order_item_disposition", 50)):
            if entry.get(name) is not None:
                values[name] = _text(entry[name], f"{where}.{name}", limit=limit)
        for name in ("per_unit_declared_value", "per_unit_price", "per_unit_tax"):
            if entry.get(name) is not None:
                values[name] = _mcf_money(entry[name], f"{where}.{name}")
        existing = current.get(item_id)
        if existing is not None:
            if entry.get("seller_sku") not in (None, "", existing["seller_sku"]):
                raise validation_error(f"Item {item_id} of the order is SKU {existing['seller_sku']}; the SKU of an item cannot be changed.", field=f"{where}.seller_sku")
        else:
            if entry.get("seller_sku") in (None, ""):
                raise validation_error(f"{item_id} is not an item of the order; adding it as a new item needs its seller_sku.", field=f"{where}.seller_sku", items_of_the_order=sorted(current))
            values.update({"seller_fulfillment_order_id": order_id, "seller_fulfillment_order_item_id": item_id, "seller_sku": _listing(tk, entry["seller_sku"], f"{where}.seller_sku")["sku"], "cancelled_quantity": 0, "unfulfillable_quantity": 0})
        edits.append((existing, values))
    if not changes and not edits:
        raise validation_error("Nothing to update: pass at least one value to change.", field="seller_fulfillment_order_id")
    if order["fulfillment_order_status"] in _MCF_FINAL:
        raise invalid_transition(f"Fulfillment order {order_id} is {order['fulfillment_order_status']} and can no longer be updated.", status=order["fulfillment_order_status"])
    if order["fulfillment_action"] != "Hold":
        raise invalid_transition(f"Fulfillment order {order_id} is not on hold (its action is {order['fulfillment_action']}); only an order on hold can be updated.", fulfillment_action=order["fulfillment_action"])
    for existing, values in edits:
        if existing is not None:
            _update(tk, "fulfillment_order_items", existing["id"], values)
        else:
            _insert(tk, "fulfillment_order_items", values)
    updated = _update(tk, "fulfillment_orders", order_id, changes) if changes else _update(tk, "fulfillment_orders", order_id, {})
    note = "Values that were not passed are unchanged; items that were not named stay in the order."
    if changes.get("fulfillment_action") == "Ship":
        note += " The hold is released: the order may now ship, and it can no longer be updated. " + NOT_SENT
    return {**_ffo_out(tk, updated), "updated_fields": sorted(changes), "updated_items": [values.get("seller_fulfillment_order_item_id") or existing["seller_fulfillment_order_item_id"] for existing, values in edits], "note": note}


def submit_fulfillment_order_status_update(tk, seller_fulfillment_order_id, fulfillment_order_status):
    order = _ffo(tk, seller_fulfillment_order_id)
    status = _MCF_STATUS[_one_of(fulfillment_order_status, tuple(_MCF_STATUS), "fulfillment_order_status")]
    if order["fulfillment_order_status"] == status:
        raise invalid_transition(f"Fulfillment order {order['seller_fulfillment_order_id']} already has the status {status}.", status=status)
    updated = _update(tk, "fulfillment_orders", order["seller_fulfillment_order_id"], {"fulfillment_order_status": status, "status_updated_date": _now(tk)})
    return {
        "fulfillment_order": _row(tk, "fulfillment_orders", updated), "previous_status": order["fulfillment_order_status"],
        "note": f"This is the test operation that forces a status: the order is now {status} (statuses are stored in capitals). Its items, shipments and packages are not touched.",
    }  # fmt: skip


def list_return_reason_codes(tk, seller_sku, marketplace_id=None, seller_fulfillment_order_id=None, language=None):
    sku = _text(seller_sku, "seller_sku", limit=50) or ""
    if marketplace_id in (None, "") and seller_fulfillment_order_id in (None, ""):
        raise validation_error("Pass marketplace_id or seller_fulfillment_order_id (or both).", field="marketplace_id")
    marketplace = _marketplace(tk, marketplace_id)["marketplace_id"] if marketplace_id not in (None, "") else None
    if seller_fulfillment_order_id not in (None, ""):
        order = _ffo(tk, seller_fulfillment_order_id)
        if not any(item["seller_sku"] == sku for item in _ffo_items(tk, order["seller_fulfillment_order_id"])):
            raise not_found("Item with SKU", sku, seller_fulfillment_order_id=order["seller_fulfillment_order_id"])
        marketplace = marketplace or order["marketplace_id"]
    else:
        _listing(tk, sku, "seller_sku")
    wanted = _text(language, "language", required=False, limit=20)
    english = wanted is None or wanted.lower().startswith("en")
    return {
        "seller_sku": sku, "marketplace_id": marketplace,
        "reason_code_details": [{"return_reason_code": code, "description": description, "translated_description": description if english else None} for code, description in _RETURN_REASONS],
        "note": "The data holds no table of return reasons: these are the reason codes of the fulfilment API itself, the same for every SKU and marketplace." + ("" if english else f" No translation into {wanted} is available; the descriptions are in English."),
    }  # fmt: skip


def create_fulfillment_return(tk, seller_fulfillment_order_id, items):
    order = _ffo(tk, seller_fulfillment_order_id)
    order_id = order["seller_fulfillment_order_id"]
    own = {item["seller_fulfillment_order_item_id"]: item for item in _ffo_items(tk, order_id)}
    shipments = {row["amazon_shipment_id"]: row for row in tk.find("fulfillment_shipments", {"seller_fulfillment_order_id": order_id})}
    codes = tuple(code for code, _ in _RETURN_REASONS)
    lines, seen = [], set()
    for index, entry in enumerate(_items(items, "items", maximum=100)):
        where = f"items[{index}]"
        entry = _obj(entry, where)
        return_id = _text(entry.get("seller_return_item_id"), f"{where}.seller_return_item_id", limit=80) or ""
        item_id = _text(entry.get("seller_fulfillment_order_item_id"), f"{where}.seller_fulfillment_order_item_id", limit=50) or ""
        shipment_id = _text(entry.get("amazon_shipment_id"), f"{where}.amazon_shipment_id") or ""
        reason = _one_of(entry.get("return_reason_code"), codes, f"{where}.return_reason_code")
        if item_id not in own:
            raise not_found("Item of the fulfillment order", item_id, seller_fulfillment_order_id=order_id)
        if shipment_id not in shipments:
            raise not_found("Shipment of the fulfillment order", shipment_id, seller_fulfillment_order_id=order_id)
        if return_id in seen or tk.first("fulfillment_returns", {"seller_return_item_id": return_id}) is not None:
            raise conflict(f"seller_return_item_id {return_id} is already in use.", seller_return_item_id=return_id)
        seen.add(return_id)
        lines.append({"seller_return_item_id": return_id, "seller_fulfillment_order_item_id": item_id, "amazon_shipment_id": shipment_id, "return_reason_code": reason, "return_comment": _text(entry.get("return_comment"), f"{where}.return_comment", required=False, limit=1000)})
    if order["fulfillment_order_status"] not in ("COMPLETE", "COMPLETE_PARTIALLED"):
        raise invalid_transition(f"Fulfillment order {order_id} is {order['fulfillment_order_status']}; items can be returned only from an order that is COMPLETE or COMPLETE_PARTIALLED.", status=order["fulfillment_order_status"])
    for line in lines:
        if shipments[line["amazon_shipment_id"]]["shipment_status"] != "SHIPPED":
            raise invalid_transition(f"Shipment {line['amazon_shipment_id']} is {shipments[line['amazon_shipment_id']]['shipment_status']}; only items of a SHIPPED shipment can be returned.", shipment_status=shipments[line["amazon_shipment_id"]]["shipment_status"])
    authorization = _code(tk, "fulfillment_returns", "return_authorization_id", "RMA", 7)
    saved = [_insert(tk, "fulfillment_returns", {"seller_fulfillment_order_id": order_id, **line, "return_authorization_id": authorization, "status": "New"}) for line in lines]
    centres = sorted({shipments[line["amazon_shipment_id"]]["fulfillment_center_id"] for line in lines if shipments[line["amazon_shipment_id"]]["fulfillment_center_id"]})
    return {
        "return_items": _rows(tk, "fulfillment_returns", saved, drop=("id",)),
        "return_authorizations": [{"return_authorization_id": authorization, "fulfillment_center_ids": centres, "seller_fulfillment_order_id": order_id}],
        "note": "The return is recorded with one authorization for all its items; the fulfilment centres are those of the shipments. No return label or return page is produced. " + NOT_SENT,
    }  # fmt: skip


def get_features(tk, marketplace_id):
    marketplace = _marketplace(tk, marketplace_id)
    return {"marketplace_id": marketplace["marketplace_id"], "features": [], "note": _NO_FEATURES}


def get_feature_inventory(tk, marketplace_id, feature_name, next_token=None, query_start_date=None):
    marketplace = _marketplace(tk, marketplace_id)
    name = _text(feature_name, "feature_name", limit=100)
    _offset(next_token, "next_token")
    since = _when(query_start_date, "query_start_date") if query_start_date not in (None, "") else None
    return {"marketplace_id": marketplace["marketplace_id"], "feature_name": name, "feature_skus": [], "pagination": {"next_token": None, "count": 0, "total": 0}, "query_start_date": since, "note": _NO_FEATURES}


def get_feature_sku(tk, marketplace_id, feature_name, seller_sku):
    marketplace = _marketplace(tk, marketplace_id)
    name = _text(feature_name, "feature_name", limit=100)
    listing = _listing(tk, seller_sku, "seller_sku")
    return {"marketplace_id": marketplace["marketplace_id"], "feature_name": name, "is_eligible": False, "sku_info": {}, "seller_sku": listing["sku"], "note": _NO_FEATURES}


def get_fulfillment_preview(tk, marketplace_id, address, items, shippingSpeedCategories=None, includeCODFulfillmentPreview=None, includeDeliveryWindows=None, featureConstraints=None):  # noqa: N803 - published parameter names
    marketplace = _marketplace(tk, marketplace_id)["marketplace_id"]
    destination = _address(address, "address", ("name", "addressLine1", "stateOrRegion", "postalCode", "countryCode"), ("addressLine2", "addressLine3", "city", "districtOrCounty", "phone"))
    speeds = [_one_of(speed, _MCF_SPEEDS, f"shippingSpeedCategories[{index}]") for index, speed in enumerate(_items(shippingSpeedCategories, "shippingSpeedCategories"))] if shippingSpeedCategories is not None else list(_MCF_SPEEDS[:3])
    constraints = _mcf_features(featureConstraints, "featureConstraints")
    lines, short, seen = [], [], set()
    for index, entry in enumerate(_items(items, "items", maximum=100)):
        where = f"items[{index}]"
        entry = _obj(entry, where)
        listing = _listing(tk, entry.get("sellerSku"), f"{where}.sellerSku")
        item_id = _text(entry.get("sellerFulfillmentOrderItemId"), f"{where}.sellerFulfillmentOrderItemId", limit=50) or ""
        if item_id in seen:
            raise validation_error(f"sellerFulfillmentOrderItemId {item_id} is used twice.", field=f"{where}.sellerFulfillmentOrderItemId")
        seen.add(item_id)
        quantity = _whole(entry.get("quantity"), f"{where}.quantity", minimum=1)
        _mcf_money(entry.get("perUnitDeclaredValue"), f"{where}.perUnitDeclaredValue")
        stock = _stock(tk, listing, marketplace)
        available = int(stock["total_quantity"] or 0) if stock else 0
        lines.append({"seller_sku": listing["sku"], "seller_fulfillment_order_item_id": item_id, "quantity": min(quantity, available)})
        if available < quantity:
            short.append({"seller_sku": listing["sku"], "seller_fulfillment_order_item_id": item_id, "quantity": quantity - available, "item_unfulfillable_reasons": ["NoInventoryRecordInMarketplace" if stock is None else "InsufficientInventory"]})
    timing = _mcf_timing(tk, marketplace)
    fees = _mcf_fees(tk, marketplace, sum(line["quantity"] for line in lines))
    shippable = [line for line in lines if line["quantity"] > 0]
    previews = [
        {
            "shipping_speed_category": speed, "is_fulfillable": not short, "is_cod_capable": False, "marketplace_id": marketplace,
            "estimated_shipping_weight": fees["estimated_shipping_weight"] if fees else None, "estimated_fees": {name: value for name, value in fees.items() if name not in ("estimated_shipping_weight", "basis")} if fees else None,
            "fulfillment_preview_shipments": [{"earliest_ship_date": timing["ship_date"], "latest_ship_date": timing["ship_date"], "earliest_arrival_date": timing["earliest_arrival_date"], "latest_arrival_date": timing["latest_arrival_date"], "fulfillment_preview_items": shippable}] if shippable else [],
            "unfulfillable_preview_items": short, "order_unfulfillable_reasons": ["InsufficientInventory"] if short else [], "scheduled_delivery_info": None, "feature_constraints": constraints or [],
        }
        for speed in speeds
    ]  # fmt: skip
    notes = ["Stock is the SKU's inventory record in the marketplace.", "Timing: " + "; ".join(timing["basis"]) + ".", ("Fees: " + fees["basis"] + ".") if fees else "The marketplace has no fulfilment fee configuration, so no fees are estimated.", "The data does not distinguish shipping speeds, so every speed category shows the same figures."]
    if includeCODFulfillmentPreview:
        notes.append("The data holds nothing on cash on delivery, so no COD previews are added.")
    if includeDeliveryWindows or "ScheduledDelivery" in speeds:
        notes.append("The data holds no delivery windows for scheduled delivery.")
    return {"fulfillment_previews": previews, "destination": {"city": destination.get("city"), "state_or_region": destination["stateOrRegion"], "postal_code": destination["postalCode"], "country_code": destination["countryCode"]}, "note": " ".join(notes)}


def delivery_offers(tk, product, terms):
    given = _obj(product, "product")
    listing = _listing(tk, _obj(given.get("product_identifier"), "product.product_identifier").get("merchant_sku"), "product.product_identifier.merchant_sku")
    units = 1
    if given.get("amount") is not None:
        amount = _obj(given["amount"], "product.amount")
        _one_of(amount.get("unit_of_measure"), ("Eaches",), "product.amount.unit_of_measure")
        number = _amount(amount.get("value"), "product.amount.value", positive=True)
        if number != int(number):
            raise validation_error("product.amount.value must be a whole number of units.", field="product.amount.value", value=amount.get("value"))
        units = int(number)
    conditions = _obj(terms, "terms")
    origin = _country(_obj(conditions.get("origin"), "terms.origin").get("country_code"), "terms.origin.country_code")
    destination = _obj(conditions.get("destination"), "terms.destination")
    if destination.get("delivery_address") is None:
        raise validation_error("terms.destination needs a delivery_address" + (": an IP address cannot be located in this environment." if destination.get("ip_address") else "."), field="terms.destination.delivery_address")
    address = _obj(destination["delivery_address"], "terms.destination.delivery_address")
    country = _country(address.get("country_code"), "terms.destination.delivery_address.country_code")
    postal_code = _text(address.get("postal_code"), "terms.destination.delivery_address.postal_code", limit=20)
    offers, without = [], []
    for marketplace in tk.find("marketplaces", {"country_code": country}, order="marketplace_id"):
        stock = _stock(tk, listing, marketplace["marketplace_id"])
        timing = _mcf_timing(tk, marketplace["marketplace_id"])
        if stock is None or int(stock["total_quantity"] or 0) < units:
            reason = "no inventory record of the SKU" if stock is None else f"only {stock['total_quantity']} unit(s) in stock"
        elif timing["earliest_arrival_date"] is None:
            reason = "; ".join(timing["basis"])
        elif timing["ship_from_country"] != origin:
            reason = f"the seller ships from {timing['ship_from_country']}, not from {origin}"
        else:
            offers.append({"marketplace_id": marketplace["marketplace_id"], "expires_at": timing["ship_date"], "date_range": {"earliest": timing["earliest_arrival_date"], "latest": timing["latest_arrival_date"]}, "policy": {"message_code": "DELIVERY_ESTIMATE", "basis": "; ".join(timing["basis"])}})
            continue
        without.append({"marketplace_id": marketplace["marketplace_id"], "reason": reason})
    return {
        "delivery_offers": offers, "merchant_sku": listing["sku"], "units": units, "destination": {"postal_code": postal_code, "country_code": country}, "marketplaces_without_offer": without,
        "note": "An offer exists for each marketplace of the destination country in which the SKU has enough stock and the seller's shipping configuration ships from the origin country. It expires at the next order cut-off. The postal code does not change the estimate: the data holds no transit times by region.",
    }  # fmt: skip


def get_package_tracking_details(tk, package_number, amazon_fulfillment_tracking_number=None):
    number = _whole(package_number, "package_number", minimum=1)
    tracking = _text(amazon_fulfillment_tracking_number, "amazon_fulfillment_tracking_number", required=False)
    packages = tk.find("fulfillment_packages", {"package_number": number, **({"tracking_number": tracking} if tracking else {})}, order="id")
    if not packages:
        raise not_found("Package", str(number), **({"amazon_fulfillment_tracking_number": tracking} if tracking else {}))
    if len(packages) > 1:
        raise validation_error(
            f"{len(packages)} packages have the number {number} (package numbers repeat across shipments); pass amazon_fulfillment_tracking_number as well.",
            field="amazon_fulfillment_tracking_number", candidates=[{"amazon_shipment_id": row["amazon_shipment_id"], "tracking_number": row["tracking_number"]} for row in packages[:20]],
        )  # fmt: skip
    package = _row(tk, "fulfillment_packages", packages[0], drop=("id",)) or {}
    shipment = tk.first("fulfillment_shipments", {"amazon_shipment_id": package["amazon_shipment_id"]})
    address = package.pop("ship_to_address", None) or {}
    package["ship_to_address"] = {name: address.get(name) for name in ("city", "state_or_province_code", "country_code")}
    package["seller_fulfillment_order_id"] = shipment["seller_fulfillment_order_id"] if shipment else None
    return {"package": package, "note": "Tracking shows the destination's city, state and country only. The tracking events are those on record; no carrier is asked."}


# ======================================================================================================
# Invoices
# ======================================================================================================
def _invoice_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _row(tk, "invoices", row) or {}
    shown["transactions"] = _rows(tk, "invoice_transactions", tk.find("invoice_transactions", {"invoice_id": row["id"]}, order="id"), drop=("invoice_id",))
    return shown


def _invoice_statuses(tk) -> tuple[str, ...]:
    known = {row["status"] for row in tk.db.query("SELECT DISTINCT status FROM invoices WHERE status IS NOT NULL")}
    for row in tk.find("invoices_attributes"):
        known.update(str(option) for option in (_j(row["_invoice_status_options"], []) or []))
    return tuple(sorted(known))


def _transaction_filter(value: Any, field: str) -> dict[str, str] | None:
    if value is None:
        return None
    given = _obj(value, field)
    wanted = {name: _text(given.get(name), f"{field}.{name}", required=False) for name in ("name", "id")}
    wanted = {name: text for name, text in wanted.items() if text}
    return wanted or None


def _invoices(tk, marketplaces: list[str], *, statuses=None, kind=None, series=None, external=None, identifier=None, transaction_type=None, date=(None, None), created=(None, None), updated=(None, None)) -> list[dict[str, Any]]:
    params: dict[str, Any] = {}
    clauses = [f"i.marketplace_id IN ({_in(marketplaces, 'm', params)})"]
    if statuses:
        clauses.append(f"i.status IN ({_in(list(statuses), 's', params)})")
    for column, value in (("invoice_type", kind), ("series", series), ("external_invoice_id", external)):
        if value:
            clauses.append(f"i.{column} = :{column}")
            params[column] = value
    for column, (start, end) in (("date", date), ("created_at", created), ("updated_at", updated)):
        if start:
            clauses.append(f"i.{column} >= :{column}_from")
            params[f"{column}_from"] = start
        if end:
            clauses.append(f"i.{column} <= :{column}_to")
            params[f"{column}_to"] = end
    if identifier or transaction_type:
        inner = ["t.invoice_id = i.id"]
        for column, value in (("name", (identifier or {}).get("name")), ("identifier", (identifier or {}).get("id")), ("transaction_type", transaction_type)):
            if value:
                inner.append(f"t.{column} = :t_{column}")
                params[f"t_{column}"] = value
        clauses.append(f"EXISTS (SELECT 1 FROM invoice_transactions t WHERE {' AND '.join(inner)})")
    return tk.db.query(f"SELECT i.* FROM invoices i WHERE {' AND '.join(clauses)} ORDER BY i.date DESC, i.id", params)


def _span(start: Any, end: Any, start_field: str, end_field: str) -> tuple[str | None, str | None]:
    first = _when(start, start_field) if start not in (None, "") else None
    last = _when(end, end_field) if end not in (None, "") else None
    if first and last and last < first:
        raise validation_error(f"{end_field} must not be before {start_field}.", field=end_field)
    return first, last


def get_invoices(tk, marketplace_ids, invoice_statuses, transaction_identifier=None, transaction_type=None, created_after=None, created_before=None, last_updated_after=None, last_updated_before=None, page=None, page_size=None):
    marketplaces = _marketplaces(tk, marketplace_ids, "marketplace_ids")
    known = _invoice_statuses(tk)
    statuses = [_one_of(str(status).upper() if isinstance(status, str) else status, known, f"invoice_statuses[{index}]") for index, status in enumerate(_items(invoice_statuses, "invoice_statuses"))]
    kind = _text(transaction_type, "transaction_type", required=False)
    rows = _invoices(
        tk, marketplaces, statuses=statuses, identifier=_transaction_filter(transaction_identifier, "transaction_identifier"), transaction_type=kind.upper() if kind else None,
        created=_span(created_after, created_before, "created_after", "created_before"), updated=_span(last_updated_after, last_updated_before, "last_updated_after", "last_updated_before"),
    )  # fmt: skip
    return _paged([_invoice_out(tk, row) for row in rows], page, page_size, "invoices", maximum=200)


def get_invoice(tk, invoiceId, marketplaceId):  # noqa: N803 - published parameter names
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")["marketplace_id"]
    text = _text(invoiceId, "invoiceId") or ""
    row = tk.get("invoices", text)
    if row is None or row["marketplace_id"] != marketplace:
        raise not_found("Invoice", text, marketplaceId=marketplace, **({"hint": f"The invoice belongs to marketplace {row['marketplace_id']}."} if row else {}))
    return {"invoice": _invoice_out(tk, row)}


def get_invoices_attributes(tk, marketplaceId):  # noqa: N803 - published parameter name
    marketplace = _marketplace(tk, marketplaceId, "marketplaceId")["marketplace_id"]
    row = tk.first("invoices_attributes", {"marketplace_id": marketplace})
    if row is None:
        raise not_found("Invoice attributes of marketplace", marketplace)
    shown = _row(tk, "invoices_attributes", row, drop=("id",)) or {}
    return {"invoices_attributes": {name.lstrip("_"): value for name, value in shown.items()}}


def _export_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _row(tk, "invoices_exports", row) or {}
    shown["invoice_count"] = len(shown.get("invoice_ids") or [])
    return shown


def create_invoices_export(tk, marketplace_id, date_start=None, date_end=None, external_invoice_id=None, file_format=None, invoice_type=None, series=None, statuses=None, transaction_identifier=None, transaction_type=None):
    marketplace = _marketplace(tk, marketplace_id)["marketplace_id"]
    start, end = _span(date_start, date_end, "date_start", "date_end")
    chosen = sorted({_text(status, f"statuses[{index}]") or "" for index, status in enumerate(_items(statuses, "statuses", minimum=0))}) if statuses is not None else []
    filters = {
        "date_start": start, "date_end": end, "external_invoice_id": _text(external_invoice_id, "external_invoice_id", required=False), "invoice_type": _text(invoice_type, "invoice_type", required=False),
        "series": _text(series, "series", required=False), "statuses": chosen or None, "transaction_identifier": _transaction_filter(transaction_identifier, "transaction_identifier"), "transaction_type": _text(transaction_type, "transaction_type", required=False),
    }  # fmt: skip
    rows = _invoices(tk, [marketplace], statuses=chosen, kind=filters["invoice_type"], series=filters["series"], external=filters["external_invoice_id"], identifier=filters["transaction_identifier"], transaction_type=filters["transaction_type"], date=(start, end))
    now = _now(tk)
    export_id = _code(tk, "invoices_exports", "export_id", "EXP", 7)
    export = _insert(tk, "invoices_exports", {
        "export_id": export_id, "marketplace_id": marketplace, "status": "DONE", "file_format": _one_of(file_format or "XML", ("XML", "JSON", "CSV"), "file_format"),
        "filters": {name: value for name, value in filters.items() if value is not None}, "invoice_ids": [row["id"] for row in rows], "invoices_document_ids": ["INVDOC" + export_id[3:]] if rows else [],
        "generate_export_started_at": now, "generate_export_finished_at": now, "created_at": now,
    })  # fmt: skip
    return {
        "export": _export_out(tk, export),
        "note": (f"The export is DONE at once and covers the {len(rows)} invoice(s) that match now; read them through its document id. " if rows else "No invoice matches, so the export is DONE without a document. ") + NO_FILE,
    }  # fmt: skip


def get_invoices_exports(tk, marketplace_id, date_start=None, date_end=None, status=None, next_token=None, page_size=None):
    marketplace = _marketplace(tk, marketplace_id)["marketplace_id"]
    start, end = _span(date_start, date_end, "date_start", "date_end")
    wanted = _one_of(status, ("REQUESTED", "PROCESSING", "DONE", "ERROR"), "status") if status is not None else None
    rows = [
        row for row in tk.find("invoices_exports", {"marketplace_id": marketplace, **({"status": wanted} if wanted else {})}, order="generate_export_started_at DESC, export_id DESC")
        if (start is None or str(row["generate_export_started_at"]) >= start) and (end is None or str(row["generate_export_started_at"]) <= end)
    ]  # fmt: skip
    return _tokened([_export_out(tk, row) for row in rows], next_token, page_size, "exports", size_name="page_size", default=10)


def get_invoices_export(tk, export_id):
    return {"export": _export_out(tk, tk.require("invoices_exports", _text(export_id, "export_id"), label="Invoices export"))}


def get_invoices_document(tk, invoicesDocumentId):  # noqa: N803 - published parameter name
    text = _text(invoicesDocumentId, "invoicesDocumentId") or ""
    export = next((row for row in tk.find("invoices_exports", order="export_id") if text in (_j(row["invoices_document_ids"], []) or [])), None)
    if export is None:
        raise not_found("Invoices document", text)
    invoices = [_invoice_out(tk, row) for row in (tk.get("invoices", invoice_id) for invoice_id in (_j(export["invoice_ids"], []) or [])) if row is not None]
    return {
        "invoices_document_id": text, "export_id": export["export_id"], "file_format": export["file_format"], "invoices_document_url": None, "invoices": invoices, "invoice_count": len(invoices),
        "note": "The document lists the invoices the export selected, as they are now. " + NO_FILE,
    }  # fmt: skip


# ======================================================================================================
# Amazon Warehousing and Distribution (AWD)
# ======================================================================================================
_AWD_OPEN = ("DRAFT", "SUBMITTED")


def _awd_config(tk, key: str) -> int | None:
    """A whole-number setting of the AWD configuration (None when it is missing or switched off)."""
    rows = _active(tk, "awd_inventory_config", {"config_key": key})
    try:
        return int(rows[0]["config_value"]) if rows else None
    except (TypeError, ValueError):
        return None


def _awd_order(tk, order_id: Any, field: str = "order_id") -> dict[str, Any]:
    text = _text(order_id, field) or ""
    row = tk.get("awd_inbound_orders", text)
    if row is None or row["seller_id"] != _me(tk):
        raise not_found("AWD inbound order", text)
    return row


def _awd_shipment(tk, shipment_id: Any, field: str = "shipment_id") -> dict[str, Any]:
    text = _text(shipment_id, field) or ""
    row = tk.get("awd_inbound_shipments", text)
    order = tk.get("awd_inbound_orders", row["order_id"]) if row else None
    if row is None or order is None or order["seller_id"] != _me(tk):
        raise not_found("AWD inbound shipment", text)
    return row


def _awd_packages(tk, order_id: str) -> list[dict[str, Any]]:
    packages = []
    for package in tk.find("awd_distribution_packages", {"order_id": order_id}, order="id"):
        products = tk.db.query("SELECT l.sku, p.quantity, p.expiration FROM awd_products p LEFT JOIN listings_items l ON l.id = p.listing_item_id WHERE p.package_id = :id ORDER BY p.id", {"id": package["id"]})
        measured = _row(tk, "awd_package_measurements", tk.get("awd_package_measurements", package["id"]), drop=("package_id", "created_at"))
        packages.append({"package_id": package["id"], "type": package["package_type"], "count": package["count"], "measurements": measured, "products": [dict(product) for product in products]})
    return packages


def _awd_shipment_out(tk, row: dict[str, Any], *, sku_quantities: bool = False) -> dict[str, Any]:
    shown = _row(tk, "awd_inbound_shipments", row, drop=("origin_address_id", "destination_address_id")) or {}
    shown["origin_address"] = _row(tk, "awd_addresses", tk.get("awd_addresses", row["origin_address_id"]) if row["origin_address_id"] is not None else None, drop=("id", "created_at", "updated_at"))
    shown["destination_address"] = _row(tk, "awd_addresses", tk.get("awd_addresses", row["destination_address_id"]) if row["destination_address_id"] is not None else None, drop=("id", "created_at", "updated_at"))
    shown["tracking_details"] = [
        {"booking_id": booking["booking_id"], "carrier_code": {"carrier_code_type": booking["carrier_code_type"], "carrier_code_value": booking["carrier_code_value"]} if booking["carrier_code_value"] else None}
        for booking in tk.db.query("SELECT b.booking_id, c.carrier_code_type, c.carrier_code_value FROM awd_booking b LEFT JOIN awd_carrier_codes c ON c.id = b.carrier_code_id WHERE b.shipment_id = :id ORDER BY b.id", {"id": row["shipment_id"]})
    ]  # fmt: skip
    if sku_quantities:
        totals: dict[str, int] = {}
        for package in _awd_packages(tk, row["order_id"]):
            for product in package["products"]:
                totals[product["sku"]] = totals.get(product["sku"], 0) + int(product["quantity"] or 0) * int(package["count"] or 0)
        shown["shipment_sku_quantities"] = [{"sku": sku, "expected_quantity": {"quantity": quantity, "unit_of_measurement": "EACH"}, "received_quantity": None} for sku, quantity in sorted(totals.items(), key=lambda pair: str(pair[0]))]
    return shown


def _awd_order_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shipments = tk.find("awd_inbound_shipments", {"order_id": row["order_id"]}, order="shipment_id")
    return {"order": _row(tk, "awd_inbound_orders", row), "packages_to_inbound": _awd_packages(tk, row["order_id"]), "shipments": [_awd_shipment_out(tk, shipment) for shipment in shipments]}


def _awd_region(tk, preferences: Any) -> str | None:
    given = _obj(preferences, "preferences", required=False)
    if given.get("destination_region") in (None, ""):
        return None
    code = str(given["destination_region"]).strip().upper().replace("-", "_")
    codes = tuple(row["code"] for row in _active(tk, "awd_destination_region_reference", {}, order="code"))
    return _one_of(code, codes, "preferences.destination_region")


def _awd_measurements(value: Any, field: str) -> dict[str, Any]:
    given = _obj(value, field)
    weight = _obj(given.get("weight"), f"{field}.weight")
    measured: dict[str, Any] = {"weight": {"weight": _amount(weight.get("weight"), f"{field}.weight.weight", positive=True), "unit_of_measurement": _one_of(weight.get("unit_of_measurement"), ("POUNDS", "KILOGRAMS"), f"{field}.weight.unit_of_measurement")}}
    if given.get("dimensions") is not None:
        size = _obj(given["dimensions"], f"{field}.dimensions")
        measured["dimensions"] = {**{name: _amount(size.get(name), f"{field}.dimensions.{name}", positive=True) for name in ("length", "width", "height")}, "unit_of_measurement": _one_of(size.get("unit_of_measurement"), ("INCHES", "CENTIMETERS"), f"{field}.dimensions.unit_of_measurement")}
    if given.get("volume") is not None:
        volume = _obj(given["volume"], f"{field}.volume")
        measured["volume"] = {"volume": _amount(volume.get("volume"), f"{field}.volume.volume", positive=True), "unit_of_measurement": _one_of(volume.get("unit_of_measurement"), ("CU_IN", "CBM", "CC"), f"{field}.volume.unit_of_measurement")}
    return measured


def _awd_parse(tk, packages: Any) -> list[dict[str, Any]]:
    """The cases and pallets of an inbound order as passed, checked against the seller's SKUs and the AWD settings."""
    most, shelf_life = _awd_config(tk, "max_items_per_package"), _awd_config(tk, "min_shelf_life_days")
    parsed = []
    for index, entry in enumerate(_items(packages, "packages_to_inbound", maximum=500)):
        where = f"packages_to_inbound[{index}]"
        entry = _obj(entry, where)
        package = _obj(entry.get("distribution_package"), f"{where}.distribution_package")
        products, seen = [], set()
        for position, product in enumerate(_items(_obj(package.get("contents"), f"{where}.distribution_package.contents").get("products"), f"{where}.distribution_package.contents.products", maximum=500)):
            place = f"{where}.distribution_package.contents.products[{position}]"
            product = _obj(product, place)
            listing = _listing(tk, product.get("sku"), f"{place}.sku")
            if listing["sku"] in seen:
                raise validation_error(f"SKU {listing['sku']} is named twice in one package.", field=place)
            seen.add(listing["sku"])
            expiration = _moment(product["expiration"], f"{place}.expiration") if product.get("expiration") not in (None, "") else None
            if expiration is not None and shelf_life is not None and expiration < tk.ctx.now() + timedelta(days=shelf_life):
                raise validation_error(f"{place}.expiration must be at least {shelf_life} days from now (the AWD setting min_shelf_life_days).", field=f"{place}.expiration", value=product["expiration"])
            products.append({"listing_item_id": listing["id"], "quantity": _whole(product.get("quantity"), f"{place}.quantity", minimum=1), "expiration": _stamp(expiration) if expiration else None})
        units = sum(product["quantity"] for product in products)
        if most is not None and units > most:
            raise validation_error(f"{where} holds {units} units; a package may hold at most {most} (the AWD setting max_items_per_package).", field=where, units=units, maximum=most)
        parsed.append({"count": _whole(entry.get("count"), f"{where}.count", minimum=1, maximum=10000), "package_type": _one_of(package.get("type"), ("CASE", "PALLET"), f"{where}.distribution_package.type"), "measurements": _awd_measurements(package.get("measurements"), f"{where}.distribution_package.measurements"), "products": products})
    return parsed


def _awd_store(tk, order_id: str, packages: list[dict[str, Any]]) -> None:
    for old in tk.find("awd_distribution_packages", {"order_id": order_id}):
        tk.delete("awd_products", {"package_id": old["id"]})
        tk.delete("awd_package_measurements", {"package_id": old["id"]})
        tk.delete("awd_distribution_packages", {"id": old["id"]})
    for package in packages:
        row = _insert(tk, "awd_distribution_packages", {"order_id": order_id, "package_type": package["package_type"], "count": package["count"]})
        _insert(tk, "awd_package_measurements", {"package_id": row["id"], **package["measurements"], "created_at": _now(tk)})
        for product in package["products"]:
            _insert(tk, "awd_products", {"package_id": row["id"], **product})


def _awd_origin(value: Any) -> dict[str, Any]:
    given = _address(value, "origin_address", ("address_line1", "state_or_region", "country_code", "name"), ("address_line2", "address_line3", "city", "postal_code", "phone_number", "county", "district"))
    return {name: given.get(name) for name in ("address_line1", "address_line2", "address_line3", "city", "state_or_region", "postal_code", "country_code", "district", "county", "name", "phone_number")}


def list_inventory(tk, sku=None, sortOrder=None, details=None, nextToken=None, maxResults=None):  # noqa: N803 - published parameter names
    wanted = _text(sku, "sku", required=False)
    descending = _one_of(sortOrder or "ASCENDING", ("ASCENDING", "DESCENDING"), "sortOrder") == "DESCENDING"
    shown = _one_of(details or "HIDE", ("SHOW", "HIDE"), "details") == "SHOW"
    rows = tk.find("awd_inventory_items", {"sku": wanted} if wanted else {}, order="sku DESC, id DESC" if descending else "sku, id")
    inventory = [_row(tk, "awd_inventory_items", row, drop=("id",) if shown else ("id", "inventory_details", "expiration_details", "created_at", "updated_at")) for row in rows]
    return _tokened(inventory, nextToken, maxResults, "inventory", token_name="nextToken", size_name="maxResults", maximum=200)


def create_inbound(tk, origin_address, packages_to_inbound, external_reference_id=None, preferences=None):
    address = _awd_origin(origin_address)
    packages = _awd_parse(tk, packages_to_inbound)
    region = _awd_region(tk, preferences)
    reference = _text(external_reference_id, "external_reference_id", required=False, limit=100)
    order = _insert(tk, "awd_inbound_orders", {"order_id": _code(tk, "awd_inbound_orders", "order_id", "AWD-ORD-", 7), "external_reference_id": reference, "seller_id": _me(tk), "order_status": "DRAFT"})
    origin = _insert(tk, "awd_addresses", address)
    _insert(tk, "awd_inbound_shipments", {"shipment_id": _code(tk, "awd_inbound_shipments", "shipment_id", "AWD-SHP-", 7), "order_id": order["order_id"], "external_reference_id": reference, "origin_address_id": origin["id"], "shipment_status": "DRAFT", "destination_region": region})
    _awd_store(tk, order["order_id"], packages)
    return {**_awd_order_out(tk, order), "note": "The order is a DRAFT with one draft shipment from the origin address. Confirm it to submit it; until then it can be replaced with update_inbound. No warehouse is assigned: the data does not say which one would receive it."}


def get_inbound(tk, order_id):
    return _awd_order_out(tk, _awd_order(tk, order_id))


def update_inbound(tk, order_id, origin_address, packages_to_inbound, external_reference_id=None, preferences=None):
    order = _awd_order(tk, order_id)
    address = _awd_origin(origin_address)
    packages = _awd_parse(tk, packages_to_inbound)
    region = _awd_region(tk, preferences)
    reference = _text(external_reference_id, "external_reference_id", required=False, limit=100)
    if order["order_status"] != "DRAFT":
        raise invalid_transition(f"AWD inbound order {order['order_id']} is {order['order_status']}; only a DRAFT order can be updated.", order_status=order["order_status"])
    order = _update(tk, "awd_inbound_orders", order["order_id"], {"external_reference_id": reference})
    shipments = tk.find("awd_inbound_shipments", {"order_id": order["order_id"], "shipment_status": "DRAFT"}, order="shipment_id")
    origin = _insert(tk, "awd_addresses", address)
    if shipments:
        previous = shipments[0]["origin_address_id"]
        _update(tk, "awd_inbound_shipments", shipments[0]["shipment_id"], {"external_reference_id": reference, "destination_region": region, "origin_address_id": origin["id"]})
        if previous is not None and not tk.db.scalar("SELECT COUNT(*) FROM awd_inbound_shipments WHERE origin_address_id = :id OR destination_address_id = :id", {"id": previous}):
            tk.delete("awd_addresses", {"id": previous})
    else:
        _insert(tk, "awd_inbound_shipments", {"shipment_id": _code(tk, "awd_inbound_shipments", "shipment_id", "AWD-SHP-", 7), "order_id": order["order_id"], "external_reference_id": reference, "origin_address_id": origin["id"], "shipment_status": "DRAFT", "destination_region": region})
    _awd_store(tk, order["order_id"], packages)
    return {**_awd_order_out(tk, order), "note": "The whole order was replaced: reference, origin address, destination region and packages are now exactly what was passed."}


def confirm_inbound(tk, order_id):
    order = _awd_order(tk, order_id)
    if order["order_status"] != "DRAFT":
        raise invalid_transition(f"AWD inbound order {order['order_id']} is {order['order_status']}; only a DRAFT order can be confirmed.", order_status=order["order_status"])
    if tk.count("awd_distribution_packages", {"order_id": order["order_id"]}) == 0:
        raise invalid_transition(f"AWD inbound order {order['order_id']} has no packages; add them with update_inbound before confirming.", order_status=order["order_status"])
    drafts = tk.find("awd_inbound_shipments", {"order_id": order["order_id"], "shipment_status": "DRAFT"}, order="shipment_id")
    for shipment in drafts:
        _update(tk, "awd_inbound_shipments", shipment["shipment_id"], {"shipment_status": "SUBMITTED"})
    created = None
    if not tk.count("awd_inbound_shipments", {"order_id": order["order_id"]}):
        created = _insert(tk, "awd_inbound_shipments", {"shipment_id": _code(tk, "awd_inbound_shipments", "shipment_id", "AWD-SHP-", 7), "order_id": order["order_id"], "external_reference_id": order["external_reference_id"], "shipment_status": "SUBMITTED"})
    order = _update(tk, "awd_inbound_orders", order["order_id"], {"order_status": "SUBMITTED"})
    note = "The order and its draft shipments are SUBMITTED." + (f" The order had no shipment, so shipment {created['shipment_id']} was created for it (no origin address is on record for this order)." if created else "") + " " + NOT_SENT
    return {**_awd_order_out(tk, order), "previous_status": "DRAFT", "note": note}


def cancel_inbound(tk, order_id):
    order = _awd_order(tk, order_id)
    if order["order_status"] not in _AWD_OPEN:
        raise invalid_transition(f"AWD inbound order {order['order_id']} is {order['order_status']}; it can be cancelled only while it is DRAFT or SUBMITTED.", order_status=order["order_status"])
    cancelled = []
    for shipment in tk.find("awd_inbound_shipments", {"order_id": order["order_id"], "shipment_status": list(_AWD_OPEN)}, order="shipment_id"):
        _update(tk, "awd_inbound_shipments", shipment["shipment_id"], {"shipment_status": "CANCELLED"})
        cancelled.append(shipment["shipment_id"])
    updated = _update(tk, "awd_inbound_orders", order["order_id"], {"order_status": "CANCELLED"})
    return {**_awd_order_out(tk, updated), "previous_status": order["order_status"], "cancelled_shipment_ids": cancelled, "note": "The order and its shipments that were still DRAFT or SUBMITTED are CANCELLED."}


def get_inbound_shipment(tk, shipment_id, sku_quantities=None):
    show = _one_of(sku_quantities or "HIDE", ("SHOW", "HIDE"), "sku_quantities") == "SHOW"
    shipment = _awd_shipment(tk, shipment_id)
    result: dict[str, Any] = {"shipment": _awd_shipment_out(tk, shipment, sku_quantities=show)}
    if show:
        result["note"] = "Expected quantities are the products of the order's packages times the package count; the data holds no received quantities."
    return result


def list_inbound_shipments(tk, sortBy=None, sortOrder=None, shipmentStatus=None, updatedAfter=None, updatedBefore=None, maxResults=None, nextToken=None):  # noqa: N803 - published parameter names
    column = "updated_at" if _one_of(sortBy or "UPDATED_AT", ("UPDATED_AT", "CREATED_AT"), "sortBy") == "UPDATED_AT" else "created_at"
    direction = "ASC" if _one_of(sortOrder or "DESCENDING", ("ASCENDING", "DESCENDING"), "sortOrder") == "ASCENDING" else "DESC"
    status = _text(shipmentStatus, "shipmentStatus", required=False)
    after, before = _span(updatedAfter, updatedBefore, "updatedAfter", "updatedBefore")
    rows = tk.db.query(
        "SELECT s.* FROM awd_inbound_shipments s JOIN awd_inbound_orders o ON o.order_id = s.order_id WHERE o.seller_id = :me AND (:status IS NULL OR s.shipment_status = :status) "
        f"AND (:after IS NULL OR s.updated_at >= :after) AND (:before IS NULL OR s.updated_at <= :before) ORDER BY s.{column} {direction}, s.shipment_id",
        {"me": _me(tk), "status": status.upper() if status else None, "after": after, "before": before},
    )
    return _tokened([_awd_shipment_out(tk, row) for row in rows], nextToken, maxResults, "shipments", token_name="nextToken", size_name="maxResults", maximum=200)


def update_inbound_shipment_transport_details(tk, shipment_id, tracking_details):
    shipment = _awd_shipment(tk, shipment_id)
    bookings, seen = [], set()
    for index, entry in enumerate(_items(tracking_details, "tracking_details", maximum=50)):
        where = f"tracking_details[{index}]"
        entry = _obj(entry, where)
        booking_id = _text(entry.get("booking_id"), f"{where}.booking_id", limit=100) or ""
        if booking_id in seen:
            raise validation_error(f"booking_id {booking_id} is named twice.", field=f"{where}.booking_id")
        seen.add(booking_id)
        other = tk.first("awd_booking", {"booking_id": booking_id})
        if other is not None and other["shipment_id"] != shipment["shipment_id"]:
            raise conflict(f"Booking {booking_id} already belongs to another shipment.", booking_id=booking_id)
        carrier = None
        if entry.get("carrier_code") is not None:
            code = _obj(entry["carrier_code"], f"{where}.carrier_code")
            carrier = (_one_of(code.get("carrier_code_type") or "SCAC", ("SCAC",), f"{where}.carrier_code.carrier_code_type"), (_text(code.get("carrier_code_value"), f"{where}.carrier_code.carrier_code_value", limit=50) or "").upper())
        bookings.append((booking_id, carrier))
    if shipment["shipment_status"] not in ("SUBMITTED", "IN_TRANSIT"):
        raise invalid_transition(f"AWD shipment {shipment['shipment_id']} is {shipment['shipment_status']}; transport details can be set only while it is SUBMITTED or IN_TRANSIT.", shipment_status=shipment["shipment_status"])
    tk.delete("awd_booking", {"shipment_id": shipment["shipment_id"]})
    for booking_id, carrier in bookings:
        code_id = None
        if carrier is not None:
            known = tk.first("awd_carrier_codes", {"carrier_code_type": carrier[0], "carrier_code_value": carrier[1]}) or _insert(tk, "awd_carrier_codes", {"carrier_code_type": carrier[0], "carrier_code_value": carrier[1], "created_at": _now(tk)})
            code_id = known["id"]
        _insert(tk, "awd_booking", {"booking_id": booking_id, "shipment_id": shipment["shipment_id"], "carrier_code_id": code_id})
    updated = _update(tk, "awd_inbound_shipments", shipment["shipment_id"], {})
    return {"shipment": _awd_shipment_out(tk, updated), "note": "The tracking details replace those the shipment had before. " + NOT_SENT}


def get_inbound_shipment_labels(tk, shipment_id, page_type=None, format_type=None):
    page = _one_of(page_type or "PLAIN_PAPER", ("THERMAL_NONPCP", "PLAIN_PAPER", "LETTER_6"), "page_type")
    kind = _one_of(format_type or "PDF", ("PDF",), "format_type")
    shipment = _awd_shipment(tk, shipment_id)
    packages = _awd_packages(tk, shipment["order_id"])
    ready = shipment["shipment_status"] not in ("DRAFT", "CANCELLED") and bool(packages)
    return {
        "shipment_id": shipment["shipment_id"], "page_type": page, "format_type": kind, "label_status": "GENERATED" if ready else "NOT_READY", "label_download_url": None,
        "labels": [{"package_id": package["package_id"], "type": package["type"], "label_count": package["count"]} for package in packages] if ready else [],
        "total_labels": sum(int(package["count"] or 0) for package in packages) if ready else 0,
        "note": ("One label per case or pallet of the order. " + NO_FILE) if ready else f"No labels: the shipment is {shipment['shipment_status']}" + ("" if packages else " and its order has no packages") + ". Labels exist once the order is confirmed.",
    }  # fmt: skip


def check_inbound_eligibility(tk, packagesToInbound):  # noqa: N803 - published parameter name
    most = _awd_config(tk, "max_items_per_package")
    reasons: list[dict[str, Any]] = []
    summary = []

    def judge(entry: Any, where: str, depth: int) -> int:
        entry = _obj(entry, where)
        count = _whole(entry.get("count"), f"{where}.count", minimum=1)
        package = _obj(entry.get("distributionPackage"), f"{where}.distributionPackage")
        kind = _one_of(package.get("type"), ("CASE", "PALLET"), f"{where}.distributionPackage.type")
        _obj(package.get("measurements"), f"{where}.distributionPackage.measurements")
        contents = _obj(package.get("contents"), f"{where}.distributionPackage.contents")
        units = 0
        for position, product in enumerate(_items(contents.get("products"), f"{where}.distributionPackage.contents.products", minimum=0) if contents.get("products") is not None else []):
            product = _obj(product, f"{where}.distributionPackage.contents.products[{position}]")
            sku = _text(product.get("sku"), f"{where}.distributionPackage.contents.products[{position}].sku") or ""
            units += _whole(product.get("quantity"), f"{where}.distributionPackage.contents.products[{position}].quantity", minimum=1)
            if tk.first("listings_items", {"seller_id": _me(tk), "sku": sku}) is None:
                reasons.append({"code": "UNKNOWN_SKU", "description": f"SKU {sku} is not one of the seller's listings.", "package": where, "sku": sku})
        if kind == "CASE":
            if not contents.get("products"):
                reasons.append({"code": "MISSING_PRODUCTS", "description": "A CASE must list its products.", "package": where})
            if most is not None and units > most:
                reasons.append({"code": "TOO_MANY_ITEMS", "description": f"The case holds {units} units; a package may hold at most {most} (the AWD setting max_items_per_package).", "package": where})
        else:
            if depth >= 3:
                raise validation_error("Packages may be nested at most three levels deep.", field=where)
            nested = contents.get("packages")
            if not nested and not contents.get("products"):
                reasons.append({"code": "MISSING_PACKAGES", "description": "A PALLET must list the packages it carries.", "package": where})
            for position, inner in enumerate(_items(nested, f"{where}.distributionPackage.contents.packages", minimum=0) if nested is not None else []):
                units += judge(inner, f"{where}.distributionPackage.contents.packages[{position}]", depth + 1)
        if depth == 0:
            summary.append({"package": where, "type": kind, "count": count, "units_per_package": units, "total_units": units * count})
        return units * count

    for index, entry in enumerate(_items(packagesToInbound, "packagesToInbound", maximum=500)):
        judge(entry, f"packagesToInbound[{index}]", 0)
    return {
        "eligibility_status": "INELIGIBLE" if reasons else "ELIGIBLE", "ineligibility_reasons": reasons, "packages_to_inbound": summary, "previewed_at": _now(tk),
        "note": "Checked: every SKU is one of the seller's listings, cases list products and pallets list packages, and a case holds no more units than the AWD setting max_items_per_package allows. Nothing is saved.",
    }  # fmt: skip


# ======================================================================================================
# Customer feedback (review topics per product and per browse node)
# ======================================================================================================
_NO_RETURN_DATA = "The data holds no return topics or return reasons for browse nodes, so none can be reported."
_ONE_MEASUREMENT = "The data holds one measurement per topic, not a monthly series: each trend has a single point, the topic's share of mentions as last recorded."


def _cf_item(tk, asin: Any, marketplace_id: Any) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    marketplace = _marketplace(tk, marketplace_id)
    item = _asin_item(tk, asin)
    feedback = tk.first("customer_feedback_items", {"catalog_item_id": item["id"]})
    if feedback is None:
        raise not_found("Customer feedback for ASIN", item["asin"])
    if feedback["country_code"] and feedback["country_code"] != marketplace["country_code"]:
        raise not_found("Customer feedback for ASIN", item["asin"], marketplace_id=marketplace["marketplace_id"], hint=f"The feedback on record for this ASIN is from country {feedback['country_code']}.")
    return marketplace, item, feedback


def _browse_node(tk, browse_node_id: Any, marketplace_id: Any) -> dict[str, Any]:
    marketplace = _marketplace(tk, marketplace_id)
    text = _text(browse_node_id, "browse_node_id") or ""
    node = tk.first("browse_nodes", {"browse_node_id": text})
    if node is None or node["marketplace_id"] != marketplace["marketplace_id"]:
        raise not_found("Browse node", text, marketplace_id=marketplace["marketplace_id"], **({"hint": f"The browse node belongs to marketplace {node['marketplace_id']}."} if node else {}))
    return node


def _node_out(node: dict[str, Any] | None) -> dict[str, Any] | None:
    return {"browse_node_id": node["browse_node_id"], "display_name": node["display_name"], "marketplace_id": node["marketplace_id"]} if node else None


def _topics(tk, where: dict[str, Any], sort_by: Any = None) -> list[dict[str, Any]]:
    order = _one_of(sort_by, ("MENTIONS", "STAR_RATING_IMPACT"), "sort_by") if sort_by is not None else "MENTIONS"
    rows = tk.find("review_topics", where, order="id")
    rows.sort(key=(lambda row: (-int(row["number_of_mentions"] or 0), row["id"])) if order == "MENTIONS" else (lambda row: (-abs(float(row["star_rating_impact"] or 0)), row["id"])))
    return rows


def _topic_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    node = tk.get("browse_nodes", row["browse_node_id"]) if row["browse_node_id"] is not None else None
    return {"topic": row["topic"], "sentiment": row["sentiment"], "number_of_mentions": row["number_of_mentions"], "occurrence_percentage": row["occurrence_percentage"], "star_rating_impact": row["star_rating_impact"], "browse_node_id": node["browse_node_id"] if node else None}


def _topics_result(tk, rows: list[dict[str, Any]], sort_by: str) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["sentiment"]] = counts.get(row["sentiment"], 0) + 1
    return {"topics": [_topic_out(tk, row) for row in rows], "topic_count": len(rows), "topics_by_sentiment": counts, "sort_by": sort_by, "note": "Sorted by number of mentions." if sort_by == "MENTIONS" else "Sorted by the size of the star rating impact, strongest first, whatever its direction."}


def _trends(tk, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"topic": row["topic"], "sentiment": row["sentiment"], "trend_metrics": [{"date_range": {"start": row["created_at"], "end": row["updated_at"]}, "occurrence_percentage": row["occurrence_percentage"], "number_of_mentions": row["number_of_mentions"]}]} for row in rows]


def get_item_browse_node_cf(tk, asin, marketplace_id):
    marketplace, item, feedback = _cf_item(tk, asin, marketplace_id)
    counts: dict[int, int] = {}
    for row in tk.find("review_topics", {"customer_feedback_item_id": feedback["id"]}):
        if row["browse_node_id"] is not None:
            counts[row["browse_node_id"]] = counts.get(row["browse_node_id"], 0) + 1
    nodes = [node for node in (tk.get("browse_nodes", node_id) for node_id in counts) if node is not None]
    if not nodes:
        raise not_found("Browse node for ASIN", item["asin"], hint="The ASIN has no review topic that names a browse node.")
    nodes.sort(key=lambda node: (node["marketplace_id"] != marketplace["marketplace_id"], -counts[node["id"]], node["browse_node_id"]))
    return {
        "asin": item["asin"], "marketplace_id": marketplace["marketplace_id"], "browse_node": _node_out(nodes[0]), "other_browse_nodes": [_node_out(node) for node in nodes[1:]],
        "note": "The data links a product to browse nodes through its review topics only. browse_node is the node of the requested marketplace if there is one, otherwise the node most of the product's topics name.",
    }  # fmt: skip


def get_item_review_topics_cf(tk, asin, marketplace_id, sort_by):
    marketplace, item, feedback = _cf_item(tk, asin, marketplace_id)
    order = _one_of(sort_by, ("MENTIONS", "STAR_RATING_IMPACT"), "sort_by")
    return {"asin": item["asin"], "item_name": item["item_name"], "marketplace_id": marketplace["marketplace_id"], "country_code": feedback["country_code"], **_topics_result(tk, _topics(tk, {"customer_feedback_item_id": feedback["id"]}, order), order)}


def get_item_review_trends_cf(tk, asin, marketplace_id):
    marketplace, item, feedback = _cf_item(tk, asin, marketplace_id)
    return {"asin": item["asin"], "item_name": item["item_name"], "marketplace_id": marketplace["marketplace_id"], "country_code": feedback["country_code"], "review_trends": _trends(tk, _topics(tk, {"customer_feedback_item_id": feedback["id"]})), "note": _ONE_MEASUREMENT}


def get_browse_node_review_topics_cf(tk, browse_node_id, marketplace_id, sort_by):
    node = _browse_node(tk, browse_node_id, marketplace_id)
    order = _one_of(sort_by, ("MENTIONS", "STAR_RATING_IMPACT"), "sort_by")
    return {"browse_node": _node_out(node), **_topics_result(tk, _topics(tk, {"browse_node_id": node["id"]}, order), order)}


def get_browse_node_review_trends_cf(tk, browse_node_id, marketplace_id):
    node = _browse_node(tk, browse_node_id, marketplace_id)
    return {"browse_node": _node_out(node), "review_trends": _trends(tk, _topics(tk, {"browse_node_id": node["id"]})), "note": _ONE_MEASUREMENT}


def get_browse_node_return_topics_cf(tk, browse_node_id, marketplace_id):
    node = _browse_node(tk, browse_node_id, marketplace_id)
    return {"browse_node": _node_out(node), "return_topics": [], "topic_count": 0, "note": _NO_RETURN_DATA}


def get_browse_node_return_trends_cf(tk, browse_node_id, marketplace_id):
    node = _browse_node(tk, browse_node_id, marketplace_id)
    return {"browse_node": _node_out(node), "return_trends": [], "note": _NO_RETURN_DATA}
