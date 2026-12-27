import hashlib
from datetime import UTC, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.disaster_modules.flood.ingestion import sync_data_source_registry
from app.ingestion.base import ConnectorResult, RawObservationRecord
from app.ingestion.connectors import ALL_CONNECTORS, CONNECTOR_BY_NAME
from app.models.geography import RoadSegment
from app.models.incident import Incident
from app.models.intelligence import DataSource, HazardObservation


def _compute_dedupe_key(source_name: str, rec: RawObservationRecord) -> str:
    # Bucket timestamp to 15-minute intervals for idempotent incremental ingestion
    ts_bucket = rec.observed_at.strftime("%Y%m%d%H") + f"{rec.observed_at.minute // 15:02d}"
    raw = f"{source_name}|{rec.metric_name}|{rec.observation_layer}|{ts_bucket}|{rec.geographic_coverage}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:48]


def _ensure_source_row(db: Session, source_name: str, interval_min: int) -> DataSource:
    src = db.scalar(select(DataSource).where(DataSource.name == source_name))
    if not src:
        src = DataSource(
            name=source_name,
            dataset=f"{source_name} Live Feed",
            url="https://open-meteo.com" if source_name == "Open-Meteo" else "",
            update_frequency=f"{interval_min}m",
            geographic_coverage="Global",
            license="Open",
            auth_required=False,
            refresh_interval_minutes=interval_min,
        )
        db.add(src)
        db.flush()
    return src


def ingest_incident_sources(
    db: Session,
    incident: Incident,
    source_names: list[str] | None = None,
) -> dict:
    """Run external connectors for an incident with deduplication and health tracking."""
    sync_data_source_registry(db)
    connectors = (
        [CONNECTOR_BY_NAME[n] for n in source_names if n in CONNECTOR_BY_NAME]
        if source_names
        else ALL_CONNECTORS
    )

    now = datetime.now(UTC)
    new_obs_list: list[HazardObservation] = []
    roads_upserted = 0
    source_statuses: dict[str, dict] = {}

    for conn in connectors:
        src = _ensure_source_row(db, conn.source_name, conn.refresh_interval_minutes)
        result: ConnectorResult = conn.fetch(incident)

        src.connector_status = result.status
        if result.status == "active":
            src.last_synced_at = now
            src.freshness_status = "fresh"
            src.last_error = None
            src.consecutive_failures = 0
        else:
            src.freshness_status = "stale" if src.last_synced_at else "unavailable"
            src.last_error = result.error_message
            src.consecutive_failures += 1

        for rec in result.observations:
            dkey = _compute_dedupe_key(conn.source_name, rec)
            exists = db.scalar(
                select(HazardObservation.id).where(
                    HazardObservation.incident_id == incident.id,
                    HazardObservation.dedupe_key == dkey,
                )
            )
            if exists:
                continue
            obs = HazardObservation(
                incident_id=incident.id,
                disaster_type=incident.disaster_type,
                source_id=src.id,
                data_origin=rec.data_origin,
                observation_layer=rec.observation_layer,
                metric_name=rec.metric_name,
                metric_value=rec.metric_value,
                unit=rec.unit,
                confidence=rec.confidence,
                observed_at=rec.observed_at,
                ingested_at=now,
                geographic_coverage=rec.geographic_coverage,
                dedupe_key=dkey,
                geom_geojson=rec.geom_geojson,
                raw_payload=rec.raw_payload,
            )
            db.add(obs)
            new_obs_list.append(obs)

        for r in result.road_segments:
            existing_road = db.scalar(select(RoadSegment).where(RoadSegment.osm_id == r["osm_id"]))
            if not existing_road:
                db.add(RoadSegment(**r))
                roads_upserted += 1

        source_statuses[conn.source_name] = {
            "status": result.status,
            "error": result.error_message,
            "observations_ingested": len(result.observations),
        }

    db.commit()
    for o in new_obs_list:
        db.refresh(o)

    # Event-driven intelligence evaluation
    from app.services.event_triggers import evaluate_event_triggers

    trigger_summary = evaluate_event_triggers(db, incident, new_obs_list)

    return {
        "incident_id": str(incident.id),
        "new_observations": len(new_obs_list),
        "roads_upserted": roads_upserted,
        "sources": source_statuses,
        "triggers": trigger_summary,
    }
