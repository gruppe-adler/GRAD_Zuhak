"""Finds the wall niches of the room models (a small level floor in the wall with a back, two sides and a top) and writes them into
room_deco_assets.json: [x, y, z, front x, front z, width, depth, height], (x, y, z) = middle of the niche floor, front = into the room.
blender -b --factory-startup --python-exit-code 1 --python room_deco_niches.py -- <rooms dir> <out json> [room ...]"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
argv = sys.argv[sys.argv.index('--') + 1:]
sys.argv = ['x', '--', argv[0], '', '0', 'NONE']
import room_deco_sim as S
from mathutils import Vector
UP = S.UP


def look(r, x, z, fy, out):
    for h in [.35 + .08 * i for i in range(21)]:
        e = Vector((x, fy + h, z))
        for k in range(180):
            a = k * math.pi / 90
            d = Vector((math.cos(a), 0, math.sin(a)))
            w, n = r.ray(e, e + d * 9)
            if w is None or n.dot(d) > -.5:
                continue
            f = S.flat(n)
            for back in (.07, .12, .18):
                o = measure(r, w, f, back, fy)
                if o:
                    out.append(o)
                    break


def measure(r, w, f, back, fy):
    q = w + f * back
    g, gn = r.ray(q, q - UP * .5)
    if g is None or gn.y < .6 or not .35 < g.y - fy < 1.75:
        return
    c, _ = r.ray(q, q + UP * 1.3)
    if c is None or c.y - g.y < .14:
        return
    side = UP.cross(f)
    m = Vector((q.x, g.y + .1, q.z))
    a1, _ = r.ray(m, m + side)
    a2, _ = r.ray(m, m - side)
    if a1 is None or a2 is None or not .16 < (a1 - a2).length < 1.5:
        return
    m = (a1 + a2) / 2
    b, _ = r.ray(m, m - f * .8)
    if b is None:
        return
    # the part of its floor that is level enough to stand on, from the back towards the room
    lo = hi = None
    last = None
    for i in range(1, 40):
        s = b + f * (i * .02)
        t, tn = r.ray(s + UP * .03, s - UP * .22)
        if t is None or tn.y < .8 or (last is not None and abs(t.y - last) > .02):
            if lo is not None:
                break
            continue
        lo = i * .02 if lo is None else lo
        hi, last = i * .02, t.y
    if lo is None or hi - lo < .07 or hi > .78:
        return
    mid = b + f * (lo + hi) / 2
    t, _ = r.ray(mid + UP * .05, mid - UP * .25)
    if t is None:
        return
    c, _ = r.ray(t + UP * .02, t + UP * 1.4)
    if c is None or c.y - t.y < .14:
        return
    return [mid.x, t.y, mid.z, f.x, f.z, (a1 - a2).length, hi - lo, c.y - t.y]

res, DOORS = {}, {}
for name in argv[2:] or list(S.D.ROOMS):
    r = S.Room(name, f'{argv[0]}/{name}/{name}.fbx')
    DOORS[name] = [[round(v, 3) for v in d] for d in r.doors]
    out = []
    pts = []
    for p in r.paths[:-len(r.doors)]:
        for a, b in zip(p, p[1:]):
            for t in (0, .5, 1):
                q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                if all(math.dist(q, o) > .9 for o in pts):
                    pts.append(q)
    for x, z in pts:
        g, n = r.ray(Vector((x, 1.2, z)), Vector((x, -1, z)))
        if g:
            look(r, x, z, g.y, out)
    # one entry per niche: the median sample of each cluster
    groups = []
    for o in out:
        for c in groups:
            if math.dist(o[:3], c[0][:3]) < .3:
                c.append(o)
                break
        else:
            groups.append([o])
    fin = []
    for c in sorted(groups, key=len, reverse=True):
        if len(c) < 3:
            continue
        m = sorted(c, key=lambda o: sum(math.dist(o[:3], u[:3]) for u in c))[0]
        if all(math.dist(m[:3], u[:3]) > .3 for u in fin):
            fin.append([round(v, 3) for v in m])
    res[name] = fin
    print('NICHE', name, len(pts), 'eyes', len(out), 'samples', fin)
json.dump(res, open(argv[1], 'w'))
json.dump(DOORS, open(argv[1] + '.doors', 'w'))
