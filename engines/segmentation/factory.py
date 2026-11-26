"""
engines/segmentation/factory.py

Factory for instantiating and configuring segmentation engines and adapters.
"""

from pathlib import Path
from typing import Dict, List, Optional, Any

from engines.segmentation.base import BaseSegmenter
from engines.segmentation.model_manager import SegmentationModelManager
from engines.segmentation.adapters.sam_adapter import FastSAMAdapter
from engines.segmentation.adapters.classical_adapter import ClassicalGrabCutAdapter
from engines.segmentation.segmenter import UnifiedSegmenter


class SegmentationEngineFactory:
    """
    Factory creating configured UnifiedSegmenter instances.
    """

    @staticmethod
    def create_segmenter(
        model_name: str = "fastsam-s",
        device: str = "cpu",
        models_dir: Optional[Path] = None,
        use_fallback: bool = True,
    ) -> UnifiedSegmenter:
        """
        Creates a UnifiedSegmenter with FastSAM or ClassicalGrabCut fallback.
        """
        manager = SegmentationModelManager(models_dir=models_dir, default_device=device)

        if model_name.lower().startswith("grabcut") or model_name.lower() == "classical":
            adapter = ClassicalGrabCutAdapter()
            return UnifiedSegmenter(adapter=adapter)

        try:
            adapter = FastSAMAdapter(model_manager=manager, model_name=model_name, device=device)
            is_avail, reason = adapter.is_available()
            if not is_avail and use_fallback:
                adapter = ClassicalGrabCutAdapter()
            return UnifiedSegmenter(adapter=adapter)
        except Exception:
            if use_fallback:
                adapter = ClassicalGrabCutAdapter()
                return UnifiedSegmenter(adapter=adapter)
            raise

    @staticmethod
    def get_supported_models() -> List[str]:
        return ["fastsam-s", "fastsam-x", "grabcut_classic"]
