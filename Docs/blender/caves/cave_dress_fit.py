"""Modular cave plan, batch dressing step 1: fit island variants onto the roof slots of ANY bare shell (the Hall_Lake search of 2026-12-19, generalised).
  blender --factory-startup -b --python-exit-code 1 --python cave_dress_fit.py -- <built shell fbx (<model>.fbx from cave_shell_build.py)> <slots.json> <out placements.json>
For every slot (cave_shell_slots.py) and every island (I1, I2, I3 from Assets/Tunnels/Cave/Islands) it tries yaw 0..355 in FIT_YAW_STEP degree steps, measures with rays how far the
island's pad (inner) and rim vertices sit below the roof, and keeps the yaw with the smallest lift (the lift raises the island until no vertex is below the roof: no visible
slit; the rest of the pad is buried in the rock). Then it assigns islands to slots: smallest lift first, a small penalty for using the same island again, so a room does not get one copy everywhere.
A slot whose best lift is above FIT_MAX_LIFT metres is left undressed.
Output placements.json: list of {slot, island, yaw_blender, lift, at:[x,y,z] (roof at the slot centre, Blender), rim_buried_max_cm, inner_buried_max_cm (how deep the pad/rim sits in the rock after the lift: 0 = touches, large = hidden but wasteful), tilt_deg}, the format of
cave_dressed_prefab.py. Environment: FIT_YAW_STEP 10, FIT_MAX_LIFT 0.12, FIT_SKIP_REPEAT 0.02 (penalty per earlier use of the same island)."""
import bpy, sys, json, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

E = os.environ.get
SHELL, SLOTS, OUT = sys.argv[sys.argv.index('--') + 1:][:3]
HERE = os.path.dirname(os.path.abspath(__file__))
ISL_DIR = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave', 'Islands'))
STEP = int(E('FIT_YAW_STEP', '10'))
MAXLIFT = float(E('FIT_MAX_LIFT', '0.12'))
REPEAT = float(E('FIT_SKIP_REPEAT', '0.02'))
slots = json.load(open(SLOTS))['slots']
bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path, want):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    return next(o for o in new if o.type == 'MESH' and o.name.endswith(want))


shell = load(SHELL, '_LOD0')
shell.data.calc_loop_triangles()
tree = BVHTree.FromPolygons([v.co.copy() for v in shell.data.vertices], [tuple(t.vertices) for t in shell.data.loop_triangles])
isl = {}
for k in ('I1', 'I2', 'I3'):
    o = load(os.path.join(ISL_DIR, 'TT_Island_%s.fbx' % k), '_LOD0')
    V = np.array([v.co[:] for v in o.data.vertices])
    cnt = {}
    for p in o.data.polygons:
        for a, b in p.edge_keys:
            cnt[(a, b)] = cnt.get((a, b), 0) + 1
    bd = np.array(sorted({i for e, c in cnt.items() if c == 1 for i in e}))
    inner = np.where((V[:, 2] > -0.06) & (np.hypot(V[:, 0], V[:, 1]) < 0.9))[0]
    isl[k] = (V, bd, inner)


def roof_z(x, y, z0):
    h = tree.ray_cast(Vector((x, y, z0 - 0.6)), Vector((0, 0, 1)), 3.0)
    return None if h[0] is None else h[0].z


cand = []
for s in slots:
    c = s['centre']
    cx, cy, cz = c['x'], c['y'], c['z']
    per = {}
    for k, (V, bd, inner) in isl.items():
        best = None
        for yaw in range(0, 360, STEP):
            r = math.radians(yaw)
            R = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])

            def gaps_of(idx, st):
                xy = V[idx, :2] @ R.T
                g = []
                for (x, y), z in zip(xy[::st], V[idx, 2][::st]):
                    zr = roof_z(cx + x, cy + y, cz + z)
                    if zr is not None:
                        g.append(zr - (cz + z))
                return np.array(g)
            gi, gr = gaps_of(inner, 2), gaps_of(bd, 2)
            if len(gi) < 20 or len(gr) < 20:
                continue
            lift = max(0.0, gi.max(), gr.max())
            sc = (lift, float(np.median(gi)))
            if best is None or sc < best[0]:
                best = (sc, yaw, gi, gr)
        if best:
            (lift, _), yaw, gi, gr = best
            per[k] = dict(yaw=yaw, lift=round(lift, 3), rim_buried_max_cm=round(float(lift - gr.min()) * 100, 1),
                          inner_buried_max_cm=round(float(lift - gi.min()) * 100, 1))
    cand.append((s, (cx, cy, cz), per))
    print(s['id'], {k: v['lift'] for k, v in per.items()}, flush=True)
used = {k: 0 for k in isl}
res = []
for s, (cx, cy, cz), per in sorted(cand, key=lambda t: min([v['lift'] for v in t[2].values()] or [9])):
    if not per:
        continue
    k = min(per, key=lambda q: per[q]['lift'] + REPEAT * used[q])
    if per[k]['lift'] > MAXLIFT:
        print('undressed', s['id'], per[k]['lift'])
        continue
    used[k] += 1
    p = per[k]
    res.append(dict(slot=s['id'], island=k, yaw_blender=p['yaw'], lift=p['lift'], at=[cx, cy, cz], rim_buried_max_cm=p['rim_buried_max_cm'],
                    inner_buried_max_cm=p['inner_buried_max_cm'], tilt_deg=s.get('tilt_deg')))
json.dump(res, open(OUT, 'w'), indent=1)
print('FIT DONE', len(res), 'of', len(slots), 'slots dressed', used)
