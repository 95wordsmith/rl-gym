"""Authentication, sessions, API keys, CSRF protection, rate limits and response hardening."""

from __future__ import annotations

import pytest
from platform_fixtures import ACCOUNTS

EMAIL, PASSWORD = ACCOUNTS["researcher"]


async def test_health_needs_no_authentication(anon):
    response = await anon.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    ready = await anon.get("/api/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] is True


@pytest.mark.parametrize(
    "path",
    ["/api/auth/me", "/api/gyms", "/api/tools", "/api/tasks", "/api/runs", "/api/models", "/api/batches", "/api/databases", "/api/snapshots",
     "/api/dashboard", "/api/analytics", "/api/settings", "/api/users", "/api/audit", "/api/system/status", "/api/envs", "/envs", "/api/exports/training"],
)
async def test_every_data_endpoint_requires_authentication(anon, path):
    response = await anon.get(path)
    assert response.status_code == 401, path
    body = response.json()
    assert body["error"]["code"] == "UNAUTHORIZED"
    assert body["error"]["request_id"]


async def test_login_sets_an_http_only_cookie_and_never_returns_the_token(anon):
    response = await anon.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert "rlgym_session=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    token = response.cookies["rlgym_session"]
    assert token not in response.text
    body = response.json()
    assert body["user"]["email"] == EMAIL and body["user"]["role"] == "researcher"
    assert "password" not in response.text.lower().replace("password_changed", "")
    me = await anon.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["capabilities"] == ["read", "write"]


async def test_wrong_password_and_unknown_user_are_indistinguishable(anon, admin):
    wrong = await anon.post("/api/auth/login", json={"email": EMAIL, "password": "not-the-password"})
    unknown = await anon.post("/api/auth/login", json={"email": "nobody@example.test", "password": "not-the-password"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    audit = (await admin.get("/api/audit", params={"action": "auth.login_failed"})).json()
    assert {entry["actor_email"] for entry in audit["items"]} >= {EMAIL, "nobody@example.test"}


async def test_logout_clears_the_session(researcher):
    assert (await researcher.get("/api/auth/me")).status_code == 200
    assert (await researcher.post("/api/auth/logout")).status_code == 200
    assert (await researcher.get("/api/auth/me")).status_code == 401


async def test_tampered_or_foreign_tokens_are_rejected(anon):
    response = await anon.get("/api/auth/me", headers={"Authorization": "Bearer not.a.token"})
    assert response.status_code == 401
    anon.cookies.set("rlgym_session", "eyJhbGciOiJIUzI1NiJ9.e30.invalid")
    assert (await anon.get("/api/auth/me")).status_code == 401


async def test_deactivated_user_loses_access_immediately(admin, client_factory):
    viewer = await client_factory("viewer")
    viewer_id = (await viewer.get("/api/auth/me")).json()["user"]["id"]
    assert (await admin.patch(f"/api/users/{viewer_id}", json={"is_active": False})).status_code == 200
    assert (await viewer.get("/api/gyms")).status_code == 401


async def test_cross_site_requests_with_the_session_cookie_are_blocked(researcher):
    blocked = await researcher.post("/api/auth/api-keys", json={"name": "x"}, headers={"Origin": "https://evil.example"})
    assert blocked.status_code == 403
    allowed = await researcher.post("/api/auth/api-keys", json={"name": "x"}, headers={"Origin": "http://localhost:3000"})
    assert allowed.status_code == 201


async def test_api_key_lifecycle(researcher, anon):
    created = await researcher.post("/api/auth/api-keys", json={"name": "trainer", "expires_in_days": 30})
    assert created.status_code == 201
    secret = created.json()["secret"]
    assert secret.startswith("rlg_")
    key_id = created.json()["key"]["id"]

    listed = await researcher.get("/api/auth/api-keys")
    assert secret not in listed.text  # only the prefix is ever shown again
    assert listed.json()["items"][0]["prefix"] == "_".join(secret.split("_")[:2])

    for headers in ({"Authorization": f"Bearer {secret}"}, {"X-API-Key": secret}):
        me = await anon.get("/api/auth/me", headers=headers)
        assert me.status_code == 200 and me.json()["auth_method"] == "api_key"
    assert (await anon.get("/api/auth/me", headers={"X-API-Key": secret[:-2] + "zz"})).status_code == 401

    assert (await researcher.delete(f"/api/auth/api-keys/{key_id}")).status_code == 200
    assert (await anon.get("/api/auth/me", headers={"X-API-Key": secret})).status_code == 401


async def test_password_change_requires_the_current_password(client_factory, anon):
    viewer = await client_factory("viewer")
    email, password = ACCOUNTS["viewer"]
    bad = await viewer.post("/api/auth/password", json={"current_password": "wrong", "new_password": "a-brand-new-password-9"})
    assert bad.status_code == 422
    weak = await viewer.post("/api/auth/password", json={"current_password": password, "new_password": "short"})
    assert weak.status_code == 422
    ok = await viewer.post("/api/auth/password", json={"current_password": password, "new_password": "a-brand-new-password-9"})
    assert ok.status_code == 200
    assert (await anon.post("/api/auth/login", json={"email": email, "password": password})).status_code == 401
    assert (await anon.post("/api/auth/login", json={"email": email, "password": "a-brand-new-password-9"})).status_code == 200


async def test_responses_carry_security_headers_and_request_ids(researcher):
    response = await researcher.get("/api/gyms", headers={"X-Request-ID": "trace-123"})
    assert response.headers["x-request-id"] == "trace-123"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"


async def test_unknown_fields_and_malformed_bodies_get_a_structured_422(researcher):
    response = await researcher.post("/api/runs", json={"task_id": "x", "model_id": "y", "surprise": 1})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR" and error["details"]["fields"]


async def test_oversized_json_bodies_are_rejected(researcher):
    response = await researcher.post("/api/tasks/preview", content=b"{" + b" " * (5 * 1024 * 1024) + b"}", headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


class TestRateLimits:
    @pytest.fixture
    def settings_overrides(self):
        return {"auth_rate_limit_per_minute": 3, "expensive_rate_limit_per_minute": 2}

    @pytest.fixture(autouse=True)
    def frozen_window(self, platform):
        # Limits use fixed one-minute windows; pin the clock so a test cannot straddle a window boundary.
        platform.limiter._clock = lambda: 1_800_000_030.0

    async def test_login_attempts_are_rate_limited(self, anon):
        statuses = [(await anon.post("/api/auth/login", json={"email": EMAIL, "password": "wrong-password"})).status_code for _ in range(5)]
        assert statuses[:3] == [401, 401, 401] and statuses[3:] == [429, 429]
        limited = await anon.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) >= 1

    async def test_expensive_endpoints_are_rate_limited_per_user(self, client_factory):
        researcher = await client_factory("researcher")
        statuses = [(await researcher.post("/api/runs", json={"task_id": "missing", "model_id": "missing"})).status_code for _ in range(4)]
        assert statuses[:2] == [404, 404] and statuses[2:] == [429, 429]


async def test_a_first_administrator_whose_password_breaks_the_rules_does_not_stop_the_start(platform, caplog):
    """A too-short RLGYM_ADMIN_PASSWORD is reported with what to do; it must not put the service in a restart loop."""
    from rlgym_platform.bootstrap import ensure_admin
    from rlgym_platform.platform_mgmt import users

    platform.settings.admin_email = "first.admin@example.test"
    platform.settings.admin_password = "x" * 11  # one short of the minimum
    with caplog.at_level("ERROR"):
        assert await ensure_admin(platform) is None
    assert "was NOT created" in caplog.text and "at least 12 characters" in caplog.text and "create-admin" in caplog.text
    async with platform.session() as session:
        assert await users.find_by_email(session, "first.admin@example.test") is None

    platform.settings.admin_password = "x" * 12
    assert await ensure_admin(platform) == "first.admin@example.test"
    assert await ensure_admin(platform) is None  # idempotent: the account exists, nothing is created or changed
