"""Ropes that are pulled tight instead of drawn. A rope starts as a loose line laid the right way round the wood (over, under, through); settle() then pulls it:
tension along the line, stiffness, contact with the real wood and iron, contact with itself, friction across the wood. Loose ends hang by gravity (hang()).
Knots are real ones: clove hitch on a post, reef knot between two ends. The tubes are round, denser where they bend, with computed normals, for every LOD.
The rope texture holds three strands a turn: u 0..0.5 = once round, v 0.25 = one lay (3.3 diameters)."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
TAU = 2 * math.pi; unit = lambda a: np.asarray(a, float) / max(np.linalg.norm(a), 1e-12)


def spaced(P, h, closed=False):
    """the same line with a point every h metres"""
    P = np.asarray(P, float); P = np.r_[P, P[:1]] if closed else P; le = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = max(3, int(round(le[-1] / h)) + 1); s = np.linspace(0, le[-1], n); Q = np.stack([np.interp(s, le, P[:, k]) for k in range(3)], 1); return Q[:-1] if closed else Q


def curve(C, h):
    """rounded line through the points"""
    C = np.array(C, float); P = np.r_[[2 * C[0] - C[1]], C, [2 * C[-1] - C[-2]]]; t = np.linspace(0, 1, 12, endpoint=False)[:, None]; out = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(P, P[1:], P[2:], P[3:])]; return spaced(np.r_[np.concatenate(out), C[-1:]], h)


def tree(v, f, near=None, reach=0.6):
    """what a rope can touch; only what lies near the line"""
    V, F = np.asarray(v, float), np.asarray(f, int)
    if near is not None: lo, hi = np.min(near, 0) - reach * 0.2, np.max(near, 0) + reach * 0.2; T = V[F]; F = F[((T.max(1) > lo) & (T.min(1) < hi)).all(1)]
    return BVHTree.FromPolygons(V.tolist(), F.tolist()) if len(F) else None


def out_of(X, r, b, d):
    """moves points that are closer than r to the wood (or in it) out to r; d = how far each is known to be away at least"""
    N = np.zeros_like(X); C = np.zeros(len(X))
    if b is None: return N, C
    for i in np.flatnonzero(d < r):
        p = Vector(X[i]); q, n, _, e = b.find_nearest(p, 0.25)
        if q is None: d[i] = 0.25; continue
        o = p - q; s = o.dot(n)
        if s < 0: m = n; g = r + e
        else: m = o / e if e > 1e-6 else n; g = r - e; d[i] = e
        if g > 0: X[i] += np.array(m) * g; N[i] = m; C[i] = g; d[i] = r * 0.999
    return N, C


def pairs(X, r, seg, gap):
    n = len(X); q = (X * X).sum(1); out = []
    for a in range(0, n, 600): D = q[a:a + 600, None] + q[None] - 2 * X[a:a + 600] @ X.T; i, j = np.nonzero(D < (3.0 * r) ** 2); i += a; k = (j > i) & ((seg[i] != seg[j]) | (j - i > gap)); out.append(np.c_[i[k], j[k]])
    return np.concatenate(out)


def apart(X, r, P, fix, w=0.5):
    """ropes do not run through each other"""
    if not len(P): return
    i, j = P.T; o = X[i] - X[j]; e = np.linalg.norm(o, axis=1); k = e < 2 * r; i, j, o, e = i[k], j[k], o[k], np.maximum(e[k], 1e-6)
    if not len(i): return
    g = o * ((2 * r - e) / e)[:, None]; mi, mj = 1.0 * ~fix[i], 1.0 * ~fix[j]; s = np.maximum(mi + mj, 1); n = len(X); c = np.maximum(np.bincount(i, minlength=n) + np.bincount(j, minlength=n), 1)
    for k in range(3): X[:, k] += (np.bincount(i, g[:, k] * mi / s, n) - np.bincount(j, g[:, k] * mj / s, n)) / np.maximum(c * w, 1)


def settle(curves, r, wood, steps=500, T=0.5, stiff=0.07, mu=0.4, h=1.0, tight=0.94, hold=2, still=None):
    """pulls every line of curves tight; their ends stay where they are (hold points each). still = points of ropes that are done.
    tight: hemp gives a little where it is pressed, contact counts from tight x r"""
    h *= r; R = r * tight; W = [spaced(c, h) for c in curves]; S = None if still is None or not len(still) else np.asarray(still, float)
    def pack():
        X = np.concatenate(W); seg = np.repeat(np.arange(len(W)), [len(c) for c in W]); fix = np.zeros(len(X), bool); a = 0
        for c in W: fix[a:a + hold] = True; fix[a + len(c) - hold:a + len(c)] = True; a += len(c)
        if S is not None: X = np.r_[X, S]; seg = np.r_[seg, np.full(len(S), 10 ** 6)]; fix = np.r_[fix, np.ones(len(S), bool)]
        i = np.flatnonzero((seg[1:-1] == seg[:-2]) & (seg[1:-1] == seg[2:]) & ~fix[1:-1]) + 1; return X, seg, fix, i, np.zeros(len(X))
    X, seg, fix, I, d = pack(); d[fix] = 9; gap = int(math.ceil(2.9 / (h / r))); PR = pairs(X, r, seg, gap)
    for k in range(steps):
        if k and k % 60 == 0 and k < steps - 60:                # the line has got shorter: space it evenly again
            a = 0; Y = []
            for c in W: Y.append(X[a:a + len(c)]); a += len(c)
            W = [spaced(c, h) for c in Y]; X, seg, fix, I, d = pack(); d[fix] = 9; PR = pairs(X, r, seg, gap)
        elif k % 12 == 0: PR = pairs(X, r, seg, gap)
        O = X.copy(); L = np.zeros_like(X); L[I] = (X[I - 1] + X[I + 1]) / 2 - X[I]; B = np.zeros_like(X); B[I] = (L[I - 1] + L[I + 1]) / 2 - L[I]; pull = T * (1.0 if k < steps * 0.8 else 0.4)
        M = pull * L - stiff * 4 * B; m = np.linalg.norm(M, axis=1); M *= np.minimum(1, 0.3 * r / np.maximum(m, 1e-9))[:, None]; X += M; apart(X, R, PR, fix); apart(X, R, PR, fix); d -= np.linalg.norm(X - O, axis=1); d[fix] = 9
        N, C = out_of(X, R, wood, d); t = np.flatnonzero(C > 0)
        if len(t):                                             # friction: sideways it only slips when the push is larger than mu x the pressure
            D = X[t] - O[t]; D -= N[t] * (D * N[t]).sum(1)[:, None]; a = X[np.minimum(t + 1, len(X) - 1)] - X[t - 1]; a /= np.maximum(np.linalg.norm(a, axis=1), 1e-9)[:, None]; D -= a * (D * a).sum(1)[:, None]; l = np.linalg.norm(D, axis=1); X[t] -= D * np.minimum(1, mu * C[t] / np.maximum(l, 1e-9))[:, None]
    for _ in range(12): apart(X, R, PR, fix); d[:] = 0; d[fix] = 9; out_of(X, R * 0.98, wood, d)
    a = 0; out = []
    for c in W: out.append(X[a:a + len(c)].copy()); a += len(c)
    return out


def hang(P, r, wood, still=None, steps=260, stiff=0.35, bow=None, seed=0):
    """a loose end: the first three points sit in the knot, the rest falls and swings out, as stiff as hemp is"""
    h = 1.6 * r; X = spaced(P, h); n = len(X); h = np.linalg.norm(X[1] - X[0]); V = np.zeros_like(X); S = None if still is None or not len(still) else np.asarray(still, float); q = np.random.RandomState(seed); b = np.cumsum(q.normal(0, 1, (n, 3)), 0) * 0.0035 * h / max(1, n ** 0.5) * 6 if bow is None else np.tile(np.asarray(bow, float) * h * h, (n, 1)); d = np.zeros(n); R = r * 0.96; F = X[:3].copy()
    for k in range(steps):
        O = X.copy(); V *= 0.90; V[:, 2] -= 0.0011 * h / 0.018; m = np.linalg.norm(V, axis=1); V *= np.minimum(1, 0.35 * r / np.maximum(m, 1e-9))[:, None]; X = X + V; X[:3] = F
        for _ in range(14):
            c = np.zeros_like(X); c[1:-1] = (X[:-2] + X[2:]) / 2 - X[1:-1] - b[1:-1]; X[1:-1] += 0.5 * stiff * c[1:-1]; X[:-2] -= 0.25 * stiff * c[1:-1]; X[2:] -= 0.25 * stiff * c[1:-1]; X[:3] = F
            for o in (0, 1): i = np.arange(o, n - 1, 2); e = X[i + 1] - X[i]; l = np.linalg.norm(e, axis=1); g = e * ((l - h) / np.maximum(l, 1e-9) / 2)[:, None]; X[i] += g; X[i + 1] -= g
            e = X[2:] - X[:-2]; l = np.linalg.norm(e, axis=1); g = e * (np.maximum(0, 1.93 * h - l) / np.maximum(l, 1e-9) / 3)[:, None]; X[2:] += g; X[:-2] -= g; X[:3] = F      # hemp does not bend tighter than about three radii
        if S is not None:
            for _ in range(2): e = X[3:, None] - S[None]; l = np.linalg.norm(e, axis=2); j = l.argmin(1); a = np.arange(n - 3); m = l[a, j]; X[3:] += e[a, j] * (np.maximum(0, 2 * R - m) / np.maximum(m, 1e-6))[:, None]
        d[:] = 0; d[:3] = 9; out_of(X, R, wood, d); V = X - O
    return X


def eased(X, r, n=3):
    """takes the kinks out of joins, ends stay"""
    X = spaced(X, r)
    for _ in range(n): X[1:-1] += 0.5 * ((X[:-2] + X[2:]) / 2 - X[1:-1])
    return X


_REEF = None


def reef():
    """a reef knot, pulled tight once, in units of the rope's radius: line A (comes in from -x, its end leaves to -x), line B the same turned round.
    In both the first point is the loaded side (y > 0) and the last one the loose end"""
    global _REEF
    if _REEF is None:
        a = [(-14, 1.6, 0), (-8, 1.5, -1.0), (-4.6, 1.4, -1.5), (-2.4, 1.6, -0.6), (0, 2.6, 1.5), (2.4, 3.6, 0.2), (4.6, 2.6, -1.5), (5.8, 0, -1.6), (4.6, -2.6, -1.5), (2.4, -3.6, 0.2), (0, -2.6, 1.5), (-2.4, -1.6, -0.6), (-4.6, -1.4, -1.5), (-8, -1.5, -1.0), (-14, -1.6, 0)]      # under the other's bight, over its legs, under them again
        b = [(-x, y, -z) for x, y, z in a]; _REEF = settle([curve(a, 0.5), curve(b, 0.5)], 1.0, None, steps=1500, T=0.6, stiff=0.03, h=0.55, tight=0.95, hold=3)
    return [c.copy() for c in _REEF]


def tube(P, r, sides, tol, closed=False, cap=(True, True), off=(0.0, 0.0), taper=1.0):
    """round tube along the dense line P: a ring wherever the skipped part would stray more than tol from the straight. -> V, F, U (corners), N (corners)"""
    P = np.asarray(P, float); P = np.r_[P, P[:1]] if closed else P; n = len(P); le = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    D = np.gradient(P, axis=0) if not closed else np.r_[[P[1] - P[-2]], P[2:] - P[:-2], [P[1] - P[-2]]]; D /= np.maximum(np.linalg.norm(D, axis=1), 1e-9)[:, None]; A = np.empty_like(P); a = unit(np.cross(D[0], [0.31, 0.22, 0.93] if abs(D[0][2]) < 0.8 else [0.9, 0.3, 0.1]))
    for i in range(n): a = a - D[i] * (a @ D[i]); a /= np.linalg.norm(a); A[i] = a
    turn = math.atan2(np.cross(A[0], A[-1]) @ D[0], A[0] @ A[-1]) if closed else 0.0; K = [0]; i = 0
    while i < n - 1:
        j = i + 1
        while j < n - 1:
            c = P[j + 1] - P[i]; l = np.linalg.norm(c); q = P[i + 1:j + 1] - P[i]; s = np.linalg.norm(q - np.outer(q @ c, c) / max(l * l, 1e-12), axis=1).max()
            if s > tol or D[i] @ D[j + 1] < 0.55: break
            j += 1
        K.append(j); i = j
    K = np.array(K); th = np.arange(sides + 1) * TAU / sides; B = np.cross(D, A); V, N, U = [], [], []; per = 13.2 * r
    vs = max(1, round(le[-1] / per * 4)) / 4 / le[-1] if closed else 1 / per
    for i in K:
        g = th - turn * le[i] / le[-1]; o = A[i] * np.cos(g)[:, None] + B[i] * np.sin(g)[:, None]; c = 1 + (taper - 1) * le[i] / le[-1]; V.append(P[i] + o * r * c); N.append(o); U.append(np.c_[off[0] + 0.5 * (np.arange(sides + 1) / sides) - (0.5 * turn * le[i] / le[-1] / TAU if closed else 0), np.full(sides + 1, off[1] + le[i] * vs)])
    V, N, U = np.concatenate(V), np.concatenate(N), np.concatenate(U); m = sides + 1; F = []
    for i in range(len(K) - 1):
        for k in range(sides): p, q, s, t = i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k; F += [(p, q, s), (p, s, t)]
    F = np.array(F); FN, FU = N[F], U[F]
    if not closed:                                             # cut ends, a little rounded
        for e, on in enumerate(cap):
            if not on: continue
            i, d = (0, -D[0]) if e == 0 else (len(K) - 1, D[-1]); ring = V[i * m:(i + 1) * m]; c = P[K[i]] + d * r * 0.45; b = len(V); V = np.r_[V, [c]]; o = N[i * m:(i + 1) * m]
            for k in range(sides): t = [i * m + k, i * m + k + 1, b]; q = [0, 1, 2] if e else [1, 0, 2]; nn = [unit(o[k] + d * 0.6), unit(o[k + 1] + d * 0.6), d]; uu = [U[t[0]], U[t[1]], (U[t[0]] + U[t[1]]) / 2 + (0, 0.03 * (1 if e else -1))]; F = np.r_[F, [[t[x] for x in q]]]; FN = np.r_[FN, [[nn[x] for x in q]]]; FU = np.r_[FU, [[uu[x] for x in q]]]
    return V, F, FU, FN


# how round and how closely a rope is followed, per LOD: share of the radius it may stray (thinner rope: FINE times more), sides for thick, middle and thin rope
TOL, FINE, SIDES = (0.07, 0.18, 0.50, 1.4), (1.0, 1.6, 2.6), ((10, 7, 6), (7, 6, 5), (5, 4, 4), (3, 3, 3))


class Ropes:
    """rope work for Parts; everything lands in s.lines and becomes a mesh in rope_mesh()"""
    def lay(s, P, r, mat=8, closed=False, cap=(True, True), sides=None): s.lines.append(dict(P=np.asarray(P, float), r=r, mat=mat, closed=closed, cap=cap, off=tuple(s.r.uniform(0, 1, 2)), sides=sides)); return P

    def done(s, near=None, reach=0.4):
        Q = [l['P'] for l in s.lines if l['mat'] == 8]
        if not Q: return None
        Q = np.concatenate(Q); return Q if near is None else Q[(np.abs(Q - np.mean(near, 0)) < np.ptp(near, axis=0) / 2 + reach).all(1)]

    def solid(s, near, ropes=False):
        k = [i for i, t in enumerate(s.t) if t not in ('straw',)]; v, f = s.v, [s.f[i] for i in k]
        for l in s.lines:
            if l['mat'] != 8 or ropes: V, F, _, _ = tube(l['P'], l['r'], 10, l['r'] * 0.04, l['closed']); f = f + (F + len(v)).tolist(); v = list(v) + list(V)
        return tree(v, f, near)

    def rod(s, P, r, mat=9, h=None): s.lay(curve(P, h or r * 0.5), r, mat)

    def tail(s, P, r, wood, still, seed, frayed=True, away=None):
        """the loose end of a rope, its last centimetres come apart in the three strands"""
        P = np.asarray(P, float); q = s.r; t = unit(P[2] - P[0]); L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum() - np.linalg.norm(P[2] - P[0]); out = np.zeros(3) if away is None else np.asarray(away, float); g = unit(np.array([0, 0, -1.0]) + 0.35 * out + (*q.uniform(-0.12, 0.12, 2), 0)); Y = [P[2]]      # starts out bending over, no tighter than hemp does
        for _ in range(int(L / r)): a = math.acos(np.clip(t @ g, -1, 1)); ax = np.cross(t, g) + (0.05 * out if a > 2.8 else 0); n = unit(np.cross(ax, t)) if a > 1e-3 else t; da = min(a, 1 / 4.0); t = unit(t * math.cos(da) + n * math.sin(da)); Y.append(Y[-1] + t * r)
        X = hang(np.r_[P[:2], Y], r, wood, still, seed=seed)
        if frayed:
            d = unit(X[-1] - X[-3]); a = unit(np.cross(d, [0.3, 0.5, 0.2])); b = np.cross(d, a)
            for k in range(3):                                 # three strands, each open to a few wisps of fibre at its end
                g = TAU * k / 3 + q.uniform(-0.4, 0.4); o = a * math.cos(g) + b * math.sin(g); w = q.uniform(0.3, 1.1); l = 4.6 * r * q.uniform(0.6, 1.15); C = curve([X[-1] - d * r * 1.5 + o * r * 0.42, X[-1] + o * r * 0.50, X[-1] + d * l * 0.5 + o * r * (0.55 + 0.6 * w), X[-1] + d * l + o * r * (0.6 + 1.5 * w) + (0, 0, -0.12 * l)], r * 0.5); s.lay(C, r * 0.52, cap=(False, True), sides=(5, 4, 3, 0)); s.lines[-1].update(taper=0.62, fibre=True)
                for _ in range(3 if r > 0.006 else 2): e = unit(C[-1] - C[-3]) + q.uniform(-0.55, 0.55, 3); p = C[-1] - unit(C[-1] - C[-3]) * r * 0.3; s.lay(curve([p, p + e * r * 1.1, p + e * r * q.uniform(1.6, 2.8) + (0, 0, -0.5 * r)], r * 0.5), r * 0.17, cap=(False, False), sides=(3, 0, 0, 0)); s.lines[-1].update(taper=0.25, fibre=True)
        return X

    def knotted(s, line, k, x, y, z, r, tails, wood, still=None, steps=500, seed=0, **kw):
        """closes a line round something with a reef knot: k = where the knot starts out, x = the way the line runs there, y = up, z = away from the wood"""
        A, B = [k + (c * r) @ np.array([x, y, z]) for c in reef()]; line = np.asarray(line, float); d = lambda p, q: np.linalg.norm(p - q)
        a, b = A[len(A) // 40 * 3:], B[len(B) // 40 * 3:]                                         # the far ends of the loaded legs make room for the line
        full = np.r_[b[::-1], spaced([b[0], line[0]], r)[1:-1] if d(b[0], line[0]) > 2 * r else np.empty((0, 3)), line, spaced([line[-1], a[0]], r)[1:-1] if d(a[0], line[-1]) > 2 * r else np.empty((0, 3)), a]
        X = settle([full], r, wood, steps=steps, still=still, **kw)[0]; n = lambda e: int(np.argmax(np.linalg.norm(X[e] - (X[0] if e.step is None else X[-1]), axis=1) > 5.5 * r)); c = k                      # beyond the knot the ends are loose
        i, j = n(slice(None)), n(slice(None, None, -1)); still_ = np.r_[X[i + 5:len(X) - j - 5], s.done(X) if s.done(X) is not None else np.empty((0, 3))]; ends = []
        for L, m, sd in ((tails[0], X[:i + 3][::-1], 0), (tails[1], X[len(X) - j - 3:], 1)): t = unit(m[2] - m[0]); ends.append(s.tail(np.r_[m[:3], spaced([m[2], m[2] + t * L], r)[1:]], r, wood, still_, seed + sd, away=z))
        s.lay(eased(np.r_[ends[0][::-1][:-1], X[i + 2:len(X) - j - 2], ends[1][1:]], r), r); return X

    def hitch(s, lead, c, r, wood, turns=2, front=(0, -1, 0), tail=0.42, steps=700, start=None):
        """a loaded line tied to a standing post: round turns, then a clove hitch. lead = the line up to the post, c = middle of the knot. Going round is counted in degrees from
        the front, heights in radii, layers in rope thicknesses: the crossing turn lies over the loaded part and over the loose end, which is what holds it"""
        c = np.asarray(c, float); f = unit(np.asarray(front, float) * (1, 1, 0)); g = np.array([-f[1], f[0], 0.0]); g = g if g @ (c - lead[-1]) > 0 else -g; t = 360 * turns; K = [(-8, 5 + 2.25 * turns, 0), (t - 40, 5.0, 0), (t + 40, 0, 0), (t + 320, 0, 0), (t + 338, 0.1, 0.75), (t + 360, 1.15, 1.35), (t + 382, 2.2, 0.75), (t + 400, 2.35, 0), (t + 680, 2.35, 0), (t + 760, -2.4, 0), (t + 785, -5.5, 0.2), (t + 800, -9, 0.5)]
        K = np.array(K, float); A = np.arange(K[0, 0], K[-1, 0], 5.0); z, l = np.interp(A, K[:, 0], K[:, 1]), np.interp(A, K[:, 0], K[:, 2]); P = []
        for a, zz, ll in zip(np.radians(A), z, l): d = f * math.cos(a) + g * math.sin(a); p = c + (0, 0, zz * r); q = wood.ray_cast(Vector(p + d * 0.30), Vector(-d))[0]; P.append(np.array(q) + d * r * (1.25 + 2.15 * ll))
        X = settle([np.r_[np.asarray(lead, float), P]], r, wood, steps=steps)[0]; j = len(X) - 1 - int(9 * 1.0); m = X[j - 2:j + 1]; Y = s.tail(np.r_[m, spaced([m[-1], m[-1] + unit(m[-1] - m[0]) * tail], r)[1:]], r, wood, X[max(0, j - 260):j - 5], s.r.randint(999)); s.lay(eased(np.r_[X[:j - 2], Y], r, 1), r, cap=(False, True)); return X

    def lash(s, c, post, rail, r=0.0048, turns=3, tails=(0.07, 0.11), steps=420, front=None):
        """a pole tied into a crossing: turns one way round, turns the other way, a reef knot in front. The line starts out on the hull of the wood it goes round"""
        from mathutils.geometry import convex_hull_2d
        q = s.r; c, u, w = (np.array(a, float) for a in (c, post, rail)); u, w = unit(u), unit(w); w = w if w @ u >= 0 else -w; e = unit(np.cross(u, w)); e = -e if front is not None and e @ np.asarray(front, float) < 0 else e
        V, F, M = np.array(s.v), np.array(s.f), np.array(s.m); F = F[np.isin(M, (4, 6, 10))]; F = F[np.linalg.norm(V[F].mean(1) - c, axis=1) < 0.45]; T = V[F] - c; line = []
        for sg in (1, -1):
            t0 = unit(u + w * sg); n = np.cross(e, t0); d = T @ n; X = []
            for i, j in ((0, 1), (1, 2), (2, 0)): m = d[:, i] * d[:, j] < 0; f = (d[m, i] / (d[m, i] - d[m, j]))[:, None]; X.append(T[m, i] + (T[m, j] - T[m, i]) * f)
            X = np.concatenate(X); xy = np.c_[X @ e, X @ t0]; xy = xy[np.hypot(*xy.T) < 0.125]; xy = xy[convex_hull_2d([tuple(p) for p in xy])]; m_ = xy.mean(0); lift = r * (2.0 if sg == 1 else 4.6)
            a0, a1 = (0, TAU * (turns + 0.5) - 0.5) if sg == 1 else (math.pi + 0.5, TAU * (turns + 1)); A = np.arange(a0, a1, 0.12); D = np.c_[np.cos(A), np.sin(A)]; h = (xy @ D.T).max(0) - m_ @ D.T; dh = np.gradient(h, A); Y = m_ + D * (h + lift)[:, None] + np.c_[-D[:, 1], D[:, 0]] * dh[:, None]; off = ((A - a0) / (a1 - a0) - 0.5) * (turns - 0.3) * 2.15 * r
            line.append(c + np.outer(Y[:, 0], e) + np.outer(Y[:, 1], t0) + np.outer(off, n))
        L = np.concatenate(line); wood = s.solid(L); x = unit(unit(L[1] - L[0]) + unit(L[-1] - L[-2])); x = unit(x - e * (x @ e)); y = np.cross(e, x); y = -y if y[2] < 0 else y; k = c + e * (max((L[0] - c) @ e, (L[-1] - c) @ e) + 3.0 * r) + ((L[0] + L[-1]) / 2 - c - e * (((L[0] + L[-1]) / 2 - c) @ e)); b = 9 * r
        L = L[(np.arange(len(L)) > 3) & (np.arange(len(L)) < len(L) - 4)]; return s.knotted(L, k, x, y, e, r, tails, wood, s.done(L), steps, seed=q.randint(999))

    def bind(s, c, axis, R, turns, r, tails=(0.0, 0.0), steps=160, sides=None, stray=1.0, ropes=False):
        """a few turns round two sticks (ropes: round ropes that are laid already), both ends tucked under; the line starts as rings of radius R"""
        c, d = np.array(c, float), unit(axis); a = unit(np.cross(d, [0.2, 0.3, 1.0])); b = np.cross(d, a); ph = s.r.uniform(0, TAU); A = np.arange(0, TAU * turns + 0.5, 0.25); P = c + np.outer((A / A[-1] - 0.5) * turns * 2.1 * r, d) + (np.outer(np.cos(A + ph), a) + np.outer(np.sin(A + ph), b)) * R; wood = s.solid(P, ropes)
        X = settle([P], r, wood, steps=steps, hold=1, h=1.3)[0]; X = X[2:-2]; still = X[6:-6]
        for e, L in enumerate(tails):
            if L: m = X[::-1] if e == 0 else X; t = unit(m[-1] - m[-3]); Y = s.tail(np.r_[m[-3:], spaced([m[-1], m[-1] + t * L], r)[1:]], r, wood, still, s.r.randint(999), frayed=False); X = np.r_[Y[::-1], X[3:]] if e == 0 else np.r_[X[:-3], Y]
        s.lay(X, r, sides=sides); s.lines[-1]['stray'] = stray; return X

    def costs(s):
        """triangles at LOD0 by thickness of the rope: where the budget goes"""
        out = {}; keep = s.lines
        for l in keep: s.lines = [l]; k = ('iron ' if l['mat'] != 8 else '') + '%.1f' % (l['r'] * 1000); n = len(s.rope_mesh(0)[1]) if not (l['sides'] and not l['sides'][0]) else 0; out[k] = (out.get(k, (0, 0))[0] + 1, out.get(k, (0, 0))[1] + n)
        s.lines = keep; return out

    def rope_mesh(s, lod):
        """all ropes and rods as one mesh -> V, F, U, M, N"""
        V, F, U, N, M = [], [], [], [], []; k = 0
        for l in s.lines:
            r = l['r']; q = 0 if r > 0.008 else 1 if r > 0.0055 else 2; n = l['sides'][lod] if l['sides'] else SIDES[lod][q]
            if not n: continue
            v, f, u, no = tube(l['P'], r, n, (0.03 if l['mat'] != 8 and lod == 0 else TOL[lod] * FINE[q] * l.get('stray', 1.0)) * r, l['closed'], l['cap'] if lod < 2 else (False, False), off=l['off'], taper=l.get('taper', 1.0))
            if l.get('fibre'): u = (u - l['off']) * (0.16, 0.05) + l['off']      # a single strand shows its fibres, not the lay of the whole rope
            if l['mat'] != 8: u = u * (0.12, 0.35 * 13.2 * r / 0.12)
            V.append(v); F.append(f + k); U.append(u); N.append(no); M.append(np.full(len(f), l['mat'])); k += len(v)
        return [np.concatenate(x) for x in (V, F, U, M, N)]


if __name__ == '__main__':                                     # python check: is the reef knot still one, and how tight
    a, b = reef(); D = np.linalg.norm(a[:, None] - b[None], axis=2); print('reef', len(a), len(b), 'closest', D.min().round(3), 'size', np.ptp(np.r_[a, b][np.abs(np.r_[a, b][:, 0]) < 7], axis=0).round(2))
