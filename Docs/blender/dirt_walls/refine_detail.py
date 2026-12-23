"""How much of what stands out of the wall (straw, stems, clods) a refined model has kept.

    blender -b --factory-startup -P refine_detail.py -- <old engine dir> <new engine dir> <piece> [<piece> ...]

Prints the area (cm2, both faces) of small spots standing at least 2 cm out of the wall, old and new, for the whole piece
and for the last 0.4 m at its ends."""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refine_common as rc

old, new, *pieces = sys.argv[sys.argv.index("--") + 1:]


def spots(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    obs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith(("UCX", "UTM", "UBX"))]
    ob = max(obs, key=lambda o: len(o.data.polygons))
    me = ob.data
    me.transform(ob.matrix_world)
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    co, tri = co.reshape(-1, 3).astype(np.float64), tri.reshape(-1, 3)
    g = rc.Grid(-0.1, co[:, 0].max() + 0.1, 0.9)
    k = rc.proud(rc.to_sdf(co, tri, g), g)
    area = sum((f > 0.5) for f in k) * (rc.H * 100) ** 2
    end = (g.x < 0.4) | (g.x > co[:, 0].max() - 0.4)
    return area.sum(), area[end].sum()


for p in pieces:
    a, b = (spots(f"{d}/DirtWall_01_{p}.fbx") for d in (old, new))
    print(f"[DET] {p}: whole {a[0]:.0f} -> {b[0]:.0f} cm2 ({b[0] / max(a[0], 1) * 100:.0f} %), ends {a[1]:.0f} -> {b[1]:.0f} ({b[1] / max(a[1], 1) * 100:.0f} %)")
