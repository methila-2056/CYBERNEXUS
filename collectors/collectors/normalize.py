"""Raw-log -> canonical normalizer.

One function, ``normalize_raw_event``, turns a heterogeneous raw dict into the
canonical ``security_events`` shape plus (where applicable) the typed
``authentication_events`` / ``network_events`` rows. The mapping is forgiving:
it looks for common field aliases and fills the standard schema with
defaults, so collectors can emit minimally-shaped data and still land here.
"""

from __future__ import annotations

from datetime import datetime, timezone

RAW_SCHEMA_VERSION = "1.0"

_FIELD_ALIASES = {
    "timestamp": ("timestamp", "@timestamp", "time", "ts", "occurred_at"),
    "source_type": ("source_type", "source", "log_type", "data_type"),
    "source_name": ("source_name", "collector", "device", "log_source"),
    "hostname": ("hostname", "host", "agent_host", "machine"),
    "username": ("username", "user", "user_name"),
    "source_ip": ("source_ip", "src_ip", "src", "client_ip", "user_ip"),
    "destination_ip": ("destination_ip", "dst_ip", "dst", "dest_ip", "server_ip"),
    "source_port": ("source_port", "src_port", "sport"),
    "destination_port": ("destination_port", "dst_port", "dport", "dest_port"),
    "protocol": ("protocol", "proto", "transport"),
    "event_type": ("event_type", "event_code", "event_id_hint", "log_event", "activity"),
    "category": ("category", "type", "event_category"),
    "severity": ("severity", "level", "priority"),
    "process_name": ("process_name", "process", "proc", "exe", "image"),
    "process_id": ("process_id", "pid", "process_pid"),
    "file_path": ("file_path", "path", "target_file", "file"),
    "file_hash": ("file_hash", "hash", "sha256", "file_hash_sha256"),
    "domain": ("domain", "dns_domain", "query"),
    "url": ("url", "uri", "request_uri", "full_url"),
    "user_agent": ("user_agent", "ua", "agent"),
    "mitre_tactic": ("mitre_tactic", "tactic", "attack_tactic"),
    "mitre_technique": ("mitre_technique", "technique", "attack_technique"),
}

_SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def _first(raw: dict, keys: tuple[str, ...], default=None):
    """Return the first present, non-empty alias value."""
    for key in keys:
        value = raw.get(key)
        if value is not None and value != "":
            return value
    return default


def _iso_timestamp(value) -> str:
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
    return str(value)


def _normalize_text(value) -> str | None:
    if value is None:
        return None
    return str(value)[:4000]


def _pick_severity(inferred: str | None, success: bool | None) -> str:
    """Severity inference for signals that omit one."""
    if inferred and inferred.lower() in _SEVERITY_ORDER:
        return inferred.lower()
    if success is False:
        return "medium"
    return "info"


def normalize_auth_event(raw: dict) -> tuple[dict, dict]:
    """Normalize an authentication-oriented raw event."""
    success = raw.get("success")
    if success is None:
        success = not bool(str(raw.get("result", "")).lower() in {"failed", "failure", "denied"})

    security_event = _generic_tuple(raw)[0]
    security_event.update(
        {
            "source_type": _first(raw, ("source_type", "source", "log_type")) or "auth",
            "event_type": _first(raw, ("event_type", "activity", "event_code")) or "authentication",
            "category": _first(raw, ("category", "type")) or "authentication",
            "severity": _pick_severity(_first(raw, ("severity", "level")), bool(success)),
            "mitre_tactic": _first(raw, ("mitre_tactic", "tactic")) or "TA0006",
            "mitre_technique": _first(raw, ("mitre_technique", "technique")) or "T1078",
        }
    )

    auth_event = {
        "username": _first(raw, ("username", "user", "user_name")),
        "auth_type": _first(raw, ("auth_type", "login_type", "auth_method")) or "password",
        "success": bool(success),
        "failure_reason": _first(raw, ("failure_reason", "reason", "error_message")),
        "source_ip": _first(raw, ("source_ip", "src_ip", "client_ip", "user_ip")),
        "user_agent": _first(raw, ("user_agent", "ua", "agent")),
        "domain": _first(raw, ("domain", "realm")),
        "service": _first(raw, ("service", "app", "application", "protocol")) or "unknown",
        "timestamp": _iso_timestamp(
            _first(raw, ("timestamp", "@timestamp", "time", "ts", "occurred_at")) or datetime.now(timezone.utc)
        ),
    }
    return security_event, auth_event


def normalize_network_event(raw: dict) -> tuple[dict, dict]:
    """Normalize a network-flow / dns-oriented raw event."""
    security_event = _generic_tuple(raw)[0]
    security_event.update(
        {
            "source_type": _first(raw, ("source_type", "source", "log_type")) or "network",
            "event_type": _first(raw, ("event_type", "activity", "event_code"))
            or ("dns_query" if raw.get("dns_query") else "connection"),
            "category": _first(raw, ("category", "type")) or "network",
            "severity": _pick_severity(_first(raw, ("severity", "level")), None),
        }
    )

    network_event = {
        "source_ip": _first(raw, ("source_ip", "src_ip", "src", "client_ip")),
        "destination_ip": _first(raw, ("destination_ip", "dst_ip", "dst", "dest_ip", "server_ip")),
        "source_port": _first(raw, ("source_port", "src_port", "sport")),
        "destination_port": _first(raw, ("destination_port", "dst_port", "dport", "dest_port")),
        "protocol": _first(raw, ("protocol", "proto", "transport")) or "unknown",
        "bytes_in": _first(raw, ("bytes_in", "bytes_sent", "out_bytes"), 0),
        "bytes_out": _first(raw, ("bytes_out", "bytes_recv", "in_bytes"), 0),
        "packets": _first(raw, ("packets", "packet_count", "udp_packets"), 0),
        "connection_count": _first(raw, ("connection_count", "connects", "syn_count"), 0),
        "dns_query": _first(raw, ("dns_query", "query", "qname")),
        "dns_response": _first(raw, ("dns_response", "dns_answer", "answer")),
        "status": _first(raw, ("status", "outcome", "verdict")) or "unknown",
        "timestamp": _iso_timestamp(
            _first(raw, ("timestamp", "@timestamp", "time", "ts", "occurred_at")) or datetime.now(timezone.utc)
        ),
    }
    return security_event, network_event


def _generic_tuple(raw: dict) -> tuple[dict, None]:
    """Build the base security-event dict from aliases and defaults."""
    timestamp = _first(raw, ("timestamp", "@timestamp", "time", "ts", "occurred_at"))
    security_event = {
        "event_id": _first(raw, ("event_id", "id", "uuid", "external_id")),
        "timestamp": _iso_timestamp(timestamp) if timestamp else datetime.now(timezone.utc).isoformat(),
        "source_type": _first(raw, ("source_type", "source", "log_type")) or "other",
        "source_name": _normalize_text(_first(raw, ("source_name", "collector", "log_source"))),
        "hostname": _normalize_text(_first(raw, ("hostname", "host", "machine"))),
        "username": _normalize_text(_first(raw, ("username", "user", "user_name"))),
        "source_ip": _normalize_text(_first(raw, ("source_ip", "src_ip", "src", "client_ip"))),
        "destination_ip": _normalize_text(
            _first(raw, ("destination_ip", "dst_ip", "dst", "dest_ip", "server_ip"))
        ),
        "source_port": _first(raw, ("source_port", "src_port", "sport")),
        "destination_port": _first(raw, ("destination_port", "dst_port", "dport", "dest_port")),
        "protocol": _normalize_text(_first(raw, ("protocol", "proto", "transport"))),
        "event_type": _normalize_text(_first(raw, ("event_type", "event_code", "activity"))),
        "category": _normalize_text(_first(raw, ("category", "type"))),
        "severity": _pick_severity(_first(raw, ("severity", "level")), None),
        "raw_message": _normalize_text(raw.get("raw_message") or raw.get("raw")),
        "normalized_data": {
            "schema_version": RAW_SCHEMA_VERSION,
            # store any keys we did not explicitly map for later rules
            "extra": {k: v for k, v in raw.items() if k not in _FIELD_ALIASES},
        },
        "process_name": _normalize_text(_first(raw, ("process_name", "process", "proc", "exe"))),
        "process_id": _first(raw, ("process_id", "pid", "process_pid")),
        "file_path": _normalize_text(_first(raw, ("file_path", "path", "file"))),
        "file_hash": _normalize_text(_first(raw, ("file_hash", "hash", "sha256"))),
        "domain": _normalize_text(_first(raw, ("domain", "dns_domain", "query"))),
        "url": _normalize_text(_first(raw, ("url", "uri", "full_url"))),
        "user_agent": _normalize_text(_first(raw, ("user_agent", "ua", "agent"))),
        "mitre_tactic": _normalize_text(_first(raw, ("mitre_tactic", "tactic"))),
        "mitre_technique": _normalize_text(_first(raw, ("mitre_technique", "technique"))),
        "confidence": float(_first(raw, ("confidence",), 0.0) or 0.0),
        "risk_score": int(_first(raw, ("risk_score", "score"), 0) or 0),
    }
    return security_event, None


def normalize_generic_event(raw: dict) -> tuple[dict, None]:
    """Normalize an event that is neither auth- nor network-specific."""
    return _generic_tuple(raw)


def normalize_web_event(raw: dict) -> tuple[dict, None]:
    """Normalize an HTTP-request / web-attack oriented raw event."""
    security_event, _ = _generic_tuple(raw)
    status = _first(raw, ("status", "http_status", "response_status"))
    try:
        status_code = int(status)
    except (TypeError, ValueError):
        status_code = None

    if status_code is not None and status_code >= 500:
        inferred_severity = "high"
    elif status_code is not None and status_code >= 400:
        inferred_severity = "medium"
    else:
        inferred_severity = "info"

    provided = _first(raw, ("severity", "level"))
    severity = (
        provided.lower()
        if provided and str(provided).lower() in _SEVERITY_ORDER
        else inferred_severity
    )

    security_event.update(
        {
            "source_type": _first(raw, ("source_type", "source", "log_type")) or "web",
            "event_type": _first(raw, ("event_type", "activity", "event_code", "method")) or "web_request",
            "category": _first(raw, ("category", "type")) or "web",
            "severity": severity,
            "mitre_tactic": _first(raw, ("mitre_tactic", "tactic")) or "TA0001",
            "mitre_technique": _first(raw, ("mitre_technique", "technique")) or "T1190",
        }
    )
    return security_event, None


def normalize_raw_event(raw: dict) -> dict:
    """Dispatch a raw event to the right normalizer based on a family hint."""
    family = str(raw.get("family") or raw.get("event_family") or "").lower()

    if family == "auth" or raw.get("auth_type") is not None:
        security_event, auth_event = normalize_auth_event(raw)
        return {"security_event": security_event, "auth_event": auth_event, "network_event": None}

    if (
        family == "network"
        or raw.get("dns_query") is not None
        or raw.get("bytes_in") is not None
        or raw.get("connection_count") is not None
    ):
        security_event, network_event = normalize_network_event(raw)
        return {
            "security_event": security_event,
            "auth_event": None,
            "network_event": network_event,
        }

    if family == "web" or raw.get("url") is not None:
        security_event, _ = normalize_web_event(raw)
        return {"security_event": security_event, "auth_event": None, "network_event": None}

    security_event, _ = normalize_generic_event(raw)
    return {"security_event": security_event, "auth_event": None, "network_event": None}