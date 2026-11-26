# ObjectForge AI — Phase 01F Engineering Handover Specification
## Advanced Geometry Processing, Watertight Manifold Repair, and PBR Material Estimation

**Handover Version:** 1.0.0  
**From:** Phase 01E (Hybrid AI Reconstruction Engine)  
**To:** Phase 01F (Advanced Geometry & Materials)  
**Baseline Test Suite Status:** **158 / 158 Passing Tests (100% Pass Rate)**  
**Versioned Data Contracts:** 55 Pydantic v2 schemas  

---

## 1. Executive Summary & Context

Phase 01E successfully delivered the **Hybrid AI Reconstruction Engine**, fusing verified metric photogrammetry with deep neural generative shape priors (TripoSR) via 7-DoF $\mathrm{Sim}(3)$ registration, selective unobserved region completion, zero-distortion physical preservation, explicit surface-level provenance tracking (Observed, Interpolated, AI Estimated), and headless Blender 4.2 LTS validation.

Phase 01F will build directly upon the hybrid and photogrammetric meshes to produce **production-grade, game-ready digital assets** with:
1. **Watertight Manifold Repair:** Closing non-manifold edges, self-intersections, zero-area degenerate triangles, and unreferenced vertices.
2. **Topology Optimization & Remeshing:** Quadric Error Metric (QEM) decimation to target polygon budgets (e.g. 10k, 25k, 50k, 100k faces) and quad-dominant remeshing for clean deformation.
3. **Advanced PBR Material Estimation:** Generating full Physically Based Rendering material sets (albedo/diffuse, tangent-space normal maps, roughness maps, metallic maps, and ambient occlusion).
4. **Seamless Texture Inpainting:** Harmonizing photogrammetric albedo maps with neural prior vertex colors across hybrid boundaries.

---

## 2. Completed Phase 01E Assets & Entry Points

Phase 01F inherits these verified subsystems, checkpoints, and benchmark artifacts:

### Core Engine Interfaces & Implementations:
- `engines/hybrid/spatial_aligner.py` (`SpatialAligner`): Sim(3) PIT + point-to-point ICP registration.
- `engines/hybrid/geometry_completer.py` (`GeometryCompleter`): Boundary snapping, zero-distortion preservation, and provenance tracking.
- `engines/hybrid/hybrid_reconstructor.py` (`HybridReconstructor`): End-to-end hybrid pipeline coordinator.
- `engines/texture/material_generator.py` (`MaterialGenerator`): Baseline PBR texture map baking.
- `engines/mesh_optimizer.py` (`MeshOptimizer`): Baseline topology cleaning and fast simplification.
- `scripts/reconstruct_hybrid.py`: CLI executable for hybrid reconstruction.

### Verified Benchmark Artifacts:
- `artifacts/phase01e/benchmarks/TC01_real_dice_hybrid/hybrid_mesh/mesh_hybrid.glb` (21,209 faces, Blender validated).
- `artifacts/phase01e/benchmarks/TC02_flashlight_hybrid/hybrid_mesh/mesh_hybrid.glb` (16,496 faces, Blender validated).
- `artifacts/phase01e/benchmarks/TC03_chair_hybrid/hybrid_mesh/mesh_hybrid.glb` (20,900 faces, Blender validated).
- `artifacts/phase01e/benchmarks/TC04_mixed_dice_hybrid/hybrid_mesh/mesh_hybrid.glb` (21,491 faces, Blender validated).
- `artifacts/phase01e/benchmarks/summary.json` & `benchmarks/phase01e_hybrid_benchmark.json`.

---

## 3. Scope of Work for Phase 01F

1. **Topology Cleaning & Manifold Repair:**
   - Audit meshes for non-manifold vertices, non-manifold edges, and boundary loops using Trimesh and Blender.
   - Implement manifold healing to ensure assets pass 3D printing and physics simulation requirements.
2. **Adaptive Polygon Budgeting:**
   - Implement multi-LOD (Level of Detail) export (LOD0: Original/High, LOD1: 50%, LOD2: 25%, LOD3: 10%).
   - Preserve sharp features, creases, and boundaries during simplification using curvature-weighted Quadric Error Metrics.
3. **Comprehensive PBR Texture Map Estimation:**
   - Estimate metallic values based on visual evidence analysis and object semantic classification.
   - Refine roughness maps using specular reflection analysis from multi-view photographs.
   - Bake high-to-low normal maps transferring high-resolution photogrammetric details onto simplified game-ready meshes.
4. **Data Contracts & Schemas:**
   - Define `PBRMaterialSet`, `MeshTopologyReport`, `LODAssetSet`, and `AdvancedGeometryResult` in `packages/contracts/models.py`.
   - Export schemas to `artifacts/contracts_schemas/`.
5. **Testing & Validation:**
   - Create unit tests for manifold repair, LOD decimation, and PBR baking.
   - Create integration tests verifying exported multi-LOD assets in Blender 4.2 LTS.
   - Maintain 100% pass rate across all 158 baseline tests with zero regressions.

---

## 4. Architectural Invariants to Maintain

1. **Physical Fidelity Over Superficial Smoothing:** Never smooth out verified photogrammetric surface relief in the name of remeshing.
2. **Preserve Surface Provenance:** Ensure remeshed and LOD assets preserve vertex/face evidentiary metadata.
3. **100% CPU Compatibility:** Ensure all geometry repair and PBR baking tools run reliably on CPU, verifying GPU/CUDA only where hardware actually supports it.
4. **Mandatory User Consent:** Maintain strict consent checks when geometric approximations or generative inpainting are performed.
