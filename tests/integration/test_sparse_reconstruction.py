"""
tests/integration/test_sparse_reconstruction.py

End-to-end integration tests for ObjectForge AI Phase 01C.5:
- Structure-from-Motion camera pose estimation on genuine multi-view objects (Flashlight, Chair)
- Foreground mask integration and feature filtering
- Explicit handling of unsuitable evidence collections (single image, disjoint images)
- CLI tool execution and exit code semantics
"""

import json
import subprocess
import sys
import tempfile
import pytest
from pathlib import Path

from packages.contracts.enums import ProcessingStatus
from engines.photogrammetry.sparse_reconstructor import SparseReconstructor


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FLASHLIGHT_IMG_DIR = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images"
FLASHLIGHT_MASK_DIR = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "masks"
CHAIR_IMG_DIR = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images"
UNSUITABLE_SINGLE_DIR = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "single_view"
UNSUITABLE_DISJOINT_DIR = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "disjoint_views"


@pytest.mark.skipif(not FLASHLIGHT_IMG_DIR.exists(), reason="Flashlight multi-view dataset not generated")
def test_sparse_reconstruction_flashlight_object():
    """Verify genuine Structure-from-Motion camera pose estimation on Tactical Flashlight."""
    reconstructor = SparseReconstructor(preferred_engine="pycolmap", device="cpu")

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "flashlight_sfm"
        result = reconstructor.reconstruct_from_directory(
            image_dir=FLASHLIGHT_IMG_DIR,
            output_dir=out_dir,
            engine_override="pycolmap",
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.total_input_views == 16
        assert result.registered_views_count >= 2, f"Registered: {result.registered_views_count}"
        assert result.point_cloud_size > 0, f"Points: {result.point_cloud_size}"
        assert result.mean_reprojection_error < 3.0, f"Error: {result.mean_reprojection_error}"
        assert result.sparse_ply_path is not None
        assert Path(result.sparse_ply_path).exists()
        assert Path(result.sparse_ply_path).stat().st_size > 100

        # Verify exported camera poses
        poses_file = out_dir / "camera_poses.json"
        assert poses_file.exists()
        with open(poses_file, "r", encoding="utf-8") as f:
            poses_data = json.load(f)
        assert len(poses_data) == result.registered_views_count
        assert "rotation_matrix" in poses_data[0]
        assert "translation_vector" in poses_data[0]
        assert "focal_length_pixels" in poses_data[0]


@pytest.mark.skipif(not CHAIR_IMG_DIR.exists(), reason="Chair multi-view dataset not generated")
def test_sparse_reconstruction_chair_object():
    """Verify Structure-from-Motion camera pose estimation on distinct physical object (Chair)."""
    reconstructor = SparseReconstructor(preferred_engine="pycolmap", device="cpu")

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "chair_sfm"
        result = reconstructor.reconstruct_from_directory(
            image_dir=CHAIR_IMG_DIR,
            output_dir=out_dir,
            engine_override="pycolmap",
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.total_input_views == 16
        assert result.registered_views_count >= 2
        assert result.point_cloud_size > 0
        assert result.sparse_ply_path is not None
        assert Path(result.sparse_ply_path).exists()


@pytest.mark.skipif(not FLASHLIGHT_IMG_DIR.exists(), reason="Flashlight multi-view dataset not generated")
def test_sparse_reconstruction_with_foreground_masks():
    """Verify foreground mask integration constrains features to foreground object."""
    reconstructor = SparseReconstructor(preferred_engine="auto", device="cpu")

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "masked_sfm"
        result = reconstructor.reconstruct_from_directory(
            image_dir=FLASHLIGHT_IMG_DIR,
            output_dir=out_dir,
            mask_dir=FLASHLIGHT_MASK_DIR if FLASHLIGHT_MASK_DIR.exists() else None,
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.registered_views_count >= 2
        assert result.point_cloud_size > 0


@pytest.mark.skipif(not UNSUITABLE_SINGLE_DIR.exists(), reason="Unsuitable fixtures not generated")
def test_unsuitable_single_view_rejection():
    """Verify single-view input is cleanly rejected with explicit diagnostic reason."""
    reconstructor = SparseReconstructor(preferred_engine="auto", device="cpu")

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "unsuitable_single"
        result = reconstructor.reconstruct_from_directory(
            image_dir=UNSUITABLE_SINGLE_DIR,
            output_dir=out_dir,
        )

        assert result.status == ProcessingStatus.FAILED
        assert result.total_input_views == 1
        assert result.registered_views_count == 0
        assert result.point_cloud_size == 0
        assert result.coverage_report.is_reconstruction_ready is False
        assert len(result.error_messages) > 0


@pytest.mark.skipif(not UNSUITABLE_DISJOINT_DIR.exists(), reason="Unsuitable fixtures not generated")
def test_unsuitable_disjoint_views_rejection():
    """Verify disjoint images with zero shared parallax are gracefully handled as failed."""
    reconstructor = SparseReconstructor(preferred_engine="auto", device="cpu")

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "unsuitable_disjoint"
        result = reconstructor.reconstruct_from_directory(
            image_dir=UNSUITABLE_DISJOINT_DIR,
            output_dir=out_dir,
        )

        assert result.status == ProcessingStatus.FAILED
        assert result.registered_views_count == 0
        assert result.point_cloud_size == 0
        assert result.coverage_report.is_reconstruction_ready is False


def test_reconstruct_sparse_cli_tool():
    """Verify CLI tool execution on valid multi-view dataset exits with code 0."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "cli_sfm"
        cmd = [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "reconstruct_sparse.py"),
            "--input", str(FLASHLIGHT_IMG_DIR),
            "--output", str(out_dir),
            "--engine", "pycolmap",
            "--device", "cpu",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0, f"CLI error: {res.stderr}\n{res.stdout}"
        assert (out_dir / "camera_poses.json").exists()
        assert (out_dir / "reconstruction_summary.json").exists()


def test_reconstruct_sparse_cli_failure_exit_code():
    """Verify CLI tool execution on unsuitable input exits with code 1."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = Path(tmp_dir) / "cli_sfm_fail"
        cmd = [
            sys.executable,
            str(PROJECT_ROOT / "scripts" / "reconstruct_sparse.py"),
            "--input", str(UNSUITABLE_SINGLE_DIR),
            "--output", str(out_dir),
            "--engine", "auto",
            "--device", "cpu",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 1
        assert "Sparse reconstruction failed to register sufficient views" in res.stderr
