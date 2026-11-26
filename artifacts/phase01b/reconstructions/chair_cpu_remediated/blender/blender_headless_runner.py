
import sys
import bpy

argv = sys.argv
try:
    idx = argv.index("--") + 1
    glb_path = argv[idx]
    blend_path = argv[idx + 1]
    render_path = argv[idx + 2] if len(argv) > idx + 2 else None
except Exception as e:
    print(f"Error parsing CLI arguments: {e}")
    sys.exit(1)

# Reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Import GLB
print(f"Importing GLB: {glb_path}")
bpy.ops.import_scene.gltf(filepath=glb_path)

mesh_objs = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
if not mesh_objs:
    print("ERROR: No mesh objects found in imported scene.")
    sys.exit(2)

primary_mesh = mesh_objs[0]
verts_count = len(primary_mesh.data.vertices)
poly_count = len(primary_mesh.data.polygons)
mat_count = len(primary_mesh.data.materials)

print(f"VERIFIED_MESH: name={primary_mesh.name}, verts={verts_count}, polys={poly_count}, materials={mat_count}")

# Save native .blend
print(f"Saving native .blend: {blend_path}")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

# Verify .blend integrity by reopening
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.open_mainfile(filepath=blend_path)
reopened_meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
if not reopened_meshes:
    print("ERROR: Reopened .blend contains no mesh objects.")
    sys.exit(3)

print("BLEND_INTEGRITY_VERIFIED: Successfully reopened and confirmed geometry.")

# Render preview if output path provided
if render_path:
    # Setup basic sun lamp and camera
    cam_data = bpy.data.cameras.new("TestCam")
    cam_obj = bpy.data.objects.new("TestCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    cam_obj.location = (1.5, -2.0, 1.2)
    cam_obj.rotation_euler = (1.1, 0.0, 0.6)

    light_data = bpy.data.lights.new("Sun", type='SUN')
    light_obj = bpy.data.objects.new("Sun", light_data)
    bpy.context.scene.collection.objects.link(light_obj)
    light_obj.location = (2.0, 2.0, 4.0)

    bpy.context.scene.render.image_settings.file_format = 'PNG'
    bpy.context.scene.render.filepath = render_path
    bpy.context.scene.render.resolution_x = 512
    bpy.context.scene.render.resolution_y = 512
    bpy.ops.render.render(write_still=True)
    print(f"PREVIEW_RENDER_SAVED: {render_path}")

sys.exit(0)
