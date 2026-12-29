"""Network monitoring service (Phase 8).

Read-only analysis over the flow table (`network_events`) and the canonical
events they attach to. Aggregations run in Python over a bounded recent slice
so behaviour is identical on SQLite and PostgreSQL, mirroring the dashboard
service.

Anomalies are deliberately conservative and documented:
- a flow whose `connection_count` crosses a threshold is treated as scanning
  behaviour (T1046) — even a modest threshold catches port-scan generators;
- DNS queries with no recorded response are flagged as suspicious (T1568);
- any flow attached to a high-risk canonical event is surfaced as-is.
"""

from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.events import NetworkEvent, SecurityEvent

ANOMALY_CONNECTION_THRESHOLD = 5
MAX_ROWS_SCANNED = 20000


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _recent_rows(db: Session, since: datetime) -> list[NetworkEvent]:
    rows = db.scalars(
        select(NetworkEvent)
        .where(NetworkEvent.timestamp >= since)
        .order_by(NetworkEvent.timestamp.desc())
        .limit(MAX_ROWS_SCANNED)
    ).all()
    return rows


def overview(db: Session, window_hours: int = 24) -> dict:
    now = datetime.now(UTC)
    since = now - timedelta(hours=window_hours)

    all_time = db.scalar(select(func.count()).select_from(NetworkEvent)) or 0
    rows = _recent_rows(db, since)

    protocols: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    talkers: Counter[tuple[str | None, str | None, str | None]] = Counter()
    sources: Counter[str | None] = Counter()

    bytes_total = 0
    packets_total = 0
    for row in rows:
        protocols[row.protocol or "unknown"] += 1
        statuses[row.status or "unknown"] += 1
        talkers[(row.source_ip, row.destination_ip, row.protocol)] += 1
        if row.source_ip:
            sources[row.source_ip] += 1
        bytes_total += (row.bytes_in or 0) + (row.bytes_out or 0)
        packets_total += row.packets or 0

    return {
        "generated_at": now.isoformat(),
        "window_hours": window_hours,
        "flows_total": len(rows),
        "flows_all_time": all_time,
        "bytes_total": bytes_total,
        "packets_total": packets_total,
        "distinct_destinations": len({row.destination_ip for row in rows if row.destination_ip}),
        "distinct_sources": len({row.source_ip for row in rows if row.source_ip}),
        "protocols": [
            {"protocol": name, "count": count} for name, count in protocols.most_common()
        ],
        "statuses": [{"status": name, "count": count} for name, count in statuses.most_common()],
        "top_connections": [
            {"source_ip": src, "destination_ip": dst, "protocol": proto, "count": count}
            for (src, dst, proto), count in talkers.most_common(8)
        ],
        "top_sources": [
            {"source_ip": src, "count": count} for src, count in sources.most_common(8)
        ],
    }


def anomalies(db: Session, window_hours: int = 24) -> list[dict]:
    now = datetime.now(UTC)
    since = now - timedelta(hours=window_hours)
    rows = _recent_rows(db, since)
    anomalies_out: list[dict] = []

    flood: Counter[tuple[str | None, str | None]] = Counter()
    for row in rows:
        if (row.connection_count or 0) >= ANOMALY_CONNECTION_THRESHOLD:
            flood[(row.source_ip, row.destination_ip)] += 1
    for (src, dst), count in flood.most_common(10):
        anomalies_out.append(
            {
                "kind": "connection_flood",
                "severity": "medium",
                "technique": "T1046",
                "tactic": "TA0007",
                "title": "Connection flood / possible scanning",
                "description": (
                    f"{src} opened {count} high-connection flows to {dst}; "
                    "consistent with network/service discovery (ATT&CK T1046)."
                ),
                "entities": {"source_ip": src, "destination_ip": dst},
                "count": count,
            }
        )

    dns_gaps: Counter[str | None] = Counter()
    for row in rows:
        if row.dns_query and not row.dns_response:
            dns_gaps[row.source_ip] += 1
    for src, count in dns_gaps.most_common(5):
        anomalies_out.append(
            {
                "kind": "dns_no_response",
                "severity": "low",
                "technique": "T1568",
                "tactic": "TA0011",
                "title": "DNS queries without responses",
                "description": (
                    f"{src} issued {count} DNS queries with no recorded answer; "
                    "possible tunneling/covert channel or observability gap (ATT&CK T1568)."
                ),
                "entities": {"source_ip": src},
                "count": count,
            }
        )

    high_risk_assocs = _high_risk_flows(db, rows)
    for flow in high_risk_assocs:
        anomalies_out.append(
            {
                "kind": "high_risk_flow",
                "severity": "high",
                "technique": flow.get("mitre_technique") or "T1046",
                "tactic": flow.get("mitre_tactic") or "TA0007",
                "title": "High-risk network flow",
                "description": (
                    f"{flow['source_ip']} → {flow['destination_ip']}:{flow['destination_port']} "
                    f"({flow['protocol']}) carries risk score {flow['risk_score']}."
                ),
                "entities": {
                    "source_ip": flow["source_ip"],
                    "destination_ip": flow["destination_ip"],
                },
                "count": 1,
            }
        )

    return anomalies_out


def _high_risk_flows(db: Session, rows: list[NetworkEvent]) -> list[dict]:
    ids = [row.event_id for row in rows if row.event_id]
    if not ids:
        return []
    events = db.execute(select(SecurityEvent).where(SecurityEvent.id.in_(ids))).scalars().all()
    by_id = {event.id: event for event in events}
    result: list[dict] = []
    for row in rows:
        if row.event_id is None:
            continue
        event = by_id.get(row.event_id)
        if event is None or (event.risk_score or 0) < 60:
            continue
        result.append(
            {
                "source_ip": row.source_ip,
                "destination_ip": row.destination_ip,
                "destination_port": row.destination_port,
                "protocol": row.protocol,
                "risk_score": event.risk_score,
                "mitre_technique": event.mitre_technique,
                "mitre_tactic": event.mitre_tactic,
            }
        )
    return result


def connections(
    db: Session,
    *,
    protocol: str | None,
    source_ip: str | None,
    destination_ip: str | None,
    only_anomalous: bool,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    base = select(NetworkEvent)
    if protocol:
        base = base.where(NetworkEvent.protocol == protocol)
    if source_ip:
        base = base.where(NetworkEvent.source_ip == source_ip)
    if destination_ip:
        base = base.where(NetworkEvent.destination_ip == destination_ip)
    if only_anomalous:
        base = base.where(NetworkEvent.connection_count >= ANOMALY_CONNECTION_THRESHOLD)

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(NetworkEvent.timestamp.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()

    ids = [row.event_id for row in rows if row.event_id]
    rich: dict[int, SecurityEvent] = {}
    if ids:
        rich = {
            event.id: event
            for event in db.execute(select(SecurityEvent).where(SecurityEvent.id.in_(ids)))
            .scalars()
            .all()
        }

    items: list[dict] = []
    for row in rows:
        event = rich.get(row.event_id) if row.event_id else None
        items.append(
            {
                "id": row.id,
                "event_id": row.event_id,
                "timestamp": row.timestamp,
                "source_ip": row.source_ip,
                "destination_ip": row.destination_ip,
                "source_port": row.source_port,
                "destination_port": row.destination_port,
                "protocol": row.protocol,
                "bytes_in": row.bytes_in,
                "bytes_out": row.bytes_out,
                "packets": row.packets,
                "connection_count": row.connection_count,
                "dns_query": row.dns_query,
                "dns_response": row.dns_response,
                "status": row.status,
                "severity": event.severity if event else None,
                "risk_score": event.risk_score if event else 0,
                "mitre_technique": event.mitre_technique if event else None,
                "hostname": event.hostname if event else None,
            }
        )
    return items, total
