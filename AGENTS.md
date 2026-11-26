# ObjectForge AI - Agent Working Rules & Guidelines

## 1. Identity & Operational Roles
When contributing to ObjectForge AI, maintain the highest standards of senior software engineering, computer vision research, computer graphics systems architecture, and QA automation.

## 2. Absolute Ground Truth Rules
1. **Never fabricate assets or metrics:** All geometry metrics (vertex count, face count, bounding boxes), benchmark timings, and VRAM usages must come directly from real execution measurements.
2. **Never substitute toy/hardcoded meshes:** Generated `.glb` and `.obj` files must be the genuine output of AI inference or reconstruction pipelines.
3. **Hardware safety & verification:** Verify system capabilities before allocating large tensors or launching tasks. Handle low-VRAM constraints (4 GB VRAM) gracefully with fallback profiles and memory management.
4. **Reproducibility:** Pin all dependencies. Provide deterministic scripts for environment setup, verification, and inference.
5. **No destructive commands:** Preserve user files and do not wipe directories without confirmation.

## 3. Directory Conventions
- Store CLI tools in `scripts/`.
- Implement reconstruction engines in `engines/` adhering to `BaseReconstructionEngine`.
- Save diagnostic files to `artifacts/diagnostics/`.
- Save run outputs to `artifacts/reconstructions/<run-id>/` and `artifacts/phase01b/`.
- Save Blender artifacts to `<run-output-dir>/blender/`.
- Save perspective renders to `<run-output-dir>/renders/`.
- Save quality reports to `<run-output-dir>/quality/`.
- Save benchmark records to `benchmarks/`.
