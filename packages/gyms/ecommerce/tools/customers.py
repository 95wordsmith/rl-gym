"""Customer and address-book tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

_UNSET = object()
_CUSTOMER_SELECT = """
SELECT cu.id, cu.name, cu.email, cu.phone, cu.segment,
       (SELECT a.city FROM addresses a WHERE a.customer_id = cu.id AND a.is_default = 1) AS city,
       (SELECT a.state FROM addresses a WHERE a.customer_id = cu.id AND a.is_default = 1) AS state,
       (SELECT COUNT(*) FROM orders o WHERE o.customer_id = cu.id) AS order_count
FROM customers cu
"""


def search_customers(
    ctx: ToolContext,
    *,
    query: str | None = None,
    email: str | None = None,
    segment: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where: list[str] = []
    params: dict = {}
    if query is not None:
        terms = c.like_terms(query)
        if not terms:
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        for index, term in enumerate(terms):
            key = f"q{index}"
            params[key] = term
            where.append(
                f"(LOWER(cu.name) LIKE :{key} ESCAPE '\\' OR LOWER(cu.email) LIKE :{key} ESCAPE '\\' "
                f"OR COALESCE(cu.phone, '') LIKE :{key} ESCAPE '\\')"
            )
    if email is not None:
        where.append("LOWER(cu.email) = :email")
        params["email"] = email.strip().lower()
    if segment is not None:
        where.append("cu.segment = :segment")
        params["segment"] = segment
    return ctx.paginate(
        _CUSTOMER_SELECT + (" WHERE " + " AND ".join(where) if where else ""),
        params,
        key="customers",
        order_by="cu.id ASC",
        page=page,
        page_size=page_size,
    )


def get_customer(ctx: ToolContext, *, customer_id: str) -> dict:
    customer = c.load_customer(ctx, customer_id)
    counts = ctx.db.one(
        "SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN status IN ('pending', 'paid', 'fulfilled', 'shipped') THEN 1 ELSE 0 END), 0) AS open "
        "FROM orders WHERE customer_id = :c",
        c=customer_id,
    )
    return {
        "customer": {
            "id": customer["id"], "name": customer["name"], "email": customer["email"], "phone": customer["phone"],
            "segment": customer["segment"], "created_at": customer["created_at"], "order_count": int(counts["total"]),
            "open_order_count": int(counts["open"]), "addresses": c.customer_addresses(ctx, customer_id),
        }
    }


def update_customer_address(
    ctx: ToolContext,
    *,
    address_id: str,
    label: str | None = None,
    recipient_name: str | None = None,
    line1: str | None = None,
    line2: str | None | object = _UNSET,
    city: str | None = None,
    state: str | None = None,
    postal_code: str | None = None,
    set_as_default: bool | None = None,
) -> dict:
    address = ctx.db.get("addresses", address_id)
    if address is None:
        raise c.not_found("address", address_id)
    customer = c.load_customer(ctx, address["customer_id"])
    c.require_account_access(ctx, customer, "edit its address book")

    values: dict = {}
    for field, value in (("label", label), ("recipient_name", recipient_name), ("line1", line1), ("city", city), ("state", state), ("postal_code", postal_code)):
        if value is not None:
            text = c.clean_text(value, field)
            if text != address[field]:
                values[field] = text
    if line2 is not _UNSET:
        text = line2.strip() if isinstance(line2, str) else None
        text = text or None
        if text != address["line2"]:
            values["line2"] = text
    if set_as_default is False and address["is_default"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "A customer always needs one default address. To change the default, call this tool on the other address with set_as_default=true.",
            {"field": "set_as_default", "address_id": address_id},
        )
    make_default = bool(set_as_default) and not address["is_default"]
    provided = any(value is not None for value in (label, recipient_name, line1, city, state, postal_code, set_as_default)) or line2 is not _UNSET
    if not provided:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide at least one field to change (label, recipient_name, line1, line2, city, state, postal_code or set_as_default).",
            {"address_id": address_id},
        )

    changed_fields = sorted(values)
    if make_default:
        changed_fields.append("is_default")
    if changed_fields:
        now = ctx.now_iso()
        before = c.one_line(address["recipient_name"], address["line1"], address["line2"], address["city"], address["state"], address["postal_code"])
        if make_default:
            ctx.db.update("addresses", {"is_default": 0, "updated_at": now}, {"customer_id": customer["id"], "is_default": 1})
            values["is_default"] = 1
        ctx.db.update("addresses", {**values, "updated_at": now}, {"id": address_id})
        after_row = ctx.db.get("addresses", address_id)
        after = c.one_line(after_row["recipient_name"], after_row["line1"], after_row["line2"], after_row["city"], after_row["state"], after_row["postal_code"])
        c.audit(ctx, "address.updated", "address", address_id, old=before, new=after, note=", ".join(changed_fields))
    unshipped = ctx.db.query(
        "SELECT o.id FROM orders o WHERE o.shipping_address_id = :a AND o.status IN ('pending', 'paid', 'fulfilled') ORDER BY o.id",
        a=address_id,
    )
    return {
        "address": c.address_view(ctx.db.get("addresses", address_id)),
        "changed": bool(changed_fields),
        "changed_fields": changed_fields,
        "unshipped_order_ids": [row["id"] for row in unshipped],
    }
