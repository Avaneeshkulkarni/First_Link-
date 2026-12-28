def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Maharashtra Orchestrator Org",
            "organization_slug": "mh-orch-e2e",
            "region_code": "IN-MH",
            "email": "orch@mhsdma.gov.in",
            "full_name": "Chief Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_full_automated_incident_orchestration_and_edge_cases(client):
    headers = _auth_headers(client)

    # Setup real warehouse & commodity stock
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"name": "Ratnagiri Depot", "code": "WH-RAT-01", "capacity_tons": 400, "lat": 16.99, "lon": 73.31},
    ).json()
    com = client.post(
        "/api/v1/inventory/commodities",
        headers=headers,
        json={"code": "FOOD-KIT", "name": "Food Kit", "category": "food_kit", "unit": "kit", "weight_kg_per_unit": 10.0, "volume_m3_per_unit": 0.03, "is_critical": True},
    ).json()
    client.post(
        "/api/v1/inventory/transactions",
        headers=headers,
        json={"warehouse_id": wh["id"], "commodity_id": com["id"], "tx_type": "inbound", "quantity": 500},
    )

    # 1. Escalate to WARNING -> no incident created, no workflow started
    warn = client.post(
        "/api/v1/monitoring/simulate",
        headers=headers,
        json={"scenario_type": "increasing_rainfall", "region_name": "Ratnagiri Basin"},
    )
    assert warn.status_code == 200
    assert warn.json()["regions"][0]["disaster_state"] == "WARNING"
    assert warn.json()["regions"][0]["active_incident_id"] is None

    # 2. Escalate to ACTIVE_INCIDENT (flood) -> automated full pipeline runs & pauses for HITL
    flood = client.post(
        "/api/v1/monitoring/simulate",
        headers=headers,
        json={"scenario_type": "flood", "region_name": "Ratnagiri Basin"},
    )
    assert flood.status_code == 200
    reg = flood.json()["regions"][0]
    assert reg["disaster_state"] == "ACTIVE_INCIDENT"
    assert reg["workflow_status"] == "awaiting_approval"
    inc_id = reg["active_incident_id"]
    assert inc_id is not None

    # 3. Verify workspace returns all 10 sections populated
    ws = client.get(f"/api/v1/incidents/{inc_id}/workspace", headers=headers)
    assert ws.status_code == 200
    body = ws.json()
    assert body["workflow"]["status"] == "awaiting_approval"
    assert body["workflow"]["stages"]["impact_assessment"]["status"] == "completed"
    assert body["workflow"]["stages"]["demand_forecasting"]["status"] == "completed"
    assert body["workflow"]["stages"]["logistics_optimization"]["status"] == "completed"
    assert body["workflow"]["stages"]["agent_orchestration"]["status"] == "completed"
    assert body["workflow"]["stages"]["human_approval"]["status"] == "awaiting_approval"
    assert len(body["impact_assessments"]) == 1
    assert len(body["demand_forecasts"]) == 1
    assert body["response_plan"] is not None
    assert len(body["agent_run"]["events"]) == 7

    # 4. Idempotency: re-calling orchestrate does NOT duplicate workflow or create extra incidents
    idem = client.post(f"/api/v1/incidents/{inc_id}/orchestrate", headers=headers)
    assert idem.status_code == 200
    assert idem.json()["status"] == "awaiting_approval"
    all_incs = client.get("/api/v1/incidents", headers=headers).json()["items"]
    assert len(all_incs) == 1

    # 5. Commander approves via workflow decision endpoint
    dec = client.post(
        f"/api/v1/incidents/{inc_id}/workflow/decide",
        headers=headers,
        params={"decision": "approved", "comments": "Cleared for dispatch"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "completed"

    ws_after = client.get(f"/api/v1/incidents/{inc_id}/workspace", headers=headers).json()
    assert ws_after["workflow"]["stages"]["human_approval"]["status"] == "completed"
    assert ws_after["agent_run"]["status"] == "completed"
    assert ws_after["agent_run"]["final_brief"]

    # 6. Edge Case: Missing population data blocks impact & downstream stages, then retry succeeds
    inc_no_pop = client.post(
        "/api/v1/incidents",
        headers=headers,
        json={"disaster_type": "flood", "title": "Unmapped Basin", "region_name": "Unknown", "severity": "high"},
    ).json()
    blocked = client.post(f"/api/v1/incidents/{inc_no_pop['id']}/orchestrate", headers=headers).json()
    assert blocked["status"] == "blocked_missing_data"
    assert blocked["stages"]["impact_assessment"]["status"] == "blocked_missing_data"
    assert blocked["stages"]["demand_forecasting"]["status"] == "pending"

    # Link valid area & retry from impact_assessment
    area = client.post(
        "/api/v1/geospatial/areas",
        headers=headers,
        json={"name": "Mapped Taluka", "population": 50000, "households": 10000, "vulnerable_population": 8000, "centroid_lat": 17.0, "centroid_lon": 73.4},
    ).json()
    client.post(
        f"/api/v1/incidents/{inc_no_pop['id']}/areas",
        headers=headers,
        json={"area_id": area["id"], "impact_status": "affected", "observed_severity": "high"},
    )
    retried = client.post(
        f"/api/v1/incidents/{inc_no_pop['id']}/orchestrate",
        headers=headers,
        params={"retry_from_stage": "impact_assessment"},
    ).json()
    assert retried["status"] == "awaiting_approval"
    assert retried["stages"]["impact_assessment"]["status"] == "completed"
