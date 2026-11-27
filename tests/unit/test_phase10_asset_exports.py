"""
tests/unit/test_phase10_asset_exports.py

Automated unit and integration test suite for Phase 10:
Multi-format 3D conversion, PBR ORM channel packing, LOD bundling,
Blender headless conversion (FBX, BLEND, USDZ), and export packaging.
"""

import io
import json
import os
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path
import pytest
import numpy as np
from PIL import Image
import trimesh

from apps.api.core.config import settings
from apps.api.schemas.export import (
    AssetExportRequest,
    ExportPreset,
    ExportFormat,
    CoordinateConvention,
    UnitScale,
)
from apps.api.services.exporter_service import ExporterService, exporter_service


@pytest.fixture
def sample_mesh() -> trimesh.Trimesh:
    """Creates a calibrated box mesh (0.15 x 0.22 x 0.145 m)."""
    mesh = trimesh.creation.box(extents=(0.15, 0.22, 0.145))
    return mesh


@pytest.fixture
def sample_sphere_mesh() -> trimesh.Trimesh:
    """Creates a UV icosphere mesh."""
    mesh = trimesh.creation.icosphere(subdivisions=3, radius=0.1)
    return mesh


class TestPbrOrmPacking:
    """Test suite for PBR ORM channel packing (Red: AO, Green: Roughness, Blue: Metallic)."""

    def test_orm_packing_dimensions_and_channels(self):
        service = ExporterService()
        res = 256

        # Synthetic test channels
        ao_chan = Image.new("L", (res, res), 200)       # 200/255 AO
        rough_chan = Image.new("L", (res, res), 120)    # 120/255 Roughness
        metal_chan = Image.new("L", (res, res), 30)     # 30/255 Metallic

        orm_img = service.pack_orm_texture(
            ao_image=ao_chan,
            roughness_image=rough_chan,
            metallic_image=metal_chan,
            resolution=res,
        )

        assert orm_img.size == (res, res)
        assert orm_img.mode == "RGB"

        orm_arr = np.array(orm_img)
        # Verify channel separation: R=AO, G=Roughness, B=Metallic
        assert np.all(orm_arr[:, :, 0] == 200)
        assert np.all(orm_arr[:, :, 1] == 120)
        assert np.all(orm_arr[:, :, 2] == 30)

    def test_orm_packing_default_fallbacks(self):
        service = ExporterService()
        res = 128

        # When maps are None, test defaults: AO=255, Roughness=128, Metallic=10
        orm_img = service.pack_orm_texture(
            ao_image=None,
            roughness_image=None,
            metallic_image=None,
            resolution=res,
        )

        assert orm_img.size == (res, res)
        orm_arr = np.array(orm_img)
        assert np.all(orm_arr[:, :, 0] == 255)  # AO default = 255 (no occlusion)
        assert np.all(orm_arr[:, :, 1] == 128)  # Roughness default = 128 (0.5)
        assert np.all(orm_arr[:, :, 2] == 10)   # Metallic default = 10 (~0.04 dielectric)


class TestCoordinateAndScaleTransforms:
    """Test suite for coordinate orientation and calibrated unit conversions."""

    def test_centimeters_unit_scale(self, sample_mesh: trimesh.Trimesh):
        service = ExporterService()
        # Original extents ~0.15 x 0.22 x 0.145 meters
        transformed, scale = service.apply_transforms(
            mesh=sample_mesh,
            coordinate_system=CoordinateConvention.Y_UP,
            unit_scale=UnitScale.CENTIMETERS,
        )
        assert scale == 100.0
        extents = transformed.bounding_box.extents
        assert pytest.approx(extents[0], rel=1e-2) == 15.0
        assert pytest.approx(extents[1], rel=1e-2) == 22.0
        assert pytest.approx(extents[2], rel=1e-2) == 14.5

    def test_millimeters_unit_scale(self, sample_mesh: trimesh.Trimesh):
        service = ExporterService()
        transformed, scale = service.apply_transforms(
            mesh=sample_mesh,
            coordinate_system=CoordinateConvention.Z_UP,
            unit_scale=UnitScale.MILLIMETERS,
        )
        assert scale == 1000.0
        extents = transformed.bounding_box.extents
        # 150mm x 220mm x 145mm
        assert pytest.approx(extents[0], rel=1e-2) == 150.0

    def test_y_up_to_z_up_rotation(self, sample_mesh: trimesh.Trimesh):
        service = ExporterService()
        orig_bounds = sample_mesh.bounding_box.extents  # (0.15, 0.22, 0.145)

        transformed, _ = service.apply_transforms(
            mesh=sample_mesh,
            coordinate_system=CoordinateConvention.Z_UP,
            unit_scale=UnitScale.METERS,
        )

        # After rotation by +90 deg around X axis, Y maps to Z
        trans_bounds = transformed.bounding_box.extents
        assert pytest.approx(trans_bounds[0], rel=1e-2) == orig_bounds[0]
        assert pytest.approx(trans_bounds[2], rel=1e-2) == orig_bounds[1]  # Z became old Y


class TestMultiFormatExporters:
    """Test suite for 3D multi-format conversion."""

    def test_direct_trimesh_formats(self, sample_mesh: trimesh.Trimesh):
        # GLB
        glb_data = sample_mesh.export(file_type="glb")
        assert len(glb_data) > 0
        reimported_glb = trimesh.load(io.BytesIO(glb_data), file_type="glb")
        if isinstance(reimported_glb, trimesh.Scene):
            geoms = list(reimported_glb.geometry.values())
            assert len(geoms) > 0
            assert len(geoms[0].vertices) > 0
        else:
            assert len(reimported_glb.vertices) > 0

        # OBJ
        obj_data = sample_mesh.export(file_type="obj")
        assert "v " in (obj_data if isinstance(obj_data, str) else obj_data.decode())

        # STL
        stl_data = sample_mesh.export(file_type="stl")
        reimported_stl = trimesh.load(io.BytesIO(stl_data), file_type="stl")
        assert reimported_stl.is_watertight

        # PLY
        ply_data = sample_mesh.export(file_type="ply")
        assert len(ply_data) > 0

    def test_blender_headless_conversions(self, sample_mesh: trimesh.Trimesh):
        """Test native BLEND, FBX, and USDZ conversions using bundled Blender 4.2.0."""
        service = exporter_service
        if not service.blender_path or not Path(service.blender_path).exists():
            pytest.skip("Blender executable not found on host.")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_p = Path(temp_dir)
            glb_path = temp_p / "test_model.glb"
            sample_mesh.export(str(glb_path), file_type="glb")

            results = service.convert_with_blender(
                glb_path=glb_path,
                output_dir=temp_p,
                formats=[ExportFormat.BLEND, ExportFormat.FBX, ExportFormat.USDZ],
                stem="test_model",
            )

            assert "blend" in results
            assert Path(results["blend"]).exists()
            assert Path(results["blend"]).stat().st_size > 0

            assert "fbx" in results
            assert Path(results["fbx"]).exists()
            assert Path(results["fbx"]).stat().st_size > 0

            assert "usdz" in results
            assert Path(results["usdz"]).exists()
            assert Path(results["usdz"]).stat().st_size > 0


class TestLodBundlingAndDecimation:
    """Test suite for LOD0, LOD1, LOD2 generation."""

    def test_lod_generation(self, sample_sphere_mesh: trimesh.Trimesh):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_p = Path(temp_dir)
            from engines.geometry.lod_generator import LODGenerator

            gen = LODGenerator(lod_ratios=[1.0, 0.50, 0.25])
            records = gen.generate_lods(
                mesh=sample_sphere_mesh,
                output_dir=temp_p,
                stem="test_lod",
            )

            assert len(records) == 3
            # Check face count reduction
            assert records[0].face_count >= records[1].face_count
            assert records[1].face_count >= records[2].face_count


class TestExportPackagingAndManifest:
    """Test suite for complete engine-ready zip packaging."""

    def test_export_package_unreal_preset(self, sample_mesh: trimesh.Trimesh):
        service = exporter_service

        req = AssetExportRequest(
            preset=ExportPreset.UNREAL_ENGINE,
            formats=[ExportFormat.GLB, ExportFormat.FBX],
            coordinate_system=CoordinateConvention.Z_UP,
            unit_scale=UnitScale.CENTIMETERS,
            texture_resolution=512,
            include_lods=True,
            include_orm_texture=True,
            include_blender_script=False,
        )

        zip_path, manifest = service.export_asset_package(
            mesh=sample_mesh,
            request=req,
            asset_id="test-ast-001",
            project_id="test-proj-001",
            asset_name="hero_prop",
        )

        try:
            assert zip_path.exists()
            assert zipfile.is_zipfile(zip_path)

            with zipfile.ZipFile(zip_path, "r") as zf:
                namelist = zf.namelist()

                # Verify manifest
                assert "manifest.json" in namelist
                man_data = json.loads(zf.read("manifest.json").decode())
                assert man_data["preset"] == "unreal"
                assert man_data["coordinate_system"] == "z_up"
                assert man_data["unit_scale"] == "centimeters"
                assert man_data["scale_factor_applied"] == 100.0

                # Verify provenance report
                assert "provenance.json" in namelist
                prov_data = json.loads(zf.read("provenance.json").decode())
                assert "percentage_evidence_observed" in prov_data

                # Verify validation report
                assert "validation_report.json" in namelist
                val_data = json.loads(zf.read("validation_report.json").decode())
                assert "is_watertight" in val_data
                assert "bounding_box_dimensions" in val_data

                # Verify textures
                assert "textures/texture_orm.png" in namelist
                assert "textures/texture_albedo.png" in namelist

                # Verify models
                assert any("hero_prop_unreal.glb" in name for name in namelist)

        finally:
            if zip_path.exists():
                zip_path.unlink()

    def test_blender_companion_script_syntax(self):
        service = exporter_service
        script_code = service.generate_blender_companion_script("test_prop", has_orm=True)
        assert "Principled BSDF" in script_code
        assert "ShaderNodeSeparateColor" in script_code
        # Validate Python syntax
        compile(script_code, "blender_import_addon.py", "exec")


# ---------------------------------------------------------------------------
# API Endpoint Integration Tests
# ---------------------------------------------------------------------------
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from apps.api.db.models import Base, Project, Asset, ProvenanceRecord
from apps.api.db.base import get_db
from apps.api.services.storage_service import storage_service
from apps.api.main import app

api_test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
ApiTestingSession = sessionmaker(autocommit=False, autoflush=False, bind=api_test_engine)


def override_api_get_db():
    db = ApiTestingSession()
    try:
        yield db
    finally:
        db.close()


def register_and_login(client: TestClient, email: str) -> dict:
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!"})
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    return {"Authorization": f"Bearer {login_res.json()['access_token']}"}


@pytest.fixture
def client():
    Base.metadata.create_all(bind=api_test_engine)
    app.dependency_overrides[get_db] = override_api_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=api_test_engine)


class TestExportApiEndpoints:
    """Test suite for asset export endpoints."""

    def _seed_asset(self, db, project_id: str):
        ast_id = str(uuid.uuid4())

        # Upload a dummy valid GLB
        mesh = trimesh.creation.box(extents=(0.2, 0.2, 0.2))
        glb_data = mesh.export(file_type="glb")
        storage_path = storage_service.upload_file(
            data=glb_data,
            bucket=settings.S3_BUCKET_ARTIFACTS,
            object_name=f"test_assets/{ast_id}.glb",
            content_type="model/gltf-binary",
        )

        asset = Asset(
            id=ast_id,
            project_id=project_id,
            format="glb",
            storage_path=storage_path,
            vertex_count=len(mesh.vertices),
            face_count=len(mesh.faces),
            file_size_bytes=len(glb_data),
            lod_level=0,
            is_primary=True,
            metadata_json={"manually_edited_ratio": 0.0},
        )
        db.add(asset)

        prov = ProvenanceRecord(
            asset_id=ast_id,
            observed_ratio=0.92,
            ai_estimated_ratio=0.08,
            provenance_metadata_json={"manually_edited_ratio": 0.0},
        )
        db.add(prov)
        db.commit()

        return ast_id

    def test_get_export_presets(self, client: TestClient):
        headers = register_and_login(client, "presets_tester@objectforge.ai")
        proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Presets Project"})
        project_id = proj_res.json()["id"]

        db = ApiTestingSession()
        try:
            ast_id = self._seed_asset(db, project_id)
            res = client.get(
                f"/api/v1/projects/{project_id}/assets/{ast_id}/exports/presets",
                headers=headers,
            )
            assert res.status_code == 200
            data = res.json()
            assert "presets" in data
            assert "unreal" in data["presets"]
            assert "blender" in data["presets"]
            assert "supported_formats" in data
        finally:
            db.close()

    def test_create_and_download_export_package(self, client: TestClient):
        headers = register_and_login(client, "bundle_tester@objectforge.ai")
        proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Export Bundle Project"})
        project_id = proj_res.json()["id"]

        db = ApiTestingSession()
        try:
            ast_id = self._seed_asset(db, project_id)

            # Request Web LOD export package
            payload = {
                "preset": "web_lod",
                "formats": ["glb"],
                "coordinate_system": "y_up",
                "unit_scale": "meters",
                "texture_resolution": 256,
                "include_lods": True,
                "include_orm_texture": True,
                "include_blender_script": False,
            }

            res = client.post(
                f"/api/v1/projects/{project_id}/assets/{ast_id}/exports",
                headers=headers,
                json=payload,
            )
            assert res.status_code == 201
            data = res.json()
            assert "export_id" in data
            assert data["preset"] == "web_lod"
            assert "download_url" in data
            export_id = data["export_id"]

            # List exports
            list_res = client.get(
                f"/api/v1/projects/{project_id}/assets/{ast_id}/exports",
                headers=headers,
            )
            assert list_res.status_code == 200
            assert len(list_res.json()) >= 1

            # Download zip package
            dl_res = client.get(
                f"/api/v1/projects/{project_id}/assets/{ast_id}/exports/{export_id}/download",
                headers=headers,
            )
            assert dl_res.status_code == 200
            assert dl_res.headers.get("content-type") == "application/zip"
            assert len(dl_res.content) > 0

            # Verify downloaded zip is valid
            with zipfile.ZipFile(io.BytesIO(dl_res.content)) as zf:
                assert "manifest.json" in zf.namelist()
                assert "provenance.json" in zf.namelist()
        finally:
            db.close()


