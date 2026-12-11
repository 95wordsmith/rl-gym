"""Project and project-membership tools."""

from __future__ import annotations

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

_PROJECT_SELECT = """
SELECT p.key, p.name, p.description, p.visibility, p.status, t.name AS team_name,
       (SELECT pm.role FROM project_memberships pm WHERE pm.project_key = p.key AND pm.user_id = :me) AS your_role,
       (SELECT COUNT(*) FROM project_memberships pm WHERE pm.project_key = p.key) AS member_count,
       (SELECT COUNT(*) FROM issues i WHERE i.project_key = p.key AND i.status <> 'done') AS open_issue_count
FROM projects p
LEFT JOIN teams t ON t.id = p.team_id
"""


def _project_detail(ctx: ToolContext, key: str) -> dict:
    row = ctx.db.one(
        "SELECT p.*, t.name AS team_name, u.name AS created_by_name FROM projects p "
        "LEFT JOIN teams t ON t.id = p.team_id JOIN users u ON u.id = p.created_by WHERE p.key = :k",
        k=key,
    )
    assert row is not None
    counts = {status: 0 for status in (*c.OPEN_STATUSES, "done")}
    for item in ctx.db.query("SELECT status, COUNT(*) AS n FROM issues WHERE project_key = :k GROUP BY status", k=key):
        counts[item["status"]] = int(item["n"])
    leads = ctx.db.query(
        "SELECT pm.user_id, u.name FROM project_memberships pm JOIN users u ON u.id = pm.user_id "
        "WHERE pm.project_key = :k AND pm.role = 'lead' ORDER BY u.name, u.id",
        k=key,
    )
    active = ctx.db.one("SELECT id FROM sprints WHERE project_key = :k AND state = 'active'", k=key)
    return {
        "key": row["key"],
        "name": row["name"],
        "description": row["description"],
        "visibility": row["visibility"],
        "status": row["status"],
        "team_id": row["team_id"],
        "team_name": row["team_name"],
        "created_by": row["created_by"],
        "created_by_name": row["created_by_name"],
        "created_at": row["created_at"],
        "your_role": c.membership_role(ctx, key),
        "leads": leads,
        "member_count": int(ctx.db.scalar("SELECT COUNT(*) FROM project_memberships WHERE project_key = :k", k=key) or 0),
        "issue_counts": {**counts, "total": sum(counts.values())},
        "active_sprint": c.sprint_view(ctx, active["id"]) if active else None,
    }


def list_projects(
    ctx: ToolContext,
    *,
    query: str | None = None,
    status: str | None = None,
    member_only: bool | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> dict:
    visible, params = c.visible_projects_clause(ctx)
    params["me"] = ctx.principal.user_id
    where = [visible]
    if query is not None:
        terms = c.like_terms(query)
        if not terms:
            raise ToolError(ErrorCode.VALIDATION_ERROR, "query must contain at least one word.", {"field": "query"})
        for index, term in enumerate(terms):
            params[f"q{index}"] = term
            where.append(
                f"(LOWER(p.key) LIKE :q{index} ESCAPE '\\' OR LOWER(p.name) LIKE :q{index} ESCAPE '\\' "
                f"OR LOWER(p.description) LIKE :q{index} ESCAPE '\\')"
            )
    if status:
        where.append("p.status = :status")
        params["status"] = status
    if member_only:
        where.append("EXISTS (SELECT 1 FROM project_memberships mine WHERE mine.project_key = p.key AND mine.user_id = :me)")
    return ctx.paginate(
        _PROJECT_SELECT + " WHERE " + " AND ".join(where), params, key="projects", order_by="p.key ASC", page=page, page_size=page_size
    )


def get_project(ctx: ToolContext, *, project_key: str) -> dict:
    project = c.load_project(ctx, project_key)
    return {"project": _project_detail(ctx, project["key"])}


def create_project(
    ctx: ToolContext,
    *,
    key: str,
    name: str,
    description: str | None = None,
    visibility: str = "public",
    team_id: str | None = None,
) -> dict:
    clean_name = c.clean_text(name, "name", max_length=80)
    if ctx.db.one("SELECT 1 AS x FROM projects WHERE key = :k", k=key) is not None:
        raise ToolError(ErrorCode.CONFLICT, f"The project key {key} is already in use.", {"key": key, "reason": "key_taken"})
    if ctx.db.one("SELECT 1 AS x FROM projects WHERE LOWER(name) = :n", n=clean_name.lower()) is not None:
        raise ToolError(ErrorCode.CONFLICT, f"A project named {clean_name!r} already exists.", {"name": clean_name, "reason": "name_taken"})
    if team_id is not None and ctx.db.get("teams", team_id) is None:
        raise ToolError(ErrorCode.NOT_FOUND, f"Team {team_id!r} was not found.", {"entity": "team", "id": team_id})
    now = ctx.now_iso()
    me = ctx.principal.user_id
    ctx.db.insert(
        "projects",
        {
            "key": key,
            "name": clean_name,
            "description": (description or "").strip(),
            "visibility": visibility,
            "status": "active",
            "team_id": team_id,
            "created_by": me,
            "created_at": now,
        },
    )
    # The creator becomes the first lead of the new project.
    ctx.db.insert("project_memberships", {"project_key": key, "user_id": me, "role": "lead", "added_by": me, "added_at": now})
    c.record(ctx, key, "project_created", field="key", new=key)
    c.record(ctx, key, "member_added", field=me, new="lead")
    return {"project": _project_detail(ctx, key)}


def list_project_members(
    ctx: ToolContext, *, project_key: str, role: str | None = None, page: int | None = None, page_size: int | None = None
) -> dict:
    project = c.load_project(ctx, project_key)
    where = ["pm.project_key = :p"]
    params = {"p": project["key"]}
    if role:
        where.append("pm.role = :role")
        params["role"] = role
    result = ctx.paginate(
        c.MEMBER_SELECT + " WHERE " + " AND ".join(where), params, key="members", order_by="u.name ASC, pm.user_id ASC", page=page, page_size=page_size
    )
    result["members"] = [c.member_view(row) for row in result["members"]]
    return result


def _require_lead_eligible(user: dict, role: str) -> None:
    if role == "lead" and user["role"] not in c.LEAD_ELIGIBLE_ROLES:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user['id']}) has the organisation role {user['role']}; only users with the role project_lead or admin can lead a project.",
            {"user_id": user["id"], "user_role": user["role"], "reason": "not_eligible_for_lead"},
        )


def _lead_count(ctx: ToolContext, project_key: str) -> int:
    return int(ctx.db.scalar("SELECT COUNT(*) FROM project_memberships WHERE project_key = :p AND role = 'lead'", p=project_key) or 0)


def _membership(ctx: ToolContext, project_key: str, user: dict) -> dict:
    row = ctx.db.one("SELECT * FROM project_memberships WHERE project_key = :p AND user_id = :u", p=project_key, u=user["id"])
    if row is None:
        raise ToolError(
            ErrorCode.NOT_FOUND,
            f"{user['name']} ({user['id']}) is not a member of project {project_key}.",
            {"entity": "membership", "id": f"{project_key}/{user['id']}", "project_key": project_key, "user_id": user["id"]},
        )
    return row


def add_project_member(ctx: ToolContext, *, project_key: str, user_id: str, role: str = "member") -> dict:
    project = c.load_project(ctx, project_key, need="lead", for_write=True)
    key = project["key"]
    user = c.load_user(ctx, user_id)
    if not user["is_active"]:
        raise ToolError(
            ErrorCode.VALIDATION_ERROR,
            f"{user['name']} ({user_id}) is deactivated and cannot be added to a project.",
            {"user_id": user_id, "reason": "user_inactive"},
        )
    current = c.membership_role(ctx, key, user_id)
    if current is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"{user['name']} ({user_id}) already belongs to project {key} as {current}. Use set_project_member_role to change the role.",
            {"project_key": key, "user_id": user_id, "current_role": current, "reason": "already_member"},
        )
    _require_lead_eligible(user, role)
    ctx.db.insert(
        "project_memberships",
        {"project_key": key, "user_id": user_id, "role": role, "added_by": ctx.principal.user_id, "added_at": ctx.now_iso()},
    )
    c.record(ctx, key, "member_added", field=user_id, new=role)
    return {"member": c.member_row(ctx, key, user_id)}


def set_project_member_role(ctx: ToolContext, *, project_key: str, user_id: str, role: str) -> dict:
    project = c.load_project(ctx, project_key, need="lead", for_write=True)
    key = project["key"]
    user = c.load_user(ctx, user_id)
    previous = _membership(ctx, key, user)["role"]
    changed = previous != role
    if changed:
        _require_lead_eligible(user, role)
        if previous == "lead" and _lead_count(ctx, key) == 1:
            raise ToolError(
                ErrorCode.CONFLICT,
                f"{user['name']} is the only lead of project {key}; appoint another lead before changing this role.",
                {"project_key": key, "user_id": user_id, "reason": "last_lead"},
            )
        if role == "viewer":
            open_keys = c.open_issues_of(ctx, key, user_id)
            if open_keys:
                raise ToolError(
                    ErrorCode.CONFLICT,
                    f"{user['name']} still has {len(open_keys)} open issue(s) assigned in project {key}; viewers cannot hold assignments. Reassign them first.",
                    {"project_key": key, "user_id": user_id, "reason": "has_open_issues", "open_issue_keys": open_keys},
                )
        ctx.db.update("project_memberships", {"role": role}, {"project_key": key, "user_id": user_id})
        c.record(ctx, key, "member_role_changed", field=user_id, old=previous, new=role)
    return {"member": c.member_row(ctx, key, user_id), "previous_role": previous, "changed": changed}


def remove_project_member(ctx: ToolContext, *, project_key: str, user_id: str) -> dict:
    project = c.load_project(ctx, project_key, need="lead", for_write=True)
    key = project["key"]
    user = c.load_user(ctx, user_id)
    membership = _membership(ctx, key, user)
    if membership["role"] == "lead" and _lead_count(ctx, key) == 1:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"{user['name']} is the only lead of project {key}; appoint another lead before removing them.",
            {"project_key": key, "user_id": user_id, "reason": "last_lead"},
        )
    open_keys = c.open_issues_of(ctx, key, user_id)
    if open_keys:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"{user['name']} still has {len(open_keys)} open issue(s) assigned in project {key}: {', '.join(open_keys)}. Reassign or unassign them first.",
            {"project_key": key, "user_id": user_id, "reason": "has_open_issues", "open_issue_keys": open_keys},
        )
    ctx.db.delete("project_memberships", {"project_key": key, "user_id": user_id})
    c.record(ctx, key, "member_removed", field=user_id, old=membership["role"])
    return {"removed": {"project_key": key, "user_id": user_id, "name": user["name"], "role": membership["role"]}}
