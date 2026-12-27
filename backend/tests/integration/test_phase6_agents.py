def _register_user(client, slug, email, role_name=None, admin_headers=None):
    if admin_headers and role_name:
        r = client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={
                "email": email,
                "full_name": f"{role_name} User",
                "password": "StrongPassword123!",
                "role_name": role_name,
            },
        )
        assert r.status_code == 201
        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPassword123!"},
        )
        assert login.status_code == 200
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "region_code": "IN-MH",
            "email": email,
            "full_name": "Admin Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_langgraph_8_agent_pipeline_and_hitl_approval(client):
    admin_headers = _register_user(client, "mh-sdma-agent", "cmd@mhsdma.gov.in")
    analyst_headers = _register_user(
        client, "mh-sdma-agent", "analyst@mhsdma.gov.in", role_name="analyst", admin_headers=admin_headers
    )

    seed = client.post("/api/v1/geospatial/seed-maharashtra", headers=admin_headers)
    assert seed.status_code == 200
    inc_id = seed.json()["incident_id"]

    # 1. Analyst launches 8-agent LangGraph pipeline -> pauses before response_coordinator_agent
    run_resp = client.post(f"/api/v1/agents/incidents/{inc_id}/run", headers=analyst_headers)
    assert run_resp.status_code == 201, run_resp.text
    run = run_resp.json()
    assert run["status"] == "waiting_approval"
    assert run["current_node"] == "response_coordinator_agent"
    assert len(run["events"]) == 7  # 7 nodes executed before HITL interrupt
    executed_nodes = [e["node_name"] for e in run["events"]]
    assert executed_nodes == [
        "situation_agent",
        "impact_assessment_agent",
        "demand_forecasting_agent",
        "resource_management_agent",
        "route_intelligence_agent",
        "logistics_optimization_agent",
        "verification_agent",
    ]
    assert run["state_snapshot"]["optimization_plan_id"]

    # 2. Analyst cannot approve/resume (RBAC 403)
    forbidden = client.post(
        f"/api/v1/agents/runs/{run['id']}/resume",
        headers=analyst_headers,
        json={"decision": "approved", "comments": "Trying to bypass"},
    )
    assert forbidden.status_code == 403

    # 3. Commander/Admin approves & resumes -> executes node 8 and completes
    resumed = client.post(
        f"/api/v1/agents/runs/{run['id']}/resume",
        headers=admin_headers,
        json={"decision": "approved", "comments": "Approved for immediate dispatch"},
    )
    assert resumed.status_code == 200, resumed.text
    final_run = resumed.json()
    assert final_run["status"] == "completed"
    assert len(final_run["events"]) == 8
    assert final_run["events"][-1]["node_name"] == "response_coordinator_agent"
    assert final_run["state_snapshot"]["final_brief"]
