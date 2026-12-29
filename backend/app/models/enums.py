"""Domain enums for CYBERNEXUS.

Per the schema design, enums are *validated at the API boundary* (Pydantic)
and stored as text in the database so the schema stays portable across
PostgreSQL and SQLite.
"""

from enum import StrEnum


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class EventSourceType(StrEnum):
    WINDOWS = "windows"
    LINUX = "linux"
    AUTH = "auth"
    WEB = "web"
    API = "api"
    NETWORK = "network"
    SURICATA = "suricata"
    SYSMON = "sysmon"
    CLOUD = "cloud"
    CONTAINER = "container"
    OTHER = "other"


class AlertStatus(StrEnum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    FALSE_POSITIVE = "false_positive"


class IncidentStatus(StrEnum):
    OPEN = "open"
    TRIAGE = "triage"
    INVESTIGATING = "investigating"
    CONTAINED = "contained"
    ERADICATION = "eradication"
    RECOVERY = "recovery"
    RESOLVED = "resolved"
    CLOSED = "closed"


class AgentStatus(StrEnum):
    ONLINE = "online"
    OFFLINE = "offline"
    UNKNOWN = "unknown"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ResponseActionType(StrEnum):
    SIMULATE_ENDPOINT_ISOLATE = "simulate_endpoint_isolate"
    SIMULATE_IP_BLOCK = "simulate_ip_block"
    SIMULATE_ACCOUNT_DISABLE = "simulate_account_disable"
    NOTIFY = "notify"
    ENRICH = "enrich"
    ADD_IOC = "add_ioc"
    PRESERVE_TELEMETRY = "preserve_telemetry"
    OTHER = "other"


class ResponseActionStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
