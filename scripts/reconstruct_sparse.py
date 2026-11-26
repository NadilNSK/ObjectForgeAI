"""
scripts/reconstruct_sparse.py

Production CLI Tool for ObjectForge AI — Phase 01C.5:
Multi-View Camera Pose Estimation and Sparse Point Cloud Generation.

Executes genuine Structure-from-Motion (SfM) via PyCOLMAP or OpenCV SfM:
- SIFT feature extraction with optional foreground mask filtering
- Two-view epipolar initialization with baseline parallax verification
- Perspective-n-Point (PnP) resectioning and multi-view triangulation
- Global bundle adjustment minimizing reprojection error
- Exports calibrated CameraPose contracts, CoverageReport, and sparse PLY point cloud
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.photogrammetry.sparse_reconstructor import SparseReconstructor


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Structure-from-Motion Camera Pose Estimation & Sparse Point Cloud (Phase 01C.5)"
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to a directory containing multi-view object photographs."
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Directory to export camera poses, sparse PLY point cloud, and reconstruction metadata."
    )
    parser.add_argument(
        "--masks", "-m",
        default=None,
        help="Optional path to directory containing corresponding binary foreground masks."
    )
    parser.add_argument(
        "--engine", "-e",
        choices=["auto", "pycolmap", "colmap", "opencv_sfm", "opencv"],
        default="auto",
        help="SfM engine implementation to execute (default: auto)."
    )
    parser.add_argument(
        "--device", "-d",
        choices=["cpu", "cuda"],
        default="cpu",
        help="Compute device for execution (default: cpu)."
    )
    return parser.parse_args()


def main():
    args = parse_args()
    input_path = Path(args.input).resolve()

    if not input_path.exists() or not input_path.is_dir():
        print(f"[ERROR] Input directory does not exist or is not a directory: {input_path}", file=sys.stderr)
        sys.exit(1)

    # Output directory
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output).resolve() if args.output else Path("artifacts/phase01c5") / f"sparse_recon_{timestamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    mask_dir = Path(args.masks).resolve() if args.masks else None

    # Normalize engine name
    eng = args.engine
    if eng == "colmap":
        eng = "pycolmap"
    elif eng == "opencv":
        eng = "opencv_sfm"

    print("=" * 80)
    print(" OBJECTFORGE AI — MULTI-VIEW CAMERA POSE ESTIMATION (SfM)")
    print(f" Input Directory:  {input_path}")
    print(f" Output Directory: {out_dir}")
    print(f" Masks Directory:  {mask_dir or 'None (Full Scene)'}")
    print(f" Engine:           {eng}")
    print(f" Compute Device:   {args.device}")
    print("=" * 80)

    reconstructor = SparseReconstructor(preferred_engine=eng, device=args.device)

    result = reconstructor.reconstruct_from_directory(
        image_dir=input_path,
        output_dir=out_dir,
        mask_dir=mask_dir,
        engine_override=eng,
    )

    print("\n[1] RECONSTRUCTION STATUS & REGISTRATION:")
    print(f"  - Status:                {result.status.value}")
    print(f"  - Total Input Views:     {result.total_input_views}")
    print(f"  - Registered Views:      {result.registered_views_count}")
    print(f"  - Registration Ratio:    {result.registration_ratio * 100:.1f}%")
    print(f"  - Triangulated 3D Points:{result.point_cloud_size:,}")
    print(f"  - Mean Reprojection Err: {result.mean_reprojection_error:.4f} pixels")

    print("\n[2] SPATIAL COVERAGE AUDIT:")
    cov = result.coverage_report
    print(f"  - Estimated Coverage:    {cov.estimated_coverage_percent:.1f}%")
    print(f"  - Reconstruction Ready:  {cov.is_reconstruction_ready}")
    if cov.missing_viewpoint_angles:
        print(f"  - Missing Angle Sectors: {', '.join(cov.missing_viewpoint_angles)}")

    print("\n[3] COMPUTATIONAL PERFORMANCE:")
    print(f"  - Engine Executed:       {result.engine_used}")
    print(f"  - Device:                {result.device_used}")
    print(f"  - Execution Time:        {result.execution_duration_seconds:.2f} seconds")
    print(f"  - Peak RAM Usage:        {result.memory_peak_mb:.1f} MB")

    if result.error_messages:
        print("\n[!] DIAGNOSTIC ISSUES & BLOCKERS:")
        for err in result.error_messages:
            print(f"    * {err}")

    print("\n[4] EXPORTED ARTIFACTS:")
    if result.sparse_ply_path:
        print(f"  - Sparse Point Cloud:    {result.sparse_ply_path}")
    print(f"  - Calibrated Poses:      {out_dir / 'camera_poses.json'}")
    print(f"  - Coverage Report:       {out_dir / 'coverage_report.json'}")
    print(f"  - Summary Manifest:      {out_dir / 'reconstruction_summary.json'}")
    print("=" * 80 + "\n")

    if result.status != ProcessingStatus.COMPLETED:
        print("[WARNING] Sparse reconstruction failed to register sufficient views.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
