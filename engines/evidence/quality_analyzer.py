"""
engines/evidence/quality_analyzer.py

Intelligent Evidence Quality Analyzer for ObjectForge AI.
Analyzes resolution, Laplacian variance sharpness, motion blur heuristics,
shadow and highlight exposure clipping, RMS contrast, and foreground occupancy.
Integrates with existing vision recognition and segmentation suitability reports.
"""

import math
from pathlib import Path
from typing import List, Optional, Union, Dict, Any, Tuple
import cv2
import numpy as np

from packages.contracts.interfaces import EvidenceAnalyzer
from packages.contracts.enums import (
    QualityRating,
    ContractVersion,
    InputModality,
)
from packages.contracts.models import (
    EvidenceItem,
    EvidenceCollection,
    EvidenceQualityReport,
)


class EvidenceQualityAnalyzer(EvidenceAnalyzer):
    """Audits technical quality (sharpness, exposure, contrast, foreground occupancy) of evidence."""

    def __init__(
        self,
        blur_laplacian_threshold: float = 80.0,
        underexposure_threshold: float = 0.20,
        overexposure_threshold: float = 0.85,
        shadow_clipping_threshold: float = 0.15,
        highlight_clipping_threshold: float = 0.15,
    ):
        self.blur_laplacian_threshold = blur_laplacian_threshold
        self.underexposure_threshold = underexposure_threshold
        self.overexposure_threshold = overexposure_threshold
        self.shadow_clipping_threshold = shadow_clipping_threshold
        self.highlight_clipping_threshold = highlight_clipping_threshold

    @property
    def engine_id(self) -> str:
        """Unique identifier for this engine implementation."""
        return "evidence_quality_analyzer"

    @property
    def version(self) -> str:
        """Semantic version of the engine."""
        return "1.0.0"

    def is_available(self) -> bool:
        """Check whether runtime dependencies are ready."""
        return True

    def analyze_image_array(
        self,
        image_bgr: np.ndarray,
        evidence_id: str = "ev_000",
        foreground_mask: Optional[np.ndarray] = None,
        bounding_box: Optional[Tuple[float, float, float, float]] = None,
    ) -> EvidenceQualityReport:
        """Run deep photometric and sharpness quality audit on an in-memory BGR image array."""
        h, w = image_bgr.shape[:2]
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY) if image_bgr.ndim == 3 else image_bgr

        # 1. Sharpness via Laplacian Variance
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        # Non-linear normalization to [0.0, 1.0] score
        sharpness_score = float(min(1.0, math.sqrt(laplacian_var) / 25.0))
        has_blur = laplacian_var < self.blur_laplacian_threshold

        # 2. Exposure & Clipping Analysis
        gray_flat = gray.astype(np.float32) / 255.0
        mean_exp = float(np.mean(gray_flat))
        shadow_clip_ratio = float(np.sum(gray < 5) / (h * w))
        highlight_clip_ratio = float(np.sum(gray > 250) / (h * w))

        has_underexposure = (mean_exp < self.underexposure_threshold) or (shadow_clip_ratio > self.shadow_clipping_threshold)
        has_overexposure = (mean_exp > self.overexposure_threshold) or (highlight_clip_ratio > self.highlight_clipping_threshold)

        # 3. RMS Contrast
        rms_contrast = float(np.std(gray_flat))
        contrast_score = float(min(1.0, rms_contrast / 0.35))

        # 4. Foreground Occupancy
        fg_occupancy = 0.5  # default neutral estimate
        if foreground_mask is not None:
            fg_occupancy = float(np.sum(foreground_mask > 0) / (h * w))
        elif bounding_box is not None:
            bx, by, bw, bh = bounding_box
            fg_occupancy = float(min(1.0, (bw * bh) / (w * h)))
        else:
            # Saliency / threshold heuristic: center-weighted Otsu mask
            _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            # If inverted, swap so foreground is minority/central
            mean_otsu = np.mean(otsu) / 255.0
            if mean_otsu > 0.5:
                otsu = 255 - otsu
            fg_occupancy = float(np.sum(otsu > 0) / (h * w))
            # Bound heuristic between 0.1 and 0.95
            fg_occupancy = max(0.1, min(0.95, fg_occupancy))

        # 5. Feasibility Score Formulation [0.0, 1.0]
        # Weighting: Sharpness (0.35), Exposure (0.25), Contrast (0.20), Occupancy (0.20)
        exp_score = 1.0 - min(1.0, abs(mean_exp - 0.5) * 2.0)
        exp_score = max(0.0, exp_score - shadow_clip_ratio * 1.5 - highlight_clip_ratio * 1.5)

        occ_score = min(1.0, fg_occupancy / 0.40) if fg_occupancy < 0.40 else 1.0
        if fg_occupancy > 0.95:  # Over-cropped / edges clipped
            occ_score = 0.7

        feasibility = (
            0.35 * sharpness_score
            + 0.25 * exp_score
            + 0.20 * contrast_score
            + 0.20 * occ_score
        )
        # Heavy penalty if severely blurred or completely clipped
        if has_blur and laplacian_var < 30.0:
            feasibility *= 0.5
        if shadow_clip_ratio > 0.35 or highlight_clip_ratio > 0.35:
            feasibility *= 0.6

        feasibility = float(max(0.0, min(1.0, feasibility)))

        # 6. Quality Rating Categorization
        if feasibility >= 0.80:
            rating = QualityRating.EXCELLENT
        elif feasibility >= 0.60:
            rating = QualityRating.GOOD
        elif feasibility >= 0.30:
            rating = QualityRating.ACCEPTABLE
        else:
            rating = QualityRating.INSUFFICIENT_EVIDENCE

        # 7. Diagnostic Defect Issues & Actionable Remedies
        issues: List[str] = []
        remedies: List[str] = []

        if has_blur:
            issues.append(f"Blur detected (Laplacian variance {laplacian_var:.1f} < threshold {self.blur_laplacian_threshold:.1f}).")
            remedies.append("Use a steady tripod, higher shutter speed (>= 1/120s), or increase illumination to eliminate motion blur.")

        if has_underexposure:
            issues.append(f"Underexposure detected (mean luminance {mean_exp:.2f}, shadow clipping {shadow_clip_ratio*100:.1f}%).")
            remedies.append("Increase scene illumination or exposure time to avoid crushed shadow details.")

        if has_overexposure:
            issues.append(f"Overexposure detected (mean luminance {mean_exp:.2f}, highlight clipping {highlight_clip_ratio*100:.1f}%).")
            remedies.append("Diffuse direct lighting or reduce camera exposure to avoid blown specular highlights.")

        if fg_occupancy < 0.15:
            issues.append(f"Object occupies only {fg_occupancy*100:.1f}% of frame area (low resolution utilization).")
            remedies.append("Move camera closer to the object so it fills 40% to 75% of the frame.")
        elif fg_occupancy > 0.92:
            issues.append(f"Object occupies {fg_occupancy*100:.1f}% of frame area (risk of cropped silhouettes or boundaries).")
            remedies.append("Leave adequate margin (10-20%) around the object silhouette.")

        return EvidenceQualityReport(
            evidence_id=evidence_id,
            is_valid_format=True,
            resolution_width=w,
            resolution_height=h,
            sharpness_score=round(sharpness_score, 4),
            contrast_score=round(contrast_score, 4),
            has_motion_blur=has_blur,
            has_underexposure=has_underexposure,
            has_overexposure=has_overexposure,
            shadow_clipping_ratio=round(shadow_clip_ratio, 4),
            highlight_clipping_ratio=round(highlight_clip_ratio, 4),
            foreground_occupancy_ratio=round(fg_occupancy, 4),
            quality_rating=rating,
            is_duplicate=False,
            duplicate_of_id=None,
            reconstruction_feasibility=round(feasibility, 4),
            issues=issues,
            actionable_remedies=remedies,
        )

    def analyze_file(
        self,
        file_path: Union[str, Path],
        evidence_id: Optional[str] = None,
        foreground_mask: Optional[np.ndarray] = None,
        bounding_box: Optional[Tuple[float, float, float, float]] = None,
    ) -> EvidenceQualityReport:
        """Load an image from disk and analyze its technical quality."""
        p = Path(file_path).resolve()
        eid = evidence_id or f"ev_{p.stem}"
        img = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if img is None:
            # File unreadable or corrupted
            return EvidenceQualityReport(
                evidence_id=eid,
                is_valid_format=False,
                resolution_width=1,
                resolution_height=1,
                sharpness_score=0.0,
                contrast_score=0.0,
                has_motion_blur=True,
                has_underexposure=False,
                has_overexposure=False,
                shadow_clipping_ratio=0.0,
                highlight_clipping_ratio=0.0,
                foreground_occupancy_ratio=0.0,
                quality_rating=QualityRating.INSUFFICIENT_EVIDENCE,
                is_duplicate=False,
                duplicate_of_id=None,
                reconstruction_feasibility=0.0,
                issues=["Could not read or decode image file."],
                actionable_remedies=["Verify image file integrity and re-upload valid JPEG/PNG."],
            )

        return self.analyze_image_array(img, eid, foreground_mask=foreground_mask, bounding_box=bounding_box)

    def analyze_item(self, evidence: EvidenceItem) -> EvidenceQualityReport:
        """Implementation of EvidenceAnalyzer abstract interface for a single EvidenceItem."""
        return self.analyze_file(evidence.uri, evidence_id=evidence.id)

    def analyze_collection(self, collection: EvidenceCollection) -> List[EvidenceQualityReport]:
        """Implementation of EvidenceAnalyzer abstract interface for an EvidenceCollection."""
        reports: List[EvidenceQualityReport] = []
        for item in collection.items:
            reports.append(self.analyze_item(item))
        return reports
