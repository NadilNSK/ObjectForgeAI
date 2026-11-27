"""
tests/unit/test_phase06_live_camera.py

Unit tests for Phase 06 Intelligent Live Camera Capture:
- Batch upload of live captured keyframes (multipart/form-data)
- WebM video format support for turntable captures
- Error handling for invalid/empty files in batch uploads
- Project isolation and authentication on live capture endpoints
"""

import io
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from PIL import Image

from apps.api.db.models import Base, User, Project, EvidenceFile
from apps.api.db.base import get_db
from apps.api.main import app
from apps.api.core.security import create_access_token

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
        email="camera_tester@objectforge.ai",
        hashed_password="mock_hashed_pw",
        full_name="Live Camera Tester",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    project = Project(
        name="Live Camera Project",
        description="Testing WebRTC live capture and batch uploads",
        user_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # Generate synthetic in-memory image bytes
    img = Image.new("RGB", (320, 240), color=(80, 160, 240))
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


def test_batch_upload_keyframes(test_setup):
    """Verifies that multiple captured keyframes can be uploaded in one batch request."""
    client = test_setup["client"]
    token = test_setup["token"]
    proj_id = test_setup["project"].id
    jpeg_bytes = test_setup["jpeg_bytes"]
    headers = {"Authorization": f"Bearer {token}"}

    files = [
        ("files", ("keyframe_001.jpg", jpeg_bytes, "image/jpeg")),
        ("files", ("keyframe_002.jpg", jpeg_bytes, "image/jpeg")),
        ("files", ("keyframe_003.jpg", jpeg_bytes, "image/jpeg")),
    ]

    res = client.post(
        f"/api/v1/projects/{proj_id}/evidence/batch",
        headers=headers,
        files=files,
    )
    assert res.status_code == 201
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 3

    for idx, item in enumerate(data, start=1):
        assert item["project_id"] == str(proj_id)
        assert item["filename"] == f"keyframe_00{idx}.jpg"
        assert item["file_size_bytes"] == len(jpeg_bytes)
        assert item["metadata_json"]["source"] == "live_camera_capture"
        assert item["metadata_json"]["is_valid_evidence"] is True
        assert len(item["checksum_sha256"]) == 64


def test_webm_turntable_video_upload(test_setup):
    """Verifies that WebM videos recorded from browser MediaRecorder are accepted."""
    client = test_setup["client"]
    token = test_setup["token"]
    proj_id = test_setup["project"].id
    headers = {"Authorization": f"Bearer {token}"}

    # Synthetic webm bytes (header mock)
    mock_webm_bytes = b"\x1a\x45\xdf\xa3" + b"MOCK_WEBM_VIDEO_DATA_STREAM" * 64

    res = client.post(
        f"/api/v1/projects/{proj_id}/evidence",
        headers=headers,
        files={"file": ("turntable_capture.webm", mock_webm_bytes, "video/webm")},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["message"] == "Evidence file uploaded successfully"
    assert data["evidence"]["filename"] == "turntable_capture.webm"
    assert data["evidence"]["file_type"] == "video"
    assert data["evidence"]["file_size_bytes"] == len(mock_webm_bytes)


def test_batch_upload_skips_invalid_extensions(test_setup):
    """Verifies that non-allowed file extensions in batch upload are safely skipped."""
    client = test_setup["client"]
    token = test_setup["token"]
    proj_id = test_setup["project"].id
    jpeg_bytes = test_setup["jpeg_bytes"]
    headers = {"Authorization": f"Bearer {token}"}

    files = [
        ("files", ("valid_frame.jpg", jpeg_bytes, "image/jpeg")),
        ("files", ("malicious.exe", b"MZ_MOCK_EXECUTABLE", "application/x-msdownload")),
        ("files", ("empty.jpg", b"", "image/jpeg")),
    ]

    res = client.post(
        f"/api/v1/projects/{proj_id}/evidence/batch",
        headers=headers,
        files=files,
    )
    assert res.status_code == 201
    data = res.json()
    assert len(data) == 1
    assert data[0]["filename"] == "valid_frame.jpg"


def test_batch_upload_unauthorized(test_setup):
    """Verifies that unauthenticated batch uploads are rejected."""
    client = test_setup["client"]
    proj_id = test_setup["project"].id
    jpeg_bytes = test_setup["jpeg_bytes"]

    files = [("files", ("keyframe.jpg", jpeg_bytes, "image/jpeg"))]

    res = client.post(
        f"/api/v1/projects/{proj_id}/evidence/batch",
        files=files,
    )
    assert res.status_code == 401
