"""Tests for network monitoring overview, connections, and anomalies (Phase 8)."""

from fastapi.testclient import TestClient

DEMO_PASSWORD = "TestPass123!"


def auth_headers(client: TestClient, username: str = "analyst") -> dict:
    response = client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": DEMO_PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def ingest_flows(client: TestClient, headers: dict) -> None:
    batch = [
        {
            "event_id": f"nwtx-{i}",
            "family": "network",
            "source_type": "network",
            "source_ip": "10.1.1.10",
            "destination_ip": dest,
            "destination_port": port,
            "protocol": proto,
            "severity": "info",
            "network": {
                "source_ip": "10.1.1.10",
                "destination_ip": dest,
                "destination_port": port,
                "protocol": proto,
                "bytes_in": 2048,
                "bytes_out": 1024,
                "packets": 12,
                "connection_count": conns,
            },
        }
        for i, (dest, port, proto, conns) in enumerate(
            [
                ("203.0.113.5", 443, "tcp", 50),
                ("203.0.113.5", 443, "tcp", 21),
                ("8.8.8.8", 53, "udp", 1),
                ("10.1.1.20", 445, "tcp", 3),
            ]
        )
    ]
    batch.append(
        {
            "event_id": "nwtx-dns-gap",
            "family": "network",
            "source_type": "network",
            "source_ip": "10.1.1.11",
            "network": {
                "source_ip": "10.1.1.11",
                "protocol": "udp",
                "dns_query": "evil.example.com",
            },
        }
    )
    batch.append(
        {
            "event_id": "nwtx-high-risk",
            "family": "network",
            "source_type": "network",
            "source_ip": "10.1.1.12",
            "destination_ip": "198.51.100.7",
            "destination_port": 4444,
            "protocol": "tcp",
            "severity": "critical",
            "risk_score": 90,
            "mitre_technique": "T1071",
            "mitre_tactic": "TA0011",
            "network": {
                "source_ip": "10.1.1.12",
                "destination_ip": "198.51.100.7",
                "destination_port": 4444,
                "protocol": "tcp",
                "connection_count": 1,
            },
        }
    )
    response = client.post("/api/v1/events", json=batch, headers=headers)
    assert response.status_code == 201


def test_network_overview_counts_and_talkers(client: TestClient) -> None:
    headers = auth_headers(client)
    ingest_flows(client, headers)

    body = client.get("/api/v1/network/overview", headers=headers).json()
    assert body["flows_total"] >= 6
    # 4 flows carry full bytes (2048+1024 each); the DNS-gap and risk flows do not
    assert body["bytes_total"] >= 4 * 3072
    protocols = {item["protocol"]: item["count"] for item in body["protocols"]}
    assert protocols.get("tcp", 0) >= 4
    assert protocols.get("udp", 0) >= 2
    assert any(talker["source_ip"] == "10.1.1.10" for talker in body["top_connections"])
    assert body["distinct_destinations"] >= 4


def test_network_anomalies_detect_flood_dns_and_risk(client: TestClient) -> None:
    headers = auth_headers(client)
    ingest_flows(client, headers)

    anomalies = client.get("/api/v1/network/anomalies", headers=headers).json()
    by_kind: dict[str, list[dict]] = {}
    for item in anomalies:
        by_kind.setdefault(item["kind"], []).append(item)

    flood = by_kind.get("connection_flood", [])
    assert any(item["entities"]["source_ip"] == "10.1.1.10" for item in flood)
    assert any(item["technique"] == "T1046" for item in flood)

    dns_gap = by_kind.get("dns_no_response", [])
    assert any(item["entities"]["source_ip"] == "10.1.1.11" for item in dns_gap)

    high_risk = by_kind.get("high_risk_flow", [])
    assert any(item["severity"] == "high" and item["technique"] == "T1071" for item in high_risk)


def test_network_connections_pagination_and_filters(client: TestClient) -> None:
    headers = auth_headers(client)
    ingest_flows(client, headers)

    page = client.get("/api/v1/network/connections?page_size=2", headers=headers).json()
    assert page["total"] >= 6
    assert len(page["items"]) == 2
    assert page["pages"] >= 3

    tcp = client.get("/api/v1/network/connections?protocol=tcp", headers=headers).json()
    assert all(item["protocol"] == "tcp" for item in tcp["items"])

    by_src = client.get(
        "/api/v1/network/connections?source_ip=10.1.1.10&only_anomalous=true", headers=headers
    ).json()
    assert all(item["source_ip"] == "10.1.1.10" for item in by_src["items"])
    assert all((item["connection_count"] or 0) >= 5 for item in by_src["items"])
    assert by_src["total"] <= 3

    detail = page["items"][0]
    assert detail["severity"] is not None or detail["risk_score"] >= 0


def test_network_requires_read_permission(client: TestClient) -> None:
    guest = client.post(
        "/api/v1/auth/login", json={"identifier": "viewer", "password": DEMO_PASSWORD}
    )
    headers = {"Authorization": f"Bearer {guest.json()['access_token']}"}
    assert client.get("/api/v1/network/overview", headers=headers).status_code == 200

    anon = client.get("/api/v1/network/overview")
    assert anon.status_code == 401


def test_network_endpoints_are_stable(client: TestClient) -> None:
    headers = auth_headers(client)
    body = client.get("/api/v1/network/overview", headers=headers).json()
    assert body["flows_total"] >= 0
    assert isinstance(client.get("/api/v1/network/anomalies", headers=headers).json(), list)
    assert client.get("/api/v1/network/connections", headers=headers).json()["total"] >= 0
