"""
tests/unit/test_dense_reconstruction.py

Comprehensive unit tests for ObjectForge AI Phase 01C.6 Dense 3D Reconstruction:
- Stereo pair selection and angular parallax thresholding
- Spatial voxel grid fusion
- Statistical outlier removal
- Local PCA surface normal estimation and viewpoint orientation
- Screened Poisson and Delaunay surface reconstruction
- Conservative manifold mesh cleanup and simplification
- Multi-format asset export (PLY, OBJ, GLB) and geometry metrics calculation
- Domain contracts and JSON schema serialization
"""

import tempfile
from pathlib import Path
import numpy as np
import pytest
import trimesh

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    CameraPose,
    DensePoint,
    MeshGeometryMetrics,
    DenseReconstructionResult,
)
from engines.dense.stereo_fusion import DenseStereoFusion
from engines.dense.meshing import SurfaceReconstructor


class TestDenseStereoFusion:
    """Unit tests for DenseStereoFusion subsystem."""

    def test_stereo_fusion_init(self):
        fusion = DenseStereoFusion(
            min_disparity=2,
            num_disparities=64,
            block_size=7,
            voxel_size=0.01,
            sor_neighbors=15,
        )
        assert fusion.min_disparity == 2
        assert fusion.num_disparities == 64
        assert fusion.block_size == 7
        assert fusion.voxel_size == 0.01
        assert fusion.sor_neighbors == 15

    def test_select_stereo_pairs(self):
        fusion = DenseStereoFusion()
        # Cam 1 at origin looking along Z
        R1 = np.eye(3).tolist()
        t1 = [0.0, 0.0, 0.0]
        p1 = CameraPose(
            evidence_id="view1.jpg",
            rotation_matrix=R1,
            translation_vector=t1,
            focal_length_pixels=1000.0,
            principal_point=(500.0, 500.0),
            reprojection_error_pixels=0.5,
        )

        # Cam 2 rotated by 20 deg around Y
        theta = np.radians(20.0)
        R2 = [
            [np.cos(theta), 0.0, np.sin(theta)],
            [0.0, 1.0, 0.0],
            [-np.sin(theta), 0.0, np.cos(theta)],
        ]
        t2 = [0.3, 0.0, 0.0]
        p2 = CameraPose(
            evidence_id="view2.jpg",
            rotation_matrix=R2,
            translation_vector=t2,
            focal_length_pixels=1000.0,
            principal_point=(500.0, 500.0),
            reprojection_error_pixels=0.5,
        )

        # Cam 3 rotated by 85 deg around Y (too wide for stereopsis)
        theta_wide = np.radians(85.0)
        R3 = [
            [np.cos(theta_wide), 0.0, np.sin(theta_wide)],
            [0.0, 1.0, 0.0],
            [-np.sin(theta_wide), 0.0, np.cos(theta_wide)],
        ]
        t3 = [1.5, 0.0, 0.0]
        p3 = CameraPose(
            evidence_id="view3.jpg",
            rotation_matrix=R3,
            translation_vector=t3,
            focal_length_pixels=1000.0,
            principal_point=(500.0, 500.0),
            reprojection_error_pixels=0.5,
        )

        pairs = fusion._select_stereo_pairs([p1, p2, p3])
        assert len(pairs) == 1
        assert pairs[0][0].evidence_id == "view1.jpg"
        assert pairs[0][1].evidence_id == "view2.jpg"

    def test_voxel_downsample(self):
        fusion = DenseStereoFusion(voxel_size=0.1)
        # Cluster of 4 points within the same 0.1 voxel
        pts = np.array([
            [0.01, 0.02, 0.01],
            [0.02, 0.01, 0.03],
            [0.03, 0.02, 0.02],
            [1.00, 1.00, 1.00],  # in a separate voxel
        ], dtype=np.float32)
        colors = np.array([
            [200, 0, 0],
            [220, 0, 0],
            [210, 0, 0],
            [0, 255, 0],
        ], dtype=np.uint8)

        fused_pts, fused_cls = fusion._voxel_downsample(pts, colors)
        assert len(fused_pts) == 2
        assert len(fused_cls) == 2

    def test_remove_statistical_outliers(self):
        fusion = DenseStereoFusion(sor_neighbors=5, sor_std_ratio=1.0)
        # 10 compact points + 1 far outlier
        compact = np.random.normal(loc=0.0, scale=0.01, size=(20, 3)).astype(np.float32)
        outlier = np.array([[50.0, 50.0, 50.0]], dtype=np.float32)
        pts = np.vstack([compact, outlier])
        colors = np.full((len(pts), 3), 128, dtype=np.uint8)

        filtered_pts, filtered_cls = fusion._remove_statistical_outliers(pts, colors)
        assert len(filtered_pts) < len(pts)
        # Confirm outlier was removed
        assert not np.any(np.all(filtered_pts > 20.0, axis=1))

    def test_estimate_surface_normals(self):
        fusion = DenseStereoFusion()
        # Flat planar grid on XY plane at Z=0
        x, y = np.meshgrid(np.linspace(-1, 1, 10), np.linspace(-1, 1, 10))
        pts = np.column_stack([x.ravel(), y.ravel(), np.zeros(100)]).astype(np.float32)
        # Camera center at [0, 0, 5]
        camera_centers = [np.array([0.0, 0.0, 5.0], dtype=np.float32)]

        normals = fusion._estimate_surface_normals(pts, camera_centers)
        assert normals.shape == (100, 3)
        # Unit norm check
        norms = np.linalg.norm(normals, axis=1)
        assert np.allclose(norms, 1.0, atol=1e-3)
        # Orientation check: since camera is at +Z, normals should point towards +Z (dot with [0,0,1] > 0)
        assert np.mean(normals[:, 2]) > 0.5

    def test_export_ply_with_normals(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            ply_path = Path(tmp_dir) / "test.ply"
            pts = np.array([[0, 0, 0], [1, 1, 1]], dtype=np.float32)
            normals = np.array([[0, 0, 1], [0, 1, 0]], dtype=np.float32)
            colors = np.array([[255, 0, 0], [0, 255, 0]], dtype=np.uint8)

            DenseStereoFusion.export_ply_with_normals(ply_path, pts, normals, colors)
            assert ply_path.exists()
            content = ply_path.read_text(encoding="utf-8")
            assert "element vertex 2" in content
            assert "property float nx" in content
            assert "property uchar red" in content


class TestSurfaceReconstructor:
    """Unit tests for SurfaceReconstructor meshing and manifold cleanup."""

    def test_clean_mesh_topology(self):
        reconstructor = SurfaceReconstructor()
        # Create a cube mesh
        box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        cleaned = reconstructor.clean_mesh(box)
        assert isinstance(cleaned, trimesh.Trimesh)
        assert len(cleaned.vertices) > 0
        assert len(cleaned.faces) > 0

    def test_compute_geometry_metrics(self):
        reconstructor = SurfaceReconstructor()
        box = trimesh.creation.box(extents=(2.0, 2.0, 2.0))
        metrics = reconstructor.compute_mesh_metrics(box)
        assert metrics.vertex_count == 8
        assert metrics.face_count == 12
        assert metrics.is_watertight is True
        assert metrics.volume is not None
        assert pytest.approx(metrics.volume, rel=1e-2) == 8.0
        assert pytest.approx(metrics.surface_area, rel=1e-2) == 24.0
        assert len(metrics.bounding_box_extents) == 3

    def test_export_all_formats(self):
        reconstructor = SurfaceReconstructor()
        box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_p = Path(tmp_dir)
            ply_p, obj_p, glb_p = reconstructor.export_all_formats(box, out_p, "test_asset")
            assert ply_p.exists() and ply_p.suffix == ".ply"
            assert obj_p.exists() and obj_p.suffix == ".obj"
            assert glb_p.exists() and glb_p.suffix == ".glb"

    def test_delaunay_mesh_fallback(self):
        reconstructor = SurfaceReconstructor()
        with tempfile.TemporaryDirectory() as tmp_dir:
            ply_path = Path(tmp_dir) / "points.ply"
            pts = np.array([
                [0.0, 0.0, 0.0],
                [1.0, 0.0, 0.0],
                [0.5, 1.0, 0.0],
                [0.5, 0.5, 1.0],
            ], dtype=np.float32)
            normals = np.zeros_like(pts)
            colors = np.full((4, 3), 180, dtype=np.uint8)
            DenseStereoFusion.export_ply_with_normals(ply_path, pts, normals, colors)

            mesh = reconstructor._fallback_delaunay_mesh(ply_path)
            assert isinstance(mesh, trimesh.Trimesh)
            assert len(mesh.vertices) >= 4
            assert len(mesh.faces) >= 4


class TestDenseContracts:
    """Unit tests for Phase 01C.6 data contracts and schema validation."""

    def test_dense_point_contract(self):
        dp = DensePoint(
            xyz=[1.0, 2.0, 3.0],
            normal=[0.0, 0.0, 1.0],
            rgb=[255, 128, 64],
        )
        assert dp.xyz == [1.0, 2.0, 3.0]
        assert dp.normal == [0.0, 0.0, 1.0]
        assert dp.rgb == [255, 128, 64]

    def test_dense_reconstruction_result_contract(self):
        metrics = MeshGeometryMetrics(
            vertex_count=1000,
            face_count=2000,
            is_watertight=True,
            volume=1.5,
            surface_area=8.2,
            bounding_box_extents=(1.0, 1.0, 1.0),
        )
        res = DenseReconstructionResult(
            id="dense_test_123",
            status=ProcessingStatus.COMPLETED,
            dense_points_count=5000,
            sparse_points_count=200,
            registered_views_count=5,
            total_input_views=8,
            geometry_metrics=metrics,
            meshing_method="poisson",
            engine_used="stereo_sgbm_poisson",
            device_used="cpu",
            execution_duration_seconds=12.4,
            memory_peak_mb=140.5,
        )
        dump = res.model_dump_json()
        restored = DenseReconstructionResult.model_validate_json(dump)
        assert restored.id == "dense_test_123"
        assert restored.status == ProcessingStatus.COMPLETED
        assert restored.dense_points_count == 5000
        assert restored.geometry_metrics.vertex_count == 1000
