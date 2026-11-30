"""Earth pieces for the steps: level top, ragged rounded front edge, deep skirt; side pieces slope down outwards.
Piece frame: x = across the stair (centred), y = uphill (front edge at y 0), z = 0 is the tread level.
usage: blender -b --factory-startup -P s9_earth.py -- <dest dir (Prefabs/Rocks/StairStones/Earth)>"""
import bpy
import bmesh
import json
import math
import os
import sys
import numpy as np
from mathutils import Vector, noise

dest = sys.argv[sys.argv.index("--") + 1]
os.makedirs(dest + "/Data", exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene

DEPTH, SKIRT, REPEAT = 1.1, 0.65, 2.0
MID_W, SIDE_W, DROP = 0.56, 0.7, 0.36
top_mat = bpy.data.materials.new("SP_StairEarth_Top")
face_mat = bpy.data.materials.new("SP_StairEarth_Face")


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def build(name, width, side, seed):
    """side: 0 = middle piece, -1 = slopes down to the left, +1 = slopes down to the right"""
    xs = np.linspace(-width / 2, width / 2, 11 if side == 0 else 13)
    ys = [0.0, 0.02, 0.045, 0.08, 0.13, 0.2, 0.3, 0.45, 0.62, 0.8, DEPTH]

    def outward(x):                      # 0 at the inner edge of a side piece, 1 at its outer edge
        return 0.0 if side == 0 else (x * side + width / 2) / width

    def inner_fade(x):                   # no noise where pieces meet, so neighbours line up
        if side == 0:
            return smooth(0.0, 0.1, width / 2 - abs(x))
        return smooth(0.0, 0.1, outward(x) * width)

    def top(x, y):
        z = -DROP * smooth(0.0, 1.0, outward(x))
        lip = max(0.0, 1.0 - y / 0.08)
        z -= 0.025 * lip * lip
        z += 0.007 * noise.noise(Vector((x * 9 + seed, y * 9, 0.4))) * inner_fade(x) * smooth(0.03, 0.12, y)
        return z

    def front_y(x, z_rel):               # ragged front, a little undercut lower down
        n = noise.noise(Vector((x * 8 + seed, z_rel * 14, 1.7)))
        n2 = noise.noise(Vector((x * 23 + seed, z_rel * 31, 4.2)))
        # side pieces: the front leans out into a ramp towards the outer end, so no hard triangle shows
        lean = -(0.84 + 0.4 * smooth(0.0, 0.7, outward(x))) * min(-z_rel, 0.3)    # 0.84 = 50 deg from level
        return (0.01 * n + 0.004 * n2) * inner_fade(x) + lean

    def corner(x):                       # ... and the outer front corner is rounded off in plan view
        return 0.16 * outward(x) ** 2

    bm = bmesh.new()
    grid = []
    for j, y in enumerate(ys):
        row = []
        for x in xs:
            yy = y + front_y(x, 0.0) * max(0.0, 1.0 - y / 0.12) + corner(x) * max(0.0, 1.0 - y / 0.35)
            row.append(bm.verts.new((x, yy, top(x, y))))
        grid.append(row)
    tops, faces = [], []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            tops.append(bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])))
    # front wall, ringed so the edge can be ragged
    depths = [0.03, 0.06, 0.09, 0.12, 0.16, 0.23, SKIRT]
    rings = [grid[0]]
    for d in depths:
        ring = []
        for k, x in enumerate(xs):
            z0 = grid[0][k].co.z
            z = z0 - d if d < SKIRT else -SKIRT
            ring.append(bm.verts.new((x, front_y(x, -d) + corner(x), min(z, z0 - 0.02))))
        rings.append(ring)
    for r in range(len(rings) - 1):
        for i in range(len(xs) - 1):
            faces.append(bm.faces.new((rings[r + 1][i], rings[r + 1][i + 1], rings[r][i + 1], rings[r][i])))
    # sides, back and bottom
    bl = [bm.verts.new((xs[0], DEPTH, -SKIRT)), bm.verts.new((xs[-1], DEPTH, -SKIRT))]
    left = [r[0] for r in rings[::-1]] + [grid[j][0] for j in range(1, len(ys))] + [bl[0]]
    right = [bl[1]] + [grid[j][-1] for j in range(len(ys) - 1, 0, -1)] + [r[-1] for r in rings]
    faces.append(bm.faces.new(left))
    faces.append(bm.faces.new(right))
    back = grid[-1][::-1] + [bl[0], bl[1]]
    faces.append(bm.faces.new(back))
    faces.append(bm.faces.new([bl[0]] + [rings[-1][i] for i in range(len(xs))] + [bl[1]]))    # bottom
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for f in tops:
        f.material_index = 0
        f.smooth = True
    for f in faces:
        f.material_index = 1
        f.smooth = True
    col = bm.loops.layers.color.new("Col")
    uv = bm.loops.layers.uv.new("UVMap")
    offset = (seed * 0.37) % 1.0
    topset = set(tops)
    for f in bm.faces:
        f.normal_update()
        n = f.normal
        for loop in f.loops:
            p = loop.vert.co
            if f in topset or abs(n.z) > 0.7:
                loop[uv].uv = ((p.x) / REPEAT + offset, p.y / REPEAT)
            elif abs(n.y) > abs(n.x):
                loop[uv].uv = (p.x / REPEAT + offset, p.z / REPEAT)
            else:
                loop[uv].uv = (p.y / REPEAT + offset, p.z / REPEAT)
            if f in topset:              # R: 1 = own texture (front lip), 0 = the painted terrain
                loop[col] = (0.0, 1.0, 1.0, 1.0)      # R 0 = the painted terrain
            else:                        # front and sides: own texture, no stretching
                loop[col] = (0.0, 1.0, 1.0, 1.0)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name + "_LOD0")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(top_mat)
    me.materials.append(face_mat)
    o = bpy.data.objects.new(name + "_LOD0", me)
    sc.collection.objects.link(o)
    return o


def collider(name, width, side):
    pts = []
    for x in (-width / 2, 0.0, width / 2):
        t = 0.0 if side == 0 else (x * side + width / 2) / width
        z = -DROP * smooth(0.0, 1.0, t)
        for y in (0.03, DEPTH):
            pts.append((x, y, z))
            pts.append((x, y, -SKIRT))
        pts.append((x, -0.21, z - 0.25))
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    closed = all(e.is_manifold for e in bm.edges)
    tris = len(bm.faces)
    me = bpy.data.meshes.new("UTM_" + name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.get("Rock") or bpy.data.materials.new("Rock"))
    o = bpy.data.objects.new("UTM_" + name, me)
    sc.collection.objects.link(o)
    o["usage"] = "RockFireView"
    return o, tris, closed


specs = [(f"SP_StairEarth_Mid_{i:02d}", MID_W, 0, 3.1 * i) for i in range(1, 5)]
specs += [(f"SP_StairEarth_Left_{i:02d}", SIDE_W, -1, 17.0 + 5.3 * i) for i in range(1, 3)]
specs += [(f"SP_StairEarth_Right_{i:02d}", SIDE_W, 1, 41.0 + 4.7 * i) for i in range(1, 3)]
report = {}
for name, width, side, seed in specs:
    lod0 = build(name, width, side, seed)
    lod1 = lod0.copy()
    lod1.data = lod0.data.copy()
    lod1.name = lod1.data.name = name + "_LOD1"
    sc.collection.objects.link(lod1)
    bpy.ops.object.select_all(action='DESELECT')
    lod1.select_set(True)
    bpy.context.view_layer.objects.active = lod1
    m = lod1.modifiers.new("d", 'DECIMATE')
    m.ratio = 0.35
    bpy.ops.object.modifier_apply(modifier="d")
    col, ctris, closed = collider(name, width, side)
    bpy.ops.object.select_all(action='DESELECT')
    for o in (lod0, lod1, col):
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.export_scene.fbx(filepath=f"{dest}/Data/{name}.fbx", use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO', use_custom_props=True)
    report[name] = dict(width=width, tris=[len(lod0.data.polygons), len(lod1.data.polygons)], collider=ctris, collider_closed=closed)
    print("S", name, report[name], flush=True)
    for o in (lod0, lod1, col):
        bpy.data.objects.remove(o)
json.dump(report, open(dest + "/Data/SP_StairEarth_report.json", "w"), indent=1)
