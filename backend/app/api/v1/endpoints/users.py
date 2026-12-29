"""Administrative user management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import require_permission
from app.core.audit import write_audit
from app.core.auth import hash_password
from app.core.database import get_db
from app.core.permissions import ROLE_PERMISSIONS
from app.models.auth import Role, User
from app.schemas.auth import UserCreate, UserPasswordUpdate, UserRead, UserUpdate

router = APIRouter()


def _role_by_name(db: Session, name: str) -> Role:
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown role: {name}")
    return role


def _to_read(user: User) -> UserRead:
    data = UserRead.model_validate(user).model_dump()
    data["role_name"] = user.role.name
    return UserRead(**data)


@router.get("", response_model=list[UserRead], summary="List users")
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("users:read")),
) -> list[UserRead]:
    users = db.scalars(select(User).order_by(User.id)).all()
    return [_to_read(user) for user in users]


@router.post(
    "", response_model=UserRead, status_code=status.HTTP_201_CREATED, summary="Create user"
)
def create_user(
    body: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("users:write")),
) -> UserRead:
    duplicate = db.scalars(
        select(User).where((User.username == body.username) | (User.email == str(body.email)))
    ).first()
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered.",
        )

    user = User(
        username=body.username,
        email=str(body.email),
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role=_role_by_name(db, body.role),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    write_audit(
        db,
        action="user.created",
        user_id=_.id,
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )
    return _to_read(user)


@router.get("/{user_id}", response_model=UserRead, summary="Get a user")
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("users:read")),
) -> UserRead:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return _to_read(user)


@router.patch("/{user_id}", response_model=UserRead, summary="Update a user")
def update_user(
    user_id: int,
    body: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("users:write")),
) -> UserRead:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if body.full_name is not None:
        user.full_name = body.full_name
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.is_locked is not None:
        user.is_locked = body.is_locked
        if not body.is_locked:
            user.failed_login_count = 0
    if body.role is not None:
        user.role = _role_by_name(db, body.role)
    db.commit()
    db.refresh(user)

    write_audit(
        db,
        action="user.updated",
        user_id=actor.id,
        resource_type="user",
        resource_id=str(user.id),
        details={k: v for k, v in body.model_dump(exclude_none=True).items()},
        ip_address=request.client.host if request.client else None,
    )
    return _to_read(user)


@router.post("/{user_id}/password", response_model=UserRead, summary="Reset a user's password")
def reset_user_password(
    user_id: int,
    body: UserPasswordUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("users:write")),
) -> UserRead:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(body.password)
    user.failed_login_count = 0
    user.is_locked = False
    db.commit()
    db.refresh(user)

    write_audit(
        db,
        action="user.password_reset",
        user_id=actor.id,
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )
    return _to_read(user)


@router.get("/roles/permissions", response_model=dict, summary="List roles and their permissions")
def list_role_permissions(
    _: User = Depends(require_permission("users:read")),
) -> dict:
    """Return the role->permissions static mapping used for authorization."""
    return ROLE_PERMISSIONS
