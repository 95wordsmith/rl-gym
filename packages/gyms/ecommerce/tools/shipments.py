"""Shipment tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def list_shipments(
    ctx: ToolContext,
    *,
    order_id: str | None = None,
    status: str | None = None,
    carrier: str | None = None,
    tracking_number: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where: list[str] = []
    params: dict = {}
    if order_id is not None:
        c.load_order(ctx, order_id)
        where.append("s.order_id = :order_id")
        params["order_id"] = order_id
    if status is not None:
        where.append("s.status = :status")
        params["status"] = status
    if carrier is not None:
        where.append("s.carrier = :carrier")
        params["carrier"] = carrier
    if tracking_number is not None:
        where.append("s.tracking_number = :tracking_number")
        params["tracking_number"] = tracking_number.strip().upper()
    result = ctx.paginate(
        "SELECT s.* FROM shipments s" + (" WHERE " + " AND ".join(where) if where else ""),
        params,
        key="shipments",
        order_by="s.created_at DESC, s.id DESC",
        page=page,
        page_size=page_size,
    )
    result["shipments"] = [c.shipment_view(row) for row in result["shipments"]]
    return result


def _require_free_tracking_number(ctx: ToolContext, tracking_number: str, *, except_id: str | None = None) -> None:
    other = ctx.db.one("SELECT id, order_id FROM shipments WHERE tracking_number = :t", t=tracking_number)
    if other is not None and other["id"] != except_id:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Tracking number {tracking_number} is already used by shipment {other['id']} (order {other['order_id']}).",
            {"reason": "duplicate_tracking_number", "tracking_number": tracking_number, "existing_shipment_id": other["id"]},
        )


def create_shipment(
    ctx: ToolContext,
    *,
    order_id: str,
    carrier: str,
    tracking_number: str | None = None,
    service: str | None = None,
) -> dict:
    order = c.load_order(ctx, order_id, change="ship its orders")
    if order["status"] != "fulfilled":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Order {order_id} is {order['status']}; a shipment can only be created for a fulfilled order "
            "(picked and packed, not yet shipped).",
            {"reason": "order_not_fulfilled", "order_id": order_id, "current_status": order["status"], "required_status": "fulfilled"},
        )
    active = ctx.db.one("SELECT id, status FROM shipments WHERE order_id = :id AND status <> 'cancelled' ORDER BY id", id=order_id)
    if active is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Order {order_id} already has shipment {active['id']} ({active['status']}). Update that shipment or cancel its label first.",
            {"reason": "shipment_exists", "order_id": order_id, "existing_shipment_id": active["id"], "existing_status": active["status"]},
        )
    if tracking_number is None:
        tracking_number = c.TRACKING_PREFIX[carrier] + ctx.ids.token("tracking", 14).upper()
    _require_free_tracking_number(ctx, tracking_number)
    now = ctx.now_iso()
    shipment_id = ctx.ids.next("shipments", prefix="shp_", width=5)
    ctx.db.insert(
        "shipments",
        {
            "id": shipment_id, "order_id": order_id, "carrier": carrier, "service": service or order["shipping_method"],
            "tracking_number": tracking_number, "status": "label_created", "created_at": now, "updated_at": now,
        },
    )
    c.audit(ctx, "shipment.created", "shipment", shipment_id, order_id=order_id, new="label_created", note=f"{carrier} {tracking_number}")
    return {"shipment": c.shipment_view(ctx.db.get("shipments", shipment_id)), "order_id": order_id, "order_status": order["status"]}


def update_shipment(
    ctx: ToolContext,
    *,
    shipment_id: str,
    status: str | None = None,
    carrier: str | None = None,
    tracking_number: str | None = None,
) -> dict:
    if status is None and carrier is None and tracking_number is None:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide at least one of status, carrier or tracking_number.",
            {"fields": ["status", "carrier", "tracking_number"]},
        )
    shipment = ctx.db.get("shipments", shipment_id)
    if shipment is None:
        raise c.not_found("shipment", shipment_id)
    order = c.load_order(ctx, shipment["order_id"], change="change its shipments")
    current = shipment["status"]
    now = ctx.now_iso()
    values: dict = {}

    relabel = (carrier is not None and carrier != shipment["carrier"]) or (tracking_number is not None and tracking_number != shipment["tracking_number"])
    if relabel:
        if current != "label_created":
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Shipment {shipment_id} is {current}; carrier and tracking number can only be changed while the label has not been handed over (label_created).",
                {"reason": "shipment_not_editable", "shipment_id": shipment_id, "current_status": current},
            )
        if carrier is not None and carrier != shipment["carrier"]:
            values["carrier"] = carrier
        if tracking_number is not None and tracking_number != shipment["tracking_number"]:
            _require_free_tracking_number(ctx, tracking_number, except_id=shipment_id)
            values["tracking_number"] = tracking_number

    if status is not None:
        allowed = c.SHIPMENT_TRANSITIONS[current]
        if status not in allowed:
            if not allowed:
                hint = f"{current} shipments are final"
            elif status == current:
                hint = "it is already in that status"
            else:
                hint = f"allowed from {current}: {', '.join(allowed)}"
            raise ToolError(
                ErrorCode.INVALID_TRANSITION,
                f"Cannot move shipment {shipment_id} from {current} to {status} ({hint}).",
                {"shipment_id": shipment_id, "current_status": current, "requested_status": status, "allowed": list(allowed)},
            )
        if status == "in_transit" and current == "label_created" and order["status"] != "fulfilled":
            raise ToolError(
                ErrorCode.CONFLICT,
                f"Shipment {shipment_id} cannot leave the warehouse: order {order['id']} is {order['status']}, not fulfilled.",
                {"reason": "order_not_fulfilled", "shipment_id": shipment_id, "order_id": order["id"], "order_status": order["status"]},
            )
        values["status"] = status
        if status == "in_transit" and shipment["shipped_at"] is None:
            values["shipped_at"] = now
        if status == "delivered":
            values["delivered_at"] = now

    if values:
        ctx.db.update("shipments", {**values, "updated_at": now}, {"id": shipment_id})
        if "carrier" in values or "tracking_number" in values:
            c.audit(
                ctx, "shipment.updated", "shipment", shipment_id, order_id=order["id"],
                old=f"{shipment['carrier']} {shipment['tracking_number']}",
                new=f"{values.get('carrier', shipment['carrier'])} {values.get('tracking_number', shipment['tracking_number'])}",
            )
        if "status" in values:
            c.audit(ctx, "shipment.status_changed", "shipment", shipment_id, order_id=order["id"], old=current, new=status)
    return {
        "shipment": c.shipment_view(ctx.db.get("shipments", shipment_id)),
        "previous_status": current,
        "changed": bool(values),
        "order_id": order["id"],
        "order_status": order["status"],
    }
