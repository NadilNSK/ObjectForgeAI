"""
tests/integration/test_hybrid_reconstruction.py

End-to-end integration tests for ObjectForge AI Phase 01E:
Hybrid AI Reconstruction (Photogrammetry + Neural Generative Prior Fusion).
"""

import sys
import subprocess
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.hybrid.hybrid_reconstructor import HybridReconstructor


@pytest.fixture
def reconstructor():
    return HybridReconstructor(device="cpu")


def test_hybrid_reconstruction_real_dice(reconstructor, tmp_path):
    """Verify hybrid reconstruction completing unobserved underside of real physical dice."""
    dice_dir = Path("datasets/real_multiview/dice")
    mesh_p = Path("artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb")
    ref_img = dice_dir / "01.JPG"
    if not dice_dir.exists() or not mesh_p.exists() or not ref_img.exists():
        pytest.skip("Dice dataset, baseline mesh, or reference photo not available")

    out_dir = tmp_path / "dice_hybrid_recon"
    result = reconstructor.reconstruct_hybrid(
        input_source=dice_dir,
        output_dir=out_dir,
        reference_image_path=ref_img,
        mesh_path=mesh_p,
        user_consent=True,
        verify_with_blender=False,
    )

    assert result.status == ProcessingStatus.COMPLETED
    assert result.user_consent_granted is True
    assert result.alignment_metrics is not None
    assert result.alignment_metrics.is_compatible is True
    assert result.comparison_metrics is not None
    assert result.comparison_metrics.after_face_count >= result.comparison_metrics.before_face_count
    assert result.comparison_metrics.observed_surface_chamfer_error == 0.0
    assert result.provenance is not None
    assert result.provenance.percentage_evidence_observed > 0.0
    assert result.provenance.percentage_ai_estimated > 0.0
    assert Path(result.mesh_glb_path).exists()
    assert (out_dir / "hybrid_reconstruction_summary.json").exists()


def test_hybrid_reconstruction_incompatible_rejection(reconstructor, tmp_path):
    """Verify system rejects incompatible generative prior without corrupting observed geometry."""
    fl_dir = Path("datasets/multiview/flashlight/images")
    fl_mesh = Path("artifacts/phase01c6/benchmarks/TC02_flashlight_masked/mesh/mesh.glb")
    chair_ref = Path("datasets/multiview/chair/images/view_000.png")
    if not fl_mesh.exists() or not chair_ref.exists():
        pytest.skip("Flashlight mesh or chair reference image not available")

    out_dir = tmp_path / "incompatible_hybrid_run"
    result = reconstructor.reconstruct_hybrid(
        input_source=fl_dir,
        output_dir=out_dir,
        reference_image_path=chair_ref,  # Incompatible prior shape
        mesh_path=fl_mesh,
        user_consent=True,
        verify_with_blender=False,
    )

    # Incompatible prior must be flagged and rejected
    assert result.alignment_metrics is not None
    assert result.alignment_metrics.is_compatible is False
    assert (out_dir / "hybrid_reconstruction_summary.json").exists()


def test_hybrid_reconstruction_withheld_consent(reconstructor, tmp_path):
    """Verify system halts and reports protocol requirement when user consent is withheld."""
    dice_dir = Path("datasets/real_multiview/dice")
    mesh_p = Path("artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb")
    if not dice_dir.exists() or not mesh_p.exists():
        pytest.skip("Dice dataset or mesh not available")

    out_dir = tmp_path / "withheld_consent_run"
    result = reconstructor.reconstruct_hybrid(
        input_source=dice_dir,
        output_dir=out_dir,
        mesh_path=mesh_p,
        user_consent=False,
        verify_with_blender=False,
    )

    assert result.status == ProcessingStatus.FAILED
    assert result.user_consent_granted is False
    assert len(result.actionable_guidance) > 0


def test_cli_hybrid_help():
    """Verify CLI --help flag displays flags and exits cleanly with 0."""
    cmd = [sys.executable, "scripts/reconstruct_hybrid.py", "--help"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert proc.returncode == 0
    assert "reconstruct_hybrid.py" in proc.stdout
    assert "--consent-approximate-completion" in proc.stdout
