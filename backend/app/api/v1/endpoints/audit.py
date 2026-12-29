"""Read-only audit log endpoint.

`audit_logs` is insert-only by design; this router exposes only read access.
No update or delete routes exist for audit entries (tested in the auth suite).
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.database import get_db
from app.models.auth import AuditLog, User
from app.schemas.auth import AuditLogRead

router = APIRouter()


@router.get("", response_model=list[AuditLogRead], summary="List audit log entries")
def list_audit_logs(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:read")),
) -> list[AuditLogRead]:
    """Return the 200 most recent immutable audit entries, newest first."""
    entries = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(200)
    ).all()
    return [AuditLogRead.model_validate(entry) for entry in entries]


@router.get("/{entry_id}", response_model=AuditLogRead, summary="Get one audit entry")
def get_audit_log(
    entry_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("audit:read")),
) -> AuditLogRead:
    entry = db.get(AuditLog, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Audit entry not found.")
    return AuditLogRead.model_validate(entry)
