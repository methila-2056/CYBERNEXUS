"""Aggregate router for all v1 endpoints.

New resource routers (events, alerts, incidents, ...) are included here as
their phases land, keeping the app factory untouched.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    alerts,
    audit,
    auth,
    dashboard,
    detection,
    endpoints,
    events,
    health,
    incidents,
    network,
    users,
    web_security,
)

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(audit.router, prefix="/audit-logs", tags=["audit"])
api_router.include_router(events.router, prefix="/events", tags=["events"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(detection.router, prefix="/rules", tags=["detection"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["incidents"])
api_router.include_router(endpoints.router, prefix="/endpoints", tags=["endpoints"])
api_router.include_router(network.router, prefix="/network", tags=["network"])
api_router.include_router(web_security.router, prefix="/web-security", tags=["web-security"])
