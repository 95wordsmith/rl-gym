"""Direct-message tools. A direct message lives in one workspace and both people must belong to it."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

DM_SELECT = """
SELECT d.id, d.workspace_id, d.sender_id, s.name AS sender_name, d.recipient_id, r.name AS recipient_name,
       d.text, d.created_at
FROM direct_messages d
JOIN users s ON s.id = d.sender_id
JOIN users r ON r.id = d.recipient_id
"""


def list_direct_messages(
    ctx: ToolContext,
    *,
    with_user_id: str | None = None,
    workspace_id: str | None = None,
    query: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    # Only conversations the acting user takes part in are ever returned.
    where = ["(d.sender_id = :me OR d.recipient_id = :me)"]
    params: dict = {"me": c.me(ctx)}
    if with_user_id is not None:
        if with_user_id == c.me(ctx):
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                "with_user_id is your own id. Pass the other person's id, or omit it to list all of your direct messages.",
                {"field": "with_user_id", "reason": "is_yourself"},
            )
        c.load_user(ctx, with_user_id)
        where.append("(d.sender_id = :other OR d.recipient_id = :other)")
        params["other"] = with_user_id
    if workspace_id is not None:
        c.require_workspace(ctx, workspace_id)
        where.append("d.workspace_id = :workspace_id")
        params["workspace_id"] = workspace_id
    if query is not None:
        if not query.strip():
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        c.add_text_search(where, params, query, ["d.text"])
    result = ctx.paginate(
        DM_SELECT + " WHERE " + " AND ".join(where),
        params,
        key="direct_messages",
        order_by="d.created_at DESC, d.id DESC",
        page=page,
        page_size=page_size,
    )
    for row in result["direct_messages"]:
        row["direction"] = "sent" if row["sender_id"] == c.me(ctx) else "received"
    return result


def send_direct_message(ctx: ToolContext, *, workspace_id: str, recipient_id: str, text: str) -> dict:
    body = c.clean_text(text)
    workspace = c.require_workspace(ctx, workspace_id)
    recipient = c.load_user(ctx, recipient_id)
    if recipient["id"] == c.me(ctx):
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            "You cannot send a direct message to yourself.",
            {"field": "recipient_id", "reason": "cannot_message_self"},
        )
    if not c.in_workspace(ctx, workspace["id"], recipient["id"]):
        shared = c.shared_workspaces(ctx, [recipient["id"]])[recipient["id"]]
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{recipient['name']} ({recipient['id']}) is not a member of workspace {workspace['id']}. Direct messages are "
            "only possible between members of the same workspace; send it in a workspace you both belong to.",
            {
                "field": "recipient_id",
                "reason": "recipient_not_in_workspace",
                "workspace_id": workspace["id"],
                "shared_workspace_ids": shared,
            },
        )
    if not recipient["is_active"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{recipient['name']} ({recipient['id']}) is deactivated and can no longer receive direct messages.",
            {"field": "recipient_id", "reason": "user_deactivated"},
        )
    if recipient["is_bot"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{recipient['name']} ({recipient['id']}) is a bot and does not accept direct messages.",
            {"field": "recipient_id", "reason": "recipient_is_bot"},
        )
    message_id = ctx.ids.next("direct_messages", prefix="D-")
    ctx.db.insert(
        "direct_messages",
        {
            "id": message_id,
            "workspace_id": workspace["id"],
            "sender_id": c.me(ctx),
            "recipient_id": recipient["id"],
            "text": body,
            "created_at": ctx.now_iso(),
        },
    )
    row = ctx.db.one(DM_SELECT + " WHERE d.id = :id", id=message_id)
    assert row is not None
    return {"direct_message": {**row, "direction": "sent"}}
