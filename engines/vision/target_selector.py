"""
engines/vision/target_selector.py

Target Object Selector resolving target ambiguity across multiple detected objects.
Supports explicit selection by ID, manual bounding box input, user label override,
and reversible automatic heuristic suggestion.
"""

import logging
import uuid
from typing import List, Optional, Tuple

from engines.vision.base import BaseTargetSelector
from packages.contracts.enums import ObjectCategory, SelectionMode, DetectionMethod, ProvenanceSource
from packages.contracts.models import ObjectDetection, TargetSelection

logger = logging.getLogger("ObjectForge.TargetSelector")


class TargetSelector(BaseTargetSelector):
    """
    Manages target object selection for downstream 3D reconstruction.
    Guarantees suggestions are explicitly labeled as reversible and never assumes
    the largest bounding box is automatically the user's intended target.
    """

    def select_target(
        self,
        detections: List[ObjectDetection],
        target_id: Optional[str] = None,
        manual_bbox: Optional[Tuple[float, float, float, float]] = None,
        user_label: Optional[str] = None,
        user_category: Optional[ObjectCategory] = None,
    ) -> Tuple[Optional[ObjectDetection], TargetSelection]:
        """
        Resolves the primary reconstruction target.
        """
        # Case 1: Explicit manual bounding box supplied by user
        if manual_bbox is not None:
            ymin, xmin, ymax, xmax = manual_bbox
            if not (0.0 <= ymin < ymax <= 1.0 and 0.0 <= xmin < xmax <= 1.0):
                raise ValueError(f"Invalid normalized manual bounding box: {manual_bbox}. Must satisfy 0 <= min < max <= 1.")

            label = user_label or "manual_target_object"
            cat = user_category or ObjectCategory.UNKNOWN

            custom_det = ObjectDetection(
                id=f"det_manual_{uuid.uuid4().hex[:6]}",
                evidence_id=detections[0].evidence_id if detections else "ev_manual",
                label=label,
                category=cat,
                confidence=1.0,  # User-ground-truth confidence
                bounding_box_2d=manual_bbox,
                is_target=True,
                is_user_confirmed=True,
                detection_method=DetectionMethod.MANUAL_SELECTION,
                source_type=ProvenanceSource.USER_PROVIDED,
                warnings=["Manual user-specified target bounding box."],
            )

            target_sel = TargetSelection(
                selected_detection_id=custom_det.id,
                manual_bounding_box_2d=manual_bbox,
                user_label=label,
                user_category=cat,
                selection_mode=SelectionMode.MANUAL_BOUNDING_BOX,
                is_reversible=True,
            )
            logger.info(f"Target selected via manual bounding box {manual_bbox}: {label}")
            return custom_det, target_sel

        # Case 2: Target ID selected by user
        if target_id is not None:
            for det in detections:
                if det.id == target_id:
                    det.is_target = True
                    det.is_user_confirmed = True
                    if user_label:
                        det.label = user_label
                    if user_category:
                        det.category = user_category

                    target_sel = TargetSelection(
                        selected_detection_id=det.id,
                        user_label=det.label,
                        user_category=det.category,
                        selection_mode=SelectionMode.USER_SELECTED,
                        is_reversible=True,
                    )
                    logger.info(f"Target selected via explicit ID {target_id}: {det.label}")
                    return det, target_sel

            logger.warning(f"Target ID {target_id} not found in available detections. Falling back to suggestion.")

        # Case 3: Target label requested by user
        if user_label is not None:
            matching = [d for d in detections if user_label.lower() in d.label.lower()]
            if matching:
                # Pick highest confidence match
                best = max(matching, key=lambda d: d.confidence)
                best.is_target = True
                best.is_user_confirmed = True
                target_sel = TargetSelection(
                    selected_detection_id=best.id,
                    user_label=user_label,
                    user_category=best.category,
                    selection_mode=SelectionMode.USER_SELECTED,
                    is_reversible=True,
                )
                logger.info(f"Target selected via user label match '{user_label}': {best.id}")
                return best, target_sel

        # Case 4: Reversible Automatic Suggestion
        if not detections:
            logger.info("No detections available for target selection.")
            target_sel = TargetSelection(
                selected_detection_id=None,
                selection_mode=SelectionMode.AUTOMATIC_SUGGESTION,
                is_reversible=True,
            )
            return None, target_sel

        # Score detections based on centrality and confidence (NOT just area!)
        scored = []
        for det in detections:
            ymin, xmin, ymax, xmax = det.bounding_box_2d
            cx = (xmin + xmax) / 2.0
            cy = (ymin + ymax) / 2.0
            center_dist = ((cx - 0.5) ** 2 + (cy - 0.5) ** 2) ** 0.5
            centrality = max(0.0, 1.0 - (center_dist / 0.707))
            score = 0.6 * det.confidence + 0.4 * centrality
            scored.append((score, det))

        scored.sort(key=lambda x: x[0], reverse=True)
        suggested = scored[0][1]

        # Reset target flags and set on suggested
        for d in detections:
            d.is_target = (d.id == suggested.id)

        target_sel = TargetSelection(
            selected_detection_id=suggested.id,
            user_label=suggested.label,
            user_category=suggested.category,
            selection_mode=SelectionMode.AUTOMATIC_SUGGESTION,
            is_reversible=True,
        )
        logger.info(f"Automatic target suggestion: {suggested.label} ({suggested.id}) score={scored[0][0]:.3f}")
        return suggested, target_sel
