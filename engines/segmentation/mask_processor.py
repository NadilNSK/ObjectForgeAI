"""
engines/segmentation/mask_processor.py

High-performance mask processing and contour geometry operations using OpenCV and NumPy.
Handles binary thresholding, contour extraction, oriented bounding box computation,
connected components filtering, hole detection, and boolean mask algebra.
"""

from typing import Dict, List, Optional, Tuple, Any
import cv2
import numpy as np


class MaskProcessor:
    """
    Standard mask manipulation and geometric extraction utility.
    """

    @staticmethod
    def ensure_binary(mask: np.ndarray, threshold: int = 127) -> np.ndarray:
        """
        Ensures the mask is 2D uint8 with values strictly in {0, 255}.
        """
        if mask.ndim == 3:
            if mask.shape[2] == 4:
                # Alpha channel
                mask = mask[:, :, 3]
            elif mask.shape[2] == 3:
                mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
            else:
                mask = mask[:, :, 0]

        max_val = float(mask.max()) if mask.size > 0 else 0.0
        if max_val <= 1.0 and max_val > 0.0:
            mask = (mask * 255.0).astype(np.uint8)
        elif mask.dtype != np.uint8:
            mask = mask.astype(np.uint8)

        _, binary = cv2.threshold(mask, threshold, 255, cv2.THRESH_BINARY)
        return binary

    @classmethod
    def get_connected_components(cls, binary_mask: np.ndarray) -> Tuple[int, np.ndarray, np.ndarray]:
        """
        Returns (num_labels, labels_matrix, stats_matrix).
        stats: [x, y, width, height, area]
        """
        binary = cls.ensure_binary(binary_mask)
        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
        return num_labels, labels, stats

    @classmethod
    def extract_contours(cls, binary_mask: np.ndarray) -> Tuple[List[np.ndarray], Optional[np.ndarray]]:
        """
        Extracts external and hierarchy contours.
        """
        binary = cls.ensure_binary(binary_mask)
        contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        return contours, hierarchy

    @classmethod
    def compute_oriented_bbox(cls, binary_mask: np.ndarray) -> Dict[str, Any]:
        """
        Computes minimum area rotated rectangle enclosing all foreground pixels.
        Returns:
            corners: 4 points [(x, y), ...]
            center: (cx, cy)
            size: (w, h)
            angle: rotation angle
            aspect_ratio: max(w, h) / min(w, h)
        """
        binary = cls.ensure_binary(binary_mask)
        points = cv2.findNonZero(binary)
        if points is None or len(points) < 5:
            # Fallback for degenerate mask
            h, w = binary.shape[:2]
            return {
                "corners": [(0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h))],
                "center": (w / 2.0, h / 2.0),
                "size": (float(w), float(h)),
                "angle": 0.0,
                "aspect_ratio": float(max(w, h)) / float(max(1, min(w, h))),
            }

        rect = cv2.minAreaRect(points)
        box = cv2.boxPoints(rect)
        box = np.int32(box)

        (cx, cy), (width, height), angle = rect
        dim_min = max(0.1, min(width, height))
        dim_max = max(width, height)
        aspect_ratio = round(float(dim_max / dim_min), 3)

        corners_list = [(float(pt[0]), float(pt[1])) for pt in box]
        return {
            "corners": corners_list,
            "center": (float(cx), float(cy)),
            "size": (float(width), float(height)),
            "angle": float(angle),
            "aspect_ratio": aspect_ratio,
        }

    @classmethod
    def get_axis_aligned_bbox(cls, binary_mask: np.ndarray) -> Tuple[int, int, int, int]:
        """
        Returns tight bounding box (ymin, xmin, ymax, xmax) in pixel coordinates.
        """
        binary = cls.ensure_binary(binary_mask)
        points = cv2.findNonZero(binary)
        if points is None:
            return (0, 0, 0, 0)

        x, y, w, h = cv2.boundingRect(points)
        return (y, x, y + h, x + w)

    @classmethod
    def detect_holes(cls, binary_mask: np.ndarray) -> int:
        """
        Counts interior holes in the mask using contour hierarchy.
        In RETR_CCOMP, hierarchy[0][i][3] != -1 indicates a child (hole) of an outer contour.
        """
        binary = cls.ensure_binary(binary_mask)
        contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is None or len(contours) == 0:
            return 0

        holes = 0
        for h in hierarchy[0]:
            if h[3] != -1:  # Has a parent, meaning it's an interior hole
                holes += 1
        return holes

    @classmethod
    def fill_holes(cls, binary_mask: np.ndarray, max_hole_area: Optional[int] = None) -> np.ndarray:
        """
        Fills interior holes. If max_hole_area is given, only holes smaller than this area are filled.
        """
        binary = cls.ensure_binary(binary_mask)
        contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is None or len(contours) == 0:
            return binary

        filled = binary.copy()
        for idx, h in enumerate(hierarchy[0]):
            if h[3] != -1:  # Interior hole
                hole_area = cv2.contourArea(contours[idx])
                if max_hole_area is None or hole_area <= max_hole_area:
                    cv2.drawContours(filled, contours, idx, 255, -1)
        return filled

    @classmethod
    def union(cls, mask_a: np.ndarray, mask_b: np.ndarray) -> np.ndarray:
        return cv2.bitwise_or(cls.ensure_binary(mask_a), cls.ensure_binary(mask_b))

    @classmethod
    def intersection(cls, mask_a: np.ndarray, mask_b: np.ndarray) -> np.ndarray:
        return cv2.bitwise_and(cls.ensure_binary(mask_a), cls.ensure_binary(mask_b))

    @classmethod
    def subtract(cls, mask_a: np.ndarray, mask_b: np.ndarray) -> np.ndarray:
        not_b = cv2.bitwise_not(cls.ensure_binary(mask_b))
        return cv2.bitwise_and(cls.ensure_binary(mask_a), not_b)
