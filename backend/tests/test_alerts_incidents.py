"""Tests for alert escalation, alert triage, and incidents (Phase 6)."""

from fastapi.testclient import TestClient

DEMO_PASSWORD = "TestPass123!"


def auth_headers(client: TestClient, username: str = "engineer") -> dict:
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def set_rule_enabled(client: TestClient, rule_id: str, enabled: bool) -> None:
    headers = auth_headers(client, "engineer")
    response = client.patch(f"/api/v1/rules/{rule_id}", json={"enabled": enabled}, headers=headers)
    assert response.status_code == 200


def ingest_bruteforce(client: TestClient, source_ip: str = "203.0.113.50", count: int = 7) -> None:
    set_rule_enabled(client, "R0001", True)
    headers = auth_headers(client, "engineer")
    batch = [
        {
            "family": "auth",
            "event_id": f"ab-{source_ip}-{i}",
            "username": "svc_oracle",
            "success": False,
            "failure_reason": "invalid_password",
            "source_ip": source_ip,
        }
        for i in range(count)
    ]
    response = client.post("/api/v1/events", json=batch, headers=headers)
    assert response.status_code == 201


def test_alert_escalated_on_rule_match(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.1")
    headers = auth_headers(client)
    alerts = client.get("/api/v1/alerts", headers=headers).json()
    assert alerts["total"] >= 1
    alert = next(a for a in alerts["items"] if a["affected_asset"] == "203.0.113.1")
    assert alert["title"] == "Authentication Brute Force"
    assert alert["severity"] == "high"
    assert alert["source"] == "detection_engine"
    assert alert["status"] == "new"
    assert alert["rule_code"] == "R0001"
    assert alert["risk_score"] >= 75
    assert alert["confidence"] == 0.7
    assert len(alert["event_ids"]) == 1


def test_alert_is_not_duplicated_on_extended_match(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.2")
    headers = auth_headers(client)
    first = client.get("/api/v1/alerts", headers=headers).json()
    first_for_host = [a for a in first["items"] if a["affected_asset"] == "203.0.113.2"]
    assert len(first_for_host) == 1

    ingest_bruteforce(client, "203.0.113.2", count=2)
    second = client.get("/api/v1/alerts", headers=headers).json()
    second_for_host = [a for a in second["items"] if a["affected_asset"] == "203.0.113.2"]
    assert len(second_for_host) == 1


def test_alert_filters_and_permissions(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.3")
    viewer = auth_headers(client, "viewer")
    denied = client.patch("/api/v1/alerts/A-UNKNOWN", json={"status": "resolved"}, headers=viewer)
    assert denied.status_code in (403, 404)

    headers = auth_headers(client)
    by_status = client.get("/api/v1/alerts?status=new", headers=headers).json()
    assert by_status["items"]
    by_sev = client.get("/api/v1/alerts?severity=critical", headers=headers).json()
    assert by_sev["total"] == 0
    page = client.get("/api/v1/alerts?page_size=1&page=1", headers=headers).json()
    assert page["page"] == 1 and len(page["items"]) == 1 and page["pages"] >= 1


def test_alert_status_workflow(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.4")
    headers = auth_headers(client)
    alert_id = client.get("/api/v1/alerts", headers=headers).json()["items"][0]["alert_id"]

    acknowledged = client.patch(
        f"/api/v1/alerts/{alert_id}", json={"status": "acknowledged"}, headers=headers
    ).json()
    assert acknowledged["status"] == "acknowledged"
    assert acknowledged["resolved_at"] is None

    resolved = client.patch(
        f"/api/v1/alerts/{alert_id}", json={"status": "resolved"}, headers=headers
    ).json()
    assert resolved["status"] == "resolved"
    assert resolved["resolved_at"] is not None

    reopened = client.patch(
        f"/api/v1/alerts/{alert_id}", json={"status": "investigating"}, headers=headers
    ).json()
    assert reopened["status"] == "investigating"
    assert reopened["resolved_at"] is None

    bad_status = client.patch(
        f"/api/v1/alerts/{alert_id}", json={"status": "banana"}, headers=headers
    )
    assert bad_status.status_code == 422


def test_alert_404(client: TestClient) -> None:
    headers = auth_headers(client)
    assert client.get("/api/v1/alerts/A-NOPE", headers=headers).status_code == 404


def test_alert_notes_roundtrip(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.5")
    headers = auth_headers(client)
    alert_id = client.get("/api/v1/alerts", headers=headers).json()["items"][0]["alert_id"]

    created = client.post(
        f"/api/v1/alerts/{alert_id}/notes",
        json={"note": "Confirmed pattern, escalating"},
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["author_name"] == "engineer"

    notes = client.get(f"/api/v1/alerts/{alert_id}/notes", headers=headers).json()
    assert len(notes) == 1
    assert notes[0]["note"] == "Confirmed pattern, escalating"

    listed = client.get("/api/v1/alerts", headers=headers).json()
    alert = next(a for a in listed["items"] if a["alert_id"] == alert_id)
    assert alert["note_count"] == 1


def test_unassigned_alert_assignee(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.6")
    headers = auth_headers(client, "admin")
    users = client.get("/api/v1/users", headers=headers).json()
    admin = next(u for u in users if u["username"] == "admin")

    alert_id = client.get("/api/v1/alerts", headers=headers).json()["items"][0]["alert_id"]
    assigned = client.patch(
        f"/api/v1/alerts/{alert_id}", json={"assignee_id": admin["id"]}, headers=headers
    ).json()
    assert assigned["assignee_id"] == admin["id"]
    assert assigned["assignee_name"] == "admin"


def test_incident_create_from_alert(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.10")
    headers = auth_headers(client)
    alert = client.get("/api/v1/alerts", headers=headers).json()["items"][0]

    created = client.post(
        "/api/v1/incidents",
        json={
            "title": "Credential stuffing campaign",
            "category": "intrusion",
            "severity": "high",
            "related_alert_ids": [alert["id"]],
            "affected_assets": ["203.0.113.10"],
        },
        headers=headers,
    )
    assert created.status_code == 201
    incident = created.json()
    assert incident["incident_id"].startswith("INC-")
    assert incident["status"] == "open"
    assert incident["related_alert_ids"] == [alert["id"]]
    assert incident["alert_count"] == 1
    assert incident["mitre_techniques"] == ["T1110"]

    linked = client.get(f"/api/v1/alerts/{alert['alert_id']}", headers=headers).json()
    assert linked["status"] == "resolved"
    assert linked["resolved_at"] is not None


def test_incident_requires_write_permission(client: TestClient) -> None:
    viewer = auth_headers(client, "viewer")
    denied = client.post("/api/v1/incidents", json={"title": "x"}, headers=viewer)
    assert denied.status_code == 403


def test_incident_filters_and_404(client: TestClient) -> None:
    headers = auth_headers(client)
    listed = client.get("/api/v1/incidents", headers=headers).json()
    assert "items" in listed and "total" in listed
    assert client.get("/api/v1/incidents/INC-NOPE", headers=headers).status_code == 404


def test_incident_status_and_resolution(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.11")
    headers = auth_headers(client)
    alert = client.get("/api/v1/alerts", headers=headers).json()["items"][0]
    incident_id = client.post(
        "/api/v1/incidents",
        json={"title": "Triage incident", "related_alert_ids": [alert["id"]]},
        headers=headers,
    ).json()["incident_id"]

    investigated = client.patch(
        f"/api/v1/incidents/{incident_id}", json={"status": "investigating"}, headers=headers
    ).json()
    assert investigated["status"] == "investigating"
    assert investigated["resolved_at"] is None

    closed = client.patch(
        f"/api/v1/incidents/{incident_id}",
        json={"status": "closed", "resolution": "Contained; creds rotated"},
        headers=headers,
    ).json()
    assert closed["status"] == "closed"
    assert closed["resolved_at"] is not None
    assert closed["resolution"] == "Contained; creds rotated"

    reopened = client.patch(
        f"/api/v1/incidents/{incident_id}", json={"status": "open"}, headers=headers
    ).json()
    assert reopened["resolved_at"] is None


def test_incident_attach_alert_and_notes(client: TestClient) -> None:
    ingest_bruteforce(client, "203.0.113.12")
    headers = auth_headers(client)
    alert1 = client.get("/api/v1/alerts", headers=headers).json()["items"][0]

    ingest_bruteforce(client, "203.0.113.13")
    alert2 = client.get("/api/v1/alerts", headers=headers).json()["items"][0]

    incident_id = client.post(
        "/api/v1/incidents", json={"title": "Multi-host incident"}, headers=headers
    ).json()["incident_id"]

    attached = client.post(
        f"/api/v1/incidents/{incident_id}/alerts?alert_id={alert2['alert_id']}", headers=headers
    ).json()
    assert alert2["id"] in attached["related_alert_ids"]
    assert (
        alert1["event_ids"][0] in attached["related_event_ids"]
        or len(attached["related_event_ids"]) >= 1
    )

    noted = client.post(
        f"/api/v1/incidents/{incident_id}/notes",
        json={"note": "Both hosts share a credential"},
        headers=headers,
    ).json()
    assert len(noted["notes"]) == 1
    assert noted["notes"][0]["author"] == "engineer"
