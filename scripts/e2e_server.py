#!/usr/bin/env python3
"""Hermetic backend for the UI end-to-end tests.

Starts the real API on an isolated, throwaway platform: a temporary data directory, SQLite metadata, the
in-process job queue and the scripted (oracle-replay) provider — the same set-up as the API test-suite, with
its fixture accounts (``tests/platform_fixtures.py``). It never touches a real deployment or its accounts, and
no real model is called: for chat sessions and reviews there is a stand-in on a local port that follows a few
fixed rules (``tests/stub_model.py``). It is listed as "Stand-in model (tests)".

    uv run python scripts/e2e_server.py            # API on http://localhost:8010 for a UI on http://localhost:3100

The fixture accounts are written to ``apps/web/e2e/.accounts.json`` and a seed file that fits the Helpdesk gym
(its own data without the knowledge base) to ``apps/web/e2e/.seed-helpdesk.sql`` - both git-ignored - for the
Playwright tests.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import platform_fixtures as fixtures  # noqa: E402
from rlgym_api.app import create_app  # noqa: E402
from rlgym_platform.config import Settings  # noqa: E402
from rlgym_platform.context import PlatformContext  # noqa: E402
from rlgym_platform.model_mgmt import service as models  # noqa: E402
from stub_model import StubModel, helpdesk_brain, stub_model_body  # noqa: E402


async def register_stand_in(settings: Settings, stub: StubModel) -> None:
    platform = await PlatformContext.create(settings)
    try:
        async with platform.session() as session:
            await models.create_model(session, platform.box, stub_model_body(stub), None)
    finally:
        await platform.close()


def remove_leftovers() -> None:
    """Playwright ends this process without warning, so an earlier run may have left its folder behind."""
    for folder in Path(tempfile.gettempdir()).glob("rlgym-e2e-*"):
        if time.time() - folder.stat().st_mtime > 3600:
            shutil.rmtree(folder, ignore_errors=True)


def main() -> None:
    port = int(os.environ.get("E2E_API_PORT", "8010"))
    web_origin = os.environ.get("E2E_WEB_ORIGIN", "http://localhost:3100")
    golden = fixtures.ensure_golden()
    remove_leftovers()
    workdir = Path(tempfile.mkdtemp(prefix="rlgym-e2e-"))
    shutil.copytree(golden / "data", workdir / "data")
    gyms_dir = golden / "gyms"
    extra = [name.strip() for name in os.environ.get("E2E_EXTRA_GYMS", "").split(",") if name.strip()]
    if extra:
        # Opt-in: built-in gyms next to Helpdesk (for example ITSM, whose tools only show one organisation).
        gyms_dir = workdir / "gyms"
        shutil.copytree(golden / "gyms", gyms_dir)
        for name in extra:
            shutil.copytree(ROOT / "packages" / "gyms" / name, gyms_dir / name, ignore=shutil.ignore_patterns("__pycache__"))
    settings = fixtures.make_settings(workdir / "data", gyms_dir, cors_origins=web_origin, log_level="WARNING")

    accounts = {role: {"email": email, "password": password} for role, (email, password) in fixtures.ACCOUNTS.items()}
    target = ROOT / "apps" / "web" / "e2e" / ".accounts.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(accounts, indent=2), encoding="utf-8")
    (template,) = (workdir / "data" / "templates" / "helpdesk").glob("*.sqlite")
    (target.parent / ".seed-helpdesk.sql").write_text(fixtures.sql_dump(template, skip=("kb_articles",)), encoding="utf-8")

    print(f"[e2e] isolated test platform in {workdir} · API http://localhost:{port} · UI origin {web_origin}", flush=True)
    try:
        with StubModel(helpdesk_brain) as stub:
            asyncio.run(register_stand_in(settings, stub))
            uvicorn.run(create_app(settings), host="127.0.0.1", port=port, log_level="warning")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    main()
