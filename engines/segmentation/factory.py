"""
engines/segmentation/factory.py

Factory for instantiating and configuring segmentation engines and adapters.
"""

from pathlib import Path
from typing import Dict, List, Optional, Any

from engines.segmentation.base import BaseSegmenter
from engines.segmentation.model_manager import SegmentationModelManager
from engines.segmentation.adapters.sam_adapter import FastSAMAdapter
from engines.segmentation.adapters.sam2_adapter import SAM2Adapter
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
        Creates a UnifiedSegmenter with SAM2.1-t, FastSAM, or ClassicalGrabCut fallback.
        """
        manager = SegmentationModelManager(models_dir=models_dir, default_device=device)
        model_key = model_name.lower().strip()

        if model_key.startswith("grabcut") or model_key == "classical":
            adapter = ClassicalGrabCutAdapter()
            return UnifiedSegmenter(adapter=adapter)

        if "sam2" in model_key or model_key == "sam2.1-t":
            try:
                adapter = SAM2Adapter(model_manager=manager, model_name="sam2.1-t", device=device)
                is_avail, reason = adapter.is_available()
                if not is_avail and use_fallback:
                    adapter = ClassicalGrabCutAdapter()
                return UnifiedSegmenter(adapter=adapter)
            except Exception:
                if use_fallback:
                    adapter = ClassicalGrabCutAdapter()
                    return UnifiedSegmenter(adapter=adapter)
                raise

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
        return ["fastsam-s", "fastsam-x", "sam2.1-t", "grabcut_classic"]
