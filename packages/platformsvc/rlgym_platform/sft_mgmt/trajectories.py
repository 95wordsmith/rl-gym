"""Trajectories of an SFT project (D-73, D-74, D-75): conversations a person writes against a real gym.

The person writes the user turns, the assistant's text and the assistant's tool calls. The platform runs the
calls on a database copy that belongs to the trajectory and writes down what they returned. Every change is
saved at once, so a draft can be closed and resumed. When earlier turns change, the copy goes back to its
start and the calls run again (``replay.py``); results that differ from before are marked until the author
has looked at them.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from rlgym_core import EpisodeConfig, InitialStateRef, SftSettings, SftToolCall, SftTurn, TaskDefinition
from rlgym_envruntime import Environment, EpisodeConfigError, EpisodeStateError, GymPackage
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import new_id, utcnow
from ..db_mgmt import instances
from ..errors import Conflict, Forbidden, Invalid, NotFound
from ..gym_mgmt import system_messages
from ..gym_mgmt.service import runnable_package
from ..models import (
    EnvInstance,
    SftComment,
    SftDraft,
    SftProject,
    SftReview,
    SftTagEvent,
    SftTrajectory,
    SftVersion,
    Task,
    User,
)
from ..task_mgmt import service as tasks
from . import origin, permissions, projects, replay, view

T = TypeVar("T")

KIND = "sft"
#: A pause longer than this between two changes is not counted as time spent writing.
ACTIVE_GAP_SECONDS = 300
MAX_COMPOSER_CHARS = 300_000
HIDDEN_PARTS = ("database", "diff", "verifiers")

RESULTS_ARE_NOT_TYPED = (
    "Tool results are never typed or edited by hand. The platform runs the call and writes down what it returned. "
    "To get another result, change the call, or remove it."
)
STALE = "This trajectory was changed somewhere else in the meantime. Reload it and repeat the change."


# --------------------------------------------------------------------------- what a person may send
class CallData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: The id of a call the turn already has. Left out for a new call.
    id: str | None = Field(None, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    arguments: dict[str, Any] = Field(default_factory=dict)


class TurnData(BaseModel):
    """A user or assistant turn as it is written. There is no field for a result, on purpose."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"] | None = None
    content: str | None = Field(None, max_length=200_000)
    thinking: str | None = Field(None, max_length=200_000)
    tool_calls: list[CallData] | None = Field(None, max_length=20)


class NewTrajectory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=26)
    title: str = Field("", max_length=200)
    #: A task of the platform this conversation solves. Its gym, starting state and prompt become the defaults.
    task_id: str | None = Field(None, max_length=120)
    #: ``SftSettings``; with a task, only what differs from the task.
    settings: dict[str, Any] = Field(default_factory=dict)
    #: The first user turn. Left out with a task: the task's prompt.
    first_message: str | None = Field(None, max_length=200_000)


def _parse(model: type[BaseModel], data: Any, what: str) -> Any:
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        errors = [
            {"path": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors(include_url=False, include_input=False)
        ]
        summary = "; ".join(f"{e['path']}: {e['message']}" for e in errors[:5])
        raise Invalid(f"{what} is invalid: {summary}", details={"errors": errors}) from exc


def _refuse_results(data: Any) -> None:
    if isinstance(data, dict) and (data.get("role") == "tool" or any(key in data for key in ("result", "previous_result", "tool_call_id"))):
        raise Invalid(RESULTS_ARE_NOT_TYPED, details={"code": "RESULTS_ARE_NOT_TYPED"})


# --------------------------------------------------------------------------- access
def exclusive(platform: PlatformContext, trajectory_id: str) -> asyncio.Lock:
    """One change at a time per trajectory: two tabs must not run calls on the same copy at once."""
    return instances.instance_lock(platform, f"sft-trajectory:{trajectory_id}")


async def get_trajectory(session: AsyncSession, trajectory_id: str) -> SftTrajectory:
    row = await session.get(SftTrajectory, trajectory_id)
    if row is None:
        raise NotFound(f"Trajectory {trajectory_id!r} was not found.")
    return row


async def readable(session: AsyncSession, trajectory_id: str, actor: User) -> SftTrajectory:
    """The trajectory, when ``actor`` may read it. An annotator reads what they wrote themselves (D-85)."""
    row = await get_trajectory(session, trajectory_id)
    if permissions.sees_only_own(actor.role) and row.author_id != actor.id:
        raise Forbidden("Annotators see the trajectories they wrote themselves.", details={"code": "NOT_YOURS"})
    return row


async def editable(session: AsyncSession, trajectory_id: str, actor: User, revision: int | None = None) -> SftTrajectory:
    """The trajectory, when ``actor`` may change it now: its author or an administrator, while it is a draft."""
    row = await get_trajectory(session, trajectory_id)
    if row.author_id != actor.id and actor.role != "admin":
        raise Forbidden("This trajectory belongs to someone else.")
    if row.state not in view.EDITABLE_STATES:
        raise Conflict(f"This trajectory is {row.state.replace('_', ' ')} and cannot be changed.", details={"code": "NOT_EDITABLE", "state": row.state})
    if revision is not None and revision != row.revision:
        raise Conflict(STALE, details={"code": "STALE", "revision": row.revision})
    return row


def touch(row: SftTrajectory, actor: User) -> None:
    """Count the time since the last change as time spent writing, unless the author was away."""
    if actor.id != row.author_id:
        return
    now = utcnow()
    if row.last_activity_at is not None:
        gap = (now - row.last_activity_at).total_seconds()
        if 0 < gap <= ACTIVE_GAP_SECONDS:
            row.active_seconds += round(gap)
    row.last_activity_at = now


def turns_of(row: SftTrajectory) -> list[SftTurn]:
    return [SftTurn.model_validate(turn) for turn in row.turns or []]


def _stored(turns: list[SftTurn]) -> list[dict[str, Any]]:
    # Without the empty fields: a project without thinking mode stores no thinking key at all.
    return [turn.model_dump(mode="json", exclude_none=True) for turn in turns]


# --------------------------------------------------------------------------- the environment of a trajectory
def _as_task(settings: SftSettings) -> TaskDefinition:
    return TaskDefinition(
        name="SFT trajectory",
        gym=settings.gym,
        system_message=settings.system_message or "",
        user_prompt="(written by the author)",
        initial_state=settings.initial_state,
        acting_principal_override=settings.acting_principal_override,
        episode=settings.episode,
        tool_policy=settings.tool_policy,
    )


async def _task_definition(session: AsyncSession, task_id: str | None) -> TaskDefinition | None:
    row = await session.get(Task, task_id) if task_id else None
    return tasks.definition_of(row) if row is not None else None


async def _complete(
    platform: PlatformContext, session: AsyncSession, settings: SftSettings, *, project: SftProject, task: TaskDefinition | None
) -> tuple[SftSettings, GymPackage, InitialStateRef]:
    """Fill in the gym version, the seed database and the system message, and refuse what cannot work."""
    settings = settings.model_copy(deep=True)
    package = await runnable_package(platform, session, settings.gym.id, settings.gym.version)
    settings.gym.version = package.version
    if settings.initial_state.type == "gym_default":
        # "The default" can be another database tomorrow; the trajectory keeps the one it was written on.
        settings.initial_state = InitialStateRef(type="seed_database", seed_id=platform.envs.seeds.default_id(package))
    if settings.system_message is None:
        settings.system_message = (
            project.default_system_message
            or (task.system_message if task is not None and task.system_message.strip() else None)
            or (await system_messages.describe(session, package))["content"]
        )
    problems = tasks.gym_problems(_as_task(settings), package)
    if problems:
        raise Invalid("; ".join(problems), details={"errors": [{"path": "tool_policy", "message": problem} for problem in problems]})
    ref, _ = await tasks.resolve_initial_state(platform, session, settings.initial_state, package)
    return settings, package, ref


def _episode_config(settings: SftSettings) -> EpisodeConfig:
    return EpisodeConfig(
        initial_time=settings.episode.initial_time,
        acting_principal_override=settings.acting_principal_override,
        limits=instances.EXPLORER_LIMITS,
        tool_policy=settings.tool_policy,
        enforce_step_limit=False,
        step_diff=False,
    )


async def _has_copy(platform: PlatformContext, row: SftTrajectory) -> bool:
    return bool(row.instance_id) and await asyncio.to_thread(platform.envs.exists, row.instance_id)


async def _drop_copy(platform: PlatformContext, session: AsyncSession, row: SftTrajectory) -> None:
    if not row.instance_id:
        return
    instance = await session.get(EnvInstance, row.instance_id)
    async with instances.instance_lock(platform, row.instance_id):
        await asyncio.to_thread(platform.envs.delete, row.instance_id)
    if instance is not None:
        instance.status, instance.deleted_at = "deleted", utcnow()
    platform.extras.get("instance_locks", {}).pop(row.instance_id, None)
    row.instance_id = None


async def _sync(
    platform: PlatformContext,
    session: AsyncSession,
    row: SftTrajectory,
    wanted: list[SftTurn],
    before: list[SftTurn],
    *,
    settings: SftSettings | None = None,
    from_start: bool = False,
) -> None:
    """Run what has to run on the trajectory's copy, and store the conversation with its results."""
    project = await projects.get_project(session, row.project_id)
    task = await _task_definition(session, row.task_id)
    settings, package, ref = await _complete(platform, session, settings or SftSettings.model_validate(row.settings), project=project, task=task)
    if (package.id, package.version) != (row.gym_id, row.gym_version):
        await _drop_copy(platform, session, row)  # another gym is another database
    config = _episode_config(settings)
    known, ran = replay.results_by_call(before), replay.executed(before)

    def restart(env: Environment) -> None:
        env.reset(seed=settings.episode.seed, initial_state=ref, episode_config=config)

    if await _has_copy(platform, row):
        turns, facts = await instances.with_env(
            platform, row.instance_id or "", None, lambda env: replay.synchronise(env, wanted, known, ran, restart, from_start=from_start)
        )
    else:
        await _drop_copy(platform, session, row)
        instance_id = f"sft_{new_id().lower()}"
        label = f"SFT trajectory {row.id}"

        def build() -> tuple[list[SftTurn], dict[str, Any]]:
            env = platform.envs.create(package.id, package.version, instance_id=instance_id, kind=KIND, label=label)
            try:
                return replay.synchronise(env, wanted, known, ran, restart, from_start=True)
            except BaseException:
                env.release()
                platform.envs.delete(instance_id)
                raise
            finally:
                env.release()

        try:
            turns, facts = await asyncio.to_thread(build)
        except EpisodeConfigError as exc:
            raise Invalid(str(exc)) from exc
        except EpisodeStateError as exc:
            raise Conflict(str(exc), details={"code": exc.code}) from exc
        session.add(EnvInstance(id=instance_id, gym_id=package.id, gym_version=package.version, kind=KIND, label=label, created_by=row.author_id))
        row.instance_id = instance_id

    instance = await session.get(EnvInstance, row.instance_id) if row.instance_id else None
    if instance is not None:
        instance.last_used_at = utcnow()
    row.turns = _stored(turns)
    row.settings = settings.model_dump(mode="json")
    row.environment = facts
    await _follow_drafts(session, row, turns)
    row.gym_id, row.gym_version = package.id, package.version
    row.revision += 1


async def _follow_drafts(session: AsyncSession, row: SftTrajectory, turns: list[SftTurn]) -> None:
    """Keep the final text of every model draft that became a turn in step with that turn (D-94).

    The draft table then always holds the pair "what the model wrote" and "what the author made of it", also
    when the author changes the turn long after taking it over. A turn that is deleted leaves ``removed``.
    """
    drafts = (await session.scalars(select(SftDraft).where(SftDraft.trajectory_id == row.id, SftDraft.status.in_(("accepted", "edited"))))).all()
    present = {turn.id: turn for turn in turns}
    for draft in drafts:
        turn = present.get(draft.turn_id or "")
        if turn is None:
            draft.status, draft.turn_id = "removed", None
            continue
        final = origin.payload(turn)
        if final != draft.final:
            draft.final, draft.status = final, "edited"
        draft.origin = origin.labels(turn)


# --------------------------------------------------------------------------- writing turns
def _new_calls(calls: list[CallData], existing: list[SftToolCall]) -> list[SftToolCall]:
    """A call that stays as it was keeps its id, and with it its result. A changed call is a new call."""
    known = {call.id: call for call in existing}
    made: list[SftToolCall] = []
    for data in calls:
        call = SftToolCall(id=data.id or replay.new_call_id(), name=data.name.strip(), arguments=data.arguments)
        old = known.get(data.id or "")
        if old is None or replay.signature(old) != replay.signature(call) or any(call.id == other.id for other in made):
            call = call.model_copy(update={"id": replay.new_call_id()})
        made.append(call)
    return made


def _checked_turn(row: SftTrajectory, turn: SftTurn) -> SftTurn:
    if turn.role == "user":
        if not turn.content.strip():
            raise Invalid("A user turn needs a text.")
        return turn
    if not turn.content.strip() and not turn.tool_calls:
        raise Invalid("An assistant turn needs a text, a tool call, or both.")
    if row.thinking_mode:
        if not (turn.thinking or "").strip():
            raise Invalid(
                "This project uses thinking mode: every assistant turn needs its thinking.",
                details={"code": "THINKING_REQUIRED", "errors": [{"path": "thinking", "message": "Write the thinking for this turn."}]},
            )
        turn.thinking_origin = turn.thinking_origin or "human"
    elif turn.thinking is not None:
        raise Invalid("This project does not use thinking mode, so a turn cannot carry thinking.", details={"code": "THINKING_NOT_USED"})
    return turn


def _find(turns: list[SftTurn], turn_id: str) -> SftTurn:
    for turn in turns:
        if turn.id == turn_id:
            return turn
    raise NotFound(f"This trajectory has no turn {turn_id!r}.")


def _owner_of(turns: list[SftTurn], call_id: str | None) -> SftTurn:
    for turn in turns:
        if any(call.id == call_id for call in turn.tool_calls):
            return turn
    raise NotFound("The call this result belongs to is gone.")


def _place(wanted: list[SftTurn], everything: list[SftTurn], after: str | None) -> int:
    """Where a turn goes: at the end, at the ``start``, or behind the turn ``after`` (and behind its results)."""
    if after is None:
        return len(wanted)
    if after == "start":
        return 0
    anchor = _find(everything, after)
    if anchor.role == "tool":
        anchor = _owner_of(everything, anchor.tool_call_id)
    return next(index for index, turn in enumerate(wanted) if turn.id == anchor.id) + 1


async def add_turn(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User,
    trajectory_id: str,
    data: Any,
    *,
    after: str | None = None,
    revision: int | None = None,
    label: Callable[[SftTurn], None] | None = None,
) -> SftTrajectory:
    """Add a user turn or an assistant turn. The calls of an assistant turn are run, in order, right away.

    ``label`` is for a turn that is taken over from a model's draft: it sets who wrote what (``drafting.accept``).
    A request cannot set it, so a turn that arrives through the API alone is always a person's.
    """
    _refuse_results(data)
    row = await editable(session, trajectory_id, actor, revision)
    body: TurnData = _parse(TurnData, data, "The turn")
    if body.role is None:
        raise Invalid("Say who speaks: role is 'user' or 'assistant'.")
    turn = SftTurn(id=replay.new_turn_id(), role=body.role, content=body.content or "", thinking=body.thinking)
    if body.role == "assistant":
        turn.tool_calls = _new_calls(body.tool_calls or [], [])
    elif body.tool_calls or body.thinking is not None:
        raise Invalid("A user turn is text only.")
    if label is not None:
        label(turn)
    turn = _checked_turn(row, turn)
    before = turns_of(row)
    wanted = replay.authored(before)
    wanted.insert(_place(wanted, before, after), turn)
    await _sync(platform, session, row, wanted, before)
    touch(row, actor)
    return row


async def change_turn(
    platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, turn_id: str, data: Any, *, revision: int | None = None
) -> SftTrajectory:
    """Change what a turn says or calls. When the calls change, everything after them is run again."""
    _refuse_results(data)
    row = await editable(session, trajectory_id, actor, revision)
    before = turns_of(row)
    turn = _find(before, turn_id)
    if turn.role == "tool":
        raise Invalid(RESULTS_ARE_NOT_TYPED, details={"code": "RESULTS_ARE_NOT_TYPED"})
    body: TurnData = _parse(TurnData, data, "The turn")
    if body.role is not None and body.role != turn.role:
        raise Invalid("A turn keeps its role. Delete it and add another one instead.")
    fields = body.model_fields_set
    changed = turn.model_copy(deep=True)
    if "content" in fields:
        changed.content = body.content or ""
    if "thinking" in fields:
        changed.thinking = body.thinking
        changed.thinking_origin = None if body.thinking is None else changed.thinking_origin
    if "tool_calls" in fields:
        if turn.role == "user" and body.tool_calls:
            raise Invalid("A user turn is text only.")
        changed.tool_calls = _new_calls(body.tool_calls or [], turn.tool_calls)
    origin.label_changed(turn, changed)  # a model's draft that a person changes is an edited draft from here on
    changed = _checked_turn(row, changed)
    wanted = [changed if item.id == turn_id else item for item in replay.authored(before)]
    await _sync(platform, session, row, wanted, before)
    touch(row, actor)
    return row


async def remove_turn(
    platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, turn_id: str, *, revision: int | None = None
) -> SftTrajectory:
    """Delete a turn. Deleting a result deletes its call; the calls after it are run again."""
    row = await editable(session, trajectory_id, actor, revision)
    before = turns_of(row)
    turn = _find(before, turn_id)
    wanted = replay.authored(before)
    if turn.role == "tool":
        owner = _owner_of(before, turn.tool_call_id)
        left = owner.model_copy(update={"tool_calls": [call for call in owner.tool_calls if call.id != turn.tool_call_id]})
        wanted = [item for item in (left if item.id == owner.id else item for item in wanted) if item.content.strip() or item.tool_calls]
    else:
        wanted = [item for item in wanted if item.id != turn_id]
    await _sync(platform, session, row, wanted, before)
    touch(row, actor)
    return row


async def move_turn(
    platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, turn_id: str, *, after: str | None, revision: int | None = None
) -> SftTrajectory:
    """Move a turn behind another one (``start``: to the top; nothing: to the end). Its results move with it."""
    row = await editable(session, trajectory_id, actor, revision)
    before = turns_of(row)
    turn = _find(before, turn_id)
    if turn.role == "tool":
        raise Invalid("A result stays with its call. Move the assistant turn that makes the call.")
    if after == turn_id:
        raise Invalid("A turn cannot be moved behind itself.")
    wanted = [item for item in replay.authored(before) if item.id != turn_id]
    rest = [item for item in before if item.id != turn_id and item.tool_call_id not in {call.id for call in turn.tool_calls}]
    wanted.insert(_place(wanted, rest, after), turn)
    await _sync(platform, session, row, wanted, before)
    touch(row, actor)
    return row


async def replay_all(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, *, revision: int | None = None) -> SftTrajectory:
    """Put the copy back to its start and run every call again."""
    row = await editable(session, trajectory_id, actor, revision)
    before = turns_of(row)
    await _sync(platform, session, row, replay.authored(before), before, from_start=True)
    touch(row, actor)
    return row


async def acknowledge(
    session: AsyncSession, actor: User, trajectory_id: str, turn_id: str | None = None, *, revision: int | None = None
) -> SftTrajectory:
    """The author has looked at a result that a replay changed (``turn_id`` left out: at all of them)."""
    row = await editable(session, trajectory_id, actor, revision)
    turns = turns_of(row)
    if turn_id is not None and _find(turns, turn_id).role != "tool":
        raise Invalid("Only results can be confirmed.")
    for turn in turns:
        if turn.role == "tool" and turn_id in (None, turn.id):
            turn.changed_by_replay, turn.previous_result = False, None
    row.turns = _stored(turns)
    row.revision += 1
    touch(row, actor)
    return row


async def keep_error(
    session: AsyncSession, actor: User, trajectory_id: str, turn_id: str, keep: bool, *, revision: int | None = None
) -> SftTrajectory:
    """Keep a failed call in the conversation on purpose, as an example of recovering from an error."""
    row = await editable(session, trajectory_id, actor, revision)
    turns = turns_of(row)
    turn = _find(turns, turn_id)
    if turn.role != "tool" or turn.result is None or turn.result.ok:
        raise Invalid("Only a call that failed can be kept as an example of recovering from an error.")
    turn.kept_error = keep
    turn.tags = [tag for tag in turn.tags if tag != replay.ERROR_RECOVERY] + ([replay.ERROR_RECOVERY] if keep else [])
    row.turns = _stored(turns)
    row.revision += 1
    touch(row, actor)
    return row


async def save_composer(session: AsyncSession, actor: User, trajectory_id: str, composer: dict[str, Any]) -> SftTrajectory:
    """Remember what the author is typing and has not added yet, so that nothing is lost when the page closes."""
    row = await editable(session, trajectory_id, actor)
    if len(json.dumps(composer, ensure_ascii=False)) > MAX_COMPOSER_CHARS:
        raise Invalid("The text that is being written is too long to be saved as a draft.")
    row.composer = composer
    touch(row, actor)
    return row


# --------------------------------------------------------------------------- creating, changing, deleting
#: Starting data whose choice needs no look at the platform's own lists (snapshots, uploads, runs).
OPEN_STARTS = ("gym_default", "seed_database")


def _start_allowed(actor: User, wanted: InitialStateRef, given: InitialStateRef | None) -> None:
    """An annotator starts from a seed database, or from what the task or the trajectory already starts from.

    Snapshots, uploaded databases and the final states of runs are listed by parts of the platform an
    annotator has no access to; an id typed by hand is not a way around that.
    """
    if not permissions.sees_only_own(actor.role) or wanted.type in OPEN_STARTS or wanted == given:
        return
    raise Forbidden(
        "With your role a trajectory starts from one of the gym's seed databases, or from the data of the task you chose.",
        details={"code": "START_NOT_OPEN"},
    )


async def create(platform: PlatformContext, session: AsyncSession, actor: User, data: Any) -> SftTrajectory:
    body: NewTrajectory = _parse(NewTrajectory, data, "The trajectory")
    project = await projects.get_project(session, body.project_id)
    if project.archived_at is not None:
        raise Conflict("This project is archived. Restore it to add trajectories.")
    task: TaskDefinition | None = None
    wanted_settings = dict(body.settings)
    if body.task_id:
        task = tasks.definition_of(await tasks.get_task(session, body.task_id))
        from_task = {
            "gym": task.gym.model_dump(mode="json"),
            "initial_state": task.initial_state.model_dump(mode="json"),
            "episode": task.episode.model_dump(mode="json"),
            "acting_principal_override": task.acting_principal_override.model_dump(mode="json") if task.acting_principal_override else None,
            "tool_policy": task.tool_policy.model_dump(mode="json"),
        }
        wanted_settings = {**from_task, **wanted_settings}
    if "gym" not in wanted_settings:
        raise Invalid("Choose the gym this conversation takes place in.", details={"errors": [{"path": "settings.gym", "message": "Choose a gym."}]})
    parsed: SftSettings = _parse(SftSettings, wanted_settings, "The settings")
    _start_allowed(actor, parsed.initial_state, task.initial_state if task is not None else None)
    settings, package, _ = await _complete(platform, session, parsed, project=project, task=task)
    row = SftTrajectory(
        project_id=project.id,
        task_id=body.task_id,
        title=body.title.strip() or (task.name if task is not None else ""),
        author_id=actor.id,
        state="draft",
        gym_id=package.id,
        gym_version=package.version,
        settings=settings.model_dump(mode="json"),
        environment={},
        turns=[],
        composer={},
        revision=0,
        version=0,
        thinking_mode=project.thinking_mode,
        safety={},
        revealed=[],
        overrides=[],
        active_seconds=0,
    )
    session.add(row)
    await session.flush()
    first = body.first_message if body.first_message is not None else (task.user_prompt if task is not None else None)
    wanted = [SftTurn(id=replay.new_turn_id(), role="user", content=first)] if first and first.strip() else []
    await _sync(platform, session, row, wanted, [], settings=settings, from_start=True)
    row.last_activity_at = utcnow()
    await projects.lock_thinking(session, project)
    return row


async def change(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User,
    trajectory_id: str,
    *,
    title: str | None = None,
    settings: dict[str, Any] | None = None,
    revision: int | None = None,
) -> SftTrajectory:
    """Rename a trajectory or change its settings. Another environment means that every call runs again."""
    row = await editable(session, trajectory_id, actor, revision)
    if title is not None:
        row.title = title.strip()
    if settings is not None:
        present = SftSettings.model_validate(row.settings)
        wanted: SftSettings = _parse(SftSettings, {**row.settings, **settings}, "The settings")
        _start_allowed(actor, wanted.initial_state, present.initial_state)
        if wanted.model_copy(update={"system_message": present.system_message}) == present and wanted.system_message is not None:
            row.settings = wanted.model_dump(mode="json")  # only the instructions changed: the database is the same
            row.revision += 1
        else:
            before = turns_of(row)
            await _sync(platform, session, row, replay.authored(before), before, settings=wanted, from_start=True)
    elif title is not None:
        row.revision += 1
    touch(row, actor)
    return row


async def remove(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str) -> None:
    row = await get_trajectory(session, trajectory_id)
    if actor.role != "admin":
        if row.author_id != actor.id:
            raise Forbidden("This trajectory belongs to someone else.")
        if row.state not in view.EDITABLE_STATES:
            raise Conflict("Only a draft can be deleted by its author.", details={"code": "NOT_EDITABLE", "state": row.state})
    await _drop_copy(platform, session, row)
    for table in (SftVersion, SftTagEvent, SftReview, SftComment, SftDraft):
        await session.execute(delete(table).where(table.trajectory_id == row.id))
    await session.delete(row)


# --------------------------------------------------------------------------- reading
async def user_names(session: AsyncSession, user_ids: set[str | None]) -> dict[str, str]:
    ids = {user_id for user_id in user_ids if user_id}
    if not ids:
        return {}
    return {user.id: user.name or user.email for user in (await session.scalars(select(User).where(User.id.in_(ids)))).all()}


async def list_trajectories(
    session: AsyncSession,
    actor: User,
    *,
    project_id: str | None = None,
    state: str | None = None,
    mine: bool = False,
    q: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    statement = select(SftTrajectory).order_by(SftTrajectory.updated_at.desc())
    if project_id:
        statement = statement.where(SftTrajectory.project_id == project_id)
    if state:
        statement = statement.where(SftTrajectory.state == state)
    if mine or permissions.sees_only_own(actor.role):
        statement = statement.where(SftTrajectory.author_id == actor.id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        statement = statement.where(or_(SftTrajectory.title.ilike(like), SftTrajectory.task_id.ilike(like)))
    rows = list((await session.scalars(statement.limit(limit))).all())
    authors = await user_names(session, {row.author_id for row in rows})
    project_ids = {row.project_id for row in rows}
    names = (
        {project.id: project.name for project in (await session.scalars(select(SftProject).where(SftProject.id.in_(project_ids)))).all()}
        if project_ids
        else {}
    )
    return [view.summary(row, actor, project_name=names.get(row.project_id), author=authors.get(row.author_id or "")) for row in rows]


async def fresh_copy(platform: PlatformContext, session: AsyncSession, row: SftTrajectory, work: Callable[[Environment], T]) -> T:
    """Run ``work`` on a throwaway copy that starts exactly as the trajectory's own copy did, then delete it."""
    project = await projects.get_project(session, row.project_id)
    settings, package, ref = await _complete(
        platform, session, SftSettings.model_validate(row.settings), project=project, task=await _task_definition(session, row.task_id)
    )
    config = _episode_config(settings)

    def look() -> T:
        env = platform.envs.create(package.id, package.version, kind="validation")
        try:
            env.reset(seed=settings.episode.seed, initial_state=ref, episode_config=config)
            return work(env)
        finally:
            env.release()
            platform.envs.delete(env.instance_id)

    try:
        return await asyncio.to_thread(look)
    except EpisodeConfigError as exc:
        raise Invalid(str(exc)) from exc


async def on_copy(platform: PlatformContext, session: AsyncSession, row: SftTrajectory, work: Callable[[Environment], T]) -> T:
    """Read something from the trajectory's copy - or from a throwaway one when it is gone."""
    if await _has_copy(platform, row):
        return await instances.with_env(platform, row.instance_id or "", None, work)
    return await fresh_copy(platform, session, row, work)


async def context_of(platform: PlatformContext, session: AsyncSession, row: SftTrajectory) -> dict[str, Any]:
    """The instructions and tools of the trajectory as a model call would carry them."""
    system_message = SftSettings.model_validate(row.settings).system_message or ""
    return await on_copy(platform, session, row, lambda env: view.context(env, system_message))


async def detail(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, *, with_context: bool = True) -> dict[str, Any]:
    row = await readable(session, trajectory_id, actor)
    project = await projects.get_project(session, row.project_id)
    author = (await user_names(session, {row.author_id})).get(row.author_id or "")
    task_row = await session.get(Task, row.task_id) if row.task_id else None
    task = {"id": task_row.id, "name": task_row.name} if task_row is not None else ({"id": row.task_id, "name": None} if row.task_id else None)
    shown = await context_of(platform, session, row) if with_context else None
    from . import drafting, review, safety  # they build on this module

    return view.author_view(
        row,
        project,
        actor,
        author=author,
        task=task,
        shown=shown,
        pair=await safety.pair_of(session, row),
        review=await review.overview(session, row, project, actor),
        drafting=await drafting.overview(session, row, project, actor),
    )


# --------------------------------------------------------------------------- looking behind the curtain
def _record_reveal(row: SftTrajectory, actor: User, what: str) -> None:
    now = utcnow().isoformat()
    entries = [dict(entry) for entry in row.revealed or []]
    for entry in entries:
        if entry.get("what") == what and entry.get("by") == actor.id:
            entry["times"] = int(entry.get("times", 1)) + 1
            entry["last_at"] = now
            break
    else:
        entries.append({"what": what, "by": actor.id, "at": now, "last_at": now, "times": 1})
    row.revealed = entries


async def reveal(
    platform: PlatformContext,
    session: AsyncSession,
    actor: User,
    trajectory_id: str,
    what: str,
    *,
    table: str | None = None,
    page: int = 1,
    page_size: int = 50,
    only_changed: bool = False,
) -> dict[str, Any]:
    """Show a part of the environment a model would not see: the database, what changed in it, or the verifiers.

    While a trajectory is being written, its author looking is recorded on the trajectory, for the reviewer.
    Others may look once it was handed in, when they may review it; administrators always (D-85).
    """
    if what not in HIDDEN_PARTS:
        raise Invalid(f"Unknown part {what!r}. Choose one of: {', '.join(HIDDEN_PARTS)}.")
    row = await get_trajectory(session, trajectory_id)
    from . import review  # it builds on this module

    if not review.may_look_behind(await projects.get_project(session, row.project_id), row, actor):
        raise Forbidden(
            "The database, its changes and the verifiers of a trajectory are open to its author, to whoever reviews it, and to administrators.",
            details={"code": "HIDDEN"},
        )
    recorded = row.author_id == actor.id and row.state in view.EDITABLE_STATES
    if what == "verifiers":
        task = await _task_definition(session, row.task_id)
        if task is None:
            raise Invalid("This trajectory does not belong to a task, so there are no verifiers to show.")
        data: dict[str, Any] = {
            "task_id": row.task_id,
            "verifiers": [verifier.model_dump(mode="json") for verifier in task.verifiers],
            "success_criteria": task.success_criteria.model_dump(mode="json"),
        }
    else:
        if not await _has_copy(platform, row):
            before = turns_of(row)
            await _sync(platform, session, row, replay.authored(before), before, from_start=True)
        if what == "database":
            data = await instances.instance_state(
                platform, session, row.instance_id or "", table=table, page=page, page_size=page_size, only_changed=only_changed, private=True
            )
        else:
            data = await instances.instance_diff(platform, session, row.instance_id or "", private=True)
    if recorded:
        _record_reveal(row, actor, what)
    return {"what": what, "recorded": recorded, "data": data}
