"""The loose pieces of the terrace houses, each a small model of its own (after ch_latrine.py: helpers taken from ch_build.py by name):
  Lane     public stair, 2 m wide, one row deep: 17 steps and a landing, from the roof in front up to the next one
  Front    stair along the front of the lowest row: from the ground up to the living floor, landing 1.7 m before the door
  Kerb     2 m of low mud wall for the open edge of a roof path at the end of a row
  Pier     end of a side parapet where the neighbour is missing: 0.6 m of thick wall
Origin on the lower floor (z 0 = ground / roof the stair starts from), front left corner, as the houses.
  CH_SET=terrace blender --factory-startup -b --python-exit-code 1 --python th_parts.py -- Lane      then ch_bake.py with CH_SET=terrace CH_HOUSE=Lane CH_ZONES=Outside CH_RES=0.5"""
import ast, bpy, json, math, os, sys, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import openvdb as vdb
T0 = time.time(); HERE = os.path.dirname(os.path.abspath(__file__)); CHD = os.path.join(HERE, '..', 'clay_houses'); RR = os.path.join(HERE, '..', 'rooms_rework'); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, CHD, RR]; os.environ['CH_SET'] = 'terrace'
from rq_noise import *
import rq_qem
from ch_layout import *
ID = sys.argv[sys.argv.index('--') + 1]; H = EXTRA[ID]; NAME = PREFIX + ID; SEED = H['seed']; OUT = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', NAME); os.makedirs(OUT, exist_ok=True)
E = os.environ.get; VOX = H.get('vox', 0.03); CLIP = 0.28; REP = {}; rng = np.random.RandomState(SEED); OPEN, ROOMS, STAIRS = [], {}, []; exec(compile(open(os.path.join(CHD, 'ch_surface.py'), encoding='utf-8').read(), 'ch_surface', 'exec'))
src = open(os.path.join(CHD, 'ch_build.py'), encoding='utf-8').read(); tree = ast.parse(src)
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('log', 'up3', 'win_', 'boxsd', 'add', 'cut', 'decay', 'blur', 'edges_of', 'compact', 'biggest', 'smooth_attr', 'vnormals', 'blender_decimate', 'jagged', 'cut_level')], []), 'helpers', 'exec'))
bs = H['blocks']; lo = np.array([min(b[2 * k] for b in bs) - (0.9 if 'treads' in H else 0.4) for k in range(3)]); lo[2] = -H['deep']; hi = np.array([max(b[2 * k + 1] for b in bs) + (0.9 if 'treads' in H else 0.4) for k in range(3)]); hi[2] = max([hi[2]] + [t[7] + 0.4 for t in H.get('treads', [])] + [t[8] + 0.4 for t in H.get('ramps', [])]); ilo = np.floor(lo / VOX).astype(int); sh = np.ceil(hi / VOX).astype(int) - ilo
ax = [((np.arange(sh[k]) + ilo[k]) * VOX).astype(np.float32) for k in range(3)]; ST = 6; cs = [int(math.ceil(n / ST)) + 2 for n in sh]; CP = np.stack(np.meshgrid(*[((np.arange(cs[k]) * ST + ilo[k]) * VOX).astype(np.float32) for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
fx0, fx1 = H['fixed']                                             # these side planes touch a neighbour
b_ = ss(0.0, 0.6, np.minimum(CP[:, 0] - fx0, fx1 - CP[:, 0])) if fx0 is not None else 1.0
W_ = [up3(((0.05 * gn(CP, 0.6, SEED + 1 + 2 * k) + 0.03 * gn(CP, 1.5, SEED + 2 + 2 * k)) * (b_ if k < 2 else 0.55)).reshape(cs), sh) for k in range(3)]
X = ax[0][:, None, None] + W_[0]; Y = ax[1][None, :, None] + W_[1]; Z_ = ax[2][None, None, :] + W_[2]; Xr, Yr, Zr = np.broadcast_arrays(ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :]); g = np.full(tuple(sh), -CLIP, np.float32)
for b in bs: add(b, k=H.get('soft', 0.02), rd=H.get('rd', 0.05))
for ox, oy, d, s0, s1, w0, w1, z0, z1, e1 in H.get('ramps', []):      # a slope beside the steps: a channel's floor, a side wall
    q = (1, 0) if d[1] else (0, -1); cs_ = [(ox + d[0] * a + q[0] * b, oy + d[1] * a + q[1] * b) for a in (s0, e1) for b in (w0, w1)]

    def f(s): u = (X[s] - ox) * d[0] + (Y[s] - oy) * d[1]; w = (X[s] - ox) * q[0] + (Y[s] - oy) * q[1]; return np.maximum(np.maximum(np.abs(w - (w0 + w1) / 2) - (w1 - w0) / 2, np.maximum(s0 - u, u - e1)), (Z_[s] - z0 - (z1 - z0) * np.clip((u - s0) / (s1 - s0), 0, 1) - 0.03 * np.sin(2.3 * u)) * 0.85)
    add((min(c[0] for c in cs_), max(c[0] for c in cs_), min(c[1] for c in cs_), max(c[1] for c in cs_), -9, max(z0, z1) + 0.05), sd=f, k=0.04)
for ti, (ox, oy, d, s0, s1, w0, w1, zt, sk, dip) in enumerate(H.get('treads', [])):
    q = (1, 0) if d[1] else (0, -1); wc, hw = (w0 + w1) / 2, (w1 - w0) / 2; cs_ = [(ox + d[0] * a + q[0] * b, oy + d[1] * a + q[1] * b) for a in (s0 - 0.2, s1) for b in (w0, w1)]

    def f(s):                                                     # edge askew and wavy, tread worn hollow, tipping a little forward
        u = (X[s] - ox) * d[0] + (Y[s] - oy) * d[1]; w = (X[s] - ox) * q[0] + (Y[s] - oy) * q[1]; e = (w - wc) / hw
        return np.maximum(np.maximum(s0 + sk * e + 0.022 * np.sin(w * 4.3 + ti * 2.4) + 0.014 * np.sin(w * 9.1 + ti) - u, u - s1), np.maximum(np.abs(w - wc) - hw, (Zr[s] - zt + dip * np.clip(1 - e * e, 0, 1) - 0.05 * np.clip(u - s0 - 0.15, -0.15, 0.1)) * 0.95))
    add((min(c[0] for c in cs_), max(c[0] for c in cs_), min(c[1] for c in cs_), max(c[1] for c in cs_), -9, zt), sd=f, k=0.012)
decay()
if 'worn' in H:                                                   # a top edge that rain has eaten
    g2 = np.stack(np.meshgrid(ax[0], ax[1], indexing='ij') + [np.zeros((sh[0], sh[1]), np.float32)], -1).reshape(-1, 3).astype(np.float32); tz = (H['worn'] - np.abs(0.10 * gn(g2, 0.9, SEED + 21) + 0.07 * gn(g2, 2.2, SEED + 22))).reshape(sh[0], sh[1]); g = np.minimum(g, np.clip((tz[:, :, None] - Zr) * 0.8, -CLIP, CLIP))
g = blur(g, 0.022); log('volume', sh.tolist())
gg = vdb.FloatGrid(); gg.background = CLIP; gg.copyFromArray(-g, ijk=tuple(int(x) for x in ilo)); gg.transform = vdb.createLinearTransform(VOX); pts, quads = gg.convertToQuads(isovalue=0.0); pts = np.asarray(pts, float); quads = np.asarray(quads, np.int64)
F = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]); cr = np.cross(pts[F[:, 1]] - pts[F[:, 0]], pts[F[:, 2]] - pts[F[:, 0]]); c = pts[F].mean(1)
if ((c - c.mean(0)) * cr).sum() < 0: F = F[:, ::-1]
F = F[~((c < (ilo + 3) * VOX) | (c > (ilo + sh - 4) * VOX)).any(1)]; F, dr = biggest(pts, F); P, F = compact(pts, F); ED = edges_of(F); log('surface', len(F), 'dropped', dr)
NS = vnormals(P, F, 8, ED); P32 = P.astype(np.float32); hh = shape_outside(P32, NS, SEED, H) * 0.35; hh = np.where(NS[:, 2] > 0.6, 0.5 * hh, hh)
if fx0 is not None: m = (np.minimum(np.abs(P[:, 0] - fx0), np.abs(P[:, 0] - fx1)) < 0.1) & (np.abs(NS[:, 0]) > 0.6); hh = np.where(m, 0.008 + 0.5 * np.abs(hh), hh)
P = P + NS * smooth_attr(hh, F, 4, ED)[:, None]
for lam in (0.5, -0.52): P = smooth_attr(P, F, 1, ED, lam)
D_N = vnormals(P, F, 1, ED); ZN = np.zeros(len(P), int); D_BVH = BVHTree.FromPolygons(P.tolist(), F.tolist())
jrim = np.zeros(len(P), bool); e3 = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); ue, k_ = np.unique(e3, axis=0, return_counts=True); jrim[ue[k_ == 1].ravel()] = True; zones = lambda A, B: np.zeros(len(A), int)
seg = src[src.index("M, MF = blender_decimate("):src.index("# ---------------------------------------------------------------------------------------------- 4 joint")].replace("('Outside', 'Inside', 'Cellar')", "('Outside',)").replace("'190000'", "'%d'" % (4 * H['tris'])); exec(compile(seg, 'charts', 'exec'))
lock = np.zeros(len(M), bool); rim = np.zeros(len(M), bool); m = rq_qem.Mesh(M, [tuple(f) for f in MF.tolist()], [(int(q),) * 3 for q in CH], lock, np.ones(len(MF))); TR = H['tris']; m.run(TR, log); ids, F0, K0 = m.out(); LODS = [(F0, K0)]
for fr, fl_, ql in ((0.45, .25, .10), (0.18, .2, .08), (0.06, .1, .04)):
    Fp, Kp = LODS[-1]; us = np.unique(np.array(Fp)); r = -np.ones(len(M), int); r[us] = np.arange(len(us)); m = rq_qem.Mesh(M[us], r[np.array(Fp)], Kp, rim[us], np.ones(len(Fp))); m.run(int(TR * fr), log, flip=fl_, qual=ql); ids, Fn, Kn = m.out(); LODS.append(([tuple(int(us[v]) for v in f) for f in Fn], Kn))
VN = np.zeros((len(M), 3))
for v in np.unique(np.array(LODS[0][0])): VN[v] = D_N[F[D_BVH.find_nearest(Vector(M[v]))[2]]].mean(0)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-9)[:, None]; MATS = [NAME + '_Outside']; WL = [None] * 4; WD = None
import ch_wood
SLOT_ = {4: 'ClayCompound_Wood', 5: 'ClayCompound_Mat', 6: 'ClayCompound_WoodEnd', 7: 'ClayCompound_Slab', 8: 'ClayCompound_Rope'}
if H.get('poles'):
    w_ = ch_wood.Wood(SEED); [w_.pole(a, b, r0, r1, sides=8 if r0 > 0.03 else 6, segs=max(2, int(math.dist(a, b) / 0.6)) if r0 > 0.022 else 1, bend=0.014 if math.dist(a, b) < 2.2 else 0.026, tag='rail', open_=op) for a, b, r0, r1, op in H['poles']]
    for c, a, b in H.get('ropes', []): w_.lash(c, a, b)
    WD = ch_wood.arrays(w_); WL = ch_wood.levels(WD); MATS += ['ClayCompound_Wood', 'ClayCompound_WoodEnd'] + ['ClayCompound_Rope'] * ('ropes' in H); REP['wood_tris'] = len(WD[1])


def stone_slabs(sl, lod):
    """flat stones let into the treads, each its own: broken outline, worn rim, slightly dished top.  verts, faces, uv, slot 7, normals"""
    V, F, U, todo = [], [], [], []
    for x, y, hl, hd, an, zt, k in sl:
        n = 14 if lod == 0 else 8; q = np.random.RandomState(SEED + 31 * k); t = np.arange(n) * 2 * np.pi / n + q.uniform(-0.12, 0.12, n) * (8 / n); c, s = np.cos(t), np.sin(t); rad = (np.abs(c) ** 4.5 + np.abs(s) ** 4.5) ** (-1 / 4.5) * q.uniform(0.90, 1.03, n); fate = q.rand()
        o = np.c_[c * rad * hl, s * rad * hd]
        if fate < 0.20: i = int(q.choice([1, 3, 5, 7])) * n // 8; o[i] *= 0.66; o[(i + 1) % n] *= 0.86      # a corner broken off
        if fate > 0.78 and hl > 0.24:                           # cracked right through, the halves have moved
            cx = q.uniform(-0.25, 0.25) * hl; js = [(cx + q.uniform(-0.03, 0.03), v * hd) for v in (-0.9, -0.3, 0.25, 0.9)]
            A = np.array([p for p in o if p[0] < cx - 0.045] + []); B = np.array([p for p in o if p[0] > cx + 0.045]); srt = lambda p: p[np.argsort(np.arctan2(p[:, 1] - p[:, 1].mean(), p[:, 0] - p[:, 0].mean()))]
            todo += [(x, y, srt(np.r_[A, [(u - 0.008, v) for u, v in js]]), an + q.uniform(-.02, .02), zt - q.uniform(0, 0.012), q), (x, y, srt(np.r_[B, [(u + 0.008, v) for u, v in js]]), an + q.uniform(-.03, .03), zt, q)]
        else: todo.append((x, y, o, an, zt, q))
    for x, y, o, an, zt, q in todo:
        n = len(o); ce = o.mean(0); hl, hd = np.abs(o - ce).max(0); tl = q.uniform(-0.012, 0.012, 2); rings = [(ce + (o - ce) * 0.97, -0.10), (o, -0.016), (ce + (o - ce) * (1 - 0.013 / np.array([hl, hd])), 0.0)] + ([(ce + (o - ce) * 0.55, None)] if lod == 0 else []); b = len(V); ca, sa = math.cos(an), math.sin(an); off = q.uniform(0, 8, 2); L_ = []
        for p, z in rings: L_ += [(*u, (0.0 if z is None else z) + (u @ tl if z != -0.10 else 0) + (q.uniform(-0.005, 0.002) if z is None else q.uniform(-0.003, 0.003) if z == 0 else 0)) for u in p]
        L_.append((*ce, float(ce @ tl))); V += [(x + u * ca - w * sa, y + u * sa + w * ca, zt + z) for u, w, z in L_]; pe = np.r_[0, np.cumsum(np.linalg.norm(np.roll(o, -1, 0) - o, axis=1))]
        flat = lambda i: ((L_[i][0]) / 1.3 + off[0], (L_[i][1]) / 1.3 + off[1])
        for g in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n; A, B, C, D_ = g * n + i, g * n + j, (g + 1) * n + j, (g + 1) * n + i; uv = [(pe[i] / 1.3 + off[0], L_[A][2] / 1.3), (pe[i + 1] / 1.3 + off[0], L_[B][2] / 1.3), (pe[i + 1] / 1.3 + off[0], L_[C][2] / 1.3), (pe[i] / 1.3 + off[0], L_[D_][2] / 1.3)] if g == 0 else [flat(e) for e in (A, B, C, D_)]
                F += [(b + A, b + B, b + C), (b + A, b + C, b + D_)]; U += [[uv[0], uv[1], uv[2]], [uv[0], uv[2], uv[3]]]
        g = (len(rings) - 1) * n; m = len(L_) - 1
        for i in range(n): j = (i + 1) % n; F.append((b + g + i, b + g + j, b + m)); U.append([flat(g + i), flat(g + j), flat(m)])
    V, F = np.array(V), np.array(F); return V, F, np.array(U), np.full(len(F), 7), ch_wood.normals(V, F, 0.6)


def join(a, b): return a if b is None else b if a is None else tuple(np.concatenate([x, y + (len(a[0]) if i == 1 else 0)]) for i, (x, y) in enumerate(zip(a[:5], b[:5])))


def make(name, L, wood=None):
    Fk = np.array(L[0]); ck = np.array([k[0] for k in L[1]]); u1, u2 = np.zeros((len(Fk), 3, 2)), np.zeros((len(Fk), 3, 2))
    for q in np.unique(ck): i = np.flatnonzero(ck == q); p = uvp(q, M[Fk[i]]); u1[i] = (p + OFFU[q]) / 32.0; u2[i] = p * AT[q, 0] + AT[q, 1:]
    us = np.unique(Fk); r = -np.ones(len(M), int); r[us] = np.arange(len(us)); P_, F_, N_, m_ = M[us], r[Fk], VN[Fk], np.zeros(len(Fk), int)
    if wood is not None: F_ = np.concatenate([F_, wood[1] + len(P_)]); P_ = np.concatenate([P_, wood[0]]); u1 = np.concatenate([u1, wood[2]]); u2 = np.concatenate([u2, np.full((len(wood[1]), 3, 2), 0.996)]); N_ = np.concatenate([N_, wood[4]]); m_ = np.concatenate([m_, [MATS.index(SLOT_[k]) for k in wood[3]]])
    me = bpy.data.meshes.new(name); me.from_pydata(P_.tolist(), [], F_.tolist()); [me.materials.append(bpy.data.materials.get(x) or bpy.data.materials.new(x)) for x in MATS]; me.polygons.foreach_set('material_index', m_)
    for n, a in (('Float2', u1), ('Atlas', u2)): me.uv_layers.new(name=n).data.foreach_set('uv', a.astype(np.float32).ravel())
    me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True; me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.update(); me.normals_split_custom_set(N_.reshape(-1, 3).tolist()); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


if H.get('slabs'): SB = [stone_slabs(H['slabs'], i) for i in (0, 1)]; MATS.append('ClayCompound_Slab'); WL = [join(w, SB[min(i, 1)]) for i, w in enumerate(WL)]; REP['slab_tris'] = len(SB[0][1])
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
obs = [make('%s_LOD%d' % (NAME, i), L, WL[i]) for i, L in enumerate(LODS)]; make('UTM_%s_Clay' % NAME, LODS[1]); WD and ch_wood.collider(WD, 'UTM_%s_Wood' % NAME)
if H.get('slabs'):
    me = bpy.data.meshes.new('s'); me.from_pydata(SB[1][0].tolist(), [], SB[1][1].tolist()); me.materials.append(bpy.data.materials.get('ClayCompound_Slab')); bpy.context.scene.collection.objects.link(bpy.data.objects.new('UTM_%s_Slab' % NAME, me))
if 1: REP['lods'] = [len(o.data.polygons) for o in obs]; REP['box_volumes'] = 0
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
np.savez(os.path.join(OUT, 'state.npz'), P=P, F=F, D_N=D_N, ZN=ZN, stm=np.zeros(len(P)))
T = BVHTree.FromPolygons(M.tolist(), [tuple(f) for f in LODS[1][0]]); wk = [(x, y) for a, b in zip(H['walk'], H['walk'][1:]) for x, y in np.linspace(a, b, max(2, int(math.dist(a, b) / 0.06))).tolist()] if 'walk' in H else []; zz = [(lambda h: h[0].z if h[0] else None)(T.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1)))) for x, y in wk]
if zz: REP['walk'] = dict(holes=sum(z is None for z in zz), biggest_step=round(max(abs(a - b) for a, b in zip(zz, zz[1:])), 3), starts=round(zz[0], 2), ends=round(zz[-1], 2))
json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); log('DONE', REP)
