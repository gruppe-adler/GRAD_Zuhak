"""Can a player get from outlet to outlet on the built collider?  blender --factory-startup -b --python-exit-code 1 --python cave_walk_check.py -- <built fbx> <shellgen.json>
Floor nodes on a 0.25 m grid (upward face, >= 1.6 m clear above); two nodes link when they are <= 0.75 m apart and the height difference is at most STEP
with nothing solid between them at the higher level + 0.3 m.
WALK_RADIUS (default 0.3) = player radius: a node is dropped when rock is closer than that at 0.8 / 1.3 m above its floor (0 = width ignored, too lenient). Prints for a climb limit of 1.6 m which outlets reach which, and the limit each pair needs."""
import bpy, sys, json, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from collections import deque

fbx, info = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
col = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('UTM_'))
me = col.data
me.calc_loop_triangles()
mw = col.matrix_world
tree = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles])
vs = np.array([tuple(mw @ v.co) for v in me.vertices])
CELL = 0.25
RADIUS = float(os.environ.get('WALK_RADIUS', '0.3'))
AROUND = [Vector((math.cos(a * math.pi / 4), math.sin(a * math.pi / 4), 0.0)) for a in range(8)]


def wide_enough(p):
    return not RADIUS or all(tree.ray_cast(p + Vector((0, 0, h)), d, RADIUS)[0] is None for h in (0.8, 1.3) for d in AROUND)


x0, y0 = vs[:, 0].min(), vs[:, 1].min()
nx, ny = int((vs[:, 0].max() - x0) / CELL) + 1, int((vs[:, 1].max() - y0) / CELL) + 1
nodes = {}
for i in range(nx):
    for j in range(ny):
        x, y = x0 + i * CELL, y0 + j * CELL
        z = vs[:, 2].max() + 1.0
        while True:
            loc, nor, idx, dist = tree.ray_cast(Vector((x, y, z)), Vector((0, 0, -1)))
            if loc is None:
                break
            if abs(nor.z) > 0.64:                                             # floor or ceiling, up to 50 degrees
                up = tree.ray_cast(loc + Vector((0, 0, 0.05)), Vector((0, 0, 1)))
                down = tree.ray_cast(loc + Vector((0, 0, 0.05)), Vector((0, 0, -1)))
                # air above: the ray up must reach a ceiling (inside the rock shell the next hit is within the rind)
                if up[0] is not None and up[3] >= 1.6 and nor.z > 0 and wide_enough(loc):
                    nodes.setdefault((i, j), []).append(loc.z)
            z = loc.z - 0.02
info = json.load(open(info))
socks = [Vector(s['loc']) for s in info['socket_empties']]


def nearest(p):
    best, key = 1e9, None
    for (i, j), zs in nodes.items():
        d = math.hypot(x0 + i * CELL - p.x, y0 + j * CELL - p.y)
        if d > 4.0:
            continue
        for k, z in enumerate(zs):
            if abs(z - (p.z - 1.0)) < 0.8 and d < best:
                best, key = d, (i, j, k)
    return key, best


starts = [nearest(p) for p in socks]


def clear(a, za, b, zb):
    h = max(za, zb) + 0.45
    pa = Vector((x0 + a[0] * CELL, y0 + a[1] * CELL, h))
    pb = Vector((x0 + b[0] * CELL, y0 + b[1] * CELL, h))
    d = pb - pa
    return tree.ray_cast(pa, d.normalized(), d.length)[0] is None


def flood(src, step):
    seen = {src}
    q = deque([src])
    while q:
        i, j, k = q.popleft()
        z = nodes[(i, j)][k]
        for di in range(-3, 4):
            for dj in range(-3, 4):
                if not (di or dj) or di * di + dj * dj > 9:
                    continue
                c = (i + di, j + dj)
                for k2, z2 in enumerate(nodes.get(c, ())):
                    n = (c[0], c[1], k2)
                    if n in seen or abs(z2 - z) > step:
                        continue
                    if not clear((i, j), z, c, z2):
                        continue
                    seen.add(n)
                    q.append(n)
    return seen


print('RESULT player radius', RADIUS)
print('RESULT floor nodes', sum(len(v) for v in nodes.values()))
for a, (ka, da) in enumerate(starts):
    print('RESULT outlet %d floor z %.2f, start %s' % (a + 1, socks[a].z - 1.0, 'ok (%.2f m off)' % da if ka else 'NOT FOUND'))
reach = {}
for step in (0.6, 1.0, 1.6, 2.0, 2.5, 3.0, 4.0):
    for a, (ka, _) in enumerate(starts):
        if ka is None:
            continue
        s = flood(ka, step)
        for b, (kb, _) in enumerate(starts):
            if b > a and kb is not None and kb in s and (a, b) not in reach:
                reach[(a, b)] = step
    if step == 1.6:
        for a, (ka, _) in enumerate(starts):
            if ka:
                s = flood(ka, 1.6)
                zs = [nodes[(i, j)][k] for i, j, k in s]
                print('RESULT from outlet %d at 1.6 m: %d nodes, heights %.2f..%.2f' % (a + 1, len(s), min(zs), max(zs)))
for a in range(len(starts)):
    for b in range(a + 1, len(starts)):
        print('RESULT pair %d-%d needs step <= %s' % (a + 1, b + 1, reach.get((a, b), 'NOT connected (not even 4.0)')))

# where is it blocked: the closest node pairs between the 1.6 m component of outlet 1 and the component of the other outlets
comp = {a: flood(k, 1.6) for a, (k, _) in enumerate(starts) if k}
A = comp[0]
B = next((c for a, c in comp.items() if a and starts[0][0] not in c), None)
if B:
    def xyz(n):
        return (x0 + n[0] * CELL, y0 + n[1] * CELL, nodes[(n[0], n[1])][n[2]])
    for label, C in (('outlet1 side', A), ('other side', B)):
        p = np.array([xyz(n) for n in C])
        print('RESULT %s x %.1f..%.1f y %.1f..%.1f z %.2f..%.2f' % (label, p[:, 0].min(), p[:, 0].max(), p[:, 1].min(), p[:, 1].max(), p[:, 2].min(), p[:, 2].max()))
    pa, pb = np.array([xyz(n) for n in A]), np.array([xyz(n) for n in B])
    best = []
    for p in pa:
        d = np.hypot(pb[:, 0] - p[0], pb[:, 1] - p[1])
        ok = d < 1.6
        if ok.any():
            dz = np.abs(pb[ok, 2] - p[2])
            i = dz.argmin()
            best.append((dz[i], p, pb[ok][i]))
    best.sort(key=lambda t: t[0])
    shown = []
    for dz, p, q in best:
        if all(np.hypot(*(p[:2] - s[:2])) > 2.0 for s in shown):
            shown.append(p)
            print('RESULT gap dz %.2f at (%.1f, %.1f, %.2f) -> (%.1f, %.1f, %.2f)' % (dz, p[0], p[1], p[2], q[0], q[1], q[2]))
        if len(shown) >= 5:
            break

# standing points a player can reach (for cave_ray_check.py)
if len(sys.argv[sys.argv.index('--') + 1:]) > 2:
    json.dump([[x0 + i * CELL, y0 + j * CELL, nodes[(i, j)][k]] for i, j, k in comp[0]], open(sys.argv[sys.argv.index('--') + 3], 'w'))
