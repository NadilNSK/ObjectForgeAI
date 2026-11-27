"""
tests/unit/test_api_analysis_and_vision.py

Unit tests for evidence quality analysis, object recognition,
sub-component decomposition, and automated segmentation.
"""

import io
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import numpy as np
import cv2

from apps.api.db.models import Base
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


def register_and_login(client: TestClient, email: str = "vision_dev@objectforge.ai") -> tuple[str, dict]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Vision Engineer"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    return token, {"Authorization": f"Bearer {token}"}


def create_sample_png() -> bytes:
    """Creates a sample 100x100 synthetic test image."""
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    cv2.circle(img, (50, 50), 30, (255, 200, 50), -1)  # yellow circle
    cv2.rectangle(img, (20, 20), (80, 80), (50, 150, 255), 2)
    _, png = cv2.imencode(".png", img)
    return png.tobytes()


def test_evidence_quality_analysis_empty_and_populated(client: TestClient):
    """Test /evidence/analyze with empty project and with uploaded image."""
    _, headers = register_and_login(client)

    # 1. Create project
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Analysis Test Project"})
    project_id = proj_res.json()["id"]

    # 2. Analyze empty project
    empty_res = client.post(f"/api/v1/projects/{project_id}/evidence/analyze", headers=headers)
    assert empty_res.status_code == 200
    empty_data = empty_res.json()
    assert empty_data["total_files"] == 0
    assert empty_data["overall_readiness"] == "UNREADY"
    assert len(empty_data["capture_guidance"]) > 0

    # 3. Upload evidence image
    sample_png = create_sample_png()
    upload_res = client.post(
        f"/api/v1/projects/{project_id}/evidence",
        headers=headers,
        files={"file": ("sample_frame.png", io.BytesIO(sample_png), "image/png")},
    )
    assert upload_res.status_code == 201

    # 4. Analyze populated project
    pop_res = client.post(f"/api/v1/projects/{project_id}/evidence/analyze", headers=headers)
    assert pop_res.status_code == 200
    pop_data = pop_res.json()
    assert pop_data["total_files"] == 1
    assert pop_data["usable_files"] == 1
    assert pop_data["average_sharpness"] > 0
    assert len(pop_data["items"]) == 1
    assert pop_data["items"][0]["resolution"] == [100, 100]


def test_object_recognition_and_components(client: TestClient):
    """Test /evidence/{evidence_id}/recognize for detection and component decomposition."""
    _, headers = register_and_login(client, "recognition@objectforge.ai")

    # Create project & upload image
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Recognition Project"})
    project_id = proj_res.json()["id"]

    sample_png = create_sample_png()
    upload_res = client.post(
        f"/api/v1/projects/{project_id}/evidence",
        headers=headers,
        files={"file": ("target_object.png", io.BytesIO(sample_png), "image/png")},
    )
    evidence_id = upload_res.json()["evidence"]["id"]

    # Run recognition
    rec_res = client.post(
        f"/api/v1/projects/{project_id}/evidence/{evidence_id}/recognize",
        headers=headers,
    )
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert rec_data["evidence_id"] == evidence_id
    assert rec_data["primary_target"] is not None
    assert len(rec_data["components"]) > 0
    assert len(rec_data["dominant_colors"]) > 0
    assert "diffuse_reflection" in rec_data["estimated_materials"]


def test_evidence_segmentation(client: TestClient):
    """Test /evidence/{evidence_id}/segment generates mask and evaluates suitability."""
    _, headers = register_and_login(client, "segmentation@objectforge.ai")

    # Create project & upload image
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Segmentation Project"})
    project_id = proj_res.json()["id"]

    sample_png = create_sample_png()
    upload_res = client.post(
        f"/api/v1/projects/{project_id}/evidence",
        headers=headers,
        files={"file": ("segmented_item.png", io.BytesIO(sample_png), "image/png")},
    )
    evidence_id = upload_res.json()["evidence"]["id"]

    # Run segmentation
    seg_res = client.post(
        f"/api/v1/projects/{project_id}/evidence/{evidence_id}/segment",
        headers=headers,
        json={"prompt": "physical object", "model": "sam2.1-t"},
    )
    assert seg_res.status_code == 200
    seg_data = seg_res.json()
    assert seg_data["evidence_id"] == evidence_id
    assert "mask" in seg_data["mask_storage_path"]
    assert seg_data["foreground_iou_estimate"] > 0.0
    assert seg_data["suitability_action"] in ("USE_ORIGINAL_IMAGE_AND_MASK", "RETAIN_BACKGROUND_FOR_REGISTRATION")
