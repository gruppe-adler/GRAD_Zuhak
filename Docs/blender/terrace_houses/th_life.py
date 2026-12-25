"""Small finds round the terrace houses, all prefab children (th_write.py), nothing in the mesh: bricks fallen from broken parapets, dung cakes drying on the wall, firewood, fuel, sacks.
Where they lie is found by ray on the built LOD0; doors, passages and the path over the roof stay free.
  blender --factory-startup -b --python-exit-code 1 --python th_life.py -- A_Closed,B_Closed     -> life.json: {house: [[prefab, x, y, z, yaw, pitch, scale, where], ...]}
where: 'all'; 'low' only the front row (yard before the stable); 'up' only the upper rows (the roof in front is the yard)"""
import bpy, json, math, os, random, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
os.environ['CH_SET'] = 'terrace'; HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from th_layout import *
from th_layout import WIDTH, T
A = json.load(open(os.path.join(HERE, '..', 'clay_houses', 'kitchen_props.json'))); ST = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build'); OUTF = os.path.join(HERE, 'life.json')
BR = ['Bamiyan_Chaikhana_Mudbrick_01', 'Bamiyan_Chaikhana_Mudbrick_02', 'Bamiyan_Chaikhana_Mudbrick_02']; DUNG, KIND = 'Bamiyan_CookingPot_DungCake', 'Bamiyan_CookingPot_Kindling'; OUT = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
for ID in sys.argv[sys.argv.index('--') + 1].split(','):
    H, W = HOUSES[ID], WIDTH[ID]; N = PREFIX + ID; q = random.Random(H['seed'] + 77); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(ST, N, N + '.fbx')); o = bpy.data.objects[N + '_LOD0']; mw = o.matrix_world
    tr = BVHTree.FromPolygons([mw @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons]); items, used = [], []
    ops = [(p[0], p[1], p[5]) for p in H['openings'] if p[6] != 'win']; stairs = [(s['start'][0] + s['dir'][0] * s['run'] * i, s['start'][1] + s['dir'][1] * s['run'] * i, s['z']) for s in H['stairs'] for i in range(-3, s['n'] + 3, 2)]

    def put(n, x, y, z, yaw=0, pitch=0, s=1.0, where='all', r=0.15): items.append([A[n]['prefab'], round(x, 3), round(y, 3), round(z, 3), round(yaw % 360, 1), pitch, round(s * A[n].get('scale', 1), 3), where]); used.append((x, y, z, r))

    def floor(x, y, z, r):                                       # level ground for the whole foot, or None
        h = [tr.ray_cast(Vector((x + a, y + b, z + 0.7)), Vector((0, 0, -1)), 1.4) for a, b in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r))]
        if any(k[0] is None or k[1].z < 0.8 for k in h): return None
        zz = [k[0].z for k in h]; return min(zz) if max(zz) - min(zz) < 0.07 else None

    def free(x, y, z, r, way=0.75): return all(math.hypot(x - a, y - b) > r + way for a, b, c in ops + stairs if abs(c - z) < 1.0) and all(math.hypot(x - a, y - b) > r + e for a, b, c, e in used if abs(c - z) < 0.8)

    for x, y, a, w, z, dep in H['breaks']:                       # what fell on the inside is still there
        inx, iny = (0, 1) if a == 0 else ((1, 0) if x < W / 2 else (-1, 0))
        for i in range(q.randint(4, 7)):
            for _ in range(12):
                u, v = q.uniform(-w, w), 0.26 + abs(q.gauss(0, 0.28)); px, py = (x + u, y + v * iny) if a == 0 else (x + inx * v, y + u); f = floor(px, py, z, 0.07) if (py < GAP - 0.2 or v < 0.5) else None
                if f is not None and free(px, py, f, 0.03, 0.5): put(BR[q.randint(0, 2)], px, py, f - q.uniform(0.0, 0.012), q.uniform(0, 360), q.choice((0, 0, 4, -6)), q.uniform(0.7, 1.0), r=0.09); break
    for x, z, there in H['dung']:                                # pressed on the wall wet, taken off when dry
        h = tr.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)), 1.4)
        if there and h[0] is not None and h[1].y < -0.93: items.append([A[DUNG]['prefab'], round(x, 3), round(h[0].y + 0.004, 3), round(z, 3), 0, -90, round(q.uniform(0.85, 1.1), 2), 'low'])

    def group(names, rect, z, where, tries=60):                  # along a wall
        for n in names:
            a = A[n]; s0 = a.get('scale', 1); r = max(a['hi'][0] - a['lo'][0], a['hi'][2] - a['lo'][2]) * s0 / 2
            for _ in range(tries):
                x, y = q.uniform(rect[0], rect[1]), q.uniform(rect[2], rect[3]); f = floor(x, y, z, r * 0.8) if where == 'all' else z
                if f is None or not free(x, y, f, r): continue
                hit = [tr.ray_cast(Vector((x, y, f + 0.25)), Vector((math.cos(k * .7854), math.sin(k * .7854), 0)), r + 0.06)[0] for k in range(8)]; near = [tr.ray_cast(Vector((x, y, f + 0.25)), Vector((math.cos(k * .7854), math.sin(k * .7854), 0)), r + 0.40)[0] for k in range(8)]
                if any(k is not None for k in hit) or all(k is None for k in near): continue
                put(n, x, y, f + (0.06 * s0 if n == 'Sack' else 0) - 0.004, q.uniform(0, 360), 0, 1.0, where, r); break
    fr = [p for p in H['parapets'] if p[5] > 0.35 and p[2] == 0]
    if fr: group([KIND, 'WoodPile', 'WoodPile'], (fr[0][0] + 0.4, fr[0][1] - 0.4, 0.5, 2.0), fr[0][4], 'all')                      # firewood keeps dry on the roof
    st = [r for r in H['rooms'].values() if r[6] == 'stable'][-1]; group(['Sack', 'Sack', 'Basket', 'WoodPile', KIND], (st[0] + 0.25, st[1] - 0.25, st[2] + 0.25, st[3] - 0.25), st[4], 'all')
    group(['WoodPile', KIND, 'Bucket1'], (0.4, W - 0.4, -0.75, -0.2), -R, 'low'); group(['WoodPile', 'Bucket1'], (0.4, W - 0.4, -0.7, -0.2), 0.0, 'up')
    for x, y, z, rx, ry, rz in H['gouges']:                      # crumbs under a knocked-off corner
        if z < -1 and y == 0 and 0 < abs(x - W / 2) and free(min(max(x, 0.25), W - 0.25), -0.2, -R, 0.05): put(BR[1], min(max(x, 0.25), W - 0.25), -0.2, -R - 0.01, q.uniform(0, 360), 0, 0.6, 'low', 0.08)
    OUT[ID.split('_')[0]] = items; print('LIFE', ID, len(items), {k: sum(i[7] == k for i in items) for k in ('all', 'low', 'up')}, {n: sum(i[0] == A[n]['prefab'] for i in items) for n in (BR[0], BR[1], DUNG, 'WoodPile', KIND, 'Sack', 'Basket', 'Bucket1')})
json.dump(OUT, open(OUTF, 'w'), indent=0)
