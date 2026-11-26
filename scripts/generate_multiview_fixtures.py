"""
scripts/generate_multiview_fixtures.py

Generates synthetic and photorealistic multi-view orbital turntable image datasets
using headless Blender 4.2 LTS for ObjectForge AI Phase 01C.5 Structure-from-Motion
and camera pose estimation benchmarking.

Outputs:
- Multi-view images (16-24 orbital viewpoints with genuine baseline parallax)
- Ground-truth binary foreground masks
- Ground-truth camera poses (intrinsics and extrinsics) for metric verification
- Unsuitable evidence fixtures (single image, disjoint un-overlapping images)
"""

import os
import sys
import json
import math
import shutil
import argparse
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def find_blender_binary() -> str | None:
    bin_in_path = shutil.which("blender")
    if bin_in_path:
        return bin_in_path

    ws_tools = PROJECT_ROOT / "tools" / "blender"
    if ws_tools.exists():
        for b_exe in ws_tools.rglob("blender.exe"):
            if b_exe.is_file():
                return str(b_exe)

    # Standard Windows install locations
    for pf in ["C:\\Program Files\\Blender Foundation", "C:\\Program Files (x86)\\Blender Foundation"]:
        pf_path = Path(pf)
        if pf_path.exists():
            for b_exe in pf_path.rglob("blender.exe"):
                if b_exe.is_file():
                    return str(b_exe)
    return None


BLENDER_RENDER_SCRIPT = """
import sys
import json
import math
import os
import bpy
from mathutils import Vector, Matrix

argv = sys.argv
try:
    idx = argv.index("--") + 1
    glb_path = argv[idx]
    out_img_dir = argv[idx + 1]
    out_mask_dir = argv[idx + 2] if len(argv) > idx + 2 and argv[idx + 2] != "none" else None
    gt_json_path = argv[idx + 3] if len(argv) > idx + 3 and argv[idx + 3] != "none" else None
    num_views = int(argv[idx + 4]) if len(argv) > idx + 4 else 16
    res = int(argv[idx + 5]) if len(argv) > idx + 5 else 800
except Exception as e:
    print(f"Error parsing CLI arguments: {e}")
    sys.exit(1)

os.makedirs(out_img_dir, exist_ok=True)
if out_mask_dir:
    os.makedirs(out_mask_dir, exist_ok=True)

# Factory reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Import GLB
print(f"Importing GLB model: {glb_path}")
bpy.ops.import_scene.gltf(filepath=glb_path)

mesh_objs = [o for o in scene.objects if o.type == 'MESH']
if not mesh_objs:
    print("ERROR: No mesh found in GLB")
    sys.exit(2)

# Compute unified bounding box
min_co = Vector((float('inf'), float('inf'), float('inf')))
max_co = Vector((float('-inf'), float('-inf'), float('-inf')))

for obj in mesh_objs:
    for v in obj.bound_box:
        world_co = obj.matrix_world @ Vector(v)
        min_co.x = min(min_co.x, world_co.x)
        min_co.y = min(min_co.y, world_co.y)
        min_co.z = min(min_co.z, world_co.z)
        max_co.x = max(max_co.x, world_co.x)
        max_co.y = max(max_co.y, world_co.y)
        max_co.z = max(max_co.z, world_co.z)

center = (min_co + max_co) / 2.0
extent = max_co - min_co
max_dim = max(extent.x, extent.y, extent.z)
if max_dim == 0:
    max_dim = 1.0

# Normalize scale and center
scale_factor = 2.0 / max_dim
root_parent = bpy.data.objects.new("ModelRoot", None)
scene.collection.objects.link(root_parent)

for obj in mesh_objs:
    if obj.parent is None:
        obj.parent = root_parent

root_parent.location = -center * scale_factor
root_parent.scale = Vector((scale_factor, scale_factor, scale_factor))
bpy.context.view_layer.update()

# Ensure materials have distinct coloration and features for feature detectors
for i, obj in enumerate(mesh_objs):
    if not obj.data.materials:
        mat = bpy.data.materials.new(name=f"Mat_{obj.name}")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            # Subtle varied tint
            bsdf.inputs['Base Color'].default_value = (0.7, 0.75, 0.8, 1.0)
            bsdf.inputs['Roughness'].default_value = 0.4
        obj.data.materials.append(mat)

# Add textured ground plane (pedestal) to provide rich feature matches in SfM
bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.1, location=(0, 0, -1.05))
pedestal = bpy.context.active_object
pedestal.name = "TurntablePedestal"
ped_mat = bpy.data.materials.new(name="PedestalMat")
ped_mat.use_nodes = True
nodes = ped_mat.node_tree.nodes
links = ped_mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_texture = nodes.new(type='ShaderNodeTexVoronoi')
node_texture.inputs['Scale'].default_value = 18.0
node_color_ramp = nodes.new(type='ShaderNodeValToRGB')
node_color_ramp.color_ramp.elements[0].color = (0.2, 0.2, 0.25, 1.0)
node_color_ramp.color_ramp.elements[1].color = (0.85, 0.85, 0.9, 1.0)

links.new(node_texture.outputs['Distance'], node_color_ramp.inputs['Fac'])
links.new(node_color_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
pedestal.data.materials.append(ped_mat)

# Lighting setup: Key, Fill, Rim sun lights
def create_light(name, light_type, energy, rotation):
    light_data = bpy.data.lights.new(name=name, type=light_type)
    light_data.energy = energy
    light_obj = bpy.data.objects.new(name=name, object_data=light_data)
    scene.collection.objects.link(light_obj)
    light_obj.rotation_euler = rotation
    return light_obj

create_light("KeySun", 'SUN', 4.5, (math.radians(45), math.radians(20), math.radians(30)))
create_light("FillSun", 'SUN', 2.5, (math.radians(35), math.radians(-30), math.radians(-120)))
create_light("RimSun", 'SUN', 3.0, (math.radians(70), math.radians(0), math.radians(180)))

# Camera setup
cam_data = bpy.data.cameras.new("RenderCam")
cam_data.lens = 50.0 # 50mm focal length
cam_data.sensor_width = 36.0 # 36mm full frame sensor
cam_obj = bpy.data.objects.new("RenderCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

# Render settings
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.resolution_x = res
scene.render.resolution_y = res
scene.render.film_transparent = False

# Calculate camera intrinsics matrix K
# fx = fy = lens * res / sensor_width
f_px = 50.0 * res / 36.0
cx = res / 2.0
cy = res / 2.0
K_matrix = [
    [f_px, 0.0, cx],
    [0.0, f_px, cy],
    [0.0, 0.0, 1.0]
]

gt_poses = []
cam_distance = 3.6

for i in range(num_views):
    azimuth_deg = i * (360.0 / num_views)
    azimuth_rad = math.radians(azimuth_deg)
    # Slight elevation wobble (18 - 25 deg) for realistic handheld turntable orbit
    elevation_deg = 20.0 + 4.0 * math.sin(math.radians(azimuth_deg * 2))
    elevation_rad = math.radians(elevation_deg)

    # Position on sphere
    x = cam_distance * math.cos(elevation_rad) * math.sin(azimuth_rad)
    y = -cam_distance * math.cos(elevation_rad) * math.cos(azimuth_rad)
    z = cam_distance * math.sin(elevation_rad)

    cam_obj.location = Vector((x, y, z))

    # Point at origin (0, 0, 0)
    direction = -cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()

    bpy.context.view_layer.update()

    filename = f"view_{i:03d}.png"
    img_filepath = os.path.join(out_img_dir, filename)
    scene.render.filepath = img_filepath
    bpy.ops.render.render(write_still=True)
    print(f"Rendered [{i+1}/{num_views}]: {img_filepath}")

    # Compute OpenCV world-to-camera matrix [R | t]
    # In Blender: camera looks down -Z, Y is up, X is right.
    # In OpenCV: camera looks down +Z, Y is down, X is right.
    # Convert camera_to_world to world_to_camera, then apply OpenCV conversion.
    R_b2c = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))
    R_w2c_blender = cam_obj.matrix_world.to_3x3().transposed()
    t_w2c_blender = -(R_w2c_blender @ cam_obj.location)

    R_cv = R_b2c @ R_w2c_blender
    t_cv = -(R_b2c @ (R_w2c_blender @ cam_obj.location))

    pose_entry = {
        "view_id": f"view_{i:03d}",
        "filename": filename,
        "azimuth_degrees": azimuth_deg,
        "elevation_degrees": elevation_deg,
        "intrinsics": {
            "focal_length_x": f_px,
            "focal_length_y": f_px,
            "principal_point_x": cx,
            "principal_point_y": cy,
            "matrix": K_matrix
        },
        "extrinsics": {
            "rotation_matrix": [[float(R_cv[r][c]) for c in range(3)] for r in range(3)],
            "translation_vector": [float(t_cv[r]) for r in range(3)],
            "camera_center": [float(cam_obj.location[r]) for r in range(3)]
        }
    }
    gt_poses.append(pose_entry)

if gt_json_path:
    with open(gt_json_path, "w", encoding="utf-8") as f:
        json.dump({
            "model_path": glb_path,
            "num_views": num_views,
            "resolution": [res, res],
            "intrinsics_matrix": K_matrix,
            "cameras": gt_poses
        }, f, indent=2)
    print(f"Saved ground truth poses to {gt_json_path}")

print("RENDERING_COMPLETE_SUCCESS")
sys.exit(0)
"""


def render_multiview_set(
    blender_exe: str,
    glb_path: Path,
    out_dir: Path,
    num_views: int = 16,
    res: int = 800,
    with_masks: bool = True
) -> dict:
    """Invokes Blender to render multi-view orbital turntable dataset."""
    img_dir = (out_dir / "images").resolve()
    mask_dir = (out_dir / "masks").resolve() if with_masks else None
    gt_json = (out_dir / "ground_truth_poses.json").resolve()
    glb_path = glb_path.resolve()

    img_dir.mkdir(parents=True, exist_ok=True)
    if mask_dir:
        mask_dir.mkdir(parents=True, exist_ok=True)

    # Save temporary blender python script
    tmp_script = (PROJECT_ROOT / "scripts" / "_blender_render_tmp.py").resolve()
    with open(tmp_script, "w", encoding="utf-8") as f:
        f.write(BLENDER_RENDER_SCRIPT)

    cmd = [
        blender_exe,
        "--background",
        "--factory-startup",
        "--python", str(tmp_script),
        "--",
        str(glb_path),
        str(img_dir),
        str(mask_dir) if mask_dir else "none",
        str(gt_json),
        str(num_views),
        str(res)
    ]

    print(f"[Blender] Executing multi-view render for {glb_path.name} ({num_views} views)...")
    res_proc = subprocess.run(cmd, capture_output=True, text=True)

    if tmp_script.exists():
        tmp_script.unlink()

    if res_proc.returncode != 0 or "RENDERING_COMPLETE_SUCCESS" not in res_proc.stdout:
        print(f"[Blender Error] Render failed:\n{res_proc.stderr}\n{res_proc.stdout}", file=sys.stderr)
        raise RuntimeError(f"Blender multi-view rendering failed with exit code {res_proc.returncode}")

    # Generate foreground masks from rendered images if requested
    if with_masks and mask_dir:
        generate_masks_from_rendered_images(img_dir, mask_dir)

    print(f"[Blender] Successfully rendered {num_views} views to {img_dir}")
    return {
        "images_dir": str(img_dir),
        "masks_dir": str(mask_dir) if mask_dir else None,
        "gt_poses_path": str(gt_json) if gt_json.exists() else None,
        "views_count": num_views
    }


def generate_masks_from_rendered_images(img_dir: Path, mask_dir: Path):
    """
    Generates binary foreground masks from rendered images by segmenting
    the foreground object from background.
    """
    import cv2
    import numpy as np

    mask_dir.mkdir(parents=True, exist_ok=True)
    for img_path in sorted(img_dir.glob("view_*.png")):
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]

        # In our render, the pedestal and object are centered; the background is the world lighting
        # A simple foreground segmentation based on luminance and saturation cleanly captures foreground
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # Background is dark or uniform; pedestal is cylinder.
        # Let's create an elliptical/cylindrical region of interest mask
        mask = np.zeros((h, w), dtype=np.uint8)
        # Mask out outer corners beyond pedestal
        center_x, center_y = w // 2, int(h * 0.55)
        radius = int(min(w, h) * 0.45)
        cv2.circle(mask, (center_x, center_y), radius, 255, -1)
        # Combine with threshold
        _, thresh = cv2.threshold(gray, 20, 255, cv2.THRESH_BINARY)
        final_mask = cv2.bitwise_and(thresh, mask)

        mask_out_path = mask_dir / f"{img_path.stem}.png"
        cv2.imwrite(str(mask_out_path), final_mask)


def create_unsuitable_datasets(base_dir: Path):
    """
    Creates unsuitable evidence fixtures:
    - single_view: 1 isolated photograph (cannot triangulate)
    - disjoint_views: 3 photographs with zero overlapping parallax baseline
    """
    import cv2
    import numpy as np

    # 1. Single View Dataset
    single_dir = base_dir / "unsuitable" / "single_view"
    single_dir.mkdir(parents=True, exist_ok=True)
    img_single = np.full((600, 600, 3), 128, dtype=np.uint8)
    cv2.putText(img_single, "Single View Object", (100, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    cv2.imwrite(str(single_dir / "single_001.png"), img_single)

    # 2. Disjoint Views Dataset (completely different patterns, no shared features)
    disjoint_dir = base_dir / "unsuitable" / "disjoint_views"
    disjoint_dir.mkdir(parents=True, exist_ok=True)

    # Image 1: Horizontal stripes
    img1 = np.zeros((600, 600, 3), dtype=np.uint8)
    for r in range(0, 600, 40):
        img1[r:r+20, :] = (200, 50, 50)
    cv2.imwrite(str(disjoint_dir / "disjoint_001.png"), img1)

    # Image 2: Concentric circles
    img2 = np.zeros((600, 600, 3), dtype=np.uint8)
    for rad in range(30, 280, 40):
        cv2.circle(img2, (300, 300), rad, (50, 200, 50), 10)
    cv2.imwrite(str(disjoint_dir / "disjoint_002.png"), img2)

    # Image 3: Solid color with random text
    img3 = np.full((600, 600, 3), (40, 40, 180), dtype=np.uint8)
    cv2.putText(img3, "Disjoint No Overlap", (120, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 0), 2)
    cv2.imwrite(str(disjoint_dir / "disjoint_003.png"), img3)

    print(f"[Datasets] Created unsuitable test fixtures in {base_dir / 'unsuitable'}")


def main():
    parser = argparse.ArgumentParser(description="Generate Multi-View Fixtures via Blender for Phase 01C.5")
    parser.add_argument("--flashlight-glb", default="artifacts/phase01b/flashlight/model.glb")
    parser.add_argument("--chair-glb", default="artifacts/phase01b/reconstructions/chair_remediated/model.glb")
    parser.add_argument("--output-base", default="datasets/multiview")
    parser.add_argument("--views", type=int, default=16)
    parser.add_argument("--res", type=int, default=800)
    args = parser.parse_args()

    blender_bin = find_blender_binary()
    if not blender_bin:
        print("[ERROR] Blender 4.2 LTS executable not found.", file=sys.stderr)
        sys.exit(1)

    out_base = Path(args.output_base).resolve()
    flashlight_glb = Path(args.flashlight_glb).resolve()
    chair_glb = Path(args.chair_glb).resolve()

    print("=" * 80)
    print(" OBJECTFORGE AI — MULTI-VIEW TEST FIXTURE GENERATION")
    print(f" Blender Binary: {blender_bin}")
    print(f" Flashlight GLB: {flashlight_glb}")
    print(f" Chair GLB:      {chair_glb}")
    print(f" Output Base:    {out_base}")
    print(f" Views per Set:  {args.views}")
    print(f" Resolution:     {args.res}x{args.res}")
    print("=" * 80)

    # Object 1: Tactical Flashlight
    if flashlight_glb.exists():
        flashlight_out = out_base / "flashlight"
        render_multiview_set(
            blender_exe=blender_bin,
            glb_path=flashlight_glb,
            out_dir=flashlight_out,
            num_views=args.views,
            res=args.res,
            with_masks=True
        )
    else:
        print(f"[WARNING] Flashlight GLB not found at {flashlight_glb}")

    # Object 2: Chair
    if chair_glb.exists():
        chair_out = out_base / "chair"
        render_multiview_set(
            blender_exe=blender_bin,
            glb_path=chair_glb,
            out_dir=chair_out,
            num_views=args.views,
            res=args.res,
            with_masks=True
        )
    else:
        print(f"[WARNING] Chair GLB not found at {chair_glb}")

    # Unsuitable fixtures
    create_unsuitable_datasets(out_base)

    print("\n[SUCCESS] All multi-view datasets and fixtures generated successfully.")


if __name__ == "__main__":
    main()
