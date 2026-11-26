"""
engines/texture/material_generator.py

PBR Material Generation, Texture Map Baking, and Multi-Format Asset Packaging Engine.
Bakes:
1. Albedo / Diffuse map (albedo.png)
2. Tangent-Space Normal map (normal.png) derived from photometric luminance gradients
3. Roughness map (roughness.png) with specular highlight differentiation

Exports:
1. Textured Binary glTF (.glb) with embedded PBR materials
2. Textured Wavefront OBJ (.obj + .mtl)
3. Native Blender 4.2 LTS Scene (.blend) with Principled BSDF node network
4. Perspective Viewport Preview Render (preview_render.png)
"""

import os
import subprocess
from pathlib import Path
from typing import Tuple, Dict, Optional, Any

import cv2
import numpy as np
from PIL import Image
import trimesh

from engines.dense.meshing import find_blender_binary


class MaterialGenerator:
    """Bakes PBR material texture maps and packages textured assets across standard formats."""

    def __init__(self, normal_strength: float = 1.5, base_roughness: float = 0.45):
        self.normal_strength = float(normal_strength)
        self.base_roughness = float(base_roughness)
        b = find_blender_binary()
        self.blender_exe = Path(b) if b else None

    def bake_pbr_maps(
        self,
        albedo_rgb: np.ndarray,
        output_dir: Path,
        stem: str = "texture",
    ) -> Tuple[Path, Path, Path]:
        """
        Generate Albedo, Tangent-Space Normal, and Roughness PBR texture maps.
        Returns:
            (albedo_path, normal_path, roughness_path)
        """
        output_dir = Path(output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        albedo_p = output_dir / f"{stem}_albedo.png"
        normal_p = output_dir / f"{stem}_normal.png"
        roughness_p = output_dir / f"{stem}_roughness.png"

        # 1. Save Albedo (RGB)
        Image.fromarray(albedo_rgb).save(str(albedo_p), format="PNG")

        # 2. Derive Tangent-Space Normal Map from Luminance Gradients
        gray = cv2.cvtColor(albedo_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
        # Sobel gradients
        sobel_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        sobel_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)

        # Scale by normal strength
        dx = -sobel_x * self.normal_strength
        dy = -sobel_y * self.normal_strength
        dz = np.ones_like(dx)

        # Normalize normal vector (dx, dy, dz)
        norm = np.sqrt(dx**2 + dy**2 + dz**2)
        norm = np.maximum(norm, 1e-6)
        nx = dx / norm
        ny = dy / norm
        nz = dz / norm

        # Map [-1, 1] to [0, 255] uint8
        normal_rgb = np.zeros((*gray.shape, 3), dtype=np.uint8)
        normal_rgb[:, :, 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        normal_rgb[:, :, 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        normal_rgb[:, :, 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

        Image.fromarray(normal_rgb).save(str(normal_p), format="PNG")

        # 3. Derive Roughness Map
        # Highlight regions (high luminance) have lower roughness (more specular reflection)
        roughness = np.full(gray.shape, self.base_roughness, dtype=np.float32)
        # Smooth modulation based on inverted luminance
        roughness = np.clip(roughness - 0.25 * (gray - 0.5), 0.1, 0.9)
        roughness_uint8 = np.clip(roughness * 255.0, 0, 255).astype(np.uint8)

        Image.fromarray(roughness_uint8, mode="L").save(str(roughness_p), format="PNG")

        return albedo_p, normal_p, roughness_p

    def export_textured_assets(
        self,
        mesh: trimesh.Trimesh,
        albedo_rgb: np.ndarray,
        output_dir: Path,
        stem: str = "mesh_textured",
        verify_with_blender: bool = True,
    ) -> Dict[str, Path]:
        """
        Package textured polygonal mesh into GLB, OBJ+MTL, and native Blender .blend scene.
        """
        output_dir = Path(output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        # 1. Bake PBR Maps
        albedo_p, normal_p, rough_p = self.bake_pbr_maps(
            albedo_rgb=albedo_rgb,
            output_dir=output_dir,
            stem=stem,
        )

        # Prepare textured Trimesh copy
        m = mesh.copy()
        pil_img = Image.fromarray(albedo_rgb)
        m.visual = trimesh.visual.TextureVisuals(
            uv=mesh.visual.uv,
            image=pil_img,
        )

        # 2. Export Textured GLB
        glb_p = output_dir / f"{stem}.glb"
        m.export(str(glb_p))

        # 3. Export Textured Wavefront OBJ + MTL
        obj_p = output_dir / f"{stem}.obj"
        mtl_p = output_dir / f"{stem}.mtl"
        self._export_obj_with_mtl(m, obj_p, mtl_p, albedo_p.name)

        # 4. Native Blender .blend & Headless Verification Render
        blend_p = output_dir / f"{stem}.blend"
        preview_render_p = output_dir / "preview_render.png"

        if verify_with_blender and self.blender_exe and self.blender_exe.exists():
            try:
                self._build_blender_scene_and_render(
                    glb_path=glb_p,
                    albedo_path=albedo_p,
                    normal_path=normal_p,
                    roughness_path=rough_p,
                    blend_path=blend_p,
                    render_path=preview_render_p,
                )
            except Exception as e:
                print(f"[MaterialGenerator] Blender packaging encountered non-fatal error: {e}")

        return {
            "glb": glb_p,
            "obj": obj_p,
            "mtl": mtl_p,
            "blend": blend_p if blend_p.exists() else None,
            "albedo": albedo_p,
            "normal": normal_p,
            "roughness": rough_p,
            "preview_render": preview_render_p if preview_render_p.exists() else None,
        }

    @staticmethod
    def _export_obj_with_mtl(
        mesh: trimesh.Trimesh,
        obj_path: Path,
        mtl_path: Path,
        texture_filename: str,
    ) -> None:
        """Write standard Wavefront OBJ and MTL material definition."""
        mat_name = "Material_Textured"

        # Write MTL
        mtl_content = f"""# ObjectForge AI Wavefront MTL
newmtl {mat_name}
Ka 1.000 1.000 1.000
Kd 1.000 1.000 1.000
Ks 0.200 0.200 0.200
Ns 30.000
d 1.0
illum 2
map_Kd {texture_filename}
"""
        with open(mtl_path, "w", encoding="utf-8") as f:
            f.write(mtl_content)

        # Write OBJ with vertices, normals, UVs, and face indices
        with open(obj_path, "w", encoding="utf-8") as f:
            f.write(f"# ObjectForge AI Textured Wavefront OBJ\n")
            f.write(f"mtllib {mtl_path.name}\n\n")

            # Vertices
            for v in mesh.vertices:
                f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")

            # Texture coordinates (VT)
            uvs = mesh.visual.uv
            for uv in uvs:
                f.write(f"vt {uv[0]:.6f} {uv[1]:.6f}\n")

            # Normals (VN)
            if hasattr(mesh, "vertex_normals") and len(mesh.vertex_normals) > 0:
                for vn in mesh.vertex_normals:
                    f.write(f"vn {vn[0]:.6f} {vn[1]:.6f} {vn[2]:.6f}\n")
                has_vn = True
            else:
                has_vn = False

            f.write(f"\nusemtl {mat_name}\ns 1\n")

            # Faces (1-indexed)
            for face in mesh.faces:
                f1, f2, f3 = face + 1
                if has_vn:
                    f.write(f"f {f1}/{f1}/{f1} {f2}/{f2}/{f2} {f3}/{f3}/{f3}\n")
                else:
                    f.write(f"f {f1}/{f1} {f2}/{f2} {f3}/{f3}\n")

    def _build_blender_scene_and_render(
        self,
        glb_path: Path,
        albedo_path: Path,
        normal_path: Path,
        roughness_path: Path,
        blend_path: Path,
        render_path: Path,
    ) -> None:
        """Create complete Blender scene with Principled BSDF node network, light, camera, and render."""
        glb_posix = Path(glb_path).resolve().as_posix()
        albedo_posix = Path(albedo_path).resolve().as_posix()
        normal_posix = Path(normal_path).resolve().as_posix() if normal_path else ""
        roughness_posix = Path(roughness_path).resolve().as_posix() if roughness_path else ""
        blend_posix = Path(blend_path).resolve().as_posix()
        render_posix = Path(render_path).resolve().as_posix()

        blender_script = f"""
import sys
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)

# Import GLB
bpy.ops.import_scene.gltf(filepath="{glb_posix}")

mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
if not mesh_objs:
    print("BLENDER_ERROR: No mesh found in imported GLB.")
    sys.exit(1)

obj = mesh_objs[0]
bpy.context.view_layer.objects.active = obj

# Setup Principled BSDF with PBR texture nodes
mat = bpy.data.materials.new(name="Material_ObjectForge_PBR")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

bsdf = nodes.get("Principled BSDF")

# 1. Base Color (Albedo) Image Node
tex_node = nodes.new(type="ShaderNodeTexImage")
tex_node.image = bpy.data.images.load("{albedo_posix}")
links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

# 2. Roughness Image Node
if "{roughness_posix}":
    try:
        rough_node = nodes.new(type="ShaderNodeTexImage")
        rough_node.image = bpy.data.images.load("{roughness_posix}")
        rough_node.image.colorspace_settings.name = "Non-Color"
        links.new(rough_node.outputs["Color"], bsdf.inputs["Roughness"])
    except Exception:
        pass

# 3. Normal Map Node
if "{normal_posix}":
    try:
        norm_img_node = nodes.new(type="ShaderNodeTexImage")
        norm_img_node.image = bpy.data.images.load("{normal_posix}")
        norm_img_node.image.colorspace_settings.name = "Non-Color"
        norm_map_node = nodes.new(type="ShaderNodeNormalMap")
        links.new(norm_img_node.outputs["Color"], norm_map_node.inputs["Color"])
        links.new(norm_map_node.outputs["Normal"], bsdf.inputs["Normal"])
    except Exception:
        pass

# Assign material to object
obj.data.materials.clear()
obj.data.materials.append(mat)

# Save native .blend scene
bpy.ops.wm.save_as_mainfile(filepath="{blend_posix}")
print(f"BLENDER_SAVED: {blend_posix}")

# Setup Camera and Sun for Perspective Viewport Render
bpy.ops.object.camera_add(location=(1.8, -2.4, 1.6), rotation=(1.1, 0.0, 0.75))
cam = bpy.context.active_object
bpy.context.scene.camera = cam

bpy.ops.object.light_add(type='SUN', location=(5.0, -5.0, 10.0))
sun = bpy.context.active_object
sun.data.energy = 3.5

bpy.context.scene.render.resolution_x = 800
bpy.context.scene.render.resolution_y = 600
bpy.context.scene.render.filepath = "{render_posix}"
bpy.ops.render.render(write_still=True)
print(f"BLENDER_RENDERED: {render_posix}")
"""
        cmd = [
            str(self.blender_exe),
            "--background",
            "--python-expr",
            blender_script,
        ]

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if res.returncode != 0:
            print(f"[MaterialGenerator] Blender render returned {res.returncode}: {res.stderr}")
        else:
            print(f"[Blender] Successfully validated textured scene and rendered preview.")
