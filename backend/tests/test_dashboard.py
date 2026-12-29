"""Tests for the SOC dashboard aggregates."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

DEMO_PASSWORD = "TestPass123!"


def auth_headers(client: TestClient, username: str = "analyst") -> dict:
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def seed_events(client: TestClient, headers: dict) -> None:
    batch = [
        {
            "family": "auth",
            "event_id": "dash-critical-1",
            "username": "root",
            "success": False,
            "severity": "critical",
            "source_ip": "203.0.113.9",
            "mitre_technique": "T1110",
            "mitre_tactic": "TA0006",
        },
        {
            "family": "auth",
            "event_id": "dash-high-1",
            "username": "admin",
            "success": False,
            "severity": "high",
            "source_ip": "203.0.113.9",
            "mitre_technique": "T1110",
            "mitre_tactic": "TA0006",
        },
        {
            "family": "auth",
            "event_id": "dash-info-1",
            "username": "analyst",
            "success": True,
            "severity": "info",
            "source_ip": "10.0.0.1",
        },
    ]
    response = client.post("/api/v1/events", json=batch, headers=headers)
    assert response.status_code == 201


def test_dashboard_requires_auth(client: TestClient) -> None:
    assert client.get("/api/v1/dashboard/summary").status_code in (401, 403)


def test_summary_counts_seeded_events(client: TestClient, db_session: Session) -> None:
    headers = auth_headers(client)
    seed_events(client, headers)

    response = client.get("/api/v1/dashboard/summary", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["events_total"] >= 3
    assert body["events_window"] >= 3
    assert body["unique_source_ips_window"] >= 2
    severities = {item["severity"]: item["count"] for item in body["severity_counts"]}
    assert severities["critical"] >= 1
    assert severities["high"] >= 1
    assert severities["info"] >= 1


def test_timeline_returns_hour_buckets(client: TestClient) -> None:
    headers = auth_headers(client)
    seed_events(client, headers)

    response = client.get("/api/v1/dashboard/timeline?window_hours=6", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["window_hours"] == 6
    assert len(body["points"]) == 7
    assert sum(point["count"] for point in body["points"]) >= 3


def test_top_techniques_ranks_by_frequency(client: TestClient) -> None:
    headers = auth_headers(client)
    seed_events(client, headers)

    response = client.get("/api/v1/dashboard/top-techniques", headers=headers)
    assert response.status_code == 200
    techniques = response.json()["techniques"]
    assert techniques
    counts = [item["count"] for item in techniques]
    assert counts == sorted(counts, reverse=True)
    t1110 = next(item for item in techniques if item["technique"] == "T1110")
    assert t1110["count"] >= 2
    assert t1110["tactic"] == "TA0006"


def test_recent_events_returns_latest(client: TestClient) -> None:
    headers = auth_headers(client)
    response = client.get("/api/v1/dashboard/recent-events?limit=2", headers=headers)
    assert response.status_code == 200
    events = response.json()
    assert len(events) <= 2
