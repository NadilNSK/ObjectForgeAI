# Phase 09 — Interactive 3D Workspace Technical Handover

## 1. Overview & Handoff Context
- **Completed Baseline:** Phase 08 (*Reconstruction Configuration and Job Management Dashboard*) has delivered an end-to-end configuration and monitoring suite including multi-mode engine selection (`photogrammetry`, `hybrid`, `video`, `single_image`), quality profiles, advanced parameter overrides (`SIFT`/`ORB`, `Poisson`/`Delaunay`, UV resolution, topology repair), hardware telemetry with low-VRAM safeguards, persistent evidence snapshotting, idempotent submission, 7-stage visual pipeline stepper, live SSE streaming, cancellation, retry, and Project Alpha-inspired viewport telemetry.
- **Test Baseline:** **226 passing backend tests**, **5 passing frontend unit tests**, **32 passing Playwright E2E tests** (263 total passing tests), and **zero production build warnings**.
- **Next Approved Phase:** **Phase 09 — Interactive 3D Workspace**.

---

## 2. Phase 09 Objectives

Build an interactive, production-grade 3D editing and inspection workspace in the web application using Three.js and WebGL. Users must be able to directly interact with reconstructed 3D meshes in the viewport canvas using 3D transform gizmos, inspect surface normals and wireframe topology, toggle between LOD hierarchy levels, adjust physical PBR materials, and export models in standard digital asset formats.

---

## 3. Detailed Phase 09 Engineering Tasks

1. **Interactive Three.js Viewport & Direct 3D Gizmos (`ThreeViewport.tsx`):**
   - Implement interactive `TransformControls` (Translation arrows, Rotation rings, and Scale gizmos) attached directly to the active 3D model in the viewport.
   - Support context hotkeys: `G` / `T` (Translate), `R` (Rotate), `S` (Scale), and `Space` (Toggle Local / World space).
   - Implement bottom contextual viewport dock (as seen in Project Alpha reference: selection cursor, translation, rotation, vertex edit, wireframe, bounding box).

2. **Mesh Topology & Surface Normal Visualization:**
   - Shading Mode toggles:
     - `PBR Textured` (Albedo, roughness, metallic, normal map)
     - `Wireframe Overlay` (Inspecting polygon edge density and quadric decimation)
     - `Surface Normals` (Color-coded vertex normal vectors for detecting flipped faces)
     - `Clay / Matcap` (Highlighting physical surface continuity and geometric defects)
     - `Vertex Colors` (Inspecting raw photogrammetric color attribution)

3. **Multi-LOD Hierarchy Switching & Performance Level Selection:**
   - Integrate backend-generated LOD tiers (`LOD0` 100%, `LOD1` 50%, `LOD2` 25%, `LOD3` 10%, `LOD4` 5%).
   - Dynamic switching in the viewport with real-time vertex and polygon count updates.
   - Screen-space distance-based automatic LOD transition option.

4. **Interactive Material & Texture Adjustments:**
   - Real-time adjustment of PBR properties: Base Color Tint, Roughness multiplier, Metallic factor, Normal map intensity, and Ambient Occlusion.
   - Environment HDR lighting presets (Studio Neutral, Sunset Warm, Cyberpunk Neon, Directional Sunlight) with rotation and exposure sliders.

5. **Multi-Format Production Export Packaging:**
   - Authorized downloads for all supported asset formats: `.glb`, `.gltf`, `.obj`, `.fbx`, `.stl`, `.ply`, `.blend`, and `.usdz`.
   - Client-side and server-side packaging with embedded provenance metadata (`percentage_evidence_observed` vs `percentage_ai_estimated`).

6. **Automated Testing & Regression Certification:**
   - Backend unit tests (`tests/unit/test_phase09_interactive_workspace.py`) verifying LOD loading, texture map baking, and multi-format export.
   - Playwright E2E tests (`apps/web/e2e/interactive_workspace.spec.ts`) verifying 3D gizmo interactions, shading mode switches, and export actions across desktop and mobile.
   - Capture verified screenshots into `artifacts/phase09/screenshots/`.

---

## 4. Architectural Contracts & Interfaces

- **Frontend Viewport:** `apps/web/src/components/studio/ThreeViewport.tsx`
- **Right Inspector:** `apps/web/src/components/studio/RightInspector.tsx`
- **Backend Asset Routes:** `apps/api/routes/assets.py`
  - `GET /api/v1/projects/{project_id}/assets/{asset_id}`
  - `GET /api/v1/projects/{project_id}/assets/{asset_id}/download?format={fmt}`
  - `GET /api/v1/projects/{project_id}/assets/{asset_id}/lods`
  - `PUT /api/v1/projects/{project_id}/assets/{asset_id}/materials`

---

## 5. Persistent Engineering Guidelines
- **Physical Fidelity:** Prioritize reconstruction fidelity over generative novelty.
- **Hardware Safety:** Honest device reporting. Maintain robust CPU fallbacks and low-VRAM safeguards.
- **Regression Prevention:** Preserve all 226 passing backend tests, 5 frontend tests, and 32 Playwright E2E tests.
