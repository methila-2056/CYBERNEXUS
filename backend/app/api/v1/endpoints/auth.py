"""Authentication endpoints: login, token refresh, and current user."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.audit import write_audit
from app.core.auth import create_access_token, verify_password
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import RateLimitExceeded, login_limiter
from app.models.auth import User
from app.schemas.auth import LoginRequest, MeResponse, TokenResponse, UserRead

router = APIRouter()


def _client_identity(request: Request) -> str:
    """Best-effort client identity for rate limiting and audit."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _client_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.post("/login", response_model=TokenResponse, summary="Authenticate and obtain a token")
def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Validate credentials and return a short-lived JWT.

    Failed attempts are counted per account; a lockout triggers after N
    failures. An in-memory limiter slows brute-force attempts per identity+IP.
    """
    settings = get_settings()
    identity = _client_identity(request)
    client_key = f"{body.identifier}|{identity}"

    try:
        login_limiter.check(
            "login",
            client_key,
            settings.login_rate_limit,
            settings.login_rate_window_seconds,
        )
    except RateLimitExceeded as exc:
        write_audit(
            db,
            action="login.rate_limited",
            details={"identifier": body.identifier},
            ip_address=identity,
            user_agent=_client_agent(request),
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)
        ) from None

    user = db.scalar(
        select(User).where(or_(User.username == body.identifier, User.email == body.identifier))
    )

    valid = user is not None and verify_password(body.password, user.password_hash)

    if user is None:
        write_audit(
            db,
            action="login.failed",
            details={"identifier": body.identifier},
            ip_address=identity,
            user_agent=_client_agent(request),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )

    if not valid:
        user.failed_login_count += 1
        if user.failed_login_count >= settings.max_failed_logins:
            user.is_locked = True
        db.commit()
        write_audit(
            db,
            action=("login.locked" if user.is_locked else "login.failed"),
            user_id=user.id,
            details={"identifier": body.identifier, "failed_attempts": user.failed_login_count},
            ip_address=identity,
            user_agent=_client_agent(request),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )

    if not user.is_active:
        write_audit(
            db,
            action="login.deactivated",
            user_id=user.id,
            ip_address=identity,
            user_agent=_client_agent(request),
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    if user.is_locked:
        write_audit(
            db,
            action="login.locked",
            user_id=user.id,
            ip_address=identity,
            user_agent=_client_agent(request),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is locked. Contact an administrator.",
        )

    user.failed_login_count = 0
    user.last_login_at = datetime.now(UTC)
    db.commit()

    write_audit(
        db,
        action="login.success",
        user_id=user.id,
        ip_address=identity,
        user_agent=_client_agent(request),
    )

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.username),
        expires_in_minutes=settings.jwt_expire_minutes,
    )


@router.post("/refresh", response_model=TokenResponse, summary="Refresh an access token")
def refresh(
    current_user: User = Depends(get_current_user),
) -> TokenResponse:
    """Issue a fresh token to an already-authenticated user."""
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(str(current_user.id), current_user.username),
        expires_in_minutes=settings.jwt_expire_minutes,
    )


@router.get("/me", response_model=MeResponse, summary="Return the current user and permissions")
def me(current_user: User = Depends(get_current_user)) -> MeResponse:
    """Profile for the authenticated caller, including granted permissions."""
    data = UserRead.model_validate(current_user).model_dump()
    data["role_name"] = current_user.role.name
    data["permissions"] = sorted(current_user.permissions)
    return MeResponse(**data)
