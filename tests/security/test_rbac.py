"""Role-based access control is enforced by the API, not by the UI (spec §21).

``PERMISSIONS`` is the permission matrix: the minimum role for every operation the API exposes. The first test
fails when an operation is added without declaring it here, so nothing ships with an undecided permission.
Every operation is then called with each role below its minimum (must be refused) and with the minimum role
itself (must get past authorization).
"""

from __future__ import annotations

import pytest
from platform_fixtures import ACCOUNTS, EASY_TASK, sql_dump

ROLES = ("anonymous", "viewer", "researcher", "admin")

PERMISSIONS: dict[str, str] = {
    # --- public -----------------------------------------------------------------------------------------
    "GET /api/health": "anonymous",
    "GET /api/health/ready": "anonymous",
    "POST /api/auth/login": "anonymous",
    "POST /api/auth/logout": "anonymous",
    # --- any signed-in user (viewer and above): read everything, manage your own account ---------------
    "GET /api/auth/me": "viewer",
    "POST /api/auth/password": "viewer",
    "GET /api/auth/api-keys": "viewer",
    "POST /api/auth/api-keys": "viewer",
    "DELETE /api/auth/api-keys/{key_id}": "viewer",
    "GET /api/system/status": "viewer",
    "GET /api/system/storage": "viewer",
    "GET /api/settings": "viewer",
    "GET /api/dashboard": "viewer",
    "GET /api/analytics": "viewer",
    "GET /api/analytics/export": "viewer",
    "GET /api/exports/training": "viewer",
    "GET /api/exports/training/count": "viewer",
    "GET /api/gyms": "viewer",
    "GET /api/gyms/example-package": "viewer",
    "GET /api/gyms/{gym_id}": "viewer",
    "GET /api/gyms/{gym_id}/system-message": "viewer",
    "PUT /api/gyms/{gym_id}/system-message": "researcher",
    "GET /api/gyms/{gym_id}/tools": "viewer",
    "GET /api/gyms/{gym_id}/tools/{tool_name}/samples": "viewer",
    "GET /api/gyms/{gym_id}/database": "viewer",
    "GET /api/gyms/{gym_id}/database/tables/{table}": "viewer",
    "GET /api/gyms/{gym_id}/seeds": "viewer",
    "GET /api/gyms/{gym_id}/seeds/{seed_id}": "viewer",
    "GET /api/gyms/{gym_id}/context": "viewer",
    "GET /api/gyms/{gym_id}/context/users": "viewer",
    "POST /api/gyms/{gym_id}/context/preview": "viewer",
    "GET /api/gyms/{gym_id}/tool-tests": "viewer",
    "GET /api/gyms/{gym_id}/tool-tests/report": "viewer",
    "GET /api/gyms/{gym_id}/versions/{version}": "viewer",
    "GET /api/gyms/{gym_id}/versions/{version}/tools": "viewer",
    "GET /api/gyms/{gym_id}/versions/{version}/database": "viewer",
    "GET /api/tools": "viewer",
    "GET /api/databases": "viewer",
    "GET /api/databases/{database_id}": "viewer",
    "GET /api/databases/{database_id}/tables/{table}": "viewer",
    "GET /api/databases/{database_id}/compatibility": "viewer",
    "GET /api/snapshots": "viewer",
    "GET /api/snapshots/compare": "viewer",
    "GET /api/snapshots/{snapshot_id}": "viewer",
    "GET /api/snapshots/{snapshot_id}/tables/{table}": "viewer",
    "GET /api/models": "viewer",
    "GET /api/models/{model_id}": "viewer",
    "GET /api/templates": "viewer",
    "GET /api/tasks": "viewer",
    "GET /api/tasks/facets": "viewer",
    "GET /api/tasks/{task_id}": "viewer",
    "GET /api/tasks/{task_id}/export": "viewer",
    "GET /api/runs": "viewer",
    "GET /api/runs/compare": "viewer",
    "POST /api/runs/compare": "viewer",  # a read: POST only carries the list of run ids
    "GET /api/runs/{run_id}": "viewer",
    "GET /api/runs/{run_id}/events": "viewer",
    "GET /api/runs/{run_id}/stream": "viewer",
    "GET /api/runs/{run_id}/state": "viewer",
    "GET /api/runs/{run_id}/diff": "viewer",
    "GET /api/runs/{run_id}/export": "viewer",
    "GET /api/benchmarks": "viewer",
    "GET /api/batches": "viewer",
    "GET /api/projects": "viewer",
    "GET /api/projects/{project_id}": "viewer",
    "GET /api/projects/{project_id}/batches/{batch_id}": "viewer",
    "GET /api/batches/{batch_id}": "viewer",
    "GET /api/batches/{batch_id}/results": "viewer",
    "GET /api/batches/{batch_id}/stream": "viewer",
    "GET /api/batches/{batch_id}/export": "viewer",
    "GET /api/envs": "viewer",
    "GET /api/envs/{instance_id}": "viewer",
    "GET /api/envs/{instance_id}/trajectory": "viewer",
    "GET /api/envs/{instance_id}/tools/{tool_name}/samples": "viewer",
    "GET /api/envs/{instance_id}/state": "viewer",
    "GET /api/envs/{instance_id}/diff": "viewer",
    # --- researcher: build tasks, run models, work with databases, register gyms ------------------------
    "POST /api/gyms/{gym_id}/database/query": "researcher",
    "POST /api/gyms/{gym_id}/snapshots": "researcher",
    "POST /api/gyms/{gym_id}/seeds/check": "researcher",
    "POST /api/gyms/{gym_id}/seeds": "researcher",  # adding one; making it the gym's default needs an admin (tested below)
    "POST /api/gyms/{gym_id}/tool-tests": "researcher",
    "POST /api/gyms/upload": "researcher",
    "POST /api/gyms/{gym_id}/versions/{version}/database/check": "researcher",
    "PUT /api/gyms/{gym_id}/versions/{version}/database": "researcher",
    "POST /api/gyms/{gym_id}/versions/{version}/validate": "researcher",
    "POST /api/databases/upload": "researcher",
    "POST /api/databases/import": "researcher",
    "DELETE /api/databases/{database_id}": "researcher",
    "POST /api/databases/{database_id}/query": "researcher",
    "POST /api/databases/{database_id}/snapshot": "researcher",
    "POST /api/databases/{database_id}/test": "researcher",
    "DELETE /api/snapshots/{snapshot_id}": "researcher",
    "POST /api/snapshots/{snapshot_id}/query": "researcher",
    "POST /api/snapshots/{snapshot_id}/restore": "researcher",
    "POST /api/models": "researcher",
    "POST /api/models/test": "researcher",
    "GET /api/models/ollama/local": "researcher",  # makes an outbound request to the Ollama endpoint
    "PATCH /api/models/{model_id}": "researcher",
    "DELETE /api/models/{model_id}": "researcher",
    "POST /api/models/{model_id}/test": "researcher",
    "POST /api/templates": "researcher",
    "PUT /api/templates/{template_id}": "researcher",
    "DELETE /api/templates/{template_id}": "researcher",
    # chat sessions (a researcher changes only their own: see test_chat_api)
    "GET /api/chat/sessions": "viewer",
    "POST /api/chat/sessions": "researcher",
    "GET /api/chat/sessions/{session_id}": "viewer",
    "PATCH /api/chat/sessions/{session_id}": "researcher",
    "DELETE /api/chat/sessions/{session_id}": "researcher",
    "POST /api/chat/sessions/{session_id}/duplicate": "researcher",
    "POST /api/chat/sessions/{session_id}/messages": "researcher",
    "POST /api/chat/sessions/{session_id}/continue": "researcher",
    "POST /api/chat/sessions/{session_id}/stop": "researcher",
    "POST /api/chat/sessions/{session_id}/reset": "researcher",
    "GET /api/chat/sessions/{session_id}/events": "viewer",
    "GET /api/chat/sessions/{session_id}/stream": "viewer",
    "GET /api/chat/sessions/{session_id}/context": "viewer",
    "GET /api/chat/sessions/{session_id}/export": "viewer",
    "POST /api/tasks": "researcher",
    "POST /api/tasks/preview": "researcher",
    "POST /api/tasks/test-verifiers": "researcher",
    "POST /api/tasks/workbench": "researcher",
    "POST /api/tasks/workbench/verifiers": "researcher",
    "POST /api/tasks/workbench/suggestion": "researcher",
    "POST /api/tasks/workbench/check": "researcher",
    "PUT /api/tasks/{task_id}": "researcher",
    "DELETE /api/tasks/{task_id}": "researcher",
    "POST /api/tasks/{task_id}/duplicate": "researcher",
    "POST /api/tasks/{task_id}/validate": "researcher",
    "GET /api/tasks/{task_id}/reviews": "viewer",
    "POST /api/tasks/{task_id}/reviews": "researcher",
    "GET /api/reviews/{review_id}": "viewer",
    "POST /api/reviews/{review_id}/cancel": "researcher",
    "DELETE /api/reviews/{review_id}": "researcher",
    "POST /api/runs": "researcher",
    "POST /api/runs/{run_id}/control": "researcher",
    "POST /api/runs/{run_id}/rerun": "researcher",
    "POST /api/runs/{run_id}/query": "researcher",
    "POST /api/batches": "researcher",
    "POST /api/projects": "researcher",
    "GET /api/gyms/{gym_id}/handover": "researcher",
    "PATCH /api/projects/{project_id}": "researcher",
    "DELETE /api/projects/{project_id}": "researcher",
    "POST /api/projects/{project_id}/batches": "researcher",
    "PATCH /api/projects/{project_id}/batches/{batch_id}": "researcher",
    "DELETE /api/projects/{project_id}/batches/{batch_id}": "researcher",
    "POST /api/projects/{project_id}/batches/{batch_id}/tasks": "researcher",
    "POST /api/projects/{project_id}/batches/{batch_id}/tasks/remove": "researcher",
    "POST /api/batches/{batch_id}/cancel": "researcher",
    "POST /api/envs": "researcher",
    "DELETE /api/envs/{instance_id}": "researcher",
    "POST /api/envs/{instance_id}/reset": "researcher",
    "POST /api/envs/{instance_id}/step": "researcher",
    "POST /api/envs/{instance_id}/tools/{tool_name}": "researcher",
    "POST /api/envs/{instance_id}/close": "researcher",
    "POST /api/envs/{instance_id}/snapshot": "researcher",
    "POST /api/envs/{instance_id}/snapshots": "researcher",
    # --- admin: users, platform settings, audit log, gym lifecycle, external database connections -------
    "GET /api/users": "admin",
    "POST /api/users": "admin",
    "PATCH /api/users/{user_id}": "admin",
    "GET /api/audit": "admin",
    "PATCH /api/settings": "admin",
    "POST /api/system/cleanup": "admin",
    "POST /api/gyms/{gym_id}/database/reset": "admin",
    "POST /api/gyms/{gym_id}/seeds/reset": "admin",
    "POST /api/gyms/{gym_id}/seeds/{seed_id}/reset": "admin",
    "DELETE /api/gyms/{gym_id}/seeds/{seed_id}": "admin",
    "PUT /api/gyms/{gym_id}/default-seed": "admin",
    "PUT /api/gyms/{gym_id}/context/default": "admin",
    "POST /api/gyms/{gym_id}/versions/{version}/activate": "admin",
    "POST /api/gyms/{gym_id}/versions/{version}/archive": "admin",
    "DELETE /api/gyms/{gym_id}/versions/{version}": "admin",
    "POST /api/databases/connect": "admin",
}

#: Training data (SFT) has named permissions instead of a minimum role, because its two own roles do not fit on
#: the ladder: an annotator must reach less than a viewer (D-85). Operation → the permission it needs.
SFT_PERMISSIONS: dict[str, str] = {
    "GET /api/sft/projects": "sft.read",
    "POST /api/sft/projects": "sft.manage",
    "GET /api/sft/projects/{project_id}": "sft.read",
    "PATCH /api/sft/projects/{project_id}": "sft.manage",
    "POST /api/sft/projects/{project_id}/archive": "sft.manage",
    "DELETE /api/sft/projects/{project_id}": "sft.manage",
    "GET /api/sft/trajectories": "sft.read",
    "POST /api/sft/trajectories": "sft.write",
    "GET /api/sft/trajectories/{trajectory_id}": "sft.read",
    "PATCH /api/sft/trajectories/{trajectory_id}": "sft.write",
    "DELETE /api/sft/trajectories/{trajectory_id}": "sft.write",
    "PUT /api/sft/trajectories/{trajectory_id}/composer": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/turns": "sft.write",
    "PATCH /api/sft/trajectories/{trajectory_id}/turns/{turn_id}": "sft.write",
    "DELETE /api/sft/trajectories/{trajectory_id}/turns/{turn_id}": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/turns/{turn_id}/move": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/turns/{turn_id}/keep": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/acknowledge": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/replay": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/reveal": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/checks": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/submit": "sft.write",
    "POST /api/sft/trajectories/{trajectory_id}/withdraw": "sft.write",
    "GET /api/sft/trajectories/{trajectory_id}/versions": "sft.read",
    "GET /api/sft/trajectories/{trajectory_id}/export": "sft.read",
    "GET /api/sft/export-schema": "sft.read",
    "GET /api/sft/taxonomy": "sft.read",
    "PUT /api/sft/trajectories/{trajectory_id}/safety": "sft.write",
    "PUT /api/sft/trajectories/{trajectory_id}/turns/{turn_id}/tags": "sft.write",
    "GET /api/sft/trajectories/{trajectory_id}/safety/history": "sft.read",
    "POST /api/sft/trajectories/{trajectory_id}/twin": "sft.write",
    "GET /api/sft/projects/{project_id}/safety": "sft.read",
    "GET /api/sft/safety/gyms/{gym_id}": "sft.read",
    "POST /api/sft/safety/gyms/{gym_id}/seeds/{seed_id}": "sft.manage",
    "GET /api/sft/catalog/gyms": "sft.read",
    "GET /api/sft/catalog/gyms/{gym_id}": "sft.read",
    "GET /api/sft/catalog/tasks": "sft.read",
    "GET /api/sft/catalog/tasks/{task_id}": "sft.read",
    "GET /api/sft/review/queue": "sft.review",
    "GET /api/sft/review/models": "sft.review",
    "POST /api/sft/trajectories/{trajectory_id}/model-reviews": "sft.review",
    "GET /api/sft/trajectories/{trajectory_id}/model-reviews": "sft.read",
    "GET /api/sft/review/dashboard": "sft.data",
    "POST /api/sft/trajectories/{trajectory_id}/review/start": "sft.review",
    "POST /api/sft/trajectories/{trajectory_id}/review/release": "sft.review",
    "PUT /api/sft/trajectories/{trajectory_id}/review": "sft.review",
    "POST /api/sft/trajectories/{trajectory_id}/review/decision": "sft.review",
    "POST /api/sft/trajectories/{trajectory_id}/comments": "sft.review",
    "PATCH /api/sft/comments/{comment_id}": "sft.write",
    "DELETE /api/sft/comments/{comment_id}": "sft.review",
    # Datasets and coverage: read by everybody but annotators, made by those who manage projects.
    "GET /api/sft/datasets": "sft.data",
    "POST /api/sft/datasets/preview": "sft.data",
    "POST /api/sft/datasets": "sft.manage",
    "GET /api/sft/datasets/{dataset_id}": "sft.data",
    "PATCH /api/sft/datasets/{dataset_id}": "sft.manage",
    "DELETE /api/sft/datasets/{dataset_id}": "sft.manage",
    "POST /api/sft/datasets/{dataset_id}/versions": "sft.manage",
    "GET /api/sft/datasets/{dataset_id}/versions/{number}/items": "sft.data",
    "GET /api/sft/datasets/{dataset_id}/versions/{number}/manifest": "sft.data",
    "GET /api/sft/datasets/{dataset_id}/versions/{number}/export": "sft.data",
    "GET /api/sft/coverage": "sft.data",
    "POST /api/sft/trajectories/{trajectory_id}/drafts": "sft.write",
    "GET /api/sft/trajectories/{trajectory_id}/drafts": "sft.read",
    "GET /api/sft/drafts/{draft_id}": "sft.read",
    "POST /api/sft/drafts/{draft_id}/accept": "sft.write",
    "POST /api/sft/drafts/{draft_id}/reject": "sft.write",
}

#: Who holds which training-data permission. Written out here on purpose, not imported: this is the matrix the
#: API is tested against. A researcher holds ``sft.review`` at the door; inside, only for projects in solo mode.
SFT_ROLES = ("annotator", "reviewer", "viewer", "researcher", "admin")
SFT_GRANTS: dict[str, tuple[str, ...]] = {
    "sft.read": ("annotator", "reviewer", "viewer", "researcher", "admin"),
    "sft.write": ("annotator", "reviewer", "researcher", "admin"),
    "sft.review": ("reviewer", "researcher", "admin"),
    "sft.manage": ("researcher", "admin"),
    "sft.data": ("reviewer", "viewer", "researcher", "admin"),
}

#: What every signed-in account may do, whatever its role: its own account.
ACCOUNT_OPERATIONS = {
    "GET /api/auth/me",
    "POST /api/auth/password",
    "GET /api/auth/api-keys",
    "POST /api/auth/api-keys",
    "DELETE /api/auth/api-keys/{key_id}",
}

#: Identifiers that do not exist: an authorized call ends in 404/422, so nothing is changed by this test.
PLACEHOLDERS = {
    "gym_id": "no-such-gym",
    "version": "9.9.9",
    "table": "no_such_table",
    "seed_id": "no_such_seed",
    "database_id": "missing",
    "snapshot_id": "missing",
    "model_id": "missing",
    "template_id": "missing",
    "task_id": "missing",
    "session_id": "missing",
    "review_id": "missing",
    "project_id": "missing",
    "trajectory_id": "missing",
    "comment_id": "missing",
    "dataset_id": "missing",
    "draft_id": "missing",
    "number": "1",
    "turn_id": "missing",
    "run_id": "missing",
    "batch_id": "missing",
    "instance_id": "env_missing",
    "tool_name": "no_such_tool",
    "key_id": "missing",
    "user_id": "missing",
}


def _concrete(path: str) -> str:
    for name, value in PLACEHOLDERS.items():
        path = path.replace("{" + name + "}", value)
    assert "{" not in path, path
    return path


async def _call(client, operation: str):
    method, path = operation.split(" ", 1)
    kwargs = {"json": {}} if method in ("POST", "PUT", "PATCH") else {}
    return await client.request(method, _concrete(path), **kwargs)


def test_every_operation_has_a_declared_minimum_role(app):
    exposed = {
        f"{method.upper()} {path}"
        for path, item in app.openapi()["paths"].items()
        for method in item
        if method in ("get", "post", "put", "patch", "delete")
    }
    declared = set(PERMISSIONS) | set(SFT_PERMISSIONS)
    assert exposed - declared == set(), "operations without a declared permission"
    assert declared - exposed == set(), "permissions declared for operations that no longer exist"
    assert set(PERMISSIONS) & set(SFT_PERMISSIONS) == set()
    assert set(PERMISSIONS.values()) <= set(ROLES)
    assert set(SFT_PERMISSIONS.values()) <= set(SFT_GRANTS)
    assert all(path.split(" ", 1)[1].startswith("/api/sft/") for path in SFT_PERMISSIONS)


async def test_roles_below_the_minimum_are_refused(client_factory):
    clients = {"anonymous": await client_factory(None), "viewer": await client_factory("viewer"), "researcher": await client_factory("researcher")}
    wrong: list[str] = []
    for operation, minimum in PERMISSIONS.items():
        for role in ROLES[: ROLES.index(minimum)]:
            response = await _call(clients[role], operation)
            expected = 401 if role == "anonymous" else 403
            if response.status_code != expected:
                wrong.append(f"{role}: {operation} -> {response.status_code} (expected {expected})")
            elif role != "anonymous":
                error = response.json()["error"]
                if error["code"] != "FORBIDDEN" or error["details"]["required_role"] != minimum:
                    wrong.append(f"{role}: {operation} -> unexpected error body {error}")
    assert wrong == []


async def test_the_minimum_role_gets_past_authorization(client_factory):
    clients = {role: await client_factory(None if role == "anonymous" else role) for role in ROLES}
    wrong: list[str] = []
    for operation, minimum in PERMISSIONS.items():
        if operation == "POST /api/auth/logout":
            continue  # would end the session used by the remaining calls; covered by the auth tests
        response = await _call(clients[minimum], operation)
        if response.status_code in (401, 403) or response.status_code >= 500:
            wrong.append(f"{minimum}: {operation} -> {response.status_code} {response.text[:200]}")
    assert wrong == []


async def test_the_training_data_matrix_holds_for_every_role(client_factory):
    """Every SFT operation with every role: refused without the permission, past authorization with it."""
    anonymous = await client_factory(None)
    clients = {role: await client_factory(role) for role in SFT_ROLES}
    wrong: list[str] = []
    for operation, permission in SFT_PERMISSIONS.items():
        response = await _call(anonymous, operation)
        if response.status_code != 401:
            wrong.append(f"anonymous: {operation} -> {response.status_code} (expected 401)")
        for role in SFT_ROLES:
            response = await _call(clients[role], operation)
            if role in SFT_GRANTS[permission]:
                if response.status_code in (401, 403) or response.status_code >= 500:
                    wrong.append(f"{role}: {operation} -> {response.status_code} {response.text[:200]}")
            elif response.status_code != 403:
                wrong.append(f"{role}: {operation} -> {response.status_code} (expected 403)")
            else:
                error = response.json()["error"]
                if error["code"] != "FORBIDDEN" or error["details"]["required_permission"] != permission:
                    wrong.append(f"{role}: {operation} -> unexpected error body {error}")
    assert wrong == []


async def test_the_two_training_data_roles_beside_the_ladder(client_factory):
    """A reviewer reads like a viewer and changes nothing; an annotator reaches only their own account."""
    annotator, reviewer = await client_factory("annotator"), await client_factory("reviewer")
    wrong: list[str] = []
    for operation, minimum in PERMISSIONS.items():
        if minimum == "anonymous":
            continue
        answer = await _call(annotator, operation)
        if operation in ACCOUNT_OPERATIONS:
            if answer.status_code in (401, 403) or answer.status_code >= 500:
                wrong.append(f"annotator: {operation} -> {answer.status_code}")
        elif answer.status_code != 403:
            wrong.append(f"annotator: {operation} -> {answer.status_code} (expected 403)")
        answer = await _call(reviewer, operation)
        if minimum == "viewer":
            if answer.status_code in (401, 403) or answer.status_code >= 500:
                wrong.append(f"reviewer: {operation} -> {answer.status_code}")
        elif answer.status_code != 403:
            wrong.append(f"reviewer: {operation} -> {answer.status_code} (expected 403)")
    assert wrong == []
    mine = (await annotator.get("/api/auth/me")).json()
    assert mine["capabilities"] == [] and mine["permissions"] == ["sft.read", "sft.write"]
    theirs = (await reviewer.get("/api/auth/me")).json()
    assert theirs["capabilities"] == ["read"] and theirs["permissions"] == ["sft.data", "sft.read", "sft.review", "sft.write"]
    # The databases are what an annotator must not reach: not the gym's pages, not the seed data, not the tasks.
    for path in ("/api/gyms/helpdesk/database/tables/tickets", "/api/gyms/helpdesk/seeds", "/api/tasks", f"/api/tasks/{EASY_TASK}", "/envs"):
        assert (await annotator.get(path)).status_code == 403, path


async def test_the_contract_paths_at_the_root_are_protected_too(anon, viewer):
    for method, path in (("POST", "/envs"), ("POST", "/envs/env_missing/reset"), ("POST", "/envs/env_missing/step"), ("POST", "/envs/env_missing/close")):
        assert (await anon.request(method, path, json={})).status_code == 401
        assert (await viewer.request(method, path, json={})).status_code == 403
    assert (await anon.get("/envs")).status_code == 401
    assert (await viewer.get("/envs")).status_code == 200


async def test_viewers_can_read_but_change_nothing(viewer, platform, scripted_model_id):
    assert (await viewer.get("/api/tasks")).json()["total"] == 10
    assert (await viewer.get("/api/gyms/helpdesk/database/tables/tickets")).status_code == 200
    me = (await viewer.get("/api/auth/me")).json()
    assert me["user"]["role"] == "viewer" and me["capabilities"] == ["read"]

    refused = await viewer.post("/api/runs", json={"task_id": EASY_TASK, "model_id": scripted_model_id})
    assert refused.status_code == 403
    assert (await viewer.post("/api/gyms/helpdesk/database/query", json={"sql": "select 1"})).status_code == 403
    assert (await viewer.get("/api/runs")).json()["total"] == 0  # nothing was created


async def test_seed_databases_follow_the_same_ladder(viewer, researcher, admin, platform):
    """Everyone may look, researchers may add and test, only administrators reset, delete or change the default."""
    listing = await viewer.get("/api/gyms/helpdesk/seeds")
    assert listing.status_code == 200 and [seed["id"] for seed in listing.json()["items"]] == ["default"]
    assert (await viewer.get("/api/gyms/helpdesk/seeds/default")).status_code == 200
    assert (await viewer.get("/api/gyms/helpdesk/tool-tests")).status_code == 200

    # A real seed for the gym: its own default data, exported as INSERT statements.
    dump = sql_dump(platform.envs.template_path(platform.registry.get("helpdesk")))
    upload = {"file": ("copy.sql", dump.encode("utf-8"), "text/plain")}

    assert (await viewer.post("/api/gyms/helpdesk/seeds/check", files=upload)).status_code == 403
    assert (await viewer.post("/api/gyms/helpdesk/seeds", files=upload, data={"seed_id": "copy"})).status_code == 403
    assert (await viewer.post("/api/gyms/helpdesk/tool-tests", json={"tools": ["list_groups"]})).status_code == 403

    assert (await researcher.post("/api/gyms/helpdesk/seeds/check", files=upload)).json()["compatible"] is True
    # A researcher cannot smuggle "make it the default" in with an upload.
    smuggled = await researcher.post("/api/gyms/helpdesk/seeds", files=upload, data={"seed_id": "copy", "make_default": "true"})
    assert smuggled.status_code == 403 and smuggled.json()["error"]["details"]["required_role"] == "admin"
    assert [seed["id"] for seed in (await viewer.get("/api/gyms/helpdesk/seeds")).json()["items"]] == ["default"]  # and nothing was stored

    added = await researcher.post("/api/gyms/helpdesk/seeds", files=upload, data={"seed_id": "copy"})
    assert added.status_code == 201, added.text
    tested = await researcher.post("/api/gyms/helpdesk/tool-tests", json={"seed_id": "copy", "tools": ["list_groups"]})
    assert tested.status_code == 200 and tested.json()["ok"] is True

    for refused in (
        await researcher.put("/api/gyms/helpdesk/default-seed", json={"seed_id": "copy"}),
        await researcher.post("/api/gyms/helpdesk/seeds/copy/reset"),
        await researcher.post("/api/gyms/helpdesk/seeds/reset"),
        await researcher.post("/api/gyms/helpdesk/database/reset"),
        await researcher.delete("/api/gyms/helpdesk/seeds/copy"),
    ):
        assert refused.status_code == 403 and refused.json()["error"]["details"]["required_role"] == "admin"
    assert (await viewer.get("/api/gyms/helpdesk/seeds")).json()["default_seed_id"] == "default"

    assert (await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": "copy"})).status_code == 200
    assert (await admin.post("/api/gyms/helpdesk/seeds/copy/reset")).status_code == 200
    assert (await admin.put("/api/gyms/helpdesk/default-seed", json={"seed_id": None})).status_code == 200
    assert (await admin.delete("/api/gyms/helpdesk/seeds/copy")).status_code == 200


async def test_api_keys_carry_the_role_of_their_owner(viewer, anon, scripted_model_id):
    secret = (await viewer.post("/api/auth/api-keys", json={"name": "ci"})).json()["secret"]
    by_bearer = {"Authorization": f"Bearer {secret}"}
    assert (await anon.get("/api/tasks", headers={"X-API-Key": secret})).status_code == 200
    assert (await anon.get("/api/auth/me", headers=by_bearer)).json()["auth_method"] == "api_key"
    assert (await anon.post("/api/runs", json={"task_id": EASY_TASK, "model_id": scripted_model_id}, headers=by_bearer)).status_code == 403
    assert (await anon.get("/api/users", headers=by_bearer)).status_code == 403


async def test_role_changes_and_deactivation_apply_to_existing_sessions(admin, researcher):
    accounts = {user["email"]: user for user in (await admin.get("/api/users")).json()["items"]}
    target = accounts[ACCOUNTS["researcher"][0]]
    assert (await researcher.post(f"/api/tasks/{EASY_TASK}/duplicate")).status_code == 201

    assert (await admin.patch(f"/api/users/{target['id']}", json={"role": "viewer"})).status_code == 200
    assert (await researcher.post(f"/api/tasks/{EASY_TASK}/duplicate")).status_code == 403
    assert (await researcher.get("/api/tasks")).status_code == 200

    assert (await admin.patch(f"/api/users/{target['id']}", json={"is_active": False})).status_code == 200
    assert (await researcher.get("/api/tasks")).status_code == 401


async def test_the_last_administrator_cannot_be_removed(admin):
    accounts = {user["email"]: user for user in (await admin.get("/api/users")).json()["items"]}
    me = accounts[ACCOUNTS["admin"][0]]
    assert (await admin.patch(f"/api/users/{me['id']}", json={"role": "researcher"})).status_code == 409
    assert (await admin.patch(f"/api/users/{me['id']}", json={"is_active": False})).status_code == 409
    assert (await admin.get("/api/users")).status_code == 200


@pytest.mark.parametrize("role", ["superuser", "root", "", "ADMIN "])
async def test_unknown_roles_cannot_be_assigned(admin, role):
    created = await admin.post("/api/users", json={"email": "new.person@example.test", "password": "a-long-enough-password-1", "name": "New", "role": role})
    assert created.status_code == 422


async def test_models_can_only_be_changed_by_their_creator_or_an_admin(admin, researcher, client_factory):
    created = await admin.post("/api/users", json={"email": "second.researcher@example.test", "password": "second-researcher-password-1", "name": "Second", "role": "researcher"})
    assert created.status_code == 201, created.text
    other = await client_factory(None)
    signed_in = await other.post("/api/auth/login", json={"email": "second.researcher@example.test", "password": "second-researcher-password-1"})
    assert signed_in.status_code == 200

    model = (await researcher.post("/api/models", json={"display_name": "Local model", "provider": "ollama", "model_identifier": "llama3.2"})).json()
    assert (await other.get(f"/api/models/{model['id']}")).status_code == 200  # everyone may use it
    assert (await other.patch(f"/api/models/{model['id']}", json={"display_name": "Hijacked"})).status_code == 403
    assert (await other.delete(f"/api/models/{model['id']}")).status_code == 403
    assert (await researcher.patch(f"/api/models/{model['id']}", json={"display_name": "Renamed"})).status_code == 200
    assert (await admin.patch(f"/api/models/{model['id']}", json={"enabled": False})).status_code == 200
    assert (await admin.delete(f"/api/models/{model['id']}")).status_code == 200
