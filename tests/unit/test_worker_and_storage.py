"""
tests/unit/test_worker_and_storage.py

Unit tests for MinIO/storage service, worker hardware telemetry,
honest device reporting, and Celery task execution.
"""

import io
import uuid
import pytest
from apps.worker.resources import detect_cuda_device, get_system_telemetry
from apps.worker.tasks.ping import ping_task
from apps.worker.tasks.reconstruction import run_reconstruction_pipeline
from apps.api.services.storage_service import StorageService
from apps.api.db.models import Base, Project, ReconstructionJob, User
from apps.api.db.base import engine, SessionLocal


def test_worker_hardware_telemetry_honest_reporting():
    """
    Verify AGENTS.md Rule 6: Hardware Safety & Honest Device Reporting.
    Telemetry must report genuine CPU and RAM metrics and verify CUDA availability.
    """
    telemetry = get_system_telemetry()

    assert "cpu" in telemetry
    assert "logical_cores" in telemetry["cpu"]
    assert telemetry["cpu"]["logical_cores"] > 0
    assert "percent_used" in telemetry["cpu"]

    assert "memory" in telemetry
    assert "total_gb" in telemetry["memory"]
    assert telemetry["memory"]["total_gb"] > 0

    assert "gpu" in telemetry
    gpu = telemetry["gpu"]
    assert "available" in gpu
    assert isinstance(gpu["available"], bool)
    # If GPU is not available, never claim device count > 0 or fake VRAM
    if not gpu["available"]:
        assert gpu["device_count"] == 0
        assert gpu["allocated_vram_mb"] == 0.0


def test_storage_service_operations(tmp_path):
    """Test storage service upload, download, and local fallback handling."""
    storage = StorageService()
    test_content = b"ObjectForge 3D Evidence Binary Data Payload"
    test_object_name = f"test_objects/{uuid.uuid4()}/sample.bin"

    # Upload
    uploaded_path = storage.upload_file(
        file_data=io.BytesIO(test_content),
        object_name=test_object_name,
        bucket="objectforge-evidence",
        content_type="application/octet-stream",
    )
    assert uploaded_path is not None

    # Download
    downloaded_data = storage.download_file(
        object_name=test_object_name,
        bucket="objectforge-evidence",
    )
    assert downloaded_data == test_content


def test_celery_ping_task():
    """Verify ping_task executes and returns pong status and telemetry."""
    result = ping_task(payload={"test_id": 42})
    assert result["status"] == "pong"
    assert result["payload"]["test_id"] == 42
    assert "telemetry" in result
    assert "timestamp" in result


def test_reconstruction_task_lifecycle():
    """Verify reconstruction task executes stages and marks job completed."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Create test user and project
        test_user = User(
            email=f"worker_test_{uuid.uuid4().hex[:8]}@objectforge.ai",
            hashed_password="dummy_hash_for_test",
        )
        db.add(test_user)
        db.commit()
        db.refresh(test_user)

        test_proj = Project(
            user_id=test_user.id,
            name="Worker Test Project",
        )
        db.add(test_proj)
        db.commit()
        db.refresh(test_proj)

        test_job = ReconstructionJob(
            project_id=test_proj.id,
            status="pending",
            mode="hybrid",
            config_json={"dry_run": True, "consent_approximate_completion": True},
        )
        db.add(test_job)
        db.commit()
        db.refresh(test_job)

        # Execute task directly (synchronous worker invocation)
        result = run_reconstruction_pipeline(
            job_id=str(test_job.id),
            project_id=str(test_proj.id),
            mode="hybrid",
            config={"dry_run": True, "consent_approximate_completion": True},
        )

        assert result["status"] == "completed"
        assert result["progress_pct"] == 100.0

        # Verify DB record updated
        db.refresh(test_job)
        assert test_job.status == "completed"
        assert test_job.current_stage == "finalized"
        assert test_job.progress_pct == 100.0
        assert test_job.telemetry_json is not None

    finally:
        db.close()
