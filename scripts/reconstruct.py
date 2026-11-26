"""
scripts/reconstruct.py

Production Command-Line Interface for ObjectForge AI 3D Reconstruction.
Orchestrates input validation, foreground segmentation, neural inference via engine adapters,
geometry export (GLB/OBJ), performance telemetry, and automated mesh validation.
"""

import sys
import json
import logging
import argparse
from pathlib import Path

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from engines.base import (
    ReconstructionConfig,
    InferenceProfile,
    ComputeDevice,
    OutputFormat,
)
from engines.factory import EngineRegistry
import engines.triposr_adapter  # Ensure triposr is registered
from scripts.validate_mesh import validate_mesh


def setup_cli_logging():
    logging.basicConfig(
        format="[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
        level=logging.INFO,
    )


def progress_tracker(progress: float, message: str):
    percent = int(progress * 100)
    bar_len = 25
    filled = int(bar_len * progress)
    bar = "=" * filled + "-" * (bar_len - filled)
    print(f"\r[{bar}] {percent:3d}% - {message}", end="", flush=True)
    if progress >= 1.0:
        print()


def main():
    setup_cli_logging()
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — Multimodal 3D Object Reconstruction CLI",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        type=str,
        help="Path to input 2D image (JPEG, PNG, WebP)",
    )
    parser.add_argument(
        "--output", "-o",
        required=True,
        type=str,
        help="Output directory to store reconstruction artifacts",
    )
    parser.add_argument(
        "--profile", "-p",
        default="FAST_LOW_VRAM",
        choices=["FAST_LOW_VRAM", "BALANCED", "HIGH_QUALITY", "CPU_FALLBACK"],
        help="Execution and memory profile",
    )
    parser.add_argument(
        "--engine", "-e",
        default="triposr",
        help="Reconstruction engine identifier",
    )
    parser.add_argument(
        "--device", "-d",
        default="auto",
        choices=["auto", "cuda", "cpu"],
        help="Compute device target",
    )
    parser.add_argument(
        "--resolution", "-r",
        default=None,
        type=int,
        help="Override Marching Cubes grid resolution (e.g. 64, 128, 256)",
    )
    parser.add_argument(
        "--chunk-size", "-c",
        default=None,
        type=int,
        help="Override NeRF spatial evaluation chunk size",
    )
    parser.add_argument(
        "--no-remove-bg",
        action="store_true",
        help="Disable automatic foreground segmentation / background removal",
    )
    parser.add_argument(
        "--foreground-ratio",
        default=0.85,
        type=float,
        help="Ratio of foreground bounds within processed input square",
    )
    parser.add_argument(
        "--optimize-budget",
        default="STANDARD",
        choices=["RAW", "PREVIEW", "STANDARD", "DETAILED", "HIGH_QUALITY"],
        help="Target polygon and mesh cleaning budget profile",
    )
    parser.add_argument(
        "--threshold",
        default=25.0,
        type=float,
        help="Isosurface extraction threshold (default: 25.0)",
    )
    parser.add_argument(
        "--render-views",
        action="store_true",
        help="Generate 6 canonical perspective renders and side-by-side quality sheet",
    )
    parser.add_argument(
        "--validate-blender",
        action="store_true",
        help="Execute headless Blender validation and save native .blend file if available",
    )

    args = parser.parse_args()

    input_path = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()

    if not input_path.exists():
        logging.error(f"Input file not found: {input_path}")
        sys.exit(2)

    valid_exts = [".jpg", ".jpeg", ".png", ".webp", ".bmp"]
    if input_path.suffix.lower() not in valid_exts:
        logging.error(f"Unsupported input image format '{input_path.suffix}'. Supported: {valid_exts}")
        sys.exit(3)

    # Instantiate selected engine
    engine = EngineRegistry.get_engine(args.engine)
    if engine is None:
        logging.error(f"Engine '{args.engine}' is not registered. Available: {EngineRegistry.list_engines()}")
        sys.exit(4)

    avail, reason = engine.is_available()
    if not avail:
        logging.error(f"Engine '{args.engine}' is not available: {reason}")
        sys.exit(5)

    # Configure profile
    profile_enum = InferenceProfile(args.profile)
    device_enum = ComputeDevice(args.device)

    config = ReconstructionConfig(
        profile=profile_enum,
        device=device_enum,
        remove_background=not args.no_remove_bg,
        foreground_ratio=args.foreground_ratio,
        output_formats=[OutputFormat.GLB, OutputFormat.OBJ],
    )
    config.extra_params["optimize_budget"] = args.optimize_budget
    config.extra_params["threshold"] = args.threshold

    if args.resolution is not None:
        config.mc_resolution = args.resolution
    if args.chunk_size is not None:
        config.chunk_size = args.chunk_size

    valid, errs = engine.validate_config(config)
    if not valid:
        logging.error(f"Invalid configuration for {engine.engine_id}: {errs}")
        sys.exit(6)

    print("\n=======================================================")
    print("ObjectForge AI — 3D Reconstruction Pipeline")
    print(f"Engine:    {engine.engine_id} ({engine.capabilities.name})")
    print(f"Input:     {input_path.name}")
    print(f"Output:    {output_dir}")
    print(f"Profile:   {config.profile.value}")
    print(f"Device:    {config.device.value}")
    print("=======================================================\n")

    # Execute Reconstruction
    result = engine.reconstruct(
        input_path=input_path,
        output_dir=output_dir,
        config=config,
        progress_callback=progress_tracker,
    )

    if not result.success:
        logging.error(f"Reconstruction failed: {result.error_message}")
        sys.exit(1)

    # Perform automated mesh validation
    if result.primary_mesh_path and result.primary_mesh_path.exists():
        logging.info("Validating generated 3D geometry...")
        validation_file = output_dir / "validation.json"
        val_report = validate_mesh(result.primary_mesh_path)
        with open(validation_file, "w", encoding="utf-8") as f:
            json.dump(val_report, f, indent=2)

    # Render views if requested
    if args.render_views and result.primary_mesh_path and result.primary_mesh_path.exists():
        logging.info("Generating multi-angle perspective renders...")
        from scripts.render_views import render_all_viewpoints, create_comparison_sheet
        render_dir = output_dir / "renders"
        render_all_viewpoints(result.primary_mesh_path, render_dir, prefix="model")
        
        proc_input = output_dir / "processed_input.png"
        create_comparison_sheet(
            original_img_path=input_path,
            preprocessed_img_path=proc_input if proc_input.exists() else None,
            mesh_path=result.primary_mesh_path,
            output_path=render_dir / "comparison_sheet.png",
            title=f"ObjectForge AI — {input_path.name} Reconstruction"
        )
        logging.info(f"Rendered views saved to: {render_dir}")

    # Blender validation if requested
    if args.validate_blender and result.primary_mesh_path and result.primary_mesh_path.exists():
        logging.info("Running Blender validation...")
        from scripts.blender_validate import run_blender_validation
        blender_out = output_dir / "blender"
        b_report = run_blender_validation(result.primary_mesh_path, blender_out)
        logging.info(f"Blender validation status: {b_report.get('status')}")

        print("\n=======================================================")
        print("Reconstruction & Mesh Validation Summary")
        print("=======================================================")
        print(f"Primary Asset:     {result.primary_mesh_path.name} ({val_report['file_size_bytes']} bytes)")
        print(f"Secondary Asset:   {result.secondary_mesh_path.name if result.secondary_mesh_path else 'N/A'}")
        print(f"Vertex Count:      {val_report['vertex_count']:,}")
        print(f"Face Count:        {val_report['face_count']:,}")
        print(f"Appearance:        {val_report['appearance_type']}")
        print(f"Bounding Box:      {val_report['bounding_box_extents']}")
        print(f"Watertight:        {val_report['is_watertight']}")
        print(f"Validation Status: {'PASSED' if val_report['validation_passed'] else 'FAILED'}")
        print(f"Total Time:        {result.metrics.total_time_s:.2f}s")
        print(f"Artifacts Saved:   {output_dir}")
        print("=======================================================\n")

        if not val_report["validation_passed"]:
            logging.warning("Mesh failed quality validation checks.")
            sys.exit(7)

    sys.exit(0)


if __name__ == "__main__":
    main()
