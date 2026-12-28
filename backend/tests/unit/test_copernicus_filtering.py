from types import SimpleNamespace

from sqlalchemy import select

from app.ingestion import monitoring_providers
from app.models.auth import Organization
from app.models.intelligence import EnvironmentalObservation, MonitoredRegion


SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Copernicus EMS Activations</title>
    <item>
      <title>EMSR800: Flood in Sangli, Maharashtra, India</title>
      <description>Flood mapping in Krishna basin, Maharashtra.</description>
    </item>
    <item>
      <title>EMSR801: Wildfire in Valencia, Spain</title>
      <description>Forest fire in eastern Spain.</description>
    </item>
    <item>
      <title>EMSR802: Storm in Greece</title>
      <description>Severe storm in Thessaly.</description>
    </item>
  </channel>
</rss>
"""


def test_copernicus_filters_regional_and_labels_global(db_session, monkeypatch):
    org = Organization(name="MHSDMA Test", slug="mhsdma-test", region_code="IN")
    db_session.add(org)
    db_session.flush()

    region = MonitoredRegion(
        organization_id=org.id,
        name="Sangli",
        region_code="MH-SANGLI",
        center_lat=16.8524,
        center_lon=74.5815,
        is_simulated=False,
    )
    db_session.add(region)
    db_session.commit()
    db_session.refresh(region)

    def fake_http_get(url, params=None, timeout=15.0):
        if "api.open-meteo.com" in url:
            return SimpleNamespace(
                json=lambda: {
                    "utc_offset_seconds": 0,
                    "hourly": {"time": [], "precipitation": []},
                }
            )
        if "flood-api.open-meteo.com" in url:
            return SimpleNamespace(json=lambda: {"daily": {"time": [], "river_discharge": []}})
        if "copernicus.eu" in url:
            return SimpleNamespace(text=SAMPLE_RSS)
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(monitoring_providers, "_http_get", fake_http_get)

    res = monitoring_providers.ingest_region_environment(db_session, region)
    db_session.commit()

    assert res["sources"]["Copernicus GFM / EMS"]["regional_activations"] == 1
    assert res["sources"]["Copernicus GFM / EMS"]["global_activations"] == 3

    obs = db_session.scalars(
        select(EnvironmentalObservation).where(EnvironmentalObservation.region_id == region.id)
    ).all()
    by_metric = {o.metric_name: o for o in obs}

    assert "copernicus_ems_regional_activations" in by_metric
    assert by_metric["copernicus_ems_regional_activations"].metric_value == 1.0
    assert by_metric["copernicus_ems_regional_activations"].raw_payload["scope"] == "regional"

    assert "copernicus_ems_global_activations" in by_metric
    assert by_metric["copernicus_ems_global_activations"].metric_value == 3.0
    assert by_metric["copernicus_ems_global_activations"].raw_payload["scope"] == "global"
