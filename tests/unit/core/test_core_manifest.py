"""``gym.json`` contract: identifiers, versions, package-relative paths, environment settings."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from core_samples import REAL_GYM_DIRS, read_json
from pydantic import ValidationError
from rlgym_core import (
    ActingPrincipal,
    DatabaseSpec,
    EnvironmentSpec,
    GymLimits,
    GymManifest,
    GymView,
    RuntimeSpec,
)

#: (path inside the manifest, is the field optional)
PATH_FIELDS: list[tuple[tuple[str, ...], bool]] = [
    (("runtime", "entrypoint"), False),
    (("database", "schema"), False),
    (("database", "migrations"), True),
    (("database", "seed"), True),
    (("environment", "init_script"), True),
    (("environment", "instructions"), True),
    (("environment", "views"), True),
    (("tools",), False),
    (("verifiers",), True),
    (("oracle_tasks",), True),
    (("docs",), True),
]
BAD_PATHS = [
    "/etc/passwd",
    "/abs/schema.sql",
    "C:/Windows/system32",
    "c:relative",
    "D:\\data\\schema.sql",
    "..",
    "../outside.sql",
    "a/../../outside.sql",
    "a/..",
    "tools\\tools.json",
    "\\\\server\\share\\x",
    "",
]
GOOD_PATHS = ["a.sql", "a/b/c.sql", "a..b/c", "..a/b", "a/b..", ".hidden/x", "dir/", "./a", "weird name/ü.json"]


def _set(data: dict[str, Any], path: tuple[str, ...], value: Any) -> dict[str, Any]:
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


def _path_id(value: Any) -> str:
    if isinstance(value, tuple):
        return ".".join(value[0])
    return repr(value)


# --------------------------------------------------------------------------- real manifests
@pytest.mark.parametrize("gym", sorted(REAL_GYM_DIRS))
def test_real_manifests_are_valid(gym: str) -> None:
    data = read_json(REAL_GYM_DIRS[gym] / "gym.json")
    manifest = GymManifest.model_validate(data)
    assert manifest.id == gym
    assert manifest.ref == f"{gym}@{manifest.version}"
    assert manifest.database.schema_file == data["database"]["schema"]
    assert manifest.environment.initial_time.utcoffset() == timedelta(0)
    assert manifest.environment.acting_principal.role in manifest.environment.roles


def test_helpdesk_manifest_values(helpdesk_manifest_data: dict[str, Any]) -> None:
    manifest = GymManifest.model_validate(helpdesk_manifest_data)
    assert manifest.ref == "helpdesk@1.0.0"
    assert manifest.environment.initial_time == datetime(2026, 1, 15, 9, 0, tzinfo=UTC)
    assert manifest.environment.acting_principal.user_ref == "support_agents:agent_007"
    assert manifest.environment.acting_principal.table == "support_agents"
    assert manifest.environment.acting_principal.user_id == "agent_007"
    assert manifest.environment.roles["admin"] == ["*"]
    assert (manifest.limits.max_tool_output_chars, manifest.limits.default_page_size, manifest.limits.max_page_size) == (8000, 20, 50)


def test_minimal_manifest_gets_documented_defaults() -> None:
    manifest = GymManifest.model_validate(
        {
            "id": "tiny",
            "name": "Tiny",
            "version": "0.0.1",
            "environment": {"initial_time": "2026-01-01T00:00:00Z", "acting_principal": {"user_ref": "users:u1"}},
        }
    )
    assert manifest.schema_version == "1.0"
    assert manifest.runtime == RuntimeSpec(language="python", python_version="3.11", entrypoint="tools/__init__.py", dependencies=[])
    assert manifest.database.engine == "sqlite"
    assert manifest.database.schema_file == "database/schema.sql"
    assert manifest.database.seed is None and manifest.database.migrations is None
    assert manifest.tools == "tools/tools.json"
    assert manifest.docs == "README.md"
    assert manifest.verifiers is None and manifest.oracle_tasks is None
    assert manifest.environment.time_advance_per_step_seconds == 1
    assert manifest.environment.roles == {}
    assert manifest.environment.acting_principal.role is None
    assert manifest.limits == GymLimits(max_tool_output_chars=8000, default_page_size=20, max_page_size=100)


@pytest.mark.parametrize("missing", ["id", "name", "version", "environment"])
def test_required_top_level_fields(manifest_data: dict[str, Any], missing: str) -> None:
    del manifest_data[missing]
    with pytest.raises(ValidationError) as caught:
        GymManifest.model_validate(manifest_data)
    assert [error["loc"] for error in caught.value.errors()] == [(missing,)]


# --------------------------------------------------------------------------- id and version
@pytest.mark.parametrize("gym_id", ["ab", "a1", "a_b", "helpdesk", "crm_v2", "a" * 48])
def test_valid_gym_ids(manifest_data: dict[str, Any], gym_id: str) -> None:
    assert GymManifest.model_validate({**manifest_data, "id": gym_id}).id == gym_id


@pytest.mark.parametrize(
    "gym_id",
    ["", "a", "A1", "Helpdesk", "1abc", "_abc", "has-dash", "has space", "dot.ted", "a" * 49, "é1", "abc\n", "ab/cd", "../ab", "ab\\cd"],
)
def test_invalid_gym_ids(manifest_data: dict[str, Any], gym_id: str) -> None:
    with pytest.raises(ValidationError) as caught:
        GymManifest.model_validate({**manifest_data, "id": gym_id})
    assert caught.value.errors()[0]["loc"] == ("id",)


@pytest.mark.parametrize("version", ["0.0.0", "1.0.0", "10.20.30", "1.0.0-rc.1", "1.0.0-alpha-1", "1.0.0+build.5", "2.1.0+2026-01-01"])
def test_valid_versions(manifest_data: dict[str, Any], version: str) -> None:
    manifest = GymManifest.model_validate({**manifest_data, "version": version})
    assert manifest.ref == f"faulty@{version}"


@pytest.mark.parametrize("version", ["", "1", "1.0", "v1.0.0", "1.0.0.0", "1.0.x", "1.0.0-", "1.0.0+", " 1.0.0", "1.0.0 ", "1.0.0\n", "1,0,0", "latest"])
def test_invalid_versions(manifest_data: dict[str, Any], version: str) -> None:
    with pytest.raises(ValidationError) as caught:
        GymManifest.model_validate({**manifest_data, "version": version})
    assert caught.value.errors()[0]["loc"] == ("version",)


def test_prerelease_combined_with_build_metadata_is_not_accepted(manifest_data: dict[str, Any]) -> None:
    # Current behaviour (stricter than SemVer 2.0, which allows ``1.0.0-rc.1+build.5``); see the report.
    with pytest.raises(ValidationError):
        GymManifest.model_validate({**manifest_data, "version": "1.0.0-rc.1+build.5"})


@pytest.mark.parametrize("schema_version", ["1.0", "1.1", "1.25", "1"])
def test_compatible_schema_versions(manifest_data: dict[str, Any], schema_version: str) -> None:
    assert GymManifest.model_validate({**manifest_data, "schema_version": schema_version}).schema_version == schema_version


@pytest.mark.parametrize("schema_version", ["2.0", "0.9", "10.0", "", "x.1"])
def test_incompatible_schema_versions(manifest_data: dict[str, Any], schema_version: str) -> None:
    with pytest.raises(ValidationError, match="unsupported schema_version"):
        GymManifest.model_validate({**manifest_data, "schema_version": schema_version})


@pytest.mark.parametrize("name", ["", "x" * 121])
def test_name_length_is_bounded(manifest_data: dict[str, Any], name: str) -> None:
    with pytest.raises(ValidationError):
        GymManifest.model_validate({**manifest_data, "name": name})


# --------------------------------------------------------------------------- path validation
@pytest.mark.parametrize("field", PATH_FIELDS, ids=_path_id)
@pytest.mark.parametrize("bad", BAD_PATHS, ids=repr)
def test_paths_escaping_the_package_are_rejected(manifest_data: dict[str, Any], field: tuple[tuple[str, ...], bool], bad: str) -> None:
    path, _optional = field
    with pytest.raises(ValidationError) as caught:
        GymManifest.model_validate(_set(manifest_data, path, bad))
    errors = caught.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == path
    assert "relative POSIX path" in errors[0]["msg"]


@pytest.mark.parametrize("field", PATH_FIELDS, ids=_path_id)
@pytest.mark.parametrize("good", GOOD_PATHS, ids=repr)
def test_relative_posix_paths_are_accepted(manifest_data: dict[str, Any], field: tuple[tuple[str, ...], bool], good: str) -> None:
    path, _optional = field
    GymManifest.model_validate(_set(manifest_data, path, good))


@pytest.mark.parametrize("field", [f for f in PATH_FIELDS if f[1]], ids=_path_id)
def test_optional_paths_may_be_null(manifest_data: dict[str, Any], field: tuple[tuple[str, ...], bool]) -> None:
    path, _optional = field
    manifest = GymManifest.model_validate(_set(manifest_data, path, None))
    dumped = manifest.model_dump(by_alias=True)
    for key in path:
        dumped = dumped[key]
    assert dumped is None


@pytest.mark.parametrize("field", [f for f in PATH_FIELDS if not f[1]], ids=_path_id)
def test_mandatory_paths_may_not_be_null(manifest_data: dict[str, Any], field: tuple[tuple[str, ...], bool]) -> None:
    path, _optional = field
    with pytest.raises(ValidationError):
        GymManifest.model_validate(_set(manifest_data, path, None))


@pytest.mark.parametrize("bad", ["/x.sql", "..\\x.sql", "a/../x.sql"])
def test_path_validation_also_applies_by_field_name(bad: str) -> None:
    with pytest.raises(ValidationError):
        DatabaseSpec.model_validate({"schema_file": bad})
    with pytest.raises(ValidationError):
        DatabaseSpec.model_validate({"schema": bad})
    with pytest.raises(ValidationError):
        RuntimeSpec.model_validate({"entrypoint": bad})


# --------------------------------------------------------------------------- nested specs
def test_runtime_language_must_be_python() -> None:
    with pytest.raises(ValidationError):
        RuntimeSpec.model_validate({"language": "javascript"})


@pytest.mark.parametrize("engine", ["sqlite", "postgresql"])
def test_supported_database_engines(engine: str) -> None:
    assert DatabaseSpec.model_validate({"engine": engine}).engine == engine


def test_unsupported_database_engine() -> None:
    with pytest.raises(ValidationError):
        DatabaseSpec.model_validate({"engine": "mysql"})


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-01-15T09:00:00Z", datetime(2026, 1, 15, 9, 0, tzinfo=UTC)),
        ("2026-01-15T09:00:00", datetime(2026, 1, 15, 9, 0, tzinfo=UTC)),
        ("2026-01-15T11:00:00+02:00", datetime(2026, 1, 15, 9, 0, tzinfo=UTC)),
        (datetime(2026, 1, 15, 9, 0), datetime(2026, 1, 15, 9, 0, tzinfo=UTC)),
    ],
)
def test_initial_time_is_normalised_to_utc(value: Any, expected: datetime) -> None:
    spec = EnvironmentSpec.model_validate({"initial_time": value, "acting_principal": {"user_ref": "users:u1"}})
    assert spec.initial_time == expected
    assert spec.initial_time.utcoffset() == timedelta(0)


@pytest.mark.parametrize("value", ["yesterday", "", None, "2026-99-01T00:00:00Z"])
def test_initial_time_must_be_a_timestamp(value: Any) -> None:
    with pytest.raises(ValidationError):
        EnvironmentSpec.model_validate({"initial_time": value, "acting_principal": {"user_ref": "users:u1"}})


def test_time_advance_may_be_zero_but_not_negative() -> None:
    base = {"initial_time": "2026-01-01T00:00:00Z", "acting_principal": {"user_ref": "users:u1"}}
    assert EnvironmentSpec.model_validate({**base, "time_advance_per_step_seconds": 0}).time_advance_per_step_seconds == 0
    with pytest.raises(ValidationError):
        EnvironmentSpec.model_validate({**base, "time_advance_per_step_seconds": -1})


@pytest.mark.parametrize(
    ("user_ref", "table", "user_id"),
    [
        ("users:user_1", "users", "user_1"),
        ("support_agents:agent_007", "support_agents", "agent_007"),
        ("_t:1", "_t", "1"),
        ("users:a:b", "users", "a:b"),
        ("users:id with spaces", "users", "id with spaces"),
    ],
)
def test_acting_principal_reference(user_ref: str, table: str, user_id: str) -> None:
    principal = ActingPrincipal(user_ref=user_ref)
    assert (principal.table, principal.user_id, principal.role) == (table, user_id, None)


@pytest.mark.parametrize("user_ref", ["", "users", "users:", ":user_1", "1users:x", "my-table:x", "my table:x", "users;drop:x"])
def test_invalid_acting_principal_reference(user_ref: str) -> None:
    with pytest.raises(ValidationError):
        ActingPrincipal(user_ref=user_ref)


@pytest.mark.parametrize(
    "limits",
    [
        {"max_tool_output_chars": 199},
        {"max_tool_output_chars": 0},
        {"default_page_size": 0},
        {"default_page_size": 501},
        {"max_page_size": 0},
        {"max_page_size": 1001},
        {"default_page_size": "many"},
    ],
)
def test_limits_out_of_range(limits: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        GymLimits.model_validate(limits)


@pytest.mark.parametrize(
    "limits",
    [{"max_tool_output_chars": 200}, {"default_page_size": 1, "max_page_size": 1}, {"default_page_size": 500, "max_page_size": 1000}],
)
def test_limits_at_the_boundaries(limits: dict[str, Any]) -> None:
    assert GymLimits.model_validate(limits).model_dump(exclude_unset=True) == limits


def test_default_page_size_above_max_page_size_is_not_rejected() -> None:
    # Current behaviour: the two limits are validated independently (flagged as a design question).
    limits = GymLimits(default_page_size=20, max_page_size=10)
    assert limits.default_page_size > limits.max_page_size


def test_gym_view_contract() -> None:
    view = GymView(id="open", label="Open notes", base_table="notes", sql="SELECT * FROM notes")
    assert view.description == ""
    for missing in ("id", "label", "base_table", "sql"):
        payload = view.model_dump()
        del payload[missing]
        with pytest.raises(ValidationError):
            GymView.model_validate(payload)


def test_helpdesk_views_file_matches_the_view_contract() -> None:
    views = read_json(REAL_GYM_DIRS["helpdesk"] / "environment" / "views.json")
    parsed = [GymView.model_validate(view) for view in views]
    assert len({view.id for view in parsed}) == len(parsed) >= 1


def test_manifest_validation_reports_every_problem_at_once(manifest_data: dict[str, Any]) -> None:
    broken = copy.deepcopy(manifest_data)
    broken["id"] = "Bad Id"
    broken["version"] = "one"
    broken["tools"] = "../tools.json"
    broken["limits"]["max_page_size"] = 0
    with pytest.raises(ValidationError) as caught:
        GymManifest.model_validate(broken)
    assert {error["loc"] for error in caught.value.errors()} == {("id",), ("version",), ("tools",), ("limits", "max_page_size")}
