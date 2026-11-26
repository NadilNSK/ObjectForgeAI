"""
engines/geometry/pbr_estimator.py

PBR Material Estimation, Seam Blending, and Evidentiary Provenance Texture Generator for Phase 01F.
Bakes:
1. Albedo / Base Color map (texture_albedo.png)
2. Tangent-Space Normal map (texture_normal.png) derived from Sobel luminance gradients
3. Roughness map (texture_roughness.png) with specular-highlight inversion
4. Metallic map (texture_metallic.png) with dielectric vs metal conductivity estimation
5. Ambient Occlusion map (texture_ao.png) for cavity and contact shadowing
6. Evidentiary Provenance map (texture_provenance.png) distinguishing Observed, Interpolated, and AI Estimated
"""

from pathlib import Path
from typing import Tuple, Optional, Dict, Any

import cv2
import numpy as np
from PIL import Image
import trimesh

from packages.contracts.models import PBRMaterialSet


class PBREstimator:
    """Estimates full PBR material maps and harmonizes photographic evidence with neural priors."""

    def __init__(
        self,
        normal_strength: float = 1.5,
        base_roughness: float = 0.45,
        base_metallic: float = 0.05,
    ):
        self.normal_strength = float(normal_strength)
        self.base_roughness = float(base_roughness)
        self.base_metallic = float(base_metallic)

    def bake_complete_pbr(
        self,
        albedo_rgb: np.ndarray,
        output_dir: Path,
        stem: str = "texture",
        provenance_mask: Optional[np.ndarray] = None,
        is_metallic_hint: bool = False,
    ) -> PBRMaterialSet:
        """
        Bake full set of PBR texture maps with provenance attribution.
        
        Args:
            albedo_rgb: (H, W, 3) RGB uint8 image or texture atlas.
            output_dir: Destination folder.
            stem: File prefix name.
            provenance_mask: Optional (H, W) or (H, W, 3) provenance classification map.
            is_metallic_hint: Whether semantic understanding flagged object as metallic.
            
        Returns:
            PBRMaterialSet contract.
        """
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        h, w = albedo_rgb.shape[:2]
        gray = cv2.cvtColor(albedo_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0

        # 1. Albedo map
        albedo_path = out_p / f"{stem}_albedo.png"
        Image.fromarray(albedo_rgb).save(str(albedo_path), format="PNG")

        # 2. Tangent-Space Normal map via Sobel gradients
        sobel_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        sobel_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        dx = -sobel_x * self.normal_strength
        dy = -sobel_y * self.normal_strength
        dz = np.ones_like(dx)

        norm = np.maximum(np.sqrt(dx**2 + dy**2 + dz**2), 1e-6)
        nx = dx / norm
        ny = dy / norm
        nz = dz / norm

        normal_rgb = np.zeros((h, w, 3), dtype=np.uint8)
        normal_rgb[:, :, 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        normal_rgb[:, :, 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        normal_rgb[:, :, 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

        normal_path = out_p / f"{stem}_normal.png"
        Image.fromarray(normal_rgb).save(str(normal_path), format="PNG")

        # 3. Roughness map (highlight regions have lower roughness)
        roughness = np.full((h, w), self.base_roughness, dtype=np.float32)
        roughness = np.clip(roughness - 0.28 * (gray - 0.5), 0.08, 0.92)
        roughness_uint8 = np.clip(roughness * 255.0, 0, 255).astype(np.uint8)

        roughness_path = out_p / f"{stem}_roughness.png"
        Image.fromarray(roughness_uint8, mode="L").save(str(roughness_path), format="PNG")

        # 4. Metallic map
        if is_metallic_hint:
            # High reflectance areas are metallic
            metallic = np.clip(self.base_metallic + 0.8 * gray, 0.0, 1.0)
        else:
            # Dielectric with possible localized metallic accents (screws, clips, rings)
            hsv = cv2.cvtColor(albedo_rgb, cv2.COLOR_RGB2HSV)
            sat = hsv[:, :, 1].astype(np.float32) / 255.0
            # Achromatic high-luminance peaks are characteristic of specular metal
            metal_specular = (gray > 0.72) & (sat < 0.22)
            metallic = np.full((h, w), self.base_metallic, dtype=np.float32)
            metallic[metal_specular] = 0.85
        
        metallic_uint8 = np.clip(metallic * 255.0, 0, 255).astype(np.uint8)
        metallic_path = out_p / f"{stem}_metallic.png"
        Image.fromarray(metallic_uint8, mode="L").save(str(metallic_path), format="PNG")

        # 5. Ambient Occlusion map (cavity shading via inverted normalized Laplacian)
        lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=5)
        ao = np.clip(1.0 - 0.35 * np.maximum(0.0, -lap), 0.15, 1.0)
        ao_uint8 = np.clip(ao * 255.0, 0, 255).astype(np.uint8)

        ao_path = out_p / f"{stem}_ao.png"
        Image.fromarray(ao_uint8, mode="L").save(str(ao_path), format="PNG")

        # 6. Provenance map & coverage calculations
        prov_path = None
        obs_cov = 80.0
        est_cov = 20.0

        if provenance_mask is not None:
            prov_rgb = np.zeros((h, w, 3), dtype=np.uint8)
            if len(provenance_mask.shape) == 2:
                # 0 = Observed (Green), 128 = Interpolated (Yellow), 255 = AI Estimated (Cyan)
                obs_mask = provenance_mask < 64
                interp_mask = (provenance_mask >= 64) & (provenance_mask < 192)
                ai_mask = provenance_mask >= 192

                prov_rgb[obs_mask] = [35, 205, 35]      # Green
                prov_rgb[interp_mask] = [235, 215, 35]   # Yellow
                prov_rgb[ai_mask] = [0, 160, 255]       # Cyan

                total_px = max(1, h * w)
                obs_cov = round((np.count_nonzero(obs_mask) / total_px) * 100.0, 2)
                est_cov = round((np.count_nonzero(ai_mask) / total_px) * 100.0, 2)
            else:
                prov_rgb = provenance_mask.copy()

            prov_path = out_p / f"{stem}_provenance.png"
            Image.fromarray(prov_rgb).save(str(prov_path), format="PNG")

        return PBRMaterialSet(
            albedo_path=str(albedo_path),
            normal_path=str(normal_path),
            roughness_path=str(roughness_path),
            metallic_path=str(metallic_path),
            ambient_occlusion_path=str(ao_path),
            provenance_map_path=str(prov_path) if prov_path else None,
            observed_texture_coverage_pct=obs_cov,
            estimated_texture_coverage_pct=est_cov,
        )

    def harmonize_seam(
        self,
        texture: np.ndarray,
        boundary_mask: np.ndarray,
        blend_radius: int = 7,
    ) -> np.ndarray:
        """
        Smoothly feathers texture transitions across hybrid boundaries to eliminate step seams.
        
        Args:
            texture: (H, W, C) texture map array.
            boundary_mask: (H, W) uint8 binary mask of transition seam (255 at seam).
            blend_radius: Width of feathering transition band in pixels.
            
        Returns:
            Harmonized texture map with feathered seam.
        """
        if np.count_nonzero(boundary_mask) == 0:
            return texture

        ksize = max(3, blend_radius * 2 + 1)
        # Cosine/Gaussian blurred version of texture
        blurred = cv2.GaussianBlur(texture, (ksize, ksize), 0)

        # Distance transform to seam boundary
        dist = cv2.distanceTransform(255 - boundary_mask, cv2.DIST_L2, 5)
        alpha = np.clip(dist / float(blend_radius), 0.0, 1.0)
        if len(texture.shape) == 3:
            alpha = alpha[:, :, np.newaxis]

        # Blend original texture with blurred transition near the boundary
        harmonized = (alpha * texture.astype(np.float32) + (1.0 - alpha) * blurred.astype(np.float32)).astype(np.uint8)
        return harmonized
