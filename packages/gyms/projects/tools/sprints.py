"""Sprint tools."""

from __future__ import annotations

from datetime import date

from rlgym_sdk import ErrorCode, ToolContext, ToolError

from . import _common as c

_NEXT_STATE = {"planned": ["active"], "active": ["closed"], "closed": []}


def list_sprints(
    ctx: ToolContext, *, project_key: str, state: str | None = None, page: int | None = None, page_size: int | None = None
) -> dict:
    project = c.load_project(ctx, project_key)
    where = ["s.project_key = :p"]
    params = {"p": project["key"]}
    if state:
        where.append("s.state = :state")
        params["state"] = state
    result = ctx.paginate(
        c.SPRINT_SELECT + " WHERE " + " AND ".join(where), params, key="sprints", order_by="s.start_date ASC, s.id ASC", page=page, page_size=page_size
    )
    result["sprints"] = [{field: row[field] for field in c.SPRINT_FIELDS} for row in result["sprints"]]
    return result


def get_sprint(ctx: ToolContext, *, sprint_id: str) -> dict:
    sprint, _project = c.load_sprint(ctx, sprint_id)
    counts = {status: 0 for status in (*c.OPEN_STATUSES, "done")}
    for row in ctx.db.query("SELECT status, COUNT(*) AS n FROM issues WHERE sprint_id = :id GROUP BY status", id=sprint["id"]):
        counts[row["status"]] = int(row["n"])
    days_remaining = None
    if sprint["state"] == "active":
        days_remaining = (date.fromisoformat(sprint["end_date"]) - ctx.now().date()).days
    return {
        "sprint": c.sprint_view(ctx, sprint["id"]),
        "issue_counts": {**counts, "total": sum(counts.values())},
        "days_remaining": days_remaining,
    }


def _wrong_state(sprint: dict, requested: str) -> ToolError:
    current = sprint["state"]
    hints = {
        ("active", "active"): "it is already active",
        ("closed", "active"): "a closed sprint cannot be started again",
        ("planned", "closed"): "it has not been started yet",
        ("closed", "closed"): "it is already closed",
    }
    return ToolError(
        ErrorCode.INVALID_TRANSITION,
        f"Sprint {sprint['id']} ({sprint['name']}) is {current} and cannot become {requested}: {hints[(current, requested)]}. "
        "Sprints move planned → active → closed.",
        {"sprint_id": sprint["id"], "current_state": current, "requested_state": requested, "allowed": _NEXT_STATE[current]},
    )


def start_sprint(ctx: ToolContext, *, sprint_id: str) -> dict:
    sprint, project = c.load_sprint(ctx, sprint_id, need="lead", for_write=True)
    if sprint["state"] != "planned":
        raise _wrong_state(sprint, "active")
    running = ctx.db.one("SELECT id, name FROM sprints WHERE project_key = :p AND state = 'active'", p=project["key"])
    if running is not None:
        raise ToolError(
            ErrorCode.CONFLICT,
            f"Project {project['key']} already has an active sprint: {running['id']} ({running['name']}). "
            "Only one sprint per project can be active; complete it first.",
            {"project_key": project["key"], "reason": "active_sprint_exists", "active_sprint_id": running["id"], "active_sprint_name": running["name"]},
        )
    ctx.db.update("sprints", {"state": "active", "started_at": ctx.now_iso()}, {"id": sprint["id"]})
    c.record(ctx, project["key"], "sprint_started", field=sprint["id"], old="planned", new="active")
    return {"sprint": c.sprint_view(ctx, sprint["id"])}


def complete_sprint(ctx: ToolContext, *, sprint_id: str, move_open_issues_to: str | None = None) -> dict:
    sprint, project = c.load_sprint(ctx, sprint_id, need="lead", for_write=True)
    if sprint["state"] != "active":
        raise _wrong_state(sprint, "closed")
    open_keys = [
        row["key"] for row in ctx.db.query("SELECT key FROM issues WHERE sprint_id = :id AND status <> 'done' ORDER BY number", id=sprint["id"])
    ]
    target: str | None = None
    if open_keys:
        if move_open_issues_to is None:
            raise ToolError(
                ErrorCode.VALIDATION_ERROR,
                f"Sprint {sprint['id']} still contains {len(open_keys)} unfinished issue(s). Set move_open_issues_to to 'backlog' or to the id "
                "of a planned sprint of the same project; a closed sprint may only contain done issues.",
                {"sprint_id": sprint["id"], "reason": "open_issues", "open_issue_keys": open_keys},
            )
        if move_open_issues_to != "backlog":
            destination = ctx.db.get("sprints", move_open_issues_to)
            if destination is None:
                raise ToolError(
                    ErrorCode.NOT_FOUND, f"Sprint {move_open_issues_to!r} was not found.", {"entity": "sprint", "id": move_open_issues_to}
                )
            if destination["project_key"] != project["key"]:
                raise ToolError(
                    ErrorCode.VALIDATION_ERROR,
                    f"Sprint {destination['id']} belongs to another project; unfinished issues can only move to a sprint of project {project['key']}.",
                    {"sprint_id": destination["id"], "project_key": project["key"], "reason": "sprint_project_mismatch"},
                )
            if destination["state"] != "planned":
                raise ToolError(
                    ErrorCode.CONFLICT,
                    f"Sprint {destination['id']} ({destination['name']}) is {destination['state']}; unfinished issues can only move to a planned sprint or the backlog.",
                    {"sprint_id": destination["id"], "reason": "destination_not_planned", "state": destination["state"]},
                )
            target = destination["id"]
        for key in open_keys:
            c.touch(ctx, key, sprint_id=target)
            c.record(ctx, project["key"], "updated", issue_key=key, field="sprint_id", old=sprint["id"], new=target)
    ctx.db.update("sprints", {"state": "closed", "completed_at": ctx.now_iso()}, {"id": sprint["id"]})
    c.record(ctx, project["key"], "sprint_completed", field=sprint["id"], old="active", new="closed")
    return {
        "sprint": c.sprint_view(ctx, sprint["id"]),
        "moved_issue_keys": open_keys,
        "moved_to": None if not open_keys else (target or "backlog"),
    }
