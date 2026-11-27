# ObjectForge AI — Phase 13 Engineering Handover Specification
## Performance Optimization, Caching and Production Readiness

**Date:** 2026-11-27  
**Previous Completed Phase:** Phase 12 — Advanced Intelligent Features  
**Current Baseline Pass Rate:** 100% (319/319 tests passing: 263 backend pytest + 56 Playwright E2E tests)  
**Next Phase:** Phase 13 — Performance Optimization, Caching and Production Readiness  

---

## 1. Executive Summary & Objective

Phase 12 delivered complete, advanced intelligent features:
- Multi-object detection, GrabCut instance separation, and cross-view appearance tracking.
- Component-aware geometry refinement differentiating intentional topological openings from defective tears.
- Sharp mechanical feature edge detection locking vertices along edges with dihedral angles $> 35^\circ$.
- Evidence-based PBR material estimation with confidence scores and explicit uncertainty bounds ($\pm \delta$).
- Challenging physical trait detection (reflective, transparent, non-rigid/moving) with adaptive strategies.
- 3D camera ray visibility raycasting, unobserved surface clustering, and directional recapture guidance.
- $\text{Sim}(3)$ alignment validation and harmonized hybrid surface completion with per-surface evidentiary provenance.

**Phase 13 Objective:**  
Optimize execution throughput, reduce end-to-end reconstruction latency, introduce multi-tier caching (Redis, HTTP client, and disk), optimize memory footprints during high-density mesh operations, and prepare production deployment configurations.

---

## 2. Key Objectives & Scope for Phase 13

1. **Pipeline Execution Optimization:**
   - Vectorize raycasting operations in `SurfaceCoverageAnalyzer` utilizing batch ray-triangle intersection routines.
   - Streamline `MultiObjectDisambiguator` GrabCut execution using downsampled pre-segmentation pyramids to reduce latency from ~7.5s to $< 2.5\text{s}$.
   - Profile and optimize memory allocation in `ComponentAwareRefiner` during high-polygon ($> 100\text{k}$ faces) boundary loop cycle searches.

2. **Multi-Tier Intelligent Caching:**
   - Implement Redis-backed response caching for idempotent queries:
     - Evidence quality analysis (`/evidence/analysis`)
     - Physical trait audits (`/evidence/physical-traits`)
     - Mesh diagnostics and surface coverage reports (`/assets/{id}/coverage`)
   - Add ETag / HTTP cache headers for static 3D models and baked PBR texture assets.

3. **High-Performance LOD Generation:**
   - Optimize Quadric Error Metric (QEM) decimation for LOD levels (LOD0, LOD1, LOD2, LOD3) with strict vertex attribute preservation (UVs, surface normals, and provenance tags).

4. **Production Readiness & Containerization:**
   - Update Dockerfiles (`docker/Dockerfile.api`, `docker/Dockerfile.worker`, `docker/Dockerfile.web`) with production multi-stage builds.
   - Configure health checks, grace periods, signal traps (`SIGTERM`, `SIGINT`), and graceful worker drain procedures.
   - Verify environment compatibility in CPU-only and CUDA GPU containerized environments.

5. **Automated Testing & Regression Prevention:**
   - Maintain 100% pass rate across all 319 existing automated tests (263 backend + 56 Playwright E2E).
   - Author dedicated performance regression benchmarks verifying throughput improvements under high load.

---

## 3. Engineering Protocol & Strict Rules Reminder

- Strictly adhere to `AGENTS.md`:
  - **Rule 1 (End-to-End Delivery):** Deliver working, integrated pipelines.
  - **Rule 2 (Reuse Existing Assets):** Reuse existing contracts, schemas, and database models.
  - **Rule 4 (Preserve Evidence & Provenance):** Never omit or truncate evidentiary provenance attribution during caching or optimization.
  - **Rule 5 (Ground Truth in Metrics):** Never fabricate benchmark timings, memory numbers, or compression ratios.
  - **Rule 6 (Hardware Safety):** Maintain robust CPU compatibility across all engines; never report CPU execution as GPU.
  - **Rule 7 (Regression Prevention):** Never delete, comment out, or weaken passing tests.
