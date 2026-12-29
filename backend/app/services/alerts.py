"""Alert & incident service.

Detections (rules matches) are promoted to alerts automatically as they are
recorded: escalation from Phase 5 to Phase 6. Risk scoring is deliberately
documented and deterministic: severity contributes a base score, which the
match count scales upward until it saturates at 100.
"""

import logging
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.alerts import Alert, Incident
from app.models.detection import DetectionRule, RuleMatch

logger = logging.getLogger("cybernexus.alerts")

SEVERITY_RISK_BASE = {
    "critical": 90,
    "high": 75,
    "medium": 55,
    "low": 35,
    "info": 20,
}

CONFIDENCE_BASE = 0.7

RESOLVED_STATUSES = {"resolved", "false_positive"}
INCIDENT_RESOLVED_STATUSES = {"resolved", "closed"}


def risk_score_for(severity: str, match_count: int) -> int:
    """Deterministic risk score from severity base plus match-count scaling."""
    base = SEVERITY_RISK_BASE.get(severity, 40)
    multiplier = min(max(match_count - 1, 0) * 3, 15)  # up to +15 for strong signals
    return min(base + multiplier, 100)


def _new_alert_id(db: Session) -> str:
    while True:
        candidate = f"A-{secrets.token_hex(4).upper()}"
        if db.scalar(select(Alert).where(Alert.alert_id == candidate)) is None:
            return candidate


def create_alert_for_match(db: Session, match: RuleMatch, rule: DetectionRule) -> Alert:
    """Escalate one rule match into an alert."""
    alert = Alert(
        alert_id=_new_alert_id(db),
        title=rule.name,
        description=(
            f"Rule {rule.rule_id} matched {match.count}x "
            f"{match.match_key}={match.match_value} within {match.window_seconds}s."
        ),
        severity=rule.severity,
        confidence=CONFIDENCE_BASE,
        risk_score=risk_score_for(rule.severity, match.count),
        event_ids=[match.security_event_id],
        rule_id=rule.id,
        source="detection_engine",
        affected_asset=match.match_value,
        status="new",
    )
    db.add(alert)
    db.flush()
    logger.info(
        "alert_created alert_id=%s rule=%s key=%s score=%s",
        alert.alert_id,
        rule.rule_id,
        match.match_key,
        alert.risk_score,
    )
    return alert


def _new_incident_id(db: Session) -> str:
    while True:
        candidate = f"INC-{secrets.token_hex(4).upper()}"
        if db.scalar(select(Incident).where(Incident.incident_id == candidate)) is None:
            return candidate


def create_incident(
    db: Session,
    *,
    title: str,
    category: str | None,
    severity: str,
    status: str,
    related_alert_ids: list[int] | None,
    affected_assets: list[str] | None,
    related_event_ids: list[int] | None,
) -> Incident:
    incident = Incident(
        incident_id=_new_incident_id(db),
        title=title,
        category=category or "incident",
        severity=severity,
        status=status,
        affected_assets=affected_assets or [],
        related_alert_ids=related_alert_ids or [],
        related_event_ids=related_event_ids or [],
        iocs=[],
        mitre_techniques=[],
        notes=[],
        response_actions=[],
    )
    db.add(incident)
    db.flush()
    return incident


def enrich_incident_mitre(db: Session, incident: Incident) -> list[str]:
    """Collect MITRE techniques from linked rules for the incident."""
    techniques: set[str] = set()
    for alert_id in incident.related_alert_ids or []:
        alert = db.get(Alert, alert_id)
        if alert is None or alert.rule_id is None:
            continue
        rule = db.get(DetectionRule, alert.rule_id)
        if rule and rule.mitre_technique:
            techniques.add(rule.mitre_technique)
    incident.mitre_techniques = sorted(techniques)
    return sorted(techniques)
