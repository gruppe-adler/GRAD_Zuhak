"""Dirt walls, damage states: preview renders.

  blender -b --factory-startup --python-exit-code 1 -P damage_preview.py -- <blend> <out.png> <mode> [names]

mode `clay`: shapes before texturing (plain material); mode `tex`: textured blends (damage_texture.py), own materials, objects of <blend> side by side (all, or the listed names).
Textured previews live in damage_render.py.
"""
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
BLEND, OUT, MODE = args[:3]
NAMES = args[3].split(",") if len(args) > 3 and not args[3].startswith("--") else None


def opt(name, default):
    return args[args.index(name) + 1] if name in args else default


EYE, TARGET = opt("--eye", None), opt("--target", None)
LENS, SIZE = float(opt("--lens", 40)), opt("--size", "2200x700")
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 32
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
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.36, 0.45, 0.62, 1)
bg.inputs["Strength"].default_value = 0.8
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.6
sun.data.angle = math.radians(0.6)
SUN = [float(v) for v in opt("--sun", "52,-38").split(",")]
sun.rotation_euler = (math.radians(SUN[0]), 0, math.radians(SUN[1]))
sc.collection.objects.link(sun)
clay = bpy.data.materials.new("clay")
clay.use_nodes = True
b = next(n for n in clay.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
b.inputs["Base Color"].default_value = (0.5, 0.36, 0.22, 1)
b.inputs["Roughness"].default_value = 0.95
broken = bpy.data.materials.new("broken")
broken.use_nodes = True
b = next(n for n in broken.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
b.inputs["Base Color"].default_value = (0.22, 0.14, 0.08, 1)
objs = [o for o in bpy.data.objects if (o.name.startswith("DirtWall_") and (not NAMES or o.name[len("DirtWall_"):] in NAMES))
        or (NAMES and o.name in NAMES)]
objs.sort(key=lambda o: o.name)
x = 0.0
for o in objs:
    o.rotation_euler = (0, 0, 0)
    if MODE == "clay":
        o.data.materials.clear()
        o.data.materials.append(clay)
        o.data.materials.append(broken)
    o.hide_render = False
    w = max(v.co.x for v in o.data.vertices) - min(v.co.x for v in o.data.vertices)
    lo = min(v.co.x for v in o.data.vertices)
    o.location = (x - lo, 0, 0)
    x += w + 0.8
for o in bpy.data.objects:
    if o.name.startswith("HIGH_") and o not in objs:
        o.hide_render = True
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.24, 0.17, 0.105, 1)
bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
bpy.context.object.data.materials.append(gm)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = LENS
if EYE:
    cam.location = Vector(map(float, EYE.split(",")))
    aim = Vector(map(float, TARGET.split(",")))
else:
    cam.location = (x / 2, -x * 0.62 - 3.0, 3.2)
    aim = Vector((x / 2, 0, 1.0))
cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x, sc.render.resolution_y = map(int, SIZE.split("x"))
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("[PREVIEW]", OUT)
