"""Checks the tunnel plan against the solid reference and draws it in Blender.

Run inside Blender with the reference object REF_Meshy_Castle loaded (metres).
"""
import bpy, math, os, sys
import numpy as np
import openvdb as vdb
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ns = {}
exec(open(os.path.join(HERE, "tunnel_plan.py")).read(), ns)
NODES, EDGES, HALLS = ns["NODES"], ns["EDGES"], ns["HALLS"]

VS = 0.25


def solid_grid():
    me = bpy.data.objects["REF_Meshy_Castle"].data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    me.calc_loop_triangles()
    tr = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tr)
    grid = vdb.FloatGrid.createLevelSetFromPolygons(
        co, triangles=tr.reshape(-1, 3).astype(np.uint32),
        transform=vdb.createLinearTransform(voxelSize=VS), halfWidth=3)
    mn, mx = np.array([-57, -21, -1.0]), np.array([57, 21, 24.0])
    origin = np.floor(mn / VS).astype(int)
    arr = np.empty(tuple(np.ceil((mx - mn) / VS).astype(int)), np.float32)
    grid.copyToArray(arr, ijk=tuple(int(v) for v in origin))
    return arr < 0, origin


def is_solid(solid, origin, p):
    i = np.round(np.array(p) / VS).astype(int) - origin
    if np.any(i < 0) or np.any(i >= solid.shape):
        return False
    return bool(solid[tuple(i)])


def check(solid, origin, shell=0.5, mouth_free=3.5):
    """Per edge: share of samples whose surrounding rock shell is open air.

    Samples close to a mouth node are skipped, those are meant to be open.
    """
    out = []
    for a, b, kind, w, h in EDGES:
        pa, ka = Vector(NODES[a][0]), NODES[a][1]
        pb, kb = Vector(NODES[b][0]), NODES[b][1]
        length = (pb - pa).length
        d = (pb - pa).normalized()
        side = Vector((-d.y, d.x, 0)).normalized()
        bad = {"roof": 0, "wall": 0, "floor": 0}
        total = 0
        for k in range(int(length / 0.4) + 1):
            s = min(k * 0.4, length)
            if (ka == "mouth" and s < mouth_free) or (kb == "mouth" and length - s < mouth_free):
                continue
            c = pa + d * s
            total += 1
            if not all(is_solid(solid, origin, c + side * f * w / 2 + Vector((0, 0, h + shell))) for f in (-0.7, 0, 0.7)):
                bad["roof"] += 1
            if not all(is_solid(solid, origin, c + side * f * (w / 2 + shell) + Vector((0, 0, z))) for f in (-1, 1) for z in (0.5, h * 0.7)):
                bad["wall"] += 1
            if not is_solid(solid, origin, c + Vector((0, 0, -0.35))):
                bad["floor"] += 1
        run = math.hypot(pb.x - pa.x, pb.y - pa.y)
        slope = math.degrees(math.atan2(abs(pb.z - pa.z), run))
        out.append((a, b, kind, round(length, 1), round(slope), total, bad))
    return out


COLORS = {"lower": (1.0, 0.55, 0.05, 1), "stairs": (0.1, 0.9, 0.35, 1), "upper": (0.15, 0.6, 1.0, 1)}


def material(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m


def draw():
    scene = bpy.context.scene
    col = bpy.data.collections.get("PLAN_Tunnels")
    if col:
        for o in list(col.objects):
            bpy.data.objects.remove(o)
    else:
        col = bpy.data.collections.new("PLAN_Tunnels")
        scene.collection.children.link(col)

    def add(obj, mat):
        col.objects.link(obj)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        obj.show_in_front = True
        obj.color = mat.diffuse_color

    for a, b, kind, w, h in EDGES:
        pa, pb = Vector(NODES[a][0]), Vector(NODES[b][0])
        level = "stairs" if kind == "stairs" else ("upper" if min(pa.z, pb.z) > 6.5 else "lower")
        cu = bpy.data.curves.new(f"PLAN_{a}_{b}", "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        sp.points.add(1)
        for i, p in enumerate((pa, pb)):
            sp.points[i].co = (p.x, p.y, p.z + 1.0, 1)
        cu.bevel_depth = 0.45
        cu.use_fill_caps = True
        add(bpy.data.objects.new(cu.name, cu), material("PLAN_" + level, COLORS[level]))

    for name, (pos, kind) in NODES.items():
        if kind not in ("mouth", "hall"):
            continue
        me = bpy.data.meshes.new("PLAN_" + name)
        sx, sy, sz = HALLS.get(name, (1.5, 1.5, 1.5))
        x, y, z = pos
        v = [(x + i * sx / 2, y + j * sy / 2, z + (sz if k > 0 else 0)) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me.from_pydata(v, [], f)
        rgba = (1.0, 0.9, 0.1, 1) if kind == "mouth" else (1.0, 0.25, 0.05, 1)
        add(bpy.data.objects.new(me.name, me), material("PLAN_" + kind, rgba))


solid, origin = solid_grid()
report = check(solid, origin)
for a, b, kind, length, slope, total, bad in report:
    flag = "" if sum(bad.values()) == 0 else f"  OPEN {bad} of {total}"
    print(f"{a:>12} - {b:<12} {kind:6} {length:5}m {slope:3}deg{flag}")
draw()
