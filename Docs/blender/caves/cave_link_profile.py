"""cave_link_profile.py - floor and ceiling height profile along a link piece, and a band / groove / ridge detector.

Why: the link builds are two halves (A and B) joined at the middle plus a clamp to the room's outlet profile at each socket plane. Any jump there shows as a band across the floor
or ceiling. A render cannot prove there is none; ray casts can.

usage (headless):
  blender --factory-startup -b --python-exit-code 1 --python Docs/blender/caves/cave_link_profile.py -- <piece.fbx> <piece.json> <out_prefix> [--u -1,-0.6,0,0.6,1] [--png]
output: <out_prefix>_profile.json  (+ <out_prefix>_profile.png with --png)

Method: the centre line is socket A -> joint (0, half) -> socket B (and 3 m past both ends). At lateral offsets u (across the passage, in m) a ray is cast down from z = 9 m
through the LOD0 mesh; all hits are collected, a gap = back face (ceiling, seen from the rock) followed by a front face (floor); the gap with the biggest height whose floor is
between -1 and +1.5 m is the passage. Floor f(s) and ceiling c(s) are sampled every 0.1 m.
Band measure d2_lag(s) = f(s) - 0.5 (f(s-lag) + f(s+lag)) (bump / groove depth, a constant slope gives 0). Reported for lags 0.3 and 0.5 m.
Acceptance (user rule 2026-12-20: nothing may be imprinted in floor or ceiling): floor |d2| <= FLOOR_TOL (0.04 m) and ceiling |d2| <= CEIL_TOL (0.06 m) for s in
[-0.8, 2 half + 0.8], at the three seam locations s = 0, half, 2 half in particular ('pass_strict'). The rock noise itself reaches 0.04..0.08 at the passage sides, so the
verdict 'pass' is: no d2 above max(tolerance, 1.25 x the largest d2 of the same line away from the seams). Natural noise is also reported as the p50 / p95 of |d2|.
Floor flatness (measurement only): longest stretch of s where the floor stays within 1 cm, per u.
"""
import bpy, sys, json, math, zlib, struct
import numpy as np
import mathutils
from mathutils.bvhtree import BVHTree

FLOOR_TOL = 0.04
CEIL_TOL = 0.06
LAGS = (0.3, 0.5)
DS = 0.1
NOISE_FACTOR = 1.25      # a band must exceed 1.25 x the largest d2 found on the same line away from the seams (natural rock noise)


def args():
    a = sys.argv[sys.argv.index('--') + 1:]
    pos = [x for x in a if not x.startswith('--')]
    u = [-1.0, -0.6, 0.0, 0.6, 1.0]
    png = '--png' in a
    if '--u' in a:
        u = [float(x) for x in a[a.index('--u') + 1].split(',')]
        pos = [x for x in pos if x != a[a.index('--u') + 1]]
    return pos, u, png


def centre_line(half, bend_deg):
    b = math.radians(bend_deg)
    dB = (math.sin(b), math.cos(b))
    nB = (math.cos(b), -math.sin(b))
    ss = np.arange(-3.0, 2 * half + 3.0 + 1e-6, DS)
    P = np.zeros((len(ss), 2))
    N = np.zeros((len(ss), 2))
    for i, s in enumerate(ss):
        if s <= half:
            P[i] = (0.0, s)
            N[i] = (1.0, 0.0)
        else:
            t = s - half
            P[i] = (dB[0] * t, half + dB[1] * t)
            N[i] = nB
    return ss, P, N


def pick_gap(hits):
    """hits: list of (z, back_face). descending z. -> (ceiling z, floor z) or None"""
    best = None
    for i in range(len(hits) - 1):
        z0, back0 = hits[i]
        z1, back1 = hits[i + 1]
        if back0 and not back1:
            h = z0 - z1
            if -1.0 <= z1 <= 1.5 and h >= 0.5 and (best is None or h > best[0] - best[1]):
                best = (z0, z1)
    return best


def sample(bvh, x, y, ztop=9.0):
    hits = []
    z = ztop
    o = mathutils.Vector((x, y, z))
    d = mathutils.Vector((0, 0, -1))
    for _ in range(12):
        loc, nrm, idx, dist = bvh.ray_cast(o, d)
        if loc is None:
            break
        hits.append((loc.z, nrm.dot(d) > 0))       # normal . direction > 0: the ray hits the back of the face
        o = mathutils.Vector((x, y, loc.z - 1e-4))
    return pick_gap(hits)


def dd(f, lag_n):
    out = np.full(len(f), np.nan)
    for i in range(lag_n, len(f) - lag_n):
        a, b, c = f[i - lag_n], f[i], f[i + lag_n]
        if np.isnan(a) or np.isnan(b) or np.isnan(c):
            continue
        out[i] = b - 0.5 * (a + c)
    return out


def longest_flat(s, f, tol=0.01):
    best, best_rng = 0.0, None
    n = len(f)
    i = 0
    while i < n:
        if np.isnan(f[i]):
            i += 1
            continue
        lo = hi = f[i]
        j = i
        while j + 1 < n and not np.isnan(f[j + 1]) and max(hi, f[j + 1]) - min(lo, f[j + 1]) <= tol:
            hi = max(hi, f[j + 1])
            lo = min(lo, f[j + 1])
            j += 1
        if s[j] - s[i] > best:
            best, best_rng = s[j] - s[i], (round(float(s[i]), 1), round(float(s[j]), 1))
        i += 1
    return best, best_rng


def write_png(path, img):
    h, w, _ = img.shape
    raw = b''.join(b'\x00' + img[y].astype(np.uint8).tobytes() for y in range(h))

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as fh:
        fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def plot(path, s, series, half, title_rows):
    """series: list of (label rows) -> three stacked panels: floor z, ceiling z, d2 floor (lag 0.5)"""
    W, Hp = 1500, 330
    img = np.full((Hp * 3 + 20, W, 3), 255, np.uint8)
    cols = [(200, 30, 30), (230, 130, 20), (30, 140, 40), (30, 90, 200), (140, 40, 180), (0, 0, 0)]
    s0, s1 = float(s[0]), float(s[-1])

    def X(v):
        return int(20 + (v - s0) / (s1 - s0) * (W - 40))

    for k, (vals_list, lo, hi) in enumerate(title_rows):
        y0 = 10 + k * Hp

        def Y(v):
            return int(y0 + Hp - 20 - (np.clip(v, lo, hi) - lo) / (hi - lo) * (Hp - 40))
        img[y0:y0 + Hp, 0:3] = 120
        img[y0 + Hp - 20, 20:W - 20] = 190
        for loc in (0.0, half, 2 * half):
            x = X(loc)
            img[y0:y0 + Hp - 10, x:x + 2] = (255, 160, 160)
        if lo < 0 < hi:
            img[Y(0.0), 20:W - 20] = 220
        for ui, vals in enumerate(vals_list):
            c = cols[ui % len(cols)]
            for i in range(len(s) - 1):
                if np.isnan(vals[i]) or np.isnan(vals[i + 1]):
                    continue
                xa, xb = X(s[i]), X(s[i + 1])
                ya, yb = Y(vals[i]), Y(vals[i + 1])
                n = max(abs(ya - yb), 1)
                for t in range(n + 1):
                    yy = ya + (yb - ya) * t // n
                    img[yy:yy + 2, xa:xa + 2] = c
    write_png(path, img)


def main():
    pos, us, want_png = args()
    fbx, js, prefix = pos[0], pos[1], pos[2]
    J = json.load(open(js))
    half = float(J.get('half_m', 4.4))
    bend = float(J.get('bend_deg', 0.0))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx)
    ob = next(o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.endswith('_LOD0'))
    bpy.context.view_layer.update()
    me = ob.data
    V = [ob.matrix_world @ v.co for v in me.vertices]
    tris = [tuple(p.vertices) for p in me.polygons]
    bvh = BVHTree.FromPolygons(V, tris, epsilon=1e-6)
    ss, P, N = centre_line(half, bend)
    F = np.full((len(us), len(ss)), np.nan)
    C = np.full((len(us), len(ss)), np.nan)
    for ui, u in enumerate(us):
        for i in range(len(ss)):
            x, y = P[i][0] + u * N[i][0], P[i][1] + u * N[i][1]
            g = sample(bvh, x, y)
            if g:
                C[ui, i], F[ui, i] = g
    res = {'piece': J.get('name'), 'half': half, 'bend_deg': bend, 'u': us, 's_step': DS, 'floor_tol': FLOOR_TOL, 'ceil_tol': CEIL_TOL, 'seams': [0.0, half, 2 * half], 'rows': []}
    lo_acc, hi_acc = -0.8, 2 * half + 0.8
    acc = (ss >= lo_acc) & (ss <= hi_acc)
    seam_mask = np.zeros(len(ss), bool)
    for loc in res['seams']:
        seam_mask |= np.abs(ss - loc) <= 0.8
    base = acc & ~seam_mask & (ss >= 1.2) & (ss <= 2 * half - 1.2)
    worst = {'floor': 0.0, 'ceil': 0.0}
    worst_rel = {'floor': 0.0, 'ceil': 0.0}      # worst d2 / threshold: <= 1 passes
    flags = []
    d2f_all, d2c_all = [], []
    for ui, u in enumerate(us):
        row = {'u': u, 'coverage': float(np.mean(~np.isnan(F[ui][acc])))}
        for kind, A, tol in (('floor', F[ui], FLOOR_TOL), ('ceil', C[ui], CEIL_TOL)):
            d2 = np.nanmax(np.stack([np.abs(dd(A, int(round(l / DS)))) for l in LAGS]), axis=0) if np.any(~np.isnan(A)) else np.full(len(A), np.nan)
            row[kind + '_d2_max'] = float(np.nanmax(np.where(acc, d2, np.nan))) if np.any(acc & ~np.isnan(d2)) else None
            row[kind + '_d2_base_p50'] = float(np.nanpercentile(d2[base], 50)) if np.any(base & ~np.isnan(d2)) else None
            row[kind + '_d2_base_p95'] = float(np.nanpercentile(d2[base], 95)) if np.any(base & ~np.isnan(d2)) else None
            row[kind + '_d2_at_seams'] = [float(np.nanmax(np.where(np.abs(ss - loc) <= 0.8, d2, np.nan))) if np.any(~np.isnan(d2[np.abs(ss - loc) <= 0.8])) else None for loc in res['seams']]
            if row[kind + '_d2_max'] is not None:
                worst[kind] = max(worst[kind], row[kind + '_d2_max'])
            base_max = float(np.nanmax(d2[base])) if np.any(base & ~np.isnan(d2)) else 0.0
            row[kind + '_d2_base_max'] = base_max
            thr = max(tol, NOISE_FACTOR * base_max)           # a band must stand out of the natural noise measured away from the seams on the same line
            row[kind + '_threshold'] = thr
            if row[kind + '_d2_max'] is not None:
                worst_rel[kind] = max(worst_rel[kind], row[kind + '_d2_max'] / thr)
            bad = np.where(acc & (d2 > thr))[0]
            if len(bad):
                # merge into runs
                runs, st, pv = [], bad[0], bad[0]
                for b in bad[1:]:
                    if b - pv > 5:
                        runs.append((st, pv))
                        st = b
                    pv = b
                runs.append((st, pv))
                for a, b in runs:
                    flags.append({'u': u, 'kind': kind, 's0': round(float(ss[a]), 1), 's1': round(float(ss[b]), 1), 'd2_max': round(float(np.nanmax(d2[a:b + 1])), 3)})
            if kind == 'floor':
                d2f_all.append(d2)
        fl, rng = longest_flat(ss[acc], F[ui][acc], 0.01)
        row['floor_flat_1cm_longest_m'] = round(float(fl), 2)
        row['floor_flat_1cm_range_s'] = rng
        fz = F[ui][(ss >= 0) & (ss <= 2 * half)]
        row['floor_range_z'] = [round(float(np.nanmin(fz)), 3), round(float(np.nanmax(fz)), 3)] if np.any(~np.isnan(fz)) else None
        cz = C[ui][(ss >= 0) & (ss <= 2 * half)]
        row['ceil_range_z'] = [round(float(np.nanmin(cz)), 3), round(float(np.nanmax(cz)), 3)] if np.any(~np.isnan(cz)) else None
        res['rows'].append(row)
    # cross-passage coherence: a BAND is a bump / groove / step that sits at the same s on >= 3 of the sampled lines with the same sign (rock noise does not do that)
    coh = {}
    for kind, A, tol in (('floor', F, FLOOR_TOL), ('ceil', C, CEIL_TOL)):
        sg = np.stack([dd(A[ui], int(round(0.5 / DS))) for ui in range(len(us))])
        hit_pos = np.sum(sg > 0.6 * tol, axis=0)
        hit_neg = np.sum(sg < -0.6 * tol, axis=0)
        n_ = np.maximum(hit_pos, hit_neg)
        idx = np.where(acc & (n_ >= 3))[0]
        runs = []
        if len(idx):
            st = pv = idx[0]
            for b_ in idx[1:]:
                if b_ - pv > 3:
                    runs.append((st, pv))
                    st = b_
                pv = b_
            runs.append((st, pv))
        coh[kind] = [{'s0': round(float(ss[a_]), 1), 's1': round(float(ss[b_]), 1), 'median_d2': round(float(np.nanmedian(np.where(np.abs(sg[:, a_:b_ + 1]) > 0.6 * tol, sg[:, a_:b_ + 1], np.nan))), 3)} for a_, b_ in runs]
    res['coherent_bands'] = coh
    res['pass_coherent'] = bool(all(abs(r['median_d2']) < (FLOOR_TOL if k == 'floor' else CEIL_TOL) for k in ('floor', 'ceil') for r in coh[k]))      # coherent runs are listed from 0.6 x tol; a pass needs every run below the tolerance itself
    res['worst_d2'] = worst
    res['worst_d2_over_threshold'] = worst_rel
    res['flags'] = flags
    res['pass_strict'] = bool(worst['floor'] <= FLOOR_TOL and worst['ceil'] <= CEIL_TOL)       # absolute tolerances only (can fail on natural noise at the passage sides)
    res['pass'] = bool(worst_rel['floor'] <= 1.0 and worst_rel['ceil'] <= 1.0)                  # no d2 above max(tolerance, NOISE_FACTOR x the natural noise of that line)
    res['profile'] = {'s': [round(float(x), 2) for x in ss], 'floor': [[None if np.isnan(v) else round(float(v), 3) for v in r] for r in F], 'ceil': [[None if np.isnan(v) else round(float(v), 3) for v in r] for r in C]}
    json.dump(res, open(prefix + '_profile.json', 'w'))
    print('PROFILE %s bend %.0f worst floor d2 %.3f (tol %.2f) ceil d2 %.3f (tol %.2f) strict:%s | vs own noise floor x%.2f ceil x%.2f -> %s, %d flags' % (res['piece'], bend, worst['floor'], FLOOR_TOL, worst['ceil'], CEIL_TOL, 'pass' if res['pass_strict'] else 'fail', worst_rel['floor'], worst_rel['ceil'], 'PASS' if res['pass'] else 'FAIL', len(flags)))
    for r in res['rows']:
        print('  u=%+.1f cov %.2f floor d2max %s seams %s | ceil d2max %s seams %s | base p95 f %s c %s | flat1cm %.2f m %s | floor z %s ceil z %s' % (
            r['u'], r['coverage'], None if r['floor_d2_max'] is None else round(r['floor_d2_max'], 3), [None if v is None else round(v, 3) for v in r['floor_d2_at_seams']],
            None if r['ceil_d2_max'] is None else round(r['ceil_d2_max'], 3), [None if v is None else round(v, 3) for v in r['ceil_d2_at_seams']],
            None if r['floor_d2_base_p95'] is None else round(r['floor_d2_base_p95'], 3), None if r['ceil_d2_base_p95'] is None else round(r['ceil_d2_base_p95'], 3),
            r['floor_flat_1cm_longest_m'], r['floor_flat_1cm_range_s'], r['floor_range_z'], r['ceil_range_z']))
    for f in flags[:20]:
        print('  FLAG', f)
    print('  COHERENT BANDS (>= 3 of %d lines, same sign, > 0.6 x tol): floor %s | ceil %s -> %s' % (len(us), coh['floor'], coh['ceil'], 'none above tolerance' if res['pass_coherent'] else 'PRESENT'))
    if want_png:
        d2s = [np.abs(dd(F[i], 5)) for i in range(len(us))]
        plot(prefix + '_profile.png', ss, None, half, [(F, -0.4, 0.5), (C, 0.5, 5.0), (d2s, 0.0, 0.2)])
        print('png', prefix + '_profile.png', '(panels: floor z -0.4..0.5 | ceiling z 0.5..5 | floor |d2 lag 0.5| 0..0.2; pink verticals = seams)')


main()
