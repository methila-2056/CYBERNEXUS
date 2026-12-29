"""Shared FastAPI dependencies.

`get_current_user` authenticates the Bearer token and loads the live user;
`require_permission` wraps it for role-based authorization. All authorization
is enforced here in the backend, never only in the UI.
"""

import logging

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import decode_access_token
from app.core.database import get_db
from app.models.auth import User

logger = logging.getLogger("cybernexus.auth")

_bearer = HTTPBearer(auto_error=False)

INVALID_TOKEN_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated user from the Authorization header."""
    if credentials is None or not credentials.credentials:
        raise INVALID_TOKEN_ERROR

    try:
        claims = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except jwt.PyJWTError:
        logger.warning("invalid_token_presented")
        raise INVALID_TOKEN_ERROR from None

    if claims.get("type") != "access":
        raise INVALID_TOKEN_ERROR

    user = db.scalar(select(User).where(User.id == int(claims["sub"])))
    if user is None or not user.is_active:
        raise INVALID_TOKEN_ERROR
    if user.is_locked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is locked. Contact an administrator.",
        )
    return user


def require_permission(permission: str):
    """Return a dependency that requires a specific permission."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if permission not in user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires permission: {permission}.",
            )
        return user

    return checker
