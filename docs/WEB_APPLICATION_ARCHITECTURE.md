# ObjectForge AI — Web Application Architecture Specification
## Full-Stack Monorepo Architecture, Asynchronous Job Pipeline, and Service Decoupling

**Document Version:** 1.0.0  
**Phase:** Phase 01C.1  
**Date:** 2026-11-26  
**Auditor:** Lead Systems Architect & Full-Stack Engineering Team  

---

## 1. System Overview & Context

ObjectForge AI follows a modern, decoupled full-stack architecture designed for high scalability, fault tolerance, and flexible compute deployment across local and cloud environments:

```mermaid
flowchart TD
    subgraph Client Tier ["Client Tier (Browser / Mobile PWA)"]
        UI["Next.js 15 App Router (React 19, TypeScript)"]
        Canvas["Three.js / React Three Fiber 3D Viewport"]
        Store["Zustand Client State + TanStack Query"]
    end

    subgraph Edge ["Edge & Gateway Tier"]
        LB["Nginx / Cloudflare Reverse Proxy & SSL"]
    end

    subgraph Service Tier ["Service Tier (FastAPI Async)"]
        API["FastAPI Orchestration Gateway"]
        Auth["JWT / OAuth2 Auth Service"]
        PManager["Project & Evidence Manager"]
        RecRouter["Reconstruction Router & Planner"]
    end

    subgraph Async Compute ["Compute & Queue Tier (Redis + Workers)"]
        Queue["Redis Task Queue & Pub/Sub"]
        Worker1["Local Worker (TripoSR / YOLO / Blender)"]
        Worker2["Photogrammetry Worker (COLMAP / OpenMVS)"]
        Worker3["Remote GPU Worker (Cloud VRAM Scaler)"]
    end

    subgraph Storage Tier ["Persistent Data Tier"]
        DB[("PostgreSQL 16 (Relational Metadata)")]
        S3[("MinIO / AWS S3 (GLB Meshes, Raw Images, Blend Files)")]
    end

    Client Tier -->|HTTPS / WSS| Edge
    Edge --> Service Tier
    Service Tier -->|Query / Mutate| DB
    Service Tier -->|Pre-signed URLs / Assets| S3
    Service Tier -->|Enqueue Jobs / Publish Events| Queue
    Queue -->|Consume Tasks| Async Compute
    Async Compute -->|Read Evidence & Write Models| S3
    Async Compute -->|Update Status & Metrics| DB
    Async Compute -->|Progress Events| Queue
    Queue -.->|WebSocket Notifications| Service Tier
    Service Tier -.->|Live Progress Stream| Client Tier
```

---

## 2. Monorepo Structure & Organization

The repository is structured to cleanly separate user-facing presentation, API orchestration, compute engines, shared contracts, and infrastructure:

```
ObjectForgeAI/
├── apps/
│   ├── web/                    # Next.js 15 frontend application
│   │   ├── src/
│   │   │   ├── app/            # App Router pages (public, auth, dashboard)
│   │   │   ├── components/     # UI components (shadcn/ui, 3d viewport)
│   │   │   ├── hooks/          # React hooks (useReconstruction, useOrbitControls)
│   │   │   └── lib/            # API client, Three.js loaders, utils
│   │   ├── package.json
│   │   └── tsconfig.json
│   ├── api/                    # FastAPI backend REST & WebSocket service
│   │   ├── src/
│   │   │   ├── routers/        # API route handlers (auth, projects, evidence, jobs)
│   │   │   ├── services/       # Business logic & domain services
│   │   │   └── main.py         # Application entrypoint
│   │   └── requirements.txt
│   └── worker/                 # Background task execution worker
│       ├── src/
│       │   ├── tasks/          # Celery/ARQ task definitions
│       │   └── worker.py       # Worker process supervisor
│       └── requirements.txt
├── packages/
│   ├── contracts/              # Versioned typed Pydantic models & interfaces
│   │   ├── enums.py            # Modalities, formats, modes, profiles
│   │   ├── models.py           # 18 Pydantic v2 data contracts
│   │   ├── interfaces.py       # 16 Abstract base engine interfaces
│   │   └── schema_export.py    # JSON Schema generator for TypeScript
│   └── shared/                 # Shared utilities
│       ├── geometry_utils.py   # Bounding boxes, manifold checks, topology
│       └── image_utils.py      # Sharpness, EXIF, color analysis
├── engines/                    # Concrete engine implementations
│   ├── triposr/                # TripoSR AI engine adapter
│   ├── recognition/            # Object detection & category recognition
│   ├── segmentation/           # Background separation & alpha matting
│   ├── photogrammetry/         # COLMAP & OpenMVS adapters
│   └── mesh_optimizer.py       # Decimation & topology cleaning
├── infrastructure/
│   ├── docker/                 # Container Dockerfiles & docker-compose.yml
│   ├── database/               # Alembic database migrations
│   └── storage/                # MinIO bucket policies & setup
├── datasets/                   # Sample inputs & user evidence
├── artifacts/                  # Generated assets & diagnostics
├── models/                     # Pretrained neural checkpoints (gitignored)
├── scripts/                    # Automation & diagnostic CLI tools
├── tests/                      # Automated unit, property, and integration tests
└── docs/                       # Specifications, ADRs, and reports
```

---

## 3. Database Schema Design (PostgreSQL)

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : owns
    PROJECTS ||--o{ EVIDENCE_COLLECTIONS : contains
    EVIDENCE_COLLECTIONS ||--o{ EVIDENCE_ITEMS : holds
    EVIDENCE_ITEMS ||--o{ OBJECT_DETECTIONS : discovers
    PROJECTS ||--o{ RECONSTRUCTION_JOBS : triggers
    RECONSTRUCTION_JOBS ||--o{ RECONSTRUCTION_ASSETS : generates

    USERS {
        uuid id PK
        string email UK
        string hashed_password
        string role
        timestamp created_at
    }

    PROJECTS {
        uuid id PK
        uuid user_id FK
        string title
        string status
        string target_object_label
        timestamp created_at
    }

    EVIDENCE_ITEMS {
        uuid id PK
        uuid collection_id FK
        string storage_uri
        string format
        string modality
        int width
        int height
        int file_size_bytes
        string checksum_sha256
        jsonb exif_metadata
        boolean is_primary_reference
    }

    OBJECT_DETECTIONS {
        uuid id PK
        uuid evidence_id FK
        string label
        string category
        float confidence
        float bbox_ymin
        float bbox_xmin
        float bbox_ymax
        float bbox_xmax
        boolean is_target
        boolean is_user_confirmed
    }

    RECONSTRUCTION_JOBS {
        uuid id PK
        uuid project_id FK
        string mode
        string quality_profile
        string engine_used
        string status
        float progress_percent
        int vertex_count
        int face_count
        boolean is_watertight
        float execution_time_seconds
        jsonb metrics
        jsonb provenance
        timestamp created_at
        timestamp completed_at
    }

    RECONSTRUCTION_ASSETS {
        uuid id PK
        uuid job_id FK
        string format
        string storage_uri
        int file_size_bytes
        boolean is_primary
    }
```

---

## 4. API Endpoints Specification

### Authentication & User
- `POST /api/v1/auth/register`: Create new user account.
- `POST /api/v1/auth/login`: Authenticate and issue JWT bearer token.
- `GET /api/v1/auth/me`: Get current authenticated user profile.

### Projects
- `GET /api/v1/projects`: List user projects with pagination and search.
- `POST /api/v1/projects`: Initialize a new reconstruction project.
- `GET /api/v1/projects/{id}`: Get project details, evidence, and job history.
- `PATCH /api/v1/projects/{id}`: Update project title, tags, or settings.
- `DELETE /api/v1/projects/{id}`: Soft-delete project and archive assets.

### Evidence & Recognition
- `POST /api/v1/projects/{id}/evidence`: Upload image or video evidence (multipart).
- `GET /api/v1/projects/{id}/evidence`: List all evidence items in collection.
- `POST /api/v1/projects/{id}/recognize`: Trigger automated 2D object detection on primary view.
- `POST /api/v1/projects/{id}/target`: Confirm target object and trigger deep structural analysis.
- `GET /api/v1/projects/{id}/guidance`: Retrieve personalized capture guidance and missing viewpoints.

### Reconstruction Jobs
- `POST /api/v1/projects/{id}/reconstruct`: Enqueue a 3D reconstruction job with specified mode and quality.
- `GET /api/v1/jobs/{id}`: Get job progress, status, metrics, and error logs.
- `GET /api/v1/jobs/{id}/stream`: WebSocket or SSE endpoint for real-time progress streaming.
- `POST /api/v1/jobs/{id}/cancel`: Cancel an active job.

### Assets & Exports
- `GET /api/v1/jobs/{id}/assets`: List generated 3D assets (GLB, OBJ, BLEND).
- `GET /api/v1/assets/{id}/download`: Generate pre-signed S3 download URL.
- `POST /api/v1/jobs/{id}/export`: Request conversion to secondary format (FBX, STL, USDZ).
