"""Tests for the web security lab: simulate, overview, attacks, permissions (Phase 9)."""

from fastapi.testclient import TestClient

DEMO_PASSWORD = "TestPass123!"


def auth_headers(client: TestClient, username: str = "analyst") -> dict:
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def simulate(client: TestClient, headers: dict, technique: str) -> dict:
    response = client.post(
        "/api/v1/web-security/simulate", json={"technique": technique}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_simulate_sqli_creates_web_events(client: TestClient) -> None:
    headers = auth_headers(client)
    body = simulate(client, headers, "sqli")

    assert body["technique"] == "sqli"
    assert body["ingested"] >= 2
    assert all(event["category"] == "web" for event in body["events"])
    assert any("or 1=1" in (event["url"] or "") for event in body["events"])
    assert any(event["mitre_technique"] == "T1190" for event in body["events"])


def test_simulate_fires_web_detections(client: TestClient) -> None:
    headers = auth_headers(client)
    simulate(client, headers, "sqli")
    simulate(client, headers, "path_traversal")

    overview = client.get("/api/v1/web-security/overview", headers=headers).json()
    rules = {item["rule_id"]: item for item in overview["detections"]}
    assert rules.get("R0009", {}).get("count", 0) >= 1
    assert rules.get("R0011", {}).get("count", 0) >= 1

    alerts = client.get("/api/v1/alerts?page_size=100", headers=headers).json()
    codes = {alert["rule_code"] for alert in alerts["items"]}
    assert "R0009" in codes
    assert "R0011" in codes


def test_simulate_probe_fires_grouped_detection(client: TestClient) -> None:
    headers = auth_headers(client)
    body = simulate(client, headers, "web_probe")

    assert body["ingested"] >= 5
    assert all(event["event_type"] == "web_probe" for event in body["events"])

    overview = client.get("/api/v1/web-security/overview", headers=headers).json()
    rules = {item["rule_id"]: item for item in overview["detections"]}
    assert rules.get("R0012", {}).get("count", 0) >= 1


def test_web_attacks_pagination_and_filters(client: TestClient) -> None:
    headers = auth_headers(client)
    simulate(client, headers, "xss")

    page = client.get("/api/v1/web-security/attacks?page_size=1", headers=headers).json()
    assert page["total"] >= 1
    assert len(page["items"]) == 1

    t1190 = client.get("/api/v1/web-security/attacks?technique=T1190", headers=headers).json()
    assert all(item["mitre_technique"] == "T1190" for item in t1190["items"])
    # sqli simulation in this session adds T1190 events
    assert t1190["total"] >= 1

    probe_q = client.get("/api/v1/web-security/attacks?q=probe", headers=headers).json()
    assert probe_q["total"] >= 1
    for item in probe_q["items"]:
        haystack = " ".join([item["url"] or "", item["raw_message"] or ""]).lower()
        assert "probe" in haystack, item["event_id"]


def test_simulate_requires_write_permission(client: TestClient) -> None:
    guest = client.post(
        "/api/v1/auth/login", json={"identifier": "viewer", "password": DEMO_PASSWORD}
    )
    headers = {"Authorization": f"Bearer {guest.json()['access_token']}"}
    assert (
        client.post(
            "/api/v1/web-security/simulate", json={"technique": "sqli"}, headers=headers
        ).status_code
        == 403
    )
    assert client.get("/api/v1/web-security/overview", headers=headers).status_code == 200


def test_simulate_rejects_unknown_technique(client: TestClient) -> None:
    headers = auth_headers(client)
    response = client.post(
        "/api/v1/web-security/simulate", json={"technique": "pwn"}, headers=headers
    )
    assert response.status_code == 422


def test_web_overview_shape(client: TestClient) -> None:
    headers = auth_headers(client)
    simulate(client, headers, "sqli")

    overview = client.get("/api/v1/web-security/overview", headers=headers).json()
    assert overview["attacks_total"] >= 2
    assert overview["attacks_all_time"] >= 2
    by_severity = {item["severity"]: item["count"] for item in overview["severity_counts"]}
    assert by_severity.get("high", 0) >= 1
    techniques = {item["technique"] for item in overview["technique_counts"]}
    assert "T1190" in techniques
