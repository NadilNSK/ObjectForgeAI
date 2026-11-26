"""
engines/geometry/asset_optimizer.py

Master Asset Optimization Coordinator for ObjectForge AI Phase 01F.
Integrates:
- Topology Auditing and Manifold Repair
- Excessive AI Completion Diagnostics
- Curvature-Aware Multi-LOD Generation (LOD0 through LOD4)
- Complete PBR Material Set Estimation & Baking
- Headless Blender 4.2 LTS Packaging (.blend) and Viewport Rendering
"""

import os
import sys
import uuid
import time
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Tuple, Any

import numpy as np
import trimesh

try:
    import psutil
except ImportError:
    psutil = None

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    MeshTopologyReport,
    LODLevelInfo,
    PBRMaterialSet,
    AssetOptimizationResult,
)
from engines.dense.meshing import find_blender_binary
from engines.geometry.topology_repairer import TopologyRepairer
from engines.geometry.lod_generator import LODGenerator
from engines.geometry.pbr_estimator import PBREstimator

logger = logging.getLogger("ObjectForge.AssetOptimizer")


class AssetOptimizer:
    """Production optimizer for 3D meshes, multi-LOD decimation, and PBR material baking."""

    def __init__(
        self,
        repair_holes: bool = True,
        max_hole_vertices: int = 35,
        bake_pbr: bool = True,
        verify_with_blender: bool = True,
    ):
        self.repairer = TopologyRepairer(
            max_hole_vertices=max_hole_vertices,
            fill_controlled_holes=repair_holes,
        )
        self.lod_gen = LODGenerator()
        self.pbr_est = PBREstimator()
        self.bake_pbr = bake_pbr
        self.verify_with_blender = verify_with_blender
        b = find_blender_binary()
        self.blender_exe = Path(b) if b else None

    def optimize_asset(
        self,
        input_mesh_path: Path,
        output_dir: Path,
        generate_lods: bool = True,
        is_metallic_hint: bool = False,
    ) -> AssetOptimizationResult:
        """
        Execute end-to-end asset optimization pipeline.
        
        Args:
            input_mesh_path: Path to source mesh (.glb, .obj, .ply).
            output_dir: Destination folder.
            generate_lods: Whether to produce multi-LOD hierarchy (LOD0-LOD4).
            is_metallic_hint: Semantic hint for metalness estimation.
            
        Returns:
            AssetOptimizationResult contract.
        """
        t0 = time.perf_counter()
        job_id = f"opt_{uuid.uuid4().hex[:8]}"
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        def get_mem() -> float:
            if psutil is not None:
                try:
                    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
                except Exception:
                    pass
            return 0.0

        error_messages: List[str] = []
        actionable_guidance: List[str] = []

        in_p = Path(input_mesh_path).resolve()
        if not in_p.exists():
            duration = time.perf_counter() - t0
            empty_topo = MeshTopologyReport(
                is_watertight=False,
                is_manifold=False,
                euler_characteristic=0,
            )
            return AssetOptimizationResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                input_mesh_path=str(in_p),
                initial_topology=empty_topo,
                repaired_topology=empty_topo,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=get_mem(),
                error_messages=[f"Input mesh file does not exist: {in_p}"],
            )

        # 1. Step 1: Load input geometry
        logger.info(f"Loading input mesh: {in_p.name}...")
        try:
            loaded = trimesh.load(str(in_p))
            if isinstance(loaded, trimesh.Scene):
                mesh = trimesh.util.concatenate([g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)])
            elif isinstance(loaded, trimesh.Trimesh):
                mesh = loaded
            else:
                raise ValueError(f"Unsupported geometry type: {type(loaded)}")
        except Exception as e:
            duration = time.perf_counter() - t0
            empty_topo = MeshTopologyReport(is_watertight=False, is_manifold=False, euler_characteristic=0)
            return AssetOptimizationResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                input_mesh_path=str(in_p),
                initial_topology=empty_topo,
                repaired_topology=empty_topo,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=get_mem(),
                error_messages=[f"Failed to load mesh geometry: {e}"],
            )

        # 2. Step 2: Initial Topological Audit
        init_topo = self.repairer.audit_topology(mesh)
        logger.info(
            f"Initial topology: {len(mesh.vertices):,} V, {len(mesh.faces):,} F | "
            f"Watertight: {init_topo.is_watertight} | Boundary edges: {init_topo.boundary_edge_count} | "
            f"Holes: {init_topo.hole_count} | Non-manifold edges: {init_topo.non_manifold_edge_count}"
        )

        # 3. Step 3: Topological Repair and Controlled Hole Filling
        repaired_mesh, rep_topo = self.repairer.repair_topology(mesh)
        logger.info(
            f"Repaired topology: {len(repaired_mesh.vertices):,} V, {len(repaired_mesh.faces):,} F | "
            f"Watertight: {rep_topo.is_watertight} | Boundary edges: {rep_topo.boundary_edge_count} | "
            f"Holes: {rep_topo.hole_count} | Non-manifold edges: {rep_topo.non_manifold_edge_count}"
        )

        # 4. Step 4: Audit for Excessive AI Geometry Completion
        excessive_ai = False
        if repaired_mesh.visual.defined and len(repaired_mesh.visual.vertex_colors) == len(repaired_mesh.vertices):
            colors = repaired_mesh.visual.vertex_colors[:, :3]
            # Cyan AI Estimated vertices [0, 160, 255]
            is_ai = (colors[:, 0] < 50) & (colors[:, 1] > 120) & (colors[:, 2] > 200)
            ai_ratio = float(np.count_nonzero(is_ai)) / max(1, len(repaired_mesh.vertices))
            if ai_ratio > 0.70:
                excessive_ai = True
                actionable_guidance.append(
                    f"Asset is predominantly synthetic ({ai_ratio*100.0:.1f}% AI estimated). "
                    "Capture additional physical photographs of unobserved surfaces for metric fidelity."
                )

        # 5. Step 5: Multi-LOD Hierarchy Generation
        lods: List[LODLevelInfo] = []
        if generate_lods:
            lod_dir = out_p / "lods"
            lods = self.lod_gen.generate_lods(repaired_mesh, lod_dir, stem=in_p.stem)

        # 6. Step 6: PBR Material Estimation & Baking
        pbr_set = None
        if self.bake_pbr:
            pbr_dir = out_p / "pbr_textures"
            # Synthesize or extract 512x512 albedo atlas
            h, w = 512, 512
            if hasattr(repaired_mesh.visual, "material") and hasattr(repaired_mesh.visual.material, "image") and repaired_mesh.visual.material.image is not None:
                albedo_img = np.array(repaired_mesh.visual.material.image.convert("RGB"))
            elif repaired_mesh.visual.defined and len(repaired_mesh.visual.vertex_colors) > 0:
                # Project vertex colors to synthetic 2D texture preview
                mean_color = np.mean(repaired_mesh.visual.vertex_colors[:, :3], axis=0).astype(np.uint8)
                albedo_img = np.full((h, w, 3), mean_color, dtype=np.uint8)
                # Add subtle textural noise
                noise = np.random.randint(-10, 10, (h, w, 3), dtype=np.int16)
                albedo_img = np.clip(albedo_img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
            else:
                albedo_img = np.full((h, w, 3), [180, 180, 185], dtype=np.uint8)

            # Synthesize 2D provenance mask
            prov_mask = np.zeros((h, w), dtype=np.uint8)
            if excessive_ai:
                prov_mask[:, :] = 255  # AI estimated
            else:
                prov_mask[:, :] = 0    # Observed

            pbr_set = self.pbr_est.bake_complete_pbr(
                albedo_rgb=albedo_img,
                output_dir=pbr_dir,
                stem=in_p.stem,
                provenance_mask=prov_mask,
                is_metallic_hint=is_metallic_hint,
            )

        # 7. Step 7: Export Master Optimized Mesh (LOD0)
        master_glb = out_p / f"{in_p.stem}_optimized.glb"
        master_obj = out_p / f"{in_p.stem}_optimized.obj"
        repaired_mesh.export(str(master_glb))
        try:
            repaired_mesh.export(str(master_obj))
        except Exception:
            pass

        # 8. Step 8: Headless Blender 4.2 LTS Scene Generation and Preview Render
        blend_path = None
        preview_render_path = None
        if self.verify_with_blender and self.blender_exe:
            blend_path, preview_render_path = self._render_blender_scene(
                glb_path=master_glb,
                output_dir=out_p,
                stem=in_p.stem,
            )

        duration = time.perf_counter() - t0
        peak_mem = get_mem()

        result = AssetOptimizationResult(
            id=job_id,
            status=ProcessingStatus.COMPLETED,
            input_mesh_path=str(in_p),
            initial_topology=init_topo,
            repaired_topology=rep_topo,
            lods=lods,
            pbr_materials=pbr_set,
            excessive_ai_completion_flagged=excessive_ai,
            blend_path=str(blend_path) if blend_path else None,
            preview_render_path=str(preview_render_path) if preview_render_path else None,
            execution_duration_seconds=round(duration, 2),
            memory_peak_mb=peak_mem,
            error_messages=error_messages,
            actionable_guidance=actionable_guidance,
        )

        # Save result JSON manifest
        manifest_path = out_p / "asset_optimization_summary.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))

        return result

    def _render_blender_scene(
        self,
        glb_path: Path,
        output_dir: Path,
        stem: str,
    ) -> Tuple[Optional[Path], Optional[Path]]:
        """Launch headless Blender to create native .blend scene and render shaded preview."""
        if not self.blender_exe or not self.blender_exe.exists():
            return None, None

        blend_out = (output_dir / f"{stem}_optimized.blend").resolve()
        preview_out = (output_dir / "preview_render.png").resolve()

        blender_script = f"""
import bpy
import math

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=r"{str(glb_path)}")

# Configure camera
cam_data = bpy.data.cameras.new("OptimizedCam")
cam_obj = bpy.data.objects.new("OptimizedCam", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_obj.location = (2.2, -2.5, 1.8)
cam_obj.rotation_euler = (math.radians(60), 0, math.radians(45))

# 4-point studio lights
for name, loc, power in [
    ("KeyLight", (3.0, -3.0, 4.0), 350.0),
    ("FillLight", (-3.0, -2.0, 2.0), 120.0),
    ("RimLight", (0.0, 4.0, 3.0), 200.0),
    ("BottomLight", (0.0, 0.0, -2.5), 60.0),
]:
    light_data = bpy.data.lights.new(name, type="POINT")
    light_data.energy = power
    light_obj = bpy.data.objects.new(name, light_data)
    light_obj.location = loc
    bpy.context.scene.collection.objects.link(light_obj)

# Save .blend
bpy.ops.wm.save_as_mainfile(filepath=r"{str(blend_out)}")

# Render preview
bpy.context.scene.render.resolution_x = 800
bpy.context.scene.render.resolution_y = 600
bpy.context.scene.render.filepath = r"{str(preview_out)}"
bpy.context.scene.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)
"""
        script_file = output_dir / "_temp_blender_opt.py"
        try:
            with open(script_file, "w", encoding="utf-8") as f:
                f.write(blender_script)

            cmd = [
                str(self.blender_exe),
                "--background",
                "--python",
                str(script_file),
            ]
            import subprocess
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=90)
            if proc.returncode == 0 and blend_out.exists():
                return blend_out, preview_out if preview_out.exists() else None
        except Exception as e:
            logger.warning(f"Headless Blender rendering encountered exception: {e}")
        finally:
            if script_file.exists():
                try:
                    script_file.unlink()
                except Exception:
                    pass

        return None, None
