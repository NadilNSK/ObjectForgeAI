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
            supports_gpu=bool(torch.cuda.is_available()),
            supports_multi_view=False,
            supports_video=False,
            supports_uv_textures=False,
            supports_pbr_materials=False,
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

        # Check weights location
        weights_candidates = [
            self._weights_path,
            Path(__file__).resolve().parent.parent / "models" / "triposr" / "model.ckpt",
        ]
        found_weights = None
        for w in weights_candidates:
            if w and Path(w).exists() and Path(w).stat().st_size > 1000000000:
                found_weights = Path(w)
                break

        if found_weights:
            self._logger.info(f"Loading pretrained weights from {found_weights} ({found_weights.stat().st_size / (1024*1024):.1f} MB)...")
            ckpt = torch.load(str(found_weights), map_location="cpu")

            # Map legacy HuggingFace ViT state_dict keys to modern Transformers if needed
            mapped_sd = {}
            for k, v in ckpt.items():
                if k.startswith("image_tokenizer.model.") and "encoder.layer." in k:
                    sub = k[len("image_tokenizer.model."):]
                    sub = sub.replace("encoder.layer.", "layers.")
                    sub = sub.replace(".attention.attention.query.", ".attention.q_proj.")
                    sub = sub.replace(".attention.attention.key.", ".attention.k_proj.")
                    sub = sub.replace(".attention.attention.value.", ".attention.v_proj.")
                    sub = sub.replace(".attention.output.dense.", ".attention.o_proj.")
                    sub = sub.replace(".intermediate.dense.", ".mlp.fc1.")
                    sub = sub.replace(".output.dense.", ".mlp.fc2.")
                    new_k = "image_tokenizer.model." + sub
                    mapped_sd[new_k] = v
                else:
                    mapped_sd[k] = v

            missing, unexpected = model.load_state_dict(mapped_sd, strict=False)
            if missing:
                self._logger.warning(f"Checkpoint loaded with {len(missing)} missing keys.")
            if unexpected:
                self._logger.warning(f"Checkpoint loaded with {len(unexpected)} unexpected keys.")
            self._weights_path = found_weights
            self._logger.info("Pretrained checkpoint weights successfully loaded into neural backbone and decoder.")
        else:
            self._logger.warning("No complete pretrained weights checkpoint found! Executing with base initialized weights.")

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

                # Thresholding logic: Upstream TripoSR uses threshold = 25.0
                requested_thresh = config.extra_params.get("threshold", 25.0)
                d_min, d_max = float(density.min()), float(density.max())

                if d_max > requested_thresh:
                    thresh = requested_thresh
                    self._logger.info(f"Using official isosurface threshold: {thresh:.2f} (Density range: [{d_min:.2f}, {d_max:.2f}])")
                else:
                    self._logger.warning(
                        f"Maximum density ({d_max:.2f}) below requested threshold ({requested_thresh:.2f}). "
                        f"Adapting threshold to midpoint."
                    )
                    thresh = max(0.1, (d_min + d_max) * 0.5)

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

            raw_mesh = trimesh.Trimesh(
                vertices=v_pos.cpu().numpy(),
                faces=t_pos_idx.cpu().numpy(),
                vertex_colors=color.cpu().numpy(),
            )
            metrics.mesh_extract_time_s = time.time() - t_mesh_start
            raw_verts = len(raw_mesh.vertices)
            raw_faces = len(raw_mesh.faces)
            self._logger.info(f"Raw extracted mesh: {raw_verts} vertices, {raw_faces} faces")

            # 6. Asset Optimization & Export
            if progress_callback:
                progress_callback(0.85, "Optimizing mesh topology and decimation...")

            from engines.mesh_optimizer import MeshOptimizer, OptimizationBudget
            optimizer = MeshOptimizer(self._logger)
            opt_budget = config.extra_params.get("optimize_budget", OptimizationBudget.STANDARD)
            if isinstance(opt_budget, str):
                try:
                    opt_budget = OptimizationBudget(opt_budget)
                except ValueError:
                    opt_budget = OptimizationBudget.STANDARD

            optimized_mesh = optimizer.optimize(raw_mesh, budget=opt_budget)

            metrics.vertex_count = len(optimized_mesh.vertices)
            metrics.face_count = len(optimized_mesh.faces)
            self._logger.info(f"Optimized mesh: {metrics.vertex_count} vertices, {metrics.face_count} faces")

            if progress_callback:
                progress_callback(0.9, "Exporting 3D geometry formats (GLB, OBJ)...")
            t_exp_start = time.time()
            raw_glb_path = output_dir / "model_raw.glb"
            glb_path = output_dir / "model.glb"
            obj_path = output_dir / "model.obj"

            raw_mesh.export(str(raw_glb_path))
            optimized_mesh.export(str(glb_path))
            optimized_mesh.export(str(obj_path))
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
                "requested_backend": config.device.value,
                "actual_backend": target_device,
                "chunk_size": chunk_size,
                "mc_resolution": mc_resolution,
                "threshold_used": round(thresh, 4),
                "density_range": [round(d_min, 4), round(d_max, 4)],
                "raw_vertices": raw_verts,
                "raw_faces": raw_faces,
                "vertices": metrics.vertex_count,
                "faces": metrics.face_count,
                "appearance_type": AppearanceType.VERTEX_COLOR.value,
                "glb_size_bytes": metrics.file_size_bytes,
                "artifacts": {
                    "primary_glb": str(glb_path),
                    "raw_glb": str(raw_glb_path),
                    "secondary_obj": str(obj_path),
                    "processed_input": str(processed_path),
                    "mask_image": str(mask_path)
                },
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
