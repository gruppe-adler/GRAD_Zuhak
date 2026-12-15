"""Walls laid end to end the way GZ_WG_DirtWall places them (pieces overlap by JOINT), rendered from the front.

  blender -b --factory-startup --python-exit-code 1 -P chain_render.py -- <work_dir> <out.png> [Long,LongB,LongF,...]

A name ending in F is that wall turned half round (the other face to the front). JOINT matches write_wb.py.
"""
import math
import sys

import os

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dw_ends

JOINT = 0.3
args = sys.argv[sys.argv.index("--") + 1:]
WORK, OUT = args[0], args[1]
CHAIN = (args[2] if len(args) > 2 and not args[2].startswith("--") else "Long,LongB,Round,Short,ShortB,LongF,Round,Long").split(",")
FIX = "--fix" in args           # the end geometry of dw_ends.py

bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 40
sc.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA", "HIP"):
    try:
        prefs.compute_device_type = kind
    except TypeError:
        continue
    prefs.get_devices()
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = d.type == kind
        sc.cycles.device = "GPU"
        break
sc.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.36, 0.45, 0.62, 1)
bg.inputs["Strength"].default_value = 0.75
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.6
sun.data.color = (1.0, 0.94, 0.85)
sun.data.angle = math.radians(0.6)
sun.rotation_euler = (math.radians(58), 0, math.radians(-30))
sc.collection.objects.link(sun)
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
gb.inputs["Base Color"].default_value = (0.24, 0.17, 0.105, 1)
gb.inputs["Roughness"].default_value = 1.0
bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
bpy.context.object.data.materials.append(gm)


def body_span(me):
    x = [v.co.x for v in me.vertices if 0.3 < v.co.z < 2.0]
    return float(np.percentile(x, 0.5)), float(np.percentile(x, 99.5))


walls = {o.name[len("DirtWall_"):]: o for o in bpy.data.objects if o.name.startswith("DirtWall_")}
for o in walls.values():
    o.hide_render = True
fixed = set()
x = 0.0
for i, name in enumerate(CHAIN):
    turned = name.endswith("F") and name not in walls
    base = walls[name[:-1] if turned else name]
    lo, hi = body_span(base.data)
    if FIX and base.name not in fixed:
        fixed.add(base.name)
        dw_ends.fix_geometry(base.data, lo, hi, 2.6)
    length = hi - lo
    copy = base.copy()
    copy.data = base.data                       # same mesh; the objects only differ in their place
    sc.collection.objects.link(copy)
    copy.hide_render = False
    if turned:
        copy.matrix_world = Matrix.Translation((x + length, 0, 0)) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-lo, 0, 0))
    else:
        copy.matrix_world = Matrix.Translation((x - lo, 0, 0))
    x += length - JOINT
total = x + JOINT

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"                  # flat front view: nothing but the surfaces to judge
cam.data.ortho_scale = total + 0.4
cam.location = (total / 2, -20, 1.6)
cam.rotation_euler = (math.radians(90), 0, 0)
sc.render.resolution_x = 2400
sc.render.resolution_y = int(2400 * 3.3 / (total + 0.4))
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("[CHAIN]", CHAIN, round(total, 2), flush=True)
