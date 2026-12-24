"""``python -m rlgym_core.schema_export``: one valid JSON Schema per contract, checked against real data."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from core_samples import (
    FAULTY_DIR,
    HELPDESK_DIR,
    REAL_GYM_DIRS,
    REPO_ROOT,
    SAMPLES,
    VERIFIERS_BY_TYPE,
    oracle_task_files,
    read_json,
)
from jsonschema import Draft202012Validator
from pydantic import BaseModel, TypeAdapter
from rlgym_core import (
    GymManifest,
    GymSnapshotInfo,
    ModelConfigSnapshot,
    RunConfigSnapshot,
    RunRecord,
    TaskDefinition,
    ToolCallAction,
    ToolsFile,
    TrainingExportRecord,
    content_hash,
    schema_export,
)
from rlgym_core.schema_export import (
    CONTRACTS,
    DOCUMENTS,
    SCHEMA_NAMES,
    export_json_schemas,
    json_schema_for,
    main,
)

EXPECTED_CONTRACTS = {
    "action",
    "episode_config",
    "evaluation_report",
    "gym_manifest",
    "gym_validation_report",
    "gym_view",
    "observation",
    "run_config_snapshot",
    "run_outcome",
    "run_record",
    "schema_info",
    "snapshot_ref",
    "state_diff",
    "step_result",
    "task",
    "tool_definition",
    "tool_result",
    "tools_file",
    "training_export_record",
    "trajectory_step",
    "validation_report",
    "verifier",
    "verifier_result",
    "sft_turn",
    "sft_settings",
}

#: Which test below proves each contract against a *real* instance (files of a gym, or a real episode).
REAL_INSTANCE_SOURCE = {
    "gym_manifest": "files",
    "gym_view": "files",
    "tool_definition": "files",
    "tools_file": "files",
    "verifier": "files",
    "task": "files",
    "action": "episode",
    "observation": "episode",
    "step_result": "episode",
    "tool_result": "episode",
    "snapshot_ref": "episode",
    "episode_config": "episode",
    "state_diff": "episode",
    "schema_info": "episode",
    "evaluation_report": "episode",
    "verifier_result": "episode",
    "trajectory_step": "episode",
    "run_outcome": "episode",
    "run_config_snapshot": "episode",
    "run_record": "episode",
    "training_export_record": "episode",
    "validation_report": "episode",
    "gym_validation_report": "gym_validation",
    # Written through the platform: tests/integration/test_sft_authoring.py validates what a trajectory stores.
    "sft_turn": "sft_trajectory",
    "sft_settings": "sft_trajectory",
}


def _errors(name: str, instance: Any) -> list[str]:
    validator = Draft202012Validator(json_schema_for(name))
    found = sorted(validator.iter_errors(instance), key=lambda e: [str(p) for p in e.absolute_path])
    return [f"{name} at /{'/'.join(str(p) for p in e.absolute_path)}: {e.message[:200]}" for e in found[:5]]


def _dump(model: BaseModel) -> Any:
    return model.model_dump(mode="json", by_alias=True)


# --------------------------------------------------------------------------- the contract table
def test_contract_table_lists_every_published_contract():
    assert set(CONTRACTS) == EXPECTED_CONTRACTS
    assert len(CONTRACTS) == 25


def test_hand_written_schemas_are_exported_beside_the_contracts():
    assert set(DOCUMENTS) == {"sft_export_openai", "sft_export_sharegpt"}
    assert SCHEMA_NAMES == [*CONTRACTS, *DOCUMENTS]
    for name in DOCUMENTS:
        schema = json_schema_for(name)
        Draft202012Validator.check_schema(schema)
        assert schema["title"] == name and json_schema_for(name) == schema
        assert [ref for ref in _refs(schema) if not ref.startswith("#/")] == []


def test_every_contract_has_a_real_instance_test():
    assert set(REAL_INSTANCE_SOURCE) == set(CONTRACTS)


@pytest.mark.parametrize("name", sorted(EXPECTED_CONTRACTS))
def test_schema_is_a_valid_draft_2020_12_schema(name):
    schema = json_schema_for(name)
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert isinstance(schema["title"], str) and schema["title"]
    # Self-contained: every reference points into the document itself.
    refs = [ref for ref in _refs(schema) if not ref.startswith("#/")]
    assert refs == []


def _refs(node: Any) -> list[str]:
    if isinstance(node, dict):
        own = [node["$ref"]] if isinstance(node.get("$ref"), str) else []
        return own + [ref for value in node.values() for ref in _refs(value)]
    if isinstance(node, list):
        return [ref for item in node for ref in _refs(item)]
    return []


@pytest.mark.parametrize("name", sorted(EXPECTED_CONTRACTS))
def test_schema_generation_is_deterministic(name):
    assert json_schema_for(name) == json_schema_for(name)
    assert json.dumps(json_schema_for(name), sort_keys=True) == json.dumps(json_schema_for(name), sort_keys=True)


def test_unknown_contract_name_is_a_key_error():
    with pytest.raises(KeyError):
        json_schema_for("no_such_contract")


# --------------------------------------------------------------------------- writing the files
def test_export_writes_one_file_per_contract(tmp_path):
    written = export_json_schemas(tmp_path / "out")
    assert [path.name for path in written] == [f"{name}.schema.json" for name in SCHEMA_NAMES]
    assert sorted(path.name for path in (tmp_path / "out").iterdir()) == sorted(f"{name}.schema.json" for name in SCHEMA_NAMES)
    for name, path in zip(SCHEMA_NAMES, written, strict=True):
        text = path.read_text(encoding="utf-8")
        assert text.endswith("}\n") and not text.endswith("\n\n")
        loaded = json.loads(text)
        assert loaded == json_schema_for(name)
        # Stable formatting: two-space indent and sorted keys, so re-exports produce no diff noise.
        assert text == json.dumps(loaded, indent=2, sort_keys=True) + "\n"
        Draft202012Validator.check_schema(loaded)


def test_export_creates_missing_directories_and_accepts_str_paths(tmp_path):
    target = tmp_path / "a" / "b" / "c"
    written = export_json_schemas(str(target))
    assert target.is_dir() and len(written) == len(SCHEMA_NAMES)
    assert all(isinstance(path, Path) and path.parent == target for path in written)


def test_export_is_byte_for_byte_repeatable_and_overwrites(tmp_path):
    first = {path.name: path.read_bytes() for path in export_json_schemas(tmp_path / "one")}
    stale = tmp_path / "one" / "task.schema.json"
    stale.write_text("stale", encoding="utf-8")
    again = {path.name: path.read_bytes() for path in export_json_schemas(tmp_path / "one")}
    other = {path.name: path.read_bytes() for path in export_json_schemas(tmp_path / "two")}
    assert first == again == other
    # Line endings are the platform's own (``write_text``): compare content, not bytes, across systems.
    assert all(body.replace(b"\r\n", b"\n").endswith(b"}\n") for body in first.values())


def test_main_writes_to_the_given_directory_and_prints_each_path(tmp_path, capsys):
    assert main([str(tmp_path / "schemas_out")]) == 0
    printed = capsys.readouterr().out.splitlines()
    assert len(printed) == len(SCHEMA_NAMES)
    assert [Path(line).name for line in printed] == [f"{name}.schema.json" for name in SCHEMA_NAMES]
    assert all(Path(line).is_file() for line in printed)


def test_main_defaults_to_a_schemas_directory_in_the_working_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main([]) == 0
    capsys.readouterr()
    assert sorted(path.name for path in (tmp_path / "schemas").iterdir()) == sorted(f"{name}.schema.json" for name in SCHEMA_NAMES)


def test_main_reads_sys_argv_when_called_without_arguments(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["schema_export", str(tmp_path / "from_argv")])
    assert main() == 0
    capsys.readouterr()
    assert (tmp_path / "from_argv" / "task.schema.json").is_file()


def test_module_runs_as_a_script(tmp_path):
    """The documented command line: ``python -m rlgym_core.schema_export <dir>``."""
    out = tmp_path / "cli"
    done = subprocess.run(  # noqa: S603 - fixed argv, our own interpreter
        [sys.executable, "-m", "rlgym_core.schema_export", str(out)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=tmp_path,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stderr.strip() == ""
    assert len(done.stdout.splitlines()) == len(SCHEMA_NAMES)
    files = sorted(out.iterdir())
    assert [path.name for path in files] == sorted(f"{name}.schema.json" for name in SCHEMA_NAMES)
    for path in files:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        assert schema == json_schema_for(path.name.removesuffix(".schema.json"))


# --------------------------------------------------------------------------- schemas accept valid instances
def _sample_instances(name: str) -> list[Any]:
    contract = CONTRACTS[name]
    if isinstance(contract, type) and issubclass(contract, BaseModel):
        return [_dump(contract.model_validate(SAMPLES[contract]))]
    adapter = TypeAdapter(contract)
    if name == "verifier":
        payloads = list(VERIFIERS_BY_TYPE.values())
    else:
        assert name == "action"
        payloads = [{"type": "final_answer", "content": "done"}, {"type": "tool_call", "tool_name": "get_note", "arguments": {"note_id": "N-001"}}]
    return [adapter.dump_python(adapter.validate_python(payload), mode="json", by_alias=True) for payload in payloads]


@pytest.mark.parametrize("name", sorted(EXPECTED_CONTRACTS))
def test_schema_accepts_the_canonical_dump_of_a_fully_populated_instance(name):
    instances = _sample_instances(name)
    assert instances
    problems = [problem for instance in instances for problem in _errors(name, instance)]
    assert problems == []


@pytest.mark.parametrize("name", sorted(EXPECTED_CONTRACTS))
def test_schema_accepts_a_minimal_instance_with_defaults_filled_in(name):
    """What pydantic emits for the smallest valid payload must also satisfy the published schema."""
    contract = CONTRACTS[name]
    adapter = TypeAdapter(contract)
    for sample in _sample_instances(name):
        required = set(json_schema_for(name).get("required", []))
        minimal = {key: value for key, value in sample.items() if key in required} if required else sample
        try:
            parsed = adapter.validate_python(minimal)
        except ValueError:
            # Unions (action, verifier) have no top-level "required" list; the full sample is used instead.
            parsed = adapter.validate_python(sample)
        assert _errors(name, adapter.dump_python(parsed, mode="json", by_alias=True)) == []


@pytest.mark.parametrize(
    ("name", "instance"),
    [
        ("action", {"type": "bogus"}),
        ("action", {"type": "tool_call"}),
        ("action", {"type": "final_answer", "content": 5}),
        ("gym_manifest", {"id": "x"}),
        ("task", {"id": "t"}),
        ("tool_definition", {"name": "get_note"}),
        ("tool_result", {"data": {}}),
        ("verifier", {"id": "v", "type": "telepathy"}),
        ("verifier", {"id": "v", "type": "sql"}),
        ("verifier_result", {"id": "v"}),
        ("observation", {"kind": "tool_result"}),
        ("observation", {"kind": "surprise", "text": "x"}),
        ("snapshot_ref", {}),
        ("run_outcome", {"termination_reason": "bored"}),
        ("trajectory_step", {"type": "tool_call"}),
        ("training_export_record", {"run_id": "r"}),
        ("state_diff", {"changes": "none"}),
        ("schema_info", {"tables": [{"columns": []}]}),
        ("gym_view", {"id": "v"}),
        ("episode_config", {"limits": {"max_steps": "many"}}),
        ("step_result", {"reward": 1.0}),
        ("evaluation_report", {"success": "yes"}),
        ("validation_report", {"valid": True, "checks": [{"id": "a", "label": "b", "status": "maybe"}]}),
        ("gym_validation_report", {"valid": "sure"}),
        ("run_record", {"run_id": "r"}),
        ("run_config_snapshot", {"task": {}}),
        ("tools_file", {"tools": [{"name": "x"}]}),
    ],
)
def test_schema_rejects_invalid_instances(name, instance):
    assert _errors(name, instance), f"{name} schema accepted {instance!r}"


@pytest.mark.parametrize("name", ["gym_manifest", "task", "tool_definition", "tools_file", "verifier", "training_export_record", "episode_config"])
def test_author_facing_schemas_reject_unknown_fields(name):
    """``Contract`` models forbid extras, and the published schema says so too (typos are caught)."""
    for instance in _sample_instances(name):
        assert _errors(name, instance) == []
        assert _errors(name, {**instance, "definitely_not_a_field": 1}), f"{name} schema accepted an unknown field"


@pytest.mark.parametrize("name", ["run_outcome", "trajectory_step", "run_record", "evaluation_report", "validation_report", "observation"])
def test_record_schemas_tolerate_unknown_fields(name):
    """Runtime records stay forward compatible: readers ignore fields they do not know."""
    for instance in _sample_instances(name):
        assert _errors(name, {**instance, "added_in_a_later_version": 1}) == []


# --------------------------------------------------------------------------- real files of real gyms
@pytest.mark.parametrize("gym", sorted(REAL_GYM_DIRS))
def test_gym_manifest_file_validates(gym):
    data = read_json(REAL_GYM_DIRS[gym] / "gym.json")
    assert _errors("gym_manifest", data) == []
    # ... and so does what the platform re-serialises (aliases on: the file says "schema").
    assert _errors("gym_manifest", _dump(GymManifest.model_validate(data))) == []


def test_manifest_dump_without_aliases_is_not_schema_valid():
    """Current behaviour: the schema uses the file spelling ``schema``; a non-alias dump says ``schema_file``."""
    manifest = GymManifest.model_validate(read_json(FAULTY_DIR / "gym.json"))
    problems = _errors("gym_manifest", manifest.model_dump(mode="json"))
    assert problems and any("schema" in problem for problem in problems)


@pytest.mark.parametrize("gym", sorted(REAL_GYM_DIRS))
def test_tools_file_and_every_tool_definition_validate(gym):
    data = read_json(REAL_GYM_DIRS[gym] / "tools" / "tools.json")
    assert _errors("tools_file", data) == []
    tools = ToolsFile.model_validate(data).tools
    assert len(tools) >= 15
    problems = [problem for tool in data["tools"] for problem in _errors("tool_definition", tool)]
    assert problems == []
    assert [problem for tool in tools for problem in _errors("tool_definition", _dump(tool))] == []


def test_helpdesk_views_validate():
    views = read_json(HELPDESK_DIR / "environment" / "views.json")
    assert len(views) >= 1
    assert [problem for view in views for problem in _errors("gym_view", view)] == []


@pytest.mark.parametrize("gym", sorted(REAL_GYM_DIRS))
def test_library_verifiers_validate(gym):
    library = read_json(REAL_GYM_DIRS[gym] / "verifiers" / "library.json")
    assert len(library) >= 2
    assert [problem for verifier in library for problem in _errors("verifier", verifier)] == []


@pytest.mark.parametrize("path", oracle_task_files(), ids=lambda path: f"{path.parents[2].name}/{path.stem}")
def test_oracle_task_validates_in_canonical_form(path):
    task = TaskDefinition.model_validate(read_json(path))
    assert _errors("task", _dump(task)) == []
    assert [problem for verifier in task.verifiers for problem in _errors("verifier", _dump(verifier))] == []


@pytest.mark.parametrize(
    "path",
    [p for p in oracle_task_files() if p.name != "hard_replace_release_checklist.json"],
    ids=lambda path: f"{path.parents[2].name}/{path.stem}",
)
def test_oracle_task_file_validates_as_written(path):
    assert _errors("task", read_json(path)) == []


def test_composite_shorthand_is_accepted_by_the_model_but_not_by_the_schema():
    """Design note: ``{"not": {...}}`` shorthand is normalised by pydantic before validation, which
    JSON Schema cannot express — the raw file fails the schema, its canonical form passes."""
    raw = read_json(FAULTY_DIR / "tests" / "oracle_tasks" / "hard_replace_release_checklist.json")
    shorthand = next(v for v in raw["verifiers"] if v["type"] == "composite")
    assert "not" in shorthand and "operator" not in shorthand
    assert _errors("verifier", shorthand)
    assert _errors("task", raw)
    task = TaskDefinition.model_validate(raw)
    assert _errors("task", _dump(task)) == []


def test_bare_tool_list_is_accepted_by_the_model_but_not_by_the_schema():
    tools = read_json(FAULTY_DIR / "tools" / "tools.json")["tools"]
    assert len(ToolsFile.model_validate(tools).tools) == len(tools)
    assert _errors("tools_file", tools)


def test_checked_in_schemas_that_exist_are_valid_json_schema():
    """The repository's ``schemas/`` export (regenerated by the command above) must at least be loadable."""
    directory = REPO_ROOT / "schemas"
    files = sorted(directory.glob("*.schema.json")) if directory.is_dir() else []
    for path in files:
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
        name = path.name.removesuffix(".schema.json")
        assert name in SCHEMA_NAMES
        # What is checked in is what the code writes today.
        assert json.loads(path.read_text(encoding="utf-8")) == json_schema_for(name), f"{path.name} is out of date: run export-schemas"


# --------------------------------------------------------------------------- real runtime objects
def _registry(*directories: Path):
    from rlgym_envruntime import GymPackage, GymRegistry

    registry = GymRegistry(None, None)
    for directory in directories:
        registry.add(GymPackage.load(directory, trusted=True))
    return registry


def test_objects_of_a_real_episode_validate_against_their_schemas(tmp_path):
    from rlgym_agent import EpisodeRunner, MemorySink, episode_config_for, validate_task
    from rlgym_envruntime import EnvManager, describe_schema
    from rlgym_evaluation import make_task_evaluator
    from rlgym_providers import ScriptedAdapter, scripted_model_config

    registry = _registry(HELPDESK_DIR)
    manager = EnvManager(tmp_path / "data", registry)
    package = registry.get("helpdesk")
    task = TaskDefinition.model_validate(read_json(HELPDESK_DIR / "tests" / "oracle_tasks" / "easy_raise_priority.json"))
    oracle = [action.model_dump() for action in task.oracle_solution or []]
    checked: dict[str, int] = {}
    problems: list[str] = []

    def check(name: str, instance: Any) -> None:
        checked[name] = checked.get(name, 0) + 1
        problems.extend(_errors(name, instance))

    # -- the episode interface, driven by hand ---------------------------------------------------
    env = manager.create("helpdesk", evaluator=make_task_evaluator(task))
    try:
        config = episode_config_for(task, validate_outputs=True)
        check("episode_config", _dump(config))
        check("observation", _dump(env.reset(seed=task.episode.seed, episode_config=config)))
        for index, step in enumerate(oracle):
            action = ToolCallAction(tool_name=step["tool_name"], arguments=step["arguments"], call_id=f"call_{index}")
            check("action", _dump(action))
            result = env.step(action)
            check("step_result", _dump(result))
            check("observation", _dump(result.observation))
            check("tool_result", result.observation.data)
        failed = env.step({"type": "tool_call", "tool_name": "no_such_tool", "arguments": {}})
        check("tool_result", failed.observation.data)
        check("state_diff", _dump(env.diff()))
        check("schema_info", _dump(describe_schema(env.db)))
        check("snapshot_ref", _dump(env.state_snapshot()))
        check("action", {"type": "final_answer", "content": "Priority raised."})
        final = env.step({"type": "final_answer", "content": "Priority raised."})
        check("step_result", _dump(final))
        assert final.info.evaluation is not None
        check("evaluation_report", final.info.evaluation)
        for verifier_result in final.info.evaluation["verifier_results"]:
            check("verifier_result", verifier_result)
        check("episode_config", _dump(env.status.config))
    finally:
        env.close()
        manager.delete(env.instance_id)

    # -- the same task through the agent loop ------------------------------------------------------
    model = scripted_model_config()
    env = manager.create("helpdesk", evaluator=make_task_evaluator(task))
    sink = MemorySink()
    try:
        runner = EpisodeRunner(env=env, adapter=ScriptedAdapter(model, oracle), task=task, model=model, sink=sink, validate_outputs=True)
        outcome = asyncio.run(runner.run())
        prepared = runner.prepared
        assert prepared is not None and outcome.success is True
    finally:
        env.close()
        manager.delete(env.instance_id)
    check("run_outcome", _dump(outcome))
    for step in sink.steps:
        check("trajectory_step", _dump(step))
    run_config = RunConfigSnapshot(
        task=_dump(task),
        model=ModelConfigSnapshot(
            model_ref=model.id,
            display_name=model.display_name,
            provider=model.provider,
            model_id=model.model_identifier,
            temperature=model.temperature,
            max_output_tokens=model.max_output_tokens,
            timeout_seconds=model.timeout_seconds,
            is_scripted=True,
        ),
        gym=GymSnapshotInfo(
            id=package.id,
            version=package.version,
            manifest_hash=content_hash(_dump(package.manifest)),
            package_hash=package.package_hash,
        ),
        system_message_assembled=prepared.system_message,
        user_prompt=prepared.user_prompt,
        tools_exposed=[_dump(spec) for spec in prepared.tool_specs],
        initial_state_hash=prepared.initial_state_hash,
        verifier_hashes={verifier.id: content_hash(_dump(verifier)) for verifier in task.verifiers},
        seed=task.episode.seed,
        frozen_at=sink.steps[0].timestamp,
    )
    check("run_config_snapshot", _dump(run_config))
    check("run_record", _dump(RunRecord(run_id="run_schema_export", is_scripted=True, config=run_config, steps=sink.steps, outcome=outcome)))
    export = TrainingExportRecord(
        run_id="run_schema_export",
        task_id=task.id,
        gym=package.ref,
        model=model.label,
        messages=[
            {"role": "system", "content": prepared.system_message},
            {"role": "user", "content": prepared.user_prompt},
            *[
                {"role": "tool", "tool_call_id": step.tool_call_id, "name": step.tool_name, "content": step.content}
                for step in sink.steps
                if step.type.value == "tool_result"
            ],
        ],
        tools=[_dump(spec) for spec in prepared.tool_specs],
        rewards={
            "terminal": outcome.terminal_reward,
            "shaped": outcome.shaped_reward,
            "success": outcome.success,
            "per_step": outcome.per_step_shaping,
        },
        verifier_results=[_dump(result) for result in outcome.verifier_results],
        metadata={"seed": task.episode.seed, "difficulty": task.difficulty, "termination": outcome.termination_reason.value, "is_scripted": True},
    )
    check("training_export_record", _dump(export))

    # -- oracle validation of that task --------------------------------------------------------------
    report = asyncio.run(validate_task(task, manager))
    assert report.valid, [c.model_dump() for c in report.checks if c.status != "pass"]
    check("validation_report", _dump(report))

    assert problems == []
    assert set(checked) == {name for name, source in REAL_INSTANCE_SOURCE.items() if source == "episode"}


def test_a_real_gym_validation_report_validates_against_its_schema(tmp_path):
    from rlgym_agent import validate_gym
    from rlgym_envruntime import EnvManager

    registry = _registry(FAULTY_DIR)
    manager = EnvManager(tmp_path / "data", registry)
    report = asyncio.run(validate_gym(registry.get("faulty"), manager))
    assert report.valid, [c.model_dump() for c in report.checks if c.status not in ("pass", "warn")]
    assert _errors("gym_validation_report", _dump(report)) == []
    assert report.task_reports, "the fixture gym ships oracle tasks"
    assert [problem for task_report in report.task_reports.values() for problem in _errors("validation_report", _dump(task_report))] == []


def test_module_exposes_the_documented_entry_points():
    assert callable(schema_export.main) and callable(schema_export.export_json_schemas)
    assert schema_export.CONTRACTS is CONTRACTS
