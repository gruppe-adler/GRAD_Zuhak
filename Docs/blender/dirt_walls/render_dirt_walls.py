"""Preview renders of DirtWall_textured.blend.

  blender -b --factory-startup --python-exit-code 1 -P render_dirt_walls.py -- <work_dir> <out_dir> [shot,shot]

Shots: <Name> = the three states of one wall side by side, Gate, close (0.4 m), lineup (all intact).
"""
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
WORK, OUT = args[0], args[1]
SHOTS = args[2].split(",") if len(args) > 2 else ["lineup", "Long", "LongB", "Short", "ShortB", "XS", "Round", "Gate", "close"]

bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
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
sun.rotation_euler = (math.radians(52), 0, math.radians(-38))
sc.collection.objects.link(sun)

gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
gb.inputs["Base Color"].default_value = (0.24, 0.17, 0.105, 1)
gb.inputs["Roughness"].default_value = 1.0
bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
bpy.context.object.data.materials.append(gm)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
walls = {o.name: o for o in bpy.data.objects if o.name.startswith("DirtWall_")}


def shot(name, objs, places, eye, target, lens, size):
    for o in walls.values():
        o.hide_render = o not in objs
    for o, p in zip(objs, places):
        o.location = p
    cam.data.lens = lens
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True)


for s in SHOTS:
    if s == "lineup":
        names = [n for n in ("Long", "LongB", "Short", "ShortB", "XS", "Round", "Gate") if f"DirtWall_{n}" in walls]
        objs = [walls[f"DirtWall_{n}"] for n in names]
        x, places = 0.0, []
        for o in objs:
            w = o.dimensions.x
            places.append((x + w / 2, 0, 0))
            x += w + 0.7
        shot(s, objs, places, (x / 2 - 4.5, -17.5, 4.2), (x / 2, 0, 1.15), 45, (2000, 640))
    elif s == "close":
        o = walls["DirtWall_Long"]
        shot("close_base", [o], [(0, 0, 0)], (-0.55, -1.0, 0.62), (-0.35, -0.45, 0.36), 28, (1100, 800))
        shot("close_face", [o], [(0, 0, 0)], (0.45, -0.95, 1.55), (0.35, -0.45, 1.5), 28, (1100, 800))
        b = walls["DirtWall_Long_Breached"]
        shot("close_breach", [b], [(0, 0, 0)], (0.1, -2.3, 1.65), (-0.1, 0.0, 0.8), 28, (1100, 800))
    elif s == "close_plaster":                       # 40 cm from the face, the foot and the crown
        o = walls["DirtWall_Plaster"]
        shot("close_plaster_foot", [o], [(0, 0, 0)], (0.4, -1.0, 0.55), (0.3, -0.4, 0.25), 28, (1100, 800))
        shot("close_plaster_crown", [o], [(0, 0, 0)], (0.5, -1.2, 2.3), (0.3, -0.4, 2.3), 28, (1100, 800))
    elif s == "top":                                 # the crown from above, 80 cm away
        o = walls["DirtWall_Long"]
        shot("top_long", [o], [(0, 0, 0)], (1.2, -0.25, 3.35), (1.2, 0.0, 2.5), 28, (1400, 900))
        shot("top_plaster", [walls["DirtWall_Plaster"]], [(0, 0, 0)], (1.2, -0.25, 3.25), (1.2, 0.0, 2.45), 28, (1400, 900))
        shot("top_long_b", [walls["DirtWall_LongB"]], [(0, 0, 0)], (1.2, -0.25, 3.35), (1.2, 0.0, 2.5), 28, (1400, 900))
    elif s.startswith("top:"):                       # top:<model name> - any model's crown from above
        n = s[4:]
        shot("top_" + n, [walls["DirtWall_" + n]], [(0, 0, 0)], (1.0, -0.25, 3.35), (1.0, 0.0, 2.5), 28, (1400, 900))
    elif s.startswith("joint:"):                     # joint:<family>:<overlap m> - the two halves, front and top view of the joint
        fam, ov = s.split(":")[1], float(s.split(":")[2])
        left, right = walls[f"DirtWall_{fam}L"], walls[f"DirtWall_{fam}R"]
        xl = max(v.co.x for v in left.data.vertices if v.co.z > 0.3 and v.co.z < 2.0)
        for o in walls.values():
            o.hide_render = o not in (left, right)
        left.location = (0, 0, 0)
        right.location = (xl - ov, 0, 0)
        cam.data.lens = 28
        sc.render.resolution_x, sc.render.resolution_y = 1400, 900
        for tag, eye, target in (("front", (xl, -1.1, 1.5), (xl, 0, 1.4)), ("top", (xl, -0.3, 3.2), (xl, 0, 2.5))):
            cam.location = eye
            cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = f"{OUT}/joint_{fam}_{ov}_{tag}.png"
            bpy.ops.render.render(write_still=True)
    elif s.startswith("front:"):                     # front:<model name> - the whole piece from the front
        o = walls["DirtWall_" + s[6:]]
        w = o.dimensions.x
        shot("front_" + s[6:], [o], [(0, 0, 0)], (w * 0.5, -4.2, 1.5), (w * 0.5, 0, 1.3), 40, (1700, 800))
    elif s == "Gate":
        o = walls["DirtWall_Gate"]
        shot(s, [o], [(0, 0, 0)], (-3.0, -5.2, 2.1), (0, 0, 1.25), 45, (1100, 850))
    else:
        objs = [walls[f"DirtWall_{s}{suffix}"] for suffix in ("", "_Breached", "_Rubble")]
        w = objs[0].dimensions.x + 1.3
        shot(s, objs, [(-w, 0, 0), (0, 0, 0), (w, 0, 0)], (-w * 0.75, -w * 2.45 - 2.0, 4.4), (0, 0, 0.9), 50,
             (1900, 700))
    print("[RENDER]", s, flush=True)
