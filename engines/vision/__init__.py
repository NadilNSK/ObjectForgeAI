"""
engines/vision/__init__.py

Intelligent Object Recognition and Semantic Understanding Subsystem for ObjectForge AI.
Provides open-vocabulary detection, target selection, visible component analysis,
image-level characteristic extraction, and tailored capture guidance.
"""

from engines.vision.base import (
    VisionEngineCapabilities,
    VisionModelInfo,
    BaseVisionDetector,
    BaseOpenVocabularyDetector,
    BaseComponentAnalyzer,
    BaseCharacteristicAnalyzer,
    BaseCaptureGuidanceGenerator,
    BaseTargetSelector,
)
from engines.vision.model_manager import VisionModelManager
from engines.vision.detector import UnifiedObjectDetector
from engines.vision.open_vocabulary_detector import OpenVocabularyDetector
from engines.vision.target_selector import TargetSelector
from engines.vision.characteristic_analyzer import CharacteristicAnalyzer
from engines.vision.component_analyzer import ComponentAnalyzer
from engines.vision.understanding import SemanticUnderstandingEngine
from engines.vision.guidance import CaptureGuidanceGenerator
from engines.vision.factory import VisionEngineFactory

__all__ = [
    "VisionEngineCapabilities",
    "VisionModelInfo",
    "BaseVisionDetector",
    "BaseOpenVocabularyDetector",
    "BaseComponentAnalyzer",
    "BaseCharacteristicAnalyzer",
    "BaseCaptureGuidanceGenerator",
    "BaseTargetSelector",
    "VisionModelManager",
    "UnifiedObjectDetector",
    "OpenVocabularyDetector",
    "TargetSelector",
    "CharacteristicAnalyzer",
    "ComponentAnalyzer",
    "SemanticUnderstandingEngine",
    "CaptureGuidanceGenerator",
    "VisionEngineFactory",
]
