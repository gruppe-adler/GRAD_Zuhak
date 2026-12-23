import os
"""TT_Room_CliffDwelling, version 2 (2026-12-22): closer to the 'desert cave dwelling' reference (ref/desert_front.png).

- The cave mouth is ONE wide arch in the cliff (3.5 m wide, crown 2.75 m). In front of the screen it flares out to a larger outer arch
  (x1.3 at the face) under an overhanging lintel.
- The cliff face is one sculpted slab (a displaced grid, no boxes): broad bulges, layered strata whose upper lips overhang, vertical
  fracture grooves that fade in and out. Fine grain (and embedded pebbles) is in the HIGH mesh only and goes into the baked normal map.
- The mouth is closed by a separate prop, Room_FrontScreen (rn_props.py): a timber frame with a door gap and plastic sheets nailed taut
  on every edge. The door itself is the user's own prop and is not built; the 'door' empty marks the threshold.
- The stove pipe runs in a bored flue from over the fire, out above the arch's left side; a soot streak runs up the face above it.
The v1 room (two rock windows with hanging tarps, box-block facade) is still there: RN_DWELL=v1.

Exec'd by rn_rooms.py into the builder's namespace (SkewRoom, extrude, ccw_plan, inset, loft, tube, sphere_bm, Spec, SHELL ...).
"""

MOUTH = dict(hw=1.75, spring_l=1.62, spring_r=1.80, crown=2.75, crown_dx=0.12)
D_SCREEN = 0.30          # the screen plane: metres out from the front wall's plane (inside the shell's 0.6 m)
D_FACE = SHELL + 0.9     # the cliff face's mean plane
FLARE = 1.15             # the outer arch: the mouth profile scaled by this at the face (fits inside the Buddha niche's foot)
DOOR = dict(u=-0.28, w=1.3, h=2.25)      # left of centre seen from outside: the wide sheet panes on the right (reference)
# the big Buddha niche carved into the outer face round the mouth (reference: lancet outline from the terrace nearly to the cliff top,
# a carved groove along its edge, a raised eroded border, broken away at the upper right; the mouth sits low inside it)
NICHE = dict(uc=0.1, hw=2.2, spring=4.6, apex=9.4, depth=0.7, rim=0.14, brk=(1.6, 8.2))      # a STANDING figure's niche: narrow and tall (user, 2026-12-22)
CLIFF_TOP = 10.2      # the door gap in the screen (u: along the wall from the mouth's centre)
# 2026-12-22 (user in Workbench: 'make the surroundings a real cliff similar to existing ones ... look at tunnel entrance cliffs'):
# RN_DWELL_CLIFF=1 builds only the room shell; the face, the niche, the terrace and the rock over the room come from a ridge cliff
# carved by Docs/blender/cliffs/prep_dwelling_cliff.py and textured by integrate_meshy_cliffs.py (like the cliff tunnel entries).
# RN_DWELL_CLIFF=0 = the hand-sculpted face slab as before. The back opening stays at floor level; the cliff is cut straight out
# behind it (user's choice), so tunnel pieces run on through the rock and leave through the cliff's back.
DWELL_CLIFF = os.environ.get('RN_DWELL_CLIFF', '1') == '1'
D_NICHE_BACK = SHELL + 0.35     # cliff mode: the niche's back plane (metres out from the front wall); the flue ends in it


def _sm01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mouth_profile(steps=24):
    """the arch, left to right over the top: (x across, z up). Slightly leaning jambs, the springing lower on the left, crown a bit right"""
    m = MOUTH
    hw = m['hw']
    pts = [(-hw - 0.03, 0.0), (-hw - 0.015, m['spring_l'] * 0.5)]
    for i in range(steps + 1):
        t = i / steps
        th = math.pi * (1 - t)
        spring = m['spring_l'] + (m['spring_r'] - m['spring_l']) * t
        x = hw * math.cos(th) + m['crown_dx'] * math.sin(th) + 0.012 * math.sin(5 * th + 0.7)
        z = spring + (m['crown'] - spring) * math.sin(th) + 0.015 * math.sin(7 * th + 1.9)
        pts.append((x, z))
    pts += [(hw + 0.01, m['spring_r'] * 0.5), (hw + 0.025, 0.0)]
    return pts


def niche_sd(u, z):
    """signed distance (about) to the niche outline in the face plane: < 0 inside"""
    m = NICHE
    x = abs(u - m['uc'])
    if z <= m['spring']:
        hw = m['hw']
    else:
        t = min(1.0, (z - m['spring']) / (m['apex'] - m['spring']))
        hw = m['hw'] * max(0.0, 1 - t ** 1.75) ** 0.72
    return max(x - hw, z - m['apex'], -z - 0.3)


# 2026-12-22 (user in Workbench: 'face geometry outside is too bumpy'): the small relief calmed. Old values: facet 0.42 / tilt 0.32 /
# 0.14, border groove 0.18, ridges 0.07, cracks 0.24, strata 0.05 + 0.15. RN_FACE_RELIEF scales all of these (1 = the new values).
RELIEF = float(os.environ.get('RN_FACE_RELIEF', '1.0'))


def cliff_face_d(u, z, cracks, flue_uz):
    """outward displacement of the face from its mean plane at (u along, z up)"""
    sd = niche_sd(u, z)
    inside = _sm01(-sd / 0.25)
    d = 0.30 * noise.noise(Vector((u * 0.28, z * 0.28, 3.1))) + 0.13 * noise.noise(Vector((u * 0.7, z * 0.7, 9.4)))
    # fracture blocks (like the tan sandstone cliff pieces): tall Voronoi cells, each a tilted facet standing in or out, a crack along
    # every cell border. Weaker on the carved panel inside the niche, so the niche reads.
    ds, cps = noise.voronoi(Vector((u * 0.95, z * 0.4, 0.37)), distance_metric='DISTANCE', exponent=2.5)
    cp = cps[0]
    h1 = (math.sin(cp[0] * 12.9898 + cp[1] * 78.233 + cp[2] * 37.719) * 43758.5453) % 1.0
    h2 = (h1 * 9.137) % 1.0
    h3 = (h1 * 5.311) % 1.0
    cu, cz = cp[0] / 0.95, cp[1] / 0.4
    facet = ((h1 - 0.5) * 0.20 + (h2 - 0.5) * 0.14 * (u - cu) + (h3 - 0.5) * 0.07 * (z - cz)) * RELIEF
    edge = ds[1] - ds[0]
    blk = 1.0 - 0.55 * inside
    d += (facet * _sm01(edge / 0.07) - 0.08 * RELIEF * math.exp(-(edge / 0.06) ** 2)) * blk
    d += 0.02 * RELIEF * (1.0 - abs(noise.noise(Vector((u * 1.3, z * 0.5, 21.0)))) * 2.0) * blk      # ridges
    plain = 0.0
    if flue_uz is not None:            # a plainer stretch round and above the flue exit, for the soot streak
        fu, fz = flue_uz
        plain = 0.7 * math.exp(-((u - fu) / 0.8) ** 2 - ((z - fz - 0.7) / 1.3) ** 2)
    # strata: layers ~1.05 m high, each one's upper lip stands out more than its foot (a small overhang under every layer)
    s = (z + 0.35 * noise.noise(Vector((u * 0.21, 1.7, 4.0)))) / 1.05
    k = math.floor(s)
    fr = s - k
    st = 0.5 + 0.5 * noise.noise(Vector((k * 1.37, u * 0.35, 6.0)))
    d += (0.04 + 0.08 * st) * RELIEF * fr ** 1.7 * (1 - plain) * (1 - 0.5 * inside)
    # vertical fracture grooves, wandering and fading in and out
    for cu, strg, ph, w in cracks:
        cuz = cu + 0.28 * noise.noise(Vector((z * 0.45, ph, 1.0)))
        on = _sm01((noise.noise(Vector((z * 0.3, ph, 2.0))) + 0.25) * 3.0)
        d -= 0.14 * RELIEF * strg * on * math.exp(-((u - cuz) / w) ** 2) * (1 - plain) * (1 - 0.45 * inside)
    # the lintel: an overhanging bulge over the outer arch
    zc = MOUTH['crown'] * FLARE
    d += 0.38 * math.exp(-((u - 0.05) / 2.1) ** 2 - ((z - (zc + 0.55)) / 0.6) ** 2)
    # the niche: the carved panel set back, a groove along its edge, a raised border outside it, eroded and broken away at the upper right
    m = NICHE
    d -= m['depth'] * inside
    d -= 0.06 * math.exp(-((sd + 0.09) / 0.05) ** 2)
    intact = _sm01((noise.noise(Vector((u * 0.6, z * 0.6, 12.0))) + 0.35) * 3.0) * (1 - math.exp(-((u - m['brk'][0]) / 0.9) ** 2 - ((z - m['brk'][1]) / 0.8) ** 2))
    d += m['rim'] * math.exp(-((sd - 0.17) / 0.13) ** 2) * intact
    # what is left of the destroyed statue: a broken body and head standing out of the niche's back, rough and incomplete
    if inside > 0.0:
        x = u - m['uc']
        wz = 0.5 + 0.32 * _sm01((z - 4.4) / 1.6) - 0.3 * _sm01((z - 7.5) / 0.35)
        body = math.exp(-(abs(x) / max(wz, 0.1)) ** 4) * _sm01((z - 3.9) / 0.5) * (1 - _sm01((z - 7.75) / 0.25))
        head = math.exp(-((x / 0.38) ** 2 + ((z - 8.25) / 0.42) ** 2))
        broken = 0.35 + 0.65 * _sm01((noise.noise(Vector((u * 0.9, z * 0.7, 31.0))) + 0.2) * 2.5)
        d += 0.55 * max(body, head) * broken * inside
    return d


# 2026-12-22 (user, from the first Workbench look: "more integratable into existing cliffs ... asymmetric and flaring outside skirts
# and bottom, like our other cliffs"): the slab is no longer a box. Its top edge falls away to both ends (left in a step, a
# buttress, right in a long slope to the ground), the face wraps back into the mountain at the ends (left deeper), and its foot
# spreads out as a scree apron that runs on below ground (not in front of the mouth, where the terrace is).
SKIRT = dict(u0=-9.0, u1=10.2, z0=-3.0, plateau=(-4.9, 5.4), apron_l=2.0, apron_r=2.8, recede_l=3.2, recede_r=2.0)


def _skirt_top(u):
    """the slab's top edge over u: CLIFF_TOP over the room, falling away to the ends (asymmetric), a little ragged"""
    pl, pr = SKIRT['plateau']
    rag = 0.18 * math.sin(u * 1.7 + 0.4) + 0.11 * math.sin(u * 4.3 + 1.9)
    if u < pl:                                    # left: a buttress step at about 2/3 height, then down to the ground
        t = (pl - u) / (pl - SKIRT['u0'])
        h = CLIFF_TOP - (CLIFF_TOP - 6.4) * _sm01(t / 0.3) - (6.4 + 0.6) * _sm01((t - 0.48) / 0.52)
    elif u > pr:                                  # right: one long falling slope
        t = (u - pr) / (SKIRT['u1'] - pr)
        h = CLIFF_TOP - (CLIFF_TOP + 0.6) * (1.0 - (1.0 - t) ** 1.6)
    else:
        return CLIFF_TOP
    return max(h + rag * min(1.0, abs(t) * 3.0), SKIRT['z0'] + 0.5)


def _skirt_d(u, z):
    """outward offset of the face from the skirts: the ends wrap back, the foot spreads out (scree apron)"""
    pl, pr = SKIRT['plateau']
    rec = 0.0
    if u < pl:
        rec = -SKIRT['recede_l'] * _sm01((pl - u) / (pl - SKIRT['u0'])) ** 0.8
    elif u > pr:
        rec = -SKIRT['recede_r'] * _sm01((u - pr) / (SKIRT['u1'] - pr)) ** 0.8
    # apron: none in front of the mouth/terrace, strongest beside it; ragged along u
    side = _sm01((abs(u - 0.1) - 2.3) / 1.8)
    amp = (SKIRT['apron_l'] if u < 0 else SKIRT['apron_r']) * side * (0.8 + 0.2 * math.sin(u * 1.3 + 0.7) + 0.12 * math.sin(u * 3.7))
    za = 1.6 + 0.6 * math.sin(u * 0.9 + 2.0)      # where the foot starts to flare
    t = max(0.0, min(1.0, (za - z) / (za - SKIRT['z0'])))
    return rec + amp * 1.5 * t ** 1.4


def cliff_slab(c, along, n, u0, u1, z0, z1, room_u, cracks, flue_uz, du=0.12, dz=0.1):
    """the cliff face as one closed solid: a displaced front grid, a back just inside the shell behind the room (deeper at the
    sides, always 0.9 m behind the front), flat-ish top following the skirt's top edge, bottom below ground and closed ends"""
    C = Vector((c.x, c.y, 0))
    a3 = Vector((along.x, along.y, 0)).normalized()
    o3 = Vector((n.x, n.y, 0)).normalized()
    nu = int(math.ceil((u1 - u0) / du))
    nz = int(math.ceil((z1 - z0) / dz))

    def d_back(u):
        lo, hi = room_u
        if u < lo:
            return 0.1 - 2.6 * _sm01((lo - u) / 0.8)
        if u > hi:
            return 0.1 - 2.6 * _sm01((u - hi) / 0.8)
        return 0.1

    bm = bmesh.new()
    F, B = [], []
    for i in range(nu + 1):
        u = u0 + (u1 - u0) * i / nu
        zt = min(z1, _skirt_top(u))
        colf, colb = [], []
        for j in range(nz + 1):
            z = z0 + (zt - z0) * j / nz
            # the face fades back to the mean plane at the slab's rim (no thin overhang at the edges)
            rim = _sm01(min(u - u0, u1 - u, zt - z) / 0.6)
            d = D_FACE + cliff_face_d(u, z, cracks, flue_uz) * rim + _skirt_d(u, z)
            if room_u[0] < u < room_u[1]:
                d = max(d, SHELL + 0.15)          # never thinner than the shell plus 15 cm over the room
            colf.append(bm.verts.new(C + a3 * u + o3 * d + Z * z))
            colb.append(bm.verts.new(C + a3 * u + o3 * min(d_back(u), d - 0.9) + Z * z))
        F.append(colf)
        B.append(colb)
    for i in range(nu):
        for j in range(nz):
            bm.faces.new((F[i][j], F[i + 1][j], F[i + 1][j + 1], F[i][j + 1]))
            bm.faces.new((B[i][j + 1], B[i + 1][j + 1], B[i + 1][j], B[i][j]))
    for i in range(nu):                         # bottom and top strips
        bm.faces.new((B[i][0], B[i + 1][0], F[i + 1][0], F[i][0]))
        bm.faces.new((F[i][nz], F[i + 1][nz], B[i + 1][nz], B[i][nz]))
    for j in range(nz):                         # the two ends
        bm.faces.new((F[0][j], F[0][j + 1], B[0][j + 1], B[0][j]))
        bm.faces.new((B[nu][j], B[nu][j + 1], F[nu][j + 1], F[nu][j]))
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def dwelling():
    r = SkewRoom('TT_Room_CliffDwelling')
    # wall 0 (P0 -> P1) is the front: long enough for the 3.5 m mouth. Walls 3..5 (the tunnel opening in wall 4) are as in v1.
    P = [(-3.0, -2.3), (2.1, -2.75), (3.3, -1.3), (3.3, 1.4), (0.9, 2.9), (-2.0, 2.6), (-3.3, 0.0)]
    H = [2.85, 2.9, 2.6, 2.55, 2.35, 2.6, 2.6]
    r.outline(P, H, crown=(0.0, 0.4, 3.05), r=0.4)
    sp = Spec()
    sp.open_to_sky_side = True
    sp.ext_scale = 0.4                 # the coarse exterior noise of the pipeline: the slab carries the big shapes already
    sp.crisp_exterior = True           # round_corners leaves the outer face alone: fracture edges stay sharp (the inside stays rounded)
    sp.pebbles = True                  # embedded pebbles in the HIGH mesh's outer face (conglomerate), baked into the normal map
    a, b, along, n = r.wall(0)
    c = a.lerp(b, 0.5)
    out = Vector((n.x, n.y, 0)).normalized()
    o2 = Vector((out.x, out.y))
    inward = -o2
    # --- the mouth: straight through the shell (scale 1.05 inside, 1.0 at the screen) and flaring to the outer arch at the face
    prof = mouth_profile()
    rp = list(reversed(prof))
    r.cut_late(loft(rp, c, out, -0.35, D_SCREEN + 0.02, 1.05, 1.0, lift=-0.012))
    if DWELL_CLIFF:      # through the shell only, 4 % over the cliff's opening: the rock rim (scale 1.0) hides the shell's end face
        r.cut_late(loft(rp, c, out, D_SCREEN - 0.02, SHELL + 0.4, 1.0, 1.04, lift=-0.012))
    else:
        r.cut_late(loft(rp, c, out, D_SCREEN - 0.02, D_FACE + 1.3, 1.0, 1.0 + (FLARE - 1.0) * (D_FACE + 1.3 - D_SCREEN) / (D_FACE - D_SCREEN), lift=-0.012))
    sp.apertures.append((Vector((c.x + out.x * 0.2, c.y + out.y * 0.2)), o2, MOUTH['hw'] + 0.1, MOUTH['crown'] + 0.2))
    # the outer arch's edge chipped and broken (reference: no clean curve): angular chunks cut out along the rim at the face, never near
    # the screen plane (the frame's reveal stays as cut)
    rch = random.Random(33)
    across3 = Vector((out.y, -out.x, 0))
    for k in range(0 if DWELL_CLIFF else 11):          # (cliff mode: the outer arch is the cliff's)
        t_ = 0.04 + 0.92 * k / 10 + rch.uniform(-0.03, 0.03)
        th = math.pi * (1 - t_)
        sc_ = FLARE * 1.02
        px = MOUTH['hw'] * math.cos(th) * sc_
        pz = (MOUTH['spring_l'] + (MOUTH['spring_r'] - MOUTH['spring_l']) * t_ + (MOUTH['crown'] - MOUTH['spring_l']) * math.sin(th)) * sc_
        if pz < 0.6:
            continue
        ch = bmesh.new()
        bmesh.ops.create_cube(ch, size=1.0)
        hx, hy, hz = rch.uniform(0.22, 0.5), rch.uniform(0.35, 0.6), rch.uniform(0.18, 0.42)
        rot = Matrix.Rotation(rch.uniform(-0.6, 0.6), 3, 'Y') @ Matrix.Rotation(rch.uniform(-0.4, 0.4), 3, 'X') @ Matrix.Rotation(th - math.pi / 2, 3, 'Y')
        for v in ch.verts:
            q = Vector((v.co.x * hx * (1 + rch.uniform(-0.25, 0.25)), v.co.y * hy, v.co.z * hz * (1 + rch.uniform(-0.25, 0.25))))
            q = rot @ q
            v.co = Vector((c.x, c.y, 0)) + across3 * (px + q.x) + out * (D_FACE + 0.15 + hy * 0.3 + q.y) + Z * (pz + q.z)
        bmesh.ops.recalc_face_normals(ch, faces=ch.faces[:])
        r.cut_late(ch)
    sc = c + o2 * D_SCREEN
    dc = sc + along * DOOR['u']
    sp.door = dict(pos=(dc.x, dc.y, 0.0), out=(out.x, out.y), width=DOOR['w'], height=DOOR['h'])
    across = Vector((out.y, -out.x))            # the profile's x axis (loft: into x Z), = the screen prop's local +X
    sp.mask_inside = (Vector((sc.x, sc.y, 0.0)), Vector((out.x, out.y, 0.0)), 0.35)   # ceiling soot layer only inside the screen
    sp.screen = dict(profile=prof, centre=(sc.x, sc.y), out=(out.x, out.y), along=(along.x, along.y), across=(across.x, across.y), d_screen=D_SCREEN,
                     door_u=DOOR['u'], door_x=(dc - sc).dot(across), door_w=DOOR['w'], door_h=DOOR['h'], c=(c.x, c.y))
    # --- the fire: inside, left of the door, 1.5 m in from the front wall
    fire = c + along * (-1.15) + inward * 1.5
    # --- the flue (as v1: bored from the ceiling over the fire up into the cliff and out of the face, 0.135 m for a 0.125 m pipe)
    FR = 0.135
    zc, zx = 2.0, 4.35
    RB = 0.22
    dist_wall = (Vector((a.x, a.y)) - Vector((fire.x, fire.y))).dot(o2)
    fu = (Vector((fire.x, fire.y)) - Vector((c.x, c.y))).dot(along)
    rng = random.Random(14)
    cracks = []
    u_ = -5.2 + rng.uniform(0.2, 0.6)
    while u_ < 5.6:          # (the cracks run the whole face height: the noise along them is in z)
        if abs(u_ - fu) > 0.7:
            cracks.append((u_, rng.uniform(0.7, 1.4), rng.uniform(0, 100), rng.uniform(0.05, 0.16)))
        u_ += rng.uniform(0.5, 1.2)
    face_at_flue = D_NICHE_BACK if DWELL_CLIFF else D_FACE + cliff_face_d(fu, zx, cracks, (fu, zx))
    d_exit = dist_wall + face_at_flue + 0.45
    # --- the cliff: the sculpted face slab, the mass over the room, the terrace in front
    room_u = (min((Vector(p) - Vector((c.x, c.y))).dot(along) for p in P) - SHELL - 0.15,
              max((Vector(p) - Vector((c.x, c.y))).dot(along) for p in P) + SHELL + 0.15)
    if not DWELL_CLIFF:
        r.add(cliff_slab(c, along, n, SKIRT['u0'], SKIRT['u1'], SKIRT['z0'], CLIFF_TOP, room_u, cracks, (fu, zx)))
    mass = [Vector((p.x + rng.uniform(-0.25, 0.25), p.y + rng.uniform(-0.25, 0.25))) for p in inset(r.corners, SHELL - 0.04)]
    DWELL_CLIFF or r.add(extrude(ccw_plan(mass), r.height + 0.22, [CLIFF_TOP + dz_ for dz_ in (-0.15, 0.05, -0.05, 0.15, -0.1, 0.05, -0.05)][:len(mass)], 0.35))
    q = [c + along * dx + o2 * dy for dx, dy in [(-3.4, D_FACE - 0.5), (3.3, D_FACE - 0.5), (3.9, D_FACE + 1.5), (2.0, D_FACE + 2.6),
                                                  (-1.2, D_FACE + 2.8), (-3.8, D_FACE + 1.6)]]
    DWELL_CLIFF or r.add(extrude(ccw_plan(q), -1.4, [0.0, 0.0, -0.18, -0.26, -0.3, -0.2], 0.14))
    q2 = [c + along * dx + o2 * dy for dx, dy in [(-4.6, D_FACE + 1.2), (4.4, D_FACE + 1.0), (4.8, D_FACE + 3.3), (0.6, D_FACE + 4.0),
                                                   (-4.2, D_FACE + 3.4)]]
    DWELL_CLIFF or r.add(extrude(ccw_plan(q2), -1.6, [-0.42, -0.5, -0.66, -0.7, -0.62], 0.14))      # the lower step of the terrace
    # --- inside: fire bowl (as v1)
    bw_ = bmesh.new()
    ring_lo = [bw_.verts.new((fire.x + 0.40 * math.cos(2 * math.pi * k / 9 + 0.3), fire.y + 0.36 * math.sin(2 * math.pi * k / 9 + 0.3), -0.16)) for k in range(9)]
    ring_hi = [bw_.verts.new((fire.x + 0.58 * math.cos(2 * math.pi * k / 9 + 0.3), fire.y + 0.53 * math.sin(2 * math.pi * k / 9 + 0.3), 0.07)) for k in range(9)]
    for k in range(9):
        k2 = (k + 1) % 9
        bw_.faces.new((ring_lo[k], ring_lo[k2], ring_hi[k2], ring_hi[k]))
    ring_md = [bw_.verts.new((fire.x + 0.20 * math.cos(2 * math.pi * k / 9 + 0.3), fire.y + 0.18 * math.sin(2 * math.pi * k / 9 + 0.3), -0.16)) for k in range(9)]
    cen = bw_.verts.new((fire.x, fire.y, -0.16))
    for k in range(9):
        k2 = (k + 1) % 9
        bw_.faces.new((cen, ring_md[k2], ring_md[k]))
        bw_.faces.new((ring_md[k], ring_md[k2], ring_lo[k2], ring_lo[k]))
    bw_.faces.new(ring_hi)
    bmesh.ops.recalc_face_normals(bw_, faces=bw_.faces[:])
    r.cut_late(bw_)
    sp.fire = (fire.x, fire.y, 0.0)
    p_top = Vector((fire.x, fire.y, zx))
    path = [Vector((fire.x, fire.y, zc)), p_top - Z * RB]
    for k in range(1, 7):
        ang = math.radians(90 * k / 6)
        path.append(p_top - Z * RB + Z * (RB * math.sin(ang)) + out * (RB * (1 - math.cos(ang))))
    path.append(Vector((fire.x + out.x * d_exit, fire.y + out.y * d_exit, zx)))
    for q0, q1 in zip(path[:-1], path[1:]):
        if (q1 - q0).length > 1e-3:
            r.cut_late(tube([q0, q1], FR))
    for qq in path[1:-1]:
        r.cut_late(sphere_bm(qq, FR))
    sp.flue = dict(radius=FR, points=[tuple(qq) for qq in path], out=(out.x, out.y), d_exit=d_exit, zc=zc, zx=zx, bend_r=RB, origin=(fire.x, fire.y, zc))
    yaw_out = math.degrees(math.atan2(-out.x, out.y))
    sp.props.append(dict(model='Room_FrontScreen', pos=(sc.x, sc.y, 0.0), yaw=yaw_out, size=(3.6, 0.2, 2.8), abs=True,
                         note='timber frame in the mouth, door gap, plastic sheets nailed taut on every edge (the door is the user\'s own prop)'))
    sp.props.append(dict(model='Room_StovePipe', pos=(fire.x, fire.y, zc), yaw=yaw_out, size=(0.3, 0.3, 0.3), abs=True,
                         note='bent sheet-metal stove pipe, runs in the bored flue from over the fire to outside the cliff face'))
    # --- soot
    sp.dirt_blobs.append((Vector((fire.x, fire.y, 2.6)), 2.0, 1.0))
    sp.dirt_blobs.append((Vector((fire.x, fire.y, 3.0)), 1.0, 1.0))
    sp.dirt_blobs.append((Vector((fire.x, fire.y, 0.0)), 1.0, 0.8))
    ex = Vector((fire.x, fire.y)) + o2 * (dist_wall + face_at_flue)
    # the smoke leaves the pipe's cap ~0.75 m above the exit: the plume starts there, black and wide, and climbs the niche (reference)
    sp.dirt_streak = (Vector((ex.x, ex.y, zx + 0.55)), out, Vector((along.x, along.y, 0)).normalized(), 4.2)
    sp.streak_width = (0.5, 0.32)
    sp.streak_diffuse = True                     # user 2026-12-22: soot plume diffuse, not streaked blobs
    sp.dirt_blobs.append((Vector((ex.x, ex.y, zx + 0.8)), 0.95, 0.8))          # a soft cloud right over the cap
    sp.mask_soot.append((Vector((fire.x, fire.y, 2.7)), 1.9))
    sp.mask_soot.append((Vector((fire.x, fire.y, 0.0)), 1.1))
    r.ledge(2, 0.15, 0.82, 1.0, 0.4, 0.07)
    r.ledge(5, 0.2, 0.78, 0.7, 0.28, 0.05)
    r.niche(3, 0.5, 0.36, 1.2, 0.42, 0.25)
    r.niche(6, 0.5, 0.5, 1.0, 0.55, 0.32)
    r.niche(5, 0.5, 0.4, 1.2, 0.45, 0.25)
    for i, t, z in ((3, 0.5, 1.4), (6, 0.5, 1.3), (5, 0.5, 1.4)):
        qq = wall_pt(r, i, t)
        nn = r.wall(i)[3]
        sp.mask_niches.append((Vector((qq.x + nn.x * 0.2, qq.y + nn.y * 0.2, z)), 0.7))
    r.opening(4, 0.5)
    sp.props.append(dict(model='Room_FireRing', pos=(fire.x, fire.y, 0.0), yaw=0.0, size=(1.2, 1.2, 0.2), note='stone ring round the fire bowl'))
    # 2026-12-22 (user: 'yes, add it'): the bunk beside the rock bench on the right wall, long side along it. Chosen by a free-spot search
    # against the built LOD0: no contact above 10 cm, 1.7 m off the line mouth -> tunnel opening, 2.8 m from the fire.
    sp.props.append(dict(model='Room_BunkLog', pos=(1.8, 0.5, 0.0), yaw=0.0, size=(1.12, 2.2, 1.84), note='timber bunk beside the rock bench'))
    sp.interior_pts = [(-1.8, -0.9, 1.2), (1.9, -0.6, 1.2), (-1.4, 1.6, 1.2), (1.9, 1.6, 1.2), (0.1, 1.0, 1.2), (-2.4, 0.0, 1.2), (0.9, -1.6, 1.2)]
    inn = c + inward * 2.6
    sp.camera = dict(overview=((inn.x + along.x * 1.5, inn.y + along.y * 1.5, 1.55), (c.x, c.y, 1.3)), overview2=((2.1, -1.0, 1.5), (-2.0, 1.0, 1.0)))
    sp.mouth = (c, out, along)
    sp.cliff = dict(mode=DWELL_CLIFF, outline=[list(p) for p in P], heights=H, crown=3.05, shell=SHELL, c=(c.x, c.y), out=(out.x, out.y),
                    along=(along.x, along.y), mouth=[list(q) for q in prof], niche=NICHE, niche_back=D_NICHE_BACK, flue=[tuple(qq) for qq in path],
                    flue_r=FR, ring=dict(hw=0.80, H=2.32, r=0.30, shell=0.6))
    sp.flue_exit_dir = out
    return r, sp
