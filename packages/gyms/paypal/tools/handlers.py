"""Tools of the PayPal gym.

The original MCP server's code is not part of this package: every tool below is reconstructed from
the published tool definitions (names, descriptions, parameters) and from the data. Results are laid
out the way PayPal's REST API lays out the same resources (``amount`` objects with ``currency_code``
and ``value``, ``links`` …).

Rules that hold everywhere in this file:

* The gym holds one merchant account. The tenant / merchant columns of new rows get the value the
  table already uses.
* There is no buyer. Whatever only a buyer can do (approve a wallet payment or a new subscription,
  pass strong customer authentication) never happens, so such records stay ``PAYER_ACTION_REQUIRED``
  or ``APPROVAL_PENDING``. Paying by card or by a vaulted token needs no buyer and works end to end.
* Nothing leaves the gym: no card network, no e-mail, no webhook delivery. What would be sent is recorded.
* Card numbers and security codes are checked and then thrown away; only the last four digits, the
  brand and the expiry month are kept.
* Amounts are decimal strings with two decimals in every result, whatever the column stores.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

from rlgym_sdk import (
    conflict,
    invalid_transition,
    limit_exceeded,
    not_found,
    permission_denied,
    validation_error,
)

API = "https://api-m.paypal.com"
ALPHABET = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ"
HEX = "0123456789ABCDEF"
DIGITS = "0123456789"
CENT = Decimal("0.01")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
CURRENCY = re.compile(r"[A-Z]{3}")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
APPROVAL_URL = "https://www.sandbox.paypal.com/checkoutnow?token="
#: Payment sources that need the buyer in front of a screen; a card or a vaulted token does not.
BUYER_SOURCES = ("paypal", "venmo", "apple_pay", "google_pay", "bancontact", "blik", "eps", "giropay", "ideal", "mybank", "p24", "sofort", "trustly")
PAYOUT_FEE_PERCENT = Decimal("2")
PAYOUT_FEE_CAP = Decimal("1.00")
MAX_WEBHOOKS = 10
MAX_TEMPLATES = 50
REMINDERS_PER_DAY = 2


# --------------------------------------------------------------------------- small helpers
def _j(value: Any, default: Any = None) -> Any:
    """A JSON column's value as Python data."""
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _taken(tk, table: str, column: str, value: Any) -> bool:
    return bool(tk.db.query(f'SELECT 1 FROM "{table}" WHERE "{column}" = :v LIMIT 1', {"v": value}))


def _uid(tk, table: str, column: str, length: int, prefix: str = "", *, group: int = 0, alphabet: str = ALPHABET) -> str:
    """A new identifier in PayPal's style (``5C991763VB2781612``, ``INV2-C82X-JNN9-Y6S5-CNXW``) that the column does not hold yet."""
    for _ in range(50):
        number = int(tk.ctx.ids.token(f"{table}.{column}", 48), 16)
        chars = []
        for _position in range(length):
            number, digit = divmod(number, len(alphabet))
            chars.append(alphabet[digit])
        text = "".join(chars)
        if group:
            text = "-".join(text[start : start + group] for start in range(0, length, group))
        if not _taken(tk, table, column, prefix + text):
            return prefix + text
    raise RuntimeError(f"could not generate an unused {table}.{column}")


def _tenant(tk, table: str, column: str) -> str:
    """The merchant / tenant value this table already uses (the gym holds one merchant account)."""
    rows = tk.db.query(f'SELECT "{column}" AS v, COUNT(*) AS n FROM "{table}" WHERE "{column}" IS NOT NULL GROUP BY 1 ORDER BY n DESC LIMIT 1')
    return rows[0]["v"] if rows else ("default" if column == "tenant_id" else "DEFAULT-MERCHANT")


def _parse(value: Any) -> datetime | None:
    """A stored or given date-time, whatever its spelling; ``None`` when it is not one."""
    if value in (None, ""):
        return None
    text = str(value).strip()
    if DAY.fullmatch(text):
        text += "T00:00:00"
    text = text.replace(" ", "T", 1)
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _when(value: Any, field: str) -> datetime:
    moment = _parse(value)
    if moment is None:
        raise validation_error(f"{field} must be a date and time such as 2026-03-01T00:00:00Z.", field=field, value=value)
    return moment


def _iso(value: Any) -> Any:
    """A stored timestamp the way every result shows it: ``2026-03-18T08:47:17Z`` (plain dates stay dates)."""
    if value in (None, ""):
        return None
    if DAY.fullmatch(str(value)):
        return str(value)
    moment = _parse(value)
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if moment else value


def _at(tk, table: str, column: str, moment: datetime) -> str:
    """``moment`` written the way ``table.column`` writes its timestamps."""
    return tk.now(table, column, shift=moment - tk.ctx.now())


def _day(value: Any, field: str) -> date:
    try:
        if not DAY.fullmatch(str(value)):
            raise ValueError
        return date.fromisoformat(str(value))
    except ValueError:
        raise validation_error(f"{field} must be a date such as 2026-03-18.", field=field, value=value) from None


def _text(value: Any, field: str, *, most: int | None = None, required: bool = True) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise validation_error(f"{field} is required and cannot be blank.", field=field)
        return None
    if not isinstance(value, str):
        raise validation_error(f"{field} must be text.", field=field)
    text = value.strip()
    if most is not None and len(text) > most:
        raise validation_error(f"{field} can have at most {most} characters.", field=field, max_length=most)
    return text


def _dec(value: Any, field: str, *, zero: bool = True) -> Decimal:
    """A money value given by the caller: a non-negative decimal with at most two decimals."""
    try:
        if isinstance(value, bool) or value is None:
            raise ValueError
        number = Decimal(str(value).strip())
        if not number.is_finite():
            raise ValueError
    except (InvalidOperation, ValueError):
        raise validation_error(f'{field} must be a decimal number such as "10.00".', field=field, value=value) from None
    if number < 0 or (number == 0 and not zero):
        raise validation_error(f"{field} must be {'zero or more' if zero else 'more than zero'}.", field=field, value=str(value))
    if number != number.quantize(CENT):
        raise validation_error(f"{field} can have at most two decimal places.", field=field, value=str(value))
    return number.quantize(CENT)


def _num(value: Any) -> Decimal:
    """A stored amount as a decimal (the data stores amounts as text, whole numbers and floats)."""
    try:
        return Decimal(str(value)) if value not in (None, "") else Decimal(0)
    except InvalidOperation:
        return Decimal(0)


def _fmt(value: Any) -> str:
    return str(_num(value).quantize(CENT, rounding=ROUND_HALF_UP))


def _amt(value: Any, currency: Any) -> dict[str, str] | None:
    return None if value is None else {"currency_code": currency or "USD", "value": _fmt(value)}


def _money(obj: Any, field: str, *, currency: str | None = None, zero: bool = False) -> tuple[Decimal, str]:
    """``{"currency_code": "USD", "value": "10.00"}`` from the caller, checked."""
    if not isinstance(obj, dict):
        raise validation_error(f"{field} must be an object with currency_code and value.", field=field)
    code = str(obj.get("currency_code") or "").upper()
    if not CURRENCY.fullmatch(code):
        raise validation_error(f"{field}.currency_code must be a three-letter currency code such as USD.", field=f"{field}.currency_code")
    if currency and code != currency:
        raise validation_error(f"{field} must be in {currency}, the currency of the record.", field=f"{field}.currency_code", expected=currency)
    return _dec(obj.get("value"), f"{field}.value", zero=zero), code


def _link(path: str, rel: str = "self", method: str = "GET") -> dict[str, str]:
    return {"href": path if path.startswith("http") else API + path, "rel": rel, "method": method}


def _page(rows: list, page: Any, page_size: Any, total_required: Any, *, default: int = 10, most: int = 20) -> tuple[list, dict[str, int]]:
    """One page of ``rows`` (pages count from 1) and, when asked for, the totals."""
    size = default if page_size is None else page_size
    number = 1 if page is None else page
    if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= most:
        raise validation_error(f"page_size must be a whole number from 1 to {most}.", field="page_size", max=most)
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise validation_error("page must be 1 or more.", field="page")
    totals = {"total_items": len(rows), "total_pages": max(1, -(-len(rows) // size))} if total_required else {}
    return rows[(number - 1) * size : number * size], totals


def _fields(view: dict, fields: Any, always: tuple[str, ...] = ("id",)) -> dict:
    """Keep only the top-level fields named in a comma-separated ``fields`` argument."""
    if fields is None or not str(fields).strip():
        return view
    wanted = [name.strip() for name in str(fields).split(",") if name.strip()]
    unknown = [name for name in wanted if name not in view]
    if unknown:
        raise validation_error(f"Unknown field(s): {', '.join(unknown)}. Available: {', '.join(view)}.", field="fields", available=list(view))
    return {key: value for key, value in view.items() if key in wanted or key in always}


def _patch(document: dict, operations: Any, allowed: tuple[str, ...], field: str) -> dict:
    """Apply JSON Patch (RFC 6902) operations to a copy of ``document``; only ``allowed`` paths (and what is below them) may change."""
    if not isinstance(operations, list) or not operations:
        raise validation_error(f"{field} must list at least one operation.", field=field)
    doc = json.loads(json.dumps(document))

    def parts_of(path: Any, name: str) -> list[str]:
        if not isinstance(path, str) or not path.startswith("/"):
            raise validation_error(f"{name} must be a path such as {allowed[0]}.", field=name)
        if not any(path == base or path.startswith(base + "/") for base in allowed):
            raise validation_error(f"{path} cannot be changed here. Allowed paths: {', '.join(allowed)}.", field=name, allowed=list(allowed))
        return [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]

    def holder(parts: list[str], create: bool) -> Any:
        node: Any = doc
        for part in parts[:-1]:
            if isinstance(node, list):
                node = node[int(part)]
            else:
                if not isinstance(node.get(part), (dict, list)):
                    if not create:
                        raise KeyError(part)
                    node[part] = {}
                node = node[part]
        return node

    def read(parts: list[str]) -> Any:
        node = holder(parts, False)
        return node[int(parts[-1])] if isinstance(node, list) else node[parts[-1]]

    def write(parts: list[str], value: Any) -> None:
        node = holder(parts, True)
        if isinstance(node, list):
            if parts[-1] == "-":
                node.append(value)
            else:
                node[int(parts[-1])] = value
        else:
            node[parts[-1]] = value

    def drop(parts: list[str]) -> None:
        node = holder(parts, False)
        if isinstance(node, list):
            del node[int(parts[-1])]
        else:
            del node[parts[-1]]

    for index, op in enumerate(operations):
        name = f"{field}[{index}]"
        if not isinstance(op, dict):
            raise validation_error(f"{name} must be an object with op and path.", field=name)
        kind, parts = op.get("op"), parts_of(op.get("path"), f"{name}.path")
        try:
            if kind in ("add", "replace"):
                if "value" not in op:
                    raise validation_error(f"{name} needs a value.", field=f"{name}.value")
                write(parts, op["value"])
            elif kind == "remove":
                drop(parts)
            elif kind in ("move", "copy"):
                source = parts_of(op.get("from"), f"{name}.from")
                value = read(source)
                if kind == "move":
                    drop(source)
                write(parts, value)
            elif kind == "test":
                if read(parts) != op.get("value"):
                    raise validation_error(f"{name}: the test failed, {op['path']} holds a different value.", field=name)
            else:
                raise validation_error(f"{name}.op must be one of add, remove, replace, move, copy, test.", field=f"{name}.op")
        except (KeyError, IndexError, ValueError, TypeError):
            raise validation_error(f"{name}: {op.get('path')} does not exist on this record.", field=f"{name}.path") from None
    return doc


# --------------------------------------------------------------------------- cards
def _luhn(number: str) -> bool:
    total = 0
    for position, char in enumerate(reversed(number)):
        digit = int(char)
        if position % 2:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


def _brand(number: str) -> str:
    if number.startswith("4"):
        return "VISA"
    if number[:2] in ("34", "37"):
        return "AMEX"
    if 51 <= int(number[:2]) <= 55 or 2221 <= int(number[:4]) <= 2720:
        return "MASTERCARD"
    if number.startswith(("6011", "65")):
        return "DISCOVER"
    if number.startswith("35"):
        return "JCB"
    return "UNKNOWN"


def _card(tk, card: Any, field: str) -> dict[str, Any]:
    """Check a card and return the only parts that are ever stored: last four digits, brand, expiry, name, billing address."""
    if not isinstance(card, dict):
        raise validation_error(f"{field} must be an object with number and expiry.", field=field)
    number = str(card.get("number") or "")
    if not re.fullmatch(r"\d{13,19}", number) or not _luhn(number):
        raise validation_error(f"{field}.number is not a valid card number.", field=f"{field}.number")
    expiry = str(card.get("expiry") or "")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", expiry):
        raise validation_error(f"{field}.expiry must be a year and month such as 2027-12.", field=f"{field}.expiry")
    if expiry < tk.ctx.now().strftime("%Y-%m"):
        raise validation_error("The card has expired.", field=f"{field}.expiry", expiry=expiry)
    code = card.get("security_code")
    if code is not None and not re.fullmatch(r"\d{3,4}", str(code)):
        raise validation_error(f"{field}.security_code must have three or four digits.", field=f"{field}.security_code")
    kept: dict[str, Any] = {"last_digits": number[-4:], "brand": card.get("brand") or _brand(number), "expiry": expiry}
    if card.get("name"):
        kept["name"] = card["name"]
    if card.get("billing_address"):
        kept["billing_address"] = card["billing_address"]
    return kept


def _one_source(payment_source: Any, field: str, kinds: tuple[str, ...]) -> tuple[str, Any]:
    """The single kind of payment source the caller chose."""
    if not isinstance(payment_source, dict):
        raise validation_error(f"{field} must be an object.", field=field)
    given = [kind for kind in payment_source if payment_source[kind] is not None]
    if len(given) != 1 or given[0] not in kinds:
        raise validation_error(f"{field} must hold exactly one of: {', '.join(kinds)}.", field=field, allowed=list(kinds))
    return given[0], payment_source[given[0]]


def _sca_always(card: dict) -> bool:
    methods = (
        card.get("verification_method"),
        ((card.get("attributes") or {}).get("verification") or {}).get("method"),
        (card.get("attributes") or {}).get("method"),
        (card.get("experience_context") or {}).get("verification_method"),
    )
    return "SCA_ALWAYS" in methods


# --------------------------------------------------------------------------- vault
def _customer(row: dict) -> dict[str, Any] | None:
    customer = {key: row.get(column) for key, column in (("id", "customer_id"), ("merchant_customer_id", "merchant_customer_id")) if row.get(column)}
    return customer or None


def _setup_token(tk, token_id: Any) -> dict:
    row = tk.get("vault_setup_tokens", token_id)
    if row is None:
        raise not_found("setup token", token_id)
    return row


def _setup_token_view(row: dict) -> dict[str, Any]:
    links = [_link(f"/v3/vault/setup-tokens/{row['id']}")]
    if row["status"] == "PAYER_ACTION_REQUIRED":
        links.append(_link(row.get("approval_url") or APPROVAL_URL + row["id"], "approve"))
    elif row["status"] == "APPROVED" and not row.get("converted_to_payment_token"):
        links.append(_link("/v3/vault/payment-tokens", "confirm", "POST"))
    return {
        "id": row["id"],
        "status": row["status"],
        "customer": _customer(row),
        "payment_source": {row["payment_source_type"]: _j(row.get("payment_source_data"), {})},
        "verification_method": row.get("verification_method"),
        "approved_at": _iso(row.get("approved_at")),
        "expires_at": _iso(row.get("expires_at")),
        "converted_to_payment_token": bool(row.get("converted_to_payment_token")),
        "payment_token_id": row.get("payment_token_id"),
        "create_time": _iso(row.get("created_at")),
        "update_time": _iso(row.get("updated_at")),
        "links": links,
    }


def _payment_token(tk, token_id: Any) -> dict:
    row = tk.get("vault_payment_tokens", token_id)
    if row is None or not row.get("is_active"):
        raise not_found("payment token", token_id)
    return row


def _payment_token_view(row: dict) -> dict[str, Any]:
    return {
        "id": row["id"],
        "customer": _customer(row),
        "payment_source": {row["payment_source_type"]: _j(row.get("payment_source_data"), {})},
        "is_primary": bool(row.get("is_primary")),
        "is_active": bool(row.get("is_active")),
        "usage_count": row.get("usage_count") or 0,
        "last_used_at": _iso(row.get("last_used_at")),
        "setup_token_id": row.get("setup_token_id"),
        "create_time": _iso(row.get("created_at")),
        "links": [_link(f"/v3/vault/payment-tokens/{row['id']}"), _link(f"/v3/vault/payment-tokens/{row['id']}", "delete", "DELETE")],
    }


def _customer_args(tk, customer: Any) -> tuple[str, str | None]:
    customer = customer or {}
    if not isinstance(customer, dict):
        raise validation_error("customer must be an object.", field="customer")
    return customer.get("id") or _uid(tk, "vault_setup_tokens", "customer_id", 12, "customer_", alphabet=DIGITS), customer.get("merchant_customer_id")


def paypal_create_vault_setup_token(tk, payment_source, customer=None):
    kind, source = _one_source(payment_source, "payment_source", ("card", "paypal", "venmo", "token"))
    verification = None
    if kind == "token":
        if not isinstance(source, dict) or source.get("type") != "SETUP_TOKEN":
            raise validation_error("payment_source.token.type must be SETUP_TOKEN.", field="payment_source.token.type")
        original = _setup_token(tk, source.get("id"))
        kind, data, verification = original["payment_source_type"], _j(original.get("payment_source_data"), {}), original.get("verification_method")
        approved = original["status"] == "APPROVED"
    elif kind == "card":
        data = _card(tk, source, "payment_source.card")
        verification = "SCA_ALWAYS" if _sca_always(source) else source.get("verification_method") or ((source.get("attributes") or {}).get("verification") or {}).get("method")
        approved = verification != "SCA_ALWAYS"
    else:
        if not isinstance(source, dict):
            raise validation_error(f"payment_source.{kind} must be an object.", field=f"payment_source.{kind}")
        data, approved = source, False  # a wallet has to be approved by its owner, and there is no buyer here
    customer_id, merchant_customer_id = _customer_args(tk, customer)
    token_id = _uid(tk, "vault_setup_tokens", "id", 17)
    row = tk.insert(
        "vault_setup_tokens",
        {
            "id": token_id,
            "tenant_id": _tenant(tk, "vault_setup_tokens", "tenant_id"),
            "payment_source_type": kind,
            "payment_source_data": data,
            "customer_id": customer_id,
            "merchant_customer_id": merchant_customer_id,
            "status": "APPROVED" if approved else "PAYER_ACTION_REQUIRED",
            "approval_url": None if approved else APPROVAL_URL + token_id,
            "approved_at": tk.now("vault_setup_tokens", "approved_at") if approved else None,
            "verification_method": verification,
            "converted_to_payment_token": 0,
            "expires_at": tk.now("vault_setup_tokens", "expires_at", shift=timedelta(days=3)),
        },
    )
    return _setup_token_view(row)


def get_vault_setup_token(tk, id):  # noqa: A002 - the tool's parameter is called "id"
    return _setup_token_view(_setup_token(tk, id))


def create_vault_payment_token(tk, payment_source, customer=None, request_id=None):
    kind, source = _one_source(payment_source, "payment_source", ("card", "token"))
    setup = None
    if kind == "token":
        if not isinstance(source, dict) or source.get("type") != "SETUP_TOKEN":
            raise validation_error("payment_source.token.type must be SETUP_TOKEN.", field="payment_source.token.type")
        setup = _setup_token(tk, source.get("id"))
        if setup.get("converted_to_payment_token"):
            raise conflict("This setup token has already been turned into a payment token.", setup_token_id=setup["id"], payment_token_id=setup.get("payment_token_id"))
        expires = _parse(setup.get("expires_at"))
        if expires is not None and expires < tk.ctx.now():
            raise invalid_transition("This setup token has expired.", setup_token_id=setup["id"], expires_at=_iso(setup["expires_at"]))
        if setup["status"] != "APPROVED":
            raise invalid_transition(
                f"Only an APPROVED setup token can become a payment token; this one is {setup['status']}.", setup_token_id=setup["id"], status=setup["status"], allowed=["APPROVED"]
            )
        kind, data = setup["payment_source_type"], _j(setup.get("payment_source_data"), {})
        given = customer or {}
        customer_id = setup.get("customer_id") or given.get("id") or _customer_args(tk, None)[0]
        merchant_customer_id = setup.get("merchant_customer_id") or given.get("merchant_customer_id")
    else:
        data = _card(tk, source, "payment_source.card")
        customer_id, merchant_customer_id = _customer_args(tk, customer)
    has_other = tk.count("vault_payment_tokens", {"customer_id": customer_id, "is_active": 1}) > 0
    row = tk.insert(
        "vault_payment_tokens",
        {
            "id": _uid(tk, "vault_payment_tokens", "id", 12, "PMT-", group=4),
            "tenant_id": _tenant(tk, "vault_payment_tokens", "tenant_id"),
            "setup_token_id": setup["id"] if setup else None,
            "payment_source_type": kind,
            "payment_source_data": data,
            "customer_id": customer_id,
            "merchant_customer_id": merchant_customer_id,
            "is_primary": 0 if has_other else 1,
            "is_active": 1,
            "usage_count": 0,
        },
    )
    if setup:
        tk.update("vault_setup_tokens", setup["id"], {"converted_to_payment_token": 1, "payment_token_id": row["id"]})
    return _payment_token_view(row)


def get_vault_payment_token(tk, id):  # noqa: A002
    return _payment_token_view(_payment_token(tk, id))


def list_vault_payment_tokens(tk, customer_id, page=None, page_size=None, total_required=None):
    rows = tk.find("vault_payment_tokens", {"customer_id": _text(customer_id, "customer_id"), "is_active": 1}, order="is_primary DESC, created_at, id")
    shown, totals = _page(rows, page, page_size, total_required, default=5, most=5)
    return {"customer": {"id": customer_id}, "payment_tokens": [_payment_token_view(row) for row in shown], **totals, "links": [_link(f"/v3/vault/payment-tokens?customer_id={customer_id}")]}


def delete_vault_payment_token(tk, id):  # noqa: A002
    row = _payment_token(tk, id)
    tk.update("vault_payment_tokens", row["id"], {"is_active": 0, "is_primary": 0})
    if row.get("is_primary"):  # the customer's oldest remaining token becomes the primary one
        others = tk.find("vault_payment_tokens", {"customer_id": row["customer_id"], "is_active": 1}, order="created_at, id", limit=1)
        if others:
            tk.update("vault_payment_tokens", others[0]["id"], {"is_primary": 1})
    return {"id": row["id"], "deleted": True}


# --------------------------------------------------------------------------- catalog products
def _product(tk, product_id: Any) -> dict:
    row = tk.get("products", product_id)
    if row is None:
        raise not_found("product", product_id)
    return row


def _product_view(row: dict, brief: bool = False) -> dict[str, Any]:
    links = [_link(f"/v1/catalogs/products/{row['id']}"), _link(f"/v1/catalogs/products/{row['id']}", "edit", "PATCH")]
    if brief:
        return {"id": row["id"], "name": row["name"], "description": row.get("description"), "create_time": _iso(row.get("create_time")), "links": links[:1]}
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row.get("description"),
        "type": row["type"],
        "category": row.get("category"),
        "image_url": row.get("image_url"),
        "home_url": row.get("home_url"),
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "links": links,
    }


def _url(value: Any, field: str, *, https: bool = False, most: int = 2000) -> str | None:
    if value is None:
        return None
    text = _text(value, field, most=most)
    if not re.fullmatch(r"https://\S+" if https else r"https?://\S+", text or ""):
        raise validation_error(f"{field} must be a{'n https' if https else ' web'} address such as https://example.com/page.", field=field)
    return text


def paypal_create_product(tk, name, type, description=None, category=None, image_url=None, home_url=None, id=None, paypal_request_id=None):  # noqa: A002
    if id is not None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,50}", str(id)):
            raise validation_error("id must have 6 to 50 letters, digits, dashes or underscores.", field="id")
        if tk.get("products", id) is not None:
            raise conflict(f"A product with id {id} already exists.", id=id)
    row = tk.insert(
        "products",
        {
            "id": id or _uid(tk, "products", "id", 17, "PROD-"),
            "name": _text(name, "name", most=127),
            "description": _text(description, "description", most=256, required=False),
            "type": type,
            "category": category,
            "image_url": _url(image_url, "image_url"),
            "home_url": _url(home_url, "home_url"),
        },
    )
    return _product_view(row)


def paypal_get_product(tk, product_id):
    return _product_view(_product(tk, product_id))


def paypal_list_products(tk, page=None, page_size=None, total_required=None):
    rows = tk.find("products", order="create_time, id")
    shown, totals = _page(rows, page, page_size, total_required, default=20, most=20)
    return {"products": [_product_view(row, brief=True) for row in shown], **totals, "links": [_link("/v1/catalogs/products")]}


def paypal_update_product(tk, product_id, patch_operations):
    row = _product(tk, product_id)
    paths = ("/description", "/category", "/image_url", "/home_url")
    changed = _patch({name[1:]: row.get(name[1:]) for name in paths}, patch_operations, paths, "patch_operations")
    for name in ("description", "category", "image_url", "home_url"):
        if changed.get(name) is not None and not isinstance(changed[name], str):
            raise validation_error(f"{name} must be text.", field=name)
    if changed.get("category") is not None and not re.fullmatch(r"[A-Z0-9_]+", changed["category"]):
        raise validation_error("category must be one of PayPal's category codes, for example SOFTWARE.", field="category")
    values = {
        "description": _text(changed.get("description"), "description", most=256, required=False),
        "category": changed.get("category"),
        "image_url": _url(changed.get("image_url"), "image_url"),
        "home_url": _url(changed.get("home_url"), "home_url"),
    }
    return _product_view(tk.update("products", row["id"], values))


# --------------------------------------------------------------------------- web experience profiles
def _profile(tk, profile_id: Any) -> dict:
    row = tk.get("web_profiles", profile_id)
    if row is None:
        raise not_found("web profile", profile_id)
    return row


def _profile_view(row: dict) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "temporary": bool(row.get("temporary")),
        "flow_config": _j(row.get("flow_config")),
        "input_fields": _j(row.get("input_fields")),
        "presentation": _j(row.get("presentation")),
        "create_time": _iso(row.get("created_at")),
    }


def _profile_values(tk, name: Any, temporary: Any, flow_config: Any, input_fields: Any, presentation: Any, *, skip: str | None = None) -> dict[str, Any]:
    name = _text(name, "name", most=50)
    for other in tk.find("web_profiles", {"name": name}):
        if other["id"] != skip:
            raise conflict(f"A web profile named {name!r} already exists.", name=name, id=other["id"])
    if temporary is not None and not isinstance(temporary, bool):
        raise validation_error("temporary must be true or false.", field="temporary")
    for label, value in (("flow_config", flow_config), ("input_fields", input_fields), ("presentation", presentation)):
        if value is not None and not isinstance(value, dict):
            raise validation_error(f"{label} must be an object.", field=label)
    flow, inputs = flow_config or {}, input_fields or {}
    if flow.get("landing_page_type") is not None and str(flow["landing_page_type"]).lower() not in ("login", "billing"):
        raise validation_error("flow_config.landing_page_type must be login or billing.", field="flow_config.landing_page_type")
    if flow.get("user_action") is not None and flow["user_action"] not in ("continue", "commit"):
        raise validation_error("flow_config.user_action must be continue or commit.", field="flow_config.user_action")
    if inputs.get("no_shipping") is not None and inputs["no_shipping"] not in (0, 1, 2):
        raise validation_error("input_fields.no_shipping must be 0, 1 or 2.", field="input_fields.no_shipping")
    if inputs.get("address_override") is not None and inputs["address_override"] not in (0, 1):
        raise validation_error("input_fields.address_override must be 0 or 1.", field="input_fields.address_override")
    return {"name": name, "temporary": bool(temporary), "flow_config": flow_config, "input_fields": input_fields, "presentation": presentation}


def create_web_profile(tk, name, temporary=None, flow_config=None, input_fields=None, presentation=None):
    values = _profile_values(tk, name, temporary, flow_config, input_fields, presentation)
    return _profile_view(tk.insert("web_profiles", {"id": _uid(tk, "web_profiles", "id", 16, "XP-", group=4), **values}))


def list_web_profiles(tk):
    return {"web_profiles": [_profile_view(row) for row in tk.find("web_profiles", order="created_at DESC, id", limit=20)]}


def get_web_profile(tk, profile_id):
    return _profile_view(_profile(tk, profile_id))


def update_web_profile(tk, profile_id, name, temporary=None, flow_config=None, input_fields=None, presentation=None):
    row = _profile(tk, profile_id)
    return _profile_view(tk.update("web_profiles", row["id"], _profile_values(tk, name, temporary, flow_config, input_fields, presentation, skip=row["id"])))


def patch_web_profile(tk, profile_id, operations):
    row = _profile(tk, profile_id)
    current = {key: value for key, value in _profile_view(row).items() if key not in ("id", "create_time")}
    changed = _patch(current, operations, ("/name", "/temporary", "/flow_config", "/input_fields", "/presentation"), "operations")
    values = _profile_values(tk, changed.get("name"), changed.get("temporary"), changed.get("flow_config"), changed.get("input_fields"), changed.get("presentation"), skip=row["id"])
    return _profile_view(tk.update("web_profiles", row["id"], values))


def delete_web_profile(tk, profile_id):
    row = _profile(tk, profile_id)
    tk.delete("web_profiles", {"id": row["id"]})
    return {"id": row["id"], "deleted": True}


# --------------------------------------------------------------------------- shipment trackers (shared by orders and the tracking tools)
TRACKER_STATUSES = ("SHIPPED", "ON_HOLD", "IN_TRANSIT", "DROPPED_OFF", "SHIPMENT_CREATED", "LOCAL_PICKUP", "DELIVERED", "CANCELLED")


def _tracker_id(row: dict) -> str:
    return f"{row['transaction_id']}-{row['tracking_number']}" if row.get("tracking_number") else row["transaction_id"]


def _tracker_view(row: dict) -> dict[str, Any]:
    return {
        "id": _tracker_id(row),
        "transaction_id": row["transaction_id"],
        "tracking_number": row.get("tracking_number"),
        "tracking_number_type": row.get("tracking_number_type"),
        "status": row["status"],
        "carrier": row.get("carrier"),
        "shipment_date": row.get("shipment_date"),
        "quantity": row.get("quantity"),
        "notify_buyer": bool(row.get("notify_buyer")),
        "shipment_direction": row.get("shipment_direction"),
        "shipment_uploader": row.get("shipment_uploader"),
        "tracking_url": row.get("tracking_url"),
        "account_id": row.get("account_id"),
        "create_time": _iso(row.get("created_at")),
        "update_time": _iso(row.get("updated_at")),
        "links": [_link(f"/v1/shipping/trackers/{_tracker_id(row)}"), _link(f"/v1/shipping/trackers/{_tracker_id(row)}", "replace", "PUT")],
    }


def _find_tracker(tk, tracker_id: Any, *, by_number: bool = False) -> dict | None:
    """A tracker by ``<transaction id>-<tracking number>`` or by transaction id alone (optionally by tracking number alone)."""
    text = str(tracker_id or "").strip()
    row = tk.get("shipping_trackers", text) if text else None
    if row is None:
        for cut in reversed([index for index, char in enumerate(text) if char == "-"]):
            candidate = tk.get("shipping_trackers", text[:cut])
            if candidate is not None and str(candidate.get("tracking_number") or "") == text[cut + 1 :]:
                row = candidate
                break
    if row is None and by_number and text:
        row = tk.first("shipping_trackers", {"tracking_number": text})
    return row if row is not None and not row.get("deleted") else None


def _tracker_event(tk, row: dict, old: Any, new: Any, description: str) -> None:
    tk.insert(
        "tracking_events",
        {
            "merchant_id": row.get("merchant_id"),
            "transaction_id": row["transaction_id"],
            "event_type": "STATUS_CHANGE",
            "old_value": old,
            "new_value": new,
            "event_description": description,
            "triggered_by": "merchant",
            "event_time": tk.now("tracking_events", "event_time"),
        },
    )


def _carrier(carrier: Any, carrier_name_other: Any, tracking_number: Any) -> Any:
    """The carrier to store. A carrier given by name (``OTHER`` + ``carrier_name_other``) is stored under that name."""
    if carrier == "OTHER" and not carrier_name_other:
        raise validation_error("carrier_name_other is required when carrier is OTHER.", field="carrier_name_other")
    if carrier in (None, "", "OTHER"):
        carrier = _text(carrier_name_other, "carrier_name_other", most=64, required=False) or carrier or None
    if tracking_number and not carrier:
        raise validation_error("carrier is required when a tracking number is given.", field="carrier")
    return carrier


def _tracking_number(value: Any, field: str = "tracking_number") -> str | None:
    text = _text(value, field, most=64, required=False)
    if text is not None and (not re.fullmatch(r"[\x20-\x7e]+", text) or "://" in text or "@" in text):
        raise validation_error(f"{field} may hold plain letters, digits and punctuation only: no web address and no e-mail address.", field=field)
    return text


def _new_tracker(tk, transaction_id: Any, values: dict[str, Any], description: str = "Tracking information added") -> dict:
    """Store the (single) tracker of a transaction."""
    transaction_id = _text(transaction_id, "transaction_id", most=50)
    if values.get("status") not in TRACKER_STATUSES:
        raise validation_error(f"status must be one of {', '.join(TRACKER_STATUSES)}.", field="status", allowed=list(TRACKER_STATUSES))
    if values.get("shipment_date") is not None:
        values["shipment_date"] = _day(str(values["shipment_date"])[:10], "shipment_date").isoformat()
    else:
        values["shipment_date"] = tk.today()
    existing = tk.get("shipping_trackers", transaction_id)
    if existing is not None and not existing.get("deleted"):
        raise conflict(
            f"Transaction {transaction_id} already has tracking information ({_tracker_id(existing)}); update that tracker instead.", transaction_id=transaction_id, tracker_id=_tracker_id(existing)
        )
    row = {
        "merchant_id": _tenant(tk, "shipping_trackers", "merchant_id"), "tracking_number": None, "tracking_number_type": "CARRIER_PROVIDED", "carrier": None, "quantity": 1,
        "notify_buyer": 0, "shipment_direction": "FORWARD", "shipment_uploader": "MERCHANT", "account_id": None, "tracking_url": None, "deleted": 0,
    }  # fmt: skip
    row.update({key: value for key, value in values.items() if value is not None})
    if not row["tracking_number"]:
        row["tracking_number_type"] = None
    stored = tk.update("shipping_trackers", transaction_id, row) if existing is not None else tk.insert("shipping_trackers", {"transaction_id": transaction_id, **row})
    _tracker_event(tk, stored, None, stored["status"], description)
    return stored


def _set_tracker_status(tk, row: dict, status: Any) -> dict:
    if status not in TRACKER_STATUSES:
        raise validation_error(f"status must be one of {', '.join(TRACKER_STATUSES)}.", field="status", allowed=list(TRACKER_STATUSES))
    if status == row["status"]:
        return row
    updated = tk.update("shipping_trackers", row["transaction_id"], {"status": status})
    _tracker_event(tk, updated, row["status"], status, "Tracking cancelled" if status == "CANCELLED" else f"Status changed to {status}")
    return updated


def _open_tracker(row: dict) -> None:
    if row["status"] == "CANCELLED":
        raise invalid_transition("This tracker has been cancelled and cannot be changed any more.", tracker_id=_tracker_id(row), status="CANCELLED")


# --------------------------------------------------------------------------- payments: authorizations, captures, refunds
def _payment_order(tk, payment_id: Any) -> str | None:
    link = tk.get("order_payments", payment_id)
    return link["order_id"] if link else None


def _captured(tk, authorization_id: Any) -> Decimal:
    return sum((_num(row["amount_value"]) for row in tk.find("authorization_captures", {"authorization_id": authorization_id})), Decimal(0))


def _refunded(tk, capture_id: Any) -> Decimal:
    return sum((_num(row["amount_value"]) for row in tk.find("capture_refunds", {"capture_id": capture_id}) if row["status"] != "CANCELLED"), Decimal(0))


def _authorization(tk, authorization_id: Any) -> dict:
    row = tk.get("payment_authorizations", authorization_id)
    if row is None:
        raise not_found("authorization", authorization_id)
    return row


def _authorization_view(tk, row: dict) -> dict[str, Any]:
    base = f"/v2/payments/authorizations/{row['id']}"
    links = [_link(base)]
    if row["status"] in ("CREATED", "PARTIALLY_CAPTURED"):
        links += [_link(base + "/capture", "capture", "POST"), _link(base + "/void", "void", "POST")]
    if row["status"] == "CREATED":
        links.append(_link(base + "/reauthorize", "reauthorize", "POST"))
    return {
        "id": row["id"],
        "status": row["status"],
        "amount": _amt(row["amount_value"], row["amount_currency_code"]),
        "captured_amount": _amt(_captured(tk, row["id"]), row["amount_currency_code"]),
        "invoice_id": row.get("invoice_id"),
        "custom_id": row.get("custom_id"),
        "order_id": _payment_order(tk, row["id"]),
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "links": links,
    }


def _capture(tk, capture_id: Any) -> dict:
    row = tk.get("authorization_captures", capture_id)
    if row is None:
        raise not_found("captured payment", capture_id)
    return row


def _capture_view(tk, row: dict) -> dict[str, Any]:
    base = f"/v2/payments/captures/{row['id']}"
    links = [_link(base)]
    if row["status"] in ("COMPLETED", "PARTIALLY_REFUNDED"):
        links.append(_link(base + "/refund", "refund", "POST"))
    if row.get("authorization_id"):
        links.append(_link(f"/v2/payments/authorizations/{row['authorization_id']}", "up"))
    return {
        "id": row["id"],
        "status": row["status"],
        "amount": _amt(row["amount_value"], row["amount_currency_code"]),
        "refunded_amount": _amt(_refunded(tk, row["id"]), row["amount_currency_code"]),
        "final_capture": bool(row.get("final_capture")),
        "authorization_id": row.get("authorization_id"),
        "order_id": _payment_order(tk, row["id"]) or (_payment_order(tk, row["authorization_id"]) if row.get("authorization_id") else None),
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "links": links,
    }


def _refund_view(row: dict) -> dict[str, Any]:
    return {
        "id": row["id"],
        "status": row["status"],
        "amount": _amt(row["amount_value"], row["amount_currency_code"]),
        "invoice_id": row.get("invoice_id"),
        "note_to_payer": row.get("note_to_payer"),
        "capture_id": row["capture_id"],
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "links": [_link(f"/v2/payments/refunds/{row['id']}"), _link(f"/v2/payments/captures/{row['capture_id']}", "up")],
    }


def _new_capture(tk, currency: str, value: Decimal, final: bool, authorization_id: Any = None) -> dict:
    return tk.insert(
        "authorization_captures",
        {
            "id": _uid(tk, "authorization_captures", "id", 17),
            "authorization_id": authorization_id,
            "status": "COMPLETED",
            "amount_currency_code": currency,
            "amount_value": _fmt(value),
            "final_capture": 1 if final else 0,
        },
    )


def get_authorization(tk, authorization_id):
    return _authorization_view(tk, _authorization(tk, authorization_id))


def capture_authorization(tk, authorization_id, amount=None, invoice_id=None, final_capture=None, note_to_payer=None, soft_descriptor=None, payment_instruction=None):
    row = _authorization(tk, authorization_id)
    if row["status"] not in ("CREATED", "PARTIALLY_CAPTURED"):
        raise invalid_transition(
            f"Only a CREATED or PARTIALLY_CAPTURED authorization can be captured; this one is {row['status']}.",
            authorization_id=row["id"], status=row["status"], allowed=["CREATED", "PARTIALLY_CAPTURED"],
        )  # fmt: skip
    currency = row["amount_currency_code"]
    remaining = _num(row["amount_value"]) - _captured(tk, row["id"])
    value = remaining if amount is None else _money(amount, "amount", currency=currency)[0]
    if value <= 0 or value > remaining:
        raise validation_error(
            f"Only {_fmt(remaining)} {currency} of this authorization is still uncaptured.", field="amount.value", remaining=_fmt(remaining), currency_code=currency
        )
    _text(note_to_payer, "note_to_payer", most=255, required=False)
    _text(soft_descriptor, "soft_descriptor", most=22, required=False)
    final = bool(final_capture) or value == remaining
    capture = _new_capture(tk, currency, value, final, row["id"])
    changes: dict[str, Any] = {"status": "CAPTURED" if final else "PARTIALLY_CAPTURED"}
    if invoice_id is not None:
        changes["invoice_id"] = _text(invoice_id, "invoice_id", most=127)
    tk.update("payment_authorizations", row["id"], changes)
    return _capture_view(tk, capture)


def reauthorize_payment(tk, authorization_id, amount=None):
    row = _authorization(tk, authorization_id)
    if row["status"] != "CREATED":
        raise invalid_transition(
            f"Only a CREATED authorization can be reauthorized; this one is {row['status']}.", authorization_id=row["id"], status=row["status"], allowed=["CREATED"]
        )
    currency, current = row["amount_currency_code"], _num(row["amount_value"])
    value = current if amount is None else _money(amount, "amount", currency=currency)[0]
    ceiling = (current * Decimal("1.15")).quantize(CENT, rounding=ROUND_HALF_UP)
    if value > ceiling:
        raise validation_error(
            f"A reauthorization can be at most 115% of the authorized amount ({_fmt(ceiling)} {currency}).", field="amount.value", maximum=_fmt(ceiling), currency_code=currency
        )
    updated = tk.update("payment_authorizations", row["id"], {"amount_value": _fmt(value), "update_time": tk.now("payment_authorizations", "update_time")})
    return _authorization_view(tk, updated)


def void_authorization(tk, authorization_id):
    row = _authorization(tk, authorization_id)
    if row["status"] not in ("CREATED", "PARTIALLY_CAPTURED"):
        raise invalid_transition(
            f"A {row['status']} authorization cannot be voided.", authorization_id=row["id"], status=row["status"], allowed=["CREATED", "PARTIALLY_CAPTURED"]
        )
    return _authorization_view(tk, tk.update("payment_authorizations", row["id"], {"status": "VOIDED"}))


def get_capture_details(tk, capture_id):
    return _capture_view(tk, _capture(tk, capture_id))


def refund_captured_payment(tk, capture_id, amount=None, invoice_id=None, note_to_payer=None):
    capture = _capture(tk, capture_id)
    if capture["status"] not in ("COMPLETED", "PARTIALLY_REFUNDED"):
        raise invalid_transition(
            f"A {capture['status']} capture cannot be refunded.", capture_id=capture["id"], status=capture["status"], allowed=["COMPLETED", "PARTIALLY_REFUNDED"]
        )
    currency = capture["amount_currency_code"]
    remaining = _num(capture["amount_value"]) - _refunded(tk, capture["id"])
    value = remaining if amount is None else _money(amount, "amount", currency=currency)[0]
    if value <= 0 or value > remaining:
        raise validation_error(f"Only {_fmt(remaining)} {currency} of this capture can still be refunded.", field="amount.value", refundable=_fmt(remaining), currency_code=currency)
    refund = tk.insert(
        "capture_refunds",
        {
            "id": _uid(tk, "capture_refunds", "id", 17),
            "capture_id": capture["id"],
            "status": "COMPLETED",
            "amount_currency_code": currency,
            "amount_value": _fmt(value),
            "invoice_id": _text(invoice_id, "invoice_id", most=127, required=False),
            "note_to_payer": _text(note_to_payer, "note_to_payer", most=255, required=False),
        },
    )
    tk.update("authorization_captures", capture["id"], {"status": "REFUNDED" if value == remaining else "PARTIALLY_REFUNDED"})
    return _refund_view(refund)


def get_refund_details(tk, refund_id):
    row = tk.get("capture_refunds", refund_id)
    if row is None:
        raise not_found("refund", refund_id)
    return _refund_view(row)


# --------------------------------------------------------------------------- checkout orders
UNIT_PATH = re.compile(r"^/purchase_units/@reference_id=='([^']*)'/(.+)$")
UNIT_FIELDS = "amount, description, custom_id, invoice_id, soft_descriptor, items, shipping/name, shipping/address, payee/email_address"


def _order(tk, order_id: Any) -> dict:
    row = tk.get("orders", order_id)
    if row is None:
        raise not_found("order", order_id)
    return row


def _units(tk, order_id: Any) -> list[dict]:
    return tk.find("purchase_units", {"order_id": order_id}, order="rowid")


def _unit_captures(tk, unit_id: Any) -> list[dict]:
    """Captures made directly on a purchase unit and captures of its authorizations."""
    found: list[dict] = []
    for link in tk.find("order_payments", {"purchase_unit_id": unit_id}, order="created_at, payment_id"):
        if link["payment_type"] == "CAPTURE":
            capture = tk.get("authorization_captures", link["payment_id"])
            found += [capture] if capture else []
        else:
            found += tk.find("authorization_captures", {"authorization_id": link["payment_id"]}, order="create_time, id")
    return found


def _unit_view(tk, unit: dict) -> dict[str, Any]:
    currency = unit.get("currency_code") or "USD"
    amount: dict[str, Any] = {"currency_code": currency, "value": _fmt(unit.get("value"))}
    if _j(unit.get("amount_breakdown")):
        amount["breakdown"] = _j(unit["amount_breakdown"])
    view: dict[str, Any] = {
        "reference_id": unit.get("reference_id"),
        "description": unit.get("description"),
        "custom_id": unit.get("custom_id"),
        "invoice_id": unit.get("invoice_id"),
        "soft_descriptor": unit.get("soft_descriptor"),
        "amount": amount,
        "payee": _j(unit.get("payee")),
    }
    items = tk.find("order_items", {"purchase_unit_id": unit["id"]}, order="position")
    if items:
        view["items"] = [
            {
                "name": item["name"],
                "quantity": item["quantity"],
                "unit_amount": _amt(item["unit_amount_value"], item["unit_amount_currency"]),
                "description": item.get("description"),
                "sku": item.get("sku"),
                "category": item.get("category"),
            }
            for item in items
        ]
    shipping = {key: value for key, value in (("name", _j(unit.get("shipping_name"))), ("address", _j(unit.get("shipping_address")))) if value}
    captures = _unit_captures(tk, unit["id"])
    trackers = [row for row in (_find_tracker(tk, capture["id"]) for capture in captures) if row]
    if trackers:
        shipping["trackers"] = [_tracker_view(row) for row in trackers]
    if shipping:
        view["shipping"] = shipping
    authorizations = [tk.get("payment_authorizations", link["payment_id"]) for link in tk.find("order_payments", {"purchase_unit_id": unit["id"], "payment_type": "AUTHORIZATION"})]
    refunds = [refund for capture in captures for refund in tk.find("capture_refunds", {"capture_id": capture["id"]}, order="create_time, id")]
    payments = {
        "authorizations": [_authorization_view(tk, row) for row in authorizations if row],
        "captures": [_capture_view(tk, row) for row in captures],
        "refunds": [_refund_view(row) for row in refunds],
    }
    if any(payments.values()):
        view["payments"] = {key: value for key, value in payments.items() if value}
    return view


def _payer_view(row: dict | None) -> dict[str, Any] | None:
    if row is None:
        return None
    name = {key: row.get(column) for key, column in (("prefix", "name_prefix"), ("given_name", "given_name"), ("middle_name", "middle_name"), ("surname", "surname"), ("suffix", "name_suffix"), ("full_name", "full_name")) if row.get(column)}  # fmt: skip
    view: dict[str, Any] = {"email_address": row.get("email_address"), "payer_id": row.get("payer_id"), "name": name or None, "address": _j(row.get("address"))}
    if row.get("phone_national_number"):
        number = {key: row.get(column) for key, column in (("country_code", "phone_country_code"), ("national_number", "phone_national_number"), ("extension_number", "phone_extension")) if row.get(column)}  # fmt: skip
        view["phone"] = {"phone_type": row.get("phone_type") if row.get("phone_type") not in (None, "None") else None, "phone_number": number}
    return view


def _order_view(tk, order: dict) -> dict[str, Any]:
    source = tk.get("order_payment_sources", order["id"])
    base = f"/v2/checkout/orders/{order['id']}"
    links = [_link(base)]
    if order["status"] in ("CREATED", "APPROVED"):
        links.append(_link(base, "update", "PATCH"))
    if order["status"] in ("CREATED", "PAYER_ACTION_REQUIRED"):
        links.append(_link(f"https://www.sandbox.paypal.com/checkoutnow?token={order['id']}", "payer-action"))
    if order["status"] == "APPROVED":
        verb = "authorize" if order["intent"] == "AUTHORIZE" else "capture"
        links.append(_link(f"{base}/{verb}", verb, "POST"))
    return {
        "id": order["id"],
        "status": order["status"],
        "intent": order["intent"],
        "payment_source": {source["source_type"]: _j(source.get("source_data"), {})} if source else None,
        "purchase_units": [_unit_view(tk, unit) for unit in _units(tk, order["id"])],
        "payer": _payer_view(tk.first("payers", {"order_id": order["id"]})),
        "create_time": _iso(order.get("create_time")),
        "update_time": _iso(order.get("update_time")),
        "links": links,
    }


def _set_order_status(tk, order: dict, status: str) -> dict:
    if order["status"] == status:
        return order
    updated = tk.update("orders", order["id"], {"status": status})
    tk.insert(
        "order_status_history",
        {"id": _uid(tk, "order_status_history", "id", 16, alphabet=HEX), "order_id": order["id"], "status": status, "status_time": tk.now("order_status_history", "status_time")},
    )
    return updated


def _vault_token_of(tk, token_id: Any, field: str) -> dict:
    row = tk.get("vault_payment_tokens", token_id)
    if row is None or not row.get("is_active"):
        raise not_found("payment token", token_id, field=field)
    return row


def _store_source(tk, order: dict, payment_source: Any, field: str = "payment_source") -> dict:
    """Keep the order's payment source (a card only in masked form) and set APPROVED, or PAYER_ACTION_REQUIRED when it needs the buyer."""
    kind, source = _one_source(payment_source, field, ("card", "token", *BUYER_SOURCES))
    if kind == "card":
        data, needs_buyer = _card(tk, source, f"{field}.card"), _sca_always(source)
    elif not isinstance(source, dict):
        raise validation_error(f"{field}.{kind} must be an object.", field=f"{field}.{kind}")
    elif kind == "token":
        if source.get("type") != "PAYMENT_METHOD_TOKEN":
            raise validation_error(f"{field}.token.type must be PAYMENT_METHOD_TOKEN (a payment token from the vault).", field=f"{field}.token.type")
        _vault_token_of(tk, source.get("id"), f"{field}.token.id")
        data, needs_buyer = {"id": source["id"], "type": source["type"]}, False
    else:
        if source.get("vault_id"):
            _vault_token_of(tk, source["vault_id"], f"{field}.{kind}.vault_id")
        data, needs_buyer = source, not source.get("vault_id")
    values = {"source_type": kind, "source_data": data}
    if tk.get("order_payment_sources", order["id"]) is None:
        tk.insert("order_payment_sources", {"order_id": order["id"], **values})
    else:
        tk.update("order_payment_sources", order["id"], values)
    return _set_order_status(tk, order, "PAYER_ACTION_REQUIRED" if needs_buyer else "APPROVED")


def _approved(tk, order: dict, payment_source: Any, verb: str) -> dict:
    """The order, ready to be paid: APPROVED, if need be through a payment source given with this call."""
    if order["status"] in ("COMPLETED", "VOIDED"):
        raise invalid_transition(f"The order is {order['status']} and cannot be {verb}.", order_id=order["id"], status=order["status"], allowed=["APPROVED"])
    if payment_source is not None:
        order = _store_source(tk, order, payment_source)
    if order["status"] != "APPROVED":
        why = "it has no payment source yet" if order["status"] == "CREATED" else "its payment source needs the buyer's approval, and there is no buyer in this gym"
        raise invalid_transition(
            f"The order is {order['status']}: {why}. Give it a card or a vaulted payment token (confirm_payment_source, or payment_source on this call).",
            order_id=order["id"], status=order["status"], allowed=["APPROVED"],
        )  # fmt: skip
    return order


def _use_source(tk, order_id: Any) -> None:
    """A payment made with a vaulted token counts as one more use of that token."""
    source = tk.get("order_payment_sources", order_id)
    data = _j(source.get("source_data"), {}) if source else {}
    token_id = data.get("id") if source and source["source_type"] == "token" else data.get("vault_id")
    token = tk.get("vault_payment_tokens", token_id) if token_id else None
    if token:
        tk.update("vault_payment_tokens", token["id"], {"usage_count": int(token.get("usage_count") or 0) + 1, "last_used_at": tk.now("vault_payment_tokens", "last_used_at")})


def _link_payment(tk, order: dict, unit: dict, payment_id: str, kind: str) -> None:
    tk.insert("order_payments", {"payment_id": payment_id, "payment_type": kind, "order_id": order["id"], "purchase_unit_id": unit["id"]})


def _authorize_units(tk, order: dict) -> dict:
    for unit in _units(tk, order["id"]):
        row = tk.insert(
            "payment_authorizations",
            {
                "id": _uid(tk, "payment_authorizations", "id", 17),
                "status": "CREATED",
                "amount_currency_code": unit.get("currency_code") or "USD",
                "amount_value": _fmt(unit.get("value")),
                "invoice_id": unit.get("invoice_id"),
                "custom_id": unit.get("custom_id"),
            },
        )
        _link_payment(tk, order, unit, row["id"], "AUTHORIZATION")
    _use_source(tk, order["id"])
    return _set_order_status(tk, order, "COMPLETED")


def _unit_remaining(tk, unit: dict) -> Decimal:
    return _num(unit.get("value")) - sum((_num(capture["amount_value"]) for capture in _unit_captures(tk, unit["id"])), Decimal(0))


def _capture_units(tk, order: dict, amount: Any, final_capture: Any) -> dict:
    units = _units(tk, order["id"])
    final = True if final_capture is None else bool(final_capture)
    if amount is not None and len(units) != 1:
        raise validation_error("A partial amount can only be given for an order with a single purchase unit.", field="amount")
    everything = True
    for unit in units:
        currency, remaining = unit.get("currency_code") or "USD", _unit_remaining(tk, unit)
        value = remaining if amount is None else _money(amount, "amount", currency=currency)[0]
        if value > remaining or (amount is not None and value <= 0):
            raise validation_error(f"Only {_fmt(remaining)} {currency} of this order is still uncaptured.", field="amount.value", remaining=_fmt(remaining), currency_code=currency)
        if value > 0:
            capture = _new_capture(tk, currency, value, final or value == remaining)
            _link_payment(tk, order, unit, capture["id"], "CAPTURE")
        everything = everything and value == remaining
    _use_source(tk, order["id"])
    return _set_order_status(tk, order, "COMPLETED") if final or everything else order


def _unit_values(tk, unit: Any, field: str, *, skip: Any = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Checked column values of a purchase unit and of its items."""
    if not isinstance(unit, dict):
        raise validation_error(f"{field} must be an object.", field=field)
    value, currency = _money(unit.get("amount"), f"{field}.amount")
    breakdown, parts = unit["amount"].get("breakdown"), {}
    if breakdown is not None:
        if not isinstance(breakdown, dict):
            raise validation_error(f"{field}.amount.breakdown must be an object.", field=f"{field}.amount.breakdown")
        for name in ("item_total", "shipping", "tax_total"):
            if breakdown.get(name) is not None:
                parts[name] = _money(breakdown[name], f"{field}.amount.breakdown.{name}", currency=currency, zero=True)[0]
        if sum(parts.values(), Decimal(0)) != value:
            raise validation_error(
                f"{field}.amount.value must equal the breakdown's item_total + shipping + tax_total ({_fmt(sum(parts.values(), Decimal(0)))}).",
                field=f"{field}.amount.value", expected=_fmt(sum(parts.values(), Decimal(0))),
            )  # fmt: skip
    items, item_total = [], Decimal(0)
    for position, item in enumerate(unit.get("items") or []):
        name = f"{field}.items[{position}]"
        if not isinstance(item, dict):
            raise validation_error(f"{name} must be an object.", field=name)
        price = _money(item.get("unit_amount"), f"{name}.unit_amount", currency=currency, zero=True)[0]
        quantity = str(item.get("quantity") or "")
        if not re.fullmatch(r"[1-9]\d{0,9}", quantity):
            raise validation_error(f"{name}.quantity must be a whole number of 1 or more, given as text.", field=f"{name}.quantity")
        item_total += price * int(quantity)
        items.append(
            {
                "name": _text(item.get("name"), f"{name}.name", most=127),
                "description": _text(item.get("description"), f"{name}.description", most=127, required=False),
                "sku": item.get("sku"),
                "category": item.get("category"),
                "quantity": quantity,
                "unit_amount_value": _fmt(price),
                "unit_amount_currency": currency,
            }
        )
    if items and parts.get("item_total") != item_total:
        raise validation_error(
            f"{field}.amount.breakdown.item_total must be given and equal the items' total (quantity × unit_amount = {_fmt(item_total)}).",
            field=f"{field}.amount.breakdown.item_total", expected=_fmt(item_total),
        )  # fmt: skip
    invoice_id = _text(unit.get("invoice_id"), f"{field}.invoice_id", most=127, required=False)
    if invoice_id:
        for other in tk.find("purchase_units", {"invoice_id": invoice_id}):
            if other["id"] != skip:
                raise conflict(f"invoice_id {invoice_id} is already used by another order.", field=f"{field}.invoice_id", invoice_id=invoice_id, order_id=other["order_id"])
    values = {
        "description": _text(unit.get("description"), f"{field}.description", most=127, required=False),
        "custom_id": _text(unit.get("custom_id"), f"{field}.custom_id", most=127, required=False),
        "invoice_id": invoice_id,
        "soft_descriptor": _text(unit.get("soft_descriptor"), f"{field}.soft_descriptor", most=22, required=False),
        "currency_code": currency,
        "value": _fmt(value),
        "amount_breakdown": {name: _amt(part, currency) for name, part in parts.items()} or None,
    }
    return values, items


def _replace_items(tk, unit_id: Any, items: list[dict[str, Any]]) -> None:
    tk.delete("order_items", {"purchase_unit_id": unit_id})
    for position, item in enumerate(items):
        tk.insert("order_items", {"id": _uid(tk, "order_items", "id", 16, alphabet=HEX), "purchase_unit_id": unit_id, "position": position, **item})


def _item_args(tk, unit_id: Any) -> list[dict[str, Any]]:
    return [
        {"name": row["name"], "description": row.get("description"), "sku": row.get("sku"), "category": row.get("category"), "quantity": row["quantity"], "unit_amount": _amt(row["unit_amount_value"], row["unit_amount_currency"])}
        for row in tk.find("order_items", {"purchase_unit_id": unit_id}, order="position")
    ]  # fmt: skip


def create_order(tk, intent, purchase_units, payer=None, payment_source=None, processing_instruction=None):
    if not isinstance(purchase_units, list) or not 1 <= len(purchase_units) <= 10:
        raise validation_error("purchase_units must list 1 to 10 purchase units.", field="purchase_units")
    prepared, references, invoices = [], set(), set()
    for index, unit in enumerate(purchase_units):
        field = f"purchase_units[{index}]"
        values, items = _unit_values(tk, unit, field)
        reference = unit.get("reference_id") or ("default" if len(purchase_units) == 1 else None)
        if reference is None:
            raise validation_error("Every purchase unit needs its own reference_id when an order has more than one.", field=f"{field}.reference_id")
        if reference in references or (values["invoice_id"] and values["invoice_id"] in invoices):
            raise validation_error("reference_id and invoice_id must be different for every purchase unit of an order.", field=field)
        references.add(reference)
        invoices.add(values["invoice_id"])
        prepared.append(({"reference_id": reference, **values}, items))
    payer = payer or {}
    if not isinstance(payer, dict):
        raise validation_error("payer must be an object.", field="payer")
    if payer.get("email_address") and not EMAIL.fullmatch(str(payer["email_address"])):
        raise validation_error("payer.email_address is not an e-mail address.", field="payer.email_address")
    context = ((payment_source or {}).get("paypal") or {}).get("experience_context") or {} if isinstance(payment_source, dict) else {}
    order = tk.insert(
        "orders",
        {
            "id": _uid(tk, "orders", "id", 16, alphabet=HEX),
            "status": "CREATED",
            "intent": intent,
            "return_url": context.get("return_url"),
            "cancel_url": context.get("cancel_url"),
            "landing_page": context.get("landing_page"),
            "shipping_preference": context.get("shipping_preference"),
            "user_action": context.get("user_action"),
        },
    )
    tk.insert(
        "order_status_history",
        {"id": _uid(tk, "order_status_history", "id", 16, alphabet=HEX), "order_id": order["id"], "status": "CREATED", "status_time": tk.now("order_status_history", "status_time")},
    )
    for values, items in prepared:
        unit_row = tk.insert("purchase_units", {"id": _uid(tk, "purchase_units", "id", 16, alphabet=HEX), "order_id": order["id"], **values})
        _replace_items(tk, unit_row["id"], items)
    if payer:
        name = payer.get("name") or {}
        tk.insert(
            "payers",
            {
                "id": _uid(tk, "payers", "id", 16, alphabet=HEX),
                "order_id": order["id"],
                "email_address": payer.get("email_address"),
                "payer_id": payer.get("payer_id"),
                "given_name": name.get("given_name"),
                "surname": name.get("surname"),
                "full_name": " ".join(part for part in (name.get("given_name"), name.get("surname")) if part) or None,
                "address": payer.get("address"),
            },
        )
    if payment_source is not None:
        order = _store_source(tk, order, payment_source)
    if processing_instruction == "ORDER_COMPLETE_ON_PAYMENT_APPROVAL" and order["status"] == "APPROVED":
        order = _authorize_units(tk, order) if intent == "AUTHORIZE" else _capture_units(tk, order, None, True)
    return _order_view(tk, order)


def get_order(tk, order_id, fields=None):
    return _fields(_order_view(tk, _order(tk, order_id)), fields)


def _patch_unit(tk, unit: dict, kind: str, target: str, value: Any, name: str) -> None:
    texts = {"description": 127, "custom_id": 127, "invoice_id": 127, "soft_descriptor": 22}
    if target in texts:
        text = None if kind == "remove" else _text(value, f"{name}.value", most=texts[target])
        if target == "invoice_id" and text:
            for other in tk.find("purchase_units", {"invoice_id": text}):
                if other["id"] != unit["id"]:
                    raise conflict(f"invoice_id {text} is already used by another order.", field=f"{name}.value", invoice_id=text, order_id=other["order_id"])
        tk.update("purchase_units", unit["id"], {target: text})
    elif target == "amount":
        if kind == "remove":
            raise validation_error("The amount of a purchase unit cannot be removed.", field=f"{name}.op")
        values, _items = _unit_values(tk, {"amount": value, "items": _item_args(tk, unit["id"]), "invoice_id": None}, f"{name}.value".replace(".value", ""), skip=unit["id"])
        tk.update("purchase_units", unit["id"], {key: values[key] for key in ("currency_code", "value", "amount_breakdown")})
    elif target == "items":
        items = [] if kind == "remove" else value
        if not isinstance(items, list):
            raise validation_error(f"{name}.value must be a list of items.", field=f"{name}.value")
        current = {"currency_code": unit.get("currency_code") or "USD", "value": _fmt(unit.get("value")), "breakdown": _j(unit.get("amount_breakdown"))}
        _values, rows = _unit_values(tk, {"amount": {key: part for key, part in current.items() if part is not None}, "items": items}, name, skip=unit["id"])
        _replace_items(tk, unit["id"], rows)
    elif target in ("shipping/name", "shipping/address"):
        column = "shipping_name" if target.endswith("name") else "shipping_address"
        if kind != "remove" and (not isinstance(value, dict) or not value.get("full_name" if column == "shipping_name" else "country_code")):
            need = "an object with full_name" if column == "shipping_name" else "an address object with country_code"
            raise validation_error(f"{name}.value must be {need}.", field=f"{name}.value")
        tk.update("purchase_units", unit["id"], {column: None if kind == "remove" else value})
    elif target == "payee/email_address":
        if kind != "remove" and not EMAIL.fullmatch(str(value or "")):
            raise validation_error(f"{name}.value must be an e-mail address.", field=f"{name}.value")
        payee = {key: part for key, part in {**(_j(unit.get("payee")) or {}), "email_address": None if kind == "remove" else value}.items() if part is not None}
        tk.update("purchase_units", unit["id"], {"payee": payee or None})
    else:
        raise validation_error(f"{name}.path: a purchase unit's changeable fields are {UNIT_FIELDS}.", field=f"{name}.path")


def update_order(tk, order_id, operations):
    order = _order(tk, order_id)
    if order["status"] not in ("CREATED", "APPROVED"):
        raise invalid_transition(
            f"Only a CREATED or APPROVED order can be updated; this one is {order['status']}.", order_id=order["id"], status=order["status"], allowed=["CREATED", "APPROVED"]
        )
    if not isinstance(operations, list) or not operations:
        raise validation_error("operations must list at least one operation.", field="operations")
    for index, op in enumerate(operations):
        name = f"operations[{index}]"
        kind, path, value = (op or {}).get("op"), (op or {}).get("path"), (op or {}).get("value")
        if kind not in ("add", "replace", "remove"):
            raise validation_error(f"{name}.op: an order can be changed with add, replace and remove.", field=f"{name}.op")
        if kind != "remove" and "value" not in op:
            raise validation_error(f"{name} needs a value.", field=f"{name}.value")
        if path == "/intent":
            if kind == "remove" or value not in ("CAPTURE", "AUTHORIZE"):
                raise validation_error(f"{name}: intent can only be replaced by CAPTURE or AUTHORIZE.", field=f"{name}.value")
            tk.update("orders", order["id"], {"intent": value})
            continue
        match = UNIT_PATH.match(path or "")
        if not match:
            raise validation_error(f"{name}.path must be /intent or /purchase_units/@reference_id=='<reference>'/<field> ({UNIT_FIELDS}).", field=f"{name}.path")
        unit = tk.first("purchase_units", {"order_id": order["id"], "reference_id": match.group(1)})
        if unit is None:
            raise not_found("purchase unit", match.group(1), order_id=order["id"])
        _patch_unit(tk, unit, kind, match.group(2), value, name)
    tk.update("orders", order["id"], {"update_time": tk.now("orders", "update_time")})
    return _order_view(tk, _order(tk, order["id"]))


def confirm_payment_source(tk, order_id, payment_source, application_context=None):
    order = _order(tk, order_id)
    if order["status"] not in ("CREATED", "PAYER_ACTION_REQUIRED", "APPROVED"):
        raise invalid_transition(
            f"A payment source can no longer be confirmed for a {order['status']} order.",
            order_id=order["id"], status=order["status"], allowed=["CREATED", "PAYER_ACTION_REQUIRED", "APPROVED"],
        )  # fmt: skip
    _one_source(payment_source, "payment_source", ("card",))
    context = application_context or {}
    changes = {key: context[key] for key in ("return_url", "cancel_url", "locale") if context.get(key)}
    if changes:
        order = tk.update("orders", order["id"], changes)
    return _order_view(tk, _store_source(tk, order, payment_source))


def authorize_order(tk, id, payment_source=None):  # noqa: A002
    order = _order(tk, id)
    if order["intent"] != "AUTHORIZE":
        raise validation_error("This order was created with intent CAPTURE; capture it with capture_order instead.", field="id", intent=order["intent"])
    return _order_view(tk, _authorize_units(tk, _approved(tk, order, payment_source, "authorized")))


def capture_order(tk, order_id, payment_source=None, amount=None, final_capture=None, application_context=None, authorization=None, paypal_request_id=None, prefer=None):
    order = _order(tk, order_id)
    if order["intent"] != "CAPTURE":
        raise validation_error(
            "This order was created with intent AUTHORIZE; authorize it with authorize_order and capture the authorization with capture_authorization.",
            field="order_id", intent=order["intent"],
        )  # fmt: skip
    if prefer not in (None, "return=minimal", "return=representation"):
        raise validation_error("prefer must be return=minimal or return=representation.", field="prefer")
    view = _order_view(tk, _capture_units(tk, _approved(tk, order, payment_source, "captured"), amount, final_capture))
    return {key: view[key] for key in ("id", "status", "links")} if prefer == "return=minimal" else view


def _order_capture(tk, order: dict, capture_id: Any) -> dict:
    capture = tk.get("authorization_captures", capture_id)
    owner = _capture_view(tk, capture)["order_id"] if capture else None
    if capture is None or owner != order["id"]:
        raise validation_error(f"capture_id {capture_id} is not a captured payment of order {order['id']}.", field="capture_id", order_id=order["id"])
    return capture


def track_order(tk, order_id, capture_id, tracking_number, carrier, notify_payer=None, items=None):
    order = _order(tk, order_id)
    capture = _order_capture(tk, order, capture_id)
    quantity = 0
    for index, item in enumerate(items or []):
        count = str((item or {}).get("quantity") or "1")
        if not re.fullmatch(r"[1-9]\d{0,6}", count):
            raise validation_error(f"items[{index}].quantity must be a whole number of 1 or more.", field=f"items[{index}].quantity")
        quantity += int(count)
    _new_tracker(
        tk,
        capture["id"],
        {
            "tracking_number": _tracking_number(_text(tracking_number, "tracking_number", most=64)),
            "status": "SHIPPED",
            "carrier": carrier,
            "quantity": quantity or 1,
            "notify_buyer": 1 if notify_payer is None else int(bool(notify_payer)),
            "shipment_direction": "FORWARD",
            "shipment_uploader": "MERCHANT",
        },
    )
    return _order_view(tk, order)


def update_tracker(tk, tracker_id, operations, id=None):  # noqa: A002
    row = _find_tracker(tk, tracker_id, by_number=True)
    if row is None:
        raise not_found("tracker", tracker_id)
    if id is not None:
        _order_capture(tk, _order(tk, id), row["transaction_id"])
    _open_tracker(row)
    if not isinstance(operations, list) or not operations:
        raise validation_error("operations must list at least one operation.", field="operations")
    for index, op in enumerate(operations):
        name = f"operations[{index}]"
        kind, path, value = (op or {}).get("op"), (op or {}).get("path"), (op or {}).get("value")
        if kind not in ("replace", "add") or "value" not in op:
            raise validation_error(f"{name} must be a replace or add operation with a value.", field=name)
        if path == "/status":
            row = _set_tracker_status(tk, row, value)
        elif path == "/notify_payer":
            if not isinstance(value, bool):
                raise validation_error(f"{name}.value must be true or false.", field=f"{name}.value")
            row = tk.update("shipping_trackers", row["transaction_id"], {"notify_buyer": int(value)})
        elif path == "/items":
            if not isinstance(value, list) or not value:
                raise validation_error(f"{name}.value must be a list of shipped items.", field=f"{name}.value")
            counts = [str((item or {}).get("quantity") or "1") for item in value]
            if not all(re.fullmatch(r"[1-9]\d{0,6}", count) for count in counts):
                raise validation_error(f"{name}.value: every item's quantity must be a whole number of 1 or more.", field=f"{name}.value")
            row = tk.update("shipping_trackers", row["transaction_id"], {"quantity": sum(int(count) for count in counts)})
        else:
            raise validation_error(f"{name}.path must be /status, /notify_payer or /items.", field=f"{name}.path")
    return _tracker_view(row)


# --------------------------------------------------------------------------- payouts
def _payout_fee(amount: Decimal) -> Decimal:
    return min((amount * PAYOUT_FEE_PERCENT / 100).quantize(CENT, rounding=ROUND_HALF_UP), PAYOUT_FEE_CAP)


def _payout_item_view(tk, row: dict) -> dict[str, Any]:
    batch = tk.get("payout_batches", row["payout_batch_id"]) or {}
    links = [_link(f"/v1/payments/payouts-item/{row['payout_item_id']}"), _link(f"/v1/payments/payouts/{batch.get('payout_batch_id')}", "batch")]
    if row["transaction_status"] == "UNCLAIMED":
        links.append(_link(f"/v1/payments/payouts-item/{row['payout_item_id']}/cancel", "cancel", "POST"))
    return {
        "payout_item_id": row["payout_item_id"],
        "transaction_status": row["transaction_status"],
        "payout_item_fee": _amt(row.get("fee_amount"), row.get("fee_currency") or row.get("currency")),
        "payout_batch_id": batch.get("payout_batch_id"),
        "payout_item": {
            "recipient_type": row.get("recipient_type"),
            "amount": _amt(row.get("amount"), row.get("currency")),
            "note": row.get("note"),
            "receiver": row.get("receiver"),
            "sender_item_id": row.get("sender_item_id"),
        },
        "time_processed": _iso(row.get("time_processed")),
        "links": links,
    }


def _payout_batch(tk, batch_id: Any) -> dict:
    row = tk.first("payout_batches", {"payout_batch_id": batch_id}) or tk.get("payout_batches", batch_id)
    if row is None:
        raise not_found("payout batch", batch_id)
    return row


def _payout_batch_view(tk, batch: dict, items: list[dict], totals: dict[str, int] | None = None) -> dict[str, Any]:
    return {
        "batch_header": {
            "payout_batch_id": batch["payout_batch_id"],
            "batch_status": batch["batch_status"],
            "time_created": _iso(batch.get("time_created")),
            "time_completed": _iso(batch.get("time_completed")),
            "sender_batch_header": {
                "sender_batch_id": batch.get("sender_batch_id"),
                "recipient_type": batch.get("recipient_type"),
                "email_subject": batch.get("email_subject"),
                "email_message": batch.get("email_message"),
                "note": batch.get("note"),
            },
            "amount": _amt(batch.get("total_amount"), batch.get("currency")),
            "fees": _amt(batch.get("total_fee"), batch.get("currency")),
            "total_items": batch.get("total_items"),
            "processed_items": batch.get("processed_items"),
        },
        "items": [_payout_item_view(tk, row) for row in items],
        **(totals or {}),
        "links": [_link(f"/v1/payments/payouts/{batch['payout_batch_id']}")],
    }


def _has_account(tk, recipient_type: str, receiver: str) -> bool:
    """Is the receiver a PayPal account this gym knows? Money sent to anyone else stays unclaimed."""
    if recipient_type == "EMAIL":
        return bool(tk.db.query("SELECT 1 FROM users WHERE lower(email) = :v LIMIT 1", {"v": receiver.lower()}))
    if recipient_type == "PAYPAL_ID":
        return bool(tk.db.query("SELECT 1 FROM users WHERE payer_id = :v LIMIT 1", {"v": receiver}))
    if recipient_type == "PHONE":
        digits = re.sub(r"\D", "", receiver)
        return any(re.sub(r"\D", "", str(row["phone_number"] or "")).endswith(digits) for row in tk.db.query("SELECT phone_number FROM users")) if digits else False
    return bool(tk.db.query("SELECT 1 FROM users WHERE lower(username) = :v LIMIT 1", {"v": receiver.lstrip("@").lower()}))


def create_payout(tk, sender_batch_header, items):
    if not isinstance(sender_batch_header, dict):
        raise validation_error("sender_batch_header must be an object.", field="sender_batch_header")
    sender_batch_id = _text(sender_batch_header.get("sender_batch_id"), "sender_batch_header.sender_batch_id", most=256)
    if tk.first("payout_batches", {"sender_batch_id": sender_batch_id}) is not None:
        raise conflict(f"A payout batch with sender_batch_id {sender_batch_id} already exists.", sender_batch_id=sender_batch_id)
    if not isinstance(items, list) or not items:
        raise validation_error("items must list at least one payout.", field="items")
    default_type = sender_batch_header.get("recipient_type") or "EMAIL"
    prepared, currency, seen = [], None, set()
    for index, item in enumerate(items):
        field = f"items[{index}]"
        if not isinstance(item, dict):
            raise validation_error(f"{field} must be an object.", field=field)
        value, code = _money(item.get("amount"), f"{field}.amount", currency=currency)
        currency = code
        recipient_type = item.get("recipient_type") or default_type
        receiver = _text(item.get("receiver"), f"{field}.receiver", most=127)
        if recipient_type == "EMAIL" and not EMAIL.fullmatch(receiver):
            raise validation_error(f"{field}.receiver must be an e-mail address (recipient_type is EMAIL).", field=f"{field}.receiver")
        if recipient_type == "PHONE" and not re.fullmatch(r"\+?[\d\s()-]{7,20}", receiver):
            raise validation_error(f"{field}.receiver must be a phone number (recipient_type is PHONE).", field=f"{field}.receiver")
        sender_item_id = _text(item.get("sender_item_id"), f"{field}.sender_item_id", most=63, required=False)
        if sender_item_id and sender_item_id in seen:
            raise validation_error(f"{field}.sender_item_id {sender_item_id} is used twice in this batch.", field=f"{field}.sender_item_id")
        seen.add(sender_item_id)
        prepared.append((recipient_type, receiver, value, sender_item_id, _text(item.get("note"), f"{field}.note", most=4000, required=False)))
    tenant = _tenant(tk, "payout_batches", "tenant_id")
    batch = tk.insert(
        "payout_batches",
        {
            "sender_batch_id": sender_batch_id,
            "payout_batch_id": _uid(tk, "payout_batches", "payout_batch_id", 16, "PB-"),
            "tenant_id": tenant,
            "recipient_type": default_type,
            "email_subject": _text(sender_batch_header.get("email_subject"), "sender_batch_header.email_subject", most=255, required=False),
            "email_message": _text(sender_batch_header.get("email_message"), "sender_batch_header.email_message", most=1000, required=False),
            "note": _text(sender_batch_header.get("note"), "sender_batch_header.note", most=1000, required=False),
            "batch_status": "SUCCESS",
            "total_amount": float(sum((entry[2] for entry in prepared), Decimal(0))),
            "total_fee": float(sum((_payout_fee(entry[2]) for entry in prepared), Decimal(0))),
            "currency": currency,
            "total_items": len(prepared),
            "processed_items": len(prepared),
            "errors_count": 0,
            "time_created": tk.now("payout_batches", "time_created"),
            "time_completed": tk.now("payout_batches", "time_completed"),
        },
    )
    rows = []
    for recipient_type, receiver, value, sender_item_id, note in prepared:
        claimed = _has_account(tk, recipient_type, receiver)
        rows.append(
            tk.insert(
                "payout_items",
                {
                    "payout_batch_id": batch["id"],
                    "payout_item_id": _uid(tk, "payout_items", "payout_item_id", 17),
                    "tenant_id": tenant,
                    "sender_item_id": sender_item_id,
                    "recipient_type": recipient_type,
                    "receiver": receiver,
                    "amount": float(value),
                    "currency": currency,
                    "fee_amount": float(_payout_fee(value)),
                    "fee_currency": currency,
                    "transaction_status": "SUCCESS" if claimed else "UNCLAIMED",
                    "note": note,
                    "time_processed": tk.now("payout_items", "time_processed"),
                },
            )
        )
    return _payout_batch_view(tk, batch, rows)


def get_payout_batch(tk, id, page=None, page_size=None, total_required=None, fields=None):  # noqa: A002
    batch = _payout_batch(tk, id)
    shown, totals = _page(tk.find("payout_items", {"payout_batch_id": batch["id"]}, order="rowid"), page, page_size, total_required, default=1000, most=1000)
    return _fields(_payout_batch_view(tk, batch, shown, totals), fields, always=())


def _payout_item(tk, payout_item_id: Any) -> dict:
    row = tk.first("payout_items", {"payout_item_id": payout_item_id}) or tk.get("payout_items", payout_item_id)
    if row is None:
        raise not_found("payout item", payout_item_id)
    return row


def get_payout_item(tk, payout_item_id):
    return _payout_item_view(tk, _payout_item(tk, payout_item_id))


def cancel_payout_item(tk, payout_item_id):
    row = _payout_item(tk, payout_item_id)
    if row["transaction_status"] != "UNCLAIMED":
        raise invalid_transition(
            f"Only an UNCLAIMED payout item can be cancelled; this one is {row['transaction_status']}.",
            payout_item_id=row["payout_item_id"], status=row["transaction_status"], allowed=["UNCLAIMED"],
        )  # fmt: skip
    return _payout_item_view(tk, tk.update("payout_items", row["id"], {"transaction_status": "RETURNED", "time_processed": tk.now("payout_items", "time_processed")}))


# --------------------------------------------------------------------------- referenced payouts (partner API)
REFERENCE_STATES = {"SUCCESS": "PAYOUT_ALREADY_COMPLETED_FOR_REFERENCE", "PROCESSING": "PAYOUT_INITIATED", "PENDING": "TRANSACTION_PENDING_FROM_RECEIPIENT"}


def _referenced_item_view(row: dict) -> dict[str, Any]:
    return {
        "item_id": row["item_id"],
        "payout_batch_id": row.get("payout_batch_id"),
        "processing_state": {"status": row.get("processing_state_status"), "reason": row.get("processing_state_reason")},
        "reference_id": row.get("reference_id"),
        "reference_type": row.get("reference_type"),
        "payout_transaction_id": row.get("payout_transaction_id"),
        "disbursement_transaction_id": row.get("disbursement_transaction_id"),
        "external_merchant_id": row.get("external_merchant_id"),
        "external_reference_id": row.get("external_reference_id"),
        "payout_destination": row.get("payout_destination"),
        "invoice_id": row.get("invoice_id"),
        "custom": row.get("custom"),
        "payee_email": row.get("payee_email"),
        "payout_amount": _amt(row.get("payout_amount_value"), row.get("payout_amount_currency")),
        "time_created": _iso(row.get("time_created")),
        "time_updated": _iso(row.get("time_updated")),
        "metadata": _j(row.get("item_metadata")),
        "links": [_link(f"/v1/payments/referenced-payouts-items/{row['item_id']}")],
    }


def _referenced_values(tk, item: dict, field: str, state: tuple[str, str], batch_id: Any = None) -> dict[str, Any]:
    reference_id = _text(item.get("reference_id"), f"{field}.reference_id", most=127)
    reference_type = item.get("reference_type") or "TRANSACTION_ID"
    if reference_type not in ("TRANSACTION_ID", "OTHERS"):
        raise validation_error(f"{field}.reference_type must be TRANSACTION_ID or OTHERS.", field=f"{field}.reference_type")
    if tk.first("referenced_payout_items", {"reference_id": reference_id, "reference_type": reference_type}) is not None:
        raise conflict(f"A payout already exists for reference {reference_id}.", field=f"{field}.reference_id", reference_id=reference_id)
    item_id = item.get("item_id") or _uid(tk, "referenced_payout_items", "item_id", 8, "ITEM-")
    if _taken(tk, "referenced_payout_items", "item_id", item_id):
        raise conflict(f"A referenced payout item with item_id {item_id} already exists.", field=f"{field}.item_id", item_id=item_id)
    if item.get("payee_email") and not EMAIL.fullmatch(str(item["payee_email"])):
        raise validation_error(f"{field}.payee_email is not an e-mail address.", field=f"{field}.payee_email")
    value, currency = _money(item["payout_amount"], f"{field}.payout_amount") if item.get("payout_amount") is not None else (None, None)
    given = item.get("processing_state") or {}
    return {
        "item_id": item_id,
        "payout_batch_id": batch_id,
        "tenant_id": _tenant(tk, "referenced_payout_items", "tenant_id"),
        "processing_state_status": given.get("status") or state[0],
        "processing_state_reason": given.get("reason") or state[1],
        "reference_id": reference_id,
        "reference_type": reference_type,
        "payout_transaction_id": _uid(tk, "referenced_payout_items", "payout_transaction_id", 8, "PTXN-"),
        "disbursement_transaction_id": item.get("disbursement_transaction_id"),
        "external_merchant_id": item.get("external_merchant_id"),
        "external_reference_id": item.get("external_reference_id"),
        "payout_destination": item.get("payout_destination") or (item.get("payout_directive") or {}).get("destination"),
        "invoice_id": item.get("invoice_id"),
        "custom": item.get("custom"),
        "payee_email": item.get("payee_email"),
        "payout_amount_value": _fmt(value) if value is not None else None,
        "payout_amount_currency": currency,
        "links": [],
        "time_created": tk.now("referenced_payout_items", "time_created"),
        "time_updated": tk.now("referenced_payout_items", "time_updated"),
    }


def _referenced_batch_view(tk, batch: dict) -> dict[str, Any]:
    items = tk.find("referenced_payout_items", {"payout_batch_id": batch["batch_id"]}, order="rowid")
    return {
        "payouts_batch_id": batch["batch_id"],
        "sender_batch_id": batch.get("sender_batch_id"),
        "batch_status": batch["batch_status"],
        "total_items": batch.get("total_items"),
        "processed_items": batch.get("processed_items"),
        "success_items": batch.get("success_items"),
        "failed_items": batch.get("failed_items"),
        "total_amount": _amt(batch.get("total_amount"), batch.get("currency")),
        "total_fee": _amt(batch.get("total_fee"), batch.get("currency")),
        "time_created": _iso(batch.get("time_created")),
        "time_completed": _iso(batch.get("time_completed")),
        "metadata": _j(batch.get("batch_metadata")),
        "referenced_payouts": [_referenced_item_view(row) for row in items],
        "links": [_link(f"/v1/payments/referenced-payouts/{batch['batch_id']}")],
    }


def get_referenced_payout_batch(tk, payouts_batch_id):
    batch = tk.first("referenced_payout_batches", {"batch_id": payouts_batch_id}) or tk.get("referenced_payout_batches", payouts_batch_id)
    if batch is None:
        raise not_found("referenced payout batch", payouts_batch_id)
    return _referenced_batch_view(tk, batch)


def get_referenced_payout_item(tk, payout_item_id):
    row = tk.first("referenced_payout_items", {"item_id": payout_item_id}) or tk.get("referenced_payout_items", payout_item_id)
    if row is None:
        raise not_found("referenced payout item", payout_item_id)
    return _referenced_item_view(row)


def create_referenced_payout_item(
    tk, item_id=None, processing_state=None, reference_id=None, reference_type=None, disbursement_transaction_id=None, external_merchant_id=None,
    external_reference_id=None, payout_destination=None, invoice_id=None, custom=None, payee_email=None, payout_amount=None,
):  # fmt: skip
    item = {
        "item_id": item_id, "processing_state": processing_state, "reference_id": reference_id, "reference_type": reference_type,
        "disbursement_transaction_id": disbursement_transaction_id, "external_merchant_id": external_merchant_id, "external_reference_id": external_reference_id,
        "payout_destination": payout_destination, "invoice_id": invoice_id, "custom": custom, "payee_email": payee_email, "payout_amount": payout_amount,
    }  # fmt: skip
    values = _referenced_values(tk, item, "item", ("PROCESSING", REFERENCE_STATES["PROCESSING"]))
    return _referenced_item_view(tk.insert("referenced_payout_items", values))


def create_referenced_batch_payout(tk, referenced_payouts):
    if not isinstance(referenced_payouts, list) or not referenced_payouts:
        raise validation_error("referenced_payouts must list at least one payout.", field="referenced_payouts")
    references = [(entry or {}).get("reference_id") for entry in referenced_payouts]
    if len(set(references)) != len(references):
        raise validation_error("Every referenced payout of a batch needs a different reference_id.", field="referenced_payouts")
    asynchronous = len(referenced_payouts) > 10  # more than ten items are queued, and nothing in a gym works the queue off
    state = "PENDING" if asynchronous else "SUCCESS"
    batch_id = _uid(tk, "referenced_payout_batches", "batch_id", 16, "REFBATCH-")
    rows = []
    for index, entry in enumerate(referenced_payouts):
        if not isinstance(entry, dict):
            raise validation_error(f"referenced_payouts[{index}] must be an object.", field=f"referenced_payouts[{index}]")
        rows.append(tk.insert("referenced_payout_items", _referenced_values(tk, entry, f"referenced_payouts[{index}]", (state, REFERENCE_STATES[state]), batch_id)))
    currencies = {row["payout_amount_currency"] for row in rows if row.get("payout_amount_currency")}
    if len(currencies) > 1:
        raise validation_error("All payouts of one batch must use the same currency.", field="referenced_payouts")
    amounts = [_num(row["payout_amount_value"]) for row in rows if row.get("payout_amount_value") is not None]
    succeeded = sum(1 for row in rows if row["processing_state_status"] == "SUCCESS")
    batch = tk.insert(
        "referenced_payout_batches",
        {
            "batch_id": batch_id,
            "sender_batch_id": _uid(tk, "referenced_payout_batches", "sender_batch_id", 12, "REF-"),
            "tenant_id": _tenant(tk, "referenced_payout_batches", "tenant_id"),
            "batch_status": state,
            "total_items": len(rows),
            "processed_items": 0 if asynchronous else len(rows),
            "success_items": 0 if asynchronous else succeeded,
            "failed_items": 0,
            "total_amount": float(sum(amounts, Decimal(0))),
            "currency": next(iter(currencies), "USD"),
            "total_fee": float(sum((_payout_fee(amount) for amount in amounts), Decimal(0))),
            "time_created": tk.now("referenced_payout_batches", "time_created"),
            "time_completed": None if asynchronous else tk.now("referenced_payout_batches", "time_completed"),
            "batch_metadata": {"created_by": "referenced_batch_api", "force_async": False, "sync_limit_exceeded": asynchronous},
        },
    )
    return _referenced_batch_view(tk, batch)


# --------------------------------------------------------------------------- billing plans
INTERVAL_LIMITS = {"DAY": 365, "WEEK": 52, "MONTH": 12, "YEAR": 1}
PLAN_PATHS = (
    "/description", "/name", "/payment_preferences/auto_bill_outstanding", "/payment_preferences/payment_failure_threshold",
    "/payment_preferences/setup_fee", "/payment_preferences/setup_fee_failure_action", "/taxes/percentage",
)  # fmt: skip


def _plan(tk, plan_id: Any) -> dict:
    row = tk.get("billing_plans", plan_id)
    if row is None:
        raise not_found("billing plan", plan_id)
    return row


def _plan_view(row: dict, brief: bool = False) -> dict[str, Any]:
    base = f"/v1/billing/plans/{row['id']}"
    view = {"id": row["id"], "product_id": row.get("product_id"), "name": row["name"], "description": row.get("description"), "status": row["status"]}
    if brief:
        return {**view, "create_time": _iso(row.get("create_time")), "links": [_link(base)]}
    action = _link(base + "/deactivate", "deactivate", "POST") if row["status"] == "ACTIVE" else _link(base + "/activate", "activate", "POST")
    return {
        **view,
        "billing_cycles": _j(row.get("billing_cycles"), []),
        "payment_preferences": _j(row.get("payment_preferences")),
        "taxes": _j(row.get("taxes")),
        "quantity_supported": bool(row.get("quantity_supported")),
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "links": [_link(base), _link(base, "edit", "PATCH"), action],
    }


def _whole(value: Any, field: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise validation_error(f"{field} must be a whole number from {low} to {high}.", field=field, min=low, max=high)
    return value


def _percent(value: Any, field: str) -> Decimal:
    try:
        number = Decimal(str(value).strip())
        if not number.is_finite() or not 0 <= number <= 100:
            raise ValueError
    except (InvalidOperation, ValueError):
        raise validation_error(f'{field} must be a percentage from 0 to 100, for example "8.25".', field=field, value=value) from None
    return number


def _pricing(scheme: Any, field: str, currency: str | None) -> tuple[dict[str, Any], str]:
    """A checked pricing scheme (a fixed price, or volume / tiered prices) and its currency."""
    if not isinstance(scheme, dict):
        raise validation_error(f"{field} must be an object with fixed_price or tiers.", field=field)
    tiers = scheme.get("tiers")
    if scheme.get("fixed_price") is not None and not tiers:
        value, code = _money(scheme["fixed_price"], f"{field}.fixed_price", currency=currency, zero=True)
        return {"fixed_price": _amt(value, code)}, code
    if not tiers or not isinstance(tiers, list):
        raise validation_error(f"{field} needs a fixed_price or a list of tiers.", field=field)
    if scheme.get("pricing_model") not in ("VOLUME", "TIERED"):
        raise validation_error(f"{field}.pricing_model must be VOLUME or TIERED when tiers are given.", field=f"{field}.pricing_model")
    clean, expected = [], 1
    for index, tier in enumerate(tiers):
        name = f"{field}.tiers[{index}]"
        start, end = str((tier or {}).get("starting_quantity") or ""), (tier or {}).get("ending_quantity")
        if not start.isdigit() or int(start) != expected:
            raise validation_error(f"{name}.starting_quantity must be {expected}: tiers start at 1 and follow each other without gaps.", field=f"{name}.starting_quantity")
        if end is None:
            if index != len(tiers) - 1:
                raise validation_error(f"{name}: only the last tier may be left open-ended.", field=f"{name}.ending_quantity")
        elif not str(end).isdigit() or int(end) < int(start):
            raise validation_error(f"{name}.ending_quantity must be a whole number not below starting_quantity.", field=f"{name}.ending_quantity")
        else:
            expected = int(end) + 1
        value, currency = _money(tier.get("amount"), f"{name}.amount", currency=currency, zero=True)
        clean.append({"starting_quantity": start, "ending_quantity": None if end is None else str(end), "amount": _amt(value, currency)})
    return {"pricing_model": scheme["pricing_model"], "tiers": clean}, str(currency)


def _plan_currency(plan: dict) -> str:
    for cycle in _j(plan.get("billing_cycles"), []):
        scheme = cycle.get("pricing_scheme") or {}
        price = scheme.get("fixed_price") or ((scheme.get("tiers") or [{}])[0].get("amount")) or {}
        if price.get("currency_code"):
            return price["currency_code"]
    return "USD"


def _cycles(billing_cycles: Any) -> tuple[list[dict[str, Any]], str]:
    if not isinstance(billing_cycles, list) or not 1 <= len(billing_cycles) <= 12:
        raise validation_error("billing_cycles must list 1 to 12 billing cycles.", field="billing_cycles")
    ordered = sorted(enumerate(billing_cycles), key=lambda pair: (pair[1] or {}).get("sequence") or 0)
    if [(cycle or {}).get("sequence") for _index, cycle in ordered] != list(range(1, len(ordered) + 1)):
        raise validation_error(f"billing_cycles: the sequence numbers must be 1 to {len(ordered)}, each used once.", field="billing_cycles")
    kinds = [cycle.get("tenure_type") for _index, cycle in ordered]
    if kinds.count("REGULAR") != 1 or kinds[-1] != "REGULAR" or kinds.count("TRIAL") > 2:
        raise validation_error("billing_cycles: a plan has exactly one REGULAR cycle, which comes last, and at most two TRIAL cycles before it.", field="billing_cycles")
    currency, clean = None, []
    for index, cycle in reversed(ordered):  # the regular cycle first: it decides the plan's currency
        field = f"billing_cycles[{index}]"
        frequency = cycle.get("frequency") or {}
        unit = frequency.get("interval_unit")
        if unit not in INTERVAL_LIMITS:
            raise validation_error(f"{field}.frequency.interval_unit must be DAY, WEEK, MONTH or YEAR.", field=f"{field}.frequency.interval_unit")
        count = _whole(frequency.get("interval_count", 1), f"{field}.frequency.interval_count", 1, INTERVAL_LIMITS[unit])
        trial = cycle["tenure_type"] == "TRIAL"
        total = cycle.get("total_cycles")
        total = (1 if trial else 0) if total is None else _whole(total, f"{field}.total_cycles", 1 if trial else 0, 999)
        if cycle.get("pricing_scheme") is None:
            if not trial:
                raise validation_error(f"{field}.pricing_scheme is required for the REGULAR cycle.", field=f"{field}.pricing_scheme")
            scheme: dict[str, Any] = {"fixed_price": _amt(0, currency)}  # a free trial
        else:
            scheme, currency = _pricing(cycle["pricing_scheme"], f"{field}.pricing_scheme", currency)
        clean.append({"frequency": {"interval_unit": unit, "interval_count": count}, "tenure_type": cycle["tenure_type"], "sequence": cycle["sequence"], "total_cycles": total, "pricing_scheme": scheme})
    return clean[::-1], str(currency)


def _preferences(preferences: Any, currency: str) -> dict[str, Any]:
    preferences = preferences or {}
    if not isinstance(preferences, dict):
        raise validation_error("payment_preferences must be an object.", field="payment_preferences")
    clean: dict[str, Any] = {"auto_bill_outstanding": preferences.get("auto_bill_outstanding", True)}
    if not isinstance(clean["auto_bill_outstanding"], bool):
        raise validation_error("payment_preferences.auto_bill_outstanding must be true or false.", field="payment_preferences.auto_bill_outstanding")
    if preferences.get("setup_fee") is not None:
        clean["setup_fee"] = _amt(*_money(preferences["setup_fee"], "payment_preferences.setup_fee", currency=currency, zero=True))
    clean["setup_fee_failure_action"] = preferences.get("setup_fee_failure_action", "CANCEL")
    if clean["setup_fee_failure_action"] not in ("CONTINUE", "CANCEL"):
        raise validation_error("payment_preferences.setup_fee_failure_action must be CONTINUE or CANCEL.", field="payment_preferences.setup_fee_failure_action")
    clean["payment_failure_threshold"] = _whole(preferences.get("payment_failure_threshold", 3), "payment_preferences.payment_failure_threshold", 0, 999)
    return clean


def _taxes(taxes: Any) -> dict[str, Any] | None:
    if taxes is None:
        return None
    if not isinstance(taxes, dict) or taxes.get("percentage") is None:
        raise validation_error("taxes must be an object with a percentage.", field="taxes")
    inclusive = taxes.get("inclusive", False)
    if not isinstance(inclusive, bool):
        raise validation_error("taxes.inclusive must be true or false.", field="taxes.inclusive")
    return {"percentage": str(_percent(taxes["percentage"], "taxes.percentage")), "inclusive": inclusive}


def create_billing_plan(tk, product_id, name, billing_cycles, description=None, status=None, payment_preferences=None, taxes=None, quantity_supported=None):
    _product(tk, product_id)
    cycles, currency = _cycles(billing_cycles)
    row = tk.insert(
        "billing_plans",
        {
            "id": _uid(tk, "billing_plans", "id", 24, "P-"),
            "product_id": product_id,
            "name": _text(name, "name", most=127),
            "description": _text(description, "description", most=127, required=False),
            "status": status or "ACTIVE",
            "billing_cycles": cycles,
            "payment_preferences": _preferences(payment_preferences, currency),
            "taxes": _taxes(taxes),
            "quantity_supported": bool(quantity_supported),
        },
    )
    return _plan_view(row)


def list_billing_plans(tk, product_id=None, page=None, page_size=None, total_required=None):
    rows = tk.find("billing_plans", {"product_id": product_id} if product_id else None, order="create_time, rowid")
    shown, totals = _page(rows, page, page_size, total_required, default=10, most=20)
    return {"plans": [_plan_view(row, brief=True) for row in shown], **totals, "links": [_link("/v1/billing/plans")]}


def get_billing_plan_by_id(tk, plan_id):
    return _plan_view(_plan(tk, plan_id))


def update_billing_plan(tk, plan_id, patch_operations):
    row = _plan(tk, plan_id)
    if row["status"] not in ("CREATED", "ACTIVE"):
        raise invalid_transition(
            f"Only a CREATED or ACTIVE plan can be updated; this one is {row['status']}. Activate it first.", plan_id=row["id"], status=row["status"], allowed=["CREATED", "ACTIVE"]
        )
    current = {"name": row["name"], "description": row.get("description"), "payment_preferences": _j(row.get("payment_preferences"), {}), "taxes": _j(row.get("taxes"), {})}
    changed = _patch(current, patch_operations, PLAN_PATHS, "patch_operations")
    taxes = changed.get("taxes") or None
    values = {
        "name": _text(changed.get("name"), "name", most=127),
        "description": _text(changed.get("description"), "description", most=127, required=False),
        "payment_preferences": _preferences(changed.get("payment_preferences"), _plan_currency(row)),
        "taxes": _taxes({"inclusive": False, **taxes}) if taxes else None,
    }
    return _plan_view(tk.update("billing_plans", row["id"], values))


def _set_plan_status(tk, plan_id: Any, status: str, allowed: tuple[str, ...]) -> dict[str, Any]:
    row = _plan(tk, plan_id)
    if row["status"] not in allowed:
        raise invalid_transition(f"The plan is already {row['status']}." if row["status"] == status else f"A {row['status']} plan cannot be set to {status}.", plan_id=row["id"], status=row["status"], allowed=list(allowed))  # fmt: skip
    return _plan_view(tk.update("billing_plans", row["id"], {"status": status}))


def activate_billing_plan(tk, plan_id):
    return _set_plan_status(tk, plan_id, "ACTIVE", ("CREATED", "INACTIVE"))


def deactivate_billing_plan(tk, plan_id):
    return _set_plan_status(tk, plan_id, "INACTIVE", ("CREATED", "ACTIVE"))


def update_pricing_schemes(tk, plan_id, pricing_schemes):
    row = _plan(tk, plan_id)
    if row["status"] not in ("CREATED", "ACTIVE"):
        raise invalid_transition(
            f"Prices can only be changed on a CREATED or ACTIVE plan; this one is {row['status']}.", plan_id=row["id"], status=row["status"], allowed=["CREATED", "ACTIVE"]
        )
    if not isinstance(pricing_schemes, list) or not pricing_schemes:
        raise validation_error("pricing_schemes must list at least one change.", field="pricing_schemes")
    cycles, currency = _j(row.get("billing_cycles"), []), _plan_currency(row)
    by_sequence = {cycle.get("sequence"): cycle for cycle in cycles}
    touched: set[Any] = set()
    for index, change in enumerate(pricing_schemes):
        field = f"pricing_schemes[{index}]"
        sequence = (change or {}).get("billing_cycle_sequence")
        if sequence not in by_sequence or sequence in touched:
            raise validation_error(
                f"{field}.billing_cycle_sequence must name one of the plan's billing cycles ({', '.join(str(key) for key in by_sequence)}), each at most once.",
                field=f"{field}.billing_cycle_sequence", available=list(by_sequence),
            )  # fmt: skip
        touched.add(sequence)
        scheme, _currency = _pricing(change.get("pricing_scheme"), f"{field}.pricing_scheme", currency)
        old = by_sequence[sequence].get("pricing_scheme") or {}
        by_sequence[sequence]["pricing_scheme"] = {**scheme, "version": int(old.get("version") or 1) + 1, "update_time": tk.ctx.now_iso()}
    return _plan_view(tk.update("billing_plans", row["id"], {"billing_cycles": cycles}))


# --------------------------------------------------------------------------- subscriptions
def _subscription(tk, subscription_id: Any) -> dict:
    row = tk.get("subscriptions", subscription_id)
    if row is None:
        raise not_found("subscription", subscription_id)
    return row


def _subscription_event(tk, subscription_id: Any, event_type: str, status: str, note: Any = None, details: Any = None) -> None:
    tk.insert(
        "subscription_events",
        {"id": _uid(tk, "subscription_events", "id", 12, "SEV-"), "subscription_id": subscription_id, "event_type": event_type, "status": status, "note": note, "details": details},
    )


def _subscription_view(tk, row: dict) -> dict[str, Any]:
    info = tk.get("subscription_billing_info", row["id"]) or {}
    subscriber = tk.get("subscribers", row["id"])
    last = tk.find("subscription_transactions", {"subscription_id": row["id"]}, order="time DESC, id", limit=1)
    events = tk.find("subscription_events", {"subscription_id": row["id"]}, order="created_at DESC, rowid DESC", limit=1)
    base = f"/v1/billing/subscriptions/{row['id']}"
    actions = {"ACTIVE": ("suspend", "cancel", "capture"), "SUSPENDED": ("activate", "cancel", "capture"), "APPROVAL_PENDING": ()}.get(row["status"], ())
    links = [_link(base), _link(base, "edit", "PATCH")] + [_link(f"{base}/{action}", action, "POST") for action in actions]
    if row["status"] == "APPROVAL_PENDING":
        links.append(_link(f"https://www.sandbox.paypal.com/webapps/billing/subscriptions?ba_token={row['id']}", "approve"))
    currency = info.get("outstanding_balance_currency") or row.get("shipping_amount_currency") or "USD"
    return {
        "id": row["id"],
        "plan_id": row["plan_id"],
        "status": row["status"],
        "status_update_time": _iso(row.get("status_update_time")),
        "status_change_note": events[0].get("note") if events else None,
        "start_time": _iso(row.get("start_time")),
        "create_time": _iso(row.get("create_time")),
        "quantity": row.get("quantity"),
        "custom_id": row.get("custom_id"),
        "shipping_amount": _amt(row["shipping_amount_value"], row.get("shipping_amount_currency")) if row.get("shipping_amount_value") is not None else None,
        "subscriber": {
            "name": {"given_name": subscriber.get("given_name"), "surname": subscriber.get("surname")},
            "email_address": subscriber.get("email_address"),
            "shipping_address": _j(subscriber.get("shipping_address")),
        }
        if subscriber
        else None,
        "billing_info": {
            "outstanding_balance": _amt(info.get("outstanding_balance_value") or 0, currency),
            "failed_payments_count": info.get("failed_payments_count") or 0,
            "last_payment": {"amount": _amt(last[0]["gross_amount_value"], last[0].get("gross_amount_currency")), "time": _iso(last[0].get("time"))} if last else None,
        },
        "plan_overridden": bool(row.get("plan_overridden")),
        "application_context": _j(row.get("application_context")),
        "links": links,
    }


def _quantity(value: Any, plan: dict, field: str = "quantity") -> str:
    text = "1" if value is None else str(value).strip()
    if not re.fullmatch(r"[1-9]\d{0,8}", text):
        raise validation_error(f"{field} must be a whole number of 1 or more, given as text.", field=field)
    if text != "1" and not plan.get("quantity_supported"):
        raise validation_error(f"Plan {plan['id']} does not support quantities; leave {field} out or use 1.", field=field, plan_id=plan["id"])
    return text


def _usable_plan(tk, plan_id: Any) -> dict:
    plan = _plan(tk, plan_id)
    if plan["status"] != "ACTIVE":
        raise invalid_transition(f"Plan {plan['id']} is {plan['status']}; only an ACTIVE plan can be subscribed to.", plan_id=plan["id"], status=plan["status"], allowed=["ACTIVE"])
    return plan


def _save_subscriber(tk, subscription_id: Any, **changes: Any) -> None:
    changes = {key: value for key, value in changes.items() if value is not None}
    if tk.get("subscribers", subscription_id) is None:
        tk.insert("subscribers", {"subscription_id": subscription_id, **changes})
    elif changes:
        tk.update("subscribers", subscription_id, changes)


def _shipping_address(value: Any, field: str) -> dict | None:
    if value is None:
        return None
    if not isinstance(value, dict) or not (value.get("address") or {}).get("country_code"):
        raise validation_error(f"{field} must be an object whose address has at least a country_code.", field=field)
    return value


def create_subscription(tk, plan_id, start_time=None, quantity=None, shipping_amount=None, subscriber=None, application_context=None, custom_id=None):
    plan = _usable_plan(tk, plan_id)
    currency = _plan_currency(plan)
    start = tk.ctx.now() if start_time is None else _when(start_time, "start_time")
    if start < tk.ctx.now():
        raise validation_error("start_time cannot be in the past.", field="start_time", now=tk.ctx.now_iso())
    shipping = _money(shipping_amount, "shipping_amount", currency=currency, zero=True)[0] if shipping_amount is not None else None
    subscriber = subscriber or {}
    if not isinstance(subscriber, dict):
        raise validation_error("subscriber must be an object.", field="subscriber")
    if subscriber.get("email_address") and not EMAIL.fullmatch(str(subscriber["email_address"])):
        raise validation_error("subscriber.email_address is not an e-mail address.", field="subscriber.email_address")
    if custom_id is not None and tk.first("subscriptions", {"custom_id": custom_id}) is not None:
        raise conflict(f"A subscription with custom_id {custom_id} already exists.", custom_id=custom_id)
    row = tk.insert(
        "subscriptions",
        {
            "id": _uid(tk, "subscriptions", "id", 12, "I-"),
            "plan_id": plan["id"],
            "status": "APPROVAL_PENDING",  # a subscription starts once its buyer approves it, and there is no buyer here
            "status_update_time": tk.now("subscriptions", "status_update_time"),
            "plan_overridden": 0,
            "quantity": _quantity(quantity, plan),
            "custom_id": _text(custom_id, "custom_id", most=127, required=False),
            "shipping_amount_value": float(shipping) if shipping is not None else None,
            "shipping_amount_currency": currency if shipping is not None else None,
            "start_time": _at(tk, "subscriptions", "start_time", start),
            "application_context": application_context,
        },
    )
    tk.insert("subscription_billing_info", {"subscription_id": row["id"], "outstanding_balance_value": 0.0, "outstanding_balance_currency": currency, "failed_payments_count": 0})
    name = subscriber.get("name") or {}
    _save_subscriber(
        tk, row["id"], given_name=name.get("given_name"), surname=name.get("surname"), email_address=subscriber.get("email_address"),
        shipping_address=_shipping_address(subscriber.get("shipping_address"), "subscriber.shipping_address"),
    )  # fmt: skip
    _subscription_event(tk, row["id"], "CREATED", "APPROVAL_PENDING")
    return _subscription_view(tk, row)


def get_subscription(tk, id):  # noqa: A002
    return _subscription_view(tk, _subscription(tk, id))


def _set_subscription_status(tk, subscription_id: Any, status: str, allowed: tuple[str, ...], reason: Any, *, required: bool) -> dict[str, Any]:
    row = _subscription(tk, subscription_id)
    reason = _text(reason, "reason", most=128, required=required)
    if row["status"] not in allowed:
        message = f"The subscription is already {row['status']}." if row["status"] == status else f"A subscription that is {row['status']} cannot be set to {status}."
        raise invalid_transition(message, subscription_id=row["id"], status=row["status"], allowed=list(allowed))
    updated = tk.update("subscriptions", row["id"], {"status": status, "status_update_time": tk.now("subscriptions", "status_update_time")})
    _subscription_event(tk, row["id"], "STATUS_CHANGED", status, reason)
    return _subscription_view(tk, updated)


def activate_subscription(tk, subscription_id, reason=None):
    return _set_subscription_status(tk, subscription_id, "ACTIVE", ("SUSPENDED",), reason, required=False)


def suspend_subscription(tk, subscription_id, reason):
    return _set_subscription_status(tk, subscription_id, "SUSPENDED", ("ACTIVE",), reason, required=True)


def cancel_subscription(tk, subscription_id, reason):
    return _set_subscription_status(tk, subscription_id, "CANCELLED", ("ACTIVE", "SUSPENDED"), reason, required=True)


def _transaction_view(row: dict) -> dict[str, Any]:
    breakdown = {"gross_amount": _amt(row["gross_amount_value"], row.get("gross_amount_currency"))}
    if row.get("fee_amount_value") is not None:
        breakdown["fee_amount"] = _amt(row["fee_amount_value"], row.get("fee_amount_currency"))
    if row.get("net_amount_value") is not None:
        breakdown["net_amount"] = _amt(row["net_amount_value"], row.get("net_amount_currency"))
    return {"id": row["id"], "status": row["status"], "amount_with_breakdown": breakdown, "payer_name": row.get("payer_name"), "payer_email": row.get("payer_email"), "time": _iso(row.get("time"))}


def list_subscription_transactions(tk, subscription_id, start_time, end_time):
    row = _subscription(tk, subscription_id)
    start, end = _when(start_time, "start_time"), _when(end_time, "end_time")
    if end < start:
        raise validation_error("end_time must not be before start_time.", field="end_time")
    found = [entry for entry in tk.find("subscription_transactions", {"subscription_id": row["id"]}, order="time, id") if start <= (_parse(entry.get("time")) or start) <= end]
    return {"transactions": [_transaction_view(entry) for entry in found], "total_items": len(found), "total_pages": 1, "links": [_link(f"/v1/billing/subscriptions/{row['id']}/transactions")]}


def capture_subscription(tk, subscription_id, note, capture_type, amount):
    row = _subscription(tk, subscription_id)
    note = _text(note, "note", most=128)
    if capture_type != "OUTSTANDING_BALANCE":
        raise validation_error("capture_type must be OUTSTANDING_BALANCE.", field="capture_type")
    if row["status"] not in ("ACTIVE", "SUSPENDED"):
        raise invalid_transition(
            f"A payment can only be captured on an ACTIVE or SUSPENDED subscription; this one is {row['status']}.",
            subscription_id=row["id"], status=row["status"], allowed=["ACTIVE", "SUSPENDED"],
        )  # fmt: skip
    info = tk.get("subscription_billing_info", row["id"]) or {}
    currency = info.get("outstanding_balance_currency") or "USD"
    outstanding = _num(info.get("outstanding_balance_value")).quantize(CENT, rounding=ROUND_HALF_UP)
    value = _money(amount, "amount", currency=currency)[0]
    if value > outstanding:
        raise validation_error(
            f"The amount is more than the outstanding balance of {_fmt(outstanding)} {currency}.", field="amount.value", outstanding_balance=_fmt(outstanding), currency_code=currency
        )
    subscriber = tk.get("subscribers", row["id"]) or {}
    left = outstanding - value
    transaction = tk.insert(
        "subscription_transactions",
        {
            "id": _uid(tk, "subscription_transactions", "id", 12, "TRANS-"),
            "subscription_id": row["id"],
            "status": "COMPLETED",
            "gross_amount_value": float(value),
            "gross_amount_currency": currency,
            "payer_name": " ".join(part for part in (subscriber.get("given_name"), subscriber.get("surname")) if part) or None,
            "payer_email": subscriber.get("email_address"),
            "time": tk.now("subscription_transactions", "time"),
        },
    )
    changes: dict[str, Any] = {"outstanding_balance_value": float(left)}
    if left == 0:
        changes["failed_payments_count"] = 0
    tk.update("subscription_billing_info", row["id"], changes)
    _subscription_event(tk, row["id"], "PAYMENT_CAPTURED", row["status"], note, {"transaction_id": transaction["id"], "amount": _amt(value, currency)})
    return {**_transaction_view(transaction), "subscription_id": row["id"], "note": note, "outstanding_balance": _amt(left, currency)}


def revise_subscription(tk, subscription_id, plan_id=None, quantity=None, shipping_amount=None, shipping_address=None, application_context=None):
    row = _subscription(tk, subscription_id)
    if row["status"] not in ("ACTIVE", "SUSPENDED"):
        raise invalid_transition(
            f"Only an ACTIVE or SUSPENDED subscription can be revised; this one is {row['status']}.", subscription_id=row["id"], status=row["status"], allowed=["ACTIVE", "SUSPENDED"]
        )
    if all(value is None for value in (plan_id, quantity, shipping_amount, shipping_address, application_context)):
        raise validation_error("Give at least one thing to change: plan_id, quantity, shipping_amount, shipping_address or application_context.", field="subscription_id")
    current_plan = tk.get("billing_plans", row["plan_id"]) or {}
    plan = current_plan
    changes: dict[str, Any] = {}
    if plan_id is not None and plan_id != row["plan_id"]:
        plan = _usable_plan(tk, plan_id)
        if current_plan and plan.get("product_id") != current_plan.get("product_id"):
            raise validation_error("A subscription can only move to another plan of the same product.", field="plan_id", product_id=current_plan.get("product_id"))
        changes["plan_id"] = plan["id"]
    if quantity is not None or "plan_id" in changes:
        changes["quantity"] = _quantity(row.get("quantity") if quantity is None else quantity, plan)
    if shipping_amount is not None:
        value, currency = _money(shipping_amount, "shipping_amount", currency=_plan_currency(plan), zero=True)
        changes.update({"shipping_amount_value": float(value), "shipping_amount_currency": currency})
    if application_context is not None:
        if not isinstance(application_context, dict):
            raise validation_error("application_context must be an object.", field="application_context")
        changes["application_context"] = {**(_j(row.get("application_context")) or {}), **application_context}
    address = _shipping_address(shipping_address, "shipping_address")
    if address is not None:
        _save_subscriber(tk, row["id"], shipping_address=address)
    updated = tk.update("subscriptions", row["id"], changes) if changes else row
    _subscription_event(tk, row["id"], "REVISED", row["status"], None, {key: value for key, value in {**changes, "shipping_address": address}.items() if value is not None})
    return _subscription_view(tk, updated)


def patch_subscription(tk, subscription_id, patch_operations):
    row = _subscription(tk, subscription_id)
    if row["status"] in ("CANCELLED", "EXPIRED"):
        raise invalid_transition(f"A {row['status']} subscription cannot be changed.", subscription_id=row["id"], status=row["status"], allowed=["APPROVAL_PENDING", "ACTIVE", "SUSPENDED"])
    info = tk.get("subscription_billing_info", row["id"]) or {}
    currency = info.get("outstanding_balance_currency") or row.get("shipping_amount_currency") or "USD"
    subscriber = tk.get("subscribers", row["id"]) or {}
    current = {
        "custom_id": row.get("custom_id"),
        "shipping_amount": _amt(row["shipping_amount_value"], row.get("shipping_amount_currency")) if row.get("shipping_amount_value") is not None else None,
        "subscriber": {"shipping_address": _j(subscriber.get("shipping_address"))},
        "application_context": _j(row.get("application_context")),
        "billing_info": {"outstanding_balance": _amt(info.get("outstanding_balance_value") or 0, currency)},
    }
    changed = _patch(current, patch_operations, ("/custom_id", "/shipping_amount", "/subscriber/shipping_address", "/application_context", "/billing_info/outstanding_balance"), "patch_operations")
    values: dict[str, Any] = {"custom_id": _text(changed.get("custom_id"), "custom_id", most=127, required=False), "application_context": changed.get("application_context")}
    if changed.get("shipping_amount") is None:
        values.update({"shipping_amount_value": None, "shipping_amount_currency": None})
    else:
        value, code = _money(changed["shipping_amount"], "shipping_amount", currency=currency, zero=True)
        values.update({"shipping_amount_value": float(value), "shipping_amount_currency": code})
    balance = _money((changed.get("billing_info") or {}).get("outstanding_balance"), "billing_info.outstanding_balance", currency=currency, zero=True)[0]
    outstanding = _num(info.get("outstanding_balance_value")).quantize(CENT, rounding=ROUND_HALF_UP)
    if balance > outstanding:
        raise validation_error(f"The outstanding balance can only be lowered (it is {_fmt(outstanding)} {currency}).", field="billing_info.outstanding_balance", outstanding_balance=_fmt(outstanding))
    if balance != outstanding and info:
        tk.update("subscription_billing_info", row["id"], {"outstanding_balance_value": float(balance)})
    address = _shipping_address((changed.get("subscriber") or {}).get("shipping_address"), "subscriber.shipping_address")
    if address is not None:
        _save_subscriber(tk, row["id"], shipping_address=address)
    return _subscription_view(tk, tk.update("subscriptions", row["id"], values))


# --------------------------------------------------------------------------- invoices
TERM_DAYS = {"DUE_ON_RECEIPT": 0, "NET_10": 10, "NET_15": 15, "NET_30": 30, "NET_45": 45, "NET_60": 60, "NET_90": 90}
INVOICE_UNPAID = ("SENT", "UNPAID", "PARTIALLY_PAID")
INVOICE_EDITABLE = ("DRAFT", "SCHEDULED", *INVOICE_UNPAID)
SEARCH_SORTS = {
    "recipient_email": lambda view: _recipient(view).get("email_address"),
    "recipient_first_name": lambda view: (_recipient(view).get("name") or {}).get("given_name"),
    "recipient_last_name": lambda view: (_recipient(view).get("name") or {}).get("surname"),
    "recipient_business_name": lambda view: _recipient(view).get("business_name"),
    "invoice_number": lambda view: view["detail"].get("invoice_number"),
    "status": lambda view: view["status"],
    "reference": lambda view: view["detail"].get("reference"),
    "currency_code": lambda view: view["detail"].get("currency_code"),
    "memo": lambda view: view["detail"].get("memo"),
}


def _recipient(view: dict) -> dict:
    recipients = view.get("primary_recipients") or []
    return (recipients[0] or {}).get("billing_info") or {} if recipients else {}


def _invoice(tk, invoice_id: Any) -> dict:
    row = tk.get("invoices", invoice_id)
    if row is None:
        raise not_found("invoice", invoice_id)
    return row


def _invoice_payments(tk, invoice_id: Any) -> tuple[list[dict], list[dict]]:
    rows = tk.find("invoice_payments", {"invoice_id": invoice_id}, order="created_at, id")
    return [row for row in rows if row.get("payment_type") != "REFUND"], [row for row in rows if row.get("payment_type") == "REFUND"]


def _invoice_links(row: dict) -> list[dict[str, str]]:
    base = f"/v2/invoicing/invoices/{row['id']}"
    links = [_link(base)]
    if row["status"] in INVOICE_EDITABLE:
        links.append(_link(base, "replace", "PUT"))
    if row["status"] == "DRAFT":
        links += [_link(base + "/send", "send", "POST"), _link(base, "delete", "DELETE")]
    if row["status"] in INVOICE_UNPAID:
        links += [_link(base + "/remind", "remind", "POST"), _link(base + "/cancel", "cancel", "POST"), _link(base + "/payments", "record-payment", "POST")]
    return links


def _invoice_view(tk, row: dict, brief: bool = False) -> dict[str, Any]:
    detail = _j(row.get("detail"), {})
    currency = detail.get("currency_code") or "USD"
    recipients = _j(row.get("primary_recipients"), [])
    if brief:
        return {
            "id": row["id"],
            "status": row["status"],
            "detail": {key: detail.get(key) for key in ("invoice_number", "reference", "invoice_date", "currency_code", "payment_term", "memo") if detail.get(key) is not None},
            "invoicer": {key: value for key, value in (_j(row.get("invoicer")) or {}).items() if key in ("name", "email_address")},
            "primary_recipients": [{"billing_info": {key: value for key, value in ((entry or {}).get("billing_info") or {}).items() if key in ("business_name", "name", "email_address")}} for entry in recipients],
            "amount": {key: value for key, value in (_j(row.get("amount")) or {}).items() if key != "breakdown"},
            "due_amount": _j(row.get("due_amount")),
            "links": _invoice_links(row)[:1],
        }  # fmt: skip
    paid, refunded = _invoice_payments(tk, row["id"])
    items = []
    for item in tk.find("invoice_items", {"invoice_id": row["id"]}, order="position, id"):
        tax = _j(item.get("tax")) or ({"name": item.get("tax_name"), "percent": item.get("tax_percent")} if item.get("tax_percent") else None)
        items.append(
            {
                "id": item["id"],
                "name": item["name"],
                "description": item.get("description"),
                "quantity": item["quantity"],
                "unit_amount": _amt(item["unit_amount_value"], item.get("unit_amount_currency") or currency),
                "tax": tax,
                "discount": _j(item.get("discount")),
                "item_date": item.get("item_date"),
            }
        )
    return {
        "id": row["id"],
        "status": row["status"],
        "detail": detail,
        "invoicer": _j(row.get("invoicer")),
        "primary_recipients": recipients,
        "additional_recipients": _j(row.get("additional_recipients"), []),
        "items": items,
        "configuration": _j(row.get("configuration")),
        "amount": _j(row.get("amount")),
        "due_amount": _j(row.get("due_amount")),
        "payments": {
            "paid_amount": _amt(sum((_num(entry["amount_value"]) for entry in paid), Decimal(0)), currency),
            "transactions": [
                {"payment_id": entry.get("transaction_id"), "payment_date": entry.get("payment_date"), "method": entry.get("payment_method"), "amount": _amt(entry["amount_value"], entry.get("amount_currency") or currency), "note": entry.get("note")}
                for entry in paid
            ],
        },
        "refunds": {
            "refund_amount": _amt(sum((_num(entry["amount_value"]) for entry in refunded), Decimal(0)), currency),
            "transactions": [
                {"refund_id": entry.get("transaction_id"), "refund_date": entry.get("payment_date"), "method": entry.get("payment_method"), "amount": _amt(entry["amount_value"], entry.get("amount_currency") or currency)}
                for entry in refunded
            ],
        },
        "links": _invoice_links(row),
    }  # fmt: skip


def _invoice_numbers(tk, skip: Any = None) -> set[str]:
    return {str(_j(row["detail"], {}).get("invoice_number")) for row in tk.db.query("SELECT id, detail FROM invoices") if row["id"] != skip}


def _next_invoice_number(tk) -> str:
    """The last invoice's number plus one, keeping what is written before and after the digits (``INVOICE-1234`` → ``INVOICE-1235``)."""
    last = tk.db.query("SELECT detail FROM invoices ORDER BY rowid DESC LIMIT 1")
    number = str(_j(last[0]["detail"], {}).get("invoice_number") or "") if last else ""
    match = re.fullmatch(r"(.*?)(\d+)(\D*)", number)
    prefix, digits, suffix = match.groups() if match else ("", "0000", "")
    taken, value = _invoice_numbers(tk), int(digits)
    while True:
        value += 1
        candidate = f"{prefix}{value:0{len(digits)}d}{suffix}"
        if candidate not in taken:
            return candidate


def _plain(value: Decimal) -> str:
    return str(value.quantize(Decimal(1))) if value == value.to_integral_value() else str(value.normalize())


def _invoice_totals(items: Any, breakdown: Any, configuration: Any, currency: str) -> tuple[list[dict[str, Any]], dict[str, Any], Decimal]:
    """Rows for ``invoice_items`` and the invoice's amount, worked out from the line items and the extra charges of the breakdown."""
    configuration, breakdown = configuration or {}, breakdown or {}
    after_discount = configuration.get("tax_calculated_after_discount", True) is not False
    inclusive = bool(configuration.get("tax_inclusive"))
    rows, item_total, item_discount, tax_total = [], Decimal(0), Decimal(0), Decimal(0)

    def cents(number: Decimal) -> Decimal:
        return number.quantize(CENT, rounding=ROUND_HALF_UP)

    def cut_of(discount: Any, base: Decimal, field: str) -> Decimal:
        discount = discount or {}
        if discount.get("percent") not in (None, ""):
            return cents(base * _percent(discount["percent"], f"{field}.percent") / 100)
        if discount.get("amount") is not None:
            amount = discount["amount"] if isinstance(discount["amount"], dict) else {}
            return _dec(str(amount.get("value", "")).lstrip("-"), f"{field}.amount.value")
        return Decimal(0)

    for position, item in enumerate(items or []):
        field = f"items[{position}]"
        if not isinstance(item, dict):
            raise validation_error(f"{field} must be an object.", field=field)
        quantity = _dec(item.get("quantity"), f"{field}.quantity", zero=False)
        unit = item.get("unit_amount") if isinstance(item.get("unit_amount"), dict) else {}
        price = _money({"currency_code": unit.get("currency_code") or currency, "value": unit.get("value")}, f"{field}.unit_amount", currency=currency, zero=True)[0]
        line = cents(quantity * price)
        cut = cut_of(item.get("discount"), line, f"{field}.discount")
        if cut > line:
            raise validation_error(f"{field}.discount is larger than the line itself ({_fmt(line)}).", field=f"{field}.discount")
        tax = item.get("tax") or {}
        rate = _percent(tax["percent"], f"{field}.tax.percent") if tax.get("percent") not in (None, "") else None
        base = line - cut if after_discount else line
        tax_amount = Decimal(0) if rate is None else cents(base - base / (1 + rate / 100)) if inclusive else cents(base * rate / 100)
        item_total, item_discount, tax_total = item_total + line, item_discount + cut, tax_total + tax_amount
        discount = item.get("discount") or {}
        rows.append(
            {
                "name": _text(item.get("name"), f"{field}.name", most=200),
                "description": _text(item.get("description"), f"{field}.description", most=1000, required=False),
                "quantity": _plain(quantity),
                "unit_amount_value": _fmt(price),
                "unit_amount_currency": currency,
                "tax": None if rate is None else {"name": tax.get("name"), "percent": str(rate), "amount": _amt(tax_amount, currency)},
                "tax_name": tax.get("name") if rate is not None else None,
                "tax_percent": str(rate) if rate is not None else None,
                "position": position,
                "item_date": _day(item["item_date"], f"{field}.item_date").isoformat() if item.get("item_date") else None,
                "discount": {"percent": str(discount["percent"])} if discount.get("percent") not in (None, "") else {"amount": _amt(cut, currency)} if cut else None,
            }
        )
    after_items = item_total - item_discount
    invoice_discount = (breakdown.get("discount") or {}).get("invoice_discount") or {}
    invoice_cut = cut_of(invoice_discount, after_items, "amount.breakdown.discount.invoice_discount")
    shipping_in, custom_in = breakdown.get("shipping") or {}, breakdown.get("custom") or {}
    shipping = _money(shipping_in["amount"], "amount.breakdown.shipping.amount", currency=currency, zero=True)[0] if shipping_in.get("amount") is not None else Decimal(0)
    shipping_rate = _percent(shipping_in["tax"]["percent"], "amount.breakdown.shipping.tax.percent") if (shipping_in.get("tax") or {}).get("percent") not in (None, "") else None
    shipping_tax = cents(shipping * shipping_rate / 100) if shipping_rate is not None else Decimal(0)
    custom = _money(custom_in["amount"], "amount.breakdown.custom.amount", currency=currency, zero=True)[0] if custom_in.get("amount") is not None else Decimal(0)
    tax_total += shipping_tax
    total = after_items - invoice_cut + shipping + custom + (shipping_tax if inclusive else tax_total)
    if total < 0:
        raise validation_error("The discounts are larger than the invoice.", field="amount.breakdown.discount")
    parts: dict[str, Any] = {"item_total": _amt(item_total, currency)}
    discounts: dict[str, Any] = {}
    if item_discount:
        discounts["item_discount"] = _amt(-item_discount, currency)
    if invoice_cut:
        discounts["invoice_discount"] = {**({"percent": str(invoice_discount["percent"])} if invoice_discount.get("percent") not in (None, "") else {}), "amount": _amt(-invoice_cut, currency)}
    if discounts:
        parts["discount"] = discounts
    if tax_total:
        parts["tax_total"] = _amt(tax_total, currency)
    if shipping_in.get("amount") is not None:
        parts["shipping"] = {"amount": _amt(shipping, currency), **({"tax": {**shipping_in["tax"], "amount": _amt(shipping_tax, currency)}} if shipping_rate is not None else {})}
    if custom_in.get("amount") is not None:
        parts["custom"] = {"label": custom_in.get("label"), "amount": _amt(custom, currency)}
    return rows, {"currency_code": currency, "value": _fmt(total), "breakdown": parts}, total


def _invoice_values(tk, invoice_id: str, detail: Any, invoicer: Any, primary_recipients: Any, additional_recipients: Any, items: Any, configuration: Any, amount: Any, current: dict | None = None):
    """Everything an invoice stores, checked: the column values, the item rows and the total."""
    if not isinstance(detail, dict):
        raise validation_error("detail must be an object.", field="detail")
    old = _j(current.get("detail"), {}) if current else {}
    currency = str(detail.get("currency_code") or "").upper()
    if not CURRENCY.fullmatch(currency):
        raise validation_error("detail.currency_code must be a three-letter currency code such as USD.", field="detail.currency_code")
    invoice_date = _day(detail.get("invoice_date") or old.get("invoice_date") or tk.today(), "detail.invoice_date")
    number = _text(detail.get("invoice_number"), "detail.invoice_number", most=127, required=False) or old.get("invoice_number") or _next_invoice_number(tk)
    if number in _invoice_numbers(tk, skip=invoice_id):
        raise conflict(f"Invoice number {number} is already in use.", field="detail.invoice_number", invoice_number=number)
    term = detail.get("payment_term") or {}
    term_type = term.get("term_type") or ("DUE_ON_DATE_SPECIFIED" if term.get("due_date") else "DUE_ON_RECEIPT")
    if term_type == "DUE_ON_DATE_SPECIFIED":
        due = _day(term.get("due_date"), "detail.payment_term.due_date")
        if due < invoice_date:
            raise validation_error("detail.payment_term.due_date cannot be before the invoice date.", field="detail.payment_term.due_date")
    elif term_type in TERM_DAYS:
        due = invoice_date + timedelta(days=TERM_DAYS[term_type])
    else:
        raise validation_error(f"detail.payment_term.term_type must be one of {', '.join(TERM_DAYS)}, DUE_ON_DATE_SPECIFIED.", field="detail.payment_term.term_type")
    metadata = old.get("metadata") or {
        "create_time": tk.ctx.now_iso(),
        "recipient_view_url": f"https://www.paypal.com/invoice/p/#{invoice_id}",
        "invoicer_view_url": f"https://www.paypal.com/invoice/details/{invoice_id}",
    }
    texts = {key: _text(detail.get(key), f"detail.{key}", most=4000, required=False) for key in ("reference", "note", "terms_and_conditions", "memo")}
    clean = {"invoice_number": number, "invoice_date": invoice_date.isoformat(), "currency_code": currency, **texts, "payment_term": {"term_type": term_type, "due_date": due.isoformat()}, "metadata": metadata}
    if invoicer is not None and not isinstance(invoicer, dict):
        raise validation_error("invoicer must be an object.", field="invoicer")
    if invoicer and invoicer.get("email_address") and not EMAIL.fullmatch(str(invoicer["email_address"])):
        raise validation_error("invoicer.email_address is not an e-mail address.", field="invoicer.email_address")
    recipients = primary_recipients or []
    if not isinstance(recipients, list):
        raise validation_error("primary_recipients must be a list.", field="primary_recipients")
    for index, entry in enumerate(recipients):
        email = ((entry or {}).get("billing_info") or {}).get("email_address") if isinstance(entry, dict) else None
        if not isinstance(entry, dict) or (email and not EMAIL.fullmatch(str(email))):
            raise validation_error(f"primary_recipients[{index}] must be an object whose billing_info holds a valid e-mail address.", field=f"primary_recipients[{index}]")
    copies = additional_recipients or []
    if not isinstance(copies, list) or not all(isinstance(entry, str) and EMAIL.fullmatch(entry) for entry in copies):
        raise validation_error("additional_recipients must be a list of e-mail addresses.", field="additional_recipients")
    configuration = configuration or None
    if configuration is not None and not isinstance(configuration, dict):
        raise validation_error("configuration must be an object.", field="configuration")
    if configuration and configuration.get("template_id") and tk.get("invoice_templates", configuration["template_id"]) is None:
        raise not_found("invoice template", configuration["template_id"], field="configuration.template_id")
    if amount is not None and not isinstance(amount, dict):
        raise validation_error("amount must be an object.", field="amount")
    if items:
        rows, total_amount, total = _invoice_totals(items, (amount or {}).get("breakdown"), configuration, currency)
    else:  # an invoice without line items is worth the amount given for it
        rows, total = [], _money({"currency_code": (amount or {}).get("currency_code") or currency, "value": (amount or {}).get("value", "0.00")}, "amount", currency=currency, zero=True)[0]
        total_amount = {"currency_code": currency, "value": _fmt(total)}
    minimum = ((configuration or {}).get("partial_payment") or {}).get("minimum_amount_due")
    if minimum is not None and _money(minimum, "configuration.partial_payment.minimum_amount_due", currency=currency, zero=True)[0] > total:
        raise validation_error("configuration.partial_payment.minimum_amount_due cannot be more than the invoice total.", field="configuration.partial_payment.minimum_amount_due", total=_fmt(total))
    values = {
        "detail": {key: value for key, value in clean.items() if value is not None},
        "invoicer": invoicer,
        "primary_recipients": recipients,
        "additional_recipients": copies,
        "configuration": configuration,
        "amount": total_amount,
        "due_date": due.isoformat(),
    }
    return values, rows, total


def _store_items(tk, invoice_id: Any, rows: list[dict[str, Any]]) -> None:
    tk.delete("invoice_items", {"invoice_id": invoice_id})
    for row in rows:
        tk.insert("invoice_items", {"invoice_id": invoice_id, **row})


def _notify(tk, invoice_id: Any, kind: str, subject: Any, note: Any, send_to_invoicer: Any, send_to_recipient: Any, additional_recipients: Any) -> dict:
    """Record a notification about an invoice. Nothing is e-mailed from a gym; the request is kept."""
    copies = additional_recipients or []
    if not isinstance(copies, list) or not all(isinstance(entry, str) and EMAIL.fullmatch(entry) for entry in copies):
        raise validation_error("additional_recipients must be a list of e-mail addresses.", field="additional_recipients")
    return tk.insert(
        "invoice_notifications",
        {
            "id": _uid(tk, "invoice_notifications", "id", 12, "NTF-"),
            "invoice_id": invoice_id,
            "kind": kind,
            "subject": _text(subject, "subject", most=4000, required=False),
            "note": _text(note, "note", most=4000, required=False),
            "send_to_invoicer": 1 if send_to_invoicer is None else int(bool(send_to_invoicer)),
            "send_to_recipient": 1 if send_to_recipient is None else int(bool(send_to_recipient)),
            "additional_recipients": copies,
        },
    )


def generate_invoice_number(tk):
    return {"invoice_number": _next_invoice_number(tk)}


def create_invoice(tk, detail, invoicer=None, primary_recipients=None, additional_recipients=None, items=None, configuration=None, amount=None, payments=None, refunds=None, paypal_request_id=None):
    if payments or (refunds or {}).get("transactions"):
        raise validation_error("A new invoice is a draft without payments. Record payments and refunds with record_payment / record_invoice_refund once it is sent.", field="payments")
    invoice_id = _uid(tk, "invoices", "id", 16, "INV2-", group=4)
    values, rows, total = _invoice_values(tk, invoice_id, detail, invoicer, primary_recipients, additional_recipients, items, configuration, amount)
    currency = values["detail"]["currency_code"]
    row = tk.insert("invoices", {"id": invoice_id, "status": "DRAFT", **values, "due_amount": _amt(total, currency), "merchant_id": _tenant(tk, "invoices", "merchant_id")})
    _store_items(tk, invoice_id, rows)
    return _invoice_view(tk, row)


def _invoice_field(view: dict, name: str) -> Any:
    if name in view:
        return view[name]
    if name in ("invoice_number", "invoice_date", "currency_code", "reference", "memo"):
        return view["detail"].get(name)
    raise validation_error(
        f"Unknown field {name!r}. Available: {', '.join(view)}, invoice_number, invoice_date, currency_code, reference, memo.", field="fields"
    )


def list_invoices(tk, page=None, page_size=None, total_required=None, fields=None):
    rows = tk.find("invoices", order="create_time DESC, rowid DESC")
    shown, totals = _page(rows, page, page_size, total_required, default=20, most=100)
    views = [_invoice_view(tk, row, brief=True) for row in shown]
    wanted = [name.strip() for name in str(fields or "").split(",") if name.strip()]
    if wanted and wanted != ["all"]:
        views = [{"id": view["id"], **{name: _invoice_field(view, name) for name in wanted}} for view in views]
    return {"items": views, **totals, "links": [_link("/v2/invoicing/invoices")]}


def get_invoice_details(tk, invoice_id):
    return _invoice_view(tk, _invoice(tk, invoice_id))


def update_invoice(tk, invoice_id, detail, invoicer, primary_recipients, items, additional_recipients=None, configuration=None, amount=None, send_to_recipient=None, send_to_invoicer=None):
    row = _invoice(tk, invoice_id)
    if row["status"] not in INVOICE_EDITABLE:
        raise invalid_transition(f"A {row['status']} invoice cannot be changed any more.", invoice_id=row["id"], status=row["status"], allowed=list(INVOICE_EDITABLE))
    values, rows, total = _invoice_values(tk, row["id"], detail, invoicer, primary_recipients, additional_recipients, items, configuration, amount, current=row)
    currency = values["detail"]["currency_code"]
    old_amount, old_due = _j(row.get("amount"), {}), _j(row.get("due_amount"), {})
    paid = _num(old_amount.get("value")) - _num(old_due.get("value")) if row["status"] != "DRAFT" else Decimal(0)
    if paid > 0 and currency != (old_amount.get("currency_code") or currency):
        raise validation_error("The currency of an invoice that already has payments cannot be changed.", field="detail.currency_code")
    if total < paid:
        raise validation_error(f"The new total is less than what has already been paid ({_fmt(paid)} {currency}).", field="items", paid=_fmt(paid))
    updated = tk.update("invoices", row["id"], {**values, "due_amount": _amt(total - max(paid, Decimal(0)), currency)})
    _store_items(tk, row["id"], rows)
    if row["status"] != "DRAFT":
        _notify(tk, row["id"], "UPDATE", None, None, send_to_invoicer, send_to_recipient, None)
    return _invoice_view(tk, updated)


def delete_invoice(tk, invoice_id):
    row = _invoice(tk, invoice_id)
    if row["status"] not in ("DRAFT", "SCHEDULED"):
        raise invalid_transition(
            f"Only a DRAFT or SCHEDULED invoice can be deleted; this one is {row['status']}. Cancel it instead.", invoice_id=row["id"], status=row["status"], allowed=["DRAFT", "SCHEDULED"]
        )
    for table in ("invoice_items", "invoice_payments", "invoice_notifications"):
        tk.delete(table, {"invoice_id": row["id"]})
    tk.delete("invoices", {"id": row["id"]})
    return {"id": row["id"], "deleted": True}


def send_invoice(tk, invoice_id, subject=None, note=None, send_to_invoicer=None, send_to_recipient=None, additional_recipients=None):
    row = _invoice(tk, invoice_id)
    if row["status"] != "DRAFT":
        raise invalid_transition(f"Only a DRAFT invoice can be sent; this one is {row['status']}.", invoice_id=row["id"], status=row["status"], allowed=["DRAFT"])
    recipients = [((entry or {}).get("billing_info") or {}).get("email_address") for entry in _j(row.get("primary_recipients"), [])]
    if send_to_recipient is not False and not any(recipients):
        raise validation_error("The invoice has no recipient with an e-mail address; add one with update_invoice or pass send_to_recipient=false.", field="invoice_id")
    scheduled = str(_j(row.get("detail"), {}).get("invoice_date") or "") > tk.today()
    _notify(tk, row["id"], "SEND", subject, note, send_to_invoicer, send_to_recipient, additional_recipients)
    return _invoice_view(tk, tk.update("invoices", row["id"], {"status": "SCHEDULED" if scheduled else "SENT"}))


def remind_invoice(tk, invoice_id, subject=None, note=None, send_to_invoicer=None, send_to_recipient=None, additional_recipients=None):
    row = _invoice(tk, invoice_id)
    if row["status"] not in INVOICE_UNPAID:
        raise invalid_transition(
            f"A reminder can only be sent for an invoice that is waiting for payment; this one is {row['status']}.", invoice_id=row["id"], status=row["status"], allowed=list(INVOICE_UNPAID)
        )
    today = tk.today()
    sent = sum(1 for entry in tk.find("invoice_notifications", {"invoice_id": row["id"], "kind": "REMINDER"}) if str(_iso(entry.get("created_at")) or "")[:10] == today)
    if sent >= REMINDERS_PER_DAY:
        raise limit_exceeded(f"Only {REMINDERS_PER_DAY} reminders can be sent for an invoice per day.", invoice_id=row["id"], limit=REMINDERS_PER_DAY, sent_today=sent)
    reminder = _notify(tk, row["id"], "REMINDER", subject, note, send_to_invoicer, send_to_recipient, additional_recipients)
    return {
        "invoice_id": row["id"],
        "status": row["status"],
        "reminder": {"id": reminder["id"], "subject": reminder.get("subject"), "note": reminder.get("note"), "additional_recipients": _j(reminder.get("additional_recipients"), [])},
        "reminders_sent_today": sent + 1,
    }


def cancel_invoice(tk, invoice_id, subject=None, note=None, send_to_invoicer=None, send_to_recipient=None, additional_recipients=None):
    row = _invoice(tk, invoice_id)
    allowed = ("SCHEDULED", *INVOICE_UNPAID)
    if row["status"] not in allowed:
        hint = " Delete the draft instead." if row["status"] == "DRAFT" else ""
        raise invalid_transition(f"Only a sent invoice can be cancelled; this one is {row['status']}.{hint}", invoice_id=row["id"], status=row["status"], allowed=list(allowed))
    _notify(tk, row["id"], "CANCEL", subject, note, send_to_invoicer, send_to_recipient, additional_recipients)
    return _invoice_view(tk, tk.update("invoices", row["id"], {"status": "CANCELLED"}))


def _due(row: dict) -> tuple[Decimal, Decimal, str]:
    amount, due = _j(row.get("amount"), {}), _j(row.get("due_amount"), {})
    return _num(amount.get("value")), _num(due.get("value")), amount.get("currency_code") or _j(row.get("detail"), {}).get("currency_code") or "USD"


def _settle(tk, row: dict, due: Decimal, currency: str) -> dict:
    """Store what is still due and the status that follows from the money that is on the invoice."""
    total = _due(row)[0]
    paid, refunded = _invoice_payments(tk, row["id"])
    refunds = sum((_num(entry["amount_value"]) for entry in refunded), Decimal(0))
    payments = sum((_num(entry["amount_value"]) for entry in paid), Decimal(0))
    if refunds > 0:
        status = "REFUNDED" if refunds >= payments else "PARTIALLY_REFUNDED"
    elif due <= 0:
        status = "PAID"
    elif due < total or paid:
        status = "PARTIALLY_PAID"
    else:
        status = "SENT"
    return tk.update("invoices", row["id"], {"status": status, "due_amount": _amt(max(due, Decimal(0)), currency)})


def record_payment(tk, invoice_id, method, amount, payment_id=None, note=None, payment_date=None, shipping_info=None):
    row = _invoice(tk, invoice_id)
    if row["status"] not in INVOICE_UNPAID:
        raise invalid_transition(
            f"A payment can only be recorded on an invoice that is waiting for payment; this one is {row['status']}.", invoice_id=row["id"], status=row["status"], allowed=list(INVOICE_UNPAID)
        )
    _total, due, currency = _due(row)
    value = _money(amount, "amount", currency=currency)[0]
    if value > due:
        raise validation_error(f"The payment is more than the {_fmt(due)} {currency} still due on this invoice.", field="amount.value", due_amount=_fmt(due), currency_code=currency)
    if method == "PAYPAL" and not payment_id:
        raise validation_error("payment_id (the PayPal transaction) is required when method is PAYPAL.", field="payment_id")
    transaction_id = _text(payment_id, "payment_id", most=22, required=False) or _uid(tk, "invoice_payments", "transaction_id", 12, "EXTR-")
    if tk.first("invoice_payments", {"invoice_id": row["id"], "transaction_id": transaction_id}) is not None:
        raise conflict(f"Payment {transaction_id} is already recorded on this invoice.", field="payment_id", payment_id=transaction_id)
    paid_on = _day(payment_date, "payment_date").isoformat() if payment_date is not None else tk.today()
    tk.insert(
        "invoice_payments",
        {
            "id": _uid(tk, "invoice_payments", "id", 12, "PAY-"),
            "invoice_id": row["id"],
            "payment_type": "PAYMENT",
            "payment_method": method,
            "payment_date": paid_on,
            "amount_value": _fmt(value),
            "amount_currency": currency,
            "transaction_id": transaction_id,
            "note": _text(note, "note", most=2000, required=False),
            "shipping_info": json.dumps(shipping_info) if shipping_info is not None else None,
            "created_by": str(tk.principal_id()),
            "merchant_id": row.get("merchant_id"),
            "is_partial": 0 if value == due else 1,
            "remaining_balance": _fmt(due - value),
        },
    )
    updated = _settle(tk, row, due - value, currency)
    return {"payment_id": transaction_id, "invoice_id": row["id"], "status": updated["status"], "amount": _amt(value, currency), "due_amount": _j(updated["due_amount"])}


def _invoice_transaction(tk, invoice_id: Any, transaction_id: Any, refund: bool) -> dict:
    label = "refund" if refund else "payment"
    for entry in tk.find("invoice_payments", {"invoice_id": invoice_id, "transaction_id": transaction_id}):
        if (entry.get("payment_type") == "REFUND") == refund:
            return entry
    raise not_found(f"invoice {label}", transaction_id, invoice_id=invoice_id)


def delete_invoice_payment(tk, invoice_id, transaction_id):
    row = _invoice(tk, invoice_id)
    entry = _invoice_transaction(tk, row["id"], transaction_id, refund=False)
    paid, refunded = _invoice_payments(tk, row["id"])
    left = sum((_num(other["amount_value"]) for other in paid), Decimal(0)) - _num(entry["amount_value"])
    if sum((_num(other["amount_value"]) for other in refunded), Decimal(0)) > left:
        raise conflict("This payment has been refunded; delete the refund first.", invoice_id=row["id"], transaction_id=transaction_id)
    tk.delete("invoice_payments", {"id": entry["id"]})
    total, due, currency = _due(row)
    updated = _settle(tk, row, min(total, due + _num(entry["amount_value"])), currency)
    return {"invoice_id": row["id"], "transaction_id": transaction_id, "deleted": True, "status": updated["status"], "due_amount": _j(updated["due_amount"])}


def record_invoice_refund(tk, invoice_id, amount, method, refund_date=None):
    row = _invoice(tk, invoice_id)
    allowed = ("PAID", "MARKED_AS_PAID", "PARTIALLY_PAID", "PARTIALLY_REFUNDED")
    if row["status"] not in allowed:
        raise invalid_transition(f"A refund can only be recorded on an invoice that has been paid; this one is {row['status']}.", invoice_id=row["id"], status=row["status"], allowed=list(allowed))
    _total, due, currency = _due(row)
    paid, refunded = _invoice_payments(tk, row["id"])
    refundable = sum((_num(entry["amount_value"]) for entry in paid), Decimal(0)) - sum((_num(entry["amount_value"]) for entry in refunded), Decimal(0))
    value = _money(amount, "amount", currency=currency)[0]
    if value > refundable:
        raise validation_error(f"Only {_fmt(max(refundable, Decimal(0)))} {currency} of the payments on this invoice can still be refunded.", field="amount.value", refundable=_fmt(max(refundable, Decimal(0))))
    refund_id = _uid(tk, "invoice_payments", "transaction_id", 12, "RFND-")
    tk.insert(
        "invoice_payments",
        {
            "id": _uid(tk, "invoice_payments", "id", 12, "REF-"),
            "invoice_id": row["id"],
            "payment_type": "REFUND",
            "payment_method": method,
            "payment_date": _day(refund_date, "refund_date").isoformat() if refund_date is not None else tk.today(),
            "amount_value": _fmt(value),
            "amount_currency": currency,
            "transaction_id": refund_id,
            "created_by": str(tk.principal_id()),
            "merchant_id": row.get("merchant_id"),
            "is_partial": 0 if value == refundable else 1,
            "remaining_balance": _fmt(due),
        },
    )
    updated = _settle(tk, row, due, currency)
    return {"refund_id": refund_id, "invoice_id": row["id"], "status": updated["status"], "amount": _amt(value, currency)}


def delete_invoice_refund(tk, invoice_id, transaction_id):
    row = _invoice(tk, invoice_id)
    entry = _invoice_transaction(tk, row["id"], transaction_id, refund=True)
    tk.delete("invoice_payments", {"id": entry["id"]})
    _total, due, currency = _due(row)
    updated = _settle(tk, row, due, currency)
    return {"invoice_id": row["id"], "transaction_id": transaction_id, "deleted": True, "status": updated["status"]}


def generate_invoice_qr_code(tk, invoice_id, width=None, height=None, action=None):
    row = _invoice(tk, invoice_id)
    width, height = _whole(500 if width is None else width, "width", 150, 500), _whole(500 if height is None else height, "height", 150, 500)
    metadata = _j(row.get("detail"), {}).get("metadata") or {}
    action = action or "pay"
    url = metadata.get("recipient_view_url" if action == "pay" else "invoicer_view_url") or f"https://www.paypal.com/invoice/{'p/#' if action == 'pay' else 'details/'}{row['id']}"
    return {
        "invoice_id": row["id"],
        "action": action,
        "width": width,
        "height": height,
        "url": url,
        "image": None,
        "note": "This gym does not draw images. The QR code of this invoice encodes the address in 'url'.",
    }


def search_invoices(
    tk, email=None, recipient_first_name=None, recipient_last_name=None, recipient_business_name=None, invoice_number=None, status=None, reference=None,
    currency_code=None, memo=None, total_amount_range=None, invoice_date_range=None, due_date_range=None, payment_date_range=None, creation_date_range=None,
    search_terms=None, page=None, page_size=None, total_required=None, sort_by=None, sort_order=None,
):  # fmt: skip
    def has(text: Any, wanted: Any) -> bool:
        return wanted is None or str(wanted).lower() in str(text or "").lower()

    def span(given: Any, field: str) -> tuple[str, str] | None:
        if given is None:
            return None
        start, end = _day((given or {}).get("start"), f"{field}.start"), _day((given or {}).get("end"), f"{field}.end")
        if end < start:
            raise validation_error(f"{field}.end must not be before {field}.start.", field=f"{field}.end")
        return start.isoformat(), end.isoformat()

    def inside(value: Any, bounds: tuple[str, str] | None) -> bool:
        return bounds is None or (value is not None and bounds[0] <= str(value)[:10] <= bounds[1])

    amounts = None
    if total_amount_range is not None:
        low, low_code = _money((total_amount_range or {}).get("lower_amount"), "total_amount_range.lower_amount", zero=True)
        high, _code = _money((total_amount_range or {}).get("upper_amount"), "total_amount_range.upper_amount", currency=low_code, zero=True)
        if high < low:
            raise validation_error("total_amount_range.upper_amount must not be below lower_amount.", field="total_amount_range.upper_amount")
        amounts = (low, high, low_code)
    dates, dues, paid_on, created = (span(given, name) for given, name in ((invoice_date_range, "invoice_date_range"), (due_date_range, "due_date_range"), (payment_date_range, "payment_date_range"), (creation_date_range, "creation_date_range")))  # fmt: skip
    terms = []
    for index, term in enumerate(search_terms or []):
        name, operator = (term or {}).get("field"), (term or {}).get("operator") or "="
        if name not in SEARCH_SORTS or operator not in ("=", "==", "eq", "contains", "like"):
            raise validation_error(
                f"search_terms[{index}]: field must be one of {', '.join(SEARCH_SORTS)} and operator one of =, contains.", field=f"search_terms[{index}]", fields=list(SEARCH_SORTS)
            )
        terms.append((name, str(term.get("value") or "").lower(), operator in ("contains", "like")))
    found = []
    for row in tk.find("invoices", order="create_time DESC, rowid DESC"):
        view = _invoice_view(tk, row, brief=True)
        detail, recipient, total = view["detail"], _recipient(view), view.get("amount") or {}
        if status and row["status"] not in status:
            continue
        if not (has(recipient.get("email_address"), email) and has((recipient.get("name") or {}).get("given_name"), recipient_first_name)):
            continue
        if not (has((recipient.get("name") or {}).get("surname"), recipient_last_name) and has(recipient.get("business_name"), recipient_business_name)):
            continue
        if not (has(detail.get("invoice_number"), invoice_number) and has(detail.get("reference"), reference) and has(detail.get("memo"), memo)):
            continue
        if currency_code and detail.get("currency_code") != currency_code:
            continue
        if amounts and not (total.get("currency_code") == amounts[2] and amounts[0] <= _num(total.get("value")) <= amounts[1]):
            continue
        if not (inside(detail.get("invoice_date"), dates) and inside((detail.get("payment_term") or {}).get("due_date"), dues) and inside(row.get("create_time"), created)):
            continue
        if paid_on and not any(inside(entry.get("payment_date"), paid_on) for entry in _invoice_payments(tk, row["id"])[0]):
            continue
        if any((needle not in str(SEARCH_SORTS[name](view) or "").lower()) if partial else (str(SEARCH_SORTS[name](view) or "").lower() != needle) for name, needle, partial in terms):
            continue
        found.append(view)
    if sort_by:
        found.sort(key=lambda view: str(SEARCH_SORTS[sort_by](view) or "").lower(), reverse=(sort_order or "desc") == "desc")
    shown, totals = _page(found, page, page_size, True if total_required is None else total_required, default=20, most=100)
    return {"items": shown, **totals, "links": [_link("/v2/invoicing/search-invoices", "self", "POST")]}


# --------------------------------------------------------------------------- invoice templates
def _template(tk, template_id: Any, *, change: bool = False) -> dict:
    row = tk.get("invoice_templates", template_id)
    if row is None:
        raise not_found("invoice template", template_id)
    if change and row.get("standard_template"):
        raise permission_denied("This is one of PayPal's standard templates; it cannot be changed or deleted.", template_id=row["id"])
    return row


def _template_view(row: dict, brief: bool = False) -> dict[str, Any]:
    view = {"id": row["id"], "name": row["name"], "default_template": bool(row.get("default_template")), "standard_template": bool(row.get("standard_template"))}
    if brief:
        return view
    return {
        **view,
        "unit_of_measure": row.get("unit_of_measure"),
        "template_info": _j(row.get("template_info")),
        "settings": _j(row.get("settings")),
        "links": [_link(f"/v2/invoicing/templates/{row['id']}"), _link(f"/v2/invoicing/templates/{row['id']}", "replace", "PUT"), _link(f"/v2/invoicing/templates/{row['id']}", "delete", "DELETE")],
    }


def _template_values(tk, name: Any, default_template: Any, unit_of_measure: Any, template_info: Any, settings: Any, skip: Any = None) -> dict[str, Any]:
    name = _text(name, "name", most=500)
    for other in tk.find("invoice_templates", {"name": name}):
        if other["id"] != skip:
            raise conflict(f"An invoice template named {name!r} already exists.", name=name, id=other["id"])
    for label, value in (("template_info", template_info), ("settings", settings)):
        if value is not None and not isinstance(value, dict):
            raise validation_error(f"{label} must be an object.", field=label)
    if unit_of_measure not in (None, "QUANTITY", "HOURS", "AMOUNT"):
        raise validation_error("unit_of_measure must be QUANTITY, HOURS or AMOUNT.", field="unit_of_measure")
    return {"name": name, "default_template": bool(default_template), "unit_of_measure": unit_of_measure or "QUANTITY", "template_info": template_info, "settings": settings}


def _only_default(tk, template_id: Any) -> None:
    tk.db.execute("UPDATE invoice_templates SET default_template = 0 WHERE id != :id AND default_template = 1", {"id": template_id})


def create_invoice_template(tk, name, default_template=None, unit_of_measure=None, template_info=None, settings=None):
    values = _template_values(tk, name, default_template, unit_of_measure, template_info, settings)
    if tk.count("invoice_templates", {"standard_template": 0}) >= MAX_TEMPLATES:
        raise limit_exceeded(f"A merchant can have at most {MAX_TEMPLATES} invoice templates.", limit=MAX_TEMPLATES)
    row = tk.insert("invoice_templates", {"id": _uid(tk, "invoice_templates", "id", 17, "TEMP-"), "standard_template": 0, **values})
    if row.get("default_template"):
        _only_default(tk, row["id"])
    return _template_view(row)


def list_invoice_templates(tk, page=None, page_size=None, fields=None):
    rows = tk.find("invoice_templates", order="standard_template, name, id")
    shown, totals = _page(rows, page, page_size, True, default=20, most=100)
    return {"templates": [_template_view(row, brief=fields == "none") for row in shown], **totals, "links": [_link("/v2/invoicing/templates")]}


def get_invoice_template(tk, template_id):
    return _template_view(_template(tk, template_id))


def update_invoice_template(tk, template_id, name, default_template=None, template_info=None, settings=None, unit_of_measure=None, prefer_representation=None):
    row = _template(tk, template_id, change=True)
    updated = tk.update("invoice_templates", row["id"], _template_values(tk, name, default_template, unit_of_measure, template_info, settings, skip=row["id"]))
    if updated.get("default_template"):
        _only_default(tk, row["id"])
    return _template_view(updated) if prefer_representation is not False else {"id": row["id"]}


def delete_invoice_template(tk, template_id):
    row = _template(tk, template_id, change=True)
    tk.delete("invoice_templates", {"id": row["id"]})
    return {"id": row["id"], "deleted": True}


# --------------------------------------------------------------------------- reports
TRANSACTION_PARTS = ("transaction_info", "payer_info", "shipping_info", "auction_info", "cart_info", "incentive_info", "store_info")
MAX_REPORT_DAYS = 31
BALANCE_YEARS = 3


def _blank(value: Any) -> Any:
    return None if value == "" else value


def _transaction_info(row: dict, with_balance: bool) -> dict[str, Any]:
    currency = row.get("transaction_currency")
    return {
        "paypal_account_id": row.get("paypal_account_id"),
        "transaction_id": row["transaction_id"],
        "transaction_event_code": row.get("transaction_event_code"),
        "transaction_type": row.get("transaction_type"),
        "transaction_initiation_date": _iso(row.get("transaction_initiation_date")),
        "transaction_updated_date": _iso(row.get("transaction_updated_date")),
        "transaction_amount": _amt(row.get("transaction_amount"), currency),
        "fee_amount": _amt(row.get("fee_amount"), row.get("fee_currency") or currency),
        "shipping_amount": _amt(row.get("shipping_amount"), currency),
        "transaction_status": row.get("transaction_status"),
        "transaction_subject": _blank(row.get("transaction_subject")),
        "transaction_note": _blank(row.get("transaction_note")),
        "invoice_id": _blank(row.get("invoice_id")),
        "custom_field": _blank(row.get("custom_field")),
        "protection_eligibility": _blank(row.get("protection_eligibility")),
        "payment_method_type": _blank(row.get("payment_method_type")),
        "instrument_type": _blank(row.get("instrument_type")),
        "instrument_sub_type": _blank(row.get("instrument_sub_type")),
        "bank_reference_id": _blank(row.get("bank_reference_id")),
        "balance_affecting": bool(row.get("balance_affecting")),
        "ending_balance": _amt(row.get("ending_balance"), currency) if with_balance else None,
        "available_balance": _amt(row.get("available_balance"), currency) if with_balance else None,
    }


def list_transactions(
    tk, start_date, end_date, transaction_id=None, transaction_type=None, transaction_status=None, transaction_amount=None, transaction_currency=None,
    payment_instrument_type=None, store_id=None, terminal_id=None, fields=None, balance_affecting_records_only=None, page_size=None, page=None,
):  # fmt: skip
    start, end = _when(start_date, "start_date"), _when(end_date, "end_date")
    if end < start:
        raise validation_error("end_date must not be before start_date.", field="end_date")
    if end - start > timedelta(days=MAX_REPORT_DAYS):
        raise validation_error(f"The date range can cover at most {MAX_REPORT_DAYS} days.", field="end_date", max_days=MAX_REPORT_DAYS)
    wanted = [name.strip() for name in str(fields or "transaction_info").split(",") if name.strip()]
    if "all" in wanted:
        wanted = list(TRANSACTION_PARTS)
    unknown = [name for name in wanted if name not in TRANSACTION_PARTS]
    if unknown:
        raise validation_error(f"fields: unknown part(s) {', '.join(unknown)}. Use all or any of {', '.join(TRANSACTION_PARTS)}.", field="fields", allowed=["all", *TRANSACTION_PARTS])
    code = None
    if transaction_type is not None:
        code = str(transaction_type).strip().upper()
        kinds = sorted({str(row["kind"]).upper() for row in tk.db.query("SELECT DISTINCT transaction_type AS kind FROM reporting_transactions WHERE transaction_type IS NOT NULL")})
        if not re.fullmatch(r"T\d{4}", code) and code not in kinds:
            raise validation_error(f"transaction_type must be an event code such as T0006, or one of the kinds the data uses: {', '.join(kinds)}.", field="transaction_type", kinds=kinds)
    span = None
    if transaction_amount is not None:
        match = re.fullmatch(r"\s*(-?\d+)\s+TO\s+(-?\d+)\s*", str(transaction_amount).replace("%20", " "), re.IGNORECASE)
        if not match or int(match.group(1)) > int(match.group(2)):
            raise validation_error('transaction_amount must be a range in cents such as "500 TO 1005" (5.00 to 10.05).', field="transaction_amount")
        span = (Decimal(match.group(1)) / 100, Decimal(match.group(2)) / 100)
    if transaction_currency is not None and not CURRENCY.fullmatch(str(transaction_currency)):
        raise validation_error("transaction_currency must be a three-letter currency code such as USD.", field="transaction_currency")
    filtered = any(value is not None for value in (transaction_id, transaction_type, transaction_status, transaction_amount, transaction_currency, payment_instrument_type, store_id, terminal_id))
    found = []
    for row in tk.find("reporting_transactions", {"deleted": 0}, order="transaction_initiation_date, id"):
        moment = _parse(row.get("transaction_initiation_date"))
        store = _j(row.get("store_info")) or {}
        if moment is None or not start <= moment <= end:
            continue
        if (balance_affecting_records_only or "Y") == "Y" and not row.get("balance_affecting"):
            continue
        if transaction_id is not None and row["transaction_id"] != transaction_id:
            continue
        if code is not None and code not in (row.get("transaction_event_code"), str(row.get("transaction_type") or "").upper()):
            continue
        if transaction_status is not None and row.get("transaction_status") != transaction_status:
            continue
        if span is not None and not span[0] <= _num(row.get("transaction_amount")) <= span[1]:
            continue
        if transaction_currency is not None and row.get("transaction_currency") != transaction_currency:
            continue
        if payment_instrument_type is not None and row.get("instrument_type") != payment_instrument_type:
            continue
        if (store_id is not None and store.get("store_id") != store_id) or (terminal_id is not None and store.get("terminal_id") != terminal_id):
            continue
        found.append(row)
    shown, totals = _page(found, page, page_size, True, default=100, most=500)
    details = []
    for row in shown:
        entry: dict[str, Any] = {}
        for part in wanted:
            entry[part] = _transaction_info(row, not filtered) if part == "transaction_info" else _j(_blank(row.get(part)))
        details.append(entry)
    newest = tk.db.query("SELECT MAX(transaction_updated_date) AS at, MIN(paypal_account_id) AS account FROM reporting_transactions WHERE deleted = 0")[0]
    return {
        "transaction_details": details,
        "account_number": newest["account"],
        "start_date": _iso(start_date),
        "end_date": _iso(end_date),
        "last_refreshed_datetime": _iso(newest["at"]),
        "page": 1 if page is None else page,
        **totals,
        "links": [_link("/v1/reporting/transactions")],
    }


def list_balances(tk, as_of_time=None, currency_code=None):
    moment = None
    if as_of_time is not None:
        moment = _when(as_of_time, "as_of_time")
        if moment > tk.ctx.now():
            raise validation_error("as_of_time cannot be in the future.", field="as_of_time", now=tk.ctx.now_iso())
        if moment < tk.ctx.now() - timedelta(days=365 * BALANCE_YEARS):
            raise validation_error(f"Balances are kept for {BALANCE_YEARS} years; as_of_time is older than that.", field="as_of_time")
    if currency_code is not None and not CURRENCY.fullmatch(str(currency_code)):
        raise validation_error("currency_code must be a three-letter currency code such as USD.", field="currency_code")

    def latest(table: str, unit: str) -> list[dict]:
        newest: dict[tuple, dict] = {}
        for row in tk.find(table, {"deleted": 0}, order="as_of_time, id"):
            taken = _parse(row.get("as_of_time"))
            if moment is None or (taken is not None and taken <= moment):
                newest[(row["account_id"], row[unit])] = row  # a later reading replaces an earlier one
        return sorted(newest.values(), key=lambda row: (row["account_id"], row[unit]))

    balances = [row for row in latest("reporting_balances", "currency") if currency_code is None or row["currency"] == currency_code]
    crypto = latest("reporting_crypto_balances", "asset_symbol") if currency_code is None else []
    times = [row.get("as_of_time") for row in (*balances, *crypto) if row.get("as_of_time")]
    refreshed = [row.get("last_refresh_time") for row in (*balances, *crypto) if row.get("last_refresh_time")]
    return {
        "balances": [
            {
                "account_id": row["account_id"],
                "currency": row["currency"],
                "primary": bool(row.get("is_primary")),
                "total_balance": _amt(row.get("total_balance"), row["currency"]),
                "available_balance": _amt(row.get("available_balance"), row["currency"]),
                "withheld_balance": _amt(row.get("withheld_balance"), row["currency"]),
                "pending_balance": _amt(row.get("pending_balance"), row["currency"]),
                "reserve_balance": _amt(row.get("reserve_balance"), row["currency"]),
                "instant_balance": _amt(row.get("instant_balance"), row["currency"]),
                "as_of_time": _iso(row.get("as_of_time")),
            }
            for row in balances
        ],
        "crypto_balances": [{"account_id": row["account_id"], "asset_symbol": row["asset_symbol"], "quantity": row["quantity"], "as_of_time": _iso(row.get("as_of_time"))} for row in crypto],
        "as_of_time": _iso(as_of_time) if as_of_time is not None else _iso(max(times)) if times else None,
        "last_refresh_time": _iso(max(refreshed)) if refreshed else None,
    }


# --------------------------------------------------------------------------- shipment tracking
def _tracker_values(tk, entry: dict, field: str = "") -> dict[str, Any]:
    """Checked column values for a new tracker, from the arguments of the tracking tools."""
    prefix = f"{field}." if field else ""
    number = _tracking_number(entry.get("tracking_number"), f"{prefix}tracking_number")
    if entry.get("last_updated_time") is not None:
        _when(entry["last_updated_time"], f"{prefix}last_updated_time")
    if entry.get("quantity") is not None:
        _whole(entry["quantity"], f"{prefix}quantity", 1, 1_000_000)
    return {
        "tracking_number": number,
        "tracking_number_type": entry.get("tracking_number_type"),
        "status": entry.get("status"),
        "carrier": _carrier(entry.get("carrier"), entry.get("carrier_name_other"), number),
        "shipment_date": entry.get("shipment_date"),
        "quantity": entry.get("quantity"),
        "notify_buyer": None if entry.get("notify_buyer") is None else int(bool(entry["notify_buyer"])),
        "shipment_direction": entry.get("shipment_direction") or "FORWARD",
        "shipment_uploader": entry.get("shipment_uploader") or "MERCHANT",
        "account_id": entry.get("account_id"),
        "tracking_url": _url(entry.get("tracking_url"), f"{prefix}tracking_url"),
    }


def add_shipping_tracker(
    tk, transaction_id, status, tracking_number=None, carrier_name_other=None, notify_buyer=None, shipment_direction=None, tracking_url=None,
    fulfillment_provider=None, tracking_number_type=None, shipment_date=None, carrier=None, last_updated_time=None,
):  # fmt: skip
    values = _tracker_values(
        tk,
        {
            "status": status, "tracking_number": tracking_number, "carrier": carrier, "carrier_name_other": carrier_name_other, "notify_buyer": notify_buyer,
            "shipment_direction": shipment_direction, "tracking_url": tracking_url, "tracking_number_type": tracking_number_type, "shipment_date": shipment_date,
            "last_updated_time": last_updated_time,
        },
    )  # fmt: skip
    provider = _text(fulfillment_provider, "fulfillment_provider", most=100, required=False)
    description = "Tracking information added" + (f" (fulfilment by {provider})" if provider else "")
    return _tracker_view(_new_tracker(tk, transaction_id, values, description))


def list_shipping_trackers(tk, transaction_id, tracking_number=None, account_id=None):
    transaction_id = _text(transaction_id, "transaction_id", most=50)
    rows = [
        row
        for row in tk.find("shipping_trackers", {"transaction_id": transaction_id, "deleted": 0})
        if (tracking_number is None or row.get("tracking_number") == tracking_number) and (account_id is None or row.get("account_id") == account_id)
    ]
    return {"trackers": [_tracker_view(row) for row in rows], "total_items": len(rows), "links": [_link(f"/v1/shipping/trackers?transaction_id={transaction_id}")]}


def get_shipping_tracker(tk, id, account_id=None):  # noqa: A002
    row = _find_tracker(tk, id)
    if row is None or (account_id is not None and row.get("account_id") != account_id):
        raise not_found("tracker", id)
    return _tracker_view(row)


def update_shipping_tracker(
    tk, id, transaction_id=None, tracking_number=None, tracking_number_type=None, status=None, shipment_date=None, carrier=None, carrier_name_other=None, notify_buyer=None,
):  # noqa: A002  # fmt: skip
    row = _find_tracker(tk, id)
    if row is None:
        raise not_found("tracker", id)
    if transaction_id is not None and transaction_id != row["transaction_id"]:
        raise validation_error("transaction_id must be the transaction of the tracker named by id.", field="transaction_id", expected=row["transaction_id"])
    number = _tracking_number(tracking_number, "tracking_number")
    if number is not None and row.get("tracking_number") and number != row["tracking_number"]:
        raise validation_error("tracking_number must be the tracking number of the tracker named by id.", field="tracking_number", expected=row["tracking_number"])
    changes: dict[str, Any] = {}
    if number is not None and not row.get("tracking_number"):
        changes["tracking_number"] = number
    if tracking_number_type is not None:
        changes["tracking_number_type"] = tracking_number_type
    if shipment_date is not None:
        changes["shipment_date"] = _day(str(shipment_date)[:10], "shipment_date").isoformat()
    if carrier is not None or carrier_name_other is not None:
        changes["carrier"] = _carrier(carrier, carrier_name_other, None)
    if notify_buyer is not None:
        changes["notify_buyer"] = int(bool(notify_buyer))
    if status is not None and status not in TRACKER_STATUSES:
        raise validation_error(f"status must be one of {', '.join(TRACKER_STATUSES)}.", field="status", allowed=list(TRACKER_STATUSES))
    if not changes and status is None:
        raise validation_error("Give at least one thing to change: status, shipment_date, carrier, tracking_number, tracking_number_type or notify_buyer.", field="id")
    if (changes.get("tracking_number") or row.get("tracking_number")) and not (changes.get("carrier") or row.get("carrier")):
        raise validation_error("carrier is required when a tracking number is given.", field="carrier")
    _open_tracker(row)
    if changes:
        row = tk.update("shipping_trackers", row["transaction_id"], changes)
    if status is not None:
        row = _set_tracker_status(tk, row, status)
    return _tracker_view(row)


def add_shipping_trackers_batch(tk, trackers):
    if not isinstance(trackers, list) or not 1 <= len(trackers) <= 20:
        raise validation_error("trackers must list 1 to 20 trackers.", field="trackers", max_items=20)
    prepared, seen = [], set()
    for index, entry in enumerate(trackers):
        field = f"trackers[{index}]"
        if not isinstance(entry, dict):
            raise validation_error(f"{field} must be an object.", field=field)
        transaction = _text(entry.get("transaction_id"), f"{field}.transaction_id", most=50)
        if transaction in seen:
            raise validation_error(f"{field}: transaction {transaction} appears twice in this batch.", field=f"{field}.transaction_id")
        seen.add(transaction)
        prepared.append((transaction, _tracker_values(tk, entry, field)))
    rows = [_new_tracker(tk, transaction, values, "Tracking information added (batch)") for transaction, values in prepared]
    return {
        "tracker_identifiers": [
            {"transaction_id": row["transaction_id"], "tracking_number": row.get("tracking_number"), "links": [_link(f"/v1/shipping/trackers/{_tracker_id(row)}")]} for row in rows
        ],
        "links": [_link("/v1/shipping/trackers-batch", "self", "POST")],
    }


# --------------------------------------------------------------------------- disputes
DISPUTE_STAGES = ("INQUIRY", "CHARGEBACK", "PRE_ARBITRATION", "ARBITRATION")
#: Statuses in which the two parties still talk to each other (PayPal is not reviewing yet).
NEGOTIABLE = ("OPEN", "WAITING_FOR_BUYER_RESPONSE", "WAITING_FOR_SELLER_RESPONSE")
OFFER_TYPES = ("REFUND", "REFUND_WITH_REPLACEMENT", "REFUND_WITH_RETURN")
ACCEPT_CLAIM_TYPES = ("REFUND", "REFUND_WITH_RETURN", "PARTIAL_REFUND", "REFUND_WITH_RETURN_SHIPMENT_LABEL")
ACCEPT_CLAIM_REASONS = (
    "DID_NOT_SHIP_ITEM", "TOO_TIME_CONSUMING", "LOST_IN_MAIL", "NOT_ABLE_TO_WIN", "COMPANY_POLICY", "REASON_NOT_SET", "MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED",
    "MERCHANDISE_OR_SERVICE_NOT_RECEIVED", "UNAUTHORIZED_TRANSACTION", "DUPLICATE_TRANSACTION", "CREDIT_NOT_PROCESSED", "CANCELLED_RECURRING_BILLING",
    "PROBLEM_WITH_REMITTANCE", "OTHER",
)  # fmt: skip
MAX_FILE_BYTES = 10 * 1024 * 1024


def _dispute(tk, dispute_id: Any) -> dict:
    row = tk.get("disputes", dispute_id)
    if row is None:
        raise not_found("dispute", dispute_id)
    return row


def _resolved(row: dict) -> bool:
    return "RESOLVED" in (row.get("dispute_state"), row.get("status"))


def _in_negotiation(row: dict) -> bool:
    return not _resolved(row) and row.get("dispute_life_cycle_stage") == "INQUIRY" and row.get("status") in NEGOTIABLE


def _unresolved(row: dict, what: str) -> None:
    if _resolved(row):
        raise invalid_transition(f"This dispute is resolved; {what}.", dispute_id=row["dispute_id"], status=row["status"], dispute_state=row.get("dispute_state"))


def _negotiating(row: dict, what: str) -> None:
    _unresolved(row, f"{what} is no longer possible")
    if not _in_negotiation(row):
        raise invalid_transition(
            f"{what} is only possible in the INQUIRY stage while PayPal is not reviewing the dispute; this one is {row.get('dispute_life_cycle_stage')} / {row['status']}.",
            dispute_id=row["dispute_id"], status=row["status"], stage=row.get("dispute_life_cycle_stage"), allowed=list(NEGOTIABLE),
        )  # fmt: skip


def _pending_offer(tk, dispute_id: Any) -> dict | None:
    return tk.first("dispute_offers", {"dispute_id": dispute_id, "status": "PENDING"}, order="created_at DESC, rowid DESC")


def _return_offer(tk, row: dict) -> dict | None:
    """The accepted "refund once the item is back" offer of an unresolved dispute, if there is one."""
    if _resolved(row):
        return None
    return tk.first("dispute_offers", {"dispute_id": row["dispute_id"], "status": "ACCEPTED", "offer_type": "REFUND_WITH_RETURN"}, order="created_at DESC, rowid DESC")


def _appealable(tk, row: dict) -> bool:
    """A resolved dispute the merchant did not win and did not settle himself (the seed's resolved disputes carry no outcome and count as lost)."""
    outcome = tk.get("dispute_outcomes", row["dispute_id"])
    return _resolved(row) and (outcome is None or (outcome["outcome_code"] == "RESOLVED_BUYER_FAVOUR" and outcome.get("decided_by") == "PAYPAL"))


def _dispute_actions(tk, row: dict) -> list[str]:
    """The dispute tools that would be accepted right now (the tools themselves apply the same rules)."""
    if _resolved(row):
        return ["appeal_dispute"] if _appealable(tk, row) else []
    actions = ["update_customer_dispute", "accept_dispute_claim", "update_dispute_lifecycle"]
    pending, returning = _pending_offer(tk, row["dispute_id"]), _return_offer(tk, row)
    if _in_negotiation(row):
        actions.append("send_dispute_message")
        if not pending and not returning:
            actions.append("make_dispute_offer")
    if pending:
        actions += ["accept_dispute_offer", "deny_dispute_offer"]
    if returning:
        actions.append("acknowledge_dispute_return_item")
    if row.get("dispute_life_cycle_stage") == "INQUIRY":
        actions.append("escalate_dispute")
    else:
        actions.append("provide_dispute_supporting_info")
    actions.append("adjudicate_dispute" if row["status"] == "UNDER_REVIEW" else "provide_dispute_evidence")
    return actions


def _offer_view(row: dict) -> dict[str, Any]:
    return {
        "id": row["id"],
        "offer_type": row["offer_type"],
        "status": row["status"],
        "offer_amount": _amt(row.get("offer_amount_value"), row.get("offer_amount_currency")),
        "note": row.get("note"),
        "return_shipping_address": _j(row.get("return_shipping_address")),
        "invoice_id": row.get("invoice_id"),
        "response_note": row.get("response_note"),
        "offer_time": _iso(row.get("created_at")),
        "response_time": _iso(row.get("responded_at")),
    }


def _dispute_view(tk, row: dict, brief: bool = False) -> dict[str, Any]:
    dispute_id = row["dispute_id"]
    currency = row.get("dispute_amount_currency") or "USD"
    base = f"/v1/customer/disputes/{dispute_id}"
    view = {
        "dispute_id": dispute_id,
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "reason": row.get("reason"),
        "status": row["status"],
        "dispute_state": row.get("dispute_state"),
        "dispute_life_cycle_stage": row.get("dispute_life_cycle_stage"),
        "dispute_channel": row.get("dispute_channel"),
        "dispute_amount": _amt(row.get("dispute_amount_value"), currency),
        "disputed_transaction_id": row.get("disputed_transaction_id"),
    }
    if brief:
        return {**view, "links": [_link(base)]}
    outcome = tk.get("dispute_outcomes", dispute_id)
    details = tk.get("dispute_communication_details", dispute_id)
    actions = _dispute_actions(tk, row)
    options: dict[str, Any] = {"actions": actions}
    if "accept_dispute_claim" in actions:
        options["accept_claim"] = {"accept_claim_types": list(ACCEPT_CLAIM_TYPES)}
    if "make_dispute_offer" in actions:
        options["make_offer"] = {"offer_types": list(OFFER_TYPES)}
    return {
        **view,
        "external_id": row.get("external_id"),
        "disputed_transactions": [
            {
                "buyer_transaction_id": row.get("buyer_transaction_id"),
                "seller_transaction_id": row.get("seller_transaction_id"),
                "buyer": {"name": row.get("buyer_name"), "email": row.get("buyer_email")},
                "seller": {"name": row.get("seller_name"), "email": row.get("seller_email"), "merchant_id": row.get("merchant_id")},
            }
        ],
        "buyer_message": row.get("buyer_message"),
        "seller_response": row.get("seller_response"),
        "messages": [
            {"id": entry["id"], "posted_by": entry["posted_by"], "time_posted": _iso(entry.get("time_posted")), "content": entry.get("content")}
            for entry in tk.find("dispute_messages", {"dispute_id": dispute_id}, order="time_posted, rowid")
        ],
        "evidences": [
            {"id": entry["id"], "evidence_type": entry["evidence_type"], "evidence_info": _j(entry.get("evidence_info"), {}), "time_posted": _iso(entry.get("time_posted"))}
            for entry in tk.find("dispute_evidence", {"dispute_id": dispute_id}, order="time_posted, rowid")
        ],
        "offers": [_offer_view(entry) for entry in tk.find("dispute_offers", {"dispute_id": dispute_id}, order="created_at, rowid")],
        "dispute_outcome": {
            "outcome_code": outcome["outcome_code"],
            "amount_refunded": _amt(outcome.get("amount_refunded_value"), outcome.get("amount_refunded_currency") or currency),
            "decided_by": outcome.get("decided_by"),
            "accept_claim_type": outcome.get("accept_claim_type"),
            "accept_claim_reason": outcome.get("accept_claim_reason"),
            "note": outcome.get("note"),
            "invoice_id": outcome.get("invoice_id"),
            "return_shipping_address": _j(outcome.get("return_shipping_address")),
            "return_shipment_info": _j(outcome.get("return_shipment_info")),
        }
        if outcome
        else None,
        "communication_details": {"email": details.get("email"), "note": details.get("note"), "time_posted": _iso(details.get("updated_at"))} if details else None,
        "internal_notes": row.get("notes"),
        "seller_response_due_date": _iso(row.get("seller_response_due_date")),
        "buyer_response_due_date": _iso(row.get("buyer_response_due_date")),
        "resolved_time": _iso(row.get("resolved_time")),
        "allowed_response_options": options,
        "links": [_link(base), *(_link(f"{base}/{action.replace('_dispute', '').replace('_', '-')}", action, "POST") for action in actions if action != "update_customer_dispute")],
    }


def _set_dispute(tk, row: dict, **changes: Any) -> dict:
    return tk.update("disputes", row["dispute_id"], changes)


def _touch_dispute(tk, row: dict) -> dict:
    return tk.update("disputes", row["dispute_id"], {"update_time": tk.now("disputes", "update_time")})


def _dispute_message(tk, row: dict, posted_by: str, content: str) -> dict:
    return tk.insert(
        "dispute_messages",
        {
            "id": _uid(tk, "dispute_messages", "id", 6, "MSG-", alphabet=DIGITS),
            "dispute_id": row["dispute_id"],
            "posted_by": posted_by,
            "time_posted": tk.now("dispute_messages", "time_posted"),
            "content": content,
        },
    )


def _evidence_row(tk, row: dict, kind: str, info: dict[str, Any]) -> dict:
    return tk.insert(
        "dispute_evidence",
        {
            "id": _uid(tk, "dispute_evidence", "id", 6, "EVD-", alphabet=DIGITS),
            "dispute_id": row["dispute_id"],
            "evidence_type": kind,
            "evidence_info": {key: value for key, value in info.items() if value not in (None, "", [], {})},
            "time_posted": tk.now("dispute_evidence", "time_posted"),
        },
    )


def _evidences(evidences: Any, field: str, default: str | None = None) -> list[tuple[str, dict[str, Any]]]:
    """Checked evidence items: their type and what is kept of them (notes, document names, references). No file leaves or enters the gym."""
    if not isinstance(evidences, list) or len(evidences) > 100:
        raise validation_error(f"{field} must be a list of at most 100 evidence items.", field=field)
    checked = []
    for index, item in enumerate(evidences):
        name = f"{field}[{index}]"
        if not isinstance(item, dict):
            raise validation_error(f"{name} must be an object.", field=name)
        kind = str(item.get("evidence_type") or default or "").strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,99}", kind):
            raise validation_error(f"{name}.evidence_type must be an evidence type in capitals, for example PROOF_OF_FULFILLMENT.", field=f"{name}.evidence_type")
        documents = []
        for position, document in enumerate(item.get("documents") or []):
            documents.append(_text(document.get("name") if isinstance(document, dict) else document, f"{name}.documents[{position}].name", most=255))
        info = {
            "note": _text(item.get("notes"), f"{name}.notes", most=2000, required=False),
            "document_name": documents[0] if documents else None,
            "documents": documents if len(documents) > 1 else None,
            "uploaded_by": "SELLER",
            "item_id": item.get("item_id"),
            **{key: item[key] for key in ("evidence_info", "tracking_info", "refund_ids", "return_shipping_address") if item.get(key)},
        }
        if len([key for key, value in info.items() if value not in (None, "", [], {})]) < 2:
            raise validation_error(f"{name} is empty: give documents, notes or evidence_info.", field=name)
        checked.append((kind, info))
    return checked


def _address(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not re.fullmatch(r"[A-Z]{2}|C2", str(value.get("country_code") or "")):
        raise validation_error(f"{field} must be an address object with a two-letter country_code.", field=field)
    return {key: part for key, part in value.items() if part not in (None, "", {})}


def _cancel_offers(tk, row: dict) -> None:
    for offer in tk.find("dispute_offers", {"dispute_id": row["dispute_id"], "status": "PENDING"}):
        tk.update("dispute_offers", offer["id"], {"status": "CANCELLED", "responded_at": tk.now("dispute_offers", "responded_at")})


def _resolve(tk, row: dict, outcome_code: str, refunded: Any, decided_by: str, **extra: Any) -> dict:
    values = {
        "outcome_code": outcome_code,
        "amount_refunded_value": _fmt(refunded),
        "amount_refunded_currency": row.get("dispute_amount_currency") or "USD",
        "decided_by": decided_by,
        **{key: value for key, value in extra.items() if value is not None},
    }
    if tk.get("dispute_outcomes", row["dispute_id"]) is None:
        tk.insert("dispute_outcomes", {"dispute_id": row["dispute_id"], **values})
    else:
        tk.update("dispute_outcomes", row["dispute_id"], values)
    _cancel_offers(tk, row)
    return _set_dispute(tk, row, status="RESOLVED", dispute_state="RESOLVED", resolved_time=tk.now("disputes", "resolved_time"))


def list_customer_disputes(tk, start_time=None, disputed_transaction_id=None, dispute_state=None, update_time_before=None, update_time_after=None, page_size=None, next_page_token=None):
    since = _when(start_time, "start_time") if start_time is not None else None
    before = _when(update_time_before, "update_time_before") if update_time_before is not None else None
    after = _when(update_time_after, "update_time_after") if update_time_after is not None else None
    size = 10 if page_size is None else _whole(page_size, "page_size", 1, 50)
    if next_page_token is not None and not str(next_page_token).isdigit():
        raise validation_error("next_page_token is not a token this tool returned.", field="next_page_token")
    offset = int(next_page_token or 0)
    found = []
    for row in tk.find("disputes", {"dispute_state": dispute_state} if dispute_state else None, order="create_time DESC, dispute_id"):
        created, updated = _parse(row.get("create_time")), _parse(row.get("update_time"))
        if since is not None and (created is None or created < since):
            continue
        if (before is not None and (updated is None or updated >= before)) or (after is not None and (updated is None or updated <= after)):
            continue
        if disputed_transaction_id is not None and disputed_transaction_id not in (row.get("disputed_transaction_id"), row.get("buyer_transaction_id"), row.get("seller_transaction_id")):
            continue
        found.append(row)
    return {
        "items": [_dispute_view(tk, row, brief=True) for row in found[offset : offset + size]],
        "total_items": len(found),
        "next_page_token": str(offset + size) if offset + size < len(found) else None,
        "links": [_link("/v1/customer/disputes")],
    }


def get_customer_dispute(tk, dispute_id):
    return _dispute_view(tk, _dispute(tk, dispute_id))


def update_customer_dispute(tk, dispute_id, communication_detail=None, internal_notes=None, patch_operations=None):
    row = _dispute(tk, dispute_id)
    if communication_detail is None and internal_notes is None and not patch_operations:
        raise validation_error("Give communication_detail, internal_notes or patch_operations.", field="communication_detail")
    stored = tk.get("dispute_communication_details", row["dispute_id"]) or {}
    current: dict[str, Any] = {"communication_details": {"email": stored.get("email"), "note": stored.get("note")}, "internal_notes": row.get("notes")}
    if patch_operations:
        if not isinstance(patch_operations, list) or not all(isinstance(op, dict) for op in patch_operations):
            raise validation_error("patch_operations must be a list of operations.", field="patch_operations")
        # The tool calls the object communication_detail, PayPal's API communication_details: both spellings work in a path.
        renamed = [{**op, **{key: re.sub(r"^/communication_detail(?=/|$)", "/communication_details", op[key]) for key in ("path", "from") if isinstance(op.get(key), str)}} for op in patch_operations]
        current = _patch(current, renamed, ("/communication_details", "/internal_notes"), "patch_operations")
    if communication_detail is not None:
        if not isinstance(communication_detail, dict):
            raise validation_error("communication_detail must be an object.", field="communication_detail")
        current["communication_details"] = {**(current.get("communication_details") or {}), **communication_detail}
    if internal_notes is not None:
        current["internal_notes"] = internal_notes
    details = current.get("communication_details") or {}
    if not isinstance(details, dict) or set(details) - {"email", "note"}:
        raise validation_error("communication_detail can hold an email and a note.", field="communication_detail", allowed=["email", "note"])
    if details.get("email") is not None and not EMAIL.fullmatch(str(details["email"])):
        raise validation_error("communication_detail.email is not an e-mail address.", field="communication_detail.email")
    note = _text(details.get("note"), "communication_detail.note", most=2000, required=False)
    notes = _text(current.get("internal_notes"), "internal_notes", most=2000, required=False)
    _unresolved(row, "it can no longer be updated")
    if details.get("email") is not None or note is not None or stored:
        values = {"email": details.get("email"), "note": note}
        if stored:
            tk.update("dispute_communication_details", row["dispute_id"], values)
        else:
            tk.insert("dispute_communication_details", {"dispute_id": row["dispute_id"], **values})
    return _dispute_view(tk, _touch_dispute(tk, _set_dispute(tk, row, notes=notes)))


def send_dispute_message(tk, dispute_id, message):
    row = _dispute(tk, dispute_id)
    content = _text(message, "message", most=2000)
    _negotiating(row, "Sending a message")
    _dispute_message(tk, row, "SELLER", content)
    return _dispute_view(tk, _set_dispute(tk, row, status="WAITING_FOR_BUYER_RESPONSE", dispute_state="REQUIRED_OTHER_PARTY_ACTION"))


def provide_dispute_evidence(tk, dispute_id, evidences=None, return_shipping_address=None):
    row = _dispute(tk, dispute_id)
    if not evidences and return_shipping_address is None:
        raise validation_error("Give at least one evidence item or a return_shipping_address.", field="evidences")
    checked = _evidences(evidences or [], "evidences")
    address = _address(return_shipping_address, "return_shipping_address") if return_shipping_address is not None else None
    _unresolved(row, "evidence can no longer be provided")
    if row["status"] == "UNDER_REVIEW":
        raise invalid_transition(
            "PayPal is already reviewing this dispute; evidence can only be provided before that. In a claim stage, use provide_dispute_supporting_info.",
            dispute_id=row["dispute_id"], status=row["status"], allowed=list(NEGOTIABLE),
        )  # fmt: skip
    for kind, info in checked:
        _evidence_row(tk, row, kind, info)
    if address is not None:
        _evidence_row(tk, row, "RETURN_SHIPPING_ADDRESS", {"return_shipping_address": address, "uploaded_by": "SELLER"})
    return _dispute_view(tk, _set_dispute(tk, row, status="UNDER_REVIEW", dispute_state="UNDER_PAYPAL_REVIEW"))


def provide_dispute_supporting_info(tk, dispute_id, notes=None, file_name=None, file_content=None):
    row = _dispute(tk, dispute_id)
    notes = _text(notes, "notes", most=2000, required=False)
    name = _text(file_name, "file_name", most=255, required=False)
    size = None
    if file_content is not None:
        if name is None:
            raise validation_error("file_name is required when file_content is given.", field="file_name")
        try:
            size = len(base64.b64decode(str(file_content), validate=True))
        except (ValueError, binascii.Error):
            raise validation_error("file_content must be Base64 text.", field="file_content") from None
        if size > MAX_FILE_BYTES:
            raise validation_error("The file is larger than 10 MB.", field="file_content", max_bytes=MAX_FILE_BYTES)
    if notes is None and name is None:
        raise validation_error("Give notes or a file (file_name, with file_content).", field="notes")
    _unresolved(row, "supporting information can no longer be provided")
    stage = row.get("dispute_life_cycle_stage")
    if stage == "INQUIRY":
        raise invalid_transition(
            "Supporting information is for the CHARGEBACK, PRE_ARBITRATION and ARBITRATION stages; this dispute is still in the INQUIRY stage.",
            dispute_id=row["dispute_id"], stage=stage, allowed=list(DISPUTE_STAGES[1:]),
        )  # fmt: skip
    # Only the file's name and size are kept: the gym stores no documents.
    _evidence_row(tk, row, "SUPPORTING_INFO", {"note": notes, "document_name": name, "size_bytes": size, "uploaded_by": "SELLER", "dispute_life_cycle_stage": stage})
    return _dispute_view(tk, _touch_dispute(tk, row))


def update_dispute_lifecycle(tk, dispute_id, stage):
    row = _dispute(tk, dispute_id)
    if stage not in DISPUTE_STAGES:
        raise validation_error(f"stage must be one of {', '.join(DISPUTE_STAGES)}.", field="stage", allowed=list(DISPUTE_STAGES))
    _unresolved(row, "its stage cannot be changed")
    return _dispute_view(tk, _set_dispute(tk, row, dispute_life_cycle_stage=stage))


def make_dispute_offer(
    tk, dispute_id, note, offer_type, offer_amount_currency=None, offer_amount_value=None, return_address_line_1=None, return_address_line_2=None, return_address_line_3=None,
    return_address_city=None, return_address_state=None, return_address_country_code=None, return_address_postal_code=None, invoice_id=None,
):  # fmt: skip
    row = _dispute(tk, dispute_id)
    note = _text(note, "note", most=2000)
    if offer_type not in OFFER_TYPES:
        raise validation_error(f"offer_type must be one of {', '.join(OFFER_TYPES)}.", field="offer_type", allowed=list(OFFER_TYPES))
    currency, total = row.get("dispute_amount_currency") or "USD", _num(row.get("dispute_amount_value"))
    if offer_amount_value is None or offer_amount_currency is None:
        raise validation_error("offer_amount_value and offer_amount_currency are required: every kind of offer includes a refund.", field="offer_amount_value")
    if str(offer_amount_currency).upper() != currency:
        raise validation_error(f"offer_amount_currency must be {currency}, the currency of the dispute.", field="offer_amount_currency", expected=currency)
    value = _dec(offer_amount_value, "offer_amount_value", zero=False)
    if value > total:
        raise validation_error(f"The offer cannot be more than the disputed amount ({_fmt(total)} {currency}).", field="offer_amount_value", dispute_amount=_fmt(total))
    address = {
        "address_line_1": return_address_line_1, "address_line_2": return_address_line_2, "address_line_3": return_address_line_3, "admin_area_2": return_address_city,
        "admin_area_1": return_address_state, "postal_code": return_address_postal_code, "country_code": return_address_country_code,
    }  # fmt: skip
    address = {key: str(part) for key, part in address.items() if part not in (None, "")}
    if offer_type == "REFUND_WITH_RETURN":
        missing = [name for name, key in (("return_address_line_1", "address_line_1"), ("return_address_city", "admin_area_2"), ("return_address_country_code", "country_code")) if key not in address]
        if missing:
            raise validation_error(f"A REFUND_WITH_RETURN offer needs a return address: {', '.join(missing)} missing.", field=missing[0], missing=missing)
    if "country_code" in address and not re.fullmatch(r"[A-Z]{2}|C2", address["country_code"]):
        raise validation_error("return_address_country_code must be a two-letter country code such as US.", field="return_address_country_code")
    _negotiating(row, "Making an offer")
    pending, returning = _pending_offer(tk, row["dispute_id"]), _return_offer(tk, row)
    if pending or returning:
        raise conflict(
            "This dispute already has an offer the customer has not answered." if pending else "The customer accepted a return offer on this dispute; acknowledge the returned item instead.",
            dispute_id=row["dispute_id"], offer_id=(pending or returning)["id"],
        )  # fmt: skip
    tk.insert(
        "dispute_offers",
        {
            "id": _uid(tk, "dispute_offers", "id", 6, "OFR-", alphabet=DIGITS),
            "dispute_id": row["dispute_id"],
            "offer_type": offer_type,
            "offer_amount_value": _fmt(value),
            "offer_amount_currency": currency,
            "note": note,
            "return_shipping_address": address or None,
            "invoice_id": _text(invoice_id, "invoice_id", most=127, required=False),
            "status": "PENDING",
        },
    )
    return _dispute_view(tk, _set_dispute(tk, row, status="WAITING_FOR_BUYER_RESPONSE", dispute_state="REQUIRED_OTHER_PARTY_ACTION"))


def _answer_offer(tk, row: dict, status: str, note: Any) -> dict:
    _unresolved(row, "its offers can no longer be answered")
    offer = _pending_offer(tk, row["dispute_id"])
    if offer is None:
        raise invalid_transition("This dispute has no offer waiting for an answer.", dispute_id=row["dispute_id"], status=row["status"])
    return tk.update("dispute_offers", offer["id"], {"status": status, "response_note": note, "responded_at": tk.now("dispute_offers", "responded_at")})


def accept_dispute_offer(tk, dispute_id, note=None):
    row = _dispute(tk, dispute_id)
    offer = _answer_offer(tk, row, "ACCEPTED", _text(note, "note", most=2000, required=False))
    if offer["offer_type"] == "REFUND_WITH_RETURN":  # the refund follows once the merchant has the item back
        return _dispute_view(tk, _set_dispute(tk, row, status="WAITING_FOR_SELLER_RESPONSE", dispute_state="REQUIRED_ACTION"))
    return _dispute_view(tk, _resolve(tk, row, "RESOLVED_WITH_PAYOUT", offer["offer_amount_value"], "BUYER", note=offer.get("response_note"), invoice_id=offer.get("invoice_id")))


def deny_dispute_offer(tk, dispute_id, note):
    row = _dispute(tk, dispute_id)
    _answer_offer(tk, row, "DENIED", _text(note, "note", most=2000))
    return _dispute_view(tk, _set_dispute(tk, row, status="WAITING_FOR_SELLER_RESPONSE", dispute_state="REQUIRED_ACTION"))


def escalate_dispute(tk, dispute_id, note=None):
    row = _dispute(tk, dispute_id)
    note = _text(note, "note", most=2000, required=False)
    _unresolved(row, "it cannot be escalated")
    if row.get("dispute_life_cycle_stage") != "INQUIRY":
        raise invalid_transition(
            f"Only a dispute in the INQUIRY stage can be escalated to a claim; this one is already in the {row.get('dispute_life_cycle_stage')} stage.",
            dispute_id=row["dispute_id"], stage=row.get("dispute_life_cycle_stage"), allowed=["INQUIRY"],
        )  # fmt: skip
    _cancel_offers(tk, row)
    if note:
        _dispute_message(tk, row, "SELLER", note)
    return _dispute_view(tk, _set_dispute(tk, row, dispute_life_cycle_stage="CHARGEBACK", status="UNDER_REVIEW", dispute_state="UNDER_PAYPAL_REVIEW"))


def appeal_dispute(tk, dispute_id, evidences=None, return_shipping_address=None):
    row = _dispute(tk, dispute_id)
    if not evidences:
        raise validation_error("An appeal needs new evidence: give at least one item in evidences.", field="evidences")
    checked = _evidences(evidences, "evidences")
    address = _address(return_shipping_address, "return_shipping_address") if return_shipping_address is not None else None
    if not _resolved(row):
        raise invalid_transition(f"Only a resolved dispute can be appealed; this one is {row['status']}.", dispute_id=row["dispute_id"], status=row["status"], allowed=["RESOLVED"])
    if not _appealable(tk, row):
        outcome = tk.get("dispute_outcomes", row["dispute_id"]) or {}
        raise invalid_transition(
            "Only a dispute that PayPal decided against the merchant can be appealed; this one was won, settled by an offer or accepted by the merchant.",
            dispute_id=row["dispute_id"], outcome_code=outcome.get("outcome_code"), decided_by=outcome.get("decided_by"),
        )  # fmt: skip
    for kind, info in checked:
        _evidence_row(tk, row, kind, {**info, "appeal": True})
    if address is not None:
        _evidence_row(tk, row, "RETURN_SHIPPING_ADDRESS", {"return_shipping_address": address, "uploaded_by": "SELLER", "appeal": True})
    tk.delete("dispute_outcomes", {"dispute_id": row["dispute_id"]})
    return _dispute_view(tk, _set_dispute(tk, row, status="UNDER_REVIEW", dispute_state="UNDER_PAYPAL_REVIEW", dispute_life_cycle_stage="ARBITRATION", resolved_time=None))


def accept_dispute_claim(tk, id, note, accept_claim_reason=None, accept_claim_type=None, invoice_id=None, refund_amount=None, return_shipping_address=None, return_shipment_info=None):  # noqa: A002
    row = _dispute(tk, id)
    note = _text(note, "note", most=2000)
    kind, reason = accept_claim_type or "REFUND", accept_claim_reason or "REASON_NOT_SET"
    if kind not in ACCEPT_CLAIM_TYPES:
        raise validation_error(f"accept_claim_type must be one of {', '.join(ACCEPT_CLAIM_TYPES)}.", field="accept_claim_type", allowed=list(ACCEPT_CLAIM_TYPES))
    if reason not in ACCEPT_CLAIM_REASONS:
        raise validation_error(f"accept_claim_reason must be one of {', '.join(ACCEPT_CLAIM_REASONS)}.", field="accept_claim_reason", allowed=list(ACCEPT_CLAIM_REASONS))
    currency, total = row.get("dispute_amount_currency") or "USD", _num(row.get("dispute_amount_value"))
    value = total
    if kind == "PARTIAL_REFUND" and refund_amount is None:
        raise validation_error("refund_amount is required for a PARTIAL_REFUND.", field="refund_amount")
    if refund_amount is not None:
        value = _money(refund_amount, "refund_amount", currency=currency)[0]
        if value > total or (kind != "PARTIAL_REFUND" and value != total):
            raise validation_error(
                f"refund_amount cannot be more than the disputed amount ({_fmt(total)} {currency}), and only a PARTIAL_REFUND may be less.", field="refund_amount.value", dispute_amount=_fmt(total)
            )
    address = _address(return_shipping_address, "return_shipping_address") if return_shipping_address else None
    if kind == "REFUND_WITH_RETURN" and address is None:
        raise validation_error("return_shipping_address is required for REFUND_WITH_RETURN.", field="return_shipping_address")
    if kind == "REFUND_WITH_RETURN_SHIPMENT_LABEL" and not return_shipment_info:
        raise validation_error("return_shipment_info is required for REFUND_WITH_RETURN_SHIPMENT_LABEL.", field="return_shipment_info")
    _unresolved(row, "there is no claim left to accept")
    resolved = _resolve(
        tk, row, "RESOLVED_BUYER_FAVOUR", value, "SELLER", note=note, accept_claim_type=kind, accept_claim_reason=reason,
        invoice_id=_text(invoice_id, "invoice_id", most=127, required=False), return_shipping_address=address, return_shipment_info=return_shipment_info or None,
    )  # fmt: skip
    return _dispute_view(tk, resolved)


def acknowledge_dispute_return_item(tk, dispute_id, note=None, evidences=None):
    row = _dispute(tk, dispute_id)
    note = _text(note, "note", most=2000, required=False)
    checked = _evidences(evidences, "evidences", default="PROOF_OF_RETURN") if evidences is not None else []
    if evidences is not None and not checked:
        raise validation_error("evidences, when given, must hold at least one item.", field="evidences")
    offer = _return_offer(tk, row)
    if offer is None:
        raise invalid_transition(
            "There is no returned item to acknowledge: that needs a REFUND_WITH_RETURN offer the customer has accepted, on a dispute that is still open.",
            dispute_id=row["dispute_id"], status=row["status"],
        )  # fmt: skip
    for kind, info in checked:
        _evidence_row(tk, row, kind, info)
    return _dispute_view(tk, _resolve(tk, row, "RESOLVED_WITH_PAYOUT", offer["offer_amount_value"], "SELLER", note=note, invoice_id=offer.get("invoice_id")))


def adjudicate_dispute(tk, dispute_id, adjudication_outcome):
    row = _dispute(tk, dispute_id)
    if adjudication_outcome not in ("BUYER_FAVOR", "SELLER_FAVOR"):
        raise validation_error("adjudication_outcome must be BUYER_FAVOR or SELLER_FAVOR.", field="adjudication_outcome", allowed=["BUYER_FAVOR", "SELLER_FAVOR"])
    if _resolved(row) or row["status"] != "UNDER_REVIEW":
        raise invalid_transition(
            f"Only a dispute that is UNDER_REVIEW can be adjudicated; this one is {row['status']}.", dispute_id=row["dispute_id"], status=row["status"], allowed=["UNDER_REVIEW"]
        )
    buyer = adjudication_outcome == "BUYER_FAVOR"
    return _dispute_view(tk, _resolve(tk, row, "RESOLVED_BUYER_FAVOUR" if buyer else "RESOLVED_SELLER_FAVOUR", row.get("dispute_amount_value") if buyer else 0, "PAYPAL"))


# --------------------------------------------------------------------------- webhooks
def _event_type_view(row: dict) -> dict[str, Any]:
    return {"name": row["name"], "description": row.get("description"), "status": row.get("status"), "category": row.get("category"), "resource_versions": _j(row.get("resource_versions"), [])}


def _event_types(tk, event_types: Any, field: str) -> list[dict]:
    """The event types named in ``[{"name": …}]`` (``*`` stands for all of them)."""
    if not isinstance(event_types, list) or not event_types:
        raise validation_error(f"{field} must list at least one event type.", field=field)
    known = {row["name"]: row for row in tk.find("webhook_event_types", order="id")}
    chosen: dict[str, dict] = {}
    unknown = []
    for entry in event_types:
        name = entry.get("name") if isinstance(entry, dict) else entry
        if name == "*":
            chosen.update(known)
        elif name in known:
            chosen[name] = known[name]
        else:
            unknown.append(str(name))
    if unknown:
        raise validation_error(f"Unknown event type(s): {', '.join(unknown)}. list_webhook_event_types shows the names.", field=field, unknown=unknown)
    return sorted(chosen.values(), key=lambda row: row["id"])


def _webhook(tk, webhook_id: Any) -> dict:
    row = tk.get("webhooks", webhook_id)
    if row is None:
        raise not_found("webhook", webhook_id)
    return row


def _subscribed(tk, webhook_id: Any) -> list[dict]:
    return tk.db.query(
        "SELECT t.* FROM webhook_event_subscriptions s JOIN webhook_event_types t ON t.id = s.event_type_id WHERE s.webhook_id = :id ORDER BY t.id", {"id": webhook_id}
    )


def _webhook_view(tk, row: dict) -> dict[str, Any]:
    base = f"/v1/notifications/webhooks/{row['id']}"
    return {
        "id": row["id"],
        "url": row["url"],
        "status": row.get("status"),
        "event_types": [_event_type_view(entry) for entry in _subscribed(tk, row["id"])],
        "create_time": _iso(row.get("created_at")),
        "update_time": _iso(row.get("updated_at")),
        "links": [_link(base), _link(base, "update", "PATCH"), _link(base, "delete", "DELETE")],
    }


def _webhook_url(tk, url: Any, field: str, skip: Any = None) -> str:
    address = _url(_text(url, field, most=2048), field, https=True, most=2048)
    for other in tk.find("webhooks", {"url": address}):
        if other["id"] != skip:
            raise conflict(f"Webhook {other['id']} already listens at this address.", field=field, url=address, webhook_id=other["id"])
    return str(address)


def _subscribe(tk, webhook_id: Any, types: list[dict]) -> None:
    tk.delete("webhook_event_subscriptions", {"webhook_id": webhook_id})
    for entry in types:
        tk.insert("webhook_event_subscriptions", {"webhook_id": webhook_id, "event_type_id": entry["id"]})


def list_webhook_event_types(tk):
    return {"event_types": [_event_type_view(row) for row in tk.find("webhook_event_types", order="id")]}


def create_webhook(tk, url, event_types):
    address = _webhook_url(tk, url, "url")
    types = _event_types(tk, event_types, "event_types")
    if tk.count("webhooks") >= MAX_WEBHOOKS:
        raise limit_exceeded(f"An account can have at most {MAX_WEBHOOKS} webhooks; delete one first.", limit=MAX_WEBHOOKS)
    row = tk.insert("webhooks", {"url": address, "merchant_id": _tenant(tk, "webhooks", "merchant_id"), "status": "ENABLED"})
    _subscribe(tk, row["id"], types)
    return _webhook_view(tk, row)


def list_webhooks(tk, anchor_type=None):
    # The gym holds one account with all its webhooks, so APPLICATION and ACCOUNT list the same ones.
    return {"webhooks": [_webhook_view(tk, row) for row in tk.find("webhooks", order="id")]}


def show_webhook(tk, webhook_id):
    return _webhook_view(tk, _webhook(tk, webhook_id))


def update_webhook(tk, webhook_id, operations):
    row = _webhook(tk, webhook_id)
    if not isinstance(operations, list) or not operations:
        raise validation_error("operations must list at least one operation.", field="operations")
    for index, op in enumerate(operations):
        name = f"operations[{index}]"
        if not isinstance(op, dict) or op.get("op") != "replace" or "value" not in op:
            raise validation_error(f"{name} must be a replace operation with a value.", field=name)
        if op.get("path") == "/url":
            tk.update("webhooks", row["id"], {"url": _webhook_url(tk, op["value"], f"{name}.value", skip=row["id"])})
        elif op.get("path") == "/event_types":
            _subscribe(tk, row["id"], _event_types(tk, op["value"], f"{name}.value"))
            tk.update("webhooks", row["id"], {"updated_at": tk.now("webhooks", "updated_at")})
        else:
            raise validation_error(f"{name}.path must be /url or /event_types.", field=f"{name}.path", allowed=["/url", "/event_types"])
    return _webhook_view(tk, _webhook(tk, row["id"]))


def delete_webhook(tk, webhook_id):
    row = _webhook(tk, webhook_id)
    tk.delete("webhook_event_subscriptions", {"webhook_id": row["id"]})
    tk.delete("webhooks", {"id": row["id"]})
    return {"id": row["id"], "deleted": True}


def list_webhook_event_subscriptions(tk, webhook_id):
    row = _webhook(tk, webhook_id)
    return {"webhook_id": row["id"], "event_types": [_event_type_view(entry) for entry in _subscribed(tk, row["id"])]}


def verify_webhook_signature(tk, auth_algo, cert_url, transmission_id, transmission_sig, transmission_time, webhook_id, webhook_event):
    """A plausibility check, not cryptography: the gym has neither PayPal's certificates nor the raw message that was signed."""
    algorithm = _text(auth_algo, "auth_algo", most=100)
    certificate = _text(cert_url, "cert_url", most=2048)
    transmission = _text(transmission_id, "transmission_id", most=255)
    signature = _text(transmission_sig, "transmission_sig", most=4096)
    sent = _when(transmission_time, "transmission_time")
    hook = _text(webhook_id, "webhook_id", most=50)
    if not isinstance(webhook_event, dict):
        raise validation_error("webhook_event must be an object.", field="webhook_event")
    host = (urlsplit(certificate).hostname or "") if certificate.lower().startswith("https://") else ""
    known = tk.get("webhook_signatures", transmission)
    failed = []
    if algorithm != "SHA256withRSA":
        failed.append("auth_algo")
    if host != "paypal.com" and not host.endswith(".paypal.com"):
        failed.append("cert_url")
    if tk.get("webhooks", hook) is None:
        failed.append("webhook_id")
    if not re.fullmatch(r"[A-Za-z0-9+/=_-]{40,}", signature):
        failed.append("transmission_sig")
    if known is not None and (known.get("transmission_sig") != signature or known.get("webhook_id") != hook):
        failed.append("transmission_id")  # a transmission on record was sent with another signature or to another webhook
    status = "FAILURE" if failed else "SUCCESS"
    verified_at = tk.now("webhook_signatures", "verified_at") if status == "SUCCESS" else None
    if known is None:
        tk.insert(
            "webhook_signatures",
            {
                "auth_algo": algorithm,
                "cert_url": certificate,
                "transmission_id": transmission,
                "transmission_sig": signature,
                "transmission_time": _at(tk, "webhook_signatures", "transmission_time", sent),
                "webhook_id": hook,
                "webhook_event": webhook_event,
                "verification_status": status,
                "verified_at": verified_at,
                "merchant_id": _tenant(tk, "webhook_signatures", "merchant_id"),
            },
        )
    elif "transmission_id" not in failed:
        tk.update("webhook_signatures", transmission, {"verification_status": status, "verified_at": verified_at})
    return {"verification_status": status, "failed_checks": failed}


def _event(tk, event_id: Any) -> dict:
    row = tk.get("webhook_events", event_id)
    if row is None:
        raise not_found("webhook event", event_id)
    return row


def _event_view(tk, row: dict, detail: bool = False) -> dict[str, Any]:
    base = f"/v1/notifications/webhooks-events/{row['id']}"
    view = {
        "id": row["id"],
        "create_time": _iso(row.get("create_time")),
        "resource_type": row.get("resource_type"),
        "event_version": row.get("event_version"),
        "event_type": row.get("event_type"),
        "summary": row.get("summary"),
        "resource": _j(row.get("resource"), {}),
        "links": [_link(base), _link(base + "/resend", "resend", "POST")],
    }
    if detail:
        view["transmissions"] = [
            {"id": entry["id"], "webhook_id": entry.get("webhook_id"), "url": entry.get("url"), "kind": entry["kind"], "status": entry["status"], "time": _iso(entry.get("created_at"))}
            for entry in tk.find("webhook_deliveries", {"event_id": row["id"]}, order="created_at, rowid")
        ]
    return view


def _scalars(node: Any):
    if isinstance(node, dict):
        for value in node.values():
            yield from _scalars(value)
    elif isinstance(node, list):
        for value in node:
            yield from _scalars(value)
    else:
        yield node


def _deliver(tk, event_id: Any, kind: str, webhook_id: Any, url: Any) -> None:
    """Record that an event notification was requested. Nothing is sent: a gym has no network."""
    tk.insert(
        "webhook_deliveries",
        {"id": _uid(tk, "webhook_deliveries", "id", 12, "WHD-"), "event_id": event_id, "webhook_id": webhook_id, "url": url, "kind": kind, "status": "RECORDED"},
    )


def list_webhook_events(tk, page_size=None, start_time=None, end_time=None, transaction_id=None, event_type=None, page_token=None):
    size = 10 if page_size is None else _whole(page_size, "page_size", 1, 100)
    start = _when(start_time, "start_time") if start_time is not None else None
    end = _when(end_time, "end_time") if end_time is not None else None
    if start is not None and end is not None and end < start:
        raise validation_error("end_time must not be before start_time.", field="end_time")
    if page_token is not None and not str(page_token).isdigit():
        raise validation_error("page_token is not a token this tool returned.", field="page_token")
    offset = int(page_token or 0)
    found = []
    for row in tk.find("webhook_events", {"event_type": event_type} if event_type else None, order="create_time DESC, id DESC"):
        created = _parse(row.get("create_time"))
        if (start is not None and (created is None or created < start)) or (end is not None and (created is None or created > end)):
            continue
        if transaction_id is not None and transaction_id not in _scalars(_j(row.get("resource"), {})):
            continue
        found.append(row)
    return {
        "events": [_event_view(tk, row) for row in found[offset : offset + size]],
        "count": len(found),
        "next_page_token": str(offset + size) if offset + size < len(found) else None,
        "links": [_link("/v1/notifications/webhooks-events")],
    }


def show_webhook_event_details(tk, event_id):
    return _event_view(tk, _event(tk, event_id), detail=True)


def resend_webhook_event(tk, event_id, webhook_ids=None):
    event = _event(tk, event_id)
    if webhook_ids is not None and not isinstance(webhook_ids, list):
        raise validation_error("webhook_ids must be a list of webhook ids.", field="webhook_ids")
    if webhook_ids:
        hooks = [_webhook(tk, webhook_id) for webhook_id in dict.fromkeys(webhook_ids)]
    else:
        hooks = tk.db.query(
            "SELECT w.* FROM webhooks w JOIN webhook_event_subscriptions s ON s.webhook_id = w.id JOIN webhook_event_types t ON t.id = s.event_type_id WHERE t.name = :name ORDER BY w.id",
            {"name": event.get("event_type")},
        )
        if not hooks:
            raise validation_error(f"No webhook is subscribed to {event.get('event_type')}; name the receiving webhooks in webhook_ids.", field="webhook_ids", event_type=event.get("event_type"))
    for hook in hooks:
        _deliver(tk, event["id"], "RESEND", hook["id"], hook["url"])
    return _event_view(tk, event, detail=True)


def simulate_webhook_event(tk, event_type, webhook_id=None, url=None, resource_version=None):
    if webhook_id is None and url is None:
        raise validation_error("Give webhook_id or url: the simulated event needs a receiver.", field="webhook_id")
    kind = tk.first("webhook_event_types", {"name": event_type})
    if kind is None:
        raise validation_error(f"{event_type!r} is not a webhook event type; list_webhook_event_types shows the names.", field="event_type")
    versions = [str(version) for version in _j(kind.get("resource_versions"), [])]
    if resource_version is not None and str(resource_version) not in versions:
        raise validation_error(f"resource_version must be one of {', '.join(versions)} for {event_type}.", field="resource_version", allowed=versions)
    hook = None
    if webhook_id is not None:
        hook = _webhook(tk, webhook_id)
        if event_type not in [entry["name"] for entry in _subscribed(tk, hook["id"])]:
            raise validation_error(f"Webhook {hook['id']} is not subscribed to {event_type}.", field="event_type", webhook_id=hook["id"])
    target = hook["url"] if hook else _url(_text(url, "url", most=2048), "url", https=True, most=2048)
    parts = str(event_type).split(".")
    event = tk.insert(
        "webhook_events",
        {
            "event_version": "1.0",
            "resource_type": (parts[-2] if len(parts) > 1 else parts[0]).lower(),
            "event_type": event_type,
            "summary": f"Simulated event: {kind.get('description') or event_type}",
            "resource": {"simulated": True, "resource_version": str(resource_version) if resource_version is not None else (versions[-1] if versions else "1.0")},
            "merchant_id": _tenant(tk, "webhook_events", "merchant_id"),
        },
    )
    _deliver(tk, event["id"], "SIMULATION", hook["id"] if hook else None, target)
    return _event_view(tk, event, detail=True)


def _lookup(tk, lookup_id: Any) -> dict:
    row = tk.get("webhook_lookups", lookup_id)
    if row is None:
        raise not_found("webhook lookup", lookup_id)
    return row


def _lookup_view(tk, row: dict) -> dict[str, Any]:
    base = f"/v1/notifications/webhooks-lookup/{row['id']}"
    return {
        "id": row["id"],
        "app_id": row.get("app_id"),
        "url": row.get("url"),
        "status": row.get("status"),
        "event_types": [
            {"name": entry["event_name"], "description": entry.get("description"), "status": entry.get("status"), "resource_versions": _j(entry.get("resource_versions"), [])}
            for entry in tk.find("webhook_lookup_event_types", {"webhook_id": row["id"]}, order="event_name, id")
        ],
        "create_time": _iso(row.get("create_time")),
        "update_time": _iso(row.get("update_time")),
        "links": [_link(base), _link(base, "delete", "DELETE")],
    }


def create_webhook_lookup(tk):
    apps = tk.db.query(
        "SELECT app_id FROM oauth_access_tokens WHERE user_id = :user AND status = 'active' AND app_id IS NOT NULL ORDER BY created_at, id LIMIT 1", {"user": tk.principal_id()}
    )
    if not apps:
        raise permission_denied("The acting account has no active REST API app, so there is nothing to tie a webhook lookup to.")
    app_id = apps[0]["app_id"]
    existing = tk.first("webhook_lookups", {"app_id": app_id})
    if existing is not None:
        raise conflict(f"App {app_id} already has a webhook lookup ({existing['id']}).", app_id=app_id, id=existing["id"])
    row = tk.insert("webhook_lookups", {"id": _uid(tk, "webhook_lookups", "id", 17), "tenant_id": _tenant(tk, "webhook_lookups", "tenant_id"), "app_id": app_id, "status": "ENABLED"})
    return _lookup_view(tk, row)


def list_webhook_lookups(tk):
    return {"webhooks_lookups": [_lookup_view(tk, row) for row in tk.find("webhook_lookups", order="create_time, id")]}


def get_webhook_lookup(tk, webhook_lookup_id):
    return _lookup_view(tk, _lookup(tk, webhook_lookup_id))


def delete_webhook_lookup(tk, webhook_lookup_id):
    row = _lookup(tk, webhook_lookup_id)
    tk.delete("webhook_lookup_event_types", {"webhook_id": row["id"]})
    tk.delete("webhook_lookups", {"id": row["id"]})
    return {"id": row["id"], "deleted": True}


# --------------------------------------------------------------------------- partner referrals
def _referral(tk, referral_id: Any) -> dict:
    row = tk.get("partner_referrals", referral_id)
    if row is None:
        raise not_found("partner referral", referral_id)
    return row


def _referral_view(tk, row: dict) -> dict[str, Any]:
    def names(column: str, key: str) -> list:
        return [entry.get(key) if isinstance(entry, dict) else entry for entry in _j(row.get(column), [])]

    links = [_link(f"/v2/customer/partner-referrals/{row['id']}")]
    if row.get("action_url"):
        links.append(_link(row["action_url"], "action_url"))
    return {
        "partner_referral_id": row["id"],
        "partner_id": row.get("partner_id"),
        "status": row.get("status"),
        "referral_data": {
            "email": row.get("email"),
            "preferred_language_code": row.get("preferred_language_code"),
            "tracking_id": row.get("tracking_id"),
            "legal_country_code": row.get("legal_country_code"),
            "business_entity": _j(row.get("business_entity")),
            "individual_owners": _j(row.get("individual_owners"), []),
            "operations": _j(row.get("operations"), []),
            "products": names("products", "name"),
            "capabilities": names("capabilities", "capability"),
            "legal_consents": _j(row.get("legal_consents"), []),
            "partner_config_override": _j(row.get("partner_config")),
        },
        "action_url_expiry": _iso(row.get("action_url_expiry")),
        "return_url": row.get("return_url"),
        "create_time": _iso(row.get("created_at")),
        "update_time": _iso(row.get("updated_at")),
        "events": [
            {"event_type": entry["event_type"], "time": _iso(entry.get("event_timestamp")), "actor_type": entry.get("actor_type"), "data": _j(entry.get("event_data"))}
            for entry in tk.find("referral_events", {"referral_id": row["id"]}, order="event_timestamp, id")
        ],
        "links": links,
    }


def create_partner_referral(
    tk, operations, legal_consents, email=None, preferred_language_code=None, tracking_id=None, business_entity=None, individual_owners=None, products=None, capabilities=None,
    partner_config_override=None, legal_country_code=None, financial_instruments=None, payout_attributes=None, outside_process_dependencies=None,
):  # fmt: skip
    if not isinstance(operations, list) or not operations or not all(isinstance(entry, dict) and entry.get("operation") in ("API_INTEGRATION", "PPCP") for entry in operations):
        raise validation_error("operations must list at least one operation: API_INTEGRATION or PPCP.", field="operations", allowed=["API_INTEGRATION", "PPCP"])
    if not isinstance(legal_consents, list) or not all(isinstance(entry, dict) for entry in legal_consents):
        raise validation_error("legal_consents must be a list of consents.", field="legal_consents")
    if not any(entry.get("type") == "SHARE_DATA_CONSENT" and entry.get("granted") is True for entry in legal_consents):
        raise validation_error("legal_consents must include SHARE_DATA_CONSENT with granted true: a seller cannot be onboarded without it.", field="legal_consents")
    if email is not None and not EMAIL.fullmatch(str(email)):
        raise validation_error("email is not an e-mail address.", field="email")
    tracking = _text(tracking_id, "tracking_id", most=127, required=False)
    if tracking is not None and tk.first("partner_referrals", {"tracking_id": tracking}) is not None:
        raise conflict(f"A partner referral with tracking_id {tracking} already exists.", field="tracking_id", tracking_id=tracking)
    for label, value, kind in (("business_entity", business_entity, dict), ("individual_owners", individual_owners, list), ("products", products, list), ("capabilities", capabilities, list), ("partner_config_override", partner_config_override, dict)):  # fmt: skip
        if value is not None and not isinstance(value, kind):
            raise validation_error(f"{label} must be {'an object' if kind is dict else 'a list'}.", field=label)
    config = partner_config_override or {}
    for key in ("partner_logo_url", "return_url", "action_renewal_url"):
        _url(config.get(key), f"partner_config_override.{key}")
    referral_id = _uid(tk, "partner_referrals", "id", 12)
    partner_id = (tk.get("users", tk.principal_id()) or {}).get("merchant_id") or _tenant(tk, "invoices", "merchant_id")
    row = tk.insert(
        "partner_referrals",
        {
            "id": referral_id,
            "partner_id": partner_id,
            "tracking_id": tracking,
            "email": email,
            "preferred_language_code": preferred_language_code,
            "legal_country_code": legal_country_code,
            "business_entity": business_entity,
            "individual_owners": individual_owners or [],
            "operations": operations,
            "products": [{"name": name} for name in products or []],
            "capabilities": [{"capability": name} for name in capabilities or []],
            "legal_consents": legal_consents,
            "partner_config": config,
            "status": "CREATED",
            "action_url": f"https://www.paypal.com/partner-referral/onboard?partner_referral_id={referral_id}",
            "action_url_expiry": tk.now("partner_referrals", "action_url_expiry", shift=timedelta(days=30)),
            "return_url": config.get("return_url"),
        },
    )
    # What the referral table has no column for stays with the referral's first event, so nothing that was passed is lost.
    extra = {key: value for key, value in (("financial_instruments", financial_instruments), ("payout_attributes", payout_attributes), ("outside_process_dependencies", outside_process_dependencies)) if value is not None}  # fmt: skip
    tk.insert(
        "referral_events",
        {
            "id": f"{referral_id}_EVENT_001",
            "referral_id": referral_id,
            "event_type": "CREATED",
            "event_data": {"source": "partner_api", "version": "2.0", **extra},
            "event_timestamp": tk.now("referral_events", "event_timestamp"),
            "actor_type": "PARTNER",
            "actor_id": partner_id,
        },
    )
    return _referral_view(tk, row)


def get_partner_referral(tk, partner_referral_id):
    return _referral_view(tk, _referral(tk, partner_referral_id))
