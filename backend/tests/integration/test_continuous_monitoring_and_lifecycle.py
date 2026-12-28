from unittest.mock import MagicMock, patch
import httpx


def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "National NDMA",
            "organization_slug": "nat-ndma",
            "region_code": "IN",
            "email": "ndma@gov.in",
            "full_name": "NDMA Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_1_to_5_continuous_monitoring_lifecycle_and_failures(client):
    headers = _auth_headers(client)

    # --- TEST 1: Normal Monitoring (Zero active incidents) ---
    seed = client.post("/api/v1/monitoring/regions/seed-defaults", headers=headers)
    assert seed.status_code == 200
    assert seed.json()["created"] == 4

    om_ok = MagicMock()
    om_ok.status_code = 200
    om_ok.raise_for_status.return_value = None
    om_ok.json.return_value = {
        "current": {
            "precipitation": 0.5,
            "wind_speed_10m": 12.0,
            "wind_gusts_10m": 18.0,
            "surface_pressure": 1013.0,
            "temperature_2m": 29.0,
            "apparent_temperature": 30.0,
        },
        "hourly": {"precipitation": [0.5] * 96, "soil_moisture_0_to_7cm": [0.25] * 72},
        "daily": {"temperature_2m_max": [30.0, 31.0], "apparent_temperature_max": [31.0, 32.0], "precipitation_sum": [2.0, 3.0, 1.0]},
    }

    glofas_ok = MagicMock()
    glofas_ok.status_code = 200
    glofas_ok.raise_for_status.return_value = None
    glofas_ok.json.return_value = {"daily": {"river_discharge": [110.0], "river_discharge_mean": [105.0]}}

    cop_ok = MagicMock()
    cop_ok.status_code = 200
    cop_ok.raise_for_status.return_value = None
    cop_ok.text = "<rss><channel><item><title>Test Activation</title></item></channel></rss>"

    def _mock_get(url, **kwargs):
        if "flood-api.open-meteo.com" in url:
            return glofas_ok
        if "copernicus.eu" in url:
            return cop_ok
        return om_ok

    with patch("app.ingestion.monitoring_providers.httpx.get", side_effect=_mock_get):
        sync_resp = client.post("/api/v1/monitoring/sync", headers=headers)
    assert sync_resp.status_code == 200
    assert sync_resp.json()["regions_synced"] == 4

    ov1 = client.get("/api/v1/monitoring/overview", headers=headers).json()
    assert ov1["kpis"]["monitored_regions"] == 4
    assert ov1["kpis"]["healthy_feeds"] >= 3
    assert len(ov1["regional_risks"]) == 24  # 4 regions x 6 hazards

    # --- TEST 2: Developing Threat (NORMAL -> WARNING) ---
    sim_warn = client.post(
        "/api/v1/monitoring/simulate",
        headers=headers,
        json={"scenario_type": "increasing_rainfall", "region_name": "Sim Konkan"},
    )
    assert sim_warn.status_code == 200
    assert sim_warn.json()["regions"][0]["disaster_state"] == "WARNING"

    ov2 = client.get("/api/v1/monitoring/overview", headers=headers).json()
    assert len(ov2["developing_threats"]) >= 1
    assert ov2["kpis"]["active_alerts"] >= 1

    # --- TEST 3: Active Disaster (WARNING -> ACTIVE_INCIDENT + AI/OR-Tools) ---
    # Register a real warehouse + stock so optimization uses real DB inventory
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"name": "Konkan Depot", "code": "WH-KON-01", "capacity_tons": 500, "lat": 17.65, "lon": 73.50},
    ).json()
    com = client.post(
        "/api/v1/inventory/commodities",
        headers=headers,
        json={"code": "WATER-20L", "name": "Water 20L", "category": "water", "unit": "can", "weight_kg_per_unit": 20.0, "volume_m3_per_unit": 0.025, "is_critical": True},
    ).json()
    client.post(
        "/api/v1/inventory/transactions",
        headers=headers,
        json={"warehouse_id": wh["id"], "commodity_id": com["id"], "tx_type": "inbound", "quantity": 1000},
    )

    sim_flood = client.post(
        "/api/v1/monitoring/simulate",
        headers=headers,
        json={"scenario_type": "flood", "region_name": "Sim Konkan"},
    )
    assert sim_flood.status_code == 200
    reg_info = sim_flood.json()["regions"][0]
    assert reg_info["disaster_state"] == "ACTIVE_INCIDENT"
    inc_id = reg_info["active_incident_id"]
    assert inc_id is not None

    run = client.post(f"/api/v1/agents/incidents/{inc_id}/run", headers=headers)
    assert run.status_code == 201
    assert run.json()["status"] == "waiting_approval"

    resumed = client.post(
        f"/api/v1/agents/runs/{run.json()['id']}/resume",
        headers=headers,
        json={"decision": "approved", "comments": "Verified"},
    )
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "completed"

    # --- TEST 4: Failure Handling (External API unreachable -> no fake live data) ---
    with patch("app.ingestion.monitoring_providers.httpx.get", side_effect=httpx.TimeoutException("offline")):
        fail_sync = client.post("/api/v1/monitoring/sync", headers=headers)
    assert fail_sync.status_code == 200
    ov4 = client.get("/api/v1/monitoring/overview", headers=headers).json()
    src_map = {s["name"]: s for s in ov4["data_sources"]}
    assert src_map["Open-Meteo"]["connector_status"] == "unavailable"
    assert src_map["GloFAS"]["connector_status"] == "unavailable"

    # --- TEST 5: Recovery & Isolated Reset ---
    rec = client.post(
        "/api/v1/monitoring/simulate",
        headers=headers,
        json={"scenario_type": "recovery"},
    )
    assert rec.status_code == 200
    assert rec.json()["state"] == "RECOVERY"

    # Reset simulated data without deleting the 4 real monitored regions
    rst = client.post("/api/v1/monitoring/simulate/reset", headers=headers)
    assert rst.status_code == 200
    assert rst.json()["simulated_regions_removed"] >= 1

    ov5 = client.get("/api/v1/monitoring/overview", headers=headers).json()
    assert ov5["kpis"]["monitored_regions"] == 4  # Real regions preserved!
