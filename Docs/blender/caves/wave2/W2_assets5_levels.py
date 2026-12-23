"""W2_assets5_levels: multi-level, strongly asymmetric cave shells (2026-12-21). Second version after the user's two requests:
  1. "even more exaggerated asymmetric, still base geometric forms recognizable"  -> each room keeps one clear base form (round hall, long hall, shaft, two stacked
     chambers) that is then pushed hard off balance: lobes of very different size, strong wall lean, roof 4 m on one side and 14 m on the other, stairs only on one flank.
  2. "a way for players to climb up, at max 1.60 m high steps"  -> every change of level is a staircase: risers of STEP = 1.45 m (limit 1.60 m) over a run of about
     1.7 m, a landing of 2-3 m between two risers, the landing itself tilted/bowled by the floor noise (no flat floor). Nothing steeper than a riser is walkable:
     the only taller faces are deliberate cliffs (inner edge of a gallery, the wrap of a spiral) and they are never the only way up.
Other rules (CaveModular_Roster.md section 3, cave-no-flat-floor-or-ceiling, cave-grid-footprint-rules): footprint about 20 m, no flat roof (absolute ceiling field =
base + ridge + perlin), two real layers via `pockets_3d` voids and `add_rock` shelves, outlets planned by SHELL_OUTLETS=auto on the ring.
Keys: tiers, gallery, shelves, undercut.   Select with W2_ASSET=<key> (see cave_shell_gen.py)."""
import math
import numpy as np
from W2_engine import *
from W2_assets import S_, add_openings, route, BASE

STEP = 1.45          # riser height in m (user limit 1.60 m, 0.15 m left for the floor noise)
RUN = 2.4            # horizontal length of one riser


def stair(d, ds, h=STEP, run=RUN):
    """a staircase along the coordinate d: one riser of h metres at every position in ds, each spread over `run` metres (smoothstep), landings in between"""
    out = 0.0 * d
    for d0 in ds:
        out = out + h * sm01((d - d0) / run + 0.5)
    return out


def _ceil_head(ffn, base, ridge_dir, ridge_amp, seed, mn=3.6):
    """headroom callable (x, y, c): an ABSOLUTE ceiling field (base + ridge + perlin) minus the floor, so the roof is a different height over every part and never flat"""
    ux, uy = ridge_dir

    def H0(x, y, c):
        t = x * ux + y * uy
        ceil = base(x, y) + ridge_amp * np.sin(t / 5.3 + seed) + 0.9 * perlin(x / 3.9 + seed, y / 3.9 - seed, 1.7) + 0.35 * perlin(x / 1.7, y / 1.7 + seed, 2.9)
        return np.maximum(ceil - ffn(x, y), mn)
    return H0


def rooted_rock(cv, cx, cy, cz, rx, ry, rz, root, seed=0, grow=1.3, steps=5):
    """an angular rock that juts out of the wall or the roof: broken flat faces, narrow lopsided tip around (cx, cy, cz), getting wider towards `root` (a point
    inside wall / roof rock), so it has its mass above and behind it, plus a second slab shifted off it. (`steps` is unused since the faceted version; the user
    rejected the round chain of blobs, 2026-12-21.)"""
    import numpy as np
    rng = np.random.default_rng(1000 + seed)
    c, r = np.array([cx, cy, cz], float), np.array(root, float)
    u = (r - c) / np.linalg.norm(r - c)
    v = np.cross(u, (0.0, 0.0, 1.0) if abs(u[2]) < 0.9 else (1.0, 0.0, 0.0))
    v /= np.linalg.norm(v)
    w = np.cross(u, v)
    ext = lambda d: 1.0 / np.sqrt((d[0] / rx) ** 2 + (d[1] / ry) ** 2 + (d[2] / rz) ** 2)      # how far the old ellipsoid reached along d
    a, hv, hw = ext(u), ext(v), max(ext(w), 0.8)

    def ring(centre, n, kv, kw, jit):
        start = rng.uniform(0, 6.28)
        pts = []
        for i in range(n):
            t = start + 6.2832 * (i + rng.uniform(-0.3, 0.3)) / n
            k = rng.uniform(1.0 - jit, 1.0 + jit)
            pts.append(centre + v * np.cos(t) * hv * kv * k + w * np.sin(t) * hw * kw * k + u * rng.uniform(-0.25, 0.25) * a)
        return pts

    main = ring(c - u * a + w * rng.uniform(-0.4, 0.4) * hw, 4, 0.45, 0.5, 0.45) + ring(c, 5, 1.0, 1.0, 0.3) + ring(r, 5, grow * 1.1, grow * 1.1, 0.2)
    cv.add_wedge(main, seed=seed)
    side = v * hv * (0.55 if rng.random() < 0.5 else -0.55) + w * hw * 0.7
    c2 = c + side + u * a * 0.5
    cv.add_wedge(ring(c2 - u * a * 0.7, 4, 0.35, 0.35, 0.4) + ring(c2, 4, 0.7, 0.6, 0.35) + ring(r + side * 0.6, 4, 0.9, 0.8, 0.2), seed=seed + 31)


def tiers():
    """TT_Cave_Hall_Tiers: base form = a round hall (radius about 7 m). Pushed off balance: one huge lobe SW, two small ones NE, walls leaning 0.2 towards the NE,
    roof 15 m over the SW basin and 10 m over the NE. Two flights: west bench +2.9 m (2 risers) and a NE gallery +5.8 m (4 risers, landings 2 m), each flight along a
    different direction; an overhanging rock shelf over the foot of the bench and a crawl chamber under the gallery (second layer)."""
    cv = Cave2D('TT_Cave_Hall_Tiers', 301, H0=9.0, wa=1.6, open_h=4.4, pa=2.2, k_corner=1.2, k_floor=0.8, wall_noise=(0.80, 0.30), head_noise=(0.0, 0.0),
                lean=(0.20, 0.12), floor_noise=(0.08, 0.03), k_foot=1.1, wall_open_r=(1.3, 3.2), floor_tilt=(0.10, 0.08), funnel=(2.6, 0.9))
    cv.add_ellipse(-0.8, -0.8, 7.8, 8.2, rot=20.0)          # the round hall, off-centre
    cv.add_ellipse(5.4, 5.0, 3.4, 4.2, rot=-40.0)           # small NE lobe, long axis against the grain
    cv.add_ellipse(3.2, -6.0, 3.6, 2.6, rot=70.0)           # a thin SE spur
    cv.add_ellipse(-6.4, 4.8, 3.0, 3.8, rot=-15.0)          # a narrow W lobe

    def ffn(x, y):
        return stair(-0.85 * x + 0.35 * y, [3.2, 5.4]) + stair(0.55 * x + 0.83 * y, [3.6, 5.8, 7.8, 9.6]) + 0.5 * np.exp(-((x - 1.8) ** 2 + (y + 4.6) ** 2) / 10.0)

    cv.add_floor(lambda x, y, c: ffn(x, y))
    cv.p['H0'] = _ceil_head(ffn, lambda x, y: 10.4 + 5.0 * sm01((-x * 0.6 - y * 0.2 + 2.0) / 7.0), (0.8, 0.6), 1.1, 3.1, mn=3.8)
    cv.add_column(-3.0, 1.0, 0.9, seed=311)
    # out 2026-12-21, a jut held only at one end looks impossible: rooted_rock(cv, -5.8, -2.4, 4.4, 3.0, 1.2, 0.7, (-9.6, -3.0, 7.4), seed=3)      # an overhanging rock shelf over the foot of the west flight
    cv.pockets_3d.append((6.0, 5.2, 1.4, 2.8, 2.0, 1.15))    # the lower layer: a crawl chamber under the NE gallery
    cv.pockets_3d.append((3.4, 2.6, 1.0, 2.4, 1.5, 1.0))
    add_openings(cv, [S_('S', 0.0, 0.0, 5.0, (-1.0, -8.6)), S_('W', 0.0, 2.9, 5.0, (-9.4, 4.4)), S_('N', 6.2, 5.8, 6.0, (6.2, 7.4))])
    route(cv, 'basin_bench', [(1.2, -7.6), (-3.0, -3.5), (-6.0, 1.0), (-8.4, 4.0)], 'W', 1.3, 1.3, sock=(0, 1))
    route(cv, 'basin_gallery', [(1.2, -7.6), (1.2, -2.0), (3.8, 2.6), (7.8, 5.4)], 'W', 1.3, 1.3, sock=(0, 2))
    prm = dict(BASE, label='Tiers', seed=301, rx=9.5, ry=11.0, h=12.0, wall_amp=0.26, ribs=0.14, stalactites=0, stalagmites=0, pairs=0, hero=0, columns=0,
               cracks=5, crack_len=(2.5, 5.0), fill=100, grid=0.16, voxel=0.09, vox5=0.055, budget=240000, coll=28000, rho_scale=5.0, excl=0.8,
               floor_big=0.14, relief=0.09, col_span=7.0, talus=0.18, bank=0.2, knob_amp=0.14, knob2_amp=0.07, ledge_amp=0.10)
    return cv, prm


# =====================================================================================================================
def gallery():
    """TT_Cave_Hall_Gallery: base form = a long hall (about 12 x 20 m), bent like a banana. A rock gallery runs along the east wall only, 5.4 m up, reached by four risers
    of 1.35 m at the south end; roof 4.3 m over the gallery and 12 m over the west half; hall floor a bowl; a fat lobe NW and a thin one SE; an undercut niche below the gallery."""
    cv = Cave2D('TT_Cave_Hall_Gallery', 302, H0=8.0, wa=1.5, open_h=4.4, pa=2.0, k_corner=1.1, k_floor=0.8, wall_noise=(0.75, 0.28), head_noise=(0.0, 0.0),
                lean=(-0.16, 0.0), floor_noise=(0.08, 0.03), k_foot=1.0, wall_open_r=(1.3, 3.0), floor_tilt=(0.12, 0.09), funnel=(2.4, 0.8))
    cv.add_ellipse(-1.2, -0.5, 4.8, 8.2, rot=-14.0)        # the long hall
    cv.add_ellipse(4.0, 4.2, 3.0, 6.0, rot=10.0)           # the gallery bay, east only
    cv.add_ellipse(-5.6, 7.0, 3.6, 3.0, rot=40.0)          # fat NW lobe
    cv.add_ellipse(2.0, -9.0, 2.2, 3.4, rot=-30.0)         # thin SE lobe
    cv.add_ellipse(3.4, -2.6, 2.4, 4.8, rot=-6.0)          # the stair bay: without it the two lower risers of the gallery lie in the rock

    def ledge(x, y):
        h = 1.35
        return stair(y, [-4.0, -1.0, 2.0, 5.0], h=h, run=RUN) * sm01((x - 1.0) / 2.6)

    def ffn(x, y):
        return ledge(x, y) - 0.7 * np.exp(-((x + 1.5) ** 2 + (y + 3.0) ** 2) / 18.0) + 1.1 * sm01((y - 3.0) / 6.0) * (1.0 - sm01((x - 0.5) / 3.0))

    cv.add_floor(lambda x, y, c: ffn(x, y))
    cv.p['H0'] = _ceil_head(ffn, lambda x, y: 9.8 + 2.2 * (1.0 - sm01((x - 0.4) / 2.0)) + 0.2 * (y + 8.0) * (1.0 - sm01((x - 0.4) / 2.0)), (0.35, 0.94), 1.0, 3.7, mn=3.8)
    cv.add_zone(4.6, 3.0, 2.8, 7.0, 10.0, 4.3, fall=1.6)    # the gallery's low roof
    # out 2026-12-21, a jut held only at one end looks impossible: rooted_rock(cv, 0.2, 3.5, 5.6, 2.0, 1.5, 0.9, (0.8, 4.4, 12.5), seed=5, grow=1.4, steps=7)       # a block hanging from the roof between hall and gallery
    cv.pockets_3d.append((3.6, 2.4, 1.0, 2.2, 1.8, 1.1))    # an undercut niche below the gallery (not under the stair)
    add_openings(cv, [S_('S', 0.0, 0.0, 5.0, (2.0, -9.0)), S_('E', 0.0, 5.4, 5.0, (7.6, 4.6)), S_('N', 0.0, 0.0, 5.0, (-6.0, 9.4)), S_('W', 0.0, 0.0, 5.0, (-6.0, -2.0))])
    route(cv, 'hall', [(2.0, -8.0), (-1.0, -4.5), (-1.5, 0.0), (-1.0, 3.5), (-3.0, 6.5)], 'W', 1.3, 1.3, sock=(0, 2))
    prm = dict(BASE, label='Gallery', seed=302, rx=8.2, ry=11.0, h=10.0, wall_amp=0.24, ribs=0.12, stalactites=0, stalagmites=0, pairs=0, hero=0, columns=0,
               cracks=4, crack_len=(2.0, 4.5), fill=100, grid=0.16, voxel=0.09, vox5=0.055, budget=230000, coll=26000, rho_scale=4.6, excl=0.75,
               floor_big=0.14, relief=0.09, col_span=6.5, talus=0.16, bank=0.2, knob_amp=0.13, knob2_amp=0.07, ledge_amp=0.10)
    return cv, prm


# =====================================================================================================================
def shelves():
    """TT_Cave_Shaft_Shelves: base form = a tall elliptical shaft (about 8 x 15 m). A spiral ledge climbs its wall: five risers of 1.45 m (+7.25 m) with 2-3 m landings,
    counter-clockwise; the middle stays a pit. Pushed off balance: walls lean 0.26 to the NE, a bulge W, a chimney N, roof 14 m rising to 21 m to the north; a rock
    bridge half way and a pocket under the first landing."""
    cv = Cave2D('TT_Cave_Shaft_Shelves', 303, H0=13.0, use_arch=False, k_corner=0.9, k_floor=0.7, wall_noise=(0.75, 0.28), head_noise=(0.0, 0.0),
                lean=(0.26, 0.14), floor_noise=(0.07, 0.03), k_foot=1.0, wall_open_r=(1.3, 3.0), floor_tilt=(0.12, 0.09), funnel=(2.4, 0.8))
    cv.add_ellipse(0.0, 0.0, 4.2, 7.0, rot=-14.0)          # the shaft
    cv.add_ellipse(-4.0, 1.4, 2.6, 3.4, rot=25.0)          # a bulge W
    cv.add_ellipse(1.8, 8.2, 2.2, 3.0, rot=-8.0)           # a chimney N
    cv.add_ellipse(3.6, -5.6, 2.8, 2.0, rot=50.0)          # a lobe SE
    cv.add_ellipse(-2.8, 5.8, 2.6, 4.0, rot=40.0)          # a NW bay: carries the top flight of the spiral to the west ledge

    cx, cy, ea, eb = 0.0, 0.5, 5.2, 8.4                    # the ring the ledge follows (ellipse coordinates)

    def ffn(x, y):
        u = ((x - cx) / ea) ** 2 + ((y - cy) / eb) ** 2
        th = np.degrees(np.arctan2((y - cy) / eb, (x - cx) / ea))
        ring = sm01((u - 0.34) / 0.16)                          # outside the pit in the middle
        s = 0.0 * x
        for t0 in (-150.0, -82.0, -14.0, 54.0, 122.0):
            s = s + STEP * sm01((th - t0) / 22.0 + 0.5)        # a riser about 22 degrees wide (about 1.8 m of arc at the ledge)
        return s * ring

    cv.add_floor(lambda x, y, c: ffn(x, y))
    cv.p['H0'] = _ceil_head(ffn, lambda x, y: 14.0 + 0.45 * (y + 8.0) - 0.3 * np.abs(x), (0.9, 0.3), 1.3, 1.9, mn=3.8)
    # out 2026-12-21, a jut held only at one end looks impossible: rooted_rock(cv, -1.0, -1.5, 5.8, 2.4, 1.0, 0.8, (-4.6, -5.0, 9.0), seed=7)     # a rock beak out of the south-west wall half way up (not the west wall: that is where the top outlet is)
    cv.pockets_3d.append((3.0, -4.4, 0.8, 2.2, 1.7, 1.1))   # a pocket under the first landing
    add_openings(cv, [S_('S', 0.0, 0.0, 5.0, (-1.0, -7.4)), S_('E', 0.0, 2.9, 5.0, (6.6, -1.0)), S_('N', 0.0, 7.25, 5.0, (1.6, 10.8))])
    route(cv, 'spiral', [(-0.6, -5.8), (2.6, -3.4), (3.4, 1.0), (1.8, 5.0), (1.4, 8.6)], 'W', 1.3, 1.3, sock=(0, 2))
    prm = dict(BASE, label='Shelves', seed=303, rx=7.0, ry=10.0, h=14.0, wall_amp=0.28, ribs=0.16, stalactites=0, stalagmites=0, pairs=0, hero=0, columns=0,
               cracks=5, crack_len=(2.5, 5.0), fill=100, grid=0.16, voxel=0.09, vox5=0.055, budget=220000, coll=24000, rho_scale=4.8, excl=0.8,
               floor_big=0.12, relief=0.09, col_span=6.0, talus=0.16, bank=0.15, knob_amp=0.13, knob2_amp=0.07, ledge_amp=0.10)
    return cv, prm


# =====================================================================================================================
def undercut():
    """TT_Cave_Hall_Undercut: base form = two stacked elongated chambers. The upper chamber (floor +4.35 m, three risers of 1.45 m up a diagonal staircase) is high (12 m)
    and wide in the NW; the lower hall (roof 4.4-5.5 m) is long and thin in the SE and reaches in under the upper floor. Lobes of very different size, roof ridge off
    to one side, stairs only on one flank."""
    cv = Cave2D('TT_Cave_Hall_Undercut', 304, H0=7.0, wa=1.4, open_h=4.4, pa=2.0, k_corner=1.1, k_floor=0.8, wall_noise=(0.70, 0.26), head_noise=(0.0, 0.0),
                lean=(-0.12, 0.10), floor_noise=(0.08, 0.03), k_foot=1.0, wall_open_r=(1.3, 3.0), floor_tilt=(0.12, 0.09), funnel=(2.2, 0.8))
    cv.add_ellipse(-3.4, 2.6, 6.2, 4.6, rot=32.0)          # the upper chamber, wide, NW
    cv.add_ellipse(3.2, -2.6, 7.4, 2.8, rot=-18.0)         # the lower hall, long and thin, SE
    cv.add_ellipse(6.6, 3.8, 2.4, 3.2, rot=-60.0)          # a small NE lobe
    cv.add_ellipse(-7.4, -2.8, 2.6, 1.8, rot=20.0)         # a stub SW

    def ffn(x, y):
        return stair(-0.5 * x + 0.85 * y, [0.8, 3.0, 5.2])

    cv.add_floor(lambda x, y, c: ffn(x, y))
    cv.p['H0'] = _ceil_head(ffn, lambda x, y: 4.6 + 0.12 * x + (7.8 + 0.2 * y) * sm01(((-x * 0.5 + y * 0.85) - 0.6) / 4.0), (0.6, -0.8), 0.7, 5.3, mn=3.8)
    rooted_rock(cv, -1.5, -2.8, 3.6, 2.8, 1.3, 0.8, (-2.4, -3.8, 6.8), seed=9, steps=4)
    cv.pockets_3d.append((-4.6, 2.0, 1.3, 3.0, 2.4, 1.3))  # the lower layer reaches in under the upper floor
    cv.pockets_3d.append((-1.5, 0.2, 1.0, 2.6, 2.0, 1.0))
    add_openings(cv, [S_('E', 0.0, 0.0, 5.0, (10.2, -4.4)), S_('S', 0.0, 0.0, 5.0, (-1.0, -5.6)), S_('N', 0.0, 4.35, 5.0, (-2.4, 7.4)), S_('W', 0.0, 4.35, 5.0, (-9.4, 3.4))])
    route(cv, 'lower', [(8.0, -3.8), (4.6, -2.6), (1.2, -2.4), (-1.0, -3.0)], 'W', 1.3, 1.3, sock=(0, 1))
    route(cv, 'stairs', [(-1.0, -3.0), (-2.0, 0.4), (-3.4, 3.8), (-3.0, 5.8)], 'W', 1.3, 1.3, sock=(1, 2))
    prm = dict(BASE, label='Undercut', seed=304, rx=9.0, ry=9.0, h=12.0, wall_amp=0.26, ribs=0.14, stalactites=0, stalagmites=0, pairs=0, hero=0, columns=0,
               cracks=5, crack_len=(2.5, 5.0), fill=100, grid=0.16, voxel=0.09, vox5=0.055, budget=220000, coll=24000, rho_scale=4.6, excl=0.8,
               floor_big=0.14, relief=0.09, col_span=6.5, talus=0.16, bank=0.2, knob_amp=0.13, knob2_amp=0.07, ledge_amp=0.10)
    return cv, prm


ASSETS = {'tiers': tiers, 'gallery': gallery, 'shelves': shelves, 'undercut': undercut}
