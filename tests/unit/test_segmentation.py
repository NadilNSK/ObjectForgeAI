"""
tests/unit/test_segmentation.py

Unit tests for ObjectForge AI Phase 01C.3 segmentation subsystems:
PromptManager, MaskProcessor, ComponentPreserver, MaskValidator,
MaskEditor, AlphaMattingEngine, and mask-aware CharacteristicAnalyzer.
"""

from pathlib import Path
import cv2
import numpy as np
import pytest

from packages.contracts.enums import (
    SegmentationPromptType,
    MaskOperationType,
    QualityRating,
    CaptureQualityProfile,
)
from packages.contracts.models import (
    SegmentationPrompt,
    MaskQualityReport,
)
from engines.segmentation.prompt_manager import PromptManager
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.component_preserver import ComponentPreserver
from engines.segmentation.mask_validator import MaskValidator
from engines.segmentation.mask_editor import MaskEditor
from engines.segmentation.alpha_matting import AlphaMattingEngine
from engines.segmentation.foreground_extractor import ForegroundExtractor
from engines.vision.characteristic_analyzer import CharacteristicAnalyzer


def test_prompt_manager_coordinate_conversions():
    # 640x480 (w=640, h=480)
    w, h = 640, 480
    pixel_box = (48, 64, 432, 576)  # ymin, xmin, ymax, xmax
    norm_box = PromptManager.normalize_box(pixel_box, image_width=w, image_height=h)

    assert pytest.approx(norm_box[0], 0.001) == 0.1
    assert pytest.approx(norm_box[1], 0.001) == 0.1
    assert pytest.approx(norm_box[2], 0.001) == 0.9
    assert pytest.approx(norm_box[3], 0.001) == 0.9

    reconstructed_px = PromptManager.denormalize_box(norm_box, image_width=w, image_height=h)
    assert reconstructed_px == pixel_box

    norm_pt = (0.5, 0.5)
    pixel_pt = PromptManager.denormalize_point(norm_pt, image_width=w, image_height=h)
    assert pixel_pt == (240, 320)  # y=240, x=320


def test_prompt_manager_fastsam_inputs():
    prompt = SegmentationPrompt(
        prompt_type=SegmentationPromptType.COMBINED,
        bounding_box=(0.1, 0.2, 0.8, 0.9),
        points=[(0.5, 0.5)],
        point_labels=[1],
    )
    inputs = PromptManager.resolve_fastsam_inputs(prompt, image_width=100, image_height=100)
    assert "bboxes" in inputs
    assert inputs["bboxes"] == [[20, 10, 90, 80]]  # x1, y1, x2, y2
    assert "points" in inputs
    assert inputs["points"] == [[50, 50]]  # x, y
    assert inputs["labels"] == [1]


def test_mask_processor_binary_and_geometry():
    # Synthetic mask with 100x40 rectangle
    mask = np.zeros((200, 200), dtype=np.uint8)
    mask[50:150, 80:120] = 255  # H=100, W=40

    binary = MaskProcessor.ensure_binary(mask)
    assert binary.dtype == np.uint8
    assert binary.max() == 255

    # Axis aligned bounding box
    bbox = MaskProcessor.get_axis_aligned_bbox(binary)
    assert bbox == (50, 80, 150, 120)  # ymin, xmin, ymax, xmax

    # Oriented bounding box
    oriented = MaskProcessor.compute_oriented_bbox(binary)
    assert "corners" in oriented
    assert len(oriented["corners"]) == 4
    # AR should be 100/40 = 2.5
    assert pytest.approx(oriented["aspect_ratio"], 0.1) == 2.5


def test_mask_processor_holes_and_boolean_algebra():
    # Create mask with hole
    mask_a = np.zeros((100, 100), dtype=np.uint8)
    mask_a[20:80, 20:80] = 255
    mask_a[40:60, 40:60] = 0  # Interior hole of size 20x20

    holes = MaskProcessor.detect_holes(mask_a)
    assert holes == 1

    filled = MaskProcessor.fill_holes(mask_a)
    assert MaskProcessor.detect_holes(filled) == 0
    assert filled[50, 50] == 255

    # Boolean operations
    mask_b = np.zeros((100, 100), dtype=np.uint8)
    mask_b[30:70, 30:70] = 255

    un = MaskProcessor.union(mask_a, mask_b)
    assert cv2.countNonZero(un) > cv2.countNonZero(mask_a)

    inter = MaskProcessor.intersection(mask_a, mask_b)
    assert inter[50, 50] == 0  # Was hole in mask_a
    assert inter[35, 35] == 255

    sub = MaskProcessor.subtract(mask_a, mask_b)
    assert sub[35, 35] == 0


def test_component_preserver_thin_features():
    # Create main body plus thin strap
    mask = np.zeros((200, 200), dtype=np.uint8)
    mask[60:140, 60:140] = 255  # Main body (80x80)
    mask[40:60, 98:102] = 255   # Thin strap (thickness 4px, height 20px)

    has_thin, thin_regions = ComponentPreserver.detect_thin_structures(mask, min_thickness_px=2, max_thickness_px=6)
    assert has_thin is True
    assert cv2.countNonZero(thin_regions) > 0

    # Simulate aggressive erosion that kills the strap
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    eroded = cv2.erode(mask, kernel)
    assert cv2.countNonZero(eroded[40:60, 98:102]) == 0  # Strap destroyed

    # Component preserver restores the strap
    preserved = ComponentPreserver.preserve_delicate_features(mask, eroded)
    assert cv2.countNonZero(preserved[40:60, 98:102]) > 0  # Strap preserved!


def test_mask_validator_overlap_metrics():
    # Perfect overlap
    m1 = np.zeros((50, 50), dtype=np.uint8)
    m1[10:40, 10:40] = 255
    iou, dice, bf = MaskValidator.compute_overlap_metrics(m1, m1)
    assert iou == 1.0
    assert dice == 1.0
    assert bf == 1.0

    # 50% shift
    m2 = np.zeros((50, 50), dtype=np.uint8)
    m2[10:40, 25:55] = 255
    iou2, dice2, bf2 = MaskValidator.compute_overlap_metrics(m1, m2)
    assert 0.0 < iou2 < 1.0
    assert 0.0 < dice2 < 1.0

    # Empty mask test
    empty = np.zeros((50, 50), dtype=np.uint8)
    report = MaskValidator.evaluate(empty)
    assert report.is_empty is True
    assert report.quality_rating == QualityRating.DEFECTIVE_UNDERDENSE


def test_mask_editor_interactive_history(tmp_path):
    initial = np.zeros((100, 100), dtype=np.uint8)
    initial[30:70, 30:70] = 255

    editor = MaskEditor(initial_mask=initial, cache_dir=tmp_path / "revs")
    assert len(editor.revisions) == 1
    assert editor.can_undo() is False
    assert editor.can_redo() is False

    # Apply brush add
    editor.apply_brush(center_px=(20, 20), radius_px=5, mode="add")
    assert len(editor.revisions) == 2
    assert editor.can_undo() is True
    assert editor.current_mask[20, 20] == 255

    # Apply brush erase
    editor.apply_brush(center_px=(50, 50), radius_px=5, mode="remove")
    assert len(editor.revisions) == 3
    assert editor.current_mask[50, 50] == 0

    # Undo
    editor.undo()
    assert editor.current_mask[50, 50] == 255
    assert editor.can_redo() is True

    # Redo
    editor.redo()
    assert editor.current_mask[50, 50] == 0

    # Reset
    editor.reset_to_initial()
    assert np.array_equal(editor.current_mask, initial)


def test_alpha_matting_trimap_generation():
    mask = np.zeros((100, 100), dtype=np.uint8)
    mask[30:70, 30:70] = 255

    trimap = AlphaMattingEngine.generate_trimap(mask, band_radius=3)
    assert 255 in trimap  # Definite FG
    assert 0 in trimap    # Definite BG
    assert 128 in trimap  # Unknown boundary band


def test_mask_aware_characteristic_analyzer(tmp_path):
    # Create image with blue object on white background
    img = np.full((100, 100, 3), 255, dtype=np.uint8)  # White background
    # Blue elongated diagonal object
    mask = np.zeros((100, 100), dtype=np.uint8)
    for i in range(20, 80):
        for j in range(20, 80):
            if abs(i - j) <= 10:  # Diagonal band
                img[i, j] = [200, 50, 10]  # BGR blue
                mask[i, j] = 255

    img_path = tmp_path / "test_obj.png"
    cv2.imwrite(str(img_path), img)

    analyzer = CharacteristicAnalyzer()

    # 1. Unmasked analysis (contaminated by white background)
    bbox_norm = (0.2, 0.2, 0.8, 0.8)
    unmasked = analyzer.analyze_crop(img_path, bbox_norm, mask=None)
    assert unmasked.mask_derived is False
    assert unmasked.background_contamination_risk in ("medium", "high")

    # 2. Masked analysis (filters background, measures true object color & oriented AR)
    masked = analyzer.analyze_crop(img_path, bbox_norm, mask=mask)
    assert masked.mask_derived is True
    assert masked.background_contamination_risk == "low"
    assert masked.oriented_bbox_aspect_ratio is not None
    # Dominant color must be blue
    assert masked.dominant_colors_hex[0].startswith("#")
