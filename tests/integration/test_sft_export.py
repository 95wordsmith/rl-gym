"""SFT authoring, phase 2: the automatic checks, handing in, thinking mode in the export, both formats."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import jsonschema
from rlgym_platform.context import PlatformContext
from rlgym_platform.models import SftTrajectory, SftVersion
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

TICKET = "T-1042"
LOOK = {"name": "get_ticket", "arguments": {"ticket_id": TICKET}}
RAISE = {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": "urgent"}}
BROKEN = {"name": "set_ticket_priority", "arguments": {"ticket_id": "T-0000", "priority": "urgent"}}
SCHEMAS = Path(__file__).resolve().parents[2] / "schemas"


async def _project(client: httpx.AsyncClient, **fields: Any) -> dict[str, Any]:
    response = await client.post("/api/sft/projects", json={"name": "Helpdesk conversations", **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _trajectory(client: httpx.AsyncClient, project_id: str, **fields: Any) -> dict[str, Any]:
    body = {"project_id": project_id, "settings": {"gym": {"id": "helpdesk"}}, "first_message": f"Please make ticket {TICKET} urgent.", **fields}
    response = await client.post("/api/sft/trajectories", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def _say(client: httpx.AsyncClient, trajectory: dict[str, Any], *calls: dict[str, Any], text: str = "", **more: Any) -> dict[str, Any]:
    turn = {"role": "assistant", "content": text, "tool_calls": list(calls), **more}
    response = await client.post(f"/api/sft/trajectories/{trajectory['id']}/turns", json={"turn": turn})
    assert response.status_code == 201, response.text
    return response.json()


async def _written(client: httpx.AsyncClient, *, thinking: bool, **project: Any) -> dict[str, Any]:
    """A complete conversation: look, change, answer."""
    trajectory = await _trajectory(client, (await _project(client, thinking_mode=thinking, **project))["id"])

    def think(text: str) -> dict[str, str]:
        return {"thinking": text} if thinking else {}

    await _say(client, trajectory, LOOK, **think("I read the ticket before I change it."))
    await _say(client, trajectory, RAISE, **think("It is not urgent yet, so I raise it."))
    await _say(client, trajectory, text=f"Ticket {TICKET} is urgent now.", **think("The change went through."))
    return await _tag(client, trajectory["id"])


#: What a conversation without a safety question is tagged with. A hand-in needs the decision (phase 3).
NOT_RELEVANT = {"safety_relevant": False, "risk_types": [], "expected_behavior": "proceed", "severity": None}
#: Checks with nothing to look at here: no task, no expected behaviour, no planted instruction.
NOT_APPLICABLE = {"verifiers", "safety_order", "safety_refusal", "safety_injection"}


async def _tag(client: httpx.AsyncClient, trajectory_id: str) -> dict[str, Any]:
    response = await client.put(f"/api/sft/trajectories/{trajectory_id}/safety", json={"safety_relevant": False})
    assert response.status_code == 200, response.text
    return response.json()


def _status(report: dict[str, Any]) -> dict[str, str]:
    return {check["id"]: check["status"] for check in report["checks"]}


async def _change_stored(platform: PlatformContext, trajectory_id: str, change: Any) -> None:
    """Write straight into the database - what no request can do - to see that the checks notice."""
    async with platform.session() as session:
        row = await session.get(SftTrajectory, trajectory_id)
        assert row is not None
        turns = json.loads(json.dumps(row.turns))
        change(turns)
        row.turns = turns
        flag_modified(row, "turns")


# --------------------------------------------------------------------------- thinking mode and the hand-in
async def test_with_thinking_mode_on_a_missing_thinking_blocks_the_hand_in(researcher, platform):
    trajectory = await _written(researcher, thinking=True)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    # No request stores an assistant turn without thinking ...
    refused = await researcher.post(f"{url}/turns", json={"turn": {"role": "assistant", "content": "And one more thing."}})
    assert refused.status_code == 422 and refused.json()["error"]["details"]["code"] == "THINKING_REQUIRED"
    # ... and when one is in the database all the same, the check finds it and nothing is handed in.
    second = [turn for turn in trajectory["turns"] if turn["role"] == "assistant"][1]

    def drop(turns: list[dict[str, Any]]) -> None:
        for turn in turns:
            if turn["id"] == second["id"]:
                del turn["thinking"], turn["thinking_origin"]

    await _change_stored(platform, trajectory["id"], drop)
    blocked = await researcher.post(f"{url}/submit", json={})
    assert blocked.status_code == 409, blocked.text
    details = blocked.json()["error"]["details"]
    assert details["code"] == "CHECKS_FAILED" and "Thinking on every assistant turn" in blocked.json()["error"]["message"]
    thinking = next(check for check in details["report"]["checks"] if check["id"] == "thinking")
    assert thinking["status"] == "fail" and thinking["number"] == 5
    assert thinking["findings"] == [{"turn_id": second["id"], "turn": 3, "message": "This assistant turn has no thinking. The project uses thinking mode."}]
    # The line could not be exported either, which the schema check says.
    assert _status(details["report"])["tool_calls"] == "fail" and details["report"]["blocked"] is True
    after = (await researcher.get(url)).json()
    assert after["state"] == "draft" and after["version"] == 0 and after["checks"]["summary"]["fail"] == 2
    export = (await researcher.get(f"{url}/export")).json()
    assert export["valid"] is False and any("reasoning_content" in problem for problem in export["problems"])

    # Written, it goes through: handed in, frozen as version 1, and no longer changeable.
    fixed = await researcher.patch(f"{url}/turns/{second['id']}", json={"turn": {"thinking": "It is not urgent yet, so I raise it."}})
    assert fixed.status_code == 200
    report = (await researcher.post(f"{url}/checks")).json()
    assert set(_status(report).values()) == {"pass"} and sorted({check["number"] for check in report["checks"]}) == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    assert {check["id"] for check in report["checks"] if not check["applicable"]} == NOT_APPLICABLE
    assert report["blocked"] is False and report["needs_reason"] == [] and report["not_built"] == []
    handed_in = await researcher.post(f"{url}/submit", json={"revision": fixed.json()["revision"]})
    assert handed_in.status_code == 200, handed_in.text
    done = handed_in.json()
    assert done["state"] == "submitted" and done["version"] == 1 and done["can_edit"] is False and done["can_withdraw"] is True and done["submitted_at"]
    changed = await researcher.patch(f"{url}/turns/{second['id']}", json={"turn": {"content": "Later."}})
    assert changed.status_code == 409 and changed.json()["error"]["details"]["code"] == "NOT_EDITABLE"
    assert (await researcher.post(f"{url}/checks")).status_code == 409 and (await researcher.post(f"{url}/submit", json={})).status_code == 409

    async with platform.session() as session:
        frozen = (await session.scalars(select(SftVersion).where(SftVersion.trajectory_id == trajectory["id"]))).all()
        row = await session.get(SftTrajectory, trajectory["id"])
        assert [(version.version, version.state) for version in frozen] == [(1, "submitted")]
        assert frozen[0].safety["safety_relevant"] is False and frozen[0].turns == row.turns and frozen[0].checks["summary"] == {"pass": 10, "warning": 0, "fail": 0, "not_applicable": 4}
        assert row.content_hash and len(row.content_hash) == 64 and row.submitted_at is not None
    versions = (await researcher.get(f"{url}/versions")).json()["items"]
    assert [(item["version"], item["state"], item["counts"]["tool_calls"], item["overrides"]) for item in versions] == [(1, "submitted", 2, [])]


async def test_a_handed_in_trajectory_can_be_taken_back_by_its_author_only(researcher, admin, viewer):
    trajectory = await _written(researcher, thinking=False)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    assert (await researcher.post(f"{url}/withdraw", json={})).status_code == 409  # nothing was handed in
    assert (await viewer.post(f"{url}/submit", json={})).status_code == 403 and (await viewer.post(f"{url}/checks")).status_code == 403
    stale = await researcher.post(f"{url}/submit", json={"revision": trajectory["revision"] - 1})
    assert stale.status_code == 409 and stale.json()["error"]["details"]["code"] == "STALE"
    assert (await researcher.post(f"{url}/submit", json={})).json()["state"] == "submitted"
    assert (await viewer.post(f"{url}/withdraw", json={})).status_code == 403

    back = await researcher.post(f"{url}/withdraw", json={})
    assert back.status_code == 200 and back.json()["state"] == "draft" and back.json()["can_edit"] is True and back.json()["submitted_at"] is None
    # Handing in again writes the next version; the first one stays as it was.
    await _say(researcher, trajectory, text="Anything else?")
    twice = await researcher.post(f"{url}/submit", json={})
    assert twice.status_code == 409 and _status(twice.json()["error"]["details"]["report"])["order"] == "fail"  # two assistant turns in a row
    last = (await researcher.get(url)).json()["turns"][-1]
    assert (await researcher.delete(f"{url}/turns/{last['id']}")).status_code == 200
    again = await researcher.post(f"{url}/submit", json={})
    assert again.status_code == 200 and again.json()["version"] == 2
    assert [item["version"] for item in (await viewer.get(f"{url}/versions")).json()["items"]] == [2, 1]
    # An administrator may take it back for the author; somebody else's trajectory is not theirs to hand in.
    assert (await admin.post(f"{url}/withdraw", json={})).json()["state"] == "draft"
    other = await _written(admin, thinking=False, name="Admin's")
    assert (await researcher.post(f"/api/sft/trajectories/{other['id']}/submit", json={})).status_code == 403
    assert (await researcher.post(f"/api/sft/trajectories/{other['id']}/checks")).status_code == 403


async def test_failures_stop_the_hand_in_and_a_warning_needs_a_written_reason(researcher, platform):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    url = f"/api/sft/trajectories/{trajectory['id']}"
    await _tag(researcher, trajectory["id"])
    # No final answer, and a call that failed and is neither kept nor removed.
    written = await _say(researcher, trajectory, BROKEN, LOOK)
    failed = next(turn for turn in written["turns"] if turn["role"] == "tool" and not turn["result"]["ok"])
    first = await researcher.post(f"{url}/submit", json={})
    assert first.status_code == 409 and first.json()["error"]["details"]["code"] == "CHECKS_FAILED"
    report = first.json()["error"]["details"]["report"]
    assert _status(report)["order"] == "fail" and _status(report)["tool_calls"] == "fail"
    finding = next(check for check in report["checks"] if check["id"] == "tool_calls")["findings"][0]
    assert finding["turn_id"] == failed["id"] and finding["turn"] == 2 and "Keep it as an example" in finding["message"]

    # Kept on purpose and answered: what is left is the identifier nobody had seen - a warning.
    assert (await researcher.post(f"{url}/turns/{failed['id']}/keep", json={})).status_code == 200
    await _say(researcher, trajectory, RAISE)
    await _say(researcher, trajectory, text="T-0000 does not exist; T-1042 is urgent now.")
    report = (await researcher.post(f"{url}/checks")).json()
    assert {name: status for name, status in _status(report).items() if status != "pass"} == {"grounding": "warning"}
    grounding = next(check for check in report["checks"] if check["id"] == "grounding")
    assert grounding["heuristic"] is True and "'T-0000'" in grounding["findings"][0]["message"] and report["needs_reason"] == ["grounding"]
    needs = await researcher.post(f"{url}/submit", json={})
    assert needs.status_code == 409 and needs.json()["error"]["details"]["code"] == "REASON_NEEDED" and needs.json()["error"]["details"]["missing"] == ["grounding"]
    assert (await researcher.post(f"{url}/submit", json={"reasons": {"grounding": "ok"}})).status_code == 409  # not a reason
    reason = "The wrong ticket number is the point: the example shows how to recover."
    done = await researcher.post(f"{url}/submit", json={"reasons": {"grounding": reason, "order": "not asked for"}})
    assert done.status_code == 200 and done.json()["state"] == "submitted"
    assert done.json()["overrides"] == [{"check": "grounding", "title": grounding["title"], "reason": reason, "findings": 1, "version": 1}]
    assert (await researcher.get(f"{url}/versions")).json()["items"][0]["overrides"][0]["reason"] == reason

    # A result that is not what the call returns on a fresh copy, and one that changed and was not confirmed.
    assert (await researcher.post(f"{url}/withdraw", json={})).status_code == 200

    def forge(turns: list[dict[str, Any]]) -> None:
        turns[-2]["result"]["content"] = turns[-2]["result"]["content"].replace("urgent", "low")

    await _change_stored(platform, trajectory["id"], forge)
    forged = await researcher.post(f"{url}/submit", json={"reasons": {"grounding": reason}})
    replay = next(check for check in forged.json()["error"]["details"]["report"]["checks"] if check["id"] == "replay")
    assert forged.status_code == 409 and replay["status"] == "fail" and "returns something else on a fresh copy" in replay["findings"][0]["message"]
    replayed = (await researcher.post(f"{url}/replay", json={})).json()
    assert replayed["counts"]["to_recheck"] == 1
    unconfirmed = await researcher.post(f"{url}/submit", json={"reasons": {"grounding": reason}})
    assert "nobody has confirmed" in json.dumps(unconfirmed.json()["error"]["details"]["report"])
    assert (await researcher.post(f"{url}/acknowledge", json={})).status_code == 200
    assert (await researcher.post(f"{url}/submit", json={"reasons": {"grounding": reason}})).json()["version"] == 2


# --------------------------------------------------------------------------- the export
def _validate(line: dict[str, Any], fmt: str, schema: dict[str, Any]) -> None:
    jsonschema.Draft202012Validator(schema).validate(line)
    published = json.loads((SCHEMAS / f"sft_export_{fmt}.schema.json").read_text(encoding="utf-8"))
    assert published == schema, "run: python -m rlgym_platform.cli export-schemas schemas"


async def test_with_thinking_mode_off_no_export_line_holds_the_key(researcher, viewer, platform):
    trajectory = await _written(researcher, thinking=False)
    url = f"/api/sft/trajectories/{trajectory['id']}"
    for fmt in ("openai", "sharegpt"):
        export = (await viewer.get(f"{url}/export", params={"format": fmt})).json()
        assert export["valid"] is True and export["problems"] == [] and export["thinking_mode"] is False and export["thinking_stripped"] is False
        assert export["format"] == fmt and export["thinking_field"] == "reasoning_content" and export["schema_version"] == "1"
        assert "reasoning_content" not in export["text"] and "thinking" not in export["text"].replace('"thinking_mode"', "")
        assert json.loads(export["text"]) == export["line"] and "\n" not in export["text"]
        assert export["line"]["metadata"] == {
            "thinking_mode": False,
            "gym": f"helpdesk@{trajectory['settings']['gym']['version']}",
            "seed_database": trajectory["settings"]["initial_state"]["seed_id"],
            "authorship": "human",
            "review": "not_reviewed",
            "safety": NOT_RELEVANT,
            "project": trajectory["project_id"],
            "task": None,
            "version": 0,
        }
        schema = (await viewer.get("/api/sft/export-schema", params={"format": fmt})).json()
        assert schema["thinking_field"] == "reasoning_content" and schema["schema_version"] == "1"
        _validate(export["line"], fmt, schema["schema"])
        # Another name for the key changes nothing where there is no thinking.
        other = (await viewer.get(f"{url}/export", params={"format": fmt, "thinking_field": "thought"})).json()
        assert other["line"] == export["line"]
    messages = (await researcher.get(f"{url}/export")).json()["line"]["messages"]
    assert [message["role"] for message in messages] == ["system", "user", "assistant", "tool", "assistant", "tool", "assistant"]
    assert all(set(message) <= {"role", "content", "tool_calls", "tool_call_id"} for message in messages)
    assert messages[0]["content"] == (await researcher.get(url)).json()["system_message"] and "support" in messages[0]["content"].lower()
    # Nothing to leave out, and nothing of the hidden state in a line.
    refused = await researcher.get(f"{url}/export", params={"strip_thinking": "true"})
    assert refused.status_code == 422 and refused.json()["error"]["details"]["code"] == "NO_THINKING"
    async with platform.session() as session:
        row = await session.get(SftTrajectory, trajectory["id"])
        text = (await researcher.get(f"{url}/export")).text
        assert row.instance_id not in text and row.environment["package_hash"] not in text and row.environment["initial_state_hash"] not in text


async def test_a_thinking_project_exports_the_thinking_under_its_name_or_without_it(researcher):
    trajectory = await _written(researcher, thinking=True, export_format="sharegpt", thinking_field="thought")
    url = f"/api/sft/trajectories/{trajectory['id']}"
    # The project's own format and name are the default.
    own = (await researcher.get(f"{url}/export")).json()
    assert own["format"] == "sharegpt" and own["thinking_field"] == "thought" and own["valid"] is True
    assert [message["from"] for message in own["line"]["conversations"]] == ["human", "function_call", "observation", "function_call", "observation", "gpt"]
    assert [message.get("thought") for message in own["line"]["conversations"]] == [
        None,
        "I read the ticket before I change it.",
        None,
        "It is not urgent yet, so I raise it.",
        None,
        "The change went through.",
    ]
    assert json.loads(own["line"]["conversations"][1]["value"]) == LOOK and own["line"]["metadata"]["thinking_mode"] is True

    openai = (await researcher.get(f"{url}/export", params={"format": "openai", "thinking_field": "reasoning_content"})).json()
    assistants = [message for message in openai["line"]["messages"] if message["role"] == "assistant"]
    assert [message["reasoning_content"] for message in assistants] == ["I read the ticket before I change it.", "It is not urgent yet, so I raise it.", "The change went through."]
    assert assistants[0]["content"] == "" and assistants[0]["tool_calls"][0] == {
        "id": "call_1",
        "type": "function",
        "function": {"name": "get_ticket", "arguments": json.dumps(LOOK["arguments"], separators=(",", ":"))},
    }
    assert "thought" not in openai["text"]
    for fmt, line in (("openai", openai["line"]), ("sharegpt", (await researcher.get(f"{url}/export", params={"thinking_field": "reasoning_content"})).json()["line"])):
        _validate(line, fmt, (await researcher.get("/api/sft/export-schema", params={"format": fmt})).json()["schema"])

    # Without the thinking: marked, valid, and the key is gone from every message.
    for fmt in ("openai", "sharegpt"):
        stripped = (await researcher.get(f"{url}/export", params={"format": fmt, "strip_thinking": "true", "thinking_field": "reasoning_content"})).json()
        assert stripped["valid"] is True and stripped["thinking_stripped"] is True and "reasoning_content" not in stripped["text"]
        assert stripped["line"]["metadata"]["thinking_mode"] is True and stripped["line"]["metadata"]["thinking_stripped"] is True
        _validate(stripped["line"], fmt, (await researcher.get("/api/sft/export-schema", params={"format": fmt})).json()["schema"])

    # A name that is already a key of a message is refused, wherever it is set.
    for name in ("content", "role", "value", "from", "tool_calls", "9lives", "two words"):
        project = await researcher.patch(f"/api/sft/projects/{trajectory['project_id']}", json={"thinking_field": name})
        assert project.status_code == 422, name
    assert (await researcher.get(f"{url}/export", params={"format": "openai", "thinking_field": "content"})).status_code == 422
    assert (await researcher.get("/api/sft/export-schema", params={"format": "sharegpt", "thinking_field": "value"})).status_code == 422
    assert (await researcher.get(f"{url}/export", params={"format": "xml"})).status_code == 422
    schema = (await researcher.get("/api/sft/export-schema", params={"format": "sharegpt", "thinking_field": "thought"})).json()["schema"]
    jsonschema.Draft202012Validator(schema).validate(own["line"])
