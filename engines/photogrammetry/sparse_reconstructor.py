"""
engines/photogrammetry/sparse_reconstructor.py

Master Sparse Reconstruction Pipeline Coordinator for ObjectForge AI.
Coordinates ingestion, camera pose estimation (COLMAP / OpenCV),
point cloud generation, timing, memory profiling, and artifact export.
"""

import json
import time
import uuid
import tracemalloc
from pathlib import Path
from typing import List, Optional, Union, Dict, Any, Tuple

from packages.contracts.enums import ProcessingStatus
from packages.contracts.models import (
    CameraPose,
    CoverageReport,
    SparseReconstructionResult,
)
from engines.photogrammetry.pose_estimator import MultiViewPoseEstimator
from engines.evidence.ingestion import EvidenceIngestor, SUPPORTED_IMAGE_EXTS


class SparseReconstructor:
    """End-to-end coordinator for Structure-from-Motion sparse 3D reconstruction."""

    def __init__(
        self,
        preferred_engine: str = "auto",
        device: str = "cpu",
    ):
        self.preferred_engine = preferred_engine
        self.device = device
        self.estimator = MultiViewPoseEstimator(preferred_engine=preferred_engine, device=device)
        self.ingestor = EvidenceIngestor()

    def reconstruct_from_directory(
        self,
        image_dir: Union[str, Path],
        output_dir: Union[str, Path],
        mask_dir: Optional[Union[str, Path]] = None,
        engine_override: Optional[str] = None,
    ) -> SparseReconstructionResult:
        """Run sparse reconstruction on a directory of images and export all artifacts."""
        img_p = Path(image_dir).resolve()
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)

        # 1. Ingest images
        ingestion_rep = self.ingestor.ingest_directory(img_p)
        valid_paths = [Path(item.file_path) for item in ingestion_rep.items if item.is_valid and not item.is_video]

        mask_paths = None
        if mask_dir:
            m_dir = Path(mask_dir).resolve()
            if m_dir.exists():
                mask_paths = {p.name: p for p in m_dir.glob("*.png")}

        return self.reconstruct_images(
            image_paths=valid_paths,
            output_dir=out_p,
            mask_paths=mask_paths,
            engine_override=engine_override,
        )

    def reconstruct_images(
        self,
        image_paths: List[Path],
        output_dir: Union[str, Path],
        mask_paths: Optional[Dict[str, Path]] = None,
        engine_override: Optional[str] = None,
    ) -> SparseReconstructionResult:
        """Execute SfM on a list of image paths and export result artifacts."""
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)
        total_views = len(image_paths)

        job_id = f"sfm_{uuid.uuid4().hex[:8]}"
        eng_name = engine_override or self.preferred_engine

        # Start timing and memory profiling
        tracemalloc.start()
        t0 = time.perf_counter()

        poses: List[CameraPose] = []
        coverage = CoverageReport(
            registered_views_count=0,
            unregistered_views_count=total_views,
            estimated_coverage_percent=0.0,
            missing_viewpoint_angles=["all_sectors"],
            is_reconstruction_ready=False,
        )
        ply_path: Optional[Path] = None
        error_messages: List[str] = []

        try:
            poses, coverage, ply_path = self.estimator.estimate_from_images(
                image_paths=image_paths,
                work_dir=out_p,
                mask_paths=mask_paths,
                engine_override=engine_override,
            )
        except Exception as e:
            error_messages.append(f"SfM reconstruction failed with exception: {e}")

        elapsed_s = time.perf_counter() - t0
        _, peak_mem_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_mem_mb = float(round(peak_mem_bytes / (1024 * 1024), 2))

        # Count 3D points from PLY if exists
        pts_count = 0
        if ply_path and ply_path.exists():
            pts_count = self._count_ply_vertices(ply_path)

        reg_count = len(poses)
        reg_ratio = float(round(reg_count / total_views, 4)) if total_views > 0 else 0.0
        mean_reproj = (
            float(round(sum(p.reprojection_error_pixels for p in poses) / reg_count, 4))
            if reg_count > 0 else 0.0
        )

        status = ProcessingStatus.COMPLETED if reg_count >= 2 else ProcessingStatus.FAILED
        if reg_count < 2 and not error_messages:
            error_messages.append("Failed to register at least 2 camera viewpoints with verified parallax.")

        result = SparseReconstructionResult(
            id=job_id,
            status=status,
            sparse_ply_path=str(ply_path) if ply_path and ply_path.exists() else None,
            camera_poses=poses,
            coverage_report=coverage,
            total_input_views=total_views,
            registered_views_count=reg_count,
            registration_ratio=reg_ratio,
            point_cloud_size=pts_count,
            mean_reprojection_error=mean_reproj,
            engine_used=eng_name,
            device_used=self.device,
            execution_duration_seconds=round(elapsed_s, 2),
            memory_peak_mb=peak_mem_mb,
            error_messages=error_messages,
        )

        # Write artifacts
        self._export_artifacts(out_p, result)

        return result

    @staticmethod
    def _count_ply_vertices(ply_path: Path) -> int:
        """Parse element vertex count from PLY header."""
        try:
            with open(ply_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("element vertex"):
                        parts = line.strip().split()
                        return int(parts[2])
                    if line.startswith("end_header"):
                        break
        except Exception:
            pass
        return 0

    def _export_artifacts(self, out_dir: Path, result: SparseReconstructionResult) -> None:
        """Serialize camera poses, coverage report, and summary JSON to output directory."""
        # 1. camera_poses.json
        poses_data = [p.model_dump() for p in result.camera_poses]
        with open(out_dir / "camera_poses.json", "w", encoding="utf-8") as f:
            json.dump(poses_data, f, indent=2)

        # 2. coverage_report.json
        with open(out_dir / "coverage_report.json", "w", encoding="utf-8") as f:
            f.write(result.coverage_report.model_dump_json(indent=2))

        # 3. reconstruction_summary.json
        with open(out_dir / "reconstruction_summary.json", "w", encoding="utf-8") as f:
            f.write(result.model_dump_json(indent=2))
