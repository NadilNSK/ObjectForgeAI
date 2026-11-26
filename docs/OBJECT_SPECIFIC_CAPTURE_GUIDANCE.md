# ObjectForge AI — Object-Specific Capture Guidance Engine
## Tailored Photogrammetric Capture Protocols & Failure-Mode Prevention

**Document Version:** 1.0.0  
**Date:** 2026-11-26  
**Author:** ObjectForge AI Photogrammetry & UX Architecture Team  

---

### 1. Architectural Philosophy

Standard photogrammetry software assumes users are expert surveyors who instinctively capture clean 360-degree overlapping coverage rings. In reality, non-expert users capture sparse, un-overlapped, motion-blurred, or single-angle photos, leading to Structure-from-Motion (SfM) registration failure.

The `CaptureGuidanceGenerator` (`engines/vision/guidance.py`) closes this gap by transforming real-time 2D object understanding into a personalized, step-by-step capture checklist.

---

### 2. Multi-Elevation Orbital Framework

Every guidance checklist enforces a foundational 3-ring elevation structure:
1. **Ring 1 (Eye-Level 360° Equator):** 16–24 images at horizontal eye level, providing $70\%$ visual overlap across the primary silhouette.
2. **Ring 2 (Elevated 45° Oblique Zenith):** 16–24 images angled downward at $45^\circ$, capturing top planes, lids, buttons, and upper contours.
3. **Ring 3 (Low Floor-Level Nadir / Underside):** 8–16 images angled upward from ground level, capturing chair leg junctions, shoe treads, or chassis underbellies.

```mermaid
flowchart TD
    subgraph OrbitalHierarchy ["3-Tier Elevation Capture Rings"]
        Zenith["Ring 2: Elevated 45° Oblique Ring (16-24 Photos)"]
        Equator["Ring 1: Eye-Level Horizontal Ring (16-24 Photos)"]
        Nadir["Ring 3: Low Ground-Level Upward Ring (8-16 Photos)"]
    end
    
    Equator --> Zenith
    Zenith --> Nadir
    Nadir --> DetailPasses["Targeted Close-Up Detail Passes (Lenses, Buttons, Knurling, Fasteners)"]
```

---

### 3. Category-Specific Guidance Playbooks

#### 3.1 Flashlights & Tubular Lighting Instruments
- **Front Axial View (Mandatory):** Photograph straight into the front bezel to capture the internal parabolic reflector and LED emitter die.
- **Rear Axial View:** Photograph straight into the tailcap switch recess and lanyard ring.
- **Diffuse Illumination:** Prominent specular reflections detected on anodized metal. Diffuse lighting or shade is recommended to prevent blown highlights.
- **Stationary Wrist Strap:** Instruct the user to keep flexible lanyard cords rigid or remove them so they do not drift between frames.

#### 3.2 Seating & Furniture
- **Low-Angle Underside Pass (Mandatory):** Lower camera close to floor level looking upward to resolve leg joints, crossbars, and seat cushion underside.
- **Backrest Vertical Pass:** Capture vertical tracks along front and rear contours of lumbar support.

#### 3.3 Footwear & Shoes
- **Outsole Tread Pattern (Mandatory):** Position shoe vertically or capture upward oblique shots to resolve outsole rubber lugs.
- **Collar & Tongue Cavity:** Photograph downward into the foot opening to resolve interior collar depth.

#### 3.4 Novel / Unfamiliar Physical Objects
- **Multi-Height Elevation Rings (Mandatory):** For unclassified geometries, require at least 3 distinct elevation rings and close-up detail passes.
- **Optional Metric Reference:** Place a physical scale marker (ruler or coin) beside the object to enable metric calibration in Phase 01F.
