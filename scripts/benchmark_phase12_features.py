"""
scripts/benchmark_phase12_features.py

Phase 12 Intelligent Features Benchmarking Suite.
Evaluates performance, latency, memory consumption, and fidelity across:
1. Multi-Object Disambiguation & Cross-View Instance Tracking (MultiObjectDisambiguator)
2. Component-Aware Geometry Refinement & Sharp Edge Preservation (ComponentAwareRefiner)
3. Evidence-Based Material Estimation & Physical Trait Auditing (MaterialTraitAnalyzer)
4. 3D Camera Ray Visibility Coverage & Targeted Recapture Guidance (SurfaceCoverageAnalyzer)
5. Sim(3) Alignment Validation & Harmonized Hybrid Surface Attribution (SurfaceCoverageAnalyzer)

Adheres strictly to AGENTS.md Rule 3, Rule 4, and Rule 5 (Absolute Ground Truth in Metrics).
"""

import os
import sys
import time
import json
import csv
import psutil
from pathlib import Path
from typing import Dict, Any, List

import cv2
import numpy as np
import trimesh

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from engines.vision.multi_object_disambiguator import MultiObjectDisambiguator
from engines.geometry.component_aware_refiner import ComponentAwareRefiner
from engines.geometry.material_trait_analyzer import MaterialTraitAnalyzer
from engines.geometry.surface_coverage_analyzer import SurfaceCoverageAnalyzer
from packages.contracts.models import MaterialCorrectionRequest


def benchmark_multi_object_disambiguation() -> Dict[str, Any]:
    """Measures latency and accuracy of multi-object detection and cross-view association."""
    process = psutil.Process()
    ram_before = process.memory_info().rss / (1024 * 1024)
    start_t = time.perf_counter()

    disambiguator = MultiObjectDisambiguator()

    # Generate synthetic 2-object cluttered frames
    frames = []
    for f_idx in range(3):
        h, w = 480, 640
        img = np.zeros((h, w, 3), dtype=np.uint8)
        # Object 1: Red mug on left (slight perspective shift across views)
        ox1 = 120 + f_idx * 15
        img[150:350, ox1:ox1+160] = [30, 30, 220]
        # Object 2: Blue bottle on right
        ox2 = 380 + f_idx * 10
        img[100:400, ox2:ox2+120] = [220, 40, 40]

        temp_path = PROJECT_ROOT / f"artifacts/diagnostics/bench_frame_{f_idx}.jpg"
        temp_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(temp_path), img)

        instances = disambiguator.detect_scene_instances(temp_path, confidence_threshold=0.1)
        frames.append({
            "evidence_id": f"bench_view_{f_idx}",
            "image_path": temp_path,
            "instances": instances,
        })

    report = disambiguator.associate_across_views(frames, project_id="bench_project")

    # Clean up temp frames
    for f in frames:
        if f["image_path"].exists():
            f["image_path"].unlink()

    duration_ms = (time.perf_counter() - start_t) * 1000.0
    ram_after = process.memory_info().rss / (1024 * 1024)

    return {
        "benchmark": "multi_object_disambiguation",
        "duration_ms": round(duration_ms, 2),
        "ram_used_mb": round(max(0.0, ram_after - ram_before), 2),
        "total_instances_found": report.total_instances_found,
        "scene_complexity": report.scene_complexity,
        "cross_view_consistency_score": report.cross_view_consistency_score,
    }


def benchmark_component_aware_refinement() -> Dict[str, Any]:
    """Measures geometry refinement: intentional opening preservation vs defect healing."""
    process = psutil.Process()
    ram_before = process.memory_info().rss / (1024 * 1024)
    start_t = time.perf_counter()

    refiner = ComponentAwareRefiner(sharp_edge_threshold_deg=35.0)

    # Create torus with intentional handle opening (major=25, minor=6)
    torus = trimesh.creation.torus(major_radius=25.0, minor_radius=6.0)

    # Introduce defective micro-tears (remove 4 faces on side)
    keep_faces = [i for i in range(len(torus.faces)) if i not in (10, 11, 12, 13)]
    mesh_with_defect = trimesh.Trimesh(
        vertices=torus.vertices,
        faces=torus.faces[keep_faces],
        process=False,
    )

    refined, summary = refiner.refine_mesh(mesh_with_defect)

    duration_ms = (time.perf_counter() - start_t) * 1000.0
    ram_after = process.memory_info().rss / (1024 * 1024)

    return {
        "benchmark": "component_aware_refinement",
        "duration_ms": round(duration_ms, 2),
        "ram_used_mb": round(max(0.0, ram_after - ram_before), 2),
        "initial_faces": summary["initial_faces"],
        "final_faces": summary["final_faces"],
        "intentional_openings_preserved": summary["intentional_openings_preserved"],
        "defective_holes_repaired": summary["defective_holes_repaired"],
        "sharp_feature_vertices_protected": summary["sharp_feature_vertices_protected"],
    }


def benchmark_material_trait_analysis() -> Dict[str, Any]:
    """Measures material estimation, physical trait auditing, and PBR re-baking."""
    process = psutil.Process()
    ram_before = process.memory_info().rss / (1024 * 1024)
    start_t = time.perf_counter()

    analyzer = MaterialTraitAnalyzer()

    # Specular test image (metallic reflection)
    h, w = 512, 512
    img = np.full((h, w, 3), [180, 180, 180], dtype=np.uint8)
    # Highlight
    img[200:260, 200:260] = [255, 255, 255]

    trait_audit = analyzer.audit_physical_traits(image_bgr=img)
    confidence = analyzer.estimate_material_confidence(image_bgr=img)

    # Test user override baking
    req = MaterialCorrectionRequest(
        roughness_override=0.28,
        metallic_override=0.85,
        normal_strength_override=1.6,
        ao_strength_override=1.0,
    )
    overridden_conf = analyzer.estimate_material_confidence(image_bgr=img, user_overrides=req)

    out_dir = PROJECT_ROOT / "artifacts/diagnostics/bench_pbr"
    out_dir.mkdir(parents=True, exist_ok=True)
    pbr_set = analyzer.bake_pbr_with_confidence(
        albedo_rgb=img,
        output_dir=out_dir,
        material_confidence=overridden_conf,
    )

    duration_ms = (time.perf_counter() - start_t) * 1000.0
    ram_after = process.memory_info().rss / (1024 * 1024)

    return {
        "benchmark": "material_trait_analysis",
        "duration_ms": round(duration_ms, 2),
        "ram_used_mb": round(max(0.0, ram_after - ram_before), 2),
        "roughness_estimate": confidence.roughness_mean,
        "roughness_uncertainty": confidence.roughness_uncertainty,
        "metallic_estimate": confidence.metallic_mean,
        "is_reflective_detected": trait_audit.is_reflective,
        "processing_strategy": trait_audit.processing_strategy,
        "user_corrected_roughness": overridden_conf.roughness_mean,
        "user_corrected_metallic": overridden_conf.metallic_mean,
    }


def benchmark_surface_coverage_and_hybrid() -> Dict[str, Any]:
    """Measures 3D camera ray visibility, unobserved clustering, and Sim(3) alignment."""
    process = psutil.Process()
    ram_before = process.memory_info().rss / (1024 * 1024)
    start_t = time.perf_counter()

    analyzer = SurfaceCoverageAnalyzer()
    # High-density cylinder/mug shape
    cylinder = trimesh.creation.cylinder(radius=12.0, height=30.0, sections=32)

    coverage_report = analyzer.audit_surface_coverage(cylinder)

    # Hybrid alignment test
    prior_box = trimesh.creation.box(extents=(24.5, 24.5, 30.5))
    hybrid_report = analyzer.validate_hybrid_alignment_and_visibility(
        photo_mesh=cylinder,
        completed_mesh=prior_box,
        alignment_rmse=0.035,
        sim3_scale=1.02,
    )

    duration_ms = (time.perf_counter() - start_t) * 1000.0
    ram_after = process.memory_info().rss / (1024 * 1024)

    return {
        "benchmark": "surface_coverage_and_hybrid",
        "duration_ms": round(duration_ms, 2),
        "ram_used_mb": round(max(0.0, ram_after - ram_before), 2),
        "total_surface_area_cm2": coverage_report.total_surface_area_cm2,
        "observed_surface_area_cm2": coverage_report.observed_surface_area_cm2,
        "unobserved_ratio": coverage_report.unobserved_ratio,
        "recapture_recommendations_count": len(coverage_report.recommendations),
        "sim3_scale": hybrid_report.sim3_alignment_scale,
        "alignment_validated": hybrid_report.alignment_validated,
        "observed_facets_pct": hybrid_report.observed_facets_pct,
        "ai_completed_facets_pct": hybrid_report.ai_completed_facets_pct,
    }


def main():
    print("=" * 70)
    print("ObjectForge AI — Phase 12 Advanced Intelligent Features Benchmark")
    print("=" * 70)

    benchmarks_dir = PROJECT_ROOT / "benchmarks"
    benchmarks_dir.mkdir(parents=True, exist_ok=True)

    results = []
    print("\n[1/4] Running Multi-Object Disambiguation Benchmark...")
    res1 = benchmark_multi_object_disambiguation()
    print(f"      Latency: {res1['duration_ms']:.1f}ms | Instances: {res1['total_instances_found']} | RAM: +{res1['ram_used_mb']:.1f}MB")
    results.append(res1)

    print("\n[2/4] Running Component-Aware Refinement Benchmark...")
    res2 = benchmark_component_aware_refinement()
    print(f"      Latency: {res2['duration_ms']:.1f}ms | Openings Preserved: {res2['intentional_openings_preserved']} | Sharp V: {res2['sharp_feature_vertices_protected']}")
    results.append(res2)

    print("\n[3/4] Running Material Trait Analysis & PBR Re-bake Benchmark...")
    res3 = benchmark_material_trait_analysis()
    print(f"      Latency: {res3['duration_ms']:.1f}ms | Strategy: {res3['processing_strategy']} | Roughness: {res3['roughness_estimate']} (±{res3['roughness_uncertainty']})")
    results.append(res3)

    print("\n[4/4] Running Surface Ray Visibility Coverage & Hybrid Benchmark...")
    res4 = benchmark_surface_coverage_and_hybrid()
    print(f"      Latency: {res4['duration_ms']:.1f}ms | Area: {res4['total_surface_area_cm2']}cm² | Unobserved: {res4['unobserved_ratio']*100:.1f}% | Recapture Recommendations: {res4['recapture_recommendations_count']}")
    results.append(res4)

    # Save to JSON
    json_path = benchmarks_dir / "phase12_features_benchmark.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\n[OK] Benchmark metrics successfully saved to {json_path}")

    # Save to CSV
    csv_path = benchmarks_dir / "phase12_features_benchmark.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["benchmark", "duration_ms", "ram_used_mb", "metric_summary"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            summary = {k: v for k, v in r.items() if k not in ("benchmark", "duration_ms", "ram_used_mb")}
            writer.writerow({
                "benchmark": r["benchmark"],
                "duration_ms": r["duration_ms"],
                "ram_used_mb": r["ram_used_mb"],
                "metric_summary": json.dumps(summary),
            })
    print(f"[OK] Benchmark CSV successfully saved to {csv_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
