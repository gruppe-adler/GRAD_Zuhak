"""A tarpaulin that falls onto the frame. Position based dynamics on a grid: threads that hardly stretch, weaker diagonals, stiffness against bending, contact and
friction with the poles (lines with a radius), eyelets that cords pull to their place. The texture coordinates are the flat sheet's own, so they never stretch."""
import numpy as np


def sheet(w, l, h):
    """flat sheet, x across, y along -> points (rows along y, columns along x), flat coordinates"""
    nx, ny = int(round(w / h)) + 1, int(round(l / h)) + 1; x, y = np.meshgrid(np.linspace(-w / 2, w / 2, nx), np.linspace(-l / 2, l / 2, ny)); return np.stack([x, y], -1)


def capsules(poles):
    """[(n x 4 points with radius)] -> segments a, b, radius a, radius b"""
    S = np.concatenate([np.c_[p[:-1], p[1:]] for p in poles]); return S[:, :3], S[:, 4:7], S[:, 3], S[:, 7]


def drape(U, z0, poles, pins=(), steps=200, sub=10, gap=0.008, seed=0, slack=1.004, bend=0.05, wind=(0.0, 0.0), start=None):
    """U: flat sheet; z0(x, y): height it is let go from; pins: [((x, y) on the sheet, (x, y, z), first step, last step)] = where cords pull an eyelet. -> points like U"""
    ny, nx = U.shape[:2]; rng = np.random.RandomState(seed); X = np.dstack([U, z0(U[..., 0], U[..., 1])]) if start is None else start.copy(); X[..., 2] += 0.002 * rng.normal(size=(ny, nx)); V = np.zeros_like(X); A, B, ra, rb = capsules(poles); AB = B - A; L2 = (AB ** 2).sum(1)
    near = lambda x, y: tuple(np.unravel_index(((U - (x, y)) ** 2).sum(-1).argmin(), (ny, nx))); pins = [near(*f) + (t, a, b) for f, t, a, b in pins]
    hx, hy = U[0, 1, 0] - U[0, 0, 0], U[1, 0, 1] - U[0, 0, 1]; W = np.ones((ny, nx)); hd = np.hypot(hx, hy); C = []
    for ax, h in ((1, hx), (0, hy)):
        for o in (0, 1): C.append((ax, 1, o, h * slack, 1.0, 0))
    for ax, h in ((1, hx), (0, hy)):                           # bending: every second point wants to keep its distance
        for k, st in ((2, bend),):
            for o in range(2 * k): C.append((ax, k, o, h * k, st, 1))
    for ax, h, n in ((1, hx, nx), (0, hy, ny)):                # and no two threads' ends are ever further apart than the thread is long: without it a grid this size sags like rubber
        for k in (4, 12): C += [(ax, k, o, h * k * slack, 0.8, -1) for o in range(2 * k)] if n > 2 * k else []
    g = np.array([0, 0, -9.8]); dt = 1 / 60 / sub

    def link(X, ax, k, o, h, st, push):
        i = np.arange(0, X.shape[ax] - k); i = i[(i % (2 * k)) == o]
        P, Q = (X[:, i], X[:, i + k]) if ax else (X[i], X[i + k]); w1, w2 = (W[:, i], W[:, i + k]) if ax else (W[i], W[i + k]); D = Q - P; l = np.sqrt((D * D).sum(-1)); e = l - h; e = np.minimum(e, 0) if push > 0 else np.maximum(e, 0) if push < 0 else e; s = st * e / np.maximum(l, 1e-9) / np.maximum(w1 + w2, 1e-9); D *= s[..., None]
        if ax: X[:, i] += D * w1[..., None]; X[:, i + k] -= D * w2[..., None]
        else: X[i] += D * w1[..., None]; X[i + k] -= D * w2[..., None]

    def shear(X, st):
        for (a, b), (c, d) in ((((0, 0)), (1, 1)), (((0, 1)), (1, 0))):
            for o in (0, 1):
                r = np.arange(o, ny - 1, 2); P = X[r + a][:, b:nx - 1 + b]; Q = X[r + c][:, d:nx - 1 + d]; D = Q - P; l = np.sqrt((D * D).sum(-1)); D *= (st * 0.25 * (l - hd * slack) / np.maximum(l, 1e-9))[..., None]; T = X[r + a]; T[:, b:nx - 1 + b] += D; X[r + a] = T; T = X[r + c]; T[:, d:nx - 1 + d] -= D; X[r + c] = T

    lo, hi = np.minimum(A, B) - 0.06, np.maximum(A, B) + 0.06; rm = np.maximum(ra, rb) + gap; lo, hi = lo - rm[:, None], hi + rm[:, None]

    def touch(X, O):
        P, Q = X.reshape(-1, 3), O.reshape(-1, 3)
        for i in range(len(A)):                                # one piece of pole after the other, only the points in its box
            k = np.flatnonzero((P[:, 0] > lo[i, 0]) & (P[:, 0] < hi[i, 0]) & (P[:, 1] > lo[i, 1]) & (P[:, 1] < hi[i, 1]) & (P[:, 2] > lo[i, 2]) & (P[:, 2] < hi[i, 2]))
            if not len(k): continue
            d = P[k] - A[i]; t = np.clip(d @ AB[i] / L2[i], 0, 1); q = d - t[:, None] * AB[i]; l = np.sqrt((q * q).sum(1)); pen = ra[i] + (rb[i] - ra[i]) * t + gap - l; m = pen > 0
            if not m.any(): continue
            k, pe, n = k[m], pen[m], q[m] / np.maximum(l[m], 1e-6)[:, None]; P[k] += n * pe[:, None]; D = P[k] - Q[k]; D -= n * (D * n).sum(1)[:, None]; v = np.sqrt((D * D).sum(1)); P[k] -= D * np.minimum(1, 0.9 * pe / np.maximum(v, 1e-9))[:, None]
        return P.reshape(X.shape)
    fine, rare = [c for c in C if c[1] == 1], [c for c in C if c[1] > 1]; wx, wy = U[..., 0] * 1.0, U[..., 1] * 1.7
    for s in range(steps):
        f = 0.5 + 0.5 * np.sin(s * 0.05 + wx + wy); acc = np.stack([wind[0] * f, wind[1] * f, 0 * f], -1) + g; fade = (0.955 if s < steps * 0.7 else 0.86) ** (1 / sub)
        for u in range(sub):
            V = (V + acc * dt) * fade; O = X.copy(); X = X + V * dt; W[:] = 1; w = s + (u + 1) / sub
            for r, c, t, a, b in pins:
                if w >= a: W[r, c] = 0; X[r, c] = np.array(t) if w >= b else O[r, c] + (np.array(t) - O[r, c]) / max(1.0, (b - w) * sub)
            for c in fine: link(X, *c)
            shear(X, 0.35)
            if u % 2 == 0: [link(X, *c) for c in rare]; [link(X, *c) for c in fine]
            X = touch(X, O); X[..., 2] = np.maximum(X[..., 2], 0.02); V = (X - O) / dt; v = np.sqrt((V * V).sum(-1)); V *= np.minimum(1, 2.5 / np.maximum(v, 1e-6))[..., None]
    return X, float(np.sqrt((V * V).sum(-1)).mean()), pins


def normals(X):
    du, dv = np.gradient(X, axis=1), np.gradient(X, axis=0); n = np.cross(du, dv); return n / np.maximum(np.linalg.norm(n, axis=-1), 1e-9)[..., None]


def finer(U, X, V):
    """X on the coarse sheet U -> the same shape on the finer sheet V"""
    ny, nx = U.shape[:2]; a, b = (V[..., 0] - U[0, 0, 0]) / (U[0, 1, 0] - U[0, 0, 0]), (V[..., 1] - U[0, 0, 1]) / (U[1, 0, 1] - U[0, 0, 1]); i, j = np.clip(a.astype(int), 0, nx - 2), np.clip(b.astype(int), 0, ny - 2); f, g = (a - i)[..., None], (b - j)[..., None]
    return (X[j, i] * (1 - f) + X[j, i + 1] * f) * (1 - g) + (X[j + 1, i] * (1 - f) + X[j + 1, i + 1] * f) * g


if __name__ == '__main__':                                     # quick look: does it lie on the poles, how long does a step take
    import time
    pole = lambda a, b, r: np.c_[np.linspace(a, b, 4), np.full(4, r)]; P = [pole((0, -2.4, 2.56), (0, 2.4, 2.56), 0.04)] + [pole((s * 1.686, -2.4, 2.08), (s * 1.686, 2.4, 2.08), 0.04) for s in (-1, 1)] + [pole((0, y, 2.63), (s * 1.72, y, 2.15), 0.028) for s in (-1, 1) for y in (-2.2, -1.1, 0.16, 1.1, 2.2)]
    for h, n in ((0.08, 110), (0.04, 30)): t = time.time(); U = sheet(4.2, 5.0, h); X, v, _ = drape(U, lambda x, y: 0 * x + 2.72, P, steps=n, gap=0.032 if h == 0.08 else 0.008, start=None if h == 0.08 else finer(U0, X, U)); U0 = U; print(U.shape, 'a step', round((time.time() - t) / n, 4), 'speed', round(v, 3), X.min((0, 1)).round(2), X.max((0, 1)).round(2))
