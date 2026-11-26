"""
scripts/run_benchmarks_phase01c2.py

Executes comprehensive real-inference benchmarks across all 10 Phase 01C.2 test cases.
Measures execution timing, process memory, detection precision, bounding box IoU
against annotated ground truth, and exports detailed benchmark reports.
"""

import csv
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Any

import psutil
import torch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.analyze_object import analyze_single_image

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ObjectForge.BenchmarkRunner")


def compute_iou(boxA, boxB):
    """Computes IoU between two [ymin, xmin, ymax, xmax] boxes."""
    if boxA is None or boxB is None:
        return 0.0
    y1 = max(boxA[0], boxB[0])
    x1 = max(boxA[1], boxB[1])
    y2 = min(boxA[2], boxB[2])
    x2 = min(boxA[3], boxB[3])
    inter = max(0.0, y2 - y1) * max(0.0, x2 - x1)
    areaA = max(0.0, boxA[2] - boxA[0]) * max(0.0, boxA[3] - boxA[1])
    areaB = max(0.0, boxB[2] - boxB[0]) * max(0.0, boxB[3] - boxB[1])
    union = areaA + areaB - inter
    return inter / union if union > 0.0 else 0.0


def run_all_benchmarks():
    test_dir = PROJECT_ROOT / "datasets" / "test_suite_phase01c2"
    manifest_path = test_dir / "manifest.json"
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    artifacts_root = PROJECT_ROOT / "artifacts" / "phase01c2"
    artifacts_root.mkdir(parents=True, exist_ok=True)
    benchmarks_dir = PROJECT_ROOT / "benchmarks"
    benchmarks_dir.mkdir(parents=True, exist_ok=True)

    results = []
    process = psutil.Process()

    logger.info(f"Starting execution across {len(manifest)} test cases...")

    for filename, meta in manifest.items():
        image_path = test_dir / filename
        case_name = Path(filename).stem
        out_dir = artifacts_root / case_name

        ram_pre = process.memory_info().rss / (1024 * 1024)
        t0 = time.time()

        if case_name == "10_corrupted_image":
            # Expect exception / error exit code
            try:
                code = analyze_single_image(
                    image_path=image_path,
                    output_dir=out_dir,
                    device="cpu",
                    model_name="yolov8s-worldv2",
                    query=None,
                    confidence=0.15,
                    target_id=None,
                    target_bbox=None,
                    quality_profile="standard",
                )
                success = (code == 0)
                error_msg = None
            except Exception as e:
                success = False
                error_msg = str(e)
                logger.info(f"Corrupted image correctly handled: {e}")
        else:
            query = None
            if "flashlight" in case_name:
                query = "flashlight,lens,grip,strap"
            elif "shoe" in case_name:
                query = "shoe,sole,laces"
            elif "mechanical" in case_name:
                query = "mechanical component,gear,hole"
            elif "unusual" in case_name:
                query = "sculpture,ribbon,loop"

            try:
                code = analyze_single_image(
                    image_path=image_path,
                    output_dir=out_dir,
                    device="cpu",
                    model_name="yolov8s-worldv2",
                    query=query,
                    confidence=0.10,
                    target_id=None,
                    target_bbox=None,
                    quality_profile="standard",
                )
                success = (code == 0)
                error_msg = None
            except Exception as e:
                success = False
                error_msg = str(e)
                logger.error(f"Execution failed on {filename}: {e}")

        duration = time.time() - t0
        ram_post = process.memory_info().rss / (1024 * 1024)

        # Inspect generated metrics if available
        metrics_file = out_dir / "inference_metrics.json"
        det_count = 0
        target_label = "none"
        target_conf = 0.0
        target_cat = "none"
        timing_det = 0.0
        timing_und = 0.0
        iou = 0.0

        if metrics_file.exists():
            with open(metrics_file, "r", encoding="utf-8") as mf:
                mdata = json.load(mf)
                det_count = mdata.get("detections_count", 0)
                target_label = mdata.get("target_label", "none") or "none"
                target_conf = mdata.get("target_confidence", 0.0) or 0.0
                target_cat = mdata.get("target_category", "none") or "none"
                timing_det = mdata.get("timing", {}).get("detection_seconds", 0.0)
                timing_und = mdata.get("timing", {}).get("understanding_seconds", 0.0)

            # Compute IoU if ground truth bbox exists
            gt_bbox = meta.get("ground_truth_bbox")
            target_bbox_file = out_dir / "detections.json"
            if gt_bbox and target_bbox_file.exists():
                with open(target_bbox_file, "r", encoding="utf-8") as df:
                    dets = json.load(df)
                    target_det = next((d for d in dets if d.get("is_target")), None)
                    if target_det:
                        iou = compute_iou(gt_bbox, target_det.get("bounding_box_2d"))

        rec = {
            "test_case": case_name,
            "filename": filename,
            "expected_category": meta.get("category"),
            "expected_label": meta.get("expected_label"),
            "success": success,
            "error_msg": error_msg,
            "detections_count": det_count,
            "target_label": target_label,
            "target_category": target_cat,
            "target_confidence": round(target_conf, 3),
            "bounding_box_iou": round(iou, 3),
            "detection_duration_s": round(timing_det, 3),
            "understanding_duration_s": round(timing_und, 3),
            "total_duration_s": round(duration, 3),
            "ram_mb": round(ram_post, 1),
            "actual_device": "cpu",
        }
        results.append(rec)
        logger.info(
            f"Case '{case_name}': Success={success}, Detections={det_count}, "
            f"Target={target_label} ({target_conf:.2f}), IoU={iou:.2f}, Time={duration:.2f}s"
        )

    # Export results JSON
    json_path = benchmarks_dir / "phase01c2_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # Export results CSV
    csv_path = benchmarks_dir / "phase01c2_results.csv"
    if results:
        keys = list(results[0].keys())
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)

    logger.info(f"Benchmarks completed! Reports saved to {json_path} and {csv_path}")
    return results


if __name__ == "__main__":
    run_all_benchmarks()
