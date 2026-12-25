"""Wood and matting of the compounds: poplar poles as they grew. Ends that stand in the open are modelled: cut on a slant with an axe, the rim
worn round, split along the grain by the sun, with scanned end grain (ch_woodend.py).
Used by ch_parts.py in a full build; alone it swaps only the wood in a finished FBX, the clay and its UVs stay as they are (checked):
  blender --factory-startup -b --python-exit-code 1 --python ch_wood.py -- <id>"""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'rooms_rework')]
from ch_layout import *
from rq_noise import gn
CORNER = 0.996; SLOTS = ['ClayCompound_Wood', 'ClayCompound_Mat', 'ClayCompound_WoodEnd', 'ClayCompound_Slab', 'ClayCompound_Rope']      # material numbers 4 to 8


class Wood:
    def __init__(s, seed): s.v, s.f, s.uv, s.m, s.t, s.ends = [], [], [], [], [], []; s.r = np.random.RandomState(seed + 4242)

    def tri(s, ids, uv, m, tag): s.f.append(ids); s.uv.append(uv); s.m.append(m); s.t.append(tag)

    def pole(s, p0, p1, r0, r1, sides=8, segs=5, bend=0.02, tag='beam', flat=1.0, open_=(False, False)):
        """open_: which end is seen in the open"""
        rs = s.r; p0, p1 = np.array(p0, float), np.array(p1, float); d = p1 - p0; L = np.linalg.norm(d); d /= L
        a = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a)
        ph, ph2, tw = rs.uniform(0, 6.28, 3); u0, v0 = rs.uniform(0, 4, 2); lob = rs.uniform(-0.12, 0.12, 3); segs = max(1, int(segs * 0.5 + 0.5)); T = list(np.linspace(0, 1, segs + 1));      # few rings: checks, knots and axe facets are in the relief map (ch_ceiling.py)
        chk = []; ends = {}
        an = [6.28318 * k / sides for k in range(sides)]
        for e in (0, 1):
            if not open_[e]: continue
            for q in range(rs.choice([1, 2, 2, 3])):             # splits: angle, depth, reach
                k = rs.randint(sides); th = 6.28318 * (k + 0.5) / sides
                if all(min(abs(th - c[1]), 6.283 - abs(th - c[1])) > 0.5 for c in chk): chk.append((e, th, rs.uniform(0.30, 0.62), rs.uniform(0.12, 0.34) / L, rs.uniform(0.028, 0.055)))
            ends[e] = (rs.uniform(-0.30, 0.30, 2), rs.uniform(0, 6.28), rs.rand() < 0.35, rs.randint(4), rs.uniform(0, 6.28)); T += [abs(e - x / L) for x in (0.010, 0.05, 0.13, 0.25)]
        for c in chk: an += [c[1] - c[4], c[1], c[1] + c[4]]
        an = np.array(sorted(an)); T = np.array(sorted(T)); T = T[np.r_[True, np.diff(T) * L > 0.008]] if len(T) else T; T[-1] = 1.0; n = len(an); base = len(s.v); rim = {}
        wob = {e: rs.uniform(0.93, 1.03, n) for e in ends}; chip = {e: rs.uniform(-0.004, 0.003, n) for e in ends}      # splintered here and there
        for e in ends: s.ends.append([round(float(x), 3) for x in (*(p1 if e else p0), *(d if e else -d), r1 if e else r0)])

        def split(th, t):                                        # share of the radius the wood is open here
            o = 0.0
            for e, tc, dp, ln, w in chk:
                if abs(th - tc) < 1e-6: o = max(o, dp * max(0.0, 1 - abs(t - e) / ln) ** 0.6)
            return o
        for i, t in enumerate(T):
            c = p0 + d * L * t + a * bend * L * 0.35 * (math.sin(3.1 * t + ph) - math.sin(ph) * (1 - t) - math.sin(3.1 + ph) * t) + b * bend * L * 0.25 * (math.sin(4.3 * t + ph2) - math.sin(ph2) * (1 - t) - math.sin(4.3 + ph2) * t)
            r = (r0 + (r1 - r0) * t) * (1 + 0.07 * math.sin(7 * t + tw)); e = 0 if i == 0 else 1 if i == len(T) - 1 else None
            if e is not None and e in ends: r *= 0.91              # worn rim
            if e is not None: rim[e] = (c, r)
            for k, th in enumerate(an):
                g = th + tw; rr = r * (1 + lob[0] * math.cos(2 * g) + lob[1] * math.cos(3 * g + 1)) * (1 - split(th, t)) * (wob[e][k] if e in wob else 1); x, y = math.cos(g) * rr, math.sin(g) * rr * flat; p = c + a * x + b * y
                near = min([(abs(t - k) * L, k) for k in ends] or [(9, 0)]); w = max(0.0, 1 - near[0] / 0.12)      # the slant of the cut runs out along the first hand's breadth
                if w: p = p + d * (s.slant(ends[near[1]], x, y, r) + (chip[e][k] if e in chip else 0)) * w * (1 if near[1] else -1)
                s.v.append(p)
        circ = 6.28 * (r0 + r1) / 2 / 0.8; U = lambda i, k: (u0 + circ * (an[k % n] / 6.28318 + (k // n)), v0 + L / 0.8 * T[i]); I = lambda i, k: base + i * n + k % n
        for i in range(len(T) - 1):
            for k in range(n):
                q = [(i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)]
                for tr in ((q[0], q[1], q[2]), (q[0], q[2], q[3])): s.tri(tuple(I(*x) for x in tr), tuple(U(*x) for x in tr), 4, tag)
        for e in (0, 1):
            i = 0 if e == 0 else len(T) - 1; c, r = rim[e]; sg = 1 if e else -1
            if e not in ends:                                    # buried in the wall
                uv = [(u0 + r * math.cos(x) / 0.8, v0 + r * math.sin(x) / 0.8) for x in an]
                for k in range(1, n - 1): j = (0, k + 1, k) if e == 0 else (0, k, k + 1); s.tri(tuple(I(i, x) for x in j), tuple(uv[x] for x in j), 4, tag)
                continue
            _, _, _, cell, ro = ends[e]; ce = np.array([(cell % 2 + 0.5) / 2, (cell // 2 + 0.5) / 2]); cap = []; per = 0.0
            for f in (1.0, 0.52):                               # the face has its own corners: a hard edge and its own texture
                row = []
                for k, th in enumerate(an):
                    q = np.array(s.v[I(i, k)]) if f == 1.0 else None; g = th + tw; sp = split(th, float(e)); rr = r * (1 + lob[0] * math.cos(2 * g) + lob[1] * math.cos(3 * g + 1)) * f; x, y = math.cos(g) * rr, math.sin(g) * rr * flat
                    if f < 1: q = c + a * x + b * y + d * sg * (s.slant(ends[e], x, y, r) + rs.uniform(-0.0015, 0.0015) - (0.034 * sp if sp else 0.0))
                    ruv = 0.225 * f * (1 - sp * (f == 1.0)); row.append((len(s.v), ce + ruv * np.array([math.cos(g * sg + ro), math.sin(g * sg + ro)]))); s.v.append(q)
                cap.append(row)
            m = len(s.v); s.v.append(c + d * sg * (s.slant(ends[e], 0, 0, r) - 0.002))
            for k in range(n):
                k2 = (k + 1) % n; A, B, C, D = cap[0][k], cap[0][k2], cap[1][k2], cap[1][k]
                for tr in ((A, B, C), (A, C, D), (D, C, (m, ce))): tr = tr if e else tr[::-1]; s.tri(tuple(x[0] for x in tr), tuple(tuple(x[1]) for x in tr), 6, tag)

    def cord(s, P, r, closed=False, sides=5):
        """a piece of rope along the points P: three strands, one turn of the texture's 8 strands every 7 cm"""
        P = np.array(P, float); n = len(P); base = len(s.v); t = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        a = np.cross(t[0], [0.3, 0.2, 1.0]); a /= np.linalg.norm(a); le = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; o = s.r.uniform(0, 1, 2); A = []
        for i in range(n): a = a - t[i] * (a @ t[i]); a /= np.linalg.norm(a); A.append(a)
        turn = 0.0
        if closed: q = A[-1] - t[0] * (A[-1] @ t[0]); turn = math.atan2(np.cross(A[0], q) @ t[0], A[0] @ q)      # a closed ring must meet itself again
        for i in range(n):
            g = -turn * i / max(n - 1, 1); u, w = A[i], np.cross(t[i], A[i])
            for k in range(sides): x = g + 6.28318 * k / sides; s.v.append(P[i] + (u * math.cos(x) + w * math.sin(x)) * r)
        per = le[-1] + (np.linalg.norm(P[0] - P[-1]) if closed else 0)
        for i in range(n if closed else n - 1):
            for k in range(sides):
                I = [base + (g % n) * sides + h % sides for g, h in ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))]; L = [le[g] if g < n else per for g in (i, i, i + 1, i + 1)]; U = [(o[0] + 0.375 * h / sides, o[1] + l / 0.07) for h, l in zip((k, k + 1, k + 1, k), L)]
                for q in ((0, 1, 2), (0, 2, 3)): s.tri(tuple(I[e] for e in q), tuple(U[e] for e in q), 8, 'rope')
        if not closed:
            for i in (0, n - 1):
                for k in range(1, sides - 1): q = (0, k + 1, k) if i == 0 else (0, k, k + 1); s.tri(tuple(base + i * sides + e for e in q), tuple((o[0] + 0.05 * math.cos(6.28 * e / sides), o[1] + 0.05 * math.sin(6.28 * e / sides)) for e in q), 8, 'rope')

    def lash(s, c, post, rail, r=0.0048, turns=3):
        """rope wound crosswise round a post and a rail, tight on the wood that is there (cut from the poles built so far), a knot and two loose ends.
        c = where they cross, post / rail = their directions"""
        q = s.r; c, u, w = (np.array(x, float) for x in (c, post, rail)); u /= np.linalg.norm(u); w /= np.linalg.norm(w); w = w if w @ u >= 0 else -w; e = np.cross(u, w); e /= np.linalg.norm(e)
        V, F = np.array(s.v), np.array([f for f, m in zip(s.f, s.m) if m in (4, 6)]); F = F[(np.linalg.norm(V[F].mean(1) - c, axis=1) < 0.45)]; T = V[F] - c; top = None
        for sg in (1, -1):
            t0 = u + w * sg; t0 /= np.linalg.norm(t0); n0 = np.cross(e, t0)
            for k in range(turns):
                n = n0 + t0 * q.uniform(-0.05, 0.05) + e * q.uniform(-0.05, 0.05); n /= np.linalg.norm(n); t = t0 - n * (t0 @ n); t /= np.linalg.norm(t); b = np.cross(n, t); off = (k - (turns - 1) / 2) * r * 2.05 + q.uniform(-0.0008, 0.0008)
                d = T @ n - off; pts = []
                for i, j in ((0, 1), (1, 2), (2, 0)): m = d[:, i] * d[:, j] < 0; f = (d[m, i] / (d[m, i] - d[m, j]))[:, None]; pts.append(T[m, i] + (T[m, j] - T[m, i]) * f)
                pts = np.concatenate(pts); xy = np.c_[pts @ t, pts @ b]; xy = xy[np.hypot(*xy.T) < 0.115]
                if len(xy) < 6: continue
                from mathutils.geometry import convex_hull_2d
                xy = xy[convex_hull_2d([tuple(p) for p in xy])]; m_ = xy.mean(0); lift = r * (0.85 if sg == 1 else 2.0)      # the second cross lies over the first one where they meet
                th = np.linspace(0, 6.28318, 72, endpoint=False); D = np.c_[np.cos(th), np.sin(th)]; sup = lambda D_: ((xy - m_) @ D_.T).max(0)
                h = sup(D) + r * 0.85; X = np.array([m_ + D[i] * h[i] + np.array([-D[i][1], D[i][0]]) * (h[(i + 1) % 72] - h[i - 1]) / (2 * 6.28318 / 72) for i in range(72)])      # outline of the hull, rounded by the rope
                le = np.r_[0, np.cumsum(np.hypot(*(np.roll(X, -1, 0) - X).T))]; X = np.array([[np.interp(v, le, np.r_[X[:, z], X[0, z]]) for z in (0, 1)] for v in np.linspace(0, le[-1], 15)[:-1]])
                R = np.array([c + n * off + t * x + b * y for x, y in X])
                if sg == -1: mid = np.abs((R - c) @ e); hi = (R - c) @ e; near = np.exp(-((np.linalg.norm((R - c) - np.outer(hi, e), axis=1) / 0.022) ** 2)); R = R + np.outer(np.sign(hi) * near * r * 1.7, e)
                s.cord(R, r * q.uniform(0.94, 1.05), closed=True); g = R[np.argmax((R - c) @ e)]; top = g if top is None or (g - c) @ e > (top - c) @ e else top
        if top is None: return
        side = 1.0; k = top + e * r * 0.8 + u * q.uniform(-0.006, 0.006); z = np.array([0, 0, 1.0])      # the knot: one hitch over the cross, both ends hang
        x_ = np.cross(z, e); x_ /= max(np.linalg.norm(x_), 1e-6); s.cord([k + (x_ * math.cos(f) * 0.0105 + z * math.sin(f) * 0.0085) + e * r * 0.7 * math.sin(2 * f) for f in np.linspace(0, 6.28318, 9)[:-1]], r * 1.02, closed=True)
        for sd in (1, -1):
            L = q.uniform(0.05, 0.13); swing = q.uniform(0.15, 0.5) * sd; s.cord([k + x_ * sd * 0.006 + e * r * 0.6 + (x_ * swing * f + e * (0.10 * f * (1 - f) + 0.004) - z * (f ** 1.25)) * L for f in np.linspace(0, 1, 6)], r * 0.93)

    @staticmethod
    def slant(e, x, y, r):
        """how far the cut face stands out of the square one: one slanting blow, or two that meet in a ridge"""
        k, g, two = e[:3]; o = k[0] * x + k[1] * y
        return o - (0.55 * abs(x * math.cos(g) + y * math.sin(g)) - 0.2 * r) * (1 if two else 0)


def build(H, ray):
    """-> vertices, faces, uvs, material numbers, corner normals, tags. ray(origin, direction) -> distance to the clay or None"""
    ROOMS, OPEN = H['rooms'], H['openings']; W = Wood(H['seed']); rng, rng2 = W.r, np.random.RandomState(H['seed'] + 7); UPV = lambda d: (-d[1], d[0]); pole = W.pole
    CE = H.get('cell'); st = H['stairs'][1] if not CE else dict(start=(0, 9), dir=(1, 0), n=0, run=0); se = [st['start'][k] + st['dir'][k] * st['n'] * st['run'] for k in (0, 1)]; hx, hy = 0.5 * abs(st['dir'][1]), 0.5 * abs(st['dir'][0])
    solid = [b[:4] for b in H['bodies']] + [[min(st['start'][0], se[0]) - hx, max(st['start'][0], se[0]) + hx, min(st['start'][1], se[1]) - hy, max(st['start'][1], se[1]) + hy], *([H['landing'][:4]] if not CE else [(-20, 0.02, -20, 20), (CE[0] - 0.02, CE[0] + 20, -20, 20), (-20, 20, CE[1] - 0.2, 20)])]      # in a terrace the neighbours and the slope count as wall
    inside_body = lambda x, y, m=0.0: any(b[0] - m < x < b[1] + m and b[2] - m < y < b[3] + m for b in solid)

    MH = JH = None
    if CE:                                                     # the stair goes down through the ceiling of the stable: no matting over it, no joist above a head
        s0 = H['stairs'][0]; SD_, SQ = np.array(s0['dir'], float), np.array(UPV(s0['dir']), float); at = lambda a, c: np.array(s0['start'], float) + SD_ * a + SQ * c; hw = s0['w'] / 2; up_ = lambda a: ray((*at(a, 0), -0.9), (0, 0, 1))
        LH = max(a for a in np.arange(1.5, s0['n'] * s0['run'], 0.05) if (up_(a) or 9) > 0.75); JE = max(LH + 0.1, 3.55); rect = lambda a, b, c: (lambda q: (q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max()))(np.array([at(x, y) for x in (a, b) for y in (-c, c)]))
        MH, JH = rect(-0.05, LH + 0.10, hw + 0.15), rect(-0.03, JE, hw + 0.06); H['stair_hole'] = [round(float(v), 2) for v in (LH, JE)]

    def mat_sheet(x0, x1, y0, y1, z, hole=None):
        """woven reed mats laid over the beams: they hang a little between them"""
        gx, gy = [np.linspace(a, b, max(2, round((b - a) / 1.3)) + 1) for a, b in ((x0, x1), (y0, y1))]      # nearly flat: the laps and the sag are in the relief map
        if hole:                                               # grid lines along the edges of the stair hole
            cut_ = lambda g, lo, hi: (lambda e: np.array(sorted([v for v in g if v in (g[0], g[-1]) or all(abs(v - u) > 0.25 for u in e)] + e)))([v for v in (lo, hi) if g[0] < v < g[-1]]); gx, gy = cut_(gx, *hole[:2]), cut_(gy, *hole[2:])
            assert (np.diff(gx) > 0).all() and (np.diff(gy) > 0).all()
        nx_, ny_ = len(gx) - 1, len(gy) - 1; base = len(W.v); o = rng.uniform(0, 3, 2)
        pp = np.array([[x, y, 0] for x in gx for y in gy], np.float32); w = gn(pp, 1.4, H['seed'] + 88); W.v += [np.array([p[0], p[1], z + 0.022 * k]) for p, k in zip(pp, w)]
        for i in range(nx_):
            for j in range(ny_):
                if hole and hole[0] < (gx[i] + gx[i + 1]) / 2 < hole[1] and hole[2] < (gy[j] + gy[j + 1]) / 2 < hole[3]: continue
                q = [base + i * (ny_ + 1) + j, base + (i + 1) * (ny_ + 1) + j, base + (i + 1) * (ny_ + 1) + j + 1, base + i * (ny_ + 1) + j + 1]; uv = [((W.v[k][0] + o[0]) / 0.75, (W.v[k][1] + o[1]) / 0.75) for k in q]
                W.tri((q[0], q[2], q[1]), (uv[0], uv[2], uv[1]), 5, 'mat'); W.tri((q[0], q[3], q[2]), (uv[0], uv[3], uv[2]), 5, 'mat')
    for n, axis in H['beams'].items():
        x0, x1, y0, y1, z0, z1, _ = ROOMS[n]; k = 0 if axis == 'y' else 1; a0, a1 = (x0, x1) if k == 0 else (y0, y1); b0, b1 = (y0, y1) if k == 0 else (x0, x1)
        op = H.get('open', {}).get(n, ()); mat_sheet(x0 - 0.12, x1 + 0.12, y0 - 0.12 + 0.17 * (-1 in op), y1 + 0.12 - 0.17 * (1 in op), z1 - 0.10, MH if z0 < -1 and MH and x0 < (MH[0] + MH[1]) / 2 < x1 else None); p = a0 + rng.uniform(0.22, 0.38)
        while p < a1 - 0.15:
            r0 = rng.uniform(0.050, 0.088); z = z1 - 0.115 - r0; e = [b0 - 0.2, b1 + 0.2]; sk = rng.uniform(-0.05, 0.05); out = [False, False]
            for s in (0, 1):                                    # pole ends stand out of an outside wall, every one as long as it was
                q = [p, (b0 - 0.75) if s == 0 else (b1 + 0.75)]; q = q if k == 0 else q[::-1]
                if not inside_body(q[0], q[1]) and z0 > -1: e[s] += (-1 if s == 0 else 1) * (0.45 + rng.uniform(0.02, 0.36)); out[s] = True
            if CE and z0 < -1 and x0 < (JH[0] + JH[1]) / 2 < x1:      # cut joists: the pieces before and behind the hole
                (c0, c1), (d0, d1) = (JH[:2], JH[2:]) if k == 0 else (JH[2:], JH[:2])
                if c0 - r0 - 0.03 < p < c1 + r0 + 0.03:
                    for f0, f1, o_ in ((e[0], d0, (False, True)), (d1, e[1], (True, False))):
                        if min(f1, b1) - max(f0, b0) > 0.4: q0, q1 = ([p, f0, z], [p, f1, z]) if k == 0 else ([f0, p, z], [f1, p, z]); pole(q0, q1, r0 * 1.05, r0 * 0.95, sides=9, segs=4, bend=0.012, open_=o_)
                    p += rng.uniform(0.46, 0.66); continue
            A0 = [p + sk, e[0], z + rng.uniform(-.015, .015)]; A1 = [p - sk, e[1], z + rng.uniform(-.015, .015)]
            if k: A0, A1 = [A0[1], A0[0], A0[2]], [A1[1], A1[0], A1[2]]
            if rng.rand() < 0.5: A0, A1, out = A1, A0, out[::-1]
            pole(A0, A1, r0 * 1.12, r0 * 0.88, sides=11 if any(out) else 7, segs=5, bend=0.018, open_=out); p += rng.uniform(0.46, 0.66)
        if CE and z0 < -1 and x0 < (JH[0] + JH[1]) / 2 < x1:          # what carries the cut ends
            if (k == 0) == (abs(s0['dir'][0]) > 0.5):          # joists across the flight: a pole along its open side, on a post at the top step
                c_ = -s0['side'] * (hw + 0.17); A0, A1 = at(-0.35, c_), at(s0['n'] * s0['run'] + 0.45, c_); pole([*A0, z1 - 0.300], [*A1, z1 - 0.310], 0.078, 0.070, sides=10, segs=6, bend=0.008, open_=(True, False))
                P0 = at(-0.22, c_); pole([*P0, z0 - 0.12], [P0[0] + 0.02, P0[1], z1 - 0.36], 0.085, 0.070, sides=9, segs=6, bend=0.012, tag='post')
            else: A0, A1 = at(JE + 0.05, -s0['side'] * (hw + 0.75)), at(JE + 0.05, s0['side'] * (hw + 0.3)); pole([*A0, z1 - 0.20], [*A1, z1 - 0.20], 0.075, 0.068, sides=10, segs=4, bend=0.008, open_=(True, False))      # along the flight: a pole across, let into the next joist and the wall
    for x, y, d, w, h, z, kind in OPEN:
        if kind == 'pass': continue
        q = UPV(d); n = 4 if kind in ('door', 'gate') else 3
        for i in range(n):                                     # lintel: crooked poles side by side through the wall
            t = -0.25 + 0.5 * i / (n - 1); r = rng.uniform(0.045, 0.06); o = 0.24 + rng.uniform(-.06, .08); zz = z + h + (0.075 if kind in ('door', 'gate') else 0.03)
            c = np.array([x + d[0] * t, y + d[1] * t]); s = rng.uniform(-.02, .02)
            pole([c[0] - q[0] * (w / 2 + o), c[1] - q[1] * (w / 2 + o), zz + s], [c[0] + q[0] * (w / 2 + o), c[1] + q[1] * (w / 2 + o), zz - s], r, r * 0.85, sides=6, segs=3, bend=0.02, tag='lintel')
        if kind == 'win':                                     # a few sticks keep the goats out
            m = max(2, int(w / 0.17)); c = np.array([x + d[0] * 0.10, y + d[1] * 0.10])
            gone = rng2.randint(0, m) if m > 2 and rng2.rand() < 0.6 else -1      # one stick is broken off
            for i in range(m):
                if i == gone: u = (-0.5 + (i + 0.5) / m) * w; pole([c[0] + q[0] * u, c[1] + q[1] * u, z - 0.06], [c[0] + q[0] * (u + 0.012) + d[0] * 0.015, c[1] + q[1] * (u + 0.012) + d[1] * 0.015, z + h * rng2.uniform(0.18, 0.38)], 0.017, 0.015, sides=5, segs=1, bend=0.0, tag='stick', open_=(False, True)); continue
                u = (-0.5 + (i + 0.5) / m) * w + rng.uniform(-.02, .02); pole([c[0] + q[0] * u, c[1] + q[1] * u, z - 0.06], [c[0] + q[0] * (u + rng.uniform(-.03, .03)), c[1] + q[1] * (u), z + h + 0.03], 0.017, 0.013, sides=5, segs=3, bend=0.03, tag='stick')
            zz = z + h * rng.uniform(0.42, 0.6); pole([c[0] - q[0] * (w / 2 + .06) + d[0] * .02, c[1] - q[1] * (w / 2 + .06) + d[1] * .02, zz], [c[0] + q[0] * (w / 2 + .06) + d[0] * .02, c[1] + q[1] * (w / 2 + .06) + d[1] * .02, zz + rng.uniform(-.03, .03)], 0.018, 0.014, sides=5, segs=3, bend=0.02, tag='stick')
    for x, y in H['props']:                                   # cellar: a dug-in post and a head piece under the vault
        zf = FLOOR_C - 0.1; up = ray((x, y, FLOOR_C + 0.8), (0, 0, 1)); zc = FLOOR_C + 0.8 + (up or 1.6)
        pole([x, y, zf], [x + rng.uniform(-.06, .06), y + rng.uniform(-.06, .06), zc - 0.07], 0.085, 0.07, sides=8, segs=5, bend=0.02, tag='post')
        a = rng.uniform(0, 3.14); u = np.array([math.cos(a), math.sin(a)]) * 0.42; pole([x - u[0], y - u[1], zc - 0.05], [x + u[0], y + u[1], zc - 0.03], 0.06, 0.055, sides=9, segs=2, bend=0.01, tag='post', open_=(True, True))
    for x, y, z0, z1 in H.get('posts', []):                   # porch: poplar trunks with a saddle piece
        rr = rng.uniform(0.075, 0.095); pole([x, y, z0 - 0.15], [x + rng.uniform(-.05, .05), y + rng.uniform(-.03, .03), z1], rr, rr * 0.82, sides=9, segs=6, bend=0.016, tag='post')
        pole([x - 0.36, y, z1 - 0.045], [x + 0.36, y + 0.01, z1 - 0.035], 0.055, 0.05, sides=9, segs=2, bend=0.01, tag='post', open_=(True, True))
    for a, b, r in H.get('headers', []): pole(a, b, r, r * 0.88, sides=10, segs=7, bend=0.008, tag='beam', open_=tuple(not inside_body(p[0], p[1], 0.03) for p in (a, b)))
    for x0, x1, y0, y1, zr, par in H['bodies']:                # rain spout: a split trunk through the parapet
        if par:
            for tr in range(12):
                x = rng.uniform(x0 + 0.5, x1 - 0.5); s = rng.rand() < 0.65; y = y1 if s else y0; o = 1 if s else -1
                if not inside_body(x, y + o * 0.7, 0.2) and not any(abs(x - q_[0]) < 0.9 and abs(y - q_[1]) < 1 for q_ in OPEN if q_[6] == 'door'):
                    pole([x, y - o * 0.4, zr + 0.02], [x + rng.uniform(-.06, .06), y + o * 0.55, zr - 0.10], 0.062, 0.05, sides=10, segs=3, bend=0.02, tag='beam', flat=0.7, open_=(False, True)); break
    for a, b, r0, r1, tag, op in H.get('poles', []): pole(a, b, r0, r1, sides=10 if tag == 'beam' else 7, segs=max(2, int(math.dist(a, b) / 0.7)), bend=0.008 if tag == 'beam' else 0.016, tag=tag, open_=op)
    for x0, x1, y0, y1, z in H.get('mats', []): mat_sheet(x0, x1, y0, y1, z)
    for i, (x, y, z) in enumerate(H.get('spouts', [])): snap = CE and i == 1; pole([x, y + 0.45, z + 0.03], [x + rng.uniform(-.06, .06), y - (0.24 if snap else 0.55), z - (0.07 if snap else 0.09)], 0.062, 0.05, sides=10, segs=3, bend=0.02, tag='beam', flat=0.7, open_=(False, True))
    if 'skylight' in H:                                        # poles laid in a square, each round smaller and across the last: the smoke goes out, the light comes in
        kx, ky, kh = H['skylight']; z = R + 0.19
        for i, q_ in enumerate((kh + 0.10, kh + 0.04, kh - 0.07, kh - 0.13, kh - 0.24, kh - 0.30)):
            for s in (-1, 1):
                r = rng.uniform(0.062, 0.075); e = q_ + rng.uniform(0.10, 0.22); f = rng.uniform(-.02, .02); A_, B_ = ((kx - e, ky + s * q_ + f, z), (kx + e, ky + s * q_ - f, z)) if i % 2 else ((kx + s * q_ + f, ky - e, z), (kx + s * q_ - f, ky + e, z)); pole(A_, B_, r, r * 0.92, sides=10, segs=3, bend=0.012, tag='beam', open_=(True, True))
            z += 0.115
    H['open_ends'] = W.ends; return arrays(W)


def arrays(W):
    V, F, U, M, T = np.array(W.v), np.array(W.f), np.array(W.uv, float), np.array(W.m), np.array(W.t); return V, F, U, M, normals(V, F, 0.35), T


def normals(V, F, sharp):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(fn, axis=1); fn /= np.maximum(ar, 1e-12)[:, None]; at = {}
    for i, f in enumerate(F.tolist()):
        for v in f: at.setdefault(v, []).append(i)
    N = np.array([[np.sum([fn[j] for j in at[v] if fn[j] @ fn[i] > sharp], 0) for v in f] for i, f in enumerate(F.tolist())]); return N / np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]


def lighter(w, share):
    """wood for the lower LODs: plain decimation"""
    V, F, U, M = w[:4]; me = bpy.data.meshes.new('w'); me.from_pydata(V.tolist(), [], F.tolist()); l_ = me.uv_layers.new(name='u'); l_.data.foreach_set('uv', U.astype(np.float32).ravel())
    for _ in SLOTS: me.materials.append(None)
    me.polygons.foreach_set('material_index', (M - 4).tolist()); o = bpy.data.objects.new('w', me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = share; m.use_collapse_triangulate = True
    r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); u = np.empty(len(r.loops) * 2, np.float32); r.uv_layers[0].data.foreach_get('uv', u)
    V_ = np.array([v.co[:] for v in r.vertices]); F_ = np.array([list(p.vertices) for p in r.polygons]); M_ = np.array([p.material_index for p in r.polygons]) + 4; bpy.data.objects.remove(o)
    k = np.linalg.norm(np.cross(V_[F_[:, 1]] - V_[F_[:, 0]], V_[F_[:, 2]] - V_[F_[:, 0]]), axis=1) > 1e-9; F_ = F_[k]; return V_, F_, u.reshape(-1, 3, 2)[k], M_[k], normals(V_, F_, 0.2)


def levels(w):
    if (w[3] == 8).any():                                      # ropes are thin: they are thinned out on their own, or the wood would eat their share, and end at LOD3
        part = lambda k: (lambda F: (lambda u, r: (w[0][u], r.reshape(-1, 3), w[2][k], w[3][k], w[4][k], w[5][k]))(*np.unique(F, return_inverse=True)))(w[1][k]); wo, ro = levels(part(w[3] != 8)), part(w[3] == 8)
        cat = lambda a, b: tuple(np.concatenate([x, y + (len(a[0]) if i == 1 else 0)]) for i, (x, y) in enumerate(zip(a[:5], b[:5]))); return [cat(wo[0], ro), cat(wo[1], lighter(ro, 0.5)), cat(wo[2], lighter(ro, 0.2)), wo[3]]
    n = len(w[1]); a, b = lighter(w, min(0.5, 4600 / n)), lighter(w, min(0.25, 2500 / n)); return [w[:5], a, b, b]


def collider(w, name):
    s = np.isin(w[5], ['beam', 'lintel', 'post', 'stick', 'rail']); u = np.unique(w[1][s]); r = -np.ones(len(w[0]), int); r[u] = np.arange(len(u)); me = bpy.data.meshes.new(name); me.from_pydata(w[0][u].tolist(), [], r[w[1][s]].tolist())
    me.materials.append(bpy.data.materials.get('ClayCompound_Wood') or bpy.data.materials.new('ClayCompound_Wood')); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def swap(ID):
    N = PREFIX + ID; f = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', N, N + '.fbx'); t = f[:-4] + '_wood.fbx'
    get = lambda me, n, k, a: (lambda x: (getattr(me, a).foreach_get(k, x), x)[1])(np.empty(n, np.float64 if k != 'material_index' else np.int32))

    def clay(o):                                               # everything but wood: positions, uvs, normals, slots, per corner
        me = o.data; mw = np.array(o.matrix_world); V = get(me, len(me.vertices) * 3, 'co', 'vertices').reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]; F = np.array([p.vertices[:] for p in me.polygons]); m = get(me, len(F), 'material_index', 'polygons'); nm = [x.name.split('.')[0] for x in me.materials]
        k = ~np.isin(m, [i for i, x in enumerate(nm) if x in SLOTS]); C = get(me, len(F) * 9, 'vector', 'corner_normals').reshape(-1, 3, 3); C = C @ mw[:3, :3].T; C /= np.linalg.norm(C, axis=2)[..., None]; U = [me.uv_layers[q].data for q in ('Float2', 'Atlas')]; u = []
        for x in U: a = np.empty(len(F) * 6, np.float32); x.foreach_get('uv', a); u.append(a.reshape(-1, 3, 2)[k])
        return V, F[k], u, C[k], m[k], nm
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f); L = [bpy.data.objects['%s_LOD%d' % (N, i)] for i in range(4)]; old = [clay(o) for o in L]
    bv = BVHTree.FromPolygons(old[0][0].tolist(), old[0][1].tolist()); w = build(HOUSES[ID], lambda o, d: bv.ray_cast(Vector(o), Vector(d), 9.0)[3]); W = levels(w); rep = []
    for o, c, x in zip(L, old, W):
        V, F, u, C, m, nm = c; assert nm[4:6] == SLOTS[:2], nm; mats = [bpy.data.materials.get(q) or bpy.data.materials.new(q) for q in nm[:4] + SLOTS[:3]]; r = np.unique(F); q = -np.ones(len(V), int); q[r] = np.arange(len(r))
        me = bpy.data.meshes.new(o.name); FF = np.concatenate([q[F], x[1] + len(r)]); me.from_pydata(np.concatenate([V[r], x[0]]).tolist(), [], FF.tolist()); [me.materials.append(y) for y in mats]; me.polygons.foreach_set('material_index', np.concatenate([m, x[3]]))
        for k, (nn, wu) in enumerate((('Float2', x[2]), ('Atlas', np.full((len(x[1]), 3, 2), CORNER)))): me.uv_layers.new(name=nn).data.foreach_set('uv', np.concatenate([u[k], wu]).astype(np.float32).ravel())
        me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True; me.polygons.foreach_set('use_smooth', np.ones(len(FF), bool)); me.update(); assert len(me.polygons) == len(FF); me.normals_split_custom_set(np.concatenate([C, x[4]]).reshape(-1, 3).tolist())
        n = o.name; par = o.parent; bpy.data.objects.remove(o); b = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(b); rep.append(np.bincount(np.concatenate([m, x[3]]), minlength=7).tolist())
    bpy.data.objects.remove(bpy.data.objects['UTM_%s_Wood' % N]); collider(w, 'UTM_%s_Wood' % N)
    for o in bpy.context.scene.objects: o.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects[N + '_LOD0']
    bpy.ops.export_scene.fbx(filepath=t, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    if ZO:                                                     # the engine's copy stands on the lower floor (as in ch_parts.py)
        for o in [o for o in bpy.context.scene.objects if o.parent is None]: o.matrix_world = Matrix.Translation((0, 0, ZO)) @ o.matrix_world
        bpy.context.view_layer.update(); bpy.ops.export_scene.fbx(filepath=f[:-4] + '_engine.fbx', use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    names = sorted(o.name for o in bpy.data.objects); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=t); assert names == sorted(o.name for o in bpy.data.objects); e = np.zeros(4)
    for i, c in enumerate(old):
        z = clay(bpy.data.objects['%s_LOD%d' % (N, i)]); assert (z[4] == c[4]).all(); e = np.maximum(e, [np.abs(z[0][z[1]] - c[0][c[1]]).max(), max(np.abs(p - q).max() for p, q in zip(z[2], c[2])), np.degrees(np.arccos(np.clip((z[3] * c[3]).sum(2), -1, 1))).max(), 0])
    print('WOOD', ID, 'clay changed by at most: position %.1e m, uv %.1e, normal %.2f deg' % tuple(e[:3]), 'tris per slot', rep); assert e[0] < 1e-4 and e[1] < 1e-5 and e[2] < 1.5
    j = os.path.join(os.path.dirname(f), 'report.json'); R = json.load(open(j)); mn = ['Outside', 'Inside', 'Cellar', 'TT_Ground'] + SLOTS; R['lods'] = {'LOD%d' % i: dict(tris=sum(r), **dict(zip(mn, r))) for i, r in enumerate(rep)}; R['wood_tris'] = len(w[1]); R['open_ends'] = HOUSES[ID]['open_ends']; json.dump(R, open(j, 'w'), indent=1); os.replace(t, f)


if __name__ == '__main__': swap(sys.argv[sys.argv.index('--') + 1])
