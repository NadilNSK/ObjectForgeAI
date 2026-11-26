"""
engines/vision/adapters/yolo_world_adapter.py

Adapter wrapping YOLO-World for open-vocabulary zero-shot prompt-driven object detection.
"""

import logging
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image

from engines.vision.base import BaseOpenVocabularyDetector, VisionModelInfo
from engines.vision.model_manager import VisionModelManager
from packages.contracts.enums import ObjectCategory, DetectionMethod, ProvenanceSource
from packages.contracts.models import ObjectDetection

logger = logging.getLogger("ObjectForge.YoloWorldAdapter")

# Semantic category heuristic dictionary for open-vocabulary terms
PROMPT_CATEGORY_RULES: Dict[str, ObjectCategory] = {
    # Tools & Electronics
    "flashlight": ObjectCategory.TOOLS,
    "torch": ObjectCategory.TOOLS,
    "lantern": ObjectCategory.TOOLS,
    "drill": ObjectCategory.TOOLS,
    "wrench": ObjectCategory.TOOLS,
    "screwdriver": ObjectCategory.TOOLS,
    "hammer": ObjectCategory.TOOLS,
    "multimeter": ObjectCategory.ELECTRONICS,
    "gadget": ObjectCategory.ELECTRONICS,
    "sensor": ObjectCategory.ELECTRONICS,
    "battery": ObjectCategory.ELECTRONICS,
    # Furniture & Household
    "chair": ObjectCategory.FURNITURE,
    "armchair": ObjectCategory.FURNITURE,
    "table": ObjectCategory.FURNITURE,
    "desk": ObjectCategory.FURNITURE,
    "stool": ObjectCategory.FURNITURE,
    "teapot": ObjectCategory.HOUSEHOLD,
    "kettle": ObjectCategory.HOUSEHOLD,
    "mug": ObjectCategory.HOUSEHOLD,
    "pitcher": ObjectCategory.HOUSEHOLD,
    "pan": ObjectCategory.HOUSEHOLD,
    # Industrial & Mechanical
    "bracket": ObjectCategory.INDUSTRIAL_PARTS,
    "gear": ObjectCategory.INDUSTRIAL_PARTS,
    "bearing": ObjectCategory.INDUSTRIAL_PARTS,
    "valve": ObjectCategory.INDUSTRIAL_PARTS,
    "cylinder": ObjectCategory.INDUSTRIAL_PARTS,
    "mechanical component": ObjectCategory.INDUSTRIAL_PARTS,
    # Footwear & Apparel
    "shoe": ObjectCategory.FOOTWEAR,
    "boot": ObjectCategory.FOOTWEAR,
    "sneaker": ObjectCategory.FOOTWEAR,
    "sandal": ObjectCategory.FOOTWEAR,
    # Toys
    "robot": ObjectCategory.TOYS_COLLECTIBLES,
    "figurine": ObjectCategory.TOYS_COLLECTIBLES,
    "toy": ObjectCategory.TOYS_COLLECTIBLES,
}


class YoloWorldAdapter(BaseOpenVocabularyDetector):
    """Concrete open-vocabulary detector using YOLO-World."""

    def __init__(
        self,
        model_manager: VisionModelManager,
        model_key: str = "yolov8s-worldv2",
        device: str = "cpu",
    ):
        self.model_manager = model_manager
        self.model_key = model_key
        self.device = device
        self._model, self._info = self.model_manager.load_model(self.model_key, device=self.device)
        self._current_classes: Optional[List[str]] = None

    @property
    def model_info(self) -> VisionModelInfo:
        return self._info

    def detect_prompted(
        self,
        image_path: Path,
        text_queries: List[str],
        confidence_threshold: float = 0.12,
    ) -> List[ObjectDetection]:
        """
        Executes open-vocabulary zero-shot detection on image_path for arbitrary text_queries.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Input image does not exist: {image_path}")

        if not text_queries:
            return []

        with Image.open(image_path) as img:
            w, h = img.size

        # Update vocabulary classes if needed
        clean_queries = [q.strip() for q in text_queries if q.strip()]
        if self._current_classes != clean_queries:
            logger.info(f"Setting YOLO-World vocabulary classes: {clean_queries}")
            self._model.set_classes(clean_queries)
            self._current_classes = clean_queries

        results = self._model.predict(
            str(image_path),
            conf=confidence_threshold,
            device=self.model_manager.get_supported_device(self.device),
            verbose=False,
        )

        detections: List[ObjectDetection] = []
        evidence_id = f"ev_{image_path.stem}"

        for r in results:
            if not hasattr(r, "boxes") or r.boxes is None:
                continue

            for box in r.boxes:
                cls_id = int(box.cls[0].item())
                if cls_id < len(clean_queries):
                    label = clean_queries[cls_id]
                else:
                    label = r.names.get(cls_id, "unknown_object")

                conf = float(box.conf[0].item())
                xyxy = box.xyxy[0].tolist()

                xmin_px, ymin_px, xmax_px, ymax_px = (
                    max(0, int(round(xyxy[0]))),
                    max(0, int(round(xyxy[1]))),
                    min(w, int(round(xyxy[2]))),
                    min(h, int(round(xyxy[3]))),
                )

                ymin_norm = max(0.0, min(1.0, ymin_px / h))
                xmin_norm = max(0.0, min(1.0, xmin_px / w))
                ymax_norm = max(0.0, min(1.0, ymax_px / h))
                xmax_norm = max(0.0, min(1.0, xmax_px / w))

                # Category heuristic
                category = PROMPT_CATEGORY_RULES.get(label.lower(), ObjectCategory.UNKNOWN)

                det = ObjectDetection(
                    id=f"det_{uuid.uuid4().hex[:8]}",
                    evidence_id=evidence_id,
                    label=label,
                    category=category,
                    confidence=conf,
                    bounding_box_2d=(ymin_norm, xmin_norm, ymax_norm, xmax_norm),
                    pixel_bounding_box=(ymin_px, xmin_px, ymax_px, xmax_px),
                    detection_method=DetectionMethod.OPEN_VOCABULARY,
                    source_type=ProvenanceSource.MODEL_ESTIMATED,
                    model_name=self._info.model_name,
                    model_version=self._info.revision,
                    is_target=False,
                    is_user_confirmed=False,
                )
                detections.append(det)

        logger.info(f"YOLO-World prompted detection on {image_path.name}: found {len(detections)} objects.")
        return detections
