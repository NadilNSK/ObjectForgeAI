"""
engines/texture/textured_reconstructor.py

Master Textured 3D Reconstruction Pipeline Coordinator for ObjectForge AI (Phase 01C.7).
Coordinates:
1. Camera Pose Registration (Structure-from-Motion)
2. Mesh Ingestion / Dense Surface Reconstruction
3. UV Unwrapping & Parameterization (Blender Smart Project / Conformal Box)
4. Multi-View Photograph Projection, Visibility Analysis & Exposure-Compensated Blending
5. PBR Material Map Baking (Albedo, Normal, Roughness)
6. Multi-Format Asset Export (GLB, OBJ/MTL, BLEND) and Headless Blender Viewport Preview Rendering
"""

import json
import time
import uuid
from pathlib import Path
from typing import List, Optional, Union, Dict, Any, Tuple

import numpy as np
import trimesh

try:
    import psutil
except ImportError:
    psutil = None

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    CameraPose,
    TextureAtlasInfo,
    ProvenanceBreakdown,
    MeshGeometryMetrics,
    TexturedReconstructionResult,
)
from engines.photogrammetry.sparse_reconstructor import SparseReconstructor
from engines.dense.dense_reconstructor import DenseReconstructor
from engines.dense.meshing import SurfaceReconstructor
from engines.texture.uv_unwrapper import UVUnwrapper
from engines.texture.texture_projector import TextureProjector
from engines.texture.material_generator import MaterialGenerator


class TexturedReconstructor:
    """Master end-to-end coordinator for UV Mapping and Texture Reconstruction."""

    def __init__(
        self,
        sfm_engine: str = "auto",
        device: str = "cpu",
        texture_resolution: Tuple[int, int] = (1024, 1024),
        unwrap_method: str = "auto",
    ):
        self.sfm_engine = sfm_engine
        self.device = device
        self.texture_resolution = texture_resolution
        self.unwrap_method = unwrap_method

        self.sparse_reconstructor = SparseReconstructor(preferred_engine=sfm_engine, device=device)
        self.dense_reconstructor = DenseReconstructor(sfm_engine=sfm_engine, device=device)
        self.unwrapper = UVUnwrapper()
        self.projector = TextureProjector(texture_resolution=texture_resolution)
        self.material_gen = MaterialGenerator()

    def reconstruct_textured_from_directory(
        self,
        image_dir: Union[str, Path],
        output_dir: Union[str, Path],
        mesh_path: Optional[Union[str, Path]] = None,
        mask_dir: Optional[Union[str, Path]] = None,
        verify_with_blender: bool = True,
    ) -> TexturedReconstructionResult:
        """
        Execute full photogrammetric texture reconstruction from photographs and mesh.
        """
        img_p = Path(image_dir).resolve()
        if (img_p / "images").is_dir() and not any(img_p.glob("*.jpg")) and not any(img_p.glob("*.png")):
            if mask_dir is None and (img_p / "masks").is_dir():
                mask_dir = img_p / "masks"
            img_p = img_p / "images"

        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        job_id = f"tex_{uuid.uuid4().hex[:8]}"

        def get_mem_mb() -> float:
            if psutil is not None:
                try:
                    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
                except Exception:
                    pass
            return 0.0

        t0 = time.perf_counter()
        error_messages: List[str] = []

        # 1. Step 1: Recover Camera Poses via SfM
        print(f"\n[Textured Pipeline] Step 1: Resolving camera poses for {img_p.name}...")
        sfm_out = out_p / "sfm"
        sfm_result = self.sparse_reconstructor.reconstruct_from_directory(
            image_dir=img_p,
            output_dir=sfm_out,
            mask_dir=mask_dir,
            engine_override=self.sfm_engine,
        )

        total_input_views = sfm_result.total_input_views
        reg_views = sfm_result.registered_views_count

        if sfm_result.status != ProcessingStatus.COMPLETED or reg_views < 2:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()
            err = "Camera pose estimation failed to register sufficient views for texture reconstruction."
            error_messages.append(err)
            if sfm_result.error_messages:
                error_messages.extend(sfm_result.error_messages)

            failed_res = TexturedReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                total_input_views=total_input_views,
                registered_views_count=reg_views,
                engine_used="blender_uv_multiview_blend",
                device_used=self.device,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 2. Step 2: Ingest or Reconstruct 3D Surface Geometry
        target_mesh = None
        if mesh_path and Path(mesh_path).exists():
            print(f"[Textured Pipeline] Step 2: Loading supplied surface geometry from {mesh_path}...")
            loaded = trimesh.load(str(mesh_path))
            if isinstance(loaded, trimesh.Scene):
                target_mesh = trimesh.util.concatenate([g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)])
            elif isinstance(loaded, trimesh.Trimesh):
                target_mesh = loaded

        if target_mesh is None or len(target_mesh.faces) == 0:
            print(f"[Textured Pipeline] Step 2: Generating dense 3D surface mesh from registered views...")
            dense_out = out_p / "dense_geometry"
            dense_res = self.dense_reconstructor.reconstruct_dense_from_directory(
                image_dir=img_p,
                output_dir=dense_out,
                mask_dir=mask_dir,
                verify_with_blender=False,
            )
            if dense_res.status != ProcessingStatus.COMPLETED or not dense_res.mesh_ply_path:
                duration = time.perf_counter() - t0
                peak_mem = get_mem_mb()
                err = "Dense geometry reconstruction failed to generate mesh for texturing."
                error_messages.append(err)
                failed_res = TexturedReconstructionResult(
                    id=job_id,
                    status=ProcessingStatus.FAILED,
                    total_input_views=total_input_views,
                    registered_views_count=reg_views,
                    engine_used="blender_uv_multiview_blend",
                    device_used=self.device,
                    execution_duration_seconds=round(duration, 2),
                    memory_peak_mb=peak_mem,
                    error_messages=error_messages,
                )
                self._save_summary_manifest(failed_res, out_p)
                return failed_res

            target_mesh = trimesh.load(str(dense_res.mesh_ply_path))

        # 3. Step 3: UV Unwrapping & Parameterization
        print(f"\n[Textured Pipeline] Step 3: Unwrapping UV coordinates ({self.unwrap_method})...")
        unwrapped_mesh, actual_unwrap = self.unwrapper.unwrap(
            mesh=target_mesh,
            method=self.unwrap_method,
            work_dir=out_p,
        )

        # 4. Step 4: Photograph Projection & Texture Blending
        print(f"\n[Textured Pipeline] Step 4: Projecting multi-view photographic evidence onto UV atlas...")
        image_files = [img_p / pose.evidence_id for pose in sfm_result.camera_poses]
        mask_files = None
        if mask_dir:
            m_dir = Path(mask_dir).resolve()
            if m_dir.exists():
                mask_files = {p.name: p for p in m_dir.glob("*.*") if p.suffix.lower() in [".png", ".jpg", ".jpeg"]}

        albedo_rgb, tex_info, provenance, diagnostics = self.projector.project_and_bake(
            mesh=unwrapped_mesh,
            image_paths=image_files,
            camera_poses=sfm_result.camera_poses,
            mask_paths=mask_files,
        )
        tex_info.uv_unwrapper_used = actual_unwrap

        # 5. Step 5: PBR Material Map Generation & Asset Export
        print(f"\n[Textured Pipeline] Step 5: Baking PBR maps and packaging 3D assets...")
        assets_dir = out_p / "textured_mesh"
        assets = self.material_gen.export_textured_assets(
            mesh=unwrapped_mesh,
            albedo_rgb=albedo_rgb,
            output_dir=assets_dir,
            stem="mesh_textured",
            verify_with_blender=verify_with_blender,
        )

        tex_info.albedo_path = str(assets["albedo"]) if assets["albedo"] else None
        tex_info.normal_path = str(assets["normal"]) if assets["normal"] else None
        tex_info.roughness_path = str(assets["roughness"]) if assets["roughness"] else None

        # Calculate final geometry metrics
        metrics = SurfaceReconstructor.compute_mesh_metrics(unwrapped_mesh)

        duration = time.perf_counter() - t0
        peak_mem = get_mem_mb()

        result = TexturedReconstructionResult(
            id=job_id,
            status=ProcessingStatus.COMPLETED,
            mesh_glb_path=str(assets["glb"]) if assets.get("glb") else None,
            mesh_obj_path=str(assets["obj"]) if assets.get("obj") else None,
            mesh_mtl_path=str(assets["mtl"]) if assets.get("mtl") else None,
            blend_path=str(assets["blend"]) if assets.get("blend") else None,
            texture_atlas=tex_info,
            provenance=provenance,
            geometry_metrics=metrics,
            registered_views_count=reg_views,
            total_input_views=total_input_views,
            engine_used=f"{actual_unwrap}_multiview_blend",
            device_used=self.device,
            execution_duration_seconds=round(duration, 2),
            memory_peak_mb=peak_mem,
            error_messages=error_messages,
        )

        self._save_summary_manifest(result, out_p, diagnostics)
        return result

    def _save_summary_manifest(
        self,
        result: TexturedReconstructionResult,
        out_dir: Path,
        diagnostics: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Export serialized summary manifest JSON."""
        summary_path = out_dir / "textured_reconstruction_summary.json"
        data = result.model_dump()
        if diagnostics:
            data["diagnostics"] = diagnostics

        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
