"""
scripts/run_benchmarks_phase01e.py

Automated Benchmark Suite for ObjectForge AI Phase 01E:
Hybrid AI Reconstruction (Photogrammetry + Neural Generative Prior Fusion).

Evaluates:
- TC01: Real Physical Dice Hybrid Completion (Genuine physical photographs + TripoSR prior)
- TC02: Tactical Flashlight Hybrid Completion (Multi-view + masks + TripoSR prior)
- TC03: Modern Chair Hybrid Completion (Video turntable input + TripoSR prior)
- TC04: Mixed Evidence Hybrid Completion (Video sweep + close-up photos)
- TC05: Incompatible Generative Prior Rejection (Topological incompatibility rejection)
- TC06: Withheld User Consent Rejection (Strict compliance with persistent engineering protocol)
"""

import os
import sys
import json
import time
from pathlib import Path
from typing import Dict, Any, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.hybrid.hybrid_reconstructor import HybridReconstructor


def run_hybrid_benchmark_case(
    test_id: str,
    title: str,
    input_source: Any,
    output_dir: Path,
    ref_image: Path = None,
    mesh_path: Path = None,
    user_consent: bool = True,
    device: str = "cpu",
    verify_with_blender: bool = True,
) -> Dict[str, Any]:
    print(f"\n[{test_id}] Running: {title} (Consent: {user_consent}, Device: {device})...")
    output_dir.mkdir(parents=True, exist_ok=True)

    reconstructor = HybridReconstructor(
        device=device,
    )

    t_start = time.perf_counter()
    result = reconstructor.reconstruct_hybrid(
        input_source=input_source,
        output_dir=output_dir,
        reference_image_path=ref_image,
        mesh_path=mesh_path,
        user_consent=user_consent,
        verify_with_blender=verify_with_blender,
    )
    t_duration = time.perf_counter() - t_start

    comp = result.comparison_metrics
    align = result.alignment_metrics
    prov = result.provenance

    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "user_consent_granted": result.user_consent_granted,
        "alignment_rmse": align.icp_residual_error if align else 0.0,
        "is_compatible": align.is_compatible if align else False,
        "before_faces": comp.before_face_count if comp else 0,
        "after_faces": comp.after_face_count if comp else 0,
        "area_increase_pct": comp.surface_area_increase_pct if comp else 0.0,
        "observed_distortion_chamfer": comp.observed_surface_chamfer_error if comp else 0.0,
        "observed_pct": prov.percentage_evidence_observed if prov else 0.0,
        "ai_estimated_pct": prov.percentage_ai_estimated if prov else 0.0,
        "duration_seconds": round(t_duration, 2),
        "memory_peak_mb": result.memory_peak_mb,
        "mesh_glb_path": result.mesh_glb_path,
        "blend_path": result.blend_path,
        "error_messages": result.error_messages,
        "actionable_guidance": result.actionable_guidance,
    }

    obs_str = f"{prov.percentage_evidence_observed:.1f}%" if prov else "N/A"
    ai_str = f"{prov.percentage_ai_estimated:.1f}%" if prov else "N/A"
    print(
        f"[{test_id}] Result: {result.status.value} | Observed: {obs_str} | "
        f"AI Est: {ai_str} | Time: {t_duration:.2f}s | RAM: {result.memory_peak_mb:.1f} MB"
    )
    return record


def main():
    base_out = PROJECT_ROOT / "artifacts" / "phase01e" / "benchmarks"
    base_out.mkdir(parents=True, exist_ok=True)

    benchmark_records: List[Dict[str, Any]] = []

    # Photogrammetric meshes from Phase 01C.6 to accelerate dense surface reuse
    dice_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC01_real_dice" / "mesh" / "mesh.glb"
    fl_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC02_flashlight_masked" / "mesh" / "mesh.glb"
    chair_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC03_chair" / "mesh" / "mesh.glb"

    # Reference images
    dice_ref = PROJECT_ROOT / "datasets" / "real_multiview" / "dice" / "01.JPG"
    fl_ref = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images" / "view_000.png"
    chair_ref = PROJECT_ROOT / "datasets" / "multiview" / "chair" / "images" / "view_000.png"

    # TC01: Real Physical Dice Hybrid Completion
    dice_dir = PROJECT_ROOT / "datasets" / "real_multiview" / "dice"
    if dice_dir.exists():
        rec_dice = run_hybrid_benchmark_case(
            test_id="TC01",
            title="Real Physical Dice Hybrid Completion",
            input_source=dice_dir,
            output_dir=base_out / "TC01_real_dice_hybrid",
            ref_image=dice_ref if dice_ref.exists() else None,
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            user_consent=True,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_dice)

    # TC02: Tactical Flashlight Hybrid Completion
    fl_dir = PROJECT_ROOT / "datasets" / "multiview" / "flashlight" / "images"
    if fl_dir.exists():
        rec_fl = run_hybrid_benchmark_case(
            test_id="TC02",
            title="Tactical Flashlight Hybrid Completion",
            input_source=fl_dir,
            output_dir=base_out / "TC02_flashlight_hybrid",
            ref_image=fl_ref if fl_ref.exists() else None,
            mesh_path=fl_mesh if fl_mesh.exists() else None,
            user_consent=True,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_fl)

    # TC03: Modern Chair Turntable Video Hybrid Completion
    chair_video = PROJECT_ROOT / "datasets" / "videos" / "chair_turntable.mp4"
    if chair_video.exists():
        rec_chair = run_hybrid_benchmark_case(
            test_id="TC03",
            title="Modern Chair Video Hybrid Completion",
            input_source=chair_video,
            output_dir=base_out / "TC03_chair_hybrid",
            ref_image=chair_ref if chair_ref.exists() else None,
            mesh_path=chair_mesh if chair_mesh.exists() else None,
            user_consent=True,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_chair)

    # TC04: Mixed Evidence Hybrid Completion (Video Sweep + Still Photos)
    mixed_dir = PROJECT_ROOT / "datasets" / "videos" / "mixed_dice_evidence"
    if mixed_dir.exists():
        rec_mixed = run_hybrid_benchmark_case(
            test_id="TC04",
            title="Mixed Video & Photo Hybrid Completion",
            input_source=mixed_dir,
            output_dir=base_out / "TC04_mixed_dice_hybrid",
            ref_image=dice_ref if dice_ref.exists() else None,
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            user_consent=True,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_mixed)

    # TC05: Incompatible Generative Prior Rejection (Chair prior onto Flashlight photogrammetry)
    if fl_mesh.exists() and chair_ref.exists():
        rec_incompat = run_hybrid_benchmark_case(
            test_id="TC05",
            title="Incompatible Prior Rejection Test",
            input_source=fl_dir,
            output_dir=base_out / "TC05_incompatible_prior",
            ref_image=chair_ref,  # Incompatible chair image used for flashlight mesh
            mesh_path=fl_mesh,
            user_consent=True,
            verify_with_blender=False,
        )
        benchmark_records.append(rec_incompat)

    # TC06: Withheld User Consent Rejection Test
    if dice_dir.exists():
        rec_no_consent = run_hybrid_benchmark_case(
            test_id="TC06",
            title="Withheld User Consent Rejection",
            input_source=dice_dir,
            output_dir=base_out / "TC06_withheld_consent",
            ref_image=dice_ref if dice_ref.exists() else None,
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            user_consent=False,  # Withheld consent
            verify_with_blender=False,
        )
        benchmark_records.append(rec_no_consent)

    # Compile and save benchmark manifests
    summary_path = base_out / "summary.json"
    bench_root_path = PROJECT_ROOT / "benchmarks" / "phase01e_hybrid_benchmark.json"

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_records, f, indent=2)

    with open(bench_root_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_records, f, indent=2)

    # Print summary table
    print("\n" + "=" * 115)
    print(" OBJECTFORGE AI — PHASE 01E HYBRID AI RECONSTRUCTION BENCHMARK SUMMARY")
    print("=" * 115)
    print(f"{'Test ID':<8} {'Title':<38} {'Status':<11} {'Faces (Post)':<13} {'Observed':<10} {'AI Est':<9} {'Time (s)':<9} {'RAM':<9}")
    print("-" * 115)
    for rec in benchmark_records:
        faces_str = f"{rec['after_faces']:,}" if rec['status'].upper() == "COMPLETED" else "N/A"
        obs_str = f"{rec['observed_pct']:.1f}%" if rec['status'].upper() == "COMPLETED" else "N/A"
        ai_str = f"{rec['ai_estimated_pct']:.1f}%" if rec['status'].upper() == "COMPLETED" else "N/A"
        time_str = f"{rec['duration_seconds']:.2f}"
        ram_str = f"{rec['memory_peak_mb']:.1f} MB"
        print(f"{rec['test_id']:<8} {rec['title'][:37]:<38} {rec['status']:<11} {faces_str:<13} {obs_str:<10} {ai_str:<9} {time_str:<9} {ram_str:<9}")
    print("=" * 115)
    print(f"[Summary] Saved benchmark results to:\n  - {summary_path}\n  - {bench_root_path}\n")


if __name__ == "__main__":
    main()
