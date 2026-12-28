from datetime import UTC, datetime, timedelta
from app.models.auth import Organization
from app.models.intelligence import EnvironmentalObservation, MonitoredRegion
from app.services.risk_engine import evaluate_region_risks


def test_missing_or_stale_metrics_produce_unknown_never_low_or_normal(db_session):
    org = Organization(name="Unknown Org", slug="unknown-org", region_code="IN")
    db_session.add(org)
    db_session.flush()
    reg = MonitoredRegion(
        organization_id=org.id,
        name="Unmonitored Valley",
        center_lat=20.0,
        center_lon=75.0,
        disaster_state="UNKNOWN",
    )
    db_session.add(reg)
    db_session.commit()

    # 1. No observations -> UNKNOWN
    assert evaluate_region_risks(db_session, reg) == []
    assert reg.disaster_state == "UNKNOWN"

    # 2. Stale observation (5 hours old) -> UNKNOWN
    stale_ts = datetime.now(UTC) - timedelta(hours=5)
    db_session.add(
        EnvironmentalObservation(
            region_id=reg.id,
            source_name="Open-Meteo",
            data_origin="live",
            metric_name="precipitation_24h_mm",
            metric_value=0.0,
            unit="mm",
            observed_at=stale_ts,
            ingested_at=stale_ts,
            is_simulated=False,
        )
    )
    db_session.commit()
    assert evaluate_region_risks(db_session, reg) == []
    assert reg.disaster_state == "UNKNOWN"

    # 3. Fresh observation ONLY for temperature (missing wind/soil/river) -> heatwave assessed, others "unknown"
    now = datetime.now(UTC)
    db_session.add(
        EnvironmentalObservation(
            region_id=reg.id,
            source_name="Open-Meteo",
            data_origin="live",
            metric_name="temperature_max_c",
            metric_value=31.0,
            unit="C",
            observed_at=now,
            ingested_at=now,
            is_simulated=False,
        )
    )
    db_session.commit()
    risks = {r.hazard_type: r for r in evaluate_region_risks(db_session, reg)}
    assert risks["heatwave"].risk_level == "low"
    assert risks["flood"].risk_level == "unknown"
    assert risks["cyclone"].risk_level == "unknown"
    assert risks["drought"].risk_level == "unknown"
