from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from sqlalchemy import select

from app.ingestion.monitoring_providers import ingest_region_environment
from app.models.auth import Organization
from app.models.intelligence import EnvironmentalObservation, MonitoredRegion
from app.services.risk_engine import evaluate_region_risks


def test_glofas_seasonal_baseline_and_forecast_labeling(db_session):
    org = Organization(name="River Org", slug="river-org", region_code="IN")
    db_session.add(org)
    db_session.flush()
    reg = MonitoredRegion(organization_id=org.id, name="Guwahati", center_lat=26.14, center_lon=91.73)
    db_session.add(reg)
    db_session.commit()

    now = datetime.now(UTC)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")

    om_resp = MagicMock(status_code=200)
    om_resp.raise_for_status.return_value = None
    om_resp.json.return_value = {
        "utc_offset_seconds": 0,
        "current": {"precipitation": 15.0, "wind_speed_10m": 10.0, "wind_gusts_10m": 15.0, "surface_pressure": 1010.0},
        "hourly": {"time": [now.strftime("%Y-%m-%dT%H:%M")], "precipitation": [15.0], "soil_moisture_0_to_7cm": [0.3]},
        "daily": {"temperature_2m_max": [29.0], "apparent_temperature_max": [31.0]},
    }

    glofas_cur = MagicMock(status_code=200)
    glofas_cur.raise_for_status.return_value = None
    glofas_cur.json.return_value = {
        "daily": {
            "time": [today, tomorrow],
            "river_discharge": [180.0, 420.0],
            "river_discharge_mean": [150.0, 150.0],
        }
    }

    glofas_hist = MagicMock(status_code=200)
    glofas_hist.raise_for_status.return_value = None
    glofas_hist.json.return_value = {"daily": {"river_discharge": [100.0, 120.0, 140.0]}}

    def _mock_get(url, params=None, **kwargs):
        if "flood-api.open-meteo.com" in url:
            if params and "start_date" in params:
                return glofas_hist
            return glofas_cur
        return om_resp

    with patch("app.ingestion.monitoring_providers.httpx.get", side_effect=_mock_get):
        ingest_region_environment(db_session, reg)

    obs = {
        o.metric_name: o
        for o in db_session.scalars(
            select(EnvironmentalObservation).where(EnvironmentalObservation.region_id == reg.id)
        ).all()
    }
    assert obs["river_discharge_m3s"].metric_value == 180.0
    assert obs["river_discharge_m3s"].data_origin == "live"
    assert obs["river_discharge_forecast_m3s"].metric_value == 420.0
    assert obs["river_discharge_forecast_m3s"].data_origin == "forecast"
    assert obs["river_discharge_mean_m3s"].metric_value == 120.0  # mean([100,120,140])
    assert obs["river_discharge_mean_m3s"].data_origin == "historical"

    risks = {r.hazard_type: r for r in evaluate_region_risks(db_session, reg)}
    assert risks["flood"].classification == "forecast"
