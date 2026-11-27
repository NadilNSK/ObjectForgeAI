"""
tests/integration/test_end_to_end_reconstruction_worker.py

Full end-to-end integration test validating the complete ObjectForge AI workflow:
User Registration -> Project Creation -> Evidence Upload -> Quality Analysis ->
Object Recognition -> Segmentation -> Reconstruction Job Submission ->
Celery Worker Execution -> Asset Packaging in MinIO -> Authorized 3D Asset Download.
"""

import io
import uuid
import pytest
from starlette.testclient import TestClient
import numpy as np
import cv2

from apps.api.main import app
from apps.api.db.base import engine, SessionLocal
from apps.api.db.models import Base, Project, ReconstructionJob, Asset, ProvenanceRecord
from apps.worker.tasks.reconstruction import run_reconstruction_pipeline


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def generate_test_photograph() -> bytes:
    """Generates a real test photograph simulating an industrial mechanical part."""
    img = np.full((120, 120, 3), 40, dtype=np.uint8)  # dark background
    cv2.circle(img, (60, 60), 40, (180, 180, 190), -1)  # metallic cylindrical hub
    cv2.circle(img, (60, 60), 15, (20, 20, 25), -1)   # center bore hole
    _, png = cv2.imencode(".png", img)
    return png.tobytes()


def test_full_pipeline_from_upload_to_downloadable_3d_asset(client: TestClient):
    """
    Complete end-to-end integration test verifying actual reconstruction execution,
    MinIO asset storage, provenance attribution, and binary asset retrieval.
    """
    uid = uuid.uuid4().hex[:6]
    email = f"lead_architect_{uid}@objectforge.ai"
    password = "ProductionPassword2026!"

    # 1. Register & Authenticate
    client.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": "Lead Architect"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create Project
    proj_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": f"Flange Digital Twin {uid}", "description": "High-fidelity photogrammetry test"},
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # 3. Upload Evidence Photo
    test_photo = generate_test_photograph()
    upload_res = client.post(
        f"/api/v1/projects/{project_id}/evidence",
        headers=headers,
        files={"file": (f"flange_view_{uid}.png", io.BytesIO(test_photo), "image/png")},
    )
    assert upload_res.status_code == 201
    evidence_id = upload_res.json()["evidence"]["id"]

    # 4. Quality Analysis
    analysis_res = client.post(f"/api/v1/projects/{project_id}/evidence/analyze", headers=headers)
    assert analysis_res.status_code == 200
    assert analysis_res.json()["total_files"] == 1
    assert analysis_res.json()["usable_files"] == 1

    # 5. Object Recognition
    rec_res = client.post(f"/api/v1/projects/{project_id}/evidence/{evidence_id}/recognize", headers=headers)
    assert rec_res.status_code == 200
    assert rec_res.json()["primary_target"] is not None

    # 6. Foreground Segmentation
    seg_res = client.post(f"/api/v1/projects/{project_id}/evidence/{evidence_id}/segment", headers=headers)
    assert seg_res.status_code == 200
    assert seg_res.json()["mask_storage_path"] is not None

    # 7. Submit Reconstruction Job (Hybrid mode with explicit consent)
    job_submit_res = client.post(
        f"/api/v1/projects/{project_id}/jobs",
        headers=headers,
        json={
            "mode": "hybrid",
            "consent_approximate_completion": True,
            "config": {"profile": "FAST_LOW_VRAM", "dry_run": False},
        },
    )
    assert job_submit_res.status_code == 202
    job_id = job_submit_res.json()["id"]

    # 8. Execute Reconstruction Worker Task Directly
    worker_result = run_reconstruction_pipeline(
        job_id=job_id,
        project_id=project_id,
        mode="hybrid",
        config={"profile": "FAST_LOW_VRAM", "consent_approximate_completion": True},
    )
    assert worker_result["status"] == "completed"
    assert worker_result["progress_pct"] == 100.0

    # 9. Verify Job Completed in Database via API
    job_status_res = client.get(f"/api/v1/projects/{project_id}/jobs/{job_id}", headers=headers)
    assert job_status_res.status_code == 200
    job_data = job_status_res.json()
    assert job_data["status"] == "completed"
    assert job_data["progress_pct"] == 100.0
    assert job_data["current_stage"] == "finalized"

    # 10. List Generated Assets
    assets_res = client.get(f"/api/v1/projects/{project_id}/assets", headers=headers)
    assert assets_res.status_code == 200
    assets = assets_res.json()
    assert len(assets) >= 1

    primary_asset = next(a for a in assets if a["format"] == "GLB")
    assert primary_asset["vertex_count"] > 0
    assert primary_asset["face_count"] > 0
    assert primary_asset["file_size_bytes"] > 0
    asset_id = primary_asset["id"]

    # 11. Verify Provenance Record
    prov_res = client.get(f"/api/v1/projects/{project_id}/assets/{asset_id}/provenance", headers=headers)
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["observed_ratio"] > 0.0
    assert prov_data["ai_estimated_ratio"] > 0.0
    assert prov_data["percentage_evidence_observed"] + prov_data["percentage_ai_estimated"] == 100.0

    # 12. Download Reconstructed 3D GLB Binary Asset
    dl_res = client.get(f"/api/v1/projects/{project_id}/assets/{asset_id}/download", headers=headers)
    assert dl_res.status_code == 200
    assert len(dl_res.content) > 100
    # Verify glTF binary magic header (ASCII: 'glTF')
    assert dl_res.content[:4] == b"glTF"
