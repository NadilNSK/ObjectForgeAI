"""
engines/vision/component_analyzer.py

Visible Component Decomposition Analyzer for ObjectForge AI.
Evaluates candidate physical sub-components using real open-vocabulary inference.
Never hardcodes component presence; unobserved components are marked unverified.
"""

import logging
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from engines.vision.adapters.yolo_world_adapter import YoloWorldAdapter
from engines.vision.base import BaseComponentAnalyzer
from engines.vision.model_manager import VisionModelManager
from packages.contracts.enums import ComponentDetectionStatus, ProvenanceSource
from packages.contracts.models import ObjectComponent, ObjectDetection

logger = logging.getLogger("ObjectForge.ComponentAnalyzer")

# Candidate component prompt dictionary (Prompt templates only; NOT hardcoded detections)
CATEGORY_COMPONENT_PROMPTS: Dict[str, List[str]] = {
    "flashlight": [
        "emitter head",
        "lens",
        "power button",
        "grip",
        "rear cap",
        "wrist strap",
        "pocket clip",
        "main body",
    ],
    "chair": [
        "seat",
        "backrest",
        "chair leg",
        "armrest",
    ],
    "shoe": [
        "sole",
        "upper",
        "shoelace",
        "heel",
        "toe",
    ],
    "teapot": [
        "spout",
        "handle",
        "lid",
        "body",
    ],
    "robot": [
        "robot head",
        "torso",
        "robot arm",
        "robot leg",
    ],
    "mechanical component": [
        "mounting hole",
        "cylindrical shaft",
        "fastener bolt",
        "bracket flange",
    ],
}


class ComponentAnalyzer(BaseComponentAnalyzer):
    """
    Analyzes physical components of an object using real vision-language queries.
    """

    def __init__(
        self,
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
        logger_instance: Optional[logging.Logger] = None,
    ):
        self.logger = logger_instance or logger
        self.model_manager = model_manager or VisionModelManager(default_device=device)
        self.device = device
        self.adapter = YoloWorldAdapter(self.model_manager, model_key="yolov8s-worldv2", device=device)

    def analyze_components(
        self,
        image_path: Path,
        target_detection: ObjectDetection,
        candidate_components: Optional[List[str]] = None,
        confidence_threshold: float = 0.10,
    ) -> List[ObjectComponent]:
        """
        Executes real component localization on the image.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found at {image_path}")

        label_lower = target_detection.label.lower()

        # Select candidate prompts
        candidates: List[str] = []
        if candidate_components:
            candidates = candidate_components
        else:
            for key, prompt_list in CATEGORY_COMPONENT_PROMPTS.items():
                if key in label_lower:
                    candidates = prompt_list
                    break
            if not candidates:
                # Generic component prompts
                candidates = ["main body", "handle", "base", "attachment"]

        self.logger.info(f"Querying visible components for '{target_detection.label}': {candidates}")

        # Execute prompted zero-shot detection
        detections = self.adapter.detect_prompted(
            image_path=image_path,
            text_queries=candidates,
            confidence_threshold=confidence_threshold,
        )

        detected_map: Dict[str, ObjectDetection] = {}
        for d in detections:
            # Check if detection overlaps with or lies inside target bounding box
            if self._box_inside_or_overlaps(d.bounding_box_2d, target_detection.bounding_box_2d):
                name_key = d.label.lower()
                if name_key not in detected_map or d.confidence > detected_map[name_key].confidence:
                    detected_map[name_key] = d

        components: List[ObjectComponent] = []

        # Populate records for all queried candidates
        for cand in candidates:
            cand_key = cand.lower()
            if cand_key in detected_map:
                match = detected_map[cand_key]
                comp = ObjectComponent(
                    id=f"comp_{uuid.uuid4().hex[:6]}",
                    name=cand,
                    description=f"Observed visible component localized via open-vocabulary detection.",
                    confidence=round(match.confidence, 3),
                    is_required_for_completeness=True,
                    visible_in_evidence_ids=[target_detection.evidence_id],
                    bounding_box_2d=match.bounding_box_2d,
                    pixel_bounding_box=match.pixel_bounding_box,
                    status=ComponentDetectionStatus.DETECTED,
                    source_type=ProvenanceSource.MODEL_ESTIMATED,
                )
            else:
                # Not detected with sufficient confidence: mark unverified
                comp = ObjectComponent(
                    id=f"comp_{uuid.uuid4().hex[:6]}",
                    name=cand,
                    description=f"Candidate component prompt; unverified in primary evidence view.",
                    confidence=0.0,
                    is_required_for_completeness=False,
                    visible_in_evidence_ids=[],
                    bounding_box_2d=None,
                    pixel_bounding_box=None,
                    status=ComponentDetectionStatus.CANDIDATE_UNVERIFIED,
                    source_type=ProvenanceSource.HEURISTIC_ESTIMATE,
                )
            components.append(comp)

        detected_count = sum(1 for c in components if c.status == ComponentDetectionStatus.DETECTED)
        self.logger.info(
            f"Component analysis complete for {target_detection.label}: "
            f"{detected_count}/{len(candidates)} verified."
        )
        return components

    @staticmethod
    def _box_inside_or_overlaps(
        box_sub: tuple,
        box_target: tuple,
        overlap_thresh: float = 0.20,
    ) -> bool:
        """Checks if a sub-component box is within or sufficiently overlaps the target box."""
        y1_s, x1_s, y2_s, x2_s = box_sub
        y1_t, x1_t, y2_t, x2_t = box_target

        inter_y1 = max(y1_s, y1_t)
        inter_x1 = max(x1_s, x1_t)
        inter_y2 = min(y2_s, y2_t)
        inter_x2 = min(x2_s, x2_t)

        inter_h = max(0.0, inter_y2 - inter_y1)
        inter_w = max(0.0, inter_x2 - inter_x1)
        inter_area = inter_h * inter_w

        sub_area = max(0.0, y2_s - y1_s) * max(0.0, x2_s - x1_s)
        if sub_area <= 0.0:
            return False

        return (inter_area / sub_area) >= overlap_thresh
