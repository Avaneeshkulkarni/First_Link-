import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from app.core.config import get_settings
from app.ingestion.base import BaseConnector, ConnectorResult, RawObservationRecord
from app.models.incident import Incident

settings = get_settings()


def _incident_center(incident: Incident) -> tuple[float, float]:
    if incident.center_lat is not None and incident.center_lon is not None:
        return incident.center_lat, incident.center_lon
    if incident.bbox_json and len(incident.bbox_json) == 4:
        min_lon, min_lat, max_lon, max_lat = incident.bbox_json
        return (min_lat + max_lat) / 2.0, (min_lon + max_lon) / 2.0
    return 16.74, 74.45


def _incident_bbox(incident: Incident) -> list[float]:
    if incident.bbox_json and len(incident.bbox_json) == 4:
        return incident.bbox_json
    lat, lon = _incident_center(incident)
    return [lon - 0.1, lat - 0.1, lon + 0.1, lat + 0.1]


class OpenMeteoConnector(BaseConnector):
    source_name = "Open-Meteo"
    refresh_interval_minutes = 15

    def fetch(self, incident: Incident) -> ConnectorResult:
        lat, lon = _incident_center(incident)
        try:
            resp = self._request(
                "GET",
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "precipitation,rain",
                    "hourly": "precipitation",
                    "forecast_days": 1,
                },
            )
            data = resp.json()
            current = data.get("current", {})
            precip = float(current.get("precipitation", 0.0))
            now = datetime.now(UTC)
            obs = [
                RawObservationRecord(
                    metric_name="precipitation_mm",
                    metric_value=precip,
                    unit="mm/h",
                    observed_at=now,
                    data_origin="live",
                    observation_layer="observed",
                    confidence=0.9,
                    geographic_coverage=f"{lat:.3f},{lon:.3f}",
                    geom_geojson={"type": "Point", "coordinates": [lon, lat]},
                    raw_payload={"current": current},
                )
            ]
            # Also capture next-hour forecast if present
            hourly = data.get("hourly", {}).get("precipitation", [])
            if hourly:
                obs.append(
                    RawObservationRecord(
                        metric_name="precipitation_forecast_mm",
                        metric_value=float(max(hourly[:6])),
                        unit="mm/h",
                        observed_at=now,
                        data_origin="live",
                        observation_layer="predicted",
                        confidence=0.8,
                        geographic_coverage=f"{lat:.3f},{lon:.3f}",
                        geom_geojson={"type": "Point", "coordinates": [lon, lat]},
                        raw_payload={"next_6h_max_mm": float(max(hourly[:6]))},
                    )
                )
            return ConnectorResult(source_name=self.source_name, status="active", observations=obs)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


class OSMOverpassConnector(BaseConnector):
    source_name = "OpenStreetMap"
    refresh_interval_minutes = 360

    def fetch(self, incident: Incident) -> ConnectorResult:
        min_lon, min_lat, max_lon, max_lat = _incident_bbox(incident)
        # Keep query bounded to avoid Overpass timeouts
        query = (
            f"[out:json][timeout:10];"
            f"(way['highway'~'primary|secondary|trunk']({min_lat},{min_lon},{max_lat},{max_lon}););"
            f"out body geom 20;"
        )
        try:
            resp = self._request(
                "POST",
                "https://overpass-api.de/api/interpreter",
                data={"data": query},
            )
            elements = resp.json().get("elements", [])
            roads = []
            for el in elements:
                geom = el.get("geometry", [])
                if len(geom) < 2:
                    continue
                coords = [[pt["lon"], pt["lat"]] for pt in geom]
                tags = el.get("tags", {})
                roads.append(
                    {
                        "osm_id": str(el.get("id")),
                        "name": tags.get("name") or f"OSM {tags.get('highway', 'road')} #{el.get('id')}",
                        "road_class": tags.get("highway", "secondary"),
                        "from_node": f"osm_{el.get('nodes', [0])[0]}",
                        "to_node": f"osm_{el.get('nodes', [0])[-1]}",
                        "length_m": max(len(coords) * 250.0, 500.0),
                        "max_speed_kmh": 50.0 if tags.get("highway") in ("primary", "trunk") else 35.0,
                        "flood_threshold_m": 0.6,
                        "geom_geojson": {"type": "LineString", "coordinates": coords},
                    }
                )
            return ConnectorResult(source_name=self.source_name, status="active", road_segments=roads)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


class WorldPopConnector(BaseConnector):
    source_name = "WorldPop"
    refresh_interval_minutes = 1440

    def fetch(self, incident: Incident) -> ConnectorResult:
        try:
            resp = self._request("GET", "https://hub.worldpop.org/rest/data/pop/wpgp?iso3=IND")
            datasets = resp.json().get("data", [])
            latest = datasets[-1] if datasets else {}
            obs = []
            if latest:
                obs.append(
                    RawObservationRecord(
                        metric_name="worldpop_catalog_year",
                        metric_value=float(latest.get("popyear", 2020)),
                        unit="year",
                        observed_at=datetime.now(UTC),
                        data_origin="historical",
                        observation_layer="observed",
                        confidence=0.95,
                        geographic_coverage="India (WorldPop 100m)",
                        raw_payload={"title": latest.get("title"), "id": latest.get("id")},
                    )
                )
            return ConnectorResult(source_name=self.source_name, status="active", observations=obs)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


class CopernicusEMSConnector(BaseConnector):
    source_name = "Copernicus GFM / EMS"
    refresh_interval_minutes = 60

    def fetch(self, incident: Incident) -> ConnectorResult:
        try:
            resp = self._request(
                "GET", "https://mapping.emergency.copernicus.eu/activations/feed/"
            )
            root = ET.fromstring(resp.text)
            items = root.findall(".//item")
            obs = [
                RawObservationRecord(
                    metric_name="copernicus_ems_active_feeds",
                    metric_value=float(len(items)),
                    unit="activations",
                    observed_at=datetime.now(UTC),
                    data_origin="live",
                    observation_layer="observed",
                    confidence=0.9,
                    geographic_coverage="Global EMS Rapid Mapping",
                    raw_payload={"latest_title": items[0].findtext("title") if items else None},
                )
            ]
            return ConnectorResult(source_name=self.source_name, status="active", observations=obs)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


class NASAGPMConnector(BaseConnector):
    source_name = "NASA GPM IMERG"
    refresh_interval_minutes = 30

    def fetch(self, incident: Incident) -> ConnectorResult:
        if not settings.NASA_EARTHDATA_TOKEN:
            return ConnectorResult(
                source_name=self.source_name,
                status="auth_required",
                error_message="NASA_EARTHDATA_TOKEN is not configured",
            )
        min_lon, min_lat, max_lon, max_lat = _incident_bbox(incident)
        try:
            resp = self._request(
                "GET",
                "https://cmr.earthdata.nasa.gov/search/granules.json",
                headers={"Authorization": f"Bearer {settings.NASA_EARTHDATA_TOKEN}"},
                params={
                    "short_name": "GPM_3IMERGHH",
                    "bounding_box": f"{min_lon},{min_lat},{max_lon},{max_lat}",
                    "page_size": 1,
                    "sort_key": "-start_date",
                },
            )
            entries = resp.json().get("feed", {}).get("entry", [])
            obs = []
            if entries:
                obs.append(
                    RawObservationRecord(
                        metric_name="nasa_gpm_granule_available",
                        metric_value=1.0,
                        unit="granule",
                        observed_at=datetime.now(UTC),
                        data_origin="delayed",
                        observation_layer="observed",
                        confidence=0.9,
                        geographic_coverage=f"bbox:{min_lon},{min_lat},{max_lon},{max_lat}",
                        raw_payload={"granule_id": entries[0].get("id")},
                    )
                )
            return ConnectorResult(source_name=self.source_name, status="active", observations=obs)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


class IMDConnector(BaseConnector):
    source_name = "IMD"
    refresh_interval_minutes = 180

    def fetch(self, incident: Incident) -> ConnectorResult:
        if not settings.IMD_ENDPOINT_URL:
            return ConnectorResult(
                source_name=self.source_name,
                status="unconfigured",
                error_message="IMD_ENDPOINT_URL is not configured (no public SLA REST API)",
            )
        try:
            resp = self._request("GET", settings.IMD_ENDPOINT_URL)
            data = resp.json()
            rain = float(data["rainfall_mm"])
            obs = [
                RawObservationRecord(
                    metric_name="imd_rainfall_mm",
                    metric_value=rain,
                    unit="mm",
                    observed_at=datetime.now(UTC),
                    data_origin="live",
                    observation_layer="observed",
                    confidence=0.95,
                    geographic_coverage=incident.region_name,
                    raw_payload=data,
                )
            ]
            return ConnectorResult(source_name=self.source_name, status="active", observations=obs)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


class CWCConnector(BaseConnector):
    source_name = "CWC"
    refresh_interval_minutes = 60

    def fetch(self, incident: Incident) -> ConnectorResult:
        if not settings.CWC_ENDPOINT_URL:
            return ConnectorResult(
                source_name=self.source_name,
                status="unconfigured",
                error_message="CWC_ENDPOINT_URL is not configured (no public SLA REST API)",
            )
        try:
            resp = self._request("GET", settings.CWC_ENDPOINT_URL)
            data = resp.json()
            level = float(data["water_level_m"])
            obs = [
                RawObservationRecord(
                    metric_name="river_water_level_m",
                    metric_value=level,
                    unit="m",
                    observed_at=datetime.now(UTC),
                    data_origin="live",
                    observation_layer="observed",
                    confidence=0.95,
                    geographic_coverage=incident.region_name,
                    raw_payload=data,
                )
            ]
            return ConnectorResult(source_name=self.source_name, status="active", observations=obs)
        except Exception as exc:
            return ConnectorResult(
                source_name=self.source_name, status="unavailable", error_message=str(exc)
            )


ALL_CONNECTORS: list[BaseConnector] = [
    OpenMeteoConnector(),
    OSMOverpassConnector(),
    WorldPopConnector(),
    CopernicusEMSConnector(),
    NASAGPMConnector(),
    IMDConnector(),
    CWCConnector(),
]
CONNECTOR_BY_NAME: dict[str, BaseConnector] = {c.source_name: c for c in ALL_CONNECTORS}
