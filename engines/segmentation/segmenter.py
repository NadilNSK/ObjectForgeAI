"""
engines/segmentation/segmenter.py

Unified Segmentation Engine for ObjectForge AI.
Implements packages.contracts.interfaces.SegmentationEngine contract, integrating
promptable neural inference, multimask candidate ranking, alpha matting, quality audits,
and structured artifact generation.
"""

import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np

from packages.contracts.enums import (
    CaptureQualityProfile,
    SegmentationPromptType,
    MaskOperationType,
    QualityRating,
    SegmentationStatus,
    ReconstructionDownstreamAction,
)
from packages.contracts.models import (
    EvidenceItem,
    ObjectDetection,
    SegmentationPrompt,
    SegmentationCandidate,
    MaskArtifact,
    MaskRevision,
    MaskQualityReport,
    ForegroundExtractionResult,
    SegmentationResult,
    AdaptiveEngineSelection,
    SegmentationSuitabilityReport,
)
from packages.contracts.interfaces import SegmentationEngine

from engines.segmentation.base import BaseSegmenter
from engines.segmentation.adapters.sam_adapter import FastSAMAdapter
from engines.segmentation.adapters.sam2_adapter import SAM2Adapter
from engines.segmentation.adapters.classical_adapter import ClassicalGrabCutAdapter
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.mask_validator import MaskValidator
from engines.segmentation.mask_editor import MaskEditor
from engines.segmentation.foreground_extractor import ForegroundExtractor
from engines.segmentation.prompt_manager import PromptManager
from engines.segmentation.planner import AdaptiveSegmentationPlanner
from engines.segmentation.high_res_refiner import HighResRefiner
from engines.segmentation.evaluator import SegmentationEvaluator


class UnifiedSegmenter(SegmentationEngine):
    """
    Production segmentation service isolating foreground objects from visual clutter.
    """

    def __init__(
        self,
        adapter: Optional[BaseSegmenter] = None,
        model_name: str = "fastsam-s",
        device: str = "cpu",
    ):
        if adapter is not None:
            self.adapter = adapter
        else:
            clean_name = model_name.lower().strip()
            if "sam2" in clean_name:
                try:
                    self.adapter = SAM2Adapter(model_name="sam2.1-t", device=device)
                except Exception:
                    self.adapter = ClassicalGrabCutAdapter()
            else:
                try:
                    self.adapter = FastSAMAdapter(model_name=model_name, device=device)
                except Exception:
                    self.adapter = ClassicalGrabCutAdapter()

    @property
    def engine_id(self) -> str:
        return f"segmentation_{self.adapter.model_info.model_name}"

    @property
    def version(self) -> str:
        return "1.0.0"

    def is_available(self) -> Tuple[bool, str]:
        return self.adapter.is_available()

    def segment(
        self,
        evidence: EvidenceItem,
        detection: ObjectDetection,
        output_mask_path: Path,
    ) -> SegmentationResult:
        """
        Executes segmentation based on an ObjectDetection bounding box.
        """
        output_mask_path = Path(output_mask_path)
        output_dir = output_mask_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)

        prompt = SegmentationPrompt(
            prompt_type=SegmentationPromptType.BOUNDING_BOX,
            bounding_box=detection.bounding_box_2d,
            pixel_bounding_box=detection.pixel_bounding_box,
            text_query=detection.label,
        )

        return self.segment_prompt(
            evidence=evidence,
            prompt=prompt,
            output_dir=output_dir,
            detection_id=detection.id,
        )

    def segment_prompt(
        self,
        evidence: EvidenceItem,
        prompt: SegmentationPrompt,
        output_dir: Path,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
        detection_id: Optional[str] = None,
        candidate_index: int = 0,
        enable_alpha_matting: bool = False,
        ground_truth_mask_path: Optional[Path] = None,
        auto_select_engine: bool = False,
        high_resolution: Optional[bool] = None,
        force_engine: Optional[str] = None,
    ) -> SegmentationResult:
        """
        Full promptable segmentation workflow generating all required artifacts.
        """
        start_time = time.perf_counter()
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 1. Read input image
        img_path = Path(evidence.uri)
        if not img_path.exists():
            raise FileNotFoundError(f"Evidence image not found at {img_path}")

        img_bgr = cv2.imread(str(img_path))
        if img_bgr is None:
            raise ValueError(f"Failed to read image at {img_path}")

        h, w = img_bgr.shape[:2]

        # Resolve active adapter and planner selection
        adaptive_selection: Optional[AdaptiveEngineSelection] = None
        active_adapter = self.adapter

        if auto_select_engine or force_engine or (high_resolution is not None):
            planner = AdaptiveSegmentationPlanner()
            adaptive_selection = planner.plan(
                image_shape=img_bgr.shape,
                prompt=prompt,
                quality_profile=quality_profile,
                device=self.adapter.device,
                force_engine=force_engine,
                force_high_resolution=high_resolution,
            )
            curr_model = self.adapter.model_info.model_name
            if adaptive_selection.selected_model_name != curr_model:
                from engines.segmentation.factory import SegmentationEngineFactory
                temp_seg = SegmentationEngineFactory.create_segmenter(
                    model_name=adaptive_selection.selected_model_name,
                    device=self.adapter.device,
                )
                active_adapter = temp_seg.adapter

        # Multi-strategy prompt refinement
        effective_prompt = prompt
        if auto_select_engine or quality_profile in (
            CaptureQualityProfile.STANDARD,
            CaptureQualityProfile.PROFESSIONAL,
        ):
            effective_prompt = PromptManager.derive_multi_strategy_prompt(
                prompt=prompt,
                image_width=w,
                image_height=h,
                add_center_positive=True,
            )

        # High-resolution context-padded crop or standard inference
        use_high_res = False
        if adaptive_selection is not None and adaptive_selection.high_resolution_enabled:
            use_high_res = True
        elif high_resolution is True:
            use_high_res = True

        # 2. Predict candidate masks
        if use_high_res:
            candidates_raw = HighResRefiner.refine_with_crop(
                adapter=active_adapter,
                image_bgr=img_bgr,
                prompt=effective_prompt,
                quality_profile=quality_profile,
            )
        else:
            candidates_raw = active_adapter.segment(img_bgr, effective_prompt, quality_profile)

        if not candidates_raw:
            candidates_raw = [(np.zeros((h, w), dtype=np.uint8), 0.5)]

        # 3. Process candidate contracts
        candidate_contracts: List[SegmentationCandidate] = []
        masks_dir = output_dir / "candidates"
        masks_dir.mkdir(parents=True, exist_ok=True)

        for idx, (cand_mask, pred_iou) in enumerate(candidates_raw):
            cand_id = f"cand_{uuid.uuid4().hex[:8]}"
            cand_path = masks_dir / f"candidate_{idx}.png"
            cv2.imwrite(str(cand_path), cand_mask)

            fg_cnt = int(cv2.countNonZero(cand_mask))
            fg_rat = float(fg_cnt / max(1, h * w))

            cand_contracts = SegmentationCandidate(
                id=cand_id,
                candidate_index=idx,
                predicted_iou=pred_iou,
                mask_uri=str(cand_path.as_posix()),
                foreground_pixel_count=fg_cnt,
                foreground_ratio=round(fg_rat, 4),
                is_selected=(idx == candidate_index),
            )
            candidate_contracts.append(cand_contracts)

        # 4. Select active mask
        selected_idx = min(candidate_index, len(candidates_raw) - 1)
        selected_mask, selected_pred_iou = candidates_raw[selected_idx]

        # Save primary binary mask
        primary_mask_path = output_dir / "mask_binary.png"
        cv2.imwrite(str(primary_mask_path), selected_mask)

        # 5. Extract foreground cutouts (RGBA, preview, contour)
        bgra, preview, overlay, rgba_path, prev_path, cont_path = ForegroundExtractor.extract(
            image_bgr=img_bgr,
            mask=selected_mask,
            output_dir=output_dir,
            base_name="foreground",
            apply_alpha_matting=enable_alpha_matting,
        )

        alpha_matte_uri = None
        if enable_alpha_matting:
            alpha_matte_path = output_dir / "mask_alpha_matte.png"
            cv2.imwrite(str(alpha_matte_path), bgra[:, :, 3])
            alpha_matte_uri = str(alpha_matte_path.as_posix())

        # 6. Geometric analysis of mask
        pixel_bbox = MaskProcessor.get_axis_aligned_bbox(selected_mask)
        norm_bbox = PromptManager.normalize_box(pixel_bbox, image_width=w, image_height=h)
        oriented_info = MaskProcessor.compute_oriented_bbox(selected_mask)

        fg_pixels = int(cv2.countNonZero(selected_mask))
        fg_ratio = float(fg_pixels / max(1, h * w))

        mask_artifact = MaskArtifact(
            id=f"art_{uuid.uuid4().hex[:8]}",
            evidence_id=evidence.id,
            binary_mask_uri=str(primary_mask_path.as_posix()),
            transparent_foreground_uri=str(rgba_path.as_posix()),
            contour_overlay_uri=str(cont_path.as_posix()),
            alpha_matte_uri=alpha_matte_uri,
            width=w,
            height=h,
            foreground_pixel_count=fg_pixels,
            foreground_ratio=round(fg_ratio, 4),
            bounding_box_pixel=pixel_bbox,
            bounding_box_normalized=norm_bbox,
            oriented_bounding_box=oriented_info["corners"],
            oriented_aspect_ratio=oriented_info["aspect_ratio"],
        )

        # 7. Quality evaluation
        gt_mask = None
        if ground_truth_mask_path and Path(ground_truth_mask_path).exists():
            gt_mask = cv2.imread(str(ground_truth_mask_path), cv2.IMREAD_GRAYSCALE)

        quality_report = MaskValidator.evaluate(
            mask=selected_mask,
            ground_truth_mask=gt_mask,
            predicted_iou=selected_pred_iou,
        )

        # 8. Suitability and failure evaluation
        suitability_report = SegmentationEvaluator.build_suitability_report(
            evidence_id=evidence.id,
            target_id=detection_id,
            selected_mask_uri=str(primary_mask_path.as_posix()),
            segmentation_engine=active_adapter.engine_id if hasattr(active_adapter, "engine_id") else active_adapter.model_info.model_name,
            mask=selected_mask,
            image_bgr=img_bgr,
            prompt=prompt,
            reference_mask=gt_mask,
            model_quality_score=selected_pred_iou,
        )
        status = suitability_report.segmentation_status

        # 9. Interactive editor baseline revision
        editor = MaskEditor(initial_mask=selected_mask, cache_dir=output_dir / "revisions")

        # 10. Foreground extraction contract
        fg_contract = ForegroundExtractionResult(
            id=f"fg_{uuid.uuid4().hex[:8]}",
            evidence_id=evidence.id,
            rgba_png_uri=str(rgba_path.as_posix()),
            masked_preview_uri=str(prev_path.as_posix()),
            alpha_matting_applied=enable_alpha_matting,
            dimensions=(w, h),
            exif_preserved=True,
        )

        duration = time.perf_counter() - start_time

        return SegmentationResult(
            id=f"seg_{uuid.uuid4().hex[:8]}",
            evidence_id=evidence.id,
            detection_id=detection_id,
            mask_uri=str(primary_mask_path.as_posix()),
            foreground_ratio=round(fg_ratio, 4),
            confidence=selected_pred_iou,
            model_name=active_adapter.model_info.model_name,
            model_version=active_adapter.model_info.revision,
            device_used=active_adapter.model_info.current_device,
            inference_duration_seconds=round(duration, 4),
            primary_prompt=prompt,
            candidates=candidate_contracts,
            selected_candidate_index=selected_idx,
            mask_artifact=mask_artifact,
            quality_report=quality_report,
            revisions=editor.revisions,
            foreground_extraction=fg_contract,
            status=status,
            suitability_report=suitability_report,
            adaptive_selection=adaptive_selection,
            warnings=suitability_report.technical_notes,
        )
