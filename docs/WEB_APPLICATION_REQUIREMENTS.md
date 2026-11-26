# ObjectForge AI — Web Application Requirements Specification
## Functional, Non-Functional, Security, and Scalability Requirements

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Full-Stack Web Application Architecture Team  

---

## 1. Product Vision & Scope

ObjectForge AI is a professional, full-stack, AI-powered 3D reconstruction and asset generation platform. It empowers industrial designers, 3D artists, game developers, eCommerce merchants, and everyday users to transform physical objects into genuine, production-grade 3D assets directly from web and mobile browsers.

---

## 2. Functional Requirements (FR)

### FR-01: Authentication & User Accounts
- **FR-01.1:** Secure email/password registration with email verification and password reset workflows.
- **FR-01.2:** Single Sign-On (SSO) via Google and GitHub OAuth 2.0.
- **FR-01.3:** Role-Based Access Control (RBAC): User, Creator, Organization Admin, System Administrator.
- **FR-01.4:** API Key generation and management for headless developer integration.

### FR-02: Project & Evidence Management
- **FR-02.1:** Create, update, duplicate, archive, and delete reconstruction projects.
- **FR-02.2:** Upload single and multi-image files (JPEG, PNG, WEBP, TIFF, HEIC, RAW/DNG).
- **FR-02.3:** Upload video files (MP4, MOV, WEBM, AVI, MKV) up to 2 GB per file.
- **FR-02.4:** Interactive camera capture via mobile device rear camera or desktop webcam with real-time framing reticle.
- **FR-02.5:** Cryptographic checksum (SHA-256) and EXIF extraction on upload. Original evidence must never be mutated.

### FR-03: Intelligent Object Recognition & Target Selection
- **FR-03.1:** Automatically detect 2D candidate objects in uploaded reference evidence.
- **FR-03.2:** Highlight candidate objects with interactive 2D bounding boxes and open-vocabulary labels.
- **FR-03.3:** Enable user to click/tap to designate the primary 3D reconstruction target.
- **FR-03.4:** Support manual box drawing and polygon refinement when automated detection misses the target.
- **FR-03.5:** Extract and display estimated structural characteristics: symmetry, sub-components, dominant material, surface finish, and complexity.

### FR-04: Interactive Capture Guidance & Feedback
- **FR-04.1:** Provide target-specific capture guidelines dynamically generated from recognized object components (e.g. flashlight lens, knurled barrel, tail switch).
- **FR-04.2:** Real-time feedback on image sharpness, motion blur, and exposure clipping.
- **FR-04.3:** 3D spherical coverage visualization indicating covered vs. unobserved viewpoint angles.
- **FR-04.4:** Actionable prompt requesting specific missing viewpoints (e.g. "Capture underside at 45° angle").

### FR-05: Reconstruction Execution & Job Monitoring
- **FR-05.1:** Allow user selection of reconstruction mode (`Quick AI Generation`, `Accurate Object Scan`, `Hybrid Professional`).
- **FR-05.2:** Quality tier selection (`Quick`, `Standard`, `Professional`) with transparent time and memory estimates.
- **FR-05.3:** Real-time WebSocket / SSE progress updates: preprocessing $\rightarrow$ SfM $\rightarrow$ dense MVS $\rightarrow$ mesh extraction $\rightarrow$ optimization $\rightarrow$ export.
- **FR-05.4:** Detailed execution logs and failure error reporting.

### FR-06: Interactive Browser 3D Workspace
- **FR-06.1:** Client-side WebGL / Three.js 3D viewport rendering GLB assets at 60 FPS.
- **FR-06.2:** Orbit, pan, zoom, fit-to-screen camera controls.
- **FR-06.3:** Viewport modes: Solid Shaded, Textured / Vertex Colored, Wireframe Overlay, Normal Map Visualization, UV Checkerboard.
- **FR-06.4:** Bounding box measurement and physical scale display.
- **FR-06.5:** Side-by-side or overlay comparison with original evidence photograph.
- **FR-06.6:** Interactive mesh decimation slider with live polygon count preview.

### FR-07: Asset Export & Library
- **FR-07.1:** Download models in industry-standard formats: GLB (embedded textures), GLTF, OBJ+MTL, FBX, STL, PLY, and native Blender `.blend`.
- **FR-07.2:** Export options: target polygon budget, texture resolution (1K, 2K, 4K), embedded vs separate texture files.
- **FR-07.3:** Personal asset library with search, filtering by category/tag, and 3D thumbnail previews.

---

## 3. Non-Functional Requirements (NFR)

### NFR-01: Performance & Responsiveness
- **API Response Latency:** Non-reconstruction API calls (auth, project listing, metadata) must respond within $\le 150 \text{ ms}$ (p95).
- **3D Viewport Performance:** Three.js viewport must sustain $\ge 60 \text{ FPS}$ on consumer integrated/discrete GPUs for models up to 100,000 polygons.
- **Upload Throughput:** Chunked, resumable multipart uploads supporting files up to 2 GB.
- **Quick AI Mode Execution:** Single-image reconstruction must complete within $\le 45 \text{ seconds}$ on standard hardware.

### NFR-02: Scalability & Architecture
- **Stateless Web & API Tiers:** Next.js and FastAPI instances must be stateless, scaling horizontally behind load balancers.
- **Asynchronous Task Workers:** All neural inference, SfM, and dense reconstruction tasks must execute in dedicated worker processes decoupled from HTTP request loops.
- **Object Storage Decoupling:** All assets, evidence images, videos, and meshes stored in S3/MinIO; database holds metadata references only.

### NFR-03: Reliability & Data Integrity
- **Evidence Immutability:** Uploaded evidence files must be write-protected upon ingestion.
- **Deterministic Job Resumption:** Interrupted background jobs must be retryable without corrupting project state.
- **Database Backup:** Automated daily snapshots with point-in-time recovery.

### NFR-04: Security & Privacy
- **Transport Security:** All traffic encrypted via TLS 1.3.
- **Data at Rest:** S3/MinIO server-side encryption (SSE-S3 / AES-256).
- **Access Control:** Pre-signed S3 download URLs expiring after 15 minutes.
- **Input Sanitization:** Multi-pass validation on uploaded files (MIME type verification, magic byte sniffing, zip bomb protection, image decompression bombing guards).

### NFR-05: Usability & Accessibility
- **WCAG 2.1 AA Compliance:** Minimum 4.5:1 text contrast ratio, full keyboard navigation, screen reader ARIA labels.
- **Responsive Layout:** Adaptive layouts supporting mobile (375px+), tablet (768px+), desktop (1280px+), and ultra-wide displays.
- **Zero Jargon Guidance:** Photogrammetry concepts translated into plain language (e.g. "Take photos from knee height" instead of "Capture low-elevation oblique SfM baseline").
