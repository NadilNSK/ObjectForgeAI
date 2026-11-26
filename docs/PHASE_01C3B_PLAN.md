# ObjectForge AI — Phase 01C.3B Strategic Plan
## Evidence-Based Segmentation Accuracy Remediation & Adaptive Foreground Extraction

### 1. Executive Summary
Phase 01C.3 established basic promptable segmentation using FastSAM-s, GrabCut fallback, interactive mask editing, and thin-structure safeguarding across 67 automated unit and integration tests. However, quantitative evaluation revealed critical segmentation deficits:
- **Flashlight IoU**: 0.6026 with boundary F1 of 0.5049 (heavy background bleeding).
- **Cluttered Scene IoU**: 0.0240 (complete failure under natural multi-object table settings).
- **Small & Large Scale Fragility**: Severe clipping and edge truncation.
- **Ground-Truth Bias**: The previous reference masks used automated Otsu thresholding and geometric ellipses rather than verified physical silhouettes.

Phase 01C.3B provides evidence-based remediation:
1. **Model Upgrade**: Evaluated and integrated Meta's SAM 2.1 Hiera Tiny (`sam2.1-t`), featuring hierarchical vision transformers with sharp boundary localization and minimal background leakage.
2. **Adaptive Engine Planning**: Implemented `AdaptiveSegmentationPlanner` with distinct execution strategies across `QUICK`, `STANDARD`, and `PROFESSIONAL` capture quality profiles.
3. **High-Resolution Cropping**: Implemented `HighResRefiner` applying context-padded bounding-box sub-image cropping and full-canvas remapping.
4. **Failure Detection & Suitability Reporting**: Implemented `SegmentationEvaluator` producing `SegmentationSuitabilityReport` with explicit outcome status (`SegmentationStatus`) and prescriptive downstream reconstruction actions (`ReconstructionDownstreamAction`).
5. **Audited Ground Truth**: Verified ground-truth annotations across Dev, Validation, and Held-Out Evaluation splits.

---

### 2. Architectural Scope & Boundaries
- **In Scope**:
  - Integration of SAM 2.1 Tiny alongside FastSAM-s and Classical GrabCut.
  - Multi-strategy prompt refinement (hybrid centroid anchors + negative margin points).
  - Conservative thin-component and topological hole preservation.
  - Failure diagnosis (empty masks, fragmentation, boundary uncertainty, leakage).
  - Prescription of downstream actions for Structure-from-Motion (SfM) and Multi-View Stereo (MVS).
  - Full quantitative benchmarking across 13 test cases and 4 engines.
  - Automated test expansion (75 tests passing 100%).
- **Out of Scope (Preserved for Future Phases)**:
  - Multi-view camera pose estimation & feature matching (Phase 01C.4).
  - Video tracking & temporal optical flow mask propagation (Phase 01D).
  - Dense neural surface reconstruction & mesh extraction (Phase 01C.6 / Phase 02).

---

### 3. Execution Phases
1. **Task 01**: Baseline integrity audit & 67-test inventory verification.
2. **Task 02**: Licensing & intellectual property audit (AGPL-3.0 vs Apache-2.0).
3. **Task 03**: Ground-truth annotation audit & independent mask verification.
4. **Task 04**: Test suite expansion into Dev, Val, and Held-Out Eval splits.
5. **Task 05–07**: SAM 2.1 Hiera Tiny adapter implementation and real neural inference.
6. **Task 08–12**: Adaptive segmentation planner, context-padded cropping, multi-prompt guidance, and hole preservation.
7. **Task 13–15**: Segmentation evaluator, failure detection, and reconstruction suitability reporter.
8. **Task 16–18**: Full quantitative benchmarking, flashlight remediation, and visual error map generation.
9. **Task 19–21**: Interactive editor verification, CLI integration, and test suite expansion.
10. **Task 22**: Handover to Phase 01C.4.
