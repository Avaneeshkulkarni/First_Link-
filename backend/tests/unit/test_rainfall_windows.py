from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch
from sqlalchemy import select

from app.ingestion.monitoring_providers import ingest_region_environment
from app.models.auth import Organization, Role, User
from app.models.intelligence import EnvironmentalObservation, MonitoredRegion


def test_rainfall_timestamp_windows_preserve_zero_and_skip_none(db_session):
    org = Organization(name="Test Org", slug="rain-test", region_code="IN")
    db_session.add(org)
    db_session.flush()
    reg = MonitoredRegion(
        organization_id=org.id,
        name="Pune",
        center_lat=18.52,
        center_lon=73.85,
    )
    db_session.add(reg)
    db_session.commit()

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    # Build hourly timestamps relative to now: -71h..0h..+24h
    times = [(now + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(-71, 25)]
    # 0.0 in past 24h, 2.0 in -71h..-25h, None for first 5 entries, 5.0 in +1h..+24h
    precip = []
    for idx, h in enumerate(range(-71, 25)):
        if h <= -67:
            precip.append(None)  # missing data must NOT become 0.0
        elif h <= -24:
            precip.append(2.0)   # 43 hours * 2.0 = 86.0
        elif h <= 0:
            precip.append(0.0)   # real zero in last 24h!
        else:
            precip.append(5.0)   # 24 hours * 5.0 = 120.0 forecast

    om_resp = MagicMock()
    om_resp.status_code = 200
    om_resp.raise_for_status.return_value = None
    om_resp.json.return_value = {
        "utc_offset_seconds": 0,
        "current": {"precipitation": 0.0},
        "hourly": {"time": times, "precipitation": precip, "soil_moisture_0_to_7cm": [None] * len(times)},
        "daily": {},
    }

    with patch("app.ingestion.monitoring_providers.httpx.get", return_value=om_resp):
        with patch("app.ingestion.monitoring_providers.datetime") as mock_dt:
            mock_dt.now.return_value = now
            mock_dt.fromisoformat = datetime.fromisoformat
            ingest_region_environment(db_session, reg)

    obs = {
        o.metric_name: o.metric_value
        for o in db_session.scalars(
            select(EnvironmentalObservation).where(EnvironmentalObservation.region_id == reg.id)
        ).all()
    }
    assert obs["precipitation_1h_mm"] == 0.0
    assert obs["precipitation_24h_mm"] == 0.0
    assert obs["precipitation_72h_mm"] == 86.0
    assert obs["forecast_precip_24h_mm"] == 120.0
    assert "soil_moisture_m3m3" not in obs  # All None -> not fabricated!
