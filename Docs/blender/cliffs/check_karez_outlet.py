"""Checks of K_Outlet in Cliff_Karez, put together as the prefab does (piece at the origin, cliff child by Karez.json):
1. inside the gallery no ray meets the cliff before the piece's own wall;
2. a crouching player (radius 0.32 m, 1.25 m tall) gets from 6 m outside to the socket against the COLLIDERS of both;
3. from the cave and outside no ray that enters the mouth meets the shell's outside, or slips through between rock and piece;
4. where the streambed strip ends in the open or in the rock.

  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/check_karez_outlet.py -- <K_Outlet.fbx> <Cliff_Karez.fbx> <Karez.json>
"""
import json, math, sys
import bmesh, bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

piece_fbx, cliff_fbx, info_p = sys.argv[sys.argv.index('--') + 1:][:3]
info = json.load(open(info_p))
L = 10.8            # karez_build.OUT_LEN
bpy.ops.wm.read_factory_settings(use_empty=True)
M = Matrix.Rotation(-math.radians(info['room_yaw_deg']), 4, 'Z') @ Matrix.Translation(-Vector(info['room_t']))


def load(path, mat=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    out = {}
    for o in bpy.data.objects:
        if o in before or o.type != 'MESH' or not (o.name.endswith('LOD0') or o.name.startswith('UTM_')):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform((mat or Matrix()) @ o.matrix_world)
        bm.faces.ensure_lookup_table()
        out['utm' if o.name.startswith('UTM_') else 'lod'] = (bm, BVHTree.FromBMesh(bm), [m.name.split('.')[0] for m in o.data.materials])
    return out


P, C = load(piece_fbx), load(cliff_fbx, M)
pb, pt, names = P['lod']
ct = C['lod'][1]
rng = np.random.default_rng(3)
dirs = [Vector(v).normalized() for v in rng.normal(size=(700, 3))]
res, ex = {}, []
n = 0
for y in (0.4, 1.2, 2.4, 3.6, 5.0, 6.5, 8.0, 9.5, 10.4):
    for z in (0.4, 1.1):
        o = Vector((0, y, z))
        for d in dirs:
            hp, hc = pt.ray_cast(o, d, 40), ct.ray_cast(o, d, 40)
            if hc[0] is None or (o + d * hc[3]).y < 0.2 or (o + d * hc[3]).y > L - 0.05:      # the rim itself / out at the open end
                continue
            if hp[0] is None or hc[3] < hp[3] - 0.001:
                n += 1
                ex.append(tuple(round(v, 2) for v in o + d * hc[3]))
res['rock_in_gallery'] = (n, ex[:5])

# 2. the walk: at every step the best sideways position that is free, no jump over 0.15 m from the one before
trees = [P['utm'][1], C['utm'][1]]


def ground(x, y):
    zs = [h[0].z for t in trees for h in [t.ray_cast(Vector((x, y, 0.9)), Vector((0, 0, -1)), 3)] if h[0] is not None]
    return max(zs) if zs else None


def free(x, y):
    g = ground(x, y)
    if g is None:
        g = 0.045 * y - 0.2          # outside the strip: the terrain
    r = 0.32
    for z in (g + r + 0.12, g + 0.7, g + 1.25 - r):          # 12 cm steps are climbed
        for t in trees:
            q = t.find_nearest(Vector((x, y, z)), r)
            if q[0] is not None:
                return None
    return g


walk, front = [], None
xs = np.arange(-1.6, 1.61, 0.05)
for y in np.arange(-6.0, L - 0.05, 0.1):
    ok = {round(float(x), 2): free(float(x), float(y)) for x in xs}
    ok = {x: g for x, g in ok.items() if g is not None}
    if front is not None:
        ok = {x: g for x, g in ok.items() if any(abs(x - f) <= 0.15 for f in front)}
    walk.append((round(float(y), 1), len(ok)))
    if not ok:
        break
    front = list(ok)
res['walk'] = 'reaches the socket' if walk[-1][1] and walk[-1][0] > L - 0.2 else 'BLOCKED at y %.1f' % walk[-1][0]
res['narrowest'] = min(walk, key=lambda w: w[1])

# 3. looking in
bad, leak, seen = [], [], 0
for o in [Vector((x, y, z)) for y in (-6, -4, -2.5, -1.5, -0.8) for x in (-0.6, 0, 0.6) for z in (0.5, 1.2, 1.7)]:
    if ct.find_nearest(o, 0.1)[0] is not None:
        continue
    for a in np.linspace(-1.15, 1.15, 24):
        for b in np.linspace(-0.3, 1.95, 24):
            d = (Vector((a, 0.05, b)) - o).normalized()
            hp, hc = pt.ray_cast(o, d, 60), ct.ray_cast(o, d, 60)
            if hp[0] is None or hp[0].y > L - 0.1:                      # out through the open socket: the next piece is there
                q = o + d * ((L - 0.1 - o.y) / d.y)
                if abs(q.x) < 0.75 and -0.1 < q.z < 1.9 and (hc[0] is None or hc[0].y > L - 0.1):
                    continue
            dp, dc = hp[3] if hp[0] else 1e9, hc[3] if hc[0] else 1e9
            if min(dp, dc) > 1e8:
                leak.append((tuple(o), (round(float(a), 2), round(float(b), 2))))
                continue
            seen += 1
            if dp < dc:
                f = pb.faces[hp[2]]
                if hp[1].dot(d) > 0.02 and names[f.material_index].startswith('TT_Earth') or names[f.material_index] == 'TT_Ground':
                    bad.append(tuple(round(v, 2) for v in hp[0]))
            elif (o + d * dc).y > 0.3:
                bad.append(('rock behind the rim', tuple(round(v, 2) for v in o + d * dc)))
res['mouth_rays'], res['shell_seen'], res['through_to_nothing'] = seen, (len(bad), bad[:6]), (len(leak), leak[:4])

# 4. strip against rock: how far its edges are buried (positive: under rock or terrain)
bed = [v.co for v in pb.verts if any(names[f.material_index] == 'TT_OutletBed' for f in v.link_faces)]
rows = []
for y in (-0.5, -1.0, -1.6, -2.2, -2.8, -3.4):
    row = [c for c in bed if abs(c.y - y) < 0.06]
    if row:
        e = [min(row, key=lambda c: c.x), max(row, key=lambda c: c.x)]
        gap = []
        for c, sx in zip(e, (-1, 1)):
            h = ct.ray_cast(Vector((0, y, c.z + 0.25)), Vector((sx, 0, 0)), 6)
            gap.append(round(abs(c.x) - h[3], 2) if h[0] is not None else 'open')
        rows.append((y, gap))
res['strip_into_wall'] = rows
print('CHECK', json.dumps(res, default=float))
