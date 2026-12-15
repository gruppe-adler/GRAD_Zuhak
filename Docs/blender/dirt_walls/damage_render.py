"""Dirt walls, damage states: renders of the textured models (DirtWall_textured.blend of damage_merge.py).

  blender -b --factory-startup --python-exit-code 1 -P damage_render.py -- <work_dir> <out_dir> <shot> [<shot> ...]

Shots (family = Long, LongB, Round, Short, ShortB, Plaster, PlasterS):
  ladder:<family>       the five states, both halves in the same state, side by side
  mixed:<family>        the halves in different states (the seam when only one half is damaged)
  joint:<family>        the expansion joint 40 cm from the face (front), from above, and with the left half torn down
  breach:<family>       the edge of both breaches 40 cm away
  cracked:<family>      the cracked half 45 cm from the face
  end:<piece>           both ends of one piece from 1.3 m (LongBR, ShortL_Cracked, ...)
  singles               XS and XXS: intact is not exported, so Cracked and BreachedB side by side
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

WORK, OUT, *SHOTS = sys.argv[sys.argv.index("--") + 1:]
STATES = ["", "_Cracked", "_BreachedA", "_BreachedB", "_Rubble"]
bpy.ops.wm.open_mainfile(filepath=f"{WORK}/DirtWall_textured.blend")
report = json.load(open(f"{WORK}/report.json"))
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
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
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
walls = {o.name[len("DirtWall_"):]: o for o in bpy.data.objects if o.name.startswith("DirtWall_")}


def render(name, items, eye, target, lens, size):
    """items: (key, x offset of the joint (or of the left end for a small wall))."""
    for o in walls.values():
        o.hide_render = True
    for key, dx in items:
        o = walls[key]
        info = report["pieces"][key.split("_")[0]]
        o.location = (dx - (info["mid"] if info["side"] else info["lo"]), 0, 0)
        o.hide_render = False
    cam.data.lens = lens
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print("[RENDER]", name, flush=True)


def pair(fam, ls, rs, dx):
    return [(f"{fam}L{ls}", dx), (f"{fam}R{rs}", dx)]


def edge_x(key):
    """x (placed frame, joint at 0) of the left and right edge of the passage of a breach, from rays at z 1.2."""
    o = walls[key]
    info = report["pieces"][key.split("_")[0]]
    tree = BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
    xs = np.arange(info["xlo"], info["xhi"], 0.02)
    free = [tree.ray_cast((x, -4, 1.2), (0, 1, 0))[0] is None for x in xs]
    idx = [i for i, f in enumerate(free) if f]
    return (xs[idx[0]] - info["mid"], xs[idx[-1]] - info["mid"]) if idx else (None, None)


for shot in SHOTS:
    kind, _, fam = shot.partition(":")
    if kind == "ladder":
        info = report["pieces"][fam + "L"]
        step = (info["hi"] - info["lo"]) + 1.6
        items = []
        for k, s in enumerate(STATES):
            items += pair(fam, s, s, k * step)
        cx = 2 * step
        render(f"ladder_{fam}", items, (cx, -step * 2.6 - 2.0, 3.2), (cx, 0, 1.15), 45, (2600, 760))
    elif kind == "mixed":
        info = report["pieces"][fam + "L"]
        step = (info["hi"] - info["lo"]) + 1.6
        combos = [("_BreachedA", ""), ("", "_BreachedB"), ("_Cracked", "_BreachedA"), ("_Rubble", "_Cracked"), ("_BreachedB", "_Rubble")]
        items = []
        for k, (a, b) in enumerate(combos):
            items += pair(fam, a, b, k * step)
        cx = 2 * step
        render(f"mixed_{fam}", items, (cx, -step * 2.6 - 2.0, 3.2), (cx, 0, 1.15), 45, (2600, 760))
    elif kind == "joint":
        render(f"joint_front_{fam}", pair(fam, "", "", 0), (0.0, -0.95, 1.45), (0.0, -0.45, 1.4), 28, (1400, 1000))
        render(f"joint_top_{fam}", pair(fam, "", "", 0), (0.1, -0.55, 3.15), (0.0, -0.05, 2.55), 28, (1400, 1000))
        render(f"joint_one_side_{fam}", [(f"{fam}L_Rubble", 0), (f"{fam}R", 0)], (0.9, -1.8, 1.7), (0.0, -0.3, 1.2), 35, (1400, 1000))
        render(f"joint_wide_{fam}", pair(fam, "", "", 0), (0.0, -3.4, 1.5), (0.0, 0, 1.3), 40, (1400, 1000))
    elif kind == "breach":
        for state in ("_BreachedA", "_BreachedB"):
            key = f"{fam}L{state}"
            lo_x, hi_x = edge_x(key)
            ex = hi_x if state == "_BreachedA" else lo_x         # the edge nearer the joint side shows the jamb
            ex = lo_x if state == "_BreachedA" else hi_x
            render(f"breach{state[-1]}_edge_{fam}", [(key, 0)], (ex, -0.95, 1.35), (ex, -0.1, 1.15), 30, (1400, 1000))
            render(f"breach{state[-1]}_front_{fam}", [(key, 0)], ((lo_x + hi_x) / 2, -3.0, 1.5), ((lo_x + hi_x) / 2, 0, 1.2), 40, (1400, 1000))
    elif kind == "cracked":
        info = report["pieces"][fam + "L"]
        x = info["xlo"] - info["mid"] + 1.0
        render(f"cracked_{fam}", [(f"{fam}L_Cracked", 0)], (x, -0.9, 1.4), (x, -0.45, 1.3), 28, (1400, 1000))
    elif kind == "end":
        # fam is a piece key (LongBR, ShortL_Cracked, ...): both ends from 1.3 m, a little to the side and above
        info = report["pieces"][fam.split("_")[0]]
        lo_x, hi_x = info["xlo"] - info["mid"], info["xhi"] - info["mid"]
        for tag, ex, away in (("lo", lo_x, -1.0), ("hi", hi_x, 1.0)):
            render(f"end_{tag}_{fam}", [(fam, 0)], (ex + away * 1.3, -0.9, 1.5), (ex, 0, 1.3), 30, (1400, 1000))
    elif kind == "singles":
        items = [("XS_Cracked", 0.0), ("XS_BreachedB", 2.2), ("XXS_Cracked", 5.2), ("XXS_BreachedB", 6.6)]
        render("singles", items, (3.4, -9.0, 2.6), (3.4, 0, 1.2), 45, (2200, 800))
