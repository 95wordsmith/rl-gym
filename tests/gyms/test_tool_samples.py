"""Ready-made arguments (D-66): every tool of every gym offers a correct call, and looking one up changes nothing."""

from __future__ import annotations

import json
import re

import pytest
from rlgym_core import EpisodeConfig
from rlgym_envruntime import environment_samples

from ._params import GYM_IDS, PACKAGES

#: Columns that hold credentials in the gyms' databases. Their values must never be offered as an argument.
SECRET_COLUMN = re.compile(r"(?i)(password_hash|static_?token|nfc_?token|payment_token|reset_token|client_secret|access_token|api_key|^secret$|^nonce$)")


def _secret_values(env) -> set[str]:
    values: set[str] = set()
    for table in [row["name"] for row in env.db.query("SELECT name FROM sqlite_master WHERE type = 'table'")]:
        columns = [row["name"] for row in env.db.query(f'PRAGMA table_info("{table}")')]
        for column in filter(SECRET_COLUMN.search, columns):
            values |= {str(row["v"]) for row in env.db.query(f'SELECT "{column}" AS v FROM "{table}" WHERE "{column}" IS NOT NULL')}
    return {value for value in values if len(value) >= 8}


@pytest.mark.parametrize("gym_id", GYM_IDS)
def test_every_tool_comes_with_a_correct_call(gym_id: str, session_manager) -> None:
    package = PACKAGES[gym_id]
    env = session_manager.create(gym_id, kind="test")
    problems: list[str] = []
    refused = 0
    try:
        env.reset(seed=0, episode_config=EpisodeConfig())
        before, secrets = env.state_snapshot().snapshot_hash, _secret_values(env)
        for tool in package.registry.names():
            result = environment_samples(env, tool)
            first = result["samples"][0]
            if package.registry.validate_input(tool, first["arguments"]) and not first["before"]:
                problems.append(f"{tool}: the first sample does not fit the schema")
            if not (first["works"] or first["before"] or first["note"].startswith("Refused as it stands: ")):
                problems.append(f"{tool}: the first sample was refused and nothing explains why")
            refused += first["works"] is False
            if not first["arguments"] and (package.registry.input_schema(tool) or {}).get("properties"):
                problems.append(f"{tool}: the first sample is empty although the tool has parameters")
            text = json.dumps(result, default=str)
            problems += [f"{tool}: a sample contains a stored credential" for secret in secrets if secret in text]
        assert env.state_snapshot().snapshot_hash == before, "looking up samples changed the database"
        assert env.status.step_index == 0
    finally:
        env.close()
        session_manager.delete(env.instance_id)
    assert problems == []
    assert refused <= 3, "a ready-made call should work for almost every tool"
