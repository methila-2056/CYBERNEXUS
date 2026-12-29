"""Pydantic schemas for the detection layer."""

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class RuleCondition(BaseModel):
    field: str
    operator: str = Field(default="eq", pattern="^(eq|neq|like|in|gt|gte|lt|lte)$")
    value: str | int | float | bool | None | list = None


class RuleLogic(BaseModel):
    conditions: list[RuleCondition] = Field(default_factory=list)
    group_by: str = "source_ip"
    threshold: int = Field(default=1, ge=1)
    time_window_seconds: int = Field(default=300, ge=1)
    aggregate: str = Field(default="count", pattern="^(count|count_distinct)$")
    distinct_field: str | None = None


class RuleRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    rule_id: str
    name: str
    description: str | None
    category: str | None
    severity: str
    logic: RuleLogic
    doc: dict | None
    version: int
    author: str | None
    source: str | None
    builtin: bool
    enabled: bool
    mitre_tactic: str | None
    mitre_technique: str | None
    mitre_technique_name: str | None
    updated_at: datetime


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    category: str | None = Field(default=None, max_length=64)
    severity: str = Field(default="medium", pattern="^(critical|high|medium|low|info)$")
    logic: RuleLogic
    version: int = 1
    author: str | None = None
    mitre_tactic: str | None = Field(default=None, max_length=16)
    mitre_technique: str | None = Field(default=None, max_length=16)
    mitre_technique_name: str | None = Field(default=None, max_length=255)


class RulePatch(BaseModel):
    enabled: bool | None = None
    severity: str | None = Field(default=None, pattern="^(critical|high|medium|low|info)$")
    description: str | None = None

    @model_validator(mode="after")
    def _require_field(self) -> "RulePatch":
        if all(value is None for value in (self.enabled, self.severity, self.description)):
            raise ValueError("provide at least one field to update")
        return self


class RuleMatchRead(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    rule_id: int
    rule_name: str | None = None
    rule_code: str | None = None
    security_event_id: int
    match_key: str
    match_value: str | None
    count: int
    window_seconds: int
    severity: str
    mitre_technique: str | None
    first_seen: datetime
    last_seen: datetime
    created_at: datetime


class RuleMatchPage(BaseModel):
    items: list[RuleMatchRead]
    total: int
    page: int
    page_size: int
    pages: int
