"""
scripts/run_benchmarks_phase01c7.py

Automated Benchmark Suite for ObjectForge AI Phase 01C.7:
UV Mapping, Texture Reconstruction, and Material Generation.

Evaluates:
- TC01: Real Physical Dice (8 Genuine Photographs, Smart UV Project, Blender preview)
- TC02: Tactical Flashlight (16 Views + Foreground Masks, Smart UV Project)
- TC03: Modern Chair (16 Views, SFM Fallback, Smart UV Project)
- TC04: Conformal Box Fallback (Real Dice with Pure-Python Conformal Box Unwrapping)
- TC05: Unsuitable Single-View Capture (Rejection)
- TC06: Unsuitable Disjoint-Views Capture (Rejection)

Records:
- Texture atlas resolution & format
- UV unwrapping method
- Atlas surface coverage ratio
- Surface provenance breakdown (observed vs interpolated vs AI estimated)
- Mesh geometry metrics (vertices, faces, surface area)
- Total execution runtime and peak resident memory (MB)
- Exported asset paths (GLB, OBJ/MTL, BLEND, PBR maps, preview render)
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
from engines.texture.textured_reconstructor import TexturedReconstructor


def run_textured_benchmark_case(
    test_id: str,
    title: str,
    image_dir: Path,
    output_dir: Path,
    mesh_path: Path = None,
    mask_dir: Path = None,
    engine: str = "auto",
    unwrap: str = "auto",
    texture_res: int = 1024,
    device: str = "cpu",
    verify_with_blender: bool = True,
) -> Dict[str, Any]:
    """Execute a single textured reconstruction benchmark case."""
    print(f"\n[{test_id}] Running: {title} (Unwrap: {unwrap}, Atlas: {texture_res}x{texture_res}, Device: {device})...")
    output_dir.mkdir(parents=True, exist_ok=True)

    reconstructor = TexturedReconstructor(
        sfm_engine=engine,
        device=device,
        texture_resolution=(texture_res, texture_res),
        unwrap_method=unwrap,
    )

    t_start = time.perf_counter()
    result = reconstructor.reconstruct_textured_from_directory(
        image_dir=image_dir,
        output_dir=output_dir,
        mesh_path=mesh_path,
        mask_dir=mask_dir,
        verify_with_blender=verify_with_blender,
    )
    t_duration = time.perf_counter() - t_start

    tex_atlas = {}
    if result.texture_atlas:
        tex_atlas = {
            "resolution": list(result.texture_atlas.resolution),
            "format": result.texture_atlas.texture_format,
            "channels": result.texture_atlas.channels,
            "uv_unwrapper_used": result.texture_atlas.uv_unwrapper_used,
            "coverage_ratio_pct": round(result.texture_atlas.coverage_ratio * 100.0, 2),
        }

    prov = {}
    if result.provenance:
        prov = {
            "percentage_evidence_observed": result.provenance.percentage_evidence_observed,
            "percentage_surface_interpolated": result.provenance.percentage_surface_interpolated,
            "percentage_ai_estimated": result.provenance.percentage_ai_estimated,
        }

    geo = {}
    if result.geometry_metrics:
        geo = {
            "vertex_count": result.geometry_metrics.vertex_count,
            "face_count": result.geometry_metrics.face_count,
            "surface_area": round(result.geometry_metrics.surface_area, 4) if result.geometry_metrics.surface_area else None,
        }

    preview_p = output_dir / "textured_mesh" / "preview_render.png"
    has_preview = preview_p.exists()

    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "total_input_views": result.total_input_views,
        "registered_views": result.registered_views_count,
        "texture_atlas": tex_atlas,
        "provenance": prov,
        "geometry_metrics": geo,
        "engine_used": result.engine_used,
        "device_used": result.device_used,
        "execution_time_seconds": round(t_duration, 2),
        "peak_ram_mb": result.memory_peak_mb,
        "blender_preview_verified": has_preview,
        "exported_assets": {
            "mesh_glb": result.mesh_glb_path,
            "mesh_obj": result.mesh_obj_path,
            "mesh_mtl": result.mesh_mtl_path,
            "blend": result.blend_path,
            "albedo": result.texture_atlas.albedo_path if result.texture_atlas else None,
            "normal": result.texture_atlas.normal_path if result.texture_atlas else None,
            "roughness": result.texture_atlas.roughness_path if result.texture_atlas else None,
            "preview_render": str(preview_p) if has_preview else None,
            "summary_manifest": str(output_dir / "textured_reconstruction_summary.json"),
        },
        "errors": result.error_messages,
    }

    obs_str = f"{prov.get('percentage_evidence_observed', 0.0):.1f}%"
    print(f"[{test_id}] Result: {result.status.value.upper()} | Observed: {obs_str} | "
          f"Faces: {geo.get('face_count', 0):,} | Time: {t_duration:.2f}s | RAM: {result.memory_peak_mb} MB")

    return record


def main():
    print("=" * 85)
    print(" OBJECTFORGE AI — PHASE 01C.7 TEXTURE RECONSTRUCTION BENCHMARK SUITE")
    print("=" * 85)

    base_out = PROJECT_ROOT / "artifacts" / "phase01c7" / "benchmarks"
    base_out.mkdir(parents=True, exist_ok=True)

    benchmark_records: List[Dict[str, Any]] = []

    # TC01: Real Physical Dice (Genuine Photographs, Smart UV)
    dice_images = PROJECT_ROOT / "datasets" / "real_multiview" / "dice"
    dice_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC01_real_dice" / "mesh" / "mesh.glb"
    if dice_images.exists():
        rec_dice = run_textured_benchmark_case(
            test_id="TC01",
            title="Real Physical Dice (Smart UV Unwrapping)",
            image_dir=dice_images,
            output_dir=base_out / "TC01_real_dice",
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            unwrap="blender_smart_project",
            texture_res=1024,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_dice)

    # TC02: Tactical Flashlight (With Masks)
    fl_images = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images"
    fl_masks = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "masks"
    fl_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC02_flashlight_masked" / "mesh" / "mesh.glb"
    if fl_images.exists():
        rec_fl = run_textured_benchmark_case(
            test_id="TC02",
            title="Tactical Flashlight (16 Views + Masks)",
            image_dir=fl_images,
            output_dir=base_out / "TC02_flashlight_masked",
            mesh_path=fl_mesh if fl_mesh.exists() else None,
            mask_dir=fl_masks,
            unwrap="blender_smart_project",
            texture_res=1024,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_fl)

    # TC03: Modern Chair (SFM Fallback)
    chair_images = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images"
    chair_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC03_chair" / "mesh" / "mesh.glb"
    if chair_images.exists():
        rec_chair = run_textured_benchmark_case(
            test_id="TC03",
            title="Modern Chair (16 Views, SFM Fallback)",
            image_dir=chair_images,
            output_dir=base_out / "TC03_chair",
            mesh_path=chair_mesh if chair_mesh.exists() else None,
            unwrap="blender_smart_project",
            texture_res=1024,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_chair)

    # TC04: Conformal Box Fallback (Real Dice)
    if dice_images.exists():
        rec_dice_conformal = run_textured_benchmark_case(
            test_id="TC04",
            title="Real Physical Dice (Conformal Box Fallback)",
            image_dir=dice_images,
            output_dir=base_out / "TC04_real_dice_conformal",
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            unwrap="conformal_box",
            texture_res=1024,
            verify_with_blender=False,
        )
        benchmark_records.append(rec_dice_conformal)

    # TC05: Unsuitable Single-View Capture
    unsuitable_single = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "single_view"
    if unsuitable_single.exists():
        rec_single = run_textured_benchmark_case(
            test_id="TC05",
            title="Unsuitable Single-View Capture (Rejection)",
            image_dir=unsuitable_single,
            output_dir=base_out / "TC05_unsuitable_single",
            verify_with_blender=False,
        )
        benchmark_records.append(rec_single)

    # TC06: Unsuitable Disjoint-Views Capture
    unsuitable_disjoint = PROJECT_ROOT / "datasets" / "multiview" / "unsuitable" / "disjoint_views"
    if unsuitable_disjoint.exists():
        rec_disjoint = run_textured_benchmark_case(
            test_id="TC06",
            title="Unsuitable Disjoint-Views Capture (Rejection)",
            image_dir=unsuitable_disjoint,
            output_dir=base_out / "TC06_unsuitable_disjoint",
            verify_with_blender=False,
        )
        benchmark_records.append(rec_disjoint)

    # Compile Benchmark Summary
    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "phase": "01C.7",
        "phase_name": "UV Mapping, Texture Reconstruction, and Material Generation",
        "benchmark_cases_count": len(benchmark_records),
        "successful_cases": sum(1 for r in benchmark_records if r["status"] == "completed"),
        "rejected_unsuitable_cases": sum(1 for r in benchmark_records if r["status"] == "failed"),
        "records": benchmark_records,
    }

    summary_path = base_out / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    benchmarks_dir = PROJECT_ROOT / "benchmarks"
    benchmarks_dir.mkdir(parents=True, exist_ok=True)
    benchmark_manifest = benchmarks_dir / "phase01c7_texture_benchmark.json"
    with open(benchmark_manifest, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Print Summary Table
    print("\n" + "=" * 105)
    print(" OBJECTFORGE AI — PHASE 01C.7 TEXTURE RECONSTRUCTION BENCHMARK SUMMARY")
    print("=" * 105)
    header = f"{'Test ID':<8} {'Title':<38} {'Status':<10} {'Views':<8} {'Observed':<10} {'Time (s)':<9} {'RAM':<9}"
    print(header)
    print("-" * 105)
    for r in benchmark_records:
        views = f"{r['registered_views']}/{r['total_input_views']}"
        obs = f"{r['provenance'].get('percentage_evidence_observed', 0.0):.1f}%" if r['provenance'] else "N/A"
        line = f"{r['test_id']:<8} {r['title'][:36]:<38} {r['status'].upper():<10} {views:<8} {obs:<10} {r['execution_time_seconds']:<9.2f} {r['peak_ram_mb']:<9.1f}MB"
        print(line)
    print("=" * 105)
    print(f"[Summary] Saved benchmark results to:")
    print(f"  - {summary_path}")
    print(f"  - {benchmark_manifest}\n")


if __name__ == "__main__":
    main()
