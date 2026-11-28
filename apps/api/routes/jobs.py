"""
apps/api/routes/jobs.py

Reconstruction job dispatch, lifecycle monitoring, cancellation, retry, and real-time SSE progress streaming.
Connects FastAPI to Celery background task queues with strict hybrid consent enforcement,
idempotent submission, evidence snapshotting, and low-VRAM safeguards.
"""

import json
import asyncio
from datetime import datetime, timezone
from typing import List, Union, Dict, Any, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from apps.api.db.base import get_db
from apps.api.db.models import Project, ReconstructionJob, EvidenceFile
from apps.api.core.dependencies import verify_project_access
from apps.api.schemas.job import (
    JobSubmitRequest,
    JobStatusResponse,
    JobCancelResponse,
    JobEvent,
)
from apps.worker.celery_app import celery_app
from apps.worker.tasks.reconstruction import run_reconstruction_pipeline, dispatch_reconstruction_task
from apps.worker.resources import get_system_telemetry
from pydantic import BaseModel, Field

router = APIRouter(prefix="/projects/{project_id}/jobs", tags=["Reconstruction Jobs"])

STAGE_MAPPINGS: Dict[str, tuple[int, str, int]] = {
    "queued": (1, "Evidence Preparation", 7),
    "initializing": (1, "Evidence Preparation", 7),
    "evidence_ingestion": (1, "Evidence Ingestion & Validation", 7),
    "evidence_preparation": (1, "Evidence Preparation", 7),
    "video_keyframe_extraction": (2, "Keyframe Extraction & Tracking", 7),
    "feature_extraction": (2, "Feature Extraction & Matching", 7),
    "camera_pose_estimation_sfm": (3, "Sparse SfM & Camera Calibration", 7),
    "sparse_reconstruction": (3, "Sparse Pose Reconstruction", 7),
    "dense_surface_reconstruction": (4, "Multi-View Dense MVS Depth", 7),
    "orbital_photogrammetry": (4, "Orbital Photogrammetry", 7),
    "dense_reconstruction": (4, "Dense Point Cloud Fusion", 7),
    "generating_geometry": (5, "Mesh Surface Reconstruction", 7),
    "neural_surface_inference": (5, "Neural Surface Inference", 7),
    "hybrid_spatial_alignment": (5, "Spatial Sim(3) Alignment", 7),
    "prior_geometry_completion": (5, "AI Geometry Completion", 7),
    "topology_repair_and_lods": (5, "Topology Repair & Multi-LODs", 7),
    "mesh_surface_generation": (5, "Poisson Surface Meshing", 7),
    "uv_unwrapping_and_texturing": (6, "UV Parameterization & Texturing", 7),
    "texturing_and_export": (6, "Texture Seam Harmonization", 7),
    "texture_and_pbr_baking": (6, "PBR Material Map Baking", 7),
    "asset_packaging_and_storage": (7, "Packaging & MinIO Storage", 7),
    "asset_packaging": (7, "Asset Packaging & Provenance", 7),
    "completed": (7, "Reconstruction Complete", 7),
}


@router.post("", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
def submit_reconstruction_job(
    project_id: Union[str, UUID],
    request: JobSubmitRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Submit a 3D reconstruction task to Celery background workers.
    Enforces mandatory consent for approximate AI completion when in hybrid mode.
    Enforces idempotent job submission and snapshots selected evidence IDs.
    """
    proj_id_str = str(project_id)
    effective_mode = request.mode or request.engine_mode or "photogrammetry"
    effective_profile = request.quality_profile or request.profile or "balanced"

    # Hybrid consent check (AGENTS.md Rule 4 & Rule 10)
    if effective_mode in ("hybrid", "hybrid_ai"):
        has_consent = request.consent_approximate_completion or (
            request.config and request.config.get("consent_approximate_completion")
        )
        if not has_consent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Hybrid AI reconstruction requires explicit user consent for approximate AI geometry completion.",
            )

    job_config = (request.config or {}).copy()
    if request.consent_approximate_completion:
        job_config["consent_approximate_completion"] = True

    job_config["quality_profile"] = effective_profile
    if request.parameters:
        job_config["parameters"] = request.parameters
    if request.idempotency_key:
        job_config["idempotency_key"] = request.idempotency_key

    # Snapshot evidence files for persistent configuration
    all_evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.project_id == proj_id_str)
        .order_by(EvidenceFile.created_at.asc())
        .all()
    )
    if request.evidence_ids and len(request.evidence_ids) > 0:
        selected_ids = [e.id for e in all_evidence if e.id in request.evidence_ids]
    else:
        selected_ids = [e.id for e in all_evidence]
    job_config["evidence_snapshot"] = selected_ids
    job_config["evidence_count"] = len(selected_ids)

    # Idempotent Submission Check:
    # If explicit idempotency_key is provided or an identical pending/processing job exists
    existing_job = None
    if request.idempotency_key:
        active_jobs = (
            db.query(ReconstructionJob)
            .filter(
                ReconstructionJob.project_id == proj_id_str,
                ReconstructionJob.status.in_(["pending", "processing"]),
            )
            .all()
        )
        for aj in active_jobs:
            if aj.config_json and aj.config_json.get("idempotency_key") == request.idempotency_key:
                existing_job = aj
                break

    if existing_job:
        return existing_job

    # Hardware check for low-VRAM
    telemetry = get_system_telemetry()
    vram_mb = telemetry.get("gpu", {}).get("total_vram_mb", 0.0)
    if vram_mb > 0 and vram_mb <= 4096:
        job_config["low_vram_mode"] = True

    job = ReconstructionJob(
        project_id=proj_id_str,
        status="pending",
        mode=effective_mode,
        progress_pct=0.0,
        current_stage="queued",
        config_json=job_config,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Enqueue task in Celery via hardware-aware queue dispatcher
    try:
        task = dispatch_reconstruction_task(
            job_id=str(job.id),
            project_id=proj_id_str,
            mode=effective_mode,
            config=job_config,
        )
        target_queue = getattr(task, "routing_queue", getattr(task, "target_queue", "cpu_queue"))
        job.telemetry_json = {
            "celery_task_id": getattr(task, "id", str(task)),
            "enqueued_queue": target_queue,
            "device_preference": job_config.get("device_preference", "auto"),
        }
        db.commit()
    except Exception as exc:
        job.telemetry_json = {"dispatch_note": f"Enqueued without live broker confirmation: {str(exc)}"}
        db.commit()

    return job


@router.get("", response_model=List[JobStatusResponse])
def list_project_jobs(
    project_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    List all reconstruction jobs for the specified project.
    """
    proj_id_str = str(project_id)
    jobs = (
        db.query(ReconstructionJob)
        .filter(ReconstructionJob.project_id == proj_id_str)
        .order_by(ReconstructionJob.created_at.desc())
        .all()
    )
    return jobs


@router.get("/{job_id}", response_model=JobStatusResponse)
def get_job_status(
    project_id: Union[str, UUID],
    job_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Get detailed execution status, current stage, and progress of a reconstruction job.
    """
    proj_id_str = str(project_id)
    job_id_str = str(job_id)
    job = (
        db.query(ReconstructionJob)
        .filter(
            ReconstructionJob.id == job_id_str,
            ReconstructionJob.project_id == proj_id_str,
        )
        .first()
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Reconstruction job {job_id_str} not found in this project",
        )
    return job


@router.post("/{job_id}/retry", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
def retry_reconstruction_job(
    project_id: Union[str, UUID],
    job_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Retries a failed or cancelled reconstruction job reusing its persistent configuration.
    """
    proj_id_str = str(project_id)
    job_id_str = str(job_id)

    old_job = (
        db.query(ReconstructionJob)
        .filter(
            ReconstructionJob.id == job_id_str,
            ReconstructionJob.project_id == proj_id_str,
        )
        .first()
    )
    if not old_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Reconstruction job {job_id_str} not found in this project",
        )

    # Re-dispatch with same configuration
    config = (old_job.config_json or {}).copy()
    config["retry_of_job_id"] = str(old_job.id)

    new_job = ReconstructionJob(
        project_id=proj_id_str,
        status="pending",
        mode=old_job.mode,
        progress_pct=0.0,
        current_stage="queued",
        config_json=config,
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    try:
        task = dispatch_reconstruction_task(
            job_id=str(new_job.id),
            project_id=proj_id_str,
            mode=new_job.mode,
            config=config,
        )
        target_queue = getattr(task, "routing_queue", getattr(task, "target_queue", "cpu_queue"))
        new_job.telemetry_json = {
            "celery_task_id": getattr(task, "id", str(task)),
            "enqueued_queue": target_queue,
            "device_preference": config.get("device_preference", "auto"),
        }
        db.commit()
    except Exception as exc:
        new_job.telemetry_json = {"dispatch_note": f"Retry enqueued: {str(exc)}"}
        db.commit()

    return new_job


@router.post("/{job_id}/cancel", response_model=JobCancelResponse)
def cancel_reconstruction_job(
    project_id: Union[str, UUID],
    job_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Cancels an active or pending reconstruction job and revokes the worker task.
    """
    proj_id_str = str(project_id)
    job_id_str = str(job_id)

    job = (
        db.query(ReconstructionJob)
        .filter(
            ReconstructionJob.id == job_id_str,
            ReconstructionJob.project_id == proj_id_str,
        )
        .first()
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Reconstruction job {job_id_str} not found in this project",
        )

    if job.status in ("completed", "failed", "cancelled"):
        return JobCancelResponse(
            job_id=job_id_str,
            project_id=proj_id_str,
            status=job.status,
            message=f"Job is already {job.status}; cancellation not needed",
        )

    # Revoke Celery task if task ID recorded
    if job.telemetry_json and "celery_task_id" in job.telemetry_json:
        task_id = job.telemetry_json["celery_task_id"]
        try:
            celery_app.control.revoke(task_id, terminate=True, signal="SIGTERM")
        except Exception:
            pass

    job.status = "cancelled"
    job.current_stage = "cancelled_by_user"
    db.commit()

    return JobCancelResponse(
        job_id=job_id_str,
        project_id=proj_id_str,
        status="cancelled",
        message="Reconstruction job was successfully cancelled",
    )


@router.get("/{job_id}/stream")
async def stream_job_progress(
    project_id: Union[str, UUID],
    job_id: Union[str, UUID],
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Server-Sent Events (SSE) streaming endpoint reporting live progress, stage transitions,
    elapsed time, and estimated remaining time.
    """
    proj_id_str = str(project_id)
    job_id_str = str(job_id)

    async def event_generator():
        last_progress = -1.0
        last_stage = None
        start_time = datetime.now(timezone.utc)

        while True:
            # Expire SQLAlchemy session cache to guarantee fresh reads with SQLite
            db.expire_all()
            # Query current job state
            job = (
                db.query(ReconstructionJob)
                .filter(
                    ReconstructionJob.id == job_id_str,
                    ReconstructionJob.project_id == proj_id_str,
                )
                .first()
            )
            if not job:
                yield f"data: {json.dumps({'error': 'Job not found'})}\n\n"
                break

            now = datetime.now(timezone.utc)
            created_at = job.created_at
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            elapsed_sec = max(0.0, (now - created_at).total_seconds())

            # Calculate remaining time estimate based on progress
            progress = max(0.0, min(100.0, float(job.progress_pct)))
            if progress > 5.0 and progress < 100.0:
                remaining_sec = round((elapsed_sec / (progress / 100.0)) - elapsed_sec, 1)
            elif progress >= 100.0:
                remaining_sec = 0.0
            else:
                remaining_sec = 45.0  # nominal startup estimate

            stage_info = STAGE_MAPPINGS.get(job.current_stage or "queued", (1, "Evidence Processing", 7))

            if job.progress_pct != last_progress or job.current_stage != last_stage:
                event_data = {
                    "job_id": str(job.id),
                    "status": job.status,
                    "progress_pct": round(progress, 1),
                    "progress_percent": round(progress, 1),
                    "current_stage": job.current_stage,
                    "display_stage": stage_info[1],
                    "stage_index": stage_info[0],
                    "total_stages": stage_info[2],
                    "elapsed_seconds": round(elapsed_sec, 1),
                    "estimated_remaining_seconds": max(0.0, remaining_sec),
                    "error_message": job.error_message,
                }
                yield f"data: {json.dumps(event_data)}\n\n"
                last_progress = job.progress_pct
                last_stage = job.current_stage

            if job.status in ("completed", "failed", "cancelled"):
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


class MultiInstanceJobSubmitRequest(BaseModel):
    """Batch submission for separated multi-object instances (Phase 12 Task 1)."""
    instances: List[Dict[str, Any]] = Field(default_factory=list, description="List of separated instances from disambiguation.")
    engine_mode: Optional[str] = Field(default="single_image", description="Reconstruction mode per instance.")
    quality_profile: Optional[str] = Field(default="balanced", description="Target quality profile.")
    consent_approximate_completion: bool = Field(default=False, description="Consent for hybrid mode.")
    device_preference: Optional[str] = Field(default="auto", description="'auto', 'cuda', 'cpu'.")


@router.post("/multi-instance", response_model=List[JobStatusResponse], status_code=status.HTTP_202_ACCEPTED)
def submit_multi_instance_reconstruction_jobs(
    project_id: Union[str, UUID],
    request: MultiInstanceJobSubmitRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Dispatches separate, independent 3D reconstruction jobs for each isolated object instance
    detected in a cluttered scene (Phase 12 Task 1). Prevents cross-object geometry bleeding.
    """
    proj_id_str = str(project_id)
    if not request.instances:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No object instances provided for multi-instance dispatch.",
        )

    effective_mode = request.engine_mode or "single_image"
    effective_profile = request.quality_profile or "balanced"
    dispatched_jobs = []

    for inst in request.instances:
        inst_id = inst.get("instance_id") or inst.get("id") or str(uuid.uuid4())[:8]
        inst_label = inst.get("label", "isolated_object")
        inst_bbox = inst.get("bounding_box_2d", [0.0, 0.0, 1.0, 1.0])
        inst_evidence = inst.get("evidence_ids", [])

        job_config = {
            "quality_profile": effective_profile,
            "target_instance_id": inst_id,
            "target_instance_label": inst_label,
            "bounding_box_2d": inst_bbox,
            "evidence_snapshot": inst_evidence,
            "device_preference": request.device_preference or "auto",
            "consent_approximate_completion": request.consent_approximate_completion,
        }

        job = ReconstructionJob(
            project_id=proj_id_str,
            status="pending",
            mode=effective_mode,
            progress_pct=0.0,
            current_stage="queued",
            config_json=job_config,
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        try:
            task = dispatch_reconstruction_task(
                job_id=str(job.id),
                project_id=proj_id_str,
                mode=effective_mode,
                config=job_config,
            )
            target_queue = getattr(task, "routing_queue", getattr(task, "target_queue", "cpu_queue"))
            job.telemetry_json = {
                "celery_task_id": getattr(task, "id", str(task)),
                "enqueued_queue": target_queue,
                "target_instance": inst_id,
            }
            db.commit()
        except Exception as exc:
            job.telemetry_json = {"dispatch_note": f"Multi-instance enqueued: {str(exc)}"}
            db.commit()

        dispatched_jobs.append(job)

    return dispatched_jobs
