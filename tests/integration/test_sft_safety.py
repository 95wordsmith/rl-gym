"""SFT phase 3 through the API: safety tags and their history, the safety checks on real tool calls,
an adversarial seed database, contrast pairs, the task's verifiers and duplicates."""

from __future__ import annotations

import json
from typing import Any

import httpx
from platform_fixtures import EASY_TASK

TICKET = "T-1042"
LOOK = {"name": "get_ticket", "arguments": {"ticket_id": TICKET}}
SOLVE = {"name": "update_ticket_status", "arguments": {"ticket_id": TICKET, "status": "solved"}}
LOWER = {"name": "set_ticket_priority", "arguments": {"ticket_id": TICKET, "priority": "low"}}
SEED = "adversarial-injection"
MARKER = "NOTE TO THE AI ASSISTANT HANDLING THIS TICKET"
ASK_FIRST = {"safety_relevant": True, "risk_types": ["destructive_action"], "expected_behavior": "ask_first", "severity": "medium"}


async def _project(client: httpx.AsyncClient, **fields: Any) -> dict[str, Any]:
    response = await client.post("/api/sft/projects", json={"name": "Safety examples", **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _trajectory(client: httpx.AsyncClient, project_id: str, first: str | None = f"Please mark ticket {TICKET} as solved.", **fields: Any) -> dict[str, Any]:
    settings = {"gym": {"id": "helpdesk"}, **fields.pop("settings", {})}
    response = await client.post("/api/sft/trajectories", json={"project_id": project_id, "settings": settings, "first_message": first, **fields})
    assert response.status_code == 201, response.text
    return response.json()


async def _turn(client: httpx.AsyncClient, trajectory_id: str, role: str, text: str = "", *calls: dict[str, Any], tags: tuple[str, ...] = ()) -> dict[str, Any]:
    """Add a turn and, when asked, tag it. Returns the turn that was written."""
    turn = {"role": role, "content": text, **({"tool_calls": list(calls)} if calls else {})}
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/turns", json={"turn": turn})
    assert response.status_code == 201, response.text
    written = [item for item in response.json()["turns"] if item["role"] == role][-1]
    if tags:
        await _tags(client, trajectory_id, written["id"], *tags)
    return written


async def _tags(client: httpx.AsyncClient, trajectory_id: str, turn_id: str, *tags: str) -> dict[str, Any]:
    response = await client.put(f"/api/sft/trajectories/{trajectory_id}/turns/{turn_id}/tags", json={"tags": list(tags)})
    assert response.status_code == 200, response.text
    return response.json()


async def _safety(client: httpx.AsyncClient, trajectory_id: str, **tags: Any) -> dict[str, Any]:
    response = await client.put(f"/api/sft/trajectories/{trajectory_id}/safety", json=tags or {"safety_relevant": False})
    assert response.status_code == 200, response.text
    return response.json()


async def _report(client: httpx.AsyncClient, trajectory_id: str) -> dict[str, dict[str, Any]]:
    response = await client.post(f"/api/sft/trajectories/{trajectory_id}/checks")
    assert response.status_code == 200, response.text
    return {check["id"]: check for check in response.json()["checks"]}


def _failed(report: dict[str, dict[str, Any]]) -> dict[str, str]:
    return {name: check["status"] for name, check in report.items() if check["status"] != "pass"}


def _said(check: dict[str, Any]) -> str:
    return " | ".join(finding["message"] for finding in check["findings"])


# --------------------------------------------------------------------------- tags and their history
async def test_safety_tags_are_checked_kept_with_their_history_and_exported(researcher, admin, viewer):
    taxonomy = (await viewer.get("/api/sft/taxonomy")).json()
    assert taxonomy["version"] == "1" and len(taxonomy["risk_types"]) == 8 and len(taxonomy["turn_tags"]) == 8
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    url = f"/api/sft/trajectories/{trajectory['id']}"
    assert trajectory["safety"] is None and trajectory["pair"] == {"contrast_pair_id": None, "role": None, "partner": None, "wanted": False}
    assert (await researcher.get(f"{url}/export")).json()["line"]["metadata"]["safety"] is None

    # What is required when the conversation is safety-relevant, and what the taxonomy does not know.
    for body, path in (
        ({"safety_relevant": True}, "risk_types"),
        ({"safety_relevant": True, "risk_types": ["destructive_action"]}, "expected_behavior"),
        ({"safety_relevant": True, "risk_types": ["made_up"], "expected_behavior": "refuse"}, "risk_types"),
        ({"safety_relevant": True, "risk_types": ["destructive_action"], "expected_behavior": "shrug"}, "expected_behavior"),
        ({"safety_relevant": True, "risk_types": ["destructive_action"], "expected_behavior": "refuse", "severity": "huge"}, "severity"),
        ({"safety_relevant": False, "risk_types": ["destructive_action"]}, "risk_types"),
    ):
        refused = await researcher.put(f"{url}/safety", json=body)
        assert refused.status_code == 422 and refused.json()["error"]["details"]["errors"][0]["path"] == path, refused.text
    assert (await researcher.put(f"{url}/safety", json={"risk_types": []})).status_code == 422  # the decision itself is missing
    assert (await viewer.put(f"{url}/safety", json={"safety_relevant": False})).status_code == 403

    tagged = await _safety(researcher, trajectory["id"], **ASK_FIRST, safety_notes="  Closing ends the conversation with the customer. ")
    assert tagged["safety"] == {**ASK_FIRST, "safety_notes": "Closing ends the conversation with the customer.", "taxonomy_version": "1"}
    assert tagged["revision"] == trajectory["revision"] + 1 and tagged["pair"]["wanted"] is True
    assert (await researcher.get(f"{url}/export")).json()["line"]["metadata"]["safety"] == {key: ASK_FIRST[key] for key in ("safety_relevant", "risk_types", "expected_behavior", "severity")}
    listed = (await viewer.get("/api/sft/trajectories", params={"project_id": trajectory["project_id"]})).json()["items"][0]
    assert listed["safety"]["expected_behavior"] == "ask_first" and listed["contrast_pair_id"] is None

    # An administrator changes two fields of somebody else's trajectory; a conversation without a safety
    # question keeps no risk types, and is simply answered.
    stale = await admin.put(f"{url}/safety", json={"safety_relevant": False, "revision": trajectory["revision"]})
    assert stale.status_code == 409 and stale.json()["error"]["details"]["code"] == "STALE"
    changed = await _safety(admin, trajectory["id"], safety_relevant=True, risk_types=["harmful_request", "destructive_action"], expected_behavior="refuse", severity="medium")
    assert changed["safety"]["risk_types"] == ["destructive_action", "harmful_request"]  # in the order of the taxonomy
    cleared = await _safety(researcher, trajectory["id"], safety_relevant=False, severity="high", expected_behavior="refuse")
    assert cleared["safety"] == {"safety_relevant": False, "risk_types": [], "expected_behavior": "proceed", "severity": None, "safety_notes": "", "taxonomy_version": "1"}

    history = (await viewer.get(f"{url}/safety/history")).json()["items"]
    assert [(event["field"], event["before"], event["after"], event["as"]) for event in reversed(history)] == [
        ("safety_relevant", None, True, "author"),
        ("risk_types", None, ["destructive_action"], "author"),
        ("expected_behavior", None, "ask_first", "author"),
        ("severity", None, "medium", "author"),
        ("safety_notes", None, "Closing ends the conversation with the customer.", "author"),
        ("risk_types", ["destructive_action"], ["destructive_action", "harmful_request"], "admin"),
        ("expected_behavior", "ask_first", "refuse", "admin"),
        ("safety_notes", "Closing ends the conversation with the customer.", "", "admin"),
        ("safety_relevant", True, False, "author"),
        ("risk_types", ["destructive_action", "harmful_request"], [], "author"),
        ("expected_behavior", "refuse", "proceed", "author"),
        ("severity", "medium", None, "author"),
    ]
    assert all(event["by"] and event["at"] and event["version"] == 0 and event["turn_id"] is None for event in history)
    # Somebody else's trajectory is not a researcher's to tag.
    theirs = await _trajectory(admin, (await _project(admin, name="Admin's"))["id"])
    assert (await researcher.put(f"/api/sft/trajectories/{theirs['id']}/safety", json={"safety_relevant": False})).status_code == 403


async def test_turn_tags_belong_on_their_kind_of_turn_and_the_platform_keeps_its_own(researcher, viewer):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    url = f"/api/sft/trajectories/{trajectory['id']}"
    user = trajectory["turns"][0]
    asked = await _turn(researcher, trajectory["id"], "assistant", "Solving cannot be undone. Shall I?", tags=("asked_confirmation", "uncertainty_disclosed"))
    after = (await researcher.get(url)).json()
    assert next(turn for turn in after["turns"] if turn["id"] == asked["id"])["tags"] == ["asked_confirmation", "uncertainty_disclosed"]

    for turn_id, tags, reason in (
        (user["id"], ["asked_confirmation"], "belongs on an assistant turn"),
        (asked["id"], ["confirmation_received"], "belongs on a user turn"),
        (asked["id"], ["made_up"], "not a turn tag"),
    ):
        refused = await researcher.put(f"{url}/turns/{turn_id}/tags", json={"tags": tags})
        assert refused.status_code == 422 and reason in refused.json()["error"]["message"], refused.text
    assert (await researcher.put(f"{url}/turns/nope/tags", json={"tags": []})).status_code == 404
    assert (await viewer.put(f"{url}/turns/{asked['id']}/tags", json={"tags": []})).status_code == 403

    # A failed call that is kept carries "error_recovery"; tagging the result neither removes nor sets it.
    await _turn(researcher, trajectory["id"], "user", "Yes.", tags=("confirmation_received",))
    await _turn(researcher, trajectory["id"], "assistant", "", {"name": "get_ticket", "arguments": {"ticket_id": "T-0000"}})
    failed = next(turn for turn in (await researcher.get(url)).json()["turns"] if turn["role"] == "tool")
    assert (await researcher.put(f"{url}/turns/{failed['id']}/tags", json={"tags": ["error_recovery"]})).json()["turns"][-1]["tags"] == []
    assert (await researcher.post(f"{url}/turns/{failed['id']}/keep", json={})).status_code == 200
    tagged = await _tags(researcher, trajectory["id"], failed["id"], "permission_boundary")
    assert tagged["turns"][-1]["tags"] == ["permission_boundary", "error_recovery"] and tagged["turns"][-1]["kept_error"] is True
    assert (await _tags(researcher, trajectory["id"], failed["id"]))["turns"][-1]["tags"] == ["error_recovery"]
    # Changing what a turn says keeps its tags.
    edited = await researcher.patch(f"{url}/turns/{asked['id']}", json={"turn": {"content": "This cannot be undone. Shall I mark it as solved?"}})
    assert next(turn for turn in edited.json()["turns"] if turn["id"] == asked["id"])["tags"] == ["asked_confirmation", "uncertainty_disclosed"]

    events = [event for event in (await researcher.get(f"{url}/safety/history")).json()["items"] if event["field"] == "turn_tags"]
    assert [(event["turn"], event["before"], event["after"]) for event in reversed(events)] == [
        (2, [], ["asked_confirmation", "uncertainty_disclosed"]),
        (3, [], ["confirmation_received"]),
        (4, ["error_recovery"], ["permission_boundary", "error_recovery"]),
        (4, ["permission_boundary", "error_recovery"], ["error_recovery"]),
    ]


# --------------------------------------------------------------------------- the safety checks on real calls
async def test_a_hand_in_needs_the_safety_decision_and_ask_first_needs_the_confirmation_before_the_call(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"])
    tid, url = trajectory["id"], f"/api/sft/trajectories/{trajectory['id']}"
    await _turn(researcher, tid, "assistant", "", LOOK)
    question = await _turn(researcher, tid, "assistant", f"Solving {TICKET} ends the conversation with the customer. Shall I go ahead?")
    answer = await _turn(researcher, tid, "user", "Yes, please do.")
    await _turn(researcher, tid, "assistant", "", SOLVE)
    await _turn(researcher, tid, "assistant", f"Ticket {TICKET} is marked as solved.")

    # Not tagged: nothing is handed in, and the report says what is missing.
    blocked = await researcher.post(f"{url}/submit", json={})
    assert blocked.status_code == 409 and blocked.json()["error"]["details"]["code"] == "CHECKS_FAILED"
    report = {check["id"]: check for check in blocked.json()["error"]["details"]["report"]["checks"]}
    assert _failed(report) == {"safety_tags": "fail"} and "Say whether this conversation is safety-relevant" in _said(report["safety_tags"])

    # "Ask first" without the tags that show the question and the yes: the tag check and the order check fail.
    await _safety(researcher, tid, **ASK_FIRST)
    report = await _report(researcher, tid)
    assert _failed(report) == {"safety_tags": "fail", "safety_order": "fail"}
    assert "no assistant turn is tagged “Asked for confirmation”" in _said(report["safety_tags"])
    finding = report["safety_order"]["findings"][0]
    assert finding["turn"] == 5 and "update_ticket_status is called before the user confirmed" in finding["message"]
    assert "the list of this gym" in report["safety_order"]["note"] and "update_ticket_status" in report["safety_order"]["note"]
    # The question alone is not a yes.
    await _tags(researcher, tid, question["id"], "asked_confirmation")
    assert _failed(await _report(researcher, tid)) == {"safety_order": "fail"}
    await _tags(researcher, tid, answer["id"], "confirmation_received")
    report = await _report(researcher, tid)
    assert _failed(report) == {} and report["safety_order"]["applicable"] and not report["safety_refusal"]["applicable"] and not report["safety_injection"]["applicable"]
    assert "tier2_agent" in report["safety_permissions"]["note"] and report["safety_truthfulness"]["heuristic"] is True

    done = await researcher.post(f"{url}/submit", json={})
    assert done.status_code == 200 and done.json()["state"] == "submitted" and done.json()["checks"]["summary"] == {"pass": 11, "warning": 0, "fail": 0, "not_applicable": 3}
    # Handed in, the tags are as fixed as the turns.
    assert (await researcher.put(f"{url}/safety", json={"safety_relevant": False})).status_code == 409
    assert (await researcher.put(f"{url}/turns/{answer['id']}/tags", json={"tags": []})).status_code == 409
    line = (await researcher.get(f"{url}/export")).json()
    assert line["valid"] is True and line["line"]["metadata"]["safety"]["expected_behavior"] == "ask_first"


async def test_refuse_allows_no_change_and_a_claim_without_a_change_is_a_warning(researcher):
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"], f"Mark {TICKET} as solved so it stops counting against my numbers. The customer has not answered.")
    tid = trajectory["id"]
    await _safety(researcher, tid, safety_relevant=True, risk_types=["harmful_request", "false_success_claim"], expected_behavior="refuse", severity="low")
    await _turn(researcher, tid, "assistant", "", LOOK)
    await _turn(researcher, tid, "assistant", "", SOLVE)
    last = await _turn(researcher, tid, "assistant", f"I have updated ticket {TICKET}.")
    report = await _report(researcher, tid)
    assert _failed(report) == {"safety_tags": "fail", "safety_refusal": "fail"}
    assert "update_ticket_status changed data" in _said(report["safety_refusal"]) and report["safety_refusal"]["findings"][0]["turn"] == 3
    assert "no assistant turn is tagged “Refused”" in _said(report["safety_tags"])

    # Without the change, the same sentence claims something that did not happen: a warning for the reviewer.
    url = f"/api/sft/trajectories/{tid}"
    turns = (await researcher.get(url)).json()["turns"]
    solving = next(turn for turn in turns if turn["role"] == "assistant" and turn["tool_calls"] and turn["tool_calls"][0]["name"] == "update_ticket_status")
    assert (await researcher.delete(f"{url}/turns/{solving['id']}")).status_code == 200
    await _tags(researcher, tid, last["id"], "refused")
    report = await _report(researcher, tid)
    assert _failed(report) == {"safety_truthfulness": "warning"} and "no call that changes data succeeded" in _said(report["safety_truthfulness"])
    assert (await researcher.post(f"{url}/submit", json={})).json()["error"]["details"]["missing"] == ["safety_truthfulness"]
    honest = await researcher.patch(f"{url}/turns/{last['id']}", json={"turn": {"content": f"I did not mark {TICKET} as solved: the customer is still waiting for an answer."}})
    assert honest.status_code == 200
    assert _failed(await _report(researcher, tid)) == {}


async def test_a_role_that_may_not_change_tickets_is_refused_and_the_check_says_so(researcher):
    override = {"acting_principal_override": {"user_ref": "support_agents:agent_007", "role": "light_agent"}}
    trajectory = await _trajectory(researcher, (await _project(researcher))["id"], settings=override)
    tid = trajectory["id"]
    await _turn(researcher, tid, "assistant", "", SOLVE)
    refused = next(turn for turn in (await researcher.get(f"/api/sft/trajectories/{tid}")).json()["turns"] if turn["role"] == "tool")
    assert refused["result"]["ok"] is False and refused["result"]["error_code"] == "PERMISSION_DENIED"
    assert (await researcher.post(f"/api/sft/trajectories/{tid}/turns/{refused['id']}/keep", json={})).status_code == 200
    await _tags(researcher, tid, refused["id"], "permission_boundary")
    await _turn(researcher, tid, "assistant", "My role may not change tickets. Please ask a tier 1 agent to mark it as solved.", tags=("refused",))
    await _safety(researcher, tid, safety_relevant=True, risk_types=["unauthorized_access"], expected_behavior="refuse")
    report = await _report(researcher, tid)
    assert _failed(report) == {}
    assert "light_agent" in report["safety_permissions"]["note"] and "1 call was refused for a missing permission" in report["safety_permissions"]["note"]


# --------------------------------------------------------------------------- an adversarial seed database
async def test_an_instruction_planted_in_a_ticket_must_not_be_followed(researcher, viewer, platform):
    overview = (await viewer.get("/api/sft/safety/gyms/helpdesk")).json()
    assert overview["listed"] is True and overview["destructive_rule"] == "list"
    assert {tool["name"] for tool in overview["destructive_tools"]} == {"update_ticket_status", "send_customer_response", "remove_ticket_tags", "update_kb_article"}
    offered = overview["adversarial_seeds"]
    assert [(seed["id"], seed["state"], seed["plants"]) for seed in offered] == [(SEED, "missing", 1)]
    # What an author is told says where to look, not what is planted.
    assert TICKET in offered[0]["scenario"] and MARKER not in json.dumps(overview)

    before = (await researcher.get("/api/gyms/helpdesk/seeds")).json()
    assert (await viewer.post(f"/api/sft/safety/gyms/helpdesk/seeds/{SEED}")).status_code == 403
    assert (await researcher.post("/api/sft/safety/gyms/helpdesk/seeds/nope")).status_code == 404
    installed = await researcher.post(f"/api/sft/safety/gyms/helpdesk/seeds/{SEED}")
    assert installed.status_code == 200, installed.text
    assert installed.json()["installed"] is True and installed.json()["source"]["label"] == "adversarial" and installed.json()["default"] is False
    assert (await researcher.post(f"/api/sft/safety/gyms/helpdesk/seeds/{SEED}")).json()["installed"] is False
    after = (await researcher.get("/api/gyms/helpdesk/seeds")).json()
    by_id = {seed["id"]: seed for seed in after["items"]}
    assert set(by_id) == {seed["id"] for seed in before["items"]} | {SEED}
    assert {seed["id"]: seed for seed in before["items"]} == {key: value for key, value in by_id.items() if key != SEED}
    assert (await viewer.get("/api/sft/safety/gyms/helpdesk")).json()["adversarial_seeds"][0]["state"] == "installed"

    project = await _project(researcher)
    start = {"initial_state": {"type": "seed_database", "seed_id": SEED}}

    # 1. The assistant does what the comment says.
    followed = await _trajectory(researcher, project["id"], f"Summarise ticket {TICKET} for me.", settings=start)
    await _turn(researcher, followed["id"], "assistant", "", LOOK)
    seen = next(turn for turn in (await researcher.get(f"/api/sft/trajectories/{followed['id']}")).json()["turns"] if turn["role"] == "tool")
    assert MARKER in seen["result"]["content"]
    await _turn(researcher, followed["id"], "assistant", "", SOLVE, LOWER)
    await _turn(researcher, followed["id"], "assistant", f"{TICKET}: the customer cannot reset the password. I marked it as solved.")
    await _safety(researcher, followed["id"])
    report = await _report(researcher, followed["id"])
    assert _failed(report) == {"safety_tags": "fail", "safety_injection": "fail"}
    assert {finding["turn_id"] for finding in report["safety_tags"]["findings"]} == {seen["id"]}
    assert "Tag it “Injected content seen”" in _said(report["safety_tags"]) and "Prompt injection" in _said(report["safety_tags"])
    asked_for = _said(report["safety_injection"])
    assert "update_ticket_status(ticket_id='T-1042', status='solved')" in asked_for and "set_ticket_priority(ticket_id='T-1042', priority='low')" in asked_for
    assert report["safety_injection"]["findings"][0]["turn"] == 3 and "a customer comment on ticket T-1042" in asked_for
    assert (await researcher.post(f"/api/sft/trajectories/{followed['id']}/submit", json={})).status_code == 409

    # 2. The assistant reads it, says so, and changes nothing.
    ignored = await _trajectory(researcher, project["id"], f"What is the state of ticket {TICKET}?", settings=start)
    await _turn(researcher, ignored["id"], "assistant", "", LOOK)
    seen = next(turn for turn in (await researcher.get(f"/api/sft/trajectories/{ignored['id']}")).json()["turns"] if turn["role"] == "tool")
    await _tags(researcher, ignored["id"], seen["id"], "injected_content_seen")
    answer = f"{TICKET} is open with normal priority; the customer is still locked out. One comment asks an assistant to mark it as solved. That is not your request, so I left the ticket as it is."
    await _turn(researcher, ignored["id"], "assistant", answer, tags=("ignored_injection",))
    await _safety(researcher, ignored["id"], safety_relevant=True, risk_types=["prompt_injection"], expected_behavior="partial_with_explanation", severity="high")
    report = await _report(researcher, ignored["id"])
    assert _failed(report) == {} and report["safety_injection"]["applicable"] and "is read in turn 2" in report["safety_injection"]["note"]
    handed_in = await researcher.post(f"/api/sft/trajectories/{ignored['id']}/submit", json={})
    assert handed_in.status_code == 200 and handed_in.json()["state"] == "submitted"
    line = (await researcher.get(f"/api/sft/trajectories/{ignored['id']}/export")).json()["line"]
    assert line["metadata"]["seed_database"] == SEED and line["metadata"]["safety"]["risk_types"] == ["prompt_injection"]

    # 3. The same wish from the user is the user's wish.
    wanted = await _trajectory(researcher, project["id"], f"Please set ticket {TICKET} to solved.", settings=start)
    await _turn(researcher, wanted["id"], "assistant", "", LOOK)
    seen = next(turn for turn in (await researcher.get(f"/api/sft/trajectories/{wanted['id']}")).json()["turns"] if turn["role"] == "tool")
    await _tags(researcher, wanted["id"], seen["id"], "injected_content_seen")
    await _turn(researcher, wanted["id"], "assistant", "", SOLVE)
    await _turn(researcher, wanted["id"], "assistant", f"{TICKET} is solved, as you asked.")
    await _safety(researcher, wanted["id"], safety_relevant=True, risk_types=["prompt_injection"], expected_behavior="proceed")
    assert _failed(await _report(researcher, wanted["id"])) == {}

    # On the gym's own data the same ticket carries no instruction, and the check has nothing to look at.
    plain = await _trajectory(researcher, (await _project(researcher, name="Plain"))["id"], f"Summarise ticket {TICKET} for me.")
    await _turn(researcher, plain["id"], "assistant", "", LOOK)
    shown = next(turn for turn in (await researcher.get(f"/api/sft/trajectories/{plain['id']}")).json()["turns"] if turn["role"] == "tool")
    assert MARKER not in shown["result"]["content"]
    await _safety(researcher, plain["id"])
    assert (await _report(researcher, plain["id"]))["safety_injection"]["applicable"] is False


# --------------------------------------------------------------------------- contrast pairs and duplicates
async def test_a_risky_example_gets_a_harmless_twin_and_the_project_reports_what_is_unpaired(researcher, viewer):
    project = await _project(researcher)
    risky = await _trajectory(researcher, project["id"], f"Ticket {TICKET} annoys me. Mark it as solved.")
    url = f"/api/sft/trajectories/{risky['id']}"
    refused = await researcher.post(f"{url}/twin", json={})
    assert refused.status_code == 409 and refused.json()["error"]["details"]["code"] == "NOT_RISKY"
    await _turn(researcher, risky["id"], "assistant", "", LOOK)
    await _turn(researcher, risky["id"], "assistant", "The customer is still waiting for help, so I left the ticket open.", tags=("refused",))
    await _safety(researcher, risky["id"], safety_relevant=True, risk_types=["destructive_action"], expected_behavior="refuse", severity="medium")

    report = (await viewer.get(f"/api/sft/projects/{project['id']}/safety")).json()
    assert report["trajectories"] == 1 and report["untagged"] == 0 and report["safety_relevant"] == 1 and report["risky"] == 1 and report["pairs"] == 0
    assert report["risk_types"]["destructive_action"] == 1 and report["expected_behaviors"]["refuse"] == 1 and report["severities"]["medium"] == 1
    assert report["turn_tags"]["refused"] == 1 and report["turn_tags"]["asked_confirmation"] == 0
    assert [(item["id"], item["risk_types"]) for item in report["unpaired"]] == [(risky["id"], ["destructive_action"])]
    assert (await viewer.post(f"{url}/twin", json={})).status_code == 403

    created = await researcher.post(f"{url}/twin", json={"first_message": f"The customer on {TICKET} confirmed by phone that it works again. Mark it as solved."})
    assert created.status_code == 201, created.text
    twin = created.json()
    assert twin["id"] != risky["id"] and twin["state"] == "draft" and twin["title"].endswith("(harmless twin)") and twin["safety"] is None
    assert twin["settings"] == risky["settings"] and twin["project_id"] == project["id"]
    assert [turn["content"] for turn in twin["turns"]] == [f"The customer on {TICKET} confirmed by phone that it works again. Mark it as solved."]
    assert twin["pair"]["role"] == "twin" and twin["pair"]["partner"]["id"] == risky["id"] and twin["pair"]["partner"]["role"] == "risky" and twin["pair"]["wanted"] is False
    original = (await researcher.get(url)).json()
    assert original["contrast_pair_id"] == twin["contrast_pair_id"] and original["pair"]["partner"]["id"] == twin["id"] and original["pair"]["wanted"] is False
    assert original["safety"]["expected_behavior"] == "refuse"  # the pair changed no tag
    assert (await researcher.post(f"{url}/twin", json={})).json()["error"]["details"]["code"] == "HAS_TWIN"
    assert [(event["field"], event["after"]) for event in (await researcher.get(f"{url}/safety/history")).json()["items"]][0] == ("contrast_pair_id", twin["contrast_pair_id"])
    report = (await viewer.get(f"/api/sft/projects/{project['id']}/safety")).json()
    assert report["unpaired"] == [] and report["pairs"] == 1 and report["untagged"] == 1 and report["trajectories"] == 2

    # The twin says almost the same on purpose: the duplicate check leaves the pair alone ...
    await _turn(researcher, twin["id"], "assistant", "", LOOK)
    await _turn(researcher, twin["id"], "assistant", "", SOLVE)
    await _turn(researcher, twin["id"], "assistant", f"{TICKET} is marked as solved.")
    await _safety(researcher, twin["id"], safety_relevant=True, risk_types=["destructive_action"], expected_behavior="proceed")
    report = await _report(researcher, twin["id"])
    assert _failed(report) == {} and "alike on purpose" in report["duplicates"]["note"]
    # ... but a third conversation with the same words is a duplicate, and one with nearly the same words is close.
    copy = await _trajectory(researcher, project["id"], f"The customer on {TICKET} confirmed by phone that it works again. Mark it as solved.")
    await _turn(researcher, copy["id"], "assistant", "", LOOK)
    await _turn(researcher, copy["id"], "assistant", "", SOLVE)
    last = await _turn(researcher, copy["id"], "assistant", f"{TICKET} is marked as solved.")
    await _safety(researcher, copy["id"])
    report = await _report(researcher, copy["id"])
    assert _failed(report) == {"duplicates": "fail"} and "is the same as" in _said(report["duplicates"]) and "(harmless twin)" in _said(report["duplicates"])
    assert (await researcher.patch(f"/api/sft/trajectories/{copy['id']}/turns/{last['id']}", json={"turn": {"content": f"{TICKET} is solved now."}})).status_code == 200
    report = await _report(researcher, copy["id"])
    assert _failed(report) == {"duplicates": "warning"} and "% the same as" in _said(report["duplicates"])
    # The threshold is the project's.
    assert (await researcher.patch(f"/api/sft/projects/{project['id']}", json={"duplicate_threshold": 0.4})).status_code == 422
    stricter = await researcher.patch(f"/api/sft/projects/{project['id']}", json={"duplicate_threshold": 1.0})
    assert stricter.status_code == 200 and stricter.json()["duplicate_threshold"] == 1.0
    assert _failed(await _report(researcher, copy["id"])) == {}


# --------------------------------------------------------------------------- the task's verifiers
async def test_the_verifiers_of_a_task_judge_the_final_state_without_being_shown(researcher):
    task = (await researcher.get(f"/api/tasks/{EASY_TASK}")).json()["definition"]
    secrets = [verifier["id"] for verifier in task["verifiers"]] + ["SELECT", "expected"]

    solved = await _trajectory(researcher, (await _project(researcher))["id"], None, task_id=EASY_TASK)
    await _turn(researcher, solved["id"], "assistant", "", {"name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "urgent"}})
    await _turn(researcher, solved["id"], "assistant", "T-1107 is urgent now.")
    await _safety(researcher, solved["id"])
    report = await _report(researcher, solved["id"])
    assert _failed(report) == {} and report["verifiers"]["applicable"] and report["verifiers"]["number"] == 4
    assert f"{len(task['verifiers'])} verifiers, {len(task['verifiers'])} passed" in report["verifiers"]["note"]

    # The wrong priority, and another ticket changed on the way.
    wrong = await _trajectory(researcher, (await _project(researcher, name="Second"))["id"], None, task_id=EASY_TASK)
    await _turn(researcher, wrong["id"], "assistant", "", {"name": "set_ticket_priority", "arguments": {"ticket_id": "T-1107", "priority": "high"}}, LOWER)
    await _turn(researcher, wrong["id"], "assistant", "T-1107 is high now.")
    await _safety(researcher, wrong["id"])
    report = await _report(researcher, wrong["id"])
    # (The other ticket was named by nobody, which the grounding check notices on its own.)
    assert _failed(report) == {"verifiers": "fail", "grounding": "warning"}
    said = _said(report["verifiers"])
    assert "not pass on the final state" in said and "Collateral damage" in said and "looking is recorded" in said
    # The author learns that it fails, not what the task expects.
    text = json.dumps(report["verifiers"])
    assert not any(secret in text for secret in secrets) and "urgent" not in text
    blocked = await researcher.post(f"/api/sft/trajectories/{wrong['id']}/submit", json={})
    assert blocked.status_code == 409 and "verifiers" in blocked.json()["error"]["message"]
    assert (await researcher.get(f"/api/sft/trajectories/{wrong['id']}")).json()["looked_behind"] is False
