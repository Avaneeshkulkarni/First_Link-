from uuid import UUID
from shapely.geometry import shape
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.geography import Area, RoadSegment, Shelter
from app.models.incident import IncidentArea
from app.models.intelligence import HazardObservation
from app.models.logistics import Warehouse
from app.schemas.gis import RoadSegmentAccessibility


def evaluate_road_accessibility(
    db: Session, incident_id: UUID, include_predicted: bool = False
) -> list[RoadSegmentAccessibility]:
    roads = db.scalars(select(RoadSegment)).all()
    q = select(HazardObservation).where(
        HazardObservation.incident_id == incident_id,
        HazardObservation.metric_name == "flood_depth",
        HazardObservation.geom_geojson.is_not(None),
    )
    if not include_predicted:
        q = q.where(HazardObservation.observation_layer == "observed")
    flood_obs = db.scalars(q).all()

    flood_shapes = []
    for obs in flood_obs:
        try:
            flood_shapes.append((shape(obs.geom_geojson), float(obs.metric_value)))
        except Exception:
            continue

    results: list[RoadSegmentAccessibility] = []
    for road in roads:
        max_depth = 0.0
        try:
            road_geom = shape(road.geom_geojson)
            for poly, depth in flood_shapes:
                if road_geom.intersects(poly):
                    max_depth = max(max_depth, depth)
        except Exception:
            pass

        if road.status == "closed":
            accessible = False
            reason = "Manually marked closed"
        elif max_depth > road.flood_threshold_m:
            accessible = False
            reason = f"Flood depth {max_depth:.2f}m exceeds threshold {road.flood_threshold_m:.2f}m"
        else:
            accessible = True
            reason = "Passable"

        results.append(
            RoadSegmentAccessibility(
                id=road.id,
                name=road.name,
                road_class=road.road_class,
                length_m=road.length_m,
                flood_threshold_m=road.flood_threshold_m,
                observed_flood_depth_m=round(max_depth, 2),
                is_accessible=accessible,
                reason=reason,
                geom_geojson=road.geom_geojson,
            )
        )
    return results


def build_incident_map_layers(db: Session, org_id: UUID, incident_id: UUID) -> dict:
    # 1. Areas linked to incident (or all areas if none linked yet)
    linked_ids = db.scalars(
        select(IncidentArea.area_id).where(IncidentArea.incident_id == incident_id)
    ).all()
    area_query = select(Area).where(Area.id.in_(linked_ids)) if linked_ids else select(Area)
    areas = db.scalars(area_query).all()

    area_features = [
        {
            "type": "Feature",
            "geometry": a.boundary_geojson
            or {"type": "Point", "coordinates": [a.centroid_lon, a.centroid_lat]},
            "properties": {
                "id": str(a.id),
                "name": a.name,
                "admin_level": a.admin_level,
                "population": a.population,
                "vulnerable_population": a.vulnerable_population,
            },
        }
        for a in areas
    ]

    # 2. Separate observed vs predicted flood polygons
    obs_list = db.scalars(
        select(HazardObservation).where(
            HazardObservation.incident_id == incident_id,
            HazardObservation.geom_geojson.is_not(None),
        )
    ).all()

    observed_flood = []
    predicted_flood = []
    for o in obs_list:
        feat = {
            "type": "Feature",
            "geometry": o.geom_geojson,
            "properties": {
                "id": str(o.id),
                "metric_name": o.metric_name,
                "metric_value": o.metric_value,
                "unit": o.unit,
                "data_origin": o.data_origin,
                "confidence": o.confidence,
                "observed_at": o.observed_at.isoformat(),
            },
        }
        if o.observation_layer == "predicted":
            predicted_flood.append(feat)
        else:
            observed_flood.append(feat)

    # 3. Roads with accessibility
    road_statuses = evaluate_road_accessibility(db, incident_id)
    road_features = [
        {
            "type": "Feature",
            "geometry": r.geom_geojson,
            "properties": {
                "id": str(r.id),
                "name": r.name,
                "road_class": r.road_class,
                "is_accessible": r.is_accessible,
                "observed_flood_depth_m": r.observed_flood_depth_m,
                "flood_threshold_m": r.flood_threshold_m,
                "reason": r.reason,
            },
        }
        for r in road_statuses
    ]

    # 4. Warehouses & Shelters
    warehouses = db.scalars(select(Warehouse).where(Warehouse.organization_id == org_id)).all()
    warehouse_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [w.lon, w.lat]},
            "properties": {
                "id": str(w.id),
                "name": w.name,
                "code": w.code,
                "status": w.status,
                "capacity_tons": w.capacity_tons,
            },
        }
        for w in warehouses
    ]

    shelters = db.scalars(select(Shelter).where(Shelter.organization_id == org_id)).all()
    shelter_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [s.lon, s.lat]},
            "properties": {
                "id": str(s.id),
                "name": s.name,
                "capacity": s.capacity,
                "current_occupancy": s.current_occupancy,
                "status": s.status,
            },
        }
        for s in shelters
    ]

    return {
        "areas": {"type": "FeatureCollection", "features": area_features},
        "observed_flood": {"type": "FeatureCollection", "features": observed_flood},
        "predicted_flood": {"type": "FeatureCollection", "features": predicted_flood},
        "roads": {"type": "FeatureCollection", "features": road_features},
        "warehouses": {"type": "FeatureCollection", "features": warehouse_features},
        "shelters": {"type": "FeatureCollection", "features": shelter_features},
    }
