"""
tests/unit/test_api_projects.py

Unit tests for project creation, listing, updating, and strict per-user ownership isolation.
"""

import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.db.models import Base
from apps.api.db.base import get_db
from apps.api.main import app


test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str, password: str = "Password123!") -> str:
    """Helper to create user and retrieve JWT token."""
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": email.split("@")[0]},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return login_res.json()["access_token"]


def test_project_crud(client: TestClient):
    """Test project creation, listing, getting, updating, and deleting."""
    token = register_and_login(client, "alice@objectforge.ai")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create project
    create_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "Industrial Turbine Scan",
            "description": "High-fidelity photogrammetric reconstruction",
            "settings_json": {"target_poly_count": 50000},
        },
    )
    assert create_res.status_code == 201
    project = create_res.json()
    project_id = project["id"]
    assert project["name"] == "Industrial Turbine Scan"
    assert project["settings_json"]["target_poly_count"] == 50000

    # 2. List projects
    list_res = client.get("/api/v1/projects", headers=headers)
    assert list_res.status_code == 200
    projects = list_res.json()
    assert len(projects) == 1
    assert projects[0]["id"] == project_id

    # 3. Get single project
    get_res = client.get(f"/api/v1/projects/{project_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Industrial Turbine Scan"

    # 4. Update project
    update_res = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=headers,
        json={"description": "Updated description with LiDAR fusion"},
    )
    assert update_res.status_code == 200
    assert update_res.json()["description"] == "Updated description with LiDAR fusion"

    # 5. Delete project
    del_res = client.delete(f"/api/v1/projects/{project_id}", headers=headers)
    assert del_res.status_code == 200

    # 6. Verify deleted
    get_after_del = client.get(f"/api/v1/projects/{project_id}", headers=headers)
    assert get_after_del.status_code == 404


def test_strict_user_project_isolation(client: TestClient):
    """
    CRITICAL SECURITY TEST:
    Verify that User B cannot access, read, update, or delete User A's project.
    """
    token_a = register_and_login(client, "user_a@objectforge.ai")
    token_b = register_and_login(client, "user_b@objectforge.ai")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates a project
    create_res = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={"name": "Confidential Prototype A"},
    )
    project_a_id = create_res.json()["id"]

    # User B lists projects -> should be empty
    list_b_res = client.get("/api/v1/projects", headers=headers_b)
    assert list_b_res.status_code == 200
    assert len(list_b_res.json()) == 0

    # User B attempts to GET User A's project -> MUST return 403 Forbidden
    get_b_res = client.get(f"/api/v1/projects/{project_a_id}", headers=headers_b)
    assert get_b_res.status_code == 403
    assert "access denied" in get_b_res.json()["detail"].lower()

    # User B attempts to UPDATE User A's project -> MUST return 403 Forbidden
    patch_b_res = client.patch(
        f"/api/v1/projects/{project_a_id}",
        headers=headers_b,
        json={"name": "Tampered Name"},
    )
    assert patch_b_res.status_code == 403

    # User B attempts to DELETE User A's project -> MUST return 403 Forbidden
    del_b_res = client.delete(f"/api/v1/projects/{project_a_id}", headers=headers_b)
    assert del_b_res.status_code == 403
