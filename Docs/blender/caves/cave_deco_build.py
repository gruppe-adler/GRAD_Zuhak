"""cave_deco_build.py - the cave decoration set: 8 kinds x 3 sizes, each its own model with LOD0-2 and (not for straws and curtains) a UTM_ collider.

  blender --factory-startup -b --python-exit-code 1 --python cave_deco_build.py -- <out folder OUTSIDE the addon> [name filter]

Frame: origin on the surface the piece is attached to, +z up. Ceiling pieces (Stalactite, Straws, Curtain) hang down from z = 0; floor pieces stand on z = 0;
columns stand on z = 0 and end at their height. The root reaches ~0.12 m past the plane so an uneven wall or floor hides the base.
One material slot "TT_Island" = the island material (MatPBRMulti, mask coordinate on UV2: u = zone, tip 0.1 .. root 0.75 .. pad 0.9)."""
import json, math, os, re, sys
import bpy, bmesh
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, 'cave_mouth.py'), encoding='utf-8').read()
exec(_src[_src.index('CORNERS = np.array'):_src.index('\ndef ', _src.index('def surface_nets(') + 10)])

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
ONLY = argv[1] if len(argv) > 1 else ''
os.makedirs(OUT, exist_ok=True)
UV_F = 0.0205
MAT = 'TT_Island'
RATIOS = (0.45, 0.18)


def vnoise(x, y, z, seed):
    """value noise in [-1, 1], broadcasting"""
    x, y, z = np.broadcast_arrays(x, y, z)
    ix, iy, iz = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64), np.floor(z).astype(np.int64)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)

    def h(a, b, c):
        n = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791) ^ (seed * 2654435761)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF) / 32767.5 - 1.0
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                out = out + h(ix + dx, iy + dy, iz + dz) * (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
    return out


def smax(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


class El:
    """one formation: axis p0 -> p1 (bent), radius r0 at the root to r1 at the tip"""
    def __init__(s, p0, p1, r0, r1, rng, taper=1.0, flare=0.0, ridge=0.12):
        s.p0, s.p1 = np.array(p0, float), np.array(p1, float)
        s.r0, s.r1, s.taper, s.flare, s.ridge = r0, r1, taper, flare, ridge
        s.len = float(np.linalg.norm(s.p1 - s.p0))
        s.bend = np.array([rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0]) * s.len * 0.05
        s.seed = int(rng.integers(1, 1 << 20))
        s.uoff, s.voff = rng.uniform(), rng.uniform()

    def axis(s, t):
        return s.p0 + np.multiply.outer(t, s.p1 - s.p0) + np.multiply.outer(np.sin(np.pi * t), s.bend)

    def radius(s, t):
        r = s.r1 + (s.r0 - s.r1) * np.power(np.clip(1 - t, 0, 1), s.taper) + s.flare * np.exp(-t * s.len / (0.6 * s.r0 + 0.05))
        k = math.sqrt(max(1.0, s.r0 / 0.16))      # thick formations get wider-spaced, relatively shallower relief, not finer crumple
        return r * (1.0 + s.ridge * vnoise(t * s.len / (0.11 * k), 0.5, 0.5, s.seed) + 0.5 * s.ridge / k ** 0.3 * vnoise(t * s.len / (0.045 * k), 2.5, 0.5, s.seed))

    def field(s, X, Y, Z):
        d = s.p1 - s.p0
        t = np.clip(((X - s.p0[0]) * d[0] + (Y - s.p0[1]) * d[1] + (Z - s.p0[2]) * d[2]) / (d @ d), 0, 1)
        bx = s.p0[0] + d[0] * t + s.bend[0] * np.sin(np.pi * t)
        by = s.p0[1] + d[1] * t + s.bend[1] * np.sin(np.pi * t)
        bz = s.p0[2] + d[2] * t
        r = s.radius(t)
        k = math.sqrt(max(1.0, s.r0 / 0.16))
        lump = (vnoise(X / (0.13 * k), Y / (0.13 * k), Z / (0.19 * k), s.seed + 3) * 0.26 / k ** 0.25 + vnoise(X / (0.05 * k), Y / (0.05 * k), Z / (0.07 * k), s.seed + 9) * 0.12 / k ** 0.5
                + vnoise(X / (0.3 * k), Y / (0.3 * k), Z / (0.035 * k), s.seed + 17) * 0.09 / k ** 0.3
                + (vnoise(X / (0.1 * k), Y / (0.1 * k), Z / (1.1 * k), s.seed + 23) * 0.2 if k > 1.0 else 0.0))      # flowstone ribs running down
        return r * (1.0 + lump) - np.sqrt((X - bx) ** 2 + (Y - by) ** 2 + (Z - bz) ** 2)


def mound(X, Y, Z, x, y, z, a, c, seed):
    q = np.sqrt(((X - x) / a) ** 2 + ((Y - y) / (0.75 * a)) ** 2 + ((Z - z) / c) ** 2)
    return (1 - q + 0.55 * vnoise(X / (0.4 * a), Y / (0.4 * a), Z / (0.4 * a), seed) + 0.25 * vnoise(X / (0.16 * a), Y / (0.16 * a), Z / (0.16 * a), seed + 5)) * min(a, c)


def roots(X, Y, Z, els, z, sign, seed, k=1.0, rise=0.3):
    """one lumpy foot under each formation; sign: +1 the rock is above (ceiling), -1 below"""
    F = None
    for i, e in enumerate(els):
        f = mound(X, Y, Z, e.p0[0], e.p0[1], z + sign * rise * e.r0, k * e.r0 * 1.9, k * e.r0 * 1.1, seed + i)
        F = f if F is None else smax(F, f, 0.06)
    return F


def grid(lo, hi, h):
    xs, ys, zs = (np.arange(lo[i] - 3 * h, hi[i] + 4 * h, h) for i in range(3))
    return xs[:, None, None], ys[None, :, None], zs[None, None, :], np.array([xs[0], ys[0], zs[0]])


def mesh_sdf(F, h, origin):
    F = np.array(F, np.float32)
    F[0], F[-1], F[:, 0], F[:, -1], F[:, :, 0], F[:, :, -1] = -1, -1, -1, -1, -1, -1
    V, T = surface_nets(F, h, origin)
    par = np.arange(len(V))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in T:
        for q in (b, c):
            ra, rq = find(a), find(q)
            if ra != rq:
                par[ra] = rq
    root = np.array([find(a) for a in T[:, 0]])
    ids, count = np.unique(root, return_counts=True)
    T = T[np.isin(root, ids[count >= 400])]
    used = np.unique(T)
    remap = np.full(len(V), -1)
    remap[used] = np.arange(len(used))
    return V[used], remap[T]


# ---------------------------------------------------------------------------- kinds
def cluster(rng, n, spread, length, radius, down, root):
    """a group of cones: one leader, the others shorter, off centre and not evenly spaced"""
    els = []
    base = rng.uniform(0, math.tau)
    for i in range(n):
        k = 1.0 if i == 0 else rng.uniform(0.25, 0.65)
        a = base + i * 2.4 + rng.uniform(-0.6, 0.6)
        d = 0.0 if i == 0 else spread * rng.uniform(0.35, 1.0)
        x, y = d * math.cos(a), d * math.sin(a)
        L = length * k
        lean = 0.0 if i == 0 else 0.07 * L
        sgn = -1.0 if down else 1.0
        els.append(El((x, y, -sgn * root), (x + rng.uniform(-lean, lean), y + rng.uniform(-lean, lean), sgn * L),
                      radius * (0.55 + 0.45 * k) * rng.uniform(0.85, 1.15), radius * (0.07 if down else 0.3) * rng.uniform(0.8, 1.2), rng,
                      taper=rng.uniform(1.1, 1.7) if down else rng.uniform(0.7, 1.1), flare=radius * 0.45))
    return els


def build_flowstone(size, rng):
    """flowstone running down a wall: ribs of different height that leave the rock at the top and spread into an apron on the floor.
    Frame: the wall is the plane y = 0 (rock at y < 0, the room at y > 0), the floor z = 0."""
    H, W, n = ((1.3, 1.0, 4), (2.4, 1.7, 5), (3.8, 2.6, 7), (5.8, 3.8, 9))[size]
    seed = int(rng.integers(1, 1 << 20))
    lead = int(rng.integers(1, n - 1))
    els = []
    for i in range(n):
        x = -W / 2 + W * (i + 0.5 + rng.uniform(-0.3, 0.3)) / n
        top = H * (0.95 if i == lead else rng.uniform(0.25, 0.7))
        r = W / n * rng.uniform(0.55, 0.95) * (1.25 if i == lead else 1.0)
        e = El((x + rng.uniform(-0.1, 0.1) * W, r * rng.uniform(0.0, 0.35), -0.05), (x, -r * 0.9, top), r * 0.8, r * 0.25, rng, taper=rng.uniform(0.8, 1.3), flare=r * 0.35, ridge=0.1)
        els.append(e)
    h = max(0.015, min(0.05, W / n / 9.0))
    lo = np.array([-W / 2 - 0.5, -0.6, -0.2])
    hi = np.array([W / 2 + 0.5, max(e.r0 for e in els) * 2.6 + 0.3, H + 0.2])
    X, Y, Z, origin = grid(lo, hi, h)
    F = None
    for e in els:
        f = e.field(X, Y, Z)
        F = f if F is None else smax(F, f, 0.14 * W / n + 0.03)
    # the sheet: folds running down, thicker towards the floor, its upper edge ragged and thinning out into the wall
    top = H * np.clip(0.72 + 0.4 * vnoise(X / (0.22 * W), 0.5, 0.5, seed + 50) + 0.12 * vnoise(X / (0.08 * W), 1.5, 0.5, seed + 51), 0.3, 1.0)
    top = top * np.clip(1.0 - np.abs(2.0 * X / W) ** 4, 0.0, 1.0)
    low = np.clip(1.0 - Z / np.maximum(top, 0.05), 0.0, 1.0)
    fold = np.abs(vnoise(X / (0.11 * W) + 0.6 * vnoise(Z / (0.35 * H), 2.5, 0.5, seed + 52), Z / (0.9 * H), 0.5, seed + 53))
    T_ = 0.11 * W + 0.05
    thick = T_ * (0.15 + 0.9 * low ** 0.7 + 0.8 * fold * (0.3 + low))
    sheet = np.minimum(np.minimum(thick - Y, (top - Z) * 0.6), W / 2 - np.abs(X))
    F = smax(F, sheet, 0.06)
    for i, e in enumerate(els):
        F = smax(F, mound(X, Y, Z, e.p0[0], e.p0[1], 0.0, e.r0 * 1.5, e.r0 * 0.5, seed + i), 0.08)
    F = np.minimum(np.minimum(F, Z + 0.12), Y + 0.45)       # nothing under the floor, nothing deep in the wall
    V, T = mesh_sdf(F, h, origin)
    return V, T, els


def variant(v, size, down, rng):
    """other growth habits. The first element stays on the pivot's axis, so stalactite and stalagmite still meet on one line."""
    sgn = -1.0 if down else 1.0
    L = ((0.45, 0.9, 1.6, 3.0, 4.8), (0.4, 0.8, 1.45, 2.6, 4.2))[0 if down else 1][size]
    R = ((0.075, 0.13, 0.2, 0.36, 0.56), (0.11, 0.17, 0.27, 0.48, 0.72))[0 if down else 1][size]
    spread = (0.28, 0.5, 0.85, 1.25, 1.8)[size]
    parts = []                                    # x, y, length, root radius, tip radius / root radius, lean
    if v == 'E':                                  # one fat knobbed trunk of stacked drip plates, a few knuckles at its foot
        parts.append((0.0, 0.0, L, R * 1.7, 0.5, 0.0))
        for i in range(3):
            a, d = i * 2.2 + rng.uniform(-0.5, 0.5), R * rng.uniform(1.6, 2.4)
            parts.append((d * math.cos(a), d * math.sin(a), L * rng.uniform(0.1, 0.3), R * rng.uniform(0.7, 1.1), 0.6, 0.05))
    elif v == 'D' and down:                       # chandelier: a ring of teeth of nearly one length round a short middle
        parts.append((0.0, 0.0, L * 0.45, R * 1.5, 0.15, 0.0))
        for i in range(6 + size):
            a, d = i * math.tau / (6 + size) + rng.uniform(-0.25, 0.25), spread * rng.uniform(0.55, 0.9)
            parts.append((d * math.cos(a), d * math.sin(a), L * rng.uniform(0.5, 0.85), R * rng.uniform(0.45, 0.75), 0.08, 0.03))
    elif v == 'B' and not down:                     # low fat bosses, blunt heads
        parts.append((0.0, 0.0, L * 0.6, R * 1.9, 0.6, 0.0))
        for i in range(2 + size):
            a, d = i * 2.4 + rng.uniform(-0.7, 0.7), spread * rng.uniform(0.5, 1.0)
            parts.append((d * math.cos(a), d * math.sin(a), L * rng.uniform(0.15, 0.45), R * rng.uniform(0.9, 1.6), rng.uniform(0.5, 0.75), 0.05))
    elif v == 'C' and not down:                   # one or two slender spires, much taller than their foot
        parts.append((0.0, 0.0, L * 1.55, R * 0.65, 0.45, 0.0))
        parts.append((spread * 0.55, spread * rng.uniform(-0.3, 0.3), L * rng.uniform(0.6, 1.0), R * 0.5, 0.45, 0.1))
    elif v == 'D' or (v == 'B' and down):         # along a crack: a ragged line, heights all different
        parts.append((0.0, 0.0, L, R * (0.55 if down else 0.8), 0.1 if down else 0.35, 0.0))
        for i in range(5 + 2 * size):
            x = spread * rng.uniform(0.2, 1.7) * (1 if i % 2 else -1)
            parts.append((x, rng.uniform(-0.06, 0.06) + x * 0.15, L * rng.uniform(0.12, 0.7), R * rng.uniform(0.3, 0.65), 0.1 if down else 0.35, 0.04))
    else:                                         # stalactite C: one heavy carrot with a couple of runts
        parts.append((0.0, 0.0, L * 1.25, R * 1.9, 0.12, 0.0))
        for i in range(2):
            a, d = rng.uniform(0, math.tau), R * rng.uniform(1.6, 2.6)
            parts.append((d * math.cos(a), d * math.sin(a), L * rng.uniform(0.15, 0.35), R * rng.uniform(0.5, 0.8), 0.1, 0.03))
    els = []
    for x, y, ln, r, tip, lean in parts:
        k = lean * ln
        els.append(El((x, y, -sgn * 0.06), (x + rng.uniform(-k, k) if k else x, y + rng.uniform(-k, k) if k else y, sgn * ln), r, r * tip, rng,
                      taper=rng.uniform(1.1, 1.7) if down else rng.uniform(0.6, 1.1), flare=r * 0.3, ridge=0.34 if v == 'E' else 0.12))
    return els, spread + R, R * 0.75


def build_sdf(kind, size, rng):
    seed = int(rng.integers(1, 1 << 20))
    base = kind.rstrip('BCDE')
    v, kind = kind[len(base):], base
    if v and kind in ('Stalactite', 'Stalagmite'):
        down = kind == 'Stalactite'
        els, pa, pc = variant(v, size, kind == 'Stalactite', rng)
    elif kind in ('Stalactite', 'Stalagmite'):
        down = kind == 'Stalactite'
        n, spread, length, radius = (((4, 0.22, 0.5, 0.075), (5, 0.38, 0.95, 0.13), (6, 0.55, 1.65, 0.2), (7, 0.85, 3.0, 0.36), (8, 1.25, 4.8, 0.56)) if down
                                     else ((4, 0.25, 0.4, 0.11), (4, 0.42, 0.8, 0.17), (5, 0.65, 1.45, 0.27), (6, 1.0, 2.6, 0.48), (7, 1.45, 4.2, 0.72)))[size]
        els = cluster(rng, n, spread, length, radius, down, 0.06)
        pa, pc = spread + radius, radius * 0.75
    elif kind == 'Candles':
        n, spread = ((7, 0.3), (12, 0.5), (18, 0.75))[size]
        els = []
        for i in range(n):
            a, d = rng.uniform(0, math.tau), spread * math.sqrt(rng.uniform(0.02, 1))
            x, y, L = d * math.cos(a), d * math.sin(a), rng.uniform(0.08, 0.22 + 0.1 * size) * (1.2 - d / spread * 0.6)
            r = rng.uniform(0.028, 0.055)
            els.append(El((x, y, -0.04), (x + rng.uniform(-0.02, 0.02), y + rng.uniform(-0.02, 0.02), L), r, r * 0.65, rng, taper=0.6, flare=r * 0.8, ridge=0.18))
        pa, pc = spread * 1.05, 0.09
    elif kind == 'Column':
        H, r = ((2.2, 0.17), (3.1, 0.27), (4.2, 0.4), (6.0, 0.6), (8.5, 0.85))[size]
        mid = H * rng.uniform(0.42, 0.62)
        ox, oy = rng.uniform(-0.1, 0.1) * r * 3, rng.uniform(-0.1, 0.1) * r * 3
        els = [El((0, 0, -0.1), (ox, oy, mid + 0.25), r * 1.2, r * 0.7, rng, taper=1.2, flare=r * 0.45, ridge=0.09),
               El((ox * 0.4, oy * 0.4, H + 0.1), (ox, oy, mid - 0.25), r * 0.95, r * 0.65, rng, taper=1.3, flare=r * 0.15, ridge=0.09)]
        if v == 'B':                   # a bundle: two more slender shafts fused to the first
            r *= 0.75
            for e in els:
                e.r0, e.r1 = e.r0 * 0.7, e.r1 * 0.7
            for i in range(2):
                a = i * 2.6 + rng.uniform(0, 1.0)
                cx, cy = math.cos(a) * r * 1.3, math.sin(a) * r * 1.3
                els.append(El((cx, cy, -0.1), (cx * 0.5, cy * 0.5, mid + 0.2), r * 0.65, r * 0.4, rng, taper=1.2, flare=r * 0.3, ridge=0.14))
                els.append(El((cx * 0.8, cy * 0.8, H + 0.1), (cx * 0.5, cy * 0.5, mid - 0.2), r * 0.55, r * 0.35, rng, taper=1.3, ridge=0.14))
        elif v == 'C':                 # hourglass: two heavy cones that only just grew together
            els[0].r0, els[0].r1, els[0].taper = r * 1.9, r * 0.3, 1.8
            els[1].r0, els[1].r1, els[1].taper = r * 1.5, r * 0.28, 1.8
            els[0].ridge = els[1].ridge = 0.2
        for i in range(2 + size):      # ribs running down the sides
            a = rng.uniform(0, math.tau)
            top = bool(rng.integers(0, 2))
            z0, z1 = (H, H * rng.uniform(0.25, 0.55)) if top else (0.0, H * rng.uniform(0.3, 0.6))
            els.append(El((math.cos(a) * r, math.sin(a) * r, z0), (math.cos(a) * r * 0.6, math.sin(a) * r * 0.6, z1), r * 0.42, r * 0.1, rng, ridge=0.2))
        pa, pc = r * 1.8, r * 0.8
    h = max(0.012, min(0.03 if size < 3 else 0.05, max(e.r0 for e in els) / 7.0))
    lo = np.min([np.minimum(e.p0, e.p1) - (e.r0 * 2 + e.flare) for e in els], 0)
    hi = np.max([np.maximum(e.p0, e.p1) + (e.r0 * 2 + e.flare) for e in els], 0)
    lo[:2] = np.minimum(lo[:2], -pa * 1.2)
    hi[:2] = np.maximum(hi[:2], pa * 1.2)
    X, Y, Z, origin = grid(lo, hi, h)
    F = None
    for e in els:
        f = e.field(X, Y, Z)
        F = f if F is None else smax(F, f, 0.045)
    F = smax(F, roots(X, Y, Z, els if kind != 'Column' else els[:1], 0.0, 1.0 if kind == 'Stalactite' else -1.0, seed), 0.08)
    if kind == 'Column':
        H = (2.2, 3.1, 4.2, 6.0, 8.5)[size]
        F = smax(F, roots(X, Y, Z, els[1:2], H, 1.0, seed + 40, 0.7, 0.6), 0.05)
        F = np.minimum(np.minimum(F, Z + 0.14), H + 0.14 - Z)
    elif kind == 'Stalactite':
        F = np.minimum(F, 0.12 - Z)
    else:
        F = np.minimum(F, Z + 0.12)
    V, T = mesh_sdf(F, h, origin)
    return V, T, els


def build_gour(size, rng):
    """rimstone terraces: lobed basins at falling levels, each with a raised lip"""
    n, R = ((2, 0.55), (3, 0.95), (4, 1.45), (6, 2.3))[size]
    basins = []
    x = y = 0.0
    a = rng.uniform(0, math.tau)
    level = 0.09 * n + 0.04
    for i in range(n):
        r = R * rng.uniform(0.45, 0.62) * (1.0 - 0.08 * i)
        basins.append((x, y, r, level, int(rng.integers(1, 1 << 20))))
        a += rng.uniform(-0.8, 0.8)
        x += math.cos(a) * r * 1.15
        y += math.sin(a) * r * 1.15
        level -= rng.uniform(0.07, 0.11)
    cx, cy = np.mean([b[0] for b in basins]), np.mean([b[1] for b in basins])
    basins = [(b[0] - cx, b[1] - cy) + b[2:] for b in basins]
    ext = max(max(abs(b[0]), abs(b[1])) + b[2] * 1.5 for b in basins)
    h = 0.014 + 0.004 * size
    X, Y, Z, origin = grid((-ext, -ext, -0.12), (ext, ext, 0.09 * n + 0.12), h)
    H = np.full((X.shape[0], Y.shape[1]), -1.0)
    for bx, by, r, lv, sd in basins:
        dx, dy = X[:, :, 0] - bx, Y[:, :, 0] - by
        d = np.hypot(dx, dy) - r * (1.0 + 0.28 * vnoise(dx / (0.45 * r), dy / (0.45 * r), 0.5, sd) + 0.08 * vnoise(dx / 0.09, dy / 0.09, 0.5, sd + 1))
        inner = lv - 0.075 * np.clip((-d - 0.03) / 0.05, 0, 1) + 0.008 * vnoise(dx / 0.08, dy / 0.08, 3.5, sd)
        outer = lv - d * 1.7 - 0.02 * np.abs(vnoise(np.arctan2(dy, dx) * r / 0.07, d / 0.4, 0.5, sd + 2))
        H = np.maximum(H, np.where(d < 0, inner, outer))
    F = np.minimum(H[:, :, None] - Z, Z + 0.1)
    V, T = mesh_sdf(F, h, origin)
    return V, T, []


def build_boulders(size, rng):
    """fallen blocks: angular (cut by random planes), each sunk a little, none aligned"""
    n, R = ((3, 0.25), (5, 0.45), (6, 0.8), (7, 1.35), (8, 2.0))[size]
    rocks = []
    a = rng.uniform(0, math.tau)
    for i in range(n):
        r = R * (1.0 if i == 0 else rng.uniform(0.3, 0.7))
        a += 2.4 + rng.uniform(-0.5, 0.5)
        d = 0.0 if i == 0 else R * rng.uniform(0.8, 1.5)
        normals = rng.normal(size=(12, 3))
        normals /= np.linalg.norm(normals, axis=1)[:, None]
        rocks.append((np.array([d * math.cos(a), d * math.sin(a), r * 0.38]), normals, r * rng.uniform(0.6, 1.0, 12),
                      rng.uniform(0.75, 1.3, 3), int(rng.integers(1, 1 << 20)), r))
    h = 0.012 + 0.008 * size
    X, Y, Z, origin = grid((-2.4 * R, -2.4 * R, -0.12), (2.4 * R, 2.4 * R, 1.5 * R), h)
    F = None
    for c, normals, ds, sq, sd, r in rocks:
        px, py, pz = (X - c[0]) / sq[0], (Y - c[1]) / sq[1], (Z - c[2]) / sq[2]
        f = None
        for nv, dd in zip(normals, ds):
            g = dd - (nv[0] * px + nv[1] * py + nv[2] * pz)
            f = g if f is None else np.minimum(f, g)
        f = f + 0.07 * r * vnoise(X / (0.4 * r), Y / (0.4 * r), Z / (0.4 * r), sd) + 0.02 * r * vnoise(X / (0.1 * r), Y / (0.1 * r), Z / (0.1 * r), sd + 1)
        F = f if F is None else np.maximum(F, f)
    F = np.minimum(F, Z + 0.1)
    V, T = mesh_sdf(F, h, origin)
    return V, T, []


def build_straws(size, rng, lod):
    n, R, L = ((14, 0.18, 0.4), (26, 0.32, 0.75), (40, 0.55, 1.15), (60, 0.9, 2.0))[size]
    straws = []
    for i in range(n):
        a, d = rng.uniform(0, math.tau), R * math.sqrt(rng.uniform(0.01, 1))
        straws.append((d * math.cos(a), d * math.sin(a), L * rng.uniform(0.15, 1.0) ** 1.4, rng.uniform(0.009, 0.015),
                       rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), rng.uniform(), rng.uniform()))
    keep = sorted(straws, key=lambda s: -s[2])[:max(3, int(n * (1.0, 0.65, 0.35)[lod]))]
    sides = (6, 4, 3)[lod]
    rows = (5, 3, 2)[lod]
    V, T, UV, Z = [], [], [], []
    for x, y, ln, r, lx, ly, uo, vo in keep:
        base = len(V)
        for j in range(rows):
            t = j / (rows - 1)
            rr = r * (1.7 if j == 0 else 1.0 - 0.3 * t)
            for k in range(sides):
                th = math.tau * k / sides
                V.append((x + lx * t * t + rr * math.cos(th), y + ly * t * t + rr * math.sin(th), 0.05 - (ln + 0.05) * t))
        tip = len(V)
        V.append((x + lx, y + ly, -ln - r))
        for j in range(rows):
            t0, t1 = j / (rows - 1), min(1.0, (j + 1) / (rows - 1))
            for k in range(sides):
                a0, a1 = base + j * sides + k, base + j * sides + (k + 1) % sides
                u0, u1 = uo + k * math.tau * r / sides * UV_F, uo + (k + 1) * math.tau * r / sides * UV_F
                z0, z1 = 0.75 - 0.62 * t0, 0.75 - 0.62 * t1
                if j < rows - 1:
                    b0, b1 = a0 + sides, a1 + sides
                    for tri, uvs, zz in (((a0, b0, b1), ((u0, t0), (u0, t1), (u1, t1)), (z0, z1, z1)), ((a0, b1, a1), ((u0, t0), (u1, t1), (u1, t0)), (z0, z1, z0))):
                        T.append(tri)
                        UV.append([(u, vo - v * ln * UV_F) for u, v in uvs])
                        Z.append(zz)
                else:
                    T.append((a0, tip, a1))
                    UV.append([(u0, vo - ln * UV_F), (u0, vo - (ln + r) * UV_F), (u1, vo - ln * UV_F)])
                    Z.append((0.13, 0.08, 0.13))
    return np.array(V), np.array(T), np.array(UV), np.array(Z)


def build_curtain(size, rng, lod):
    """a folded drapery: a wavy thin sheet with an uneven lower edge, thick at the root"""
    length, drop = ((0.7, 0.45), (1.3, 0.8), (2.2, 1.25), (3.6, 2.2), (5.5, 3.4))[size]
    seed = int(rng.integers(1, 1 << 20))
    ph, bow = rng.uniform(0, math.tau), rng.uniform(0.16, 0.26) * length
    ns, nz = (((36, 11), (18, 6), (10, 4)), ((56, 15), (26, 8), (13, 4)), ((80, 20), (36, 9), (18, 5)), ((100, 24), (40, 10), (18, 5)), ((120, 30), (48, 11), (22, 5)))[size][lod]
    s = np.linspace(0, 1, ns)
    x = (s - 0.5) * length
    y = bow * np.sin(s * 4.1 + ph) + 0.09 * length * np.sin(s * 9.0 + 2 * ph) * s
    depth = drop * (0.25 + 0.75 * np.sin(np.pi * np.clip(s * 0.86 + 0.07, 0, 1)) ** 0.8) * (1.0 + 0.3 * vnoise(s * length / 0.18, 0.5, 0.5, seed) + 0.12 * vnoise(s * length / 0.07, 1.5, 0.5, seed))
    nx, ny = -np.gradient(y), np.gradient(x)
    ln = np.hypot(nx, ny)
    nx, ny = nx / ln, ny / ln
    t = np.linspace(0, 1, nz)[None, :]
    crown = 0.07 + 0.05 * vnoise(s * length / 0.2, 7.5, 0.5, seed)[:, None]
    z = crown - (depth[:, None] + crown) * t
    wave = 0.07 + 0.03 * size
    fold = (0.05 + 0.025 * size) * np.sin(x[:, None] / wave + 1.7 * np.sin(x[:, None] / (3 * wave) + ph) + t * 1.8) * (0.35 + 0.65 * np.clip(t * 1.8, 0, 1))
    ripple = 0.008 * vnoise(x[:, None] / 0.07, z / 0.05, 0.5, seed + 5)
    half = 0.018 + 0.075 * np.exp(-t * depth[:, None] / 0.12) + 0.009 * np.exp(-((1 - t) * depth[:, None] / 0.035) ** 2)
    half = half * np.clip(np.minimum(s, 1 - s)[:, None] * length / 0.07, 0.25, 1.0)
    V, T, UV, Z = [], [], [], []
    for side in (1.0, -1.0):
        off = fold + ripple + side * half
        V += list(np.stack([x[:, None] + nx[:, None] * off, y[:, None] + ny[:, None] * off, z], -1).reshape(-1, 3))
    zone = 0.75 - 0.6 * t * np.ones((ns, 1))
    vid = lambda f, i, j: f * ns * nz + i * nz + j
    uo, vo = rng.uniform(), rng.uniform()

    def quad(a, b, c, d, ij):
        for tri in ((0, 1, 2), (0, 2, 3)):
            T.append([(a, b, c, d)[k] for k in tri])
            UV.append([(uo + (x[ij[k][0]]) * UV_F, vo + z[ij[k]] * UV_F) for k in tri])
            Z.append([zone[ij[k]] for k in tri])
    for i in range(ns - 1):
        for j in range(nz - 1):
            ij = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
            quad(*[vid(0, *p) for p in ij], ij)
            quad(*[vid(1, *p) for p in ij[::-1]], ij[::-1])
    for i in range(ns - 1):         # lower and upper edge
        for j, flip in ((nz - 1, False), (0, True)):
            loop = [(vid(0, i, j), (i, j)), (vid(1, i, j), (i, j)), (vid(1, i + 1, j), (i + 1, j)), (vid(0, i + 1, j), (i + 1, j))]
            if flip:
                loop = loop[::-1]
            quad(*[p[0] for p in loop], [p[1] for p in loop])
    for j in range(nz - 1):         # the two ends
        for i, flip in ((0, False), (ns - 1, True)):
            loop = [(vid(0, i, j + 1), (i, j + 1)), (vid(0, i, j), (i, j)), (vid(1, i, j), (i, j)), (vid(1, i, j + 1), (i, j + 1))]
            if flip:
                loop = loop[::-1]
            quad(*[p[0] for p in loop], [p[1] for p in loop])
    return np.array(V), np.array(T), np.array(UV), np.array(Z)


# ---------------------------------------------------------------------------- blender objects
def make(name, V, T):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, t)) for t in T])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.get(MAT) or bpy.data.materials.new(MAT))
    return ob


def clean(ob, recalc):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def decimated(ob, tris, name, weld=True):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = c.data.name = name
    bpy.context.scene.collection.objects.link(c)
    n = len(c.data.polygons)
    if n > tris:
        m = c.modifiers.new('d', 'DECIMATE')
        m.ratio = tris / n
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(c.evaluated_get(dg))
        c.modifiers.clear()
        c.data = me
        me.name = name
    for dist in ((0.008, 0.02, 0.04, 0.07) if weld else ()):      # welding tears a baked atlas apart: not on the LODs made from LOD0
        if len(c.data.polygons) <= tris * 1.25:
            break
        bm = bmesh.new()
        bm.from_mesh(c.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(c.data)
        bm.free()
        c.data.update()
        if len(c.data.polygons) > tris:
            m = c.modifiers.new('d2', 'DECIMATE')
            m.ratio = tris / len(c.data.polygons)
            me = bpy.data.meshes.new_from_object(c.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            c.modifiers.clear()
            c.data = me
            me.name = name
    return c


def set_uv(ob, uv, zone):
    me = ob.data
    assert len(me.polygons) == len(uv)
    l1 = me.uv_layers.new(name='UVMap')
    l1.data.foreach_set('uv', np.asarray(uv, np.float32).reshape(-1))
    l2 = me.uv_layers.new(name='UVMask')
    two = np.stack([np.asarray(zone, np.float32), np.full(np.shape(zone), 0.5, np.float32)], -1)
    l2.data.foreach_set('uv', two.reshape(-1))


def project(ob, kind, els, rng):
    """UVs from position: round the axis of the nearest formation where the surface is steep, flat elsewhere; zone from the position along it"""
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    T = np.array([p.vertices[:] for p in me.polygons])
    N = np.array([p.normal[:] for p in me.polygons])
    P = V[T]
    C = P.mean(1)
    uv = np.zeros((len(T), 3, 2))
    zone = np.zeros((len(T), 3))
    if els:
        ts = np.linspace(0, 1, 40)
        dist = np.stack([np.min(np.linalg.norm(C[:, None, :] - e.axis(ts)[None], axis=2) - e.radius(ts)[None], axis=1) for e in els], 1)
        near = dist.argmin(1)
    for i in range(len(T)):
        if els and abs(N[i, 2]) < 0.6:
            e = els[near[i]]
            d = e.p1 - e.p0
            tt = np.clip((P[i] - e.p0) @ d / (d @ d), 0, 1)
            ax = e.axis(tt)
            th = np.arctan2(P[i, :, 1] - ax[:, 1], P[i, :, 0] - ax[:, 0])
            th = th[0] + (th - th[0] + np.pi) % (2 * np.pi) - np.pi
            r = max(float(e.radius(tt.mean())), 0.03)
            uv[i, :, 0] = e.uoff + th * r * UV_F
            uv[i, :, 1] = e.voff + P[i, :, 2] * UV_F
        else:
            ax_ = int(np.abs(N[i]).argmax())
            a, b = [k for k in range(3) if k != ax_]
            uv[i, :, 0] = P[i, :, a] * UV_F + 0.37 * ax_
            uv[i, :, 1] = P[i, :, b] * UV_F + 0.21 * ax_
        z = P[i, :, 2]
        if kind == 'Stalactite':
            tt = np.clip(-z / max(e.len for e in els), 0, 1)
            zone[i] = np.where(z > -0.05, 0.86, 0.75 - 0.65 * np.clip((-z - 0.05) / max(e_.len for e_ in [els[near[i]]]), 0, 1))
        elif kind in ('Stalagmite', 'Candles'):
            L = max(els[near[i]].len, 0.1)
            zone[i] = np.where(z < 0.05, 0.86, 0.75 - 0.6 * np.clip((z - 0.05) / L, 0, 1))
        elif kind == 'Column':
            H = V[:, 2].max()
            zone[i] = 0.78 - 0.4 * np.clip(np.minimum(z, H - z) / (0.3 * H), 0, 1)
        elif kind == 'Flowstone':
            zone[i] = 0.72 - 0.34 * np.clip(z / max(V[:, 2].max(), 0.1), 0, 1)
        elif kind == 'Gour':
            zone[i] = 0.12 if N[i, 2] > 0.85 else 0.55
        else:
            zone[i] = 0.95
    set_uv(ob, uv, zone)


def watertight(ob, voxel):
    """the surface-net mesh has edges shared by more than two faces; a voxel remesh gives one clean skin that reduces and bakes properly"""
    m = ob.modifiers.new('r', 'REMESH')
    m.mode, m.voxel_size, m.adaptivity, m.use_remove_disconnected = 'VOXEL', voxel, 0.0, False
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = me
    me.materials.clear()
    me.materials.append(bpy.data.materials.get(MAT) or bpy.data.materials.new(MAT))
    clean(ob, False)


def close_holes(ob):
    """the reducer can leave a pinhole where a thin bridge collapsed"""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    rim = [e for e in bm.edges if len(e.link_faces) == 1]
    if rim:
        bmesh.ops.holes_fill(bm, edges=rim, sides=12)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.to_mesh(ob.data)
    bm.free()


def drop_floating(ob):
    """a thin tip or a lump of the foot can come loose: remove every part that does not reach the surface it grows from (z = 0)"""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen, dead = set(), []
    for v0 in bm.verts:
        if v0 in seen:
            continue
        seen.add(v0)
        part, todo = [v0], [v0]
        while todo:
            v = todo.pop()
            for e in v.link_edges:
                o = e.other_vert(v)
                if o not in seen:
                    seen.add(o)
                    part.append(o)
                    todo.append(o)
        if min(v.co.z for v in part) > 0.06 or max(v.co.z for v in part) < -0.06:
            dead += part
    if dead:
        bmesh.ops.delete(bm, geom=dead, context='VERTS')
        bm.to_mesh(ob.data)
    bm.free()


def smooth(ob, angle):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(angle))
    bm.to_mesh(ob.data)
    bm.free()


SHARP = dict(Boulders=42.0, Gour=55.0)                       # degrees; everything else is rounded stone
TILE = (512, 1024, 1024, 2048, 2048)                         # atlas tile per size
RECT = ((2048, 2048), (1024, 2048), (0, 2048), (2048, 0), (0, 0))   # its corner in the atlas, pixels


def relief(kind):
    """micro relief on the dense original, baked into the normal map"""
    m = bpy.data.materials.new('HP')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    pos = nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']

    def noise(scale, squash):
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.0, 1.0, squash)
        nt.links.new(pos, mp.inputs['Vector'])
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = 1.5
        nt.links.new(mp.outputs['Vector'], n.inputs['Vector'])
        return n.outputs['Fac']

    def mix(a, wa, b, wb):
        out = []
        for s, w in ((a, wa), (b, wb)):
            x = nt.nodes.new('ShaderNodeMath')
            x.operation = 'MULTIPLY'
            nt.links.new(s, x.inputs[0])
            x.inputs[1].default_value = w
            out.append(x.outputs[0])
        add = nt.nodes.new('ShaderNodeMath')
        nt.links.new(out[0], add.inputs[0])
        nt.links.new(out[1], add.inputs[1])
        return add.outputs[0]
    if kind == 'Boulders':
        h, depth = mix(noise(5.0, 1.0), 0.65, noise(14.0, 1.0), 0.35), 0.06
    else:      # growth bands across, fine drip ribs down
        h, depth = mix(noise(5.0, 3.0), 0.45, noise(6.0, 0.15), 0.55), 0.028
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = depth
    nt.links.new(h, bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def ramp_rows():
    im = bpy.data.images.load(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave', 'Islands', 'TT_Island_MASK.tif'))
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(h, w, 4)[h // 2]


def bake(lp, hp, kind, size):
    """unique atlas on the second UV set; normal + cavity AO from the dense original, and the layer mask painted onto the atlas.
    Returns (nmo, mask) tiles; the atlas coordinates are already moved into this size's rectangle."""
    res = TILE[size]
    me = lp.data
    me.uv_layers['UVMask'].name = 'Zone'
    atlas = me.uv_layers.new(name='UVMask')
    me.uv_layers.active = atlas
    atlas.active_render = True
    bpy.ops.object.select_all(action='DESELECT')
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=4.0 / res, margin_method='FRACTION')
    bpy.ops.object.mode_set(mode='OBJECT')
    hm = relief(kind.rstrip('BCDE'))
    hp.data.materials.clear()
    hp.data.materials.append(hm)
    keep = list(me.materials)
    tm = bpy.data.materials.new('TGT')
    tm.use_nodes = True
    img = tm.node_tree.nodes.new('ShaderNodeTexImage')
    me.materials.clear()
    me.materials.append(tm)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o not in (lp, hp):
            o.hide_render = True
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('HIP', 'OPTIX', 'CUDA', 'ONEAPI'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if [d for d in prefs.devices if d.type != 'CPU']:
                for d in prefs.devices:
                    d.use = d.type != 'CPU'
                sc.cycles.device = 'GPU'
                break
        except Exception:
            continue
    sc.cycles.use_denoising = False

    def run(kind_, from_hp, **kw):
        im = bpy.data.images.new('_b', res, res, alpha=True, float_buffer=True)
        im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(np.tile(np.array((0.5, 0.5, 1.0, 1.0) if kind_ == 'NORMAL' else (1.0, 1.0, 1.0, 1.0), np.float32), res * res))
        img.image = im
        tm.node_tree.nodes.active = img
        bpy.ops.object.select_all(action='DESELECT')
        hp.select_set(from_hp)
        lp.select_set(True)
        bpy.context.view_layer.objects.active = lp
        bpy.ops.object.bake(type=kind_, use_selected_to_active=from_hp, use_clear=False, margin=6, margin_type='EXTEND', **kw)
        a = np.empty(res * res * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        return a.reshape(res, res, 4)

    cage = (0.04, 0.05, 0.07, 0.09, 0.12)[size]
    sc.cycles.samples = 8
    nrm = run('NORMAL', True, normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z', cage_extrusion=cage, max_ray_distance=cage * 2)
    nx, ny = nrm[..., 0] * 2 - 1, nrm[..., 1] * 2 - 1
    k = np.minimum(1.0, 0.85 / np.maximum(np.hypot(nx, ny), 1e-6))
    nmo = np.zeros((res, res, 4), np.float32)
    nmo[..., 0], nmo[..., 1] = 0.5 + 0.5 * nx * k, 0.5 + 0.5 * ny * k
    miss = float((nrm[..., 2] * 2 - 1 < 0.15).mean())
    nt = hm.node_tree
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.only_local = True
    ao.inputs['Distance'].default_value = 0.4
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(ao.outputs['AO'], em.inputs['Color'])
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    sc.cycles.samples = 16
    nmo[..., 3] = 0.55 + 0.45 * np.clip(run('EMIT', True, cage_extrusion=cage, max_ray_distance=cage * 2)[..., 0], 0, 1)
    # layer mask: the shared 1D ramp, looked up by the zone coordinate
    ramp = ramp_rows()
    lut = bpy.data.images.new('lut', len(ramp), 4, alpha=True)
    lut.colorspace_settings.name = 'Non-Color'
    lut.pixels.foreach_set(np.tile(ramp, (4, 1, 1)).astype(np.float32).ravel())
    mt = tm.node_tree
    tx = mt.nodes.new('ShaderNodeTexImage')
    tx.image, tx.extension = lut, 'EXTEND'
    uvn = mt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'Zone'
    mt.links.new(uvn.outputs['UV'], tx.inputs['Vector'])
    e2 = mt.nodes.new('ShaderNodeEmission')
    mt.links.new(tx.outputs['Color'], e2.inputs['Color'])
    mo = next(n for n in mt.nodes if n.type == 'OUTPUT_MATERIAL')
    mt.links.new(e2.outputs['Emission'], mo.inputs['Surface'])
    sc.cycles.samples = 4
    msk = run('EMIT', False)
    msk = msk.reshape(res // 4, 4, res // 4, 4, 4).mean((1, 3))     # the mask needs a quarter of the size
    me.materials.clear()
    for m in keep:
        me.materials.append(m)
    me.uv_layers.remove(me.uv_layers['Zone'])
    lay = me.uv_layers['UVMask']
    uv = np.empty(len(me.loops) * 2, np.float32)
    lay.data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    side = 4096 if COUNT.get(kind, 5) > 3 else 2048
    x0, y0 = RECT[size] if side == 4096 else ((1024 if size == 1 else 0), (1024 if size == 0 else 0))
    lay.data.foreach_set('uv', ((uv * res + (x0, y0)) / side).astype(np.float32).ravel())
    return nmo, msk, (x0, y0), side, miss


def save_tiff(arr, path, alpha):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255
    im = bpy.data.images.new('_save', w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    if alpha:
        im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(rgba.ravel())
    s = bpy.context.scene
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'TIFF'
    s.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.tiff_codec = 'LZW'
    im.save_render(path, scene=s)
    bpy.data.images.remove(im)


def export(objs, path):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')


SIZES = ('S', 'M', 'L', 'XL', 'XXL')
LOD0 = dict(Stalactite=(1400, 2600, 4200, 6000, 8500), Stalagmite=(1400, 2600, 4200, 6000, 8500), Column=(2600, 3800, 5200, 7000, 9500),
            Candles=(1600, 2600, 3800), Gour=(2200, 3600, 5600, 8000), Flowstone=(1600, 3200, 5600, 9000), Boulders=(900, 1800, 3200, 4500, 6000))
COLL = dict(Stalactite=160, Stalagmite=180, Column=200, Candles=220, Gour=260, Boulders=180, Flowstone=220)
COUNT = dict(Candles=3, Gour=4, Straws=4, Flowstone=4)      # sizes per kind, 5 unless named here
KINDS = ('Stalactite', 'Stalagmite', 'Column', 'Candles', 'Gour', 'Boulders', 'Straws', 'Curtain', 'Flowstone',
         'StalagmiteB', 'StalagmiteC', 'StalagmiteD', 'StalactiteB', 'StalactiteC', 'BouldersB', 'CandlesB',
         'StalagmiteE', 'StalactiteD', 'ColumnB', 'ColumnC')
for v_ in KINDS[9:]:          # variants: budgets of their base kind; boulders and candles three sizes, the others all five
    b_ = v_.rstrip('BCDE')
    LOD0[v_], COLL[v_], COUNT[v_] = LOD0[b_], COLL[b_], (3 if b_ in ('Boulders', 'Candles') else 5)
report = {}
sheets = {}
for ki, kind in enumerate(KINDS):
    for size in range(COUNT.get(kind, 5)):
        name = 'TT_Deco_%s_%s' % (kind, SIZES[size])
        if ONLY and not re.search(ONLY, name):
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        seed = 1000 * ki + 17 * size + 5
        rng = np.random.default_rng(seed)
        base = kind.rstrip('BCDE')
        lods = []
        if kind in ('Straws', 'Curtain'):
            fn = build_straws if kind == 'Straws' else build_curtain
            for lv in range(3):
                V, T, uv, zone = fn(size, np.random.default_rng(seed), lv)
                ob = make('%s_LOD%d' % (name, lv), V, T)
                set_uv(ob, uv, zone)
                smooth(ob, 60.0)
                lods.append(ob)
        else:
            V, T, els = (build_gour(size, rng) if kind == 'Gour' else build_boulders(size, rng) if base == 'Boulders' else build_flowstone(size, rng) if kind == 'Flowstone' else build_sdf(kind, size, rng))
            high = make(name + '_high', V, T)
            clean(high, True)
            watertight(high, (0.008, 0.012, 0.018, 0.025, 0.035)[size])
            if base in ('Stalactite', 'Stalagmite', 'Candles'):
                drop_floating(high)
            target = LOD0[kind][size]
            sharp = SHARP.get(base, 70.0)
            smooth(high, sharp)
            low = decimated(high, target, '%s_LOD0' % name)
            clean(low, False)
            close_holes(low)
            project(low, base, els, rng)
            smooth(low, sharp)
            nmo, msk, (x0, y0), side, miss = bake(low, high, kind, size)
            lods.append(low)
            for lv, ratio in enumerate(RATIOS):     # from LOD0, so both UV sets come along and every LOD reads the same atlas
                ob = decimated(low, max(int(target * ratio), (600, 260)[lv]), '%s_LOD%d' % (name, lv + 1), weld=False)
                clean(ob, False)
                smooth(ob, sharp)
                lods.append(ob)
            sheet = sheets.setdefault(kind, [np.tile(np.array((0.5, 0.5, 0.0, 1.0), np.float32), (side, side, 1)), np.zeros((side // 4, side // 4, 3), np.float32), 0])
            sheet[0][y0:y0 + TILE[size], x0:x0 + TILE[size]] = nmo
            sheet[1][y0 // 4:(y0 + TILE[size]) // 4, x0 // 4:(x0 + TILE[size]) // 4] = msk[..., :3]
            sheet[2] += 1
            print('BAKED %s miss %.4f' % (name, miss), flush=True)
            if sheet[2] == COUNT.get(kind, 5):
                save_tiff(sheet[0], os.path.join(OUT, 'TT_Deco_%s_NMO.tif' % kind), True)
                save_tiff(sheet[1], os.path.join(OUT, 'TT_Deco_%s_MASK.tif' % kind), False)
        objs = list(lods)
        if kind in COLL:
            col = decimated(high, COLL[kind], 'UTM_' + name)
            clean(col, False)
            objs.append(col)
        export(objs, os.path.join(OUT, name + '.fbx'))
        co = np.array([v.co[:] for v in lods[0].data.vertices])
        report[name] = dict(tris=[len(o.data.polygons) for o in lods], collider=len(objs[-1].data.polygons) if kind in COLL else 0,
                            min=[round(float(c), 2) for c in co.min(0)], max=[round(float(c), 2) for c in co.max(0)])
        print('DECO', name, json.dumps(report[name]), flush=True)
old = os.path.join(OUT, 'deco.json')
if os.path.exists(old):
    report = dict(json.load(open(old)), **report)
json.dump(report, open(old, 'w'), indent=1)
