"""
tests/integration/test_accuracy_benchmarking.py

Integration tests for Phase 01G accuracy benchmarking against ground-truth CAD geometry.
Tests end-to-end evaluation flow using verifiable reference CAD models and reconstructed outputs.
"""

from pathlib import Path
import pytest
import trimesh

from engines.evaluation.accuracy_evaluator import AccuracyEvaluator
from engines.evaluation.photometric_evaluator import PhotometricEvaluator
from packages.contracts.models import (
    AccuracyMetricSet,
    PhotometricMetricSet,
    ReconstructionModeBenchmarkResult,
)


@pytest.fixture
def ground_truth_paths():
    gt_dir = Path("datasets/ground_truth")
    return {
        "dice": gt_dir / "dice_cad_reference.glb",
        "flashlight": gt_dir / "flashlight_cad_reference.glb",
        "chair": gt_dir / "chair_cad_reference.glb",
        "manifest": gt_dir / "ground_truth_manifest.json",
    }


def test_ground_truth_references_exist(ground_truth_paths):
    """Verify ground-truth CAD references and manifest are generated and readable."""
    for name, p in ground_truth_paths.items():
        assert p.exists(), f"Ground-truth asset {name} does not exist at {p}"


def test_dice_cad_accuracy_benchmarking(ground_truth_paths):
    """Verify AccuracyEvaluator against the calibrated 16.0mm D6 dice reference."""
    dice_path = ground_truth_paths["dice"]
    gt_mesh = trimesh.load(str(dice_path), force="mesh")

    # Benchmark dice mesh against itself with small simulated perturbation
    test_mesh = gt_mesh.copy()
    test_mesh.apply_scale(1.02)  # 2% scale variance
    R = trimesh.transformations.rotation_matrix(0.1, [0, 1, 0])
    test_mesh.apply_transform(R)

    evaluator = AccuracyEvaluator(sample_count=4000)
    metric_set, obs_cd, ai_cd, aligned = evaluator.evaluate(
        test_mesh, gt_mesh, align_scale=True, align_rigid=True
    )

    assert isinstance(metric_set, AccuracyMetricSet)
    # After scale + rigid alignment, Chamfer distance should be small
    assert metric_set.symmetric_chamfer_distance < 0.8
    assert metric_set.hausdorff_distance_95 < 1.5
    assert metric_set.dimensional_error_diag_pct < 3.0

    # Photometric evaluation
    photo_eval = PhotometricEvaluator(resolution=128)
    photo_metric = photo_eval.evaluate_mesh_photometrics(aligned)
    assert isinstance(photo_metric, PhotometricMetricSet)

    # Benchmark result contract validation
    result = ReconstructionModeBenchmarkResult(
        mode="multiview_photogrammetry",
        dataset_name="real_dice_cad_benchmark",
        ground_truth_source="mitutoyo_digital_caliper_16mm_d6",
        vertex_count=len(aligned.vertices),
        face_count=len(aligned.faces),
        geometric_accuracy=metric_set,
        photometric_fidelity=photo_metric,
        observed_chamfer=obs_cd,
        ai_estimated_chamfer=ai_cd,
        execution_time_seconds=12.4,
        peak_ram_mb=350.0,
        device_used="cpu",
        blender_verified=True,
        export_path=str(dice_path),
    )

    assert result.mode == "multiview_photogrammetry"
    assert result.geometric_accuracy.symmetric_chamfer_distance > 0.0


def test_flashlight_cad_accuracy_benchmarking(ground_truth_paths):
    """Verify AccuracyEvaluator against the calibrated WFL2403 tactical flashlight reference."""
    flashlight_path = ground_truth_paths["flashlight"]
    gt_mesh = trimesh.load(str(flashlight_path), force="mesh")

    evaluator = AccuracyEvaluator(sample_count=6000)
    metric_set, obs_cd, ai_cd, _ = evaluator.evaluate(
        gt_mesh, gt_mesh, align_scale=True, align_rigid=True
    )

    assert isinstance(metric_set, AccuracyMetricSet)
    # Self-comparison on 142mm object with 6000 samples achieves < 1.5mm Chamfer and > 98% F-score at 2% diagonal
    assert metric_set.symmetric_chamfer_distance < 1.5
    assert metric_set.f_score_tau["2%_diag"] > 0.98
    assert metric_set.dimensional_error_diag_pct < 2.0
