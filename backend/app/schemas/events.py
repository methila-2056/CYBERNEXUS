"""Pydantic schemas for event ingestion and search."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import EventSourceType, Severity


class RawEvent(BaseModel):
    """Arbitrary raw telemetry accepted by the ingestion API.

    The collectors normalizer maps it onto the canonical schema server-side,
    so any field shape described in docs (Sysmon-style, auth, Suricata EVE,
    cloud audit, etc.) is acceptable as long as it is a JSON object.
    """

    model_config = ConfigDict(extra="allow")

    family: str | None = Field(default=None, max_length=32)
    event_id: str | None = Field(default=None, max_length=128)
    timestamp: str | int | float | datetime | None = None
    raw_message: str | None = None


class IngestedEvent(BaseModel):
    """Canonical, validated event used by the bulk endpoint / generators."""

    model_config = ConfigDict(extra="ignore")

    event_id: str | None = Field(default=None, max_length=128)
    timestamp: datetime = Field(default_factory=lambda: datetime.now().astimezone())
    source_type: EventSourceType = EventSourceType.OTHER
    source_name: str | None = Field(default=None, max_length=255)
    hostname: str | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, max_length=255)
    source_ip: str | None = Field(default=None, max_length=64)
    destination_ip: str | None = Field(default=None, max_length=64)
    source_port: int | None = Field(default=None, ge=0, le=65535)
    destination_port: int | None = Field(default=None, ge=0, le=65535)
    protocol: str | None = Field(default=None, max_length=16)
    event_type: str | None = Field(default=None, max_length=128)
    category: str | None = Field(default=None, max_length=128)
    severity: Severity = Severity.INFO
    raw_message: str | None = None
    normalized_data: dict | None = None
    process_name: str | None = Field(default=None, max_length=255)
    process_id: int | None = None
    file_path: str | None = Field(default=None, max_length=1024)
    file_hash: str | None = Field(default=None, max_length=128)
    domain: str | None = Field(default=None, max_length=255)
    url: str | None = Field(default=None, max_length=2048)
    user_agent: str | None = Field(default=None, max_length=512)
    mitre_tactic: str | None = Field(default=None, max_length=16)
    mitre_technique: str | None = Field(default=None, max_length=16)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    risk_score: int = Field(default=0, ge=0, le=100)

    auth: "AuthEventData | None" = None
    network: "NetworkEventData | None" = None

    @field_validator("timestamp")
    @classmethod
    def _ensure_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class AuthEventData(BaseModel):
    username: str | None = None
    auth_type: str = "password"
    success: bool
    failure_reason: str | None = None
    source_ip: str | None = None
    user_agent: str | None = None
    domain: str | None = None
    service: str | None = None


class NetworkEventData(BaseModel):
    source_ip: str | None = None
    destination_ip: str | None = None
    source_port: int | None = None
    destination_port: int | None = None
    protocol: str | None = None
    bytes_in: int = 0
    bytes_out: int = 0
    packets: int = 0
    connection_count: int = 0
    dns_query: str | None = None
    dns_response: str | None = None
    status: str | None = None


class EventRead(BaseModel):
    """Canonical security event as returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str | None
    timestamp: datetime
    source_type: str
    source_name: str | None
    hostname: str | None
    username: str | None
    source_ip: str | None
    destination_ip: str | None
    source_port: int | None
    destination_port: int | None
    protocol: str | None
    event_type: str | None
    category: str | None
    severity: str
    raw_message: str | None
    normalized_data: dict | None
    process_name: str | None
    process_id: int | None
    file_path: str | None
    file_hash: str | None
    domain: str | None
    url: str | None
    user_agent: str | None
    mitre_tactic: str | None
    mitre_technique: str | None
    confidence: float
    risk_score: int
    ingested_at: datetime


class IngestionResponse(BaseModel):
    ingested: int
    duplicated: int
    event_ids: list[str] = Field(default_factory=list)


class EventPage(BaseModel):
    items: list[EventRead]
    total: int
    page: int
    page_size: int
    pages: int
