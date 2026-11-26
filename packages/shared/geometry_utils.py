"""
packages/shared/geometry_utils.py

Shared geometry processing helpers for ObjectForge AI.
Computes bounding boxes, topology statistics, component ratios, and mesh validation.
"""

from typing import Dict, Any, Tuple, List
import numpy as np
import trimesh


def calculate_mesh_statistics(mesh: trimesh.Trimesh) -> Dict[str, Any]:
    """Calculate key topology and geometric statistics for a loaded mesh."""
    extents = [float(x) for x in mesh.extents]
    bounds_min = [float(x) for x in mesh.bounds[0]]
    bounds_max = [float(x) for x in mesh.bounds[1]]

    split_components = mesh.split(only_watertight=False)
    comp_count = len(split_components)
    main_ratio = 1.0
    if comp_count > 0:
        main_ratio = float(max(len(c.faces) for c in split_components) / max(1, len(mesh.faces)))

    return {
        "vertex_count": int(len(mesh.vertices)),
        "face_count": int(len(mesh.faces)),
        "is_watertight": bool(mesh.is_watertight),
        "bounding_box_extents": extents,
        "bounds_min": bounds_min,
        "bounds_max": bounds_max,
        "surface_area": float(mesh.area),
        "volume": float(mesh.volume) if mesh.is_watertight else 0.0,
        "connected_components_count": comp_count,
        "main_component_face_ratio": main_ratio,
        "euler_number": int(mesh.euler_number),
        "has_vertex_colors": bool(mesh.visual.vertex_colors is not None and len(mesh.visual.vertex_colors) > 0),
    }
