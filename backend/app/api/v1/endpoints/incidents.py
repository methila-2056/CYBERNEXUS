"""Incident endpoints: lifecycle management and alert escalation."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.audit import write_audit
from app.core.database import get_db
from app.models.alerts import Alert, Incident
from app.models.auth import User
from app.schemas.alerts import (
    IncidentCreate,
    IncidentNoteWrite,
    IncidentPage,
    IncidentPatch,
    IncidentRead,
)
from app.services.alerts import create_incident, enrich_incident_mitre

router = APIRouter()

INCIDENT_RESOLVED_STATUSES = {"resolved", "closed"}


def _incident_or_404(db: Session, incident_id: str) -> Incident:
    incident = db.scalar(select(Incident).where(Incident.incident_id == incident_id))
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


def _incident_read(db: Session, incident: Incident) -> IncidentRead:
    owner = incident.owner
    return IncidentRead(
        id=incident.id,
        incident_id=incident.incident_id,
        title=incident.title,
        category=incident.category,
        severity=incident.severity,
        status=incident.status,
        owner_id=incident.owner_id,
        owner_name=owner.username if owner else None,
        resolution=incident.resolution,
        affected_assets=incident.affected_assets,
        related_alert_ids=incident.related_alert_ids,
        related_event_ids=incident.related_event_ids,
        iocs=incident.iocs,
        mitre_techniques=incident.mitre_techniques,
        notes=incident.notes,
        response_actions=incident.response_actions,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        resolved_at=incident.resolved_at,
        alert_count=len(incident.related_alert_ids or []),
        event_count=len(incident.related_event_ids or []),
    )


@router.get("", response_model=IncidentPage, summary="List incidents")
def list_incidents(
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    severity: str | None = Query(default=None, max_length=16),
    owner_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("incidents:read")),
) -> IncidentPage:
    base = select(Incident)
    if status_filter:
        base = base.where(Incident.status == status_filter)
    if severity:
        base = base.where(Incident.severity == severity)
    if owner_id:
        base = base.where(Incident.owner_id == owner_id)

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(Incident.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return IncidentPage(
        items=[_incident_read(db, incident) for incident in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.post(
    "",
    response_model=IncidentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an incident",
)
def create(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    request_user: User = Depends(require_permission("incidents:write")),
) -> IncidentRead:
    for alert_id in payload.related_alert_ids:
        alert = db.get(Alert, alert_id)
        if alert is not None:
            alert.status = "resolved"
            alert.resolved_at = datetime.now(UTC)
    incident = create_incident(
        db,
        title=payload.title,
        category=payload.category,
        severity=payload.severity,
        status=payload.status,
        related_alert_ids=payload.related_alert_ids or None,
        affected_assets=payload.affected_assets or None,
        related_event_ids=payload.related_event_ids or None,
    )
    incident.mitre_techniques = enrich_incident_mitre(db, incident)
    db.commit()
    db.refresh(incident)
    write_audit(
        db,
        action="incidents.created",
        user_id=request_user.id,
        resource_type="incident",
        resource_id=incident.id,
        details={"incident_id": incident.incident_id, "title": incident.title},
    )
    db.commit()
    db.refresh(incident)
    return _incident_read(db, incident)


@router.get("/{incident_id}", response_model=IncidentRead, summary="Get an incident")
def get_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("incidents:read")),
) -> IncidentRead:
    return _incident_read(db, _incident_or_404(db, incident_id))


@router.patch("/{incident_id}", response_model=IncidentRead, summary="Update an incident")
def patch_incident(
    incident_id: str,
    payload: IncidentPatch,
    db: Session = Depends(get_db),
    request_user: User = Depends(require_permission("incidents:write")),
) -> IncidentRead:
    incident = _incident_or_404(db, incident_id)
    if payload.status is not None:
        incident.status = payload.status
        if payload.status in INCIDENT_RESOLVED_STATUSES and incident.resolved_at is None:
            incident.resolved_at = datetime.now(UTC)
        elif payload.status not in INCIDENT_RESOLVED_STATUSES:
            incident.resolved_at = None
    if payload.severity is not None:
        incident.severity = payload.severity
    if payload.owner_id is not None:
        incident.owner_id = payload.owner_id
    if payload.resolution is not None:
        incident.resolution = payload.resolution
    if payload.category is not None:
        incident.category = payload.category

    db.commit()
    db.refresh(incident)
    write_audit(
        db,
        action="incidents.updated",
        user_id=request_user.id,
        resource_type="incident",
        resource_id=incident.id,
        details={
            "incident_id": incident.incident_id,
            "patch": payload.model_dump(exclude_unset=True),
        },
    )
    db.commit()
    db.refresh(incident)
    return _incident_read(db, incident)


@router.post(
    "/{incident_id}/alerts", response_model=IncidentRead, summary="Attach an alert to an incident"
)
def attach_alert(
    incident_id: str,
    alert_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("incidents:write")),
) -> IncidentRead:
    incident = _incident_or_404(db, incident_id)
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id))
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    if alert.id not in (incident.related_alert_ids or []):
        incident.related_alert_ids = [*(incident.related_alert_ids or []), alert.id]
    if alert.event_ids:
        for event_id in alert.event_ids:
            if event_id not in (incident.related_event_ids or []):
                incident.related_event_ids = [*(incident.related_event_ids or []), event_id]
    incident.mitre_techniques = enrich_incident_mitre(db, incident)
    db.commit()
    db.refresh(incident)
    return _incident_read(db, incident)


@router.post(
    "/{incident_id}/notes",
    response_model=IncidentRead,
    summary="Append a note to an incident timeline",
)
def add_note(
    incident_id: str,
    payload: IncidentNoteWrite,
    db: Session = Depends(get_db),
    request_user: User = Depends(require_permission("incidents:write")),
) -> IncidentRead:
    incident = _incident_or_404(db, incident_id)
    entry = {
        "author": request_user.username,
        "note": payload.note,
        "at": datetime.now(UTC).isoformat(),
    }
    incident.notes = [*(incident.notes or []), entry]
    db.commit()
    db.refresh(incident)
    return _incident_read(db, incident)
