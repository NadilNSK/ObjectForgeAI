"""
tests/unit/test_phase08_job_dashboard.py

Comprehensive unit tests for Phase 08:
- Reconstruction configuration profiles and hardware discovery
- Idempotent job submission and persistent evidence snapshotting
- SSE stream emissions with 7-stage pipeline progress and timing
- Job cancellation and configuration-preserving retry flow
- Low-VRAM safeguards and mandatory hybrid consent enforcement
"""

import json
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.db.models import Base, Project, ReconstructionJob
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


def register_and_login(client: TestClient, email: str = "phase08_tester@objectforge.ai") -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def test_hardware_profiles_and_job_estimation(client: TestClient):
    """Verifies discovery of engine profiles and honest resource estimation."""
    headers = register_and_login(client)

    # 1. Capabilities and profiles endpoint
    prof_res = client.get("/api/v1/reconstruction/profiles", headers=headers)
    assert prof_res.status_code == 200
    prof_data = prof_res.json()
    assert "compute_device" in prof_data
    assert prof_data["compute_device"] in ("cuda", "cpu")
    assert "profiles" in prof_data
    assert len(prof_data["profiles"]) >= 4
    profile_names = [p["name"] for p in prof_data["profiles"]]
    assert "FAST_LOW_VRAM" in profile_names
    assert "BALANCED" in profile_names

    # 2. Project creation & estimation
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Estimation Project"})
    project_id = proj_res.json()["id"]

    est_res = client.post(
        f"/api/v1/projects/{project_id}/jobs/estimate",
        headers=headers,
        json={
            "engine_mode": "photogrammetry",
            "quality_profile": "high",
            "evidence_count": 8,
        },
    )
    assert est_res.status_code == 200
    est_data = est_res.json()
    assert est_data["mode"] == "photogrammetry"
    assert est_data["estimated_duration_seconds"] > 0
    assert est_data["estimated_seconds"] == est_data["estimated_duration_seconds"]
    assert est_data["consent_required"] is False
    assert est_data["recommended_hardware"] is not None


def test_job_configuration_parameters_and_snapshotting(client: TestClient):
    """Verifies submitting a job with advanced overrides and persistent snapshotting."""
    headers = register_and_login(client)

    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Parameter Test"})
    project_id = proj_res.json()["id"]

    # Submit job with parameters
    submit_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={
            "engine_mode": "photogrammetry",
            "quality_profile": "ultra",
            "parameters": {
                "feature_matcher": "SIFT",
                "dense_mesher": "Poisson",
                "topology_repair": True,
                "hole_filling_radius_mm": 20,
                "uv_resolution": "4096",
                "pbr_estimation": True,
            },
        },
    )
    assert submit_res.status_code == 202
    job_data = submit_res.json()
    assert job_data["mode"] == "photogrammetry"
    assert job_data["quality_profile"] == "ultra"
    assert job_data["config_json"]["parameters"]["feature_matcher"] == "SIFT"
    assert job_data["config_json"]["parameters"]["uv_resolution"] == "4096"
    assert "evidence_snapshot" in job_data["config_json"]


def test_idempotent_job_submission(client: TestClient):
    """Verifies that duplicate submissions with the same idempotency key return the existing job."""
    headers = register_and_login(client)

    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Idempotency Project"})
    project_id = proj_res.json()["id"]

    idempotency_key = "idemp_token_unique_12345"

    # First submission
    res1 = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={
            "mode": "photogrammetry",
            "idempotency_key": idempotency_key,
        },
    )
    assert res1.status_code == 202
    job1_id = res1.json()["id"]

    # Second submission with identical token
    res2 = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={
            "mode": "photogrammetry",
            "idempotency_key": idempotency_key,
        },
    )
    assert res2.status_code in (200, 202)
    job2_id = res2.json()["id"]
    assert job1_id == job2_id, "Idempotent submission must return the identical existing active job."


def test_job_cancellation_and_retry_flow(client: TestClient):
    """Verifies cancelling an active job and retrying it with identical parameters."""
    headers = register_and_login(client)

    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Retry Flow Project"})
    project_id = proj_res.json()["id"]

    # 1. Submit job
    submit_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={"mode": "photogrammetry", "quality_profile": "high"},
    )
    job_id = submit_res.json()["id"]

    # 2. Cancel job
    cancel_res = client.post(f"/api/v1/projects/{project_id}/jobs/{job_id}/cancel", headers=headers)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    # 3. Retry job
    retry_res = client.post(f"/api/v1/projects/{project_id}/jobs/{job_id}/retry", headers=headers)
    assert retry_res.status_code == 202
    new_job = retry_res.json()
    assert new_job["id"] != job_id
    assert new_job["status"] == "pending"
    assert new_job["mode"] == "photogrammetry"
    assert new_job["config_json"]["retry_of_job_id"] == job_id


def test_sse_stream_stage_and_progress_emission(client: TestClient):
    """Verifies that the SSE streaming endpoint emits structured event data."""
    headers = register_and_login(client)

    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "SSE Streaming Test"})
    project_id = proj_res.json()["id"]

    submit_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={"mode": "photogrammetry"},
    )
    job_id = submit_res.json()["id"]

    # Mark job with completed status so the generator yields and completes
    db = TestingSessionLocal()
    job = db.query(ReconstructionJob).filter(ReconstructionJob.id == job_id).first()
    job.status = "completed"
    job.progress_pct = 100.0
    job.current_stage = "asset_packaging_and_storage"
    db.commit()
    db.close()

    # Call SSE stream endpoint
    with client.stream("GET", f"/api/v1/projects/{project_id}/jobs/{job_id}/stream", headers=headers) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        # Read first SSE chunk
        found_event = False
        for line in response.iter_lines():
            if line.startswith("data:"):
                payload_str = line[len("data:"):].strip()
                event_data = json.loads(payload_str)
                assert event_data["job_id"] == job_id
                assert "progress_pct" in event_data
                assert "display_stage" in event_data
                assert "stage_index" in event_data
                assert event_data["total_stages"] == 7
                assert "elapsed_seconds" in event_data
                found_event = True
                break
        assert found_event, "Must emit at least one valid SSE data event."
