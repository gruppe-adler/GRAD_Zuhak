"""Relief and layer masks of a built compound, worked out per texel on LOD0 as it stands in the FBX (no Cycles bake: its ray cast runs on one
core, minutes per map). Texel -> nearest dense surface (normal, wear, curvature) -> ch_surface.py height and mask -> normal in the mesh's own
tangent frame. The relief is as fine as the texel, not as a high poly.
  blender --factory-startup -b --python-exit-code 1 --python ch_bake.py      env CH_HOUSE, CH_RES 1, CH_ZONES Outside,Inside,Cellar
Reads <staging>/build/<name>/state.npz (ch_build.py). Change ch_surface.py and run only this."""
import ast, bpy, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from mathutils import Vector
T0 = time.time(); HERE = os.path.dirname(os.path.abspath(__file__)); RR = os.path.join(HERE, '..', 'rooms_rework'); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, RR]
from rq_noise import *
from ch_layout import *
exec(compile(open(os.path.join(RR, 'rq_clay.py'), encoding='utf-8').read(), 'rq_clay', 'exec')); exec(compile(open(os.path.join(HERE, 'ch_surface.py'), encoding='utf-8').read(), 'ch_surface', 'exec'))
E = os.environ.get; ID = E('CH_HOUSE', '01'); H = HOUSES.get(ID) or EXTRA[ID]; NAME = PREFIX + ID; SEED = H['seed']; OUT = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', NAME); REP = {}; CORNER = 0.996
ROOMS, OPEN = H['rooms'], H['openings']; sx, sy, su = H['socket']; SP = np.array([sx, sy, FLOOR_C + 1.0]); SU = np.array([*su, 0.0]); SL = np.array([-su[1], su[0], 0.0]); WANT = [x for x in E('CH_ZONES', '').split(',') if x]
src = ast.parse(open(os.path.join(HERE, 'ch_build.py'), encoding='utf-8').read())   # helpers shared with the build
exec(compile(ast.Module([n for n in src.body if isinstance(n, ast.FunctionDef) and n.name in ('log', 'door_near', 'tl', 'edges_of', 'smooth_attr', 'vnormals')], []), 'helpers', 'exec'))
CS = dict(BASE); CS.update(STYLES[['TT_Room_Cache', 'TT_Room_Barracks'][(int(ID.split('_')[0], 36) - 1 if len(ID.split('_')[0]) < 3 else 0) % 2]]); CS['seed'] = SEED + 500; CS['bellies'] = 10; CS['belly'] = 0.09; CS['crack'] = 0.78 * CS['crack']
z_ = np.load(os.path.join(OUT, 'state.npz')); P, F, D_N, ZN, stm = [z_[k] for k in ('P', 'F', 'D_N', 'ZN', 'stm')]; P32 = P.astype(np.float32); ED = edges_of(F)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx')); o = bpy.data.objects[NAME + '_LOD0']; me = o.data; me.transform(o.matrix_world); sc = bpy.context.scene
nl = len(me.loops); LV = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', LV); LV = LV.reshape(-1, 3); LP = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', LP); LP = LP.reshape(-1, 3)
LN = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get('vector', LN); LN = LN.reshape(-1, 3, 3); LU = np.empty(nl * 2, np.float32); me.uv_layers['Atlas'].data.foreach_get('uv', LU); LU = LU.reshape(-1, 3, 2).astype(float); LM = np.empty(len(LV), np.int32); me.polygons.foreach_get('material_index', LM)
SLOT = {s: i for i, m in enumerate(me.materials) for s in ('Outside', 'Inside', 'Cellar') if m.name.split('.')[0].endswith(s)}; WK = int(E('CH_WORKERS', '10')); log('loaded', len(F), len(LV))


def save(arr, path, alpha):
    h_, w_ = arr.shape[:2]; q_ = np.ones((h_, w_, 4), np.float32); q_[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255
    im = bpy.data.images.new('s', w_, h_, alpha=alpha); im.colorspace_settings.name = 'Non-Color'
    if alpha: im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(q_.ravel()); sc.view_settings.view_transform = 'Standard'; s = sc.render.image_settings; s.file_format = 'TIFF'; s.color_mode = 'RGBA' if alpha else 'RGB'; s.color_depth = '8'; s.tiff_codec = 'LZW'; im.save_render(path, scene=sc); bpy.data.images.remove(im)


def chunks(f, n, size=150000):
    """f(slice) -> tuple of arrays, over n rows on several cores (numpy lets go of the interpreter)"""
    with ThreadPoolExecutor(WK) as ex: r = list(ex.map(f, [slice(i, min(n, i + size)) for i in range(0, n, size)]))
    return [np.concatenate(x) for x in zip(*r)]


curv = smooth_attr(((smooth_attr(P, F, 6, ED) - P) * D_N).sum(1), F, 2, ED); REP['bake'] = {}
A0 = dict(n=D_N.copy(), curv=curv, keep=1 - np.maximum(0.75 * door_near(P32, -0.05, 0.30) * (np.abs(tl(P)[0]) > 1.7), ss(-0.62, -0.40, tl(P)[0]) * (np.abs(tl(P)[1]) < 1.3) * (np.abs(tl(P)[2]) < 2.8)))
wn = np.zeros(len(P)); st_ = np.zeros(len(P))
for x, y, d, w, h, z, kind in OPEN:
    if kind != 'win': wn = np.maximum(wn, 1 - ss(0.4, 1.8, np.hypot(np.hypot(P[:, 0] - x, P[:, 1] - y), 1.3 * (P[:, 2] - z))))
for x, y, r in H['soot']: st_ = np.maximum(st_, (1 - ss(0.3, r * 1.35, np.hypot(P[:, 0] - x, P[:, 1] - y))) * ss(0.1, 0.5, P[:, 2] + ZO * 0.06) * (P[:, 2] < 3.4))
tp = np.full(len(P), 9.0)
for x0, x1, y0, y1, zr, par in H['bodies']:
    m = (P[:, 0] > x0 - 0.2) & (P[:, 0] < x1 + 0.2) & (P[:, 1] > y0 - 0.2) & (P[:, 1] < y1 + 0.2); a = P[:, 2] - zr - par + 0.1; tp = np.where(m & (np.abs(a) < np.abs(tp)), a, tp)
A0.update(worn=np.maximum(wn, stm * 0.8), soot=st_, top=tp, plaster=np.zeros(len(P)), slump=np.zeros(len(P)), rub=wn * 0.8)
for k, v in (('shade', 1.0), ('wet', 0.0)): A0[k] = z_[k] if k in z_ else np.full(len(P), v)      # latrine: the dark vault, the damp slot

AK = list(A0); AM = np.concatenate([D_N, *[np.asarray(A0[k], float).reshape(len(P), -1) for k in AK if k != 'n']], 1).astype(np.float32); AK = [k for k in AK if k != 'n']
# dense vertices in a 4 cm hash grid, sorted by cell
CELL = 0.045; g0 = P.min(0) - 2 * CELL; gd = np.ceil((P.max(0) - g0) / CELL).astype(np.int64) + 3; gi = np.floor((P - g0) / CELL).astype(np.int64); gk = (gi[:, 0] * gd[1] + gi[:, 1]) * gd[2] + gi[:, 2]; od = np.argsort(gk, kind='stable'); gk = gk[od]
first = np.full(int(gd.prod()) + 1, -1, np.int32); u_, f_, n_ = np.unique(gk, return_index=True, return_counts=True); first[u_] = f_; cnt = np.zeros(len(first), np.uint8); cnt[u_] = np.minimum(n_, 255); Pg, Ag = P32[od], AM[od]


def dense(Q, N):
    """smooth blend of the dense vertices round Q that look the same way: attributes, and the height of that surface over Q"""
    w = np.full(len(Q), 1e-9, np.float32); a = np.zeros((len(Q), Ag.shape[1]), np.float32); h = np.zeros(len(Q), np.float32); c = np.floor((Q - g0) / CELL).astype(np.int64)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                k = np.clip(((c[:, 0] + dx) * gd[1] + c[:, 1] + dy) * gd[2] + c[:, 2] + dz, 0, len(first) - 1); f, n = first[k], cnt[k]
                for j in range(3):
                    m = np.flatnonzero(n > j)
                    if not len(m): break
                    v = f[m] + j; dl = Pg[v] - Q[m]; nn = Ag[v, :3]; ww = np.exp(-(dl * dl).sum(1) / (2 * 0.030 ** 2)) * np.clip((nn * N[m]).sum(1) * 1.5 - 0.15, 0, 1); w[m] += ww; a[m] += Ag[v] * ww[:, None]; h[m] += (dl * N[m]).sum(1) * ww
    lost = w < 1e-6; a /= w[:, None]; a[lost, :3] = N[lost]; h = np.where(lost, 0, h / w); return a, h


def raster(uv, res):
    """texel -> triangle, barycentric; a texel belongs to the triangle that holds its middle (0.6 texel of grace at the rim)"""
    tid = np.full((res, res), -1, np.int32); bc = np.zeros((res, res, 2), np.float32); q = uv * res - 0.5
    d = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1]); lo, hi = np.maximum(np.ceil(q.min(1) - 0.6), 0).astype(int), np.minimum(np.floor(q.max(1) + 0.6), res - 1).astype(int)
    lm = np.stack([np.linalg.norm(q[:, 2] - q[:, 1], axis=1), np.linalg.norm(q[:, 0] - q[:, 2], axis=1), np.linalg.norm(q[:, 1] - q[:, 0], axis=1)], 1)
    for grace in (0.6, 0.0):                                   # the rim first, then the inside over it
        for t in np.flatnonzero(np.abs(d) > 1e-7):
            x = np.arange(lo[t, 0], hi[t, 0] + 1); y = np.arange(lo[t, 1], hi[t, 1] + 1)[:, None]
            if not len(x) or not len(y): continue
            a, b, c = q[t]; w1 = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d[t]; w2 = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d[t]; e = grace * lm[t] / abs(d[t]) + 1e-6
            m = (w1 >= -e[1]) & (w2 >= -e[2]) & (w1 + w2 <= 1 + e[0]); s = (slice(lo[t, 1], hi[t, 1] + 1), slice(lo[t, 0], hi[t, 0] + 1)); tid[s][m] = t; bc[s][m] = np.stack([np.broadcast_to(w1, m.shape), np.broadcast_to(w2, m.shape)], -1)[m]
    return tid, bc


def blur(a, w, r):
    """box blur twice, only over texels in use"""
    a = np.where(w, a, 0).astype(np.float32); n = w.astype(np.float32)
    for _ in range(2):
        for ax in (0, 1):
            for k in (0, 1):
                v = (a, n)[k]; c = np.cumsum(np.pad(v, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)]), axis=ax, dtype=np.float64); L_ = v.shape[ax]; v = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + L_), ax) - np.take(c, np.arange(L_), ax)).astype(np.float32)
                if k: n = v
                else: a = v
    return a / np.maximum(n, 1e-6)


def spread(im, own, steps=(1, 1, 2, 2, 4, 4, 8, 8)):           # colour runs on over the gaps between the charts
    own = own.copy()
    for st in steps:
        for ax, sh in ((0, st), (0, -st), (1, st), (1, -st)):
            o2 = np.roll(own, sh, ax) & ~own
            for a in im: a[o2] = np.roll(a, sh, ax)[o2]
            own |= o2


for zi, (zn, rn, rm_) in enumerate((('Outside', 4096, 2048), ('Inside', 4096, 2048), ('Cellar', *((4096, 2048) if ZO else (2048, 1024))))):
    if WANT and zn not in WANT: continue
    rn = int(rn * float(E('CH_RES', '1'))); tr = np.flatnonzero((LM == SLOT[zn]) & ~(np.abs(LU - CORNER) < 1e-4).all((1, 2))); uv = LU[tr]; V3 = LP[LV[tr]]; N3 = LN[tr]
    # tangent frame as the engine builds it: per corner, averaged over the faces of a vertex inside one chart
    e1, e2 = V3[:, 1] - V3[:, 0], V3[:, 2] - V3[:, 0]; d1, d2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    PU = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]; PV = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]; sg = np.sign(det)
    key = np.concatenate([LV[tr].reshape(-1, 1), np.round(uv.reshape(-1, 2) * 65536), np.repeat(sg, 3)[:, None]], 1).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); T_ = np.repeat(PU / np.maximum(np.linalg.norm(PU, axis=1), 1e-12)[:, None], 3, 0); n_ = N3.reshape(-1, 3); T_ = T_ - n_ * (T_ * n_).sum(1)[:, None]
    ac = np.stack([np.bincount(inv, T_[:, k]) for k in range(3)], 1)[inv]; ac -= n_ * (ac * n_).sum(1)[:, None]; T3 = (ac / np.maximum(np.linalg.norm(ac, axis=1), 1e-9)[:, None]).reshape(-1, 3, 3)
    tid, bc = raster(uv, rn); own = tid >= 0; yx = np.flatnonzero(own.ravel()); t = tid.ravel()[yx]; w = bc.reshape(-1, 2)[yx]; w = np.stack([1 - w.sum(1), w[:, 0], w[:, 1]], 1).astype(np.float32); log(zn, 'texels', len(yx), 'of', rn * rn)

    def one(s):
        ww, tt = w[s][..., None], t[s]; Q = (V3[tt] * ww).sum(1).astype(np.float32); N = (N3[tt] * ww).sum(1); N /= np.linalg.norm(N, axis=1)[:, None]; a, h0 = dense(Q, N); dn = a[:, :3] / np.maximum(np.linalg.norm(a[:, :3], axis=1), 1e-6)[:, None]
        A = {k: a[:, 3 + i] for i, k in enumerate(AK)}; A['n'] = dn; P3 = Q + N * h0[:, None]
        if zi == 1:                                            # an upper room is painted like one on the ground
            for x0, x1, y0, y1, zf in H.get('lift', []): m = (P3[:, 0] > x0) & (P3[:, 0] < x1) & (P3[:, 1] > y0) & (P3[:, 1] < y1) & (P3[:, 2] > zf - 0.25); P3[m, 2] -= zf - 0.2
        if zi == 0: hh, mk = detail_outside(P3 + np.array([0, 0, ZO], np.float32), dn, A, SEED, H)
        elif zi == 1: hh, mk = detail_inside(P3, dn, A, SEED)
        else: hh, mk = clay_detail(P3 - np.array([0, 0, FLOOR_C], np.float32), dn, A, CS); mk = mk * A['keep'][:, None]
        mk = np.stack([mk[:, 0] * (1 - A['wet']), mk[:, 1] * (1 - A['wet']), np.maximum(mk[:, 2], A['wet'])], 1); return (hh * A['keep']).astype(np.float32), mk.astype(np.float32), dn.astype(np.float32), A['curv'], A['shade'].astype(np.float32)
    hh, mk, dn, cv, shd = chunks(one, len(yx)); log(zn, 'relief rms mm', round(float(hh.std() * 1000), 1))
    im = np.zeros((rn, rn), np.float32); im.ravel()[yx] = hh; spread([im], own, (1,)); o1 = own.copy(); [o1.__ior__(np.roll(own, s_, a_)) for a_ in (0, 1) for s_ in (1, -1)]
    sm, n_s = im.copy(), np.full_like(im, 1.0)                  # a crack one texel wide would show its steps: soften by half a texel
    for ax in (0, 1):
        a_, b_ = np.zeros_like(im), np.zeros_like(im)
        for sh, k_ in ((0, 0.5), (1, 0.25), (-1, 0.25)): o_ = np.roll(own, sh, ax); a_ += np.where(o_, np.roll(sm, sh, ax), 0) * k_; b_ += o_ * np.float32(k_)
        sm = np.where(own, a_ / np.maximum(b_, 1e-6), sm)
    im = sm; hh = im.ravel()[yx]
    g = []
    for ax in (1, 0):                                          # slope along u and v, one-sided at a chart's rim
        f, b = np.roll(im, -1, ax), np.roll(im, 1, ax); of, ob = np.roll(own, -1, ax), np.roll(own, 1, ax); g.append((np.where(of, f - im, 0) + np.where(ob, im - b, 0)) / np.maximum(of.astype(np.float32) + ob, 1)); 
    gu, gv = [x.ravel()[yx] * rn for x in g]                    # metres per unit of uv

    def two(s):
        ww, tt = w[s][..., None], t[s]; N = (N3[tt] * ww).sum(1); N /= np.linalg.norm(N, axis=1)[:, None]; T = (T3[tt] * ww).sum(1); B = np.cross(N, T) * sg[tt][:, None]; pu, pv = PU[tt], PV[tt]
        a, b, c = (pu * pu).sum(1), (pu * pv).sum(1), (pv * pv).sum(1); D = np.maximum(a * c - b * b, 1e-12); gr = pu * ((c * gu[s] - b * gv[s]) / D)[:, None] + pv * ((a * gv[s] - b * gu[s]) / D)[:, None]
        n = dn[s] - gr; q = np.stack([(n * T).sum(1), (n * B).sum(1), (n * N).sum(1)], 1); q[:, 2] = np.maximum(q[:, 2], 0.05); q /= np.linalg.norm(q, axis=1)[:, None]; return (q.astype(np.float32),)
    q, = chunks(two, len(yx)); x, y = q[:, 0], q[:, 1]; rad = np.hypot(x, y); k = np.minimum(1, 0.88 / np.maximum(rad, 1e-6))
    px = float(np.median(np.sqrt(np.abs(det) * rn * rn / np.maximum(np.linalg.norm(np.cross(e1, e2), axis=1), 1e-12)))); r1, r2 = max(1, int(0.012 * px)), max(3, int(0.045 * px))    # shade in cracks and hollows: two reaches
    ao = 1 - np.clip((blur(im, own, r1).ravel()[yx] - hh) / 0.010, 0, 1) * 0.45 - np.clip((blur(im, own, r2).ravel()[yx] - hh) / 0.030, 0, 1) * 0.45; ao *= 1 - 0.35 * ss(0.002, 0.020, cv); ao = np.clip(ao, 0.2, 1) * shd
    nmo = np.zeros((rn, rn, 4), np.float32); nmo[...] = (0.5, 0.5, 0, 1); nmo.reshape(-1, 4)[yx] = np.stack([0.5 + 0.5 * x * k, 0.5 - 0.5 * y * k, 0 * x, ao], 1); ms = np.zeros((rn, rn, 3), np.float32); ms.reshape(-1, 3)[yx] = mk; spread([nmo, ms], own)
    c_ = int(rn * (1 - 0.0085)); nmo[c_:, c_:] = (0.5, 0.5, 0, 1); ms[c_:, c_:] = 0; ms = ms.reshape(rn // 2, 2, rn // 2, 2, 3).mean((1, 3))
    REP[zn] = dict(res=rn, px_per_m=round(px), tilt_mean_deg=round(float(np.degrees(np.arcsin(np.clip(rad, 0, 1))).mean()), 1), ao=round(float(ao.mean()), 2), mask=[round(float(mk[:, i].mean()), 3) for i in range(3)], rms_mm=round(float(hh.std() * 1000), 1))
    save(nmo, os.path.join(OUT, '%s_%s_NMO.tif' % (NAME, zn)), True); save(ms, os.path.join(OUT, '%s_%s_MASK.tif' % (NAME, zn)), False); log(zn, REP[zn])
json.dump(REP, open(os.path.join(OUT, 'bake.json'), 'w'), indent=1); log('DONE')
