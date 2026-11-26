# ObjectForge AI — Phase 01G Engineering Handover Specification
## Reconstruction Accuracy Benchmarking Against Ground-Truth CAD and LiDAR Geometry

**Handover Version:** 1.0.0  
**From:** Phase 01F (Advanced Geometry Processing and PBR Material Estimation)  
**To:** Phase 01G (Reconstruction Accuracy Benchmarking)  
**Baseline Test Suite Status:** **169 / 169 Passing Tests (100% Pass Rate)**  
**Versioned Data Contracts:** 59 Pydantic v2 schemas  

---

## 1. Executive Summary & Context

Phase 01F delivered a complete geometry repair, multi-LOD decimation, and PBR material synthesis engine:
- Topological defect auditing and controlled manifold repair (`TopologyRepairer`).
- Curvature-aware multi-LOD hierarchy generation (`LODGenerator`).
- Complete PBR material map estimation (`PBREstimator`).
- Incompatible generative prior rejection and excessive AI completion gating.
- Full asset optimization coordinator and CLI (`scripts/optimize_asset.py`).
- 169 automated unit and integration tests passing 100%.

Phase 01G is the final algorithmic benchmarking phase of the computer vision and geometry foundation before transitioning to Phase 02 (full-stack web application development). Its primary mission is to establish **statistically rigorous, ground-truth-anchored accuracy benchmarks** comparing ObjectForge AI reconstructions against exact ground-truth CAD models, high-precision LiDAR scans, and industrial 3D reference benchmarks.

---

## 2. Completed Phase 01F Assets & Reusable Subsystems

Phase 01G inherits these verified modules and tools:
- `engines/geometry/topology_repairer.py`: Manifold auditing and defect quantification.
- `engines/geometry/lod_generator.py`: Multi-LOD decimation and Chamfer error tracking.
- `engines/geometry/pbr_estimator.py`: PBR material baking and seam feathering.
- `engines/geometry/asset_optimizer.py`: End-to-end asset optimization pipeline.
- `engines/hybrid/spatial_aligner.py`: 7-DoF Sim(3) metric registration engine.
- `scripts/optimize_asset.py`: CLI tool for asset preparation.
- Verified physical benchmark assets in `artifacts/phase01f/benchmarks/`.

---

## 3. Scope of Work for Phase 01G

1. **Ground-Truth Benchmark Dataset Ingestion:**
   - Ingest high-precision reference meshes (CAD models, synthetic renderings with exact depth maps, and real LiDAR scans of standard benchmark objects).
   - Ensure clean alignment coordinates and scale factors.
2. **Metric Evaluation Framework:**
   - **Geometric Accuracy:** Symmetric Chamfer Distance, Hausdorff Distance ($95^{\text{th}}$ percentile), Surface F-Score at threshold $\tau \in \{1\text{mm}, 2\text{mm}, 5\text{mm}\}$.
   - **Photometric & Texture Fidelity:** Peak Signal-to-Noise Ratio (PSNR), Structural Similarity Index (SSIM), Learned Perceptual Image Patch Similarity (LPIPS).
   - **Completeness vs Precision:** Recall (percentage of ground truth covered within distance $\tau$) and Precision (percentage of reconstruction within distance $\tau$ of ground truth).
3. **Comparative Pipeline Evaluation:**
   - Benchmark across all reconstruction modalities:
     - Pure single-image neural prior (TripoSR).
     - Pure multi-view photogrammetry (SfM + MVS).
     - Video-to-3D pipeline (Keyframes + SfM + MVS).
     - Hybrid AI reconstruction (Photogrammetry + Neural Generative Prior Fusion).
     - Post-optimized assets with manifold repair and LOD decimation.
4. **Data Contracts & Reporting:**
   - Extend `packages/contracts/models.py` with `AccuracyBenchmarkMetrics` and `BenchmarkComparisonReport`.
   - Compile master accuracy report and CSV/JSON benchmark tables.
5. **Regression Prevention:**
   - Maintain 100% pass rate across the 169 baseline tests with zero regressions.

---

## 4. Invariants & Rules

1. **Absolute Ground Truth:** Never fabricate benchmark scores, Chamfer distances, or PSNR metrics. All evaluations must be the genuine output of mathematical comparison against reference meshes.
2. **Device Honesty:** Accurately report compute devices (CPU vs CUDA), execution timings, and memory consumption.
3. **Physical Provenance:** Distinguish measured surface accuracy from AI-estimated surface accuracy.
