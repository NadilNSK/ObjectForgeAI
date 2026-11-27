# Phase 10 — Engineering Handover Specification

**Target Phase:** Phase 10 — Asset Exports, Formats, and External Tool Integrations (Blender, Unity, Unreal Engine, WebGL Embedded Viewer, Multi-Format Conversion, PBR Texture Packing, and LOD Bundling)  
**Preceding Phase:** Phase 09 — Interactive 3D Workspace (Certified with 275 passing tests and 0 build errors)  
**Date:** 2026-11-27  

---

## 1. Context and Baseline State

Phase 09 delivered an interactive 3D inspection and editing workspace with Three.js transform gizmos, snapping, sub-mesh face selection and deletion, real-time 3D texture painting, calibrated surface distance measurements, 2D UV inspection, source-evidence comparison, non-destructive revisions, and rigorous mesh diagnostics.

Baseline test coverage:
- **Backend Tests:** 230 passing automated tests.
- **Frontend Unit Tests:** 5 passing unit tests.
- **Playwright E2E Tests:** 40 passing tests across desktop and mobile.
- **Total Passing Tests:** 275 tests (100% pass rate).
- **Blender Certification:** Blender 4.2.0 headless verification pipeline passing.

---

## 2. Objective for Phase 10

Enable professional asset export packaging, multi-format conversion, PBR texture channel packing (e.g. ORM maps: Occlusion, Roughness, Metallic), Level-of-Detail (LOD) package bundling, and external DCC/game engine integrations (Blender addon, Unity package, Unreal Engine USD/FBX pipeline, and embeddable WebGL viewer iframe/widget).

---

## 3. Tasks & Deliverables for Phase 10

1. **Multi-Format 3D Conversion Engine:**
   - Implement conversion workers supporting `.glb`, `.gltf`, `.obj` (+ `.mtl`), `.fbx`, `.stl`, `.ply`, `.blend`, and `.usdz`.
   - Ensure clean unit conversion (meters to centimeters for Unreal, Y-up to Z-up orientation options).

2. **PBR Texture Channel Packing & Baking:**
   - Pack Ambient Occlusion, Roughness, and Metallic into compact ORM textures (Red: AO, Green: Roughness, Blue: Metalness) for game engine optimization.
   - Support normal map format switching: OpenGL ($+Y$) vs DirectX ($-Y$).

3. **Level-of-Detail (LOD) Asset Bundling:**
   - Generate export bundles packaging LOD0 (Master full resolution), LOD1 (Medium 50% decimation), and LOD2 (Low 25% decimation) into a single zip archive with manifest.

4. **External Integrations & Plugins:**
   - Provide lightweight Blender Python importer script/addon.
   - Provide USD/USDZ export for iOS Quick Look and Apple ARKit.
   - Provide clean Unity and Unreal Engine import presets.

5. **Embeddable WebGL Viewer Component:**
   - Create a standalone, lightweight WebGL model viewer component / iframe preview route (`/embed/{asset_id}`) with AR Quick Look support.

6. **Automated Validation & Acceptance:**
   - Automated unit tests for export format converters and ORM texture packing.
   - Playwright E2E tests verifying download triggers and export format selection modal.
   - Capture 4 verified screenshots in `artifacts/phase10/screenshots/`.
   - Deliver standard 8-section acceptance report and Phase 11 handover.

---

## 4. Architectural Boundaries and Constraints

- **Preserve Non-Destructive Storage:** Original reconstructed assets and revisions in MinIO must never be mutated during format conversions.
- **Truth in Dimensions (AGENTS.md Rule 5):** Physical dimensions in exported formats must match calibrated bounding box measurements.
- **Honest Provenance Export:** Include `provenance.json` in exported asset zip bundles detailing observed vs AI estimated vs manually edited surface percentages.
- **Regression Prevention:** Preserve all 275 passing tests and 0 build errors.
