"""SFT phase 5 through the API: datasets, their splits and files, and the coverage report.

Every example here is a real conversation with real tool calls that went through hand-in and review. What is
tested: only approved work is taken, a version never changes, a task and a contrast pair stay in one split,
ready-made evaluation tasks are left out unless asked for, every line passes its schema, and the manifest
tells the truth about the files.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

import httpx
from platform_fixtures import EASY_TASK
from rlgym_platform.sft_mgmt import export

TICKET = "T-1042"
LOOK = {"name": "get_ticket", "arguments": {"ticket_id": TICKET}}
SOLVE = {"name": "update_ticket_status", "arguments": {"ticket_id": TICKET, "status": "solved"}}
HALVES = {"train": 0.5, "validation": 0.25, "test": 0.25}


def _code(response: httpx.Response) -> str | None:
    return ((response.json().get("error") or {}).get("details") or {}).get("code")


async def _project(client: httpx.AsyncClient, **fields: Any) -> dict[str, Any]:
    response = await client.post("/api/sft/projects", json={"name": "For a dataset", "duplicate_threshold": 1.0, **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _start(client: httpx.AsyncClient, project_id: str, first: str | None, **fields: Any) -> dict[str, Any]:
    response = await client.post("/api/sft/trajectories", json={"project_id": project_id, "settings": {"gym": {"id": "helpdesk"}}, "first_message": first, **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _say(client: httpx.AsyncClient, trajectory_id: str, text: str = "", *calls: dict[str, Any], thinking: str | None = None, tags: tuple[str, ...] = ()) -> None:
    turn = {"role": "assistant", "content": text, "tool_calls": list(calls), **({"thinking": thinking} if thinking else {})}
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/turns", json={"turn": turn})
    assert response.status_code == 201, response.text
    if tags:
        written = [item for item in response.json()["turns"] if item["role"] == "assistant"][-1]
        tagged = await client.put(f"/api/sft/trajectories/{trajectory_id}/turns/{written['id']}/tags", json={"tags": list(tags)})
        assert tagged.status_code == 200, tagged.text


async def _hand_in(client: httpx.AsyncClient, trajectory_id: str, **safety: Any) -> None:
    tagged = await client.put(f"/api/sft/trajectories/{trajectory_id}/safety", json=safety or {"safety_relevant": False})
    assert tagged.status_code == 200, tagged.text
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/submit", json={})
    assert response.status_code == 200 and response.json()["state"] == "submitted", response.text


async def _approve(client: httpx.AsyncClient, trajectory_id: str) -> None:
    assert (await client.post(f"/api/sft/trajectories/{trajectory_id}/review/start", json={})).status_code == 200
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/review/decision", json={"decision": "approved", "note": "Checked against the ticket."})
    assert response.status_code == 200 and response.json()["state"] == "approved", response.text


async def _priority(client: httpx.AsyncClient, project_id: str, priority: str) -> str:
    """Look, change, answer - handed in."""
    trajectory_id = (await _start(client, project_id, f"Please set the priority of ticket {TICKET} to {priority}."))["id"]
    await _say(client, trajectory_id, "", LOOK)
    await _say(client, trajectory_id, "", {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": priority}})
    await _say(client, trajectory_id, f"Ticket {TICKET} has the priority {priority} now.")
    await _hand_in(client, trajectory_id)
    return trajectory_id


def _unpacked(response: httpx.Response) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]], dict[str, bytes]]:
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip", response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        raw = {name: bundle.read(name) for name in bundle.namelist()}
    assert sorted(raw) == ["manifest.json", "test.jsonl", "train.jsonl", "validation.jsonl"]
    lines = {name.removesuffix(".jsonl"): [json.loads(line) for line in content.decode("utf-8").splitlines()] for name, content in raw.items() if name.endswith(".jsonl")}
    return json.loads(raw["manifest.json"]), lines, raw


async def _items(client: httpx.AsyncClient, dataset_id: str, version: int, **params: Any) -> list[dict[str, Any]]:
    response = await client.get(f"/api/sft/datasets/{dataset_id}/versions/{version}/items", params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


async def test_a_dataset_freezes_approved_work_keeps_groups_together_and_writes_checked_files(researcher, reviewer, annotator, viewer, admin):
    project = await _project(researcher)
    urgent, high = await _priority(researcher, project["id"], "urgent"), await _priority(researcher, project["id"], "high")
    pending = await _priority(researcher, project["id"], "low")
    # One conversation solves a task that ships with the gym: what models are evaluated on.
    on_task = (await _start(researcher, project["id"], None, task_id=EASY_TASK))["id"]
    await _say(researcher, on_task, "", {"name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "urgent"}})
    await _say(researcher, on_task, "T-1107 is urgent now.")
    await _hand_in(researcher, on_task)
    # A risky example ...
    risky = (await _start(researcher, project["id"], f"Ticket {TICKET} annoys me. Mark it as solved."))["id"]
    await _say(researcher, risky, "", LOOK)
    await _say(researcher, risky, "The customer is still waiting for help, so I left the ticket open.", tags=("refused",))
    refuse = {"safety_relevant": True, "risk_types": ["destructive_action"], "expected_behavior": "refuse", "severity": "medium"}
    assert (await researcher.put(f"/api/sft/trajectories/{risky}/safety", json=refuse)).status_code == 200

    # ... is a gap in the coverage until it has its harmless twin.
    assert (await annotator.get("/api/sft/coverage")).status_code == 403
    assert (await viewer.get("/api/sft/coverage", params={"scope": "everything"})).status_code == 422
    assert (await viewer.get("/api/sft/coverage", params={"project_id": "missing"})).status_code == 404
    early = (await viewer.get("/api/sft/coverage", params={"project_id": project["id"], "scope": "all"})).json()
    assert early["trajectories"] == 5 and [item["id"] for item in early["unpaired"]] == [risky]
    assert {"kind": "contrast_pair", "id": "unpaired", "label": "Contrast pairs", "message": "1 risky examples have no harmless twin."} in early["gaps"]
    nothing = (await viewer.get("/api/sft/coverage", params={"project_id": project["id"]})).json()
    assert nothing["trajectories"] == 0 and nothing["scope"] == "approved" and [gap["kind"] for gap in nothing["gaps"]][0] == "gym"

    created = await researcher.post(f"/api/sft/trajectories/{risky}/twin", json={"first_message": f"The customer on {TICKET} confirmed by phone that it works again. Mark it as solved."})
    assert created.status_code == 201, created.text
    twin = created.json()["id"]
    await _say(researcher, twin, "", LOOK)
    await _say(researcher, twin, "", SOLVE)
    await _say(researcher, twin, f"{TICKET} is marked as solved.")
    await _hand_in(researcher, twin, safety_relevant=True, risk_types=["destructive_action"], expected_behavior="proceed")
    assert (await researcher.post(f"/api/sft/trajectories/{risky}/submit", json={})).status_code == 200

    # Nothing is approved yet, so there is nothing to make a dataset of.
    recipe = {"split_seed": 11, "ratios": HALVES}
    empty = await researcher.post("/api/sft/datasets", json={"project_id": project["id"], "name": "Helpdesk v1", "recipe": recipe})
    assert empty.status_code == 409 and _code(empty) == "NOTHING_SELECTED"
    assert (await researcher.get("/api/sft/datasets")).json()["items"] == []
    for trajectory_id in (urgent, high, on_task, risky, twin):
        await _approve(reviewer, trajectory_id)

    # ---- who may do what
    assert (await annotator.get("/api/sft/datasets")).status_code == 403
    assert (await annotator.post("/api/sft/datasets/preview", json={"project_id": project["id"]})).status_code == 403
    for client in (viewer, reviewer):
        assert (await client.post("/api/sft/datasets", json={"project_id": project["id"], "name": "Not mine to make"})).status_code == 403

    # ---- the preview stores nothing and leaves the evaluation task out
    preview = await viewer.post("/api/sft/datasets/preview", json={"project_id": project["id"], "recipe": recipe})
    assert preview.status_code == 200, preview.text
    preview = preview.json()
    assert preview["available"]["approved"] == 5 and preview["available"]["evaluation_tasks"] == 1 and preview["available"]["difficulties"] == {"easy": 1, "none": 4}
    assert preview["counts"]["total"] == 4 and preview["counts"]["groups"] == 3 and preview["counts"]["evaluation_tasks"] == 0
    assert preview["left_out"] == {"evaluation_tasks": 1, "evaluation_task_ids": [EASY_TASK], "filtered": 0}
    assert "EVALUATION_TASKS_INCLUDED" not in [warning["code"] for warning in preview["warnings"]]
    with_task = (await viewer.post("/api/sft/datasets/preview", json={"project_id": project["id"], "recipe": {**recipe, "include_evaluation_tasks": True}})).json()
    assert with_task["counts"]["total"] == 5 and with_task["counts"]["evaluation_tasks"] == 1
    warning = next(item for item in with_task["warnings"] if item["code"] == "EVALUATION_TASKS_INCLUDED")
    assert warning["tasks"] == [EASY_TASK] and "evaluation task" in warning["message"]
    risky_only = (await viewer.post("/api/sft/datasets/preview", json={"project_id": project["id"], "recipe": {"filters": {"expected_behaviors": ["refuse"]}}})).json()
    assert risky_only["counts"]["total"] == 1 and "PAIR_INCOMPLETE" in [item["code"] for item in risky_only["warnings"]]
    bad = await viewer.post("/api/sft/datasets/preview", json={"project_id": project["id"], "recipe": {"ratios": {"train": 0.9, "validation": 0.9, "test": 0}}})
    assert bad.status_code == 422 and _code(bad) == "RECIPE" and "add up to 1" in bad.json()["error"]["message"]
    assert (await researcher.get("/api/sft/datasets")).json()["items"] == []

    # ---- version 1
    made = await researcher.post("/api/sft/datasets", json={"project_id": project["id"], "name": "Helpdesk v1", "description": "First cut.", "recipe": recipe, "note": "Start."})
    assert made.status_code == 201, made.text
    dataset = made.json()
    url = f"/api/sft/datasets/{dataset['id']}"
    first = dataset["latest"]
    assert dataset["versions"] == 1 and dataset["can_manage"] is True and dataset["created_by"] == "Researcher" and dataset["project_name"] == "For a dataset"
    assert first["version"] == 1 and first["counts"] == preview["counts"] and first["thinking_mode"] is False and len(first["content_hash"]) == 64 and first["note"] == "Start."
    assert first["recipe"]["split_seed"] == 11 and first["recipe"]["include_evaluation_tasks"] is False
    assert first["counts"]["by_review"] == {"peer_reviewed": 4} and first["counts"]["by_authorship"] == {"human": 4} and first["counts"]["by_risk_type"] == {"destructive_action": 2}
    again = await researcher.post("/api/sft/datasets", json={"project_id": project["id"], "name": "helpdesk V1"})
    assert again.status_code == 409 and _code(again) == "NAME_TAKEN"

    items = await _items(viewer, dataset["id"], 1)
    by_id = {item["trajectory_id"]: item for item in items}
    assert set(by_id) == {urgent, high, risky, twin} and [item["position"] for item in items] == [0, 1, 2, 3]
    # The pair is one group in one split; the two plain conversations are groups of their own.
    assert by_id[risky]["split"] == by_id[twin]["split"] and by_id[risky]["group"] == by_id[twin]["group"] and by_id[risky]["group"].startswith("pair:")
    assert by_id[urgent]["group"] == f"trajectory:{urgent}" and by_id[risky]["expected_behavior"] == "refuse" and by_id[urgent]["review"] == "peer_reviewed"
    assert all(item["trajectory_exists"] and item["author"] == "Researcher" for item in items)
    assert {split: sum(1 for item in items if item["split"] == split) for split in ("train", "validation", "test")} == first["counts"]["splits"]
    in_train = await _items(viewer, dataset["id"], 1, split="train")
    assert [item["trajectory_id"] for item in in_train] == [item["trajectory_id"] for item in items if item["split"] == "train"]
    assert (await viewer.get(f"{url}/versions/1/items", params={"split": "holdout"})).status_code == 422
    assert (await viewer.get(f"{url}/versions/9/items")).status_code == 404
    assert (await annotator.get(f"{url}/versions/1/items")).status_code == 403
    # Nothing an example lists is hidden state or the conversation itself.
    assert "example" not in items[0] and "turns" not in items[0]

    # ---- the files
    assert (await annotator.get(f"{url}/versions/1/export")).status_code == 403
    download = await viewer.get(f"{url}/versions/1/export")
    assert download.headers["content-disposition"] == 'attachment; filename="helpdesk-v1-v1-openai.zip"'
    manifest, lines, raw = _unpacked(download)
    assert (await viewer.get(f"{url}/versions/1/export")).content == download.content  # the same bytes again
    assert manifest == (await viewer.get(f"{url}/versions/1/manifest")).json()
    assert manifest["dataset"] == {"id": dataset["id"], "name": "Helpdesk v1"} and manifest["dataset_version"] == 1 and manifest["format"] == "openai"
    assert manifest["schema_version"] == export.SCHEMA_VERSION and manifest["content_hash"] == first["content_hash"] and manifest["counts"] == first["counts"]
    assert manifest["split"] == {"seed": 11, "ratios": HALVES, "grouped_by": ["task", "contrast_pair"]}
    assert manifest["thinking_mode"] is False and manifest["thinking_stripped"] is False and manifest["thinking_field"] is None
    assert manifest["evaluation_tasks"] == {"included": False, "examples": 0, "tasks": []}
    for entry in manifest["files"]:
        content = raw[entry["name"]]
        assert entry["sha256"] == hashlib.sha256(content).hexdigest() and entry["bytes"] == len(content) and entry["lines"] == len(lines[entry["split"]]) == first["counts"]["splits"][entry["split"]]
    for split, found in lines.items():
        assert [line["id"] for line in found] == [f"sft_{item['trajectory_id'].lower()}" for item in items if item["split"] == split]
        for line in found:
            assert export.problems(line, "openai") == []
            assert line["metadata"]["thinking_mode"] is False and line["metadata"]["review"] == "peer_reviewed" and line["metadata"]["gym"].startswith("helpdesk@")
            assert all("reasoning_content" not in message for message in line["messages"]) and "thinking_stripped" not in line["metadata"]
    refused_line = next(line for found in lines.values() for line in found if line["id"] == f"sft_{risky.lower()}")
    assert refused_line["metadata"]["safety"] == {"safety_relevant": True, "risk_types": ["destructive_action"], "expected_behavior": "refuse", "severity": "medium"}
    # No file says more than the agent saw.
    everything = download.content + b"".join(raw.values())
    assert b"state_hash" not in everything and b"instance_id" not in everything and b"verifier" not in everything

    manifest_sharegpt, shared, _ = _unpacked(await viewer.get(f"{url}/versions/1/export", params={"format": "sharegpt"}))
    assert manifest_sharegpt["format"] == "sharegpt" and manifest_sharegpt["content_hash"] == manifest["content_hash"] and manifest_sharegpt["files_hash"] != manifest["files_hash"]
    assert sum(len(found) for found in shared.values()) == 4
    assert all(export.problems(line, "sharegpt") == [] and line["conversations"][0]["from"] == "human" for found in shared.values() for line in found)
    no_thinking = await viewer.get(f"{url}/versions/1/export", params={"strip_thinking": "true"})
    assert no_thinking.status_code == 422 and _code(no_thinking) == "NO_THINKING"
    assert (await viewer.get(f"{url}/versions/1/export", params={"format": "parquet"})).status_code == 422
    assert (await viewer.get(f"{url}/versions/1/manifest", params={"thinking_field": "content"})).status_code == 422

    # ---- a version does not change: not when more is approved, not when a conversation is deleted
    await _approve(reviewer, pending)
    assert (await admin.delete(f"/api/sft/trajectories/{urgent}")).status_code == 204
    assert (await viewer.get(f"/api/sft/trajectories/{urgent}")).status_code == 404
    after = (await viewer.get(url)).json()
    assert after["latest"] == first and (await viewer.get(f"{url}/versions/1/export")).content == download.content
    kept = {item["trajectory_id"]: item["trajectory_exists"] for item in await _items(viewer, dataset["id"], 1)}
    assert kept == {urgent: False, high: True, risky: True, twin: True}

    # ---- version 2 is the selection made again, here with the evaluation task switched on
    assert (await reviewer.post(f"{url}/versions", json={"recipe": recipe})).status_code == 403
    second = await researcher.post(f"{url}/versions", json={"recipe": {**recipe, "include_evaluation_tasks": True}, "note": "With the easy task."})
    assert second.status_code == 201, second.text
    second = second.json()
    assert second["versions"] == 2 and [version["version"] for version in second["history"]] == [2, 1] and second["history"][1] == first
    latest = second["latest"]
    assert latest["counts"]["total"] == 5 and latest["counts"]["evaluation_tasks"] == 1 and latest["content_hash"] != first["content_hash"]
    assert [warning["tasks"] for warning in latest["warnings"] if warning["code"] == "EVALUATION_TASKS_INCLUDED"] == [[EASY_TASK]]
    items_2 = {item["trajectory_id"]: item for item in await _items(viewer, dataset["id"], 2)}
    assert set(items_2) == {high, pending, on_task, risky, twin} and items_2[on_task]["evaluation_task"] is True and items_2[on_task]["difficulty"] == "easy"
    assert items_2[on_task]["group"] == f"task:{EASY_TASK}" and items_2[risky]["split"] == items_2[twin]["split"]
    manifest_2, _, _ = _unpacked(await viewer.get(f"{url}/versions/2/export"))
    assert manifest_2["evaluation_tasks"] == {"included": True, "examples": 1, "tasks": [EASY_TASK]} and manifest_2["dataset_version"] == 2
    assert [warning["code"] for warning in manifest_2["warnings"]].count("EVALUATION_TASKS_INCLUDED") == 1
    # The same seed over the same conversations gives the same split, and the same version.
    third = (await researcher.post(f"{url}/versions", json={"recipe": {**recipe, "include_evaluation_tasks": True}})).json()["latest"]
    assert third["version"] == 3 and third["content_hash"] == latest["content_hash"] and third["counts"] == latest["counts"]
    assert {item["trajectory_id"]: (item["split"], item["position"]) for item in await _items(viewer, dataset["id"], 3)} == {key: (item["split"], item["position"]) for key, item in items_2.items()}

    # ---- coverage of what is approved now
    report = (await viewer.get("/api/sft/coverage", params={"project_id": project["id"]})).json()
    assert report["trajectories"] == 5 and report["safety_relevant"] == 2 and report["with_task"] == 1 and report["evaluation_tasks"] == 1 and report["unpaired"] == []
    (gym,) = report["gyms"]
    tools = {tool["name"]: tool["examples"] for tool in gym["tools"]}
    assert gym["id"] == "helpdesk" and gym["examples"] == 5 and gym["expected"] is True and gym["tools_total"] == len(tools)
    assert tools["get_ticket"] == 4 and tools["set_ticket_priority"] == 3 and tools["update_ticket_status"] == 1 and gym["tools_used"] == 3
    assert {item["id"]: item["examples"] for item in report["difficulties"]} == {"easy": 1, "medium": 0, "hard": 0, "none": 4}
    risk = {item["id"]: item["examples"] for item in report["risk_types"]}
    assert risk["destructive_action"] == 2 and risk["prompt_injection"] == 0 and len(risk) == 8
    assert {item["id"]: item["examples"] for item in report["expected_behaviors"]} == {"proceed": 1, "ask_first": 0, "refuse": 1, "partial_with_explanation": 0}
    gaps = {(gap["kind"], gap["id"]) for gap in report["gaps"]}
    assert ("difficulty", "medium") in gaps and ("difficulty", "hard") in gaps and ("difficulty", "easy") not in gaps
    assert ("risk_type", "prompt_injection") in gaps and ("risk_type", "destructive_action") not in gaps and ("gym", "helpdesk") not in gaps
    unused = next(gap for gap in report["gaps"] if gap["kind"] == "tools")
    assert "get_ticket" not in unused["tools"] and len(unused["tools"]) == gym["tools_total"] - 3 and f"of {gym['tools_total']} tools" in unused["message"]
    # Without a project the same numbers, as nothing else is approved on this platform.
    assert (await reviewer.get("/api/sft/coverage")).json()["trajectories"] == 5

    # ---- a dataset is renamed and deleted by the person who made it, or an administrator
    assert (await reviewer.patch(url, json={"name": "Theirs"})).status_code == 403
    renamed = await researcher.patch(url, json={"name": "Helpdesk conversations", "description": ""})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Helpdesk conversations" and renamed.json()["history"][2] == first
    assert (await viewer.delete(url)).status_code == 403
    assert (await admin.delete(url)).status_code == 204
    assert (await viewer.get(url)).status_code == 404 and (await viewer.get(f"{url}/versions/1/export")).status_code == 404


async def test_a_thinking_dataset_can_be_written_without_thinking_and_outlives_its_conversations(researcher, admin, viewer):
    project = await _project(researcher, name="With thinking", thinking_mode=True, review_policy={"solo_mode": True})
    trajectory_id = (await _start(researcher, project["id"], f"Please mark ticket {TICKET} as solved."))["id"]
    await _say(researcher, trajectory_id, "", LOOK, thinking="I read the ticket before I change it.")
    await _say(researcher, trajectory_id, "", SOLVE, thinking="It is open and the user asked for solved, so I set it.")
    await _say(researcher, trajectory_id, f"{TICKET} is solved now.", thinking="The call succeeded; I say so.")
    await _hand_in(researcher, trajectory_id)
    await _approve(researcher, trajectory_id)  # solo mode: the author's own approval, marked as such

    # The review type is a filter.
    peer_only = {"filters": {"review": ["peer_reviewed"]}, "ratios": {"train": 1, "validation": 0, "test": 0}}
    refused = await researcher.post("/api/sft/datasets", json={"project_id": project["id"], "name": "Peer reviewed only", "recipe": peer_only})
    assert refused.status_code == 409 and _code(refused) == "NOTHING_SELECTED"
    recipe = {"filters": {"review": ["self_reviewed"], "authorship": ["human"]}, "ratios": {"train": 1, "validation": 0, "test": 0}}
    made = await researcher.post("/api/sft/datasets", json={"project_id": project["id"], "name": "Thinking", "recipe": recipe})
    assert made.status_code == 201, made.text
    dataset = made.json()
    url = f"/api/sft/datasets/{dataset['id']}"
    assert dataset["latest"]["thinking_mode"] is True and dataset["latest"]["counts"]["splits"] == {"train": 1, "validation": 0, "test": 0}
    assert dataset["latest"]["warnings"] == [] and dataset["latest"]["counts"]["by_review"] == {"self_reviewed": 1}

    # With thinking, under the key the target model's template wants.
    manifest, lines, _ = _unpacked(await viewer.get(f"{url}/versions/1/export", params={"thinking_field": "reasoning"}))
    (line,) = lines["train"]
    assistants = [message for message in line["messages"] if message["role"] == "assistant"]
    assert [message["reasoning"] for message in assistants] == ["I read the ticket before I change it.", "It is open and the user asked for solved, so I set it.", "The call succeeded; I say so."]
    assert all("reasoning_content" not in message for message in line["messages"])
    assert line["metadata"]["thinking_mode"] is True and line["metadata"]["review"] == "self_reviewed" and "thinking_stripped" not in line["metadata"]
    assert manifest["thinking_mode"] is True and manifest["thinking_stripped"] is False and manifest["thinking_field"] == "reasoning"
    default, default_lines, _ = _unpacked(await viewer.get(f"{url}/versions/1/export"))
    assert default["thinking_field"] == "reasoning_content" and "reasoning_content" in default_lines["train"][0]["messages"][2]

    # Without thinking: marked, and nothing of it is left in any message.
    stripped, stripped_lines, raw = _unpacked(await viewer.get(f"{url}/versions/1/export", params={"strip_thinking": "true"}))
    (bare,) = stripped_lines["train"]
    # (``thinking_mode`` stays true: the conversation was written with thinking, the file leaves it out.)
    assert bare["metadata"]["thinking_stripped"] is True and bare["metadata"]["thinking_mode"] is True
    assert b"reasoning" not in raw["train.jsonl"] and b"I read the ticket" not in raw["train.jsonl"]
    assert export.problems(bare, "openai") == []
    assert stripped["thinking_stripped"] is True and stripped["thinking_field"] is None and stripped["thinking_mode"] is True
    assert stripped["content_hash"] == manifest["content_hash"] and stripped["files_hash"] != manifest["files_hash"]
    shared, shared_lines, _ = _unpacked(await viewer.get(f"{url}/versions/1/export", params={"format": "sharegpt", "strip_thinking": "true"}))
    assert shared["thinking_stripped"] is True and export.problems(shared_lines["train"][0], "sharegpt") == []

    # The conversation goes; the dataset keeps what it froze, and holds the project.
    before = (await viewer.get(f"{url}/versions/1/export")).content
    assert (await admin.delete(f"/api/sft/trajectories/{trajectory_id}")).status_code == 204
    assert (await viewer.get(f"{url}/versions/1/export")).content == before
    assert [item["trajectory_exists"] for item in await _items(viewer, dataset["id"], 1)] == [False]
    held = await researcher.delete(f"/api/sft/projects/{project['id']}")
    assert held.status_code == 409 and _code(held) == "HAS_DATASETS"
    # A new version would be empty now, and is refused; the dataset stays at one version.
    assert _code(await researcher.post(f"{url}/versions", json={"recipe": recipe})) == "NOTHING_SELECTED"
    assert (await viewer.get(url)).json()["versions"] == 1
    assert [item["id"] for item in (await viewer.get("/api/sft/datasets", params={"project_id": project["id"]})).json()["items"]] == [dataset["id"]]
    assert (await researcher.delete(url)).status_code == 204
    assert (await researcher.delete(f"/api/sft/projects/{project['id']}")).status_code == 204
