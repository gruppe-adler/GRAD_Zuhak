"""Room recipes for rw_room.py: the big, room-specific forms (geometry on the engine model) and where the room's story marks go
(soot, slump, worn paths). exec'd by rw_room.py, which supplies Vector, mn (mathutils.noise), smoothstep, clamp01.

Room space = the kit builder's: X across, Y deep, Z up, floor at 0 (tunnelkit_build_rooms.py).
  warp(p)     the big forms: a smooth displacement field (Vector, metres) for every inside vertex. Keep its slope well under 1
              (amplitude / radius < ~0.5) and it can not fold the surface
  protect(p)  0..1, how much generic relief / corner rounding a spot takes (narrow features stay readable)
  plaster, soot, slump, worn: 0..1 fields for the baked detail and the mask
Each recipe is a dict of plain functions; anything missing falls back to the defaults at the end."""


def bump2(p, cx, cy, r):
    """1 at (cx, cy), 0 from r on, smooth (horizontal distance)"""
    d2 = ((p.x - cx) ** 2 + (p.y - cy) ** 2) / (r * r)
    return (1.0 - d2) ** 2 if d2 < 1.0 else 0.0


def bump3(p, c, rh, rv):
    """ellipsoid bump: rh horizontal, rv vertical radius"""
    d2 = ((p.x - c[0]) ** 2 + (p.y - c[1]) ** 2) / (rh * rh) + (p.z - c[2]) ** 2 / (rv * rv)
    return (1.0 - d2) ** 2 if d2 < 1.0 else 0.0


def seg_d(p, a, b):
    """horizontal distance from p to the segment a-b"""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p.x - ax) * dx + (p.y - ay) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(p.x - ax - t * dx, p.y - ay - t * dy)


def path_d(p, pts):
    return min(seg_d(p, pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def in_box(p, lo, hi, soft=0.15):
    """1 inside the box, fading to 0 over 'soft' metres outside"""
    w = 1.0
    for i in range(3):
        d = max(lo[i] - p[i], p[i] - hi[i], 0.0)
        w = min(w, 1.0 - smoothstep(0.0, soft, d))
    return w


# ---------------------------------------------------------------------------------------------------------------------
# Kitchen: hall 4.4 x 4.0 x 2.5 (x -2.2..2.2, y -2..2). Doors S (x -0.9) and W (y -0.7). Hearth on the N wall (x -1.9..0.5),
# tandoor plinth NE (x 0.95..2.3, y 0.95..2.1), smoke shaft over the hearth (-0.8, 1.55), water-jar recess in the E wall at y -0.7.
# Story: years of cooking smoke (soot over the fires, a smoke-cut vault over the hearth and tandoor), a slumped SE corner where
# the earth came down (scar above, a heap at the foot, broken clods on the floor), the E wall leaning in at the top, the S wall
# dug out further in its east half, worn paths from both doors to the hearth.

def k_warp(p):
    """the kitchen's big forms as one smooth displacement field (metres), applied to every inside vertex: a field whose slope
    stays well under 1 can not fold the surface over, whatever it hits (walls, the hearth's sides, the fillets)"""
    d = Vector()
    up = smoothstep(1.6, 2.3, p.z) * (1.0 - smoothstep(2.9, 3.3, p.z))          # the ceiling band (not the shaft)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)                                      # the floor band
    # ceiling: the vault over hearth and tandoor (off centre), a pocket NW, sagging over the slump, a low belly south
    d.z += up * (0.20 * bump2(p, 0.6, 0.9, 1.8) + 0.07 * bump2(p, -1.6, 1.3, 0.9)
                 - 0.11 * bump2(p, 1.55, -1.5, 1.0) - 0.05 * bump2(p, -0.2, -0.6, 0.8))
    # floor: the heap of fallen earth before the slump, a spill before the water-jar recess, worn paths from both doors
    worn = min(path_d(p, [(-0.9, -2.0), (-0.85, 0.75)]), path_d(p, [(-2.2, -0.7), (-0.85, 0.75), (1.55, 0.55)]))
    d.z += low * (0.13 * bump2(p, 1.8, -1.55, 0.85) + 0.05 * bump2(p, 2.05, 0.2, 0.6)
                  - 0.03 * (1.0 - smoothstep(0.0, 0.55, worn)))
    # walls
    d.x -= 0.15 * smoothstep(0.9, 2.5, p.z) * smoothstep(1.0, 2.0, p.x) * (1.0 - smoothstep(0.6, 1.4, abs(p.y - 0.6)))  # E wall leans in
    d.y -= 0.20 * bump2(p, 1.05, -2.0, 1.25) * (1.0 - smoothstep(1.6, 2.6, p.z))          # S wall dug further out, east half
    b = bump3(p, (-2.2, 2.0, 1.2), 1.35, 1.6)                                               # NW corner dug round and wide
    d.x -= 0.16 * b
    d.y += 0.16 * b
    d.y += 0.14 * bump3(p, (-0.8, 2.0, 1.55), 0.85, 0.7)                                   # smoke hood over the fire mouths
    d.x += 0.08 * bump3(p, (-2.2, 1.0, 1.7), 0.7, 0.8)                                     # W wall bellies in, high up
    s_ = bump3(p, (2.2, -1.75, 1.75), 0.75, 0.6)                                            # slump: the scar where it broke away
    d.x += 0.17 * s_
    d.y -= 0.05 * s_
    h_ = bump3(p, (2.2, -1.7, 0.4), 0.85, 0.55)                                             # and the heap at its foot
    d.x -= 0.25 * h_
    d.y += 0.05 * h_
    return d


def k_protect(p):
    """0..1: how much of the generic noise / rounding a spot takes (the fire mouths, pot holes and tandoor pit stay readable)"""
    w = 1.0
    w = min(w, 1.0 - 0.75 * in_box(p, (-1.95, 1.1, 0.0), (0.55, 2.15, 0.9), 0.2))
    w = min(w, 1.0 - 0.7 * in_box(p, (0.9, 0.9, 0.0), (2.35, 2.15, 0.7), 0.2))
    w = min(w, 1.0 - 0.85 * in_box(p, (-1.1, 1.25, 2.05), (-0.5, 1.85, 4.6), 0.1))     # the smoke shaft (r 0.22)
    w = min(w, 1.0 - 0.5 * in_box(p, (2.2, -1.35, 0.0), (2.9, -0.05, 1.3), 0.15))      # the water-jar recess
    return w


def k_plaster(p):
    """0..1: mud-plastered surfaces (hearth, tandoor plinth): no pick marks"""
    return max(in_box(p, (-1.95, 1.1, -0.1), (0.55, 2.15, 0.62), 0.06), in_box(p, (0.9, 0.9, -0.1), (2.35, 2.15, 0.45), 0.06))


def k_soot(p, n):
    """0..1 soot: over the fire mouths and pot holes, up the smoke hood, round the shaft, over the tandoor, in the vault"""
    s = 0.0
    s = max(s, smoothstep(1.1, 0.0, math.hypot(p.x + 0.8, (p.z - 1.4) * 0.6)) * smoothstep(1.2, 1.9, p.y))   # N wall over the hearth
    s = max(s, smoothstep(2.0, 0.2, math.hypot(p.x + 0.8, p.y - 1.55)) * smoothstep(1.9, 2.5, p.z))           # ceiling round the shaft
    s = max(s, smoothstep(1.6, 0.2, math.hypot(p.x - 1.55, p.y - 1.5)) * smoothstep(1.8, 2.5, p.z))           # ceiling over the tandoor
    s = max(s, in_box(p, (-1.05, 1.3, 2.0), (-0.55, 1.8, 4.5), 0.05))                                          # inside the shaft
    s = max(s, in_box(p, (1.2, 1.15, -0.2), (1.9, 1.85, 0.45), 0.03) * smoothstep(0.42, 0.2, p.z))            # tandoor pit
    for x in (-1.35, -0.25):                                                                                    # pot holes, fire mouths
        s = max(s, in_box(p, (x - 0.24, 1.38, 0.2), (x + 0.24, 1.86, 0.56), 0.04))
        s = max(s, in_box(p, (x - 0.2, 1.1, 0.0), (x + 0.2, 1.7, 0.4), 0.05))
    s = max(s, 0.35 * smoothstep(1.9, 2.5, p.z))                                                               # lamp and cooking smoke everywhere
    return clamp01(s)


def k_slump(p):
    """0..1: the broken earth of the slump (scar and heap): rough, cracked, clods"""
    return clamp01(max(bump3(p, (2.2, -1.75, 1.7), 0.95, 0.8), bump3(p, (2.1, -1.65, 0.3), 1.1, 0.7), bump2(p, 1.8, -1.55, 0.95) * smoothstep(0.5, 0.1, p.z)))


def k_worn(p):
    """0..1: trodden floor (darker compacted dust) along the paths"""
    worn = min(path_d(p, [(-0.9, -2.0), (-0.85, 0.75)]), path_d(p, [(-2.2, -0.7), (-0.85, 0.75), (1.55, 0.55)]))
    return 1.0 - smoothstep(0.1, 0.7, worn)


# ---------------------------------------------------------------------------------------------------------------------
# Guardpost: hall ~5.2 x 5.2 x 2.55 (x -2.6..2.6, y -2.6..2.6) with a central baffle wall at y ~ 0 (x -2.6..1.15).
# Doors S (x -1.2, y -2.6) and N (x -1.2, y 2.6). Pow_Lamp at (1.325, 0.228, 2.111) near the baffle nose.
# Story: a busy choke-point watch room. Guards wore a deep curved path from S door around the baffle nose to N door;
# the NE watch bay is dug wider and higher into a vault; the SW entry ceiling sags; the SE corner has a minor slump
# scar and rubble heap; the baffle nose is battered and rubbed smooth at shoulder height; lamp soot stains the ceiling
# and upper baffle nose around Pow_Lamp.

def gp_warp(p):
    d = Vector()
    up = smoothstep(1.6, 2.3, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    # ceiling: higher watch vault in NE bay, sag in SW entry and slight sag in NW bay
    d.z += up * (0.18 * bump2(p, 1.3, 1.1, 1.6) - 0.12 * bump2(p, -1.4, -1.5, 1.2) - 0.07 * bump2(p, -1.5, 1.5, 1.0))
    # floor: worn patrol path curving around the baffle nose, SE rubble heap, NW corner rise
    worn = path_d(p, [(-1.2, -2.5), (0.3, -1.45), (1.85, -0.55), (1.85, 0.55), (0.3, 1.45), (-1.2, 2.5)])
    d.z += low * (0.11 * bump2(p, 2.0, -2.0, 0.9) + 0.07 * bump2(p, -2.1, 2.0, 0.8)
                  - 0.035 * (1.0 - smoothstep(0.0, 0.6, worn)))
    # walls: NE bay dug wider, SE wall leans in at top, W wall bellies in SW and dug out in NW
    d.x += 0.18 * bump3(p, (2.6, 1.35, 1.2), 1.2, 1.3)
    d.x -= 0.12 * smoothstep(1.0, 2.5, p.z) * smoothstep(1.2, 2.4, p.x) * (1.0 - smoothstep(0.6, 1.4, abs(p.y + 1.2)))
    d.x += 0.11 * bump3(p, (-2.6, -1.3, 1.35), 0.9, 1.0)
    d.x -= 0.14 * bump3(p, (-2.6, 1.25, 1.15), 1.0, 1.1)
    # SE slump scar above the floor heap
    s_ = bump3(p, (2.5, -2.0, 1.7), 0.8, 0.65)
    d.x += 0.15 * s_
    d.y -= 0.05 * s_
    # baffle south face spall/hollow and battered nose
    d.y += 0.12 * bump3(p, (-0.3, -0.35, 1.35), 0.85, 0.7)
    d.x -= 0.09 * bump3(p, (1.15, 0.0, 1.2), 0.65, 0.9)
    return d


def gp_protect(p):
    # keep the baffle nose readable without over-flattening
    return 1.0 - 0.35 * bump3(p, (1.15, 0.0, 1.2), 0.5, 0.8)


def gp_soot(p, n):
    # concentrated around Pow_Lamp (1.325, 0.228, 2.111) on ceiling and upper baffle nose, plus faint ceiling smoke
    d_lamp = math.hypot(p.x - 1.325, p.y - 0.228)
    s = smoothstep(1.8, 0.15, d_lamp) * smoothstep(1.7, 2.45, p.z)
    s = max(s, smoothstep(1.2, 0.2, math.hypot(p.x - 1.2, p.y - 0.0)) * smoothstep(1.4, 2.2, p.z) * 0.7)
    s = max(s, 0.28 * smoothstep(1.95, 2.55, p.z))
    return clamp01(s)


def gp_slump(p):
    return clamp01(max(bump3(p, (2.5, -2.0, 1.7), 0.95, 0.8),
                       bump2(p, 2.0, -2.0, 0.95) * smoothstep(0.55, 0.1, p.z),
                       bump3(p, (-0.3, -0.35, 1.35), 0.75, 0.65)))


def gp_worn(p):
    worn = path_d(p, [(-1.2, -2.5), (0.3, -1.45), (1.85, -0.55), (1.85, 0.55), (0.3, 1.45), (-1.2, 2.5)])
    return 1.0 - smoothstep(0.15, 0.75, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room: 6.0 x 6.0 x 3.0 central junction hall. Doors S (-1.5, -3.0), E (3.0, 1.5), N (1.8, 3.0).
# Lamp (2.851, -0.674, 2.8). Story: early central hub enlarged unevenly; high NW vault, heavy SE sag, wide dug W belly,
# leaning S wall, SW slump scar + heap, deeply worn Y-shaped foot paths between all 3 doors, soot over lamp & W wall.

def rm_warp(p):
    d = Vector()
    up = smoothstep(2.0, 2.8, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.22 * bump2(p, -1.1, 1.0, 2.1) - 0.15 * bump2(p, 1.6, -1.5, 1.5) + 0.08 * bump2(p, 1.4, 1.6, 1.2))
    worn = min(path_d(p, [(-1.5, -2.9), (-0.1, -0.2), (1.8, 2.9)]),
               path_d(p, [(-0.1, -0.2), (2.9, 1.5)]))
    d.z += low * (0.13 * bump2(p, -2.4, -2.3, 1.0) + 0.08 * bump2(p, 2.3, -2.1, 1.0)
                  - 0.04 * (1.0 - smoothstep(0.0, 0.65, worn)))
    d.x -= 0.21 * bump3(p, (-3.0, 0.5, 1.4), 1.4, 1.3)
    d.y += 0.14 * smoothstep(1.2, 2.9, p.z) * smoothstep(-1.5, -2.8, p.y) * (1.0 - smoothstep(0.8, 1.8, abs(p.x - 1.2)))
    d.x += 0.12 * bump3(p, (3.0, -1.3, 1.6), 1.0, 1.1)
    s_ = bump3(p, (-2.85, -2.25, 1.8), 0.9, 0.7)
    d.x -= 0.17 * s_
    d.y -= 0.06 * s_
    h_ = bump3(p, (-2.75, -2.25, 0.4), 0.95, 0.6)
    d.x += 0.22 * h_
    return d


def rm_soot(p, n):
    s = smoothstep(2.0, 0.2, math.hypot(p.x - 2.851, p.y + 0.674)) * smoothstep(2.0, 2.9, p.z)
    s = max(s, smoothstep(1.8, 0.2, math.hypot(p.x + 2.2, p.y - 0.6)) * smoothstep(1.6, 2.9, p.z) * 0.75)
    s = max(s, 0.25 * smoothstep(2.3, 3.0, p.z))
    return clamp01(s)


def rm_slump(p):
    return clamp01(max(bump3(p, (-2.85, -2.25, 1.8), 1.0, 0.85),
                       bump2(p, -2.4, -2.3, 1.1) * smoothstep(0.55, 0.1, p.z)))


def rm_worn(p):
    worn = min(path_d(p, [(-1.5, -2.9), (-0.1, -0.2), (1.8, 2.9)]),
               path_d(p, [(-0.1, -0.2), (2.9, 1.5)]))
    return 1.0 - smoothstep(0.15, 0.8, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Aid: skew 7-sided aid post, 2 recessed patient beds (NE wall 2, SE wall 4), water/basin niche (W wall 6).
# Doors S (-0.65, -2.85), NE (1.37, 2.61), W (-3.25, 0.80). Lamp (1.163, 2.713, 2.111).
# Story: underground casualty station; central stretcher vault, low sag over W basin, mud-plastered beds, damp W seepage.

def aid_warp(p):
    d = Vector()
    up = smoothstep(1.65, 2.35, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.16 * bump2(p, 0.0, -0.2, 1.8) - 0.11 * bump2(p, -2.5, -0.9, 1.2) - 0.08 * bump2(p, 1.4, -1.6, 1.1))
    worn = min(path_d(p, [(-0.65, -2.7), (-0.3, -0.2), (-3.1, 0.75)]),
               path_d(p, [(-0.3, -0.2), (1.3, 2.5)]))
    d.z += low * (0.10 * bump2(p, -2.8, -1.1, 0.9) + 0.06 * bump2(p, 1.7, -1.8, 0.85)
                  - 0.035 * (1.0 - smoothstep(0.0, 0.6, worn)))
    s_ = bump3(p, (-3.1, -1.2, 1.2), 0.9, 0.75)
    d.x -= 0.14 * s_
    d.y -= 0.05 * s_
    d.x += 0.12 * bump3(p, (2.6, 0.6, 1.35), 0.9, 0.9)
    return d


def aid_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.7 * in_box(p, (-3.9, -1.2, 0.4), (-2.6, 0.2, 1.6), 0.2))      # W basin niche
    w = min(w, 1.0 - 0.65 * in_box(p, (1.5, -2.0, 0.0), (4.2, 1.6, 1.9), 0.25))      # E bed bay
    w = min(w, 1.0 - 0.65 * in_box(p, (-3.0, 1.5, 0.0), (0.6, 3.8, 1.9), 0.25))      # N bed bay
    return w


def aid_plaster(p):
    return max(in_box(p, (1.7, -1.6, 0.35), (3.8, 1.2, 0.65), 0.08),
               in_box(p, (-2.6, 1.7, 0.35), (0.3, 3.4, 0.65), 0.08),
               in_box(p, (-3.8, -1.0, 0.7), (-2.8, 0.0, 1.0), 0.08))


def aid_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 1.163, p.y - 2.713)) * smoothstep(1.65, 2.45, p.z)
    s = max(s, 0.26 * smoothstep(1.95, 2.55, p.z))
    return clamp01(s)


def aid_slump(p):
    return clamp01(max(bump3(p, (-3.1, -1.2, 1.2), 0.95, 0.8),
                       bump2(p, -2.8, -1.1, 0.95) * smoothstep(0.5, 0.1, p.z)))


def aid_worn(p):
    worn = min(path_d(p, [(-0.65, -2.7), (-0.3, -0.2), (-3.1, 0.75)]),
               path_d(p, [(-0.3, -0.2), (1.3, 2.5)]))
    return 1.0 - smoothstep(0.15, 0.75, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Ambush: skew 7-sided fighting chamber, crooked 2-segment baffle wall (-3.35,-0.35)->(-0.5,0.25)->(1.8,-0.15),
# 2 firing slits. Doors S (-0.2,-3.3), NE (1.46,3.01), NW (-1.2,3.10). Lamp (1.539, 0.369, 2.113).
# Story: battle-scarred kill-box; low S kill-zone ceiling, higher N defenders' gallery, battered baffle south face, SW collapse.

def amb_warp(p):
    d = Vector()
    up = smoothstep(1.65, 2.35, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.18 * bump2(p, -0.2, 1.8, 1.8) - 0.13 * bump2(p, -0.5, -1.8, 1.6) + 0.08 * bump2(p, 2.3, -0.2, 1.1))
    worn = min(path_d(p, [(-1.2, 3.0), (0.1, 1.6), (1.45, 2.9)]),
               path_d(p, [(1.45, 2.9), (2.45, 0.0), (1.6, -1.8), (-0.2, -3.2)]))
    d.z += low * (0.13 * bump2(p, -2.3, -1.9, 0.95) + 0.07 * bump2(p, 2.7, -1.1, 0.8)
                  - 0.038 * (1.0 - smoothstep(0.0, 0.6, worn)))
    s_ = bump3(p, (-2.6, -2.0, 1.5), 0.95, 0.75)
    d.x -= 0.16 * s_
    d.y -= 0.08 * s_
    d.y += 0.11 * bump3(p, (-1.2, -0.4, 1.05), 0.9, 0.65)
    d.x += 0.14 * bump3(p, (3.2, -0.4, 1.3), 1.0, 1.0)
    return d


def amb_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.8 * in_box(p, (-2.4, -0.7, 1.15), (1.5, 0.7, 1.8), 0.18))     # firing slits
    w = min(w, 1.0 - 0.5 * in_box(p, (-3.3, 0.5, 0.3), (-2.3, 2.0, 1.3), 0.15))      # ammo niche
    return w


def amb_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 1.539, p.y - 0.369)) * smoothstep(1.65, 2.45, p.z)
    s = max(s, smoothstep(1.6, 0.2, math.hypot(p.x - 0.0, p.y - 1.6)) * smoothstep(1.85, 2.5, p.z) * 0.65)
    s = max(s, 0.30 * smoothstep(1.95, 2.55, p.z))
    return clamp01(s)


def amb_slump(p):
    return clamp01(max(bump3(p, (-2.6, -2.0, 1.5), 1.0, 0.85),
                       bump2(p, -2.3, -1.9, 1.0) * smoothstep(0.55, 0.1, p.z),
                       bump3(p, (-1.2, -0.4, 1.05), 0.85, 0.65)))


def amb_worn(p):
    worn = min(path_d(p, [(-1.2, 3.0), (0.1, 1.6), (1.45, 2.9)]),
               path_d(p, [(1.45, 2.9), (2.45, 0.0), (1.6, -1.8), (-0.2, -3.2)]))
    return 1.0 - smoothstep(0.15, 0.75, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Armory: 5.2 x 4.8 x 2.5, 1 door S (1.2,-2.4), 3 N bays (x -1.65,0,1.65), 2 W bays (y -1.0,0.75), E bench.
# Lamp (2.397, -1.47, 2.303). Story: munitions store; arched central loading ceiling, SW sag & wall scar, mud-plastered bench,
# crate-drag ruts fanning from S door to bays & E workbench.

def arm_warp(p):
    d = Vector()
    up = smoothstep(1.65, 2.35, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.17 * bump2(p, 0.2, 0.3, 1.8) - 0.12 * bump2(p, -1.7, -1.8, 1.2) + 0.07 * bump2(p, 1.6, 1.2, 1.0))
    worn = min(path_d(p, [(1.2, -2.3), (0.3, 0.0), (0.0, 2.2)]),
               path_d(p, [(0.3, 0.0), (-2.3, 0.2)]),
               path_d(p, [(1.2, -2.3), (1.6, 0.5)]))
    d.z += low * (0.11 * bump2(p, -1.9, -1.9, 0.9) + 0.06 * bump2(p, 1.8, 1.9, 0.7)
                  - 0.04 * (1.0 - smoothstep(0.0, 0.65, worn)))
    s_ = bump3(p, (-2.1, -2.25, 1.55), 0.85, 0.7)
    d.y -= 0.15 * s_
    d.x -= 0.06 * s_
    d.x += 0.12 * bump3(p, (2.6, -1.5, 1.45), 0.8, 0.9)
    return d


def arm_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.7 * in_box(p, (-2.5, 2.3, 0.0), (2.5, 3.9, 2.3), 0.18))       # 3 N bays
    w = min(w, 1.0 - 0.7 * in_box(p, (-4.1, -1.8, 0.0), (-2.5, 1.6, 2.3), 0.18))     # 2 W bays
    w = min(w, 1.0 - 0.75 * in_box(p, (1.95, -1.0, 0.0), (2.75, 2.2, 0.88), 0.12))   # E workbench
    return w


def arm_plaster(p):
    return in_box(p, (1.98, -0.95, 0.62), (2.75, 2.15, 0.82), 0.05)


def arm_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 2.397, p.y + 1.47)) * smoothstep(1.75, 2.45, p.z)
    s = max(s, smoothstep(1.5, 0.2, math.hypot(p.x - 2.0, p.y - 0.5)) * smoothstep(1.8, 2.5, p.z) * 0.6)
    s = max(s, 0.25 * smoothstep(1.95, 2.55, p.z))
    return clamp01(s)


def arm_slump(p):
    return clamp01(max(bump3(p, (-2.1, -2.25, 1.55), 0.95, 0.8),
                       bump2(p, -1.9, -1.9, 0.95) * smoothstep(0.5, 0.1, p.z)))


def arm_worn(p):
    worn = min(path_d(p, [(1.2, -2.3), (0.3, 0.0), (0.0, 2.2)]),
               path_d(p, [(0.3, 0.0), (-2.3, 0.2)]),
               path_d(p, [(1.2, -2.3), (1.6, 0.5)]))
    return 1.0 - smoothstep(0.15, 0.75, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Barracks: bent 8-sided L-dormitory (x -5..4.6, y -2.5..3.8), 3 sleeping ledges, 4 lamp niches.
# Doors W (-4.85,-0.45), S (-3.1,-2.2), NE (3.4,2.95). Lamp (-4.78, -1.506, 2.113).
# Story: bent dormitory dug around a hard-rock inner rib at (0.5, 1.5); outer SE bend vaulted wider & higher, mud-plastered
# sleeping ledges, deeply trodden S-curve walkway, soot over all 4 niches & W lamp.

def bar_warp(p):
    d = Vector()
    up = smoothstep(1.65, 2.35, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.18 * bump2(p, 1.4, -0.4, 2.0) - 0.11 * bump2(p, -3.5, -0.4, 1.4) + 0.10 * bump2(p, 2.5, 2.0, 1.4))
    worn = min(path_d(p, [(-4.7, -0.45), (-2.4, -0.8), (0.4, -0.5), (2.2, 1.3), (3.3, 2.85)]),
               path_d(p, [(-3.1, -2.1), (-2.4, -0.8)]))
    d.z += low * (0.09 * bump2(p, 0.5, 1.1, 0.9) + 0.08 * bump2(p, -1.2, -2.1, 0.85)
                  - 0.04 * (1.0 - smoothstep(0.0, 0.6, worn)))
    # inner rock rib bulges slightly into room; outer SE bend dug wider
    rib = bump3(p, (0.5, 1.5, 1.25), 0.9, 1.0)
    d.x += 0.09 * rib
    d.y -= 0.11 * rib
    d.x += 0.16 * bump3(p, (2.2, -1.1, 1.3), 1.1, 1.1)
    d.y -= 0.12 * bump3(p, (1.8, -1.3, 1.3), 1.1, 1.1)
    return d


def bar_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.7 * in_box(p, (-4.9, 0.0, 0.0), (-1.4, 1.2, 0.65), 0.15))     # W inner ledge
    w = min(w, 1.0 - 0.7 * in_box(p, (0.3, 1.0, 0.0), (2.8, 3.6, 0.65), 0.15))       # E inner ledge
    w = min(w, 1.0 - 0.7 * in_box(p, (0.2, -2.4, 0.0), (2.8, -0.4, 0.65), 0.15))     # SE outer ledge
    return w


def bar_plaster(p):
    return max(in_box(p, (-4.8, 0.1, 0.32), (-1.5, 1.1, 0.52), 0.06),
               in_box(p, (0.4, 1.1, 0.32), (2.6, 3.4, 0.52), 0.06),
               in_box(p, (0.3, -2.3, 0.32), (2.6, -0.5, 0.52), 0.06))


def bar_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x + 4.78, p.y + 1.506)) * smoothstep(1.65, 2.45, p.z)
    for cx, cy in ((-2.6, 0.8), (-3.9, 0.9), (1.4, 2.5), (1.3, -1.6)):
        s = max(s, smoothstep(0.9, 0.15, math.hypot(p.x - cx, p.y - cy)) * smoothstep(1.3, 2.35, p.z) * 0.7)
    s = max(s, 0.25 * smoothstep(1.95, 2.55, p.z))
    return clamp01(s)


def bar_slump(p):
    return clamp01(bump3(p, (0.5, 1.5, 1.25), 1.0, 0.9))


def bar_worn(p):
    worn = min(path_d(p, [(-4.7, -0.45), (-2.4, -0.8), (0.4, -0.5), (2.2, 1.3), (3.3, 2.85)]),
               path_d(p, [(-3.1, -2.1), (-2.4, -0.8)]))
    return 1.0 - smoothstep(0.15, 0.75, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Cache: squeezed skew 6-sided weapons cache, 5 angled raised-floor recesses + bench.
# Doors S (0.08,-2.85), NE (2.52,1.81), NW (-2.61,1.13). Lamp (2.311, -0.389, 2.112).
# Story: tight smuggling cache; low W ceiling, higher E bench vault, dry SE wall slump scar + scree, narrow worn paths.

def cac_warp(p):
    d = Vector()
    up = smoothstep(1.6, 2.3, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.17 * bump2(p, 1.6, 0.6, 1.6) - 0.13 * bump2(p, -1.5, 0.3, 1.5) - 0.07 * bump2(p, -0.2, -1.7, 1.1))
    worn = min(path_d(p, [(0.08, -2.7), (0.1, 0.2), (2.4, 1.7)]),
               path_d(p, [(0.1, 0.2), (-2.5, 1.05)]))
    d.z += low * (0.11 * bump2(p, 1.7, -1.8, 0.85) + 0.07 * bump2(p, -1.9, -1.5, 0.8)
                  - 0.035 * (1.0 - smoothstep(0.0, 0.55, worn)))
    s_ = bump3(p, (1.85, -1.95, 1.45), 0.8, 0.7)
    d.x += 0.15 * s_
    d.y -= 0.08 * s_
    d.x -= 0.11 * bump3(p, (-2.3, -1.1, 1.3), 0.9, 0.85)
    return d


def cac_protect(p):
    # protect the outer perimeter bays & bench while allowing central floor/ceiling/piers to deform
    r_c = math.hypot(p.x, p.y)
    return 1.0 - 0.65 * smoothstep(2.1, 2.8, r_c)


def cac_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 2.311, p.y + 0.389)) * smoothstep(1.65, 2.4, p.z)
    s = max(s, smoothstep(1.5, 0.2, math.hypot(p.x + 1.4, p.y - 0.2)) * smoothstep(1.75, 2.35, p.z) * 0.55)
    s = max(s, 0.28 * smoothstep(1.9, 2.45, p.z))
    return clamp01(s)


def cac_slump(p):
    return clamp01(max(bump3(p, (1.85, -1.95, 1.45), 0.95, 0.8),
                       bump2(p, 1.7, -1.8, 0.9) * smoothstep(0.5, 0.1, p.z)))


def cac_worn(p):
    worn = min(path_d(p, [(0.08, -2.7), (0.1, 0.2), (2.4, 1.7)]),
               path_d(p, [(0.1, 0.2), (-2.5, 1.05)]))
    return 1.0 - smoothstep(0.15, 0.7, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Cells: 7.4 x 2.6 x 2.5 guard gallery + 3 holding cells on N side (x -2.35, 0.0, +2.35; y 1.75..3.55).
# Doors S (-2.4,-1.3), E (3.7,0.0). Lamp (2.138, -1.115, 2.301).
# Story: grim underground lockup; E gallery higher, W gallery sagging; each cell distinct (W slumped corner, M wall hollow,
# E pacing ring); guard's long pacing trough along gallery.

def cel_warp(p):
    d = Vector()
    up = smoothstep(1.65, 2.35, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.15 * bump2(p, 2.1, -0.1, 1.8) - 0.12 * bump2(p, -2.4, 0.0, 1.6) - 0.09 * bump2(p, -2.35, 2.6, 1.1))
    worn = min(path_d(p, [(3.6, 0.0), (-2.4, 0.0), (-2.4, -1.2)]),
               path_d(p, [(0.0, 0.0), (0.0, 2.4)]),
               path_d(p, [(2.35, 0.0), (2.35, 2.5)]))
    # E cell pacing depression + W cell back corner heap
    d.z += low * (0.12 * bump2(p, -2.95, 3.2, 0.8) + 0.07 * bump2(p, -3.3, -0.9, 0.75)
                  - 0.04 * (1.0 - smoothstep(0.0, 0.55, worn))
                  - 0.03 * bump2(p, 2.35, 2.65, 0.65))
    s_ = bump3(p, (-3.1, 3.25, 1.45), 0.8, 0.65)
    d.x -= 0.14 * s_
    d.y += 0.10 * s_
    d.x += 0.12 * bump3(p, (0.85, 2.65, 1.2), 0.7, 0.7)          # middle cell E wall hollowed
    d.y -= 0.12 * bump3(p, (0.5, -1.3, 1.35), 1.1, 0.9)          # gallery S wall dug slightly wider
    return d


def cel_protect(p):
    w = 1.0
    for cx in (-2.35, 0.0, 2.35):
        w = min(w, 1.0 - 0.75 * in_box(p, (cx - 0.65, 1.15, 0.0), (cx + 0.65, 1.9, 2.2), 0.15))  # cell doorways
    return w


def cel_soot(p, n):
    s = smoothstep(2.0, 0.2, math.hypot(p.x - 2.138, p.y + 1.115)) * smoothstep(1.75, 2.45, p.z)
    for cx in (-2.35, 0.0, 2.35):
        s = max(s, smoothstep(0.9, 0.15, math.hypot(p.x - cx, p.y - 1.3)) * smoothstep(1.8, 2.45, p.z) * 0.55)
    s = max(s, 0.28 * smoothstep(1.95, 2.55, p.z))
    return clamp01(s)


def cel_slump(p):
    return clamp01(max(bump3(p, (-3.1, 3.25, 1.45), 0.9, 0.75),
                       bump2(p, -2.95, 3.2, 0.85) * smoothstep(0.5, 0.1, p.z)))


def cel_worn(p):
    worn = min(path_d(p, [(3.6, 0.0), (-2.4, 0.0), (-2.4, -1.2)]),
               path_d(p, [(0.0, 0.0), (0.0, 2.4)]),
               path_d(p, [(2.35, 0.0), (2.35, 2.5)]))
    return 1.0 - smoothstep(0.15, 0.7, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Commander: skew 6-sided command room, raised NE sitting dais, W sleeping nook + bunk, E map niche.
# Doors S (-0.8,-2.72), SE (2.2,-1.65), NW (-1.95,2.07). Lamp (1.313, -2.722, 2.106).
# Story: carefully finished leader's quarters; vaulted NE dais with hand-troweled plaster, W sleeping nook plastered,
# rougher S/SE entry with SW slump scar.

def cmd_warp(p):
    d = Vector()
    up = smoothstep(1.6, 2.3, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.20 * bump2(p, 1.3, 1.5, 1.8) - 0.10 * bump2(p, 1.5, -1.4, 1.2) - 0.08 * bump2(p, -1.8, -1.5, 1.1))
    worn = min(path_d(p, [(-0.8, -2.6), (0.2, -0.4), (-1.85, 1.95)]),
               path_d(p, [(0.2, -0.4), (2.1, -1.55)]),
               path_d(p, [(0.2, -0.4), (1.4, 1.1)]))
    d.z += low * (0.10 * bump2(p, -2.1, -2.0, 0.85) + 0.05 * bump2(p, 2.1, 0.4, 0.7)
                  - 0.035 * (1.0 - smoothstep(0.0, 0.6, worn)))
    s_ = bump3(p, (-2.35, -2.1, 1.5), 0.85, 0.7)
    d.x -= 0.15 * s_
    d.y -= 0.06 * s_
    d.x += 0.11 * bump3(p, (2.7, 0.6, 1.3), 0.85, 0.85)
    return d


def cmd_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.7 * in_box(p, (-0.3, 0.4, 0.0), (3.1, 3.5, 0.4), 0.18))       # NE raised dais
    w = min(w, 1.0 - 0.7 * in_box(p, (-4.3, -2.2, 0.0), (-2.3, 1.2, 1.9), 0.2))      # W sleeping nook
    w = min(w, 1.0 - 0.75 * in_box(p, (2.2, 0.4, 0.7), (3.4, 2.0, 1.75), 0.15))      # E map niche
    return w


def cmd_plaster(p):
    return max(in_box(p, (0.0, 0.6, 0.1), (2.9, 3.2, 0.35), 0.1),
               in_box(p, (-4.0, -1.8, 0.25), (-2.5, 0.8, 0.55), 0.08))


def cmd_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 1.313, p.y + 2.722)) * smoothstep(1.65, 2.4, p.z)
    s = max(s, smoothstep(1.8, 0.3, math.hypot(p.x - 1.2, p.y - 1.3)) * smoothstep(1.85, 2.5, p.z) * 0.45)
    s = max(s, 0.22 * smoothstep(1.95, 2.5, p.z))
    return clamp01(s)


def cmd_slump(p):
    return clamp01(max(bump3(p, (-2.35, -2.1, 1.5), 0.95, 0.8),
                       bump2(p, -2.1, -2.0, 0.9) * smoothstep(0.5, 0.1, p.z)))


def cmd_worn(p):
    worn = min(path_d(p, [(-0.8, -2.6), (0.2, -0.4), (-1.85, 1.95)]),
               path_d(p, [(0.2, -0.4), (2.1, -1.55)]),
               path_d(p, [(0.2, -0.4), (1.4, 1.1)]))
    return 1.0 - smoothstep(0.15, 0.75, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Crossroads: lopsided 7-sided junction round central pillar (-0.75..0.95, -0.8..0.95), 4 doors:
# S (0.4,-3.05), E (2.82,1.11), N (0.8,2.8), SW (-2.04,-2.35). Lamp (2.668, -1.301, 2.109).
# Story: heavy-traffic underground roundabout; ring-worn track circling pillar & radiating to 4 doors, pillar rubbed smooth
# on S/E and spalled on NW, N/NE ring vault, SW sag.

def cr_warp(p):
    d = Vector()
    up = smoothstep(1.7, 2.45, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.19 * bump2(p, 1.5, 1.2, 1.8) - 0.14 * bump2(p, -1.8, -1.4, 1.5) + 0.10 * bump2(p, -1.5, 1.6, 1.4))
    # ring track at r ~ 1.85 around pillar + 4 spokes
    r_p = math.hypot(p.x - 0.1, p.y - 0.05)
    ring_d = abs(r_p - 1.85)
    spokes = min(path_d(p, [(0.4, -3.0), (0.4, -1.8)]),
                 path_d(p, [(2.7, 1.05), (1.8, 0.6)]),
                 path_d(p, [(0.8, 2.7), (0.6, 1.8)]),
                 path_d(p, [(-2.0, -2.3), (-1.3, -1.3)]))
    worn = min(ring_d, spokes)
    d.z += low * (0.11 * bump2(p, -2.6, 1.4, 0.9) + 0.09 * bump2(p, 2.6, -1.4, 0.85)
                  - 0.045 * (1.0 - smoothstep(0.0, 0.65, worn)))
    # pillar asymmetric erosion: NW spall inward, S face undercut slightly
    sp_ = bump3(p, (-0.55, 0.55, 1.3), 0.65, 0.75)
    d.x += 0.12 * sp_
    d.y -= 0.10 * sp_
    d.x += 0.14 * bump3(p, (3.2, -0.4, 1.35), 1.0, 1.0)
    d.x -= 0.13 * bump3(p, (-2.9, 0.5, 1.3), 1.0, 1.0)
    return d


def cr_protect(p):
    # keep central pillar readable without collapsing its corners
    return 1.0 - 0.3 * bump3(p, (0.1, 0.05, 1.25), 0.95, 1.2)


def cr_soot(p, n):
    s = smoothstep(2.0, 0.2, math.hypot(p.x - 2.668, p.y + 1.301)) * smoothstep(1.7, 2.5, p.z)
    for cx, cy in ((-1.7, 2.4), (-3.0, 0.8), (2.7, -1.4)):
        s = max(s, smoothstep(1.0, 0.15, math.hypot(p.x - cx, p.y - cy)) * smoothstep(1.3, 2.45, p.z) * 0.6)
    s = max(s, 0.26 * smoothstep(2.0, 2.65, p.z))
    return clamp01(s)


def cr_slump(p):
    return clamp01(max(bump3(p, (-0.55, 0.55, 1.3), 0.75, 0.85),
                       bump3(p, (-2.7, 1.4, 1.2), 0.9, 0.75)))


def cr_worn(p):
    r_p = math.hypot(p.x - 0.1, p.y - 0.05)
    spokes = min(path_d(p, [(0.4, -3.0), (0.4, -1.8)]),
                 path_d(p, [(2.7, 1.05), (1.8, 0.6)]),
                 path_d(p, [(0.8, 2.7), (0.6, 1.8)]),
                 path_d(p, [(-2.0, -2.3), (-1.3, -1.3)]))
    return 1.0 - smoothstep(0.15, 0.75, min(abs(r_p - 1.85), spokes))


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Prayer: 6.0 x 4.4 x 2.7, raised floor (y > -0.9, z=0.15), arched mihrab on N wall (0, 2.2), 2 book shelves
# at x=±1.9, 2 S doors at x=±1.8. Lamp (0.621, -2.021, 2.313).
# Story: reverently hand-finished prayer room; gentle central dome before mihrab, mud-plastered raised floor & mihrab,
# rougher trodden shoe-strip by the S doors, dry SW corner slump.

def pr_warp(p):
    d = Vector()
    up = smoothstep(1.8, 2.55, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.21 * bump2(p, 0.0, 0.6, 2.1) - 0.09 * bump2(p, -2.2, -1.5, 1.2) - 0.07 * bump2(p, 2.3, -1.4, 1.1))
    worn = min(path_d(p, [(-1.8, -2.1), (-1.8, -1.4), (1.8, -1.4), (1.8, -2.1)]),
               path_d(p, [(-1.4, -1.3), (-0.7, 0.5)]),
               path_d(p, [(1.4, -1.3), (0.7, 0.5)]))
    d.z += low * (0.09 * bump2(p, -2.6, -1.8, 0.8) + 0.05 * bump2(p, 2.6, 1.7, 0.8)
                  - 0.032 * (1.0 - smoothstep(0.0, 0.55, worn)))
    # subtle inward lean of E and W upper walls
    d.x -= 0.11 * smoothstep(1.2, 2.6, p.z) * smoothstep(1.8, 2.9, p.x)
    d.x += 0.10 * smoothstep(1.2, 2.6, p.z) * smoothstep(-1.8, -2.9, p.x)
    s_ = bump3(p, (-2.85, -1.85, 1.35), 0.75, 0.65)
    d.x -= 0.13 * s_
    return d


def pr_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.8 * in_box(p, (-0.7, 1.9, 0.1), (0.7, 3.0, 2.2), 0.18))       # mihrab niche
    for sx in (-1.9, 1.9):
        w = min(w, 1.0 - 0.75 * in_box(p, (sx - 0.5, 1.95, 1.1), (sx + 0.5, 2.55, 1.65), 0.12))  # book shelves
    w = min(w, 1.0 - 0.55 * in_box(p, (-3.1, -1.0, 0.0), (3.1, -0.75, 0.3), 0.12))   # step edge
    return w


def pr_plaster(p):
    return max(in_box(p, (-2.8, -0.85, 0.05), (2.8, 2.15, 0.35), 0.12),
               in_box(p, (-0.65, 2.0, 0.15), (0.65, 2.9, 2.15), 0.12))


def pr_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 0.621, p.y + 2.021)) * smoothstep(1.8, 2.65, p.z)
    s = max(s, smoothstep(1.8, 0.3, math.hypot(p.x, p.y - 0.8)) * smoothstep(2.15, 2.8, p.z) * 0.4)
    s = max(s, 0.18 * smoothstep(2.2, 2.75, p.z))
    return clamp01(s)


def pr_slump(p):
    return clamp01(max(bump3(p, (-2.85, -1.85, 1.35), 0.85, 0.75),
                       bump2(p, -2.6, -1.8, 0.8) * smoothstep(0.45, 0.1, p.z)))


def pr_worn(p):
    worn = path_d(p, [(-1.8, -2.1), (-1.8, -1.4), (1.8, -1.4), (1.8, -2.1)])
    return 1.0 - smoothstep(0.15, 0.7, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Shura: 6.4 x 6.0 x 2.8 council hall, raised N dais (y>0, z=0.2), 2 pillars at (±1.45,-0.22), 3 N niches,
# E radio alcove + table ledge. Doors S (-1.6,-3.0), W (-3.2,-1.6). Lamp (-2.068, -3.029, 2.156).
# Story: grand meeting hall; lofty dais vault, SW entry sag, asymmetric pillar wear & E pillar base spall, mud-plastered dais
# & radio ledge, broad worn entry paths between pillars.

def sh_warp(p):
    d = Vector()
    up = smoothstep(1.85, 2.65, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.22 * bump2(p, 0.2, 1.4, 2.2) - 0.13 * bump2(p, -2.0, -2.0, 1.5) + 0.08 * bump2(p, 2.1, -1.5, 1.3))
    worn = min(path_d(p, [(-1.6, -2.9), (0.0, -0.5), (0.0, 1.4), (3.1, 1.5)]),
               path_d(p, [(-3.1, -1.6), (-1.2, -1.4), (0.0, -0.5)]))
    d.z += low * (0.11 * bump2(p, 2.5, -2.3, 0.95) + 0.07 * bump2(p, -2.6, 2.3, 0.9)
                  - 0.04 * (1.0 - smoothstep(0.0, 0.65, worn)))
    # W pillar leans slightly east; E pillar base spall
    d.x += 0.09 * smoothstep(0.6, 2.6, p.z) * bump2(p, -1.45, -0.22, 0.6)
    sp_ = bump3(p, (1.45, -0.5, 0.7), 0.6, 0.65)
    d.y += 0.12 * sp_
    d.x += 0.16 * bump3(p, (3.2, -1.3, 1.45), 1.1, 1.1)
    return d


def sh_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.7 * in_box(p, (2.8, 0.5, 0.1), (4.6, 2.7, 2.25), 0.18))       # radio alcove + table
    for nx in (-1.5, 0.0, 1.5):
        w = min(w, 1.0 - 0.7 * in_box(p, (nx - 0.38, 2.85, 1.05), (nx + 0.38, 3.4, 1.9), 0.12))  # N niches
    w = min(w, 1.0 - 0.45 * in_box(p, (-3.3, -0.15, 0.0), (3.3, 0.15, 0.35), 0.12))  # dais step
    return w


def sh_plaster(p):
    return max(in_box(p, (-3.0, 0.1, 0.1), (3.0, 2.9, 0.35), 0.12),
               in_box(p, (3.75, 0.6, 0.8), (4.5, 2.55, 1.05), 0.06))


def sh_soot(p, n):
    s = smoothstep(2.0, 0.2, math.hypot(p.x + 2.068, p.y + 3.029)) * smoothstep(1.75, 2.75, p.z)
    s = max(s, smoothstep(1.8, 0.3, math.hypot(p.x - 0.0, p.y - 1.2)) * smoothstep(2.1, 2.9, p.z) * 0.55)
    for nx in (-1.5, 0.0, 1.5):
        s = max(s, smoothstep(0.8, 0.15, math.hypot(p.x - nx, p.y - 2.9)) * smoothstep(1.5, 2.65, p.z) * 0.6)
    s = max(s, 0.26 * smoothstep(2.15, 2.85, p.z))
    return clamp01(s)


def sh_slump(p):
    return clamp01(max(bump3(p, (1.45, -0.5, 0.7), 0.7, 0.75),
                       bump3(p, (2.6, -2.3, 1.3), 0.9, 0.8),
                       bump2(p, 2.5, -2.3, 0.95) * smoothstep(0.5, 0.1, p.z)))


def sh_worn(p):
    worn = min(path_d(p, [(-1.6, -2.9), (0.0, -0.5), (0.0, 1.4), (3.1, 1.5)]),
               path_d(p, [(-3.1, -1.6), (-1.2, -1.4), (0.0, -0.5)]))
    return 1.0 - smoothstep(0.15, 0.8, worn)


# ---------------------------------------------------------------------------------------------------------------------
# TT_Room_Sleeping: 4.4 x 7.0 x 2.7 dormitory, W platform (x<-1.05, y -2.7..2.7), E platform (x>1.05, y -2.7..1.05),
# 5 lamp niches. Doors S (0,-3.5), E (2.2,2.2). Lamp (1.966, -1.347, 2.536).
# Story: lived-in narrow bunkhouse; N aisle vault, S entry sag, bowed W wall, N end-wall slump scar + clods, plastered bunk
# tops, deep narrow central aisle trough, soot plumes above all 5 lamp niches.

def slp_warp(p):
    d = Vector()
    up = smoothstep(1.8, 2.55, p.z)
    low = 1.0 - smoothstep(0.15, 0.45, p.z)
    d.z += up * (0.18 * bump2(p, 0.1, 1.6, 1.9) - 0.12 * bump2(p, -0.2, -2.3, 1.4) + 0.08 * bump2(p, 0.0, -0.2, 1.2))
    worn = path_d(p, [(0.0, -3.4), (0.0, 2.2), (2.1, 2.2)])
    d.z += low * (0.11 * bump2(p, 0.4, 3.1, 0.85) + 0.06 * bump2(p, -0.8, -3.0, 0.7)
                  - 0.04 * (1.0 - smoothstep(0.0, 0.55, worn)))
    d.x -= 0.15 * bump3(p, (-2.2, 0.2, 1.5), 1.3, 1.1)
    s_ = bump3(p, (0.4, 3.45, 1.65), 0.85, 0.7)
    d.y += 0.16 * s_
    h_ = bump3(p, (0.4, 3.3, 0.35), 0.85, 0.55)
    d.y -= 0.18 * h_
    return d


def slp_protect(p):
    w = 1.0
    w = min(w, 1.0 - 0.75 * in_box(p, (-2.35, -2.75, 0.0), (-0.98, 2.75, 0.55), 0.12))   # W bunk
    w = min(w, 1.0 - 0.75 * in_box(p, (0.98, -2.75, 0.0), (2.35, 1.12, 0.55), 0.12))     # E bunk
    for ny in (-1.8, 0.0, 1.8):
        w = min(w, 1.0 - 0.75 * in_box(p, (-2.5, ny - 0.25, 1.05), (-2.05, ny + 0.25, 1.6), 0.1))
    for ny in (-1.8, -0.1):
        w = min(w, 1.0 - 0.75 * in_box(p, (2.05, ny - 0.25, 1.05), (2.5, ny + 0.25, 1.6), 0.1))
    return w


def slp_plaster(p):
    return max(in_box(p, (-2.3, -2.7, 0.32), (-1.02, 2.7, 0.5), 0.06),
               in_box(p, (1.02, -2.7, 0.32), (2.3, 1.08, 0.5), 0.06))


def slp_soot(p, n):
    s = smoothstep(1.9, 0.2, math.hypot(p.x - 1.966, p.y + 1.347)) * smoothstep(1.9, 2.65, p.z)
    for ny in (-1.8, 0.0, 1.8):
        s = max(s, smoothstep(0.8, 0.12, math.hypot(p.x + 2.15, p.y - ny)) * smoothstep(1.3, 2.5, p.z) * 0.75)
    for ny in (-1.8, -0.1):
        s = max(s, smoothstep(0.8, 0.12, math.hypot(p.x - 2.15, p.y - ny)) * smoothstep(1.3, 2.5, p.z) * 0.75)
    s = max(s, 0.26 * smoothstep(2.1, 2.75, p.z))
    return clamp01(s)


def slp_slump(p):
    return clamp01(max(bump3(p, (0.4, 3.45, 1.65), 0.95, 0.8),
                       bump2(p, 0.4, 3.1, 0.9) * smoothstep(0.5, 0.1, p.z)))


def slp_worn(p):
    worn = path_d(p, [(0.0, -3.4), (0.0, 2.2), (2.1, 2.2)])
    return 1.0 - smoothstep(0.15, 0.7, worn)


RECIPES = {
    'TT_Room_Kitchen': dict(warp=k_warp, protect=k_protect, plaster=k_plaster, soot=k_soot,
                            slump=k_slump, worn=k_worn, seed=11),
    'TT_Room_Guardpost': dict(warp=gp_warp, protect=gp_protect, soot=gp_soot,
                              slump=gp_slump, worn=gp_worn, seed=23),
    'TT_Room': dict(warp=rm_warp, soot=rm_soot, slump=rm_slump, worn=rm_worn, seed=31),
    'TT_Room_Aid': dict(warp=aid_warp, protect=aid_protect, plaster=aid_plaster, soot=aid_soot,
                        slump=aid_slump, worn=aid_worn, seed=37),
    'TT_Room_Ambush': dict(warp=amb_warp, protect=amb_protect, soot=amb_soot,
                           slump=amb_slump, worn=amb_worn, seed=41),
    'TT_Room_Armory': dict(warp=arm_warp, protect=arm_protect, plaster=arm_plaster, soot=arm_soot,
                           slump=arm_slump, worn=arm_worn, seed=43),
    'TT_Room_Barracks': dict(warp=bar_warp, protect=bar_protect, plaster=bar_plaster, soot=bar_soot,
                             slump=bar_slump, worn=bar_worn, seed=47),
    'TT_Room_Cache': dict(warp=cac_warp, protect=cac_protect, soot=cac_soot,
                          slump=cac_slump, worn=cac_worn, seed=53),
    'TT_Room_Cells': dict(warp=cel_warp, protect=cel_protect, soot=cel_soot,
                          slump=cel_slump, worn=cel_worn, seed=59),
    'TT_Room_Commander': dict(warp=cmd_warp, protect=cmd_protect, plaster=cmd_plaster, soot=cmd_soot,
                              slump=cmd_slump, worn=cmd_worn, seed=61),
    'TT_Room_Crossroads': dict(warp=cr_warp, protect=cr_protect, soot=cr_soot,
                               slump=cr_slump, worn=cr_worn, seed=67),
    'TT_Room_Prayer': dict(warp=pr_warp, protect=pr_protect, plaster=pr_plaster, soot=pr_soot,
                           slump=pr_slump, worn=pr_worn, seed=71),
    'TT_Room_Shura': dict(warp=sh_warp, protect=sh_protect, plaster=sh_plaster, soot=sh_soot,
                          slump=sh_slump, worn=sh_worn, seed=73),
    'TT_Room_Sleeping': dict(warp=slp_warp, protect=slp_protect, plaster=slp_plaster, soot=slp_soot,
                             slump=slp_slump, worn=slp_worn, seed=79),
}


def recipe(name):
    r = dict(warp=lambda p: Vector(), protect=lambda p: 1.0, plaster=lambda p: 0.0,
             soot=lambda p, n: 0.3 * smoothstep(1.9, 2.5, p.z), slump=lambda p: 0.0, worn=lambda p: 0.0, seed=1)
    r.update(RECIPES.get(name, {}))
    return r
