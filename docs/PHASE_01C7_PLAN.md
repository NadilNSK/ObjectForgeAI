# ObjectForge AI — Phase 01C.7 Implementation Plan
## Texture Reconstruction, UV Parameterization, and Material Generation

**Date:** November 2026  
**Engineering Team:** Antigravity AI Engineering Team  
**Status:** IMPLEMENTED & VERIFIED  

---

## 1. Context and Objective

Phase 01C.6 established genuine dense 3D point cloud fusion and polygonal surface mesh extraction.
The objective of Phase 01C.7 is to turn untextured polygonal meshes into realistic, editable, production-grade 3D assets with:
1. Real UV coordinates parameterization and 2D texture atlas layout.
2. Optical multi-view projection from registered photographs onto mesh surfaces with visibility, viewing angle, and distance weighting.
3. Multi-view exposure balancing and morphological gutter padding to prevent dark seam bleeding.
4. Comprehensive provenance tracking distinguishing directly observed photographic pixels from interpolated and AI-estimated surface regions.
5. Export of textured `.glb`, `.obj`/`.mtl`, and native `.blend` files with PBR material maps (Albedo, Tangent-Space Normal, Roughness) and verified Blender 4.2 LTS viewport rendering.

---

## 2. Architecture and Subsystem Decomposition

```
                             +-------------------------------+
                             |    Registered Multi-View      |
                             |   Photographs & Poses (SfM)   |
                             +---------------+---------------+
                                             |
                                             v
+--------------------------+     +-----------+---------------+     +--------------------------+
|  Dense 3D Mesh Geometry  |---->|   UV Parameterization     |---->|  Mesh with UV Atlas      |
|  (.ply / .glb / .obj)    |     |  (Blender Smart UV / Box) |     |  Coordinates in [0, 1]   |
+--------------------------+     +---------------------------+     +------------+-------------+
                                                                                |
                                                                                v
                                                                   +------------+-------------+
                                                                   |  Multi-View Ray & Angle  |
                                                                   |  Visibility Evaluation   |
                                                                   +------------+-------------+
                                                                                |
                                                                                v
                                                                   +------------+-------------+
                                                                   |  Affine Sub-Patch UV     |
                                                                   |  Triangle Rasterization  |
                                                                   +------------+-------------+
                                                                                |
                                                                                v
                                                                   +------------+-------------+
                                                                   | Exposure Balancing &     |
                                                                   | Gutter Inpaint Padding   |
                                                                   +------------+-------------+
                                                                                |
                                                                                v
                                                                   +------------+-------------+
                                                                   |  PBR Material Generation |
                                                                   |  (Albedo, Normal, Rough) |
                                                                   +------------+-------------+
                                                                                |
                                             +----------------------------------+----------------------------------+
                                             |                                  |                                  |
                                             v                                  v                                  v
                                    +-----------------+                +-----------------+                +-----------------+
                                    | Textured .GLB   |                |  OBJ + MTL +    |                | Blender .BLEND  |
                                    | (glTF 2.0 PBR)  |                |  Texture PNGs   |                | + Rendered View |
                                    +-----------------+                +-----------------+                +-----------------+
```

### Subsystems:
1. **UV Unwrapper (`engines.texture.uv_unwrapper.UVUnwrapper`):**
   - Primary: Headless Blender 4.2 LTS Smart UV Project (`bpy.ops.uv.smart_project(angle_limit=66.0, island_margin=0.02)`).
   - Fallback: Pure-Python conformal box / tri-planar projection mapping into 6 non-overlapping quadrants in UV space $[0, 1]$.
2. **Texture Projector (`engines.texture.texture_projector.TextureProjector`):**
   - Camera center calculation: $C = -R^T t$.
   - Viewing angle: $\cos(\theta) = -N_{face} \cdot \frac{C - X}{\|C - X\|}$.
   - Cheirality ($z_{cam} > 0.05$) and $2\%$ sensor edge boundary filtering.
   - Continuous quality weighting: $w = \frac{\cos(\theta)}{\max(d, 0.2)^2}$.
   - Affine triangle sub-patch warping with OpenCV convex polygon clipping.
   - Morphological gutter inpainting to prevent mipmap seams.
3. **Material Generator (`engines.texture.material_generator.MaterialGenerator`):**
   - Bakes diffuse albedo texture atlas (`mesh_textured_albedo.png`).
   - Computes tangent-space normal map via Sobel gradients (`mesh_textured_normal.png`).
   - Generates surface roughness map modulated by luminance specular highlights (`mesh_textured_roughness.png`).
   - Exports GLB, OBJ+MTL, and executes headless Blender scene creation and rendering.
4. **Pipeline Coordinator (`engines.texture.textured_reconstructor.TexturedReconstructor`):**
   - End-to-end orchestration, SfM pose recovery, optional dense reconstruction fallback, progress logging, memory tracking (`psutil`), and summary manifest generation.

---

## 3. Data Contracts and Schemas

Extended `packages/contracts/models.py` with:
- `TextureAtlasInfo`: Resolution, channels, format, unwrapper used, UV coverage ratio.
- `TexturedReconstructionResult`: Asset paths (`mesh_glb_path`, `mesh_obj_path`, `blend_path`, `albedo_texture_path`, `normal_map_path`, `roughness_map_path`), texture atlas info, geometry metrics, camera poses, provenance breakdown, and diagnostics.
- Exported 49 total versioned JSON schemas in `artifacts/contracts_schemas/`.

---

## 4. Verification and Benchmark Plan

- **TC01:** Real Physical Dice (8 photos, Smart UV unwrapping, 1024x1024 atlas).
- **TC02:** Tactical Flashlight (16 views + foreground masks, Smart UV unwrapping).
- **TC03:** Modern Chair (16 views, SfM fallback, Smart UV unwrapping).
- **TC04:** Real Physical Dice (Conformal Box fallback unwrapping).
- **TC05:** Unsuitable single-view capture (rejection test).
- **TC06:** Unsuitable disjoint-views capture (rejection test).
- **Target Metrics:** 100% test pass rate (133/133 tests), genuine CPU-compatible execution, zero memory leaks, and verified Blender 4.2 LTS asset ingestion.
