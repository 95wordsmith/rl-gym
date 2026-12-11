"""Directory tools: users, teams and the label catalogue."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError, placeholders

from . import _common as c


def search_users(
    ctx: ToolContext,
    *,
    query: str | None = None,
    team_id: str | None = None,
    project_key: str | None = None,
    is_active: bool | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    where = ["1 = 1"]
    params: dict = {}
    if query is not None:
        terms = c.like_terms(query)
        if not terms:
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        for index, term in enumerate(terms):
            params[f"q{index}"] = term
            where.append(
                f"(LOWER(u.name) LIKE :q{index} ESCAPE '\\' OR LOWER(u.email) LIKE :q{index} ESCAPE '\\' OR LOWER(u.title) LIKE :q{index} ESCAPE '\\')"
            )
    if team_id is not None:
        if ctx.db.get("teams", team_id) is None:
            raise ToolError(ErrorCode.NOT_FOUND, f"Team {team_id!r} was not found.", {"entity": "team", "id": team_id})
        where.append("u.team_id = :team_id")
        params["team_id"] = team_id
    if project_key is not None:
        project = c.load_project(ctx, project_key)
        where.append("EXISTS (SELECT 1 FROM project_memberships pm WHERE pm.user_id = u.id AND pm.project_key = :project_key)")
        params["project_key"] = project["key"]
    if is_active is not None:
        where.append("u.is_active = :is_active")
        params["is_active"] = 1 if is_active else 0
    result = ctx.paginate(
        "SELECT u.id, u.name, u.email, u.title, u.team_id, t.name AS team_name, u.role, u.is_active FROM users u "
        "LEFT JOIN teams t ON t.id = u.team_id WHERE " + " AND ".join(where),
        params,
        key="users",
        order_by="u.name ASC, u.id ASC",
        page=page,
        page_size=page_size,
    )
    # Project memberships are listed only for projects the acting user may see.
    memberships: dict[str, list[str]] = {row["id"]: [] for row in result["users"]}
    if memberships:
        names, id_params = placeholders("uid", list(memberships))
        visible, visible_params = c.visible_projects_clause(ctx)
        rows = ctx.db.query(
            f"SELECT pm.user_id, pm.project_key FROM project_memberships pm JOIN projects p ON p.key = pm.project_key "
            f"WHERE pm.user_id IN ({names}) AND {visible} ORDER BY pm.project_key",
            {**id_params, **visible_params},
        )
        for row in rows:
            memberships[row["user_id"]].append(row["project_key"])
    result["users"] = [{**row, "is_active": bool(row["is_active"]), "project_keys": memberships[row["id"]]} for row in result["users"]]
    return result


def list_teams(ctx: ToolContext, *, page: int | None = None, page_size: int | None = None) -> dict:
    return ctx.paginate(
        "SELECT t.id, t.name, t.description, (SELECT COUNT(*) FROM users u WHERE u.team_id = t.id AND u.is_active = 1) AS member_count FROM teams t",
        {},
        key="teams",
        order_by="t.name ASC, t.id ASC",
        page=page,
        page_size=page_size,
    )


def list_labels(ctx: ToolContext, *, query: str | None = None, page: int | None = None, page_size: int | None = None) -> dict:
    visible, params = c.visible_projects_clause(ctx)
    where = ["1 = 1"]
    if query is not None:
        terms = c.like_terms(query)
        if not terms:
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        for index, term in enumerate(terms):
            params[f"q{index}"] = term
            where.append(f"(LOWER(l.name) LIKE :q{index} ESCAPE '\\' OR LOWER(COALESCE(l.description, '')) LIKE :q{index} ESCAPE '\\')")
    return ctx.paginate(
        "SELECT l.name, l.description, (SELECT COUNT(*) FROM issue_labels il JOIN issues i ON i.key = il.issue_key "
        f"JOIN projects p ON p.key = i.project_key WHERE il.label = l.name AND i.status <> 'done' AND {visible}) AS open_issue_count "
        "FROM labels l WHERE " + " AND ".join(where),
        params,
        key="labels",
        order_by="l.name ASC",
        page=page,
        page_size=page_size,
    )
