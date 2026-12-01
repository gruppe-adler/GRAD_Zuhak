"""Rooftop stair top as the game sees it: exported FBX LOD0, back-face culling ON, bright flat colours.

    blender --background --factory-startup --python repro_roof.py
Writes _scratch/repro/roof_*.png
"""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_scratch", "repro")
os.makedirs(OUT, exist_ok=True)
FBX = os.environ.get("GATE_FBX") or os.path.join(HERE, "_scratch", "export", "FarewellGate_01.fbx")
TAG = os.environ.get("TAG", "")
CULL = os.environ.get("CULL", "1") == "1"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.fbx_import(filepath=FBX)
for ob in bpy.data.objects:
    if ob.type == "MESH" and ("_LOD" in ob.name) and not ob.name.endswith("LOD0"):
        ob.hide_render = True
    if ob.type == "MESH" and ob.name.startswith(("UTM", "UCX")):
        ob.hide_render = True
colours = {"Brick": (0.75, 0.30, 0.16), "Plinth": (0.65, 0.66, 0.68), "Trim": (0.95, 0.95, 0.92), "TrimB": (0.95, 0.95, 0.92),
           "WoodYellow": (0.8, 0.6, 0.1), "Glass": (0.1, 0.3, 0.6), "Metal": (0.4, 0.4, 0.45), "Plaques": (0.7, 0.7, 0.8)}
for m in bpy.data.materials:
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    key = m.name.split("FarewellGate_01_")[-1].split(".")[0]
    b.inputs["Base Color"].default_value = (*colours.get(key, (0.6, 0.6, 0.6)), 1.0)
    m.use_backface_culling = CULL

scene = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, -0.35))
bpy.data.objects["Plane"].data.materials.append(None)
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 3.5
so = bpy.data.objects.new("sun", sun)
so.rotation_euler = (math.radians(45), math.radians(10), math.radians(-30))
scene.collection.objects.link(so)
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.58, 0.62, 1.0)
scene.world = world
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1400, 800
scene.view_settings.view_transform = "Standard"
cam_d = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam

SX = float(os.environ.get("SX", "1"))      # which end: +1 (x > 0) or -1


def shot(name, loc, target, lens=35.0):
    cam.location = (SX * loc[0], loc[1], loc[2])
    cam_d.lens = lens
    cam.rotation_euler = (Vector((SX * target[0], target[1], target[2])) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT, "roof_%s%s.png" % (name, TAG))
    bpy.ops.render.render(write_still=True)


shot("f_close_a", (11.3, 1.4, 9.3), (9.6, -0.7, 7.4), lens=32.0)
shot("g_close_b", (7.6, 1.2, 9.6), (9.6, -0.7, 7.4), lens=32.0)
shot("h_close_c", (9.2, 1.6, 8.7), (9.4, -0.7, 7.2), lens=28.0)
shot("i_close_d", (10.8, -0.7, 9.0), (8.6, -0.7, 7.0), lens=30.0)
print("done")
