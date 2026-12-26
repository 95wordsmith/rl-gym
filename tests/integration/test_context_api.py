"""The context of a gym over HTTP: what the tools take from the acting user, choosing it, and the default of a database."""

from __future__ import annotations

from platform_fixtures import EASY_TASK, drain

DEFAULT_AGENT = "support_agents:agent_007"


async def test_reading_the_context_of_a_gym(viewer, annotator, anon):
    assert (await anon.get("/api/gyms/helpdesk/context")).status_code == 401
    # An annotator writes on a copy of the data and must not look into the gym's databases.
    for path in ("/api/gyms/helpdesk/context", "/api/gyms/helpdesk/context/users"):
        assert (await annotator.get(path)).status_code == 403
    assert (await annotator.post("/api/gyms/helpdesk/context/preview", json={})).status_code == 403

    found = (await viewer.get("/api/gyms/helpdesk/context")).json()
    assert found["principal_table"] == "support_agents" and found["key_column"] == "id" and found["user_count"] > 5
    # Helpdesk's tools are code: no record scope and no context fields, but roles.
    assert found["declarative"] is False and found["scope"] is None and found["fields"] == []
    assert sorted(found["roles"]) == ["admin", "light_agent", "tier1_agent", "tier2_agent"]
    assert found["default"]["user_ref"] == DEFAULT_AGENT and found["default"]["source"] == "gym" and found["default"]["visibility"] is None
    assert found["configured"] is None and found["gym_default"]["user_ref"] == DEFAULT_AGENT
    assert (await viewer.get("/api/gyms/helpdesk/context", params={"seed_id": "nope"})).status_code == 404
    assert (await viewer.get("/api/gyms/nope/context")).status_code == 404

    users = (await viewer.get("/api/gyms/helpdesk/context/users", params={"limit": 3})).json()
    assert users["total"] == found["user_count"] and len(users["items"]) == 3
    assert set(users["items"][0]) == {"user_ref", "id", "name", "email", "role", "active", "status", "context"}
    one = (await viewer.get("/api/gyms/helpdesk/context/users", params={"q": "agent_007"})).json()
    assert [item["user_ref"] for item in one["items"]] == [DEFAULT_AGENT]
    assert (await viewer.get("/api/gyms/helpdesk/context/users", params={"field": "password", "value": "x"})).status_code == 422


async def test_previewing_a_context_stores_nothing(viewer):
    default = (await viewer.post("/api/gyms/helpdesk/context/preview", json={})).json()
    assert default["ok"] and default["is_default"] and default["principal"]["user_ref"] == DEFAULT_AGENT and default["principal"]["role"] == "tier2_agent"

    other = (await viewer.post("/api/gyms/helpdesk/context/preview", json={"principal": {"user_ref": "support_agents:agent_001", "role": "light_agent"}})).json()
    assert other["ok"] and not other["is_default"] and other["source"] == "chosen"
    assert other["principal"]["user_id"] == "agent_001" and other["principal"]["role"] == "light_agent"
    assert "tickets:write" not in other["permissions"] and "tickets:read" in other["permissions"]

    missing = (await viewer.post("/api/gyms/helpdesk/context/preview", json={"principal": {"user_ref": "support_agents:nobody"}})).json()
    assert missing == {"ok": False, "error": "acting principal 'support_agents:nobody' was not found in the initial state"}
    role = (await viewer.post("/api/gyms/helpdesk/context/preview", json={"principal": {"user_ref": DEFAULT_AGENT, "role": "owner"}})).json()
    assert role["ok"] is False and "not defined in environment.roles" in role["error"]
    column = (await viewer.post("/api/gyms/helpdesk/context/preview", json={"principal": {"user_ref": DEFAULT_AGENT, "context": {"org_id": "x"}}})).json()
    assert column["ok"] is False and "not a column" in column["error"]
    assert (await viewer.post("/api/gyms/helpdesk/context/preview", json={"principal": {"user_ref": "no colon"}})).status_code == 422
    # Nothing was stored by any of this.
    assert (await viewer.get("/api/gyms/helpdesk/context")).json()["configured"] is None


async def test_a_session_and_a_test_run_act_as_the_chosen_user(researcher):
    chosen = {"user_ref": "support_agents:agent_001", "role": "light_agent"}
    env = (await researcher.post("/envs", json={"gym_id": "helpdesk", "episode_config": {"acting_principal_override": chosen}})).json()
    assert env["episode"]["principal"]["user_id"] == "agent_001" and env["episode"]["principal"]["role"] == "light_agent"
    assert env["episode"]["principal"]["context"] == {}
    # A light agent may read tickets but not change them.
    denied = (await researcher.post(f"/envs/{env['instance']['id']}/step", json={"tool_name": "set_ticket_priority", "arguments": {"ticket_id": "T-1042", "priority": "urgent"}})).json()
    assert denied["observation"]["data"]["ok"] is False and denied["observation"]["data"]["error"]["code"] == "PERMISSION_DENIED"

    # The gym's tool tests as an administrator of the helpdesk: a narrowed run, not the database's last complete one.
    run = await researcher.post("/api/gyms/helpdesk/tool-tests", json={"tools": ["get_ticket"], "principal": {"user_ref": "support_agents:agent_001", "role": "admin"}})
    assert run.status_code == 200, run.text
    report = run.json()
    assert report["filtered"] is True and report["context"] == {"user_ref": "support_agents:agent_001", "role": "admin"}
    # The cases ran as that user. One of the shipped cases expects the gym's own default user, so it differs here:
    # that is exactly what a run under another context is for.
    assert report["totals"]["cases"] == 6 and report["totals"]["passed"] >= 4 and report["totals"]["passed"] + report["totals"]["failed"] == 6
    overview = (await researcher.get("/api/gyms/helpdesk/tool-tests")).json()
    assert all(not (seed.get("last") or {}).get("context") for seed in overview["seeds"])
    assert (await researcher.post("/api/gyms/helpdesk/tool-tests", json={"all_seeds": True, "principal": chosen})).status_code == 422
    assert (await researcher.post("/api/gyms/helpdesk/tool-tests", json={"principal": {"user_ref": "support_agents:nobody"}})).status_code == 422


async def test_the_default_context_of_a_database(researcher, viewer, admin, platform):
    chosen = {"seed_id": None, "principal": {"user_ref": "support_agents:agent_001"}}
    assert (await researcher.put("/api/gyms/helpdesk/context/default", json=chosen)).status_code == 403
    assert (await admin.put("/api/gyms/helpdesk/context/default", json={"principal": {"user_ref": "support_agents:nobody"}})).status_code == 422
    assert (await viewer.get("/api/gyms/helpdesk/context")).json()["configured"] is None

    saved = await admin.put("/api/gyms/helpdesk/context/default", json=chosen)
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["configured"] == {"user_ref": "support_agents:agent_001", "role": None}
    assert body["default"]["user_id"] == "agent_001" and body["default"]["source"] == "configured"
    # Tasks that start from this database without naming a user were proven as somebody else.
    assert body["tasks_queued_for_validation"] > 0
    task = (await viewer.get(f"/api/tasks/{EASY_TASK}")).json()
    assert task["validation_stale"] is True

    # Everything that does not choose for itself now acts as that user.
    assert (await viewer.get("/api/gyms/helpdesk/database")).json()["principal"]["user_id"] == "agent_001"
    env = (await researcher.post("/envs", json={"gym_id": "helpdesk"})).json()
    assert env["episode"]["principal"]["user_id"] == "agent_001"
    # ... and what chooses for itself still does.
    own = (await researcher.post("/envs", json={"gym_id": "helpdesk", "episode_config": {"acting_principal_override": {"user_ref": DEFAULT_AGENT}}})).json()
    assert own["episode"]["principal"]["user_id"] == "agent_007"
    await drain(platform, timeout=900)

    cleared = await admin.put("/api/gyms/helpdesk/context/default", json={"seed_id": None, "principal": None})
    assert cleared.status_code == 200 and cleared.json()["configured"] is None and cleared.json()["default"]["user_ref"] == DEFAULT_AGENT
    await drain(platform, timeout=900)
    tasks = (await viewer.get("/api/tasks", params={"page_size": 50})).json()["items"]
    assert {item["validation_status"] for item in tasks} == {"validated"}
    audit = (await admin.get("/api/audit", params={"action": "gym.context_default_changed"})).json()
    assert len(audit["items"]) == 2
