# ObjectForge AI — Phase 01C.2 Engineering Handover Specification
## Transition Document: From Architecture Foundation to Intelligent Object Recognition

**Document Version:** 1.0.0  
**Source Phase:** Phase 01C.1 (Web Application Architecture & Intelligent Reconstruction Foundation)  
**Target Phase:** Phase 01C.2 (Intelligent Object Recognition & Open-Vocabulary Detection)  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Core Architecture Team  

---

## 1. Handover Objective & Pre-Flight State

Phase 01C.1 has established the architectural foundation, versioned data contracts, technology evaluations, and baseline verification for ObjectForge AI.

The codebase is handed over to **Phase 01C.2** in a stable, verified, and regression-free state:
- **Baseline Test Suite:** 40 / 40 tests passing (100% pass rate in 6.04s).
- **Core Neural Engine:** TripoSR v1.0.0 verified with official 1.67 GB checkpoint (`models/triposr/model.ckpt`).
- **Data Contracts:** All 18 domain models implemented in `packages/contracts/models.py` with JSON Schemas exported in `artifacts/contracts_schemas/`.
- **Abstract Interfaces:** All 16 modular engine base classes defined in `packages/contracts/interfaces.py`.
- **Portable Toolchains:** Standalone Blender 4.2.0 (LTS) operational in `tools/blender/`.
- **Target Hardware Measured:** Intel Core 10C/16T, 32 GB RAM, NVIDIA RTX 3050 Laptop GPU (4 GB VRAM), Windows 11.

---

## 2. Phase 01C.2 Implementation Scope & Deliverables

Phase 01C.2 is dedicated to implementing the **Intelligent Object Recognition Engine**:

### 2.1 Core Tasks for Phase 01C.2
1. **Implement `engines/recognition/detector.py`:**
   - Concrete implementation of `packages.contracts.interfaces.ObjectDetector`.
   - Integrate lightweight YOLOv11-seg or MobileNet-SSD for fast-path 2D detection.
   - Support open-vocabulary text-prompted detection (Grounding DINO or Florence-2 integration).
2. **Implement `engines/recognition/understanding.py`:**
   - Concrete implementation of `packages.contracts.interfaces.ObjectUnderstandingEngine`.
   - Extract dominant sRGB/Lab colors, Radon transform contour symmetry, and heuristic component decomposition.
   - Return fully populated `packages.contracts.models.ObjectAnalysis` instances.
3. **Interactive 2D Bounding Box Visualizer CLI:**
   - Author `scripts/detect_objects.py` to run detection on input photographs (e.g. `datasets/custom/flashlight/images (4).jpg` and `datasets/sample_inputs/`), drawing candidate bounding boxes, labels, and confidence tags.
4. **Automated Unit & Integration Tests:**
   - Add `tests/unit/test_recognition.py` verifying detection output schemas, non-empty bounding boxes, open-vocabulary prompt matching, and candidate sorting.

---

## 3. Boundary Rules & Constraints for Phase 01C.2

1. **Hardware Safety:** Local recognition inference must run within $\le 2 \text{ GB}$ VRAM to leave headroom for downstream NeRF / Marching Cubes processing.
2. **CPU Fallback:** The detector must operate seamlessly on CPU if GPU allocation fails.
3. **Never Fabricate Detections:** Confidence scores and bounding boxes must come directly from model tensors.
4. **Preserve Contracts:** Do not alter the signatures in `packages/contracts/interfaces.py` or field types in `packages/contracts/models.py` without formal ADR updates.
