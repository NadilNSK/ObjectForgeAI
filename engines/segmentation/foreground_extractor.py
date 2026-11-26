"""
engines/segmentation/foreground_extractor.py

Compositing and foreground cutout extraction engine.
Produces transparent RGBA PNG cutouts, neutral background previews, and visual contour overlays
while preserving image dimensions, bit depth, and color profile fidelity.
"""

from pathlib import Path
from typing import Optional, Tuple
import cv2
import numpy as np
from PIL import Image

from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.alpha_matting import AlphaMattingEngine
from packages.contracts.models import ForegroundExtractionResult


class ForegroundExtractor:
    """
    Extracts transparent cutouts and visual verification composites.
    """

    @classmethod
    def extract(
        cls,
        image_bgr: np.ndarray,
        mask: np.ndarray,
        output_dir: Path,
        base_name: str = "foreground",
        apply_alpha_matting: bool = False,
        neutral_bg_bgr: Tuple[int, int, int] = (128, 128, 128),
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Path, Path, Path]:
        """
        Generates:
        1. rgba_cutout: 4-channel BGRA/RGBA with alpha channel
        2. preview: 3-channel composite on neutral solid background
        3. contour_overlay: 3-channel image with drawn green silhouette boundary
        Saves all three to output_dir and returns arrays and filepaths.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        h, w = image_bgr.shape[:2]

        if apply_alpha_matting:
            alpha = AlphaMattingEngine.refine_alpha_matte(image_bgr, mask)
        else:
            alpha = MaskProcessor.ensure_binary(mask)

        # 1. RGBA Cutout (BGR + Alpha)
        bgra = np.zeros((h, w, 4), dtype=np.uint8)
        bgra[:, :, :3] = image_bgr
        bgra[:, :, 3] = alpha

        rgba_path = output_dir / f"{base_name}_rgba.png"
        cv2.imwrite(str(rgba_path), bgra)

        # 2. Preview on neutral background
        alpha_norm = (alpha.astype(np.float32) / 255.0)[:, :, np.newaxis]
        bg_layer = np.full_like(image_bgr, neutral_bg_bgr, dtype=np.uint8).astype(np.float32)
        fg_layer = image_bgr.astype(np.float32)

        composite = (fg_layer * alpha_norm + bg_layer * (1.0 - alpha_norm)).astype(np.uint8)
        preview_path = output_dir / f"{base_name}_preview.png"
        cv2.imwrite(str(preview_path), composite)

        # 3. Contour Overlay
        overlay = image_bgr.copy()
        binary = MaskProcessor.ensure_binary(mask)
        contours, _ = MaskProcessor.extract_contours(binary)
        if len(contours) > 0:
            # Draw primary outer contours in bright green (BGR: 0, 255, 0)
            cv2.drawContours(overlay, contours, -1, (0, 255, 0), 2)

        contour_path = output_dir / f"{base_name}_contour.png"
        cv2.imwrite(str(contour_path), overlay)

        return bgra, composite, overlay, rgba_path, preview_path, contour_path
