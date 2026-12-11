"""``EnvManager``: instances on disk, instance-id validation, templates and initial-state resolution."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from envruntime_support import FAULTY_DIR, call, current_hash
from rlgym_core import InitialStateRef
from rlgym_envruntime import (
    Environment,
    EnvManager,
    EpisodeConfigError,
    EpisodeStateError,
    GymNotFound,
    GymPackage,
    GymRegistry,
    InstanceInfo,
    InstanceNotFound,
    UntrustedPackageError,
    sqlite_session,
    state_hash,
)

INVALID_IDS = [
    ".",
    "..",
    "../escape",
    "..\\escape",
    "a/b",
    "a\\b",
    "/absolute",
    "C:\\absolute",
    "C:",
    "a b",
    " a",
    "-leading-dash",
    "_leading_underscore",
    ".hidden",
    "a.b",
    "a:b",
    "a*",
    "a?",
    "ä",
    "a\x00b",
    "a\n",
    "\na",
    "a\r",
    "a\tb",
    "x" * 65,
    "envs/../../outside",
    "%2e%2e",
]
VALID_IDS = ["a", "Z", "0", "env_0123456789abcdef0123", "x-y_z", "A1-b2_C3", "x" * 64]


def files_under(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*"))


# --------------------------------------------------------------------------- layout
def test_manager_creates_its_data_directories(faulty_registry, tmp_path):
    manager = EnvManager(str(tmp_path / "deep" / "data"), faulty_registry)
    assert manager.data_dir == tmp_path / "deep" / "data"
    assert (manager.envs_dir, manager.templates_dir, manager.store.root) == (
        manager.data_dir / "envs",
        manager.data_dir / "templates",
        manager.data_dir / "snapshots",
    )
    assert all(directory.is_dir() for directory in (manager.envs_dir, manager.templates_dir, manager.store.root))
    assert manager.list_instances() == []
    EnvManager(manager.data_dir, faulty_registry)  # opening an existing data dir is fine


# --------------------------------------------------------------------------- create
def test_create_returns_a_fresh_instance_that_is_not_reset_yet(fresh_manager):
    env = fresh_manager.create("faulty")
    assert isinstance(env, Environment)
    assert re.fullmatch(r"env_[0-9a-f]{20}", env.instance_id)
    assert env.package.ref == "faulty@0.1.0" and env.store is fresh_manager.store
    assert env.db_path == fresh_manager.envs_dir / env.instance_id / "state.sqlite"
    assert files_under(fresh_manager.envs_dir) == [env.instance_id, f"{env.instance_id}/instance.json"]
    assert env.is_active is False
    with pytest.raises(EpisodeStateError) as caught:
        _ = env.status
    assert caught.value.code == "NOT_RESET"
    assert files_under(fresh_manager.templates_dir) == [], "nothing is built before the first reset"


def test_instance_file_records_what_was_created(fresh_manager, faulty_package):
    env = fresh_manager.create("faulty", instance_id="my-instance", kind="playground", label="Demo instance")
    stored = json.loads((fresh_manager.envs_dir / "my-instance" / "instance.json").read_text(encoding="utf-8"))
    assert stored == {
        "instance_id": "my-instance",
        "gym_id": "faulty",
        "gym_version": "0.1.0",
        "package_hash": faulty_package.package_hash,
        "kind": "playground",
        "created_at": stored["created_at"],
        "label": "Demo instance",
    }
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z", stored["created_at"])
    info = fresh_manager.info(env.instance_id)
    assert info == InstanceInfo(**stored) and info.kind == "playground"


def test_defaults_of_a_created_instance(fresh_manager):
    info = fresh_manager.info(fresh_manager.create("faulty").instance_id)
    assert (info.kind, info.label, info.gym_id, info.gym_version) == ("adhoc", None, "faulty", "0.1.0")


def test_generated_instance_ids_are_unique(fresh_manager):
    ids = {fresh_manager.create("faulty").instance_id for _ in range(25)}
    assert len(ids) == 25


def test_an_empty_instance_id_means_generate_one(fresh_manager):
    env = fresh_manager.create("faulty", instance_id="")
    assert re.fullmatch(r"env_[0-9a-f]{20}", env.instance_id)


def test_create_with_an_explicit_version(fresh_manager):
    assert fresh_manager.create("faulty", "0.1.0").package.version == "0.1.0"
    with pytest.raises(GymNotFound, match=r"gym faulty@7\.0\.0 is not registered"):
        fresh_manager.create("faulty", "7.0.0")
    with pytest.raises(GymNotFound, match="gym ghost@latest is not registered"):
        fresh_manager.create("ghost")
    assert len(fresh_manager.list_instances()) == 1, "failed creations leave nothing behind"


def test_instance_ids_cannot_be_reused(fresh_manager):
    first = fresh_manager.create("faulty", instance_id="taken")
    first.reset()
    call(first, "create_note", title="precious")
    before = current_hash(first)
    first.release()
    with pytest.raises(FileExistsError):
        fresh_manager.create("faulty", instance_id="taken")
    reopened = fresh_manager.open("taken")
    assert current_hash(reopened) == before, "the existing instance is untouched"
    reopened.release()


# --------------------------------------------------------------------------- instance id validation
@pytest.mark.parametrize("instance_id", VALID_IDS, ids=range(len(VALID_IDS)))
def test_valid_instance_ids_are_accepted(fresh_manager, instance_id):
    assert fresh_manager.instance_dir(instance_id) == fresh_manager.envs_dir / instance_id
    env = fresh_manager.create("faulty", instance_id=instance_id)
    assert env.instance_id == instance_id and fresh_manager.exists(instance_id)
    assert fresh_manager.delete(instance_id) is True


@pytest.mark.parametrize("instance_id", INVALID_IDS, ids=range(len(INVALID_IDS)))
def test_invalid_instance_ids_are_rejected_everywhere(fresh_manager, instance_id, tmp_path):
    outside_before = files_under(tmp_path)
    for operation in (fresh_manager.instance_dir, fresh_manager.db_path, fresh_manager.info, fresh_manager.open, fresh_manager.delete):
        with pytest.raises(InstanceNotFound):
            operation(instance_id)
    assert fresh_manager.exists(instance_id) is False
    with pytest.raises(InstanceNotFound):
        fresh_manager.create("faulty", instance_id=instance_id)
    assert files_under(tmp_path) == outside_before, "nothing may be created for a rejected id"


def test_traversal_ids_cannot_reach_other_directories(fresh_manager, tmp_path):
    victim = tmp_path / "victim"
    victim.mkdir()
    (victim / "instance.json").write_text("{}", encoding="utf-8")
    (victim / "keep.txt").write_text("keep", encoding="utf-8")
    for attempt in ("../../victim", "..\\..\\victim", str(victim), victim.as_posix()):
        assert fresh_manager.exists(attempt) is False
        with pytest.raises(InstanceNotFound):
            fresh_manager.delete(attempt)
        with pytest.raises(InstanceNotFound):
            fresh_manager.open(attempt)
    assert files_under(victim) == ["instance.json", "keep.txt"]


def test_instance_not_found_is_a_readable_key_error(fresh_manager):
    with pytest.raises(InstanceNotFound) as caught:
        fresh_manager.info("missing")
    assert isinstance(caught.value, KeyError)
    assert str(caught.value) == "environment instance 'missing' not found"
    with pytest.raises(InstanceNotFound):
        fresh_manager.open("missing")
    assert fresh_manager.exists("missing") is False and fresh_manager.delete("missing") is False


# --------------------------------------------------------------------------- open / delete / list
def test_open_before_the_first_reset_gives_an_unreset_environment(fresh_manager):
    created = fresh_manager.create("faulty", instance_id="early")
    opened = fresh_manager.open("early")
    assert opened is not created and opened.instance_id == "early" and opened.is_active is False
    with pytest.raises(EpisodeStateError) as caught:
        call(opened, "list_notes")
    assert caught.value.code == "NOT_RESET"
    opened.reset()
    assert call(opened, "get_note", note_id="N-001").observation.data["ok"] is True
    opened.release()


def test_open_attaches_to_the_persisted_episode(fresh_manager):
    env = fresh_manager.create("faulty", instance_id="running")
    env.reset(seed=5)
    call(env, "create_note", title="one")
    env.release()
    opened = fresh_manager.open("running")
    assert opened.is_active is True
    assert (opened.status.seed, opened.status.step_index, opened.status.tool_calls) == (5, 1, 1)
    opened.release()


def test_open_fails_when_the_gym_is_no_longer_registered(fresh_manager, faulty_registry, tmp_path):
    fresh_manager.create("faulty", instance_id="orphan")
    other = EnvManager(fresh_manager.data_dir, GymRegistry(None, None))
    with pytest.raises(GymNotFound):
        other.open("orphan")
    assert other.info("orphan").gym_id == "faulty" and other.exists("orphan")
    assert other.delete("orphan") is True


def test_delete_removes_the_instance_directory(fresh_manager):
    env = fresh_manager.create("faulty", instance_id="doomed")
    env.reset()
    call(env, "create_note", title="x")
    env.close()
    assert fresh_manager.delete("doomed") is True
    assert not (fresh_manager.envs_dir / "doomed").exists()
    assert fresh_manager.exists("doomed") is False and fresh_manager.delete("doomed") is False
    with pytest.raises(InstanceNotFound):
        fresh_manager.info("doomed")
    assert fresh_manager.list_instances() == []


def test_deleting_an_instance_keeps_its_snapshots_and_other_instances(fresh_manager):
    keep = fresh_manager.create("faulty", instance_id="keep")
    keep.reset()
    doomed = fresh_manager.create("faulty", instance_id="doomed")
    doomed.reset()
    call(doomed, "create_note", title="x")
    final = doomed.step({"type": "final_answer", "content": "done"})
    assert final.terminated
    final_hash = doomed.status.final_snapshot_hash
    doomed.close()
    fresh_manager.delete("doomed")
    assert fresh_manager.store.exists(final_hash)
    assert [info.instance_id for info in fresh_manager.list_instances()] == ["keep"]
    assert call(keep, "get_note", note_id="N-001").observation.data["ok"] is True
    keep.close()


def test_list_instances_is_sorted_and_skips_unreadable_entries(fresh_manager):
    for instance_id in ("charlie", "alpha", "bravo"):
        fresh_manager.create("faulty", instance_id=instance_id, kind="adhoc", label=instance_id.upper())
    (fresh_manager.envs_dir / "broken-json").mkdir()
    (fresh_manager.envs_dir / "broken-json" / "instance.json").write_text("{ nope", encoding="utf-8")
    (fresh_manager.envs_dir / "wrong-fields").mkdir()
    (fresh_manager.envs_dir / "wrong-fields" / "instance.json").write_text('{"instance_id": "wrong-fields", "surprise": 1}', encoding="utf-8")
    (fresh_manager.envs_dir / "no-file").mkdir()
    (fresh_manager.envs_dir / "stray.txt").write_text("x", encoding="utf-8")
    listed = fresh_manager.list_instances()
    assert [info.instance_id for info in listed] == ["alpha", "bravo", "charlie"]
    assert [info.label for info in listed] == ["ALPHA", "BRAVO", "CHARLIE"]
    assert fresh_manager.exists("no-file") is False
    assert fresh_manager.delete("no-file") is True, "a directory without instance.json can still be cleaned up"


def test_two_managers_over_one_data_directory_share_instances(fresh_manager, faulty_registry):
    second = EnvManager(fresh_manager.data_dir, faulty_registry)
    env = fresh_manager.create("faulty", instance_id="shared")
    env.reset(seed=3)
    env.release()
    assert second.exists("shared") and [info.instance_id for info in second.list_instances()] == ["shared"]
    assert second.info("shared") == fresh_manager.info("shared")
    attached = second.open("shared")
    assert attached.status.seed == 3
    attached.release()
    assert second.delete("shared") is True and fresh_manager.exists("shared") is False


# --------------------------------------------------------------------------- untrusted packages
@pytest.fixture()
def untrusted_registry() -> GymRegistry:
    registry = GymRegistry(None, None)
    registry.add(GymPackage.load(FAULTY_DIR))
    return registry


def test_untrusted_gyms_never_run_in_process(untrusted_registry, tmp_path):
    manager = EnvManager(tmp_path / "data", untrusted_registry)
    with pytest.raises(UntrustedPackageError, match="untrusted and no sandbox is configured; refusing to run it in-process"):
        manager.create("faulty", instance_id="nope")
    assert files_under(manager.templates_dir) == [], "no template may be built from untrusted code"


def test_untrusted_gyms_are_handed_to_the_sandbox_factory(untrusted_registry, tmp_path):
    calls = []

    class SandboxedEnv:
        def __init__(self, instance_id):
            self.instance_id = instance_id
            self.evaluator = "unset"
            self.attached = False

        def set_evaluator(self, evaluator):
            self.evaluator = evaluator

        def attach(self):
            self.attached = True
            return self

    def factory(manager, package, instance_id):
        calls.append((manager, package.ref, package.trusted, instance_id))
        return SandboxedEnv(instance_id)

    def evaluator(view):
        return None

    manager = EnvManager(tmp_path / "data", untrusted_registry, sandbox_env_factory=factory)
    env = manager.create("faulty", instance_id="boxed", evaluator=evaluator)
    assert isinstance(env, SandboxedEnv) and env.evaluator is evaluator
    assert calls == [(manager, "faulty@0.1.0", False, "boxed")]
    reopened = manager.open("boxed")
    assert isinstance(reopened, SandboxedEnv) and reopened.evaluator is None
    assert reopened.attached is False, "nothing to attach to before the first reset"
    assert len(calls) == 2


def test_template_of_an_untrusted_gym_must_come_from_the_sandbox(untrusted_registry, faulty_package, tmp_path):
    manager = EnvManager(tmp_path / "data", untrusted_registry)
    untrusted = untrusted_registry.get("faulty")
    expected = manager.templates_dir / "faulty" / f"0.1.0-{untrusted.package_hash[:16]}.sqlite"
    assert manager.template_dest(untrusted) == expected
    with pytest.raises(UntrustedPackageError, match="must be built in the sandbox before use"):
        manager.template_path(untrusted)
    with pytest.raises(UntrustedPackageError):
        manager.resolve_source(untrusted, InitialStateRef())
    assert not expected.exists()
    # Once the sandbox has delivered the file, it is used as is.
    trusted_manager = EnvManager(tmp_path / "trusted", GymRegistry(None, None))
    built = trusted_manager.template_path(faulty_package)
    expected.parent.mkdir(parents=True)
    expected.write_bytes(built.read_bytes())
    assert manager.template_path(untrusted) == expected


# --------------------------------------------------------------------------- templates
def test_template_path_builds_once_and_is_stable(fresh_manager, faulty_package):
    path = fresh_manager.template_path(faulty_package)
    assert path == fresh_manager.template_dest(faulty_package)
    assert path == fresh_manager.templates_dir / "faulty" / f"0.1.0-{faulty_package.package_hash[:16]}.sqlite"
    stamp = path.stat().st_mtime_ns
    assert fresh_manager.template_path(faulty_package) == path and path.stat().st_mtime_ns == stamp


def test_rebuild_template_restores_a_damaged_template(fresh_manager, faulty_package):
    path = fresh_manager.template_path(faulty_package)
    with sqlite_session(path, read_only=True) as db:
        pristine = state_hash(db)
    with sqlite_session(path) as db:
        db.execute("DELETE FROM note_log")
    assert fresh_manager.rebuild_template(faulty_package) == path
    with sqlite_session(path, read_only=True) as db:
        assert state_hash(db) == pristine


def test_instances_are_copies_of_the_template(fresh_manager, faulty_package):
    template = fresh_manager.template_path(faulty_package)
    before = template.read_bytes()
    env = fresh_manager.create("faulty")
    env.reset()
    call(env, "create_note", title="only in the instance")
    call(env, "update_note", note_id="N-001", title="changed")
    env.close()
    assert template.read_bytes() == before


# --------------------------------------------------------------------------- initial-state resolution
def test_gym_default_resolves_to_the_template(fresh_manager, faulty_package):
    assert fresh_manager.resolve_source(faulty_package, InitialStateRef()) == fresh_manager.template_dest(faulty_package)


def test_snapshot_reference_resolves_to_the_store(fresh_manager, faulty_package):
    env = fresh_manager.create("faulty")
    env.reset()
    call(env, "create_note", title="x")
    ref = env.state_snapshot()
    env.close()
    resolved = fresh_manager.resolve_source(faulty_package, InitialStateRef(type="snapshot", snapshot_id=ref.snapshot_hash))
    assert resolved == fresh_manager.store.path_for(ref.snapshot_hash) and resolved.is_file()


@pytest.mark.parametrize(
    "reference",
    [
        InitialStateRef(type="snapshot", snapshot_id="0" * 64),
        InitialStateRef(type="snapshot", snapshot_id="../../etc/passwd"),
        InitialStateRef(type="snapshot", snapshot_id="not-a-hash"),
        InitialStateRef(type="uploaded_database", database_id="db_1"),
        InitialStateRef(type="previous_run_final_state", run_id="run_1"),
    ],
    ids=["unknown-snapshot", "traversal", "malformed", "uploaded-database", "previous-run"],
)
def test_unresolvable_initial_state_is_a_configuration_error(fresh_manager, faulty_package, reference):
    with pytest.raises(EpisodeConfigError, match="cannot resolve initial state") as caught:
        fresh_manager.resolve_source(faulty_package, reference)
    assert reference.type in str(caught.value)
    env = fresh_manager.create("faulty")
    with pytest.raises(EpisodeConfigError, match="cannot resolve initial state"):
        env.reset(initial_state=reference)
    assert not env.db_path.exists() and env.is_active is False


def test_external_resolver_handles_platform_references(faulty_registry, faulty_package, tmp_path):
    asked = []
    special = tmp_path / "uploaded.sqlite"

    def resolver(package, reference):
        asked.append((package.ref, reference.type, reference.database_id or reference.run_id or reference.snapshot_id))
        return special if reference.type == "uploaded_database" else None

    manager = EnvManager(tmp_path / "data", faulty_registry, external_resolver=resolver)
    special.write_bytes(manager.template_path(faulty_package).read_bytes())
    assert manager.resolve_source(faulty_package, InitialStateRef(type="uploaded_database", database_id="db_7")) == special
    assert manager.resolve_source(faulty_package, InitialStateRef()) == manager.template_dest(faulty_package)
    with pytest.raises(EpisodeConfigError):
        manager.resolve_source(faulty_package, InitialStateRef(type="previous_run_final_state", run_id="run_9"))
    assert asked == [("faulty@0.1.0", "uploaded_database", "db_7"), ("faulty@0.1.0", "previous_run_final_state", "run_9")]
    env = manager.create("faulty")
    env.reset(initial_state=InitialStateRef(type="uploaded_database", database_id="db_7"))
    assert env.db.scalar("SELECT COUNT(*) FROM notes") == 20
    env.close()


def test_external_resolver_is_asked_before_the_snapshot_store(faulty_registry, faulty_package, tmp_path):
    manager = EnvManager(tmp_path / "data", faulty_registry)
    env = manager.create("faulty")
    env.reset()
    snapshot = env.status.initial_snapshot_hash
    env.close()
    override = tmp_path / "override.sqlite"
    override.write_bytes(manager.store.path_for(snapshot).read_bytes())
    reference = InitialStateRef(type="snapshot", snapshot_id=snapshot)
    assert manager.resolve_source(faulty_package, reference) == manager.store.path_for(snapshot)
    manager.external_resolver = lambda package, ref: override
    assert manager.resolve_source(faulty_package, reference) == override
    manager.external_resolver = lambda package, ref: None
    assert manager.resolve_source(faulty_package, reference) == manager.store.path_for(snapshot)
