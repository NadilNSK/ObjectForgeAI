"""
engines/vision/base.py

Abstract base classes and contracts for the ObjectForge AI vision subsystem.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from packages.contracts.enums import (
    ObjectCategory,
    ProvenanceSource,
    DetectionMethod,
    ComponentDetectionStatus,
    SelectionMode,
)
from packages.contracts.models import (
    EvidenceItem,
    ObjectDetection,
    ObjectComponent,
    ObjectCharacteristics,
    TargetSelection,
    ObjectAnalysis,
    CaptureRecommendation,
)


@dataclass
class VisionModelInfo:
    """Metadata describing a loaded or registered vision model checkpoint."""
    model_name: str
    model_family: str
    revision: str
    weights_path: Path
    file_size_bytes: int
    software_license: str
    weights_license: str
    is_open_vocabulary: bool
    supported_devices: List[str]
    current_device: str = "cpu"
    is_loaded: bool = False


@dataclass
class VisionEngineCapabilities:
    """Engine capabilities report for hardware and task planning."""
    engine_name: str
    version: str
    supports_cpu: bool = True
    supports_cuda: bool = False
    supports_open_vocabulary: bool = True
    supports_component_decomposition: bool = True
    supports_saliency_fallback: bool = True
    min_ram_mb: int = 1024
    min_vram_mb: int = 0
    registered_models: List[str] = field(default_factory=list)


class BaseVisionDetector(ABC):
    """Abstract 2D object detector interface."""

    @property
    @abstractmethod
    def model_info(self) -> VisionModelInfo:
        pass

    @abstractmethod
    def detect(
        self,
        image_path: Path,
        confidence_threshold: float = 0.25,
        target_labels: Optional[List[str]] = None,
    ) -> List[ObjectDetection]:
        pass


class BaseOpenVocabularyDetector(ABC):
    """Abstract open-vocabulary prompt-driven detector."""

    @property
    @abstractmethod
    def model_info(self) -> VisionModelInfo:
        pass

    @abstractmethod
    def detect_prompted(
        self,
        image_path: Path,
        text_queries: List[str],
        confidence_threshold: float = 0.15,
    ) -> List[ObjectDetection]:
        pass


class BaseTargetSelector(ABC):
    """Abstract target selector resolving multi-object ambiguity."""

    @abstractmethod
    def select_target(
        self,
        detections: List[ObjectDetection],
        target_id: Optional[str] = None,
        manual_bbox: Optional[Tuple[float, float, float, float]] = None,
        user_label: Optional[str] = None,
        user_category: Optional[ObjectCategory] = None,
    ) -> Tuple[Optional[ObjectDetection], TargetSelection]:
        pass


class BaseCharacteristicAnalyzer(ABC):
    """Abstract image-level photometric and geometric characteristic analyzer."""

    @abstractmethod
    def analyze_crop(
        self,
        image_path: Path,
        bounding_box_2d: Tuple[float, float, float, float],
        mask: Optional[Any] = None,
    ) -> ObjectCharacteristics:
        pass


class BaseComponentAnalyzer(ABC):
    """Abstract visible component decomposition analyzer."""

    @abstractmethod
    def analyze_components(
        self,
        image_path: Path,
        target_detection: ObjectDetection,
        candidate_components: Optional[List[str]] = None,
        confidence_threshold: float = 0.12,
    ) -> List[ObjectComponent]:
        pass


class BaseCaptureGuidanceGenerator(ABC):
    """Abstract object-specific capture recommendation generator."""

    @abstractmethod
    def generate_guidance(
        self,
        object_analysis: ObjectAnalysis,
        target_detection: ObjectDetection,
        characteristics: Optional[ObjectCharacteristics] = None,
    ) -> List[CaptureRecommendation]:
        pass
