from uuid import UUID
import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.geography import RoadSegment
from app.services.gis_service import evaluate_road_accessibility


def build_accessible_road_graph(db: Session, incident_id: UUID) -> nx.Graph:
    roads = {r.id: r for r in db.scalars(select(RoadSegment)).all()}
    accessibility = evaluate_road_accessibility(db, incident_id)

    graph = nx.Graph()
    for acc in accessibility:
        if not acc.is_accessible:
            continue
        seg = roads[acc.id]
        travel_time_min = (seg.length_m / 1000.0) / max(seg.max_speed_kmh, 5.0) * 60.0
        graph.add_edge(
            seg.from_node,
            seg.to_node,
            road_id=str(seg.id),
            name=seg.name,
            length_km=seg.length_m / 1000.0,
            travel_time_min=round(travel_time_min, 2),
        )
    return graph


def find_shortest_route(
    db: Session, incident_id: UUID, origin_node: str, target_node: str
) -> dict:
    graph = build_accessible_road_graph(db, incident_id)
    if origin_node not in graph or target_node not in graph:
        return {"reachable": False, "path": [], "distance_km": None, "travel_time_min": None}
    try:
        path = nx.shortest_path(graph, source=origin_node, target=target_node, weight="travel_time_min")
        total_km = 0.0
        total_min = 0.0
        for u, v in zip(path[:-1], path[1:]):
            edge = graph[u][v]
            total_km += edge["length_km"]
            total_min += edge["travel_time_min"]
        return {
            "reachable": True,
            "path": path,
            "distance_km": round(total_km, 2),
            "travel_time_min": round(total_min, 2),
        }
    except nx.NetworkXNoPath:
        return {"reachable": False, "path": [], "distance_km": None, "travel_time_min": None}
