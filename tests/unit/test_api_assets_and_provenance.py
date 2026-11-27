"""
tests/unit/test_api_assets_and_provenance.py

Unit tests for 3D asset cataloging, authorized binary file downloads,
strict ownership isolation, and geometric surface provenance inspection.
"""

import uuid
import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.db.models import Base, Project, Asset, ProvenanceRecord
from apps.api.db.base import get_db
from apps.api.services.storage_service import storage_service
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


def register_and_login(client: TestClient, email: str) -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


def test_asset_listing_and_provenance(client: TestClient):
    """Test asset listing, detail retrieval, and provenance attribution."""
    headers = register_and_login(client, "asset_owner@objectforge.ai")

    # 1. Create project
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Asset Catalog Test"})
    project_id = proj_res.json()["id"]

    # 2. Seed asset in test DB
    db = TestingSessionLocal()
    try:
        dummy_glb = b"glTF\x02\x00\x00\x00\x14\x00\x00\x00JSON{}"
        storage_key = storage_service.upload_file(
            data=dummy_glb,
            bucket="objectforge-artifacts",
            object_name=f"projects/{project_id}/assets/test_mesh.glb",
            content_type="model/gltf-binary",
        )

        asset = Asset(
            id=str(uuid.uuid4()),
            project_id=project_id,
            format="GLB",
            storage_path=storage_key,
            vertex_count=5420,
            face_count=10840,
            file_size_bytes=len(dummy_glb),
            lod_level=0,
            is_primary=True,
            metadata_json={"model_name": "test_mesh.glb"},
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)
        asset_id = asset.id

        prov = ProvenanceRecord(
            id=str(uuid.uuid4()),
            asset_id=asset_id,
            observed_ratio=0.85,
            ai_estimated_ratio=0.15,
            provenance_metadata_json={"method": "photogrammetry_prior_fusion"},
        )
        db.add(prov)
        db.commit()
    finally:
        db.close()

    # 3. List assets
    list_res = client.get(f"/api/v1/projects/{project_id}/assets", headers=headers)
    assert list_res.status_code == 200
    assets = list_res.json()
    assert len(assets) == 1
    assert assets[0]["id"] == asset_id
    assert assets[0]["vertex_count"] == 5420

    # 4. Get asset details
    get_res = client.get(f"/api/v1/projects/{project_id}/assets/{asset_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == asset_id

    # 5. Get provenance record
    prov_res = client.get(f"/api/v1/projects/{project_id}/assets/{asset_id}/provenance", headers=headers)
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["asset_id"] == asset_id
    assert prov_data["observed_ratio"] == 0.85
    assert prov_data["ai_estimated_ratio"] == 0.15
    assert prov_data["percentage_evidence_observed"] == 85.0
    assert prov_data["percentage_ai_estimated"] == 15.0

    # 6. Authorized download
    dl_res = client.get(f"/api/v1/projects/{project_id}/assets/{asset_id}/download", headers=headers)
    assert dl_res.status_code == 200
    assert dl_res.content == dummy_glb
    assert "attachment" in dl_res.headers.get("Content-Disposition", "")


def test_asset_download_unauthorized_rejection(client: TestClient):
    """
    CRITICAL SECURITY TEST:
    Verify that User B cannot download User A's 3D asset (MUST return 403 Forbidden).
    """
    headers_a = register_and_login(client, "user_alpha@objectforge.ai")
    headers_b = register_and_login(client, "user_beta@objectforge.ai")

    # User A creates project & asset
    proj_res = client.post("/api/v1/projects", headers=headers_a, json={"name": "Alpha Confidential Project"})
    project_id = proj_res.json()["id"]

    db = TestingSessionLocal()
    try:
        storage_key = storage_service.upload_file(
            data=b"glTF\x02\x00\x00\x00\x14\x00\x00\x00JSON{}",
            bucket="objectforge-artifacts",
            object_name=f"projects/{project_id}/assets/alpha.glb",
        )
        asset = Asset(
            id=str(uuid.uuid4()),
            project_id=project_id,
            format="GLB",
            storage_path=storage_key,
            vertex_count=100,
            face_count=200,
            file_size_bytes=32,
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)
        asset_id = asset.id
    finally:
        db.close()

    # User B attempts to download User A's asset -> 403 Forbidden
    dl_b_res = client.get(f"/api/v1/projects/{project_id}/assets/{asset_id}/download", headers=headers_b)
    assert dl_b_res.status_code == 403
    assert "access denied" in dl_b_res.json()["detail"].lower()
