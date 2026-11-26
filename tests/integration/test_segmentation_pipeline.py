"""
tests/integration/test_segmentation_pipeline.py

Integration tests for ObjectForge AI Phase 01C.3 segmentation subsystem:
UnifiedSegmenter end-to-end execution, multimask candidate generation,
CLI tool integration, interactive revision stack, and error handling.
"""

import json
import subprocess
import sys
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def test_segmentation_cli_basic_box(tmp_path):
    input_img = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
    out_dir = tmp_path / "cli_box_out"

    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "segment_object.py"),
        "--input", str(input_img),
        "--output", str(out_dir),
        "--bbox", "37,0,188,225",
        "--device", "cpu",
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"CLI failed: {res.stderr}"

    # Verify generated artifacts
    assert (out_dir / "mask_binary.png").exists()
    assert (out_dir / "foreground_rgba.png").exists()
    assert (out_dir / "foreground_preview.png").exists()
    assert (out_dir / "foreground_contour.png").exists()
    assert (out_dir / "segmentation_result.json").exists()
    assert (out_dir / "mask_quality_report.json").exists()
    assert (out_dir / "mask_quality_report.md").exists()
    assert (out_dir / "mask_characteristics.json").exists()
    assert (out_dir / "mask_oriented_bbox.json").exists()

    with open(out_dir / "segmentation_result.json", "r", encoding="utf-8") as f:
        data = json.load(f)
        assert data["contract_version"] == "1.0.0"
        assert len(data["candidates"]) >= 1
        assert data["quality_report"]["is_empty"] is False


def test_segmentation_cli_interactive_edits_and_alpha_matting(tmp_path):
    input_img = PROJECT_ROOT / "datasets" / "custom" / "flashlight" / "images (4).jpg"
    out_dir = tmp_path / "cli_edit_out"

    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "segment_object.py"),
        "--input", str(input_img),
        "--output", str(out_dir),
        "--bbox", "0.16,0.0,0.84,1.0",
        "--positive-point", "0.5,0.5",
        "--negative-point", "0.05,0.05",
        "--alpha-matting",
        "--interactive-edit", "filter_noise:50",
        "--interactive-edit", "fill_holes:100",
        "--device", "cpu",
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"CLI failed: {res.stderr}"

    assert (out_dir / "mask_alpha_matte.png").exists()
    assert (out_dir / "revisions").exists()

    with open(out_dir / "segmentation_result.json", "r", encoding="utf-8") as f:
        data = json.load(f)
        assert len(data["revisions"]) >= 3  # Initial + filter_noise + fill_holes


def test_segmentation_cli_nonexistent_input(tmp_path):
    out_dir = tmp_path / "cli_err_out"
    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "segment_object.py"),
        "--input", "datasets/nonexistent_image.png",
        "--output", str(out_dir),
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode != 0
