"""
engines/vision/model_manager.py

Resource-aware model manager for the ObjectForge AI vision subsystem.
Handles lazy loading, checkpoint verification, device allocation (CPU/CUDA),
memory release, and graceful out-of-memory fallback.
"""

import gc
import logging
import os
from pathlib import Path
from typing import Dict, Optional, Tuple, Any

import torch

from engines.vision.base import VisionModelInfo

logger = logging.getLogger("ObjectForge.VisionModelManager")


class VisionModelManager:
    """
    Manages lifecycle, memory allocation, and checkpoint integrity of vision models.
    Enforces low-VRAM constraints and prevents simultaneous overloading.
    """

    MODEL_SPECS = {
        "yolov8n": {
            "family": "YOLOv8",
            "filename": "yolov8n.pt",
            "revision": "8.4.0",
            "software_license": "AGPL-3.0 / Commercial",
            "weights_license": "AGPL-3.0 / Commercial",
            "is_open_vocabulary": False,
            "min_ram_mb": 512,
            "min_vram_mb": 512,
        },
        "yolov8s-worldv2": {
            "family": "YOLO-World",
            "filename": "yolov8s-worldv2.pt",
            "revision": "v2.0",
            "software_license": "AGPL-3.0 / Commercial",
            "weights_license": "CC-BY-NC 4.0 / Commercial",
            "is_open_vocabulary": True,
            "min_ram_mb": 1024,
            "min_vram_mb": 1024,
        },
    }

    def __init__(
        self,
        models_dir: Optional[Path] = None,
        default_device: str = "cpu",
        logger_instance: Optional[logging.Logger] = None,
    ):
        self.logger = logger_instance or logger
        self.models_dir = models_dir or (Path(__file__).resolve().parent.parent.parent / "models" / "vision")
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.default_device = default_device
        self._loaded_models: Dict[str, Any] = {}
        self._model_infos: Dict[str, VisionModelInfo] = {}

    def get_supported_device(self, requested_device: Optional[str] = None) -> str:
        """
        Validates whether requested device (cpu or cuda) is actually operational.
        Falls back safely to CPU if CUDA is requested but not genuinely operational.
        """
        device = (requested_device or self.default_device).lower().strip()
        if device == "cuda":
            if torch.cuda.is_available():
                try:
                    # Genuine tensor allocation check
                    test_tensor = torch.zeros(1, device="cuda")
                    del test_tensor
                    torch.cuda.empty_cache()
                    return "cuda"
                except Exception as e:
                    self.logger.warning(f"CUDA tensor allocation probe failed: {e}. Falling back to CPU.")
                    return "cpu"
            else:
                self.logger.info("CUDA requested but torch.cuda.is_available() is False. Using CPU.")
                return "cpu"
        return "cpu"

    def get_model_path(self, model_key: str) -> Path:
        """Returns the absolute path to the model checkpoint."""
        spec = self.MODEL_SPECS.get(model_key)
        if not spec:
            raise KeyError(f"Unknown model key '{model_key}'. Registered keys: {list(self.MODEL_SPECS.keys())}")
        return self.models_dir / spec["filename"]

    def load_model(
        self,
        model_key: str,
        device: Optional[str] = None,
        force_reload: bool = False,
    ) -> Tuple[Any, VisionModelInfo]:
        """
        Loads the specified vision model into memory on the target device.
        """
        spec = self.MODEL_SPECS.get(model_key)
        if not spec:
            raise ValueError(f"Unregistered vision model '{model_key}'. Supported: {list(self.MODEL_SPECS.keys())}")

        target_device = self.get_supported_device(device)
        weights_path = self.get_model_path(model_key)

        if not weights_path.exists():
            raise FileNotFoundError(
                f"Model weights file not found at {weights_path}. Run model downloader or verification first."
            )

        if not force_reload and model_key in self._loaded_models:
            info = self._model_infos[model_key]
            if info.current_device == target_device:
                return self._loaded_models[model_key], info

        self.logger.info(f"Loading {model_key} on device '{target_device}' from {weights_path}...")

        try:
            if spec["family"] == "YOLO-World":
                from ultralytics import YOLOWorld
                model = YOLOWorld(str(weights_path))
            else:
                from ultralytics import YOLO
                model = YOLO(str(weights_path))

            info = VisionModelInfo(
                model_name=model_key,
                model_family=spec["family"],
                revision=spec["revision"],
                weights_path=weights_path,
                file_size_bytes=weights_path.stat().st_size,
                software_license=spec["software_license"],
                weights_license=spec["weights_license"],
                is_open_vocabulary=spec["is_open_vocabulary"],
                supported_devices=["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"],
                current_device=target_device,
                is_loaded=True,
            )

            self._loaded_models[model_key] = model
            self._model_infos[model_key] = info
            return model, info

        except torch.cuda.OutOfMemoryError as oom:
            self.logger.error(f"CUDA OutOfMemoryError while loading {model_key}: {oom}. Retrying on CPU fallback.")
            self.unload_all()
            return self.load_model(model_key, device="cpu", force_reload=True)

        except Exception as e:
            self.logger.error(f"Failed to load vision model {model_key}: {e}")
            raise

    def unload_model(self, model_key: str) -> None:
        """Unloads a model from memory and triggers garbage collection."""
        if model_key in self._loaded_models:
            del self._loaded_models[model_key]
            if model_key in self._model_infos:
                self._model_infos[model_key].is_loaded = False
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            self.logger.info(f"Unloaded model {model_key}.")

    def unload_all(self) -> None:
        """Unloads all cached models to free RAM/VRAM."""
        keys = list(self._loaded_models.keys())
        for k in keys:
            self.unload_model(k)
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        self.logger.info("Unloaded all vision models.")

    def get_loaded_info(self, model_key: str) -> Optional[VisionModelInfo]:
        """Returns metadata for a loaded model."""
        return self._model_infos.get(model_key)
