"""
scripts/optimize_asset.py

Production Command Line Interface for ObjectForge AI Phase 01F:
Advanced Geometry Processing, Watertight Manifold Repair, Multi-LOD Generation,
and PBR Material Estimation.

Usage examples:
  python scripts/optimize_asset.py --input artifacts/phase01c6/benchmarks/TC01_real_dice/mesh/mesh.glb --output artifacts/phase01f/dice_optimized --lods --bake-pbr
  python scripts/optimize_asset.py --input artifacts/phase01c6/benchmarks/TC02_flashlight_masked/mesh/mesh.glb --output artifacts/phase01f/flashlight_optimized --metallic --lods
"""

import sys
import argparse
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts.enums import ProcessingStatus
from engines.geometry.asset_optimizer import AssetOptimizer


def parse_args():
    parser = argparse.ArgumentParser(
        description="ObjectForge AI Asset Optimizer — Topology Repair, Multi-LOD, and PBR Baking (Phase 01F)."
    )
    parser.add_argument(
        "--input",
        "-i",
        type=str,
        required=True,
        help="Path to source 3D mesh (.glb, .gltf, .obj, .ply).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        required=True,
        help="Destination directory for optimized assets, LODs, and PBR textures.",
    )
    parser.add_argument(
        "--lods",
        action="store_true",
        default=True,
        help="Generate discrete multi-LOD hierarchy (LOD0 through LOD4) with QEM decimation (default: True).",
    )
    parser.add_argument(
        "--no-lods",
        dest="lods",
        action="store_false",
        help="Skip generating multi-LOD hierarchy.",
    )
    parser.add_argument(
        "--no-repair",
        action="store_true",
        help="Disable automatic manifold repair and controlled hole filling.",
    )
    parser.add_argument(
        "--max-hole-size",
        type=int,
        default=35,
        help="Maximum boundary vertices in an open hole to close (default: 35).",
    )
    parser.add_argument(
        "--bake-pbr",
        action="store_true",
        default=True,
        help="Bake complete PBR material set (Albedo, Normal, Roughness, Metallic, AO) (default: True).",
    )
    parser.add_argument(
        "--no-pbr",
        dest="bake_pbr",
        action="store_false",
        help="Skip baking PBR texture maps.",
    )
    parser.add_argument(
        "--metallic",
        action="store_true",
        help="Semantic hint specifying that the object has metallic conductivity.",
    )
    parser.add_argument(
        "--no-blender",
        action="store_true",
        help="Skip headless Blender 4.2 LTS .blend creation and viewport rendering.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    input_path = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()

    if not input_path.exists():
        print(f"[Error] Input file not found: {input_path}")
        sys.exit(1)

    print("\n" + "=" * 90)
    print(" OBJECTFORGE AI — ASSET GEOMETRY & PBR MATERIAL OPTIMIZER (PHASE 01F)")
    print("=" * 90)
    print(f" Input Mesh:    {input_path}")
    print(f" Output Dir:    {output_dir}")
    print(f" Multi-LODs:    {args.lods}")
    print(f" Repair Holes:  {not args.no_repair} (Max hole vertices: {args.max_hole_size})")
    print(f" Bake PBR:      {args.bake_pbr} (Metallic hint: {args.metallic})")
    print(f" Blender Audit: {not args.no_blender}")
    print("=" * 90 + "\n")

    optimizer = AssetOptimizer(
        repair_holes=not args.no_repair,
        max_hole_vertices=args.max_hole_size,
        bake_pbr=args.bake_pbr,
        verify_with_blender=not args.no_blender,
    )

    result = optimizer.optimize_asset(
        input_mesh_path=input_path,
        output_dir=output_dir,
        generate_lods=args.lods,
        is_metallic_hint=args.metallic,
    )

    print("\n" + "-" * 90)
    print(f" Execution Status:   {result.status.value}")
    print(f" Duration:           {result.execution_duration_seconds:.2f} s | Memory: {result.memory_peak_mb:.1f} MB")
    
    init = result.initial_topology
    rep = result.repaired_topology
    print(f" Topology (Pre):     Watertight: {init.is_watertight} | Holes: {init.hole_count} | Non-Manifold Edges: {init.non_manifold_edge_count}")
    print(f" Topology (Post):    Watertight: {rep.is_watertight} | Holes: {rep.hole_count} | Non-Manifold Edges: {rep.non_manifold_edge_count}")

    if result.excessive_ai_completion_flagged:
        print(" [WARNING] Asset contains excessive AI geometry completion (> 70%).")

    if result.lods:
        print("\n Generated Multi-LOD Hierarchy:")
        for lod in result.lods:
            print(f"   - LOD {lod.lod_level} (Ratio {lod.target_ratio*100:.0f}%): {lod.face_count:,} faces, {lod.vertex_count:,} vertices (Chamfer err: {lod.geometric_error_chamfer:.6f})")

    if result.pbr_materials:
        pbr = result.pbr_materials
        print("\n Baked PBR Material Set:")
        print(f"   - Albedo:     {Path(pbr.albedo_path).name if pbr.albedo_path else 'None'}")
        print(f"   - Normal:     {Path(pbr.normal_path).name if pbr.normal_path else 'None'}")
        print(f"   - Roughness:  {Path(pbr.roughness_path).name if pbr.roughness_path else 'None'}")
        print(f"   - Metallic:   {Path(pbr.metallic_path).name if pbr.metallic_path else 'None'}")
        print(f"   - AO:         {Path(pbr.ambient_occlusion_path).name if pbr.ambient_occlusion_path else 'None'}")
        print(f"   - Provenance: {Path(pbr.provenance_map_path).name if pbr.provenance_map_path else 'None'}")

    if result.blend_path:
        print(f"\n Blender Scene:     {result.blend_path}")
    if result.preview_render_path:
        print(f" Preview Render:    {result.preview_render_path}")

    print("-" * 90 + "\n")

    if result.status == ProcessingStatus.COMPLETED:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
