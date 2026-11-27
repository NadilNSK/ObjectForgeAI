"""
tests/unit/test_photometric_evaluator.py

Unit tests for PhotometricEvaluator, silhouette rasterization, IoU, PSNR, SSIM,
and texture coverage metrics (Phase 01G).
"""

import numpy as np
import pytest
import trimesh

from engines.evaluation.photometric_evaluator import (
    compute_mask_iou,
    compute_psnr,
    compute_ssim_grayscale,
    compute_texture_coverage_percentage,
    render_projected_silhouette,
    PhotometricEvaluator,
)
from packages.contracts.models import PhotometricMetricSet


def test_compute_mask_iou():
    """Verify mask IoU logic on perfect overlap, partial overlap, and disjoint masks."""
    mask_a = np.zeros((100, 100), dtype=np.uint8)
    mask_b = np.zeros((100, 100), dtype=np.uint8)

    # Identical empty masks
    assert compute_mask_iou(mask_a, mask_b) == 1.0

    # Overlapping 50x50 squares
    mask_a[20:70, 20:70] = 255
    mask_b[20:70, 20:70] = 255
    assert compute_mask_iou(mask_a, mask_b) == 1.0

    # Disjoint squares
    mask_b[:] = 0
    mask_b[0:20, 0:20] = 255
    assert compute_mask_iou(mask_a, mask_b) == 0.0

    # 50% intersection
    mask_c = np.zeros((100, 100), dtype=np.uint8)
    mask_c[20:70, 20:45] = 255  # half of mask_a
    # intersection = 50 * 25 = 1250
    # union = 50 * 50 = 2500
    # iou = 0.5
    assert compute_mask_iou(mask_a, mask_c) == pytest.approx(0.5, abs=1e-3)


def test_compute_psnr_and_ssim():
    """Verify PSNR and SSIM metrics on clean and noisy synthetic images."""
    img_a = np.ones((64, 64, 3), dtype=np.uint8) * 128
    img_b = img_a.copy()

    # Identical images
    psnr_identical = compute_psnr(img_a, img_b)
    ssim_identical = compute_ssim_grayscale(img_a, img_b)
    assert psnr_identical == 100.0
    assert ssim_identical == pytest.approx(1.0, abs=1e-3)

    # Noisy image
    np.random.seed(42)
    noise = np.random.randint(-15, 15, size=img_a.shape).astype(np.int16)
    img_noisy = np.clip(img_a.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    psnr_noisy = compute_psnr(img_a, img_noisy)
    ssim_noisy = compute_ssim_grayscale(img_a, img_noisy)

    assert 20.0 < psnr_noisy < 40.0
    assert 0.5 < ssim_noisy < 1.0


def test_render_projected_silhouette():
    """Verify orthographic 2D silhouette rasterization on 3D mesh."""
    box = trimesh.creation.box(extents=[10, 10, 10])
    view_dir = np.array([0.0, 1.0, 0.0])

    mask = render_projected_silhouette(box, view_direction=view_dir, resolution=128)

    assert mask.shape == (128, 128)
    assert mask.dtype == np.uint8
    # Center pixel must be covered
    assert mask[64, 64] == 255
    # Corners of canvas must be background (0)
    assert mask[0, 0] == 0
    assert mask[127, 127] == 0


def test_photometric_evaluator_mesh():
    """Verify PhotometricEvaluator produces valid PhotometricMetricSet contract."""
    box = trimesh.creation.box(extents=[10, 10, 10])

    evaluator = PhotometricEvaluator(resolution=128)
    metrics = evaluator.evaluate_mesh_photometrics(box)

    assert isinstance(metrics, PhotometricMetricSet)
    assert 0.0 <= metrics.silhouette_iou <= 1.0
    assert metrics.psnr >= 0.0
    assert 0.0 <= metrics.ssim <= 1.0
    assert 0.0 <= metrics.texture_coverage_pct <= 100.0
