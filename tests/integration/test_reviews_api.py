"""Task reviews: what the checks find, how a model's opinion is used, and the history (D-70)."""

from __future__ import annotations

import asyncio
import copy
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import httpx
import pytest
from platform_fixtures import EASY_TASK, drain
from rlgym_platform.context import PlatformContext
from rlgym_platform.db import utcnow
from rlgym_platform.models import Run, TaskReview
from rlgym_platform.review_mgmt.execute import reap_stale_reviews
from rlgym_platform.review_mgmt.reviewer import CRITERIA
from sqlalchemy import select
from stub_model import Reply, StubModel, call, fail, say, stub_model_body


@pytest.fixture
def stub() -> AsyncIterator[StubModel]:
    with StubModel() as model:
        yield model


@pytest.fixture
async def model_id(researcher: httpx.AsyncClient, stub: StubModel) -> str:
    return (await researcher.post("/api/models", json=stub_model_body(stub))).json()["id"]


def review(score: int = 5, *, findings: list[dict[str, Any]] | None = None, without: tuple[str, ...] = (), **changes: Any) -> dict[str, Any]:
    scores = {criterion.id: {"score": score, "reason": f"About {criterion.id}."} for criterion in CRITERIA if criterion.id not in without}
    return {"summary": "A sound task.", "scores": scores | changes.pop("scores", {}), "findings": findings or [], "estimated_difficulty": "easy", **changes}


def opinion(*args: Any, **options: Any) -> Reply:
    return call("submit_review", review(*args, **options))


async def _definition(client: httpx.AsyncClient) -> dict[str, Any]:
    return (await client.get(f"/api/tasks/{EASY_TASK}")).json()["definition"]


async def _saved(client: httpx.AsyncClient, definition: dict[str, Any]) -> str:
    created = await client.post("/api/tasks", json={"definition": {**definition, "id": None}})
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def _review(client: httpx.AsyncClient, platform: PlatformContext, task_id: str, **body: Any) -> dict[str, Any]:
    response = await client.post(f"/api/tasks/{task_id}/reviews", json=body)
    assert response.status_code == 202, response.text
    await drain(platform)
    return (await client.get(f"/api/reviews/{response.json()['id']}")).json()


def _checks(done: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {check["id"]: check for check in done["report"]["checks"]}


# --------------------------------------------------------------------------- the checks
async def test_a_sound_task_is_ready_without_asking_a_model(researcher: httpx.AsyncClient, platform: PlatformContext):
    done = await _review(researcher, platform, EASY_TASK)
    assert (done["status"], done["verdict"], done["score"]) == ("completed", "ready", None), done
    checks, facts = _checks(done), done["report"]["facts"]
    assert {check["status"] for check in checks.values()} == {"pass", "info"}
    assert checks["solvable"]["label"] == "The golden solution solves the task" and facts["validation"] == "stored"
    assert (facts["solution_calls"], facts["changing_calls"], facts["tools_used"], facts["tools_offered"]) == (1, 1, 1, 20)
    assert facts["rows_changed"] == 2 and facts["verifiers_required"] == 3 and facts["runs"]["count"] == 0
    assert done["report"]["reasons"] == [] and done["shown"] is None and done["tokens_in"] == 0
    # The list of tasks shows the result as well.
    listed = (await researcher.get("/api/tasks", params={"gym_id": "helpdesk"})).json()["items"]
    last = next(item for item in listed if item["id"] == EASY_TASK)["last_review"]
    assert last["id"] == done["id"] and last["verdict"] == "ready" and last["outdated"] is False


async def test_weaknesses_that_a_validation_does_not_notice(researcher: httpx.AsyncClient, platform: PlatformContext):
    """Every one of these tasks passes the validation."""
    weak = await _definition(researcher)
    weak["user_prompt"] = "Use set_ticket_priority on the ticket about the checkout outage and tag it."
    weak["limits"] |= {"max_tool_calls": 2, "max_steps": 3}
    weak["oracle_solution"].append({"tool_name": "add_ticket_tags", "arguments": {"ticket_id": "T-1107", "tags": ["outage"]}})
    allowed = weak["verifiers"][2]["allowed_changes"]
    for change in allowed:
        if change["table"] == "tickets":
            change.pop("pk", None)
            change.pop("where", None)
            change.pop("columns", None)
    allowed += [{"table": "ticket_tags", "ops": ["insert"]}, {"table": "ticket_events", "ops": ["insert"]}]
    weak["verifiers"][2]["ignore_tables"] = ["tags"]
    done = await _review(researcher, platform, await _saved(researcher, weak))
    checks = _checks(done)
    assert done["verdict"] == "needs_attention", checks
    assert all(checks[name]["status"] == "pass" for name in ("solvable", "not_trivial", "deterministic", "each_verifier")), checks
    assert done["report"]["facts"]["validation"] == "new"  # it was never validated, so the review did it
    assert checks["every_step_counts"]["status"] == "warn" and "step 2 (add_ticket_tags)" in checks["every_step_counts"]["detail"]
    assert checks["known_values"]["status"] == "warn" and "'T-1107' (a record of tickets)" in checks["known_values"]["detail"]
    assert checks["allowed_changes"]["status"] == "warn" and "any row of tickets" in checks["allowed_changes"]["detail"]
    assert checks["tool_names"]["status"] == "warn" and "set_ticket_priority" in checks["tool_names"]["detail"]
    assert checks["limits"]["status"] == "warn" and all(check["advice"] for check in checks.values() if check["status"] == "warn")
    assert len(done["report"]["reasons"]) == 5


async def test_a_task_with_proven_faults_is_not_valid(researcher: httpx.AsyncClient, platform: PlatformContext):
    broken = await _definition(researcher)
    broken["user_prompt"] = "Raise T-1107 to {{priority}}. TODO: say why"
    broken["verifiers"][0]["expect"]["values"]["n"] = 2
    done = await _review(researcher, platform, await _saved(researcher, broken))
    checks = _checks(done)
    assert done["verdict"] == "not_valid"
    assert checks["solvable"]["status"] == "fail" and checks["placeholders"]["status"] == "fail" and "{{priority}}" in checks["placeholders"]["detail"]
    assert checks["each_verifier"]["status"] == "fail" and "priority_is_urgent" in checks["each_verifier"]["detail"]
    assert any(reason.startswith("The golden solution solves the task:") for reason in done["report"]["reasons"])

    unsolved = {**await _definition(researcher), "oracle_solution": None}
    done = await _review(researcher, platform, await _saved(researcher, unsolved))
    checks = _checks(done)
    assert done["verdict"] == "not_valid" and checks["oracle_present"]["status"] == "fail"
    assert checks["known_values"]["status"] == checks["every_step_counts"]["status"] == checks["each_verifier"]["status"] == "skip"


async def test_python_verifiers_without_a_sandbox_are_left_open(researcher: httpx.AsyncClient, platform: PlatformContext):
    definition = await _definition(researcher)
    code = "def verify(initial_db, final_db, trajectory, task):\n    return {'passed': True}\n"
    definition["verifiers"].append({"id": "in_python", "type": "python", "code": code})
    done = await _review(researcher, platform, await _saved(researcher, definition))
    checks = _checks(done)
    assert done["verdict"] == "needs_attention", checks  # nothing is proven either way
    assert checks["verifiers_present"]["status"] == checks["each_verifier"]["status"] == "skip" and "sandbox" in checks["each_verifier"]["detail"]


async def test_the_same_request_twice_and_runs_that_tell_something(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    twin = await _saved(researcher, await _definition(researcher))
    runs = []
    for _ in range(3):
        stub.script(say("I did it."))
        runs.append((await researcher.post("/api/runs", json={"task_id": twin, "model_id": model_id})).json()["id"])
        await drain(platform)
    done = await _review(researcher, platform, twin)
    checks, facts = _checks(done), done["report"]["facts"]["runs"]
    assert checks["unique"]["status"] == "warn" and checks["unique"]["data"]["tasks"][0]["id"] == EASY_TASK
    assert (facts["count"], facts["solved"], facts["of_older_versions"]) == (3, 0, 0)
    assert checks["run_results"]["status"] == "warn" and "0 of 3 runs" in checks["run_results"]["detail"]
    assert checks["run_verifiers"]["status"] == "warn" and "priority_is_urgent" in checks["run_verifiers"]["detail"]
    assert checks["run_limits"]["status"] == "pass"
    # Runs of an earlier version say nothing about the present one.
    changed = await _definition(researcher)
    changed["user_prompt"] += " It is urgent."
    assert (await researcher.put(f"/api/tasks/{twin}", json={"definition": changed})).status_code == 200
    facts = (await _review(researcher, platform, twin))["report"]["facts"]["runs"]
    assert (facts["count"], facts["of_older_versions"]) == (0, 3)


# --------------------------------------------------------------------------- the opinion of a model
async def test_a_model_scores_the_task_and_explains_it(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    finding = {"severity": "low", "area": "request", "problem": "The customer is not named.", "suggestion": "Name the customer."}
    stub.script(opinion(4, findings=[finding]))
    done = await _review(researcher, platform, EASY_TASK, model_id=model_id, focus="Is the wording natural?")
    assert (done["status"], done["verdict"], done["score"], done["model_display_name"]) == ("completed", "ready", 4.0, "Stand-in model (tests)"), done["error"]
    answer = done["report"]["answer"]
    assert [score["id"] for score in answer["scores"]] == [criterion.id for criterion in CRITERIA] and answer["findings"] == [finding]
    assert done["tokens_in"] > 1000 and done["tokens_out"] > 10 and done["estimated_cost"] > 0 and done["findings"] == 1

    # The model got everything a person would look at, and the page can show exactly that.
    sent = stub.requests[0]
    assert [tool["function"]["name"] for tool in sent["tools"]] == ["submit_review"]
    assert done["shown"] == {"system": sent["messages"][0]["content"], "material": sent["messages"][1]["content"]}
    for part in ("Ticket T-1107 is about a checkout outage", "You are a support agent", "1. set_ticket_priority", "update tickets \"T-1107\"", "priority_is_urgent", "Fails before and passes after", "Is the wording natural?"):
        assert part in done["shown"]["material"], part
    assert "Is the wording natural?" not in done["shown"]["system"]


async def test_the_opinion_asks_for_attention_but_never_calls_a_task_invalid(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(opinion(5, scores={"clarity": {"score": 1, "reason": "Which outage?"}}, findings=[{"severity": "high", "area": "request", "problem": "The outage is not named.", "suggestion": "Name it."}]))
    done = await _review(researcher, platform, EASY_TASK, model_id=model_id)
    assert done["verdict"] == "needs_attention" and done["score"] == 4.5
    assert done["report"]["reasons"] == ["Clear request: 1 of 5. Which outage?", "The outage is not named."]


async def test_an_incomplete_answer_is_sent_back(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(opinion(without=("realism",)), say("Sorry, here it is."), opinion())
    done = await _review(researcher, platform, EASY_TASK, model_id=model_id)
    assert done["verdict"] == "ready" and done["report"]["answer"]["missing"] == []
    second, third = stub.requests[1]["messages"], stub.requests[2]["messages"]
    assert second[-1]["role"] == "tool" and "realism" in second[-1]["content"]
    assert third[-1]["role"] == "user" and "submit_review" in third[-1]["content"]

    # After the third attempt most of a review is better than none, and the gap is shown.
    stub.script(*[opinion(without=("realism",))] * 3)
    done = await _review(researcher, platform, EASY_TASK, model_id=model_id)
    assert done["status"] == "completed" and done["report"]["answer"]["missing"] == ["realism"]
    stub.script(*[say("No idea.")] * 3)
    done = await _review(researcher, platform, EASY_TASK, model_id=model_id)
    assert (done["status"], done["verdict"]) == ("error", None) and "usable review" in done["error"]["message"]
    assert _checks(done)["solvable"]["status"] == "pass"  # what the checks found is kept


async def test_an_unreachable_model_is_named_as_the_reason(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    stub.script(fail(401, "invalid key"))
    done = await _review(researcher, platform, EASY_TASK, model_id=model_id)
    assert done["status"] == "error" and done["error"]["kind"] == "model_error" and "invalid key" in done["error"]["message"]


# --------------------------------------------------------------------------- reviewing a run
async def test_a_run_is_reviewed_with_the_task_it_was_made_for(researcher: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str):
    task_id = await _saved(researcher, await _definition(researcher))
    stub.script(call("set_ticket_priority", {"ticket_id": "T-1107", "priority": "high"}), say("I raised T-1107."))
    run_id = (await researcher.post("/api/runs", json={"task_id": task_id, "model_id": model_id})).json()["id"]
    await drain(platform)
    changed = await _definition(researcher)
    changed["user_prompt"] = "Something else entirely about T-1107."
    await researcher.put(f"/api/tasks/{task_id}", json={"definition": changed})

    judgement = {"verdict": "too_strict", "cause": "verifiers", "explanation": "High would have been enough."}
    stub.script(opinion(), opinion(run=judgement))  # the first answer forgets the run
    done = await _review(researcher, platform, task_id, model_id=model_id, run_id=run_id)
    assert done["report"]["answer"]["run"] == judgement and done["verdict"] == "needs_attention"
    assert done["report"]["reasons"][-1] == "The run was judged too strictly: High would have been enough."
    material = done["shown"]["material"]
    assert "checkout outage" in material and "Something else entirely" not in material and done["outdated"] is True
    for part in ('call set_ticket_priority {"ticket_id":"T-1107","priority":"high"}', "priority_is_urgent (required): failed", "Final answer of the agent: I raised T-1107.", '"high"'):
        assert part in material, part
    # The history of the run is part of the history of the task.
    plain = await _review(researcher, platform, task_id)
    url = f"/api/tasks/{task_id}/reviews"
    assert [item["id"] for item in (await researcher.get(url)).json()["items"]] == [plain["id"], done["id"]]
    assert [item["id"] for item in (await researcher.get(url, params={"run_id": run_id})).json()["items"]] == [done["id"]]


async def test_what_cannot_be_reviewed(researcher: httpx.AsyncClient, platform: PlatformContext, scripted_model_id: str, stub: StubModel, model_id: str):
    async def refused(**body: Any) -> str:
        response = await researcher.post(f"/api/tasks/{EASY_TASK}/reviews", json=body)
        assert response.status_code in (404, 409, 422), response.text
        return response.text

    assert "replays golden solutions" in await refused(model_id=scripted_model_id)
    assert "no longer exists" in await refused(model_id="01ABCDEFGHJKMNPQRSTVWXYZ00")
    assert "was not found" in await refused(run_id="01ABCDEFGHJKMNPQRSTVWXYZ00")
    other = await _saved(researcher, await _definition(researcher))
    run = (await researcher.post("/api/runs", json={"task_id": other, "model_id": scripted_model_id})).json()
    assert "belongs to another task" in await refused(run_id=run["id"])
    await drain(platform)
    small = (await researcher.post("/api/models", json={**stub_model_body(stub, "Tiny"), "context_window": 4096})).json()["id"]
    assert "too small" in await refused(model_id=small)
    assert (await researcher.post("/api/tasks/nope/reviews", json={})).status_code == 404
    assert (await researcher.get(f"/api/tasks/{EASY_TASK}/reviews")).json()["items"] == []


# --------------------------------------------------------------------------- the history
async def test_stopping_deleting_and_whose_review_it_is(
    client_factory: Any, researcher: httpx.AsyncClient, admin: httpx.AsyncClient, viewer: httpx.AsyncClient, platform: PlatformContext, stub: StubModel, model_id: str
):
    stub.hold()
    started = (await researcher.post(f"/api/tasks/{EASY_TASK}/reviews", json={"model_id": model_id})).json()
    url = f"/api/reviews/{started['id']}"
    assert await asyncio.to_thread(stub.waiting.wait, 20)
    running = (await researcher.get(url)).json()
    assert (running["status"], running["stage"]) == ("running", "model") and running["checks"]["pass"] > 5  # the checks are shown at once
    assert (await researcher.post(f"/api/tasks/{EASY_TASK}/reviews", json={"model_id": model_id})).status_code == 409
    assert (await researcher.delete(url)).status_code == 409
    assert (await viewer.post(f"{url}/cancel")).status_code == 403
    assert (await researcher.post(f"{url}/cancel")).status_code == 200
    await drain(platform)
    stub.release()
    stopped = (await viewer.get(url)).json()
    assert stopped["status"] == "cancelled" and stopped["verdict"] is None and stopped["can_change"] is False
    assert (await viewer.post(f"/api/tasks/{EASY_TASK}/reviews", json={})).status_code == 403
    assert (await viewer.delete(url)).status_code == 403
    assert (await admin.delete(url)).status_code == 204
    assert (await researcher.get(url)).status_code == 404


async def test_a_review_is_out_of_date_once_the_task_changes(researcher: httpx.AsyncClient, platform: PlatformContext):
    definition = await _definition(researcher)
    task_id = await _saved(researcher, definition)
    done = await _review(researcher, platform, task_id)
    renamed = {**copy.deepcopy(definition), "name": "Another name"}
    await researcher.put(f"/api/tasks/{task_id}", json={"definition": renamed})
    assert (await researcher.get(f"/api/reviews/{done['id']}")).json()["outdated"] is False  # the name changes nothing
    renamed["user_prompt"] += " Please hurry."
    await researcher.put(f"/api/tasks/{task_id}", json={"definition": renamed})
    later = (await researcher.get(f"/api/reviews/{done['id']}")).json()
    assert later["outdated"] is True and "Please hurry" not in later["definition"]["user_prompt"]
    # A deleted task takes its reviews along.
    assert (await researcher.delete(f"/api/tasks/{task_id}")).json()["archived"] is False
    async with platform.sessions() as session:
        assert (await session.scalars(select(TaskReview).where(TaskReview.task_id == task_id))).all() == []


async def test_a_lost_worker_does_not_leave_a_review_running(researcher: httpx.AsyncClient, platform: PlatformContext):
    done = await _review(researcher, platform, EASY_TASK)
    async with platform.session() as session:
        row = await session.get(TaskReview, done["id"])
        row.status, row.verdict, row.heartbeat_at = "running", None, utcnow() - timedelta(minutes=10)
    assert await reap_stale_reviews(platform) == [done["id"]]
    lost = (await researcher.get(f"/api/reviews/{done['id']}")).json()
    assert lost["status"] == "error" and "stopped responding" in lost["error"]["message"]
    assert await reap_stale_reviews(platform) == []
    async with platform.sessions() as session:
        assert (await session.scalars(select(Run))).all() == []
