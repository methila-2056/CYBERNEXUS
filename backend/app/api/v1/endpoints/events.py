"""Event ingestion and search endpoints.

Ingestion is append-only evidence: these routes provide create + read only.
There are intentionally no update or delete routes for security_events.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.audit import write_audit
from app.core.database import get_db
from app.models.auth import User
from app.models.events import SecurityEvent
from app.schemas.events import EventPage, EventRead, IngestionResponse
from app.services.ingestion import ingest_events, normalize_to_ingested

router = APIRouter()


@router.post(
    "",
    response_model=IngestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest events",
)
def ingest(
    request: Request,
    payload: dict | list[dict],
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("events:write")),
) -> IngestionResponse:
    """Accept one event object or a batch of events and normalize + store them.

    Duplicate ``event_id`` values are idempotently skipped and reported.
    """
    raw_events = payload if isinstance(payload, list) else [payload]
    events = [normalize_to_ingested(raw) for raw in raw_events]
    created, duplicates = ingest_events(db, events)

    write_audit(
        db,
        action="events.ingested",
        user_id=actor.id,
        resource_type="security_event",
        details={"received": len(raw_events), "ingested": len(created), "duplicated": duplicates},
        ip_address=request.client.host if request.client else None,
    )

    return IngestionResponse(
        ingested=len(created),
        duplicated=duplicates,
        event_ids=[event.event_id or f"local-{event.id}" for event in created],
    )


@router.get("", response_model=EventPage, summary="Search and filter events")
def list_events(
    source_type: str | None = Query(default=None, max_length=32),
    severity: str | None = Query(default=None, max_length=16),
    hostname: str | None = Query(default=None, max_length=255),
    username: str | None = Query(default=None, max_length=255),
    source_ip: str | None = Query(default=None, max_length=64),
    destination_ip: str | None = Query(default=None, max_length=64),
    event_type: str | None = Query(default=None, max_length=128),
    mitre_technique: str | None = Query(default=None, max_length=16),
    category: str | None = Query(default=None, max_length=128),
    q: str | None = Query(default=None, max_length=255, description="Free-text search"),
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("events:read")),
) -> EventPage:
    """Return a paginated, filtered view of normalized security events."""
    query = select(SecurityEvent)

    if source_type:
        query = query.where(SecurityEvent.source_type == source_type)
    if severity:
        query = query.where(SecurityEvent.severity == severity)
    if hostname:
        query = query.where(SecurityEvent.hostname.ilike(f"%{hostname}%"))
    if username:
        query = query.where(SecurityEvent.username.ilike(f"%{username}%"))
    if source_ip:
        query = query.where(SecurityEvent.source_ip == source_ip)
    if destination_ip:
        query = query.where(SecurityEvent.destination_ip == destination_ip)
    if event_type:
        query = query.where(SecurityEvent.event_type.ilike(f"%{event_type}%"))
    if mitre_technique:
        query = query.where(SecurityEvent.mitre_technique == mitre_technique)
    if category:
        query = query.where(SecurityEvent.category == category)
    if from_:
        query = query.where(SecurityEvent.timestamp >= from_)
    if to:
        query = query.where(SecurityEvent.timestamp <= to)
    if q:
        like = f"%{q}%"
        query = query.where(
            or_(
                SecurityEvent.raw_message.ilike(like),
                SecurityEvent.hostname.ilike(like),
                SecurityEvent.username.ilike(like),
                SecurityEvent.source_ip.ilike(like),
                SecurityEvent.destination_ip.ilike(like),
                SecurityEvent.event_type.ilike(like),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = max(1, (total + page_size - 1) // page_size)

    rows = db.scalars(
        query.order_by(SecurityEvent.timestamp.desc(), SecurityEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return EventPage(
        items=[EventRead.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/{event_id}", response_model=EventRead, summary="Get one event by external id")
def get_event(
    event_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("events:read")),
) -> EventRead:
    event = db.scalar(select(SecurityEvent).where(SecurityEvent.event_id == event_id))
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    return EventRead.model_validate(event)
