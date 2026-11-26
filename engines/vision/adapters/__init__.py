"""
engines/vision/adapters/__init__.py

Hardware-agnostic model adapters for 2D object detection, open-vocabulary grounding,
and fallback saliency contour proposals.
"""

from engines.vision.adapters.yolo_adapter import YoloDetectorAdapter
from engines.vision.adapters.yolo_world_adapter import YoloWorldAdapter
from engines.vision.adapters.saliency_adapter import SaliencyProposalAdapter

__all__ = [
    "YoloDetectorAdapter",
    "YoloWorldAdapter",
    "SaliencyProposalAdapter",
]
