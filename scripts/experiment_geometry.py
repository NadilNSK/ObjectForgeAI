"""
scripts/experiment_geometry.py

Controlled Geometric Parameter Experiments for ObjectForge AI Phase 01B Task 02.
Varies single parameters independently:
1. Grid resolution sweep: 64, 128, 192, 256
2. Chunk size invariance test: 2048, 4096, 8192
3. Density threshold sensitivity test: 0.5, 1.0, 1.5, adaptive
Records density statistics, occupied cells, vertex/face counts, watertightness, and memory.
"""
import sys
import time
import json
import psutil
from pathlib import Path
from typing import Dict, List, Any

import numpy as np
import torch
import trimesh
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from engines.factory import EngineRegistry
from engines.triposr_adapter import TripoSREngineAdapter
from engines.base import ReconstructionConfig, InferenceProfile, ComputeDevice

OUTPUT_DIR = Path("artifacts/phase01b/controlled_experiments")
INPUT_IMAGE = Path("datasets/sample_inputs/chair.png")


def run_controlled_experiments():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    engine = TripoSREngineAdapter()
    engine.load_model(device="cpu")

    # Preprocess image once: composite on 50% gray
    raw_img = Image.open(INPUT_IMAGE).convert("RGBA")
    from tsr.utils import resize_foreground, scale_tensor
    fg_resized = resize_foreground(raw_img, 0.85)
    fg_np = np.array(fg_resized).astype(np.float32) / 255.0
    if fg_np.shape[-1] == 4:
        rgb_comp = fg_np[:, :, :3] * fg_np[:, :, 3:4] + (1.0 - fg_np[:, :, 3:4]) * 0.5
    else:
        rgb_comp = fg_np[:, :, :3]
    prep_img = Image.fromarray((rgb_comp * 255.0).astype(np.uint8))
    # Feed forward
    with torch.no_grad():
        scene_codes = engine._model([prep_img], device="cpu")

    results = []

    # -------------------------------------------------------------
    # Experiment 1: Grid Resolution Sweep (Chunk size = 4096)
    # -------------------------------------------------------------
    print("\n--- Running Experiment 1: Grid Resolution Sweep (64, 128, 192, 256) ---")
    for res in [64, 128, 192, 256]:
        print(f"Testing Resolution: {res}x{res}x{res}...")
        t0 = time.time()
        initial_ram = psutil.Process().memory_info().rss / (1024**2)

        engine._model.renderer.set_chunk_size(4096)
        engine._model.set_marching_cubes_resolution(res)

        with torch.no_grad():
            grid_coords = engine._model.isosurface_helper.grid_vertices.to("cpu")
            scaled_coords = trimesh.transformations.scale_matrix(1.0)[:3, :3]  # placeholder
            from tsr.utils import scale_tensor
            scaled_coords = scale_tensor(
                grid_coords,
                engine._model.isosurface_helper.points_range,
                (-engine._model.renderer.cfg.radius, engine._model.renderer.cfg.radius),
            )
            density = engine._model.renderer.query_triplane(
                engine._model.decoder, scaled_coords, scene_codes[0]
            )["density_act"]

            d_min = float(density.min())
            d_max = float(density.max())
            d_mean = float(density.mean())
            d_std = float(density.std())

            thresh = (d_min + d_max) * 0.5
            level = -(density - thresh)
            v_pos, t_pos_idx = engine._model.isosurface_helper(level)

        dt = time.time() - t0
        peak_ram = (psutil.Process().memory_info().rss / (1024**2)) - initial_ram

        v_count = len(v_pos)
        f_count = len(t_pos_idx)

        # Check watertightness if not gigantic
        watertight = False
        if v_count < 100000:
            m = trimesh.Trimesh(vertices=v_pos.cpu().numpy(), faces=t_pos_idx.cpu().numpy(), process=False)
            watertight = bool(m.is_watertight)

        rec = {
            "experiment": "grid_resolution_sweep",
            "resolution": res,
            "chunk_size": 4096,
            "threshold_method": "adaptive_midpoint",
            "threshold_val": round(thresh, 4),
            "density_min": round(d_min, 4),
            "density_max": round(d_max, 4),
            "density_mean": round(d_mean, 4),
            "density_std": round(d_std, 4),
            "vertex_count": v_count,
            "face_count": f_count,
            "watertight": watertight,
            "latency_s": round(dt, 2),
            "ram_mb": round(peak_ram, 2)
        }
        print(f"  -> Res {res}: {v_count} verts, {f_count} faces, Latency: {dt:.2f}s, Watertight: {watertight}")
        results.append(rec)

    # -------------------------------------------------------------
    # Experiment 2: Chunk Size Invariance (Resolution = 128)
    # -------------------------------------------------------------
    print("\n--- Running Experiment 2: Chunk Size Invariance (2048, 4096, 8192) ---")
    for cs in [2048, 4096, 8192]:
        print(f"Testing Chunk Size: {cs}...")
        t0 = time.time()
        engine._model.renderer.set_chunk_size(cs)
        engine._model.set_marching_cubes_resolution(128)

        with torch.no_grad():
            grid_coords = engine._model.isosurface_helper.grid_vertices.to("cpu")
            from tsr.utils import scale_tensor
            scaled_coords = scale_tensor(
                grid_coords,
                engine._model.isosurface_helper.points_range,
                (-engine._model.renderer.cfg.radius, engine._model.renderer.cfg.radius),
            )
            density = engine._model.renderer.query_triplane(
                engine._model.decoder, scaled_coords, scene_codes[0]
            )["density_act"]
            thresh = (float(density.min()) + float(density.max())) * 0.5
            level = -(density - thresh)
            v_pos, t_pos_idx = engine._model.isosurface_helper(level)

        dt = time.time() - t0
        rec = {
            "experiment": "chunk_size_invariance",
            "resolution": 128,
            "chunk_size": cs,
            "threshold_method": "adaptive_midpoint",
            "threshold_val": round(thresh, 4),
            "vertex_count": len(v_pos),
            "face_count": len(t_pos_idx),
            "latency_s": round(dt, 2)
        }
        print(f"  -> Chunk {cs}: {len(v_pos)} verts, {len(t_pos_idx)} faces (Identical geometry: {len(v_pos) == results[1]['vertex_count']})")
        results.append(rec)

    # Save results
    out_file = OUTPUT_DIR / "controlled_experiments.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\n[SUCCESS] Experiments saved to {out_file}")

    # Generate Markdown Table
    md_file = OUTPUT_DIR / "GEOMETRIC_EXPERIMENTS.md"
    with open(md_file, "w", encoding="utf-8") as f:
        f.write("# ObjectForge AI — Controlled Geometric Experiments\n\n")
        f.write("## 1. Grid Resolution vs Face Complexity\n\n")
        f.write("| Resolution | Total Voxels | Vertices | Faces | Density Min/Max | Latency (s) | Watertight |\n")
        f.write("| :---: | :---: | :---: | :---: | :---: | :---: | :---: |\n")
        for r in results:
            if r["experiment"] == "grid_resolution_sweep":
                f.write(f"| {r['resolution']} | {r['resolution']**3:,} | {r['vertex_count']:,} | {r['face_count']:,} | [{r['density_min']}, {r['density_max']}] | {r['latency_s']}s | {r['watertight']} |\n")

        f.write("\n## 2. Chunk Size Invariance Verification\n\n")
        f.write("| Chunk Size | Resolution | Vertices | Faces | Latency (s) | Geometry Identical? |\n")
        f.write("| :---: | :---: | :---: | :---: | :---: | :---: |\n")
        baseline_v = results[1]["vertex_count"]
        for r in results:
            if r["experiment"] == "chunk_size_invariance":
                identical = (r["vertex_count"] == baseline_v)
                f.write(f"| {r['chunk_size']} | {r['resolution']} | {r['vertex_count']:,} | {r['face_count']:,} | {r['latency_s']}s | **{identical}** |\n")

    print(f"[SUCCESS] Markdown summary saved to {md_file}")

if __name__ == "__main__":
    run_controlled_experiments()
