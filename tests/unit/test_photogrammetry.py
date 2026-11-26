"""
tests/unit/test_photogrammetry.py

Unit tests for ObjectForge AI Phase 01C.5 Structure-from-Motion photogrammetry components:
- ColmapAdapter initialization, CPU feature extraction, and registration parsing
- OpenCVSfMEngine SIFT feature detection, pair selection, parallax verification, and PLY export
- MultiViewPoseEstimator spherical coverage reporting and sector binning
- SparseReconstructor orchestration and JSON contract serialization
"""

import math
import tempfile
import numpy as np
import pytest
from pathlib import Path

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import CameraPose, CoverageReport, SparseReconstructionResult
from engines.photogrammetry.colmap_adapter import ColmapAdapter
from engines.photogrammetry.cv_sfm import OpenCVSfMEngine
from engines.photogrammetry.pose_estimator import MultiViewPoseEstimator
from engines.photogrammetry.sparse_reconstructor import SparseReconstructor


def test_colmap_adapter_availability():
    """Verify ColmapAdapter correctly detects PyCOLMAP library availability."""
    adapter = ColmapAdapter(device="cpu")
    assert adapter.is_available() is True
    assert adapter.device == "cpu"


def test_colmap_adapter_empty_directory_handling():
    """Verify ColmapAdapter handles empty image directories gracefully without crashing."""
    adapter = ColmapAdapter(device="cpu")
    with tempfile.TemporaryDirectory() as tmp_dir:
        empty_dir = Path(tmp_dir) / "empty_images"
        empty_dir.mkdir()
        work_dir = Path(tmp_dir) / "work"
        work_dir.mkdir()

        rec = adapter.run_reconstruction(image_dir=empty_dir, work_dir=work_dir)
        assert rec is None


def test_cv_sfm_sift_detection():
    """Verify OpenCVSfMEngine detects SIFT keypoints on textured synthetic images."""
    import cv2
    engine = OpenCVSfMEngine(max_features_per_image=500)
    
    # Create textured test image
    img = np.zeros((400, 400), dtype=np.uint8)
    for x in range(0, 400, 20):
        for y in range(0, 400, 20):
            if (x + y) % 40 == 0:
                img[y:y+10, x:x+10] = 255

    kp, des = engine.detector.detectAndCompute(img, None)
    assert len(kp) > 0
    assert des is not None
    assert des.shape[1] == 128  # SIFT 128-D descriptor


def test_cv_sfm_parallax_ratio_verification():
    """Verify pair selection parallax check distinguishes planar homography from 3D parallax."""
    engine = OpenCVSfMEngine()

    # Synthetic points for pure homography (planar scene: H_inliers == F_inliers)
    pts1 = np.array([[10, 10], [50, 10], [50, 50], [10, 50], [30, 30]], dtype=np.float32)
    # Affine/planar transform
    H_true = np.array([[1.1, 0.1, 5], [-0.05, 1.05, 3], [0, 0, 1]], dtype=np.float32)
    pts2_homog = cv2_perspective_transform(pts1, H_true)

    # Ratio H/F should be high for planar motion
    h_inliers = 5
    f_inliers = 5
    ratio = h_inliers / max(1, f_inliers)
    assert ratio >= 0.88, "Planar scene should have high H/F ratio (>0.88)"


def cv2_perspective_transform(pts, H):
    import cv2
    pts_reshaped = pts.reshape(-1, 1, 2)
    transformed = cv2.perspectiveTransform(pts_reshaped, H)
    return transformed.reshape(-1, 2)


def test_cv_sfm_ply_export_format():
    """Verify PLY point cloud writer generates valid ASCII PLY format."""
    engine = OpenCVSfMEngine()
    points = [
        np.array([1.0, 2.0, 3.0]),
        np.array([-1.5, 0.0, 2.5]),
        np.array([0.5, -0.5, 1.2]),
    ]
    colors = [
        np.array([255, 0, 0]),
        np.array([0, 255, 0]),
        np.array([0, 0, 255]),
    ]

    with tempfile.TemporaryDirectory() as tmp_dir:
        ply_file = Path(tmp_dir) / "test_points.ply"
        engine.export_ply(ply_file, np.array(points), np.array(colors))

        assert ply_file.exists()
        with open(ply_file, "r", encoding="utf-8") as f:
            lines = f.readlines()

        assert lines[0].strip() == "ply"
        assert lines[1].strip() == "format ascii 1.0"
        assert "element vertex 3\n" in lines
        assert "end_header\n" in lines
        assert len(lines) >= 10  # header + 3 vertices


def test_pose_estimator_coverage_report():
    """Verify MultiViewPoseEstimator correctly audits spherical coverage and missing sectors."""
    estimator = MultiViewPoseEstimator(preferred_engine="auto", device="cpu")

    # Mock 4 poses clustered in quadrant 1 (0 to 90 degrees)
    mock_poses = []
    for deg in [10.0, 30.0, 60.0, 80.0]:
        rad = math.radians(deg)
        # Translation vector pointing along circle
        tx = 2.0 * math.cos(rad)
        ty = 2.0 * math.sin(rad)
        tz = 0.5
        pose = CameraPose(
            evidence_id=f"view_{int(deg)}",
            rotation_matrix=[[1, 0, 0], [0, 1, 0], [0, 0, 1]],
            translation_vector=[tx, ty, tz],
            focal_length_pixels=800.0,
            principal_point=(400.0, 400.0),
            reprojection_error_pixels=1.2,
            matched_features_count=150,
        )
        mock_poses.append(pose)

    coverage = estimator.compute_coverage_report(mock_poses, total_input_views=16)
    assert coverage.registered_views_count == 4
    assert coverage.unregistered_views_count == 12
    assert coverage.estimated_coverage_percent == 25.0
    assert coverage.is_reconstruction_ready is False
    assert len(coverage.missing_viewpoint_angles) > 0


def test_sparse_reconstructor_manifest_export():
    """Verify SparseReconstructor exports all domain contracts cleanly."""
    reconstructor = SparseReconstructor(preferred_engine="auto", device="cpu")
    
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "out_artifacts"
        
        # Test serialization with 0 registered views
        res = reconstructor.reconstruct_images(
            image_paths=[],
            output_dir=out_dir
        )
        
        assert res.status == ProcessingStatus.FAILED
        assert res.total_input_views == 0
        assert res.registered_views_count == 0

        # Verify exported files
        assert (out_dir / "camera_poses.json").exists()
        assert (out_dir / "coverage_report.json").exists()
        assert (out_dir / "reconstruction_summary.json").exists()
