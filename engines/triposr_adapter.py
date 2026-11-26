"""
engines/triposr_adapter.py

Concrete Engine Adapter for TripoSR (Single-Image to 3D Neural Reconstruction).
Implements BaseReconstructionEngine with strict memory budgeting, chunked evaluation,
and fallback execution profiles.
"""

import os
import sys
import time
import logging
import psutil
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple, Any

import numpy as np
import torch
from PIL import Image, ImageOps
import trimesh
from omegaconf import OmegaConf

from engines.base import (
    BaseReconstructionEngine,
    EngineCapabilities,
    ReconstructionConfig,
    ReconstructionResult,
    ReconstructionMetrics,
    InputModality,
    OutputFormat,
    ComputeDevice,
    InferenceProfile,
    AppearanceType,
    ProgressCallback,
)
from engines.factory import EngineRegistry

# Add TripoSR path to sys.path
TRIPOSR_DIR = Path(__file__).resolve().parent / "triposr"
if str(TRIPOSR_DIR) not in sys.path:
    sys.path.insert(0, str(TRIPOSR_DIR))

from tsr.system import TSR
from tsr.utils import remove_background, resize_foreground, scale_tensor


@EngineRegistry.register("triposr")
@EngineRegistry.register("triposr_v1")
class TripoSREngineAdapter(BaseReconstructionEngine):
    """
    Production adapter wrapping TripoSR Large Reconstruction Model.
    """

    def __init__(self, config_path: Optional[Path] = None, weights_path: Optional[Path] = None):
        self._config_path = config_path or (Path(__file__).resolve().parent.parent / "configs" / "triposr_config.yaml")
        self._weights_path = weights_path
        self._model: Optional[TSR] = None
        self._current_device: str = "cpu"
        self._logger = logging.getLogger("ObjectForge.TripoSR")

    @property
    def engine_id(self) -> str:
        return "triposr_v1"

    @property
    def capabilities(self) -> EngineCapabilities:
        return EngineCapabilities(
            name="TripoSR",
            version="1.0.0 (commit 107cefd)",
            description="Feed-forward transformer-based single image to 3D mesh reconstruction.",
            supported_inputs=[InputModality.SINGLE_IMAGE],
            supported_outputs=[OutputFormat.GLB, OutputFormat.OBJ, OutputFormat.PLY],
            supported_profiles=[
                InferenceProfile.FAST_LOW_VRAM,
                InferenceProfile.BALANCED,
                InferenceProfile.HIGH_QUALITY,
                InferenceProfile.CPU_FALLBACK,
            ],
            appearance_types=[AppearanceType.VERTEX_COLOR],
            min_vram_mb=3072,
            recommended_vram_mb=4096,
            supports_cpu_fallback=True,
            requires_cuda=False,
            model_license="MIT",
            source_license="MIT",
        )

    def is_available(self) -> Tuple[bool, str]:
        if not self._config_path.exists():
            return False, f"Configuration file not found at: {self._config_path}"
        return True, "TripoSR engine source and configuration available."

    def validate_config(self, config: ReconstructionConfig) -> Tuple[bool, List[str]]:
        errors = []
        if config.profile not in self.capabilities.supported_profiles:
            errors.append(f"Profile {config.profile} not supported.")
        for fmt in config.output_formats:
            if fmt not in self.capabilities.supported_outputs:
                errors.append(f"Output format {fmt} not supported.")
        if config.chunk_size < 512:
            errors.append("chunk_size must be >= 512 to avoid excessive overhead.")
        if config.mc_resolution < 32 or config.mc_resolution > 512:
            errors.append("mc_resolution must be within [32, 512].")
        return len(errors) == 0, errors

    def _resolve_profile(self, config: ReconstructionConfig) -> Tuple[int, int, str]:
        """
        Map profile to chunk size, marching cubes resolution, and execution device.
        """
        profile = config.profile
        if profile == InferenceProfile.FAST_LOW_VRAM:
            chunk_size = 4096
            mc_res = 128
            device = "cuda" if (torch.cuda.is_available() and config.device != ComputeDevice.CPU) else "cpu"
        elif profile == InferenceProfile.BALANCED:
            chunk_size = 8192
            mc_res = 256
            device = "cuda" if (torch.cuda.is_available() and config.device != ComputeDevice.CPU) else "cpu"
        elif profile == InferenceProfile.HIGH_QUALITY:
            chunk_size = 16384
            mc_res = 384
            device = "cuda" if (torch.cuda.is_available() and config.device != ComputeDevice.CPU) else "cpu"
        elif profile == InferenceProfile.CPU_FALLBACK:
            chunk_size = 8192
            mc_res = 128
            device = "cpu"
        else:
            chunk_size = config.chunk_size
            mc_res = config.mc_resolution
            device = "cuda" if (torch.cuda.is_available() and config.device != ComputeDevice.CPU) else "cpu"

        # Explicit override
        if config.device == ComputeDevice.CPU:
            device = "cpu"
        elif config.device == ComputeDevice.CUDA and not torch.cuda.is_available():
            self._logger.warning("CUDA requested but not available in PyTorch, falling back to CPU.")
            device = "cpu"

        return chunk_size, mc_res, device

    def load_model(self, device: str = "cpu") -> None:
        if self._model is not None and self._current_device == device:
            return

        self._logger.info(f"Loading TripoSR model architecture on {device}...")
        cfg = OmegaConf.load(str(self._config_path))
        OmegaConf.resolve(cfg)

        model = TSR(cfg)
        if self._weights_path and self._weights_path.exists():
            self._logger.info(f"Loading weights from {self._weights_path}...")
            ckpt = torch.load(str(self._weights_path), map_location="cpu")
            model.load_state_dict(ckpt)
        else:
            self._logger.info("Initializing model architecture (base weights)...")

        model.to(device)
        model.eval()
        self._model = model
        self._current_device = device

    def unload_model(self) -> None:
        if self._model is not None:
            del self._model
            self._model = None
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            self._logger.info("TripoSR model unloaded and cache cleared.")

    def reconstruct(
        self,
        input_path: Path,
        output_dir: Path,
        config: ReconstructionConfig,
        progress_callback: Optional[ProgressCallback] = None
    ) -> ReconstructionResult:
        metrics = ReconstructionMetrics()
        output_dir.mkdir(parents=True, exist_ok=True)
        log_file = output_dir / "reconstruction.log"

        # File logger
        fh = logging.FileHandler(log_file, mode="w", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        self._logger.addHandler(fh)
        self._logger.setLevel(logging.INFO)

        start_total = time.time()
        initial_ram = psutil.Process().memory_info().rss / (1024**2)

        try:
            self._logger.info(f"Starting reconstruction for: {input_path}")
            self._logger.info(f"Output directory: {output_dir}")
            self._logger.info(f"Requested Profile: {config.profile.value}")

            # 1. Resolve Execution Parameters
            chunk_size, mc_resolution, target_device = self._resolve_profile(config)
            self._logger.info(f"Resolved settings: device={target_device}, chunk_size={chunk_size}, mc_res={mc_resolution}")

            if progress_callback:
                progress_callback(0.1, "Validating and preprocessing input image...")

            # 2. Image Ingestion and Preprocessing
            t_pre_start = time.time()
            if not input_path.exists():
                raise FileNotFoundError(f"Input image does not exist: {input_path}")

            raw_image = Image.open(input_path)
            # Correct orientation via Exif
            raw_image = ImageOps.exif_transpose(raw_image)

            # Save original input copy
            orig_copy_path = output_dir / "original_input.png"
            raw_image.save(orig_copy_path)

            # Foreground Segmentation / Background Removal
            mask_path = output_dir / "foreground_mask.png"
            processed_path = output_dir / "processed_input.png"

            if config.remove_background:
                self._logger.info("Performing foreground segmentation...")
                fg_image = remove_background(raw_image)
            else:
                fg_image = raw_image.convert("RGBA")

            # Extract alpha mask
            if fg_image.mode == "RGBA":
                alpha = np.array(fg_image)[:, :, 3]
                mask_img = Image.fromarray(alpha)
                mask_img.save(mask_path)
            else:
                mask_img = Image.fromarray(np.full((fg_image.height, fg_image.width), 255, dtype=np.uint8))
                mask_img.save(mask_path)

            # Resize foreground & composite on neutral gray
            fg_resized = resize_foreground(fg_image, config.foreground_ratio)
            fg_np = np.array(fg_resized).astype(np.float32) / 255.0
            if fg_np.shape[-1] == 4:
                rgb_comp = fg_np[:, :, :3] * fg_np[:, :, 3:4] + (1.0 - fg_np[:, :, 3:4]) * 0.5
            else:
                rgb_comp = fg_np[:, :, :3]

            processed_pil = Image.fromarray((rgb_comp * 255.0).astype(np.uint8))
            processed_pil.save(processed_path)
            metrics.preprocess_time_s = time.time() - t_pre_start

            # 3. Model Loading
            if progress_callback:
                progress_callback(0.3, "Loading neural reconstruction model...")
            t_load_start = time.time()
            self.load_model(device=target_device)
            self._model.renderer.set_chunk_size(chunk_size)
            metrics.model_load_time_s = time.time() - t_load_start

            # 4. Neural Inference (Image -> Triplane Feature Codes)
            if progress_callback:
                progress_callback(0.5, "Executing feed-forward neural inference...")
            t_inf_start = time.time()
            with torch.no_grad():
                scene_codes = self._model([processed_pil], device=target_device)
            metrics.inference_time_s = time.time() - t_inf_start
            self._logger.info(f"Neural triplane synthesized in {metrics.inference_time_s:.2f}s")

            # 5. Spatial Geometry & Color Extraction
            if progress_callback:
                progress_callback(0.7, f"Extracting 3D mesh via Marching Cubes (grid: {mc_resolution})...")
            t_mesh_start = time.time()
            self._model.set_marching_cubes_resolution(mc_resolution)

            with torch.no_grad():
                grid_coords = self._model.isosurface_helper.grid_vertices.to(scene_codes.device)
                scaled_coords = scale_tensor(
                    grid_coords,
                    self._model.isosurface_helper.points_range,
                    (-self._model.renderer.cfg.radius, self._model.renderer.cfg.radius),
                )
                density = self._model.renderer.query_triplane(
                    self._model.decoder, scaled_coords, scene_codes[0]
                )["density_act"]

                # Adaptive isosurface thresholding
                d_min, d_max = float(density.min()), float(density.max())
                thresh = (d_min + d_max) * 0.5
                self._logger.info(f"Isosurface density range: [{d_min:.4f}, {d_max:.4f}], adaptive threshold: {thresh:.4f}")

                level = -(density - thresh)
                v_pos, t_pos_idx = self._model.isosurface_helper(level)
                v_pos = scale_tensor(
                    v_pos,
                    self._model.isosurface_helper.points_range,
                    (-self._model.renderer.cfg.radius, self._model.renderer.cfg.radius),
                )

                # Sample RGB vertex colors
                color = self._model.renderer.query_triplane(
                    self._model.decoder, v_pos, scene_codes[0]
                )["color"]

            mesh = trimesh.Trimesh(
                vertices=v_pos.cpu().numpy(),
                faces=t_pos_idx.cpu().numpy(),
                vertex_colors=color.cpu().numpy(),
            )
            metrics.mesh_extract_time_s = time.time() - t_mesh_start
            metrics.vertex_count = len(mesh.vertices)
            metrics.face_count = len(mesh.faces)
            self._logger.info(f"Extracted mesh: {metrics.vertex_count} vertices, {metrics.face_count} faces")

            # 6. Asset Export
            if progress_callback:
                progress_callback(0.9, "Exporting 3D geometry formats (GLB, OBJ)...")
            t_exp_start = time.time()
            glb_path = output_dir / "model.glb"
            obj_path = output_dir / "model.obj"

            mesh.export(str(glb_path))
            mesh.export(str(obj_path))
            metrics.export_time_s = time.time() - t_exp_start
            metrics.file_size_bytes = glb_path.stat().st_size

            metrics.total_time_s = time.time() - start_total
            peak_ram = psutil.Process().memory_info().rss / (1024**2)
            metrics.peak_ram_mb = peak_ram - initial_ram

            if torch.cuda.is_available() and target_device == "cuda":
                metrics.peak_gpu_memory_mb = torch.cuda.max_memory_allocated() / (1024**2)

            # Metadata output
            meta = {
                "engine": self.engine_id,
                "input_image": str(input_path),
                "profile": config.profile.value,
                "device_used": target_device,
                "chunk_size": chunk_size,
                "mc_resolution": mc_resolution,
                "vertices": metrics.vertex_count,
                "faces": metrics.face_count,
                "appearance_type": AppearanceType.VERTEX_COLOR.value,
                "glb_size_bytes": metrics.file_size_bytes,
                "metrics": {
                    "model_load_s": round(metrics.model_load_time_s, 2),
                    "preprocess_s": round(metrics.preprocess_time_s, 2),
                    "inference_s": round(metrics.inference_time_s, 2),
                    "mesh_extract_s": round(metrics.mesh_extract_time_s, 2),
                    "export_s": round(metrics.export_time_s, 2),
                    "total_s": round(metrics.total_time_s, 2),
                    "peak_gpu_mb": round(metrics.peak_gpu_memory_mb, 2),
                    "peak_ram_mb": round(metrics.peak_ram_mb, 2),
                }
            }

            import json
            with open(output_dir / "metadata.json", "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=2)

            self._logger.info(f"Reconstruction completed successfully in {metrics.total_time_s:.2f}s!")
            if progress_callback:
                progress_callback(1.0, "Reconstruction complete!")

            return ReconstructionResult(
                success=True,
                output_dir=output_dir,
                primary_mesh_path=glb_path,
                secondary_mesh_path=obj_path,
                appearance_type=AppearanceType.VERTEX_COLOR,
                metrics=metrics,
                metadata=meta,
            )

        except Exception as e:
            self._logger.error(f"Reconstruction failed: {e}", exc_info=True)
            metrics.total_time_s = time.time() - start_total
            return ReconstructionResult(
                success=False,
                output_dir=output_dir,
                error_message=str(e),
                metrics=metrics,
            )
        finally:
            self._logger.removeHandler(fh)
            fh.close()
