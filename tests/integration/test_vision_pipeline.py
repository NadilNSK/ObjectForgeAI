"""
tests/integration/test_vision_pipeline.py

Integration tests for ObjectForge AI Phase 01C.2 Intelligent Object Recognition.
Validates real pretrained neural model loading, open-vocabulary inference,
end-to-end artifact generation, and error handling.
"""

import json
from pathlib import Path
import pytest

from engines.vision.factory import VisionEngineFactory
from packages.contracts.enums import ObjectCategory, DetectionMethod
from packages.contracts.models import ObjectDetection
from scripts.analyze_object import analyze_single_image

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def test_model_manager_checkpoint_verification():
    """Confirms official YOLO checkpoints exist and are loadable."""
    mm = VisionEngineFactory.create_model_manager(default_device="cpu")
    yolo_path = mm.get_model_path("yolov8n")
    world_path = mm.get_model_path("yolov8s-worldv2")

    assert yolo_path.exists(), f"Missing {yolo_path}"
    assert world_path.exists(), f"Missing {world_path}"
    assert yolo_path.stat().st_size > 5_000_000
    assert world_path.stat().st_size > 20_000_000


def test_real_yolo_detection_on_sample_chair():
    """Runs actual inference using YOLOv8n on chair.png and verifies true confidence."""
    chair_path = PROJECT_ROOT / "datasets" / "sample_inputs" / "chair.png"
    assert chair_path.exists(), "Sample chair image missing"

    detector = VisionEngineFactory.create_detector(device="cpu")
    detections = detector.detect_from_path(chair_path, confidence_threshold=0.20)

    assert len(detections) >= 1
    chair_det = next((d for d in detections if d.label.lower() == "chair"), None)
    assert chair_det is not None, "Failed to detect chair in sample_inputs/chair.png"
    assert chair_det.confidence >= 0.20
    assert chair_det.category == ObjectCategory.FURNITURE
    assert chair_det.detection_method == DetectionMethod.STANDARD_YOLO

    ymin, xmin, ymax, xmax = chair_det.bounding_box_2d
    assert 0.0 <= ymin < ymax <= 1.0
    assert 0.0 <= xmin < xmax <= 1.0


def test_real_open_vocabulary_prompted_detection():
    """Runs real YOLO-World open-vocabulary detection with natural language prompts."""
    chair_path = PROJECT_ROOT / "datasets" / "sample_inputs" / "chair.png"
    detector = VisionEngineFactory.create_open_vocabulary_detector(device="cpu")

    results = detector.detect_queries(
        chair_path,
        text_queries=["chair", "seat", "lamp", "airplane"],
        confidence_threshold=0.08,
    )
    assert len(results) >= 1
    labels = [r.label.lower() for r in results]
    assert "chair" in labels or "seat" in labels


def test_end_to_end_cli_pipeline(tmp_path):
    """Executes full analysis pipeline writing genuine JSON contracts and overlay images."""
    chair_path = PROJECT_ROOT / "datasets" / "sample_inputs" / "chair.png"
    out_dir = tmp_path / "chair_analysis"

    exit_code = analyze_single_image(
        image_path=chair_path,
        output_dir=out_dir,
        device="cpu",
        model_name="yolov8s-worldv2",
        query="chair,seat,legs",
        confidence=0.15,
        target_id=None,
        target_bbox=None,
        quality_profile="standard",
    )
    assert exit_code == 0
    assert (out_dir / "original_preview.png").exists()
    assert (out_dir / "detections_overlay.png").exists()
    assert (out_dir / "detections.json").exists()
    assert (out_dir / "object_analysis.json").exists()
    assert (out_dir / "component_analysis.json").exists()
    assert (out_dir / "capture_recommendations.json").exists()
    assert (out_dir / "inference_metrics.json").exists()
    assert (out_dir / "execution_log.json").exists()

    with open(out_dir / "inference_metrics.json", "r", encoding="utf-8") as f:
        metrics = json.load(f)
        assert metrics["actual_device"] == "cpu"
        assert metrics["target_resolved"] is True
        assert metrics["target_category"] == "furniture"


def test_error_handling_nonexistent_image(tmp_path):
    """Verifies graceful handling of non-existent input files."""
    missing = tmp_path / "nonexistent.png"
    detector = VisionEngineFactory.create_detector(device="cpu")
    with pytest.raises(FileNotFoundError):
        detector.detect_from_path(missing)
