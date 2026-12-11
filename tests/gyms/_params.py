"""Collection-time discovery of built-in gyms, their tool cases and oracle tasks."""

from __future__ import annotations

from pathlib import Path

from rlgym_envruntime import GymRegistry

GYMS_DIR = Path(__file__).resolve().parents[2] / "packages" / "gyms"
REGISTRY = GymRegistry(GYMS_DIR, None)
PACKAGES = {package.id: package for package in REGISTRY.list()}
GYM_IDS = sorted(PACKAGES)

#: The five gyms the platform must ship (spec §8).
REQUIRED_GYMS = ["messaging", "crm", "projects", "ecommerce", "helpdesk"]


def tool_case_params() -> list[tuple[str, str]]:
    return [(gym_id, case.get("id", f"case-{index}")) for gym_id in GYM_IDS for index, case in enumerate(PACKAGES[gym_id].tool_cases())]


def oracle_task_params() -> list[tuple[str, str]]:
    return [(gym_id, task.id or task.name) for gym_id in GYM_IDS for task in PACKAGES[gym_id].oracle_tasks()]
