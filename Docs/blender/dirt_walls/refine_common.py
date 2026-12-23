"""Dirt walls, refinement: numeric helpers (signed distance grids, noise, UV layout) for refine_walls.py."""
import heapq
import math

import numpy as np

H = 0.007                 # m, voxel of the distance grids (the source surfaces are 7 mm remeshes)
BAND = 0.10               # m, distances are exact up to here
ZLO, ZHI = -1.575, 2.835  # m, the grid in z is the same for every piece, so grids can be added
JOINT = 0.25              # m from the end of a piece to the plane where it meets the next one (half the 0.5 m overlap)
FADE = 0.24               # m from that plane over which a piece turns into itself (short: every joint looks the same there)
BEND = 0.50               # m over which thickness and crown height are brought together, without touching the relief
NOSE_FLOOR = 0.25         # fraction of the thickness left at the very end
NOSE_DIP = 0.10           # m the crown drops at the very end


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---- noise -----------------------------------------------------------------------------------------------------
_rng = np.random.default_rng(77)
_PERM = np.tile(_rng.permutation(256), 3)
_GRAD = _rng.normal(size=(256, 3))
_GRAD /= np.linalg.norm(_GRAD, axis=1, keepdims=True)


def noise(p):
    """Gradient noise of n x 3 points, about -1..1."""
    p = np.asarray(p, np.float64)
    i = np.floor(p).astype(np.int64)
    f = p - i
    u = f * f * f * (f * (f * 6 - 15) + 10)
    i &= 255
    out = np.zeros(len(p))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                g = _GRAD[_PERM[_PERM[_PERM[i[:, 0] + dx] + i[:, 1] + dy] + i[:, 2] + dz]]
                d = (g * (f - (dx, dy, dz))).sum(1)
                w = np.abs((1 - dx) - u[:, 0]) * np.abs((1 - dy) - u[:, 1]) * np.abs((1 - dz) - u[:, 2])
                out += w * d
    return out * 1.6


# ---- the joint --------------------------------------------------------------------------------------------------
class Joints:
    """The two planes in which a piece of length `body` meets its neighbours, and how much of it is joint surface."""

    def __init__(self, body, inset):
        self.body, self.inset = body, inset
        self.left, self.right = inset, body - inset
        self.fade = min(FADE, 0.48 * (self.right - self.left))
        self.flat = 0.15 * self.fade
        self.bend = min(BEND, 0.48 * (self.right - self.left))

    def side(self, x):
        return np.where(x < self.body / 2, -1, 1)

    def s(self, x):
        """Signed distance from the nearer joint plane along +X."""
        return np.where(x < self.body / 2, x - self.left, x - self.right)

    def outward(self, x):
        return np.where(x < self.body / 2, self.left - x, x - self.right)

    def canonical(self, x, y, z):
        """Position on the shared joint surface: its back is its front turned round, so walls fit either way round."""
        s = self.s(x)
        back = y > 0
        return np.where(back, -s, s), np.where(back, -y, y), z

    def weight(self, x, y, z):
        """1 where the piece is joint surface, 0 where it is itself; the border is ragged, not a straight line."""
        inward = -self.outward(x)
        out = (inward <= self.flat).astype(np.float64)
        band = (inward > self.flat) & (inward < self.fade * 1.6)
        if band.any():
            out[band] = self._ragged(x[band], y[band], z[band], inward[band])
        return out

    def _ragged(self, x, y, z, inward):
        n = noise(np.stack([np.where(y > 0, 3.7, 0.0) + self.side(x) * 5.1, z * 2.3, inward * 1.5], 1)) \
            + 0.5 * noise(np.stack([np.where(y > 0, 8.7, 0.0) + self.side(x) * 2.1, z * 8.0, inward * 5.0], 1))
        t = (inward - self.flat) / (self.fade - self.flat)
        t = t + 0.45 * n * np.clip(t, 0, 1) * np.clip(1 - t, 0, 1) * 4
        return 1.0 - smooth(t)


# ---- distance grids ---------------------------------------------------------------------------------------------
class Grid:
    def __init__(self, x0, x1, ymax):
        self.i0, self.j0, self.k0 = math.floor(x0 / H), -math.ceil(ymax / H), math.floor(ZLO / H)
        self.shape = (math.ceil(x1 / H) - self.i0 + 1, 2 * -self.j0 + 1, math.ceil(ZHI / H) - self.k0 + 1)
        self.x = (np.arange(self.shape[0]) + self.i0) * H
        self.y = (np.arange(self.shape[1]) + self.j0) * H
        self.z = (np.arange(self.shape[2]) + self.k0) * H


def to_sdf(points, tris, grid):
    import openvdb as vdb
    ls = vdb.FloatGrid.createLevelSetFromPolygons(
        points=np.ascontiguousarray(points, np.float32), triangles=np.ascontiguousarray(tris, np.uint32),
        transform=vdb.createLinearTransform(voxelSize=H), halfWidth=BAND / H)
    a = np.empty(grid.shape, np.float32)
    ls.copyToArray(a, ijk=(grid.i0, grid.j0, grid.k0))
    assert (a < 0).any(), "nothing solid"
    return a


def to_mesh(a, grid):
    import openvdb as vdb
    # solid cut off by the border of the grid would leave it open
    for face in (a[0], a[-1], a[:, 0], a[:, -1], a[:, :, 0], a[:, :, -1]):
        np.maximum(face, H, out=face)
    g = vdb.FloatGrid(BAND)
    g.gridClass = vdb.GridClass.LEVEL_SET
    g.transform = vdb.createLinearTransform(voxelSize=H)
    g.copyFromArray(a, ijk=(grid.i0, grid.j0, grid.k0), tolerance=0.0)
    p, t, q = g.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    tri = np.concatenate([t.reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).astype(np.int64)
    return p.astype(np.float64), tri


def components(n, tri):
    """Label of the connected part of every vertex."""
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]]])
    lab = np.arange(n)
    while True:
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, lab[e[:, 0]], m)
        np.minimum.at(new, lab[e[:, 1]], m)
        new = new[new]
        while True:
            nn = new[new]
            if (nn == new).all():
                break
            new = nn
        if (new == lab).all():
            return lab
        lab = new


def clean_parts(p, tri):
    """Outward faces, without crumbs under 3 cm and without closed air pockets inside the wall."""
    v = np.einsum("ij,ij->i", p[tri[:, 0]], np.cross(p[tri[:, 1]], p[tri[:, 2]])) / 6
    lab = components(len(p), tri)[tri[:, 0]]
    vol = np.bincount(lab, v, len(p))
    if vol[np.argmax(np.abs(vol))] < 0:
        tri, vol = tri[:, ::-1], -vol
    low = np.full(len(p), np.inf)
    np.minimum.at(low, lab, p[tri].min(1)[:, 2])
    main = lab == np.argmax(vol)
    tri = tri[(vol[lab] > 0.6e-5) & (main | (low[lab] < 0.5))]      # nothing hangs in the air
    used = np.unique(tri)
    back = np.full(len(p), -1)
    back[used] = np.arange(len(used))
    return p[used], back[tri], int((vol != 0).sum() - (vol > 0.6e-5).sum())


def fair(p, tri, rounds=8):
    """The surface without its grain (Taubin smoothing: no shrinking). The grain is in the normal map; left in the mesh
    it only turns into shards when the triangles get few."""
    e = np.sort(np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    e = np.unique(e[:, 0].astype(np.int64) * len(p) + e[:, 1])
    a, b = e // len(p), e % len(p)
    n = np.maximum(np.bincount(a, minlength=len(p)) + np.bincount(b, minlength=len(p)), 1)
    for _ in range(rounds):
        for step in (0.5, -0.53):
            mean = np.stack([np.bincount(a, p[b, k], len(p)) + np.bincount(b, p[a, k], len(p)) for k in range(3)], 1) / n[:, None]
            p = p + step * (mean - p)
    return p


def box(a, r):
    """Mean over (2r+1) cells along both axes of a 2D array."""
    for ax in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[ax] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax, dtype=np.float64)
        n = a.shape[ax]
        a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, np.arange(n), ax)) / (2 * r + 1)
    return a


def run(a, r, ax):
    """Mean over (2r+1) cells along one axis."""
    pad = [(0, 0), (0, 0)]
    pad[ax] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax, dtype=np.float64)
    n = a.shape[ax]
    return (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, np.arange(n), ax)) / (2 * r + 1)


def proud(a, grid):
    """Per side (front, back) over x, z: 1 around what stands out of the wall in a small spot (straw, stems, twigs)."""
    j = np.nonzero(np.abs(grid.y) < 0.72)[0]
    solid = a[:, j] < 0
    y = grid.y[j]
    out = []
    for s, order in ((-1, solid), (1, solid[:, ::-1])):
        some = order.any(1)
        first = np.argmax(order, 1)
        h = np.where(some, s * (y[first] if s < 0 else y[::-1][first]), 0.0)          # how far out the face is
        low = h
        for _ in range(3):                                   # the wall without its narrow peaks
            low = np.minimum(low, box(low, int(0.05 / H)))
        k = smooth((h - low - 0.012) / 0.012) * some
        out.append(smooth(box(k, 3) * 4) * smooth((grid.z - 0.5) / 0.1)[None])
    return out


def skin(a, grid):
    """Front and back face (y over x, z) and crown height (over x) of the wall in a grid, small relief smoothed away."""
    j = np.abs(grid.y) < 0.80
    solid = a[:, j] < 0
    y = grid.y[j]
    any_ = solid.any(1)
    front = np.where(any_, y[solid.argmax(1)], np.nan)
    back = np.where(any_, y[::-1][solid[:, ::-1].argmax(1)], np.nan)

    def fill(f):
        ok = np.isfinite(f)
        num, den = np.where(ok, f, 0.0), ok.astype(float)
        num, den = box(box(num, 12), 12), box(box(den, 12), 12)
        return np.where(den > 0.05, num / np.maximum(den, 1e-6), np.nan)

    top = np.where(any_.any(1), grid.z[any_.shape[1] - 1 - any_[:, ::-1].argmax(1)], np.nan)
    k = np.ones(21) / 21
    good = np.isfinite(top) & (top > 1.6)                    # the sill of a gateway is no crown
    top = np.interp(np.arange(len(top)), np.nonzero(good)[0], top[good])
    top = np.convolve(np.pad(top, 10, mode="edge"), k, "valid")
    return fill(front), fill(back), top


def bilinear(f, grid, x, z):
    i = np.clip((x / H) - grid.i0, 0, f.shape[0] - 1.001)
    k = np.clip((z / H) - grid.k0, 0, f.shape[1] - 1.001)
    a, b = i.astype(int), k.astype(int)
    u, w = i - a, k - b
    return (f[a, b] * (1 - u) + f[a + 1, b] * u) * (1 - w) + (f[a, b + 1] * (1 - u) + f[a + 1, b + 1] * u) * w


def round_nose(a, grid, joints, loose=None):
    """Past the joint plane a piece draws in (starting tangentially, so nothing shows at the plane itself) and
    disappears inside its neighbour; where there is no neighbour it is a worn, rounded end."""
    for i, x in enumerate(grid.x):
        t = float(joints.outward(np.array(x))) / joints.inset
        if t <= 0:
            continue
        p = NOSE_FLOOR + (1 - NOSE_FLOOR) * math.sqrt(max(0.0, 1 - min(t, 1.0) ** 2))
        jj = np.clip(grid.y / p / H - grid.j0, 0, grid.shape[1] - 1.001)
        up = smooth((grid.z - 1.5) / 1.0)
        kk = np.clip((grid.z + NOSE_DIP * (1 - p) * up) / H - grid.k0, 0, grid.shape[2] - 1.001)
        b, w = kk.astype(int), (kk % 1).astype(np.float32)
        s = a[i][:, b] * (1 - w) + a[i][:, b + 1] * w
        b, w = jj.astype(int), (jj % 1).astype(np.float32)[:, None]
        bent = (s[b] * (1 - w) + s[b + 1] * w) * p
        if loose is not None:                                # a heap of rubble is not drawn in with the wall
            bent += (a[i] - bent) * loose(x).astype(np.float32)[None]
        a[i] = bent


# ---- UV layout --------------------------------------------------------------------------------------------------
PERIOD = 2.0              # m: every layer that meets itself at a joint repeats after a whole fraction of this
U0, V0 = 0.30, 2.76       # atlas metres (from the left / from the top) of the point s = 0, z = 0 of every joint chart
CELL = 0.0125


def rasterise(tri_uv, cell):
    """Cells touched by triangles given in metres from their own lower left corner."""
    w, h = np.ceil(tri_uv.reshape(-1, 2).max(0) / cell).astype(int) + 1
    m = np.zeros((w, h), bool)
    for t in tri_uv:
        lo, hi = np.floor(t.min(0) / cell).astype(int), np.floor(t.max(0) / cell).astype(int)
        m[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1] = True       # triangles are a few cells big: their box is close enough
    g = np.zeros((w + 2, h + 2), bool)                   # one cell of margin all round
    for dx in (0, 1, 2):
        for dy in (0, 1, 2):
            g[dx:dx + w, dy:dy + h] |= m
    return g


def pack(charts, start, stop=16.0):
    """charts: list of {mask, fixed: None or (u, v from top) of its corner in metres modulo PERIOD}. Returns the atlas
    size in metres and per chart the corner (cells from the left, cells from the top)."""
    order = sorted(range(len(charts)), key=lambda i: (charts[i]["fixed"] is None, -max(charts[i]["mask"].shape)))
    size = start
    while size < stop:
        n = int(size / CELL)
        occ = np.zeros((n, n), bool)
        place, ok = {}, True
        for i in order:
            m = charts[i]["mask"]
            w, h = m.shape
            if w > n or h > n:
                ok = False
                break
            spot = None
            if charts[i]["fixed"] is not None:
                fu, fv = charts[i]["fixed"]
                step = round(PERIOD / CELL)
                for v in range(round(fv / CELL) % step, n - h + 1, step):
                    for u in range(round(fu / CELL) % step, n - w + 1, step):
                        if not (occ[u:u + w, v:v + h] & m).any():
                            spot = (u, v)
                            break
                    if spot:
                        break
            else:
                c = np.zeros((n + 1, n + 1), np.int32)
                np.cumsum(np.cumsum(occ, 0, dtype=np.int32), 1, out=c[1:, 1:])
                free = c[w:, h:] - c[:-w, h:] - c[w:, :-h] + c[:-w, :-h] == 0
                if free.any():
                    flat = int(np.argmax(free.T))
                    spot = (flat % free.shape[0], flat // free.shape[0])
            if spot is None:
                ok = False
                break
            occ[spot[0]:spot[0] + w, spot[1]:spot[1] + h] |= m
            place[i] = spot
        if ok:
            return n * CELL, place, float(occ.mean())
        size *= 1.03
    raise RuntimeError("charts do not fit")


def cheapest_cut(co, edges, cost, start, goal):
    """Vertices of the cheapest path over the mesh from any of `start` to any of `goal` (image quilting on a mesh)."""
    link = [[] for _ in co]
    for (a, b), c in zip(edges, cost):
        link[a].append((b, c))
        link[b].append((a, c))
    dist, prev = {v: 0.0 for v in start}, {}
    heap = [(0.0, v) for v in start]
    goal = set(goal)
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist[v]:
            continue
        if v in goal:
            path = [v]
            while v in prev:
                v = prev[v]
                path.append(v)
            return path
        for w, c in link[v]:
            if d + c < dist.get(w, 1e18):
                dist[w], prev[w] = d + c, v
                heapq.heappush(heap, (d + c, w))
    return []
