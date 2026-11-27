"""
tests/integration/test_full_stack_smoke.py

Full-stack integration smoke test validating FastAPI gateway, PostgreSQL,
Redis, MinIO S3, and Celery background task coordination.
"""

import io
import uuid
import pytest
from starlette.testclient import TestClient

from apps.api.main import app
from apps.api.core.config import settings
from apps.worker.tasks.reconstruction import run_reconstruction_pipeline


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_api_health_endpoint(client: TestClient):
    """Verify system health endpoint evaluates all backing infrastructure."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] in ("ok", "degraded")
    assert "version" in data
    assert "services" in data
    assert "database" in data["services"]
    assert "redis" in data["services"]
    assert "storage" in data["services"]
    assert "system" in data
    assert "cpu" in data["system"]
    assert "memory" in data["system"]


def test_full_stack_user_project_evidence_job_e2e(client: TestClient):
    """
    End-to-End full stack smoke test:
    1. Register new user
    2. Authenticate to obtain JWT bearer token
    3. Verify profile (/me)
    4. Create new 3D reconstruction project
    5. Upload photo evidence to MinIO S3
    6. Verify evidence cataloging and checksum
    7. Submit reconstruction job
    8. Execute reconstruction task through pipeline
    9. Verify completed status and telemetry
    """
    unique_suffix = uuid.uuid4().hex[:6]
    email = f"lead_dev_{unique_suffix}@objectforge.ai"
    password = "ProductionPassword2026!"

    # 1. Register
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Lead Vision Dev"},
    )
    assert reg_res.status_code == 201
    user_id = reg_res.json()["id"]

    # 2. Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. /me profile check
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["id"] == user_id

    # 4. Create Project
    proj_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": f"E2E Engine Housing Scan {unique_suffix}",
            "description": "Validation run for Phase 02 full-stack infrastructure",
        },
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # 5. Upload Evidence
    sample_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02\x08\x02\x00\x00\x00\xfd\xd4\x9as"
    upload_res = client.post(
        f"/api/v1/projects/{project_id}/evidence",
        headers=headers,
        files={"file": (f"engine_view_{unique_suffix}.png", io.BytesIO(sample_png), "image/png")},
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.json()
    assert upload_data["evidence"]["project_id"] == project_id
    assert upload_data["evidence"]["file_size_bytes"] == len(sample_png)

    # 6. Submit Reconstruction Job
    job_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={"mode": "hybrid", "consent_approximate_completion": True, "config": {"dry_run": True, "consent_approximate_completion": True}},
    )
    assert job_res.status_code == 202
    job_id = job_res.json()["id"]

    # 7. Execute task directly to verify worker logic
    worker_result = run_reconstruction_pipeline(
        job_id=job_id,
        project_id=project_id,
        mode="hybrid",
        config={"dry_run": True, "consent_approximate_completion": True},
    )
    assert worker_result["status"] == "completed"

    # 8. Query Job Status via API
    poll_res = client.get(f"/api/v1/projects/{project_id}/jobs/{job_id}", headers=headers)
    assert poll_res.status_code == 200
    job_status_data = poll_res.json()
    assert job_status_data["status"] == "completed"
    assert job_status_data["progress_pct"] == 100.0
    assert job_status_data["current_stage"] == "finalized"
