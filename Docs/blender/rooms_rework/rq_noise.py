"""Vectorised noise and carving marks for the clay of the TT rooms (numpy only; exec'd / imported by rq_build.py).
All functions take points P (n, 3) in metres. Heights are metres, positive = towards the room's air, negative = into the earth."""
import os
from concurrent.futures import ThreadPoolExecutor
import numpy as np

_M = np.uint32


def hash3(i, j, k, seed):
    h = (i.astype(np.int64).astype(_M) * _M(0x8da6b343)) ^ (j.astype(np.int64).astype(_M) * _M(0xd8163841)) \
        ^ (k.astype(np.int64).astype(_M) * _M(0xcb1ab31f)) ^ _M((seed * 0x9E3779B1) & 0xffffffff)
    h ^= h >> _M(15); h = h * _M(0x2c1b3c6d); h ^= h >> _M(12); h = h * _M(0x297a2d39); h ^= h >> _M(15)
    return h


def u01(h, k=0):
    h = h ^ _M((k * 0x5bd1e995 + 0x1b873593) & 0xffffffff)
    h = h * _M(0xcc9e2d51); h ^= h >> _M(13); h = h * _M(0x85ebca6b); h ^= h >> _M(16)
    return (h & _M(0xffffff)).astype(np.float32) / 16777216.0


CH = 60000
_POOL = ThreadPoolExecutor(int(os.environ.get('RQ_THREADS', '8')))


def _chunks(fn):
    """runs fn on slices of the points, several at once (numpy lets go of the interpreter lock)"""
    def wrap(P, *a, **k):
        n = len(P)
        if n <= CH:
            return fn(P, *a, **k)

        def cut(x, s):
            return x[s:s + CH] if isinstance(x, np.ndarray) and x.shape[:1] == (n,) else x
        out = list(_POOL.map(lambda s: fn(P[s:s + CH], *[cut(x, s) for x in a], **{q: cut(v, s) for q, v in k.items()}), range(0, n, CH)))
        if isinstance(out[0], tuple):
            return tuple(np.concatenate(c) for c in zip(*out))
        return np.concatenate(out)
    return wrap


@_chunks
def gn(P, f, seed):
    """gradient noise, about -1..1 (rms ~0.3)"""
    Q = P * np.float32(f) + np.float32(seed * 0.731)
    I = np.floor(Q)
    F = (Q - I).astype(np.float32)
    I = I.astype(np.int64)
    W = F * F * F * (F * (F * 6 - 15) + 10)
    out = np.zeros(len(P), np.float32)
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = hash3(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
                g = np.stack([u01(h, 1), u01(h, 2), u01(h, 3)], 1) * 2 - 1
                d = (F - np.array([dx, dy, dz], np.float32))
                w = (W[:, 0] if dx else 1 - W[:, 0]) * (W[:, 1] if dy else 1 - W[:, 1]) * (W[:, 2] if dz else 1 - W[:, 2])
                out += w * (g * d).sum(1)
    return out * 1.35


def fbm(P, f, seed, octaves=3, gain=0.5):
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = s + a * gn(P, f * 2.03 ** o, seed + 17 * o)
        t += a
        a *= gain
    return s / t


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


@_chunks
def cells(P, f, seed, jitter=0.95):
    """Voronoi: F1, F2 (in cells) and the nearest cell's hash"""
    Q = P * np.float32(f) + np.float32(seed * 1.37)
    I = np.floor(Q).astype(np.int64)
    F = (Q - I).astype(np.float32)
    f1 = np.full(len(P), 9.0, np.float32); f2 = f1.copy(); hid = np.zeros(len(P), _M)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                h = hash3(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
                c = np.stack([u01(h, 1), u01(h, 2), u01(h, 3)], 1) * jitter + (1 - jitter) / 2
                d = np.sqrt(((c + np.array([dx, dy, dz], np.float32) - F) ** 2).sum(1))
                m = d < f1
                f2 = np.where(m, f1, np.minimum(f2, d))
                hid = np.where(m, h, hid)
                f1 = np.where(m, d, f1)
    return f1, f2, hid


@_chunks
def adze(P, NR, ang, f, seed, chance, L, W, depth, end=0.12, jit=0.35, thick=0.6):
    """overlapping blade marks (pick, adze, mattock): each a flat-bottomed scoop that runs in shallow, gets deeper along the stroke
    and ends in a short broken step. The deepest mark wins, so neighbours meet in crisp irregular ridges, not in a pattern.
    P points, NR normals, ang stroke direction (rad from horizontal, per point), f feature points per metre, L / W half length and
    half width, depth in metres (all varied per mark)"""
    t = np.stack([-NR[:, 1], NR[:, 0], np.zeros(len(P), np.float32)], 1)
    ln = np.linalg.norm(t, axis=1)
    flat = ln < 0.35
    t[flat] = (1, 0, 0)
    t -= NR * (t * NR).sum(1)[:, None]
    t /= np.maximum(np.linalg.norm(t, axis=1), 1e-6)[:, None]
    b = np.cross(NR, t)
    Q = P * np.float32(f) + np.float32(seed * 0.913)
    I = np.floor(Q).astype(np.int64)
    F = (Q - I).astype(np.float32)
    h_ = np.zeros(len(P), np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                h = hash3(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
                on = u01(h, 9) < chance
                if not on.any():
                    continue
                c = np.stack([u01(h, 1), u01(h, 2), u01(h, 3)], 1) + np.array([dx, dy, dz], np.float32)
                rel = (F - c) / np.float32(f)
                a = ang + jit * (u01(h, 4) * 2 - 1) * 1.6
                ca, sa = np.cos(a), np.sin(a)
                rt, rb, rn = (rel * t).sum(1), (rel * b).sum(1), (rel * NR).sum(1)
                k = 0.6 + 0.9 * u01(h, 5) ** 1.5
                s = (rt * ca + rb * sa) / (L * k)
                q = (-rt * sa + rb * ca) / (W * (0.7 + 0.7 * u01(h, 6)))
                q = q + 0.25 * (u01(h, 8) - 0.5) * s                       # the blade twists in the hand
                run = np.clip((s + 1) / (2 - end), 0, 1) ** 1.3 * (1 - ss(1 - end, 1.0, s))
                run = np.where((s > -1) & (s < 1), run, 0)
                across = np.clip(1 - np.abs(q) ** 3.5, 0, 1)
                fall = np.clip(1 - np.abs(rn) * f * thick, 0, 1)
                v = -depth * (0.45 + 0.95 * u01(h, 7)) * run * across * fall
                h_ = np.where(on, np.minimum(h_, v), h_)
    return h_


def cracks(P, f, seed, width, warp=0.35):
    """0..1 on crooked crack lines: the borders of warped Voronoi cells"""
    Q = P + (np.stack([gn(P, f * 1.7, seed + 3), gn(P, f * 1.7, seed + 5), gn(P, f * 1.7, seed + 7)], 1)
             + 0.45 * np.stack([gn(P, f * 6, seed + 13), gn(P, f * 6, seed + 15), gn(P, f * 6, seed + 19)], 1)) * np.float32(warp / f)
    f1, f2, hid = cells(Q, f, seed)
    return 1 - ss(0.0, width * f * 2, f2 - f1), hid
