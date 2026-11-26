"""
engines/segmentation/evaluator.py

Multi-Metric Candidate Evaluation, Failure Status Detection, and Reconstruction Suitability Reporter.
Evaluates mask candidates for topological soundness, prompt enclosure, edge gradient coherence,
and background spillover. Prescribes downstream actions for photogrammetry and 3D reconstruction pipelines.
"""

import logging
import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np

from packages.contracts.enums import (
    SegmentationStatus,
    ReconstructionDownstreamAction,
    QualityRating,
)
from packages.contracts.models import (
    SegmentationSuitabilityReport,
    SegmentationPrompt,
)
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.mask_validator import MaskValidator

logger = logging.getLogger("ObjectForge.SegmentationEvaluator")


class SegmentationEvaluator:
    """
    Evaluates segmented masks and diagnoses failures, warnings, and downstream reconstruction actions.
    """

    @classmethod
    def evaluate_candidate(
        cls,
        mask: np.ndarray,
        image_bgr: np.ndarray,
        prompt: Optional[SegmentationPrompt] = None,
        reference_mask: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """
        Computes exhaustive geometric, topological, and alignment metrics on a candidate mask.
        """
        binary = MaskProcessor.ensure_binary(mask)
        h, w = binary.shape[:2]
        total_pixels = max(1, h * w)

        fg_pixels = int(cv2.countNonZero(binary))
        fg_ratio = float(fg_pixels / total_pixels)

        # Connected components and holes (ignore microscopic <15px noise specks)
        num_components, labels, stats = MaskProcessor.get_connected_components(binary)
        comp_count = 0
        for i in range(1, num_components):
            if stats[i, cv2.CC_STAT_AREA] >= 15:
                comp_count += 1
        holes_count = MaskProcessor.detect_holes(binary)

        # Boundary perimeter
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        perimeter = sum(cv2.arcLength(c, True) for c in contours)

        # Isoperimetric quotient (compactness): 4 * pi * area / (perimeter^2)
        # Circle = 1.0; fragmented or dendritic shapes << 1.0
        if perimeter > 0 and fg_pixels > 0:
            compactness = float((4.0 * math.pi * fg_pixels) / (perimeter ** 2))
        else:
            compactness = 0.0

        # Prompt enclosure ratio
        prompt_enclosure_ratio = 1.0
        background_leakage = False
        pixel_box = None

        if prompt is not None:
            if prompt.pixel_bounding_box:
                pixel_box = prompt.pixel_bounding_box
            elif prompt.bounding_box:
                pixel_box = MaskProcessor.get_axis_aligned_bbox(binary)
                ymin, xmin, ymax, xmax = prompt.bounding_box
                pixel_box = (
                    int(round(ymin * h)),
                    int(round(xmin * w)),
                    int(round(ymax * h)),
                    int(round(xmax * w)),
                )

        if pixel_box is not None:
            ymin, xmin, ymax, xmax = pixel_box
            # Create box mask with small margin (5%)
            margin_y = int(round((ymax - ymin) * 0.10))
            margin_x = int(round((xmax - xmin) * 0.10))
            by1, bx1 = max(0, ymin - margin_y), max(0, xmin - margin_x)
            by2, bx2 = min(h, ymax + margin_y), min(w, xmax + margin_x)

            box_mask = np.zeros((h, w), dtype=np.uint8)
            box_mask[by1:by2, bx1:bx2] = 255

            inside_pixels = int(cv2.countNonZero(cv2.bitwise_and(binary, box_mask)))
            if fg_pixels > 0:
                prompt_enclosure_ratio = round(float(inside_pixels / fg_pixels), 4)

            # If more than 15% of foreground lies outside the padded prompt bounding box, flag leakage
            if prompt_enclosure_ratio < 0.82:
                background_leakage = True

        # Boundary edge alignment with image gradients
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        # Dilate mask boundary by 2 pixels to get boundary zone
        boundary_zone = cv2.morphologyEx(
            binary, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        )
        zone_pixels = max(1, cv2.countNonZero(boundary_zone))
        edge_overlap = cv2.countNonZero(cv2.bitwise_and(boundary_zone, edges))
        edge_alignment_score = min(1.0, round(float(edge_overlap / zone_pixels) * 4.0, 3))

        # Boundary uncertainty score [0, 1]
        boundary_uncertainty = max(0.0, min(1.0, round(1.0 - edge_alignment_score * 0.5 - compactness * 0.3, 3)))

        # Ground truth comparison if provided
        measured_metrics = None
        if reference_mask is not None:
            measured_metrics = MaskValidator.evaluate_all_metrics(binary, reference_mask)

        return {
            "foreground_pixels": fg_pixels,
            "foreground_ratio": round(fg_ratio, 4),
            "perimeter": round(perimeter, 2),
            "compactness": round(compactness, 4),
            "connected_components_count": comp_count,
            "holes_count": holes_count,
            "prompt_enclosure_ratio": prompt_enclosure_ratio,
            "background_leakage": background_leakage,
            "edge_alignment_score": edge_alignment_score,
            "boundary_uncertainty": boundary_uncertainty,
            "measured_metrics": measured_metrics,
        }

    @classmethod
    def detect_status(cls, diagnostics: Dict[str, Any]) -> Tuple[SegmentationStatus, List[str]]:
        """
        Determines the explicit SegmentationStatus and actionable notes.
        """
        reasons: List[str] = []
        fg_pixels = diagnostics["foreground_pixels"]
        fg_ratio = diagnostics["foreground_ratio"]
        comp_count = diagnostics["connected_components_count"]
        enclosure = diagnostics["prompt_enclosure_ratio"]
        leakage = diagnostics["background_leakage"]
        uncertainty = diagnostics["boundary_uncertainty"]

        if fg_pixels == 0:
            reasons.append("Segmentation produced zero foreground pixels.")
            return SegmentationStatus.TARGET_NOT_FOUND, reasons

        if fg_ratio < 0.001:
            reasons.append(f"Foreground ratio is extremely small ({fg_ratio:.4f} of frame).")
            return SegmentationStatus.INSUFFICIENT_EVIDENCE, reasons

        if comp_count > 15:
            reasons.append(f"Excessive mask fragmentation ({comp_count} disconnected components).")
            return SegmentationStatus.NEEDS_USER_CORRECTION, reasons

        if enclosure < 0.60:
            reasons.append(f"Severe background bleed: only {enclosure*100:.1f}% of mask lies within prompt bounding box.")
            return SegmentationStatus.NEEDS_USER_CORRECTION, reasons

        if leakage or enclosure < 0.85:
            reasons.append(f"Potential background leakage detected (enclosure: {enclosure*100:.1f}%).")
            return SegmentationStatus.SUCCESS_WITH_WARNINGS, reasons

        if uncertainty > 0.45:
            reasons.append(f"Moderate boundary uncertainty ({uncertainty:.2f}) along silhouette edges.")
            return SegmentationStatus.SUCCESS_WITH_WARNINGS, reasons

        return SegmentationStatus.SUCCESS, reasons

    @classmethod
    def prescribe_downstream_action(
        cls,
        status: SegmentationStatus,
        diagnostics: Dict[str, Any],
    ) -> Tuple[ReconstructionDownstreamAction, List[str]]:
        """
        Prescribes exact downstream reconstruction workflow based on segmentation diagnosis.
        """
        recommendations: List[str] = []

        if status == SegmentationStatus.SUCCESS:
            recommendations.append("Mask is topologically solid and tightly bound; proceed with standard photogrammetry and texture baking.")
            return ReconstructionDownstreamAction.USE_ORIGINAL_IMAGE_AND_MASK, recommendations

        if status == SegmentationStatus.SUCCESS_WITH_WARNINGS:
            recommendations.append("Silhouette has minor background spillover or fuzzy boundaries. Retain background for feature matching / camera pose estimation, and apply mask strictly during dense multi-view stereo or neural meshing.")
            return ReconstructionDownstreamAction.RETAIN_BACKGROUND_FOR_REGISTRATION, recommendations

        if status == SegmentationStatus.NEEDS_USER_CORRECTION:
            recommendations.append("Mask contains significant fragmentation or background bleed. Launch MaskEditor or provide negative prompt clicks before passing to dense photogrammetry.")
            return ReconstructionDownstreamAction.REQUEST_MASK_CORRECTION, recommendations

        if status == SegmentationStatus.INSUFFICIENT_EVIDENCE:
            recommendations.append("Target object is tiny or heavily occluded. Capture closer perspectives with better focal framing.")
            return ReconstructionDownstreamAction.REQUEST_ADDITIONAL_EVIDENCE, recommendations

        recommendations.append("Segmentation failed or target not detected. Exclude this frame from dense reconstruction.")
        return ReconstructionDownstreamAction.EXCLUDE_FROM_RECONSTRUCTION, recommendations

    @classmethod
    def build_suitability_report(
        cls,
        evidence_id: str,
        target_id: Optional[str],
        selected_mask_uri: str,
        segmentation_engine: str,
        mask: np.ndarray,
        image_bgr: np.ndarray,
        prompt: Optional[SegmentationPrompt] = None,
        reference_mask: Optional[np.ndarray] = None,
        model_quality_score: float = 0.85,
    ) -> SegmentationSuitabilityReport:
        """
        Builds a verified SegmentationSuitabilityReport data contract.
        """
        diagnostics = cls.evaluate_candidate(
            mask=mask,
            image_bgr=image_bgr,
            prompt=prompt,
            reference_mask=reference_mask,
        )

        status, status_reasons = cls.detect_status(diagnostics)
        action, action_recommendations = cls.prescribe_downstream_action(status, diagnostics)

        missing_components: List[str] = []
        if diagnostics["connected_components_count"] > 3:
            missing_components.append("Multiple fragmented components detected; verify potential disconnected parts.")

        notes = list(status_reasons)

        return SegmentationSuitabilityReport(
            evidence_id=evidence_id,
            target_id=target_id,
            selected_mask_uri=selected_mask_uri,
            segmentation_engine=segmentation_engine,
            segmentation_status=status,
            prompt_provenance=prompt.prompt_type.value if prompt else "bounding_box",
            model_quality_score=round(float(model_quality_score), 3),
            heuristic_diagnostics={
                "foreground_pixels": diagnostics["foreground_pixels"],
                "foreground_ratio": diagnostics["foreground_ratio"],
                "perimeter": diagnostics["perimeter"],
                "compactness": diagnostics["compactness"],
                "connected_components_count": diagnostics["connected_components_count"],
                "holes_count": diagnostics["holes_count"],
                "prompt_enclosure_ratio": diagnostics["prompt_enclosure_ratio"],
                "edge_alignment_score": diagnostics["edge_alignment_score"],
            },
            measured_metrics=diagnostics.get("measured_metrics"),
            potential_missing_components=missing_components,
            potential_background_leakage=diagnostics["background_leakage"],
            boundary_uncertainty_score=diagnostics["boundary_uncertainty"],
            user_review_status="verified" if status == SegmentationStatus.SUCCESS else "pending",
            recommended_downstream_action=action,
            actionable_user_recommendations=action_recommendations,
            technical_notes=notes,
        )
