"""Which surface is what, plus the numpy noise functions used by sculpt and paint.

zone_weights returns (n, 3): mud wall, sandstone, earth. Taken from the Gemini
views: mud architecture sits above a base line that differs front and rear, the
west end and the western rear flank are tan sandstone, the rest is red earth.
"""
import numpy as np


def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.uint32) * np.uint32(374761393) + iy.astype(np.uint32) * np.uint32(668265263)
         + iz.astype(np.uint32) * np.uint32(2147483647) + np.uint32((seed * 2246822519) & 0xFFFFFFFF))
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h ^= h >> np.uint32(16)
    return (h & np.uint32(0xFFFFFF)).astype(np.float32) / float(0xFFFFFF)


def value_noise(p, seed=0):
    p = np.asarray(p, np.float32)
    i = np.floor(p).astype(np.int32)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = ((f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1])
                     * (f[:, 2] if dz else 1 - f[:, 2]))
                out = out + w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out


def fbm(p, octaves, seed=0):
    total, amp, norm = 0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * value_noise(p * (2.03 ** o), seed + o * 17)
        norm += amp
        amp *= 0.5
    return total / norm


def worley(p, seed=0):
    """Distance to the nearest jittered cell point and that cell's random number."""
    p = np.asarray(p, np.float32)
    i = np.floor(p).astype(np.int32)
    best = np.full(len(p), 9.0, np.float32)
    pick = np.zeros(len(p), np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz
                px = cx + _hash(cx, cy, cz, seed) - p[:, 0]
                py = cy + _hash(cx, cy, cz, seed + 1) - p[:, 1]
                pz = cz + _hash(cx, cy, cz, seed + 2) - p[:, 2]
                d = px * px + py * py + pz * pz
                closer = d < best
                best = np.where(closer, d, best)
                pick = np.where(closer, _hash(cx, cy, cz, seed + 3), pick)
    return np.sqrt(best), pick


def _step(edge0, edge1, v):
    t = np.clip((v - edge0) / (edge1 - edge0), 0, 1)
    return t * t * (3 - 2 * t)


# height (m) above which a steep surface is built mud, as (x, z) polylines
FRONT_BASE = [(-56, 15), (-47, 14), (-43, 11.2), (-12, 10.6), (-8, 8.6), (14, 8.2), (28, 7.0), (40, 5.4), (46, 3.8), (56, 3.6)]
REAR_BASE = [(-56, 15), (-47, 13), (-42, 12.2), (-10, 11.0), (-6, 9.0), (18, 8.6), (30, 8.4), (33, 5.0), (56, 4.6)]


def zone_weights(p, n):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    jitter = (fbm(p * 0.45, 3, 201) - 0.5) * 3.2 + (fbm(p * 1.8, 2, 203) - 0.5) * 0.9
    rear = _step(-2.5, 2.5, y)
    base = (np.interp(x, *zip(*FRONT_BASE)) * (1 - rear) + np.interp(x, *zip(*REAR_BASE)) * rear)
    above = _step(-0.35, 0.35, z - (base + jitter * 0.7))
    steep = 1 - _step(0.62, 0.84, n[:, 2] + (value_noise(p * 1.3, 202) - 0.5) * 0.25)
    # wall heads stay mud although they face up
    high = _step(3.2, 4.2, z - base)
    mud = above * np.maximum(steep, high * 0.85)

    west_end = 1 - _step(-47.5, -44.5, x + jitter)
    rear_flank = (1 - _step(-10.5, -7.0, x + jitter)) * _step(0.5, 3.0, y + jitter)
    rock = np.clip(np.maximum(west_end, rear_flank), 0, 1) * (1 - above)
    # outcrops stay rock on their steep faces, ledges collect earth
    rock *= 1 - 0.75 * _step(0.8, 0.93, n[:, 2])

    ground = np.clip(1 - mud - rock, 0, 1)
    return np.stack([mud, rock, ground], 1).astype(np.float32)
