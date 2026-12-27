from datetime import UTC, datetime
from uuid import UUID
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.disaster_modules.registry import registry
from app.models.auth import User
from app.models.geography import Area, RoadSegment, Shelter
from app.models.incident import Incident, IncidentArea
from app.models.intelligence import DataSource, HazardObservation
from app.models.logistics import Commodity, Inventory, Warehouse
from app.schemas.gis import SeedMaharashtraResponse


def sync_data_source_registry(db: Session) -> list[DataSource]:
    existing = {ds.name: ds for ds in db.scalars(select(DataSource)).all()}
    for mod in registry.list_all():
        cap = mod.get_capability()
        for spec in cap.data_sources:
            if spec.name not in existing:
                ds = DataSource(
                    name=spec.name,
                    dataset=spec.dataset,
                    url=spec.url,
                    update_frequency=spec.update_frequency,
                    geographic_coverage=spec.geographic_coverage,
                    license=spec.license,
                    auth_required=spec.auth_required,
                    freshness_status="stale",
                )
                db.add(ds)
                existing[spec.name] = ds
    db.commit()
    return list(existing.values())


def seed_maharashtra_flood_context(db: Session, actor: User) -> SeedMaharashtraResponse:
    """Idempotent Maharashtra (Kolhapur-Sangli) flood scenario tagged strictly as synthetic_demo."""
    sync_data_source_registry(db)
    now = datetime.now(UTC)

    # 1. Areas (Kolhapur & Sangli basin talukas)
    area_specs = [
        ("Karvir (Kolhapur)", "taluka", 1037713, 215000, 98000, 16.7050, 74.2433),
        ("Shirol", "taluka", 391015, 82000, 52000, 16.7400, 74.6000),
        ("Hatkanangale", "taluka", 807751, 168000, 74000, 16.7430, 74.4350),
        ("Miraj (Sangli)", "taluka", 854581, 179000, 81000, 16.8222, 74.6509),
    ]
    areas_by_name = {a.name: a for a in db.scalars(select(Area)).all()}
    areas_created = 0
    for name, level, pop, hh, vuln, lat, lon in area_specs:
        if name not in areas_by_name:
            poly = {
                "type": "Polygon",
                "coordinates": [[
                    [lon - 0.06, lat - 0.05],
                    [lon + 0.06, lat - 0.05],
                    [lon + 0.06, lat + 0.05],
                    [lon - 0.06, lat + 0.05],
                    [lon - 0.06, lat - 0.05],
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

    # 2. Incident
    inc = db.scalar(
        select(Incident).where(
            Incident.organization_id == actor.organization_id,
            Incident.title == "Kolhapur-Sangli Monsoon Flood (Demo)",
        )
    )
    if not inc:
        inc = Incident(
            organization_id=actor.organization_id,
            disaster_type="flood",
            title="Kolhapur-Sangli Monsoon Flood (Demo)",
            region_name="Western Maharashtra (Kolhapur & Sangli)",
            severity="critical",
            status="active",
            description="Synthetic demonstration scenario for Panchganga & Krishna river basin flooding.",
            center_lat=16.74,
            center_lon=74.45,
            bbox_json=[74.18, 16.65, 74.72, 16.88],
            is_demo=True,
            metadata_json={"data_origin": "synthetic_demo", "basin": "Krishna-Panchganga"},
        )
        db.add(inc)
        db.flush()

    for area in areas_by_name.values():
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
                    impact_status="high_risk" if "Shirol" in area.name else "affected",
                    observed_severity="critical" if "Shirol" in area.name else "high",
                )
            )

    # 3. Warehouses + Stock
    wh_specs = [
        ("Kolhapur Central Relief Depot", "WH-KOP-01", 900.0, 16.6913, 74.2449),
        ("Pune Regional Hub", "WH-PNQ-01", 1500.0, 18.5204, 73.8567),
    ]
    wh_created = 0
    existing_wh = {
        w.code: w
        for w in db.scalars(select(Warehouse).where(Warehouse.organization_id == actor.organization_id)).all()
    }
    for name, code, cap, lat, lon in wh_specs:
        if code not in existing_wh:
            w = Warehouse(
                organization_id=actor.organization_id,
                name=name,
                code=code,
                capacity_tons=cap,
                lat=lat,
                lon=lon,
                address="Maharashtra SDMA Depot",
            )
            db.add(w)
            db.flush()
            existing_wh[code] = w
            wh_created += 1

    # Seed standard commodities & stock if missing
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

    for wh in existing_wh.values():
        for comm in existing_comm.values():
            inv = db.scalar(
                select(Inventory).where(Inventory.warehouse_id == wh.id, Inventory.commodity_id == comm.id)
            )
            if not inv:
                db.add(
                    Inventory(
                        warehouse_id=wh.id,
                        commodity_id=comm.id,
                        quantity_available=2500 if wh.code == "WH-PNQ-01" else 1200,
                        quantity_reserved=0,
                    )
                )

    # 4. Shelters
    shelters_created = 0
    if not db.scalar(select(Shelter).where(Shelter.organization_id == actor.organization_id)):
        for area in areas_by_name.values():
            db.add(
                Shelter(
                    organization_id=actor.organization_id,
                    area_id=area.id,
                    name=f"{area.name} Relief Camp",
                    capacity=1500,
                    current_occupancy=420,
                    status="open",
                    lat=area.centroid_lat + 0.015,
                    lon=area.centroid_lon - 0.015,
                )
            )
            shelters_created += 1

    # 5. Road Network (including Panchganga Bridge that gets submerged!)
    roads_created = 0
    if not db.scalar(select(RoadSegment)):
        road_specs = [
            (
                "NH-48 Kolhapur-Hatkanangale",
                "primary",
                "WH-KOP-01",
                "Hatkanangale",
                19000.0,
                60.0,
                0.8,
                [[74.2449, 16.6913], [74.4350, 16.7430]],
            ),
            (
                "Shirol Panchganga Bridge",
                "secondary",
                "Hatkanangale",
                "Shirol",
                17000.0,
                40.0,
                0.5,
                [[74.4350, 16.7430], [74.6000, 16.7400]],
            ),
            (
                "Sangli-Miraj Bypass",
                "primary",
                "Hatkanangale",
                "Miraj (Sangli)",
                24000.0,
                55.0,
                0.9,
                [[74.4350, 16.7430], [74.6509, 16.8222]],
            ),
            (
                "Miraj-Shirol Link Road",
                "tertiary",
                "Miraj (Sangli)",
                "Shirol",
                11000.0,
                35.0,
                0.7,
                [[74.6509, 16.8222], [74.6000, 16.7400]],
            ),
        ]
        for name, rclass, fn, tn, length_m, spd, thresh, coords in road_specs:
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

    # 6. Observed & Predicted Flood Polygons (strictly tagged synthetic_demo)
    obs_created = 0
    if not db.scalar(select(HazardObservation).where(HazardObservation.incident_id == inc.id)):
        obs_poly = {
            "type": "Polygon",
            "coordinates": [[
                [74.48, 16.71],
                [74.57, 16.71],
                [74.57, 16.75],
                [74.48, 16.75],
                [74.48, 16.71],
            ]],
        }
        pred_poly = {
            "type": "Polygon",
            "coordinates": [[
                [74.38, 16.68],
                [74.68, 16.68],
                [74.68, 16.84],
                [74.38, 16.84],
                [74.38, 16.68],
            ]],
        }
        db.add(
            HazardObservation(
                incident_id=inc.id,
                disaster_type="flood",
                data_origin="synthetic_demo",
                observation_layer="observed",
                metric_name="flood_depth",
                metric_value=1.35,
                unit="m",
                confidence=0.9,
                observed_at=now,
                geom_geojson=obs_poly,
                raw_payload={"note": "Synthetic observed flood extent near Shirol Panchganga"},
            )
        )
        db.add(
            HazardObservation(
                incident_id=inc.id,
                disaster_type="flood",
                data_origin="synthetic_demo",
                observation_layer="predicted",
                metric_name="flood_depth",
                metric_value=0.85,
                unit="m",
                confidence=0.72,
                observed_at=now,
                geom_geojson=pred_poly,
                raw_payload={"note": "Synthetic 24h predicted flood expansion"},
            )
        )
        obs_created = 2

    db.commit()
    return SeedMaharashtraResponse(
        incident_id=inc.id,
        areas_created=areas_created,
        warehouses_created=wh_created,
        shelters_created=shelters_created,
        roads_created=roads_created,
        observations_created=obs_created,
    )


def ingest_live_open_meteo_rainfall(
    db: Session, incident_id: UUID, lat: float = 16.705, lon: float = 74.2433
) -> HazardObservation:
    """Ingest live precipitation forecast/observation from Open-Meteo (no API key required)."""
    url = "https://api.open-meteo.com/v1/forecast"
    resp = httpx.get(
        url,
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "precipitation,rain",
            "hourly": "precipitation",
            "forecast_days": 1,
        },
        timeout=10.0,
    )
    resp.raise_for_status()
    data = resp.json()
    current = data.get("current", {})
    rain_mm = float(current.get("precipitation", 0.0))

    src = db.scalar(select(DataSource).where(DataSource.name == "Open-Meteo"))
    if not src:
        src = DataSource(
            name="Open-Meteo",
            dataset="Live Precipitation & Weather API",
            url="https://api.open-meteo.com/v1/forecast",
            update_frequency="hourly",
            geographic_coverage="Global",
            license="CC-BY-4.0",
            auth_required=False,
        )
        db.add(src)
        db.flush()

    now = datetime.now(UTC)
    src.last_synced_at = now
    src.freshness_status = "fresh"

    obs = HazardObservation(
        incident_id=incident_id,
        disaster_type="flood",
        source_id=src.id,
        data_origin="observed",
        observation_layer="observed",
        metric_name="precipitation_mm",
        metric_value=rain_mm,
        unit="mm/h",
        confidence=0.9,
        observed_at=now,
        geom_geojson={"type": "Point", "coordinates": [lon, lat]},
        raw_payload=data,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    return obs
