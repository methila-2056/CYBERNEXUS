"""Endpoint inventory and simulated agent telemetry endpoints (Phase 7).

Agents authenticate with the same user principals as the rest of the lab (an
engineer acts as the agent identity). Heartbeats register new endpoints or
refresh an existing one; `endpoints:write` governs both since this is a lab
simulation of telemetry that the real collectors will stream later.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.audit import write_audit
from app.core.database import get_db
from app.models.auth import User
from app.models.endpoints import Endpoint
from app.schemas.endpoints import (
    EndpointHeartbeat,
    EndpointPage,
    EndpointPatch,
    EndpointRead,
    EndpointStats,
)

router = APIRouter()

AGENT_STATUSES = ("online", "offline", "unknown")
RISK_LEVELS = ("low", "medium", "high", "critical")


def _endpoint_or_404(db: Session, endpoint_id: str) -> Endpoint:
    endpoint = db.scalar(select(Endpoint).where(Endpoint.endpoint_id == endpoint_id))
    if endpoint is None:
        raise HTTPException(status_code=404, detail="Endpoint not found")
    return endpoint


@router.get("", response_model=EndpointPage, summary="List endpoints")
def list_endpoints(
    agent_status: str | None = Query(default=None, alias="status", max_length=16),
    risk_level: str | None = Query(default=None, max_length=16),
    search: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("endpoints:read")),
) -> EndpointPage:
    base = select(Endpoint)
    if agent_status:
        base = base.where(Endpoint.agent_status == agent_status)
    if risk_level:
        base = base.where(Endpoint.risk_level == risk_level)
    if search:
        term = f"%{search}%"
        base = base.where(
            Endpoint.hostname.ilike(term)
            | Endpoint.endpoint_id.ilike(term)
            | Endpoint.ip_address.ilike(term)
        )

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(Endpoint.hostname).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return EndpointPage(
        items=[EndpointRead.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/stats", response_model=EndpointStats, summary="Endpoint inventory summary")
def endpoint_stats(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("endpoints:read")),
) -> EndpointStats:
    rows = db.execute(select(Endpoint.agent_status, Endpoint.risk_level)).all()
    total = len(rows)
    online = sum(1 for row in rows if row[0] == "online")
    offline = sum(1 for row in rows if row[0] == "offline")
    unknown = total - online - offline
    by_risk = {level: 0 for level in RISK_LEVELS}
    for _, risk in rows:
        if risk in by_risk:
            by_risk[risk] += 1
    return EndpointStats(
        total=total,
        online=online,
        offline=offline,
        unknown=unknown,
        by_risk=by_risk,
    )


@router.get("/{endpoint_id}", response_model=EndpointRead, summary="Get an endpoint")
def get_endpoint(
    endpoint_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("endpoints:read")),
) -> EndpointRead:
    return EndpointRead.model_validate(_endpoint_or_404(db, endpoint_id))


@router.patch("/{endpoint_id}", response_model=EndpointRead, summary="Update endpoint posture")
def patch_endpoint(
    endpoint_id: str,
    payload: EndpointPatch,
    db: Session = Depends(get_db),
    request_user: User = Depends(require_permission("endpoints:write")),
) -> EndpointRead:
    endpoint = _endpoint_or_404(db, endpoint_id)
    if payload.agent_status is not None:
        endpoint.agent_status = payload.agent_status
    if payload.risk_level is not None:
        endpoint.risk_level = payload.risk_level
    if payload.logged_in_user is not None:
        endpoint.logged_in_user = payload.logged_in_user

    db.commit()
    db.refresh(endpoint)
    write_audit(
        db,
        action="endpoints.updated",
        user_id=request_user.id,
        resource_type="endpoint",
        resource_id=endpoint.id,
        details={
            "endpoint_id": endpoint.endpoint_id,
            "patch": payload.model_dump(exclude_unset=True),
        },
    )
    db.commit()
    db.refresh(endpoint)
    return EndpointRead.model_validate(endpoint)


@router.post(
    "/{endpoint_id}/heartbeat",
    response_model=EndpointRead,
    summary="Report agent heartbeat (simulated)",
)
def heartbeat(
    endpoint_id: str,
    payload: EndpointHeartbeat,
    db: Session = Depends(get_db),
    request_user: User = Depends(require_permission("endpoints:write")),
) -> EndpointRead:
    now = datetime.now(UTC)
    endpoint = db.scalar(select(Endpoint).where(Endpoint.endpoint_id == endpoint_id))
    created = endpoint is None
    if endpoint is None:
        endpoint = Endpoint(
            endpoint_id=endpoint_id,
            hostname=payload.hostname,
            os=payload.os,
            os_version=payload.os_version,
            ip_address=payload.ip_address,
            mac_address=payload.mac_address,
            agent_status="online",
            last_seen=now,
            risk_level="low",
            logged_in_user=payload.logged_in_user,
            process_count=payload.process_count,
            security_status=payload.security_status,
        )
        db.add(endpoint)
    else:
        endpoint.hostname = payload.hostname
        endpoint.os = payload.os or endpoint.os
        endpoint.os_version = payload.os_version or endpoint.os_version
        endpoint.ip_address = payload.ip_address or endpoint.ip_address
        endpoint.mac_address = payload.mac_address or endpoint.mac_address
        endpoint.logged_in_user = payload.logged_in_user
        endpoint.process_count = payload.process_count
        endpoint.security_status = payload.security_status
        endpoint.last_seen = now
        endpoint.agent_status = "online"

    db.commit()
    db.refresh(endpoint)
    write_audit(
        db,
        action="endpoints.heartbeat",
        user_id=request_user.id,
        resource_type="endpoint",
        resource_id=endpoint.id,
        details={"endpoint_id": endpoint.endpoint_id, "created": created},
    )
    db.commit()
    db.refresh(endpoint)
    return EndpointRead.model_validate(endpoint)
