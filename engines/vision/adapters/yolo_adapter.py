"""
engines/vision/adapters/yolo_adapter.py

Adapter wrapping YOLOv8 / YOLOv11 for fast standard 80-class COCO object detection.
"""

import logging
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image

from engines.vision.base import BaseVisionDetector, VisionModelInfo
from engines.vision.model_manager import VisionModelManager
from packages.contracts.enums import ObjectCategory, DetectionMethod, ProvenanceSource
from packages.contracts.models import ObjectDetection

logger = logging.getLogger("ObjectForge.YoloDetectorAdapter")

# Mapping of standard COCO classes to ObjectForge domain ObjectCategory
COCO_CATEGORY_MAP: Dict[str, ObjectCategory] = {
    # Electronics
    "cell phone": ObjectCategory.ELECTRONICS,
    "laptop": ObjectCategory.ELECTRONICS,
    "mouse": ObjectCategory.ELECTRONICS,
    "keyboard": ObjectCategory.ELECTRONICS,
    "remote": ObjectCategory.ELECTRONICS,
    "tv": ObjectCategory.ELECTRONICS,
    "microwave": ObjectCategory.ELECTRONICS,
    "oven": ObjectCategory.ELECTRONICS,
    "toaster": ObjectCategory.ELECTRONICS,
    "refrigerator": ObjectCategory.ELECTRONICS,
    # Furniture
    "chair": ObjectCategory.FURNITURE,
    "couch": ObjectCategory.FURNITURE,
    "bed": ObjectCategory.FURNITURE,
    "dining table": ObjectCategory.FURNITURE,
    "toilet": ObjectCategory.FURNITURE,
    # Tools & Hardware
    "scissors": ObjectCategory.TOOLS,
    "knife": ObjectCategory.TOOLS,
    # Footwear & Apparel
    "backpack": ObjectCategory.APPAREL,
    "umbrella": ObjectCategory.APPAREL,
    "handbag": ObjectCategory.APPAREL,
    "tie": ObjectCategory.APPAREL,
    "suitcase": ObjectCategory.APPAREL,
    # Household
    "bottle": ObjectCategory.HOUSEHOLD,
    "wine glass": ObjectCategory.HOUSEHOLD,
    "cup": ObjectCategory.HOUSEHOLD,
    "fork": ObjectCategory.HOUSEHOLD,
    "spoon": ObjectCategory.HOUSEHOLD,
    "bowl": ObjectCategory.HOUSEHOLD,
    "vase": ObjectCategory.HOUSEHOLD,
    "clock": ObjectCategory.HOUSEHOLD,
    "book": ObjectCategory.HOUSEHOLD,
    # Toys & Collectibles
    "teddy bear": ObjectCategory.TOYS_COLLECTIBLES,
    "sports ball": ObjectCategory.TOYS_COLLECTIBLES,
    "kite": ObjectCategory.TOYS_COLLECTIBLES,
    "skateboard": ObjectCategory.TOYS_COLLECTIBLES,
    "surfboard": ObjectCategory.TOYS_COLLECTIBLES,
    # Vehicles
    "bicycle": ObjectCategory.VEHICLES,
    "car": ObjectCategory.VEHICLES,
    "motorcycle": ObjectCategory.VEHICLES,
    "airplane": ObjectCategory.VEHICLES,
    "bus": ObjectCategory.VEHICLES,
    "train": ObjectCategory.VEHICLES,
    "truck": ObjectCategory.VEHICLES,
    "boat": ObjectCategory.VEHICLES,
}


class YoloDetectorAdapter(BaseVisionDetector):
    """Concrete detector using YOLOv8n."""

    def __init__(
        self,
        model_manager: VisionModelManager,
        model_key: str = "yolov8n",
        device: str = "cpu",
    ):
        self.model_manager = model_manager
        self.model_key = model_key
        self.device = device
        self._model, self._info = self.model_manager.load_model(self.model_key, device=self.device)

    @property
    def model_info(self) -> VisionModelInfo:
        return self._info

    def detect(
        self,
        image_path: Path,
        confidence_threshold: float = 0.25,
        target_labels: Optional[List[str]] = None,
    ) -> List[ObjectDetection]:
        """
        Executes real object detection on image_path.
        Returns validated ObjectDetection contracts with true model confidence.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Input image does not exist: {image_path}")

        with Image.open(image_path) as img:
            w, h = img.size

        if w <= 0 or h <= 0:
            raise ValueError(f"Invalid image dimensions: {w}x{h}")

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
                raw_label = r.names[cls_id]
                conf = float(box.conf[0].item())

                if target_labels and raw_label.lower() not in [l.lower() for l in target_labels]:
                    continue

                xyxy = box.xyxy[0].tolist()  # [xmin, ymin, xmax, ymax] in pixels
                xmin_px, ymin_px, xmax_px, ymax_px = (
                    max(0, int(round(xyxy[0]))),
                    max(0, int(round(xyxy[1]))),
                    min(w, int(round(xyxy[2]))),
                    min(h, int(round(xyxy[3]))),
                )

                # Normalized coordinates (ymin, xmin, ymax, xmax) in [0.0, 1.0]
                ymin_norm = max(0.0, min(1.0, ymin_px / h))
                xmin_norm = max(0.0, min(1.0, xmin_px / w))
                ymax_norm = max(0.0, min(1.0, ymax_px / h))
                xmax_norm = max(0.0, min(1.0, xmax_px / w))

                category = COCO_CATEGORY_MAP.get(raw_label.lower(), ObjectCategory.UNKNOWN)

                det = ObjectDetection(
                    id=f"det_{uuid.uuid4().hex[:8]}",
                    evidence_id=evidence_id,
                    label=raw_label,
                    category=category,
                    confidence=conf,
                    bounding_box_2d=(ymin_norm, xmin_norm, ymax_norm, xmax_norm),
                    pixel_bounding_box=(ymin_px, xmin_px, ymax_px, xmax_px),
                    detection_method=DetectionMethod.STANDARD_YOLO,
                    source_type=ProvenanceSource.MODEL_ESTIMATED,
                    model_name=self._info.model_name,
                    model_version=self._info.revision,
                    is_target=False,
                    is_user_confirmed=False,
                )
                detections.append(det)

        logger.info(f"YOLO detector executed on {image_path.name}: found {len(detections)} objects.")
        return detections
