"""
apps/api/db/models.py

SQLAlchemy ORM models for ObjectForge AI (Phase 02).
Defines users, projects, evidence files, reconstruction jobs, generated assets,
and surface-level provenance records with strict foreign-key integrity.
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    Column,
    String,
    Boolean,
    Integer,
    BigInteger,
    Float,
    DateTime,
    Text,
    ForeignKey,
    JSON,
    func,
)
from sqlalchemy.orm import relationship

from apps.api.db.base import Base


def generate_uuid() -> str:
    """Generates standard UUID4 string for primary keys."""
    return str(uuid.uuid4())


class User(Base):
    """Registered application user with authentication and role credentials."""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    projects = relationship("Project", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<User {self.email} (id={self.id})>"


class Project(Base):
    """User project workspace isolating evidence files, reconstruction runs, and assets."""
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    settings_json = Column(JSON, nullable=True, default=dict)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    user = relationship("User", back_populates="projects")
    evidence_files = relationship("EvidenceFile", back_populates="project", cascade="all, delete-orphan")
    jobs = relationship("ReconstructionJob", back_populates="project", cascade="all, delete-orphan")
    assets = relationship("Asset", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Project '{self.name}' (id={self.id})>"


class EvidenceFile(Base):
    """Ingested photographic evidence item, turntable video, or capture collection."""
    __tablename__ = "evidence_files"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(64), nullable=False)  # e.g., 'image/jpeg', 'video/mp4'
    storage_path = Column(String(512), nullable=False)  # S3 key or relative filesystem path
    file_size_bytes = Column(BigInteger, nullable=False, default=0)
    checksum_sha256 = Column(String(64), nullable=True)
    metadata_json = Column(JSON, nullable=True, default=dict)  # Quality metrics, resolution, GPS, focal length
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="evidence_files")

    def __repr__(self) -> str:
        return f"<EvidenceFile '{self.filename}' (id={self.id})>"


class ReconstructionJob(Base):
    """Asynchronous 3D reconstruction task execution record."""
    __tablename__ = "reconstruction_jobs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    status = Column(String(32), default="pending", nullable=False)  # pending, processing, completed, failed, cancelled
    mode = Column(String(64), nullable=False)  # single_image_ai, multiview_photogrammetry, video_to_3d, hybrid_ai, optimized_asset
    progress_pct = Column(Float, default=0.0, nullable=False)
    current_stage = Column(String(128), default="queued", nullable=False)
    config_json = Column(JSON, nullable=True, default=dict)  # Reconstruction parameters
    telemetry_json = Column(JSON, nullable=True, default=dict)  # Memory, duration, timings, device
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="jobs")
    assets = relationship("Asset", back_populates="job", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<ReconstructionJob mode='{self.mode}' status='{self.status}' (id={self.id})>"


class Asset(Base):
    """Reconstructed, textured, or optimized 3D digital asset."""
    __tablename__ = "assets"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False)
    job_id = Column(String(36), ForeignKey("reconstruction_jobs.id", ondelete="CASCADE"), index=True, nullable=True)
    format = Column(String(32), nullable=False)  # GLB, OBJ, PLY, BLEND, USDZ
    storage_path = Column(String(512), nullable=False)
    vertex_count = Column(Integer, default=0, nullable=False)
    face_count = Column(Integer, default=0, nullable=False)
    file_size_bytes = Column(BigInteger, default=0, nullable=False)
    lod_level = Column(Integer, default=0, nullable=False)  # 0=LOD0 Master, 1=LOD1, etc.
    is_primary = Column(Boolean, default=False, nullable=False)
    metadata_json = Column(JSON, nullable=True, default=dict)  # Dimensions, textures, Blender verification
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    # Relationships
    project = relationship("Project", back_populates="assets")
    job = relationship("ReconstructionJob", back_populates="assets")
    provenance = relationship("ProvenanceRecord", back_populates="asset", uselist=False, cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Asset format='{self.format}' lod={self.lod_level} (id={self.id})>"


class ProvenanceRecord(Base):
    """Surface-level geometric provenance and evidence fidelity attribution."""
    __tablename__ = "provenance_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    asset_id = Column(String(36), ForeignKey("assets.id", ondelete="CASCADE"), unique=True, nullable=False)
    observed_ratio = Column(Float, default=1.0, nullable=False)  # Observed geometry percentage (0.0 to 1.0)
    ai_estimated_ratio = Column(Float, default=0.0, nullable=False)  # AI-estimated percentage (0.0 to 1.0)
    provenance_metadata_json = Column(JSON, nullable=True, default=dict)
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)

    # Relationships
    asset = relationship("Asset", back_populates="provenance")

    def __repr__(self) -> str:
        return f"<ProvenanceRecord observed={self.observed_ratio*100:.1f}% ai_est={self.ai_estimated_ratio*100:.1f}%>"
