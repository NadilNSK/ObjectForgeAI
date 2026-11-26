# ObjectForge AI — User Experience & Application Workflow
## 21-Step End-to-End User Journey, Page Hierarchy, and Interaction Flows

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Lead Product Designer & UX Architecture Team  

---

## 1. End-to-End 21-Step Reconstruction Workflow

```mermaid
flowchart TD
    Step1["1. Visit ObjectForge AI"] --> Step2["2. Register / Authenticate"]
    Step2 --> Step3["3. Create Project"]
    Step3 --> Step4["4. Select Input Method (Image / Video / Live Camera)"]
    Step4 --> Step5["5. Upload Initial Reference Image / Video"]
    Step5 --> Step6["6. System Identifies Candidate Objects"]
    Step6 --> Step7["7. User Confirms / Selects Target Object"]
    Step7 --> Step8["8. System Analyzes Object Characteristics"]
    Step8 --> Step9["9. System Generates Object-Specific Capture Instructions"]
    Step9 --> Step10["10. User Uploads Multi-View Evidence / Uses Live Camera"]
    Step10 --> Step11["11. System Audits Evidence Quality & Consistency"]
    Step11 --> Step12{"12. Insufficient Evidence Detected?"}
    Step12 -- Yes --> Step13["13. User Improves Evidence (Adds Missing Angles)"]
    Step13 --> Step11
    Step12 -- No --> Step14["14. System Recommends Optimal Engine & Mode"]
    Step14 --> Step15["15. User Selects Quality Budget & Launches Job"]
    Step15 --> Step16["16. System Reconstructs Polygon 3D Geometry"]
    Step16 --> Step17["17. System Bakes Textures & Estimates PBR Materials"]
    Step17 --> Step18["18. Independent Quality Validation Executed"]
    Step18 --> Step19["19. User Inspects & Edits in Browser 3D Workspace"]
    Step19 --> Step20["20. User Exports Standard 3D Asset (GLB, OBJ, BLEND)"]
    Step20 --> Step21["21. Asset Stored in Personal Library"]
```

---

## 2. Page Hierarchy & Sitemap

### 2.1 Public Pages (Unauthenticated)
1. `/` (Landing Page): Hero showcase, interactive 3D model demo, feature highlights, value proposition.
2. `/features`: Technical capabilities breakdown (AI generation, photogrammetry, material estimation).
3. `/how-it-works`: Interactive walkthrough of the 21-step pipeline.
4. `/capture-guide`: Generalized educational guide for camera techniques, lighting, and backgrounds.
5. `/about`: Project mission, architecture team, open source licenses.
6. `/help`: FAQs, troubleshooting camera errors, system requirements.
7. `/login`: User credentials and OAuth2 (Google/GitHub) sign-in.
8. `/register`: New account creation and email verification.

### 2.2 Authenticated Workspace Pages
1. `/dashboard`: Overview of recent projects, active reconstruction jobs, storage quota usage, quick-start action.
2. `/projects/create`: New project modal/page specifying project title and initial input modality.
3. `/projects/[id]/recognition`: 2D interactive canvas highlighting detected candidate objects with bounding boxes.
4. `/projects/[id]/target-selection`: Confirmation panel for selecting the primary target object.
5. `/projects/[id]/guidance`: Dynamic capture instructions tailored to the target object's identified components.
6. `/projects/[id]/capture`: Live camera viewfinder (mobile rear camera / webcam) with AR reticle.
7. `/projects/[id]/upload`: Multi-file drag-and-drop evidence staging area with upload progress bars.
8. `/projects/[id]/evidence-analysis`: Technical audit table showing image sharpness, blur warnings, and camera coverage map.
9. `/projects/[id]/configure`: Selection of reconstruction mode (`Quick AI`, `Accurate Scan`, `Hybrid Pro`) and quality profile.
10. `/projects/[id]/progress`: Real-time job monitor displaying stage progress, GPU metrics, and logs.
11. `/projects/[id]/workspace`: Interactive 3D viewport featuring orbit controls, inspection modes, and polygon decimation.
12. `/projects/[id]/export`: Export configuration center (format selection, texture resolution, download URLs).
13. `/library`: User's 3D asset repository with search, tags, and 3D thumbnail cards.
14. `/history`: Historical log of all reconstruction jobs and benchmark timings.
15. `/settings`: Account details, API keys, notification preferences, dark/light theme switch.

### 2.3 Administrative Pages (Role: Admin)
1. `/admin/dashboard`: Global platform overview (active jobs, total registered users, GPU cluster utilization).
2. `/admin/users`: User account management, role assignment, quota overrides.
3. `/admin/jobs`: Live monitoring of queued, running, and failed reconstruction jobs across all workers.
4. `/admin/workers`: Fleet health monitor for local and remote compute instances (VRAM, CPU, queue depth).
5. `/admin/storage`: MinIO / S3 storage capacity monitoring, orphaned asset pruning.
6. `/admin/health`: Microservice heartbeat status (FastAPI, Redis, PostgreSQL, Celery).
7. `/admin/logs`: Centralized error log aggregator.
8. `/admin/statistics`: Aggregate analytics on reconstruction duration, geometry metrics, and failure rates.

---

## 3. Detailed Step-by-Step Interaction Specifications

### Steps 6–8: Intelligent Target Recognition & Understanding
- When the user uploads an initial photograph (e.g. `images (4).jpg`), the frontend displays the image on a canvas.
- The backend object detection engine runs inference within $< 500 \text{ ms}$, overlaying interactive colored bounding boxes.
- The user taps the target object. The system confirms the target, displays its open-vocabulary classification (`LED Tactical Flashlight`), and runs deep understanding:
  - Identifies components: `[Lens, Reflector, Power Button, Knurled Body, Tail Cap]`.
  - Estimates symmetry: `Radial Cylindrical`.
  - Estimates material: `Anodized Black Aluminum (Metallic: 0.85, Roughness: 0.35)`.

### Steps 9–13: Object-Specific Capture Guidance & Quality Gates
- Based on the identified flashlight components, the capture guidance system instructs:
  - *"Capture the front lens directly along the central optical axis."*
  - *"Take a 360-degree ring at table level to capture the knurled grip."*
  - *"Capture an elevated ring at 45 degrees to capture the power button on the barrel neck."*
- When evidence is uploaded, each image receives a sharpness score. Blurry frames are flagged with yellow warning badges: *"Image #4 has motion blur (Sharpness 42.1 < 100.0). Retake this photo for cleaner geometry."*
- If the underside was never photographed, the system alerts: *"Underside of the cylinder is occluded. Missing coverage: ~25%. In Quick AI mode, the underside will be hallucinated by neural prior."*

### Steps 19–20: 3D Workspace Inspection & Export
- The user inspects the extracted mesh in Three.js.
- Toggle between Shaded, Wireframe, and Silhouette Overlay against the original photo.
- Provenance breakdown displays: `Evidence Observed: 78.5% | AI Estimated: 21.5%`.
- User adjusts polygon slider from 15,340 faces down to a target 5,000 faces for real-time mobile game use; the C++ quadric decimation engine simplifies the mesh in $< 200 \text{ ms}$ while retaining vertex colors.
- User clicks `Export Asset` and receives a standalone, verified GLB file.
