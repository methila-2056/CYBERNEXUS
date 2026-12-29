"""ORM models for the detection layer (rules + rule matches).

Implements ``detection_rules`` and ``rule_matches`` from docs/database-schema.md.
Matches are produced synchronously during event ingestion by the correlation
service, then promoted to alerts in Phase 6.
"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.auth import utcnow
from app.models.columns import BigIntegerPk


class DetectionRule(Base):
    __tablename__ = "detection_rules"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    rule_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium", index=True)
    logic: Mapped[dict] = mapped_column(JSON, nullable=False)
    doc: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    mitre_tactic: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    mitre_technique: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    mitre_technique_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    matches: Mapped[list["RuleMatch"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan"
    )


class RuleMatch(Base):
    __tablename__ = "rule_matches"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("detection_rules.id"), nullable=False, index=True
    )
    security_event_id: Mapped[int | None] = mapped_column(
        ForeignKey("security_events.id"), nullable=False, index=True
    )
    match_key: Mapped[str] = mapped_column(String(64), nullable=False)
    match_value: Mapped[str | None] = mapped_column(String(255), nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    window_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    mitre_technique: Mapped[str | None] = mapped_column(String(16), nullable=True)
    first_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    rule: Mapped[DetectionRule] = relationship(back_populates="matches")
    security_event: Mapped["SecurityEvent"] = relationship()  # noqa: F821
