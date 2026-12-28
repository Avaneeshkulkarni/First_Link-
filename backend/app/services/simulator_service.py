from datetime import UTC, datetime
from uuid import uuid4
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.geography import Area
from app.models.incident import Incident, IncidentArea
from app.models.intelligence import Alert, EnvironmentalObservation, MonitoredRegion, RiskAssessment
from app.models.operations import IncidentWorkflow
from app.services.incident_orchestrator import orchestrate_incident_workflow
from app.services.risk_engine import evaluate_region_risks

SCENARIO_PRESETS: dict[str, dict] = {
    "normal": {
        "metrics": {
            "precipitation_1h_mm": 1.2,
            "precipitation_24h_mm": 8.0,
            "precipitation_72h_mm": 18.0,
            "forecast_precip_24h_mm": 6.0,
            "wind_speed_kmh": 14.0,
            "wind_gusts_kmh": 22.0,
            "surface_pressure_hpa": 1012.0,
            "temperature_max_c": 30.0,
            "apparent_temp_max_c": 32.0,
            "soil_moisture_m3m3": 0.25,
            "river_discharge_m3s": 120.0,
            "river_discharge_mean_m3s": 115.0,
        },
        "target_state": "NORMAL",
        "create_incident": False,
    },
    "increasing_rainfall": {
        "metrics": {
            "precipitation_1h_mm": 38.0,
            "precipitation_24h_mm": 95.0,
            "precipitation_72h_mm": 165.0,
            "forecast_precip_24h_mm": 85.0,
            "wind_speed_kmh": 28.0,
            "wind_gusts_kmh": 42.0,
            "surface_pressure_hpa": 1004.0,
            "temperature_max_c": 27.0,
            "apparent_temp_max_c": 29.0,
            "soil_moisture_m3m3": 0.38,
            "river_discharge_m3s": 240.0,
            "river_discharge_mean_m3s": 120.0,
        },
        "target_state": "WARNING",
        "create_incident": False,
    },
    "rising_river": {
        "metrics": {
            "precipitation_1h_mm": 22.0,
            "precipitation_24h_mm": 110.0,
            "precipitation_72h_mm": 230.0,
            "forecast_precip_24h_mm": 70.0,
            "wind_speed_kmh": 20.0,
            "wind_gusts_kmh": 30.0,
            "surface_pressure_hpa": 1006.0,
            "temperature_max_c": 26.0,
            "apparent_temp_max_c": 28.0,
            "soil_moisture_m3m3": 0.42,
            "river_discharge_m3s": 420.0,
            "river_discharge_mean_m3s": 120.0,
        },
        "target_state": "WARNING",
        "create_incident": False,
    },
    "flood": {
        "metrics": {
            "precipitation_1h_mm": 58.0,
            "precipitation_24h_mm": 185.0,
            "precipitation_72h_mm": 340.0,
            "forecast_precip_24h_mm": 120.0,
            "wind_speed_kmh": 35.0,
            "wind_gusts_kmh": 55.0,
            "surface_pressure_hpa": 999.0,
            "temperature_max_c": 25.0,
            "apparent_temp_max_c": 27.0,
            "soil_moisture_m3m3": 0.46,
            "river_discharge_m3s": 610.0,
            "river_discharge_mean_m3s": 120.0,
        },
        "target_state": "ACTIVE_INCIDENT",
        "create_incident": True,
        "disaster_type": "flood",
    },
    "cyclone": {
        "metrics": {
            "precipitation_1h_mm": 45.0,
            "precipitation_24h_mm": 160.0,
            "precipitation_72h_mm": 210.0,
            "forecast_precip_24h_mm": 140.0,
            "wind_speed_kmh": 115.0,
            "wind_gusts_kmh": 148.0,
            "surface_pressure_hpa": 978.0,
            "temperature_max_c": 28.0,
            "apparent_temp_max_c": 31.0,
            "soil_moisture_m3m3": 0.35,
            "river_discharge_m3s": 180.0,
            "river_discharge_mean_m3s": 120.0,
        },
        "target_state": "ACTIVE_INCIDENT",
        "create_incident": True,
        "disaster_type": "cyclone",
    },
    "landslide": {
        "metrics": {
            "precipitation_1h_mm": 48.0,
            "precipitation_24h_mm": 140.0,
            "precipitation_72h_mm": 290.0,
            "forecast_precip_24h_mm": 65.0,
            "wind_speed_kmh": 25.0,
            "wind_gusts_kmh": 40.0,
            "surface_pressure_hpa": 1005.0,
            "temperature_max_c": 22.0,
            "apparent_temp_max_c": 23.0,
            "soil_moisture_m3m3": 0.48,
            "river_discharge_m3s": 150.0,
            "river_discharge_mean_m3s": 120.0,
        },
        "target_state": "ACTIVE_INCIDENT",
        "create_incident": True,
        "disaster_type": "flood",
    },
}


def run_simulation_scenario(
    db: Session,
    actor: User,
    scenario_type: str,
    region_name: str = "Simulated Konkan Basin",
    center_lat: float = 17.65,
    center_lon: float = 73.50,
    is_coastal: bool = True,
    slope_susceptibility: float = 0.75,
) -> dict:
    """Inject controlled synthetic observations into isolated simulated regions and run risk/state pipeline."""
    now = datetime.now(UTC)

    if scenario_type == "recovery":
        sim_regions = db.scalars(
            select(MonitoredRegion).where(
                MonitoredRegion.organization_id == actor.organization_id,
                MonitoredRegion.is_simulated.is_(True),
            )
        ).all()
        for reg in sim_regions:
            if reg.active_incident_id:
                inc = db.scalar(select(Incident).where(Incident.id == reg.active_incident_id))
                if inc:
                    inc.status = "closed"
                    inc.closed_at = now
            reg.disaster_state = "RECOVERY"
        db.commit()
        return {"scenario_type": "recovery", "regions_updated": len(sim_regions), "state": "RECOVERY"}

    targets = (
        [
            (f"{region_name} (North)", center_lat + 0.35, center_lon - 0.1, is_coastal, slope_susceptibility),
            (f"{region_name} (South)", center_lat - 0.35, center_lon + 0.1, is_coastal, slope_susceptibility),
        ]
        if scenario_type == "multi_location"
        else [(region_name, center_lat, center_lon, is_coastal, slope_susceptibility)]
    )
    preset_key = "flood" if scenario_type in ("multi_location", "resource_shortage") else scenario_type
    preset = SCENARIO_PRESETS.get(preset_key, SCENARIO_PRESETS["normal"])

    regions_out = []
    for r_name, lat, lon, coastal, slope in targets:
        reg = db.scalar(
            select(MonitoredRegion).where(
                MonitoredRegion.organization_id == actor.organization_id,
                MonitoredRegion.name == r_name,
                MonitoredRegion.is_simulated.is_(True),
            )
        )
        if not reg:
            reg = MonitoredRegion(
                organization_id=actor.organization_id,
                name=r_name,
                region_code="SIM",
                center_lat=lat,
                center_lon=lon,
                is_coastal=coastal,
                slope_susceptibility=slope,
                population=320000,
                disaster_state="NORMAL",
                is_simulated=True,
            )
            db.add(reg)
            db.flush()

        for m_name, m_val in preset["metrics"].items():
            db.add(
                EnvironmentalObservation(
                    region_id=reg.id,
                    source_name="DisasterMind-Simulator",
                    data_origin="simulated",
                    metric_name=m_name,
                    metric_value=m_val,
                    unit="unit",
                    confidence=1.0,
                    observed_at=now,
                    ingested_at=now,
                    is_simulated=True,
                    dedupe_key=f"sim-{uuid4().hex[:16]}",
                )
            )
        reg.last_monitored_at = now
        db.flush()

        if preset.get("create_incident") and not reg.active_incident_id:
            inc = Incident(
                organization_id=actor.organization_id,
                disaster_type=preset.get("disaster_type", "flood"),
                title=f"[SIMULATED] {scenario_type.replace('_', ' ').title()} — {r_name}",
                region_name=r_name,
                severity="critical",
                status="active",
                description="Simulated emergency incident generated by the DisasterMind Scenario Simulator.",
                center_lat=lat,
                center_lon=lon,
                bbox_json=[lon - 0.15, lat - 0.15, lon + 0.15, lat + 0.15],
                is_demo=True,
                metadata_json={"is_simulated": True, "scenario_type": scenario_type},
            )
            db.add(inc)
            db.flush()

            area = Area(
                name=f"{r_name} Zone",
                admin_level="district",
                population=reg.population,
                households=reg.population // 5,
                vulnerable_population=int(reg.population * 0.18),
                centroid_lat=lat,
                centroid_lon=lon,
            )
            db.add(area)
            db.flush()
            db.add(
                IncidentArea(
                    incident_id=inc.id,
                    area_id=area.id,
                    impact_status="high_risk",
                    observed_severity="critical",
                )
            )
            reg.active_incident_id = inc.id

        db.commit()
        risks = evaluate_region_risks(db, reg, is_simulated=True)
        wf_status = None
        if reg.active_incident_id and preset.get("create_incident"):
            inc_obj = db.scalar(select(Incident).where(Incident.id == reg.active_incident_id))
            if inc_obj:
                wf = orchestrate_incident_workflow(db, inc_obj, actor=actor, region=reg)
                wf_status = wf.status
        regions_out.append(
            {
                "region_id": str(reg.id),
                "name": reg.name,
                "disaster_state": reg.disaster_state,
                "active_incident_id": str(reg.active_incident_id) if reg.active_incident_id else None,
                "workflow_status": wf_status,
                "highest_risk": max((r.risk_score for r in risks), default=0.0),
            }
        )

    return {"scenario_type": scenario_type, "is_simulated": True, "regions": regions_out}


def reset_simulation_data(db: Session, actor: User) -> dict:
    """Remove only simulator-created records (including their areas) while keeping the Maharashtra demo intact."""
    org_id = actor.organization_id
    db.execute(delete(IncidentWorkflow).where(IncidentWorkflow.organization_id == org_id, IncidentWorkflow.is_simulated.is_(True)))
    db.execute(delete(Alert).where(Alert.organization_id == org_id, Alert.is_simulated.is_(True)))
    db.execute(delete(RiskAssessment).where(RiskAssessment.organization_id == org_id, RiskAssessment.is_simulated.is_(True)))

    sim_regions = db.scalars(
        select(MonitoredRegion).where(MonitoredRegion.organization_id == org_id, MonitoredRegion.is_simulated.is_(True))
    ).all()
    sim_region_ids = [r.id for r in sim_regions]
    sim_inc_ids = {r.active_incident_id for r in sim_regions if r.active_incident_id}

    # Also include any org incidents explicitly tagged is_simulated=True in metadata_json
    org_incidents = db.scalars(select(Incident).where(Incident.organization_id == org_id)).all()
    for inc in org_incidents:
        if (inc.metadata_json or {}).get("is_simulated") is True:
            sim_inc_ids.add(inc.id)

    sim_area_ids = set()
    if sim_inc_ids:
        sim_area_ids = set(
            db.scalars(select(IncidentArea.area_id).where(IncidentArea.incident_id.in_(sim_inc_ids))).all()
        )
        # Protect any area also used by a non-simulator incident (e.g. Maharashtra demo)
        protected_area_ids = set(
            db.scalars(select(IncidentArea.area_id).where(IncidentArea.incident_id.notin_(sim_inc_ids))).all()
        )
        sim_area_ids -= protected_area_ids

    if sim_region_ids:
        db.execute(delete(EnvironmentalObservation).where(EnvironmentalObservation.region_id.in_(sim_region_ids)))
        db.execute(delete(MonitoredRegion).where(MonitoredRegion.id.in_(sim_region_ids)))
    if sim_inc_ids:
        db.execute(delete(Incident).where(Incident.id.in_(sim_inc_ids)))
    if sim_area_ids:
        db.execute(delete(Area).where(Area.id.in_(sim_area_ids)))

    db.commit()
    return {
        "reset": True,
        "simulated_regions_removed": len(sim_region_ids),
        "simulated_incidents_removed": len(sim_inc_ids),
        "simulated_areas_removed": len(sim_area_ids),
    }
