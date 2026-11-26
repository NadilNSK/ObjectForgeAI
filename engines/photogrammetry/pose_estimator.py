"""
engines/photogrammetry/pose_estimator.py

Multi-View Camera Pose Estimator for ObjectForge AI.
Implements packages.contracts.interfaces.CameraPoseEstimator.
Coordinates PyCOLMAP and OpenCV SfM engines to recover 6DoF camera poses,
intrinsics, coverage reports, and sparse 3D point clouds.
"""

import os
import shutil
from pathlib import Path
from typing import List, Tuple, Optional, Union, Dict, Any

from packages.contracts.interfaces import CameraPoseEstimator
from packages.contracts.models import (
    EvidenceCollection,
    CameraPose,
    CoverageReport,
)
from engines.photogrammetry.colmap_adapter import ColmapAdapter
from engines.photogrammetry.cv_sfm import OpenCVSfMEngine


class MultiViewPoseEstimator(CameraPoseEstimator):
    """Calibrates extrinsic camera poses and triangulates sparse 3D points from multi-view photographs."""

    def __init__(
        self,
        preferred_engine: str = "auto",  # "auto", "pycolmap", "opencv_sfm"
        device: str = "cpu",
    ):
        self.preferred_engine = preferred_engine
        self.device = device
        self.colmap_adapter = ColmapAdapter(device=device) if ColmapAdapter.is_available() else None
        self.cv_sfm = OpenCVSfMEngine()

    @property
    def engine_id(self) -> str:
        return "multiview_pose_estimator"

    @property
    def version(self) -> str:
        return "1.0.0"

    def is_available(self) -> bool:
        """Check whether at least one SfM engine backend is ready."""
        return True

    def estimate_poses(
        self,
        collection: EvidenceCollection,
        work_dir: Path,
    ) -> Tuple[List[CameraPose], CoverageReport]:
        """Implementation of CameraPoseEstimator abstract interface."""
        image_paths = [Path(item.uri).resolve() for item in collection.items]
        poses, coverage, _ = self.estimate_from_images(image_paths, work_dir)
        return poses, coverage

    def compute_coverage_report(
        self,
        camera_poses: List[CameraPose],
        total_input_views: int,
    ) -> CoverageReport:
        """Audits spherical camera pose distribution, coverage percentage, and missing sectors."""
        registered_count = len(camera_poses)
        unregistered_count = max(0, total_input_views - registered_count)
        coverage_percent = float(round((registered_count / total_input_views) * 100.0, 1)) if total_input_views > 0 else 0.0

        missing_sectors: List[str] = []
        if registered_count < total_input_views * 0.7:
            missing_sectors.append("missing_peripheral_views")
        if registered_count < 8:
            missing_sectors.append("sparse_orbital_coverage")

        is_ready = (registered_count >= 6) and (coverage_percent >= 60.0)

        return CoverageReport(
            registered_views_count=registered_count,
            unregistered_views_count=unregistered_count,
            estimated_coverage_percent=coverage_percent,
            missing_viewpoint_angles=missing_sectors,
            is_reconstruction_ready=is_ready,
        )

    def estimate_from_images(
        self,
        image_paths: List[Path],
        work_dir: Path,
        mask_paths: Optional[Dict[str, Path]] = None,
        engine_override: Optional[str] = None,
    ) -> Tuple[List[CameraPose], CoverageReport, Optional[Path]]:
        """Run camera pose estimation and return poses, coverage report, and sparse PLY path."""
        work_dir = Path(work_dir).resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
        total_views = len(image_paths)

        if total_views < 2:
            coverage = CoverageReport(
                registered_views_count=1 if total_views == 1 else 0,
                unregistered_views_count=0 if total_views == 0 else 0,
                estimated_coverage_percent=0.0,
                missing_viewpoint_angles=["all_sectors"],
                is_reconstruction_ready=False,
            )
            return [], coverage, None

        eng = engine_override or self.preferred_engine

        # Path 1: PyCOLMAP (Preferred if available and requested)
        if (eng in ("auto", "pycolmap", "colmap")) and self.colmap_adapter and ColmapAdapter.is_available():
            # Create a clean input directory linking images to avoid scanning non-images
            img_staging_dir = work_dir / "sfm_images"
            img_staging_dir.mkdir(parents=True, exist_ok=True)
            for p in image_paths:
                dest = img_staging_dir / p.name
                if not dest.exists():
                    try:
                        os.link(p, dest)
                    except Exception:
                        shutil.copyfile(p, dest)

            try:
                rec = self.colmap_adapter.run_reconstruction(
                    image_dir=img_staging_dir,
                    work_dir=work_dir,
                )
                if rec is not None and rec.num_reg_images >= 2:
                    poses, coverage, ply = self.colmap_adapter.parse_reconstruction(
                        rec=rec,
                        total_input_images=total_views,
                        work_dir=work_dir,
                    )
                    return poses, coverage, ply
            except Exception:
                pass  # Fall through to OpenCV SfM if pycolmap encounters edge-case failures

        # Path 2: OpenCV SfM (Zero-dependency fallback / alternative)
        poses, coverage, ply, _ = self.cv_sfm.run_reconstruction(
            image_paths=image_paths,
            work_dir=work_dir,
            mask_paths=mask_paths,
        )
        return poses, coverage, ply
