"""Dirt walls, refinement: how a wall collapses. Works on the distance field of the finished intact piece.

  _BreachedA   stands at its left end and has come down towards its right end
  _BreachedB   the other way round
  _Rubble      down from end to end

Neighbours overlap by half a metre, so the end of a standing neighbour reaches `cover` into a piece. The standing end of
a breached piece keeps its full height over that length (it hides the neighbour's end) and only then breaks down, in
ragged blocks. A + B side by side are one gap with sloping sides; the game script sees to it that a low end never stands
next to an intact wall. Between the slopes lies a heap of broken earth, low and flat enough to walk over.
The clods are the wall's own earth; no stones are modelled in (they are prefabs).
"""
import numpy as np

import refine_common as rc

HEAP = {"_BreachedA": 0.46, "_BreachedB": 0.46, "_Rubble": 0.40}      # m, crest of the heap
YMAX = 1.75


def blocks(u, v, size, seed):
    """Broken faces: every cell of an irregular pattern has its own depth and its own tilt, about -1..1."""
    rng = np.random.default_rng(seed)
    n = 64
    jit, depth, tilt = rng.uniform(0.1, 0.9, (n, n, 2)), rng.uniform(-0.7, 0.7, (n, n)), rng.normal(0, 0.8, (n, n, 2))
    a, b = u / size, v / size
    i, j = np.floor(a).astype(int), np.floor(b).astype(int)
    best, out = np.full(a.shape, 1e9), np.zeros(a.shape)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            p, q = (i + di) % n, (j + dj) % n
            du, dv = a - (i + di + jit[p, q, 0]), b - (j + dj + jit[p, q, 1])
            d = du * du + dv * dv
            hit = d < best
            best = np.where(hit, d, best)
            out = np.where(hit, depth[p, q] + tilt[p, q, 0] * du + tilt[p, q, 1] * dv, out)
    return np.clip(out, -1.2, 1.2)


def foot_of(body, inset):
    """Where the slope of a standing end reaches the ground, from that end. The game script plans gaps with it."""
    cover = 2 * inset
    return min(cover + float(np.clip(body - 1.40, 0.55, 0.70)), body - 0.10)


def edge(g, body, cover, seed):
    """How far the standing end reaches into the piece, over y, z."""
    y, z = np.meshgrid(g.y, g.z, indexing="ij")
    foot = foot_of(body, cover / 2)
    t = np.clip((z - 0.35) / 1.95, 0, 1)
    e = cover + 0.03 + (foot - cover) * (1 - t) ** 1.5
    room = np.clip((foot - cover) / 0.5, 0.35, 1.0)          # a short piece has room for small steps only
    rough = 0.17 * blocks(y, z + 0.13 * y, 0.31, seed) + 0.07 * blocks(y + 5, z, 0.12, seed + 1) \
        + 0.05 * rc.noise(np.stack([y.ravel() * 2.2, z.ravel() * 1.4, np.full(y.size, seed % 17 + 0.3)], 1)).reshape(y.shape)
    e = e + room * rough * (0.35 + 0.65 * rc.smooth((2.45 - z) / 0.5))
    # dried mud does not stand out as shelves: what is higher up may overhang by a few centimetres only
    above = np.maximum.accumulate(e[:, ::-1], axis=1)[:, ::-1]
    e = np.maximum(e, above - 0.035)
    for _ in range(2):                                       # and its edges crumble
        e = rc.box(e, 2)
    return np.maximum(e, cover - 0.02 + 0.10 * rc.smooth((0.5 - z) / 0.3)), foot


def heap(g, body, state, left, right, seed):
    """Height of the heap over x, y. left/right: x of the foot of a standing end, or None where the wall is down."""
    x, y = np.meshgrid(g.x, g.y, indexing="ij")
    flat = lambda f, k: rc.noise(np.stack([x.ravel() * f, y.ravel() * f, np.full(x.size, seed % 23 + k)], 1)).reshape(x.shape)
    lean = {"_BreachedA": -0.16, "_BreachedB": 0.16}.get(state, 0.0)   # it fell more to one side
    out = np.abs(y - lean - 0.10 * flat(0.8, 0.5)) / 1.50
    cross = np.clip(1 - out, 0, 1) ** 0.85
    along = np.ones_like(x)
    lo = left - 0.55 if left is not None else -0.12
    hi = right + 0.55 if right is not None else body + 0.12
    along *= rc.smooth((x - lo) / 0.55 if left is not None else (x - lo + 0.10) / 0.3)
    along *= rc.smooth((hi - x) / 0.55 if right is not None else (hi + 0.10 - x) / 0.3)
    h = HEAP[state] * cross * along
    for foot in (left, right):                               # more has come down at the foot of the slope
        if foot is not None:
            h = h + 0.15 * np.exp(-((x - foot) / 0.28) ** 2) * cross
    return h * (1 + 0.22 * flat(1.9, 3.7)) + 0.030 * flat(5.0, 7.1) + 0.014 * flat(13.0, 9.3) - 0.12 * (1 - rc.smooth(cross * along / 0.12))


def clods(a, g, h, spans, seed):
    """Lumps of broken earth lying in the heap; large ones away from the middle, where people walk."""
    rng = np.random.default_rng(seed)
    x0, x1 = spans
    count = int(150 * (x1 - x0))
    done = 0
    for _ in range(count * 3):
        if done >= count:
            break
        x, y = rng.uniform(x0, x1), rng.normal(0, 0.62)
        i, j = int(round(x / rc.H)) - g.i0, int(round(y / rc.H)) - g.j0
        if not (0 < i < g.shape[0] - 1 and 0 < j < g.shape[1] - 1) or h[i, j] < 0.02:
            continue
        r = 0.028 * (1 - rng.random()) ** -0.62               # many small, few large
        r = min(r, 0.17 if x < x0 + 0.35 or abs(y) > 0.75 else 0.095)
        c = np.array([x, y, h[i, j] - r * rng.uniform(0.25, 0.75)])
        size = np.array([1.0, rng.uniform(0.65, 1.0), rng.uniform(0.5, 0.85)])
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        n = rng.normal(size=(11, 3))
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        d = rng.uniform(0.62, 1.0, 11) * r
        m = int(np.ceil(r * 1.35 / rc.H)) + 2
        k = int(round(c[2] / rc.H)) - g.k0
        box = tuple(slice(max(0, v - m), min(s, v + m + 1)) for v, s in zip((i, j, k), g.shape))
        gx, gy, gz = np.meshgrid(g.x[box[0]] - c[0], g.y[box[1]] - c[1], g.z[box[2]] - c[2], indexing="ij")
        p = np.stack([gx, gy, gz], -1) @ q / size
        s = (np.maximum.reduce([p @ n[f] - d[f] for f in range(11)]) * size.min()).astype(np.float32)
        s = np.maximum(s, np.linalg.norm(p, axis=-1).astype(np.float32) * size.min() - 0.93 * r * size.min())
        # a soft union: earth settles around a lump
        b = a[box]
        w = np.clip(0.5 + 0.5 * (b - s) / 0.02, 0, 1)
        a[box] = b * (1 - w) + s * w - 0.02 * w * (1 - w)
        done += 1
    return done


def collapse(a, g, body, inset, state, seed):
    """Take the wall `a` (changed in place) down. Returns the number of clods and where the old wall still stands."""
    cover = 2 * inset
    left = right = None
    keep = np.full(a.shape, np.float32(1.0))
    x = g.x[:, None, None]
    if state == "_BreachedA":
        e, left = edge(g, body, cover, seed)
        keep = np.minimum(keep, ((x - e[None]) * 0.75).astype(np.float32))
    if state == "_BreachedB":
        e, r = edge(g, body, cover, seed + 40)
        right = body - r
        keep = np.minimum(keep, ((body - x - e[None]) * 0.75).astype(np.float32))
    standing = keep < -0.004                                 # the stump of a fallen part shows no old face
    gx, gy = np.meshgrid(g.x, g.y, indexing="ij")
    sill = 0.20 + 0.10 * blocks(gx, gy, 0.27, seed + 7) + 0.05 * rc.noise(np.stack([gx.ravel() * 3, gy.ravel() * 3, np.full(gx.size, 4.4)], 1)).reshape(gx.shape)
    keep = np.minimum(keep, ((g.z[None, None] - sill[..., None]) * 0.8).astype(np.float32))
    near = np.nonzero(np.abs(keep) < 0.05)                   # the grain of a fresh break
    p = np.stack([g.x[near[0]], g.y[near[1]], g.z[near[2]]], 1)
    near_wall = np.abs(p[:, 1]) < 0.9
    near = tuple(n[near_wall] for n in near)
    p = p[near_wall]
    keep[near] += (0.014 * rc.noise(p * 9 + seed % 13) + 0.007 * rc.noise(p * 24 + 5)).astype(np.float32)
    np.maximum(a, keep, out=a)
    del keep
    h = heap(g, body, state, left, right, seed)
    top = ((g.z[None, None] - h[..., None]) * 0.85).astype(np.float32)
    base = (-0.30 - g.z)[None, None].astype(np.float32)
    rim = np.maximum(np.maximum(np.abs(g.y) - (YMAX - 0.06), 0)[None, :, None] * 1.0, 0).astype(np.float32)
    top = np.maximum(np.maximum(top, base), np.where(h[..., None] < -0.05, 0.02, -1).astype(np.float32)) + rim
    np.minimum(a, top, out=a)
    span = ((left - 0.3) if left is not None else 0.0, (right + 0.3) if right is not None else body)
    standing &= g.z[None, None] > h[..., None] + 0.012       # under the heap there is no old face to be seen
    return clods(a, g, h, span, seed + 3), standing
