# ObjectForge AI — Phase 01C.3B Baseline Audit Report

### 1. Verification of Baseline Inventory
Prior to implementing remediation changes, the existing codebase, staged checkpoints, and automated test inventory were formally audited:
- **Collected Test IDs**: Exactly 67 automated pytest test cases collected.
- **Baseline Test Pass Rate**: 67 passed, 0 failed, 0 skipped (100% pass rate).
- **Preserved Pipeline Integrity**: Fresh TripoSR CPU reconstruction on `chair.png` executed successfully with exit code 0 in 38.84 seconds, generating genuine watertight 3D geometry (10,000 vertices, 20,000 faces, valid GLB and OBJ). Zero Phase 01 / Phase 01B regressions observed.

---

### 2. Environment & Checkpoint Inventory

| Checkpoint Name | Local File Path | File Size | SHA-256 Digest | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **TripoSR Reconstruction** | `models/triposr/model.ckpt` | 1,795,739,261 B | `F34CB821...` | AI 3D Mesh Reconstruction |
| **YOLOv8n Detector** | `models/vision/yolov8n.pt` | 6,534,387 B | `2AE81CA...` | Standard Object Detection |
| **YOLO-World V2** | `models/vision/yolov8s-worldv2.pt` | 27,152,437 B | `9A20F71...` | Open-Vocabulary Detection |
| **FastSAM-s** | `models/segmentation/FastSAM-s.pt` | 23,851,578 B | `C9F78716A81C7AFF0D608CCC73E1B82AB3AAAD86005049F6A92106A0BE6D0844` | Fast Preview Segmentation |
| **SAM 2.1 Hiera Tiny** | `models/segmentation/sam2.1_t.pt` | 78,105,722 B | `3C1E81CA9B037DD39D70A014DDB9A813D6C4C4E12555420DB7EAFF31689BD4E3` | High-Precision Silhouette Segmentation |

---

### 3. Execution Environment Audit
- **System Python**: `C:\Python314\python.exe` (Python 3.14.0)
  - `torch`: 2.12.0+cpu
  - `torchvision`: 0.27.0+cpu
  - `torch.cuda.is_available()`: `False` (CPU execution operational)
  - Both FastSAM and SAM 2.1 Tiny execute neural inference directly on CPU without requiring C++ extensions.
- **Isolated GPU Virtual Environment**: `D:\My Projects\ObjectForgeAI\.venv_gpu` (Python 3.12.10)
  - Missing PyTorch CUDA wheel package.
  - Operational Status: CPU execution is certified and operational under System Python. CUDA GPU acceleration remains pending isolated environment torch package deployment.
