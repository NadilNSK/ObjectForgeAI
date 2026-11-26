"""
tests/integration/test_textured_pipeline.py

Integration tests for ObjectForge AI Phase 01C.7 Texture Reconstruction Pipeline:
- Real physical multi-view dataset reconstruction (dice)
- Multi-view reconstruction with foreground masks (flashlight)
- Unsuitable dataset rejection and diagnostic reporting
- CLI execution via scripts/reconstruct_textured.py
"""

import json
import subprocess
import sys
from pathlib import Path
import pytest

from packages.contracts.enums import ProcessingStatus
from engines.texture.textured_reconstructor import TexturedReconstructor


class TestTexturedPipelineIntegration:
    """Integration test suite for texture reconstruction and material generation."""

    @pytest.fixture
    def reconstructor(self):
        return TexturedReconstructor(
            sfm_engine="auto",
            device="cpu",
            texture_resolution=(512, 512),
            unwrap_method="auto",
        )

    def test_reconstruct_textured_real_dice(self, reconstructor, tmp_path):
        """Verify texture reconstruction on genuine physical photographs."""
        img_dir = Path("datasets/real_multiview/dice")
        mesh_p = Path("artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb")
        if not img_dir.exists() or not mesh_p.exists():
            pytest.skip("Dice dataset or baseline mesh not available")

        out_dir = tmp_path / "dice_textured"
        result = reconstructor.reconstruct_textured_from_directory(
            image_dir=img_dir,
            output_dir=out_dir,
            mesh_path=mesh_p,
            verify_with_blender=False,
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.registered_views_count >= 2
        assert result.texture_atlas is not None
        assert result.texture_atlas.coverage_ratio > 0.05
        assert result.provenance is not None
        assert result.provenance.percentage_evidence_observed > 50.0

        # Verify asset files exist
        assert Path(result.mesh_glb_path).exists()
        assert Path(result.mesh_obj_path).exists()
        assert Path(result.mesh_mtl_path).exists()
        assert Path(result.texture_atlas.albedo_path).exists()
        assert Path(result.texture_atlas.normal_path).exists()
        assert Path(result.texture_atlas.roughness_path).exists()

        # Check summary manifest
        manifest_p = out_dir / "textured_reconstruction_summary.json"
        assert manifest_p.exists()
        data = json.loads(manifest_p.read_text(encoding="utf-8"))
        assert data["status"] == "completed"

    def test_reconstruct_textured_with_masks(self, reconstructor, tmp_path):
        """Verify texture reconstruction on multi-view images with foreground masks."""
        img_dir = Path("datasets/multiview/flashlight/images")
        mask_dir = Path("datasets/multiview/flashlight/masks")
        mesh_p = Path("artifacts/phase01c6/benchmarks/TC02_flashlight_masked/mesh/mesh.glb")
        if not img_dir.exists() or not mesh_p.exists():
            pytest.skip("Flashlight dataset or baseline mesh not available")

        out_dir = tmp_path / "flashlight_textured"
        result = reconstructor.reconstruct_textured_from_directory(
            image_dir=img_dir,
            output_dir=out_dir,
            mesh_path=mesh_p,
            mask_dir=mask_dir,
            verify_with_blender=False,
        )

        assert result.status == ProcessingStatus.COMPLETED
        assert result.registered_views_count >= 2
        assert result.provenance.percentage_evidence_observed > 40.0
        assert Path(result.mesh_glb_path).exists()

    def test_unsuitable_single_view_rejection(self, reconstructor, tmp_path):
        """Verify graceful failure and diagnostics on unsuitable single-view input."""
        unsuitable_dir = Path("datasets/multiview/unsuitable/single_view")
        if not unsuitable_dir.exists():
            pytest.skip("unsuitable dataset not available")

        out_dir = tmp_path / "unsuitable_textured"
        result = reconstructor.reconstruct_textured_from_directory(
            image_dir=unsuitable_dir,
            output_dir=out_dir,
            verify_with_blender=False,
        )

        assert result.status == ProcessingStatus.FAILED
        assert len(result.error_messages) > 0
        assert (out_dir / "textured_reconstruction_summary.json").exists()

    def test_cli_help(self):
        """Test CLI --help displays flags and exits with 0."""
        cmd = [sys.executable, "scripts/reconstruct_textured.py", "--help"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 0
        assert "UV Mapping" in res.stdout

    def test_cli_unsuitable_exit_code(self, tmp_path):
        """Test CLI rejects unsuitable collection with exit code 1."""
        unsuitable_dir = "datasets/multiview/unsuitable/single_view"
        out_dir = tmp_path / "cli_unsuitable"
        cmd = [
            sys.executable,
            "scripts/reconstruct_textured.py",
            "--input", unsuitable_dir,
            "--output", str(out_dir),
            "--no-blender",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode == 1
        assert (out_dir / "textured_reconstruction_summary.json").exists()
