"""Immutable audit log helper.

`audit_logs` is insert-only: this module is the only way rows are written and
the API layer exposes no update/delete paths for it (tested in Phase 3+).
"""

from sqlalchemy.orm import Session

from app.models.auth import AuditLog


def write_audit(
    db: Session,
    *,
    action: str,
    user_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    """Persist one audit entry and commit immediately."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(entry)
    db.commit()
    return entry
