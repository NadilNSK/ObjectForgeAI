"""
Unit tests for ObjectForge AI MeshOptimizer.
"""
from pathlib import Path
import numpy as np
import pytest
import trimesh

from engines.mesh_optimizer import MeshOptimizer, OptimizationBudget


def test_clean_topology_removes_degenerate_faces():
    # Construct a mesh with 1 valid triangle and 1 degenerate triangle (collinear)
    verts = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [2.0, 0.0, 0.0], # Collinear with v0 and v1
    ])
    faces = np.array([
        [0, 1, 2], # Valid
        [0, 1, 3], # Degenerate (collinear)
    ])
    m = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    opt = MeshOptimizer()
    cleaned = opt.clean_topology(m)
    assert len(cleaned.faces) == 1
    assert len(cleaned.vertices) == 3


def test_filter_noise_components():
    # Create two disconnected spheres: one large (1000 faces), one tiny (10 faces)
    large = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
    small = trimesh.creation.icosphere(subdivisions=0, radius=0.05)
    small.apply_translation([5.0, 0.0, 0.0])
    combined = trimesh.util.concatenate([large, small])
    
    assert len(combined.split(only_watertight=False)) == 2
    opt = MeshOptimizer()
    filtered = opt.filter_noise_components(combined, min_face_ratio=0.05, min_absolute_faces=25)
    assert len(filtered.faces) == len(large.faces)


def test_decimation_preserves_vertex_colors():
    mesh = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
    # Assign gradient vertex colors
    colors = (mesh.vertices - mesh.vertices.min(axis=0)) / mesh.extents
    mesh.visual.vertex_colors = (colors * 255).astype(np.uint8)

    opt = MeshOptimizer()
    target = 100
    decimated = opt.decimate(mesh, target_faces=target)
    assert len(decimated.faces) <= target + 20
    assert decimated.visual.defined is True
    assert len(decimated.visual.vertex_colors) == len(decimated.vertices)


def test_full_optimization_pipeline():
    mesh = trimesh.creation.box(extents=[1.0, 1.0, 1.0])
    opt = MeshOptimizer()
    res = opt.optimize(mesh, budget=OptimizationBudget.PREVIEW)
    assert len(res.vertices) > 0
    assert len(res.faces) > 0
    assert np.isfinite(res.vertices).all()
