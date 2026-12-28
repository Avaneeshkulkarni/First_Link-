import hashlib
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.disaster_modules.flood.ingestion import sync_data_source_registry
from app.models.intelligence import DataSource, EnvironmentalObservation, MonitoredRegion

settings = get_settings()


class TransientHTTPError(Exception):
    pass


@retry(
    retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError, TransientHTTPError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    reraise=True,
)
def _http_get(url: str, params: dict | None = None, timeout: float = 10.0) -> httpx.Response:
    resp = httpx.get(url, params=params, timeout=timeout)
    if resp.status_code in (429, 502, 503, 504):
        raise TransientHTTPError(f"HTTP {resp.status_code} from {url}")
    resp.raise_for_status()
    return resp


def _ensure_source(db: Session, name: str, dataset: str, url: str, freq_min: int, auth: bool = False) -> DataSource:
    src = db.scalar(select(DataSource).where(DataSource.name == name))
    if not src:
        src = DataSource(
            name=name,
            dataset=dataset,
            url=url,
            update_frequency=f"{freq_min}m",
            geographic_coverage="Global / India",
            license="Open",
            auth_required=auth,
            refresh_interval_minutes=freq_min,
        )
        db.add(src)
        db.flush()
    return src


def _insert_env_obs(
    db: Session,
    region: MonitoredRegion,
    source: DataSource,
    data_origin: str,
    metric_name: str,
    metric_value: float,
    unit: str,
    observed_at: datetime,
    confidence: float = 0.88,
    raw_payload: dict | None = None,
) -> bool:
    bucket = observed_at.strftime("%Y%m%d%H") + f"{observed_at.minute // 15:02d}"
    dkey = hashlib.sha256(f"{region.id}|{source.name}|{metric_name}|{data_origin}|{bucket}".encode()).hexdigest()[:48]
    exists = db.scalar(
        select(EnvironmentalObservation.id).where(
            EnvironmentalObservation.region_id == region.id,
            EnvironmentalObservation.dedupe_key == dkey,
        )
    )
    if exists:
        return False

    db.add(
        EnvironmentalObservation(
            region_id=region.id,
            source_id=source.id,
            source_name=source.name,
            data_origin=data_origin,
            metric_name=metric_name,
            metric_value=round(float(metric_value), 3),
            unit=unit,
            confidence=confidence,
            observed_at=observed_at,
            ingested_at=datetime.now(UTC),
            is_simulated=False,
            dedupe_key=dkey,
            raw_payload=raw_payload or {},
        )
    )
    return True


def ingest_region_environment(db: Session, region: MonitoredRegion) -> dict:
    """Continuously ingest live weather (Open-Meteo), river discharge (GloFAS), and EMS RSS for a region."""
    sync_data_source_registry(db)
    now = datetime.now(UTC)
    new_count = 0
    statuses: dict[str, dict] = {}

    # 1. Open-Meteo Weather & Forecast
    om_src = _ensure_source(
        db,
        "Open-Meteo",
        "Weather, Precipitation, Wind, Pressure, Temperature & Soil Moisture",
        "https://api.open-meteo.com/v1/forecast",
        15,
    )
    try:
        resp = _http_get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": region.center_lat,
                "longitude": region.center_lon,
                "current": "precipitation,wind_speed_10m,wind_gusts_10m,surface_pressure,temperature_2m,apparent_temperature",
                "hourly": "precipitation,soil_moisture_0_to_7cm",
                "daily": "temperature_2m_max,apparent_temperature_max,precipitation_sum",
                "past_days": 3,
                "forecast_days": 2,
                "timezone": "UTC",
            },
        )
        data = resp.json()
        cur = data.get("current", {})
        hourly = data.get("hourly", {})
        daily = data.get("daily", {})

        times_raw = hourly.get("time", [])
        precip_raw = hourly.get("precipitation", [])
        soil_raw = hourly.get("soil_moisture_0_to_7cm", [])
        utc_offset = int(data.get("utc_offset_seconds", 0) or 0)

        def _parse_ts(t_str: str) -> datetime:
            dt = datetime.fromisoformat(t_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC) - timedelta(seconds=utc_offset)
            return dt.astimezone(UTC)

        def _window_sum(start: datetime, end: datetime) -> float | None:
            vals = []
            for t_str, val in zip(times_raw, precip_raw):
                if val is None:
                    continue
                ts = _parse_ts(t_str)
                if start < ts <= end:
                    vals.append(float(val))
            return sum(vals) if vals else None

        past_24h_rain = _window_sum(now - timedelta(hours=24), now)
        past_72h_rain = _window_sum(now - timedelta(hours=72), now)
        forecast_24h_rain = _window_sum(now, now + timedelta(hours=24))

        soil_latest = None
        for t_str, val in zip(times_raw, soil_raw):
            if val is not None and _parse_ts(t_str) <= now:
                soil_latest = float(val)

        daily_tmax = [float(x) for x in daily.get("temperature_2m_max", []) if x is not None]
        daily_app_max = [float(x) for x in daily.get("apparent_temperature_max", []) if x is not None]

        metrics: list[tuple[str, str, float, str, float]] = []
        if cur.get("precipitation") is not None:
            metrics.append(("live", "precipitation_1h_mm", float(cur["precipitation"]), "mm/h", 0.92))
        if past_24h_rain is not None:
            metrics.append(("live", "precipitation_24h_mm", past_24h_rain, "mm", 0.9))
        if past_72h_rain is not None:
            metrics.append(("live", "precipitation_72h_mm", past_72h_rain, "mm", 0.9))
        if forecast_24h_rain is not None:
            metrics.append(("forecast", "forecast_precip_24h_mm", forecast_24h_rain, "mm", 0.8))
        if cur.get("wind_speed_10m") is not None:
            metrics.append(("live", "wind_speed_kmh", float(cur["wind_speed_10m"]), "km/h", 0.92))
        if cur.get("wind_gusts_10m") is not None:
            metrics.append(("live", "wind_gusts_kmh", float(cur["wind_gusts_10m"]), "km/h", 0.9))
        if cur.get("surface_pressure") is not None:
            metrics.append(("live", "surface_pressure_hpa", float(cur["surface_pressure"]), "hPa", 0.92))
        if daily_tmax:
            metrics.append(("live", "temperature_max_c", max(daily_tmax[-2:]), "C", 0.9))
        elif cur.get("temperature_2m") is not None:
            metrics.append(("live", "temperature_max_c", float(cur["temperature_2m"]), "C", 0.9))
        if daily_app_max:
            metrics.append(("live", "apparent_temp_max_c", max(daily_app_max[-2:]), "C", 0.88))
        elif cur.get("apparent_temperature") is not None:
            metrics.append(("live", "apparent_temp_max_c", float(cur["apparent_temperature"]), "C", 0.88))
        if soil_latest is not None:
            metrics.append(("live", "soil_moisture_m3m3", soil_latest, "m3/m3", 0.85))
        for origin, mname, mval, unit, conf in metrics:
            if _insert_env_obs(db, region, om_src, origin, mname, mval, unit, now, conf, {"source": "open-meteo"}):
                new_count += 1

        om_src.connector_status = "active"
        om_src.last_synced_at = now
        om_src.freshness_status = "fresh"
        om_src.last_error = None
        om_src.consecutive_failures = 0
        statuses["Open-Meteo"] = {"status": "active", "new_observations": len(metrics)}
    except Exception as exc:
        om_src.connector_status = "unavailable"
        om_src.freshness_status = "stale" if om_src.last_synced_at else "unavailable"
        om_src.last_error = str(exc)
        om_src.consecutive_failures += 1
        statuses["Open-Meteo"] = {"status": "unavailable", "error": str(exc)}

    # 2. GloFAS River Discharge (Open-Meteo Flood API — free, no key)
    glofas_src = _ensure_source(
        db,
        "GloFAS",
        "Global Flood Awareness System River Discharge",
        "https://flood-api.open-meteo.com/v1/flood",
        360,
    )
    try:
        g_resp = _http_get(
            "https://flood-api.open-meteo.com/v1/flood",
            params={
                "latitude": region.center_lat,
                "longitude": region.center_lon,
                "daily": "river_discharge,river_discharge_mean",
                "past_days": 2,
                "forecast_days": 3,
            },
        )
        g_data = g_resp.json().get("daily", {})
        g_times = g_data.get("time", [])
        g_discharges = g_data.get("river_discharge", [])
        g_means = g_data.get("river_discharge_mean", [])
        today_str = now.strftime("%Y-%m-%d")

        cur_q = None
        forecast_q_vals = []
        for t_s, val in zip(g_times, g_discharges):
            if val is None:
                continue
            if t_s <= today_str:
                cur_q = float(val)
            else:
                forecast_q_vals.append(float(val))

        if cur_q is not None:
            if _insert_env_obs(db, region, glofas_src, "live", "river_discharge_m3s", cur_q, "m3/s", now, 0.85, g_data):
                new_count += 1
        if forecast_q_vals:
            if _insert_env_obs(db, region, glofas_src, "forecast", "river_discharge_forecast_m3s", max(forecast_q_vals), "m3/s", now, 0.78, g_data):
                new_count += 1

        # Same-season historical baseline (same ~30-day window 1 year ago)
        seasonal_mean = None
        try:
            hist_start = (now - timedelta(days=380)).strftime("%Y-%m-%d")
            hist_end = (now - timedelta(days=350)).strftime("%Y-%m-%d")
            h_resp = _http_get(
                "https://flood-api.open-meteo.com/v1/flood",
                params={
                    "latitude": region.center_lat,
                    "longitude": region.center_lon,
                    "daily": "river_discharge",
                    "start_date": hist_start,
                    "end_date": hist_end,
                },
            )
            h_vals = [float(x) for x in h_resp.json().get("daily", {}).get("river_discharge", []) if x is not None]
            if h_vals:
                seasonal_mean = sum(h_vals) / len(h_vals)
        except Exception:
            seasonal_mean = None

        if seasonal_mean is None:
            valid_means = [float(x) for x in g_means if x is not None]
            if valid_means:
                seasonal_mean = valid_means[-1]

        if seasonal_mean is not None:
            if _insert_env_obs(db, region, glofas_src, "historical", "river_discharge_mean_m3s", seasonal_mean, "m3/s", now, 0.9, {}):
                new_count += 1

        glofas_src.connector_status = "active"
        glofas_src.last_synced_at = now
        glofas_src.freshness_status = "fresh"
        glofas_src.last_error = None
        glofas_src.consecutive_failures = 0
        statuses["GloFAS"] = {"status": "active"}
    except Exception as exc:
        glofas_src.connector_status = "unavailable"
        glofas_src.freshness_status = "stale" if glofas_src.last_synced_at else "unavailable"
        glofas_src.last_error = str(exc)
        glofas_src.consecutive_failures += 1
        statuses["GloFAS"] = {"status": "unavailable", "error": str(exc)}

    # 3. Copernicus EMS Rapid Mapping RSS
    cop_src = _ensure_source(
        db,
        "Copernicus GFM / EMS",
        "Copernicus EMS Rapid Mapping Activations",
        "https://mapping.emergency.copernicus.eu/activations/feed/",
        60,
    )
    try:
        c_resp = _http_get("https://mapping.emergency.copernicus.eu/activations/feed/")
        root = ET.fromstring(c_resp.text)
        items = root.findall(".//item")
        keywords = [
            kw.strip().lower()
            for kw in (
                getattr(region, "name", None),
                getattr(region, "state", None),
                getattr(region, "country", None),
            )
            if isinstance(kw, str) and kw.strip()
        ]
        regional_titles: list[str] = []
        for item in items:
            title_txt = (item.findtext("title") or "").strip()
            desc_txt = (item.findtext("description") or "").strip()
            cat_txt = " ".join((c.text or "").strip() for c in item.findall("category"))
            haystack = f"{title_txt} {desc_txt} {cat_txt}".lower()
            if keywords and any(kw in haystack for kw in keywords):
                regional_titles.append(title_txt)

        if _insert_env_obs(
            db,
            region,
            cop_src,
            "live",
            "copernicus_ems_regional_activations",
            float(len(regional_titles)),
            "count",
            now,
            0.9,
            {"scope": "regional", "keywords": keywords, "matched_titles": regional_titles},
        ):
            new_count += 1
        if _insert_env_obs(
            db,
            region,
            cop_src,
            "live",
            "copernicus_ems_global_activations",
            float(len(items)),
            "count",
            now,
            0.9,
            {"scope": "global", "label": "Global Copernicus EMS activations"},
        ):
            new_count += 1
        cop_src.connector_status = "active"
        cop_src.last_synced_at = now
        cop_src.freshness_status = "fresh"
        cop_src.last_error = None
        cop_src.consecutive_failures = 0
        statuses["Copernicus GFM / EMS"] = {
            "status": "active",
            "regional_activations": len(regional_titles),
            "global_activations": len(items),
        }
    except Exception as exc:
        cop_src.connector_status = "unavailable"
        cop_src.freshness_status = "stale" if cop_src.last_synced_at else "unavailable"
        cop_src.last_error = str(exc)
        cop_src.consecutive_failures += 1
        statuses["Copernicus GFM / EMS"] = {"status": "unavailable", "error": str(exc)}

    # 4. Configurable IMD & CWC status check (never fabricate data when unconfigured)
    for name, url_val in [("IMD", settings.IMD_ENDPOINT_URL), ("CWC", settings.CWC_ENDPOINT_URL)]:
        src = db.scalar(select(DataSource).where(DataSource.name == name))
        if src:
            if not url_val:
                src.connector_status = "unconfigured"
                src.freshness_status = "unavailable"
                src.last_error = f"{name}_ENDPOINT_URL not configured (no public SLA REST API)"
                statuses[name] = {"status": "unconfigured"}
            else:
                try:
                    r = _http_get(url_val)
                    payload = r.json()
                    val = float(payload.get("value", 0.0))
                    m_name = "imd_warning_level" if name == "IMD" else "cwc_river_level_m"
                    if _insert_env_obs(db, region, src, "live", m_name, val, "unit", now, 0.95, payload):
                        new_count += 1
                    src.connector_status = "active"
                    src.last_synced_at = now
                    src.freshness_status = "fresh"
                    src.last_error = None
                    statuses[name] = {"status": "active"}
                except Exception as exc:
                    src.connector_status = "unavailable"
                    src.last_error = str(exc)
                    src.consecutive_failures += 1
                    statuses[name] = {"status": "unavailable", "error": str(exc)}

    region.last_monitored_at = now
    db.commit()
    return {"region_id": str(region.id), "new_observations": new_count, "sources": statuses}
