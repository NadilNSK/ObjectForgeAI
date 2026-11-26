# ObjectForge AI — Phase 01C.3 Engineering Handover Specification
## Transition Document: From Semantic Understanding to High-Precision Segmentation

**Document Version:** 1.0.0  
**Source Phase:** Phase 01C.2 (Intelligent Object Recognition and Semantic Understanding Engine)  
**Target Phase:** Phase 01C.3 (Object Segmentation and Target Selection)  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Core Architecture Team  

---

### 1. Pre-Flight State & Handover Inventory

Phase 01C.2 concludes with a stable, fully tested, and regression-free foundation:
- **Test Suite Status:** **54 / 54 tests passing (100% pass rate in 22.11s)**.
- **Vision Engine Subsystem:** Operational in `engines/vision/` featuring:
  - `UnifiedObjectDetector` (`engines/vision/detector.py`)
  - `OpenVocabularyDetector` (`engines/vision/open_vocabulary_detector.py`)
  - `TargetSelector` (`engines/vision/target_selector.py`)
  - `CharacteristicAnalyzer` (`engines/vision/characteristic_analyzer.py`)
  - `ComponentAnalyzer` (`engines/vision/component_analyzer.py`)
  - `CaptureGuidanceGenerator` (`engines/vision/guidance.py`)
  - `SemanticUnderstandingEngine` (`engines/vision/understanding.py`)
- **Pretrained Checkpoints:** Verified in `models/vision/`:
  - `yolov8n.pt` (6.5 MB, COCO 80-class fast detector)
  - `yolov8s-worldv2.pt` (25.9 MB, zero-shot open-vocabulary promptable detector)
- **Data Contracts:** 22 versioned Pydantic v2 domain models and exported JSON schemas in `artifacts/contracts_schemas/`.
- **Test Dataset:** 10 curated test cases staged in `datasets/test_suite_phase01c2/` with `manifest.json`.

---

### 2. Phase 01C.3 Implementation Scope & Deliverables

Phase 01C.3 is dedicated to implementing the **Object Segmentation and Alpha Matting Subsystem**:

#### 2.1 Core Tasks for Phase 01C.3
1. **Implement `engines/segmentation/`:**
   - Concrete implementation of `packages.contracts.interfaces.SegmentationEngine`.
   - Evaluate and integrate lightweight, high-precision segmentation backbones (e.g. SAM 2 Tiny / MobileSAM / BiRefNet).
   - Consume `ObjectDetection` bounding boxes and point prompts to isolate the target object from complex backgrounds.
2. **Sub-Pixel Alpha Matting & Contour Extraction:**
   - Output crisp 8-bit binary alpha masks (`mask.png`) and smooth polygon contours.
   - Accurately resolve thin, delicate physical structures (e.g. flashlight pocket clips, chair spindles, laces) without erosion or boundary dilation.
3. **Segmentation Evaluation & Quality Scoring:**
   - Compute foreground area ratio and boundary sharpness.
   - Benchmark mask IoU against ground-truth manual cutouts.
4. **Segmentation CLI:**
   - Author `scripts/segment_object.py` taking `--input`, `--detection-id`, `--bbox`, or piping directly from `scripts/analyze_object.py`.
   - Generate segmented RGBA cutout previews (`cutout_rgba.png`) and binary masks (`mask_alpha.png`).
5. **Automated Testing:**
   - Add `tests/unit/test_segmentation.py` and `tests/integration/test_segmentation_pipeline.py`.
   - Ensure zero regressions across the existing 54 passing tests.

---

### 3. Engineering Constraints for Phase 01C.3

1. **Hardware Safety:** Local segmentation inference must remain within $\le 2\text{ GB}$ VRAM (or execute reliably on CPU) to avoid out-of-memory errors on the RTX 3050 Laptop GPU.
2. **Contract Preservation:** Maintain backward compatibility with `SegmentationResult` in `packages/contracts/models.py`.
3. **Boundary Fidelity:** Never clip or erode thin extremities; preserve disconnected valid parts verified by `ComponentAnalyzer`.
