"""E-commerce gym tools. Every public name here matches a tool in ``tools.json``."""

from .catalog import create_product, get_product, list_categories, search_products, update_inventory
from .customers import get_customer, search_customers, update_customer_address
from .orders import (
    add_order_note,
    cancel_order,
    create_order,
    get_customer_orders,
    get_order,
    search_orders,
    update_order_status,
    update_shipping_address,
)
from .payments import capture_payment, list_payments, process_refund, review_refund
from .shipments import create_shipment, list_shipments, update_shipment

__all__ = [
    "add_order_note",
    "cancel_order",
    "capture_payment",
    "create_order",
    "create_product",
    "create_shipment",
    "get_customer",
    "get_customer_orders",
    "get_order",
    "get_product",
    "list_categories",
    "list_payments",
    "list_shipments",
    "process_refund",
    "review_refund",
    "search_customers",
    "search_orders",
    "search_products",
    "update_customer_address",
    "update_inventory",
    "update_order_status",
    "update_shipment",
    "update_shipping_address",
]
