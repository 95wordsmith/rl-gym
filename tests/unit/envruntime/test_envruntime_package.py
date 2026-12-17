"""Gym package loading, error reporting and the package hash (spec §4.1, §18)."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest
from envruntime_support import FAULTY_DIR, FAULTY_TOOLS, HELPDESK_DIR, copy_gym, load, read_json, write_json
from rlgym_core import content_hash
from rlgym_envruntime import GymPackage, GymPackageError, UntrustedPackageError, compute_package_hash
from rlgym_envruntime.package import iter_package_files


@pytest.fixture()
def gym_copy(tmp_path: Path) -> Path:
    """A private, editable copy of the faulty gym."""
    return copy_gym(FAULTY_DIR, tmp_path / "faulty")


def problems_of(root: Path) -> list[str]:
    with pytest.raises(GymPackageError) as caught:
        GymPackage.load(root, trusted=True)
    assert str(caught.value) == "; ".join(caught.value.problems)
    return caught.value.problems


def edit_json(path: Path, change) -> None:
    data = read_json(path)
    change(data)
    write_json(path, data)


# --------------------------------------------------------------------------- loading a valid package
def test_loads_the_fixture_gym(faulty_package):
    assert (faulty_package.id, faulty_package.version, faulty_package.ref) == ("faulty", "0.1.0", "faulty@0.1.0")
    assert faulty_package.root == FAULTY_DIR.resolve()
    assert faulty_package.manifest.name == "Faulty Notes (test fixture)"
    assert faulty_package.registry.names() == FAULTY_TOOLS
    assert faulty_package.trusted is True


def test_packages_are_untrusted_unless_the_caller_says_otherwise():
    assert GymPackage.load(FAULTY_DIR).trusted is False


def test_load_accepts_str_and_relative_paths(monkeypatch):
    monkeypatch.chdir(FAULTY_DIR.parent)
    package = GymPackage.load("faulty")
    assert package.root == FAULTY_DIR.resolve() and package.root.is_absolute()


def test_manifest_hash_is_the_content_hash_of_the_manifest_file(faulty_package):
    assert faulty_package.manifest_hash == content_hash(read_json(FAULTY_DIR / "gym.json"))
    assert len(faulty_package.manifest_hash) == 64


def test_summary(faulty_package):
    assert faulty_package.summary() == {
        "id": "faulty",
        "version": "0.1.0",
        "name": "Faulty Notes (test fixture)",
        "manifest_hash": faulty_package.manifest_hash,
        "package_hash": faulty_package.package_hash,
        "trusted": True,
        "tools": FAULTY_TOOLS,
    }


def test_text_resources(faulty_package):
    assert faulty_package.instructions == (FAULTY_DIR / "environment" / "INSTRUCTIONS.md").read_text(encoding="utf-8").strip()
    assert faulty_package.readme == (FAULTY_DIR / "README.md").read_text(encoding="utf-8")
    assert "CREATE TABLE notes" in faulty_package.schema_sql()
    assert faulty_package.read_text(None, "fallback") == "fallback"
    assert faulty_package.read_text("does/not/exist.txt", "fallback") == "fallback"
    assert faulty_package.migration_files() == []


def test_views_are_optional(faulty_package, helpdesk_package):
    assert faulty_package.views == []
    assert [view.id for view in helpdesk_package.views] == [view["id"] for view in read_json(HELPDESK_DIR / "environment" / "views.json")]
    assert len(helpdesk_package.views) >= 1


def test_oracle_tasks_are_loaded_with_gym_version_benchmark_and_id(faulty_package):
    files = faulty_package.oracle_task_files()
    assert [path.name for path in files] == [
        "easy_archive_offsite_agenda.json",
        "hard_replace_release_checklist.json",
        "medium_create_and_activate_note.json",
    ]
    tasks = faulty_package.oracle_tasks()
    assert [task.id for task in tasks] == [f"faulty.{path.stem}" for path in files]
    assert all(task.gym.id == "faulty" and task.gym.version == "0.1.0" for task in tasks)
    assert all(task.benchmark == "faulty-v0" for task in tasks)
    assert [task.difficulty for task in tasks] == ["easy", "hard", "medium"]
    assert all(task.oracle_solution for task in tasks)


def test_helpdesk_oracle_tasks_load(helpdesk_package):
    tasks = helpdesk_package.oracle_tasks()
    assert len(tasks) == 10
    assert all(task.benchmark == "helpdesk-v1" and task.gym.version == helpdesk_package.version for task in tasks)
    assert len({task.id for task in tasks}) == 10


def test_verifier_library_and_sources(faulty_package):
    library = faulty_package.verifier_library()
    assert [(verifier.id, verifier.type) for verifier in library] == [("no_collateral_damage", "state_diff"), ("no_note_deleted", "sql")]
    source = faulty_package.verifier_source("note_is_archived.py")
    assert "def verify(" in source


def test_tool_cases(faulty_package):
    spec = faulty_package.tool_case_spec()
    assert spec["state_machine_tools"] == ["update_note", "delete_note"]
    assert len(spec["cases"]) == 49 and faulty_package.tool_cases() == spec["cases"]
    assert len({case["id"] for case in spec["cases"]}) == 49


# --------------------------------------------------------------------------- paths
@pytest.mark.parametrize("rel", ["../outside.txt", "tools/../../outside.txt", "..", "../faulty_sibling/gym.json"])
def test_paths_may_not_escape_the_package(faulty_package, rel):
    with pytest.raises(GymPackageError, match="path escapes the package"):
        faulty_package.path(rel)
    with pytest.raises(GymPackageError, match="path escapes the package"):
        faulty_package.read_text(rel)


def test_paths_inside_the_package_resolve(faulty_package):
    assert faulty_package.path("tools/tools.json") == (FAULTY_DIR / "tools" / "tools.json").resolve()
    assert faulty_package.path("tools/../gym.json") == (FAULTY_DIR / "gym.json").resolve()
    assert faulty_package.path(".") == FAULTY_DIR.resolve()


def test_verifier_source_cannot_escape_the_package(faulty_package):
    with pytest.raises(GymPackageError, match="path escapes the package"):
        faulty_package.verifier_source("../../../../pyproject.toml")


# --------------------------------------------------------------------------- code loading
def test_implementations_of_a_trusted_package(faulty_package):
    implementations = faulty_package.load_implementations()
    assert list(implementations) == FAULTY_TOOLS
    assert all(callable(function) for function in implementations.values())
    assert faulty_package.load_implementations()["get_note"] is implementations["get_note"], "the module is imported once"
    assert faulty_package.load_init_module() is None and faulty_package.load_seed_module() is None


def test_untrusted_package_code_is_never_imported(gym_copy):
    marker = gym_copy.parent / "imported.marker"
    (gym_copy / "tools" / "__init__.py").write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    package = GymPackage.load(gym_copy)  # untrusted unless stated otherwise
    with pytest.raises(UntrustedPackageError, match="only run inside the sandbox"):
        package.load_implementations()
    assert not marker.exists(), "the entrypoint must not have been executed"
    assert not [name for name in sys.modules if name.startswith(f"rlgym_gympkg_faulty_{package.package_hash[:12]}")]
    # Data-only access still works for untrusted packages.
    assert package.registry.names() == FAULTY_TOOLS and len(package.oracle_tasks()) == 3


def test_untrusted_seed_and_init_modules_are_refused_too(gym_copy):
    (gym_copy / "seed" / "seed.py").write_text("def seed(db, rng):\n    pass\n", encoding="utf-8")
    (gym_copy / "environment" / "init.py").write_text("def init(ctx):\n    pass\n", encoding="utf-8")

    def doctor(manifest):
        manifest["database"]["seed"] = "seed/seed.py"
        manifest["environment"]["init_script"] = "environment/init.py"

    edit_json(gym_copy / "gym.json", doctor)
    untrusted = GymPackage.load(gym_copy)
    with pytest.raises(UntrustedPackageError):
        untrusted.load_seed_module()
    with pytest.raises(UntrustedPackageError):
        untrusted.load_init_module()
    trusted = load(gym_copy)
    assert callable(trusted.load_seed_module().seed) and callable(trusted.load_init_module().init)


def test_tool_without_an_implementation_is_simply_absent(gym_copy):
    module = gym_copy / "tools" / "__init__.py"
    module.write_text(module.read_text(encoding="utf-8").replace("def get_note(", "def renamed_get_note("), encoding="utf-8")
    implementations = load(gym_copy).load_implementations()
    assert "get_note" not in implementations
    assert list(implementations) == [name for name in FAULTY_TOOLS if name != "get_note"]


def test_non_callable_attribute_does_not_count_as_an_implementation(gym_copy):
    module = gym_copy / "tools" / "__init__.py"
    module.write_text(module.read_text(encoding="utf-8") + "\nslow_query = 'not a function'\n", encoding="utf-8")
    assert "slow_query" not in load(gym_copy).load_implementations()


def test_explicit_tools_mapping_is_honoured(gym_copy):
    module = gym_copy / "tools" / "__init__.py"
    module.write_text(module.read_text(encoding="utf-8") + "\nTOOLS = {'get_note': get_note, 'list_notes': list_notes}\n", encoding="utf-8")
    assert list(load(gym_copy).load_implementations()) == ["list_notes", "get_note"]


@pytest.mark.parametrize(
    ("code", "error"),
    [("def broken(:\n", "SyntaxError"), ("raise RuntimeError('import-time failure')\n", "RuntimeError: import-time failure"), ("import module_that_does_not_exist_anywhere\n", "ModuleNotFoundError")],
    ids=["syntax-error", "raises", "missing-import"],
)
def test_import_failures_are_reported_as_package_errors(gym_copy, code, error):
    (gym_copy / "tools" / "__init__.py").write_text(code, encoding="utf-8")
    package = load(gym_copy)  # loading reads data only
    with pytest.raises(GymPackageError) as caught:
        package.load_implementations()
    assert caught.value.problems[0].startswith("importing 'tools/__init__.py' failed: ")
    assert error in caught.value.problems[0]
    assert not [name for name in sys.modules if name.startswith(f"rlgym_gympkg_faulty_{package.package_hash[:12]}")]


def test_two_versions_of_a_gym_get_separate_modules(gym_copy, faulty_package):
    module = gym_copy / "tools" / "__init__.py"
    module.write_text(module.read_text(encoding="utf-8").replace('"secret internal detail /etc/passwd"', '"different"'), encoding="utf-8")
    other = load(gym_copy)
    assert other.package_hash != faulty_package.package_hash
    original = sys.modules[faulty_package.load_implementations()["crash"].__module__]
    changed = sys.modules[other.load_implementations()["crash"].__module__]
    assert original is not changed
    assert (original.SECRET_CRASH_MESSAGE, changed.SECRET_CRASH_MESSAGE) == ("secret internal detail /etc/passwd", "different")


# --------------------------------------------------------------------------- error reporting
def test_missing_manifest(tmp_path):
    assert problems_of(tmp_path) == ["gym.json not found in package root"]
    assert problems_of(tmp_path / "does-not-exist") == ["gym.json not found in package root"]


def test_manifest_that_is_not_json(gym_copy):
    (gym_copy / "gym.json").write_text("{ not json", encoding="utf-8")
    problems = problems_of(gym_copy)
    assert len(problems) == 1 and problems[0].startswith("gym.json is not valid JSON: ")


@pytest.mark.parametrize("content", ["[]", "42", '"text"', "null"])
def test_manifest_that_is_not_an_object(gym_copy, content):
    (gym_copy / "gym.json").write_text(content, encoding="utf-8")
    problems = problems_of(gym_copy)
    assert problems and all(problem.startswith("gym.json: ") for problem in problems)


def test_manifest_that_is_not_utf8_is_a_package_error(gym_copy):
    """Regression: a manifest in another encoding raised ``UnicodeDecodeError`` (crashing registry scans)."""
    (gym_copy / "gym.json").write_bytes(b'{"id": "caf\xe9"}')
    problems = problems_of(gym_copy)
    assert len(problems) == 1 and problems[0].startswith("gym.json is not valid JSON: ")


def test_every_manifest_violation_is_listed(gym_copy):
    def doctor(manifest):
        manifest["id"] = "Bad-Id"
        manifest["version"] = "one"
        del manifest["name"]
        manifest["unknown_key"] = 1
        manifest["database"]["schema"] = "../outside.sql"

    edit_json(gym_copy / "gym.json", doctor)
    problems = problems_of(gym_copy)
    assert len(problems) == 5
    assert all(problem.startswith("gym.json: ") for problem in problems)
    joined = "\n".join(problems)
    for location in ("gym.json: id:", "gym.json: version:", "gym.json: name:", "gym.json: unknown_key:", "gym.json: database.schema:"):
        assert location in joined


@pytest.mark.parametrize(
    ("victim", "problem"),
    [
        ("tools/__init__.py", "runtime.entrypoint: file 'tools/__init__.py' not found"),
        ("database/schema.sql", "database.schema: file 'database/schema.sql' not found"),
        ("seed/seed.sql", "database.seed: file 'seed/seed.sql' not found"),
        ("environment/INSTRUCTIONS.md", "environment.instructions: file 'environment/INSTRUCTIONS.md' not found"),
        ("tools/tools.json", "tools: file 'tools/tools.json' not found"),
    ],
)
def test_missing_file_is_reported_by_manifest_field(gym_copy, victim, problem):
    (gym_copy / victim).unlink()
    assert problems_of(gym_copy) == [problem]


def test_all_missing_files_are_reported_together(gym_copy):
    for victim in ("tools/__init__.py", "database/schema.sql", "seed/seed.sql", "environment/INSTRUCTIONS.md", "tools/tools.json"):
        (gym_copy / victim).unlink()
    assert problems_of(gym_copy) == [
        "runtime.entrypoint: file 'tools/__init__.py' not found",
        "database.schema: file 'database/schema.sql' not found",
        "database.seed: file 'seed/seed.sql' not found",
        "environment.instructions: file 'environment/INSTRUCTIONS.md' not found",
        "tools: file 'tools/tools.json' not found",
    ]


def test_declared_optional_files_must_exist(gym_copy):
    def doctor(manifest):
        manifest["environment"]["init_script"] = "environment/init.py"
        manifest["environment"]["views"] = "environment/views.json"

    edit_json(gym_copy / "gym.json", doctor)
    assert problems_of(gym_copy) == [
        "environment.init_script: file 'environment/init.py' not found",
        "environment.views: file 'environment/views.json' not found",
    ]


def test_a_directory_is_not_accepted_where_a_file_is_expected(gym_copy):
    edit_json(gym_copy / "gym.json", lambda manifest: manifest.update(tools="tools"))
    assert problems_of(gym_copy) == ["tools: file 'tools' not found"]


def test_seed_must_be_sql_or_python(gym_copy):
    (gym_copy / "seed" / "seed.csv").write_text("id\n1\n", encoding="utf-8")
    edit_json(gym_copy / "gym.json", lambda manifest: manifest["database"].update(seed="seed/seed.csv"))
    assert problems_of(gym_copy) == ["database.seed must be a .sql script or a .py generator"]


def test_tools_file_that_is_not_json(gym_copy):
    (gym_copy / "tools" / "tools.json").write_text("{ nope", encoding="utf-8")
    problems = problems_of(gym_copy)
    assert len(problems) == 1 and problems[0].startswith("tools/tools.json is not valid JSON: ")


def test_tools_file_that_is_not_utf8_is_a_package_error(gym_copy):
    (gym_copy / "tools" / "tools.json").write_bytes(b'{"tools": [{"name": "caf\xe9"}]}')
    problems = problems_of(gym_copy)
    assert len(problems) == 1 and problems[0].startswith("tools/tools.json is not valid JSON: ")


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        (lambda data: data["tools"][0].update(name="Bad Name"), "tools.0.name"),
        (lambda data: data["tools"].append(dict(data["tools"][0])), "duplicate tool name 'list_notes'"),
        (lambda data: data["tools"][1].update(name="submit_final_answer"), "reserved for the platform"),
        (lambda data: data["tools"][1]["input_schema"].update(type="array"), "input_schema.type must be 'object'"),
        (lambda data: data["tools"][2].pop("description"), "tools.2.description"),
        (lambda data: data["tools"][2].update(surprise=True), "tools.2.surprise"),
        (lambda data: data.update(tools="none"), "tools/tools.json: tools"),
    ],
    ids=["bad-name", "duplicate", "reserved-name", "non-object-input", "no-description", "unknown-field", "tools-not-a-list"],
)
def test_invalid_tool_definitions_are_reported(gym_copy, change, fragment):
    edit_json(gym_copy / "tools" / "tools.json", change)
    problems = problems_of(gym_copy)
    assert all(problem.startswith("tools/tools.json: ") for problem in problems)
    assert any(fragment in problem for problem in problems), problems


def test_invalid_json_schema_in_a_tool_is_reported(gym_copy):
    def doctor(data):
        data["tools"][1]["input_schema"]["properties"]["note_id"]["type"] = "strng"
        data["tools"][2]["output_schema"] = {"type": "object", "required": "note"}

    edit_json(gym_copy / "tools" / "tools.json", doctor)
    problems = problems_of(gym_copy)
    assert any(problem.startswith("get_note.input_schema: ") for problem in problems)
    assert any(problem.startswith("create_note.output_schema: ") for problem in problems)


def test_tool_example_that_violates_its_schema_is_reported(gym_copy):
    edit_json(gym_copy / "tools" / "tools.json", lambda data: data["tools"][1].update(examples=[{"input": {"note_id": 5}}]))
    assert problems_of(gym_copy) == ["get_note.examples[0]: input does not match input_schema: 5 is not of type 'string'"]


# --------------------------------------------------------------------------- lazily loaded data files
def test_oracle_task_problems_are_collected_per_file(gym_copy):
    tasks = gym_copy / "tests" / "oracle_tasks"
    (tasks / "broken_json.json").write_text("{ nope", encoding="utf-8")
    edit_json(tasks / "easy_archive_offsite_agenda.json", lambda task: task.update(gym={"id": "helpdesk"}))
    edit_json(tasks / "medium_create_and_activate_note.json", lambda task: task.update(user_prompt="", verifiers=[]))
    with pytest.raises(GymPackageError) as caught:
        load(gym_copy).oracle_tasks()
    problems = caught.value.problems
    assert "easy_archive_offsite_agenda.json: gym.id must be 'faulty'" in problems
    assert any(problem.startswith("broken_json.json: invalid JSON: ") for problem in problems)
    assert any(problem.startswith("medium_create_and_activate_note.json: ") for problem in problems)
    assert not any(problem.startswith("hard_replace_release_checklist.json") for problem in problems)


@pytest.mark.parametrize("content", ["[]", '"just a string"', "17", '{"gym": "faulty", "user_prompt": "x", "verifiers": []}'])
def test_oracle_task_file_of_the_wrong_shape_is_a_package_error(gym_copy, content):
    """Regression: a task file that is not a JSON object (or whose ``gym`` is not one) crashed with AttributeError."""
    (gym_copy / "tests" / "oracle_tasks" / "wrong_shape.json").write_text(content, encoding="utf-8")
    with pytest.raises(GymPackageError) as caught:
        load(gym_copy).oracle_tasks()
    assert any(problem.startswith("wrong_shape.json: ") for problem in caught.value.problems)


def test_oracle_task_file_that_is_not_utf8_is_a_package_error(gym_copy):
    (gym_copy / "tests" / "oracle_tasks" / "latin1.json").write_bytes(b'{"user_prompt": "caf\xe9"}')
    with pytest.raises(GymPackageError) as caught:
        load(gym_copy).oracle_tasks()
    assert any(problem.startswith("latin1.json: ") for problem in caught.value.problems)


def test_task_with_explicit_id_and_benchmark_keeps_them(gym_copy):
    edit_json(gym_copy / "tests" / "oracle_tasks" / "easy_archive_offsite_agenda.json", lambda task: task.update(id="custom-id", benchmark="smoke"))
    task = load(gym_copy).oracle_tasks()[0]
    assert (task.id, task.benchmark) == ("custom-id", "smoke")


def test_package_without_oracle_tasks_or_verifiers(gym_copy):
    def doctor(manifest):
        manifest.pop("oracle_tasks")
        manifest.pop("verifiers")

    edit_json(gym_copy / "gym.json", doctor)
    package = load(gym_copy)
    assert package.oracle_task_files() == [] and package.oracle_tasks() == [] and package.verifier_library() == []


def test_views_file_forms(gym_copy):
    views = [{"id": "open_notes", "label": "Open notes", "base_table": "notes", "sql": "SELECT * FROM notes WHERE status <> 'archived'"}]
    edit_json(gym_copy / "gym.json", lambda manifest: manifest["environment"].update(views="environment/views.json"))
    write_json(gym_copy / "environment" / "views.json", views)
    assert [view.id for view in load(gym_copy).views] == ["open_notes"]
    write_json(gym_copy / "environment" / "views.json", {"views": views})
    assert [view.id for view in load(gym_copy).views] == ["open_notes"]


@pytest.mark.parametrize("content", ["{ nope", '[{"id": "v"}]', '[{"id": "v", "label": "L", "sql": "SELECT 1", "extra": 1}]'])
def test_invalid_views_file_is_a_package_error(gym_copy, content):
    edit_json(gym_copy / "gym.json", lambda manifest: manifest["environment"].update(views="environment/views.json"))
    (gym_copy / "environment" / "views.json").write_text(content, encoding="utf-8")
    package = load(gym_copy)
    with pytest.raises(GymPackageError) as caught:
        _ = package.views
    assert caught.value.problems[0].startswith("environment/views.json: ")


@pytest.mark.parametrize("content", ["{ nope", '[{"id": "v", "type": "telepathy"}]', '{"id": "v", "type": "sql"}'])
def test_invalid_verifier_library_is_a_package_error(gym_copy, content):
    (gym_copy / "verifiers" / "library.json").write_text(content, encoding="utf-8")
    with pytest.raises(GymPackageError) as caught:
        load(gym_copy).verifier_library()
    assert caught.value.problems[0].startswith("verifiers/library.json: ")


NOT_UTF8 = b'[{"id": "caf\xe9"}]'


def test_views_file_that_is_not_utf8_is_a_package_error(gym_copy):
    edit_json(gym_copy / "gym.json", lambda manifest: manifest["environment"].update(views="environment/views.json"))
    (gym_copy / "environment" / "views.json").write_bytes(NOT_UTF8)
    package = load(gym_copy)
    with pytest.raises(GymPackageError) as caught:
        _ = package.views
    assert caught.value.problems[0].startswith("environment/views.json: ")


def test_verifier_library_that_is_not_utf8_is_a_package_error(gym_copy):
    (gym_copy / "verifiers" / "library.json").write_bytes(NOT_UTF8)
    with pytest.raises(GymPackageError) as caught:
        load(gym_copy).verifier_library()
    assert caught.value.problems[0].startswith("verifiers/library.json: ")


def test_tool_case_file_that_is_not_utf8_is_a_package_error(gym_copy):
    (gym_copy / "tests" / "tool_cases.json").write_bytes(NOT_UTF8)
    with pytest.raises(GymPackageError, match="tests/tool_cases.json is not valid JSON"):
        load(gym_copy).tool_case_spec()


def test_verifier_library_accepts_a_single_object_per_file(gym_copy):
    single = {"id": "one", "type": "sql", "query": "SELECT 1 AS n", "expect": {"values": {"n": 1}}}
    write_json(gym_copy / "verifiers" / "extra.json", single)
    assert [verifier.id for verifier in load(gym_copy).verifier_library()] == ["one", "no_collateral_damage", "no_note_deleted"]


def test_tool_case_file_forms(gym_copy):
    path = gym_copy / "tests" / "tool_cases.json"
    cases = read_json(path)["cases"][:2]
    write_json(path, cases)
    assert load(gym_copy).tool_case_spec() == {"state_machine_tools": [], "cases": cases}
    write_json(path, {"cases": cases})
    assert load(gym_copy).tool_case_spec() == {"state_machine_tools": [], "cases": cases}
    path.unlink()
    assert load(gym_copy).tool_case_spec() == {"state_machine_tools": [], "cases": []}
    assert load(gym_copy).tool_cases() == []


@pytest.mark.parametrize(
    ("content", "message"),
    [("{ nope", "tests/tool_cases.json is not valid JSON"), ('{"cases": "many"}', "must be an object with a 'cases' list"), ("5", "must be an object with a 'cases' list")],
)
def test_invalid_tool_case_file_is_a_package_error(gym_copy, content, message):
    (gym_copy / "tests" / "tool_cases.json").write_text(content, encoding="utf-8")
    with pytest.raises(GymPackageError, match=message):
        load(gym_copy).tool_case_spec()


# --------------------------------------------------------------------------- package hash
def reference_hash(root: Path) -> str:
    """The documented recipe, written out independently: files in code-point order of their relative
    path components; per file: path, NUL, SHA-256 of the content with LF line endings. The default system
    message is left out: it only pre-fills a form, and a task carries its own copy."""
    files = [path for path in root.rglob("*") if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc", ".pyo"}]
    files = [path for path in files if path.relative_to(root).as_posix() != "environment/system_message.md"]
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda p: p.relative_to(root).parts):
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def test_package_hash_is_stable(faulty_package, gym_copy):
    assert compute_package_hash(FAULTY_DIR) == compute_package_hash(FAULTY_DIR) == faulty_package.package_hash
    assert len(faulty_package.package_hash) == 64 and set(faulty_package.package_hash) <= set("0123456789abcdef")
    assert compute_package_hash(gym_copy) == faulty_package.package_hash, "the location of the package does not matter"
    assert load(gym_copy).package_hash == faulty_package.package_hash


@pytest.mark.parametrize("directory", [FAULTY_DIR, HELPDESK_DIR], ids=["faulty", "helpdesk"])
def test_package_hash_follows_the_platform_independent_recipe(directory):
    """Regression: files were visited in the operating system's path order (case-insensitive on Windows),
    so the same package hashed differently on Windows and Linux."""
    assert compute_package_hash(directory) == reference_hash(directory)


def test_the_default_system_message_is_not_part_of_the_identity(gym_copy):
    """Rewording it must not invalidate tasks or refuse exact re-runs: no episode ever reads that file."""
    before = compute_package_hash(gym_copy)
    (gym_copy / "environment" / "system_message.md").write_text("You are somebody else now.", encoding="utf-8")
    assert compute_package_hash(gym_copy) == before
    assert load(gym_copy).system_message == "You are somebody else now."


def test_files_are_visited_in_code_point_order_of_their_path_components(tmp_path):
    for rel in ("b.txt", "a/x.txt", "B/y.txt", "README.md", "gym.json", "a/B.txt", "a/a.txt", "a-b/z.txt", "a.txt"):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rel, encoding="utf-8")
    assert [rel for rel, _ in iter_package_files(tmp_path)] == [
        "B/y.txt",
        "README.md",
        "a/B.txt",
        "a/a.txt",
        "a/x.txt",
        "a-b/z.txt",
        "a.txt",
        "b.txt",
        "gym.json",
    ]


def test_package_hash_ignores_line_ending_differences(gym_copy, faulty_package):
    for path in gym_copy.rglob("*"):
        if path.is_file():
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert compute_package_hash(gym_copy) == faulty_package.package_hash


@pytest.mark.parametrize(
    "junk",
    ["__pycache__/tools.cpython-312.pyc", "tools/__pycache__/x.pyc", "tools/helper.pyc", "seed/gen.pyo", ".git/HEAD", ".pytest_cache/v/cache", ".ruff_cache/x", "node_modules/pkg/index.js", ".venv/pyvenv.cfg"],
)
def test_package_hash_ignores_caches_and_tooling_directories(gym_copy, faulty_package, junk):
    target = gym_copy / junk
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"junk")
    assert compute_package_hash(gym_copy) == faulty_package.package_hash
    assert junk not in [rel for rel, _ in iter_package_files(gym_copy)]


@pytest.mark.parametrize(
    "rel",
    [
        "gym.json",
        "README.md",
        "tools/__init__.py",
        "tools/tools.json",
        "database/schema.sql",
        "seed/seed.sql",
        "environment/INSTRUCTIONS.md",
        "verifiers/library.json",
        "verifiers/note_is_archived.py",
        "tests/tool_cases.json",
        "tests/oracle_tasks/easy_archive_offsite_agenda.json",
    ],
)
def test_package_hash_changes_when_any_file_changes(gym_copy, faulty_package, rel):
    target = gym_copy / rel
    target.write_bytes(target.read_bytes() + b" ")
    assert compute_package_hash(gym_copy) != faulty_package.package_hash


def test_package_hash_changes_when_files_are_added_removed_or_renamed(gym_copy, faulty_package):
    original = faulty_package.package_hash
    (gym_copy / "NOTES.txt").write_text("", encoding="utf-8")
    with_empty_file = compute_package_hash(gym_copy)
    assert with_empty_file != original
    (gym_copy / "NOTES.txt").rename(gym_copy / "NOTES2.txt")
    renamed = compute_package_hash(gym_copy)
    assert renamed not in (original, with_empty_file)
    (gym_copy / "NOTES2.txt").unlink()
    assert compute_package_hash(gym_copy) == original
    (gym_copy / "verifiers" / "note_is_archived.py").unlink()
    assert compute_package_hash(gym_copy) != original


def test_moving_content_between_files_changes_the_hash(tmp_path):
    for name, (first, second) in {"one": ("ab", "c"), "two": ("a", "bc")}.items():
        root = tmp_path / name
        root.mkdir()
        (root / "x.txt").write_text(first, encoding="utf-8")
        (root / "y.txt").write_text(second, encoding="utf-8")
    assert compute_package_hash(tmp_path / "one") != compute_package_hash(tmp_path / "two")


def test_empty_directories_do_not_affect_the_hash(gym_copy, faulty_package):
    (gym_copy / "empty" / "nested").mkdir(parents=True)
    assert compute_package_hash(gym_copy) == faulty_package.package_hash


# --------------------------------------------------------------------------- transport archive
def test_zip_is_deterministic_and_complete(faulty_package, gym_copy):
    first = faulty_package.to_zip_bytes()
    assert first == faulty_package.to_zip_bytes()
    assert first == load(gym_copy).to_zip_bytes(), "same package elsewhere → identical archive"
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        names = archive.namelist()
        assert names == [rel for rel, _ in iter_package_files(FAULTY_DIR)]
        assert "gym.json" in names and "tools/__init__.py" in names
        assert all(info.date_time == (2026, 1, 1, 0, 0, 0) for info in archive.infolist())
        assert not any("__pycache__" in name or name.endswith(".pyc") for name in names)
        for rel, path in iter_package_files(FAULTY_DIR):
            assert archive.read(rel) == path.read_bytes()


def test_unpacked_zip_is_the_same_package(faulty_package, tmp_path):
    with zipfile.ZipFile(io.BytesIO(faulty_package.to_zip_bytes())) as archive:
        archive.extractall(tmp_path / "unpacked")
    unpacked = GymPackage.load(tmp_path / "unpacked")
    assert unpacked.package_hash == faulty_package.package_hash
    assert unpacked.manifest == faulty_package.manifest
    assert json.loads((tmp_path / "unpacked" / "gym.json").read_text(encoding="utf-8"))["id"] == "faulty"
