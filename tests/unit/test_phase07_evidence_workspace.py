"""
tests/unit/test_phase07_evidence_workspace.py

Unit tests for Phase 07 Intelligent Evidence Management Workspace:
- MetadataService extraction (EXIF, camera intrinsics, sharpness, perceptual dHash)
- Cross-evidence consistency, duplicate detection, and reconstruction readiness scoring
- Single & batch evidence uploads with extracted metadata
- Detailed metadata inspection endpoint (GET /evidence/{id}/metadata)
- Single & batch deletion endpoints with storage cleanup (DELETE /evidence/{id}, POST /evidence/batch-delete)
- Interactive segmentation mask editing (POST /evidence/{id}/mask/edit)
"""

import io
import uuid
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from PIL import Image, ExifTags
import numpy as np
import cv2

from apps.api.db.models import Base, User, Project, EvidenceFile
from apps.api.db.base import get_db
from apps.api.main import app
from apps.api.core.security import create_access_token
from apps.api.services.metadata_service import metadata_service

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


@pytest.fixture
def test_setup(client):
    """Creates authenticated user and project for testing."""
    db = TestingSessionLocal()
    user = User(
        email="workspace_tester@objectforge.ai",
        hashed_password="mock_hashed_pw",
        full_name="Workspace Tester",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    project = Project(
        name="Ceramic Mug Workspace Project",
        description="Phase 07 Evidence Workspace Evaluation",
        user_id=str(user.id),
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    token = create_access_token(data={"sub": str(user.id)})
    headers = {"Authorization": f"Bearer {token}"}

    yield {
        "user": user,
        "project": project,
        "headers": headers,
    }
    db.close()


def create_synthetic_image_bytes(width=640, height=480, pattern="circles"):
    """Creates synthetic image bytes with edge variation for testing."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    if pattern == "circles":
        cv2.circle(img, (width // 2, height // 2), min(width, height) // 4, (200, 200, 200), -1)
        cv2.rectangle(img, (50, 50), (150, 150), (100, 255, 100), 2)
    elif pattern == "blank":
        img.fill(128)
    elif pattern == "bright":
        img.fill(250)
    pil_img = Image.fromarray(img)
    buf = io.BytesIO()
    pil_img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


class TestPhase07MetadataService:
    def test_extract_image_metadata_basic(self):
        """Verify image properties, dimensions, and photometric diagnostics."""
        img_bytes = create_synthetic_image_bytes(width=800, height=600, pattern="circles")
        meta = metadata_service.extract_image_metadata(img_bytes, "test_shot.jpg")

        assert meta["width"] == 800
        assert meta["height"] == 600
        assert meta["megapixels"] == 0.48
        assert meta["format"] == "jpg"
        assert not meta["is_video"]

        # Quality diagnostics
        quality = meta["quality"]
        assert "sharpness_laplacian_var" in quality
        assert quality["sharpness_laplacian_var"] > 0
        assert "mean_brightness" in quality
        assert "perceptual_hash_dhash" in quality
        assert len(quality["perceptual_hash_dhash"]) == 16

        # Intrinsics
        intrinsics = meta["camera_intrinsics"]
        assert intrinsics["fx_px"] > 0
        assert intrinsics["cx_px"] == 400.0
        assert intrinsics["cy_px"] == 300.0
        assert 30.0 <= intrinsics["fov_degrees"] <= 120.0

    def test_perceptual_duplicate_and_hamming_distance(self):
        """Test 64-bit dHash computation and duplicate detection."""
        img1 = create_synthetic_image_bytes(pattern="circles")
        # Identical image
        img2 = create_synthetic_image_bytes(pattern="circles")

        meta1 = metadata_service.extract_image_metadata(img1, "img1.jpg")
        meta2 = metadata_service.extract_image_metadata(img2, "img2.jpg")

        h1 = meta1["quality"]["perceptual_hash_dhash"]
        h2 = meta2["quality"]["perceptual_hash_dhash"]

        dist = metadata_service.hamming_distance(h1, h2)
        assert dist == 0  # Identical images must have distance 0

    def test_cross_evidence_analysis(self):
        """Test sequential overlap, duplicate detection, and readiness score."""
        img1 = create_synthetic_image_bytes(pattern="circles")
        meta1 = metadata_service.extract_image_metadata(img1, "shot_01.jpg")
        meta2 = metadata_service.extract_image_metadata(img1, "shot_02.jpg")  # duplicate of shot 1

        items = [
            {"id": "ev-1", "filename": "shot_01.jpg", "file_type": "image", "metadata_json": meta1},
            {"id": "ev-2", "filename": "shot_02.jpg", "file_type": "image", "metadata_json": meta2},
        ]

        analysis = metadata_service.analyze_cross_evidence(items)
        assert analysis["total_items"] == 2
        assert len(analysis["duplicates"]) >= 1
        assert analysis["duplicates"][0]["evidence_id_1"] == "ev-1"
        assert analysis["duplicates"][0]["evidence_id_2"] == "ev-2"
        assert 0.0 <= analysis["readiness_score"] <= 100.0
        assert len(analysis["recommendations"]) > 0


class TestPhase07EvidenceEndpoints:
    def test_upload_and_inspect_metadata(self, client, test_setup):
        """Upload evidence file, then verify metadata inspection endpoint."""
        project_id = str(test_setup["project"].id)
        headers = test_setup["headers"]

        img_bytes = create_synthetic_image_bytes(width=640, height=480)
        upload_res = client.post(
            f"/api/v1/projects/{project_id}/evidence",
            headers=headers,
            files={"file": ("orbit_001.jpg", io.BytesIO(img_bytes), "image/jpeg")},
        )
        assert upload_res.status_code == 201
        evidence_id = upload_res.json()["evidence"]["id"]

        # Inspect detailed metadata
        meta_res = client.get(
            f"/api/v1/projects/{project_id}/evidence/{evidence_id}/metadata",
            headers=headers,
        )
        assert meta_res.status_code == 200
        data = meta_res.json()
        assert data["evidence_id"] == evidence_id
        assert data["filename"] == "orbit_001.jpg"
        assert data["quality"] is not None
        assert data["camera_intrinsics"] is not None
        assert data["download_url"] is not None

    def test_batch_upload_and_consistency(self, client, test_setup):
        """Batch upload multiple images and verify cross-evidence consistency endpoint."""
        project_id = str(test_setup["project"].id)
        headers = test_setup["headers"]

        img1 = create_synthetic_image_bytes(pattern="circles")
        img2 = create_synthetic_image_bytes(pattern="circles")
        img3 = create_synthetic_image_bytes(pattern="blank")

        batch_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/batch",
            headers=headers,
            files=[
                ("files", ("keyframe_1.jpg", io.BytesIO(img1), "image/jpeg")),
                ("files", ("keyframe_2.jpg", io.BytesIO(img2), "image/jpeg")),
                ("files", ("keyframe_3.jpg", io.BytesIO(img3), "image/jpeg")),
            ],
        )
        assert batch_res.status_code == 201
        items = batch_res.json()
        assert len(items) == 3

        # Call consistency endpoint
        cons_res = client.get(
            f"/api/v1/projects/{project_id}/evidence/consistency",
            headers=headers,
        )
        assert cons_res.status_code == 200
        cons_data = cons_res.json()
        assert cons_data["total_items"] == 3
        assert "readiness_score" in cons_data
        assert "overlap_analysis" in cons_data
        assert "recommendations" in cons_data

    def test_single_and_batch_deletion(self, client, test_setup):
        """Test deleting a single item and batch deleting multiple items."""
        project_id = str(test_setup["project"].id)
        headers = test_setup["headers"]

        img1 = create_synthetic_image_bytes()
        batch_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/batch",
            headers=headers,
            files=[
                ("files", ("del_1.jpg", io.BytesIO(img1), "image/jpeg")),
                ("files", ("del_2.jpg", io.BytesIO(img1), "image/jpeg")),
                ("files", ("del_3.jpg", io.BytesIO(img1), "image/jpeg")),
            ],
        )
        assert batch_res.status_code == 201
        items = batch_res.json()
        assert len(items) == 3

        # 1. Single delete
        del_1_id = items[0]["id"]
        res_del = client.delete(
            f"/api/v1/projects/{project_id}/evidence/{del_1_id}",
            headers=headers,
        )
        assert res_del.status_code == 200

        # Verify only 2 remaining
        list_res = client.get(f"/api/v1/projects/{project_id}/evidence", headers=headers)
        assert len(list_res.json()) == 2

        # 2. Batch delete
        remaining_ids = [items[1]["id"], items[2]["id"]]
        batch_del_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/batch-delete",
            headers=headers,
            json={"evidence_ids": remaining_ids},
        )
        assert batch_del_res.status_code == 200
        del_data = batch_del_res.json()
        assert del_data["deleted_count"] == 2

        # Verify 0 remaining
        final_list = client.get(f"/api/v1/projects/{project_id}/evidence", headers=headers)
        assert len(final_list.json()) == 0

    def test_mask_editing(self, client, test_setup):
        """Test mask editing endpoint: invert, erode, dilate, clear."""
        project_id = str(test_setup["project"].id)
        headers = test_setup["headers"]

        img_bytes = create_synthetic_image_bytes()
        upload_res = client.post(
            f"/api/v1/projects/{project_id}/evidence",
            headers=headers,
            files={"file": ("mask_target.jpg", io.BytesIO(img_bytes), "image/jpeg")},
        )
        evidence_id = upload_res.json()["evidence"]["id"]

        # 1. Invert mask
        mask_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/{evidence_id}/mask/edit",
            headers=headers,
            json={"action": "invert", "kernel_size": 5},
        )
        assert mask_res.status_code == 200
        mask_data = mask_res.json()
        assert mask_data["action_applied"] == "invert"
        assert mask_data["mask_storage_path"] is not None
        assert mask_data["mask_download_url"] is not None

        # 2. Erode mask
        erode_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/{evidence_id}/mask/edit",
            headers=headers,
            json={"action": "erode", "kernel_size": 3},
        )
        assert erode_res.status_code == 200
        assert erode_res.json()["action_applied"] == "erode"

        # 3. Clear mask
        clear_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/{evidence_id}/mask/edit",
            headers=headers,
            json={"action": "clear"},
        )
        assert clear_res.status_code == 200
        assert clear_res.json()["action_applied"] == "clear"

        # 4. Invalid action
        bad_res = client.post(
            f"/api/v1/projects/{project_id}/evidence/{evidence_id}/mask/edit",
            headers=headers,
            json={"action": "invalid_magic_filter"},
        )
        assert bad_res.status_code == 400
