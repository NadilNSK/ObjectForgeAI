"""
scripts/run_benchmarks_phase01d.py

Automated Benchmark Suite for ObjectForge AI Phase 01D:
Intelligent Video-to-3D Reconstruction and Motion Trajectory Integration.

Evaluates:
- TC01: Real Physical Dice Orbital Video (Smart UV unwrapping, 1024x1024 atlas)
- TC02: Tactical Flashlight Continuous Turntable Video (Target tracking, 1024x1024 atlas)
- TC03: Modern Chair Continuous Turntable Video (SfM fallback, 1024x1024 atlas)
- TC04: Mixed Evidence (Continuous video sweep + high-res close-up still photos)
- TC05: Unsuitable Stationary Video (Zero-parallax rejection test)
- TC06: Unsuitable Motion-Blurred Video (Severe blur rejection test)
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

from packages.contracts.enums import CaptureQualityProfile, ProcessingStatus
from engines.video.video_reconstructor import VideoReconstructor


def run_video_benchmark_case(
    test_id: str,
    title: str,
    input_source: Any,
    output_dir: Path,
    target_prompt: str = None,
    mesh_path: Path = None,
    profile: CaptureQualityProfile = CaptureQualityProfile.STANDARD,
    engine: str = "pycolmap",
    texture_res: int = 1024,
    device: str = "cpu",
    verify_with_blender: bool = True,
) -> Dict[str, Any]:
    print(f"\n[{test_id}] Running: {title} (Profile: {profile.value}, SfM: {engine}, Device: {device})...")
    output_dir.mkdir(parents=True, exist_ok=True)

    reconstructor = VideoReconstructor(
        profile=profile,
        sfm_engine=engine,
        device=device,
        texture_resolution=(texture_res, texture_res),
    )

    t_start = time.perf_counter()
    result = reconstructor.reconstruct_from_video(
        input_source=input_source,
        output_dir=output_dir,
        target_prompt=target_prompt,
        mesh_path=mesh_path,
        verify_with_blender=verify_with_blender,
    )
    t_duration = time.perf_counter() - t_start

    tex_res = result.textured_reconstruction
    obs_pct = tex_res.provenance.percentage_evidence_observed if (tex_res and tex_res.provenance) else 0.0
    faces_count = tex_res.geometry_metrics.face_count if (tex_res and tex_res.geometry_metrics) else 0

    record = {
        "test_id": test_id,
        "title": title,
        "status": result.status.value,
        "input_videos_count": len(result.source_videos),
        "total_extracted_frames": result.total_extracted_frames,
        "selected_keyframes_count": result.selected_keyframes_count,
        "observed_surface_pct": round(obs_pct, 2),
        "face_count": faces_count,
        "duration_seconds": round(t_duration, 2),
        "memory_peak_mb": result.memory_peak_mb,
        "mesh_glb_path": result.mesh_glb_path,
        "blend_path": result.blend_path,
        "error_messages": result.error_messages,
        "actionable_guidance": result.actionable_guidance,
    }

    print(
        f"[{test_id}] Result: {result.status.value} | Keyframes: {result.selected_keyframes_count} | "
        f"Observed: {obs_pct:.1f}% | Time: {t_duration:.2f}s | RAM: {result.memory_peak_mb} MB"
    )
    return record


def main():
    base_out = PROJECT_ROOT / "artifacts" / "phase01d" / "benchmarks"
    base_out.mkdir(parents=True, exist_ok=True)

    benchmark_records: List[Dict[str, Any]] = []

    # Meshes from Phase 01C.6 to accelerate dense surface reuse
    dice_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC01_real_dice" / "mesh" / "mesh.glb"
    fl_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC02_flashlight_masked" / "mesh" / "mesh.glb"
    chair_mesh = PROJECT_ROOT / "artifacts" / "phase01c6" / "benchmarks" / "TC03_chair" / "mesh" / "mesh.glb"

    # TC01: Real Physical Dice Orbital Video
    dice_video = PROJECT_ROOT / "datasets" / "videos" / "dice_orbital.mp4"
    if dice_video.exists():
        rec_dice = run_video_benchmark_case(
            test_id="TC01",
            title="Real Physical Dice Orbital Video",
            input_source=dice_video,
            output_dir=base_out / "TC01_real_dice_video",
            target_prompt="dice",
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            profile=CaptureQualityProfile.STANDARD,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_dice)

    # TC02: Tactical Flashlight Continuous Turntable Video
    fl_video = PROJECT_ROOT / "datasets" / "videos" / "flashlight_turntable.mp4"
    if fl_video.exists():
        rec_fl = run_video_benchmark_case(
            test_id="TC02",
            title="Tactical Flashlight Turntable Video",
            input_source=fl_video,
            output_dir=base_out / "TC02_flashlight_video",
            target_prompt="flashlight",
            mesh_path=fl_mesh if fl_mesh.exists() else None,
            profile=CaptureQualityProfile.STANDARD,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_fl)

    # TC03: Modern Chair Continuous Turntable Video
    chair_video = PROJECT_ROOT / "datasets" / "videos" / "chair_turntable.mp4"
    if chair_video.exists():
        rec_chair = run_video_benchmark_case(
            test_id="TC03",
            title="Modern Chair Turntable Video",
            input_source=chair_video,
            output_dir=base_out / "TC03_chair_video",
            target_prompt="chair",
            mesh_path=chair_mesh if chair_mesh.exists() else None,
            profile=CaptureQualityProfile.STANDARD,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_chair)

    # TC04: Mixed Evidence (Video Sweep + Still Close-up Photos)
    mixed_dir = PROJECT_ROOT / "datasets" / "videos" / "mixed_dice_evidence"
    if mixed_dir.exists():
        rec_mixed = run_video_benchmark_case(
            test_id="TC04",
            title="Mixed Video Sweep & Supplemental Photos",
            input_source=mixed_dir,
            output_dir=base_out / "TC04_mixed_dice_evidence",
            target_prompt="dice",
            mesh_path=dice_mesh if dice_mesh.exists() else None,
            profile=CaptureQualityProfile.STANDARD,
            verify_with_blender=True,
        )
        benchmark_records.append(rec_mixed)

    # TC05: Unsuitable Stationary Video (Rejection Test)
    stat_video = PROJECT_ROOT / "datasets" / "videos" / "unsuitable_stationary.mp4"
    if stat_video.exists():
        rec_stat = run_video_benchmark_case(
            test_id="TC05",
            title="Unsuitable Stationary Video (Rejection)",
            input_source=stat_video,
            output_dir=base_out / "TC05_unsuitable_stationary",
            profile=CaptureQualityProfile.QUICK,
            verify_with_blender=False,
        )
        benchmark_records.append(rec_stat)

    # TC06: Unsuitable Motion-Blurred Video (Rejection Test)
    blur_video = PROJECT_ROOT / "datasets" / "videos" / "unsuitable_blurred.mp4"
    if blur_video.exists():
        rec_blur = run_video_benchmark_case(
            test_id="TC06",
            title="Unsuitable Motion-Blurred Video (Rejection)",
            input_source=blur_video,
            output_dir=base_out / "TC06_unsuitable_blurred",
            profile=CaptureQualityProfile.QUICK,
            verify_with_blender=False,
        )
        benchmark_records.append(rec_blur)

    # Compile and save benchmark manifests
    summary_path = base_out / "summary.json"
    bench_root_path = PROJECT_ROOT / "benchmarks" / "phase01d_video_benchmark.json"

    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_records, f, indent=2)

    with open(bench_root_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_records, f, indent=2)

    # Print summary table
    print("\n" + "=" * 105)
    print(" OBJECTFORGE AI — PHASE 01D VIDEO-TO-3D RECONSTRUCTION BENCHMARK SUMMARY")
    print("=" * 105)
    print(f"{'Test ID':<8} {'Title':<38} {'Status':<10} {'Keyframes':<11} {'Observed':<10} {'Time (s)':<9} {'RAM':<9}")
    print("-" * 105)
    for rec in benchmark_records:
        kfs_str = f"{rec['selected_keyframes_count']}"
        obs_str = f"{rec['observed_surface_pct']}%" if rec['status'].upper() == "COMPLETED" else "N/A"
        time_str = f"{rec['duration_seconds']:.2f}"
        ram_str = f"{rec['memory_peak_mb']:.1f} MB"
        print(f"{rec['test_id']:<8} {rec['title'][:37]:<38} {rec['status']:<10} {kfs_str:<11} {obs_str:<10} {time_str:<9} {ram_str:<9}")
    print("=" * 105)
    print(f"[Summary] Saved benchmark results to:\n  - {summary_path}\n  - {bench_root_path}\n")


if __name__ == "__main__":
    main()
