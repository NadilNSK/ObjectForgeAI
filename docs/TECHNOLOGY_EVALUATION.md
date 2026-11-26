# ObjectForge AI — Technology Evaluation & Selection Report
## Comprehensive Analysis of Candidate Technologies, Licensing, Windows Compatibility, and Compute Requirements

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Full-Stack & AI Systems Architecture Team  

---

## 1. Executive Summary

This document evaluates candidate software libraries, frameworks, machine learning models, and photogrammetry engines for ObjectForge AI. Each candidate is assessed against five core criteria:
1. **Hardware & VRAM Compatibility:** Feasibility on the target development system (4 GB dedicated VRAM, 32 GB RAM, Windows 11).
2. **Software & Model Weight Licensing:** Commercial viability (MIT, Apache 2.0, BSD vs. restrictive non-commercial CC-BY-NC).
3. **Windows & Toolchain Maturity:** Native Windows support without requiring unmaintainable source patches.
4. **Integration Complexity:** Clean Python / TypeScript APIs, documentation quality, and ecosystem support.
5. **Architectural Alignment:** Decoupled modular design separating frontend, API orchestration, and background worker engines.

---

## 2. Frontend Technology Stack Evaluation

| Technology | License | Windows / Node Compat | Capabilities & Justification | Known Limitations | Selected? | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Next.js (App Router)** | MIT | Full (Node 20+) | Modern React framework, SSR/SSG, optimized image/video loading, API routes, fast streaming. | Heavy build caches; requires careful SSR boundary separation for WebGL. | **YES** | Phase 04 |
| **React 19 / TypeScript** | MIT | Full | Industry standard declarative UI with strict static type safety matching backend Pydantic models. | Learning curve for complex state. | **YES** | Phase 04 |
| **Tailwind CSS & shadcn/ui** | MIT | Full | Radix UI accessible primitives, copy-paste customization, zero runtime CSS bloat, dark-mode first. | Requires strict design token curation. | **YES** | Phase 04 |
| **Lucide React Icons** | ISC | Full | Lightweight, clean, tree-shakeable icon set matching professional SaaS aesthetics. | None. | **YES** | Phase 04 |
| **Three.js / React Three Fiber / Drei** | MIT | Full (WebGL 2.0 / WebGPU) | High-performance interactive 3D canvas in React, orbit controls, GLTF/GLB loading, environment maps, wireframe/solid toggle. | Shader compilation overhead on mobile; requires canvas cleanup on unmount. | **YES** | Phase 04 / Phase 09 |
| **TanStack Query (React Query)** | MIT | Full | Server-state caching, polling reconstruction job status, automatic revalidation, optimistic updates. | None. | **YES** | Phase 04 |
| **Zustand** | MIT | Full | Minimal, unopinionated client-side store for active 3D viewport settings and multi-step wizard state. | Overkill if abused for simple local state. | **YES** | Phase 04 |
| **React Hook Form + Zod** | MIT | Full | Performant form validation matching backend Pydantic schema validation rules. | None. | **YES** | Phase 04 |

---

## 3. Backend & Infrastructure Evaluation

| Technology | License | Platform / Compute | Capabilities & Role | Known Limitations | Selected? | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FastAPI** | MIT | Native Windows / Linux | High-throughput asynchronous Python web framework, native Pydantic v2 validation, auto OpenAPI docs. | Requires separate background worker process for heavy AI tasks. | **YES** | Phase 02 / Phase 03 |
| **SQLAlchemy 2.0 + Alembic** | MIT | Native Windows / Linux | Asynchronous ORM and migration toolchain for relational project, user, and asset metadata. | Complex relationship queries require careful index planning. | **YES** | Phase 02 |
| **PostgreSQL 16** | PostgreSQL (BSD-like) | Docker / Native | Enterprise ACID database for users, projects, evidence references, geometry metadata, and audit logs. | Requires database server process. | **YES** | Phase 02 |
| **Redis 7** | RSALv2 / SSPL (or Valkey BSD) | Docker / WSL2 | Ultra-fast in-memory cache, pub/sub for real-time reconstruction progress, message broker for workers. | Memory bounded. | **YES** | Phase 02 |
| **Celery or ARQ** | BSD / MIT | Python async worker | Asynchronous background task execution for heavy photogrammetry and AI reconstruction pipelines. | Celery has Windows pool quirks; ARQ or Celery with solo/threads is required. | **YES** | Phase 03 |
| **MinIO (S3-Compatible)** | AGPLv3 (Server) / Apache (Client) | Docker / Native | Self-hosted S3-compatible object storage for large GLB meshes, videos, and raw evidence photos. | AGPL requires keeping server independent as network service (compliant). | **YES** | Phase 02 |

---

## 4. AI & Computer Vision Candidates Evaluation

| Candidate Model / Library | Code License | Weight License | VRAM / RAM Req | Capabilities & Evaluation | Selected for Local Dev? | Recommended Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TripoSR v1.0.0** | MIT | MIT | $\le 4 \text{ GB}$ VRAM / 8 GB RAM | Verified operational baseline; fast single-image to 3D mesh (~25s); vertex colors; chunked NeRF. | **YES (Active)** | Baseline / Phase 01C |
| **YOLOv11-seg (Ultralytics)** | AGPL-3.0 / Enterprise | AGPL-3.0 | $\le 2 \text{ GB}$ VRAM / 4 GB RAM | Ultra-fast real-time 2D object detection and instance segmentation; 80 COCO classes; lightweight. | **YES (Recommended)** | Phase 01C.2 / 01C.3 |
| **Grounding DINO** | Apache 2.0 | Apache 2.0 | $\sim 4\text{--}6 \text{ GB}$ VRAM | High-accuracy open-vocabulary object detection from text prompts; handles unfamiliar objects. | **YES (Targeted)** | Phase 01C.2 |
| **Segment Anything 2 (SAM 2)** | Apache 2.0 | Apache 2.0 | $\sim 4\text{--}8 \text{ GB}$ VRAM | SOTA promptable image/video segmentation; masks fine boundaries and thin structures; video tracking. | **YES (Lite version)** | Phase 01C.3 / 01D |
| **Florence-2 (Microsoft)** | MIT | MIT | $\sim 4 \text{ GB}$ VRAM | Unified vision foundation model for dense captioning, open-vocabulary grounding, and OCR. | **Candidate** | Phase 01C.2 |
| **DINOv2 (Meta)** | Apache 2.0 | Apache 2.0 | $\sim 2\text{--}4 \text{ GB}$ VRAM | Dense visual feature representations for cross-image feature matching and semantic correspondence. | **YES (Backbone)** | Phase 01C.4 |
| **OpenCV (`opencv-python`)** | Apache 2.0 | Apache 2.0 | CPU (Low RAM) | Essential for Laplacian blur detection, color histogram extraction, perspective transforms, video decoding. | **YES (Core)** | Phase 01C.4 |

---

## 5. Photogrammetry & Multi-View Reconstruction Candidates

| Candidate System | License | Windows Support | Hardware Requirements | Strengths & Capabilities | Limitations | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **COLMAP** | BSD | Native CLI & WSL2 | CUDA GPU recommended (4+ GB), 16+ GB RAM | Gold standard Structure-from-Motion (SfM) and Multi-View Stereo (MVS). Sparse pose estimation, dense point cloud. | Slow on large photo sets (>100 photos); requires high feature overlap. | Phase 01C.5 / 01C.6 |
| **OpenMVS** | AGPLv3 | Native Windows / WSL2 | 16 GB RAM, OpenMP CPU/GPU | High-density point cloud reconstruction, mesh surface extraction, and photo-realistic texture projection. | Mesh generation can produce non-manifold boundaries on noisy points. | Phase 01C.6 / 01C.7 |
| **AliceVision / Meshroom** | MPL-2.0 | Native Windows | CUDA GPU (4+ GB), 16 GB RAM | Comprehensive node-based photogrammetry pipeline; excellent textured mesh generation. | Large install footprint (~2 GB binaries); monolithic pipeline. | Phase 01C.6 (Alt) |
| **DUSt3R / MASt3R** | CC-BY-NC-4.0 | PyTorch CUDA | 8–16 GB VRAM | Feed-forward multi-view uncalibrated dense stereo; handles uncalibrated, unposed photo sets. | **Non-Commercial License (CC-BY-NC)** restricts commercial SaaS; heavy VRAM (>8 GB). | Deferred / Eval only |
| **VGGT (Visual Geometry Ground Truth)** | Apache 2.0 | PyTorch CUDA | 12+ GB VRAM | High-accuracy feed-forward geometry estimation. | Exceeds 4 GB local VRAM. | Cloud worker Phase 11 |

---

## 6. 3D Processing, Video & Testing Tools

| Tool / Library | License | Role in ObjectForge AI | Status |
| :--- | :--- | :--- | :--- |
| **Trimesh** | MIT | Core mesh loading, slicing, manifold verification, Ray/Triangle intersection, ray casting. | **Active & Integrated** |
| **Open3D** | MIT | Point cloud outlier filtering, normal estimation, Poisson surface reconstruction. | **Selected (Phase 01C.6)** |
| **fast_simplification** | MIT | C++ Quadric Error Decimation preserving vertex attributes. | **Active & Integrated** |
| **xatlas** | MIT | Automated UV unwrapping and parameterization for texture baking. | **Selected (Phase 01C.7)** |
| **Blender Python API (bpy)** | GPL-3.0 | Headless `.blend` export, material setup, cycles/eevee high-fidelity rendering, video turntable rendering. | **Active & Integrated** |
| **Pytest** | MIT | Backend unit, integration, property, and benchmark regression testing. | **Active & Integrated** |
| **Vitest & Playwright** | MIT | Frontend unit, component, and end-to-end browser automation testing. | **Selected (Phase 04/14)** |

---

## 7. Architectural Decisions & Selected Initial Stack

1. **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS + shadcn/ui + Three.js / React Three Fiber.
2. **Backend:** FastAPI + Pydantic v2 + SQLAlchemy 2.0 (async) + Alembic.
3. **Queue & Storage:** Redis + Celery / ARQ worker + MinIO S3 object storage + PostgreSQL 16.
4. **Local Single-Image AI Engine:** TripoSR v1.0.0 (MIT, $\le 4 \text{ GB}$ VRAM, verified CPU fallback).
5. **Local Object Recognition & Segmentation:** Lightweight YOLOv11-seg / Grounding DINO + SAM 2 (Lite).
6. **Local Photogrammetry Engine:** COLMAP (SfM camera pose estimation) + OpenMVS (dense surface reconstruction and texture projection) orchestrated via Python sub-processes.
7. **Decoupled Heavy AI Engines:** Heavy models (TRELLIS, Hunyuan3D-2) defined as remote worker plugins for future cloud instances.
