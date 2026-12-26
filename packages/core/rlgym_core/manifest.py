"""Gym manifest — ``gym.json`` (spec §4.1)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator, model_serializer, model_validator

from .common import SCHEMA_VERSION, Contract, ensure_utc

GYM_ID_PATTERN = r"^[a-z][a-z0-9_]{1,47}$"
#: Identifier of a seed database (a named starting state of a gym). Safe as a file name.
SEED_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$"
#: Id of the implicit seed database of a gym that declares a single ``database.seed``.
DEFAULT_SEED_ID = "default"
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


class ActingPrincipal(Contract):
    """``user_ref`` is ``<table>:<primary key>`` of a seeded user row."""

    user_ref: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*:.+$")
    role: str | None = None
    #: Read-only SQL returning the primary key of the user to act as when ``user_ref`` does not exist
    #: in the database at hand (another seed database of the same gym, an uploaded one, …).
    fallback_query: str | None = None
    #: Context values: fields of the user's row that the tools see with *another* value, for example
    #: ``{"org_id": "…"}`` to act as this user inside another organisation. Every key is a column of the
    #: user's table. Empty = the tools see the row as it is stored.
    context: dict[str, str | int | float | bool | None] | None = None

    @field_validator("context")
    @classmethod
    def _check_context(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if not value:
            return None
        if len(value) > 20:
            raise ValueError("at most 20 context values")
        for key, item in value.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", key):
                raise ValueError(f"context field {key!r} is not a column name")
            if isinstance(item, str) and len(item) > 500:
                raise ValueError(f"context value of {key!r} is longer than 500 characters")
        return dict(value)

    @model_serializer(mode="wrap")
    def _dump(self, handler: Any) -> dict[str, Any]:
        # Without context values the stored form is exactly what it was before they existed, so the
        # hash of every existing task definition stays the same.
        data = handler(self)
        if data.get("context") is None:
            data.pop("context", None)
        return data

    @property
    def table(self) -> str:
        return self.user_ref.split(":", 1)[0]

    @property
    def user_id(self) -> str:
        return self.user_ref.split(":", 1)[1]


class SeedDatabaseSpec(Contract):
    """One named starting database of a gym (``database.seeds``).

    A gym may ship several: every one is loaded into the same schema, so tools and tasks work on all
    of them. More can be added at runtime by uploading a seed that matches the schema.
    """

    id: str = Field(pattern=SEED_ID_PATTERN)
    name: str = ""
    description: str = ""
    #: ``.sql`` script (run after the schema) or deterministic ``.py`` generator. ``None`` = schema only.
    file: str | None = None
    default: bool = False
    #: Frozen start time of episodes on this database (defaults to ``environment.initial_time``).
    initial_time: datetime | None = None
    #: Acting user for this database (defaults to ``environment.acting_principal``).
    acting_principal: ActingPrincipal | None = None
    #: Provenance facts for display (original database id, exporting system, …).
    source: dict[str, str] = Field(default_factory=dict)

    _v_paths = field_validator("file")(_check_rel_path)

    @field_validator("initial_time")
    @classmethod
    def _utc(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class DatabaseSpec(Contract):
    engine: Literal["sqlite", "postgresql"] = "sqlite"
    schema_file: str = Field("database/schema.sql", alias="schema")
    migrations: str | None = None
    #: ``.sql`` script or deterministic ``.py`` generator exposing ``seed(db, rng, initial_time)``.
    seed: str | None = None
    #: Several named seed databases (use this *or* ``seed``).
    seeds: list[SeedDatabaseSpec] = Field(default_factory=list)
    required_tables: list[str] = Field(default_factory=list)

    _v_paths = field_validator("schema_file", "migrations", "seed")(_check_rel_path)

    @model_validator(mode="after")
    def _check_seeds(self) -> DatabaseSpec:
        if self.seeds and self.seed:
            raise ValueError("use either database.seed (one seed) or database.seeds (several), not both")
        ids = [seed.id for seed in self.seeds]
        duplicates = sorted({seed_id for seed_id in ids if ids.count(seed_id) > 1})
        if duplicates:
            raise ValueError(f"duplicate seed database id(s): {', '.join(duplicates)}")
        if sum(1 for seed in self.seeds if seed.default) > 1:
            raise ValueError("at most one seed database may be marked as default")
        return self

    def seed_databases(self) -> list[SeedDatabaseSpec]:
        """Every seed database of the package (a single ``seed`` becomes the implicit ``default`` one)."""
        if self.seeds:
            return list(self.seeds)
        return [SeedDatabaseSpec(id=DEFAULT_SEED_ID, name="Default", file=self.seed, default=True)]

    def default_seed(self) -> SeedDatabaseSpec:
        seeds = self.seed_databases()
        return next((seed for seed in seeds if seed.default), seeds[0])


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
