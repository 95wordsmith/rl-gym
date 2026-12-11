"""Order tools: search, create, status changes, cancellation, shipping address and notes."""

from __future__ import annotations

from datetime import datetime, timedelta

from rlgym_sdk import ErrorCode, ToolContext, ToolError, parse_iso, to_iso

from . import _common as c

_FLOW = "pending -> paid -> fulfilled -> shipped -> delivered"


def _time_bound(value: str, field: str, *, end: bool) -> str:
    """Normalise a ``YYYY-MM-DD`` date or a full UTC timestamp to a comparable ISO string."""
    try:
        if len(value) == 10:
            datetime.strptime(value, "%Y-%m-%d")
            return value + ("T23:59:59Z" if end else "T00:00:00Z")
        return to_iso(parse_iso(value))
    except ValueError:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} is not a valid date: use YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ.",
            {"field": field, "value": value},
        ) from None


def search_orders(
    ctx: ToolContext,
    *,
    query: str | None = None,
    status: str | None = None,
    customer_id: str | None = None,
    product_id: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    min_total_cents: int | None = None,
    max_total_cents: int | None = None,
    sort_order: str = "desc",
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
                f"(LOWER(o.id) LIKE :{key} ESCAPE '\\' OR LOWER(cu.name) LIKE :{key} ESCAPE '\\' OR LOWER(cu.email) LIKE :{key} ESCAPE '\\' "
                f"OR LOWER(o.ship_name) LIKE :{key} ESCAPE '\\' OR LOWER(o.ship_city) LIKE :{key} ESCAPE '\\')"
            )
    if status is not None:
        where.append("o.status = :status")
        params["status"] = status
    if customer_id is not None:
        c.load_customer(ctx, customer_id)
        where.append("o.customer_id = :customer_id")
        params["customer_id"] = customer_id
    if product_id is not None:
        c.load_product(ctx, product_id=product_id)
        where.append("EXISTS (SELECT 1 FROM order_items i WHERE i.order_id = o.id AND i.product_id = :product_id)")
        params["product_id"] = product_id
    lower = _time_bound(created_from, "created_from", end=False) if created_from is not None else None
    upper = _time_bound(created_to, "created_to", end=True) if created_to is not None else None
    if lower is not None and upper is not None and lower > upper:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "created_from must not be after created_to.", {"fields": ["created_from", "created_to"]})
    if lower is not None:
        where.append("o.created_at >= :created_from")
        params["created_from"] = lower
    if upper is not None:
        where.append("o.created_at <= :created_to")
        params["created_to"] = upper
    if min_total_cents is not None and max_total_cents is not None and min_total_cents > max_total_cents:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "min_total_cents must not be greater than max_total_cents.",
            {"fields": ["min_total_cents", "max_total_cents"]},
        )
    if min_total_cents is not None:
        where.append("o.total_cents >= :min_total")
        params["min_total"] = min_total_cents
    if max_total_cents is not None:
        where.append("o.total_cents <= :max_total")
        params["max_total"] = max_total_cents
    direction = "ASC" if sort_order == "asc" else "DESC"
    result = ctx.paginate(
        c.ORDER_SUMMARY_SELECT + (" WHERE " + " AND ".join(where) if where else ""),
        params,
        key="orders",
        order_by=f"o.created_at {direction}, o.id {direction}",
        page=page,
        page_size=page_size,
    )
    result["orders"] = c.order_summaries(result["orders"])
    return result


def get_customer_orders(
    ctx: ToolContext,
    *,
    customer_id: str,
    status: str | None = None,
    open_only: bool | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    customer = c.load_customer(ctx, customer_id)
    if status is not None and open_only:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Use either status or open_only=true, not both.", {"fields": ["status", "open_only"]})
    where = ["o.customer_id = :customer_id"]
    params: dict = {"customer_id": customer_id}
    if status is not None:
        where.append("o.status = :status")
        params["status"] = status
    if open_only:
        where.append("o.status IN ('pending', 'paid', 'fulfilled', 'shipped')")
    result = ctx.paginate(
        "SELECT o.id, o.status, o.total_cents, o.shipping_method, o.ship_city, o.ship_state, o.created_at, o.shipped_at, o.delivered_at "
        "FROM orders o WHERE " + " AND ".join(where),
        params,
        key="orders",
        order_by="o.created_at DESC, o.id DESC",
        page=page,
        page_size=10 if page_size is None else page_size,
    )
    items = c.items_for(ctx, [row["id"] for row in result["orders"]])
    result["orders"] = [{**row, "items": items[row["id"]]} for row in result["orders"]]
    return {
        "customer": {"id": customer["id"], "name": customer["name"], "email": customer["email"], "segment": customer["segment"]},
        "orders": result["orders"],
        "_meta": result["_meta"],
    }


def get_order(ctx: ToolContext, *, order_id: str) -> dict:
    c.load_order(ctx, order_id)
    return {
        "order": c.order_view(ctx, order_id),
        "shipments": c.order_shipments(ctx, order_id),
        "notes": c.order_notes(ctx, order_id),
        "payment_summary": c.payment_summary(ctx, order_id) if ctx.principal.has("payments:read") else None,
    }


def create_order(
    ctx: ToolContext,
    *,
    customer_id: str,
    items: list[dict],
    payment_method: str,
    shipping_method: str = "standard",
    shipping_address_id: str | None = None,
    note: str | None = None,
) -> dict:
    customer = c.load_customer(ctx, customer_id)
    c.require_account_access(ctx, customer, "place orders for it")
    seen: dict[str, bool] = {}
    for line in items:
        if line["product_id"] in seen:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Product {line['product_id']} is listed more than once; combine it into one line with the total quantity.",
                {"field": "items", "product_id": line["product_id"]},
            )
        seen[line["product_id"]] = True

    lines: list[tuple[dict, int]] = []
    shortages: list[dict] = []
    for line in items:
        product = c.load_product(ctx, product_id=line["product_id"])
        if product["status"] != "active":
            raise ToolError(
                ErrorCode.CONFLICT,
                f"{product['name']} ({product['variant']}, {product['id']}) is {product['status']} and cannot be ordered.",
                {"product_id": product["id"], "sku": product["sku"], "status": product["status"]},
            )
        quantity = int(line["quantity"])
        lines.append((product, quantity))
        if quantity > product["quantity_available"]:
            shortages.append({
                "product_id": product["id"], "sku": product["sku"], "name": product["name"], "variant": product["variant"],
                "requested": quantity, "available": product["quantity_available"],
            })
    if shortages:
        text = "; ".join(f"{s['name']} ({s['variant']}, {s['product_id']}): requested {s['requested']}, available {s['available']}" for s in shortages)
        raise ToolError(
            ErrorCode.LIMIT_EXCEEDED,
            f"Not enough stock, so no order was created. {text}.",
            {"reason": "insufficient_stock", "shortages": shortages},
        )

    if shipping_address_id is None:
        address = ctx.db.one("SELECT * FROM addresses WHERE customer_id = :c AND is_default = 1", c=customer_id)
        if address is None:
            raise ToolError(ErrorCode.CONFLICT, f"Customer {customer_id} has no default address; pass shipping_address_id.", {"customer_id": customer_id})
    else:
        address = ctx.db.get("addresses", shipping_address_id)
        if address is None:
            raise c.not_found("address", shipping_address_id)
        if address["customer_id"] != customer_id:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Address {shipping_address_id} belongs to another customer ({address['customer_id']}), not to {customer_id}.",
                {"field": "shipping_address_id", "address_customer_id": address["customer_id"], "customer_id": customer_id},
            )

    subtotal = sum(product["price_cents"] * quantity for product, quantity in lines)
    shipping = c.shipping_fee(shipping_method, subtotal)
    total = subtotal + shipping
    now = ctx.now_iso()
    order_id = ctx.ids.next("orders", prefix="ORD-")
    ctx.db.insert(
        "orders",
        {
            "id": order_id, "customer_id": customer_id, "status": "pending", "channel": "phone", "currency": "USD",
            "subtotal_cents": subtotal, "shipping_cents": shipping, "total_cents": total, "shipping_method": shipping_method,
            "shipping_address_id": address["id"], "ship_name": address["recipient_name"], "ship_line1": address["line1"],
            "ship_line2": address["line2"], "ship_city": address["city"], "ship_state": address["state"],
            "ship_postal_code": address["postal_code"], "ship_country": address["country"], "created_at": now, "updated_at": now,
        },
    )
    for product, quantity in lines:
        ctx.db.insert(
            "order_items",
            {
                "id": ctx.ids.next("order_items", prefix="oi_", width=5), "order_id": order_id, "product_id": product["id"],
                "quantity": quantity, "unit_price_cents": product["price_cents"], "line_total_cents": product["price_cents"] * quantity,
            },
        )
        ctx.db.execute(
            "UPDATE inventory SET quantity_reserved = quantity_reserved + :q, updated_at = :now WHERE product_id = :p",
            q=quantity, now=now, p=product["id"],
        )
    payment_id = ctx.ids.next("payments", prefix="pay_", width=5)
    ctx.db.insert(
        "payments",
        {
            "id": payment_id, "order_id": order_id, "method": payment_method, "status": "authorized", "amount_cents": total,
            "refunded_cents": 0, "reference": "ch_" + ctx.ids.token("payment_reference", 16), "created_at": now,
        },
    )
    c.audit(ctx, "order.created", "order", order_id, order_id=order_id, new="pending", note=f"{len(lines)} line(s), total {total} cents")
    if note is not None and note.strip():
        c.add_note(ctx, order_id, note)
    return {"order": c.order_view(ctx, order_id), "payment": c.payment_view(ctx, payment_id)}


def _shipment_brief(ctx: ToolContext, order_id: str) -> list[dict]:
    return ctx.db.query("SELECT id, status FROM shipments WHERE order_id = :id ORDER BY created_at, id", id=order_id)


def update_order_status(ctx: ToolContext, *, order_id: str, status: str, note: str | None = None) -> dict:
    order = c.load_order(ctx, order_id, change="change its orders")
    current = order["status"]
    allowed = c.ORDER_TRANSITIONS[current]
    if status not in allowed:
        if not allowed:
            hint = f"{current} orders are final"
        elif status == current:
            hint = "it is already in that status"
        else:
            hint = f"allowed from {current}: {', '.join(allowed)}"
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot move order {order_id} from {current} to {status} ({hint}). Orders go {_FLOW}, one step at a time.",
            {"order_id": order_id, "current_status": current, "requested_status": status, "allowed": list(allowed)},
        )
    now = ctx.now_iso()
    values: dict = {"status": status, "updated_at": now}
    shipments = _shipment_brief(ctx, order_id)
    if status == "paid":
        captured = int(ctx.db.scalar("SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE order_id = :id AND status = 'captured'", id=order_id))
        if captured < order["total_cents"]:
            authorized = ctx.db.query("SELECT id FROM payments WHERE order_id = :id AND status = 'authorized' ORDER BY id", id=order_id)
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Order {order_id} cannot be marked paid: captured payments cover {c.money(captured)} of {c.money(order['total_cents'])}. "
                "Capture the authorized payment first (capture_payment).",
                {
                    "reason": "payment_not_captured", "order_id": order_id, "captured_cents": captured, "total_cents": order["total_cents"],
                    "authorized_payment_ids": [row["id"] for row in authorized],
                },
            )
        values["paid_at"] = now
    elif status == "fulfilled":
        lines = ctx.db.query(
            "SELECT i.product_id, i.quantity, v.quantity_on_hand, v.quantity_reserved FROM order_items i "
            "JOIN inventory v ON v.product_id = i.product_id WHERE i.order_id = :id ORDER BY i.id",
            id=order_id,
        )
        for line in lines:
            if line["quantity_on_hand"] < line["quantity"] or line["quantity_reserved"] < line["quantity"]:
                raise ToolError(
                    ErrorCode.CONFLICT,
                    f"Order {order_id} cannot be fulfilled: product {line['product_id']} has {line['quantity_on_hand']} on hand.",
                    {"reason": "stock_missing", "product_id": line["product_id"], "quantity_on_hand": line["quantity_on_hand"]},
                )
            ctx.db.execute(
                "UPDATE inventory SET quantity_on_hand = quantity_on_hand - :q, quantity_reserved = quantity_reserved - :q, updated_at = :now "
                "WHERE product_id = :p",
                q=line["quantity"], now=now, p=line["product_id"],
            )
        values["fulfilled_at"] = now
    elif status == "shipped":
        if not any(row["status"] in c.DISPATCHED_STATUSES for row in shipments):
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Order {order_id} cannot be marked shipped: it has no shipment that has left the warehouse. Create the shipment "
                "(create_shipment) and record the carrier pickup (update_shipment with status in_transit) first.",
                {"reason": "no_shipment_in_transit", "order_id": order_id, "shipments": shipments},
            )
        values["shipped_at"] = now
    elif status == "delivered":
        if not any(row["status"] == "delivered" for row in shipments):
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Order {order_id} cannot be marked delivered: its shipment is not delivered yet. Record the delivery on the shipment first (update_shipment).",
                {"reason": "shipment_not_delivered", "order_id": order_id, "shipments": shipments},
            )
        values["delivered_at"] = now
    elif current == "shipped":  # returned before delivery: the carrier sent the parcel back
        if not any(row["status"] == "returned" for row in shipments):
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Order {order_id} is still on its way: it can only be marked returned once its shipment has status returned "
                "(or, after delivery, when the customer sends it back).",
                {"reason": "shipment_not_returned", "order_id": order_id, "shipments": shipments},
            )
        values["returned_at"] = now
    else:  # delivered -> returned: only inside the return window
        deadline = parse_iso(order["delivered_at"]) + timedelta(days=c.RETURN_WINDOW_DAYS)
        if ctx.now() > deadline:
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Order {order_id} was delivered on {order['delivered_at']}; the {c.RETURN_WINDOW_DAYS}-day return window ended on {to_iso(deadline)}.",
                {
                    "reason": "return_window_expired", "order_id": order_id, "delivered_at": order["delivered_at"],
                    "return_window_days": c.RETURN_WINDOW_DAYS, "return_deadline": to_iso(deadline),
                },
            )
        values["returned_at"] = now
    ctx.db.update("orders", values, {"id": order_id})
    c.audit(ctx, "order.status_changed", "order", order_id, order_id=order_id, old=current, new=status)
    if note is not None and note.strip():
        c.add_note(ctx, order_id, note)
    return {"order": c.order_view(ctx, order_id), "previous_status": current}


def cancel_order(ctx: ToolContext, *, order_id: str, reason: str, note: str | None = None) -> dict:
    order = c.load_order(ctx, order_id, change="cancel its orders")
    current = order["status"]
    if current not in c.CANCELLABLE_STATUSES:
        if current in ("shipped", "delivered"):
            hint = f"it is already {current}; orders can only be cancelled before they ship (after that it has to come back as a return)"
        else:
            hint = f"{current} orders are final"
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot cancel order {order_id}: {hint}.",
            {"order_id": order_id, "current_status": current, "requested_status": "cancelled", "allowed": list(c.ORDER_TRANSITIONS[current])},
        )
    shipments = ctx.db.query("SELECT * FROM shipments WHERE order_id = :id ORDER BY created_at, id", id=order_id)
    for shipment in shipments:
        if shipment["status"] in c.DISPATCHED_STATUSES:
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Cannot cancel order {order_id}: shipment {shipment['id']} has already left the warehouse ({shipment['status']}).",
                {"reason": "shipment_dispatched", "order_id": order_id, "shipment_id": shipment["id"], "shipment_status": shipment["status"]},
            )
    now = ctx.now_iso()
    released = []
    lines = ctx.db.query(
        "SELECT i.product_id, p.sku, i.quantity FROM order_items i JOIN products p ON p.id = i.product_id WHERE i.order_id = :id ORDER BY i.id",
        id=order_id,
    )
    for line in lines:
        if current == "fulfilled":  # already picked: the units go back on the shelf
            ctx.db.execute(
                "UPDATE inventory SET quantity_on_hand = quantity_on_hand + :q, updated_at = :now WHERE product_id = :p",
                q=line["quantity"], now=now, p=line["product_id"],
            )
        else:  # still only reserved: release the reservation
            ctx.db.execute(
                "UPDATE inventory SET quantity_reserved = quantity_reserved - :q, updated_at = :now WHERE product_id = :p",
                q=line["quantity"], now=now, p=line["product_id"],
            )
        released.append({"product_id": line["product_id"], "sku": line["sku"], "quantity": line["quantity"]})
    voided = []
    refund_due = 0
    for payment in c.payment_views(ctx, ctx.db.query("SELECT * FROM payments WHERE order_id = :id ORDER BY created_at, id", id=order_id)):
        if payment["status"] == "authorized":
            ctx.db.update("payments", {"status": "voided", "voided_at": now}, {"id": payment["id"]})
            c.audit(ctx, "payment.voided", "payment", payment["id"], order_id=order_id, old="authorized", new="voided")
            voided.append(payment["id"])
        elif payment["status"] == "captured":
            refund_due += payment["refundable_cents"]
    cancelled_shipments = []
    for shipment in shipments:
        if shipment["status"] == "label_created":
            ctx.db.update("shipments", {"status": "cancelled", "updated_at": now}, {"id": shipment["id"]})
            c.audit(ctx, "shipment.status_changed", "shipment", shipment["id"], order_id=order_id, old="label_created", new="cancelled")
            cancelled_shipments.append(shipment["id"])
    ctx.db.update("orders", {"status": "cancelled", "cancelled_at": now, "cancel_reason": reason, "updated_at": now}, {"id": order_id})
    c.audit(ctx, "order.cancelled", "order", order_id, order_id=order_id, old=current, new="cancelled", note=reason)
    if note is not None and note.strip():
        c.add_note(ctx, order_id, note)
    return {
        "order": c.order_view(ctx, order_id),
        "previous_status": current,
        "stock_released": released,
        "voided_payment_ids": voided,
        "cancelled_shipment_ids": cancelled_shipments,
        "refund_due_cents": refund_due,
    }


def update_shipping_address(ctx: ToolContext, *, order_id: str, address_id: str | None = None, address: dict | None = None) -> dict:
    if (address_id is None) == (address is None):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide exactly one of address_id (an address from the customer's address book) or address (a one-off address).",
            {"fields": ["address_id", "address"]},
        )
    order = c.load_order(ctx, order_id, change="change its orders")
    status = order["status"]
    if status not in c.ADDRESS_EDITABLE_STATUSES:
        reason = "order_closed" if status == "cancelled" else "already_shipped"
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Order {order_id} is {status}; the shipping address can only be changed before the order ships.",
            {"reason": reason, "order_id": order_id, "current_status": status},
        )
    dispatched = ctx.db.one(
        "SELECT id, status FROM shipments WHERE order_id = :id AND status IN ('in_transit', 'exception', 'delivered', 'returned') ORDER BY id",
        id=order_id,
    )
    if dispatched is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Shipment {dispatched['id']} of order {order_id} has already left the warehouse; the shipping address can no longer be changed.",
            {"reason": "shipment_dispatched", "order_id": order_id, "shipment_id": dispatched["id"], "shipment_status": dispatched["status"]},
        )
    if address_id is not None:
        row = ctx.db.get("addresses", address_id)
        if row is None:
            raise c.not_found("address", address_id)
        if row["customer_id"] != order["customer_id"]:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Address {address_id} belongs to customer {row['customer_id']}, but order {order_id} belongs to {order['customer_id']}.",
                {"field": "address_id", "address_customer_id": row["customer_id"], "order_customer_id": order["customer_id"]},
            )
        new = {
            "shipping_address_id": row["id"], "ship_name": row["recipient_name"], "ship_line1": row["line1"], "ship_line2": row["line2"],
            "ship_city": row["city"], "ship_state": row["state"], "ship_postal_code": row["postal_code"], "ship_country": row["country"],
        }
    else:
        line2 = address.get("line2")
        new = {
            "shipping_address_id": None, "ship_name": c.clean_text(address["recipient_name"], "address.recipient_name"),
            "ship_line1": c.clean_text(address["line1"], "address.line1"), "ship_line2": (line2.strip() or None) if isinstance(line2, str) else None,
            "ship_city": c.clean_text(address["city"], "address.city"), "ship_state": address["state"],
            "ship_postal_code": address["postal_code"], "ship_country": "US",
        }
    previous = c.ship_to(order)
    changed = any(order[field] != value for field, value in new.items())
    if changed:
        ctx.db.update("orders", {**new, "updated_at": ctx.now_iso()}, {"id": order_id})
        after = c.one_line(new["ship_name"], new["ship_line1"], new["ship_line2"], new["ship_city"], new["ship_state"], new["ship_postal_code"])
        c.audit(ctx, "order.address_changed", "order", order_id, order_id=order_id, old=c.ship_to_line(order), new=after)
    return {"order": c.order_view(ctx, order_id), "changed": changed, "previous_address": previous}


def add_order_note(ctx: ToolContext, *, order_id: str, body: str) -> dict:
    c.load_order(ctx, order_id)
    return {"note": c.add_note(ctx, order_id, body)}
