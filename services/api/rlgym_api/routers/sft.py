"""SFT authoring, review and datasets (D-73 … D-95): projects, trajectories a person writes against a real gym, their review, and the datasets made of them.

No route here takes a tool result: the platform runs every call and writes down what it returned. What a
route returns about a trajectory is the author's view (``sft_mgmt/view.py``) - what a model would see. The
database, what changed in it and the verifiers are behind ``/reveal``, which records that the author looked.
A model's draft of a turn is a proposal: none of its calls runs before the author accepts it.
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from rlgym_core import sft_export_schema, sft_thinking_field_problem
from rlgym_platform.context import PlatformContext
from rlgym_platform.errors import Conflict, Invalid
from rlgym_platform.models import User
from rlgym_platform.sft_mgmt import (
    catalog,
    coverage,
    datasets,
    drafting,
    export,
    model_review,
    projects,
    review,
    safety,
    submission,
    trajectories,
)
from rlgym_platform.sft_mgmt.permissions import DATA, MANAGE, READ, REVIEW, WRITE

from ..deps import get_platform, limited, log_action, sft

#: Who may call what is the table in ``sft_mgmt/permissions.py`` (D-85); the services decide the rest per trajectory.
reader, writer, reviewer, manager, analyst = sft(READ), sft(WRITE), sft(REVIEW), sft(MANAGE), sft(DATA)
working = limited("sft", permission=WRITE)
#: Freezing a dataset version reads an environment per kind of conversation; writing its files builds every line.
freezing = limited("sft-dataset", permission=MANAGE)
downloading = limited("sft-export", permission=DATA)
#: A draft is a model call: it costs time, and with a hosted model money.
drafting_limit = limited("sft-draft", permission=WRITE)
#: So is a model's opinion of a trajectory.
model_review_limit = limited("sft-draft", permission=REVIEW)

router = APIRouter(prefix="/sft", tags=["sft"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ArchiveBody(Payload):
    archived: bool = True


class ChangeBody(Payload):
    title: str | None = Field(None, max_length=200)
    #: Parts of ``SftSettings``. Another gym, database, clock, user or tool list runs every call again.
    settings: dict[str, Any] | None = None
    revision: int | None = None


class TurnBody(Payload):
    #: ``{role, content, thinking, tool_calls: [{name, arguments}]}``. A result cannot be sent.
    turn: dict[str, Any]
    #: The turn to put it behind; ``start`` for the top; left out for the end.
    after: str | None = Field(None, max_length=64)
    revision: int | None = None


class TurnChangeBody(Payload):
    #: The fields that change: ``content``, ``thinking``, ``tool_calls``.
    turn: dict[str, Any]
    revision: int | None = None


class MoveBody(Payload):
    after: str | None = Field(None, max_length=64)
    revision: int | None = None


class RevisionBody(Payload):
    revision: int | None = None


class ModelReviewBody(Payload):
    model_id: str = Field(min_length=1, max_length=26)


class AcknowledgeBody(Payload):
    #: Left out: every changed result.
    turn_id: str | None = Field(None, max_length=64)
    revision: int | None = None


class KeepBody(Payload):
    keep: bool = True
    revision: int | None = None


class ComposerBody(Payload):
    composer: dict[str, Any]


class SafetyBody(Payload):
    safety_relevant: bool
    risk_types: list[str] = Field(default_factory=list, max_length=20)
    #: Needed when the conversation is safety-relevant.
    expected_behavior: str | None = Field(None, max_length=64)
    severity: str | None = Field(None, max_length=64)
    safety_notes: str = Field("", max_length=10_000)
    revision: int | None = None


class TurnTagsBody(Payload):
    #: The whole list the turn should carry. Tags the platform sets itself are kept whatever is sent.
    tags: list[str] = Field(max_length=20)
    revision: int | None = None


class TwinBody(Payload):
    title: str | None = Field(None, max_length=200)
    #: The first user turn of the twin. Left out: the first user turn of the risky conversation, to be changed.
    first_message: str | None = Field(None, max_length=200_000)


class SubmitBody(Payload):
    #: check id → the written reason for handing in despite its warning.
    reasons: dict[str, str] = Field(default_factory=dict, max_length=20)
    revision: int | None = None


class DecisionBody(Payload):
    decision: Literal["approved", "returned", "rejected"]
    #: criterion id of the project's rubric → score. An approval needs every criterion.
    scores: dict[str, int] = Field(default_factory=dict, max_length=50)
    #: Ids of ``review.REASONS``. Needed, with a note, to return or reject.
    reasons: list[str] = Field(default_factory=list, max_length=20)
    note: str = Field("", max_length=5000)
    revision: int | None = None


class ReviewDraftBody(Payload):
    scores: dict[str, int] = Field(default_factory=dict, max_length=50)
    reasons: list[str] = Field(default_factory=list, max_length=20)
    note: str = Field("", max_length=5000)


class CommentBody(Payload):
    #: The turn the remark is about (a tool result is a turn of its own). Left out: the whole conversation.
    turn_id: str | None = Field(None, max_length=64)
    text: str = Field(min_length=1, max_length=5000)


class CommentChangeBody(Payload):
    text: str | None = Field(None, min_length=1, max_length=5000)
    resolved: bool | None = None


class DatasetChangeBody(Payload):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)


class AcceptDraftBody(Payload):
    #: The turn as the author changed it: ``{content, thinking, tool_calls}``. Left out: the draft as it is.
    turn: dict[str, Any] | None = None
    revision: int | None = None


class RejectDraftBody(Payload):
    reason: str = Field("", max_length=2000)


class RevealBody(Payload):
    what: Literal["database", "diff", "verifiers"]
    table: str | None = Field(None, max_length=200)
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=200)
    only_changed: bool = False


# --------------------------------------------------------------------------- projects
@router.get("/projects", summary="SFT projects with the number of trajectories in each state")
async def list_projects(
    include_archived: bool = False, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await projects.list_projects(session, actor, include_archived=include_archived)}


@router.post("/projects", status_code=201, summary="Create a project")
async def create_project(
    body: dict[str, Any], request: Request, actor: User = Depends(manager), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await projects.create(session, actor, body)
        await log_action(session, request, "sft.project.create", actor=actor, target_type="sft_project", target_id=row.id, detail={"name": row.name})
        return await projects.detail(session, actor, row.id)


@router.get("/projects/{project_id}", summary="One project: guidelines, rubric, defaults, thinking mode")
async def get_project(project_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await projects.detail(session, actor, project_id)


@router.patch("/projects/{project_id}", summary="Change a project. The thinking mode is fixed once a trajectory exists")
async def change_project(
    project_id: str, body: dict[str, Any], request: Request, actor: User = Depends(manager), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await projects.change(session, actor, project_id, body)
        await log_action(session, request, "sft.project.change", actor=actor, target_type="sft_project", target_id=project_id, detail={"fields": sorted(body)})
        await session.flush()
        return await projects.detail(session, actor, project_id)


@router.post("/projects/{project_id}/archive", summary="Archive a project, or restore it")
async def archive_project(
    project_id: str, body: ArchiveBody, request: Request, actor: User = Depends(manager), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await projects.set_archived(session, actor, project_id, body.archived)
        await log_action(session, request, "sft.project.archive", actor=actor, target_type="sft_project", target_id=project_id, detail={"archived": body.archived})
        await session.flush()
        return await projects.detail(session, actor, project_id)


@router.delete("/projects/{project_id}", status_code=204, summary="Delete a project that has no trajectories")
async def delete_project(project_id: str, request: Request, actor: User = Depends(manager), platform: PlatformContext = Depends(get_platform)) -> None:
    async with platform.session() as session:
        await projects.remove(session, actor, project_id)
        await log_action(session, request, "sft.project.delete", actor=actor, target_type="sft_project", target_id=project_id)


# --------------------------------------------------------------------------- trajectories
@router.get("/trajectories", summary="Trajectories, the latest change first")
async def list_trajectories(
    project_id: str | None = None,
    state: str | None = Query(None, max_length=12),
    mine: bool = False,
    q: str | None = Query(None, max_length=200),
    limit: int = Query(200, ge=1, le=500),
    actor: User = Depends(reader),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await trajectories.list_trajectories(session, actor, project_id=project_id, state=state, mine=mine, q=q, limit=limit)}


@router.post("/trajectories", status_code=201, summary="Start a trajectory on a fresh copy of a seed database")
async def create_trajectory(
    body: dict[str, Any], request: Request, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await trajectories.create(platform, session, actor, body)
        await log_action(
            session, request, "sft.trajectory.create", actor=actor, target_type="sft_trajectory", target_id=row.id, detail={"project": row.project_id, "gym": row.gym_id}
        )
        return await trajectories.detail(platform, session, actor, row.id)


@router.get("/trajectories/{trajectory_id}", summary="One trajectory as its author sees it: instructions, tools, turns")
async def get_trajectory(trajectory_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await trajectories.detail(platform, session, actor, trajectory_id)


@router.patch("/trajectories/{trajectory_id}", summary="Rename a trajectory or change its settings")
async def change_trajectory(
    trajectory_id: str, body: ChangeBody, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.change(platform, session, actor, trajectory_id, title=body.title, settings=body.settings, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id)


@router.delete("/trajectories/{trajectory_id}", status_code=204, summary="Delete a trajectory with its database copy")
async def delete_trajectory(
    trajectory_id: str, request: Request, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> None:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.remove(platform, session, actor, trajectory_id)
        await log_action(session, request, "sft.trajectory.delete", actor=actor, target_type="sft_trajectory", target_id=trajectory_id)


@router.put("/trajectories/{trajectory_id}/composer", summary="Save what is being typed and was not added yet")
async def save_composer(
    trajectory_id: str, body: ComposerBody, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        row = await trajectories.save_composer(session, actor, trajectory_id, body.composer)
        return {"saved": True, "revision": row.revision}


@router.post("/trajectories/{trajectory_id}/turns", status_code=201, summary="Add a user or assistant turn; its tool calls are run")
async def add_turn(
    trajectory_id: str, body: TurnBody, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.add_turn(platform, session, actor, trajectory_id, body.turn, after=body.after, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.patch("/trajectories/{trajectory_id}/turns/{turn_id}", summary="Change a user or assistant turn; later calls run again")
async def change_turn(
    trajectory_id: str, turn_id: str, body: TurnChangeBody, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.change_turn(platform, session, actor, trajectory_id, turn_id, body.turn, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.delete("/trajectories/{trajectory_id}/turns/{turn_id}", summary="Delete a turn (a result: its call); later calls run again")
async def delete_turn(
    trajectory_id: str,
    turn_id: str,
    revision: int | None = None,
    actor: User = Depends(working),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.remove_turn(platform, session, actor, trajectory_id, turn_id, revision=revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/trajectories/{trajectory_id}/turns/{turn_id}/move", summary="Move a turn; the calls run again in the new order")
async def move_turn(
    trajectory_id: str, turn_id: str, body: MoveBody, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.move_turn(platform, session, actor, trajectory_id, turn_id, after=body.after, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/trajectories/{trajectory_id}/turns/{turn_id}/keep", summary="Keep a failed call as an example of recovering from an error")
async def keep_failed_call(
    trajectory_id: str, turn_id: str, body: KeepBody, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.keep_error(session, actor, trajectory_id, turn_id, body.keep, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/trajectories/{trajectory_id}/acknowledge", summary="Confirm results that a replay changed")
async def acknowledge_changes(
    trajectory_id: str, body: AcknowledgeBody, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.acknowledge(session, actor, trajectory_id, body.turn_id, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/trajectories/{trajectory_id}/replay", summary="Put the database copy back to its start and run every call again")
async def replay_trajectory(
    trajectory_id: str, body: RevisionBody, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await trajectories.replay_all(platform, session, actor, trajectory_id, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/trajectories/{trajectory_id}/reveal", summary="Look at what a model would not see; recorded when the author does it")
async def reveal_hidden_state(
    trajectory_id: str, body: RevealBody, request: Request, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        shown = await trajectories.reveal(
            platform, session, actor, trajectory_id, body.what, table=body.table, page=body.page, page_size=body.page_size, only_changed=body.only_changed
        )
        if shown["recorded"]:
            await log_action(session, request, "sft.trajectory.reveal", actor=actor, target_type="sft_trajectory", target_id=trajectory_id, detail={"what": body.what})
        return shown


# --------------------------------------------------------------------------- safety tags, contrast pairs, adversarial seeds
# --------------------------------------------------------------------------- model-assisted drafting
@router.post("/trajectories/{trajectory_id}/drafts", status_code=202, summary="Ask the project's model to draft the next assistant turn. Nothing runs until it is accepted")
async def request_draft(
    trajectory_id: str, request: Request, body: RevisionBody | None = None, actor: User = Depends(drafting_limit), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        draft = await drafting.request(platform, session, actor, trajectory_id, revision=body.revision if body else None)
        await log_action(
            session, request, "sft.draft.request", actor=actor, target_type="sft_trajectory", target_id=trajectory_id, detail={"draft": draft.id, "model": draft.model_label}
        )
        made = drafting.serialize(draft)
    try:
        await platform.queue.enqueue("sft_draft", made["id"])
    except Exception:
        await drafting.could_not_queue(platform, made["id"])
        raise
    return made


@router.get("/trajectories/{trajectory_id}/drafts", summary="The model drafts of a trajectory, the latest first: what the model wrote and what the author made of it")
async def list_drafts(trajectory_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await drafting.list_for(session, actor, trajectory_id)}


@router.get("/drafts/{draft_id}", summary="One model draft: its state, what the model wrote, and what became of it")
async def get_draft(draft_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await drafting.detail(session, actor, draft_id)


@router.post("/drafts/{draft_id}/accept", summary="Take a draft over as the next turn, as it is or changed. Its tool calls run now; the turn says who wrote what")
async def accept_draft(
    draft_id: str, request: Request, body: AcceptDraftBody | None = None, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        trajectory_id = (await drafting.get_draft(session, draft_id)).trajectory_id
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        draft, _ = await drafting.accept(platform, session, actor, draft_id, turn=body.turn if body else None, revision=body.revision if body else None)
        await log_action(
            session, request, "sft.draft.accept", actor=actor, target_type="sft_trajectory", target_id=trajectory_id, detail={"draft": draft.id, "outcome": draft.status, "origin": draft.origin}
        )
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/drafts/{draft_id}/reject", summary="Throw a draft away, or stop one that is still being written. Nothing of it enters the conversation")
async def reject_draft(
    draft_id: str, request: Request, body: RejectDraftBody | None = None, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        draft = await drafting.reject(session, actor, draft_id, body.reason if body else "")
        await log_action(
            session, request, "sft.draft.reject", actor=actor, target_type="sft_trajectory", target_id=draft.trajectory_id, detail={"draft": draft.id, "outcome": draft.status}
        )
        await session.flush()
        return await trajectories.detail(platform, session, actor, draft.trajectory_id, with_context=False)


@router.get("/taxonomy", summary="The safety taxonomy: risk types, expected behaviours, severities and turn tags, with its version")
async def read_taxonomy(actor: User = Depends(reader)) -> dict[str, Any]:
    return safety.taxonomy()


@router.put("/trajectories/{trajectory_id}/safety", summary="Set the safety tags of a trajectory; every change is kept in its history")
async def set_safety_tags(
    trajectory_id: str, body: SafetyBody, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await safety.set_safety(session, actor, trajectory_id, body.model_dump(exclude={"revision"}), revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.put("/trajectories/{trajectory_id}/turns/{turn_id}/tags", summary="Set the safety tags of one turn")
async def set_turn_tags(
    trajectory_id: str, turn_id: str, body: TurnTagsBody, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await safety.set_turn_tags(session, actor, trajectory_id, turn_id, body.tags, revision=body.revision)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.get("/trajectories/{trajectory_id}/safety/history", summary="Who changed which safety tag from what to what, the latest first")
async def safety_history(trajectory_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        await trajectories.readable(session, trajectory_id, actor)
        return {"items": await safety.history(session, trajectory_id)}


@router.post("/trajectories/{trajectory_id}/twin", status_code=201, summary="Start the harmless twin of a risky conversation: same gym, database and settings")
async def create_twin(
    trajectory_id: str, body: TwinBody, request: Request, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        twin = await safety.create_twin(platform, session, actor, trajectory_id, body.model_dump())
        await log_action(session, request, "sft.trajectory.twin", actor=actor, target_type="sft_trajectory", target_id=twin.id, detail={"of": trajectory_id})
        await session.flush()
        return await trajectories.detail(platform, session, actor, twin.id)


@router.get("/projects/{project_id}/safety", summary="Safety tags of a project in numbers, and the risky examples without a harmless twin")
async def project_safety(project_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await safety.project_report(session, actor, project_id)


@router.get("/safety/gyms/{gym_id}", summary="What is known about the safety of a gym: destructive tools and adversarial seed databases")
async def gym_safety(gym_id: str, version: str | None = None, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await safety.gym_overview(platform, session, gym_id, version)


@router.post("/safety/gyms/{gym_id}/seeds/{seed_id}", summary="Add an adversarial seed database to a gym: its default data plus planted rows")
async def install_adversarial_seed(
    gym_id: str, seed_id: str, request: Request, actor: User = Depends(limited("upload", permission=MANAGE)), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        installed = await safety.install_seed(platform, session, actor, gym_id, seed_id)
        if installed["installed"]:
            await log_action(session, request, "sft.safety.seed_install", actor=actor, target_type="gym", target_id=gym_id, detail={"seed_id": seed_id})
        return installed


# --------------------------------------------------------------------------- checks, handing in, export
@router.post("/trajectories/{trajectory_id}/checks", summary="Run the automatic quality checks now; the calls run again on a fresh copy")
async def run_checks(trajectory_id: str, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        return await submission.run_checks(platform, session, actor, trajectory_id)


@router.post("/trajectories/{trajectory_id}/submit", summary="Hand a trajectory in: checks first; failures stop it, warnings need a reason")
async def submit_trajectory(
    trajectory_id: str, body: SubmitBody, request: Request, actor: User = Depends(working), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    # The report is kept even when the hand-in is refused, so the refusal is raised after the changes are stored.
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        outcome = await submission.submit(platform, session, actor, trajectory_id, reasons=body.reasons, revision=body.revision)
        if outcome["submitted"]:
            await log_action(
                session, request, "sft.trajectory.submit", actor=actor, target_type="sft_trajectory", target_id=trajectory_id, detail={"version": outcome["version"]}
            )
            await session.flush()
            return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)
    raise Conflict(outcome["message"], details={"code": outcome["code"], "report": outcome["report"], "missing": outcome.get("missing", [])})


@router.post("/trajectories/{trajectory_id}/withdraw", summary="Take a handed-in trajectory back, before anybody reviews it")
async def withdraw_trajectory(
    trajectory_id: str, body: RevisionBody, request: Request, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await submission.withdraw(session, actor, trajectory_id, revision=body.revision)
        await log_action(session, request, "sft.trajectory.withdraw", actor=actor, target_type="sft_trajectory", target_id=trajectory_id)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.get("/trajectories/{trajectory_id}/versions", summary="The frozen versions of a trajectory, written at every hand-in")
async def list_versions(trajectory_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        await trajectories.readable(session, trajectory_id, actor)
        return {"items": await submission.versions(session, trajectory_id)}


@router.get("/trajectories/{trajectory_id}/export", summary="The line this trajectory would be in an export, checked against the schema")
async def preview_export(
    trajectory_id: str,
    format: Literal["openai", "sharegpt"] | None = None,  # noqa: A002 - the name of the query parameter
    thinking_field: str | None = Query(None, min_length=1, max_length=64),
    strip_thinking: bool = False,
    actor: User = Depends(reader),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        await trajectories.readable(session, trajectory_id, actor)
        return await submission.export_preview(platform, session, trajectory_id, fmt=format, thinking_field=thinking_field, strip_thinking=strip_thinking)


@router.get("/export-schema", summary="The JSON Schema every exported line is checked against")
async def export_schema(
    format: Literal["openai", "sharegpt"] = "openai",  # noqa: A002 - the name of the query parameter
    thinking_field: str = Query(export.DEFAULT_THINKING_FIELD, min_length=1, max_length=64),
    actor: User = Depends(reader),
) -> dict[str, Any]:
    problem = sft_thinking_field_problem(format, thinking_field)
    if problem:
        raise Invalid(problem, details={"code": "EXPORT_SETTING"})
    return {"format": format, "thinking_field": thinking_field, "schema_version": export.SCHEMA_VERSION, "schema": sft_export_schema(format, thinking_field)}


# --------------------------------------------------------------------------- where a conversation can take place
@router.get("/catalog/gyms", summary="The gyms a conversation can take place in")
async def catalog_gyms(actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await catalog.list_gyms(session)}


@router.get("/catalog/gyms/{gym_id}", summary="One gym as the form for a new trajectory needs it: versions, seed databases and tools by name")
async def catalog_gym(gym_id: str, version: str | None = None, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await catalog.gym(platform, session, gym_id, version)


@router.get("/catalog/tasks", summary="The tasks of a gym a conversation can start from, by name")
async def catalog_tasks(gym_id: str = Query(max_length=48), actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await catalog.list_tasks(session, gym_id)}


@router.get("/catalog/tasks/{task_id}", summary="A task as a starting point: its environment and its prompt, without verifiers or solution")
async def catalog_task(task_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await catalog.task(session, task_id)


# --------------------------------------------------------------------------- a model's opinion of a trajectory
@router.get("/review/models", summary="The models that can be asked for an opinion of a trajectory: names only")
async def review_models(_: User = Depends(reviewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await model_review.models(session)}


@router.post("/trajectories/{trajectory_id}/model-reviews", status_code=202, summary="Ask a model for its opinion of a handed-in trajectory. It decides nothing")
async def request_model_review(
    trajectory_id: str, body: ModelReviewBody, request: Request, actor: User = Depends(model_review_limit), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        made_row = await model_review.request(session, actor, trajectory_id, body.model_id)
        await log_action(
            session, request, "sft.model_review.request", actor=actor, target_type="sft_trajectory", target_id=trajectory_id, detail={"model_review": made_row.id, "model": made_row.model_label}
        )
        made = model_review.serialize(made_row)
    try:
        await platform.queue.enqueue("sft_model_review", made["id"])
    except Exception:
        await model_review.could_not_queue(platform, made["id"])
        raise
    return made


@router.get("/trajectories/{trajectory_id}/model-reviews", summary="The opinions models gave of a trajectory, the latest first")
async def list_model_reviews(trajectory_id: str, actor: User = Depends(reader), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await model_review.list_for(session, actor, trajectory_id)


# --------------------------------------------------------------------------- review
@router.get("/review/queue", summary="Trajectories that wait for a review or are in one, the longest wait first; or the decided ones")
async def review_queue(
    project_id: str | None = None,
    show: Literal["waiting", "decided"] = "waiting",
    limit: int = Query(200, ge=1, le=500),
    actor: User = Depends(reviewer),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await review.queue(session, actor, project_id=project_id, show=show, limit=limit), "reasons": review.REASONS}


@router.get("/review/dashboard", summary="The review in numbers: states, decisions, rates, time, reasons. Counted from the rows")
async def review_dashboard(project_id: str | None = None, actor: User = Depends(analyst), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await review.dashboard(session, actor, project_id=project_id)


@router.post("/trajectories/{trajectory_id}/review/start", summary="Take a handed-in trajectory to review it. Not your own, unless the project is in solo mode")
async def start_review(
    trajectory_id: str, body: RevisionBody, request: Request, actor: User = Depends(reviewer), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        taken = await review.start(session, actor, trajectory_id, revision=body.revision)
        await log_action(session, request, "sft.review.start", actor=actor, target_type="sft_trajectory", target_id=trajectory_id, detail={"self_reviewed": taken.self_reviewed})
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.post("/trajectories/{trajectory_id}/review/release", summary="Give a trajectory back to the queue without a decision")
async def release_review(trajectory_id: str, request: Request, actor: User = Depends(reviewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await review.release(session, actor, trajectory_id)
        await log_action(session, request, "sft.review.release", actor=actor, target_type="sft_trajectory", target_id=trajectory_id)
        await session.flush()
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.put("/trajectories/{trajectory_id}/review", summary="Keep the scores, reasons and note of a review that is not decided yet")
async def save_review(trajectory_id: str, body: ReviewDraftBody, actor: User = Depends(reviewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        await review.save_draft(session, actor, trajectory_id, body.model_dump())
        return {"saved": True}


@router.post("/trajectories/{trajectory_id}/review/decision", summary="Approve, return or reject the trajectory under review; the decision freezes a version")
async def decide_review(
    trajectory_id: str, body: DecisionBody, request: Request, actor: User = Depends(limited("sft", permission=REVIEW)), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    # As with a hand-in: a report made on the way is kept even when the decision is refused.
    async with trajectories.exclusive(platform, trajectory_id), platform.session() as session:
        outcome = await review.decide(platform, session, actor, trajectory_id, body.model_dump(exclude={"revision"}), revision=body.revision)
        if outcome["decided"]:
            await log_action(
                session,
                request,
                f"sft.review.{outcome['decision']}",
                actor=actor,
                target_type="sft_trajectory",
                target_id=trajectory_id,
                detail={"version": outcome["version"], "self_reviewed": outcome["self_reviewed"]},
            )
            await session.flush()
            return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)
    raise Conflict(outcome["message"], details={"code": outcome["code"], "report": outcome["report"]})


@router.post("/trajectories/{trajectory_id}/comments", status_code=201, summary="A reviewer's remark on a turn, or on the whole conversation")
async def add_comment(trajectory_id: str, body: CommentBody, actor: User = Depends(reviewer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        await review.add_comment(session, actor, trajectory_id, turn_id=body.turn_id, text=body.text)
        return await trajectories.detail(platform, session, actor, trajectory_id, with_context=False)


@router.patch("/comments/{comment_id}", summary="Reword a remark, or mark it as dealt with")
async def change_comment(comment_id: str, body: CommentChangeBody, actor: User = Depends(writer), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        comment = await review.change_comment(session, actor, comment_id, text=body.text, resolved=body.resolved)
        await session.flush()
        return await trajectories.detail(platform, session, actor, comment.trajectory_id, with_context=False)


@router.delete("/comments/{comment_id}", status_code=204, summary="Delete a remark of your own while the review is open")
async def delete_comment(comment_id: str, actor: User = Depends(reviewer), platform: PlatformContext = Depends(get_platform)) -> None:
    async with platform.session() as session:
        await review.remove_comment(session, actor, comment_id)


# --------------------------------------------------------------------------- datasets
@router.get("/datasets", summary="Datasets with their latest version")
async def list_datasets(project_id: str | None = None, actor: User = Depends(analyst), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return {"items": await datasets.list_datasets(session, actor, project_id=project_id), "max_items": datasets.MAX_ITEMS}


@router.post("/datasets/preview", summary="What a selection would hold: counts, splits, warnings. Nothing is stored")
async def preview_dataset(body: dict[str, Any], actor: User = Depends(analyst), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await datasets.preview(session, body)


@router.post("/datasets", status_code=201, summary="A new dataset with its first version: the approved trajectories that match, frozen")
async def create_dataset(body: dict[str, Any], request: Request, actor: User = Depends(freezing), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        row = await datasets.create(platform, session, actor, body)
        await session.flush()
        made = await datasets.detail(session, actor, row.id)
        await log_action(
            session, request, "sft.dataset.create", actor=actor, target_type="sft_dataset", target_id=row.id,
            detail={"name": row.name, "examples": made["latest"]["counts"]["total"], "content_hash": made["latest"]["content_hash"]},
        )
        return made


@router.get("/datasets/{dataset_id}", summary="One dataset and all its versions")
async def get_dataset(dataset_id: str, actor: User = Depends(analyst), platform: PlatformContext = Depends(get_platform)) -> dict[str, Any]:
    async with platform.session() as session:
        return await datasets.detail(session, actor, dataset_id)


@router.patch("/datasets/{dataset_id}", summary="Rename a dataset or change its description. Versions cannot be changed")
async def change_dataset(
    dataset_id: str, body: DatasetChangeBody, request: Request, actor: User = Depends(manager), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        await datasets.change(session, actor, dataset_id, name=body.name, description=body.description)
        await log_action(session, request, "sft.dataset.change", actor=actor, target_type="sft_dataset", target_id=dataset_id)
        await session.flush()
        return await datasets.detail(session, actor, dataset_id)


@router.delete("/datasets/{dataset_id}", status_code=204, summary="Delete a dataset with all its versions")
async def delete_dataset(dataset_id: str, request: Request, actor: User = Depends(manager), platform: PlatformContext = Depends(get_platform)) -> None:
    async with platform.session() as session:
        await datasets.remove(session, actor, dataset_id)
        await log_action(session, request, "sft.dataset.delete", actor=actor, target_type="sft_dataset", target_id=dataset_id)


@router.post("/datasets/{dataset_id}/versions", status_code=201, summary="A further version: the selection is made again, now")
async def add_dataset_version(
    dataset_id: str, body: dict[str, Any], request: Request, actor: User = Depends(freezing), platform: PlatformContext = Depends(get_platform)
) -> dict[str, Any]:
    async with platform.session() as session:
        version = await datasets.add_version(platform, session, actor, dataset_id, body)
        await log_action(
            session, request, "sft.dataset.version", actor=actor, target_type="sft_dataset", target_id=dataset_id,
            detail={"version": version.version, "examples": version.counts["total"], "content_hash": version.content_hash},
        )
        await session.flush()
        return await datasets.detail(session, actor, dataset_id)


@router.get("/datasets/{dataset_id}/versions/{number}/items", summary="The examples of a version in the order of the lines, without their text")
async def dataset_items(
    dataset_id: str,
    number: int,
    split: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    actor: User = Depends(analyst),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await datasets.items(session, dataset_id, number, split=split, limit=limit, offset=offset)


@router.get("/datasets/{dataset_id}/versions/{number}/manifest", summary="The manifest of a version's files in one format: counts, split seed, schema version, hashes")
async def dataset_manifest(
    dataset_id: str,
    number: int,
    format: str | None = Query(None, max_length=12),
    thinking_field: str | None = Query(None, max_length=64),
    strip_thinking: bool = False,
    actor: User = Depends(downloading),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        made = await datasets.export_files(session, dataset_id, number, fmt=format, thinking_field=thinking_field, strip_thinking=strip_thinking)
        return made["manifest"]


@router.get("/datasets/{dataset_id}/versions/{number}/export", summary="The files of a version as a zip: a JSONL file per split and manifest.json")
async def dataset_export(
    dataset_id: str,
    number: int,
    request: Request,
    format: str | None = Query(None, max_length=12),
    thinking_field: str | None = Query(None, max_length=64),
    strip_thinking: bool = False,
    actor: User = Depends(downloading),
    platform: PlatformContext = Depends(get_platform),
) -> Response:
    async with platform.session() as session:
        made = await datasets.export_files(session, dataset_id, number, fmt=format, thinking_field=thinking_field, strip_thinking=strip_thinking)
        manifest = made["manifest"]
        await log_action(
            session, request, "sft.dataset.export", actor=actor, target_type="sft_dataset", target_id=dataset_id,
            detail={"version": number, "format": manifest["format"], "thinking_stripped": manifest["thinking_stripped"], "files_hash": manifest["files_hash"]},
        )
    return Response(datasets.archive(made), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{made["name"]}.zip"'})


@router.get("/coverage", summary="Examples per gym, tool, difficulty and risk type, and where there are none")
async def coverage_report(
    project_id: str | None = None,
    scope: Literal["approved", "all"] = "approved",
    actor: User = Depends(analyst),
    platform: PlatformContext = Depends(get_platform),
) -> dict[str, Any]:
    async with platform.session() as session:
        return await coverage.report(platform, session, actor, project_id=project_id, scope=scope)
