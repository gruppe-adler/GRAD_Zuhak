"""The three wells: Bamiyan_Well_Pulley_01 (stone curb, forked trunks, pulley), Bamiyan_Well_Pulley_02 (mud curb, two mud pillars, slat reel) and
TT_Bamiyan_Karez_Wellhead_Entrance (stone head, trestles, reel, dug shaft with ladder down to the tunnel).
  python we_write.py prep      (once: height maps of the scans)
  blender --factory-startup -b --python-exit-code 1 --python we_build.py -- 01|02|karez      -> <staging>/build/<name>/ (fbx, MASK and NMO, report)
Real wells of the region stood model: trunks set into the ground beside the curb with a bent pole across, or two mud pillars with an axle and an open reel."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from we_kit import *
import we_kit
from we_rope import curve, settle, spaced, unit
WHICH = sys.argv[sys.argv.index('--') + 1]; NAME = {'01': 'Bamiyan_Well_Pulley_01', '02': 'Bamiyan_Well_Pulley_02', 'karez': 'TT_Bamiyan_Karez_Wellhead_Entrance'}[WHICH]; OUT = os.path.join(WORK, 'build', NAME); os.makedirs(OUT, exist_ok=True); AT = 2048
bpy.ops.wm.read_factory_settings(use_empty=True); V3 = lambda *a: np.array(a, float)
stone = Scan('old_stone_wall', 11); mud = Scan('brown_mud_03', 14); plates = Scan('plates', 6); up = lambda th, a, w: np.exp(-(((th - a + math.pi) % TAU - math.pi) / w) ** 2); st3 = lambda *a: np.stack(a, -1)


def curb(seed, top, wet_z, gap, lean, grooves, wet_side, level=0.42, deep=0.5):
    """stone ring laid in mud: stones stand out of the joints, mud smeared over the rim and patched on, wet inside and where the bucket is emptied"""
    def f(P, th, s, u, v, coarse):
        z = P[:, 2]; r = np.hypot(P[:, 0], P[:, 1]); rin, rout = gap; mid = (rin + rout) / 2; inside = ss(mid + 0.02, rin + 0.02, r); rim = ss(top - 0.10, top - 0.02, z); st = stone(u, v, coarse)
        n1, n2, n3 = noise(P, 0.75, seed), noise(P, 0.26, seed + 1), noise(P, 0.09, seed + 2); dent = up(th, lean, 0.42) * rim; big = 0.030 * n1 + 0.012 * n2 - 0.055 * dent * (0.6 + 0.8 * noise(P, 0.3, seed + 7).clip(0, 1)) - 0.012 * up(th, wet_side, 0.7) * rim
        lv_ = level + 0.34 * n1 + 0.30 * n2 + 0.10 * n3 + 0.16 * rim - 0.25 * dent - 0.3 * up(th, wet_side, 0.6) * rim + 0.16 * ss(0.16, 0.0, z) * (1 - inside) - 0.10 * inside; m = ss(-0.07, 0.07, lv_ - st)
        g = sum(d * np.exp(-(((th - a + math.pi) % TAU - math.pi) * r / w) ** 2) for a, w, d in grooves) * rim * ss(mid + 0.06, mid - 0.04, r) if grooves else 0 * z
        streak = noise(np.c_[np.cos(th) * 1.0, np.sin(th) * 1.0, z * 0.12], 0.10, seed + 4); wet_in = inside * ss(0.10, -0.06, z - wet_z - 0.10 * n2 - 0.22 * (streak - 0.05).clip(0, 1)); wo = up(th, wet_side, 0.55)
        wet_out = wo * ss(0.10, 0.55, 0.62 * rim + 0.75 * streak + 0.35 * n2 + 0.35 * ss(0.5, 0.0, z) * (1 - inside)) * 0.9; wet = np.maximum(wet_in, wet_out); slime = inside * ss(0.05, -0.02, z - wet_z + 0.10 - 0.09 * n2 - 0.05 * n3) * 0.75
        foot = (1 - inside) * ss(0.06, -0.05, z - 0.10 - 0.16 * n2 - 0.10 * n1 - 0.07 * n3 - 0.10 * wo) * 0.85
        rel = (0.050 * (st - 0.62)) * (1 - m) + m * 0.050 * np.minimum(lv_ - 0.60, 0.10) * 0.7; shade = np.where(inside > 0.5, 1 - (1 - deep) * ss(top - 0.05, wet_z - 0.15, z), 1.0) * (1 - 0.35 * ss(0.10, -0.03, z) * (1 - inside))
        fine = 0.006 * m + 0.0035 * n3 + 0.0016 * noise(P, 0.03, seed + 5) * m - g + 0.004 * foot
        return dict(big=big, relief=rel - 0.7 * g, fine=fine, mask=st3(m * (1 - 0.6 * wet_in), wet, np.maximum(slime, foot)), shade=shade)
    return f


def apron(seed, wet_side, r_curb, h0=0.05, puddles=((0.25, 0.30),), span=1.0):
    """trodden ground: berm at the curb, wet to one side with a runnel and a puddle, dry and dusty at the edge, which dives under the terrain"""
    def f(P, th, t, u, v, coarse):
        n1, n2, n3 = noise(P, 0.8, seed), noise(P, 0.27, seed + 1), noise(P, 0.10, seed + 2); m = mud(u, v, coarse); r = np.hypot(P[:, 0], P[:, 1]); w = up(th, wet_side, 0.62 * span); run = np.exp(-((((th - wet_side + 0.10 * np.sin(9 * r) + math.pi) % TAU - math.pi) * r) / 0.085) ** 2) * ss(r_curb - 0.05, r_curb + 0.10, r)
        big = h0 * np.clip(1 - t, 0, 1) ** 1.5 + 0.022 * n1 + 0.012 * n2 - 0.17 * ss(0.62, 1.0, t) - 0.030 * run; big = np.maximum(big, 0.014 - 0.22 * ss(0.62, 1.0, t)); wet = ss(0.20, 0.62, w * 0.95 + 0.45 * n2 + 0.25 * n1 - 0.45 * ss(0.55, 1.0, t) + 0.55 * run) * ss(1.0, 0.72, t + 0.12 * n2); pud = np.zeros_like(r)
        for da, dr in puddles: a = wet_side + da; d = np.hypot(P[:, 0] - (r_curb + dr) * math.cos(a), P[:, 1] - (r_curb + dr) * math.sin(a)); pud = np.maximum(pud, ss(0.02, -0.02, d - 0.15 - 0.07 * n2 - 0.05 * n3 + 0.05 * (m - 0.5)))
        trod = ss(0.25, 0.55, 0.85 - 0.75 * t + 0.35 * n2 + 0.3 * n1 + 0.2 * (m - 0.5)); return dict(big=big - 0.012 * pud, relief=0.020 * (m - 0.5) * (1 - pud) * trod, fine=(0.004 * n3 + 0.002 * noise(P, 0.035, seed + 3)) * (1 - pud), mask=st3(np.maximum(trod, wet), wet, np.maximum(pud, 0.8 * run * ss(0.2, 0.7, wet))), shade=1 - 0.45 * ss(r_curb + 0.10, r_curb - 0.03, r))
    return f


def edge(r, wob, seed, side, tongue): return lambda th: r + wob * noise(np.c_[np.cos(th.ravel()), np.sin(th.ravel()), 0 * th.ravel()] * 1.0, 0.55, seed).reshape(th.shape) + tongue * up(th, side, 0.34)


def surround(r0, trod, gap, far, drop, hem, muddy, seed, rect, mat, half):
    """The ground around a well: one surface in two materials that meet at 'seam' (gap outside the trodden edge) with the same points, normals and picture, as on the
    cliff tops. Inside, the mud dries to its plain first layer; outside, a terrain material starts with that same mud (vertex colour 1) and fades to the terrain's own
    surface (0). drop(d): how the last hem metres go under. -> mud sheet, terrain sheet, tint for finish(); give both sheets the same number of columns"""
    seam = lambda th: trod(th) + gap; far = far(seam); t_ = np.linspace(-math.pi, math.pi, 721); assert seam(t_).max() < half - 0.02, 'the mud leaves its place in the atlas: %.2f' % seam(t_).max()

    def lie(P, th):
        r = np.hypot(P[:, 0], P[:, 1]); a = (r - r0) / (trod(th) - r0); near = np.maximum(0.05 * np.clip(1 - a, 0, 1) ** 1.5 + 0.022 * noise(P, 0.8, seed) + 0.012 * noise(P, 0.27, seed + 1), 0.016); out = 0.045 + 0.020 * noise(P, 1.1, seed + 46) + 0.008 * noise(P, 0.4, seed + 47)
        return r, a, near + (out - near) * ss(0.7, 1.5, a) - drop(np.maximum(r - far(th) + hem, 0))

    def mud_(P, th, t, u, v, coarse):
        r, a, z = lie(P, th); F = muddy(P, th, a / 1.3, u, v, coarse); e = ss(0.0, 0.35, seam(th) - r); return dict(big=z, relief=F['relief'] * e, fine=F['fine'] * e, mask=F['mask'] * e[:, None], shade=1 - (1 - F['shade']) * e)

    def spoil(P, th, t, u, v, coarse): r, a, z = lie(P, th); o = 0 * r; return dict(big=z, relief=o, fine=o, mask=st3(o, o, o), shade=o + 1)

    def tint(slot, X):
        """1 = our mud, 0 = the terrain's own surface; all of it done before the sheet goes under"""
        P = X.reshape(-1, 3); th = np.arctan2(P[:, 1], P[:, 0]); s = (np.hypot(P[:, 0], P[:, 1]) - seam(th)) / (far(th) - hem - 0.10 - seam(th)); g = 1 - ss(0.02, 0.95, s + 0.30 * noise(P * (1, 1, 0), 0.7, seed + 48) * ss(0.0, 0.3, s)); return np.where((slot == 'Well_Terrain')[:, None], g.reshape(-1, 3), 1.0)
    gr = Ground(lambda t: r0 + 0 * t, seam, mud_, rect, mat, 1.5, half); gr.least = 36; return gr, Loose(seam, far, spoil, 'Well_Terrain', 1.5), tint


SHORT = lambda seam: lambda th: seam(th) + 1.55, lambda d: 1.6 * d ** 1.5, 0.55      # wells without a hole in the terrain: 0.9 m to fade, then 0.65 m down


def bowl(z, mat='ground'):                                     # what is seen through the water: nothing but dark
    def f(P, th, t, u, v, coarse): o = np.zeros(len(P)); return dict(big=o, relief=o, fine=o, mask=st3(o + 1, o + 1, o + 1), shade=o + 0.12)
    return f


def fork(K, foot, top, crotch, r, limb_len, spread, seed, stub=True):
    """a forked trunk set into the ground: one limb goes on, the other leaves it at the crotch, a sawn-off branch below"""
    q = np.random.RandomState(seed); foot, top = np.array(foot, float), np.array(top, float); d = top - foot; at = lambda t: foot + d * t; j = lambda a: q.uniform(-a, a, 3) * (1, 1, 0); tc = (crotch - foot[2]) / d[2]; c = at(tc); sy = 1 if seed % 2 else -1
    a = c + V3(0, sy * spread, limb_len); b = c + V3(0.01, -sy * spread * 0.85, limb_len * 0.92)
    X = K.limb([foot, at(tc * 0.35) + j(0.03), at(tc * 0.72) + j(0.03), c - V3(0, 0, 0.05), c + (a - c) * 0.45 + V3(0, sy * 0.022, 0), a], [r * 1.16, r * 1.04, r * 0.97, r * 1.02, r * 0.68, r * 0.55], sides=13, step=0.15, tag='post', open_=(False, True), knots=3, buried=(True, False))
    near = lambda z: X[np.argmin(np.abs(X[:, 2] - c[2] - z)), :3]; K.limb([near(-0.26), near(-0.11) - V3(0, sy * 0.010, 0), c + (b - c) * 0.10 - V3(0, sy * 0.004, 0), c + (b - c) * 0.50 - V3(0, sy * 0.016, 0), b], [r * 0.25, r * 0.62, r * 0.74, r * 0.62, r * 0.50], sides=12, step=0.055, tag='post', open_=(False, True), buried=(True, False))
    if stub: p = at(tc * 0.62); g = q.uniform(0, TAU); o = V3(math.cos(g), math.sin(g), 0.55); K.limb([p, p + o * 0.09, p + o * 0.155], [r * 0.40, r * 0.34, r * 0.30], sides=9, step=0.05, tag='stub', open_=(False, True), buried=(True, False))
    return c


def arc(c, u, w, R, a, b, n): return [np.array(c) + (np.array(u) * math.cos(t) + np.array(w) * math.sin(t)) * R for t in np.linspace(a, b, n)]


def finish(dens, K, slots, wslot, cols, empties=(), extra=None, tint=None):
    """bakes the atlas, builds four LODs, writes the FBX"""
    we_kit.WSLOT.update(wslot); w = ch_wood.arrays(K); W = ch_wood.levels(w); lods = []; W = [tuple(np.concatenate([x, y + (len(w_[0]) if j == 1 else 0)]) for j, (x, y) in enumerate(zip(w_[:5], K.rope_mesh(i)))) for i, w_ in enumerate(W)]; print('ropes', [len(K.rope_mesh(i)[1]) for i in range(4)], K.costs())
    for i in range(4):
        S = Sheets()
        for sh, nu, step, dense, fine in dens: k = (1, 1.9, 3.6, 7)[i]; sh.mesh(S, max(10, int(nu / k)), [x / sh_len(sh) if isinstance(sh, Ground) else x for x in rows(sh_len(sh), step * k, dense, (fine or step) * k)], AT)
        if extra: extra(S, i)
        lods.append((S, W[i]))
    A = Atlas(AT); [sh.bake(A, AT) for sh, *_ in dens]; A.save(os.path.join(OUT, NAME)); C = []
    for nm, mat, idx in cols: V, F, M = np.concatenate(lods[1][0].v), np.concatenate(lods[1][0].f), np.concatenate([np.array(x) for x in lods[1][0].m]); C.append(('UTM_%s_%s' % (NAME, nm), V, F[np.isin(M, idx)], mat))
    C.append(('UTM_%s_Wood' % NAME, np.array(K.cv), np.array(K.cf), wslot[WOOD])); rep = export(NAME, OUT, lods, [s for s in slots], C, empties, tint); json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); print('LODS', [r['all'] for r in rep], rep[0], 'colliders', [(c[0], len(c[2])) for c in C])


def sh_len(s): return s.S if isinstance(s, Ring) else 1.0


if WHICH == '01':
    WET = math.radians(-62); f = curb(11, 0.765, 0.24, (0.56, 0.79), math.radians(140), [(math.radians(-96), 0.016, 0.014), (math.radians(-84), 0.013, 0.010), (math.radians(-101), 0.010, 0.006), (math.radians(-68), 0.012, 0.007)], WET, level=0.30)
    egg = lambda t: 1 + 0.022 * np.cos(2 * t + 0.6) + 0.014 * np.cos(3 * t + 2.0) + 0.008 * np.cos(5 * t)
    ring = Ring([(0.86, -0.25), (0.825, 0.0), (0.80, 0.30), (0.775, 0.58), (0.755, 0.70), (0.70, 0.755), (0.63, 0.765), (0.575, 0.725), (0.556, 0.62), (0.565, 0.30), (0.585, 0.02)], f, (4, 4, 2040, 860), 'stone', 2, 1.95, egg)
    gr, around, tint = surround(0.70, edge(1.42, 0.22, 77, WET, 0.36), 0.25, *SHORT, apron(31, WET, 0.80), 31, (4, 880, 1100, 1100), 'ground', 2.35); fl = Ground(lambda t: 0.004 + 0 * t, lambda t: 0.64 + 0 * t, bowl(0), (1120, 880, 60, 60), 'ground', 1.5, 0.66, z=0.07)
    K = Parts(5); cl = fork(K, (-1.03, 0.05, -0.38), (-0.99, -0.02, 1.62), 1.56, 0.066, 0.36, 0.15, 3); cr = fork(K, (1.05, -0.04, -0.38), (0.98, 0.04, 1.62), 1.52, 0.070, 0.40, 0.16, 4, stub=False)
    bl, br = cl + V3(0, 0, 0.115), cr + V3(0, 0, 0.12); bd = br - bl; mid = (bl + br) / 2 + V3(0.0, 0.03, -0.035)      # the pole hangs through a little under the load of years
    BX = K.limb([bl - bd * 0.17, bl, bl + bd * 0.27 + V3(0, 0.03, -0.005), mid, bl + bd * 0.76 + V3(0, 0.005, -0.02), br, br + bd * 0.13], [0.050, 0.052, 0.050, 0.049, 0.045, 0.043, 0.038], sides=13, step=0.15, tag='beam', open_=(True, True), knots=5)
    K.lash(bl, [0, 0.12, 1], bd, r=0.0068, turns=3, front=(0, -1, 0)); K.lash(br, [0, -0.1, 1], bd, r=0.0068, turns=3, front=(0, -1, 0))
    # pulley block: wooden sheave between two iron straps, hung on a hook from a rope round the pole
    sx = -0.02; pb = BX[np.argmin(np.abs(BX[:, 0] - sx - 0.004)), :3]; RP = 0.054; C = V3(sx, pb[1], pb[2] - 0.480); Y = V3(0, 1, 0); RS = 0.092; grv = [(0.016, -0.026), (0.030, -0.026), (0.032, -0.021), (RS - 0.012, -0.021), (RS + 0.004, -0.023), (RS + 0.004, -0.017), (RS - 0.012, -0.007), (RS - 0.014, 0.0), (RS - 0.012, 0.007), (RS + 0.004, 0.017), (RS + 0.004, 0.023), (RS - 0.012, 0.021), (0.032, 0.021), (0.030, 0.026), (0.016, 0.026)]
    K.lathe(C, Y, grv, 28, SHEAVE, 'sheave', 0.55); K.lathe(C, Y, [(0, -0.049), (0.012, -0.049), (0.0135, -0.046), (0.0135, -0.040), (0.009, -0.040), (0.009, 0.040), (0.0135, 0.040), (0.0135, 0.046), (0.012, 0.049), (0, 0.049)], 10, IRON, 'iron', 0.3)
    top = C + V3(0, 0, 0.165)
    K.bar([C + V3(0, -0.034, -0.040), C + V3(0, -0.034, 0.02), C + V3(0, -0.034, 0.10), C + V3(0, -0.028, 0.140), C + V3(0, -0.014, 0.160), top, C + V3(0, 0.014, 0.160), C + V3(0, 0.028, 0.140), C + V3(0, 0.034, 0.10), C + V3(0, 0.034, 0.02), C + V3(0, 0.034, -0.040)], [1, 0, 0], 0.030, 0.006)
    hc = top + V3(0, 0, 0.088); hr = 0.0315; K.rod([top + V3(0, 0, -0.012), top + V3(-0.001, 0, 0.018), top + V3(-0.020, 0, 0.046)] + arc(hc, (-1, 0, 0), (0, 0, 1), hr, -0.35, 3.95, 12), 0.0075)
    # the sling: one rope three times over the pole and through the hook, its ends tied to each other in front; the hook hangs in it
    rs = 0.0085; wl = RP + 0.018; line = []
    for k in range(3):
        xb, xh, zh = (k - 1) * 0.019, (-0.0092, 0.0092, 0.0)[k], hc[2] + (0.004, 0.004, -0.011)[k]; x0, x1 = C[0] + xb, C[0] + xh; xn = C[0] + (k - 0.5) * 0.019 if k < 2 else x1
        y0 = pb[1]; line += [V3(x0, y0 - wl, pb[2] - 0.02)] + [V3(x0, y0 - math.cos(t) * wl, pb[2] + math.sin(t) * wl) for t in np.linspace(0.2, math.pi - 0.2, 9)] + [V3(x0, y0 + wl, pb[2] - 0.02), V3((x0 + x1) / 2, y0 + 0.05, (pb[2] + zh) / 2 + 0.02), V3(x1, y0 + 0.020, zh + 0.012), V3(x1, y0, zh), V3(x1, y0 - 0.020, zh + 0.012)] + ([V3((x1 + xn) / 2, y0 - 0.05, (pb[2] + zh) / 2 + 0.01)] if k < 2 else [])
    L = curve(line, rs); SL = K.knotted(L, V3(C[0], y0 - 0.082, (pb[2] + hc[2]) / 2 - 0.005), V3(0, 0, 1), V3(1, 0, 0), V3(0, -1, 0), rs, (0.05, 0.10), K.solid(L), steps=700, seed=4); low = SL[(np.abs(SL[:, 1] - y0) < 0.006) & (SL[:, 2] < pb[2] - 0.09)]; print('strands in the hook', low.round(3).tolist()); assert len(low) >= 3 and (np.hypot(low[:, 0] - hc[0], low[:, 2] - hc[2]) < hr).all(), 'the sling is off the hook'
    # the well rope: straight up out of the water under the weight of the bucket, over the sheave, tight across to the right trunk, two round turns and a clove hitch
    rr = 0.0115; tie = V3(1.027, -0.012, 0.98); v_ = np.array(K.v)[[i for i, t in enumerate(K.t) if t == 'post' for i in K.f[i]]]; v_ = v_[(v_[:, 0] > 0.6) & (np.abs(v_[:, 2] - tie[2]) < 0.13)]; tie[:2] = (v_[:, :2].min(0) + v_[:, :2].max(0)) / 2
    Rr = RS - 0.012 + rr; dr = tie + V3(0, -0.09, 0.10) - C; an = math.atan2(dr[2], dr[0]) + math.pi / 2; over = arc(C, (1, 0, 0), (0, 0, 1), Rr, math.pi, an, 14); lead = np.r_[[V3(C[0] - Rr, C[1], 0.10)], over, [over[-1] + (tie + V3(-0.12, -0.095, 0.11) - over[-1]) * t for t in (0.3, 0.6, 0.9)]]; K.hitch(lead, tie, rr, K.solid(np.r_[lead, [tie + 0.1, tie - 0.1]]), tail=0.40)
    sl = ['Well_FieldStone', 'Well_ShaftStone', 'Well_MortarMud', 'Well_PoplarTimber', 'Well_PulleyWood', 'Well_ForgedIron', 'Well_HempRope', 'Well_WoodEnd']
    # the inner wall keeps its slot of the old model: same material
    class Two(Ring):
        def mesh(s, W, nu, r, at):
            n = len(W.m); Ring.mesh(s, W, nu, r, at); U = W.w[-1]; q = 1 - (((1 - U[:, :, 1]) * at - s.rect[1]) / s.rect[3]).mean(1); W.m[n] = np.where(q > IN, 'Well_ShaftStone', 'Well_FieldStone')
    ring.__class__ = Two; x = np.linspace(0, 1, len(ring.line)); IN = x[np.argmax((ring.line[:, 0] < 0.60) & (x > 0.4))]; gr.mat = fl.mat = 'Well_MortarMud'
    finish([(ring, 116, 0.055, [(0.85, 1.45)], 0.040), (gr, 80, 0.10, [], None), (around, 80, 0.13, [], None), (fl, 16, 1.0, [], None)], K, sl + ['Well_Terrain'], {WOOD: 'Well_PoplarTimber', END: 'Well_WoodEnd', ROPE: 'Well_HempRope', IRON: 'Well_ForgedIron', SHEAVE: 'Well_PulleyWood'}, [('Stone', 'Well_FieldStone', ['Well_FieldStone', 'Well_ShaftStone', 'Well_MortarMud']), ('Ground', 'Well_Terrain', ['Well_Terrain'])], tint=tint)


def mudwall(seed, top, wet_side, wet_z=None, gap=None, holes=(), foot=0.16, bare=0.0, grooves=()):
    """mud plaster over mud bricks: smeared on by hand, fallen off in patches (the bricks show), rounded by rain, dark and splashed at the foot"""
    def f(P, th, s, u, v, coarse):
        z = P[:, 2]; r = np.hypot(P[:, 0], P[:, 1]); n1, n2, n3 = noise(P, 0.55, seed), noise(P, 0.20, seed + 1), noise(P, 0.075, seed + 2); inside = ss(sum(gap) / 2 + 0.03, gap[0] + 0.03, r) if gap else 0 * z; rim = ss(top - 0.14, top - 0.02, z); wo = up(th, wet_side, 0.6)
        x = 0.95 * n1 + 0.30 * n2 + 0.13 * n3 + bare - 0.45 * rim + 0.14 * ss(0.35, 0.05, z); b = ss(0.24, 0.28, x) * (1 - inside); crumb = ss(0.10, 0.27, x) * (1 - b)
        hand = noise(P * (1, 1, 2.6), 0.13, seed + 5); ck = (1 - plates(u * 1.3, v * 1.3, coarse)) * ss(-0.12, 0.12, noise(P, 0.6, seed + 9)) * (1 - b)
        H = 0.098; k = np.floor((z + 0.012 * n2) / H); w_ = (z + 0.012 * n2) / H - k; a_ = u * 1.9 / 0.215 + 0.5 * (k % 2) + 0.05 * n3; c_ = np.floor(a_); e_ = a_ - c_; jit = np.modf(np.abs(np.sin(k * 12.9 + c_ * 78.2) * 437.5))[0]      # bricks: courses of 10 cm, half a brick staggered
        joint = np.maximum(ss(0.12, 0.03, np.minimum(w_, 1 - w_) + 0.05 * n3), ss(0.07, 0.015, np.minimum(e_, 1 - e_) + 0.025 * n3)); brick = b * (0.007 * joint + 0.006 * jit)
        streak = noise(np.c_[P[:, 0], P[:, 1], z * 0.10], 0.09, seed + 4); rill = ss(0.10, 0.42, streak) * ss(0.12, 0.45, z) * (1 - inside); g = 0 * z
        if gap: g = sum(d * np.exp(-(((th - a + math.pi) % TAU - math.pi) * r / w) ** 2) for a, w, d in grooves) * rim * ss(sum(gap) / 2 + 0.10, sum(gap) / 2 - 0.08, r)
        big = 0.028 * n1 + 0.016 * n2 + 0.010 * hand - 0.022 * b - 0.016 * rill * rim - 0.05 * wo * rim * (gap is not None) - 0.7 * g; sh = np.ones_like(z)
        for hx, hy, hz, R in holes: d = np.sqrt((P[:, 1] - hy) ** 2 + (z - hz) ** 2 + (0.35 * (P[:, 0] - hx)) ** 2); big = big - 0.035 * ss(R * 1.5, R * 0.8, d + 0.03 * n3); sh = sh * (1 - 0.6 * ss(R * 1.35, R * 0.8, d))
        wet = 0 * z
        if wet_z is not None: wet = np.maximum(inside * ss(0.10, -0.06, z - wet_z - 0.10 * n2 - 0.25 * streak.clip(0, 1)), wo * ss(0.15, 0.55, 0.60 * rim + 0.70 * streak + 0.35 * n2 + 0.30 * ss(0.4, 0.0, z)) * (1 - 0.3 * inside)); sh = sh * np.where(inside > 0.5, 1 - 0.5 * ss(top - 0.05, wet_z - 0.15, z), 1)
        damp = ss(0.07, -0.06, z - foot - 0.16 * n2 - 0.10 * n1 - 0.06 * n3) * (1 - inside); sh = sh * (1 - 0.35 * ss(0.10, -0.03, z) * (1 - inside))
        return dict(big=big, relief=0 * z, fine=0.0045 * n3 + 0.0035 * hand + 0.0018 * noise(P, 0.028, seed + 7) - 0.004 * b - brick - 0.004 * crumb * (0.5 + n3) - 0.0040 * ck - 0.003 * rill - 0.3 * g, mask=st3(b, np.maximum(wet, 0.22 * rill * (1 - b)), damp * 0.9), shade=sh)
    return f


def square(k=4.5, aspect=1.12): return lambda t: (np.abs(np.cos(t)) ** k + np.abs(np.sin(t) / aspect) ** k) ** (-1 / k)


if WHICH == '02':
    WET = math.radians(-105); TZ = 0.565; HZ = 1.27; HX = 1.27; ring = Ring([(1.06, -0.25), (1.01, 0.0), (0.965, 0.22), (0.945, 0.42), (0.91, 0.52), (0.84, 0.565), (0.76, 0.56), (0.70, 0.50), (0.675, 0.38), (0.675, 0.18), (0.69, 0.0)], mudwall(21, TZ, WET, 0.24, (0.675, 0.955), bare=0.03, grooves=[(math.radians(-88), 0.020, 0.016), (math.radians(-94), 0.013, 0.010), (math.radians(80), 0.016, 0.010)]), (4, 4, 2040, 640), 'Well_ClayPlaster', 3, 1.9, lambda t: 1 + 0.02 * np.cos(2 * t + 1.1) + 0.016 * np.cos(3 * t))
    gr, around, tint = surround(0.90, edge(1.66, 0.20, 78, WET, 0.34), 0.25, *SHORT, apron(41, WET, 0.98, puddles=((0.22, 0.30), (-0.34, 0.42))), 41, (4, 660, 1000, 1000), 'Well_FieldStone', 2.5); fl = Ground(lambda t: 0.004 + 0 * t, lambda t: 0.76 + 0 * t, bowl(0), (1980, 660, 50, 50), 'Well_FieldStone', 1.5, 0.78, z=0.07); dens = [(ring, 104, 0.07, [(0.62, 1.12)], 0.045), (gr, 80, 0.10, [], None), (around, 80, 0.13, [], None), (fl, 16, 1.0, [], None)]
    for i, (sx, tp, sd, b) in enumerate(((-1, 1.47, 51, 0.12), (1, 1.42, 62, 0.06))):      # the pillars stand beside the curb and lean a little
        shp = square(4.2 + i, 1.15 - 0.08 * i); fd = mudwall(sd, tp, WET, holes=((sx * HX, 0, HZ, 0.075),), foot=0.13, bare=b); R = [(0.315, -0.30), (0.29, 0.0), (0.265, 0.35), (0.245, 0.80), (0.232, 1.15), (0.226, tp - 0.09), (0.205, tp - 0.025), (0.165, tp)]
        pil = Ring(R, fd, (1016 + 470 * i, 660, 460, 880), 'Well_Mudbrick', 1, 1.9, shp, (sx * HX, 0.0))
        lid = Ground(lambda t: 0.004 + 0 * t, lambda t, s=shp: 0.165 * s(t), lambda P, th, t, u, v, c, fd=fd: (lambda F: dict(F, big=0.6 * F['big'] + 0.022 * (1 - t * t)))(fd(P, th, t, u, v, c)), (1016 + 200 * i, 1550, 190, 190), 'Well_Mudbrick', 1.9, 0.21, (sx * HX, 0.0), z=tp, weld=pil); dens += [(pil, 34, 0.075, [(1.35, 2.2)], 0.035), (lid, 0, 0.30, [], None)]
    K = Parts(8); AX = K.limb([(-1.62, 0.02, HZ + 0.005), (-0.9, 0.0, HZ), (0.0, -0.006, HZ - 0.008), (0.9, 0.0, HZ), (1.80, -0.01, HZ - 0.01)], [0.045, 0.050, 0.052, 0.050, 0.043], sides=14, step=0.25, tag='beam', open_=(True, True), knots=4); q = K.r
    # open reel: crossed sticks through the axle at both ends, slats lashed over their ends, the rope wound on them
    RR = 0.185; NS = 6; ends = (-0.46, 0.44); C = V3(0, 0, HZ - 0.006)
    for x in ends:
        for k in range(3): a = TAU * k / 6 + 0.12 + q.uniform(-0.03, 0.03); d = V3(0, math.cos(a), math.sin(a)); o = V3(x + (k - 1) * 0.034, 0, 0); K.limb([C + o - d * (RR + 0.035), C + o, C + o + d * (RR + q.uniform(0.02, 0.05))], [0.017, 0.019, 0.016], sides=8, step=0.2, tag='reel', open_=(True, True), mat=SHEAVE, lob=0.08)
    for k in range(NS):
        a = TAU * k / 6 + 0.12; d = V3(0, math.cos(a), math.sin(a)); r = RR + 0.004; K.limb([C + V3(ends[0] - q.uniform(0.06, 0.11), 0, 0) + d * r, C + V3(0, 0, 0) + d * (r - 0.004), C + V3(ends[1] + q.uniform(0.06, 0.11), 0, 0) + d * r], [0.015, 0.0165, 0.0145], sides=8, step=0.3, tag='reel', open_=(True, True), mat=SHEAVE, lob=0.12)
        for x in ends: K.bind(C + V3(x + (k % 3 - 1) * 0.034, 0, 0) + d * (r - 0.010), np.cross(d, [1.0, 0, 0]) * (1 if k % 2 else -1) + V3(0.9, 0, 0) + d * 0.9, 0.046, 2.3, 0.0042, tails=(0, 0.035) if k in (1, 4) else (0, 0), steps=200)
    rr = 0.0115; hexr = lambda t: (RR + 0.004 + 0.017 + rr) * (0.955 + 0.045 * abs(math.cos(3 * (t - 0.12))) ** 0.6)
    def coil(x0, x1, turns, lift, a0): n = int(turns * 12); return [C + V3(x0 + (x1 - x0) * i / n + 0.003 * math.sin(i * 1.7), math.cos(a0 + TAU * i / 12) * (hexr(a0 + TAU * i / 12) + lift), math.sin(a0 + TAU * i / 12) * (hexr(a0 + TAU * i / 12) + lift)) for i in range(n + 1)]
    c1 = coil(-0.24, 0.17, 16, 0.005, 0.4); c2 = coil(0.165, -0.02, 6.5, 0.028, 0.4 + 16 * TAU); e = c2[-1]; a_end = math.atan2(e[2] - C[2], e[1] - C[1])
    more = [C + V3(e[0], math.cos(t) * (hexr(t) + 0.026), math.sin(t) * (hexr(t) + 0.026)) for t in np.arange(a_end + TAU / 12, (math.ceil(a_end / TAU) + 0.5) * TAU + 0.01, TAU / 12)]; e = more[-1] if more else e
    L = np.r_[c1, c2, more, [e + V3(0, 0, -0.15), V3(e[0], e[1], 0.10)]]; X = settle([L], rr, K.solid(L), steps=170, T=0.45)[0]; cut = int(np.argmax(X[:, 0] > X[:, 0].max() - rr)); K.lay(X[:cut + 1], rr, cap=(True, False), sides=(7, 5, 4, 3)); K.lay(X[cut:], rr, cap=(False, False), sides=(8, 6, 4, 3)); s_ = K.lines[-1]; s_['off'] = K.lines[-2]['off']
    # spokes to turn it by, outside the right pillar; pins and iron bands on the axle; straw stuffed round it where it lies in the mud
    for k in range(2): a = 0.5 + k * math.pi / 2; d = V3(0, math.cos(a), math.sin(a)); o = V3(1.66 + 0.05 * k, 0, -0.004); K.limb([C + o - d * q.uniform(0.33, 0.38), C + o, C + o + d * q.uniform(0.33, 0.38)], [0.017, 0.021, 0.017], sides=9, step=0.2, tag='reel', open_=(True, True), mat=SHEAVE, knots=1)
    for x in (-1.52, 1.575, 1.755): y = AX[np.argmin(np.abs(AX[:, 0] - x))]; r = y[3] * 1.0; K.lathe(y[:3], [1, 0, 0], [(r, -0.014), (r + 0.005, -0.014), (r + 0.005, 0.014), (r, 0.014)], 14, IRON, 'iron', 0.4)
    K.rod([C + V3(-1.45, 0, 0.09), C + V3(-1.45, 0, 0.0), C + V3(-1.45, 0, -0.085)], 0.007); K.nail(C + V3(-1.45, 0, 0.088), [0, 0, 1], 0.013); K.nail(C + V3(1.71, -0.02, 0.012), [0, -0.6, 1], 0.011)
    for sx in (-1, 1):
        for face in (-1, 1):
            for k in range(34): a = q.uniform(0, TAU); d = V3(0, math.cos(a), math.sin(a)); b = V3(sx * HX + face * 0.17, 0, HZ) + d * q.uniform(0.050, 0.066); K.limb([b, b + V3(face * 0.055, 0, 0) + d * 0.004, b + V3(face * q.uniform(0.08, 0.12), 0, 0) + d * q.uniform(0.0, 0.05) + V3(0, q.uniform(-0.02, 0.02), -0.012)], [0.0055, 0.0042, 0.002], sides=3, step=0.06, tag='straw', mat=STRAW, buried=(True, True), lob=0.25)
    finish(dens, K, ['Well_ClayPlaster', 'Well_Mudbrick', 'Well_FieldStone', 'Well_PoplarTimber', 'Well_DrumWood', 'Well_ForgedIron', 'Well_HempRope', 'Well_ReedThatch', 'Well_WoodEnd', 'Well_Terrain'], {WOOD: 'Well_PoplarTimber', END: 'Well_WoodEnd', ROPE: 'Well_HempRope', IRON: 'Well_ForgedIron', SHEAVE: 'Well_DrumWood', STRAW: 'Well_ReedThatch'}, [('Clay', 'Well_ClayPlaster', ['Well_ClayPlaster', 'Well_Mudbrick', 'Well_FieldStone']), ('Ground', 'Well_Terrain', ['Well_Terrain'])], tint=tint)


if WHICH == 'karez':
    # the shaft, the stub of the tunnel, the socket and the ladder keep the places they had: karez pieces dock here and players climb
    WET = math.radians(150); TOP = 0.585; ZF = -6.0; ARCH = [(0, 2.1), (0.32, 2.02), (0.56, 1.78), (0.70, 1.40), (0.74, 0.8), (3, 0.8)]; ax_, az_ = [np.array(x) for x in zip(*ARCH)]
    head = Ring([(1.56, -0.30), (1.53, 0.0), (1.50, 0.26), (1.47, 0.44), (1.43, 0.54), (1.33, 0.585), (1.20, 0.58), (1.10, 0.52), (1.055, 0.38), (1.045, 0.10), (1.05, -0.35), (1.05, -0.62), (1.10, -0.66)], curb(71, TOP, -9, (1.05, 1.49), math.radians(-150), [(math.radians(a), 0.018, d) for a, d in ((-92, 0.014), (-86, 0.010), (84, 0.010))], WET, level=0.32, deep=0.55), (4, 4, 2040, 520), 'Well_Sandstone', 4, 1.95, lambda t: 1 + 0.012 * np.cos(2 * t + 0.4) + 0.010 * np.cos(3 * t + 2.0) + 0.006 * np.cos(5 * t))

    def dug(P, th, s, u, v, coarse):
        """below the stones: earth cut with a short pick, wetter and darker with every metre, a band of pebbles, water seeping at the foot"""
        z = P[:, 2]; n1, n2, n3 = noise(P, 0.9, 81), noise(P, 0.30, 82), noise(P, 0.10, 83); w = P + 0.05 * np.stack([n2, n3, n1], 1); pick = noise(w * (1, 1, 0.42), 0.085, 84); pk = np.abs(pick); ledge = noise(np.c_[P[:, 0] * 0.25, P[:, 1] * 0.25, z], 0.42, 85)
        peb = ss(0.16, 0.04, np.abs(z + 2.25 + 0.25 * n1 + 0.10 * n2)) * ss(-0.35, 0.0, n2) + ss(0.10, 0.03, np.abs(z + 4.1 + 0.2 * n1)) * ss(-0.1, 0.2, n2); damp = ss(-2.6, -5.6, z + 0.9 * n1 + 0.4 * n2 + 0.7 * noise(np.c_[P[:, 0], P[:, 1], z * 0.08], 0.14, 86)); seep = ss(-5.35, -5.85, z + 0.25 * n2 + 0.25 * n1)
        return dict(big=np.clip(0.035 * n1 + 0.020 * n2 + 0.022 * ledge, -0.05, 0.05), relief=0.010 * (0.3 - pk), fine=0.012 * np.minimum(pk, 0.35) * -1 + 0.005 * n3 + 0.002 * noise(P, 0.03, 87) + 0.004 * peb, mask=st3(peb, damp, seep), shade=0.45 + 0.55 * ss(-6.0, -0.6, z))

    TX = [0, 0.32, 0.56, 0.70]; side = lambda z: np.interp(z - ZF, [0, 0.8, 1.4], [0.70, 0.74, 0.70])      # the opening is the tunnel's own profile: both sheets share its edge

    def door(X, T, Q):
        """the opening to the tunnel (towards -y): columns inside it end at its arch, the rows below are left out"""
        X = X.copy(); x = np.abs(1.10 * np.cos(T[0])); fr = np.sin(T[0]) < 0
        for j in np.flatnonzero(fr & (x < 0.72)):
            h = ZF + float(np.interp(x[j], [0, 0.32, 0.56, 0.70], [2.1, 2.02, 1.78, 1.40])); sg = 1 if math.cos(T[0, j]) > 0 else -1; i = int(np.argmax(X[:, j, 2] < h)); edge_ = lambda xx, z: (sg * xx, -math.sqrt(1.10 ** 2 - xx * xx), z)
            X[i, j] = edge_(x[j], h)
            if x[j] < 0.69: X[i + 1:, j] = np.nan
            else:
                for k in range(i + 1, len(X)): z = X[k, j, 2]; X[k, j] = edge_(float(side(max(z, ZF))), z)
        return X

    def columns(nu):
        th = np.linspace(0, TAU, nu + 1)
        for x in TX:
            for sg in (-1, 1): a = math.atan2(-math.sqrt(1.10 ** 2 - x * x), sg * x) % TAU; th[np.argmin(np.abs(th - a))] = a
        return th
    shaft = Ring([(1.10, -0.50), (1.10, -2.5), (1.10, -4.5), (1.10, -6.08)], dug, (4, 530, 1300, 1150), 'Well_Sandstone_Shaft', 4, 1.95, keep=door, cols=columns)
    TT = np.array([(0.7, 0.0), (-0.7, 0.0), (-0.74, 0.8), (-0.7, 1.4), (-0.56, 1.78), (-0.32, 2.02), (0.0, 2.1), (0.32, 2.02), (0.56, 1.78), (0.7, 1.4), (0.74, 0.8), (0.7, 0.0)]); tl = np.r_[0, np.cumsum(np.hypot(*np.diff(TT, axis=0).T))]

    class Tube(Ring):
        """the way out: starts on the shaft's wall, ends exactly on the profile the tunnel pieces dock to"""
        def base(s, th, q):
            p = np.clip(th / TAU, 0, 1) * tl[-1]; x, z = np.interp(p, tl, TT[:, 0]), np.interp(p, tl, TT[:, 1]); a = 0.03; dx, dz = np.interp((p + a) % tl[-1], tl, TT[:, 0]) - np.interp((p - a) % tl[-1], tl, TT[:, 0]), np.interp((p + a) % tl[-1], tl, TT[:, 1]) - np.interp((p - a) % tl[-1], tl, TT[:, 1]); l = np.hypot(dx, dz)
            y0 = -np.sqrt(1.10 ** 2 - x * x); return np.stack([x, y0 + (-4.20 - y0) * q / s.S, ZF + z], -1), np.stack([dz / l, 0 * x, -dx / l], -1), np.full(np.shape(x), tl[-1] / TAU)

    def way(P, th, s, u, v, coarse):
        F = dug(P, th, s, u, v, coarse); e = ss(0.0, 0.35, s) * ss(3.24, 2.85, s); low = ss(ZF + 0.10, ZF + 0.01, P[:, 2] - 0.06 * noise(P, 0.3, 88)); F['big'] = (0.8 * F['big'] - 0.012) * e * (1 - 0.7 * low); F['relief'] = F['relief'] * e; F['mask'] = st3(0 * s, 0.75 + 0 * s, low * 0.95); F['shade'] = 0.55 + 0 * s; return F
    corner = lambda nu: np.unique(np.r_[np.linspace(0, TAU, nu + 1), tl / tl[-1] * TAU].round(6)); tube = Tube([(1, 0), (1, -3.25)], way, (4, 1690, 1300, 350), 'Well_Sandstone_Shaft', 3, 1.95, cols=corner)
    shell = Ring([(1.62, -6.10), (1.62, -3.0), (1.60, -0.25)], lambda P, th, s, u, v, c: dict(big=0 * th, relief=0 * th, fine=0 * th, mask=np.zeros((len(th), 3)), shade=0 * th + 0.5), (2030, 2030, 8, 8), 'TT_Earth', 6, 1.0, keep=None)
    def shellkeep(X, T, Q): X = X.copy(); m = (X[..., 1] < 0) & (np.abs(X[..., 0]) < 1.12) & (X[..., 2] < ZF + 2.45); X[m] = np.nan; return X
    shell.keep = shellkeep
    floor = Ground(lambda t: 0.004 + 0 * t, lambda t: 1.16 + 0 * t, lambda P, th, t, u, v, c: (lambda m, n1, n2: dict(big=0.012 + 0.014 * n2, relief=0.022 * (m - 0.5), fine=0.003 * noise(P, 0.05, 92), mask=st3(0 * t, 0 * t + 0.8, 0.75 + 0.25 * ss(-0.1, 0.2, n1 + 0.5 * n2)), shade=0 * t + 0.6))(mud(u, v, c), noise(P, 0.6, 90), noise(P, 0.2, 91)), (1310, 530, 484, 484), 'Well_Sandstone_Shaft', 1.5, 1.18, z=ZF)
    # hides the hole cut for the shaft: level with the ground out to about 4 m, then down 1.5 m, so that it still closes on a slope of 15 degrees
    gr, around, tint = surround(1.42, edge(2.15, 0.22, 79, WET, 0.25), 0.30, lambda seam: edge(5.1, 0.25, 80, WET, 0.0), lambda d: 0.55 * d ** 1.5 + 4.5 * np.maximum(d - 0.85, 0) ** 2, 1.25, apron(47, WET, 1.52, puddles=((0.12, 0.28),), span=0.6), 47, (1310, 1024, 730, 1014), 'Well_Sandstone_Floor', 3.2)
    K = Parts(17); q = K.r; HZ = 1.93
    for sx in (-1, 1):                                         # trestles: two crooked trunks each, feet dug in beside the stones, crossed and lashed at the top
        P = []
        for sy in (-1, 1):
            a, b = V3(sx * 1.50, sy * 1.02, -0.35), V3(sx * 1.12 + sy * 0.035, -sy * 0.17, 2.26 + q.uniform(-0.05, 0.06)); d = b - a; j = lambda: q.uniform(-0.035, 0.035, 3)
            K.limb([a, a + d * 0.35 + j(), a + d * 0.7 + j() * 0.6, a + d * 0.87, b], [0.078, 0.070, 0.060, 0.056, 0.048], sides=12, step=0.18, tag='post', open_=(False, True), knots=4, buried=(True, False)); P.append((a, d))
        t = 0.86; c = (P[0][0] + P[0][1] * t + P[1][0] + P[1][1] * t) / 2; K.lash(c, P[0][1], P[1][1], r=0.0075, turns=3, front=(sx, 0, 0))
    AX = K.limb([(-1.42, 0.01, HZ + 0.135), (-0.6, 0.0, HZ + 0.125), (0.5, 0.008, HZ + 0.12), (1.72, 0.0, HZ + 0.135)], [0.050, 0.055, 0.055, 0.047], sides=14, step=0.25, tag='beam', open_=(True, True), knots=4); C = V3(0, 0.003, HZ + 0.122)
    RR, ends = 0.165, (-0.50, 0.48)
    for x in ends:                                             # reel: a sawn plank cross at both ends, eight slats
        for k in range(2): a = 0.35 + k * math.pi / 2 + q.uniform(-0.03, 0.03); d = V3(0, math.cos(a), math.sin(a)); o = V3(x + (k - 0.5) * 0.045, 0, 0); K.bar([C + o - d * (RR + 0.055), C + o - d * 0.06, C + o + d * 0.06, C + o + d * (RR + 0.05)], np.cross(d, [1, 0, 0]), 0.085, 0.030, SHEAVE, 'reel', 0.8)
    for k in range(8): a = 0.35 + TAU * k / 8; d = V3(0, math.cos(a), math.sin(a)); K.limb([C + V3(ends[0] - q.uniform(0.05, 0.10), 0, 0) + d * RR, C + d * (RR - 0.003), C + V3(ends[1] + q.uniform(0.05, 0.10), 0, 0) + d * RR], [0.016, 0.018, 0.015], sides=8, step=0.35, tag='reel', open_=(True, True), mat=SHEAVE, lob=0.12); [K.nail(C + V3(x, 0, 0) + d * (RR + 0.014), d, 0.008) for x in ends if k % 2 == 0]
    rr = 0.0135; hexr = lambda t: (RR + 0.017 + rr) * (0.975 + 0.025 * abs(math.cos(4 * (t - 0.35))) ** 0.6); pt = lambda x, t, l: C + V3(x, math.cos(t) * (hexr(t) + l), math.sin(t) * (hexr(t) + l))
    n = 15 * 12; L1 = [pt(-0.30 + 0.43 * i / n, 0.4 + TAU * i / 12, 0.005) for i in range(n + 1)]; a0 = 0.4 + TAU * 15; aE = math.floor((a0 + TAU * 7.6 - math.pi) / TAU) * TAU + math.pi; L2 = [pt(0.125 - 0.030 * (u - a0) / TAU, u, 0.030) for u in np.arange(a0 + TAU / 12, aE - 0.2, TAU / 12)] + [pt(0.125 - 0.030 * (aE - a0) / TAU, aE, 0.028)]; e = L2[-1]; z0 = -1.35
    # its lower end goes through an iron ring and is bound to itself; the hook hangs in the ring
    E = V3(e[0], e[1], z0); K.rod(arc(E + V3(0, 0, -0.046), (0, 1, 0), (0, 0, 1), 0.028, 0, TAU, 22), 0.0060); K.rod([E + V3(0.0, 0, -0.150), E + V3(0, 0, -0.116)] + arc(E + V3(0, 0, -0.088), (0, 0, -1), (-1, 0, 0), 0.020, 0.25, TAU * 0.93, 14), 0.0065); K.rod([E + V3(0, 0, -0.108), E + V3(0, 0, -0.150)] + arc(E + V3(0.036, 0, -0.175), (-1, 0, 0), (0, 0, -1), 0.036, 0.0, 3.7, 12), 0.0085)
    zr = z0 - 0.045; eye = [E + V3(0, 0, 0.30), E + V3(0, 0, 0.10), E + V3(-0.012, 0, 0.03), V3(e[0] - 0.021, e[1], zr + 0.030), V3(e[0] - 0.013, e[1], zr + 0.010), V3(e[0], e[1], zr + 0.003), V3(e[0] + 0.013, e[1], zr + 0.010), V3(e[0] + 0.023, e[1], zr + 0.030), E + V3(0.026, 0, 0.03), E + V3(0.029, 0, 0.10), E + V3(0.030, 0, 0.17)]      # through the ring and back up
    L = np.r_[L1, L2, [e + V3(0, 0, -0.15)], curve(eye, rr)]; X = settle([L], rr, K.solid(L), steps=170, T=0.45)[0]; low = X[X[:, 2].argmin()]; print('eye', (low - E - V3(0, 0, -0.046)).round(3)); assert np.linalg.norm(low - E - V3(0, 0, -0.046)) < 0.028, 'the rope is out of its ring'
    cut = int(np.argmax(X[:, 0] > X[:, 0].max() - rr)); K.lay(X[:cut + 1], rr, cap=(True, False), sides=(6, 5, 4, 3)); K.lay(X[cut:], rr, cap=(False, True), sides=(7, 5, 4, 3)); K.lines[-1]['off'] = K.lines[-2]['off']      # the lower layer is mostly covered
    for zz, w_ in ((0.085, 3.4), (0.145, 2.4)): K.bind(E + V3(0.014, 0, zz), [0.1, 0.05, 1], 0.044, w_, 0.0045, tails=(0, 0.03), steps=140, ropes=True)
    for k in range(2): a = 0.6 + k * math.pi / 2; d = V3(0, math.cos(a), math.sin(a)); o = V3(1.50 + 0.055 * k, 0, 0.012); K.limb([C + o - d * q.uniform(0.42, 0.47), C + o, C + o + d * q.uniform(0.42, 0.47)], [0.019, 0.023, 0.018], sides=9, step=0.2, tag='reel', open_=(True, True), mat=SHEAVE, knots=1)
    for x in (-1.33, 1.42, 1.655): y = AX[np.argmin(np.abs(AX[:, 0] - x))]; r = y[3] * 1.0; K.lathe(y[:3], [1, 0, 0], [(r, -0.015), (r + 0.006, -0.015), (r + 0.006, 0.015), (r, 0.015)], 14, IRON, 'iron', 0.4)
    # ladder to the bottom, two poles and cut sticks tied to them; the frame at the mouth of the tunnel
    for lx in (-0.26, 0.26): K.limb([(lx, 0.88, ZF - 0.04), (lx * 1.02, 0.885, -4.0), (lx * 0.985, 0.875, -2.0), (lx, 0.88, 0.0), (lx, 0.88, 0.70)], [0.040, 0.038, 0.037, 0.034, 0.031], sides=10, step=0.42, tag='rail', open_=(False, True), knots=3, buried=(True, False), lob=0.07)
    z = -5.70
    while z <= 0.50:
        t_ = q.uniform(-0.012, 0.012); K.limb([(-0.335 - q.uniform(0, 0.03), 0.838, z - t_), (0, 0.836, z - 0.004), (0.335 + q.uniform(0, 0.03), 0.838, z + t_)], [0.0215, 0.0235, 0.021], sides=8, step=0.33, tag='rung', open_=(True, True) if z > -2.5 else (False, False), mat=SHEAVE, lob=0.08)
        for lx in (-0.26, 0.26):                               # tied to the pole crosswise where one climbs in, with a single stout turn further down
            sg = 1 if lx > 0 else -1; near = z > -0.7; K.bind([lx, 0.862, z], [sg, 0, 1], 0.074, 2.2 if z > -2.5 else 1.15, 0.0065 if z > -2.5 else 0.0095, tails=(0, 0.06) if near else (0, 0), sides=(6, 5, 4, 0) if near else (5, 4, 3, 0) if z > -2.5 else (4, 3, 3, 0), stray=1.0 if near else 2.2)
            if near: K.bind([lx, 0.862, z], [-sg, 0, 1], 0.082, 1.2, 0.0065, sides=(6, 5, 4, 0))
        z += 0.32
    for sx in (-0.70, 0.70): K.limb([(sx, -4.10, ZF - 0.03), (sx * 0.985, -4.11, ZF + 0.95), (sx * 0.96, -4.10, ZF + 1.93)], [0.068, 0.064, 0.060], sides=11, step=0.4, tag='rail', knots=3, buried=(True, False))
    K.limb([(-0.80, -4.10, ZF + 1.985), (0, -4.105, ZF + 1.99), (0.80, -4.10, ZF + 1.985)], [0.064, 0.066, 0.060], sides=11, step=0.4, tag='rail', open_=(True, True), knots=2)
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(WORK, 'before', NAME + '.fbx')); new = [o for o in bpy.data.objects if o not in old]; G = {}
    for o in new:
        if o.type != 'MESH': print('socket', o.name, [round(x, 3) for x in o.matrix_world.translation], [round(math.degrees(x), 1) for x in o.matrix_world.to_euler()]); continue
        me = o.data; M = np.array(o.matrix_world); V = np.array([v.co[:] for v in me.vertices]) @ M[:3, :3].T + M[:3, 3]; F = np.array([p.vertices[:] for p in me.polygons]); G['c' if o.name.startswith('U') else 'v'] = (V, F, np.array([p.material_index for p in me.polygons]), [m.name.split('.')[0] for m in me.materials], None if o.name.startswith('U') else np.array([me.uv_layers[0].data[i].uv[:] for p in me.polygons for i in p.loop_indices]).reshape(-1, 3, 2))
    for o in new: bpy.data.objects.remove(o)
    V, F, m, nm, U = G['v']; k = m == nm.index('TT_Earth'); F, U = F[k], U[k]; fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); fc = V[F].mean(1); inside = (np.abs(V[F][..., 0]).max(1) < 0.80) & (V[F][..., 2].max(1) < ZF + 2.20) & (V[F][..., 2].min(1) > ZF - 0.09) & (np.abs(fn[:, 1]) < 0.3 * np.linalg.norm(fn, axis=1)); inside |= V[F][..., 1].min(1) > -1.0; F, U = F[~inside], U[~inside]; N = ch_wood.normals(V, F, 0.35); inner = inside; print('tunnel stub', len(F), 'tris, inside', int(inner.sum()))

    def stub(S, i): S.v.append(V); S.f.append(F + S.k); S.u.append(U); S.w.append(np.full(U.shape, 0.998)); S.n.append(N); S.m.append(np.full(len(F), 'TT_Earth')); S.k += len(V)
    finish([(head, 150, 0.075, [(0.86, 1.50)], 0.045), (shaft, 72, 0.20, [], None), (tube, 30, 0.22, [], None), (shell, 30, 2.0, [], None), (floor, 32, 0.12, [], None), (gr, 96, 0.10, [], None), (around, 96, 0.09, [], None)], K, ['Well_Sandstone', 'Well_Poplar', 'Well_Wood', 'Well_Rope', 'Well_Iron', 'TT_Earth', 'Well_Sandstone_Shaft', 'Well_Sandstone_Floor', 'Well_WoodEnd', 'Well_Terrain'], {WOOD: 'Well_Poplar', END: 'Well_WoodEnd', ROPE: 'Well_Rope', IRON: 'Well_Iron', SHEAVE: 'Well_Wood'},
           [('Stone', 'Well_Sandstone', ['Well_Sandstone', 'Well_Sandstone_Shaft', 'Well_Sandstone_Floor', 'TT_Earth']), ('Ground', 'Well_Terrain', ['Well_Terrain'])], [('1', (0.0, -4.20, -5.00), (math.radians(-90.0), 0.0, math.pi))], stub, tint)
