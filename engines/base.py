"""
engines/base.py

Abstract Base Architecture for ObjectForge AI Reconstruction Engines.
Decouples multimodal input processing, geometry post-processing, and export
from underlying AI models and photogrammetry solvers.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple, Any


class InputModality(str, Enum):
    SINGLE_IMAGE = "single_image"
    MULTI_VIEW = "multi_view"
    VIDEO = "video"
    LIVE_CAPTURE = "live_capture"


class OutputFormat(str, Enum):
    GLB = "glb"
    GLTF = "gltf"
    OBJ = "obj"
    FBX = "fbx"
    STL = "stl"
    PLY = "ply"
    BLEND = "blend"
    USDZ = "usdz"


class ComputeDevice(str, Enum):
    CUDA = "cuda"
    CPU = "cpu"
    MPS = "mps"
    AUTO = "auto"


class InferenceProfile(str, Enum):
    FAST_LOW_VRAM = "FAST_LOW_VRAM"
    BALANCED = "BALANCED"
    HIGH_QUALITY = "HIGH_QUALITY"
    CPU_FALLBACK = "CPU_FALLBACK"


class AppearanceType(str, Enum):
    VERTEX_COLOR = "vertex_color"
    TEXTURE_MAP_RGB = "texture_map_rgb"
    PBR_MATERIAL = "pbr_material"
    UNTEXTURED = "untextured"


@dataclass
class EngineCapabilities:
    name: str
    version: str
    description: str
    supported_inputs: List[InputModality]
    supported_outputs: List[OutputFormat]
    supported_profiles: List[InferenceProfile]
    appearance_types: List[AppearanceType]
    min_vram_mb: int
    recommended_vram_mb: int
    supports_cpu_fallback: bool
    requires_cuda: bool = False
    supports_gpu: bool = False
    supports_multi_view: bool = False
    supports_video: bool = False
    supports_uv_textures: bool = False
    supports_pbr_materials: bool = False
    model_license: str = "MIT"
    source_license: str = "MIT"


@dataclass
class ReconstructionConfig:
    profile: InferenceProfile = InferenceProfile.FAST_LOW_VRAM
    device: ComputeDevice = ComputeDevice.AUTO
    chunk_size: int = 8192
    mc_resolution: int = 256
    output_formats: List[OutputFormat] = field(default_factory=lambda: [OutputFormat.GLB, OutputFormat.OBJ])
    remove_background: bool = True
    foreground_ratio: float = 0.85
    seed: int = 42
    extra_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReconstructionMetrics:
    model_load_time_s: float = 0.0
    preprocess_time_s: float = 0.0
    inference_time_s: float = 0.0
    mesh_extract_time_s: float = 0.0
    export_time_s: float = 0.0
    total_time_s: float = 0.0
    peak_gpu_memory_mb: float = 0.0
    peak_ram_mb: float = 0.0
    vertex_count: int = 0
    face_count: int = 0
    file_size_bytes: int = 0


@dataclass
class ReconstructionResult:
    success: bool
    output_dir: Path
    primary_mesh_path: Optional[Path] = None
    secondary_mesh_path: Optional[Path] = None
    texture_paths: List[Path] = field(default_factory=list)
    appearance_type: AppearanceType = AppearanceType.UNTEXTURED
    metrics: ReconstructionMetrics = field(default_factory=ReconstructionMetrics)
    metadata: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None


ProgressCallback = Callable[[float, str], None]


class BaseReconstructionEngine(ABC):
    """
    Abstract interface for all ObjectForge AI reconstruction engines.
    """

    @property
    @abstractmethod
    def engine_id(self) -> str:
        """Unique identifier for the engine (e.g., 'triposr_v1')."""
        pass

    @property
    @abstractmethod
    def capabilities(self) -> EngineCapabilities:
        """Declared capabilities and constraints of the engine."""
        pass

    @abstractmethod
    def is_available(self) -> Tuple[bool, str]:
        """
        Check if dependencies and required weights/runtimes are available.
        Returns (is_available, reason_or_status).
        """
        pass

    @abstractmethod
    def validate_config(self, config: ReconstructionConfig) -> Tuple[bool, List[str]]:
        """Validate if the provided configuration is supported by this engine."""
        pass

    @abstractmethod
    def load_model(self, device: str = "cuda") -> None:
        """Load pretrained model weights into memory."""
        pass

    @abstractmethod
    def unload_model(self) -> None:
        """Free model weights and release compute caches."""
        pass

    @abstractmethod
    def reconstruct(
        self,
        input_path: Path,
        output_dir: Path,
        config: ReconstructionConfig,
        progress_callback: Optional[ProgressCallback] = None
    ) -> ReconstructionResult:
        """
        Execute end-to-end 3D reconstruction from visual input.
        """
        pass
