"""Event correlation service.

Wired into ingestion so every stored batch is evaluated against the detection
rule catalogue (Phase 5). Matches recorded here become alerts in Phase 6. A
failure inside correlation must never break ingestion, so callers guard with
try/except.
"""

import logging

from sqlalchemy.orm import Session

from app.models.detection import RuleMatch
from app.models.events import SecurityEvent
from app.services.detection import correlate_events as evaluate_against_rules

logger = logging.getLogger("cybernexus.correlation")


def correlate_events(db: Session, events: list[SecurityEvent]) -> list[RuleMatch]:
    """Run detection rules against stored events and persist matches."""
    if not events:
        return []
    try:
        matches = evaluate_against_rules(db, events)
        for match in matches:
            logger.debug(
                "rule_match rule_id=%s key=%s count=%s",
                match.rule_id,
                match.match_key,
                match.count,
            )
        return matches
    except Exception:  # noqa: BLE001 - detection must never break ingestion
        logger.exception("correlation_failed batch_size=%s", len(events))
        return []
