"""Exports the ceiling islands of cave_island_proto.py as game models: LOD0/1/2 with UV1 (tiling) and UV2 (mask coordinate), a UTM_ collider,
and a bare test ceiling slab. Geometry is the accepted island shape; this adds the texture side.

  blender --factory-startup -b --python-exit-code 1 --python cave_island_export.py -- <out folder>
  python -I mask_tif.py <out folder>/TT_Island_MASK.tif        (needs PIL, so system python; writes the TIFF from the .json)

UV1 per triangle: steep triangles (|normal.z| < 0.55) belong to the nearest pendant and are mapped around its axis, folded at the
back and at the front (u = |angle| * radius), so there is no slit; flatter triangles (the pad) are planar in the island's xy.
Corners of a triangle are unwrapped relative to its own centroid angle, so a triangle that crosses a fold line is not squashed.
UV2 is a single smooth scalar (the mask coordinate) from the depth below the ceiling and the position along the nearest pendant:
the mask never depends on an angle, so layer mixing has no seam. No baked normal map: relief is geometry.
Island frame: origin on the ceiling at the island centre, +z up; the ceiling is the plane z = gx*x + gy*y (tilt per island).
"""
import json, math, os, sys
os.environ['ISL_MODE'] = 'export'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy, bmesh
import cave_island_proto as P

out = sys.argv[sys.argv.index('--') + 1]
os.makedirs(out, exist_ok=True)
UV_F = 0.0205                       # tiling UV per metre on formations (as cave_reduce.py)
UV_E = 1 / 2.2 / 16                 # tiling UV per metre on the cave earth
MAT = 'TT_Island'
STAIN_RIM_ZONE = 0.895           # mask coordinate of the pad rim: about 40 percent flowstone
STAIN_FADE = 0.9                # metres over which the stain fades out on the ceiling around an island
ZONE_ROCK = 0.99                # mask coordinate that is plain rock
RATIOS = (0.55, 0.20, 0.06)
COLLIDER_TRIS = 700
UVMODE = os.environ.get('ISL_UV', 'multi')   # 'multi': MatPBRMulti layers + mask on UV2 (pad planar, pendants cylindrical, per-chart scale)
#                                              'alpha': one MatPBRBasic (BCR + NMO + OpacityMap), every chart inside ONE tile of the tiling texture:
#                                              pad chart left, pendant charts right; the opacity map is 1 in the pendant area and fades on the pad rim
A_RES = 512                                 # opacity map resolution (one tile)
A_FADE = (-0.002, 0.004)                      # depth below the real ceiling (m): opacity 0 at the first value, 1 at the second
PAD_U0, PAD_HALF = 0.33, 0.30               # pad chart centre u and half width in the tile
PEND_U0, PEND_SCALE = 0.69, 1 / 5.0         # pendant chart origin u and UV per metre (5 m texture period)
PEND_V0, PEND_DV = 0.02, 0.2                # pendant chart origin v and the v step between pendants (overlap is fine, patches differ)
RIM_DD = 0.006                              # triangles with a vertex shallower than this (depth below the ceiling, m) form the alpha-blended rim slot
MAT_RIM = 'TT_IslandRim'
RATIO_PEND = 1.5                            # chart choice (alpha mode): pendant chart where the xy distance to the axis is below this times the nominal radius
PENDMODE = os.environ.get('ISL_PEND', 'polar')   # alpha mode, pendant mapping: 'mirror' (the old one: two mirror folds, a symmetric face-like pattern in the texture), 'polar' (default) (developed cone, ONE hidden back seam, blended into the pad chart at the root),
#                                                  'cyl' (same with u = theta * radius instead of the polar development)
BLEND_DD = tuple(float(x) for x in os.environ.get('ISL_BLEND', '0.03,0.60').split(','))   # was fixed (0.03, 0.20)                      # polar/cyl: depth below the real ceiling over which the pendant chart takes over from the pad chart (m)
BLEND_BACK = float(os.environ.get('ISL_BLEND_BACK', '0.03'))   # polar/cyl: blend length at the back (the cut) as a fraction of the front's
BLEND_RATIO = tuple(float(x) for x in os.environ.get('ISL_BLEND_RATIO', '1.3,2.0').split(','))   #                     # ... and the xy distance to the axis over the nominal radius over which it fades out sideways
PAD_SCALE_MAX = 1 / 5.9                     # pad UV per metre at most (the ceiling's chalk period)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def rho_nom(p, d):
    t = np.clip(d / p['L'], 0.0, 1.5)
    u = np.maximum(1.0 - t, 0.0)
    rho = p['r0'] * u ** p['taper'] + p['r_tip'] * u + p['flare'] * np.exp(-np.maximum(d, 0.0) / p['fh'])
    return np.maximum(rho * np.sqrt(np.clip((1.0 - t) / 0.04, 0.0, 1.0)), 0.02)


def axis_xy(p, d):
    lx, ly = p.get('lean', (0.0, 0.0))
    tt = np.clip(d / p['L'], 0.0, 1.0) ** 1.5
    return p['x'] + lx * tt, p['y'] + ly * tt


def nearest(pend, x, y, d):
    """index of the pendant whose nominal surface is closest to the points"""
    dist = []
    for p in pend:
        ax, ay = axis_xy(p, d)
        dist.append(np.hypot(x - ax, y - ay) - rho_nom(p, d))
    return np.argmin(np.stack(dist, 0), 0)


def zone_of(pend, gx, gy, V):
    """mask coordinate per vertex: 0.97 rock at the rim, 0.80 root, 0.70 .. 0.38 body, 0.04 tip"""
    d = gx * V[:, 0] + gy * V[:, 1] - V[:, 2]
    i = nearest(pend, V[:, 0], V[:, 1], d)
    L = np.array([p['L'] for p in pend])
    s = np.clip(d / L[i], 0.0, 1.0)
    z_pad = STAIN_RIM_ZONE - (STAIN_RIM_ZONE - 0.80) * sstep(0.0, 0.12, d)    # the rim carries a half-strength calcite stain that the ceiling continues
    z_pend = np.interp(s, [0.0, 0.15, 0.8, 1.0], [0.80, 0.70, 0.38, 0.04])
    w = sstep(0.08, 0.25, d)
    return (1 - w) * z_pad + w * z_pend


def uvs_pendants(V, T, spec, ddv, rim, dc):
    """alpha mode, PENDMODE polar / cyl. UV = pad chart (planar xy) + sum over pendants of w_i * (pendant chart_i - pad chart), with w_i a smooth
    per-vertex weight (0 on the pad and at the ceiling, 1 on the pendant body): no chart border, no mirror fold. The pendant chart is the developed cone
    around the axis cut at ONE back line (towards the other pendants), anchored at the pad-chart position of the axis and turned so that it runs towards
    the middle of the pad chart (its footprint stays inside the pad disc, where the opacity map is 1)."""
    pend, gx, gy = spec['pend'], spec['gx'], spec['gy']
    nT = len(T)
    padv = ddv < 0.15
    Q = V[padv][:, :2]
    cxy = 0.5 * (Q.min(0) + Q.max(0))
    half = float(np.abs(Q - cxy).max())
    sp = min(PAD_SCALE_MAX, PAD_HALF / half)
    Pl = np.stack([PAD_U0 + (V[:, 0] - cxy[0]) * sp, 0.5 + (V[:, 1] - cxy[1]) * sp], 1)          # (nv, 2)
    uv = Pl[T].copy()                                                                           # (nT, 3, 2)
    cen = V[T].mean(1)
    wsum = np.zeros(len(V))
    parts = []
    fronts = []
    for i, p in enumerate(pend):
        # back direction: towards the mean of the other pendants (they hide the cut); a lone pendant looks to -y
        oth = [(q['x'], q['y']) for j, q in enumerate(pend) if j != i]
        if oth:
            psi = math.atan2(np.mean([o[1] for o in oth]) - p['y'], np.mean([o[0] for o in oth]) - p['x'])
        else:
            psi = -math.pi / 2
        front = psi + math.pi                                                                   # theta = 0 faces away from the cut
        fronts.append(front)
        d = gx * V[:, 0] + gy * V[:, 1] - V[:, 2]
        axx, axy = axis_xy(p, d)
        ratio = np.hypot(V[:, 0] - axx, V[:, 1] - axy) / rho_nom(p, d)
        thv = (np.arctan2(V[:, 1] - axy, V[:, 0] - axx) - front + np.pi) % (2 * np.pi) - np.pi
        # the blend from the pad chart (a circle round the axis) to the strip is only fold free where the two charts run the same way: at the front.
        # So it is long there and short at the back, where the cut is anyway
        b1 = min(BLEND_DD[1], 0.55 * p['L']) * (BLEND_BACK + (1.0 - BLEND_BACK) * np.cos(thv / 2) ** 2)
        b0 = np.full(len(V), BLEND_DD[0])                                                      # rim triangles (their vertices are all shallower than this) must keep the pad chart exactly
        b1 = np.maximum(b1, b0 + 0.015)
        w = sstep(b0, b1, ddv) * (1.0 - sstep(BLEND_RATIO[0], BLEND_RATIO[1], ratio))
        parts.append((w, d, axx, axy))
        wsum += w
    over = np.maximum(wsum, 1.0)
    for i, p in enumerate(pend):
        w, d, axx, axy = parts[i]
        w = w / over
        vsel = w > 1e-4
        tsel = vsel[T].any(1)
        if not tsel.any():
            continue
        front = fronts[i]
        fh = np.array([math.cos(front), math.sin(front)])                                      # the pad chart's radial direction at the front (u = x, v = y)
        dv = -fh                                                                                # the strip continues it inwards, down the pendant
        eu = np.array([dv[1], -dv[0]])                                                          # same handedness as the pad chart; at the front it is the pad chart's tangent
        a_i = np.array([PAD_U0 + (p['x'] - cxy[0]) * sp, 0.5 + (p['y'] - cxy[1]) * sp]) + fh * float(rho_nom(p, 0.0)) * sp      # front point of the root ring in the pad chart
        dg = np.linspace(0.0, p['L'] * 1.3, 800)
        rg = rho_nom(p, dg)
        arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(dg), np.diff(rg)))])           # path length down the profile from the root
        S = float(arc[np.searchsorted(dg, p['L'])])                                             # arc length to the tip
        ti = np.nonzero(tsel)[0]
        thc = np.arctan2(cen[ti, 1] - axy[T[ti]].mean(1), cen[ti, 0] - axx[T[ti]].mean(1)) - front
        thc = (thc + np.pi) % (2 * np.pi) - np.pi
        for k in range(3):
            vk = T[ti, k]
            dk = d[vk]
            th = np.arctan2(V[vk, 1] - axy[vk], V[vk, 0] - axx[vk]) - front
            th = thc + ((th - thc + np.pi) % (2 * np.pi) - np.pi)                                # unwrap next to the triangle's own angle: no slit inside a triangle
            rho = rho_nom(p, dk)
            sk = np.interp(dk, dg, arc)
            if PENDMODE == 'polar':
                Rp = np.maximum(S - sk, 0.02)
                phi = th * np.minimum(rho / Rp, 0.5)
                lu = Rp * np.sin(phi) * sp
                lv = (S - Rp * np.cos(phi)) * sp
            else:
                lu = th * rho * sp
                lv = sk * sp
            Cuv = a_i[None, :] + lu[:, None] * eu[None, :] + lv[:, None] * dv[None, :]
            uv[ti, k] += w[vk][:, None] * (Cuv - Pl[vk])
    steep = (wsum[T].mean(1) > 0.5)
    return uv, steep, cxy, sp


def set_island_uvs(me, spec):
    pend, gx, gy = spec['pend'], spec['gx'], spec['gy']
    n = len(me.vertices)
    V = np.empty(n * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    nl = len(me.loops)
    assert nl == 3 * len(me.polygons), 'not all triangles'
    Lv = np.empty(nl, np.int64)
    me.loops.foreach_get('vertex_index', Lv)
    T = Lv.reshape(-1, 3)
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    nrm = np.cross(B - A, C - A)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    cen = (A + B + C) / 3
    dc = gx * cen[:, 0] + gy * cen[:, 1] - cen[:, 2]
    steep = np.abs(nrm[:, 2]) < 0.55
    rim = np.zeros(len(T), bool)
    if UVMODE == 'alpha':
        ddv = P.slab_height(V[:, 0] + spec['at'][0], V[:, 1] + spec['at'][1]) - (V[:, 2] + spec['z0c'])
        rim = ddv[T].min(1) < RIM_DD                 # everything that still fades goes in the blended slot, in the planar (pad) chart whatever its slope
        steep = steep & ~rim
    ip = nearest(pend, cen[:, 0], cen[:, 1], dc)
    NEW = UVMODE == 'alpha' and PENDMODE in ('polar', 'cyl')
    if NEW:
        uv, steep, cxy, sp = uvs_pendants(V, T, spec, ddv, rim, dc)
        dev = float(np.abs(uv[rim] - np.stack([PAD_U0 + (V[T[rim]][..., 0] - cxy[0]) * sp, 0.5 + (V[T[rim]][..., 1] - cxy[1]) * sp], -1)).max()) if rim.any() else 0.0
        print('pendant mapping %s: rim triangles %d, largest deviation of a rim triangle from the pad chart %.5f UV (LOD0 must be ~0)' % (PENDMODE, rim.sum(), dev), flush=True)
        if len(T) > 10000:
            assert dev < 1e-3, 'rim triangles of LOD0 must keep the pad chart (the opacity map is rasterised there)'
    elif UVMODE == 'alpha':
        # the chart follows smooth fields (distance to the axis against the nominal radius, depth), not the noisy triangle normal: the border becomes a clean ring
        ratio = np.empty(len(T))
        for i, p in enumerate(pend):
            m = ip == i
            axc = axis_xy(p, dc[m])
            ratio[m] = np.hypot(cen[m, 0] - axc[0], cen[m, 1] - axc[1]) / rho_nom(p, dc[m])
        steep = (ratio < RATIO_PEND) & (dc > 0.03) & ~rim
    if not NEW:
        uv = np.zeros((len(T), 3, 2))
    # planar chart (pad)
    if NEW:
        steep_old = np.zeros(len(T), bool)
    elif UVMODE == 'alpha':
        pl = ~steep
        Q = V[T[pl]].reshape(-1, 3)
        cxy = 0.5 * (Q[:, :2].min(0) + Q[:, :2].max(0))
        half = float(np.abs(Q[:, :2] - cxy).max())
        sp = min(PAD_SCALE_MAX, PAD_HALF / half)
        for k in range(3):
            Pk = V[T[:, k]]
            uv[:, k, 0] = PAD_U0 + (Pk[:, 0] - cxy[0]) * sp
            uv[:, k, 1] = 0.5 + (Pk[:, 1] - cxy[1]) * sp
    else:
        for k in range(3):
            Pk = V[T[:, k]]
            # the pad continues the ceiling's UV exactly: same scale and same origin as the test slab (world xy of the slab model)
            uv[:, k, 0] = (Pk[:, 0] + spec['at'][0]) * UV_E
            uv[:, k, 1] = (Pk[:, 1] + spec['at'][1]) * UV_E
    # pendant charts
    for i, p in enumerate(pend):
        sel = (np.zeros(len(T), bool) if NEW else steep) & (ip == i)
        if not sel.any():
            continue
        phase = 0.9 * i + 0.3
        axc = axis_xy(p, dc[sel])
        thc = np.arctan2(cen[sel, 1] - axc[1], cen[sel, 0] - axc[0]) - phase
        thc = (thc + np.pi) % (2 * np.pi) - np.pi
        sgn = np.where(thc >= 0, 1.0, -1.0)
        for k in range(3):
            Pk = V[T[sel, k]]
            dk = gx * Pk[:, 0] + gy * Pk[:, 1] - Pk[:, 2]
            axk = axis_xy(p, dk)
            th = np.arctan2(Pk[:, 1] - axk[1], Pk[:, 0] - axk[0]) - phase
            th = thc + ((th - thc + np.pi) % (2 * np.pi) - np.pi)     # unwrap next to the centroid angle
            if UVMODE == 'alpha':
                # same texel scale as the pad and anchored at the pad chart position of this pendant's axis: the same patch of the texture as around its root
                uv[sel, k, 0] = sgn * th * rho_nom(p, dk) * sp + PAD_U0 + (p['x'] - cxy[0]) * sp
                dg = np.linspace(0.0, p['L'] * 1.3, 800)
                arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(dg), np.diff(rho_nom(p, dg))))])      # path length down the profile from the root
                uv[sel, k, 1] = np.interp(dk, dg, arc) * sp + 0.5 + (p['y'] - cxy[1]) * sp
            else:
                uv[sel, k, 0] = sgn * th * rho_nom(p, dk) * UV_F + 0.21 + 0.37 * i
                uv[sel, k, 1] = dk * UV_F + 0.11 + 0.53 * i
    zone = zone_of(pend, gx, gy, V)
    uv2 = np.zeros((nl, 2))
    uv2[:, 0] = zone[Lv] * 0.98 + 0.02
    uv2[:, 1] = 0.5
    for nm, arr in (('UVMap', uv.reshape(-1, 2)), ('UVMask', uv2)):
        layer = me.uv_layers.new(name=nm)
        layer.data.foreach_set('uv', arr.astype(np.float32).reshape(-1))
    info = dict(steep_share=float(steep.mean()), zone_min=float(zone.min()), zone_max=float(zone.max()))
    if UVMODE == 'alpha':
        info['alpha_src'] = (V, T, uv, ~steep, (cxy, sp), rim)
        info['rim'] = rim
        info['rim_share'] = round(float(rim.mean()), 3)
        info['uv_ranges'] = [[round(float(uv[~steep][..., a].min()), 3), round(float(uv[~steep][..., a].max()), 3)] for a in (0, 1)]
        if steep.any():
            info['pend_uv_ranges'] = [[round(float(uv[steep][..., a].min()), 3), round(float(uv[steep][..., a].max()), 3)] for a in (0, 1)]
    return info


def alpha_map(path, spec, src):
    """opacity map for the alpha mode: 1 in the pendant area, on the pad it is sstep over the depth below the real ceiling, rasterised
    from the pad triangles in their own UV chart (image row 0 = v 1)"""
    V, T, uv0, pl, (cxy, sp) = src[:5]
    rim = src[5] if len(src) > 5 else None
    ax, ay = spec['at']
    dd = P.slab_height(V[:, 0] + ax, V[:, 1] + ay) - (V[:, 2] + spec['z0c'])        # depth below the real ceiling; V is in the island frame
    # every triangle is rasterised through the pad chart (its xy projection): the pendant roots then fill the pad (depth is large there) instead of leaving holes
    uv = np.stack([PAD_U0 + (V[T][..., 0] - cxy[0]) * sp, 0.5 + (V[T][..., 1] - cxy[1]) * sp], -1)
    plall = np.ones(len(T), bool)
    print('alpha: depth below ceiling over the pad triangles, percentiles 1/10/50/90/99:', np.round(np.percentile(dd[T[uv0[..., 0].max(1) < 0.66]], [1, 10, 50, 90, 99]), 3), flush=True)
    N = A_RES
    img = np.zeros((N, N))
    img[:, int((PEND_U0 - 0.03) * N):] = 1.0
    for t_i in np.nonzero(plall)[0]:
        q = uv[t_i] * N
        px, py = q[:, 0], (1.0 - uv[t_i][:, 1]) * N
        x0, x1 = int(np.floor(px.min())) - 1, int(np.ceil(px.max())) + 1
        y0, y1 = int(np.floor(py.min())) - 1, int(np.ceil(py.max())) + 1
        xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1, N)) + 0.5, np.arange(max(y0, 0), min(y1, N)) + 0.5)
        d = (py[1] - py[2]) * (px[0] - px[2]) + (px[2] - px[1]) * (py[0] - py[2])
        if abs(d) < 1e-9:
            continue
        w0 = ((py[1] - py[2]) * (xs - px[2]) + (px[2] - px[1]) * (ys - py[2])) / d
        w1 = ((py[2] - py[0]) * (xs - px[2]) + (px[0] - px[2]) * (ys - py[2])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not inside.any():
            continue
        ddv = dd[T[t_i]]
        val = sstep(A_FADE[0], A_FADE[1], w0 * ddv[0] + w1 * ddv[1] + w2 * ddv[2])
        sub = img[max(y0, 0):min(y1, N), max(x0, 0):min(x1, N)]
        sub[inside] = np.maximum(sub[inside], val[inside])
    if rim is not None and PENDMODE in ('polar', 'cyl'):
        # only the rim slot reads the opacity map (the opaque slot has none). The all-triangle pass above can paint a leaning pendant's projection over the rim fade ring:
        # the rim triangles' own values win at their pixels
        rim_img = np.full((N, N), -1.0)
        for t_i in np.nonzero(rim)[0]:
            q = uv[t_i] * N
            px, py = q[:, 0], (1.0 - uv[t_i][:, 1]) * N
            x0, x1 = int(np.floor(px.min())) - 1, int(np.ceil(px.max())) + 1
            y0, y1 = int(np.floor(py.min())) - 1, int(np.ceil(py.max())) + 1
            xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1, N)) + 0.5, np.arange(max(y0, 0), min(y1, N)) + 0.5)
            d = (py[1] - py[2]) * (px[0] - px[2]) + (px[2] - px[1]) * (py[0] - py[2])
            if abs(d) < 1e-9:
                continue
            w0 = ((py[1] - py[2]) * (xs - px[2]) + (px[2] - px[1]) * (ys - py[2])) / d
            w1 = ((py[2] - py[0]) * (xs - px[2]) + (px[0] - px[2]) * (ys - py[2])) / d
            w2 = 1 - w0 - w1
            inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not inside.any():
                continue
            ddv = dd[T[t_i]]
            val = sstep(A_FADE[0], A_FADE[1], w0 * ddv[0] + w1 * ddv[1] + w2 * ddv[2])
            sub = rim_img[max(y0, 0):min(y1, N), max(x0, 0):min(x1, N)]
            sub[inside] = np.maximum(sub[inside], val[inside])
        own = rim_img >= 0
        changed = int((own & (np.abs(img - rim_img) > 0.02)).sum())
        img[own] = rim_img[own]
        print('opacity map: rim triangles own %d pixels, %d of them differed from the all-triangle pass (leaning pendants over the rim ring)' % (own.sum(), changed), flush=True)
    # check: sample the map at the real UV of every triangle's centroid; deep triangles (well below the ceiling) must be opaque
    uc = uv0.mean(1)
    ix = np.clip((uc[:, 0] * N).astype(int), 0, N - 1)
    iy = np.clip(((1.0 - uc[:, 1]) * N).astype(int), 0, N - 1)
    samp = img[iy, ix]
    ddc = dd[T].mean(1)
    deep = ddc > 0.12
    if rim is not None:
        print('alpha check (rim slot, the only one that reads the map): rim triangles %d, with centroid depth > 0.12 m: %d, of those with opacity < 0.9: %d; shallow rim triangles with opacity > 0.1: %d' % (
            rim.sum(), (rim & deep).sum(), (rim & deep & (samp < 0.9)).sum(), (rim & ~deep & (samp > 0.1)).sum()), flush=True)
    print('alpha check: triangles %d, planar-chart %d; deep %d, deep and alpha<0.9: planar %d, pendant chart %d; shallow (<0.12) %d' % (
        len(T), pl.sum(), deep.sum(), (deep & pl & (samp < 0.9)).sum(), (deep & ~pl & (samp < 0.9)).sum(), (~deep).sum()), flush=True)
    im = bpy.data.images.new('alpha_' + os.path.basename(path), N, N, alpha=False, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    rgba = np.empty((N, N, 4), np.float32)
    flip = img[::-1]                                    # Blender image rows run bottom to top
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = flip
    rgba[..., 3] = 1.0
    im.pixels.foreach_set(rgba.reshape(-1))
    im.filepath_raw = path
    im.file_format = 'TIFF'
    im.save()
    bpy.data.images.remove(im)
    return float((img > 0.999).mean()), float(((img > 0.001) & (img < 0.999)).mean())


def mat():
    m = bpy.data.materials.get(MAT) or bpy.data.materials.new(MAT)
    return m


def finish_mesh(me, rim=None):
    me.materials.clear()
    me.materials.append(mat())
    if rim is not None:                              # alpha mode: second slot for the blended rim
        me.materials.append(bpy.data.materials.get(MAT_RIM) or bpy.data.materials.new(MAT_RIM))
        me.polygons.foreach_set('material_index', rim.astype(np.int32))
    for p in me.polygons:
        p.use_smooth = True
    me.update()


def open_edges(me):
    n = len(me.vertices)
    e = np.empty(len(me.loops) * 1, np.int64)
    me.loops.foreach_get('vertex_index', e)
    T = e.reshape(-1, 3)
    ed = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    ed.sort(1)
    key = ed[:, 0] * n + ed[:, 1]
    u, c = np.unique(key, return_counts=True)
    bnd = u[c == 1]
    return int(len(bnd)), np.unique(np.concatenate([bnd // n, bnd % n]))


def export(objs, path):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')


def write_mask(path):
    R = np.zeros(256)
    G = np.zeros(256)
    for i, u in enumerate(np.linspace(0.0, 1.0, 256)):
        if u < 0.015:
            continue
        if u < 0.25:
            f = (u - 0.015) / 0.235
            G[i], R[i] = 0.95 - 0.55 * f, 0.25 + 0.55 * f
        elif u < 0.70:
            f = (u - 0.25) / 0.45
            R[i], G[i] = 0.80 + 0.10 * f, 0.40 - 0.25 * f
        elif u < 0.80:
            f = (u - 0.70) / 0.10
            R[i], G[i] = 0.90 - 0.10 * f, 0.15 - 0.08 * f
        else:
            f = (u - 0.80) / 0.20
            R[i], G[i] = 0.80 * (1 - sstep(0.15, 0.85, f)), 0.07 * (1 - f)
    rgb = np.stack([np.round(R * 255), np.round(G * 255), np.zeros(256)], 1).astype(np.uint8)
    json.dump({'path': path, 'shape': [16, 256, 3], 'rgb': rgb.tolist()}, open(path + '.json', 'w'))


# ------------------------------------------------------------------------------------------------ run
bpy.ops.wm.read_factory_settings(use_empty=True)
report = {}
PAD_XY = []
SMALL_HOLE_SIDES = int(os.environ.get('ISL_HOLE_SIDES', '8'))
ONLY = [k for k in os.environ.get('ISL_ONLY', '').split(',') if k]       # e.g. ISL_ONLY=I3 exports just that island (seeds keep their index)
for si, (key, spec) in enumerate(P.ISLANDS.items()):
    if ONLY and key not in ONLY:
        continue
    ax, ay = spec['at']
    spec['gx'], spec['gy'], _ = P.fit_plane(ax, ay, 0.9)
    z0c = float(P.slab_height(ax, ay))
    spec['z0c'] = z0c
    v, t = P.island_mesh(spec, 100 + si)
    v = v.copy()
    v[:, 2] -= z0c                                   # island frame: origin on the ceiling at the island centre
    base = P.to_object(key + '_full', v, t)
    bm_h = bmesh.new()
    bm_h.from_mesh(base.data)
    n_before = len([e for e in bm_h.edges if e.is_boundary])
    res_h = bmesh.ops.holes_fill(bm_h, edges=[e for e in bm_h.edges if e.is_boundary], sides=SMALL_HOLE_SIDES)       # a pendant tip thinner than the grid can leave a 4-vertex hole; the pad border has hundreds of sides and is untouched
    bmesh.ops.triangulate(bm_h, faces=res_h['faces'])
    n_after = len([e for e in bm_h.edges if e.is_boundary])
    if n_after != n_before:
        bm_h.to_mesh(base.data)
        print('small holes closed on %s: boundary edges %d -> %d' % (key, n_before, n_after), flush=True)
    bm_h.free()
    name = 'TT_Island_' + key
    objs, tris, info = [], [], {}
    for lv, ratio in enumerate(RATIOS):
        o = P.decimated(base, ratio, '%s_LOD%d' % (name, lv))
        info[lv] = set_island_uvs(o.data, spec)
        rim_lv = None
        if UVMODE == 'alpha':
            src = info[lv].pop('alpha_src')
            rim_lv = info[lv].pop('rim')
            if lv == 0:
                info['alpha_cover'] = alpha_map(os.path.join(out, name + '_A.tif'), spec, src)
        finish_mesh(o.data, rim_lv)
        objs.append(o)
        tris.append(len(o.data.polygons))
    col = P.decimated(base, COLLIDER_TRIS / max(len(base.data.polygons), 1), 'UTM_' + name)
    finish_mesh(col.data)
    objs.append(col)
    bpy.data.objects.remove(base, do_unlink=True)
    nopen, bverts = open_edges(objs[0].data)
    Vb_all = np.empty(len(objs[0].data.vertices) * 3)
    objs[0].data.vertices.foreach_get('co', Vb_all)
    Vb_all = Vb_all.reshape(-1, 3)
    Vb = Vb_all[bverts]
    dB = spec['gx'] * Vb[:, 0] + spec['gy'] * Vb[:, 1] - Vb[:, 2]
    dpl = spec['gx'] * Vb_all[:, 0] + spec['gy'] * Vb_all[:, 1] - Vb_all[:, 2]
    PAD_XY.append(Vb_all[dpl < 0.12][:, :2] + np.array([ax, ay]))
    export(objs, os.path.join(out, name + '.fbx'))
    report[key] = dict(name=name, at=[ax, ay, z0c], tilt=round(spec['tilt'] if 'tilt' in spec else math.degrees(math.atan(math.hypot(spec['gx'], spec['gy']))), 1),
                       tris=tris, collider_tris=len(col.data.polygons), open_edge_count_lod0=nopen,
                       boundary_depth_below_plane=[round(float(dB.min()), 3), round(float(dB.max()), 3)], uv=info[0])
    print(key, json.dumps(report[key]), flush=True)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)

# the bare test ceiling
slab = P.slab_object(mat())
slab.name = 'TT_IslandTest_Slab_LOD0'
me = slab.data
Vs = np.empty(len(me.vertices) * 3)
me.vertices.foreach_get('co', Vs)
Vs = Vs.reshape(-1, 3)
Lv = np.empty(len(me.loops), np.int64)
me.loops.foreach_get('vertex_index', Lv)
uv1 = np.stack([Vs[Lv, 0] * UV_E, Vs[Lv, 1] * UV_E], 1)
dist = np.full(len(Vs), 1e9)
for xy in PAD_XY:
    for i in range(0, len(Vs), 2000):
        blk = Vs[i:i + 2000, :2]
        dd_ = np.hypot(blk[:, None, 0] - xy[None, :, 0], blk[:, None, 1] - xy[None, :, 1]).min(1)
        dist[i:i + 2000] = np.minimum(dist[i:i + 2000], dd_)
stain = 0.5 * (1.0 - sstep(0.0, STAIN_FADE, dist))                     # 0.5 at the pad rim (like the pad), 0 far away
zone_s = ZONE_ROCK - (ZONE_ROCK - STAIN_RIM_ZONE) * (stain / 0.5)
if UVMODE == 'alpha':
    zone_s = np.full(len(Vs), ZONE_ROCK)          # the island rim fades out by opacity, the ceiling carries no stain
uv2 = np.stack([zone_s[Lv] * 0.98 + 0.02, np.full(len(Lv), 0.5)], 1)
for nm, arr in (('UVMap', uv1), ('UVMask', uv2)):
    layer = me.uv_layers.new(name=nm)
    layer.data.foreach_set('uv', arr.astype(np.float32).reshape(-1))
finish_mesh(me)
scol = P.decimated(slab, 0.04, 'UTM_TT_IslandTest_Slab')
finish_mesh(scol.data)
export([slab, scol], os.path.join(out, 'TT_IslandTest_Slab.fbx'))
report['slab'] = dict(tris=len(me.polygons), collider_tris=len(scol.data.polygons))
write_mask(os.path.join(out, 'TT_Island_MASK.tif'))
json.dump(report, open(os.path.join(out, 'islands_export.json'), 'w'), indent=1)
print('DONE', json.dumps(report), flush=True)
