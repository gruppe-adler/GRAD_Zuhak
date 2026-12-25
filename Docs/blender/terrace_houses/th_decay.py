"""How the terrace houses age: planned here once per house, used by the model (ch_build.decay), the surface (ch_surface.lived_in), the wood (ch_wood) and the prefab children (th_life.py).
Everything has a cause:
  breaks    parapet broken down in brick courses, bricks of it still lie on the roof      (x, y, along x or y, half width, height of its foot, depth)
  gouges    corners knocked and rounded off, step edges trodden away, splash holes        (x, y, z, rx, ry, rz)
  gullies   the run of every rain spout, eaten into the wall below it                     (x, z from, z to)
  coves     foot of the wall hollowed by splash water and salt                            (x0, x1, z, height)
  patches   holes smeared shut with new, darker mud                                       (x, z, rx, rz, face)     face 0 = front, 1 = back
  putlogs   square holes where the builders' scaffold stood                               (x, z, face)
  smokes    soot above the openings of a room with a hearth                               (x, y, z)
  grime     hands and shoulders beside the doors                                          (x, y, z)
  dung      dung cakes pressed on the wall to dry beside the stable, rings where some were taken off   (x, z, still there)
Layout space: z 0 = living floor."""
import math, random


def plan(k, H, W, T, R):
    q = random.Random(H['seed'] + 900); op = H['openings']; front = [o for o in op if o[2] == (0, -1) and o[1] < 0.5]
    free = lambda x, z, mx, mz: not any(abs(x - o[0]) < o[3] / 2 + mx and o[5] - mz < z < o[5] + o[4] + mz for o in front)
    H['spouts'] = H.get('spouts', []); br = []
    runs = [p for p in H['parapets'] if p[5] > 0.35 and max(p[1] - p[0], p[3] - p[2]) > 1.6]; q.shuffle(runs)
    for p in runs[:3 if W > 9 else 2]:
        ax = 0 if p[1] - p[0] > p[3] - p[2] else 1; a, b = (p[0], p[1]) if ax == 0 else (p[2], p[3]); w = q.uniform(0.35, 0.75)
        for _ in range(20):
            u = q.uniform(a + w * 0.4, b - w * 0.4)
            if ax or all(abs(u - s[0]) > w + 0.25 for s in H['spouts']): br.append(((u, (p[2] + p[3]) / 2) if ax == 0 else ((p[0] + p[1]) / 2, u)) + (ax, w, p[4], q.uniform(0.55, 0.85) * p[5])); break
    H['breaks'] = br
    H['gouges'] = [(x, 0.0, q.uniform(-R + 0.5, 1.8), q.uniform(0.13, 0.22), q.uniform(0.13, 0.22), q.uniform(0.25, 0.6)) for x in (0.0, W) for _ in range(2)]
    H['gullies'] = []
    for x, y, z in H['spouts']:
        zs = [o[5] + o[4] + 0.25 for o in front if abs(x - o[0]) < o[3] / 2 + 0.28 and o[5] < z]; e = max(zs) if zs else -R + 0.05      # ends over a lintel, else at the foot
        if z - e > 0.7: H['gullies'].append((x, z - 0.12, e))
        if not zs: H['gouges'].append((x, -0.02, -R + 0.05, 0.26, 0.13, 0.17))
    H['coves'] = []; x = 0.2
    while x < W - 0.6:
        w = q.uniform(0.7, 1.9)
        if free(min(x + w, W) - w / 2, -R + 0.3, w / 2 + 0.25, 0.2): H['coves'].append((x, min(x + w, W - 0.1), -R + q.uniform(0.06, 0.16), q.uniform(0.22, 0.42)))
        x += w + q.uniform(0.2, 0.9)
    pa = []
    for f, n in ((0, 5), (1, 4)):
        for _ in range(n):
            x, z, rx, rz = q.uniform(0.5, W - 0.5), q.uniform(-R + 0.5, R - 0.3), q.uniform(0.16, 0.48), q.uniform(0.14, 0.36)
            if f or free(x, z, rx + 0.05, rz + 0.05): pa.append((x, z, rx, rz, f))
    for o in front:                                              # the plaster round a frame is renewed most often
        if o[6] == 'door' and q.random() < 0.7: pa.append((o[0] + q.choice((-1, 1)) * (o[3] / 2 + 0.22), o[5] + q.uniform(0.5, 1.7), 0.26, 0.42, 0))
    H['patches'] = pa; H['putlogs'] = []
    for f in (0, 1):
        for z in (-R + 1.35, -0.35, 1.45):
            x = q.uniform(0.5, 1.1)
            while x < W - 0.3:
                if q.random() < 0.72 and (f or free(x, z, 0.15, 0.15)): H['putlogs'].append((x + q.uniform(-.06, .06), z + q.uniform(-.05, .05), f))
                x += q.uniform(1.25, 1.75)
    H['smokes'] = [(o[0], o[1], o[5] + o[4]) for o in op if o[2] == (0, -1) and o[5] > -1 and o[6] != 'pass' and any(math.hypot(o[0] - s[0], o[1] - s[1]) < 5.6 and abs(o[0] - s[0]) < 2.6 for s in H['soot'])]
    H['grime'] = [(o[0] + s * (o[3] / 2 + 0.12), o[1], o[5] + 1.1) for o in op if o[6] in ('door', 'gate') and o[2] == (0, -1) for s in (-1, 1)]
    H['dung'] = []; st = [o for o in front if o[5] < -1 and o[6] in ('door', 'gate')]
    if st:
        o = st[0]; side = 1 if o[0] < W / 2 else -1; x0 = o[0] + side * (o[3] / 2 + 0.55)
        for i in range(6):
            for j in range(3):
                x, z = x0 + side * i * 0.25 + q.uniform(-.03, .03), -R + 0.75 + j * 0.25 + q.uniform(-.03, .03)
                if 0.3 < x < W - 0.3 and free(x, z, 0.14, 0.14) and q.random() < 0.88: H['dung'].append((x, z, q.random() < 0.66))


def steps(H, ts, at, seed, n=7):
    """trodden edges and knocked corners of a stair"""
    q = random.Random(seed + 40); side = [r for r in H.get('ramps', []) if r[8] > ts[-1][7] + 0.3]; g = []      # a wall beside the steps: its own top edge is chipped, the steps only on the open side
    for t in q.sample(ts[1:], min(n, len(ts) - 1)):
        hi = min([t[6]] + [r[5] - 0.25 for r in side]); w = q.choice((t[5] + 0.03, hi - 0.03 if not side else hi - 0.2, q.uniform(t[5] + 0.3, hi - 0.3))); g.append((*at(t, t[3] + 0.01, w), t[7] + 0.01, q.uniform(0.11, 0.2), q.uniform(0.11, 0.2), q.uniform(0.05, 0.085)))
    for r in side:
        for _ in range(5): u = q.uniform(0.06, 0.94); a = r[3] + (r[4] - r[3]) * u; g.append((*at((r[0], r[1], r[2]), a, q.choice((r[5], r[6]))), r[7] + (r[8] - r[7]) * u + 0.02, q.uniform(0.14, 0.34), q.uniform(0.09, 0.15), q.uniform(0.08, 0.17)))
    H['gouges'] = H.get('gouges', []) + g
