"""
engines/photogrammetry/colmap_adapter.py

PyCOLMAP Adapter for ObjectForge AI.
Wraps pycolmap for feature extraction, exhaustive matching with epipolar verification,
incremental mapping, bundle adjustment, camera pose extraction, and sparse PLY export.
"""

import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import numpy as np

try:
    import pycolmap
    PYCOLMAP_AVAILABLE = True
except Exception:
    pycolmap = None
    PYCOLMAP_AVAILABLE = False

from packages.contracts.models import CameraPose, CoverageReport


class ColmapAdapter:
    """Manages COLMAP Structure-from-Motion workflow via pycolmap."""

    def __init__(self, device: str = "cpu"):
        self.device = device
        self.pycolmap_device = pycolmap.Device.cpu if (pycolmap and device == "cpu") else getattr(pycolmap, "Device", None)

    @staticmethod
    def is_available() -> bool:
        """Check whether pycolmap is installed and functional."""
        return PYCOLMAP_AVAILABLE

    def run_reconstruction(
        self,
        image_dir: Path,
        work_dir: Path,
        camera_mode: str = "AUTO",
    ) -> Optional[Any]:
        """Run full PyCOLMAP SfM pipeline: feature extraction, matching, and incremental mapping."""
        if not PYCOLMAP_AVAILABLE:
            raise RuntimeError("pycolmap is not installed or available in current environment.")

        work_dir = Path(work_dir).resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        db_path = work_dir / "colmap.db"
        sparse_dir = work_dir / "sparse"
        sparse_dir.mkdir(parents=True, exist_ok=True)

        # Remove existing db if present to ensure clean run
        if db_path.exists():
            db_path.unlink()

        # Check if directory has sufficient images
        supported_exts = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
        images = [p for p in image_dir.glob("*") if p.is_file() and p.suffix.lower() in supported_exts]
        if len(images) < 2:
            return None

        # 1. Feature Extraction
        dev = pycolmap.Device.cpu if self.device == "cpu" else pycolmap.Device.auto
        cam_mode = getattr(pycolmap.CameraMode, camera_mode, pycolmap.CameraMode.AUTO)

        extraction_opts = pycolmap.FeatureExtractionOptions()
        extraction_opts.max_image_size = 1600
        extraction_opts.sift.first_octave = 0

        try:
            pycolmap.extract_features(
                database_path=str(db_path),
                image_path=str(image_dir),
                camera_mode=cam_mode,
                extraction_options=extraction_opts,
                device=dev,
            )
        except Exception as e:
            raise RuntimeError(f"PyCOLMAP feature extraction failed: {e}") from e

        # 2. Exhaustive Feature Matching with Two-View Epipolar Verification
        try:
            pycolmap.match_exhaustive(
                database_path=str(db_path),
                device=dev,
            )
        except Exception as e:
            raise RuntimeError(f"PyCOLMAP feature matching failed: {e}") from e

        # 3. Incremental Mapping (Resectioning, Triangulation, Bundle Adjustment)
        try:
            pipeline_opts = pycolmap.IncrementalPipelineOptions()
            pipeline_opts.min_num_matches = 15
            pipeline_opts.min_model_size = 3
            reconstructions = pycolmap.incremental_mapping(
                database_path=str(db_path),
                image_path=str(image_dir),
                output_path=str(sparse_dir),
                options=pipeline_opts,
            )
        except Exception as e:
            raise RuntimeError(f"PyCOLMAP incremental mapping failed: {e}") from e

        if not reconstructions or len(reconstructions) == 0:
            return None

        # Return primary reconstruction (index 0 is largest component)
        primary_rec = reconstructions[0]
        return primary_rec

    def parse_reconstruction(
        self,
        rec: Any,
        total_input_images: int,
        work_dir: Path,
    ) -> Tuple[List[CameraPose], CoverageReport, Path]:
        """Convert pycolmap.Reconstruction into domain contract instances and export PLY."""
        work_dir.mkdir(parents=True, exist_ok=True)
        ply_path = work_dir / "sparse_point_cloud.ply"

        # Export PLY using PyCOLMAP native exporter
        try:
            rec.export_PLY(str(ply_path))
        except Exception:
            # Fallback point cloud extraction if export_PLY fails
            self._write_fallback_ply(rec, ply_path)

        # Write text format for compatibility (cameras.txt, images.txt, points3D.txt)
        text_dir = work_dir / "colmap_text"
        text_dir.mkdir(parents=True, exist_ok=True)
        try:
            rec.write_text(str(text_dir))
        except Exception:
            pass

        # Extract Camera Poses
        camera_poses: List[CameraPose] = []
        global_mean_error = rec.compute_mean_reprojection_error() if hasattr(rec, "compute_mean_reprojection_error") else 0.0

        for img_id, img in rec.images.items():
            cam = rec.cameras.get(img.camera_id)
            if cam is None:
                continue

            # Rotation matrix (3x3)
            r_mat = img.cam_from_world.rotation.matrix().tolist()
            # Translation vector (3)
            t_vec = [float(v) for v in img.cam_from_world.translation]

            # Intrinsics
            focal_len = float(cam.mean_focal_length) if hasattr(cam, "mean_focal_length") else float(cam.focal_length_x)
            focal_len = max(1.0, focal_len)
            cx = float(cam.principal_point_x) if hasattr(cam, "principal_point_x") else float(cam.width / 2.0)
            cy = float(cam.principal_point_y) if hasattr(cam, "principal_point_y") else float(cam.height / 2.0)

            # Matched inliers
            inliers = int(img.num_points3D) if hasattr(img, "num_points3D") else int(img.num_points2D)

            pose = CameraPose(
                evidence_id=img.name,
                rotation_matrix=r_mat,
                translation_vector=t_vec,
                focal_length_pixels=round(focal_len, 2),
                principal_point=(round(cx, 2), round(cy, 2)),
                reprojection_error_pixels=round(float(global_mean_error), 4),
                matched_features_count=inliers,
            )
            camera_poses.append(pose)

        # Sort poses by evidence_id
        camera_poses.sort(key=lambda p: p.evidence_id)

        # Build Coverage Report
        registered_count = len(camera_poses)
        unregistered_count = max(0, total_input_images - registered_count)
        coverage_percent = float(round((registered_count / total_input_images) * 100.0, 1)) if total_input_images > 0 else 0.0
        is_ready = (registered_count >= 6) and (coverage_percent >= 60.0)

        # Estimate missing sectors
        missing_angles: List[str] = []
        if registered_count < total_input_images * 0.7:
            missing_angles.append("missing_peripheral_views")
        if registered_count < 8:
            missing_angles.append("sparse_orbital_coverage")

        coverage_report = CoverageReport(
            registered_views_count=registered_count,
            unregistered_views_count=unregistered_count,
            estimated_coverage_percent=coverage_percent,
            missing_viewpoint_angles=missing_angles,
            is_reconstruction_ready=is_ready,
        )

        return camera_poses, coverage_report, ply_path

    @staticmethod
    def _write_fallback_ply(rec: Any, output_ply: Path) -> None:
        """Write ASCII PLY file from points3D dict in Reconstruction."""
        pts = []
        colors = []
        for pid, pt in rec.points3D.items():
            pts.append([float(pt.xyz[0]), float(pt.xyz[1]), float(pt.xyz[2])])
            col = [int(c) for c in pt.color] if hasattr(pt, "color") else [200, 200, 200]
            colors.append(col)

        n = len(pts)
        with open(output_ply, "w", encoding="utf-8") as f:
            f.write("ply\nformat ascii 1.0\n")
            f.write(f"element vertex {n}\n")
            f.write("property float x\nproperty float y\nproperty float z\n")
            f.write("property uchar red\nproperty uchar green\nproperty uchar blue\n")
            f.write("end_header\n")
            for i in range(n):
                p = pts[i]
                c = colors[i]
                f.write(f"{p[0]:.6f} {p[1]:.6f} {p[2]:.6f} {c[0]} {c[1]} {c[2]}\n")
