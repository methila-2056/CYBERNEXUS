"""Ingestion service: normalize, deduplicate, store, and correlate events."""

import logging
from datetime import datetime

from collectors.normalize import normalize_raw_event
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import EventSourceType, Severity
from app.models.events import AuthenticationEvent, NetworkEvent, SecurityEvent
from app.schemas.events import IngestedEvent
from app.services.correlation import correlate_events

logger = logging.getLogger("cybernexus.ingestion")

ALLOWED_SEVERITIES = {severity.value for severity in Severity}
ALLOWED_SOURCE_TYPES = {source.value for source in EventSourceType}


def _timestamp(value: datetime) -> datetime:
    return value.replace(tzinfo=None) if value.tzinfo is None else value


def normalize_to_ingested(raw: dict) -> IngestedEvent:
    """Turn one raw payload into a validated IngestedEvent.

    Flattens nested ``auth`` / ``network`` blocks into the flat shape the
    collectors normalizer understands, then validates the result.
    """
    payload = dict(raw)

    auth_block = payload.pop("auth", None)
    if isinstance(auth_block, dict) and auth_block:
        payload.setdefault("family", "auth")
        payload.update(
            {
                key: auth_block[key]
                for key in (
                    "username",
                    "auth_type",
                    "success",
                    "failure_reason",
                    "source_ip",
                    "user_agent",
                    "domain",
                    "service",
                )
                if key in auth_block
            }
        )

    network_block = payload.pop("network", None)
    if isinstance(network_block, dict) and network_block:
        payload.setdefault("family", "network")
        payload.update(
            {
                key: network_block[key]
                for key in (
                    "source_ip",
                    "destination_ip",
                    "source_port",
                    "destination_port",
                    "protocol",
                    "bytes_in",
                    "bytes_out",
                    "packets",
                    "connection_count",
                    "dns_query",
                    "dns_response",
                    "status",
                )
                if key in network_block
            }
        )

    normalized = normalize_raw_event(payload)
    security = normalized["security_event"]
    data = dict(security)

    auth = normalized["auth_event"]
    if auth is not None:
        data["auth"] = auth

    network = normalized["network_event"]
    if network is not None:
        data["network"] = network

    if "timestamp" in data and data["timestamp"]:
        try:
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        except ValueError:
            data.pop("timestamp", None)

    if "severity" in data and data["severity"] not in ALLOWED_SEVERITIES:
        data["severity"] = "info"
    if "source_type" in data and data["source_type"] not in ALLOWED_SOURCE_TYPES:
        data["source_type"] = "other"

    data.setdefault("auth", None)
    data.setdefault("network", None)
    return IngestedEvent(**data)


def ingest_events(db: Session, events: list[IngestedEvent]) -> tuple[list[SecurityEvent], int]:
    """Store a batch of normalized events.

    Returns (created_events, duplicate_count). Events that arrive without an
    ``event_id`` are always stored; events that repeat an existing ``event_id``
    are skipped (idempotent ingestion for retries).
    """
    created: list[SecurityEvent] = []
    duplicates = 0

    for item in events:
        if item.event_id:
            existing = db.scalar(
                select(SecurityEvent).where(SecurityEvent.event_id == item.event_id)
            )
            if existing is not None:
                duplicates += 1
                continue

        event = SecurityEvent(
            event_id=item.event_id,
            timestamp=_timestamp(item.timestamp),
            source_type=item.source_type.value,
            source_name=item.source_name,
            hostname=item.hostname,
            username=item.username,
            source_ip=item.source_ip,
            destination_ip=item.destination_ip,
            source_port=item.source_port,
            destination_port=item.destination_port,
            protocol=item.protocol,
            event_type=item.event_type,
            category=item.category,
            severity=item.severity.value,
            raw_message=item.raw_message,
            normalized_data=item.normalized_data,
            process_name=item.process_name,
            process_id=item.process_id,
            file_path=item.file_path,
            file_hash=item.file_hash,
            domain=item.domain,
            url=item.url,
            user_agent=item.user_agent,
            mitre_tactic=item.mitre_tactic,
            mitre_technique=item.mitre_technique,
            confidence=item.confidence,
            risk_score=item.risk_score,
        )
        db.add(event)
        db.flush()  # obtain event.id for typed rows

        if item.auth is not None:
            db.add(
                AuthenticationEvent(
                    event_id=event.id,
                    timestamp=event.timestamp,
                    username=item.auth.username,
                    auth_type=item.auth.auth_type,
                    success=item.auth.success,
                    failure_reason=item.auth.failure_reason,
                    source_ip=item.auth.source_ip,
                    user_agent=item.auth.user_agent,
                    domain=item.auth.domain,
                    service=item.auth.service,
                )
            )
        if item.network is not None:
            db.add(
                NetworkEvent(
                    event_id=event.id,
                    timestamp=event.timestamp,
                    source_ip=item.network.source_ip or item.source_ip,
                    destination_ip=item.network.destination_ip or item.destination_ip,
                    source_port=item.network.source_port or item.source_port,
                    destination_port=item.network.destination_port or item.destination_port,
                    protocol=item.network.protocol or item.protocol,
                    bytes_in=item.network.bytes_in,
                    bytes_out=item.network.bytes_out,
                    packets=item.network.packets,
                    connection_count=item.network.connection_count,
                    dns_query=item.network.dns_query,
                    dns_response=item.network.dns_response,
                    status=item.network.status,
                )
            )

        db.flush()
        created.append(event)

    db.commit()

    try:
        correlate_events(db, created)
    except Exception:  # noqa: BLE001 - correlation must not break the batch
        logger.exception("correlation_step_failed batch_size=%s", len(created))

    return created, duplicates
