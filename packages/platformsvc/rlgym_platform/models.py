"""Platform metadata schema (PostgreSQL in deployments, SQLite in the hermetic test suite — D-04).

Gym *state* never lives here: it lives in per-instance databases and the snapshot store on the data volume.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base, JsonType, UTCDateTime, new_id, utcnow

ROLES = ("viewer", "researcher", "admin")
#: Roles for writing and reviewing training data (D-85). They stand beside the ladder above, not on it.
SFT_ROLES = ("annotator", "reviewer")


def _pk() -> Mapped[str]:
    return mapped_column(String(26), primary_key=True, default=new_id)


def _created() -> Mapped[datetime]:
    return mapped_column(UTCDateTime, default=utcnow, nullable=False)


def _updated() -> Mapped[datetime]:
    return mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


# --------------------------------------------------------------------------- platform management
class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = _pk()
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    password_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="viewer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = _created()
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = _pk()
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    #: Non-secret identifier shown in the UI (``rlg_<prefix>…``).
    prefix: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = _created()
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JsonType, nullable=False)
    updated_at: Mapped[datetime] = _updated()
    updated_by: Mapped[str | None] = mapped_column(String(26))


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = _pk()
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True, nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(26), index=True)
    actor_email: Mapped[str | None] = mapped_column(String(320))
    action: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[str | None] = mapped_column(String(200))
    detail: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64))


# --------------------------------------------------------------------------- gym management
class Gym(Base):
    __tablename__ = "gyms"

    #: The manifest slug.
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    domain: Mapped[str] = mapped_column(String(80), default="general", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="builtin", nullable=False)  # builtin | uploaded
    active_version: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    created_by: Mapped[str | None] = mapped_column(String(26))


class GymVersion(Base):
    __tablename__ = "gym_versions"
    __table_args__ = (UniqueConstraint("gym_id", "version"),)

    id: Mapped[str] = _pk()
    gym_id: Mapped[str] = mapped_column(ForeignKey("gyms.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    #: uploaded → validating → validated | invalid → active → archived
    status: Mapped[str] = mapped_column(String(20), default="uploaded", nullable=False)
    trusted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    package_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    manifest_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    manifest: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    tool_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: Extra wizard metadata (step 1: supported operations, notes; step 4: database choice).
    info: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    validation_report: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    created_at: Mapped[datetime] = _created()
    activated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[str | None] = mapped_column(String(26))


# --------------------------------------------------------------------------- database management
class Database(Base):
    """A registered database: an uploaded SQLite file, an imported SQL dump or an external PostgreSQL."""

    __tablename__ = "databases"

    id: Mapped[str] = _pk()
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # sqlite_upload | sql_dump | postgres
    gym_id: Mapped[str | None] = mapped_column(String(48), index=True)
    #: File name inside ``<data_dir>/databases`` (SQLite kinds).
    file_name: Mapped[str | None] = mapped_column(String(200))
    #: Encrypted DSN (PostgreSQL). Never returned by the API.
    dsn_encrypted: Mapped[str | None] = mapped_column(Text)
    #: Non-secret connection facts for display: host, port, database, user.
    details: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    table_count: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="ready", nullable=False)
    created_at: Mapped[datetime] = _created()
    created_by: Mapped[str | None] = mapped_column(String(26))


class Snapshot(Base):
    """A labelled reference to a content-addressed snapshot in the snapshot store."""

    __tablename__ = "snapshots"

    id: Mapped[str] = _pk()
    snapshot_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    gym_id: Mapped[str | None] = mapped_column(String(48), index=True)
    gym_version: Mapped[str | None] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    #: run_initial | run_final | manual | upload | template
    source: Mapped[str] = mapped_column(String(20), default="manual", nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(26), index=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created()
    created_by: Mapped[str | None] = mapped_column(String(26))


# --------------------------------------------------------------------------- model management
class ModelEntry(Base):
    __tablename__ = "models"

    id: Mapped[str] = _pk()
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    model_identifier: Mapped[str] = mapped_column(String(200), nullable=False)
    endpoint: Mapped[str | None] = mapped_column(String(500))
    #: Fernet-encrypted API key. Never returned by the API.
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    #: Last four characters, for the masked display (``••••abcd``).
    api_key_hint: Mapped[str | None] = mapped_column(String(8))
    context_window: Mapped[int | None] = mapped_column(Integer)
    temperature: Mapped[float | None] = mapped_column(Float)
    max_output_tokens: Mapped[int | None] = mapped_column(Integer)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=120.0, nullable=False)
    extra_params: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    price_input_per_million: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    price_output_per_million: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tool_mode: Mapped[str] = mapped_column(String(10), default="auto", nullable=False)
    is_scripted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    #: Result of the last "Test connection" (status, latency, tool calling, checked_at).
    last_test: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    created_by: Mapped[str | None] = mapped_column(String(26))


# --------------------------------------------------------------------------- task management
class SystemMessageTemplate(Base):
    __tablename__ = "system_message_templates"

    id: Mapped[str] = _pk()
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    created_by: Mapped[str | None] = mapped_column(String(26))


class Task(Base):
    __tablename__ = "tasks"

    #: ULID for user tasks; ``<gym>.<file stem>`` for the built-in oracle tasks.
    id: Mapped[str] = mapped_column(String(120), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="general", index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(10), default="medium", index=True, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JsonType, default=list, nullable=False)
    benchmark: Mapped[str | None] = mapped_column(String(120), index=True)
    gym_id: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    #: ``None`` → follow the gym's active version.
    gym_version: Mapped[str | None] = mapped_column(String(64))
    #: The full spec §4.5 task JSON.
    definition: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    #: The model pre-selected in the task form (section B); a run may choose another.
    default_model_id: Mapped[str | None] = mapped_column(String(26))
    validation_status: Mapped[str] = mapped_column(String(12), default="draft", index=True, nullable=False)
    validation_report: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    #: Definition hash and gym package hash the last validation ran against (staleness detection).
    validated_definition_hash: Mapped[str | None] = mapped_column(String(64))
    validated_package_hash: Mapped[str | None] = mapped_column(String(64))
    validated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    source: Mapped[str] = mapped_column(String(12), default="user", nullable=False)  # user | builtin
    archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    created_by: Mapped[str | None] = mapped_column(String(26))


# --------------------------------------------------------------------------- runs
class Batch(Base):
    __tablename__ = "batches"

    id: Mapped[str] = _pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    #: queued | running | completed | cancelled | error
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True, nullable=False)
    #: task_ids, benchmark, model_ids, repeats, concurrency, seed_strategy
    config: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: none | cancel
    control: Mapped[str] = mapped_column(String(10), default="none", nullable=False)
    includes_scripted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[str | None] = mapped_column(String(26))


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (
        Index("ix_runs_created_at", "created_at"),
        Index("ix_runs_task_model", "task_id", "model_id"),
    )

    id: Mapped[str] = _pk()
    task_id: Mapped[str | None] = mapped_column(String(120), index=True)
    task_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    gym_id: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    gym_version: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str | None] = mapped_column(String(26), index=True)
    model_label: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    model_display_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    provider: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    #: Scripted (testing-only) runs are labelled everywhere and excluded from analytics by default.
    is_scripted: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True, nullable=False)
    #: none | pause | stop | cancel — polled by the worker between steps and during model calls.
    control: Mapped[str] = mapped_column(String(10), default="none", nullable=False)
    batch_id: Mapped[str | None] = mapped_column(String(26), index=True)
    repeat_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rerun_of: Mapped[str | None] = mapped_column(String(26))
    seed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    difficulty: Mapped[str | None] = mapped_column(String(10), index=True)
    category: Mapped[str | None] = mapped_column(String(80))
    benchmark: Mapped[str | None] = mapped_column(String(120), index=True)
    #: Frozen configuration (spec §4.6).
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    outcome: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    evaluation: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    termination_reason: Mapped[str | None] = mapped_column(String(20), index=True)
    success: Mapped[bool | None] = mapped_column(Boolean)
    terminal_reward: Mapped[float | None] = mapped_column(Float)
    shaped_reward: Mapped[float | None] = mapped_column(Float)
    steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tool_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_ms: Mapped[float | None] = mapped_column(Float)
    error: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    env_instance_id: Mapped[str | None] = mapped_column(String(64))
    initial_state_hash: Mapped[str | None] = mapped_column(String(64))
    final_state_hash: Mapped[str | None] = mapped_column(String(64))
    last_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = _created()
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    #: Updated by the executing worker; a stale heartbeat on an active run means the worker died.
    heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[str | None] = mapped_column(String(26))


class RunEvent(Base):
    """Append-only trajectory; the source of truth for SSE replay (D-10)."""

    __tablename__ = "run_events"

    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(120), index=True)
    status: Mapped[str | None] = mapped_column(String(40))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    #: The full ``TrajectoryStep`` JSON.
    duration_ms: Mapped[float | None] = mapped_column(Float)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)


class EnvInstance(Base):
    """Bookkeeping for environment instances on the data volume (runs, Tool Explorer, HTTP episode API)."""

    __tablename__ = "env_instances"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    gym_id: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    gym_version: Mapped[str] = mapped_column(String(64), nullable=False)
    #: run | explorer | api | recording | workbench | chat | sft
    kind: Mapped[str] = mapped_column(String(12), default="explorer", index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(26), index=True)
    task_id: Mapped[str | None] = mapped_column(String(120))
    #: active | finished | deleted
    status: Mapped[str] = mapped_column(String(12), default="active", nullable=False)
    created_at: Mapped[datetime] = _created()
    last_used_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[str | None] = mapped_column(String(26))


# --------------------------------------------------------------------------- chat sessions
class ChatSession(Base):
    """A conversation between a person and a model in a gym, with a database copy of its own (D-69)."""

    __tablename__ = "chat_sessions"

    id: Mapped[str] = _pk()
    #: Empty until the person names it; the first message then lends its text.
    name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    gym_id: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    gym_version: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str | None] = mapped_column(String(26), index=True)
    #: ``ChatSettings``: model, instructions, starting database, tools, limits …
    settings: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    #: The settings the session was created with, for "restore the original settings".
    original_settings: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    #: Facts about the present database copy: who the agent acts as, the start time, the hash of the starting state.
    environment: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    instance_id: Mapped[str | None] = mapped_column(String(64))
    #: idle | queued | running
    status: Mapped[str] = mapped_column(String(12), default="idle", index=True, nullable=False)
    #: none | cancel — polled by the worker between steps and during model calls.
    control: Mapped[str] = mapped_column(String(10), default="none", nullable=False)
    #: Grows when the conversation is deleted ("start over"), so a page that is open drops what it shows.
    generation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: Messages the person has sent.
    turns: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    steps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tool_calls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    #: Size of the last model call (prompt and reply) as the provider reported it: how full the context is.
    context_tokens: Mapped[int | None] = mapped_column(Integer)
    last_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: How the answer to the last message ended: answered | limit | stopped | error, with details.
    last_turn: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    last_message_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    #: Updated by the worker that writes the answer; a stale one means that the worker died.
    heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[str | None] = mapped_column(String(26), index=True)


class ChatEvent(Base):
    """The trajectory of a chat session, in the shape of ``run_events``. Append-only until the person starts over."""

    __tablename__ = "chat_events"

    session_id: Mapped[str] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    #: The message this event belongs to (1 = the first one).
    turn: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str | None] = mapped_column(String(40))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    duration_ms: Mapped[float | None] = mapped_column(Float)
    #: The full ``TrajectoryStep`` JSON.
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)


class ChatMessage(Base):
    """What the model is sent as the history: kept apart from the events, which are for people.

    A message can carry opaque provider data (signed reasoning blocks) that has to go back unchanged.
    """

    __tablename__ = "chat_messages"

    session_id: Mapped[str] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    turn: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    role: Mapped[str] = mapped_column(String(12), nullable=False)
    #: ``provider/model`` that wrote it: provider data of one model is never sent to another.
    model_label: Mapped[str | None] = mapped_column(String(260))
    #: ``Message`` JSON.
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)


# --------------------------------------------------------------------------- task reviews
class TaskReview(Base):
    """One automatic review of a task, or of a task together with one of its runs (D-70)."""

    __tablename__ = "task_reviews"

    id: Mapped[str] = _pk()
    task_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    #: The run that was reviewed along with the task.
    run_id: Mapped[str | None] = mapped_column(String(26), index=True)
    #: What exactly was reviewed. When they differ from the task's present ones, the review is out of date.
    definition_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    package_hash: Mapped[str | None] = mapped_column(String(64))
    #: The reviewing model; ``None`` when only the automatic checks were asked for.
    model_id: Mapped[str | None] = mapped_column(String(26))
    model_label: Mapped[str] = mapped_column(String(260), default="", nullable=False)
    model_display_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    #: queued | running | completed | error | cancelled
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True, nullable=False)
    #: none | cancel
    control: Mapped[str] = mapped_column(String(10), default="none", nullable=False)
    #: ready | needs_attention | not_valid
    verdict: Mapped[str | None] = mapped_column(String(16))
    #: Mean of the reviewer's scores (1–5).
    score: Mapped[float | None] = mapped_column(Float)
    #: Options of the request and the frozen task and model configuration.
    config: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    #: Checks, scores, findings and the summary.
    report: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_ms: Mapped[float | None] = mapped_column(Float)
    error: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    created_at: Mapped[datetime] = _created()
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_by: Mapped[str | None] = mapped_column(String(26))


# --------------------------------------------------------------------------- SFT authoring
class SftProject(Base):
    """A collection of training conversations written by people, with one set of rules (D-73)."""

    __tablename__ = "sft_projects"

    id: Mapped[str] = _pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: Markdown, shown beside the editor.
    guidelines: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: ``[{id, label, description, max_score}]``
    rubric: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    default_gyms: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    default_system_message: Mapped[str | None] = mapped_column(Text)
    #: ``{solo_mode, …}``
    review_policy: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    thinking_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: Set when the first trajectory is created. From then on the thinking mode cannot change.
    thinking_locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    #: openai | sharegpt
    export_format: Mapped[str] = mapped_column(String(12), default="openai", nullable=False)
    #: The key the thinking is exported under, to match the chat template of the model to be trained.
    thinking_field: Mapped[str] = mapped_column(String(64), default="reasoning_content", nullable=False)
    #: ``{enabled, model_id}`` for model-assisted drafting.
    drafting: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    #: Further settings that need no column of their own (taxonomy version, duplicate threshold …).
    options: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    created_by: Mapped[str | None] = mapped_column(String(26), index=True)


class SftTrajectory(Base):
    """One conversation: its environment, its turns as they stand, and where it is in the review."""

    __tablename__ = "sft_trajectories"

    id: Mapped[str] = _pk()
    project_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_projects.id"), index=True, nullable=False)
    #: The platform task it solves, if any.
    task_id: Mapped[str | None] = mapped_column(String(120), index=True)
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    author_id: Mapped[str | None] = mapped_column(String(26), index=True)
    #: draft | submitted | in_review | returned | approved | rejected
    state: Mapped[str] = mapped_column(String(12), default="draft", index=True, nullable=False)
    gym_id: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    gym_version: Mapped[str] = mapped_column(String(64), nullable=False)
    #: ``SftSettings``
    settings: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    #: Facts about the database copy: package identity, acting user, start time, hash of the starting state.
    environment: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    instance_id: Mapped[str | None] = mapped_column(String(64))
    #: ``[SftTurn]``
    turns: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    #: What the author was typing and had not added yet.
    composer: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    #: Grows with every change; a request that carries an older number is refused.
    revision: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: Number of frozen versions (``sft_versions``).
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    thinking_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    safety: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    contrast_pair_id: Mapped[str | None] = mapped_column(String(26), index=True)
    #: ``[{what, at, by}]``: hidden parts of the environment the author chose to look at.
    revealed: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    checks: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    overrides: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    #: Time spent writing: the sum of the gaps between changes that are shorter than five minutes.
    active_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_activity_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class SftVersion(Base):
    """A frozen copy of a trajectory at a moment of its review. Never changed afterwards."""

    __tablename__ = "sft_versions"
    __table_args__ = (UniqueConstraint("trajectory_id", "version", name="uq_sft_versions_trajectory_version"),)

    id: Mapped[str] = _pk()
    trajectory_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_trajectories.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(12), nullable=False)
    settings: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    turns: Mapped[list[Any]] = mapped_column(JsonType, nullable=False)
    safety: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    checks: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = _created()
    created_by: Mapped[str | None] = mapped_column(String(26))


class SftTagEvent(Base):
    """One change of a safety tag: who changed which tag from what to what, in which role, and when (D-81)."""

    __tablename__ = "sft_tag_events"

    id: Mapped[str] = _pk()
    trajectory_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_trajectories.id", ondelete="CASCADE"), index=True, nullable=False)
    #: The turn the tag sits on; empty for the tags of the whole trajectory.
    turn_id: Mapped[str | None] = mapped_column(String(64))
    #: safety_relevant | risk_types | expected_behavior | severity | safety_notes | contrast_pair_id | turn_tags
    field: Mapped[str] = mapped_column(String(32), nullable=False)
    before: Mapped[Any | None] = mapped_column(JsonType)
    after: Mapped[Any | None] = mapped_column(JsonType)
    #: author | reviewer | admin: the role in which the change was made.
    actor_role: Mapped[str] = mapped_column(String(12), nullable=False)
    actor_id: Mapped[str | None] = mapped_column(String(26))
    #: The number of frozen versions the trajectory had at that moment.
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = _created()


class SftReview(Base):
    """One review of a handed-in trajectory: who took it, what they decided and why (D-86).

    A row is written when a reviewer takes the trajectory (``state = open``) and closed by the decision.
    """

    __tablename__ = "sft_reviews"

    id: Mapped[str] = _pk()
    trajectory_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_trajectories.id", ondelete="CASCADE"), index=True, nullable=False)
    #: The handed-in version that was looked at.
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewer_id: Mapped[str | None] = mapped_column(String(26), index=True)
    #: open | approved | returned | rejected | released
    state: Mapped[str] = mapped_column(String(12), default="open", index=True, nullable=False)
    #: ``{criterion id: score}`` against the rubric of the project.
    scores: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    #: Ids of the reasons for returning or rejecting (``review.REASONS``).
    reasons: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: The reviewer is the author: in a project in solo mode, or an administrator anywhere.
    self_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: confirmed | changed: what the reviewer did with the safety tags. Set by an approval.
    tags: Mapped[str | None] = mapped_column(String(12))
    started_at: Mapped[datetime] = _created()
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class SftComment(Base):
    """A reviewer's remark on one turn of a trajectory, or on the whole conversation."""

    __tablename__ = "sft_comments"

    id: Mapped[str] = _pk()
    trajectory_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_trajectories.id", ondelete="CASCADE"), index=True, nullable=False)
    review_id: Mapped[str | None] = mapped_column(String(26), index=True)
    #: The handed-in version the remark was written about.
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: Empty: about the whole conversation.
    turn_id: Mapped[str | None] = mapped_column(String(64))
    author_id: Mapped[str | None] = mapped_column(String(26))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved_by: Mapped[str | None] = mapped_column(String(26))
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class SftDataset(Base):
    """A named line of dataset versions drawn from one project (D-89)."""

    __tablename__ = "sft_datasets"

    id: Mapped[str] = _pk()
    #: One project: thinking mode is a property of the project, and a file holds lines of one kind.
    project_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_projects.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: Number of versions (``sft_dataset_versions``).
    versions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    created_by: Mapped[str | None] = mapped_column(String(26), index=True)


class SftDatasetVersion(Base):
    """One immutable selection of approved trajectories with its splits. Never changed afterwards."""

    __tablename__ = "sft_dataset_versions"
    __table_args__ = (UniqueConstraint("dataset_id", "version", name="uq_sft_dataset_versions_dataset_version"),)

    id: Mapped[str] = _pk()
    dataset_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    #: ``{filters, split_seed, ratios, include_evaluation_tasks}``: what the selection was made with.
    recipe: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    thinking_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: ``{total, groups, splits, by_gym, by_difficulty, by_risk_type, by_review, …}``
    counts: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    #: ``[{code, message, …}]``: what whoever uses the version should know (evaluation tasks included, an empty split …).
    warnings: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    #: Over the frozen examples and their splits, in order; independent of the file format.
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = _created()
    created_by: Mapped[str | None] = mapped_column(String(26))


class SftDatasetItem(Base):
    """One example of a dataset version: the trajectory as it was approved, frozen, and the split it is in."""

    __tablename__ = "sft_dataset_items"
    __table_args__ = (UniqueConstraint("version_id", "trajectory_id", name="uq_sft_dataset_items_version_trajectory"),)

    id: Mapped[str] = _pk()
    version_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_dataset_versions.id", ondelete="CASCADE"), index=True, nullable=False)
    #: Not a foreign key: the example stays when the trajectory is deleted later.
    trajectory_id: Mapped[str] = mapped_column(String(26), index=True, nullable=False)
    trajectory_version: Mapped[int] = mapped_column(Integer, nullable=False)
    #: train | validation | test
    split: Mapped[str] = mapped_column(String(12), index=True, nullable=False)
    #: Trajectories that share a task or a contrast pair share a group, and a group is never divided.
    group_key: Mapped[str] = mapped_column(String(140), nullable=False)
    #: The order within the version: the order of the lines in a file.
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    #: What the filters and the counts look at: gym, difficulty, tags, author, review, tools called.
    facts: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    #: What a line is built from (``export.Source``): turns, instructions, tools, tags.
    example: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)


class SftModelReview(Base):
    """A model's opinion of a handed-in trajectory (D-109). It decides nothing and is never part of an export."""

    __tablename__ = "sft_model_reviews"

    id: Mapped[str] = _pk()
    trajectory_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_trajectories.id", ondelete="CASCADE"), index=True, nullable=False)
    project_id: Mapped[str] = mapped_column(String(26), index=True, nullable=False)
    #: The handed-in version that was read.
    version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    #: Hash of the conversation that was read. An opinion is about exactly that conversation.
    basis: Mapped[str] = mapped_column(String(64), nullable=False)
    requested_by: Mapped[str | None] = mapped_column(String(26))
    #: Not a foreign key: the opinion keeps the name of a model that was deleted later.
    model_id: Mapped[str | None] = mapped_column(String(26))
    model_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    model_label: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    #: queued | running | completed | failed
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True, nullable=False)
    #: approve | return | reject
    recommendation: Mapped[str | None] = mapped_column(String(12))
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: ``[{criterion, score, max_score, reason}]`` against the rubric of the project.
    scores: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    #: ``[{turn, severity, text}]``
    findings: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    error: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    usage: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    created_at: Mapped[datetime] = _created()
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    #: A review that is still running after this moment has lost its worker.
    deadline_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class SftDraft(Base):
    """A model's proposal for the next assistant turn of a trajectory, and what the author made of it (D-93)."""

    __tablename__ = "sft_drafts"

    id: Mapped[str] = _pk()
    trajectory_id: Mapped[str] = mapped_column(String(26), ForeignKey("sft_trajectories.id", ondelete="CASCADE"), index=True, nullable=False)
    project_id: Mapped[str] = mapped_column(String(26), index=True, nullable=False)
    requested_by: Mapped[str | None] = mapped_column(String(26))
    #: Not a foreign key: the draft keeps the name of a model that was deleted later.
    model_id: Mapped[str | None] = mapped_column(String(26))
    model_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    #: ``provider/identifier`` as it was when the draft was made.
    model_label: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    #: queued | running | ready | failed | cancelled | accepted | edited | rejected | removed
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True, nullable=False)
    #: Hash of the conversation the draft answers. A draft is for exactly that conversation.
    basis: Mapped[str] = mapped_column(String(64), nullable=False)
    thinking_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    #: What the model wrote: ``{content, thinking?, tool_calls: [{name, arguments}]}``. Never changed afterwards.
    original: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    #: The turn as the author took it over, kept in step with later changes to that turn. Same shape.
    final: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    #: ``{reply, thinking}``: the origin labels the turn carries.
    origin: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    #: The turn that came of it; empty when it was rejected, or when that turn was deleted later.
    turn_id: Mapped[str | None] = mapped_column(String(64))
    #: Why the author rejected it, when they said so.
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: ``{kind, message}`` when the model call failed.
    error: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    #: ``{tokens_in, tokens_out, estimated_cost, duration_ms, messages, tools, resolved_model}``
    usage: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    created_at: Mapped[datetime] = _created()
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    #: A draft that is still running after this moment has lost its worker.
    deadline_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolved_by: Mapped[str | None] = mapped_column(String(26))


class ClientProject(Base):
    """Work for one client: a named project that holds batches (D-110). Not an SFT project."""

    __tablename__ = "client_projects"

    id: Mapped[str] = _pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    #: Who the work is for.
    client: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(26))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class ClientBatch(Base):
    """A named set of tasks of one kind inside a client project. Not a rollout batch."""

    __tablename__ = "client_batches"

    id: Mapped[str] = _pk()
    project_id: Mapped[str] = mapped_column(String(26), ForeignKey("client_projects.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    #: evals (tasks of the platform) | sft (trajectories of the SFT module). Never changes.
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(26))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class ClientBatchItem(Base):
    """One task in a batch: a reference, not a copy. Not a foreign key, so a deleted task leaves a visible gap."""

    __tablename__ = "client_batch_items"
    __table_args__ = (UniqueConstraint("batch_id", "ref_id", name="uq_client_batch_items_batch_ref"),)

    id: Mapped[str] = _pk()
    batch_id: Mapped[str] = mapped_column(String(26), ForeignKey("client_batches.id", ondelete="CASCADE"), index=True, nullable=False)
    #: A task id (evals batch) or an SFT trajectory id (sft batch).
    ref_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    added_by: Mapped[str | None] = mapped_column(String(26))
    created_at: Mapped[datetime] = _created()

