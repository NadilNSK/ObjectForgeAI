"""
engines/vision/characteristic_analyzer.py

Image-level photometric and geometric characteristic analyzer.
Extracts measurable properties from target bounding boxes with explicit uncertainty
and background contamination disclaimers.
"""

import logging
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image

from engines.vision.base import BaseCharacteristicAnalyzer
from packages.contracts.enums import ProvenanceSource
from packages.contracts.models import ObjectCharacteristics, ObjectCharacteristicItem

logger = logging.getLogger("ObjectForge.CharacteristicAnalyzer")


class CharacteristicAnalyzer(BaseCharacteristicAnalyzer):
    """
    Computes directly measurable image-level characteristics from a target bounding box crop.
    """

    def analyze_crop(
        self,
        image_path: Path,
        bounding_box_2d: Tuple[float, float, float, float],
        mask: Optional[np.ndarray] = None,
    ) -> ObjectCharacteristics:
        """
        Extracts dominant colors, brightness, saturation, edge density, aspect ratio,
        and highlight clipping from the target crop.
        When mask is provided, background contamination is filtered out and oriented
        and foreground pixel aspect ratios are computed.
        """
        image_path = Path(image_path)
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found at {image_path}")

        img_bgr = cv2.imread(str(image_path))
        if img_bgr is None:
            raise ValueError(f"Failed to read image: {image_path}")

        h, w = img_bgr.shape[:2]
        ymin_norm, xmin_norm, ymax_norm, xmax_norm = bounding_box_2d

        ymin_px = max(0, int(round(ymin_norm * h)))
        xmin_px = max(0, int(round(xmin_norm * w)))
        ymax_px = min(h, int(round(ymax_norm * h)))
        xmax_px = min(w, int(round(xmax_norm * w)))

        if ymax_px <= ymin_px:
            ymax_px = min(h, ymin_px + 1)
        if xmax_px <= xmin_px:
            xmax_px = min(w, xmin_px + 1)

        crop_w = max(1, xmax_px - xmin_px)
        crop_h = max(1, ymax_px - ymin_px)
        total_pixels = max(1, crop_w * crop_h)
        crop_bgr = img_bgr[ymin_px:ymax_px, xmin_px:xmax_px]
        if crop_bgr.size == 0:
            crop_bgr = img_bgr.copy()
            crop_h, crop_w = crop_bgr.shape[:2]

        # 1. Aspect Ratio (Axis-Aligned Bounding Box)
        aspect_ratio = round(crop_w / crop_h, 3)

        # Resolve mask if provided
        crop_mask = None
        mask_derived = False
        oriented_aspect_ratio = None
        fg_pixel_ar = None

        if mask is not None:
            if mask.shape[:2] == (h, w):
                crop_mask = mask[ymin_px:ymax_px, xmin_px:xmax_px]
            elif mask.shape[:2] == (crop_h, crop_w):
                crop_mask = mask
            else:
                crop_mask = cv2.resize(mask, (crop_w, crop_h), interpolation=cv2.INTER_NEAREST)

            if crop_mask.ndim == 3:
                crop_mask = crop_mask[:, :, 0]
            crop_mask = (crop_mask > 127).astype(np.uint8)

            if np.count_nonzero(crop_mask) >= 10:
                mask_derived = True
                # Compute oriented aspect ratio on mask
                pts = cv2.findNonZero(crop_mask)
                if pts is not None and len(pts) >= 5:
                    rect = cv2.minAreaRect(pts)
                    (cx, cy), (rw, rh), angle = rect
                    dim_min = max(0.1, min(rw, rh))
                    dim_max = max(rw, rh)
                    oriented_aspect_ratio = round(float(dim_max / dim_min), 3)

                    # Covariance / PCA elongation
                    coords = np.argwhere(crop_mask > 0)
                    if len(coords) > 2:
                        cov = np.cov(coords, rowvar=False)
                        eigvals = np.linalg.eigvalsh(cov)
                        if min(eigvals) > 1e-4:
                            fg_pixel_ar = round(float(np.sqrt(max(eigvals) / min(eigvals))), 3)

        # 2. Photometric Color Analysis (HSV & RGB)
        crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
        crop_hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)

        if mask_derived and crop_mask is not None:
            # Mask-aware filtering: only analyze foreground object pixels
            fg_indices = crop_mask > 0
            pixels = crop_rgb[fg_indices].reshape(-1, 3).astype(np.float32)
            hsv_pixels = crop_hsv[fg_indices]

            mean_brightness = float(np.mean(hsv_pixels[:, 2]) / 255.0)
            mean_saturation = float(np.mean(hsv_pixels[:, 1]) / 255.0)

            highlight_pixels = np.count_nonzero(hsv_pixels[:, 2] >= 242)
            total_active_pixels = len(hsv_pixels)
            highlight_ratio = float(highlight_pixels / max(1, total_active_pixels))
            contamination_risk = "low"
        else:
            mean_brightness = float(np.mean(crop_hsv[:, :, 2]) / 255.0)
            mean_saturation = float(np.mean(crop_hsv[:, :, 1]) / 255.0)

            highlight_pixels = np.count_nonzero(crop_hsv[:, :, 2] >= 242)
            total_pixels = crop_w * crop_h
            highlight_ratio = float(highlight_pixels / total_pixels)
            pixels = crop_rgb.reshape(-1, 3).astype(np.float32)
            contamination_risk = "high" if (aspect_ratio > 3.0 or aspect_ratio < 0.33) else "medium"
        # Downsample if crop is large for speed
        if len(pixels) > 10000:
            indices = np.random.choice(len(pixels), 10000, replace=False)
            pixels = pixels[indices]

        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
        k = min(3, len(pixels))
        dominant_colors_rgb: List[Tuple[int, int, int]] = []
        dominant_colors_hex: List[str] = []

        if k > 0:
            _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 5, cv2.KMEANS_RANDOM_CENTERS)
            # Sort centers by frequency
            counts = np.bincount(labels.flatten())
            sorted_indices = np.argsort(counts)[::-1]

            for idx in sorted_indices:
                r, g, b = [int(round(c)) for c in centers[idx]]
                dominant_colors_rgb.append((r, g, b))
                dominant_colors_hex.append(f"#{r:02X}{g:02X}{b:02X}")

        # 4. Apparent Edge Density via Sobel Filter
        gray_crop = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
        sobelx = cv2.Sobel(gray_crop, cv2.CV_64F, 1, 0, ksize=3)
        sobely = cv2.Sobel(gray_crop, cv2.CV_64F, 0, 1, ksize=3)
        sobel_mag = np.hypot(sobelx, sobely)
        edge_threshold = 50.0
        edge_pixels = np.count_nonzero(sobel_mag > edge_threshold)
        edge_density = float(round(edge_pixels / total_pixels, 3))

        # 5. Background Contamination Assessment
        if not mask_derived:
            crop_fraction = total_pixels / (w * h)
            if aspect_ratio > 3.0 or aspect_ratio < 0.33:
                contamination_risk = "high"
            elif crop_fraction > 0.80:
                contamination_risk = "low"
            else:
                contamination_risk = "medium"

        # Itemized characteristic records with explicit provenance
        itemized: List[ObjectCharacteristicItem] = [
            ObjectCharacteristicItem(
                property_name="dominant_rgb_colors",
                value=dominant_colors_rgb,
                source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                confidence=0.95 if mask_derived else 0.85,
                uncertainty_notes="Derived from K-means pixel clustering strictly over masked foreground."
                if mask_derived else "Derived from K-means within bounding box (includes background pixels).",
            ),
            ObjectCharacteristicItem(
                property_name="mean_luminance",
                value=round(mean_brightness, 3),
                source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                confidence=0.95,
                uncertainty_notes="Average V-channel luminance [0.0, 1.0].",
            ),
            ObjectCharacteristicItem(
                property_name="apparent_edge_density",
                value=edge_density,
                source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                confidence=0.85,
                uncertainty_notes="Sobel edge gradient response. Affected by surface texture.",
            ),
            ObjectCharacteristicItem(
                property_name="aspect_ratio",
                value=oriented_aspect_ratio if oriented_aspect_ratio is not None else aspect_ratio,
                source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                confidence=0.98 if mask_derived else 0.90,
                uncertainty_notes="Oriented minimum bounding box length-to-width ratio."
                if mask_derived else "2D axis-aligned bounding box ratio (W / H).",
            ),
            ObjectCharacteristicItem(
                property_name="highlight_ratio",
                value=round(highlight_ratio, 3),
                source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                confidence=0.90,
                uncertainty_notes="Percentage of clipping highlights (>95% intensity).",
            ),
        ]

        if mask_derived and oriented_aspect_ratio is not None:
            itemized.append(
                ObjectCharacteristicItem(
                    property_name="oriented_bbox_aspect_ratio",
                    value=oriented_aspect_ratio,
                    source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                    confidence=0.98,
                    uncertainty_notes="Minimum area oriented bounding box ratio: true physical elongation in 2D.",
                )
            )

        if mask_derived and fg_pixel_ar is not None:
            itemized.append(
                ObjectCharacteristicItem(
                    property_name="foreground_pixel_aspect_ratio",
                    value=fg_pixel_ar,
                    source_type=ProvenanceSource.DIRECTLY_OBSERVED,
                    confidence=0.95,
                    uncertainty_notes="Derived from PCA eigenvalues of foreground pixel distribution.",
                )
            )

        logger.info(
            f"Analyzed {'masked ' if mask_derived else ''}crop: AR={aspect_ratio}, "
            f"OrientedAR={oriented_aspect_ratio}, Colors={dominant_colors_hex}"
        )

        return ObjectCharacteristics(
            dominant_colors_rgb=dominant_colors_rgb,
            dominant_colors_hex=dominant_colors_hex,
            brightness_mean=round(mean_brightness, 3),
            saturation_mean=round(mean_saturation, 3),
            edge_density=edge_density,
            aspect_ratio=oriented_aspect_ratio if oriented_aspect_ratio is not None else aspect_ratio,
            axis_aligned_bbox_aspect_ratio=aspect_ratio,
            oriented_bbox_aspect_ratio=oriented_aspect_ratio,
            foreground_pixel_aspect_ratio=fg_pixel_ar,
            mask_derived=mask_derived,
            highlight_ratio=round(highlight_ratio, 3),
            background_contamination_risk=contamination_risk,
            itemized_properties=itemized,
        )
