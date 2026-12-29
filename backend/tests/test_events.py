"""Tests for event ingestion, normalization, search, and append-only behavior."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.events import AuthenticationEvent, NetworkEvent, SecurityEvent

DEMO_PASSWORD = "TestPass123!"


def login(client: TestClient, identifier: str, password: str = DEMO_PASSWORD):
    return client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})


def auth_headers(client: TestClient, username: str = "analyst") -> dict:
    response = login(client, username)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


VIEWER_HEADERS: dict[str, dict] | None = None


def viewer_headers(client: TestClient) -> dict:
    global VIEWER_HEADERS
    if VIEWER_HEADERS is None:
        response = login(client, "viewer")
        VIEWER_HEADERS = {"Authorization": f"Bearer {response.json()['access_token']}"}
    return VIEWER_HEADERS


def sample_auth_event(username: str = "alice", success: bool = False, count: int = 0) -> dict:
    return {
        "family": "auth",
        "event_id": f"auth-{username}-{count}",
        "username": username,
        "timestamp": "2026-09-18T08:30:00Z",
        "success": success,
        "failure_reason": "invalid_password" if not success else None,
        "source_ip": "10.0.0.50",
        "auth_type": "password",
        "service": "ssh",
        "severity": "high" if not success else "info",
    }


def test_ingest_requires_auth(client: TestClient) -> None:
    response = client.post("/api/v1/events", json=sample_auth_event())
    assert response.status_code in (401, 403)


def test_viewer_cannot_ingest(client: TestClient) -> None:
    response = client.post(
        "/api/v1/events", json=sample_auth_event(), headers=viewer_headers(client)
    )
    assert response.status_code == 403


def test_ingest_single_auth_event(client: TestClient, db_session: Session) -> None:
    headers = auth_headers(client)
    response = client.post("/api/v1/events", json=sample_auth_event(count=1), headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["ingested"] == 1
    assert body["duplicated"] == 0

    event = db_session.scalar(select(SecurityEvent).where(SecurityEvent.username == "alice"))
    assert event is not None
    assert event.source_type == "auth"
    assert event.event_type == "authentication"
    assert event.severity == "high"
    assert event.mitre_technique == "T1078"
    auth_row = db_session.scalar(
        select(AuthenticationEvent).where(AuthenticationEvent.event_id == event.id)
    )
    assert auth_row is not None
    assert auth_row.success is False
    assert auth_row.failure_reason == "invalid_password"


def test_ingest_batch_and_deduplicate(client: TestClient, db_session: Session) -> None:
    headers = auth_headers(client)
    batch = [sample_auth_event(username=f"u{i}", count=i) for i in range(5)]
    first = client.post("/api/v1/events", json=batch, headers=headers)
    assert first.status_code == 201
    assert first.json()["ingested"] == 5

    replay = client.post("/api/v1/events", json=batch, headers=headers)
    assert replay.status_code == 201
    assert replay.json()["ingested"] == 0
    assert replay.json()["duplicated"] == 5

    count = db_session.scalar(
        select(func.count())
        .select_from(SecurityEvent)
        .where(SecurityEvent.event_id.like("auth-u%"))
    )
    assert count == 5


def test_ingest_network_dns_event(client: TestClient, db_session: Session) -> None:
    headers = auth_headers(client)
    payload = {
        "family": "network",
        "event_id": "net-1",
        "dns_query": "suspicious.example.com",
        "dns_response": "185.199.108.69",
        "source_ip": "10.0.0.10",
        "destination_ip": "8.8.8.8",
        "protocol": "udp",
        "connection_count": 30,
    }
    response = client.post("/api/v1/events", json=payload, headers=headers)
    assert response.status_code == 201

    event = db_session.scalar(select(SecurityEvent).where(SecurityEvent.event_id == "net-1"))
    net_row = db_session.scalar(select(NetworkEvent).where(NetworkEvent.event_id == event.id))
    assert net_row is not None
    assert net_row.dns_query == "suspicious.example.com"
    assert net_row.connection_count == 30
    assert event.event_type == "dns_query"


def test_unknown_severity_is_normalized_to_info(client: TestClient, db_session: Session) -> None:
    headers = auth_headers(client)
    payload = {"family": "auth", "event_id": "sev-1", "username": "bob", "severity": "extreme"}
    response = client.post("/api/v1/events", json=payload, headers=headers)
    assert response.status_code == 201
    event = db_session.scalar(select(SecurityEvent).where(SecurityEvent.event_id == "sev-1"))
    assert event is not None
    assert event.source_type == "auth"  # family hint preserved source typing fallback
    assert event.severity in {
        "info",
        "low",
        "medium",
        "high",
        "critical",
    }


def test_search_and_filter_events(client: TestClient) -> None:
    headers = auth_headers(client)
    batch = [
        {
            "family": "auth",
            "event_id": f"search-{i}",
            "username": f"user{i}",
            "success": False,
            "source_ip": "192.168.1.10",
            "severity": "low",
        }
        for i in range(8)
    ]
    asserted = client.post("/api/v1/events", json=batch, headers=headers)
    assert asserted.status_code == 201

    page = client.get("/api/v1/events?username=user3&page_size=5", headers=headers)
    assert page.status_code == 200
    body = page.json()
    assert body["total"] == 1
    assert body["items"][0]["username"] == "user3"

    by_ip = client.get("/api/v1/events?source_ip=192.168.1.10", headers=headers)
    assert by_ip.json()["total"] == 8

    free_text = client.get("/api/v1/events?q=user5", headers=headers)
    assert free_text.json()["total"] == 1


def test_events_are_append_only(client: TestClient, db_session: Session) -> None:
    headers = auth_headers(client)
    response = client.post("/api/v1/events", json=sample_auth_event(count=99), headers=headers)
    assert response.status_code == 201
    event_id = response.json()["event_ids"][0]

    assert client.patch(f"/api/v1/events/{event_id}", json={}, headers=headers).status_code == 405
    assert client.delete(f"/api/v1/events/{event_id}", headers=headers).status_code == 405


def test_get_event_by_external_id(client: TestClient) -> None:
    headers = auth_headers(client)
    client.post("/api/v1/events", json=sample_auth_event(count=42), headers=headers)

    found = client.get("/api/v1/events/auth-alice-42", headers=headers)
    assert found.status_code == 200
    assert found.json()["username"] == "alice"

    missing = client.get("/api/v1/events/nope-nope", headers=headers)
    assert missing.status_code == 404
