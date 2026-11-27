"""
tests/unit/test_api_evidence_and_jobs.py

Unit tests for evidence file upload, cataloging, and reconstruction job submission.
"""

import io
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.db.models import Base, Project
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


def register_and_login(client: TestClient, email: str, password: str = "Password123!") -> str:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": email.split("@")[0]},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return login_res.json()["access_token"]


def test_evidence_upload_and_listing(client: TestClient):
    """Test uploading an image file to a project's evidence repository."""
    token = register_and_login(client, "photogrammetry@objectforge.ai")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create project
    proj_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Ceramic Mug Multi-View"},
    )
    project_id = proj_res.json()["id"]

    # 2. Upload dummy evidence image
    fake_image_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    upload_res = client.post(
        f"/api/v1/projects/{project_id}/evidence",
        headers=headers,
        files={"file": ("frame_001.png", io.BytesIO(fake_image_bytes), "image/png")},
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.json()
    assert upload_data["message"] == "Evidence file uploaded successfully"
    evidence_item = upload_data["evidence"]
    assert evidence_item["filename"] == "frame_001.png"
    assert evidence_item["file_type"] == "image"
    assert evidence_item["file_size_bytes"] == len(fake_image_bytes)
    assert evidence_item["checksum"] is not None

    # 3. List evidence for project
    list_res = client.get(f"/api/v1/projects/{project_id}/evidence", headers=headers)
    assert list_res.status_code == 200
    evidence_list = list_res.json()
    assert len(evidence_list) == 1
    assert evidence_list[0]["id"] == evidence_item["id"]


def test_reconstruction_job_submission_and_status(client: TestClient):
    """Test submitting and polling a reconstruction job."""
    token = register_and_login(client, "builder@objectforge.ai")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create project
    proj_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Propeller Blade"},
    )
    project_id = proj_res.json()["id"]

    # 2. Submit reconstruction job
    job_submit_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={
            "mode": "hybrid",
            "consent_approximate_completion": True,
            "config": {"max_keyframes": 16, "dry_run": True, "consent_approximate_completion": True},
        },
    )
    assert job_submit_res.status_code == 202
    job_data = job_submit_res.json()
    job_id = job_data["id"]
    assert job_data["mode"] == "hybrid"
    assert job_data["status"] == "pending"

    # 3. Query job status
    status_res = client.get(
        f"/api/v1/projects/{project_id}/jobs/{job_id}",
        headers=headers,
    )
    assert status_res.status_code == 200
    assert status_res.json()["id"] == job_id
    assert status_res.json()["project_id"] == project_id

    # 4. List jobs for project
    list_jobs_res = client.get(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
    )
    assert list_jobs_res.status_code == 200
    assert len(list_jobs_res.json()) >= 1
