"""ORM models for alerts, notes, and incidents (Phase 6).

Implements ``alerts``, ``alert_notes``, and ``incidents`` from
docs/database-schema.md. Alerts are created automatically when a detection
rule match appears; analysts triage them and escalate into incidents.
"""

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.auth import utcnow
from app.models.columns import BigIntegerPk


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium", index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    event_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("detection_rules.id"), nullable=True, index=True
    )
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    affected_asset: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new", index=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    rule: Mapped["DetectionRule | None"] = relationship()  # noqa: F821
    assignee: Mapped["User | None"] = relationship()  # noqa: F821
    notes: Mapped[list["AlertNote"]] = relationship(
        back_populates="alert", cascade="all, delete-orphan", order_by="AlertNote.created_at"
    )


class AlertNote(Base):
    __tablename__ = "alert_notes"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id"), nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    alert: Mapped[Alert] = relationship(back_populates="notes")
    author: Mapped["User | None"] = relationship()  # noqa: F821


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium", index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    affected_assets: Mapped[list | None] = mapped_column(JSON, nullable=True)
    related_alert_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    related_event_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    iocs: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)
    mitre_techniques: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)
    notes: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)
    response_actions: Mapped[list | None] = mapped_column(JSON, nullable=True, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped["User | None"] = relationship()  # noqa: F821
