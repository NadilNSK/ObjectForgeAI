"""
engines/segmentation/component_preserver.py

Thin-structure safeguarding engine for object segmentation.
Protects narrow, delicate features (e.g. flashlight lanyards/clips, chair legs, shoe laces,
wires, antenna rods) from destructive morphological erosion or over-aggressive hole-filling.
"""

from typing import Tuple, List, Optional
import cv2
import numpy as np

from engines.segmentation.mask_processor import MaskProcessor


class ComponentPreserver:
    """
    Safeguards delicate, high-frequency, or narrow components during mask post-processing.
    """

    @classmethod
    def detect_thin_structures(
        cls,
        binary_mask: np.ndarray,
        min_thickness_px: int = 2,
        max_thickness_px: int = 8,
    ) -> Tuple[bool, np.ndarray]:
        """
        Uses Euclidean Distance Transform to identify narrow connected structures.
        Returns:
            has_thin_structures: bool
            thin_structure_mask: uint8 binary mask of thin regions
        """
        binary = MaskProcessor.ensure_binary(binary_mask)
        if cv2.countNonZero(binary) == 0:
            return False, np.zeros_like(binary)

        # Distance transform: value at each pixel is distance to nearest 0 (background)
        dist = cv2.distanceTransform(binary, cv2.DIST_L2, 5)

        # Pixels with distance between 1 and max_thickness_px / 2 belong to thin features
        thin_regions = ((dist >= (min_thickness_px / 2.0)) & (dist <= (max_thickness_px / 2.0))).astype(np.uint8) * 255

        # Check if thin regions have significant connected component length
        num_labels, labels, stats = MaskProcessor.get_connected_components(thin_regions)
        has_significant_thin = False

        # Filter out isolated single-pixel noise (require area >= 15 pixels)
        filtered_thin = np.zeros_like(binary)
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if area >= 15:
                filtered_thin[labels == i] = 255
                has_significant_thin = True

        return has_significant_thin, filtered_thin

    @classmethod
    def preserve_delicate_features(
        cls,
        raw_mask: np.ndarray,
        filtered_mask: np.ndarray,
        max_component_gap_px: int = 3,
    ) -> np.ndarray:
        """
        Merges delicate thin features from the raw un-eroded mask back into the filtered mask
        to prevent strap, leg, or wire truncation.
        """
        raw_binary = MaskProcessor.ensure_binary(raw_mask)
        filt_binary = MaskProcessor.ensure_binary(filtered_mask)

        has_thin, thin_mask = cls.detect_thin_structures(raw_binary)
        if not has_thin:
            return filt_binary

        # Thin features that were in raw_binary but got eliminated from filt_binary
        lost_thin = cv2.bitwise_and(thin_mask, cv2.bitwise_not(filt_binary))

        # Check connectivity: only preserve if lost thin feature touches or is within
        # max_component_gap_px of the main filtered mask
        if cv2.countNonZero(lost_thin) > 0:
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max_component_gap_px * 2 + 1, max_component_gap_px * 2 + 1))
            dilated_main = cv2.dilate(filt_binary, kernel)

            # Preserve entire connected components of lost thin features that touch main body
            num_labels, labels, stats = MaskProcessor.get_connected_components(lost_thin)
            connected_thin = np.zeros_like(lost_thin)
            for i in range(1, num_labels):
                comp_mask = (labels == i).astype(np.uint8) * 255
                if cv2.countNonZero(cv2.bitwise_and(comp_mask, dilated_main)) > 0:
                    connected_thin = cv2.bitwise_or(connected_thin, comp_mask)

            # Re-introduce verified connected thin features
            merged = cv2.bitwise_or(filt_binary, connected_thin)
            return merged

        return filt_binary
