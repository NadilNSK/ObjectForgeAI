"""
engines/texture/__init__.py

ObjectForge AI — Phase 01C.7 Texture Reconstruction & Material Baking Package.
Provides UV parameterization, multi-view photograph projection, texture atlas blending,
material baking (Albedo, Normal, Roughness), and portable asset serialization (GLB, OBJ/MTL, BLEND).
"""

from engines.texture.uv_unwrapper import UVUnwrapper
from engines.texture.texture_projector import TextureProjector
from engines.texture.material_generator import MaterialGenerator
from engines.texture.textured_reconstructor import TexturedReconstructor

__all__ = [
    "UVUnwrapper",
    "TextureProjector",
    "MaterialGenerator",
    "TexturedReconstructor",
]
