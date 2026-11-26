"""
scripts/reconstruct_textured.py

Production Command-Line Interface for ObjectForge AI Phase 01C.7:
UV Mapping, Texture Reconstruction, and Material Baking.

Usage:
    python scripts/reconstruct_textured.py --input <images_dir> --output <output_dir> [--mesh <mesh_path>] [--masks <mask_dir>]
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.texture.textured_reconstructor import TexturedReconstructor


def main():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI — UV Mapping, Texture Reconstruction & Material Generation (Phase 01C.7)"
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        type=str,
        help="Path to directory containing multi-view object photographs."
    )
    parser.add_argument(
        "--output", "-o",
        default="artifacts/textured/output",
        type=str,
        help="Directory to export textured 3D assets (GLB, OBJ/MTL, BLEND) and manifests."
    )
    parser.add_argument(
        "--mesh", "-m",
        default=None,
        type=str,
        help="Optional path to existing surface mesh (.glb, .ply, .obj). If omitted, reconstructed automatically."
    )
    parser.add_argument(
        "--masks",
        default=None,
        type=str,
        help="Optional path to directory containing corresponding binary foreground masks."
    )
    parser.add_argument(
        "--engine", "-e",
        default="auto",
        choices=["auto", "pycolmap", "opencv_sfm"],
        help="SfM engine implementation to execute (default: auto)."
    )
    parser.add_argument(
        "--unwrap", "-u",
        default="auto",
        choices=["auto", "blender_smart_project", "conformal_box"],
        help="UV unwrapping algorithm (default: auto)."
    )
    parser.add_argument(
        "--texture-res", "-r",
        default=1024,
        type=int,
        help="Texture atlas square resolution in pixels (default: 1024)."
    )
    parser.add_argument(
        "--device", "-d",
        default="cpu",
        choices=["cpu", "cuda"],
        help="Compute device (default: cpu)."
    )
    parser.add_argument(
        "--no-blender",
        action="store_true",
        help="Skip headless Blender verification, .blend generation, and preview rendering."
    )

    args = parser.parse_args()

    input_dir = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()
    mesh_path = Path(args.mesh).resolve() if args.mesh else None
    mask_dir = Path(args.masks).resolve() if args.masks else None

    if not input_dir.exists():
        print(f"[ERROR] Input directory not found: {input_dir}", file=sys.stderr)
        sys.exit(1)

    print("=" * 85)
    print(" OBJECTFORGE AI — UV MAPPING & TEXTURE RECONSTRUCTION (Phase 01C.7)")
    print(f" Input Directory:   {input_dir}")
    print(f" Output Directory:  {output_dir}")
    print(f" Surface Mesh:      {mesh_path if mesh_path else 'Automatic Dense Reconstruction'}")
    print(f" Masks Directory:   {mask_dir if mask_dir else 'None (Full Scene)'}")
    print(f" SfM Engine:        {args.engine}")
    print(f" Unwrap Method:     {args.unwrap}")
    print(f" Texture Size:      {args.texture_res}x{args.texture_res}")
    print(f" Compute Device:    {args.device}")
    print("=" * 85)

    reconstructor = TexturedReconstructor(
        sfm_engine=args.engine,
        device=args.device,
        texture_resolution=(args.texture_res, args.texture_res),
        unwrap_method=args.unwrap,
    )

    result = reconstructor.reconstruct_textured_from_directory(
        image_dir=input_dir,
        output_dir=output_dir,
        mesh_path=mesh_path,
        mask_dir=mask_dir,
        verify_with_blender=not args.no_blender,
    )

    print("\n" + "=" * 85)
    print(" RECONSTRUCTION RESULTS & METRICS SUMMARY")
    print("=" * 85)
    print(f"  - Status:                   {result.status.value.upper()}")
    print(f"  - Registered / Input Views: {result.registered_views_count} / {result.total_input_views}")
    print(f"  - Engine Used:              {result.engine_used}")

    if result.texture_atlas:
        print(f"\n[TEXTURE ATLAS METRICS]")
        print(f"  - Resolution:               {result.texture_atlas.resolution[0]}x{result.texture_atlas.resolution[1]}")
        print(f"  - Format:                   {result.texture_atlas.texture_format} ({result.texture_atlas.channels} channels)")
        print(f"  - UV Unwrapper Used:        {result.texture_atlas.uv_unwrapper_used}")
        print(f"  - Atlas Surface Coverage:   {result.texture_atlas.coverage_ratio * 100.0:.2f}%")

    if result.provenance:
        print(f"\n[SURFACE PROVENANCE ATTRIBUTION]")
        print(f"  - Observed Photo Evidence:  {result.provenance.percentage_evidence_observed:.2f}%")
        print(f"  - Interpolated / Blended:   {result.provenance.percentage_surface_interpolated:.2f}%")
        print(f"  - Estimated / Neutral Fill: {result.provenance.percentage_ai_estimated:.2f}%")

    if result.geometry_metrics:
        print(f"\n[GEOMETRY METRICS]")
        print(f"  - Vertices:                 {result.geometry_metrics.vertex_count:,}")
        print(f"  - Faces:                    {result.geometry_metrics.face_count:,}")
        print(f"  - Watertight:               {result.geometry_metrics.is_watertight}")
        print(f"  - Surface Area:             {result.geometry_metrics.surface_area:.4f}" if result.geometry_metrics.surface_area else "  - Surface Area: N/A")

    print(f"\n[PERFORMANCE & RESOURCES]")
    print(f"  - Total Execution Time:     {result.execution_duration_seconds:.2f} s")
    print(f"  - Peak RAM Usage:           {result.memory_peak_mb:.1f} MB")
    print(f"  - Device:                   {result.device_used}")

    if result.error_messages:
        print(f"\n[!] DIAGNOSTIC ISSUES & BLOCKERS:")
        for err in result.error_messages:
            print(f"    * {err}")

    print(f"\n[EXPORTED 3D ASSETS]")
    if result.mesh_glb_path:
        print(f"  - Textured glTF (GLB):      {result.mesh_glb_path}")
    if result.mesh_obj_path:
        print(f"  - Textured Mesh (OBJ):      {result.mesh_obj_path}")
    if result.mesh_mtl_path:
        print(f"  - Material Library (MTL):   {result.mesh_mtl_path}")
    if result.blend_path:
        print(f"  - Native Blender Scene:     {result.blend_path}")
    if result.texture_atlas and result.texture_atlas.albedo_path:
        print(f"  - Diffuse Albedo Map:       {result.texture_atlas.albedo_path}")
    if result.texture_atlas and result.texture_atlas.normal_path:
        print(f"  - Normal Bump Map:          {result.texture_atlas.normal_path}")
    if result.texture_atlas and result.texture_atlas.roughness_path:
        print(f"  - Roughness Map:            {result.texture_atlas.roughness_path}")
    summary_path = output_dir / "textured_reconstruction_summary.json"
    if summary_path.exists():
        print(f"  - Summary Manifest:         {summary_path}")
    preview_p = output_dir / "textured_mesh" / "preview_render.png"
    if preview_p.exists():
        print(f"  - Blender Preview Render:   {preview_p}")

    print("=" * 85 + "\n")

    if result.status != ProcessingStatus.COMPLETED:
        print("[WARNING] Textured 3D reconstruction did not complete successfully.", file=sys.stderr)
        sys.exit(1)
    else:
        print("[SUCCESS] Textured 3D reconstruction completed.")
        sys.exit(0)


if __name__ == "__main__":
    main()
