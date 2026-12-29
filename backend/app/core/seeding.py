"""Idempotent initial-data seeding.

Called once at application startup. Creates the role/permission matrix and the
four demo accounts. Demo passwords are random by default and printed to the
console exactly once (see `seed_demo_password` in settings for tests).
"""

import logging
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import hash_password
from app.core.config import get_settings
from app.core.permissions import (
    DEMO_ACCOUNTS,
    PERMISSION_DESCRIPTIONS,
    ROLE_DESCRIPTIONS,
    ROLE_PERMISSIONS,
)
from app.models.auth import Permission, Role, User
from app.services.detection import sync_builtin_rules

logger = logging.getLogger("cybernexus.seeding")


def seed_initial_data(db: Session) -> None:
    """Create roles, permissions, demo users, and detection rules."""
    settings = get_settings()

    permissions: dict[str, Permission] = {}
    for name, description in PERMISSION_DESCRIPTIONS.items():
        permission = db.scalar(select(Permission).where(Permission.name == name))
        if permission is None:
            permission = Permission(name=name, description=description)
            db.add(permission)
        permissions[name] = permission

    for role_name, description in ROLE_DESCRIPTIONS.items():
        role = db.scalar(select(Role).where(Role.name == role_name))
        if role is None:
            role = Role(name=role_name, description=description)
            db.add(role)
        role.permissions = [permissions[name] for name in ROLE_PERMISSIONS.get(role_name, set())]

    db.commit()

    try:
        sync_builtin_rules(db)
    except Exception:  # noqa: BLE001 - rule sync must not block startup
        logger.exception("builtin_rules_sync_failed")

    for account in DEMO_ACCOUNTS:
        user = db.scalar(select(User).where(User.email == account.email))
        if user is not None:
            continue

        password = settings.seed_demo_password or secrets.token_urlsafe(16)
        user = User(
            username=account.username,
            email=account.email,
            full_name=account.full_name,
            password_hash=hash_password(password),
            role=db.scalar(select(Role).where(Role.name == account.role)),
        )
        db.add(user)
        db.commit()
        logger.warning(
            "seeded_demo_account username=%s password=%s (print me first-run only)",
            account.username,
            password,
        )
