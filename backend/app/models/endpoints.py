"""ORM model for simulated endpoint telemetry (Phase 7).

Implements the `endpoints` table from docs/database-schema.md. In the lab an
endpoint is any monitored host that reports a heartbeat and risk posture; the
real agent protocol arrives in the collectors phases, and this table is the
inventory those agents will be written back to.
"""

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.auth import utcnow
from app.models.columns import BigIntegerPk


class Endpoint(Base):
    __tablename__ = "endpoints"

    id: Mapped[int] = mapped_column(BigIntegerPk, primary_key=True)
    endpoint_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    os: Mapped[str | None] = mapped_column(String(64), nullable=True)
    os_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mac_address: Mapped[str | None] = mapped_column(String(32), nullable=True)
    agent_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="unknown", index=True
    )
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low", index=True)
    logged_in_user: Mapped[str | None] = mapped_column(String(255), nullable=True)
    process_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    security_status: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
