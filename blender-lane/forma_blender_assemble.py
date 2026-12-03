"""Forma -> Blender assembly: the Blender lane's scene script.

Shipped as the plugin's Blender-lane asset (blender-lane/) and
driven by bin/forma-blender, which invokes it as:

  blender --background --python forma_blender_assemble.py -- <run>.glb <out>.png

Imports the forma-derived GLB, frames a camera on it, renders one PNG,
and prints the imported mesh stats as the receipt line.
"""
import bpy
import math
import sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
glb_path, out_path = argv[0], argv[1]

# clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb_path)

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
verts = sum(len(o.data.vertices) for o in meshes)
faces = sum(len(o.data.polygons) for o in meshes)

# frame on the combined bounding box
mins = Vector((1e9, 1e9, 1e9))
maxs = Vector((-1e9, -1e9, -1e9))
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        mins = Vector(map(min, mins, w))
        maxs = Vector(map(max, maxs, w))
center = (mins + maxs) / 2
size = max((maxs - mins).length, 0.001)

cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
bpy.context.scene.collection.objects.link(cam)
dist = size * 2.2
cam.location = center + Vector((dist * 0.7, -dist * 0.7, dist * 0.55))
cam.rotation_euler = (
    math.radians(55),
    0,
    math.atan2(cam.location.x - center.x, -(cam.location.y - center.y)) + math.radians(180),
)
# point the camera at the center properly
direction = center - cam.location
cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = cam

sun_data = bpy.data.lights.new("sun", type="SUN")
sun_data.energy = 3.0
sun = bpy.data.objects.new("sun", sun_data)
bpy.context.scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(50), 0, math.radians(35))

world = bpy.data.worlds.new("w")
bpy.context.scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.055, 0.05, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 1.0

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.render.resolution_x = 960
scene.render.resolution_y = 960
scene.render.filepath = out_path
bpy.ops.render.render(write_still=True)

print(f"ASSEMBLED glb={glb_path} meshes={len(meshes)} verts={verts} faces={faces} png={out_path}")
