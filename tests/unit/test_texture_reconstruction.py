"""
tests/unit/test_texture_reconstruction.py

Comprehensive unit tests for ObjectForge AI Phase 01C.7 Texture Reconstruction:
- UV unwrapping (Blender Smart Project and Conformal Box)
- Multi-view camera projection, exposure compensation, and gutter inpainting
- PBR material map baking (Albedo, Normal, Roughness)
- Asset serialization (GLB, OBJ/MTL, BLEND)
- Versioned data contracts and schema validation
"""

import tempfile
from pathlib import Path
import numpy as np
import pytest
import trimesh
from PIL import Image

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    CameraPose,
    TextureAtlasInfo,
    ProvenanceBreakdown,
    MeshGeometryMetrics,
    TexturedReconstructionResult,
)
from engines.texture.uv_unwrapper import UVUnwrapper
from engines.texture.texture_projector import TextureProjector
from engines.texture.material_generator import MaterialGenerator


class TestUVUnwrapper:
    """Unit tests for UV parameterization."""

    def test_conformal_box_unwrapping(self):
        unwrapper = UVUnwrapper()
        box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        unwrapped, method = unwrapper.unwrap(box, method="conformal_box")

        assert method == "conformal_box"
        assert hasattr(unwrapped, "visual") and hasattr(unwrapped.visual, "uv")
        uvs = unwrapped.visual.uv
        assert uvs is not None
        assert len(uvs) == len(unwrapped.vertices)
        assert uvs.min() >= 0.0
        assert uvs.max() <= 1.0
        assert not np.any(np.isnan(uvs))

    def test_blender_smart_project_unwrapping(self):
        unwrapper = UVUnwrapper()
        if not unwrapper.blender_exe:
            pytest.skip("Blender binary not available for Smart Project test.")

        box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        unwrapped, method = unwrapper.unwrap(box, method="blender_smart_project")

        assert method == "blender_smart_project"
        assert hasattr(unwrapped, "visual") and hasattr(unwrapped.visual, "uv")
        uvs = unwrapped.visual.uv
        assert uvs is not None
        assert len(uvs) > 0
        assert uvs.min() >= 0.0
        assert uvs.max() <= 1.0

    def test_unwrap_empty_mesh(self):
        unwrapper = UVUnwrapper()
        empty = trimesh.Trimesh()
        res, method = unwrapper.unwrap(empty)
        assert method == "none"
        assert len(res.vertices) == 0


class TestTextureProjector:
    """Unit tests for multi-view photo projection and texture blending."""

    def test_exposure_gain_computation(self):
        # Two mock images with different luminance
        img1 = np.full((50, 50, 3), 100, dtype=np.uint8)
        img2 = np.full((50, 50, 3), 150, dtype=np.uint8)

        p1 = CameraPose(
            evidence_id="view1.jpg",
            rotation_matrix=np.eye(3).tolist(),
            translation_vector=[0.0, 0.0, 0.0],
            focal_length_pixels=500.0,
            principal_point=(25.0, 25.0),
            reprojection_error_pixels=0.5,
        )
        p2 = CameraPose(
            evidence_id="view2.jpg",
            rotation_matrix=np.eye(3).tolist(),
            translation_vector=[0.0, 0.0, 0.0],
            focal_length_pixels=500.0,
            principal_point=(25.0, 25.0),
            reprojection_error_pixels=0.5,
        )

        gains = TextureProjector._compute_exposure_gains([p1, p2], {"view1.jpg": img1, "view2.jpg": img2})
        assert len(gains) == 2
        # Darker image gets higher gain (> 1.0), brighter gets lower gain (< 1.0)
        assert gains[0] > gains[1]

    def test_pad_chart_gutters(self):
        atlas = np.zeros((100, 100, 3), dtype=np.uint8)
        atlas[40:60, 40:60] = [120, 140, 160]
        mask = np.zeros((100, 100), dtype=np.uint8)
        mask[40:60, 40:60] = 255

        padded = TextureProjector._pad_chart_gutters(atlas, mask)
        assert padded.shape == (100, 100, 3)
        # Gutter pixels adjacent to the square should now be non-zero
        assert np.any(padded[38:40, 40:60] > 0)

    def test_project_and_bake_no_cameras_fallback(self):
        projector = TextureProjector(texture_resolution=(128, 128))
        box = trimesh.creation.box()
        box.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(box.vertices), 2)))

        atlas, tex_info, prov, diag = projector.project_and_bake(
            mesh=box,
            image_paths=[],
            camera_poses=[],
        )
        assert atlas.shape == (128, 128, 3)
        assert prov.percentage_ai_estimated == 100.0
        assert tex_info.coverage_ratio == 0.0


class TestMaterialGenerator:
    """Unit tests for PBR material map generation and export."""

    def test_bake_pbr_maps(self):
        generator = MaterialGenerator()
        albedo = np.full((128, 128, 3), [150, 120, 80], dtype=np.uint8)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_p = Path(tmp_dir)
            a_p, n_p, r_p = generator.bake_pbr_maps(albedo, out_p, "test")

            assert a_p.exists() and a_p.name == "test_albedo.png"
            assert n_p.exists() and n_p.name == "test_normal.png"
            assert r_p.exists() and r_p.name == "test_roughness.png"

            # Check normal map values: flat region should be roughly [128, 128, 255]
            norm_img = np.array(Image.open(n_p))
            assert norm_img.shape == (128, 128, 3)
            assert np.allclose(norm_img[64, 64], [127, 127, 255], atol=10)

    def test_export_obj_with_mtl(self):
        box = trimesh.creation.box()
        box.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(box.vertices), 2)))

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_p = Path(tmp_dir)
            obj_p = out_p / "model.obj"
            mtl_p = out_p / "model.mtl"
            MaterialGenerator._export_obj_with_mtl(box, obj_p, mtl_p, "albedo.png")

            assert obj_p.exists()
            assert mtl_p.exists()
            obj_text = obj_p.read_text(encoding="utf-8")
            mtl_text = mtl_p.read_text(encoding="utf-8")
            assert "mtllib model.mtl" in obj_text
            assert "map_Kd albedo.png" in mtl_text


class TestTexturedContracts:
    """Unit tests for Phase 01C.7 data contracts."""

    def test_texture_atlas_info_contract(self):
        info = TextureAtlasInfo(
            resolution=(2048, 2048),
            channels=3,
            texture_format="PNG",
            uv_unwrapper_used="blender_smart_project",
            albedo_path="path/to/albedo.png",
            coverage_ratio=0.75,
        )
        assert info.resolution == (2048, 2048)
        assert info.channels == 3
        assert info.coverage_ratio == 0.75

    def test_textured_reconstruction_result_contract(self):
        prov = ProvenanceBreakdown(
            percentage_evidence_observed=85.5,
            percentage_surface_interpolated=9.5,
            percentage_ai_estimated=5.0,
        )
        metrics = MeshGeometryMetrics(
            vertex_count=5000,
            face_count=10000,
            is_watertight=True,
            surface_area=12.5,
        )
        res = TexturedReconstructionResult(
            id="tex_12345678",
            status=ProcessingStatus.COMPLETED,
            mesh_glb_path="mesh.glb",
            mesh_obj_path="mesh.obj",
            mesh_mtl_path="mesh.mtl",
            blend_path="mesh.blend",
            provenance=prov,
            geometry_metrics=metrics,
            registered_views_count=8,
            total_input_views=10,
            engine_used="blender_smart_project_multiview_blend",
            device_used="cpu",
            execution_duration_seconds=22.4,
            memory_peak_mb=210.0,
        )
        dump = res.model_dump_json()
        restored = TexturedReconstructionResult.model_validate_json(dump)
        assert restored.id == "tex_12345678"
        assert restored.status == ProcessingStatus.COMPLETED
        assert restored.provenance.percentage_evidence_observed == 85.5
        assert restored.geometry_metrics.vertex_count == 5000
