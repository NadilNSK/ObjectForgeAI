"""
engines/vision/open_vocabulary_detector.py

Open-Vocabulary Zero-Shot Object Recognition Service.
Allows detecting custom, rare, or domain-specific objects via natural language queries.
"""

import logging
from pathlib import Path
from typing import List, Optional

from engines.vision.adapters.yolo_world_adapter import YoloWorldAdapter
from engines.vision.model_manager import VisionModelManager
from packages.contracts.models import ObjectDetection

logger = logging.getLogger("ObjectForge.OpenVocabularyDetector")


class OpenVocabularyDetector:
    """
    Dedicated open-vocabulary detection service.
    """

    DEFAULT_PROMPTS = [
        "flashlight",
        "chair",
        "table",
        "teapot",
        "shoe",
        "robot",
        "mechanical component",
        "tool",
        "bottle",
        "cup",
        "handheld object",
    ]

    def __init__(
        self,
        model_manager: Optional[VisionModelManager] = None,
        device: str = "cpu",
        logger_instance: Optional[logging.Logger] = None,
    ):
        self.logger = logger_instance or logger
        self.model_manager = model_manager or VisionModelManager(default_device=device)
        self.device = device
        self.adapter = YoloWorldAdapter(self.model_manager, model_key="yolov8s-worldv2", device=device)

    def detect_queries(
        self,
        image_path: Path,
        text_queries: Optional[List[str]] = None,
        confidence_threshold: float = 0.12,
    ) -> List[ObjectDetection]:
        """
        Executes open-vocabulary detection for user-specified prompts.
        Falls back to default domain prompts if none provided.
        """
        queries = text_queries or self.DEFAULT_PROMPTS
        return self.adapter.detect_prompted(
            image_path=image_path,
            text_queries=queries,
            confidence_threshold=confidence_threshold,
        )
