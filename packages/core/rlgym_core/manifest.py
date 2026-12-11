"""Gym manifest — ``gym.json`` (spec §4.1)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from .common import SCHEMA_VERSION, Contract, ensure_utc

GYM_ID_PATTERN = r"^[a-z][a-z0-9_]{1,47}$"
SEMVER_PATTERN = r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$"
_REL_PATH_BAD = re.compile(r"(^/|^[A-Za-z]:|\\|(^|/)\.\.(/|$))")


def _check_rel_path(value: str | None) -> str | None:
    if value is None:
        return value
    if not value or _REL_PATH_BAD.search(value):
        raise ValueError(f"must be a relative POSIX path inside the package, got {value!r}")
    return value


class RuntimeSpec(Contract):
    language: Literal["python"] = "python"
    python_version: str = "3.11"
    entrypoint: str = "tools/__init__.py"
    dependencies: list[str] = Field(default_factory=list)

    _v_entry = field_validator("entrypoint")(_check_rel_path)


class DatabaseSpec(Contract):
    engine: Literal["sqlite", "postgresql"] = "sqlite"
    schema_file: str = Field("database/schema.sql", alias="schema")
    migrations: str | None = None
    #: ``.sql`` script or deterministic ``.py`` generator exposing ``seed(db, rng, initial_time)``.
    seed: str | None = None
    required_tables: list[str] = Field(default_factory=list)

    _v_paths = field_validator("schema_file", "migrations", "seed")(_check_rel_path)


class ActingPrincipal(Contract):
    """``user_ref`` is ``<table>:<primary key>`` of a seeded user row."""

    user_ref: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*:.+$")
    role: str | None = None

    @property
    def table(self) -> str:
        return self.user_ref.split(":", 1)[0]

    @property
    def user_id(self) -> str:
        return self.user_ref.split(":", 1)[1]


class EnvironmentSpec(Contract):
    initial_time: datetime
    time_advance_per_step_seconds: int = Field(1, ge=0)
    acting_principal: ActingPrincipal
    init_script: str | None = None
    instructions: str | None = None
    #: Extension (D-18): role name → granted permissions (``"*"`` grants everything).
    roles: dict[str, list[str]] = Field(default_factory=dict)
    #: Extension (D-18): JSON file describing gym-aware state views for the UI.
    views: str | None = None

    _v_paths = field_validator("init_script", "instructions", "views")(_check_rel_path)

    @field_validator("initial_time")
    @classmethod
    def _utc(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class GymLimits(Contract):
    max_tool_output_chars: int = Field(8000, ge=200)
    default_page_size: int = Field(20, ge=1, le=500)
    max_page_size: int = Field(100, ge=1, le=1000)


class GymManifest(Contract):
    schema_version: str = SCHEMA_VERSION
    id: str = Field(pattern=GYM_ID_PATTERN)
    name: str = Field(min_length=1, max_length=120)
    version: str = Field(pattern=SEMVER_PATTERN)
    description: str = ""
    domain: str = "general"
    author: str = ""
    license: str = ""
    runtime: RuntimeSpec = Field(default_factory=RuntimeSpec)
    database: DatabaseSpec = Field(default_factory=DatabaseSpec)
    environment: EnvironmentSpec
    tools: str = "tools/tools.json"
    verifiers: str | None = None
    oracle_tasks: str | None = None
    docs: str | None = "README.md"
    limits: GymLimits = Field(default_factory=GymLimits)

    _v_paths = field_validator("tools", "verifiers", "oracle_tasks", "docs")(_check_rel_path)

    @field_validator("schema_version")
    @classmethod
    def _schema_version(cls, value: str) -> str:
        if value.split(".")[0] != SCHEMA_VERSION.split(".")[0]:
            raise ValueError(f"unsupported schema_version {value!r}; this platform supports {SCHEMA_VERSION}")
        return value

    @property
    def ref(self) -> str:
        return f"{self.id}@{self.version}"


class GymView(Contract):
    """A gym-aware read-only view for the environment state panel."""

    id: str
    label: str
    description: str = ""
    #: Table whose primary key identifies rows (used to highlight changed rows).
    base_table: str
    sql: str
