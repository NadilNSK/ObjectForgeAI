"""
tests/unit/test_phase05_evidence_guidance.py

Unit tests for Phase 05 Intelligent Capture and Evidence Guidance:
- Capture Guidance endpoint (Quick AI, Accurate Scan, Professional)
- Angular Viewing Coverage & gap detection
- User review and manual target object correction
"""

import io
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from PIL import Image
import numpy as np

from apps.api.db.models import Base, User, Project, EvidenceFile
from apps.api.db.base import get_db
from apps.api.main import app
from apps.api.core.security import create_access_token
from apps.api.services.storage_service import storage_service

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
    """Creates authenticated user, project, and mock evidence files for testing."""
    db = TestingSessionLocal()
    user = User(
        email="capture_engineer@objectforge.ai",
        hashed_password="mock_hashed_pw",
        full_name="Capture Engineer",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    project = Project(
        name="Phase 05 Capture Project",
        description="Testing capture guidance, coverage, and review",
        user_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # Generate synthetic in-memory image bytes
    img = Image.new("RGB", (400, 400), color=(120, 150, 180))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    jpeg_bytes = buf.getvalue()

    token = create_access_token(subject=user.id, data={"sub": user.id})
    db.close()

    return {
        "user": user,
        "project": project,
        "token": token,
        "client": client,
        "jpeg_bytes": jpeg_bytes,
    }


def test_capture_guidance_profiles(test_setup):
    """Verifies Quick AI, Accurate Scan, and Professional profile guidance parameters."""
    client = test_setup["client"]
    token = test_setup["token"]
    proj_id = test_setup["project"].id

    headers = {"Authorization": f"Bearer {token}"}

    # Test Quick profile
    res_quick = client.get(
        f"/api/v1/projects/{proj_id}/evidence/guidance?profile=quick&category=tools",
        headers=headers,
    )
    assert res_quick.status_code == 200
    data_quick = res_quick.json()
    assert data_quick["profile"] == "quick"
    assert data_quick["elevation_rings"] == 1
    assert len(data_quick["sequential_steps"]) >= 3
    assert len(data_quick["difficult_material_warnings"]) >= 1

    # Test Accurate profile
    res_acc = client.get(
        f"/api/v1/projects/{proj_id}/evidence/guidance?profile=accurate&category=industrial_parts",
        headers=headers,
    )
    assert res_acc.status_code == 200
    data_acc = res_acc.json()
    assert data_acc["profile"] == "accurate"
    assert data_acc["elevation_rings"] == 2
    assert data_acc["min_photos"] > data_quick["min_photos"]

    # Test Professional profile
    res_prof = client.get(
        f"/api/v1/projects/{proj_id}/evidence/guidance?profile=professional&category=statue",
        headers=headers,
    )
    assert res_prof.status_code == 200
    data_prof = res_prof.json()
    assert data_prof["profile"] == "professional"
    assert data_prof["elevation_rings"] >= 3
    assert data_prof["min_photos"] >= 45


def test_viewing_coverage_endpoint(test_setup):
    """Verifies viewing dome coverage calculation and gap detection."""
    client = test_setup["client"]
    token = test_setup["token"]
    proj_id = test_setup["project"].id

    headers = {"Authorization": f"Bearer {token}"}

    res = client.get(
        f"/api/v1/projects/{proj_id}/evidence/coverage",
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert "coverage_percent" in data
    assert "azimuth_sectors" in data
    assert len(data["azimuth_sectors"]) == 4
    assert "elevation_rings" in data
    assert "detected_gaps" in data
    assert "recommended_next_views" in data


def test_target_object_review_and_manual_correction(test_setup):
    """Verifies that user can review, manually correct, and persist detected target label."""
    client = test_setup["client"]
    token = test_setup["token"]
    proj_id = test_setup["project"].id
    jpeg_bytes = test_setup["jpeg_bytes"]

    # Upload real evidence file first
    headers = {"Authorization": f"Bearer {token}"}
    files = {"file": ("flashlight_view1.jpg", io.BytesIO(jpeg_bytes), "image/jpeg")}
    upload_res = client.post(
        f"/api/v1/projects/{proj_id}/evidence",
        headers=headers,
        files=files,
    )
    assert upload_res.status_code in (200, 201)
    ev_id = upload_res.json()["evidence"]["id"]

    # Initial recognition proposal
    rec_res = client.post(
        f"/api/v1/projects/{proj_id}/evidence/{ev_id}/recognize",
        headers=headers,
    )
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    assert rec_data["primary_target"] is not None

    # User manually corrects the detected target
    correction_payload = {
        "label": "Tactical Aluminium Flashlight",
        "category": "TOOLS",
        "bbox": [0.15, 0.20, 0.85, 0.80],
        "notes": "Machined knurled grip with matte black anodized surface",
    }
    update_res = client.put(
        f"/api/v1/projects/{proj_id}/evidence/{ev_id}/target",
        headers=headers,
        json=correction_payload,
    )
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["primary_target"]["label"] == "Tactical Aluminium Flashlight"
    assert updated_data["primary_target"]["confidence"] == 1.0
    assert updated_data["primary_target"]["attributes"]["is_user_confirmed"] is True
    assert updated_data["primary_target"]["attributes"]["category"] == "TOOLS"
