"""Rule definition, loading, and validation.

The detection engine is deliberately declarative and documented: a rule matches
a time-bounded aggregate over normalized events (e.g. >= N failed logins from
one source IP in a window). Conditions map the canonical ``security_events``
columns onto SQL expressions in the backend; this module only defines and
validates rule structure so the engine stays free of ORM dependencies.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import yaml

logger = logging.getLogger("cybernexus.detection")


@dataclass(frozen=True)
class Condition:
    """One predicate over a canonical event field."""

    field: str
    operator: str  # one of: eq, neq, like, in, gt, gte
    value: (
        str | int | float | bool | None | list[str] | list[int]  # type: ignore[arg-type]
    )


@dataclass(frozen=True)
class RuleDefinition:
    """A validated, ready-to-evaluate detection rule."""

    rule_id: str
    name: str
    description: str
    category: str
    severity: str
    version: int
    author: str
    mitre_tactic: str | None
    mitre_technique: str | None
    mitre_technique_name: str | None
    time_window_seconds: int
    threshold: int
    group_by: str
    aggregate: str = "count"
    distinct_field: str | None = None
    conditions: list[Condition] = field(default_factory=list)
    doc: dict = field(default_factory=dict)

    def canonical(self) -> dict:
        """Serialize to the JSON shape stored in ``detection_rules.logic``."""
        return {
            "conditions": [
                {"field": c.field, "operator": c.operator, "value": c.value}
                for c in self.conditions
            ],
            "group_by": self.group_by,
            "threshold": self.threshold,
            "time_window_seconds": self.time_window_seconds,
            "aggregate": self.aggregate,
            "distinct_field": self.distinct_field,
        }


ALLOWED_FIELDS = {
    "source_type",
    "source_name",
    "hostname",
    "username",
    "source_ip",
    "destination_ip",
    "destination_port",
    "protocol",
    "event_type",
    "category",
    "severity",
    "success",
    "auth_type",
    "failure_reason",
    "user_agent",
    "domain",
    "service",
    "file_hash",
    "process_name",
    "url",
    "dns_query",
    "status",
    "connection_count",
}

ALLOWED_OPERATORS = {"eq", "neq", "like", "in", "gt", "gte"}

ALLOWED_GROUP_BY = {
    "source_ip",
    "destination_ip",
    "username",
    "hostname",
    "domain",
    "file_hash",
    "source_name",
}


class RuleValidationError(ValueError):
    """Raised when a rule YAML document is structurally invalid."""


def _coerce_value(value: object, variant: str) -> object:
    if isinstance(value, list):
        return value
    if variant == "str":
        return str(value)
    if variant == "int":
        return int(value)
    if variant == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"true", "1", "yes", "on"}:
                return True
            if lowered in {"false", "0", "no", "off"}:
                return False
        raise RuleValidationError(f"not a boolean: {value!r}")
    return value


def parse_rule(document: dict, *, source: str = "") -> RuleDefinition:
    """Validate one YAML rule document into a RuleDefinition."""
    rule_id = str(document.get("rule_id", "")).strip()
    if not rule_id:
        raise RuleValidationError("missing rule_id")

    name = str(document.get("name", "")).strip()
    if not name:
        raise RuleValidationError(f"{rule_id}: missing name")

    severity = str(document.get("severity", "medium")).strip().lower()
    if severity not in {"critical", "high", "medium", "low", "info"}:
        raise RuleValidationError(f"{rule_id}: invalid severity {severity!r}")

    mitre = document.get("mitre") or {}
    if not isinstance(mitre, dict):
        raise RuleValidationError(f"{rule_id}: mitre must be a mapping")

    try:
        time_window_seconds = int(document.get("time_window_seconds", 300))
        threshold = int(document.get("threshold", 1))
    except (TypeError, ValueError) as exc:
        raise RuleValidationError(f"{rule_id}: invalid numeric field") from exc

    if time_window_seconds <= 0:
        raise RuleValidationError(f"{rule_id}: time_window_seconds must be > 0")
    if threshold <= 0:
        raise RuleValidationError(f"{rule_id}: threshold must be > 0")

    group_by = str(document.get("group_by", "source_ip")).strip()
    if group_by not in ALLOWED_GROUP_BY:
        raise RuleValidationError(
            f"{rule_id}: group_by {group_by!r} is not supported (allowed: {sorted(ALLOWED_GROUP_BY)})"
        )

    aggregate = str(document.get("aggregate", "count")).strip().lower()
    if aggregate not in {"count", "count_distinct"}:
        raise RuleValidationError(f"{rule_id}: unsupported aggregate {aggregate!r}")
    distinct_field = document.get("distinct_field")
    if aggregate == "count_distinct":
        if distinct_field is None:
            raise RuleValidationError(f"{rule_id}: aggregate=count_distinct requires distinct_field")
        distinct_field = str(distinct_field).strip()
        if distinct_field not in ALLOWED_FIELDS:
            raise RuleValidationError(f"{rule_id}: distinct_field {distinct_field!r} not supported")

    raw_conditions = document.get("conditions") or []
    if not isinstance(raw_conditions, list):
        raise RuleValidationError(f"{rule_id}: conditions must be a list")

    conditions: list[Condition] = []
    for raw in raw_conditions:
        if not isinstance(raw, dict):
            raise RuleValidationError(f"{rule_id}: each condition must be a mapping")
        field = str(raw.get("field", "")).strip()
        operator = str(raw.get("operator", "eq")).strip().lower()
        if field not in ALLOWED_FIELDS:
            raise RuleValidationError(
                f"{rule_id}: field {field!r} is not a canonical event field"
            )
        if operator not in ALLOWED_OPERATORS:
            raise RuleValidationError(f"{rule_id}: unsupported operator {operator!r}")

        variant = "bool" if field == "success" else "int" if field in {
            "destination_port", "connection_count"
        } else "str"
        try:
            value = _coerce_value(raw.get("value"), variant)
        except RuleValidationError as exc:
            raise RuleValidationError(f"{rule_id}: condition {field!r}: {exc}") from exc
        conditions.append(Condition(field=field, operator=operator, value=value))

    known_keys = {
        "rule_id",
        "name",
        "description",
        "category",
        "severity",
        "version",
        "author",
        "mitre",
        "time_window_seconds",
        "threshold",
        "group_by",
        "conditions",
    }
    extras = {key: value for key, value in document.items() if key not in known_keys}

    return RuleDefinition(
        rule_id=rule_id,
        name=name,
        description=str(document.get("description", "")).strip(),
        category=str(document.get("category", "generic")).strip(),
        severity=severity,
        version=int(document.get("version", 1)),
        author=str(document.get("author", "cybernexus")),
        mitre_tactic=mitre.get("tactic"),
        mitre_technique=mitre.get("technique"),
        mitre_technique_name=mitre.get("technique_name"),
        time_window_seconds=time_window_seconds,
        threshold=threshold,
        group_by=group_by,
        aggregate=aggregate,
        distinct_field=distinct_field,
        conditions=conditions,
        doc={"source": source, **extras},
    )


def load_rules(directory: Path | str) -> list[RuleDefinition]:
    """Load and validate every ``*.yaml`` rule file in a directory."""
    root = Path(directory)
    rules: list[RuleDefinition] = []
    for path in sorted(root.glob("*.yaml")):
        try:
            document = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise RuleValidationError(f"{path.name}: invalid YAML: {exc}") from exc
        if not isinstance(document, dict):
            raise RuleValidationError(f"{path.name}: rule document must be a mapping")
        try:
            rules.append(parse_rule(document, source=path.stem))
        except RuleValidationError as exc:
            logger.warning("rule_skipped file=%s reason=%s", path.name, exc)
    return rules