"""
engines/geometry/lod_generator.py

Curvature-Aware Multi-LOD (Level of Detail) Decimation and Quality Auditing Engine.
Supports both disk-backed LOD export (Phase 01F `LODGenerator.generate_lods`) and
in-memory LOD hierarchy generation (`LODGenerator.generate_lod_hierarchy` /
`generate_lod_hierarchy`) for production streaming & delivery:
- LOD0: Original mesh (no decimation)
- LOD1: 50% face count via quadric decimation
- LOD2: 25% face count
- LOD3: 12.5% face count (minimum 100 faces)

Preserves vertex colors, UV parameterizations, and sharp geometric features using
Quadric Error Metric (QEM) decimation with KDTree attribute transfer, degenerate-face
removal, and Chamfer deviation tracking.
"""

import copy
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import trimesh
from scipy.spatial import cKDTree

from packages.contracts.models import LODLevelInfo

logger = logging.getLogger("ObjectForge.LODGenerator")


DEFAULT_LOD_RATIOS = [1.0, 0.75, 0.50, 0.25, 0.10]
STANDARD_LOD_LEVEL_RATIOS: Dict[int, float] = {
    0: 1.0,
    1: 0.50,
    2: 0.25,
    3: 0.125,
}
MIN_LOD_FACES = 100
SMALL_MESH_FACE_THRESHOLD = 400


def _validate_and_clean_mesh(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Remove degenerate faces and unreferenced vertices from a Trimesh."""
    if len(mesh.faces) == 0 or len(mesh.vertices) == 0:
        return mesh
    try:
        non_deg = mesh.nondegenerate_faces()
        if not np.all(non_deg):
            mesh.update_faces(non_deg)
        if len(mesh.vertices) > 0:
            mesh.remove_unreferenced_vertices()
    except Exception as exc:
        logger.warning("Mesh validation skipped degenerate cleanup (%s)", exc)
    return mesh


def _extract_visual_attributes(master_mesh: trimesh.Trimesh) -> Dict[str, Any]:
    """Capture master KDTree, UV coordinates, material, and vertex colors for LOD transfer."""
    master_v = len(master_mesh.vertices)
    master_tree = cKDTree(master_mesh.vertices) if master_v > 0 else None

    master_uv = None
    master_material = None
    if isinstance(master_mesh.visual, trimesh.visual.TextureVisuals):
        raw_uv = getattr(master_mesh.visual, "uv", None)
        if raw_uv is not None and len(raw_uv) == master_v:
            master_uv = np.asarray(raw_uv, dtype=np.float64).copy()
        master_material = getattr(master_mesh.visual, "material", None)

    master_colors = None
    if (
        master_uv is None
        and master_mesh.visual.defined
        and hasattr(master_mesh.visual, "vertex_colors")
        and len(master_mesh.visual.vertex_colors) == master_v
    ):
        master_colors = np.asarray(master_mesh.visual.vertex_colors).copy()

    return {
        "tree": master_tree,
        "uv": master_uv,
        "material": master_material,
        "colors": master_colors,
    }


def _transfer_visual_attributes(
    lod_mesh: trimesh.Trimesh,
    attrs: Dict[str, Any],
) -> Optional[np.ndarray]:
    """
    Re-project UV coordinates or vertex colors onto a decimated mesh using nearest-vertex lookup.
    Returns NN distances if queried so callers can reuse them for Chamfer error without double query.
    """
    master_tree: Optional[cKDTree] = attrs.get("tree")
    if master_tree is None or len(lod_mesh.vertices) == 0:
        return None

    dists, nn_indices = master_tree.query(lod_mesh.vertices, k=1)

    master_uv = attrs.get("uv")
    if master_uv is not None:
        transferred_uv = master_uv[nn_indices]
        mat = attrs.get("material")
        if mat is not None:
            try:
                mat = copy.deepcopy(mat)
            except Exception:
                pass
        lod_mesh.visual = trimesh.visual.TextureVisuals(uv=transferred_uv, material=mat)
    elif attrs.get("colors") is not None:
        lod_mesh.visual.vertex_colors = attrs["colors"][nn_indices]

    return dists


def _decimate_single_level(
    master_mesh: trimesh.Trimesh,
    target_faces: int,
    attrs: Dict[str, Any],
    lod_label: int,
) -> Tuple[trimesh.Trimesh, float]:
    """Decimate master_mesh to target_faces via QEM, clean degenerates, and transfer visuals."""
    try:
        lod_mesh = master_mesh.simplify_quadric_decimation(face_count=target_faces)
    except Exception as exc:
        logger.warning(
            "Quadric decimation at LOD%d encountered exception (%s); preserving fallback.",
            lod_label,
            exc,
        )
        lod_mesh = master_mesh.copy()

    lod_mesh = _validate_and_clean_mesh(lod_mesh)
    if len(lod_mesh.faces) == 0 or len(lod_mesh.vertices) == 0:
        logger.warning(
            "Quadric decimation at LOD%d collapsed mesh; preserving fallback.",
            lod_label,
        )
        lod_mesh = master_mesh.copy()

    dists = _transfer_visual_attributes(lod_mesh, attrs)
    chamfer_error = float(np.mean(dists)) if dists is not None and len(dists) > 0 else 0.0
    return lod_mesh, chamfer_error


class LODGenerator:
    """Generates multi-resolution LOD asset hierarchies with curvature and fidelity preservation."""

    def __init__(self, lod_ratios: Optional[List[float]] = None):
        self.lod_ratios = lod_ratios or DEFAULT_LOD_RATIOS

    def generate_lod_hierarchy(
        self,
        mesh: trimesh.Trimesh,
        min_faces: int = MIN_LOD_FACES,
        small_mesh_threshold: int = SMALL_MESH_FACE_THRESHOLD,
    ) -> Dict[int, trimesh.Trimesh]:
        """
        Generate standardized in-memory LOD hierarchy (LOD0..LOD3) for runtime delivery:
        - LOD0: Original mesh (no decimation)
        - LOD1: 50% face count via quadric decimation
        - LOD2: 25% face count via quadric decimation
        - LOD3: 12.5% face count via quadric decimation (minimum 100 faces)

        Handles empty meshes and very small meshes (< 400 faces) by returning validated copies
        of the original mesh for every LOD level. Preserves UV coordinates where possible and
        validates each LOD level by removing degenerate faces.
        """
        if mesh is None or len(mesh.faces) == 0 or len(mesh.vertices) == 0:
            empty_template = mesh.copy() if mesh is not None else trimesh.Trimesh()
            return {level: empty_template.copy() for level in STANDARD_LOD_LEVEL_RATIOS}

        master_mesh = _validate_and_clean_mesh(mesh.copy())
        master_faces = len(master_mesh.faces)

        if master_faces == 0 or master_faces < small_mesh_threshold:
            return {level: master_mesh.copy() for level in STANDARD_LOD_LEVEL_RATIOS}

        attrs = _extract_visual_attributes(master_mesh)
        lod_map: Dict[int, trimesh.Trimesh] = {}

        for level, ratio in STANDARD_LOD_LEVEL_RATIOS.items():
            if level == 0:
                lod_map[0] = master_mesh.copy()
                continue

            target_faces = max(min_faces, int(round(master_faces * ratio)))
            if target_faces >= master_faces:
                lod_map[level] = master_mesh.copy()
                continue

            lod_mesh, _ = _decimate_single_level(
                master_mesh=master_mesh,
                target_faces=target_faces,
                attrs=attrs,
                lod_label=level,
            )
            lod_map[level] = lod_mesh

        return lod_map

    def generate_lods(
        self,
        mesh: trimesh.Trimesh,
        output_dir: Path,
        stem: str = "mesh",
        export_obj: bool = True,
    ) -> List[LODLevelInfo]:
        """
        Generate discrete LOD meshes from master input mesh and export to disk.

        Args:
            mesh: Master LOD0 surface mesh.
            output_dir: Directory where LOD asset files will be exported.
            stem: File stem name (e.g. 'mesh' -> 'mesh_lod0.glb').
            export_obj: Whether to also export Wavefront OBJ alongside GLB.

        Returns:
            List of LODLevelInfo contracts.
        """
        output_dir = Path(output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        lod_records: List[LODLevelInfo] = []
        master_mesh = _validate_and_clean_mesh(mesh.copy())
        master_faces = len(master_mesh.faces)
        attrs = _extract_visual_attributes(master_mesh)

        for idx, ratio in enumerate(self.lod_ratios):
            target_faces = max(12, int(round(master_faces * ratio)))

            if idx == 0 or target_faces >= master_faces or master_faces == 0:
                lod_mesh = master_mesh.copy()
                chamfer_error = 0.0
            else:
                lod_mesh, chamfer_error = _decimate_single_level(
                    master_mesh=master_mesh,
                    target_faces=target_faces,
                    attrs=attrs,
                    lod_label=idx,
                )

            glb_path = output_dir / f"{stem}_lod{idx}.glb"
            lod_mesh.export(str(glb_path))

            if export_obj:
                obj_path = output_dir / f"{stem}_lod{idx}.obj"
                try:
                    lod_mesh.export(str(obj_path))
                except Exception:
                    pass

            rec = LODLevelInfo(
                lod_level=idx,
                target_ratio=round(ratio, 4),
                vertex_count=len(lod_mesh.vertices),
                face_count=len(lod_mesh.faces),
                mesh_path=str(glb_path),
                geometric_error_chamfer=round(chamfer_error, 6),
            )
            lod_records.append(rec)
            logger.info(
                f"[LOD {idx}] Target ratio: {ratio:.2f} | Faces: {len(lod_mesh.faces):,} "
                f"({len(lod_mesh.vertices):,} V) | Chamfer error: {chamfer_error:.6f}"
            )

        return lod_records


def generate_lod_hierarchy(
    mesh: trimesh.Trimesh,
    min_faces: int = MIN_LOD_FACES,
    small_mesh_threshold: int = SMALL_MESH_FACE_THRESHOLD,
) -> Dict[int, trimesh.Trimesh]:
    """Convenience function returning LOD0..LOD3 Trimesh dict for an input mesh."""
    return LODGenerator().generate_lod_hierarchy(
        mesh=mesh,
        min_faces=min_faces,
        small_mesh_threshold=small_mesh_threshold,
    )
