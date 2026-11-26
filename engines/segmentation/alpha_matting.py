"""
engines/segmentation/alpha_matting.py

High-precision soft alpha matting and boundary feathering engine.
Generates 3-band trimaps and applies guided filter / Laplacian boundary refinement
to cleanly extract fine hair, fur, transparent boundaries, and fuzzy edges.
"""

from typing import Tuple
import cv2
import numpy as np

from engines.segmentation.mask_processor import MaskProcessor


class AlphaMattingEngine:
    """
    Performs soft alpha matting on object boundaries using guided filtering.
    """

    @classmethod
    def generate_trimap(
        cls,
        binary_mask: np.ndarray,
        band_radius: int = 5,
    ) -> np.ndarray:
        """
        Creates a 3-level trimap:
        - 255: definite foreground (eroded)
        - 0: definite background (dilated inverted)
        - 128: unknown boundary transition zone
        """
        binary = MaskProcessor.ensure_binary(binary_mask)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (band_radius * 2 + 1, band_radius * 2 + 1))

        fg = cv2.erode(binary, kernel)
        bg = cv2.dilate(binary, kernel)

        trimap = np.zeros_like(binary, dtype=np.uint8)
        trimap[bg > 0] = 128
        trimap[fg > 0] = 255
        return trimap

    @classmethod
    def refine_alpha_matte(
        cls,
        image_bgr: np.ndarray,
        binary_mask: np.ndarray,
        band_radius: int = 4,
        eps: float = 1e-4,
    ) -> np.ndarray:
        """
        Refines hard binary mask into soft 8-bit alpha matte [0..255] using Guided Filter
        guided by the high-resolution RGB image.
        """
        binary = MaskProcessor.ensure_binary(binary_mask)
        trimap = cls.generate_trimap(binary, band_radius=band_radius)

        # Convert image to float32 [0..1]
        guide = image_bgr.astype(np.float32) / 255.0
        src_mask = binary.astype(np.float32) / 255.0

        # Guided filter radius
        r = max(2, band_radius)

        # OpenCV's guidedFilter or box filter implementation
        try:
            # If opencv-contrib is available with ximgproc
            from cv2 import ximgproc
            alpha = ximgproc.guidedFilter(guide, src_mask, radius=r, eps=eps)
        except (ImportError, AttributeError):
            # Pure OpenCV implementation of guided filter
            alpha = cls._guided_filter(guide, src_mask, radius=r, eps=eps)

        # Keep definite foreground 255 and definite background 0 from trimap
        alpha_uint8 = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
        alpha_uint8[trimap == 255] = 255
        alpha_uint8[trimap == 0] = 0

        return alpha_uint8

    @staticmethod
    def _guided_filter(I: np.ndarray, p: np.ndarray, radius: int, eps: float) -> np.ndarray:
        """
        Self-contained Guided Filter for single or multi-channel guidance.
        """
        if I.ndim == 3:
            # Grayscale guide is fastest and robust
            I_gray = cv2.cvtColor((I * 255.0).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        else:
            I_gray = I

        ksize = (radius * 2 + 1, radius * 2 + 1)
        mean_I = cv2.boxFilter(I_gray, -1, ksize)
        mean_p = cv2.boxFilter(p, -1, ksize)
        mean_Ip = cv2.boxFilter(I_gray * p, -1, ksize)
        cov_Ip = mean_Ip - mean_I * mean_p

        mean_II = cv2.boxFilter(I_gray * I_gray, -1, ksize)
        var_I = mean_II - mean_I * mean_I

        a = cov_Ip / (var_I + eps)
        b = mean_p - a * mean_I

        mean_a = cv2.boxFilter(a, -1, ksize)
        mean_b = cv2.boxFilter(b, -1, ksize)

        q = mean_a * I_gray + mean_b
        return np.clip(q, 0.0, 1.0)
