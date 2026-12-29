"""Network monitoring endpoints (Phase 8)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.database import get_db
from app.models.auth import User
from app.schemas.network import (
    NetworkAnomaly,
    NetworkConnection,
    NetworkConnectionPage,
    NetworkOverview,
)
from app.services import network as network_service

router = APIRouter()


@router.get("/overview", response_model=NetworkOverview, summary="Network flow overview")
def overview(
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("network:read")),
) -> NetworkOverview:
    return NetworkOverview.model_validate(network_service.overview(db, window_hours))


@router.get("/anomalies", response_model=list[NetworkAnomaly], summary="Derived network anomalies")
def anomalies(
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("network:read")),
) -> list[NetworkAnomaly]:
    return [
        NetworkAnomaly.model_validate(item) for item in network_service.anomalies(db, window_hours)
    ]


@router.get("/connections", response_model=NetworkConnectionPage, summary="Paginate network flows")
def connections(
    protocol: str | None = Query(default=None, max_length=16),
    source_ip: str | None = Query(default=None, max_length=64),
    destination_ip: str | None = Query(default=None, max_length=64),
    only_anomalous: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("network:read")),
) -> NetworkConnectionPage:
    items, total = network_service.connections(
        db,
        protocol=protocol,
        source_ip=source_ip,
        destination_ip=destination_ip,
        only_anomalous=only_anomalous,
        page=page,
        page_size=page_size,
    )
    return NetworkConnectionPage(
        items=[NetworkConnection.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )
