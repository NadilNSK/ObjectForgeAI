"""
engines/vision/adapters/saliency_adapter.py

Foreground saliency and contour analysis fallback adapter.
Generates candidate bounding boxes for novel, unfamiliar, or unclassified objects
where neural class-specific detectors produce zero confident detections.
"""

import logging
import uuid
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image

from engines.vision.base import BaseVisionDetector, VisionModelInfo
from packages.contracts.enums import ObjectCategory, DetectionMethod, ProvenanceSource
from packages.contracts.models import ObjectDetection

logger = logging.getLogger("ObjectForge.SaliencyProposalAdapter")


class SaliencyProposalAdapter(BaseVisionDetector):
    """Fallback detector using Otsu thresholding and morphological edge contour analysis."""

    def __init__(self):
        self._info = VisionModelInfo(
            model_name="opencv_salient_contour_proposal",
            model_family="HeuristicSaliency",
            revision="1.0.0",
            weights_path=Path("heuristic"),
            file_size_bytes=0,
            software_license="Apache-2.0 / BSD-3",
            weights_license="None (Deterministic Heuristic)",
            is_open_vocabulary=True,
            supported_devices=["cpu"],
            current_device="cpu",
            is_loaded=True,
        )

    @property
    def model_info(self) -> VisionModelInfo:
        return self._info

    def detect(
        self,
        image_path: Path,
        confidence_threshold: float = 0.3,
        target_labels: None = None,
    ) -> List[ObjectDetection]:
        """
        Extracts salient foreground proposals for unfamiliar objects.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        img_bgr = cv2.imread(str(image_path))
        if img_bgr is None:
            raise ValueError(f"Failed to read image via OpenCV: {image_path}")

        h, w = img_bgr.shape[:2]
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

        # 1. Background contrast detection via Otsu
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # Check if inverse threshold or standard threshold gives a better foreground
        fg_ratio = np.count_nonzero(thresh) / (w * h)
        if fg_ratio > 0.85 or fg_ratio < 0.05:
            # Revert threshold polarity
            thresh = cv2.bitwise_not(thresh)

        # 2. Morphological close to bridge internal gaps
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)

        # 3. Contour detection
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        detections: List[ObjectDetection] = []
        evidence_id = f"ev_{image_path.stem}"

        total_area = float(w * h)
        min_area = total_area * 0.02  # At least 2% of frame
        max_area = total_area * 0.98  # Less than 98% (not entire frame border)

        valid_contours = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if min_area <= area <= max_area:
                valid_contours.append((area, cnt))

        # Sort descending by area
        valid_contours.sort(key=lambda x: x[0], reverse=True)

        for idx, (area, cnt) in enumerate(valid_contours[:3]):  # Top 3 salient proposals
            x, y, bw, bh = cv2.boundingRect(cnt)
            xmin_px, ymin_px, xmax_px, ymax_px = x, y, x + bw, y + bh

            ymin_norm = max(0.0, min(1.0, ymin_px / h))
            xmin_norm = max(0.0, min(1.0, xmin_px / w))
            ymax_norm = max(0.0, min(1.0, ymax_px / h))
            xmax_norm = max(0.0, min(1.0, xmax_px / w))

            # Saliency confidence heuristic based on area and centrality
            cx_norm = (xmin_norm + xmax_norm) / 2.0
            cy_norm = (ymin_norm + ymax_norm) / 2.0
            center_dist = np.sqrt((cx_norm - 0.5) ** 2 + (cy_norm - 0.5) ** 2)
            centrality_score = max(0.0, 1.0 - (center_dist / 0.707))
            coverage_score = min(1.0, area / (total_area * 0.5))
            heuristic_conf = float(0.40 + 0.35 * centrality_score + 0.15 * coverage_score)

            det = ObjectDetection(
                id=f"det_salient_{uuid.uuid4().hex[:6]}",
                evidence_id=evidence_id,
                label="unidentified_physical_object",
                category=ObjectCategory.UNKNOWN,
                confidence=round(heuristic_conf, 3),
                bounding_box_2d=(ymin_norm, xmin_norm, ymax_norm, xmax_norm),
                pixel_bounding_box=(ymin_px, xmin_px, ymax_px, xmax_px),
                detection_method=DetectionMethod.SALIENT_PROPOSAL,
                source_type=ProvenanceSource.HEURISTIC_ESTIMATE,
                model_name=self._info.model_name,
                model_version=self._info.revision,
                is_target=(idx == 0),
                is_user_confirmed=False,
                warnings=[
                    "Object detected via foreground saliency proposal. "
                    "Semantic classification unknown; eligible for reconstruction."
                ],
            )
            detections.append(det)

        logger.info(f"Saliency adapter on {image_path.name}: proposed {len(detections)} foreground bounding boxes.")
        return detections
