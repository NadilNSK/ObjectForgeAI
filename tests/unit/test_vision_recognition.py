"""
tests/unit/test_vision_recognition.py

Unit tests for ObjectForge AI Phase 01C.2 vision subsystem components:
TargetSelector, SaliencyProposalAdapter, CharacteristicAnalyzer,
CaptureGuidanceGenerator, and SemanticUnderstandingEngine.
"""

from pathlib import Path
import pytest
from PIL import Image

from engines.vision.adapters.saliency_adapter import SaliencyProposalAdapter
from engines.vision.characteristic_analyzer import CharacteristicAnalyzer
from engines.vision.guidance import CaptureGuidanceGenerator
from engines.vision.target_selector import TargetSelector
from engines.vision.understanding import SemanticUnderstandingEngine
from packages.contracts.enums import (
    ComponentDetectionStatus,
    DetectionMethod,
    ObjectCategory,
    ProvenanceSource,
    SelectionMode,
    SymmetryType,
)
from packages.contracts.models import (
    CaptureRecommendation,
    ObjectAnalysis,
    ObjectCharacteristics,
    ObjectComponent,
    ObjectDetection,
    TargetSelection,
)


@pytest.fixture
def sample_test_image(tmp_path):
    """Creates a synthetic test image with a high-contrast rectangle."""
    img_path = tmp_path / "test_frame.png"
    img = Image.new("RGB", (200, 200), (255, 255, 255))
    # Draw dark square in center
    for x in range(50, 150):
        for y in range(50, 150):
            img.putpixel((x, y), (20, 30, 40))
    img.save(img_path)
    return img_path


def test_target_selector_automatic_suggestion():
    selector = TargetSelector()
    det1 = ObjectDetection(
        id="det_01",
        evidence_id="ev_01",
        label="chair",
        category=ObjectCategory.FURNITURE,
        confidence=0.85,
        bounding_box_2d=(0.1, 0.1, 0.8, 0.8),
    )
    det2 = ObjectDetection(
        id="det_02",
        evidence_id="ev_01",
        label="laptop",
        category=ObjectCategory.ELECTRONICS,
        confidence=0.60,
        bounding_box_2d=(0.4, 0.4, 0.6, 0.6),
    )

    target, sel = selector.select_target([det1, det2])
    assert target is not None
    assert target.id == "det_01"
    assert target.is_target is True
    assert sel.selection_mode == SelectionMode.AUTOMATIC_SUGGESTION
    assert sel.is_reversible is True


def test_target_selector_explicit_id():
    selector = TargetSelector()
    det1 = ObjectDetection(
        id="det_01",
        evidence_id="ev_01",
        label="chair",
        confidence=0.90,
        bounding_box_2d=(0.1, 0.1, 0.8, 0.8),
    )
    det2 = ObjectDetection(
        id="det_02",
        evidence_id="ev_01",
        label="flashlight",
        confidence=0.75,
        bounding_box_2d=(0.3, 0.3, 0.7, 0.7),
    )

    target, sel = selector.select_target([det1, det2], target_id="det_02")
    assert target is not None
    assert target.id == "det_02"
    assert target.label == "flashlight"
    assert sel.selection_mode == SelectionMode.USER_SELECTED


def test_target_selector_manual_bounding_box():
    selector = TargetSelector()
    bbox = (0.2, 0.25, 0.8, 0.75)
    target, sel = selector.select_target([], manual_bbox=bbox, user_label="custom_part")
    assert target is not None
    assert target.label == "custom_part"
    assert target.bounding_box_2d == bbox
    assert target.detection_method == DetectionMethod.MANUAL_SELECTION
    assert target.source_type == ProvenanceSource.USER_PROVIDED
    assert sel.selection_mode == SelectionMode.MANUAL_BOUNDING_BOX


def test_target_selector_invalid_manual_bbox():
    selector = TargetSelector()
    with pytest.raises(ValueError):
        selector.select_target([], manual_bbox=(0.8, 0.5, 0.2, 0.9))  # ymin > ymax


def test_characteristic_analyzer_on_synthetic_image(sample_test_image):
    analyzer = CharacteristicAnalyzer()
    chars = analyzer.analyze_crop(sample_test_image, (0.2, 0.2, 0.8, 0.8))
    assert chars.aspect_ratio > 0.0
    assert 0.0 <= chars.brightness_mean <= 1.0
    assert 0.0 <= chars.edge_density <= 1.0
    assert len(chars.dominant_colors_hex) > 0
    assert len(chars.itemized_properties) >= 4


def test_saliency_proposal_adapter(sample_test_image):
    adapter = SaliencyProposalAdapter()
    proposals = adapter.detect(sample_test_image)
    assert len(proposals) >= 1
    top = proposals[0]
    assert top.detection_method == DetectionMethod.SALIENT_PROPOSAL
    assert top.category == ObjectCategory.UNKNOWN
    assert 0.0 <= top.bounding_box_2d[0] < top.bounding_box_2d[2] <= 1.0


def test_capture_guidance_generator():
    generator = CaptureGuidanceGenerator()
    det = ObjectDetection(
        id="det_flash",
        evidence_id="ev_01",
        label="LED Flashlight",
        category=ObjectCategory.TOOLS,
        confidence=0.88,
        bounding_box_2d=(0.3, 0.1, 0.7, 0.9),
    )
    analysis = ObjectAnalysis(
        id="ana_01",
        target_detection_id="det_flash",
        detected_category=ObjectCategory.TOOLS,
        detailed_description="Flashlight analysis",
    )
    recs = generator.generate_guidance(analysis, det)
    assert len(recs) >= 3
    titles = [r.title.lower() for r in recs]
    assert any("360" in t for t in titles)
    assert any("emitter" in t or "lens" in t for t in titles)


def test_semantic_understanding_provenance_attribution(sample_test_image):
    engine = SemanticUnderstandingEngine(device="cpu")
    det = ObjectDetection(
        id="det_test",
        evidence_id="ev_01",
        label="Wooden Chair",
        category=ObjectCategory.FURNITURE,
        confidence=0.82,
        bounding_box_2d=(0.1, 0.1, 0.9, 0.9),
    )
    analysis = engine.analyze_from_path(sample_test_image, det)
    assert analysis.detected_category == ObjectCategory.FURNITURE
    assert analysis.provenance == ProvenanceSource.MODEL_ESTIMATED
    assert analysis.material_estimate.source_type == ProvenanceSource.HEURISTIC_ESTIMATE
    assert len(analysis.material_estimate.uncertainty_notes) > 0
