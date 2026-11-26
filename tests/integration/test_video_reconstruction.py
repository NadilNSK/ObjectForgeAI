"""
tests/integration/test_video_reconstruction.py

End-to-end integration tests for ObjectForge AI Phase 01D:
Video-to-3D Reconstruction, Mixed Modalities, and Unsuitable Evidence Rejection.
"""

import sys
import subprocess
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import CaptureQualityProfile, ProcessingStatus
from engines.video.video_reconstructor import VideoReconstructor


@pytest.fixture
def reconstructor():
    return VideoReconstructor(
        profile=CaptureQualityProfile.STANDARD,
        sfm_engine="pycolmap",
        device="cpu",
        texture_resolution=(512, 512),
        unwrap_method="auto",
    )


def test_video_reconstruction_real_dice(reconstructor, tmp_path):
    """Verify end-to-end video reconstruction on real physical dice orbital video."""
    video_p = Path("datasets/videos/dice_orbital.mp4")
    mesh_p = Path("artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb")
    if not video_p.exists() or not mesh_p.exists():
        pytest.skip("Dice orbital video or baseline mesh not available")

    out_dir = tmp_path / "dice_video_reconstruction"
    result = reconstructor.reconstruct_from_video(
        input_source=video_p,
        output_dir=out_dir,
        mesh_path=mesh_p,
        verify_with_blender=False,
    )

    assert result.status == ProcessingStatus.COMPLETED
    assert result.selected_keyframes_count >= 5
    assert result.mesh_glb_path is not None
    assert Path(result.mesh_glb_path).exists()
    assert (out_dir / "video_reconstruction_summary.json").exists()


def test_video_reconstruction_mixed_evidence(reconstructor, tmp_path):
    """Verify reconstruction incorporating mixed video sweep and still photos."""
    mixed_dir = Path("datasets/videos/mixed_dice_evidence")
    mesh_p = Path("artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb")
    if not mixed_dir.exists() or not mesh_p.exists():
        pytest.skip("Mixed dice evidence directory or baseline mesh not available")

    out_dir = tmp_path / "mixed_dice_reconstruction"
    result = reconstructor.reconstruct_from_video(
        input_source=mixed_dir,
        output_dir=out_dir,
        mesh_path=mesh_p,
        verify_with_blender=False,
    )

    assert result.status == ProcessingStatus.COMPLETED
    assert result.selected_keyframes_count >= 5
    assert Path(result.mesh_glb_path).exists()


def test_video_reconstruction_unsuitable_stationary(reconstructor, tmp_path):
    """Verify rejection of stationary video with zero camera parallax."""
    video_p = Path("datasets/videos/unsuitable_stationary.mp4")
    if not video_p.exists():
        pytest.skip("Stationary video fixture not available")

    out_dir = tmp_path / "stationary_rejection"
    result = reconstructor.reconstruct_from_video(
        input_source=video_p,
        output_dir=out_dir,
        verify_with_blender=False,
    )

    assert result.status == ProcessingStatus.FAILED
    assert len(result.actionable_guidance) > 0
    assert (out_dir / "video_reconstruction_summary.json").exists()


def test_video_reconstruction_unsuitable_blurred(reconstructor, tmp_path):
    """Verify rejection of motion-blurred video with actionable guidance."""
    video_p = Path("datasets/videos/unsuitable_blurred.mp4")
    if not video_p.exists():
        pytest.skip("Blurred video fixture not available")

    out_dir = tmp_path / "blurred_rejection"
    result = reconstructor.reconstruct_from_video(
        input_source=video_p,
        output_dir=out_dir,
        verify_with_blender=False,
    )

    assert result.status == ProcessingStatus.FAILED
    assert len(result.actionable_guidance) > 0
    assert any("blur" in g.lower() or "movement" in g.lower() for g in result.actionable_guidance)


def test_cli_video_help():
    """Verify CLI --help flag executes cleanly with 0 returncode."""
    cmd = [sys.executable, "scripts/reconstruct_video.py", "--help"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert proc.returncode == 0
    assert "reconstruct_video.py" in proc.stdout
    assert "--profile" in proc.stdout
    assert "--target-prompt" in proc.stdout
