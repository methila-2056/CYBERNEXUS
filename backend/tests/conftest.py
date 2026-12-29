"""Pytest fixtures for the backend test-suite."""

import os
import sys
from pathlib import Path

# Ensure `app` is importable regardless of how pytest is invoked.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Test configuration must be set BEFORE the app package is first imported,
# because settings are cached per process.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-not-for-production")
os.environ.setdefault("SEED_DEMO_PASSWORD", "TestPass123!")
os.environ.setdefault("LOGIN_RATE_LIMIT", "100000")
os.environ.setdefault("LOGIN_RATE_WINDOW_SECONDS", "3600")
os.environ.setdefault("CORS_ORIGINS", "http://testserver,http://localhost:5173")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402, F401  (register all tables on Base.metadata)
from app.core.database import Base, get_engine, get_session_local  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    """HTTP-level test client bound to the application with a fresh schema.

    Tables are created directly (no Alembic) so the suite stays fast and runs
    on in-memory SQLite without external services.
    """
    Base.metadata.create_all(bind=get_engine())
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db_session() -> Session:
    """Direct database session for arranging data in tests."""
    Base.metadata.create_all(bind=get_engine())
    with get_session_local()() as session:
        yield session
