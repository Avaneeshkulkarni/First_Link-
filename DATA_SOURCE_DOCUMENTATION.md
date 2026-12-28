# DisasterMind — Data Source Documentation

| Provider | Endpoint / Feed | Auth | Refresh Interval | Key Fields Ingested | Access Limitations & Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo Weather** | `https://api.open-meteo.com/v1/forecast` | None (Free) | 15 min | `precipitation`, `wind_speed_10m`, `wind_gusts_10m`, `surface_pressure`, `temperature_2m`, `apparent_temperature`, `soil_moisture_0_to_7cm` | Point-coordinate gridded weather; localized convective cells may vary. |
| **GloFAS (Open-Meteo Flood API)** | `https://flood-api.open-meteo.com/v1/flood` | None (Free) | 360 min (6h) | `river_discharge`, `river_discharge_mean` ($\text{m}^3/\text{s}$) | Global 0.05° river network model; not a substitute for local CWC gauge telemetry. |
| **Copernicus EMS Rapid Mapping** | `https://mapping.emergency.copernicus.eu/activations/feed/` | None (RSS) | 60 min | Active emergency activation `<item>` feed count & titles | Event-driven RSS; GFM raster API requires Copernicus Data Space token (`COPERNICUS_TOKEN`). |
| **OpenStreetMap Overpass** | `https://overpass-api.de/api/interpreter` | None (ODbL) | 360 min | `highway` ways (`primary`, `secondary`, `trunk`) & coordinates | Subject to Overpass fair-use rate limits; queries bounded to incident bbox. |
| **WorldPop** | `https://hub.worldpop.org/rest/data/pop/wpgp?iso3=IND` | None (CC-BY-4.0) | 1440 min (24h) | Dataset catalog year & GeoTIFF metadata | Full raster zonal stats require downloading ~100MB+ GeoTIFFs and `rasterio`. |
| **NASA GPM IMERG** | `https://cmr.earthdata.nasa.gov/search/granules.json` | `NASA_EARTHDATA_TOKEN` | 30 min | `GPM_3IMERGHH` granule metadata | Reports `auth_required` when `NASA_EARTHDATA_TOKEN` is unset. |
| **IMD (India Met. Dept.)** | Configurable via `IMD_ENDPOINT_URL` | Configurable | 180 min | `rainfall_mm` / `imd_warning_level` | No stable public SLA REST API; reports `unconfigured` / `unavailable` if unset or unreachable. |
| **CWC / India-WRIS** | Configurable via `CWC_ENDPOINT_URL` | Configurable | 60 min | `water_level_m` / `cwc_river_level_m` | No stable public SLA REST API; reports `unconfigured` / `unavailable` if unset or unreachable. |

## Provenance Fields Stored on Every Observation
- `source_name` & `source_id`
- `observed_at` (measurement timestamp)
- `ingested_at` (pipeline ingestion timestamp)
- `data_origin` (`live` | `forecast` | `historical` | `simulated`)
- `is_simulated` (`Boolean`, strictly separating simulated data from real observations)
- `dedupe_key` (`sha256` 15-minute bucketed key enforcing idempotent ingestion)
