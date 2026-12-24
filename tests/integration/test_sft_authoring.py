"""SFT authoring, phase 1: projects, trajectories written with real tool calls, replay, the author's view."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import jsonschema
from platform_fixtures import EASY_TASK
from rlgym_platform.context import PlatformContext
from rlgym_platform.db import utcnow
from rlgym_platform.models import EnvInstance, SftTrajectory
from sqlalchemy import select

TICKET = "T-1042"
LOOK = {"name": "get_ticket", "arguments": {"ticket_id": TICKET}}
RAISE = {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": "urgent"}}
LOWER = {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": "low"}}
BROKEN = {"name": "set_ticket_priority", "arguments": {"ticket_id": "T-0000", "priority": "urgent"}}

#: Nothing of this may appear anywhere in what an author receives.
HIDDEN_KEYS = {
    "instance_id",
    "state_diff",
    "step_changes",
    "verifiers",
    "oracle_solution",
    "success_criteria",
    "initial_state_hash",
    "package_hash",
    "events",
    "gym_bugs",
}


async def _project(client: httpx.AsyncClient, **fields: Any) -> dict[str, Any]:
    response = await client.post("/api/sft/projects", json={"name": "Helpdesk conversations", **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _trajectory(client: httpx.AsyncClient, project_id: str, **fields: Any) -> dict[str, Any]:
    body = {"project_id": project_id, "settings": {"gym": {"id": "helpdesk"}}, "first_message": f"Please look at ticket {TICKET}.", **fields}
    response = await client.post("/api/sft/trajectories", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _say(client: httpx.AsyncClient, trajectory: dict[str, Any], *calls: dict[str, Any], text: str = "", **more: Any) -> dict[str, Any]:
    turn = {"role": "assistant", "content": text, "tool_calls": list(calls), **more}
    response = await client.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": turn})
    assert response.status_code == 201, response.text
    return response.json()


def _results(trajectory: dict[str, Any]) -> list[dict[str, Any]]:
    return [turn for turn in trajectory["turns"] if turn["role"] == "tool"]


def _keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {key for item in value.values() for key in _keys(item)}
    if isinstance(value, list):
        return {key for item in value for key in _keys(item)}
    return set()


async def _row(platform: PlatformContext, trajectory_id: str) -> SftTrajectory:
    async with platform.session() as session:
        row = await session.get(SftTrajectory, trajectory_id)
        assert row is not None
        session.expunge(row)
        return row


# --------------------------------------------------------------------------- projects
async def test_projects_hold_the_rules_and_only_their_owner_changes_them(researcher, admin, viewer):
    created = await _project(
        researcher,
        description="Support conversations",
        guidelines="# How to write\n\nBe brief.",
        rubric=[{"id": "accuracy", "label": "Accuracy", "max_score": 5}],
        default_gyms=["helpdesk"],
        review_policy={"solo_mode": True},
    )
    assert created["thinking_mode"] is False and created["thinking_locked"] is False and created["can_manage"] is True
    assert created["trajectories"] == {"total": 0, "by_state": {}}
    assert created["rubric"][0]["id"] == "accuracy" and created["review_policy"] == {"solo_mode": True}

    listed = (await viewer.get("/api/sft/projects")).json()["items"]
    assert [item["id"] for item in listed] == [created["id"]] and listed[0]["can_manage"] is False
    assert (await viewer.post("/api/sft/projects", json={"name": "No"})).status_code == 403

    renamed = await researcher.patch(f"/api/sft/projects/{created['id']}", json={"name": "Support", "thinking_mode": True})
    assert renamed.status_code == 200 and renamed.json()["name"] == "Support" and renamed.json()["thinking_mode"] is True
    assert (await researcher.patch(f"/api/sft/projects/{created['id']}", json={"colour": "red"})).status_code == 422
    assert (await researcher.post("/api/sft/projects", json={"name": "  "})).status_code == 422

    of_admin = await _project(admin, name="Admin's project")
    assert (await researcher.patch(f"/api/sft/projects/{of_admin['id']}", json={"name": "Mine now"})).status_code == 403
    assert (await admin.patch(f"/api/sft/projects/{created['id']}", json={"description": "Checked"})).status_code == 200

    archived = await researcher.post(f"/api/sft/projects/{created['id']}/archive", json={"archived": True})
    assert archived.json()["archived"] is True
    assert [item["id"] for item in (await viewer.get("/api/sft/projects")).json()["items"]] == [of_admin["id"]]
    refused = await researcher.post("/api/sft/trajectories", json={"project_id": created["id"], "settings": {"gym": {"id": "helpdesk"}}})
    assert refused.status_code == 409
    assert (await researcher.delete(f"/api/sft/projects/{created['id']}")).status_code == 204
    assert (await researcher.get(f"/api/sft/projects/{created['id']}")).status_code == 404


async def test_the_thinking_mode_is_fixed_once_a_trajectory_exists(researcher):
    project = await _project(researcher, thinking_mode=True)
    assert (await researcher.patch(f"/api/sft/projects/{project['id']}", json={"thinking_mode": False})).json()["thinking_mode"] is False
    assert (await researcher.patch(f"/api/sft/projects/{project['id']}", json={"thinking_mode": True})).json()["thinking_mode"] is True

    trajectory = await _trajectory(researcher, project["id"])
    assert trajectory["thinking_mode"] is True
    locked = await researcher.patch(f"/api/sft/projects/{project['id']}", json={"thinking_mode": False})
    assert locked.status_code == 409 and locked.json()["error"]["details"]["code"] == "THINKING_MODE_LOCKED"
    after = (await researcher.get(f"/api/sft/projects/{project['id']}")).json()
    assert after["thinking_mode"] is True and after["thinking_locked"] is True and after["trajectories"]["by_state"] == {"draft": 1}
    # The rest of the project can still change, and saying the same mode again is no change.
    assert (await researcher.patch(f"/api/sft/projects/{project['id']}", json={"guidelines": "New", "thinking_mode": True})).status_code == 200
    assert (await researcher.delete(f"/api/sft/projects/{project['id']}")).status_code == 409

    # Every assistant turn needs its thinking, and it is stored apart from the visible text.
    without = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "assistant", "content": "Done."}})
    assert without.status_code == 422 and without.json()["error"]["details"]["code"] == "THINKING_REQUIRED"
    written = await _say(researcher, trajectory, LOOK, thinking="I need the ticket before I can say anything.")
    assistant = written["turns"][1]
    assert assistant["thinking"] == "I need the ticket before I can say anything." and assistant["thinking_origin"] == "human"
    assert assistant["content"] == "" and "thinking" not in written["turns"][0] and "thinking" not in written["turns"][2]
    emptied = await researcher.patch(f"/api/sft/trajectories/{trajectory['id']}/turns/{assistant['id']}", json={"turn": {"thinking": " "}})
    assert emptied.status_code == 422

    plain = await _trajectory(researcher, (await _project(researcher, name="Plain"))["id"])
    refused = await researcher.post(
        f"/api/sft/trajectories/{plain['id']}/turns", json={"turn": {"role": "assistant", "content": "Done.", "thinking": "Hidden"}}
    )
    assert refused.status_code == 422 and refused.json()["error"]["details"]["code"] == "THINKING_NOT_USED"
    stored = await _say(researcher, plain, text="Done.")
    assert all("thinking" not in turn and "thinking_origin" not in turn for turn in stored["turns"])


# --------------------------------------------------------------------------- real calls, saved, replayed
async def test_a_trajectory_with_real_calls_saves_reloads_and_replays_identically(researcher, platform):
    project = await _project(researcher)
    trajectory = await _trajectory(researcher, project["id"], title="Raise the priority")
    assert [turn["role"] for turn in trajectory["turns"]] == ["user"] and trajectory["state"] == "draft" and trajectory["mine"] is True
    assert trajectory["settings"]["initial_state"] == {"type": "seed_database", "seed_id": "default", "snapshot_id": None, "database_id": None, "run_id": None}

    await _say(researcher, trajectory, LOOK, text="Let me look at the ticket.")
    await _say(researcher, trajectory, RAISE, LOOK)
    written = await _say(researcher, trajectory, text="The ticket is urgent now.")
    assert [turn["role"] for turn in written["turns"]] == ["user", "assistant", "tool", "assistant", "tool", "tool", "assistant"]
    first, changed, second = _results(written)
    assert all(result["result"]["ok"] for result in (first, changed, second))
    assert first["tool_name"] == "get_ticket" and TICKET in first["result"]["content"]
    assert '"priority":"urgent"' not in first["result"]["content"] and '"priority":"urgent"' in second["result"]["content"]
    assert written["counts"] == {"turns": 7, "user_turns": 1, "assistant_turns": 3, "tool_calls": 3, "failed_calls": 0, "to_recheck": 0}
    # Each result answers one call of the turn before it.
    assert [call["id"] for call in written["turns"][3]["tool_calls"]] == [changed["tool_call_id"], second["tool_call_id"]]

    # The results are what the environment really returns: the same calls on an instance of the Tool Explorer.
    explorer = (await researcher.post("/api/envs", json={"gym_id": "helpdesk"})).json()["instance"]["id"]
    for result, call in zip((first, changed, second), (LOOK, RAISE, LOOK), strict=True):
        step = await researcher.post(f"/api/envs/{explorer}/step", json={"tool_name": call["name"], "arguments": call["arguments"]})
        assert step.json()["observation"]["text"] == result["result"]["content"]

    # What is stored is what the published contracts describe (schemas/sft_turn and sft_settings).
    schemas = Path(__file__).resolve().parents[2] / "schemas"
    turn_schema = json.loads((schemas / "sft_turn.schema.json").read_text(encoding="utf-8"))
    stored = await _row(platform, trajectory["id"])
    for turn in stored.turns:
        jsonschema.validate(turn, turn_schema)
    jsonschema.validate(stored.settings, json.loads((schemas / "sft_settings.schema.json").read_text(encoding="utf-8")))
    assert stored.turns == written["turns"] and stored.settings == written["settings"]

    # Saved: another request reads the same conversation, and it is in the list.
    reloaded = (await researcher.get(f"/api/sft/trajectories/{trajectory['id']}")).json()
    assert reloaded["turns"] == written["turns"] and reloaded["title"] == "Raise the priority"
    listed = (await researcher.get("/api/sft/trajectories", params={"project_id": project["id"], "mine": True})).json()["items"]
    assert [item["id"] for item in listed] == [trajectory["id"]] and listed[0]["counts"]["tool_calls"] == 3 and "turns" not in listed[0]

    # Replayed from a database that was put back to its start: the same results, nothing to check again.
    replayed = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/replay", json={})
    assert replayed.status_code == 200 and replayed.json()["turns"] == written["turns"]
    assert replayed.json()["revision"] == written["revision"] + 1

    # And from nothing at all: the copy is gone, the next change builds it again from the turns.
    instance_id = (await _row(platform, trajectory["id"])).instance_id
    platform.envs.delete(instance_id)
    assert (await researcher.get(f"/api/sft/trajectories/{trajectory['id']}")).json()["turns"] == written["turns"]
    again = await researcher.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": {"role": "user", "content": "Thank you."}})
    assert again.status_code == 201 and again.json()["turns"][:-1] == written["turns"] and again.json()["counts"]["to_recheck"] == 0
    row = await _row(platform, trajectory["id"])
    assert row.instance_id != instance_id and platform.envs.exists(row.instance_id)


async def test_editing_an_early_turn_replays_and_marks_what_changed(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    await _say(researcher, trajectory, RAISE, text="I raise the priority.")
    written = await _say(researcher, trajectory, LOOK)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    raising, looking = written["turns"][1], written["turns"][3]
    seen = _results(written)[1]
    assert '"priority":"urgent"' in seen["result"]["content"]

    # Only the text of a turn changes: no call runs again and no result is touched.
    reworded = (await researcher.patch(f"{url}/turns/{raising['id']}", json={"turn": {"content": "Raising it."}})).json()
    assert reworded["turns"][1]["content"] == "Raising it." and _results(reworded) == _results(written)

    # The earlier call changes: the later one runs again on the new state and its result is marked.
    edited = await researcher.patch(f"{url}/turns/{raising['id']}", json={"turn": {"tool_calls": [LOWER]}})
    assert edited.status_code == 200, edited.text
    new_call, later = _results(edited.json())
    assert new_call["changed_by_replay"] is False and "previous_result" not in new_call  # a new call has nothing to compare with
    assert later["id"] == seen["id"] and later["changed_by_replay"] is True
    assert '"priority":"low"' in later["result"]["content"] and later["previous_result"] == seen["result"]
    assert edited.json()["counts"]["to_recheck"] == 1

    # A second change before the author has looked: "before" stays what the author last saw.
    again = (await researcher.patch(f"{url}/turns/{raising['id']}", json={"turn": {"tool_calls": [{**RAISE, "arguments": {**RAISE["arguments"], "priority": "high"}}]}})).json()
    assert _results(again)[1]["previous_result"] == seen["result"] and '"priority":"high"' in _results(again)[1]["result"]["content"]
    # Back to what the author saw: nothing is left to check.
    back = (await researcher.patch(f"{url}/turns/{raising['id']}", json={"turn": {"tool_calls": [RAISE]}})).json()
    assert _results(back)[1]["changed_by_replay"] is False and "previous_result" not in _results(back)[1] and back["counts"]["to_recheck"] == 0

    # Moving the look in front of the change: it now sees the ticket as it was.
    moved = await researcher.post(f"{url}/turns/{looking['id']}/move", json={"after": back["turns"][0]["id"]})
    assert moved.status_code == 200, moved.text
    assert [turn["role"] for turn in moved.json()["turns"]] == ["user", "assistant", "tool", "assistant", "tool"]
    assert moved.json()["turns"][1]["id"] == looking["id"]
    early = moved.json()["turns"][2]
    assert early["id"] == seen["id"] and early["changed_by_replay"] is True and '"priority":"urgent"' not in early["result"]["content"]

    # The author confirms the change; a result cannot be "confirmed" for a user turn.
    assert (await researcher.post(f"{url}/acknowledge", json={"turn_id": moved.json()["turns"][0]["id"]})).status_code == 422
    confirmed = (await researcher.post(f"{url}/acknowledge", json={"turn_id": early["id"]})).json()
    assert confirmed["turns"][2]["changed_by_replay"] is False and "previous_result" not in confirmed["turns"][2]
    # The change itself now happens one step later, so the time in its result moved: that is marked as well.
    assert confirmed["counts"]["to_recheck"] == 1 and confirmed["turns"][4]["changed_by_replay"] is True
    confirmed = (await researcher.post(f"{url}/acknowledge", json={})).json()
    assert confirmed["counts"]["to_recheck"] == 0

    # A turn inserted at the top, and a turn deleted: the list keeps its order and the calls run again.
    inserted = await researcher.post(f"{url}/turns", json={"turn": {"role": "assistant", "tool_calls": [LOWER]}, "after": "start"})
    assert [turn["role"] for turn in inserted.json()["turns"]][:2] == ["assistant", "tool"]
    assert '"priority":"low"' in inserted.json()["turns"][4]["result"]["content"] and inserted.json()["turns"][4]["changed_by_replay"] is True
    removed = await researcher.delete(f"{url}/turns/{inserted.json()['turns'][0]['id']}")
    assert removed.status_code == 200 and [turn["id"] for turn in removed.json()["turns"]] == [turn["id"] for turn in confirmed["turns"]]
    assert removed.json()["counts"]["to_recheck"] == 0  # the same result as the one that was confirmed


async def test_settings_decide_the_environment_and_changing_them_runs_the_calls_again(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher, default_system_message="Answer briefly."))["id"])
    written = await _say(researcher, trajectory, RAISE)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    assert written["settings"]["system_message"] == "Answer briefly."  # the project's default

    worded = await researcher.patch(url, json={"settings": {"system_message": "Answer in one sentence."}, "title": "Renamed"})
    assert worded.status_code == 200 and worded.json()["title"] == "Renamed"
    assert "Answer in one sentence." in worded.json()["system_message"] and _results(worded.json()) == _results(written)

    denied = await researcher.patch(url, json={"settings": {"tool_policy": {"denied_tools": ["set_ticket_priority"]}}})
    assert denied.status_code == 200, denied.text
    result = _results(denied.json())[0]
    assert result["result"]["ok"] is False and result["changed_by_replay"] is True and result["previous_result"]["ok"] is True
    assert "set_ticket_priority" not in [tool["name"] for tool in denied.json()["tools"]]

    assert (await researcher.patch(url, json={"settings": {"gym": {"id": "no-such-gym"}}})).status_code == 404
    assert (await researcher.patch(url, json={"settings": {"tool_policy": {"allowed_tools": ["no_such_tool"]}}})).status_code == 422
    assert (await researcher.get(url)).json()["settings"]["tool_policy"]["denied_tools"] == ["set_ticket_priority"]


# --------------------------------------------------------------------------- results come from the platform only
async def test_tool_results_cannot_be_typed_or_changed(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    written = await _say(researcher, trajectory, LOOK)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    assistant, result = written["turns"][1], written["turns"][2]
    forged = {"ok": True, "content": '{"ok": true, "data": {"priority": "urgent"}}'}

    attempts = [
        await researcher.post(f"{url}/turns", json={"turn": {"role": "tool", "content": "made up"}}),
        await researcher.post(f"{url}/turns", json={"turn": {"role": "tool", "tool_call_id": assistant["tool_calls"][0]["id"], "result": forged}}),
        await researcher.post(f"{url}/turns", json={"turn": {"role": "assistant", "content": "x", "result": forged}}),
        await researcher.patch(f"{url}/turns/{result['id']}", json={"turn": {"content": "made up"}}),
        await researcher.patch(f"{url}/turns/{result['id']}", json={"turn": {"result": forged}}),
        await researcher.patch(f"{url}/turns/{assistant['id']}", json={"turn": {"result": forged}}),
    ]
    for attempt in attempts:
        assert attempt.status_code == 422, attempt.text
        assert attempt.json()["error"]["details"]["code"] == "RESULTS_ARE_NOT_TYPED"
    # Nor through a field the turn does not have, or inside a call.
    assert (await researcher.post(f"{url}/turns", json={"turn": {"role": "assistant", "content": "x", "observation": "made up"}})).status_code == 422
    smuggled = {"role": "assistant", "tool_calls": [{**LOOK, "output": forged}]}
    assert (await researcher.post(f"{url}/turns", json={"turn": smuggled})).status_code == 422
    assert (await researcher.post(f"{url}/turns", json={"turn": {"role": "user", "content": "x"}, "result": forged})).status_code == 422
    assert (await researcher.post(f"{url}/turns/{result['id']}/move", json={"after": "start"})).status_code == 422

    assert (await researcher.get(url)).json()["turns"] == written["turns"]


async def test_a_failed_call_is_kept_on_purpose_or_removed(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    written = await _say(researcher, trajectory, BROKEN, LOOK)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    failed, fine = _results(written)
    assert failed["result"]["ok"] is False and failed["result"]["error_code"] and written["counts"]["failed_calls"] == 1

    assert (await researcher.post(f"{url}/turns/{fine['id']}/keep", json={})).status_code == 422  # it did not fail
    kept = (await researcher.post(f"{url}/turns/{failed['id']}/keep", json={})).json()
    assert _results(kept)[0]["kept_error"] is True and _results(kept)[0]["tags"] == ["error_recovery"]
    dropped = (await researcher.post(f"{url}/turns/{failed['id']}/keep", json={"keep": False})).json()
    assert _results(dropped)[0]["kept_error"] is False and _results(dropped)[0]["tags"] == []

    # Removed: the call goes with its result, and what is left runs again.
    removed = (await researcher.delete(f"{url}/turns/{failed['id']}")).json()
    assert [call["name"] for call in removed["turns"][1]["tool_calls"]] == ["get_ticket"] and len(_results(removed)) == 1
    assert _results(removed)[0]["id"] == fine["id"] and removed["counts"]["failed_calls"] == 0
    # The last call of a turn without text: the turn has nothing left to say and goes too.
    emptied = (await researcher.delete(f"{url}/turns/{fine['id']}")).json()
    assert [turn["role"] for turn in emptied["turns"]] == ["user"]


# --------------------------------------------------------------------------- the author's view
async def test_the_author_sees_what_a_model_would_see_and_nothing_else(researcher, admin, viewer, platform):
    project = await _project(researcher, guidelines="Be brief.")
    trajectory = await _trajectory(researcher, project["id"], task_id=EASY_TASK, first_message=None)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    task = (await researcher.get(f"/api/tasks/{EASY_TASK}")).json()
    assert trajectory["task"] == {"id": EASY_TASK, "name": task["name"]}
    assert [(turn["role"], turn["content"]) for turn in trajectory["turns"]] == [("user", task["definition"]["user_prompt"])]

    # What a model call carries: the instructions with the acting user and the clock, and every tool of the gym.
    assert trajectory["system_message"].strip() and trajectory["environment"]["principal"] and trajectory["environment"]["start_time"]
    assert len(trajectory["tools"]) == 20 and {"name", "description", "input_schema", "read_only"} <= set(trajectory["tools"][0])
    assert trajectory["project"] == {
        "id": project["id"],
        "name": project["name"],
        "guidelines": "Be brief.",
        "thinking_mode": False,
        "export_format": "openai",
        "thinking_field": "reasoning_content",
    }

    written = await _say(researcher, trajectory, RAISE, text="Raising it.")
    listing = (await researcher.get("/api/sft/trajectories")).json()
    for payload in (trajectory, written, (await researcher.get(url)).json(), listing, (await viewer.get(url)).json()):
        assert _keys(payload) & HIDDEN_KEYS == set(), _keys(payload) & HIDDEN_KEYS
    row = await _row(platform, trajectory["id"])
    for payload in (written, listing):
        assert row.instance_id not in str(payload) and row.environment["initial_state_hash"] not in str(payload)

    # The copy cannot be reached through the instance routes either, by anybody, and it is in no list.
    instance = f"/api/envs/{row.instance_id}"
    for client in (researcher, admin):
        for path in ("", "/diff", "/state", "/state?table=tickets", "/trajectory", "/tools/get_ticket/samples"):
            assert (await client.get(instance + path)).status_code == 404, path
        assert (await client.post(f"{instance}/step", json={"tool_name": "list_groups", "arguments": {}})).status_code == 404
        assert (await client.post(f"{instance}/reset", json={})).status_code == 404
        assert (await client.post(f"{instance}/snapshot", json={})).status_code == 404
        assert (await client.delete(instance)).status_code == 404
        for query in ({}, {"kind": "sft"}, {"include_runs": True}):
            assert row.instance_id not in str((await client.get("/api/envs", params=query)).json())
    async with platform.session() as session:
        stored = (await session.scalars(select(EnvInstance).where(EnvInstance.id == row.instance_id))).one()
        assert stored.kind == "sft" and stored.status == "active"

    # Looking behind the curtain is a request of its own. When the author does it, the trajectory says so.
    assert written["revealed"] == [] and written["looked_behind"] is False
    assert (await viewer.post(f"{url}/reveal", json={"what": "diff"})).status_code == 403
    by_admin = (await admin.post(f"{url}/reveal", json={"what": "diff"})).json()
    assert by_admin["recorded"] is False and by_admin["data"]["summary"]["total_changes"] >= 1
    assert (await researcher.get(url)).json()["revealed"] == []

    diff = (await researcher.post(f"{url}/reveal", json={"what": "diff"})).json()
    assert diff["recorded"] is True and "tickets" in diff["data"]["summary"]["tables"]
    table = (await researcher.post(f"{url}/reveal", json={"what": "database", "table": "tickets", "page_size": 5})).json()
    assert table["recorded"] is True and table["data"]
    verifiers = (await researcher.post(f"{url}/reveal", json={"what": "verifiers"})).json()
    assert verifiers["data"]["verifiers"] == task["definition"]["verifiers"]
    await researcher.post(f"{url}/reveal", json={"what": "diff"})
    after = (await researcher.get(url)).json()
    assert [(entry["what"], entry["times"]) for entry in after["revealed"]] == [("diff", 2), ("database", 1), ("verifiers", 1)]
    assert after["looked_behind"] is True and after["turns"] == written["turns"] and after["revision"] == written["revision"]
    assert (await researcher.post(f"{url}/reveal", json={"what": "everything"})).status_code == 422

    plain = await _trajectory(researcher, project["id"])
    assert plain["task"] is None
    assert (await researcher.post(f"/api/sft/trajectories/{plain['id']}/reveal", json={"what": "verifiers"})).status_code == 422


# --------------------------------------------------------------------------- drafts
async def test_drafts_are_saved_resumed_and_belong_to_their_author(researcher, admin, viewer, platform):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    url = f"/api/sft/trajectories/{trajectory['id']}"

    composer = {"role": "assistant", "content": "I will ch", "tool_calls": [{"name": "get_ticket", "arguments_text": '{"ticket_id": '}]}
    saved = await researcher.put(f"{url}/composer", json={"composer": composer})
    assert saved.status_code == 200 and saved.json() == {"saved": True, "revision": trajectory["revision"]}
    assert (await researcher.get(url)).json()["composer"] == composer
    assert (await researcher.put(f"{url}/composer", json={"composer": {"content": "x" * 400_000}})).status_code == 422

    # A change that was made on an older copy of the page is refused, not merged.
    written = await _say(researcher, trajectory, LOOK)
    stale = await researcher.post(f"{url}/turns", json={"turn": {"role": "user", "content": "Late"}, "revision": trajectory["revision"]})
    assert stale.status_code == 409 and stale.json()["error"]["details"] == {"code": "STALE", "revision": written["revision"]}
    current = await researcher.post(f"{url}/turns", json={"turn": {"role": "user", "content": "In time"}, "revision": written["revision"]})
    assert current.status_code == 201

    # Viewers read; an administrator may change another person's draft; the author stays the author.
    assert (await viewer.get(url)).json()["can_edit"] is False
    assert (await viewer.post(f"{url}/turns", json={"turn": {"role": "user", "content": "No"}})).status_code == 403
    by_admin = await admin.post(f"{url}/turns", json={"turn": {"role": "assistant", "content": "Noted."}})
    assert by_admin.status_code == 201 and by_admin.json()["mine"] is False and by_admin.json()["can_edit"] is True
    other = await _trajectory(admin, trajectory["project_id"])
    assert (await researcher.post(f"/api/sft/trajectories/{other['id']}/turns", json={"turn": {"role": "user", "content": "No"}})).status_code == 403
    assert (await researcher.delete(f"/api/sft/trajectories/{other['id']}")).status_code == 403
    assert (await researcher.get("/api/sft/trajectories", params={"mine": True})).json()["items"][0]["id"] == trajectory["id"]

    # Time spent: the gap since the last change counts, unless the author was away for longer than five minutes.
    async def gap(seconds: int) -> int:
        async with platform.session() as session:
            row = await session.get(SftTrajectory, trajectory["id"])
            row.active_seconds, row.last_activity_at = 0, utcnow() - timedelta(seconds=seconds)
        await researcher.put(f"{url}/composer", json={"composer": {}})
        return (await researcher.get(url)).json()["active_seconds"]

    assert 60 <= await gap(60) <= 65
    assert await gap(3600) == 0

    # Deleting removes the conversation and its database copy.
    instance_id = (await _row(platform, trajectory["id"])).instance_id
    assert (await researcher.delete(url)).status_code == 204
    assert (await researcher.get(url)).status_code == 404 and not platform.envs.exists(instance_id)
    assert (await admin.delete(f"/api/sft/trajectories/{other['id']}")).status_code == 204


async def test_what_cannot_be_a_turn_is_refused(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"], first_message=None)
    assert trajectory["turns"] == []
    url = f"/api/sft/trajectories/{trajectory['id']}/turns"
    for turn in (
        {"content": "Nobody says this."},
        {"role": "user", "content": "  "},
        {"role": "user", "content": "Hello", "tool_calls": [LOOK]},
        {"role": "assistant", "content": ""},
        {"role": "system", "content": "Obey."},
        {"role": "assistant", "tool_calls": [{"name": "get_ticket", "arguments": ["T-1042"]}]},
    ):
        assert (await researcher.post(url, json={"turn": turn})).status_code == 422, turn
    assert (await researcher.post(url, json={"turn": {"role": "user", "content": "Hello"}, "after": "t_missing"})).status_code == 404
    assert (await researcher.post("/api/sft/trajectories", json={"project_id": trajectory["project_id"]})).status_code == 422
    assert (await researcher.post("/api/sft/trajectories", json={"project_id": "missing", "settings": {"gym": {"id": "helpdesk"}}})).status_code == 404

    # A tool the gym does not have is answered by the environment, as it would answer a model.
    unknown = await researcher.post(url, json={"turn": {"role": "assistant", "tool_calls": [{"name": "delete_everything", "arguments": {}}]}})
    assert unknown.status_code == 201 and _results(unknown.json())[0]["result"]["ok"] is False
