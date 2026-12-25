"""Kit for the wells. Walls, pillars and trodden ground are continuous sheets, not piles of separate stones: a photo scan carries the stones, its height map
gives the outline of the big ones, mortar, wear, wet and mud are masks. Poles, end grain, lashings and LODs of the wood come from the clay houses (ch_wood.py).
Two UV sets: 1 = metres of the tiling layers (turned so that u runs along the sheet), 2 = the well's own atlas (MASK: layers 2, 3, 4; NMO: relief and shade)."""
import bpy, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'clay_houses'), os.path.join(HERE, '..', 'rooms_rework')]
import ch_wood
from we_rope import Ropes
from rq_noise import gn
WORK = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_wells'); SRC = os.path.join(WORK, 'src'); TAU = 2 * math.pi
WOOD, END, ROPE, IRON, SHEAVE, STRAW = 4, 6, 8, 9, 10, 11; ch_wood.SLOTS = list(ch_wood.SLOTS) + ['iron', 'sheave', 'straw']


def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def noise(P, size, seed): return gn(np.asarray(P, np.float32).reshape(-1, 3), 1.0 / size, seed).astype(float)


def blur(a, r):                                                # wraps round at the edges
    f = np.fft.rfft2(a); y, x = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]; return np.fft.irfft2(f * np.exp(-2 * (math.pi * r) ** 2 * (x * x + y * y)), a.shape)


class Scan:
    """height map of a tiling scan, 0..1; fine and rounded off to what the mesh can carry"""
    def __init__(s, name, soft):
        a = np.load(os.path.join(SRC, name + '.npy')); lo, hi = np.percentile(a, [1, 99.5]); s.a = np.clip((a - lo) / (hi - lo), 0, 1); s.b = blur(s.a, soft)

    def __call__(s, u, v, coarse=False):
        a = s.b if coarse else s.a; n = a.shape[0]; x, y = (u % 1.0) * n - 0.5, ((1 - v) % 1.0) * n - 0.5; i, j = np.floor(x).astype(int), np.floor(y).astype(int); f, g = x - i, y - j; i0, i1, j0, j1 = i % n, (i + 1) % n, j % n, (j + 1) % n
        return (a[j0, i0] * (1 - f) + a[j0, i1] * f) * (1 - g) + (a[j1, i0] * (1 - f) + a[j1, i1] * f) * g


def smooth_line(C, n=400):
    """rounded curve through control points, evenly spaced"""
    C = np.array(C, float); P = np.r_[[2 * C[0] - C[1]], C, [2 * C[-1] - C[-2]]]; out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]; t = np.linspace(0, 1, 40, endpoint=False)[:, None]; out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    X = np.r_[np.concatenate(out), [C[-1]]]; le = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]; s = np.linspace(0, le[-1], n); return np.stack([np.interp(s, le, X[:, k]) for k in range(X.shape[1])], 1), le[-1]


class Ring:
    """A wall that closes on itself. prof: (radius, height) from the foot outside over the rim down the inside. shape(th) = factor on the radius.
    field(P, th, s, u, v, coarse) -> dict: big (metres, in the mesh and its normals), relief (metres, silhouette only: the scan draws it),
    fine (metres, in the normal map), mask (3 values), shade (0..1)"""
    def __init__(s, prof, field, rect, mat, rep, lv, shape=None, centre=(0, 0), keep=None, v0=0.0, cols=None):
        s.line, s.S = smooth_line(prof); s.field, s.rect, s.mat, s.rep, s.lv, s.shape, s.c, s.keep, s.v0, s.cols = field, rect, mat, rep, lv, shape or (lambda t: np.ones_like(t)), centre, keep, v0, cols

    def base(s, th, q):
        x = np.linspace(0, s.S, len(s.line)); r, z = np.interp(q, x, s.line[:, 0]), np.interp(q, x, s.line[:, 1]); e = 0.004; a, b = np.clip(q - e, 0, s.S), np.clip(q + e, 0, s.S); tr, tz = np.interp(b, x, s.line[:, 0]) - np.interp(a, x, s.line[:, 0]), np.interp(b, x, s.line[:, 1]) - np.interp(a, x, s.line[:, 1])
        k = s.shape(th); l = np.maximum(np.hypot(tr, tz), 1e-9); P = np.stack([s.c[0] + r * k * np.cos(th), s.c[1] + r * k * np.sin(th), z], -1); N = np.stack([tz / l * np.cos(th), tz / l * np.sin(th), -tr / l], -1); return P, N, r * k

    def uv(s, th, q): return s.rep * th / TAU, s.v0 + q / s.lv

    def f(s, th, q, coarse):
        sh = th.shape; P, N, r = s.base(th, q); u, v = s.uv(th, q); F = s.field(P.reshape(-1, 3), th.ravel(), q.ravel(), u.ravel(), v.ravel(), coarse); return P, N, r, {k: np.broadcast_to(x, (th.size,) + np.shape(x)[1:]).reshape(sh + np.shape(x)[1:]) for k, x in F.items()}

    def mesh(s, W, nu, rows, at):
        """rows = positions along the profile"""
        th = np.linspace(0, TAU, nu + 1) if s.cols is None else s.cols(nu); q = np.array(rows, float); T, Q = np.meshgrid(th, q); P, N, r, F = s.f(T, Q, True); B = P + N * F['big'][..., None]; X = B + N * F['relief'][..., None]; X[:, -1] = X[:, 0]; B[:, -1] = B[:, 0]
        dv = np.gradient(B, axis=0); E = np.concatenate([B[:, -2:-1], B, B[:, 1:2]], 1); du = E[:, 2:] - E[:, :-2]; M = np.cross(du, dv); l = np.linalg.norm(M, axis=2, keepdims=True); M = np.where(l > 1e-9, M / np.maximum(l, 1e-9), N); M = np.where((M * N).sum(2, keepdims=True) < 0, N, M); M[:, -1] = M[:, 0]
        if s.keep is not None: X = s.keep(X, T, Q)
        s.last = X[-1], M[-1]; u, v = s.uv(T, Q); x0, y0, w, h = s.rect; U2 = np.stack([(x0 + w * T / TAU) / at, 1 - (y0 + h * (1 - Q / s.S)) / at], -1); put_grid(W, X, np.stack([u, v], -1), U2, M, s.mat)

    def bake(s, A, at):
        x0, y0, w, h = s.rect; g = 5; i, j = np.arange(-g, w + g), np.arange(-g, h + g); th, q = (i + 0.5) / w * TAU, np.clip((1 - (j + 0.5) / h) * s.S, 0, s.S); T, Q = np.meshgrid(th, q); P, N, r, F = s.f(T, Q, False); A.lay(x0 - g, y0 - g, F, np.maximum(r, 0.02) * TAU / w, np.full(T.shape, s.S / h))


class Ground:
    """A sheet lying flat: rings of points from r0 to the edge, everything planar in x, y. field(P, th, t, u, v, coarse): t = 0 inside, 1 at the edge; big = height."""
    least = 3                                                  # columns at every LOD; sheets that share an edge need the same

    def __init__(s, r0, r1, field, rect, mat, size, half, centre=(0, 0), z=0.0, weld=None): s.weld = weld; s.r0, s.r1, s.field, s.rect, s.mat, s.size, s.half, s.c, s.z = r0, r1, field, rect, mat, size, half, centre, z

    def f(s, x, y, coarse):
        sh = x.shape; th = np.arctan2(y, x); r = np.hypot(x, y); a, b = s.r0(th), s.r1(th); P = np.stack([x + s.c[0], y + s.c[1], np.full(sh, s.z)], -1); F = s.field(P.reshape(-1, 3), th.ravel(), ((r - a) / (b - a)).ravel(), (x / s.size).ravel(), (y / s.size).ravel(), coarse); return {k: np.broadcast_to(v, (x.size,) + np.shape(v)[1:]).reshape(sh + np.shape(v)[1:]) for k, v in F.items()}

    def mesh(s, W, nu, rows, at):
        nu = max(nu, s.least) if s.weld is None else len(s.weld.last[0]) - 1; th = np.linspace(0, TAU, nu + 1); T, Q = np.meshgrid(th, np.array(rows, float)); R = s.r0(T) + (s.r1(T) - s.r0(T)) * Q; x, y = R * np.cos(T), R * np.sin(T); e = 0.01; z = s.f(x, y, True); h = z['big']; gx = (s.f(x + e, y, True)['big'] - s.f(x - e, y, True)['big']) / (2 * e); gy = (s.f(x, y + e, True)['big'] - s.f(x, y - e, True)['big']) / (2 * e)
        N = np.stack([-gx, -gy, np.ones_like(gx)], -1); N /= np.linalg.norm(N, axis=2, keepdims=True); X = np.stack([x + s.c[0], y + s.c[1], s.z + h + z['relief']], -1)
        if s.weld is not None: L, M = s.weld.last; X = X + (L - X[-1])[None] * (Q ** 1.5)[..., None]; N = N + (M - N) * (Q ** 3)[..., None]; N /= np.linalg.norm(N, axis=2, keepdims=True)      # the lid grows out of the wall's last row
        x0, y0, w, k = s.rect; put_grid(W, X[::-1], np.stack([x, y], -1)[::-1] / s.size, np.stack([(x0 + w * (x / s.half + 1) / 2) / at, 1 - (y0 + k * (1 - (y / s.half + 1) / 2)) / at], -1)[::-1], N[::-1], s.mat)

    def bake(s, A, at):
        x0, y0, w, h = s.rect; g = 4; x, y = np.meshgrid(((np.arange(-g, w + g) + 0.5) / w * 2 - 1) * s.half, (1 - (np.arange(-g, h + g) + 0.5) / h * 2) * s.half); F = s.f(x, y, False); A.lay(x0 - g, y0 - g, F, np.full(x.shape, 2 * s.half / w), np.full(x.shape, 2 * s.half / h))


class Loose(Ground):
    """a ground sheet with a terrain material: nothing of it goes into the atlas"""
    def __init__(s, r0, r1, field, mat, size): Ground.__init__(s, r0, r1, field, (2036, 2036, 8, 8), mat, size, 6.0)

    def bake(s, A, at): pass

    def mesh(s, W, nu, rows, at):
        """never coarser than this: from afar it still has to cover the hole in the terrain"""
        Ground.mesh(s, W, max(nu, 36), rows if len(rows) > 11 else [0, 0.2, 0.4, 0.50, 0.60, 0.70, 0.80, 0.90, 1], at)


class Sheets:
    def __init__(s): s.v, s.f, s.u, s.w, s.n, s.m = [], [], [], [], [], []; s.k = 0


def put_grid(W, X, U, U2, N, mat):
    """rows x columns; first and last column are the same place and share their points"""
    a, b = X.shape[:2]; idx = np.arange(a * (b - 1)).reshape(a, b - 1); idx = np.c_[idx, idx[:, :1]]; W.v.append(X[:, :-1].reshape(-1, 3)); i, j = [x.ravel() for x in np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing='ij')]; C = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]; P = [X[c] for c in C]
    flip = np.linalg.norm(P[0] - P[2], axis=1) > np.linalg.norm(P[1] - P[3], axis=1); nan = [np.isnan(p).any(1) for p in P]; flip = np.where(nan[0] | nan[2], True, np.where(nan[1] | nan[3], False, flip)); tr = [np.where(flip, 0, 0), np.where(flip, 1, 1), np.where(flip, 3, 2), np.where(flip, 1, 0), np.where(flip, 2, 2), np.where(flip, 3, 3)]; pick = lambda Z: np.stack([np.stack([Z[c] for c in C], 1)[np.arange(len(i)), t] for t in tr], 1).reshape((-1, 3) + Z.shape[2:])
    F = pick(idx); x = X[:, :-1].reshape(-1, 3)[F]; ar = np.linalg.norm(np.cross(x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]), axis=1); k = (ar > 1e-8) & ~np.isnan(x).any((1, 2)); W.f.append(F[k] + W.k); W.u.append(pick(U)[k]); W.w.append(pick(U2)[k]); W.n.append(pick(N)[k]); W.m.append(np.full(k.sum(), mat)); W.k += len(W.v[-1])


class Atlas:
    def __init__(s, n): s.n = n; s.mask = np.zeros((n, n, 3), np.float32); s.nmo = np.zeros((n, n, 4), np.float32); s.nmo[..., :2] = 0.5; s.nmo[..., 3] = 1

    def lay(s, x, y, F, dx, dy):
        h = F['fine']; gx = np.gradient(h, axis=1) / dx; gy = -np.gradient(h, axis=0) / dy; l = np.sqrt(gx * gx + gy * gy + 1); hh = h
        cav = np.zeros_like(h)
        for r in (3, 9): p = np.pad(hh, 4 * r, mode='edge'); cav += np.clip((blur(p, r)[4 * r:-4 * r, 4 * r:-4 * r] - hh) / (r * dx.mean()), 0, 0.6)
        ao = np.clip(1 - 1.1 * cav, 0.25, 1) * F['shade']; H, W = h.shape; a, b, c, d = max(0, -y), min(H, s.n - y), max(0, -x), min(W, s.n - x); R = (slice(y + a, y + b), slice(x + c, x + d)); Q = (slice(a, b), slice(c, d))
        s.mask[R] = np.clip(F['mask'], 0, 1)[Q]; s.nmo[R] = np.stack([0.5 - 0.5 * gx / l, 0.5 + 0.5 * gy / l, np.zeros_like(h), ao], -1)[Q]      # green = 1 - normal.y

    def save(s, p):
        for a, k in ((s.mask, 'MASK'), (s.nmo, 'NMO')): np.save('%s_%s.npy' % (p, k), np.round(a * 255).astype(np.uint8))      # we_write.py makes the .tif (Blender has no PIL)


HULL = ('beam', 'post', 'rail', 'rung')


class Parts(Ropes, ch_wood.Wood):
    """poles, ropes and lashings of the clay houses, and what a well needs besides"""
    def __init__(s, seed): ch_wood.Wood.__init__(s, seed); s.cv, s.cf, s.lines = [], [], []

    def hull(s, X, L):
        """collider of a pole: six sides, a ring every half metre"""
        n = max(2, int(math.ceil(L / 0.5)) + 1); Y = X[np.linspace(0, len(X) - 1, n).round().astype(int)]; D = np.gradient(Y[:, :3], axis=0); m = len(s.cv)
        for y, d in zip(Y, D): d = d / np.linalg.norm(d); a = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.7 else [1.0, 0, 0]); a /= np.linalg.norm(a); b = np.cross(d, a); s.cv += [y[:3] + (a * math.cos(t) + b * math.sin(t)) * y[3] * 1.04 for t in np.arange(6) * TAU / 6]
        for i in range(n - 1):
            for k in range(6): A, B, C, E = m + i * 6 + k, m + i * 6 + (k + 1) % 6, m + (i + 1) * 6 + (k + 1) % 6, m + (i + 1) * 6 + k; s.cf += [(A, B, C), (A, C, E)]
        for k in range(1, 5): s.cf += [(m, m + k + 1, m + k), (m + (n - 1) * 6, m + (n - 1) * 6 + k, m + (n - 1) * 6 + k + 1)]

    def limb(s, C, R, sides=11, step=0.16, tag='beam', open_=(False, False), lob=0.10, knots=0, mat=WOOD, buried=(False, False)):
        """a trunk or branch that grew along the points C with radii R, one piece; open ends are cut faces with scanned end grain"""
        q = s.r; C = np.c_[np.array(C, float), np.array(R, float)]; X, L = smooth_line(C, 200); tag in HULL and s.hull(X, L); n = max(2, int(round(L / step))); T = list(np.linspace(0, 1, n + 1)); kn = [(q.uniform(0.12, 0.88), q.uniform(0, TAU), q.uniform(0.25, 0.5)) for _ in range(knots)]
        for e in (0, 1):
            if open_[e]: T += [abs(e - 0.012 / L), abs(e - 0.06 / L)]
        for t, _, _ in kn: T += [t - 0.05 / L, t, t + 0.05 / L]
        T = np.unique(np.clip(T, 0, 1)); T = T[np.r_[True, np.diff(T) * L > 0.008]]; T[-1] = 1; Y = np.stack([np.interp(T, np.linspace(0, 1, 200), X[:, k]) for k in range(4)], 1); P, r = Y[:, :3], Y[:, 3]; D = np.gradient(P, axis=0); D /= np.linalg.norm(D, axis=1)[:, None]
        a = np.cross(D[0], [0.31, 0.22, 0.9] if abs(D[0][2]) < 0.8 else [1.0, 0.1, 0]); a /= np.linalg.norm(a); A = []
        for d in D: a = a - d * (a @ d); a /= np.linalg.norm(a); A.append(a)
        lo = q.uniform(-lob, lob, 3); ph = q.uniform(0, TAU, 4); u0, v0 = q.uniform(0, 4, 2); an = np.linspace(0, TAU, sides, endpoint=False) + np.sort(q.uniform(-0.12, 0.12, sides)); base = len(s.v); n = sides; circ = TAU * r.mean() / 0.8; tw = q.uniform(-0.8, 0.8)

        def rad(i, th):
            g = th + tw * T[i]; k = 1 + lo[0] * math.cos(2 * g + ph[0]) + lo[1] * math.cos(3 * g + ph[1] + 2.2 * T[i]) + 0.05 * math.sin(9 * T[i] * L + ph[2] + math.cos(g))
            for t, tc, hgt in kn: k += hgt * math.exp(-((T[i] - t) * L / 0.045) ** 2) * max(0.0, math.cos(th - tc)) ** 6
            return r[i] * k
        for i in range(len(T)):
            b = np.cross(D[i], A[i]); e = 0.90 if (i == 0 and open_[0]) or (i == len(T) - 1 and open_[1]) else 1.0
            for th in an: rr = rad(i, th) * e; s.v.append(P[i] + (A[i] * math.cos(th) + b * math.sin(th)) * rr)
        I = lambda i, k: base + i * n + k % n; U = lambda i, k: (u0 + circ * (k / n), v0 + L / 0.8 * T[i])
        for i in range(len(T) - 1):
            for k in range(n):
                for tr in (((i, k), (i, k + 1), (i + 1, k + 1)), ((i, k), (i + 1, k + 1), (i + 1, k))): s.tri(tuple(I(*x) for x in tr), tuple(U(*x) for x in tr), mat, tag)
        for e in (0, 1):
            if buried[e]: continue
            i = 0 if e == 0 else len(T) - 1; d = -D[i] if e == 0 else D[i]; rim = np.array([s.v[I(i, k)] for k in range(n)]); cell = q.randint(4); ce = np.array([(cell % 2 + 0.5) / 2, (cell // 2 + 0.5) / 2]); ro = q.uniform(0, TAU); sl = q.uniform(-0.35, 0.35, 2) if open_[e] else (0, 0); c = P[i]; b = np.cross(D[i], A[i]); m = len(s.v)
            for k in range(n): o = rim[k] - c; s.v[I(i, k)] = rim[k] + d * (o @ A[i] * sl[0] + o @ b * sl[1])
            ring = [s.v[I(i, k)] for k in range(n)]; s.v += [np.array(x) for x in ring]; mid = len(s.v); s.v.append(np.mean(ring, 0) - d * 0.002); W = [ce + 0.228 * np.array([math.cos(x * (1 if e else -1) + ro), math.sin(x * (1 if e else -1) + ro)]) for x in an]
            for k in range(n): t = (m + k, m + (k + 1) % n, mid); w = (tuple(W[k]), tuple(W[(k + 1) % n]), tuple(ce)); s.tri(t if e else (t[1], t[0], t[2]), w if e else (w[1], w[0], w[2]), END if open_[e] else mat, tag)
        return X                                               # x, y, z, radius along the grown line

    def lathe(s, c, axis, prof, sides, mat, tag, size=0.8, open_=False):
        """turned part: prof = (radius, along the axis); every edge of the profile is hard"""
        c, d = np.array(c, float), np.array(axis, float); d /= np.linalg.norm(d); a = np.cross(d, [0.2, 0.3, 1.0]); a /= np.linalg.norm(a); b = np.cross(d, a); u0, v0 = s.r.uniform(0, 1, 2); run = 0.0
        for (r0, x0), (r1, x1) in zip(prof, prof[1:]):
            m = len(s.v); ln = math.hypot(r1 - r0, x1 - x0); flat = abs(x1 - x0) < 1e-6
            for r, x in ((r0, x0), (r1, x1)):
                for k in range(sides): th = TAU * k / sides; s.v.append(c + d * x + (a * math.cos(th) + b * math.sin(th)) * r)
            for k in range(sides):
                k2 = (k + 1) % sides; q = [m + k, m + k2, m + sides + k2, m + sides + k]
                if flat: uv = [(u0 + float((s.v[i] - c) @ a) / size, v0 + float((s.v[i] - c) @ b) / size) for i in q]
                else: rm = max(r0, r1) * TAU / sides / size; uv = [(u0 + rm * k, v0 + run / size), (u0 + rm * (k + 1), v0 + run / size), (u0 + rm * (k + 1), v0 + (run + ln) / size), (u0 + rm * k, v0 + (run + ln) / size)]
                for t in ((0, 1, 2), (0, 2, 3)):
                    if (r0 < 1e-6 and t == (0, 1, 2)) or (r1 < 1e-6 and t == (0, 2, 3)): continue
                    s.tri(tuple(q[i] for i in t), tuple(uv[i] for i in t), mat, tag)
            run += ln

    def bar(s, P, side, w, t, mat=IRON, tag='iron', size=0.5):
        """flat bar bent along the points P; side = direction of its breadth w, t = thickness"""
        P = np.array(P, float); D = np.gradient(P, axis=0); D /= np.linalg.norm(D, axis=1)[:, None]; sd = np.array(side, float); le = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; o = s.r.uniform(0, 1, 2); R = []
        for p, d in zip(P, D): x = sd - d * (sd @ d); x /= np.linalg.norm(x); y = np.cross(d, x); R.append([p + x * i * w / 2 + y * j * t / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for i in range(len(P) - 1):
            for k in range(4):
                k2 = (k + 1) % 4; m = len(s.v); s.v += [R[i][k], R[i][k2], R[i + 1][k2], R[i + 1][k]]; b = w if k % 2 == 0 else t; uv = [(o[0] + k * 0.13, o[1] + le[i] / size), (o[0] + k * 0.13 + b / size, o[1] + le[i] / size), (o[0] + k * 0.13 + b / size, o[1] + le[i + 1] / size), (o[0] + k * 0.13, o[1] + le[i + 1] / size)]
                for tr in ((0, 1, 2), (0, 2, 3)): s.tri(tuple(m + x for x in tr), tuple(uv[x] for x in tr), mat, tag)
        for i, od in ((0, (3, 2, 1, 0)), (len(P) - 1, (0, 1, 2, 3))):
            m = len(s.v); s.v += [R[i][k] for k in od]; uv = [(o[0], o[1]), (o[0] + w / size, o[1]), (o[0] + w / size, o[1] + t / size), (o[0], o[1] + t / size)]
            for tr in ((0, 1, 2), (0, 2, 3)): s.tri(tuple(m + x for x in tr), tuple(uv[x] for x in tr), mat, tag)

    def nail(s, p, d, r=0.009): s.lathe(p, d, [(r, 0), (r * 0.9, 0.004), (0, 0.006)], 7, IRON, 'iron', 0.3)


def rows(S, step, dense=(), fine=None):
    """where the rows of a sheet lie: every step metres, closer inside the ranges in dense"""
    x = 0.0; out = [0.0]
    while x < S - 1e-6: k = (fine or step) if any(a <= x < b for a, b in dense) else step; x = min(S, x + k); out.append(x)
    if len(out) > 2 and out[-1] - out[-2] < step * 0.3: out.pop(-2)
    return out


def export(name, out, lods, slots, colliders, empties=(), tint=None):
    """lods = [(Sheets, wood arrays or None)]; slots = material number -> slot name, sheets use names; colliders = [(name, verts, tris, material)];
    tint(slot per triangle, corners) -> 0..1 per corner: vertex colour, which terrain materials read as their blend"""
    names = []; [names.append(x) for x in slots if x not in names]; mats = {n: bpy.data.materials.get(n) or bpy.data.materials.new(n) for n in names + [c[3] for c in colliders]}; obs, rep = [], []
    for i, (W, w) in enumerate(lods):
        V, F, U1, U2, N = [np.concatenate(x) for x in (W.v, W.f, W.u, W.w, W.n)]; M = np.concatenate([np.array(x) for x in W.m]); idx = np.array([names.index(x) for x in M])
        if w is not None: k = len(V); V = np.r_[V, w[0]]; F = np.r_[F, w[1] + k]; U1 = np.r_[U1, w[2]]; U2 = np.r_[U2, np.full((len(w[1]), 3, 2), 0.998)]; N = np.r_[N, w[4]]; idx = np.r_[idx, [names.index(WSLOT[int(m)]) for m in w[3]]]
        used = np.unique(F); r = -np.ones(len(V), int); r[used] = np.arange(len(used)); me = bpy.data.meshes.new(name); me.from_pydata(V[used].tolist(), [], r[F].tolist()); [me.materials.append(mats[n]) for n in names]; me.polygons.foreach_set('material_index', idx.astype(np.int32))
        for n, a in (('Float2', U1), ('Atlas', U2)): me.uv_layers.new(name=n).data.foreach_set('uv', a.astype(np.float32).ravel())
        if tint: c = np.ones((len(F), 3, 4), np.float32); c[..., :3] = tint(np.array(names)[idx], V[F])[..., None]; me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', c.ravel())
        me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True; me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); me.update(); me.normals_split_custom_set(N.reshape(-1, 3).tolist()); o = bpy.data.objects.new('%s_LOD%d' % (name, i), me); bpy.context.scene.collection.objects.link(o); obs.append(o); rep.append({n: int((idx == j).sum()) for j, n in enumerate(names)} | {'all': len(F)})
    for n, V, F, m in colliders:
        used = np.unique(F); r = -np.ones(len(V), int); r[used] = np.arange(len(used)); me = bpy.data.meshes.new(n); me.from_pydata(np.array(V)[used].tolist(), [], r[np.array(F)].tolist()); me.materials.append(mats[m]); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o); obs.append(o)
    for n, loc, rot in empties: o = bpy.data.objects.new(n, None); o.location = loc; o.rotation_euler = rot; bpy.context.scene.collection.objects.link(o); obs.append(o)
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO', colors_type='LINEAR'); return rep


WSLOT = {}
