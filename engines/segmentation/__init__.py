"""
engines/segmentation/__init__.py

Public exports for the ObjectForge AI segmentation subsystem.
"""

from engines.segmentation.base import (
    BaseSegmenter,
    SegmentationModelInfo,
    SegmentationCapabilities,
)
from engines.segmentation.model_manager import SegmentationModelManager
from engines.segmentation.prompt_manager import PromptManager
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.mask_validator import MaskValidator
from engines.segmentation.mask_editor import MaskEditor
from engines.segmentation.component_preserver import ComponentPreserver
from engines.segmentation.alpha_matting import AlphaMattingEngine
from engines.segmentation.foreground_extractor import ForegroundExtractor
from engines.segmentation.adapters.sam_adapter import FastSAMAdapter
from engines.segmentation.adapters.classical_adapter import ClassicalGrabCutAdapter
from engines.segmentation.segmenter import UnifiedSegmenter
from engines.segmentation.factory import SegmentationEngineFactory

__all__ = [
    "BaseSegmenter",
    "SegmentationModelInfo",
    "SegmentationCapabilities",
    "SegmentationModelManager",
    "PromptManager",
    "MaskProcessor",
    "MaskValidator",
    "MaskEditor",
    "ComponentPreserver",
    "AlphaMattingEngine",
    "ForegroundExtractor",
    "FastSAMAdapter",
    "ClassicalGrabCutAdapter",
    "UnifiedSegmenter",
    "SegmentationEngineFactory",
]
