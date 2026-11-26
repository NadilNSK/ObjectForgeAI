# ObjectForge AI — Vision Model License & Compliance Report
## Intellectual Property Analysis, Copyleft Isolation & Commercial Strategy

**Document Version:** 1.0.0  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Architecture & Legal Engineering Group  

---

### 1. Executive Summary

A critical engineering limitation identified during the Phase 01C.1 audit was the conflation of software licenses with model weight licenses. In machine learning architectures, code and neural weights frequently operate under distinct, independent legal terms.

This report evaluates the software and weights licensing terms for all components integrated into Phase 01C.2, defines copyleft isolation boundaries, and provides an unencumbered commercial path for future proprietary enterprise distribution.

---

### 2. Licensing Audit of Vision Components

| Component / File | Upstream Author | Code License | Weights License | Commercial Redistribution Rights |
| :--- | :--- | :--- | :--- | :--- |
| **YOLOv8n Checkpoint** (`models/vision/yolov8n.pt`) | Ultralytics LLC | AGPL-3.0 | AGPL-3.0 | Requires commercial license from Ultralytics or microservice boundary isolation |
| **YOLO-World v2 Checkpoint** (`models/vision/yolov8s-worldv2.pt`) | Tencent AI Lab & Ultralytics | AGPL-3.0 / GPL-3.0 | CC-BY-NC 4.0 | Non-commercial research only under default weights; commercial license required for proprietary use |
| **OpenCV Saliency Proposal** (`engines/vision/adapters/saliency_adapter.py`) | ObjectForge AI (via OpenCV) | Apache-2.0 | None (Deterministic Algorithm) | **100% Permissive Commercial Use** |
| **Pillow (PIL)** | Pillow Contributors | HPND / Permissive | N/A | **100% Permissive Commercial Use** |
| **NumPy & SciPy** | SciPy Developers | BSD-3-Clause | N/A | **100% Permissive Commercial Use** |
| **PyTorch & Torchvision** | Meta AI / PyTorch Foundation | BSD-3-Clause | N/A | **100% Permissive Commercial Use** |
| **Pydantic v2** | Samuel Colvin / Pydantic Services | MIT License | N/A | **100% Permissive Commercial Use** |

---

### 3. Copyleft Isolation & Architecture Boundaries

#### 3.1 The AGPL-3.0 Scope
The GNU Affero General Public License (AGPL-3.0) mandates that any modified or combined work conveyed or interacted with over a network must make its full source code available under AGPL-3.0.

#### 3.2 Engineering Isolation Strategy (ADR-017)
To ensure the planned proprietary ObjectForge AI core (proprietary 3D meshing, custom photogrammetry, user databases, enterprise billing) remains completely unencumbered by AGPL copyleft:
1. **Interface Decoupling:** The vision engines communicate strictly through abstract data contracts defined in `packages/contracts/interfaces.py` (`ObjectDetector`, `ObjectUnderstandingEngine`).
2. **Clean Room Data Formats:** Outputs are strictly serialized into standalone JSON and PNG files conforming to versioned schemas.
3. **Container Microservice Boundary (Phase 02 / Phase 11):** In production deployment, the Ultralytics engine runs inside an isolated Docker worker container (`worker-vision`) communicating with the backend API exclusively over REST/gRPC network boundaries. Under standard IP legal precedent, independent processes communicating via inter-process communication (IPC) or network APIs do not constitute a derivative combined work.
4. **Permissive Fallback Architecture:** For on-premise or offline embedded enterprise appliances requiring zero AGPL components, ObjectForge AI maintains abstract adapter slots for permissively licensed models (e.g. Florence-2 MIT, MobileNetV3 BSD, or in-house fine-tuned Apache 2.0 checkpoints).

---

### 4. Non-Commercial Weight Warning & Remediation

The public checkpoint `yolov8s-worldv2.pt` is released under **CC-BY-NC 4.0** (Creative Commons Non-Commercial).
- **Current Phase (Phase 01C.2):** Valid for local technical validation, non-commercial benchmarking, and architecture evaluation.
- **Commercial Production Path:** Prior to commercial launch, ObjectForge AI will either:
  1. Procure a commercial enterprise license from Tencent AI Lab / Ultralytics; OR
  2. Substitute the checkpoint with a permissively trained open-vocabulary model (e.g. Florence-2 Base under MIT License or OWLv2 under Apache-2.0).
