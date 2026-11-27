"""
tests/unit/test_api_auth.py

Unit tests for authentication, password hashing, JWT tokens, and user endpoints.
"""

import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from apps.api.db.models import Base, User
from apps.api.db.base import get_db
from apps.api.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)
from apps.api.services.auth_service import auth_service
from apps.api.main import app


# Test database setup with SQLite in-memory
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


def test_password_hashing():
    """Verify Argon2id password hashing and comparison."""
    password = "SuperSecurePassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_jwt_token_creation_and_decoding():
    """Verify JWT access token encoding and decoding."""
    subject = "user-12345"
    token = create_access_token(subject=subject)
    decoded = decode_access_token(token)

    assert decoded is not None
    assert decoded.get("sub") == subject
    assert "exp" in decoded


def test_auth_service_registration():
    """Verify user registration and duplicate rejection."""
    db = TestingSessionLocal()
    try:
        user = auth_service.register_user(
            db=db,
            email="researcher@objectforge.ai",
            password="StrongPassword2026!",
            full_name="Dr. 3D Vision",
        )
        assert user.id is not None
        assert user.email == "researcher@objectforge.ai"
        assert user.full_name == "Dr. 3D Vision"
        assert verify_password("StrongPassword2026!", user.hashed_password) is True

        # Attempt duplicate registration
        with pytest.raises(ValueError, match="already exists"):
            auth_service.register_user(
                db=db,
                email="researcher@objectforge.ai",
                password="AnotherPassword!",
            )
    finally:
        db.close()


def test_api_register_and_login_flow(client: TestClient):
    """Test full registration, login, and /me endpoint flow via HTTP client."""
    # 1. Register
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "engineer@objectforge.ai",
            "password": "ProductionPassword123!",
            "full_name": "Senior Graphics Engineer",
        },
    )
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    assert user_data["email"] == "engineer@objectforge.ai"
    assert "id" in user_data

    # 2. Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": "engineer@objectforge.ai",
            "password": "ProductionPassword123!",
        },
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    token = token_data["access_token"]

    # 3. Access protected /me route
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == "engineer@objectforge.ai"
    assert me_data["full_name"] == "Senior Graphics Engineer"

    # 4. Access without token should be 401
    unauth_res = client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401
