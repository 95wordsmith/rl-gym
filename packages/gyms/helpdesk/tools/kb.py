"""Knowledge-base tools. Article lifecycle: draft → published → archived (archived is immutable)."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

KB_TRANSITIONS = {"draft": ("published", "archived"), "published": ("archived",), "archived": ()}

ARTICLE_SELECT = """
SELECT k.id, k.title, k.body, k.category_id, kc.name AS category_name, k.status, k.author_id, k.created_at, k.updated_at
FROM kb_articles k JOIN kb_categories kc ON kc.id = k.category_id
"""


def _require_category(ctx: ToolContext, category_id: str) -> None:
    if ctx.db.get("kb_categories", category_id) is None:
        categories = [row["id"] for row in ctx.db.query("SELECT id FROM kb_categories ORDER BY id")]
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"Knowledge-base category {category_id!r} was not found.",
            {"entity": "kb_category", "id": category_id, "available": categories},
        )


def _load(ctx: ToolContext, article_id: str) -> dict:
    row = ctx.db.one(ARTICLE_SELECT + " WHERE k.id = :id", id=article_id)
    if row is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Article {article_id!r} was not found.", {"entity": "kb_article", "id": article_id})
    return row


def search_kb_articles(
    ctx: ToolContext,
    *,
    query: str | None = None,
    status: str = "published",
    category_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict = {}
    if status != "any":
        where.append("k.status = :status")
        params["status"] = status
    if category_id:
        where.append("k.category_id = :category_id")
        params["category_id"] = category_id
    for index, term in enumerate(c.like_terms(query or "")):
        params[f"q{index}"] = term
        where.append(f"(LOWER(k.title) LIKE :q{index} ESCAPE '\\' OR LOWER(k.body) LIKE :q{index} ESCAPE '\\')")
    result = ctx.paginate(
        ARTICLE_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="articles",
        order_by="k.updated_at DESC, k.id ASC",
        page=page,
        page_size=page_size,
    )
    result["articles"] = [
        {
            "id": row["id"],
            "title": row["title"],
            "category_id": row["category_id"],
            "category_name": row["category_name"],
            "status": row["status"],
            "updated_at": row["updated_at"],
            "snippet": row["body"][:160],
        }
        for row in result["articles"]
    ]
    return result


def get_kb_article(ctx: ToolContext, *, article_id: str) -> dict:
    return {"article": _load(ctx, article_id)}


def create_kb_article(ctx: ToolContext, *, title: str, body: str, category_id: str, status: str = "draft") -> dict:
    _require_category(ctx, category_id)
    if status == "published":
        ctx.require("kb:publish", message="Your role may write drafts but not publish articles.")
    now = ctx.now_iso()
    article_id = ctx.ids.next("kb_articles", prefix="kb_", width=3)
    ctx.db.insert(
        "kb_articles",
        {
            "id": article_id,
            "title": title.strip(),
            "body": body.strip(),
            "category_id": category_id,
            "status": status,
            "author_id": ctx.principal.user_id,
            "created_at": now,
            "updated_at": now,
        },
    )
    ctx.log("kb_article_created", article_id=article_id, status=status)
    return {"article": _load(ctx, article_id)}


def update_kb_article(
    ctx: ToolContext,
    *,
    article_id: str,
    title: str | None = None,
    body: str | None = None,
    category_id: str | None = None,
    status: str | None = None,
) -> dict:
    if title is None and body is None and category_id is None and status is None:
        raise ToolError(ErrorCode.VALIDATION_ERROR, "Provide at least one of title, body, category_id or status.", {})
    article = _load(ctx, article_id)
    previous = article["status"]
    if previous == "archived":
        if status is not None:
            raise ToolError(
                ErrorCode.INVALID_TRANSITION,
                f"Article {article_id} is archived; archived articles cannot change status.",
                {"article_id": article_id, "current_status": previous, "requested_status": status, "allowed": []},
            )
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Article {article_id} is archived and can no longer be edited.",
            {"article_id": article_id, "current_status": previous},
        )
    values: dict = {}
    if status is not None and status != previous:
        if status not in KB_TRANSITIONS[previous]:
            raise ToolError(
                ErrorCode.INVALID_TRANSITION,
                f"Cannot move article {article_id} from {previous} to {status}.",
                {"article_id": article_id, "current_status": previous, "requested_status": status, "allowed": list(KB_TRANSITIONS[previous])},
            )
        if status == "published":
            ctx.require("kb:publish", message="Your role may edit drafts but not publish articles.")
        values["status"] = status
    if category_id is not None:
        _require_category(ctx, category_id)
        values["category_id"] = category_id
    if title is not None:
        values["title"] = title.strip()
    if body is not None:
        values["body"] = body.strip()
    if values:
        values["updated_at"] = ctx.now_iso()
        ctx.db.update("kb_articles", values, {"id": article_id})
        ctx.log("kb_article_updated", article_id=article_id, fields=sorted(k for k in values if k != "updated_at"))
    return {"article": _load(ctx, article_id), "previous_status": previous}
