"""Tools of the Walmart Marketplace seller gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 175 tools
(names, descriptions, parameters) and one seed database. The code of the original tool server was not
available, so what each tool does is a reconstruction from those definitions, from the data and from the
public Walmart Marketplace API the definitions follow. Where the definitions leave something open, the
choice made here is written down in the README ("How the tools behave in this gym").

House rules that every tool follows
-----------------------------------
* **One seller.** The agent acts as one seller (a row of ``seller``). Every record that carries a seller
  (``seller_id``, or ``partner_id`` in the tables that use Walmart's partner id) and everything that hangs
  off such a record is only reachable when it is the acting seller's; another seller's record is
  ``NOT_FOUND``. Reference data without a seller (taxonomy, specs, event types, the Walmart catalog,
  Walmart's own fulfilment centres) is shared.
* **Results** hold the stored columns under their stored (snake_case) names, JSON columns decoded and
  flags as booleans. A single record is returned under its own name, a list under a plural name next to
  ``total_count`` and the paging values. ``raw_json`` is never returned: results are built from the typed
  columns, and where the exported data keeps a copy of typed values in ``raw_json`` a write keeps the copy
  in step.
* **Time.** "Now" is the episode clock. Date arguments are ISO-8601 (a date, or a date and time with ``Z``,
  an offset or no zone = UTC). New rows write timestamps the way their table already writes them.
* **Nothing leaves the environment.** No file is produced, no label is printed, no carrier, bank, buyer
  or webhook address is contacted. What the database can record is recorded and the result says what was
  not really done. Feeds are processed at once, inside the call.
* **Secrets.** Access tokens, webhook secrets, passwords and client secrets of subscriptions and the
  business registration (tax) number never appear in a result.
* A tool that fails changes nothing.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from rlgym_sdk import ToolError, conflict, invalid_transition, limit_exceeded, not_found, validation_error

NOT_SENT = "Recorded only: nothing leaves this environment (no file, label or document is produced and no carrier, bank, buyer or webhook address is contacted)."
NO_FILE = "No file is produced in this environment; the content is computed from the database and returned here as rows."
FEED_NOTE = "The feed was processed at once, inside this call; its status and per-item results are stored and can be read with all_feed_statuses and feed_item_status."
CURRENCY = "USD"
_SECRET_WORDS = ("password", "secret", "token", "apikey", "api_key", "authorization", "credential", "signature", "username", "user_name", "clientid", "client_id")
_MOMENT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,9}))?)?)?\s*(Z|z|[+-]\d{2}:?\d{2})?$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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
    return None if value is None else json.dumps(value, ensure_ascii=False)


def _money(value: Any) -> float:
    return round(float(value or 0) + 1e-9, 2)


def _sid(tk) -> str:
    """The acting seller's id (``seller.seller_id``; the same value is Walmart's partner id)."""
    return str(tk.principal_id())


def _seller(tk) -> dict[str, Any]:
    row = tk.get("seller", _sid(tk))
    if row is None:
        raise not_found("seller", _sid(tk))
    return row


def _out(tk, table: str, row: Any, *drop: str) -> dict[str, Any] | None:
    """A row as tools return it: JSON and flags decoded, secrets and ``raw_json`` removed."""
    if row is None:
        return None
    shown = tk.out(table, row) or {}
    shown.pop("raw_json", None)
    for name in drop:
        shown.pop(name, None)
    return shown


def _outs(tk, table: str, rows: Any, *drop: str) -> list[dict[str, Any]]:
    return [_out(tk, table, row, *drop) or {} for row in rows]


def _own(tk, table: str, key: Any, *, column: str | None = None, label: str | None = None, owner: str = "seller_id") -> dict[str, Any]:
    """The acting seller's row with this key; a missing row and another seller's row are both NOT_FOUND."""
    row = tk.get(table, key, column=column) if key not in (None, "") else None
    if row is None or str(row.get(owner)) != _sid(tk):
        raise not_found(label or tk.label(table), key)
    return row


def _mine(tk, table: str, where: dict[str, Any] | None = None, *, order: str | None = None, owner: str = "seller_id") -> list[dict[str, Any]]:
    """The acting seller's rows of a table."""
    return tk.find(table, {owner: _sid(tk), **(where or {})}, order=order)


def _text(value: Any, field: str, *, required: bool = True, limit: int | None = None) -> str | None:
    """A trimmed text argument; an empty one is ``None`` (or an error when it is required)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise validation_error(f"{field} must not be empty.", field=field)
        return None
    if not isinstance(value, str):
        value = str(value)
    text = value.strip()
    if limit is not None and len(text) > limit:
        raise validation_error(f"{field} must be at most {limit} characters long.", field=field, length=len(text))
    return text


def _one_of(value: Any, allowed: Any, field: str) -> str:
    """One of the allowed words, in the spelling of ``allowed`` (case does not matter)."""
    wanted = str(value).strip().lower() if value is not None else ""
    for word in allowed:
        if str(word).lower() == wanted:
            return word
    raise validation_error(f"{field} must be one of: {', '.join(str(word) for word in allowed)}.", field=field, value=value, allowed=list(allowed))


def _whole(value: Any, field: str, *, minimum: int = 0, maximum: int | None = None) -> int:
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        else:
            raise validation_error(f"{field} must be a whole number.", field=field, value=value)
    if value < minimum or (maximum is not None and value > maximum):
        bound = f"from {minimum} to {maximum}" if maximum is not None else f"{minimum} or more"
        raise validation_error(f"{field} must be {bound}.", field=field, value=value)
    return value


def _amount(value: Any, field: str, *, minimum: float = 0.0, maximum: float | None = None, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(str(value))
        except (TypeError, ValueError):
            raise validation_error(f"{field} must be a number.", field=field, value=value) from None
    if value != value or value in (float("inf"), float("-inf")):
        raise validation_error(f"{field} must be a number.", field=field)
    if (positive and value <= 0) or value < minimum or (maximum is not None and value > maximum):
        if maximum is not None:
            raise validation_error(f"{field} must be from {minimum:g} to {maximum:g}.", field=field, value=value)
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


def _items(value: Any, field: str, *, required: bool = True, maximum: int | None = None) -> list[Any]:
    if value is None:
        if required:
            raise validation_error(f"{field} is required.", field=field)
        return []
    if not isinstance(value, list):
        raise validation_error(f"{field} must be a list.", field=field)
    if required and not value:
        raise validation_error(f"{field} must not be empty.", field=field)
    if maximum is not None and len(value) > maximum:
        raise limit_exceeded(f"{field} takes at most {maximum} entries.", field=field, count=len(value), maximum=maximum)
    return value


def _flag(value: Any, field: str) -> bool | None:
    """A true/false argument, also when it arrives as text."""
    if value is None or isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "y"):
        return True
    if text in ("false", "0", "no", "n"):
        return False
    raise validation_error(f"{field} must be true or false.", field=field, value=value)


# ------------------------------------------------------------------------------------------------ time
def _dt(value: Any) -> datetime | None:
    """A stored moment (text in any of the forms the data uses, or epoch milliseconds) as UTC."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = float(value) / 1000.0 if abs(float(value)) > 1e11 else float(value)
        return datetime.fromtimestamp(seconds, UTC)
    text = str(value).strip()
    if re.fullmatch(r"\d{11,14}", text):
        return datetime.fromtimestamp(int(text) / 1000.0, UTC)
    found = _MOMENT.match(text)
    if not found:
        return None
    year, month, day, hour, minute, second, fraction, zone = found.groups()
    try:
        moment = datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0), int((fraction or "0")[:6].ljust(6, "0")), tzinfo=UTC)
    except ValueError:
        return None
    if zone and zone not in ("Z", "z"):
        sign = 1 if zone[0] == "+" else -1
        digits = zone[1:].replace(":", "")
        moment -= sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:4]))
    return moment


def _when(value: Any, field: str, *, end_of_day: bool = False) -> datetime | None:
    """A date argument as UTC; a bare date used as an upper bound means the end of that day."""
    if value in (None, ""):
        return None
    moment = _dt(value)
    if moment is None:
        raise validation_error(f"{field} must be an ISO-8601 date or date-time such as 2025-11-05 or 2025-11-05T10:00:00Z.", field=field, value=value)
    if end_of_day and isinstance(value, str) and _DAY.match(value.strip()):
        moment += timedelta(hours=23, minutes=59, seconds=59)
    return moment


def _day(value: Any, field: str, *, required: bool = True) -> str | None:
    """A calendar date argument as YYYY-MM-DD."""
    if value in (None, ""):
        if required:
            raise validation_error(f"{field} is required (YYYY-MM-DD).", field=field)
        return None
    moment = _dt(value) if isinstance(value, str) else None
    if moment is None:
        raise validation_error(f"{field} must be a date written YYYY-MM-DD.", field=field, value=value)
    return moment.strftime("%Y-%m-%d")


def _in_range(stored: Any, start: datetime | None, end: datetime | None) -> bool:
    if start is None and end is None:
        return True
    moment = _dt(stored)
    if moment is None:
        return False
    return (start is None or moment >= start) and (end is None or moment <= end)


def _range(start: datetime | None, end: datetime | None, first: str, last: str) -> None:
    if start is not None and end is not None and start > end:
        raise validation_error(f"{first} must not be later than {last}.", field=first)


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _plain(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def _millis(moment: datetime) -> int:
    return int(moment.timestamp() * 1000)


# ---------------------------------------------------------------------------------------------- paging
def _page(rows: list[Any], limit: Any = None, offset: Any = None, *, default: int = 50, maximum: int = 200) -> tuple[list[Any], dict[str, Any]]:
    """One page of ``rows`` by limit and offset, with the paging values of the result."""
    size = default if limit is None else _whole(limit, "limit", minimum=1, maximum=maximum)
    start = 0 if offset is None else _whole(offset, "offset", minimum=0)
    part = rows[start : start + size]
    return part, {"total_count": len(rows), "limit": size, "offset": start, "has_more": start + size < len(rows)}


def _cursor(value: Any, field: str = "nextCursor") -> int:
    """The position a cursor stands for. Cursors are written ``offset=<n>`` by the tools that return them."""
    if value in (None, "", "*"):
        return 0
    found = re.fullmatch(r"offset=(\d+)", str(value).strip())
    if not found:
        raise validation_error(f"{field} is not a cursor returned by this tool.", field=field, value=value)
    return int(found.group(1))


def _cursor_page(rows: list[Any], limit: Any = None, cursor: Any = None, *, default: int = 50, maximum: int = 200, field: str = "nextCursor") -> tuple[list[Any], dict[str, Any]]:
    """One page of ``rows`` by limit and cursor; ``next_cursor`` continues the list (null on the last page)."""
    size = default if limit is None else _whole(limit, "limit", minimum=1, maximum=maximum)
    start = _cursor(cursor, field)
    part = rows[start : start + size]
    more = start + size < len(rows)
    return part, {"total_count": len(rows), "limit": size, "next_cursor": f"offset={start + size}" if more else None}


def _sorted(rows: list[dict[str, Any]], column: str | None, order: Any = None, *, tie: str | None = None) -> list[dict[str, Any]]:
    """Rows sorted by a column (empty values last), ties in the given order."""
    if not column:
        return rows
    descending = str(order or "ASC").strip().upper() in ("DESC", "DESCENDING")

    def rank(row: dict[str, Any]) -> Any:
        value = row.get(column)
        if isinstance(value, str):
            return (0, value.lower())
        return (0, value)

    filled = [row for row in rows if row.get(column) not in (None, "")]
    empty = [row for row in rows if row.get(column) in (None, "")]
    try:
        filled.sort(key=rank, reverse=descending)
    except TypeError:
        filled.sort(key=lambda row: str(row.get(column)).lower(), reverse=descending)
    return filled + empty


def _sort_column(value: Any, allowed: dict[str, str], field: str) -> str | None:
    """The stored column a sort word names (``allowed`` maps accepted words, in any case, to columns)."""
    if value in (None, ""):
        return None
    wanted = re.sub(r"[^a-z0-9]", "", str(value).lower())
    for word, column in allowed.items():
        if re.sub(r"[^a-z0-9]", "", word.lower()) == wanted:
            return column
    raise validation_error(f"{field} must be one of: {', '.join(allowed)}.", field=field, value=value, allowed=list(allowed))


# ------------------------------------------------------------------------------------------------- ids
def _new_id(tk, table: str, column: str, prefix: str, *, width: int = 4, start: int = 1) -> str:
    """A new identifier ``<prefix><number>`` that no row of the table uses yet."""
    for _ in range(1000):
        candidate = tk.ctx.ids.next(f"{table}.{column}:{prefix}", prefix=prefix, width=width, table=table, column=column, start=start)
        if not tk.db.exists(f'SELECT 1 FROM "{table}" WHERE "{column}" = :v', v=candidate):
            return candidate
    raise RuntimeError(f"could not generate an unused {table}.{column}")


def _hex_id(tk, table: str, column: str, length: int = 32, *, upper: bool = True, prefix: str = "") -> str:
    """A new identifier of hexadecimal digits (the form Walmart's feed and request ids have)."""
    for _ in range(50):
        token = tk.ctx.ids.token(f"{table}.{column}", length)
        candidate = prefix + (token.upper() if upper else token)
        if not tk.db.exists(f'SELECT 1 FROM "{table}" WHERE "{column}" = :v', v=candidate):
            return candidate
    raise RuntimeError(f"could not generate an unused {table}.{column}")


def _uuid(tk, table: str, column: str) -> str:
    token = _hex_id(tk, table, column, 32, upper=False)
    return f"{token[:8]}-{token[8:12]}-{token[12:16]}-{token[16:20]}-{token[20:]}"


def _redact(value: Any) -> Any:
    """A JSON value with every secret-looking entry (password, secret, token, key ...) removed."""
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items() if not any(word in re.sub(r"[^a-z_]", "", str(key).lower()) for word in _SECRET_WORDS) or str(key).lower() in ("authheadername", "authmethod", "authurl")}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _set_raw(tk, table: str, where: dict[str, Any], changes: dict[str, Any]) -> None:
    """Keep the copy of typed values that the exported data holds in ``raw_json`` in step with a write.

    Only a row whose ``raw_json`` is an object is touched, and only the keys it already has or the keys
    named in ``changes`` are written; a row that never had a copy does not get one.
    """
    condition, params = tk.where_sql(table, where)
    for row in tk.db.query(f'SELECT rowid AS rid, raw_json FROM "{table}" WHERE {condition}', params):
        current = _j(row["raw_json"])
        if not isinstance(current, dict):
            continue
        current.update(changes)
        tk.db.execute(f'UPDATE "{table}" SET raw_json = :raw WHERE rowid = :rid', {"raw": _dumps(current), "rid": row["rid"]})


def _patch(tk, table: str, where: dict[str, Any], changes: dict[str, Any]) -> None:
    """Update the rows matching ``where`` in a table that has no single-column key."""
    tk.db.update(table, {name: tk.to_db(table, name, value) for name, value in changes.items()}, where)


def _table_rows(text: Any, field: str) -> list[dict[str, str]]:
    """The rows of a delimited text (CSV or tab-separated, first line = column names)."""
    content = _text(text, field) or ""
    sample = content.splitlines()[0] if content.splitlines() else ""
    delimiter = "\t" if "\t" in sample else ("|" if "|" in sample and "," not in sample else ",")
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
    if not reader.fieldnames:
        raise validation_error(f"{field} must be delimited text whose first line names the columns.", field=field)
    rows = []
    for row in reader:
        rows.append({str(key).strip(): (value or "").strip() for key, value in row.items() if key is not None})
    return rows


def _pick(row: dict[str, Any], *names: str) -> Any:
    """The first filled value among differently spelled keys (``sku`` / ``SKU`` / ``Sku``)."""
    lowered = {re.sub(r"[^a-z0-9]", "", str(key).lower()): value for key, value in row.items()}
    for name in names:
        value = lowered.get(re.sub(r"[^a-z0-9]", "", name.lower()))
        if value not in (None, ""):
            return value
    return None


def _file_payload(file: Any, field: str = "file") -> Any:
    """What a ``file`` argument carries: JSON (object or list) or delimited text rows."""
    if isinstance(file, (dict, list)):
        return file
    text = _text(file, field) or ""
    if text[:1] in ("{", "["):
        try:
            return json.loads(text)
        except ValueError:
            raise validation_error(f"{field} looks like JSON but cannot be read.", field=field) from None
    return _table_rows(text, field)


# ======================================================================================================
# Assortment growth: recommendations
# ======================================================================================================
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_RECO_ENUMS = {
    "ITEM_AVAILABILITY_STATUS": ("EXISTING_IN_WALMART", "NEW_TO_WALMART"),
    "SHOPPING_TRENDS": ("MOST_SEARCHED_FOR", "BEST_SELLERS", "DEAL_ITEMS"),
    "DEMAND_SALES_TRENDS": _MONTHS,
}
_REJECTION_CODES = ("NOT_SELLING_THESE_ITEMS", "NOT_SELLING_THESE_BRANDS", "NOT_SELLING_THESE_CATEGORIES", "LIMITED_TO_OTHER_MARKETPLACE", "ALREADY_SELLING_ON_WALMART", "OTHER_REASON")


def _reco_type(value: Any) -> None:
    if str(value or "").upper() != "ITEM":
        raise validation_error("recommendationType must be ITEM (the only type supported).", field="recommendationType", value=value)


def _reco_rank(row: dict[str, Any]) -> tuple[int, str]:
    rank = str(row.get("potential_sales_rank") or "")
    return (int(rank) if rank.isdigit() else 10**9, str(row["recommendation_id"]))


def _recommendations(tk, criteria: Any = None, *, allowed: tuple[str, ...] = ("BRAND", "CATEGORY", "PRODUCT_TYPE")) -> list[dict[str, Any]]:
    """The acting seller's current (active) recommendations that meet ``filterCriteria``."""
    criteria = _obj(criteria, "filterCriteria", required=False)
    rows = [row for row in _mine(tk, "assortment_recommendations") if row.get("is_active") and str(row.get("recommendation_type") or "ITEM").upper() == "ITEM"]
    text = criteria.get("searchText")
    if text is not None:
        needle = (_text(text, "filterCriteria.searchText") or "").lower()
        if len(needle) < 3:
            raise validation_error("filterCriteria.searchText needs at least 3 characters.", field="filterCriteria.searchText")
        rows = [row for row in rows if any(needle in str(row.get(column) or "").lower() for column in ("item_name", "brand", "category", "product_type", "search_keywords"))]
    columns = {"BRAND": "brand", "CATEGORY": "category", "PRODUCT_TYPE": "product_type"}
    for index, entry in enumerate(_items(criteria.get("multiValueFilter"), "filterCriteria.multiValueFilter", required=False)):
        parameter = _one_of(_obj(entry, "multiValueFilter entry").get("parameter"), allowed, f"filterCriteria.multiValueFilter[{index}].parameter")
        values = _items(entry.get("values"), f"filterCriteria.multiValueFilter[{index}].values")
        if len(values) > 7:
            raise limit_exceeded("A multiValueFilter takes at most 7 values.", field=f"filterCriteria.multiValueFilter[{index}].values", maximum=7)
        wanted = {str(value).strip().lower() for value in values}
        rows = [row for row in rows if str(row.get(columns[parameter]) or "").strip().lower() in wanted]
    for index, entry in enumerate(_items(criteria.get("enumFilter"), "filterCriteria.enumFilter", required=False)):
        parameter = _one_of(_obj(entry, "enumFilter entry").get("parameter"), tuple(_RECO_ENUMS), f"filterCriteria.enumFilter[{index}].parameter")
        values = [_one_of(value, _RECO_ENUMS[parameter], f"filterCriteria.enumFilter[{index}].values") for value in _items(entry.get("values"), f"filterCriteria.enumFilter[{index}].values")]
        if parameter == "ITEM_AVAILABILITY_STATUS":
            rows = [row for row in rows if row.get("availability_status") in values]
        elif parameter == "SHOPPING_TRENDS":
            rows = [row for row in rows if set(values) & set(_j(row.get("shopping_trends"), []) or [row.get("shopping_trend")])]
        else:
            rows = [row for row in rows if set(values) & set(_j(row.get("demand_sales_trends"), []) or [row.get("demand_month")])]
    for index, entry in enumerate(_items(criteria.get("rangeFilter"), "filterCriteria.rangeFilter", required=False)):
        _one_of(_obj(entry, "rangeFilter entry").get("parameter"), ("PRICE",), f"filterCriteria.rangeFilter[{index}].parameter")
        low = _amount(entry["from"], f"filterCriteria.rangeFilter[{index}].from") if entry.get("from") not in (None, "") else None
        high = _amount(entry["to"], f"filterCriteria.rangeFilter[{index}].to") if entry.get("to") not in (None, "") else None
        if low is not None and high is not None and low > high:
            raise validation_error("rangeFilter: from must not be greater than to.", field=f"filterCriteria.rangeFilter[{index}]")
        rows = [row for row in rows if row.get("price_amount") is not None and (low is None or row["price_amount"] >= low) and (high is None or row["price_amount"] <= high)]
    return sorted(rows, key=_reco_rank)


def get_recommendations(tk, recommendationType="ITEM", meta=None, filterCriteria=None):
    _reco_type(recommendationType)
    meta = _obj(meta, "meta", required=False)
    rows = _recommendations(tk, filterCriteria)
    part, paging = _cursor_page(rows, meta.get("limit"), meta.get("nextCursor"), default=200, maximum=200, field="meta.nextCursor")
    return {"recommendation_type": "ITEM", "recommendations": _outs(tk, "assortment_recommendations", part), **paging}


def get_variants(tk, primaryVariantItemId, nextCursor=None):
    wanted = _text(primaryVariantItemId, "primaryVariantItemId")
    recommendation = next((row for row in _mine(tk, "assortment_recommendations", {"primary_variant_item_id": wanted}) if row.get("is_active")), None)
    if recommendation is None:
        raise not_found("recommended primary variant item", wanted)
    rows = [row for row in tk.find("recommendation_variants", {"recommendation_id": recommendation["recommendation_id"]}) if row.get("is_active")]
    rows.sort(key=lambda row: (row.get("rank") if row.get("rank") is not None else 10**9, str(row["variant_id"])))
    part, paging = _cursor_page(rows, None, nextCursor, default=200, maximum=200)
    return {"primary_variant_item_id": wanted, "recommendation_id": recommendation["recommendation_id"], "variants": _outs(tk, "recommendation_variants", part), **paging}


def get_recommendation_trends(tk, recommendationUniqueId, trendTypes=None):
    recommendation = _own(tk, "assortment_recommendations", _text(recommendationUniqueId, "recommendationUniqueId"), label="recommendation")
    kinds = {"PRICE_TRENDS": "PRICE", "DEMAND_TRENDS": "DEMAND"}
    wanted = list(kinds)
    if trendTypes not in (None, ""):
        wanted = list(dict.fromkeys(_one_of(word, tuple(kinds), "trendTypes") for word in str(trendTypes).split(",") if word.strip()))
        if not wanted:
            raise validation_error("trendTypes must name PRICE_TRENDS and/or DEMAND_TRENDS, separated by commas.", field="trendTypes")
    rows = tk.find("recommendation_trends", {"recommendation_id": recommendation["recommendation_id"]})

    def position(row: dict[str, Any]) -> tuple[int, int, str]:
        period = str(row.get("period_date") or "")
        number = _MONTHS.index(period) if period in _MONTHS else (int(period) if period.isdigit() else 999)
        year = str(row.get("trend_year") or "")
        return (int(year) if year.isdigit() else 0, number, str(row["trend_id"]))

    trends = []
    for kind in wanted:
        own = sorted((row for row in rows if row.get("trend_type") == kinds[kind]), key=position)
        trends.append(
            {
                "trend_type": kind,
                "monthly_trends": _outs(tk, "recommendation_trends", [row for row in own if row.get("trend_period") == "MONTHLY"], "recommendation_id"),
                "weekly_trends": _outs(tk, "recommendation_trends", [row for row in own if row.get("trend_period") == "WEEKLY"], "recommendation_id"),
            }
        )
    return {"recommendation_id": recommendation["recommendation_id"], "item_name": recommendation.get("item_name"), "trends": trends}


def get_categorization(tk, categorizationType, meta=None, filterCriteria=None):
    kind = _one_of(categorizationType, ("BRAND", "CATEGORY"), "categorizationType")
    meta = _obj(meta, "meta", required=False)
    criteria = dict(_obj(filterCriteria, "filterCriteria", required=False))
    text = criteria.pop("searchText", None)
    other = "CATEGORY" if kind == "BRAND" else "BRAND"
    for index, entry in enumerate(criteria.get("multiValueFilter") or []):
        if isinstance(entry, dict) and str(entry.get("parameter") or "").upper() != other:
            raise validation_error(f"With categorizationType {kind} a multiValueFilter can only filter by {other}.", field=f"filterCriteria.multiValueFilter[{index}].parameter", allowed=[other])
    rows = _recommendations(tk, criteria, allowed=(other,))
    column = "brand" if kind == "BRAND" else "category"
    counts: dict[str, int] = {}
    for row in rows:
        name = str(row.get(column) or "").strip()
        if name:
            counts[name] = counts.get(name, 0) + 1
    if text is not None:
        needle = (_text(text, "filterCriteria.searchText") or "").lower()
        if len(needle) < 3:
            raise validation_error("filterCriteria.searchText needs at least 3 characters.", field="filterCriteria.searchText")
        counts = {name: count for name, count in counts.items() if needle in name.lower()}
    stored = {str(row.get("name") or "").lower(): row for row in _mine(tk, "recommendation_categorizations", {"categorization_type": kind})}
    records = [
        {"name": name, "number_of_item_recommendations": count, "analysis": _out(tk, "recommendation_categorizations", stored.get(name.lower()), "seller_id", "categorization_type", "name", "recommendation_count")}
        for name, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0].lower()))
    ]
    part, paging = _cursor_page(records, meta.get("limit"), meta.get("nextCursor"), default=200, maximum=200, field="meta.nextCursor")
    return {"categorization_type": kind, "records": part, **paging}


def reject_recommendations(tk, recommendationType="ITEM", rejectionCodes=None, filterCriteria=None, itemRecommendationUniqueIds=None, customRejectionMessage=None):
    _reco_type(recommendationType)
    codes = list(dict.fromkeys(_one_of(code, _REJECTION_CODES, "rejectionCodes") for code in _items(rejectionCodes, "rejectionCodes")))
    message = _text(customRejectionMessage, "customRejectionMessage", required=False, limit=500)
    if "OTHER_REASON" in codes and not message:
        raise validation_error("customRejectionMessage is required when rejectionCodes contains OTHER_REASON.", field="customRejectionMessage")
    by_ids = itemRecommendationUniqueIds is not None
    by_filter = filterCriteria is not None
    if by_ids == by_filter:
        raise validation_error("Give either filterCriteria or itemRecommendationUniqueIds (one of them, not both).", field="itemRecommendationUniqueIds")
    if by_ids:
        ids = list(dict.fromkeys(_text(value, "itemRecommendationUniqueIds") for value in _items(itemRecommendationUniqueIds, "itemRecommendationUniqueIds", maximum=100)))
        targets = []
        for ident in ids:
            row = _own(tk, "assortment_recommendations", ident, label="recommendation")
            if not row.get("is_active"):
                raise conflict(f"Recommendation {ident!r} has already been rejected.", id=ident)
            targets.append(row)
    else:
        if not _obj(filterCriteria, "filterCriteria"):
            raise validation_error("filterCriteria must name at least one filter.", field="filterCriteria")
        targets = _recommendations(tk, filterCriteria)
    now = tk.now("recommendation_rejections", "rejection_timestamp")
    rejections = []
    for row in targets:
        rejections.append(
            tk.insert(
                "recommendation_rejections",
                {
                    "rejection_id": _new_id(tk, "recommendation_rejections", "rejection_id", "rej_", width=3, start=101),
                    "seller_id": _sid(tk),
                    "recommendation_type": "ITEM",
                    "item_recommendation_id": row["recommendation_id"],
                    "item_name": row.get("item_name"),
                    "rejection_status": "ACCEPTED",
                    "rejection_codes": codes,
                    "processed_by_algorithm": 0,
                    "feedback_applied": 0,
                    "rejection_timestamp": now,
                    "custom_rejection_message": message,
                },
            )
        )
        tk.update("assortment_recommendations", row["recommendation_id"], {"is_active": False, "last_updated": tk.now("assortment_recommendations", "last_updated")})
    return {
        "recommendation_type": "ITEM",
        "rejected_count": len(rejections),
        "rejections": _outs(tk, "recommendation_rejections", rejections),
        "note": "Rejected recommendations are no longer among your recommendations. No recommendation algorithm runs in this environment, so the feedback is stored but not applied to future recommendations.",
    }


# ======================================================================================================
# Advertising (SEM campaigns)
# ======================================================================================================
_CAMPAIGN_OPEN = ("ACTIVE", "SCHEDULED")


def _campaign(tk, campaign_id: Any) -> dict[str, Any]:
    return _own(tk, "advertising_campaign", _text(campaign_id, "campaignId"), label="campaign")


def _campaign_skus(tk, campaign_id: str) -> list[str]:
    return [row["sku"] for row in tk.find("advertising_campaign_item", {"campaign_id": campaign_id}, order="sku")]


def _ratio(part: Any, whole: Any, digits: int = 4) -> float | None:
    return round(float(part or 0) / float(whole), digits) if whole else None


def _campaign_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "advertising_campaign", row) or {}
    shown["skus"] = _campaign_skus(tk, row["campaign_id"])
    shown["performance"] = {
        "click_through_rate": _ratio(row.get("total_clicks"), row.get("total_impressions")),
        "conversion_rate": _ratio(row.get("total_conversions"), row.get("total_clicks")),
        "cost_per_click": _ratio(row.get("total_spend"), row.get("total_clicks"), 2),
        "budget_used": _ratio(row.get("total_spend"), row.get("total_budget")),
        "remaining_budget": _money(float(row["total_budget"]) - float(row.get("total_spend") or 0)) if row.get("total_budget") is not None else None,
    }
    return shown


def _item_eligibility(row: dict[str, Any]) -> list[str]:
    """Why an item cannot be advertised (empty = eligible): it must be published, active and in stock."""
    reasons = []
    if str(row.get("published_status") or "").upper() != "PUBLISHED":
        reasons.append(f"published_status is {row.get('published_status')}, not PUBLISHED")
    if str(row.get("lifecycle_status") or "").upper() != "ACTIVE":
        reasons.append(f"lifecycle_status is {row.get('lifecycle_status')}, not ACTIVE")
    if str(row.get("availability") or "").lower() != "in_stock":
        reasons.append(f"availability is {row.get('availability')}, not In_stock")
    return reasons


def _campaign_metadata(tk, metadata: dict[str, Any], current: dict[str, Any] | None) -> dict[str, Any]:
    """The columns a campaign's metadata sets, checked against each other (and the stored values on an update)."""
    values: dict[str, Any] = {}
    if "name" in metadata or current is None:
        name = _text(metadata.get("name"), "metadata.name", limit=255)
        twin = next((row for row in _mine(tk, "advertising_campaign") if str(row.get("campaign_name") or "").lower() == str(name).lower() and (current is None or row["campaign_id"] != current["campaign_id"])), None)
        if twin is not None:
            raise conflict(f"You already have a campaign named {name!r}.", campaign_id=twin["campaign_id"])
        values["campaign_name"] = name
    if "startDate" in metadata or current is None:
        values["start_date"] = _day(metadata.get("startDate"), "metadata.startDate")
        if (current is None or values["start_date"] != current.get("start_date")) and values["start_date"] < tk.today():
            raise validation_error("metadata.startDate must not be in the past.", field="metadata.startDate", today=tk.today())
    if "endDate" in metadata or current is None:
        values["end_date"] = _day(metadata.get("endDate") or "9999-12-30", "metadata.endDate")
    if "dailyBudget" in metadata or current is None:
        values["daily_budget"] = _money(_amount(metadata.get("dailyBudget"), "metadata.dailyBudget", minimum=5, maximum=2500))
    if metadata.get("totalBudget") is not None:
        values["total_budget"] = _money(_amount(metadata["totalBudget"], "metadata.totalBudget", minimum=5, maximum=250000))
    if "biddingStrategyType" in metadata or current is None:
        values["bidding_strategy_type"] = _one_of(metadata.get("biddingStrategyType") or "TARGET_ROAS", ("TARGET_ROAS", "MAXIMIZE_TRAFFIC"), "metadata.biddingStrategyType")
    if metadata.get("targetRoas") is not None:
        values["target_roas"] = round(_amount(metadata["targetRoas"], "metadata.targetRoas", minimum=1, maximum=20), 2)
    merged = {**(current or {}), **values}
    if merged.get("bidding_strategy_type") == "TARGET_ROAS" and merged.get("target_roas") is None:
        values["target_roas"] = merged["target_roas"] = 3.5
    if merged.get("bidding_strategy_type") == "MAXIMIZE_TRAFFIC" and metadata.get("targetRoas") is not None:
        raise validation_error("metadata.targetRoas only applies to the bidding strategy TARGET_ROAS.", field="metadata.targetRoas")
    if merged.get("bidding_strategy_type") == "MAXIMIZE_TRAFFIC":
        values["target_roas"] = None
    if merged.get("end_date") and merged.get("start_date") and str(merged["end_date"]) < str(merged["start_date"]):
        raise validation_error("metadata.endDate must not be before metadata.startDate.", field="metadata.endDate", start_date=merged["start_date"])
    if merged.get("total_budget") is not None and merged.get("daily_budget") is not None and float(merged["total_budget"]) < float(merged["daily_budget"]):
        raise validation_error("metadata.totalBudget must not be smaller than the daily budget.", field="metadata.totalBudget", daily_budget=merged["daily_budget"])
    return values


def _campaign_items(tk, campaign_id: str, operations: Any) -> dict[str, list[str]]:
    """Apply ADD / REMOVE operations to a campaign's SKUs."""
    present = set(_campaign_skus(tk, campaign_id))
    done: dict[str, list[str]] = {"added": [], "removed": [], "already_in_campaign": []}
    for index, operation in enumerate(operations):
        kind = _one_of(_obj(operation, "itemsOperations entry").get("operationType"), ("ADD", "REMOVE"), f"itemsOperations[{index}].operationType")
        for sku in dict.fromkeys(_text(value, f"itemsOperations[{index}].skus") for value in _items(operation.get("skus"), f"itemsOperations[{index}].skus")):
            if kind == "ADD":
                item = next(iter(_mine(tk, "item", {"sku": sku})), None)
                if item is None:
                    raise not_found("item (SKU)", sku)
                reasons = _item_eligibility(item)
                if reasons:
                    raise validation_error(f"SKU {sku!r} is not eligible for advertising: {'; '.join(reasons)}.", field=f"itemsOperations[{index}].skus", sku=sku, reasons=reasons)
                if sku in present:
                    done["already_in_campaign"].append(sku)
                    continue
                tk.insert("advertising_campaign_item", {"campaign_id": campaign_id, "sku": sku, "added_at": tk.now("advertising_campaign_item", "added_at")})
                present.add(sku)
                done["added"].append(sku)
            else:
                if sku not in present:
                    raise not_found("SKU in this campaign", sku)
                tk.delete("advertising_campaign_item", {"campaign_id": campaign_id, "sku": sku})
                present.discard(sku)
                done["removed"].append(sku)
    return done


def create_a_new_campaign(tk, metadata, itemsOperations):
    values = _campaign_metadata(tk, _obj(metadata, "metadata"), None)
    operations = _items(itemsOperations, "itemsOperations")
    campaign_id = _new_id(tk, "advertising_campaign", "campaign_id", "camp-", width=6, start=100001)
    tk.insert(
        "advertising_campaign",
        {
            "campaign_id": campaign_id,
            "seller_id": _sid(tk),
            "campaign_type": "SEM",
            "campaign_status": "ACTIVE" if values["start_date"] <= tk.today() else "SCHEDULED",
            "total_spend": 0.0,
            "total_impressions": 0,
            "total_clicks": 0,
            "total_conversions": 0,
            **values,
        },
    )
    items = _campaign_items(tk, campaign_id, operations)
    if not items["added"]:
        raise validation_error("A new campaign needs at least one SKU: give an ADD operation in itemsOperations.", field="itemsOperations")
    return {"campaign_id": campaign_id, "campaign": _campaign_view(tk, tk.require("advertising_campaign", campaign_id)), "items": items}


def get_campaign_details(tk, campaignId):
    return {"campaign": _campaign_view(tk, _campaign(tk, campaignId))}


def update_an_existing_campaign(tk, campaignId, metadata=None, itemsOperations=None):
    campaign = _campaign(tk, campaignId)
    metadata = _obj(metadata, "metadata", required=False)
    operations = _items(itemsOperations, "itemsOperations", required=False)
    if not metadata and not operations:
        raise validation_error("Nothing to update: give metadata and/or itemsOperations.", field="metadata")
    if str(campaign.get("campaign_status")).upper() == "ENDED":
        raise invalid_transition("An ended campaign cannot be changed.", campaign_status=campaign.get("campaign_status"))
    values = _campaign_metadata(tk, metadata, campaign) if metadata else {}
    if values:
        tk.update("advertising_campaign", campaign["campaign_id"], values)
    items = _campaign_items(tk, campaign["campaign_id"], operations)
    return {"campaign_id": campaign["campaign_id"], "campaign": _campaign_view(tk, tk.require("advertising_campaign", campaign["campaign_id"])), "items": items}


def delete_an_existing_campaign(tk, campaignId):
    campaign = _campaign(tk, campaignId)
    removed = tk.delete("advertising_campaign_item", {"campaign_id": campaign["campaign_id"]})
    tk.delete("advertising_campaign", {"campaign_id": campaign["campaign_id"]})
    return {"deleted": True, "campaign_id": campaign["campaign_id"], "campaign_name": campaign.get("campaign_name"), "skus_removed": removed}


def stop_a_running_campaign(tk, campaignId):
    campaign = _campaign(tk, campaignId)
    status = str(campaign.get("campaign_status") or "").upper()
    if status not in _CAMPAIGN_OPEN:
        raise invalid_transition(f"Only an active or scheduled campaign can be stopped; this one is {campaign.get('campaign_status')}.", campaign_status=campaign.get("campaign_status"))
    tk.update("advertising_campaign", campaign["campaign_id"], {"campaign_status": "PAUSED"})
    return {"stopped": True, "campaign": _campaign_view(tk, tk.require("advertising_campaign", campaign["campaign_id"]))}


def _ad_filters(filters: Any, columns: dict[str, tuple[str, ...]], *, required: bool = False) -> list[tuple[tuple[str, ...], set[str]]]:
    found = []
    for index, entry in enumerate(_items(filters, "filters", required=required)):
        field = str(_obj(entry, "filters entry").get("field") or "").strip()
        key = next((name for name in columns if name.lower() == field.lower()), None)
        if key is None:
            raise validation_error(f"filters[{index}].field must be one of: {', '.join(columns)}.", field=f"filters[{index}].field", value=field, allowed=list(columns))
        found.append((columns[key], {str(value).strip().lower() for value in _items(entry.get("values"), f"filters[{index}].values")}))
    return found


def _ad_match(row: dict[str, Any], filters: list[tuple[tuple[str, ...], set[str]]]) -> bool:
    return all(any(str(row.get(column) if row.get(column) is not None else "").strip().lower() in values for column in columns) for columns, values in filters)


def _item_ad_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    reasons = _item_eligibility(row)
    campaigns = [r["campaign_id"] for r in tk.db.query('SELECT i.campaign_id FROM advertising_campaign_item i JOIN advertising_campaign c ON c.campaign_id = i.campaign_id WHERE i.sku = :sku AND c.seller_id = :seller ORDER BY i.campaign_id', {"sku": row["sku"], "seller": _sid(tk)})]
    category = tk.get("category", row.get("category_id")) if row.get("category_id") else None
    return {
        "sku": row["sku"],
        "item_id": row["item_id"],
        "product_name": row.get("product_name"),
        "category_id": row.get("category_id"),
        "category_name": category.get("category_name") if category else None,
        "price_amount": row.get("price_amount"),
        "price_currency": row.get("price_currency"),
        "item_status": row.get("item_status"),
        "published_status": row.get("published_status"),
        "lifecycle_status": row.get("lifecycle_status"),
        "availability": row.get("availability"),
        "eligible": not reasons,
        "ineligibility_reasons": reasons,
        "campaign_ids": campaigns,
    }


def check_eligibility_of_items(tk, filters):
    parsed = _ad_filters(filters, {"sku": ("sku",), "category": ("category_id", "_category_name"), "status": ("item_status", "published_status", "lifecycle_status")}, required=True)
    rows = []
    for item in _mine(tk, "item", order="sku"):
        category = tk.get("category", item.get("category_id")) if item.get("category_id") else None
        if _ad_match({**item, "_category_name": category.get("category_name") if category else None}, parsed):
            rows.append(_item_ad_view(tk, item))
    return {"items": rows, "total_count": len(rows), "eligible_count": sum(1 for row in rows if row["eligible"]), "note": "Eligibility is worked out from the item: it must be PUBLISHED, in the ACTIVE lifecycle and In_stock."}


def get_top_recommended_items_from_your_catalog(tk, limit=None):
    size = 100 if limit is None else _whole(limit, "limit", minimum=1, maximum=200)
    insights = {row["sku"]: row for row in _mine(tk, "insight_item")}
    rows = []
    for item in _mine(tk, "item", order="sku"):
        if _item_eligibility(item):
            continue
        insight = insights.get(item["sku"])
        view = _item_ad_view(tk, item)
        view["performance"] = (
            {"gmv": insight.get("gmv"), "page_views": insight.get("page_views"), "last_30_days_page_views": insight.get("last_30_days_page_views"), "last_30_days_conversion_rate": insight.get("last_30_days_conversion_rate"), "quality_score": insight.get("quality_score")}
            if insight
            else None
        )
        rows.append(view)
    rows.sort(key=lambda row: (-(float((row["performance"] or {}).get("gmv") or 0)), -(float((row["performance"] or {}).get("last_30_days_conversion_rate") or 0)), row["sku"]))
    return {
        "items": rows[:size],
        "total_count": len(rows),
        "limit": size,
        "note": "Worked out from your catalog: items eligible for advertising, best sales (GMV) and conversion of the last 30 days first; items without listing insights follow in SKU order.",
    }


def get_item_level_performance_data(tk, campaignId, page=None, sort=None, filters=None):
    campaign = _campaign(tk, campaignId)
    page = _obj(page, "page", required=False)
    parsed = _ad_filters(filters, {"sku": ("sku",), "status": ("item_status", "published_status", "lifecycle_status"), "category": ("category_id",)})
    rows = []
    for sku in _campaign_skus(tk, campaign["campaign_id"]):
        item = next(iter(_mine(tk, "item", {"sku": sku})), None)
        row = {"sku": sku, "product_name": item.get("product_name") if item else None, "item_id": item.get("item_id") if item else None, "price_amount": item.get("price_amount") if item else None, "category_id": item.get("category_id") if item else None, "item_status": item.get("item_status") if item else None, "published_status": item.get("published_status") if item else None, "lifecycle_status": item.get("lifecycle_status") if item else None}
        if _ad_match(row, parsed):
            rows.append(row)
    sort = _obj(sort, "sort", required=False)
    if sort:
        rows = _sorted(rows, _sort_column(sort.get("field"), {"sku": "sku", "productName": "product_name", "price": "price_amount", "status": "item_status"}, "sort.field"), sort.get("order"))
    part, paging = _page(rows, page.get("limit"), page.get("offset"), default=100, maximum=200)
    return {
        "campaign_id": campaign["campaign_id"],
        "campaign_name": campaign.get("campaign_name"),
        "items": part,
        **paging,
        "campaign_totals": {"total_spend": campaign.get("total_spend"), "total_impressions": campaign.get("total_impressions"), "total_clicks": campaign.get("total_clicks"), "total_conversions": campaign.get("total_conversions")},
        "note": "The data keeps advertising figures per campaign only, not per item: the items of the campaign are listed with their catalog details, and the campaign's totals are given once.",
    }


def get_campaign_level_performance_data(tk, page=None, sort=None, filters=None):
    page = _obj(page, "page", required=False)
    parsed = _ad_filters(filters, {"status": ("campaign_status",), "campaignId": ("campaign_id",), "name": ("campaign_name",), "campaignType": ("campaign_type",)})
    rows = [_campaign_view(tk, row) for row in _mine(tk, "advertising_campaign", order="campaign_id") if _ad_match(row, parsed)]
    for row in rows:
        row.update(row.pop("performance"))
    sort = _obj(sort, "sort", required=False)
    if sort:
        columns = {"name": "campaign_name", "campaignName": "campaign_name", "status": "campaign_status", "spend": "total_spend", "totalSpend": "total_spend", "impressions": "total_impressions", "clicks": "total_clicks", "conversions": "total_conversions", "dailyBudget": "daily_budget", "totalBudget": "total_budget", "startDate": "start_date", "endDate": "end_date", "clickThroughRate": "click_through_rate", "conversionRate": "conversion_rate", "costPerClick": "cost_per_click", "budgetUsed": "budget_used"}
        rows = _sorted(rows, _sort_column(sort.get("field"), columns, "sort.field"), sort.get("order"))
    part, paging = _page(rows, page.get("limit"), page.get("offset"), default=100, maximum=200)
    totals = {"total_spend": _money(sum(float(row.get("total_spend") or 0) for row in rows)), "total_impressions": sum(int(row.get("total_impressions") or 0) for row in rows), "total_clicks": sum(int(row.get("total_clicks") or 0) for row in rows), "total_conversions": sum(int(row.get("total_conversions") or 0) for row in rows)}
    return {"campaigns": part, **paging, "totals": totals, "note": "Rates are worked out from the stored totals of each campaign. The data holds no revenue figures, so no ROAS is given."}


def get_billing_history(tk, page=None):
    page = _obj(page, "page", required=False)
    _part, paging = _page([], page.get("limit"), page.get("offset"), default=100, maximum=200)
    campaigns = [{"campaign_id": row["campaign_id"], "campaign_name": row.get("campaign_name"), "total_spend": row.get("total_spend")} for row in _mine(tk, "advertising_campaign", order="campaign_id")]
    return {
        "billing_records": [],
        **paging,
        "spend_by_campaign": campaigns,
        "total_spend": _money(sum(float(row.get("total_spend") or 0) for row in campaigns)),
        "note": "The exported data holds no advertising invoices or payments, so the billing history is empty. What each of your campaigns has spent so far is given instead.",
    }


# ======================================================================================================
# Shipment protection claims
# ======================================================================================================
_DOC_TYPES = ("PROOF_OF_DAMAGED_ITEM", "INVOICE", "OTHER", "PPOD")
_CLAIM_TYPES = ("LIT", "LAD", "DAMAGED")


def _claim(tk, claim_number: Any) -> dict[str, Any]:
    return _own(tk, "claim", _text(claim_number, "claimNumber"), column="claim_number", label="claim")


def _claim_documents(tk, files: Any, document_types: Any) -> list[dict[str, Any]]:
    """The documents named by ``documentTypes`` - one per uploaded file - as they are stored with a claim."""
    files = _items(files, "files")
    entries = _items(document_types, "documentTypes")
    if len(entries) != len(files):
        raise validation_error("documentTypes must have exactly one entry per file.", field="documentTypes", files=len(files), document_types=len(entries))
    documents = []
    names: set[str] = set()
    for index, entry in enumerate(entries):
        name = _text(_obj(entry, "documentTypes entry").get("fileName"), f"documentTypes[{index}].fileName")
        if name.lower() in names:
            raise validation_error(f"documentTypes names the file {name!r} twice.", field=f"documentTypes[{index}].fileName")
        names.add(name.lower())
        documents.append({"id": _hex_id(tk, "claim", "documents", 24), "fileName": name, "type": _one_of(entry.get("type"), _DOC_TYPES, f"documentTypes[{index}].type")})
    return documents


def _claim_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "claim", row, "seller_id") or {}


def submit_a_claim(tk, files, documentTypes, payload):
    payload = _obj(payload, "payload")
    order_no = _text(payload.get("purchaseOrderNo"), "payload.purchaseOrderNo")
    order = _own(tk, "orders", order_no, column="purchase_order_id", label="purchase order")
    line_no = _text(payload.get("purchaseOrderLineNo"), "payload.purchaseOrderLineNo")
    line = tk.first("order_lines", {"order_id": order["order_id"], "line_number": line_no})
    if line is None:
        raise not_found(f"line of purchase order {order_no}", line_no)
    sales_no = _text(payload.get("salesOrderNo"), "payload.salesOrderNo")
    if order.get("customer_order_id") and sales_no != str(order["customer_order_id"]):
        raise validation_error(f"payload.salesOrderNo does not belong to purchase order {order_no}.", field="payload.salesOrderNo", expected=order["customer_order_id"])
    sales_line = _text(payload.get("salesOrderLineNo"), "payload.salesOrderLineNo")
    fulfiller_line = _text(payload.get("fulfillerLineId"), "payload.fulfillerLineId")
    return_order = _text(payload.get("returnOrderId"), "payload.returnOrderId")
    _own(tk, "customer_return_order", return_order, column="return_order_id", label="return order")
    kind = _one_of(payload.get("claimType"), _CLAIM_TYPES, "payload.claimType")
    ordered = int(float(line.get("quantity_amount") or 0))
    quantity = _whole(payload.get("quantity"), "payload.quantity", minimum=1)
    if quantity > ordered:
        raise validation_error(f"payload.quantity is {quantity}, but the order line holds {ordered} unit(s).", field="payload.quantity", ordered=ordered)
    twin = next((row for row in _mine(tk, "claim", {"purchase_order_no": order_no, "purchase_order_line_no": line_no, "claim_type": kind}) if row.get("claims_group") != "CLOSED"), None)
    if twin is not None:
        raise conflict(f"Claim {twin['claim_number']} of type {kind} is already open for this order line.", claim_number=twin["claim_number"])
    documents = _claim_documents(tk, files, documentTypes)
    charge = tk.first("order_line_charges", {"order_line_id": line["order_line_id"], "charge_type": "PRODUCT"}, order="rowid")
    per_item = _money(charge["charge_amount"]) if charge and charge.get("charge_amount") is not None else None
    tracking = tk.first("order_tracking", {"order_line_id": line["order_line_id"]}, order="rowid")
    shipping = tk.get("shipping_info", order["order_id"])
    customer = tk.get("customer", order.get("customer_id")) if order.get("customer_id") else None
    center = tk.get("fulfillment_center", order.get("fulfillment_center_id")) if order.get("fulfillment_center_id") else None
    now = tk.now("claim", "claim_date")
    day = tk.today().replace("-", "")
    number = None
    for sequence in range(1, 1000):
        number = f"CLM-{day}-{sequence:03d}"
        if not tk.db.exists("SELECT 1 FROM claim WHERE claim_number = :n", n=number):
            break
    claim = tk.insert(
        "claim",
        {
            "claim_id": _new_id(tk, "claim", "claim_id", "claim-", width=4, start=1001),
            "claim_number": number,
            "seller_id": _sid(tk),
            "purchase_order_no": order_no,
            "purchase_order_line_no": line_no,
            "sales_order_no": sales_no,
            "sales_order_line_no": sales_line,
            "fulfiller_line_id": fulfiller_line,
            "return_order_id": return_order,
            "claim_type": kind,
            "claim_status": "INITIATED",
            "claims_group": "OPEN",
            "quantity": quantity,
            "claim_amount": _money(per_item * quantity) if per_item is not None else None,
            "currency": (charge or {}).get("charge_currency") or CURRENCY,
            "tracking_no": tracking.get("tracking_number") if tracking else None,
            "carrier": str(tracking.get("carrier_name") or "").upper() or None if tracking else None,
            "payment_status": "PENDING",
            "customer_name": customer.get("full_name") if customer else None,
            "fulfillment_center_id": center["center_id"] if center else None,
            "fulfillment_center_name": center.get("center_name") if center else None,
            "ship_method": str(shipping.get("method_code") or "").upper() or None if shipping else None,
            "ordered_date": order.get("order_date"),
            "deliver_by_date": shipping.get("estimated_delivery_date") if shipping else None,
            "ship_by_date": shipping.get("estimated_ship_date") if shipping else None,
            "sku": line.get("sku"),
            "product_name": line.get("product_name"),
            "charges_per_item": per_item,
            "notes": _text(payload.get("notes"), "payload.notes", required=False),
            "documents": documents,
            "claim_date": now,
            "created_at": now,
            "updated_at": now,
        },
    )
    tk.insert("claim_history", {"history_id": _new_id(tk, "claim_history", "history_id", "hist-", width=4, start=1001), "claim_id": claim["claim_id"], "author": "Seller", "status": "INITIATED", "notes": "Claim submitted by seller", "documents": _dumps(documents), "timestamp": now, "created_at": now})
    return {"claim_number": number, "message": "Claim submitted.", "claim": _claim_view(tk, claim), "note": "No file is uploaded in this environment: the documents are recorded by file name and type only."}


def get_all_claims(tk, limit=None, offset=None, claimsGroup=None, claimNumber=None, purchaseOrderId=None, trackingNo=None, claimTypes=None, claimStatuses=None, sortBy=None, sortOrder=None):
    rows = _mine(tk, "claim")
    if claimsGroup is not None:
        group = _one_of(claimsGroup, ("OPEN", "ACTION_NEEDED", "CLOSED"), "claimsGroup")
        rows = [row for row in rows if row.get("claims_group") == group]
    if claimNumber not in (None, ""):
        rows = [row for row in rows if row.get("claim_number") == str(claimNumber).strip()]
    if purchaseOrderId not in (None, ""):
        rows = [row for row in rows if row.get("purchase_order_no") == str(purchaseOrderId).strip()]
    if trackingNo not in (None, ""):
        rows = [row for row in rows if row.get("tracking_no") == str(trackingNo).strip()]
    if claimTypes not in (None, ""):
        kinds = {_one_of(word, _CLAIM_TYPES, "claimTypes") for word in str(claimTypes).split(",") if word.strip()}
        rows = [row for row in rows if row.get("claim_type") in kinds]
    if claimStatuses not in (None, ""):
        statuses = {word.strip().upper() for word in str(claimStatuses).split(",") if word.strip()}
        rows = [row for row in rows if str(row.get("claim_status") or "").upper() in statuses]
    if sortBy is not None:
        _one_of(sortBy, ("claimDate",), "sortBy")
    descending = _one_of(sortOrder or "DESC", ("ASC", "DESC"), "sortOrder") == "DESC"
    rows.sort(key=lambda row: str(row["claim_id"]))
    rows.sort(key=lambda row: _dt(row.get("claim_date")) or datetime.min.replace(tzinfo=UTC), reverse=descending)
    part, paging = _page(rows, limit, offset, default=25, maximum=300)
    return {"claims": [_claim_view(tk, row) for row in part], **paging}


def get_claim_details(tk, claimNumber):
    return {"claim": _claim_view(tk, _claim(tk, claimNumber))}


def submit_additional_information(tk, claimNumber, files, documentTypes, notes=None):
    claim = _claim(tk, claimNumber)
    if claim.get("claims_group") != "ACTION_NEEDED":
        raise invalid_transition(
            f"Additional information can only be sent for a claim that waits for it (group ACTION_NEEDED); claim {claim['claim_number']} is {claim.get('claims_group')} / {claim.get('claim_status')}.",
            claims_group=claim.get("claims_group"),
            claim_status=claim.get("claim_status"),
        )
    added = _claim_documents(tk, files, documentTypes)
    present = {str(document.get("fileName") or "").lower() for document in _j(claim.get("documents"), [])}
    for document in added:
        if document["fileName"].lower() in present:
            raise conflict(f"The claim already has a document named {document['fileName']!r}.", file_name=document["fileName"])
    text = _text(notes, "notes", required=False)
    now = tk.now("claim", "updated_at")
    updated = tk.update("claim", claim["claim_id"], {"documents": [*_j(claim.get("documents"), []), *added], "claims_group": "OPEN", "updated_at": now})
    tk.insert("claim_history", {"history_id": _new_id(tk, "claim_history", "history_id", "hist-", width=4, start=1001), "claim_id": claim["claim_id"], "author": "Seller", "status": claim.get("claim_status"), "notes": text or "Additional information submitted by seller", "documents": _dumps(added), "timestamp": now, "created_at": now})
    return {
        "claim_number": claim["claim_number"],
        "message": "Additional information submitted.",
        "documents_added": added,
        "claim": _claim_view(tk, updated),
        "note": "No file is uploaded in this environment: the documents are recorded by file name and type only. The claim is back with Walmart (group OPEN); its status is unchanged.",
    }


def get_claim_history(tk, claimNumber):
    claim = _claim(tk, claimNumber)
    rows = tk.find("claim_history", {"claim_id": claim["claim_id"]})
    rows.sort(key=lambda row: (_dt(row.get("timestamp")) or datetime.min.replace(tzinfo=UTC), str(row["history_id"])))
    history = []
    for row in rows:
        shown = _out(tk, "claim_history", row, "claim_id") or {}
        shown["documents"] = _j(row.get("documents"), [])
        history.append(shown)
    return {"claim_number": claim["claim_number"], "current_status": claim.get("claim_status"), "claims_group": claim.get("claims_group"), "history": history}


def download_claim_documents(tk, claimNumber, documentIds):
    claim = _claim(tk, claimNumber)
    stored = {str(document.get("id")): document for document in _j(claim.get("documents"), [])}
    found = []
    for ident in dict.fromkeys(_text(value, "documentIds") for value in _items(documentIds, "documentIds")):
        if ident not in stored:
            raise not_found(f"document of claim {claim['claim_number']}", ident)
        found.append(stored[ident])
    return {"claim_number": claim["claim_number"], "documents": found, "note": "No ZIP file is produced in this environment; the stored details of the requested documents are returned instead."}


# ======================================================================================================
# Duplicate-item disputes
# ======================================================================================================
_PRODUCT_ID_COLUMNS = {"WPID": "wpid", "SKU": "sku", "UPC": "upc", "GTIN": "gtin"}


def _issues(issues: Any) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for index, issue in enumerate(_items(issues, "issues", maximum=100)):
        pair = (_text(_obj(issue, "issues entry").get("productId"), f"issues[{index}].productId"), _one_of(issue.get("productIdType"), tuple(_PRODUCT_ID_COLUMNS), f"issues[{index}].productIdType"))
        if pair in found:
            raise validation_error(f"issues names {pair[1]} {pair[0]!r} twice.", field=f"issues[{index}]")
        found.append(pair)
    return found


def _latest_dispute(tk, product_id: str, id_type: str) -> dict[str, Any] | None:
    rows = _mine(tk, "disputes", {"product_id": product_id, "product_id_type": id_type})
    rows.sort(key=lambda row: (_dt(row.get("last_updated_date")) or datetime.min.replace(tzinfo=UTC), str(row["dispute_id"])))
    return rows[-1] if rows else None


def dispute_status(tk, issues):
    results = []
    for product_id, id_type in _issues(issues):
        row = _latest_dispute(tk, product_id, id_type)
        if row is None:
            results.append({"product_id": product_id, "product_id_type": id_type, "status": None, "found": False, "message": "You have no dispute for this product."})
        else:
            shown = _out(tk, "disputes", row, "seller_id", "request_type") or {}
            results.append({"product_id": product_id, "product_id_type": id_type, "status": row.get("dispute_status"), "found": True, "last_updated_date": row.get("last_updated_date"), "dispute": shown})
    return {"items": results, "total_count": len(results), "found_count": sum(1 for row in results if row["found"])}


def dispute_submission(tk, issues):
    created = []
    for product_id, id_type in _issues(issues):
        item = next(iter(_mine(tk, "item", {_PRODUCT_ID_COLUMNS[id_type]: product_id})), None)
        if item is None:
            raise not_found(f"item with {id_type}", product_id)
        current = _latest_dispute(tk, product_id, id_type)
        if current is not None and current.get("dispute_status") in ("IN_REVIEW", "PROCESSING"):
            raise conflict(f"Dispute {current['dispute_id']} for {id_type} {product_id!r} is still {current['dispute_status']}.", dispute_id=current["dispute_id"], dispute_status=current["dispute_status"])
        now = tk.now("disputes", "created_at")
        created.append(
            tk.insert(
                "disputes",
                {
                    "dispute_id": _new_id(tk, "disputes", "dispute_id", "dispute_", width=3, start=101),
                    "seller_id": _sid(tk),
                    "product_id": product_id,
                    "product_id_type": id_type,
                    "dispute_status": "IN_REVIEW",
                    "request_type": "contest",
                    "last_updated_date": now,
                    "status_reason": "Dispute contest submitted",
                    "item_name": item.get("product_name"),
                    "item_description": item.get("product_description"),
                    "changed_by": "Seller",
                    "notes": "Contest submission received",
                    "created_at": now,
                    "updated_at": now,
                    "raw_json": {"request_type": "contest_submission"},
                },
            )
        )
    return {"status": "ACKNOWLEDGED", "disputes": _outs(tk, "disputes", created, "seller_id"), "note": "The disputes are recorded as IN_REVIEW. Nobody reviews them in this environment, so their status does not change by itself."}


# ======================================================================================================
# Feeds
# ======================================================================================================
def _feed_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "feed", row) or {}


def _own_feed(tk, feed_id: Any) -> dict[str, Any]:
    return _own(tk, "feed", _text(feed_id, "feedId"), owner="partner_id", label="feed")


def _new_feed(tk, feed_type: str, results: list[dict[str, Any]], *, file_name: str | None = None, errors: list[tuple[str, str]] | None = None, feed_id: str | None = None) -> dict[str, Any]:
    """Record a feed that was processed inside the call.

    ``results`` holds one entry per item: ``sku``, optional ``item`` (the catalog row) and, for an item that
    was refused, ``error`` = (code, description). ``errors`` are problems of the feed as a whole.
    """
    feed_id = feed_id or _hex_id(tk, "feed", "feed_id", 32) + "@AQYBAQA"
    failed = [entry for entry in results if entry.get("error")]
    stamp = _millis(tk.ctx.now())
    feed = tk.insert(
        "feed",
        {
            "feed_id": feed_id,
            "feed_source": "SELLER",
            "feed_type": feed_type,
            "partner_id": _sid(tk),
            "file_name": file_name,
            "items_received": len(results),
            "items_succeeded": len(results) - len(failed),
            "items_failed": len(failed),
            "items_processing": 0,
            "item_data_error_count": len(failed),
            "item_system_error_count": 0,
            "item_timeout_error_count": 0,
            "feed_status": "ERROR" if errors else "PROCESSED",
            "feed_date": stamp,
            "modified_dtm": stamp,
        },
    )
    for code, description in errors or []:
        tk.insert("feed_error", {"feed_id": feed_id, "error_type": "DATA_ERROR", "error_code": code, "error_description": description})
    for index, entry in enumerate(results):
        item = entry.get("item") or {}
        status_id = tk.ctx.ids.next_int("item_ingestion_status.id", table="item_ingestion_status", column="id")
        tk.insert(
            "item_ingestion_status",
            {"id": status_id, "feed_id": feed_id, "mart_id": 0, "sku": entry.get("sku"), "wpid": item.get("wpid"), "item_id": item.get("item_id"), "ingestion_status": "DATA_ERROR" if entry.get("error") else "SUCCESS", "index": index},
        )
        if entry.get("error"):
            tk.insert("item_ingestion_error", {"item_status_id": status_id, "feed_id": feed_id, "error_type": "DATA_ERROR", "error_code": entry["error"][0], "error_description": entry["error"][1]})
    return feed


def _feed_result(tk, feed: dict[str, Any], results: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    return {
        "feed_id": feed["feed_id"],
        "feed_type": feed.get("feed_type"),
        "feed_status": feed.get("feed_status"),
        "items_received": feed.get("items_received"),
        "items_succeeded": feed.get("items_succeeded"),
        "items_failed": feed.get("items_failed"),
        "item_results": [{"sku": entry.get("sku"), "status": "DATA_ERROR" if entry.get("error") else "SUCCESS", **({"error_code": entry["error"][0], "error_description": entry["error"][1]} if entry.get("error") else {})} for entry in results],
        **extra,
        "note": FEED_NOTE,
    }


def _feed_items(tk, feed_id: str) -> list[dict[str, Any]]:
    rows = tk.find("item_ingestion_status", {"feed_id": feed_id}, order="id")
    errors: dict[Any, list[dict[str, Any]]] = {}
    for error in tk.find("item_ingestion_error", {"feed_id": feed_id}, order="rowid"):
        errors.setdefault(error.get("item_status_id"), []).append({"type": error.get("error_type"), "code": error.get("error_code"), "description": error.get("error_description")})
    shown = []
    for row in rows:
        view = _out(tk, "item_ingestion_status", row, "id", "feed_id") or {}
        view["ingestion_errors"] = errors.get(row["id"], [])
        shown.append(view)
    return shown


def all_feed_statuses(tk, feedId=None, offset=None, limit=None):
    rows = _mine(tk, "feed", owner="partner_id")
    if feedId not in (None, ""):
        rows = [_own_feed(tk, feedId)]
    rows.sort(key=lambda row: str(row["feed_id"]))
    rows.sort(key=lambda row: int(row.get("feed_date") or 0), reverse=True)
    part, paging = _page(rows, limit, offset, default=50, maximum=50)
    return {"feeds": [_feed_view(tk, row) for row in part], **paging}


def feed_item_status(tk, feedId, includeDetails=None, offset=None, limit=None):
    feed = _own_feed(tk, feedId)
    details = bool(_flag(includeDetails, "includeDetails"))
    errors = [{"type": row.get("error_type"), "code": row.get("error_code"), "description": row.get("error_description")} for row in tk.find("feed_error", {"feed_id": feed["feed_id"]}, order="rowid")]
    result = {"feed": _feed_view(tk, feed), "ingestion_errors": errors, "include_details": details}
    if details:
        part, paging = _page(_feed_items(tk, feed["feed_id"]), limit, offset, default=50, maximum=50)
        result.update({"item_details": part, **paging})
    else:
        _page([], limit, offset, default=50, maximum=50)
    return result


def get_feed_error_report(tk, feedId, feedType):
    feed = _own_feed(tk, feedId)
    kind = _one_of(feedType, ("FITMENT_ACES", "FITMENT_PIES"), "feedType")
    if feed.get("feed_type") != kind:
        raise validation_error(f"Feed {feed['feed_id']} is a {feed.get('feed_type')} feed, not {kind}. Error reports exist for FITMENT_ACES and FITMENT_PIES feeds only.", field="feedType", feed_type=feed.get("feed_type"))
    rows = [{"level": "FEED", "sku": None, "error_type": row.get("error_type"), "error_code": row.get("error_code"), "error_description": row.get("error_description")} for row in tk.find("feed_error", {"feed_id": feed["feed_id"]}, order="rowid")]
    for item in _feed_items(tk, feed["feed_id"]):
        for error in item["ingestion_errors"]:
            rows.append({"level": "ITEM", "sku": item.get("sku"), "index": item.get("index"), "error_type": error["type"], "error_code": error["code"], "error_description": error["description"]})
    return {"feed_id": feed["feed_id"], "feed_type": kind, "feed_status": feed.get("feed_status"), "errors": rows, "total_count": len(rows), "note": NO_FILE}


# ======================================================================================================
# WFS inbound: inbound orders, shipments, receiving labels
# ======================================================================================================
_INBOUND_LOCKED = ("RECEIVING", "IN_PROGRESS", "IN-PROGRESS", "CLOSED", "CANCELLED", "ERROR")


def _address(tk, line1: Any, line2: Any, city: Any, state: Any, postal: Any, country: Any, kind: str, field: str) -> str:
    """The id of the stored address with these lines - the existing row when there is one, else a new one."""
    line1 = _text(line1, f"{field}.addressLine1")
    city = _text(city, f"{field}.city")
    state = (_text(state, f"{field}.state") or "").upper()
    postal = _text(postal, f"{field}.postalCode")
    country = (_text(country, f"{field}.countryCode") or "").upper()
    line2 = _text(line2, f"{field}.addressLine2", required=False)
    for row in tk.find("address", {"postal_code": postal}):
        if str(row.get("address_line_1") or "").strip().lower() == line1.lower() and str(row.get("city") or "").strip().lower() == city.lower() and str(row.get("address_line_2") or "").strip().lower() == (line2 or "").lower():
            return row["address_id"]
    row = tk.insert("address", {"address_id": _new_id(tk, "address", "address_id", "addr-", width=4, start=1001), "address_type": kind, "address_line_1": line1, "address_line_2": line2, "city": city, "region_code": state, "postal_code": postal, "country_code": country})
    return row["address_id"]


def _address_view(tk, address_id: Any) -> dict[str, Any] | None:
    return _out(tk, "address", tk.get("address", address_id), "latitude", "longitude") if address_id else None


def _inbound_shipment(tk, shipment_id: Any) -> dict[str, Any]:
    return _own(tk, "inbound_shipment", _text(shipment_id, "shipmentId"), label="inbound shipment")


def _inbound_order(tk, order_id: Any) -> dict[str, Any]:
    return _own(tk, "inbound_order", _text(order_id, "inboundOrderId"), label="inbound order")


def _shipment_open(shipment: dict[str, Any], action: str) -> None:
    status = str(shipment.get("shipment_status") or "").upper()
    if status in _INBOUND_LOCKED:
        raise invalid_transition(f"{action} is not possible: shipment {shipment['shipment_id']} is {shipment.get('shipment_status')}.", shipment_status=shipment.get("shipment_status"))


def _shipment_view(tk, row: dict[str, Any], *, items: bool = False) -> dict[str, Any]:
    shown = _out(tk, "inbound_shipment", row, "seller_id") or {}
    shown["ship_to_address"] = _address_view(tk, row.get("ship_to_address_id"))
    if items:
        shown["items"] = _outs(tk, "inbound_shipment_item", tk.find("inbound_shipment_item", {"shipment_id": row["shipment_id"]}, order="item_id"))
    return shown


def _wfs_centers(tk) -> list[dict[str, Any]]:
    return [row for row in tk.find("fulfillment_center", {"is_wfs_center": 1}, order="center_id") if row.get("is_active")]


def _inbound_plan(tk, return_address: Any, order_items: Any) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    """Check an inbound request and work out which WFS centre each item goes to.

    An item that names a ``shipNode`` goes there. The others go to the WFS centre in the state of the
    return address, or - when there is none - to the first active WFS centre in id order.
    """
    address = _obj(return_address, "returnAddress")
    for name in ("addressLine1", "city", "stateCode", "countryCode", "postalCode"):
        _text(address.get(name), f"returnAddress.{name}")
    centers = {row["center_id"]: row for row in _wfs_centers(tk)}
    if not centers:
        raise conflict("There is no active WFS fulfilment centre to ship to.")
    state = str(address.get("stateCode") or "").upper()
    default = next((row["center_id"] for row in centers.values() if str((tk.get("address", row.get("address_id")) or {}).get("region_code") or "").upper() == state), None) or sorted(centers)[0]
    plan: dict[str, list[dict[str, Any]]] = {}
    skus: set[str] = set()
    products: set[str] = set()
    for index, entry in enumerate(_items(order_items, "orderItems", maximum=5000)):
        field = f"orderItems[{index}]"
        entry = _obj(entry, field)
        sku = _text(entry.get("sku"), f"{field}.sku")
        item = next(iter(_mine(tk, "item", {"sku": sku})), None)
        if item is None:
            raise not_found("item (SKU)", sku)
        if not item.get("is_wfs_eligible"):
            raise validation_error(f"SKU {sku!r} is not in the WFS catalog: convert the item for WFS first.", field=f"{field}.sku", sku=sku)
        product = _text(entry.get("productId"), f"{field}.productId")
        _one_of(entry.get("productType") or "GTIN", ("GTIN",), f"{field}.productType")
        if not re.fullmatch(r"\d{12,14}", product):
            raise validation_error(f"{field}.productId must be a GTIN of 12 to 14 digits.", field=f"{field}.productId", value=product)
        if product.lstrip("0") not in {str(item.get("gtin") or "").lstrip("0"), str(item.get("upc") or "").lstrip("0")}:
            raise validation_error(f"{field}.productId is not the GTIN of SKU {sku!r}.", field=f"{field}.productId", sku=sku)
        if sku in skus or product in products:
            raise validation_error(f"orderItems names SKU {sku!r} / product {product} more than once.", field=field)
        skus.add(sku)
        products.add(product)
        expected = _when(entry.get("expectedDeliveryDate"), f"{field}.expectedDeliveryDate")
        if expected is None:
            raise validation_error(f"{field}.expectedDeliveryDate is required.", field=f"{field}.expectedDeliveryDate")
        if expected <= tk.ctx.now():
            raise validation_error(f"{field}.expectedDeliveryDate must be in the future.", field=f"{field}.expectedDeliveryDate", now=_iso(tk.ctx.now()))
        node = _text(entry.get("shipNode"), f"{field}.shipNode", required=False) or default
        if node not in centers:
            raise not_found("WFS fulfilment centre (shipNode)", node)
        services = [_one_of(_obj(service, f"{field}.addOnServices entry").get("serviceType"), ("LABEL", "BAG", "TAPE", "WRAP"), f"{field}.addOnServices.serviceType") for service in _items(entry.get("addOnServices"), f"{field}.addOnServices", required=False)]
        plan.setdefault(node, []).append(
            {
                "product_id": product,
                "product_type": "GTIN",
                "sku": sku,
                "item_desc": _text(entry.get("itemDesc"), f"{field}.itemDesc"),
                "item_qty": _whole(entry.get("itemQty"), f"{field}.itemQty", minimum=1),
                "vendor_pack_qty": _whole(entry.get("vendorPackQty"), f"{field}.vendorPackQty", minimum=1),
                "inner_pack_qty": _whole(entry.get("innerPackQty"), f"{field}.innerPackQty", minimum=1),
                "expected_delivery_date": _iso(expected),
                "add_on_services": services or None,
                "dimensions": entry.get("dimensions"),
                "item_weight_qty": _amount(entry["itemWeightQty"], f"{field}.itemWeightQty") if entry.get("itemWeightQty") is not None else None,
                "non_sort_item": bool(entry.get("nonSortItem")) if entry.get("nonSortItem") is not None else None,
                "ship_node": node,
            }
        )
    return address, plan


def _plan_view(tk, plan: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    shown = []
    for node in sorted(plan):
        center = tk.get("fulfillment_center", node) or {}
        shown.append(
            {
                "ship_node": node,
                "center_name": center.get("center_name"),
                "ship_to_address": _address_view(tk, center.get("address_id")),
                "units": sum(entry["item_qty"] for entry in plan[node]),
                "expected_delivery_date": max(entry["expected_delivery_date"] for entry in plan[node]),
                "items": [{"sku": entry["sku"], "product_id": entry["product_id"], "item_qty": entry["item_qty"]} for entry in plan[node]],
            }
        )
    return shown


def create_inbound_shipment(tk, inboundOrderId, returnAddress, inboundServices=None, orderItems=None):
    order_id = _text(inboundOrderId, "inboundOrderId", limit=100)
    if tk.get("inbound_order", order_id) is not None:
        raise conflict(f"Inbound order id {order_id!r} has already been used.", inbound_order_id=order_id)
    address, plan = _inbound_plan(tk, returnAddress, orderItems)
    service = str(_obj(inboundServices, "inboundServices", required=False).get("inventoryTransferService") or "N").strip().upper()
    transfer = "Y" if service in ("Y", "YES", "TRUE") else "N"
    return_address_id = _address(tk, address.get("addressLine1"), address.get("addressLine2"), address.get("city"), address.get("stateCode"), address.get("postalCode"), address.get("countryCode"), "return", "returnAddress")
    now = _iso(tk.ctx.now())
    every = [entry for entries in plan.values() for entry in entries]
    first_node = sorted(plan)[0]
    tk.insert(
        "inbound_order",
        {
            "inbound_order_id": order_id,
            "seller_id": _sid(tk),
            "fulfillment_center_id": first_node,
            "return_address_id": return_address_id,
            "order_status": "PENDING_SHIPMENT_DETAILS",
            "expected_delivery_date": max(entry["expected_delivery_date"] for entry in every),
            "total_units": sum(entry["item_qty"] for entry in every),
            "received_units": 0,
            "inventory_transfer_service": transfer,
            "created_at": now,
            "updated_at": now,
        },
    )
    shipments = []
    for node in sorted(plan):
        center = tk.get("fulfillment_center", node) or {}
        shipment_id = _new_id(tk, "inbound_shipment", "shipment_id", "INB-SHIP-", width=3, start=101)
        tk.insert(
            "inbound_shipment",
            {
                "shipment_id": shipment_id,
                "inbound_order_id": order_id,
                "seller_id": _sid(tk),
                "fulfillment_center_id": node,
                "ship_to_address_id": center.get("address_id"),
                "shipment_status": "PENDING_SHIPMENT_DETAILS",
                "shipment_units": sum(entry["item_qty"] for entry in plan[node]),
                "received_units": 0,
                "expected_delivery_date": max(entry["expected_delivery_date"] for entry in plan[node]),
                "created_at": now,
                "updated_at": now,
            },
        )
        for entry in plan[node]:
            tk.insert("inbound_shipment_item", {"item_id": _new_id(tk, "inbound_shipment_item", "item_id", "INB-ITEM-", width=3, start=101), "shipment_id": shipment_id, "received_qty": 0, "damaged_qty": 0, "created_at": now, "updated_at": now, **entry})
        shipments.append(_shipment_view(tk, tk.require("inbound_shipment", shipment_id), items=True))
    return {"status": "OK", "inbound_order": _out(tk, "inbound_order", tk.require("inbound_order", order_id), "seller_id"), "shipments": shipments}


def fetch_inbound_preview(tk, header, payload):
    _obj(header, "header")
    payload = _obj(payload, "payload")
    order_id = _text(payload.get("inboundOrderId"), "payload.inboundOrderId", limit=50)
    _address_fields, plan = _inbound_plan(tk, payload.get("returnAddress"), payload.get("orderItems"))
    return {
        "inbound_order_id": order_id,
        "inbound_order_id_available": tk.get("inbound_order", order_id) is None,
        "destinations": _plan_view(tk, plan),
        "total_units": sum(entry["item_qty"] for entries in plan.values() for entry in entries),
        "inventory_transfer_service_fees": None,
        "note": "A preview only: nothing is stored. The destinations are the WFS centres create_inbound_shipment would choose. The data holds no fee schedule for the Inventory Transfer Service, so no fees are projected.",
    }


def get_shipments(tk, offset=None, limit=None, inboundOrderId=None, shipmentId=None, status=None, fromCreateDate=None, toCreateDate=None):
    start, end = _when(fromCreateDate, "fromCreateDate"), _when(toCreateDate, "toCreateDate", end_of_day=True)
    _range(start, end, "fromCreateDate", "toCreateDate")
    rows = _mine(tk, "inbound_shipment")
    if inboundOrderId not in (None, ""):
        rows = [row for row in rows if row.get("inbound_order_id") == _inbound_order(tk, inboundOrderId)["inbound_order_id"]]
    if shipmentId not in (None, ""):
        rows = [row for row in rows if row["shipment_id"] == _inbound_shipment(tk, shipmentId)["shipment_id"]]
    if status not in (None, ""):
        rows = [row for row in rows if str(row.get("shipment_status") or "").upper() == str(status).strip().upper()]
    rows = [row for row in rows if _in_range(row.get("created_at"), start, end)]
    rows.sort(key=lambda row: str(row["shipment_id"]))
    rows.sort(key=lambda row: _dt(row.get("created_at")) or datetime.min.replace(tzinfo=UTC), reverse=True)
    part, paging = _page(rows, limit, offset, default=10, maximum=200)
    return {"shipments": [_shipment_view(tk, row) for row in part], **paging}


def get_inbound_shipment_items(tk, offset=None, limit=None, shipmentId=None):
    shipments = [_inbound_shipment(tk, shipmentId)] if shipmentId not in (None, "") else sorted(_mine(tk, "inbound_shipment"), key=lambda row: str(row["shipment_id"]))
    rows = []
    for shipment in shipments:
        for item in tk.find("inbound_shipment_item", {"shipment_id": shipment["shipment_id"]}, order="item_id"):
            shown = _out(tk, "inbound_shipment_item", item) or {}
            shown["inbound_order_id"] = shipment.get("inbound_order_id")
            shown["shipment_status"] = shipment.get("shipment_status")
            rows.append(shown)
    part, paging = _page(rows, limit, offset, default=10, maximum=200)
    return {"items": part, **paging}


def get_inbound_shipment_errors(tk, offset=None, limit=None, inboundOrderId=None):
    orders = [_inbound_order(tk, inboundOrderId)] if inboundOrderId not in (None, "") else sorted(_mine(tk, "inbound_order"), key=lambda row: str(row["inbound_order_id"]))
    rows = []
    for order in orders:
        errors = (_j(order.get("raw_json"), {}) or {}).get("errors") or []
        if str(order.get("order_status") or "").upper() == "ERROR" or errors:
            rows.append({"inbound_order_id": order["inbound_order_id"], "order_status": order.get("order_status"), "created_at": order.get("created_at"), "errors": errors})
    part, paging = _page(rows, limit, offset, default=10, maximum=200)
    return {"inbound_order_errors": part, **paging, "note": "In this environment a faulty inbound request is refused at once by create_inbound_shipment; the errors listed here are those of the inbound orders the data already holds."}


def update_shipment_quantities(tk, inboundOrderId, shipmentId, orderItems):
    order = _inbound_order(tk, inboundOrderId)
    shipment = _inbound_shipment(tk, shipmentId)
    if shipment.get("inbound_order_id") != order["inbound_order_id"]:
        raise not_found(f"shipment of inbound order {order['inbound_order_id']}", shipment["shipment_id"])
    _shipment_open(shipment, "Changing quantities")
    stored = {row["sku"]: row for row in tk.find("inbound_shipment_item", {"shipment_id": shipment["shipment_id"]}, order="item_id")}
    wanted: dict[str, int] = {}
    for index, entry in enumerate(_items(orderItems, "orderItems", maximum=5000)):
        sku = _text(_obj(entry, "orderItems entry").get("sku"), f"orderItems[{index}].sku")
        if sku in wanted:
            raise validation_error(f"orderItems names SKU {sku!r} twice.", field=f"orderItems[{index}].sku")
        if sku not in stored:
            raise not_found(f"SKU in shipment {shipment['shipment_id']}", sku)
        quantity = _whole(entry.get("updatedShipmentQty"), f"orderItems[{index}].updatedShipmentQty", minimum=0)
        if quantity - int(stored[sku].get("item_qty") or 0) > 6:
            raise limit_exceeded(f"SKU {sku!r}: at most 6 units can be added to a shipment ({stored[sku].get('item_qty')} now, {quantity} asked).", sku=sku, current=stored[sku].get("item_qty"), maximum_addition=6)
        wanted[sku] = quantity
    final = {sku: wanted.get(sku, int(row.get("item_qty") or 0)) for sku, row in stored.items()}
    if not any(final.values()):
        raise validation_error("Not every SKU of a shipment can be set to 0; cancel the inbound order instead.", field="orderItems")
    now = _iso(tk.ctx.now())
    for sku, quantity in wanted.items():
        tk.update("inbound_shipment_item", stored[sku]["item_id"], {"item_qty": quantity, "updated_at": now})
    tk.update("inbound_shipment", shipment["shipment_id"], {"shipment_units": sum(final.values()), "updated_at": now})
    total = sum(int(row.get("shipment_units") or 0) for row in tk.find("inbound_shipment", {"inbound_order_id": order["inbound_order_id"]}))
    tk.update("inbound_order", order["inbound_order_id"], {"total_units": total, "updated_at": now})
    return {"status": "OK", "shipment": _shipment_view(tk, tk.require("inbound_shipment", shipment["shipment_id"]), items=True), "inbound_order_total_units": total}


def update_shipment_tracking(tk, shipmentId, carrierName, trackingInfo=None):
    shipment = _inbound_shipment(tk, shipmentId)
    _shipment_open(shipment, "Adding tracking information")
    carrier = _text(carrierName, "carrierName")
    numbers = list(dict.fromkeys(_text(value, "trackingInfo") for value in _items(trackingInfo, "trackingInfo", maximum=100)))
    now = _iso(tk.ctx.now())
    changes: dict[str, Any] = {"carrier_name": carrier, "tracking_numbers": numbers, "updated_at": now}
    moved = str(shipment.get("shipment_status") or "").upper() == "PENDING_SHIPMENT_DETAILS"
    if moved:
        changes["shipment_status"] = "AWAITING_DELIVERY"
    tk.update("inbound_shipment", shipment["shipment_id"], changes)
    order = tk.get("inbound_order", shipment.get("inbound_order_id"))
    if moved and order and str(order.get("order_status") or "").upper() == "PENDING_SHIPMENT_DETAILS" and not any(str(row.get("shipment_status") or "").upper() == "PENDING_SHIPMENT_DETAILS" for row in tk.find("inbound_shipment", {"inbound_order_id": order["inbound_order_id"]})):
        tk.update("inbound_order", order["inbound_order_id"], {"order_status": "AWAITING_DELIVERY", "updated_at": now})
    return {
        "status": "OK",
        "shipment": _shipment_view(tk, tk.require("inbound_shipment", shipment["shipment_id"])),
        "note": ("The shipment had been waiting for its shipment details and is now AWAITING_DELIVERY. " if moved else "") + "No carrier is asked in this environment, so the expected delivery date is not recalculated.",
    }


def cancel_inbound_shipment(tk, inboundOrderId):
    order = _inbound_order(tk, inboundOrderId)
    shipments = tk.find("inbound_shipment", {"inbound_order_id": order["inbound_order_id"]}, order="shipment_id")
    blocking = [row for row in shipments if str(row.get("shipment_status") or "").upper() in ("RECEIVING", "IN_PROGRESS", "CLOSED")]
    status = str(order.get("order_status") or "").upper()
    if status in ("RECEIVING", "IN_PROGRESS", "CLOSED", "CANCELLED", "ERROR") or blocking:
        raise invalid_transition(f"Inbound order {order['inbound_order_id']} is {order.get('order_status')}: it can only be cancelled before any shipment arrives at a WFS centre.", order_status=order.get("order_status"))
    now = _iso(tk.ctx.now())
    tk.update("inbound_order", order["inbound_order_id"], {"order_status": "CANCELLED", "updated_at": now})
    for row in shipments:
        tk.update("inbound_shipment", row["shipment_id"], {"shipment_status": "CANCELLED", "updated_at": now})
    confirmed = [row["quote_id"] for row in shipments for row in tk.find("carrier_rate_quote", {"shipment_id": row["shipment_id"], "quote_status": "CONFIRMED"})]
    result = {"status": "OK", "inbound_order": _out(tk, "inbound_order", tk.require("inbound_order", order["inbound_order_id"]), "seller_id"), "cancelled_shipments": [row["shipment_id"] for row in shipments]}
    if confirmed:
        result["note"] = f"Confirmed carrier quotes of these shipments are not cancelled by this tool: {', '.join(confirmed)}."
    return result


def hazmat_items_on_hold(tk, query=None, filters=None, sort=None):
    rows = _mine(tk, "hazmat_item")
    query = _obj(query, "query", required=False)
    if query:
        column = _one_of(query.get("field"), ("sku", "gtin"), "query.field")
        value = (_text(query.get("value"), "query.value") or "").lower()
        rows = [row for row in rows if str(row.get(column) or "").lower() == value]
    for index, entry in enumerate(_items(filters, "filters", required=False)):
        _one_of(_obj(entry, "filters entry").get("field") or "status", ("status",), f"filters[{index}].field")
        _one_of(entry.get("op") or "equals", ("equals",), f"filters[{index}].op")
        statuses = {_one_of(value, ("PROHIBITED", "IN_REVIEW", "ACTION_NEEDED"), f"filters[{index}].values") for value in _items(entry.get("values"), f"filters[{index}].values")}
        rows = [row for row in rows if row.get("hazmat_status") in statuses]
    sort = _obj(sort, "sort", required=False)
    column = {"createdAt": "created_at", "updatedAt": "updated_at"}[_one_of(sort.get("field") or "createdAt", ("createdAt", "updatedAt"), "sort.field")]
    descending = _one_of(sort.get("order") or "DESC", ("ASC", "DESC"), "sort.order") == "DESC"
    rows.sort(key=lambda row: str(row["hazmat_item_id"]))
    rows.sort(key=lambda row: _dt(row.get(column)) or datetime.min.replace(tzinfo=UTC), reverse=descending)
    return {"items": _outs(tk, "hazmat_item", rows, "seller_id"), "total_count": len(rows)}


def convert_items_for_wfs(tk, file, feedType="OMNI_WFS"):
    _one_of(feedType or "OMNI_WFS", ("OMNI_WFS",), "feedType")
    payload = _file_payload(file)
    entries = payload if isinstance(payload, list) else next((value for value in payload.values() if isinstance(value, list)), None) if isinstance(payload, dict) else None
    if not entries:
        raise validation_error("file must list the items to convert: JSON such as [{\"sku\": \"...\"}] or delimited text with a sku column.", field="file")
    results = []
    seen: set[str] = set()
    for entry in entries:
        sku = str(_pick(entry, "sku", "sellerSku") or "").strip() if isinstance(entry, dict) else str(entry).strip()
        item = next(iter(_mine(tk, "item", {"sku": sku})), None) if sku else None
        if not sku:
            results.append({"sku": None, "error": ("MISSING_SKU", "The entry names no SKU.")})
        elif sku in seen:
            results.append({"sku": sku, "error": ("DUPLICATE_SKU", "The SKU appears more than once in the feed.")})
        elif item is None:
            results.append({"sku": sku, "error": ("SKU_NOT_FOUND", "The SKU is not in your catalog.")})
        elif item.get("is_wfs_eligible"):
            results.append({"sku": sku, "item": item, "error": ("ALREADY_WFS", "The item is already set up for WFS.")})
        else:
            tk.update("item", item["item_id"], {"is_wfs_eligible": True})
            results.append({"sku": sku, "item": item})
        seen.add(sku)
    feed = _new_feed(tk, "OMNI_WFS", results)
    return _feed_result(tk, feed, results, converted=[entry["sku"] for entry in results if not entry.get("error")])


# ------------------------------------------------------------------------------------------ labels
def _record_label(tk, shipment: dict[str, Any], kind: str, *, size: str | None = None, layout: str | None = None, load_types: Any = None, ship_date: str | None = None, quote_id: str | None = None) -> dict[str, Any]:
    return tk.insert(
        "inbound_shipment_label",
        {
            "label_id": _new_id(tk, "inbound_shipment_label", "label_id", "LBL-", width=5, start=1),
            "shipment_id": shipment["shipment_id"],
            "seller_id": _sid(tk),
            "label_type": kind,
            "label_size": size,
            "label_format": layout,
            "load_types": load_types,
            "ship_date": ship_date,
            "quote_id": quote_id,
            "label_status": "GENERATED",
            "requested_at": _iso(tk.ctx.now()),
        },
    )


def _label_content(tk, shipment: dict[str, Any]) -> dict[str, Any]:
    center = tk.get("fulfillment_center", shipment.get("fulfillment_center_id")) or {}
    return {
        "inbound_order_id": shipment.get("inbound_order_id"),
        "shipment_id": shipment["shipment_id"],
        "ship_to": {"center_id": center.get("center_id"), "center_name": center.get("center_name"), "address": _address_view(tk, shipment.get("ship_to_address_id"))},
        "shipment_units": shipment.get("shipment_units"),
        "items": [{"sku": row["sku"], "item_desc": row.get("item_desc"), "item_qty": row.get("item_qty")} for row in tk.find("inbound_shipment_item", {"shipment_id": shipment["shipment_id"]}, order="item_id")],
    }


def _receiving_label(tk, shipment_id: Any, size: Any, layout: Any, load_types: Any) -> dict[str, Any]:
    shipment = _inbound_shipment(tk, shipment_id)
    if str(shipment.get("shipment_status") or "").upper() in ("CLOSED", "CANCELLED", "ERROR"):
        raise invalid_transition(f"Shipment {shipment['shipment_id']} is {shipment.get('shipment_status')}: no receiving label can be made for it.", shipment_status=shipment.get("shipment_status"))
    size = _one_of(size or "X4_6", ("X4_6", "X4_3"), "labelSize")
    layout = _one_of(layout or "PDF", ("PDF", "ZPL"), "labelFormat")
    if layout == "ZPL" and size != "X4_6":
        raise validation_error("ZPL labels exist in the size X4_6 only.", field="labelFormat", label_size=size)
    loads = []
    for index, entry in enumerate(_items(load_types, "loadTypes", required=False)):
        loads.append({"count": _whole(_obj(entry, "loadTypes entry").get("count"), f"loadTypes[{index}].count", minimum=1), "loadType": _one_of(entry.get("loadType"), ("SINGLE SKU", "PALLET", "MIXED SKUS"), f"loadTypes[{index}].loadType")})
    label = _record_label(tk, shipment, "RECEIVING", size=size, layout=layout, load_types=loads or None)
    return {"label": _out(tk, "inbound_shipment_label", label, "seller_id"), "label_content": _label_content(tk, shipment), "note": "No PDF or ZPL file is produced in this environment: the label request is recorded and what the label would show is returned."}


def create_inbound_shipment_label(tk, shipmentId, labelSize=None, labelFormat=None, loadTypes=None):
    return _receiving_label(tk, shipmentId, labelSize, labelFormat, loadTypes)


def create_inbound_shipment_label_deprecated(tk, shipmentId):
    return _receiving_label(tk, shipmentId, None, None, None)


# ======================================================================================================
# WFS Preferred Carrier Program: rate quotes, bookings, carrier labels, pickup, tracking
# ======================================================================================================
_QUOTE_TYPES = ("Parcel", "LTL", "FTL")
_VOID_WINDOW_HOURS = {"Parcel": 24, "LTL": 1, "FTL": 1}


def _quote_type(value: Any, field: str) -> str:
    return _one_of(value or "Parcel", _QUOTE_TYPES, field)


def _quote_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "carrier_rate_quote", row, "seller_id") or {}
    shown["packages"] = _outs(tk, "quote_shipment_package", tk.find("quote_shipment_package", {"quote_id": row["quote_id"]}, order="package_sequence_number, package_id"), "quote_id")
    return shown


def _quotes(tk, shipment: dict[str, Any], kind: str, statuses: tuple[str, ...] | None = None) -> list[dict[str, Any]]:
    rows = [row for row in _mine(tk, "carrier_rate_quote", {"shipment_id": shipment["shipment_id"]}) if str(row.get("quote_type") or "").lower() == kind.lower() and (statuses is None or row.get("quote_status") in statuses)]
    rows.sort(key=lambda row: (_dt(row.get("created_at")) or datetime.min.replace(tzinfo=UTC), str(row["quote_id"])), reverse=True)
    return rows


def _one_quote(tk, shipment: dict[str, Any], kind: str, quote_id: Any, status: str, what: str) -> dict[str, Any]:
    """The shipment's quote of this type in ``status`` - the named one, or the only one."""
    if quote_id not in (None, ""):
        row = _own(tk, "carrier_rate_quote", _text(quote_id, "quoteId"), label="carrier rate quote")
        if row.get("shipment_id") != shipment["shipment_id"] or str(row.get("quote_type") or "").lower() != kind.lower():
            raise not_found(f"{kind} quote of shipment {shipment['shipment_id']}", row["quote_id"])
        if row.get("quote_status") != status:
            raise invalid_transition(f"Quote {row['quote_id']} is {row.get('quote_status')}; {what} needs a quote that is {status}.", quote_status=row.get("quote_status"))
        return row
    rows = _quotes(tk, shipment, kind, (status,))
    if not rows:
        others = _quotes(tk, shipment, kind)
        if others:
            raise invalid_transition(f"Shipment {shipment['shipment_id']} has no {kind} quote that is {status} (its latest is {others[0].get('quote_status')}); {what} needs one.", quote_status=others[0].get("quote_status"))
        raise not_found(f"{kind} carrier rate quote of shipment", shipment["shipment_id"])
    return rows[0]


def _rate(tk, kind: str) -> tuple[float, str, Any, Any]:
    """Charge per pound, usual transit days and usual carrier of a quote type, taken from the quotes the data holds."""
    rows = [row for row in tk.find("carrier_rate_quote", {"quote_type": kind}, order="quote_id") if row.get("net_charge") and row.get("total_billing_weight") and not row.get("is_estimate")]
    if not rows:
        raise conflict(f"No {kind} rate is available: the data holds no {kind} quote to take a rate from.", quote_type=kind)
    rate = sum(float(row["net_charge"]) / float(row["total_billing_weight"]) for row in rows) / len(rows)
    days: dict[str, int] = {}
    for row in rows:
        days[str(row.get("transit_days") or "")] = days.get(str(row.get("transit_days") or ""), 0) + 1
    usual = sorted(days.items(), key=lambda pair: (-pair[1], int(pair[0]) if pair[0].isdigit() else 99))[0][0]
    carriers: dict[tuple[Any, Any], int] = {}
    for row in rows:
        carriers[(row.get("carrier_id"), row.get("carrier_name"))] = carriers.get((row.get("carrier_id"), row.get("carrier_name")), 0) + 1
    carrier = max(carriers, key=lambda pair: carriers[pair])
    return rate, usual, carrier[0], carrier[1]


def _packages(entries: Any, field: str, kind: str) -> list[dict[str, Any]]:
    """Package (or handling unit) lines of a quote request, checked against the carrier's limits."""
    found = []
    numbers: set[int] = set()
    for index, entry in enumerate(_items(entries, field, maximum=500)):
        where = f"{field}[{index}]"
        entry = _obj(entry, where)
        number = _whole(_pick(entry, "packageSequenceNumber", "sequenceNumber") if _pick(entry, "packageSequenceNumber", "sequenceNumber") is not None else index + 1, f"{where}.packageSequenceNumber", minimum=1)
        if number in numbers:
            raise validation_error(f"{field} uses packageSequenceNumber {number} twice.", field=f"{where}.packageSequenceNumber")
        numbers.add(number)
        weight = _amount(_pick(entry, "weight"), f"{where}.weight", positive=True)
        length = _amount(_pick(entry, "length"), f"{where}.length", positive=True)
        height = _amount(_pick(entry, "height"), f"{where}.height", positive=True)
        width = _amount(_pick(entry, "width"), f"{where}.width", positive=True)
        count = _whole(_pick(entry, "noOfPackages", "numberOfPackages", "quantity") or 1, f"{where}.noOfPackages", minimum=1)
        weight_unit = str(_pick(entry, "weightUOM", "weightUom") or "LB").upper()
        length_unit = str(_pick(entry, "lengthUOM", "lengthUom") or "IN").upper()
        if weight_unit != "LB" or length_unit != "IN":
            raise validation_error(f"{where}: weights are given in LB and lengths in IN.", field=where)
        if kind == "Parcel":
            if weight > 150:
                raise validation_error(f"{where}.weight: a parcel weighs at most 150 lb.", field=f"{where}.weight", value=weight)
            longest = max(length, height, width)
            girth = 2 * (length + height + width - longest)
            if longest > 108 or longest + girth > 165:
                raise validation_error(f"{where}: a parcel is at most 108 in long and 165 in in length plus girth.", field=where, longest=longest, length_plus_girth=longest + girth)
        stackable = _pick(entry, "isStackable", "stackable")
        found.append({"package_sequence_number": number, "weight": weight, "weight_uom": "LB", "length": length, "height": height, "width": width, "length_uom": "IN", "package_type": str(_pick(entry, "packageType") or ("BOX" if kind == "Parcel" else "PALLET")).upper(), "no_of_packages": count, "is_stackable": bool(stackable) if stackable is not None else None})
    if kind == "Parcel" and sum(package["no_of_packages"] for package in found) > 200:
        raise limit_exceeded("A parcel shipment holds at most 200 packages.", maximum=200)
    return found


def _new_quote(tk, shipment: dict[str, Any], kind: str, packages: list[dict[str, Any]], *, origin: Any = None, pickup: dict[str, Any] | None = None) -> dict[str, Any]:
    _shipment_open(shipment, "Requesting a carrier quote")
    booked = _quotes(tk, shipment, kind, ("CONFIRMED",))
    if booked:
        raise conflict(f"Shipment {shipment['shipment_id']} already has the confirmed {kind} quote {booked[0]['quote_id']}; cancel it before asking for a new one.", quote_id=booked[0]["quote_id"])
    rate, transit, carrier_id, carrier_name = _rate(tk, kind)
    now = tk.ctx.now()
    replaced = []
    for old in _quotes(tk, shipment, kind, ("ACTIVE",)):
        tk.update("carrier_rate_quote", old["quote_id"], {"quote_status": "CANCELLED", "updated_at": _iso(now)})
        replaced.append(old["quote_id"])
    total_weight = 0.0
    total_charge = 0.0
    for package in packages:
        dimensional = package["length"] * package["height"] * package["width"] / 139.0
        package["billing_weight"] = round(max(package["weight"], dimensional) * package["no_of_packages"], 2)
        package["net_charge"] = _money(package["billing_weight"] * rate)
        total_weight += package["billing_weight"]
        total_charge += package["net_charge"]
    quote_id = _new_id(tk, "carrier_rate_quote", "quote_id", f"QUOTE-{now.strftime('%Y%m%d')}-", width=3, start=101)
    days = int(transit) if transit.isdigit() else 0
    tk.insert(
        "carrier_rate_quote",
        {
            "quote_id": quote_id,
            "shipment_id": shipment["shipment_id"],
            "seller_id": _sid(tk),
            "quote_type": kind,
            "carrier_id": carrier_id,
            "carrier_name": carrier_name,
            "estimated_delivery_date_time": _iso(now + timedelta(days=days)) if days else None,
            "quote_creation_date": _iso(now),
            "currency": CURRENCY,
            "net_charge": _money(total_charge),
            "discount_charge": 0.0,
            "total_billing_weight": round(total_weight, 2),
            "transit_days": transit,
            "quote_status": "ACTIVE",
            "effective_date": _iso(now),
            "expiry_date": _iso(now + timedelta(days=7)),
            "mode": kind.upper(),
            "origin_location": origin,
            "pickup_schedule": pickup,
            "created_at": _iso(now),
            "updated_at": _iso(now),
            "is_estimate": True,
        },
    )
    for package in packages:
        tk.insert("quote_shipment_package", {"package_id": _new_id(tk, "quote_shipment_package", "package_id", f"PKG-{quote_id}-", width=0, start=1), "quote_id": quote_id, "created_at": _iso(now), **package})
    return {
        "shipment_id": shipment["shipment_id"],
        "quote": _quote_view(tk, tk.require("carrier_rate_quote", quote_id)),
        "replaced_quotes": replaced,
        "note": "No carrier is asked in this environment. The charge is an estimate worked out here: billing weight (the larger of actual and dimensional weight, L x W x H / 139) times the average charge per pound of the quotes of this type that the data holds; transit days are those most common among them. The quote is valid for 7 days.",
    }


def get_carrier_rate_quote(tk, shipmentId, mode):
    shipment = _inbound_shipment(tk, shipmentId)
    kind = _quote_type(mode, "mode")
    rows = _quotes(tk, shipment, kind)
    if not rows:
        raise not_found(f"{kind} carrier rate quote of shipment", shipment["shipment_id"])
    return {"shipment_id": shipment["shipment_id"], "mode": kind.upper(), "quotes": [_quote_view(tk, row) for row in rows], "total_count": len(rows)}


def get_carrier_rate_quote_new(tk, quoteType, shipmentId):
    shipment = _inbound_shipment(tk, shipmentId)
    kind = _quote_type(quoteType, "quoteType")
    rows = _quotes(tk, shipment, kind)
    if not rows:
        raise not_found(f"{kind} carrier rate quote of shipment", shipment["shipment_id"])
    return {"shipment_id": shipment["shipment_id"], "quote_type": kind, "quotes": [_quote_view(tk, row) for row in rows], "total_count": len(rows)}


def create_carrier_rate_quote(tk, shipmentId, mode, originLocation, shipmentPackages):
    shipment = _inbound_shipment(tk, shipmentId)
    if str(mode or "PARCEL").strip().upper() != "PARCEL":
        raise validation_error("mode must be PARCEL: this tool quotes small-parcel shipments only (use create_carrier_rate_quote_new for LTL and FTL).", field="mode", value=mode)
    origin = _obj(originLocation, "originLocation")
    _text(origin.get("locationName"), "originLocation.locationName")
    address = _obj(origin.get("address"), "originLocation.address")
    for name in ("addressLine1", "city", "stateCode", "countryCode", "postalCode"):
        _text(address.get(name), f"originLocation.address.{name}")
    return _new_quote(tk, shipment, "Parcel", _packages(shipmentPackages, "shipmentPackages", "Parcel"), origin=origin)


def create_carrier_rate_quote_new(tk, payload):
    payload = _obj(payload, "payload")
    shipment = _inbound_shipment(tk, payload.get("shipmentId"))
    kind = _quote_type(payload.get("quoteType"), "payload.quoteType")
    units = _items(payload.get("units"), "payload.units")
    entries: list[Any] = []
    origins = []
    for index, unit in enumerate(units):
        unit = _obj(unit, f"payload.units[{index}]")
        details = unit.get("unitDetails")
        if isinstance(details, dict) and isinstance(details.get("shipmentPackages"), list):
            entries.extend(details["shipmentPackages"])
        elif isinstance(details, list):
            entries.extend(details)
        elif isinstance(details, dict) and details:
            entries.append(details)
        else:
            raise validation_error(f"payload.units[{index}].unitDetails must describe the packages (weight, length, width, height).", field=f"payload.units[{index}].unitDetails")
        if unit.get("origin"):
            origins.append(unit["origin"])
    pickup = None
    if kind != "Parcel":
        start, end = _when(payload.get("pickUpFromDate"), "payload.pickUpFromDate"), _when(payload.get("pickUpToDate"), "payload.pickUpToDate")
        if start is None or end is None:
            raise validation_error(f"payload.pickUpFromDate and payload.pickUpToDate are required for a {kind} quote.", field="payload.pickUpFromDate")
        _range(start, end, "payload.pickUpFromDate", "payload.pickUpToDate")
        if start < tk.ctx.now():
            raise validation_error("payload.pickUpFromDate must not be in the past.", field="payload.pickUpFromDate", now=_iso(tk.ctx.now()))
        pickup = {"requestedPickUpFromDate": _iso(start), "requestedPickUpToDate": _iso(end)}
    return _new_quote(tk, shipment, kind, _packages(entries, "payload.units.unitDetails", kind), origin=origins[0] if origins else None, pickup=pickup)


def _book(tk, shipment: dict[str, Any], kind: str, quote_id: Any, *, details: dict[str, Any] | None = None, accepted: datetime | None = None) -> dict[str, Any]:
    _shipment_open(shipment, "Confirming a carrier quote")
    quote = _one_quote(tk, shipment, kind, quote_id, "ACTIVE", "confirming")
    expiry = _dt(quote.get("expiry_date"))
    now = tk.ctx.now()
    if expiry is not None and expiry < now:
        raise invalid_transition(f"Quote {quote['quote_id']} expired on {quote.get('expiry_date')}; ask for a new quote.", expiry_date=quote.get("expiry_date"))
    booked = _quotes(tk, shipment, kind, ("CONFIRMED",))
    if booked:
        raise conflict(f"Shipment {shipment['shipment_id']} already has the confirmed {kind} quote {booked[0]['quote_id']}.", quote_id=booked[0]["quote_id"])
    changes: dict[str, Any] = {"quote_status": "CONFIRMED", "confirmed_at": _iso(accepted or now), "updated_at": _iso(now)}
    if details is not None:
        changes["booking_details"] = details
    return tk.update("carrier_rate_quote", quote["quote_id"], changes)


def confirm_carrier_rate_quote(tk, shipmentId, quoteId=None, mode=None):
    shipment = _inbound_shipment(tk, shipmentId)
    quote = _book(tk, shipment, _quote_type(mode, "mode"), quoteId)
    return {"status": "OK", "shipment_id": shipment["shipment_id"], "quote": _quote_view(tk, quote), "note": "The quote is recorded as confirmed. No carrier is contacted and nothing is charged in this environment."}


def create_booking_new(tk, payload):
    payload = _obj(payload, "payload")
    shipment = _inbound_shipment(tk, payload.get("shipmentId"))
    booking = _obj(payload.get("bookingDetails"), "payload.bookingDetails")
    kind = _quote_type(booking.get("quoteType"), "payload.bookingDetails.quoteType")
    units = []
    for index, unit in enumerate(_items(booking.get("unitDetails"), "payload.bookingDetails.unitDetails", required=kind == "Parcel")):
        unit = _obj(unit, f"payload.bookingDetails.unitDetails[{index}]")
        single = _whole(unit.get("noOfSingleSkuBoxes") or 0, f"payload.bookingDetails.unitDetails[{index}].noOfSingleSkuBoxes")
        mixed = _whole(unit.get("noOfMixedSkuBoxes") or 0, f"payload.bookingDetails.unitDetails[{index}].noOfMixedSkuBoxes")
        if single + mixed < 1:
            raise validation_error("unitDetails needs noOfSingleSkuBoxes and/or noOfMixedSkuBoxes of at least 1.", field=f"payload.bookingDetails.unitDetails[{index}]")
        units.append({"noOfSingleSkuBoxes": single, "noOfMixedSkuBoxes": mixed})
    accepted = _when(booking.get("termsAcceptedTime"), "payload.bookingDetails.termsAcceptedTime")
    if accepted is not None and accepted > tk.ctx.now():
        raise validation_error("payload.bookingDetails.termsAcceptedTime must not be in the future.", field="payload.bookingDetails.termsAcceptedTime", now=_iso(tk.ctx.now()))
    quote = _book(tk, shipment, kind, booking.get("quoteId"), details={"unitDetails": units}, accepted=accepted)
    return {"status": "OK", "shipment_id": shipment["shipment_id"], "booking": _quote_view(tk, quote), "note": "The booking is recorded as a confirmed quote. No carrier is contacted and nothing is charged in this environment."}


def _void(tk, shipment: dict[str, Any], kind: str) -> dict[str, Any]:
    quote = _one_quote(tk, shipment, kind, None, "CONFIRMED", "cancelling")
    accepted = _dt(quote.get("confirmed_at")) or _dt(quote.get("updated_at")) or _dt(quote.get("created_at"))
    hours = _VOID_WINDOW_HOURS[kind]
    if accepted is not None and tk.ctx.now() - accepted > timedelta(hours=hours):
        raise invalid_transition(f"Quote {quote['quote_id']} was confirmed on {_iso(accepted)}; a {kind} booking can only be cancelled within {hours} hour(s) of that.", confirmed_at=_iso(accepted), window_hours=hours)
    voided = tk.update("carrier_rate_quote", quote["quote_id"], {"quote_status": "CANCELLED", "updated_at": _iso(tk.ctx.now())})
    return {"status": "OK", "shipment_id": shipment["shipment_id"], "quote": _quote_view(tk, voided), "note": "The confirmed quote is recorded as cancelled. No carrier is contacted in this environment."}


def cancel_carrier_rate_quote(tk, shipmentId):
    return _void(tk, _inbound_shipment(tk, shipmentId), "Parcel")


def cancel_booking_new(tk, shipmentId, mode):
    return _void(tk, _inbound_shipment(tk, shipmentId), _quote_type(mode, "mode"))


def get_booking_new(tk, mode, shipmentId):
    shipment = _inbound_shipment(tk, shipmentId)
    kind = _quote_type(mode, "mode")
    rows = _quotes(tk, shipment, kind, ("CONFIRMED",))
    if not rows:
        raise not_found(f"{kind} booking (confirmed quote) of shipment", shipment["shipment_id"])
    return {"shipment_id": shipment["shipment_id"], "mode": kind, "booking": _quote_view(tk, rows[0])}


def _carrier_label(tk, shipment_id: Any, ship_date: Any, field: str) -> dict[str, Any]:
    shipment = _inbound_shipment(tk, shipment_id)
    quote = _one_quote(tk, shipment, "Parcel", None, "CONFIRMED", "a carrier label")
    day = None
    if ship_date not in (None, ""):
        moment = _when(ship_date, field)
        day = moment.strftime("%Y-%m-%d")
        if day < tk.today() or moment > tk.ctx.now() + timedelta(days=10):
            raise validation_error(f"{field} must be between today and 10 days from now.", field=field, today=tk.today())
    label = _record_label(tk, shipment, "CARRIER", ship_date=day, quote_id=quote["quote_id"])
    content = _label_content(tk, shipment)
    content.update({"carrier": quote.get("carrier_name"), "quote_id": quote["quote_id"], "ship_date": day, "packages": _quote_view(tk, quote)["packages"]})
    return {"label": _out(tk, "inbound_shipment_label", label, "seller_id"), "label_content": content, "note": "No PDF is produced and no carrier issues a tracking number in this environment: the label request is recorded and what the label would show is returned."}


def print_carrier_label(tk, shipmentId, shipDate):
    if shipDate in (None, ""):
        raise validation_error("shipDate is required.", field="shipDate")
    return _carrier_label(tk, shipmentId, shipDate, "shipDate")


def generate_label_new(tk, payload):
    payload = _obj(payload, "payload")
    _one_of(payload.get("labelType"), ("Carrier",), "payload.labelType")
    return _carrier_label(tk, payload.get("shipmentId"), payload.get("shipDate"), "payload.shipDate")


def download_label_new(tk, shipmentId, labelType, labelSize):
    shipment = _inbound_shipment(tk, shipmentId)
    _one_of(labelType, ("Carrier",), "labelType")
    size = _text(labelSize, "labelSize")
    labels = tk.find("inbound_shipment_label", {"shipment_id": shipment["shipment_id"], "label_type": "CARRIER"}, order="label_id DESC")
    if not labels:
        raise not_found("generated carrier label of shipment (generate one first)", shipment["shipment_id"])
    content = _label_content(tk, shipment)
    quote = tk.get("carrier_rate_quote", labels[0].get("quote_id")) if labels[0].get("quote_id") else None
    content.update({"carrier": quote.get("carrier_name") if quote else None, "quote_id": labels[0].get("quote_id"), "ship_date": labels[0].get("ship_date")})
    return {"label": _out(tk, "inbound_shipment_label", labels[0], "seller_id"), "requested_label_size": size, "label_content": content, "note": "No PDF is produced in this environment; the latest generated carrier label of the shipment is returned as data."}


def print_bill_of_lading_bol_new(tk, shipmentId, mode):
    shipment = _inbound_shipment(tk, shipmentId)
    kind = _quote_type(mode, "mode")
    if kind == "Parcel":
        raise validation_error("A bill of lading exists for LTL and FTL shipments, not for parcels.", field="mode", value=mode)
    quote = _one_quote(tk, shipment, kind, None, "CONFIRMED", "a bill of lading")
    content = _label_content(tk, shipment)
    order = tk.get("inbound_order", shipment.get("inbound_order_id")) or {}
    content.update({"carrier": quote.get("carrier_name"), "quote_id": quote["quote_id"], "mode": kind, "total_billing_weight": quote.get("total_billing_weight"), "ship_from": quote.get("origin_location") and _j(quote.get("origin_location")) or _address_view(tk, order.get("return_address_id")), "handling_units": _quote_view(tk, quote)["packages"]})
    return {"bill_of_lading": content, "note": "No PDF is produced in this environment; what the bill of lading would show is returned as data."}


def get_pickup_seller_schedule_new(tk, quoteType, shipmentId, quoteId):
    shipment = _inbound_shipment(tk, shipmentId)
    kind = _quote_type(quoteType, "quoteType")
    quote = _own(tk, "carrier_rate_quote", _text(quoteId, "quoteId"), label="carrier rate quote")
    if quote.get("shipment_id") != shipment["shipment_id"] or str(quote.get("quote_type") or "").lower() != kind.lower():
        raise not_found(f"{kind} quote of shipment {shipment['shipment_id']}", quote["quote_id"])
    schedule = _j(quote.get("pickup_schedule"))
    return {
        "shipment_id": shipment["shipment_id"],
        "quote_id": quote["quote_id"],
        "quote_type": kind,
        "quote_status": quote.get("quote_status"),
        "carrier": quote.get("carrier_name"),
        "scheduling_status": "SCHEDULED" if schedule and schedule.get("pickupDetails") else "NOT_SCHEDULED",
        "pickup_schedule": schedule,
    }


def update_pickup_scheduling_new(tk, payload):
    payload = _obj(payload, "payload")
    shipment = _inbound_shipment(tk, payload.get("shipmentId"))
    booking = _obj(payload.get("bookingDetails"), "payload.bookingDetails")
    kind = _quote_type(booking.get("quoteType"), "payload.bookingDetails.quoteType")
    quote = _one_quote(tk, shipment, kind, _text(booking.get("quoteId"), "payload.bookingDetails.quoteId"), "CONFIRMED", "scheduling a pickup")
    _shipment_open(shipment, "Scheduling a pickup")
    schedule = dict(_j(quote.get("pickup_schedule"), {}) or {})
    pickup = _obj(booking.get("pickupDetails"), "payload.bookingDetails.pickupDetails", required=False)
    contact = _obj(booking.get("contactDetails"), "payload.bookingDetails.contactDetails", required=False)
    locations = _obj(booking.get("locations"), "payload.bookingDetails.locations", required=False)
    if not pickup and not contact and not locations:
        raise validation_error("Give pickupDetails, contactDetails and/or locations to update.", field="payload.bookingDetails")
    if pickup:
        dates = []
        for index, entry in enumerate(_items(pickup.get("pickupDateInfo"), "pickupDetails.pickupDateInfo")):
            where = f"pickupDetails.pickupDateInfo[{index}]"
            day = _day(_obj(entry, where).get("pickupDate"), f"{where}.pickupDate")
            if day < tk.today():
                raise validation_error(f"{where}.pickupDate must not be in the past.", field=f"{where}.pickupDate", today=tk.today())
            times = []
            for name in ("readyTime", "closeTime"):
                value = _text(entry.get(name), f"{where}.{name}")
                if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?", value):
                    raise validation_error(f"{where}.{name} must be a time written HH:MM:SS.", field=f"{where}.{name}", value=value)
                times.append(value if len(value) == 8 else value + ":00")
            if times[0] >= times[1]:
                raise validation_error(f"{where}: readyTime must be earlier than closeTime.", field=f"{where}.readyTime")
            dates.append({"pickupDate": day, "readyTime": times[0], "closeTime": times[1], "priority": _whole(entry.get("priority"), f"{where}.priority", minimum=1)})
        schedule["pickupDetails"] = {"pickupDateInfo": sorted(dates, key=lambda entry: entry["priority"]), "pickupInstruction": _text(pickup.get("pickupInstruction"), "pickupDetails.pickupInstruction")}
    if contact:
        for name in ("firstname", "lastname", "email", "number"):
            _text(contact.get(name), f"contactDetails.{name}")
        schedule["contactDetails"] = contact
    if locations:
        _obj(locations.get("origin"), "locations.origin")
        _obj(locations.get("destination"), "locations.destination")
        schedule["locations"] = locations
    if booking.get("carrier") not in (None, ""):
        schedule["carrier"] = _text(booking.get("carrier"), "payload.bookingDetails.carrier")
    updated = tk.update("carrier_rate_quote", quote["quote_id"], {"pickup_schedule": schedule, "updated_at": _iso(tk.ctx.now())})
    return {
        "status": "OK",
        "shipment_id": shipment["shipment_id"],
        "quote_id": quote["quote_id"],
        "scheduling_status": "SCHEDULED" if schedule.get("pickupDetails") else "NOT_SCHEDULED",
        "pickup_schedule": _j(updated.get("pickup_schedule")),
        "note": "The pickup request is recorded with the booking. No carrier is contacted in this environment, so there is no pickup confirmation number.",
    }


def get_shipment_tracking_new(tk, shipmentId, modeType, limit=None, offset=None, responseGroup=None):
    shipment = _inbound_shipment(tk, shipmentId)
    kind = _quote_type(modeType, "modeType")
    booked = _quotes(tk, shipment, kind, ("CONFIRMED",))
    rows = [
        {
            "tracking_number": number,
            "carrier_name": shipment.get("carrier_name"),
            "shipment_status": shipment.get("shipment_status"),
            "expected_delivery_date": shipment.get("updated_expected_delivery_date") or shipment.get("expected_delivery_date"),
            "actual_delivery_date": shipment.get("actual_delivery_date"),
            "shipment_units": shipment.get("shipment_units"),
            "received_units": shipment.get("received_units"),
        }
        for number in _j(shipment.get("tracking_numbers"), []) or []
    ]
    part, paging = _page(rows, limit, offset, default=1, maximum=50)
    return {
        "shipment_id": shipment["shipment_id"],
        "inbound_order_id": shipment.get("inbound_order_id"),
        "mode_type": kind,
        "booking_quote_id": booked[0]["quote_id"] if booked else None,
        "tracking": part,
        **paging,
        "note": "No carrier is asked in this environment: the tracking numbers and the delivery state are those stored with the shipment.",
    }


# ======================================================================================================
# Multichannel Solutions (MCS): sales channels, customer fulfilment orders, customer return orders
# ======================================================================================================
def _channel_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "order_channel_details", row, "seller_id") or {}
    shown["active"] = str(row.get("active")).lower() == "true"
    shown["partial_fulfillment"] = str(row.get("partial_fulfillment")).lower() == "true"
    shown["return_address"] = _address_view(tk, row.get("return_address_id"))
    return shown


def _partner(tk, partner_id: Any, field: str) -> str:
    """The acting seller's partner id: the seller id itself, or the partner id their sales channels carry."""
    wanted = _text(partner_id, field)
    known = {_sid(tk)} | {str(row.get("partner_id")) for row in _mine(tk, "order_channel_details") if row.get("partner_id")}
    if wanted not in known:
        raise not_found("partner (seller)", wanted)
    return wanted


def _mcs_address(tk, value: Any, field: str) -> str:
    address = _obj(value, field)
    return _address(tk, address.get("line1"), " ".join(str(address.get(name)).strip() for name in ("line2", "line3") if str(address.get(name) or "").strip()) or None, address.get("city"), address.get("state"), address.get("zip"), address.get("country"), str(address.get("addressType") or "return").lower(), field)


def get_mcs_sales_channel_details(tk, partnerId, loggedInUser):
    partner = _partner(tk, partnerId, "partnerId")
    _text(loggedInUser, "loggedInUser")
    rows = _mine(tk, "order_channel_details", order="channel_id")
    return {"partner_id": partner, "sales_channels": [_channel_view(tk, row) for row in rows], "total_count": len(rows)}


def create_mcs_sales_channel_details(tk, payload, loggedInUser, header=None):
    payload = _obj(payload, "payload")
    partner = _partner(tk, payload.get("partnerId"), "payload.partnerId")
    _text(loggedInUser, "loggedInUser")
    attributes = _obj(_obj(header, "header", required=False).get("headerAttributes"), "header.headerAttributes", required=False)
    present = {str(row.get("order_channel_name") or "").lower() for row in _mine(tk, "order_channel_details")}
    stored_partner = next((row.get("partner_id") for row in _mine(tk, "order_channel_details", order="channel_id") if row.get("partner_id")), partner)
    mart = _text(attributes.get("martId"), "header.headerAttributes.martId", required=False) or next((row.get("mart_id") for row in _mine(tk, "order_channel_details", order="channel_id") if row.get("mart_id")), None)
    now = _iso(tk.ctx.now())
    created = []
    for index, detail in enumerate(_items(payload.get("mcsDetails"), "payload.mcsDetails")):
        where = f"payload.mcsDetails[{index}]"
        detail = _obj(detail, where)
        name = _text(detail.get("orderChannelName"), f"{where}.orderChannelName", limit=100)
        if len(name) < 3:
            raise validation_error(f"{where}.orderChannelName needs at least 3 characters.", field=f"{where}.orderChannelName")
        if name.lower() in present:
            raise conflict(f"You already have a sales channel named {name!r}.", order_channel_name=name)
        present.add(name.lower())
        preference = _one_of(detail["carrierPreferences"], ("packageA", "packageB", "packageC"), f"{where}.carrierPreferences") if detail.get("carrierPreferences") is not None else None
        created.append(
            tk.insert(
                "order_channel_details",
                {
                    "channel_id": _new_id(tk, "order_channel_details", "channel_id", "WMT-CHANNEL-", width=3, start=101),
                    "partner_id": stored_partner,
                    "seller_id": _sid(tk),
                    "order_channel_name": name,
                    "box_catalog_type": _text(detail.get("boxCatalogType"), f"{where}.boxCatalogType", required=False),
                    "shipping": _text(detail.get("shipping"), f"{where}.shipping", required=False),
                    "return_address_id": _mcs_address(tk, detail.get("returnAddress"), f"{where}.returnAddress"),
                    "active": "true",
                    "seller_name": _seller(tk).get("seller_name"),
                    "partial_fulfillment": "false",
                    "mart_id": mart,
                    "carrier_preferences": preference,
                    "created_date": now,
                    "modified_date": now,
                },
            )
        )
    return {"status": "OK", "partner_id": partner, "sales_channels": [_channel_view(tk, row) for row in created]}


def update_mcs_sales_channel_details(tk, header, payload):
    header = _obj(header, "header")
    _text(header.get("loggedInUser"), "header.loggedInUser")
    payload = _obj(payload, "payload")
    partner = _partner(tk, payload.get("partnerId"), "payload.partnerId")
    updated = []
    seen: set[str] = set()
    for index, detail in enumerate(_items(payload.get("mcsDetails"), "payload.mcsDetails")):
        where = f"payload.mcsDetails[{index}]"
        detail = _obj(detail, where)
        channel = _own(tk, "order_channel_details", _text(detail.get("orderChannelId"), f"{where}.orderChannelId"), label="sales channel")
        if channel["channel_id"] in seen:
            raise validation_error(f"payload.mcsDetails names sales channel {channel['channel_id']} twice.", field=f"{where}.orderChannelId")
        seen.add(channel["channel_id"])
        name = _text(detail.get("orderChannelName"), f"{where}.orderChannelName", limit=100)
        if len(name) < 3:
            raise validation_error(f"{where}.orderChannelName needs at least 3 characters.", field=f"{where}.orderChannelName")
        twin = next((row for row in _mine(tk, "order_channel_details") if row["channel_id"] != channel["channel_id"] and str(row.get("order_channel_name") or "").lower() == name.lower()), None)
        if twin is not None:
            raise conflict(f"Your sales channel {twin['channel_id']} is already named {name!r}.", channel_id=twin["channel_id"])
        changes: dict[str, Any] = {"order_channel_name": name, "return_address_id": _mcs_address(tk, detail.get("returnAddress"), f"{where}.returnAddress")}
        if detail.get("carrierPreferences") is not None:
            changes["carrier_preferences"] = _one_of(detail["carrierPreferences"], ("packageA", "packageB", "packageC"), f"{where}.carrierPreferences")
        tk.update("order_channel_details", channel["channel_id"], {**changes, "modified_date": _iso(tk.ctx.now())})
        updated.append(tk.require("order_channel_details", channel["channel_id"]))
    return {"status": "OK", "partner_id": partner, "sales_channels": [_channel_view(tk, row) for row in updated]}


# ------------------------------------------------------------------------------- customer orders
def _fulfillment_order_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "customer_fulfillment_order", row, "seller_id") or {}
    lines = []
    for line in tk.find("customer_fulfillment_order_line", {"fulfillment_order_id": row["fulfillment_order_id"]}, order="line_id"):
        view = _out(tk, "customer_fulfillment_order_line", line, "fulfillment_order_id") or {}
        view["ship_to_address"] = _address_view(tk, line.get("ship_to_address_id"))
        view["quantity_info"] = _outs(tk, "order_line_quantity_info", tk.find("order_line_quantity_info", {"line_id": line["line_id"]}, order="created_at, info_id"), "line_id")
        lines.append(view)
    shown["order_lines"] = lines
    shipments = []
    for shipment in tk.find("customer_order_shipment", {"fulfillment_order_id": row["fulfillment_order_id"]}, order="shipment_id"):
        view = _out(tk, "customer_order_shipment", shipment, "fulfillment_order_id") or {}
        view["shipment_lines"] = _outs(tk, "customer_shipment_line", tk.find("customer_shipment_line", {"shipment_id": shipment["shipment_id"]}, order="shipment_line_id"), "shipment_id")
        view["shipment_dates"] = _outs(tk, "customer_shipment_date", tk.find("customer_shipment_date", {"shipment_id": shipment["shipment_id"]}, order="date_id"), "shipment_id")
        shipments.append(view)
    shown["shipments"] = shipments
    return shown


def _wfs_stock(tk, sku: str) -> dict[str, Any] | None:
    return next(iter(_mine(tk, "wfs_inventory", {"sku": sku}, order="wfs_inventory_id")), None)


def _cancelled_quantity(tk, line_id: str) -> int:
    return sum(int(row.get("status_quantity") or 0) for row in tk.find("order_line_quantity_info", {"line_id": line_id, "status": "CANCELLED"}))


def create_customer_order(tk, payload, header=None):
    payload = _obj(payload, "payload")
    channel = _own(tk, "order_channel_details", _text(payload.get("orderChannelId"), "payload.orderChannelId"), label="sales channel")
    if str(channel.get("active")).lower() != "true":
        raise conflict(f"Sales channel {channel['channel_id']} is not active.", channel_id=channel["channel_id"])
    order_no = _text(payload.get("customerOrderNo"), "payload.customerOrderNo", limit=36)
    if _mine(tk, "customer_fulfillment_order", {"customer_order_no": order_no}):
        raise conflict(f"You already have a fulfilment order with customerOrderNo {order_no!r}.", customer_order_no=order_no)
    seller_order = _text(payload.get("sellerOrderId"), "payload.sellerOrderId", required=False, limit=36)
    if seller_order and _mine(tk, "customer_fulfillment_order", {"seller_order_id": seller_order}):
        raise conflict(f"You already have a fulfilment order with sellerOrderId {seller_order!r}.", seller_order_id=seller_order)
    placed = _when(payload.get("orderPlacedTime"), "payload.orderPlacedTime") or tk.ctx.now()
    if placed > tk.ctx.now():
        raise validation_error("payload.orderPlacedTime must not be in the future.", field="payload.orderPlacedTime", now=_iso(tk.ctx.now()))
    contact = _obj(_obj(payload.get("customer"), "payload.customer").get("contact"), "payload.customer.contact")
    name = _obj(contact.get("name"), "payload.customer.contact.name")
    first, last = _text(name.get("firstName"), "payload.customer.contact.name.firstName", limit=64), _text(name.get("lastName"), "payload.customer.contact.name.lastName", limit=64)
    now = _iso(tk.ctx.now())
    order_id = _new_id(tk, "customer_fulfillment_order", "fulfillment_order_id", "fulf-order-", width=3, start=101)
    lines = []
    line_ids: set[str] = set()
    wanted: dict[str, int] = {}
    total = 0.0
    priced = True
    for index, entry in enumerate(_items(payload.get("orderItems"), "payload.orderItems")):
        where = f"payload.orderItems[{index}]"
        entry = _obj(entry, where)
        line_no = _text(entry.get("sellerLineId"), f"{where}.sellerLineId", limit=6)
        if line_no in line_ids:
            raise validation_error(f"payload.orderItems uses sellerLineId {line_no!r} twice.", field=f"{where}.sellerLineId")
        line_ids.add(line_no)
        sku = _text(_obj(entry.get("itemDetail"), f"{where}.itemDetail").get("sku"), f"{where}.itemDetail.sku")
        stock = _wfs_stock(tk, sku)
        if stock is None:
            raise not_found("SKU in your WFS inventory", sku)
        qty = _obj(entry.get("qty"), f"{where}.qty")
        quantity = _whole(qty.get("measurementValue"), f"{where}.qty.measurementValue", minimum=1)
        wanted[sku] = wanted.get(sku, 0) + quantity
        if wanted[sku] > int(stock.get("available_units") or 0):
            raise conflict(f"SKU {sku!r}: {wanted[sku]} unit(s) asked, {int(stock.get('available_units') or 0)} available in WFS.", sku=sku, available_units=int(stock.get("available_units") or 0), requested=wanted[sku])
        ship_to = _obj(entry.get("shippingTo"), f"{where}.shippingTo")
        ship_contact = _obj(ship_to.get("contact"), f"{where}.shippingTo.contact")
        ship_name = _obj(ship_contact.get("name"), f"{where}.shippingTo.contact.name")
        ship_first, ship_last = _text(ship_name.get("firstName"), f"{where}.shippingTo.contact.name.firstName"), _text(ship_name.get("lastName"), f"{where}.shippingTo.contact.name.lastName")
        address = _obj(ship_to.get("address"), f"{where}.shippingTo.address")
        address_id = _address(tk, address.get("line1"), address.get("line2"), address.get("city"), address.get("state"), address.get("zip"), address.get("country"), str(address.get("addressType") or "shipping").lower(), f"{where}.shippingTo.address")
        item = next(iter(_mine(tk, "item", {"sku": sku})), None)
        price = _money(item["price_amount"]) if item and item.get("price_amount") is not None else None
        priced = priced and price is not None
        total += (price or 0) * quantity
        lines.append(
            {
                "fulfillment_order_id": order_id,
                "seller_line_id": line_no,
                "sku": sku,
                "item_description": stock.get("item_name") or (item or {}).get("product_name"),
                "quantity": quantity,
                "unit_of_measure": _text(qty.get("unitOfMeasure"), f"{where}.qty.unitOfMeasure", limit=4),
                "unit_price": price,
                "total_price": _money(price * quantity) if price is not None else None,
                "shipping_method": _one_of(entry.get("shippingMethod") or "STANDARD", ("EXPEDITED", "STANDARD"), f"{where}.shippingMethod"),
                "fulfillment_type": "DELIVERY",
                "ship_to_address_id": address_id,
                "ship_to_contact_name": f"{ship_first} {ship_last}",
                "ship_to_contact_phone": _text(ship_contact.get("phone"), f"{where}.shippingTo.contact.phone", limit=15),
                "ship_to_contact_email": _text(ship_contact.get("email"), f"{where}.shippingTo.contact.email", required=False),
                "ship_to_first_name": ship_first,
                "ship_to_last_name": ship_last,
                "line_status": "ACCEPTED",
                "last_modified": now,
                "created_at": now,
                "updated_at": now,
            }
        )
    tk.insert(
        "customer_fulfillment_order",
        {
            "fulfillment_order_id": order_id,
            "seller_id": _sid(tk),
            "order_channel_id": channel["channel_id"],
            "seller_order_id": seller_order,
            "customer_order_no": order_no,
            "order_placed_time": _iso(placed),
            "order_status": "ACCEPTED",
            "order_type": "DOMESTIC",
            "customer_name": f"{first} {last}",
            "customer_phone": _text(contact.get("phone"), "payload.customer.contact.phone", limit=15),
            "customer_email": _text(contact.get("email"), "payload.customer.contact.email", required=False),
            "needs_confirmation": 0,
            "partial_fulfillments": 1 if str(channel.get("partial_fulfillment")).lower() == "true" else 0,
            "customer_first_name": first,
            "customer_last_name": last,
            "total_order_amount": _money(total) if priced else None,
            "currency_code": CURRENCY,
            "created_at": now,
            "updated_at": now,
        },
    )
    for line in lines:
        stored = tk.insert("customer_fulfillment_order_line", {"line_id": _new_id(tk, "customer_fulfillment_order_line", "line_id", "line-", width=3, start=101), **line})
        tk.insert("order_line_quantity_info", {"info_id": _new_id(tk, "order_line_quantity_info", "info_id", "ORD-QTY-", width=3, start=101), "line_id": stored["line_id"], "status": "ACCEPTED", "status_description": "Order line accepted for fulfillment", "status_quantity": line["quantity"], "unit_of_measure": line["unit_of_measure"], "created_at": now})
    for sku, quantity in wanted.items():
        stock = _wfs_stock(tk, sku)
        tk.update("wfs_inventory", stock["wfs_inventory_id"], {"available_units": int(stock.get("available_units") or 0) - quantity, "modified_date": tk.now("wfs_inventory", "modified_date")})
    return {
        "status": "OK",
        "fulfillment_order": _fulfillment_order_view(tk, tk.require("customer_fulfillment_order", order_id)),
        "note": "The ordered units are reserved: the available units of each SKU in your WFS inventory went down by the ordered quantity. Prices are those of your catalog items. Nothing is shipped in this environment.",
    }


def fetch_delivery_promise_details(tk, payload):
    payload = _obj(payload, "payload")
    destinations = []
    for index, destination in enumerate(_items(payload.get("destinations"), "payload.destinations")):
        destination = _obj(destination, f"payload.destinations[{index}]")
        destinations.append({"address": _obj(destination.get("address"), f"payload.destinations[{index}].address"), "fulfillment_type": _text(destination.get("fulfillmentType"), f"payload.destinations[{index}].fulfillmentType")})
    offers = []
    for index, selection in enumerate(_items(payload.get("offerSelections"), "payload.offerSelections")):
        for position, offer in enumerate(_items(_obj(selection, f"payload.offerSelections[{index}]").get("offers"), f"payload.offerSelections[{index}].offers")):
            where = f"payload.offerSelections[{index}].offers[{position}]"
            offer = _obj(offer, where)
            sku = _text(offer.get("sku"), f"{where}.sku")
            quantity = _whole(_obj(offer.get("requestedQuantity"), f"{where}.requestedQuantity").get("measurementValue"), f"{where}.requestedQuantity.measurementValue", minimum=1)
            stock = _wfs_stock(tk, sku)
            available = int(stock.get("available_units") or 0) if stock else 0
            offers.append(
                {
                    "sku": sku,
                    "line_id": _text(offer.get("lineId"), f"{where}.lineId"),
                    "sales_unit": offer.get("salesUnit"),
                    "requested_quantity": quantity,
                    "in_wfs_inventory": stock is not None,
                    "available_units": available,
                    "can_be_fulfilled": stock is not None and available >= quantity,
                    "stock_status": stock.get("stock_status") if stock else None,
                }
            )
    return {
        "destinations": destinations,
        "offers": offers,
        "all_can_be_fulfilled": all(offer["can_be_fulfilled"] for offer in offers),
        "promised_delivery_dates": None,
        "note": "Whether each offer can be fulfilled is worked out from your WFS inventory. The data holds no carrier transit times, so no delivery dates are promised.",
    }


def cancel_customer_order(tk, payload):
    payload = _obj(payload, "payload")
    order = next(iter(_mine(tk, "customer_fulfillment_order", {"customer_order_no": _text(payload.get("customerOrderNo"), "payload.customerOrderNo")})), None)
    if order is None:
        raise not_found("customer fulfilment order", payload.get("customerOrderNo"))
    if str(order.get("order_status") or "").upper() in ("SHIPPED", "DELIVERED", "CANCELLED"):
        raise invalid_transition(f"Order {order['customer_order_no']} is {order.get('order_status')} and can no longer be cancelled.", order_status=order.get("order_status"))
    lines = {row["seller_line_id"]: row for row in tk.find("customer_fulfillment_order_line", {"fulfillment_order_id": order["fulfillment_order_id"]}, order="line_id")}
    now = _iso(tk.ctx.now())
    asked: dict[str, int] = {}
    for index, entry in enumerate(_items(payload.get("orderItems"), "payload.orderItems")):
        where = f"payload.orderItems[{index}]"
        line_no = _text(_obj(entry, where).get("sellerLineId"), f"{where}.sellerLineId")
        if line_no in asked:
            raise validation_error(f"payload.orderItems names line {line_no!r} twice.", field=f"{where}.sellerLineId")
        line = lines.get(line_no)
        if line is None:
            raise not_found(f"line of order {order['customer_order_no']}", line_no)
        if str(line.get("line_status") or "").upper() in ("SHIPPED", "DELIVERED", "CANCELLED"):
            raise invalid_transition(f"Line {line_no} is {line.get('line_status')} and can no longer be cancelled.", line_status=line.get("line_status"))
        quantity = _whole(_obj(entry.get("qty"), f"{where}.qty").get("measurementValue"), f"{where}.qty.measurementValue", minimum=1)
        open_quantity = int(line.get("quantity") or 0) - _cancelled_quantity(tk, line["line_id"])
        if quantity > open_quantity:
            raise validation_error(f"Line {line_no}: {quantity} unit(s) to cancel, but only {open_quantity} are still open.", field=f"{where}.qty.measurementValue", open_quantity=open_quantity)
        asked[line_no] = quantity
        insert_row = tk.insert("order_line_quantity_info", {"info_id": _new_id(tk, "order_line_quantity_info", "info_id", "ORD-QTY-", width=3, start=101), "line_id": line["line_id"], "status": "CANCELLED", "status_description": "Order line cancelled by seller", "status_quantity": quantity, "unit_of_measure": line.get("unit_of_measure"), "created_at": now})
        # The units leave the line's open status entries, so that the entries of a line always add up to its quantity.
        left = quantity
        written = insert_row["info_id"]
        for info in tk.find("order_line_quantity_info", {"line_id": line["line_id"]}, order="info_id"):
            if left <= 0 or info["info_id"] == written or str(info.get("status") or "").upper() == "CANCELLED":
                continue
            take = min(left, int(info.get("status_quantity") or 0))
            if take <= 0:
                continue
            left -= take
            if take == int(info.get("status_quantity") or 0):
                tk.delete("order_line_quantity_info", {"info_id": info["info_id"]})
            else:
                tk.update("order_line_quantity_info", info["info_id"], {"status_quantity": int(info["status_quantity"]) - take})
        if quantity == open_quantity:
            tk.update("customer_fulfillment_order_line", line["line_id"], {"line_status": "CANCELLED", "last_modified": now, "updated_at": now})
        stock = _wfs_stock(tk, line["sku"])
        if stock is not None:
            tk.update("wfs_inventory", stock["wfs_inventory_id"], {"available_units": int(stock.get("available_units") or 0) + quantity, "modified_date": tk.now("wfs_inventory", "modified_date")})
    remaining = tk.find("customer_fulfillment_order_line", {"fulfillment_order_id": order["fulfillment_order_id"]})
    if all(str(row.get("line_status") or "").upper() == "CANCELLED" for row in remaining):
        tk.update("customer_fulfillment_order", order["fulfillment_order_id"], {"order_status": "CANCELLED", "updated_at": now})
    else:
        tk.update("customer_fulfillment_order", order["fulfillment_order_id"], {"updated_at": now})
    return {
        "status": "OK",
        "cancelled": [{"seller_line_id": line_no, "quantity": quantity} for line_no, quantity in asked.items()],
        "fulfillment_order": _fulfillment_order_view(tk, tk.require("customer_fulfillment_order", order["fulfillment_order_id"])),
        "note": "The cancelled units are released: the available units of each SKU in your WFS inventory went up by the cancelled quantity.",
    }


def get_fulfillment_orders_status(tk, limit=None, offset=None, orderNumber=None, trackingNumber=None, shipmentNumber=None, fromOrderDate=None, toOrderDate=None, sortOrder=None, sortBy=None):
    start, end = _when(fromOrderDate, "fromOrderDate"), _when(toOrderDate, "toOrderDate", end_of_day=True)
    _range(start, end, "fromOrderDate", "toOrderDate")
    rows = [row for row in _mine(tk, "customer_fulfillment_order") if _in_range(row.get("order_placed_time"), start, end)]
    if orderNumber not in (None, ""):
        wanted = str(orderNumber).strip()
        rows = [row for row in rows if wanted in (row.get("customer_order_no"), row.get("seller_order_id"), row.get("fulfillment_order_id"))]
    for value, column in ((trackingNumber, "tracking_no"), (shipmentNumber, "shipment_no")):
        if value not in (None, ""):
            rows = [row for row in rows if tk.find("customer_order_shipment", {"fulfillment_order_id": row["fulfillment_order_id"], column: str(value).strip()})]
    column = _sort_column(sortBy, {"orderPlacedTime": "order_placed_time", "orderDate": "order_placed_time", "customerOrderNo": "customer_order_no", "orderStatus": "order_status", "sellerOrderId": "seller_order_id"}, "sortBy") or "order_placed_time"
    rows.sort(key=lambda row: str(row["fulfillment_order_id"]))
    rows = _sorted(rows, column, _one_of(sortOrder or "desc", ("asc", "desc"), "sortOrder"))
    part, paging = _page(rows, limit, offset, default=10, maximum=200)
    return {"fulfillment_orders": [_fulfillment_order_view(tk, row) for row in part], **paging}


# ------------------------------------------------------------------------------ customer returns
def _return_order_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "customer_return_order", row, "seller_id") or {}
    lines = []
    for line in tk.find("customer_return_order_line", {"return_order_id": row["return_order_id"]}, order="line_id"):
        view = _out(tk, "customer_return_order_line", line, "return_order_id") or {}
        view["quantity_info"] = _outs(tk, "return_line_quantity_info", tk.find("return_line_quantity_info", {"return_line_id": line["line_id"]}, order="info_id"), "return_line_id")
        view["tracking_status"] = _outs(tk, "return_tracking_status", tk.find("return_tracking_status", {"return_line_id": line["line_id"]}, order="tracking_id"), "return_line_id")
        lines.append(view)
    shown["return_lines"] = lines
    groups = []
    for group in tk.find("return_line_group", {"return_order_id": row["return_order_id"]}, order="group_id"):
        view = _out(tk, "return_line_group", group, "return_order_id") or {}
        view["return_order_line_numbers"] = [entry.get("return_order_line_number") for entry in tk.find("return_group_lines", {"group_id": group["group_id"]}, order="group_line_id")]
        groups.append(view)
    shown["return_line_groups"] = groups
    return shown


def create_customer_return_order(tk, header, payload):
    _obj(header, "header", required=False)
    payload = _obj(payload, "payload")
    seller_order = _text(payload.get("sellerOrderId"), "payload.sellerOrderId")
    order = next(iter(_mine(tk, "customer_fulfillment_order", {"seller_order_id": seller_order})), None)
    if order is None:
        raise not_found("customer fulfilment order (sellerOrderId)", seller_order)
    if str(order.get("order_status") or "").upper() == "CANCELLED":
        raise invalid_transition(f"Order {seller_order} was cancelled; nothing of it can be returned.", order_status=order.get("order_status"))
    return_ref = _text(payload.get("sellerReturnOrderId"), "payload.sellerReturnOrderId", required=False)
    if return_ref and tk.find("customer_return_order", {"seller_return_order_id": return_ref}):
        raise conflict(f"sellerReturnOrderId {return_ref!r} has already been used.", seller_return_order_id=return_ref)
    ordered: dict[str, int] = {}
    for line in tk.find("customer_fulfillment_order_line", {"fulfillment_order_id": order["fulfillment_order_id"]}):
        ordered[line["sku"]] = ordered.get(line["sku"], 0) + int(line.get("quantity") or 0) - _cancelled_quantity(tk, line["line_id"])
    returned: dict[str, int] = {}
    for earlier in _mine(tk, "customer_return_order", {"seller_order_id": seller_order}):
        if str(earlier.get("return_status") or "").upper() == "CANCELLED":
            continue
        for line in tk.find("customer_return_order_line", {"return_order_id": earlier["return_order_id"]}):
            returned[line["sku"]] = returned.get(line["sku"], 0) + int(line.get("quantity") or 0)
    now = _iso(tk.ctx.now())
    return_id = _new_id(tk, "customer_return_order", "return_order_id", "RET-ORD-", width=3, start=101)
    lines = []
    for index, entry in enumerate(_items(payload.get("orderItems"), "payload.orderItems")):
        where = f"payload.orderItems[{index}]"
        entry = _obj(entry, where)
        sku = _text(_obj(entry.get("itemDetail"), f"{where}.itemDetail").get("sku"), f"{where}.itemDetail.sku", limit=50)
        if sku not in ordered:
            raise not_found(f"SKU on order {seller_order}", sku)
        if any(line["sku"] == sku for line in lines):
            raise validation_error(f"payload.orderItems names SKU {sku!r} twice.", field=f"{where}.itemDetail.sku")
        qty = _obj(entry.get("qty"), f"{where}.qty")
        quantity = _whole(qty.get("measurementValue"), f"{where}.qty.measurementValue", minimum=1)
        returnable = ordered[sku] - returned.get(sku, 0)
        if quantity > returnable:
            raise validation_error(f"SKU {sku!r}: {quantity} unit(s) to return, but only {returnable} of the order can still be returned.", field=f"{where}.qty.measurementValue", returnable=returnable)
        reason = _text(entry.get("returnReason"), f"{where}.returnReason", required=False, limit=256)
        lines.append({"return_order_id": return_id, "line_no": str(index + 1), "seller_order_id": seller_order, "return_reason": reason, "return_reason_desc": reason, "sku": sku, "quantity": quantity, "unit_of_measure": _text(qty.get("unitOfMeasure"), f"{where}.qty.unitOfMeasure"), "created_at": now, "updated_at": now})
    channel = tk.get("order_channel_details", order.get("order_channel_id")) or {}
    tk.insert(
        "customer_return_order",
        {
            "return_order_id": return_id,
            "seller_return_order_id": return_ref or return_id,
            "seller_order_id": seller_order,
            "seller_id": _sid(tk),
            "origin_system_order_id": order.get("customer_order_no"),
            "channel_name": channel.get("order_channel_name"),
            "return_status": "INITIATED",
            "mart_id": channel.get("mart_id"),
            "bu_id": "0",
            "created_at": now,
            "updated_at": now,
        },
    )
    for line in lines:
        stored = tk.insert("customer_return_order_line", {"line_id": _new_id(tk, "customer_return_order_line", "line_id", "RET-LINE-", width=3, start=101), **line})
        tk.insert("return_line_quantity_info", {"info_id": _new_id(tk, "return_line_quantity_info", "info_id", "RET-QTY-", width=3, start=101), "return_line_id": stored["line_id"], "status": "PENDING_RETURN", "status_code": 100, "status_description": "Item return initiated by seller", "status_quantity": line["quantity"], "unit_of_measure": line["unit_of_measure"], "created_at": now})
    return {"status": "OK", "return_order": _return_order_view(tk, tk.require("customer_return_order", return_id)), "note": "The return order is recorded. No return label is produced and no carrier is contacted in this environment."}


def get_customer_return_orders_status(tk, limit=None, offset=None, fromOrderDate=None, toOrderDate=None):
    start, end = _when(fromOrderDate, "fromOrderDate"), _when(toOrderDate, "toOrderDate", end_of_day=True)
    _range(start, end, "fromOrderDate", "toOrderDate")
    rows = [row for row in _mine(tk, "customer_return_order") if _in_range(row.get("created_at"), start, end)]
    rows.sort(key=lambda row: str(row["return_order_id"]))
    rows.sort(key=lambda row: _dt(row.get("created_at")) or datetime.min.replace(tzinfo=UTC), reverse=True)
    part, paging = _page(rows, limit, offset, default=10, maximum=200)
    return {"return_orders": [_return_order_view(tk, row) for row in part], **paging}


def cancel_customer_return_order(tk, orderId):
    wanted = _text(orderId, "orderId")
    row = tk.get("customer_return_order", wanted) or tk.first("customer_return_order", {"seller_return_order_id": wanted})
    if row is None or str(row.get("seller_id")) != _sid(tk):
        raise not_found("customer return order", wanted)
    if str(row.get("return_status") or "").upper() != "INITIATED":
        raise invalid_transition(f"Return order {row['return_order_id']} is {row.get('return_status')}; only a return that is still INITIATED can be cancelled.", return_status=row.get("return_status"))
    tk.update("customer_return_order", row["return_order_id"], {"return_status": "CANCELLED", "updated_at": _iso(tk.ctx.now())})
    return {"status": "OK", "return_order": _return_order_view(tk, tk.require("customer_return_order", row["return_order_id"]))}


# ======================================================================================================
# WFS inventory and its reports
# ======================================================================================================
def _wfs_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "wfs_inventory", row, "seller_id") or {}


def _csv_list(value: Any) -> list[str]:
    """Values given as a list or as text separated by commas."""
    if value in (None, ""):
        return []
    parts = value if isinstance(value, list) else str(value).split(",")
    return [str(part).strip() for part in parts if str(part).strip()]


def _same_gtin(left: Any, right: Any) -> bool:
    return bool(str(left or "").strip()) and str(left).strip().lstrip("0") == str(right or "").strip().lstrip("0")


def wfs_inventory_legacy(tk, sku=None, fromModifiedDate=None, toModifiedDate=None, limit=None, offset=None, shipNodeType=None):
    start, end = _when(fromModifiedDate, "fromModifiedDate"), _when(toModifiedDate, "toModifiedDate", end_of_day=True)
    _range(start, end, "fromModifiedDate", "toModifiedDate")
    rows = _mine(tk, "wfs_inventory", order="sku")
    if sku not in (None, ""):
        rows = [row for row in rows if row["sku"] == str(sku).strip()]
    if shipNodeType not in (None, ""):
        rows = [row for row in rows if str(row.get("ship_node_type") or "").lower() == str(shipNodeType).strip().lower()]
    rows = [row for row in rows if _in_range(row.get("modified_date"), start, end)]
    part, paging = _page(rows, limit, offset, default=10, maximum=300)
    inventory = [{"sku": row["sku"], "ship_node_type": row.get("ship_node_type"), "available_to_sell_qty": row.get("available_units"), "on_hand_qty": row.get("onhand_units"), "modified_date": row.get("modified_date")} for row in part]
    return {"inventory": inventory, **paging}


def wfs_inventory_new(tk, sku=None, gtin=None, limit=None, offset=None):
    rows = _mine(tk, "wfs_inventory", order="sku")
    skus = _csv_list(sku)
    if skus:
        rows = [row for row in rows if row["sku"] in skus]
    if gtin not in (None, ""):
        rows = [row for row in rows if any(_same_gtin(row.get("gtin"), value) for value in _csv_list(gtin))]
    part, paging = _page(rows, limit, offset, default=10, maximum=300)
    return {"inventory": [_wfs_view(tk, row) for row in part], **paging}


def get_wfs_inventory_health_report(tk):
    rows = [_wfs_view(tk, row) for row in _mine(tk, "wfs_inventory", order="sku")]
    return {"report": "WFS_INVENTORY_HEALTH", "generated_at": _iso(tk.ctx.now()), "rows": rows, "total_count": len(rows), "note": NO_FILE}


def _receipts(tk, gtin: Any = None) -> list[dict[str, Any]]:
    """Units received at WFS centres, as the inbound shipments of the acting seller record them."""
    found = []
    for shipment in sorted(_mine(tk, "inbound_shipment"), key=lambda row: str(row["shipment_id"])):
        for item in tk.find("inbound_shipment_item", {"shipment_id": shipment["shipment_id"]}, order="item_id"):
            if int(item.get("received_qty") or 0) <= 0 or (gtin is not None and not _same_gtin(item.get("product_id"), gtin)):
                continue
            found.append(
                {
                    "transaction_type": "RECEIVE",
                    "transaction_time": shipment.get("actual_delivery_date") or shipment.get("updated_at"),
                    "transaction_location": shipment.get("fulfillment_center_id"),
                    "shipment_id": shipment["shipment_id"],
                    "inbound_order_id": shipment.get("inbound_order_id"),
                    "gtin": item.get("product_id"),
                    "sku": item.get("sku"),
                    "units": int(item.get("received_qty") or 0),
                    "damaged_units": int(item.get("damaged_qty") or 0),
                }
            )
    return found


def get_inventory_log_for_a_wfs_item(tk, gtin, shipmentId=None, transactionType=None, transactionLocation=None, startDate=None, endDate=None, sort_by=None, sort_order=None, offset=None, limit=None):
    wanted = _text(gtin, "gtin")
    stock = next((row for row in _mine(tk, "wfs_inventory") if _same_gtin(row.get("gtin"), wanted)), None)
    if stock is None:
        raise not_found("WFS item (GTIN)", wanted)
    start, end = _when(startDate, "startDate"), _when(endDate, "endDate", end_of_day=True)
    _range(start, end, "startDate", "endDate")
    rows = [row for row in _receipts(tk, wanted) if _in_range(row["transaction_time"], start, end)]
    if shipmentId is not None:
        rows = [row for row in rows if row["shipment_id"] == _text(shipmentId, "shipmentId")]
    if transactionType not in (None, ""):
        rows = [row for row in rows if row["transaction_type"].lower() == str(transactionType).strip().lower()]
    if transactionLocation not in (None, ""):
        rows = [row for row in rows if str(row["transaction_location"] or "").lower() == str(transactionLocation).strip().lower()]
    column = _sort_column(sort_by, {"transactionTime": "transaction_time", "transaction_time": "transaction_time", "transactionType": "transaction_type", "transactionLocation": "transaction_location", "units": "units"}, "sort_by") or "transaction_time"
    rows = _sorted(rows, column, _one_of(sort_order or "DESC", ("ASC", "DESC"), "sort_order"))
    part, paging = _page(rows, limit, offset, default=50, maximum=200)
    return {"gtin": stock.get("gtin"), "sku": stock["sku"], "inventory_log": part, **paging, "note": "The data keeps no separate inventory ledger. The log lists the receipts the seller's inbound shipments record for this GTIN (transaction type RECEIVE); sales, returns and adjustments are not recorded."}


def get_wfs_inventory_reconciliation_report(tk, monthYear, gtin=None):
    text = _text(monthYear, "monthYear")
    match = re.fullmatch(r"(0[1-9]|1[0-2])-(\d{4})", text)
    if not match:
        raise validation_error("monthYear must be written mm-YYYY, for example 11-2025.", field="monthYear", value=monthYear)
    month, year = int(match.group(1)), int(match.group(2))
    start = datetime(year, month, 1, tzinfo=UTC)
    end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=UTC) - timedelta(seconds=1)
    now = tk.ctx.now()
    if start > now:
        raise validation_error("monthYear must not be a future month.", field="monthYear", value=text)
    current = (now.year, now.month) == (year, month)
    if gtin not in (None, "") and not re.fullmatch(r"\d{14}", str(gtin).strip()):
        raise validation_error("gtin must be a 14-digit GTIN.", field="gtin", value=gtin)
    if gtin not in (None, "") and not current:
        raise validation_error("gtin can only be given for the current month.", field="gtin", month=now.strftime("%m-%Y"))
    received: dict[str, int] = {}
    for receipt in _receipts(tk):
        if _in_range(receipt["transaction_time"], start, end):
            received[str(receipt["gtin"]).lstrip("0")] = received.get(str(receipt["gtin"]).lstrip("0"), 0) + receipt["units"]
    rows = []
    for stock in _mine(tk, "wfs_inventory", order="sku"):
        if gtin not in (None, "") and not _same_gtin(stock.get("gtin"), gtin):
            continue
        rows.append(
            {
                "sku": stock["sku"],
                "gtin": stock.get("gtin"),
                "item_name": stock.get("item_name"),
                "units_received": received.get(str(stock.get("gtin") or "").lstrip("0"), 0),
                "ending_on_hand_units": stock.get("onhand_units") if current else None,
                "ending_available_units": stock.get("available_units") if current else None,
            }
        )
    return {
        "report": "WFS_INVENTORY_RECONCILIATION",
        "month_year": text,
        "rows": rows,
        "total_count": len(rows),
        "note": NO_FILE + " Units received come from the inbound shipments delivered in the month; on-hand and available units are today's figures and are given for the current month only. The data keeps no record of units sold, lost, found, damaged or returned, so those columns are left out.",
    }


def recommended_shipment_quantity(tk, listOfGtins=None, listOfSkus=None):
    gtins = [_text(value, "listOfGtins") for value in _items(listOfGtins, "listOfGtins", required=False, maximum=100)]
    skus = [_text(value, "listOfSkus") for value in _items(listOfSkus, "listOfSkus", required=False, maximum=100)]
    if not gtins and not skus:
        raise validation_error("Give listOfGtins or listOfSkus.", field="listOfGtins")
    rows = [row for row in _mine(tk, "shipment_quantity_recommendation") if str(row.get("recommendation_status") or "").upper() == "ACTIVE"]
    found, missing = [], []
    for kind, values in (("gtin", gtins), ("sku", skus)):
        for value in values:
            match = next((row for row in rows if (_same_gtin(row.get("gtin"), value) if kind == "gtin" else row.get("vendor_sku") == value)), None)
            if match is None:
                missing.append({"type": kind, "value": value})
            elif match not in found:
                found.append(match)
    return {"replenishments": [_out(tk, "shipment_quantity_recommendation", row, "seller_id", "request_type", "request_identifier") for row in found], "not_found": missing, "total_count": len(found)}


# ======================================================================================================
# Insights: listing quality, unpublished items, Pro Seller status
# ======================================================================================================
_SCORE_FILTERS = {"contentDiscoverabilityPercentage": "content_score", "qualityScorePercentage": "quality_score", "offerPercentage": "offer_score", "ratingReviewsPercentage": "rating_review_score"}


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "y")


def _insight_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "insight_item", row, "seller_id") or {}
    shown["content_issues"] = _outs(tk, "insight_content_issue", tk.find("insight_content_issue", {"insight_item_id": row["id"]}, order="rowid"), "insight_item_id")
    shown["offer_issues"] = _outs(tk, "insight_offer_issue", tk.find("insight_offer_issue", {"insight_item_id": row["id"]}, order="rowid"), "insight_item_id")
    return shown


def _has_issues(row: dict[str, Any]) -> bool:
    return int(row.get("offer_issue_count") or 0) + int(row.get("content_issue_count") or 0) > 0


def item_listing_quality_details(tk, query=None, filters=None, limit=None, nextCursor=None):
    rows = _mine(tk, "insight_item", order="id")
    query = _obj(query, "query", required=False)
    if query:
        field = _one_of(query.get("field"), ("title", "sku", "itemId"), "query.field")
        value = (_text(query.get("value"), "query.value") or "").lower()
        if field == "title":
            rows = [row for row in rows if value in str(row.get("product_name") or "").lower()]
        else:
            rows = [row for row in rows if str(row.get("sku" if field == "sku" else "item_id") or "").lower() == value]
    for index, entry in enumerate(_items(filters, "filters", required=False)):
        where = f"filters[{index}]"
        entry = _obj(entry, where)
        field = _one_of(entry.get("field"), (*_SCORE_FILTERS, "viewTrendingItems", "viewPostPurchaseItems", "wfsFlag", "categoryName", "hasIssues", "productType", "conditionList"), f"{where}.field")
        op = _one_of(entry.get("op"), ("equals", "between"), f"{where}.op")
        values = _items(entry.get("values"), f"{where}.values")
        if field in _SCORE_FILTERS:
            numbers = [_amount(value, f"{where}.values") for value in values]
            if op == "between" and len(numbers) != 2:
                raise validation_error(f"{where}: 'between' needs two values, the lowest and the highest.", field=f"{where}.values")
            low, high = (min(numbers), max(numbers)) if op == "between" else (None, None)
            rows = [row for row in rows if row.get(_SCORE_FILTERS[field]) is not None and (low <= float(row[_SCORE_FILTERS[field]]) <= high if op == "between" else float(row[_SCORE_FILTERS[field]]) in numbers)]
        elif op != "equals":
            raise validation_error(f"{where}: {field} can only be compared with 'equals'.", field=f"{where}.op")
        elif field in ("categoryName", "productType", "conditionList"):
            column = {"categoryName": "category", "productType": "product_type", "conditionList": "condition"}[field]
            wanted = {str(value).strip().lower() for value in values}
            rows = [row for row in rows if str(row.get(column) or "").lower() in wanted]
        else:
            wanted = {_truthy(value) for value in values}
            test = {"viewTrendingItems": lambda row: bool(row.get("is_customer_favorites")), "viewPostPurchaseItems": lambda row: _truthy(row.get("post_purchase_issues")) or str(row.get("post_purchase_issues") or "0") not in ("0", "false", ""), "wfsFlag": lambda row: bool(row.get("wfs_enabled")), "hasIssues": _has_issues}[field]
            rows = [row for row in rows if test(row) in wanted]
    part, paging = _cursor_page(rows, limit, nextCursor, default=200, maximum=200)
    return {"items": [_insight_view(tk, row) for row in part], **paging}


def seller_listing_quality_score(tk, viewTrendingItems=True, wfsFlag=None):
    rows = _mine(tk, "listing_quality_score")
    if not rows:
        raise not_found("listing quality score of seller", _sid(tk))
    row = rows[0]
    stored = {"view_trending_items": bool(row.get("view_trending_items")), "wfs_flag": _truthy(row.get("wfs_flag"))}
    asked = {"view_trending_items": True if viewTrendingItems is None else _flag(viewTrendingItems, "viewTrendingItems"), "wfs_flag": None if wfsFlag in (None, "") else _truthy(wfsFlag)}
    shown = _out(tk, "listing_quality_score", row, "seller_id") or {}
    result: dict[str, Any] = {"listing_quality_score": shown, "computed_for": stored}
    if asked["view_trending_items"] != stored["view_trending_items"] or (asked["wfs_flag"] is not None and asked["wfs_flag"] != stored["wfs_flag"]):
        result["note"] = "The data holds one catalog score per seller, computed for the item selection shown in computed_for; it is returned as it is and not recomputed for another selection."
    return result


def item_count_with_listing_quality_issues(tk, viewTrendingItems=True, wfsFlag=None, hasIssue=0, type=None, limit=None, offset=None):
    group = _one_of(type or "category", ("brand", "category"), "type")
    trending = True if viewTrendingItems is None else _flag(viewTrendingItems, "viewTrendingItems")
    rows = [row for row in _mine(tk, "category_brand_count", {"count_type": group}) if bool(row.get("view_trending_items")) == trending]
    if wfsFlag is not None:
        rows = [row for row in rows if bool(row.get("wfs_flag")) == _flag(wfsFlag, "wfsFlag")]
    if _whole(hasIssue or 0, "hasIssue") > 0:
        rows = [row for row in rows if row.get("has_issue")]
    rows.sort(key=lambda row: (-int(row.get("count") or 0), str(row.get("name"))))
    part, paging = _page(rows, limit, offset, default=100, maximum=1000)
    counts = [{group: row.get("name"), "count": row.get("count"), "view_trending_items": bool(row.get("view_trending_items")), "wfs_flag": bool(row.get("wfs_flag")), "has_issue": bool(row.get("has_issue")), "product_types": _j(row.get("product_type"))} for row in part]
    return {"group_by": group, "counts": counts, **paging}


def pro_seller_tier_and_rewards_status(tk):
    rows = _mine(tk, "seller_incentive")
    if not rows:
        raise not_found("Pro Seller status of seller", _sid(tk))
    return {"seller_incentive": _out(tk, "seller_incentive", rows[0], "seller_id")}


def _unpublished(tk, from_date: Any) -> tuple[str, list[dict[str, Any]]]:
    day = _day(from_date, "fromDate")
    return day, [row for row in _mine(tk, "unpublished_item", order="unpublished_date DESC, sku") if str(row.get("unpublished_date") or "")[:10] >= day]


def unpublished_items(tk, fromDate, unpublishedReasonCode="all", limit=None, offerLifecycleStatus="all", marketTrending="true", itemsWithInventory="true", condition=None):
    day, rows = _unpublished(tk, fromDate)
    if str(unpublishedReasonCode or "all").lower() != "all":
        wanted = {code.upper() for code in _csv_list(unpublishedReasonCode)}
        rows = [row for row in rows if wanted & {code.upper() for code in _csv_list(row.get("unpublish_reasons"))}]
    if str(offerLifecycleStatus or "all").lower() != "all":
        rows = [row for row in rows if str(row.get("lifecycle_status") or "").upper() == str(offerLifecycleStatus).strip().upper()]
    if str(marketTrending if marketTrending is not None else "true").strip().lower() not in ("all", "false"):
        rows = [row for row in rows if _truthy(row.get("market_trending"))]
    if str(itemsWithInventory if itemsWithInventory is not None else "true").strip().lower() not in ("all", "false"):
        rows = [row for row in rows if row.get("items_with_inventory")]
    if condition not in (None, "", "all"):
        rows = [row for row in rows if str(row.get("condition") or "").lower() == str(condition).strip().lower()]
    part, paging = _page(rows, limit, None, default=20, maximum=200)
    return {"from_date": day, "unpublished_items": _outs(tk, "unpublished_item", part, "seller_id"), "total_count": paging["total_count"], "limit": paging["limit"], "has_more": paging["has_more"]}


def unpublished_item_counts(tk, fromDate):
    day, rows = _unpublished(tk, fromDate)
    counts: dict[str, dict[str, Any]] = {}
    for row in rows:
        code = str(row.get("unpublish_reasons") or "")
        entry = counts.setdefault(code, {"unpublished_reason_code": code, "unpublished_count": 0, "unpublished_value": 0.0})
        entry["unpublished_count"] += 1
        entry["unpublished_value"] = _money(entry["unpublished_value"] + float(row.get("price_amount") or 0))
    stored = [{"unpublished_reason_code": row.get("unpublished_reason_code"), "unpublished_count": row.get("unpublished_count"), "unpublished_value": row.get("unpublished_value"), "from_date": row.get("from_date")} for row in _mine(tk, "unpublished_item_count", order="unpublished_reason_code")]
    return {
        "from_date": day,
        "counts": sorted(counts.values(), key=lambda entry: (-entry["unpublished_count"], entry["unpublished_reason_code"])),
        "total_unpublished_items": len(rows),
        "stored_summary": stored,
        "note": "counts is worked out from the unpublished items the data lists for you since fromDate (value = sum of their prices). stored_summary is the summary the data carries for your whole catalog, with the date it was computed from; it covers more items than are listed one by one.",
    }


# ======================================================================================================
# Seller performance: metrics and the order reports behind them
# ======================================================================================================
def _duration(value: Any) -> int:
    return _whole(30 if value is None else value, "reportDuration", minimum=1)


def _metric(tk, kind: str, duration: Any, method: Any = None, *, by_method: bool = False) -> dict[str, Any]:
    """The stored figures of one performance metric for a period; NOT_FOUND when the data has none for it."""
    days = _duration(duration)
    rows = _mine(tk, "performance_metrics", {"metric_type": kind})
    wanted = _one_of(method or "ALL_METHODS", ("ALL_METHODS", "TWO_DAY", "ONE_DAY"), "shippingMethod") if by_method else None
    match = next((row for row in rows if int(row.get("report_duration") or 0) == days and (wanted is None or (row.get("shipping_method") or "ALL_METHODS") == wanted)), None)
    if match is None:
        periods = sorted({(int(row.get("report_duration") or 0), row.get("shipping_method")) for row in rows}, key=lambda pair: (pair[0], str(pair[1])))
        available = [{"reportDuration": period, "shippingMethod": way} if by_method else {"reportDuration": period} for period, way in periods]
        raise ToolError("NOT_FOUND", f"No {kind} figures are available for reportDuration {days}" + (f" and shippingMethod {wanted}" if by_method else "") + ".", details={"available": available})
    shown = {key: value for key, value in (_out(tk, "performance_metrics", match, "seller_id", "payload") or {}).items() if value is not None}
    return {"metric": shown}


def _order_report(tk, kind: str, duration: Any, method: Any = None, *, by_method: bool = False) -> dict[str, Any]:
    days = _duration(duration)
    rows = [row for row in _mine(tk, "performance_order_report", {"report_type": kind}, order="order_date, order_id") if int(row.get("report_duration") or 0) == days]
    if by_method:
        wanted = _one_of(method or "ALL_METHODS", ("ALL_METHODS", "TWO_DAY", "ONE_DAY"), "shippingMethod")
        if wanted != "ALL_METHODS":
            rows = [row for row in rows if str(row.get("shipping_method") or "").upper() == wanted]
    shown = [{key: value for key, value in (_out(tk, "performance_order_report", row, "seller_id") or {}).items() if value is not None} for row in rows]
    return {"report_type": kind, "report_duration": days, "rows": shown, "total_count": len(shown), "note": NO_FILE}


def valid_tracking_rate_performance_metrics(tk, reportDuration=30, shippingMethod=None):
    return _metric(tk, "VTR", reportDuration, shippingMethod, by_method=True)


def seller_response_rate_performance_metrics(tk, reportDuration=30):
    return _metric(tk, "SRR", reportDuration)


def on_time_delivery_performance_metrics(tk, reportDuration=30, shippingMethod=None):
    return _metric(tk, "OTD", reportDuration, shippingMethod, by_method=True)


def cancellations_performance_metrics(tk, reportDuration=30):
    return _metric(tk, "CANCELLATIONS", reportDuration)


def refund_performance_metrics(tk, reportDuration=30):
    return _metric(tk, "REFUNDS", reportDuration)


def get_ship_from_location_accuracy_metrics(tk, reportDuration=30):
    return _metric(tk, "SFLA", reportDuration)


def simplified_shipping_settings_metrics_on_time_shipment_rate(tk, reportDuration=30):
    return _metric(tk, "OTS", reportDuration)


def simplified_shipping_settings_metrics_carrier_method_accuracy(tk, reportDuration=30):
    return _metric(tk, "CMA", reportDuration)


def get_cancelled_orders_report_in_microsoft_xlsx_format(tk, reportDuration=30):
    return _order_report(tk, "CANCELLATIONS", reportDuration)


def get_on_time_delivery_orders_report_in_microsoft_xlsx_format(tk, reportDuration=30, shippingMethod=None):
    return _order_report(tk, "OTD", reportDuration, shippingMethod, by_method=True)


def get_refunded_orders_report_in_microsoft_xlsx_format(tk, reportDuration=30):
    return _order_report(tk, "REFUNDS", reportDuration)


def get_valid_tracking_orders_report_in_microsoft_xlsx_format(tk, reportDuration=30, shippingMethod=None):
    return _order_report(tk, "VTR", reportDuration, shippingMethod, by_method=True)


def get_seller_response_rate_orders_in_microsoft_xlsx_format(tk, reportDuration=30):
    return _order_report(tk, "SRR", reportDuration)


def get_ship_from_location_accuracy_report_xlsx(tk, reportDuration=30):
    return _order_report(tk, "SFLA", reportDuration)


def get_on_time_shipment_rate_report_xlsx(tk, reportDuration=30):
    return _order_report(tk, "OTS", reportDuration)


def get_carrier_method_accuracy_report_xlsx(tk, reportDuration=30):
    return _order_report(tk, "CMA", reportDuration)


# ======================================================================================================
# Payments: performance and statement of the cycle, reconciliation reports, entity profile
# ======================================================================================================
def performance_report(tk):
    rows = _mine(tk, "payment_performance")
    if not rows:
        raise not_found("payment performance of seller", _sid(tk))
    row = _out(tk, "payment_performance", rows[0], "seller_id") or {}
    periods = {}
    for days in (7, 14, 30, 60, 90):
        suffix = f"_{days}day"
        periods[f"{days}_days"] = {key[: -len(suffix)]: value for key, value in row.items() if key.endswith(suffix)}
    return {"partner_id": row.get("partner_id"), "performance": periods, "updated_at": row.get("updated_at")}


def payment_statement_report(tk):
    rows = _mine(tk, "payment_statement")
    if not rows:
        raise not_found("payment statement of seller", _sid(tk))
    return {"statement": _out(tk, "payment_statement", rows[0], "seller_id")}


def _recon_dates(tk, version: str) -> list[str]:
    return sorted(str(row["report_date"])[:10] for row in _mine(tk, "recon_report_date", {"report_version": version}) if row.get("is_available"))


def available_recon_report_dates_legacy(tk):
    dates = _recon_dates(tk, "legacy")
    return {"report_version": "legacy", "available_report_dates": dates, "total_count": len(dates)}


def available_recon_report_dates(tk):
    dates = _recon_dates(tk, "v1")
    return {"report_version": "v1", "available_report_dates": dates, "total_count": len(dates)}


def _recon_transactions(tk, day: str) -> list[dict[str, Any]]:
    rows = [row for row in _mine(tk, "recon_report_transaction", order="rowid") if str(row.get("report_date") or "")[:10] == day]
    return [{key: value for key, value in (_out(tk, "recon_report_transaction", row, "seller_id", "recon_report_id") or {}).items() if value is not None} for row in rows]


def _recon(tk, report_date: Any, version: str) -> dict[str, Any]:
    day = _day(report_date, "reportDate")
    if day not in _recon_dates(tk, version):
        raise not_found(f"{version} reconciliation report for date", day)
    stored = next(iter(_mine(tk, "recon_report", {"report_date": day, "report_version": version})), None)
    report = {key: stored.get(key) for key in ("filename", "content_type", "file_size", "total_records", "description")} if stored else None
    transactions = _recon_transactions(tk, day)
    return {"report_date": day, "report_version": version, "report": report, "transactions": transactions, "transactions_listed": len(transactions), "note": NO_FILE + " The report file itself is not handed out: its name and size are given, together with the transactions the data lists for the date."}


def recon_report_legacy(tk, reportDate):
    return _recon(tk, reportDate, "legacy")


def recon_report(tk, reportDate, reportVersion):
    return _recon(tk, reportDate, _one_of(reportVersion, ("v1",), "reportVersion"))


def recon_report_json(tk, reportDate, offset, noOfRecords):
    day = _day(reportDate, "reportDate")
    if day not in _recon_dates(tk, "v1"):
        raise not_found("v1 reconciliation report for date", day)
    start = _whole(offset, "offset")
    count = _whole(noOfRecords, "noOfRecords", minimum=1)
    if count > 1000:
        raise limit_exceeded("noOfRecords is at most 1000.", maximum=1000, value=count)
    rows = _recon_transactions(tk, day)
    return {"report_date": day, "report_data": rows[start : start + count], "total_count": len(rows), "offset": start, "no_of_records": count, "has_more": start + count < len(rows), "note": "offset counts records here, not bytes."}


def entity_match(tk):
    rows = _mine(tk, "entity_match")
    if not rows:
        raise not_found("entity profile of seller", _sid(tk))
    row = rows[0]
    return {
        "status": row.get("status"),
        "name": row.get("name"),
        "country_of_incorporation": row.get("country_of_incorporation"),
        "business_registration_number_on_file": bool(row.get("business_registration_number")),
        "note": "The business registration number (tax ID) is on file but is not disclosed through this tool.",
    }


# ======================================================================================================
# Inventory by ship node
# ======================================================================================================
def _stock_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "ship_node_inventory", row, "seller_id") or {}


def _stock_rows(tk, sku: str) -> list[dict[str, Any]]:
    return _mine(tk, "ship_node_inventory", {"sku": sku}, order="inventory_id")


def _known_sku(tk, sku: Any, field: str = "sku") -> str:
    sku = _text(sku, field)
    if not _mine(tk, "item", {"sku": sku}) and not _stock_rows(tk, sku):
        raise not_found("item (SKU)", sku)
    return sku


def _default_stock(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The row of the default ship node: the node called DEFAULT, else the SKU's first node."""
    return next((row for row in rows if str(row.get("ship_node")) == "DEFAULT"), rows[0] if rows else None)


def _ship_nodes(tk) -> set[str]:
    return {str(row["ship_node"]) for row in _mine(tk, "fulfillment_centers") if row.get("ship_node")} | {str(row["ship_node"]) for row in _mine(tk, "ship_node_inventory")}


def _quantity(value: Any, field: str) -> int:
    quantity = _obj(value, field)
    _one_of(quantity.get("unit"), ("EACH",), f"{field}.unit")
    amount = _amount(quantity.get("amount"), f"{field}.amount")
    if amount != int(amount):
        raise validation_error(f"{field}.amount must be a whole number of units.", field=f"{field}.amount", value=amount)
    return int(amount)


def _set_stock(tk, sku: str, node: Any, amount: int, available_date: Any = None, field: str = "shipNode") -> dict[str, Any]:
    """Overwrite the quantity of a SKU at one ship node (the default node when none is named)."""
    rows = _stock_rows(tk, sku)
    if node in (None, ""):
        row = _default_stock(rows)
        if row is None:
            raise conflict(f"SKU {sku!r} has no inventory at any ship node yet; name the shipNode to stock it at.", sku=sku)
    else:
        node = _text(node, field)
        row = next((entry for entry in rows if str(entry.get("ship_node")) == node), None)
        if row is None and node not in _ship_nodes(tk):
            raise not_found("ship node", node)
    day = _day(available_date, "inventoryAvailableDate", required=False)
    now = _iso(tk.ctx.now())
    if row is None:
        row = tk.insert("ship_node_inventory", {"inventory_id": _new_id(tk, "ship_node_inventory", "inventory_id", "inv-ship-", width=3, start=101), "sku": sku, "seller_id": _sid(tk), "ship_node": node, "input_qty_amount": amount, "input_qty_unit": "EACH", "avail_to_sell_qty_amount": amount, "avail_to_sell_qty_unit": "EACH", "reserved_qty_amount": 0, "reserved_qty_unit": "EACH", "inventory_available_date": day or tk.today(), "last_updated": now, "service_type": "SFS", "status": "AVAILABLE"})
        before = (None, None)
    else:
        if str(row.get("service_type") or "").upper() == "WFS":
            raise conflict(f"SKU {sku!r} at ship node {row.get('ship_node')} is fulfilled by Walmart (WFS): its stock is counted by Walmart and cannot be overwritten.", sku=sku, ship_node=row.get("ship_node"))
        before = (row.get("avail_to_sell_qty_amount"), row.get("reserved_qty_amount"))
        changes = {"input_qty_amount": amount, "avail_to_sell_qty_amount": max(amount - int(row.get("reserved_qty_amount") or 0), 0), "last_updated": now}
        if day:
            changes["inventory_available_date"] = day
        row = tk.update("ship_node_inventory", row["inventory_id"], changes)
    tk.insert("inventory_history", {"history_id": _new_id(tk, "inventory_history", "history_id", "hist-inv-", width=3, start=101), "inventory_id": row["inventory_id"], "sku": sku, "seller_id": _sid(tk), "ship_node": row.get("ship_node"), "change_type": "UPDATE", "old_available_qty": before[0], "new_available_qty": row.get("avail_to_sell_qty_amount"), "old_reserved_qty": before[1], "new_reserved_qty": row.get("reserved_qty_amount"), "change_reason": "Quantity set by seller", "change_source": "SELLER_API", "change_timestamp": now})
    return row


def inventory(tk, sku, shipNode=None):
    sku = _known_sku(tk, sku)
    rows = _stock_rows(tk, sku)
    row = _default_stock(rows) if shipNode in (None, "") else next((entry for entry in rows if str(entry.get("ship_node")) == str(shipNode).strip()), None)
    if row is None:
        raise not_found(f"inventory of SKU {sku} at ship node", shipNode if shipNode not in (None, "") else "(default)")
    return {"inventory": _stock_view(tk, row)}


def update_inventory(tk, sku, quantity, shipNode=None, inventoryAvailableDate=None):
    sku = _known_sku(tk, sku)
    row = _set_stock(tk, sku, shipNode, _quantity(quantity, "quantity"), inventoryAvailableDate)
    return {"inventory": _stock_view(tk, row)}


def single_item_inventory_by_ship_node(tk, sku, shipNode=None):
    sku = _known_sku(tk, sku)
    rows = _stock_rows(tk, sku)
    if shipNode not in (None, ""):
        rows = [row for row in rows if str(row.get("ship_node")) == str(shipNode).strip()]
        if not rows:
            raise not_found(f"inventory of SKU {sku} at ship node", shipNode)
    return {"sku": sku, "nodes": [_stock_view(tk, row) for row in rows], "total_count": len(rows)}


def update_item_inventory_per_ship_node(tk, sku, inventories):
    sku = _known_sku(tk, sku)
    nodes = _items(_obj(inventories, "inventories").get("nodes"), "inventories.nodes")
    wanted = []
    for index, entry in enumerate(nodes):
        entry = _obj(entry, f"inventories.nodes[{index}]")
        node = _text(entry.get("shipNode"), f"inventories.nodes[{index}].shipNode")
        if node in [name for name, _amount_, _date in wanted]:
            raise validation_error(f"inventories.nodes names ship node {node!r} twice.", field=f"inventories.nodes[{index}].shipNode")
        wanted.append((node, _quantity(entry.get("inputQty"), f"inventories.nodes[{index}].inputQty"), entry.get("inventoryAvailableDate")))
    updated = [_set_stock(tk, sku, node, amount, day, "inventories.nodes.shipNode") for node, amount, day in wanted]
    return {"sku": sku, "nodes": [_stock_view(tk, row) for row in updated]}


def multiple_item_inventory_for_all_ship_nodes(tk, limit=None, nextCursor=None):
    rows = _mine(tk, "ship_node_inventory", order="sku, inventory_id")
    part, paging = _cursor_page(rows, limit, nextCursor, default=10, maximum=50)
    return {"inventories": [_stock_view(tk, row) for row in part], **paging}


def _feed_entries(payload: Any, *names: str) -> list[Any]:
    """The item list of a feed file: the list itself, or the list under one of the given keys."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        value = _pick(payload, *names)
        if isinstance(value, list):
            return value
        for value in payload.values():
            if isinstance(value, list):
                return value
    raise validation_error(f"file must carry a list of items (key {names[0]!r}).", field="file")


def _try(action, *args: Any) -> tuple[Any, tuple[str, str] | None]:
    """Run one item of a feed; a refusal becomes that item's error instead of failing the call."""
    try:
        return action(*args), None
    except ToolError as error:
        return None, (error.code, error.message)


def bulk_item_inventory_update(tk, feedType, file, shipNode=None, fileName=None, contentType=None):
    kind = _one_of(str(feedType or "").upper() if str(feedType or "").upper() == "MP_INVENTORY" else feedType, ("inventory", "MP_INVENTORY"), "feedType")
    entries = _feed_entries(_file_payload(file), "inventory", "Inventory")
    results = []
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {}
        sku = str(_pick(entry, "sku") or "").strip()
        targets = []
        if kind == "MP_INVENTORY" and isinstance(_pick(entry, "shipNodes"), list):
            targets = [(_pick(node, "shipNode"), _pick(node, "quantity", "inputQty"), _pick(node, "inventoryAvailableDate")) for node in _pick(entry, "shipNodes") if isinstance(node, dict)]
        else:
            targets = [(_pick(entry, "shipNode") or shipNode, _pick(entry, "quantity", "inputQty"), _pick(entry, "inventoryAvailableDate"))]

        def apply(sku=sku, targets=targets):
            known = _known_sku(tk, sku)
            checked = [(node, _quantity(quantity if isinstance(quantity, dict) else {"unit": "EACH", "amount": quantity}, "quantity"), day) for node, quantity, day in targets]
            return [_set_stock(tk, known, node, amount, day) for node, amount, day in checked]

        _done, error = _try(apply)
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": next(iter(_mine(tk, "item", {"sku": sku})), None)})
    feed = _new_feed(tk, "MP_INVENTORY" if kind == "MP_INVENTORY" else "inventory", results, file_name=_text(fileName, "fileName", required=False))
    return _feed_result(tk, feed, results)


# ======================================================================================================
# Items: the seller's catalog, Walmart's catalog, taxonomy and specifications
# ======================================================================================================
def _item_by_sku(tk, sku: Any, field: str = "sku") -> dict[str, Any]:
    sku = _text(sku, field)
    row = next(iter(_mine(tk, "item", {"sku": sku})), None)
    if row is None:
        raise not_found("item (SKU)", sku)
    return row


def _item_view(tk, row: dict[str, Any], *, duplicates: bool = False, favorites: bool = False) -> dict[str, Any]:
    shown = _out(tk, "item", row, "seller_id") or {}
    if duplicates:
        shown["is_duplicate"] = any(other["item_id"] != row["item_id"] and _same_gtin(other.get("gtin"), row.get("gtin")) for other in _mine(tk, "item"))
    if favorites:
        insight = next(iter(_mine(tk, "insight_item", {"sku": row["sku"]})), None)
        shown["is_customer_favorite"] = bool(insight.get("is_customer_favorites")) if insight else None
    return shown


def _item_filter(rows: list[dict[str, Any]], **wanted: Any) -> list[dict[str, Any]]:
    for column, value in wanted.items():
        if value not in (None, ""):
            rows = [row for row in rows if str(row.get(column) or "").lower() == str(value).strip().lower()]
    return rows


def all_items(tk, nextCursor=None, sku=None, gtin=None, offset=None, limit=None, lifecycleStatus=None, publishedStatus=None, variantGroupId=None, condition=None, availability=None, showDuplicateItemInfo=None, includeCustomerFavoritesStatus=None):
    rows = _item_filter(_mine(tk, "item", order="sku"), sku=sku, lifecycle_status=lifecycleStatus, published_status=publishedStatus, variant_group_id=variantGroupId, condition=condition, availability=availability)
    if gtin not in (None, ""):
        rows = [row for row in rows if _same_gtin(row.get("gtin"), gtin)]
    start = _cursor(nextCursor) if nextCursor not in (None, "", "*") else _whole(offset or 0, "offset")
    part, paging = _page(rows, limit, start, default=20, maximum=200)
    following = paging["offset"] + len(part)
    return {"items": [_item_view(tk, row, duplicates=str(showDuplicateItemInfo).lower() != "false", favorites=str(includeCustomerFavoritesStatus).lower() == "true") for row in part], "total_count": paging["total_count"], "limit": paging["limit"], "offset": paging["offset"], "next_cursor": f"offset={following}" if following < paging["total_count"] else None}


def an_item(tk, id, productIdType=None, condition=None, availability=None, showDuplicateItemDetails=None, includeCustomerFavoritesStatus=None):
    wanted = _text(id, "id")
    kind = _one_of(productIdType or "SKU", ("SKU", "GTIN", "UPC", "ISBN", "EAN", "ITEM_ID"), "productIdType")
    rows = _item_filter(_mine(tk, "item", order="sku"), condition=condition, availability=availability)
    if kind == "SKU":
        rows = [row for row in rows if row["sku"] == wanted]
    elif kind == "ITEM_ID":
        rows = [row for row in rows if str(row["item_id"]) == wanted]
    elif kind == "UPC":
        rows = [row for row in rows if _same_gtin(row.get("upc"), wanted)]
    elif kind in ("GTIN", "EAN"):
        rows = [row for row in rows if _same_gtin(row.get("gtin"), wanted)]
    else:
        rows = []
    if not rows:
        raise not_found(f"item ({kind})", wanted)
    row = rows[0]
    shown = _item_view(tk, row, duplicates=str(showDuplicateItemDetails).lower() == "true", favorites=str(includeCustomerFavoritesStatus).lower() == "true")
    if str(showDuplicateItemDetails).lower() == "true":
        shown["duplicate_items"] = [other["sku"] for other in _mine(tk, "item", order="sku") if other["item_id"] != row["item_id"] and _same_gtin(other.get("gtin"), row.get("gtin"))]
    return {"item": shown}


def get_item_associations(tk, items):
    found = []
    for index, entry in enumerate(_items(items, "items", maximum=100)):
        item = _item_by_sku(tk, _obj(entry, f"items[{index}]").get("sku"), f"items[{index}].sku")
        links = []
        for link in tk.find("item_shipping_template", {"seller_id": _sid(tk), "sku": item["sku"]}, order="ship_node"):
            template = tk.get("shipping_templates", link.get("template_id")) or {}
            links.append({"shipping_template_id": link.get("template_id"), "shipping_template_name": template.get("name"), "shipping_template_type": template.get("type"), "ship_node": link.get("ship_node"), "assigned_at": link.get("created_at")})
        found.append({"sku": item["sku"], "associations": links})
    return {"items": found, "total_count": len(found)}


def _review_stats(tk) -> dict[str, tuple[int, float | None]]:
    """Number of published reviews and their mean rating per catalog item of the acting seller."""
    stats: dict[str, list[float]] = {}
    for review in _mine(tk, "review"):
        if str(review.get("review_status") or "").upper() == "PUBLISHED" and review.get("rating") is not None:
            stats.setdefault(str(review.get("item_id")), []).append(float(review["rating"]))
    return {key: (len(values), round(sum(values) / len(values), 2)) for key, values in stats.items()}


def catalog_search(tk, page=0, limit=100, nextCursor=None, query=None, filters=None, sort=None):
    rows = _mine(tk, "item", order="sku")
    reviews = _review_stats(tk)
    unpublished = {row["sku"]: _csv_list(row.get("unpublish_reasons")) for row in _mine(tk, "unpublished_item")}
    query = _obj(query, "query", required=False)
    if query.get("field") or query.get("value"):
        column = {"productName": "product_name", "sku": "sku", "gtin": "gtin", "wpid": "wpid", "upc": "upc", "isbn": None, "ean": "gtin", "itemId": "item_id", "condition": "condition"}[_one_of(query.get("field"), ("productName", "sku", "gtin", "wpid", "upc", "isbn", "ean", "itemId", "condition"), "query.field")]
        pattern = re.compile(".*".join(re.escape(part) for part in (_text(query.get("value"), "query.value") or "").lower().split("*")))
        test = pattern.search if column == "product_name" else pattern.fullmatch
        rows = [row for row in rows if column and test(str(row.get(column) or "").lower())]
    for index, entry in enumerate(_items(filters, "filters", required=False)):
        where = f"filters[{index}]"
        entry = _obj(entry, where)
        field = _one_of(entry.get("field"), ("num_reviews", "customerRating", "lifecycleStatus", "publishedStatus", "unpublishedReasons", "inventoryStatus", "price", "fulfillmentType"), f"{where}.field")
        op = _one_of(entry.get("op") or "equals", ("equals", "between", "greater_than", "less_than"), f"{where}.op")
        values = [str(value).strip() for value in _items(entry.get("values"), f"{where}.values")]
        if field in ("num_reviews", "customerRating", "price"):
            numbers = [_amount(value, f"{where}.values") for value in values]
            if op == "between" and len(numbers) != 2:
                raise validation_error(f"{where}: 'between' needs two values.", field=f"{where}.values")

            def number(row, field=field):
                if field == "price":
                    return row.get("price_amount")
                count, mean = reviews.get(str(row["item_id"]), (0, None))
                return count if field == "num_reviews" else mean

            def keep(value, op=op, numbers=numbers):
                if value is None:
                    return False
                value = float(value)
                return {"equals": value in numbers, "between": min(numbers) <= value <= max(numbers), "greater_than": value > numbers[0], "less_than": value < numbers[0]}[op]

            rows = [row for row in rows if keep(number(row))]
        elif op != "equals":
            raise validation_error(f"{where}: {field} can only be compared with 'equals'.", field=f"{where}.op")
        elif field == "unpublishedReasons":
            rows = [row for row in rows if {value.upper() for value in values} & {code.upper() for code in unpublished.get(row["sku"], [])}]
        elif field == "fulfillmentType":
            wanted = {"WFS" if "WFS" in value.upper() or "WALMART" in value.upper() else "SELLER" for value in values}
            rows = [row for row in rows if ("WFS" if row.get("is_wfs_eligible") else "SELLER") in wanted]
        else:
            column = {"lifecycleStatus": "lifecycle_status", "publishedStatus": "published_status", "inventoryStatus": "availability"}[field]
            rows = [row for row in rows if str(row.get(column) or "").lower().replace("_", "") in {value.lower().replace("_", "").replace(" ", "") for value in values}]
    sort = _obj(sort, "sort", required=False)
    if sort.get("field"):
        column = _sort_column(sort.get("field"), {"productName": "product_name", "sku": "sku", "price": "price_amount", "itemId": "item_id", "publishedStatus": "published_status", "lifecycleStatus": "lifecycle_status", "brand": "brand"}, "sort.field")
        rows = _sorted(rows, column, _one_of(sort.get("order") or "ASC", ("ASC", "DESC"), "sort.order"))
    size = _whole(100 if limit is None else limit, "limit", minimum=1, maximum=1000)
    start = _cursor(nextCursor) if nextCursor not in (None, "") else _whole(page or 0, "page") * size
    part = rows[start : start + size]
    shown = []
    for row in part:
        view = _item_view(tk, row)
        view["num_reviews"], view["customer_rating"] = reviews.get(str(row["item_id"]), (0, None))
        view["unpublished_reasons"] = unpublished.get(row["sku"], [])
        shown.append(view)
    return {"items": shown, "total_count": len(rows), "limit": size, "offset": start, "next_cursor": f"offset={start + size}" if start + size < len(rows) else None}


def get_items_count_by_status(tk, status=None):
    wanted = _one_of(status or "ALL", ("PUBLISHED", "UNPUBLISHED", "SYSTEM_PROBLEM", "IN_PROGRESS", "ALL"), "status")
    counts: dict[str, int] = {}
    for row in _mine(tk, "item"):
        counts[str(row.get("published_status"))] = counts.get(str(row.get("published_status")), 0) + 1
    if wanted != "ALL":
        counts = {wanted: counts.get(wanted, 0)}
    return {"counts": [{"status": name, "count": counts[name]} for name in sorted(counts)], "total_items": sum(counts.values())}


def get_item_count_by_groups(tk, variantGroupId=None):
    counts: dict[str, int] = {}
    for row in _mine(tk, "item"):
        if row.get("variant_group_id"):
            counts[row["variant_group_id"]] = counts.get(row["variant_group_id"], 0) + 1
    if variantGroupId not in (None, ""):
        wanted = str(variantGroupId).strip()
        if wanted not in counts:
            raise not_found("variant group", wanted)
        counts = {wanted: counts[wanted]}
    return {"variant_groups": [{"variant_group_id": name, "count": counts[name]} for name in sorted(counts)], "total_count": len(counts)}


def gtin_exemption_status(tk, category=None, productType=None, brand=None, exemptionStatus=None, submissionId=None, submissionTimeFrom=None, submissionTimeUpto=None, sortBy=None, sortOrder=None, nextCursor=None, limit=None):
    rows = _mine(tk, "gtin_exemption")
    for value, column in ((category, "category"), (productType, "product_type"), (brand, "brand")):
        if value not in (None, ""):
            rows = [row for row in rows if str(value).strip().lower() in str(row.get(column) or "").lower()]
    if exemptionStatus not in (None, ""):
        rows = [row for row in rows if row.get("exemption_status") == _one_of(exemptionStatus, ("APPROVED", "DENIED", "PROCESSING", "NEEDS_INFO", "CLOSED"), "exemptionStatus")]
    if submissionId not in (None, ""):
        rows = [row for row in rows if row.get("submission_id") == str(submissionId).strip()]
    low = _whole(submissionTimeFrom, "submissionTimeFrom") if submissionTimeFrom is not None else None
    high = _whole(submissionTimeUpto, "submissionTimeUpto") if submissionTimeUpto is not None else None
    if low is not None and high is not None and low > high:
        raise validation_error("submissionTimeFrom must not be later than submissionTimeUpto.", field="submissionTimeFrom")
    rows = [row for row in rows if (low is None or int(row.get("submission_time") or 0) >= low) and (high is None or int(row.get("submission_time") or 0) <= high)]
    column = {"category": "category", "productType": "product_type", "brand": "brand", "exemptionStatus": "exemption_status", "submissionId": "submission_id", "submissionTime": "submission_time"}[_one_of(sortBy or "submissionTime", ("category", "productType", "brand", "exemptionStatus", "submissionId", "submissionTime"), "sortBy")]
    rows.sort(key=lambda row: str(row["exemption_id"]))
    rows = _sorted(rows, column, _one_of(sortOrder or "DESC", ("ASC", "DESC"), "sortOrder"))
    part, paging = _cursor_page(rows, limit, nextCursor, default=25, maximum=1000)
    return {"exemptions": _outs(tk, "gtin_exemption", part, "seller_id"), **paging}


def get_spec(tk, feedType=None, version=None, productTypes=None):
    types = [_text(value, "productTypes") for value in _items(productTypes, "productTypes", required=False)]
    if len(types) > 20:
        raise limit_exceeded("At most 20 product types can be asked for in one request.", maximum=20, value=len(types))
    rows = tk.find("product_spec", order="spec_id")
    if feedType not in (None, ""):
        rows = [row for row in rows if str(row.get("feed_type") or "").upper() == str(feedType).strip().upper()]
    if version not in (None, ""):
        rows = [row for row in rows if str(row.get("version") or "").startswith(str(version).strip())]
    known = {str(row.get("product_type") or "").lower() for row in rows}
    if types:
        rows = [row for row in rows if str(row.get("product_type") or "").lower() in {name.lower() for name in types}]
    specs = [{"spec_id": row["spec_id"], "feed_type": row.get("feed_type"), "version": row.get("version"), "product_type": row.get("product_type"), "schema": _j(row.get("schema_json"))} for row in rows]
    return {"specs": specs, "total_count": len(specs), "product_types_not_found": [name for name in types if name.lower() not in known]}


def taxonomy(tk, version=None, feedType=None):
    wanted = str(version or "4.1").strip()
    if feedType not in (None, ""):
        _one_of(feedType, ("MP_ITEM", "MP_MAINTENANCE", "MP_WFS_ITEM", "OMNI_WFS"), "feedType")
    if wanted.startswith("4"):
        categories = [{"category_id": row["category_id"], "category_name": row.get("category_name"), "subcategories": [{"subcategory_id": sub["subcategory_id"], "subcategory_name": sub.get("subcategory_name"), "subcategory_code": sub.get("subcategory_id_code")} for sub in tk.find("legacy_taxonomy_subcategory", {"category_id": row["category_id"]}, order="subcategory_id")]} for row in tk.find("legacy_taxonomy_category", order="category_name") if str(row.get("version") or "").startswith(wanted)]
        return {"version": wanted, "categories": categories, "total_count": len(categories)}
    rows = [row for row in tk.find("taxonomy_category", order="category_name") if wanted.startswith(str(row.get("version") or "")) and (feedType in (None, "") or row.get("feed_type") == feedType)]
    categories = []
    for row in rows:
        groups = []
        for group in tk.find("taxonomy_product_type_group", {"category_id": row["category_id"]}, order="group_name"):
            groups.append(
                {
                    "group_id": group["group_id"],
                    "group_name": group.get("group_name"),
                    "description": group.get("description"),
                    "departments": [{"department_name": entry.get("department_name"), "department_number": entry.get("department_number")} for entry in tk.find("taxonomy_department", {"group_id": group["group_id"]}, order="department_id")],
                    "product_types": [{"product_type_id": entry["product_type_id"], "product_type_name": entry.get("product_type_name"), "description": entry.get("description")} for entry in tk.find("taxonomy_product_type", {"group_id": group["group_id"]}, order="product_type_name")],
                }
            )
        categories.append({"category_id": row["category_id"], "category_name": row.get("category_name"), "description": row.get("description"), "feed_type": row.get("feed_type"), "product_type_groups": groups})
    return {"version": wanted, "categories": categories, "total_count": len(categories)}


def item_search(tk, query=None, upc=None, gtin=None):
    if all(value in (None, "") for value in (query, upc, gtin)):
        raise validation_error("Give query, upc or gtin.", field="query")
    rows = tk.find("walmart_catalog_item", order="catalog_item_id")
    if upc not in (None, ""):
        rows = [row for row in rows if _same_gtin(row.get("upc"), upc)]
    if gtin not in (None, ""):
        rows = [row for row in rows if _same_gtin(row.get("gtin"), gtin)]
    if query not in (None, ""):
        words = str(query).lower().split()
        rows = [row for row in rows if all(word in " ".join(str(row.get(column) or "") for column in ("title", "brand", "search_keywords", "description", "product_type")).lower() for word in words)]
    return {"items": _outs(tk, "walmart_catalog_item", rows), "total_count": len(rows)}


def _retire(tk, sku: Any) -> dict[str, Any]:
    item = _item_by_sku(tk, sku)
    if str(item.get("lifecycle_status") or "").upper() == "RETIRED":
        raise conflict(f"Item {item['sku']} is already retired.", sku=item["sku"])
    return tk.update("item", item["item_id"], {"lifecycle_status": "RETIRED", "published_status": "UNPUBLISHED"})


def retire_an_item(tk, sku):
    item = _retire(tk, sku)
    return {"sku": item["sku"], "status": "RETIRED", "item": _item_view(tk, item), "message": f"Item {item['sku']} was retired: lifecycle status RETIRED, published status UNPUBLISHED."}


_ITEM_FEED_COLUMNS = {"productName": "product_name", "productDescription": "product_description", "shortDescription": "product_description", "brand": "brand", "manufacturer": "manufacturer", "productType": "product_type", "condition": "condition", "msrp": "msrp", "mainImageUrl": "main_image_url", "variantGroupId": "variant_group_id", "categoryId": "category_id"}


def _feed_item(tk, entry: dict[str, Any], kind: str) -> dict[str, Any]:
    """Create or update one catalog item from an item feed entry."""
    sku = _text(_pick(entry, "sku"), "sku")
    existing = next(iter(_mine(tk, "item", {"sku": sku})), None)
    values: dict[str, Any] = {column: _pick(entry, name) for name, column in _ITEM_FEED_COLUMNS.items() if _pick(entry, name) is not None}
    price = _pick(entry, "price", "priceAmount")
    if isinstance(price, dict):
        price = _pick(price, "amount")
    if price is not None:
        values["price_amount"] = _money(_amount(price, "price", positive=True))
    gtin = _pick(entry, "gtin", "productId")
    upc = _pick(entry, "upc")
    for name, value in (("gtin", gtin), ("upc", upc)):
        if value is not None:
            if not re.fullmatch(r"\d{12,14}", str(value).strip()):
                raise validation_error(f"{name} must have 12 to 14 digits.", field=name, value=value)
            values[name] = str(value).strip()
    if existing is not None:
        if kind == "MP_ITEM_MATCH" and not values:
            raise validation_error("The entry changes nothing.", field="sku")
        if values.get("category_id") and tk.get("category", values["category_id"]) is None:
            raise not_found("category", values["category_id"])
        return tk.update("item", existing["item_id"], values) if values else existing
    if kind == "MP_MAINTENANCE":
        raise not_found("item (SKU)", sku)
    for name in ("product_name", "price_amount"):
        if values.get(name) in (None, ""):
            raise validation_error(f"A new item needs {'productName' if name == 'product_name' else 'price'}.", field=name)
    if not values.get("gtin") and not values.get("upc"):
        raise validation_error("A new item needs a gtin or upc.", field="gtin")
    if values.get("category_id") and tk.get("category", values["category_id"]) is None:
        raise not_found("category", values["category_id"])
    code = values.get("gtin") or values.get("upc")
    if any(_same_gtin(other.get("gtin"), code) or _same_gtin(other.get("upc"), code) for other in tk.find("item")):
        raise conflict(f"Product identifier {code} is already used by another item.", product_id=code)
    return tk.insert(
        "item",
        {
            "item_id": _new_id(tk, "item", "item_id", "9", width=11, start=1),
            "seller_id": _sid(tk),
            "sku": sku,
            "wpid": _hex_id(tk, "item", "wpid", 12),
            "item_status": "ACTIVE",
            "published_status": "IN_PROGRESS",
            "lifecycle_status": "ACTIVE",
            "availability": "Out_of_stock",
            "condition": "New",
            "price_currency": CURRENCY,
            "is_wfs_eligible": kind == "MP_WFS_ITEM",
            **values,
        },
    )


def bulk_item_setup_multiple(tk, feedType, file, fileName=None, contentType=None):
    kind = _one_of(feedType, ("RETIRE_ITEM", "MP_ITEM", "MP_WFS_ITEM", "MP_ITEM_MATCH", "MP_MAINTENANCE", "SKU_TEMPLATE_MAP", "SHIPPING_OVERRIDES", "OMNI_WFS", "FITMENT_ACES", "FITMENT_PIES", "SPLIT_AND_MERGE"), "feedType")
    if kind == "OMNI_WFS":
        return convert_items_for_wfs(tk, file, "OMNI_WFS")
    entries = _feed_entries(_file_payload(file), "MPItem", "items", "item", "RetireItem", "skuTemplateMap", "fitment")
    if len(entries) > 10000:
        raise limit_exceeded("A feed holds at most 10,000 items.", maximum=10000, value=len(entries))
    results = []
    seen: set[str] = set()
    stored = True
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {"sku": entry}
        nested = next((value for key, value in entry.items() if isinstance(value, dict) and re.sub(r"[^a-z]", "", str(key).lower()) in ("orderable", "item", "mpitem")), None)
        if nested:
            entry = {**{key: value for key, value in entry.items() if not isinstance(value, dict)}, **nested}
        sku = str(_pick(entry, "sku") or "").strip()

        def apply(entry=entry, sku=sku):
            if not sku:
                raise validation_error("The entry names no SKU.", field="sku")
            if sku in seen:
                raise validation_error("The SKU appears more than once in the feed.", field="sku")
            if kind == "RETIRE_ITEM":
                return _retire(tk, sku)
            if kind in ("MP_ITEM", "MP_WFS_ITEM", "MP_ITEM_MATCH", "MP_MAINTENANCE"):
                return _feed_item(tk, entry, kind)
            item = _item_by_sku(tk, sku)
            if kind == "SKU_TEMPLATE_MAP":
                _map_template(tk, item["sku"], _pick(entry, "shippingTemplateId", "templateId"), _pick(entry, "shipNode", "fulfillmentCenterId"))
            elif kind == "SPLIT_AND_MERGE":
                group = _text(_pick(entry, "variantGroupId"), "variantGroupId", required=False)
                item = tk.update("item", item["item_id"], {"variant_group_id": group})
            return item

        item, error = _try(apply)
        seen.add(sku)
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": item})
    if kind in ("SHIPPING_OVERRIDES", "FITMENT_ACES", "FITMENT_PIES"):
        stored = False
    feed = _new_feed(tk, kind, results, file_name=_text(fileName, "fileName", required=False))
    result = _feed_result(tk, feed, results)
    if not stored:
        result["note"] += f" For a {kind} feed each entry is checked against your catalog and the result is recorded, but the data has no place for the fitment or override details themselves, so they are not kept."
    return result


def _map_template(tk, sku: str, template_id: Any, node: Any) -> dict[str, Any]:
    """Assign a shipping template (and a ship node) to a SKU; one assignment per SKU and ship node."""
    template = _own(tk, "shipping_templates", _text(template_id, "shippingTemplateId"), label="shipping template")
    node = _text(node, "shipNode")
    if node not in {str(row["ship_node"]) for row in _mine(tk, "fulfillment_centers")}:
        raise not_found("fulfillment center (ship node)", node)
    now = _iso(tk.ctx.now())
    current = tk.first("item_shipping_template", {"seller_id": _sid(tk), "sku": sku, "ship_node": node})
    if current is not None:
        _patch(tk, "item_shipping_template", {"seller_id": _sid(tk), "sku": sku, "ship_node": node}, {"template_id": template["id"], "updated_at": now})
    else:
        tk.insert("item_shipping_template", {"seller_id": _sid(tk), "sku": sku, "ship_node": node, "template_id": template["id"], "created_at": now, "updated_at": now})
    return tk.first("item_shipping_template", {"seller_id": _sid(tk), "sku": sku, "ship_node": node})


# ------------------------------------------------------------------------------------- lag time
def lag_time(tk, sku):
    item_sku = _text(sku, "sku")
    row = next(iter(_mine(tk, "lag_time", {"sku": item_sku})), None)
    if row is None:
        if not _mine(tk, "item", {"sku": item_sku}):
            raise not_found("item (SKU)", item_sku)
        return {"sku": item_sku, "fulfillment_lag_time": 0, "note": "No lag time has been set for this SKU; the default of 0 days applies."}
    return {"sku": row["sku"], "fulfillment_lag_time": row.get("fulfillment_lag_time"), "additional_attributes": _j(row.get("additional_attributes")), "feed_id": row.get("feed_id"), "updated_at": row.get("updated_at")}


def update_lag_time(tk, feedType, lagTimeHeader, lagTime=None):
    if str(feedType or "").strip().lower() != "lagtime":
        raise validation_error("feedType must be 'lagtime'.", field="feedType", value=feedType)
    header = _obj(lagTimeHeader, "lagTimeHeader")
    version = _text(header.get("version"), "lagTimeHeader.version")
    feed_day = (_when(header.get("feedDate"), "lagTimeHeader.feedDate") or tk.ctx.now()).strftime("%Y-%m-%d")
    entries = _items(lagTime, "lagTime", maximum=10000)
    results = []
    applied = []
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {}
        sku = str(entry.get("sku") or "").strip()

        def check(entry=entry, sku=sku):
            item = _item_by_sku(tk, sku)
            days = _whole(entry.get("fulfillmentLagTime") or 0, "fulfillmentLagTime", maximum=30)
            attributes = [{"name": _text(_obj(pair, "additionalAttributes entry").get("name"), "additionalAttributes.name"), "value": _text(pair.get("value"), "additionalAttributes.value")} for pair in _items(entry.get("additionalAttributes"), "additionalAttributes", required=False)]
            return item, days, attributes

        checked, error = _try(check)
        if error is None and any(sku == done[0]["sku"] for done in applied):
            error = ("VALIDATION_ERROR", "The SKU appears more than once in the feed.")
        if error:
            results.append({"sku": sku or None, "error": error})
        else:
            applied.append(checked)
            results.append({"sku": sku, "item": checked[0]})
    feed = _new_feed(tk, "LAGTIME", results)
    stamp = tk.now("lag_time", "updated_at")
    for item, days, attributes in applied:
        values = {"fulfillment_lag_time": days, "additional_attributes": attributes or None, "feed_id": feed["feed_id"], "version": version, "feed_date": feed_day, "raw_json": {"sku": item["sku"], "fulfillmentLagTime": days, "additionalAttributes": attributes}, "updated_at": stamp}
        if _mine(tk, "lag_time", {"sku": item["sku"]}):
            _patch(tk, "lag_time", {"seller_id": _sid(tk), "sku": item["sku"]}, values)
        else:
            tk.insert("lag_time", {"seller_id": _sid(tk), "sku": item["sku"], "created_at": stamp, **values})
    return _feed_result(tk, feed, results, lag_times=[{"sku": item["sku"], "fulfillment_lag_time": days} for item, days, _attributes in applied])


# ======================================================================================================
# Notifications: event types, webhook subscriptions, test notifications
# ======================================================================================================
_AUTH_KEYS = ("authMethod", "userName", "password", "authHeaderName", "authUrl", "clientSecret", "clientId")


def _subscription_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    """A subscription without its credentials: only the method and the non-secret parts of ``auth_details``."""
    shown = _out(tk, "subscription", row, "auth_details") or {}
    shown["auth"] = _redact(_j(row.get("auth_details"))) if row.get("auth_details") else None
    shown["headers"] = _redact(_j(row.get("headers"))) if row.get("headers") else None
    return shown


def _own_subscription(tk, subscription_id: Any) -> dict[str, Any]:
    return _own(tk, "subscription", _text(subscription_id, "subscriptionId"), owner="partner_id", label="subscription")


def _event(tk, event_type: Any, version: Any, resource: Any, field: str = "") -> dict[str, Any]:
    name = _text(event_type, f"{field}eventType")
    row = tk.get("event_type", name)
    if row is None:
        raise not_found("event type", name)
    wanted_version = _text(version, f"{field}eventVersion")
    wanted_resource = _text(resource, f"{field}resourceName")
    if wanted_version.upper() != str(row.get("event_version") or "").upper() or wanted_resource.upper() != str(row.get("resource_name") or "").upper():
        raise validation_error(f"Event type {name} has version {row.get('event_version')} and resource {row.get('resource_name')}.", field=f"{field}eventVersion", event_version=row.get("event_version"), resource_name=row.get("resource_name"))
    return row


def _url(value: Any, field: str) -> str:
    url = _text(value, field, limit=2000)
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(:\d+)?(/\S*)?", url):
        raise validation_error(f"{field} must be an https URL.", field=field, value=url)
    return url


def _auth(value: Any, field: str) -> dict[str, Any] | None:
    """Checked authentication details of a webhook (kept with the subscription, never returned)."""
    details = _obj(value, field, required=False)
    if not details:
        return None
    unknown = [key for key in details if key not in _AUTH_KEYS]
    if unknown:
        raise validation_error(f"{field} has unknown entries: {', '.join(unknown)}.", field=field)
    method = _one_of(details.get("authMethod"), ("BASIC_AUTH", "OAUTH", "HMAC"), f"{field}.authMethod")
    needed = {"BASIC_AUTH": ("userName", "password"), "OAUTH": ("clientId", "clientSecret", "authUrl"), "HMAC": ("clientSecret",)}[method]
    missing = [key for key in needed if details.get(key) in (None, "")]
    if missing:
        raise validation_error(f"{field}: {method} needs {', '.join(missing)}.", field=field, missing=missing)
    if method == "OAUTH":
        _url(details.get("authUrl"), f"{field}.authUrl")
    return {key: details[key] for key in _AUTH_KEYS if details.get(key) not in (None, "")}


def _headers(value: Any, field: str) -> dict[str, Any] | None:
    headers = _obj(value, field, required=False)
    for key, item in headers.items():
        if not isinstance(item, str):
            raise validation_error(f"{field}.{key} must be text.", field=f"{field}.{key}")
    return headers or None


def _subscription_log(tk, subscription_id: str, action: str, before: dict[str, Any] | None, after: dict[str, Any] | None, reason: str) -> None:
    tk.insert("subscription_history", {"subscription_id": subscription_id, "partner_id": _sid(tk), "action": action, "previous_status": (before or {}).get("status"), "new_status": (after or {}).get("status"), "previous_url": (before or {}).get("event_url"), "new_url": (after or {}).get("event_url"), "changed_by": "API User", "change_reason": reason, "created_at": tk.now("subscription_history", "created_at")})


def event_types(tk):
    rows = tk.find("event_type", order="resource_name, event_type")
    return {"events": _outs(tk, "event_type", rows), "total_count": len(rows)}


def all_subscriptions(tk, subscriptionId=None, eventType=None, resourceName=None, status=None):
    rows = _mine(tk, "subscription", order="created_at, subscription_id", owner="partner_id")
    if subscriptionId not in (None, ""):
        rows = [_own_subscription(tk, subscriptionId)]
    if eventType not in (None, ""):
        rows = [row for row in rows if str(row.get("event_type") or "").upper() == str(eventType).strip().upper()]
    if resourceName not in (None, ""):
        rows = [row for row in rows if str(row.get("resource_name") or "").upper() == str(resourceName).strip().upper()]
    if status not in (None, ""):
        rows = [row for row in rows if row.get("status") == _one_of(status, ("ACTIVE", "INACTIVE"), "status")]
    return {"subscriptions": [_subscription_view(tk, row) for row in rows], "total_count": len(rows)}


def create_subscription(tk, events):
    wanted = []
    taken = {(row.get("event_type"), row.get("resource_name")) for row in _mine(tk, "subscription", owner="partner_id")}
    for index, entry in enumerate(_items(events, "events", maximum=50)):
        where = f"events[{index}]."
        entry = _obj(entry, f"events[{index}]")
        event = _event(tk, entry.get("eventType"), entry.get("eventVersion"), entry.get("resourceName"), where)
        key = (event["event_type"], event.get("resource_name"))
        if key in taken:
            raise conflict(f"You already have a subscription for event {event['event_type']} ({event.get('resource_name')}).", event_type=event["event_type"])
        taken.add(key)
        wanted.append({"event_type": event["event_type"], "event_version": event.get("event_version"), "resource_name": event.get("resource_name"), "status": _one_of(entry.get("status"), ("ACTIVE", "INACTIVE"), f"{where}status"), "event_url": _url(entry.get("eventUrl"), f"{where}eventUrl"), "auth_details": _auth(entry.get("authDetails"), f"{where}authDetails"), "headers": _headers(entry.get("headers"), f"{where}headers")})
    created = []
    for values in wanted:
        row = tk.insert("subscription", {"subscription_id": _uuid(tk, "subscription", "subscription_id"), "partner_id": _sid(tk), **values})
        _subscription_log(tk, row["subscription_id"], "CREATE", None, row, "Subscription created")
        created.append(row)
    return {"subscriptions": [_subscription_view(tk, row) for row in created], "note": "The subscription is stored. No notification is sent from this environment."}


def update_subscription(tk, subscriptionId, eventType=None, eventVersion=None, resourceName=None, eventUrl=None, authDetails=None, headers=None, status=None):
    current = _own_subscription(tk, subscriptionId)
    changes: dict[str, Any] = {}
    if any(value not in (None, "") for value in (eventType, eventVersion, resourceName)):
        event = _event(tk, eventType or current.get("event_type"), eventVersion or current.get("event_version"), resourceName or current.get("resource_name"))
        twin = next((row for row in _mine(tk, "subscription", owner="partner_id") if row["subscription_id"] != current["subscription_id"] and row.get("event_type") == event["event_type"] and row.get("resource_name") == event.get("resource_name")), None)
        if twin is not None:
            raise conflict(f"Your subscription {twin['subscription_id']} already covers event {event['event_type']}.", subscription_id=twin["subscription_id"])
        changes.update({"event_type": event["event_type"], "event_version": event.get("event_version"), "resource_name": event.get("resource_name")})
    if eventUrl not in (None, ""):
        changes["event_url"] = _url(eventUrl, "eventUrl")
    if authDetails:
        changes["auth_details"] = _auth(authDetails, "authDetails")
    if headers:
        changes["headers"] = _headers(headers, "headers")
    if status not in (None, ""):
        changes["status"] = _one_of(status, ("ACTIVE", "INACTIVE"), "status")
    if not changes:
        raise validation_error("Give at least one value to change.", field="subscriptionId")
    updated = tk.update("subscription", current["subscription_id"], changes)
    _subscription_log(tk, current["subscription_id"], "UPDATE", current, updated, "Subscription updated")
    return {"subscription": _subscription_view(tk, updated)}


def delete_subscription(tk, subscriptionId):
    current = _own_subscription(tk, subscriptionId)
    tk.delete("subscription", {"subscription_id": current["subscription_id"]})
    _subscription_log(tk, current["subscription_id"], "DELETE", current, None, "Subscription deleted")
    return {"subscription_id": current["subscription_id"], "deleted": True, "message": f"Subscription {current['subscription_id']} was deleted."}


def test_notification(tk, eventType, eventVersion, resourceName, eventUrl, authDetails=None, headers=None):
    event = _event(tk, eventType, eventVersion, resourceName)
    url = _url(eventUrl, "eventUrl")
    auth = _auth(authDetails, "authDetails")
    stamp = tk.now("test_notification", "created_at")
    message = "Recorded only: nothing leaves this environment, so the URL was not called and its reachability is not known."
    tk.insert(
        "test_notification",
        {"partner_id": _sid(tk), "event_type": event["event_type"], "event_version": event.get("event_version"), "resource_name": event.get("resource_name"), "event_url": url, "auth_details": _redact(auth) if auth else None, "headers": _redact(_headers(headers, "headers")), "test_status": "NOT_SENT", "response_message": message, "retry_count": 0, "created_at": stamp, "completed_at": stamp},
    )
    return {"event_type": event["event_type"], "event_version": event.get("event_version"), "resource_name": event.get("resource_name"), "event_url": url, "auth_method": (auth or {}).get("authMethod"), "test_status": "NOT_SENT", "delivered": False, "message": message}


# ======================================================================================================
# On-request reports and report schedules
# ======================================================================================================
_REPORT_TYPES = ("ITEM", "INVENTORY", "CANCELLATION", "DELIVERY_DEFECT", "ITEM_PERFORMANCE", "PROMO", "RETURN_OVERRIDES", "CPA", "SHIPPING_CONFIGURATION", "SHIPPING_PROGRAM", "FITMENT_MISSING_ATTR", "FITMENT_ACES_COVERAGE", "BUYBOX", "ASSORTMENT_RECOMMENDATIONS", "LAGTIME")
_REPORT_AGE_DAYS = 30


def _recent(tk, row: dict[str, Any]) -> bool:
    submitted = _dt(row.get("request_submission_date"))
    return submitted is not None and tk.ctx.now() - submitted <= timedelta(days=_REPORT_AGE_DAYS)


def _request_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "report_request", row, "seller_id", "download_url", "download_url_expiration_time") or {}
    error = _j(row.get("raw_json"), {})
    if isinstance(error, dict) and error.get("error"):
        shown["error"] = {"code": error.get("errorCode"), "message": error.get("error")}
    return shown


def _own_request(tk, request_id: Any) -> dict[str, Any]:
    row = _own(tk, "report_request", _text(request_id, "requestId"), label="report request")
    if not _recent(tk, row):
        raise ToolError("NOT_FOUND", f"Report request {row['request_id']} was submitted on {row.get('request_submission_date')}; requests older than {_REPORT_AGE_DAYS} days can no longer be fetched.", details={"request_submission_date": row.get("request_submission_date")})
    return row


def _row_filters(value: Any, field: str) -> list[dict[str, Any]]:
    filters = []
    for index, entry in enumerate(_items(value, field, required=False)):
        where = f"{field}[{index}]"
        entry = _obj(entry, where)
        kind = _one_of(entry.get("type") or entry.get("rowFilterType"), ("enumFilter", "rangeFilter", "multiValueFilter"), f"{where}.type")
        column = _text(entry.get("columnName"), f"{where}.columnName")
        if kind == "rangeFilter":
            if entry.get("from") in (None, "") and entry.get("to") in (None, ""):
                raise validation_error(f"{where}: a range filter needs 'from' and/or 'to'.", field=where)
            filters.append({"type": kind, "columnName": column, **{key: str(entry[key]) for key in ("from", "to") if entry.get(key) not in (None, "")}})
        else:
            filters.append({"type": kind, "columnName": column, "values": [_text(item, f"{where}.values") for item in _items(entry.get("values"), f"{where}.values")]})
    return filters


def _report_window(start: Any, end: Any) -> dict[str, str]:
    first, last = _when(start, "dataStartTime"), _when(end, "dataEndTime", end_of_day=True)
    _range(first, last, "dataStartTime", "dataEndTime")
    return {key: _iso(value) for key, value in (("dataStartTime", first), ("dataEndTime", last)) if value is not None}


def create_report_request(tk, reportType, reportVersion, rowFilters=None, excludeColumns=None, dataStartTime=None, dataEndTime=None):
    kind = _one_of(reportType, (*_REPORT_TYPES, "API_traffic_report"), "reportType")
    version = _text(reportVersion, "reportVersion", limit=20)
    payload: dict[str, Any] = {}
    filters = _row_filters(rowFilters, "rowFilters")
    if filters:
        payload["rowFilters"] = filters
    columns = [_text(item, "excludeColumns") for item in _items(excludeColumns, "excludeColumns", required=False)]
    if columns:
        payload["excludeColumns"] = columns
    payload.update(_report_window(dataStartTime, dataEndTime))
    stamp = tk.now("report_request", "request_submission_date")
    row = tk.insert("report_request", {"request_id": _uuid(tk, "report_request", "request_id"), "seller_id": _sid(tk), "request_status": "RECEIVED", "request_submission_date": stamp, "report_type": kind, "report_version": version, "src": "API", "payload": payload or None, "created_at": stamp, "updated_at": stamp})
    return {"report_request": _request_view(tk, row), "note": "The request is recorded with the status RECEIVED. No report file is produced in this environment, so the request does not move on to READY by itself."}


def get_all_report_requests(tk, reportType, reportVersion=None, requestStatus=None, src=None, requestSubmissionStartDate=None, requestSubmissionEndDate=None, page=1, limit=10):
    kind = _one_of(reportType, _REPORT_TYPES, "reportType")
    start, end = _when(requestSubmissionStartDate, "requestSubmissionStartDate"), _when(requestSubmissionEndDate, "requestSubmissionEndDate", end_of_day=True)
    _range(start, end, "requestSubmissionStartDate", "requestSubmissionEndDate")
    rows = [row for row in _mine(tk, "report_request", {"report_type": kind}) if _recent(tk, row) and _in_range(row.get("request_submission_date"), start, end)]
    if reportVersion not in (None, ""):
        rows = [row for row in rows if str(row.get("report_version") or "").lower() == str(reportVersion).strip().lower()]
    if requestStatus not in (None, ""):
        rows = [row for row in rows if row.get("request_status") == _one_of(requestStatus, ("RECEIVED", "INPROGRESS", "READY", "ERROR"), "requestStatus")]
    if src not in (None, ""):
        rows = [row for row in rows if row.get("src") == _one_of(src, ("SC", "API", "Scheduler"), "src")]
    rows.sort(key=lambda row: str(row["request_id"]))
    rows.sort(key=lambda row: _dt(row.get("request_submission_date")) or datetime.min.replace(tzinfo=UTC), reverse=True)
    number = _whole(1 if page is None else page, "page", minimum=1)
    size = _whole(10 if limit is None else limit, "limit", minimum=1, maximum=200)
    part = rows[(number - 1) * size : number * size]
    return {"report_requests": [_request_view(tk, row) for row in part], "total_count": len(rows), "page": number, "limit": size, "has_more": number * size < len(rows), "note": f"Only requests submitted in the last {_REPORT_AGE_DAYS} days are listed."}


def report_request_status(tk, requestId):
    return {"report_request": _request_view(tk, _own_request(tk, requestId))}


def download_report_url(tk, requestId):
    row = _own_request(tk, requestId)
    if row.get("request_status") != "READY" or not row.get("download_url"):
        raise invalid_transition(f"Report request {row['request_id']} is {row.get('request_status')}; a download URL exists only once the report is READY.", request_status=row.get("request_status"))
    expiry = _dt(row.get("download_url_expiration_time"))
    if expiry is not None and expiry < tk.ctx.now():
        raise conflict(f"The download URL of report request {row['request_id']} expired on {row.get('download_url_expiration_time')}.", download_url_expiration_time=row.get("download_url_expiration_time"))
    return {"request_id": row["request_id"], "request_status": row.get("request_status"), "download_url": row.get("download_url"), "download_url_expiration_time": row.get("download_url_expiration_time"), "note": "The URL is the one stored with the request; nothing is downloaded in this environment."}


def _next_run(start: datetime, frequency: str, hour: int | None, day_of_month: int | None, day_of_week: int | None, month_of_year: int | None) -> datetime | None:
    """The first run at or after ``start`` that fits the schedule."""
    if frequency == "HOURLY":
        base = start.replace(minute=0, second=0, microsecond=0)
        return base if base >= start else base + timedelta(hours=1)
    day = start.replace(hour=0, minute=0, second=0, microsecond=0)
    for _ in range(366 * 9):
        fits = True
        if frequency == "WEEKLY" and day_of_week is not None:
            fits = day.weekday() == day_of_week
        if frequency in ("MONTHLY", "YEARLY") and day_of_month is not None:
            fits = day.day == day_of_month
        if frequency == "YEARLY" and month_of_year is not None:
            fits = fits and day.month == month_of_year
        candidate = day.replace(hour=hour or 0)
        if fits and candidate >= start:
            return candidate
        day += timedelta(days=1)
    return None


def _schedule_parts(frequency: str, hour: Any, day_of_month: Any, day_of_week: Any, month_of_year: Any, repeats: Any) -> dict[str, Any]:
    parts: dict[str, Any] = {"repeats_every": _whole(repeats, "repeatsEvery", minimum=1, maximum=365)}
    parts["hour"] = _whole(hour, "hour", maximum=23) if hour is not None else None
    parts["day_of_month"] = _whole(day_of_month, "dayOfMonth", minimum=1, maximum=31) if day_of_month is not None else None
    parts["day_of_week"] = _whole(day_of_week, "dayOfWeek", maximum=6) if day_of_week is not None else None
    parts["month_of_year"] = _whole(month_of_year, "monthOfYear", minimum=1, maximum=12) if month_of_year is not None else None
    needs = {"HOURLY": (), "DAILY": ("hour",), "WEEKLY": ("hour", "day_of_week"), "MONTHLY": ("hour", "day_of_month"), "YEARLY": ("hour", "day_of_month", "month_of_year")}[frequency]
    names = {"hour": "hour", "day_of_month": "dayOfMonth", "day_of_week": "dayOfWeek", "month_of_year": "monthOfYear"}
    missing = [names[key] for key in needs if parts[key] is None]
    if missing:
        raise validation_error(f"A {frequency} schedule needs {', '.join(missing)}.", field=missing[0], frequency=frequency)
    for key in names:
        if key not in needs:
            parts[key] = None
    if frequency == "YEARLY" and parts["day_of_month"] > (29 if parts["month_of_year"] == 2 else 30 if parts["month_of_year"] in (4, 6, 9, 11) else 31):
        raise validation_error("dayOfMonth does not exist in that month.", field="dayOfMonth")
    return parts


def _schedule_payload(frequency: str, parts: dict[str, Any], filters: Any) -> dict[str, Any]:
    names = {"day_of_month": "dayOfMonth", "day_of_week": "dayOfWeek", "month_of_year": "monthOfYear", "hour": "hour"}
    payload: dict[str, Any] = {names[key]: parts[key] for key in names if parts.get(key) is not None}
    payload.update({"frequency": frequency, "repeatsEvery": parts["repeats_every"]})
    if filters:
        payload["filters"] = filters
    return payload


def _schedule_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "report_schedule", row, "seller_id") or {}


def _own_schedule(tk, schedule_id: Any) -> dict[str, Any]:
    return _own(tk, "report_schedule", _text(schedule_id, "scheduleId"), label="report schedule")


def _schedule_start(tk, value: Any) -> datetime:
    start = _when(value, "scheduleStartDate")
    if start is None:
        raise validation_error("scheduleStartDate is required.", field="scheduleStartDate")
    if start.strftime("%Y-%m-%d") < tk.today():
        raise validation_error("scheduleStartDate must not be in the past.", field="scheduleStartDate", today=tk.today())
    return start


def get_all_report_schedules(tk, reportType):
    rows = _mine(tk, "report_schedule", {"report_type": _one_of(reportType, _REPORT_TYPES, "reportType")}, order="request_submission_date, schedule_id")
    return {"schedules": [_schedule_view(tk, row) for row in rows], "total_count": len(rows)}


def get_single_report_schedules(tk, scheduleId):
    return {"schedule": _schedule_view(tk, _own_schedule(tk, scheduleId))}


def create_report_schedule(tk, reportType, reportVersion=None, frequency=None, repeatsEvery=None, scheduleStartDate=None, hour=None, dayOfMonth=None, dayOfWeek=None, monthOfYear=None, filters=None):
    kind = _one_of(reportType, _REPORT_TYPES, "reportType")
    version = _text(reportVersion, "reportVersion", limit=20)
    often = _one_of(frequency, ("HOURLY", "DAILY", "WEEKLY", "MONTHLY", "YEARLY"), "frequency")
    if repeatsEvery is None:
        raise validation_error("repeatsEvery is required.", field="repeatsEvery")
    parts = _schedule_parts(often, hour, dayOfMonth, dayOfWeek, monthOfYear, repeatsEvery)
    start = _schedule_start(tk, scheduleStartDate)
    given = _obj(filters, "filters", required=False)
    kept: dict[str, Any] = {}
    if given:
        rows = _row_filters(given.get("rowFilters"), "filters.rowFilters")
        if rows:
            kept["rowFilters"] = rows
        columns = [_text(item, "filters.excludeColumns") for item in _items(given.get("excludeColumns"), "filters.excludeColumns", required=False)]
        if columns:
            kept["excludeColumns"] = columns
        kept.update(_report_window(given.get("dataStartTime"), given.get("dataEndTime")))
    twin = next((row for row in _mine(tk, "report_schedule", {"report_type": kind}) if row.get("frequency") == often and str(row.get("report_version")) == version and all(row.get(key) == parts[key] for key in ("repeats_every", "hour", "day_of_month", "day_of_week", "month_of_year"))), None)
    if twin is not None:
        raise conflict(f"Your schedule {twin['schedule_id']} already runs this report at the same times.", schedule_id=twin["schedule_id"])
    following = _next_run(max(start, tk.ctx.now()), often, parts["hour"], parts["day_of_month"], parts["day_of_week"], parts["month_of_year"])
    stamp = tk.now("report_schedule", "request_submission_date")
    row = tk.insert(
        "report_schedule",
        {"schedule_id": _uuid(tk, "report_schedule", "schedule_id"), "seller_id": _sid(tk), "request_submission_date": stamp, "report_type": kind, "report_version": version, "report_summary": f"{often.capitalize()} {kind} report", "schedule_start_date": _plain(start), "next_scheduled_time": _plain(following) if following else None, "frequency": often, "payload": _schedule_payload(often, parts, kept), "created_at": stamp, "updated_at": stamp, "request_modified_time": stamp, **parts},
    )
    return {"schedule": _schedule_view(tk, row), "note": "The schedule is stored and its next run time is worked out from it. No report is generated in this environment."}


def update_report_schedule(tk, scheduleId, repeatsEvery=None, hour=None, dayOfMonth=None, dayOfWeek=None, monthOfYear=None, scheduleStartDate=None):
    current = _own_schedule(tk, scheduleId)
    if all(value is None for value in (repeatsEvery, hour, dayOfMonth, dayOfWeek, monthOfYear, scheduleStartDate)):
        raise validation_error("Give at least one value to change.", field="scheduleId")
    often = str(current.get("frequency"))
    pick = lambda new, column: new if new is not None else current.get(column)  # noqa: E731
    parts = _schedule_parts(often, pick(hour, "hour"), pick(dayOfMonth, "day_of_month"), pick(dayOfWeek, "day_of_week"), pick(monthOfYear, "month_of_year"), pick(repeatsEvery, "repeats_every"))
    start = _schedule_start(tk, scheduleStartDate) if scheduleStartDate is not None else (_dt(current.get("schedule_start_date")) or tk.ctx.now())
    following = _next_run(max(start, tk.ctx.now()), often, parts["hour"], parts["day_of_month"], parts["day_of_week"], parts["month_of_year"])
    filters = (_j(current.get("payload"), {}) or {}).get("filters")
    stamp = tk.now("report_schedule", "request_modified_time")
    updated = tk.update("report_schedule", current["schedule_id"], {**parts, "schedule_start_date": _plain(start), "next_scheduled_time": _plain(following) if following else None, "payload": _schedule_payload(often, parts, filters), "request_modified_time": stamp})
    return {"schedule": _schedule_view(tk, updated)}


def delete_report_schedule(tk, scheduleId):
    current = _own_schedule(tk, scheduleId)
    tk.delete("report_schedule", {"schedule_id": current["schedule_id"]})
    return {"schedule_id": current["schedule_id"], "deleted": True, "message": f"Report schedule {current['schedule_id']} was deleted; no further reports will be generated for it."}


# ======================================================================================================
# Orders: purchase orders and their lines
# ======================================================================================================
_ORDER_WINDOW_DAYS = 180


def _order(tk, purchase_order_id: Any) -> dict[str, Any]:
    wanted = _text(purchase_order_id, "purchaseOrderId")
    row = next(iter(_mine(tk, "orders", {"purchase_order_id": wanted})), None)
    if row is None:
        raise not_found("purchase order", wanted)
    return row


def _line_history(tk, line_id: str) -> list[dict[str, Any]]:
    return tk.db.query('SELECT rowid AS rid, * FROM "order_line_statuses" WHERE order_line_id = :line ORDER BY created_at, rowid', {"line": line_id})


def _line_status(tk, line_id: str) -> str | None:
    history = _line_history(tk, line_id)
    return history[-1]["status"] if history else None


def _order_lines(tk, order: dict[str, Any]) -> list[dict[str, Any]]:
    return tk.find("order_lines", {"order_id": order["order_id"]}, order="line_number, order_line_id")


def _order_view(tk, order: dict[str, Any], *, product: bool = False) -> dict[str, Any]:
    shown = _out(tk, "orders", order, "seller_id") or {}
    shown["shipping_info"] = _out(tk, "shipping_info", tk.first("shipping_info", {"order_id": order["order_id"]}), "order_id")
    lines = []
    for line in _order_lines(tk, order):
        view = _out(tk, "order_lines", line, "order_id", *(() if product else ("image_url", "weight_value", "weight_unit"))) or {}
        history = _line_history(tk, line["order_line_id"])
        view["status"] = history[-1]["status"] if history else None
        view["statuses"] = [{key: value for key, value in (_out(tk, "order_line_statuses", {name: entry[name] for name in entry.keys() if name != "rid"}, "order_line_id") or {}).items() if value is not None} for entry in history]
        view["charges"] = _outs(tk, "order_line_charges", tk.find("order_line_charges", {"order_line_id": line["order_line_id"]}, order="rowid"), "order_line_id", "created_at")
        view["tracking"] = _outs(tk, "order_tracking", tk.find("order_tracking", {"order_line_id": line["order_line_id"]}, order="rowid"), "order_line_id")
        view["refunds"] = _outs(tk, "order_refunds", tk.find("order_refunds", {"order_line_id": line["order_line_id"]}, order="created_at, refund_id"), "order_line_id")
        lines.append(view)
    shown["order_lines"] = lines
    return shown


def _order_search(tk, *, sku=None, customerOrderId=None, purchaseOrderId=None, status=None, createdStartDate=None, createdEndDate=None, fromExpectedShipDate=None, toExpectedShipDate=None, lastModifiedStartDate=None, lastModifiedEndDate=None, shipNodeType=None, shippingProgramType=None, orderType=None) -> list[dict[str, Any]]:
    start, end = _when(createdStartDate, "createdStartDate"), _when(createdEndDate, "createdEndDate", end_of_day=True)
    _range(start, end, "createdStartDate", "createdEndDate")
    oldest = tk.ctx.now() - timedelta(days=_ORDER_WINDOW_DAYS)
    if start is not None and start < oldest:
        raise validation_error(f"createdStartDate must lie within the last {_ORDER_WINDOW_DAYS} days.", field="createdStartDate", earliest=_iso(oldest))
    ship_from, ship_to = _when(fromExpectedShipDate, "fromExpectedShipDate"), _when(toExpectedShipDate, "toExpectedShipDate", end_of_day=True)
    _range(ship_from, ship_to, "fromExpectedShipDate", "toExpectedShipDate")
    changed_from, changed_to = _when(lastModifiedStartDate, "lastModifiedStartDate"), _when(lastModifiedEndDate, "lastModifiedEndDate", end_of_day=True)
    _range(changed_from, changed_to, "lastModifiedStartDate", "lastModifiedEndDate")
    rows = [row for row in _mine(tk, "orders") if _in_range(row.get("order_date"), start or oldest, end) and _in_range(row.get("updated_at"), changed_from, changed_to)]
    if customerOrderId not in (None, ""):
        rows = [row for row in rows if row.get("customer_order_id") == str(customerOrderId).strip()]
    if purchaseOrderId not in (None, ""):
        rows = [row for row in rows if row.get("purchase_order_id") == str(purchaseOrderId).strip()]
    if shipNodeType not in (None, ""):
        rows = [row for row in rows if row.get("ship_node_type") == _one_of(shipNodeType, ("SellerFulfilled", "WFSFulfilled", "3PLFulfilled"), "shipNodeType")]
    if orderType not in (None, ""):
        rows = [row for row in rows if row.get("order_type") == _one_of(orderType, ("REGULAR", "REPLACEMENT", "PREORDER"), "orderType")]
    if shippingProgramType not in (None, ""):
        program = _one_of(shippingProgramType, ("TWO_DAY", "ONE_DAY"), "shippingProgramType")
        rows = [row for row in rows if (_j(row.get("raw_json"), {}) or {}).get("shippingProgramType") == program]
    if ship_from is not None or ship_to is not None:
        rows = [row for row in rows if _in_range((tk.first("shipping_info", {"order_id": row["order_id"]}) or {}).get("estimated_ship_date"), ship_from, ship_to)]
    if sku not in (None, "") or status not in (None, ""):
        wanted_status = _one_of(status, ("Created", "Acknowledged", "Shipped", "Delivered", "Cancelled"), "status") if status not in (None, "") else None
        rows = [row for row in rows if any((sku in (None, "") or line.get("sku") == str(sku).strip()) and (wanted_status is None or _line_status(tk, line["order_line_id"]) == wanted_status) for line in _order_lines(tk, row))]
    rows.sort(key=lambda row: str(row["purchase_order_id"]))
    rows.sort(key=lambda row: _dt(row.get("order_date")) or datetime.min.replace(tzinfo=UTC), reverse=True)
    return rows


def all_orders(tk, sku=None, customerOrderId=None, purchaseOrderId=None, status=None, createdStartDate=None, createdEndDate=None, fromExpectedShipDate=None, toExpectedShipDate=None, lastModifiedStartDate=None, lastModifiedEndDate=None, limit=100, productInfo=False, shipNodeType=None, shippingProgramType=None, replacementInfo=False, orderType=None, incentiveInfo=False):
    rows = _order_search(tk, sku=sku, customerOrderId=customerOrderId, purchaseOrderId=purchaseOrderId, status=status, createdStartDate=createdStartDate, createdEndDate=createdEndDate, fromExpectedShipDate=fromExpectedShipDate, toExpectedShipDate=toExpectedShipDate, lastModifiedStartDate=lastModifiedStartDate, lastModifiedEndDate=lastModifiedEndDate, shipNodeType=shipNodeType, shippingProgramType=shippingProgramType, orderType=orderType)
    part, paging = _page(rows, limit, None, default=100, maximum=200)
    return {"orders": [_order_view(tk, row, product=bool(productInfo)) for row in part], "total_count": paging["total_count"], "limit": paging["limit"], "has_more": paging["has_more"], "note": f"Only orders created in the last {_ORDER_WINDOW_DAYS} days are listed."}


def all_released_orders(tk, createdStartDate=None, createdEndDate=None, limit=100, nextCursor=None, sku=None, customerOrderId=None, purchaseOrderId=None, fromExpectedShipDate=None, toExpectedShipDate=None, productInfo=False, shipNodeType=None, shippingProgramType=None, replacementInfo=False, orderType=None, incentiveInfo=False):
    rows = _order_search(tk, sku=sku, customerOrderId=customerOrderId, purchaseOrderId=purchaseOrderId, status="Created", createdStartDate=createdStartDate, createdEndDate=createdEndDate, fromExpectedShipDate=fromExpectedShipDate, toExpectedShipDate=toExpectedShipDate, shipNodeType=shipNodeType, shippingProgramType=shippingProgramType, orderType=orderType)
    part, paging = _cursor_page(rows, limit, nextCursor, default=100, maximum=200)
    return {"orders": [_order_view(tk, row, product=bool(productInfo)) for row in part], **paging}


def an_order(tk, purchaseOrderId, productInfo=None, replacementInfo=None, incentiveInfo=None):
    return {"order": _order_view(tk, _order(tk, purchaseOrderId), product=str(productInfo).lower() == "true")}


def _add_status(tk, line: dict[str, Any], status: str, *, tracking: dict[str, Any] | None = None, reason: str | None = None) -> None:
    stamp = tk.now("order_line_statuses", "created_at")
    tk.insert("order_line_statuses", {"order_line_id": line["order_line_id"], "status": status, "status_amount": line.get("quantity_amount"), "status_unit": line.get("quantity_unit") or "EACH", "tracking_info": tracking, "cancellation_reason": reason, "created_at": stamp})
    tk.update("order_lines", line["order_line_id"], {"status_date": _iso(tk.ctx.now())})


def _touch_order(tk, order: dict[str, Any]) -> None:
    tk.update("orders", order["order_id"], {"updated_at": tk.now("orders", "updated_at")})


def _asked_lines(tk, order: dict[str, Any], entries: Any, field: str) -> list[tuple[dict[str, Any], dict[str, Any], str]]:
    """The order lines a request names, each with its entry and current status; every line once."""
    lines = {str(line["line_number"]): line for line in _order_lines(tk, order)}
    found = []
    for index, entry in enumerate(_items(entries, field)):
        entry = _obj(entry, f"{field}[{index}]")
        number = _text(entry.get("lineNumber"), f"{field}[{index}].lineNumber")
        if number not in lines:
            raise not_found(f"line of purchase order {order['purchase_order_id']}", number)
        if any(number == str(line["line_number"]) for line, _entry, _status in found):
            raise validation_error(f"{field} names line {number} twice.", field=f"{field}[{index}].lineNumber")
        found.append((lines[number], entry, _line_status(tk, lines[number]["order_line_id"]) or "Created"))
    return found


def _one_status(entry: dict[str, Any], line: dict[str, Any], wanted: str, field: str) -> dict[str, Any]:
    statuses = _items(_obj(entry.get("orderLineStatuses"), f"{field}.orderLineStatuses").get("orderLineStatus"), f"{field}.orderLineStatuses.orderLineStatus")
    if len(statuses) != 1:
        raise validation_error(f"{field}: give exactly one orderLineStatus per line.", field=f"{field}.orderLineStatuses.orderLineStatus")
    status = _obj(statuses[0], f"{field}.orderLineStatuses.orderLineStatus[0]")
    _one_of(status.get("status"), (wanted,), f"{field}.status")
    quantity = _obj(status.get("statusQuantity"), f"{field}.statusQuantity")
    _one_of(quantity.get("unitOfMeasurement"), ("EACH", "EA"), f"{field}.statusQuantity.unitOfMeasurement")
    amount = _whole(quantity.get("amount"), f"{field}.statusQuantity.amount", minimum=1)
    if amount != int(line.get("quantity_amount") or 0):
        raise validation_error(f"Line {line['line_number']} has {line.get('quantity_amount')} unit(s); a line is {wanted.lower()} as a whole, so statusQuantity.amount must be {line.get('quantity_amount')}.", field=f"{field}.statusQuantity.amount", line_quantity=line.get("quantity_amount"))
    return status


def acknowledge_orders(tk, purchaseOrderId):
    order = _order(tk, purchaseOrderId)
    lines = [(line, _line_status(tk, line["order_line_id"]) or "Created") for line in _order_lines(tk, order)]
    if lines and all(status == "Cancelled" for _line, status in lines):
        raise invalid_transition(f"Every line of purchase order {order['purchase_order_id']} is cancelled; there is nothing to acknowledge.", status="Cancelled")
    moved = []
    for line, status in lines:
        if status == "Created":
            _add_status(tk, line, "Acknowledged")
            moved.append(str(line["line_number"]))
    if moved:
        _touch_order(tk, order)
    result = {"order": _order_view(tk, tk.require("orders", order["order_id"])), "acknowledged_lines": moved}
    if not moved:
        result["note"] = "No line was waiting to be acknowledged: the order had already been acknowledged, so nothing changed."
    return result


def cancel_order_lines(tk, purchaseOrderId, orderCancellation):
    order = _order(tk, purchaseOrderId)
    entries = _obj(_obj(orderCancellation, "orderCancellation").get("orderLines"), "orderCancellation.orderLines").get("orderLine")
    plan = []
    for line, entry, status in _asked_lines(tk, order, entries, "orderCancellation.orderLines.orderLine"):
        if status not in ("Created", "Acknowledged"):
            raise invalid_transition(f"Line {line['line_number']} is {status}; only a line that is Created or Acknowledged can be cancelled.", status=status, line_number=line["line_number"])
        detail = _one_status(entry, line, "Cancelled", f"line {line['line_number']}")
        reason = _one_of(detail.get("cancellationReason"), ("CUSTOMER_REQUESTED_SELLER_TO_CANCEL", "SELLER_CANCEL_PRICING_ERROR", "SELLER_CANCEL_OUT_OF_STOCK", "SELLER_CANCEL_FRAUD_STOP_SHIPMENT", "SELLER_CANCEL_ADDRESS_NOT_SERVICEABLE"), "cancellationReason")
        plan.append((line, reason))
    for line, reason in plan:
        _add_status(tk, line, "Cancelled", reason=reason)
    _touch_order(tk, order)
    return {"order": _order_view(tk, tk.require("orders", order["order_id"])), "cancelled_lines": [str(line["line_number"]) for line, _reason in plan]}


def ship_order_lines(tk, purchaseOrderId, orderShipment):
    order = _order(tk, purchaseOrderId)
    shipment = _obj(orderShipment, "orderShipment")
    entries = _obj(shipment.get("orderLines"), "orderShipment.orderLines").get("orderLine")
    now = tk.ctx.now()
    plan = []
    for line, entry, status in _asked_lines(tk, order, entries, "orderShipment.orderLines.orderLine"):
        where = f"line {line['line_number']}"
        if status not in ("Created", "Acknowledged", "Shipped"):
            raise invalid_transition(f"Line {line['line_number']} is {status}; it can no longer be shipped.", status=status, line_number=line["line_number"])
        detail = _one_status(entry, line, "Shipped", where)
        info = _obj(detail.get("trackingInfo"), f"{where}.trackingInfo")
        shipped = _dt(info.get("shipDateTime")) if isinstance(info.get("shipDateTime"), (int, float)) and not isinstance(info.get("shipDateTime"), bool) else None
        if shipped is None:
            raise validation_error(f"{where}: trackingInfo.shipDateTime must be a time in epoch milliseconds.", field="trackingInfo.shipDateTime", value=info.get("shipDateTime"))
        ordered = _dt(order.get("order_date"))
        if shipped > now or (ordered is not None and shipped < ordered):
            raise validation_error(f"{where}: trackingInfo.shipDateTime must lie between the order date and now.", field="trackingInfo.shipDateTime", order_date=order.get("order_date"), now=_iso(now))
        carrier = _obj(info.get("carrierName"), f"{where}.trackingInfo.carrierName")
        named = [key for key in ("carrier", "otherCarrier") if carrier.get(key) not in (None, "")]
        if len(named) != 1:
            raise validation_error(f"{where}: give either carrierName.carrier or carrierName.otherCarrier.", field="trackingInfo.carrierName")
        url = info.get("trackingURL")
        if named[0] == "otherCarrier" and url in (None, ""):
            raise validation_error(f"{where}: trackingURL is required with carrierName.otherCarrier.", field="trackingInfo.trackingURL")
        tracking = {"shipDateTime": _iso(shipped), "carrierName": {named[0]: _text(carrier[named[0]], "carrierName")}, "methodCode": _one_of(info.get("methodCode"), ("Standard", "Express", "OneDay", "Freight", "WhiteGlove", "Value"), "trackingInfo.methodCode"), "trackingNumber": _text(info.get("trackingNumber"), "trackingInfo.trackingNumber", limit=100)}
        if url not in (None, ""):
            tracking["trackingURL"] = _text(url, "trackingInfo.trackingURL")
        plan.append((line, status, tracking, _millis(shipped), _text(entry.get("sellerOrderId"), f"{where}.sellerOrderId", limit=30)))
    shipped_lines, updated_lines = [], []
    for line, status, tracking, millis, seller_order in plan:
        stamp = tk.now("order_tracking", "created_at")
        values = {"tracking_number": tracking["trackingNumber"], "tracking_url": tracking.get("trackingURL"), "carrier_name": next(iter(tracking["carrierName"].values())), "method_code": tracking["methodCode"], "ship_date_time": millis, "updated_at": stamp}
        if status == "Shipped":
            last = [entry for entry in _line_history(tk, line["order_line_id"]) if entry["status"] == "Shipped"][-1]
            tk.db.execute('UPDATE "order_line_statuses" SET tracking_info = :info WHERE rowid = :rid', {"info": _dumps(tracking), "rid": last["rid"]})
            if tk.find("order_tracking", {"order_line_id": line["order_line_id"]}):
                _patch(tk, "order_tracking", {"order_line_id": line["order_line_id"]}, values)
            else:
                tk.insert("order_tracking", {"order_line_id": line["order_line_id"], "created_at": stamp, **values})
            tk.update("order_lines", line["order_line_id"], {"seller_order_id": seller_order})
            updated_lines.append(str(line["line_number"]))
        else:
            _add_status(tk, line, "Shipped", tracking=tracking)
            tk.insert("order_tracking", {"order_line_id": line["order_line_id"], "created_at": stamp, **values})
            tk.update("order_lines", line["order_line_id"], {"seller_order_id": seller_order})
            shipped_lines.append(str(line["line_number"]))
    _touch_order(tk, order)
    return {
        "order": _order_view(tk, tk.require("orders", order["order_id"])),
        "shipped_lines": shipped_lines,
        "tracking_updated_lines": updated_lines,
        "note": "The shipment and its tracking details are recorded; a line that was already shipped gets its tracking details replaced. No carrier is contacted and no payment is captured in this environment.",
    }


def _refunded(tk, line_id: str) -> dict[str, float]:
    """What has been refunded on an order line so far, per charge type (positive amounts)."""
    totals: dict[str, float] = {}
    for refund in tk.find("order_refunds", {"order_line_id": line_id}):
        for charge in (_j(refund.get("refund_charges"), {}) or {}).get("refundCharge") or []:
            detail = charge.get("charge") or {}
            totals[str(detail.get("chargeType"))] = totals.get(str(detail.get("chargeType")), 0.0) + abs(float(((detail.get("chargeAmount") or {}).get("amount")) or 0))
    return totals


def refund_order_lines(tk, purchaseOrderId, orderRefund):
    order = _order(tk, purchaseOrderId)
    refund = _obj(orderRefund, "orderRefund")
    if _text(refund.get("purchaseOrderId"), "orderRefund.purchaseOrderId") != order["purchase_order_id"]:
        raise validation_error("orderRefund.purchaseOrderId must be the purchase order named in purchaseOrderId.", field="orderRefund.purchaseOrderId")
    entries = _obj(refund.get("orderLines"), "orderRefund.orderLines").get("orderLine")
    plan = []
    for line, entry, status in _asked_lines(tk, order, entries, "orderRefund.orderLines.orderLine"):
        where = f"line {line['line_number']}"
        if status not in ("Shipped", "Delivered"):
            raise invalid_transition(f"Line {line['line_number']} is {status}; only a line that has been shipped can be refunded.", status=status, line_number=line["line_number"])
        charges = {row["charge_type"]: row for row in tk.find("order_line_charges", {"order_line_id": line["order_line_id"]})}
        already = _refunded(tk, line["order_line_id"])
        for index, item in enumerate(_items(_obj(entry.get("refunds"), f"{where}.refunds").get("refund"), f"{where}.refunds.refund")):
            item = _obj(item, f"{where}.refunds.refund[{index}]")
            kept = []
            for position, charge in enumerate(_items(_obj(item.get("refundCharges"), f"{where}.refundCharges").get("refundCharge"), f"{where}.refundCharges.refundCharge")):
                charge = _obj(charge, f"{where}.refundCharge[{position}]")
                detail = _obj(charge.get("charge"), f"{where}.refundCharge[{position}].charge")
                kind = _one_of(detail.get("chargeType"), ("PRODUCT", "SHIPPING"), "charge.chargeType")
                if kind not in charges:
                    raise validation_error(f"Line {line['line_number']} has no {kind} charge to refund.", field="charge.chargeType", line_number=line["line_number"])
                money = _obj(detail.get("chargeAmount"), "charge.chargeAmount")
                if str(money.get("currency") or "").upper() != str(charges[kind].get("charge_currency") or CURRENCY).upper():
                    raise validation_error(f"The {kind} charge of line {line['line_number']} is in {charges[kind].get('charge_currency')}.", field="charge.chargeAmount.currency")
                value = money.get("amount")
                if isinstance(value, bool) or not isinstance(value, (int, float)) or value == 0:
                    raise validation_error("charge.chargeAmount.amount must be a number other than 0.", field="charge.chargeAmount.amount", value=value)
                amount = _money(abs(float(value)))
                open_amount = _money(float(charges[kind].get("charge_amount") or 0) - already.get(kind, 0.0))
                if amount > open_amount:
                    raise validation_error(f"Line {line['line_number']}: {amount:.2f} asked for the {kind} charge, but only {open_amount:.2f} of it can still be refunded.", field="charge.chargeAmount.amount", refundable=open_amount)
                already[kind] = already.get(kind, 0.0) + amount
                kept.append({"refundReason": _text(charge.get("refundReason"), "refundReason", limit=100), "charge": {"chargeType": kind, "chargeName": _text(detail.get("chargeName"), "charge.chargeName", limit=100), "chargeAmount": {"currency": str(money.get("currency")).upper(), "amount": -amount}}})
            full = all(_money(float(row.get("charge_amount") or 0) - already.get(kind, 0.0)) == 0 for kind, row in charges.items())
            plan.append((line, _text(item.get("refundComments"), "refundComments", required=False, limit=1000), kept, full))
    created = []
    year = tk.ctx.now().strftime("%Y")
    for line, comments, kept, full in plan:
        refund_id = None
        for _ in range(1000):
            refund_id = f"REF-{tk.ctx.ids.next_int('order_refunds.refund_id'):03d}-{year}"
            if not tk.db.exists('SELECT 1 FROM "order_refunds" WHERE refund_id = :v', v=refund_id):
                break
        tk.insert("order_refunds", {"order_line_id": line["order_line_id"], "refund_id": refund_id, "refund_comments": comments, "is_full_refund": full, "refund_charges": {"refundCharge": kept}, "created_at": tk.now("order_refunds", "created_at")})
        created.append({"line_number": str(line["line_number"]), "refund_id": refund_id, "is_full_refund": full, "refunded_amount": _money(sum(-charge["charge"]["chargeAmount"]["amount"] for charge in kept))})
    _touch_order(tk, order)
    return {"order": _order_view(tk, tk.require("orders", order["order_id"])), "refunds": created, "note": "The refund is recorded against the order line (refunded amounts are stored as negative charge amounts). No money is moved in this environment."}


# ======================================================================================================
# Returns
# ======================================================================================================
_NO_REFUND_CATEGORIES = ("HAZMAT", "OTHER", "FREIGHT")


def _return_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "return_orders", row, "seller_id") or {}
    shown["return_order_lines"] = _outs(tk, "return_order_lines", tk.find("return_order_lines", {"return_order_id": row["return_order_id"]}, order="return_order_line_number"), "seller_id", "return_order_id")
    requests = []
    for request in tk.find("refund_requests", {"return_order_id": row["return_order_id"]}, order="requested_at, refund_id"):
        view = _out(tk, "refund_requests", request, "seller_id", "return_order_id") or {}
        view["refund_lines"] = _outs(tk, "refund_lines", tk.find("refund_lines", {"refund_id": request["refund_id"]}, order="refund_line_id"), "refund_id")
        requests.append(view)
    shown["refund_requests"] = requests
    return shown


def get_returns(tk, returnOrderId=None, customerOrderId=None, status=None, replacementInfo=None, returnType=None, returnCreationStartDate=None, returnCreationEndDate=None, returnLastModifiedStartDate=None, returnLastModifiedEndDate=None, limit=10):
    start, end = _when(returnCreationStartDate, "returnCreationStartDate"), _when(returnCreationEndDate, "returnCreationEndDate", end_of_day=True)
    _range(start, end, "returnCreationStartDate", "returnCreationEndDate")
    changed_from, changed_to = _when(returnLastModifiedStartDate, "returnLastModifiedStartDate"), _when(returnLastModifiedEndDate, "returnLastModifiedEndDate", end_of_day=True)
    _range(changed_from, changed_to, "returnLastModifiedStartDate", "returnLastModifiedEndDate")
    rows = [row for row in _mine(tk, "return_orders") if _in_range(row.get("return_order_date"), start, end) and _in_range(row.get("updated_at"), changed_from, changed_to)]
    if returnOrderId not in (None, ""):
        rows = [row for row in rows if row.get("return_order_id") == str(returnOrderId).strip()]
    if customerOrderId not in (None, ""):
        rows = [row for row in rows if row.get("customer_order_id") == str(customerOrderId).strip()]
    if returnType not in (None, ""):
        rows = [row for row in rows if row.get("return_type") == _one_of(returnType, ("PREORDER", "REPLACEMENT", "REFUND"), "returnType")]
    if status not in (None, ""):
        wanted = _one_of(status, ("INITIATED", "DELIVERED", "COMPLETED"), "status")
        rows = [row for row in rows if any(line.get("status") == wanted for line in tk.find("return_order_lines", {"return_order_id": row["return_order_id"]}))]
    rows.sort(key=lambda row: str(row["return_order_id"]))
    rows.sort(key=lambda row: _dt(row.get("return_order_date")) or datetime.min.replace(tzinfo=UTC), reverse=True)
    part, paging = _page(rows, limit, None, default=10, maximum=200)
    return {"return_orders": [_return_view(tk, row) for row in part], "total_count": paging["total_count"], "limit": paging["limit"], "has_more": paging["has_more"]}


def issue_refund(tk, returnOrderId, customerOrderId, refundLines):
    wanted = _text(returnOrderId, "returnOrderId")
    order = next(iter(_mine(tk, "return_orders", {"return_order_id": wanted})), None)
    if order is None:
        raise not_found("return order", wanted)
    if _text(customerOrderId, "customerOrderId") != order.get("customer_order_id"):
        raise validation_error(f"customerOrderId does not belong to return order {wanted}.", field="customerOrderId")
    lines = {int(line["return_order_line_number"]): line for line in tk.find("return_order_lines", {"return_order_id": wanted})}
    plan: list[tuple[dict[str, Any], float]] = []
    for index, entry in enumerate(_items(refundLines, "refundLines")):
        where = f"refundLines[{index}]"
        entry = _obj(entry, where)
        number = _whole(entry.get("returnOrderLineNumber"), f"{where}.returnOrderLineNumber", minimum=1)
        line = lines.get(number)
        if line is None:
            raise not_found(f"line of return order {wanted}", number)
        if any(line["line_id"] == other["line_id"] for other, _quantity_ in plan):
            raise validation_error(f"refundLines names line {number} twice.", field=f"{where}.returnOrderLineNumber")
        if line.get("is_return_for_exception") or str(line.get("exception_item_type") or "").upper() in _NO_REFUND_CATEGORIES:
            raise conflict(f"Line {number} is an exception category item ({line.get('exception_item_type') or 'exception'}); it cannot be refunded with this tool.", line_number=number, exception_item_type=line.get("exception_item_type"))
        requested = sum(float(row.get("quantity_value") or 0) for request in tk.find("refund_requests", {"return_order_id": wanted}) for row in tk.find("refund_lines", {"refund_id": request["refund_id"]}) if int(row.get("return_order_line_number") or 0) == number)
        open_quantity = float(line.get("quantity_value") or 0) - max(float(line.get("refunded_qty") or 0), requested)
        if open_quantity <= 0:
            raise conflict(f"Line {number} of return order {wanted} has already been refunded in full.", line_number=number, current_refund_status=line.get("current_refund_status"))
        quantity = open_quantity
        if entry.get("quantity") is not None:
            given = _obj(entry.get("quantity"), f"{where}.quantity")
            _text(given.get("unitOfMeasure"), f"{where}.quantity.unitOfMeasure")
            quantity = _amount(given.get("measurementValue"), f"{where}.quantity.measurementValue", positive=True)
            if quantity > open_quantity:
                raise validation_error(f"Line {number}: {quantity:g} unit(s) asked, but only {open_quantity:g} can still be refunded.", field=f"{where}.quantity.measurementValue", refundable=open_quantity)
        plan.append((line, quantity))
    now = _iso(tk.ctx.now())
    refund_id = _new_id(tk, "refund_requests", "refund_id", "refund-", width=3, start=101)
    tk.insert("refund_requests", {"refund_id": refund_id, "return_order_id": wanted, "customer_order_id": order.get("customer_order_id"), "seller_id": _sid(tk), "requested_at": now, "processed_at": now, "raw_json": {"returnOrderId": wanted, "customerOrderId": order.get("customer_order_id")}})
    amount = 0.0
    for line, quantity in plan:
        tk.insert("refund_lines", {"refund_line_id": _new_id(tk, "refund_lines", "refund_line_id", "refund-line-", width=3, start=101), "refund_id": refund_id, "return_order_line_number": int(line["return_order_line_number"]), "quantity_value": quantity, "quantity_unit": line.get("quantity_unit") or "EACH", "created_at": now})
        total = float(line.get("refunded_qty") or 0) + quantity
        complete = total >= float(line.get("quantity_value") or 0)
        changes = {"refunded_qty": total, "current_refund_status": "REFUND_COMPLETED" if complete else "REFUND_INITIATED", "status_time": now}
        if complete:
            changes["status"] = "COMPLETED"
        tk.update("return_order_lines", line["line_id"], changes)
        amount += float(line.get("unit_price_amount") or 0) * quantity
    tk.update("return_orders", order["return_order_id"], {"updated_at": now})
    return {
        "refund_id": refund_id,
        "refunded_amount": _money(amount),
        "currency": order.get("total_refund_currency") or CURRENCY,
        "return_order": _return_view(tk, tk.require("return_orders", order["return_order_id"])),
        "note": "The refund is recorded against the return order (refunded amount = unit price x quantity of the refunded lines). No money is moved in this environment.",
    }


# ======================================================================================================
# Prices: single price, bulk price feeds, pricing insights
# ======================================================================================================
def _set_price(tk, sku: Any, amount: Any, *, currency: Any = None, kind: str = "BASE", msrp: Any = None, offer_id: Any = None, replace_all: Any = None, effective: Any = None, expiration: Any = None) -> dict[str, Any]:
    """Set the selling price of one item and keep every stored copy of it in step.

    The item row carries the price. The same figure is copied to the seller's active BASE row in
    ``pricing``, to ``pricing_insight`` and ``price_incentive_item``, and the change is logged in
    ``price_update`` / ``price_update_entry``.
    """
    item = _item_by_sku(tk, sku)
    if str(item.get("lifecycle_status") or "").upper() == "RETIRED":
        raise conflict(f"Item {item['sku']} is retired; its price cannot be changed.", sku=item["sku"])
    price = _money(_amount(amount, "price", positive=True))
    money = str(currency or item.get("price_currency") or CURRENCY).upper()
    if money != str(item.get("price_currency") or CURRENCY).upper():
        raise validation_error(f"Item {item['sku']} is priced in {item.get('price_currency') or CURRENCY}.", field="currency", value=currency)
    list_price = _money(_amount(msrp, "msrp", positive=True)) if msrp is not None else None
    if list_price is not None and price > list_price:
        raise validation_error("The price must not be higher than the msrp.", field="price", msrp=list_price)
    start, end = _when(effective, "effectiveDate"), _when(expiration, "expirationDate")
    _range(start, end, "effectiveDate", "expirationDate")
    if start is not None and start > tk.ctx.now():
        raise validation_error("effectiveDate lies in the future: a price set here applies at once. Use the promotional price tools for a price that starts later.", field="effectiveDate", now=_iso(tk.ctx.now()))
    if end is not None and end <= tk.ctx.now():
        raise validation_error("expirationDate must be in the future.", field="expirationDate", now=_iso(tk.ctx.now()))
    changes: dict[str, Any] = {"price_amount": price}
    if list_price is not None:
        changes["msrp"] = list_price
    updated = tk.update("item", item["item_id"], changes)
    for row in _mine(tk, "pricing", {"sku": item["sku"], "price_type": "BASE"}):
        if row.get("is_active"):
            tk.update("pricing", row["pricing_id"], {"base_price": price})
    _patch(tk, "pricing_insight", {"seller_id": _sid(tk), "sku": item["sku"]}, {"current_price": price, "updated_at": tk.now("pricing_insight", "updated_at")})
    _set_raw(tk, "pricing_insight", {"seller_id": _sid(tk), "sku": item["sku"]}, {"currentPrice": price})
    _patch(tk, "price_incentive_item", {"seller_id": _sid(tk), "sku_id": item["sku"]}, {"current_price": price, "updated_at": tk.now("price_incentive_item", "updated_at")})
    stamp = tk.now("price_update", "created_at")
    entry = {"currentPriceType": kind, "currentPrice": {"currency": money, "amount": price}}
    log = tk.insert("price_update", {"seller_id": _sid(tk), "sku": item["sku"], "offer_id": offer_id, "replace_all": replace_all, "created_at": stamp, "updated_at": stamp, "raw_json": {"sku": item["sku"], "pricing": [entry]}})
    tk.insert("price_update_entry", {"price_update_id": log["id"], "current_price_type": kind, "current_price_amount": price, "current_price_currency": money, "created_at": stamp, "raw_json": entry, "effective_date": _plain(start) if start else None, "expiration_date": _plain(end) if end else None})
    return updated


def update_pricing_for_a_single_item(tk, sku, pricing, offerId=None, replaceAll=None):
    entries = _items(pricing, "pricing")
    if len(entries) != 1:
        raise validation_error("Give exactly one pricing entry: an item has one selling price.", field="pricing")
    entry = _obj(entries[0], "pricing[0]")
    kind = _one_of(entry.get("currentPriceType"), ("BASE", "REDUCED", "CLEARANCE"), "pricing[0].currentPriceType")
    current = _obj(entry.get("currentPrice"), "pricing[0].currentPrice")
    before = _item_by_sku(tk, sku)
    if kind != "BASE" and current.get("amount") is not None and float(before.get("price_amount") or 0) and _amount(current.get("amount"), "pricing[0].currentPrice.amount") >= float(before["price_amount"]):
        raise validation_error(f"A {kind} price must be lower than the current price ({float(before['price_amount']):.2f}).", field="pricing[0].currentPrice.amount", current_price=before.get("price_amount"))
    item = _set_price(tk, sku, current.get("amount"), currency=current.get("currency"), kind=kind, offer_id=_text(offerId, "offerId", required=False), replace_all=replaceAll if replaceAll in ("true", "false") else None, effective=entry.get("effectiveDate"), expiration=entry.get("expirationDate"))
    return {"sku": item["sku"], "previous_price": before.get("price_amount"), "price": {"amount": item.get("price_amount"), "currency": item.get("price_currency"), "current_price_type": kind}, "message": f"The price of {item['sku']} is now {float(item['price_amount']):.2f} {item.get('price_currency')}."}


def _price_feed(tk, feed_type: str, results: list[dict[str, Any]], header: dict[str, Any], raw: dict[str, Any]) -> dict[str, Any]:
    """Record a price feed: its status in ``feed`` and its lines in ``bulk_price_feed`` / ``bulk_price_item``."""
    feed = _new_feed(tk, feed_type, results)
    stamp = tk.now("bulk_price_feed", "created_at")
    failed = sum(1 for entry in results if entry.get("error"))
    record = tk.insert("bulk_price_feed", {"feed_id": feed["feed_id"], "seller_id": _sid(tk), "feed_type": feed_type, "process_mode": header.get("processMode") or "REPLACE", "mart": header.get("mart") or "WALMART_US", "selling_channel": header.get("sellingChannel"), "version": header.get("version"), "locale": header.get("locale") or "en", "feed_date": stamp, "feed_status": "PROCESSED", "items_received": len(results), "items_succeeded": len(results) - failed, "items_failed": failed, "created_at": stamp, "updated_at": stamp, "raw_json": raw})
    for entry in results:
        price = entry.get("price")
        tk.insert("bulk_price_item", {"feed_id_ref": record["id"], "sku": entry.get("sku") or "", "price_amount": price, "price_currency": CURRENCY if price is not None else None, "processing_status": "DATA_ERROR" if entry.get("error") else "SUCCESS", "created_at": stamp, "processed_at": stamp, "raw_json": {"sku": entry.get("sku"), "pricing": [{"currentPrice": {"currency": CURRENCY, "amount": price}, "currentPriceType": "BASE"}]} if price is not None else None, "msrp_amount": entry.get("msrp")})
    return feed


def update_bulk_prices_legacy(tk, feedType, file):
    kind = _one_of(feedType, ("price", "CPT_SELLER_ELIGIBILITY"), "feedType")
    payload = _file_payload(file)
    entries = _feed_entries(payload, "Price", "prices", "items")
    if len(entries) > 10000:
        raise limit_exceeded("A feed holds at most 10,000 items.", maximum=10000, value=len(entries))
    header = _pick(payload, "PriceHeader") if isinstance(payload, dict) else None
    results = []
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {}
        sku = str(_pick(entry, "sku") or "").strip()
        if kind == "CPT_SELLER_ELIGIBILITY":
            item, error = _try(lambda sku=sku: _item_by_sku(tk, sku))
            results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": item})
            continue
        pricing = _pick(entry, "pricing")
        first = pricing[0] if isinstance(pricing, list) and pricing and isinstance(pricing[0], dict) else {}
        current = _pick(first, "currentPrice") if isinstance(_pick(first, "currentPrice"), dict) else {}
        amount = _pick(current, "amount") if current else _pick(entry, "price")
        item, error = _try(lambda sku=sku, amount=amount, current=current, first=first: _set_price(tk, sku, amount, currency=_pick(current, "currency") if current else None, kind=str(_pick(first, "currentPriceType") or "BASE").upper()))
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": item, "price": item.get("price_amount")})
    feed = _price_feed(tk, kind, results, header if isinstance(header, dict) else {}, {"PriceHeader": header} if header else {"feedType": kind})
    result = _feed_result(tk, feed, results)
    if kind == "CPT_SELLER_ELIGIBILITY":
        result["note"] += " A CPT_SELLER_ELIGIBILITY feed is checked against your catalog and recorded, but the data keeps the CAP enrolment per seller only (see set_up_cap_sku_all_legacy), so nothing is stored per SKU."
    return result


def update_pricing_for_multiple_items_in_bulk_new(tk, feedType, MPItemFeedHeader=None, MPItem=None):
    if str(feedType or "").strip().upper() != "PRICE_AND_PROMOTION":
        raise validation_error("feedType must be 'PRICE_AND_PROMOTION'.", field="feedType", value=feedType)
    header = _obj(MPItemFeedHeader, "MPItemFeedHeader", required=False)
    entries = _items(MPItem, "MPItem", maximum=10000)
    results = []
    for entry in entries:
        detail = _pick(entry, "Promo&Discount") if isinstance(entry, dict) else None
        detail = detail if isinstance(detail, dict) else {}
        sku = str(detail.get("sku") or "").strip()
        item, error = _try(lambda sku=sku, detail=detail: _set_price(tk, sku, detail.get("price"), msrp=detail.get("msrp")))
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": item, "price": item.get("price_amount"), "msrp": item.get("msrp")})
    feed = _price_feed(tk, "PRICE_AND_PROMOTION", results, header, {"MPItemFeedHeader": header} if header else {"feedType": "PRICE_AND_PROMOTION"})
    return _feed_result(tk, feed, results)


def get_pricing_insights(tk, pageNumber, filter=None, searchCriteria=None, sort=None):
    number = _whole(pageNumber, "pageNumber")
    rows = _mine(tk, "pricing_insight", order="sku")
    published = {row["sku"]: row.get("published_status") for row in _mine(tk, "item")}
    for index, entry in enumerate(_items(filter, "filter", required=False)):
        where = f"filter[{index}]"
        entry = _obj(entry, where)
        name = _one_of(entry.get("name"), ("buyBoxWinRate", "priceCompetitiveness", "gmvL30D", "traffic", "itemPublishStatus", "isInDemand"), f"{where}.name")
        operator = _one_of(entry.get("operator"), ("BETWEEN", "IN"), f"{where}.operator")
        values = entry.get("value") if isinstance(entry.get("value"), list) else [entry.get("value")]
        if name == "traffic":
            raise validation_error("The pricing insights hold no traffic figures, so they cannot be filtered by traffic.", field=f"{where}.name")
        if name in ("buyBoxWinRate", "gmvL30D"):
            if operator != "BETWEEN" or len(values) != 2:
                raise validation_error(f"{where}: {name} is filtered with BETWEEN and two values.", field=where)
            low, high = sorted(_amount(value, f"{where}.value") for value in values)
            if name == "buyBoxWinRate" and high > 1:
                low, high = low / 100, high / 100
            column = "buy_box_win_rate" if name == "buyBoxWinRate" else "gmv_30"
            rows = [row for row in rows if row.get(column) is not None and low <= float(row[column]) <= high]
        elif operator != "IN":
            raise validation_error(f"{where}: {name} is filtered with IN.", field=f"{where}.operator")
        elif name == "itemPublishStatus":
            rows = [row for row in rows if str(published.get(row["sku"]) or "").upper() in {str(value).strip().upper() for value in values}]
        else:
            column = "price_competitive" if name == "priceCompetitiveness" else "in_demand"
            wanted = {str(value).strip().lower() in ("1", "true", "yes", "competitive") for value in values}
            rows = [row for row in rows if bool(row.get(column)) in wanted]
    criteria = _obj(searchCriteria, "searchCriteria", required=False)
    if criteria:
        _one_of(criteria.get("searchField") or "SKU", ("SKU",), "searchCriteria.searchField")
        wanted_skus = {_text(value, "searchCriteria.searchValue") for value in _items(criteria.get("searchValue"), "searchCriteria.searchValue")}
        rows = [row for row in rows if row["sku"] in wanted_skus]
    order = _obj(sort, "sort", required=False)
    if order.get("sortField"):
        field = _one_of(order.get("sortField"), ("PRICE_COMPETITIVE_SCORE", "GMVL30D", "PAGE_VIEWS", "BUY_BOX_WIN_RATE", "REFERENCE_PRICE", "IS_IN_DEMAND", "TRAFFIC"), "sort.sortField")
        if field in ("PAGE_VIEWS", "TRAFFIC"):
            raise validation_error("The pricing insights hold no traffic figures, so they cannot be sorted by them.", field="sort.sortField")
        column = {"PRICE_COMPETITIVE_SCORE": "price_competitive", "GMVL30D": "gmv_30", "BUY_BOX_WIN_RATE": "buy_box_win_rate", "REFERENCE_PRICE": "comparison_price", "IS_IN_DEMAND": "in_demand"}[field]
        rows = _sorted(rows, column, _one_of(order.get("sortOrder") or "DESC", ("ASC", "DESC"), "sort.sortOrder"))
    size = 25
    part = rows[number * size : (number + 1) * size]
    shown = []
    for row in part:
        view = _out(tk, "pricing_insight", row, "seller_id") or {}
        view["item_publish_status"] = published.get(row["sku"])
        shown.append(view)
    return {"insights": shown, "total_count": len(rows), "page_number": number, "page_size": size, "has_more": (number + 1) * size < len(rows)}


# ------------------------------------------------------------------------ incentives and CAP
def retrieve_price_incentives_data(tk, incentiveStatus, limit=25, offset=0, sortBy=None, sortOrder=None, incentiveType=None):
    status = _one_of(incentiveStatus, ("ELIGIBLE", "ENROLLED"), "incentiveStatus")
    rows = [row for row in _mine(tk, "price_incentive_item") if row.get("incentive_status") == status]
    if incentiveType not in (None, ""):
        rows = [row for row in rows if row.get("incentive_type") == _one_of(incentiveType, ("REDUCED_REFERRAL", "WALMART_FUNDED"), "incentiveType")]
    column = {"ITEM_ID": "item_id", "PRODUCT_NAME": "product_name", "CURRENT_PRICE": "current_price", "EXPIRATION_DATE": "expiration_date", "ENROLLMENT_DATE": "enrollment_date"}[_one_of(sortBy or "ITEM_ID", ("ITEM_ID", "PRODUCT_NAME", "CURRENT_PRICE", "EXPIRATION_DATE", "ENROLLMENT_DATE"), "sortBy")]
    rows = _sorted(rows, column, _one_of(sortOrder or "ASC", ("ASC", "DESC"), "sortOrder"))
    part, paging = _page(rows, limit, offset, default=25, maximum=200)
    return {"incentives": _outs(tk, "price_incentive_item", part, "seller_id"), **paging}


def _enrol(tk, sku: Any, kind: str, value: str, feed_id: str) -> dict[str, Any]:
    """Record the enrolment choice of one SKU for an incentive type (one row per SKU and type)."""
    item = _item_by_sku(tk, sku)
    stamp = tk.now("incentives_enrollment", "updated_at")
    offer = next(iter(_mine(tk, "price_incentive_item", {"sku_id": item["sku"], "incentive_type": kind})), None)
    if kind == "REDUCED_REFERRAL":
        if offer is None:
            raise conflict(f"SKU {item['sku']} has no Reduced Referral Fee incentive to enrol in.", sku=item["sku"])
        values = {"enrollment_status": value, "referral_fee_incentive_enrollment": value, "incentive_id": offer.get("incentive_id"), "target_price": offer.get("target_price"), "base_referral_fee": offer.get("base_referral_fee"), "reduced_referral_fee": offer.get("reduced_referral_fee"), "raw_json": {"referralFeeIncentiveEnrollment": value, "incentiveType": "Reduced Referral Fee"}}
    else:
        values = {"enrollment_status": value, "walmart_funded_incentives_enrollment": value, "raw_json": {"walmartFundedIncentivesEnrollment": value}}
    values.update({"feed_id": feed_id, "enrollment_type": "MANUAL", "enrollment_date": stamp, "updated_at": stamp})
    key = {"seller_id": _sid(tk), "sku": item["sku"], "incentive_type": kind}
    if tk.find("incentives_enrollment", key):
        _patch(tk, "incentives_enrollment", key, values)
    else:
        tk.insert("incentives_enrollment", {**key, "created_at": stamp, **values})
    if offer is not None:
        enrolled = value in ("Y", "Opt-in")
        _patch(tk, "price_incentive_item", {"seller_id": _sid(tk), "sku_id": item["sku"], "incentive_type": kind}, {"incentive_status": "ENROLLED" if enrolled else "ELIGIBLE", "enrollment_type": "MANUAL", "enrollment_date": _millis(tk.ctx.now()), "updated_at": tk.now("price_incentive_item", "updated_at")})
        _set_raw(tk, "price_incentive_item", {"seller_id": _sid(tk), "sku_id": item["sku"], "incentive_type": kind}, {"incentiveStatus": "ENROLLED" if enrolled else "ELIGIBLE"})
    return item


def _enrolment_feed(tk, feed_type: Any, wanted_type: str, actions: Any, kind: str, program: str, key: str, allowed: tuple[str, ...]) -> dict[str, Any]:
    if str(feed_type or "").strip().upper() != wanted_type:
        raise validation_error(f"feedType must be '{wanted_type}'.", field="feedType", value=feed_type)
    entries = _items(actions, "ProgramAction", maximum=10000)
    feed_id = _hex_id(tk, "feed", "feed_id", 32) + "@AQYBAQA"
    results = []
    seen: set[str] = set()
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {}
        sku = str((entry.get("ItemIdentifiers") or {}).get("sku") or "").strip() if isinstance(entry.get("ItemIdentifiers"), dict) else ""
        choice = ((entry.get("Programs") or {}).get(program) or {}).get(key) if isinstance(entry.get("Programs"), dict) and isinstance((entry.get("Programs") or {}).get(program), dict) else None

        def apply(sku=sku, choice=choice):
            if sku in seen:
                raise validation_error("The SKU appears more than once in the feed.", field="sku")
            return _enrol(tk, sku, kind, _one_of(choice, allowed, key), feed_id)

        item, error = _try(apply)
        seen.add(sku)
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": item, "choice": choice})
    feed = _new_feed(tk, wanted_type, results, feed_id=feed_id)
    return _feed_result(tk, feed, results)


def update_reduced_referral_fee_incentives_enrollment(tk, feedType, ProgramAction, ProgramActionFeedHeader=None):
    return _enrolment_feed(tk, feedType, "INCENTIVE_ENROLLMENT", ProgramAction, "REDUCED_REFERRAL", "IncentivesEnrollment", "referralFeeIncentiveEnrollment", ("Y", "N"))


def update_walmart_funded_incentives_enrollment_for_specific_items(tk, feedType, ProgramAction, ProgramActionFeedHeader=None):
    return _enrolment_feed(tk, feedType, "WALMART_FUNDED_INCENTIVES_ENROLLMENT", ProgramAction, "WALMART_FUNDED", "WalmartFundedIncentivesEnrollment", "walmartFundedIncentivesEnrollment", ("Opt-in", "Opt-out"))


def update_walmart_funded_incentives_enrollment_for_all_items(tk, autoEnrollEnabled=True):
    wanted = True if autoEnrollEnabled is None else _flag(autoEnrollEnabled, "autoEnrollEnabled")
    now = tk.ctx.now()
    row = next(iter(_mine(tk, "walmart_funded_incentives_preference")), None)
    stamp = tk.now("walmart_funded_incentives_preference", "updated_at")
    if row is None:
        tk.insert("walmart_funded_incentives_preference", {"seller_id": _sid(tk), "auto_enroll_enabled": wanted, "is_disabled": True, "disabled_until": _plain(now + timedelta(hours=4)), "created_at": stamp, "updated_at": stamp, "raw_json": {"autoEnrollEnabled": wanted, "isDisabled": True}})
        changed = True
    else:
        locked = _dt(row.get("disabled_until"))
        if bool(row.get("auto_enroll_enabled")) == wanted:
            changed = False
        elif locked is not None and locked > now:
            raise conflict(f"The preference was changed less than 4 hours ago and is locked until {_iso(locked)}.", disabled_until=_iso(locked))
        else:
            _patch(tk, "walmart_funded_incentives_preference", {"seller_id": _sid(tk)}, {"auto_enroll_enabled": wanted, "is_disabled": True, "disabled_until": _plain(now + timedelta(hours=4)), "updated_at": stamp})
            _set_raw(tk, "walmart_funded_incentives_preference", {"seller_id": _sid(tk)}, {"autoEnrollEnabled": wanted, "isDisabled": True})
            changed = True
    current = _mine(tk, "walmart_funded_incentives_preference")[0]
    return {"preference": _out(tk, "walmart_funded_incentives_preference", current, "seller_id"), "changed": changed, "note": "A change locks the preference for 4 hours." if changed else "The preference already had this value; nothing changed."}


def set_up_cap_sku_all_legacy(tk, subsidyEnrolled=None, subsidyPreference=None):
    if subsidyEnrolled is None and subsidyPreference is None:
        raise validation_error("Give subsidyEnrolled and/or subsidyPreference.", field="subsidyEnrolled")
    row = next(iter(_mine(tk, "cap_program")), None)
    enrolled = _flag(subsidyEnrolled, "subsidyEnrolled") if subsidyEnrolled is not None else bool((row or {}).get("subsidy_enrolled"))
    preference = _flag(subsidyPreference, "subsidyPreference") if subsidyPreference is not None else (enrolled if subsidyEnrolled is not None else bool((row or {}).get("subsidy_preference")))
    stamp = tk.now("cap_program", "updated_at")
    if row is None:
        tk.insert("cap_program", {"seller_id": _sid(tk), "mart_id": "WALMART_US", "subsidy_enrolled": enrolled, "subsidy_preference": preference, "created_at": stamp, "updated_at": stamp, "raw_json": {"subsidyEnrolled": enrolled, "subsidyPreference": preference}})
    else:
        _patch(tk, "cap_program", {"seller_id": _sid(tk)}, {"subsidy_enrolled": enrolled, "subsidy_preference": preference, "updated_at": stamp})
        _set_raw(tk, "cap_program", {"seller_id": _sid(tk)}, {"subsidyEnrolled": enrolled, "subsidyPreference": preference})
    return {"cap_program": _out(tk, "cap_program", _mine(tk, "cap_program")[0], "seller_id"), "message": "You are enrolled in the CAP program: all eligible SKUs are opted in." if enrolled else "You are not enrolled in the CAP program."}


# ======================================================================================================
# Repricer strategies
# ======================================================================================================
def _strategy_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "repricer_strategy", row, "seller_id", "id") or {}
    shown["strategies"] = _outs(tk, "repricer_strategy_rule", tk.find("repricer_strategy_rule", {"strategy_id": row["id"]}, order="rowid"), "strategy_id")
    assigned = tk.find("repricer_item_assignment", {"strategy_id": row["id"]}, order="sku")
    shown["assigned_count"] = len(assigned)
    shown["assigned_items"] = [{"sku": entry["sku"], "minimum_seller_allowed_price": entry.get("minimum_seller_allowed_price"), "maximum_seller_allowed_price": entry.get("maximum_seller_allowed_price")} for entry in assigned]
    return shown


def _own_strategy(tk, collection_id: Any) -> dict[str, Any]:
    wanted = _text(collection_id, "strategyCollectionId")
    row = next(iter(_mine(tk, "repricer_strategy", {"strategy_collection_id": wanted})), None)
    if row is None:
        raise not_found("repricer strategy", wanted)
    return row


def _strategy_rules(value: Any, *, required: bool) -> list[dict[str, Any]]:
    rules = []
    for index, entry in enumerate(_items(value, "strategies", required=required, maximum=3)):
        where = f"strategies[{index}]"
        entry = _obj(entry, where)
        kind = _one_of(entry.get("strategyType"), ("Buy Box Price", "External Price", "Competitive Price"), f"{where}.strategyType")
        if any(kind == rule["strategy_type"] for rule in rules):
            raise validation_error(f"strategies names the strategy type {kind!r} twice.", field=f"{where}.strategyType")
        adjustment = _one_of(entry.get("adjustmentType"), ("UNIT", "PERCENTAGE"), f"{where}.adjustmentType")
        number = entry.get("adjustmentValue")
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            raise validation_error(f"{where}.adjustmentValue must be a number.", field=f"{where}.adjustmentValue", value=number)
        if adjustment == "PERCENTAGE" and not -100 < float(number) < 100:
            raise validation_error(f"{where}.adjustmentValue must be between -100 and 100 percent.", field=f"{where}.adjustmentValue", value=number)
        rules.append({"strategy_type": kind, "adjustment_type": adjustment, "adjustment_value": float(number)})
    return rules


def _write_rules(tk, strategy_id: Any, rules: list[dict[str, Any]]) -> None:
    tk.delete("repricer_strategy_rule", {"strategy_id": strategy_id})
    stamp = tk.now("repricer_strategy_rule", "created_at")
    for rule in rules:
        tk.insert("repricer_strategy_rule", {"strategy_id": strategy_id, "created_at": stamp, "raw_json": {"strategyType": rule["strategy_type"], "adjustmentType": rule["adjustment_type"], "adjustmentValue": rule["adjustment_value"]}, **rule})


def _strategy_name(tk, value: Any, *, skip: Any = None) -> str:
    name = _text(value, "repricerStrategy", limit=100)
    twin = next((row for row in _mine(tk, "repricer_strategy") if row["id"] != skip and str(row.get("repricer_strategy_name") or "").lower() == name.lower()), None)
    if twin is not None:
        raise conflict(f"You already have a repricer strategy named {name!r}.", strategy_collection_id=twin.get("strategy_collection_id"))
    return name


def retrieve_repricer_strategy_details(tk):
    rows = _mine(tk, "repricer_strategy", order="id")
    return {"total_elements": len(rows), "strategy_collections": [_strategy_view(tk, row) for row in rows]}


def create_repricer_strategy(tk, repricerStrategy, enabled, enableRepricerForPromotion=None, restoreSellerPriceWithoutTarget=None, enableBuyboxMeetExternal=None, compareWith3pOfferOnly=None, strategies=None):
    name = _strategy_name(tk, repricerStrategy)
    active = _flag(enabled, "enabled")
    if active is None:
        raise validation_error("enabled is required.", field="enabled")
    rules = _strategy_rules(strategies, required=True)
    flags = {"enable_repricer_for_promotion": bool(_flag(enableRepricerForPromotion, "enableRepricerForPromotion")), "restore_seller_price_without_target": bool(_flag(restoreSellerPriceWithoutTarget, "restoreSellerPriceWithoutTarget")), "enable_buybox_meet_external": bool(_flag(enableBuyboxMeetExternal, "enableBuyboxMeetExternal")), "compare_with_3p_offer_only": bool(_flag(compareWith3pOfferOnly, "compareWith3pOfferOnly"))}
    stamp = tk.now("repricer_strategy", "created_at")
    row = tk.insert("repricer_strategy", {"strategy_collection_id": _uuid(tk, "repricer_strategy", "strategy_collection_id"), "seller_id": _sid(tk), "repricer_strategy_name": name, "enabled": active, "assigned_count": 0, "created_at": stamp, "updated_at": stamp, "raw_json": {"repricerStrategy": name, "enabled": active, "enableRepricerForPromotion": flags["enable_repricer_for_promotion"]}, **flags})
    _write_rules(tk, row["id"], rules)
    return {"strategy": _strategy_view(tk, row)}


def update_repricer_strategy(tk, strategyCollectionId, repricerStrategy, enabled, enableRepricerForPromotion=None, restoreSellerPriceWithoutTarget=None, enableBuyboxMeetExternal=None, compareWith3pOfferOnly=None, strategies=None):
    current = _own_strategy(tk, strategyCollectionId)
    name = _strategy_name(tk, repricerStrategy, skip=current["id"])
    active = _flag(enabled, "enabled")
    if active is None:
        raise validation_error("enabled is required.", field="enabled")
    changes: dict[str, Any] = {"repricer_strategy_name": name, "enabled": active}
    for column, value, field in (("enable_repricer_for_promotion", enableRepricerForPromotion, "enableRepricerForPromotion"), ("restore_seller_price_without_target", restoreSellerPriceWithoutTarget, "restoreSellerPriceWithoutTarget"), ("enable_buybox_meet_external", enableBuyboxMeetExternal, "enableBuyboxMeetExternal"), ("compare_with_3p_offer_only", compareWith3pOfferOnly, "compareWith3pOfferOnly")):
        if value is not None:
            changes[column] = _flag(value, field)
    rules = _strategy_rules(strategies, required=False)
    updated = tk.update("repricer_strategy", current["id"], changes)
    _set_raw(tk, "repricer_strategy", {"id": current["id"]}, {"repricerStrategy": name, "enabled": active, "enableRepricerForPromotion": bool(updated.get("enable_repricer_for_promotion"))})
    if rules:
        _write_rules(tk, current["id"], rules)
    return {"strategy": _strategy_view(tk, tk.require("repricer_strategy", current["id"]))}


def delete_repricer_strategy(tk, strategyCollectionId):
    current = _own_strategy(tk, strategyCollectionId)
    assigned = tk.find("repricer_item_assignment", {"strategy_id": current["id"]}, order="sku")
    if assigned:
        raise conflict(f"Repricer strategy {current.get('repricer_strategy_name')!r} still has {len(assigned)} item(s) assigned; unassign them first.", assigned_skus=[row["sku"] for row in assigned])
    tk.delete("repricer_strategy_rule", {"strategy_id": current["id"]})
    tk.delete("repricer_strategy", {"id": current["id"]})
    return {"strategy_collection_id": current.get("strategy_collection_id"), "deleted": True, "message": f"Repricer strategy {current.get('repricer_strategy_name')!r} was deleted."}


def _count_assigned(tk, strategy_ids: set[Any]) -> None:
    for strategy_id in strategy_ids:
        tk.update("repricer_strategy", strategy_id, {"assigned_count": len(tk.find("repricer_item_assignment", {"strategy_id": strategy_id}))})


def assign_unassign_items_to_from_repricer_strategy(tk, ItemFeedHeader=None, Item=None):
    _obj(ItemFeedHeader, "ItemFeedHeader", required=False)
    entries = _items(Item, "Item", maximum=10000)
    strategies = {str(row.get("repricer_strategy_name") or "").lower(): row for row in _mine(tk, "repricer_strategy")}
    feed_id = _hex_id(tk, "feed", "feed_id", 32) + "@AQYBAQA"
    touched: set[Any] = set()
    seen: set[str] = set()
    results = []
    for entry in entries:
        detail = entry.get("Strategy") if isinstance(entry, dict) and isinstance(entry.get("Strategy"), dict) else {}
        sku = str(detail.get("sku") or "").strip()

        def apply(detail=detail, sku=sku):
            item = _item_by_sku(tk, sku)
            if sku in seen:
                raise validation_error("The SKU appears more than once in the feed.", field="sku")
            current = next(iter(_mine(tk, "repricer_item_assignment", {"sku": item["sku"]})), None)
            name = str(detail.get("repricerStrategy") or "").strip()
            stamp = tk.now("repricer_item_assignment", "updated_at")
            if not name:
                if current is None:
                    raise conflict(f"SKU {item['sku']} is not assigned to a repricer strategy.", sku=item["sku"])
                tk.delete("repricer_item_assignment", {"seller_id": _sid(tk), "sku": item["sku"]})
                touched.add(current["strategy_id"])
                return item, "UNASSIGNED"
            strategy = strategies.get(name.lower())
            if strategy is None:
                raise not_found("repricer strategy (name)", name)
            low = _amount(detail.get("minimumSellerAllowedPrice"), "minimumSellerAllowedPrice", positive=True)
            high = _amount(detail.get("maximumSellerAllowedPrice"), "maximumSellerAllowedPrice", positive=True)
            if low > high:
                raise validation_error("minimumSellerAllowedPrice must not be higher than maximumSellerAllowedPrice.", field="minimumSellerAllowedPrice")
            values = {"strategy_id": strategy["id"], "minimum_seller_allowed_price": _money(low), "maximum_seller_allowed_price": _money(high), "feed_id": feed_id, "updated_at": stamp, "raw_json": {"sku": item["sku"], "minimumSellerAllowedPrice": _money(low), "maximumSellerAllowedPrice": _money(high)}}
            if current is None:
                tk.insert("repricer_item_assignment", {"seller_id": _sid(tk), "sku": item["sku"], "created_at": stamp, **values})
            else:
                _patch(tk, "repricer_item_assignment", {"seller_id": _sid(tk), "sku": item["sku"]}, values)
                touched.add(current["strategy_id"])
            touched.add(strategy["id"])
            return item, "ASSIGNED"

        done, error = _try(apply)
        seen.add(sku)
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": done[0], "action": done[1]})
    _count_assigned(tk, touched)
    feed = _new_feed(tk, "REPRICER", results, feed_id=feed_id)
    return _feed_result(tk, feed, results, actions=[{"sku": entry["sku"], "action": entry["action"]} for entry in results if not entry.get("error")])


# ======================================================================================================
# Promotional prices
# ======================================================================================================
_MAX_PROMOTIONS = 10


def _promotions(tk, sku: str) -> list[dict[str, Any]]:
    return _mine(tk, "promotional_price_lookup", {"sku": sku}, order="effective_date, promo_id")


def _promotion_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "promotional_price_lookup", row, "seller_id") or {}


def _promotion_raw(row: dict[str, Any]) -> dict[str, Any]:
    pricing: dict[str, Any] = {"currentPrice": {"value": {"currency": row["current_price_currency"], "amount": row["current_price_amount"]}}, "currentPriceType": row["current_price_type"], "comparisonPrice": {"value": {"currency": row["comparison_price_currency"], "amount": row["comparison_price_amount"]}}, "comparisonPriceType": row["comparison_price_type"], "savingsAmount": row["savings_amount"], "savingsPercent": row["savings_percent"], "promoId": row["promo_id"]}
    return {"itemIdentifier": {"sku": row["sku"], "offerId": row.get("offer_id")}, "pricingList": {"replaceAll": False, "pricing": [pricing]}}


def _put_promotion(tk, item: dict[str, Any], *, price: Any, kind: Any, start: Any, end: Any, promo_id: Any = None, comparison: Any = None, display: Any = None, offer_id: Any = None, mode: str = "UPSERT") -> dict[str, Any]:
    """Create a promotional price of a SKU, or change the one with the given promo id."""
    kind = _one_of(str(kind or "").upper(), ("REDUCED", "CLEARANCE"), "currentPriceType")
    amount = _money(_amount(price, "promotion price", positive=True))
    base = _money(_amount(comparison, "comparisonPrice.amount", positive=True)) if comparison is not None else _money(float(item.get("price_amount") or 0))
    if amount >= base:
        raise validation_error(f"The promotional price ({amount:.2f}) must be lower than the comparison price ({base:.2f}).", field="currentPrice.amount", comparison_price=base)
    first, last = _when(start, "effectiveDate"), _when(end, "expirationDate")
    if first is None or last is None:
        raise validation_error("A promotional price needs a start (effectiveDate) and an end (expirationDate).", field="effectiveDate")
    if first >= last:
        raise validation_error("The promotion must end after it starts.", field="expirationDate")
    if last <= tk.ctx.now():
        raise validation_error("The promotion must end in the future.", field="expirationDate", now=_iso(tk.ctx.now()))
    current = _promotions(tk, item["sku"])
    wanted = _text(promo_id, "promoId", required=False, limit=100)
    existing = next((row for row in current if row.get("promo_id") == wanted), None) if wanted else None
    if existing is None and len(current) >= _MAX_PROMOTIONS:
        raise limit_exceeded(f"A SKU can have at most {_MAX_PROMOTIONS} promotional prices.", maximum=_MAX_PROMOTIONS, sku=item["sku"])
    stamp = tk.now("promotional_price_lookup", "updated_at")
    values = {
        "offer_id": offer_id if offer_id is not None else (existing or {}).get("offer_id"),
        "item_id": item["item_id"],
        "wpid": item.get("wpid"),
        "product_type": item.get("product_type"),
        "current_price_amount": amount,
        "current_price_currency": item.get("price_currency") or CURRENCY,
        "current_price_type": kind,
        "comparison_price_amount": base,
        "comparison_price_currency": item.get("price_currency") or CURRENCY,
        "comparison_price_type": "BASE",
        "savings_amount": _money(base - amount),
        "savings_percent": round((base - amount) / base * 100, 2),
        "effective_date": _plain(first),
        "expiration_date": _plain(last),
        "process_mode": mode,
        "is_clearance": kind == "CLEARANCE",
        "is_rollback": False,
        "is_reduced_price": kind == "REDUCED",
        "is_strikethrough": True,
        "updated_at": stamp,
    }
    key = {"seller_id": _sid(tk), "sku": item["sku"], "promo_id": wanted or _uuid(tk, "promotional_price_lookup", "promo_id")}
    values["raw_json"] = _promotion_raw({**key, **values})
    if existing is None:
        tk.insert("promotional_price_lookup", {**key, "created_at": stamp, **values})
    else:
        _patch(tk, "promotional_price_lookup", key, values)
    row = tk.first("promotional_price_lookup", key)
    row["_display"] = display
    return row


def _drop_promotion(tk, item: dict[str, Any], promo_id: Any) -> dict[str, Any]:
    wanted = _text(promo_id, "promoId")
    existing = next((row for row in _promotions(tk, item["sku"]) if row.get("promo_id") == wanted), None)
    if existing is None:
        raise not_found(f"promotional price of SKU {item['sku']} (promoId)", wanted)
    tk.delete("promotional_price_lookup", {"seller_id": _sid(tk), "sku": item["sku"], "promo_id": wanted})
    return existing


def promotional_prices(tk, sku):
    item = _item_by_sku(tk, sku)
    rows = _promotions(tk, item["sku"])
    now = tk.ctx.now()
    shown = []
    for row in rows:
        view = _promotion_view(tk, row)
        start, end = _dt(row.get("effective_date")), _dt(row.get("expiration_date"))
        view["state"] = "EXPIRED" if end is not None and end < now else "SCHEDULED" if start is not None and start > now else "ACTIVE"
        shown.append(view)
    return {"sku": item["sku"], "item_id": item["item_id"], "regular_price": {"amount": item.get("price_amount"), "currency": item.get("price_currency")}, "promotional_prices": shown, "total_count": len(shown)}


def update_a_promotional_price(tk, sku, pricing, promo=True, offerId=None, replaceAll=None):
    if promo is not None and _flag(promo, "promo") is False:
        raise validation_error("promo must be true for a promotional price; use update_pricing_for_a_single_item for the regular price.", field="promo")
    item = _item_by_sku(tk, sku)
    replace = str(replaceAll or "false").lower() == "true"
    entries = _items(pricing, "pricing", required=not replace)
    offer = _text(offerId, "offerId", required=False)
    removed = []
    if replace:
        for row in _promotions(tk, item["sku"]):
            removed.append(_drop_promotion(tk, item, row["promo_id"])["promo_id"])
    stamp = tk.now("promotional_price", "created_at")
    log = tk.insert("promotional_price", {"seller_id": _sid(tk), "sku": item["sku"], "offer_id": offer, "replace_all": "true" if replace else "false", "created_at": stamp, "updated_at": stamp, "raw_json": {"sku": item["sku"], "offerId": offer, "replaceAll": "true" if replace else "false"}})
    saved = []
    for index, entry in enumerate(entries):
        entry = _obj(entry, f"pricing[{index}]")
        mode = _one_of(entry.get("processMode") or "UPSERT", ("UPSERT", "DELETE"), f"pricing[{index}].processMode")
        current = _obj(entry.get("currentPrice"), f"pricing[{index}].currentPrice", required=mode == "UPSERT")
        comparison = _obj(entry.get("comparisonPrice"), f"pricing[{index}].comparisonPrice", required=False)
        for money in (current, comparison):
            if money.get("currency") and str(money["currency"]).upper() != str(item.get("price_currency") or CURRENCY).upper():
                raise validation_error(f"Item {item['sku']} is priced in {item.get('price_currency') or CURRENCY}.", field=f"pricing[{index}].currentPrice.currency")
        display = _one_of(entry["priceDisplayCodes"], ("CART", "CHECKOUT"), f"pricing[{index}].priceDisplayCodes") if entry.get("priceDisplayCodes") else None
        if mode == "DELETE":
            row = _drop_promotion(tk, item, entry.get("promoId"))
            removed.append(row["promo_id"])
        else:
            row = _put_promotion(tk, item, price=current.get("amount"), kind=entry.get("currentPriceType"), start=entry.get("effectiveDate"), end=entry.get("expirationDate"), promo_id=entry.get("promoId"), comparison=comparison.get("amount") if comparison else None, display=display, offer_id=offer)
            saved.append(row["promo_id"])
        tk.insert("promotional_price_entry", {"promotional_price_id": log["id"], "effective_date": row.get("effective_date"), "expiration_date": row.get("expiration_date"), "promo_id": row.get("promo_id"), "process_mode": mode, "current_price_type": row.get("current_price_type"), "current_price_amount": row.get("current_price_amount"), "current_price_currency": row.get("current_price_currency"), "comparison_price_type": row.get("comparison_price_type"), "comparison_price_amount": row.get("comparison_price_amount"), "comparison_price_currency": row.get("comparison_price_currency"), "price_display_codes": display, "created_at": stamp})
    return {"sku": item["sku"], "saved_promo_ids": saved, "removed_promo_ids": removed, "promotional_prices": [_promotion_view(tk, row) for row in _promotions(tk, item["sku"])], "message": f"The promotional prices of {item['sku']} were updated."}


def _promo_feed(tk, feed_type: Any, entries: list[Any], header: dict[str, Any]) -> dict[str, Any]:
    results = []
    for entry in entries:
        detail = entry if isinstance(entry, dict) else {}
        if isinstance(_pick(detail, "Promo&Discount"), dict):
            detail = _pick(detail, "Promo&Discount")
        sku = str(detail.get("sku") or "").strip()
        info = detail.get("promotionInformation") if isinstance(detail.get("promotionInformation"), dict) else {}

        def apply(detail=detail, sku=sku, info=info):
            item = _item_by_sku(tk, sku)
            action = _one_of(info.get("promotionSettingAction"), ("Create", "Delete", "Replace All"), "promotionSettingAction")
            if action == "Delete":
                return item, action, _drop_promotion(tk, item, detail.get("promoid"))
            if action == "Replace All":
                for row in _promotions(tk, item["sku"]):
                    _drop_promotion(tk, item, row["promo_id"])
                if info.get("promotionPrice") is None:
                    return item, action, None
            if info.get("promotionPlacement") not in (None, ""):
                _one_of(info.get("promotionPlacement"), ("MAP Cart",), "promotionPlacement")
            row = _put_promotion(tk, item, price=info.get("promotionPrice"), kind=info.get("promotionType") or "Reduced", start=info.get("promotionPriceStartDateTime"), end=info.get("promotionPriceEndDateTime"), promo_id=detail.get("promoid"), comparison=detail.get("price"))
            return item, action, row

        done, error = _try(apply)
        results.append({"sku": sku or None, "error": error, "info": info} if error else {"sku": sku, "item": done[0], "action": done[1], "promotion": done[2], "info": info})
    feed = _new_feed(tk, feed_type, results)
    stamp = tk.now("bulk_promotional_price_feed", "created_at")
    failed = sum(1 for entry in results if entry.get("error"))
    record = tk.insert("bulk_promotional_price_feed", {"feed_id": feed["feed_id"], "seller_id": _sid(tk), "feed_type": feed_type, "mart": "WALMART_US", "version": header.get("version") or "1.0", "locale": header.get("locale") or "en", "feed_status": "PROCESSED", "items_received": len(results), "items_succeeded": len(results) - failed, "items_failed": failed, "created_at": stamp, "updated_at": stamp, "raw_json": {"feedType": str(feed_type), "processedItems": len(results)}})
    for entry in results:
        promotion = entry.get("promotion") or {}
        info = entry.get("info") or {}
        tk.insert("bulk_promotional_price_item", {"feed_id_ref": record["id"], "sku": entry.get("sku") or "", "price_amount": promotion.get("current_price_amount"), "price_currency": promotion.get("current_price_currency"), "promo_id": promotion.get("promo_id"), "promotion_setting_action": info.get("promotionSettingAction"), "promotion_type": info.get("promotionType"), "promotion_price": promotion.get("current_price_amount"), "promotion_start_datetime": promotion.get("effective_date"), "promotion_end_datetime": promotion.get("expiration_date"), "processing_status": "DATA_ERROR" if entry.get("error") else "SUCCESS", "created_at": stamp, "processed_at": stamp, "promotion_placement": info.get("promotionPlacement")})
    return _feed_result(tk, feed, results, promotions=[{"sku": entry["sku"], "action": entry["action"], "promo_id": (entry.get("promotion") or {}).get("promo_id")} for entry in results if not entry.get("error")])


def updates_bulk_promotional_prices(tk, feedType, promotional_items=None):
    if str(feedType or "").strip().lower() != "promo":
        raise validation_error("feedType must be 'promo'.", field="feedType", value=feedType)
    return _promo_feed(tk, "promo", _items(promotional_items, "promotional_items", maximum=10000), {})


def update_bulk_promotional_price_new_flow(tk, feedType, MPItemFeedHeader=None, MPItem=None):
    if str(feedType or "").strip().upper() != "PRICE_AND_PROMOTION":
        raise validation_error("feedType must be 'PRICE_AND_PROMOTION'.", field="feedType", value=feedType)
    return _promo_feed(tk, "PRICE_AND_PROMOTION", _items(MPItem, "MPItem", maximum=10000), _obj(MPItemFeedHeader, "MPItemFeedHeader", required=False))


# ======================================================================================================
# Reviews Accelerator Program (RAP)
# ======================================================================================================
_RAP_STATUSES = ("ELIGIBLE", "ENROLLED", "COMPLETE")


def _rap_categories(tk, rap_item_id: str) -> list[str]:
    names = []
    for link in tk.find("reviews_acceleration_item_categories", {"rap_item_id": rap_item_id}, order="item_category_id"):
        category = tk.get("reviews_acceleration_categories", link.get("category_id"))
        if category:
            names.append(category.get("category_name"))
    return names


def _rap_view(tk, row: dict[str, Any], prices: dict[str, Any]) -> dict[str, Any]:
    shown = _out(tk, "reviews_acceleration_items", row, "seller_id") or {}
    shown["categories"] = _rap_categories(tk, row["rap_item_id"])
    shown["price"] = prices.get(row.get("sku"))
    return shown


def get_categories(tk, itemStatus):
    statuses = {_one_of(value, _RAP_STATUSES, "itemStatus") for value in _items(itemStatus, "itemStatus")}
    found: dict[str, dict[str, Any]] = {}
    for row in _mine(tk, "reviews_acceleration_items"):
        if row.get("item_status") in statuses:
            for name in _rap_categories(tk, row["rap_item_id"]):
                entry = found.setdefault(name, {"category_name": name, "item_count": 0, "item_statuses": []})
                entry["item_count"] += 1
                if row["item_status"] not in entry["item_statuses"]:
                    entry["item_statuses"].append(row["item_status"])
    categories = [found[name] for name in sorted(found)]
    return {"categories": categories, "total_count": len(categories)}


def get_rap_post_purchase_items(tk, filter, scrollId=None, search=None, sort=None):
    wanted = _obj(filter, "filter")
    status = _one_of(wanted.get("itemStatus"), _RAP_STATUSES, "filter.itemStatus")
    prices = {row["sku"]: row.get("price_amount") for row in _mine(tk, "item")}
    rows = [row for row in _mine(tk, "reviews_acceleration_items", order="rap_item_id") if row.get("item_status") == status]
    if wanted.get("dateRange") not in (None, ""):
        period = _one_of(wanted.get("dateRange"), ("7DAYS", "14DAYS", "30DAYS"), "filter.dateRange")
        rows = [row for row in rows if row.get("date_range") == period]
    names = {str(_text(value, "filter.category")).lower() for value in _items(wanted.get("category"), "filter.category", required=False)}
    if names:
        rows = [row for row in rows if names & {str(name).lower() for name in _rap_categories(tk, row["rap_item_id"])}]
    price = _obj(wanted.get("price"), "filter.price", required=False)
    low = _amount(price["minimum"], "filter.price.minimum") if price.get("minimum") is not None else None
    high = _amount(price["maximum"], "filter.price.maximum") if price.get("maximum") is not None else None
    if low is not None and high is not None and low > high:
        raise validation_error("filter.price.minimum must not be higher than filter.price.maximum.", field="filter.price.minimum")
    if low is not None or high is not None:
        rows = [row for row in rows if prices.get(row.get("sku")) is not None and (low is None or float(prices[row["sku"]]) >= low) and (high is None or float(prices[row["sku"]]) <= high)]
    for index, entry in enumerate(_items(search, "search", required=False)):
        entry = _obj(entry, f"search[{index}]")
        field = _one_of(entry.get("field"), ("ITEM_NAME", "SKU"), f"search[{index}].field")
        value = (_text(entry.get("value"), f"search[{index}].value") or "").lower()
        rows = [row for row in rows if (value in str(row.get("item_name") or "").lower() if field == "ITEM_NAME" else str(row.get("sku") or "").lower() == value)]
    keys = sorted((_obj(entry, "sort entry") for entry in _items(sort, "sort", required=False)), key=lambda entry: -(entry.get("priority") or 0))
    for entry in keys:
        field = _one_of(entry.get("field"), ("ITEM_PRIORITY", "PRICE"), "sort.field")
        descending = _one_of(entry.get("order") or "ASC", ("ASC", "DESC"), "sort.order") == "DESC"
        rows.sort(key=lambda row, field=field: float((row.get("item_priority") if field == "ITEM_PRIORITY" else prices.get(row.get("sku"))) or 0), reverse=descending)
    start = _cursor(scrollId, "scrollId") if scrollId not in (None, "", "*") else 0
    part = rows[start : start + 50]
    return {"items": [_rap_view(tk, row, prices) for row in part], "total_count": len(rows), "next_scroll_id": f"offset={start + 50}" if start + 50 < len(rows) else None}


def bulk_update_item_status(tk, status, items):
    action = _one_of(status, ("ENROLL", "DISENROLL"), "status")
    entries = _items(items, "items", maximum=1000)
    now = _iso(tk.ctx.now())
    update_id = _new_id(tk, "reviews_acceleration_bulk_updates", "update_id", "bulk-update-", width=3, start=101)
    outcomes = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        entry = _obj(entry, f"items[{index}]")
        item_id = _text(entry.get("itemId"), f"items[{index}].itemId")
        target = _whole(entry["targetReviews"], f"items[{index}].targetReviews", minimum=1, maximum=20) if entry.get("targetReviews") is not None else None
        row = next(iter(_mine(tk, "reviews_acceleration_items", {"item_id": item_id})), None)
        error = None
        if item_id in seen:
            error = ("DUPLICATE_ITEM", "The item appears more than once in the request.")
        elif row is None:
            error = ("ITEM_NOT_FOUND", "The item is not one of your Reviews Accelerator items.")
        elif action == "ENROLL" and row.get("item_status") != "ELIGIBLE":
            error = ("NOT_ELIGIBLE", f"The item is {row.get('item_status')}; only an ELIGIBLE item can be enrolled.")
        elif action == "DISENROLL" and row.get("item_status") != "ENROLLED":
            error = ("NOT_ENROLLED", f"The item is {row.get('item_status')}; only an ENROLLED item can be disenrolled.")
        seen.add(item_id)
        outcomes.append({"item_id": item_id, "row": row, "target": target, "error": error})
    failed = sum(1 for outcome in outcomes if outcome["error"])
    tk.insert("reviews_acceleration_bulk_updates", {"update_id": update_id, "seller_id": _sid(tk), "status_action": action, "items_requested": len(outcomes), "items_succeeded": len(outcomes) - failed, "items_failed": failed, "processing_status": "COMPLETED", "requested_at": now, "processed_at": now, "raw_json": {"status": action, "items": [{"itemId": outcome["item_id"]} for outcome in outcomes]}})
    results = []
    for outcome in outcomes:
        row, error = outcome["row"], outcome["error"]
        target = outcome["target"] or (5 if action == "ENROLL" else None)
        if error is None:
            new_status = "ENROLLED" if action == "ENROLL" else "ELIGIBLE"
            changes: dict[str, Any] = {"item_status": new_status, "enrolled_date": now if action == "ENROLL" else None}
            if action == "ENROLL":
                changes["target_reviews"] = target
            tk.update("reviews_acceleration_items", row["rap_item_id"], changes)
            _set_raw(tk, "reviews_acceleration_items", {"rap_item_id": row["rap_item_id"]}, {"itemStatus": new_status})
        raw = {"itemId": outcome["item_id"], **({"sku": row.get("sku"), "itemDescription": row.get("item_name")} if row else {}), **({"targetReviews": target} if target else {})}
        tk.insert("reviews_acceleration_bulk_update_items", {"update_item_id": _new_id(tk, "reviews_acceleration_bulk_update_items", "update_item_id", "bulk-item-", width=3, start=101), "update_id": update_id, "item_id": outcome["item_id"], "sku": (row or {}).get("sku"), "item_description": (row or {}).get("item_name"), "target_reviews": target, "processing_status": "ERROR" if error else "SUCCESS", "created_at": now, "raw_json": raw, "error_code": error[0] if error else None, "error_description": error[1] if error else None, "error_category": "DATA" if error else None, "error_severity": "ERROR" if error else None})
        results.append({"item_id": outcome["item_id"], "sku": (row or {}).get("sku"), "status": "ERROR" if error else "SUCCESS", **({"error_code": error[0], "error_description": error[1]} if error else {"item_status": "ENROLLED" if action == "ENROLL" else "ELIGIBLE", **({"target_reviews": target} if action == "ENROLL" else {})})})
    return {"update_id": update_id, "status": action, "items_requested": len(outcomes), "items_succeeded": len(outcomes) - failed, "items_failed": failed, "item_results": results}


# ======================================================================================================
# Shipping settings: account calendar, fulfilment centres, templates, estimates
# ======================================================================================================
def _calendar_view(row: dict[str, Any]) -> dict[str, Any]:
    return {"calendar_day_configuration": {"carrier_weekend_calendar": {"sunday": {"working_day": bool(row.get("sunday_working"))}, "saturday": {"working_day": bool(row.get("saturday_working"))}}, "additional_days_off": sorted(_j(row.get("additional_days_off"), []) or [])}, "updated_at": row.get("updated_at")}


def get_account_level_settings(tk):
    row = next(iter(_mine(tk, "account_level_settings")), None)
    if row is None:
        raise not_found("account level settings of seller", _sid(tk))
    return _calendar_view(row)


def create_account_level_settings(tk, calendarDayOffOverrides, carrierWeekendCalendar=None):
    row = next(iter(_mine(tk, "account_level_settings")), None)
    days = set(_j((row or {}).get("additional_days_off"), []) or [])
    for index, entry in enumerate(_items(calendarDayOffOverrides, "calendarDayOffOverrides", required=row is None and not carrierWeekendCalendar)):
        where = f"calendarDayOffOverrides[{index}]"
        entry = _obj(entry, where)
        day = _day(entry.get("overrideDate"), f"{where}.overrideDate")
        if _one_of(entry.get("actionType"), ("ADD", "REMOVE"), f"{where}.actionType") == "ADD":
            if day < tk.today():
                raise validation_error(f"{where}.overrideDate must not be in the past.", field=f"{where}.overrideDate", today=tk.today())
            if day in days:
                raise conflict(f"{day} is already a day off.", override_date=day)
            days.add(day)
        else:
            if day not in days:
                raise not_found("additional day off", day)
            days.discard(day)
    weekend = _obj(carrierWeekendCalendar, "carrierWeekendCalendar", required=False)
    values: dict[str, Any] = {"additional_days_off": sorted(days)}
    for name in ("sunday", "saturday"):
        if isinstance(weekend.get(name), dict) and weekend[name].get("workingDay") is not None:
            values[f"{name}_working"] = _flag(weekend[name]["workingDay"], f"carrierWeekendCalendar.{name}.workingDay")
    now = _iso(tk.ctx.now())
    if row is None:
        row = tk.insert("account_level_settings", {"id": _new_id(tk, "account_level_settings", "id", "acc-settings-", width=3, start=101), "seller_id": _sid(tk), "sunday_working": False, "saturday_working": False, "created_at": now, "updated_at": now, **values})
    else:
        row = tk.update("account_level_settings", row["id"], {**values, "updated_at": now})
    return _calendar_view(row)


def _center_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "fulfillment_centers", row, "seller_id") or {}


def _own_node(tk, node: Any, field: str) -> dict[str, Any]:
    wanted = _text(node, field)
    row = next(iter(_mine(tk, "fulfillment_centers", {"ship_node": wanted})), None)
    if row is None:
        raise not_found("fulfillment center (ship node)", wanted)
    return row


def create_fulfillment_center(tk, shipNode, shipNodeHeader=None):
    node = _obj(shipNode, "shipNode")
    name = _text(node.get("shipNodeName"), "shipNode.shipNodeName", limit=100)
    custom = _text(node.get("customNodeId"), "shipNode.customNodeId", required=False, limit=50)
    for row in _mine(tk, "fulfillment_centers"):
        if str(row.get("ship_node_name") or "").lower() == name.lower():
            raise conflict(f"You already have a fulfillment center named {name!r}.", ship_node=row.get("ship_node"))
        if custom and row.get("custom_node_id") == custom:
            raise conflict(f"customNodeId {custom!r} is already used by ship node {row.get('ship_node')}.", ship_node=row.get("ship_node"))
    address = _obj(node.get("postalAddress"), "shipNode.postalAddress", required=False)
    if address:
        for key in ("addressLine1", "city", "state", "country", "postalCode"):
            _text(address.get(key), f"shipNode.postalAddress.{key}")
    services = [_text(value, "shipNode.distributorSupportedServices") for value in _items(node.get("distributorSupportedServices"), "shipNode.distributorSupportedServices", required=False)]
    details = _items(node.get("shippingDetails"), "shipNode.shippingDetails", required=False)
    calendar = _obj(node.get("calendarDayConfiguration"), "shipNode.calendarDayConfiguration", required=False)
    now = tk.now("fulfillment_centers", "created_at")
    row = tk.insert(
        "fulfillment_centers",
        {"id": _new_id(tk, "fulfillment_centers", "id", "fc-", width=3, start=101), "seller_id": _sid(tk), "ship_node": _new_id(tk, "fulfillment_centers", "ship_node", "", width=6, start=100101), "node_type": "PHYSICAL", "ship_node_name": name, "status": _one_of(node.get("status") or "ACTIVE", ("ACTIVE", "INACTIVE"), "shipNode.status"), "time_zone": _text(node.get("timeZone"), "shipNode.timeZone", required=False), "distributor_supported_services": services or None, "custom_node_id": custom, "address_line1": address.get("addressLine1"), "address_line2": address.get("addressLine2"), "city": address.get("city"), "state": address.get("state"), "country": address.get("country"), "postal_code": address.get("postalCode"), "shipping_details": details or None, "calendar_day_configuration": calendar or None, "created_at": now, "updated_at": now},
    )
    return {"fulfillment_center": _center_view(tk, row)}


def update_fc_level_simplified_shipping_settings(tk, ship_node_configs):
    plan = []
    named: set[str] = set()
    for index, entry in enumerate(_items(ship_node_configs, "ship_node_configs")):
        where = f"ship_node_configs[{index}]"
        entry = _obj(entry, where)
        centers = [_own_node(tk, node, f"{where}.shipNodes") for node in _items(entry.get("shipNodes"), f"{where}.shipNodes")]
        for center in centers:
            if center["ship_node"] in named:
                raise validation_error(f"Ship node {center['ship_node']} is named more than once.", field=f"{where}.shipNodes")
            named.add(center["ship_node"])
        configs = []
        for position, config in enumerate(_items(entry.get("carrierConfigs"), f"{where}.carrierConfigs")):
            config = _obj(config, f"{where}.carrierConfigs[{position}]")
            carriers = [{"carrierName": _one_of(_obj(carrier, "carrier").get("carrierName"), ("Fedex", "UPS", "USPS", "Walmart Shipping Services"), "carrierName"), "carrierService": _text(carrier.get("carrierService"), "carrierService")} for carrier in _items(config.get("carriers"), f"{where}.carrierConfigs[{position}].carriers")]
            configs.append({"carriers": carriers, "configurations": [_obj(item, "configuration") for item in _items(config.get("configurations"), f"{where}.carrierConfigs[{position}].configurations")]})
        overridden = True if entry.get("isOverridden") is None else _flag(entry.get("isOverridden"), f"{where}.isOverridden")
        plan.append((centers, overridden, configs))
    updated = []
    stamp = tk.now("fulfillment_centers", "updated_at")
    for centers, overridden, configs in plan:
        for center in centers:
            updated.append(tk.update("fulfillment_centers", center["id"], {"simplified_shipping_settings": {"isOverridden": True, "carrierConfigs": configs} if overridden else None, "updated_at": stamp}))
    return {"fulfillment_centers": [{"ship_node": row["ship_node"], "ship_node_name": row.get("ship_node_name"), "simplified_shipping_settings": _j(row.get("simplified_shipping_settings"))} for row in updated], "note": "With isOverridden false the centre goes back to the account-level settings and its own settings are cleared."}


def bulk_item_migration_for_simplified_shipping_configuration(tk, program_actions):
    entries = _items(program_actions, "program_actions", maximum=10000)
    has_settings = bool(_mine(tk, "account_level_settings"))
    results = []
    seen: set[str] = set()
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {}
        sku = str(entry.get("sku") or "").strip()

        def apply(entry=entry, sku=sku):
            item = _item_by_sku(tk, sku)
            if sku in seen:
                raise validation_error("The SKU appears more than once in the request.", field="sku")
            target = _one_of(entry.get("shippingConfiguration"), ("SIMPLIFIED", "MANUAL"), "shippingConfiguration")
            if target == "SIMPLIFIED" and not has_settings:
                raise conflict("Create account level settings before moving items to Simplified Shipping Settings.")
            if entry.get("shipNode") not in (None, ""):
                _own_node(tk, entry.get("shipNode"), "shipNode")
            if (item.get("shipping_configuration") or "MANUAL") == target:
                raise conflict(f"SKU {sku} already uses the {target} shipping configuration.", sku=sku)
            return tk.update("item", item["item_id"], {"shipping_configuration": target}), target

        done, error = _try(apply)
        seen.add(sku)
        results.append({"sku": sku or None, "error": error} if error else {"sku": sku, "item": done[0], "configuration": done[1]})
    feed = _new_feed(tk, "SHIPPING_CONFIGURATION", results)
    return _feed_result(tk, feed, results, migrated=[{"sku": entry["sku"], "shipping_configuration": entry["configuration"]} for entry in results if not entry.get("error")])


def _template_view(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _out(tk, "shipping_templates", row, "seller_id") or {}


def get_shipping_template_details(tk, templateId):
    return {"shipping_template": _template_view(tk, _own(tk, "shipping_templates", _text(templateId, "templateId"), label="shipping template"))}


def create_shipping_templates(tk, name, type, rateModelType, status=None, shippingMethods=None):
    title = _text(name, "name", limit=100)
    kind = _one_of(type, ("DEFAULT", "CUSTOM", "DELIVERR"), "type")
    model = _one_of(rateModelType, ("TIERED_PRICING", "PER_SHIPMENT_PRICING"), "rateModelType")
    for row in _mine(tk, "shipping_templates"):
        if str(row.get("name") or "").lower() == title.lower():
            raise conflict(f"You already have a shipping template named {title!r}.", template_id=row["id"])
        if kind == "DEFAULT" and row.get("type") == "DEFAULT":
            raise conflict(f"You already have a default shipping template ({row['id']}).", template_id=row["id"])
    methods = []
    for index, entry in enumerate(_items(shippingMethods, "shippingMethods", required=False)):
        where = f"shippingMethods[{index}]"
        entry = _obj(entry, where)
        method = _one_of(entry.get("shipMethod"), ("VALUE", "STANDARD", "THREE_DAY", "TWO_DAY", "ONE_DAY", "FREIGHT"), f"{where}.shipMethod")
        if any(method == other["shipMethod"] for other in methods):
            raise validation_error(f"shippingMethods names {method} twice.", field=f"{where}.shipMethod")
        tiers = []
        for position, config in enumerate(_items(entry.get("configurations"), f"{where}.configurations")):
            spot = f"{where}.configurations[{position}]"
            config = _obj(config, spot)
            tier: dict[str, Any] = {}
            if model == "TIERED_PRICING":
                tier["minWeight"] = _amount(config.get("minWeight"), f"{spot}.minWeight")
                tier["maxWeight"] = _amount(config.get("maxWeight"), f"{spot}.maxWeight", positive=True)
                if tier["minWeight"] >= tier["maxWeight"]:
                    raise validation_error(f"{spot}: minWeight must be lower than maxWeight.", field=f"{spot}.minWeight")
                if any(tier["minWeight"] < other["maxWeight"] and other["minWeight"] < tier["maxWeight"] for other in tiers):
                    raise validation_error(f"{spot}: the weight ranges of a shipping method must not overlap.", field=spot)
            tier["rate"] = _money(_amount(config.get("rate"), f"{spot}.rate"))
            if config.get("estimatedDeliveryDays") is not None:
                tier["estimatedDeliveryDays"] = _whole(config["estimatedDeliveryDays"], f"{spot}.estimatedDeliveryDays", minimum=1, maximum=60)
            tiers.append(tier)
        if model == "PER_SHIPMENT_PRICING" and len(tiers) != 1:
            raise validation_error(f"{where}: a per-shipment method has exactly one configuration with its rate.", field=f"{where}.configurations")
        methods.append({"shipMethod": method, "status": _one_of(entry.get("status"), ("ACTIVE", "INACTIVE"), f"{where}.status"), "configurations": tiers})
    now = _iso(tk.ctx.now())
    row = tk.insert("shipping_templates", {"id": _new_id(tk, "shipping_templates", "id", "st-", width=3, start=101), "seller_id": _sid(tk), "name": title, "type": kind, "rate_model_type": model, "status": _one_of(status or "ACTIVE", ("ACTIVE", "INACTIVE"), "status"), "shipping_methods": methods, "created_at": now, "updated_at": now})
    return {"shipping_template": _template_view(tk, row)}


_POUNDS = {"LB": 1.0, "KG": 2.20462, "OZ": 0.0625}


def get_shipping_estimates(tk, package_type, box_weight, box_weight_unit, deliver_by_date, ship_by_date, from_postal_code, from_country_code, from_address_lines, from_city, from_state, to_postal_code, to_country_code, to_address_lines, to_city, to_state, purchase_order_id, box_items, box_length=None, box_width=None, box_height=None, box_dimension_unit=None, carriers=None, include_services_not_meeting_delivery_promise=None, add_ons=None, has_battery=None):
    order = _order(tk, purchase_order_id)
    _text(package_type, "package_type")
    weight = _amount(box_weight, "box_weight", positive=True) * _POUNDS[_one_of(box_weight_unit, ("LB", "KG", "OZ"), "box_weight_unit")]
    ship_by, deliver_by = _when(ship_by_date, "ship_by_date"), _when(deliver_by_date, "deliver_by_date", end_of_day=True)
    if ship_by is None or deliver_by is None:
        raise validation_error("ship_by_date and deliver_by_date are required.", field="ship_by_date")
    if deliver_by < ship_by:
        raise validation_error("deliver_by_date must not be earlier than ship_by_date.", field="deliver_by_date")
    for value, field in ((from_postal_code, "from_postal_code"), (from_country_code, "from_country_code"), (from_city, "from_city"), (from_state, "from_state"), (to_postal_code, "to_postal_code"), (to_country_code, "to_country_code"), (to_city, "to_city"), (to_state, "to_state")):
        _text(value, field)
    _items(from_address_lines, "from_address_lines")
    _items(to_address_lines, "to_address_lines")
    lines = {str(line["line_number"]): line for line in _order_lines(tk, order)}
    for index, entry in enumerate(_items(box_items, "box_items")):
        entry = _obj(entry, f"box_items[{index}]")
        line = lines.get(_text(entry.get("lineNumber"), f"box_items[{index}].lineNumber"))
        if line is None or line.get("sku") != _text(entry.get("sku"), f"box_items[{index}].sku"):
            raise not_found(f"line of purchase order {order['purchase_order_id']} with that SKU", f"{entry.get('lineNumber')} / {entry.get('sku')}")
        if _whole(entry.get("quantity"), f"box_items[{index}].quantity", minimum=1) > int(line.get("quantity_amount") or 0):
            raise validation_error(f"box_items[{index}].quantity is more than the {line.get('quantity_amount')} unit(s) ordered on line {line['line_number']}.", field=f"box_items[{index}].quantity")
    dimensions = [value for value in (box_length, box_width, box_height) if value is not None]
    if dimensions:
        if len(dimensions) != 3:
            raise validation_error("Give box_length, box_width and box_height together.", field="box_length")
        scale = {"IN": 1.0, "FT": 12.0, "CM": 0.393701}[_one_of(box_dimension_unit or "IN", ("IN", "FT", "CM"), "box_dimension_unit")]
        volume = 1.0
        for value, field in ((box_length, "box_length"), (box_width, "box_width"), (box_height, "box_height")):
            volume *= _amount(value, field, positive=True) * scale
        weight = max(weight, volume / 139.0)
    everything = bool(_flag(include_services_not_meeting_delivery_promise, "include_services_not_meeting_delivery_promise"))
    estimates = []
    for template in _mine(tk, "shipping_templates", order="id"):
        if template.get("status") != "ACTIVE":
            continue
        for method in _j(template.get("shipping_methods"), []) or []:
            if method.get("status") != "ACTIVE":
                continue
            tiers = method.get("configurations") or []
            tier = next((entry for entry in tiers if entry.get("minWeight") is None or (float(entry.get("minWeight") or 0) <= weight <= float(entry.get("maxWeight") or 0))), None)
            if tier is None or tier.get("rate") is None:
                continue
            days = tier.get("estimatedDeliveryDays")
            arrival = ship_by + timedelta(days=int(days)) if days is not None else None
            meets = arrival <= deliver_by if arrival is not None else None
            if meets is False and not everything:
                continue
            estimates.append({"shipping_template_id": template["id"], "shipping_template_name": template.get("name"), "ship_method": method.get("shipMethod"), "estimated_rate": {"amount": _money(tier["rate"]), "currency": CURRENCY}, "estimated_delivery_date": arrival.strftime("%Y-%m-%d") if arrival else None, "meets_delivery_promise": meets})
    estimates.sort(key=lambda entry: (entry["estimated_rate"]["amount"], entry["shipping_template_id"], str(entry["ship_method"])))
    return {
        "purchase_order_id": order["purchase_order_id"],
        "billable_weight_lb": round(weight, 2),
        "estimates": estimates,
        "total_count": len(estimates),
        "note": "No carrier is asked in this environment. The estimates are the rates of your own active shipping templates for the billable weight of the box (the larger of its weight and L x W x H / 139); a delivery date is given where the template states delivery days. The carriers, add_ons and has_battery options have no effect on them.",
    }


# ======================================================================================================
# Authentication
# ======================================================================================================
_SCOPE_CATEGORIES = ("reports", "item", "shipping", "price", "lagtime", "feeds", "returns", "orders", "rules", "inventory", "content")
_SCOPE_NAMES = {"order": "orders", "pricing": "price", "items": "item", "report": "reports"}


def _token_view(tk, row: dict[str, Any], channel: Any = None) -> dict[str, Any]:
    granted = {_SCOPE_NAMES.get(part.strip().lower(), part.strip().lower()) for part in str(row.get("scope") or "").split(",") if part.strip()}
    expires, issued = _dt(row.get("expires_at")), _dt(row.get("created_at"))
    valid = str(row.get("status") or "").lower() == "active" and (expires is None or expires > tk.ctx.now())
    return {
        "token_id": row["id"],
        "service_name": row.get("service_name"),
        "channel_type": row.get("channel_type"),
        "status": row.get("status"),
        "scopes": {name: "full_access" if "all" in granted or name in granted else "no_access" for name in _SCOPE_CATEGORIES},
        "issued_at": _millis(issued) if issued else None,
        "expire_at": _millis(expires) if expires else None,
        "is_valid": valid,
        "is_channel_match": None if channel in (None, "") else str(channel).strip() == str(row.get("channel_type")),
    }


def token_detail(tk, **headers):
    unknown = [key for key in headers if key not in ("WM_SEC.ACCESS_TOKEN", "WM_CONSUMER.CHANNEL.TYPE", "WM_QOS.CORRELATION_ID", "WM_SVC.NAME", "Content-Type")]
    if unknown:
        raise validation_error(f"Unknown argument(s): {', '.join(unknown)}.", field=unknown[0])
    channel = headers.get("WM_CONSUMER.CHANNEL.TYPE")
    given = headers.get("WM_SEC.ACCESS_TOKEN")
    rows = _mine(tk, "oauth_access_tokens", order="id")
    if given in (None, ""):
        return {"tokens": [_token_view(tk, row, channel) for row in rows], "total_count": len(rows), "note": "No access token was given, so the access tokens registered for the signed-in seller are described. Token values are never shown."}
    match = next((row for row in rows if row.get("access_token") == given), None)
    if match is None:
        raise ToolError("NOT_FOUND", "The access token given is not one of the signed-in seller's access tokens.")
    return {"token": _token_view(tk, match, channel)}


def token_api(tk, **arguments):
    unknown = [key for key in arguments if key not in ("grant_type", "code", "redirect_uri", "refresh_token", "Authorization", "WM_PARTNER.ID", "WM_CONSUMER.CHANNEL.TYPE", "WM_QOS.CORRELATION_ID", "WM_SVC.NAME")]
    if unknown:
        raise validation_error(f"Unknown argument(s): {', '.join(unknown)}.", field=unknown[0])
    grant = _one_of(arguments.get("grant_type"), ("client_credentials", "authorization_code", "refresh_token"), "grant_type")
    partner = arguments.get("WM_PARTNER.ID")
    needed = {"client_credentials": (), "authorization_code": ("WM_PARTNER.ID", "code", "redirect_uri"), "refresh_token": ("WM_PARTNER.ID", "refresh_token")}[grant]
    missing = [name for name in needed if arguments.get(name) in (None, "")]
    if missing:
        raise validation_error(f"grant_type {grant} needs {', '.join(missing)}.", field=missing[0], missing=missing)
    if partner not in (None, "") and str(partner).strip() != _sid(tk):
        raise not_found("partner (seller)", partner)
    return {
        "grant_type": grant,
        "token_type": "Bearer",
        "expires_in": 900,
        "issued": False,
        "access_token": None,
        "note": "No access token is issued in this environment: every tool already acts as the signed-in seller, and the credentials given are neither checked against a secret nor stored. The request was checked for the values its grant type needs.",
    }
