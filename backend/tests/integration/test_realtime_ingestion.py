from unittest.mock import MagicMock, patch
import httpx


def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Assam SDMA",
            "organization_slug": "assam-sdma-rt",
            "region_code": "IN-AS",
            "email": "rt@assamsdma.gov.in",
            "full_name": "RT Commander",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_multi_incident_ingestion_dedupe_thresholds_and_failure_handling(client):
    headers = _auth_headers(client)

    # 1. Create a non-demo incident in Assam
    inc_resp = client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "disaster_type": "flood",
            "title": "Brahmaputra Valley Flood",
            "region_name": "Guwahati, Assam",
            "severity": "high",
            "center_lat": 26.1445,
            "center_lon": 91.7362,
            "is_demo": False,
        },
    )
    assert inc_resp.status_code == 201
    inc = inc_resp.json()
    assert inc["is_demo"] is False
    assert len(inc["bbox_json"]) == 4
    inc_id = inc["id"]

    # Link an area so threshold-triggered impact & demand can run
    area = client.post(
        "/api/v1/geospatial/areas",
        headers=headers,
        json={
            "name": "Kamrup Metro",
            "admin_level": "district",
            "population": 1250000,
            "households": 260000,
            "vulnerable_population": 110000,
            "centroid_lat": 26.1445,
            "centroid_lon": 91.7362,
        },
    ).json()
    client.post(
        f"/api/v1/incidents/{inc_id}/areas",
        headers=headers,
        json={"area_id": area["id"], "impact_status": "affected", "observed_severity": "high"},
    )

    # 2. Mock Open-Meteo critical rainfall (62.5 mm/h) and run ingestion
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "current": {"precipitation": 62.5},
        "hourly": {"precipitation": [62.5, 45.0, 20.0]},
    }
    mock_resp.raise_for_status.return_value = None

    with patch("app.ingestion.base.httpx.request", return_value=mock_resp):
        ing1 = client.post(
            f"/api/v1/geospatial/incidents/{inc_id}/ingest",
            headers=headers,
            params=[("sources", "Open-Meteo"), ("sources", "IMD"), ("sources", "NASA GPM IMERG")],
        )
    assert ing1.status_code == 200, ing1.text
    body1 = ing1.json()
    assert body1["new_observations"] == 2
    assert body1["sources"]["Open-Meteo"]["status"] == "active"
    assert body1["sources"]["IMD"]["status"] == "unconfigured"
    assert body1["sources"]["NASA GPM IMERG"]["status"] == "auth_required"
    assert body1["triggers"]["alerts_created"] >= 1
    assert body1["triggers"]["impact_reassessed"] is True

    # Verify alert was persisted
    alerts = client.get(f"/api/v1/geospatial/incidents/{inc_id}/alerts", headers=headers).json()
    assert len(alerts) >= 1
    assert alerts[0]["severity"] == "critical"

    # 3. Run ingestion again immediately -> dedupe_key prevents duplicate observations & ML rerun
    with patch("app.ingestion.base.httpx.request", return_value=mock_resp):
        ing2 = client.post(
            f"/api/v1/geospatial/incidents/{inc_id}/ingest",
            headers=headers,
            params=[("sources", "Open-Meteo")],
        )
    assert ing2.status_code == 200
    assert ing2.json()["new_observations"] == 0
    assert ing2.json()["triggers"]["impact_reassessed"] is False

    # 4. Simulate Open-Meteo timeout -> connector_status becomes "unavailable" without crashing
    with patch("app.ingestion.base.httpx.request", side_effect=httpx.TimeoutException("timed out")):
        ing3 = client.post(
            f"/api/v1/geospatial/incidents/{inc_id}/ingest",
            headers=headers,
            params=[("sources", "Open-Meteo")],
        )
    assert ing3.status_code == 200
    assert ing3.json()["sources"]["Open-Meteo"]["status"] == "unavailable"

    sources = {s["name"]: s for s in client.get("/api/v1/geospatial/data-sources", headers=headers).json()}
    assert sources["Open-Meteo"]["connector_status"] == "unavailable"
    assert sources["Open-Meteo"]["consecutive_failures"] == 1
