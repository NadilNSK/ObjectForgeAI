# ObjectForge AI — Persistent Engineering Protocol & Working Guidelines

## 1. Project Mission & Identity
- **Project Name:** ObjectForge AI (*Intelligent Object-Aware Multimodal 3D Reconstruction and Asset Generation Platform*).
- **Tagline:** *Capture Reality. Create in 3D.*
- **Core Mission:** General-purpose web application designed to automatically convert visual inputs (photographs, multi-view image sets, turntable videos, live capture) of real-world physical objects into editable, textured, production-grade 3D digital assets (`.glb`, `.gltf`, `.obj`, `.fbx`, `.stl`, `.ply`, `.blend`, `.usdz`).
- **Physical Fidelity:** Prioritize reconstruction fidelity to the physical object over superficial generative novelty. Deliver actual 3D geometry with indexed vertices, polygonal faces, surface normals, and material mappings.

---

## 2. Persistent Engineering Rules

1. **End-to-End Delivery Over Isolated Optimization:** Prioritize working end-to-end functionality over excessive documentation and isolated subsystem optimization. Deliver usable, integrated pipelines.
2. **Reuse Existing Assets:** Reuse existing implementations, interfaces, contracts, dependencies, and staged checkpoints. Inspect the codebase before modifying; avoid unnecessary refactoring or rewrites.
3. **Diverse Object Testing:** Test across diverse physical categories (metallic, reflective, transparent, low-contrast, thin components, internal topological holes, multi-object clutter). Never hardcode logic, bounding boxes, or heuristics for a single benchmark object.
4. **Preserve Original Evidence & Provenance:** Preserve raw visual evidence and maintain strict provenance attribution, clearly distinguishing observed geometry from AI-estimated geometry (`percentage_evidence_observed` vs `percentage_ai_estimated`).
5. **Absolute Ground Truth in Metrics:** Never fabricate inference results, measurements, confidence scores, benchmarks, polygon counts, or test outcomes. Generated assets must be the genuine output of AI inference or reconstruction pipelines.
6. **Hardware Safety & Honest Device Reporting:** Maintain robust CPU compatibility across all engines. Never report CPU execution as GPU. Verify actual tensor allocation and numerical operations on CUDA before claiming GPU support. Handle consumer low-VRAM constraints (4 GB VRAM) gracefully with fallback profiles and memory management.
7. **Regression Prevention:** Preserve all existing working functionality, baseline implementations, and automated test coverage. Never delete, comment out, or weaken passing tests.
8. **Real Pretrained Inference:** Use genuine pretrained weights and real reconstruction experiments where applicable. Avoid toy or placeholder models.
9. **Licensing & Commercial Deployment:** Track model licensing and commercial deployment restrictions (distinguishing permissive Apache-2.0 / MIT licenses from AGPL-3.0 copyleft obligations). Container isolation alone does not eliminate AGPL obligations.
10. **No Silent Approximations:** Never silently substitute approximate generative shapes or toy meshes for accurate physical reconstructions.
11. **Safety & Authorization:** Do not perform destructive Git operations (force push, branch deletion, hard resets), purchase services, or push changes to remote repositories without explicit user approval. Preserve user files.
12. **Roadmap Discipline:** Follow the approved development roadmap sequentially. Continue ordinary implementation tasks autonomously until completion or a genuine blocker.
13. **Documentation Efficiency:** Avoid unnecessary documentation duplication. Keep project tracking documents current, concise, and focused on tangible engineering outcomes.

---

## 3. Standard Development Phase Workflow

For every development phase, strictly follow the 6-step cycle:

$$\text{Inspect} \longrightarrow \text{Plan} \longrightarrow \text{Implement} \longrightarrow \text{Execute} \longrightarrow \text{Verify} \longrightarrow \text{Report}$$

1. **Inspect:** Audit the workspace, existing code, staged checkpoints, dependencies, tests, and documentation before making changes.
2. **Plan:** Formulate a concise, scoped implementation plan adhering to data contracts and roadmap boundaries.
3. **Implement:** Write modular, production-grade code that reuses existing contracts and interfaces.
4. **Execute:** Run real CLI scripts or engine pipelines to generate tangible artifacts and metrics.
5. **Verify:** Execute automated unit and integration tests, ensuring 100% pass rates and zero regressions.
6. **Report:** Deliver the standardized final report.

---

## 4. Standard Final Report Format

Every development phase delivery must conclude with this standard 8-section report:

1. **Status:** `COMPLETE`, `PARTIAL`, or `BLOCKED`.
2. **Implemented functionality:** Concise summary of tangible capabilities created.
3. **Files changed:** Exact list of created and modified files with markdown links.
4. **Actual execution results:** Real metrics, execution timings, memory usage, and artifact paths.
5. **Tests and regression results:** Pytest summary showing passed/total tests and zero regressions.
6. **Known limitations and blockers:** Technical constraints, hardware limits, or dependencies.
7. **Acceptance criteria:** Explicit verification checklist against phase criteria.
8. **Next phase readiness:** Concrete handoff to the next approved roadmap phase.

---

## 5. Directory & Architectural Conventions

- Store CLI tools in `scripts/`.
- Implement reconstruction engines in `engines/` adhering to `BaseReconstructionEngine`.
- Implement vision subsystems in `engines/vision/` adhering to `packages.contracts.interfaces.ObjectDetector` and `ObjectUnderstandingEngine`.
- Implement segmentation subsystems in `engines/segmentation/` adhering to `BaseSegmenter` and `packages.contracts.interfaces.SegmentationEngine`.
- Implement evidence quality analysis in `engines/evidence/` adhering to `packages.contracts.interfaces.EvidenceQualityAnalyzer`.
- Implement photogrammetry / pose estimation in `engines/photogrammetry/`.
- Maintain domain data contracts and schemas in `packages/contracts/`.
- Save diagnostic files to `artifacts/diagnostics/`.
- Save run outputs to `artifacts/reconstructions/<run-id>/` and `artifacts/<phase>/`.
- Save Blender artifacts to `<run-output-dir>/blender/`.
- Save perspective renders to `<run-output-dir>/renders/`.
- Save quality reports to `<run-output-dir>/quality/`.
- Save benchmark records to `benchmarks/`.

---

## 6. Current Implementation State & Next Phase

- **Current Completed Implementation:** Phase 12 (*Advanced Intelligent Features: Multi-Object Disambiguation, GrabCut instance separation, cross-view HSV histogram tracking, Component-Aware Geometry Refinement preserving intentional openings and locking sharp dihedral feature edges > 35°, Evidence-Based Material Estimation with confidence scores and explicit uncertainty bounds ±δ, Challenging Physical Trait Detection with adaptive capture strategies, 3D Camera Ray Visibility Coverage with directional recapture guidance, Sim(3) Alignment Validation and Harmonized Hybrid Geometry Provenance Attribution, 319 passing automated tests, 4.0s Next.js 15 production build certification with zero errors*).
- **Next Approved Phase:** **Phase 13 — Performance Optimization, Caching and Production Readiness**.
