from datetime import UTC, datetime
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.ingestion.monitoring_providers import ingest_region_environment
from app.models.auth import User
from app.models.incident import Incident
from app.models.intelligence import Alert, DataSource, EnvironmentalObservation, MonitoredRegion, RiskAssessment
from app.services.risk_engine import evaluate_region_risks
from app.services.simulator_service import reset_simulation_data, run_simulation_scenario

router = APIRouter(prefix="/monitoring", tags=["Continuous Monitoring & Simulation"])


class RegionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    region_code: str = Field(default="IN", max_length=64)
    center_lat: float = Field(ge=-90, le=90)
    center_lon: float = Field(ge=-180, le=180)
    elevation_m: float = 100.0
    is_coastal: bool = False
    slope_susceptibility: float = Field(ge=0.0, le=1.0, default=0.2)
    population: int = Field(ge=0, default=250000)


class StateTransitionRequest(BaseModel):
    target_state: Literal["NORMAL", "WARNING", "ACTIVE_INCIDENT", "RECOVERY"]
    incident_title: str | None = None
    disaster_type: str = "flood"


class SimulateRequest(BaseModel):
    scenario_type: Literal[
        "normal",
        "increasing_rainfall",
        "rising_river",
        "flood",
        "cyclone",
        "landslide",
        "resource_shortage",
        "multi_location",
        "recovery",
    ]
    region_name: str = "Simulated Konkan Basin"
    center_lat: float = 17.65
    center_lon: float = 73.50
    is_coastal: bool = True
    slope_susceptibility: float = 0.75


@router.get("/regions")
def list_regions(
    include_simulated: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    q = select(MonitoredRegion).where(MonitoredRegion.organization_id == current_user.organization_id)
    if not include_simulated:
        q = q.where(MonitoredRegion.is_simulated.is_(False))
    regions = db.scalars(q.order_by(MonitoredRegion.name)).all()
    return [
        {
            "id": str(r.id),
            "name": r.name,
            "region_code": r.region_code,
            "center_lat": r.center_lat,
            "center_lon": r.center_lon,
            "is_coastal": r.is_coastal,
            "slope_susceptibility": r.slope_susceptibility,
            "population": r.population,
            "disaster_state": r.disaster_state,
            "active_incident_id": str(r.active_incident_id) if r.active_incident_id else None,
            "is_simulated": r.is_simulated,
            "last_monitored_at": r.last_monitored_at.isoformat() if r.last_monitored_at else None,
        }
        for r in regions
    ]


@router.post("/regions", status_code=201)
def create_region(
    payload: RegionCreateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    reg = MonitoredRegion(organization_id=current_user.organization_id, **payload.model_dump())
    db.add(reg)
    db.commit()
    db.refresh(reg)
    return {"id": str(reg.id), "name": reg.name, "disaster_state": reg.disaster_state}


@router.post("/regions/seed-defaults")
def seed_default_monitored_regions(
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    defaults = [
        ("Mumbai Coastal", "IN-MH-MUM", 19.0760, 72.8777, 14.0, True, 0.15, 12442373),
        ("Guwahati Brahmaputra", "IN-AS-GHY", 26.1445, 91.7362, 55.0, False, 0.35, 1116267),
        ("Wayanad Western Ghats", "IN-KL-WYD", 11.6854, 76.1320, 780.0, False, 0.85, 817420),
        ("Nagpur Vidarbha", "IN-MH-NGP", 21.1458, 79.0882, 310.0, False, 0.10, 2405665),
    ]
    existing = {
        r.name
        for r in db.scalars(
            select(MonitoredRegion).where(MonitoredRegion.organization_id == current_user.organization_id)
        ).all()
    }
    created = 0
    for name, code, lat, lon, elev, coastal, slope, pop in defaults:
        if name not in existing:
            db.add(
                MonitoredRegion(
                    organization_id=current_user.organization_id,
                    name=name,
                    region_code=code,
                    center_lat=lat,
                    center_lon=lon,
                    elevation_m=elev,
                    is_coastal=coastal,
                    slope_susceptibility=slope,
                    population=pop,
                    is_simulated=False,
                )
            )
            created += 1
    db.commit()
    return {"created": created}


@router.post("/sync")
def sync_all_regions(
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    regions = db.scalars(
        select(MonitoredRegion).where(
            MonitoredRegion.organization_id == current_user.organization_id,
            MonitoredRegion.is_simulated.is_(False),
        )
    ).all()
    results = []
    for reg in regions:
        ing = ingest_region_environment(db, reg)
        risks = evaluate_region_risks(db, reg, is_simulated=False)
        results.append({**ing, "risks_evaluated": len(risks), "disaster_state": reg.disaster_state})
    return {"regions_synced": len(results), "results": results}


@router.post("/regions/{region_id}/transition")
def transition_region_state(
    region_id: UUID,
    payload: StateTransitionRequest,
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> dict:
    reg = db.scalar(
        select(MonitoredRegion).where(
            MonitoredRegion.id == region_id,
            MonitoredRegion.organization_id == current_user.organization_id,
        )
    )
    if not reg:
        raise AppError(code="REGION_NOT_FOUND", message="Monitored region not found", status_code=404)

    if payload.target_state == "ACTIVE_INCIDENT" and not reg.active_incident_id:
        inc = Incident(
            organization_id=current_user.organization_id,
            disaster_type=payload.disaster_type,
            title=payload.incident_title or f"{reg.name} {payload.disaster_type.title()} Response",
            region_name=reg.name,
            severity="high",
            status="active",
            center_lat=reg.center_lat,
            center_lon=reg.center_lon,
            is_demo=reg.is_simulated,
        )
        db.add(inc)
        db.flush()
        reg.active_incident_id = inc.id
    elif payload.target_state == "RECOVERY" and reg.active_incident_id:
        inc = db.scalar(select(Incident).where(Incident.id == reg.active_incident_id))
        if inc:
            inc.status = "closed"
            inc.closed_at = datetime.now(UTC)
    elif payload.target_state == "NORMAL":
        reg.active_incident_id = None

    reg.disaster_state = payload.target_state
    db.commit()
    return {"region_id": str(reg.id), "disaster_state": reg.disaster_state}


@router.get("/overview")
def get_monitoring_overview(
    include_simulated: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    org_id = current_user.organization_id
    r_q = select(MonitoredRegion).where(MonitoredRegion.organization_id == org_id)
    if not include_simulated:
        r_q = r_q.where(MonitoredRegion.is_simulated.is_(False))
    regions = db.scalars(r_q.order_by(MonitoredRegion.name)).all()

    risk_q = select(RiskAssessment).where(RiskAssessment.organization_id == org_id)
    if not include_simulated:
        risk_q = risk_q.where(RiskAssessment.is_simulated.is_(False))
    all_risks = db.scalars(risk_q.order_by(RiskAssessment.assessed_at.desc())).all()

    # Keep latest assessment per (region_id, hazard_type)
    latest_risks: dict[tuple, RiskAssessment] = {}
    for rk in all_risks:
        key = (rk.region_id, rk.hazard_type)
        if key not in latest_risks:
            latest_risks[key] = rk

    reg_by_id = {r.id: r for r in regions}
    ranked_risks = sorted(
        [
            {
                "region_id": str(rk.region_id),
                "region_name": reg_by_id[rk.region_id].name if rk.region_id in reg_by_id else "Unknown",
                "hazard_type": rk.hazard_type,
                "risk_level": rk.risk_level,
                "risk_score": rk.risk_score,
                "trend": rk.trend,
                "is_developing_threat": rk.is_developing_threat,
                "classification": rk.classification,
                "contributing_factors": rk.contributing_factors,
                "limitations": rk.limitations,
                "recommended_actions": rk.recommended_actions,
                "is_simulated": rk.is_simulated,
                "assessed_at": rk.assessed_at.isoformat(),
            }
            for rk in latest_risks.values()
            if rk.region_id in reg_by_id
        ],
        key=lambda x: x["risk_score"],
        reverse=True,
    )

    developing_threats = [r for r in ranked_risks if r["is_developing_threat"]]
    elevated_regions = len({r["region_id"] for r in ranked_risks if r["risk_level"] in ("high", "critical")})

    # Latest weather/river snapshot per region
    region_snapshots = []
    for reg in regions:
        obs = db.scalars(
            select(EnvironmentalObservation)
            .where(EnvironmentalObservation.region_id == reg.id)
            .order_by(EnvironmentalObservation.observed_at.desc())
            .limit(20)
        ).all()
        metrics = {}
        for o in obs:
            if o.metric_name not in metrics:
                metrics[o.metric_name] = {
                    "value": o.metric_value,
                    "unit": o.unit,
                    "origin": o.data_origin,
                    "source": o.source_name,
                    "observed_at": o.observed_at.isoformat(),
                }
        region_snapshots.append(
            {
                "id": str(reg.id),
                "name": reg.name,
                "region_code": reg.region_code,
                "center_lat": reg.center_lat,
                "center_lon": reg.center_lon,
                "disaster_state": reg.disaster_state,
                "is_simulated": reg.is_simulated,
                "last_monitored_at": reg.last_monitored_at.isoformat() if reg.last_monitored_at else None,
                "metrics": metrics,
            }
        )

    alerts_q = select(Alert).where(Alert.organization_id == org_id)
    if not include_simulated:
        alerts_q = alerts_q.where(Alert.is_simulated.is_(False))
    alerts = db.scalars(alerts_q.order_by(Alert.triggered_at.desc()).limit(25)).all()

    sources = db.scalars(select(DataSource).order_by(DataSource.name)).all()
    last_syncs = [s.last_synced_at for s in sources if s.last_synced_at]

    return {
        "kpis": {
            "monitored_regions": len(regions),
            "elevated_risk_regions": elevated_regions,
            "active_alerts": sum(1 for a in alerts if not a.is_acknowledged),
            "healthy_feeds": sum(1 for s in sources if s.connector_status == "active"),
            "total_feeds": len(sources),
            "last_successful_sync": max(last_syncs).isoformat() if last_syncs else None,
        },
        "regions": region_snapshots,
        "regional_risks": ranked_risks,
        "developing_threats": developing_threats,
        "alerts": [
            {
                "id": str(a.id),
                "severity": a.severity,
                "alert_type": a.alert_type,
                "message": a.message,
                "is_acknowledged": a.is_acknowledged,
                "is_simulated": a.is_simulated,
                "triggered_at": a.triggered_at.isoformat(),
            }
            for a in alerts
        ],
        "data_sources": [
            {
                "id": str(s.id),
                "name": s.name,
                "connector_status": s.connector_status,
                "freshness_status": s.freshness_status,
                "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
                "last_error": s.last_error,
                "refresh_interval_minutes": s.refresh_interval_minutes,
            }
            for s in sources
        ],
    }


@router.post("/simulate")
def simulate_disaster_lifecycle(
    payload: SimulateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    return run_simulation_scenario(
        db,
        current_user,
        scenario_type=payload.scenario_type,
        region_name=payload.region_name,
        center_lat=payload.center_lat,
        center_lon=payload.center_lon,
        is_coastal=payload.is_coastal,
        slope_susceptibility=payload.slope_susceptibility,
    )


@router.post("/simulate/reset")
def reset_simulation(
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    return reset_simulation_data(db, current_user)
