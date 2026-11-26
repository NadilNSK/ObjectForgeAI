"""
engines/segmentation/model_manager.py

Resource-aware model manager for the ObjectForge AI segmentation subsystem.
Handles checkpoint verification, device allocation (CPU/CUDA), memory management,
and graceful fallback under memory constraints.
"""

import gc
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple, Any

import torch

from engines.segmentation.base import SegmentationModelInfo

logger = logging.getLogger("ObjectForge.SegmentationModelManager")


class SegmentationModelManager:
    """
    Manages lifecycle, memory allocation, and checkpoint integrity of segmentation models.
    Supports FastSAM and future SAM / MobileSAM model variants.
    """

    MODEL_SPECS = {
        "fastsam-s": {
            "family": "FastSAM",
            "filename": "FastSAM-s.pt",
            "revision": "s-v1.0",
            "software_license": "AGPL-3.0",
            "weights_license": "Apache-2.0",
            "supports_box_prompt": True,
            "supports_point_prompt": True,
            "supports_multimask": True,
            "supports_text_prompt": True,
            "min_ram_mb": 1024,
            "min_vram_mb": 1024,
        },
        "fastsam-x": {
            "family": "FastSAM",
            "filename": "FastSAM-x.pt",
            "revision": "x-v1.0",
            "software_license": "AGPL-3.0",
            "weights_license": "Apache-2.0",
            "supports_box_prompt": True,
            "supports_point_prompt": True,
            "supports_multimask": True,
            "supports_text_prompt": True,
            "min_ram_mb": 2048,
            "min_vram_mb": 2048,
        },
        "sam2.1-t": {
            "family": "SAM2",
            "filename": "sam2.1_t.pt",
            "revision": "2.1-Hiera-Tiny",
            "software_license": "AGPL-3.0 / Apache-2.0",
            "weights_license": "Apache-2.0",
            "supports_box_prompt": True,
            "supports_point_prompt": True,
            "supports_multimask": True,
            "supports_text_prompt": False,
            "min_ram_mb": 2048,
            "min_vram_mb": 2048,
        },
    }

    def __init__(
        self,
        models_dir: Optional[Path] = None,
        default_device: str = "cpu",
        logger_instance: Optional[logging.Logger] = None,
    ):
        self.logger = logger_instance or logger
        self.models_dir = models_dir or (Path(__file__).resolve().parent.parent.parent / "models" / "segmentation")
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.default_device = default_device
        self._loaded_models: Dict[str, Any] = {}
        self._model_infos: Dict[str, SegmentationModelInfo] = {}

    def get_supported_device(self, requested_device: Optional[str] = None) -> str:
        """
        Validates whether requested device (cpu or cuda) is actually operational.
        Falls back safely to CPU if CUDA is requested but not genuinely operational.
        """
        device = (requested_device or self.default_device).lower().strip()
        if device == "cuda":
            if torch.cuda.is_available():
                try:
                    test_tensor = torch.zeros(1, device="cuda")
                    del test_tensor
                    torch.cuda.empty_cache()
                    return "cuda"
                except Exception as e:
                    self.logger.warning(f"CUDA tensor probe failed: {e}. Falling back to CPU.")
                    return "cpu"
            else:
                self.logger.warning("CUDA requested but not available. Falling back to CPU.")
                return "cpu"
        return "cpu"

    def get_model_path(self, model_key: str) -> Path:
        model_key = model_key.lower().strip()
        spec = self.MODEL_SPECS.get(model_key)
        if not spec:
            raise ValueError(f"Unknown segmentation model key: '{model_key}'. Supported: {list(self.MODEL_SPECS.keys())}")
        return self.models_dir / spec["filename"]

    def is_model_available(self, model_key: str) -> Tuple[bool, str]:
        try:
            path = self.get_model_path(model_key)
            if not path.exists():
                return False, f"Weights file not found at {path}"
            size = path.stat().st_size
            if size < 1000:
                return False, f"Weights file at {path} appears corrupt (size {size} bytes)"
            return True, f"Weights verified ({size / (1024*1024):.1f} MB)"
        except Exception as e:
            return False, str(e)

    def load_model(self, model_key: str = "fastsam-s", device: Optional[str] = None) -> Any:
        model_key = model_key.lower().strip()
        spec = self.MODEL_SPECS.get(model_key)
        if not spec:
            raise ValueError(f"Unknown segmentation model key: '{model_key}'")

        target_device = self.get_supported_device(device)
        cache_key = f"{model_key}_{target_device}"

        if cache_key in self._loaded_models:
            return self._loaded_models[cache_key]

        weights_path = self.get_model_path(model_key)
        if not weights_path.exists():
            raise FileNotFoundError(
                f"Model weights for '{model_key}' not found at {weights_path}. "
                f"Please ensure {spec['filename']} is placed in {self.models_dir}."
            )

        self.logger.info(f"Loading {spec['family']} model '{model_key}' onto {target_device}...")

        try:
            if spec["family"] == "SAM2":
                from ultralytics import SAM
                model = SAM(str(weights_path))
            else:
                from ultralytics import FastSAM
                model = FastSAM(str(weights_path))
            # Move to target device if needed
            if target_device == "cuda":
                model.to("cuda")

            self._loaded_models[cache_key] = model
            self._model_infos[cache_key] = SegmentationModelInfo(
                model_name=model_key,
                model_family=spec["family"],
                revision=spec["revision"],
                weights_path=weights_path,
                file_size_bytes=weights_path.stat().st_size,
                software_license=spec["software_license"],
                weights_license=spec["weights_license"],
                supports_box_prompt=spec["supports_box_prompt"],
                supports_point_prompt=spec["supports_point_prompt"],
                supports_multimask=spec["supports_multimask"],
                supports_text_prompt=spec["supports_text_prompt"],
                supported_devices=["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"],
                current_device=target_device,
                is_loaded=True,
            )
            return model
        except Exception as e:
            self.logger.error(f"Failed to load segmentation model '{model_key}': {e}")
            raise

    def unload_model(self, model_key: str, device: Optional[str] = None) -> None:
        target_device = device or self.default_device
        cache_key = f"{model_key.lower().strip()}_{target_device}"
        if cache_key in self._loaded_models:
            del self._loaded_models[cache_key]
            if cache_key in self._model_infos:
                del self._model_infos[cache_key]
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            self.logger.info(f"Unloaded segmentation model '{cache_key}'")

    def unload_all(self) -> None:
        self._loaded_models.clear()
        self._model_infos.clear()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        self.logger.info("Unloaded all segmentation models from memory.")
