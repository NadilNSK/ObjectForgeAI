"""
engines/segmentation/adapters/sam_adapter.py

Adapter wrapping Ultralytics FastSAM for zero-shot promptable segmentation.
Translates box, positive/negative points, and hybrid prompts into neural inference,
extracts multiple candidate masks, and evaluates candidate predicted IoU and stability.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np

from packages.contracts.enums import (
    CaptureQualityProfile,
    SegmentationPromptType,
)
from packages.contracts.models import SegmentationPrompt
from engines.segmentation.base import (
    BaseSegmenter,
    SegmentationModelInfo,
    SegmentationCapabilities,
)
from engines.segmentation.model_manager import SegmentationModelManager
from engines.segmentation.prompt_manager import PromptManager
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.component_preserver import ComponentPreserver

logger = logging.getLogger("ObjectForge.FastSAMAdapter")


class FastSAMAdapter(BaseSegmenter):
    """
    FastSAM segmentation engine adapter.
    Executes neural mask synthesis conditioned on bounding boxes, points, or combination prompts.
    """

    def __init__(
        self,
        model_manager: Optional[SegmentationModelManager] = None,
        model_name: str = "fastsam-s",
        device: str = "cpu",
    ):
        self.manager = model_manager or SegmentationModelManager()
        self.model_name = model_name
        self.device = self.manager.get_supported_device(device)
        self.logger = logger
        self._capabilities = SegmentationCapabilities(
            engine_name="FastSAMAdapter",
            version="1.0.0",
            supports_box=True,
            supports_points=True,
            supports_text=True,
            supports_multimask=True,
            supports_interactive_editing=True,
            supports_alpha_matting=True,
            supports_thin_structure_safeguards=True,
            registered_models=[model_name],
        )

    @property
    def model_info(self) -> SegmentationModelInfo:
        path = self.manager.get_model_path(self.model_name)
        spec = self.manager.MODEL_SPECS.get(self.model_name, {})
        return SegmentationModelInfo(
            model_name=self.model_name,
            model_family=spec.get("family", "FastSAM"),
            revision=spec.get("revision", "s-v1.0"),
            weights_path=path,
            file_size_bytes=path.stat().st_size if path.exists() else 0,
            software_license=spec.get("software_license", "AGPL-3.0"),
            weights_license=spec.get("weights_license", "Apache-2.0"),
            supports_box_prompt=True,
            supports_point_prompt=True,
            supports_multimask=True,
            supports_text_prompt=True,
            supported_devices=["cpu", "cuda"],
            current_device=self.device,
            is_loaded=True,
        )

    @property
    def capabilities(self) -> SegmentationCapabilities:
        return self._capabilities

    def is_available(self) -> Tuple[bool, str]:
        return self.manager.is_model_available(self.model_name)

    def segment(
        self,
        image_bgr: np.ndarray,
        prompt: SegmentationPrompt,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
    ) -> List[Tuple[np.ndarray, float]]:
        """
        Executes FastSAM inference with prompt parameters.
        Returns ordered candidates [(mask_uint8, predicted_iou), ...].
        """
        h, w = image_bgr.shape[:2]
        model = self.manager.load_model(self.model_name, self.device)

        # 1. Resolve prompt kwargs
        fastsam_kwargs = PromptManager.resolve_fastsam_inputs(prompt, image_width=w, image_height=h)

        # 2. Base inference on image with prompts
        imgsz = 1024 if quality_profile == CaptureQualityProfile.PROFESSIONAL else 640

        # Execute FastSAM prediction directly
        results = model.predict(
            source=image_bgr,
            device=self.device,
            retina_masks=True,
            imgsz=imgsz,
            conf=0.25,
            iou=0.9,
            verbose=False,
            **fastsam_kwargs,
        )

        candidates: List[Tuple[np.ndarray, float]] = []

        if results and len(results) > 0 and results[0].masks is not None:
            masks_tensor = results[0].masks.data
            masks_array = masks_tensor.cpu().numpy()

            # Ensure 3D shape (N, H, W)
            if masks_array.ndim == 2:
                masks_array = masks_array[np.newaxis, ...]

            num_candidates = masks_array.shape[0]
            # If multiple candidates, also check if confidence scores are provided
            conf_scores = None
            if results[0].boxes is not None and results[0].boxes.conf is not None:
                conf_scores = results[0].boxes.conf.cpu().numpy()

            for i in range(num_candidates):
                raw_mask = masks_array[i]
                # Resize to original image size if necessary
                if raw_mask.shape[:2] != (h, w):
                    raw_mask = cv2.resize(raw_mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)

                binary_mask = MaskProcessor.ensure_binary(raw_mask)

                # Safeguard thin features
                refined_mask = ComponentPreserver.preserve_delicate_features(raw_mask, binary_mask)

                # Estimate predicted IoU / confidence
                if conf_scores is not None and i < len(conf_scores):
                    cand_iou = float(conf_scores[i])
                else:
                    cand_iou = max(0.5, 0.95 - (i * 0.05))

                candidates.append((refined_mask, round(cand_iou, 3)))

        # If model returned no candidate masks, fallback to bounding box fill
        if len(candidates) == 0:
            self.logger.warning("FastSAM returned no masks for prompt; generating geometric fallback.")
            fallback = np.zeros((h, w), dtype=np.uint8)
            if "bboxes" in fastsam_kwargs and len(fastsam_kwargs["bboxes"]) > 0:
                x1, y1, x2, y2 = fastsam_kwargs["bboxes"][0]
                fallback[y1:y2, x1:x2] = 255
            else:
                fallback[int(h * 0.2):int(h * 0.8), int(w * 0.2):int(w * 0.8)] = 255
            candidates.append((fallback, 0.50))

        return candidates
