# ObjectForge AI — Phase 01E Implementation Plan
## Hybrid AI Reconstruction (Photogrammetry + Neural Generative Prior Fusion)

**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Target Delivery:** Phase 01E  

---

## 1. Executive Summary & Purpose

Real-world physical captures almost always feature geometric occlusions or unobserved surfaces (for example, the bottom of an object resting on a turntable or desk, internal recesses, or shadowed cavities). While pure photogrammetry guarantees absolute metric fidelity on observed surfaces, it leaves holes, gaps, or planar truncations where visual evidence is missing. Conversely, feedforward neural generative priors (such as TripoSR) synthesize complete 3D meshes from single reference images, but lack physical scale, fine photographic fidelity, and metric accuracy.

Phase 01E bridges these two paradigms by implementing **Hybrid AI Reconstruction**:
1. It ingests verified photogrammetric meshes and high-resolution reference photographs.
2. It generates volumetric geometric priors using the local pretrained TripoSR neural backbone.
3. It performs metric spatial alignment via 7-DoF $\mathrm{Sim}(3)$ registration (Principal Inertia Transforms + Iterative Closest Point).
4. It selectively identifies unobserved regions and stitches generative geometry patches to fill missing gaps.
5. It preserves 100% of the verified physical photogrammetric geometry ($\text{Chamfer error} \equiv 0.000000$).
6. It enforces strict surface-level provenance tracking: Observed (Green), Interpolated (Yellow), and AI Estimated (Cyan/Blue).
7. It requires explicit user consent (`--consent-approximate-completion`) and rejects incompatible generative predictions.

---

## 2. Core Architecture & Component Breakdown

```
+----------------------------------------------------------------------------------------------------+
|                                    HybridReconstructor Pipeline                                    |
+----------------------------------------------------------------------------------------------------+
                                                  │
                 ┌────────────────────────────────┴────────────────────────────────┐
                 ▼                                                                 ▼
   [Photogrammetric Geometry]                                            [Reference View / Video]
   (Phase 01C.6 Dense Mesh)                                              (Visual Evidence Photo)
                 │                                                                 │
                 │                                                                 ▼
                 │                                                        [TripoSRAdapter]
                 │                                                    (Neural Backbone Inference)
                 │                                                                 │
                 │                                                                 ▼
                 │                                                    [Neural Generative Prior]
                 │                                                    (Normalized Object Space)
                 │                                                                 │
                 └────────────────────────────────┬────────────────────────────────┘
                                                  ▼
                                         [SpatialAligner]
                                     Scale Normalization & PIT
                                      Rigid SE(3) Refined ICP
                                                  │
                                                  ▼
                                      Compatibility Assessment
                                (Reject if RMSE > max_threshold)
                                                  │
                                                  ▼
                                        [GeometryCompleter]
                                   Selective Unobserved Masking
                                    Submesh Boundary Snapping
                                    100% Observed Preservation
                                 Per-Vertex Provenance Attribution
                                                  │
                                                  ▼
                                         [Asset Serialization]
                                    GLB / OBJ / MTL Export
                                 Blender 4.2 LTS Scene & Render
```

### Component Modules:
1. `engines/hybrid/spatial_aligner.py` (`SpatialAligner`):
   - Computes initial bounding box scale factor $s = \frac{\text{diag}(\mathcal{M}_{\text{target}})}{\text{diag}(\mathcal{M}_{\text{prior}})}$.
   - Aligns centers of mass (centroid shift).
   - Performs rigid point-to-point Iterative Closest Point (ICP) registration backed by `scipy.spatial.cKDTree` (eliminating C-extension runtime dependencies).
   - Evaluates geometric compatibility against RMSE threshold.
2. `engines/hybrid/geometry_completer.py` (`GeometryCompleter`):
   - Queries minimum Euclidean distance from prior vertices to the photogrammetric surface using `cKDTree`.
   - Isolates unobserved surface faces ($d > d_{\text{thresh}}$).
   - Snaps boundary vertices of the completion patch onto the nearest photogrammetric surface points ($d < d_{\text{snap}}$).
   - Assembles composite mesh keeping the original vertices completely untouched.
   - Assigns explicit vertex color channels indicating physical provenance:
     - **Observed:** `[35, 205, 35, 255]` (Green)
     - **Interpolated:** `[235, 215, 35, 255]` (Yellow)
     - **AI Estimated:** `[0, 160, 255, 255]` (Cyan/Blue)
3. `engines/hybrid/hybrid_reconstructor.py` (`HybridReconstructor`):
   - High-level coordinator orchestrating input ingestion, consent checking, prior generation, alignment, completion, serialization, and Blender rendering.
4. `scripts/reconstruct_hybrid.py`:
   - Production CLI application supporting `--input`, `--output`, `--mesh`, `--ref-image`, `--device`, `--consent-approximate-completion`, and `--no-blender`.

---

## 3. Data Contracts & Schema Additions

Phase 01E extends `packages/contracts/models.py` with 3 versioned Pydantic v2 schemas:
- `HybridAlignmentMetrics`: Stores ICP residual RMSE, scale factor, rotation matrix, translation vector, compatibility boolean, and rejection reason.
- `GeometryComparisonMetrics`: Measures before/after vertex count, before/after face count, surface area increase percentage, observed surface Chamfer error, and completed surface area.
- `HybridReconstructionResult`: Comprehensive execution manifest linking assets, metrics, provenance breakdown, Blender paths, and actionable guidance.

Exported to `artifacts/contracts_schemas/` yielding **55 versioned JSON schemas**.

---

## 4. Benchmark & Validation Protocol

The pipeline is benchmarked across 6 distinct evaluation cases:
- **TC01:** Real Physical Dice (completing unobserved bottom face).
- **TC02:** Tactical Flashlight (completing shadowed underside).
- **TC03:** Modern Chair Video (completing occluded structure from video keyframes).
- **TC04:** Mixed Evidence (multi-view video sweep + still photography).
- **TC05:** Incompatible Prior Rejection (flagging dissimilar generative geometry).
- **TC06:** Withheld User Consent Rejection (strict enforcement of persistent protocol).

---

## 5. Acceptance Verification

Acceptance requires:
1. 100% preservation of photogrammetric vertices on observed surfaces ($\text{Chamfer error} = 0.000000$).
2. Completed watertight/closed assets exported as valid GLB, OBJ, and Blender `.blend` files.
3. Explicit provenance color maps rendered via headless Blender 4.2 LTS.
4. Zero regressions across existing test suite + 100% pass rate on new hybrid test suite.
