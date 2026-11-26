"""
tests/integration/test_sam2_pipeline.py

Integration tests for SAM 2.1 Hiera Tiny segmentation pipeline and CLI integration.
Verifies real neural tensor execution, candidate contract generation, suitability evaluation,
and comparison artifact generation.
"""

import subprocess
import sys
from pathlib import Path
import cv2
import numpy as np
import pytest

from packages.contracts.enums import (
    CaptureQualityProfile,
    SegmentationPromptType,
    SegmentationStatus,
    ReconstructionDownstreamAction,
    InputModality,
)
from packages.contracts.models import (
    EvidenceItem,
    SegmentationPrompt,
)
from engines.segmentation.factory import SegmentationEngineFactory

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def test_sam2_real_inference_on_flashlight(tmp_path):
    img_path = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
    gt_path = PROJECT_ROOT / "datasets" / "test_suite_phase01c3" / "ground_truth" / "01_flashlight_gt.png"
    out_dir = tmp_path / "sam2_out"

    segmenter = SegmentationEngineFactory.create_segmenter(model_name="sam2.1-t", device="cpu")
    assert segmenter.engine_id == "segmentation_sam2.1-t"

    img_bgr = cv2.imread(str(img_path))
    h, w = img_bgr.shape[:2]

    evidence = EvidenceItem(
        id="ev_flash_int",
        uri=str(img_path.as_posix()),
        filename=img_path.name,
        modality=InputModality.SINGLE_IMAGE,
        format="jpg",
        width=w,
        height=h,
        file_size_bytes=img_path.stat().st_size,
        checksum_sha256="test_sha",
    )

    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.BOUNDING_BOX,
        bounding_box=(0.16, 0.0, 0.84, 1.0),
    )

    result = segmenter.segment_prompt(
        evidence=evidence,
        prompt=prompt,
        output_dir=out_dir,
        quality_profile=CaptureQualityProfile.STANDARD,
        ground_truth_mask_path=gt_path,
        auto_select_engine=False,
    )

    assert result.status == SegmentationStatus.SUCCESS
    assert result.model_name == "sam2.1-t"
    assert Path(result.mask_uri).exists()
    assert result.suitability_report is not None
    assert result.suitability_report.recommended_downstream_action == ReconstructionDownstreamAction.USE_ORIGINAL_IMAGE_AND_MASK
    # IoU must be >= 0.80 (significantly remediating the old 0.6026)
    assert result.quality_report.ground_truth_iou >= 0.80


def test_cli_sam2_and_compare_models(tmp_path):
    input_img = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
    gt_img = PROJECT_ROOT / "datasets" / "test_suite_phase01c3" / "ground_truth" / "01_flashlight_gt.png"
    out_dir = tmp_path / "cli_sam2_comp"

    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "segment_object.py"),
        "--input", str(input_img),
        "--output", str(out_dir),
        "--bbox", "0.16,0.0,0.84,1.0",
        "--model", "sam2.1-t",
        "--reference-mask", str(gt_img),
        "--compare-models",
        "--device", "cpu",
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"CLI execution failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"

    assert (out_dir / "mask_binary.png").exists()
    assert (out_dir / "foreground_rgba.png").exists()
    assert (out_dir / "segmentation_result.json").exists()
    assert (out_dir / "segmentation_suitability_report.json").exists()
    assert (out_dir / "segmentation_suitability_report.md").exists()
    assert (out_dir / "model_comparison" / "comparison_strip.png").exists()


def test_cli_auto_select_engine(tmp_path):
    input_img = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
    out_dir = tmp_path / "cli_auto_out"

    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "segment_object.py"),
        "--input", str(input_img),
        "--output", str(out_dir),
        "--bbox", "0.16,0.0,0.84,1.0",
        "--auto-select-engine",
        "--device", "cpu",
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"CLI auto select failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"

    assert (out_dir / "mask_binary.png").exists()
    assert (out_dir / "segmentation_result.json").exists()
