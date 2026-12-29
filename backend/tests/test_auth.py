"""Tests for authentication, JWT, RBAC, account lockout, and audit logging."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import hash_password
from app.models.auth import AuditLog, Role, User

DEMO_PASSWORD = "TestPass123!"


def login(client: TestClient, identifier: str, password: str = DEMO_PASSWORD):
    return client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})


def admin_headers(client: TestClient) -> dict:
    response = login(client, "admin")
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_user(db: Session, username: str, role: str = "soc_analyst") -> User:
    role_obj = db.scalar(select(Role).where(Role.name == role))
    user = User(
        username=username,
        email=f"{username}@example.com",
        full_name=username,
        password_hash=hash_password(username + "Pass!9"),
        role=role_obj,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_login_success_returns_token(client: TestClient) -> None:
    response = login(client, "analyst")
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in_minutes"] > 0


def test_login_accepts_email_identifier(client: TestClient) -> None:
    response = login(client, "analyst@cybernexus.dev")
    assert response.status_code == 200


def test_login_wrong_password_rejected(client: TestClient, db_session: Session) -> None:
    user = create_user(db_session, "wrongpass")
    response = login(client, user.username, "definitely-wrong")
    assert response.status_code == 401
    db_session.refresh(user)
    assert user.failed_login_count == 1


def test_login_unknown_user_rejected(client: TestClient) -> None:
    response = login(client, "no-such-user", "whatever123")
    assert response.status_code == 401


def test_me_requires_token(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_user_and_permissions(client: TestClient) -> None:
    headers = admin_headers(client)
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "admin"
    assert body["role_name"] == "admin"
    assert "users:write" in body["permissions"]


def test_invalid_token_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_refresh_requires_authentication(client: TestClient) -> None:
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_refresh_issues_new_token(client: TestClient) -> None:
    headers = admin_headers(client)
    response = client.post("/api/v1/auth/refresh", headers=headers)
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_rbac_viewer_cannot_list_users(client: TestClient) -> None:
    viewer_headers = admin_headers(client)
    # admin creates a fresh viewer, then we log in as that viewer
    response = client.get("/api/v1/auth/me", headers=viewer_headers)
    assert response.status_code == 200

    response = login(client, "viewer")
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    denied = client.get("/api/v1/users", headers=headers)
    assert denied.status_code == 403


def test_rbac_analyst_cannot_create_users(client: TestClient) -> None:
    response = login(client, "analyst")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    denied = client.post(
        "/api/v1/users",
        json={
            "username": "x",
            "email": "x@example.com",
            "password": "0123456789",
            "role": "viewer",
        },
        headers=headers,
    )
    assert denied.status_code == 403


def test_admin_can_list_users(client: TestClient) -> None:
    headers = admin_headers(client)
    response = client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    usernames = {user["username"] for user in response.json()}
    assert {"admin", "analyst", "engineer", "viewer"} <= usernames


def test_locked_account_is_denied(client: TestClient, db_session: Session) -> None:
    user = create_user(db_session, "lockme")
    for _ in range(5):
        assert login(client, user.username, "wrong-password").status_code == 401

    db_session.refresh(user)
    assert user.is_locked is True

    response = login(client, user.username, user.username + "Pass!9")
    assert response.status_code == 403


def test_successful_login_writes_audit(client: TestClient, db_session: Session) -> None:
    before = db_session.scalar(select(AuditLog).order_by(AuditLog.id.desc()))
    login(client, "analyst")
    entry = db_session.scalar(
        select(AuditLog).order_by(AuditLog.id.desc()).where(AuditLog.action == "login.success")
    )
    assert entry is not None
    assert (before is None) or (entry.id > before.id)


def test_user_create_and_password_reset(client: TestClient, db_session: Session) -> None:
    headers = admin_headers(client)
    created = client.post(
        "/api/v1/users",
        json={
            "username": "freshanalyst",
            "email": "fresh@example.com",
            "password": "FreshPass9!",
            "full_name": "Fresh Analyst",
            "role": "soc_analyst",
        },
        headers=headers,
    )
    assert created.status_code == 201
    user_id = created.json()["id"]

    login_ok = login(client, "freshanalyst", "FreshPass9!")
    assert login_ok.status_code == 200

    reset = client.post(
        f"/api/v1/users/{user_id}/password",
        json={"password": "RenewedPass9!"},
        headers=headers,
    )
    assert reset.status_code == 200

    assert login(client, "freshanalyst", "FreshPass9!").status_code == 401
    assert login(client, "freshanalyst", "RenewedPass9!").status_code == 200


def test_duplicate_user_rejected(client: TestClient) -> None:
    headers = admin_headers(client)
    duplicate = client.post(
        "/api/v1/users",
        json={
            "username": "admin",
            "email": "clone@example.com",
            "password": "ClonePass9!",
            "role": "viewer",
        },
        headers=headers,
    )
    assert duplicate.status_code == 409
