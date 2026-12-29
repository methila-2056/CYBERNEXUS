"""collectors — safe local telemetry collection and normalization.

The canonical event schema (and the mapping logic that turns heterogeneous
raw log lines into it) lives here so both the ingestion API and any future
standalone collectors share exactly one definition.
"""

from collectors.normalize import (
    normalize_auth_event,
    normalize_generic_event,
    normalize_network_event,
    normalize_raw_event,
)

__all__ = [
    "normalize_auth_event",
    "normalize_generic_event",
    "normalize_network_event",
    "normalize_raw_event",
]