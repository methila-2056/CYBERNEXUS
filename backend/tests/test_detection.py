"""Tests for detection rules, matches, and the ingestion-time correlation hook."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

DEMO_PASSWORD = "TestPass123!"


def auth_headers(client: TestClient, username: str = "analyst") -> dict:
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def set_rule_enabled(client: TestClient, rule_id: str, enabled: bool) -> None:
    headers = auth_headers(client, "engineer")
    response = client.patch(f"/api/v1/rules/{rule_id}", json={"enabled": enabled}, headers=headers)
    assert response.status_code == 200
    assert response.json()["enabled"] is enabled


def test_builtin_rules_are_seeded(client: TestClient) -> None:
    headers = auth_headers(client, "engineer")
    response = client.get("/api/v1/rules", headers=headers)
    assert response.status_code == 200
    rules = response.json()
    assert {rule["rule_id"] for rule in rules} >= {
        "R0001",
        "R0002",
        "R0003",
        "R0004",
        "R0005",
        "R0006",
        "R0007",
        "R0008",
    }
    brute = next(rule for rule in rules if rule["rule_id"] == "R0001")
    assert brute["builtin"] is True
    assert brute["enabled"] is True
    assert brute["logic"]["group_by"] == "source_ip"
    assert brute["logic"]["threshold"] == 5


def test_rules_require_rule_read_permission(client: TestClient) -> None:
    headers = auth_headers(client, "viewer")
    disabled = client.patch("/api/v1/rules/R0001", json={"enabled": False}, headers=headers)
    assert disabled.status_code == 403
    created = client.post(
        "/api/v1/rules",
        json={"name": "x", "severity": "high", "logic": {"conditions": []}},
        headers=headers,
    )
    assert created.status_code == 403


def test_toggle_and_patch_rule(client: TestClient) -> None:
    headers = auth_headers(client, "engineer")
    patched = client.patch("/api/v1/rules/R0001", json={"enabled": False}, headers=headers)
    assert patched.status_code == 200
    assert patched.json()["enabled"] is False

    relisted = client.get("/api/v1/rules/R0001", headers=headers)
    assert relisted.json()["enabled"] is False

    empty = client.patch("/api/v1/rules/R0001", json={}, headers=headers)
    assert empty.status_code == 422


def test_create_custom_rule(client: TestClient) -> None:
    headers = auth_headers(client, "engineer")
    response = client.post(
        "/api/v1/rules",
        json={
            "name": "Web scanner detection",
            "description": "Requests hitting many distinct paths",
            "category": "discovery",
            "severity": "medium",
            "logic": {
                "conditions": [{"field": "event_type", "operator": "eq", "value": "http_request"}],
                "group_by": "source_ip",
                "threshold": 20,
                "time_window_seconds": 120,
                "aggregate": "count_distinct",
                "distinct_field": "url",
            },
            "mitre_technique": "T1190",
        },
        headers=headers,
    )
    assert response.status_code == 201
    rule = response.json()
    assert rule["rule_id"].startswith("C")
    assert rule["builtin"] is False
    assert rule["source"] == "custom"


def test_create_rule_rejects_invalid_logic(client: TestClient) -> None:
    headers = auth_headers(client, "engineer")
    response = client.post(
        "/api/v1/rules",
        json={
            "name": "Bad rule",
            "serverity": "high",
            "logic": {
                "conditions": [{"field": "not_a_field", "operator": "eq", "value": "x"}],
                "group_by": "nope",
                "threshold": 1,
            },
        },
        headers=headers,
    )
    assert response.status_code == 422


def test_rule_unknown_returns_404(client: TestClient) -> None:
    headers = auth_headers(client, "engineer")
    response = client.get("/api/v1/rules/R9999", headers=headers)
    assert response.status_code == 404


def test_brute_force_match_fires_on_ingestion(client: TestClient, db_session: Session) -> None:
    set_rule_enabled(client, "R0001", True)
    headers = auth_headers(client, "engineer")
    batch = [
        {
            "family": "auth",
            "event_id": f"rf-{i}",
            "username": "svc_oracle",
            "success": False,
            "failure_reason": "invalid_password",
            "source_ip": "198.51.100.7",
        }
        for i in range(7)
    ]
    response = client.post("/api/v1/events", json=batch, headers=headers)
    assert response.status_code == 201
    assert response.json()["ingested"] == 7

    matches = client.get("/api/v1/rules/matches?rule_id=R0001", headers=headers)
    assert matches.status_code == 200
    body = matches.json()
    assert body["total"] >= 1
    match = body["items"][0]
    assert match["match_key"] == "198.51.100.7"
    assert match["count"] >= 5
    assert match["severity"] == "high"
    assert match["mitre_technique"] == "T1110"


def test_disabled_rule_does_not_fire(client: TestClient) -> None:
    set_rule_enabled(client, "R0001", False)
    headers = auth_headers(client, "engineer")
    batch = [
        {
            "family": "auth",
            "event_id": f"off-{i}",
            "username": "u",
            "success": False,
            "source_ip": "198.51.100.9",
        }
        for i in range(7)
    ]
    assert client.post("/api/v1/events", json=batch, headers=headers).status_code == 201
    matches = client.get("/api/v1/rules/matches?rule_id=R0001", headers=headers).json()
    assert all(item["match_value"] != "198.51.100.9" for item in matches["items"])


def test_match_is_extended_in_window(client: TestClient) -> None:
    set_rule_enabled(client, "R0001", True)
    headers = auth_headers(client, "engineer")
    first = client.post(
        "/api/v1/events",
        json=[
            {
                "family": "auth",
                "event_id": f"x-{i}",
                "username": "u",
                "success": False,
                "source_ip": "198.51.100.11",
            }
            for i in range(5)
        ],
        headers=headers,
    )
    assert first.status_code == 201

    matches_before = client.get("/api/v1/rules/matches?rule_id=R0001", headers=headers).json()
    first_id = matches_before["items"][0]["id"]
    first_count = matches_before["items"][0]["count"]

    client.post(
        "/api/v1/events",
        json=[
            {
                "family": "auth",
                "event_id": f"y-{i}",
                "username": "u",
                "success": False,
                "source_ip": "198.51.100.11",
            }
            for i in range(2, 4)
        ],
        headers=headers,
    )
    matches_after = client.get("/api/v1/rules/matches?rule_id=R0001", headers=headers).json()
    assert matches_after["items"][0]["id"] == first_id
    assert matches_after["items"][0]["count"] >= first_count
