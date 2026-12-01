"""Is a marker inside rock, and what is above and around it?

    blender --background --factory-startup --python check_spot.py -- <marker> [...]
"""
import bpy, math, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
PIVOT = Vector((0, 0, 2.2))


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
    return ns


markers = load("markers.py")["MARKERS"]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))
bvh = BVHTree.FromObject(bpy.data.objects["walk_collider"], bpy.context.evaluated_depsgraph_get())  # plan space

for name in sys.argv[sys.argv.index("--") + 1:]:
    base = Vector(markers[name])
    print(name, "barrel base at plan", tuple(round(v, 1) for v in base))
    for h in (0.05, 0.5, 1.0, 1.4):
        p = base + Vector((0, 0, h))
        # parity of crossings straight up: odd = inside solid
        o, n = p.copy(), 0
        while True:
            hit = bvh.ray_cast(o, Vector((0, 0, 1)), 60)
            if hit[0] is None:
                break
            n += 1
            o = hit[0] + Vector((0, 0, 0.001))
        up = bvh.ray_cast(p, Vector((0, 0, 1)), 60)
        down = bvh.ray_cast(p, Vector((0, 0, -1)), 60)
        print("   +%.2f m: %s, surface above %s m, below %s m" % (
            h, "INSIDE ROCK" if n % 2 else "in air",
            "%.2f" % up[3] if up[0] is not None else "none", "%.2f" % down[3] if down[0] is not None else "none"))
