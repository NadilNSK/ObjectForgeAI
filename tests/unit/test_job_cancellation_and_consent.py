"""
tests/unit/test_job_cancellation_and_consent.py

Unit tests for hybrid mode consent gating, cancellation endpoints,
and Celery task lifecycle state transitions.
"""

import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.db.models import Base, ReconstructionJob
from apps.api.db.base import get_db
from apps.api.main import app

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str = "governance@objectforge.ai") -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def test_hybrid_reconstruction_consent_enforcement(client: TestClient):
    """
    CRITICAL PROTOCOL TEST:
    Verifies AGENTS.md Rule 4 & Rule 10:
    Hybrid AI reconstruction MUST reject execution without explicit consent for approximate geometry.
    """
    headers = register_and_login(client)

    # Create project
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Hybrid Governance Test"})
    project_id = proj_res.json()["id"]

    # 1. Attempt hybrid submission WITHOUT consent -> MUST return 400 Bad Request
    rejected_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={"mode": "hybrid", "consent_approximate_completion": False},
    )
    assert rejected_res.status_code == 400
    assert "requires explicit user consent" in rejected_res.json()["detail"].lower()

    # 2. Attempt hybrid submission WITH consent -> MUST return 202 Accepted
    accepted_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={"mode": "hybrid", "consent_approximate_completion": True},
    )
    assert accepted_res.status_code == 202
    assert accepted_res.json()["mode"] == "hybrid"
    assert accepted_res.json()["status"] == "pending"


def test_job_cancellation_flow(client: TestClient):
    """Verify job cancellation transitions job state to 'cancelled'."""
    headers = register_and_login(client, "cancel_tester@objectforge.ai")

    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Cancellation Test"})
    project_id = proj_res.json()["id"]

    # Submit job
    job_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={"mode": "photogrammetry"},
    )
    job_id = job_res.json()["id"]

    # Cancel job
    cancel_res = client.post(
        f"/api/v1/projects/{project_id}/jobs/{job_id}/cancel",
        headers=headers,
    )
    assert cancel_res.status_code == 200
    cancel_data = cancel_res.json()
    assert cancel_data["status"] == "cancelled"
    assert "successfully cancelled" in cancel_data["message"]

    # Verify status query reflects cancellation
    status_res = client.get(f"/api/v1/projects/{project_id}/jobs/{job_id}", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "cancelled"
    assert status_res.json()["current_stage"] == "cancelled_by_user"
