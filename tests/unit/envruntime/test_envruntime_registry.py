"""``GymRegistry``: discovery of built-in and installed packages, versions and lookup errors."""

from __future__ import annotations

from pathlib import Path

import pytest
from envruntime_support import FAULTY_DIR, copy_gym
from rlgym_envruntime import GymNotFound, GymRegistry, version_key


def make_gym(dest: Path, *, gym_id: str = "faulty", version: str = "0.1.0") -> Path:
    def doctor(manifest):
        manifest["id"] = gym_id
        manifest["version"] = version

    dest.parent.mkdir(parents=True, exist_ok=True)
    return copy_gym(FAULTY_DIR, dest, edit_manifest=doctor)


def refs(registry: GymRegistry) -> list[str]:
    return [package.ref for package in registry.list()]


# --------------------------------------------------------------------------- empty / missing
def test_empty_registry():
    registry = GymRegistry(None, None)
    assert registry.list() == [] and registry.ids() == [] and registry.versions("faulty") == []
    assert registry.has("faulty") is False and registry.load_errors == {}


def test_missing_directories_are_tolerated(tmp_path):
    registry = GymRegistry(tmp_path / "no-builtin", tmp_path / "no-installed")
    assert registry.list() == [] and registry.load_errors == {}


def test_unknown_gym_raises_a_descriptive_key_error():
    registry = GymRegistry(None, None)
    with pytest.raises(GymNotFound) as caught:
        registry.get("ghost")
    assert isinstance(caught.value, KeyError)
    assert (caught.value.gym_id, caught.value.version) == ("ghost", None)
    assert str(caught.value) == "gym ghost@latest is not registered"


def test_unknown_version_raises_with_the_requested_version(faulty_registry):
    with pytest.raises(GymNotFound) as caught:
        faulty_registry.get("faulty", "9.9.9")
    assert (caught.value.gym_id, caught.value.version) == ("faulty", "9.9.9")
    assert str(caught.value) == "gym faulty@9.9.9 is not registered"
    assert faulty_registry.has("faulty", "9.9.9") is False


# --------------------------------------------------------------------------- discovery
def test_builtin_packages_are_discovered_as_trusted(tmp_path):
    make_gym(tmp_path / "builtin" / "alpha", gym_id="alpha")
    make_gym(tmp_path / "builtin" / "beta", gym_id="beta", version="2.3.4")
    (tmp_path / "builtin" / "not_a_gym").mkdir()
    (tmp_path / "builtin" / "stray_file.txt").write_text("x", encoding="utf-8")
    registry = GymRegistry(tmp_path / "builtin", None)
    assert refs(registry) == ["alpha@0.1.0", "beta@2.3.4"]
    assert all(package.trusted for package in registry.list())
    assert registry.ids() == ["alpha", "beta"] and registry.load_errors == {}


def test_installed_packages_are_discovered_as_untrusted(tmp_path):
    make_gym(tmp_path / "installed" / "gamma" / "1.0.0" / "package", gym_id="gamma", version="1.0.0")
    make_gym(tmp_path / "installed" / "gamma" / "1.1.0" / "package", gym_id="gamma", version="1.1.0")
    make_gym(tmp_path / "installed" / "wrong_layout", gym_id="delta")  # not <gym>/<version>/package
    registry = GymRegistry(None, tmp_path / "installed")
    assert refs(registry) == ["gamma@1.0.0", "gamma@1.1.0"]
    assert not any(package.trusted for package in registry.list())


def test_directory_names_do_not_matter_only_the_manifest_does(tmp_path):
    make_gym(tmp_path / "builtin" / "some-folder", gym_id="epsilon", version="3.0.0")
    registry = GymRegistry(tmp_path / "builtin", None)
    assert refs(registry) == ["epsilon@3.0.0"]
    assert registry.get("epsilon").root == (tmp_path / "builtin" / "some-folder").resolve()


def test_builtin_package_wins_over_an_installed_one_with_the_same_ref(tmp_path):
    make_gym(tmp_path / "builtin" / "faulty")
    make_gym(tmp_path / "installed" / "faulty" / "0.1.0" / "package")
    make_gym(tmp_path / "installed" / "faulty" / "0.2.0" / "package", version="0.2.0")
    registry = GymRegistry(tmp_path / "builtin", tmp_path / "installed")
    assert refs(registry) == ["faulty@0.1.0", "faulty@0.2.0"]
    assert registry.get("faulty", "0.1.0").trusted is True, "an upload cannot shadow a built-in gym"
    assert registry.get("faulty", "0.2.0").trusted is False


def test_first_of_two_builtin_directories_with_the_same_ref_wins(tmp_path):
    make_gym(tmp_path / "builtin" / "a_first")
    make_gym(tmp_path / "builtin" / "b_second")
    registry = GymRegistry(tmp_path / "builtin", None)
    assert refs(registry) == ["faulty@0.1.0"]
    assert registry.get("faulty").root.name == "a_first"


def test_broken_packages_are_reported_and_do_not_hide_the_good_ones(tmp_path):
    make_gym(tmp_path / "builtin" / "good", gym_id="good")
    broken = make_gym(tmp_path / "builtin" / "broken", gym_id="broken")
    (broken / "tools" / "tools.json").unlink()
    not_json = make_gym(tmp_path / "builtin" / "not_json", gym_id="notjson")
    (not_json / "gym.json").write_text("{ nope", encoding="utf-8")
    registry = GymRegistry(tmp_path / "builtin", None)
    assert refs(registry) == ["good@0.1.0"]
    assert registry.load_errors[str(broken.resolve())] == ["tools: file 'tools/tools.json' not found"]
    assert registry.load_errors[str(not_json.resolve())][0].startswith("gym.json is not valid JSON")
    assert len(registry.load_errors) == 2


def test_a_manifest_in_another_encoding_does_not_break_discovery(tmp_path):
    """Regression: one such package raised ``UnicodeDecodeError`` out of ``refresh()`` and hid every gym."""
    make_gym(tmp_path / "builtin" / "good", gym_id="good")
    bad = make_gym(tmp_path / "installed" / "bad" / "1.0.0" / "package", gym_id="bad", version="1.0.0")
    (bad / "gym.json").write_bytes(b'{"id": "caf\xe9"}')
    registry = GymRegistry(tmp_path / "builtin", tmp_path / "installed")
    assert refs(registry) == ["good@0.1.0"]
    assert list(registry.load_errors) == [str(bad.resolve())]


def test_refresh_picks_up_added_changed_and_removed_packages(tmp_path):
    import shutil

    first = make_gym(tmp_path / "builtin" / "one", gym_id="one")
    registry = GymRegistry(tmp_path / "builtin", None)
    before = registry.get("one").package_hash
    make_gym(tmp_path / "builtin" / "two", gym_id="two")
    (first / "README.md").write_text("changed " * 40, encoding="utf-8")
    assert refs(registry) == ["one@0.1.0"], "nothing changes until refresh()"
    registry.refresh()
    assert refs(registry) == ["one@0.1.0", "two@0.1.0"]
    assert registry.get("one").package_hash != before
    shutil.rmtree(first)
    registry.refresh()
    assert refs(registry) == ["two@0.1.0"]


def test_refresh_clears_stale_load_errors(tmp_path):
    broken = make_gym(tmp_path / "builtin" / "broken", gym_id="broken")
    backup = (broken / "tools" / "tools.json").read_bytes()
    (broken / "tools" / "tools.json").unlink()
    registry = GymRegistry(tmp_path / "builtin", None)
    assert registry.load_errors and registry.list() == []
    (broken / "tools" / "tools.json").write_bytes(backup)
    registry.refresh()
    assert registry.load_errors == {} and refs(registry) == ["broken@0.1.0"]


# --------------------------------------------------------------------------- add / lookup
def test_add_registers_and_replaces_packages(faulty_package, tmp_path):
    registry = GymRegistry(None, None)
    registry.add(faulty_package)
    assert registry.get("faulty") is faulty_package and registry.has("faulty") and registry.has("faulty", "0.1.0")
    from rlgym_envruntime import GymPackage

    replacement = GymPackage.load(faulty_package.root, trusted=False)
    registry.add(replacement)
    assert registry.get("faulty") is replacement and len(registry.list()) == 1


def test_packages_added_by_hand_do_not_survive_a_refresh(faulty_package):
    """Current behaviour: ``refresh()`` rebuilds the index from the two directories only."""
    registry = GymRegistry(None, None)
    registry.add(faulty_package)
    registry.refresh()
    assert registry.list() == []


def test_versions_are_ordered_numerically_and_latest_is_the_default(tmp_path):
    for index, version in enumerate(["0.10.0", "0.9.0", "1.0.0", "1.0.0-rc.1", "0.9.1"]):
        make_gym(tmp_path / "builtin" / f"v{index}", version=version)
    registry = GymRegistry(tmp_path / "builtin", None)
    assert registry.versions("faulty") == ["0.9.0", "0.9.1", "0.10.0", "1.0.0-rc.1", "1.0.0"]
    assert registry.get("faulty").version == "1.0.0"
    assert registry.get("faulty", "0.9.1").version == "0.9.1"
    assert refs(registry) == [f"faulty@{version}" for version in registry.versions("faulty")]
    assert registry.ids() == ["faulty"]


def test_latest_is_a_prerelease_only_when_nothing_newer_exists(tmp_path):
    make_gym(tmp_path / "builtin" / "a", version="1.0.0")
    make_gym(tmp_path / "builtin" / "b", version="1.1.0-beta")
    registry = GymRegistry(tmp_path / "builtin", None)
    assert registry.get("faulty").version == "1.1.0-beta"


def test_list_is_sorted_by_id_then_version(tmp_path):
    make_gym(tmp_path / "builtin" / "1", gym_id="zeta", version="1.0.0")
    make_gym(tmp_path / "builtin" / "2", gym_id="alpha", version="2.0.0")
    make_gym(tmp_path / "builtin" / "3", gym_id="alpha", version="1.5.0")
    registry = GymRegistry(tmp_path / "builtin", None)
    assert refs(registry) == ["alpha@1.5.0", "alpha@2.0.0", "zeta@1.0.0"]


# --------------------------------------------------------------------------- version_key
@pytest.mark.parametrize(
    ("version", "key"),
    [
        ("1.0.0", (1, 0, 0, 1)),
        ("0.10.2", (0, 10, 2, 1)),
        ("1.0.0-rc.1", (1, 0, 0, 0)),
        ("1.0.0-alpha", (1, 0, 0, 0)),
        ("2.1.3+build.7", (2, 1, 3, 1)),
        ("10.20.30", (10, 20, 30, 1)),
        ("1.x.0", (1, 0, 0, 1)),
        ("1.2", (1, 2, 1)),
    ],
)
def test_version_key(version, key):
    assert version_key(version) == key


@pytest.mark.parametrize(
    ("older", "newer"),
    [("0.9.0", "0.10.0"), ("1.0.0-rc.1", "1.0.0"), ("1.9.9", "2.0.0"), ("1.0.0", "1.0.1-alpha"), ("1.2.3", "1.2.10")],
)
def test_version_key_orders_versions(older, newer):
    assert version_key(older) < version_key(newer)


def test_prereleases_of_the_same_version_are_not_ordered_among_themselves():
    """Current behaviour: the pre-release label itself is ignored (alpha == rc)."""
    assert version_key("1.0.0-alpha") == version_key("1.0.0-rc.1")
