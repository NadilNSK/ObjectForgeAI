# ObjectForge AI — Phase 02 Engineering Plan
## Full-Stack Web Application Infrastructure: FastAPI Gateway, Celery Workers, PostgreSQL, Redis, MinIO, and Next.js Frontend

---

## 1. Executive Summary & Architecture Blueprint

**Phase 02** establishes the production-grade, distributed, full-stack application layer for ObjectForge AI.
The infrastructure consists of:
1. **Container Fabric (`docker-compose.yml`):**
   - **PostgreSQL 16:** Relational persistence for users, projects, evidence records, reconstruction jobs, assets, and provenance.
   - **Redis 7:** Message broker for Celery and high-speed cache for job progress / telemetry.
   - **MinIO:** S3-compatible high-throughput distributed object storage for multi-view images, video streams, point clouds, textures, and 3D assets.
   - **FastAPI Backend (`apps/api`):** Async gateway orchestrating authentication, file uploads, job submission, and streaming status.
   - **Celery Worker (`apps/worker`):** Decoupled Python execution fabric with configurable CPU and GPU concurrency and resource throttling.
   - **Next.js 14+ Frontend (`apps/web`):** Modern TypeScript web application with Tailwind CSS, shadcn/ui, API communication, and interactive dashboard.

```mermaid
flowchart LR
    Browser["Next.js Web Client\n(Port 3000)"] <-->|REST & SSE/WS| Gateway["FastAPI Gateway\n(Port 8000)"]
    Gateway <-->|Auth & Metadata| Postgres[("PostgreSQL 16\n(Port 5432)")]
    Gateway <-->|Task Dispatch| RedisBroker[("Redis Broker\n(Port 6379)")]
    Gateway <-->|Presigned Uploads| MinIOStorage[("MinIO S3\n(Port 9000)")]
    Worker["Celery Worker\n(CPU/GPU Isolated)"] <-->|Job Queue| RedisBroker
    Worker <-->|Pull Evidence / Store Assets| MinIOStorage
    Worker -->|Update Status & Metrics| Postgres
```

---

## 2. Directory Layout & Organization

```
ObjectForgeAI/
├── apps/
│   ├── api/                     # FastAPI backend application
│   │   ├── core/                # Config, security, logging, telemetry
│   │   ├── db/                  # SQLAlchemy models, session, engine
│   │   ├── routes/              # Health, auth, projects, evidence, jobs, assets
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   ├── services/            # Storage, auth, project, queue adapters
│   │   └── main.py              # Application entry point
│   ├── worker/                  # Celery worker process
│   │   ├── celery_app.py        # Celery application & config
│   │   ├── tasks/               # Reconstruction, optimization, ping tasks
│   │   └── resources.py         # Hardware resource profiler (CPU/CUDA)
│   └── web/                     # Next.js 14+ TypeScript web application
│       ├── src/
│       │   ├── app/             # App router pages (dashboard, auth, project)
│       │   ├── components/      # UI components & 3D viewport canvas
│       │   └── lib/             # API client, auth session, types
│       ├── package.json
│       ├── tsconfig.json
│       └── next.config.mjs
├── migrations/                  # Alembic database migrations
├── docker-compose.yml           # Multi-container orchestration
├── Dockerfile.api               # FastAPI container specification
├── Dockerfile.worker            # Worker container specification
├── .env.example                 # Standardized environment definition
└── docs/                        # Architectural documentation
```

---

## 3. Database Schema Specification (SQLAlchemy + Alembic)

1. **`users`:** `id` (UUID), `email` (unique index), `hashed_password`, `full_name`, `is_active`, `is_superuser`, `created_at`, `updated_at`.
2. **`projects`:** `id` (UUID), `user_id` (FK `users.id`), `name`, `description`, `settings_json`, `created_at`, `updated_at`.
3. **`evidence_files`:** `id` (UUID), `project_id` (FK `projects.id`), `filename`, `file_type` (image/video/archive), `storage_path`, `file_size_bytes`, `metadata_json`, `created_at`.
4. **`reconstruction_jobs`:** `id` (UUID), `project_id` (FK `projects.id`), `status` (PENDING, PROCESSING, COMPLETED, FAILED), `mode` (single_image_ai, multiview_photogrammetry, video_to_3d, hybrid_ai, optimized_asset), `config_json`, `telemetry_json`, `error_message`, `created_at`, `updated_at`.
5. **`assets`:** `id` (UUID), `job_id` (FK `reconstruction_jobs.id`), `project_id` (FK `projects.id`), `format` (GLB, OBJ, PLY, BLEND), `storage_path`, `vertex_count`, `face_count`, `file_size_bytes`, `lod_level` (0-4), `is_primary`, `created_at`.
6. **`provenance_records`:** `id` (UUID), `asset_id` (FK `assets.id`), `observed_ratio`, `ai_estimated_ratio`, `provenance_metadata_json`, `created_at`.

---

## 4. Work Breakdown & Step-by-Step Milestones

- **Step 1:** Audit Phase 01G accuracy limitations and finalize plan (`docs/PHASE_01G_LIMITATIONS_AUDIT.md`).
- **Step 2:** Configure Docker Compose & environment settings (`docker-compose.yml`, `.env.example`, `.env`, `apps/api/core/config.py`).
- **Step 3:** Implement SQLAlchemy models (`apps/api/db/models.py`) and initialize Alembic migrations.
- **Step 4:** Implement security & auth service (`apps/api/core/security.py`, `apps/api/services/auth_service.py`) with project isolation.
- **Step 5:** Implement S3/MinIO storage service (`apps/api/services/storage_service.py`) with local fallback.
- **Step 6:** Implement Celery worker & task queue (`apps/worker/celery_app.py`, `apps/worker/tasks/`).
- **Step 7:** Implement FastAPI endpoints (`/api/health`, `/api/v1/auth`, `/api/v1/projects`, `/api/v1/evidence`, `/api/v1/jobs`).
- **Step 8:** Scaffold Next.js frontend foundation (`apps/web/`).
- **Step 9:** Execute smoke tests, automated test suite (183 + new Phase 02 tests).
- **Step 10:** Document Phase 02 acceptance report.
