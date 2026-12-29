"""Permission catalogue and role definitions for seeding.

The permission list is the single source of truth for what the API can
authorize. Roles map humans (analyst, engineer, viewer) to the permissions
their job needs; `admin` simply receives every permission.
"""

from dataclasses import dataclass

ROLE_DESCRIPTIONS = {
    "admin": "Full administrative access to the platform.",
    "soc_analyst": "Monitors events, alerts, and incidents; performs investigations.",
    "security_engineer": "Manages rules, endpoint/network configuration, and ingestion.",
    "viewer": "Read-only access for reporting and demonstrations.",
}

PERMISSION_DESCRIPTIONS = {
    "auth:read": "View your own profile and permissions.",
    "users:read": "List and view users.",
    "users:write": "Create, update, and deactivate users.",
    "roles:write": "Assign roles and manage role permissions.",
    "dashboard:read": "View SOC overview aggregates.",
    "events:read": "Read normalized security events.",
    "events:write": "Ingest security telemetry.",
    "alerts:read": "Read alerts and notes.",
    "alerts:write": "Update alert status, assign, and add notes.",
    "incidents:read": "Read incidents.",
    "incidents:write": "Create and update incidents.",
    "rules:read": "Read detection rules.",
    "rules:write": "Create, update, enable, and disable detection rules.",
    "endpoints:read": "Read endpoint inventory and telemetry.",
    "endpoints:write": "Update endpoint risk level and status.",
    "network:read": "Read network flows, overviews, and anomalies.",
    "audit:read": "Read the administrative audit log.",
    "settings:read": "Read platform settings.",
    "settings:write": "Modify platform settings.",
}

# role -> permission names
ROLE_PERMISSIONS = {
    "admin": set(PERMISSION_DESCRIPTIONS.keys()),
    "soc_analyst": {
        "auth:read",
        "dashboard:read",
        "events:read",
        "events:write",
        "alerts:read",
        "alerts:write",
        "incidents:read",
        "incidents:write",
        "rules:read",
        "audit:read",
        "endpoints:read",
        "network:read",
    },
    "security_engineer": {
        "auth:read",
        "dashboard:read",
        "events:read",
        "events:write",
        "alerts:read",
        "alerts:write",
        "incidents:read",
        "incidents:write",
        "rules:read",
        "rules:write",
        "endpoints:read",
        "endpoints:write",
        "network:read",
    },
    "viewer": {
        "auth:read",
        "dashboard:read",
        "events:read",
        "alerts:read",
        "incidents:read",
        "network:read",
    },
}


@dataclass(frozen=True)
class DemoAccount:
    """Definition of a seeded demo user."""

    username: str
    email: str
    role: str
    full_name: str


DEMO_ACCOUNTS = (
    DemoAccount("admin", "admin@cybernexus.dev", "admin", "Administrator"),
    DemoAccount("analyst", "analyst@cybernexus.dev", "soc_analyst", "SOC Analyst"),
    DemoAccount("engineer", "engineer@cybernexus.dev", "security_engineer", "Security Engineer"),
    DemoAccount("viewer", "viewer@cybernexus.dev", "viewer", "Viewer"),
)
