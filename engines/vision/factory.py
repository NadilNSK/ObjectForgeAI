"""
engines/vision/factory.py

Factory for instantiating ObjectForge AI vision engines and analyzers.
"""

import logging
from pathlib import Path
from typing import Optional

from engines.vision.characteristic_analyzer import CharacteristicAnalyzer
from engines.vision.component_analyzer import ComponentAnalyzer
from engines.vision.detector import UnifiedObjectDetector
from engines.vision.guidance import CaptureGuidanceGenerator
from engines.vision.model_manager import VisionModelManager
from engines.vision.open_vocabulary_detector import OpenVocabularyDetector
from engines.vision.target_selector import TargetSelector
from engines.vision.understanding import SemanticUnderstandingEngine

logger = logging.getLogger("ObjectForge.VisionEngineFactory")


class VisionEngineFactory:
    """
    Central factory for instantiating configured vision subsystems.
    """

    @staticmethod
    def create_model_manager(
        models_dir: Optional[Path] = None,
        default_device: str = "cpu",
    ) -> VisionModelManager:
        return VisionModelManager(models_dir=models_dir, default_device=default_device)

    @staticmethod
    def create_detector(
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
    ) -> UnifiedObjectDetector:
        return UnifiedObjectDetector(model_manager=model_manager, device=device)

    @staticmethod
    def create_open_vocabulary_detector(
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
    ) -> OpenVocabularyDetector:
        return OpenVocabularyDetector(model_manager=model_manager, device=device)

    @staticmethod
    def create_target_selector() -> TargetSelector:
        return TargetSelector()

    @staticmethod
    def create_characteristic_analyzer() -> CharacteristicAnalyzer:
        return CharacteristicAnalyzer()

    @staticmethod
    def create_component_analyzer(
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
    ) -> ComponentAnalyzer:
        return ComponentAnalyzer(model_manager=model_manager, device=device)

    @staticmethod
    def create_understanding_engine(
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
    ) -> SemanticUnderstandingEngine:
        return SemanticUnderstandingEngine(model_manager=model_manager, device=device)

    @staticmethod
    def create_guidance_generator() -> CaptureGuidanceGenerator:
        return CaptureGuidanceGenerator()
