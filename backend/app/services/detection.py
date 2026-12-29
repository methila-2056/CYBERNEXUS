"""Detection-rule service.

Loads the curated detection-engine rule catalogue into ``detection_rules``,
then evaluates enabled rules against the normalized event store whenever a
batch lands. Matches are recorded in ``rule_matches`` and later promoted to
alerts (Phase 6).

The evaluator translates rule conditions onto the canonical schema, joining the
typed auth/network tables where the field lives there. A rule fires when its
aggregate (count / count-distinct over the group column) meets the threshold
within the rolling window.
"""

import logging
from datetime import UTC, datetime, timedelta

from detection_engine.rules import load_rules
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.paths import REPO_ROOT
from app.models.detection import DetectionRule, RuleMatch
from app.models.events import AuthenticationEvent, NetworkEvent, SecurityEvent
from app.services.alerts import create_alert_for_match

logger = logging.getLogger("cybernexus.detection")

RULES_DIR = REPO_ROOT / "rules"

# Canonical logical fields -> ORM columns (main table + optional typed join).
_SECURITY_FIELDS = {
    "source_type": SecurityEvent.source_type,
    "source_name": SecurityEvent.source_name,
    "hostname": SecurityEvent.hostname,
    "username": SecurityEvent.username,
    "source_ip": SecurityEvent.source_ip,
    "destination_ip": SecurityEvent.destination_ip,
    "destination_port": SecurityEvent.destination_port,
    "protocol": SecurityEvent.protocol,
    "event_type": SecurityEvent.event_type,
    "category": SecurityEvent.category,
    "severity": SecurityEvent.severity,
    "user_agent": SecurityEvent.user_agent,
    "domain": SecurityEvent.domain,
    "file_hash": SecurityEvent.file_hash,
    "process_name": SecurityEvent.process_name,
    "url": SecurityEvent.url,
}

_AUTH_FIELDS = {
    "success": AuthenticationEvent.success,
    "auth_type": AuthenticationEvent.auth_type,
    "failure_reason": AuthenticationEvent.failure_reason,
    "service": AuthenticationEvent.service,
}

_NETWORK_FIELDS = {
    "dns_query": NetworkEvent.dns_query,
    "status": NetworkEvent.status,
    "connection_count": NetworkEvent.connection_count,
}


def _column_for(field: str):
    if field in _SECURITY_FIELDS:
        return _SECURITY_FIELDS[field], False
    if field in _AUTH_FIELDS:
        return _AUTH_FIELDS[field], True
    if field in _NETWORK_FIELDS:
        return _NETWORK_FIELDS[field], True
    raise ValueError(f"unsupported rule field {field!r}")


def _apply_condition(stmt: Select, field: str, operator: str, value):
    column, _ = _column_for(field)
    if operator == "eq":
        if value is None:
            stmt = stmt.where(column.is_(None))
        elif isinstance(value, list):
            stmt = stmt.where(column.in_(value))
        else:
            stmt = stmt.where(column == value)
    elif operator == "neq":
        stmt = stmt.where(column.is_not(None) if value is None else column != value)
    elif operator == "like":
        stmt = stmt.where(column.ilike(f"%{value}%"))
    elif operator == "in":
        stmt = stmt.where(column.in_(value))
    elif operator in {"gt", "gte", "lt", "lte"}:
        comparison = {
            "gt": column > value,
            "gte": column >= value,
            "lt": column < value,
            "lte": column <= value,
        }[operator]
        stmt = stmt.where(comparison)
    else:
        raise ValueError(f"unsupported operator {operator!r}")
    return stmt


def sync_builtin_rules(db: Session) -> int:
    """Upsert rules from the YAML catalogue.

    Builtin attribute values refresh in place, but the ``enabled`` flag is
    preserved once a rule exists so analyst toggles survive re-syncs.
    Returns the number of rules loaded.
    """
    definitions = load_rules(RULES_DIR)
    count = 0
    for definition in definitions:
        existing = db.scalar(
            select(DetectionRule).where(DetectionRule.rule_id == definition.rule_id)
        )
        fields = {
            "rule_id": definition.rule_id,
            "name": definition.name,
            "description": definition.description,
            "category": definition.category,
            "severity": definition.severity,
            "logic": definition.canonical(),
            "doc": definition.doc,
            "version": definition.version,
            "author": definition.author,
            "source": definition.doc.get("source"),
            "builtin": True,
            "mitre_tactic": definition.mitre_tactic,
            "mitre_technique": definition.mitre_technique,
            "mitre_technique_name": definition.mitre_technique_name,
        }
        if existing is None:
            db.add(DetectionRule(**fields, enabled=True))
        else:
            for key, value in fields.items():
                setattr(existing, key, value)
        count += 1
    db.commit()
    return count


def evaluate_rule(db: Session, rule: DetectionRule, now: datetime) -> list[dict]:
    """Evaluate one enabled rule against the store, returning aggregate rows.

    Each returned row: ``{"key", "value", "count", "latest_event_id"}``.
    """
    logic = rule.logic or {}
    window_seconds = int(logic.get("time_window_seconds", 300))
    threshold = int(logic.get("threshold", 1))
    group_by = str(logic.get("group_by", "source_ip"))
    aggregate = str(logic.get("aggregate", "count"))
    distinct_field = logic.get("distinct_field")

    group_column, group_is_typed = _column_for(group_by)
    cutoff = (now - timedelta(seconds=window_seconds)).replace(tzinfo=None)

    conditions = logic.get("conditions", [])
    distinct_column, _ = (
        _column_for(distinct_field)
        if distinct_field and aggregate == "count_distinct"
        else (None, False)
    )

    stmt = select(
        group_column,
        func.count(func.distinct(distinct_column))
        if aggregate == "count_distinct"
        else func.count(SecurityEvent.id),
        func.max(SecurityEvent.id),
    )

    needs_auth_join = (
        group_is_typed
        or (distinct_field in _AUTH_FIELDS)
        or any(_needs_auth_join(condition) for condition in conditions)
    )
    needs_network_join = distinct_field in _NETWORK_FIELDS or _needs_network_join(conditions)
    if needs_auth_join:
        stmt = stmt.outerjoin(AuthenticationEvent, AuthenticationEvent.event_id == SecurityEvent.id)
    if needs_network_join:
        stmt = stmt.outerjoin(NetworkEvent, NetworkEvent.event_id == SecurityEvent.id)

    stmt = stmt.where(SecurityEvent.timestamp >= cutoff)
    for condition in conditions:
        stmt = _apply_condition(
            stmt, condition["field"], condition["operator"], condition.get("value")
        )

    if distinct_column is not None:
        stmt = stmt.group_by(group_column, distinct_column)

    results = []
    for key, count, latest_id in db.execute(stmt):
        if count >= threshold and key is not None:
            results.append(
                {
                    "key": str(key),
                    "value": str(key),
                    "count": int(count),
                    "latest_event_id": latest_id,
                }
            )
    return results


def _needs_auth_join(condition: dict) -> bool:
    return condition.get("field") in _AUTH_FIELDS


def _needs_network_join(conditions: list[dict]) -> bool:
    return any(condition.get("field") in _NETWORK_FIELDS for condition in conditions)


def correlate_events(db: Session, events: list[SecurityEvent]) -> list[RuleMatch]:
    """Run every enabled rule against the store; return touched matches."""
    if not events:
        return []
    now = datetime.now(UTC)

    matches: list[RuleMatch] = []
    rules = db.scalars(
        select(DetectionRule).where(DetectionRule.enabled.is_(True)).order_by(DetectionRule.rule_id)
    ).all()

    for rule in rules:
        logic = rule.logic or {}
        window_seconds = int(logic.get("time_window_seconds", 300))
        try:
            rows = evaluate_rule(db, rule, now)
        except Exception:  # noqa: BLE001 - rule errors must never break ingestion
            logger.exception("rule_evaluation_failed rule_id=%s", rule.rule_id)
            continue

        cutoff = now - timedelta(seconds=window_seconds)
        for row in rows:
            existing = db.scalar(
                select(RuleMatch).where(
                    RuleMatch.rule_id == rule.id,
                    RuleMatch.match_key == row["key"],
                    RuleMatch.last_seen >= cutoff,
                )
            )
            if existing is not None:
                existing.count = row["count"]
                existing.last_seen = now
                matches.append(existing)
                continue
            created = RuleMatch(
                rule_id=rule.id,
                security_event_id=row["latest_event_id"],
                match_key=row["key"],
                match_value=row["value"],
                count=row["count"],
                window_seconds=window_seconds,
                severity=rule.severity,
                mitre_technique=rule.mitre_technique,
                first_seen=now,
                last_seen=now,
            )
            db.add(created)
            db.flush()
            try:
                create_alert_for_match(db, created, rule)
            except Exception:  # noqa: BLE001 - alert escalation must not drop the match
                logger.exception("alert_escalation_failed rule_id=%s", rule.rule_id)
            matches.append(created)
    db.commit()
    return matches
