"""
tests/integration/test_asset_optimization.py

End-to-end integration tests for ObjectForge AI Phase 01F:
Asset optimization, manifold repair, multi-LOD decimation, PBR material baking,
and incompatible prior rejection verification.
"""

import sys
import subprocess
from pathlib import Path
import pytest
import trimesh
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.geometry.asset_optimizer import AssetOptimizer
from engines.hybrid.spatial_aligner import SpatialAligner


def test_end_to_end_asset_optimization_real_dice(tmp_path):
    """Verify end-to-end optimization on verified real physical dice mesh."""
    dice_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC01_real_dice" / "mesh" / "mesh.glb"
    if not dice_mesh.exists():
        pytest.skip("Baseline photogrammetric dice mesh not available")

    out_dir = tmp_path / "dice_optimized"
    optimizer = AssetOptimizer(
        repair_holes=True,
        bake_pbr=True,
        verify_with_blender=False,
    )

    result = optimizer.optimize_asset(
        input_mesh_path=dice_mesh,
        output_dir=out_dir,
        generate_lods=True,
        is_metallic_hint=False,
    )

    assert result.status == ProcessingStatus.COMPLETED
    assert result.initial_topology is not None
    assert result.repaired_topology is not None
    assert len(result.lods) == 5  # LOD0 through LOD4
    assert result.pbr_materials is not None
    assert Path(result.pbr_materials.albedo_path).exists()
    assert (out_dir / "asset_optimization_summary.json").exists()


def test_incompatible_prior_rejection_verification():
    """Verify SpatialAligner correctly rejects radically incompatible generative prior (Chair on Flashlight)."""
    fl_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC02_flashlight_masked" / "mesh" / "mesh.glb"
    chair_prior = PROJECT_ROOT / "artifacts" / "phase01e" / "benchmarks" / "TC05_incompatible_prior" / "triposr_prior" / "model.glb"
    if not fl_mesh.exists() or not chair_prior.exists():
        pytest.skip("Flashlight mesh or chair prior not available")

    fl = trimesh.load(str(fl_mesh))
    fl_t = trimesh.util.concatenate([x for x in fl.geometry.values() if isinstance(x, trimesh.Trimesh)]) if isinstance(fl, trimesh.Scene) else fl

    ch = trimesh.load(str(chair_prior))
    ch_t = trimesh.util.concatenate([x for x in ch.geometry.values() if isinstance(x, trimesh.Trimesh)]) if isinstance(ch, trimesh.Scene) else ch

    aligner = SpatialAligner()
    _, metrics = aligner.align(prior_mesh=ch_t, target_mesh=fl_t)

    assert metrics.is_compatible is False
    assert metrics.compatibility_rejection_reason is not None
    assert "incompatible" in metrics.compatibility_rejection_reason.lower()


def test_excessive_ai_completion_detection(tmp_path):
    """Verify AssetOptimizer flags assets where AI-estimated surfaces exceed 70% threshold."""
    # Create synthetic box where 80% of vertices are colored Cyan (AI estimated)
    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    n_v = len(box.vertices)
    colors = np.zeros((n_v, 4), dtype=np.uint8)
    n_ai = int(n_v * 0.85)
    colors[:n_ai] = [0, 160, 255, 255]      # Cyan (AI Estimated)
    colors[n_ai:] = [35, 205, 35, 255]     # Green (Observed)
    box.visual.vertex_colors = colors

    synthetic_glb = tmp_path / "synthetic_ai_box.glb"
    box.export(str(synthetic_glb))

    out_dir = tmp_path / "opt_ai_box"
    optimizer = AssetOptimizer(verify_with_blender=False)
    result = optimizer.optimize_asset(synthetic_glb, out_dir, generate_lods=False)

    assert result.status == ProcessingStatus.COMPLETED
    assert result.excessive_ai_completion_flagged is True
    assert len(result.actionable_guidance) > 0


def test_cli_optimize_asset_help():
    """Verify CLI --help flag executes cleanly with 0."""
    cmd = [sys.executable, "scripts/optimize_asset.py", "--help"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert proc.returncode == 0
    assert "optimize_asset.py" in proc.stdout
    assert "--lods" in proc.stdout
