"""Pydantic schemas for alerts and incidents."""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class AlertNoteRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    user_id: int | None
    author_name: str | None = None
    note: str
    created_at: datetime


class AlertRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    alert_id: str
    title: str
    description: str | None
    severity: str
    confidence: float
    risk_score: int
    event_ids: list | None
    rule_id: int | None
    rule_code: str | None = None
    rule_name: str | None = None
    source: str | None
    affected_asset: str | None
    status: str
    assignee_id: int | None
    assignee_name: str | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    note_count: int | None = None


class AlertPage(BaseModel):
    items: list[AlertRead]
    total: int
    page: int
    page_size: int
    pages: int


class AlertPatch(BaseModel):
    status: str | None = Field(
        default=None, pattern="^(new|acknowledged|investigating|resolved|false_positive)$"
    )
    severity: str | None = Field(default=None, pattern="^(critical|high|medium|low|info)$")
    assignee_id: int | None = None

    @model_validator(mode="after")
    def _require_field(self) -> "AlertPatch":
        if all(value is None for value in (self.status, self.severity, self.assignee_id)):
            raise ValueError("provide at least one field to update")
        return self


class AlertNoteCreate(BaseModel):
    note: str = Field(min_length=1, max_length=4000)


class IncidentRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    incident_id: str
    title: str
    category: str | None
    severity: str
    status: str
    owner_id: int | None
    owner_name: str | None = None
    resolution: str | None
    affected_assets: list | None
    related_alert_ids: list | None
    related_event_ids: list | None
    iocs: list | None
    mitre_techniques: list | None
    notes: list | None
    response_actions: list | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    alert_count: int | None = None
    event_count: int | None = None


class IncidentPage(BaseModel):
    items: list[IncidentRead]
    total: int
    page: int
    page_size: int
    pages: int


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=64)
    severity: str = Field(default="medium", pattern="^(critical|high|medium|low|info)$")
    status: str = Field(
        default="open",
        pattern="^(open|triage|investigating|contained|eradication|recovery|resolved|closed)$",
    )
    related_alert_ids: list[int] = Field(default_factory=list)
    affected_assets: list[str] = Field(default_factory=list)
    related_event_ids: list[int] = Field(default_factory=list)


class IncidentPatch(BaseModel):
    status: str | None = Field(
        default=None,
        pattern="^(open|triage|investigating|contained|eradication|recovery|resolved|closed)$",
    )
    severity: str | None = Field(default=None, pattern="^(critical|high|medium|low|info)$")
    owner_id: int | None = None
    resolution: str | None = None
    category: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _require_field(self) -> "IncidentPatch":
        if all(
            value is None
            for value in (self.status, self.severity, self.owner_id, self.resolution, self.category)
        ):
            raise ValueError("provide at least one field to update")
        return self


class IncidentNoteWrite(BaseModel):
    note: str = Field(min_length=1, max_length=4000)
