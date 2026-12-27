from types import SimpleNamespace
from uuid import UUID
from ortools.linear_solver import pywraplp
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.auth import User
from app.models.governance import Scenario
from app.models.incident import Incident
from app.models.intelligence import DemandForecast
from app.models.logistics import Inventory, Vehicle, Warehouse
from app.schemas.scenario import ScenarioSimulateRequest
from app.services.optimization_service import _route_between, _solve_plan_in_memory
from app.services.routing_service import build_accessible_road_graph


def run_isolated_scenario(
    db: Session, actor: User, incident: Incident, payload: ScenarioSimulateRequest
) -> Scenario:
    """Run an isolated what-if simulation in memory without modifying live DB records."""
    org_id = actor.organization_id
    baseline = _solve_plan_in_memory(db, org_id, incident, mode="ortools")

    forecasts = db.scalars(
        select(DemandForecast)
        .options(joinedload(DemandForecast.area), joinedload(DemandForecast.commodity))
        .where(DemandForecast.incident_id == incident.id)
    ).all()
    warehouses = db.scalars(
        select(Warehouse).where(Warehouse.organization_id == org_id, Warehouse.status == "operational")
    ).all()
    vehicles = db.scalars(
        select(Vehicle).where(Vehicle.organization_id == org_id, Vehicle.status == "available")
    ).all()
    inv_rows = db.scalars(
        select(Inventory).join(Warehouse).where(Warehouse.organization_id == org_id)
    ).all()

    # 1. Perturb road graph in memory
    graph = build_accessible_road_graph(db, incident.id)
    closed_set = {name.strip().lower() for name in payload.closed_road_names}
    if closed_set:
        edges_to_remove = [
            (u, v) for u, v, d in graph.edges(data=True) if d.get("name", "").lower() in closed_set
        ]
        graph.remove_edges_from(edges_to_remove)

    # 2. Perturb stock in memory
    loss_factor = max(0.0, 1.0 - payload.warehouse_stock_loss_pct / 100.0)
    sim_stock = {
        (r.warehouse_id, r.commodity_id): int(round(r.quantity_available * loss_factor))
        for r in inv_rows
    }

    # 3. Perturb fleet in memory
    sim_vehicles = vehicles[payload.unavailable_vehicle_count :] if payload.unavailable_vehicle_count > 0 else vehicles
    total_fleet_kg = sum(v.capacity_kg for v in sim_vehicles)

    # 4. Perturb demand in memory
    sim_forecasts = []
    for f in forecasts:
        qty = int(round(f.quantity_required * payload.demand_multiplier))
        if f.commodity.category == "shelter" and payload.shelter_full_extra_tents > 0:
            qty += payload.shelter_full_extra_tents
        sim_forecasts.append(
            SimpleNamespace(
                area_id=f.area_id,
                area=f.area,
                commodity_id=f.commodity_id,
                commodity=f.commodity,
                quantity_required=qty,
                priority_score=f.priority_score,
            )
        )

    # 5. Solve perturbed OR-Tools model
    solver = pywraplp.Solver.CreateSolver("GLOP")
    x = {}
    unmet_vars = {}
    area_by_id = {f.area_id: f.area for f in sim_forecasts}
    comm_by_id = {f.commodity_id: f.commodity for f in sim_forecasts}

    routes = {}
    for w in warehouses:
        for a_id, area in area_by_id.items():
            routes[(w.id, a_id)] = _route_between(graph, w, area)

    for f in sim_forecasts:
        u_var = solver.NumVar(0.0, float(f.quantity_required), f"u_{f.area_id}_{f.commodity_id}")
        unmet_vars[(f.area_id, f.commodity_id)] = u_var
        ship_vars = []
        for w in warehouses:
            reachable, _, _, _ = routes[(w.id, f.area_id)]
            if reachable:
                var = solver.NumVar(0.0, float(f.quantity_required), f"x_{w.id}_{f.area_id}_{f.commodity_id}")
                x[(w.id, f.area_id, f.commodity_id)] = var
                ship_vars.append(var)
        solver.Add(sum(ship_vars) + u_var == float(f.quantity_required))

    for w in warehouses:
        for c_id in comm_by_id:
            vars_wc = [
                x[(w.id, f.area_id, c_id)]
                for f in sim_forecasts
                if f.commodity_id == c_id and (w.id, f.area_id, c_id) in x
            ]
            if vars_wc:
                solver.Add(sum(vars_wc) <= float(sim_stock.get((w.id, c_id), 0)))

    if sim_vehicles:
        weight_terms = [
            var * comm_by_id[c_id].weight_kg_per_unit
            for (_, _, c_id), var in x.items()
        ]
        if weight_terms:
            solver.Add(sum(weight_terms) <= total_fleet_kg)

    obj = solver.Objective()
    for f in sim_forecasts:
        crit = 2.0 if comm_by_id[f.commodity_id].is_critical else 1.0
        obj.SetCoefficient(unmet_vars[(f.area_id, f.commodity_id)], 10000.0 * f.priority_score * crit)
    for (w_id, a_id, _), var in x.items():
        _, dist_km, _, _ = routes[(w_id, a_id)]
        obj.SetCoefficient(var, dist_km * 0.05)
    obj.SetMinimization()
    solver.Solve()

    total_demand = sum(f.quantity_required for f in sim_forecasts)
    total_allocated = sum(int(round(v.solution_value())) for v in x.values())
    unmet_critical = sum(
        int(round(unmet_vars[(f.area_id, f.commodity_id)].solution_value()))
        for f in sim_forecasts
        if comm_by_id[f.commodity_id].is_critical
    )
    sim_fulfillment = round((total_allocated / total_demand * 100.0) if total_demand > 0 else 100.0, 2)
    active_pairs = {(w_id, a_id) for (w_id, a_id, _), v in x.items() if int(round(v.solution_value())) > 0}
    sim_dist = round(sum(routes[pair][1] for pair in active_pairs), 2)

    comparison = {
        "baseline_fulfillment_pct": baseline["fulfillment_pct"],
        "simulated_fulfillment_pct": sim_fulfillment,
        "fulfillment_delta_pct": round(sim_fulfillment - baseline["fulfillment_pct"], 2),
        "baseline_unmet_critical": baseline["unmet_critical_demand"],
        "simulated_unmet_critical": unmet_critical,
        "unmet_critical_delta": unmet_critical - baseline["unmet_critical_demand"],
        "baseline_distance_km": baseline["total_distance_km"],
        "simulated_distance_km": sim_dist,
        "distance_delta_km": round(sim_dist - baseline["total_distance_km"], 2),
    }

    scenario = Scenario(
        incident_id=incident.id,
        name=payload.name,
        description=payload.description,
        perturbations_json=payload.model_dump(),
        comparison_metrics_json=comparison,
        simulated_plan_json={
            "total_demand": total_demand,
            "total_allocated": total_allocated,
            "unmet_critical": unmet_critical,
            "fulfillment_pct": sim_fulfillment,
            "total_distance_km": sim_dist,
        },
        created_by=actor.id,
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario
