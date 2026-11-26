"""
engines/segmentation/mask_validator.py

Quantitative quality assessment and defect diagnostics for segmentation masks.
Computes empty/full-frame checks, occupancy ratio, boundary complexity, connected components,
hole count, and calculates objective IoU, Dice, and Boundary F-scores against ground truth.
"""

import math
from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np

from packages.contracts.enums import QualityRating
from packages.contracts.models import MaskQualityReport
from engines.segmentation.mask_processor import MaskProcessor


class MaskValidator:
    """
    Evaluates geometric fidelity, integrity, and defect risks of a segmentation mask.
    """

    @classmethod
    def evaluate(
        cls,
        mask: np.ndarray,
        ground_truth_mask: Optional[np.ndarray] = None,
        predicted_iou: Optional[float] = None,
        thin_structures_preserved: bool = True,
    ) -> MaskQualityReport:
        binary = MaskProcessor.ensure_binary(mask)
        h, w = binary.shape[:2]
        total_pixels = h * w

        fg_pixels = int(cv2.countNonZero(binary))
        fg_ratio = float(fg_pixels / max(1, total_pixels))

        is_empty = (fg_pixels == 0)
        is_full_frame = (fg_ratio >= 0.99)

        # Connected components
        num_labels, labels, stats = MaskProcessor.get_connected_components(binary)
        # num_labels includes background as 0, so components = num_labels - 1
        connected_components_count = max(0, num_labels - 1)

        # Holes
        holes_count = MaskProcessor.detect_holes(binary)

        # Boundary complexity via isoperimetric quotient
        # Q = (Perimeter^2) / (4 * pi * Area)
        # Circle has Q = 1.0; jagged/complex boundaries have Q >> 1.0.
        complexity_score = 1.0
        contours, _ = MaskProcessor.extract_contours(binary)
        if len(contours) > 0 and fg_pixels > 0:
            total_perimeter = sum(cv2.arcLength(c, True) for c in contours)
            complexity_score = float((total_perimeter ** 2) / (4.0 * math.pi * max(1, fg_pixels)))
            complexity_score = round(min(100.0, complexity_score), 3)

        warnings: List[str] = []
        if is_empty:
            warnings.append("Mask is completely empty (0 foreground pixels).")
        if is_full_frame:
            warnings.append("Mask occupies entire frame (potential foreground/background inversion).")
        if fg_ratio < 0.005 and not is_empty:
            warnings.append("Extremely small foreground region (<0.5% of frame).")
        if connected_components_count > 5:
            warnings.append(f"High fragmentation: {connected_components_count} disjoint components.")

        # Ground truth comparative metrics
        gt_iou = None
        dice = None
        boundary_f = None

        if ground_truth_mask is not None:
            gt_binary = MaskProcessor.ensure_binary(ground_truth_mask)
            # Resize GT if dimensions differ
            if gt_binary.shape[:2] != (h, w):
                gt_binary = cv2.resize(gt_binary, (w, h), interpolation=cv2.INTER_NEAREST)

            gt_iou, dice, boundary_f = cls.compute_overlap_metrics(binary, gt_binary)

        # Determine quality rating
        rating = QualityRating.ACCEPTABLE
        if is_empty or is_full_frame:
            rating = QualityRating.DEFECTIVE_UNDERDENSE if is_empty else QualityRating.DEFECTIVE_OVERDENSE
        elif gt_iou is not None:
            if gt_iou >= 0.90:
                rating = QualityRating.EXCELLENT
            elif gt_iou >= 0.75:
                rating = QualityRating.GOOD
            elif gt_iou >= 0.50:
                rating = QualityRating.ACCEPTABLE
            else:
                rating = QualityRating.POOR_ALIGNMENT
        elif predicted_iou is not None:
            if predicted_iou >= 0.88 and connected_components_count <= 2:
                rating = QualityRating.EXCELLENT
            elif predicted_iou >= 0.75:
                rating = QualityRating.GOOD
            else:
                rating = QualityRating.ACCEPTABLE

        return MaskQualityReport(
            is_empty=is_empty,
            is_full_frame=is_full_frame,
            foreground_pixel_count=fg_pixels,
            foreground_ratio=round(fg_ratio, 4),
            boundary_complexity_score=complexity_score,
            connected_components_count=connected_components_count,
            thin_structures_preserved=thin_structures_preserved,
            holes_count=holes_count,
            predicted_iou=predicted_iou,
            ground_truth_iou=gt_iou,
            dice_coefficient=dice,
            boundary_f_score=boundary_f,
            quality_rating=rating,
            warnings=warnings,
        )

    @staticmethod
    def compute_overlap_metrics(pred_binary: np.ndarray, gt_binary: np.ndarray) -> Tuple[float, float, float]:
        """
        Computes (IoU, Dice, Boundary F-score) between prediction and ground truth.
        """
        intersection = np.logical_and(pred_binary > 0, gt_binary > 0)
        union = np.logical_or(pred_binary > 0, gt_binary > 0)

        intersection_count = np.count_nonzero(intersection)
        union_count = np.count_nonzero(union)

        if union_count == 0:
            iou = 1.0
            dice = 1.0
        else:
            iou = float(intersection_count / union_count)
            pred_count = np.count_nonzero(pred_binary > 0)
            gt_count = np.count_nonzero(gt_binary > 0)
            dice = float((2.0 * intersection_count) / max(1, pred_count + gt_count))

        # Boundary F-score: extracts boundary pixels and evaluates precision/recall with tolerance
        boundary_f = MaskValidator._compute_boundary_f_score(pred_binary, gt_binary, tolerance_px=2)

        return round(iou, 4), round(dice, 4), round(boundary_f, 4)

    @classmethod
    def evaluate_all_metrics(cls, pred_binary: np.ndarray, gt_binary: np.ndarray) -> Dict[str, float]:
        """
        Computes comprehensive metrics: IoU, Dice, Boundary F1, Precision, and Recall.
        """
        pred_bin = MaskProcessor.ensure_binary(pred_binary)
        gt_bin = MaskProcessor.ensure_binary(gt_binary)
        if gt_bin.shape[:2] != pred_bin.shape[:2]:
            gt_bin = cv2.resize(gt_bin, (pred_bin.shape[1], pred_bin.shape[0]), interpolation=cv2.INTER_NEAREST)

        iou, dice, boundary_f = cls.compute_overlap_metrics(pred_bin, gt_bin)
        pred_fg = pred_bin > 0
        gt_fg = gt_bin > 0
        tp = int(np.count_nonzero(np.logical_and(pred_fg, gt_fg)))
        pred_cnt = int(np.count_nonzero(pred_fg))
        gt_cnt = int(np.count_nonzero(gt_fg))

        if pred_cnt == 0 and gt_cnt == 0:
            precision, recall = 1.0, 1.0
        else:
            precision = float(tp / max(1, pred_cnt)) if pred_cnt > 0 else 0.0
            recall = float(tp / max(1, gt_cnt)) if gt_cnt > 0 else 0.0

        return {
            "iou": round(iou, 4),
            "dice": round(dice, 4),
            "boundary_f1": round(boundary_f, 4),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
        }

    @staticmethod
    def _compute_boundary_f_score(pred_mask: np.ndarray, gt_mask: np.ndarray, tolerance_px: int = 2) -> float:
        """
        Calculates boundary F1 score measuring contour alignment precision and recall within tolerance.
        """
        # Morphological gradient to isolate 1-pixel boundary
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        pred_bound = cv2.morphologyEx(pred_mask, cv2.MORPH_GRADIENT, kernel)
        gt_bound = cv2.morphologyEx(gt_mask, cv2.MORPH_GRADIENT, kernel)

        pred_pts = pred_bound > 0
        gt_pts = gt_bound > 0

        num_pred = np.count_nonzero(pred_pts)
        num_gt = np.count_nonzero(gt_pts)

        if num_pred == 0 and num_gt == 0:
            return 1.0
        if num_pred == 0 or num_gt == 0:
            return 0.0

        # Dilate ground truth and prediction by tolerance_px
        tol_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (tolerance_px * 2 + 1, tolerance_px * 2 + 1))
        gt_bound_dilated = cv2.dilate(gt_bound, tol_kernel)
        pred_bound_dilated = cv2.dilate(pred_bound, tol_kernel)

        # Precision: fraction of pred boundary pixels within tolerance of GT boundary
        tp_precision = np.count_nonzero(np.logical_and(pred_pts, gt_bound_dilated > 0))
        precision = float(tp_precision / max(1, num_pred))

        # Recall: fraction of GT boundary pixels within tolerance of pred boundary
        tp_recall = np.count_nonzero(np.logical_and(gt_pts, pred_bound_dilated > 0))
        recall = float(tp_recall / max(1, num_gt))

        if (precision + recall) == 0:
            return 0.0
        f_score = float((2.0 * precision * recall) / (precision + recall))
        return f_score
