"""Client projects through the API: a project for a client, its batches, and the tasks a batch holds (D-110)."""

from __future__ import annotations

from typing import Any

import httpx
from platform_fixtures import EASY_TASK, MEDIUM_TASK


def _code(response: httpx.Response) -> str | None:
    return ((response.json().get("error") or {}).get("details") or {}).get("code")


async def _trajectory(client: httpx.AsyncClient, title: str) -> str:
    project = await client.post("/api/sft/projects", json={"name": f"Writing for {title}", "duplicate_threshold": 1.0})
    assert project.status_code == 201, project.text
    body = {"project_id": project.json()["id"], "title": title, "settings": {"gym": {"id": "helpdesk"}}, "first_message": "Please look at ticket T-1042."}
    made = await client.post("/api/sft/trajectories", json=body)
    assert made.status_code == 201, made.text
    return made.json()["id"]


async def test_a_project_for_a_client_holds_batches_and_a_batch_holds_tasks(researcher: httpx.AsyncClient, viewer: httpx.AsyncClient, annotator: httpx.AsyncClient):
    assert (await viewer.get("/api/projects")).json()["items"] == []
    # Who may do what: a viewer reads, a researcher writes, an annotator sees nothing of it.
    assert (await viewer.post("/api/projects", json={"name": "Not mine to make"})).status_code == 403
    assert (await annotator.get("/api/projects")).status_code == 403
    assert (await researcher.post("/api/projects", json={"client": "Nobody"})).status_code == 422

    made = await researcher.post("/api/projects", json={"name": "Support agents", "client": "Meridian Labs", "description": "Two deliveries."})
    assert made.status_code == 201, made.text
    project: dict[str, Any] = made.json()
    url = f"/api/projects/{project['id']}"
    assert project["client"] == "Meridian Labs" and project["batches"] == [] and project["created_by"] == "Researcher"

    # A batch is of one kind and keeps it.
    assert (await researcher.post(f"{url}/batches", json={"name": "No kind"})).status_code == 422
    assert (await researcher.post(f"{url}/batches", json={"name": "Odd", "kind": "other"})).status_code == 422
    evals = (await researcher.post(f"{url}/batches", json={"name": "Evals 1", "kind": "evals", "description": "First delivery."})).json()
    sft = (await researcher.post(f"{url}/batches", json={"name": "SFT 1", "kind": "sft"})).json()
    assert evals["kind"] == "evals" and evals["tasks"] == [] and evals["project"]["client"] == "Meridian Labs" and sft["kind"] == "sft"
    again = await researcher.post(f"{url}/batches", json={"name": "evals 1", "kind": "sft"})
    assert again.status_code == 409 and _code(again) == "NAME_TAKEN"
    fixed = await researcher.patch(f"{url}/batches/{evals['id']}", json={"kind": "sft"})
    assert fixed.status_code == 409 and _code(fixed) == "KIND_FIXED"
    renamed = await researcher.patch(f"{url}/batches/{evals['id']}", json={"name": "Evals, first delivery"})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Evals, first delivery" and renamed.json()["description"] == "First delivery."

    # An evals batch holds tasks of the platform, each shown as it is now.
    tasks_url = f"{url}/batches/{evals['id']}/tasks"
    added = await researcher.post(tasks_url, json={"ids": [EASY_TASK, MEDIUM_TASK, EASY_TASK]})
    assert added.status_code == 200 and (added.json()["added"], added.json()["already_there"]) == (2, 0)
    assert (await researcher.post(tasks_url, json={"ids": [EASY_TASK]})).json()["already_there"] == 1
    held = (await viewer.get(f"{url}/batches/{evals['id']}")).json()
    assert [task["ref_id"] for task in held["tasks"]] == [EASY_TASK, MEDIUM_TASK] and held["items"] == 2
    assert all(task["exists"] and task["gym_id"] == "helpdesk" and task["name"] and task["validation_status"] for task in held["tasks"])
    trajectory_id = await _trajectory(researcher, "Look at a ticket")
    wrong = await researcher.post(tasks_url, json={"ids": [trajectory_id]})
    assert wrong.status_code == 422 and _code(wrong) == "UNKNOWN_TASKS" and wrong.json()["error"]["details"]["unknown"] == [trajectory_id]
    assert (await viewer.post(tasks_url, json={"ids": [EASY_TASK]})).status_code == 403

    # An SFT batch holds trajectories, and no platform task.
    sft_url = f"{url}/batches/{sft['id']}/tasks"
    assert (await researcher.post(sft_url, json={"ids": [EASY_TASK]})).status_code == 422
    assert (await researcher.post(sft_url, json={"ids": [trajectory_id]})).json()["added"] == 1
    held = (await viewer.get(f"{url}/batches/{sft['id']}")).json()
    assert [(task["ref_id"], task["name"], task["state"], task["author"]) for task in held["tasks"]] == [(trajectory_id, "Look at a ticket", "draft", "Researcher")]

    # The same task may be in a batch of another project.
    other = (await researcher.post("/api/projects", json={"name": "Second client"})).json()
    second = (await researcher.post(f"/api/projects/{other['id']}/batches", json={"name": "Evals 1", "kind": "evals"})).json()
    assert (await researcher.post(f"/api/projects/{other['id']}/batches/{second['id']}/tasks", json={"ids": [EASY_TASK]})).json()["added"] == 1
    assert (await viewer.get(f"/api/projects/{other['id']}/batches/{evals['id']}")).status_code == 404  # a batch is reached through its own project

    # The project counts what it holds.
    listed = {item["id"]: item for item in (await viewer.get("/api/projects")).json()["items"]}
    assert (listed[project["id"]]["batch_count"], listed[project["id"]]["task_count"], listed[project["id"]]["kinds"]) == (2, 3, {"evals": 1, "sft": 1})
    assert [item["name"] for item in (await viewer.get("/api/projects", params={"q": "meridian"})).json()["items"]] == ["Support agents"]

    # A trajectory that is deleted leaves a gap that says so; taking a task out leaves the task.
    assert (await researcher.delete(f"/api/sft/trajectories/{trajectory_id}")).status_code == 204
    gap = (await viewer.get(f"{url}/batches/{sft['id']}")).json()["tasks"]
    assert [(task["ref_id"], task["exists"]) for task in gap] == [(trajectory_id, False)]
    removed = await researcher.post(f"{tasks_url}/remove", json={"ids": [MEDIUM_TASK]})
    assert removed.json()["removed"] == 1 and [task["ref_id"] for task in removed.json()["batch"]["tasks"]] == [EASY_TASK]
    assert (await viewer.get(f"/api/tasks/{MEDIUM_TASK}")).status_code == 200

    # Changing and deleting: the batches go with the project, the tasks stay.
    changed = await researcher.patch(url, json={"client": "Meridian Labs Ltd"})
    assert changed.status_code == 200 and changed.json()["client"] == "Meridian Labs Ltd" and changed.json()["name"] == "Support agents"
    assert (await researcher.delete(f"{url}/batches/{sft['id']}")).status_code == 204
    assert [batch["name"] for batch in (await viewer.get(url)).json()["batches"]] == ["Evals, first delivery"]
    assert (await researcher.delete(url)).status_code == 204
    assert (await viewer.get(url)).status_code == 404 and (await viewer.get(f"/api/tasks/{EASY_TASK}")).status_code == 200
    assert [item["name"] for item in (await viewer.get("/api/projects")).json()["items"]] == ["Second client"]
