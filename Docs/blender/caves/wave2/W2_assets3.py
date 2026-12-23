"""W2_assets3: wave-3 assets (Pillars, Hall_Lake, Ledge_Cascade, Ledge_Collapse, Pass_GalleryCrawl).  See W2_assets.py / W2_assets2.py."""
import math, os, random
import numpy as np
from W2_engine import *
from W2_assets import S_, add_openings, route, path_pts, BASE
from W2_assets2 import terraces, scatter_rocks


def _dist_poly(x, y, pts):
    d = 1e9
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
        d = min(d, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return d


def pillars():
    """TT_Cave_Room_Pillars: a forest of 16 columns under a low roof (3.6 m), floor rising 3 percent to the north; every gap between neighbours is >= 1.4 m"""
    cv = Cave2D('TT_Cave_Room_Pillars', 85, H0=3.7, wa=1.6, pa=2.2, k_corner=1.0, k_floor=0.6, wall_noise=(0.40, 0.15), head_noise=(0.15, 0.06),
                floor_noise=(0.05, 0.02), k_foot=0.9)
    cv.add_ellipse(0.0, 0.0, 7.6, 7.0)
    cv.add_floor(lambda x, y, c: 0.03 * y)
    ops = [S_('S', -1.5, -0.2, 3.0, (-1.5, -6.6)), S_('E', 2.0, 0.06, 3.0, (7.0, 2.0)), S_('N', 1.0, 0.2, 3.0, (1.0, 6.6))]
    add_openings(cv, ops)
    rng = random.Random(851)
    cols = []
    mouths = [(-1.5, -6.6), (7.0, 2.0), (1.0, 6.6)]
    for _ in range(4000):
        if len(cols) >= 16:
            break
        x, y = rng.uniform(-6.8, 6.8), rng.uniform(-6.4, 6.4)
        r = rng.uniform(0.28, 0.42)
        if (x / 7.6) ** 2 + (y / 7.0) ** 2 > 1.0 or cv.W2(np.array([x]), np.array([y]))[0] < 1.4 + 1.25 * r:
            continue
        if any(math.hypot(x - mx, y - my) < 3.4 for mx, my in mouths):
            continue
        if any(math.hypot(x - a, y - b) < 1.25 * (r + rr) + 1.5 for a, b, rr in cols):
            continue
        cols.append((x, y, r))
    for k, (x, y, r) in enumerate(cols):
        cv.add_column(x, y, r, seed=k * 3.1)
    route(cv, 'S_N', [(-1.5, -6.4), (-1.0, 0.0), (1.0, 6.4)], 'W', 1.3, 1.1, sock=(0, 2))
    route(cv, 'S_E', [(-1.5, -6.4), (2.0, 0.0), (6.8, 2.0)], 'W', 1.3, 1.1, sock=(0, 1))
    route(cv, 'E_N', [(6.8, 2.0), (2.0, 3.0), (1.0, 6.4)], 'W', 1.3, 1.1, sock=(1, 2))
    prm = dict(BASE, label='Pillars', seed=85, rx=7.6, ry=7.0, h=3.7, wall_amp=0.12, ribs=0.06, stalactites=10, stalagmites=3, pairs=6, hero=1, cracks=3,
               crack_len=(1.8, 3.5), len_st=(0.2, 0.8), fill=100, grid=0.10, voxel=0.06, vox5=0.04, budget=170000, coll=20000, rho_scale=3.5, excl=0.7,
               floor_big=0.05, relief=0.04, col_span=3.8, columns=0)
    prm['n_cols'] = len(cols)
    return cv, prm


def lake():
    """TT_Cave_Hall_Lake: a basin hall: a dry 16 x 10 m basin 2.2 m deep in seven terraces (0.31 m steps), a rim walk 6-7 m wide, a raised north ledge (+2.0 m) and an east mouth (+1.2 m)"""
    cv = Cave2D('TT_Cave_Hall_Lake', 84, H0=8.0, wa=4.5, pa=2.2, k_corner=1.4, k_floor=0.9, wall_noise=(0.7, 0.25), head_noise=(0.5, 0.2),
                floor_noise=(0.06, 0.02), k_foot=1.2, wall_open_r=(1.3, 3.6),
                roof_ridge=(2.0, 1.3, 0.25), floor_tilt=(0.12, 0.08), funnel=(3.0, 1.0))
    cv.add_ellipse(0.0, 0.0, 15.0, 11.0)
    cv.add_floor(lambda x, y, c: -2.2 * terraces(bump(x, y, 0.0, 0.0, 7.4, 4.6, 0.0, 4.8), 7, 0.5))
    cv.add_floor(lambda x, y, c: 1.2 * sm01((x - 8.5) / 5.5) * sm01((y + 2.0) / 5.0))
    cv.add_floor(lambda x, y, c: 2.0 * sm01((y - 0.0) / 11.0) * sm01((-x + 4.0) / 11.0))
    add_openings(cv, [S_('S', 0.0, 0.0, 6.0, (0.0, -10.3)), S_('E', 3.0, 1.2, 8.0, (14.2, 3.0)), S_('N', -4.0, 2.0, 6.0, (-4.0, 10.3)), S_('W', 2.0, 0.0, 8.0, (-14.2, 2.0))])
    route(cv, 'S_E', [(0, -10.0), (6.0, -7.5), (11.0, -2.0), (14.0, 3.0)], 'W', 1.3, 1.3, sock=(0, 1))
    route(cv, 'S_W', [(0, -10.0), (-6.0, -7.5), (-11.0, -2.0), (-14.0, 2.0)], 'W', 1.3, 1.3, sock=(0, 3))
    route(cv, 'S_N', [(0, -10.0), (-7.5, -5.5), (-9.5, 3.0), (-4.0, 9.5)], 'W', 1.3, 1.3, sock=(0, 2))
    route(cv, 'W_E_rim_north', [(-14.0, 2.0), (-10.0, 6.5), (0.0, 8.0), (10.0, 6.0), (14.0, 3.0)], 'W', 1.3, 1.3, sock=(3, 1))
    prm = dict(BASE, label='Lake', seed=84, rx=15.0, ry=11.0, h=8.0, wall_amp=0.2, ribs=0.12, stalactites=30, stalagmites=8, pairs=8, hero=5, columns=3, cracks=6,
               crack_len=(3.0, 6.0), crack_density=9.0, len_st=(0.4, 2.2), fill=200, grid=0.20, voxel=0.12, vox5=0.07, budget=260000, coll=36000,
               rho_scale=7.0, excl=0.9, floor_big=0.12, relief=0.08, col_span=8.0, len_scale=1.4, cluster_scale=1.8, talus=0.2, bank=0.2)
    return cv, prm


def cascade():
    """TT_Cave_Ledge_Cascade: a flowstone cascade pours 4.5 m down the north end of the hall into gour steps; upper gallery (N, +4.5 m), low mouth (S), side mouth on the steps (E, +0.65 m)"""
    cv = Cave2D('TT_Cave_Ledge_Cascade', 96, H0=6.2, wa=2.6, pa=2.2, k_corner=1.2, k_floor=0.8, wall_noise=(0.5, 0.2), head_noise=(0.3, 0.12),
                floor_noise=(0.05, 0.02), k_foot=1.0, wall_open_r=(1.2, 2.8),
                roof_ridge=(1.8, 1.3, 0.30), floor_tilt=(0.10, 0.06), funnel=(2.4, 0.8))
    cv.add_ellipse(0.0, 0.0, 7.4, 7.2)
    cv.add_floor(lambda x, y, c: 4.5 * np.clip((y + 3.6) / 8.8, 0.0, 1.0) + 0.08 * perlin(x * 2.2, y * 0.9, 1.7) * np.clip((y + 3.6) / 8.8, 0.0, 1.0))
    add_openings(cv, [S_('N', -2.0, 4.5, 3.0, (-2.0, 6.4)), S_('S', 1.0, 0.0, 3.0, (1.0, -6.4)), S_('E', -2.2, 0.65, 3.0, (6.7, -2.2))])
    cv.gours = [dict(x=2.2, y=-3.2, R=1.7, dx=0.0, dy=-1.0, steps=5, ds=2 * 1.7 / 5, h=0.12, lip=0.12, seed=3.0)]
    route(cv, 'up', [(1.0, -5.6), (0.0, -1.0), (-1.0, 2.5), (-2.0, 5.6)], 'W', 1.3, 1.3, sock=(1, 0))
    route(cv, 'S_E', [(1.0, -5.6), (3.0, -3.5), (5.8, -2.2)], 'W', 1.3, 1.2, sock=(1, 2))
    prm = dict(BASE, label='Cascade', seed=96, rx=6.6, ry=6.6, h=6.0, wall_amp=0.16, ribs=0.2, stalactites=12, stalagmites=3, pairs=4, hero=3, curtains=3,
               cracks=3, crack_len=(2.0, 4.0), len_st=(0.3, 1.2), fill=100, grid=0.12, voxel=0.07, vox5=0.045, budget=200000, coll=19000,
               rho_scale=4.0, excl=0.7, floor_big=0.10, relief=0.06, col_span=6.0, gours=1, gour_R=(2.0, 2.4), gour_steps=6, gour_h=0.14, talus=0.0)
    return cv, prm


def collapse():
    """TT_Cave_Ledge_Collapse: a collapse chamber: the floor is a cone of boulders rising 5.8 m to the east wall under a breakdown dome (bare rock); S, N and W mouths low, an E mouth at the crest (+4.2 m)"""
    cv = Cave2D('TT_Cave_Ledge_Collapse', 95, H0=6.0, use_arch=False, k_corner=1.3, k_floor=0.9, wall_noise=(0.7, 0.25), head_noise=(0.0, 0.0),
                floor_noise=(0.10, 0.04), k_foot=1.2, wall_open_r=(1.5, 4.0))
    cv.add_ellipse(0.0, 0.0, 12.0, 12.6)
    cx, cy = 8.0, 0.5

    def cone(x, y):
        return 5.8 * np.clip(1.0 - np.hypot(x - cx, y - cy) / 12.0, 0.0, 1.0)

    cv.add_floor(lambda x, y, c: cone(x, y))
    cv.p['H0'] = lambda x, y, c: np.maximum(2.3, 10.4 * arch(c['W2'] / 5.0, 2.2) - cone(x, y)) + 0.6 * perlin(x / 4.0 + 3, y / 4.0, 5.5) * 0.0
    add_openings(cv, [S_('S', 0.0, 0.0, 6.0, (0.0, -12.0)), S_('N', 0.0, 0.0, 6.0, (0.0, 12.0)), S_('W', -2.0, 0.0, 6.0, (-11.4, -2.0)),
                      S_('E', 0.5, 4.16, 3.0, (11.2, 0.5))])
    sw = [(0.0, -11.5), (2.5, -8.5), (6.5, -7.5), (9.5, -4.5), (7.0, -2.2), (10.2, -0.6), (11.0, 0.5)]
    ring = [(0.0, -11.5), (-6.0, -4.0), (-6.5, 4.0), (0.0, 11.5)]
    wn = [(-11.0, -2.0), (-6.0, -3.0), (0.0, -6.0), (4.0, -6.0)]
    route(cv, 'S_E_crest', sw, 'W', 1.3, 1.5, sock=(0, 3))
    route(cv, 'S_N', ring, 'W', 1.3, 1.5, sock=(0, 1))
    route(cv, 'W_to_S', wn + [(0.0, -11.5)], 'W', 1.3, 1.5, sock=(2, 0))
    scatter_rocks(cv, sw + ring + wn, 1.6, 70, 0.55, 1.9, (-2.0, 11.0, -11.0, 11.0), 95, zr=(0.5, 0.9))
    prm = dict(BASE, label='Collapse', seed=95, rx=12.0, ry=12.6, h=10.0, wall_amp=0.25, ribs=0.15, stalactites=6, stalagmites=0, pairs=0, hero=2, cracks=4,
               crack_len=(3.0, 6.0), len_st=(0.3, 1.4), fill=40, grid=0.20, voxel=0.12, vox5=0.07, budget=280000, coll=40000, rho_scale=6.0, excl=0.9,
               floor_big=0.05, relief=0.03, col_span=10.0, knob_amp=0.1, talus=0.0)
    return cv, prm


def gallery_crawl():
    """TT_Cave_Pass_GalleryCrawl: a long wide crawl gallery with rest pockets: prone stretches (roof 1.12 m), a crouch stretch (1.75 m), rest pockets (1.95 m), standing ends"""
    cv = Cave2D('TT_Cave_Pass_GalleryCrawl', 104, H0=2.8, wa=0.8, pa=2.3, k_corner=0.6, k_floor=0.5, wall_noise=(0.35, 0.14), head_noise=(0.08, 0.04),
                floor_noise=(0.04, 0.015), k_foot=1.0, wall_open_r=(1.2, 2.8),
                floor_tilt=(0.06, 0.05), funnel=(2.4, 0.6))
    pts = [(0, -10.5, 1.4), (0.3, -7.8, 1.9), (1.3, -4.5, 2.4), (-0.6, -1.5, 2.1), (-1.1, 1.5, 2.6), (0.9, 4.5, 2.2), (1.0, 7.5, 2.4), (-0.3, 9.2, 2.0), (0, 10.5, 1.4)]
    p = cv.add_path(pts, smooth=1.2)
    L = p.L
    u = L / 30.6                                   # control points given for a 30.6 m path
    ctrl = [(0, 2.8), (2.4, 2.8), (5.6, 1.22), (9.2, 1.22), (11.2, 2.0), (12.8, 2.0), (15.0, 1.88), (17.8, 1.88), (20.0, 1.22), (23.6, 1.22),
            (25.2, 2.0), (26.6, 2.0), (28.4, 2.8), (30.6, 2.8)]
    cv.prof_head = (Profile([(a * u, b) for a, b in ctrl], L, 0.9), 3.2)
    cv.add_floor(lambda x, y, c: 0.0 * x)
    add_openings(cv, [S_('S', 0.0, 0.0, 6.0, (0, -10.5)), S_('N', 0.0, 0.0, 6.0, (0, 10.5))])
    route(cv, 'main', path_pts(p), 'P', 1.3, 1.5)
    prm = dict(BASE, label='GalleryCrawl', seed=104, rx=3.6, ry=15.5, h=2.8, wall_amp=0.10, ribs=0.05, stalactites=6, hero=0, cracks=2, crack_len=(1.5, 2.5),
               len_st=(0.15, 0.5), fill=60, grid=0.10, voxel=0.06, vox5=0.04, budget=180000, coll=20000, crawl_mask=1, rho_scale=2.4, excl=0.5,
               knob_amp=0.05, knob2_amp=0.03, ledge_amp=0.03, floor_big=0.04)
    return cv, prm


def three_tier():
    """TT_Cave_Hall_ThreeTier: dramatic 3-layer cavern (+7.2 m upper gallery, +3.4 m mid rock-bridge/shelf, 0.0 m lower basin) with pointed asymmetric roof"""
    cv = Cave2D('TT_Cave_Hall_ThreeTier', 141, H0=10.5, wa=4.0, pa=2.0, k_corner=1.3, k_floor=0.8, wall_noise=(0.65, 0.24),
                head_noise=(0.55, 0.22), floor_noise=(0.06, 0.02), k_foot=1.1, wall_open_r=(1.3, 3.4),
                roof_ridge=(2.5, 1.3, 0.35), floor_tilt=(0.10, 0.07), funnel=(3.0, 1.0))
    cv.add_ellipse(0.0, 0.0, 11.5, 15.0)
    cv.add_floor(lambda x, y, c: 3.4 * sm01((y + 6.5) / 8.0))
    cv.add_floor(lambda x, y, c: 3.8 * sm01((y - 1.5) / 8.5) * sm01((-x + 4.5) / 9.0))
    cv.add_column(-2.2, 1.5, 1.4, seed=141)
    cv.add_column(3.0, -3.5, 1.2, seed=142)
    add_openings(cv, [
        S_('S', 0.0, 0.0, 5.0, (0.0, -14.2)),
        S_('E', -1.0, 3.4, 5.0, (10.7, -1.0)),
        S_('N', -3.0, 7.2, 5.0, (-3.0, 14.2)),
    ])
    route(cv, 'S_E_mid', [(0.0, -13.8), (3.5, -9.0), (6.5, -4.0), (10.3, -1.0)], 'W', 1.3, 1.4, sock=(0, 1))
    route(cv, 'E_N_top', [(10.3, -1.0), (6.5, 3.0), (2.0, 7.5), (-3.0, 13.8)], 'W', 1.3, 1.4, sock=(1, 2))
    route(cv, 'S_N_full', [(0.0, -13.8), (4.5, -7.0), (6.5, 0.0), (2.5, 7.5), (-3.0, 13.8)], 'W', 1.3, 1.4, sock=(0, 2))
    prm = dict(BASE, label='ThreeTier', seed=141, rx=11.5, ry=15.0, h=12.0, wall_amp=0.22, ribs=0.14, stalactites=26, stalagmites=8,
               pairs=6, hero=4, columns=2, cracks=5, crack_len=(2.5, 5.0), len_st=(0.4, 2.0), fill=160, grid=0.18, voxel=0.10, vox5=0.06,
               budget=240000, coll=32000, rho_scale=5.5, excl=0.8, floor_big=0.10, relief=0.07, col_span=7.0, talus=0.15, bank=0.2)
    return cv, prm


def switchback():
    """TT_Cave_Ledge_Switchback: steep 3-tier canyon switchback (+5.6 m N -> +2.8 m W -> 0.0 m S) around a central rock island"""
    cv = Cave2D('TT_Cave_Ledge_Switchback', 142, H0=8.8, use_arch=False, k_corner=0.9, k_floor=0.6, wall_noise=(0.45, 0.18),
                head_noise=(0.50, 0.20), floor_noise=(0.06, 0.02), lean=(0.15, 0.0), k_foot=1.0, wall_open_r=(1.2, 3.0),
                roof_ridge=(2.2, 1.4, 0.35), floor_tilt=(0.11, 0.07), funnel=(2.6, 0.9))
    cv.add_ellipse(0.0, 0.0, 8.5, 12.5)
    cv.add_island(0.5, 0.0, 2.4, 3.6, rot=12.0)
    cv.add_floor(lambda x, y, c: 2.8 * sm01((y + 6.0) / 7.5) * sm01((-x + 5.0) / 8.0) + 2.8 * sm01((y - 1.5) / 7.5))
    add_openings(cv, [
        S_('S', 1.0, 0.0, 4.0, (1.0, -11.8)),
        S_('W', 0.0, 2.8, 4.0, (-7.8, 0.0)),
        S_('N', -1.5, 5.6, 4.0, (-1.5, 11.8)),
    ])
    route(cv, 'S_W_mid', [(1.0, -11.4), (-3.5, -7.5), (-5.5, -3.0), (-7.4, 0.0)], 'W', 1.3, 1.3, sock=(0, 1))
    route(cv, 'W_N_top', [(-7.4, 0.0), (-5.2, 4.5), (-3.5, 8.0), (-1.5, 11.4)], 'W', 1.3, 1.3, sock=(1, 2))
    prm = dict(BASE, label='Switchback', seed=142, rx=8.5, ry=12.5, h=10.0, wall_amp=0.18, ribs=0.12, stalactites=16, stalagmites=4,
               pairs=4, hero=3, cracks=4, crack_len=(2.0, 4.5), len_st=(0.3, 1.6), fill=110, grid=0.14, voxel=0.08, vox5=0.05,
               budget=200000, coll=24000, rho_scale=4.5, excl=0.7, floor_big=0.08, relief=0.06, col_span=6.0)
    return cv, prm


def nutty_putty():
    """TT_Cave_Grotto_NuttyPutty: Nutty Putty homage - flat prone entry (forces prone BEFORE any steep slope),
    long winding True Birth Canal gently descending (-1.8 m) to the Adler chamber, and long False Birth Canal
    with a gradual smooth curve from <30 deg down into a ~60 deg plunge to -5.8 m."""
    cv = Cave2D('TT_Cave_Grotto_NuttyPutty', 143, H0=2.8, wa=0.8, pa=2.2, k_corner=0.6, k_floor=0.5, wall_noise=(0.25, 0.09),
                head_noise=(0.08, 0.03), floor_noise=(0.025, 0.010), k_foot=0.9, wall_open_r=(1.2, 2.8),
                roof_ridge=(0.8, 1.3, 0.22), floor_tilt=(0.03, 0.02), funnel=(2.2, 0.7))
    # Main entry -> long flat prone crawl -> fork -> long winding True Birth Canal (right, gently descending) -> Adler chamber
    p_main = cv.add_path([
        (0.0, -13.0, 1.45),
        (0.0, -10.0, 1.55),
        (-0.3, -6.0, 1.55),
        (0.2, -2.0, 1.75),
        (2.8, 1.5, 1.55),
        (4.8, 5.5, 1.50),
        (5.6, 9.5, 1.55),
        (5.8, 12.2, 2.60),
    ], smooth=1.0)
    # Long False Birth Canal (left branch: ~30 m horizontal, steepening downward chute getting narrower and lower, no flat floor)
    p_false = cv.add_path([
        (0.2, -2.0, 1.45),
        (-3.2, 2.1, 1.25),
        (-6.8, 6.5, 1.05),
        (-10.4, 10.9, 0.80),
        (-14.0, 15.3, 0.50),
        (-17.0, 18.9, 0.28),
        (-19.0, 21.3, 0.14),
    ], smooth=0.9)
    cv.add_ellipse(5.8, 13.6, 2.8, 2.6, rot=12.0)

    L = p_main.L
    # Drop ceiling to prone (1.22 m) early while floor is still flat (s=4.5..7.5 m), so player is already prone before the fork
    cv.prof_head = (Profile([
        (0.0, 2.75), (2.2, 2.75), (4.8, 1.22), (L - 5.2, 1.22), (L - 3.0, 3.4), (L, 3.6)
    ], L, 0.8), 2.5)
    # False branch headroom: gradually less high all the way down into the narrow pinch
    cv.add_zone(-3.2, 2.1, 2.8, 3.2, -40.0, 1.20, fall=2.0)
    cv.add_zone(-6.8, 6.5, 2.8, 3.2, -40.0, 1.00, fall=2.0)
    cv.add_zone(-10.4, 10.9, 2.8, 3.2, -40.0, 0.80, fall=2.0)
    cv.add_zone(-14.0, 15.3, 2.8, 3.2, -40.0, 0.58, fall=2.0)
    cv.add_zone(-17.0, 18.9, 2.6, 3.0, -40.0, 0.38, fall=1.8)
    cv.add_zone(-19.0, 21.3, 2.4, 2.8, -40.0, 0.24, fall=1.6)
    # No stalactites or other formations in the false branch
    cv.exclude2d = lambda x, y: (x < -0.5) & (y > -1.5)

    def false_gradual(x, y, c):
        # Distance along false branch from fork (0.2, -2.0) along (-0.638, 0.770) (total ~30.1 m)
        dx, dy = x - 0.2, y + 2.0
        s = dx * (-0.638) + dy * 0.770
        d_f, _ = p_false.query(x, y)
        w_branch = 1.0 - sm01((d_f - 1.7) / 1.5)
        # Start flat at the fork (0 deg tangent at s=2.5 m), then curve smoothly steeper down to -18.0 m at s=30.0 m
        u = np.clip((s - 2.5) / 27.5, 0.0, 1.0)
        drop = -18.0 * (u ** 2.2)
        return drop * w_branch

    # Both branches descend gently past the fork (flat until y=-4.5 so player can go prone on flat ground!)
    cv.add_floor(lambda x, y, c: -0.30 * sm01((y + 4.5) / 3.0)
                                 - 1.50 * sm01((x - 0.8) / 3.5) * sm01((y + 1.0) / 10.0)
                                 + false_gradual(x, y, c))

    add_openings(cv, [S_('S', 0.0, 0.0, 5.0, (0.0, -13.0))])
    route(cv, 'to_adler', [(0.0, -12.6), (-0.3, -6.0), (0.2, -2.0), (2.8, 1.5), (4.8, 5.5), (5.8, 12.6)], 'P', 1.3, 1.3, sock=(0, 0))
    prm = dict(BASE, label='NuttyPutty', seed=143, rx=20.0, ry=22.5, h=3.6, wall_amp=0.10, ribs=0.06, stalactites=6, stalagmites=2,
               hero=0, cracks=2, crack_len=(1.5, 2.5), len_st=(0.15, 0.6), fill=45, grid=0.12, voxel=0.06, vox5=0.04,
               budget=200000, coll=32000, crawl_mask=1, min_clear=0.92, rho_scale=2.0, excl=0.45,
               knob_amp=0.05, knob2_amp=0.03, ledge_amp=0.03, floor_big=0.04)
    return cv, prm


# ---------------------------------------------------------------------------------------------------------------------
# lake_odd: the Hall_Lake room (same seed, ellipse, floor terraces, ledge) with FREE sockets instead of the 90 degree pattern.
# Select a preset with W2_ODD=A|B|C (W2_ASSET=lake_odd) or give your own with W2_SOCKETS=<json string or path of a json file>:
#   {"name": "X", "sockets": [{"side": "S", "base": [0, -10.3], "shift": -2.3, "yaw": -12, "dz": 0.0, "ramp": [rise, length, width]}, ...]}
#   side   the wall the socket belongs to (S/E/N/W = the axis its yaw is counted from)       base  the default mouth point (x, y) on the rim
#   shift  metres along the wall from base, counter-clockwise positive (or rim_deg = the ellipse parameter in degrees, 0 = east)
#   yaw    degrees off the side's axis, counter-clockwise from above      dz  floor height at the mouth      ramp  optional extra floor rise before the mouth
# Level ring: only yaw is free (the ring stays horizontal); a sloping passage is the business of an adapter piece.
ODD_PRESETS = {
    'A': dict(name='A', sockets=[dict(side='S', base=(0.0, -10.3), shift=-2.3, yaw=-12.0, dz=0.0), dict(side='E', base=(14.2, 3.0), shift=-2.5, yaw=9.0, dz=1.2),
                                 dict(side='N', base=(-4.0, 10.3), shift=2.5, yaw=17.0, dz=2.0), dict(side='W', base=(-14.2, 2.0), shift=2.0, yaw=-6.0, dz=0.0)]),
    'B': dict(name='B', sockets=[dict(side='S', base=(0.0, -10.3), shift=-4.0, yaw=-33.0, dz=0.0), dict(side='E', base=(14.2, 3.0), shift=4.0, yaw=24.0, dz=2.5, ramp=(1.4, 7.0, 4.0)),
                                 dict(side='N', base=(-4.0, 10.3), shift=-3.5, yaw=38.0, dz=1.2), dict(side='W', base=(-14.2, 2.0), shift=3.0, yaw=-21.0, dz=0.6)]),
    'C': dict(name='C', sockets=[dict(side='E', rim_deg=40.0, k=0.94, yaw=45.0, dz=0.8), dict(side='N', base=(-4.0, 10.3), shift=1.5, yaw=20.0, dz=3.4, ramp=(2.2, 9.0, 5.0)),
                                 dict(side='W', base=(-14.2, 2.0), shift=3.0, yaw=-8.0, dz=0.0)]),
}
_AX_AZ = {'E': 0.0, 'N': 90.0, 'W': 180.0, 'S': -90.0}
_RX, _RY = 15.0, 11.0


def _rim_walk(x, y, shift):
    """move (x, y) along the ellipse through it (same k = x/15 ellipse family) by `shift` metres, counter-clockwise positive"""
    k = math.sqrt((x / _RX) ** 2 + (y / _RY) ** 2)
    t = math.atan2(y / (_RY * k), x / (_RX * k))
    n = 200
    for _ in range(n):
        sp = math.hypot(_RX * k * math.sin(t), _RY * k * math.cos(t))
        t += (shift / n) / sp
    return _RX * k * math.cos(t), _RY * k * math.sin(t)


def _odd_spec():
    import json
    spec = os.environ.get('W2_SOCKETS')
    if spec:
        spec = json.load(open(spec)) if os.path.exists(spec) else json.loads(spec)
        return spec
    return ODD_PRESETS[os.environ.get('W2_ODD', 'A')]


def lake_odd():
    spec = _odd_spec()
    cv = Cave2D('TT_Cave_Hall_Lake_Odd' + spec['name'], 84, H0=8.0, wa=4.5, pa=2.2, k_corner=1.4, k_floor=0.9, wall_noise=(0.7, 0.25), head_noise=(0.5, 0.2),
                floor_noise=(0.06, 0.02), k_foot=1.2, wall_open_r=(1.3, 3.6),
                roof_ridge=(2.0, 1.3, 0.25), floor_tilt=(0.12, 0.08), funnel=(3.0, 1.0))
    cv.add_ellipse(0.0, 0.0, _RX, _RY)
    cv.add_floor(lambda x, y, c: -2.2 * terraces(bump(x, y, 0.0, 0.0, 7.4, 4.6, 0.0, 4.8), 7, 0.5))
    cv.add_floor(lambda x, y, c: 1.2 * sm01((x - 8.5) / 5.5) * sm01((y + 2.0) / 5.0))
    cv.add_floor(lambda x, y, c: 2.0 * sm01((y - 0.0) / 11.0) * sm01((-x + 4.0) / 11.0))
    ops, mouths = [], []
    for s in spec['sockets']:
        if 'rim_deg' in s:
            k = s.get('k', 0.94)
            t = math.radians(s['rim_deg'])
            xy = (_RX * k * math.cos(t), _RY * k * math.sin(t))
        else:
            xy = _rim_walk(s['base'][0], s['base'][1], s.get('shift', 0.0))
        yaw = float(s.get('yaw', 0.0))
        ops.append(S_(s['side'], 0.0, s.get('dz', 0.0), 6.0, (round(xy[0], 3), round(xy[1], 3)), yaw=yaw))
        az = math.radians(_AX_AZ[s['side']] + yaw)
        mouths.append((xy, (math.cos(az), math.sin(az)), s))
        if s.get('ramp'):
            rise, ln, wd = s['ramp']
            mx, my = xy
            hx, hy = math.cos(az), math.sin(az)
            cv.add_floor(lambda x, y, c, mx=mx, my=my, hx=hx, hy=hy, rise=rise, ln=ln, wd=wd:
                         rise * sm01(((x - mx) * hx + (y - my) * hy + ln + 2.0) / ln) * np.exp(-(((-(x - mx) * hy + (y - my) * hx)) / wd) ** 2))
    add_openings(cv, ops)
    n = len(ops)
    for i in range(n):
        for j in range(i + 1, n):
            (xi, hi, _), (xj, hj, _) = mouths[i][:3], mouths[j][:3]
            ti = math.atan2(xi[1] / _RY, xi[0] / _RX)
            tj = math.atan2(xj[1] / _RY, xj[0] / _RX)
            dt = (tj - ti + math.pi) % (2 * math.pi) - math.pi          # the shorter way round
            pts = [xi, (xi[0] - hi[0] * 3.0, xi[1] - hi[1] * 3.0)]
            for q in range(1, 7):
                tt = ti + dt * q / 7.0
                pts.append((_RX * 0.82 * math.cos(tt), _RY * 0.82 * math.sin(tt)))
            pts += [(xj[0] - hj[0] * 3.0, xj[1] - hj[1] * 3.0), xj]
            route(cv, 'R%d_%d' % (i, j), pts, 'W', 1.3, 1.3, sock=(i, j))
    prm = dict(BASE, label='Lake', seed=84, rx=15.0, ry=11.0, h=8.0, wall_amp=0.2, ribs=0.12, stalactites=30, stalagmites=8, pairs=8, hero=5, columns=3, cracks=6,
               crack_len=(3.0, 6.0), crack_density=9.0, len_st=(0.4, 2.2), fill=200, grid=0.20, voxel=0.12, vox5=0.07, budget=260000, coll=36000,
               rho_scale=7.0, excl=0.9, floor_big=0.12, relief=0.08, col_span=8.0, len_scale=1.4, cluster_scale=1.8, talus=0.2, bank=0.2)
    return cv, prm


ASSETS = {'pillars': pillars, 'lake': lake, 'lake_odd': lake_odd, 'cascade': cascade, 'collapse': collapse, 'gallerycrawl': gallery_crawl,
          'threetier': three_tier, 'switchback': switchback, 'nuttyputty': nutty_putty}
