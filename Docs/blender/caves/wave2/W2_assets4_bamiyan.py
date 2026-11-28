"""W2_assets4_bamiyan: 5 Bamiyan Valley sandstone/travertine underground locations for the W2 shape engine."""
import math
import numpy as np
from W2_engine import *
from W2_assets import BASE, S_, add_openings, route, path_pts


def travertine():
    """TT_Bamiyan_Grotto_Travertine: Band-e Amir style stepped travertine terrace grotto with rimstone pools and crusty popcorn."""
    cv = Cave2D('TT_Bamiyan_Grotto_Travertine', 201, H0=3.0, wa=0.9, pa=2.4, k_corner=0.6, k_floor=0.5,
                wall_noise=(0.22, 0.07), head_noise=(0.08, 0.03), floor_noise=(0.03, 0.012),
                wall_open_r=(1.2, 2.6), roof_ridge=(0.7, 1.1, 0.16), floor_tilt=(0.02, 0.0))
    p = cv.add_path([(0.0, -9.0, 1.35), (0.3, -6.0, 1.60), (-0.6, -2.2, 2.45), (0.5, 2.2, 2.55), (0.2, 6.0, 1.60), (0.0, 9.0, 1.35)], smooth=1.0)
    cv.add_ellipse(-1.2, -0.5, 3.1, 4.4, rot=16.0)
    cv.add_ellipse(0.9, 1.2, 2.4, 3.4, rot=-10.0)
    L = p.L
    cv.prof_head = (Profile([(0.0, 2.85), (2.4, 2.85), (5.2, 3.25), (L - 5.2, 3.25), (L - 2.4, 2.85), (L, 2.85)], L, 0.9), 2.5)
    # 3 stepped rimstone terraces descending S -> N on the west/center, with a dry walking rim on the east (+0.8..+2.5)
    def terrace_floor(x, y, c):
        walk_rim = sm01((x - 0.5) / 0.8)
        step1 = -0.35 * sm01((y + 3.6) / 0.6)
        step2 = -0.35 * sm01((y + 0.4) / 0.6)
        step3 = -0.35 * sm01((y - 2.6) / 0.6)
        raw = step1 + step2 + step3
        # Smoothly return to 0.0 well before N opening
        exit_w = 1.0 - sm01((y - 3.6) / 3.2)
        return raw * exit_w * (1.0 - 0.92 * walk_rim)
    cv.add_floor(terrace_floor)
    add_openings(cv, [S_('S', 0.0, 0.0, 4.5, (0.0, -9.0)), S_('N', 0.0, 0.0, 4.5, (0.0, 9.0))])
    route(cv, 'main', [(0.0, -8.5), (0.7, -4.5), (1.0, 0.0), (0.7, 4.5), (0.0, 8.5)], 'W', 1.3, 1.3)
    prm = dict(BASE, label='Travertine', seed=201, rx=5.2, ry=9.8, h=3.6, gours=14, pools=3,
               stalactites=0, stalagmites=0, straws=0, fill=0, knob_amp=0.14, knob2_amp=0.07, ledge_amp=0.10,
               cracks=1, crack_len=(1.5, 2.5), grid=0.11, voxel=0.055, vox5=0.04, budget=170000, coll=22000, excl=0.5)
    return cv, prm


def sanctuary():
    """TT_Bamiyan_Hall_Sanctuary: Rock-cut sandstone sanctuary / hideout with vaulted sleeping/ammo niches and carved pillars."""
    cv = Cave2D('TT_Bamiyan_Hall_Sanctuary', 202, H0=3.4, wa=0.85, pa=3.2, k_corner=0.35, k_floor=0.35,
                wall_noise=(0.10, 0.04), head_noise=(0.05, 0.02), floor_noise=(0.02, 0.008),
                wall_open_r=(1.2, 2.6), roof_ridge=(0.6, 1.0, 0.12))
    p = cv.add_path([(0.0, -9.0, 1.35), (0.0, -5.8, 1.55), (0.0, 0.0, 3.30), (0.0, 5.8, 1.55), (0.0, 9.0, 1.35)], smooth=0.7)
    cv.add_ellipse(0.0, 0.0, 3.6, 4.2, rot=0.0)
    # 3 chisel-cut vaulted side niches (sleeping/ammo alcoves)
    cv.add_ellipse(-3.7, -2.0, 1.4, 1.3, rot=0.0)
    cv.add_ellipse(-3.7, 2.0, 1.4, 1.3, rot=0.0)
    cv.add_ellipse(3.7, 0.0, 1.6, 1.6, rot=0.0)
    # 2 carved sandstone pillars
    cv.add_island(-1.5, -1.4, 0.62, 0.62)
    cv.add_island(1.5, 1.4, 0.62, 0.62)
    L = p.L
    cv.prof_head = (Profile([(0.0, 2.75), (2.4, 2.75), (5.2, 3.55), (L - 5.2, 3.55), (L - 2.4, 2.75), (L, 2.75)], L, 0.8), 2.5)
    # Raised rock-cut sleeping/ammo ledges (+0.45 m) inside the side niches
    cv.add_floor(lambda x, y, c: 0.45 * (sm01((abs(x) - 2.9) / 0.45) * (1.0 - sm01((abs(y) - 3.5) / 0.7))))
    add_openings(cv, [S_('S', 0.0, 0.0, 4.5, (0.0, -9.0)), S_('N', 0.0, 0.0, 4.5, (0.0, 9.0))])
    route(cv, 'main', [(0.0, -8.5), (0.0, -3.5), (0.0, 0.0), (0.0, 3.5), (0.0, 8.5)], 'W', 1.3, 1.3)
    prm = dict(BASE, label='Sanctuary', seed=202, rx=6.0, ry=9.8, h=3.9, stalactites=0, stalagmites=0, straws=0, fill=0,
               wall_amp=0.06, ribs=0.04, knob_amp=0.03, ledge_amp=0.04, floor_big=0.02,
               grid=0.11, voxel=0.055, vox5=0.04, budget=165000, coll=20000, excl=0.5)
    return cv, prm


def karez():
    """TT_Bamiyan_Pass_Karez: Hand-dug karez/qanat aqueduct trench with cistern basin and open vertical ventilation shaft + camouflage berm."""
    cv = Cave2D('TT_Bamiyan_Pass_Karez', 203,
                H0=lambda x, y, c: 2.8 + 2.6 * (1.0 - sm01((np.hypot(x, y) - 1.05) / 0.45)),
                wa=0.75, pa=2.6, k_corner=0.4, k_floor=0.4,
                wall_noise=(0.12, 0.04), head_noise=(0.06, 0.02), floor_noise=(0.02, 0.008),
                wall_open_r=(1.1, 2.4))
    p = cv.add_path([(0.0, -11.0, 1.35), (0.0, -6.0, 1.50), (0.0, 0.0, 2.40), (0.0, 6.0, 1.50), (0.0, 11.0, 1.35)], smooth=0.8)
    cv.add_ellipse(0.0, 0.0, 2.6, 2.6, rot=0.0)
    L = p.L
    cv.prof_head = (Profile([(0.0, 2.65), (3.0, 2.65), (L / 2 - 2.0, 5.4), (L / 2 + 2.0, 5.4), (L - 3.0, 2.65), (L, 2.65)], L, 0.8), 2.5)
    # Recessed water channel along the west side (x in [-1.0, -0.1]) + deeper central cistern basin (-0.65 m)
    def karez_floor(x, y, c):
        trench = -0.45 * (1.0 - sm01((x + 0.55 - 0.45) / 0.25)) * sm01((x + 1.2) / 0.25) * (1.0 - sm01((abs(y) - 9.0) / 1.0))
        cistern = -0.35 * (1.0 - sm01((np.hypot(x, y) - 1.6) / 0.5))
        return trench + cistern
    cv.add_floor(karez_floor)
    cv.sky_shaft = dict(x=0.0, y=0.0, r=1.05, z_top=5.9, berm_r=4.8, berm_h=0.45, skirt_drop=1.1)
    add_openings(cv, [S_('S', 0.0, 0.0, 4.2, (0.0, -11.0)), S_('N', 0.0, 0.0, 4.2, (0.0, 11.0))])
    route(cv, 'main', [(0.0, -10.5), (0.35, -5.0), (1.1, 0.0), (0.35, 5.0), (0.0, 10.5)], 'W', 1.2, 1.2)
    prm = dict(BASE, label='Karez', seed=203, rx=5.2, ry=12.0, h=7.5, stalactites=0, stalagmites=0, straws=0, fill=0,
               wall_amp=0.07, ribs=0.04, knob_amp=0.04, ledge_amp=0.03, floor_big=0.02,
               grid=0.12, voxel=0.06, vox5=0.032, budget=210000, coll=24000, excl=0.5)
    return cv, prm


def fault_slot():
    """TT_Bamiyan_Pass_FaultSlot: Tall narrow tectonic sandstone fissure (6.8 m high) with asymmetric wedged chockstones."""
    cv = Cave2D('TT_Bamiyan_Pass_FaultSlot', 204, H0=6.8, wa=0.70, pa=2.0, k_corner=0.35, k_floor=0.45,
                wall_noise=(0.16, 0.05), head_noise=(0.20, 0.07), floor_noise=(0.04, 0.015),
                wall_open_r=(1.2, 2.6), open_h=2.65, roof_ridge=(0.5, 0.9, 0.30), floor_tilt=(0.05, 0.0))
    p = cv.add_path([(0.0, -9.5, 1.35), (-0.2, -6.5, 1.25), (-1.4, -2.0, 1.15), (0.9, 2.2, 1.15), (0.4, 6.2, 1.25), (0.0, 9.5, 1.35)], smooth=0.9)
    L = p.L
    # Opens from 2.75 m at portals into a towering 6.8 m narrow fissure
    cv.prof_head = (Profile([(0.0, 2.75), (2.2, 2.75), (4.5, 6.8), (L - 4.5, 6.8), (L - 2.2, 2.75), (L, 2.75)], L, 0.9), 2.5)
    # 3 asymmetric wedged chockstones jammed overhead between the fissure walls
    cv.add_rock(-1.0, -2.0, 3.2, 0.85, 0.75, 0.55, seed=11)
    cv.add_rock(0.0, 0.4, 4.9, 0.85, 1.15, 0.65, seed=12)
    cv.add_rock(0.8, 3.2, 3.7, 0.80, 0.75, 0.55, seed=13)
    add_openings(cv, [S_('S', 0.0, 0.0, 4.2, (0.0, -9.5)), S_('N', 0.0, 0.0, 4.2, (0.0, 9.5))])
    route(cv, 'main', path_pts(p), 'W', 1.2, 1.2)
    prm = dict(BASE, label='FaultSlot', seed=204, rx=4.2, ry=10.5, h=8.5, stalactites=0, stalagmites=0, straws=0, fill=0,
               boulders=0, talus=0.0, wall_amp=0.10, ribs=0.07, knob_amp=0.05, ledge_amp=0.06,
               grid=0.11, voxel=0.055, vox5=0.04, budget=170000, coll=22000, excl=0.4)
    return cv, prm


def breakdown():
    """TT_Bamiyan_Chamber_Breakdown: Compact asymmetrical conglomerate dome with off-center talus cone under a blind chimney."""
    cv = Cave2D('TT_Bamiyan_Chamber_Breakdown', 205,
                H0=lambda x, y, c: 3.9 + 2.7 * (1.0 - sm01((np.hypot(x + 0.7, y - 0.4) - 1.6) / 0.85)),
                wa=0.9, pa=2.3, k_corner=0.65, k_floor=0.55,
                wall_noise=(0.28, 0.10), head_noise=(0.14, 0.05), floor_noise=(0.06, 0.02),
                wall_open_r=(1.2, 2.6), roof_ridge=(0.8, 1.2, 0.25), floor_tilt=(0.06, -0.03))
    p = cv.add_path([(0.0, -9.5, 1.35), (0.3, -5.8, 1.80), (-0.5, 0.0, 4.20), (0.2, 5.8, 1.80), (0.0, 9.5, 1.35)], smooth=1.0)
    cv.add_ellipse(-0.9, 0.6, 4.4, 4.8, rot=22.0)
    cv.add_ellipse(1.2, -1.0, 3.2, 3.6, rot=-15.0)
    L = p.L
    cv.prof_head = (Profile([(0.0, 2.75), (2.3, 2.75), (L / 2 - 2.3, 6.6), (L / 2 + 2.3, 6.6), (L - 2.3, 2.75), (L, 2.75)], L, 0.9), 2.5)
    # Off-center talus scree cone (+1.65 m) forcing players around the eastern perimeter
    cv.add_floor(lambda x, y, c: 1.65 * np.exp(-(((x + 0.7) ** 2 + (y - 0.4) ** 2) / (2.5 * 2.5))))
    add_openings(cv, [S_('S', 0.0, 0.0, 4.5, (0.0, -9.5)), S_('N', 0.0, 0.0, 4.5, (0.0, 9.5))])
    route(cv, 'main', [(0.0, -9.0), (1.7, -5.0), (2.7, 0.0), (1.8, 5.0), (0.0, 9.0)], 'W', 1.3, 1.3)
    prm = dict(BASE, label='Breakdown', seed=205, rx=6.2, ry=10.5, h=7.0, stalactites=0, stalagmites=0, straws=0, fill=0,
               boulders=10, talus=0.28, wall_amp=0.14, ribs=0.06, knob_amp=0.08, ledge_amp=0.06,
               grid=0.12, voxel=0.06, vox5=0.04, budget=180000, coll=22000, excl=0.5)
    return cv, prm


ASSETS = {
    'travertine': travertine,
    'sanctuary': sanctuary,
    'karez': karez,
    'faultslot': fault_slot,
    'breakdown': breakdown,
}
