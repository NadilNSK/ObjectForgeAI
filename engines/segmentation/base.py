"""
engines/segmentation/base.py

Abstract base classes, model metadata, and interfaces for the ObjectForge AI
segmentation, foreground extraction, and interactive target selection engine.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import numpy as np

from packages.contracts.enums import (
    SegmentationPromptType,
    MaskOperationType,
    QualityRating,
    CaptureQualityProfile,
)
from packages.contracts.models import (
    SegmentationPrompt,
    SegmentationCandidate,
    MaskArtifact,
    MaskRevision,
    MaskQualityReport,
    ForegroundExtractionResult,
    SegmentationResult,
)


@dataclass
class SegmentationModelInfo:
    """Metadata describing a segmentation checkpoint."""
    model_name: str
    model_family: str
    revision: str
    weights_path: Path
    file_size_bytes: int
    software_license: str
    weights_license: str
    supports_box_prompt: bool = True
    supports_point_prompt: bool = True
    supports_multimask: bool = True
    supports_text_prompt: bool = False
    supported_devices: List[str] = field(default_factory=lambda: ["cpu", "cuda"])
    current_device: str = "cpu"
    is_loaded: bool = False


@dataclass
class SegmentationCapabilities:
    """Declared capabilities of a segmentation engine adapter."""
    engine_name: str
    version: str
    supports_box: bool = True
    supports_points: bool = True
    supports_text: bool = False
    supports_multimask: bool = True
    supports_interactive_editing: bool = True
    supports_alpha_matting: bool = True
    supports_thin_structure_safeguards: bool = True
    min_ram_mb: int = 1024
    min_vram_mb: int = 0
    registered_models: List[str] = field(default_factory=list)


class BaseSegmenter(ABC):
    """Abstract segmentation adapter isolating model architecture specifics."""

    @property
    @abstractmethod
    def model_info(self) -> SegmentationModelInfo:
        pass

    @property
    @abstractmethod
    def capabilities(self) -> SegmentationCapabilities:
        pass

    @abstractmethod
    def is_available(self) -> Tuple[bool, str]:
        pass

    @abstractmethod
    def segment(
        self,
        image_bgr: np.ndarray,
        prompt: SegmentationPrompt,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
    ) -> List[Tuple[np.ndarray, float]]:
        """
        Execute segmentation given an image and prompt.
        Returns ordered list of (mask_uint8, predicted_iou) candidates,
        where mask_uint8 has shape (H, W) with values in {0, 255}.
        """
        pass
