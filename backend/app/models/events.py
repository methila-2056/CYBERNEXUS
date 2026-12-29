"""ORM models for the normalized event pipeline.

Implements `security_events` (the central normalized store),
`network_events`, and `authentication_events` from docs/database-schema.md.
Events are evidence: rows are append-only and the API layer exposes no
update/delete paths.
"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.auth import utcnow
from app.models.columns import BigIntegerPk


class SecurityEvent(Base):
    __tablename__ = "security_events"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    event_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hostname: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    destination_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    destination_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    protocol: Mapped[str | None] = mapped_column(String(16), nullable=True)
    event_type: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    category: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info", index=True)
    raw_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    process_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    process_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    file_hash: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mitre_tactic: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    mitre_technique: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    authentication_event: Mapped["AuthenticationEvent | None"] = relationship(
        back_populates="security_event", uselist=False, cascade="all, delete-orphan"
    )
    network_event: Mapped["NetworkEvent | None"] = relationship(
        back_populates="security_event", uselist=False, cascade="all, delete-orphan"
    )


class NetworkEvent(Base):
    __tablename__ = "network_events"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("security_events.id"), nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    destination_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    destination_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    protocol: Mapped[str | None] = mapped_column(String(16), nullable=True)
    bytes_in: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    bytes_out: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    packets: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    connection_count: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    dns_query: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    dns_response: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str | None] = mapped_column(String(32), nullable=True)

    security_event: Mapped[SecurityEvent | None] = relationship(back_populates="network_event")


class AuthenticationEvent(Base):
    __tablename__ = "authentication_events"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("security_events.id"), nullable=True, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    auth_type: Mapped[str] = mapped_column(String(32), nullable=False, default="password")
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    service: Mapped[str | None] = mapped_column(String(128), nullable=True)

    security_event: Mapped[SecurityEvent | None] = relationship(
        back_populates="authentication_event"
    )
