from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.intelligence import Alert, HazardObservation, ImpactAssessment
from app.services.demand_service import generate_demand_forecasts
from app.services.gis_service import evaluate_road_accessibility
from app.services.impact_service import run_spatial_impact_assessment
from app.services.ws_manager import ws_manager


def evaluate_event_triggers(
    db: Session, incident: Incident, new_observations: list[HazardObservation]
) -> dict:
    """Threshold-gated event-driven intelligence reassessment & alerting."""
    if not new_observations:
        return {"impact_reassessed": False, "demand_reforecasted": False, "alerts_created": 0}

    alerts_created = 0
    significant_hazard = False

    for obs in new_observations:
        if obs.metric_name in ("precipitation_mm", "imd_rainfall_mm"):
            if obs.metric_value >= 50.0:
                db.add(
                    Alert(
                        organization_id=incident.organization_id,
                        incident_id=incident.id,
                        severity="critical",
                        alert_type="rainfall_threshold",
                        message=f"Critical rainfall observed: {obs.metric_value} {obs.unit}",
                        metric_value=obs.metric_value,
                        threshold_value=50.0,
                    )
                )
                alerts_created += 1
                significant_hazard = True
            elif obs.metric_value >= 25.0:
                db.add(
                    Alert(
                        organization_id=incident.organization_id,
                        incident_id=incident.id,
                        severity="warning",
                        alert_type="rainfall_threshold",
                        message=f"Heavy rainfall observed: {obs.metric_value} {obs.unit}",
                        metric_value=obs.metric_value,
                        threshold_value=25.0,
                    )
                )
                alerts_created += 1
                significant_hazard = True
        elif obs.metric_name == "river_water_level_m" and obs.metric_value >= 5.0:
            db.add(
                Alert(
                    organization_id=incident.organization_id,
                    incident_id=incident.id,
                    severity="critical",
                    alert_type="river_level",
                    message=f"River danger level crossed: {obs.metric_value}m",
                    metric_value=obs.metric_value,
                    threshold_value=5.0,
                )
            )
            alerts_created += 1
            significant_hazard = True
        elif obs.metric_name == "flood_depth" and obs.metric_value >= 0.5:
            significant_hazard = True

    impact_reassessed = False
    demand_reforecasted = False

    if significant_hazard:
        prev_pop = sum(
            a.affected_population
            for a in db.scalars(
                select(ImpactAssessment).where(ImpactAssessment.incident_id == incident.id)
            ).all()
        )
        new_assessments = run_spatial_impact_assessment(db, incident)
        impact_reassessed = len(new_assessments) > 0
        new_pop = sum(a.affected_population for a in new_assessments)

        # Only rerun demand forecasting if affected population changed by >= 5% or was 0
        if prev_pop == 0 or abs(new_pop - prev_pop) / max(prev_pop, 1) >= 0.05:
            generate_demand_forecasts(db, incident, model_type="baseline", horizon_days=3)
            demand_reforecasted = True

        roads = evaluate_road_accessibility(db, incident.id)
        blocked_count = sum(1 for r in roads if not r.is_accessible)
        if blocked_count > 0:
            db.add(
                Alert(
                    organization_id=incident.organization_id,
                    incident_id=incident.id,
                    severity="warning",
                    alert_type="road_closure",
                    message=f"{blocked_count} road segment(s) blocked by floodwaters",
                    metric_value=float(blocked_count),
                    threshold_value=1.0,
                )
            )
            alerts_created += 1

    db.commit()

    ws_manager.broadcast_sync(
        str(incident.id),
        {
            "type": "ingestion_update",
            "incident_id": str(incident.id),
            "new_observations": len(new_observations),
            "impact_reassessed": impact_reassessed,
            "demand_reforecasted": demand_reforecasted,
            "alerts_created": alerts_created,
        },
    )

    return {
        "impact_reassessed": impact_reassessed,
        "demand_reforecasted": demand_reforecasted,
        "alerts_created": alerts_created,
    }
