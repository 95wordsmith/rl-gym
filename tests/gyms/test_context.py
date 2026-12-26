"""The context of a gym: who the agent acts as and what that lets the tools reach."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from rlgym_core import ActingPrincipal, EpisodeConfig, InitialStateRef
from rlgym_envruntime import EpisodeConfigError, context_spec
from rlgym_platform.gym_mgmt import context as context_service

from ._params import GYM_IDS, PACKAGES, seed_params

ITSM_OTHER_SEED = "db_1778512872902_to708hy33"


def _incident_orgs(env) -> set[str]:
    """Organisations of the incidents ``list_incidents`` returns."""
    result = env.step({"tool_name": "list_incidents", "arguments": {}})
    ids = [item["incident_id"] for item in json.loads(result.observation.text)["data"]["incidents"]]
    assert ids
    marks = ", ".join(f":i{n}" for n in range(len(ids)))
    rows = env.db.query(f"SELECT DISTINCT org_id FROM incident WHERE incident_id IN ({marks})", **{f"i{n}": value for n, value in enumerate(ids)})
    return {row["org_id"] for row in rows}


def _describe(manager, gym_id: str, seed_id: str | None = None) -> dict:
    return context_service._work(SimpleNamespace(envs=manager), PACKAGES[gym_id], seed_id, context_service._describe)


# --------------------------------------------------------------------------- the contract
def test_a_user_without_context_values_is_stored_exactly_as_before() -> None:
    assert ActingPrincipal(user_ref="users:1").model_dump() == {"user_ref": "users:1", "role": None, "fallback_query": None}
    assert ActingPrincipal(user_ref="users:1", context={}).model_dump() == {"user_ref": "users:1", "role": None, "fallback_query": None}
    assert ActingPrincipal(user_ref="users:1", context={"org_id": "b"}).model_dump()["context"] == {"org_id": "b"}
    with pytest.raises(ValidationError):
        ActingPrincipal(user_ref="users:1", context={"org id; DROP": "b"})


# --------------------------------------------------------------------------- what every gym takes from the acting user
def test_what_each_gym_takes_from_the_acting_user() -> None:
    itsm = context_spec(PACKAGES["itsm"])
    assert itsm["scope"]["column"] == "org_id" and itsm["scope"]["field"] == "org_id"
    assert [(f["field"], f["restricts_records"]) for f in itsm["fields"]] == [("org_id", True)]

    hr = context_spec(PACKAGES["hr"])
    assert hr["scope"] is None
    assert [(f["field"], f["restricts_records"], f["new_record_tools"]) for f in hr["fields"]] == [("org_id", False, 21)]

    jibble = context_spec(PACKAGES["jibble"])
    assert [(f["field"], f["restricts_records"], f["new_record_tools"]) for f in jibble["fields"]] == [("organizationId", False, 9)]

    # Only the ITSM gym limits which records can be read; the gyms written as code declare roles instead.
    assert [gym_id for gym_id in GYM_IDS if context_spec(PACKAGES[gym_id])["scope"]] == ["itsm"]
    for gym_id in ("crm", "ecommerce", "helpdesk", "messaging", "projects"):
        spec = context_spec(PACKAGES[gym_id])
        assert not spec["declarative"] and not spec["fields"] and spec["roles"]


@pytest.mark.parametrize(("gym_id", "seed_id"), seed_params(), ids=lambda value: str(value))
def test_every_seed_database_describes_its_context(gym_id: str, seed_id: str, session_manager) -> None:
    found = _describe(session_manager, gym_id, seed_id)
    assert "error" not in found["default"], found["default"]
    assert found["user_count"] > 0
    assert found["default"]["user_ref"].startswith(found["principal_table"] + ":")
    for field in found["fields"]:
        assert field["values"], f"no values for {field['field']}"
        # Whatever the default user's value is, it is one of the values on offer.
        assert found["default"]["context"][field["field"]] in [item["value"] for item in field["values"]]
    listed = context_service._work(SimpleNamespace(envs=session_manager), PACKAGES[gym_id], seed_id, lambda seed: context_service._users(seed, "", None, None, 5, 0))
    assert listed["total"] == found["user_count"] and listed["items"]
    # No secret of a user leaves the database, whatever the gym calls the column.
    assert not any(context_service._SECRET.search(key) for item in listed["items"] for key in item)


# --------------------------------------------------------------------------- ITSM: the organisation decides what is reachable
def test_itsm_shows_one_organisation_and_the_context_chooses_which(manager) -> None:
    found = _describe(manager, "itsm")
    home = found["default"]["context"]["org_id"]
    assert home == "05fa9660fab24bf593929499c69f7194"
    assert len(found["fields"][0]["values"]) == 5
    visibility = found["default"]["visibility"]
    assert 0 < visibility["visible"] < visibility["total"]  # about a fifth of the scoped records
    other = next(item["value"] for item in found["fields"][0]["values"] if item["value"] != home)

    env = manager.create("itsm", kind="test")
    try:
        env.reset(seed=0, episode_config=EpisodeConfig())
        assert _incident_orgs(env) == {home}

        # The same user, acting inside another organisation.
        env.reset(seed=0, episode_config=EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref=found["default"]["user_ref"], context={"org_id": other})))
        assert _incident_orgs(env) == {other}
        assert env.principal.user_ref == found["default"]["user_ref"] and env.principal.record["org_id"] == other

        # A user of that organisation.
        users = context_service._work(SimpleNamespace(envs=manager), PACKAGES["itsm"], None, lambda seed: context_service._users(seed, "", "org_id", other, 5, 0))
        assert users["total"] == 60 and all(item["context"]["org_id"] == other for item in users["items"])
        env.reset(seed=0, episode_config=EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref=users["items"][0]["user_ref"])))
        assert _incident_orgs(env) == {other}

        with pytest.raises(EpisodeConfigError, match="not a column"):
            env.reset(seed=0, episode_config=EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref=found["default"]["user_ref"], context={"tenant": other})))
    finally:
        env.close()
        manager.delete(env.instance_id)


def test_the_preview_counts_what_a_context_can_reach(manager) -> None:
    platform = SimpleNamespace(envs=manager)
    found = _describe(manager, "itsm")
    home, user = found["default"]["context"]["org_id"], found["default"]["user_ref"]
    by_org = {item["value"]: item["records"] for item in found["fields"][0]["values"]}
    for org in by_org:
        chosen = ActingPrincipal(user_ref=user, context={"org_id": org})
        seen = context_service._work(platform, PACKAGES["itsm"], None, lambda seed, chosen=chosen: context_service._preview(seed, chosen))
        assert seen["ok"] and seen["principal"]["context"]["org_id"] == org
        assert seen["replaced"] == ([] if org == home else ["org_id"])
        incidents = next(item for item in seen["visibility"]["tables"] if item["table"] == "incident")
        direct = manager_count(manager, "itsm", "SELECT COUNT(*) FROM incident WHERE org_id = :o", o=org)
        assert incidents["visible"] == direct and incidents["total"] == 500
    missing = context_service._work(platform, PACKAGES["itsm"], None, lambda seed: context_service._preview(seed, ActingPrincipal(user_ref="users:nobody")))
    assert missing == {"ok": False, "error": "acting principal 'users:nobody' was not found in the initial state"}
    # A gym without a record scope has nothing to count.
    assert _describe(manager, "hr")["default"]["visibility"] is None


def manager_count(manager, gym_id: str, sql: str, **params) -> int:
    from rlgym_envruntime import open_sqlite

    handle = open_sqlite(manager.template_path(PACKAGES[gym_id]), read_only=True)
    try:
        return int(handle.db.scalar(sql, **params))
    finally:
        handle.close()


# --------------------------------------------------------------------------- the default of a seed database
def test_a_configured_context_is_the_default_of_its_seed_database_only(manager) -> None:
    package = PACKAGES["itsm"]
    before = _describe(manager, "itsm", ITSM_OTHER_SEED)
    # The gym's own default user is not in this database: the fallback query chose somebody.
    assert before["default"]["source"] == "fallback" and before["configured"] is None
    target = next(item for item in before["fields"][0]["values"] if item["value"] != before["default"]["context"]["org_id"])
    users = context_service._work(SimpleNamespace(envs=manager), package, ITSM_OTHER_SEED, lambda seed: context_service._users(seed, "", "org_id", target["value"], 1, 0))
    chosen = ActingPrincipal(user_ref=users["items"][0]["user_ref"])

    manager.seeds.set_context_default(package, ITSM_OTHER_SEED, chosen)
    after = _describe(manager, "itsm", ITSM_OTHER_SEED)
    assert after["default"]["user_ref"] == chosen.user_ref and after["default"]["source"] == "configured"
    assert after["configured"] == {"user_ref": chosen.user_ref, "role": None}
    # The gym's default database is untouched.
    assert _describe(manager, "itsm")["default"]["source"] == "gym"

    env = manager.create("itsm", kind="test")
    try:
        env.reset(seed=0, initial_state=InitialStateRef(type="seed_database", seed_id=ITSM_OTHER_SEED), episode_config=EpisodeConfig())
        assert env.principal.user_ref == chosen.user_ref
        assert _incident_orgs(env) == {target["value"]}
        # What an episode chooses itself still wins.
        env.reset(
            seed=0,
            initial_state=InitialStateRef(type="seed_database", seed_id=ITSM_OTHER_SEED),
            episode_config=EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref=before["default"]["user_ref"])),
        )
        assert env.principal.user_ref == before["default"]["user_ref"]
    finally:
        env.close()
        manager.delete(env.instance_id)

    manager.seeds.set_context_default(package, ITSM_OTHER_SEED, None)
    assert _describe(manager, "itsm", ITSM_OTHER_SEED)["default"]["user_ref"] == before["default"]["user_ref"]


def test_new_records_get_the_organisation_of_the_context(manager) -> None:
    """HR does not limit what is read, but a record created there belongs to the acting organisation."""
    found = _describe(manager, "hr")
    field = found["fields"][0]
    assert field["field"] == "org_id" and not field["restricts_records"] and field["new_record_tools"] == 21
    other = next(item["value"] for item in field["values"] if item["value"] != found["default"]["context"]["org_id"])
    env = manager.create("hr", kind="test")
    try:
        # Given as text, as a form sends it: the value is stored as the number the column holds.
        env.reset(seed=0, episode_config=EpisodeConfig(acting_principal_override=ActingPrincipal(user_ref=found["default"]["user_ref"], context={"org_id": str(other)})))
        assert env.principal.record["org_id"] == other
        result = env.step({"tool_name": "add_new_topic_category", "arguments": {"name": "Context check", "coe_type": "HRIT", "active": True}})
        assert json.loads(result.observation.text)["ok"], result.observation.text
        assert env.db.scalar("SELECT org_id FROM topic_category WHERE name = 'Context check'") == other
    finally:
        env.close()
        manager.delete(env.instance_id)
