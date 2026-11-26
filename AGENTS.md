# ObjectForge AI - Agent Working Rules & Guidelines

## 1. Identity & Operational Roles
When contributing to ObjectForge AI, maintain the highest standards of senior software engineering, computer vision research, computer graphics systems architecture, and QA automation.

## 2. Absolute Ground Truth Rules
1. **Never fabricate assets or metrics:** All geometry metrics (vertex count, face count, bounding boxes), benchmark timings, and VRAM usages must come directly from real execution measurements.
2. **Never substitute toy/hardcoded meshes:** Generated `.glb` and `.obj` files must be the genuine output of AI inference or reconstruction pipelines.
3. **Never fabricate object detections or confidence scores:** All bounding boxes, confidence values, and visible components must come directly from model tensors or verified user inputs.
4. **Hardware safety & verification:** Verify system capabilities before allocating large tensors or launching tasks. Handle low-VRAM constraints (4 GB VRAM) gracefully with fallback profiles and memory management.
5. **Reproducibility:** Pin all dependencies. Provide deterministic scripts for environment setup, verification, and inference.
6. **No destructive commands:** Preserve user files and do not wipe directories without confirmation.

## 3. Directory Conventions
- Store CLI tools in `scripts/`.
- Implement reconstruction engines in `engines/` adhering to `BaseReconstructionEngine`.
- Implement vision subsystems in `engines/vision/` adhering to `packages.contracts.interfaces.ObjectDetector` and `ObjectUnderstandingEngine`.
- Save diagnostic files to `artifacts/diagnostics/`.
- Save run outputs to `artifacts/reconstructions/<run-id>/`, `artifacts/phase01b/`, and `artifacts/phase01c2/`.
- Save Blender artifacts to `<run-output-dir>/blender/`.
- Save perspective renders to `<run-output-dir>/renders/`.
- Save quality reports to `<run-output-dir>/quality/`.
- Save benchmark records to `benchmarks/`.
