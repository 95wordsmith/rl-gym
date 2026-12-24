"""Fixtures for API / platform integration tests.

Hermetic: no Postgres, Redis, Docker or model provider. Each test gets its own platform (SQLite metadata
database, in-process job queue, in-memory event bus) started from a *golden* data directory that was
bootstrapped once: Helpdesk registered, its oracle tasks validated, three users created. The scripted oracle
replay provider stands in for a model and is labelled as such in every response.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import shutil
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from rlgym_api.app import create_app
from rlgym_platform.bootstrap import bootstrap
from rlgym_platform.config import Settings
from rlgym_platform.context import PlatformContext
from rlgym_platform.platform_mgmt import users

REPO_ROOT = Path(__file__).resolve().parents[1]
HELPDESK = REPO_ROOT / "packages" / "gyms" / "helpdesk"
#: Everything the golden data directory is derived from: a change to any of it rebuilds the cache.
SOURCE_ROOTS = [REPO_ROOT / "packages" / name for name in ("core", "sdk", "toolexec", "envruntime", "evaluation", "providers", "agent", "platformsvc")]

#: Test accounts (created in the golden database; these are not real credentials).
ACCOUNTS = {
    "admin": ("admin@example.test", "admin-password-for-tests-1"),
    "researcher": ("researcher@example.test", "researcher-password-for-tests-1"),
    "viewer": ("viewer@example.test", "viewer-password-for-tests-1"),
    # The two roles for writing and reviewing training data, and a second annotator to tell "mine" from "theirs".
    "annotator": ("annotator@example.test", "annotator-password-for-tests-1"),
    "annotator2": ("annotator2@example.test", "annotator2-password-for-tests-1"),
    # Not "reviewer@…": that address would contain "viewer@example.test", which existing tests look for on a page.
    "reviewer": ("reviews@example.test", "reviewer-password-for-tests-1"),
}
_SECRET_KEY = "test-secret-key-" + "0" * 32
#: Deterministic (not secret): the same key in every test process, so cached data stays readable.
_ENCRYPTION_KEY = base64.urlsafe_b64encode(hashlib.sha256(b"rlgym-test-encryption-key").digest()).decode()

EASY_TASK = "helpdesk.easy_raise_priority"
MEDIUM_TASK = "helpdesk.medium_close_duplicate"


def make_settings(data_dir: Path, gyms_dir: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "env": "test",
        "database_url": "",
        "data_dir": data_dir,
        "builtin_gyms_dir": gyms_dir,
        "examples_dir": REPO_ROOT / "examples",
        "queue_backend": "inline",
        "event_backend": "memory",
        "secret_key": _SECRET_KEY,
        "encryption_key": _ENCRYPTION_KEY,
        "admin_email": "",
        "admin_password": "",
        "sandbox_runner_url": "",
        "sandbox_local_docker": False,
        "auth_rate_limit_per_minute": 100_000,
        "expensive_rate_limit_per_minute": 100_000,
        "cors_origins": "http://localhost:3000",
        "log_json": False,
        "log_level": "WARNING",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _tree_hash(root: Path, pattern: str) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob(pattern)):
        if "__pycache__" in path.parts or not path.is_file():
            continue
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


async def _build_golden(root: Path) -> None:
    shutil.copytree(HELPDESK, root / "gyms" / "helpdesk", ignore=shutil.ignore_patterns("__pycache__"))
    platform = await PlatformContext.create(make_settings(root / "data", root / "gyms"))
    try:
        summary = await bootstrap(platform, validate_tasks=True)
        assert not summary["gyms"]["load_errors"], summary["gyms"]["load_errors"]
        await platform.queue.join(timeout=900)
        assert not platform.queue.failures, platform.queue.failures
        async with platform.session() as session:
            for role, (email, password) in ACCOUNTS.items():
                await users.create_user(session, email=email, password=password, name=role.title(), role=role.rstrip("0123456789"))
    finally:
        await platform.close()


def ensure_golden() -> Path:
    """A bootstrapped data directory, cached between test sessions and shared by xdist workers.

    The cache key covers the Helpdesk package and the Python source of every backend package, so a change to
    any of them rebuilds it (a stale cache would, for example, hold validation results for an old package hash).
    """
    parts = [_tree_hash(HELPDESK, "*"), *(_tree_hash(root, "*.py") for root in SOURCE_ROOTS), ",".join(f"{name}:{account[0]}" for name, account in sorted(ACCOUNTS.items()))]
    key = hashlib.sha256("".join(parts).encode()).hexdigest()[:16]
    cache = REPO_ROOT / ".pytest_cache" / "rlgym"
    root = cache / f"golden-{key}"
    if not (root / "READY").is_file():
        cache.mkdir(parents=True, exist_ok=True)
        staging = cache / f"golden-{key}.{uuid.uuid4().hex}.tmp"
        try:
            asyncio.run(_build_golden(staging))
            (staging / "READY").write_text("ok", encoding="utf-8")
            _publish(staging, root)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        day_ago = time.time() - 24 * 3600
        for stale in cache.glob("golden-*"):
            # Only old ones: a session of another checkout state may be running on its own cache right now.
            if stale != root and stale.is_dir() and stale.stat().st_mtime < day_ago:
                shutil.rmtree(stale, ignore_errors=True)
    return root


def _publish(staging: Path, root: Path) -> None:
    """Move a finished build into place; a worker that finished first is as good as our own.

    Windows refuses to rename a directory while anything still has a file in it open (a virus scanner
    looking at the fresh database, a handle the process has not released yet), so keep trying for a while.
    """
    deadline = time.monotonic() + 60
    while True:
        try:
            staging.rename(root)  # atomic
            return
        except OSError:
            if (root / "READY").is_file():
                return
            if time.monotonic() > deadline:
                raise
            time.sleep(0.5)


@pytest.fixture(scope="session")
def golden() -> Path:
    return ensure_golden()


@pytest.fixture
def settings_overrides() -> dict[str, Any]:
    """Override in a test module to change settings for its platform."""
    return {}


@pytest.fixture
async def platform(golden: Path, tmp_path: Path, settings_overrides: dict[str, Any]) -> AsyncIterator[PlatformContext]:
    data = tmp_path / "data"
    shutil.copytree(golden / "data", data)
    context = await PlatformContext.create(make_settings(data, golden / "gyms", **settings_overrides))
    try:
        yield context
    finally:
        await context.close()


@pytest.fixture
def app(platform: PlatformContext) -> Any:
    return create_app(platform.settings, platform=platform)


ClientFactory = Callable[..., Awaitable[httpx.AsyncClient]]


@pytest.fixture
async def client_factory(app: Any) -> AsyncIterator[ClientFactory]:
    """``await client_factory("researcher")`` → a signed-in client; ``await client_factory(None)`` → anonymous."""
    opened: list[httpx.AsyncClient] = []

    async def factory(role: str | None = None, **kwargs: Any) -> httpx.AsyncClient:
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver", **kwargs)
        opened.append(client)
        if role is not None:
            email, password = ACCOUNTS[role]
            response = await client.post("/api/auth/login", json={"email": email, "password": password})
            assert response.status_code == 200, response.text
        return client

    yield factory
    for client in opened:
        await client.aclose()


@pytest.fixture
async def anon(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory(None)


@pytest.fixture
async def admin(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory("admin")


@pytest.fixture
async def researcher(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory("researcher")


@pytest.fixture
async def viewer(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory("viewer")


@pytest.fixture
async def annotator(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory("annotator")


@pytest.fixture
async def annotator2(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory("annotator2")


@pytest.fixture
async def reviewer(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory("reviewer")


@pytest.fixture
async def scripted_model_id(researcher: httpx.AsyncClient) -> str:
    models = (await researcher.get("/api/models")).json()["items"]
    return next(model["id"] for model in models if model["is_scripted"])


async def drain(platform: PlatformContext, timeout: float = 120.0) -> None:
    """Wait for every queued job (runs, batches, validations) and fail the test if one crashed."""
    await platform.queue.join(timeout=timeout)
    assert not platform.queue.failures, platform.queue.failures


def parse_sse(text: str) -> list[dict[str, Any]]:
    """Parse an SSE body into ``[{"event", "id", "data"}]`` (comments are skipped)."""
    import json

    events: list[dict[str, Any]] = []
    for block in text.split("\n\n"):
        item: dict[str, Any] = {}
        for line in block.splitlines():
            if line.startswith(":") or not line.strip():
                continue
            field, _, value = line.partition(": ")
            if field == "data":
                item["data"] = json.loads(value)
            elif field in ("event", "id", "retry"):
                item[field] = value
        if "event" in item or "data" in item:
            events.append(item)
    return events


# --------------------------------------------------------------------------- seed files for upload tests
def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, bytes):
        return f"X'{value.hex()}'"
    return "'" + str(value).replace("'", "''") + "'"


def sql_dump(path: Path, *, skip: tuple[str, ...] = ()) -> str:
    """``INSERT`` statements for every row of every gym table of the database at ``path`` (a seed file)."""
    import sqlite3

    from rlgym_envruntime import is_internal

    lines: list[str] = []
    conn = sqlite3.connect(path)
    try:
        tables = [name for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        for table in tables:
            if is_internal(table) or table in skip:
                continue
            columns = [row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')]
            names = ", ".join(f'"{column}"' for column in columns)
            for row in conn.execute(f'SELECT {names} FROM "{table}"'):
                lines.append(f'INSERT INTO "{table}" ({names}) VALUES ({", ".join(sql_literal(value) for value in row)});')
    finally:
        conn.close()
    return "\n".join(lines) + "\n"
