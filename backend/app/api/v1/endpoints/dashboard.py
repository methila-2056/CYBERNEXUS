"""SOC dashboard aggregate endpoints (Phase 4)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.database import get_db
from app.models.auth import User
from app.models.events import SecurityEvent
from app.schemas.dashboard import DashboardSummary, DashboardTechniques, DashboardTimeline
from app.schemas.events import EventRead
from app.services import dashboard as dashboard_service

router = APIRouter()


@router.get("/summary", response_model=DashboardSummary, summary="Dashboard summary metrics")
def summary(
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("dashboard:read")),
) -> DashboardSummary:
    return dashboard_service.build_summary(db, window_hours)


@router.get("/timeline", response_model=DashboardTimeline, summary="Events per hour")
def timeline(
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("dashboard:read")),
) -> DashboardTimeline:
    return dashboard_service.build_timeline(db, window_hours)


@router.get(
    "/top-techniques",
    response_model=DashboardTechniques,
    summary="Top MITRE ATT&CK techniques observed",
)
def top_techniques(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("dashboard:read")),
) -> DashboardTechniques:
    return dashboard_service.build_top_techniques(db, limit)


@router.get("/recent-events", response_model=list[EventRead], summary="Most recent events")
def recent_events(
    limit: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("dashboard:read")),
) -> list[EventRead]:
    rows = db.scalars(
        select(SecurityEvent)
        .order_by(SecurityEvent.timestamp.desc(), SecurityEvent.id.desc())
        .limit(limit)
    ).all()
    return [EventRead.model_validate(row) for row in rows]
