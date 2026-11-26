# ObjectForge AI — Capture Guidance System Requirements
## Non-Expert User Guidance, Dynamic Object-Specific Directives, and Photogrammetric Best Practices

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Photogrammetry Systems & UI/UX Experience Team  

---

## 1. Objective: Democratizing Photogrammetry for Ordinary Users

Standard photogrammetry fails primarily due to poor capture technique (insufficient overlap, motion blur, direct flash, featureless backgrounds, missing viewpoints). Ordinary smartphone users do not understand baseline parallax or epipolar geometry.

The **Capture Guidance System** bridges this knowledge gap by translating complex multi-view requirements into intuitive, gamified, step-by-step photographic instructions tailored directly to the specific object identified by the recognition system.

---

## 2. Core Functional Requirements

### 2.1 Photographic & Video Ingestion Benchmarks
- **REQ-CG-01 (Photo Counts):**
  - *Quick AI Profile:* 1–5 photographs or a 5–10 second video clip.
  - *Standard Scan Profile:* 20–40 overlapping photographs or a 30–60 second slow 360° video.
  - *Professional Profile:* 60–150 photographs including close-up component passes.
- **REQ-CG-02 (Recommended Image Specs):** Minimum 1920 × 1080 pixels (Full HD); 4K (3840 × 2160) recommended. JPEG, PNG, WEBP, or RAW/DNG.
- **REQ-CG-03 (Recommended Video Specs):** 1080p @ 30/60 fps or 4K @ 30/60 fps in MP4, MOV, or WEBM format. Duration: 30–90 seconds with slow, continuous circular motion.

### 2.2 Spatial Viewpoint Geometry & Overlap
- **REQ-CG-04 (60% Overlap Rule):** Instruct users that adjacent photographs must share at least 60% visual overlap so feature matching algorithms (SIFT / DINO) can triangulate 3D tie points.
- **REQ-CG-05 (Multi-Height Elevation Rings):** Direct users to capture at least three distinct elevation heights:
  1. *Eye-Level Ring:* 0° horizontal baseline around the object.
  2. *Elevated Oblique Ring:* 45° downward angle looking into top surfaces and recesses.
  3. *Ground / Upward Angle:* Low angle looking upward at undersides and cantilevers.
- **REQ-CG-06 (Move the Camera, Not the Object):** Explicitly warn users **never to turn or rotate the object on a table** during capture, as rotating the object relative to background shadows violates the static scene assumption of Structure-from-Motion.

### 2.3 Environmental Conditions & Lighting Guidance
- **REQ-CG-07 (Diffuse Lighting):** Instruct users to shoot in uniform, indirect, diffuse lighting (e.g. overcast daylight or diffused studio light). Forbid harsh direct sunlight or single-point flash, which cast hard moving shadows.
- **REQ-CG-08 (Matte, High-Contrast Backgrounds):** Recommend placing the object on a non-reflective, textured surface (e.g. wood grain, textured cloth, newspaper) rather than plain white or mirror surfaces.
- **REQ-CG-09 (Challenging Materials Handling):**
  - *Reflective Metals:* Suggest spraying removable chalk/talcum powder or shooting in heavily diffused shade.
  - *Transparent Glass:* Warn that clear glass cannot be photogrammetrically triangulated without surface dust or temporary dulling spray.

### 2.4 Physical Scale Calibration
- **REQ-CG-10:** Recommend placing a standard reference coin, ruler, or credit card beside the object for physical scale anchoring.

---

## 3. Dynamic Object-Specific Guidance Architecture

Once the target object is confirmed and its components are analyzed, the system dynamically compiles an **Object-Specific Capture Checklist**:

```mermaid
flowchart TD
    Target["Target Object Identified: E.g. Tactical Flashlight"] --> Parser["Component & Symmetry Parser"]
    Parser --> C1["Front Optical Lens"]
    Parser --> C2["Knurled Cylindrical Barrel"]
    Parser --> C3["Push Button Switch"]
    Parser --> C4["Tail Cap & Lanyard Hole"]
    
    C1 --> G1["Directive 1: Shoot straight down optical axis to capture lens bezel"]
    C2 --> G2["Directive 2: Walk a 360 circle at table height to capture knurled grip"]
    C3 --> G3["Directive 3: Capture close-up oblique angle of the power switch"]
    C4 --> G4["Directive 4: Incline camera to capture tail cap switch and lanyard hole"]
    
    G1 & G2 & G3 & G4 --> Checklist["Personalized Capture Guide Checklist"]
```

The system never assumes all objects within a category share identical components; each checklist is generated dynamically from the specific `ObjectAnalysis` output.
