"""Detection endpoints: rules CRUD (read/toggle/create) and rule matches."""

from datetime import datetime

from detection_engine.rules import RuleValidationError, parse_rule
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.database import get_db
from app.models.auth import User
from app.models.detection import DetectionRule, RuleMatch
from app.schemas.detection import (
    RuleCreate,
    RuleMatchPage,
    RuleMatchRead,
    RulePatch,
    RuleRead,
)

router = APIRouter()


def _rule_or_404(db: Session, rule_id: str) -> DetectionRule:
    rule = db.scalar(select(DetectionRule).where(DetectionRule.rule_id == rule_id))
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


def _next_custom_id(db: Session) -> str:
    rows = db.scalars(select(DetectionRule.rule_id)).all()
    numbers = []
    for code in rows:
        if code.startswith("C") and code[1:].isdigit():
            numbers.append(int(code[1:]))
    return f"C{max(numbers, default=9000) + 1}"


def _validate_document(payload: RuleCreate, rule_id: str) -> None:
    """Reuse the engine's field/operator/group validator on custom rules."""
    document = {
        "rule_id": rule_id,
        "name": payload.name,
        "description": payload.description or "",
        "category": payload.category or "custom",
        "severity": payload.severity,
        "version": payload.version,
        "author": payload.author or "cybernexus",
        "mitre": {
            "tactic": payload.mitre_tactic,
            "technique": payload.mitre_technique,
            "technique_name": payload.mitre_technique_name,
        },
        "time_window_seconds": payload.logic.time_window_seconds,
        "threshold": payload.logic.threshold,
        "group_by": payload.logic.group_by,
        "aggregate": payload.logic.aggregate,
        "distinct_field": payload.logic.distinct_field,
        "conditions": [
            {"field": c.field, "operator": c.operator, "value": c.value}
            for c in payload.logic.conditions
        ],
    }
    try:
        parse_rule(document)
    except RuleValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=list[RuleRead], summary="List detection rules")
def list_rules(
    enabled: bool | None = Query(default=None),
    severity: str | None = Query(default=None, max_length=16),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("rules:read")),
) -> list[RuleRead]:
    stmt = select(DetectionRule).order_by(DetectionRule.rule_id)
    if enabled is not None:
        stmt = stmt.where(DetectionRule.enabled.is_(enabled))
    if severity:
        stmt = stmt.where(DetectionRule.severity == severity)
    rules = db.scalars(stmt).all()
    return [RuleRead.model_validate(rule) for rule in rules]


@router.post(
    "",
    response_model=RuleRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a detection rule",
)
def create_rule(
    payload: RuleCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("rules:write")),
) -> RuleRead:
    rule_id = _next_custom_id(db)
    logic = payload.logic.model_dump()
    _validate_document(payload, rule_id)

    rule = DetectionRule(
        rule_id=rule_id,
        name=payload.name,
        description=payload.description,
        category=payload.category or "custom",
        severity=payload.severity,
        logic=logic,
        doc={"source": "custom"},
        source="custom",
        version=payload.version,
        author=payload.author or "cybernexus",
        builtin=False,
        enabled=True,
        mitre_tactic=payload.mitre_tactic,
        mitre_technique=payload.mitre_technique,
        mitre_technique_name=payload.mitre_technique_name,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return RuleRead.model_validate(rule)


@router.get("/matches", response_model=RuleMatchPage, summary="All rule matches")
def all_matches(
    rule_id: str | None = Query(default=None, max_length=32),
    severity: str | None = Query(default=None, max_length=16),
    from_: str | None = Query(default=None, alias="from"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("rules:read")),
) -> RuleMatchPage:
    base = select(RuleMatch).join(DetectionRule, DetectionRule.id == RuleMatch.rule_id)
    if rule_id:
        base = base.where(DetectionRule.rule_id == rule_id)
    if severity:
        base = base.where(RuleMatch.severity == severity)
    if from_:
        try:
            parsed = datetime.fromisoformat(from_)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid 'from' timestamp") from exc
        base = base.where(RuleMatch.last_seen >= parsed)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(RuleMatch.last_seen.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return RuleMatchPage(
        items=[_match_read(db, row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/{rule_id}", response_model=RuleRead, summary="Get a rule")
def get_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("rules:read")),
) -> RuleRead:
    return RuleRead.model_validate(_rule_or_404(db, rule_id))


@router.patch("/{rule_id}", response_model=RuleRead, summary="Update a rule")
def patch_rule(
    rule_id: str,
    payload: RulePatch,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("rules:write")),
) -> RuleRead:
    rule = _rule_or_404(db, rule_id)
    if payload.enabled is not None:
        rule.enabled = payload.enabled
    if payload.severity is not None:
        rule.severity = payload.severity
    if payload.description is not None:
        rule.description = payload.description
    db.commit()
    db.refresh(rule)
    return RuleRead.model_validate(rule)


@router.get("/{rule_id}/matches", response_model=RuleMatchPage, summary="Matches for a rule")
def rule_matches(
    rule_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("rules:read")),
) -> RuleMatchPage:
    rule = _rule_or_404(db, rule_id)
    base = select(RuleMatch).where(RuleMatch.rule_id == rule.id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(RuleMatch.last_seen.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return RuleMatchPage(
        items=[_match_read(db, row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


def _match_read(db: Session, match: RuleMatch) -> RuleMatchRead:
    rule = match.rule if match.rule is not None else db.get(DetectionRule, match.rule_id)
    return RuleMatchRead(
        id=match.id,
        rule_id=match.rule_id,
        rule_name=rule.name if rule else None,
        rule_code=rule.rule_id if rule else None,
        security_event_id=match.security_event_id,
        match_key=match.match_key,
        match_value=match.match_value,
        count=match.count,
        window_seconds=match.window_seconds,
        severity=match.severity,
        mitre_technique=match.mitre_technique,
        first_seen=match.first_seen,
        last_seen=match.last_seen,
        created_at=match.created_at,
    )
