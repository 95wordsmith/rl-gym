"""Payment and refund tools. All amounts are integer cents."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c


def _load_payment(ctx: ToolContext, payment_id: str, *, change: str) -> tuple[dict, dict]:
    """Return ``(payment, order)`` after checking that the acting principal may change this account's records."""
    payment = ctx.db.get("payments", payment_id)
    if payment is None:
        raise c.not_found("payment", payment_id)
    order = c.load_order(ctx, payment["order_id"], change=change)
    return payment, order


def list_payments(
    ctx: ToolContext,
    *,
    order_id: str | None = None,
    customer_id: str | None = None,
    status: str | None = None,
    method: str | None = None,
    refund_status: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where: list[str] = []
    params: dict = {}
    if order_id is not None:
        c.load_order(ctx, order_id)
        where.append("p.order_id = :order_id")
        params["order_id"] = order_id
    if customer_id is not None:
        c.load_customer(ctx, customer_id)
        where.append("o.customer_id = :customer_id")
        params["customer_id"] = customer_id
    if status is not None:
        where.append("p.status = :status")
        params["status"] = status
    if method is not None:
        where.append("p.method = :method")
        params["method"] = method
    if refund_status is not None:
        where.append("EXISTS (SELECT 1 FROM refunds r WHERE r.payment_id = p.id AND r.status = :refund_status)")
        params["refund_status"] = refund_status
    result = ctx.paginate(
        "SELECT p.* FROM payments p JOIN orders o ON o.id = p.order_id" + (" WHERE " + " AND ".join(where) if where else ""),
        params,
        key="payments",
        order_by="p.created_at DESC, p.id DESC",
        page=page,
        page_size=10 if page_size is None else page_size,
    )
    result["payments"] = c.payment_views(ctx, result["payments"])
    return result


def capture_payment(ctx: ToolContext, *, payment_id: str) -> dict:
    payment, order = _load_payment(ctx, payment_id, change="capture its payments")
    if payment["status"] != "authorized":
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Payment {payment_id} is {payment['status']}; only an authorized payment can be captured.",
            {"payment_id": payment_id, "current_status": payment["status"], "requested_status": "captured", "allowed": []},
        )
    if order["status"] != "pending":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Payment {payment_id} belongs to order {order['id']}, which is {order['status']}; only payments of pending orders can be captured.",
            {"reason": "order_not_pending", "payment_id": payment_id, "order_id": order["id"], "order_status": order["status"]},
        )
    now = ctx.now_iso()
    ctx.db.update("payments", {"status": "captured", "captured_at": now}, {"id": payment_id})
    c.audit(ctx, "payment.captured", "payment", payment_id, order_id=order["id"], old="authorized", new="captured", note=f"{payment['amount_cents']} cents")
    captured = int(ctx.db.scalar("SELECT COALESCE(SUM(amount_cents), 0) FROM payments WHERE order_id = :id AND status = 'captured'", id=order["id"]))
    return {
        "payment": c.payment_view(ctx, payment_id),
        "order_id": order["id"],
        "order_status": order["status"],
        "order_fully_paid": captured >= order["total_cents"],
    }


def process_refund(
    ctx: ToolContext,
    *,
    payment_id: str,
    amount_cents: int,
    reason: str,
    order_item_id: str | None = None,
    note: str | None = None,
) -> dict:
    payment, order = _load_payment(ctx, payment_id, change="refund its payments")
    if payment["status"] != "captured":
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Payment {payment_id} is {payment['status']}; only captured payments can be refunded.",
            {"reason": "payment_not_captured", "payment_id": payment_id, "payment_status": payment["status"]},
        )
    view = c.payment_view(ctx, payment_id)
    if amount_cents > view["refundable_cents"]:
        raise ToolError(
            ErrorCode.LIMIT_EXCEEDED,
            f"Cannot refund {c.money(amount_cents)} on payment {payment_id}: {c.money(payment['amount_cents'])} was captured, "
            f"{c.money(view['refunded_cents'])} is already refunded and {c.money(view['pending_refund_cents'])} is waiting for approval, "
            f"so at most {c.money(view['refundable_cents'])} can still be refunded.",
            {
                "reason": "exceeds_refundable_amount", "payment_id": payment_id, "captured_cents": payment["amount_cents"],
                "refunded_cents": view["refunded_cents"], "pending_refund_cents": view["pending_refund_cents"],
                "refundable_cents": view["refundable_cents"], "requested_cents": amount_cents,
            },
        )
    if order_item_id is not None:
        item = ctx.db.get("order_items", order_item_id)
        if item is None:
            raise c.not_found("order item", order_item_id)
        if item["order_id"] != order["id"]:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Order item {order_item_id} belongs to order {item['order_id']}, but payment {payment_id} belongs to order {order['id']}.",
                {"field": "order_item_id", "item_order_id": item["order_id"], "payment_order_id": order["id"]},
            )
        used = int(
            ctx.db.scalar(
                "SELECT COALESCE(SUM(amount_cents), 0) FROM refunds WHERE order_item_id = :i AND status IN ('processed', 'pending_approval')",
                i=order_item_id,
            )
        )
        if amount_cents > item["line_total_cents"] - used:
            raise ToolError(
                ErrorCode.LIMIT_EXCEEDED,
                f"Cannot refund {c.money(amount_cents)} for order item {order_item_id}: the line total is {c.money(item['line_total_cents'])} "
                f"and {c.money(used)} of it is already refunded or waiting for approval.",
                {
                    "reason": "exceeds_line_total", "order_item_id": order_item_id, "line_total_cents": item["line_total_cents"],
                    "already_refunded_cents": used, "refundable_cents": item["line_total_cents"] - used, "requested_cents": amount_cents,
                },
            )
    needs_approval = amount_cents > c.REFUND_APPROVAL_THRESHOLD_CENTS and not ctx.principal.has("refunds:approve")
    now = ctx.now_iso()
    refund_id = ctx.ids.next("refunds", prefix="ref_", width=4)
    status = "pending_approval" if needs_approval else "processed"
    ctx.db.insert(
        "refunds",
        {
            "id": refund_id, "payment_id": payment_id, "order_id": order["id"], "order_item_id": order_item_id, "amount_cents": amount_cents,
            "reason": reason, "status": status, "note": (note or "").strip() or None, "requested_by": ctx.principal.user_id,
            "created_at": now, "processed_at": None if needs_approval else now,
        },
    )
    if not needs_approval:
        ctx.db.update("payments", {"refunded_cents": payment["refunded_cents"] + amount_cents}, {"id": payment_id})
    c.audit(ctx, "refund.created", "refund", refund_id, order_id=order["id"], new=status, note=f"{amount_cents} cents, {reason}")
    return {
        "refund": c.refund_view(ctx.db.get("refunds", refund_id)),
        "payment": c.payment_view(ctx, payment_id),
        "requires_approval": needs_approval,
    }


def review_refund(ctx: ToolContext, *, refund_id: str, decision: str, note: str | None = None) -> dict:
    refund = ctx.db.get("refunds", refund_id)
    if refund is None:
        raise c.not_found("refund", refund_id)
    payment, order = _load_payment(ctx, refund["payment_id"], change="review its refunds")
    if refund["status"] != "pending_approval":
        raise ToolError(
            ErrorCode.INVALID_TRANSITION,
            f"Refund {refund_id} is {refund['status']}; only refunds in pending_approval can be approved or rejected.",
            {"refund_id": refund_id, "current_status": refund["status"], "requested_decision": decision, "allowed": []},
        )
    now = ctx.now_iso()
    if decision == "approve":
        ctx.db.update(
            "refunds",
            {"status": "processed", "processed_at": now, "reviewed_by": ctx.principal.user_id, "reviewed_at": now},
            {"id": refund_id},
        )
        ctx.db.update("payments", {"refunded_cents": payment["refunded_cents"] + refund["amount_cents"]}, {"id": payment["id"]})
        c.audit(ctx, "refund.approved", "refund", refund_id, order_id=order["id"], old="pending_approval", new="processed", note=(note or "").strip() or None)
    else:
        ctx.db.update("refunds", {"status": "rejected", "reviewed_by": ctx.principal.user_id, "reviewed_at": now}, {"id": refund_id})
        c.audit(ctx, "refund.rejected", "refund", refund_id, order_id=order["id"], old="pending_approval", new="rejected", note=(note or "").strip() or None)
    return {"refund": c.refund_view(ctx.db.get("refunds", refund_id)), "payment": c.payment_view(ctx, payment["id"])}
