"""Crawl entry put together as the prefab does (tunnel at the origin, passage +y, cliff by Prone.json): what is seen from outside and from the first metres,
and whether the crawl size stays free.
  blender -b --factory-startup --python-exit-code 1 -P check_entry_cliff.py -- <tunnel fbx> <cliff fbx> <Prone.json> [tunnel start, default 0]"""
import json, math, random, sys
import bpy
from mathutils import Vector as V, Matrix as M
from mathutils.bvhtree import BVHTree
tun, cli, info_p, *rest = sys.argv[sys.argv.index('--') + 1:]
START = float(rest[0]) if rest else 0.0
HW, H = {'Walk': (0.80, 2.20), 'Crouch': (0.70, 1.64)}.get(info_p.replace('\\', '/').split('/')[-1][:-5], (0.60, 0.965))
info = json.load(open(info_p))
dx, dy = info['heading']
C = M.Rotation(math.radians(90) - math.atan2(dy, dx), 4, 'Z') @ M.Translation(-V(info['mouth']))


def load(path, X, collider=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    o = next(o for o in bpy.data.objects if o.type == 'MESH' and (o.name.startswith('U') if collider else o.name.endswith('LOD0')))
    o.data.calc_loop_triangles()
    return BVHTree.FromPolygons([X @ o.matrix_world @ v.co for v in o.data.vertices], [tuple(t.vertices) for t in o.data.loop_triangles])


def first(ts, p, d):
    r = [(h[3], i, h[0], h[1]) for i, t in enumerate(ts) for h in [t.ray_cast(p, d, 60)] if h[0] is not None]
    return min(r, key=lambda x: x[0]) if r else None


UPS = [V((0, 0, 1)), V((.35, .1, 1)).normalized(), V((-.2, .33, 1)).normalized()]


def crossings(t, p, d):
    n = 0
    while n < 30:
        h = t.ray_cast(p, d, 60)
        if h[0] is None:
            break
        n += 1
        p = h[0] + d * 0.003
    return n


T = [load(cli, C), load(tun, M())]
rnd = random.Random(4)
for tag, y0, y1, xs, z0, z1 in (('outside', -6.0, -2.0, 2.5, 0.4, 1.8), ('mouth', -1.5, 1.5, 0.4, 0.15, 0.7), ('looking back out', 2.3, 4.0, 0.3, 0.2, 0.6)):
    n = dict(rays=0, cliff=0, tunnel_inside=0, tunnel_front_edge=0, back_face=0, gap=0, open_air=0)
    where = []
    tries = 0
    while n['rays'] < 5000 and tries < 60000:
        tries += 1
        y = rnd.uniform(y0, y1)
        fl = first(T, V((0, y, 0.3)), V((0, 0, -1)))
        base = fl[2].z if tag == 'looking back out' and fl else 0
        p = V((rnd.uniform(-xs, xs), y, base + rnd.uniform(z0, z1)))
        q = T[0].find_nearest(p)
        w = T[1].find_nearest(p)
        if (p - q[0]).dot(q[1]) < 0.03 or (w[3] < 0.5 and (p - w[0]).dot(w[1]) < 0.02):
            continue
        if sum(crossings(T[0], p, u) % 2 for u in UPS) >= 2:          # the start lies in the rock
            continue
        aim = V((rnd.uniform(-0.8, 0.8), rnd.uniform(1.0, 3.0), rnd.uniform(-0.4, 1.1))) if tag != 'looking back out' else V((rnd.uniform(-0.8, 0.8), rnd.uniform(0.5, 2.2), rnd.uniform(-0.3, 1.1)))
        d = (aim - p).normalized()
        n['rays'] += 1
        h = first(T, p, d)
        if h is None or h[2].z < -1.6 and h[2].y < 0:
            n['open_air'] += 1
            # inside the rock part nothing may be open sideways, only straight out of the mouth
            if tag == 'mouth' and d.y > 0:
                n['gap'] += 1
                where.append(('gap', [round(x, 2) for x in p], [round(x, 2) for x in d]))
            continue
        if h[3].dot(d) > 0:
            n['back_face'] += 1
            where.append(('back', 'cliff' if h[1] == 0 else 'tunnel', [round(x, 2) for x in h[2]]))
        elif h[1] == 0:
            n['cliff'] += 1
        elif h[2].y < START + 0.02 and h[3].y < -0.5 or (h[2] - V((0, h[2].y, H / 2))).dot(h[3]) > 0.2 and h[2].y < START + 1:
            n['tunnel_front_edge'] += 1
            where.append(('edge', [round(x, 2) for x in h[2]]))
        else:
            n['tunnel_inside'] += 1
    print('ENTRY', tag, n, where[:6])
# free size with the colliders, every 10 cm down to where the tunnel mesh has taken over
K = [load(cli, C, True), load(tun, M(), True)]
mid = lambda y: 0.4 - max(y - 1.4, 0) * 0.38          # a height that stays inside the sloping passage
worst = [9, 0, 9, 0]
line = []
for i in range(0, 36):
    y = i * 0.1
    f = [first(K, V((x, y, mid(y))), V((0, 0, -1))) for x in (-0.3, 0, 0.3)]
    u = [first(K, V((x, y, mid(y))), V((0, 0, 1))) for x in (-0.3, 0, 0.3)]
    if any(a is None for a in f + u):
        continue
    hh = min(a[0] + b[0] for a, b in zip(f, u))
    fz = max(a[2].z for a in f)
    s = [min((first(K, V((0, y, fz + k)), V((sg, 0, 0))) or (9,))[0] for k in (0.25, 0.45, 0.65)) for sg in (-1, 1)]
    if hh < worst[0]:
        worst[0:2] = [hh, y]
    if sum(s) < worst[2]:
        worst[2:4] = [sum(s), y]
    if i % 4 == 0:
        line.append('%.1f:%.2f/%.2f floor %.2f' % (y, sum(s), hh, fz))
print('ENTRY free height %.2f at y %.1f, width %.2f at y %.1f |' % tuple(worst), ' '.join(line))
