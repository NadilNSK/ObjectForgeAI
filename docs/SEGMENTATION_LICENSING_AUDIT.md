# ObjectForge AI — Segmentation Subsystem Licensing & Legal Audit

### 1. Executive Summary
A comprehensive intellectual property and licensing audit was conducted across all vision, segmentation, and reconstruction components in ObjectForge AI. The platform strictly distinguishes between **academic research use**, **open-source distribution**, and **commercial deployment**.

---

### 2. Component Licensing Matrix

| Subsystem Component | Code License | Weights License | Commercial Readiness | Container Isolation Caveat |
| :--- | :---: | :---: | :---: | :--- |
| **Meta SAM 2.1 (Hiera Tiny)** | Apache-2.0 | Apache-2.0 | **Production Ready** | Permissive open-source; fully compatible with commercial SaaS. |
| **Ultralytics Wrapper** | AGPL-3.0 | N/A | **Commercial License Required** | AGPL-3.0 copyleft triggers network copyleft obligations for SaaS. |
| **FastSAM Weights** | Apache-2.0 | Apache-2.0 | **Production Ready** | Permissive weights; code requires decoupling from AGPL wrapper for proprietary distribution. |
| **YOLOv8 / YOLO-World (Ultralytics)** | AGPL-3.0 | AGPL-3.0 | **Commercial License Required** | Requires commercial license from Ultralytics or ONNX/TensorRT runtime isolation. |
| **Classical GrabCut** | BSD-3-Clause | N/A | **Production Ready** | Permissive OpenCV implementation. |
| **TripoSR** | MIT | MIT | **Production Ready** | Fully permissive. |

---

### 3. Addressing Container Isolation & AGPL-3.0 Realities
> [!CAUTION]
> **Container Isolation Fallacy**: Simply wrapping AGPL-3.0 software inside a Docker container, microservice, or REST API boundary does **NOT** insulate an organization from AGPL-3.0 network copyleft obligations if the combined software forms a single unified service delivered over a network.

#### Production Commercialization Roadmap:
1. **Option A (Ultralytics Commercial Enterprise License)**: Purchase an enterprise commercial license from Ultralytics for YOLOv8 and FastSAM.
2. **Option B (Permissive Native Engine Decoupling - Recommended for Phase 02)**:
   - Run Meta's native Apache-2.0 `segment-anything-2` Python package directly or via ONNX Runtime / TensorRT.
   - Run YOLO-World via ONNX Runtime or Apache-2.0 open-vocabulary detectors (e.g. Grounding DINO / OWL-ViT).
   - This eliminates all AGPL-3.0 code dependencies across the entire inference pipeline.

---

### 4. Implementation Status Classification
- **SAM 2.1 Hiera Tiny**: *Benchmark Validated* on CPU (IoU: 0.855 on flashlight; 0.734 mean across FG dataset).
- **FastSAM-s**: *Benchmark Validated* on CPU (Fast preview profile).
- **GrabCut**: *Production Validated* (Classical fallback).
- **GPU Tensor Acceleration**: *Blocked* pending CUDA wheel deployment in `.venv_gpu`.
