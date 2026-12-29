"""Pydantic schemas for the SOC dashboard aggregates."""

from datetime import datetime

from pydantic import BaseModel, Field


class SeverityCount(BaseModel):
    severity: str
    count: int


class SourceTypeCount(BaseModel):
    source_type: str
    count: int


class TimelinePoint(BaseModel):
    bucket: datetime
    count: int


class TechniqueCount(BaseModel):
    technique: str | None
    tactic: str | None
    count: int


class DashboardSummary(BaseModel):
    """High-level metrics rendered on the SOC overview cards."""

    generated_at: datetime
    window_hours: int
    events_total: int
    events_window: int
    auth_failures_window: int
    unique_source_ips_window: int
    high_risk_events_window: int
    severity_counts: list[SeverityCount] = Field(default_factory=list)
    source_type_counts: list[SourceTypeCount] = Field(default_factory=list)


class DashboardTimeline(BaseModel):
    window_hours: int
    points: list[TimelinePoint] = Field(default_factory=list)


class DashboardTechniques(BaseModel):
    techniques: list[TechniqueCount] = Field(default_factory=list)
