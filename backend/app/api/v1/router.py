from fastapi import APIRouter

from app.api.v1 import (
    agents,
    analytics,
    approvals,
    auth,
    demand,
    disaster_modules,
    geospatial,
    impact,
    incidents,
    inventory,
    logistics,
    monitoring,
    optimization,
    reports,
    scenarios,
    users,
    vehicles,
    warehouses,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(disaster_modules.router)
api_router.include_router(incidents.router)
api_router.include_router(geospatial.router)
api_router.include_router(impact.router)
api_router.include_router(demand.router)
api_router.include_router(warehouses.router)
api_router.include_router(inventory.router)
api_router.include_router(vehicles.router)
api_router.include_router(optimization.router)
api_router.include_router(logistics.router)
api_router.include_router(approvals.router)
api_router.include_router(agents.router)
api_router.include_router(scenarios.router)
api_router.include_router(analytics.router)
api_router.include_router(reports.router)
api_router.include_router(monitoring.router)
