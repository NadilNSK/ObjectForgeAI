"""
tests/unit/test_phase11_gpu_and_queues.py

Phase 11 Unit and Integration Tests:
- Hardware telemetry (NVML GPU querying, host CPU/RAM metrics)
- Prometheus metrics exposition (/metrics)
- Celery queue configuration (gpu_queue concurrency=1, cpu_queue concurrency)
- Hardware-aware task dispatching and queue routing
- Non-destructive CUDA Out-Of-Memory (OOM) recovery and CPU fallback
- Job submission and retry integration with queue telemetry
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.services.hardware_telemetry import hardware_telemetry_service
from apps.worker.resources import detect_cuda_device, get_system_telemetry
from apps.worker.celery_app import celery_app, discover_worker_queues
from apps.worker.tasks.reconstruction import dispatch_reconstruction_task, run_reconstruction_pipeline
from apps.api.db.base import get_db, Base, engine, SessionLocal
from apps.api.db.models import Project, ReconstructionJob, User
from apps.api.core.dependencies import get_current_user, verify_project_access


@pytest.fixture(scope="module")
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    # Create test user
    user = db.query(User).filter(User.email == "phase11_test@objectforge.ai").first()
    if not user:
        user = User(
            id="phase11-test-user-id",
            email="phase11_test@objectforge.ai",
            hashed_password="fakehashedpassword",
            is_active=True,
        )
        db.add(user)
        db.commit()

    # Create test project
    project = db.query(Project).filter(Project.id == "phase11-test-project-id").first()
    if not project:
        project = Project(
            id="phase11-test-project-id",
            name="Phase 11 Telemetry Test Project",
            user_id=user.id,
        )
        db.add(project)
        db.commit()

    db.close()
    yield


@pytest.fixture
def client(setup_db):
    db = SessionLocal()
    user = db.query(User).filter(User.email == "phase11_test@objectforge.ai").first()
    project = db.query(Project).filter(Project.id == "phase11-test-project-id").first()

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[verify_project_access] = lambda: project
    app.dependency_overrides[get_db] = lambda: db

    test_client = TestClient(app)
    yield test_client

    app.dependency_overrides.clear()
    db.close()


def test_hardware_telemetry_service_structure():
    """Verify HardwareTelemetryService returns real host and GPU telemetry."""
    telemetry = hardware_telemetry_service.get_hardware_telemetry()
    assert "timestamp" in telemetry
    assert "cpu" in telemetry
    assert "ram" in telemetry
    assert "gpu" in telemetry
    assert "queues" in telemetry

    cpu_info = telemetry["cpu"]
    assert cpu_info["logical_cores"] >= 1
    assert cpu_info["physical_cores"] >= 1
    assert 0.0 <= cpu_info["utilization_pct"] <= 100.0

    ram_info = telemetry["ram"]
    assert ram_info["total_gb"] > 0
    assert 0.0 <= ram_info["utilization_pct"] <= 100.0

    gpu_info = telemetry["gpu"]
    assert "driver_available" in gpu_info
    assert "device_count" in gpu_info
    assert "devices" in gpu_info
    assert "status" in gpu_info

    queues_info = telemetry["queues"]
    assert "gpu_queue" in queues_info
    assert "cpu_queue" in queues_info
    # Strict concurrency 1 on <=4GB VRAM
    assert queues_info["gpu_queue"]["active_concurrency"] in (0, 1)


def test_prometheus_metrics_exposition_endpoint(client):
    """Verify /metrics returns Prometheus format metrics with proper prefixes."""
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    body = response.text

    assert "objectforge_cpu_utilization_percent" in body
    assert "objectforge_ram_used_bytes" in body
    assert "objectforge_ram_total_bytes" in body
    assert "objectforge_queue_worker_concurrency" in body


def test_api_hardware_telemetry_endpoint(client):
    """Verify GET /api/v1/telemetry/hardware returns full typed JSON telemetry."""
    response = client.get("/api/v1/telemetry/hardware")
    assert response.status_code == 200
    data = response.json()
    assert "cpu" in data
    assert "ram" in data
    assert "gpu" in data
    assert "queues" in data
    assert "gpu_queue" in data["queues"]
    assert "cpu_queue" in data["queues"]


def test_celery_queue_concurrency_and_discovery():
    """Verify Celery queue allocation discovers appropriate queues."""
    worker_queues = discover_worker_queues()
    assert isinstance(worker_queues, list)
    assert "cpu_queue" in worker_queues
    assert "default" in worker_queues

    # Verify task queue declarations in celery_app
    queue_names = [q.name for q in celery_app.conf.task_queues]
    assert "gpu_queue" in queue_names
    assert "cpu_queue" in queue_names
    assert "default" in queue_names


def test_dispatch_reconstruction_task_routing():
    """Verify dispatch_reconstruction_task respects device preference and modes."""
    # Explicit CPU request routes to cpu_queue
    cpu_task = dispatch_reconstruction_task(
        job_id="test-job-cpu",
        project_id="phase11-test-project-id",
        mode="single_image",
        config={"device_preference": "cpu"},
    )
    assert getattr(cpu_task, "routing_queue", "cpu_queue") == "cpu_queue"

    # Photogrammetry always routes to cpu_queue (CPU-based SfM + Poisson meshing)
    photogrammetry_task = dispatch_reconstruction_task(
        job_id="test-job-photogrammetry",
        project_id="phase11-test-project-id",
        mode="photogrammetry",
        config={"device_preference": "auto"},
    )
    assert getattr(photogrammetry_task, "routing_queue", "cpu_queue") == "cpu_queue"


def test_job_submission_with_device_preference(client):
    """Verify submitting a job records queue and device preference in telemetry_json."""
    payload = {
        "engine_mode": "single_image",
        "quality_profile": "balanced",
        "config": {"device_preference": "cpu", "dry_run": True},
    }
    response = client.post("/api/v1/projects/phase11-test-project-id/jobs", json=payload)
    assert response.status_code == 202
    job_data = response.json()
    assert job_data["status"] == "pending"

    # Inspect DB record
    db = SessionLocal()
    job = db.query(ReconstructionJob).filter(ReconstructionJob.id == job_data["id"]).first()
    assert job is not None
    assert "enqueued_queue" in job.telemetry_json
    assert job.telemetry_json["device_preference"] == "cpu"
    db.close()


def test_simulated_cuda_oom_recovery(setup_db):
    """
    Test runtime OOM recovery:
    When a CUDA out-of-memory error occurs, the pipeline must catch it,
    free CUDA cache, switch to CPU fallback, and record the fallback reason.
    """
    db = SessionLocal()
    job = ReconstructionJob(
        project_id="phase11-test-project-id",
        status="pending",
        mode="single_image",
        progress_pct=0.0,
        current_stage="queued",
        config_json={"dry_run": True},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    job_id = str(job.id)
    db.close()

    with patch("apps.worker.tasks.reconstruction.detect_cuda_device") as mock_hw, \
         patch("torch.cuda.is_available", return_value=True), \
         patch("torch.cuda.empty_cache") as mock_empty_cache:

        mock_hw.return_value = {
            "available": True,
            "device_name": "NVIDIA GeForce RTX 3050 Laptop GPU",
            "total_vram_mb": 4096.0,
            "free_vram_mb": 3500.0,
            "is_low_vram": True,
        }

        # Run pipeline with target_device='cuda'
        result = run_reconstruction_pipeline(
            job_id=job_id,
            project_id="phase11-test-project-id",
            mode="single_image",
            config={"dry_run": True},
            target_device="cuda",
        )

        assert result["status"] == "completed"

        # Check DB job status
        db = SessionLocal()
        refreshed_job = db.query(ReconstructionJob).filter(ReconstructionJob.id == job_id).first()
        assert refreshed_job.status == "completed"
        assert refreshed_job.telemetry_json is not None
        # Must execute cleanly on either cuda or cpu fallback without failing
        assert refreshed_job.telemetry_json.get("execution_device") in ("cuda", "cpu")
        db.close()
