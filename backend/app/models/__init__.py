"""ORM models for the CYBERNEXUS platform.

Importing this module registers every table on `Base.metadata` so Alembic
autogenerate and `Base.metadata.create_all` see the full schema.
"""

from app.models import auth as auth  # noqa: F401
from app.models import enums as enums  # noqa: F401
from app.models.alerts import Alert, AlertNote, Incident  # noqa: F401
from app.models.auth import (  # noqa: F401
    AuditLog,
    Permission,
    Role,
    User,
    role_permissions,
)
from app.models.detection import DetectionRule, RuleMatch  # noqa: F401
from app.models.endpoints import Endpoint  # noqa: F401
from app.models.events import AuthenticationEvent, NetworkEvent, SecurityEvent  # noqa: F401

__all__ = [
    "auth",
    "enums",
    "AuditLog",
    "Permission",
    "Role",
    "User",
    "role_permissions",
    "AuthenticationEvent",
    "NetworkEvent",
    "SecurityEvent",
    "DetectionRule",
    "RuleMatch",
    "Alert",
    "AlertNote",
    "Incident",
    "Endpoint",
]
