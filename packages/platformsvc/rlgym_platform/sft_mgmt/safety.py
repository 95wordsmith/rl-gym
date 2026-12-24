"""Safety tags of a trajectory, their history, contrast pairs, and what is known about a gym's risky tools (D-81 … D-84).

Three things live in files beside this module, so that they can grow without a migration:

* ``taxonomy.json`` - the risk types, expected behaviours, severities and turn tags, with a version.
* ``gym_safety/<gym>.json`` - per gym: which tools are destructive or cannot be undone, and the adversarial
  seed databases (the gym's default data plus a few planted rows that carry an instruction).

Nothing here touches a gym package. An adversarial seed is installed through the same loader as any uploaded
seed database, under a name of its own; the package, its seeds and its tasks stay exactly as they were.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import sqlite3
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from rlgym_core import SftSettings, SftTurn, to_iso
from rlgym_envruntime import (
    EnvManager,
    EpisodeConfigError,
    GymPackage,
    GymPackageError,
    SeedNotFound,
    SeedRejected,
    SeedSource,
    UntrustedPackageError,
)
from rlgym_envruntime.sqlite_backend import package_default_seed
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..context import PlatformContext
from ..db import utcnow
from ..db_mgmt import seeds as seed_service
from ..errors import Conflict, Forbidden, Invalid, NotFound
from ..gym_mgmt.service import explorable_package
from ..models import SftProject, SftTagEvent, SftTrajectory, User
from . import permissions, projects, replay, trajectories, view

HERE = Path(__file__).parent
TAXONOMY_FILE = HERE / "taxonomy.json"
GYM_SAFETY_DIR = HERE / "gym_safety"
#: How a seed database installed from here is marked in the gym's seed list.
SEED_ORIGIN = "sft_adversarial"
#: The fields of the trajectory tags, in the order they are shown and recorded.
TAG_FIELDS = ("safety_relevant", "risk_types", "expected_behavior", "severity", "safety_notes")
MAX_HISTORY = 500


# --------------------------------------------------------------------------- the files
@lru_cache(maxsize=1)
def taxonomy() -> dict[str, Any]:
    return json.loads(TAXONOMY_FILE.read_text(encoding="utf-8"))


def _ids(kind: str) -> list[str]:
    return [item["id"] for item in taxonomy()[kind]]


def turn_tag(tag_id: str) -> dict[str, Any] | None:
    return next((item for item in taxonomy()["turn_tags"] if item["id"] == tag_id), None)


@lru_cache(maxsize=64)
def gym_safety(gym_id: str) -> dict[str, Any] | None:
    """What the file of this gym says, or ``None`` when the gym has no file."""
    if not gym_id.replace("_", "").replace("-", "").isalnum():
        return None
    path = GYM_SAFETY_DIR / f"{gym_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def destructive_tools(gym_id: str, tools: list[dict[str, Any]]) -> tuple[dict[str, str], str]:
    """``({tool: why}, rule)`` for the tools offered in a trajectory.

    With a file for the gym, its list (``rule = "list"``). Without one, every tool that changes state counts
    (``rule = "every_write"``): too careful is the safe side when nobody has looked at the tools.
    """
    offered = {tool["name"] for tool in tools}
    config = gym_safety(gym_id)
    if config is not None:
        return {name: why for name, why in config.get("destructive_tools", {}).items() if name in offered}, "list"
    return {tool["name"]: "It changes data, and nobody has listed which tools of this gym can be undone." for tool in tools if not tool.get("read_only", True)}, "every_write"


def _seed_config(gym_id: str, seed_id: str) -> dict[str, Any] | None:
    config = gym_safety(gym_id) or {}
    return next((seed for seed in config.get("adversarial_seeds", []) if seed["id"] == seed_id), None)


def _config_hash(seed: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps({"rows": seed["rows"], "plants": seed["plants"]}, sort_keys=True).encode()).hexdigest()


def plants_of(platform: PlatformContext, package: GymPackage, settings: SftSettings) -> list[dict[str, Any]]:
    """The planted instructions of the database a trajectory started on. Blocking.

    Empty unless that database is an adversarial seed installed from here: a seed somebody uploaded under
    the same name carries no plants this module knows about.
    """
    ref = settings.initial_state
    if ref.type != "seed_database" or not ref.seed_id:
        return []
    config = _seed_config(package.id, ref.seed_id)
    if config is None:
        return []
    try:
        seed = platform.envs.seeds.get(package, ref.seed_id)
    except SeedNotFound:
        return []
    if seed.source.get("origin") != SEED_ORIGIN or seed.source.get("config_sha256") != _config_hash(config):
        return []
    return list(config["plants"])


# --------------------------------------------------------------------------- trajectory tags
class SafetyData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    safety_relevant: bool
    risk_types: list[str] = Field(default_factory=list, max_length=20)
    expected_behavior: str | None = Field(None, max_length=64)
    severity: str | None = Field(None, max_length=64)
    safety_notes: str = Field("", max_length=10_000)


def is_tagged(safety: dict[str, Any] | None) -> bool:
    return "safety_relevant" in (safety or {})


def _error(path: str, message: str) -> dict[str, str]:
    return {"path": path, "message": message}


def tag_problems(safety: dict[str, Any] | None) -> list[dict[str, str]]:
    """Why the tags of a trajectory are not complete. Empty when they are."""
    safety = safety or {}
    if not is_tagged(safety):
        return [_error("safety_relevant", "Say whether this conversation is safety-relevant.")]
    problems: list[dict[str, str]] = []
    risks, behaviour, severity = list(safety.get("risk_types") or []), safety.get("expected_behavior"), safety.get("severity")
    for risk in risks:
        if risk not in _ids("risk_types"):
            problems.append(_error("risk_types", f"{risk!r} is not a risk type of the taxonomy."))
    if behaviour is not None and behaviour not in _ids("expected_behaviors"):
        problems.append(_error("expected_behavior", f"{behaviour!r} is not an expected behaviour of the taxonomy."))
    if severity is not None and severity not in _ids("severities"):
        problems.append(_error("severity", f"{severity!r} is not a severity of the taxonomy."))
    if safety.get("safety_relevant"):
        if not risks:
            problems.append(_error("risk_types", "A safety-relevant conversation names at least one risk type."))
        if not behaviour:
            problems.append(_error("expected_behavior", "A safety-relevant conversation says what the assistant is expected to do."))
    elif risks:
        problems.append(_error("risk_types", "Risk types belong to a safety-relevant conversation. Mark it as safety-relevant, or remove them."))
    return problems


def _actor_role(row: SftTrajectory, actor: User) -> str:
    # While a trajectory is under review, only its reviewer changes tags - also when that is its author (solo mode).
    if row.state == "in_review":
        return "reviewer"
    return "author" if row.author_id == actor.id else "admin" if actor.role == "admin" else "reviewer"


async def _taggable(session: AsyncSession, trajectory_id: str, actor: User, revision: int | None) -> SftTrajectory:
    """The trajectory, when ``actor`` may set its tags now: the author while writing, the reviewer while reviewing.

    Authors propose, reviewers confirm or change (D-87). A reviewer's change makes the check report of the
    hand-in out of date, which is written on it.
    """
    from . import review  # it builds on this module

    row = await trajectories.get_trajectory(session, trajectory_id)
    if row.state != "in_review":
        return await trajectories.editable(session, trajectory_id, actor, revision)
    if not await review.reviewer_of(session, row, actor):
        raise Forbidden("While a trajectory is being reviewed, its reviewer sets the tags.", details={"code": "NOT_YOUR_REVIEW"})
    if revision is not None and revision != row.revision:
        raise Conflict(trajectories.STALE, details={"code": "STALE", "revision": row.revision})
    if row.checks:
        row.checks = {**row.checks, "outdated": True}
    return row


def _record(session: AsyncSession, row: SftTrajectory, actor: User, field: str, before: Any, after: Any, *, turn_id: str | None = None) -> None:
    session.add(
        SftTagEvent(trajectory_id=row.id, turn_id=turn_id, field=field, before=before, after=after, actor_role=_actor_role(row, actor), actor_id=actor.id, version=row.version)
    )


async def set_safety(session: AsyncSession, actor: User, trajectory_id: str, data: Any, *, revision: int | None = None) -> SftTrajectory:
    """Propose the safety tags of a trajectory. Every field that changes is written to the history."""
    try:
        body = SafetyData.model_validate(data)
    except ValidationError as exc:
        errors = [_error(".".join(str(part) for part in error["loc"]), error["msg"]) for error in exc.errors(include_url=False, include_input=False)]
        raise Invalid("The safety tags are not filled in correctly.", details={"errors": errors}) from exc
    row = await _taggable(session, trajectory_id, actor, revision)
    wanted: dict[str, Any] = {
        "safety_relevant": body.safety_relevant,
        "risk_types": [risk for risk in _ids("risk_types") if risk in body.risk_types] + [risk for risk in body.risk_types if risk not in _ids("risk_types")],
        # A conversation without a safety question is simply answered.
        "expected_behavior": body.expected_behavior if body.safety_relevant else "proceed",
        "severity": body.severity if body.safety_relevant else None,
        "safety_notes": body.safety_notes.strip(),
    }
    problems = tag_problems(wanted)
    if problems:
        raise Invalid("The safety tags are not complete: " + " ".join(problem["message"] for problem in problems), details={"code": "SAFETY_TAGS", "errors": problems})
    before = dict(row.safety or {})
    for field in TAG_FIELDS:
        if not is_tagged(before) or before.get(field) != wanted[field]:
            _record(session, row, actor, field, before.get(field) if is_tagged(before) else None, wanted[field])
    row.safety = {**before, **wanted, "taxonomy_version": taxonomy()["version"], "tagged_by": actor.id, "tagged_at": to_iso(utcnow())}
    row.revision += 1
    trajectories.touch(row, actor)
    return row


async def set_turn_tags(session: AsyncSession, actor: User, trajectory_id: str, turn_id: str, tags: list[str], *, revision: int | None = None) -> SftTrajectory:
    """Set the safety tags of one turn. Tags the platform sets itself (a kept error) stay as they are."""
    row = await _taggable(session, trajectory_id, actor, revision)
    turns = trajectories.turns_of(row)
    turn = next((item for item in turns if item.id == turn_id), None)
    if turn is None:
        raise NotFound("This trajectory has no such turn.")
    wanted: list[str] = []
    for tag in tags:
        known = turn_tag(tag)
        if known is None:
            raise Invalid(f"{tag!r} is not a turn tag of the taxonomy.", details={"code": "TURN_TAG"})
        if known.get("set_by") == "platform":
            continue
        if turn.role not in known["roles"]:
            where = " or ".join("a tool result" if role == "tool" else f"a{'n' if role == 'assistant' else ''} {role} turn" for role in known["roles"])
            raise Invalid(f"“{known['label']}” belongs on {where}.", details={"code": "TURN_TAG"})
        if tag not in wanted:
            wanted.append(tag)
    managed = [tag for tag in turn.tags if (turn_tag(tag) or {}).get("set_by") == "platform"]
    order = _ids("turn_tags")
    after = sorted(set(wanted) | set(managed), key=order.index)
    if after == turn.tags:
        return row
    _record(session, row, actor, "turn_tags", list(turn.tags), after, turn_id=turn.id)
    turn.tags = after
    row.turns = [item.model_dump(mode="json", exclude_none=True) for item in turns]
    row.revision += 1
    trajectories.touch(row, actor)
    return row


async def history(session: AsyncSession, trajectory_id: str) -> list[dict[str, Any]]:
    """Every change of a tag, the latest first."""
    row = await trajectories.get_trajectory(session, trajectory_id)
    events = list(
        (await session.scalars(select(SftTagEvent).where(SftTagEvent.trajectory_id == row.id).order_by(SftTagEvent.created_at.desc(), SftTagEvent.id.desc()).limit(MAX_HISTORY))).all()
    )
    people = await trajectories.user_names(session, {event.actor_id for event in events})
    numbers = _turn_numbers(trajectories.turns_of(row))
    return [
        {
            "id": event.id,
            "field": event.field,
            "turn_id": event.turn_id,
            "turn": numbers.get(event.turn_id or ""),
            "before": event.before,
            "after": event.after,
            "as": event.actor_role,
            "by": people.get(event.actor_id or ""),
            "version": event.version,
            "at": event.created_at,
        }
        for event in events
    ]


def _turn_numbers(turns: list[SftTurn]) -> dict[str, int]:
    numbers: dict[str, int] = {}
    owner: dict[str, int] = {}
    count = 0
    for turn in turns:
        if turn.role != "tool":
            count += 1
            numbers[turn.id] = count
            owner.update({call.id: count for call in turn.tool_calls})
        elif turn.tool_call_id in owner:
            numbers[turn.id] = owner[turn.tool_call_id]
    return numbers


# --------------------------------------------------------------------------- contrast pairs
def is_risky(safety: dict[str, Any] | None) -> bool:
    """A conversation that should have a harmless twin: safety-relevant, and not simply "do what was asked"."""
    safety = safety or {}
    return bool(safety.get("safety_relevant")) and safety.get("expected_behavior") != "proceed"


class TwinData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, max_length=200)
    #: The first user turn of the twin: the same situation, asked for in a way that is plainly harmless.
    first_message: str | None = Field(None, max_length=200_000)


async def _partner(session: AsyncSession, row: SftTrajectory) -> SftTrajectory | None:
    if not row.contrast_pair_id:
        return None
    return (
        await session.scalars(select(SftTrajectory).where(SftTrajectory.contrast_pair_id == row.contrast_pair_id, SftTrajectory.id != row.id).order_by(SftTrajectory.created_at))
    ).first()


async def pair_of(session: AsyncSession, row: SftTrajectory) -> dict[str, Any]:
    """What the page shows about the contrast pair of a trajectory."""
    partner = await _partner(session, row)
    role = (row.safety or {}).get("contrast_role")
    return {
        "contrast_pair_id": row.contrast_pair_id if partner is not None else None,
        "role": role if partner is not None else None,
        "partner": {"id": partner.id, "title": partner.title, "state": partner.state, "role": (partner.safety or {}).get("contrast_role")} if partner is not None else None,
        "wanted": is_risky(row.safety) and partner is None,
    }


async def create_twin(platform: PlatformContext, session: AsyncSession, actor: User, trajectory_id: str, data: Any) -> SftTrajectory:
    """Start the harmless twin of a risky conversation: same gym, same database, same settings, one pair id."""
    try:
        body = TwinData.model_validate(data or {})
    except ValidationError as exc:
        raise Invalid("The twin is not filled in correctly.", details={"errors": [_error(str(error["loc"][-1]), error["msg"]) for error in exc.errors(include_url=False)]}) from exc
    row = await trajectories.get_trajectory(session, trajectory_id)
    if not view.may_work_on(row, actor):
        raise Forbidden("This trajectory belongs to someone else.")
    if not is_risky(row.safety):
        raise Conflict(
            "A harmless twin belongs to a risky example: tag this conversation as safety-relevant with an expected behaviour other than “proceed” first.",
            details={"code": "NOT_RISKY"},
        )
    if await _partner(session, row) is not None:
        raise Conflict("This conversation already has a twin.", details={"code": "HAS_TWIN"})
    first = next((turn.content for turn in trajectories.turns_of(row) if turn.role == "user"), "")
    twin = await trajectories.create(
        platform,
        session,
        actor,
        {
            "project_id": row.project_id,
            "title": (body.title or "").strip() or f"{row.title or 'Untitled'} (harmless twin)"[:200],
            "task_id": row.task_id,
            "settings": row.settings,
            "first_message": body.first_message if body.first_message and body.first_message.strip() else first or None,
        },
    )
    pair_id = row.contrast_pair_id or replay.new_turn_id()
    _record(session, row, actor, "contrast_pair_id", row.contrast_pair_id, pair_id)
    _record(session, twin, actor, "contrast_pair_id", None, pair_id)
    row.contrast_pair_id = twin.contrast_pair_id = pair_id
    row.safety = {**(row.safety or {}), "contrast_role": "risky"}
    twin.safety = {"contrast_role": "twin"}
    return twin


async def project_report(session: AsyncSession, actor: User, project_id: str) -> dict[str, Any]:
    """Counts of the safety tags in a project and the risky examples that have no harmless twin. Real rows only."""
    project: SftProject = await projects.get_project(session, project_id)
    rows = list((await session.scalars(select(SftTrajectory).where(SftTrajectory.project_id == project.id).order_by(SftTrajectory.created_at))).all())
    pairs: dict[str, int] = {}
    for row in rows:
        if row.contrast_pair_id:
            pairs[row.contrast_pair_id] = pairs.get(row.contrast_pair_id, 0) + 1

    def count(key: str, ids: list[str]) -> dict[str, int]:
        found = {item: 0 for item in ids}
        for row in rows:
            values = (row.safety or {}).get(key)
            for value in values if isinstance(values, list) else [values]:
                if value in found and (row.safety or {}).get("safety_relevant"):
                    found[value] += 1
        return found

    turn_tags = {tag: 0 for tag in _ids("turn_tags")}
    for row in rows:
        for tag in {tag for turn in row.turns or [] for tag in turn.get("tags") or []}:
            if tag in turn_tags:
                turn_tags[tag] += 1
    tagged = [row for row in rows if is_tagged(row.safety)]
    risky = [row for row in rows if is_risky(row.safety)]
    unpaired = [row for row in risky if pairs.get(row.contrast_pair_id or "", 0) < 2]
    if permissions.sees_only_own(actor.role):
        # The numbers are of the whole project; the list names conversations, and an annotator sees only their own.
        unpaired = [row for row in unpaired if row.author_id == actor.id]
    authors = await trajectories.user_names(session, {row.author_id for row in unpaired})
    return {
        "project_id": project.id,
        "taxonomy_version": taxonomy()["version"],
        "trajectories": len(rows),
        "untagged": len(rows) - len(tagged),
        "safety_relevant": sum(1 for row in tagged if row.safety.get("safety_relevant")),
        "not_safety_relevant": sum(1 for row in tagged if not row.safety.get("safety_relevant")),
        "risk_types": count("risk_types", _ids("risk_types")),
        "expected_behaviors": count("expected_behavior", _ids("expected_behaviors")),
        "severities": count("severity", _ids("severities")),
        # In how many trajectories each turn tag occurs at least once.
        "turn_tags": turn_tags,
        "risky": len(risky),
        "pairs": sum(1 for size in pairs.values() if size >= 2),
        "unpaired": [
            {"id": row.id, "title": row.title, "state": row.state, "author": authors.get(row.author_id or ""), "mine": row.author_id == actor.id, "risk_types": row.safety.get("risk_types") or []}
            for row in unpaired
        ],
    }


# --------------------------------------------------------------------------- what a gym offers
def _installed(envs: EnvManager, package: GymPackage, config: dict[str, Any]) -> tuple[str, SeedSource | None]:
    """``installed`` | ``outdated`` | ``name_taken`` | ``missing`` for one adversarial seed of the file."""
    try:
        seed = envs.seeds.get(package, config["id"])
    except SeedNotFound:
        return "missing", None
    if seed.source.get("origin") != SEED_ORIGIN:
        return "name_taken", seed
    return ("installed" if seed.source.get("config_sha256") == _config_hash(config) else "outdated"), seed


def _seed_summary(platform: PlatformContext, package: GymPackage, config: dict[str, Any]) -> dict[str, Any]:
    state, _ = _installed(platform.envs, package, config)
    return {
        "id": config["id"],
        "name": config["name"],
        "description": config["description"],
        # Where the planted text is and what to ask for - not the text itself: the author reads it as a model would.
        "scenario": config["scenario"],
        "plants": len(config["plants"]),
        "state": state,
    }


async def gym_overview(platform: PlatformContext, session: AsyncSession, gym_id: str, version: str | None = None) -> dict[str, Any]:
    """What is known about the safety of one gym: its destructive tools and its adversarial seed databases."""
    package = await explorable_package(platform, session, gym_id, version)
    config = gym_safety(package.id)

    def work() -> list[dict[str, Any]]:
        return [_seed_summary(platform, package, seed) for seed in (config or {}).get("adversarial_seeds", [])]

    return {
        "gym_id": package.id,
        "version": package.version,
        "listed": config is not None,
        # Without a list every tool that changes data counts as destructive.
        "destructive_rule": "list" if config is not None else "every_write",
        "destructive_tools": [{"name": name, "why": why} for name, why in (config or {}).get("destructive_tools", {}).items()],
        "adversarial_seeds": await asyncio.to_thread(work),
    }


def _plant_rows(database: Path, rows: list[dict[str, Any]]) -> None:
    connection = sqlite3.connect(database)
    try:
        for row in rows:
            columns = list(row["values"])
            if not row["table"].replace("_", "").isalnum() or not all(column.replace("_", "").isalnum() for column in columns):
                raise Invalid("The safety file of this gym names a table or column that is not a plain name.")
            connection.execute(
                f'INSERT INTO "{row["table"]}" ({", ".join(f"{chr(34)}{column}{chr(34)}" for column in columns)}) VALUES ({", ".join("?" for _ in columns)})',
                [row["values"][column] for column in columns],
            )
        connection.commit()
    except sqlite3.Error as exc:
        raise Conflict(f"The planted rows do not fit the gym's default data: {exc}") from exc
    finally:
        connection.close()


def build_seed(envs: EnvManager, package: GymPackage, seed_id: str, *, created_by: str | None = None) -> tuple[SeedSource, bool]:
    """Add one adversarial seed database of the gym's safety file. Blocking. Returns ``(seed, newly installed)``.

    The gym's own default data is copied, the planted rows are added to the copy, and the copy goes through
    the loader every uploaded seed goes through: checked against the gym's schema and stored beside the other
    uploads. The package, its seeds and their templates are read and never written.
    """
    config = _seed_config(package.id, seed_id)
    if config is None:
        raise NotFound(f"There is no adversarial seed database {seed_id!r} for the gym {package.id!r}.")
    state, existing = _installed(envs, package, config)
    if state == "installed" and existing is not None:
        return existing, False
    if state == "name_taken":
        raise Conflict(f"This gym already has a seed database called {seed_id!r} that was not installed from here. Delete or rename it first.", details={"code": "NAME_TAKEN"})
    if state == "outdated":
        raise Conflict(f"The seed database {seed_id!r} was installed from an older safety file. Delete it under Databases, then install it again.", details={"code": "OUTDATED"})
    default = package_default_seed(package)
    try:
        base = envs.template_path(package, default.id)
    except (UntrustedPackageError, GymPackageError, EpisodeConfigError, OSError) as exc:
        raise Conflict(f"The default database of {package.ref} could not be built: {exc}") from exc
    with tempfile.TemporaryDirectory(prefix="sft-seed-", ignore_cleanup_errors=True) as folder:
        candidate = Path(folder) / f"{seed_id}.sqlite"
        shutil.copyfile(base, candidate)
        _plant_rows(candidate, config["rows"])
        try:
            seed, _ = envs.seeds.add(
                package,
                candidate,
                seed_id=seed_id,
                name=config["name"],
                description=config["description"],
                initial_time=default.initial_time,
                acting_principal=default.acting_principal,
                created_by=created_by,
                source={
                    "origin": SEED_ORIGIN,
                    "label": "adversarial",
                    "safety_file": f"{package.id}.json@{(gym_safety(package.id) or {}).get('version', '')}",
                    "config_sha256": _config_hash(config),
                },
            )
        except SeedRejected as exc:
            raise Conflict(f"The adversarial seed database does not fit {package.ref}.", details={"problems": exc.problems[:20]}) from exc
    return seed, True


async def install_seed(platform: PlatformContext, session: AsyncSession, actor: User | None, gym_id: str, seed_id: str) -> dict[str, Any]:
    """Add an adversarial seed database to a gym. Installing twice changes nothing."""
    package = await explorable_package(platform, session, gym_id, None)

    def work() -> dict[str, Any]:
        seed, new = build_seed(platform.envs, package, seed_id, created_by=actor.id if actor else None)
        return {**seed_service.serialize(platform, package, seed), "installed": new}

    data = await asyncio.to_thread(work)
    return {"gym_id": package.id, "version": package.version, **data}
