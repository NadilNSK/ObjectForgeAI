# ObjectForge AI — Capture Guidance & Readiness Requirements
## Non-Expert User Guidance, Dynamic Object-Specific Directives, and Photogrammetric Best Practices

**Document Version:** 2.0.0  
**Phase:** Phase 01C.4 (Completed)  
**Date:** 2026-11-26  
**Module:** `engines/evidence/guidance_engine.py`, `engines/evidence/readiness_assessor.py`  

---

## 1. Objective: Democratizing Photogrammetry for Ordinary Users

Standard photogrammetry fails primarily due to poor capture technique (insufficient overlap, motion blur, direct flash, featureless backgrounds, missing viewpoints). Ordinary users do not understand baseline parallax or epipolar geometry.

The **Intelligent Capture Guidance Engine** translates complex multi-view requirements into intuitive, actionable, step-by-step photographic instructions tailored directly to the specific physical object identified by the vision recognition system.

---

## 2. Capture Quality Profiles

| Parameter | QUICK | STANDARD | PROFESSIONAL |
| :--- | :--- | :--- | :--- |
| **Recommended Photo Count** | 16 – 24 photos | 32 – 48 photos | 60 – 100+ photos |
| **Orbital Elevation Rings** | 1 ring ($15^\circ - 20^\circ$) | 2 rings ($15^\circ$ and $45^\circ$) | 3 rings ($10^\circ, 35^\circ, 60^\circ$) |
| **Overhead Nadir** | Optional | Recommended (4-6 shots) | Mandatory (8-12 shots) |
| **Macro / Component Passes** | None | Optional | Mandatory for thin & cavity features |
| **Target Reconstruction Mode** | Single-View / Fast SfM | Balanced Multi-View SfM | Production Photogrammetry |

---

## 3. Object-Aware Physical Directives

### 3.1 Difficult Material Directives
- **Specular & Metallic Surfaces (`METALLIC_POLISHED`, `METALLIC_BRUSHED`):**
  - Direct flash creates harsh moving highlights that violate photogrammetric Lambertian assumptions.
  - *Directive:* Use a circular polarizer (CPL) filter, diffused softbox / light tent illumination, or temporary sublimating 3D scanning spray (cyclododecane / AESUB) to eliminate specular highlights.
- **Transparent & Glass Surfaces (`GLASS_TRANSPARENT`, `GLASS_FROSTED`):**
  - Optical rays refract through transparent volumes, creating false parallax.
  - *Directive:* Apply removable chalk spray, dry shampoo, or washable matte scanning spray before capture.
- **Dark & Absorptive Materials (`RUBBER`, Dark Plastics):**
  - Low signal-to-noise ratio in shadows.
  - *Directive:* Increase camera exposure by $+1.0$ to $+1.5\text{ EV}$, utilize high-CRI diffused fill lighting, and place high-contrast textured background underneath.

### 3.2 Complex Geometry Directives
- **Thin Components (Pins, Straps, Brackets, Loops):**
  - Small depth of field causes thin silhouettes to blur into background.
  - *Directive:* Set aperture between $f/8$ and $f/11$. Capture dedicated oblique close-ups perpendicular and at $45^\circ$ to thin component edges.
- **Internal Holes, Bores & Cavities:**
  - Recessed geometries receive inadequate ambient light and suffer from self-shadowing.
  - *Directive:* Direct angled fill light into internal apertures. Take steep oblique look-in views.

### 3.3 Metric Scale & Video Directives
- **Metric Scale Marker:** Place a calibrated scale bar, millimeter ruler, or ArUco/AprilTag marker adjacent to the object without occluding silhouettes.
- **Video / Turntable Capture:** Rotate turntable or orbit camera at constant slow velocity ($60-90\text{s}$ per revolution). Lock auto-exposure, auto-focus, and auto-white-balance. Maintain shutter speed $\ge 1/120\text{s}$ to prevent motion blur.

---

## 4. Coverage Guideline Disclaimer
> [!IMPORTANT]
> Recommended image counts and orbital ring patterns are operational capture guidelines and do not constitute guaranteed 3D reconstruction accuracy.

---

## 5. Reconstruction Readiness Decision Matrix

The `ReadinessAssessor` evaluates evidence against downstream reconstruction engines:

```mermaid
flowchart TD
    In["Evidence Audit Output"] --> CheckValid{"Valid Usable Frames?"}
    CheckValid -->|0 Valid Frames| Unusable["Readiness: INSUFFICIENT_EVIDENCE<br/>Mode: UNSUPPORTED"]
    CheckValid -->|1 Valid Frame| Single{"Feasibility >= 0.20?"}
    Single -->|No| RejectSingle["Readiness: INSUFFICIENT_EVIDENCE<br/>Mode: UNSUPPORTED"]
    Single -->|Yes| RouteSingle["Readiness: APPROXIMATE_GENERATION_ONLY<br/>Mode: SINGLE_VIEW_NEURAL"]
    CheckValid -->|>= 2 Frames| Multi{"Cluster Coverage & Density"}
    Multi -->|>= 16 frames, >= 70% cluster, >= 20 edges| FullSfM["Readiness: READY_FOR_RECONSTRUCTION<br/>Mode: MULTI_VIEW_PHOTOGRAMMETRY"]
    Multi -->|>= 6 frames, >= 45% cluster, >= 8 edges| Borderline["Readiness: ATTEMPT_REGISTRATION<br/>Mode: MULTI_VIEW_PHOTOGRAMMETRY"]
    Multi -->|< 6 frames| SmallMulti["Readiness: APPROXIMATE_GENERATION_ONLY<br/>Mode: SINGLE_VIEW_NEURAL"]
    Multi -->|Disjoint clusters, < 45% coverage| Fragmented["Readiness: NEEDS_ADDITIONAL_EVIDENCE<br/>Mode: UNSUPPORTED"]
```
