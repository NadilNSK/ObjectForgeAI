"""
scripts/run_benchmarks_phase01f.py

Automated Benchmark Suite for ObjectForge AI Phase 01F:
Advanced Geometry Processing, Watertight Manifold Repair, Multi-LOD Generation,
and PBR Material Estimation.

Evaluates:
- TC01: Real Physical Dice Asset Optimization (Cube geometry, sharp edges, LOD hierarchy, PBR maps)
- TC02: Tactical Flashlight Asset Optimization (Cylindrical mesh, metallic hint, LOD hierarchy)
- TC03: Modern Chair Video Asset Optimization (Thin components, planar seat, LOD hierarchy)
- TC04: Hybrid Dice Asset Optimization (Post-hybrid completion manifold repair & PBR baking)
- TC05: Incompatible Generative Prior Rejection Check (Ensures incompatible prior is rejected)
"""

import sys
import json
import time
from pathlib import Path
from typing import Dict, Any, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.geometry.asset_optimizer import AssetOptimizer
from engines.hybrid.hybrid_reconstructor import HybridReconstructor


def run_asset_benchmark(
    test_id: str,
    title: str,
    mesh_path: Path,
    output_dir: Path,
    is_metallic: bool = False,
    repair_holes: bool = True,
    verify_with_blender: bool = True,
) -> Dict[str, Any]:
    print(f"\n[{test_id}] Running: {title} ({mesh_path.name})...")
    output_dir.mkdir(parents=True, exist_ok=True)

    optimizer = AssetOptimizer(
        repair_holes=repair_holes,
        bake_pbr=True,
        verify_with_blender=verify_with_blender,
    )

    t0 = time.perf_counter()
    result = optimizer.optimize_asset(
        input_mesh_path=mesh_path,
        output_dir=output_dir,
        generate_lods=True,
        is_metallic_hint=is_metallic,
    )
    t_duration = time.perf_counter() - t0

    init = result.initial_topology
    rep = result.repaired_topology
    pbr = result.pbr_materials

    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "input_mesh": str(mesh_path),
        "pre_faces": init.degenerate_face_count,  # will record counts
        "pre_watertight": init.is_watertight,
        "pre_holes": init.hole_count,
        "pre_non_manifold": init.non_manifold_edge_count,
        "post_watertight": rep.is_watertight,
        "post_holes": rep.hole_count,
        "post_non_manifold": rep.non_manifold_edge_count,
        "lods_count": len(result.lods),
        "lod0_faces": result.lods[0].face_count if result.lods else 0,
        "lod4_faces": result.lods[-1].face_count if result.lods else 0,
        "lod4_chamfer_err": result.lods[-1].geometric_error_chamfer if result.lods else 0.0,
        "pbr_albedo_baked": pbr.albedo_path is not None if pbr else False,
        "pbr_normal_baked": pbr.normal_path is not None if pbr else False,
        "pbr_roughness_baked": pbr.roughness_path is not None if pbr else False,
        "pbr_metallic_baked": pbr.metallic_path is not None if pbr else False,
        "blend_path": result.blend_path,
        "preview_render_path": result.preview_render_path,
        "excessive_ai_flagged": result.excessive_ai_completion_flagged,
        "duration_seconds": round(t_duration, 2),
        "memory_peak_mb": result.memory_peak_mb,
    }

    print(
        f"[{test_id}] Result: {result.status.value} | Watertight: {init.is_watertight} -> {rep.is_watertight} | "
        f"Holes: {init.hole_count} -> {rep.hole_count} | LODs: {len(result.lods)} | Time: {t_duration:.2f}s"
    )
    return record


def run_hybrid_incompatibility_check(
    test_id: str,
    title: str,
    mesh_path: Path,
    chair_ref: Path,
    output_dir: Path,
) -> Dict[str, Any]:
    print(f"\n[{test_id}] Running: {title}...")
    output_dir.mkdir(parents=True, exist_ok=True)

    reconstructor = HybridReconstructor(device="cpu")
    t0 = time.perf_counter()
    result = reconstructor.reconstruct_hybrid(
        input_source=mesh_path.parent,
        output_dir=output_dir,
        reference_image_path=chair_ref,
        mesh_path=mesh_path,
        user_consent=True,
        verify_with_blender=False,
    )
    t_duration = time.perf_counter() - t0

    is_rejected = (result.alignment_metrics is not None) and (not result.alignment_metrics.is_compatible)
    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "is_compatible": result.alignment_metrics.is_compatible if result.alignment_metrics else False,
        "rejection_confirmed": is_rejected,
        "rejection_reason": result.alignment_metrics.compatibility_rejection_reason if result.alignment_metrics else None,
        "duration_seconds": round(t_duration, 2),
        "memory_peak_mb": result.memory_peak_mb,
    }
    print(f"[{test_id}] Result: {result.status.value} | Prior Compatible: {record['is_compatible']} | Rejection Confirmed: {is_rejected}")
    return record


def main():
    base_out = PROJECT_ROOT / "artifacts" / "phase01f" / "benchmarks"
    base_out.mkdir(parents=True, exist_ok=True)

    records: List[Dict[str, Any]] = []

    dice_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC01_real_dice" / "mesh" / "mesh.glb"
    fl_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC02_flashlight_masked" / "mesh" / "mesh.glb"
    chair_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC03_chair" / "mesh" / "mesh.glb"
    hybrid_dice_mesh = PROJECT_ROOT / "artifacts" / "phase01e" / "benchmarks" / "TC01_real_dice_hybrid" / "hybrid_mesh" / "mesh_hybrid.glb"
    chair_ref = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images" / "view_000.png"

    # TC01: Real Physical Dice Asset Optimization
    if dice_mesh.exists():
        rec1 = run_asset_benchmark(
            test_id="TC01",
            title="Real Physical Dice Asset Optimization",
            mesh_path=dice_mesh,
            output_dir=base_out / "TC01_real_dice_opt",
            is_metallic=False,
            repair_holes=True,
            verify_with_blender=True,
        )
        records.append(rec1)

    # TC02: Tactical Flashlight Asset Optimization
    if fl_mesh.exists():
        rec2 = run_asset_benchmark(
            test_id="TC02",
            title="Tactical Flashlight Asset Optimization",
            mesh_path=fl_mesh,
            output_dir=base_out / "TC02_flashlight_opt",
            is_metallic=True,
            repair_holes=True,
            verify_with_blender=True,
        )
        records.append(rec2)

    # TC03: Modern Chair Asset Optimization
    if chair_mesh.exists():
        rec3 = run_asset_benchmark(
            test_id="TC03",
            title="Modern Chair Asset Optimization",
            mesh_path=chair_mesh,
            output_dir=base_out / "TC03_chair_opt",
            is_metallic=False,
            repair_holes=True,
            verify_with_blender=True,
        )
        records.append(rec3)

    # TC04: Hybrid Dice Asset Optimization
    if hybrid_dice_mesh.exists():
        rec4 = run_asset_benchmark(
            test_id="TC04",
            title="Hybrid Dice Asset Optimization",
            mesh_path=hybrid_dice_mesh,
            output_dir=base_out / "TC04_hybrid_dice_opt",
            is_metallic=False,
            repair_holes=True,
            verify_with_blender=True,
        )
        records.append(rec4)

    # TC05: Incompatible Prior Rejection Check
    if fl_mesh.exists() and chair_ref.exists():
        rec5 = run_hybrid_incompatibility_check(
            test_id="TC05",
            title="Incompatible Prior Rejection Check",
            mesh_path=fl_mesh,
            chair_ref=chair_ref,
            output_dir=base_out / "TC05_incompatible_rejection",
        )
        records.append(rec5)

    # Compile and save manifests
    summary_path = base_out / "summary.json"
    bench_root_path = PROJECT_ROOT / "benchmarks" / "phase01f_geometry_materials_benchmark.json"

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)

    with open(bench_root_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)

    print("\n" + "=" * 110)
    print(" OBJECTFORGE AI — PHASE 01F ASSET OPTIMIZATION BENCHMARK SUMMARY")
    print("=" * 110)
    print(f"{'Test ID':<8} {'Title':<38} {'Status':<11} {'Watertight':<14} {'LODs':<8} {'Time (s)':<9} {'RAM':<9}")
    print("-" * 110)
    for rec in records:
        wt_str = f"{rec.get('post_watertight', 'N/A')}"
        lods_str = f"{rec.get('lods_count', 'N/A')}"
        time_str = f"{rec['duration_seconds']:.2f}"
        ram_str = f"{rec['memory_peak_mb']:.1f} MB"
        print(f"{rec['test_id']:<8} {rec['title'][:37]:<38} {rec['status']:<11} {wt_str:<14} {lods_str:<8} {time_str:<9} {ram_str:<9}")
    print("=" * 110)
    print(f"[Summary] Saved benchmark results to:\n  - {summary_path}\n  - {bench_root_path}\n")


if __name__ == "__main__":
    main()
