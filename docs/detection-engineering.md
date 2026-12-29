# Detection Engineering Methodology

The Phase 5 detection engine turns normalized security events into rule
matches (detections) which Phase 6 escalates into alerts and incidents.
This document describes the methodology, the rule format, and how matches
become alerts with a documented risk score.

## 1. Pipeline

```text
collectors/normalize → GET /api/v1/events → SecurityEvent rows
                                        → rules evaluated per batch
                                        → RuleMatch rows (threshold/window)
                                        → Alert rows (automatic escalation)
                                        → Incident rows (analyst-driven)
```

The pipeline is deliberate and observable at every stage:

| stage        | what it stores                                  | phase |
| ------------ | ----------------------------------------------- | ----- |
| event        | a normalized telemetry record                   | 3     |
| rule match   | a rule condition grouping that crossed a threshold in a window | 5 |
| alert        | an escalated match needing analyst attention    | 6     |
| incident     | an analyst-curated campaign of related alerts   | 6     |

## 2. Rule format

Rules live in `rules/*.yaml` as human-readable definitions and are loaded by
the `detection-engine` package (`detection_engine.rules.load_rules`). The
backend syncs them into `detection_rules` at startup and on demand.

```yaml
rule_id: R0001
name: Authentication Brute Force
category: credential_access
severity: high
description: >-
  Multiple failed authentication attempts from a single source.
tactic: TA0006
technique: T1110
technique_name: Brute Force
conditions:
  - field: success
    operator: eq
    value: false
  - field: failure_reason
    operator: in
    value: [invalid_password, account_locked]
group_by: source_ip
threshold: 5
time_window_seconds: 60
version: 1
author: cybernexus-lab
rationale: >-
  Brute forcing is the canonical way to compromise accounts (ATT&CK T1110).
false_positives: >-
  Misconfigured services or stub tests can produce repeated failures.
```

### Rule fields

- `conditions` — canonical fields that must match. Operators: `eq`, `neq`,
  `like`, `in`, `gt`, `gte`. A `value: null` condition means "field absent".
- `aggregate` — optional; `count` (default) or `count_distinct`. When
  `count_distinct` is used the match grouping is distinct over
  `distinct_field` (per host/source).
- `group_by` — the canonical field that determines the match key.
- `threshold` — minimum count (or distinct count) to fire.
- `time_window_seconds` — sliding window for counting.
- `mitre_*` — ATT&CK mapping, surfaced on matches, alerts, and incidents.

Groupings are restricted to canonical fields exposed by the normalizer and
the engine validates the whole rule (unknown fields/operators are rejected)
via `detection_engine.rules.parse_rule`.

## 3. Match evaluation

For each batch of ingested events, the backend joins the event family that
the rule targets (auth/network/web) and buckets matching rows by
`(rule_id, group_by value)` inside the sliding window. A group crosses the
threshold:

- creates or **extends** a `RuleMatch` in the window (id stays stable),
- records the latest `security_event_id`, the match key/value, the count,
  the rule severity, and the rule's MITRE technique.

Extending an existing match does **not** create a duplicate alert; only a
newly created match escalates (see below).

## 4. Alert escalation (risk scoring)

When a `RuleMatch` row is created, the alerts service immediately promotes it
to an `Alert`:

- `severity` inherited from the rule,
- `confidence` fixed at 0.7 (documented baseline; not manufactured),
- `risk_score` = deterministic function of severity and match count:

| severity | base score | formula                                              |
| -------- | ---------- | ---------------------------------------------------- |
| critical | 90         | `base + min(max(count-1,0)*3, 15)` capped at 100     |
| high     | 75         | same                                                 |
| medium   | 55         | same                                                 |
| low      | 35         | same                                                 |
| info     | 20         | same                                                 |

The score thus rewards stronger signals (more repeats) up to a saturation
point. It is applied in `app/services/alerts.py:risk_score_for` and simply
documented so it is easy to reason about and tune.

`affected_asset` is the match value (the grouped entity: a source IP, user,
host, file hash, …), so every alert references the entity under suspicion.

## 5. Built-in catalogue

`rules/R0001…R0008` cover common ATT&CK techniques (brute force, valid
accounts, C2 beaconing, executable dropped in Downloads, privileged login,
outbound data transfer, …). Each rule records rationale and documented
false positives. Custom rules created in the UI use the `C####` namespace and
are stored with `source=custom`; they survive the builtin re-sync, and the
builtin sync preserves the analyst's `enabled` toggles.

## 6. Lifecycle after the alert

Alerts flow into the analyst workflow (Phase 6):

1. **new** → reviewed and **acknowledged**,
2. **investigating** → notes appended, analyst assigned,
3. escalation → one or more alerts fold into an **incident**,
   resolving the alert and carrying its events/techniques into the incident,
4. resolved/false_positive → stamped with `resolved_at`.

Incidents aggregate `mitre_techniques` from their linked alerts' rules so the
response team can see the ATT&CK picture at a glance.

## 7. Testing

`backend/tests/test_detection.py` covers rule seeding, validation, toggle
behaviour, and that ingestion fires matches. `test_alerts_incidents.py`
covers the escalation hook (alert created exactly once per host), the
triage workflow, and incident lifecycle.