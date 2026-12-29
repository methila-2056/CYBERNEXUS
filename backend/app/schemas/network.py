"""Pydantic schemas for network monitoring (Phase 8)."""

from datetime import datetime

from pydantic import BaseModel


class ProtocolCount(BaseModel):
    protocol: str
    count: int


class StatusCount(BaseModel):
    status: str
    count: int


class TopTalker(BaseModel):
    source_ip: str | None
    destination_ip: str | None
    protocol: str | None
    count: int


class TopSource(BaseModel):
    source_ip: str | None
    count: int


class NetworkOverview(BaseModel):
    generated_at: str
    window_hours: int
    flows_total: int
    flows_all_time: int
    bytes_total: int
    packets_total: int
    distinct_destinations: int
    distinct_sources: int
    protocols: list[ProtocolCount]
    statuses: list[StatusCount]
    top_connections: list[TopTalker]
    top_sources: list[TopSource]


class NetworkAnomaly(BaseModel):
    kind: str
    severity: str
    technique: str | None
    tactic: str | None
    title: str
    description: str
    entities: dict[str, str | None]
    count: int


class NetworkConnection(BaseModel):
    id: int
    event_id: int | None
    timestamp: datetime
    source_ip: str | None
    destination_ip: str | None
    source_port: int | None
    destination_port: int | None
    protocol: str | None
    bytes_in: int | None
    bytes_out: int | None
    packets: int | None
    connection_count: int | None
    dns_query: str | None
    dns_response: str | None
    status: str | None
    severity: str | None
    risk_score: int
    mitre_technique: str | None
    hostname: str | None


class NetworkConnectionPage(BaseModel):
    items: list[NetworkConnection]
    total: int
    page: int
    page_size: int
    pages: int
