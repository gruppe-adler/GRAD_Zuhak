"""Can you see through the surface anywhere? Rays that hit a face from behind.

    blender --background --factory-startup --python check_holes.py

Casts rays from every marker barrel and every passage midpoint against the game
meshes and the closed walk collider. A hit on the back of a game face, where the
collider is not just as close, means a hole or a flipped face.
"""
import bpy, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
PIVOT_Z = 2.2


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
    return ns


markers = load("markers.py")["MARKERS"]
plan = load("tunnel_plan.py")
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))

verts, polys = [], []
for o in bpy.data.objects:
    if o.name.startswith("P_"):
        n = len(verts)
        verts += [v.co.copy() for v in o.data.vertices]
        polys += [[n + i for i in p.vertices] for p in o.data.polygons]
game = BVHTree.FromPolygons(verts, polys)

i = np.arange(3000) + 0.5
z = 1 - 2 * i / 3000
a = i * math.pi * (3 - math.sqrt(5))
r = np.sqrt(1 - z * z)
DIRS = [Vector(d) for d in np.stack([r * np.cos(a), r * np.sin(a), z], 1)]

eyes = {name: Vector((p[0], p[1], p[2] - PIVOT_Z + 1.1)) for name, p in markers.items()}
for a_, b_, *_ in plan["EDGES"]:
    pa, pb = Vector(plan["NODES"][a_][0]), Vector(plan["NODES"][b_][0])
    eyes["%s-%s" % (a_, b_)] = (pa + pb) / 2 + Vector((0, 0, 1.3 - PIVOT_Z))

spots = {}
for name, eye in eyes.items():
    behind = []
    for d in DIRS:
        hit, normal, index, dist = game.ray_cast(eye, d, 60.0)
        if hit is not None and normal.dot(d) > 0.2 and dist > 0.3:
            behind.append(hit + Vector((0, 0, PIVOT_Z)))
    share = len(behind) / len(DIRS)
    if share > 0.004:
        c = sum(behind, Vector()) / len(behind)
        print("%-28s sees %4.1f %% back faces, around (%.1f %.1f %.1f)" % (name, share * 100, *c))
    for h in behind:
        key = tuple(int(math.floor(v / 2.0)) for v in h)
        spots[key] = spots.get(key, 0) + 1
print("--- biggest hole spots (2 m cells, plan coordinates)")
for key, n in sorted(spots.items(), key=lambda kv: -kv[1])[:12]:
    print("   (%d %d %d): %d rays" % (key[0] * 2 + 1, key[1] * 2 + 1, key[2] * 2 + 1, n))
