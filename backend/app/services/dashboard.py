"""Dashboard aggregation service.

Aggregations are performed in Python over a bounded recent slice of events so
the same code works on SQLite (lab) and PostgreSQL (production) without
dialect-specific date functions. This is deliberately simple and documented so
the behaviour is easy to reason about and test.
"""

from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.events import SecurityEvent
from app.schemas.dashboard import (
    DashboardSummary,
    DashboardTechniques,
    DashboardTimeline,
    SeverityCount,
    SourceTypeCount,
    TechniqueCount,
    TimelinePoint,
)

SEVERITY_ORDER = ["critical", "high", "medium", "low", "info"]

MAX_ROWS_SCANNED = 20000


def _as_utc(value: datetime) -> datetime:
    """Normalize naive (SQLite) datetimes to timezone-aware UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _recent_events(db: Session, since: datetime) -> list[SecurityEvent]:
    rows = db.scalars(
        select(SecurityEvent)
        .order_by(SecurityEvent.timestamp.desc(), SecurityEvent.id.desc())
        .limit(MAX_ROWS_SCANNED)
    ).all()
    return [row for row in rows if _as_utc(row.timestamp) >= since]


def build_summary(db: Session, window_hours: int = 24) -> DashboardSummary:
    now = datetime.now(UTC)
    since = now - timedelta(hours=window_hours)

    total = db.scalar(select(func.count()).select_from(SecurityEvent)) or 0
    events = _recent_events(db, since)

    severity_counter: Counter[str] = Counter(event.severity for event in events)
    source_counter: Counter[str] = Counter(event.source_type for event in events)

    return DashboardSummary(
        generated_at=now,
        window_hours=window_hours,
        events_total=total,
        events_window=len(events),
        auth_failures_window=sum(
            1 for event in events if event.source_type == "auth" and (event.risk_score or 0) >= 50
        ),
        unique_source_ips_window=len({event.source_ip for event in events if event.source_ip}),
        high_risk_events_window=sum(1 for event in events if (event.risk_score or 0) >= 70),
        severity_counts=[
            SeverityCount(severity=severity, count=severity_counter.get(severity, 0))
            for severity in SEVERITY_ORDER
        ],
        source_type_counts=[
            SourceTypeCount(source_type=source, count=count)
            for source, count in source_counter.most_common()
        ],
    )


def build_timeline(db: Session, window_hours: int = 24) -> DashboardTimeline:
    now = datetime.now(UTC)
    truncated = now.replace(minute=0, second=0, microsecond=0)
    buckets = {truncated - timedelta(hours=offset): 0 for offset in range(window_hours, -1, -1)}
    since = truncated - timedelta(hours=window_hours)

    for event in _recent_events(db, since):
        bucket = _as_utc(event.timestamp).replace(minute=0, second=0, microsecond=0)
        if bucket in buckets:
            buckets[bucket] += 1

    return DashboardTimeline(
        window_hours=window_hours,
        points=[TimelinePoint(bucket=bucket, count=count) for bucket, count in buckets.items()],
    )


def build_top_techniques(db: Session, limit: int = 10) -> DashboardTechniques:
    counter: Counter[tuple[str, str | None]] = Counter()
    rows = db.execute(
        select(SecurityEvent.mitre_technique, SecurityEvent.mitre_tactic)
        .where(SecurityEvent.mitre_technique.is_not(None))
        .order_by(SecurityEvent.id.desc())
        .limit(MAX_ROWS_SCANNED)
    ).all()

    for technique, tactic in rows:
        if technique:
            counter[(technique, tactic)] += 1

    return DashboardTechniques(
        techniques=[
            TechniqueCount(technique=technique, tactic=tactic, count=count)
            for (technique, tactic), count in counter.most_common(limit)
        ]
    )
