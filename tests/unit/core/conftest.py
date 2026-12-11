"""Fixtures for the contract (``rlgym_core``) tests: real gym files as test data."""

from __future__ import annotations

import json
from typing import Any

import pytest
from core_samples import FAULTY_DIR, HELPDESK_DIR, read_json


@pytest.fixture(scope="session")
def helpdesk_manifest_data() -> dict[str, Any]:
    return read_json(HELPDESK_DIR / "gym.json")


@pytest.fixture(scope="session")
def faulty_manifest_data() -> dict[str, Any]:
    return read_json(FAULTY_DIR / "gym.json")


@pytest.fixture()
def manifest_data(faulty_manifest_data: dict[str, Any]) -> dict[str, Any]:
    """A fresh deep copy of a valid manifest that a test may doctor."""
    return json.loads(json.dumps(faulty_manifest_data))


@pytest.fixture(scope="session")
def helpdesk_tools_data() -> dict[str, Any]:
    return read_json(HELPDESK_DIR / "tools" / "tools.json")


@pytest.fixture(scope="session")
def faulty_tools_data() -> dict[str, Any]:
    return read_json(FAULTY_DIR / "tools" / "tools.json")


@pytest.fixture()
def task_data() -> dict[str, Any]:
    """A fresh copy of a real, valid oracle task that a test may doctor."""
    return read_json(HELPDESK_DIR / "tests" / "oracle_tasks" / "easy_raise_priority.json")
