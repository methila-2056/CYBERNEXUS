"""Web security lab endpoints (Phase 9)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.database import get_db
from app.models.auth import User
from app.schemas.events import EventRead
from app.schemas.web_security import (
    AttackPage,
    SimulateAttackRequest,
    SimulationResult,
    WebOverview,
)
from app.services import web_security as web_service

router = APIRouter()


@router.get("/overview", response_model=WebOverview, summary="Web attack overview")
def overview(
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("events:read")),
) -> WebOverview:
    return WebOverview.model_validate(web_service.overview(db, window_hours))


@router.get("/attacks", response_model=AttackPage, summary="Paginate web attack events")
def attacks(
    severity: str | None = Query(default=None, max_length=16),
    technique: str | None = Query(default=None, max_length=16),
    q: str | None = Query(default=None, max_length=255, description="Free-text search"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("events:read")),
) -> AttackPage:
    rows, total = web_service.attacks(
        db, severity=severity, technique=technique, q=q, page=page, page_size=page_size
    )
    return AttackPage(
        items=[EventRead.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.post(
    "/simulate",
    response_model=SimulationResult,
    status_code=status.HTTP_201_CREATED,
    summary="Simulate a lab attack",
)
def simulate(
    body: SimulateAttackRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("events:write")),
) -> SimulationResult:
    """Generate a warm-up request plus attack requests for one technique.

    Events flow through the canonical ingestion pipeline, so detection rules
    (R0009–R0012) fire and the results surface in Alerts.
    """
    try:
        created, duplicates = web_service.simulate_attack(
            db,
            body.technique,
            target_url=body.target_url,
            source_ip=body.source_ip,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    return SimulationResult(
        technique=body.technique,
        ingested=len(created),
        duplicated=duplicates,
        events=[EventRead.model_validate(event) for event in created],
    )
