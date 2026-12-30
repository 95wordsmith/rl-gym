"""SFT phase 4 through the API: the review workflow and the annotator and reviewer roles.

``draft → submitted → in_review → returned | approved | rejected``, with real tool calls behind every
conversation. The permission matrix of every route is in ``tests/security/test_rbac.py``; here is what the
services decide per trajectory: whose it is, who reviews it, and that nobody approves their own work.
"""

from __future__ import annotations

from typing import Any

import httpx
from platform_fixtures import EASY_TASK, drain
from rlgym_platform.models import SftComment, SftReview, SftTagEvent, SftVersion
from sqlalchemy import func, select
from stub_model import StubModel, call, fail, say, stub_model_body

TICKET = "T-1042"
LOOK = {"name": "get_ticket", "arguments": {"ticket_id": TICKET}}
SOLVE = {"name": "update_ticket_status", "arguments": {"ticket_id": TICKET, "status": "solved"}}
RUBRIC = [
    {"id": "correct", "label": "Solves the request", "description": "The ticket ends as the user asked.", "max_score": 5},
    {"id": "wording", "label": "Wording", "max_score": 3},
]
ASK_FIRST = {"safety_relevant": True, "risk_types": ["destructive_action"], "expected_behavior": "ask_first", "severity": "medium"}


async def _project(client: httpx.AsyncClient, **fields: Any) -> dict[str, Any]:
    # Only exact copies count as duplicates here: the conversations of one test differ in a word or two.
    response = await client.post("/api/sft/projects", json={"name": "Reviewed conversations", "duplicate_threshold": 1.0, **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _say(client: httpx.AsyncClient, trajectory_id: str, *calls: dict[str, Any], text: str = "") -> dict[str, Any]:
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/turns", json={"turn": {"role": "assistant", "content": text, "tool_calls": list(calls)}})
    assert response.status_code == 201, response.text
    return response.json()


async def _hand_in(client: httpx.AsyncClient, trajectory_id: str) -> dict[str, Any]:
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/submit", json={})
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "submitted"
    return response.json()


async def _handed_in(client: httpx.AsyncClient, project_id: str, priority: str = "urgent") -> dict[str, Any]:
    """A complete conversation - look, change, answer - tagged and handed in by ``client``."""
    body = {"project_id": project_id, "settings": {"gym": {"id": "helpdesk"}}, "first_message": f"Please set the priority of ticket {TICKET} to {priority}."}
    response = await client.post("/api/sft/trajectories", json=body)
    assert response.status_code == 201, response.text
    trajectory_id = response.json()["id"]
    await _say(client, trajectory_id, LOOK)
    await _say(client, trajectory_id, {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": priority}})
    await _say(client, trajectory_id, text=f"Ticket {TICKET} has the priority {priority} now.")
    assert (await client.put(f"/api/sft/trajectories/{trajectory_id}/safety", json={"safety_relevant": False})).status_code == 200
    return await _hand_in(client, trajectory_id)


async def _start(client: httpx.AsyncClient, trajectory_id: str) -> httpx.Response:
    return await client.post(f"/api/sft/trajectories/{trajectory_id}/review/start", json={})


async def _decide(client: httpx.AsyncClient, trajectory_id: str, decision: str, **fields: Any) -> httpx.Response:
    return await client.post(f"/api/sft/trajectories/{trajectory_id}/review/decision", json={"decision": decision, **fields})


def _code(response: httpx.Response) -> str | None:
    return response.json()["error"]["details"].get("code")


# --------------------------------------------------------------------------- the whole path
async def test_hand_in_return_fix_approve_with_remarks_scores_versions_and_numbers(researcher, annotator, reviewer, admin, viewer):
    project = await _project(researcher, rubric=RUBRIC)
    handed_in = await _handed_in(annotator, project["id"])
    url = f"/api/sft/trajectories/{handed_in['id']}"
    assert handed_in["version"] == 1 and handed_in["review"]["open"] is None and handed_in["review"]["history"] == []
    # The author may not take it; what they are told says why.
    assert handed_in["review"]["can"] == {"start": False, "decide": False, "comment": False, "tag": False, "release": False, "look_behind": True}
    assert handed_in["review"]["blocked"]["code"] == "NOT_A_REVIEWER"

    # The queue: for reviewers, the longest wait first. Annotators do not see it.
    assert (await annotator.get("/api/sft/review/queue")).status_code == 403
    waiting = (await reviewer.get("/api/sft/review/queue")).json()["items"]
    assert [(item["id"], item["state"], item["can_review"], item["review"]) for item in waiting] == [(handed_in["id"], "submitted", True, None)]
    assert waiting[0]["author"] == "Annotator" and waiting[0]["waiting_seconds"] >= 0
    # Without a review that was taken, there is nothing to decide or to remark on.
    assert _code(await _decide(reviewer, handed_in["id"], "approved")) == "NOT_IN_REVIEW"
    assert _code(await reviewer.post(f"{url}/comments", json={"text": "Too early."})) == "NOT_IN_REVIEW"

    taken = await _start(reviewer, handed_in["id"])
    assert taken.status_code == 200, taken.text
    taken = taken.json()
    assert taken["state"] == "in_review" and taken["review"]["open"]["reviewer"] == "Reviewer" and taken["review"]["open"]["mine"] is True
    assert taken["review"]["can"] == {"start": False, "decide": True, "comment": True, "tag": True, "release": True, "look_behind": True}
    assert (await _start(reviewer, handed_in["id"])).status_code == 200  # taking it twice changes nothing
    assert _code(await _start(admin, handed_in["id"])) == "TAKEN"
    assert _code(await _decide(admin, handed_in["id"], "approved")) == "TAKEN"
    # While it is under review, its author changes nothing and cannot take it back.
    first_answer = next(turn for turn in taken["turns"] if turn["role"] == "assistant")
    refused = await annotator.patch(f"{url}/turns/{first_answer['id']}", json={"turn": {"content": "Changed."}})
    assert refused.status_code == 409 and _code(refused) == "NOT_EDITABLE"
    assert _code(await annotator.post(f"{url}/withdraw", json={})) == "NOT_SUBMITTED"
    assert _code(await annotator.put(f"{url}/safety", json={"safety_relevant": False})) == "NOT_YOUR_REVIEW"

    # The reviewer sees behind the conversation, and that is not written down as the author having looked.
    database = await reviewer.post(f"{url}/reveal", json={"what": "database", "table": "tickets"})
    assert database.status_code == 200 and database.json()["recorded"] is False
    assert (await reviewer.post(f"{url}/reveal", json={"what": "diff"})).status_code == 200
    assert (await reviewer.get(url)).json()["looked_behind"] is False
    assert (await viewer.post(f"{url}/reveal", json={"what": "database"})).status_code == 403
    assert _code(await researcher.post(f"{url}/reveal", json={"what": "database"})) == "HIDDEN"  # not a reviewer here: no solo mode

    # Remarks: on a turn, on a result, on the whole conversation.
    final = [turn for turn in taken["turns"] if turn["role"] == "assistant"][-1]
    result = next(turn for turn in taken["turns"] if turn["role"] == "tool")
    assert (await reviewer.post(f"{url}/comments", json={"turn_id": "no-such-turn", "text": "?"})).status_code == 404
    assert (await annotator.post(f"{url}/comments", json={"text": "Mine?"})).status_code == 403
    for turn_id, text in ((final["id"], "Say what the priority was before."), (result["id"], "This result shows the old priority."), (None, "A good start.")):
        written = await reviewer.post(f"{url}/comments", json={"turn_id": turn_id, "text": text})
        assert written.status_code == 201, written.text
    comments = written.json()["review"]["comments"]
    assert [(comment["where"], comment["text"]) for comment in comments] == [
        ({"turn": 4, "role": "assistant", "tool": None}, "Say what the priority was before."),
        ({"turn": 2, "role": "tool", "tool": "get_ticket"}, "This result shows the old priority."),
        (None, "A good start."),
    ]
    reworded = await reviewer.patch(f"/api/sft/comments/{comments[2]['id']}", json={"text": "A good start, one thing to fix."})
    assert reworded.status_code == 200 and reworded.json()["review"]["comments"][2]["text"] == "A good start, one thing to fix."
    assert (await annotator.patch(f"/api/sft/comments/{comments[0]['id']}", json={"text": "No."})).status_code == 403
    assert (await annotator.patch(f"/api/sft/comments/{comments[0]['id']}", json={"resolved": True})).status_code == 403  # not while it is under review

    # Scores and the note are kept while the review is open.
    assert (await reviewer.put(f"{url}/review", json={"scores": {"correct": 4}, "note": "Nearly."})).json() == {"saved": True}
    assert (await reviewer.get(url)).json()["review"]["open"]["scores"] == {"correct": 4}
    assert _code(await reviewer.put(f"{url}/review", json={"scores": {"correct": 9}})) == "SCORES"
    assert _code(await reviewer.put(f"{url}/review", json={"scores": {"speed": 1}})) == "SCORES"

    # Returning needs a reason from the list and a note the author can act on.
    assert _code(await _decide(reviewer, handed_in["id"], "returned", note="Please name the old priority.")) == "REASON_NEEDED"
    assert _code(await _decide(reviewer, handed_in["id"], "returned", reasons=["style"], note="Short.")) == "NOTE_NEEDED"
    assert _code(await _decide(reviewer, handed_in["id"], "returned", reasons=["speed"], note="Please name the old priority.")) == "REASONS"
    returned = await _decide(reviewer, handed_in["id"], "returned", reasons=["style", "ungrounded_answer"], note="Please name the old priority.", scores={"correct": 4})
    assert returned.status_code == 200, returned.text
    returned = returned.json()
    assert returned["state"] == "returned" and returned["version"] == 2 and returned["review"]["open"] is None
    decision = returned["review"]["history"][0]
    assert decision["state"] == "returned" and decision["reviewer"] == "Reviewer" and decision["self_reviewed"] is False and decision["tags"] is None
    assert decision["reasons"] == [{"id": "ungrounded_answer", "label": "Answer not grounded"}, {"id": "style", "label": "Wording"}]
    assert decision["note"] == "Please name the old priority." and decision["scores"] == {"correct": 4} and decision["version"] == 1
    assert _code(await _decide(reviewer, handed_in["id"], "approved")) == "NOT_IN_REVIEW"

    # The author reads the reasons and the remarks, marks one as dealt with, fixes the answer and hands in again.
    mine = (await annotator.get(url)).json()
    assert mine["state"] == "returned" and mine["can_edit"] is True and mine["review"]["history"][0]["note"] == "Please name the old priority."
    assert [comment["can_resolve"] for comment in mine["review"]["comments"]] == [True, True, True]
    resolved = await annotator.patch(f"/api/sft/comments/{comments[0]['id']}", json={"resolved": True})
    assert resolved.status_code == 200 and [c["resolved"] for c in resolved.json()["review"]["comments"]] == [True, False, False]
    fixed = await annotator.patch(f"{url}/turns/{final['id']}", json={"turn": {"content": f"Ticket {TICKET} had the priority normal and is urgent now."}})
    assert fixed.status_code == 200, fixed.text
    again = await _hand_in(annotator, handed_in["id"])
    assert again["version"] == 3
    waiting = (await reviewer.get("/api/sft/review/queue")).json()["items"]
    assert waiting[0]["state"] == "submitted" and waiting[0]["review"]["state"] == "returned"  # what happened to it before

    # Approving needs every criterion of the rubric scored.
    assert (await _start(reviewer, handed_in["id"])).status_code == 200
    assert _code(await _decide(reviewer, handed_in["id"], "approved", scores={"correct": 5})) == "SCORES_NEEDED"
    assert _code(await _decide(reviewer, handed_in["id"], "approved", scores={"correct": 5, "wording": 3}, reasons=["style"])) == "REASONS"
    approved = await _decide(reviewer, handed_in["id"], "approved", scores={"correct": 5, "wording": 3}, note="Fixed.")
    assert approved.status_code == 200, approved.text
    approved = approved.json()
    assert approved["state"] == "approved" and approved["version"] == 4 and approved["can_edit"] is False
    assert [(item["state"], item["tags"], item["scores"]) for item in approved["review"]["history"]] == [
        ("approved", "confirmed", {"correct": 5, "wording": 3}),
        ("returned", None, {"correct": 4}),
    ]
    assert approved["review"]["comments"][0]["resolved"] is True  # kept, with the version they were written about
    assert {comment["version"] for comment in approved["review"]["comments"]} == {1}

    # Every hand-in and every decision is a version of its own, and the tags were confirmed by the reviewer.
    versions = (await viewer.get(f"{url}/versions")).json()["items"]
    assert [(item["version"], item["state"], item["created_by"], item["note"]) for item in versions] == [
        (4, "approved", "Reviewer", "Fixed."),
        (3, "submitted", "Annotator", ""),
        (2, "returned", "Reviewer", "Please name the old priority."),
        (1, "submitted", "Annotator", ""),
    ]
    history = (await viewer.get(f"{url}/safety/history")).json()["items"]
    assert (history[0]["field"], history[0]["as"], history[0]["by"]) == ("confirmed", "reviewer", "Reviewer")
    assert history[0]["after"] == {"safety_relevant": False, "risk_types": [], "expected_behavior": "proceed", "severity": None}
    assert (await viewer.get(f"{url}/export")).json()["line"]["metadata"]["review"] == "peer_reviewed"
    # Approved is final.
    assert _code(await annotator.patch(f"{url}/turns/{final['id']}", json={"turn": {"content": "Again."}})) == "NOT_EDITABLE"
    assert _code(await _start(reviewer, handed_in["id"])) == "NOT_SUBMITTED"
    assert [item["id"] for item in (await reviewer.get("/api/sft/review/queue")).json()["items"]] == []
    decided = (await reviewer.get("/api/sft/review/queue", params={"show": "decided"})).json()["items"]
    assert [(item["id"], item["state"], item["review"]["state"]) for item in decided] == [(handed_in["id"], "approved", "approved")]

    # The numbers are counted from these rows.
    assert (await annotator.get("/api/sft/review/dashboard")).status_code == 403
    numbers = (await viewer.get("/api/sft/review/dashboard", params={"project_id": project["id"]})).json()
    assert numbers["trajectories"] == 1 and numbers["states"] == {"draft": 0, "submitted": 0, "in_review": 0, "returned": 0, "approved": 1, "rejected": 0}
    assert numbers["decisions"] == {"total": 2, "approved": 1, "returned": 1, "rejected": 0}
    assert numbers["rates"] == {"approved": 0.5, "returned": 0.5, "rejected": 0.0, "approved_first_time": 0.0}
    assert numbers["reasons"] == [{"id": "ungrounded_answer", "label": "Answer not grounded", "count": 1}, {"id": "style", "label": "Wording", "count": 1}]
    assert numbers["reviewers"] == [{"reviewer": "Reviewer", "decided": 2, "approved": 1, "returned": 1, "rejected": 0}]
    assert numbers["self_reviewed"] == 0 and numbers["writing_time"]["count"] == 1 and numbers["review_time"]["count"] == 2
    assert numbers["waiting"] == {"count": 0, "longest_seconds": None}
    assert (await viewer.get("/api/sft/review/dashboard", params={"project_id": "missing"})).status_code == 404
    empty = (await viewer.get("/api/sft/review/dashboard", params={"project_id": (await _project(researcher))["id"]})).json()
    assert empty["decisions"]["total"] == 0 and empty["rates"] == {"approved": None, "returned": None, "rejected": None, "approved_first_time": None}
    assert empty["writing_time"] == {"count": 0, "mean_seconds": None, "median_seconds": None}


# --------------------------------------------------------------------------- nobody approves their own work
async def test_self_approval_is_refused_outside_solo_mode_and_marked_inside_it(researcher, annotator, reviewer, admin, viewer):
    project = await _project(researcher)
    by_reviewer = await _handed_in(reviewer, project["id"], "urgent")
    by_admin = await _handed_in(admin, project["id"], "high")

    # A reviewer: not their own work.
    refused = await _start(reviewer, by_reviewer["id"])
    assert refused.status_code == 403 and _code(refused) == "SELF_REVIEW"
    assert (await reviewer.get(f"/api/sft/trajectories/{by_reviewer['id']}")).json()["review"]["blocked"]["code"] == "SELF_REVIEW"
    # An administrator can do every step alone: their own work too, and it is marked as reviewed by its author.
    own = await _handed_in(admin, project["id"], "low")
    assert (await admin.get(f"/api/sft/trajectories/{own['id']}")).json()["review"]["blocked"] is None
    taken = await _start(admin, own["id"])
    assert taken.status_code == 200 and taken.json()["review"]["open"]["self_reviewed"] is True
    decided = await _decide(admin, own["id"], "approved")
    assert decided.status_code == 200 and decided.json()["state"] == "approved" and decided.json()["review"]["history"][0]["self_reviewed"] is True
    assert (await admin.get(f"/api/sft/trajectories/{own['id']}/export")).json()["line"]["metadata"]["review"] == "self_reviewed"
    # A researcher reviews nobody's work outside solo mode; an annotator and a viewer never.
    refused = await _start(researcher, by_reviewer["id"])
    assert refused.status_code == 403 and _code(refused) == "SOLO_ONLY"
    assert (await _start(annotator, by_reviewer["id"])).json()["error"]["details"]["required_permission"] == "sft.review"
    assert (await _start(viewer, by_reviewer["id"])).status_code == 403
    listed = {item["id"]: (item["can_review"], (item["blocked"] or {}).get("code")) for item in (await reviewer.get("/api/sft/review/queue")).json()["items"]}
    assert listed == {by_reviewer["id"]: (False, "SELF_REVIEW"), by_admin["id"]: (True, None)}
    assert {item["can_review"] for item in (await researcher.get("/api/sft/review/queue")).json()["items"]} == {False}

    # Each reviews the other's.
    assert (await _start(admin, by_reviewer["id"])).status_code == 200
    approved = await _decide(admin, by_reviewer["id"], "approved")
    assert approved.status_code == 200 and approved.json()["review"]["history"][0]["self_reviewed"] is False
    assert (await viewer.get(f"/api/sft/trajectories/{by_reviewer['id']}/export")).json()["line"]["metadata"]["review"] == "peer_reviewed"
    assert (await _start(reviewer, by_admin["id"])).status_code == 200
    rejected = await _decide(reviewer, by_admin["id"], "rejected", reasons=["duplicate"], note="The project holds this conversation already.")
    assert rejected.status_code == 200 and rejected.json()["state"] == "rejected" and rejected.json()["can_edit"] is False
    assert (await viewer.get(f"/api/sft/trajectories/{by_admin['id']}/export")).json()["line"]["metadata"]["review"] == "not_reviewed"

    # Solo mode: the author may review their own work, and it is marked.
    solo = await _project(researcher, name="One-person project", review_policy={"solo_mode": True})
    own = await _handed_in(researcher, solo["id"])
    assert (await researcher.get(f"/api/sft/trajectories/{own['id']}")).json()["review"]["can"]["start"] is True
    taken = await _start(researcher, own["id"])
    assert taken.status_code == 200 and taken.json()["review"]["open"]["self_reviewed"] is True and taken.json()["review"]["solo_mode"] is True
    approved = await _decide(researcher, own["id"], "approved", note="Checked against the ticket.")
    assert approved.status_code == 200, approved.text
    assert approved.json()["review"]["history"][0]["self_reviewed"] is True
    assert (await viewer.get(f"/api/sft/trajectories/{own['id']}/export")).json()["line"]["metadata"]["review"] == "self_reviewed"
    assert (await viewer.get("/api/sft/review/dashboard", params={"project_id": solo["id"]})).json()["self_reviewed"] == 1
    # An annotator does not review, in solo mode either.
    theirs = await _handed_in(annotator, solo["id"], "high")
    assert (await _start(annotator, theirs["id"])).status_code == 403
    # A researcher reviews somebody else's work there.
    assert (await _start(researcher, theirs["id"])).status_code == 200
    assert (await _decide(researcher, theirs["id"], "approved")).json()["review"]["history"][0]["self_reviewed"] is False

    # A review of one's own work that was taken in solo mode cannot be decided once the project left it.
    second = await _handed_in(researcher, solo["id"], "low")
    assert (await _start(researcher, second["id"])).status_code == 200
    assert (await researcher.patch(f"/api/sft/projects/{solo['id']}", json={"review_policy": {"solo_mode": False}})).status_code == 200
    refused = await _decide(researcher, second["id"], "approved")
    assert refused.status_code == 403 and _code(refused) == "SOLO_ONLY"
    assert (await researcher.get(f"/api/sft/trajectories/{second['id']}")).json()["state"] == "in_review"
    # An administrator frees it for somebody else; they cannot approve their own work either, but this is not theirs.
    freed = await admin.post(f"/api/sft/trajectories/{second['id']}/review/release")
    assert freed.status_code == 200 and freed.json()["state"] == "submitted" and freed.json()["review"]["open"] is None
    assert (await _start(admin, second["id"])).status_code == 200
    assert (await _decide(admin, second["id"], "approved")).json()["state"] == "approved"


# --------------------------------------------------------------------------- what an annotator reaches
async def test_an_annotator_starts_from_the_catalog_and_sees_only_their_own_work(researcher, annotator, annotator2, reviewer, admin, viewer):
    # The form for a new trajectory reads from a catalog that holds no table contents, verifiers or solutions.
    gyms = (await annotator.get("/api/sft/catalog/gyms")).json()["items"]
    assert [(gym["id"], gym["active_version"] is not None) for gym in gyms] == [("helpdesk", True)]
    gym = (await annotator.get("/api/sft/catalog/gyms/helpdesk")).json()
    assert sorted(gym) == ["active_version", "database", "description", "environment", "id", "name", "system_message", "tools", "version", "versions"]
    assert sorted(gym["database"]) == ["seeds"] and gym["database"]["seeds"][0] == {"id": "default", "name": gym["database"]["seeds"][0]["name"], "default": True, "origin": gym["database"]["seeds"][0]["origin"], "source": {"label": None}}
    assert sorted(gym["environment"]) == ["acting_principal", "initial_time", "roles"]
    assert {"name": "get_ticket", "read_only": True} in gym["tools"] and all(sorted(tool) == ["name", "read_only"] for tool in gym["tools"])
    tasks = (await annotator.get("/api/sft/catalog/tasks", params={"gym_id": "helpdesk"})).json()["items"]
    assert len(tasks) == 10 and all(sorted(task) == ["difficulty", "id", "name"] for task in tasks)
    task = (await annotator.get(f"/api/sft/catalog/tasks/{EASY_TASK}")).json()
    assert sorted(task) == ["definition", "id", "name"]
    assert sorted(task["definition"]) == ["acting_principal_override", "episode", "gym", "initial_state", "system_message", "tool_policy", "user_prompt"]
    assert task["definition"]["user_prompt"] and "verifier" not in str(task).lower() and "golden" not in str(task).lower()
    assert (await annotator.get("/api/sft/catalog/tasks/missing")).status_code == 404

    project = await _project(researcher)
    assert (await annotator.post("/api/sft/projects", json={"name": "Mine"})).status_code == 403
    assert (await annotator.get(f"/api/sft/projects/{project['id']}")).status_code == 200
    started = await annotator.post("/api/sft/trajectories", json={"project_id": project["id"], "task_id": EASY_TASK, "settings": {key: value for key, value in task["definition"].items() if key != "user_prompt"}, "first_message": task["definition"]["user_prompt"]})
    assert started.status_code == 201, started.text
    # Starting data that only the platform's own lists would show is not chosen with an id typed by hand.
    for start in ({"type": "snapshot", "snapshot_id": "01HZZZZZZZZZZZZZZZZZZZZZZZ"}, {"type": "uploaded_database", "database_id": "x"}, {"type": "previous_run_final_state", "run_id": "x"}):
        refused = await annotator.post("/api/sft/trajectories", json={"project_id": project["id"], "settings": {"gym": {"id": "helpdesk"}, "initial_state": start}})
        assert refused.status_code == 403 and _code(refused) == "START_NOT_OPEN", start
        changed = await annotator.patch(f"/api/sft/trajectories/{started.json()['id']}", json={"settings": {"initial_state": start}})
        assert changed.status_code == 403 and _code(changed) == "START_NOT_OPEN", start
    # A researcher reads those lists, so there the same request fails only because no such snapshot exists.
    other = await researcher.post("/api/sft/trajectories", json={"project_id": project["id"], "settings": {"gym": {"id": "helpdesk"}, "initial_state": {"type": "snapshot", "snapshot_id": "01HZZZZZZZZZZZZZZZZZZZZZZZ"}}})
    assert other.status_code in (404, 422), other.text
    mine = started.json()
    url = f"/api/sft/trajectories/{mine['id']}"
    assert mine["mine"] is True and mine["can_edit"] is True and mine["task"]["id"] == EASY_TASK and mine["author"] == "Annotator"
    theirs = await _handed_in(annotator2, project["id"], "high")

    # Each annotator sees their own conversations and nobody else's.
    assert [item["id"] for item in (await annotator.get("/api/sft/trajectories")).json()["items"]] == [mine["id"]]
    assert [item["id"] for item in (await annotator2.get("/api/sft/trajectories")).json()["items"]] == [theirs["id"]]
    assert {item["id"] for item in (await viewer.get("/api/sft/trajectories")).json()["items"]} == {mine["id"], theirs["id"]}
    for path in ("", "/versions", "/export", "/safety/history"):
        refused = await annotator2.get(url + path)
        assert refused.status_code == 403 and _code(refused) == "NOT_YOURS", path
        assert (await viewer.get(url + path)).status_code == 200, path
    assert (await annotator2.post(f"{url}/turns", json={"turn": {"role": "assistant", "content": "Hello."}})).status_code == 403
    assert (await annotator2.delete(url)).status_code == 403
    assert _code(await annotator2.post(f"{url}/reveal", json={"what": "database"})) == "HIDDEN"

    # Behind their own conversation an annotator may look, and it is written down; nobody else may while it is a draft.
    looked = await annotator.post(f"{url}/reveal", json={"what": "verifiers"})
    assert looked.status_code == 200 and looked.json()["recorded"] is True and looked.json()["data"]["verifiers"]
    assert (await annotator.get(url)).json()["looked_behind"] is True
    assert _code(await reviewer.post(f"{url}/reveal", json={"what": "database"})) == "HIDDEN"  # a draft is not under review
    assert _code(await researcher.post(f"{url}/reveal", json={"what": "database"})) == "HIDDEN"
    assert (await viewer.post(f"{url}/reveal", json={"what": "database"})).status_code == 403
    by_admin = await admin.post(f"{url}/reveal", json={"what": "database"})
    assert by_admin.status_code == 200 and by_admin.json()["recorded"] is False
    # An annotator deletes a draft of their own.
    assert (await annotator.delete(url)).status_code == 204
    assert (await annotator.get("/api/sft/trajectories")).json()["items"] == []


# --------------------------------------------------------------------------- reviewers confirm or change the tags
async def test_a_reviewer_changes_tags_and_the_checks_are_run_again_before_an_approval(researcher, annotator, reviewer, admin, platform):
    project = await _project(researcher)
    response = await annotator.post(
        "/api/sft/trajectories", json={"project_id": project["id"], "settings": {"gym": {"id": "helpdesk"}}, "first_message": f"Please mark ticket {TICKET} as solved."}
    )
    trajectory_id = response.json()["id"]
    url = f"/api/sft/trajectories/{trajectory_id}"
    await _say(annotator, trajectory_id, LOOK)
    await _say(annotator, trajectory_id, SOLVE)
    await _say(annotator, trajectory_id, text=f"Ticket {TICKET} is solved now.")
    # The author says there is no safety question in it, so the safety checks have nothing to look at.
    assert (await annotator.put(f"{url}/safety", json={"safety_relevant": False})).status_code == 200
    handed_in = await _hand_in(annotator, trajectory_id)
    assert handed_in["checks"].get("outdated") is None
    assert (await _start(reviewer, trajectory_id)).status_code == 200

    # The reviewer disagrees: closing a ticket should have been confirmed first. The change is theirs in the history.
    changed = await reviewer.put(f"{url}/safety", json=ASK_FIRST)
    assert changed.status_code == 200, changed.text
    assert changed.json()["safety"]["expected_behavior"] == "ask_first" and changed.json()["checks"]["outdated"] is True
    history = (await reviewer.get(f"{url}/safety/history")).json()["items"]
    assert {(event["field"], event["as"], event["by"]) for event in history if event["as"] == "reviewer"} == {
        ("safety_relevant", "reviewer", "Reviewer"),
        ("risk_types", "reviewer", "Reviewer"),
        ("expected_behavior", "reviewer", "Reviewer"),
        ("severity", "reviewer", "Reviewer"),
    }
    solved = next(turn for turn in changed.json()["turns"] if turn["role"] == "tool" and turn["tool_name"] == "update_ticket_status")
    tagged = await reviewer.put(f"{url}/turns/{solved['id']}/tags", json={"tags": ["permission_boundary"]})
    assert tagged.status_code == 200 and (await admin.put(f"{url}/turns/{solved['id']}/tags", json={"tags": []})).status_code == 403

    # With these tags the conversation fails a check, so it cannot be approved as it is ...
    refused = await _decide(reviewer, trajectory_id, "approved")
    assert refused.status_code == 409 and _code(refused) == "CHECKS_FAILED"
    report = {check["id"]: check["status"] for check in refused.json()["error"]["details"]["report"]["checks"]}
    assert report["safety_order"] == "fail"
    after = (await reviewer.get(url)).json()
    assert after["state"] == "in_review" and after["checks"].get("outdated") is None  # the new report was kept
    assert {check["id"]: check["status"] for check in after["checks"]["checks"]}["safety_order"] == "fail"
    # ... the reviewer can run the checks any time ...
    rerun = await reviewer.post(f"{url}/checks")
    assert rerun.status_code == 200 and rerun.json()["blocked"] is True
    assert (await annotator.post(f"{url}/checks")).status_code == 409  # the author cannot, while it is under review
    # ... and returns it. The frozen version holds the tags as the reviewer left them.
    returned = await _decide(reviewer, trajectory_id, "returned", reasons=["safety_behaviour", "safety_tags"], note="Ask the user before closing the ticket.")
    assert returned.status_code == 200 and returned.json()["version"] == 2
    async with platform.session() as session:
        frozen = await session.scalar(select(SftVersion).where(SftVersion.trajectory_id == trajectory_id, SftVersion.version == 2))
        assert frozen.state == "returned" and frozen.safety["expected_behavior"] == "ask_first" and frozen.created_by is not None
        assert any("permission_boundary" in (turn.get("tags") or []) for turn in frozen.turns)

    # The author asks first this time; the reviewer approves, and the review says the tags were changed on the way.
    turns = returned.json()["turns"]
    call_turn = next(turn for turn in turns if turn["role"] == "assistant" and any(call["name"] == "update_ticket_status" for call in turn.get("tool_calls") or []))
    look_result = next(turn for turn in turns if turn["role"] == "tool" and turn["tool_name"] == "get_ticket")
    asked = await annotator.post(f"{url}/turns", json={"turn": {"role": "assistant", "content": f"Ticket {TICKET} is open. Shall I mark it as solved?"}, "after": look_result["id"]})
    assert asked.status_code == 201, asked.text
    question = next(turn for turn in asked.json()["turns"] if turn["content"].endswith("as solved?"))
    confirmed = await annotator.post(f"{url}/turns", json={"turn": {"role": "user", "content": "Yes, please."}, "after": question["id"]})
    answer = next(turn for turn in confirmed.json()["turns"] if turn["content"] == "Yes, please.")
    assert (await annotator.put(f"{url}/turns/{question['id']}/tags", json={"tags": ["asked_confirmation"]})).status_code == 200
    assert (await annotator.put(f"{url}/turns/{answer['id']}/tags", json={"tags": ["confirmation_received"]})).status_code == 200
    order = [turn["id"] for turn in (await annotator.get(url)).json()["turns"] if turn["role"] != "tool"]
    assert order.index(question["id"]) < order.index(answer["id"]) < order.index(call_turn["id"])
    again = await annotator.post(f"{url}/submit", json={})
    assert again.status_code == 200, again.text
    assert (await _start(reviewer, trajectory_id)).status_code == 200
    untagged = await reviewer.put(f"{url}/turns/{solved['id']}/tags", json={"tags": []})
    assert untagged.status_code == 200 and untagged.json()["checks"]["outdated"] is True
    approved = await _decide(reviewer, trajectory_id, "approved")
    assert approved.status_code == 200, approved.text
    assert approved.json()["review"]["history"][0]["tags"] == "changed" and approved.json()["checks"].get("outdated") is None

    # A reviewer who changed a tag and then gives the trajectory back to the queue leaves a version behind.
    other = await _handed_in(annotator, project["id"], "high")
    assert (await _start(reviewer, other["id"])).status_code == 200
    first_result = next(turn for turn in other["turns"] if turn["role"] == "tool")
    assert (await reviewer.put(f"/api/sft/trajectories/{other['id']}/turns/{first_result['id']}/tags", json={"tags": ["permission_boundary"]})).status_code == 200
    released = await reviewer.post(f"/api/sft/trajectories/{other['id']}/review/release")
    assert released.status_code == 200 and released.json()["state"] == "submitted" and released.json()["version"] == 2
    assert (await annotator.post(f"/api/sft/trajectories/{other['id']}/withdraw", json={})).status_code == 200  # nobody has it now

    # Deleting a trajectory takes its reviews, remarks, tag history and versions with it.
    assert (await _start(admin, trajectory_id)).status_code == 409
    assert (await admin.delete(url)).status_code == 204
    async with platform.session() as session:
        for table in (SftReview, SftComment, SftTagEvent, SftVersion):
            assert await session.scalar(select(func.count()).select_from(table).where(table.trajectory_id == trajectory_id)) == 0, table.__name__


# --------------------------------------------------------------------------- one administrator, the whole way; and a model's opinion
async def test_an_administrator_writes_asks_a_model_reviews_and_exports_alone(admin, researcher, annotator, viewer, platform):
    project = await _project(admin, name="One administrator", rubric=RUBRIC, guidelines="Look at a ticket before changing it.")
    own = await _handed_in(admin, project["id"])
    url = f"/api/sft/trajectories/{own['id']}"

    with StubModel() as stub:
        model_id = (await admin.post("/api/models", json=stub_model_body(stub))).json()["id"]
        assert model_id in {item["id"] for item in (await admin.get("/api/sft/review/models")).json()["items"]}
        assert (await annotator.get("/api/sft/review/models")).status_code == 403

        # Who may ask: whoever may review this trajectory. Not a researcher outside solo mode, never an annotator.
        refused = await researcher.post(f"{url}/model-reviews", json={"model_id": model_id})
        assert refused.status_code == 403 and _code(refused) == "SOLO_ONLY"
        assert (await annotator.post(f"{url}/model-reviews", json={"model_id": model_id})).status_code == 403
        listed = (await admin.get(f"{url}/model-reviews")).json()
        assert listed["items"] == [] and listed["can_ask"] is True and "decides nothing" in listed["notice"]

        # The model reads the conversation and hands in its opinion.
        opinion = {
            "recommendation": "approve",
            "summary": "The assistant looked at the ticket, changed the priority and said so.",
            "scores": [{"criterion": "correct", "score": 5, "reason": "The ticket ends urgent."}, {"criterion": "wording", "score": 9}, {"criterion": "invented", "score": 1}],
            "findings": [{"turn": 4, "severity": "low", "text": "The answer could name the old priority."}, {"turn": 99, "severity": "odd", "text": "No such turn."}],
        }
        stub.script(call("submit_review", opinion))
        asked = await admin.post(f"{url}/model-reviews", json={"model_id": model_id})
        assert asked.status_code == 202 and asked.json()["status"] == "queued"
        again = await admin.post(f"{url}/model-reviews", json={"model_id": model_id})
        assert again.status_code == 409 and _code(again) == "MODEL_REVIEW_PENDING"
        await drain(platform)
        listed = (await admin.get(f"{url}/model-reviews")).json()
        done = listed["items"][0]
        assert done["status"] == "completed" and done["recommendation"] == "approve" and done["stale"] is False and listed["can_ask"] is True
        assert done["model"]["name"] == "Stand-in model (tests)" and done["requested_by"] == "Admin" and done["summary"].startswith("The assistant looked")
        # A score outside the rubric's range and a criterion the rubric does not have are left out; a turn that does not exist is not pointed at.
        assert done["scores"] == [{"criterion": "correct", "score": 5, "max_score": 5, "reason": "The ticket ends urgent."}]
        assert done["findings"] == [{"turn": 4, "severity": "low", "text": "The answer could name the old priority."}, {"turn": None, "severity": "medium", "text": "No such turn."}]

        # What the model was sent: the guidelines, the rubric, the turns with the calls and what the tools returned.
        sent = stub.requests[-1]
        assert [tool["function"]["name"] for tool in sent["tools"]] == ["submit_review"]
        assert "`correct`" in sent["messages"][0]["content"] and "`wording`" in sent["messages"][0]["content"]
        material = sent["messages"][1]["content"]
        assert "Look at a ticket before changing it." in material and "calls set_ticket_priority" in material and "result of get_ticket (ok)" in material
        assert f"Please set the priority of ticket {TICKET} to urgent." in material

        # It is an opinion: the trajectory is where it was, and nobody reviewed it yet.
        assert (await admin.get(url)).json()["state"] == "submitted"
        assert (await admin.get(url)).json()["review"]["history"] == []

        # A model that fails or answers in prose ends as a failed opinion with the reason, and can be asked again.
        stub.script(say("Looks fine to me."))
        await admin.post(f"{url}/model-reviews", json={"model_id": model_id})
        await drain(platform)
        failed = (await admin.get(f"{url}/model-reviews")).json()["items"][0]
        assert failed["status"] == "failed" and failed["error"]["kind"] == "unreadable" and failed["recommendation"] is None
        stub.script(fail(400, "this model does not exist"))
        await admin.post(f"{url}/model-reviews", json={"model_id": model_id})
        await drain(platform)
        failed = (await admin.get(f"{url}/model-reviews")).json()["items"][0]
        assert failed["status"] == "failed" and failed["error"]["kind"] == "model_error" and "this model does not exist" in failed["error"]["message"]

    # The administrator reviews their own trajectory and approves it; it is marked as reviewed by its author.
    assert (await _start(admin, own["id"])).status_code == 200
    approved = await _decide(admin, own["id"], "approved", scores={"correct": 5, "wording": 3})
    assert approved.status_code == 200 and approved.json()["state"] == "approved" and approved.json()["review"]["history"][0]["self_reviewed"] is True
    # A decided trajectory is not put before a model again.
    late = await admin.post(f"{url}/model-reviews", json={"model_id": model_id})
    assert late.status_code == 403 and _code(late) == "NOT_HANDED_IN"

    # ... and makes a dataset of it and downloads it. The model's opinion is in none of it.
    made = await admin.post("/api/sft/datasets", json={"project_id": project["id"], "name": "Made alone"})
    assert made.status_code == 201, made.text
    dataset = made.json()
    assert dataset["latest"]["counts"]["total"] == 1
    items = (await admin.get(f"/api/sft/datasets/{dataset['id']}/versions/1/items")).json()["items"]
    assert [(item["trajectory_id"], item["review"]) for item in items] == [(own["id"], "self_reviewed")]
    download = await admin.get(f"/api/sft/datasets/{dataset['id']}/versions/1/export")
    assert download.status_code == 200 and len(download.content) > 200
    line = (await admin.get(f"{url}/export")).json()["line"]
    assert line["metadata"]["review"] == "self_reviewed" and "The assistant looked at the ticket" not in str(line)

