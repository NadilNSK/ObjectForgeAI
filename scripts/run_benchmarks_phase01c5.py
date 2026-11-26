"""
scripts/run_benchmarks_phase01c5.py

Automated Benchmark Suite for ObjectForge AI Phase 01C.5:
Multi-View Structure-from-Motion Camera Pose Estimation & Sparse Point Cloud.

Evaluates:
- TC01: Flashlight 16-view multi-view orbital set (PyCOLMAP)
- TC02: Chair 16-view multi-view orbital set (PyCOLMAP)
- TC03: Flashlight 16-view multi-view orbital set (OpenCV SfM)
- TC04: Unsuitable single-view set (Single image rejection)
- TC05: Unsuitable disjoint-views set (Zero matching features rejection)
- TC06: Foreground-masked reconstruction (Flashlight with masks)

Records execution time, peak memory usage, registration ratio, point count,
mean reprojection error, and spatial coverage.
"""

import json
import time
import sys
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.photogrammetry.sparse_reconstructor import SparseReconstructor


def run_benchmark_case(
    test_id: str,
    title: str,
    image_dir: Path,
    output_dir: Path,
    engine: str = "pycolmap",
    mask_dir: Path = None,
    device: str = "cpu",
) -> Dict[str, Any]:
    """Execute a single SfM benchmark test case and profile resource consumption."""
    print(f"\n[{test_id}] Running: {title} (Engine: {engine}, Device: {device})...")
    output_dir.mkdir(parents=True, exist_ok=True)

    reconstructor = SparseReconstructor(preferred_engine=engine, device=device)

    tracemalloc.start()
    t_start = time.perf_counter()

    result = reconstructor.reconstruct_from_directory(
        image_dir=image_dir,
        output_dir=output_dir,
        mask_dir=mask_dir,
        engine_override=engine,
    )

    t_duration = time.perf_counter() - t_start
    _, mem_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mem_peak_mb = mem_peak / (1024 * 1024)

    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "engine_used": result.engine_used,
        "device_used": result.device_used,
        "total_input_views": result.total_input_views,
        "registered_views": result.registered_views_count,
        "registration_ratio_pct": round(result.registration_ratio * 100.0, 1),
        "triangulated_3d_points": result.point_cloud_size,
        "mean_reprojection_error_px": round(result.mean_reprojection_error, 4),
        "estimated_coverage_pct": round(result.coverage_report.estimated_coverage_percent, 1),
        "is_reconstruction_ready": result.coverage_report.is_reconstruction_ready,
        "missing_sectors": result.coverage_report.missing_viewpoint_angles,
        "execution_time_seconds": round(t_duration, 2),
        "peak_ram_mb": round(mem_peak_mb, 2),
        "sparse_ply_path": str(result.sparse_ply_path) if result.sparse_ply_path else None,
        "output_directory": str(output_dir),
        "diagnostic_messages": result.error_messages,
    }

    print(f"  -> Status: {record['status'].upper()}")
    print(f"  -> Registered Views: {record['registered_views']} / {record['total_input_views']} ({record['registration_ratio_pct']}%)")
    print(f"  -> Points: {record['triangulated_3d_points']:,} | Reproj Error: {record['mean_reprojection_error_px']} px")
    print(f"  -> Time: {record['execution_time_seconds']}s | Peak RAM: {record['peak_ram_mb']} MB")

    return record


def main():
    print("=" * 85)
    print(" OBJECTFORGE AI — PHASE 01C.5 STRUCTURE-FROM-MOTION BENCHMARK SUITE")
    print("=" * 85)

    base_out = PROJECT_ROOT / "artifacts" / "phase01c5" / "benchmarks"
    base_out.mkdir(parents=True, exist_ok=True)

    flashlight_dir = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images"
    flashlight_mask_dir = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "masks"
    chair_dir = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images"
    unsuitable_single = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "single_view"
    unsuitable_disjoint = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "disjoint_views"

    records = []

    # TC01: Flashlight (PyCOLMAP)
    if flashlight_dir.exists():
        rec1 = run_benchmark_case(
            test_id="TC01_FLASHLIGHT_PYCOLMAP",
            title="Tactical Flashlight 16-View Turntable (PyCOLMAP)",
            image_dir=flashlight_dir,
            output_dir=base_out / "tc01_flashlight_pycolmap",
            engine="pycolmap",
        )
        records.append(rec1)

    # TC02: Chair (PyCOLMAP)
    if chair_dir.exists():
        rec2 = run_benchmark_case(
            test_id="TC02_CHAIR_PYCOLMAP",
            title="Armchair 16-View Turntable (PyCOLMAP)",
            image_dir=chair_dir,
            output_dir=base_out / "tc02_chair_pycolmap",
            engine="pycolmap",
        )
        records.append(rec2)

    # TC03: Flashlight (OpenCV SfM)
    if flashlight_dir.exists():
        rec3 = run_benchmark_case(
            test_id="TC03_FLASHLIGHT_OPENCV_SFM",
            title="Tactical Flashlight 16-View (OpenCV SfM Fallback)",
            image_dir=flashlight_dir,
            output_dir=base_out / "tc03_flashlight_opencv",
            engine="opencv_sfm",
        )
        records.append(rec3)

    # TC04: Unsuitable Single View
    if unsuitable_single.exists():
        rec4 = run_benchmark_case(
            test_id="TC04_UNSUITABLE_SINGLE_VIEW",
            title="Unsuitable Evidence — Single View Rejection",
            image_dir=unsuitable_single,
            output_dir=base_out / "tc04_unsuitable_single",
            engine="auto",
        )
        records.append(rec4)

    # TC05: Unsuitable Disjoint Views
    if unsuitable_disjoint.exists():
        rec5 = run_benchmark_case(
            test_id="TC05_UNSUITABLE_DISJOINT_VIEWS",
            title="Unsuitable Evidence — Disjoint Views Zero Parallax Rejection",
            image_dir=unsuitable_disjoint,
            output_dir=base_out / "tc05_unsuitable_disjoint",
            engine="auto",
        )
        records.append(rec5)

    # TC06: Foreground-Masked Reconstruction
    if flashlight_dir.exists() and flashlight_mask_dir.exists():
        rec6 = run_benchmark_case(
            test_id="TC06_FOREGROUND_MASKED_SFM",
            title="Tactical Flashlight with Foreground Mask Filtering",
            image_dir=flashlight_dir,
            output_dir=base_out / "tc06_masked_sfm",
            engine="auto",
            mask_dir=flashlight_mask_dir,
        )
        records.append(rec6)

    # Summary
    summary = {
        "phase": "01C.5",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_benchmarks_run": len(records),
        "hardware_environment": {
            "device": "cpu",
            "python_version": sys.version,
            "pycolmap_version": "4.2.1",
            "opencv_version": "4.13.0",
        },
        "records": records,
    }

    # Save to artifacts and benchmarks
    summary_path_art = base_out / "summary.json"
    with open(summary_path_art, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    benchmarks_dir = PROJECT_ROOT / "benchmarks"
    benchmarks_dir.mkdir(parents=True, exist_ok=True)
    summary_path_bench = benchmarks_dir / "phase01c5_sfm_benchmark.json"
    with open(summary_path_bench, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 85)
    print(" BENCHMARK SUITE EXECUTION COMPLETE")
    print(f" Summary saved to: {summary_path_art}")
    print(f" Summary saved to: {summary_path_bench}")
    print("=" * 85 + "\n")


if __name__ == "__main__":
    main()
