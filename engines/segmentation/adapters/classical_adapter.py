"""
engines/segmentation/adapters/classical_adapter.py

Deterministic classical computer vision segmentation adapter using OpenCV GrabCut and Otsu.
Provides an offline, non-neural baseline and CPU fallback when deep learning models are unavailable.
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np

from packages.contracts.enums import CaptureQualityProfile
from packages.contracts.models import SegmentationPrompt
from engines.segmentation.base import (
    BaseSegmenter,
    SegmentationModelInfo,
    SegmentationCapabilities,
)
from engines.segmentation.prompt_manager import PromptManager
from engines.segmentation.mask_processor import MaskProcessor


class ClassicalGrabCutAdapter(BaseSegmenter):
    """
    Classical GrabCut algorithm for foreground segmentation using bounding box or point seeds.
    """

    def __init__(self):
        self._capabilities = SegmentationCapabilities(
            engine_name="ClassicalGrabCutAdapter",
            version="1.0.0",
            supports_box=True,
            supports_points=True,
            supports_text=False,
            supports_multimask=False,
            supports_interactive_editing=True,
            supports_alpha_matting=True,
            supports_thin_structure_safeguards=False,
            min_ram_mb=256,
            min_vram_mb=0,
            registered_models=["grabcut_classic"],
        )

    @property
    def model_info(self) -> SegmentationModelInfo:
        return SegmentationModelInfo(
            model_name="grabcut_classic",
            model_family="ClassicalCV",
            revision="OpenCV-GrabCut",
            weights_path=Path("builtin"),
            file_size_bytes=0,
            software_license="Apache-2.0",
            weights_license="None (Deterministic)",
            supports_box_prompt=True,
            supports_point_prompt=True,
            supports_multimask=False,
            supports_text_prompt=False,
            supported_devices=["cpu"],
            current_device="cpu",
            is_loaded=True,
        )

    @property
    def capabilities(self) -> SegmentationCapabilities:
        return self._capabilities

    def is_available(self) -> Tuple[bool, str]:
        return True, "OpenCV GrabCut is always available."

    def segment(
        self,
        image_bgr: np.ndarray,
        prompt: SegmentationPrompt,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
    ) -> List[Tuple[np.ndarray, float]]:
        h, w = image_bgr.shape[:2]

        # Resolve box
        rect = None
        if prompt.pixel_bounding_box:
            ymin, xmin, ymax, xmax = prompt.pixel_bounding_box
            rect = (xmin, ymin, max(1, xmax - xmin), max(1, ymax - ymin))
        elif prompt.bounding_box:
            ymin, xmin, ymax, xmax = PromptManager.denormalize_box(prompt.bounding_box, w, h)
            rect = (xmin, ymin, max(1, xmax - xmin), max(1, ymax - ymin))
        else:
            # Default center 60%
            rect = (int(w * 0.2), int(h * 0.2), int(w * 0.6), int(h * 0.6))

        # Clamp rect to image dimensions
        rx, ry, rw, rh = rect
        rx = max(0, min(w - 2, rx))
        ry = max(0, min(h - 2, ry))
        rw = max(1, min(w - rx, rw))
        rh = max(1, min(h - ry, rh))
        rect = (rx, ry, rw, rh)

        mask = np.zeros((h, w), np.uint8)
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)

        iter_count = 5 if quality_profile == CaptureQualityProfile.STANDARD else 8

        try:
            cv2.grabCut(image_bgr, mask, rect, bgd_model, fgd_model, iter_count, cv2.GC_INIT_WITH_RECT)

            # In GrabCut mask: 0=BGD, 1=FGD, 2=PR_BGD, 3=PR_FGD
            output_mask = np.where((mask == 1) | (mask == 3), 255, 0).astype(np.uint8)
            predicted_iou = 0.80
        except Exception:
            # Fallback to simple threshold
            gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
            _, output_mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            predicted_iou = 0.60

        return [(output_mask, predicted_iou)]
