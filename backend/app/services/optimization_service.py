import math
import time
from collections import defaultdict
from uuid import UUID

import networkx as nx
from ortools.linear_solver import pywraplp
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.auth import User
from app.models.geography import Area, RoadSegment
from app.models.incident import Incident
from app.models.intelligence import DemandForecast
from app.models.logistics import Commodity, Inventory, Vehicle, Warehouse
from app.models.operations import Allocation, Delivery, ResponsePlan
from app.schemas.optimization import StrategyComparisonItem
from app.services.gis_service import evaluate_road_accessibility
from app.services.routing_service import build_accessible_road_graph


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _build_static_graph(db: Session) -> nx.Graph:
    graph = nx.Graph()
    for seg in db.scalars(select(RoadSegment)).all():
        t_min = (seg.length_m / 1000.0) / max(seg.max_speed_kmh, 5.0) * 60.0
        graph.add_edge(
            seg.from_node,
            seg.to_node,
            length_km=seg.length_m / 1000.0,
            travel_time_min=round(t_min, 2),
        )
    return graph


def _route_between(
    graph: nx.Graph, warehouse: Warehouse, area: Area
) -> tuple[bool, float, float, list[str]]:
    if warehouse.code in graph and area.name in graph:
        try:
            path = nx.shortest_path(graph, source=warehouse.code, target=area.name, weight="travel_time_min")
            dist = sum(graph[u][v]["length_km"] for u, v in zip(path[:-1], path[1:]))
            eta = sum(graph[u][v]["travel_time_min"] for u, v in zip(path[:-1], path[1:]))
            return True, round(dist, 2), round(eta, 2), path
        except nx.NetworkXNoPath:
            return False, 1e6, 1e6, []

    # Regional hub fallback when outside local road graph
    dist_km = round(_haversine_km(warehouse.lat, warehouse.lon, area.centroid_lat, area.centroid_lon) * 1.3, 2)
    eta_min = round((dist_km / 45.0) * 60.0, 2)
    return True, dist_km, eta_min, [warehouse.code, area.name]


def _solve_plan_in_memory(
    db: Session,
    org_id: UUID,
    incident: Incident,
    mode: str = "ortools",
) -> dict:
    t0 = time.perf_counter()
    forecasts = db.scalars(
        select(DemandForecast)
        .options(joinedload(DemandForecast.area), joinedload(DemandForecast.commodity))
        .where(DemandForecast.incident_id == incident.id)
    ).all()
    warehouses = db.scalars(
        select(Warehouse).where(
            Warehouse.organization_id == org_id,
            Warehouse.status == "operational",
        )
    ).all()
    vehicles = db.scalars(
        select(Vehicle).where(
            Vehicle.organization_id == org_id,
            Vehicle.status == "available",
        )
    ).all()

    if not forecasts or not warehouses:
        return {
            "mode": mode,
            "is_feasible": False,
            "infeasibility_reason": "Missing demand forecasts or operational warehouses",
            "fulfillment_pct": 0.0,
            "unmet_critical_demand": sum(f.quantity_required for f in forecasts),
            "total_distance_km": 0.0,
            "estimated_time_min": 0.0,
            "vehicle_utilization_pct": 0.0,
            "objective_value": 0.0,
            "execution_time_ms": round((time.perf_counter() - t0) * 1000, 2),
            "allocations": [],
            "deliveries": [],
            "route_feasibility_note": "No forecasts or warehouses",
        }

    respect_closures = mode != "static"
    graph = build_accessible_road_graph(db, incident.id) if respect_closures else _build_static_graph(db)

    inv_rows = db.scalars(
        select(Inventory).join(Warehouse).where(Warehouse.organization_id == org_id)
    ).all()
    stock: dict[tuple[UUID, UUID], int] = {
        (r.warehouse_id, r.commodity_id): r.quantity_available for r in inv_rows
    }

    wh_by_id = {w.id: w for w in warehouses}
    area_by_id = {f.area_id: f.area for f in forecasts}
    comm_by_id = {f.commodity_id: f.commodity for f in forecasts}

    # Fleet capacity per warehouse (if vehicles are unassigned, pool them to largest warehouse)
    wh_vehicles: dict[UUID, list[Vehicle]] = defaultdict(list)
    total_fleet_kg = 0.0
    for v in vehicles:
        total_fleet_kg += v.capacity_kg
        target_wh = v.warehouse_id if v.warehouse_id in wh_by_id else warehouses[0].id
        wh_vehicles[target_wh].append(v)

    wh_cap_kg = {
        w.id: sum(v.capacity_kg for v in wh_vehicles.get(w.id, [])) or (1e9 if not vehicles else 0.0)
        for w in warehouses
    }
    wh_cap_m3 = {
        w.id: sum(v.capacity_m3 for v in wh_vehicles.get(w.id, [])) or (1e9 if not vehicles else 0.0)
        for w in warehouses
    }

    routes: dict[tuple[UUID, UUID], tuple[bool, float, float, list[str]]] = {}
    for w in warehouses:
        for a_id, area in area_by_id.items():
            routes[(w.id, a_id)] = _route_between(graph, w, area)

    allocs: list[dict] = []
    unmet_critical = 0
    total_demand = sum(f.quantity_required for f in forecasts)
    total_allocated = 0
    obj_val = 0.0

    if mode in ("ortools", "static"):
        solver = pywraplp.Solver.CreateSolver("GLOP")
        x = {}
        unmet_vars = {}
        for f in forecasts:
            u_var = solver.NumVar(0.0, float(f.quantity_required), f"unmet_{f.area_id}_{f.commodity_id}")
            unmet_vars[(f.area_id, f.commodity_id)] = u_var
            ship_vars = []
            for w in warehouses:
                reachable, _, _, _ = routes[(w.id, f.area_id)]
                if reachable:
                    var = solver.NumVar(0.0, float(f.quantity_required), f"x_{w.id}_{f.area_id}_{f.commodity_id}")
                    x[(w.id, f.area_id, f.commodity_id)] = var
                    ship_vars.append(var)
            solver.Add(sum(ship_vars) + u_var == float(f.quantity_required))

        # Warehouse inventory constraints
        for w in warehouses:
            for c_id in comm_by_id:
                vars_wc = [x[(w.id, f.area_id, c_id)] for f in forecasts if f.commodity_id == c_id and (w.id, f.area_id, c_id) in x]
                if vars_wc:
                    solver.Add(sum(vars_wc) <= float(stock.get((w.id, c_id), 0)))

        # Fleet weight & volume capacity constraints
        if vehicles:
            for w in warehouses:
                weight_terms = [
                    x[(w.id, f.area_id, f.commodity_id)] * comm_by_id[f.commodity_id].weight_kg_per_unit
                    for f in forecasts
                    if (w.id, f.area_id, f.commodity_id) in x
                ]
                if weight_terms:
                    solver.Add(sum(weight_terms) <= wh_cap_kg[w.id])

                vol_terms = [
                    x[(w.id, f.area_id, f.commodity_id)] * comm_by_id[f.commodity_id].volume_m3_per_unit
                    for f in forecasts
                    if (w.id, f.area_id, f.commodity_id) in x
                ]
                if vol_terms:
                    solver.Add(sum(vol_terms) <= wh_cap_m3[w.id])

        # Objective: heavily penalize unmet critical demand, minimize distance-weighted cost
        obj = solver.Objective()
        for f in forecasts:
            crit = 2.0 if comm_by_id[f.commodity_id].is_critical else 1.0
            obj.SetCoefficient(unmet_vars[(f.area_id, f.commodity_id)], 10000.0 * f.priority_score * crit)
        for (w_id, a_id, c_id), var in x.items():
            _, dist_km, _, _ = routes[(w_id, a_id)]
            obj.SetCoefficient(var, dist_km * 0.05)
        obj.SetMinimization()
        solver.Solve()
        obj_val = float(obj.Value())

        for (w_id, a_id, c_id), var in x.items():
            qty = int(round(var.solution_value()))
            if qty > 0:
                allocs.append({"warehouse_id": w_id, "area_id": a_id, "commodity_id": c_id, "quantity": qty})
                total_allocated += qty
        for f in forecasts:
            u_qty = int(round(unmet_vars[(f.area_id, f.commodity_id)].solution_value()))
            if u_qty > 0 and comm_by_id[f.commodity_id].is_critical:
                unmet_critical += u_qty
    else:
        # Greedy baselines: nearest or priority
        ordered = (
            sorted(forecasts, key=lambda f: f.priority_score, reverse=True)
            if mode == "priority"
            else forecasts
        )
        rem_stock = dict(stock)
        rem_cap = dict(wh_cap_kg)
        rem_vol = dict(wh_cap_m3)
        for f in ordered:
            need = f.quantity_required
            candidate_whs = sorted(
                warehouses,
                key=lambda w: routes[(w.id, f.area_id)][1] if routes[(w.id, f.area_id)][0] else 1e9,
            )
            for w in candidate_whs:
                if need <= 0:
                    break
                reachable, _, _, _ = routes[(w.id, f.area_id)]
                if not reachable:
                    continue
                avail = rem_stock.get((w.id, f.commodity_id), 0)
                wt = comm_by_id[f.commodity_id].weight_kg_per_unit
                vol = comm_by_id[f.commodity_id].volume_m3_per_unit
                max_by_wt = int(rem_cap[w.id] // max(wt, 0.01)) if vehicles else avail
                max_by_vol = int(rem_vol[w.id] // max(vol, 0.001)) if vehicles else avail
                take = min(need, avail, max_by_wt, max_by_vol)
                if take > 0:
                    rem_stock[(w.id, f.commodity_id)] -= take
                    if vehicles:
                        rem_cap[w.id] -= take * wt
                        rem_vol[w.id] -= take * vol
                    need -= take
                    total_allocated += take
                    allocs.append({"warehouse_id": w.id, "area_id": f.area_id, "commodity_id": f.commodity_id, "quantity": take})
            if need > 0 and comm_by_id[f.commodity_id].is_critical:
                unmet_critical += need

    # Build delivery legs
    deliveries_by_pair: dict[tuple[UUID, UUID], dict[UUID, int]] = defaultdict(lambda: defaultdict(int))
    total_cargo_kg = 0.0
    for a in allocs:
        deliveries_by_pair[(a["warehouse_id"], a["area_id"])][a["commodity_id"]] += a["quantity"]
        total_cargo_kg += a["quantity"] * comm_by_id[a["commodity_id"]].weight_kg_per_unit

    deliveries = []
    total_dist = 0.0
    max_eta = 0.0
    veh_idx: dict[UUID, int] = defaultdict(int)
    for (w_id, a_id), cargo in deliveries_by_pair.items():
        _, dist_km, eta_min, path = routes[(w_id, a_id)]
        total_dist += dist_km
        max_eta = max(max_eta, eta_min)
        pool = wh_vehicles.get(w_id, [])
        v_id = None
        if pool:
            v_id = pool[veh_idx[w_id] % len(pool)].id
            veh_idx[w_id] += 1
        deliveries.append(
            {
                "vehicle_id": v_id,
                "warehouse_id": w_id,
                "destination_area_id": a_id,
                "route_json": {"path": path},
                "distance_km": dist_km,
                "eta_minutes": eta_min,
                "cargo_json": {str(k): v for k, v in cargo.items()},
            }
        )

    fulfillment_pct = round((total_allocated / total_demand * 100.0) if total_demand > 0 else 100.0, 2)
    veh_util = round(min((total_cargo_kg / total_fleet_kg * 100.0), 100.0), 2) if total_fleet_kg > 0 else 0.0
    is_feasible = total_allocated > 0 and unmet_critical == 0
    reason = None if is_feasible else (
        f"Unmet critical demand: {unmet_critical} units (inventory, fleet capacity, or road closure constraint)"
    )
    exec_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "mode": mode,
        "is_feasible": is_feasible,
        "infeasibility_reason": reason,
        "fulfillment_pct": fulfillment_pct,
        "unmet_critical_demand": unmet_critical,
        "total_distance_km": round(total_dist, 2),
        "estimated_time_min": round(max_eta, 2),
        "vehicle_utilization_pct": veh_util,
        "objective_value": round(obj_val, 2),
        "execution_time_ms": exec_ms,
        "allocations": allocs,
        "deliveries": deliveries,
        "route_feasibility_note": "Respects live flood closures" if respect_closures else "Ignores flood closures (false-safe risk)",
    }


def run_and_save_optimization(
    db: Session,
    actor: User,
    incident: Incident,
    mode: str = "ortools",
    plan_name: str | None = None,
) -> ResponsePlan:
    res = _solve_plan_in_memory(db, actor.organization_id, incident, mode=mode)
    plan = ResponsePlan(
        incident_id=incident.id,
        plan_name=plan_name or f"{incident.title} — {mode.upper()} Plan",
        status="draft",
        optimizer_mode=mode,
        objective_value=res["objective_value"],
        fulfillment_pct=res["fulfillment_pct"],
        unmet_critical_demand=res["unmet_critical_demand"],
        total_distance_km=res["total_distance_km"],
        estimated_time_min=res["estimated_time_min"],
        vehicle_utilization_pct=res["vehicle_utilization_pct"],
        execution_time_ms=res["execution_time_ms"],
        is_feasible=res["is_feasible"],
        infeasibility_reason=res["infeasibility_reason"],
        created_by=actor.id,
    )
    db.add(plan)
    db.flush()

    for a in res["allocations"]:
        db.add(
            Allocation(
                response_plan_id=plan.id,
                warehouse_id=a["warehouse_id"],
                area_id=a["area_id"],
                commodity_id=a["commodity_id"],
                quantity_allocated=a["quantity"],
                priority_tier="high",
            )
        )
    for d in res["deliveries"]:
        db.add(
            Delivery(
                response_plan_id=plan.id,
                vehicle_id=d["vehicle_id"],
                warehouse_id=d["warehouse_id"],
                destination_area_id=d["destination_area_id"],
                route_json=d["route_json"],
                distance_km=d["distance_km"],
                eta_minutes=d["eta_minutes"],
                cargo_json=d["cargo_json"],
            )
        )

    db.commit()
    return db.scalar(
        select(ResponsePlan)
        .options(
            joinedload(ResponsePlan.allocations).joinedload(Allocation.warehouse),
            joinedload(ResponsePlan.allocations).joinedload(Allocation.area),
            joinedload(ResponsePlan.allocations).joinedload(Allocation.commodity),
            joinedload(ResponsePlan.deliveries),
        )
        .where(ResponsePlan.id == plan.id)
    )


def compare_optimization_strategies(
    db: Session, org_id: UUID, incident: Incident
) -> list[StrategyComparisonItem]:
    items = []
    for mode in ("nearest", "priority", "static", "ortools"):
        res = _solve_plan_in_memory(db, org_id, incident, mode=mode)
        items.append(
            StrategyComparisonItem(
                mode=mode,
                fulfillment_pct=res["fulfillment_pct"],
                unmet_critical_demand=res["unmet_critical_demand"],
                total_distance_km=res["total_distance_km"],
                estimated_time_min=res["estimated_time_min"],
                vehicle_utilization_pct=res["vehicle_utilization_pct"],
                execution_time_ms=res["execution_time_ms"],
                is_feasible=res["is_feasible"],
                route_feasibility_note=res["route_feasibility_note"],
            )
        )
    return items
