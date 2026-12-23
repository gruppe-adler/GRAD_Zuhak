"""W2_engine: the shape engine for the wave-2 cave assets (numpy only, Blender-free).

A `Cave2D` is a 2.5D cave: a footprint (smooth union of centre-line paths with a half width, and ellipses, minus rock islands), a floor
function and a headroom function of position (and of the main path's arc length), plus SDF extras: free-standing rocks, columns from floor
to ceiling, 3D pockets, and 'dug' tubes (the TT dug kit's exact 1.4 x 2.1 m inner profile) for the dug-to-cave transitions.
sdf(X, Y, Z) < 0 is air.  Everything random is seeded; the same numbers give the same cave.
"""
import math
import os
import itertools
import numpy as np
from W2_helpers import (perlin, fbm, sm01, smax, smin, gauss_smooth, Polyline, Ramp, mt_surface, eval_grid, to_bmesh)

APRON = os.environ.get('W2_APRON', '0') == '1'                   # irregular scree apron in front of every opening (off by default: the installed shells were built without)
APRON_LU = float(os.environ.get('W2_APRON_LU', '5.5'))           # half length along the passage axis (m)
APRON_LV = float(os.environ.get('W2_APRON_LV', '4.5'))           # half width across (m)
APRON_CU = float(os.environ.get('W2_APRON_CU', '1.6'))           # centre, inward from the mouth point (m)


BAY = os.environ.get('SHELL_BAY', '1') == '1'                    # organic funnel bay at every outlet (SHELL_BAY=0 = the old straight prism hole through a thin wall)
BAY_R = float(os.environ.get('SHELL_BAY_R', '3.8'))              # half width of the bay where it meets the room (m); a lobed bulge of 3.5-4.5 m radius fills it
BAY_RV = float(os.environ.get('SHELL_BAY_RV', '2.7'))            # half height of the bay mouth (m)
BAY_D = float(os.environ.get('SHELL_BAY_D', '2.4'))              # depth of the bay behind the room rim along the outlet axis (m): the socket plane sits 0.55 m behind its end
BAY_RAG = float(os.environ.get('SHELL_BAY_RAG', '0.14'))         # lobe / ragged amplitude of the bay section (fraction of the radius)

RING = os.environ.get('SHELL_RING', '1') == '1'                  # outlets on the grid ring (SHELL_RING=0 = the old rule: at least 15 degrees OFF the axes, anywhere on the rim)
RING_TILE = float(os.environ.get('SHELL_RING_TILE', '4.0'))      # grid tile (m)
RING_DMIN = float(os.environ.get('SHELL_RING_DMIN', '2.0'))      # least distance rim -> footprint edge (m) (rock margin; the bay + sleeve fill the rest of the ring tile)
RING_TOL = float(os.environ.get('SHELL_RING_TOL', '25.0'))       # interface heading at most this many degrees off the edge normal
RING_BAYM = float(os.environ.get('SHELL_RING_BAYM', '1.5'))      # the funnel bay's wide mouth (BAY_R * 1.2 each side, 1 m in front of the rim; SHELL_RING_BAYSTRICT=1: 1.35 / 1.8) keeps this much rock to every footprint edge (0 = off)
RING_BAYSTRICT = os.environ.get('SHELL_RING_BAYSTRICT', '0') == '1'   # 1: check the bay's measured outer reach (BAY_R*1.35 wide, 1.8 m in front of the rim) instead of the nominal one (1.2 / 1.0); fewer outlets in small rooms

RELIEF = os.environ.get('W2_RELIEF', '0') == '1'                 # no flat floors: scree banks to the walls, swells, ledges (off by default)
RELIEF_SCREE = float(os.environ.get('W2_RELIEF_SCREE', '0.70'))
RELIEF_MACRO = float(os.environ.get('W2_RELIEF_MACRO', '0.55'))
RELIEF_LEDGE = float(os.environ.get('W2_RELIEF_LEDGE', '0.25'))


def mk_ring(hw, H, r, nf=4, na=6):
    """the new TT dug kit's ring profile (a copy of mk_profile in tunnelkit_build_clear.py: flat floor, quarter-circle fillet r, straight wall,
    elliptical shoulder, flat crown; 24 points, counter-clockwise, x across, z up from the floor)"""
    cr = min(0.3, hw * 0.45)
    zws = r + 0.55 * (H - r)
    right = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        right.append((hw - r + r * math.cos(a), r + r * math.sin(a)))
    right.append((hw, zws))
    for i in range(1, na + 1):
        a = math.radians(90 * i / na)
        right.append((cr + (hw - cr) * math.cos(a), zws + (H - zws) * math.sin(a)))
    left = [(-x, z) for x, z in reversed(right)]
    return right + left


RING_S = mk_ring(0.80, 2.20, 0.30)      # the dug kit's standing ring, 1.6 m x 2.2 m clear, fillet 0.30 (user decision 2026-11-24, no timber)
KIT_INNER = RING_S                      # what a 'dug tube' is made of


def mk_outlet(hw=1.60, H=3.60, npts=28, seed=101):
    """Organic irregular arched cave outlet profile (no flat 90-degree corners, slight natural asymmetry).
    Oversized to enclose the largest mouth end cross-section; smaller entries seal inside it with their rock collar."""
    pts = []
    rng = np.random.default_rng(seed)
    ph1, ph2 = float(rng.uniform(0, math.tau)), float(rng.uniform(0, math.tau))
    for k in range(npts):
        # Start near bottom centre, go counter-clockwise around the organic arch
        t = math.tau * k / npts
        sa, ca = math.sin(t - math.pi / 2), math.cos(t - math.pi / 2)
        # Rounded bottom trough, wider belly around waist, gently tapered domed crown
        if sa < 0:
            x = hw * 0.92 * ca * (1.0 - 0.12 * sa * sa)
            z = 0.28 * H * (1.0 + sa) - 0.08 * (1.0 + sa) * abs(ca)
        else:
            x = hw * ca * (1.0 - 0.24 * sa ** 1.6)
            z = 0.28 * H + 0.72 * H * (sa ** 0.92)
        # Mild organic wobble so no segment is straight or symmetric
        wob = 1.0 + 0.045 * math.sin(3 * t + ph1) + 0.03 * math.cos(5 * t + ph2)
        pts.append((float(x * wob), float(max(0.0, z * (0.98 + 0.025 * math.sin(2 * t + ph2))))))
    return pts


CAVE_OUTLET = mk_outlet(1.95, 3.60)     # oversized organic outlet (~3.9 m wide x ~3.6 m high, encloses even TwinLobe 3.6 m, no 90-deg corners)


def dist_from_cardinal_deg(az_deg):
    """Shortest angular distance (0..45 deg) from the 4 cardinal 90-degree axes (0, 90, 180, 270)."""
    a = az_deg % 360.0
    return min(abs(((a - c + 180.0) % 360.0) - 180.0) for c in (0.0, 90.0, 180.0, 270.0))


def _axis_for_az(az_deg):
    """Return nearest cardinal side name ('E','N','W','S') and signed yaw offset in degrees (-45..45)."""
    a = az_deg % 360.0
    card = (('E', 0.0), ('N', 90.0), ('W', 180.0), ('S', 270.0))
    best_s, best_d = 'E', 999.0
    for s, c in card:
        d = ((a - c + 180.0) % 360.0) - 180.0
        if abs(d) < abs(best_d):
            best_s, best_d = s, d
    return best_s, best_d


def _ring_axes(az_deg):
    """(side, signed deviation) of a heading from the nearest axis: side 'E','N','W','S', deviation -45..45 degrees"""
    return _axis_for_az(az_deg)


def _rim_candidates(sh, min_head, step=0.35):
    """points on the cavity rim whose outward normal is well defined, with headroom: dict(xy, az, dz, head). Shared by both outlet rules."""
    lo, hi = sh.bounds()
    xs = np.arange(lo[0], hi[0], step, dtype=np.float32)
    ys = np.arange(lo[1], hi[1], step, dtype=np.float32)
    GX, GY = np.meshgrid(xs, ys, indexing='ij')
    W = sh.depth(GX, GY)
    gx, gy = np.gradient(W, step)
    gn = np.hypot(gx, gy)
    band = (W >= -0.35) & (W <= 0.45) & (gn > 0.25)
    air = W > 0.0
    ax = xs[air.any(axis=1)]
    ay = ys[air.any(axis=0)]
    out = []
    ii, jj = np.where(band)
    for i, j in zip(ii.tolist(), jj.tolist()):
        x, y = float(xs[i]), float(ys[j])
        ix, iy = float(gx[i, j] / gn[i, j]), float(gy[i, j] / gn[i, j])
        ox, oy = -ix, -iy
        px_in, py_in = x + ix * 1.8, y + iy * 1.8
        if float(sh.depth(np.array(px_in), np.array(py_in))) < 0.8:
            continue
        dz = float(sh.floor2d(np.array(px_in), np.array(py_in)))
        az = math.degrees(math.atan2(oy, ox)) % 360.0
        azr = math.radians(az)
        # Adaptive wall-probe depth (2026-12-20, after the Crack regen: back=3.8 m is deeper than narrow rooms are wide,
        # rx 2.4 -> probe start beyond the centreline, probes land in rock and the wall band inverts negative, wall -0.95..-0.41).
        # back_ mirrors the carve-time probes and is validated below before the candidate is accepted.
        mout = x * math.cos(azr) + y * math.sin(azr)
        back_ = min(3.8, max(1.1, 0.5 * abs(mout)))
        hd = float(sh.head2d(np.array(px_in), np.array(py_in)))
        if hd < min_head:
            continue
        # Corridor probe (2026-12-20, sharpened after the Travertine regen: the first version skipped points that were in rock, so outlet 4's
        # needle-slit rim point passed planning and only the carve-time HEADROOM_GUARD caught it). An outlet's throat must be WIDE, not just deep:
        # every point of the strip (centre and +-0.8 m across, at 0.15/0.9/1.8 m inside) must be air (depth > 0.35) AND keep min_head headroom.
        # A point in rock disqualifies the candidate - no skipping.
        # 3D extension (2026-12-20, after the Lake/Collapse/Switchback regens): head2d measures the ceiling above the FLAT reference
        # floor, so raised benches (dz) and 3D rock over the corridor are invisible to it (Lake idx 5: 6.3 m planned, 1.5 m real;
        # Collapse idx 3: 4.8 planned, 0.35 real; Switchback idx 1: 0.69 real). Every strip column must therefore also be AIR
        # vertically, SDF-sampled from the local floor up to min_head, and the wall-probe corridor behind the mouth (probe start
        # back_ m in, at dz+0.25/1.0/1.9 like probe_opening_w2) must be air too.
        corridor_ok = True
        hd_min = hd
        for t_ in (0.15, 0.9, 1.8):
            for u_ in (-0.8, 0.0, 0.8):
                qx = x + ix * t_ - iy * u_
                qy = y + iy * t_ + ix * u_
                hq = float(sh.head2d(np.array(qx), np.array(qy)))
                if float(sh.depth(np.array(qx), np.array(qy))) <= 0.35 or hq < min_head:
                    corridor_ok = False
                    break
                fq = float(sh.floor2d(np.array(qx), np.array(qy)))
                for zoff in (0.35, 1.1, 1.9, min_head + 0.05):
                    if float(sh.sdf(np.array([[qx]]), np.array([[qy]]), np.array([[fq + zoff]]))) > 0.05:
                        corridor_ok = False
                        break
                if not corridor_ok:
                    break
                hd_min = min(hd_min, hq)
            if not corridor_ok:
                break
        d_ = 2.4
        while corridor_ok and d_ <= back_ + 1e-9:
            ax_ = x - math.cos(azr) * d_
            ay_ = y - math.sin(azr) * d_
            for zoff in (0.25, 1.0, 1.9):
                if float(sh.sdf(np.array([[ax_]]), np.array([[ay_]]), np.array([[dz + zoff]]))) > 0.05:
                    corridor_ok = False
                    break
            d_ += 0.6
        if not corridor_ok:
            continue
        # Throat mirror (2026-12-20, after the Collapse gen3 diagnosis: outlet idx 3 passed every corridor probe, yet the
        # carve-time guard found ceiling 1.02 m at the socket column. Cause: the guard measures at `base`, where the
        # SOCKET-HEIGHT probe of the carver first meets wall - in a pinch zone the mouth is rock at socket height, so base
        # lands deep inside the ragged rim (Collapse: wall 8.66 m vs. a rim point the corridor probes never leave). Mirror
        # the carver: walk inward along the outlet axis at socket height (dz + 1.9) until the void opens there, then the
        # two guard columns (0.3 / 1.0 m further in) must be vertically air from the local floor to min_head, like the guard's
        # two up-rays. A pinch there is real: a crawl slit the outlet prism mouth would sit inside.
        if corridor_ok:
            tw_ = None
            tt_ = 0.0
            while tt_ <= 16.0:
                wx_ = x + ix * tt_
                wy_ = y + iy * tt_
                if float(sh.sdf(np.array([[wx_]]), np.array([[wy_]]), np.array([[dz + 1.9]]))) > 0.05:
                    tw_ = tt_
                    break
                tt_ += 0.2
            if tw_ is None:
                continue
            for tc_ in (tw_ + 0.3, tw_ + 1.0):
                cx_ = x + ix * tc_
                cy_ = y + iy * tc_
                fc_ = float(sh.floor2d(np.array(cx_), np.array(cy_)))
                for zoff in (0.35, 1.1, 1.9, min_head + 0.05):
                    if float(sh.sdf(np.array([[cx_]]), np.array([[cy_]]), np.array([[fc_ + zoff]]))) > 0.05:
                        corridor_ok = False
                        break
                if not corridor_ok:
                    break
        if not corridor_ok:
            continue
        out.append(dict(xy=(round(x, 3), round(y, 3)), az=az, dc=dist_from_cardinal_deg(az), dz=round(dz, 3), head=round(hd, 2),
                        head_min=round(hd_min, 2), in_xy=(px_in, py_in), back=round(back_, 2)))
    return out, (float(ax.min()), float(ax.max()), float(ay.min()), float(ay.max()))


def _edge_d(fp, side, xy):
    """distance from a rim point to the footprint edge of `side`"""
    x0, y0, x1, y1 = fp
    return {'E': x1 - xy[0], 'N': y1 - xy[1], 'W': xy[0] - x0, 'S': xy[1] - y0}[side]


def _lat_margin(fp, side, xy):
    """distance to the nearest of the two edges parallel to the outlet axis (the bay is 2 x BAY_R wide)"""
    x0, y0, x1, y1 = fp
    if side in ('E', 'W'):
        return min(xy[1] - y0, y1 - xy[1])
    return min(xy[0] - x0, x1 - xy[0])


def _ring_valid(c, fp):
    side, dev = _ring_axes(c['az'])
    d = _edge_d(fp, side, c['xy'])
    if not (abs(dev) <= RING_TOL and RING_DMIN - 0.2 <= d <= RING_TILE and _lat_margin(fp, side, c['xy']) >= BAY_R + 0.4):
        return False
    if RING_BAYM > 0.0 and BAY:
        # bay mouth corners: the carved funnel is up to BAY_R * 1.35 wide, out to t = -1.8 (measured, strict mode) and cuts into the walls beside the outlet (Bubble 2026-12-20: 0.7 m of rock left)
        az_ = math.radians(c['az'])
        ox_, oy_ = math.cos(az_), math.sin(az_)
        x0, y0, x1, y1 = fp
        uf_, tf_ = (1.35, 1.8) if RING_BAYSTRICT else (1.2, 1.0)
        for u_ in (-BAY_R * uf_, BAY_R * uf_):
            cx_ = c['xy'][0] - ox_ * tf_ - oy_ * u_
            cy_ = c['xy'][1] - oy_ * tf_ + ox_ * u_
            if cx_ < x0 + RING_BAYM or cx_ > x1 - RING_BAYM or cy_ < y0 + RING_BAYM or cy_ > y1 - RING_BAYM:
                return False
    return True


def ring_footprint(cands, air, tile=None, dmin=None):
    """footprint rectangle (x0, y0, x1, y1) on whole tiles round the cavity's plan bounds `air` = (xmin, xmax, ymin, ymax) that puts the most outlet sides
    into the ring: per axis the tile count is the least that leaves `dmin` rock on both sides; the left-over (0..tile) is shared between the two sides
    in 0.5 m steps (each side stays within the 4 m ring), and the shift that gives the most sides a valid candidate wins (ties: the most centred)."""
    tile = tile or RING_TILE
    dmin = RING_DMIN if dmin is None else dmin
    axmin, axmax, aymin, aymax = air

    def options(a0, a1):
        n = int(math.ceil((a1 - a0 + 2 * dmin) / tile - 1e-9))
        slack = n * tile - (a1 - a0) - 2 * dmin
        res = []
        k = 0
        while k * 0.5 <= slack + 1e-9:
            e = k * 0.5
            dl, dr = dmin + e, dmin + slack - e
            if dl <= tile + 1e-9 and dr <= tile + 1e-9:
                res.append((a0 - dl, a0 - dl + n * tile, abs(dl - dr)))
            k += 1
        return res or [(a0 - dmin, a0 - dmin + n * tile, 0.0)]
    best = None
    for (x0, x1, ex) in options(axmin, axmax):
        for (y0, y1, ey) in options(aymin, aymax):
            fp = (x0, y0, x1, y1)
            sides = {_ring_axes(c['az'])[0] for c in cands if _ring_valid(c, fp)}
            key = (len(sides), -(ex + ey))
            if best is None or key > best[0]:
                best = (key, fp)
    return best[1]


def _plan_outlets_ring(sh, target, min_count, min_spacing, min_head, _grown=False):
    cands, air = _rim_candidates(sh, min_head)
    if not cands:
        return []
    fp = ring_footprint(cands, air)
    sh.ring_footprint = dict(x0=round(fp[0], 3), y0=round(fp[1], 3), x1=round(fp[2], 3), y1=round(fp[3], 3), tile=RING_TILE,
                             nx=int(round((fp[2] - fp[0]) / RING_TILE)), ny=int(round((fp[3] - fp[1]) / RING_TILE)),
                             air=[round(v, 3) for v in air], dmin=RING_DMIN, tol_deg=RING_TOL)
    valid = [c for c in cands if _ring_valid(c, fp)]
    for c in valid:
        c['side'], c['dev'] = _ring_axes(c['az'])
        c['d_edge'] = _edge_d(fp, c['side'], c['xy'])
    sides_have = {c['side'] for c in valid}
    if len(valid) and len(sides_have) < 3 and not _grown:
        # a side of the cavity has no candidate inside the ring: grow a lobe out of the rim there (an ellipse that pushes the wall out to 3 m from the footprint edge),
        # then plan again once
        grew = False
        x0, y0, x1, y1 = fp
        ext = {'E': (air[1], None), 'W': (air[0], None), 'N': (None, air[3]), 'S': (None, air[2])}
        for side in ('E', 'N', 'W', 'S'):
            if side in sides_have:
                continue
            ex, ey = ext[side]
            ys_ = [c['xy'][1] for c in cands if _ring_axes(c['az'])[0] == side] or [(y0 + y1) / 2]
            xs_ = [c['xy'][0] for c in cands if _ring_axes(c['az'])[0] == side] or [(x0 + x1) / 2]
            if side in ('E', 'W'):
                cy_ = sum(ys_) / len(ys_)
                want = (x1 - 3.0) if side == 'E' else (x0 + 3.0)
                rx_, ry_ = 2.6, 3.2
                cx_ = want - rx_ if side == 'E' else want + rx_
                sh.add_ellipse(cx_, cy_, rx_, ry_, 0.0)
            else:
                cx_ = sum(xs_) / len(xs_)
                want = (y1 - 3.0) if side == 'N' else (y0 + 3.0)
                rx_, ry_ = 3.2, 2.6
                cy_ = want - ry_ if side == 'N' else want + ry_
                sh.add_ellipse(cx_, cy_, rx_, ry_, 0.0)
            grew = True
        if grew:
            return _plan_outlets_ring(sh, target, min_count, min_spacing, min_head, _grown=True)
    if not valid:
        return []

    def score(c):
        return -0.08 * abs(c['dev']) + (0.6 if c['head'] >= 3.6 else 0.0) - 0.4 * abs(c['d_edge'] - 3.0)
    # thin the candidates (at most 8 per side, 1.5 m apart, best first), then search the subset of up to `target` outlets that has the most outlets, then the most
    # sides, then the best total score; two outlets are compatible when their funnel bays (7.6 m wide rectangles) do not touch and, on the same side, they are
    # `min_spacing` apart
    pool = []
    for side in ('E', 'N', 'W', 'S'):
        taken = []
        for c in sorted([c for c in valid if c['side'] == side], key=score, reverse=True):
            if all(math.hypot(c['xy'][0] - t['xy'][0], c['xy'][1] - t['xy'][1]) >= 1.5 for t in taken):
                taken.append(c)
            if len(taken) >= 8:
                break
        pool += taken

    def bay_rect(c):
        az_ = math.radians(c['az'])
        ox_, oy_ = math.cos(az_), math.sin(az_)
        hw = BAY_R + 0.25
        x, y = c['xy']
        return [(x + ox_ * t - oy_ * u, y + oy_ * t + ox_ * u) for t in (-1.0, BAY_D + 0.6) for u in (-hw, hw)], (ox_, oy_)

    def rects_touch(c1, c2):
        r1, (a1x, a1y) = bay_rect(c1)
        r2, (a2x, a2y) = bay_rect(c2)
        for ax_, ay_ in ((a1x, a1y), (-a1y, a1x), (a2x, a2y), (-a2y, a2x)):
            p1 = [px * ax_ + py * ay_ for px, py in r1]
            p2 = [px * ax_ + py * ay_ for px, py in r2]
            if max(p1) < min(p2) or max(p2) < min(p1):
                return False
        return True
    n_ = len(pool)
    ok = [[True] * n_ for _ in range(n_)]
    for i in range(n_):
        for j in range(i + 1, n_):
            ci, cj = pool[i], pool[j]
            bad = rects_touch(ci, cj) or (ci['side'] == cj['side'] and math.hypot(ci['xy'][0] - cj['xy'][0], ci['xy'][1] - cj['xy'][1]) < min_spacing)
            ok[i][j] = ok[j][i] = not bad
    best = [None, ()]

    def dfs(start, cur):
        key = (len(cur), len({pool[k]['side'] for k in cur}), sum(score(pool[k]) for k in cur))
        if best[0] is None or key > best[0]:
            best[0], best[1] = key, tuple(cur)
        if len(cur) >= target:
            return
        for k in range(start, n_):
            if all(ok[k][m] for m in cur):
                cur.append(k)
                dfs(k + 1, cur)
                cur.pop()
    dfs(0, [])
    chosen = [pool[k] for k in best[1]]
    if not chosen:
        return []
    cx_m = sum(c['xy'][0] for c in chosen) / len(chosen)
    cy_m = sum(c['xy'][1] for c in chosen) / len(chosen)
    chosen.sort(key=lambda c: math.atan2(c['xy'][1] - cy_m, c['xy'][0] - cx_m))
    ops = []
    for idx, c in enumerate(chosen, 1):
        side, yaw = _axis_for_az(c['az'])
        ops.append(dict(side=side, along=0.0, dz=c['dz'], pf=4.0, xy=c['xy'], dug=False,
                        yaw=round(yaw, 2), back=c.get('back', 3.8), outlet=True, outlet_index=idx,
                        azimuth_deg=round(c['az'], 2), dist_from_cardinal_deg=round(c['dc'], 2),
                        local_head_m=c['head'], plugged_by_default=True,
                        ring_edge_dist_m=round(c['d_edge'], 2)))
    return ops


def plan_outlets(sh, target=5, min_count=3, min_spacing=5.5, min_cardinal_deg=15.0, min_head=2.4, ring=None):
    """Find up to `target` (target 5, fewer if cave is too small) oversized organic outlets around `sh`'s perimeter.

    ring=False (SHELL_RING=0, the rule up to 2026-12-19): every outlet heading is strictly >= `min_cardinal_deg` away from 0/90/180/270 deg.
    ring=True (SHELL_RING=1, default from 2026-12-20, grid rules in Docs/CaveModular_Plan.md): the OPPOSITE rule. The room is a rectangle of whole 4 m tiles
    round its cavity (sh.ring_footprint, written to the shell JSON as 'footprint'); an outlet must lie in the outermost tile row (rim point 2..4 m from the
    footprint edge), its heading within 25 degrees of that edge's normal, and keep one bay width (BAY_R) from the corners; one outlet per side first, then
    more up to `target`, never closer than `min_spacing` (use >= 8 m: the bays are 7.6 m wide). A side with no candidate gets a lobe grown out of the rim.
    `min_cardinal_deg` is ignored in ring mode."""
    if RING if ring is None else ring:
        return _plan_outlets_ring(sh, target, min_count, min_spacing, min_head)
    lo, hi = sh.bounds()
    step = 0.35
    xs = np.arange(lo[0], hi[0], step, dtype=np.float32)
    ys = np.arange(lo[1], hi[1], step, dtype=np.float32)
    GX, GY = np.meshgrid(xs, ys, indexing='ij')
    W = sh.depth(GX, GY)
    H = sh.head2d(GX, GY)
    F = sh.floor2d(GX, GY)
    # Gradients pointing inward (toward larger W), so outward normal is (-gx, -gy)
    gx, gy = np.gradient(W, step)
    gn = np.hypot(gx, gy)
    band = (W >= -0.35) & (W <= 0.45) & (gn > 0.25)
    cands = []
    ii, jj = np.where(band)
    for i, j in zip(ii.tolist(), jj.tolist()):
        x, y = float(xs[i]), float(ys[j])
        # Probe headroom 1.8 m inside along the inward normal
        ix, iy = float(gx[i, j] / gn[i, j]), float(gy[i, j] / gn[i, j])
        ox, oy = -ix, -iy
        # Skip if point isn't actually facing outward from solid air
        px_in, py_in = x + ix * 1.8, y + iy * 1.8
        if float(sh.depth(np.array(px_in), np.array(py_in))) < 0.8:
            continue
        hd = float(sh.head2d(np.array(px_in), np.array(py_in)))
        if hd < min_head:
            continue
        az = math.degrees(math.atan2(oy, ox)) % 360.0
        dc = dist_from_cardinal_deg(az)
        if dc < min_cardinal_deg:
            # Nudge heading up to +-12 deg off-normal to clear the forbidden cardinal band
            best_az = None
            best_dc = dc
            for off in (-12, 12, -8, 8, -15, 15):
                cand_az = (az + off) % 360.0
                cand_dc = dist_from_cardinal_deg(cand_az)
                if cand_dc >= min_cardinal_deg and (best_az is None or abs(off) < abs(((best_az - az + 180) % 360) - 180)):
                    best_az = cand_az
                    best_dc = cand_dc
            if best_az is None:
                continue
            az, dc = best_az, best_dc
        dz = float(sh.floor2d(np.array(px_in), np.array(py_in)))
        cands.append(dict(xy=(round(x, 3), round(y, 3)), az=az, dc=dc, dz=round(dz, 3), head=round(hd, 2), in_xy=(px_in, py_in)))
    if not cands:
        return []
    # Score candidates slightly by headroom and distance from cardinal axes, then greedily pick max-min spaced outlets
    cands.sort(key=lambda c: (-(c['head'] >= 3.6), -c['dc'], -c['head']))
    chosen = [cands[0]]
    while len(chosen) < target:
        best = None
        best_score = -1.0
        for c in cands:
            dmin = min(math.hypot(c['xy'][0] - p['xy'][0], c['xy'][1] - p['xy'][1]) for p in chosen)
            if dmin < min_spacing:
                continue
            # Also require some angular separation of headings if cave is compact
            score = dmin + 0.04 * c['dc'] + (1.0 if c['head'] >= 3.6 else 0.0)
            if score > best_score:
                best_score = score
                best = c
        if best is None:
            break
        chosen.append(best)
    # Sort chosen around the perimeter for clean indexing
    cx_m = sum(c['xy'][0] for c in chosen) / len(chosen)
    cy_m = sum(c['xy'][1] for c in chosen) / len(chosen)
    chosen.sort(key=lambda c: math.atan2(c['xy'][1] - cy_m, c['xy'][0] - cx_m))
    ops = []
    for idx, c in enumerate(chosen, 1):
        side, yaw = _axis_for_az(c['az'])
        ops.append(dict(side=side, along=0.0, dz=c['dz'], pf=4.0, xy=c['xy'], dug=False,
                        yaw=round(yaw, 2), back=c.get('back', 3.8), outlet=True, outlet_index=idx,
                        azimuth_deg=round(c['az'], 2), dist_from_cardinal_deg=round(c['dc'], 2),
                        local_head_m=c['head'], plugged_by_default=True))
    return ops


def sd_ellipse(x, y, cx, cy, rx, ry, rot=0.0):
    """approximate signed distance (negative inside) to a rotated ellipse"""
    c, s = math.cos(rot), math.sin(rot)
    u = (x - cx) * c + (y - cy) * s
    v = -(x - cx) * s + (y - cy) * c
    k0 = np.sqrt((u / rx) ** 2 + (v / ry) ** 2)
    k1 = np.sqrt((u / (rx * rx)) ** 2 + (v / (ry * ry)) ** 2)
    return np.where(k1 < 1e-6, -min(rx, ry), k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)).astype(np.float32)


def poly_sd(px, pz, poly):
    """signed distance (negative inside) from points (px, pz) to a closed polygon [(x, z), ...]"""
    shape = np.broadcast(px, pz).shape
    d2 = np.full(shape, 1e9, dtype=np.float32)
    inside = np.zeros(shape, dtype=bool)
    n = len(poly)
    for i in range(n):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % n]
        ex, ez = bx - ax, bz - az
        wx, wz = px - ax, pz - az
        t = np.clip((wx * ex + wz * ez) / (ex * ex + ez * ez), 0.0, 1.0)
        dx, dz = wx - ex * t, wz - ez * t
        d2 = np.minimum(d2, dx * dx + dz * dz)
        if abs(ez) > 1e-12:
            cond = (az <= pz) != (bz <= pz)
            xint = ax + (pz - az) * ex / ez
            inside = inside ^ (cond & (px < xint))
    d = np.sqrt(d2)
    return np.where(inside, -d, d)


def smooth_xy(pts, sigma=0.8, step=0.1):
    """a polyline through control points (x, y), resampled every `step` m and gaussian-smoothed with the ends pinned"""
    P = np.array(pts, dtype=np.float64)
    seg = np.hypot(*(P[1:] - P[:-1]).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    n = max(2, int(cum[-1] / step) + 1)
    ss = np.linspace(0.0, cum[-1], n)
    x = np.interp(ss, cum, P[:, 0])
    y = np.interp(ss, cum, P[:, 1])
    if sigma > 0:
        k = max(1, int(sigma / step))
        pad = 4 * k
        out = []
        for a in (x, y):
            lo = 2 * a[0] - a[1:pad + 1][::-1]          # odd reflection keeps the end points where they are
            hi = 2 * a[-1] - a[-pad - 1:-1][::-1]
            ap = np.concatenate([lo, a, hi])
            out.append(gauss_smooth(ap, k)[pad:-pad])
        x, y = out
    return np.stack([x, y], axis=1)


class PathObj:
    """a centre line with a half width that varies along it (control points (x, y, half width))"""

    def __init__(self, pts_xyh, smooth=0.8):
        P = np.array(pts_xyh, dtype=np.float64)
        ctrl_len = np.concatenate([[0.0], np.cumsum(np.hypot(*(P[1:, :2] - P[:-1, :2]).T))])
        xy = smooth_xy(P[:, :2], smooth)
        self.line = Polyline(xy)
        self.L = self.line.L
        u = self.line.cum / self.L
        self.hw_u = np.array(u)
        hw = np.interp(u, ctrl_len / ctrl_len[-1], P[:, 2])
        self.hw = gauss_smooth(np.concatenate([np.full(20, hw[0]), hw, np.full(20, hw[-1])]), 6)[20:-20]

    def query(self, x, y):
        return self.line.query(x, y)

    def hw_at(self, s):
        return np.interp(s / self.L, self.hw_u, self.hw)

    def xy_at(self, s):
        return self.line.at(s)


class Profile:
    """a smooth function of arc length from control points [(s, v), ...] (flat outside them), gaussian-smoothed by `smooth_m`"""

    def __init__(self, ctrl, L, smooth_m=0.8):
        ss = np.linspace(0.0, L, int(L / 0.05) + 1)
        v = np.interp(ss, [c[0] for c in ctrl], [c[1] for c in ctrl])
        pad = 80
        vp = np.concatenate([np.full(pad, v[0]), v, np.full(pad, v[-1])])
        self.ss = ss
        self.v = gauss_smooth(vp, max(smooth_m / 0.05 / 2.0, 0.5))[pad:-pad] if smooth_m > 0 else v

    def __call__(self, s):
        return np.interp(s, self.ss, self.v)


def bump(x, y, cx, cy, rx, ry, rot, blend):
    """1 inside an ellipse, falling to 0 over `blend` metres outside it (smoothstep)"""
    q = sd_ellipse(x, y, cx, cy, rx, ry, math.radians(rot))
    return 1.0 - sm01(q / max(blend, 1e-3))


def arch(s, pa=2.6):
    s = np.clip(s, 0.0, 1.0)
    return (1.0 - (1.0 - s) ** pa) ** (1.0 / pa)


class Cave2D:
    def __init__(self, name, seed, **kw):
        self.name = name
        self.seed = seed
        self.off = (seed * 13.7, seed * 7.3, seed * 3.9)
        self.p = dict(wall_t=0.9, floor_t=1.5, k_corner=0.9, k_floor=0.6, wa=0.9, pa=2.6, use_arch=True, H0=3.0,
                      wall_noise=(0.55, 0.20), wall_open_r=(1.5, 3.5), floor_noise=(0.04, 0.012), head_noise=(0.25, 0.10),
                      lean=(0.0, 0.0), lean_ref=0.0, k_foot=0.8, open_h=2.7,
                      roof_ridge=None, floor_tilt=None, funnel=None)
        self.p.update(kw)
        self.paths, self.ells, self.islands = [], [], []
        self.floor_terms = []            # callables (x, y, ctx) -> array, summed into the flat floor
        self.zones = []                  # headroom limits
        self.prof_head = None            # (Profile of headroom along the main path, reach in m)
        self.rocks, self.cols, self.dug, self.pockets, self.pockets_3d = [], [], [], [], []
        self.wedges = []
        self.openings = []
        self.routes = {}                 # name -> dict(pts=[(x, y), ...], mode='W'|'C'|'P', w=required width, a=(x, y), b=(x, y))
        self.route_hw = {}
        self.gours = []
        self.main = None
        self.dug_frames = []             # (x, y, z, out_dir) timber frames inside dug tubes (kit profile, drawn by the build script)

    # ---- building blocks -------------------------------------------------------------------------------------------
    def add_path(self, pts, smooth=0.8):
        p = PathObj(pts, smooth)
        self.paths.append(p)
        if self.main is None:
            self.main = p
        return p

    def add_ellipse(self, cx, cy, rx, ry, rot=0.0):
        self.ells.append((cx, cy, rx, ry, math.radians(rot)))

    def add_island(self, cx, cy, rx, ry, rot=0.0):
        self.islands.append((cx, cy, rx, ry, math.radians(rot)))

    def add_opening(self, side, along, dz, pf, xy, yaw=None, back=None):
        op = dict(side=side, along=along, dz=dz, pf=pf, xy=xy)
        if yaw is not None:                  # free socket (lake_odd): heading = the side's axis turned by yaw degrees, the axis line runs through xy
            op['yaw'] = float(yaw)
            op['back'] = 3.5 if back is None else float(back)
        self.openings.append(op)

    def add_zone(self, cx, cy, rx, ry, rot, hz, fall=1.5, grad=0.0):
        """headroom limit hz (+ grad per metre along the zone's long axis) inside the ellipse, easing back over `fall` m"""
        self.zones.append((cx, cy, rx, ry, math.radians(rot), hz, fall, grad))

    def add_wedge(self, points, seed=0):
        """an angular block of rock: the convex hull of `points`, so it has flat broken faces and sharp edges"""
        P = np.array(points, dtype=np.float64)
        mid = P.mean(axis=0)
        planes = []
        for i, j, k in itertools.combinations(range(len(P)), 3):
            n = np.cross(P[j] - P[i], P[k] - P[i])
            L = np.linalg.norm(n)
            if L < 1e-6:
                continue
            n = n / L
            if np.dot(n, mid - P[i]) > 0:
                n = -n
            d = float(np.dot(n, P[i]))
            if np.max(P @ n) <= d + 1e-6 and not any(np.dot(n, m) > 0.999 and abs(d - e) < 0.02 for m, e in planes):
                planes.append((n, d))
        self.wedges.append((planes, seed))

    def add_rock(self, cx, cy, cz, rx, ry, rz, seed=0):
        self.rocks.append((cx, cy, cz, rx, ry, rz, seed))

    def add_column(self, x, y, r, seed=0):
        self.cols.append((x, y, r, seed))

    def add_dug(self, x0, ya, yb, z0=0.0, slope=0.0):
        self.dug.append((x0, ya, yb, z0, slope))

    def add_floor(self, fn):
        self.floor_terms.append(fn)

    # ---- 2D fields -------------------------------------------------------------------------------------------------
    def depth(self, x, y):
        """metres to the nearest wall (positive inside the footprint)"""
        w = None
        for p in self.paths:
            d, s = p.query(x, y)
            dep = p.hw_at(s) - d
            w = dep if w is None else smax(w, dep, self.p['k_foot'])
        for (cx, cy, rx, ry, rot) in self.ells:
            dep = -sd_ellipse(x, y, cx, cy, rx, ry, rot)
            w = dep if w is None else smax(w, dep, self.p['k_foot'])
        for (cx, cy, rx, ry, rot) in self.islands:
            w = smin(w, sd_ellipse(x, y, cx, cy, rx, ry, rot), 0.7)
        return w

    def open_mask(self, x, y):
        m = 1.0
        r0, r1 = self.p['wall_open_r']
        for op in self.openings:
            d = np.hypot(x - op['xy'][0], y - op['xy'][1])
            m = m * sm01((d - r0) / (r1 - r0))
        return m

    def ctx(self, x, y):
        c = {'W2': self.depth(x, y)}
        if self.main is not None:
            c['d'], c['s'] = self.main.query(x, y)
        c['mk'] = self.open_mask(x, y)
        return c

    def floor_flat(self, x, y, c):
        f = 0.0
        for t in self.floor_terms:
            f = f + t(x, y, c)
        ft = self.p.get('floor_tilt')
        if ft is not None and self.main is not None:
            # Gentle walkable lateral tilt + macro undulation, fading to 0 at openings
            lat, und = ft
            o = self.off
            # Signed lateral offset via gradient of path query or simple perlin cross-slope
            lat_wave = perlin(x / 7.5 + o[0], y / 7.5 + o[1], 2.1)
            und_wave = perlin(x / 4.2 + o[2], y / 4.2 + o[0], 4.7)
            f = f + (lat * lat_wave + und * und_wave) * c['mk']
        if RELIEF:
            f = f + self.relief(x, y, c)
        for op in self.openings:                   # dead flat (= the socket's floor) where a piece joins on
            d = np.hypot(x - op['xy'][0], y - op['xy'][1])
            f = f + (op['dz'] - f) * (1.0 - sm01((d - 2.0) / 2.5))
        if APRON:
            for k_, op in enumerate(self.openings):
                f = self.apron(f, x, y, op, k_)
        return f

    def relief(self, x, y, c):
        """W2_RELIEF=1: no flat floor. Scree / rubble banks rise toward the walls (the floor is a bowl), broad swells roll across the middle, and a few low ledges
        step the floor; everything is faded out within about 4 m of the mouths where the apron takes over, and the scree is faded out in passages narrower than about 3 m
        so the walkable width is kept. Amplitudes: W2_RELIEF_SCREE 0.70 m, W2_RELIEF_MACRO 0.55 (x perlin, about +-0.3 m), W2_RELIEF_LEDGE 0.25 m."""
        o = self.off
        w = c['W2']
        wide = np.maximum.reduce([self.depth(x + dx, y + dy) for dx, dy in ((2.2, 0.0), (-2.2, 0.0), (0.0, 2.2), (0.0, -2.2))] + [w])
        wide = sm01((wide - 1.6) / 1.8)                                     # 0 in a narrow passage, 1 in a room
        n1 = 0.5 + 0.5 * perlin(x / 4.6 + o[0] + 3.3, y / 4.6 + o[1], 21.7)
        bank = RELIEF_SCREE * (0.45 + 0.55 * n1) * (1.0 - sm01(w / (2.6 + 2.0 * n1)))
        swell = RELIEF_MACRO * (perlin(x / 5.2 + o[2] + 5.1, y / 5.2 + o[0], 22.3) + 0.7 * perlin(x / 2.4 + o[1], y / 2.4 + o[2] + 2.2, 23.9) + 0.5 * perlin(x / 1.3 + o[0] + 7.7, y / 1.3 + o[1], 25.3))
        ledge = RELIEF_LEDGE * sm01((perlin(x / 9.0 + o[0] + 9.7, y / 9.0 + o[2], 24.5) - 0.10) / 0.10)
        mr = 1.0                                                            # fade out near the mouths only (c['mk'] reaches 3.6 m and would kill the relief of a small room)
        for op in self.openings:
            mr = mr * sm01((np.hypot(x - op['xy'][0], y - op['xy'][1]) - 1.2) / 2.6)
        return (bank * wide + swell * (0.35 + 0.65 * wide) + ledge * wide) * mr

    def apron(self, f, x, y, op, k):
        """W2_APRON=1: an irregular scree / rubble apron in front of every opening. The mouth cutter is a straight prism at the socket's floor height; wherever the
        room floor stands higher it cut a rectangular trench into the room (a mound where it stands lower). The apron is a large blob, long along the passage axis, with a
        warped outline and lumpy surface, in which the floor eases to the socket's floor, so the straight cut finds nothing to dig into and the rectangle never shows.
        Core (full socket height) about 2 x 5 m, easing out over 2-3 m; only where the floor differs from the socket height by more than a few cm."""
        o = self.off
        ox, oy = {'E': (1.0, 0.0), 'N': (0.0, 1.0), 'W': (-1.0, 0.0), 'S': (0.0, -1.0)}[op['side']]
        if op.get('yaw') is not None:
            a = math.radians(op['yaw'])
            ox, oy = ox * math.cos(a) - oy * math.sin(a), ox * math.sin(a) + oy * math.cos(a)
        dx, dy = x - op['xy'][0], y - op['xy'][1]
        t = -(dx * ox + dy * oy)                    # inward from the mouth point
        v = -dx * oy + dy * ox                      # across
        sd = 7.7 * (k + 1)
        t = t + 0.9 * perlin(x / 3.1 + o[0] + sd, y / 3.1 + o[1], 11.3)
        v = v + 0.9 * perlin(x / 3.1 + o[2], y / 3.1 + o[0] + sd, 12.1)
        scale = 1.0 + 0.22 * perlin(x / 4.0 + o[1] + sd, y / 4.0 + o[2], 13.7)
        rr_ = getattr(self, '_apron_r', None)
        if rr_ is None:
            rr_ = self._apron_r = {}
        if k not in rr_:                           # room size in front of this mouth: a big apron in a small room would flatten all of it
            rr_[k] = max(float(self.depth(np.array(op['xy'][0] - ox * t_), np.array(op['xy'][1] - oy * t_))) for t_ in (2.0, 3.5, 5.0))
        fit = min(1.0, max(0.6, rr_[k] / 4.5))
        lu, lv, cu = APRON_LU * scale * fit, APRON_LV * scale * fit, APRON_CU
        q = np.sqrt(((t - cu) / lu) ** 2 + (v / lv) ** 2)
        w = 1.0 - sm01((q - 0.42) / 0.58)
        lump = 0.10 * perlin(x / 1.3 + o[0], y / 1.3 + o[1] + sd, 14.9) * (4.0 * w * (1.0 - w))       # scree lumps on the slope, none on the flat core
        core = 0.05 * perlin(x / 0.9 + o[2], y / 0.9 + o[0] + sd, 15.7) * w            # the flat core carries a little rubble relief too (no flat plane)
        return f + (op['dz'] - f) * w + lump + core

    def floor(self, x, y, c=None, ff=None):
        c = c or self.ctx(x, y)
        ff = self.floor_flat(x, y, c) if ff is None else ff
        o = self.off
        a1, a2 = self.p['floor_noise']
        n = a1 * perlin(x / 2.6 + o[0], y / 2.6 + o[1], 8.5) + a2 * perlin(x / 0.9 + o[2], y / 0.9 + o[0], 3.3)
        return ff + n * c['mk']

    def headroom(self, x, y, c=None, ff=None):
        """ceiling height above the flat floor"""
        c = c or self.ctx(x, y)
        p = self.p
        o = self.off
        W2 = c['W2']
        H0 = p['H0']
        if callable(H0):
            H0 = H0(x, y, c)
        ar = arch(W2 / p['wa'], p['pa']) if p['use_arch'] else 1.0
        H = H0 * ar
        rr = p.get('roof_ridge')
        if rr is not None:
            # Pointed, asymmetric ceiling: tapers toward an off-center ridge instead of a flat ceiling
            ridge_amp, ridge_sharp, asym_shift = rr
            if self.main is not None:
                hw = np.maximum(self.main.hw_at(c['s']), 0.6)
                # Normalized lateral position with wavy off-center shift
                shift = asym_shift * (0.6 + 0.6 * perlin(x / 5.5 + o[1], y / 5.5 + o[0], 1.3))
                # Use signed side from path normal approximated by finite diff or perlin-modulated W2
                dx_n = self.main.query(x + 0.05, y)[0] - c['d']
                dy_n = self.main.query(x, y + 0.05)[0] - c['d']
                side_sign = np.where(np.abs(dx_n) >= np.abs(dy_n), np.sign(dx_n + 1e-6), np.sign(dy_n + 1e-6))
                # Actually c['d'] increases both sides; use x-offset relative to spine for N-S paths or general W2
                spine_xy = self.main.xy_at(c['s'])
                # Tangential cross-product gives exact signed side (-1 left, +1 right)
                p2 = self.main.xy_at(np.minimum(c['s'] + 0.1, self.main.L))
                tx, ty = p2[0] - spine_xy[0], p2[1] - spine_xy[1]
                tlen = np.hypot(tx, ty) + 1e-9
                signed_d = ((x - spine_xy[0]) * (-ty) + (y - spine_xy[1]) * tx) / tlen
                u = np.clip(np.abs(signed_d - shift * hw) / np.maximum(hw, 0.8), 0.0, 1.0)
                taper = np.power(1.0 - u, ridge_sharp)
                if not p['use_arch']:
                    # Replace flat ceiling with pointed asymmetric fissure ceiling (keeping min walkable height)
                    H = H0 * (0.48 + 0.52 * taper) + ridge_amp * taper
                else:
                    H = H + ridge_amp * taper * c['mk']
        a1, a2 = p['head_noise']
        H = H + (a1 * perlin(x / 4.5 + o[0], y / 4.5 + o[1], 5.5) + a2 * perlin(x / 1.8 + o[2], y / 1.8 + o[0], 6.5)) * c['mk'] * (ar if p['use_arch'] else 1.0)
        fn = p.get('funnel')
        if fn is not None:
            # Organic funnel flare at openings: asymmetric ceiling ramp from open_h up into the cave
            flare_len, flare_h = fn
            for op in self.openings:
                d = np.hypot(x - op['xy'][0], y - op['xy'][1])
                fw = sm01((d - 1.2) / max(flare_len, 1.0)) * (1.0 - sm01((d - 1.2 - flare_len) / 1.8))
                asym = 0.5 + 0.5 * perlin(x / 2.2 + o[0], y / 2.2 + o[1], 7.1)
                H = H + flare_h * fw * asym
        for (px, py, amp, r) in self.pockets:
            H = H + amp * np.exp(-((x - px) ** 2 + (y - py) ** 2) / (r * r))
        if self.prof_head is not None:
            prof, dmax = self.prof_head
            w = 1.0 - sm01((c['d'] - dmax) / 1.2)
            Hp = prof(c['s'])
            H = H + (np.minimum(H, Hp) - H) * w
        for (cx, cy, rx, ry, rot, hz, fall, grad) in self.zones:
            q = sd_ellipse(x, y, cx, cy, rx, ry, rot)
            m = 1.0 - sm01(q / max(fall, 1e-3))
            u = (x - cx) * math.cos(rot) + (y - cy) * math.sin(rot)
            H = H + (np.minimum(H, hz + grad * u) - H) * m
        for op in self.openings:                   # standing height at every mouth
            d = np.hypot(x - op['xy'][0], y - op['xy'][1])
            lift = p['open_h'] * (1.0 - sm01((d - 2.2) / 1.6))
            H = np.maximum(H, lift)
        return H

    def floor2d(self, x, y):
        return self.floor(x, y)

    def W2(self, x, y):
        return self.depth(x, y)

    def head2d(self, x, y):
        return self.headroom(x, y)

    # ---- the signed distance field ---------------------------------------------------------------------------------
    def sdf(self, X, Y, Z, with_dug=True):
        p = self.p
        o = self.off
        c = self.ctx(X, Y)
        ff = self.floor_flat(X, Y, c)
        F = self.floor(X, Y, c, ff)
        C = ff + self.headroom(X, Y, c, ff)
        W2 = c['W2']
        mk = c['mk']
        lx, ly = p['lean']
        if lx or ly:
            zc = (np.clip(Z - ff, 0.0, 12.0) - p['lean_ref']) * mk       # no lean at the mouths
            W2z = self.depth(X + lx * zc, Y + ly * zc)
        else:
            W2z = W2
        a1, a2 = p['wall_noise']
        Wz = W2z + (a1 * perlin(X / 6.5 + o[0], Y / 6.5 + o[1], Z / 4.8 + o[2]) + a2 * perlin(X / 2.4 + o[2], Y / 2.4 + o[0], Z / 2.0 + o[1])) * mk
        up = smax(Z - C, -Wz, p['k_corner'])
        s = smax(up, F - Z, p['k_floor'])
        for (cx, cy, cz, rx, ry, rz, sd) in self.rocks:           # solid blocks standing in the air
            q = np.sqrt(((X + 0.25 * perlin(X * 1.1 + sd, Y * 1.1, Z * 1.1 + 3.0) - cx) / rx) ** 2
                        + ((Y + 0.25 * perlin(X * 1.1, Y * 1.1 + sd, Z * 1.1) - cy) / ry) ** 2 + ((Z - cz) / rz) ** 2) - 1.0
            s = smax(s, -(q * min(rx, ry, rz) * 0.9), 0.22)
        for planes, sd in self.wedges:                             # angular blocks: little noise and a tight blend keep the edges
            xw = X + 0.07 * perlin(X * 1.6 + sd, Y * 1.6, Z * 1.6 + 3.0)
            yw = Y + 0.07 * perlin(X * 1.6, Y * 1.6 + sd, Z * 1.6)
            zw = Z + 0.07 * perlin(X * 1.6, Y * 1.6, Z * 1.6 + sd)
            q = None
            for n, d in planes:
                v = float(n[0]) * xw + float(n[1]) * yw + float(n[2]) * zw - d
                q = v if q is None else np.maximum(q, v)
            s = smax(s, -q, 0.06)
        for (cx, cy, r, sd) in self.cols:                          # columns floor to ceiling, flaring at both ends
            rr = r * (1.0 + 0.35 * np.exp(-np.maximum(C - Z, 0.0) / 0.55) + 0.30 * np.exp(-np.maximum(Z - F, 0.0) / 0.55)
                      + 0.10 * perlin(X * 1.7 + sd, Y * 1.7, Z * 0.9))
            s = smax(s, -(np.hypot(X - cx, Y - cy) - rr), 0.3)
        for (cx, cy, cz, rx, ry, rz) in self.pockets_3d:
            q = np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 + ((Z - cz) / rz) ** 2) - 1.0
            s = smin(s, q * min(rx, ry, rz), 0.9)
        if BAY:
            for op in self.openings:
                if op.get('outlet'):
                    s = smin(s, self.bay_sd(op, X, Y, Z, F), 0.55)
        if with_dug:
            dd = self.dug_sd(X, Y, Z)
            if dd is not None:
                s = np.minimum(s, dd)
        return s

    def bay_sd(self, op, X, Y, Z, F):
        """organic funnel bay in front of an outlet: a ragged lobed section that is BAY_R x BAY_RV wide at the room rim and narrows (bell shaped) to just over the outlet
        outline (about 2.1 x 1.95 m half axes) BAY_D metres behind the rim, closed by a rough cap. The straight prism hole then only has to pierce the thin skin behind the
        cap, so no flat-walled sleeve is left in the room; a plug or link piece with a lobed bulge fills the funnel. Air is negative."""
        az = math.radians(op['azimuth_deg'])
        ox, oy = math.cos(az), math.sin(az)
        x0, y0 = op['xy']
        dz = op['dz']
        o = self.off
        t = (X - x0) * ox + (Y - y0) * oy                 # along the outlet axis, 0 at the room rim, + outward (into the rock)
        u = -(X - x0) * oy + (Y - y0) * ox                # lateral
        hs = min(1.0, max(0.72, (op.get('local_head_m', 3.6) - 0.15) / 3.60))
        a0, b0 = 2.10, 1.95 * hs + 0.05                    # outline half axes (outlet 3.9 x 3.6 m) plus a small margin
        t_mouth, t_back = -1.0, BAY_D
        q = np.clip((t_back - t) / (t_back - t_mouth), 0.0, 1.0)
        s_ = q * q * (3.0 - 2.0 * q)                       # 0 at the back, 1 at the mouth
        s_ = np.power(s_, 1.35)
        a = a0 + (BAY_R - a0) * s_
        b = b0 + (BAY_RV - b0) * s_
        zc = dz + b0 - 0.1 + 0.55 * s_                     # axis height rises a little toward the mouth; the floor cut below keeps the bay floor on the room floor
        v = Z - zc
        th = np.arctan2(v / b, u / a)
        ph = (op['xy'][0] * 1.37 + op['xy'][1] * 0.71 + o[0] * 3.1)
        rag = 1.0 + BAY_RAG * s_ * (0.9 * np.sin(3.0 * th + ph) + 0.55 * np.sin(5.0 * th - 1.3 * ph + 0.8) + 0.35 * np.sin(2.0 * th + 2.0 * ph)) \
            + 0.5 * BAY_RAG * perlin(X * 0.9 + o[1], Y * 0.9 + o[2], Z * 0.9 + o[0]) * (0.4 + 0.6 * s_)
        r = np.sqrt((u / a) ** 2 + (v / b) ** 2)
        d = (r - rag) * np.minimum(a, b) * 0.85
        cap = t - (t_back + 0.3 * perlin(u * 0.7 + o[0], Z * 0.7 + o[1], 3.3))
        back = (t_mouth - 0.8) - t
        d = smax(d, cap, 0.6)
        d = smax(d, back, 0.6)
        return smax(d, F - Z, 0.35)

    def dug_sd(self, X, Y, Z):
        out = None
        for (x0, ya, yb, z0, sl) in self.dug:
            sp = poly_sd(X - x0, Z - (z0 + sl * Y), KIT_INNER)
            v = np.maximum(sp, np.maximum(ya - Y, Y - yb))
            out = v if out is None else np.minimum(out, v)
        return out

    def bounds(self):
        xs, ys = [], []
        for p in self.paths:
            m = p.hw.max() + 0.5
            xs += [p.line.p[:, 0].min() - m, p.line.p[:, 0].max() + m]
            ys += [p.line.p[:, 1].min() - m, p.line.p[:, 1].max() + m]
        for (cx, cy, rx, ry, rot) in self.ells:
            r = max(rx, ry)
            xs += [cx - r, cx + r]
            ys += [cy - r, cy + r]
        for (x0, ya, yb, z0, sl) in self.dug:
            xs += [x0 - 1.5, x0 + 1.5]
            ys += [ya, yb]
        for op in self.openings:
            xs.append(op['xy'][0])
            ys.append(op['xy'][1])
            if BAY and op.get('outlet') and 'azimuth_deg' in op:      # corners of the funnel (7.6 m wide, BAY_D deep, 1 m in front of the rim), so the grid holds the rock round it
                az_ = math.radians(op['azimuth_deg'])
                ox_, oy_ = math.cos(az_), math.sin(az_)
                for t_ in (-1.0, BAY_D + 0.6):
                    for u_ in (-BAY_R * 1.2, BAY_R * 1.2):
                        xs.append(op['xy'][0] + ox_ * t_ - oy_ * u_)
                        ys.append(op['xy'][1] + oy_ * t_ + ox_ * u_)
        m = 3.4
        x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
        gx = np.arange(x0, x1, 0.4)
        gy = np.arange(y0, y1, 0.4)
        GX, GY = np.meshgrid(gx, gy, indexing='ij')
        c = self.ctx(GX, GY)
        ff = self.floor_flat(GX, GY, c)
        F = self.floor(GX, GY, c, ff)
        C = ff + self.headroom(GX, GY, c, ff)
        ok = c['W2'] > 0.0
        zmin = float(F[ok].min()) if ok.any() else -1.0
        zmax = float(C[ok].max()) if ok.any() else 3.0
        for (x0_, ya, yb, z0, sl) in self.dug:
            zmin = min(zmin, z0 + min(sl * ya, sl * yb))
            zmax = max(zmax, z0 + 2.2 + max(sl * ya, sl * yb))
        return (x0, y0, zmin - 2.8), (x1, y1, zmax + 2.8)

    def shell_sdf(self, S, h):
        """outer surface: the air sdf pushed out by the rind (walls thinner than the floor)"""
        gx, gy, gz = np.gradient(S, h)
        n = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-9
        down = np.clip(-gz / n, 0.0, 1.0)
        t = self.p['wall_t'] + (self.p['floor_t'] - self.p['wall_t']) * down
        return S - t * np.clip(n, 0.7, 2.0)


# ---------------------------------------------------------------------------------------------------------------------
# summary / plan view (plain Python, for quick looks without Blender)

def plan_summary(cv, step=0.25):
    lo, hi = cv.bounds()
    xs = np.arange(lo[0], hi[0], step)
    ys = np.arange(lo[1], hi[1], step)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    c = cv.ctx(X, Y)
    ff = cv.floor_flat(X, Y, c)
    F = cv.floor(X, Y, c, ff)
    H = cv.headroom(X, Y, c, ff)
    return dict(xs=xs, ys=ys, W2=c['W2'], F=F, H=H, C=ff + H, lo=lo, hi=hi)
