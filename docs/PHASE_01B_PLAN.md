# ObjectForge AI — Phase 01B Detailed Execution Plan
## Reconstruction Quality Remediation, GPU Validation and Blender Compatibility

**Project:** ObjectForge AI — Intelligent Multimodal 3D Object Reconstruction and Asset Generation Platform  
**Document Type:** Phase 01B Operational Master Plan  
**Target Date:** 2026-11-26  
**Status:** IN EXECUTION  

---

## 1. Context & Objectives

Phase 01 proved the baseline mechanics of ObjectForge AI (CLI, abstract adapter architecture, Trimesh validation, process monitoring). However, empirical analysis revealed critical quality, hardware, and integration anomalies:
1. **Abnormal Geometry:** Generated meshes varied wildly between 30/84 faces (at resolution 128) and 17.55 million faces (at resolution 256).
2. **Missing Pretrained Weights:** The adapter was instantiating base model architecture without loading official pretrained weights (`model.ckpt`), causing near-zero random density outputs and forcing an uncalibrated adaptive threshold `(min+max)/2`.
3. **Execution Backend:** PyTorch was executing exclusively on CPU because Python 3.14 lacks official PyTorch CUDA binary wheels.
4. **Blender Status:** Blender is absent from the host environment, preventing headless validation and rendering.

Phase 01B systematically remediates each of these deficiencies before Phase 02 sign-off.

---

## 2. Phase 01B Work Breakdown Structure (WBS)

```
Phase 01B Execution Structure
├── Task 01: Audit Existing Implementation & Upstream Comparison
│   └── docs/PHASE_01B_RECONSTRUCTION_AUDIT.md
├── Task 02: Investigate Abnormal Geometry & Density Field Root Cause
│   └── Controlled grid resolution (64, 128, 192, 256) & threshold experiments
├── Task 03: Establish Official Upstream TripoSR Reference Baseline
│   └── artifacts/phase01b/reference/
├── Task 04: Environment & Python Version Correction
│   └── Evaluate Python 3.12 environment for PyTorch CUDA & dependencies
├── Task 05: PyTorch CUDA Validation & Tensor Benchmarks
│   └── docs/PHASE_01B_GPU_REPORT.md
├── Task 06: GPU-Accelerated Reconstruction Benchmarking (4 GB VRAM)
│   └── Low-VRAM chunking, mixed precision, and VRAM monitoring
├── Task 07: Blender Installation, Integration & Multi-Angle Renders
│   └── docs/PHASE_01B_BLENDER_REPORT.md
├── Task 08: Visual Reconstruction Evaluation & Multi-View Rendering
│   └── docs/PHASE_01B_QUALITY_REPORT.md & artifacts/phase01b/quality_reports/
├── Task 09: Post-Reconstruction Mesh Optimization Pipeline
│   └── Decimation, component filtering, normal correction, budget profiles
├── Task 10: Custom Flashlight Dataset Evaluation
│   └── Inspect datasets/custom/flashlight/ & process if photos provided
├── Task 11: Correct Engine Capabilities & Explicit Metadata Reporting
│   └── Update engines/base.py & engines/triposr_adapter.py
├── Task 12: Automated Regression & Quality Test Suite
│   └── Expand pytest suite beyond 15 baseline tests
└── Task 13: Project Documentation & Acceptance Evaluation
    └── docs/PHASE_01B_BENCHMARK_REPORT.md, docs/PHASE_01B_TEST_REPORT.md,
        docs/PHASE_01B_ACCEPTANCE_REPORT.md, DECISIONS.md, PROGRESS_TRACKER.md
```

---

## 3. Strict Acceptance Criteria (AC01–AC18)

- **AC01:** Code audit completed and documented.
- **AC02:** Abnormal polygon counts investigated and root cause identified.
- **AC03:** Corrected pipeline validated against upstream TripoSR behavior.
- **AC04:** At least 3 object categories successfully reconstructed.
- **AC05:** Actual mesh renders generated and visually inspected.
- **AC06:** Raw and optimized assets preserved.
- **AC07:** Mesh optimization preserves meaningful object geometry.
- **AC08:** PyTorch CUDA execution verified or exact blocker documented.
- **AC09:** Actual GPU reconstruction verified or exact blocker documented.
- **AC10:** Blender imports generated GLB files successfully.
- **AC11:** Native BLEND files generated and reopened successfully.
- **AC12:** Vertex colors correctly displayed in Blender/render.
- **AC13:** Custom flashlight reconstruction completed if photographs supplied.
- **AC14:** Structural validation and visual quality evaluation separately reported.
- **AC15:** Automated regression tests executed.
- **AC16:** Actual performance measurements recorded.
- **AC17:** Unsupported capabilities accurately documented.
- **AC18:** Reproducible execution instructions provided.
