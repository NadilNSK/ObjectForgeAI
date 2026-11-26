"""
scripts/run_benchmarks_phase01c6.py

Automated Benchmark Suite for ObjectForge AI Phase 01C.6:
Dense Multi-View Stereo (MVS), Depth Map Estimation, and Volumetric Fusion.

Evaluates:
- TC01: Real Physical Dice (8 genuine multi-view photographs)
- TC02: Tactical Flashlight with Foreground Masks (16 orbital views + masks)
- TC03: Modern Chair (16 orbital views, geometric structure, SFM fallback)
- TC04: Unsuitable Single-View Capture (Single image rejection)
- TC05: Unsuitable Disjoint-Views Capture (Zero matching features rejection)

Records:
- Input & registered camera view counts
- Sparse tie points & dense fused 3D points
- Surface reconstruction meshing method (Screened Poisson / Delaunay)
- Mesh geometry metrics (vertices, faces, surface area, volume, watertightness, extents)
- Execution runtime, peak memory (MB), engine, compute device
- Headless Blender 4.2 LTS validation status
- 3D asset export paths (PLY, OBJ, GLB, preview render)
"""

import json
import time
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import psutil
except ImportError:
    psutil = None

from packages.contracts.enums import ProcessingStatus
from engines.dense.dense_reconstructor import DenseReconstructor


def get_current_rss_mb() -> float:
    if psutil is not None:
        try:
            return round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
        except Exception:
            pass
    return 0.0


def run_dense_benchmark_case(
    test_id: str,
    title: str,
    image_dir: Path,
    output_dir: Path,
    mask_dir: Path = None,
    engine: str = "auto",
    mesher: str = "auto",
    poisson_depth: int = 8,
    target_faces: int = 20000,
    device: str = "cpu",
    verify_with_blender: bool = True,
) -> Dict[str, Any]:
    """Execute a single dense reconstruction benchmark test case and profile execution."""
    print(f"\n[{test_id}] Running: {title} (Mesher: {mesher}, Depth: {poisson_depth}, Device: {device})...")
    output_dir.mkdir(parents=True, exist_ok=True)

    reconstructor = DenseReconstructor(
        sfm_engine=engine,
        device=device,
        poisson_depth=poisson_depth,
        target_faces=target_faces,
    )

    t_start = time.perf_counter()
    result = reconstructor.reconstruct_dense_from_directory(
        image_dir=image_dir,
        output_dir=output_dir,
        mask_dir=mask_dir,
        meshing_method=mesher,
        verify_with_blender=verify_with_blender,
    )
    t_duration = time.perf_counter() - t_start

    geo_metrics = {}
    if result.geometry_metrics:
        geo_metrics = {
            "vertex_count": result.geometry_metrics.vertex_count,
            "face_count": result.geometry_metrics.face_count,
            "is_watertight": result.geometry_metrics.is_watertight,
            "is_manifold": result.geometry_metrics.is_manifold,
            "surface_area": round(result.geometry_metrics.surface_area, 4) if result.geometry_metrics.surface_area else None,
            "volume": round(result.geometry_metrics.volume, 4) if result.geometry_metrics.volume else None,
            "bounding_box_extents": [round(x, 4) for x in result.geometry_metrics.bounding_box_extents] if result.geometry_metrics.bounding_box_extents else None,
        }

    preview_exists = (output_dir / "mesh" / "preview_render.png").exists()

    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "total_input_views": result.total_input_views,
        "registered_views": result.registered_views_count,
        "sparse_points_count": result.sparse_points_count,
        "dense_points_count": result.dense_points_count,
        "meshing_method": result.meshing_method,
        "geometry_metrics": geo_metrics,
        "engine_used": result.engine_used,
        "device_used": result.device_used,
        "execution_time_seconds": round(t_duration, 2),
        "peak_ram_mb": result.memory_peak_mb,
        "blender_preview_verified": preview_exists,
        "exported_assets": {
            "dense_ply": result.dense_ply_path,
            "mesh_ply": result.mesh_ply_path,
            "mesh_obj": result.mesh_obj_path,
            "mesh_glb": result.mesh_glb_path,
            "preview_render": str(output_dir / "mesh" / "preview_render.png") if preview_exists else None,
            "summary_manifest": str(output_dir / "dense_reconstruction_summary.json"),
        },
        "errors": result.error_messages,
    }

    print(f"[{test_id}] Result: {result.status.value.upper()} | Dense pts: {result.dense_points_count:,} | "
          f"Verts: {geo_metrics.get('vertex_count', 0):,} | Faces: {geo_metrics.get('face_count', 0):,} | "
          f"Time: {t_duration:.2f}s | RAM: {result.memory_peak_mb} MB")

    return record


def main():
    print("=" * 85)
    print(" OBJECTFORGE AI — PHASE 01C.6 DENSE 3D RECONSTRUCTION BENCHMARK SUITE")
    print("=" * 85)

    base_out = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks"
    base_out.mkdir(parents=True, exist_ok=True)

    benchmark_records: List[Dict[str, Any]] = []

    # TC01: Real Physical Dice (Genuine multi-view photographs)
    dice_dir = PROJECT_ROOT / "datasets" / "real_multiview" / "dice"
    if dice_dir.exists():
        rec_dice = run_dense_benchmark_case(
            test_id="TC01",
            title="Real Physical Dice (8 Genuine Photographs)",
            image_dir=dice_dir,
            output_dir=base_out / "TC01_real_dice",
            mesher="auto",
            poisson_depth=8,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_dice)

    # TC02: Tactical Flashlight (With Masks)
    fl_images = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images"
    fl_masks = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "masks"
    if fl_images.exists():
        rec_fl = run_dense_benchmark_case(
            test_id="TC02",
            title="Tactical Flashlight (16 Views + Foreground Masks)",
            image_dir=fl_images,
            output_dir=base_out / "TC02_flashlight_masked",
            mask_dir=fl_masks,
            mesher="auto",
            poisson_depth=8,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_fl)

    # TC03: Modern Chair (Geometric structure, OpenCV SFM fallback)
    chair_images = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images"
    if chair_images.exists():
        rec_chair = run_dense_benchmark_case(
            test_id="TC03",
            title="Modern Chair (16 Views, SFM Fallback)",
            image_dir=chair_images,
            output_dir=base_out / "TC03_chair",
            mesher="auto",
            poisson_depth=8,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_chair)

    # TC04: Unsuitable Single-View Capture
    unsuitable_single = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "single_view"
    if unsuitable_single.exists():
        rec_unsuitable_single = run_dense_benchmark_case(
            test_id="TC04",
            title="Unsuitable Single-View Capture (Rejection)",
            image_dir=unsuitable_single,
            output_dir=base_out / "TC04_unsuitable_single",
            verify_with_blender=False,
        )
        benchmark_records.append(rec_unsuitable_single)

    # TC05: Unsuitable Disjoint-Views Capture
    unsuitable_disjoint = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "disjoint_views"
    if unsuitable_disjoint.exists():
        rec_unsuitable_disjoint = run_dense_benchmark_case(
            test_id="TC05",
            title="Unsuitable Disjoint-Views Capture (Rejection)",
            image_dir=unsuitable_disjoint,
            output_dir=base_out / "TC05_unsuitable_disjoint",
            verify_with_blender=False,
        )
        benchmark_records.append(rec_unsuitable_disjoint)

    # Compile Benchmark Summary
    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "phase": "01C.6",
        "phase_name": "Dense Multi-View Stereo, Depth Map Estimation, and Volumetric Fusion",
        "benchmark_cases_count": len(benchmark_records),
        "successful_cases": sum(1 for r in benchmark_records if r["status"] == "completed"),
        "rejected_unsuitable_cases": sum(1 for r in benchmark_records if r["status"] == "failed" and "unsuitable" in r["title"].lower()),
        "total_dense_points_fused": sum(r["dense_points_count"] for r in benchmark_records),
        "total_polygonal_faces_generated": sum(r["geometry_metrics"].get("face_count", 0) for r in benchmark_records),
        "records": benchmark_records,
    }

    # Export manifests
    summary_path = base_out / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    benchmarks_dir = PROJECT_ROOT / "benchmarks"
    benchmarks_dir.mkdir(parents=True, exist_ok=True)
    benchmark_manifest = benchmarks_dir / "phase01c6_dense_benchmark.json"
    with open(benchmark_manifest, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Print Summary Table
    print("\n" + "=" * 105)
    print(" OBJECTFORGE AI — PHASE 01C.6 DENSE 3D RECONSTRUCTION BENCHMARK SUMMARY")
    print("=" * 105)
    header = f"{'Test ID':<8} {'Title':<36} {'Status':<10} {'Views':<8} {'Dense Pts':<11} {'Faces':<8} {'Time (s)':<9} {'RAM':<9}"
    print(header)
    print("-" * 105)
    for r in benchmark_records:
        views = f"{r['registered_views']}/{r['total_input_views']}"
        faces = f"{r['geometry_metrics'].get('face_count', 0):,}"
        line = f"{r['test_id']:<8} {r['title'][:34]:<36} {r['status'].upper():<10} {views:<8} {r['dense_points_count']:<11,d} {faces:<8} {r['execution_time_seconds']:<9.2f} {r['peak_ram_mb']:<9.1f}MB"
        print(line)
    print("=" * 105)
    print(f"[Summary] Saved benchmark results to:")
    print(f"  - {summary_path}")
    print(f"  - {benchmark_manifest}\n")


if __name__ == "__main__":
    main()
