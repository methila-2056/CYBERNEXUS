"""Alert endpoints: triage queue, status updates, and analyst notes."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.audit import write_audit
from app.core.database import get_db
from app.models.alerts import Alert, AlertNote
from app.models.auth import User
from app.models.detection import DetectionRule
from app.schemas.alerts import (
    AlertNoteCreate,
    AlertNoteRead,
    AlertPage,
    AlertPatch,
    AlertRead,
)

router = APIRouter()

RESOLVED_STATUSES = {"resolved", "false_positive"}


def _alert_or_404(db: Session, alert_id: str) -> Alert:
    alert = db.scalar(select(Alert).where(Alert.alert_id == alert_id))
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


def _alert_read(db: Session, alert: Alert, notes: list[AlertNote] | None = None) -> AlertRead:
    rule = db.get(DetectionRule, alert.rule_id) if alert.rule_id else None
    assignee = alert.assignee
    note_lines = notes if notes is not None else alert.notes
    return AlertRead(
        id=alert.id,
        alert_id=alert.alert_id,
        title=alert.title,
        description=alert.description,
        severity=alert.severity,
        confidence=alert.confidence,
        risk_score=alert.risk_score,
        event_ids=alert.event_ids,
        rule_id=alert.rule_id,
        rule_code=rule.rule_id if rule else None,
        rule_name=rule.name if rule else None,
        source=alert.source,
        affected_asset=alert.affected_asset,
        status=alert.status,
        assignee_id=alert.assignee_id,
        assignee_name=assignee.username if assignee else None,
        created_at=alert.created_at,
        updated_at=alert.updated_at,
        resolved_at=alert.resolved_at,
        note_count=len(note_lines),
    )


@router.get("", response_model=AlertPage, summary="List alerts")
def list_alerts(
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    severity: str | None = Query(default=None, max_length=16),
    source: str | None = Query(default=None, max_length=64),
    assignee_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("alerts:read")),
) -> AlertPage:
    base = select(Alert)
    if status_filter:
        base = base.where(Alert.status == status_filter)
    if severity:
        base = base.where(Alert.severity == severity)
    if source:
        base = base.where(Alert.source == source)
    if assignee_id:
        base = base.where(Alert.assignee_id == assignee_id)

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(Alert.risk_score.desc(), Alert.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AlertPage(
        items=[_alert_read(db, alert) for alert in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/{alert_id}", response_model=AlertRead, summary="Get an alert")
def get_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("alerts:read")),
) -> AlertRead:
    return _alert_read(db, _alert_or_404(db, alert_id))


@router.patch(
    "/{alert_id}", response_model=AlertRead, summary="Update alert status/severity/assignee"
)
def patch_alert(
    alert_id: str,
    payload: AlertPatch,
    request_user: User = Depends(require_permission("alerts:write")),
    db: Session = Depends(get_db),
) -> AlertRead:
    alert = _alert_or_404(db, alert_id)
    if payload.status is not None:
        alert.status = payload.status
        if payload.status in RESOLVED_STATUSES and alert.resolved_at is None:
            alert.resolved_at = datetime.now(UTC)
        elif payload.status not in RESOLVED_STATUSES:
            alert.resolved_at = None
    if payload.severity is not None:
        alert.severity = payload.severity
    if payload.assignee_id is not None:
        alert.assignee_id = payload.assignee_id

    db.commit()
    db.refresh(alert)
    write_audit(
        db,
        action="alerts.updated",
        user_id=request_user.id,
        resource_type="alert",
        resource_id=alert.id,
        details={"alert_id": alert.alert_id, "patch": payload.model_dump(exclude_unset=True)},
    )
    db.commit()
    db.refresh(alert)
    return _alert_read(db, alert)


@router.get("/{alert_id}/notes", response_model=list[AlertNoteRead], summary="Notes for an alert")
def list_notes(
    alert_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("alerts:read")),
) -> list[AlertNoteRead]:
    alert = _alert_or_404(db, alert_id)
    notes = db.scalars(
        select(AlertNote)
        .where(AlertNote.alert_id == alert.id)
        .order_by(AlertNote.created_at.desc())
    ).all()
    return [
        AlertNoteRead(
            id=note.id,
            user_id=note.user_id,
            author_name=note.author.username if note.author else None,
            note=note.note,
            created_at=note.created_at,
        )
        for note in notes
    ]


@router.post(
    "/{alert_id}/notes",
    response_model=AlertNoteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a note to an alert",
)
def add_note(
    alert_id: str,
    payload: AlertNoteCreate,
    db: Session = Depends(get_db),
    request_user: User = Depends(require_permission("alerts:write")),
) -> AlertNoteRead:
    alert = _alert_or_404(db, alert_id)
    note = AlertNote(alert_id=alert.id, user_id=request_user.id, note=payload.note)
    db.add(note)
    db.commit()
    db.refresh(note)
    return AlertNoteRead(
        id=note.id,
        user_id=note.user_id,
        author_name=request_user.username,
        note=note.note,
        created_at=note.created_at,
    )
