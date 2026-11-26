# ObjectForge AI — Phase 01C.2 Strategic Execution Plan
## Intelligent Object Recognition and Semantic Understanding Engine

**Phase Version:** 1.0.0  
**Phase Target:** Phase 01C.2  
**Date:** 2026-11-26  
**Status:** Executed & Certified  
**Author:** ObjectForge AI Core Engineering Team  

---

### 1. Executive Mission & Scope Boundaries

Phase 01C.2 implements a genuine AI-powered object recognition, open-vocabulary grounding, and semantic understanding subsystem that localizes, categorizes, and structurally analyzes physical objects in photographic evidence.

#### In-Scope Deliverables:
- Real pretrained 2D object detection via YOLOv8n (`models/vision/yolov8n.pt`, 6.2 MB).
- Open-vocabulary promptable zero-shot detection via YOLO-World (`models/vision/yolov8s-worldv2.pt`, 24.7 MB).
- Saliency-based contour proposal fallback (`SaliencyProposalAdapter`) ensuring novel/unfamiliar objects are never rejected.
- Multi-object disambiguation and manual target selection (`TargetSelector`) supporting detection ID selection, manual bounding boxes, and reversible suggestions.
- Image-level photometric and geometric characteristic extraction (`CharacteristicAnalyzer`) for dominant colors, brightness, edge density, and highlight clipping.
- Visible component recognition (`ComponentAnalyzer`) evaluating candidate prompt templates with real model inference (no hardcoded detections).
- Deep semantic object understanding (`SemanticUnderstandingEngine`) generating `ObjectAnalysis` with explicit provenance tags (`directly_observed`, `model_estimated`, `heuristic_estimate`, `user_provided`, `unknown`).
- Personalized, object-specific capture checklists (`CaptureGuidanceGenerator`).
- Working CLI (`scripts/analyze_object.py`) generating overlays and versioned JSON artifacts.
- 10-case benchmark suite (`scripts/run_benchmarks_phase01c2.py`).
- Comprehensive automated test expansion (54 total passing tests).

#### Out-of-Scope (Deferred to Later Phases):
- Full-pixel alpha matting and polygon mask vectorization (Deferred to **Phase 01C.3**).
- Quantitative evidence sharpness and overlap audit (Deferred to **Phase 01C.4**).
- Structure from Motion / Multi-view camera pose estimation (Deferred to **Phase 01C.5**).
- Dense MVS point clouds and Poisson surface meshing (Deferred to **Phase 01C.6**).
- Video temporal tracking (Deferred to **Phase 01D**).
- Database and frontend web application (Deferred to **Phase 02 onward**).

---

### 2. Architectural Blueprint

The vision subsystem is decoupled into a modular service hierarchy inside `engines/vision/`:

```
engines/vision/
├── __init__.py                     # Package export of core interfaces and classes
├── base.py                         # VisionModelInfo, VisionEngineCapabilities, ABCs
├── model_manager.py                # VisionModelManager: lazy loading, checkpoint tracking, device safety
├── adapters/
│   ├── __init__.py
│   ├── yolo_adapter.py             # YoloDetectorAdapter (YOLOv8n fast COCO detector)
│   ├── yolo_world_adapter.py       # YoloWorldAdapter (YOLO-World open-vocabulary zero-shot detector)
│   └── saliency_adapter.py         # SaliencyProposalAdapter (Otsu & Canny edge proposals)
├── detector.py                     # UnifiedObjectDetector (implements ObjectDetector ABC)
├── open_vocabulary_detector.py     # OpenVocabularyDetector service
├── target_selector.py              # TargetSelector (multi-object resolution, manual bbox, suggestions)
├── characteristic_analyzer.py      # CharacteristicAnalyzer (K-means color, brightness, edge density)
├── component_analyzer.py           # ComponentAnalyzer (open-vocabulary sub-component verification)
├── guidance.py                     # CaptureGuidanceGenerator (personalized photogrammetry checklists)
├── understanding.py                # SemanticUnderstandingEngine (implements ObjectUnderstandingEngine ABC)
└── factory.py                      # VisionEngineFactory (dependency injection)
```

---

### 3. Execution Verification Plan

1. **Baseline Preservation:** Verify that all 40 baseline tests from Phase 01 / Phase 01B / Phase 01C.1 remain passing.
2. **Environment Certification:** Confirm Python 3.14 runtime with PyTorch 2.12.0+cpu, OpenCV 4.13.0, Pillow 12.2.0, NumPy 2.4.2, and Ultralytics 8.4.67.
3. **Model Weight Loading:** Ensure `yolov8n.pt` and `yolov8s-worldv2.pt` are verified in `models/vision/`.
4. **Test Dataset Staging:** Stage 10 distinct test cases in `datasets/test_suite_phase01c2/` with `manifest.json`.
5. **Real-World Benchmarking:** Run `scripts/run_benchmarks_phase01c2.py` measuring execution latency, RAM usage, and bounding box IoU.
6. **Automated Unit & Integration Testing:** Verify 100% pass rate across unit contracts, saliency fallbacks, target selection, and real neural inference.
