"""
tests/unit/test_api_reconstruction_config.py

Unit tests for engine capabilities discovery, profile selection,
and resource-aware runtime/memory estimation.
"""

import pytest
from starlette.testclient import TestClient
from apps.api.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_reconstruction_profiles_discovery(client: TestClient):
    """Verify /reconstruction/profiles discovers genuine device capabilities."""
    res = client.get("/api/v1/reconstruction/profiles")
    assert res.status_code == 200
    data = res.json()

    assert data["compute_device"] in ("cpu", "cuda")
    assert "cuda_available" in data
    assert "cpu_cores" in data
    assert data["cpu_cores"] > 0
    assert len(data["supported_modes"]) >= 5
    assert "photogrammetry" in data["supported_modes"]
    assert "hybrid" in data["supported_modes"]

    profile_names = [p["name"] for p in data["profiles"]]
    assert "FAST_LOW_VRAM" in profile_names
    assert "BALANCED" in profile_names
    assert "HIGH_QUALITY" in profile_names
    assert "CPU_FALLBACK" in profile_names


def test_job_estimation_logic(client: TestClient):
    """Verify /jobs/estimate calculates duration, memory, and flags consent."""
    # Register user & create project
    client.post("/api/v1/auth/register", json={"email": "estimator@objectforge.ai", "password": "Password123!"})
    login_res = client.post("/api/v1/auth/login", json={"email": "estimator@objectforge.ai", "password": "Password123!"})
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    proj_res = client.post("/api/v1/projects", headers=headers, json={"name": "Estimate Project"})
    project_id = proj_res.json()["id"]

    # 1. Photogrammetry estimate -> consent NOT required
    photo_res = client.post(
        f"/api/v1/projects/{project_id}/jobs/estimate",
        headers=headers,
        json={"mode": "photogrammetry", "evidence_count": 24, "profile": "BALANCED"},
    )
    assert photo_res.status_code == 200
    photo_data = photo_res.json()
    assert photo_data["estimated_duration_seconds"] > 0
    assert photo_data["estimated_ram_mb"] > 2000
    assert photo_data["consent_required"] is False

    # 2. Hybrid estimate -> consent IS required
    hybrid_res = client.post(
        f"/api/v1/projects/{project_id}/jobs/estimate",
        headers=headers,
        json={"mode": "hybrid", "evidence_count": 12},
    )
    assert hybrid_res.status_code == 200
    hybrid_data = hybrid_res.json()
    assert hybrid_data["consent_required"] is True
