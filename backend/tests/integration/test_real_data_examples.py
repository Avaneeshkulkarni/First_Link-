from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select

from app.ingestion import monitoring_providers
from app.models.incident import Incident
from app.models.intelligence import HazardObservation


def _auth_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "NDMA Examples Org",
            "organization_slug": "ndma-examples-org",
            "region_code": "IN",
            "email": "examples@ndma.gov.in",
            "full_name": "Examples Commander",
            "password": "ExamplesPass123!",
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_real_data_examples_list_and_seed(client, db_session, monkeypatch):
    headers = _auth_headers(client)

    # 1. List available real-data examples
    res_list = client.get("/api/v1/geospatial/examples", headers=headers)
    assert res_list.status_code == 200
    keys = {item["key"] for item in res_list.json()}
    assert {"assam_brahmaputra", "kerala_wayanad", "odisha_puri", "uttarakhand_chamoli"} <= keys

    # 2. Mock live Open-Meteo, GloFAS, and Copernicus EMS endpoints
    now = datetime.now(UTC)
    h1 = (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:00")
    h2 = now.strftime("%Y-%m-%dT%H:00")
    today_str = now.date().isoformat()
    tomorrow_str = (now.date() + timedelta(days=1)).isoformat()

    def fake_http_get(url, params=None, timeout=15.0):
        if "api.open-meteo.com" in url:
            return SimpleNamespace(
                json=lambda: {
                    "utc_offset_seconds": 0,
                    "hourly": {
                        "time": [h1, h2],
                        "precipitation": [14.2, 8.5],
                        "temperature_2m": [28.0, 27.5],
                        "wind_speed_10m": [18.0, 21.0],
                    },
                }
            )
        if "flood-api.open-meteo.com" in url:
            if params and "start_date" in params:
                return SimpleNamespace(
                    json=lambda: {"daily": {"time": [today_str], "river_discharge": [1800.0]}}
                )
            return SimpleNamespace(
                json=lambda: {
                    "daily": {
                        "time": [today_str, tomorrow_str],
                        "river_discharge": [3200.0, 3600.0],
                    }
                }
            )
        if "copernicus.eu" in url:
            return SimpleNamespace(
                text=(
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<rss version="2.0"><channel>'
                    "<item><title>EMSR900: Flood in Assam, India</title>"
                    "<description>Brahmaputra valley flood monitoring.</description></item>"
                    "</channel></rss>"
                )
            )
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(monitoring_providers, "_http_get", fake_http_get)

    res_seed = client.post("/api/v1/geospatial/seed-example/assam_brahmaputra", headers=headers)
    assert res_seed.status_code == 200
    body = res_seed.json()
    assert body["example_key"] == "assam_brahmaputra"
    assert body["data_origin"] == "live_api"
    assert body["areas_created"] == 4
    assert body["warehouses_created"] == 2
    assert body["shelters_created"] == 4
    assert body["roads_created"] == 3
    assert body["observations_created"] > 0

    inc = db_session.scalar(select(Incident).where(Incident.id == body["incident_id"]))
    assert inc is not None
    assert inc.is_demo is False
    assert inc.metadata_json["data_origin"] == "live_api"

    obs = db_session.scalars(
        select(HazardObservation).where(HazardObservation.incident_id == inc.id)
    ).all()
    assert len(obs) > 0
    assert all(o.data_origin in {"live", "forecast", "historical"} for o in obs)
