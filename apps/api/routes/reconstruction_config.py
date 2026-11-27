"""
apps/api/routes/reconstruction_config.py

Endpoints for discovering engine capabilities, execution profiles,
and calculating runtime/memory estimates for reconstruction jobs.
"""

from typing import Union
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from apps.api.db.base import get_db
from apps.api.db.models import Project
from apps.api.core.dependencies import verify_project_access
from apps.worker.resources import get_system_telemetry
from apps.api.schemas.reconstruction_config import (
    CapabilitiesResponse,
    ProfileInfo,
    JobEstimateRequest,
    JobEstimateResponse,
)

router = APIRouter(tags=["Reconstruction Configuration"])


@router.get("/reconstruction/profiles", response_model=CapabilitiesResponse)
def get_capabilities_and_profiles():
    """
    Returns hardware capabilities, CUDA status, and available execution profiles.
    Adheres strictly to AGENTS.md Rule 6: Hardware Safety & Honest Device Reporting.
    """
    telemetry = get_system_telemetry()
    gpu = telemetry.get("gpu", {})
    cuda_available = gpu.get("available", False)
    vram_mb = gpu.get("total_vram_mb", 0.0)

    profiles = [
        ProfileInfo(
            name="FAST_LOW_VRAM",
            description="Rapid geometry reconstruction optimized for consumer hardware (<=4 GB VRAM) or CPU.",
            recommended_for="Turntables, quick prototypes, single images",
            vram_budget_mb=3500,
        ),
        ProfileInfo(
            name="BALANCED",
            description="Optimal balance of geometric fidelity, quadric decimation, and texture clarity.",
            recommended_for="Standard multi-view photo sets, video recordings",
            vram_budget_mb=6000,
        ),
        ProfileInfo(
            name="HIGH_QUALITY",
            description="Maximum resolution mesh with full tangent PBR textures and 5-tier LOD hierarchy.",
            recommended_for="Production digital twins and archival assets",
            vram_budget_mb=12000,
        ),
        ProfileInfo(
            name="CPU_FALLBACK",
            description="Pure CPU execution path with chunked memory management and zero GPU dependency.",
            recommended_for="Headless servers, CI/CD, and non-CUDA environments",
            vram_budget_mb=0,
        ),
    ]

    return CapabilitiesResponse(
        compute_device="cuda" if cuda_available else "cpu",
        cuda_available=cuda_available,
        vram_mb=vram_mb,
        cpu_cores=telemetry.get("cpu", {}).get("logical_cores", 4),
        ram_gb=telemetry.get("memory", {}).get("total_gb", 8.0),
        supported_modes=[
            "single_image",
            "photogrammetry",
            "video",
            "hybrid",
            "optimized_asset",
        ],
        profiles=profiles,
    )


@router.post("/projects/{project_id}/jobs/estimate", response_model=JobEstimateResponse)
def estimate_job_requirements(
    project_id: Union[str, UUID],
    request: JobEstimateRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Computes expected execution duration, memory consumption, and consent requirements.
    """
    telemetry = get_system_telemetry()
    gpu = telemetry.get("gpu", {})
    is_cpu = not gpu.get("available", False)
    total_vram_mb = gpu.get("total_vram_mb", 0.0)

    effective_mode = request.mode or request.engine_mode or "photogrammetry"
    effective_profile = (request.profile or request.quality_profile or "BALANCED").upper()
    evidence_count = len(request.evidence_ids) if (request.evidence_ids and len(request.evidence_ids) > 0) else request.evidence_count

    mode_multipliers = {
        "single_image": 30,
        "photogrammetry": max(45, evidence_count * 3),
        "video": 60,
        "hybrid": 75,
        "optimized_asset": 25,
    }

    base_duration = mode_multipliers.get(effective_mode, 45)
    # CPU takes approximately 1.5x longer
    duration = int(base_duration * (1.5 if is_cpu else 1.0))

    ram_mb = 2048 + (evidence_count * 50)
    vram_mb = 0 if is_cpu else min(2500, int(total_vram_mb * 0.7))

    consent_required = effective_mode in ("hybrid", "hybrid_ai")
    hardware_warning = None
    if is_cpu and effective_profile in ("HIGH_QUALITY", "ULTRA"):
        hardware_warning = "High quality profile requested on CPU engine; processing may be memory-intensive."
    elif not is_cpu and total_vram_mb <= 4096:
        hardware_warning = f"Consumer GPU detected with {int(total_vram_mb)} MB VRAM. Memory will be managed with chunked batches."

    recommended_prof = "CPU_FALLBACK" if is_cpu else ("FAST_LOW_VRAM" if total_vram_mb <= 4096 else "BALANCED")

    return JobEstimateResponse(
        mode=effective_mode,
        estimated_duration_seconds=duration,
        estimated_seconds=duration,
        estimated_ram_mb=ram_mb,
        estimated_vram_mb=vram_mb,
        estimated_vram_gb=round(vram_mb / 1024.0, 1),
        recommended_profile=recommended_prof,
        recommended_hardware="CUDA GPU" if not is_cpu else "Multi-Core CPU",
        consent_required=consent_required,
        hardware_warning=hardware_warning,
    )
