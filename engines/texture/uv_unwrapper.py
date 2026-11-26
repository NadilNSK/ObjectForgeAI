"""
engines/texture/uv_unwrapper.py

UV Coordinate Parameterization and Chart Layout Engine for ObjectForge AI.
Supports:
1. Primary: High-fidelity non-overlapping Smart UV Project via portable Blender 4.2 LTS headless execution.
2. Secondary / Fallback: Conformal Box / Orthogonal Projection (Pure-Python with zero external dependencies).
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple, Optional, Any

import numpy as np
import trimesh

from engines.dense.meshing import find_blender_binary


class UVUnwrapper:
    """Manages UV unwrapping and parameterization for arbitrary 3D polygonal meshes."""

    def __init__(self, island_margin: float = 0.02, angle_limit_deg: float = 66.0):
        self.island_margin = float(island_margin)
        self.angle_limit_deg = float(angle_limit_deg)
        b = find_blender_binary()
        self.blender_exe = Path(b) if b else None

    def unwrap(
        self,
        mesh: trimesh.Trimesh,
        method: str = "auto",
        work_dir: Optional[Path] = None,
    ) -> Tuple[trimesh.Trimesh, str]:
        """
        Unwrap a 3D mesh and assign normalized [0, 1] UV coordinates to its vertices.
        Returns:
            (unwrapped_mesh, method_used)
        """
        if not isinstance(mesh, trimesh.Trimesh) or len(mesh.vertices) == 0:
            return mesh, "none"

        method_to_try = method.lower()
        if method_to_try == "auto":
            if self.blender_exe and self.blender_exe.exists():
                method_to_try = "blender_smart_project"
            else:
                method_to_try = "conformal_box"

        if method_to_try == "blender_smart_project" and self.blender_exe and self.blender_exe.exists():
            try:
                unwrapped = self._unwrap_blender_smart_project(mesh, work_dir)
                if self._verify_uvs(unwrapped):
                    return unwrapped, "blender_smart_project"
            except Exception as e:
                print(f"[UVUnwrapper] Blender Smart Project encountered non-fatal error: {e}. Falling back to conformal box.")

        # Pure-Python Fallback
        unwrapped = self._unwrap_conformal_box(mesh)
        return unwrapped, "conformal_box"

    def _unwrap_blender_smart_project(
        self,
        mesh: trimesh.Trimesh,
        work_dir: Optional[Path] = None,
    ) -> trimesh.Trimesh:
        """Execute Blender 4.2 LTS headless Smart UV Projection with non-overlapping island packing."""
        with tempfile.TemporaryDirectory(dir=work_dir) as tmp_dir:
            tmp_in = Path(tmp_dir) / "mesh_in.obj"
            tmp_out = Path(tmp_dir) / "mesh_out.obj"

            # Export input mesh as clean OBJ
            mesh.export(str(tmp_in))

            blender_script = f"""
import sys
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)

# Import OBJ
if hasattr(bpy.ops.wm, 'obj_import'):
    bpy.ops.wm.obj_import(filepath=r"{tmp_in}")
else:
    bpy.ops.import_scene.obj(filepath=r"{tmp_in}")

mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
if not mesh_objs:
    print("BLENDER_ERROR: No mesh found.")
    sys.exit(1)

obj = mesh_objs[0]
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Execute Smart UV Project in EDIT mode
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(
    angle_limit={self.angle_limit_deg},
    island_margin={self.island_margin},
    area_weight=0.0,
    correct_aspect=True,
    scale_to_bounds=True
)
bpy.ops.object.mode_set(mode='OBJECT')

# Export OBJ with UVs
if hasattr(bpy.ops.wm, 'obj_export'):
    bpy.ops.wm.obj_export(filepath=r"{tmp_out}", export_uv=True, export_normals=True)
else:
    bpy.ops.export_scene.obj(filepath=r"{tmp_out}", use_uvs=True, use_normals=True)

print("BLENDER_UV_SUCCESS")
"""
            cmd = [
                str(self.blender_exe),
                "--background",
                "--python-expr",
                blender_script,
            ]

            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if res.returncode != 0 or not tmp_out.exists():
                raise RuntimeError(f"Blender Smart UV unwrapping failed (code {res.returncode}): {res.stderr}")

            # Load unwrapped mesh back into host Trimesh
            unwrapped_mesh = trimesh.load(str(tmp_out))
            if isinstance(unwrapped_mesh, trimesh.Scene):
                unwrapped_mesh = trimesh.util.concatenate([g for g in unwrapped_mesh.geometry.values() if isinstance(g, trimesh.Trimesh)])

            return unwrapped_mesh

    def _unwrap_conformal_box(self, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        """
        Pure-Python tri-planar / box UV parameterization fallback.
        Projects vertices according to their dominant face normal direction onto 6 discrete UV atlas quadrants.
        """
        m = mesh.copy()
        vertices = m.vertices.copy()
        normals = m.vertex_normals.copy() if (hasattr(m, "vertex_normals") and len(m.vertex_normals) > 0) else np.zeros_like(vertices)

        # Normalize bounding box into [-0.5, 0.5]^3
        bounds = m.bounds
        extents = bounds[1] - bounds[0]
        max_extent = max(float(np.max(extents)), 1e-6)
        center = (bounds[0] + bounds[1]) / 2.0
        norm_v = (vertices - center) / max_extent

        # Determine dominant axis for each vertex: 0: X, 1: Y, 2: Z
        abs_n = np.abs(normals)
        dominant_axis = np.argmax(abs_n, axis=1)

        uvs = np.zeros((len(vertices), 2), dtype=np.float32)

        # Subdivide atlas into a 3x2 grid of cells (margin 0.02)
        grid_w = 1.0 / 3.0
        grid_h = 1.0 / 2.0
        pad = self.island_margin

        for axis in range(3):
            for sign_idx, sign in enumerate([-1, 1]):
                cell_col = axis
                cell_row = sign_idx
                u_min = cell_col * grid_w + pad
                u_max = (cell_col + 1) * grid_w - pad
                v_min = cell_row * grid_h + pad
                v_max = (cell_row + 1) * grid_h - pad

                # Select vertices belonging to this quadrant
                mask = (dominant_axis == axis) & (np.sign(normals[:, axis]) == sign)
                if not np.any(mask):
                    mask = (dominant_axis == axis)
                if not np.any(mask):
                    continue

                if axis == 0:  # X projection -> use (Y, Z)
                    p_u = norm_v[mask, 1] + 0.5
                    p_v = norm_v[mask, 2] + 0.5
                elif axis == 1:  # Y projection -> use (X, Z)
                    p_u = norm_v[mask, 0] + 0.5
                    p_v = norm_v[mask, 2] + 0.5
                else:  # Z projection -> use (X, Y)
                    p_u = norm_v[mask, 0] + 0.5
                    p_v = norm_v[mask, 1] + 0.5

                p_u = np.clip(p_u, 0.0, 1.0)
                p_v = np.clip(p_v, 0.0, 1.0)

                uvs[mask, 0] = u_min + p_u * (u_max - u_min)
                uvs[mask, 1] = v_min + p_v * (v_max - v_min)

        # Assign UVs to mesh visual
        m.visual = trimesh.visual.TextureVisuals(uv=uvs)
        return m

    @staticmethod
    def _verify_uvs(mesh: trimesh.Trimesh) -> bool:
        """Verify that mesh visual contains valid, non-empty, finite UV coordinates."""
        if not hasattr(mesh, "visual") or mesh.visual is None:
            return False
        if not hasattr(mesh.visual, "uv") or mesh.visual.uv is None:
            return False
        uv = mesh.visual.uv
        if len(uv) == 0:
            return False
        if not np.all(np.isfinite(uv)):
            return False
        return True
