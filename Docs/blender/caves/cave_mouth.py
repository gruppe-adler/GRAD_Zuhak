"""Phase 1b prototype: five cave mouth pieces (offline, Blender only; nothing is installed in the addon or the engine).
  blender --factory-startup -b --python-exit-code 1 --python cave_mouth.py -- <out folder OUTSIDE the addon> <preset 1..5 | all> [terrain slope in degrees, default 20]
  env: MOUTH_H (voxel, default 0.08), MOUTH_TRIS (LOD0 target, default 30000), MOUTH_RENDER (1)
  MOUTH_MODE=surface (preset 1..10 with a LINK_CFG entry): lobed room end + the preset's own surface opening, see the 'SURFACE MODE' block above the dispatcher
  MOUTH_MODE=link (any preset 1..10): two-ended cave-to-cave link piece, see the 'link mode' block above the dispatcher and the LINK_CFG table with the how-to-add-a-piece note
  (env LINK_BULGE, LINK_HALF, LINK_BEND_DEG, LINK_DZ, LINK_TRIS, LINK_GUARD, LINK_FILL_NOISE, LINK_REPAIR, LINK_SEED; run with MOUTH_INNER_KEEP=1.5)
Presets (the mouth is NOT a doorway: an irregular rock mass cut into the hillside, only the inner ring is rigid):
  1 Cleft      class S   tall wedge-shaped cleft that leans and narrows upwards, roof slopes down into the hill, floor ramps up
  2 Slot       class C   wide low slot under an overhanging rock lip, floor falls away inside
  3 Funnel     class C   wide funnel, ceiling meets the floor at a shallow angle at the sides, crouch height only at the narrow end
  4 Boulders   class C   wide mouth choked by fallen blocks, the crouch route winds between them
  5 Crawl      class P   wide flat lens under a ledge (CrawlSlab lens section: superellipse p 2.3, ceiling tilted down inwards)
Frame (the kit's entry frame, tunnelkit_build_clear.build_entry_horizontal): pivot = mouth floor centre on the ground, mouth at y 0 facing -y, into the hill = +y,
the socket ring (the kit's CLASSES ring: S 1.6 x 2.2, C 1.4 x 1.64, P 1.2 x 0.965) is at y = L with the empty at ring floor + mp, rotation (-90, 0, 0) (its +Z points to +y),
then a straight 0.6 m sleeve of the exact ring (open end, like the kit's sleeves). Floor at the ring is at z = FL (preset), the terrain is z = 0 in front of the mouth and
rises with the given slope behind y = 0.4.
Method: the air is a signed field (swept section, lens / wedge profile, blended into the exact kit ring polygon over the last 2.4 m); the rock is the hillside half space +
a floor slab + 6..12 free-rotated ellipsoid chunks + a thin guard shell round the air, all with large noise; air is cut out; surface nets; the skin buried deeper than
0.25 m under the terrain plane is dropped (it beds into the terrain, the way the kit's mound does). Triangles only, LOD0 / LOD1 / LOD2, collider UTM_, report JSON."""
import json, math, os, sys, time
import numpy as np
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

E = os.environ.get
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
WHICH = argv[1] if len(argv) > 1 else 'all'
SLOPE = float(argv[2]) if len(argv) > 2 else 20.0
H = float(E('MOUTH_H', '0.08'))
TARGET = int(E('MOUTH_TRIS', '60000'))
RENDER = E('MOUTH_RENDER', '1') == '1'
BURY = 0.25
BOX_W = float(E('MOUTH_BOX_W', '12'))      # grid box of a mouth (width x depth in m, 0 = no clip); 12 x 12 = 3 x 3 tiles of 4 m
BOX_D = float(E('MOUTH_BOX_D', '12'))
RING_MARGIN = float(E('MOUTH_RING_MARGIN', '0.015'))
INNER_KEEP = float(E('MOUTH_INNER_KEEP', '3'))     # vertex group strength: how hard the reduction spares the cave side of the skin
Y0 = 0.4                                   # the hillside starts here
T0 = time.time()
os.makedirs(OUT, exist_ok=True)

# the kit's ring classes (Docs/blender/tunnelkit_build_clear.py CLASSES) and stance sizes (shell report: S / C / P rings)
CLASSES = {
    'S': dict(hw=0.80, H=2.20, r=0.30, mp=1.00),
    'C': dict(hw=0.70, H=1.64, r=0.15, mp=0.80),
    'P': dict(hw=0.60, H=0.965, r=0.10, mp=0.475),
}
STANCE = {'S': (0.80, 2.20, 1.00), 'C': (0.70, 1.64, 0.80), 'P': (0.60, 0.965, 0.475)}     # half width, height, mid-body height


def log(*a):
    print('[%6.1fs]' % (time.time() - T0), *a, flush=True)


# ------------------------------------------------------------------------------------------------ numpy helpers (as cave_island_proto.py)
class VN:
    def __init__(self, seed, n=64):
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


def sstep(a, b, x):
    t = np.clip((np.asarray(x, np.float32) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def smax(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.maximum(a, b) + h * h * k * 0.25


def smin(a, b, k):
    return -smax(-a, -b, k)


CORNERS = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)])
EDGES = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]


def surface_nets(F, h, origin):
    """F > 0 inside. Returns vertices (m,3) and triangles (n,3), outward facing."""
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


def taubin(v, tris, iters=2, lam=0.5, mu=-0.53):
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


def repair_mesh(V, T, passes=4, max_hole=24):
    """surface-net topology repair (link mode): (1) every edge with more than two triangles keeps the largest forward + the largest backward triangle, the rest is removed;
    (2) small boundary loops (<= max_hole edges) are closed with a fan round their centroid. Repeats until nothing changes. Returns V, T, stats."""
    T = np.asarray(T, np.int64).copy()
    V = np.asarray(V, float)
    extra = []
    nV = len(V)
    st = dict(removed_tris=0, filled_loops=0, skipped_loops=0, passes=0)
    for _ in range(passes):
        st['passes'] += 1
        Vc = np.concatenate([V] + [np.array(extra)]) if extra else V
        n = len(T)
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        tid = np.concatenate([np.arange(n)] * 3)
        kk = np.minimum(e[:, 0], e[:, 1]) * np.int64(len(Vc) + 1) + np.maximum(e[:, 0], e[:, 1])
        order = np.argsort(kk, kind='stable')
        ks = kk[order]
        starts = np.r_[0, np.nonzero(np.diff(ks))[0] + 1]
        counts = np.diff(np.r_[starts, len(ks)])
        area = 0.5 * np.linalg.norm(np.cross(Vc[T[:, 1]] - Vc[T[:, 0]], Vc[T[:, 2]] - Vc[T[:, 0]]), axis=1)
        remove = set()
        for s_, c_ in zip(starts[counts > 2], counts[counts > 2]):
            idxs = order[s_:s_ + c_]
            fw = [i for i in idxs if e[i, 0] < e[i, 1]]
            bw = [i for i in idxs if e[i, 0] > e[i, 1]]
            keep = set()
            if fw:
                keep.add(int(tid[max(fw, key=lambda i: area[tid[i]])]))
            if bw:
                keep.add(int(tid[max(bw, key=lambda i: area[tid[i]])]))
            for i in idxs:
                if int(tid[i]) not in keep:
                    remove.add(int(tid[i]))
        if remove:
            T = np.delete(T, sorted(remove), axis=0)
            st['removed_tris'] += len(remove)
            n = len(T)
            e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
            kk = np.minimum(e[:, 0], e[:, 1]) * np.int64(len(Vc) + 1) + np.maximum(e[:, 0], e[:, 1])
            order = np.argsort(kk, kind='stable')
            ks = kk[order]
            starts = np.r_[0, np.nonzero(np.diff(ks))[0] + 1]
            counts = np.diff(np.r_[starts, len(ks)])
        bnd = e[order[starts[counts == 1]]]
        if len(bnd) == 0 and not remove:
            break
        nxt = {}
        for a, b in bnd:
            nxt.setdefault(int(a), []).append(int(b))
        used = set()
        new_tris = []
        for a0, b0 in bnd:
            a0, b0 = int(a0), int(b0)
            if (a0, b0) in used:
                continue
            loop = [a0]
            cur = b0
            used.add((a0, b0))
            ok_ = True
            while cur != a0:
                loop.append(cur)
                if len(loop) > max_hole:
                    ok_ = False
                    break
                cand = [c for c in nxt.get(cur, []) if (cur, c) not in used]
                if not cand:
                    ok_ = False
                    break
                used.add((cur, cand[0]))
                cur = cand[0]
            if ok_ and 3 <= len(loop):
                if len(loop) == 3:
                    new_tris.append([loop[0], loop[2], loop[1]])
                else:
                    cen = Vc[loop].mean(0)
                    ci = nV + len(extra)
                    extra.append(cen)
                    for i in range(len(loop)):
                        new_tris.append([loop[(i + 1) % len(loop)], loop[i], ci])
                st['filled_loops'] += 1
            else:
                st['skipped_loops'] += 1
        if new_tris:
            T = np.concatenate([T, np.array(new_tris, np.int64)])
        elif not remove:
            break
    if extra:
        V = np.concatenate([V, np.array(extra)])
    return V, T, st


def kf(y, pts):
    """smooth piecewise interpolation through (y, value) keys"""
    ys = np.array([p[0] for p in pts], float)
    vs = np.array([p[1] for p in pts], float)
    y = np.asarray(y, float)
    i = np.clip(np.searchsorted(ys, y) - 1, 0, len(pts) - 2)
    t = np.clip((y - ys[i]) / (ys[i + 1] - ys[i]), 0, 1)
    t = t * t * (3 - 2 * t)
    return vs[i] + (vs[i + 1] - vs[i]) * t


# ------------------------------------------------------------------------------------------------ presets (all 10 organic non-ring mouths)
def preset(n):
    """Returns a dict: name, cls, L (open end at y = L), FL (floor height at open end), 1D section functions of y, noise amplitude, air_fn."""
    assert n in NEW_PRESETS, 'unknown mouth preset %s (valid: 1..10)' % n
    P = NEW_PRESETS[n]()
    P['n'] = n
    P['seed'] = 7000 + n
    return P


def chunks_for(P):
    """Free-rotated ellipsoid rock chunks round the opening: (cx, cy, cz, rx, ry, rz, yaw, tilt_a, tilt_b)"""
    rng = np.random.default_rng(P['seed'])
    L, FL, wm, hm = P['L'], P['FL'], P['wm'], P['hm']
    out = []

    def add(x, y, z, rx, ry, rz):
        out.append((x, y, z, rx, ry, rz, rng.uniform(0, math.tau), rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35)))
    n = P['n']
    # side masses, front to back
    yf, yb = -1.6, L - 0.4
    ns = 4
    for side in (-1, 1):
        for k in range(ns):
            y = yf + (yb - yf) * (k + 0.5) / ns + rng.uniform(-0.4, 0.4)
            hwy = float(P['hw'](np.array([y]))[0])
            x = side * (hwy + rng.uniform(0.3, 0.9) + 0.22 * wm * (1 - k / ns) * rng.uniform(0.5, 1.0))
            add(x, y, FL + hm * rng.uniform(0.28, 0.42), rng.uniform(1.3, 2.0), rng.uniform(1.5, 2.4), hm * rng.uniform(0.40, 0.58))
    # lintel masses over the opening: front lump overhangs, then a ridge going back
    for k in range(4):
        y = -1.2 + k * 1.9 + rng.uniform(-0.3, 0.3)
        zr = float((P['zf'](np.array([y])) + P['Hh'](np.array([y])))[0])
        hwy = float(P['hw'](np.array([y]))[0])
        add(float(P['cx'](np.array([y]))[0]) + rng.uniform(-0.5, 0.5) * hwy, y, zr + rng.uniform(0.5, 0.9), hwy * rng.uniform(0.75, 1.0) + 0.7, rng.uniform(1.4, 2.0), rng.uniform(1.4, 2.0))
    # the back mass round the sleeve
    add(0.0, L - 0.4, FL + 1.1, 2.6, 2.2, 2.3)
    add(rng.uniform(-0.8, 0.8), L - 2.0, FL + 1.7, 2.4, 1.8, 1.9)
    if n == 1:      # a cleft: tall cliff-like masses either side
        add(-2.4, 0.6, 3.4, 1.6, 1.8, 3.2)
        add(2.5, 0.3, 3.6, 1.5, 1.9, 3.4)
    return out


def blobs_field(ch, X, Y, Z):
    F = None
    for (cx, cy, cz, rx, ry, rz, yaw, ta, tb) in ch:
        c, s = math.cos(yaw), math.sin(yaw)
        ca, sa, cb, sb = math.cos(ta), math.sin(ta), math.cos(tb), math.sin(tb)
        # R = Rz(yaw) Rx(ta) Ry(tb); q = R^T (p - c)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]]) @ np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
        dx, dy, dz = X - cx, Y - cy, Z - cz
        qx = R[0, 0] * dx + R[1, 0] * dy + R[2, 0] * dz
        qy = R[0, 1] * dx + R[1, 1] * dy + R[2, 1] * dz
        qz = R[0, 2] * dx + R[1, 2] * dy + R[2, 2] * dz
        f = (1.0 - np.sqrt((qx / rx) ** 2 + (qy / ry) ** 2 + (qz / rz) ** 2)) * min(rx, ry, rz)
        rr = np.random.default_rng(int(abs(cx * 977 + cy * 331 + cz * 71) * 100) % 100003)
        for _ in range(3):                      # cleavage planes: random, never axis aligned: the chunk is a fractured block, not an egg
            nrm_ = rr.normal(size=3)
            nrm_ /= np.linalg.norm(nrm_)
            off = min(rx, ry, rz) * rr.uniform(0.35, 0.8)
            f = smin(f, off - (nrm_[0] * dx + nrm_[1] * dy + nrm_[2] * dz), 0.35)
        F = f if F is None else smax(F, f, 0.7)
    return F


def terrain_z(y):
    y = np.asarray(y, float)
    return np.where(y > Y0, math.tan(math.radians(SLOPE)) * (y - Y0), 0.0)


# ------------------------------------------------------------------------------------------------ UVs (as cave_shell_build.uv_pass: UV1 box projection with smoothed per-vertex axis choice, UV2 smooth scalar)
UV_E = 1 / 2.2 / 16
CHART_OFF = {2: (0.0, 0.0), 0: (0.37, 0.19), 1: (0.61, 0.53)}
UV_SMOOTH_M = 0.6
ICM_MIN_N, ICM_ITERS, ICM_LAMBDA = 0.5, 12, 1.0


def hashn(ix, iy, iz):
    h = np.sin(ix * 127.1 + iy * 311.7 + iz * 74.7) * 43758.5453
    return h - np.floor(h)


def vnoise(P):
    i = np.floor(P)
    f = P - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * hashn(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return out


def uv_pass(me, tag):
    nv = len(me.vertices)
    V = np.empty(nv * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    assert all(len(p.vertices) == 3 for p in me.polygons)
    Lv = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', Lv)
    T = Lv.reshape(-1, 3)
    ls = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get('loop_start', ls)
    assert (ls == np.arange(len(ls)) * 3).all(), 'loops are not contiguous per triangle'
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(fn, axis=1)
    fnn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    vn_ = np.zeros_like(V)
    for k in range(3):
        for ax in range(3):
            vn_[:, ax] += np.bincount(T[:, k], weights=fn[:, ax], minlength=nv)
    vn_ /= np.maximum(np.linalg.norm(vn_, axis=1, keepdims=True), 1e-12)
    ed = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    ed = np.concatenate([ed, ed[:, ::-1]])
    elen = np.linalg.norm(V[ed[:, 0]] - V[ed[:, 1]], axis=1)
    mean_edge = float(elen.mean())
    it = int(np.clip(round(UV_SMOOTH_M / max(mean_edge, 1e-3)), 1, 8))
    deg = np.bincount(ed[:, 0], minlength=nv).astype(float)
    S = vn_.copy()
    for _ in range(it):
        acc = np.zeros_like(S)
        for ax in range(3):
            acc[:, ax] = np.bincount(ed[:, 0], weights=S[ed[:, 1], ax], minlength=nv)
        S = S + acc / np.maximum(deg, 1)[:, None]
        S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-12)
    vax = np.argmax(np.abs(S), axis=1)
    ax3 = vax[T]
    tax = np.where((ax3[:, 0] == ax3[:, 1]) | (ax3[:, 0] == ax3[:, 2]), ax3[:, 0], np.where(ax3[:, 1] == ax3[:, 2], ax3[:, 1], np.argmax(np.abs(fnn), axis=1)))
    nT = len(T)
    ekk = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    kq = ekk[:, 0].astype(np.int64) * nv + ekk[:, 1]
    tq = np.concatenate([np.arange(nT)] * 3)
    oq = np.argsort(kq, kind='stable')
    ksq, tsq = kq[oq], tq[oq]
    pair = ksq[1:] == ksq[:-1]
    pa, pb = tsq[:-1][pair], tsq[1:][pair]
    allowed = np.abs(fnn) >= ICM_MIN_N
    allowed[np.arange(nT), np.argmax(np.abs(fnn), axis=1)] = True
    tax = np.where(allowed[np.arange(nT), tax], tax, np.argmax(np.abs(fnn), axis=1))
    for itr in range(ICM_ITERS):
        cnt = np.zeros((nT, 3))
        for ax_ in range(3):
            m_ = (tax[pb] == ax_).astype(float)
            cnt[:, ax_] += np.bincount(pa, weights=m_, minlength=nT)
            m_ = (tax[pa] == ax_).astype(float)
            cnt[:, ax_] += np.bincount(pb, weights=m_, minlength=nT)
        score = ICM_LAMBDA * cnt / 3.0 + np.abs(fnn) * 0.5 + 0.3 * (np.arange(3)[None, :] == tax[:, None])
        score[~allowed] = -1e9
        new_ = np.argmax(score, axis=1)
        par = (np.arange(nT) + itr) % 2 == 0
        tax = np.where(par, new_, tax)
    uv = np.zeros((len(T), 3, 2))
    for k in range(3):
        Pk = V[T[:, k]]
        for axis, (ca, cb) in ((2, (0, 1)), (0, (1, 2)), (1, (0, 2))):
            sel = tax == axis
            uv[sel, k, 0] = Pk[sel, ca] * UV_E + CHART_OFF[axis][0]
            uv[sel, k, 1] = Pk[sel, cb] * UV_E + CHART_OFF[axis][1]
    nax = np.abs(fnn[np.arange(len(T)), tax])
    stretch = 1.0 / np.maximum(nax, 1e-3)
    wgt = area / area.sum()
    # UV2: one smooth scalar per vertex (v = 0.5): floor = sediment, walls = chalk with flowstone patches
    floor_w = sstep(0.30, 0.75, S[:, 2])
    wet = sstep(0.25, 0.75, 0.6 * vnoise(V / 1.7) + 0.4 * vnoise(V / 0.55 + 31.7))
    u = np.clip((1 - floor_w) * (0.28 + 0.40 * wet) + floor_w * (0.90 + 0.06 * wet), 0.01, 0.99)
    for nm in [l.name for l in me.uv_layers]:
        me.uv_layers.remove(me.uv_layers[nm])
    l1 = me.uv_layers.new(name='UVMap')
    l1.data.foreach_set('uv', uv.reshape(-1).astype(np.float32))
    l2 = me.uv_layers.new(name='UVMask')
    l2.data.foreach_set('uv', np.stack([u[Lv], np.full(len(Lv), 0.5)], 1).reshape(-1).astype(np.float32))
    me.update()
    st = dict(tris=int(nT), chart_share={'z': round(float((tax == 2).mean()), 3), 'x': round(float((tax == 0).mean()), 3), 'y': round(float((tax == 1).mean()), 3)},
              area_share_stretch_over_1p5=round(float(wgt[stretch > 1.5].sum()), 4), area_share_stretch_over_2=round(float(wgt[stretch > 2.0].sum()), 4))
    log('UV %s: %s' % (tag, st))
    return st


# ------------------------------------------------------------------------------------------------ presets 6..10: each type has its own cross-section family and path (air_fn), no ring tunnel with rock heaped round it.
# The kit ring is a joint-plane constraint only: each shape narrows by its own logic towards the ring size, the walls stay rough, and the exact ring zone is the last 0.5 m (the sleeve inside the neighbour).
def _y(c, fn):
    return np.asarray(fn(c['ys']), np.float32)[None, :, None]


def _zero(y):
    return 0.0 * np.asarray(y, float)


# 06 Fissure (S): a tall sheared crack between two fault planes that lean differently, gabled roof, S-bend in plan, a step in the floor, a blind chimney over the bend
L6, FL6 = 7.6, 0.5
F6 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.5, 0.0), (2.9, 0.0), (3.5, 0.32), (5.2, 0.32), (L6 - 0.4, FL6), (L6 + 2, FL6)]),
          cx=lambda y: kf(y, [(-4, 1.0), (0.4, 1.0), (2.9, -1.1), (L6 - 2.2, 0.35), (L6 - 0.4, 0.15), (L6 + 2, 0.10)]),
          sh=lambda y: kf(y, [(-4, 0.42), (L6 - 3.8, 0.38), (L6 - 1.0, 0.28), (L6 + 2, 0.26)]),
          hwf=lambda y: kf(y, [(-4, 1.5), (0.5, 1.45), (3.0, 1.32), (L6 - 2.2, 1.25), (L6, 1.18), (L6 + 2, 1.15)]),
          Hh=lambda y: kf(y, [(-4, 5.6), (0.5, 5.4), (3.0, 4.6), (L6 - 2.6, 3.7), (L6, 3.15), (L6 + 2, 3.10)]))


def air_06(c):
    X, Y, Z = c['X'], c['Y'], c['Z']
    zf, cx, sh, hwf, Hh = (_y(c, F6[k]) for k in ('zf', 'cx', 'sh', 'hwf', 'Hh'))
    dz = Z - zf
    dzp = np.clip(dz, 0, None)
    sL, sR = 1.18 * sh, 0.80 * sh                       # the two fault planes lean by different amounts: the crack narrows upwards
    left = (X - (cx - hwf + sL * dzp)) / np.sqrt(1 + sL * sL)
    right = ((cx + hwf + sR * dzp) - X) / np.sqrt(1 + sR * sR)
    top = (zf + Hh - 0.30 * np.abs(X - cx - 0.3) - Z) / 1.04          # gabled roof, ridge off the centre
    g = smin(smin(left, right, 0.12), smin(dz, top, 0.12), 0.12)
    yc = 4.5                                            # blind chimney above the bend
    xc = float(F6['cx'](np.array([yc]))[0]) + float(F6['sh'](np.array([yc]))[0]) * 4.4
    ch = (1.0 - np.hypot((X - xc) / 0.5, (Y - yc) / 0.95)) * 0.5
    ch = np.minimum(ch, np.minimum((zf + Hh + 2.4) - Z, Z - (zf + Hh - 1.2)))
    return smax(g, ch, 0.15).astype(np.float32)


# 07 Chute (C): a collapse descent, the floor drops 2.55 m at about 30 degrees as rubble steps, the roof steps down in tilted slabs, roughly round section, organic run to the end
L7, FL7 = 8.4, -2.55


def _f07_zf(y):
    t = np.asarray(y, float) - 1.0
    tc = 0.5 * (t + np.sqrt(t * t + 0.4))
    s = 4.4 - 0.5 * ((4.4 - tc) + np.sqrt((4.4 - tc) ** 2 + 0.4))
    return -0.58 * s


F7 = dict(cx=lambda y: kf(y, [(-4, 0.2), (1.5, 0.45), (4.0, -0.7), (6.0, 0.42), (L7, 0.22), (L7 + 2, 0.18)]),
          hw=lambda y: kf(y, [(-4, 2.0), (0.8, 1.95), (3.0, 1.7), (L7 - 3.0, 1.45), (L7, 1.15), (L7 + 2, 1.12)]),
          hr=lambda y: kf(y, [(-4, 3.1), (L7 - 3.8, 3.0), (L7 - 1.2, 2.25), (L7, 2.15), (L7 + 2, 2.10)]))


def air_07(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf = _y(c, _f07_zf)
    cx, hw, hr = _y(c, F7['cx']), _y(c, F7['hw']), _y(c, F7['hr'])
    R = 0.26
    q = zf / R + 0.45 * vn(X / 0.9, Y / 0.9, np.float32(1.7))               # rubble treads, risers 0.26 m, uneven across the width
    fr = q - np.floor(q)
    zs = R * (np.floor(q) + sstep(0.55, 0.9, fr))
    tdn = -zf
    m = sstep(0.05, 0.35, tdn) * (1.0 - sstep(2.25, 2.5, tdn))               # steps only on the slope, gentle at mouth and foot
    zfs = zf + m * (zs - zf)
    rb = zf + hr
    rq = rb / 0.6
    qf = 1.0 - 0.4 * sstep(L7 - 3.6, L7 - 1.4, Y)                            # keep stepped slab tilt alive through the end
    quant = 0.6 * (np.floor(rq) + sstep(0.82, 0.98, rq - np.floor(rq))) + 0.16 * (X - cx)
    roof = rb + qf * (quant - rb)
    Hr = roof - zfs
    zc = zfs + 0.2 * Hr
    a_up = roof - zc
    vv = (Z - zc) / np.where(Z > zc, a_up, 0.55 * Hr)
    r_ = (np.abs((X - cx) / hw) ** 2.1 + np.abs(vv) ** 2.1) ** (1 / 2.1)
    tube = (1.0 - r_) * np.minimum(hw, a_up)
    return smin(tube, Z - zfs, 0.24).astype(np.float32)


# 08 TwinLobe (C): two curving, canted organic arch lobes that split around a leaning, waisted rock pillar and rejoin organically — zero 90-degree angles or rectangular drops
L8, FL8 = 7.8, 0.2
F8 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.2, 0.12), (L8 - 1.4, FL8), (L8 + 2, FL8)]),
          cx=lambda y: kf(y, [(-4, 0.50), (0.5, 0.45), (2.4, -0.35), (4.6, 0.25), (L8 - 1.4, -0.18), (L8 + 2, -0.25)]),
          hw=lambda y: kf(y, [(-4, 2.7), (0.6, 2.65), (2.6, 2.55), (4.8, 2.2), (L8, 1.32), (L8 + 2, 1.28)]),
          Hh=lambda y: kf(y, [(-4, 2.55), (2.0, 2.5), (4.8, 2.35), (L8, 2.2), (L8 + 2, 2.15)]))


def _canted_lobe(X, Z, cx_, zf_, hw_, Hh_, tilt_rad):
    """Smooth elliptical/domed lobe (p=2.0), canted in the X-Z plane with a tilted undulating floor — no flat planes or 90-degree corners."""
    ct, st = np.cos(tilt_rad), np.sin(tilt_rad)
    dx = X - cx_
    dz = Z - zf_
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    zc = 0.18 * Hh_
    a_t = 0.82 * Hh_
    a_b = 0.52 * Hh_
    vv = (zr - zc) / np.where(zr > zc, a_t, a_b)
    r_ = np.sqrt((xr / hw_) ** 2 + vv ** 2)
    arch = (1.0 - r_) * np.minimum(hw_, a_t)
    floor_cut = zr + 0.06 * np.sin(0.9 * dx)
    return smin(arch, floor_cut, 0.28)


def air_08(c):
    X, Y, Z = c['X'], c['Y'], c['Z']
    zf, cx, Hh = (_y(c, F8[k]) for k in ('zf', 'cx', 'Hh'))
    # smooth bell separation around the pillar (centred near y = 3.2)
    sep = np.exp(-((Y - 3.2) / 2.25) ** 2)
    # gentle overall twist so the joined entrance & exit stay asymmetric and organic
    join_hw_L = _y(c, lambda y: kf(y, [(-4, 1.65), (0.8, 1.60), (3.2, 1.25), (5.5, 1.35), (L8, 1.28), (L8 + 2, 1.25)]))
    join_hw_R = _y(c, lambda y: kf(y, [(-4, 1.55), (0.8, 1.48), (3.0, 1.02), (5.4, 1.10), (L8, 1.00), (L8 + 2, 0.96)]))
    # Left lobe: main crouch passage, curving left around the pillar, canted ~14 deg
    cx_L = cx - 0.55 - 0.95 * sep + 0.12 * np.sin(0.75 * Y)
    zf_L = zf - 0.04 * sep + 0.08 * (X - cx_L) * (0.4 + 0.6 * sep)
    Hh_L = Hh * (0.96 + 0.06 * np.cos(0.55 * Y))
    lobe_L = _canted_lobe(X, Z, cx_L, zf_L, join_hw_L, Hh_L, np.float32(math.radians(14.0)))
    # Right lobe: naturally lower squeeze arch, curving right around the pillar, canted -16 deg
    cx_R = cx + 0.58 + 1.02 * sep - 0.10 * np.cos(0.7 * Y)
    zf_R = zf + 0.14 * sep - 0.07 * (X - cx_R)
    Hh_R = _y(c, lambda y: kf(y, [(-4, 2.25), (0.8, 2.10), (2.8, 1.35), (4.5, 1.42), (6.0, 1.95), (L8, 1.90), (L8 + 2, 1.88)]))
    lobe_R = _canted_lobe(X, Z, cx_R, zf_R, join_hw_R, Hh_R, np.float32(math.radians(-16.0)))
    # Smooth organic union of both curved lobes
    g = smax(lobe_L, lobe_R, 0.55)
    # Leaning, waisted organic rock pillar between the two curving lobes
    dzp = np.clip(Z - zf, 0, None)
    rad = 1.0 + 0.24 * np.sin(1.85 * dzp + 0.5)
    px = (X - (cx + 0.08 + 0.22 * dzp)) / (0.68 * rad)
    py = (Y - 3.2 - 0.18 * (X - cx)) / (1.45 * rad)
    pil = (1.0 - np.hypot(px, py)) * 0.78
    return smin(g, -pil, 0.26).astype(np.float32)


# 09 Terraces (C): a bedded passage: floor in three terraces, ceiling in shelves that lag the floor, wall layers with undercut ledges; riser lines, strata and walls are tilted off the axes
L9, FL9 = 8.0, 0.9
F9 = dict(cx=lambda y: kf(y, [(-4, 0.3), (0.8, 0.3), (3.5, -0.5), (L9 - 2.5, 0.25), (L9, -0.20), (L9 + 2, -0.26)]),
          hw=lambda y: kf(y, [(-4, 3.0), (0.5, 3.0), (3.0, 2.7), (L9 - 3.2, 1.9), (L9, 1.25), (L9 + 2, 1.20)]),
          hr=lambda y: kf(y, [(-4, 2.4), (L9 - 3.0, 2.3), (L9, 2.15), (L9 + 2, 2.12)]))


def _terr(t, a, b, c_):
    return 0.3 * (sstep(a, a + 0.7, t) + sstep(b, b + 0.7, t) + sstep(c_, c_ + 0.7, t))


def air_09(c):
    X, Y, Z = c['X'], c['Y'], c['Z']
    cx, hw, hr = _y(c, F9['cx']), _y(c, F9['hw']), _y(c, F9['hr'])
    wroll = 1.0 - 0.32 * sstep(L9 - 3.0, L9 - 1.2, Y)                             # keep tilted floor & strata active through the end (>= 0.68)
    t = Y + 0.24 * (X - cx)                                                       # riser lines run 13 degrees off the cross axis
    zfl = _terr(t, 1.8, 3.9, 6.0) + 0.10 * (X - cx) * wroll                       # floor canted across the passage
    zroof = _terr(t, 2.7, 4.8, 6.9) + hr + 0.10 * (X - cx) * wroll
    zl = (Z - zfl) / 0.85 + 0.30 * np.sin(0.8 * Y) + 0.14 * (X - cx)             # strata dip off the horizontal
    fr = zl - np.floor(zl)
    hw_eff = hw + 0.22 * (1.0 - 2.0 * sstep(0.05, 0.9, fr)) * wroll
    xs_ = X - cx - 0.12 * Z                                                       # walls lean about 7 degrees
    side = hw_eff - np.abs(xs_)
    return smin(smin(side, Z - zfl, 0.25), zroof - Z, 0.25).astype(np.float32)


# 10 Blister (P): a low wide lens in a canted bedding plane (10-12 degrees), scalloped roof, a lateral meander and one squeeze in the middle
L10, FL10 = 6.8, 0.0
F10 = dict(cx=lambda y: kf(y, [(-4, 0.9), (0.4, 0.9), (2.4, -1.1), (4.3, 0.8), (L10, 0.22), (L10 + 2, 0.16)]),
           th=lambda y: kf(y, [(-4, 0.21), (L10 - 3.4, 0.21), (L10, 0.18), (L10 + 2, 0.17)]),
           hw=lambda y: kf(y, [(-4, 2.7), (0.3, 2.6), (2.0, 2.1), (3.3, 1.4), (4.4, 1.9), (L10, 1.30), (L10 + 2, 1.25)]),
           Hh=lambda y: kf(y, [(-4, 1.5), (0.3, 1.45), (2.0, 1.3), (3.2, 1.16), (3.9, 1.16), (4.8, 1.3), (L10, 1.25), (L10 + 2, 1.22)]))


def air_10(c):
    X, Y, Z = c['X'], c['Y'], c['Z']
    cx, th, hw, Hh = (_y(c, F10[k]) for k in ('cx', 'th', 'hw', 'Hh'))
    ct, st = np.cos(th), np.sin(th)
    dx = X - cx
    zr = Z * ct - dx * st                                                         # height above the canted floor plane
    xr = dx * ct + Z * st
    dome = np.abs(np.sin(np.pi * xr / 0.95 + 0.9 * np.sin(0.7 * Y))) * np.abs(np.sin(np.pi * Y / 1.2 + 0.5 * np.sin(1.1 * xr)))
    Hs = Hh * (1.0 + 0.16 * (dome - 0.5))                                         # scalloped roof
    zcc = 0.12 * Hs
    a_t = 0.88 * Hs
    vv = (zr - zcc) / np.where(zr > zcc, a_t, 0.5 * Hs)
    r_ = (np.abs(xr / hw) ** 2.3 + np.abs(vv) ** 2.3) ** (1 / 2.3)
    return smin((1.0 - r_) * np.minimum(hw, a_t), zr, 0.2).astype(np.float32)


# ------------------------------------------------------------------------------------------------ presets 6..10 (new distinct organic mouths, all non-ring)
# 06 OverhangArch (S): wide sweeping arch under a heavy asymmetric cantilever overhang; gravel/scree floor rolls up toward both walls in a shallow bowl (no flat floor)
L11, FL11 = 8.0, 0.6
F11 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.0, 0.18), (5.8, 0.48), (L11, FL11), (L11 + 2, FL11)]),
           cx=lambda y: kf(y, [(-4, -0.45), (0.5, -0.35), (2.8, 0.65), (5.4, -0.30), (L11, 0.15), (L11 + 2, 0.20)]),
           hw=lambda y: kf(y, [(-4, 3.0), (0.5, 2.9), (2.6, 2.45), (5.4, 1.75), (L11, 1.32), (L11 + 2, 1.28)]),
           Hh=lambda y: kf(y, [(-4, 4.1), (0.4, 3.85), (2.4, 3.45), (5.2, 3.05), (L11, 2.90), (L11 + 2, 2.85)]))


def air_11(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, hw, Hh = (_y(c, F11[k]) for k in ('zf', 'cx', 'hw', 'Hh'))
    dx = X - cx
    # Shallow bowl floor: gravel/scree rolls up toward both walls + asymmetric cant
    bowl = 0.22 * np.clip(np.abs(dx) / np.maximum(hw, 0.5), 0, 1.2) ** 1.8 + 0.09 * dx
    floor_z = zf + bowl + 0.08 * vn(X / 1.4, Y / 1.4, np.float32(0.7))
    # Cantilever overhang leans steeply at the lip, eases into an asymmetric leaning arch
    tilt = _y(c, lambda y: kf(y, [(-4, -0.26), (1.0, -0.24), (4.5, -0.16), (L11, -0.14), (L11 + 2, -0.14)]))
    ct, st = np.cos(tilt), np.sin(tilt)
    dz = Z - floor_z
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    zc = 0.20 * Hh
    a_t = 0.80 * Hh
    vv = (zr - zc) / np.where(zr > zc, a_t, 0.55 * Hh)
    r_ = np.sqrt((xr / hw) ** 2 + vv ** 2)
    arch = (1.0 - r_) * np.minimum(hw, a_t)
    # Heavy asymmetric rib on the roof near the lip
    rib = -0.35 * np.exp(-((Y - 1.3) / 1.1) ** 2) * np.exp(-((X - cx - 0.8) / 1.6) ** 2)
    return smin(arch + rib * 0.25, Z - floor_z, 0.28).astype(np.float32)


# 07 DoglegSqueeze (C): organic Z-bend / dogleg cleft with zero line of sight; walls lean opposite ways around the two bends, floor banks into turns
L12, FL12 = 8.4, -0.5
F12 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.0, -0.18), (5.8, -0.40), (L12, FL12), (L12 + 2, FL12)]),
           cx=lambda y: kf(y, [(-4, -0.8), (0.4, -0.7), (2.7, 1.15), (5.3, -0.95), (L12, 0.18), (L12 + 2, 0.22)]),
           hw=lambda y: kf(y, [(-4, 1.85), (0.6, 1.80), (2.9, 1.26), (4.4, 1.22), (6.0, 1.32), (L12, 1.22), (L12 + 2, 1.18)]),
           Hh=lambda y: kf(y, [(-4, 2.60), (0.6, 2.50), (3.1, 2.15), (5.0, 2.22), (L12, 2.15), (L12 + 2, 2.12)]))


def air_12(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, hw, Hh = (_y(c, F12[k]) for k in ('zf', 'cx', 'hw', 'Hh'))
    # Walls lean opposite ways through the Z-bend (+16 deg then -14 deg)
    tilt = _y(c, lambda y: kf(y, [(-4, 0.28), (2.5, 0.28), (5.2, -0.24), (L12, -0.18), (L12 + 2, -0.18)]))
    bank = _y(c, lambda y: kf(y, [(-4, 0.06), (2.7, -0.11), (5.3, 0.11), (L12, -0.06), (L12 + 2, -0.06)]))
    dx = X - cx
    floor_z = zf + bank * dx + 0.07 * vn(X / 1.1, Y / 1.1, np.float32(3.1))
    dz = Z - floor_z
    ct, st = np.cos(tilt), np.sin(tilt)
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    zc = 0.20 * Hh
    a_t = 0.80 * Hh
    vv = (zr - zc) / np.where(zr > zc, a_t, 0.55 * Hh)
    r_ = np.sqrt((xr / hw) ** 2 + vv ** 2)
    return smin((1.0 - r_) * np.minimum(hw, a_t), Z - floor_z, 0.24).astype(np.float32)


# 08 BoulderChoke (C): wide collapsed-talus entrance choked by cleaved free-rotated breakdown boulders (route winds cleanly between them)
L13, FL13 = 7.8, 0.3
F13 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.5, 0.15), (L13, FL13), (L13 + 2, FL13)]),
           cx=lambda y: kf(y, [(-4, 0.25), (0.8, 0.20), (3.2, -0.55), (5.4, 0.35), (L13, -0.12), (L13 + 2, -0.16)]),
           hw=lambda y: kf(y, [(-4, 3.2), (0.6, 3.15), (2.6, 2.75), (5.0, 2.05), (L13, 1.32), (L13 + 2, 1.28)]),
           Hh=lambda y: kf(y, [(-4, 2.85), (0.6, 2.75), (3.0, 2.45), (5.4, 2.25), (L13, 2.15), (L13 + 2, 2.12)]))


def air_13(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, hw, Hh = (_y(c, F13[k]) for k in ('zf', 'cx', 'hw', 'Hh'))
    dx = X - cx
    tilt = _y(c, lambda y: kf(y, [(-4, 0.16), (3.0, 0.18), (L13, -0.14), (L13 + 2, -0.14)]))
    floor_z = zf + 0.14 * np.clip(np.abs(dx) / np.maximum(hw, 0.5), 0, 1.2) ** 1.7 + 0.08 * vn(X / 1.3, Y / 1.3, np.float32(5.2))
    dz = Z - floor_z
    ct, st = np.cos(tilt), np.sin(tilt)
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    zc = 0.18 * Hh
    a_t = 0.82 * Hh
    vv = (zr - zc) / np.where(zr > zc, a_t, 0.55 * Hh)
    r_ = np.sqrt((xr / hw) ** 2 + vv ** 2)
    return smin((1.0 - r_) * np.minimum(hw, a_t), Z - floor_z, 0.28).astype(np.float32)


def _preset_boulderchoke():
    P = _new_preset('BoulderChoke', 'C', L13, FL13, F13['zf'], F13['hw'], F13['Hh'], F13['cx'], air_13, guard=1.25)
    # Winding crouch corridor kept strictly clear of cleaved breakdown boulders
    P['boulders'] = [
        (1.65, 1.35, 0.95, 1.05),
        (-1.85, 2.35, 0.88, 0.98),
        (1.55, 3.85, 0.78, 0.88),
        (-1.55, 4.95, 0.65, 0.75),
    ]
    return P


# 09 RiftClimb (S): steep rising inclined rift (~13-16 deg walkable scree/ledge climb), tilted ~18 deg off vertical with asymmetric side pocket
L14, FL14 = 8.6, 1.85
F14 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (2.2, 0.35), (4.6, 1.02), (7.0, 1.65), (L14, FL14), (L14 + 2, FL14)]),
           cx=lambda y: kf(y, [(-4, 0.35), (0.6, 0.30), (3.0, -0.55), (5.8, 0.42), (L14, -0.15), (L14 + 2, -0.18)]),
           hw=lambda y: kf(y, [(-4, 1.75), (0.6, 1.70), (3.0, 1.48), (5.6, 1.35), (L14, 1.25), (L14 + 2, 1.22)]),
           Hh=lambda y: kf(y, [(-4, 4.2), (0.6, 4.0), (3.2, 3.55), (6.0, 3.20), (L14, 3.00), (L14 + 2, 2.95)]))


def air_14(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, hw, Hh = (_y(c, F14[k]) for k in ('zf', 'cx', 'hw', 'Hh'))
    # Subtle uneven scree ledges along the climb
    q = zf / 0.28 + 0.4 * vn(X / 1.0, Y / 1.0, np.float32(2.3))
    fr = q - np.floor(q)
    zs = 0.28 * (np.floor(q) + sstep(0.45, 0.90, fr))
    m = sstep(0.15, 0.50, zf) * (1.0 - sstep(FL14 - 0.35, FL14 - 0.05, zf))
    floor_z = zf + 0.55 * m * (zs - zf) + 0.08 * (X - cx)
    dz = Z - floor_z
    # Leaning rift (~18 deg off vertical)
    tilt = np.float32(math.radians(18.0))
    ct, st = np.cos(tilt), np.sin(tilt)
    dx = X - cx
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    zc = 0.22 * Hh
    a_t = 0.78 * Hh
    vv = (zr - zc) / np.where(zr > zc, a_t, 0.55 * Hh)
    r_ = np.sqrt((xr / hw) ** 2 + vv ** 2)
    rift = (1.0 - r_) * np.minimum(hw, a_t)
    # Asymmetric side pocket / alcove near y = 4.2
    pk = (1.0 - np.sqrt(((X - (cx - 1.35)) / 0.95) ** 2 + ((Y - 4.2) / 1.35) ** 2 + ((Z - (zf + 1.45)) / 1.35) ** 2)) * 0.75
    return smax(smin(rift, Z - floor_z, 0.24), pk, 0.30).astype(np.float32)


# 10 UnderCutCrawl (P): low asymmetric undercut slot beneath a dipping overhang slab, sweeping diagonally with curved floor trough
L15, FL15 = 7.2, -0.35
F15 = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.4, -0.18), (L15, FL15), (L15 + 2, FL15)]),
           cx=lambda y: kf(y, [(-4, -0.55), (0.6, -0.45), (2.8, 0.85), (5.0, -0.45), (L15, 0.18), (L15 + 2, 0.24)]),
           hw=lambda y: kf(y, [(-4, 2.85), (0.6, 2.75), (2.4, 2.25), (4.5, 1.58), (L15, 1.28), (L15 + 2, 1.25)]),
           Hh=lambda y: kf(y, [(-4, 1.55), (0.6, 1.48), (2.8, 1.22), (4.8, 1.28), (L15, 1.32), (L15 + 2, 1.30)]))


def air_15(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, hw, Hh = (_y(c, F15[k]) for k in ('zf', 'cx', 'hw', 'Hh'))
    dx = X - cx
    # Curved trough floor + diagonal dip (-13 deg)
    dip = np.float32(math.radians(-13.0))
    ct, st = np.cos(dip), np.sin(dip)
    floor_z = zf + 0.12 * np.clip(np.abs(dx) / np.maximum(hw, 0.5), 0, 1.2) ** 1.6 + 0.06 * vn(X / 1.0, Y / 1.0, np.float32(4.4))
    dz = Z - floor_z
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    wave = 0.10 * np.sin(0.95 * Y + 0.7 * xr)
    Hs = Hh * (1.0 + wave)
    zc = 0.16 * Hs
    a_t = 0.84 * Hs
    vv = (zr - zc) / np.where(zr > zc, a_t, 0.55 * Hs)
    r_ = np.sqrt((xr / hw) ** 2 + vv ** 2)
    return smin((1.0 - r_) * np.minimum(hw, a_t), Z - floor_z, 0.22).astype(np.float32)


# ------------------------------------------------------------------------------------------------ grid-ready replacement mouths (2026-12-19)
# Silhouettes from cave morphology (the user's references: cross-section types ellipse bedding-bound / circle / ellipse joint-bound / teardrop joint-bound,
# inclined strata, layered overhangs, ragged entrance windows; keyhole = phreatic tube cut by a later vadose slot).
# Grid rule (Docs/CaveModular_Plan.md): L <= 8.0 m, rock width at the lip <= 12 m, end section inside 3.9 x 3.6 m. They replace the round arches 02, 06, 07, 08, 09 (kept in RETIRED_PRESETS).

# 02 Teardrop (C): joint-bound teardrop section: round base, narrow leaning crack above, a chockstone wedged in the crack
L2n, FL2n = 7.6, 0.3
F2n = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.0, 0.08), (5.6, 0.2), (L2n, FL2n), (L2n + 2, FL2n)]),
           cx=lambda y: kf(y, [(-4, 0.5), (0.6, 0.4), (2.8, -0.7), (5.2, 0.45), (L2n, 0.0), (L2n + 2, 0.0)]),
           hw=lambda y: kf(y, [(-4, 1.9), (0.6, 1.85), (3.0, 1.75), (5.4, 1.55), (L2n, 1.4), (L2n + 2, 1.4)]),
           Hh=lambda y: kf(y, [(-4, 5.6), (0.6, 5.4), (3.0, 4.6), (5.4, 4.0), (L2n, 3.5), (L2n + 2, 3.5)]),
           Rb=lambda y: kf(y, [(-4, 1.9), (0.6, 1.85), (3.0, 1.75), (5.4, 1.5), (L2n, 1.4), (L2n + 2, 1.4)]),
           cb=lambda y: kf(y, [(-4, 1.55), (0.6, 1.5), (3.0, 1.45), (5.4, 1.35), (L2n, 1.2), (L2n + 2, 1.2)]),
           lean=lambda y: kf(y, [(-4, 0.16), (2.5, 0.14), (5.2, -0.10), (L2n, -0.08), (L2n + 2, -0.08)]))


def air_2n(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, Hh, Rb, cb, lean = (_y(c, F2n[k]) for k in ('zf', 'cx', 'Hh', 'Rb', 'cb', 'lean'))
    dx0 = X - cx
    floor_z = zf + 0.10 * np.clip(np.abs(dx0) / 1.6, 0, 1.2) ** 1.7 + 0.09 * vn(X / 1.3, Y / 1.3, np.float32(1.9)) + 0.03 * dx0
    dz = Z - floor_z
    dx = dx0 - lean * np.clip(dz, 0, None)                       # the crack leans with the joint dip
    bulb = (1.0 - np.sqrt((dx / Rb) ** 2 + ((dz - cb) / Rb) ** 2)) * Rb
    t = np.clip((dz - cb) / np.maximum(Hh - cb, 0.5), 0, 1)
    crack = smin(0.62 * (1 - t) ** 1.3 + 0.06 - np.abs(dx), Hh - dz, 0.15)
    air = smin(smax(bulb, crack, 0.25), dz, 0.25)
    ys0 = 2.4                                                    # chockstone: a boulder wedged in the narrowing crack, clear of the walking route
    a = np.array([ys0])
    zc_ = float(F2n['zf'](a)[0]) + 3.5
    xc_ = float(F2n['cx'](a)[0]) + float(F2n['lean'](a)[0]) * 3.5
    stone = np.sqrt((X - xc_) ** 2 + (Y - ys0) ** 2 + (Z - zc_) ** 2) - 0.75 - 0.08 * vn(X / 0.6, Y / 0.6, Z / 0.6)
    return smin(air, stone, 0.1).astype(np.float32)


# 06 Keyhole (S): phreatic tube (circle) with a narrow vadose slot cut into its floor: the front reads as a keyhole
L6k, FL6k = 7.8, 0.4
F6k = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.0, 0.12), (5.5, 0.3), (L6k, FL6k), (L6k + 2, FL6k)]),
           cx=lambda y: kf(y, [(-4, -0.3), (0.6, -0.25), (3.2, 0.55), (5.6, -0.2), (L6k, 0.1), (L6k + 2, 0.1)]),
           hw=lambda y: kf(y, [(-4, 2.1), (0.6, 2.05), (3.0, 1.8), (5.5, 1.4), (L6k, 1.15), (L6k + 2, 1.15)]),
           Hh=lambda y: kf(y, [(-4, 5.6), (0.6, 5.45), (3.0, 4.9), (5.5, 4.1), (L6k, 3.6), (L6k + 2, 3.6)]),
           Rt=lambda y: kf(y, [(-4, 2.1), (0.6, 2.05), (3.0, 1.8), (5.5, 1.4), (L6k, 1.15), (L6k + 2, 1.15)]),
           zt=lambda y: kf(y, [(-4, 3.5), (0.6, 3.4), (3.0, 3.1), (5.5, 2.7), (L6k, 2.45), (L6k + 2, 2.45)]),
           hs=lambda y: kf(y, [(-4, 1.2), (0.6, 1.15), (3.0, 1.1), (5.5, 1.1), (L6k, 1.1), (L6k + 2, 1.1)]))


def air_6k(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, Rt, zt, hs = (_y(c, F6k[k]) for k in ('zf', 'cx', 'Rt', 'zt', 'hs'))
    dx = X - cx
    floor_z = zf + 0.14 * np.clip(np.abs(dx) / np.maximum(hs, 0.5), 0, 1.3) ** 1.8 + 0.07 * vn(X / 1.2, Y / 1.2, np.float32(6.1))
    dz = Z - floor_z
    tube = (1.0 - np.sqrt(((dx - 0.35) / Rt) ** 2 + ((dz - zt) / Rt) ** 2)) * Rt
    slot = smin(hs - np.abs(dx), (zt + 0.2) - dz, 0.2)
    return smin(smax(tube, slot, 0.3), dz, 0.25).astype(np.float32)


# 07 Porch (C): rockshelter: wide low wings under a layered overhang with a taller central dome, one passage leaves from the back right corner
L7p, FL7p = 7.8, 0.6
F7p = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.0, 0.1), (4.8, 0.3), (L7p, FL7p), (L7p + 2, FL7p)]),
           cx=lambda y: kf(y, [(-4, 2.4), (3.0, 2.4), (5.0, 1.5), (6.6, 0.5), (L7p, 0.15), (L7p + 2, 0.15)]),
           hw=lambda y: kf(y, [(-4, 4.3), (1.0, 4.2), (3.0, 3.5), (5.0, 2.2), (L7p, 1.4), (L7p + 2, 1.4)]),
           Hh=lambda y: kf(y, [(-4, 3.5), (1.0, 3.3), (3.0, 2.9), (4.8, 2.4), (L7p, 2.4), (L7p + 2, 2.4)]),
           cp=lambda y: kf(y, [(-4, 0.0), (1.0, 0.1), (4.6, 0.5), (5.8, 0.8)]),
           hwl=lambda y: kf(y, [(-4, 4.3), (1.0, 4.2), (3.0, 3.5), (4.8, 2.0), (5.8, 0.1)]),
           Hl=lambda y: kf(y, [(-4, 2.2), (1.0, 2.1), (3.0, 1.9), (4.8, 1.4), (5.8, 0.8)]),
           hwu=lambda y: kf(y, [(-4, 2.9), (1.0, 2.8), (3.0, 2.3), (4.2, 1.0), (4.8, 0.05)]),
           Hu=lambda y: kf(y, [(-4, 3.5), (1.0, 3.3), (3.0, 2.9), (4.2, 2.3), (4.8, 1.5)]))


def air_7p(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cxt, cp, hwl, Hl, hwu, Hu = (_y(c, F7p[k]) for k in ('zf', 'cx', 'cp', 'hwl', 'Hl', 'hwu', 'Hu'))
    dxp = X - cp
    floor_z = zf + 0.28 * np.clip(np.abs(dxp) / np.maximum(hwl, 1.0), 0, 1.1) ** 1.8 + 0.08 * vn(X / 1.4, Y / 1.4, np.float32(7.7))
    dz = Z - floor_z
    low = (1.0 - np.sqrt((dxp / np.maximum(hwl, 0.05)) ** 2 + (dz / np.maximum(Hl, 0.05)) ** 2)) * np.minimum(np.maximum(hwl, 0.05), Hl)
    up = (1.0 - np.sqrt(((dxp - 0.4) / np.maximum(hwu, 0.05)) ** 2 + (dz / np.maximum(Hu, 0.05)) ** 2)) * np.minimum(np.maximum(hwu, 0.05), Hu)
    dxt = X - cxt
    zc = 0.20 * 2.4
    vv = (dz - zc) / np.where(dz > zc, 0.80 * 2.4, 0.55 * 2.4)
    tun = (1.0 - np.sqrt((dxt / 1.3) ** 2 + vv ** 2)) * 1.3
    return smin(smax(smax(low, up, 0.3), tun, 0.3), dz, 0.25).astype(np.float32)


# 08 DipLens (C): bedding-bound ellipse: a thin lens tilted with the strata (about 35 degrees), bedding-parallel ledges on its faces, a rolling floor cut into it
L8d, FL8d = 7.4, 0.0
F8d = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (3.0, -0.08), (5.5, -0.05), (L8d, FL8d), (L8d + 2, FL8d)]),
           cx=lambda y: kf(y, [(-4, -0.2), (0.6, -0.15), (3.0, 0.5), (5.4, -0.2), (L8d, 0.1), (L8d + 2, 0.1)]),
           hw=lambda y: kf(y, [(-4, 2.9), (0.6, 2.8), (3.0, 2.4), (5.5, 2.1), (L8d, 1.9), (L8d + 2, 1.9)]),
           Hh=lambda y: kf(y, [(-4, 4.2), (0.6, 4.1), (3.0, 3.6), (5.5, 3.2), (L8d, 2.7), (L8d + 2, 2.7)]),
           a=lambda y: kf(y, [(-4, 3.3), (0.6, 3.2), (3.0, 2.9), (5.5, 2.5), (L8d, 2.3), (L8d + 2, 2.3)]),
           b=lambda y: kf(y, [(-4, 1.3), (0.6, 1.28), (3.0, 1.2), (5.5, 1.1), (L8d, 1.0), (L8d + 2, 1.0)]),
           cz=lambda y: kf(y, [(-4, 1.9), (0.6, 1.8), (3.0, 1.5), (5.5, 1.2), (L8d, 1.0), (L8d + 2, 1.0)]),
           dip=lambda y: kf(y, [(-4, 0.62), (3.0, 0.60), (5.5, 0.56), (L8d, 0.52), (L8d + 2, 0.52)]))


def air_8d(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, a, b, cz, dip = (_y(c, F8d[k]) for k in ('zf', 'cx', 'a', 'b', 'cz', 'dip'))
    dx = X - cx
    floor_z = zf + 0.10 * np.clip(np.abs(dx) / 1.8, 0, 1.2) ** 1.7 + 0.08 * vn(X / 1.2, Y / 1.2, np.float32(8.3))
    dz = Z - floor_z
    ct, st = np.cos(dip), np.sin(dip)
    xr = dx * ct + (dz - cz) * st
    zr = -dx * st + (dz - cz) * ct
    zr = zr + 0.07 * np.sin(6.5 * zr + 0.8 * vn(X / 1.5, Y / 1.5, Z / 1.5))      # ledges parallel to the bedding
    lens = (1.0 - np.sqrt((xr / a) ** 2 + (zr / b) ** 2)) * b
    return smin(lens, dz, 0.25).astype(np.float32)


# 09 Skylight (C): collapse window: the passage climbs a debris cone and a roof collapse opens a hole to the sky, ringed by a low rock collar
L9s, FL9s = 7.6, 2.2
F9s = dict(zf=lambda y: kf(y, [(-4, 0.0), (0.6, 0.0), (2.0, 0.7), (4.0, 1.6), (5.8, 2.1), (L9s, FL9s), (L9s + 2, FL9s)]),
           cx=lambda y: kf(y, [(-4, 0.3), (0.6, 0.25), (3.0, -0.5), (5.5, 0.3), (L9s, 0.0), (L9s + 2, 0.0)]),
           hw=lambda y: kf(y, [(-4, 2.4), (0.6, 2.3), (3.0, 2.0), (5.0, 1.7), (L9s, 1.4), (L9s + 2, 1.4)]),
           Hh=lambda y: kf(y, [(-4, 3.1), (0.6, 3.0), (3.0, 2.7), (5.0, 2.5), (L9s, 2.4), (L9s + 2, 2.4)]))
SKY9 = (0.7, 4.6)


def air_9s(c):
    X, Y, Z, vn = c['X'], c['Y'], c['Z'], c['vn']
    zf, cx, hw, Hh = (_y(c, F9s[k]) for k in ('zf', 'cx', 'hw', 'Hh'))
    dx = X - cx
    r2 = (X - SKY9[0]) ** 2 + (Y - SKY9[1]) ** 2
    floor_z = zf + 0.55 * np.exp(-r2 / (2 * 1.4 ** 2)) + 0.10 * np.clip(np.abs(dx) / np.maximum(hw, 0.5), 0, 1.2) ** 1.7 + 0.09 * vn(X / 1.2, Y / 1.2, np.float32(9.4))
    dz = Z - floor_z
    tilt = np.float32(0.12)
    ct, st = np.cos(tilt), np.sin(tilt)
    xr = dx * ct + dz * st
    zr = -dx * st + dz * ct
    zc = 0.20 * Hh
    vv = (zr - zc) / np.where(zr > zc, 0.80 * Hh, 0.55 * Hh)
    arch = (1.0 - np.sqrt((xr / hw) ** 2 + vv ** 2)) * np.minimum(hw, 0.80 * Hh)
    sky = 1.15 + 0.18 * vn(X / 1.2, Y / 1.2, np.float32(3.3)) - np.sqrt(r2)           # a shaft to the sky, no upper limit
    if _LINK_BUILD:
        sky = sky - 50.0                                                                # link mode: no sky shaft at the link ends (a roof shaft may sit mid-passage later)
    return smin(smax(arch, sky, 0.3), dz, 0.25).astype(np.float32)


def _rock_top_9s(X, Y, Z, vn):
    """the rock over the passage is capped about 1.1 m above its roof, so the skylight breaks through a low collar and not a tower"""
    return F9s['zf'](Y) + F9s['Hh'](Y) + 1.1 + 0.5 * vn(X / 2.0, Y / 2.0, np.float32(5.5))


def _preset_skylight():
    P = _new_preset('Skylight', 'C', L9s, FL9s, F9s['zf'], F9s['hw'], F9s['Hh'], F9s['cx'], air_9s, guard=1.25)
    P['rock_top'] = _rock_top_9s
    return P


def _new_preset(name, cls, L, FL, zf, hw, Hh, cx, air_fn, guard=1.25):
    return dict(name=name, cls=cls, L=L, FL=FL, zf=zf, hw=hw, Hh=Hh, cx=cx, lean=_zero, taper=_zero,
                pe=2.6, qe=0.5, na=0.07, guard=guard, wm=3.0, hm=3.0, yf=-0.5, air_fn=air_fn,
                no_ring=True, ring_blend=(L - 1.0, L - 0.1), ground_nz=0.55, chunks_fn=lambda P: [])


# Retired 2026-12-19 (the user: weaker, they all read as round arches from the front). Kept here, not built; to rebuild one, copy its line into NEW_PRESETS under its old number.
RETIRED_PRESETS = {
    '02_Chute': lambda: _new_preset('Chute', 'C', L7, FL7, _f07_zf, F7['hw'], F7['hr'], F7['cx'], air_07, guard=1.30),
    '06_OverhangArch': lambda: _new_preset('OverhangArch', 'S', L11, FL11, F11['zf'], F11['hw'], F11['Hh'], F11['cx'], air_11, guard=1.20),
    '07_DoglegSqueeze': lambda: _new_preset('DoglegSqueeze', 'C', L12, FL12, F12['zf'], F12['hw'], F12['Hh'], F12['cx'], air_12, guard=1.30),
    '08_BoulderChoke': lambda: _preset_boulderchoke(),
    '09_RiftClimb': lambda: _new_preset('RiftClimb', 'S', L14, FL14, F14['zf'], F14['hw'], F14['Hh'], F14['cx'], air_14, guard=1.20),
}

NEW_PRESETS = {
    1: lambda: _new_preset('Fissure', 'S', L6, FL6, F6['zf'], F6['hwf'], F6['Hh'], F6['cx'], air_06, guard=1.15),
    2: lambda: _new_preset('Teardrop', 'C', L2n, FL2n, F2n['zf'], F2n['hw'], F2n['Hh'], F2n['cx'], air_2n, guard=1.25),
    3: lambda: _new_preset('TwinLobe', 'C', L8, FL8, F8['zf'], F8['hw'], F8['Hh'], F8['cx'], air_08, guard=1.20),
    4: lambda: _new_preset('Terraces', 'C', L9, FL9, lambda y: kf(y, [(-4, 0.0), (1.8, 0.0), (2.3, 0.3), (3.9, 0.3), (4.4, 0.6), (6.0, 0.6), (6.5, 0.9), (L9 + 2, 0.9)]),
                           F9['hw'], F9['hr'], F9['cx'], air_09, guard=1.25),
    5: lambda: _new_preset('Blister', 'P', L10, FL10, _zero, F10['hw'], F10['Hh'], F10['cx'], air_10, guard=1.45),
    6: lambda: _new_preset('Keyhole', 'S', L6k, FL6k, F6k['zf'], F6k['hw'], F6k['Hh'], F6k['cx'], air_6k, guard=1.20),
    7: lambda: _new_preset('Porch', 'C', L7p, FL7p, F7p['zf'], F7p['hw'], F7p['Hh'], F7p['cx'], air_7p, guard=1.15),
    8: lambda: _new_preset('DipLens', 'C', L8d, FL8d, F8d['zf'], F8d['hw'], F8d['Hh'], F8d['cx'], air_8d, guard=1.25),
    9: _preset_skylight,
    10: lambda: _new_preset('UnderCutCrawl', 'P', L15, FL15, F15['zf'], F15['hw'], F15['Hh'], F15['cx'], air_15, guard=1.45),
}


# ------------------------------------------------------------------------------------------------ build one preset
def build(n):
    P = preset(n)
    name = 'TT_Cave_Mouth_%02d_%s' % (n, P['name'])
    L, FL, cls = P['L'], P['FL'], P['cls']
    C = CLASSES[cls]
    log('=== %s class %s L %.1f slope %.0f' % (name, cls, L, SLOPE))
    xm = 8.0
    ylo, yhi = -4.2, L + 0.9
    yy_ = np.linspace(ylo, yhi, 60)
    roof_max = float((P['zf'](yy_) + P['Hh'](yy_)).max())
    zlo, zhi = min(FL, 0.0) - 1.3, max(roof_max + P['guard'] * 1.6 + 1.2, P['hm'] + FL + 1.8)     # the grid must reach above the top of the rock, or the mound is open at the top
    xs = np.arange(-xm, xm + H / 2, H, dtype=np.float32)
    ys = np.arange(ylo, yhi + H / 2, H, dtype=np.float32)
    zs = np.arange(zlo, zhi + H / 2, H, dtype=np.float32)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    log('grid', len(xs), len(ys), len(zs), '= %.1f M' % (len(xs) * len(ys) * len(zs) / 1e6))
    vn = VN(P['seed'])
    s1 = lambda f: np.asarray(f(ys), np.float32)[None, :, None]
    zf, hw, Hh, cx, lean, taper = s1(P['zf']), s1(P['hw']), s1(P['Hh']), s1(P['cx']), s1(P['lean']), s1(P['taper'])
    dz = Z - zf
    dzp = np.clip(dz, 0, None)
    hwz = hw * (1 - taper * np.clip(dz / Hh, 0, 1))
    dx = X - cx - lean * dzp
    u = dx / hwz
    # a superellipse section (flat floor cut by dz): distance-like, no steep walls for the grid to terrace on
    zc = zf + 0.12 * Hh
    a_t = 0.88 * Hh
    vv_ = (Z - zc) / np.where(Z > zc, a_t, 0.5 * Hh)
    r_ = (np.abs(u) ** P['pe'] + np.abs(vv_) ** P['pe']) ** (1.0 / P['pe'])
    g = smin((1.0 - r_) * np.minimum(hwz, a_t), dz, 0.25)
    del zc, vv_, r_, dzp
    if P.get('air_fn'):
        g = P['air_fn'](dict(X=X, Y=Y, Z=Z, xs=xs, ys=ys, zs=zs, vn=vn, H=H, SLOPE=SLOPE)).astype(np.float32)
    rb_ = P.get('ring_blend', (L - 2.4, L - 0.4))
    nz_air = fbm(vn, X / 0.9, Y / 0.9, Z / 0.9) + 0.4 * vn(X / 0.28, Y / 0.28, Z / 0.28)
    quiet = sstep(0.05, 0.9, dz)                                                            # the floor only undulates, the roof and walls are rough
    # organic cross-section and rough walls all the way through y = L + 0.9 (no portal/ring blend at the end)
    na_y = (P['na'] * (1.0 + 1.1 * (1.0 - sstep(0.0, L - 1.5, ys))))[None, :, None]
    air = (g + na_y * nz_air * quiet + 0.04 * nz_air * (1 - quiet)).astype(np.float32)
    air_env = air - 3.0 * (1.0 - sstep(P['yf'] - 0.5, P['yf'] + 0.7, ys))[None, :, None]    # the guard shell has a front (no tunnel of rock to the grid edge); the carve itself keeps a clear forecourt
    del g, u, dx
    log('air field done')
    # the rock
    tz = np.asarray(terrain_z(ys), np.float32)[None, :, None]
    F_hill = tz - 0.3 - Z
    slab_top = zf - 0.32 * (1 - sstep(-1.0, 0.0, Y)) - 0.5 * sstep(hw, hw + 1.2, np.abs(X - cx))
    F_slab = slab_top - Z
    ch = P['chunks_fn'](P) if 'chunks_fn' in P else chunks_for(P)
    F_bl = blobs_field(ch, X, Y, Z) if ch else np.float32(-9.0)
    Tn = 0.5 + 0.5 * fbm(vn, X / 2.6 + 9, Y / 2.6, Z / 2.6, 3)
    F_env = P['guard'] * (0.8 + 0.7 * np.clip(Tn, 0, 1)) * sstep(P['yf'] - 0.3, P['yf'] + 0.1, Y) + air_env
    del Tn, air_env
    # Organic oversized rock flange around y = L (exceeds CAVE_OUTLET 3.9 x 3.6 m) so smaller mouths seal the outlet with an inward-facing (+y) cave wall face
    fl_q = np.sqrt((X / 2.85) ** 2 + ((Y - (L - 0.1)) / 0.95) ** 2 + ((Z - (FL + 1.75)) / 2.65) ** 2)
    F_flange = (1.0 - fl_q) * 1.15 + 0.25 * fbm(vn, X / 1.6 + 4.1, Y / 1.6, Z / 1.6 + 2.3, 2)
    F_up = smax(smax(F_env, F_bl, 0.4), F_flange, 0.35)
    if P.get('rock_top'):                                   # optional cap on the rock above the passage (hillside rock under the terrain is not capped)
        F_up = smin(F_up, P['rock_top'](X, Y, Z, vn) - Z, 0.4)
    F_sol = smax(smax(F_hill, F_slab, 0.25), F_up, 0.3)
    del F_flange
    d_out = np.clip(-air, 0, None)
    ramp = sstep(0.4, 1.7, d_out)
    big = fbm(vn, X / 2.2 + 3, Y / 2.2 + 5, Z / 2.2, 3) + 0.5 * fbm(vn, X / 0.8, Y / 0.8, Z / 0.8, 2)
    ridged = 1.0 - 2.0 * np.abs(fbm(vn, X / 1.5 + 7, Y / 1.5 + 2, Z / 1.5 + 4, 3))
    F_sol = F_sol + 0.5 * ramp * big + 0.38 * ramp * ridged
    # Sculpt the back flange face organically (+y normal into the cave, tilted off the Y axis) instead of leaving y = yhi open
    y_back = L + 0.15 + 0.16 * X + 0.12 * (Z - FL) + 0.34 * fbm(vn, X / 1.4, Y / 1.4, Z / 1.4, 2)
    F_sol = smin(F_sol, y_back - Y, 0.25)
    F = smin(F_sol, -air, 0.22)
    if 'boulders' in P:
        Fb = None
        for (bx, by, bh, br) in P['boulders']:
            zfl = float(P['zf'](np.array([by]))[0])
            rng2 = np.random.default_rng(int(bx * 100 + by * 1000) % 99999)
            ch_b = [(bx, by, zfl + bh * 0.55, br, br * rng2.uniform(0.8, 1.2), bh, rng2.uniform(0, math.tau), rng2.uniform(-0.3, 0.3), rng2.uniform(-0.3, 0.3))]
            f = blobs_field(ch_b, X, Y, Z) + 0.12 * fbm(vn, X / 0.5 + bx, Y / 0.5 + by, Z / 0.5)
            Fb = f if Fb is None else smax(Fb, f, 0.1)
        F = smax(F, Fb, 0.12)
    del F_sol, F_bl, F_env, F_hill, F_slab, big, ramp, d_out, ridged
    F = F.astype(np.float32)
    F[:, :, -1] = -1.0                                  # close the rock on all outer box sides (including back so the organic flange forms a solid +y face)
    F[0, :, :] = -1.0
    F[:, 0, :] = -1.0
    F[-1, :, :] = -1.0
    F[:, -1, :] = -1.0

    def boxblur(a, k):
        out = a
        for ax in range(3):
            pad = [(0, 0)] * 3
            pad[ax] = (k // 2 + 1, k // 2)
            c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax, dtype=np.float32)
            n_ = out.shape[ax]
            lo = [slice(None)] * 3
            hi = [slice(None)] * 3
            lo[ax] = slice(0, n_)
            hi[ax] = slice(k, k + n_)
            out = (c[tuple(hi)] - c[tuple(lo)]) / k
        return out
    # thin films and shards (thinner than about 0.5 m) vanish, thick rock keeps its surface; the neck keeps the exact ring
    Fb = boxblur(boxblur(F, 5), 5)
    thick = boxblur((Fb > 0.02).astype(np.float32), 9) > 0.02           # rock that is thick, grown by about 0.3 m: inside it the surface keeps every sharp detail
    F = np.where(thick, F, np.minimum(F, -0.05)).astype(np.float32)
    del Fb, thick
    if E('MOUTH_DEBUG', '0') == '1':
        for xx, yy in ((0.0, 0.5), (-1.5, 1.5), (1.5, 1.5), (-1.5, 3.0), (1.0, 3.0), (-2.5, 0.5)):
            j = int(round((yy - ys[0]) / H))
            i = int(round((xx - xs[0]) / H))
            col = [(round(float(zs[k]), 2), round(float(F[i, j, k]), 2), round(float(air[i, j, k]), 2)) for k in range(0, len(zs), 5)]
            log('column x%.1f y%.1f (z, F, air):' % (xx, yy), col)
    if E('MOUTH_DEBUG', '0') == '1':
        for xx in (0.0, -2.0):
            i = int(round((xx - xs[0]) / H))
            print('SLICE x=%.1f   rows: z from top to bottom (0.2 m), columns: y from %.1f to %.1f (0.2 m)   # = rock' % (xx, ys[0], ys[-1]))
            for k in range(len(zs) - 1, -1, -3):
                print('%5.1f ' % zs[k] + ''.join('#' if F[i, j, k] > 0 else '.' for j in range(0, len(ys), 2)))
    log('rock field done')
    V, T = surface_nets(F, H, np.array([xs[0], ys[0], zs[0]], float))
    log('surface nets: %d verts %d tris' % (len(V), len(T)))

    def grid_air(p):
        i = np.clip(np.rint((p[:, 0] - xs[0]) / H).astype(int), 0, len(xs) - 1)
        j = np.clip(np.rint((p[:, 1] - ys[0]) / H).astype(int), 0, len(ys) - 1)
        k = np.clip(np.rint((p[:, 2] - zs[0]) / H).astype(int), 0, len(zs) - 1)
        return air[i, j, k]
    # bury: drop the outer skin deeper than BURY under the terrain plane (keep air-adjacent skin and the back flange!)
    av = grid_air(V)
    buried = (V[:, 2] < terrain_z(V[:, 1]) - BURY) & (np.abs(av) > 0.35) & (V[:, 1] < L - 0.8)
    keep = ~buried[T].all(1)
    T = T[keep]
    used = np.unique(T)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    V, T = V[used], remap[T]
    # grid box (Docs/CaveModular_Plan.md, option A: 3 x 3 tiles = 12 x 12 m): rock outside the box is cut away, then the small leftovers go with the floating pieces below
    if BOX_W > 0:
        cen_ = (V[T[:, 0]] + V[T[:, 1]] + V[T[:, 2]]) / 3
        inbox = (np.abs(cen_[:, 0]) <= BOX_W / 2) & (cen_[:, 1] >= (L + 0.15) - BOX_D)
        log('box clip %.0f x %.0f m: %d of %d triangles outside' % (BOX_W, BOX_D, int((~inbox).sum()), len(T)))
        T = T[inbox]
        used = np.unique(T)
        remap = -np.ones(len(V), np.int64)
        remap[used] = np.arange(len(used))
        V, T = V[used], remap[T]
    # drop small floating pieces
    nv = len(V)
    par = np.arange(nv)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in T:
        for p, q in ((a, b), (b, c)):
            rp, rq = find(p), find(q)
            if rp != rq:
                par[rp] = rq
    roots = np.array([find(a) for a in T[:, 0]])
    uq, cnt = np.unique(roots, return_counts=True)
    big_roots = set(uq[cnt >= int(E('MOUTH_MIN_COMPONENT', '300'))].tolist())      # floating bits below this are dropped
    T = T[np.array([r in big_roots for r in roots])]
    used = np.unique(T)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    V, T = V[used], remap[T]
    V = taubin(V, T, 2)
    log('after bury / cleanup: %d tris' % len(T))
    # slots: floor (up-facing skin next to the air) = TT_Ground, the rest TT_Earth
    a_, b_, c_ = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    nrm = np.cross(b_ - a_, c_ - a_)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    cen = (a_ + b_ + c_) / 3
    mat = ((nrm[:, 2] > P.get('ground_nz', 0.6)) & (np.abs(grid_air(cen)) < 0.25)).astype(np.int32)

    # ---------------------------------------------------------------------------- Blender objects
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    me = bpy.data.meshes.new(name + '_LOD0')
    me.from_pydata(V.tolist(), [], T.tolist())
    me.update()
    m_earth = bpy.data.materials.new('TT_Earth')
    m_earth.diffuse_color = (0.55, 0.47, 0.38, 1)
    m_ground = bpy.data.materials.new('TT_Ground')
    m_ground.diffuse_color = (0.72, 0.66, 0.52, 1)
    me.materials.append(m_earth)
    me.materials.append(m_ground)
    me.polygons.foreach_set('material_index', mat)
    ob = bpy.data.objects.new(name + '_LOD0', me)
    sc.collection.objects.link(ob)

    def decimate(src, ratio, nm, vgroup=None):
        o2 = src.copy()
        o2.data = src.data.copy()
        o2.name = nm
        sc.collection.objects.link(o2)
        d = o2.modifiers.new('dec', 'DECIMATE')
        d.decimate_type, d.ratio, d.use_collapse_triangulate = 'COLLAPSE', min(1.0, ratio), True
        d.delimit = {'MATERIAL'}
        if vgroup:
            d.vertex_group = vgroup
            d.vertex_group_factor = INNER_KEEP
            d.invert_vertex_group = E('MOUTH_INVERT', '1') == '1'
        bpy.ops.object.select_all(action='DESELECT')
        o2.select_set(True)
        bpy.context.view_layer.objects.active = o2
        bpy.ops.object.modifier_apply(modifier=d.name)
        return o2
    vg = ob.vertex_groups.new(name='inner')
    wv = np.where(np.abs(grid_air(V)) < 0.5, 1.0, 0.0)
    for w_ in (1.0, 0.0):
        idx_ = np.where(wv == w_)[0].tolist()
        if idx_:
            vg.add(idx_, w_, 'REPLACE')
    lod0 = decimate(ob, TARGET / float(len(T)), name + '_LOD0x', vgroup='inner')
    bpy.data.objects.remove(ob)
    lod0.name = name + '_LOD0'
    t0 = len(lod0.data.polygons)
    lod1 = decimate(lod0, 0.35, name + '_LOD1')
    lod2 = decimate(lod0, 0.12, name + '_LOD2')
    col = decimate(lod0, (2000.0 if P.get('air_fn') else 1500.0) / t0, 'UTM_' + name)
    uvrep = {}
    if E('MOUTH_UV', 'auto') == '1' or (E('MOUTH_UV', 'auto') == 'auto' and P.get('air_fn')):
        for o in (lod0, lod1, lod2):
            uvrep[o.name] = uv_pass(o.data, o.name)
        for nm_ in [l.name for l in col.data.uv_layers]:
            col.data.uv_layers.remove(col.data.uv_layers[nm_])
    slots = {}
    for o in (lod0, lod1, lod2, col):
        mi = np.array([p.material_index for p in o.data.polygons])
        slots[o.name] = dict(total=int(len(mi)), TT_Earth=int((mi == 0).sum()), TT_Ground=int((mi == 1).sum()))
    # the socket empty (kit: location ring floor + mp, rotation (-90, 0, atan2(-out.x, out.y)) with out = +y)
    emp = bpy.data.objects.new('1', None)
    emp.empty_display_type = 'SINGLE_ARROW'
    emp.empty_display_size = 0.5
    emp.location = (0.0, L, FL + C['mp'])
    emp.rotation_euler = (math.radians(-90), 0, 0)
    sc.collection.objects.link(emp)

    # ---------------------------------------------------------------------------- analysis (LOD0 + the terrain in front of the mouth)
    def terrain_mesh(ymin, ymax, half=14.0):
        vs, fs = [], []
        ysamp = [ymin, Y0, ymax] if ymax > Y0 else [ymin, ymax]
        for yy in ysamp:
            vs.append((-half, yy, float(terrain_z(yy))))
            vs.append((half, yy, float(terrain_z(yy))))
        for i in range(len(ysamp) - 1):
            a = 2 * i
            fs.append((a, a + 1, a + 3, a + 2))
        return vs, fs
    tvs, tfs = terrain_mesh(-9.0, 0.0)
    ter = bpy.data.meshes.new('terrain_front')
    ter.from_pydata(tvs, [], tfs)
    ter.update()
    bm = bmesh.new()
    bm.from_mesh(ter)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ter)
    bm.free()
    mesh_v = [v.co.copy() for v in lod0.data.vertices]
    mesh_t = [tuple(p.vertices) for p in lod0.data.polygons]
    allv = mesh_v + [Vector(v) for v in tvs]
    tris_all = list(mesh_t)
    for f in tfs:
        tris_all.append((len(mesh_v) + f[0], len(mesh_v) + f[1], len(mesh_v) + f[2]))
        tris_all.append((len(mesh_v) + f[0], len(mesh_v) + f[2], len(mesh_v) + f[3]))
    tree = BVHTree.FromPolygons(allv, tris_all)
    rep = route_check(P, tree, cls)
    rep['stats'] = mesh_stats(lod0, n)
    rep['uv'] = uvrep
    P['_route'] = rep.get('route_xy')
    rep.update(dict(preset=n, name=name, cls=cls, slope_deg=SLOPE, L=L, FL=FL, voxel=H, tris=slots,
                    no_ring=bool(P.get('no_ring', False)),
                    chunks=len(ch), boulders=len(P.get('boulders', [])), build_seconds=round(time.time() - T0, 1)))
    # end cross-section at y = L (air slice, for sizing the oversized cave shell outlet)
    jL = int(np.argmin(np.abs(ys - L)))
    slL = air[:, jL, :] > 0
    if slL.any():
        xi_L, zi_L = np.where(slL)
        xmn_L, xmx_L = float(xs[xi_L.min()]), float(xs[xi_L.max()])
        zmn_L, zmx_L = float(zs[zi_L.min()]), float(zs[zi_L.max()])
        rep['end_section'] = dict(x_min=round(xmn_L, 2), x_max=round(xmx_L, 2), width_m=round(xmx_L - xmn_L, 2),
                                  z_min_rel=round(zmn_L - FL, 2), z_max_rel=round(zmx_L - FL, 2), height_m=round(zmx_L - zmn_L, 2))
    # mouth width at y = 0: the air slice (any air / passable height)
    j0 = int(np.argmin(np.abs(ys - 0.0)))
    sl = air[:, j0, :] > 0
    zcol = zs[None, :] - float(P['zf'](np.array([0.0]))[0])
    anyw = sl.any(1)
    xany = xs[anyw]
    hgt = (sl & (zcol > -0.05)).sum(1) * H
    passable = hgt >= STANCE[cls][1]
    rep['mouth_width_any_m'] = round(float(xany.max() - xany.min()), 2) if anyw.any() else 0
    rep['mouth_width_passable_m'] = round(float(xs[passable].max() - xs[passable].min()), 2) if passable.any() else 0
    # rock width at the lip: the skin above the terrain plane near y 0
    vv = np.array([v.co[:] for v in lod0.data.vertices])
    sel = (np.abs(vv[:, 1] - 0.5) < 1.0) & (vv[:, 2] > terrain_z(vv[:, 1]) + 0.2)
    rep['rock_width_at_lip_m'] = round(float(vv[sel, 0].max() - vv[sel, 0].min()), 2) if sel.any() else 0
    rep['rock_height_above_floor_m'] = round(float(vv[:, 2].max()), 2)
    rep['slot_limit_65000_ok'] = bool(all(max(v['TT_Earth'], v['TT_Ground']) < 65000 for v in slots.values()))
    # ---------------------------------------------------------------------------- export
    bpy.ops.object.select_all(action='DESELECT')
    for o in (lod0, lod1, lod2, col, emp):
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '_s%d.fbx' % SLOPE), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    json.dump(rep, open(os.path.join(OUT, name + '_s%d.json' % SLOPE), 'w'), indent=1)
    log('exported', name, json.dumps(rep)[:600])
    if RENDER:
        renders(name, P, lod0, col, [lod1, lod2], tvs, tfs, tree, L, FL)
    return rep


# ------------------------------------------------------------------------------------------------ route check
def route_check(P, tree, cls):
    hwS, HS, mid = STANCE[cls]
    L, FL = P['L'], P['FL']
    cell = 0.25
    xs = np.arange(-7.0, 7.0 + 1e-6, cell)
    ys = np.arange(-3.0, L + 0.5 + 1e-6, cell)
    ztop = 14.0
    nodes = {}
    angs = [i * math.pi / 6 for i in range(12)]
    dirs = [Vector((math.cos(a), math.sin(a), 0)) for a in angs]
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            pos = Vector((x, y, ztop))
            for _ in range(12):
                h = tree.ray_cast(pos, Vector((0, 0, -1)))
                if h[0] is None:
                    break
                if h[1].z > 0.707:
                    up = tree.ray_cast(h[0] + Vector((0, 0, 0.03)), Vector((0, 0, 1)))
                    head = (up[3] + 0.03) if up[0] is not None else 99.0
                    if head >= HS:
                        o = h[0] + Vector((0, 0, mid))
                        wc = 99.0
                        for d in dirs:
                            r = tree.ray_cast(o, d, 3.0)
                            if r[0] is not None:
                                wc = min(wc, r[3])
                        if wc >= hwS - 0.02:
                            nodes.setdefault((i, j), []).append((float(h[0].z), float(head), float(wc), float(h[1].z)))
                pos = h[0] + Vector((0, 0, -0.004))
    # BFS over (i, j, k)
    goal_y = int(round((L - 0.5 + 3.0) / cell))
    goal_i = int(round((0.0 + 7.0) / cell))
    # sources: every walkable terrain cell in front of the mouth (y <= -1.5), the way the player arrives
    src = [(i, j, k) for (i, j), lst in nodes.items() if ys[j] <= -1.5 + 1e-6 for k, nd in enumerate(lst) if abs(nd[0]) < 0.05]
    st = min(src, key=lambda n_: abs(xs[n_[0]])) if src else None
    res = dict(stance=dict(half_width=hwS, height=HS, mid=mid), walk_cells=sum(len(v) for v in nodes.values()))
    if st is None:
        res.update(path_exists=False, reason='no start cell outside')
        return res
    prev = {n_: None for n_ in src}
    q = list(src)
    qi = 0
    goal = None
    while qi < len(q):
        cur = q[qi]
        qi += 1
        ci, cj, ck = cur
        cz = nodes[(ci, cj)][ck][0]
        if cj >= goal_y and (P.get('no_ring') or abs(ci - goal_i) <= 2) and (not P.get('air_fn') or abs(cz - FL) < (0.65 if P.get('no_ring') else 0.45)):      # no_ring: any walkable floor at the open end; ring: exact joint centre
            goal = cur
            break
        stp = (-2, -1, 0, 1, 2) if P.get('air_fn') else (-1, 0, 1)      # new types: rubble treads are deeper than one cell, a 0.5 m stride up a riser is walkable
        for di in stp:
            for dj in stp:
                if di == 0 and dj == 0:
                    continue
                nb = (ci + di, cj + dj)
                if nb not in nodes:
                    continue
                for k2, nd in enumerate(nodes[nb]):
                    if abs(nd[0] - cz) <= 0.35 and (nb[0], nb[1], k2) not in prev:
                        prev[(nb[0], nb[1], k2)] = cur
                        q.append((nb[0], nb[1], k2))
    if goal is None:
        far = max(q, key=lambda n_: n_[1])
        res.update(path_exists=False, reason='no route to the ring; furthest reached y = %.2f' % (ys[far[1]]))
        res['debug_rows'] = {'%.2f' % ys[j]: [(round(float(xs[i]), 2), round(nd[0], 2), round(nd[1], 1), round(nd[2], 2)) for i in range(len(xs)) for nd in nodes.get((i, j), [])] for j in range(int(round(3.5 / cell)), int(round(8.0 / cell)), 2)}
        res['debug_column_x0'] = [(round(float(ys[j]), 2), [(round(n_[0], 2), round(n_[1], 1), round(n_[2], 2)) for n_ in nodes.get((int(round(7.0 / cell)), j), [])]) for j in range(int(round(7.0 / cell)), len(ys))]
        return res
    path = []
    cur = goal
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    pts = [(xs[i], ys[j], nodes[(i, j)][k]) for (i, j, k) in path]
    zz = [p[2][0] for p in pts]
    dist = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        dist.append(dist[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    slope = 0.0
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            if dist[j] - dist[i] >= 0.9:
                slope = max(slope, abs(zz[j] - zz[i]) / (dist[j] - dist[i]))
                break
    res.update(path_exists=True, route_length_m=round(dist[-1], 1), max_floor_slope_deg=round(math.degrees(math.atan(slope)), 1),
               min_roof_clearance_m=round(min(p[2][1] for p in pts), 2), roof_clearance_needed_m=HS,
               min_wall_clearance_m=round(min(p[2][2] for p in pts), 2), wall_clearance_needed_m=hwS,
               max_step_m=round(max(abs(a - b) for a, b in zip(zz[:-1], zz[1:])), 2),
               min_floor_normal_z=round(min(p[2][3] for p in pts), 2),
               route_xy=[(round(float(p[0]), 2), round(float(p[1]), 2), round(p[2][0], 2)) for p in pts[::4]])
    return res


# ------------------------------------------------------------------------------------------------ irregularity metrics on LOD0
def mesh_stats(ob, n):
    me = ob.data
    nv = len(me.vertices)
    V = np.empty(nv * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    T = np.array([p.vertices[:] for p in me.polygons])
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(b - a, c - a)
    ar = 0.5 * np.linalg.norm(fn, axis=1)
    nn = fn / np.maximum(2 * ar[:, None], 1e-12)
    ca = math.cos(math.radians(5))
    near = (np.abs(nn) >= ca).any(1)
    wall = np.abs(nn[:, 2]) < 0.7
    st = dict(area_m2=round(float(ar.sum()), 1),
              axis_aligned_normal_share_all=round(float(ar[near].sum() / ar.sum()), 3),
              axis_aligned_normal_share_walls=round(float(ar[near & wall].sum() / max(ar[wall].sum(), 1e-9)), 3))
    # straight runs: sharp edges (dihedral > 35 deg) chained through degree-2 vertices, split where the direction drifts > 7 deg from the run's start
    ek = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    key = ek[:, 0] * nv + ek[:, 1]
    tri_of = np.concatenate([np.arange(len(T))] * 3)
    o = np.argsort(key)
    ks, ts = key[o], tri_of[o]
    same = ks[1:] == ks[:-1]
    t1, t2, kk = ts[:-1][same], ts[1:][same], ks[:-1][same]
    cosd = (nn[t1] * nn[t2]).sum(1)
    sharp = cosd < math.cos(math.radians(35))
    sa, sb = kk[sharp] // nv, kk[sharp] % nv
    # edges buried more than 15 cm under the flat terrain in front of the lip (z < -0.15, y < 0.4) are never visible: the cut of the floor slab, not part of the visible rock
    bur = (V[sa, 2] < -0.15) & (V[sb, 2] < -0.15) & (V[sa, 1] < 0.4) & (V[sb, 1] < 0.4)
    st['sharp_edges_buried_excluded'] = int(bur.sum())
    sa, sb = sa[~bur], sb[~bur]
    adj = {}
    for i_, (p, q) in enumerate(zip(sa, sb)):
        adj.setdefault(int(p), []).append(int(q))
        adj.setdefault(int(q), []).append(int(p))
    seen = set()
    longest = 0.0
    where = np.zeros(3)
    for v0, nb in adj.items():
        if len(nb) != 1:
            continue
        chain = [v0]
        prevv, cur = v0, nb[0]
        while True:
            chain.append(cur)
            nxt = [w for w in adj.get(cur, []) if w != prevv]
            if len(adj.get(cur, [])) != 2 or not nxt:
                break
            prevv, cur = cur, nxt[0]
            if cur in chain[:3]:
                break
        P_ = V[chain]
        i0 = 0
        for i in range(2, len(P_)):
            dvec = P_[i] - P_[i0]
            seg = P_[i] - P_[i - 1]
            ln = np.linalg.norm(dvec)
            if ln < 1e-6:
                continue
            ang = math.degrees(math.acos(np.clip(dvec @ seg / (ln * max(np.linalg.norm(seg), 1e-9)), -1, 1)))
            if ang > 7.0:
                ln_ = float(np.linalg.norm(P_[i - 1] - P_[i0]))
                if ln_ > longest:
                    longest, where = ln_, (P_[i0] + P_[i - 1]) / 2
                i0 = i - 1
        ln_ = float(np.linalg.norm(P_[-1] - P_[i0]))
        if ln_ > longest:
            longest, where = ln_, (P_[i0] + P_[-1]) / 2
    st['sharp_edge_chains_longest_straight_run_m'] = round(longest, 2)
    st['longest_run_middle_xyz'] = [round(float(c), 2) for c in where]
    bnd = int(((np.diff(np.concatenate([[-1], ks])) != 0) & (np.concatenate([ks[1:] != ks[:-1], [True]]))).sum())
    st['open_boundary_edges'] = bnd
    return st


# ------------------------------------------------------------------------------------------------ renders
def renders(name, P, lod0, col, lods, tvs, tfs, tree, L, FL):
    sc = bpy.context.scene
    for o in lods + [col]:
        o.hide_render = True
    # terrain: a front plane and, behind the lip, side strips
    me = bpy.data.meshes.new('terr')
    vs, fs = [], []
    half = 22.0
    yv = [(-16.0, 0.0), (Y0, 0.0), (L + 6, math.tan(math.radians(SLOPE)) * (L + 6 - Y0))]
    for yy, zz in yv:
        vs += [(-half, yy, zz), (-5.0, yy, zz), (5.0, yy, zz), (half, yy, zz)]
    for i in range(2):
        a = 4 * i
        fs += [(a, a + 1, a + 5, a + 4), (a + 2, a + 3, a + 7, a + 6)]
        if i == 0:
            fs += [(a + 1, a + 2, a + 6, a + 5)]
    me.from_pydata(vs, [], fs)
    me.update()
    to = bpy.data.objects.new('terr', me)
    sc.collection.objects.link(to)
    mt = bpy.data.materials.new('terr')
    mt.diffuse_color = (0.30, 0.38, 0.22, 1)
    me.materials.append(mt)
    for m_ in bpy.data.materials:
        m_.use_backface_culling = E('MOUTH_CULL', '1') == '1'
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
    sh.show_backface_culling = E('MOUTH_CULL', '1') == '1'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 800
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.05

    # the neighbouring kit piece is no longer rendered (all 10 mouths are non-ring organic connectors)
    px = None

    def shot(tag, loc, tgt, lens=26, hide_terrain=False, proxy=False):
        if px is not None:
            px.hide_render = not proxy
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens
        to.hide_render = hide_terrain
        sc.render.filepath = os.path.join(OUT, '%s_s%d_%s.png' % (name, SLOPE, tag))
        bpy.ops.render.render(write_still=True)
    shot('outside', (6.5, -11.0, 2.8), (0.0, 0.5, 1.4), 28)
    shot('outside_front', (0.5, -7.5, 1.7), (0.0, 0.0, 1.3), 30)
    eye = {'S': 1.5, 'C': 1.15, 'P': 0.5}[P['cls']]
    shot('inside', (0.0, L - 0.7, FL + eye), (0.0, -3.0, FL + eye - 0.3), 22, hide_terrain=True, proxy=True)
    # first person close-up: 0.4 m from the wall, mid height, about 1.6 m behind the mouth
    yy = 1.6
    zf0 = float(P['zf'](np.array([yy]))[0])
    cxx = float(P['cx'](np.array([yy]))[0])
    o_ = Vector((cxx, yy, zf0 + STANCE[P['cls']][2]))
    best = None
    for d in (Vector((1, 0, 0)), Vector((-1, 0, 0))):
        h = tree.ray_cast(o_, d, 8.0)
        if h[0] is not None and (best is None or h[3] < best[3]):
            best = (h[0], d, h[1], h[3])
    if best is not None:
        loc = best[0] - best[1] * 0.4
        shot('closeup_wall', loc, best[0], 24, hide_terrain=True)
    if P.get('air_fn') and P.get('_route'):         # looking at the joint from inside, 3 m and 1.5 m away, along the walked route: no ring, arch or lip may read there
        rt = P['_route']
        tgt = (0.0, L + 0.5, FL + CLASSES[P['cls']]['mp'])
        for dist_, tag in ((3.0, 'sock3'), (1.5, 'sock15')):
            pt = min(rt, key=lambda r_: abs(r_[1] - (L - dist_)))
            shot(tag, (pt[0], pt[1], pt[2] + eye), tgt, 20, hide_terrain=True, proxy=True)
    hf = tree.ray_cast(Vector((cxx, yy + 1.0, zf0 + 2.0)), Vector((0, 0, -1)), 6.0)
    if hf[0] is not None:
        loc = hf[0] + Vector((0, -0.2, 0.45))
        shot('closeup_floor', loc, hf[0] + Vector((0, 0.6, 0)), 24, hide_terrain=True)
    log('renders done', name)


# ------------------------------------------------------------------------------------------------ link mode (2026-12-20)
# One family: a mouth piece is also the cave-to-cave connector. MOUTH_MODE=link builds a TWO-ENDED piece from one mouth design (only 07 Porch so far): the design's
# own opening at BOTH ends, each end a rock blister that bulges LINK_BULGE m past the socket plane into the room, joined by the design's passage (bent LINK_BEND_DEG).
# Piece frame: socket A plane at y = 0, floor point (0, 0, 0), the room is at y < 0, the piece runs along +y ('into' A = +y). Socket B is at PB (floor z = LINK_DZ),
# 'into' B = (-sin b, -cos b, 0). Place like cave_outlet_verify.place_mouth: R = Rz(atan2(out.y, out.x) - pi/2) with out = the room's outward outlet direction (= 'into'),
# matrix = Translation(room floor point - R @ socket.pos) @ R.   env: LINK_BULGE (2.5), LINK_HALF (5.5, plane to joint), LINK_BEND_DEG (15), LINK_DZ (0, floor z of B vs A),
# LINK_TRIS (100000 LOD0), LINK_GUARD (1.25 rock thickness round the air), MOUTH_BOX_W (12; the clip box is MOUTH_BOX_W wide, as long as the piece incl. bulges).
LINK_BULGE = float(E('LINK_BULGE', '8.6'))       # tip of the biggest lobe, measured from the socket plane (the room wall is about 1.5 m in front of the plane)
LINK_HALF = float(E('LINK_HALF', '4.4'))
LINK_BEND = float(E('LINK_BEND_DEG', '15'))
LINK_DZ = float(E('LINK_DZ', '0'))
LINK_TRIS = int(E('LINK_TRIS', '150000'))
LINK_GUARD = float(E('LINK_GUARD', '1.25'))
LINK_BACK = 3.8          # depth of the room's outlet tunnel (shell JSON 'back')
LP_Y0, LP_KB = 5.0, float(E('LINK_FLARE', '0.9'))  # porch coordinate at the socket plane, and how fast the porch opens up towards the room
LINK_BLISTER = float(E('LINK_BLISTER', '0.55'))      # size of the generic rock lumps in front of the outlet (1 = the first version); the opening's own rock shell shapes the lip

# ---- GENERIC LINK MODE (task L, 2026-12-20): every preset 1..10 builds as a link, `cave_mouth.py -- <out> <n> [slope]` with MOUTH_MODE=link, n = the preset number.
# How it works: end A of the link is the mouth's own air function (preset(n)['air_fn']) evaluated in 'mouth coordinates': the room side (s < 0) walks OUT of the mouth
# opening (yp falls from y0, x flare LINK_CFG kb m of porch per metre), the piece side (s >= 0) walks IN to the mouth's inner end y = L, where the two halves meet.
# So every piece keeps its own distinct opening lip at both ends, bulging into the room as a lobe cluster over a solid fill of the shell's funnel bay.
# HOW TO ADD / TUNE A PIECE: add or edit one entry in LINK_CFG below (key = preset number):
#   y0   mouth coordinate (m, 0 = the mouth's outer opening, L = its inner end) that sits ON the socket plane. Pick the place where the section is about the outlet size (roughly L - 2.8).
#   kb   how fast the opening widens towards the room (m of mouth coordinate per m of piece): 0.9 = quick flare like the Porch, 0.5 = long gentle funnel.
#   xsh  optional list of (y, x) keys: lateral centre of the passage at mouth coordinate y (default: measured from the air shape at floor + 0.8 m, smoothed).
#   seed offset for the lobe layout (added to LINK_SEED), lobes (min, max) lobes per end, blister scale (LINK_BLISTER multiplier), half = LINK_HALF override (plane to joint).
#   note: free text. The air function itself (opening silhouette) lives in the preset's air_* function; the link reuses it unchanged, with module global _LINK_BUILD = True so
#   a design can switch off parts that make no sense in a link (09 Skylight: no sky shaft at the link ends).
# Contract (JSON, FBX empties socket_A / socket_B, frame, placement) is the same for every piece: see build_link() and cave_link_test.py.
LINK_CFG = {
    1: dict(bmirror=1, tris=140000, y0=4.8, kb=0.8, seed=11, lseed=5045, lobes=(3, 6), blister=1.0, note='Fissure: tall crack, two leaning fault planes; the lobe cluster grows round a vertical slit (lseed = extra lobe-rng offset, optional key; 5045 = the layout that roofs the crack so the S route passes)'),
    2: dict(bmirror=1, y0=4.8, kb=0.9, seed=23, lobes=(3, 6), blister=1.0, note='Teardrop: round base + leaning crack + chockstone'),
    3: dict(bmirror=0, y0=5.0, kb=0.8, seed=31, lobes=(3, 6), blister=1.0, note='TwinLobe: two chambers; the room end shows both lobes'),
    4: dict(bmirror=1, y0=5.2, kb=0.8, seed=47, lobes=(3, 6), blister=1.0, note='Terraces: stepped floor'),
    5: dict(bmirror=0, y0=5.2, kb=0.8, seed=53, lobes=(3, 6), blister=1.0, note='Blister: low crawl under a hump'),
    6: dict(bmirror=1, y0=5.0, kb=0.9, seed=61, lobes=(3, 6), blister=1.0, note='Keyhole: circle tube over a floor slot'),
    7: dict(bmirror=0, y0=5.0, kb=0.9, seed=0, lobes=(3, 6), blister=1.0, xsh=[(1.0, 0.3), (3.0, 0.5), (5.0, 0.8), (5.8, 1.0), (6.6, 0.5), (7.8, 0.15), (12.0, 0.15)], note='Porch: reference entry (hand-set centre line xsh; every other entry uses the measured centre line)'),
    8: dict(bmirror=1, y0=4.6, kb=0.9, seed=83, lobes=(3, 6), blister=1.0, note='DipLens: tilted bedding lens'),
    9: dict(bmirror=0, y0=5.0, kb=0.6, seed=97, lobes=(3, 6), blister=1.0, tris=140000, note='Skylight: collapse window = ragged high arch over a debris rise; no sky shaft at the link ends (_LINK_BUILD); tris=140000 keeps TT_Earth < 65k'),
    10: dict(bmirror=1, y0=5.4, kb=0.8, seed=101, lobes=(3, 6), blister=1.0, note='UnderCutCrawl: low wide slot'),
}
_LINK_BUILD = False      # set by build_link(); the air functions read it to drop mouth-only parts (see 09 Skylight)
_LK = {}                 # the link being built: n, P, cfg, y0, kb, xsh table, zref


def _outlet_poly(hw=1.95, H_=3.60, npts=28, seed=101):
    """the room shell's oversized outlet profile (W2_engine.mk_outlet(1.95, 3.60)): (x, z above the outlet floor)"""
    pts = []
    rng = np.random.default_rng(seed)
    ph1, ph2 = float(rng.uniform(0, math.tau)), float(rng.uniform(0, math.tau))
    for k in range(npts):
        t = math.tau * k / npts
        sa, ca = math.sin(t - math.pi / 2), math.cos(t - math.pi / 2)
        if sa < 0:
            x = hw * 0.92 * ca * (1.0 - 0.12 * sa * sa)
            z = 0.28 * H_ * (1.0 + sa) - 0.08 * (1.0 + sa) * abs(ca)
        else:
            x = hw * ca * (1.0 - 0.24 * sa ** 1.6)
            z = 0.28 * H_ + 0.72 * H_ * (sa ** 0.92)
        wob = 1.0 + 0.045 * math.sin(3 * t + ph1) + 0.03 * math.cos(5 * t + ph2)
        pts.append((float(x * wob), float(max(0.0, z * (0.98 + 0.025 * math.sin(2 * t + ph2))))))
    return pts


LINK_OUTLET = _outlet_poly()


def _poly_sdf(px, pz, poly):
    """signed distance to a closed polygon in the (x, z) plane, positive inside"""
    Pp = np.array(poly, float)
    n = len(Pp)
    d = np.full(px.shape, 1e9)
    inside = np.zeros(px.shape, bool)
    for i in range(n):
        a, b = Pp[i], Pp[(i + 1) % n]
        e = b - a
        t = np.clip(((px - a[0]) * e[0] + (pz - a[1]) * e[1]) / (e @ e), 0, 1)
        d = np.minimum(d, np.hypot(px - (a[0] + t * e[0]), pz - (a[1] + t * e[1])))
        cr = ((a[1] > pz) != (b[1] > pz)) & (px < (b[0] - a[0]) * (pz - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
        inside ^= cr
    return np.where(inside, d, -d)


def _porch_link_air(Xp, Yp, Zp, vn):
    """air_7p on arbitrary (broadcastable) arrays in porch coordinates; returns (air, height above the porch floor)"""
    zf, cxt, cp, hwl, Hl, hwu, Hu = (np.asarray(F7p[k](Yp), np.float32) for k in ('zf', 'cx', 'cp', 'hwl', 'Hl', 'hwu', 'Hu'))
    dxp = Xp - cp
    floor_z = zf + 0.28 * np.clip(np.abs(dxp) / np.maximum(hwl, 1.0), 0, 1.1) ** 1.8 + 0.08 * vn(Xp / 1.4, Yp / 1.4, np.float32(7.7))
    dz = Zp - floor_z
    low = (1.0 - np.sqrt((dxp / np.maximum(hwl, 0.05)) ** 2 + (dz / np.maximum(Hl, 0.05)) ** 2)) * np.minimum(np.maximum(hwl, 0.05), Hl)
    up = (1.0 - np.sqrt(((dxp - 0.4) / np.maximum(hwu, 0.05)) ** 2 + (dz / np.maximum(Hu, 0.05)) ** 2)) * np.minimum(np.maximum(hwu, 0.05), Hu)
    dxt = Xp - cxt
    zc = 0.20 * 2.4
    vv = (dz - zc) / np.where(dz > zc, 0.80 * 2.4, 0.55 * 2.4)
    tun = (1.0 - np.sqrt((dxt / 1.3) ** 2 + vv ** 2)) * 1.3
    return smin(smax(smax(low, up, 0.3), tun, 0.3), dz, 0.25).astype(np.float32), dz


def _y_full(c, fn):
    """replacement for _y while a link is built: the mouth coordinate is a full (broadcast) array here, not a grid axis"""
    return np.asarray(fn(c['Y']), np.float32)


def _link_air_generic(Xp, Yp, Zp, vn):
    """the preset's own air function on arbitrary broadcastable mouth coordinates; returns (air, height above the preset's floor line)"""
    global _y
    P = _LK['P']
    _old = _y
    _y = _y_full
    try:
        g = P['air_fn'](dict(X=Xp, Y=Yp, Z=Zp, xs=None, ys=None, zs=None, vn=vn, H=H, SLOPE=SLOPE))
    finally:
        _y = _old
    dz = Zp - np.asarray(P['zf'](Yp), np.float32)
    return np.asarray(g, np.float32), dz


def _link_center_table(P, y0):
    """lateral centre of the walkable passage along the mouth coordinate: the middle of the widest air interval at floor + 0.8 m, smoothed over about 1 m"""
    ys_ = np.arange(-4.0, P['L'] + 2.01, 0.25)
    xs_ = np.arange(-7.0, 7.0 + 1e-6, 0.1)
    zf_ = np.asarray(P['zf'](ys_), np.float32)
    vn = VN(P['seed'])
    g, _dz = _link_air_generic(xs_[:, None, None].astype(np.float32), ys_[None, :, None].astype(np.float32), (zf_[None, :, None] + 0.8).astype(np.float32), vn)
    g = g[:, :, 0]
    cen = np.zeros(len(ys_))
    for j in range(len(ys_)):
        m = g[:, j] > 0
        best, cur0, bw = (None, None, 0)
        for i in range(len(xs_) + 1):
            on = i < len(xs_) and m[i]
            if on and cur0 is None:
                cur0 = i
            if (not on) and cur0 is not None:
                if i - cur0 > bw:
                    bw, best = i - cur0, (cur0, i - 1)
                cur0 = None
        cen[j] = 0.5 * (xs_[best[0]] + xs_[best[1]]) if best else float(P['cx'](np.array([ys_[j]]))[0])
    k_ = np.ones(5) / 5.0
    sm = np.convolve(np.pad(cen, 2, mode='edge'), k_, mode='valid')
    return lambda y: np.interp(np.asarray(y, float), ys_, sm)


def _setup_link(n, P):
    cfg = LINK_CFG[n]
    y0 = float(cfg['y0'])
    _LK.clear()
    _LK.update(n=n, P=P, cfg=cfg, y0=y0, kb=float(cfg.get('kb', 0.9)), L=float(P['L']), half=float(cfg.get('half', LINK_HALF)),
               zref=float(np.asarray(P['zf'](np.array([y0])))[0]))
    if cfg.get('xsh'):
        pts = cfg['xsh']
        _LK['xsh'] = lambda y: kf(y, pts)
    else:
        _LK['xsh'] = _link_center_table(P, y0)
    _LOBE_CACHE.clear()


LINK_JOINT_BLEND = float(E('LINK_JOINT_BLEND', '1.6'))     # half width (m) of the zone round the joint where the two halves' air fields are blended (morph) instead of united (smax); 0 = the old union, which left a groove / bump band
LINK_B_MIRROR = E('LINK_B_MIRROR', '0') == '1'             # default for LINK_CFG key 'bmirror': 1 = the passage section of end B is the MIRROR image of end A's (identical section on both sides of the joint, no lateral jump / step in an asymmetric passage); 0 = end B is end A turned by 180 degrees (old)
LINK_CLAMP_SOFT = E('LINK_CLAMP_SOFT', '1') == '1'             # 1 = the outlet / bay clamps fade in and out over ~2 m (no step in floor / ceiling); 0 = the old hard windows
LINK_FADE_IN = float(E('LINK_FADE_IN', '1.8'))              # length (m, in front of the socket plane) over which the outlet clamp fades in (LINK_CLAMP_SOFT)
LINK_BAY_FADE0 = float(E('LINK_BAY_FADE0', '-1.8'))        # the bay-section clamp fades out between these two Sh values (LINK_CLAMP_SOFT)
LINK_BAY_FADE1 = float(E('LINK_BAY_FADE1', '0.6'))
LINK_CLAMP_OUTLET = E('LINK_CLAMP_OUTLET', '1') == '1'     # debug / experiments: 0 = the air is not clamped to the room's outlet profile at the socket plane
LINK_CLAMP_BAY = E('LINK_CLAMP_BAY', '1') == '1'           # debug / experiments: 0 = the air is not clamped to the bay section between rim and bay cap
LINK_FUNNEL =E('LINK_FUNNEL', '1') == '1'          # solid rock fill of the room shell's funnel bay (W2_engine SHELL_BAY) at each end
BAY_R_ = float(E('SHELL_BAY_R', '3.8'))
BAY_RV_ = float(E('SHELL_BAY_RV', '2.7'))
BAY_D_ = float(E('SHELL_BAY_D', '2.4'))
Y_RIM_ = -(BAY_D_ + 0.55)                            # room rim in the piece-end frame (the socket plane sits 0.55 m behind the bay cap)


def _bay_funnel(Xh, Sh, Zh, vn, margin=float(E('LINK_FUNNEL_MARGIN', '1.28'))):
    """solid fill of the shell's funnel bay (same law as W2_engine.bay_sd, a little bigger so it overlaps the bay wall everywhere): positive inside.
    Same as cave_outlet_plug.bay_funnel with Y -> Sh."""
    t = Sh - Y_RIM_
    q = np.clip((BAY_D_ - t) / (BAY_D_ + 1.0), 0.0, 1.0)
    s_ = np.power(q * q * (3.0 - 2.0 * q), 1.35)
    a0, b0 = 2.10, 2.0
    a = (a0 + (BAY_R_ - a0) * s_) * margin + 0.45     # wide margin: the rock noise added later (up to +-0.9 m far from the air) must not eat the fill's edge
    b = (b0 + (BAY_RV_ - b0) * s_) * margin + 0.45
    zc = b0 - 0.1 + 0.55 * s_
    r = np.sqrt((Xh / a) ** 2 + ((Zh - zc) / b) ** 2)
    F = (margin - r) * np.minimum(a, b) * 0.85
    F = np.minimum(F, (BAY_D_ + 0.85) - t)
    F = np.minimum(F, t + float(E('LINK_FUNNEL_FRONT', '1.0')) + 0.7 * fbm(vn, Xh / 1.3 + 1.0, Sh / 1.3, Zh / 1.3 + 3.0, 2))    # the fill starts in front of the rim (ragged) so no gap shows at floor level
    # LINK_FILL_NOISE: lump + crease noise on the fill so the big rock beside the opening is not a smooth, shiny surface (the old 0.12 amplitude left it smooth)
    amp = float(E('LINK_FILL_NOISE', '0.38'))
    lump = fbm(vn, Xh / 1.1 + 2.0, Sh / 1.1, Zh / 1.1 + 5.0, 2)
    crease = 1.0 - 2.0 * np.abs(fbm(vn, Xh / 0.7 + 4.0, Sh / 0.7 + 1.0, Zh / 0.7 + 9.0, 2))
    return (F + amp * (0.65 * lump + 0.35 * crease)).astype(np.float32)


def _bay_inner(Xh, Sh, Zh, rr=float(E('LINK_BAY_INNER', '0.90'))):
    """positive inside rr x the shell's bay section (same law as bay_sd without the ragged term): the air of the piece must stay inside it between the room rim and the
    bay cap, so the porch wings never open onto the bay wall (that wall would show through the opening)"""
    t = Sh - Y_RIM_
    q = np.clip((BAY_D_ - t) / (BAY_D_ + 1.0), 0.0, 1.0)
    s_ = np.power(q * q * (3.0 - 2.0 * q), 1.35)
    a = 2.10 + (BAY_R_ - 2.10) * s_
    b = 2.0 + (BAY_RV_ - 2.0) * s_
    zc = 1.9 + 0.55 * s_
    r = np.sqrt((Xh / a) ** 2 + ((Zh - zc) / b) ** 2)
    rr_eff = rr + (float(E('LINK_BAY_LOW', '0.97')) - rr) * (1.0 - sstep(0.25, 0.95, Zh))        # the bay is cut down to the room floor: low down the air may come closer to the bay wall so the floor stays walkable
    return ((rr_eff - r) * np.minimum(a, b) * 0.85).astype(np.float32)


def _outlet_sdf(Xh, Sh, Zh):
    """signed distance (+ inside) to the room's outlet profile, evaluated only in the band -1.3 < s < LINK_BACK + 0.6 (9.0 elsewhere)"""
    Xb, Sb, Zb = np.broadcast_arrays(Xh, Sh, Zh)
    m = (Sb > (-2.6 if LINK_CLAMP_SOFT else -1.3)) & (Sb < LINK_BACK + (1.6 if LINK_CLAMP_SOFT else 0.6))
    sd = np.full(Xb.shape, 9.0, np.float32)
    sd[m] = _poly_sdf(Xb[m].astype(float), Zb[m].astype(float), LINK_OUTLET)
    return sd


_LOBE_CACHE = {}


def _lobes(k):
    """3..6 overlapping rounded lobes round the opening, seeded per end and per LINK_SEED so pieces do not look alike. Each: (cx, cz, rx, rz, tip depth t, ry, cs).
    Broad bases (the lobe reaches 0.3 t past the socket plane into the wall rock), tips between 0.45 and 1.0 of LINK_BULGE."""
    if k in _LOBE_CACHE:
        return _LOBE_CACHE[k]
    cfg_ = _LK.get('cfg', {})
    rng = np.random.default_rng(int(E('LINK_SEED', '0')) * 1009 + 31 * k + 7 + 977 * int(cfg_.get('seed', 0)) + int(cfg_.get('lseed', 0)))
    Bm = LINK_BULGE
    lo_, hi_ = cfg_.get('lobes', (3, 6))
    n = int(rng.integers(int(lo_), int(hi_) + 1))
    out = []

    def mk(cx, cz, rx, rz, t):
        ls = float(E('LINK_LOBE_S', '1.0'))      # < 1: lobes closer round the opening and smaller, so they cover less of it
        cx, cz, rx, rz = cx * ls, 1.7 + (cz - 1.7) * ls, rx * ls, rz * ls
        cx = float(np.clip(cx, -(4.7 - rx), 4.7 - rx))
        cz = float(np.clip(cz, 0.8 * rz, 5.0 - rz))
        out.append((cx, cz, float(rx), float(rz), float(t), 0.65 * float(t), -0.35 * float(t)))
    mk(rng.uniform(-0.9, 0.9), rng.uniform(1.4, 2.2), rng.uniform(2.0, 2.6), rng.uniform(1.6, 2.1), Bm)
    base = float(rng.uniform(0, math.tau))
    for i in range(1, n):
        a_ = base + math.tau * (i - 1) / max(n - 1, 1) + float(rng.uniform(-0.35, 0.35))
        rr = float(rng.uniform(0.85, 1.15))
        mk(3.0 * rr * math.cos(a_), 1.7 + 1.9 * rr * math.sin(a_), rng.uniform(1.4, 2.3), rng.uniform(1.1, 1.9), Bm * rng.uniform(0.45, 0.85))
    _LOBE_CACHE[k] = out
    return out


def _lobe_depth(Xh, Zh, k):
    """how far (m, from the plane) the rock reaches into the room at lateral position (x, z): the cluster's footprint, 0 outside it"""
    D = None
    for (cx, cz, rx, rz, t, ry, cs) in _lobes(k):
        m = np.sqrt(np.clip(1.0 - ((Xh - cx) / rx) ** 2 - ((Zh - cz) / rz) ** 2, 0.0, 1.0))
        d = t * m
        D = d if D is None else np.maximum(D, d)
    return D


def _blister(Xh, Sh, Zh, vn, k):
    """the lobe cluster: overlapping swollen ellipsoids that grow out of the wall (smooth max with a short radius leaves creases between lobes)"""
    F = None
    for (cx, cz, rx, rz, t, ry, cs) in _lobes(k):
        q = np.sqrt(((Xh - cx) / rx) ** 2 + ((Sh - cs) / ry) ** 2 + ((Zh - cz) / rz) ** 2)
        f = (1.0 - q) * 1.6
        F = f if F is None else smax(F, f, float(E('LINK_CREASE', '0.2')))
    return F + 0.28 * fbm(vn, Xh / 1.5 + 5.0 * k, Sh / 1.5, Zh / 1.5, 3)


def _link_half(Xh, Sh, Zh, sg, vn, k, mir=False):
    """one end of the link in its own frame: Xh lateral, Sh along the passage (0 = socket plane, + into the piece, - towards the room), Zh above the socket floor point.
    Returns (air, rock) fields (air > 0 inside the air, rock > 0 inside the rock: guard shell round the air + the blister that covers the outlet rim)."""
    Bm, Hf = LINK_BULGE, _LK['half']
    y0_, kb_, Lm_ = _LK['y0'], _LK['kb'], _LK['L']
    t = np.clip(Sh / Hf, 0, 1)
    yp = np.where(Sh < 0, y0_ + kb_ * Sh, y0_ + (Lm_ - y0_) * (1 - (1 - t) ** 1.6)).astype(np.float32)        # mouth coordinate: wide opening towards the room, narrow tunnel to the joint
    xsh = _LK['xsh'](yp).astype(np.float32)                                                                    # centre the section on the axis
    kxs = (0.93 + 0.07 * (1 - sstep(-1.5, -0.3, Sh))).astype(np.float32)                                          # a touch narrower inside the outlet tunnel
    xp = (-Xh if mir else Xh) / kxs + xsh                                                                      # mir: the preset's section is mirrored (only the section; the outlet clamp, the bay and the lobes stay in the end's own frame)
    dzt = sg * 0.5 * LINK_DZ * sstep(0.0, Hf, Sh)
    Zp = Zh + _LK['zref'] - dzt
    air, dzv = _link_air_generic(xp, yp, Zp, vn)
    quiet = sstep(0.05, 0.9, dzv)
    na_s = 0.07 * (1.0 + 0.8 * (1.0 - sstep(-Bm, 3.0, Sh)))
    nz = fbm(vn, Xh / 0.9 + 11.0 * k, Sh / 0.9, Zh / 0.9) + 0.4 * vn(Xh / 0.28, Sh / 0.28, Zh / 0.28)
    air = air + na_s * nz * quiet + 0.04 * nz * (1 - quiet)
    sd = _outlet_sdf(Xh, Sh, Zh)
    w_sl = sstep(-1.0, -0.2, Sh) * (1.0 - sstep(LINK_BACK, LINK_BACK + 0.4, Sh))
    if LINK_CLAMP_OUTLET:
        if LINK_CLAMP_SOFT:
            # the clamp is faded in and out over ~2 m (the old window switched it on within ~0.1 m and left a step in the floor / ceiling at the socket plane): the air is a mix
            # (1 - c) free + c clamped, so the wall moves smoothly. c = 1 from the plane to the end of the room's outlet tunnel
            c_o = sstep(-LINK_FADE_IN, 0.0, Sh) * (1.0 - sstep(LINK_BACK, LINK_BACK + 1.6, Sh))        # fully clamped from the plane to the end of the room's tunnel (LINK_BACK), faded out after it
            air = air + c_o * (smin(air, sd - 0.04, 0.2) - air)
        else:
            air = smin(air, sd - 0.04 + 6.0 * (1.0 - w_sl), 0.2)               # inside the room's outlet tunnel the air never leaves the outlet profile
    if LINK_FUNNEL and LINK_CLAMP_BAY:
        if LINK_CLAMP_SOFT:
            c_b = sstep(Y_RIM_ - 0.2, Y_RIM_ + 0.5, Sh) * (1.0 - sstep(LINK_BAY_FADE0, LINK_BAY_FADE1, Sh))      # overlaps the outlet clamp's fade-in, so something always holds the section
            air = air + c_b * (smin(air, _bay_inner(Xh, Sh, Zh), 0.25) - air)
        else:
            w_f = sstep(Y_RIM_ - 0.2, Y_RIM_ + 0.5, Sh) * (1.0 - sstep(-0.9, -0.3, Sh))       # between the room rim and the bay cap the air stays inside the bay section
            air = smin(air, _bay_inner(Xh, Sh, Zh) + 6.0 * (1.0 - w_f), 0.25)
    cut = sstep(Hf + 0.3, Hf + 0.9, Sh)                                       # each end only builds its own half (+ 0.9 m overlap at the joint)
    cut_air = sstep(Hf + 0.3 + LINK_JOINT_BLEND, Hf + 0.9 + LINK_JOINT_BLEND, Sh)   # the air is cut later: both halves exist over the whole blend zone (LINK_JOINT_BLEND)
    air = (air - 4.0 * cut_air).astype(np.float32)
    sfront = -np.maximum(_lobe_depth(Xh, np.maximum(Zh, 1.2), k), 0.9) + 0.3 * fbm(vn, Xh / 1.8 + 3.0, np.float32(1.2), Zh / 1.8, 2)
    u = Sh - sfront
    thick = LINK_GUARD * (0.8 + 0.2 * sstep(0.0, 1.6, u))                    # the lip towards the room thins a little (thinner than ~0.5 m would be removed as film)
    Tn = 0.5 + 0.5 * np.clip(fbm(vn, Xh / 2.6 + 9 + 5.0 * k, Sh / 2.6, Zh / 2.6, 3), -1, 1)
    F_env = thick * (0.8 + 0.7 * np.clip(Tn, 0, 1)) + air - 3.0 * (1.0 - sstep(-0.3, 0.5, u))
    # the blister (lumps in front of the outlet) and a collar of rock round the outlet outline that always covers the rim
    F_bl = _blister(Xh, Sh, Zh, vn, k)
    F_col = smin(1.15 + sd, smin(Sh + 1.0, 1.3 - Sh, 0.3), 0.3) + 0.25 * fbm(vn, Xh / 1.2 + 2.0 * k, Sh / 1.2, Zh / 1.2, 2)
    F = smax(smax(F_env, F_bl, 0.5), F_col, 0.4)
    if LINK_FUNNEL:
        F = smax(F, _bay_funnel(Xh, Sh, Zh, vn), 0.4)
    F = F - 4.0 * cut
    return air, F.astype(np.float32)


def _link_proxy(sdf_h=0.1):
    """a stand-in room wall (not the real shell): wall block y 0..LINK_BACK with the outlet hole, and the room floor at z <= 0 for y < 0. Only for the review renders."""
    xs = np.arange(-7.0, 7.0 + 1e-6, sdf_h, dtype=np.float32)
    ys = np.arange(-7.0, LINK_BACK + 0.8, sdf_h, dtype=np.float32)
    zs = np.arange(-1.4, 7.4, sdf_h, dtype=np.float32)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    sdf = _poly_sdf(np.broadcast_to(X, (len(xs), 1, len(zs))).copy(), np.broadcast_to(Z, (len(xs), 1, len(zs))).copy(), LINK_OUTLET).astype(np.float32)
    hole = -sdf                                                       # > 0 in the rock around the hole
    Fw = np.minimum(np.minimum(7.0 - np.abs(X), 7.2 - Z), np.minimum(Y, LINK_BACK - Y))
    Fw = np.minimum(Fw, hole)
    Ff = np.minimum(np.minimum(-Z, 7.0 - np.abs(X)), Y + 7.0)
    F = np.maximum(Fw, Ff).astype(np.float32)
    F[0], F[-1], F[:, 0], F[:, -1], F[:, :, 0], F[:, :, -1] = -1, -1, -1, -1, -1, -1
    V, T = surface_nets(F, sdf_h, np.array([xs[0], ys[0], zs[0]], float))
    return V, T


def build_link(n=7):
    global _LINK_BUILD
    assert n in LINK_CFG, 'no LINK_CFG entry for preset %s' % n
    P = preset(n)
    _LINK_BUILD = True
    _setup_link(n, P)
    name = 'TT_Cave_Link_%02d_%s' % (n, P['name'])
    Bm, Hf, DZ = LINK_BULGE, _LK['half'], LINK_DZ
    beta = math.radians(LINK_BEND)
    th = math.pi - beta
    PBx, PBy = Hf * math.sin(beta), Hf + Hf * math.cos(beta)
    log('=== %s bulge %.1f half %.1f bend %.0f dz %.2f voxel %.2f' % (name, Bm, Hf, LINK_BEND, DZ, H))
    xm = PBx / 2
    y_lo_, y_hi_ = -Bm - 0.45 - float(E('LINK_END_PAD', '0')), PBy + Bm + 1.5          # clip box length (the end B wings are slanted by the bend, so it is longer than the first version's +0.3)
    xs = np.arange(xm - 7.4, xm + 7.4 + H / 2, H, dtype=np.float32)
    ys = np.arange(-Bm - 1.3, PBy + Bm + 1.3 + H / 2, H, dtype=np.float32)
    zs = np.arange(min(0.0, DZ) - 2.8, max(0.0, DZ) + float(E('LINK_ZTOP', '7.0')) + H / 2, H, dtype=np.float32)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    log('grid', len(xs), len(ys), len(zs), '= %.1f M' % (len(xs) * len(ys) * len(zs) / 1e6))
    vn = VN(P['seed'])
    airA, FA = _link_half(X, Y, Z, +1.0, vn, 0)
    log('end A done')
    c_, s_ = math.cos(th), math.sin(th)
    dxB, dyB = X - PBx, Y - PBy
    XB = (c_ * dxB + s_ * dyB).astype(np.float32)
    SB = (-s_ * dxB + c_ * dyB).astype(np.float32)
    airB, FB = _link_half(XB, SB, Z - DZ, -1.0, vn, 1, mir=bool(_LK['cfg'].get('bmirror', LINK_B_MIRROR)))
    log('end B done')
    if LINK_JOINT_BLEND > 0:
        wB = sstep(Hf - LINK_JOINT_BLEND, Hf + LINK_JOINT_BLEND, Y).astype(np.float32)     # 0 = half A, 1 = half B, along A's axis; the two sections morph over 2 x LINK_JOINT_BLEND m
        air = ((1.0 - wB) * airA + wB * airB).astype(np.float32)
        del wB
    else:
        air = smax(airA, airB, 0.3).astype(np.float32)
    F_sol = smax(FA, FB, 0.5)
    del airA, airB, FA, FB, XB, SB
    # organic outer shell: a rounded roof, a rounded keel and a ragged box wall instead of the flat cuts of the grid / the clip box
    Xg, Yg = xs[:, None], ys[None, :]

    def _seg(px, py, ax, ay, bx, by):
        abx, aby = bx - ax, by - ay
        t_ = np.clip(((px - ax) * abx + (py - ay) * aby) / (abx * abx + aby * aby), 0, 1)
        return np.hypot(px - (ax + t_ * abx), py - (ay + t_ * aby))
    d2 = np.minimum(np.minimum(_seg(Xg, Yg, 0.0, -Bm - 1.0, 0.0, Hf), _seg(Xg, Yg, 0.0, Hf, PBx, PBy)),
                    _seg(Xg, Yg, PBx, PBy, PBx + (Bm + 1.0) * math.sin(beta), PBy + (Bm + 1.0) * math.cos(beta))).astype(np.float32)
    n2 = fbm(vn, Xg / 2.4 + 13.0, Yg / 2.4 + 3.0, np.float32(4.4), 3).astype(np.float32)
    n2b = fbm(vn, Xg / 2.0 + 1.0, Yg / 2.0 + 21.0, np.float32(9.1), 2).astype(np.float32)
    zfl2 = (DZ * np.clip(Yg / max(PBy, 1e-3), 0.0, 1.0) + 0 * Xg).astype(np.float32)
    cap = zfl2 + float(E('LINK_ROOF', '6.3' if LINK_FUNNEL else '5.4')) + 0.5 * n2 - 0.055 * d2 ** 2
    keel = zfl2 - float(E('LINK_KEEL', '1.7')) + 0.05 * d2 ** 2 - 0.3 * n2b
    F_sol = smin(smin(F_sol, cap[:, :, None] - Z, 0.6), Z - keel[:, :, None], 0.6)
    if BOX_W > 0:
        F_bx = (BOX_W / 2 - 1.2 + 0.6 * n2b - np.abs(Xg - xm)).astype(np.float32)          # the ragged box wall stays inside the clip box (it used to reach 0.1 m past it and left open edges)
        F_by = np.broadcast_to((y_hi_ - 1.0 + 0.5 * n2 - Yg).astype(np.float32), F_bx.shape)
        F_sol = smin(smin(F_sol, F_bx[:, :, None], 0.7), F_by[:, :, None], 0.7)
    del cap, keel, F_bx, F_by, d2, n2, n2b, zfl2
    d_out = np.clip(-air, 0, None)
    ramp = sstep(0.4, 1.7, d_out)
    big = fbm(vn, X / 2.2 + 3, Y / 2.2 + 5, Z / 2.2, 3) + 0.5 * fbm(vn, X / 0.8, Y / 0.8, Z / 0.8, 2)
    ridged = 1.0 - 2.0 * np.abs(fbm(vn, X / 1.5 + 7, Y / 1.5 + 2, Z / 1.5 + 4, 3))
    F_sol = F_sol + 0.5 * ramp * big + 0.38 * ramp * ridged
    if BOX_W > 0:
        # final hard cap 0.15 m inside the clip box (smooth, so no sharp flat edge): the clip below then never cuts a surface and leaves no open edges
        F_sol = smin(F_sol, (BOX_W / 2 - 0.15 - np.abs(X - xm)).astype(np.float32), 0.3)
        F_sol = smin(F_sol, (y_hi_ - 0.15 - Y).astype(np.float32), 0.3)
    F = smin(F_sol, -air, 0.22).astype(np.float32)
    del F_sol, big, ridged, ramp, d_out
    F[:, :, -1] = -1.0
    F[:, :, 0] = -1.0
    F[0, :, :] = -1.0
    F[:, 0, :] = -1.0
    F[-1, :, :] = -1.0
    F[:, -1, :] = -1.0

    def boxblur(a, k):
        out = a
        for ax in range(3):
            pad = [(0, 0)] * 3
            pad[ax] = (k // 2 + 1, k // 2)
            c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax, dtype=np.float32)
            n_ = out.shape[ax]
            lo = [slice(None)] * 3
            hi = [slice(None)] * 3
            lo[ax] = slice(0, n_)
            hi[ax] = slice(k, k + n_)
            out = (c[tuple(hi)] - c[tuple(lo)]) / k
        return out
    Fb = boxblur(boxblur(F, 5), 5)
    thick = boxblur((Fb > 0.02).astype(np.float32), 9) > float(E('LINK_FILM', '0.25'))      # thin films / ribbons of rock (< ~0.4 m) are dropped
    F = np.where(thick, F, np.minimum(F, -0.05)).astype(np.float32)
    del Fb, thick
    log('rock field done')
    V, T = surface_nets(F, H, np.array([xs[0], ys[0], zs[0]], float))
    log('surface nets: %d verts %d tris' % (len(V), len(T)))

    def grid_air(p):
        i = np.clip(np.rint((p[:, 0] - xs[0]) / H).astype(int), 0, len(xs) - 1)
        j = np.clip(np.rint((p[:, 1] - ys[0]) / H).astype(int), 0, len(ys) - 1)
        k = np.clip(np.rint((p[:, 2] - zs[0]) / H).astype(int), 0, len(zs) - 1)
        return air[i, j, k]

    def grid_rock(p):
        i = np.clip(np.rint((p[:, 0] - xs[0]) / H).astype(int), 0, len(xs) - 1)
        j = np.clip(np.rint((p[:, 1] - ys[0]) / H).astype(int), 0, len(ys) - 1)
        k = np.clip(np.rint((p[:, 2] - zs[0]) / H).astype(int), 0, len(zs) - 1)
        return F[i, j, k]

    def compact(V, T):
        used = np.unique(T)
        remap = -np.ones(len(V), np.int64)
        remap[used] = np.arange(len(used))
        return V[used], remap[T]
    # clip box: BOX_W wide (centred between the two sockets), as long as the piece with its bulges (+0.3 m)
    y_lo, y_hi = y_lo_, y_hi_
    if BOX_W > 0:
        cen_ = (V[T[:, 0]] + V[T[:, 1]] + V[T[:, 2]]) / 3
        inbox = (np.abs(cen_[:, 0] - xm) <= BOX_W / 2) & (cen_[:, 1] >= y_lo) & (cen_[:, 1] <= y_hi)
        log('box clip %.0f x %.1f m: %d of %d triangles outside' % (BOX_W, y_hi - y_lo, int((~inbox).sum()), len(T)))
        T = T[inbox]
        V, T = compact(V, T)
    nv = len(V)
    par = np.arange(nv)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in T:
        for p, q in ((a, b), (b, c)):
            rp, rq = find(p), find(q)
            if rp != rq:
                par[rp] = rq
    roots = np.array([find(a) for a in T[:, 0]])
    uq, cnt = np.unique(roots, return_counts=True)
    big_roots = set(uq[cnt >= int(E('LINK_MIN_COMPONENT', '4000'))].tolist())
    n_comp_dropped = int((cnt < int(E('LINK_MIN_COMPONENT', '4000'))).sum())
    T = T[np.array([r in big_roots for r in roots])]
    V, T = compact(V, T)
    ee0 = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    _, ec0 = np.unique(ee0, axis=0, return_counts=True)
    log('before repair: open %d, non-manifold %d' % (int((ec0 == 1).sum()), int((ec0 > 2).sum())))
    rep_st = dict(before_open=int((ec0 == 1).sum()), before_nonmanifold=int((ec0 > 2).sum()))
    if E('LINK_REPAIR', '1') == '1':
        V, T, st_ = repair_mesh(V, T)
        V, T = compact(V, T)
        rep_st.update(st_)
    V = taubin(V, T, 2)
    log('after cleanup: %d tris' % len(T), json.dumps(rep_st))
    ee = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    _, ecnt = np.unique(ee, axis=0, return_counts=True)
    open_edges = int((ecnt == 1).sum())
    nonman_edges = int((ecnt > 2).sum())
    log('open boundary edges %d, non-manifold edges %d, small components dropped %d' % (open_edges, nonman_edges, n_comp_dropped))
    if open_edges or nonman_edges:
        uq_e, inv_e, c_e = np.unique(ee, axis=0, return_inverse=True, return_counts=True)
        for lab_, sel_ in (('open', c_e == 1), ('nonmanifold', c_e > 2)):
            if sel_.any():
                mid_ = 0.5 * (V[uq_e[sel_][:, 0]] + V[uq_e[sel_][:, 1]])
                da_ = grid_air(mid_)
                log('  %s edges: x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, %.0f%% within 0.5 m of the air, %.0f%% above z=%.1f' % (
                    lab_, mid_[:, 0].min(), mid_[:, 0].max(), mid_[:, 1].min(), mid_[:, 1].max(), mid_[:, 2].min(), mid_[:, 2].max(),
                    100.0 * float((np.abs(da_) < 0.5).mean()), 100.0 * float((mid_[:, 2] > 3.0).mean()), 3.0))
    a_, b_, c_v = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    nrm = np.cross(b_ - a_, c_v - a_)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    cen = (a_ + b_ + c_v) / 3
    floor_m = (nrm[:, 2] > P.get('ground_nz', 0.6)) & (np.abs(grid_air(cen)) < 0.25)
    mat = np.where(floor_m, 1, np.where(cen[:, 1] > Hf, 2, 0)).astype(np.int32)         # 0 earth (end A), 1 ground, 2 earth (end B): each slot well under 65k

    # ---------------------------------------------------------------------------- Blender objects
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    me = bpy.data.meshes.new(name + '_LOD0')
    me.from_pydata(V.tolist(), [], T.tolist())
    me.update()
    m_earth = bpy.data.materials.new('TT_Earth')
    m_earth.diffuse_color = (0.55, 0.47, 0.38, 1)
    m_ground = bpy.data.materials.new('TT_Ground')
    m_ground.diffuse_color = (0.72, 0.66, 0.52, 1)
    m_earth_b = bpy.data.materials.new('TT_Earth_B')
    m_earth_b.diffuse_color = (0.50, 0.44, 0.40, 1)
    for m_ in (m_earth, m_ground, m_earth_b):
        me.materials.append(m_)
    me.polygons.foreach_set('material_index', mat)
    ob = bpy.data.objects.new(name + '_LOD0', me)
    sc.collection.objects.link(ob)

    def decimate(src, ratio, nm, vgroup=None):
        o2 = src.copy()
        o2.data = src.data.copy()
        o2.name = nm
        sc.collection.objects.link(o2)
        d = o2.modifiers.new('dec', 'DECIMATE')
        d.decimate_type, d.ratio, d.use_collapse_triangulate = 'COLLAPSE', min(1.0, ratio), True
        d.delimit = {'MATERIAL'}
        if vgroup:
            d.vertex_group = vgroup
            d.vertex_group_factor = INNER_KEEP
            d.invert_vertex_group = E('MOUTH_INVERT', '1') == '1'
        bpy.ops.object.select_all(action='DESELECT')
        o2.select_set(True)
        bpy.context.view_layer.objects.active = o2
        bpy.ops.object.modifier_apply(modifier=d.name)
        return o2
    vg = ob.vertex_groups.new(name='inner')
    wv = np.where(np.abs(grid_air(V)) < 0.5, 1.0, 0.0)
    for w_ in (1.0, 0.0):
        idx_ = np.where(wv == w_)[0].tolist()
        if idx_:
            vg.add(idx_, w_, 'REPLACE')
    lod0 = decimate(ob, int(_LK['cfg'].get('tris', LINK_TRIS)) / float(len(T)), name + '_LOD0x', vgroup='inner')   # LINK_CFG 'tris' overrides LINK_TRIS per piece (keeps every slot < 65k)
    bpy.data.objects.remove(ob)
    lod0.name = name + '_LOD0'
    t0 = len(lod0.data.polygons)
    lod1 = decimate(lod0, 0.35, name + '_LOD1')
    lod2 = decimate(lod0, 0.12, name + '_LOD2')
    col = decimate(lod0, 2500.0 / t0, 'UTM_' + name)
    uvrep = {}
    if E('MOUTH_UV', 'auto') in ('1', 'auto'):
        for o in (lod0, lod1, lod2):
            uvrep[o.name] = uv_pass(o.data, o.name)
        for nm_ in [l.name for l in col.data.uv_layers]:
            col.data.uv_layers.remove(col.data.uv_layers[nm_])
    slots = {}
    for o in (lod0, lod1, lod2, col):
        mi = np.array([p.material_index for p in o.data.polygons])
        slots[o.name] = dict(total=int(len(mi)), TT_Earth=int((mi == 0).sum()), TT_Ground=int((mi == 1).sum()), TT_Earth_B=int((mi == 2).sum()))
    intoA = (0.0, 1.0, 0.0)
    intoB = (-math.sin(beta), -math.cos(beta), 0.0)
    socks = [dict(id='A', pos=[0.0, 0.0, 0.0], into=list(intoA), yaw_deg=round(math.degrees(math.atan2(intoA[1], intoA[0])), 2)),
             dict(id='B', pos=[round(PBx, 3), round(PBy, 3), round(DZ, 3)], into=[round(intoB[0], 4), round(intoB[1], 4), 0.0], yaw_deg=round(math.degrees(math.atan2(intoB[1], intoB[0])), 2))]
    emps = []
    for sk in socks:
        em = bpy.data.objects.new('socket_' + sk['id'], None)
        em.empty_display_type = 'SINGLE_ARROW'
        em.empty_display_size = 0.8
        em.location = (sk['pos'][0], sk['pos'][1], sk['pos'][2] + 1.0)          # shell convention: empty = floor point + 1.0
        em.rotation_euler = (0, 0, math.radians(sk['yaw_deg']) - math.pi / 2)    # local +Y = 'into'
        sc.collection.objects.link(em)
        emps.append(em)

    # ---------------------------------------------------------------------------- checks on the grid fields
    # (1) the air that lies inside the room's outlet tunnel (0..3.8 m behind each socket plane) must fit the outlet profile 3.9 x 3.6 m
    ii, jj, kk = np.nonzero(air > 0)
    gx, gy, gz = xs[ii].astype(float), ys[jj].astype(float), zs[kk].astype(float)

    def to_local(which):
        if which == 'A':
            return gx, gy, gz
        dx_, dy_ = gx - PBx, gy - PBy
        return c_ * dx_ + s_ * dy_, -s_ * dx_ + c_ * dy_, gz - DZ
    hole = {}
    for w_ in ('A', 'B'):
        lx, ls, lz = to_local(w_)
        sel = (ls >= 0.0) & (ls <= LINK_BACK) & (np.abs(lx) < 6.0)
        sd = _poly_sdf(lx[sel], lz[sel], LINK_OUTLET)
        out_ = -sd
        hole[w_] = dict(air_voxels=int(sel.sum()), outside_outlet_share=round(float((out_ > 0.04).mean()), 4), max_overshoot_m=round(float(out_.max()), 3),
                        section_x=[round(float(lx[sel].min()), 2), round(float(lx[sel].max()), 2)], section_z_max=round(float(lz[sel].max()), 2))
    # (2) rim cover: rock must exist 0.35 m outside the outlet outline, in front of the wall plane (s = -0.3) and in its plane (s = 0.05)
    cenp = np.array([0.0, 1.6])
    op = np.array(LINK_OUTLET)
    dirs_ = op - cenp
    dirs_ /= np.linalg.norm(dirs_, axis=1, keepdims=True)
    ring = op + 0.35 * dirs_
    rim = {}
    for w_ in ('A', 'B'):
        res_ = {}
        for s_pl in (-0.3, 0.05, 1.5):
            lp = np.stack([ring[:, 0], np.full(len(ring), s_pl), ring[:, 1]], 1)
            if w_ == 'A':
                pp = lp
            else:
                pp = np.stack([PBx + c_ * lp[:, 0] - s_ * lp[:, 1], PBy + s_ * lp[:, 0] + c_ * lp[:, 1], lp[:, 2] + DZ], 1)
                # R(theta) maps B-local (x, s) to piece (x, y): [c -s; s c]
            res_['s=%.2f' % s_pl] = round(float((grid_rock(pp) > 0).mean()), 3)
        rim[w_] = res_
    log('outlet fit', json.dumps(hole), 'rim cover', json.dumps(rim))

    # ---------------------------------------------------------------------------- route check for the three stances
    mesh_v = [v.co.copy() for v in lod0.data.vertices]
    mesh_t = [tuple(p.vertices) for p in lod0.data.polygons]
    tree = BVHTree.FromPolygons(mesh_v, mesh_t)
    routes = _link_route(tree, PBx, PBy, c_, s_, DZ, xm, y_lo, y_hi)
    stats = mesh_stats(lod0, n)
    # ---------------------------------------------------------------------------- export
    bpy.ops.object.select_all(action='DESELECT')
    for o in [lod0, lod1, lod2, col] + emps:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bb = np.array([v.co[:] for v in lod0.data.vertices])
    box = dict(width_m=round(float(BOX_W), 2), length_m=round(y_hi - y_lo, 2), x_center=round(xm, 3), y_range=[round(y_lo, 2), round(y_hi, 2)],
               mesh_aabb_min=[round(float(c), 2) for c in bb.min(0)], mesh_aabb_max=[round(float(c), 2) for c in bb.max(0)])
    rep = dict(name=name, mode='link', source_preset=n, open_edges=open_edges, nonmanifold_edges=nonman_edges, small_components_dropped=n_comp_dropped, repair=rep_st, bulge_m=Bm, half_m=Hf, bend_deg=LINK_BEND, dz=DZ, voxel=H, sockets=socks, box=box, tris=slots,
               slot_limit_65000_ok=bool(all(max(v['TT_Earth'], v['TT_Ground'], v['TT_Earth_B']) < 65000 for v in slots.values())),
               outlet_fit=hole, rim_cover_share=rim, routes=routes, stats=stats, uv=uvrep, build_seconds=round(time.time() - T0, 1),
               note='piece frame: socket A plane y=0 floor point (0,0,0), room at y<0; place with R=Rz(atan2(out.y,out.x)-pi/2) (out = room outlet direction = socket into), matrix=T(room_floor-R@pos)@R. '
                    'floor point z is the outlet floor (outlet profile z=0); outlet profile assumed centred on the outlet axis. Material slots: TT_Earth (end A + passage), TT_Ground, TT_Earth_B (end B).')
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    json.dump(rep, open(os.path.join(OUT, name + '.json'), 'w'), indent=1)
    log('exported', name, json.dumps({k: rep[k] for k in ('tris', 'box', 'slot_limit_65000_ok')})[:700])
    if RENDER:
        link_renders(name, lod0, [lod1, lod2, col], tree, routes, PBx, PBy, th, DZ, xm)
    return rep


def _link_route(tree, PBx, PBy, c_, s_, DZ, xm, y_lo, y_hi):
    """walk check along the whole piece for the S / C / P stances: BFS over walkable floor cells (as route_check), from the floor at the tip of end A's bulge to the tip of end B's"""
    cell = 0.25
    xs = np.arange(xm - 7.0, xm + 7.0 + 1e-6, cell)
    ys = np.arange(y_lo, y_hi + 1e-6, cell)
    ztop = 14.0
    dirs = [Vector((math.cos(a), math.sin(a), 0)) for a in [i * math.pi / 6 for i in range(12)]]
    nodes = {}
    Bm = LINK_BULGE

    def sB(x, y):
        return c_ * 0 + (-s_ * (x - PBx) + c_ * (y - PBy))
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            pos = Vector((x, y, ztop))
            for _ in range(10):
                h = tree.ray_cast(pos, Vector((0, 0, -1)))
                if h[0] is None:
                    break
                if h[1].z > 0.707:
                    up = tree.ray_cast(h[0] + Vector((0, 0, 0.03)), Vector((0, 0, 1)))
                    head = (up[3] + 0.03) if up[0] is not None else 99.0
                    apron = (y <= -Bm + 0.9) or (sB(x, y) <= -Bm + 0.9)
                    if head >= 0.965 and (head < 50.0 or apron):
                        wcs = {}
                        for nm_, (hwS, HS, mid) in STANCE.items():
                            if head >= HS:
                                o = h[0] + Vector((0, 0, mid))
                                wc = 99.0
                                for d in dirs:
                                    r = tree.ray_cast(o, d, 3.0)
                                    if r[0] is not None:
                                        wc = min(wc, r[3])
                                wcs[nm_] = wc
                        nodes.setdefault((i, j), []).append((float(h[0].z), float(head), wcs, float(h[1].z)))
                pos = h[0] + Vector((0, 0, -0.004))
    out = {}
    for nm_, (hwS, HS, mid) in STANCE.items():
        def ok(nd):
            return nm_ in nd[2] and nd[2][nm_] >= hwS - 0.02 and nd[1] >= HS
        nn = {k: [nd for nd in v if ok(nd)] for k, v in nodes.items()}
        nn = {k: v for k, v in nn.items() if v}
        # start / goal = the furthest walkable floor into each room (the lobe cluster's floor apron may not reach the lobe tips): within 0.5 m of it
        yA = min([ys[j] for (i, j), lst in nn.items() for nd in lst if abs(nd[0]) < 0.6] or [1e9])
        sBm = min([sB(xs[i], ys[j]) for (i, j), lst in nn.items() for nd in lst if abs(nd[0] - DZ) < 0.8] or [1e9])
        src = [(i, j, k) for (i, j), lst in nn.items() if ys[j] <= yA + 0.5 for k, nd in enumerate(lst) if abs(nd[0]) < 0.6]
        if not src:
            out[nm_] = dict(path_exists=False, reason='no start cell at end A')
            continue
        prev = {n_: None for n_ in src}
        q = list(src)
        qi = 0
        goal = None
        while qi < len(q):
            cur = q[qi]
            qi += 1
            ci, cj, ck = cur
            cz = nn[(ci, cj)][ck][0]
            if sB(xs[ci], ys[cj]) <= sBm + 0.5 and abs(cz - DZ) < 0.8:
                goal = cur
                break
            for di in (-2, -1, 0, 1, 2):
                for dj in (-2, -1, 0, 1, 2):
                    if di == 0 and dj == 0:
                        continue
                    nb = (ci + di, cj + dj)
                    if nb not in nn:
                        continue
                    for k2, nd in enumerate(nn[nb]):
                        if abs(nd[0] - cz) <= 0.35 and (nb[0], nb[1], k2) not in prev:
                            prev[(nb[0], nb[1], k2)] = cur
                            q.append((nb[0], nb[1], k2))
        if goal is None:
            far = max(q, key=lambda n_: n_[1])
            out[nm_] = dict(path_exists=False, reason='no route; furthest y reached %.2f' % ys[far[1]], nodes=sum(len(v) for v in nn.values()))
            continue
        path = []
        cur = goal
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        if len(path) < 2:        # start cell is already a goal cell: no walkable floor at one end (P2 guard, was a max() crash)
            out[nm_] = dict(path_exists=False, reason='start cell is already the goal cell: no walkable floor reaches into room A (floor at y_A=%.2f, goal side %.2f)' % (yA, sBm), nodes=sum(len(v) for v in nn.values()))
            continue
        pts = [(xs[i], ys[j], nn[(i, j)][k]) for (i, j, k) in path]
        zz = [p[2][0] for p in pts]
        dist = [0.0]
        for a, b in zip(pts[:-1], pts[1:]):
            dist.append(dist[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        slope = 0.0
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if dist[j] - dist[i] >= 0.9:
                    slope = max(slope, abs(zz[j] - zz[i]) / (dist[j] - dist[i]))
                    break
        out[nm_] = dict(path_exists=True, floor_reaches_into_room_A_m=round(-float(yA), 2), floor_reaches_into_room_B_m=round(-float(sBm), 2), route_length_m=round(dist[-1], 1), max_floor_slope_deg=round(math.degrees(math.atan(slope)), 1),
                        min_roof_clearance_m=round(min(p[2][1] for p in pts), 2), roof_clearance_needed_m=HS,
                        min_wall_clearance_m=round(min(p[2][2][nm_] for p in pts), 2), wall_clearance_needed_m=hwS,
                        max_step_m=round(max(abs(a - b) for a, b in zip(zz[:-1], zz[1:])), 2),
                        route_xyz=[(round(float(p[0]), 2), round(float(p[1]), 2), round(p[2][0], 2)) for p in pts[::4]])
    return out


def link_renders(name, lod0, others, tree, routes, PBx, PBy, th, DZ, xm):
    sc = bpy.context.scene
    for o in others:
        o.hide_render = True
    V, T = _link_proxy()
    px_objs = []
    mat_p = bpy.data.materials.new('proxy')
    mat_p.diffuse_color = (0.80, 0.80, 0.82, 1)
    for tag, mw in (('A', Matrix.Identity(4)), ('B', Matrix.Translation((PBx, PBy, DZ)) @ Matrix.Rotation(th, 4, 'Z'))):
        pm = bpy.data.meshes.new('proxy' + tag)
        pm.from_pydata(V.tolist(), [], T.tolist())
        pm.update()
        pm.materials.append(mat_p)
        po = bpy.data.objects.new('proxy' + tag, pm)
        po.matrix_world = mw
        sc.collection.objects.link(po)
        px_objs.append(po)
    for m_ in bpy.data.materials:
        m_.use_backface_culling = True
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
    sh.show_backface_culling = True
    sh.show_cavity, sh.cavity_type = True, 'BOTH'
    sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.95, 0.95, 0.97)
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam

    def shot(tag, loc, tgt, lens=24.0, ortho=None, clip=(0.05, 400.0), proxies=True):
        for po in px_objs:
            po.hide_render = not proxies
        cam.data.type = 'ORTHO' if ortho else 'PERSP'
        if ortho:
            cam.data.ortho_scale = ortho
        else:
            cam.data.lens = lens
        cam.data.clip_start, cam.data.clip_end = clip
        cam.location = Vector(loc)
        d = Vector(tgt) - Vector(loc)
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
        sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (name, tag))
        bpy.ops.render.render(write_still=True)
    ym = PBy / 2
    span = PBy + 2 * LINK_BULGE + 4.0
    zc = 2.0
    shot('plan_cut', (xm, ym, 60.0), (xm, ym, 0.0), ortho=span, clip=(60.0 - zc, 200.0))
    shot('plan_top', (xm, ym, 60.0), (xm, ym, 0.0), ortho=span, proxies=False)
    shot('side_cut', (xm + 60.0, ym, 2.0), (xm, ym, 2.0), ortho=span, clip=(60.0 - 0.0, 200.0), proxies=False)
    shot('side_proxy', (xm + 60.0, ym, 2.0), (xm, ym, 2.0), ortho=span, clip=(60.0 - 0.0, 200.0), proxies=True)
    # views from the room side (the proxy wall with its outlet hole behind the blister) and the 30-50 cm seam close-up
    shot('room_view_A', (0.0, -LINK_BULGE - 7.0, 1.7), (0.0, 0.0, 1.8), 24)
    shot('room_view_A_wide', (-5.5, -LINK_BULGE - 6.0, 2.6), (0.0, 0.0, 1.8), 24)
    bx, by = math.sin(math.pi - th), 0
    rB = Matrix.Rotation(th, 4, 'Z')
    locB = Matrix.Translation((PBx, PBy, DZ)) @ rB @ Vector((0.0, -LINK_BULGE - 7.0, 1.7))
    shot('room_view_B', locB, Matrix.Translation((PBx, PBy, DZ)) @ rB @ Vector((0.0, 0.0, 1.8)), 24)
    for tag_, Mw in (('A', Matrix.Identity(4)), ('B', Matrix.Translation((PBx, PBy, DZ)) @ rB)):
        for zh_, nm_ in ((1.8, 'mid'), (0.6, 'low'), (3.2, 'high')):
            org = Mw @ Vector((0.0, -LINK_BULGE - 7.0, zh_))
            dr = Mw.to_3x3() @ Vector((0.0, 1.0, 0.0))
            hh = tree.ray_cast(org, dr, 14.0)
            if hh[0] is not None:
                shot('room_close_%s_%s' % (tag_, nm_), hh[0] - dr * 0.45 + Vector((0, 0, 0.1)), hh[0] + dr * 0.5, 22)
        shot('room_mid_%s' % tag_, Mw @ Vector((0.0, -LINK_BULGE - 3.2, 1.5)), Mw @ Vector((0.0, 0.0, 1.8)), 30)
    h = tree.ray_cast(Vector((8.0, -0.2, 2.2)), Vector((-1, 0, 0)), 12.0)
    if h[0] is not None:
        n_ = h[1] if h[1].x > 0 else -h[1]
        shot('seam_closeup_A', h[0] + n_.normalized() * 0.45 + Vector((0, -0.1, 0.0)), h[0], 24)
    shot('aerial', (xm + 16.0, -14.0, 14.0), (xm, ym, 1.5), 28)
    # inside each end, 3.5 m behind the plane, looking out into the room
    rt = routes.get('C', {}).get('route_xyz')
    if rt:
        pa = min(rt, key=lambda r_: abs(r_[1] - 3.5))
        shot('inside_A_looking_out', (pa[0], pa[1], pa[2] + 1.15), (pa[0], pa[1] - 6.0, pa[2] + 1.2), 20)
        pb = min(rt, key=lambda r_: abs(math.hypot(r_[0] - PBx, r_[1] - PBy) - 3.5))
        d_ = Vector((PBx - pb[0], PBy - pb[1], 0)).normalized()
        shot('inside_B_looking_out', (pb[0], pb[1], pb[2] + 1.15), (pb[0] + d_.x * 6, pb[1] + d_.y * 6, pb[2] + 1.2), 20)
        # walking along the passage, mid
        pm_ = min(rt, key=lambda r_: abs(r_[1] - PBy / 2))
        shot('inside_mid_along', (pm_[0], pm_[1] - 2.0, pm_[2] + 1.15), (pm_[0], pm_[1] + 4.0, pm_[2] + 1.2), 20)
    log('renders done', name)


# =====================================================================================================================================================
# SURFACE MODE (2026-12-20, task 'surface mouths with the lobed room end'): MOUTH_MODE=surface, `cave_mouth.py -- <out> <n>`, n = preset 1..10 (LINK_CFG entry needed).
# One family: end A is exactly the link's lobed room end (same _link_half, bay funnel, outlet clamp, socket A contract), the far end is the preset's own SURFACE MOUTH
# (the old mouth: guard shell round the air, rock mound over a terrain plane, forecourt in front). The passage goes from the joint (mouth coordinate yp = L, the design's inner section)
# out to the opening (yp = 0) and a forecourt. Piece frame = link frame (socket A plane at y = 0, floor point (0,0,0), room at y < 0, piece runs along +y, straight: no bend).
# Mouth coordinate of the surface end: yp = Yo - Y (Yo = Hf + L = piece Y of the opening); mouth z = piece Z + zref (zref = floor height of the design at y0, which sits on the socket floor point).
# Terrain plane of the old mouths: mouth z = 0 in front of the opening, rising with SURF_SLOPE behind yp = 0.4 (JSON 'terrain'). The part of the passage under it needs terrain cut / lowered, as for the
# old surface mouths. env: SURF_SLOPE (20), SURF_FORE (3.3, forecourt m past the opening), SURF_ZTOP (10.5), SURF_HILL_Y0/Y1 (2.0 / 4.0: piece Y where the hill mass fades in; before it the room's wall rock covers the piece).
# JSON contract = link (sockets A + B; B has 'surface': true, 'into' pointing into the piece, 'out_normal' = the terrain-facing direction), routes S / C / P from the room to the forecourt.
# =====================================================================================================================================================
SURF_SLOPE = float(E('SURF_SLOPE', '20'))
SURF_FORE = float(E('SURF_FORE', '3.3'))
SURF_ZTOP = float(E('SURF_ZTOP', '10.5'))
SURF_HILL_Y0 = float(E('SURF_HILL_Y0', '2.0'))
SURF_HILL_Y1 = float(E('SURF_HILL_Y1', '4.0'))
SURF_FRONT_NOISE = float(E('SURF_FRONT_NOISE', '0.9'))   # amplitude (m) of the noise on the position of the rock face in front of the opening (0 = the old planar front)
SURF_BURY = float(E('SURF_BURY', '0.9'))             # depth of the hill mass top under the terrain plane (m)
SURF_HILL_K = float(E('SURF_HILL_K', '0.10'))     # the front of the hill mass lies further back at the sides: y = Y0 + K x^2 (+ noise), fading in over Y1 - Y0 m
_SF = {}


def _terr_m(yp):
    """terrain plane in mouth coordinates (z of the old mouths: 0 in front, rising behind yp = Y0)"""
    yp = np.asarray(yp, np.float32)
    return np.where(yp > Y0, math.tan(math.radians(SURF_SLOPE)) * (yp - Y0), 0.0).astype(np.float32)


def _surface_end(X, Y, Z, vn):
    """the surface end in the piece frame: (air, rock) fields. Evaluated only for Y >= Hf - 3 (the rest is -9 = no air, no rock)."""
    Hf, Yo, L, P = _LK['half'], _SF['Yo'], _LK['L'], _LK['P']
    zref = _LK['zref']
    ny = Y.shape[1]
    j0 = int(np.searchsorted(Y[0, :, 0], Hf - 3.0))
    Ys = Y[:, j0:, :]
    nx, nz = X.shape[0], Z.shape[2]
    ypS = (Yo - Ys).astype(np.float32)
    xsh = _LK['xsh'](ypS).astype(np.float32)
    xp = (X + xsh).astype(np.float32)
    Zp = (Z + zref).astype(np.float32)
    air, dzv = _link_air_generic(xp, ypS, Zp, vn)
    quiet = sstep(0.05, 0.9, dzv)
    nz_air = fbm(vn, X / 0.9 + 23.0, Ys / 0.9, Z / 0.9) + 0.4 * vn(X / 0.28, Ys / 0.28, Z / 0.28)
    na_y = (P['na'] * (1.0 + 1.1 * (1.0 - sstep(0.0, L - 1.5, ypS)))).astype(np.float32)
    air = (air + na_y * nz_air * quiet + 0.04 * nz_air * (1 - quiet)).astype(np.float32)
    yf = P['yf'] + SURF_FRONT_NOISE * fbm(vn, X / 1.9 + 41.0, Z / 1.9, np.float32(3.3), 3)                 # the rock face in front of the opening is not a plane (the old mouths' front was)
    air_env = air - 3.0 * (1.0 - sstep(yf - 0.5, yf + 0.7, ypS))
    Tn = 0.5 + 0.5 * fbm(vn, X / 2.6 + 9, Ys / 2.6, Z / 2.6, 3)
    F_env = P['guard'] * (0.8 + 0.7 * np.clip(Tn, 0, 1)) * sstep(yf - 0.3, yf + 0.1, ypS) + air_env
    del Tn, air_env
    F_up = F_env
    ch = P['chunks_fn'](P) if 'chunks_fn' in P else chunks_for(P)
    if ch:
        ch = [c_ for c_ in ch if c_[1] < L - 3.0]                       # the back masses round the old sleeve would sit in mid piece
        if ch:
            F_up = smax(F_up, blobs_field(ch, xp, ypS, Zp), 0.4)
    tz = _terr_m(ypS)
    F_hill = tz - SURF_BURY - Zp                                                                    # the buried mass: its noisy top stays under the terrain plane (0.3 poked bumps through it in the forecourt)
    zf_ = np.asarray(P['zf'](ypS), np.float32)
    hw_ = np.asarray(P['hw'](ypS), np.float32)
    cx_ = np.asarray(P['cx'](ypS), np.float32)
    slab_top = zf_ - 0.32 * (1 - sstep(-1.0, 0.0, ypS)) - 0.5 * sstep(hw_, hw_ + 1.2, np.abs(xp - cx_))
    F_slab = slab_top - Zp
    F_s = smax(smax(F_hill, F_slab, 0.25), F_up, 0.3)
    hfront = SURF_HILL_Y0 + SURF_HILL_K * X * X + 1.0 * fbm(vn, X / 2.5 + 31.0, Ys / 2.5, Z / 2.5, 2)       # rounded, ragged front of the hill mass (a planar fade-in left a flat shelf)
    F_s = F_s - 6.0 * (1.0 - sstep(hfront, hfront + (SURF_HILL_Y1 - SURF_HILL_Y0), Ys))                  # the hill mass fades in behind the room's wall rock
    F_s = F_s - 4.0 * (1.0 - sstep(Hf - 1.6, Hf - 0.2, Ys))                                          # ... and the whole end starts at the joint
    airF = np.full((nx, ny, nz), -9.0, np.float32)
    airF[:, j0:, :] = air
    FF = np.full((nx, ny, nz), -9.0, np.float32)
    FF[:, j0:, :] = F_s.astype(np.float32)
    return airF, FF


def build_surface(n=1):
    global _LINK_BUILD
    assert n in LINK_CFG, 'no LINK_CFG entry for preset %s' % n
    P = preset(n)
    _LINK_BUILD = True
    _setup_link(n, P)
    name = 'TT_Cave_Surface_%02d_%s' % (n, P['name'])
    Bm, Hf = LINK_BULGE, _LK['half']
    L = _LK['L']
    Yo = Hf + L
    _SF.update(Yo=Yo)
    log('=== %s (surface) bulge %.1f half %.1f L %.1f opening at y %.1f slope %.0f voxel %.2f' % (name, Bm, Hf, L, Yo, SURF_SLOPE, H))
    xm = 0.0
    y_lo_, y_hi_ = -Bm - 0.45, Yo + SURF_FORE
    xs = np.arange(xm - 7.4, xm + 7.4 + H / 2, H, dtype=np.float32)
    ys = np.arange(-Bm - 1.3, y_hi_ + 1.3 + H / 2, H, dtype=np.float32)
    zs = np.arange(-2.8, SURF_ZTOP + H / 2, H, dtype=np.float32)
    X, Y, Z = xs[:, None, None], ys[None, :, None], zs[None, None, :]
    log('grid', len(xs), len(ys), len(zs), '= %.1f M' % (len(xs) * len(ys) * len(zs) / 1e6))
    vn = VN(P['seed'])
    airA, FA = _link_half(X, Y, Z, +1.0, vn, 0)
    log('end A done')
    airS, FS = _surface_end(X, Y, Z, vn)
    log('surface end done')
    wB = sstep(Hf - LINK_JOINT_BLEND, Hf + LINK_JOINT_BLEND, Y).astype(np.float32)
    air = ((1.0 - wB) * airA + wB * airS).astype(np.float32)
    del wB, airA, airS
    F_sol = smax(FA, FS, 0.5)
    del FA, FS
    Xg, Yg = xs[:, None], ys[None, :]
    d2 = np.hypot(Xg - xm, np.clip(-Yg - Bm - 1.0, 0.0, None) + np.clip(Yg - y_hi_, 0.0, None)).astype(np.float32)
    n2 = fbm(vn, Xg / 2.4 + 13.0, Yg / 2.4 + 3.0, np.float32(4.4), 3).astype(np.float32)
    n2b = fbm(vn, Xg / 2.0 + 1.0, Yg / 2.0 + 21.0, np.float32(9.1), 2).astype(np.float32)
    # the rounded roof of the room end (as the link) rising to the mound over the surface end; the keel under everything
    roof_a = float(E('LINK_ROOF', '6.3'))
    cap = (roof_a + (SURF_ZTOP - 0.8 - roof_a) * sstep(2.5, 5.5, Yg) + 0.5 * n2 - 0.055 * d2 ** 2).astype(np.float32)
    keel = (-float(E('LINK_KEEL', '1.7')) + 0.05 * d2 ** 2 - 0.3 * n2b).astype(np.float32)
    F_sol = smin(smin(F_sol, cap[:, :, None] - Z, 0.6), Z - keel[:, :, None], 0.6)
    if BOX_W > 0:
        F_bx = (BOX_W / 2 - 1.2 + 0.6 * n2b - np.abs(Xg - xm)).astype(np.float32)
        F_by = np.broadcast_to((y_hi_ - 1.0 + 0.5 * n2 - Yg).astype(np.float32), F_bx.shape)
        F_sol = smin(smin(F_sol, F_bx[:, :, None], 0.7), F_by[:, :, None], 0.7)
    del cap, keel, F_bx, F_by, d2, n2, n2b
    d_out = np.clip(-air, 0, None)
    ramp = sstep(0.4, 1.7, d_out)
    big = fbm(vn, X / 2.2 + 3, Y / 2.2 + 5, Z / 2.2, 3) + 0.5 * fbm(vn, X / 0.8, Y / 0.8, Z / 0.8, 2)
    ridged = 1.0 - 2.0 * np.abs(fbm(vn, X / 1.5 + 7, Y / 1.5 + 2, Z / 1.5 + 4, 3))
    F_sol = F_sol + 0.5 * ramp * big + 0.38 * ramp * ridged
    if BOX_W > 0:
        F_sol = smin(F_sol, (BOX_W / 2 - 0.15 - np.abs(X - xm)).astype(np.float32), 0.3)
        F_sol = smin(F_sol, (y_hi_ - 0.15 - Y).astype(np.float32), 0.3)
    F = smin(F_sol, -air, 0.22).astype(np.float32)
    del F_sol, big, ridged, ramp, d_out
    F[:, :, -1] = -1.0
    F[:, :, 0] = -1.0
    F[0, :, :] = -1.0
    F[:, 0, :] = -1.0
    F[-1, :, :] = -1.0
    F[:, -1, :] = -1.0

    def boxblur(a, k):
        out = a
        for ax in range(3):
            pad = [(0, 0)] * 3
            pad[ax] = (k // 2 + 1, k // 2)
            c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax, dtype=np.float32)
            n_ = out.shape[ax]
            lo = [slice(None)] * 3
            hi = [slice(None)] * 3
            lo[ax] = slice(0, n_)
            hi[ax] = slice(k, k + n_)
            out = (c[tuple(hi)] - c[tuple(lo)]) / k
        return out
    Fb = boxblur(boxblur(F, 5), 5)
    thick = boxblur((Fb > 0.02).astype(np.float32), 9) > float(E('LINK_FILM', '0.25'))
    F = np.where(thick, F, np.minimum(F, -0.05)).astype(np.float32)
    del Fb, thick
    log('rock field done')
    V, T = surface_nets(F, H, np.array([xs[0], ys[0], zs[0]], float))
    log('surface nets: %d verts %d tris' % (len(V), len(T)))

    def _ijk(p):
        i = np.clip(np.rint((p[:, 0] - xs[0]) / H).astype(int), 0, len(xs) - 1)
        j = np.clip(np.rint((p[:, 1] - ys[0]) / H).astype(int), 0, len(ys) - 1)
        k = np.clip(np.rint((p[:, 2] - zs[0]) / H).astype(int), 0, len(zs) - 1)
        return i, j, k

    def grid_air(p):
        return air[_ijk(p)]

    def grid_rock(p):
        return F[_ijk(p)]

    def compact(V, T):
        used = np.unique(T)
        remap = -np.ones(len(V), np.int64)
        remap[used] = np.arange(len(used))
        return V[used], remap[T]
    y_lo, y_hi = y_lo_, y_hi_
    if BOX_W > 0:
        cen_ = (V[T[:, 0]] + V[T[:, 1]] + V[T[:, 2]]) / 3
        inbox = (np.abs(cen_[:, 0] - xm) <= BOX_W / 2) & (cen_[:, 1] >= y_lo) & (cen_[:, 1] <= y_hi)
        log('box clip %.0f x %.1f m: %d of %d triangles outside' % (BOX_W, y_hi - y_lo, int((~inbox).sum()), len(T)))
        T = T[inbox]
        V, T = compact(V, T)
    nv = len(V)
    par = np.arange(nv)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in T:
        for p, q in ((a, b), (b, c)):
            rp, rq = find(p), find(q)
            if rp != rq:
                par[rp] = rq
    roots = np.array([find(a) for a in T[:, 0]])
    uq, cnt = np.unique(roots, return_counts=True)
    big_roots = set(uq[cnt >= int(E('LINK_MIN_COMPONENT', '4000'))].tolist())
    n_comp_dropped = int((cnt < int(E('LINK_MIN_COMPONENT', '4000'))).sum())
    T = T[np.array([r in big_roots for r in roots])]
    V, T = compact(V, T)
    ee0 = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    _, ec0 = np.unique(ee0, axis=0, return_counts=True)
    log('before repair: open %d, non-manifold %d' % (int((ec0 == 1).sum()), int((ec0 > 2).sum())))
    rep_st = dict(before_open=int((ec0 == 1).sum()), before_nonmanifold=int((ec0 > 2).sum()))
    if E('LINK_REPAIR', '1') == '1':
        V, T, st_ = repair_mesh(V, T)
        V, T = compact(V, T)
        rep_st.update(st_)
    V = taubin(V, T, 2)
    log('after cleanup: %d tris' % len(T), json.dumps(rep_st))
    ee = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    _, ecnt = np.unique(ee, axis=0, return_counts=True)
    open_edges = int((ecnt == 1).sum())
    nonman_edges = int((ecnt > 2).sum())
    log('open boundary edges %d, non-manifold edges %d, small components dropped %d' % (open_edges, nonman_edges, n_comp_dropped))
    if open_edges or nonman_edges:
        uq_e, inv_e, c_e = np.unique(ee, axis=0, return_inverse=True, return_counts=True)
        for lab_, sel_ in (('open', c_e == 1), ('nonmanifold', c_e > 2)):
            if sel_.any():
                mid_ = 0.5 * (V[uq_e[sel_][:, 0]] + V[uq_e[sel_][:, 1]])
                log('  %s edges: x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f' % (lab_, mid_[:, 0].min(), mid_[:, 0].max(), mid_[:, 1].min(), mid_[:, 1].max(), mid_[:, 2].min(), mid_[:, 2].max()))
    a_, b_, c_v = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    nrm = np.cross(b_ - a_, c_v - a_)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    cen = (a_ + b_ + c_v) / 3
    floor_m = (nrm[:, 2] > P.get('ground_nz', 0.6)) & (np.abs(grid_air(cen)) < 0.25)
    mat = np.where(floor_m, 1, np.where(cen[:, 1] > Hf, 2, 0)).astype(np.int32)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    me = bpy.data.meshes.new(name + '_LOD0')
    me.from_pydata(V.tolist(), [], T.tolist())
    me.update()
    m_earth = bpy.data.materials.new('TT_Earth')
    m_earth.diffuse_color = (0.55, 0.47, 0.38, 1)
    m_ground = bpy.data.materials.new('TT_Ground')
    m_ground.diffuse_color = (0.72, 0.66, 0.52, 1)
    m_earth_b = bpy.data.materials.new('TT_Earth_B')
    m_earth_b.diffuse_color = (0.50, 0.44, 0.40, 1)
    for m_ in (m_earth, m_ground, m_earth_b):
        me.materials.append(m_)
    me.polygons.foreach_set('material_index', mat)
    ob = bpy.data.objects.new(name + '_LOD0', me)
    sc.collection.objects.link(ob)

    def decimate(src, ratio, nm, vgroup=None):
        o2 = src.copy()
        o2.data = src.data.copy()
        o2.name = nm
        sc.collection.objects.link(o2)
        d = o2.modifiers.new('dec', 'DECIMATE')
        d.decimate_type, d.ratio, d.use_collapse_triangulate = 'COLLAPSE', min(1.0, ratio), True
        d.delimit = {'MATERIAL'}
        if vgroup:
            d.vertex_group = vgroup
            d.vertex_group_factor = INNER_KEEP
            d.invert_vertex_group = E('MOUTH_INVERT', '1') == '1'
        bpy.ops.object.select_all(action='DESELECT')
        o2.select_set(True)
        bpy.context.view_layer.objects.active = o2
        bpy.ops.object.modifier_apply(modifier=d.name)
        return o2
    vg = ob.vertex_groups.new(name='inner')
    wv = np.where(np.abs(grid_air(V)) < 0.5, 1.0, 0.0)
    for w_ in (1.0, 0.0):
        idx_ = np.where(wv == w_)[0].tolist()
        if idx_:
            vg.add(idx_, w_, 'REPLACE')
    tris_t = int(E('SURF_TRIS', _LK['cfg'].get('stris', 140000)))                       # LOD0 target (a slot over 65k: lower it)
    lod0 = decimate(ob, tris_t / float(len(T)), name + '_LOD0x', vgroup='inner')
    bpy.data.objects.remove(ob)
    lod0.name = name + '_LOD0'
    t0 = len(lod0.data.polygons)
    lod1 = decimate(lod0, 0.35, name + '_LOD1')
    lod2 = decimate(lod0, 0.12, name + '_LOD2')
    col = decimate(lod0, 2500.0 / t0, 'UTM_' + name)
    uvrep = {}
    if E('MOUTH_UV', 'auto') in ('1', 'auto'):
        for o in (lod0, lod1, lod2):
            uvrep[o.name] = uv_pass(o.data, o.name)
        for nm_ in [l.name for l in col.data.uv_layers]:
            col.data.uv_layers.remove(col.data.uv_layers[nm_])
    slots = {}
    for o in (lod0, lod1, lod2, col):
        mi = np.array([p.material_index for p in o.data.polygons])
        slots[o.name] = dict(total=int(len(mi)), TT_Earth=int((mi == 0).sum()), TT_Ground=int((mi == 1).sum()), TT_Earth_B=int((mi == 2).sum()))
    zfo = float(np.asarray(P['zf'](np.array([0.0])))[0]) - _LK['zref']          # floor height at the opening, piece frame
    slope_t = math.tan(math.radians(SURF_SLOPE))
    socks = [dict(id='A', pos=[0.0, 0.0, 0.0], into=[0.0, 1.0, 0.0], yaw_deg=90.0),
             dict(id='B', pos=[0.0, round(Yo, 3), round(zfo, 3)], into=[0.0, -1.0, 0.0], yaw_deg=-90.0, surface=True, out_normal=[0.0, 1.0, 0.0])]
    terrain = dict(note='terrain plane of the old surface mouths in the piece frame: z = z_front where yp = Yo - y <= 0.4, then rising with slope_deg towards the room (z = z_front + tan(slope) * (Yo - y - 0.4))',
                   z_front=round(-_LK['zref'], 3), slope_deg=SURF_SLOPE, slope_tan=round(slope_t, 4), y_opening=round(Yo, 3), y_flat_until=round(Yo - Y0, 3))
    emps = []
    for sk in socks:
        em = bpy.data.objects.new('socket_' + sk['id'], None)
        em.empty_display_type = 'SINGLE_ARROW'
        em.empty_display_size = 0.8
        em.location = (sk['pos'][0], sk['pos'][1], sk['pos'][2] + 1.0)
        em.rotation_euler = (0, 0, math.radians(sk['yaw_deg']) - math.pi / 2)
        sc.collection.objects.link(em)
        emps.append(em)

    ii, jj, kk = np.nonzero(air > 0)
    gx, gy, gz = xs[ii].astype(float), ys[jj].astype(float), zs[kk].astype(float)
    sel = (gy >= 0.0) & (gy <= LINK_BACK) & (np.abs(gx) < 6.0)
    sd = _poly_sdf(gx[sel], gz[sel], LINK_OUTLET)
    out_ = -sd
    hole = dict(A=dict(air_voxels=int(sel.sum()), outside_outlet_share=round(float((out_ > 0.04).mean()), 4), max_overshoot_m=round(float(out_.max()), 3)))
    cenp = np.array([0.0, 1.6])
    op = np.array(LINK_OUTLET)
    dirs_ = op - cenp
    dirs_ /= np.linalg.norm(dirs_, axis=1, keepdims=True)
    ring = op + 0.35 * dirs_
    rim = {}
    for s_pl in (-0.3, 0.05, 1.5):
        lp = np.stack([ring[:, 0], np.full(len(ring), s_pl), ring[:, 1]], 1)
        rim['s=%.2f' % s_pl] = round(float((grid_rock(lp) > 0).mean()), 3)
    log('outlet fit', json.dumps(hole), 'rim cover A', json.dumps(rim))

    mesh_v = [v.co.copy() for v in lod0.data.vertices]
    mesh_t = [tuple(p.vertices) for p in lod0.data.polygons]
    tree = BVHTree.FromPolygons(mesh_v, mesh_t)
    routes = _surface_route(tree, xm, y_lo, y_hi, Yo)
    stats = mesh_stats(lod0, n)
    bpy.ops.object.select_all(action='DESELECT')
    for o in [lod0, lod1, lod2, col] + emps:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bb = np.array([v.co[:] for v in lod0.data.vertices])
    box = dict(width_m=round(float(BOX_W), 2), length_m=round(y_hi - y_lo, 2), x_center=round(xm, 3), y_range=[round(y_lo, 2), round(y_hi, 2)],
               mesh_aabb_min=[round(float(c), 2) for c in bb.min(0)], mesh_aabb_max=[round(float(c), 2) for c in bb.max(0)])
    rep = dict(name=name, mode='surface', source_preset=n, open_edges=open_edges, nonmanifold_edges=nonman_edges, small_components_dropped=n_comp_dropped, repair=rep_st, bulge_m=Bm, half_m=Hf, bend_deg=0.0,
               dz=0.0, voxel=H, sockets=socks, terrain=terrain, box=box, tris=slots,
               slot_limit_65000_ok=bool(all(max(v['TT_Earth'], v['TT_Ground'], v['TT_Earth_B']) < 65000 for v in slots.values())),
               outlet_fit=hole, rim_cover_share=dict(A=rim), routes=routes, stats=stats, uv=uvrep, build_seconds=round(time.time() - T0, 1),
               note='surface piece: socket A as the link (room end, lobed); socket B = the surface opening (surface true, out_normal = terrain side), same frame and placement as the links; '
                    'forecourt y_opening..y_hi; terrain plane in "terrain". Material slots: TT_Earth (room end + passage), TT_Ground, TT_Earth_B (mound / surface end).')
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    json.dump(rep, open(os.path.join(OUT, name + '.json'), 'w'), indent=1)
    log('exported', name, json.dumps({k: rep[k] for k in ('tris', 'box', 'slot_limit_65000_ok')})[:700])
    if RENDER:
        surface_renders(name, lod0, [lod1, lod2, col], tree, routes, Yo, xm)
    return rep


def _surface_route(tree, xm, y_lo, y_hi, Yo):
    """walk check from the floor at the tip of the room end to the forecourt outside the opening, S / C / P stances (as _link_route; the goal is the open forecourt, no roof there)"""
    cell = 0.25
    xs = np.arange(xm - 7.0, xm + 7.0 + 1e-6, cell)
    ys = np.arange(y_lo, y_hi + 1e-6, cell)
    ztop = 20.0
    dirs = [Vector((math.cos(a), math.sin(a), 0)) for a in [i * math.pi / 6 for i in range(12)]]
    nodes = {}
    Bm = LINK_BULGE
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            pos = Vector((x, y, ztop))
            for _ in range(10):
                h = tree.ray_cast(pos, Vector((0, 0, -1)))
                if h[0] is None:
                    break
                if h[1].z > 0.707:
                    up = tree.ray_cast(h[0] + Vector((0, 0, 0.03)), Vector((0, 0, 1)))
                    head = (up[3] + 0.03) if up[0] is not None else 99.0
                    apron = (y <= -Bm + 0.9) or (y >= Yo + 0.3)
                    if head >= 0.965 and (head < 50.0 or apron):
                        wcs = {}
                        for nm_, (hwS, HS, mid) in STANCE.items():
                            if head >= HS:
                                o = h[0] + Vector((0, 0, mid))
                                wc = 99.0
                                for d in dirs:
                                    r = tree.ray_cast(o, d, 3.0)
                                    if r[0] is not None:
                                        wc = min(wc, r[3])
                                wcs[nm_] = wc
                        nodes.setdefault((i, j), []).append((float(h[0].z), float(head), wcs, float(h[1].z)))
                pos = h[0] + Vector((0, 0, -0.004))
    out = {}
    for nm_, (hwS, HS, mid) in STANCE.items():
        def ok(nd):
            return nm_ in nd[2] and nd[2][nm_] >= hwS - 0.02 and nd[1] >= HS
        nn = {k: [nd for nd in v if ok(nd)] for k, v in nodes.items()}
        nn = {k: v for k, v in nn.items() if v}
        yA = min([ys[j] for (i, j), lst in nn.items() for nd in lst if abs(nd[0]) < 0.6] or [1e9])
        src = [(i, j, k) for (i, j), lst in nn.items() if ys[j] <= yA + 0.5 for k, nd in enumerate(lst) if abs(nd[0]) < 0.6]
        if not src:
            out[nm_] = dict(path_exists=False, reason='no start cell at end A')
            continue
        yB = max([ys[j] for (i, j), lst in nn.items() for nd in lst] or [-1e9])
        prev = {n_: None for n_ in src}
        q = list(src)
        qi = 0
        goal = None
        while qi < len(q):
            cur = q[qi]
            qi += 1
            ci, cj, ck = cur
            cz = nn[(ci, cj)][ck][0]
            if ys[cj] >= Yo + 1.2:
                goal = cur
                break
            for di in (-2, -1, 0, 1, 2):
                for dj in (-2, -1, 0, 1, 2):
                    if di == 0 and dj == 0:
                        continue
                    nb = (ci + di, cj + dj)
                    if nb not in nn:
                        continue
                    for k2, nd in enumerate(nn[nb]):
                        if abs(nd[0] - cz) <= 0.35 and (nb[0], nb[1], k2) not in prev:
                            prev[(nb[0], nb[1], k2)] = cur
                            q.append((nb[0], nb[1], k2))
        if goal is None:
            far = max(q, key=lambda n_: n_[1])
            out[nm_] = dict(path_exists=False, reason='no route; furthest y reached %.2f (opening at %.2f)' % (ys[far[1]], Yo), nodes=sum(len(v) for v in nn.values()))
            continue
        path = []
        cur = goal
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        if len(path) < 2:
            out[nm_] = dict(path_exists=False, reason='start cell is already the goal', nodes=sum(len(v) for v in nn.values()))
            continue
        pts = [(xs[i], ys[j], nn[(i, j)][k]) for (i, j, k) in path]
        zz = [p[2][0] for p in pts]
        dist = [0.0]
        for a, b in zip(pts[:-1], pts[1:]):
            dist.append(dist[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        slope = 0.0
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if dist[j] - dist[i] >= 0.9:
                    slope = max(slope, abs(zz[j] - zz[i]) / (dist[j] - dist[i]))
                    break
        # roof clearance only along the covered part (head < 50): the forecourt has no roof
        cov = [p for p in pts if p[2][1] < 50.0]
        out[nm_] = dict(path_exists=True, floor_reaches_into_room_A_m=round(-float(yA), 2), route_length_m=round(dist[-1], 1), max_floor_slope_deg=round(math.degrees(math.atan(slope)), 1),
                        min_roof_clearance_m=round(min(p[2][1] for p in cov), 2) if cov else None, roof_clearance_needed_m=HS,
                        min_wall_clearance_m=round(min(p[2][2][nm_] for p in pts), 2), wall_clearance_needed_m=hwS,
                        max_step_m=round(max(abs(a - b) for a, b in zip(zz[:-1], zz[1:])), 2),
                        route_xyz=[(round(float(p[0]), 2), round(float(p[1]), 2), round(p[2][0], 2)) for p in pts[::4]])
    return out


def _terrain_proxy(Yo, zref, y_from, y_to, hole_hw=5.6):
    """review only: the terrain plane (z_front = -zref in front, rising with SURF_SLOPE) as grey strips: the front apron and the two wings beside the mound (not over it)"""
    xs_ = np.arange(-30.0, 30.0 + 1e-6, 1.0)
    ys_ = np.arange(y_from, y_to + 1e-6, 1.0)
    Vv, Tt = [], []
    idx = {}
    for i, x in enumerate(xs_):
        for j, y in enumerate(ys_):
            yp = Yo - y
            z = float(_terr_m(np.array([yp]))[0]) - zref + 0.0
            idx[(i, j)] = len(Vv)
            Vv.append((float(x), float(y), z))
    for i in range(len(xs_) - 1):
        for j in range(len(ys_) - 1):
            xc, yc = 0.5 * (xs_[i] + xs_[i + 1]), 0.5 * (ys_[j] + ys_[j + 1])
            if abs(xc) < hole_hw and 0.0 < yc < Yo - 0.2:
                continue
            a, b, c, d = idx[(i, j)], idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]
            Tt.append((a, b, c))
            Tt.append((a, c, d))
    return Vv, Tt


def surface_renders(name, lod0, others, tree, routes, Yo, xm):
    from mathutils import Matrix
    sc = bpy.context.scene
    zref = _LK['zref']
    for o in others:
        o.hide_render = True
    V, T = _link_proxy()
    mat_p = bpy.data.materials.new('proxy')
    mat_p.diffuse_color = (0.80, 0.80, 0.82, 1)
    pm = bpy.data.meshes.new('proxyA')
    pm.from_pydata(V.tolist(), [], T.tolist())
    pm.update()
    pm.materials.append(mat_p)
    po = bpy.data.objects.new('proxyA', pm)
    sc.collection.objects.link(po)
    mat_t = bpy.data.materials.new('terrain')
    mat_t.diffuse_color = (0.45, 0.56, 0.30, 1)
    Vt, Tt = _terrain_proxy(Yo, zref, 0.0, Yo + 24.0)
    tm = bpy.data.meshes.new('terrain')
    tm.from_pydata(Vt, [], Tt)
    tm.update()
    tm.materials.append(mat_t)
    to = bpy.data.objects.new('terrain', tm)
    sc.collection.objects.link(to)
    for m_ in bpy.data.materials:
        m_.use_backface_culling = False
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light, sh.color_type = 'STUDIO', 'MATERIAL'
    sh.show_backface_culling = False
    sh.show_cavity, sh.cavity_type = True, 'BOTH'
    sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.95, 0.95, 0.97)
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam

    def shot(tag, loc, tgt, lens=24.0, ortho=None, clip=(0.05, 400.0), proxies=True, terrain=False):
        po.hide_render = not proxies
        to.hide_render = not terrain
        cam.data.type = 'ORTHO' if ortho else 'PERSP'
        if ortho:
            cam.data.ortho_scale = ortho
        else:
            cam.data.lens = lens
        cam.data.clip_start, cam.data.clip_end = clip
        cam.location = Vector(loc)
        d = Vector(tgt) - Vector(loc)
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
        sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (name, tag))
        bpy.ops.render.render(write_still=True)
    ym = (Yo - LINK_BULGE) / 2 + 1.0
    span = Yo + LINK_BULGE + 8.0
    zf0 = -zref                                         # terrain z in front of the opening (piece frame)
    shot('plan_cut', (xm, ym, 60.0), (xm, ym, 0.0), ortho=span, clip=(60.0 - 2.0, 200.0))
    shot('plan_top', (xm, ym, 60.0), (xm, ym, 0.0), ortho=span, proxies=False)
    shot('side_cut', (xm + 60.0, ym, 2.0), (xm, ym, 2.0), ortho=span, clip=(60.0, 200.0), proxies=False)
    shot('side_terrain', (xm + 60.0, ym, 2.0), (xm, ym, 2.0), ortho=span, clip=(60.0, 200.0), proxies=True, terrain=True)
    # the room end (as the link review)
    shot('room_view_A', (0.0, -LINK_BULGE - 7.0, 1.7), (0.0, 0.0, 1.8), 24)
    shot('room_view_A_wide', (-5.5, -LINK_BULGE - 6.0, 2.6), (0.0, 0.0, 1.8), 24)
    for zh_, nm_ in ((1.8, 'mid'), (0.6, 'low'), (3.2, 'high')):
        org = Vector((0.0, -LINK_BULGE - 7.0, zh_))
        dr = Vector((0.0, 1.0, 0.0))
        hh = tree.ray_cast(org, dr, 14.0)
        if hh[0] is not None:
            shot('room_close_A_%s' % nm_, hh[0] - dr * 0.45 + Vector((0, 0, 0.1)), hh[0] + dr * 0.5, 22)
    shot('room_mid_A', (0.0, -LINK_BULGE - 3.2, 1.5), (0.0, 0.0, 1.8), 30)
    h = tree.ray_cast(Vector((8.0, -0.2, 2.2)), Vector((-1, 0, 0)), 12.0)
    if h[0] is not None:
        n_ = h[1] if h[1].x > 0 else -h[1]
        shot('seam_closeup_A', h[0] + n_.normalized() * 0.45 + Vector((0, -0.1, 0.0)), h[0], 24)
    # the surface end: from outside at eye height, from the side, aerial, from inside looking out
    shot('front_eye', (0.0, Yo + 9.0, zf0 + 1.7), (0.0, Yo, zf0 + 1.8), 24, proxies=False, terrain=True)
    shot('front_wide', (-9.0, Yo + 12.0, zf0 + 2.6), (0.0, Yo - 1.0, zf0 + 2.0), 24, proxies=False, terrain=True)
    shot('front_close', (-2.5, Yo + 4.0, zf0 + 1.5), (0.0, Yo - 0.5, zf0 + 1.6), 28, proxies=False, terrain=True)
    shot('aerial', (xm + 22.0, Yo + 18.0, zf0 + 16.0), (xm, Yo - 6.0, zf0 + 1.5), 30, proxies=False, terrain=True)
    shot('aerial_notr', (xm + 22.0, Yo + 18.0, zf0 + 16.0), (xm, Yo - 6.0, zf0 + 1.5), 30, proxies=False, terrain=False)
    rt = routes.get('C', {}).get('route_xyz') or routes.get('P', {}).get('route_xyz') or routes.get('S', {}).get('route_xyz')
    if rt:
        pa = min(rt, key=lambda r_: abs(r_[1] - 3.5))
        shot('inside_A_looking_out', (pa[0], pa[1], pa[2] + 1.15), (pa[0], pa[1] - 6.0, pa[2] + 1.2), 20)
        pb = min(rt, key=lambda r_: abs(r_[1] - (Yo - 3.5)))
        shot('inside_B_looking_out', (pb[0], pb[1], pb[2] + 1.15), (pb[0], pb[1] + 6.0, pb[2] + 1.2), 20)
        pm_ = min(rt, key=lambda r_: abs(r_[1] - (Yo / 2)))
        shot('inside_mid_along', (pm_[0], pm_[1] - 2.0, pm_[2] + 1.15), (pm_[0], pm_[1] + 4.0, pm_[2] + 1.2), 20)
        # 30-50 cm at the opening: the wall to the left and the floor, 2 m inside the opening
        po_ = min(rt, key=lambda r_: abs(r_[1] - (Yo - 2.0)))
        org = Vector((po_[0], po_[1], po_[2] + 1.3))
        hl = tree.ray_cast(org, Vector((-1.0, 0.0, 0.0)), 8.0)
        if hl[0] is not None:
            shot('lip_wall_close', hl[0] + Vector((0.45, 0.0, 0.0)), hl[0], 24, proxies=False)
        hr = tree.ray_cast(org, Vector((1.0, 0.0, 0.0)), 8.0)
        if hr[0] is not None:
            shot('lip_wall_close_R', hr[0] + Vector((-0.45, 0.0, 0.0)), hr[0], 24, proxies=False)
        shot('lip_floor_close', (po_[0], po_[1] - 0.45, po_[2] + 0.4), (po_[0], po_[1] + 0.6, po_[2]), 24, proxies=False)
        hc = tree.ray_cast(Vector((po_[0], po_[1], po_[2] + 0.5)), Vector((0, 0, 1)), 12.0)
        if hc[0] is not None:
            shot('lip_ceiling_close', hc[0] + Vector((0.0, -0.1, -0.45)), hc[0] + Vector((0.0, 0.6, 0.0)), 24, proxies=False)
    log('renders done', name)


if E('MOUTH_MODE', 'mouth') == 'surface':
    from mathutils import Matrix
    build_surface(int(WHICH) if WHICH.isdigit() else 1)
    log('DONE surface')
    sys.exit(0)

if E('MOUTH_MODE', 'mouth') == 'link':
    from mathutils import Matrix
    build_link(int(WHICH) if WHICH.isdigit() else 7)
    log('DONE link')
    sys.exit(0)

if WHICH == 'all':
    ids = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
elif WHICH == 'new':
    ids = [6, 7, 8, 9, 10]
elif WHICH == 'grid':
    ids = [2, 6, 7, 8, 9]          # the grid-ready replacements of 2026-12-19
else:
    ids = [int(x) for x in WHICH.split(',')]
reports = []
for i in ids:
    reports.append(build(i))
log('DONE', [r['name'] + ':' + str(r.get('path_exists')) for r in reports])
