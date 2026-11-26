"""
engines/segmentation/prompt_manager.py

Coordinates and transforms multimodal prompt formats for segmentation models.
Handles conversions between normalized coordinates [0.0, 1.0] and pixel space,
and constructs structured inputs for bounding box, positive/negative points, and hybrid prompts.
"""

from typing import Dict, List, Optional, Tuple, Any
import numpy as np

from packages.contracts.enums import SegmentationPromptType
from packages.contracts.models import SegmentationPrompt


class PromptManager:
    """
    Manages coordinate transformations and prompt structuring for segmentation engines.
    """

    @staticmethod
    def normalize_box(
        pixel_box: Tuple[int, int, int, int],
        image_width: int,
        image_height: int,
    ) -> Tuple[float, float, float, float]:
        """
        Convert pixel (ymin, xmin, ymax, xmax) to normalized [0.0, 1.0].
        """
        ymin, xmin, ymax, xmax = pixel_box
        return (
            max(0.0, min(1.0, float(ymin) / max(1, image_height))),
            max(0.0, min(1.0, float(xmin) / max(1, image_width))),
            max(0.0, min(1.0, float(ymax) / max(1, image_height))),
            max(0.0, min(1.0, float(xmax) / max(1, image_width))),
        )

    @staticmethod
    def denormalize_box(
        norm_box: Tuple[float, float, float, float],
        image_width: int,
        image_height: int,
    ) -> Tuple[int, int, int, int]:
        """
        Convert normalized (ymin, xmin, ymax, xmax) to pixel (ymin, xmin, ymax, xmax).
        """
        ymin, xmin, ymax, xmax = norm_box
        return (
            max(0, int(round(ymin * image_height))),
            max(0, int(round(xmin * image_width))),
            min(image_height, int(round(ymax * image_height))),
            min(image_width, int(round(xmax * image_width))),
        )

    @staticmethod
    def denormalize_point(
        norm_point: Tuple[float, float],
        image_width: int,
        image_height: int,
    ) -> Tuple[int, int]:
        """
        Convert normalized (y, x) to pixel (y, x).
        """
        y_norm, x_norm = norm_point
        return (
            max(0, min(image_height - 1, int(round(y_norm * image_height)))),
            max(0, min(image_width - 1, int(round(x_norm * image_width)))),
        )

    @classmethod
    def resolve_fastsam_inputs(
        cls,
        prompt: SegmentationPrompt,
        image_width: int,
        image_height: int,
    ) -> Dict[str, Any]:
        """
        Translates a SegmentationPrompt contract into kwargs expected by FastSAMPrompt:
        bboxes: [[x1, y1, x2, y2]] in pixel coordinates
        points: [[x, y], ...] in pixel coordinates
        labels: [1, 0, ...] where 1=positive, 0=negative
        """
        kwargs: Dict[str, Any] = {}

        # 1. Bounding Box
        pixel_box = None
        if prompt.pixel_bounding_box:
            pixel_box = prompt.pixel_bounding_box
        elif prompt.bounding_box:
            pixel_box = cls.denormalize_box(prompt.bounding_box, image_width, image_height)

        if pixel_box:
            ymin, xmin, ymax, xmax = pixel_box
            # Ensure valid bounds
            x1, y1 = max(0, xmin), max(0, ymin)
            x2, y2 = min(image_width, xmax), min(image_height, ymax)
            if x2 > x1 and y2 > y1:
                kwargs["bboxes"] = [[x1, y1, x2, y2]]

        # 2. Points and Labels
        points_list: List[List[int]] = []
        labels_list: List[int] = []

        if prompt.pixel_points and prompt.point_labels:
            for (py, px), lbl in zip(prompt.pixel_points, prompt.point_labels):
                points_list.append([int(px), int(py)])
                labels_list.append(int(lbl))
        elif prompt.points and prompt.point_labels:
            for (p_ynorm, p_xnorm), lbl in zip(prompt.points, prompt.point_labels):
                py, px = cls.denormalize_point((p_ynorm, p_xnorm), image_width, image_height)
                points_list.append([px, py])
                labels_list.append(int(lbl))

        if points_list and labels_list:
            kwargs["points"] = points_list
            kwargs["labels"] = labels_list

        # 3. Text query if open-vocabulary text prompting is supported
        if prompt.text_query:
            kwargs["texts"] = prompt.text_query

        return kwargs
