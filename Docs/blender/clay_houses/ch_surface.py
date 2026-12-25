"""Clay surfaces of the compounds: broad shape (mesh) and fine relief + layer mask (baked). Heights in metres, + = out of the clay.
Relief is only what hands, rain, feet and salt do to mud; no loose stones, no grit lumps."""


def walls_uv(P, N):
    """distance along the wall (whichever axis it runs) and height"""
    m = ss(-0.05, 0.05, np.abs(N[:, 0]) - np.abs(N[:, 1]))
    return np.where(m > 0.5, P[:, 1], P[:, 0]), P[:, 2]


def shape_outside(P, N, sd, H):
    wa = 1 - ss(0.45, 0.8, np.abs(N[:, 2])); up = ss(0.5, 0.85, N[:, 2])
    h = 0.055 * gn(P, 0.8, sd + 201) + 0.030 * gn(P, 1.9, sd + 202) + 0.014 * gn(P, 4.2, sd + 203)
    foot = ss(-0.1, 0.08, P[:, 2]) * (1 - ss(0.22, 0.62 + 0.3 * gn(P, 0.7, sd + 204), P[:, 2]))      # rain splash eats the foot
    h -= wa * foot * (0.035 + 0.11 * ss(-0.1, 0.35, gn(P, 0.55, sd + 205)))
    fr = np.stack([P[:, 0] * 1.4, P[:, 1] * 1.4, P[:, 2] * 0.16], 1).astype(np.float32)               # runnels down from the parapet
    h -= wa * 0.035 * ss(0.22, 0.5, gn(fr, 1.0, sd + 206)) * ss(0.6, 2.2, P[:, 2])
    h += up * (0.03 * gn(P, 0.7, sd + 207)) * (P[:, 2] > 1.5)
    return h


def shape_inside(P, N, sd):
    wa = 1 - ss(0.45, 0.8, np.abs(N[:, 2]))
    h = 0.050 * gn(P, 0.9, sd + 211) + 0.026 * gn(P, 2.2, sd + 212) + 0.010 * gn(P, 5.0, sd + 213)
    return h * (0.3 + 0.7 * wa)


def sweeps(P, N, sd, f=1.5, scale=1.0):
    """trowel-less plaster: arcs of a flat hand, every patch from another shoulder"""
    f1, f2, cid = cells(P + 0.12 * np.stack([gn(P, 2.0, sd), gn(P, 2.0, sd + 1), gn(P, 2.0, sd + 2)], 1), f, sd + 3)
    a, z = walls_uv(P, N); flat = np.abs(N[:, 2]) > 0.7
    u = np.where(flat, P[:, 0], a); v = np.where(flat, P[:, 1], z)
    th = u01(cid, 2) * 6.283; k = -u * np.sin(th) + v * np.cos(th)
    r = u * np.cos(th) + v * np.sin(th) + 0.22 * np.sin(k * 2.4 + u01(cid, 4) * 6.283)                # bent strokes
    s = gn(np.stack([r * 15, k * 0.8, u01(cid, 6) * 40], 1).astype(np.float32), 1.0, sd + 5) + 0.5 * gn(np.stack([r * 42, k * 0.8, u01(cid, 7) * 40], 1).astype(np.float32), 1.0, sd + 6)
    s = s * (0.25 + 0.75 * ss(0.80, 0.96, np.abs(N).max(1)))                                        # on a curve the strokes bunch up like folds of cloth
    lip = 1 - ss(0.0, 0.10, f2 - f1)
    return scale * (0.0050 * s * (0.4 + 0.9 * u01(cid, 8)) + 0.0033 * lip * (u01(cid, 9) - 0.35) + 0.0043 * (u01(cid, 10) - 0.5))


def bricks(P, N, sd):
    """courses of hand-moulded mudbrick, 27 x 9 cm: rounded, uneven, joints washed out. height, brick number hash"""
    a, z = walls_uv(P, N)
    a = a + 0.012 * gn(P, 2.5, sd + 1) + 0.006 * gn(P, 9, sd + 2); z = z + 0.022 * gn(P, 0.8, sd + 3) + 0.006 * gn(P, 6, sd + 4)
    row = np.floor(z / 0.098); fz = z / 0.098 - row
    off = u01(hash3(row, row * 0, row * 0, sd), 1); x = a / 0.285 + off + 0.5 * np.mod(row, 2); col = np.floor(x); fx = x - col
    h = hash3(row, col, np.abs(N[:, 0]) > np.abs(N[:, 1]), sd + 9)
    ex = np.minimum(fx, 1 - fx) * 0.285; ez = np.minimum(fz, 1 - fz) * 0.098
    e = ss(0.003, 0.017, ex) * ss(0.003, 0.016, ez)
    return -0.022 * (1 - e) + 0.012 * (u01(h, 2) - 0.6) + 0.006 * (u01(h, 3) - 0.5) * (fx - 0.5) * 4, h


def stones(P, N, sd):
    """rubble laid by hand: flat blocks in rough courses, big ones among small wedges, set in mud. height, 1 on a stone 0 in the joint, one random number per stone"""
    a, z = walls_uv(P, N); up = np.abs(N[:, 2]) > 0.7; side = np.where(up, 9, np.where(np.abs(N[:, 0]) > np.abs(N[:, 1]), 7, 3)).astype(np.int64)
    x, y = np.where(up, P[:, 0], a), np.where(up, P[:, 1], z); w1, w2, w3 = gn(P, 1.1, sd + 1), gn(P, 1.3, sd + 2), gn(P, 9.0, sd + 3)
    x = (x + 0.05 * w1 + 0.010 * w3) / np.where(up, 0.34, 0.25); y = (y + 0.07 * w2 + 0.010 * gn(P, 8.0, sd + 4)) / np.where(up, 0.30, 0.150)      # mean pitch along and up; the courses sag
    iy = np.floor(y).astype(np.int64); D1 = np.full(len(x), 9.0, np.float32); D2 = D1.copy(); C = hash3(iy, iy, iy, sd); LX, LY = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for r in (-1, 0, 1):
        j = iy + r; xs = x + 0.5 * (j & 1) + 0.45 * (u01(hash3(j, side, j * 0, sd + 5), 1) - 0.5); ix = np.floor(xs).astype(np.int64)
        for q in (-1, 0, 1):
            h = hash3(ix + q, j, side, sd + 6); sz = u01(h, 5); dx = xs - (ix + q + 0.5 + 0.50 * (u01(h, 1) - 0.5)); dy = y - (j + 0.5 + 0.42 * (u01(h, 2) - 0.5)); t = 0.55 * (u01(h, 3) - 0.5); k = 0.35 * (u01(h, 4) - 0.5)
            u, v = np.abs(dx + t * dy + 0.10 * np.abs(dy)), np.abs(dy - 0.5 * t * dx + k * np.abs(dx)); d = (u ** 3.2 + v ** 3.2) ** (1 / 3.2) - 0.46 * (sz - 0.5)      # squarish blocks with skewed corners, large ones push the small aside
            n = d < D1; D2 = np.where(n, D1, np.minimum(D2, d)); C = np.where(n, h, C); D1 = np.where(n, d, D1); LX, LY = np.where(n, dx, LX), np.where(n, dy, LY)
    g = (D2 - D1) * 0.5 - 0.035 * u01(C, 6) - 0.03 * w3; e = ss(0.01, 0.15, g); rnd = np.sqrt(np.clip(ss(0.0, 0.36, g), 0, 1))      # sharp joint, then the worn roundness of the block
    s = 0.008 * rnd + 0.009 * (u01(C, 7) - 0.5) + 0.012 * (u01(C, 8) - 0.5) * LX + 0.012 * (u01(C, 9) - 0.5) * LY + 0.007 * fbm(P + 3.0 * u01(C, 10)[:, None].astype(np.float32), 7.0, sd + 7, 3) + 0.0035 * fbm(P, 26, sd + 8, 2)
    return np.where(up, 0.5, 1.0) * (e * s - (1 - e) * (0.006 + 0.007 * w1) + (1 - e) * 0.004 * fbm(P, 16, sd + 9, 2)), e, u01(C, 12)


def detail_outside(P, N, A, sd, H):
    """height, mask R bare core (brick / broken loam), G dried cracked coat, B damp and dirt"""
    up = ss(0.6, 0.9, N[:, 2]); wa = 1 - ss(0.45, 0.8, np.abs(N[:, 2])); z = P[:, 2]
    n1 = gn(P, 0.6, sd + 221); n2 = gn(P, 2.4, sd + 222); n3 = gn(P, 8.0, sd + 223)
    h = 0.010 * fbm(P, 3.2, sd + 224, 3) + 0.0035 * fbm(P, 13, sd + 225, 2) + 0.0014 * gn(P, 42, sd + 226)
    h += sweeps(P, N, sd + 230, 1.3) * (1 - 0.6 * up)
    # built in lifts, half a metre a day: a soft seam where one day's mud met the next, each lift a little in or out
    zz = z / 0.52 + 0.10 * gn(P, 0.5, sd + 241) + 0.03 * n2; lf = np.floor(zz); fz = zz - lf
    seam = np.exp(-(np.minimum(fz, 1 - fz) / 0.035) ** 2) * ss(-0.15, 0.3, gn(P, 0.8, sd + 242))
    h += wa * (0.005 * (u01(hash3(lf, lf * 0, lf * 0, sd), 1) - 0.5) - 0.0025 * seam * ss(0.0, 0.3, gn(P, 1.7, sd + 243)))   # the coat hides most of it
    # the coat has come off: at the foot, below the parapet, at corners, and in a few patches anywhere
    foot = 1 - ss(0.15, 0.75, z); hi = ss(0.35, 0.0, np.abs(A['top'])) 
    lost = 0.75 * n1 + 0.28 * n2 + 0.10 * n3 + 0.30 * foot + 0.13 * hi + 0.20 * ss(0.004, 0.022, -A['curv'])
    lost = np.where(up > 0.5, lost - 0.35, lost); lh = None
    if 'patches' in H: lh, lk, lp = lived_in(P, N, z, sd, H); lost = lost - 2 * lp
    L = ss(0.300, 0.325, lost) * (1 - up); edge = ss(0.22, 0.30, lost) * (1 - L)
    st = H.get('stone')
    if st: m = np.where(up > 0.5, float(st > 50), 1 - ss(-0.05, 0.05, z - st + 0.22 * n1 + 0.10 * n2)); bare = L; L = L * (1 - m); edge = edge * (1 - m)      # under the coat of the foot is its rubble, not brick
    bh, bid = bricks(P, N, sd + 250)
    isb = ss(-0.04, 0.04, 0.5 * (z - 1.75) + 0.45 * gn(P, 0.35, sd + 251) + 0.35 * hi)                 # rammed loam below, mudbrick on top of it
    core = isb * bh + (1 - isb) * (0.020 * fbm(P, 5.0, sd + 252, 3) - 0.004 - 0.014 * seam)
    worn = 0.45 + 0.55 * ss(-0.3, 0.2, gn(P, 1.6, sd + 253))
    h = h * (1 - 0.55 * L) + L * (-0.017 + core * worn) + edge * 0.004
    # shrinkage cracks: long ones, and a net on the weathered coat
    c1, _ = cracks(P, 0.9, sd + 261, 0.008); g1 = ss(0.0, 0.25, gn(P, 0.6, sd + 262)); h -= 0.009 * c1 * g1 * (1 - 0.6 * L)
    dry = ss(0.0, 0.3, gn(P, 0.5, sd + 263) + 0.25 * n2 + 0.35 * up); c2, _ = cracks(P, 5.2, sd + 264, 0.006, 0.3); h -= 0.0029 * c2 * dry * (1 - L)
    if st:                                                     # rubble foot: the clay coat runs out over the top course; lane and front stair are stone all over
        sh_, se, sv = stones(P, N, sd + 280); cv = 0.10 if st > 50 else 0.0; sm = 1 - ss(-0.10 - cv, 0.22 - cv, gn(P, 0.9, sd + 281) + 0.3 * n2 - 0.25 * (sv - 0.5)); m = m * np.maximum(np.maximum(sm, bare), 0.12)
        h = h * (1 - 0.85 * m) + m * sh_
    # rain
    fr = np.stack([P[:, 0] * 6.5, P[:, 1] * 6.5, P[:, 2] * 0.45], 1).astype(np.float32); rn = ss(0.10, 0.45, gn(fr, 1.0, sd + 271)) * ss(-0.1, 0.3, n1 + 0.25 * hi) * wa
    h -= 0.007 * rn
    hol = ss(0.0, 0.012, A['curv'])
    damp = np.clip(wa * (1 - ss(0.0, 0.42 + 0.35 * n1, z)) * 0.75 + 0.45 * rn + 0.4 * hol * (0.4 + n2) + up * 0.25 * ss(-0.1, 0.4, n1), 0, 1)
    R = np.clip(L * (0.72 + 0.25 * n2) + 0.15 * edge + 0.22 * c1 * g1, 0, 1)
    G = np.clip(dry * (0.55 + 0.4 * n2) * (1 - L), 0, 0.85)
    if st: G = np.clip(np.maximum(0.55 * G, R * (1 - m)) + m * (1 - se) * 0.7, 0, 0.95); R = np.clip(m * se * (0.62 + 0.38 * sv + 0.15 * n2), 0, 1); damp = damp * (1 - 0.45 * m * se) + 0.34 * m * se * ss(0.45, 0.0, sv)      # layers of a terrace house: 2 stone, 3 bare earth, 4 damp
    if lh is not None: h = h * (1 - 0.6 * lp) + lh; R, G = R * (1 - lp), G * (1 - 0.8 * lp); damp = np.maximum(damp * (1 - 0.7 * lp), lk)
    return h.astype(np.float32), np.stack([R, G, damp], 1).astype(np.float32)


def lived_in(P, N, z, sd, H):
    """what weather and people left on the outside (th_decay.py): height, darkening, 1 where new mud was smeared on"""
    dh, dk, pm = [np.zeros(len(P), np.float32) for _ in range(3)]; x, y = P[:, 0], P[:, 1]; T_ = H.get('cell', (0, 99))[1]; zl = z - ZO; fr, bk = (N[:, 1] < -0.45) & (y < 0.4), (N[:, 1] > 0.45) & (y > T_ - 0.4); nn = gn(P, 5.0, sd + 291)
    for x0, z0, rx, rz, f in H.get('patches', []):
        i = np.flatnonzero((bk if f else fr) & (np.abs(x - x0) < rx * 1.4) & (np.abs(zl - z0) < rz * 1.4))
        if len(i): e = np.hypot((x[i] - x0) / rx, (zl[i] - z0) / rz) + 0.16 * nn[i]; m = 1 - ss(0.93, 1.03, e); a = 0.6 * np.sin(x0 * 9); s = (x[i] - x0) * np.cos(a) + (zl[i] - z0) * np.sin(a) + 0.7 * ((x[i] - x0) * np.sin(a) - (zl[i] - z0) * np.cos(a)) ** 2; pm[i] = np.maximum(pm[i], m); g3 = gn(P[i], 3.2, sd + 293); dh[i] += m * (0.005 + 0.0019 * np.sin(s * 250 + 5 * g3 + 2.2 * nn[i]) * ss(-0.15, 0.3, gn(P[i], 4.5, sd + 294)) + 0.004 * g3); dk[i] = np.maximum(dk[i], m * (0.42 + 0.16 * nn[i]))      # four fingers wide, in arcs
    for x0, z0, f in H.get('putlogs', []):
        i = np.flatnonzero((bk if f else fr) & (np.abs(x - x0) < 0.12) & (np.abs(zl - z0) < 0.12)); e = np.maximum(np.abs(x[i] - x0), np.abs(zl[i] - z0)) + 0.008 * nn[i]; m = 1 - ss(0.038, 0.052, e); dh[i] -= 0.040 * m; dk[i] = np.maximum(dk[i], 0.95 * m)
    for x0, z1, z0 in H.get('gullies', []):
        i = np.flatnonzero(fr & (np.abs(x - x0) < 0.6) & (zl < z1) & (zl > z0 - 0.1)); d = x[i] - x0 - 0.05 * np.sin(2.1 * zl[i] + x0); w = 0.09 + 0.05 * (z1 - zl[i]); dk[i] = np.maximum(dk[i], 0.75 * np.exp(-(d / w) ** 2) * (0.75 + 0.4 * nn[i])); dh[i] -= 0.004 * np.exp(-(d / w) ** 2) * ss(-0.1, 0.4, gn(np.stack([x[i] * 14, y[i], zl[i] * 0.8], 1).astype(np.float32), 1.0, sd + 292))
    for x0, y0, z0 in H.get('smokes', []):
        i = np.flatnonzero((N[:, 1] < -0.3) & (np.abs(y - y0) < 0.6) & (np.abs(x - x0) < 1.1) & (zl > z0 - 0.15) & (zl < z0 + 1.7)); u = np.maximum(zl[i] - z0, 0); dk[i] = np.maximum(dk[i], 0.95 * np.exp(-((x[i] - x0 - 0.06 * np.sin(4 * u)) / (0.26 + 0.20 * u)) ** 2) * np.exp(-u / 0.75) * (0.85 + 0.3 * nn[i]))
    for x0, y0, z0 in H.get('grime', []):
        i = np.flatnonzero((N[:, 1] < -0.3) & (np.abs(y - y0) < 0.6) & (np.abs(x - x0) < 0.6) & (np.abs(zl - z0) < 0.9)); dk[i] = np.maximum(dk[i], 0.5 * np.exp(-((x[i] - x0) / 0.20) ** 2 - ((zl[i] - z0) / 0.42) ** 2) * (0.8 + 0.5 * nn[i]))
    for x0, z0, there in H.get('dung', []):
        i = np.flatnonzero(fr & (np.abs(x - x0) < 0.16) & (np.abs(zl - z0) < 0.16)); e = np.hypot(x[i] - x0, zl[i] - z0) + 0.012 * nn[i]; dk[i] = np.maximum(dk[i], (1 - ss(0.095, 0.115, e)) * (0.45 + 0.35 * np.exp(-((e - 0.095) / 0.012) ** 2))); dh[i] += 0.003 * np.exp(-((e - 0.095) / 0.010) ** 2)
    return dh, np.clip(dk, 0, 0.95), pm


def detail_inside(P, N, A, sd):
    """hand-smeared mud plaster, soot under the ceiling and at the hearth; mask R bare mud, G floor dust, B soot"""
    fl = ss(0.6, 0.9, N[:, 2]); wa = 1 - ss(0.45, 0.8, np.abs(N[:, 2])); z = P[:, 2] - 0.2
    n1 = gn(P, 0.7, sd + 321); n2 = gn(P, 2.6, sd + 322)
    h = (0.009 * fbm(P, 2.8, sd + 323, 3) + 0.0030 * fbm(P, 12, sd + 324, 2) + 0.0010 * gn(P, 40, sd + 325)) * (1 - 0.3 * fl) + sweeps(P, N, sd + 330, 1.7, 1.15) * (1 - 0.75 * fl)
    lost = 0.72 * n1 + 0.30 * n2 + 0.26 * (1 - ss(0.0, 0.5, z)) + 0.22 * ss(0.004, 0.02, -A['curv']); L = ss(0.345, 0.37, lost) * wa
    bh, _ = bricks(P, N, sd + 350); h = h * (1 - 0.5 * L) + L * (-0.012 + 0.7 * np.where(gn(P, 0.4, sd + 351) > -0.05, bh, 0.016 * fbm(P, 6, sd + 352, 2)))
    c1, _ = cracks(P, 1.1, sd + 361, 0.006); g1 = ss(0.02, 0.25, gn(P, 0.7, sd + 362)); h -= 0.006 * c1 * g1 * (1 - 0.5 * fl)
    c2, _ = cracks(P, 5.5, sd + 363, 0.005, 0.3); h -= 0.0023 * c2 * ss(0.05, 0.3, gn(P, 0.9, sd + 364))
    h += fl * (0.009 * gn(P, 1.6, sd + 371) + 0.005 * gn(P, 5.0, sd + 372)) - fl * 0.012 * A['worn']
    hol = ss(0.0, 0.010, A['curv']); rub = wa * np.exp(-((z - 0.95 - 0.2 * n1) / 0.45) ** 2) * ss(-0.1, 0.35, n1 + 0.3 * A['worn'])
    R = np.clip(L * 0.85 + 0.26 * c1 * g1 + 0.3 * rub, 0, 1)
    G = np.clip(fl * (0.45 + 0.5 * ss(-0.3, 0.3, n2)) + 0.35 * wa * (1 - ss(0, 0.3 + 0.3 * n1, z)) + 0.2 * hol * fl, 0, 0.9)
    B = np.clip(A['soot'] * (0.55 + 0.7 * ss(-0.3, 0.4, n1 + 0.3 * n2)) + 0.34 * ss(1.5, 2.7, z) * ss(-0.35, 0.35, n1) * (1 - fl) + 0.18 * hol * wa, 0, 0.9) * (1 - 0.5 * L)
    return h.astype(np.float32), np.stack([R, G, B], 1).astype(np.float32)
