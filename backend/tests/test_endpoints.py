"""Tests for endpoint inventory and simulated agent telemetry (Phase 7)."""

from fastapi.testclient import TestClient

DEMO_PASSWORD = "TestPass123!"


def auth_headers(client: TestClient, username: str = "engineer") -> dict:
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def heartbeat(
    client: TestClient,
    endpoint_id: str = "EP-CLIENT-001",
    user: str = "engineer",
    **extra: object,
) -> dict:
    headers = auth_headers(client, user)
    body = {
        "hostname": "client-001",
        "os": "Windows 11",
        "os_version": "10.0.22631",
        "ip_address": "192.168.10.21",
        "mac_address": "AA:BB:CC:00:11:22",
        "logged_in_user": "malik.h",
        "process_count": 214,
        "security_status": {"firewall": "enabled", "av": "active", "disk_encrypted": True},
        **extra,
    }
    response = client.post(f"/api/v1/endpoints/{endpoint_id}/heartbeat", json=body, headers=headers)
    assert response.status_code == 200
    return response.json()


def test_heartbeat_registers_endpoint(client: TestClient) -> None:
    endpoint = heartbeat(client, "EP-CLIENT-001")
    assert endpoint["endpoint_id"] == "EP-CLIENT-001"
    assert endpoint["agent_status"] == "online"
    assert endpoint["risk_level"] == "low"
    assert endpoint["hostname"] == "client-001"
    assert endpoint["security_status"]["firewall"] == "enabled"
    assert endpoint["last_seen"] is not None


def test_heartbeat_refreshes_existing_endpoint(client: TestClient) -> None:
    heartbeat(client, "EP-CLIENT-002")
    second = heartbeat(client, "EP-CLIENT-002", process_count=9)
    assert second["process_count"] == 9
    assert second["agent_status"] == "online"
    later = heartbeat(client, "EP-CLIENT-002", logged_in_user="svc_backup")
    assert later["logged_in_user"] == "svc_backup"


def test_list_and_filter_endpoints(client: TestClient) -> None:
    heartbeat(client, "EP-CLIENT-003")
    heartbeat(client, "EP-CLIENT-004", hostname="server-dc-01")
    headers = auth_headers(client)

    page = client.get("/api/v1/endpoints", headers=headers).json()
    assert page["total"] >= 2

    filtered = client.get("/api/v1/endpoints?status=online", headers=headers).json()
    assert filtered["total"] >= 2

    searched = client.get("/api/v1/endpoints?search=dc-01", headers=headers).json()
    assert searched["total"] >= 1
    assert searched["items"][0]["hostname"] == "server-dc-01"


def test_stats_aggregates_by_status_and_risk(client: TestClient) -> None:
    heartbeat(client, "EP-CLIENT-005")
    headers = auth_headers(client)

    stats = client.get("/api/v1/endpoints/stats", headers=headers).json()
    assert stats["total"] >= 1
    assert stats["online"] >= 1
    assert stats["by_risk"]["low"] >= 1


def test_patch_endpoint_posture(client: TestClient) -> None:
    heartbeat(client, "EP-CLIENT-006")
    headers = auth_headers(client, "engineer")

    patched = client.patch(
        "/api/v1/endpoints/EP-CLIENT-006",
        json={"risk_level": "high", "agent_status": "offline"},
        headers=headers,
    ).json()
    assert patched["risk_level"] == "high"
    assert patched["agent_status"] == "offline"

    stats = client.get("/api/v1/endpoints/stats", headers=headers).json()
    assert stats["offline"] >= 1
    assert stats["by_risk"]["high"] >= 1


def test_endpoint_permissions(client: TestClient) -> None:
    viewer = auth_headers(client, "viewer")
    assert (
        client.patch(
            "/api/v1/endpoints/EP-X", json={"risk_level": "high"}, headers=viewer
        ).status_code
        == 403
    )
    assert client.get("/api/v1/endpoints", headers=viewer).status_code == 403


def test_endpoint_404_and_validation(client: TestClient) -> None:
    headers = auth_headers(client)
    assert client.get("/api/v1/endpoints/EP-NOPE", headers=headers).status_code == 404
    patched = client.patch(
        "/api/v1/endpoints/EP-NOPE", json={"risk_level": "banana"}, headers=headers
    )
    assert patched.status_code in (404, 422)
    empty = client.patch("/api/v1/endpoints/EP-NOPE", json={}, headers=headers)
    assert empty.status_code in (404, 422)
