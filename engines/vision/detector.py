"""
engines/vision/detector.py

Unified Object Detector implementing packages.contracts.interfaces.ObjectDetector.
Coordinates fast-path standard detection, open-vocabulary prompt queries,
and salient foreground proposals for unfamiliar objects.
"""

import logging
import time
from pathlib import Path
from typing import List, Optional, Tuple

from engines.vision.adapters.yolo_adapter import YoloDetectorAdapter
from engines.vision.adapters.yolo_world_adapter import YoloWorldAdapter
from engines.vision.adapters.saliency_adapter import SaliencyProposalAdapter
from engines.vision.model_manager import VisionModelManager
from packages.contracts.interfaces import ObjectDetector
from packages.contracts.models import EvidenceItem, ObjectDetection

logger = logging.getLogger("ObjectForge.UnifiedObjectDetector")


class UnifiedObjectDetector(ObjectDetector):
    """
    Unified 2D object detection engine implementing the formal ObjectDetector contract.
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

        self.yolo_adapter = YoloDetectorAdapter(self.model_manager, model_key="yolov8n", device=device)
        self.world_adapter = YoloWorldAdapter(self.model_manager, model_key="yolov8s-worldv2", device=device)
        self.saliency_adapter = SaliencyProposalAdapter()

    @property
    def engine_id(self) -> str:
        return "unified_vision_detector"

    @property
    def version(self) -> str:
        return "1.0.0"

    def is_available(self) -> Tuple[bool, str]:
        """Verifies checkpoint availability and environment readiness."""
        try:
            p_yolo = self.model_manager.get_model_path("yolov8n")
            p_world = self.model_manager.get_model_path("yolov8s-worldv2")
            if not p_yolo.exists() or not p_world.exists():
                return False, f"Missing checkpoints at {self.model_manager.models_dir}"
            return True, f"Operational on device '{self.model_manager.get_supported_device(self.device)}'"
        except Exception as e:
            return False, str(e)

    def detect(
        self,
        evidence: EvidenceItem,
        confidence_threshold: float = 0.25,
        text_prompt: Optional[str] = None,
    ) -> List[ObjectDetection]:
        """
        Executes object detection satisfying the abstract ObjectDetector interface.
        """
        img_path = Path(evidence.uri)
        return self.detect_from_path(
            img_path,
            confidence_threshold=confidence_threshold,
            text_prompt=text_prompt,
            evidence_id=evidence.id,
        )

    def detect_from_path(
        self,
        image_path: Path,
        confidence_threshold: float = 0.25,
        text_prompt: Optional[str] = None,
        evidence_id: Optional[str] = None,
    ) -> List[ObjectDetection]:
        """
        Executes detection directly from a local image path.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found at {image_path}")

        t0 = time.time()
        detections: List[ObjectDetection] = []

        if text_prompt and text_prompt.strip():
            # Prompted open-vocabulary detection
            queries = [q.strip() for q in text_prompt.split(",") if q.strip()]
            self.logger.info(f"Executing open-vocabulary detection with queries: {queries}")
            detections = self.world_adapter.detect_prompted(
                image_path,
                text_queries=queries,
                confidence_threshold=confidence_threshold,
            )
        else:
            # Fast-path standard COCO detection
            self.logger.info("Executing standard YOLO object detection...")
            detections = self.yolo_adapter.detect(
                image_path,
                confidence_threshold=confidence_threshold,
            )

        # Fallback to saliency if neural detectors returned 0 candidates
        if not detections:
            self.logger.info("Neural detector yielded 0 detections. Invoking saliency contour proposal fallback...")
            detections = self.saliency_adapter.detect(
                image_path,
                confidence_threshold=0.30,
            )

        # Apply custom evidence ID if provided
        if evidence_id:
            for d in detections:
                d.evidence_id = evidence_id

        # Non-maximum suppression / duplicate filtering
        detections = self._suppress_duplicate_boxes(detections, iou_threshold=0.85)

        duration = time.time() - t0
        self.logger.info(f"Detection pipeline completed in {duration:.3f}s: {len(detections)} candidate(s).")
        return detections

    def _suppress_duplicate_boxes(
        self,
        detections: List[ObjectDetection],
        iou_threshold: float = 0.85,
    ) -> List[ObjectDetection]:
        """Filters highly overlapping duplicate detections from identical classes."""
        if len(detections) <= 1:
            return detections

        # Sort descending by confidence
        sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
        kept: List[ObjectDetection] = []

        for candidate in sorted_dets:
            is_dup = False
            for k in kept:
                if candidate.label.lower() == k.label.lower():
                    iou = self._compute_iou_norm(candidate.bounding_box_2d, k.bounding_box_2d)
                    if iou > iou_threshold:
                        is_dup = True
                        break
            if not is_dup:
                kept.append(candidate)

        return kept

    @staticmethod
    def _compute_iou_norm(
        boxA: Tuple[float, float, float, float],
        boxB: Tuple[float, float, float, float],
    ) -> float:
        """Computes IoU between two normalized boxes (ymin, xmin, ymax, xmax)."""
        yminA, xminA, ymaxA, xmaxA = boxA
        yminB, xminB, ymaxB, xmaxB = boxB

        inter_ymin = max(yminA, yminB)
        inter_xmin = max(xminA, xminB)
        inter_ymax = min(ymaxA, ymaxB)
        inter_xmax = min(xmaxA, xmaxB)

        inter_h = max(0.0, inter_ymax - inter_ymin)
        inter_w = max(0.0, inter_xmax - inter_xmin)
        inter_area = inter_h * inter_w

        areaA = max(0.0, ymaxA - yminA) * max(0.0, xmaxA - xminA)
        areaB = max(0.0, ymaxB - yminB) * max(0.0, xmaxB - xminB)

        union_area = areaA + areaB - inter_area
        if union_area <= 0.0:
            return 0.0
        return inter_area / union_area
