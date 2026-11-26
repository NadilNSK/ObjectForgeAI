"""
packages/contracts/interfaces.py

Replaceable abstract engine interfaces for ObjectForge AI.
Enforces modularity across detection, understanding, segmentation, tracking,
evidence analysis, capture guidance, pose estimation, dense MVS, generative AI,
mesh processing, texturing, material estimation, quality validation, and export.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

from packages.contracts.enums import (
    InputModality,
    OutputFormat,
    ReconstructionMode,
    CaptureQualityProfile,
)
from packages.contracts.models import (
    EvidenceItem,
    EvidenceCollection,
    ObjectDetection,
    ObjectAnalysis,
    SegmentationResult,
    SegmentationPrompt,
    TrackingResult,
    EvidenceQualityReport,
    CaptureRecommendation,
    CameraPose,
    CoverageReport,
    ReconstructionPlan,
    ReconstructionRequest,
    ReconstructionResult,
    AssetQualityReport,
    ExportedAsset,
)


class BaseModularEngine(ABC):
    """Common foundation for all ObjectForge AI modular service engines."""

    @property
    @abstractmethod
    def engine_id(self) -> str:
        """Unique engine implementation identifier (e.g. 'yolo_v11', 'grounding_dino', 'triposr_v1')."""
        pass

    @property
    @abstractmethod
    def version(self) -> str:
        """Semantic version of the engine."""
        pass

    @abstractmethod
    def is_available(self) -> Tuple[bool, str]:
        """Check hardware, toolchain, and weight availability."""
        pass


class ObjectDetector(BaseModularEngine):
    """Detects and localizes objects in 2D evidence frames."""

    @abstractmethod
    def detect(
        self,
        evidence: EvidenceItem,
        confidence_threshold: float = 0.35,
        text_prompt: Optional[str] = None
    ) -> List[ObjectDetection]:
        """Execute object detection on a single evidence item."""
        pass


class ObjectUnderstandingEngine(BaseModularEngine):
    """Extracts semantic, geometric, structural, and optical properties."""

    @abstractmethod
    def analyze_object(
        self,
        evidence: EvidenceItem,
        detection: ObjectDetection,
        additional_evidence: Optional[List[EvidenceItem]] = None
    ) -> ObjectAnalysis:
        """Perform deep component and attribute analysis on confirmed target object."""
        pass


class SegmentationEngine(BaseModularEngine):
    """Extracts high-precision foreground alpha mattes and contours."""

    @abstractmethod
    def segment(
        self,
        evidence: EvidenceItem,
        detection: ObjectDetection,
        output_mask_path: Path
    ) -> SegmentationResult:
        """Extract silhouette mask isolating the target object."""
        pass

    @abstractmethod
    def segment_prompt(
        self,
        evidence: EvidenceItem,
        prompt: SegmentationPrompt,
        output_dir: Path,
        quality_profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD
    ) -> SegmentationResult:
        """Extract silhouette mask given flexible prompt (box, points, or combination)."""
        pass


class ObjectTracker(BaseModularEngine):
    """Tracks target objects across temporal video frame sequences."""

    @abstractmethod
    def track_object(
        self,
        video_evidence: EvidenceItem,
        initial_detection: ObjectDetection,
        frame_interval: int = 5
    ) -> TrackingResult:
        """Track object through video, returning bounding boxes and occlusion data."""
        pass


class EvidenceAnalyzer(BaseModularEngine):
    """Audits sharpness, exposure, motion blur, and photogrammetric suitability."""

    @abstractmethod
    def analyze_item(self, evidence: EvidenceItem) -> EvidenceQualityReport:
        """Analyze technical quality of a single evidence file."""
        pass

    @abstractmethod
    def analyze_collection(self, collection: EvidenceCollection) -> List[EvidenceQualityReport]:
        """Batch-evaluate quality across an entire evidence collection."""
        pass


class CaptureGuidanceEngine(BaseModularEngine):
    """Generates interactive capture directives tailored to target object characteristics."""

    @abstractmethod
    def generate_guidance(
        self,
        analysis: ObjectAnalysis,
        current_evidence: Optional[EvidenceCollection] = None
    ) -> List[CaptureRecommendation]:
        """Provide step-by-step photographic instructions for complete 360-degree coverage."""
        pass


class ReconstructionPlanner(BaseModularEngine):
    """Resolves optimal reconstruction mode, engine, and resource budgets."""

    @abstractmethod
    def plan_reconstruction(
        self,
        collection: EvidenceCollection,
        target_object: ObjectDetection,
        user_preference: Optional[ReconstructionMode] = None,
        target_quality: CaptureQualityProfile = CaptureQualityProfile.STANDARD
    ) -> ReconstructionPlan:
        """Determine whether Quick AI, Accurate Scan, or Hybrid Pro is feasible."""
        pass


class CameraPoseEstimator(BaseModularEngine):
    """Structure-from-Motion (SfM) camera registration and sparse triangulation."""

    @abstractmethod
    def estimate_poses(
        self,
        collection: EvidenceCollection,
        work_dir: Path
    ) -> Tuple[List[CameraPose], CoverageReport]:
        """Calculate camera external poses, intrinsics, and coverage statistics."""
        pass


class DenseReconstructionEngine(BaseModularEngine):
    """Multi-View Stereo (MVS) dense depth and point cloud fusion."""

    @abstractmethod
    def reconstruct_dense(
        self,
        collection: EvidenceCollection,
        poses: List[CameraPose],
        work_dir: Path
    ) -> Path:
        """Generate high-density point cloud or volumetric depth maps."""
        pass


class GenerativeReconstructionEngine(BaseModularEngine):
    """Feed-forward neural single/few-view 3D reconstruction."""

    @abstractmethod
    def generate_mesh(
        self,
        request: ReconstructionRequest,
        primary_evidence: EvidenceItem,
        output_dir: Path
    ) -> ReconstructionResult:
        """Synthesize 3D geometry from single or sparse visual inputs."""
        pass


class HybridReconstructionEngine(BaseModularEngine):
    """Fuses multi-view photogrammetry with generative neural completion."""

    @abstractmethod
    def reconstruct_hybrid(
        self,
        request: ReconstructionRequest,
        observed_mesh_path: Path,
        collection: EvidenceCollection,
        output_dir: Path
    ) -> ReconstructionResult:
        """Fuse photogrammetric geometry with AI completion for occluded areas."""
        pass


class MeshProcessor(BaseModularEngine):
    """Topology cleanup, manifold repair, and quadric decimation."""

    @abstractmethod
    def optimize_mesh(
        self,
        input_mesh_path: Path,
        output_mesh_path: Path,
        target_faces: Optional[int] = None,
        filter_noise: bool = True
    ) -> Tuple[int, int, bool]:
        """Clean degenerate faces, filter noise, and decimate preserving colors/UVs."""
        pass


class TextureProcessor(BaseModularEngine):
    """UV unwrapping, multi-view texture projection, and atlas packing."""

    @abstractmethod
    def bake_texture(
        self,
        mesh_path: Path,
        collection: EvidenceCollection,
        poses: List[CameraPose],
        output_dir: Path,
        resolution: int = 2048
    ) -> Path:
        """Project observed photographs onto UV-unwrapped geometry."""
        pass


class MaterialEstimator(BaseModularEngine):
    """PBR material parameter estimation (albedo, normal, roughness, metallic)."""

    @abstractmethod
    def estimate_pbr_maps(
        self,
        mesh_path: Path,
        analysis: ObjectAnalysis,
        output_dir: Path
    ) -> Dict[str, Path]:
        """Generate PBR material map textures."""
        pass


class QualityValidator(BaseModularEngine):
    """Independent multi-metric validation of reconstructed 3D assets."""

    @abstractmethod
    def validate_quality(
        self,
        result: ReconstructionResult,
        collection: EvidenceCollection,
        target_object: ObjectDetection
    ) -> AssetQualityReport:
        """Compute silhouette IoU, precision, recall, and geometric health."""
        pass


class AssetExporter(BaseModularEngine):
    """Packages and serializes 3D assets into standard portable DCC formats."""

    @abstractmethod
    def export_asset(
        self,
        result: ReconstructionResult,
        target_format: OutputFormat,
        output_dir: Path
    ) -> ExportedAsset:
        """Convert and package into requested format (GLB, OBJ, FBX, USDZ, etc.)."""
        pass
