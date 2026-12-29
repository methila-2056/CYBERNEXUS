"""Pydantic schemas for the web security lab (Phase 9)."""

from pydantic import BaseModel, Field

from app.schemas.events import EventRead


class SeverityCount(BaseModel):
    severity: str
    count: int


class TechniqueCount(BaseModel):
    technique: str
    count: int


class EventTypeCount(BaseModel):
    event_type: str
    count: int


class DetectionCount(BaseModel):
    rule_id: str
    rule_name: str
    count: int


class WebOverview(BaseModel):
    generated_at: str
    window_hours: int
    attacks_total: int
    attacks_all_time: int
    severity_counts: list[SeverityCount]
    technique_counts: list[TechniqueCount]
    event_type_counts: list[EventTypeCount]
    detections: list[DetectionCount]


class AttackPage(BaseModel):
    items: list[EventRead]
    total: int
    page: int
    page_size: int
    pages: int


class SimulateAttackRequest(BaseModel):
    technique: str = Field(pattern="^(sqli|xss|path_traversal|web_probe)$")
    target_url: str | None = Field(default=None, max_length=2048)
    source_ip: str | None = Field(default=None, max_length=64)


class SimulationResult(BaseModel):
    technique: str
    ingested: int
    duplicated: int
    events: list[EventRead]
