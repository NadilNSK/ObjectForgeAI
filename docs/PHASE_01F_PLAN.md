# ObjectForge AI — Phase 01F Implementation Plan
## Advanced Geometry Processing, Watertight Manifold Repair, Multi-LOD Generation, and PBR Material Estimation

**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Target Delivery:** Phase 01F  

---

## 1. Executive Summary & Purpose

Reconstructed 3D meshes derived from multi-view photogrammetry or hybrid neural priors frequently contain topological defects that impede direct deployment in professional DCC applications (Blender, Maya, Unreal Engine 5, Unity) and 3D printing pipelines. These defects include non-manifold edges, non-manifold vertices, open boundary loops (holes), zero-area degenerate triangles, self-intersections, and unharmonized texture boundaries. Furthermore, raw dense meshes (often containing 10,000–100,000+ faces) lack game-ready Level of Detail (LOD) hierarchies and full Physically Based Rendering (PBR) material channels (Normal, Roughness, Metallic, Ambient Occlusion).

Phase 01F addresses these challenges by implementing an industrial-grade **Advanced Geometry Processing and PBR Material Estimation** subsystem:
1. **Topology Auditing & Controlled Manifold Repair:** Detects and resolves non-manifold edges and heals small boundary loops without forcing global geometric distortion or closing legitimate physical apertures.
2. **Curvature-Aware Multi-LOD Decimation:** Produces discrete Level of Detail hierarchies (LOD0 through LOD4) using Quadric Error Metric (QEM) decimation with KDTree attribute transfer and Chamfer deviation tracking.
3. **Hybrid Compatibility & Excessive Completion Remediations:** Corrects generative prior compatibility auditing via aspect ratio and surface deviation checks, rejecting incompatible priors (e.g. Chair prior on Flashlight mesh) and preventing/flagging excessive AI hallucination (> 70% synthetic area).
4. **PBR Material Estimation & Seam Harmonization:** Generates complete PBR texture sets (Albedo, Tangent-Space Normal, Roughness, Metallic, AO) and feathers transition seams across hybrid boundaries.
5. **Headless Blender 4.2 LTS Packaging:** Generates verified native `.blend` files with Principled BSDF node setups and renders perspective previews.
6. **Production CLI Tooling:** Delivers `scripts/optimize_asset.py`.

---

## 2. Core Architecture & Subsystem Breakdown

```
+----------------------------------------------------------------------------------------------------+
|                                    AssetOptimizer Pipeline                                         |
+----------------------------------------------------------------------------------------------------+
                                                  │
                 ┌────────────────────────────────┴────────────────────────────────┐
                 ▼                                                                 ▼
      [Source 3D Mesh]                                                   [Semantic Guidance]
   (.glb / .obj / .ply)                                               (Metallic hint, Prompt)
                 │                                                                 │
                 ▼                                                                 │
      [TopologyRepairer]                                                           │
   - Initial Topological Audit                                                     │
   - Degenerate & Coincident Cleanup                                               │
   - Non-Manifold Edge Resolution                                                  │
   - Controlled Boundary Loop Healing                                              │
                 │                                                                 │
                 ├────────────────────────────────┐                                │
                 ▼                                ▼                                │
      [Post-Repair Audit]            [Excessive AI Auditor]                        │
   (Watertight, Euler, Holes)      (Flag if AI Surface > 70%)                      │
                 │                                │                                │
                 └────────────────┬───────────────┘                                │
                                  ▼                                                │
                          [LODGenerator]                                           │
                     QEM Quadric Decimation                                        │
                     LOD0 (100%), LOD1 (75%)                                       │
                     LOD2 (50%), LOD3 (25%)                                        │
                     LOD4 (10% Proxy)                                              │
                     Chamfer Deviation Metric                                      │
                                  │                                                │
                                  └───────────────┬────────────────────────────────┘
                                                  ▼
                                           [PBREstimator]
                                      Albedo & Provenance Map
                                      Tangent-Space Normal Map
                                     Roughness & Metallic Maps
                                      Ambient Occlusion (AO)
                                     UV-Aware Seam Feathering
                                                  │
                                                  ▼
                                       [Blender 4.2 LTS Ingestion]
                                       Principled BSDF Shading
                                     Native .blend Scene Export
                                       Studio Viewport Render
```

---

## 3. Data Contracts & Schema Additions

Phase 01F extends `packages/contracts/models.py` with 4 Pydantic v2 schemas:
- `MeshTopologyReport`: Records watertightness, manifoldness, non-manifold edges/vertices, boundary edges, hole cycles, self-intersections, degenerate faces, and Euler characteristic.
- `LODLevelInfo`: Records LOD index, target reduction ratio, vertex/face counts, asset path, and one-sided Chamfer error.
- `PBRMaterialSet`: Stores paths to Albedo, Normal, Roughness, Metallic, AO, and Provenance maps alongside observed vs estimated coverage percentages.
- `AssetOptimizationResult`: Consolidated result manifest storing initial/repaired topologies, LOD records, PBR assets, and Blender paths.

Exported to `artifacts/contracts_schemas/` yielding **59 versioned JSON schemas**.

---

## 4. Benchmark & Acceptance Plan

Evaluation across 5 standardized benchmark cases:
- **TC01:** Real Physical Dice (sharp edges, cube topology, LOD decimation, PBR maps).
- **TC02:** Tactical Flashlight (cylindrical geometry, metallic knurling, small component retention).
- **TC03:** Modern Chair (thin components, planar surfaces, boundary loop auditing).
- **TC04:** Hybrid Dice (post-hybrid completion hole repair and PBR baking).
- **TC05:** Incompatible Prior Rejection Check (verifies incompatible Chair prior on Flashlight target is rejected).
