"""
engines/segmentation/planner.py

Adaptive Segmentation Planner for ObjectForge AI.
Analyzes execution profiles, hardware constraints, target resolution, and object characteristics
to choose optimal segmentation backends (SAM 2.1 Hiera Tiny, FastSAM-s, GrabCut) and execution pipelines.
"""

import logging
from typing import Optional, Dict, Any, Tuple
import numpy as np

from packages.contracts.enums import CaptureQualityProfile
from packages.contracts.models import AdaptiveEngineSelection, SegmentationPrompt
from engines.segmentation.model_manager import SegmentationModelManager

logger = logging.getLogger("ObjectForge.AdaptiveSegmentationPlanner")


class AdaptiveSegmentationPlanner:
    """
    Intelligently plans segmentation execution based on profile, hardware, and input geometry.
    """

    def __init__(self, model_manager: Optional[SegmentationModelManager] = None):
        self.manager = model_manager or SegmentationModelManager()
        self.logger = logger

    def plan(
        self,
        image_shape: Tuple[int, int, int],
        prompt: SegmentationPrompt,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
        device: str = "cpu",
        force_engine: Optional[str] = None,
        force_high_resolution: Optional[bool] = None,
    ) -> AdaptiveEngineSelection:
        """
        Computes the optimal engine, model, and execution parameters.
        """
        h, w = image_shape[:2]
        total_pixels = h * w
        supported_device = self.manager.get_supported_device(device)

        # Explicit user override
        if force_engine:
            forced_clean = force_engine.lower().strip()
            if "sam2" in forced_clean:
                is_avail, _ = self.manager.is_model_available("sam2.1-t")
                return AdaptiveEngineSelection(
                    selected_engine_id="segmentation_sam2.1-t",
                    selected_model_name="sam2.1-t",
                    selection_reason=f"User override requested '{force_engine}'.",
                    estimated_vram_mb=2048 if supported_device == "cuda" else 0,
                    estimated_ram_mb=2048,
                    high_resolution_enabled=bool(force_high_resolution) if force_high_resolution is not None else False,
                    fallback_engine_id="grabcut_classic" if not is_avail else None,
                )
            elif "fastsam" in forced_clean:
                return AdaptiveEngineSelection(
                    selected_engine_id="segmentation_fastsam-s",
                    selected_model_name="fastsam-s",
                    selection_reason=f"User override requested '{force_engine}'.",
                    estimated_vram_mb=1024 if supported_device == "cuda" else 0,
                    estimated_ram_mb=1024,
                    high_resolution_enabled=bool(force_high_resolution) if force_high_resolution is not None else False,
                    fallback_engine_id="grabcut_classic",
                )
            elif "grabcut" in forced_clean or "classical" in forced_clean:
                return AdaptiveEngineSelection(
                    selected_engine_id="segmentation_grabcut",
                    selected_model_name="grabcut_classic",
                    selection_reason="Classical GrabCut requested by user override.",
                    estimated_vram_mb=0,
                    estimated_ram_mb=512,
                    high_resolution_enabled=False,
                    fallback_engine_id=None,
                )

        # Check SAM 2.1 Tiny availability
        sam2_avail, _ = self.manager.is_model_available("sam2.1-t")
        fastsam_avail, _ = self.manager.is_model_available("fastsam-s")

        # Profile-driven selection
        if quality_profile == CaptureQualityProfile.QUICK:
            if fastsam_avail:
                return AdaptiveEngineSelection(
                    selected_engine_id="segmentation_fastsam-s",
                    selected_model_name="fastsam-s",
                    selection_reason="Quick profile selected: prioritizing rapid preview using FastSAM-s.",
                    estimated_vram_mb=1024 if supported_device == "cuda" else 0,
                    estimated_ram_mb=1024,
                    high_resolution_enabled=False,
                    fallback_engine_id="grabcut_classic",
                )
            elif sam2_avail:
                return AdaptiveEngineSelection(
                    selected_engine_id="segmentation_sam2.1-t",
                    selected_model_name="sam2.1-t",
                    selection_reason="Quick profile selected; FastSAM unavailable, using SAM 2.1 Tiny.",
                    estimated_vram_mb=2048 if supported_device == "cuda" else 0,
                    estimated_ram_mb=2048,
                    high_resolution_enabled=False,
                    fallback_engine_id="grabcut_classic",
                )
            else:
                return AdaptiveEngineSelection(
                    selected_engine_id="segmentation_grabcut",
                    selected_model_name="grabcut_classic",
                    selection_reason="Neural checkpoints unavailable; using GrabCut fallback.",
                    estimated_vram_mb=0,
                    estimated_ram_mb=512,
                    high_resolution_enabled=False,
                    fallback_engine_id=None,
                )

        # Standard and Professional Profiles
        # Check target bounding box relative area
        box_ratio = 1.0
        if prompt.bounding_box:
            ymin, xmin, ymax, xmax = prompt.bounding_box
            box_ratio = max(0.01, (ymax - ymin) * (xmax - xmin))
        elif prompt.pixel_bounding_box:
            ymin, xmin, ymax, xmax = prompt.pixel_bounding_box
            box_ratio = max(0.01, ((ymax - ymin) * (xmax - xmin)) / max(1, total_pixels))

        # Enable high-resolution cropped refinement if object occupies < 35% of frame
        # or if profile is PROFESSIONAL
        high_res = False
        if force_high_resolution is not None:
            high_res = force_high_resolution
        elif quality_profile == CaptureQualityProfile.PROFESSIONAL:
            high_res = True
        elif quality_profile == CaptureQualityProfile.STANDARD and box_ratio < 0.35:
            high_res = True

        if sam2_avail:
            reason = (
                f"Selected SAM 2.1 Hiera Tiny for high boundary fidelity (profile: {quality_profile.value}, "
                f"high_res_crop: {high_res})."
            )
            return AdaptiveEngineSelection(
                selected_engine_id="segmentation_sam2.1-t",
                selected_model_name="sam2.1-t",
                selection_reason=reason,
                estimated_vram_mb=2048 if supported_device == "cuda" else 0,
                estimated_ram_mb=2048,
                high_resolution_enabled=high_res,
                fallback_engine_id="fastsam-s" if fastsam_avail else "grabcut_classic",
            )
        elif fastsam_avail:
            reason = f"SAM 2.1 unavailable; utilizing FastSAM-s for {quality_profile.value} profile."
            return AdaptiveEngineSelection(
                selected_engine_id="segmentation_fastsam-s",
                selected_model_name="fastsam-s",
                selection_reason=reason,
                estimated_vram_mb=1024 if supported_device == "cuda" else 0,
                estimated_ram_mb=1024,
                high_resolution_enabled=high_res,
                fallback_engine_id="grabcut_classic",
            )
        else:
            return AdaptiveEngineSelection(
                selected_engine_id="segmentation_grabcut",
                selected_model_name="grabcut_classic",
                selection_reason="Neural segmentation models unavailable; engaging classical GrabCut.",
                estimated_vram_mb=0,
                estimated_ram_mb=512,
                high_resolution_enabled=False,
                fallback_engine_id=None,
            )
