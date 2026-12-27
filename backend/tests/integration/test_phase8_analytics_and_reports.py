def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra SDMA Prod",
            "organization_slug": "mh-sdma-prod",
            "region_code": "IN-MH",
            "email": "prod@mhsdma.gov.in",
            "full_name": "Prod Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_analytics_sitrep_audit_logs_and_security_headers(client):
    headers = _auth_headers(client)

    # Security headers check
    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"

    seed = client.post("/api/v1/geospatial/seed-maharashtra", headers=headers)
    assert seed.status_code == 200
    inc_id = seed.json()["incident_id"]

    # Run agent pipeline and approve
    run = client.post(f"/api/v1/agents/incidents/{inc_id}/run", headers=headers).json()
    client.post(
        f"/api/v1/agents/runs/{run['id']}/resume",
        headers=headers,
        json={"decision": "approved", "comments": "Verified"},
    )

    # Analytics summary
    summary = client.get(f"/api/v1/analytics/incidents/{inc_id}/summary", headers=headers)
    assert summary.status_code == 200
    body = summary.json()
    assert body["population_affected"] > 0
    assert body["total_demand"] > 0
    assert body["resources_allocated"] > 0
    assert len(body["timeline"]) >= 2

    # Situation Report
    sitrep = client.get(f"/api/v1/reports/incidents/{inc_id}/sitrep", headers=headers)
    assert sitrep.status_code == 200
    assert "synthetic_demo" in sitrep.json()["provenance"]["data_origins"]

    # Audit Logs
    logs = client.get("/api/v1/reports/audit-logs", headers=headers)
    assert logs.status_code == 200
    assert len(logs.json()) >= 1
