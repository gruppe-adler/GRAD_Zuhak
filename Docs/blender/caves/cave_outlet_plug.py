"""Build a reusable organic cave outlet plug (TT_Cave_OutletPlug.fbx).
Oversized irregular rock wall mass that completely seals a CAVE_OUTLET (~3.2 m wide x ~3.6 m high)
from both inside and outside when placed at any outlet socket empty.
Zero 90-degree angles or flat planes; rough fractured inward face (-y), tapered buried back (+y).

Usage:
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_outlet_plug.py -- <out folder OUTSIDE the addon>

Env: PLUG_VARIANT = classic (default, unchanged) | blister | slump | wedge | drape | hood | columns | apron | twin | talus | all
     Variants bulge 1.5-3 m into the room, cover the tube rim, differ in silhouette (see variant block); file name
     TT_Cave_OutletPlug_<variant>.fbx/.json. PLUG_SEED overrides the per-variant seed. Seal check (axial ray casts from
     the room side and the sleeve side) is written to the JSON under 'seal'.
     PLUG_BAY = 1 (default): blister / slump / hood are rebuilt for the funnel BAY of the shell generator (W2_engine SHELL_BAY): a solid funnel fill plus a cluster of
     3-6 swollen, overlapping lobes that project PLUG_BULGE (default 4.0) m past the bay rim into the room, broad base merging into the wall. PLUG_BAY=0 = the
     first set (1.5-3 m, assumed wall plane y = -1.5). classic is unchanged either way.
     Round 3 (v4): wedge / drape / columns are bay variants as well (PLUG_BAY=1) and apron / twin / talus are new bay-only variants (nine in total);
     the old wedge / drape / columns remain reachable with PLUG_BAY=0 (apron / twin / talus then need PLUG_BAY=1). Use PLUG_TRIS=8000.
"""
import json, math, os, sys, time
import numpy as np
import bpy

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
H = float(os.environ.get('PLUG_H', '0.07'))
TARGET = int(os.environ.get('PLUG_TRIS', '4500'))
SEED = int(os.environ.get('PLUG_SEED', '4207'))
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
VARIANT = os.environ.get('PLUG_VARIANT', 'classic').strip().lower()
PLUG_BAY = os.environ.get('PLUG_BAY', '1') == '1'
BULGE = float(os.environ.get('PLUG_BULGE', '4.0'))                 # metres past the bay rim to the tip of the biggest lobe
BAY_R, BAY_RV = float(os.environ.get('SHELL_BAY_R', '3.8')), float(os.environ.get('SHELL_BAY_RV', '2.7'))   # keep in sync with W2_engine
BAY_D = float(os.environ.get('SHELL_BAY_D', '2.4'))
Y_RIM = -(BAY_D + 0.55)                                             # the room rim in the plug frame (socket plane sits 0.55 m behind the bay cap)


class VN:
    def __init__(self, seed, n=48):
        self.n = n
        self.t = np.random.default_rng(seed).random((n, n, n)).astype(np.float32)

    def __call__(self, x, y, z):
        n = self.n
        x, y, z = np.broadcast_arrays(np.asarray(x, np.float32), np.asarray(y, np.float32), np.asarray(z, np.float32))
        xi, yi, zi = np.floor(x), np.floor(y), np.floor(z)
        fx, fy, fz = x - xi, y - yi, z - zi
        fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
        i0, j0, k0 = xi.astype(np.int32) % n, yi.astype(np.int32) % n, zi.astype(np.int32) % n
        i1, j1, k1 = (i0 + 1) % n, (j0 + 1) % n, (k0 + 1) % n
        t = self.t
        c00 = t[i0, j0, k0] * (1 - fx) + t[i1, j0, k0] * fx
        c10 = t[i0, j1, k0] * (1 - fx) + t[i1, j1, k0] * fx
        c01 = t[i0, j0, k1] * (1 - fx) + t[i1, j0, k1] * fx
        c11 = t[i0, j1, k1] * (1 - fx) + t[i1, j1, k1] * fx
        c0 = c00 * (1 - fy) + c10 * fy
        c1 = c01 * (1 - fy) + c11 * fy
        return (c0 * (1 - fz) + c1 * fz) * 2 - 1


def fbm(vn, x, y, z, octaves=3):
    s, a, f, tot = 0.0, 1.0, 1.0, 0.0
    for _ in range(octaves):
        s = s + a * vn(x * f, y * f, z * f)
        tot += a
        a *= 0.5
        f *= 2.0
    return s / tot


def smax(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * k * 0.25


def smin(a, b, k):
    return -smax(-a, -b, k)


CORNERS = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)])
EDGES = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def surface_nets(F, h, origin):
    nx, ny, nz = F.shape
    inside = F > 0
    allin = np.ones((nx - 1, ny - 1, nz - 1), bool)
    anyin = np.zeros_like(allin)
    for a, b, c in CORNERS:
        sub = inside[a:nx - 1 + a, b:ny - 1 + b, c:nz - 1 + c]
        allin &= sub
        anyin |= sub
    mixed = anyin & ~allin
    idx = np.argwhere(mixed)
    vid = -np.ones(mixed.shape, np.int64)
    vid[mixed] = np.arange(len(idx))
    cv = np.stack([F[idx[:, 0] + a, idx[:, 1] + b, idx[:, 2] + c] for a, b, c in CORNERS], 1)
    cp = idx[:, None, :] + CORNERS[None]
    acc = np.zeros((len(idx), 3))
    cnt = np.zeros(len(idx))
    for p, q in EDGES:
        fp, fq = cv[:, p], cv[:, q]
        cross = (fp > 0) != (fq > 0)
        t = fp / np.where(cross, fp - fq, 1.0)
        pos = cp[:, p] + t[:, None] * (cp[:, q] - cp[:, p])
        acc += np.where(cross[:, None], pos, 0.0)
        cnt += cross
    verts = acc / np.maximum(cnt, 1)[:, None] * h + origin
    quads = []
    for axis in range(3):
        lo = [slice(None)] * 3
        hi = [slice(None)] * 3
        lo[axis] = slice(0, -1)
        hi[axis] = slice(1, None)
        ch = inside[tuple(lo)] != inside[tuple(hi)]
        e = np.argwhere(ch)
        o1, o2 = [a for a in range(3) if a != axis]
        keep = (e[:, o1] >= 1) & (e[:, o2] >= 1) & (e[:, o1] <= inside.shape[o1] - 2) & (e[:, o2] <= inside.shape[o2] - 2)
        e = e[keep]
        outward = np.where(inside[tuple(e.T)], 1.0, -1.0)
        cells = []
        for d1, d2 in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            c = e.copy()
            c[:, o1] += d1
            c[:, o2] += d2
            cells.append(vid[tuple(c.T)])
        q = np.stack(cells, 1)
        ok = (q >= 0).all(1)
        q, outward = q[ok], outward[ok]
        n = np.cross(verts[q[:, 2]] - verts[q[:, 0]], verts[q[:, 3]] - verts[q[:, 1]])
        flip = n[:, axis] * outward < 0
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    q = np.concatenate(quads)
    d02 = np.linalg.norm(verts[q[:, 0]] - verts[q[:, 2]], axis=1)
    d13 = np.linalg.norm(verts[q[:, 1]] - verts[q[:, 3]], axis=1)
    a = d02 <= d13
    t1 = np.where(a[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]])
    t2 = np.where(a[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])
    return verts, np.concatenate([t1, t2])


def taubin(v, tris, iters=3, lam=0.5, mu=-0.53):
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=len(v)).astype(np.float64)
    for _ in range(iters):
        for f in (lam, mu):
            s = np.zeros_like(v)
            np.add.at(s, e[:, 0], v[e[:, 1]])
            avg = s / np.maximum(deg, 1)[:, None]
            v = v + f * (avg - v) * (deg > 0)[:, None]
    return v



# ----------------------------------------------------------------------------------------------------------------
# Plug variants (PLUG_VARIANT). Frame: x lateral, y outward (+y = into the sleeve / rock), z up, z = 0 at the floor,
# origin at the socket. The outlet tunnel is the CAVE_OUTLET profile (3.9 x 3.6 m). Measured on the staged shells
# (Hall_Lake, Bubble, Sump): the tube ends and the room wall flares open between y = -1.0 and -2.5 (-4.5 on oblique
# outlets), open end at y = +0.25..+0.45. LIP_Y = -1.5 is the assumed wall plane; every variant projects its rock
# 1.5-3 m into the room beyond it, wider than the tube, so the tube rim is hidden under the bulge (no window).
# ----------------------------------------------------------------------------------------------------------------
VARIANTS = ['classic', 'blister', 'slump', 'wedge', 'drape', 'hood', 'columns', 'apron', 'twin', 'talus']
LIP_Y = -1.5


def mk_outlet_profile(hw=1.95, Hh=3.60, npts=28, seed=101):
    """Same profile as wave2/W2_engine.mk_outlet / CAVE_OUTLET (copied so this script stays standalone; keep in sync)."""
    pts = []
    rng = np.random.default_rng(seed)
    ph1, ph2 = float(rng.uniform(0, math.tau)), float(rng.uniform(0, math.tau))
    for k in range(npts):
        t = math.tau * k / npts
        sa, ca = math.sin(t - math.pi / 2), math.cos(t - math.pi / 2)
        if sa < 0:
            x = hw * 0.92 * ca * (1.0 - 0.12 * sa * sa)
            z = 0.28 * Hh * (1.0 + sa) - 0.08 * (1.0 + sa) * abs(ca)
        else:
            x = hw * ca * (1.0 - 0.24 * sa ** 1.6)
            z = 0.28 * Hh + 0.72 * Hh * (sa ** 0.92)
        wob = 1.0 + 0.045 * math.sin(3 * t + ph1) + 0.03 * math.cos(5 * t + ph2)
        pts.append((float(x * wob), float(max(0.0, z * (0.98 + 0.025 * math.sin(2 * t + ph2))))))
    return np.array(pts, float)


PROFILE = mk_outlet_profile()


def poly_sd2(px, pz, poly):
    """signed distance to a closed polygon, positive OUTSIDE; px (nx,1), pz (1,nz) -> (nx,nz)"""
    px, pz = np.broadcast_arrays(np.asarray(px, np.float64), np.asarray(pz, np.float64))
    d2 = np.full(px.shape, 1e9)
    inside = np.zeros(px.shape, bool)
    n = len(poly)
    for i in range(n):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % n]
        ex, ez = bx - ax, bz - az
        t = np.clip(((px - ax) * ex + (pz - az) * ez) / (ex * ex + ez * ez + 1e-12), 0.0, 1.0)
        d2 = np.minimum(d2, (px - ax - t * ex) ** 2 + (pz - az - t * ez) ** 2)
        cross = (az > pz) != (bz > pz)
        xint = ax + (pz - az) * ex / np.where(np.abs(ez) < 1e-12, 1e-12, ez)
        inside ^= cross & (px < xint)
    return (np.sqrt(d2) * np.where(inside, -1.0, 1.0)).astype(np.float32)


def ell(X, Y, Z, cx, cy, cz, rx, ry, rz):
    return (1.0 - np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 + ((Z - cz) / rz) ** 2)) * min(rx, ry, rz)


def grid_axes(bay=False):
    if bay:
        xs = np.arange(-6.2, 6.2 + H / 2, H, dtype=np.float32)   # wide enough that apron / twin lobes (|x| up to about 5.4) are not cut flat by the grid border
        ys = np.arange(Y_RIM - BULGE - 1.2, 2.1 + H / 2, H, dtype=np.float32)
        zs = np.arange(-1.0, 7.0 + H / 2, H, dtype=np.float32)
        return xs, ys, zs
    xs = np.arange(-4.4, 4.4 + H / 2, H, dtype=np.float32)
    ys = np.arange(-5.8, 2.1 + H / 2, H, dtype=np.float32)
    zs = np.arange(-1.0, 5.9 + H / 2, H, dtype=np.float32)
    return xs, ys, zs


def core_field(X, Y, Z, vn, y0=-1.9, y1=1.15, margin=0.55):
    """solid fill of the tube (profile + margin) from y0 to y1: this is what actually seals; rough, never a flat cap"""
    sd = poly_sd2(X[:, 0, 0][:, None], Z[0, 0, :][None, :], PROFILE)[:, None, :]
    Fp = margin - sd
    wob0 = 0.35 * fbm(vn, X / 1.3 + 7.0, Y / 1.3 + 2.0, Z / 1.3, 2)
    Fy = np.minimum(Y - (y0 + wob0), (y1 + 0.5 * wob0) - Y)
    return smin(Fp, Fy, 0.40)


def var_blister(X, Y, Z, vn, rng):
    F = ell(X, Y, Z, 0.0, -2.3, 1.9, 3.0, 1.9, 2.8)
    F = smax(F, ell(X, Y, Z, -1.5, -1.9, 3.4, 1.5, 1.2, 1.5), 0.5)
    F = smax(F, ell(X, Y, Z, 1.7, -2.0, 0.8, 1.5, 1.3, 1.1), 0.5)
    return F + 0.30 * fbm(vn, X / 1.7 + 3.0, Y / 1.7, Z / 1.7 + 8.0, 3)


def var_slump(X, Y, Z, vn, rng):
    F = np.full(X.shape, -9.0, np.float32)
    rows = [(0.85, 4, (1.0, 1.5), -2.5), (2.2, 3, (0.85, 1.25), -2.1), (3.35, 2, (0.75, 1.0), -1.75)]
    for zc, n, (r0, r1), yc in rows:
        xs_ = np.linspace(-2.5, 2.5, n) + rng.uniform(-0.35, 0.35, n)
        for x_ in xs_:
            r = float(rng.uniform(r0, r1))
            sq = float(rng.uniform(0.75, 1.0))
            e = ell(X, Y, Z, float(x_), yc + float(rng.uniform(-0.45, 0.35)), zc + float(rng.uniform(-0.25, 0.25)), r * 1.05, r, r * sq)
            F = smax(F, e + 0.20 * fbm(vn, X / 0.9 + float(rng.uniform(0, 9)), Y / 0.9, Z / 0.9, 2), 0.14)
    return F


def var_wedge(X, Y, Z, vn, rng):
    """a big slab leaning against the opening from the room: bottom out in the room, top against the wall"""
    top = np.array([-1.3, 4.5])
    bot = np.array([-3.5, -0.1])
    d = (top - bot) / np.linalg.norm(top - bot)
    nrm = np.array([d[1], -d[0]])        # (y, z) normal
    c = (top + bot) / 2
    s = (Y - c[0]) * d[0] + (Z - c[1]) * d[1]
    u = (Y - c[0]) * nrm[0] + (Z - c[1]) * nrm[1]
    half_len = float(np.linalg.norm(top - bot)) / 2 + 0.1
    warp = 0.30 * np.sin(1.3 * X + 0.9 * s) + 0.22 * fbm(vn, X / 1.2 + 4.0, Y / 1.2, Z / 1.2 + 2.0, 3)
    slab = np.minimum(0.62 - np.abs(u + warp), half_len - np.abs(s))
    slab = smin(slab, 2.75 - np.abs(X + 0.25 * np.sin(0.9 * s)), 0.7)
    # ragged corner: chip off the top-right corner along a tilted plane
    chip = 2.9 - (0.8 * X + 0.55 * s + 0.2 * Y)
    slab = smin(slab, chip, 0.35)
    F = slab
    # chockstones / rubble at the foot of the slab and a loose block half under it
    F = smax(F, ell(X, Y, Z, -1.4, -3.7, 0.55, 1.3, 1.0, 0.85) + 0.15 * fbm(vn, X + 9.0, Y, Z, 2), 0.2)
    F = smax(F, ell(X, Y, Z, 1.3, -3.0, 0.7, 1.05, 1.25, 1.0) + 0.15 * fbm(vn, X + 5.0, Y + 3.0, Z, 2), 0.2)
    F = smax(F, ell(X, Y, Z, 0.2, -2.4, 0.4, 1.5, 0.9, 0.7), 0.3)
    return F


def var_drape(X, Y, Z, vn, rng):
    """flowstone curtain that slumped over the opening: vertical flutes, scalloped fringe, rimstone ledge at the floor"""
    x2, z2 = X[:, 0, 0][:, None], Z[0, 0, :][None, :]
    sd = poly_sd2(x2, z2, PROFILE)
    mask2 = (1.25 - sd)                                              # silhouette: tube profile + 1.25 m
    r = np.sqrt((x2 / 3.4) ** 2 + ((z2 - 1.9) / 3.2) ** 2)
    h = np.clip(1.0 - r ** 1.6, 0.0, 1.0) ** 0.8
    fl = 0.5 + 0.5 * np.sin(x2 * 3.1 + 1.2 * np.sin(z2 * 0.7))
    flut = 0.38 * (1.0 - np.abs(np.sin(x2 * 2.3 + 0.9))) * np.clip(1.0 - r, 0, 1)
    ledge = 0.55 * np.exp(-((z2 - 0.1) / 0.45) ** 2) * np.clip(1.0 - (x2 / 3.2) ** 2, 0, 1)
    yf = -1.9 - 1.9 * h - flut - ledge - 0.18 * fl * h
    F = np.minimum(Y - yf[:, None, :], mask2[:, None, :])
    return F + 0.14 * fbm(vn, X / 0.8 + 1.0, Y / 0.8, Z / 0.8 + 6.0, 2)


def var_hood(X, Y, Z, vn, rng):
    """collapsed hood: heavy overhang on top, a pier on the left, a rubble mound on the right; the remaining pocket is shallow and crooked"""
    F = ell(X, Y, Z, -0.4, -2.6, 4.0, 3.4, 1.8, 1.1)
    F = smax(F, ell(X, Y, Z, -2.5, -2.3, 1.9, 1.15, 1.5, 2.5), 0.5)
    F = smax(F, ell(X, Y, Z, 1.8, -2.5, 0.8, 1.6, 1.6, 1.1), 0.4)
    F = smax(F, ell(X, Y, Z, 2.3, -2.9, 1.9, 0.9, 1.1, 1.0), 0.3)
    F = smax(F, ell(X, Y, Z, 0.4, -3.0, 0.35, 1.2, 0.9, 0.55), 0.3)
    F = smax(F, ell(X, Y, Z, -0.2, -2.5, 1.5, 1.2, 1.0, 1.1), 0.35)
    return F + 0.28 * fbm(vn, X / 1.5 + 2.0, Y / 1.5 + 5.0, Z / 1.5, 3)


def var_columns(X, Y, Z, vn, rng):
    """three flowstone columns with a rimstone ledge between them, flared at floor and ceiling"""
    F = np.full(X.shape, -9.0, np.float32)
    for cx, cy, r0 in ((-2.0, -2.2, 0.52), (0.15, -2.6, 0.70), (2.0, -2.0, 0.48)):
        cx += float(rng.uniform(-0.2, 0.2))
        zt = 4.6
        r = r0 * (1.0 + 0.8 * np.exp(-(Z + 0.0) / 0.75) + 0.65 * np.exp(-(zt - Z) / 0.6)) * (1.0 + 0.12 * np.sin(Z * 2.1 + cx))
        col = r - np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        col = smin(col, smin(Z + 0.8, 5.0 - Z, 0.3), 0.3)
        F = smax(F, col, 0.35)
    F = smax(F, ell(X, Y, Z, 0.0, -2.1, 0.05, 3.3, 1.35, 0.6), 0.4)
    F = smax(F, ell(X, Y, Z, -0.9, -2.0, 4.2, 1.5, 1.0, 0.8), 0.4)       # a stalactite-boss link between the columns at the roof
    return F + 0.16 * fbm(vn, X / 1.0 + 1.0, Y / 1.0 + 4.0, Z / 1.0, 3)


def bay_funnel(X, Y, Z, vn, margin=1.12):
    """solid fill of the shell's funnel bay (same law as W2_engine.bay_sd, a little bigger so it overlaps the bay wall everywhere): positive inside"""
    t = Y - Y_RIM                                       # 0 at the rim, + toward the rock
    q = np.clip((BAY_D - t) / (BAY_D + 1.0), 0.0, 1.0)
    s_ = np.power(q * q * (3.0 - 2.0 * q), 1.35)
    a0, b0 = 2.10, 2.0
    a = (a0 + (BAY_R - a0) * s_) * margin + 0.2
    b = (b0 + (BAY_RV - b0) * s_) * margin + 0.2
    zc = b0 - 0.1 + 0.55 * s_
    r = np.sqrt((X / a) ** 2 + ((Z - zc) / b) ** 2)
    F = (1.12 - r) * np.minimum(a, b) * 0.85
    F = np.minimum(F, (BAY_D + 0.85) - t)               # past the cap: the tube core takes over
    F = np.minimum(F, t + 0.3 + 0.7 * fbm(vn, X / 1.3 + 1.0, Y / 1.3, Z / 1.3 + 3.0, 2))   # in front of the rim the lobes take over (ragged, never a flat disc)
    return F + 0.12 * fbm(vn, X / 1.1 + 2.0, Y / 1.1, Z / 1.1 + 5.0, 2)


def lobes(X, Y, Z, vn, lst, k=0.45, rough=0.22):
    F = np.full(X.shape, -9.0, np.float32)
    for (cx, cy, cz, rx, ry, rz) in lst:
        e = ell(X, Y, Z, cx, cy, cz, rx, ry, rz) + rough * fbm(vn, X / 1.0 + cx * 3.1, Y / 1.0 + cy * 1.7, Z / 1.0 + cz, 2)
        F = smax(F, e, k)
    return F


def var_blister_bay(X, Y, Z, vn, rng):
    """one dominant swollen lobe off centre, three satellites and a ring of fat lobes round the rim: a boil growing out of the wall"""
    yr = Y_RIM
    L = [(0.35, yr - BULGE + 2.15, 2.5, 2.3, 2.15, 2.25)]                                  # the big one
    ring = [(-3.0, yr + 0.1, 1.5, 1.6, 1.5, 1.7), (3.1, yr + 0.0, 1.6, 1.6, 1.6, 1.8), (-2.6, yr + 0.1, 3.9, 1.5, 1.4, 1.2),
            (2.7, yr - 0.1, 3.8, 1.5, 1.4, 1.3), (0.0, yr + 0.2, 5.0, 1.9, 1.5, 1.2), (-0.2, yr + 0.3, 0.2, 2.2, 1.6, 1.0)]
    sat = [(-1.7, yr - BULGE * 0.55, 1.2, 1.5, 1.5, 1.3), (2.0, yr - BULGE * 0.62, 3.2, 1.35, 1.4, 1.4), (-0.9, yr - BULGE * 0.6, 4.3, 1.3, 1.3, 1.1)]
    return lobes(X, Y, Z, vn, L + ring + sat)


def var_slump_bay(X, Y, Z, vn, rng):
    """a heap of 6-9 rounded boulders, graded in size, rows piled against the funnel: big ones low and out front, small ones on top"""
    yr = Y_RIM
    L = []
    rows = [(1.0, 4, (1.5, 2.0), -BULGE * 0.42), (2.7, 3, (1.25, 1.7), -BULGE * 0.5), (4.2, 2, (1.0, 1.4), -BULGE * 0.32)]
    for zc, n, (r0, r1), dy in rows:
        xs_ = np.linspace(-3.0, 3.0, n) + rng.uniform(-0.4, 0.4, n)
        for x_ in xs_:
            r = float(rng.uniform(r0, r1))
            L.append((float(x_), yr + dy + float(rng.uniform(-0.5, 0.4)), zc + float(rng.uniform(-0.3, 0.3)), r * 1.05, r, r * float(rng.uniform(0.78, 1.0))))
    L.append((float(rng.uniform(-0.6, 0.6)), yr - BULGE + 1.6, 1.5, 1.8, 1.6, 1.5))   # the farthest boulder sets the bulge depth
    return lobes(X, Y, Z, vn, L, k=0.18, rough=0.20)


def var_hood_bay(X, Y, Z, vn, rng):
    """collapsed hood: a heavy overhang lobe on top reaching far out, a pier on the left, a rubble mound on the right, a low boulder in front"""
    yr = Y_RIM
    L = [(-0.4, yr - BULGE + 1.8, 5.2, 3.6, 1.9, 1.3), (-3.1, yr - BULGE * 0.55, 2.3, 1.4, 1.7, 2.6), (2.6, yr - BULGE * 0.6, 0.9, 1.9, 1.8, 1.2),
         (3.2, yr - BULGE * 0.35, 2.3, 1.1, 1.3, 1.3), (0.5, yr - BULGE * 0.78, 0.5, 1.5, 1.1, 0.7), (-0.3, yr + 0.1, 2.0, 2.3, 1.4, 2.2),
         (0.0, yr - 0.6, 3.6, 3.0, 1.6, 1.4)]
    return lobes(X, Y, Z, vn, L, k=0.4, rough=0.26)


def var_wedge_bay(X, Y, Z, vn, rng):
    """a thick slab leaning from the room floor up against the funnel top, chockstones at its foot, swollen lobes flanking its base"""
    yr = Y_RIM
    top = np.array([yr - 0.1, 5.2])
    bot = np.array([yr - BULGE + 1.0, -0.1])
    ln = float(np.linalg.norm(top - bot))
    d = (top - bot) / ln
    nrm = np.array([d[1], -d[0]])
    c = (top + bot) / 2
    s = (Y - c[0]) * d[0] + (Z - c[1]) * d[1]
    u = (Y - c[0]) * nrm[0] + (Z - c[1]) * nrm[1]
    warp = 0.35 * np.sin(1.3 * X + 0.9 * s) + 0.28 * fbm(vn, X / 1.2 + 4.0, Y / 1.2, Z / 1.2 + 2.0, 3)
    slab = np.minimum(0.95 - np.abs(u + warp), ln / 2 + 0.5 - np.abs(s))
    slab = smin(slab, 3.9 - np.abs(X + 0.3 * np.sin(0.9 * s)), 0.9)
    chip = 3.6 - (0.8 * X + 0.55 * s + 0.2 * (Y - yr))
    slab = smin(slab, chip, 0.5)
    F = slab
    L = [(-1.6, yr - BULGE + 1.5, 0.8, 1.5, 1.3, 1.0), (1.7, yr - BULGE + 1.8, 0.9, 1.3, 1.4, 1.1), (0.1, yr - BULGE + 2.6, 0.5, 1.5, 0.9, 0.7),
         (-3.4, yr - 1.4, 1.6, 1.5, 1.6, 1.8), (3.5, yr - 1.6, 1.5, 1.5, 1.6, 1.7), (0.0, yr - 1.5, 1.3, 2.8, 1.4, 1.3)]
    return smax(F, lobes(X, Y, Z, vn, L, k=0.4, rough=0.2), 0.35)


def var_drape_bay(X, Y, Z, vn, rng):
    """flowstone curtain: a row of fat vertical pleats of different depth and height (deep in the middle, shallow at the sides), rimstone blobs at the floor"""
    yr = Y_RIM
    L = []
    xs_ = np.linspace(-3.9, 3.9, 8) + rng.uniform(-0.25, 0.25, 8)
    for x_ in xs_:
        env = max(0.15, 1.0 - (float(x_) / 4.6) ** 2)
        dep = (0.8 + (BULGE - 1.3) * env) * float(rng.uniform(0.85, 1.05))
        rz = (1.5 + 2.2 * env) * float(rng.uniform(0.9, 1.1))
        L.append((float(x_), yr - dep + 1.0 + float(rng.uniform(-0.2, 0.2)), 0.4 + rz * 0.95, 0.95 + 0.25 * env, 1.0 + 0.4 * env, rz))
    L += [(-1.2, yr - BULGE + 0.9, 0.35, 1.9, 1.3, 0.8), (1.5, yr - BULGE + 1.3, 0.3, 1.7, 1.2, 0.7), (-3.2, yr - 2.0, 0.4, 1.4, 1.2, 0.8), (3.3, yr - 2.2, 0.4, 1.4, 1.2, 0.8)]
    return lobes(X, Y, Z, vn, L, k=0.22, rough=0.17)


def var_columns_bay(X, Y, Z, vn, rng):
    """four flowstone columns of different thickness, flared at floor and crown (top below 4.2 m), standing on swollen base lobes and joined by a low canopy"""
    yr = Y_RIM
    F = np.full(X.shape, -9.0, np.float32)
    cols = [(-2.2, yr - 2.4, 0.55), (0.3, yr - BULGE + 1.6, 0.80), (2.3, yr - 2.9, 0.50), (-0.9, yr - 1.3, 0.36)]
    for cx, cy, r0 in cols:
        cx += float(rng.uniform(-0.2, 0.2))
        zt = 4.0
        r = r0 * (1.0 + 0.9 * np.exp(-(Z + 0.0) / 0.8) + 0.7 * np.exp(-(zt - Z) / 0.6)) * (1.0 + 0.12 * np.sin(Z * 2.1 + cx))
        col = r - np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        col = smin(col, smin(Z + 0.8, 4.2 - Z, 0.3), 0.3)
        F = smax(F, col, 0.35)
    L = [(-2.4, yr - 2.4, 0.7, 1.7, 1.6, 1.1), (0.3, yr - BULGE + 2.4, 0.8, 2.1, 2.1, 1.3), (2.5, yr - 2.9, 0.7, 1.6, 1.6, 1.0), (-0.9, yr - 1.3, 0.6, 1.3, 1.2, 0.9),
         (-0.5, yr - 1.2, 3.7, 3.4, 1.7, 0.7), (3.4, yr - 0.8, 1.5, 1.3, 1.4, 1.6), (-3.6, yr - 0.8, 1.5, 1.3, 1.4, 1.6)]
    F = smax(F, lobes(X, Y, Z, vn, L, k=0.4, rough=0.2), 0.4)
    return F + 0.10 * fbm(vn, X / 1.0 + 1.0, Y / 1.0 + 4.0, Z / 1.0, 2)


def var_apron_bay(X, Y, Z, vn, rng):
    """a low spreading apron of fat flat-topped rounded lobes reaching far into the room, with one tall crest rising out of it near the wall"""
    yr = Y_RIM
    L = []
    for i in range(9):
        t = i / 8.0
        x_ = -3.5 + 7.0 * t + float(rng.uniform(-0.25, 0.25))
        reach = (BULGE - 0.4) * (0.45 + 0.55 * np.sin(np.pi * (0.1 + 0.8 * t) + rng.uniform(-0.3, 0.3)))
        r = float(rng.uniform(1.4, 1.85))
        L.append((float(x_), yr - float(reach) + r * 0.85, 0.5 + float(rng.uniform(0, 0.35)), r * 1.05, r, float(rng.uniform(0.75, 1.0))))
    L.append((0.2, yr - BULGE + 1.7, 0.45, 2.4, 1.7, 0.85))
    L.append((0.7, yr - 1.0, 3.7, 1.15, 1.35, 3.1))
    L.append((-1.3, yr - 1.3, 2.6, 1.2, 1.5, 2.3))
    L.append((2.4, yr - 1.1, 2.4, 1.0, 1.2, 2.0))
    return lobes(X, Y, Z, vn, L, k=0.3, rough=0.22)


def var_twin_bay(X, Y, Z, vn, rng):
    """two big humps of different size either side of a deep saddle, joined low behind, each with a small knob on top"""
    yr = Y_RIM
    ha = float(rng.uniform(-0.3, 0.3))
    L = [(-2.4 + ha, yr - BULGE + 2.2, 2.5, 1.9, 2.2, 2.6), (2.5 + ha, yr - BULGE + 2.7, 2.0, 1.7, 1.8, 2.1),
         (-2.5 + ha, yr - BULGE + 3.6, 4.7, 1.0, 1.0, 0.9), (2.7 + ha, yr - BULGE + 3.9, 3.7, 0.8, 0.9, 0.8),
         (0.1, yr - 0.9, 1.2, 1.5, 1.3, 1.1), (0.0, yr - 0.3, 3.4, 2.0, 1.1, 1.3),
         (-4.0, yr - 0.7, 1.4, 1.2, 1.4, 1.5), (4.1, yr - 0.7, 1.3, 1.2, 1.4, 1.4), (-0.2, yr - 2.6, 0.3, 1.1, 1.2, 0.6)]
    return lobes(X, Y, Z, vn, L, k=0.25, rough=0.24)


def var_talus_bay(X, Y, Z, vn, rng):
    """a heap of loose boulders in all sizes piled as a slope that climbs the wall from the floor in the room up to the funnel top"""
    yr = Y_RIM
    L = []
    for _ in range(36):
        t = float(rng.uniform(0.0, 1.0)) ** 0.8
        y_ = (yr - BULGE + 0.9) + t * (BULGE - 0.9)
        zc = 0.6 + 4.2 * t ** 0.9
        w = 4.0 * (1.0 - 0.5 * t)
        x_ = float(rng.uniform(-w, w))
        r = float(rng.uniform(0.6, 1.25)) * (1.05 - 0.3 * t)
        L.append((x_, y_ + float(rng.uniform(-0.3, 0.3)), zc + float(rng.uniform(-0.3, 0.3)), r * 1.05, r, r * float(rng.uniform(0.75, 1.0))))
    L += [(-0.8, yr - BULGE + 1.5, 0.9, 1.6, 1.5, 1.0), (1.4, yr - BULGE + 2.2, 1.0, 1.5, 1.4, 1.1), (0.0, yr - 2.2, 2.4, 3.0, 1.8, 1.8)]
    return lobes(X, Y, Z, vn, L, k=0.12, rough=0.18)


VAR_FN_BAY = dict(blister=var_blister_bay, slump=var_slump_bay, hood=var_hood_bay, wedge=var_wedge_bay, drape=var_drape_bay, columns=var_columns_bay,
                 apron=var_apron_bay, twin=var_twin_bay, talus=var_talus_bay)


VAR_FN = dict(blister=var_blister, slump=var_slump, wedge=var_wedge, drape=var_drape, hood=var_hood, columns=var_columns)


def field_variant(variant, seed):
    bay = PLUG_BAY and variant in VAR_FN_BAY
    xs, ys, zs = grid_axes(bay)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    vn = VN(seed)
    rng = np.random.default_rng(seed)
    if bay:
        Fc = core_field(X, Y, Z, vn, y0=Y_RIM - 0.6 + 1.0, y1=1.15)
        Ff = bay_funnel(X, Y, Z, vn)
        Fv = VAR_FN_BAY[variant](X, Y, Z, vn, rng)
        F = smax(smax(Fc, Ff, 0.4), Fv, 0.5)
        F = smin(F, 1.15 - Y, 0.4)
        return xs, ys, zs, F + 0.10 * fbm(vn, X / 0.55 + 3.0, Y / 0.55, Z / 0.55 + 1.0, 2)
    y0 = -1.45 if variant == 'hood' else -1.9
    Fc = core_field(X, Y, Z, vn, y0=y0)
    Fv = VAR_FN[variant](X, Y, Z, vn, rng)
    # keep the variant's mass behind the front of the room: it may not run past the sleeve end
    Fv = smin(Fv, 1.15 - Y, 0.4)
    F = smax(Fc, Fv, 0.35)
    F = F + 0.10 * fbm(vn, X / 0.55 + 3.0, Y / 0.55, Z / 0.55 + 1.0, 2)
    return xs, ys, zs, F


def seal_check(ob, step=0.1):
    """axial ray casts through the tube profile (+ rim rings) from the room side (-y) and from the sleeve side (+y)"""
    from mathutils import Vector
    gx = np.arange(-3.4, 3.4 + 1e-6, step)
    gz = np.arange(-0.6, 4.6 + 1e-6, step)
    sd = poly_sd2(gx[:, None], gz[None, :], PROFILE)
    out = {}
    bands = {'tube': (-9.0, 0.0), 'rim0.25': (0.0, 0.25), 'rim0.5': (0.25, 0.5)}
    for nm, (lo, hi) in bands.items():
        sel = np.argwhere((sd > lo) & (sd <= hi)) if nm != 'tube' else np.argwhere(sd <= 0.0)
        n = len(sel)
        miss_room = miss_sleeve = front = 0
        for i, j in sel:
            x, z = float(gx[i]), float(gz[j])
            h = ob.ray_cast(Vector((x, -9.0, z)), Vector((0, 1, 0)), distance=30.0)
            if not h[0]:
                miss_room += 1
            elif h[1].y < LIP_Y - 0.3:
                front += 1
            h2 = ob.ray_cast(Vector((x, 4.0, z)), Vector((0, -1, 0)), distance=30.0)
            if not h2[0]:
                miss_sleeve += 1
        out[nm] = dict(rays=int(n), room_miss=int(miss_room), sleeve_miss=int(miss_sleeve), room_hit_in_front_of_wall_pct=round(100.0 * front / max(n, 1), 1))
    return out


def field_classic():
    # Oversized relative to CAVE_OUTLET (hw=1.95, H=3.60): spans ~5.1 m wide x ~5.0 m high x ~2.2 m deep
    xs = np.arange(-3.2, 3.2 + H / 2, H, dtype=np.float32)
    ys = np.arange(-1.2, 1.8 + H / 2, H, dtype=np.float32)
    zs = np.arange(-0.8, 4.6 + H / 2, H, dtype=np.float32)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    vn = VN(SEED)
    # Main organic dome/boulder mass centered slightly behind outlet plane (y = 0.25, z = 1.8)
    rx, ry, rz = 2.65, 1.05, 2.55
    q = np.sqrt((X / rx) ** 2 + ((Y - 0.25) / ry) ** 2 + ((Z - 1.80) / rz) ** 2)
    F = (1.0 - q) * min(rx, ry, rz)
    # Add large & medium rock fractures so the face reads as natural cave wall
    rng = np.random.default_rng(SEED)
    for _ in range(5):
        nrm = rng.normal(size=3)
        nrm /= np.linalg.norm(nrm)
        # Keep the inward (-y) face rough and angled, never a flat plane perpendicular to Y
        off = float(rng.uniform(1.05, 1.65))
        F = smin(F, off - (nrm[0] * X + nrm[1] * (Y - 0.25) + nrm[2] * (Z - 1.80)), 0.40)
    big = fbm(vn, X / 1.4 + 2.1, Y / 1.4, Z / 1.4 + 1.3, 3)
    ridged = 1.0 - 2.0 * np.abs(fbm(vn, X / 0.85 + 5.0, Y / 0.85 + 3.0, Z / 0.85, 2))
    F = F + 0.36 * big + 0.20 * ridged
    # Extra bulge near the rim so the plug always overlaps the 3.9 x 3.6 m opening
    rim = (1.0 - np.sqrt((X / 2.55) ** 2 + ((Y - 0.15) / 0.65) ** 2 + ((Z - 1.80) / 2.35) ** 2)) * 0.9
    F = smax(F, rim + 0.22 * big, 0.35)
    # Close grid borders
    F[0, :, :] = F[-1, :, :] = -1.0
    F[:, 0, :] = F[:, -1, :] = -1.0
    F[:, :, 0] = F[:, :, -1] = -1.0
    return xs, ys, zs, F


def build(variant='classic'):
    seed = SEED if (variant == 'classic' or 'PLUG_SEED' in os.environ) else SEED + 101 * VARIANTS.index(variant)
    if variant == 'classic':
        xs, ys, zs, F = field_classic()
    else:
        xs, ys, zs, F = field_variant(variant, seed)
    F[0, :, :] = F[-1, :, :] = -1.0
    F[:, 0, :] = F[:, -1, :] = -1.0
    F[:, :, 0] = F[:, :, -1] = -1.0
    V, T = surface_nets(F, H, np.array([xs[0], ys[0], zs[0]], float))
    V = taubin(V, T, 3)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = 'TT_Cave_OutletPlug' if variant == 'classic' else 'TT_Cave_OutletPlug_' + variant
    me = bpy.data.meshes.new(name + '_LOD0')
    me.from_pydata(V.tolist(), [], T.tolist())
    me.update()
    m_earth = bpy.data.materials.new('TT_Earth')
    m_earth.diffuse_color = (0.48, 0.40, 0.32, 1.0)
    me.materials.append(m_earth)
    ob = bpy.data.objects.new(name + '_LOD0', me)
    bpy.context.scene.collection.objects.link(ob)

    def dec(src, ratio, nm):
        o = src.copy()
        o.data = src.data.copy()
        o.name = nm
        bpy.context.scene.collection.objects.link(o)
        d = o.modifiers.new('dec', 'DECIMATE')
        d.decimate_type, d.ratio, d.use_collapse_triangulate = 'COLLAPSE', min(1.0, ratio), True
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=d.name)
        return o

    lod0 = dec(ob, TARGET / float(len(T)), name + '_LOD0x')
    bpy.data.objects.remove(ob)
    lod0.name = name + '_LOD0'
    # drop floating fragments (surface-net / decimation leftovers): connected face groups under 2 % of the triangles
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(lod0.data)
    bm.faces.ensure_lookup_table()
    seen, comps = set(), []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        st, grp = [f0], []
        seen.add(f0.index)
        while st:
            x = st.pop()
            grp.append(x)
            for e in x.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        st.append(g)
        comps.append(grp)
    big = max(len(g) for g in comps)
    drop = [f for g in comps if len(g) < max(40, 0.02 * big) for f in g]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.to_mesh(lod0.data)
        lod0.data.update()
    print('floating fragments dropped: %d faces in %d groups' % (len(drop), len(comps) - 1), flush=True)
    bm.free()
    lod1 = dec(lod0, 0.35, name + '_LOD1')
    lod2 = dec(lod0, 0.14, name + '_LOD2')
    col = dec(lod0, 0.18, 'UTM_' + name)

    # Box-projected UV1 matching cave earth scale
    uv_scale = 1.0 / 2.2 / 16.0
    for o in (lod0, lod1, lod2):
        dm = o.data
        uvl = dm.uv_layers.new(name='UVMap')
        for p in dm.polygons:
            n = p.normal
            ax = max(range(3), key=lambda k: abs(n[k]))
            for li in p.loop_indices:
                co = dm.vertices[dm.loops[li].vertex_index].co
                if ax == 2:
                    uvl.data[li].uv = (co.x * uv_scale, co.y * uv_scale)
                elif ax == 0:
                    uvl.data[li].uv = (co.y * uv_scale, co.z * uv_scale)
                else:
                    uvl.data[li].uv = (co.x * uv_scale, co.z * uv_scale)

    # Stats
    vs_np = np.array([v.co[:] for v in lod0.data.vertices])
    ts_np = np.array([p.vertices[:] for p in lod0.data.polygons])
    a, b, c = vs_np[ts_np[:, 0]], vs_np[ts_np[:, 1]], vs_np[ts_np[:, 2]]
    fn = np.cross(b - a, c - a)
    ar = 0.5 * np.linalg.norm(fn, axis=1)
    nn = fn / np.maximum(2 * ar[:, None], 1e-12)
    near = (np.abs(nn) >= math.cos(math.radians(5))).any(1)
    rep = dict(
        name=name,
        tris=dict(LOD0=len(lod0.data.polygons), LOD1=len(lod1.data.polygons), LOD2=len(lod2.data.polygons), col=len(col.data.polygons)),
        bbox_min=[round(float(x), 2) for x in vs_np.min(axis=0)],
        bbox_max=[round(float(x), 2) for x in vs_np.max(axis=0)],
        axis_aligned_normal_share=round(float(ar[near].sum() / ar.sum()), 3),
        build_seconds=round(time.time() - T0, 1),
        variant=variant,
        seed=seed,
    )
    # bulge past the assumed wall plane (LIP_Y), open edges, seal check on the final LOD0
    rep['bulge_into_room_m'] = round((Y_RIM if (PLUG_BAY and variant in VAR_FN_BAY) else LIP_Y) - float(vs_np[:, 1].min()), 2)
    rep['bay'] = bool(PLUG_BAY and variant in VAR_FN_BAY)
    ed = {}
    for t in ts_np:
        for i in range(3):
            k = tuple(sorted((int(t[i]), int(t[(i + 1) % 3]))))
            ed[k] = ed.get(k, 0) + 1
    rep['open_edges'] = sum(1 for c in ed.values() if c == 1)
    rep['seal'] = seal_check(lod0)
    bpy.ops.object.select_all(action='DESELECT')
    for o in (lod0, lod1, lod2, col):
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    fbx_path = os.path.join(OUT, name + '.fbx')
    bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    json.dump(rep, open(os.path.join(OUT, name + '.json'), 'w'), indent=1)
    print('PLUG DONE', json.dumps(rep), flush=True)


if VARIANT == 'all':
    for _v in VARIANTS:
        build(_v)
else:
    if VARIANT not in VARIANTS:
        raise SystemExit('PLUG_VARIANT must be one of %s or all' % VARIANTS)
    build(VARIANT)
