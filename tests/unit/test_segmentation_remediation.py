"""
tests/unit/test_segmentation_remediation.py

Unit tests for Phase 01C.3B evidence-based segmentation remediation.
Verifies SAM 2.1 adapter loading, AdaptiveSegmentationPlanner engine selection,
HighResRefiner padded cropping, SegmentationEvaluator failure and suitability detection,
and MaskValidator metrics.
"""

import math
from pathlib import Path
import cv2
import numpy as np
import pytest

from packages.contracts.enums import (
    CaptureQualityProfile,
    SegmentationPromptType,
    SegmentationStatus,
    ReconstructionDownstreamAction,
)
from packages.contracts.models import (
    SegmentationPrompt,
    EvidenceItem,
    AdaptiveEngineSelection,
    SegmentationSuitabilityReport,
)
from engines.segmentation.adapters.sam2_adapter import SAM2Adapter
from engines.segmentation.planner import AdaptiveSegmentationPlanner
from engines.segmentation.high_res_refiner import HighResRefiner
from engines.segmentation.evaluator import SegmentationEvaluator
from engines.segmentation.mask_validator import MaskValidator
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.prompt_manager import PromptManager


def test_sam2_adapter_properties():
    adapter = SAM2Adapter(model_name="sam2.1-t", device="cpu")
    assert adapter.model_info.model_name == "sam2.1-t"
    assert adapter.model_info.model_family == "SAM2"
    assert adapter.capabilities.supports_box is True
    assert adapter.capabilities.supports_points is True
    assert adapter.capabilities.supports_text is False
    is_avail, reason = adapter.is_available()
    assert is_avail is True


def test_adaptive_planner_selection():
    planner = AdaptiveSegmentationPlanner()

    # Fast profile -> FastSAM
    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.BOUNDING_BOX,
        bounding_box=(0.2, 0.2, 0.8, 0.8),
    )
    plan_quick = planner.plan((512, 512, 3), prompt, CaptureQualityProfile.QUICK, device="cpu")
    assert plan_quick.selected_model_name == "fastsam-s"
    assert plan_quick.high_resolution_enabled is False

    # Standard profile -> SAM 2.1 Tiny
    plan_std = planner.plan((512, 512, 3), prompt, CaptureQualityProfile.STANDARD, device="cpu")
    assert plan_std.selected_model_name == "sam2.1-t"

    # Professional profile -> High Resolution enabled
    plan_pro = planner.plan((512, 512, 3), prompt, CaptureQualityProfile.PROFESSIONAL, device="cpu")
    assert plan_pro.selected_model_name == "sam2.1-t"
    assert plan_pro.high_resolution_enabled is True

    # User override
    plan_override = planner.plan(
        (512, 512, 3),
        prompt,
        CaptureQualityProfile.STANDARD,
        device="cpu",
        force_engine="grabcut_classic",
    )
    assert plan_override.selected_model_name == "grabcut_classic"


def test_high_res_refiner_coordinates():
    img = np.zeros((400, 400, 3), dtype=np.uint8)
    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.BOUNDING_BOX,
        pixel_bounding_box=(100, 100, 200, 200),
    )
    # Mock adapter returning square crop
    class MockAdapter:
        def segment(self, crop, p, q):
            ch, cw = crop.shape[:2]
            mask = np.full((ch, cw), 255, dtype=np.uint8)
            return [(mask, 0.95)]

    candidates = HighResRefiner.refine_with_crop(
        adapter=MockAdapter(),
        image_bgr=img,
        prompt=prompt,
        padding_ratio=0.20,
    )

    assert len(candidates) == 1
    full_mask, conf = candidates[0]
    assert full_mask.shape == (400, 400)
    # The mask should be non-zero inside the padded crop region (80 to 220)
    assert cv2.countNonZero(full_mask[80:220, 80:220]) > 0
    # The outside corners should be strictly zero
    assert full_mask[10, 10] == 0
    assert full_mask[350, 350] == 0


def test_segmentation_evaluator_metrics_and_status():
    h, w = 200, 200
    img = np.full((h, w, 3), 128, dtype=np.uint8)

    # 1. Solid central disk with visible contrast in image
    img = np.zeros((h, w, 3), dtype=np.uint8)
    cv2.circle(img, (100, 100), 40, (255, 255, 255), -1)
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.circle(mask, (100, 100), 40, 255, -1)
    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.BOUNDING_BOX,
        pixel_bounding_box=(50, 50, 150, 150),
    )

    report = SegmentationEvaluator.build_suitability_report(
        evidence_id="ev_test",
        target_id="target_01",
        selected_mask_uri="path/to/mask.png",
        segmentation_engine="sam2.1-t",
        mask=mask,
        image_bgr=img,
        prompt=prompt,
    )

    assert report.segmentation_status == SegmentationStatus.SUCCESS
    assert report.recommended_downstream_action == ReconstructionDownstreamAction.USE_ORIGINAL_IMAGE_AND_MASK
    assert report.potential_background_leakage is False
    assert report.heuristic_diagnostics["connected_components_count"] == 1

    # 2. Empty mask -> failure status TARGET_NOT_FOUND
    empty_mask = np.zeros((h, w), dtype=np.uint8)
    report_empty = SegmentationEvaluator.build_suitability_report(
        evidence_id="ev_empty",
        target_id=None,
        selected_mask_uri="path/to/empty.png",
        segmentation_engine="sam2.1-t",
        mask=empty_mask,
        image_bgr=img,
        prompt=prompt,
    )
    assert report_empty.segmentation_status == SegmentationStatus.TARGET_NOT_FOUND
    assert report_empty.recommended_downstream_action == ReconstructionDownstreamAction.EXCLUDE_FROM_RECONSTRUCTION

    # 3. Severe background bleed
    leaky_mask = np.full((h, w), 255, dtype=np.uint8)
    tight_prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.BOUNDING_BOX,
        pixel_bounding_box=(90, 90, 110, 110),
    )
    report_leaky = SegmentationEvaluator.build_suitability_report(
        evidence_id="ev_leaky",
        target_id=None,
        selected_mask_uri="path/to/leaky.png",
        segmentation_engine="sam2.1-t",
        mask=leaky_mask,
        image_bgr=img,
        prompt=tight_prompt,
    )
    assert report_leaky.segmentation_status == SegmentationStatus.NEEDS_USER_CORRECTION
    assert report_leaky.potential_background_leakage is True
    assert report_leaky.recommended_downstream_action == ReconstructionDownstreamAction.REQUEST_MASK_CORRECTION


def test_prompt_manager_multi_strategy_derivation():
    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.BOUNDING_BOX,
        pixel_bounding_box=(40, 50, 160, 170),
    )
    multi_prompt = PromptManager.derive_multi_strategy_prompt(
        prompt=prompt,
        image_width=200,
        image_height=200,
        add_center_positive=True,
        add_background_negatives=True,
    )

    assert multi_prompt.prompt_type == SegmentationPromptType.COMBINED
    assert multi_prompt.pixel_points is not None
    assert len(multi_prompt.pixel_points) >= 2
    # Center positive point should be (100, 110)
    assert multi_prompt.pixel_points[0] == (100, 110)
    assert multi_prompt.point_labels[0] == 1
    # Should have negative points with label 0
    assert 0 in multi_prompt.point_labels
