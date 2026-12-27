"""Chat sessions: settings, conversation over several messages, database copy, resets (D-69)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
from platform_fixtures import drain
from rlgym_platform.chat_mgmt import execute as chat_execute
from rlgym_platform.chat_mgmt import service as chat
from rlgym_platform.chat_mgmt.execute import reap_stale_chats
from rlgym_platform.context import PlatformContext
from rlgym_platform.db import utcnow
from rlgym_platform.db_mgmt.maintenance import cleanup_expired
from rlgym_platform.model_mgmt.service import LOCAL_CONTEXT_WINDOW
from rlgym_platform.models import ChatMessage, ChatSession
from sqlalchemy import select
from stub_model import StubModel, call, calls, fail, say, stub_model_body

RAISE = ("set_ticket_priority", {"ticket_id": "T-1042", "priority": "urgent"})


@pytest.fixture
def stub() -> AsyncIterator[StubModel]:
    with StubModel() as model:
        yield model


@pytest.fixture
async def model_id(researcher: httpx.AsyncClient, stub: StubModel) -> str:
    created = await researcher.post("/api/models", json=stub_model_body(stub))
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def _create(client: httpx.AsyncClient, model_id: str, *, message: str | None = None, name: str = "", **settings: Any) -> dict[str, Any]:
    body = {"name": name, "message": message, "settings": {"model_id": model_id, "gym": {"id": "helpdesk"}, **settings}}
    response = await client.post("/api/chat/sessions", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _send(client: httpx.AsyncClient, platform: PlatformContext, session_id: str, text: str) -> dict[str, Any]:
    response = await client.post(f"/api/chat/sessions/{session_id}/messages", json={"content": text})
    assert response.status_code == 202, response.text
    await drain(platform)
    return (await client.get(f"/api/chat/sessions/{session_id}")).json()


async def _events(client: httpx.AsyncClient, session_id: str) -> list[dict[str, Any]]:
    return (await client.get(f"/api/chat/sessions/{session_id}/events")).json()["items"]


async def _changes(client: httpx.AsyncClient, session: dict[str, Any]) -> int:
    return (await client.get(f"/api/envs/{session['instance_id']}/diff")).json()["summary"]["total_changes"]


async def test_a_follow_up_continues_the_conversation_and_the_database(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(call(*RAISE, text="On it."), say("T-1042 is urgent now."))
    session = await _create(researcher, model_id, message="Make T-1042 urgent.\nThanks")
    assert session["status"] == "queued" and session["name"] == "Make T-1042 urgent." and session["can_change"] is True
    # Nothing was said about the instructions or the database: the gym's own text and its default database.
    assert "support" in session["settings"]["system_message"].lower()
    assert session["settings"]["initial_state"] == {"type": "seed_database", "seed_id": "default", "snapshot_id": None, "database_id": None, "run_id": None}
    await drain(platform)

    first = (await researcher.get(f"/api/chat/sessions/{session['id']}")).json()
    assert first["status"] == "idle" and first["last_turn"]["status"] == "answered"
    assert (first["turns"], first["steps"], first["tool_calls"]) == (1, 2, 1)
    assert first["tokens_in"] > 0 and first["estimated_cost"] > 0 and first["context_tokens"] > 0
    changed = await _changes(researcher, first)
    assert changed >= 1

    stub.script(call("get_ticket", {"ticket_id": "T-1042"}), say("Yes, it is still urgent."))
    second = await _send(researcher, platform, session["id"], "Is it still urgent?")
    assert (second["turns"], second["steps"], second["tool_calls"]) == (2, 4, 2)
    assert second["instance_id"] == first["instance_id"] and await _changes(researcher, second) == changed

    # The second request carries the whole conversation, in order, with the results of the tools.
    sent = stub.requests[-2]["messages"]
    assert [message["role"] for message in sent] == ["system", "user", "assistant", "tool", "assistant", "user"]
    assert sent[1]["content"].startswith("Make T-1042 urgent.") and sent[-1]["content"] == "Is it still urgent?"
    assert json.loads(sent[3]["content"])["ok"] is True
    assert "The person may write again" in sent[0]["content"] and "# Who you are" in sent[0]["content"]
    # The follow-up saw what the first message had changed.
    assert json.loads(stub.requests[-1]["messages"][-1]["content"])["data"]["ticket"]["priority"] == "urgent"

    events = await _events(researcher, session["id"])
    assert [event["seq"] for event in events] == list(range(1, len(events) + 1))
    assert [(event["turn"], event["type"]) for event in events] == [
        (1, "user_message"), (1, "system_event"), (1, "agent_message"), (1, "tool_call"), (1, "tool_result"), (1, "agent_message"),
        (2, "user_message"), (2, "system_event"), (2, "agent_message"), (2, "tool_call"), (2, "tool_result"), (2, "agent_message"),
    ]  # fmt: skip
    assert events[1]["data"]["system_message"] == sent[0]["content"] and "get_ticket" in events[1]["data"]["tools"]
    assert events[4]["data"]["step_changes"]["total_changes"] >= 1
    # Reading the ticket in the second answer changed nothing, although the database differs from its start.
    assert events[10]["data"]["step_changes"]["total_changes"] == 0 and events[10]["data"]["state_diff"]["total_changes"] >= 1

    seen = (await researcher.get(f"/api/chat/sessions/{session['id']}/context")).json()
    assert seen["system_message"] == sent[0]["content"] and len(seen["tools"]) == 20
    assert [message["role"] for message in seen["messages"]] == ["user", "assistant", "tool", "assistant"] * 2
    exported = (await researcher.get(f"/api/chat/sessions/{session['id']}/export")).json()
    assert len(exported["events"]) == len(events) and exported["session"]["id"] == session["id"]


async def test_resetting_the_database_the_settings_and_the_conversation(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(call(*RAISE), say("Done."))
    session = await _create(researcher, model_id, system_message="You are terse.", name="Terse")
    session = await _send(researcher, platform, session["id"], "Make T-1042 urgent.")
    url = f"/api/chat/sessions/{session['id']}"
    assert await _changes(researcher, session) >= 1

    # Settings that only concern the next answer: the conversation goes on.
    settings = {**session["settings"], "system_message": "You are chatty.", "sampling": {"temperature": 0.5, "max_output_tokens": None}}
    changed = (await researcher.patch(url, json={"settings": settings})).json()
    assert changed["settings_changed"] == ["system_message", "sampling"] and changed["turns"] == 1
    stub.script(say("Sure thing!"))
    changed = await _send(researcher, platform, session["id"], "And now?")
    assert stub.requests[-1]["messages"][0]["content"].startswith("You are chatty.") and stub.requests[-1]["temperature"] == 0.5

    # The database alone: the messages stay, the change is gone.
    reset = (await researcher.post(f"{url}/reset", json={"database": True})).json()
    assert reset["turns"] == 2 and await _changes(researcher, reset) == 0
    events = await _events(researcher, session["id"])
    assert events[-1]["status"] == "database_reset" and "settings_changed" in [event["status"] for event in events]

    # The settings alone.
    reset = (await researcher.post(f"{url}/reset", json={"settings": True})).json()
    assert reset["settings"]["system_message"] == "You are terse." and reset["settings_changed"] == [] and reset["turns"] == 2

    # Starting over: messages, trajectory and counters are gone, the settings and the name stay.
    reset = (await researcher.post(f"{url}/reset", json={"database": True, "conversation": True})).json()
    assert reset["name"] == "Terse" and reset["generation"] == 1
    assert (reset["turns"], reset["steps"], reset["tokens_in"], reset["last_turn"], reset["last_seq"]) == (0, 0, 0, None, 0)
    assert await _events(researcher, session["id"]) == []
    stub.script(say("Hello."))
    await _send(researcher, platform, session["id"], "Hello?")
    assert [message["role"] for message in stub.requests[-1]["messages"]] == ["system", "user"]

    nothing = await researcher.post(f"{url}/reset", json={})
    assert nothing.status_code == 422


async def test_another_environment_starts_the_session_over(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    session = await _create(researcher, model_id)
    url = f"/api/chat/sessions/{session['id']}"
    # Without a conversation there is nothing to lose.
    moved = (await researcher.patch(url, json={"settings": {**session["settings"], "episode": {"seed": 7, "initial_time": None}}})).json()
    assert moved["settings"]["episode"]["seed"] == 7 and moved["instance_id"] != session["instance_id"]

    stub.script(say("Hi."))
    moved = await _send(researcher, platform, session["id"], "Hi")
    wanted = {**moved["settings"], "episode": {"seed": 8, "initial_time": None}}
    refused = await researcher.patch(url, json={"settings": wanted})
    assert refused.status_code == 409 and refused.json()["error"]["details"]["code"] == "STARTS_OVER"
    assert (await researcher.get(url)).json()["turns"] == 1
    # The original settings had seed 0: restoring them needs a fresh start as well.
    assert (await researcher.post(f"{url}/reset", json={"settings": True})).status_code == 409
    accepted = (await researcher.patch(url, json={"settings": wanted, "start_over": True})).json()
    assert accepted["turns"] == 0 and accepted["generation"] == 1 and accepted["settings"]["episode"]["seed"] == 8
    restored = (await researcher.post(f"{url}/reset", json={"settings": True, "database": True, "conversation": True})).json()
    assert restored["settings"]["episode"]["seed"] == 0 and restored["settings_changed"] == []


async def test_tools_can_be_taken_away_between_two_messages(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(say("Hello."))
    session = await _create(researcher, model_id)
    await _send(researcher, platform, session["id"], "Hello")
    assert len(stub.requests[-1]["tools"]) == 20
    policy = {"allow_writes": False, "allowed_tools": None, "denied_tools": ["search_kb_articles"], "write_block_mode": "hide"}
    response = await researcher.patch(f"/api/chat/sessions/{session['id']}", json={"settings": {**session["settings"], "tool_policy": policy}})
    assert response.status_code == 200, response.text
    stub.script(call(*RAISE), say("I may not."))
    after = await _send(researcher, platform, session["id"], "Make T-1042 urgent.")
    names = {tool["function"]["name"] for tool in stub.requests[-1]["tools"]}
    assert "get_ticket" in names and not names & {"set_ticket_priority", "search_kb_articles"}
    assert await _changes(researcher, after) == 0
    assert "This conversation is read-only" in stub.requests[-1]["messages"][0]["content"]
    unknown = await researcher.patch(
        f"/api/chat/sessions/{session['id']}", json={"settings": {**session["settings"], "tool_policy": {"allowed_tools": ["no_such_tool"]}}}
    )
    assert unknown.status_code == 422 and "no_such_tool" in unknown.text


async def test_limits_errors_and_going_on(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    limits = {"max_steps": 10, "max_tool_calls": 1, "max_seconds": 60, "max_tokens": 1_000_000}
    session = await _create(researcher, model_id, limits=limits)
    url = f"/api/chat/sessions/{session['id']}"
    assert (await researcher.post(f"{url}/continue")).status_code == 409  # nothing was said yet

    stub.script(calls(("get_ticket", {"ticket_id": "T-1042"}), ("get_ticket", {"ticket_id": "T-1066"})))
    cut = await _send(researcher, platform, session["id"], "Compare T-1042 and T-1066.")
    assert cut["last_turn"]["status"] == "limit" and cut["last_turn"]["reason"] == "max_tool_calls" and cut["tool_calls"] == 1

    # Every tool call in the history has a result, also the one that was never carried out; otherwise providers refuse it.
    stub.script(say("T-1066 was not read."))
    assert (await researcher.post(f"{url}/continue")).status_code == 202
    await drain(platform)
    sent = stub.requests[-1]["messages"]
    assert [message["role"] for message in sent] == ["system", "user", "assistant", "tool", "tool"]
    assert "NOT_EXECUTED" in sent[-1]["content"] and "NOT_EXECUTED" not in sent[-2]["content"]
    done = (await researcher.get(url)).json()
    assert done["last_turn"]["status"] == "answered" and done["turns"] == 1
    assert (await researcher.post(f"{url}/continue")).status_code == 409

    stub.script(fail(400, "this model does not exist"))
    broken = await _send(researcher, platform, session["id"], "Hello?")
    assert broken["status"] == "idle" and broken["last_turn"]["status"] == "error"
    assert "this model does not exist" in broken["last_turn"]["error"]["message"]
    stub.script(say("Back again."))
    await researcher.post(f"{url}/continue")
    await drain(platform)
    assert stub.requests[-1]["messages"][-1]["content"] == "Hello?"


async def test_stopping_an_answer(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    session = await _create(researcher, model_id)
    url = f"/api/chat/sessions/{session['id']}"
    stub.hold()
    stub.script(say("Too late."), say("Second try."))
    await researcher.post(f"{url}/messages", json={"content": "Think for a long time."})
    assert await asyncio.to_thread(stub.waiting.wait, 20)
    running = (await researcher.get(url)).json()
    assert running["status"] == "running"
    for path, body in (("messages", {"content": "And?"}), ("continue", None), ("reset", {"database": True})):
        busy = await researcher.post(f"{url}/{path}", json=body)
        assert busy.status_code == 409 and busy.json()["error"]["details"]["code"] == "BUSY", path
    assert (await researcher.delete(url)).status_code == 409
    assert (await researcher.patch(url, json={"name": "Slow one"})).json()["name"] == "Slow one"  # renaming never waits

    assert (await researcher.post(f"{url}/stop")).json()["stopping"] is True
    await drain(platform)
    stopped = (await researcher.get(url)).json()
    assert stopped["status"] == "idle" and stopped["last_turn"]["status"] == "stopped" and stopped["steps"] == 0
    stub.release()
    assert (await _events(researcher, session["id"]))[-1]["status"] == "stopped"


async def test_empty_replies_are_kept_out_of_the_history(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(say("", finish_reason="length"), say("Better."))
    session = await _create(researcher, model_id)
    await _send(researcher, platform, session["id"], "One")
    await _send(researcher, platform, session["id"], "Two")
    assert [(m["role"], m["content"]) for m in stub.requests[-1]["messages"][1:]] == [("user", "One"), ("user", "Two")]
    first = next(event for event in await _events(researcher, session["id"]) if event["type"] == "agent_message")
    assert first["status"] == "length"  # the page can say that the reply was cut off


async def test_provider_data_goes_back_only_to_the_model_that_wrote_it(platform: PlatformContext, researcher: httpx.AsyncClient, model_id: str):
    session = await _create(researcher, model_id)
    async with platform.session() as db:
        db.add(ChatMessage(session_id=session["id"], position=1, turn=1, role="user", payload={"role": "user", "content": "Hi"}))
        payload = {"role": "assistant", "content": "Hello", "provider_state": {"opaque-blob": "abc"}}
        db.add(ChatMessage(session_id=session["id"], position=2, turn=1, role="assistant", model_label="anthropic/one", payload=payload))
    async with platform.sessions() as db:
        assert (await chat.history(db, session["id"], "anthropic/one"))[1].provider_state == {"opaque-blob": "abc"}
        assert (await chat.history(db, session["id"], "anthropic/two"))[1].provider_state is None
    seen = (await researcher.get(f"/api/chat/sessions/{session['id']}/context")).text
    assert "Hello" in seen and "opaque-blob" not in seen


async def test_only_the_owner_changes_a_session(client_factory: Any, researcher: httpx.AsyncClient, admin: httpx.AsyncClient, viewer: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    session = await _create(admin, model_id, name="The administrator's")
    url = f"/api/chat/sessions/{session['id']}"
    # Everybody may look, and take the settings over into a session of their own.
    for client in (researcher, viewer):
        shown = (await client.get(url)).json()
        assert shown["can_change"] is False and (await client.get(f"{url}/events")).status_code == 200
        assert (await client.get("/api/chat/sessions")).json()["items"] == []
        assert [item["id"] for item in (await client.get("/api/chat/sessions", params={"mine": False})).json()["items"]] == [session["id"]]
    for method, path, body in (("POST", "/messages", {"content": "Hi"}), ("PATCH", "", {"name": "Mine"}), ("POST", "/reset", {"database": True}), ("DELETE", "", None)):
        assert (await researcher.request(method, url + path, json=body)).status_code == 403, path
        assert (await viewer.request(method, url + path, json=body)).status_code == 403, path
    copy = (await researcher.post(f"{url}/duplicate")).json()
    assert copy["can_change"] is True and copy["name"] == "The administrator's (copy)" and copy["instance_id"] != session["instance_id"]
    # An administrator may change other people's sessions.
    assert (await admin.patch(f"/api/chat/sessions/{copy['id']}", json={"name": "Checked"})).status_code == 200
    assert (await viewer.post(f"{url}/duplicate")).status_code == 403


async def test_what_cannot_be_chatted_with(researcher: httpx.AsyncClient, scripted_model_id: str, model_id: str):
    async def refused(**settings: Any) -> str:
        body = {"settings": {"model_id": model_id, "gym": {"id": "helpdesk"}, **settings}}
        response = await researcher.post("/api/chat/sessions", json=body)
        assert response.status_code in (404, 422), response.text
        return response.text

    assert "replays golden solutions" in await refused(model_id=scripted_model_id)
    assert "no longer exists" in await refused(model_id="01ABCDEFGHJKMNPQRSTVWXYZ00")
    assert "no seed database" in await refused(initial_state={"type": "seed_database", "seed_id": "nope"})
    assert "acting_principal_override" in await refused(acting_principal_override={"user_ref": "nonsense"})
    assert "limits.max_steps" in await refused(limits={"max_steps": 0})
    assert "colour" in await refused(colour="blue")
    assert (await researcher.get("/api/chat/sessions")).json()["items"] == []
    session = await _create(researcher, model_id)
    for text in ("", "   \n"):
        assert (await researcher.post(f"/api/chat/sessions/{session['id']}/messages", json={"content": text})).status_code == 422


async def test_deleting_a_session_removes_its_database_copy(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(say("Hi."))
    session = await _create(researcher, model_id)
    await _send(researcher, platform, session["id"], "Hi")
    copy = session["instance_id"]
    assert platform.envs.exists(copy)
    # The copy is not offered as an instance to play with, and nobody can change it behind the session's back.
    assert copy not in {item["id"] for item in (await researcher.get("/api/envs")).json()["items"]}
    step = await researcher.post(f"/api/envs/{copy}/step", json={"action": {"tool_name": RAISE[0], "arguments": RAISE[1]}})
    assert step.status_code == 409 and "chat session" in step.json()["error"]["message"]
    # Weeks later it is still there; the Tool Explorer's copies would be gone.
    await cleanup_expired(platform, now=utcnow() + timedelta(days=60))
    assert platform.envs.exists(copy)

    assert (await researcher.delete(f"/api/chat/sessions/{session['id']}")).status_code == 204
    assert not platform.envs.exists(copy)
    assert (await researcher.get(f"/api/chat/sessions/{session['id']}")).status_code == 404
    async with platform.sessions() as db:
        assert (await db.scalars(select(ChatMessage).where(ChatMessage.session_id == session["id"]))).all() == []


async def test_a_missing_copy_is_explained_and_made_again(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    session = await _create(researcher, model_id)
    platform.envs.delete(session["instance_id"])
    url = f"/api/chat/sessions/{session['id']}"
    assert any("Reset the database" in problem for problem in (await researcher.get(url)).json()["problems"])
    failed = await _send(researcher, platform, session["id"], "Hi")
    assert failed["last_turn"]["status"] == "error" and "Reset the database" in failed["last_turn"]["error"]["message"]
    assert stub.requests == []
    reset = (await researcher.post(f"{url}/reset", json={"database": True})).json()
    assert reset["problems"] == []
    stub.script(say("Hi."))
    await researcher.post(f"{url}/continue")
    await drain(platform)
    assert (await researcher.get(url)).json()["last_turn"]["status"] == "answered"


async def test_a_lost_worker_does_not_block_the_session(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    session = await _create(researcher, model_id)
    async with platform.session() as db:
        row = await db.get(ChatSession, session["id"])
        assert row is not None
        row.status, row.turns, row.heartbeat_at = "running", 1, utcnow()
        # The worker died between asking for a tool and storing its result.
        db.add(ChatMessage(session_id=row.id, position=1, turn=1, role="user", payload={"role": "user", "content": "Hi"}))
        asked = {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "name": "get_ticket", "arguments": {"ticket_id": "T-1042"}}]}
        db.add(ChatMessage(session_id=row.id, position=2, turn=1, role="assistant", payload=asked))
    assert await reap_stale_chats(platform) == []
    assert await reap_stale_chats(platform, now=utcnow() + timedelta(minutes=10)) == [session["id"]]
    freed = (await researcher.get(f"/api/chat/sessions/{session['id']}")).json()
    assert freed["status"] == "idle" and freed["last_turn"]["error"]["kind"] == "worker_lost"
    stub.script(say("Here I am."))
    await researcher.post(f"/api/chat/sessions/{session['id']}/continue")
    await drain(platform)
    assert [message["role"] for message in stub.requests[-1]["messages"]] == ["system", "user", "assistant", "tool"]


async def test_the_live_stream_replays_and_ends(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(call("get_ticket", {"ticket_id": "T-1042"}), say("Read."))
    session = await _create(researcher, model_id)
    await _send(researcher, platform, session["id"], "Read T-1042.")

    async def read(after: int) -> tuple[list[int], list[str]]:
        body = (await researcher.get(f"/api/chat/sessions/{session['id']}/stream", params={"after": after})).text
        blocks = [dict(line.split(": ", 1) for line in block.splitlines() if ": " in line and not line.startswith(":")) for block in body.split("\n\n")]
        return [int(b["id"]) for b in blocks if "id" in b], [b["event"] for b in blocks if "event" in b]

    ids, names = await read(0)
    assert ids == [1, 2, 3, 4, 5, 6] and names[-1] == "end" and "status" in names
    assert (await read(4))[0] == [5, 6]


async def test_local_models_never_load_with_an_unlimited_context(researcher: httpx.AsyncClient, platform: PlatformContext):
    body = {"display_name": "Local", "provider": "ollama", "model_identifier": "some-model"}
    local = (await researcher.post("/api/models", json=body)).json()
    session = await _create(researcher, local["id"])  # creating a session calls no model
    assert session["settings"]["context_window"] is None and session["context_window"] == LOCAL_CONTEXT_WINDOW
    small = {**session["settings"], "context_window": 4096}
    changed = (await researcher.patch(f"/api/chat/sessions/{session['id']}", json={"settings": small})).json()
    assert changed["context_window"] == 4096


async def test_more_tools_than_the_provider_accepts(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str, monkeypatch: pytest.MonkeyPatch):
    """OpenAI takes at most 128 tool definitions; here the stand-in is given a limit of five (Helpdesk offers 20)."""
    real = chat_execute.fit_to_tools

    def limited(adapter: Any, count: int) -> Any:
        adapter.native_tool_limit = 5
        return real(adapter, count)

    monkeypatch.setattr(chat_execute, "fit_to_tools", limited)

    # All 20 tools: the provider is given one function, and the model reaches a tool through it.
    session = await _create(researcher, model_id)
    stub.script(call("call_tool", {"name": RAISE[0], "arguments": RAISE[1]}), say("T-1042 is urgent now."))
    answered = await _send(researcher, platform, session["id"], "Raise T-1042 to urgent.")
    assert answered["last_turn"]["status"] == "answered", answered["last_turn"]
    first, second = stub.requests[-2], stub.requests[-1]
    assert [tool["function"]["name"] for tool in first["tools"]] == ["call_tool"]
    assert len(first["tools"][0]["function"]["parameters"]["properties"]["name"]["enum"]) == 20
    assert "### get_ticket" in first["messages"][0]["content"] and "`call_tool`" in first["messages"][0]["content"]
    assert second["messages"][-2]["tool_calls"][0]["function"]["name"] == "call_tool"  # the provider sees the call it made
    assert json.loads(second["messages"][-1]["content"])["ok"] is True

    # The platform recorded an ordinary call of the tool, and the database changed.
    events = await _events(researcher, session["id"])
    assert [event["tool_name"] for event in events if event["type"] == "tool_call"] == ["set_ticket_priority"]
    assert await _changes(researcher, answered) > 0
    started = next(event for event in events if event["type"] == "system_event" and event["status"] == "started")
    assert started["data"]["tool_mode"] == "native" and "at most 5 tool definitions" in started["data"]["tool_mode_note"]
    assert "Note:" in started["content"]

    # With five tools chosen the same model gets them one by one, as usual.
    five = ["get_ticket", "search_tickets", "set_ticket_priority", "add_internal_note", "get_customer"]
    chosen = await _create(researcher, model_id, tool_policy={"allowed_tools": five})
    stub.script(say("Hello."))
    assert (await _send(researcher, platform, chosen["id"], "Hello"))["last_turn"]["status"] == "answered"
    assert {tool["function"]["name"] for tool in stub.requests[-1]["tools"]} == set(five)
