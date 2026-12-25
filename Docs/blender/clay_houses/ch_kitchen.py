"""Furnishes one kitchen per compound: a hearth of loose mudbricks at the soot stain with a pot on it, fuel, flour, water and dishes along the walls.
Everything is a prefab child (ch_write.py), nothing goes into the mesh. Floor and walls are found by ray on LOD0, walkways between the openings stay free.
  blender --factory-startup -b --python-exit-code 1 --python ch_kitchen.py      -> kitchens.json: {house: [[prefab, x, y, z, yaw, scale, name], ...]}
Frame: Blender metres, yaw clockwise from +Y as in the engine."""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
A = json.load(open(os.path.join(HERE, 'kitchen_props.json'))); ST = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build'); BR = ['Bamiyan_Chaikhana_Mudbrick_01', 'Bamiyan_Chaikhana_Mudbrick_01', 'Bamiyan_Chaikhana_Mudbrick_02']
CP, FO = 'Bamiyan_CookingPot_', 'Bamiyan_Food_'
# room, hearth (corner x, y, yaw it opens to), pot on it, what stands along the walls, what stands in the niche, sacks lean on walls
K = {'01': ('kitchen', (6.35, 2.20, 215), CP + 'Deg', ['Sack', 'Sack', 'fuel', 'table', FO + 'Prop_ButterChurn', 'Bucket1', CP + 'Kettle', 'Basket'], [FO + 'Prop_ClayCup', FO + 'Prop_Teapot']),
     '02': ('kitchen', (5.75, 2.40, 200), CP + 'Kettle', ['WoodPile', CP + 'Deg', 'Sack', 'board', 'Bucket2', FO + 'Yogurt_And_Lassi_Jars', 'Stool1', 'dung'], [FO + 'Prop_TeaCup', FO + 'Prop_ChutneyBowl', FO + 'Prop_ClayCup']),
     '03': ('tower', (5.05, -5.55, 340), CP + 'Deg', ['fuel', 'Sack', FO + 'Prop_ButterChurn', 'Basket', 'table', 'Bucket2', CP + 'Basin'], [FO + 'Prop_Teapot', FO + 'Prop_TeaCup']),
     '04': ('kitchen', (-7.65, 1.60, 145), CP + 'Deg', ['Basket', 'dung', 'Sack', 'Sack', 'Sack', 'Bucket1', 'board', CP + 'Kettle'], [FO + 'Prop_SweetsDish', FO + 'Prop_ClayCup']),
     '05': ('kitchen', (-6.00, 5.40, 140), CP + 'Kettle', ['WoodPile', CP + 'Basin', FO + 'Yogurt_And_Lassi_Jars', 'Sack', 'Bucket2', 'Stool2'], [FO + 'Prop_ClayCup', FO + 'Prop_TeaCup'])}
K = KITCHENS if ZO else K
fw = lambda yaw: np.array([math.sin(math.radians(yaw)), math.cos(math.radians(yaw))]); rt = lambda yaw: np.array([math.cos(math.radians(yaw)), -math.sin(math.radians(yaw))])
OUT = {}
for ID, (room, (hx, hy, hyaw), pot, things, shelf) in K.items():
    KEY, ID = ID, ID if ID in HOUSES else ID + '_Closed'; H = HOUSES[ID]; r = H['rooms'][room]; rs = np.random.RandomState(H['seed'] + 60); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(ST, PREFIX + ID, PREFIX + ID + '.fbx')); o = bpy.data.objects[PREFIX + ID + '_LOD0']; mw = o.matrix_world
    T = BVHTree.FromPolygons([mw @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons]); items, used = [], []

    def cast(p, d, m=9.0): h = T.ray_cast(Vector([float(x) for x in p]), Vector([float(x) for x in d]), m); return h[3] if h[0] is not None else None
    floor = lambda x, y, z=r[4] + 0.75: z - (cast((x, y, z), (0, 0, -1), 2) or 0.75)

    def put(n, x, y, z, yaw, s=1.0, lean=None): items.append([A[n]['prefab'], round(float(x), 3), round(float(y), 3), round(float(z), 3), round(float(yaw) % 360, 1), round(s * A[n].get('scale', 1), 3), n])
    # ways to walk: from opening to opening through the middle of the room
    ops = [(q[0], q[1]) for q in H['openings'] if q[6] != 'win' and -1 < q[5] < 2 and r[0] - 0.6 < q[0] < r[1] + 0.6 and r[2] - 0.6 < q[1] < r[3] + 0.6]; mid = ((r[0] + r[1]) / 2, (r[2] + r[3]) / 2); ways = [(np.array(p), np.array(mid)) for p in ops]

    def way_dist(p):
        d = 9.0
        for a, b in ways: t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); d = min(d, np.linalg.norm(p - a - t * (b - a)))
        return d
    # hearth: three walls of loose bricks, three courses
    f, q = fw(hyaw), rt(hyaw); c = np.array([hx, hy]); zf = min(floor(*(c + f * a + q * b)) for a in (-.2, .2) for b in (-.2, .2))
    for i in range(3):
        for s in (-1, 1): p = c + q * s * ((0.215 if pot.endswith('Deg') else 0.158) + rs.uniform(-.008, .008)) + f * (0.02 + rs.uniform(-.02, .02)); put(BR[0], *p, zf + 0.086 * i - 0.004, hyaw + 90 + rs.uniform(-6, 6))
        p = c - f * (0.205 + rs.uniform(-.008, .008)) + q * rs.uniform(-.03, .03); put(BR[i % 3 if ID in ('02', '05') else 0], *p, zf + 0.086 * i - 0.004, hyaw + rs.uniform(-5, 5))
    put(CP + 'Kindling', *(c + f * 0.05), zf, hyaw + rs.uniform(-40, 40), 0.70); put(pot, *(c + f * 0.02), zf + 0.086 * 3 - (0.02 if pot.endswith('Deg') else 0.0), hyaw + rs.uniform(-50, 50), 1.0 if pot.endswith('Deg') else 1.15); used.append((c, 0.46))
    for k in range(rs.randint(1, 3)):
        p = c + f * (0.42 + 0.12 * k) + q * rs.uniform(-.30, .30)
        if way_dist(p) > 0.55: put(BR[2], *p, floor(*p), rs.uniform(0, 360))      # a brick or two left over
    # along the walls: walk round the room and take the first free stretch
    def spot(depth, wide, kind):
        best = None
        for t in rs.permutation(90):
            side, u = divmod(int(t), 23); d = [(1, 0), (0, 1), (-1, 0), (0, -1)][min(side, 3)]; u = (u + 0.5) / 23; k = 0 if d[0] else 1; p = np.array(mid); p[1 - k] = r[2 * (1 - k)] + (r[2 * (1 - k) + 1] - r[2 * (1 - k)]) * u; n = np.array(d, float); sd = np.array([-n[1], n[0]])
            w = [cast((*(p + sd * e), r[4] + h_), (*n, 0)) for e in (-wide / 2, 0, wide / 2) for h_ in (0.12, 0.45)]
            if None in w or max(w) - min(w) > 0.16: continue
            c_ = p + n * (min(w) - depth / 2 - 0.02); R = max(depth, wide) / 2
            if way_dist(c_) < 0.42 + R * 0.8 or any(np.linalg.norm(c_ - a) < b + R * 0.93 for a, b in used): continue
            fl = [floor(*(c_ + n * a * depth * .4 + sd * b * wide * .4)) for a in (-1, 1) for b in (-1, 1)]
            if max(fl) - min(fl) > 0.05: continue
            sc = np.linalg.norm(c_ - c) * (1 if kind in ('fuel', 'dung', 'WoodPile') else -0.35 if kind == 'Sack' else 0.0) + rs.uniform(0, 0.8)
            if best is None or sc < best[0]: best = (sc, c_, n, sd, float(np.mean(fl)), R)
        if best: used.append((best[1], best[5]))
        return best
    missing = []
    for n in things:
        base = {'fuel': CP + 'Kindling', 'dung': CP + 'DungCake', 'table': 'Bamiyan_Chaikhana_LowTable', 'board': FO + 'Prop_ServingBoard'}.get(n, n); a = A[base]; s0 = a.get('scale', 1); wide, dep = (a['hi'][0] - a['lo'][0]) * s0, (a['hi'][2] - a['lo'][2]) * s0
        if n == 'dung': wide = dep = 0.42
        b = spot(dep, wide, n)
        if b is None: missing.append(n); continue
        _, p, nn, sd, z, _ = b; yaw = math.degrees(math.atan2(-nn[0], -nn[1])); off = np.array([(a['lo'][0] + a['hi'][0]) / 2, (a['lo'][2] + a['hi'][2]) / 2]) * s0
        if n == 'dung':                                          # flat cakes, stacked as they dried
            for k in range(rs.randint(7, 11)): j = k // 3; e = [(-.1, -.09), (.11, -.07), (0, .10)][k % 3]; pp = p + sd * (e[0] + rs.uniform(-.02, .02)) + nn * (e[1] + rs.uniform(-.02, .02)); put(base, *pp, z + 0.036 * j, rs.uniform(0, 360))
            continue
        y2 = yaw + (rs.uniform(-7, 7) if n in ('table', 'board', 'Sack') else rs.uniform(-25, 25)); pp = p - rt(y2) * off[0] - fw(y2) * off[1]; put(base, *pp, z + (0.06 * s0 if n == 'Sack' else 0) - 0.004, y2)
        top = z + a['hi'][1] * s0 - 0.004
        if n == 'table': put(FO + 'Naan_Stack', *(p + sd * 0.09), top, y2 + rs.uniform(-20, 20)); put(FO + 'Prop_TeaCup', *(p - sd * 0.24 - nn * 0.10), top, rs.uniform(0, 360)); put(FO + 'Prop_ChutneyBowl', *(p - sd * 0.25 + nn * 0.08), top, rs.uniform(0, 360))
        if n == 'board': put(FO + 'Naan_Stack', *(p + sd * 0.04), top, y2 + rs.uniform(-15, 15), 0.9)
        if n.endswith('Basin'): put(CP + 'Spoon', *p, top - 0.025, rs.uniform(0, 360), 0.8)
        if n == 'Basket': put(FO + 'Melons_And_Pomegranates', *p, z + a['hi'][1] * s0 * 0.45, rs.uniform(0, 360), 0.55)
    nic = [q for q in H['niches'] if q[3] > 0 and q[3] < 2 and r[0] - 0.1 <= q[0] <= r[1] + 0.1 and r[2] - 0.1 <= q[1] <= r[3] + 0.1]
    for m, (x, y, d, z, w, h, dep) in enumerate(nic[:2]):
        for k, n in enumerate(shelf if m == 0 else shelf[:1]):
            u = (k + 0.5) / len(shelf if m == 0 else shelf[:1]) - 0.5; p = np.array([x + d[0] * dep * 0.45, y + d[1] * dep * 0.45]) + np.array([-d[1], d[0]]) * u * w * 0.72; h_ = cast((*p, z + 0.25), (0, 0, -1), 0.6)
            if h_ is not None: put(n, *p, z + 0.25 - h_, math.degrees(math.atan2(-d[0], -d[1])) + rs.uniform(-60, 60))
    OUT[KEY] = items; ds = sorted((round(float(way_dist(np.array(i[1:3]))), 2), i[6]) for i in items); print('KITCHEN', ID, room, len(items), 'props; no room for', missing, '; nearest to a walkway', ds[:2], 'floor under them', round(min(i[3] for i in items), 3))
json.dump(OUT, open(os.path.join(HERE, *(('..', 'terrace_houses') if ZO else ()), 'kitchens.json'), 'w'), indent=0)
