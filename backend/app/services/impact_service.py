from uuid import UUID
from shapely.geometry import shape
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.models.geography import Area
from app.models.incident import Incident, IncidentArea
from app.models.intelligence import HazardObservation, ImpactAssessment
from app.services.gis_service import evaluate_road_accessibility

# Approximate km^2 per deg^2 at ~16.7 deg N (Maharashtra)
DEG2_TO_SQKM = 111.0 * 106.3


def run_spatial_impact_assessment(db: Session, incident: Incident) -> list[ImpactAssessment]:
    """Compute deterministic spatial exposure per area from observed/predicted flood polygons."""
    links = db.scalars(
        select(IncidentArea)
        .options(joinedload(IncidentArea.area))
        .where(IncidentArea.incident_id == incident.id)
    ).all()
    if not links:
        return []

    obs_list = db.scalars(
        select(HazardObservation).where(
            HazardObservation.incident_id == incident.id,
            HazardObservation.geom_geojson.is_not(None),
        )
    ).all()

    road_acc = evaluate_road_accessibility(db, incident.id)
    blocked_roads = sum(1 for r in road_acc if not r.is_accessible)
    road_disruption_pct = round((blocked_roads / len(road_acc) * 100.0) if road_acc else 0.0, 2)

    severity_exposure_floor = {"low": 0.05, "moderate": 0.12, "high": 0.22, "critical": 0.35}.get(
        incident.severity, 0.15
    )

    flood_polys = []
    has_synthetic = False
    has_observed = False
    for o in obs_list:
        if o.data_origin == "synthetic_demo":
            has_synthetic = True
        else:
            has_observed = True
        try:
            flood_polys.append((shape(o.geom_geojson), o.observation_layer, o.confidence))
        except Exception:
            continue

    db.execute(delete(ImpactAssessment).where(ImpactAssessment.incident_id == incident.id))
    results: list[ImpactAssessment] = []

    for link in links:
        area: Area = link.area
        flooded_sqkm = 0.0
        exposure_ratio = 0.0
        avg_conf = 0.72

        if area.boundary_geojson and flood_polys:
            try:
                area_geom = shape(area.boundary_geojson)
                area_deg2 = max(area_geom.area, 1e-6)
                inter_deg2 = 0.0
                confs = []
                for poly, _, conf in flood_polys:
                    inter = area_geom.intersection(poly)
                    if not inter.is_empty:
                        inter_deg2 += inter.area
                        confs.append(conf)
                exposure_ratio = min(inter_deg2 / area_deg2, 1.0)
                flooded_sqkm = round(inter_deg2 * DEG2_TO_SQKM, 2)
                if confs:
                    avg_conf = round(sum(confs) / len(confs), 2)
            except Exception:
                pass

        effective_ratio = max(exposure_ratio, severity_exposure_floor * (1.2 if link.impact_status == "high_risk" else 0.7))
        affected_pop = int(round(area.population * min(effective_ratio, 1.0)))
        high_risk_pop = int(round(area.vulnerable_population * min(effective_ratio * 1.15, 1.0)))

        assessment_type = "observed" if (has_observed and not has_synthetic) else "synthetic_demo"
        data_quality = "synthetic_demo" if has_synthetic else ("observed" if has_observed else "baseline_estimate")

        rec = ImpactAssessment(
            incident_id=incident.id,
            area_id=area.id,
            assessment_type=assessment_type,
            affected_population=affected_pop,
            high_risk_population=high_risk_pop,
            flooded_area_sqkm=flooded_sqkm,
            road_disruption_pct=road_disruption_pct,
            confidence_score=avg_conf,
            data_quality_flag=data_quality,
            model_version="spatial-exposure-v1",
        )
        db.add(rec)
        results.append(rec)

    db.commit()
    for r in results:
        db.refresh(r)
    return results
