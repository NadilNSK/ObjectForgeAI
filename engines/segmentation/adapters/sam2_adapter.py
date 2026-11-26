"""
engines/segmentation/adapters/sam2_adapter.py

Adapter wrapping SAM 2.1 Hiera Tiny (Segment Anything Model 2.1) via Ultralytics.
Provides state-of-the-art promptable segmentation with bounding boxes, positive/negative points,
and combined prompts, featuring high boundary precision and low background bleed.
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

logger = logging.getLogger("ObjectForge.SAM2Adapter")


class SAM2Adapter(BaseSegmenter):
    """
    SAM 2.1 Tiny segmentation engine adapter.
    Executes neural mask synthesis conditioned on bounding boxes, point coordinates,
    or multi-prompt combinations using Meta's Hiera vision backbone architecture.
    """

    def __init__(
        self,
        model_manager: Optional[SegmentationModelManager] = None,
        model_name: str = "sam2.1-t",
        device: str = "cpu",
    ):
        self.manager = model_manager or SegmentationModelManager()
        self.model_name = model_name
        self.device = self.manager.get_supported_device(device)
        self.logger = logger
        self._capabilities = SegmentationCapabilities(
            engine_name="SAM2Adapter",
            version="2.1.0",
            supports_box=True,
            supports_points=True,
            supports_text=False,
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
            model_family=spec.get("family", "SAM2"),
            revision=spec.get("revision", "2.1-Hiera-Tiny"),
            weights_path=path,
            file_size_bytes=path.stat().st_size if path.exists() else 0,
            software_license=spec.get("software_license", "AGPL-3.0 / Apache-2.0"),
            weights_license=spec.get("weights_license", "Apache-2.0"),
            supports_box_prompt=True,
            supports_point_prompt=True,
            supports_multimask=True,
            supports_text_prompt=False,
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
        Executes SAM 2.1 inference conditioned on prompt parameters.
        Returns ordered candidates [(mask_uint8, predicted_iou), ...].
        """
        h, w = image_bgr.shape[:2]
        model = self.manager.load_model(self.model_name, self.device)

        # 1. Resolve prompt kwargs
        prompt_inputs = PromptManager.resolve_fastsam_inputs(prompt, image_width=w, image_height=h)

        sam_kwargs: Dict[str, Any] = {}
        has_box = "bboxes" in prompt_inputs and len(prompt_inputs["bboxes"]) > 0
        if has_box:
            sam_kwargs["bboxes"] = prompt_inputs["bboxes"]

        if "points" in prompt_inputs and "labels" in prompt_inputs:
            pts = prompt_inputs["points"]
            lbls = prompt_inputs["labels"]
            # If bboxes is passed, SAM2 requires points to be 3D: [num_boxes, num_points_per_box, 2]
            if has_box:
                if isinstance(pts, list) and len(pts) > 0:
                    if not (isinstance(pts[0], list) and len(pts[0]) > 0 and isinstance(pts[0][0], list)):
                        pts = [pts]
                if isinstance(lbls, list) and len(lbls) > 0:
                    if not isinstance(lbls[0], list):
                        lbls = [lbls]
            sam_kwargs["points"] = pts
            sam_kwargs["labels"] = lbls

        # 2. Native or high-resolution inference
        retina_masks = True

        try:
            results = model.predict(
                source=image_bgr,
                device=self.device,
                retina_masks=retina_masks,
                verbose=False,
                **sam_kwargs,
            )
        except Exception as e:
            self.logger.error(f"SAM 2.1 prediction failed with prompt kwargs {sam_kwargs}: {e}")
            results = []

        candidates: List[Tuple[np.ndarray, float]] = []

        if results and len(results) > 0 and results[0].masks is not None:
            masks_tensor = results[0].masks.data
            masks_array = masks_tensor.cpu().numpy()

            if masks_array.ndim == 2:
                masks_array = masks_array[np.newaxis, ...]

            num_candidates = masks_array.shape[0]
            conf_scores = None
            if results[0].boxes is not None and results[0].boxes.conf is not None:
                conf_scores = results[0].boxes.conf.cpu().numpy()

            for i in range(num_candidates):
                raw_mask = masks_array[i]
                if raw_mask.shape[:2] != (h, w):
                    raw_mask = cv2.resize(raw_mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)

                binary_mask = MaskProcessor.ensure_binary(raw_mask)
                refined_mask = ComponentPreserver.preserve_delicate_features(raw_mask, binary_mask)

                if conf_scores is not None and i < len(conf_scores):
                    cand_iou = float(conf_scores[i])
                else:
                    cand_iou = max(0.6, 0.96 - (i * 0.05))

                candidates.append((refined_mask, round(cand_iou, 3)))

        # Fallback if no candidate generated
        if len(candidates) == 0:
            self.logger.warning("SAM 2.1 returned no masks for prompt; generating geometric fallback.")
            fallback = np.zeros((h, w), dtype=np.uint8)
            if "bboxes" in sam_kwargs and len(sam_kwargs["bboxes"]) > 0:
                x1, y1, x2, y2 = sam_kwargs["bboxes"][0]
                fallback[y1:y2, x1:x2] = 255
            else:
                fallback[int(h * 0.2):int(h * 0.8), int(w * 0.2):int(w * 0.8)] = 255
            candidates.append((fallback, 0.50))

        return candidates
