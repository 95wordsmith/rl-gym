"""Frozen clock, acting principal, deterministic ids and episode configuration errors."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest
from envruntime_support import FAULTY_DIR, call, copy_gym, data_of, error_of, load, read_json, write_json
from rlgym_core import ActingPrincipal, EpisodeConfig, GymManifest, InitialStateRef
from rlgym_envruntime import (
    EnvManager,
    EpisodeConfigError,
    EpisodeStateError,
    GymRegistry,
    principal_summary,
    resolve_principal,
    sqlite_session,
)
from rlgym_sdk import Principal

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


def as_principal(user_ref: str, role: str | None = None) -> EpisodeConfig:
    return EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref=user_ref, role=role))


def manager_for(gym_dir, tmp_path) -> EnvManager:
    registry = GymRegistry(None, None)
    registry.add(load(gym_dir))
    return EnvManager(tmp_path / "data", registry)


# --------------------------------------------------------------------------- frozen clock
def test_time_is_frozen_within_a_step_and_advances_between_steps(env):
    seen = []
    for index in range(4):
        result = call(env, "uses_rng_and_ids")
        values = data_of(result)
        seen.append(values["now"])
        assert values["step_index"] == index
        assert result.info.env_time == T0 + timedelta(seconds=60 * index)
    assert seen == ["2026-03-01T12:00:00Z", "2026-03-01T12:01:00Z", "2026-03-01T12:02:00Z", "2026-03-01T12:03:00Z"]
    clock = env.clock()
    assert clock.now() == T0 + timedelta(minutes=4) and clock.now() == clock.now()
    assert env.describe()["current_time"] == "2026-03-01T12:04:00Z"


def test_timestamps_written_by_tools_use_the_step_time(env):
    call(env, "list_notes")
    created = data_of(call(env, "create_note", title="Stamped"))["note"]
    assert (created["created_at"], created["updated_at"]) == ("2026-03-01T12:01:00Z", "2026-03-01T12:01:00Z")
    updated = data_of(call(env, "update_note", note_id=created["id"], body="later"))["note"]
    assert (updated["created_at"], updated["updated_at"]) == ("2026-03-01T12:01:00Z", "2026-03-01T12:02:00Z")
    log = env.db.query("SELECT action, at FROM note_log WHERE note_id = :id ORDER BY at", id=created["id"])
    assert log == [{"action": "created", "at": "2026-03-01T12:01:00Z"}, {"action": "edited", "at": "2026-03-01T12:02:00Z"}]


def test_failed_steps_advance_the_clock_too(env):
    assert call(env, "get_note", note_id="N-999").info.env_time == T0
    assert call(env, "no_such_tool").info.env_time == T0 + timedelta(minutes=1)
    assert call(env, "crash").info.env_time == T0 + timedelta(minutes=2)
    assert data_of(call(env, "uses_rng_and_ids"))["now"] == "2026-03-01T12:03:00Z"


def test_wall_clock_time_never_leaks_into_the_episode(env):
    note = data_of(call(env, "create_note", title="a"))["note"]
    assert (note["created_at"], note["updated_at"]) == ("2026-03-01T12:00:00Z", "2026-03-01T12:00:00Z")
    assert env.db.query("SELECT at FROM note_log WHERE note_id = :id", id=note["id"]) == [{"at": "2026-03-01T12:00:00Z"}]
    final = env.step({"type": "final_answer", "content": ""})
    assert final.info.env_time == T0 + timedelta(minutes=1)


@pytest.mark.parametrize(
    ("initial_time", "expected"),
    [
        (datetime(2030, 12, 31, 23, 59, 30, tzinfo=UTC), ["2030-12-31T23:59:30Z", "2031-01-01T00:00:30Z"]),
        (datetime(2026, 6, 1, 10, 0, tzinfo=timezone(timedelta(hours=2))), ["2026-06-01T08:00:00Z", "2026-06-01T08:01:00Z"]),
        (datetime(2026, 6, 1, 10, 0), ["2026-06-01T10:00:00Z", "2026-06-01T10:01:00Z"]),
        (datetime(1999, 1, 1, tzinfo=UTC), ["1999-01-01T00:00:00Z", "1999-01-01T00:01:00Z"]),
    ],
    ids=["year-rollover", "other-offset", "naive-is-utc", "past"],
)
def test_initial_time_can_be_overridden_per_episode(make_env, initial_time, expected):
    env = make_env()
    observation = env.reset(episode_config=EpisodeConfig(initial_time=initial_time))
    assert observation.data["environment"]["current_time"] == expected[0]
    assert f"Current time: {expected[0]}" in observation.text
    assert [data_of(call(env, "uses_rng_and_ids"))["now"] for _ in range(2)] == expected
    env.reset()
    assert env.describe()["current_time"] == "2026-03-01T12:00:00Z", "the override lasts for one episode only"


def test_time_advance_comes_from_the_manifest(tmp_path):
    def doctor(manifest):
        manifest["environment"]["time_advance_per_step_seconds"] = 0

    manager = manager_for(copy_gym(FAULTY_DIR, tmp_path / "gym", edit_manifest=doctor), tmp_path)
    env = manager.create("faulty")
    env.reset()
    assert [data_of(call(env, "uses_rng_and_ids"))["now"] for _ in range(3)] == ["2026-03-01T12:00:00Z"] * 3
    assert env.status.time_advance_per_step_seconds == 0
    env.close()


# --------------------------------------------------------------------------- acting principal
def test_default_principal_comes_from_the_manifest(env):
    principal = env.principal
    assert isinstance(principal, Principal)
    assert (principal.user_ref, principal.table, principal.user_id, principal.role) == ("users:user_1", "users", "user_1", "editor")
    assert principal.permissions == frozenset({"notes:read", "notes:write", "notes:delete"})
    assert principal.record == {"id": "user_1", "name": "Ada Editor", "email": "ada@notes.example", "role": "editor"}
    assert principal_summary(principal) == {"user_id": "user_1", "user_ref": "users:user_1", "role": "editor", "name": "Ada Editor", "email": "ada@notes.example"}


def test_override_takes_the_role_from_the_user_row(make_env):
    env = make_env()
    observation = env.reset(episode_config=as_principal("users:user_2"))
    assert (env.principal.user_id, env.principal.role, env.principal.permissions) == ("user_2", "viewer", frozenset({"notes:read"}))
    assert observation.data["environment"]["principal"]["name"] == "Bob Viewer"
    assert "You are acting as Bob Viewer (user_2), role: viewer." in observation.text
    assert data_of(call(env, "get_note", note_id="N-001"))["note"]["id"] == "N-001"
    denied = error_of(call(env, "create_note", title="not allowed"))
    assert denied["code"] == "PERMISSION_DENIED"
    assert denied["details"] == {"missing_permissions": ["notes:write"], "role": "viewer"}
    assert env.diff().changes == []


def test_override_may_assign_an_explicit_role(make_env):
    env = make_env()
    env.reset(episode_config=as_principal("users:user_2", "editor"))
    assert (env.principal.role, env.principal.record["role"]) == ("editor", "viewer")
    assert data_of(call(env, "create_note", title="promoted"))["note"]["owner_id"] == "user_2"
    demoted = make_env()
    demoted.reset(episode_config=as_principal("users:user_1", "viewer"))
    assert error_of(call(demoted, "create_note", title="x"))["code"] == "PERMISSION_DENIED"


def test_writes_are_attributed_to_the_acting_principal(make_env):
    env = make_env()
    env.reset(episode_config=as_principal("users:user_3"))
    note = data_of(call(env, "create_note", title="Cleo's note"))["note"]
    assert note["owner_id"] == "user_3"
    assert env.db.query("SELECT actor_id FROM note_log WHERE note_id = :id", id=note["id"]) == [{"actor_id": "user_3"}]


@pytest.mark.parametrize(
    ("override", "message"),
    [
        (ActingPrincipal(user_ref="users:ghost"), "acting principal 'users:ghost' was not found in the initial state"),
        (ActingPrincipal(user_ref="users:USER_1"), "acting principal 'users:USER_1' was not found in the initial state"),
        (ActingPrincipal(user_ref="people:user_1"), "acting principal table 'people' does not exist"),
        (ActingPrincipal(user_ref="_rlgym_missing:1"), "acting principal table '_rlgym_missing' does not exist"),
        (ActingPrincipal(user_ref="users:user_2", role="admin"), "role 'admin' of principal 'users:user_2' is not defined in environment.roles"),
        (ActingPrincipal(user_ref="users:user_1", role="Editor"), "role 'Editor' of principal 'users:user_1' is not defined in environment.roles"),
    ],
    ids=["unknown-user", "case-sensitive-id", "unknown-table", "internal-table", "unknown-role", "case-sensitive-role"],
)
def test_bad_principal_is_a_configuration_error(make_env, override, message):
    env = make_env()
    with pytest.raises(EpisodeConfigError) as caught:
        env.reset(episode_config=EpisodeConfig(acting_principal_override=override))
    assert str(caught.value) == message
    assert isinstance(caught.value, ValueError)


def test_principal_reference_is_bound_never_interpolated(make_env):
    env = make_env()
    with pytest.raises(EpisodeConfigError, match="was not found in the initial state"):
        env.reset(episode_config=as_principal("users:x' OR '1'='1"))
    env.reset()
    assert env.db.scalar("SELECT COUNT(*) FROM users") == 4


def test_failed_reset_leaves_no_episode_behind(make_env):
    """Regression: after a failed reset the object kept the *previous* episode's status and executor and
    happily stepped on the freshly copied database."""
    env = make_env()
    env.reset(seed=4)
    call(env, "create_note", title="from the first episode")
    with pytest.raises(EpisodeConfigError):
        env.reset(episode_config=as_principal("users:ghost"))
    assert env.is_active is False
    for operation in (lambda: call(env, "list_notes"), lambda: env.status, lambda: env.principal, env.describe, lambda: env.truncate("x")):
        with pytest.raises(EpisodeStateError) as caught:
            operation()
        assert caught.value.code == "NOT_RESET"
    env.close()
    env.reset(seed=5)
    assert env.is_active and env.status.seed == 5 and env.trajectory() == []
    assert data_of(call(env, "create_note", title="fresh"))["note"]["id"] == "N-021"


def test_failed_first_reset_leaves_no_episode_behind(make_env):
    env = make_env()
    with pytest.raises(EpisodeConfigError):
        env.reset(episode_config=as_principal("users:user_1", "admin"))
    assert env.is_active is False
    with pytest.raises(EpisodeStateError) as caught:
        call(env, "list_notes")
    assert caught.value.code == "NOT_RESET"


def test_resolve_principal_with_a_gym_without_roles_grants_everything(env, faulty_package):
    data = faulty_package.manifest.model_dump(mode="json", by_alias=True)
    data["environment"]["roles"] = {}
    manifest = GymManifest.model_validate(data)
    principal = resolve_principal(env.db, manifest)
    assert principal.permissions == frozenset({"*"}) and principal.has("anything:at:all")
    assert resolve_principal(env.db, manifest, ActingPrincipal(user_ref="users:user_4")).role == "viewer"


def test_resolve_principal_role_precedence(env, faulty_package):
    manifest = faulty_package.manifest
    assert resolve_principal(env.db, manifest).role == "editor"
    assert resolve_principal(env.db, manifest, ActingPrincipal(user_ref="users:user_4")).role == "viewer"
    assert resolve_principal(env.db, manifest, ActingPrincipal(user_ref="users:user_4", role="editor")).role == "editor"
    env.db.execute("UPDATE users SET role = 'editor' WHERE id = 'user_4'")
    assert resolve_principal(env.db, manifest, ActingPrincipal(user_ref="users:user_4")).role == "editor"


def test_principal_summary_prefers_readable_fields():
    def summary(**record):
        return principal_summary(Principal(user_ref="users:u", table="users", user_id="u", role="r", permissions=frozenset(), record=record))

    assert summary() == {"user_id": "u", "user_ref": "users:u", "role": "r"}
    assert summary(full_name="Full Name", email="", team="Support") == {"user_id": "u", "user_ref": "users:u", "role": "r", "full_name": "Full Name", "team": "Support", "name": "Full Name"}
    assert summary(display_name="Display", title="Lead")["name"] == "Display"
    assert summary(name="Plain", full_name="Full")["name"] == "Plain"
    assert "password_hash" not in summary(name="N", password_hash="secret")


def test_principal_table_with_a_differently_named_key(tmp_path):
    gym = copy_gym(FAULTY_DIR, tmp_path / "gym")
    schema = gym / "database" / "schema.sql"
    schema.write_text(schema.read_text(encoding="utf-8") + "\nCREATE TABLE agents (agent_code TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT);\n", encoding="utf-8")
    seed = gym / "seed" / "seed.sql"
    seed.write_text(
        seed.read_text(encoding="utf-8") + "\nINSERT INTO agents VALUES ('A7', 'Agent Seven', NULL), ('B8', 'Agent Eight', NULL), ('C9', 'Agent Nine', 'viewer');\n",
        encoding="utf-8",
    )
    manifest = read_json(gym / "gym.json")
    manifest["environment"]["acting_principal"] = {"user_ref": "agents:A7", "role": "editor"}
    write_json(gym / "gym.json", manifest)
    manager = manager_for(gym, tmp_path)
    env = manager.create("faulty")
    env.reset()
    assert (env.principal.user_id, env.principal.role, env.principal.record["name"]) == ("A7", "editor", "Agent Seven")
    env.reset(episode_config=as_principal("agents:A7"))
    assert env.principal.role == "editor", "naming the default principal keeps the manifest's role"
    env.reset(episode_config=as_principal("agents:C9"))
    assert (env.principal.user_id, env.principal.role) == ("C9", "viewer")
    with pytest.raises(EpisodeConfigError) as caught:
        env.reset(episode_config=as_principal("agents:B8"))
    assert str(caught.value) == "role None of principal 'agents:B8' is not defined in environment.roles"
    env.close()


# --------------------------------------------------------------------------- deterministic ids
def test_ids_continue_the_seeded_sequence(env):
    ids = [data_of(call(env, "create_note", title=f"note {index}"))["note"]["id"] for index in range(3)]
    assert ids == ["N-021", "N-022", "N-023"]


def test_failed_steps_do_not_consume_ids(env):
    assert error_of(call(env, "partial_write_then_fail"))["details"] == {"written_id": "N-021"}
    assert error_of(call(env, "crash", write_first=True))["code"] == "INTERNAL_ERROR"
    assert data_of(call(env, "create_note", title="first real one"))["note"]["id"] == "N-021"
    assert env.db.scalar("SELECT COUNT(*) FROM notes") == 21


def test_deleting_the_newest_row_does_not_recycle_its_id(env):
    note_id = data_of(call(env, "create_note", title="short lived"))["note"]["id"]
    call(env, "update_note", note_id=note_id, status="active")
    call(env, "update_note", note_id=note_id, status="archived")
    assert data_of(call(env, "delete_note", note_id=note_id))["deleted_id"] == "N-021"
    assert data_of(call(env, "create_note", title="next"))["note"]["id"] == "N-022"


def test_named_sequences_are_independent(env):
    first = data_of(call(env, "uses_rng_and_ids"))
    second = data_of(call(env, "uses_rng_and_ids"))
    assert (first["next_id"], first["next_int"]) == ("S-0001", 100)
    assert (second["next_id"], second["next_int"]) == ("S-0002", 101)
    assert data_of(call(env, "create_note", title="x"))["note"]["id"] == "N-021"


# --------------------------------------------------------------------------- init hook & required tables
HOOK = '''
def on_reset(ctx):
    ctx.db.insert("note_log", {"note_id": "N-001", "actor_id": ctx.principal.user_id, "action": f"reset-seed-{ctx.seed}", "at": ctx.now_iso()})
    return {"greeting": f"hello {ctx.principal.user_id}", "seed": ctx.seed}
'''


def gym_with_hook(tmp_path, code: str):
    gym = copy_gym(FAULTY_DIR, tmp_path / "gym")
    (gym / "environment" / "init.py").write_text(code, encoding="utf-8")
    manifest = read_json(gym / "gym.json")
    manifest["environment"]["init_script"] = "environment/init.py"
    write_json(gym / "gym.json", manifest)
    return manager_for(gym, tmp_path)


def test_init_hook_runs_on_every_reset_and_is_part_of_the_initial_state(tmp_path):
    manager = gym_with_hook(tmp_path, HOOK)
    env = manager.create("faulty")
    observation = env.reset(seed=3)
    assert observation.data["environment"]["extra"] == {"greeting": "hello user_1", "seed": 3}
    assert env.db.query("SELECT action, at FROM note_log WHERE action LIKE 'reset-%'") == [{"action": "reset-seed-3", "at": "2026-03-01T12:00:00Z"}]
    assert env.diff().changes == [], "what the hook writes belongs to the initial snapshot"
    first_initial = env.status.initial_snapshot_hash
    env.reset(seed=4)
    assert env.db.query("SELECT action FROM note_log WHERE action LIKE 'reset-%'") == [{"action": "reset-seed-4"}]
    assert env.status.initial_snapshot_hash != first_initial
    plain = EnvManager(tmp_path / "plain", manager.registry)  # same gym, other data dir
    other = plain.create("faulty")
    other.reset(seed=3)
    assert other.status.initial_snapshot_hash == first_initial, "same seed → same initial state"
    env.close()
    other.close()


def test_failing_init_hook_is_a_configuration_error(tmp_path):
    manager = gym_with_hook(tmp_path, "def on_reset(ctx):\n    ctx.db.insert('note_log', {'note_id': 'N-001', 'actor_id': 'user_1', 'action': 'half', 'at': 't'})\n    raise RuntimeError('hook exploded')\n")
    env = manager.create("faulty")
    with pytest.raises(EpisodeConfigError) as caught:
        env.reset()
    assert str(caught.value) == "environment init script failed: RuntimeError: hook exploded"
    assert env.is_active is False
    with pytest.raises(EpisodeStateError) as state:
        call(env, "list_notes")
    assert state.value.code == "NOT_RESET"
    with sqlite_session(env.db_path, read_only=True) as db:
        assert db.scalar("SELECT COUNT(*) FROM note_log WHERE action = 'half'") == 0, "the hook's partial write is rolled back"
    env.close()


def test_init_script_without_a_hook_is_ignored(tmp_path):
    manager = gym_with_hook(tmp_path, "VALUE = 1\n")
    env = manager.create("faulty")
    assert "extra" not in env.reset().data["environment"]
    env.close()


def test_initial_state_must_contain_the_required_tables(fresh_manager, faulty_package, tmp_path):
    import sqlite3

    stripped = tmp_path / "stripped.sqlite"
    stripped.write_bytes(fresh_manager.template_path(faulty_package).read_bytes())
    raw = sqlite3.connect(stripped)
    raw.execute("DROP TABLE note_log")
    raw.commit()
    raw.close()
    fresh_manager.external_resolver = lambda package, ref: stripped
    env = fresh_manager.create("faulty")
    with pytest.raises(EpisodeConfigError) as caught:
        env.reset(initial_state=InitialStateRef(type="uploaded_database", database_id="db_1"))
    assert str(caught.value) == "initial state is missing required tables: note_log"
    assert env.is_active is False
