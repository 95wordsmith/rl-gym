#!/usr/bin/env python3
"""Hermetic backend for the UI end-to-end tests.

Starts the real API on an isolated, throwaway platform: a temporary data directory, SQLite metadata, the
in-process job queue and the scripted (oracle-replay) provider — the same set-up as the API test-suite, with
its fixture accounts (``tests/platform_fixtures.py``). It never touches a real deployment or its accounts, and
no model is called.

    uv run python scripts/e2e_server.py            # API on http://localhost:8010 for a UI on http://localhost:3100

The fixture accounts are written to ``apps/web/e2e/.accounts.json`` and a seed file that fits the Helpdesk gym
(its own data without the knowledge base) to ``apps/web/e2e/.seed-helpdesk.sql`` - both git-ignored - for the
Playwright tests.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import platform_fixtures as fixtures  # noqa: E402
from rlgym_api.app import create_app  # noqa: E402


def main() -> None:
    port = int(os.environ.get("E2E_API_PORT", "8010"))
    web_origin = os.environ.get("E2E_WEB_ORIGIN", "http://localhost:3100")
    golden = fixtures.ensure_golden()
    workdir = Path(tempfile.mkdtemp(prefix="rlgym-e2e-"))
    shutil.copytree(golden / "data", workdir / "data")
    settings = fixtures.make_settings(workdir / "data", golden / "gyms", cors_origins=web_origin, log_level="WARNING")

    accounts = {role: {"email": email, "password": password} for role, (email, password) in fixtures.ACCOUNTS.items()}
    target = ROOT / "apps" / "web" / "e2e" / ".accounts.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(accounts, indent=2), encoding="utf-8")
    (template,) = (workdir / "data" / "templates" / "helpdesk").glob("*.sqlite")
    (target.parent / ".seed-helpdesk.sql").write_text(fixtures.sql_dump(template, skip=("kb_articles",)), encoding="utf-8")

    print(f"[e2e] isolated test platform in {workdir} · API http://localhost:{port} · UI origin {web_origin}", flush=True)
    try:
        uvicorn.run(create_app(settings), host="127.0.0.1", port=port, log_level="warning")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    main()
