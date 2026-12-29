"""Authentication primitives: password hashing and JWTs.

Passwords use Argon2id via argon2-cffi (memory-hard, the current
recommendation for interactive auth). JWTs are short-lived and carry only a
subject (user id) plus a token type claim, so a stolen token expires fast.

Secrets and expiry always come from settings (.env), never from source.
"""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2id."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Return True when the password matches the stored hash."""
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, ValueError):
        # Corrupted or unrecognized hash => never grant access.
        return False


def create_access_token(user_id: str, username: str) -> str:
    """Issue a short-lived signed JWT for the given user."""
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "username": username,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(claims, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate an access token.

    Raises jwt.JWTError (and subclasses) on invalid/expired tokens so callers
    can map them to HTTP 401 responses uniformly.
    """
    settings = get_settings()
    return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
