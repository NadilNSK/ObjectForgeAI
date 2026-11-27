"""
apps/api/routes/jobs.py

Reconstruction job dispatch, lifecycle monitoring, cancellation, and real-time SSE progress streaming.
Connects FastAPI to Celery background task queues with strict hybrid consent enforcement.
"""

import json
import asyncio
from typing import List, Union
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from apps.api.db.base import get_db
from apps.api.db.models import Project, ReconstructionJob
from apps.api.core.dependencies import verify_project_access
from apps.api.schemas.job import (
    JobSubmitRequest,
    JobStatusResponse,
    JobCancelResponse,
    JobEvent,
)
from apps.worker.celery_app import celery_app
from apps.worker.tasks.reconstruction import run_reconstruction_pipeline

router = APIRouter(prefix="/projects/{project_id}/jobs", tags=["Reconstruction Jobs"])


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
    """
    proj_id_str = str(project_id)

    # Hybrid consent check (AGENTS.md Rule 4 & Rule 10)
    if request.mode in ("hybrid", "hybrid_ai"):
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

    job = ReconstructionJob(
        project_id=proj_id_str,
        status="pending",
        mode=request.mode,
        progress_pct=0.0,
        current_stage="queued",
        config_json=job_config,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Enqueue task in Celery
    try:
        task = run_reconstruction_pipeline.delay(
            job_id=str(job.id),
            project_id=proj_id_str,
            mode=request.mode,
            config=job_config,
        )
        job.telemetry_json = {"celery_task_id": task.id}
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
    Server-Sent Events (SSE) streaming endpoint reporting live progress and stage transitions.
    """
    proj_id_str = str(project_id)
    job_id_str = str(job_id)

    async def event_generator():
        last_progress = -1.0
        last_stage = None
        while True:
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

            if job.progress_pct != last_progress or job.current_stage != last_stage:
                event_data = {
                    "job_id": str(job.id),
                    "status": job.status,
                    "progress_pct": job.progress_pct,
                    "current_stage": job.current_stage,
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
