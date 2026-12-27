"""Weathering of the terrain-core houses, worked out from their shape: where water runs, where it splashes, where plaster breaks off. All on the second UV set:
  <name>_VFX   R = dust lying on ledges, sills, tops and against the foot; G = plaster gone (corners, edges, openings, foot); the material shows the layer below there
  <name>_MCR   overlay on the colour, 0.5 = nothing: run-off below parapets, sills and beams, damp foot, soot over some openings, bleached tops, repairs in another clay; alpha = roughness, neutral
  <name>_NMO   relief: broken edges of the plaster with their thickness, eroded foot, uneven hand-laid surface, repairs; alpha = shade in the broken edges
make(name, parts, extra, out, ...): parts = [(mesh .npz, slot, openness .npy from ah_open.py)], extra = slots of the same models that shed water (beams, shutters, roofs)"""
import os
import numpy as np
from PIL import Image, ImageFilter
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def raster(npz, slot, R):
    """position and normal of every texel of the second UV set"""
    Z = np.load(npz); F = Z['F'][Z['M'] == slot]; P = Z['P']; U = Z['U1'] * R; a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; N = unit(-np.cross(b - a, c - a))
    out = np.zeros((R, R, 6), np.float32); hit = np.zeros((R, R), bool)
    for t, f in enumerate(F):
        u = U[f]; x0, y0 = np.floor(u.min(0) - 0.5).astype(int); x1, y1 = np.ceil(u.max(0) + 0.5).astype(int); x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, R), min(y1, R)
        d = (u[1, 1] - u[2, 1]) * (u[0, 0] - u[2, 0]) + (u[2, 0] - u[1, 0]) * (u[0, 1] - u[2, 1])
        if x1 <= x0 or y1 <= y0 or abs(d) < 1e-6: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5); w0 = ((u[1, 1] - u[2, 1]) * (X - u[2, 0]) + (u[2, 0] - u[1, 0]) * (Y - u[2, 1])) / d; w1 = ((u[2, 1] - u[0, 1]) * (X - u[2, 0]) + (u[0, 0] - u[2, 0]) * (Y - u[2, 1])) / d; w2 = 1 - w0 - w1; k = (w0 > -0.02) & (w1 > -0.02) & (w2 > -0.02)
        if not k.any(): continue
        p = w0[..., None] * P[f[0]] + w1[..., None] * P[f[1]] + w2[..., None] * P[f[2]]; out[y0:y1, x0:x1][k] = np.concatenate([p[k], np.broadcast_to(N[t], (int(k.sum()), 3))], 1); hit[y0:y1, x0:x1] |= k
    return out, hit


def spread(a, hit, n=10):
    """fill the gaps between the islands from their edges, so that no seam shows in the small mips"""
    a, hit = a.copy(), hit.copy()
    for _ in range(n):
        s = np.zeros_like(a); c = np.zeros(hit.shape, np.float32)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)): h = np.roll(hit, (dy, dx), (0, 1)); s += np.roll(a, (dy, dx), (0, 1)) * h[..., None]; c += h
        n_ = ~hit & (c > 0); a[n_] = s[n_] / c[n_][:, None]; hit |= n_
    return a


def scan(tif, blur=0, size=1024):
    """a photo as a break-up pattern, 0..1 with its mean at 0.5"""
    a = Image.open(tif).convert('L').resize((size, size)); a = np.asarray(a.filter(ImageFilter.GaussianBlur(blur)) if blur else a, np.float32) / 255; return np.clip((a - a.mean()) / (a.std() * 4) + 0.5, 0, 1)


def look(pat, P, N, size):
    """the pattern laid on the walls in metres, from the side the wall faces most"""
    n = pat.shape[0]; ax = np.abs(N).argmax(1); u = np.where(ax == 0, P[:, 2], P[:, 0]); v = np.where(ax == 1, P[:, 2], P[:, 1]); return pat[(v / size * n).astype(int) % n, (u / size * n).astype(int) % n]


def noise(P, size, seed, octaves=1):
    """soft noise in space, 0..1 around 0.5; size = metres per wave, one number or one per axis. Runs on around corners because it knows nothing of the UVs"""
    r = np.zeros(len(P), np.float32); amp, tot = 1.0, 0.0; size = np.broadcast_to(np.asarray(size, float), 3); Q = (P / size).astype(np.float32)
    for o in range(octaves):
        T = np.random.default_rng(seed * 97 + o).random(32768).astype(np.float32); q = Q * 2 ** o + np.float32(11.3 * (seed % 89 + o)); i = np.floor(q); f = q - i; f = f * f * (3 - 2 * f); i = i.astype(np.int32); a = [((i[:, k] & 31) << s, ((i[:, k] + 1) & 31) << s) for k, s in ((0, 10), (1, 5), (2, 0))]; x, y, z = f.T
        g = lambda u, v: (lambda m, n: m + z * (n - m))(T[a[0][u] + a[1][v] + a[2][0]], T[a[0][u] + a[1][v] + a[2][1]]); h = lambda u: (lambda m, n: m + y * (n - m))(g(u, 0), g(u, 1)); m = h(0); r += amp * (m + x * (h(1) - m)); tot += amp; amp *= 0.5
    return r / np.float32(tot)


def below(P, S, cell, reach=8.0, sign=1):
    """metres down from each point P to the nearest of the points S above it (sign -1: up from the nearest one below), 'reach' where there is none"""
    if not len(S): return np.full(len(P), reach, np.float32)
    lo = np.minimum(S.min(0), P.min(0)) - 1; key = lambda Q, dx=0, dz=0: ((np.floor((Q[:, 0] - lo[0]) / cell) + dx) * 4096 + np.floor((Q[:, 2] - lo[2]) / cell) + dz) * 1000.0
    h = (S[:, 1] if sign > 0 else -S[:, 1]) + 100; K = np.sort(np.unique(np.round(np.concatenate([key(S, a, b) + h for a in (-1, 0, 1) for b in (-1, 0, 1)]), 2))); q = (P[:, 1] if sign > 0 else -P[:, 1]) + 100 - 0.03; k = key(P) + q
    i = np.minimum(np.searchsorted(K, k), len(K) - 1); d = K[i] - k; return np.where((d >= 0) & (d < reach), d, reach).astype(np.float32)


def sample(P, F, step):
    """points spread over triangles"""
    if not len(F): return np.zeros((0, 3))
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; A = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2; n = np.minimum(np.ceil(A / step ** 2).astype(int) + 1, 4000); i = np.repeat(np.arange(len(F)), n); r = np.random.default_rng(1).random((len(i), 2)); f = r.sum(1) > 1; r[f] = 1 - r[f]
    return a[i] + (b - a)[i] * r[:, :1] + (c - a)[i] * r[:, 1:]


def edges(P, F):
    """points along the outward corners of the walls (and which of them are the upper edge of an opening)"""
    q, inv = np.unique(np.round(P * 200).astype(int), axis=0, return_inverse=True); inv = inv.ravel(); G = inv[F]; V = q / 200.0; N = -np.cross(V[G[:, 1]] - V[G[:, 0]], V[G[:, 2]] - V[G[:, 0]]); ok = np.linalg.norm(N, axis=1) > 1e-7; G, N = G[ok], unit(N[ok]); C = V[G].mean(1)
    E = np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]]); T = np.tile(np.arange(len(G)), 3); k = np.sort(E, 1); k = k[:, 0] * len(V) + k[:, 1]; o = np.argsort(k, kind='stable'); k, T, E = k[o], T[o], E[o]; s = np.where(k[1:] == k[:-1])[0]; t0, t1 = T[s], T[s + 1]; e = E[s]
    cx = ((N[t0] * (C[t1] - C[t0])).sum(1) < -1e-4) & ((N[t0] * N[t1]).sum(1) < 0.72); m = np.minimum(N[t0][:, 1], N[t1][:, 1]) < -0.6; W = np.maximum(1 - np.abs(N[t0][:, 1]), 1 - np.abs(N[t1][:, 1])) > 0.6
    pts = lambda a, b: a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.05) + 1))[:, None]; st = lambda x: np.concatenate(x) if x else np.zeros((0, 3)); out = [pts(V[i], V[j]) for i, j in e[cx]]
    head = {}; L_ = e[cx & m & W]                             # door and window heads: the edges that hang together and are 0.5 to 2.2 m long; anything longer is a cornice
    def find(i):
        while head.setdefault(i, i) != i: i = head[i]
        return i
    for i, j in L_: head[find(i)] = find(j)
    g = {}; [g.setdefault(find(i), []).append((i, j)) for i, j in L_]; lint = []
    for es in g.values():
        v = V[np.unique(es)]; w = np.linalg.norm(np.ptp(v[:, [0, 2]], 0))
        if 0.5 < w < 2.2 and np.ptp(v[:, 1]) < 0.4: c = v.mean(0); lint += [c + (pts(V[i], V[j]) - c) * (0.75, 1, 0.75) for i, j in es]
    return st(out), st(lint)


def near(P, S, sigma):
    """1 on the points S, fading out over about 2 sigma metres"""
    if not len(S): return np.zeros(len(P), np.float32)
    v = sigma / 2.5; lo = np.minimum(S.min(0), P.min(0)) - 4 * sigma; n = np.ceil((np.maximum(S.max(0), P.max(0)) + 4 * sigma - lo) / v).astype(int) + 2; g = np.zeros(n, np.float32); i = np.round((S - lo) / v).astype(int); g[i[:, 0], i[:, 1], i[:, 2]] = 1
    for ax in range(3):
        for _ in range(3): c = np.cumsum(np.concatenate([np.zeros_like(np.take(g, [0], ax)), g], ax), ax); r = 2; m = g.shape[ax]; hi, lo_ = np.minimum(np.arange(m) + r + 1, m), np.maximum(np.arange(m) - r, 0); g = (np.take(c, hi, ax) - np.take(c, lo_, ax)) / 5
    q = (P - lo) / v; i = np.floor(q).astype(int); f = (q - i).astype(np.float32); r = 0
    for c in range(8): d = (c & 1, c >> 1 & 1, c >> 2 & 1); r = r + np.prod([f[:, k] if d[k] else 1 - f[:, k] for k in range(3)], 0) * g[i[:, 0] + d[0], i[:, 1] + d[1], i[:, 2] + d[2]]
    return np.clip(r / 0.038, 0, 1.6)                          # a straight edge comes out at about 1


def make(name, parts, extra, out, pat, size=2048, off=0.10, streak=1.0, soot=0.5, damp=1.0, repair=1.0, foot=1.0, top=1.0, thick=0.018, rise=1.0, brown=False, stain=0.55, paint=(), seed=1):
    R = size; A = np.zeros((R, R, 7), np.float32); H = np.zeros((R, R), bool); src, bm, Eg, Li = [], [], [], []; du = np.zeros((R, R), np.float32)
    for m, (npz, slot, op) in enumerate(parts):
        a, h = raster(npz, slot, R); o = np.asarray(Image.fromarray(np.load(op).astype(np.float32)).resize((R, R), Image.BILINEAR)); n = h & ~H; A[n] = np.concatenate([a, o[..., None]], 2)[n]; A[n, 0] += 60.0 * m; H |= h
        Z = np.load(npz); F = Z['F'][Z['M'] == slot]; P_ = Z['P'] + [60.0 * m, 0, 0]; e, l = edges(P_, F); Eg.append(e); Li.append(l)
        for s in extra[m] if m < len(extra) else (): bm.append(sample(P_, Z['F'][Z['M'] == s], 0.05))
    st = lambda x: np.concatenate(x) if x else np.zeros((0, 3)); V = A[H]; P, N, o = V[:, :3].astype(float), V[:, 3:6], V[:, 6]; y = P[:, 1]; h = np.maximum(y, 0); wall = 1 - ss(0.45, 0.8, np.abs(N[:, 1])); up = ss(0.55, 0.85, N[:, 1]); outer = ss(0.07, 0.24, o)
    S = P[N[:, 1] > 0.6]; S = S[np.random.default_rng(2).permutation(len(S))[:400000]]; bm, Eg, Li = st(bm), st(Eg), st(Li); fine = look(pat, P, N, 1.1); mid = look(pat, P, N, 3.3)
    # water: narrow streaks that keep their place on the way down, of different length, under every ledge, sill, parapet and beam
    # every run wanders a little, has its own width and dries up in places: no comb of equal stripes (user, 2026-12-26)
    Pw = P + np.column_stack([a := 0.10 * (noise(P, (0.7, 0.55, 0.7), 60 + seed, 2) - 0.5), 0 * a, a]); wide = noise(P, (2.3, 5, 2.3), 61 + seed); dry = ss(0.30, 0.62, noise(P, (0.35, 0.8, 0.35), 62 + seed, 2))
    lane = (0.25 + 0.6 * wide) * noise(Pw, (0.34, 3.4, 0.34), 63 + seed) + (0.75 - 0.6 * wide) * (0.6 * noise(Pw, (0.15, 2.2, 0.15), 3 + seed) + 0.4 * noise(Pw, (0.05, 1.1, 0.05), 5 + seed)); L = 0.35 + 2.4 * max(streak, 1) * noise(P, (0.4, 9, 0.4), 6 + seed) ** 2.2; group = noise(P, (1.6, 6, 1.6), 7 + seed)
    d1 = below(P, S, 0.12); d2 = below(P, bm, 0.07); run = lambda d, l: np.exp(-(d / l) ** 1.3) * ss(0.0, 0.05, d) * (d < 7.9)
    st1 = ss(0.46 - 0.06 * streak, 0.74 - 0.06 * streak, lane + 0.75 * (group - 0.50)) * (0.35 + 0.65 * dry) * run(d1, L) + 0.35 * np.exp(-d1 / 0.10) * (d1 < 7.9); st2 = ss(0.34, 0.60, lane) * run(d2, 0.45 * L + 0.25); wet = np.clip((st1 + 0.8 * st2) * (0.70 + 0.6 * fine), 0, 1.1) * wall * outer * min(streak, 1.3)
    # the foot: splash with an uneven upper edge, darkest just under it
    hs = 0.08 + 0.75 * rise * noise(P, (0.9, 30, 0.9), 8 + seed, 4) + 0.12 * (fine - 0.5); zone = ss(1.15, 0.65, h / hs) * outer * wall * damp * (y > -1)
    # plaster off: a field of patches, likelier on corners, round openings, at the foot and under the parapet; 'off' = share of the outer walls
    E = near(P, Eg, 0.16); f = 0.80 * noise(P, (1.5, 1.1, 1.5), 10 + seed, 3) + 0.20 * noise(P, 0.34, 14 + seed, 2) + 0.012 * (fine - 0.5) + 0.02 * (mid - 0.5); g = f + 0.42 * (noise(P, (5.5, 4.0, 5.5), 12 + seed) - 0.5) + 0.11 * np.minimum(E, 1.2) + 0.13 * np.minimum(wet, 1) + 0.16 * foot * ss(1.0, 0.0, h / (0.30 + 0.5 * noise(P, (1.7, 30, 1.7), 9 + seed, 2))) * (y > -1) + 0.05 * run(d1, 0.5) - 0.12 * (1 - outer); w = (wall > 0.5) & (outer > 0.5) & (y > 0.03)
    T = np.quantile(g[w], 1 - off) if w.any() and off > 0 else 9.0; gone = g - T; bare = ss(-0.003, 0.009, gone) * wall; lip = np.exp(-(gone / 0.011) ** 2) * ss(-0.007, 0.001, gone) * wall                                           # 0.01 of the field is about a centimetre
    fix = noise(P, (1.5, 1.1, 1.5), 20 + seed, 3) + 0.03 * (fine - 0.5); tf = np.quantile(fix[w], 1 - 0.05 * repair) if w.any() and repair > 0 else 9.0; fixed = ss(tf - 0.012, tf + 0.030, fix) * wall * (1 - bare); kind = noise(P, 4.0, 24 + seed)
    so = np.zeros(len(P), np.float32)
    if soot and len(Li): u = below(P, Li, 0.16, 8.0, -1); so = np.exp(-(u / 0.75) ** 1.4) * (u < 7.9) * outer * ss(0.62 - 0.2 * soot, 0.70 - 0.2 * soot, noise(P, (1.9, 40, 1.9), 30 + seed)) * wall * (0.45 + 0.8 * noise(P, (0.22, 0.5, 0.22), 31)) * ss(0.9, 1.4, h)
    dust = np.clip(up * outer * top * (0.62 + 0.55 * mid) + 0.55 * np.exp(-h / 0.16) * outer * wall * foot * (y > -1) + 0.10 * bare + 0.45 * up * (1 - outer), 0, 1)
    hi = max(2.5, float(np.percentile(y[w], 97)) if w.any() else 2.5); eave = ss(0.75, 0.35, o) * outer * wall; sun = ss(0.35 * hi, hi, y) * (1 - eave) * wall
    c = np.ones((len(P), 3), np.float32); mul = lambda a, col: np.multiply(c, 1 + a[:, None] * (np.asarray(col, np.float32) - 1), out=c)
    mul(sun * (0.7 + 0.6 * mid), (1.10, 1.11, 1.13)); mul(eave, (0.88, 0.86, 0.84)); mul(np.clip(noise(P, (3.2, 1.6, 3.2), 40 + seed, 2) * 2.4 - 0.7, 0, 1) * wall, (0.94, 0.92, 0.89)); mul(fixed * (kind > 0.5), (1.05, 1.04, 1.03)); mul(fixed * (kind <= 0.5), (0.94, 0.935, 0.93))
    mul(zone * (0.65 + 0.7 * mid), (0.70, 0.60, 0.50) if brown else (0.76, 0.735, 0.71)); mul(zone * ss(0.72, 1.0, h / hs), (0.88, 0.87, 0.86)); mul(np.clip(wet, 0, 1) * stain, (0.52, 0.41, 0.31) if brown else (0.52, 0.46, 0.40)); mul(np.clip(so, 0, 1), (0.22, 0.20, 0.19)); mul(lip * 0.5, (0.72, 0.68, 0.64)); mul((1 - outer) * (1 - up) * soot, (0.86, 0.83, 0.79))
    for img, ch, col in paint:                                 # colour washed out of painted bands, running down below them
        k = np.asarray(Image.open(img).convert('RGB').resize((R, R), Image.BILINEAR), np.float32)[..., ch][H] / 255; d = below(P, P[(k > 0.6) & (wall > 0.5)][::7], 0.06); mul(np.clip(ss(0.40, 0.66, lane) * run(d, 0.9 * L + 0.2) * (k < 0.4) * wall * 1.1, 0, 1), col)
    # height in metres: the plaster stands proud of what lies bare, repairs a little higher, hand-laid unevenness
    hgt = -thick * ss(-0.005, 0.017, gone) * wall + 0.003 * fixed + (0.018 * (noise(P, (0.75, 0.6, 0.75), 50 + seed, 3) - 0.5) * wall - 0.012 * zone * (noise(P, 0.16, 52, 2)) + 0.003 * (fine - 0.5)) * (1 - 0.8 * bare)
    ful = lambda v: (lambda b: (b.__setitem__(H, v), b)[1])(np.zeros((R, R) + np.shape(v)[1:], np.float32)); B = spread(ful(np.column_stack([hgt, dust, bare, c * 0.5, lip, o, P])), H); q = B[..., 8:11]; X = lambda a, ax: np.roll(a, -1, ax) - np.roll(a, 1, ax)
    n = []
    for ax in (1, 0): m = np.linalg.norm(X(q, ax), axis=2); n.append(np.where((m > 1e-4) & (m < 0.4), X(B[..., 0], ax) / np.maximum(m, 1e-4), 0))                                                                        # slope per metre along u and down v; a jump to another island gives none
    k = unit(np.dstack([-np.clip(n[0], -1.2, 1.2), np.clip(n[1], -1.2, 1.2), np.ones((R, R))])); ao = np.clip(1 - 0.45 * B[..., 6] * (B[..., 0] < -0.3 * thick) - 0.25 * ss(0.3, 0.05, B[..., 7]), 0, 1)
    os.makedirs(out, exist_ok=True); im = lambda a, n_, r: Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)).resize((r, r), Image.BOX).save(os.path.join(out, name + n_), compression='tiff_lzw')
    B[..., 3:6] = np.where(B[..., 3:6].sum(2, keepdims=True) == 0, 0.5, B[..., 3:6])          # what no wall uses stays neutral: ruins and spare parts may reach into it
    im(np.dstack([B[..., 1], B[..., 2], np.zeros((R, R)), np.ones((R, R))]), '_VFX.tif', R); im(np.dstack([np.clip(B[..., 3:6], 0.05, 0.95), np.full((R, R), 0.5)]), '_MCR.tif', 1024); im(np.dstack([k[..., 0] * 0.5 + 0.5, 0.5 - 0.5 * k[..., 1], np.zeros((R, R)), ao]), '_NMO.tif', R)
    a = w if w.any() else np.ones(len(P), bool); return dict(outer=float(w.mean()), bare=float(bare[a].mean()), wet=float((wet[a] > 0.25).mean()), damp=float((zone[a] > 0.3).mean()), soot=float((so[a] > 0.2).mean()), dust=float((dust > 0.3).mean()), factor=float(c[a].mean()))
