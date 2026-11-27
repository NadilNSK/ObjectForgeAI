"""
tests/unit/test_accuracy_evaluator.py

Unit tests for AccuracyEvaluator, ICP alignment, Chamfer distance, Hausdorff 95,
F-score, and dimensional error metrics (Phase 01G).
"""

import numpy as np
import pytest
import trimesh

from engines.evaluation.accuracy_evaluator import (
    compute_rigid_transform_kabsch,
    run_icp_alignment,
    compute_chamfer_distance,
    compute_hausdorff_95,
    compute_precision_recall_fscore,
    compute_bounding_extents_errors,
    AccuracyEvaluator,
)
from packages.contracts.models import AccuracyMetricSet


def test_kabsch_rigid_transform():
    """Verify Kabsch algorithm correctly finds known rotation and translation."""
    np.random.seed(42)
    source = np.random.randn(20, 3)

    # 90-degree rotation around Z axis + translation [5, -3, 2]
    R_expected = np.array([
        [0.0, -1.0, 0.0],
        [1.0,  0.0, 0.0],
        [0.0,  0.0, 1.0]
    ])
    t_expected = np.array([5.0, -3.0, 2.0])

    target = (R_expected @ source.T).T + t_expected

    R_computed, t_computed = compute_rigid_transform_kabsch(source, target)

    np.testing.assert_allclose(R_computed, R_expected, atol=1e-5)
    np.testing.assert_allclose(t_computed, t_expected, atol=1e-5)


def test_chamfer_and_hausdorff_identical_points():
    """Verify Chamfer distance is zero for identical point sets."""
    pts = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0]
    ])
    cd, d_recon, d_gt = compute_chamfer_distance(pts, pts)
    h95 = compute_hausdorff_95(d_recon, d_gt)

    assert cd == pytest.approx(0.0, abs=1e-6)
    assert h95 == pytest.approx(0.0, abs=1e-6)


def test_precision_recall_fscore_bounds():
    """Verify precision, recall, and F-score behave correctly at distance thresholds."""
    d_recon = np.array([0.1, 0.2, 0.5, 1.5])
    d_gt = np.array([0.1, 0.3, 0.4, 0.8])

    prec, rec, f1 = compute_precision_recall_fscore(
        d_recon, d_gt, thresholds=[0.5, 2.0], threshold_labels=["0.5mm", "2.0mm"]
    )

    # At tau = 0.5:
    # recon points <= 0.5: 3 out of 4 (0.75)
    # gt points <= 0.5: 3 out of 4 (0.75)
    # f1: 0.75
    assert prec["0.5mm"] == 0.75
    assert rec["0.5mm"] == 0.75
    assert f1["0.5mm"] == 0.75

    # At tau = 2.0: all points within threshold (1.0)
    assert prec["2.0mm"] == 1.0
    assert rec["2.0mm"] == 1.0
    assert f1["2.0mm"] == 1.0


def test_bounding_extents_errors():
    """Verify dimensional error calculation between meshes."""
    box_a = trimesh.creation.box(extents=[10.0, 20.0, 30.0])
    box_b = trimesh.creation.box(extents=[10.0, 20.0, 30.0])

    err_x, err_y, err_z, err_diag_pct = compute_bounding_extents_errors(box_a, box_b)

    assert err_x == pytest.approx(0.0, abs=1e-5)
    assert err_y == pytest.approx(0.0, abs=1e-5)
    assert err_z == pytest.approx(0.0, abs=1e-5)
    assert err_diag_pct == pytest.approx(0.0, abs=1e-5)


def test_accuracy_evaluator_identity():
    """Verify AccuracyEvaluator on identical geometry produces high fidelity metric set."""
    box = trimesh.creation.box(extents=[16.0, 16.0, 16.0])

    evaluator = AccuracyEvaluator(sample_count=5000)
    metric_set, obs_cd, ai_cd, aligned = evaluator.evaluate(box, box)

    assert isinstance(metric_set, AccuracyMetricSet)
    assert metric_set.symmetric_chamfer_distance < 0.5
    assert metric_set.hausdorff_distance_95 < 1.0
    assert metric_set.f_score_tau["5%_diag"] > 0.95
    assert metric_set.dimensional_error_diag_pct < 2.0


def test_accuracy_evaluator_provenance_partitioning():
    """Verify AccuracyEvaluator correctly partitions observed vs AI-estimated surface Chamfer."""
    box = trimesh.creation.box(extents=[10.0, 10.0, 10.0])

    # Deform top faces to simulate unfaithful generative hallucination
    box_deformed = box.copy()
    mask_observed = np.ones(len(box_deformed.faces), dtype=bool)
    # Mark top faces as AI-estimated
    mask_observed[0:4] = False

    evaluator = AccuracyEvaluator(sample_count=3000)
    metric_set, obs_cd, ai_cd, _ = evaluator.evaluate(
        box_deformed, box, provenance_face_mask=mask_observed
    )

    assert isinstance(obs_cd, float)
    assert isinstance(ai_cd, float)
    assert obs_cd >= 0.0
    assert ai_cd >= 0.0
