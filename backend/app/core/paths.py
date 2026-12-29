"""Make sibling module packages importable without separate pip installs.

Each *-engine directory is a small standalone Python package that ships with
its own pyproject.toml. This module prepends those directories to sys.path so
the backend can `import detection_engine`, `import collectors`, etc. whether
it runs from the host venv, tests, or a container. It is imported early from
``app.__init__``.
"""

import sys
from pathlib import Path

# app/core/paths.py -> backend/app/core -> backend -> repo root
REPO_ROOT = Path(__file__).resolve().parents[3]

SIBLING_PACKAGES = (
    "collectors",
    "detection-engine",
    "ml-engine",
    "threat-intelligence",
    "forensic-engine",
    "response-engine",
)


def ensure_sibling_packages_on_path() -> None:
    """Insert each sibling package directory into sys.path (idempotently)."""
    for package_dir in SIBLING_PACKAGES:
        path = (REPO_ROOT / package_dir).resolve()
        if path.is_dir() and str(path) not in sys.path:
            sys.path.insert(0, str(path))


ensure_sibling_packages_on_path()
