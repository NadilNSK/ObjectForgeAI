"""
tests/integration/test_dense_pipeline.py

Integration tests for ObjectForge AI Phase 01C.6 Dense 3D Reconstruction Pipeline:
- Real physical multi-view dataset reconstruction (dice)
- Multi-view reconstruction with masks (flashlight)
- Unsuitable dataset rejection and diagnostic reporting
- CLI execution via scripts/reconstruct_dense.py
"""

import json
import subprocess
import sys
from pathlib import Path
import pytest

from packages.contracts.enums import ProcessingStatus
from engines.dense.dense_reconstructor import DenseReconstructor


class TestDensePipelineIntegration:
    """Integration test suite for dense reconstruction."""

    @pytest.fixture
    def reconstructor(self):
        return DenseReconstructor(sfm_engine="auto", device="cpu", poisson_depth=7)

    def test_reconstruct_dense_real_dice(self, reconstructor, tmp_path):
        """Verify dense reconstruction on genuine real physical photographs."""
        img_dir = Path("datasets/real_multiview/dice")
        if not img_dir.exists():
            pytest.skip("datasets/real_multiview/dice not available")

        out_dir = tmp_path / "dice_dense"
        result = reconstructor.reconstruct_dense_from_directory(
            image_dir=img_dir,
            output_dir=out_dir,
            meshing_method="auto",
            verify_with_blender=False,
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.registered_views_count >= 2
        assert result.dense_points_count > 500
        assert result.geometry_metrics is not None
        assert result.geometry_metrics.vertex_count > 100
        assert result.geometry_metrics.face_count > 100

        # Verify asset file existence
        assert Path(result.dense_ply_path).exists()
        assert Path(result.mesh_ply_path).exists()
        assert Path(result.mesh_obj_path).exists()
        assert Path(result.mesh_glb_path).exists()

        # Check summary manifest
        manifest_p = out_dir / "dense_reconstruction_summary.json"
        assert manifest_p.exists()
        data = json.loads(manifest_p.read_text(encoding="utf-8"))
        assert data["status"] == "completed"

    def test_reconstruct_dense_with_masks(self, reconstructor, tmp_path):
        """Verify dense reconstruction on multi-view images with foreground masks."""
        img_dir = Path("datasets/multiview/flashlight/images")
        mask_dir = Path("datasets/multiview/flashlight/masks")
        if not img_dir.exists():
            pytest.skip("datasets/multiview/flashlight not available")

        out_dir = tmp_path / "flashlight_dense"
        result = reconstructor.reconstruct_dense_from_directory(
            image_dir=img_dir,
            output_dir=out_dir,
            mask_dir=mask_dir,
            meshing_method="auto",
            verify_with_blender=False,
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.registered_views_count >= 2
        assert result.dense_points_count > 200
        assert result.geometry_metrics.vertex_count > 50

    def test_unsuitable_single_view_rejection(self, reconstructor, tmp_path):
        """Verify graceful failure and diagnostics on unsuitable single-view input."""
        unsuitable_dir = Path("datasets/multiview/unsuitable/single_view")
        if not unsuitable_dir.exists():
            pytest.skip("unsuitable dataset not available")

        out_dir = tmp_path / "unsuitable_dense"
        result = reconstructor.reconstruct_dense_from_directory(
            image_dir=unsuitable_dir,
            output_dir=out_dir,
            verify_with_blender=False,
        )

        assert result.status == ProcessingStatus.FAILED
        assert result.dense_points_count == 0
        assert len(result.error_messages) > 0
        assert (out_dir / "dense_reconstruction_summary.json").exists()

    def test_cli_help(self):
        """Test CLI --help displays flags and exits with 0."""
        cmd = [sys.executable, "scripts/reconstruct_dense.py", "--help"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0
        assert "Dense 3D Reconstruction" in res.stdout

    def test_cli_unsuitable_exit_code(self, tmp_path):
        """Test CLI rejects unsuitable collection with exit code 1."""
        unsuitable_dir = "datasets/multiview/unsuitable/single_view"
        out_dir = tmp_path / "cli_unsuitable"
        cmd = [
            sys.executable,
            "scripts/reconstruct_dense.py",
            "--input", unsuitable_dir,
            "--output", str(out_dir),
            "--no-blender",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 1
        assert (out_dir / "dense_reconstruction_summary.json").exists()
