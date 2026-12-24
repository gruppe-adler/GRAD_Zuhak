"""The wall niches of the TT rooms with a level floor to put things on (rooms quality pass, 2026-12-24). exec'd by rq_build.py.
Definitions from tunnelkit_build_rooms.py / tunnelkit_build_rooms_skew.py: arched(...), r.niche(...), the prayer room's book shelves.
Only niches above the floor: bays, recesses and the mihrab are part of the room's form.
Each: point on the wall's design line, direction out of the room, width, floor height, height, depth, start of the search for the
wall's face (m along the direction), round (arched head) or not."""
_SK = {
    'TT_Room_Crossroads': ([(-1.1, -3.3), (1.9, -2.8), (3.5, -0.4), (2.2, 2.5), (-0.6, 3.1), (-2.9, 1.7), (-3.2, -1.2)],
                           [(4, 0.5, 0.5, 1.1, 0.55, 0.3), (5, 0.3), (1, 0.82)]),
    'TT_Room_Commander': ([(-2.6, -2.5), (1.4, -3.0), (3.0, -0.3), (2.5, 2.4), (0.4, 3.4), (-2.9, 1.2)],
                          [(3, 0.5, 0.9, 0.85, 0.75, 0.45), (4, 0.2), (4, 0.42)]),
    'TT_Room_Barracks': ([(-5.0, -1.9), (-1.2, -2.5), (2.2, -1.2), (4.6, 2.1), (2.2, 3.8), (0.5, 1.5), (-1.9, 0.7), (-4.7, 1.0)],
                         [(i, t, 0.34, 1.15, 0.36, 0.22) for i, t in ((6, 0.25), (6, 0.72), (4, 0.5), (1, 0.78))]),
    'TT_Room_Ambush': ([(-1.9, -3.4), (1.5, -3.2), (3.4, -0.6), (3.0, 2.3), (0.2, 3.6), (-2.6, 2.6), (-3.3, -0.5)],
                       [(5, 0.5, 0.8, 0.45, 0.65, 0.45), (2, 0.7)]),
    'TT_Room_Aid': ([(-2.3, -2.6), (1.0, -3.1), (3.1, -1.0), (2.6, 1.9), (0.0, 3.0), (-3.0, 2.0), (-3.5, -0.4)],
                    [(4, 0.52, 0.3, 1.1, 0.32, 0.25, 0.4), (2, 0.5, 0.3, 1.1, 0.32, 0.25, 0.4), (6, 0.5, 0.7, 0.8, 0.6, 0.4)]),
}
_ST = {
    'TT_Room_Sleeping': [((-2.2, y), (-1, 0), 0.34, 1.15, 0.38, 0.24) for y in (-1.8, 0.0, 1.8)]
                        + [((2.2, y), (1, 0), 0.34, 1.15, 0.38, 0.24) for y in (-1.8, -0.1)],
    'TT_Room_Shura': [((x, 3.0), (0, 1), 0.5, 1.15, 0.65, 0.28) for x in (-1.5, 0.0, 1.5)] + [((4.4, 1.6), (1, 0), 0.45, 1.25, 0.5, 0.25)],
    'TT_Room_Prayer': [((x, 2.2), (0, 1), 0.8, 1.2, 0.35, 0.25, -0.5, False) for x in (-1.9, 1.9)],
    'TT_Room_Guardpost': [((-2.6, 1.5), (-1, 0), 1.0, 0.45, 0.8, 0.55)],
}


def niches_of(room):
    out = []
    for d in _ST.get(room, []):
        out.append(tuple(d) + (-0.5, True)[len(d) - 6:])
    if room in _SK:
        cs, ds = _SK[room]
        for d in ds:
            i, t = d[:2]
            r = tuple(d[2:]) if len(d) > 2 else (0.36, 1.15, 0.4, 0.25)
            a, b = np.array(cs[i]), np.array(cs[(i + 1) % len(cs)])
            al = (b - a) / np.linalg.norm(b - a)
            start = r[4] if len(r) > 4 else -0.5
            out.append((tuple(a + (b - a) * t), (al[1], -al[0])) + r[:4] + (start, True))
    # each a little different, none copied; never narrower than designed
    rs = np.random.RandomState(S['seed'] + 77)
    N = []
    for p, n, w, z0, h, dep, start, rnd in out:
        a = math.atan2(n[1], n[0]) + math.radians(rs.uniform(-3.5, 3.5))
        N.append(dict(p=np.array([*p, 0.0]), n=np.array([math.cos(a), math.sin(a), 0]), w=w * rs.uniform(1.04, 1.16), z0=z0 + rs.uniform(-0.015, 0.02),
                      h=h * rs.uniform(1.0, 1.12), dep=max(dep, 0.28) + rs.uniform(0.005, 0.03), start=start, round=rnd,
                      lean=rs.uniform(-0.05, 0.05), wob=rs.uniform(0.010, 0.018), seed=rs.randint(1000)))
    return N


def niche_local(nc, P):
    """across, height above its floor, depth from the wall's face"""
    q = P - nc['p']
    return q @ np.array([nc['n'][1], -nc['n'][0], 0]), P[..., 2] - nc['z0'], q @ nc['n'] - nc.get('face', 0.0)


def _smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def niche_sdf(nc, P):
    """+ inside the niche's air; the floor is a plane, everything else bends a little"""
    x, z, d = niche_local(nc, P)
    up = ss(0.05, 0.16, z)
    wob = (gn(P.astype(np.float32).reshape(-1, 3), 4.2, nc['seed']).reshape(x.shape) * 1.6 * nc['wob']) * up
    x = x + nc['lean'] * z
    r = nc['w'] / 2
    if nc['round']:
        sp_ = max(0.05, nc['h'] - r)
        head = np.where(z > sp_, r - np.hypot(x, (z - sp_) * (r / max(nc['h'] - sp_, 0.05))), r - np.abs(x))
    else:
        head = _smin(r - np.abs(x), nc['h'] - z, 0.10)
    s = _smin(head + wob, nc['dep'] - d + wob * 0.6, 0.05)
    s = _smin(s, d + 0.14, 0.02)
    return _smin(s, z, 0.03)


def niche_box_dist(nc, P):
    """distance to the niche's box, 0 inside"""
    x, z, d = niche_local(nc, P)
    e = np.stack([np.abs(x) - nc['w'] / 2, -z, z - nc['h'], -0.12 - d, d - nc['dep']], -1)
    return np.sqrt(np.maximum(e[..., 0], 0) ** 2 + np.maximum(np.maximum(e[..., 1], e[..., 2]), 0) ** 2 + np.maximum(np.maximum(e[..., 3], e[..., 4]), 0) ** 2)
