"""Dirt walls, damage states: the surface damage of the `_Cracked` state as a field over space.

The field only depends on position and surface direction, so the same function can be applied to the game mesh and to
the high-resolution mesh that the normal map is baked from: the cracks then show up in the NMO as well.

  plan(...)      random layout of one piece (where the dent, the long crack, the spalls and the soot are)
  evaluate(...)  per vertex: depth of the damage (m, into the surface), spall weight, soot weight
"""
import numpy as np
from mathutils import Vector, noise


def smooth01(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def plan(rnd, xa, xb, plaster, height=2.6):
    """Layout for a piece whose damage may sit between x = xa and x = xb (already inside the end margins)."""
    s = 0.42 if plaster else 1.0                          # render is a thin skin: shallower everything
    span = xb - xa

    def px(f=None):
        return xa + span * (rnd.uniform(0.0, 1.0) if f is None else f)

    side = rnd.choice((-1, 1))                            # the face with the dent: -1 front (y < 0), +1 back
    dent = {"x": px(rnd.uniform(0.25, 0.75)), "z": rnd.uniform(0.95, 1.55), "side": side,
            "R": rnd.uniform(0.13, 0.18) * (0.8 if span < 1.2 else 1.0), "depth": 0.055 * s}
    rays = []
    for k in range(rnd.randint(4, 6)):                    # cracks that run out of the dent
        a = rnd.uniform(0, 6.2832)
        n, L = 7, rnd.uniform(0.30, 0.85) * (0.8 if span < 1.2 else 1.0)
        pts = []
        for i in range(n + 1):
            r = L * i / n
            a += rnd.uniform(-0.28, 0.28)
            pts.append((dent["x"] + r * np.cos(a), dent["z"] + r * np.sin(a)))
        rays.append({"pts": pts, "w0": rnd.uniform(0.011, 0.016) * (0.7 if plaster else 1), "depth": 0.032 * s})
    # one long crack from the crown downwards, with a slight sideways drift
    x0 = px(rnd.uniform(0.15, 0.85))
    pts, x, z = [], x0, height + 0.15
    drift = rnd.uniform(-0.10, 0.10)
    for i in range(16):
        pts.append((x, z))
        x += drift + rnd.uniform(-0.07, 0.07)
        z -= rnd.uniform(0.09, 0.14)
    long_crack = {"pts": pts, "w0": 0.021 * (0.6 if plaster else 1), "depth": 0.055 * s}
    spalls = []
    for k in range(rnd.randint(3, 4)):
        spalls.append({"x": px(), "z": rnd.uniform(0.55, 2.05), "rx": rnd.uniform(0.12, 0.26) * (0.7 if span < 1.2 else 1.0),
                       "rz": rnd.uniform(0.10, 0.22), "rot": rnd.uniform(0, 3.1416), "side": rnd.choice((-1, 1)),
                       "depth": rnd.uniform(0.022, 0.034) * (0.55 if plaster else 1)})
    soot = [{"x": dent["x"], "z": dent["z"] + 0.18, "rx": 0.30, "rz": 0.55, "side": dent["side"], "amount": 1.0},
            {"x": spalls[0]["x"], "z": spalls[0]["z"] + 0.1, "rx": 0.2, "rz": 0.3, "side": spalls[0]["side"], "amount": 0.6}]
    return {"dent": dent, "rays": rays, "long": long_crack, "spalls": spalls, "soot": soot, "scale": s,
            "off": (rnd.uniform(0, 40), rnd.uniform(0, 40), rnd.uniform(0, 40)), "plaster": plaster,
            "cell": (0.95, 0.95, 1.55)}


def _segment_distance(px_, pz_, a, b):
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    t = np.clip(((px_ - ax) * dx + (pz_ - az) * dz) / max(dx * dx + dz * dz, 1e-9), 0, 1)
    return np.hypot(px_ - (ax + t * dx), pz_ - (az + t * dz)), t


def _polyline(px_, pz_, pts, w0, depth, taper=True):
    """V-shaped groove along a polyline, narrowing and shallowing towards its end."""
    best = np.zeros(len(px_))
    n = len(pts) - 1
    for i in range(n):
        d, t = _segment_distance(px_, pz_, pts[i], pts[i + 1])
        along = (i + t) / n
        k = (1.0 - 0.75 * along) if taper else 1.0
        w = w0 * k
        c = np.where(d < w, np.clip(1.0 - d / w, 0, 1) ** 1.4, 0.0) * depth * k
        best = np.maximum(best, c)
    return best


def evaluate(P, N, plan_):
    """P, N: vertex positions and (smoothed) normals, arrays (n, 3). Returns depth, spall and soot, each (n,)."""
    n = len(P)
    pl = plan_
    s = pl["scale"]
    ox, oy, oz = pl["off"]
    off = Vector((ox, oy, oz))
    face_y = np.clip((np.abs(N[:, 1]) - 0.30) / 0.35, 0.0, 1.0)
    crown = np.clip((N[:, 2] - 0.55) / 0.30, 0.0, 1.0)
    face = np.maximum(face_y, crown)
    ground = np.clip((P[:, 2] - 0.03) / 0.25, 0.0, 1.0)
    act = face * ground
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    depth = np.zeros(n)

    # the web of cracks: edges of a stretched Voronoi pattern, some of them left out
    idx = np.nonzero(act > 0.01)[0]
    cx, cy, cz = pl["cell"]
    mean_cell = (cx * cy * cz) ** (1 / 3)
    web = np.zeros(n)
    for i in idx:
        p = Vector((float(x[i]), float(y[i]), float(z[i])))
        warp = Vector((noise.noise(p * 2.1 + off), noise.noise(p * 2.1 + off + Vector((5, 0, 0))),
                       noise.noise(p * 2.1 + off + Vector((0, 7, 0))))) * 0.2
        q = Vector((p.x / cx, p.y / cy, p.z / cz)) + warp
        d = noise.voronoi(q)[0]
        e = (d[1] - d[0]) * 0.5 * mean_cell
        w = (0.010 + 0.004 * noise.noise(p * 5.0 + off)) * (0.65 if pl["plaster"] else 1.0)
        if e >= w:
            continue
        gate = np.clip((noise.noise(p * 1.15 + off + Vector((9, 3, 1))) + 0.12) / 0.3, 0.0, 1.0)
        if gate <= 0:
            continue
        dmax = s * (0.016 + 0.019 * (0.5 + 0.5 * noise.noise(p * 3.0 + off + Vector((2, 8, 4)))))
        web[i] = (1.0 - e / w) ** 1.4 * gate * dmax
    depth = np.maximum(depth, web * act)

    px_, pz_ = x, z
    depth = np.maximum(depth, _polyline(px_, pz_, pl["long"]["pts"], pl["long"]["w0"], pl["long"]["depth"]) * act)
    for r in pl["rays"]:
        d = pl["dent"]
        facing = np.clip((N[:, 1] * d["side"] - 0.2) / 0.3, 0.0, 1.0)      # only on the face that was hit
        depth = np.maximum(depth, _polyline(px_, pz_, r["pts"], r["w0"], r["depth"]) * facing * ground)

    # the dent: a bowl, with a low rim of pushed-up earth
    d = pl["dent"]
    facing = np.clip((N[:, 1] * d["side"] - 0.2) / 0.3, 0.0, 1.0)
    rr = np.hypot(x - d["x"], z - d["z"]) / d["R"]
    bowl = np.where(rr < 1.0, np.clip(1.0 - rr ** 2, 0, 1) ** 1.4, 0.0) * d["depth"]
    rim = np.where((rr >= 1.0) & (rr < 1.6), np.sin((rr - 1.0) / 0.6 * np.pi), 0.0) * 0.010 * s
    depth = depth + (bowl - rim) * facing * ground

    # spalls: the skin has come off in ragged patches, with a steep rim
    spall = np.zeros(n)
    for sp in pl["spalls"]:
        facing = np.clip((N[:, 1] * sp["side"] - 0.2) / 0.3, 0.0, 1.0)
        c, sn = np.cos(sp["rot"]), np.sin(sp["rot"])
        dx, dz = x - sp["x"], z - sp["z"]
        u, v = (dx * c + dz * sn) / sp["rx"], (-dx * sn + dz * c) / sp["rz"]
        rr = np.hypot(u, v)
        near = np.nonzero((rr < 1.5) & (facing > 0.01))[0]
        edge = np.zeros(n)
        for i in near:
            p = Vector((float(x[i]), float(y[i]), float(z[i])))
            edge[i] = 0.24 * noise.noise(p * 7.0 + off) + 0.10 * noise.noise(p * 19.0 + off)
        w = smooth01((1.0 - (rr + edge)) / 0.18)
        spall = np.maximum(spall, w * facing * ground)
        depth = depth + w * sp["depth"] * facing * ground * smooth01(np.clip(1.15 - rr, 0, 1) * 1.6)

    soot = np.zeros(n)
    for so in pl["soot"]:
        facing = np.clip((N[:, 1] * so["side"] - 0.1) / 0.4, 0.0, 1.0)
        r2 = ((x - so["x"]) / so["rx"]) ** 2 + ((z - so["z"]) / so["rz"]) ** 2
        near = np.nonzero((r2 < 4.0) & (facing > 0.01))[0]
        wob = np.zeros(n)
        for i in near:
            p = Vector((float(x[i]), float(y[i]), float(z[i])))
            wob[i] = 0.35 * noise.noise(p * 4.0 + off) + 0.15 * noise.noise(p * 11.0 + off)
        soot = np.maximum(soot, np.exp(-r2 * (1.0 + wob)) * so["amount"] * facing)
    return np.minimum(depth, 0.058 * s), spall, np.clip(soot, 0, 1)
