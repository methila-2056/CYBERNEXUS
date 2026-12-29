# Network Security (Phase 8)

Network monitoring is a **read-only analysis layer** over the flow table
(`network_events`, created in Phase 3). No new tables or migrations were
required for Phase 8; all aggregations run in Python over a bounded recent
slice so behaviour is identical on SQLite and PostgreSQL (same approach as the
dashboard service).

## API (`/api/v1/network`, permission `network:read`)

| Endpoint | Purpose |
| --- | --- |
| `GET /network/overview?window_hours=24` | Flow totals, bytes/packets, protocol and status breakdowns, top talkers (source → destination), busiest source IPs |
| `GET /network/anomalies?window_hours=24` | Derived anomalies, see below |
| `GET /network/connections` | Paginated flow list with filters (`protocol`, `source_ip`, `destination_ip`, `only_anomalous`) |

Every endpoint joins the attached canonical `SecurityEvent` to surface
severity, risk score, and hostname on individual flows.

## Anomaly detection (documented, conservative)

Anomalies are **derived, not stored**, and are deliberately modest so
generators and curriculum demos produce sensible findings:

| Kind | Signal | Severity | ATT&CK |
| --- | --- | --- | --- |
| `connection_flood` | a source opens ≥ 5 high-connection flows to one destination | medium | T1046 / TA0007 |
| `dns_no_response` | DNS query with no recorded response | low | T1568 / TA0011 |
| `high_risk_flow` | flow attached to a canonical event with risk ≥ 60 | high | event's technique |

The connection threshold is `ANOMALY_CONNECTION_THRESHOLD = 5` in
`backend/app/services/network.py`.

## Frontend

`/network` (protected page in `App.tsx`): four stat cards, top-talker /
protocol / top-source breakdowns, an anomalies list, and a filterable
connections table with a "only anomalous" toggle.

## Permissions

`network:read` is granted to `soc_analyst`, `security_engineer`, and
`viewer` (read-only). No write permission exists yet — simulated network
ingestion continues to flow through the Phase 3 `events:write` pipeline.