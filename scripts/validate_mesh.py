"""
scripts/validate_mesh.py

Automated 3D Mesh and GLB Validation Suite for ObjectForge AI.
Evaluates geometric integrity, face degeneracy, coordinate bounds,
manifoldness, vertex coloring, and loader compatibility.
"""

import sys
import json
import argparse
from pathlib import Path
from typing import Dict, Any

import numpy as np
import trimesh


def validate_mesh(file_path: Path) -> Dict[str, Any]:
    report = {
        "file_path": str(file_path),
        "file_name": file_path.name,
        "file_size_bytes": file_path.stat().st_size if file_path.exists() else 0,
        "is_valid_format": False,
        "load_successful": False,
        "vertex_count": 0,
        "face_count": 0,
        "has_vertices": False,
        "has_faces": False,
        "has_finite_coordinates": False,
        "has_valid_face_indices": False,
        "has_surface_normals": False,
        "has_vertex_colors": False,
        "has_materials_or_textures": False,
        "appearance_type": "none",
        "bounding_box_min": None,
        "bounding_box_max": None,
        "bounding_box_extents": None,
        "is_watertight": False,
        "euler_number": 0,
        "degenerate_face_count": 0,
        "disconnected_component_count": 0,
        "validation_passed": False,
        "errors": [],
        "warnings": [],
    }

    if not file_path.exists():
        report["errors"].append(f"File not found: {file_path}")
        return report

    valid_extensions = [".glb", ".gltf", ".obj", ".ply", ".stl"]
    if file_path.suffix.lower() not in valid_extensions:
        report["errors"].append(f"Unsupported 3D file extension: {file_path.suffix}")
        return report

    report["is_valid_format"] = True

    try:
        loaded = trimesh.load(str(file_path), force="mesh")
        report["load_successful"] = True
    except Exception as e:
        report["errors"].append(f"Failed to load file with Trimesh: {e}")
        return report

    # Extract mesh geometry
    if isinstance(loaded, trimesh.Scene):
        if len(loaded.geometry) == 0:
            report["errors"].append("Loaded scene contains no geometry objects.")
            return report
        # Dump or merge all geometry into a single Trimesh
        mesh = trimesh.util.concatenate([g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)])
    elif isinstance(loaded, trimesh.Trimesh):
        mesh = loaded
    else:
        report["errors"].append(f"Unexpected loaded object type: {type(loaded)}")
        return report

    report["vertex_count"] = int(len(mesh.vertices))
    report["face_count"] = int(len(mesh.faces))
    report["has_vertices"] = report["vertex_count"] > 0
    report["has_faces"] = report["face_count"] > 0

    if not report["has_vertices"]:
        report["errors"].append("Mesh contains zero vertices.")
    if not report["has_faces"]:
        report["errors"].append("Mesh contains zero faces.")

    # Check finite coordinates
    if report["has_vertices"]:
        coords = np.asarray(mesh.vertices)
        if np.all(np.isfinite(coords)):
            report["has_finite_coordinates"] = True
        else:
            report["errors"].append("Mesh contains NaN or infinite vertex coordinates.")

        # Bounding box
        bounds_min = coords.min(axis=0).tolist()
        bounds_max = coords.max(axis=0).tolist()
        extents = (coords.max(axis=0) - coords.min(axis=0)).tolist()
        report["bounding_box_min"] = [round(x, 4) for x in bounds_min]
        report["bounding_box_max"] = [round(x, 4) for x in bounds_max]
        report["bounding_box_extents"] = [round(x, 4) for x in extents]

    # Check face indices
    if report["has_faces"]:
        faces = np.asarray(mesh.faces)
        if faces.min() >= 0 and faces.max() < report["vertex_count"]:
            report["has_valid_face_indices"] = True
        else:
            report["errors"].append("Face indices reference out-of-range vertices.")

        # Check degenerate faces (faces with zero area or repeated vertices)
        try:
            non_degenerate = mesh.non_degenerate_faces()
            degenerate_count = int(np.sum(~non_degenerate))
            report["degenerate_face_count"] = degenerate_count
            if degenerate_count > 0:
                report["warnings"].append(f"Mesh contains {degenerate_count} degenerate faces.")
        except Exception:
            pass

    # Check normals
    if len(mesh.vertex_normals) > 0 and len(mesh.face_normals) > 0:
        report["has_surface_normals"] = True

    # Check watertightness
    if report["vertex_count"] <= 200000:
        report["is_watertight"] = bool(mesh.is_watertight)
        if not report["is_watertight"]:
            report["warnings"].append("Mesh is not watertight (manifold boundary open).")
        report["euler_number"] = int(mesh.euler_number)
        try:
            components = mesh.split(only_watertight=False)
            report["disconnected_component_count"] = len(components)
        except Exception:
            report["disconnected_component_count"] = 1
    else:
        report["is_watertight"] = False
        report["euler_number"] = 0
        report["disconnected_component_count"] = -1
        report["warnings"].append(f"Skipped exhaustive topology traversal for massive mesh ({report['vertex_count']:,} vertices).")

    # Check appearance (vertex colors or materials/textures)
    if hasattr(mesh.visual, "vertex_colors") and mesh.visual.vertex_colors is not None and len(mesh.visual.vertex_colors) > 0:
        report["has_vertex_colors"] = True
        report["appearance_type"] = "vertex_color"
    elif hasattr(mesh.visual, "material") and mesh.visual.material is not None:
        report["has_materials_or_textures"] = True
        report["appearance_type"] = "pbr_or_uv_texture"
    else:
        report["appearance_type"] = "untextured"
        report["warnings"].append("No vertex colors or material mappings detected.")

    # Validation criteria: must load, have vertices, faces, finite coords, valid indices, no fatal errors
    report["validation_passed"] = (
        report["load_successful"]
        and report["has_vertices"]
        and report["has_faces"]
        and report["has_finite_coordinates"]
        and report["has_valid_face_indices"]
        and len(report["errors"]) == 0
    )

    return report


def main():
    parser = argparse.ArgumentParser(description="ObjectForge AI Mesh and GLB Validation Tool")
    parser.add_argument("mesh_path", type=str, help="Path to .glb, .obj, or .ply mesh file")
    parser.add_argument("--save-json", type=str, default=None, help="Optional path to save validation.json")
    args = parser.parse_args()

    mesh_file = Path(args.mesh_path)
    result = validate_mesh(mesh_file)

    if args.save_json:
        out_json = Path(args.save_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

    print(json.dumps(result, indent=2))
    sys.exit(0 if result["validation_passed"] else 1)


if __name__ == "__main__":
    main()
