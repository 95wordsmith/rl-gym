"""SFT phase 6 through the API: a model drafts the next turn; the author accepts, edits or rejects it.

The model is the stand-in (``tests/stub_model.py``): a local port that says what a test tells it to. What is
tested: drafting is off unless a project switches it on; a draft is a proposal and none of its calls runs before
it is accepted; the turn that comes of it says who wrote what, also after later changes; the model's text and
the author's are both kept; and nothing a request sends can label a model's text as a person's.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from platform_fixtures import drain
from rlgym_platform.context import PlatformContext
from rlgym_platform.sft_mgmt import drafting
from stub_model import StubModel, call, fail, say, stub_model_body

TICKET = "T-1042"
LOOK = {"name": "get_ticket", "arguments": {"ticket_id": TICKET}}
RAISE = {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": "urgent"}}


@pytest.fixture
def stub() -> AsyncIterator[StubModel]:
    with StubModel() as model:
        yield model


@pytest.fixture
async def model_id(researcher: httpx.AsyncClient, stub: StubModel) -> str:
    created = await researcher.post("/api/models", json=stub_model_body(stub))
    assert created.status_code == 201, created.text
    return created.json()["id"]


def _code(response: httpx.Response) -> str | None:
    return ((response.json().get("error") or {}).get("details") or {}).get("code")


async def _project(client: httpx.AsyncClient, model_id: str | None, **fields: Any) -> dict[str, Any]:
    body = {"name": "Drafted conversations", "duplicate_threshold": 1.0, **fields}
    if model_id:
        body["drafting"] = {"enabled": True, "model_id": model_id}
    response = await client.post("/api/sft/projects", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _start(client: httpx.AsyncClient, project_id: str, first: str = f"Please make ticket {TICKET} urgent.") -> dict[str, Any]:
    response = await client.post("/api/sft/trajectories", json={"project_id": project_id, "settings": {"gym": {"id": "helpdesk"}}, "first_message": first})
    assert response.status_code == 201, response.text
    return response.json()


async def _ask(client: httpx.AsyncClient, platform: PlatformContext, trajectory_id: str) -> dict[str, Any]:
    """Ask for a draft and wait until the worker is done with it."""
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/drafts", json={})
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "queued" and response.json()["original"] is None
    await drain(platform)
    return (await client.get(f"/api/sft/drafts/{response.json()['id']}")).json()


async def _read(client: httpx.AsyncClient, trajectory_id: str) -> dict[str, Any]:
    response = await client.get(f"/api/sft/trajectories/{trajectory_id}")
    assert response.status_code == 200, response.text
    return response.json()


async def _changes(client: httpx.AsyncClient, trajectory_id: str) -> int:
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/reveal", json={"what": "diff"})
    assert response.status_code == 200, response.text
    return response.json()["data"]["summary"]["total_changes"]


def _assistant(trajectory: dict[str, Any]) -> list[dict[str, Any]]:
    return [turn for turn in trajectory["turns"] if turn["role"] == "assistant"]


# --------------------------------------------------------------------------- the switch
async def test_drafting_is_off_until_a_project_names_a_model_that_can_write(researcher, annotator, stub, model_id, scripted_model_id):
    project = await _project(researcher, None)
    assert project["drafting"] == {"enabled": False, "model_id": None, "model_name": None, "usable": False}
    trajectory = await _start(researcher, project["id"])
    assert trajectory["drafting"]["enabled"] is False and trajectory["drafting"]["can_request"] is False
    refused = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})
    assert refused.status_code == 409 and _code(refused) == "DRAFTING_OFF"
    assert stub.requests == []

    url = f"/api/sft/projects/{project['id']}"
    for setting in ({"enabled": True}, {"enabled": True, "model_id": "missing"}, {"enabled": True, "model_id": scripted_model_id}):
        wrong = await researcher.patch(url, json={"drafting": setting})
        assert wrong.status_code == 422 and _code(wrong) == "DRAFT_MODEL", wrong.text
    assert (await annotator.patch(url, json={"drafting": {"enabled": True, "model_id": model_id}})).status_code == 403

    switched = await researcher.patch(url, json={"drafting": {"enabled": True, "model_id": model_id}})
    assert switched.status_code == 200, switched.text
    assert switched.json()["drafting"] == {"enabled": True, "model_id": model_id, "model_name": "Stand-in model (tests)", "usable": True}
    shown = (await _read(researcher, trajectory["id"]))["drafting"]
    assert shown["can_request"] is True and shown["model_name"] == "Stand-in model (tests)" and "terms" in shown["notice"]

    # A model that is disabled later: the project says so, and nothing is asked of it.
    assert (await researcher.patch(f"/api/models/{model_id}", json={"enabled": False})).status_code == 200
    assert (await researcher.get(url)).json()["drafting"]["usable"] is False
    gone = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})
    assert gone.status_code == 409 and _code(gone) == "DRAFT_MODEL"
    assert stub.requests == []


# --------------------------------------------------------------------------- accept
async def test_an_accepted_draft_runs_its_calls_then_and_only_then_and_is_labelled_a_model_draft(researcher, reviewer, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(researcher, project["id"])
    stub.script(call("set_ticket_priority", RAISE["arguments"], text="I will make it urgent."))
    draft = await _ask(researcher, platform, trajectory["id"])

    # What the model was sent is what an agent would be sent: the instructions, the tools, the conversation.
    sent = stub.requests[-1]
    assert [message["role"] for message in sent["messages"]] == ["system", "user"]
    assert sent["messages"][0]["content"] == trajectory["system_message"]
    assert sent["messages"][1]["content"] == f"Please make ticket {TICKET} urgent."
    assert {tool["function"]["name"] for tool in sent["tools"]} == {tool["name"] for tool in trajectory["tools"]}

    # It came back as a proposal. It is not in the conversation, and its call did not run.
    assert draft["status"] == "ready" and draft["stale"] is False
    assert draft["original"] == {"content": "I will make it urgent.", "tool_calls": [RAISE]}
    assert draft["final"] is None and draft["turn_id"] is None and draft["model_name"] == "Stand-in model (tests)"
    assert draft["usage"]["tokens_in"] > 0 and draft["usage"]["tools"] == len(trajectory["tools"])
    waiting = await _read(researcher, trajectory["id"])
    assert [turn["role"] for turn in waiting["turns"]] == ["user"]
    assert waiting["drafting"]["open"]["id"] == draft["id"] and waiting["drafting"]["can_request"] is False
    assert await _changes(researcher, trajectory["id"]) == 0

    accepted = await researcher.post(f"/api/sft/drafts/{draft['id']}/accept", json={})
    assert accepted.status_code == 200, accepted.text
    taken = accepted.json()
    assert [turn["role"] for turn in taken["turns"]] == ["user", "assistant", "tool"]
    turn, result = taken["turns"][1], taken["turns"][2]
    assert turn["origin"] == "model_draft" and turn["content"] == "I will make it urgent."
    assert result["result"]["ok"] is True and '"urgent"' in result["result"]["content"]  # written by the platform
    assert await _changes(researcher, trajectory["id"]) >= 1
    assert taken["authorship"] == "model_assisted"
    assert taken["drafting"]["open"] is None
    assert taken["drafting"]["turns"] == {turn["id"]: {"draft_id": draft["id"], "model_name": "Stand-in model (tests)", "status": "accepted"}}

    kept = (await researcher.get(f"/api/sft/drafts/{draft['id']}")).json()
    assert kept["status"] == "accepted" and kept["turn_id"] == turn["id"]
    assert kept["original"] == kept["final"] == {"content": "I will make it urgent.", "tool_calls": [RAISE]}
    assert kept["origin"] == {"reply": "model_draft", "thinking": None}
    assert (await researcher.post(f"/api/sft/drafts/{draft['id']}/accept", json={})).status_code == 409  # once

    # The next turn the author writes by hand is a person's; the conversation as a whole is model-assisted.
    said = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "assistant", "content": f"Ticket {TICKET} is urgent now."}})
    assert said.status_code == 201 and _assistant(said.json())[-1]["origin"] == "human"
    line = (await researcher.get(f"/api/sft/trajectories/{trajectory['id']}/export")).json()
    assert line["line"]["metadata"]["authorship"] == "model_assisted"

    # Approved and put into a dataset, the version warns about the provider's terms and can be filtered.
    assert (await researcher.put(f"/api/sft/trajectories/{trajectory['id']}/safety", json={"safety_relevant": False})).status_code == 200
    assert (await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/submit", json={})).json()["state"] == "submitted"
    assert (await reviewer.post(f"/api/sft/trajectories/{trajectory['id']}/review/start", json={})).status_code == 200
    decided = await reviewer.post(f"/api/sft/trajectories/{trajectory['id']}/review/decision", json={"decision": "approved", "note": "Checked."})
    assert decided.status_code == 200 and decided.json()["state"] == "approved", decided.text
    assert [item["status"] for item in (await reviewer.get(f"/api/sft/trajectories/{trajectory['id']}/drafts")).json()["items"]] == ["accepted"]
    preview = (await researcher.post("/api/sft/datasets/preview", json={"project_id": project["id"], "recipe": {}})).json()
    warning = next(item for item in preview["warnings"] if item["code"] == "MODEL_ASSISTED_INCLUDED")
    assert warning["models"] == ["Stand-in model (tests)"] and warning["examples"] == 1 and "terms" in warning["message"]
    assert preview["available"]["authorship"] == {"model_assisted": 1}
    only_human = (await researcher.post("/api/sft/datasets/preview", json={"project_id": project["id"], "recipe": {"filters": {"authorship": ["human"]}}})).json()
    assert only_human["counts"]["total"] == 0


# --------------------------------------------------------------------------- edit
async def test_an_edited_draft_is_labelled_edited_and_the_models_text_is_kept_beside_the_authors(researcher, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(researcher, project["id"])
    stub.script(call("set_ticket_priority", RAISE["arguments"], text="I will make it urgent."))
    draft = await _ask(researcher, platform, trajectory["id"])

    # The author reads the ticket first instead of changing it at once. What runs is the author's call.
    changed = {"content": "I will read the ticket first.", "tool_calls": [LOOK]}
    edited = await researcher.post(f"/api/sft/drafts/{draft['id']}/accept", json={"turn": changed})
    assert edited.status_code == 200, edited.text
    turn = _assistant(edited.json())[0]
    assert turn["origin"] == "model_draft_edited" and [item["name"] for item in turn["tool_calls"]] == ["get_ticket"]
    assert await _changes(researcher, trajectory["id"]) == 0  # the model's call never ran
    kept = (await researcher.get(f"/api/sft/drafts/{draft['id']}")).json()
    assert kept["status"] == "edited" and kept["origin"] == {"reply": "model_draft_edited", "thinking": None}
    assert kept["original"] == {"content": "I will make it urgent.", "tool_calls": [RAISE]}
    assert kept["final"] == changed

    # A draft that is accepted as it is and changed afterwards ends the same way, and the record follows the turn.
    stub.script(say(f"Ticket {TICKET} is open."))
    second = await _ask(researcher, platform, trajectory["id"])
    as_it_is = await researcher.post(f"/api/sft/drafts/{second['id']}/accept", json={})
    answer = _assistant(as_it_is.json())[-1]
    assert answer["origin"] == "model_draft"
    reworded = await researcher.patch(f"/api/sft/trajectories/{trajectory['id']}/turns/{answer['id']}", json={"turn": {"content": f"Ticket {TICKET} is still open."}})
    assert reworded.status_code == 200 and _assistant(reworded.json())[-1]["origin"] == "model_draft_edited"
    followed = (await researcher.get(f"/api/sft/drafts/{second['id']}")).json()
    assert followed["status"] == "edited" and followed["original"]["content"] == f"Ticket {TICKET} is open."
    assert followed["final"]["content"] == f"Ticket {TICKET} is still open." and followed["origin"]["reply"] == "model_draft_edited"
    # Typing the model's words back in does not make the text a model draft again, and never a person's.
    back = await researcher.patch(f"/api/sft/trajectories/{trajectory['id']}/turns/{answer['id']}", json={"turn": {"content": f"Ticket {TICKET} is open."}})
    assert _assistant(back.json())[-1]["origin"] == "model_draft_edited"

    # Nothing a request sends can set the label.
    for forged in ({"origin": "human"}, {"thinking_origin": "human"}):
        refused = await researcher.patch(f"/api/sft/trajectories/{trajectory['id']}/turns/{answer['id']}", json={"turn": forged})
        assert refused.status_code == 422, refused.text
    forged_turn = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "user", "content": "Thanks.", "origin": "model_draft"}})
    assert forged_turn.status_code == 422

    # A turn that is deleted leaves its draft on record as removed.
    deleted = await researcher.delete(f"/api/sft/trajectories/{trajectory['id']}/turns/{answer['id']}", params={"revision": back.json()["revision"]})
    assert deleted.status_code == 200, deleted.text
    history = (await researcher.get(f"/api/sft/trajectories/{trajectory['id']}/drafts")).json()["items"]
    assert [(item["status"], item["turn_id"] is None) for item in history] == [("removed", True), ("edited", False)]
    assert history[0]["original"]["content"] == f"Ticket {TICKET} is open."


# --------------------------------------------------------------------------- reject
async def test_a_rejected_draft_leaves_nothing_in_the_conversation(researcher, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(researcher, project["id"])
    stub.script(call("set_ticket_priority", RAISE["arguments"], text="I will make it urgent."))
    draft = await _ask(researcher, platform, trajectory["id"])

    rejected = await researcher.post(f"/api/sft/drafts/{draft['id']}/reject", json={"reason": "It should read the ticket first."})
    assert rejected.status_code == 200, rejected.text
    after = rejected.json()
    assert [turn["role"] for turn in after["turns"]] == ["user"] and after["authorship"] == "human"
    assert after["drafting"]["open"] is None and after["drafting"]["can_request"] is True and after["drafting"]["turns"] == {}
    assert await _changes(researcher, trajectory["id"]) == 0
    kept = (await researcher.get(f"/api/sft/drafts/{draft['id']}")).json()
    assert kept["status"] == "rejected" and kept["final"] is None and kept["origin"] is None and kept["turn_id"] is None
    assert kept["original"] == {"content": "I will make it urgent.", "tool_calls": [RAISE]} and kept["reason"] == "It should read the ticket first."
    for again in ("accept", "reject"):
        assert (await researcher.post(f"/api/sft/drafts/{draft['id']}/{again}", json={})).status_code == 409

    # What the author writes instead is a person's, and so is the conversation.
    written = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "assistant", "content": "", "tool_calls": [LOOK]}})
    assert written.status_code == 201 and _assistant(written.json())[0]["origin"] == "human" and written.json()["authorship"] == "human"
    line = (await researcher.get(f"/api/sft/trajectories/{trajectory['id']}/export")).json()
    assert line["line"]["metadata"]["authorship"] == "human"


# --------------------------------------------------------------------------- thinking mode
async def test_in_thinking_mode_the_thinking_has_its_own_label(researcher, platform, stub, model_id):
    project = await _project(researcher, model_id, thinking_mode=True)
    trajectory = await _start(researcher, project["id"])

    # 1. Accepted as it is: both parts are the model's.
    stub.script(call("get_ticket", LOOK["arguments"], text="<thinking>The user names a ticket. I read it before I change it.</thinking>I will read it first."))
    first = await _ask(researcher, platform, trajectory["id"])
    assert stub.requests[-1]["messages"][0]["content"] == trajectory["system_message"] + drafting.THINKING_NOTE
    assert first["original"] == {"content": "I will read it first.", "thinking": "The user names a ticket. I read it before I change it.", "tool_calls": [LOOK]}
    taken = (await researcher.post(f"/api/sft/drafts/{first['id']}/accept", json={})).json()
    turn = _assistant(taken)[0]
    assert (turn["origin"], turn["thinking_origin"]) == ("model_draft", "model_draft")
    assert turn["thinking"] == "The user names a ticket. I read it before I change it."

    # 2. Only the thinking is changed: the reply stays the model's, the thinking is an edited draft.
    stub.script(call("set_ticket_priority", RAISE["arguments"], text="<thinking>It is open. I raise it.</thinking>"))
    second = await _ask(researcher, platform, trajectory["id"])
    # The model is shown the earlier thinking in the form it is asked to write.
    assert stub.requests[-1]["messages"][2]["content"].startswith("<thinking>\nThe user names a ticket.")
    better = {"content": "", "thinking": "The ticket is open and the user asked for urgent, so I raise it.", "tool_calls": [RAISE]}
    taken = (await researcher.post(f"/api/sft/drafts/{second['id']}/accept", json={"turn": better})).json()
    turn = _assistant(taken)[1]
    assert (turn["origin"], turn["thinking_origin"]) == ("model_draft", "model_draft_edited")
    assert (await researcher.get(f"/api/sft/drafts/{second['id']}")).json()["status"] == "edited"

    # 3. The model wrote no thinking: the draft cannot be accepted as it is, and what the author adds is the author's.
    stub.script(say(f"Ticket {TICKET} is urgent now."))
    third = await _ask(researcher, platform, trajectory["id"])
    assert third["original"] == {"content": f"Ticket {TICKET} is urgent now.", "thinking": "", "tool_calls": []}
    bare = await researcher.post(f"/api/sft/drafts/{third['id']}/accept", json={})
    assert bare.status_code == 422 and _code(bare) == "THINKING_REQUIRED"
    assert (await researcher.get(f"/api/sft/drafts/{third['id']}")).json()["status"] == "ready"  # still to be decided
    done = {"content": f"Ticket {TICKET} is urgent now.", "thinking": "The change went through, so I tell the user.", "tool_calls": []}
    taken = (await researcher.post(f"/api/sft/drafts/{third['id']}/accept", json={"turn": done})).json()
    turn = _assistant(taken)[2]
    assert (turn["origin"], turn["thinking_origin"]) == ("model_draft", "human")
    record = (await researcher.get(f"/api/sft/drafts/{third['id']}")).json()
    assert record["status"] == "edited" and record["origin"] == {"reply": "model_draft", "thinking": "human"}

    # Changing the first turn's thinking later moves its label, and only its label.
    first_turn = _assistant(taken)[0]
    rethought = await researcher.patch(f"/api/sft/trajectories/{trajectory['id']}/turns/{first_turn['id']}", json={"turn": {"thinking": "I read the ticket before I change it."}})
    assert rethought.status_code == 200, rethought.text
    turn = _assistant(rethought.json())[0]
    assert (turn["origin"], turn["thinking_origin"]) == ("model_draft", "model_draft_edited")


async def test_without_thinking_mode_a_draft_carries_no_thinking(researcher, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(researcher, project["id"])
    stub.script(say("<think>What does the user want? Something about a ticket.</think>Which priority should it get?"))
    draft = await _ask(researcher, platform, trajectory["id"])
    assert stub.requests[-1]["messages"][0]["content"] == trajectory["system_message"]  # nothing added
    assert draft["original"] == {"content": "Which priority should it get?", "tool_calls": []}
    with_thinking = await researcher.post(f"/api/sft/drafts/{draft['id']}/accept", json={"turn": {"content": "Which priority?", "thinking": "Smuggled in."}})
    assert with_thinking.status_code == 422 and _code(with_thinking) == "THINKING_NOT_USED"
    taken = (await researcher.post(f"/api/sft/drafts/{draft['id']}/accept", json={})).json()
    assert "thinking" not in _assistant(taken)[0] and "thinking_origin" not in _assistant(taken)[0]


# --------------------------------------------------------------------------- what can go wrong
async def test_one_draft_at_a_time_for_the_conversation_as_it_is(researcher, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(researcher, project["id"])
    stub.script(call("get_ticket", LOOK["arguments"]))
    draft = await _ask(researcher, platform, trajectory["id"])
    second = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})
    assert second.status_code == 409 and _code(second) == "DRAFT_PENDING" and second.json()["error"]["details"]["draft_id"] == draft["id"]

    # The author goes on by hand: the draft answers a conversation that is no longer there.
    by_hand = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "assistant", "content": "", "tool_calls": [LOOK]}})
    assert by_hand.status_code == 201 and by_hand.json()["drafting"]["open"]["stale"] is True
    late = await researcher.post(f"/api/sft/drafts/{draft['id']}/accept", json={})
    assert late.status_code == 409 and _code(late) == "DRAFT_STALE"
    assert (await researcher.post(f"/api/sft/drafts/{draft['id']}/reject", json={})).status_code == 200

    # After the assistant answered, the next turn is the user's: there is nothing for a model to draft.
    await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "assistant", "content": "It is open."}})
    nothing = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})
    assert nothing.status_code == 409 and _code(nothing) == "NOTHING_TO_ANSWER"
    assert len(stub.requests) == 1


async def test_a_failed_or_stopped_draft_does_not_block_the_next_one(researcher, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(researcher, project["id"])

    stub.script(fail(400, "the model refused"))
    failed = await _ask(researcher, platform, trajectory["id"])
    assert failed["status"] == "failed" and failed["error"]["kind"] == "model_error" and failed["original"] is None
    stub.script(say("   "))
    empty = await _ask(researcher, platform, trajectory["id"])
    assert empty["status"] == "failed" and empty["error"]["kind"] == "empty"
    assert (await _read(researcher, trajectory["id"]))["drafting"]["can_request"] is True

    # Stopped while the model is still writing: whatever it answers afterwards is ignored.
    stub.hold()
    stub.script(call("set_ticket_priority", RAISE["arguments"]))
    asked = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})
    assert asked.status_code == 202
    for _ in range(200):
        if (await researcher.get(f"/api/sft/drafts/{asked.json()['id']}")).json()["status"] == "running" and stub.waiting.is_set():
            break
        await asyncio.sleep(0.05)
    stopped = await researcher.post(f"/api/sft/drafts/{asked.json()['id']}/reject", json={})
    assert stopped.status_code == 200
    stub.release()
    await drain(platform)
    record = (await researcher.get(f"/api/sft/drafts/{asked.json()['id']}")).json()
    assert record["status"] == "cancelled" and record["original"] is None
    assert [turn["role"] for turn in (await _read(researcher, trajectory["id"]))["turns"]] == ["user"]
    assert await _changes(researcher, trajectory["id"]) == 0

    stub.script(call("get_ticket", LOOK["arguments"]))
    assert (await _ask(researcher, platform, trajectory["id"]))["status"] == "ready"


async def test_drafts_follow_the_access_to_their_trajectory(researcher, admin, annotator, annotator2, viewer, reviewer, platform, stub, model_id):
    project = await _project(researcher, model_id)
    trajectory = await _start(annotator, project["id"])
    assert trajectory["drafting"]["can_request"] is True  # an annotator may ask, in a project that allows it

    for stranger in (annotator2, researcher):
        assert (await stranger.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})).status_code == 403
    assert (await viewer.post(f"/api/sft/trajectories/{trajectory['id']}/drafts", json={})).status_code == 403
    stub.script(call("get_ticket", LOOK["arguments"]))
    draft = await _ask(annotator, platform, trajectory["id"])
    assert draft["status"] == "ready" and draft["requested_by"] == "Annotator"

    assert (await annotator2.get(f"/api/sft/drafts/{draft['id']}")).status_code == 403
    assert (await annotator2.get(f"/api/sft/trajectories/{trajectory['id']}/drafts")).status_code == 403
    for stranger in (annotator2, researcher, reviewer):
        assert (await stranger.post(f"/api/sft/drafts/{draft['id']}/accept", json={})).status_code == 403
    for stranger in (annotator2, researcher, reviewer, viewer):
        assert (await stranger.post(f"/api/sft/drafts/{draft['id']}/reject", json={})).status_code == 403
    assert (await reviewer.get(f"/api/sft/drafts/{draft['id']}")).json()["status"] == "ready"  # readers read
    assert (await viewer.get(f"/api/sft/trajectories/{trajectory['id']}/drafts")).json()["items"][0]["id"] == draft["id"]

    # Nothing about the model's configuration is in what an author receives.
    text = str(draft) + str((await _read(annotator, trajectory["id"]))["drafting"])
    assert stub.url not in text and "endpoint" not in text and "api_key" not in text

    assert (await admin.post(f"/api/sft/drafts/{draft['id']}/accept", json={})).status_code == 200  # administrators can do everything

    # Deleting the trajectory deletes its drafts with it.
    assert (await admin.delete(f"/api/sft/trajectories/{trajectory['id']}")).status_code == 204
    assert (await admin.get(f"/api/sft/drafts/{draft['id']}")).status_code == 404
