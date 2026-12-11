"""Shared helpers for the E-commerce tools: business constants, loaders, views and the audit trail."""

from __future__ import annotations

from typing import Any

from rlgym_sdk import ErrorCode, ToolContext, ToolError, placeholders

# --------------------------------------------------------------------------- business rules
REFUND_APPROVAL_THRESHOLD_CENTS = 50000  # refunds above $500.00 need refunds:approve
RETURN_WINDOW_DAYS = 30
FREE_SHIPPING_SUBTOTAL_CENTS = 7500
SHIPPING_FEES = {"standard": 599, "express": 1499, "overnight": 2999}
TRACKING_PREFIX = {"UPS": "1Z", "FedEx": "FX", "USPS": "US", "DHL": "DH"}

ORDER_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "pending": ("paid",),
    "paid": ("fulfilled",),
    "fulfilled": ("shipped",),
    "shipped": ("delivered", "returned"),
    "delivered": ("returned",),
    "cancelled": (),
    "returned": (),
}
CANCELLABLE_STATUSES = ("pending", "paid", "fulfilled")
ADDRESS_EDITABLE_STATUSES = ("pending", "paid", "fulfilled")
OPEN_ORDER_STATUSES = ("pending", "paid", "fulfilled", "shipped")
SHIPMENT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "label_created": ("in_transit", "cancelled"),
    "in_transit": ("delivered", "exception", "returned"),
    "exception": ("in_transit", "delivered", "returned"),
    "delivered": (),
    "returned": (),
    "cancelled": (),
}
# Shipment statuses that mean the parcel has left the warehouse.
DISPATCHED_STATUSES = ("in_transit", "exception", "delivered", "returned")
COUNTED_REFUND_STATUSES = ("processed", "pending_approval")  # rejected refunds do not use up the refundable amount

PRODUCT_SELECT = """
SELECT p.id, p.sku, p.name, p.variant, p.description, p.category_id, c.name AS category_name, p.price_cents, p.status,
       p.created_at, p.updated_at, v.quantity_on_hand, v.quantity_reserved,
       v.quantity_on_hand - v.quantity_reserved AS quantity_available, v.reorder_level, v.bin_location,
       v.updated_at AS inventory_updated_at
FROM products p
JOIN categories c ON c.id = p.category_id
JOIN inventory v ON v.product_id = p.id
"""
ORDER_SUMMARY_SELECT = """
SELECT o.id, o.customer_id, cu.name AS customer_name, o.status, o.total_cents,
       (SELECT COALESCE(SUM(i.quantity), 0) FROM order_items i WHERE i.order_id = o.id) AS item_count,
       o.shipping_method, o.ship_city, o.ship_state, o.created_at
FROM orders o
JOIN customers cu ON cu.id = o.customer_id
"""
ORDER_SUMMARY_FIELDS = ("id", "customer_id", "customer_name", "status", "total_cents", "item_count", "shipping_method", "ship_city", "ship_state", "created_at")
SHIPMENT_FIELDS = ("id", "order_id", "carrier", "service", "tracking_number", "status", "created_at", "updated_at", "shipped_at", "delivered_at")
REFUND_FIELDS = (
    "id", "payment_id", "order_id", "order_item_id", "amount_cents", "reason", "status", "note", "requested_by", "reviewed_by",
    "created_at", "processed_at", "reviewed_at",
)
ADDRESS_FIELDS = ("id", "customer_id", "label", "recipient_name", "line1", "line2", "city", "state", "postal_code", "country")


# --------------------------------------------------------------------------- small utilities
def like_terms(query: str) -> list[str]:
    """Lower-cased LIKE patterns, one per word, with wildcards escaped."""
    terms = []
    for word in query.lower().split():
        escaped = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        terms.append(f"%{escaped}%")
    return terms


def money(cents: int) -> str:
    return f"${cents // 100}.{cents % 100:02d}"


def not_found(entity: str, identifier: Any) -> ToolError:
    return ToolError(ErrorCode.NOT_FOUND, f"{entity.capitalize()} {identifier!r} was not found.", {"entity": entity, "id": identifier})


def clean_text(value: str, field: str) -> str:
    text = value.strip()
    if not text:
        raise ToolError(ErrorCode.VALIDATION_ERROR, f"{field} must not be empty.", {"field": field})
    return text


def shipping_fee(method: str, subtotal_cents: int) -> int:
    if method == "standard" and subtotal_cents >= FREE_SHIPPING_SUBTOTAL_CENTS:
        return 0
    return SHIPPING_FEES[method]


def one_line(name: str | None, line1: str, line2: str | None, city: str, state: str, postal_code: str) -> str:
    parts = [part for part in (name, line1, line2) if part]
    return ", ".join(parts) + f", {city}, {state} {postal_code}"


def audit(ctx: ToolContext, action: str, entity_type: str, entity_id: str, *, order_id: str | None = None, old: Any = None,
          new: Any = None, note: str | None = None) -> None:
    """Write the audit-trail row every mutation must leave behind."""
    ctx.audit(
        "audit_log",
        {
            "id": ctx.ids.next_int("audit_log"),
            "actor_id": ctx.principal.user_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "order_id": order_id,
            "old_value": None if old is None else str(old),
            "new_value": None if new is None else str(new),
            "note": note,
            "created_at": ctx.now_iso(),
        },
    )


# --------------------------------------------------------------------------- catalog
def can_see_drafts(ctx: ToolContext) -> bool:
    return ctx.principal.has("catalog:write")


def product_summary(row: dict) -> dict:
    return {
        "id": row["id"], "sku": row["sku"], "name": row["name"], "variant": row["variant"], "category_id": row["category_id"],
        "category_name": row["category_name"], "price_cents": row["price_cents"], "status": row["status"],
        "quantity_available": row["quantity_available"],
    }


def product_view(row: dict) -> dict:
    return {
        "id": row["id"], "sku": row["sku"], "name": row["name"], "variant": row["variant"], "description": row["description"],
        "category_id": row["category_id"], "category_name": row["category_name"], "price_cents": row["price_cents"],
        "status": row["status"], "created_at": row["created_at"], "updated_at": row["updated_at"],
        "inventory": {
            "quantity_on_hand": row["quantity_on_hand"], "quantity_reserved": row["quantity_reserved"],
            "quantity_available": row["quantity_available"], "reorder_level": row["reorder_level"],
            "bin_location": row["bin_location"], "updated_at": row["inventory_updated_at"],
        },
    }


def load_product(ctx: ToolContext, *, product_id: str | None = None, sku: str | None = None) -> dict:
    """Fetch a product (joined with category and stock) the acting principal may see."""
    if product_id is not None:
        row = ctx.db.one(PRODUCT_SELECT + " WHERE p.id = :key", key=product_id)
    else:
        row = ctx.db.one(PRODUCT_SELECT + " WHERE p.sku = :key", key=sku)
    if row is None:
        raise not_found("product", product_id if product_id is not None else sku)
    if row["status"] == "draft" and not can_see_drafts(ctx):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"Product {row['id']} is an unpublished draft; only roles with catalog:write can see drafts.",
            {"product_id": row["id"], "status": "draft", "missing_permissions": ["catalog:write"]},
        )
    return row


# --------------------------------------------------------------------------- customers
def load_customer(ctx: ToolContext, customer_id: str) -> dict:
    row = ctx.db.get("customers", customer_id)
    if row is None:
        raise not_found("customer", customer_id)
    return row


def require_account_access(ctx: ToolContext, customer: dict, what: str) -> None:
    """Wholesale accounts are managed by the leads: changing their records needs wholesale:manage."""
    if customer["segment"] == "wholesale" and not ctx.principal.has("wholesale:manage"):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            f"{customer['name']} ({customer['id']}) is a wholesale account. Only roles with wholesale:manage "
            f"(support leads, admins) may {what}; hand the request over to a lead.",
            {"customer_id": customer["id"], "segment": "wholesale", "missing_permissions": ["wholesale:manage"]},
        )


def address_view(row: dict) -> dict:
    return {**{field: row[field] for field in ADDRESS_FIELDS}, "is_default": bool(row["is_default"]), "updated_at": row["updated_at"]}


def customer_addresses(ctx: ToolContext, customer_id: str) -> list[dict]:
    rows = ctx.db.query("SELECT * FROM addresses WHERE customer_id = :c ORDER BY is_default DESC, id", c=customer_id)
    return [address_view(row) for row in rows]


# --------------------------------------------------------------------------- orders
def load_order(ctx: ToolContext, order_id: str, *, change: str | None = None) -> dict:
    """Fetch an order. With ``change`` (a description of the intended modification) also enforce account access."""
    row = ctx.db.get("orders", order_id)
    if row is None:
        raise not_found("order", order_id)
    if change is not None:
        require_account_access(ctx, load_customer(ctx, row["customer_id"]), change)
    return row


def items_for(ctx: ToolContext, order_ids: list[str]) -> dict[str, list[dict]]:
    result: dict[str, list[dict]] = {order_id: [] for order_id in order_ids}
    if not order_ids:
        return result
    names, params = placeholders("oid", order_ids)
    rows = ctx.db.query(
        "SELECT i.id, i.order_id, i.product_id, p.sku, p.name, p.variant, i.quantity, i.unit_price_cents, i.line_total_cents "
        f"FROM order_items i JOIN products p ON p.id = i.product_id WHERE i.order_id IN ({names}) ORDER BY i.id",
        params,
    )
    for row in rows:
        order_id = row.pop("order_id")
        result[order_id].append(row)
    return result


def ship_to(order: dict) -> dict:
    return {
        "address_id": order["shipping_address_id"], "name": order["ship_name"], "line1": order["ship_line1"], "line2": order["ship_line2"],
        "city": order["ship_city"], "state": order["ship_state"], "postal_code": order["ship_postal_code"], "country": order["ship_country"],
    }


def ship_to_line(order: dict) -> str:
    return one_line(order["ship_name"], order["ship_line1"], order["ship_line2"], order["ship_city"], order["ship_state"], order["ship_postal_code"])


def order_view(ctx: ToolContext, order_id: str) -> dict:
    order = ctx.db.one(
        "SELECT o.*, cu.name AS customer_name, cu.segment AS customer_segment FROM orders o JOIN customers cu ON cu.id = o.customer_id WHERE o.id = :id",
        id=order_id,
    )
    assert order is not None
    return {
        "id": order["id"], "customer_id": order["customer_id"], "customer_name": order["customer_name"],
        "customer_segment": order["customer_segment"], "status": order["status"], "channel": order["channel"],
        "currency": order["currency"], "subtotal_cents": order["subtotal_cents"], "shipping_cents": order["shipping_cents"],
        "total_cents": order["total_cents"], "shipping_method": order["shipping_method"], "shipping_address": ship_to(order),
        "created_at": order["created_at"], "updated_at": order["updated_at"], "paid_at": order["paid_at"],
        "fulfilled_at": order["fulfilled_at"], "shipped_at": order["shipped_at"], "delivered_at": order["delivered_at"],
        "cancelled_at": order["cancelled_at"], "returned_at": order["returned_at"], "cancel_reason": order["cancel_reason"],
        "items": items_for(ctx, [order_id])[order_id],
    }


def order_summaries(rows: list[dict]) -> list[dict]:
    return [{field: row[field] for field in ORDER_SUMMARY_FIELDS} for row in rows]


def add_note(ctx: ToolContext, order_id: str, body: str) -> dict:
    note = {
        "id": ctx.ids.next("order_notes", prefix="note_", width=4),
        "order_id": order_id,
        "author_id": ctx.principal.user_id,
        "body": clean_text(body, "note"),
        "created_at": ctx.now_iso(),
    }
    ctx.db.insert("order_notes", note)
    audit(ctx, "order.note_added", "order", order_id, order_id=order_id, new=note["id"])
    return {**note, "author_name": ctx.principal.record.get("name")}


def order_notes(ctx: ToolContext, order_id: str) -> list[dict]:
    return ctx.db.query(
        "SELECT n.id, n.order_id, n.author_id, s.name AS author_name, n.body, n.created_at FROM order_notes n "
        "JOIN staff s ON s.id = n.author_id WHERE n.order_id = :id ORDER BY n.created_at, n.id",
        id=order_id,
    )


# --------------------------------------------------------------------------- shipments
def shipment_view(row: dict) -> dict:
    return {field: row[field] for field in SHIPMENT_FIELDS}


def order_shipments(ctx: ToolContext, order_id: str) -> list[dict]:
    rows = ctx.db.query("SELECT * FROM shipments WHERE order_id = :id ORDER BY created_at, id", id=order_id)
    return [shipment_view(row) for row in rows]


# --------------------------------------------------------------------------- payments and refunds
def refund_view(row: dict) -> dict:
    return {field: row[field] for field in REFUND_FIELDS}


def payment_views(ctx: ToolContext, rows: list[dict]) -> list[dict]:
    """Payments with their refunds and the amount that can still be refunded."""
    refunds: dict[str, list[dict]] = {row["id"]: [] for row in rows}
    if rows:
        names, params = placeholders("pid", [row["id"] for row in rows])
        for refund in ctx.db.query(f"SELECT * FROM refunds WHERE payment_id IN ({names}) ORDER BY created_at, id", params):
            refunds[refund["payment_id"]].append(refund_view(refund))
    views = []
    for row in rows:
        own = refunds[row["id"]]
        pending = sum(refund["amount_cents"] for refund in own if refund["status"] == "pending_approval")
        refundable = row["amount_cents"] - row["refunded_cents"] - pending if row["status"] == "captured" else 0
        views.append({
            "id": row["id"], "order_id": row["order_id"], "method": row["method"], "status": row["status"],
            "amount_cents": row["amount_cents"], "refunded_cents": row["refunded_cents"], "pending_refund_cents": pending,
            "refundable_cents": refundable, "reference": row["reference"], "card_last4": row["card_last4"],
            "failure_reason": row["failure_reason"], "created_at": row["created_at"], "captured_at": row["captured_at"],
            "voided_at": row["voided_at"], "refunds": own,
        })
    return views


def payment_view(ctx: ToolContext, payment_id: str) -> dict:
    row = ctx.db.get("payments", payment_id)
    assert row is not None
    return payment_views(ctx, [row])[0]


def payment_summary(ctx: ToolContext, order_id: str) -> dict:
    rows = ctx.db.query("SELECT * FROM payments WHERE order_id = :id ORDER BY created_at, id", id=order_id)
    pending = ctx.db.scalar("SELECT COALESCE(SUM(amount_cents), 0) FROM refunds WHERE order_id = :id AND status = 'pending_approval'", id=order_id)
    return {
        "payment_count": len(rows),
        "captured_cents": sum(row["amount_cents"] for row in rows if row["status"] == "captured"),
        "authorized_cents": sum(row["amount_cents"] for row in rows if row["status"] == "authorized"),
        "refunded_cents": sum(row["refunded_cents"] for row in rows),
        "pending_refund_cents": int(pending or 0),
    }
