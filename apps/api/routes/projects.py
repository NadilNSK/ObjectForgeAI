"""
apps/api/routes/projects.py

Project management endpoints with strict per-user authorization isolation.
Adheres to AGENTS.md rules for data protection and resource ownership.
"""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from apps.api.db.base import get_db
from apps.api.db.models import Project, User
from apps.api.core.dependencies import get_current_user, verify_project_access
from apps.api.schemas.project import (
    ProjectCreateRequest,
    ProjectUpdateRequest,
    ProjectResponse,
)

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=List[ProjectResponse])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all projects belonging strictly to the authenticated user.
    """
    projects = (
        db.query(Project)
        .filter(Project.user_id == current_user.id)
        .order_by(Project.created_at.desc())
        .all()
    )
    return projects


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    request: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a new 3D reconstruction project owned by the authenticated user.
    """
    project = Project(
        user_id=current_user.id,
        name=request.name,
        description=request.description,
        settings_json=request.settings_json or {},
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    project: Project = Depends(verify_project_access),
):
    """
    Retrieve project details. Access strictly isolated to project owner.
    """
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    request: ProjectUpdateRequest,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Update project metadata.
    """
    if request.name is not None:
        project.name = request.name
    if request.description is not None:
        project.description = request.description
    if request.settings_json is not None:
        project.settings_json = request.settings_json

    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_200_OK)
def delete_project(
    project_id: UUID,
    project: Project = Depends(verify_project_access),
    db: Session = Depends(get_db),
):
    """
    Delete a project and its associated records.
    """
    db.delete(project)
    db.commit()
    return {"status": "deleted", "project_id": str(project_id)}
