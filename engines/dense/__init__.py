"""
engines/dense/__init__.py

Dense 3D Reconstruction and Surface Meshing Engine for ObjectForge AI (Phase 01C.6).
Provides multi-view stereo (MVS) depth estimation, depth fusion, screened Poisson
surface reconstruction, Delaunay fallback meshing, conservative mesh cleanup, and
multi-format export (PLY, OBJ, GLB).
"""

from engines.dense.stereo_fusion import DenseStereoFusion
from engines.dense.meshing import SurfaceReconstructor
from engines.dense.dense_reconstructor import DenseReconstructor

__all__ = [
    "DenseStereoFusion",
    "SurfaceReconstructor",
    "DenseReconstructor",
]
