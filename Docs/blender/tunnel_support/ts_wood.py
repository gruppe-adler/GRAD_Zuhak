"""Detailed timber for the support kit: hewn logs and boards with splits, knots, adze flats, bark left on, splintered breaks,
rope lashings and nails, plus the mask that gives every piece its own dirt, damp and pale wood (MatPBRMulti).
exec'd at the end of ts_lib.py (shares its names).

Every side face of a piece lies in its own strip of one atlas per model (u = round the piece, v = along it, grain up). The
layers tile over that atlas, the mask picks them, so no two pieces look alike."""

# ---------------------------------------------------------------------------------------------------------------------
# The four layers of the wood material: R = layer 2, G = layer 3, B = layer 4 of the mask.
# (texture key, metres per repeat u, v, rotation, tint on posts and caps, tint on boards)
LAYERS = [
    ('rough_wood', 0.8, 0.8, 0, (0.74, 0.57, 0.40), (0.70, 0.62, 0.50)),     # weathered, split grain
    ('mud', 1.1, 1.1, 0, (0.78, 0.60, 0.42), (0.78, 0.60, 0.42)),            # dried mud
    ('dead', 0.35, 1.4, 0, (0.42, 0.34, 0.27), (0.46, 0.40, 0.33)),          # damp, dark; the inside of splits
    ('fresh', 0.6, 0.6, 90, (0.62, 0.45, 0.28), (0.56, 0.43, 0.29)),         # pale wood where it broke or was cut
]
MASK_PX = 1024
PAD = 0.012


def smooth01(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def superellipse(th, hw, hh, n):
    c, s = math.cos(th), math.sin(th)
    r = (abs(c / hw) ** n + abs(s / hh) ** n) ** (-1.0 / n)
    return Vector((c * r, s * r))


ARRIS = 0.0045          # rounding of a sawn board's corners


def section(th, hw, hh, n):
    """Cross section at angle th (0 = +a, pi/2 = +b). Logs: a superellipse. Boards (n >= 6): a rectangle with rounded
    corners, th spread so each face and each corner gets its share of the columns"""
    if n < 6:
        return superellipse(th, hw, hh, n)
    q, f = divmod((th % math.tau) / (math.pi / 2), 1.0)
    q = int(q) % 4
    if q in (1, 3):
        f = 1.0 - f
    r = min(ARRIS, hw * 0.45, hh * 0.45)
    arc = 0.34
    la, lb = hh - r, hw - r
    sa = (1.0 - arc) * min(0.8, max(0.2, la / (la + lb)))
    if f < sa:
        p = Vector((hw, la * f / sa))
    elif f < sa + arc:
        a = (f - sa) / arc * math.pi / 2
        p = Vector((lb + r * math.cos(a), la + r * math.sin(a)))
    else:
        p = Vector((lb * (1.0 - (f - sa - arc) / (1.0 - arc - sa)), hh))
    return Vector((-p.x if q in (1, 2) else p.x, -p.y if q >= 2 else p.y))


def perimeter(w, h, n):
    pts = [section(math.tau * i / 128, w / 2, h / 2, n) for i in range(129)]
    return sum((b - a).length for a, b in zip(pts, pts[1:]))


def wood(m, p0, p1, w, h, seed, mat=None, up=Z, res=1.0, n=3.0, lump=0.004, bend=0.0, twist=0.0, taper=0.05, broken=(0, 0),
         splits=2, split_faces=None, big_split=None, knots=2, flats=3, bark=0, wave=0.0, collide=False, look=None):
    """One piece from p0 to p1, w along `a`, h along `b` (see frame_of). n: 2 round, 3 hewn, 9 sawn board.
    splits: long checks, on the angles in split_faces (0 = +a, pi/2 = +b). big_split: (angle, t0, t1, width, depth).
    broken: (start, end) length of the splinters there. wave: ragged edges along the wider side"""
    mat = WOOD_A if mat is None else mat
    rnd = random.Random(int(seed * 1e9) if isinstance(seed, float) else seed)
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    length = d.length
    dn = d.normalized()
    a, b = frame_of(d, Vector(up))
    off = Vector((rnd.random() * 50, rnd.random() * 50, rnd.random() * 50))
    P = perimeter(w, h, n)

    def per_rad(th):
        """Surface passed per radian of th"""
        if n < 6:
            return superellipse(th, w / 2, h / 2, n).length
        return (section(th + 0.02, w / 2, h / 2, n) - section(th - 0.02, w / 2, h / 2, n)).length / 0.04
    look = look or (rnd.uniform(0.0, 1.0), rnd.uniform(0.15, 0.9), rnd.uniform(0.28, 0.6))      # tone, damp, mud height

    # ---- features, drawn the same at every level of detail
    faces_ = list(split_faces) if split_faces else [rnd.uniform(0, math.tau)]
    cracks = []                 # (angle, t0, t1, width, depth, wander phase)
    if big_split:
        cracks.append(tuple(big_split) + (rnd.random() * 9,))
    for k in range(splits):
        th = faces_[k % len(faces_)] + rnd.uniform(-0.45, 0.45) * min(1.0, 3.0 / n)
        span = min(rnd.uniform(0.14, 0.6) / max(length, 0.3), 0.85)
        t0 = rnd.uniform(-0.05, 1.0 - span)
        if rnd.random() < 0.4:
            t0 = -0.01 if rnd.random() < 0.5 else 1.01 - span
        width = rnd.uniform(0.004, 0.011)
        depth = rnd.uniform(0.35, 1.0) * min(0.028, min(w, h) * 0.34)
        cracks.append((th, t0, t0 + span, width, depth, rnd.random() * 9))
    knot_list = [(rnd.uniform(0, math.tau), rnd.uniform(0.1, 0.9), rnd.uniform(0.016, 0.032)) for _ in range(knots)]
    flat_list = [(rnd.uniform(0, math.tau), rnd.uniform(0.5, 0.95), rnd.uniform(0.0, 0.8), rnd.uniform(0.06, 0.3),
                  rnd.uniform(0.003, 0.009)) for _ in range(flats)]
    bark_list = [(rnd.uniform(0, math.tau), rnd.uniform(0.5, 1.2), rnd.uniform(0.0, 0.85), rnd.uniform(0.06, 0.2)) for _ in range(bark)]
    small = max(w, h) < 0.045                                  # chips of the litter
    if LP:
        if not LP['bark']:
            bark_list = []
    elif res < 0.3:
        bark_list = []

    # one crack per angle sector, in order round the piece
    cracks.sort(key=lambda c: c[0] % math.tau)
    kept = []
    for c in cracks:
        c = (c[0] % math.tau,) + c[1:]
        if all(min(abs(c[0] - o[0]), math.tau - abs(c[0] - o[0])) > 0.55 for o in kept):
            kept.append(c)
    cracks = kept
    # the strip starts at the first split at every level of detail, or the lower ones would slip on the baked maps
    seam = cracks[0][0] if cracks else 0.0
    u_base = seam - 0.45
    M = max(6, int(round((30 if n < 6 else 36) * res)))
    if LP:
        M = LP['board'] if n >= 6 else LP['log']
        if bark_list:
            M = max(M, LP['bark'])
        if not LP['splits'] or small:                          # hairline splits are in the normal map
            cracks = []
        elif big_split:                                        # the wide split stays geometry, with its neighbours
            M = max(M, 12)
        else:                                                  # so does the split the strip starts at
            cracks = cracks[:1]
    elif res < 0.3:
        cracks = []
    elif res < 0.7:
        cracks = [c for c in cracks if big_split and c[1:5] == tuple(big_split[1:5])] or cracks[:1]
        if cracks and cracks[0][0] != seam:
            cracks = kept
    seg_cols = []
    for i, c in enumerate(cracks):
        nxt = cracks[(i + 1) % len(cracks)][0] + (math.tau if i + 1 == len(cracks) else 0.0)
        seg_cols.append(max(2, int(round(M * (nxt - c[0]) / math.tau))))

    def env(c, t):
        _, t0, t1 = c[0], c[1], c[2]
        if not t0 <= t <= t1:
            return 0.0
        x = (t - t0) / max(1e-6, t1 - t0)
        rise = 1.0 if t0 <= 0.0 else smooth01(x * 3.0)
        fall = 1.0 if t1 >= 1.0 else smooth01((1.0 - x) * 3.0)
        return rise * fall

    marks = {}                  # at a break: where the ordinary columns sit in its finer ring

    def columns(t):
        """[(angle, crack index or None, role)] going once round at t. role: 0 plain, 1 lip, 2 bottom"""
        if LP and not (cracks and big_split):
            if n >= 6:                                         # a board's corners, and the middle of its narrow sides
                every = [math.pi / 4 + math.pi / 2 * i for i in range(4)]
                if M > 4 and not small:
                    every += [0.0, math.pi] if h > w else [math.pi / 2, 3 * math.pi / 2]
                gap = 0.02
            else:
                every, gap = [math.tau * i / M for i in range(M)], math.tau / M * 0.3
            every = sorted((x - seam) % math.tau for x in every)
            if cracks:
                c, r = cracks[0], per_rad(cracks[0][0])
                e = env(c, t)
                half = max(0.0006, c[3] * e * (0.75 + 0.5 * noise.noise(off + Vector((0.0, t * length * 31, 2))))) / 2 / r
                mid = c[0] + 0.1 * e * noise.noise(off + Vector((c[5], t * length * 9.0, 0))) + 0.03 * noise.noise(off + Vector((c[5], t * length * 37.0, 4)))
                out = [(mid - half, 0, 1.0), (mid, 0, 2.0), (mid + half, 0, 1.0)]
                out += [(seam + x, None, 0) for x in every if 0.2 < x < math.tau - 0.2]
            else:
                out = [(seam, None, 0)] + [(seam + x, None, 0) for x in every if gap < x < math.tau - gap]
            if t in dense:
                fine, marks[t] = [], []
                for (x, ci, role), (y, cj, rolj) in zip(out, out[1:] + [(out[0][0] + math.tau, out[0][1], out[0][2])]):
                    split = ci is not None and cj is not None and not (role == 1.0 and rolj == 1.0)
                    # points where the break is wide, not on the thin edges
                    parts = 1 if split else max(1, min(8, int(round((y - x) * per_rad((x + y) / 2) / LP['tooth']))))
                    marks[t].append(len(fine))
                    for j in range(parts):
                        f = j / parts
                        fine.append((x + (y - x) * f, ci, role) if j == 0 else (x + (y - x) * f, 0 if split else None, role + (rolj - role) * f if split else 0))
                return fine
            return out
        if not cracks:
            return [(math.tau * i / M, None, 0) for i in range(M)]
        heads = []
        for i, c in enumerate(cracks):
            r = per_rad(c[0])
            e = env(c, t)
            half = max(0.0006, c[3] * e * (0.75 + 0.5 * noise.noise(off + Vector((i * 3.1, t * length * 31, 2))))) / 2 / r
            mid = c[0] + 0.1 * e * noise.noise(off + Vector((c[5], t * length * 9.0, 0))) + 0.03 * noise.noise(off + Vector((c[5], t * length * 37.0, 4)))
            heads.append((mid, half))
        out = []
        for i, (mid, half) in enumerate(heads):
            out += [(mid - half, i, 1), (mid, i, 2), (mid + half, i, 1)]
            nm, nh = heads[(i + 1) % len(heads)]
            if i + 1 == len(heads):
                nm += math.tau
            lo, hi, k = mid + half, nm - nh, seg_cols[i]
            out += [(lo + (hi - lo) * j / k, None, 0) for j in range(1, k)]
        return out

    def centre_at(t):
        return p0 + d * t + a * (bend * math.sin(math.pi * t)) + b * (bend * 0.35 * math.sin(math.tau * t))

    def surface(th, t, role=0, ci=None):
        """(point, mask) on the piece"""
        q = section(th, w / 2, h / 2, n)
        scale = 1.0 - taper * (t - 0.5)
        r = q.length * scale
        dirn = q.normalized()
        mask = [0.0, 0.0, 0.0]
        v = Vector((math.cos(th) * 2.1, math.sin(th) * 2.1, t * length * 4.0))
        r += lump * (1.4 * noise.noise(off + v) + 0.6 * noise.noise(off + Vector((v.x * 2.4, v.y * 2.4, v.z * 3.3))))
        if res > 0.6:
            r += 0.0016 * noise.noise(off + Vector((math.cos(th) * 11, math.sin(th) * 11, t * length * 16)))
        for fth, half, t0, span, depth in flat_list:              # adze flats
            dth = (th - fth + math.pi) % math.tau - math.pi
            if n >= 6:
                half, depth = half * 0.45, depth * 0.45
            if abs(dth) < half and t0 < t < t0 + span:
                cut = (q.length * scale - depth) / max(0.55, math.cos(dth))
                if cut < r:
                    r = cut
                    mask[2] = max(mask[2], 0.3)
        for kth, kt, size in knot_list:
            dth = (th - kth + math.pi) % math.tau - math.pi
            dist = math.hypot(dth * per_rad(kth), (t - kt) * length * 0.6) / size
            if dist < 1.0:
                f = smooth01(1.0 - dist)
                r += size * (0.28 * math.sin(math.pi * min(1.0, dist * 1.15)) - 0.10 * smooth01(1 - dist * 3))
                mask[1] = max(mask[1], 0.95 * f ** 0.6)
        if ci is not None:
            e = env(cracks[ci], t)
            if role > 1:
                r -= cracks[ci][4] * e * (role - 1)
                mask[1] = max(mask[1], min(1.0, e * 1.3))
            else:
                mask[2] = max(mask[2], 0.45 * e)
                mask[1] = max(mask[1], 0.2 * e)
        sx, sy = dirn.x * r, dirn.y * r
        if wave:
            k = 1.0 + wave * (noise.noise(off + Vector((7.0 if (dirn.x if w > h else dirn.y) > 0 else 17.0, t * length * 6.5, 0)))
                              + 0.5 * noise.noise(off + Vector((3.0, t * length * 19.0, 1))))
            if w > h:
                sx *= k
            else:
                sy *= k
        if twist:
            ang = twist * (t - 0.5)
            sx, sy = sx * math.cos(ang) - sy * math.sin(ang), sx * math.sin(ang) + sy * math.cos(ang)
        return centre_at(t) + a * sx + b * sy, mask

    # ---- the strip
    sid = len(m.strips)
    brk0, brk1 = broken
    strip_w = P * 1.08 + 2 * PAD
    strip_h = length + 1.5 * (brk0 + brk1) + 2 * PAD
    m.strips.append({'turn': P, 'id': (round(p0.x, 3), round(p0.y, 3), round(p0.z, 3), round(p1.x, 3), round(p1.y, 3), round(p1.z, 3), w, h),
                     'w': strip_w, 'h': strip_h, 'look': look})
    v_off = PAD + 1.5 * brk0
    if LP and LP['dense'] == 1:           # far away: a plain end instead of the splinters
        brk0 = brk1 = 0

    if n >= 6:
        walk = [section(math.tau * i / 256, w / 2, h / 2, n) for i in range(257)]
        gone = [0.0]
        for q0, q1 in zip(walk, walk[1:]):
            gone.append(gone[-1] + (q1 - q0).length)

    def arc(th):
        if n < 6:
            return th / math.tau * P
        turns, f = divmod(th / math.tau, 1.0)
        i = min(255, int(f * 256))
        return turns * gone[-1] + gone[i] + (gone[i + 1] - gone[i]) * (f * 256 - i)

    def su(th):
        return PAD + arc(th) - arc(u_base)

    # ---- sides
    count = max(2, int(math.ceil(length / (0.024 / max(0.08, res) ** 1.25))))
    dense = set()
    if LP:
        step = LP['board_step'] if n >= 6 else LP['log_step']
        if bark_list or (cracks and big_split):
            step = min(step, LP['bark_step'])
        count = max(1, int(math.ceil(length / step)))
        if not (cracks and big_split) and LP['dense'] > 1 and not small:       # a break keeps its ragged outline
            dense = {t for t, brk in ((0.0, brk0), (1.0, brk1)) if brk > 0}
    ts = set(i / count for i in range(count + 1))
    for c in cracks:                       # a ring where each split begins and ends
        ts.update(x for x in (c[1], c[2]) if 0.01 < x < 0.99)
    ts = sorted(ts)
    ts = [t for i, t in enumerate(ts) if i == 0 or t - ts[i - 1] > 0.002]
    arris = min(0.0025 if n >= 6 else 0.0045, length * 0.1)          # a whole end gets its edge taken off
    inset = set()
    for brk, t_end, t_in in ((brk0, 0.0, arris / length), (brk1, 1.0, 1.0 - arris / length)):
        if brk <= 0 and res > 0.3 and not (LP and not LP['arris']):
            ts = [t for t in ts if t == t_end or abs(t - t_end) > arris * 1.6 / length] + [t_in]
            inset.add(t_end)
    ts = sorted(ts)
    rings = []                              # per ring: [(vertex, mask, angle)]
    for t in ts:
        ring = []
        for th, ci, role in columns(t):
            p, mask = surface(th, t, role, ci)
            if t in inset:
                local = p - centre_at(t)
                la, lb = local.dot(a), local.dot(b)
                p = p - a * (la * min(0.5, arris / (w / 2))) - b * (lb * min(0.5, arris / (h / 2)))
            ring.append((p, mask, th, ci, role))
        if t in marks:                      # its extra points lie on the straight lines the timber itself has, or a step shows
            stops = marks[t] + [len(ring)]
            for lo, hi in zip(stops, stops[1:]):
                p, q = ring[lo][0], ring[hi % len(ring)][0]
                for j in range(lo + 1, hi):
                    ring[j] = (p.lerp(q, (j - lo) / (hi - lo)),) + ring[j][1:]
        rings.append([(m.add_v(r_[0]),) + r_[1:] for r_ in ring])
    K = min([len(q) for q in marks.values()] + [len(r) for r in rings])
    first_side = len(m.f)
    for s in range(len(ts) - 1):
        if ts[s] in marks or ts[s + 1] in marks:             # up to the finer ring at a break
            ra, rb = rings[s], rings[s + 1]
            ma, mb = [marks[t_] + [len(r_)] if t_ in marks else list(range(K + 1)) for t_, r_ in ((ts[s], ra), (ts[s + 1], rb))]
            for i in range(K):
                low = [(ra, s, q) for q in range(ma[i], ma[i + 1] + 1)]
                high = [(rb, s + 1, q) for q in range(mb[i + 1], mb[i] - 1, -1)]
                cs = [(r_[q % len(r_)], s_, math.tau if q >= len(r_) else 0.0) for r_, s_, q in low + high]
                m.face([c[0][0] for c in cs], [(su(c[0][2] + c[2]), v_off + ts[c[1]] * length) for c in cs], mat, True,
                       mask=[c[0][1] for c in cs], strip=sid)
            continue
        for i in range(K):
            j = (i + 1) % K
            quad = [(rings[s][i], s, 0.0), (rings[s][j], s, math.tau if j == 0 else 0.0),
                    (rings[s + 1][j], s + 1, math.tau if j == 0 else 0.0), (rings[s + 1][i], s + 1, 0.0)]
            uvs = [(su(c[0][2] + c[2]), v_off + ts[c[1]] * length) for c in quad]
            in_crack = rings[s][i][4] == 2 or rings[s][j][4] == 2
            m.face([c[0][0] for c in quad], uvs, mat, not in_crack, mask=[c[0][1] for c in quad], strip=sid)
    side_faces = list(range(first_side, len(m.f)))
    m.sides += side_faces

    # ---- bark left on
    for bth, bhalf, bt, bspan in bark_list:
        cells = set()
        for s in range(len(ts) - 1):
            if ts[s] in marks or ts[s + 1] in marks:
                continue
            tm = (ts[s] + ts[s + 1]) / 2
            for i in range(K):
                th = rings[s][i][2]
                dth = (th - bth + math.pi) % math.tau - math.pi
                e = (dth / bhalf) ** 2 + ((tm - bt - bspan / 2) / (bspan / 2)) ** 2
                if e + 0.9 * noise.noise(off + Vector((math.cos(th) * 5, math.sin(th) * 5, tm * length * 17))) < 0.75 \
                        and rings[s][i][4] != 2 and rings[s][(i + 1) % K][4] != 2:
                    cells.add((s, i))
        lifted = {}

        def lift(s, i):
            if (s, i) not in lifted:
                p = m.v[rings[s][i][0]]
                out = (p - centre_at(ts[s]))
                out -= dn * out.dot(dn)
                lifted[(s, i)] = m.add_v(p + out.normalized() * (0.0045 + 0.002 * noise.noise(off + p * 60)))
            return lifted[(s, i)]

        for s, i in sorted(cells):
            j = (i + 1) % K
            corners = [(s, i), (s, j), (s + 1, j), (s + 1, i)]
            wraps = [0.0, math.tau if j == 0 else 0.0, math.tau if j == 0 else 0.0, 0.0]
            uvs = [((ts[c[0]] * length) / 0.55, (rings[c[0]][c[1]][2] + wr) / math.tau * P / 0.55) for c, wr in zip(corners, wraps)]
            m.face([lift(*c) for c in corners], uvs, BARK, False)
            # its broken edge, down to the wood
            for k_, (nb) in enumerate(((s - 1, i), (s, (i + 1) % K), (s + 1, i), (s, (i - 1) % K))):
                if nb in cells:
                    continue
                e0, e1 = corners[k_], corners[(k_ + 1) % 4]
                m.face([lift(*e1), lift(*e0), rings[e0[0]][e0[1]][0], rings[e1[0]][e1[1]][0]],
                       [(0, 0), (0.03, 0), (0.03, 0.012), (0, 0.012)], BARK, False)

    # ---- ends
    rep = REP[ENDGRAIN]
    first_end = len(m.f)
    for end, t, ring, sign, brk in ((p0, 0.0, rings[0], -1, brk0), (p1, 1.0, rings[-1], 1, brk1)):
        axis = dn * sign
        v_end = v_off + t * length
        K = len(ring)
        if brk > 0:
            c_end = centre_at(t)
            thin = a if w < h else b
            broad = b if w < h else a

            def toward(p, f):
                """p drawn into the break: a log towards its heart, a board towards the middle of its thickness"""
                if n < 6:
                    return p.lerp(c_end, f)
                rel = p - c_end
                return p - thin * (rel.dot(thin) * min(1.0, f)) - broad * (rel.dot(broad) * min(f, 0.1) * 0.4)

            tall = []
            for i in range(K):
                th = ring[i][2]
                if n < 6:
                    around = Vector((math.cos(th) * 1.8, math.sin(th) * 1.8, 0.0))
                else:               # a board breaks the same on both faces: heights go by the place across its width
                    around = Vector(((m.v[ring[i][0]] - c_end).dot(broad) / (max(w, h) / 2) * 2.1, 0.0, 0.0))
                lobes = noise.noise(off + Vector((sign * 5, 0.0, 3.3)) + around)
                grain = noise.noise(off + Vector((0.0, 0.0, sign * 7.0)) + around * 3.6)
                fibre = noise.noise(off + Vector((i * 1.7, sign * 3.1, 9.0))) if n < 6 else noise.noise(off + around * 11.0)
                tall.append(brk * min(1.1, max(0.07, 0.45 + 0.85 * lobes + 0.35 * grain + 0.3 * fibre)))
            tips, core = [], []
            for i in range(K):
                p = m.v[ring[i][0]]
                if n < 6:           # a log: a rough, nearly level face between the tongues
                    tips.append(m.add_v(toward(p, rnd.uniform(0.05, 0.14)) + axis * tall[i]))
                    core.append(m.add_v(toward(p, rnd.uniform(0.42, 0.6)) + axis * (tall[i] * rnd.uniform(0.75, 1.0))))
                else:               # a board: its two faces run together into one ragged edge
                    tips.append(m.add_v(toward(p, rnd.uniform(0.35, 0.6)) + axis * tall[i]))
                    core.append(m.add_v(toward(p, 1.0) + axis * (tall[i] + brk * rnd.uniform(0.0, 0.09))))
            rnd_heart = rnd.uniform(0.7, 0.9)
            heart = m.add_v(c_end + axis * (min(tall) if n >= 6 else sum(tall) / K) * rnd_heart)
            mids = []
            for i in range(K):
                p0_, p1_ = m.v[ring[i][0]], m.v[tips[i]]
                p = p0_.lerp(p1_, 0.5)
                rough = noise.noise(off + p * 55.0)
                mids.append(m.add_v(p + (p - centre_at(t) - axis * (p - c_end).dot(axis)) * (0.07 * rough) + axis * (tall[i] * 0.22 * noise.noise(off + p * 31.0))))
            for i in range(K):
                j = (i + 1) % K
                wr = math.tau if j == 0 else 0.0
                u0_, u1_ = su(ring[i][2]), su(ring[j][2] + wr)
                half_i, half_j = v_end + sign * tall[i] * 0.5, v_end + sign * tall[j] * 0.5
                foot = [ring[i][0], ring[j][0], mids[j], mids[i]]
                uv_f = [(u0_, v_end), (u1_, v_end), (u1_, half_j), (u0_, half_i)]
                mk_f = [[0, 0, 0.0], [0, 0, 0.0], [0, 0.08, 0.16], [0, 0.08, 0.16]]
                outer = [mids[i], mids[j], tips[j], tips[i]]
                uv_o = [(u0_, half_i), (u1_, half_j), (u1_, v_end + sign * tall[j]), (u0_, v_end + sign * tall[i])]
                mk_o = [[0, 0.08, 0.16], [0, 0.08, 0.16], [0, 0.15, 0.34], [0, 0.15, 0.34]]
                inner = [tips[i], tips[j], core[j], core[i]]
                uv_i = [(u0_, v_end + sign * tall[i]), (u1_, v_end + sign * tall[j]), (u1_, v_end + sign * tall[j] * 0.4), (u0_, v_end + sign * tall[i] * 0.4)]
                mk_i = [[0, 0.15, 0.42], [0, 0.15, 0.42], [0, 0.45, 0.4], [0, 0.45, 0.4]]
                last = [core[i], core[j], heart]
                uv_l = [(u0_, v_end), (u1_, v_end), ((u0_ + u1_) / 2, v_end + sign * brk * 0.4)]
                mk_l = [[0, 0.45, 0.4], [0, 0.45, 0.4], [0, 0.65, 0.3]]
                for ids, uvs, mk in ((foot, uv_f, mk_f), (outer, uv_o, mk_o), (inner, uv_i, mk_i), (last, uv_l, mk_l)):
                    if sign < 0:
                        ids, uvs, mk = ids[::-1], uvs[::-1], mk[::-1]
                    m.face(ids, uvs, mat, False, mask=mk, strip=sid)
            for _ in range(3):          # slivers torn half off along the grain (drawn at every level of detail)
                i = rnd.randrange(K)
                if LP:                         # only where the wood stands: a coarse ring has gaps between its tongues
                    i = max(range(K), key=lambda q: tall[(i + q) % K] if q < K // 3 else -1.0) + i
                    i %= K
                reach, wide_, deep, lean = rnd.uniform(0.2, 0.5), rnd.uniform(0.010, 0.019), rnd.uniform(0.0045, 0.0075), rnd.uniform(0.0, 0.007)
                if res <= 0.3 or n >= 6 or (LP and not LP['slivers']):       # boards break into tongues alone; loose sticks on them looked like straw
                    continue
                p = m.v[ring[i][0]]
                out = (p - c_end) - dn * (p - c_end).dot(dn)
                out.normalize()
                across = dn.cross(out).normalized()
                root = toward(p, 0.14) - axis * 0.02
                tip = toward(p, 0.08) + axis * (tall[i] + brk * reach) + out * lean
                sliver(m, root, tip, across, wide_, deep, mat, sid, (su(ring[i][2]), v_end), sign)
        else:
            q = (rnd.randrange(2) * 0.5 + 0.25, rnd.randrange(2) * 0.5 + 0.25)
            half = max(w, h) / 2 * 1.12
            rot = rnd.random() * math.tau

            def euv(vec):
                x, y = (vec - end).dot(a) / half * 0.235, (vec - end).dot(b) / half * 0.235
                return (q[0] + x * math.cos(rot) - y * math.sin(rot), q[1] + x * math.sin(rot) + y * math.cos(rot))
            c_end = centre_at(t)
            inner = []
            for i in range(K):
                p = m.v[ring[i][0]]
                dip = 0.016 if ring[i][4] == 2 and env(cracks[ring[i][3]], t) > 0.3 else 0.0
                inner.append(m.add_v(c_end.lerp(p, 0.55) + axis * (0.003 - dip + 0.003 * noise.noise(off + p * 40))))
            heart = m.add_v(c_end + axis * rnd.uniform(-0.002, 0.006))
            for i in range(K):
                j = (i + 1) % K
                quad = [ring[i][0], ring[j][0], inner[j], inner[i]]
                tri = [inner[i], inner[j], heart]
                if sign < 0:
                    quad, tri = quad[::-1], tri[::-1]
                m.face(quad, [euv(m.v[x]) for x in quad], ENDGRAIN, False)
                m.face(tri, [euv(m.v[x]) for x in tri], ENDGRAIN, False)
    soften(m, side_faces + list(range(first_end, len(m.f))), 66.0 if LP and n < 6 else 52.0)
    if collide:
        hull_box(m, 'wood', p0, p1, w, h, Vector(up))


def sliver(m, root, tip, across, width, thick, mat, sid, uv, sign):
    """A flat splinter, thick at the root and blunt at the tip, lying in its parent's strip"""
    root, tip = Vector(root), Vector(tip)
    d = tip - root
    length = d.length
    d.normalize()
    a = (across - d * across.dot(d)).normalized()
    b = d.cross(a)
    shape = ((1.0, 0.0), (0.45, 0.5), (-0.55, 0.42), (-1.0, 0.0), (-0.4, -0.5), (0.5, -0.42))
    rings = []
    for f, sw, st, shift in ((0.0, 1.0, 1.0, 0.0), (0.45, 0.82, 0.8, 0.06), (0.78, 0.55, 0.55, -0.05), (1.0, 0.2, 0.28, 0.08)):
        c = root + d * (length * f) + a * (width * shift)
        rings.append([m.add_v(c + a * (x * width / 2 * sw) + b * (y * thick * st)) for x, y in shape])
    u, v = uv
    first = len(m.f)
    k = len(shape)
    for j, (f0, f1) in enumerate(((0.0, 0.45), (0.45, 0.78), (0.78, 1.0))):
        for i in range(k):
            n_ = (i + 1) % k
            u0, u1 = u + i * width / k, u + (i + 1) * width / k
            m.face([rings[j][i], rings[j][n_], rings[j + 1][n_], rings[j + 1][i]],
                   [(u0, v + sign * length * f0 * 0.5), (u1, v + sign * length * f0 * 0.5), (u1, v + sign * length * f1 * 0.5), (u0, v + sign * length * f1 * 0.5)],
                   mat, False, mask=[[0, 0.1, 0.35 + 0.3 * f0]] * 2 + [[0, 0.1, 0.35 + 0.3 * f1]] * 2, strip=sid)
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        loop = ring[::-1] if flip else ring
        m.face(loop, [(u + (i % 3) * width * 0.3, v + (i // 3) * thick) for i in range(k)], mat, False, mask=[[0, 0.1, 0.6]] * k, strip=sid)
    soften(m, range(first, len(m.f)), 40.0)


def board(m, p0, p1, width, thick, seed, res=1.0, flat_up=False, **kw):
    """A sawn or split board. Its width stands upright (lagging); flat_up: lies flat (roof, floor)"""
    kw.setdefault('splits', 2)
    kw.setdefault('knots', 1)
    kw.setdefault('flats', 2)
    kw.setdefault('wave', 0.13)
    kw.setdefault('lump', 0.002)
    kw.setdefault('twist', (random.Random(int(seed * 1e9)).random() - 0.5) * 0.16)
    w, h = (width, thick) if flat_up else (thick, width)
    kw.setdefault('split_faces', (math.pi / 2, 3 * math.pi / 2) if flat_up else (0.0, math.pi))
    wood(m, p0, p1, w, h, seed, mat=WOOD_B, n=9.0, res=res, taper=0.03, **kw)


def forked_board(m, p0, p1, width, thick, seed, split_len, res=1.0, flat_up=False):
    """A board split from its far end into two tongues, each snapped off at its own length. flat_up as for board()"""
    rnd = random.Random(int(seed * 1e9))
    p0, p1 = Vector(p0), Vector(p1)
    dn = (p1 - p0).normalized()
    a, b = frame_of(p1 - p0)
    if flat_up:                                          # b: across the board's width, a: through its thickness
        a, b = b, a
    fork = p1 - dn * split_len
    board(m, p0, fork, width, thick, seed, res=res, flat_up=flat_up, broken=(0, 0.015), splits=1)
    for sg in (-1, 1):
        root = fork - dn * 0.03 + b * (sg * width * 0.27)
        tip = p1 - dn * (rnd.uniform(0.0, split_len * 0.4)) + b * (sg * (width * 0.27 + rnd.uniform(0.006, 0.022))) + a * rnd.uniform(-0.012, 0.012)
        board(m, root, tip, width * rnd.uniform(0.36, 0.46), thick * 0.92, seed * 0.5 + 0.1 * (sg + 2), res=res, flat_up=flat_up,
              broken=(0, rnd.uniform(0.04, 0.09)), splits=1, knots=0, wave=0.2)


def nail(m, at, normal, seed):
    """A forged nail: short shank, domed head, driven a little askew into the timber under it"""
    if LP and not LP['nails']:
        return
    rnd = random.Random(int(seed * 1e9))
    at, nr = Vector(at), Vector(normal).normalized()
    tilt = Vector((rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2)))
    h = seat(wood_bvh(m), at, nr)
    if h is not None:
        at = at + nr * h
    axis = (nr + tilt * 0.8).normalized()
    uv = (rnd.random(), rnd.random())
    turned(m, at, axis, [(-0.014, 0.0036), (0.0042, 0.0042)], circle(9), IRON, uv)
    turned(m, at, axis, [(0.0036, 0.0056), (0.0044, 0.0087), (0.0058, 0.0086), (0.0074, 0.0066), (0.0083, 0.0032)], circle(14), IRON, uv)


def lashing(m, centre, axis, ra, rb, turns, seed, tail=0.0, tail_from=None, res=1.0):
    """Rope wound round a piece (ra, rb: its half sizes across `axis`), with a frayed end hanging"""
    if res < 0.3:
        return
    rnd = random.Random(int(seed * 1e9))
    centre, axis = Vector(centre), Vector(axis).normalized()
    a, b = frame_of(axis, Y if abs(axis.y) < 0.9 else Z)
    if LP and not LP['rope']:
        return
    steps = int(turns * (LP['rope'] if LP else max(8, 22 * res)))
    pts = []
    for i in range(steps + 1):
        f = i / steps
        th = math.tau * turns * f
        q = superellipse(th, ra + 0.004, rb + 0.004, 3.0)
        along = (f - 0.5) * turns * 0.0145 + 0.004 * noise.noise(Vector((f * 31, seed, 0))) + 0.002 * math.sin(th)
        pts.append(centre + a * q.x + b * q.y + axis * along)
    tube(m, pts, 0.0068, 8 if res > 0.6 else 5, ROPE, caps=True)
    if tail > 0:
        start = Vector(tail_from) if tail_from else pts[-1]
        line = [start]
        for i in range(1, 9):
            f = i / 8
            line.append(start + Vector((0.012 * math.sin(f * 5 + seed * 9), 0.014 * math.sin(f * 3.4), -tail * f)))
        tube(m, [pts[-1]] + line, 0.0062, 8 if res > 0.6 else 5, ROPE, caps=True)
        tube(m, [line[-1] + Z * 0.014, line[-1] - Z * 0.004], 0.0092, 8, ROPE, caps=True)           # the knot
        for k in range(4):
            tip = line[-1] + Vector((rnd.uniform(-0.022, 0.022), rnd.uniform(-0.022, 0.022), -rnd.uniform(0.03, 0.07)))
            tube(m, [line[-1], line[-1].lerp(tip, 0.5) + Vector((rnd.uniform(-0.008, 0.008), 0, 0)), tip], 0.002, 4, ROPE, caps=True)


def litter(m, seed, n, x_range=(0.52, 0.72), y_range=(-0.5, 0.5), res=1.0):
    """Chips and broken ends of boards lying along the wall foot. Visual only"""
    rnd = random.Random(seed)
    for i in range(n):
        side = rnd.choice((-1, 1))
        c = Vector((side * rnd.uniform(*x_range), rnd.uniform(*y_range), 0.0))
        ang = math.pi / 2 + rnd.uniform(-0.5, 0.5)
        along = Vector((math.cos(ang), math.sin(ang), 0))
        big = i % 4 == 0
        half = rnd.uniform(0.07, 0.16) if big else rnd.uniform(0.018, 0.034)
        width = rnd.uniform(0.05, 0.1) if big else rnd.uniform(0.018, 0.034)
        thick = 0.02 if big else 0.011
        key, dz = rnd.random(), rnd.uniform(-0.003, 0.01)          # drawn for every level of detail alike
        if res < 0.6 and not big:
            continue
        z = thick * 0.5 + 0.003
        board(m, c - along * half + Z * z, c + along * half + Z * (z + dz), width, thick, key,
              res=res * (0.6 if big else 0.3), flat_up=True, broken=(half * 0.2, half * 0.18), splits=1 if big else 0, knots=0, flats=0)


# ---------------------------------------------------------------------------------------------------------------------
# Atlas and mask

def pack(m):
    """Shelf-packs the strips; returns {'size': metres, 'at': {strip id: (x, y)}}"""
    order = sorted(range(len(m.strips)), key=lambda i: (-m.strips[i]['h'], -m.strips[i]['w'], i))
    size = max(math.sqrt(sum(s['w'] * s['h'] for s in m.strips)) * 1.05, max(s['h'] for s in m.strips), max(s['w'] for s in m.strips))
    while True:
        x = y = shelf = 0.0
        at = {}
        for i in order:
            s = m.strips[i]
            if x + s['w'] > size:
                x, y = 0.0, y + shelf
                shelf = 0.0
            at[s['id']] = (x, y)
            x += s['w']
            shelf = max(shelf, s['h'])
        if y + shelf <= size:
            return {'size': size, 'at': at}
        size *= 1.02


def apply_layout(m, layout):
    """Strip-local metres -> atlas UVs. Lower levels of detail use the layout of LOD0"""
    size = layout['size']
    for i, sid in enumerate(m.st):
        if sid is None:
            continue
        x, y = layout['at'][m.strips[sid]['id']]
        m.uv[i] = [((x + u) / size, (y + v) / size) for u, v in m.uv[i]]
    m.atlas = size


def value_noise(np, p, seed):
    """Smooth 3D value noise 0..1 of points p (n x 3)"""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)

    def lattice(dx, dy, dz):
        h = (i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 1440662683 + seed * 1274126177
        h = (h ^ (h >> 13)) * 1103515245
        return ((h ^ (h >> 16)) & 0xffff) / 65535.0

    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * lattice(dx, dy, dz)
    return out


def bake_mask(m, px=MASK_PX):
    """RGB mask over the atlas (call after apply_layout): R mud, G damp and dark, B pale wood. Rows bottom-up, as Blender"""
    import numpy as np
    img = np.zeros((px, px, 3), np.float32)
    done = np.zeros((px, px), bool)
    hits = []
    for fi, sid in enumerate(m.st):
        if sid is None:
            continue
        tone, damp, mud_top = m.strips[sid]['look']
        ids, uvs, mk = m.f[fi], m.uv[fi], m.c[fi]
        for k in range(1, len(ids) - 1):
            tri = (0, k, k + 1)
            q = np.array([uvs[t] for t in tri]) * px
            lo = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
            hi = np.minimum(np.ceil(q.max(0)).astype(int) + 1, px - 1)
            if (hi < lo).any():
                continue
            xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            pts = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
            e1, e2 = q[1] - q[0], q[2] - q[0]
            det = e1[0] * e2[1] - e1[1] * e2[0]
            if abs(det) < 1e-9:
                continue
            rel = pts - q[0]
            w1 = (rel[:, 0] * e2[1] - rel[:, 1] * e2[0]) / det
            w2 = (e1[0] * rel[:, 1] - e1[1] * rel[:, 0]) / det
            w0 = 1 - w1 - w2
            reach = 1.0 / max(1.0, math.sqrt(abs(det)))
            inside = (w0 >= -reach) & (w1 >= -reach) & (w2 >= -reach)
            if not inside.any():
                continue
            wts = np.clip(np.stack([w0[inside], w1[inside], w2[inside]], 1), 0, 1)
            wts /= wts.sum(1, keepdims=True)
            world = wts @ np.array([tuple(m.v[ids[t]]) for t in tri])
            vm = wts @ np.array([mk[t] for t in tri], np.float64)
            hits.append((xs.ravel()[inside], ys.ravel()[inside], world, vm, np.tile((tone, damp, mud_top), (len(vm), 1))))
    if hits:
        cx, cy, world, vm, looks = (np.concatenate(c) for c in zip(*hits))
        tone, damp, mud_top = looks[:, 0], looks[:, 1], looks[:, 2]
        n1 = value_noise(np, world * 14.0, 1)
        n2 = value_noise(np, world * 47.0, 2)
        n3 = value_noise(np, world * np.array([9.0, 9.0, 3.0]), 3)
        n4 = value_noise(np, world * 130.0, 4)
        z = world[:, 2]
        # mud: caked at the foot, splashed above it, a little dust higher up
        mud = np.clip((mud_top - z) / 0.28 + (n1 - 0.55) * 2.4 + (n2 - 0.5) * 1.2, 0, 1)
        mud = np.maximum(mud, np.clip((n2 * n1 - 0.38) * 3.0, 0, 0.55))
        # damp: long dark blotches, different on every piece
        wet = np.clip((n3 - (0.78 - damp * 0.28)) * 4.5, 0, 0.85) * (0.6 + 0.4 * n4)
        # pale: worn, scratched patches; more on some pieces
        wear = np.clip((value_noise(np, world * np.array([26.0, 26.0, 7.0]), 5) - (0.86 - tone * 0.12)) * 6.0, 0, 0.5)
        r = np.maximum(vm[:, 0], mud * (1 - 0.8 * vm[:, 2]))
        g = np.maximum(vm[:, 1], wet * (1 - vm[:, 2]))
        b = np.maximum(vm[:, 2] * (0.75 + 0.4 * n4), wear)
        img[cy, cx] = np.stack([r, g, b], 1)          # where triangles share a texel the later one wins
        done[cy, cx] = True
    for _ in range(8):                       # bleed into the padding
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            take = ~done & np.roll(done, step, axis)
            img[take] = np.roll(img, step, axis)[take]
            done |= take
    return np.clip(img, 0, 1)


def prepare(m, mask_dir, layout=None):
    """Lays out the atlas and, for LOD0 (no layout given), bakes the mask to <mask_dir>/TT_Sup_<model>_MASK.png.
    Returns the layout, which the lower levels of detail must be given"""
    own = layout is None
    layout = layout or pack(m)
    apply_layout(m, layout)
    if own:
        import numpy as np
        os.makedirs(mask_dir, exist_ok=True)
        rgb = bake_mask(m)
        rgba = np.ones((MASK_PX, MASK_PX, 4), np.float32)
        rgba[..., :3] = rgb
        img = bpy.data.images.new('mask_' + m.key, MASK_PX, MASK_PX, alpha=True)
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = os.path.join(mask_dir, 'TT_Sup_%s_MASK.png' % m.key)
        img.file_format = 'PNG'
        img.save()
        bpy.data.images.remove(img)
    return layout
