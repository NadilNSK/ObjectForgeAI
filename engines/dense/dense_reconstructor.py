"""
engines/dense/dense_reconstructor.py

Master Dense 3D Reconstruction Pipeline Coordinator for ObjectForge AI.
Coordinates Structure-from-Motion poses, multi-view stereo depth estimation,
depth map fusion, Screened Poisson / Delaunay surface meshing, conservative
manifold cleanup, and multi-format asset export.
"""

import json
import time
import uuid
from pathlib import Path
from typing import List, Optional, Union, Dict, Any, Tuple

import numpy as np

try:
    import psutil
except ImportError:
    psutil = None

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    CameraPose,
    MeshGeometryMetrics,
    DenseReconstructionResult,
)
from engines.photogrammetry.sparse_reconstructor import SparseReconstructor
from engines.dense.stereo_fusion import DenseStereoFusion
from engines.dense.meshing import SurfaceReconstructor


class DenseReconstructor:
    """Master end-to-end coordinator for Dense 3D Reconstruction & Mesh Generation."""

    def __init__(
        self,
        sfm_engine: str = "auto",
        device: str = "cpu",
        poisson_depth: int = 8,
        target_faces: Optional[int] = 20000,
    ):
        self.sfm_engine = sfm_engine
        self.device = device
        self.poisson_depth = poisson_depth
        self.target_faces = target_faces

        self.sparse_reconstructor = SparseReconstructor(preferred_engine=sfm_engine, device=device)
        self.stereo_fusion = DenseStereoFusion()
        self.mesher = SurfaceReconstructor(poisson_depth=poisson_depth)

    def reconstruct_dense_from_directory(
        self,
        image_dir: Union[str, Path],
        output_dir: Union[str, Path],
        mask_dir: Optional[Union[str, Path]] = None,
        meshing_method: str = "auto",
        verify_with_blender: bool = True,
    ) -> DenseReconstructionResult:
        """Execute end-to-end photogrammetric reconstruction from image directory to 3D mesh."""
        img_p = Path(image_dir).resolve()
        if (img_p / "images").is_dir() and not any(img_p.glob("*.jpg")) and not any(img_p.glob("*.png")):
            if mask_dir is None and (img_p / "masks").is_dir():
                mask_dir = img_p / "masks"
            img_p = img_p / "images"

        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        job_id = f"dense_{uuid.uuid4().hex[:8]}"

        def get_mem_mb() -> float:
            if psutil is not None:
                try:
                    return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
                except Exception:
                    pass
            return 0.0

        # Start timing
        t0 = time.perf_counter()

        error_messages: List[str] = []

        # 1. Step 1: Camera Pose Estimation (Structure-from-Motion)
        print(f"\n[Dense Pipeline] Step 1: Estimating 6DoF camera poses for {img_p.name}...")
        sfm_out = out_p / "sfm"
        sfm_result = self.sparse_reconstructor.reconstruct_from_directory(
            image_dir=img_p,
            output_dir=sfm_out,
            mask_dir=mask_dir,
            engine_override=self.sfm_engine,
        )

        total_input_views = sfm_result.total_input_views
        reg_views = sfm_result.registered_views_count
        sparse_pts_count = sfm_result.point_cloud_size

        if sfm_result.status != ProcessingStatus.COMPLETED or reg_views < 2:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()

            err = "Camera pose estimation failed to register sufficient views for dense stereopsis."
            error_messages.append(err)
            if sfm_result.error_messages:
                error_messages.extend(sfm_result.error_messages)

            failed_res = DenseReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                total_input_views=total_input_views,
                registered_views_count=reg_views,
                sparse_points_count=sparse_pts_count,
                dense_points_count=0,
                engine_used="stereo_sgbm_poisson",
                device_used=self.device,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 2. Step 2: Dense Multi-View Stereo Depth Fusion
        print(f"\n[Dense Pipeline] Step 2: Multi-View Stereo depth estimation & point cloud fusion...")
        mvs_out = out_p / "dense"
        mvs_out.mkdir(parents=True, exist_ok=True)

        # Collect image paths from camera poses
        valid_img_paths = [img_p / pose.evidence_id for pose in sfm_result.camera_poses]
        mask_paths = None
        if mask_dir:
            m_p = Path(mask_dir).resolve()
            if m_p.exists():
                mask_paths = {f.name: f for f in m_p.glob("*.png")}

        # Extract sparse tie points from SfM if available
        sparse_pts = None
        sparse_cls = None
        if sfm_result.sparse_ply_path and Path(sfm_result.sparse_ply_path).exists():
            try:
                import trimesh
                pcd = trimesh.load(str(sfm_result.sparse_ply_path))
                if hasattr(pcd, "vertices") and len(pcd.vertices) > 0:
                    sparse_pts = np.array(pcd.vertices, dtype=np.float32)
                    if hasattr(pcd, "visual") and hasattr(pcd.visual, "vertex_colors"):
                        sparse_cls = np.array(pcd.visual.vertex_colors[:, :3], dtype=np.uint8)
            except Exception:
                pass

        dense_ply_path, fused_pts, fused_nls, fused_cls = self.stereo_fusion.fuse_from_paths(
            image_paths=valid_img_paths,
            camera_poses=sfm_result.camera_poses,
            work_dir=mvs_out,
            mask_paths=mask_paths,
            sparse_points=sparse_pts,
            sparse_colors=sparse_cls,
        )

        dense_count = len(fused_pts)
        if dense_count < 10:
            duration = time.perf_counter() - t0
            peak_mem = get_mem_mb()

            err = "Stereo depth fusion produced insufficient dense 3D points for surface reconstruction."
            error_messages.append(err)

            failed_res = DenseReconstructionResult(
                id=job_id,
                status=ProcessingStatus.FAILED,
                dense_ply_path=str(dense_ply_path),
                total_input_views=total_input_views,
                registered_views_count=reg_views,
                sparse_points_count=sparse_pts_count,
                dense_points_count=dense_count,
                engine_used="stereo_sgbm_poisson",
                device_used=self.device,
                execution_duration_seconds=round(duration, 2),
                memory_peak_mb=peak_mem,
                error_messages=error_messages,
            )
            self._save_summary_manifest(failed_res, out_p)
            return failed_res

        # 3. Step 3: Surface Reconstruction & Mesh Generation
        print(f"\n[Dense Pipeline] Step 3: Reconstructing surface mesh ({meshing_method})...")
        mesh_out = out_p / "mesh"
        mesh_out.mkdir(parents=True, exist_ok=True)

        mesh_ply, mesh_obj, mesh_glb, metrics, actual_method = self.mesher.reconstruct_surface_mesh(
            point_cloud_ply=dense_ply_path,
            output_dir=mesh_out,
            method=meshing_method,
            target_faces=self.target_faces,
            verify_with_blender=verify_with_blender,
        )

        duration = time.perf_counter() - t0
        peak_mem = get_mem_mb()

        status = ProcessingStatus.COMPLETED if metrics.face_count > 0 else ProcessingStatus.FAILED

        result = DenseReconstructionResult(
            id=job_id,
            status=status,
            dense_ply_path=str(dense_ply_path),
            mesh_ply_path=str(mesh_ply),
            mesh_obj_path=str(mesh_obj),
            mesh_glb_path=str(mesh_glb),
            dense_points_count=dense_count,
            sparse_points_count=sparse_pts_count,
            registered_views_count=reg_views,
            total_input_views=total_input_views,
            geometry_metrics=metrics,
            meshing_method=actual_method,
            engine_used=f"stereo_sgbm_{actual_method}",
            device_used=self.device,
            execution_duration_seconds=round(duration, 2),
            memory_peak_mb=peak_mem,
            error_messages=error_messages,
        )

        self._save_summary_manifest(result, out_p)
        return result

    def _save_summary_manifest(self, result: DenseReconstructionResult, out_dir: Path) -> None:
        """Export serialized summary manifest and geometry metrics JSON."""
        summary_path = out_dir / "dense_reconstruction_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))

        if result.geometry_metrics:
            metrics_path = out_dir / "geometry_metrics.json"
            with open(metrics_path, "w", encoding="utf-8") as f:
                f.write(result.geometry_metrics.model_dump_json(indent=2))
