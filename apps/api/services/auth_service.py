"""
apps/api/services/auth_service.py

Authentication and user lifecycle service layer.
Handles user registration, credential verification, and user retrieval.
"""

from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from apps.api.db.models import User
from apps.api.core.config import settings
from apps.api.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
)


class AuthService:
    """Encapsulates user authentication and registration workflows."""

    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Retrieves user by normalized email address."""
        return db.query(User).filter(User.email == email.strip().lower()).first()

    @staticmethod
    def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
        """Retrieves user by primary key UUID."""
        return db.query(User).filter(User.id == str(user_id)).first()

    @staticmethod
    def register_user(
        db: Session,
        email: str,
        password: str,
        full_name: Optional[str] = None,
        is_superuser: bool = False,
    ) -> User:
        """Creates and persists a new user account with hashed password."""
        normalized_email = email.strip().lower()
        existing = AuthService.get_user_by_email(db, normalized_email)
        if existing:
            raise ValueError(f"User with email '{normalized_email}' already exists.")

        user = User(
            email=normalized_email,
            hashed_password=hash_password(password),
            full_name=full_name,
            is_active=True,
            is_superuser=is_superuser,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def validate_credentials(db: Session, email: str, password: str) -> Optional[User]:
        """Validates credentials and returns User if valid, None otherwise."""
        user = AuthService.get_user_by_email(db, email)
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Verifies credentials and returns JWT token pair dictionary or None."""
        user = AuthService.validate_credentials(db, email, password)
        if not user:
            return None

        access_token = create_access_token(subject=str(user.id))
        refresh_token = create_refresh_token(subject=str(user.id))

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in_seconds": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }


auth_service = AuthService()
