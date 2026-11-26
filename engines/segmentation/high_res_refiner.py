"""
engines/segmentation/high_res_refiner.py

High-Resolution Context-Padded Cropping Engine for ObjectForge AI.
Extracts localized high-resolution crops around target object boundaries with context padding,
executes sub-pixel segmentation at native neural resolution, and remaps results into the full canvas.
Eliminates downsampling artifacts on small or high-aspect-ratio objects.
"""

import logging
from typing import List, Tuple, Optional
import cv2
import numpy as np

from packages.contracts.enums import CaptureQualityProfile, SegmentationPromptType
from packages.contracts.models import SegmentationPrompt
from engines.segmentation.base import BaseSegmenter
from engines.segmentation.prompt_manager import PromptManager

logger = logging.getLogger("ObjectForge.HighResRefiner")


class HighResRefiner:
    """
    Executes context-padded crop segmentation to preserve fine boundaries.
    """

    @classmethod
    def refine_with_crop(
        cls,
        adapter: BaseSegmenter,
        image_bgr: np.ndarray,
        prompt: SegmentationPrompt,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
        padding_ratio: float = 0.20,
    ) -> List[Tuple[np.ndarray, float]]:
        """
        Executes segmentation on a context-padded crop around the prompt,
        then projects the generated mask back to full image space.
        """
        h, w = image_bgr.shape[:2]

        # 1. Resolve pixel bounding box
        pixel_box = prompt.pixel_bounding_box
        if not pixel_box and prompt.bounding_box:
            pixel_box = PromptManager.denormalize_box(prompt.bounding_box, w, h)

        if not pixel_box:
            # No bounding box available to establish crop bounds; use full image
            return adapter.segment(image_bgr, prompt, quality_profile)

        ymin, xmin, ymax, xmax = pixel_box
        box_h = max(1, ymax - ymin)
        box_w = max(1, xmax - xmin)

        # 2. Add padding to capture contextual boundary without cropping tight edges
        pad_y = int(round(box_h * padding_ratio))
        pad_x = int(round(box_w * padding_ratio))

        crop_ymin = max(0, ymin - pad_y)
        crop_xmin = max(0, xmin - pad_x)
        crop_ymax = min(h, ymax + pad_y)
        crop_xmax = min(w, xmax + pad_x)

        crop_h = crop_ymax - crop_ymin
        crop_w = crop_xmax - crop_xmin

        if crop_h < 10 or crop_w < 10:
            return adapter.segment(image_bgr, prompt, quality_profile)

        # 3. Extract sub-image crop
        crop_bgr = image_bgr[crop_ymin:crop_ymax, crop_xmin:crop_xmax].copy()

        # 4. Map prompt coordinates into crop space
        shifted_pixel_box = (
            ymin - crop_ymin,
            xmin - crop_xmin,
            ymax - crop_ymin,
            xmax - crop_xmin,
        )

        shifted_points = None
        if prompt.pixel_points:
            shifted_points = [
                (py - crop_ymin, px - crop_xmin) for (py, px) in prompt.pixel_points
            ]
        elif prompt.points:
            denorm_pts = [
                PromptManager.denormalize_point(pt, w, h) for pt in prompt.points
            ]
            shifted_points = [
                (py - crop_ymin, px - crop_xmin) for (py, px) in denorm_pts
            ]

        crop_prompt = SegmentationPrompt(
            prompt_type=prompt.prompt_type,
            pixel_bounding_box=shifted_pixel_box,
            bounding_box=PromptManager.normalize_box(shifted_pixel_box, crop_w, crop_h),
            pixel_points=shifted_points,
            point_labels=prompt.point_labels,
            text_query=prompt.text_query,
        )

        # 5. Execute adapter on crop
        crop_candidates = adapter.segment(crop_bgr, crop_prompt, quality_profile)

        # 6. Map crop candidates back into full canvas
        full_candidates: List[Tuple[np.ndarray, float]] = []
        for crop_mask, conf in crop_candidates:
            full_mask = np.zeros((h, w), dtype=np.uint8)
            # Ensure crop mask matches crop shape
            if crop_mask.shape[:2] != (crop_h, crop_w):
                crop_mask = cv2.resize(
                    crop_mask, (crop_w, crop_h), interpolation=cv2.INTER_NEAREST
                )
            full_mask[crop_ymin:crop_ymax, crop_xmin:crop_xmax] = crop_mask
            full_candidates.append((full_mask, conf))

        return full_candidates
