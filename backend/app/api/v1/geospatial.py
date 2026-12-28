from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.disaster_modules.examples import list_real_data_examples, seed_real_data_example
from app.disaster_modules.flood.ingestion import (
    ingest_live_open_meteo_rainfall,
    seed_maharashtra_flood_context,
    sync_data_source_registry,
)
from app.ingestion.pipeline import ingest_incident_sources
from app.models.auth import User
from app.models.geography import Area
from app.models.incident import Incident
from app.models.intelligence import Alert, DataSource, HazardObservation
from app.schemas.disaster import AreaCreateRequest, AreaResponse
from app.schemas.gis import (
    AlertResponse,
    DataSourceResponse,
    HazardObservationCreateRequest,
    HazardObservationResponse,
    RoadSegmentAccessibility,
    SeedMaharashtraResponse,
)
from app.services.gis_service import build_incident_map_layers, evaluate_road_accessibility
from app.services.routing_service import find_shortest_route

router = APIRouter(prefix="/geospatial", tags=["Geospatial & Flood Intelligence"])


@router.get("/areas", response_model=list[AreaResponse])
def list_areas(
    admin_level: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AreaResponse]:
    q = select(Area)
    if admin_level:
        q = q.where(Area.admin_level == admin_level)
    areas = db.scalars(q.order_by(Area.name)).all()
    return [AreaResponse.model_validate(a) for a in areas]


@router.post("/areas", response_model=AreaResponse, status_code=201)
def create_area(
    payload: AreaCreateRequest,
    _: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> AreaResponse:
    area = Area(**payload.model_dump())
    db.add(area)
    db.commit()
    db.refresh(area)
    return AreaResponse.model_validate(area)


@router.get("/data-sources", response_model=list[DataSourceResponse])
def list_data_sources(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DataSourceResponse]:
    sources = sync_data_source_registry(db)
    return [DataSourceResponse.model_validate(s) for s in sources]


@router.post("/seed-maharashtra", response_model=SeedMaharashtraResponse)
def seed_maharashtra_demo(
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> SeedMaharashtraResponse:
    return seed_maharashtra_flood_context(db, current_user)


@router.get("/examples")
def get_real_data_examples(
    _: User = Depends(get_current_user),
) -> list[dict]:
    return list_real_data_examples()


@router.post("/seed-example/{example_key}")
def seed_real_data_example_endpoint(
    example_key: str,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return seed_real_data_example(db, current_user, example_key)
    except ValueError as exc:
        raise AppError(status_code=status.HTTP_404_NOT_FOUND, code="EXAMPLE_NOT_FOUND", message=str(exc)) from exc


@router.get("/incidents/{incident_id}/layers")
def get_incident_layers(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    return build_incident_map_layers(db, current_user.organization_id, incident_id)


@router.get("/incidents/{incident_id}/roads/accessibility", response_model=list[RoadSegmentAccessibility])
def get_road_accessibility(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoadSegmentAccessibility]:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    return evaluate_road_accessibility(db, incident_id)


@router.get("/incidents/{incident_id}/route")
def get_shortest_accessible_route(
    incident_id: UUID,
    origin_node: str = Query(...),
    target_node: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    return find_shortest_route(db, incident_id, origin_node, target_node)


@router.get("/incidents/{incident_id}/observations", response_model=list[HazardObservationResponse])
def list_observations(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HazardObservationResponse]:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    obs = db.scalars(
        select(HazardObservation)
        .where(HazardObservation.incident_id == incident_id)
        .order_by(HazardObservation.observed_at.desc())
    ).all()
    return [HazardObservationResponse.model_validate(o) for o in obs]


@router.post("/incidents/{incident_id}/observations", response_model=HazardObservationResponse, status_code=201)
def create_observation(
    incident_id: UUID,
    payload: HazardObservationCreateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> HazardObservationResponse:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    source_id = None
    if payload.source_name:
        src = db.scalar(select(DataSource).where(DataSource.name == payload.source_name))
        if src:
            source_id = src.id
    obs = HazardObservation(
        incident_id=incident_id,
        disaster_type=payload.disaster_type,
        source_id=source_id,
        data_origin=payload.data_origin,
        observation_layer=payload.observation_layer,
        metric_name=payload.metric_name,
        metric_value=payload.metric_value,
        unit=payload.unit,
        confidence=payload.confidence,
        geom_geojson=payload.geom_geojson,
        raw_payload=payload.raw_payload,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return HazardObservationResponse.model_validate(obs)


@router.post("/incidents/{incident_id}/ingest-rainfall", response_model=HazardObservationResponse, status_code=201)
def ingest_rainfall_observation(
    incident_id: UUID,
    lat: float = Query(default=16.705, ge=-90, le=90),
    lon: float = Query(default=74.2433, ge=-180, le=180),
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> HazardObservationResponse:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    try:
        obs = ingest_live_open_meteo_rainfall(db, incident_id, lat=lat, lon=lon)
    except Exception as exc:
        raise AppError(
            code="EXTERNAL_SOURCE_UNAVAILABLE",
            message=f"Live Open-Meteo ingestion failed: {exc}",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc
    return HazardObservationResponse.model_validate(obs)


@router.post("/incidents/{incident_id}/ingest")
def trigger_incident_ingestion(
    incident_id: UUID,
    sources: list[str] | None = Query(default=None),
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    inc = _ensure_org_incident(db, current_user.organization_id, incident_id)
    return ingest_incident_sources(db, inc, source_names=sources)


@router.get("/incidents/{incident_id}/alerts", response_model=list[AlertResponse])
def list_incident_alerts(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AlertResponse]:
    _ensure_org_incident(db, current_user.organization_id, incident_id)
    rows = db.scalars(
        select(Alert).where(Alert.incident_id == incident_id).order_by(Alert.triggered_at.desc())
    ).all()
    return [AlertResponse.model_validate(a) for a in rows]


@router.patch("/alerts/{alert_id}/acknowledge", response_model=AlertResponse)
def acknowledge_alert(
    alert_id: UUID,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> AlertResponse:
    alert = db.scalar(
        select(Alert).where(Alert.id == alert_id, Alert.organization_id == current_user.organization_id)
    )
    if not alert:
        raise AppError(code="ALERT_NOT_FOUND", message="Alert not found", status_code=status.HTTP_404_NOT_FOUND)
    alert.is_acknowledged = True
    db.commit()
    db.refresh(alert)
    return AlertResponse.model_validate(alert)


def _ensure_org_incident(db: Session, org_id: UUID, incident_id: UUID) -> Incident:
    inc = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id))
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return inc
