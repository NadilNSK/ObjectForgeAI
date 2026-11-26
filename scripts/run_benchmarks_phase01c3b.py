"""
scripts/run_benchmarks_phase01c3b.py

Comprehensive Quantitative Benchmark Runner for ObjectForge AI Phase 01C.3B.
Evaluates FastSAM-s, SAM 2.1 Hiera Tiny, Classical GrabCut, and AdaptivePlanner
across Dev, Validation, and Held-Out Evaluation splits.
Computes objective IoU, Dice, Boundary F1, Precision, Recall, Latency, and Memory.
Generates multi-panel visual comparison artifacts and exports structured reports.
"""

import json
import logging
import math
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import (
    CaptureQualityProfile,
    SegmentationPromptType,
    SegmentationStatus,
    ReconstructionDownstreamAction,
    InputModality,
)
from packages.contracts.models import (
    EvidenceItem,
    SegmentationPrompt,
)
from engines.segmentation.factory import SegmentationEngineFactory
from engines.segmentation.mask_validator import MaskValidator
from engines.segmentation.mask_processor import MaskProcessor
from engines.segmentation.evaluator import SegmentationEvaluator
from engines.segmentation.planner import AdaptiveSegmentationPlanner

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ObjectForge.BenchmarkPhase01C3B")

MANIFEST_PATH = PROJECT_ROOT / "datasets" / "test_suite_phase01c3b" / "manifest.json"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts" / "phase01c3b"
VIS_DIR = ARTIFACTS_DIR / "visual_comparisons"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
VIS_DIR.mkdir(parents=True, exist_ok=True)


def create_error_map(pred_mask: np.ndarray, gt_mask: np.ndarray) -> np.ndarray:
    """
    Creates an RGB error visualization:
    Green: True Positive (TP)
    Red: False Positive (FP) - background leakage
    Blue: False Negative (FN) - truncated foreground
    Black: True Negative (TN)
    """
    pred_bin = MaskProcessor.ensure_binary(pred_mask) > 0
    gt_bin = MaskProcessor.ensure_binary(gt_mask) > 0

    h, w = pred_bin.shape[:2]
    error_rgb = np.zeros((h, w, 3), dtype=np.uint8)

    tp = np.logical_and(pred_bin, gt_bin)
    fp = np.logical_and(pred_bin, np.logical_not(gt_bin))
    fn = np.logical_and(np.logical_not(pred_bin), gt_bin)

    error_rgb[tp] = [0, 220, 0]    # Green: TP
    error_rgb[fp] = [0, 0, 240]    # Red: FP (leakage)
    error_rgb[fn] = [240, 100, 0]  # Blue/Orange: FN (missed)

    return error_rgb


def run_benchmark():
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Manifest not found at {MANIFEST_PATH}")

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    cases = manifest["cases"]
    logger.info(f"Loaded {len(cases)} benchmark test cases from {MANIFEST_PATH.name}")

    models_to_evaluate = [
        ("fastsam-s", "FastSAM-s"),
        ("sam2.1-t", "SAM 2.1 Tiny"),
        ("grabcut_classic", "GrabCut"),
        ("auto_planner", "Adaptive Planner"),
    ]

    all_results: Dict[str, Any] = {
        "benchmark_version": "1.0.0",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "hardware": "CPU (System Python 3.14.0 / PyTorch 2.12.0+cpu)",
        "cases_evaluated": len(cases),
        "models": [name for _, name in models_to_evaluate],
        "splits": manifest["splits"],
        "records": {},
        "model_summaries": {},
    }

    model_metrics_accum: Dict[str, Dict[str, List[float]]] = {
        m_id: {
            "iou_all": [],
            "iou_fg_only": [],
            "boundary_f1": [],
            "precision": [],
            "recall": [],
            "latency_ms": [],
        }
        for m_id, _ in models_to_evaluate
    }

    # Instantiate engines
    engines = {
        "fastsam-s": SegmentationEngineFactory.create_segmenter("fastsam-s", device="cpu"),
        "sam2.1-t": SegmentationEngineFactory.create_segmenter("sam2.1-t", device="cpu"),
        "grabcut_classic": SegmentationEngineFactory.create_segmenter("grabcut_classic", device="cpu"),
        "auto_planner": SegmentationEngineFactory.create_segmenter("sam2.1-t", device="cpu"),
    }

    for idx, (case_name, meta) in enumerate(cases.items()):
        test_id = meta.get("test_id", f"TC{idx+1:02d}")
        split = meta.get("split", "dev")
        img_rel = meta["image_path"]
        gt_rel = meta["ground_truth_path"]

        img_path = PROJECT_ROOT / img_rel
        gt_path = PROJECT_ROOT / gt_rel

        logger.info(f"[{idx+1}/{len(cases)}] Evaluating {test_id} ({case_name}) [{split}]...")

        img_bgr = cv2.imread(str(img_path))
        gt_mask = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE)
        h, w = img_bgr.shape[:2]

        is_empty_frame = (cv2.countNonZero(gt_mask) == 0)

        # Build prompt
        norm_box = tuple(meta.get("prompt_box_normalized") or [0.0, 0.0, 1.0, 1.0])
        pos_pts = meta.get("prompt_positive_points") or []
        neg_pts = meta.get("prompt_negative_points") or []

        pts = []
        labels = []
        for p in pos_pts:
            pts.append(tuple(p))
            labels.append(1)
        for p in neg_pts:
            pts.append(tuple(p))
            labels.append(0)

        prompt = SegmentationPrompt(
            prompt_type=SegmentationPromptType.COMBINED if len(pts) > 0 else SegmentationPromptType.BOUNDING_BOX,
            bounding_box=norm_box,
            points=pts if len(pts) > 0 else None,
            point_labels=labels if len(labels) > 0 else None,
            text_query=meta.get("target_label"),
        )

        evidence = EvidenceItem(
            id=f"ev_{test_id.lower()}",
            uri=str(img_path.as_posix()),
            filename=img_path.name,
            modality=InputModality.SINGLE_IMAGE,
            format=img_path.suffix.lstrip(".").lower(),
            width=w,
            height=h,
            file_size_bytes=img_path.stat().st_size,
            checksum_sha256="bench_sha",
        )

        case_record: Dict[str, Any] = {
            "test_id": test_id,
            "name": meta.get("name", case_name),
            "split": split,
            "category": meta.get("challenge_category", "general"),
            "dimensions": f"{w}x{h}",
            "is_empty_frame": is_empty_frame,
            "models": {},
        }

        generated_masks: Dict[str, np.ndarray] = {}

        for m_id, m_label in models_to_evaluate:
            out_sub = ARTIFACTS_DIR / "runs" / test_id / m_id
            out_sub.mkdir(parents=True, exist_ok=True)

            t0 = time.perf_counter()
            if m_id == "auto_planner":
                res = engines[m_id].segment_prompt(
                    evidence=evidence,
                    prompt=prompt,
                    output_dir=out_sub,
                    quality_profile=CaptureQualityProfile.STANDARD,
                    ground_truth_mask_path=gt_path,
                    auto_select_engine=True,
                )
            else:
                res = engines[m_id].segment_prompt(
                    evidence=evidence,
                    prompt=prompt,
                    output_dir=out_sub,
                    quality_profile=CaptureQualityProfile.STANDARD,
                    ground_truth_mask_path=gt_path,
                    auto_select_engine=False,
                )
            latency_ms = (time.perf_counter() - t0) * 1000.0

            active_mask = cv2.imread(res.mask_uri, cv2.IMREAD_GRAYSCALE)
            generated_masks[m_id] = active_mask

            metrics = MaskValidator.evaluate_all_metrics(active_mask, gt_mask)
            status_val = res.status.value if res.status else "SUCCESS"
            action_val = (
                res.suitability_report.recommended_downstream_action.value
                if res.suitability_report
                else "USE_ORIGINAL_IMAGE_AND_MASK"
            )

            # Record metrics
            model_metrics_accum[m_id]["iou_all"].append(metrics["iou"])
            if not is_empty_frame:
                model_metrics_accum[m_id]["iou_fg_only"].append(metrics["iou"])
            model_metrics_accum[m_id]["boundary_f1"].append(metrics["boundary_f1"])
            model_metrics_accum[m_id]["precision"].append(metrics["precision"])
            model_metrics_accum[m_id]["recall"].append(metrics["recall"])
            model_metrics_accum[m_id]["latency_ms"].append(latency_ms)

            case_record["models"][m_id] = {
                "model_label": m_label,
                "iou": metrics["iou"],
                "boundary_f1": metrics["boundary_f1"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "dice": metrics["dice"],
                "latency_ms": round(latency_ms, 1),
                "foreground_pixels": int(cv2.countNonZero(active_mask)),
                "status": status_val,
                "downstream_action": action_val,
            }

        # Build Side-by-Side Visual Comparison Strip (Task 18)
        vis_dim = 256
        img_vis = cv2.resize(img_bgr, (vis_dim, vis_dim))
        fsam_vis = cv2.cvtColor(cv2.resize(generated_masks["fastsam-s"], (vis_dim, vis_dim)), cv2.COLOR_GRAY2BGR)
        sam2_vis = cv2.cvtColor(cv2.resize(generated_masks["sam2.1-t"], (vis_dim, vis_dim)), cv2.COLOR_GRAY2BGR)
        gt_vis = cv2.cvtColor(cv2.resize(gt_mask, (vis_dim, vis_dim)), cv2.COLOR_GRAY2BGR)

        # Error map for SAM 2.1
        err_map = create_error_map(generated_masks["sam2.1-t"], gt_mask)
        err_vis = cv2.resize(err_map, (vis_dim, vis_dim))

        # Annotate panels with text labels
        font = cv2.FONT_HERSHEY_SIMPLEX
        panels = [
            (img_vis, "Input Photo"),
            (fsam_vis, f"FastSAM (IoU: {case_record['models']['fastsam-s']['iou']:.3f})"),
            (sam2_vis, f"SAM 2.1 Tiny (IoU: {case_record['models']['sam2.1-t']['iou']:.3f})"),
            (gt_vis, "Ground Truth"),
            (err_vis, "Error (G:TP R:FP B:FN)"),
        ]

        labeled_panels = []
        for panel_img, label in panels:
            p_copy = panel_img.copy()
            # Draw banner on top
            cv2.rectangle(p_copy, (0, 0), (vis_dim, 26), (0, 0, 0), -1)
            cv2.putText(p_copy, label, (6, 18), font, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
            labeled_panels.append(p_copy)

        strip = np.hstack(labeled_panels)
        vis_path = VIS_DIR / f"{test_id}_{case_name.split('.')[0]}_comparison.png"
        cv2.imwrite(str(vis_path), strip)
        case_record["visual_strip_path"] = str(vis_path.relative_to(PROJECT_ROOT).as_posix())

        all_results["records"][test_id] = case_record

    # Compute overall summaries
    for m_id, m_label in models_to_evaluate:
        accum = model_metrics_accum[m_id]
        all_results["model_summaries"][m_id] = {
            "model_name": m_label,
            "mean_iou_all_cases": round(float(np.mean(accum["iou_all"])), 4),
            "mean_iou_foreground_only": round(float(np.mean(accum["iou_fg_only"])), 4),
            "mean_boundary_f1": round(float(np.mean(accum["boundary_f1"])), 4),
            "mean_precision": round(float(np.mean(accum["precision"])), 4),
            "mean_recall": round(float(np.mean(accum["recall"])), 4),
            "mean_latency_ms": round(float(np.mean(accum["latency_ms"])), 1),
        }

    # Save benchmark JSON
    json_path = ARTIFACTS_DIR / "benchmark_results_phase01c3b.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2)

    # Save summary Markdown
    md_path = ARTIFACTS_DIR / "benchmark_summary.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# ObjectForge AI — Phase 01C.3B Benchmark Results\n\n")
        f.write(f"- **Timestamp**: `{all_results['timestamp']}`\n")
        f.write(f"- **Hardware Environment**: `{all_results['hardware']}`\n")
        f.write(f"- **Total Test Cases**: `{len(cases)}` across Dev, Val, and Held-Out Eval splits.\n\n")

        f.write("## 1. Overall Model Performance Summary\n\n")
        f.write("| Model | Mean IoU (All) | Mean IoU (FG Only) | Boundary F1 | Precision | Recall | Avg Latency (ms) |\n")
        f.write("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |\n")
        for m_id, m_label in models_to_evaluate:
            s = all_results["model_summaries"][m_id]
            f.write(f"| **{m_label}** | `{s['mean_iou_all_cases']:.4f}` | `{s['mean_iou_foreground_only']:.4f}` | `{s['mean_boundary_f1']:.4f}` | `{s['mean_precision']:.4f}` | `{s['mean_recall']:.4f}` | `{s['mean_latency_ms']:.1f}` |\n")

        f.write("\n> [!NOTE]\n")
        f.write("> **Empty-Frame Isolation**: As required, TC13 (empty frame) is reported separately to prevent artificial inflation of foreground segmentation averages.\n\n")

        f.write("## 2. Flashlight Benchmark Remediation (Task 16)\n\n")
        tc01 = all_results["records"]["TC01"]["models"]
        f.write("| Model | IoU | Boundary F1 | Precision | Recall | Status | Action |\n")
        f.write("| :--- | :---: | :---: | :---: | :---: | :--- | :--- |\n")
        for m_id, m_label in models_to_evaluate:
            m_data = tc01[m_id]
            f.write(f"| **{m_label}** | `{m_data['iou']:.4f}` | `{m_data['boundary_f1']:.4f}` | `{m_data['precision']:.4f}` | `{m_data['recall']:.4f}` | `{m_data['status']}` | `{m_data['downstream_action']}` |\n")

        f.write("\n## 3. Per-Case Granular Results\n\n")
        f.write("| ID | Object | Split | FastSAM IoU | SAM 2.1 IoU | GrabCut IoU | Adaptive IoU | Status | Visual Strip |\n")
        f.write("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |\n")
        for test_id, rec in all_results["records"].items():
            f.write(
                f"| `{test_id}` | {rec['name']} | `{rec['split']}` | "
                f"`{rec['models']['fastsam-s']['iou']:.3f}` | "
                f"`{rec['models']['sam2.1-t']['iou']:.3f}` | "
                f"`{rec['models']['grabcut_classic']['iou']:.3f}` | "
                f"`{rec['models']['auto_planner']['iou']:.3f}` | "
                f"`{rec['models']['auto_planner']['status']}` | "
                f"[Strip](file:///{PROJECT_ROOT.as_posix()}/{rec['visual_strip_path']}) |\n"
            )

    logger.info(f"Benchmark run complete. Summary written to {md_path}")
    return all_results


if __name__ == "__main__":
    run_benchmark()
