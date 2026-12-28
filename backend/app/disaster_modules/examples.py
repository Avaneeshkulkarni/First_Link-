from datetime import UTC, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.disaster_modules.flood.ingestion import sync_data_source_registry
from app.ingestion.monitoring_providers import ingest_region_environment
from app.models.auth import User
from app.models.geography import Area, RoadSegment, Shelter
from app.models.incident import Incident, IncidentArea
from app.models.intelligence import EnvironmentalObservation, HazardObservation, MonitoredRegion
from app.models.logistics import Commodity, Inventory, Warehouse
from app.services.risk_engine import evaluate_region_risks


REAL_DATA_EXAMPLES: dict[str, dict] = {
    "assam_brahmaputra": {
        "key": "assam_brahmaputra",
        "title": "Assam Brahmaputra Flood (Guwahati–Kamrup)",
        "disaster_type": "flood",
        "region_name": "Assam (Brahmaputra Basin)",
        "region_code": "IN-AS-GHY",
        "center_lat": 26.1445,
        "center_lon": 91.7362,
        "elevation_m": 55.0,
        "is_coastal": False,
        "slope_susceptibility": 0.35,
        "population": 1116267,
        "bbox": [91.45, 25.98, 92.05, 26.28],
        "description": "Brahmaputra river basin monitoring & emergency logistics context using live Open-Meteo, GloFAS discharge, and Copernicus EMS feeds.",
        "areas": [
            ("Kamrup Metro (Guwahati)", "district", 1253938, 285000, 145000, 26.1445, 91.7362),
            ("North Guwahati", "taluka", 185000, 41000, 28000, 26.1950, 91.7100),
            ("Sonapur", "taluka", 142000, 31000, 22000, 26.1150, 91.9700),
            ("Palasbari", "taluka", 210000, 46000, 34000, 26.1250, 91.5150),
        ],
        "warehouses": [
            ("Guwahati Regional Relief Depot", "WH-GHY-01", 1400.0, 26.1360, 91.7900),
            ("Jorhat Upper Assam Hub", "WH-JRH-01", 950.0, 26.7509, 94.2037),
        ],
        "roads": [
            ("NH-27 Guwahati–Sonapur", "primary", "WH-GHY-01", "Sonapur", 22000.0, 60.0, 0.9, [[91.7900, 26.1360], [91.9700, 26.1150]]),
            ("Saraighat Brahmaputra Bridge", "primary", "Kamrup Metro (Guwahati)", "North Guwahati", 8500.0, 50.0, 0.6, [[91.7362, 26.1445], [91.7100, 26.1950]]),
            ("NH-17 Guwahati–Palasbari", "secondary", "Kamrup Metro (Guwahati)", "Palasbari", 24000.0, 45.0, 0.7, [[91.7362, 26.1445], [91.5150, 26.1250]]),
        ],
    },
    "kerala_wayanad": {
        "key": "kerala_wayanad",
        "title": "Kerala Western Ghats Landslide & Rain (Wayanad)",
        "disaster_type": "landslide",
        "region_name": "Kerala (Wayanad Western Ghats)",
        "region_code": "IN-KL-WYD",
        "center_lat": 11.6854,
        "center_lon": 76.1320,
        "elevation_m": 780.0,
        "is_coastal": False,
        "slope_susceptibility": 0.85,
        "population": 817420,
        "bbox": [75.95, 11.48, 76.35, 11.85],
        "description": "Western Ghats steep-slope landslide & extreme rainfall monitoring grounded in live Open-Meteo & Copernicus EMS feeds.",
        "areas": [
            ("Vythiri", "taluka", 215000, 52000, 39000, 11.5520, 76.0410),
            ("Meppadi", "taluka", 118000, 28500, 24000, 11.5570, 76.1340),
            ("Mananthavady", "taluka", 248000, 59000, 42000, 11.8014, 76.0044),
            ("Sulthan Bathery", "taluka", 236000, 56000, 35000, 11.6620, 76.2560),
        ],
        "warehouses": [
            ("Kalpetta Relief Depot", "WH-WND-01", 750.0, 11.6103, 76.0828),
            ("Kozhikode Logistics Hub", "WH-CCJ-01", 1600.0, 11.2588, 75.7804),
        ],
        "roads": [
            ("NH-766 Thamarassery Ghat Road", "primary", "WH-CCJ-01", "Vythiri", 42000.0, 35.0, 0.5, [[75.7804, 11.2588], [76.0410, 11.5520]]),
            ("Kalpetta–Meppadi Hill Road", "secondary", "WH-WND-01", "Meppadi", 11000.0, 30.0, 0.4, [[76.0828, 11.6103], [76.1340, 11.5570]]),
            ("Mananthavady–Sulthan Bathery Corridor", "primary", "Mananthavady", "Sulthan Bathery", 34000.0, 45.0, 0.7, [[76.0044, 11.8014], [76.2560, 11.6620]]),
        ],
    },
    "odisha_puri": {
        "key": "odisha_puri",
        "title": "Odisha Coastal Cyclone & Flood (Puri–Bhubaneswar)",
        "disaster_type": "cyclone",
        "region_name": "Coastal Odisha (Puri–Khordha)",
        "region_code": "IN-OD-PRI",
        "center_lat": 19.8135,
        "center_lon": 85.8312,
        "elevation_m": 12.0,
        "is_coastal": True,
        "slope_susceptibility": 0.10,
        "population": 1698730,
        "bbox": [85.65, 19.70, 86.18, 20.32],
        "description": "Bay of Bengal coastal cyclone wind, rainfall, and flood monitoring using live Open-Meteo, GloFAS, and Copernicus EMS feeds.",
        "areas": [
            ("Puri Sadar", "taluka", 412000, 92000, 68000, 19.8135, 85.8312),
            ("Konark", "taluka", 165000, 37000, 29000, 19.8876, 86.0945),
            ("Pipili", "taluka", 198000, 44000, 26000, 20.1110, 85.8310),
            ("Bhubaneswar", "district", 885363, 210000, 95000, 20.2961, 85.8245),
        ],
        "warehouses": [
            ("Bhubaneswar State Emergency Hub", "WH-BBI-01", 1800.0, 20.2961, 85.8245),
            ("Puri Coastal Staging Depot", "WH-PRI-01", 800.0, 19.8135, 85.8312),
        ],
        "roads": [
            ("NH-316 Bhubaneswar–Pipili–Puri", "primary", "WH-BBI-01", "Puri Sadar", 58000.0, 65.0, 0.9, [[85.8245, 20.2961], [85.8310, 20.1110], [85.8312, 19.8135]]),
            ("Puri–Konark Marine Drive", "secondary", "Puri Sadar", "Konark", 35000.0, 45.0, 0.5, [[85.8312, 19.8135], [86.0945, 19.8876]]),
        ],
    },
    "uttarakhand_chamoli": {
        "key": "uttarakhand_chamoli",
        "title": "Uttarakhand Alaknanda Flash Flood (Chamoli–Joshimath)",
        "disaster_type": "flood",
        "region_name": "Uttarakhand (Alaknanda Valley)",
        "region_code": "IN-UK-CHM",
        "center_lat": 30.5506,
        "center_lon": 79.5660,
        "elevation_m": 1875.0,
        "is_coastal": False,
        "slope_susceptibility": 0.90,
        "population": 391605,
        "bbox": [78.95, 30.25, 79.65, 30.62],
        "description": "High-altitude Himalayan flash-flood and slope monitoring using live Open-Meteo, GloFAS discharge, and Copernicus EMS feeds.",
        "areas": [
            ("Joshimath", "taluka", 52000, 12500, 11000, 30.5506, 79.5660),
            ("Gopeshwar", "taluka", 89000, 21000, 15000, 30.4126, 79.3204),
            ("Karnaprayag", "taluka", 74000, 17500, 13000, 30.2597, 79.2185),
            ("Rudraprayag", "district", 112000, 26500, 19000, 30.2844, 78.9811),
        ],
        "warehouses": [
            ("Gopeshwar Mountain Depot", "WH-GPE-01", 650.0, 30.4126, 79.3204),
            ("Rishikesh Logistics Base", "WH-RSH-01", 1500.0, 30.0869, 78.2676),
        ],
        "roads": [
            ("NH-7 Joshimath–Gopeshwar", "primary", "Gopeshwar", "Joshimath", 48000.0, 35.0, 0.5, [[79.3204, 30.4126], [79.5660, 30.5506]]),
            ("NH-7 Karnaprayag–Rudraprayag", "primary", "Karnaprayag", "Rudraprayag", 33000.0, 40.0, 0.6, [[79.2185, 30.2597], [78.9811, 30.2844]]),
        ],
    },
}


def list_real_data_examples() -> list[dict]:
    return [
        {
            "key": ex["key"],
            "title": ex["title"],
            "disaster_type": ex["disaster_type"],
            "region_name": ex["region_name"],
            "center_lat": ex["center_lat"],
            "center_lon": ex["center_lon"],
        }
        for ex in REAL_DATA_EXAMPLES.values()
    ]


def seed_real_data_example(db: Session, actor: User, example_key: str) -> dict:
    if example_key not in REAL_DATA_EXAMPLES:
        raise ValueError(f"Unknown real-data example: {example_key}")

    spec = REAL_DATA_EXAMPLES[example_key]
    sync_data_source_registry(db)
    now = datetime.now(UTC)

    # 1. Areas
    areas_by_name = {a.name: a for a in db.scalars(select(Area)).all()}
    areas_created = 0
    region_areas: list[Area] = []
    for name, level, pop, hh, vuln, lat, lon in spec["areas"]:
        if name not in areas_by_name:
            poly = {
                "type": "Polygon",
                "coordinates": [[
                    [lon - 0.05, lat - 0.04],
                    [lon + 0.05, lat - 0.04],
                    [lon + 0.05, lat + 0.04],
                    [lon - 0.05, lat + 0.04],
                    [lon - 0.05, lat - 0.04],
                ]],
            }
            area = Area(
                name=name,
                admin_level=level,
                population=pop,
                households=hh,
                vulnerable_population=vuln,
                centroid_lat=lat,
                centroid_lon=lon,
                boundary_geojson=poly,
            )
            db.add(area)
            db.flush()
            areas_by_name[name] = area
            areas_created += 1
        region_areas.append(areas_by_name[name])

    # 2. MonitoredRegion + Live API Ingestion
    region = db.scalar(
        select(MonitoredRegion).where(
            MonitoredRegion.organization_id == actor.organization_id,
            MonitoredRegion.region_code == spec["region_code"],
            MonitoredRegion.is_simulated.is_(False),
        )
    )
    if not region:
        region = MonitoredRegion(
            organization_id=actor.organization_id,
            name=spec["region_name"],
            region_code=spec["region_code"],
            center_lat=spec["center_lat"],
            center_lon=spec["center_lon"],
            elevation_m=spec["elevation_m"],
            is_coastal=spec["is_coastal"],
            slope_susceptibility=spec["slope_susceptibility"],
            population=spec["population"],
            is_simulated=False,
        )
        db.add(region)
        db.flush()

    ingest_res = ingest_region_environment(db, region)
    risks = evaluate_region_risks(db, region)

    # 3. Incident linked to live observations
    inc = db.scalar(
        select(Incident).where(
            Incident.organization_id == actor.organization_id,
            Incident.title == spec["title"],
        )
    )
    top_risk = max(risks, key=lambda r: r.risk_score) if risks else None
    severity = "critical" if top_risk and top_risk.risk_score >= 70 else (
        "high" if top_risk and top_risk.risk_score >= 50 else "medium"
    )
    if not inc:
        inc = Incident(
            organization_id=actor.organization_id,
            disaster_type=spec["disaster_type"],
            title=spec["title"],
            region_name=spec["region_name"],
            severity=severity,
            status="monitoring",
            description=spec["description"],
            center_lat=spec["center_lat"],
            center_lon=spec["center_lon"],
            bbox_json=spec["bbox"],
            is_demo=False,
            metadata_json={
                "data_origin": "live_api",
                "example_key": example_key,
                "monitored_region_id": str(region.id),
                "live_sources": ingest_res.get("sources", {}),
                "risk_level": top_risk.risk_level if top_risk else "unknown",
                "risk_score": top_risk.risk_score if top_risk else 0.0,
            },
        )
        db.add(inc)
        db.flush()
    else:
        inc.severity = severity
        inc.metadata_json = {
            **(inc.metadata_json or {}),
            "data_origin": "live_api",
            "example_key": example_key,
            "monitored_region_id": str(region.id),
            "live_sources": ingest_res.get("sources", {}),
            "risk_level": top_risk.risk_level if top_risk else "unknown",
            "risk_score": top_risk.risk_score if top_risk else 0.0,
        }

    for area in region_areas:
        exists = db.scalar(
            select(IncidentArea).where(
                IncidentArea.incident_id == inc.id, IncidentArea.area_id == area.id
            )
        )
        if not exists:
            db.add(
                IncidentArea(
                    incident_id=inc.id,
                    area_id=area.id,
                    impact_status="monitored",
                    observed_severity=severity,
                )
            )

    # 4. Warehouses + Stock
    wh_created = 0
    existing_wh = {
        w.code: w
        for w in db.scalars(select(Warehouse).where(Warehouse.organization_id == actor.organization_id)).all()
    }
    for name, code, cap, lat, lon in spec["warehouses"]:
        if code not in existing_wh:
            w = Warehouse(
                organization_id=actor.organization_id,
                name=name,
                code=code,
                capacity_tons=cap,
                lat=lat,
                lon=lon,
                address=spec["region_name"],
            )
            db.add(w)
            db.flush()
            existing_wh[code] = w
            wh_created += 1

    comm_specs = [
        ("WATER-20L", "Drinking Water (20L)", "water", "can", 20.0, 0.025, True),
        ("FOOD-KIT", "Family Food Kit (5-day)", "food_kit", "kit", 12.0, 0.04, True),
        ("MED-PACK", "Essential Medicine Pack", "medicine", "pack", 2.5, 0.01, True),
        ("MED-SUP", "Emergency Medical Supplies", "medical_supply", "box", 8.0, 0.03, True),
        ("TENT-4P", "Temporary Shelter Tent", "shelter", "unit", 25.0, 0.15, True),
    ]
    existing_comm = {c.code: c for c in db.scalars(select(Commodity)).all()}
    for code, name, cat, unit, wt, vol, crit in comm_specs:
        if code not in existing_comm:
            c = Commodity(
                code=code,
                name=name,
                category=cat,
                unit=unit,
                weight_kg_per_unit=wt,
                volume_m3_per_unit=vol,
                is_critical=crit,
            )
            db.add(c)
            db.flush()
            existing_comm[code] = c

    for _, wh_code, _, _, _ in spec["warehouses"]:
        wh = existing_wh[wh_code]
        for comm in existing_comm.values():
            inv = db.scalar(
                select(Inventory).where(Inventory.warehouse_id == wh.id, Inventory.commodity_id == comm.id)
            )
            if not inv:
                db.add(
                    Inventory(
                        warehouse_id=wh.id,
                        commodity_id=comm.id,
                        quantity_available=1500,
                        quantity_reserved=0,
                    )
                )

    # 5. Shelters
    shelters_created = 0
    existing_shelters = {
        s.name
        for s in db.scalars(select(Shelter).where(Shelter.organization_id == actor.organization_id)).all()
    }
    for area in region_areas:
        sname = f"{area.name} Relief Camp"
        if sname not in existing_shelters:
            db.add(
                Shelter(
                    organization_id=actor.organization_id,
                    area_id=area.id,
                    name=sname,
                    capacity=1200,
                    current_occupancy=0,
                    status="standby",
                    lat=area.centroid_lat + 0.012,
                    lon=area.centroid_lon - 0.012,
                )
            )
            shelters_created += 1

    # 6. Roads
    roads_created = 0
    existing_roads = {r.name for r in db.scalars(select(RoadSegment)).all()}
    for name, rclass, fn, tn, length_m, spd, thresh, coords in spec["roads"]:
        if name not in existing_roads:
            db.add(
                RoadSegment(
                    name=name,
                    road_class=rclass,
                    from_node=fn,
                    to_node=tn,
                    length_m=length_m,
                    max_speed_kmh=spd,
                    flood_threshold_m=thresh,
                    geom_geojson={"type": "LineString", "coordinates": coords},
                )
            )
            roads_created += 1

    # 7. Link real ingested EnvironmentalObservations to HazardObservations on this Incident
    env_obs = db.scalars(
        select(EnvironmentalObservation).where(EnvironmentalObservation.region_id == region.id)
    ).all()
    obs_created = 0
    for eo in env_obs:
        dedupe = f"env-{eo.id}"
        exists = db.scalar(
            select(HazardObservation).where(
                HazardObservation.incident_id == inc.id,
                HazardObservation.dedupe_key == dedupe,
            )
        )
        if not exists:
            db.add(
                HazardObservation(
                    incident_id=inc.id,
                    source_id=eo.source_id,
                    disaster_type=spec["disaster_type"],
                    data_origin=eo.data_origin,
                    observation_layer="forecast" if eo.data_origin == "forecast" else "observed",
                    metric_name=eo.metric_name,
                    metric_value=eo.metric_value,
                    unit=eo.unit,
                    confidence=eo.confidence,
                    observed_at=eo.observed_at,
                    dedupe_key=dedupe,
                    raw_payload=eo.raw_payload,
                )
            )
            obs_created += 1

    db.commit()
    return {
        "incident_id": str(inc.id),
        "example_key": example_key,
        "title": spec["title"],
        "areas_created": areas_created,
        "warehouses_created": wh_created,
        "shelters_created": shelters_created,
        "roads_created": roads_created,
        "observations_created": obs_created,
        "live_sources": ingest_res.get("sources", {}),
        "data_origin": "live_api",
    }
