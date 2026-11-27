"""
tests/unit/test_phase09_interactive_workspace.py

Comprehensive unit tests for Phase 09 Interactive 3D Workspace endpoints:
- Asset revisions and history tracking
- Real geometric mesh diagnostics via trimesh
- Non-destructive geometry editing and deletion of unwanted geometry
- Surface-level provenance attribution for manual edits (AGENTS.md Rule 4)
- Restoration of original reconstructed mesh geometry
"""

import io
import uuid
import pytest
import trimesh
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


def create_sample_mesh_asset(project_id: str) -> tuple[str, int, int]:
    """Creates a real watertight cube GLB mesh using trimesh."""
    mesh = trimesh.creation.box(extents=(0.2, 0.2, 0.2))  # 20cm cube
    glb_data = mesh.export(file_type="glb")
    v_count = len(mesh.vertices)
    f_count = len(mesh.faces)

    storage_key = storage_service.upload_file(
        data=glb_data,
        bucket="objectforge-artifacts",
        object_name=f"projects/{project_id}/assets/cube_mesh.glb",
        content_type="model/gltf-binary",
    )

    db = TestingSessionLocal()
    try:
        asset = Asset(
            id=str(uuid.uuid4()),
            project_id=project_id,
            format="GLB",
            storage_path=storage_key,
            vertex_count=v_count,
            face_count=f_count,
            file_size_bytes=len(glb_data),
            lod_level=0,
            is_primary=True,
            metadata_json={"model_name": "cube_mesh.glb"},
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)
        asset_id = asset.id

        prov = ProvenanceRecord(
            id=str(uuid.uuid4()),
            asset_id=asset_id,
            observed_ratio=0.90,
            ai_estimated_ratio=0.10,
            provenance_metadata_json={"source": "photogrammetry_reconstruction"},
        )
        db.add(prov)
        db.commit()
        return asset_id, v_count, f_count
    finally:
        db.close()


def test_get_mesh_diagnostics(client: TestClient):
    """Test computing watertightness, non-manifold edges, volume, and bounding box."""
    headers = register_and_login(client, "diagnostics_user@objectforge.ai")
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Diagnostics Project"})
    project_id = proj_res.json()["id"]

    asset_id, _, _ = create_sample_mesh_asset(project_id)

    res = client.get(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/diagnostics",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["asset_id"] == asset_id
    assert data["is_watertight"] is True
    assert data["is_winding_consistent"] is True
    assert data["non_manifold_edges_count"] == 0
    assert data["degenerate_faces_count"] == 0
    assert data["euler_characteristic"] == 2
    assert data["surface_area_cm2"] > 0
    assert data["volume_cm3"] > 0
    assert "width" in data["bounding_box_dimensions_cm"]
    assert "height" in data["bounding_box_dimensions_cm"]
    assert "depth" in data["bounding_box_dimensions_cm"]


def test_create_and_list_revisions(client: TestClient):
    """Test saving non-destructive revisions, transforms, materials, and manual edit attribution."""
    headers = register_and_login(client, "revision_user@objectforge.ai")
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Revisions Project"})
    project_id = proj_res.json()["id"]

    asset_id, orig_v, orig_f = create_sample_mesh_asset(project_id)

    # 1. Create revision
    rev_payload = {
        "name": "Adjusted Transforms & Roughness",
        "transforms": {"posX": 0.5, "posY": 1.2, "posZ": -0.3, "rotY": 45.0, "scaleX": 1.1},
        "material_overrides": {"roughness": 0.35, "metallic": 0.8, "baseColor": "#7C3AED"},
        "manually_edited_ratio": 0.12,
    }
    create_res = client.post(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/revisions",
        headers=headers,
        json=rev_payload,
    )
    assert create_res.status_code == 200, create_res.text
    rev_data = create_res.json()
    assert rev_data["asset_id"] == asset_id
    assert rev_data["revision_number"] == 1
    assert rev_data["name"] == "Adjusted Transforms & Roughness"
    assert rev_data["transforms"]["posX"] == 0.5
    assert rev_data["material_overrides"]["baseColor"] == "#7C3AED"
    assert rev_data["manually_edited_ratio"] == 0.12

    # 2. List revisions
    list_res = client.get(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/revisions",
        headers=headers,
    )
    assert list_res.status_code == 200
    revs = list_res.json()
    assert len(revs) == 1
    assert revs[0]["revision_id"] == rev_data["revision_id"]

    # 3. Check updated provenance reflecting manual editing
    prov_res = client.get(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/provenance",
        headers=headers,
    )
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["manually_edited_ratio"] == 0.12
    assert prov_data["percentage_manually_edited"] == 12.0


def test_geometry_editing_and_provenance(client: TestClient):
    """Test real geometry operations via trimesh and manual edit provenance attribution."""
    headers = register_and_login(client, "geometry_user@objectforge.ai")
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Geometry Project"})
    project_id = proj_res.json()["id"]

    asset_id, orig_v, orig_f = create_sample_mesh_asset(project_id)

    # Delete 2 faces (simulating unwanted pedestal or floating artifact removal)
    edit_payload = {
        "operation": "delete_faces",
        "face_indices": [0, 1],
    }
    edit_res = client.put(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/geometry",
        headers=headers,
        json=edit_payload,
    )
    assert edit_res.status_code == 200, edit_res.text
    edited_asset = edit_res.json()
    assert edited_asset["face_count"] == orig_f - 2

    # Verify provenance attribution was updated
    prov_res = client.get(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/provenance",
        headers=headers,
    )
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["manually_edited_ratio"] > 0.0
    assert prov_data["percentage_manually_edited"] > 0.0


def test_restore_original_geometry(client: TestClient):
    """Test non-destructive restoration of original reconstructed geometry and provenance."""
    headers = register_and_login(client, "restore_user@objectforge.ai")
    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Restore Project"})
    project_id = proj_res.json()["id"]

    asset_id, orig_v, orig_f = create_sample_mesh_asset(project_id)

    # 1. Apply face deletion
    client.put(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/geometry",
        headers=headers,
        json={"operation": "delete_faces", "face_indices": [0, 1, 2, 3]},
    )

    # 2. Call restore endpoint
    restore_res = client.post(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/restore",
        headers=headers,
    )
    assert restore_res.status_code == 200, restore_res.text
    restored_asset = restore_res.json()
    assert restored_asset["face_count"] == orig_f
    assert restored_asset["vertex_count"] == orig_v

    # 3. Verify provenance reset
    prov_res = client.get(
        f"/api/v1/projects/{project_id}/assets/{asset_id}/provenance",
        headers=headers,
    )
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert prov_data["percentage_manually_edited"] == 0.0
