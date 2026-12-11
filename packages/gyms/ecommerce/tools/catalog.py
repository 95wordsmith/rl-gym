"""Catalog and inventory tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

_SORT_COLUMNS = {
    "name": "p.name {dir}, p.variant {dir}",
    "price": "p.price_cents {dir}",
    "available": "(v.quantity_on_hand - v.quantity_reserved) {dir}",
    "created_at": "p.created_at {dir}",
}


def list_categories(ctx: ToolContext, *, parent_id: str | None = None, page: int | None = None, page_size: int | None = None) -> dict:
    params: dict = {}
    where = "1 = 1"
    if parent_id is not None:
        if ctx.db.get("categories", parent_id) is None:
            raise c.not_found("category", parent_id)
        where = "cat.parent_id = :parent_id"
        params["parent_id"] = parent_id
    return ctx.paginate(
        "SELECT cat.id, cat.name, cat.parent_id, parent.name AS parent_name, cat.description, "
        "(SELECT COUNT(*) FROM products p WHERE p.category_id = cat.id AND p.status = 'active') AS active_product_count "
        f"FROM categories cat LEFT JOIN categories parent ON parent.id = cat.parent_id WHERE {where}",
        params,
        key="categories",
        order_by="cat.id ASC",
        page=page,
        page_size=page_size,
    )


def search_products(
    ctx: ToolContext,
    *,
    query: str | None = None,
    category_id: str | None = None,
    status: str | None = None,
    in_stock_only: bool | None = None,
    min_price_cents: int | None = None,
    max_price_cents: int | None = None,
    sort_by: str = "name",
    sort_order: str = "asc",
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
                f"(LOWER(p.name) LIKE :{key} ESCAPE '\\' OR LOWER(p.variant) LIKE :{key} ESCAPE '\\' "
                f"OR LOWER(p.sku) LIKE :{key} ESCAPE '\\' OR LOWER(c.name) LIKE :{key} ESCAPE '\\')"
            )
    if category_id is not None:
        if ctx.db.get("categories", category_id) is None:
            raise c.not_found("category", category_id)
        where.append("(p.category_id = :category_id OR c.parent_id = :category_id)")
        params["category_id"] = category_id
    if status == "draft" and not c.can_see_drafts(ctx):
        raise ToolError(
            ErrorCode.PERMISSION_DENIED,
            "Draft products are only visible to roles with catalog:write.",
            {"status": "draft", "missing_permissions": ["catalog:write"]},
        )
    if status is not None:
        where.append("p.status = :status")
        params["status"] = status
    if not c.can_see_drafts(ctx):
        where.append("p.status <> 'draft'")
    if in_stock_only:
        where.append("v.quantity_on_hand - v.quantity_reserved > 0")
    if min_price_cents is not None and max_price_cents is not None and min_price_cents > max_price_cents:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "min_price_cents must not be greater than max_price_cents.",
            {"fields": ["min_price_cents", "max_price_cents"]},
        )
    if min_price_cents is not None:
        where.append("p.price_cents >= :min_price")
        params["min_price"] = min_price_cents
    if max_price_cents is not None:
        where.append("p.price_cents <= :max_price")
        params["max_price"] = max_price_cents
    direction = "DESC" if sort_order == "desc" else "ASC"
    result = ctx.paginate(
        c.PRODUCT_SELECT + (" WHERE " + " AND ".join(where) if where else ""),
        params,
        key="products",
        order_by=_SORT_COLUMNS[sort_by].format(dir=direction) + ", p.id ASC",
        page=page,
        page_size=page_size,
    )
    result["products"] = [c.product_summary(row) for row in result["products"]]
    return result


def get_product(ctx: ToolContext, *, product_id: str | None = None, sku: str | None = None) -> dict:
    if (product_id is None) == (sku is None):
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Provide exactly one of product_id or sku.", {"fields": ["product_id", "sku"]})
    return {"product": c.product_view(c.load_product(ctx, product_id=product_id, sku=sku))}


def create_product(
    ctx: ToolContext,
    *,
    sku: str,
    name: str,
    variant: str,
    category_id: str,
    price_cents: int,
    description: str,
    status: str = "active",
    initial_quantity: int = 0,
    reorder_level: int = 10,
    bin_location: str | None = None,
) -> dict:
    name = c.clean_text(name, "name")
    variant = c.clean_text(variant, "variant")
    description = c.clean_text(description, "description")
    category = ctx.db.get("categories", category_id)
    if category is None:
        raise c.not_found("category", category_id)
    if category["parent_id"] is None:
        children = ctx.db.query("SELECT id, name FROM categories WHERE parent_id = :p ORDER BY id", p=category_id)
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{category['name']} ({category_id}) is a top-level category; products must be filed under one of its sub-categories.",
            {"field": "category_id", "category_id": category_id, "sub_categories": children},
        )
    existing = ctx.db.one("SELECT id, name, variant FROM products WHERE sku = :sku", sku=sku)
    if existing is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"SKU {sku} is already used by product {existing['id']} ({existing['name']}, {existing['variant']}).",
            {"sku": sku, "existing_product_id": existing["id"]},
        )
    twin = ctx.db.one(
        "SELECT id, sku FROM products WHERE LOWER(name) = :name AND LOWER(variant) = :variant", name=name.lower(), variant=variant.lower()
    )
    if twin is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"A product named {name!r} with variant {variant!r} already exists ({twin['id']}, SKU {twin['sku']}).",
            {"name": name, "variant": variant, "existing_product_id": twin["id"]},
        )
    now = ctx.now_iso()
    product_id = ctx.ids.next("products", prefix="prod_", width=4)
    ctx.db.insert(
        "products",
        {
            "id": product_id, "sku": sku, "name": name, "variant": variant, "description": description, "category_id": category_id,
            "price_cents": price_cents, "status": status, "created_at": now, "updated_at": now,
        },
    )
    ctx.db.insert(
        "inventory",
        {
            "product_id": product_id, "quantity_on_hand": initial_quantity, "quantity_reserved": 0, "reorder_level": reorder_level,
            "bin_location": (bin_location or "").strip() or "UNASSIGNED", "updated_at": now,
        },
    )
    c.audit(ctx, "product.created", "product", product_id, new=sku, note=f"{name} ({variant}), {price_cents} cents, opening stock {initial_quantity}")
    return {"product": c.product_view(c.load_product(ctx, product_id=product_id))}


def update_inventory(
    ctx: ToolContext,
    *,
    product_id: str,
    reason: str,
    adjustment: int | None = None,
    set_quantity_on_hand: int | None = None,
    note: str | None = None,
) -> dict:
    if (adjustment is None) == (set_quantity_on_hand is None):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "Provide exactly one of adjustment (units to add or remove) or set_quantity_on_hand (the counted total).",
            {"fields": ["adjustment", "set_quantity_on_hand"]},
        )
    if adjustment == 0:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "adjustment must not be 0.", {"field": "adjustment"})
    product = c.load_product(ctx, product_id=product_id)
    on_hand = product["quantity_on_hand"]
    reserved = product["quantity_reserved"]
    target = on_hand + adjustment if adjustment is not None else int(set_quantity_on_hand)
    label = f"{product['name']} ({product['variant']})"
    if target < 0:
        raise ToolError(
            ErrorCode.LIMIT_EXCEEDED,
            f"Cannot remove {-(adjustment or 0)} units of {label}: only {on_hand} are on hand. Stock cannot go negative.",
            {"reason": "negative_stock", "product_id": product_id, "quantity_on_hand": on_hand, "requested_quantity_on_hand": target},
        )
    if target < reserved:
        raise ToolError(
            ErrorCode.LIMIT_EXCEEDED,
            f"Cannot set the stock of {label} to {target}: {reserved} units are reserved for open orders, so at least {reserved} must stay on hand.",
            {
                "reason": "below_reserved", "product_id": product_id, "quantity_on_hand": on_hand, "quantity_reserved": reserved,
                "requested_quantity_on_hand": target, "minimum_quantity_on_hand": reserved,
            },
        )
    changed = target != on_hand
    if changed:
        ctx.db.update("inventory", {"quantity_on_hand": target, "updated_at": ctx.now_iso()}, {"product_id": product_id})
        detail = reason if not (note and note.strip()) else f"{reason}: {note.strip()}"
        c.audit(ctx, "inventory.adjusted", "inventory", product_id, old=on_hand, new=target, note=detail)
    return {
        "product": c.product_view(c.load_product(ctx, product_id=product_id)),
        "previous_quantity_on_hand": on_hand,
        "quantity_change": target - on_hand,
        "changed": changed,
    }
