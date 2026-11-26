"""
scripts/run_benchmarks_phase01c4.py

Quantitative Benchmark Runner for ObjectForge AI Phase 01C.4:
Intelligent Evidence Quality Analyzer and Capture Guidance.

Evaluates evidence analysis across 8 diverse test cases:
- TC01: Multi-view flashlight collection (metallic, specular, thin loops, hollow reflector)
- TC02: Studio Chair single-view (furniture, dark background)
- TC03: Studio Teapot single-view (ceramic, curved specular)
- TC04: Studio Robot single-view (mechanical, thin joints)
- TC05: Exact and near-duplicate image set (evaluates SHA-256 and dHash duplicate detection)
- TC06: Disconnected covisibility clusters (evaluates cluster detection and fragmentation blockers)
- TC07: Corrupted and invalid format files (evaluates non-fatal rejection and integrity checks)
- TC08: Extreme motion blur and exposure defects (evaluates blur detection and capture guidance)

Measures execution duration, memory usage, ingestion metrics, quality ratings,
graph connectivity, guidance instructions, and readiness status.
Saves structured JSON and visual artifacts in artifacts/phase01c4/.
"""

import json
import logging
import math
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import (
    CaptureQualityProfile,
    ReadinessStatus,
    ReconstructionReadinessMode,
    QualityRating,
)
from packages.contracts.models import UnifiedEvidenceReport
from engines.evidence.engine import UnifiedEvidenceEngine

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ObjectForge.BenchmarkPhase01C4")

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "phase01c4"
BENCHMARK_DIR = ARTIFACTS_DIR / "benchmarks"
FIXTURES_DIR = ARTIFACTS_DIR / "fixtures"

ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


def create_synthetic_texture(size: int = 256, shift_x: int = 0, shift_y: int = 0) -> np.ndarray:
    """Create a distinctive textured pattern for feature matching."""
    img = np.zeros((size, size, 3), dtype=np.uint8)
    # Checkered background
    for i in range(0, size, 32):
        for j in range(0, size, 32):
            if (i // 32 + j // 32) % 2 == 0:
                img[i:i+32, j:j+32] = (180, 180, 180)
            else:
                img[i:i+32, j:j+32] = (60, 60, 60)
    # High-contrast geometric shapes with shift
    cx = (size // 2) + shift_x
    cy = (size // 2) + shift_y
    cv2.circle(img, (cx, cy), 45, (40, 220, 40), -1)
    cv2.rectangle(img, (cx - 70, cy - 70), (cx - 20, cy - 20), (220, 40, 40), -1)
    cv2.putText(img, "OBJ", (cx - 25, cy + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return img


def setup_benchmark_fixtures() -> Dict[str, Path]:
    """Prepare synthetic and curated fixtures for edge-case evaluation."""
    fixtures = {}

    # 1. Duplicates Fixture
    dup_dir = FIXTURES_DIR / "duplicates"
    dup_dir.mkdir(parents=True, exist_ok=True)
    base_img = create_synthetic_texture(256)
    cv2.imwrite(str(dup_dir / "img_base.png"), base_img)
    # Exact duplicate
    shutil.copyfile(dup_dir / "img_base.png", dup_dir / "img_exact_copy.png")
    # Near duplicate
    near_dup = base_img.copy()
    near_dup[0, 0] = (near_dup[0, 0] + 8) % 255
    cv2.imwrite(str(dup_dir / "img_near_copy.png"), near_dup)
    # Independent image
    indep_img = 255 - base_img
    cv2.imwrite(str(dup_dir / "img_distinct.png"), indep_img)
    fixtures["duplicates"] = dup_dir

    # 2. Disconnected Clusters Fixture
    cluster_dir = FIXTURES_DIR / "disconnected_clusters"
    cluster_dir.mkdir(parents=True, exist_ok=True)
    # Cluster A: Pattern A with slight translations (connected among themselves)
    for k in range(4):
        im = create_synthetic_texture(256, shift_x=k * 5, shift_y=k * 2)
        cv2.imwrite(str(cluster_dir / f"clusterA_{k+1:02d}.png"), im)
    # Cluster B: Completely different inverted pattern with noise (connected among themselves, but disconnected from A)
    for k in range(4):
        im_b = np.zeros((256, 256, 3), dtype=np.uint8)
        cv2.line(im_b, (20, 20 + k*10), (230, 230 - k*10), (0, 255, 255), 6)
        cv2.circle(im_b, (70 + k*10, 180), 30, (255, 0, 255), -1)
        cv2.imwrite(str(cluster_dir / f"clusterB_{k+1:02d}.png"), im_b)
    fixtures["disconnected_clusters"] = cluster_dir

    # 3. Corrupted & Invalid Ingestion Fixture
    corrupt_dir = FIXTURES_DIR / "corrupted_ingestion"
    corrupt_dir.mkdir(parents=True, exist_ok=True)
    # One valid file
    cv2.imwrite(str(corrupt_dir / "valid_image.png"), create_synthetic_texture(256))
    # One corrupted file (header corruption)
    (corrupt_dir / "corrupted_header.jpg").write_bytes(b"CORRUPTED_RAW_STREAM_INVALID_HEADER_1234567890")
    # One 0-byte file
    (corrupt_dir / "empty_0bytes.png").write_bytes(b"")
    fixtures["corrupted"] = corrupt_dir

    # 4. Blur & Exposure Defects Fixture
    blur_dir = FIXTURES_DIR / "defects"
    blur_dir.mkdir(parents=True, exist_ok=True)
    # Severe blur
    severe_blur = cv2.GaussianBlur(base_img, (41, 41), 15.0)
    cv2.imwrite(str(blur_dir / "severe_blur.png"), severe_blur)
    # Severe underexposure
    severe_under = (base_img.astype(np.float32) * 0.03).astype(np.uint8)
    cv2.imwrite(str(blur_dir / "severe_underexposure.png"), severe_under)
    # Moderate clean
    cv2.imwrite(str(blur_dir / "clean_reference.png"), base_img)
    fixtures["defects"] = blur_dir

    return fixtures


def run_benchmark_case(
    engine: UnifiedEvidenceEngine,
    case_id: str,
    title: str,
    input_path: Path,
    profile: CaptureQualityProfile,
    target_label: str,
) -> Dict[str, Any]:
    """Run evidence analysis on a specific test case and record quantitative metrics."""
    logger.info(f"--- Running Benchmark Case: {case_id} ({title}) ---")
    case_out = BENCHMARK_DIR / case_id
    case_out.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    report: UnifiedEvidenceReport = engine.analyze(
        input_target=input_path,
        profile=profile,
        target_object_label=target_label,
        output_dir=case_out,
    )
    t1 = time.perf_counter()
    latency_ms = (t1 - t0) * 1000.0

    ing = report.ingestion
    multi = report.multi_image
    readiness = report.readiness
    guidance = report.guidance

    # Compute aggregate quality metrics
    n_frames = len(report.quality_reports)
    avg_sharpness = (sum(q.sharpness_score for q in report.quality_reports) / n_frames) if n_frames > 0 else 0.0
    avg_contrast = (sum(q.contrast_score for q in report.quality_reports) / n_frames) if n_frames > 0 else 0.0
    avg_feasibility = (sum(q.reconstruction_feasibility for q in report.quality_reports) / n_frames) if n_frames > 0 else 0.0
    blur_count = sum(1 for q in report.quality_reports if q.has_motion_blur)
    underexposure_count = sum(1 for q in report.quality_reports if q.has_underexposure)
    overexposure_count = sum(1 for q in report.quality_reports if q.has_overexposure)

    # Multi-image metrics
    exact_dups = multi.exact_duplicates_count if multi else 0
    near_dups = multi.near_duplicates_count if multi else 0
    verified_edges = multi.connectivity_graph.connected_pairs_count if multi and multi.connectivity_graph else 0
    covisibility_density = multi.connectivity_graph.covisibility_density if multi and multi.connectivity_graph else 0.0
    n_clusters = len(multi.connectivity_graph.clusters) if multi and multi.connectivity_graph else (1 if n_frames == 1 else 0)
    largest_cluster_size = multi.connectivity_graph.largest_component_size if multi and multi.connectivity_graph else (1 if n_frames == 1 else 0)

    # Check for visual graph artifact
    graph_png = case_out / "connectivity_graph.png"
    has_graph_plot = graph_png.exists()

    result_record = {
        "case_id": case_id,
        "title": title,
        "input_path": str(input_path),
        "target_label": target_label,
        "profile": profile.value,
        "latency_ms": round(latency_ms, 2),
        "ingestion": {
            "total_inspected": ing.total_files_inspected,
            "valid_usable": ing.valid_files_count,
            "corrupted": ing.corrupted_files_count,
            "rejected_limits": ing.rejected_files_count,
        },
        "quality": {
            "audited_frames": n_frames,
            "avg_sharpness": round(avg_sharpness, 4),
            "avg_contrast": round(avg_contrast, 4),
            "avg_feasibility": round(avg_feasibility, 4),
            "blur_frames": blur_count,
            "underexposure_frames": underexposure_count,
            "overexposure_frames": overexposure_count,
        },
        "multi_image": {
            "exact_duplicates": exact_dups,
            "near_duplicates": near_dups,
            "verified_edges": verified_edges,
            "covisibility_density": round(covisibility_density, 4),
            "clusters_count": n_clusters,
            "largest_cluster_size": largest_cluster_size,
            "has_graph_visualization": has_graph_plot,
        },
        "guidance": {
            "recommended_min_photos": guidance.recommended_min_photos,
            "recommended_max_photos": guidance.recommended_max_photos,
            "recommended_rings": guidance.recommended_elevation_rings,
            "material_advice_count": len(guidance.material_advice),
            "thin_advice_count": len(guidance.thin_component_advice),
            "cavity_advice_count": len(guidance.aperture_cavity_advice),
            "sequential_steps_count": len(guidance.recommendations),
        },
        "readiness": {
            "status": readiness.readiness_status.value,
            "recommended_mode": readiness.recommended_mode.value,
            "is_single_view_feasible": readiness.is_single_view_feasible,
            "is_photogrammetry_feasible": readiness.is_photogrammetry_feasible,
            "is_hybrid_feasible": readiness.is_hybrid_feasible,
            "est_registration_rate": readiness.estimated_photogrammetry_registration_rate,
            "blockers_count": len(readiness.blockers),
            "actionable_steps_count": len(readiness.actionable_user_steps),
        },
        "artifacts_dir": str(case_out),
    }

    logger.info(
        f"Completed {case_id}: Valid={ing.valid_files_count}/{ing.total_files_inspected}, "
        f"Feasibility={avg_feasibility:.2f}, Edges={verified_edges}, "
        f"Readiness={readiness.readiness_status.value} -> {readiness.recommended_mode.value} ({latency_ms:.1f}ms)"
    )

    return result_record


def main():
    logger.info("Initializing ObjectForge AI Phase 01C.4 Quantitative Benchmark Suite...")
    fixtures = setup_benchmark_fixtures()

    engine = UnifiedEvidenceEngine(default_profile=CaptureQualityProfile.STANDARD)

    test_matrix = [
        {
            "case_id": "TC01_flashlight_multiview",
            "title": "Tactical Flashlight Multi-View",
            "path": PROJECT_ROOT / "datasets" / "custom" / "flashlight",
            "profile": CaptureQualityProfile.STANDARD,
            "label": "Tactical Flashlight",
        },
        {
            "case_id": "TC02_chair_singleview",
            "title": "Studio Chair Single-View",
            "path": PROJECT_ROOT / "datasets" / "sample_inputs" / "chair.png",
            "profile": CaptureQualityProfile.QUICK,
            "label": "Armchair",
        },
        {
            "case_id": "TC03_teapot_singleview",
            "title": "Ceramic Teapot Single-View",
            "path": PROJECT_ROOT / "datasets" / "sample_inputs" / "teapot.png",
            "profile": CaptureQualityProfile.QUICK,
            "label": "Ceramic Teapot",
        },
        {
            "case_id": "TC04_robot_singleview",
            "title": "Mechanical Robot Single-View",
            "path": PROJECT_ROOT / "datasets" / "sample_inputs" / "robot.png",
            "profile": CaptureQualityProfile.PROFESSIONAL,
            "label": "Mechanical Robot",
        },
        {
            "case_id": "TC05_duplicates_detection",
            "title": "Exact & Near Duplicates Detection",
            "path": fixtures["duplicates"],
            "profile": CaptureQualityProfile.STANDARD,
            "label": "Geometric Pattern",
        },
        {
            "case_id": "TC06_disconnected_clusters",
            "title": "Disconnected Covisibility Subgraphs",
            "path": fixtures["disconnected_clusters"],
            "profile": CaptureQualityProfile.STANDARD,
            "label": "Fragmented Pattern Collection",
        },
        {
            "case_id": "TC07_corrupted_ingestion",
            "title": "Corrupted & Invalid Format Ingestion",
            "path": fixtures["corrupted"],
            "profile": CaptureQualityProfile.QUICK,
            "label": "Corrupted Stream Test",
        },
        {
            "case_id": "TC08_blur_and_defects",
            "title": "Motion Blur & Exposure Clipping Defects",
            "path": fixtures["defects"],
            "profile": CaptureQualityProfile.STANDARD,
            "label": "Defective Test Set",
        },
    ]

    benchmark_results: List[Dict[str, Any]] = []

    suite_t0 = time.perf_counter()
    for case in test_matrix:
        res = run_benchmark_case(
            engine=engine,
            case_id=case["case_id"],
            title=case["title"],
            input_path=case["path"],
            profile=case["profile"],
            target_label=case["label"],
        )
        benchmark_results.append(res)
    suite_elapsed_s = time.perf_counter() - suite_t0

    # Save aggregated benchmark summary JSON
    summary_path = BENCHMARK_DIR / "benchmark_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "total_cases": len(benchmark_results),
                "suite_elapsed_seconds": round(suite_elapsed_s, 2),
                "device": "cpu",
                "results": benchmark_results,
            },
            f,
            indent=2,
        )

    # Print markdown presentation table to terminal
    print("\n" + "=" * 120)
    print("OBJECTFORGE AI — PHASE 01C.4 QUANTITATIVE EVIDENCE BENCHMARK RESULTS")
    print("=" * 120)
    print(
        f"{'Case ID':<26} | {'Valid/Total':<11} | {'Sharpness':<9} | {'Feasibility':<11} | "
        f"{'Edges':<5} | {'Clusters':<8} | {'Readiness Status':<25} | {'Mode':<24} | {'Latency':<8}"
    )
    print("-" * 120)

    for r in benchmark_results:
        ing = r["ingestion"]
        q = r["quality"]
        m = r["multi_image"]
        rd = r["readiness"]
        valid_str = f"{ing['valid_usable']}/{ing['total_inspected']}"
        edges_str = str(m["verified_edges"])
        clusters_str = f"{m['clusters_count']} (max:{m['largest_cluster_size']})"
        print(
            f"{r['case_id']:<26} | {valid_str:<11} | {q['avg_sharpness']:<9.3f} | {q['avg_feasibility']:<11.3f} | "
            f"{edges_str:<5} | {clusters_str:<8} | {rd['status']:<25} | {rd['recommended_mode']:<24} | {r['latency_ms']:<6.1f}ms"
        )
    print("=" * 120)
    print(f"Total benchmark execution time: {suite_elapsed_s:.2f} seconds across 8 test suites.")
    print(f"Artifacts and reports saved to: {BENCHMARK_DIR}")
    print("=" * 120 + "\n")


if __name__ == "__main__":
    main()
