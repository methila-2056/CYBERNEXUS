"""Pydantic schemas for endpoint inventory and agent telemetry."""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class EndpointRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    endpoint_id: str
    hostname: str
    os: str | None
    os_version: str | None
    ip_address: str | None
    mac_address: str | None
    agent_status: str
    last_seen: datetime | None
    risk_level: str
    logged_in_user: str | None
    process_count: int | None
    security_status: dict | None
    created_at: datetime
    updated_at: datetime


class EndpointPage(BaseModel):
    items: list[EndpointRead]
    total: int
    page: int
    page_size: int
    pages: int


class EndpointStats(BaseModel):
    total: int
    online: int
    offline: int
    unknown: int
    by_risk: dict[str, int]


class EndpointPatch(BaseModel):
    agent_status: str | None = Field(default=None, pattern="^(online|offline|unknown)$")
    risk_level: str | None = Field(default=None, pattern="^(low|medium|high|critical)$")
    logged_in_user: str | None = None

    @model_validator(mode="after")
    def _require_field(self) -> "EndpointPatch":
        if all(
            value is None for value in (self.agent_status, self.risk_level, self.logged_in_user)
        ):
            raise ValueError("provide at least one field to update")
        return self


class EndpointHeartbeat(BaseModel):
    hostname: str = Field(min_length=1, max_length=255)
    os: str | None = Field(default=None, max_length=64)
    os_version: str | None = Field(default=None, max_length=64)
    ip_address: str | None = Field(default=None, max_length=64)
    mac_address: str | None = Field(default=None, max_length=32)
    logged_in_user: str | None = Field(default=None, max_length=255)
    process_count: int | None = Field(default=None, ge=0)
    security_status: dict | None = None
