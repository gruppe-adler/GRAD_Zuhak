"""Dirt walls: make neighbouring pieces run into each other without a visible seam.

The wall generator overlaps pieces by JOINT (0.3 m). Left alone, every piece ends in its own way (crown height, rounded
corner, thickness, plate pattern, normal detail), so every joint is a step. Two measures, both only near the ends:

* fix_geometry: bring the crown up to the common height and pull the faces in a little, so the two surfaces cross in a
  shallow soft line in the middle of the overlap instead of one standing proud of the other.
* canonical_*: the mask, dirt and normals fade into ONE pattern that depends only on the distance to the end, so both
  pieces show the same thing at the joint (mirrored about the middle of the overlap).
"""
import numpy as np

JOINT = 0.3
FADE_MAP = 0.75          # m over which the maps fade into the shared end pattern
FADE_TOP = 0.55          # m over which the crown is brought to the common height
FADE_FACE = 0.40         # m over which the faces are pulled in
PULL = 0.07              # fraction of the half thickness the faces are pulled in at the very end


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


ROUND_RADIUS = 0.45    # m over which a cut end is drawn in to a rounded bullnose
ROUND_FLOOR = 0.30     # fraction of the thickness left at the very end
ROUND_DIP = 0.08       # m the crown drops at the very end


def round_end(me, end_x, direction, radius=ROUND_RADIUS):
    """Round a cut end of a wall: in plan a quarter circle, and the crown dips a little, so the end can run into a
    neighbour or stand at a corner without showing a flat cut. `end_x` is where the end is, `direction` +1 when the
    wall lies on the +X side of it (a left end), -1 when it lies on the -X side (a right end)."""
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    t = np.clip((co[:, 0] - end_x) * direction / radius, 0.0, 1.0)
    p = np.sqrt(1.0 - (1.0 - t) ** 2)
    co[:, 1] *= ROUND_FLOOR + (1.0 - ROUND_FLOOR) * p
    up = smooth((co[:, 2] - 1.5) / 1.0)
    co[:, 2] -= ROUND_DIP * (1.0 - p) * up
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def end_distance(x, start, end):
    """Distance to the nearer end of the wall body."""
    return np.minimum(x - start, end - x)


def weight(d, fade):
    """1 at the end, 0 from `fade` metres in."""
    return 1.0 - smooth(d / fade)


def fix_geometry(me, start, end, height):
    """Level the crown at both ends to the common height and pull the faces in slightly."""
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y, z = co[:, 0].copy(), co[:, 1], co[:, 2]
    d = end_distance(x, start, end)

    # the crown: the 95th percentile of the upper skin per 5 cm slice
    edges = np.arange(start - 0.3, end + 0.31, 0.05)
    which = np.clip(np.digitize(x, edges) - 1, 0, len(edges) - 2)
    top = np.full(len(edges) - 1, np.nan)
    for i in range(len(top)):
        zs = z[(which == i) & (z > 1.8)]
        if len(zs) > 20:
            top[i] = np.percentile(zs, 95)
    inner = top[(edges[:-1] > start + FADE_TOP) & (edges[:-1] < end - FADE_TOP)]
    crown = float(np.nanmedian(inner)) if np.isfinite(inner).any() else height
    centres = (edges[:-1] + edges[1:]) / 2
    ok = np.isfinite(top)
    if ok.sum() > 3:                                    # a heap of rubble has no crown to level
        local = np.interp(x, centres[ok], top[ok])
        ratio = np.clip(crown / local, 0.90, 1.14)
        up = smooth((z - 1.0) / 1.4)                    # only the upper part moves
        co[:, 2] = z * (1.0 + (ratio - 1.0) * weight(d, FADE_TOP) * up)

    # the faces: pulled towards the middle plane, less the lower they are (the footing stays put)
    pull = PULL * weight(d, FADE_FACE) * smooth(z / 0.8)
    co[:, 1] = y * (1.0 - pull)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    return crown


# ---- the shared pattern of the end zone (a function of distance to the end, y and z only)

def _noise(points, offset):
    from mathutils import Vector, noise
    out = np.empty(len(points), np.float32)
    for i, p in enumerate(points):
        v = Vector(p) + offset
        out[i] = noise.noise(v * 0.9) + 0.3 * noise.noise(v * 3.0) + 0.12 * noise.noise(v * 11.0)
    return out


_THRESHOLD = {}


def canonical_plates(d, y, z, share=0.35):
    """The plate pattern of the end zone: ragged patches, the same share of the face as in the rest of the wall."""
    from mathutils import Vector
    offset = Vector((11.0, 7.0, 3.0))
    if "plates" not in _THRESHOLD:
        rng = np.random.default_rng(5)
        sample = np.stack([rng.uniform(0, FADE_MAP, 6000), rng.uniform(-0.45, 0.45, 6000), rng.uniform(0, 2.6, 6000)], 1)
        _THRESHOLD["plates"] = float(np.quantile(_noise(sample, offset), 1 - share))
    pts = np.stack([d, y, z], 1)
    n = _noise(pts, offset)
    return np.clip((n - _THRESHOLD["plates"]) / 0.05 + 0.5, 0, 1)


def canonical_dirt(z, profile_z, profile):
    """Dirt at the end: the usual amount for that height."""
    return np.interp(z, profile_z, profile)
