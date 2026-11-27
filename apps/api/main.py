"""
apps/api/main.py

Main FastAPI application entry point for ObjectForge AI.
Assembles middleware, routes, database lifespan events, and CORS.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.core.config import settings
from apps.api.services.storage_service import storage_service
from apps.api.routes import (
    health,
    auth,
    projects,
    evidence,
    evidence_analysis,
    vision,
    segmentation,
    reconstruction_config,
    jobs,
    assets,
    exports,
    telemetry,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application startup and shutdown lifecycle handler.
    Initializes storage buckets and validates backing service configurations.
    """
    # Ensure S3 storage buckets exist
    try:
        storage_service.ensure_buckets()
    except Exception as exc:
        print(f"[Lifespan Warning] Could not verify S3 buckets on startup: {exc}")

    yield
    # Cleanup on shutdown if needed


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Intelligent Object-Aware Multimodal 3D Reconstruction and Asset Generation Gateway",
    version="0.2.0",
    lifespan=lifespan,
)

# CORS Middleware
origins = settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix="/api")
app.include_router(health.router)  # Also expose directly at /health
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(projects.router, prefix=settings.API_V1_PREFIX)
app.include_router(evidence_analysis.router, prefix=settings.API_V1_PREFIX)
app.include_router(evidence.router, prefix=settings.API_V1_PREFIX)
app.include_router(vision.router, prefix=settings.API_V1_PREFIX)
app.include_router(segmentation.router, prefix=settings.API_V1_PREFIX)
app.include_router(reconstruction_config.router, prefix=settings.API_V1_PREFIX)
app.include_router(jobs.router, prefix=settings.API_V1_PREFIX)
app.include_router(assets.router, prefix=settings.API_V1_PREFIX)
app.include_router(exports.router, prefix=settings.API_V1_PREFIX)
app.include_router(telemetry.router, prefix=settings.API_V1_PREFIX)
app.include_router(telemetry.router)  # Also expose /metrics directly at root


@app.get("/")
def root():
    return {
        "app": settings.PROJECT_NAME,
        "version": "0.2.0",
        "docs_url": "/docs",
        "health_url": "/api/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("apps.api.main:app", host="0.0.0.0", port=8000, reload=True)
