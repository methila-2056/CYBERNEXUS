"""CYBERNEXUS rule-based detection engine.

Turn a stream of normalized events into detections by matching descriptive
rules (e.g. "5 failed logins from one IP in 60 seconds"). Rules are authored
as human-readable YAML in the top-level ``rules/`` directory and evaluated by
the backend against the normalized event store.
"""

from detection_engine.rules import RuleDefinition, load_rules

__all__ = ["RuleDefinition", "load_rules"]