# ObjectForge AI — Intelligent Object Recognition Requirements
## Functional Requirements for Open-Vocabulary Detection, Semantic Understanding, and Component Analysis

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Computer Vision & AI Research Team  

---

## 1. Vision & Core Objectives

Unlike legacy photogrammetry tools that process unsegmented point clouds blindly, ObjectForge AI is an **object-aware** 3D reconstruction system. It recognizes what the target object is, isolates it from distracting backgrounds or adjacent clutter, identifies its key structural sub-components, estimates its optical surface properties, and tailors the downstream reconstruction pipeline to its specific physical geometry.

---

## 2. Detailed Recognition Requirements

### 2.1 Multi-Object Detection & Open-Vocabulary Recognition
- **REQ-REC-01:** System must detect all prominent foreground and midground objects within uploaded 2D frames.
- **REQ-REC-02:** System must support **open-vocabulary recognition** (zero-shot detection via vision-language models such as Grounding DINO / Florence-2) to identify objects outside standard fixed-class sets (e.g. recognizing "vintage brass carbide lamp" or "ergonomic gaming mouse" rather than generic "object").
- **REQ-REC-03:** System must gracefully handle unfamiliar, custom, or bespoke objects, categorizing them as `unknown_open_vocabulary` while preserving geometric descriptors.

### 2.2 Target Object Confirmation & User Overrides
- **REQ-REC-04:** Highlight all candidate bounding boxes with normalized coordinates `(ymin, xmin, ymax, xmax)`.
- **REQ-REC-05:** Allow the user to tap/click to designate the primary target object for 3D reconstruction.
- **REQ-REC-06:** Provide manual box-drawing and box-editing controls so users can correct false detections or delineate targets in cluttered scenes.
- **REQ-REC-07:** Allow users to rename or edit the semantic label of the object.

### 2.3 Semantic Instance & Design Discrimination
- **REQ-REC-08:** System must differentiate between:
  1. *Category Level:* (e.g. "Flashlight", "Chair", "Mug").
  2. *Product Design Level:* (e.g. "Tactical LED Flashlight with fluted bezel").
  3. *Physical Object Instance:* (e.g. "This specific flashlight with a scratch on the tail cap").
- **REQ-REC-09:** Cross-Image Consistency: The system must track the same physical instance across multiple photographs and video frames, verifying that all uploaded evidence depicts the same physical object.

### 2.4 Component-Level Decomposition
- **REQ-REC-10:** Identify functional and geometric sub-components of the target object.
  - *Example (Flashlight):* Lens, Reflector, Power Button, Barrel/Body, Tail Cap, Clip.
  - *Example (Chair):* Seat Cushion, Backrest, Armrests, Four Legs, Cross-Braces.
  - *Example (Teapot):* Spout, Lid, Handle, Body, Base Ring.
- **REQ-REC-11:** Map which evidence photos contain unobstructed views of each component.
- **REQ-REC-12:** Flag when a critical functional component has zero visual evidence.

### 2.5 Optical & Material Property Estimation
- **REQ-REC-13:** Dominant Color Extraction: Extract primary, secondary, and accent colors from segmented foreground pixels in sRGB and Lab color spaces.
- **REQ-REC-14:** Material Classification: Classify primary material into standardized physical categories (`matte_plastic`, `glossy_plastic`, `metallic_polished`, `metallic_brushed`, `glass_transparent`, `rubber`, `wood_finished`, etc.).
- **REQ-REC-15:** Specular Reflectivity & Roughness Estimation: Analyze gradient variance and specular highlight blooms to estimate PBR roughness and metallic coefficients.
- **REQ-REC-16:** Transparency & Refraction Detection: Identify optical transparency or semi-translucent materials, warning the user that pure photogrammetry requires specialized cross-polarization.
- **REQ-REC-17:** Ground-Truth Rule on Material Claims: The system must explicitly label estimated material values as uncalibrated approximations with a confidence score $[0.0, 1.0]$. It must never claim exact physical refractive indices or sub-surface scattering properties without calibrated sensor evidence.

### 2.6 Structural & Geometric Complexity Analysis
- **REQ-REC-18:** Symmetry Detection: Classify structural symmetry (`radial_cylindrical`, `bilateral`, `spherical`, `asymmetrical`).
- **REQ-REC-19:** Geometric Complexity Rating: Compute a continuous complexity score in $[0.0, 1.0]$ based on contour entropy, boundary curvature variance, and aspect ratio.
- **REQ-REC-20:** Occlusion & Cavity Warning: Detect deep hollow cavities or thin free-standing cantilevers that challenge feed-forward neural priors.
