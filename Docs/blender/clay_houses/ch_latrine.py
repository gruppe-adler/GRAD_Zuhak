"""ClayCompound_Latrine: the small raised latrine of an Afghan compound. Four steps, a squatting slot in a mud floor over a dry vault, no roof, a hole
at the back through which the dried waste is dug out for the fields. After the compounds' own builder (its helpers are taken from ch_build.py).
  blender --factory-startup -b --python-exit-code 1 --python ch_latrine.py      then ch_bake.py with CH_HOUSE=Latrine CH_ZONES=Outside CH_RES=0.5"""
import ast, bpy, json, math, os, sys, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import openvdb as vdb
T0 = time.time(); HERE = os.path.dirname(os.path.abspath(__file__)); RR = os.path.join(HERE, '..', 'rooms_rework'); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, RR]
from rq_noise import *
import rq_qem, ch_wood
from ch_layout import *
ID = 'Latrine'; H = EXTRA[ID]; NAME = 'ClayCompound_Latrine'; SEED = H['seed']; OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build', NAME); os.makedirs(OUT, exist_ok=True)
E = os.environ.get; VOX = 0.026; CLIP = 0.28; REP = {}; rng = np.random.RandomState(SEED); OPEN, ROOMS, STAIRS = [], {}, []; exec(compile(open(os.path.join(HERE, 'ch_surface.py'), encoding='utf-8').read(), 'ch_surface', 'exec'))
src = open(os.path.join(HERE, 'ch_build.py'), encoding='utf-8').read(); tree = ast.parse(src)
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('log', 'up3', 'win_', 'boxsd', 'add', 'cut', 'blur', 'edges_of', 'compact', 'biggest', 'smooth_attr', 'vnormals', 'blender_decimate', 'jagged', 'cut_level')], []), 'helpers', 'exec'))
lo, hi = np.array([-1.9, -1.45, -1.35]), np.array([1.9, 3.30, 3.65]); ilo = np.floor(lo / VOX).astype(int); sh = np.ceil(hi / VOX).astype(int) - ilo; ax = [((np.arange(sh[k]) + ilo[k]) * VOX).astype(np.float32) for k in range(3)]; ST = 6
cs = [int(math.ceil(n / ST)) + 2 for n in sh]; CP = np.stack(np.meshgrid(*[((np.arange(cs[k]) * ST + ilo[k]) * VOX).astype(np.float32) for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
W_ = [up3((0.085 * gn(CP, 0.6, SEED + 1 + 2 * k) * (1, 1, .4)[k] + 0.045 * gn(CP, 1.5, SEED + 2 + 2 * k) * (1, 1, .5)[k]).reshape(cs), sh) for k in range(3)]
X = ax[0][:, None, None] + W_[0]; Y = ax[1][None, :, None] + W_[1]; Z_ = ax[2][None, None, :] + W_[2]; Xr, Yr, Zr = np.broadcast_arrays(ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :]); g = np.full(tuple(sh), -CLIP, np.float32)
FL0 = 0.75; ZB = -0.90                                           # squatting floor; foundation 0.9 m deep, so that it also stands on a slope
add((-1.34, 1.34, -0.95, 1.72, -1.2, 3.15), taper=0.035, rd=0.24)
for i in range(4): add((-0.84 + 0.03 * i, 0.76, 1.52, 1.72 + 0.29 * (4 - i), -1.2, FL0 / 4 * (i + 1) - 0.02), k=0.035, rd=0.10)      # steps up to the door
g2 = np.stack(np.meshgrid(ax[0], ax[1], indexing='ij') + [np.zeros((sh[0], sh[1]), np.float32)], -1).reshape(-1, 3).astype(np.float32)
topz = (3.06 + 0.10 * gn(g2, 0.9, SEED + 21) + 0.05 * gn(g2, 2.4, SEED + 22) - 0.16 * ss(0.8, 1.3, g2[:, 0])).reshape(sh[0], sh[1]); g = np.minimum(g, np.clip((topz[:, :, None] - Zr) * 0.8, -CLIP, CLIP))
cut((-1.06, 1.06, -0.69, 1.44, FL0, 3.9), k=0.05, rd=0.14)                                           # the cabin, no roof
cut((-0.72, 0.64, 1.30, 2.05, FL0, 3.9), k=0.07)                                                     # its doorway, open above
cut((-0.70, 0.70, -0.62, 0.62, -0.16, 0.50), k=0.06, rd=0.16)                                        # the vault
cut((0.02, 0.20, -0.30, 0.14, 0.3, 1.0), k=0.02, rd=0.06)                                            # the slot
for x in (-0.115, 0.335): add((x - 0.085, x + 0.085, -0.22, 0.12, FL0 - 0.05, FL0 + 0.085), k=0.02, rd=0.05)   # two ledges for the feet
cut((-0.24, 0.30, -1.25, -0.5, 0.02, 0.44), k=0.05, rd=0.0)                                          # the port behind
g = np.maximum(g, np.clip(ZB - Zr, -CLIP, CLIP)); g = blur(g, 0.026); log('volume', sh.tolist())
gg = vdb.FloatGrid(); gg.background = CLIP; gg.copyFromArray(-g, ijk=tuple(int(x) for x in ilo)); gg.transform = vdb.createLinearTransform(VOX); pts, quads = gg.convertToQuads(isovalue=0.0); pts = np.asarray(pts, float); quads = np.asarray(quads, np.int64)
F = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]); cr = np.cross(pts[F[:, 1]] - pts[F[:, 0]], pts[F[:, 2]] - pts[F[:, 0]])
if (pts[F].mean(1) * cr).sum() < 0: F = F[:, ::-1]; cr = -cr
c = pts[F].mean(1); nz = cr[:, 2] / np.maximum(np.linalg.norm(cr, axis=1), 1e-12); mg = ((c < (ilo + 3) * VOX) | (c > (ilo + sh - 4) * VOX)).any(1); F = F[~(mg | ((np.abs(c[:, 2] - ZB) < 0.05) & (nz > 0.6)))]; F, dr = biggest(pts, F); P, F = compact(pts, F); ED = edges_of(F); log('surface', len(F), 'dropped', dr)
NS = vnormals(P, F, 14, ED); P32 = P.astype(np.float32); inn = (np.abs(P[:, 0]) < 1.13) & (P[:, 1] > -0.80) & (P[:, 1] < 1.52); vault = inn & (P[:, 2] < 0.56); step = (P[:, 1] > 1.67) & (P[:, 2] < 0.8)
hh = np.where(inn, shape_inside(P32, NS, SEED) * 0.7, shape_outside(P32, NS, SEED, H) * 0.75) * np.where(step | (np.abs(P[:, 2] - FL0) < 0.10), 0.25, 1); P = P + NS * smooth_attr(hh, F, 5, ED)[:, None]
for lam in (0.5, -0.52): P = smooth_attr(P, F, 1, ED, lam)
D_N = vnormals(P, F, 1, ED); ZN = np.zeros(len(P), int); D_BVH = BVHTree.FromPolygons(P.tolist(), F.tolist()); KW = np.zeros(1)
# ---- charts and atlas: the compounds' own code, one zone
jrim = np.zeros(len(P), bool); e3 = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); ue, k_ = np.unique(e3, axis=0, return_counts=True); jrim[ue[k_ == 1].ravel()] = True; zones = lambda A, B: np.zeros(len(A), int)
seg = src[src.index("M, MF = blender_decimate("):src.index("# ---------------------------------------------------------------------------------------------- 4 joint")].replace("('Outside', 'Inside', 'Cellar')", "('Outside',)").replace("'190000'", "'90000'"); exec(compile(seg, 'charts', 'exec'))
lock = np.zeros(len(M), bool); rim = np.zeros(len(M), bool); m = rq_qem.Mesh(M, [tuple(f) for f in MF.tolist()], [(int(q),) * 3 for q in CH], lock, np.ones(len(MF))); TR = 20000; m.run(TR, log); ids, F0, K0 = m.out(); LODS = [(F0, K0)]
for fr, fl_, ql in ((0.45, .25, .10), (0.18, .2, .08), (0.06, .1, .04)):
    Fp, Kp = LODS[-1]; us = np.unique(np.array(Fp)); r = -np.ones(len(M), int); r[us] = np.arange(len(us)); m = rq_qem.Mesh(M[us], r[np.array(Fp)], Kp, rim[us], np.ones(len(Fp))); m.run(int(TR * fr), log, flip=fl_, qual=ql); ids, Fn, Kn = m.out(); LODS.append(([tuple(int(us[v]) for v in f) for f in Fn], Kn))
VN = np.zeros((len(M), 3))
for v in np.unique(np.array(LODS[0][0])): VN[v] = D_N[F[D_BVH.find_nearest(Vector(M[v]))[2]]].mean(0)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-9)[:, None]
# ---- wood: a stick for the curtain, a crooked lintel over the port
W = ch_wood.Wood(SEED); W.pole([-1.16, 1.57, 2.90], [1.14, 1.60, 2.87], 0.030, 0.024, sides=8, segs=5, bend=0.015, tag='curtain')      # 2.1 m over the floor and not in the collider: nobody hits his head
for i, y in enumerate((-0.98, -0.88)): W.pole([-0.52 + 0.06 * i, y + 0.02, 0.485], [0.56 - 0.05 * i, y, 0.475], 0.043, 0.036, sides=9, segs=4, bend=0.03, tag='lintel', open_=(i == 0, i == 0))
WL = ch_wood.levels(ch_wood.arrays(W)); H['open_ends'] = W.ends; WA = ch_wood.arrays(W); MATS = [NAME + '_Outside', 'ClayCompound_Wood', 'ClayCompound_WoodEnd']; MI = {4: 1, 6: 2}; CORNER = 0.996


def make(name, L, wood):
    Fk = np.array(L[0]); ck = np.array([k[0] for k in L[1]]); u1, u2 = np.zeros((len(Fk), 3, 2)), np.zeros((len(Fk), 3, 2))
    for q in np.unique(ck): i = np.flatnonzero(ck == q); p = uvp(q, M[Fk[i]]); u1[i] = (p + OFFU[q]) / 32.0; u2[i] = p * AT[q, 0] + AT[q, 1:]
    us = np.unique(Fk); r = -np.ones(len(M), int); r[us] = np.arange(len(us)); V_, F_, a1, a2, N_, m_ = [M[us]], [r[Fk]], [u1], [u2], [VN[Fk]], [np.zeros(len(Fk), int)]
    if wood: V_.append(wood[0]); F_.append(wood[1] + len(us)); a1.append(wood[2]); a2.append(np.full((len(wood[1]), 3, 2), CORNER)); N_.append(wood[4]); m_.append(np.array([MI[int(x)] for x in wood[3]]))
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V_).tolist(), [], np.concatenate(F_).tolist()); [me.materials.append(bpy.data.materials.get(x) or bpy.data.materials.new(x)) for x in MATS]; me.polygons.foreach_set('material_index', np.concatenate(m_))
    for n, a in (('Float2', a1), ('Atlas', a2)): me.uv_layers.new(name=n).data.foreach_set('uv', np.concatenate(a).astype(np.float32).ravel())
    me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True; me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.update(); me.normals_split_custom_set(np.concatenate(N_).reshape(-1, 3).tolist()); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


for o in list(bpy.data.objects): bpy.data.objects.remove(o)
obs = [make('%s_LOD%d' % (NAME, i), L, WL[i]) for i, L in enumerate(LODS)]; make('UTM_%s_Clay' % NAME, LODS[1], None); ch_wood.collider(WA, 'UTM_%s_Wood' % NAME); REP['lods'] = [len(o.data.polygons) for o in obs]; REP['box_volumes'] = 0
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
np.savez(os.path.join(OUT, 'state.npz'), P=P, F=F, D_N=D_N, ZN=ZN, stm=step.astype(float), shade=np.where(vault, 0.22 + 0.5 * ss(-0.62, -0.9, P[:, 1]), 1.0), wet=np.where(vault, 1.0, np.where(inn & (np.hypot(P[:, 0] - 0.11, P[:, 1] + 0.08) < 0.42) & (P[:, 2] < 0.95), 0.55, 0.0)))
json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); log('DONE', REP)
# how wide the emptying port really came out (the clay is crooked): ch_flap.py builds to these numbers
def ray(o, d): h = D_BVH.ray_cast(Vector(o), Vector(d)); return h[0]
PT = {}
for y in (-0.94, -0.90, -0.86, -0.80): PT['%.2f' % y] = [[round(ray((0.03, y, z), (-1, 0, 0))[0], 3) if ray((0.03, y, z), (-1, 0, 0)) else None, round(ray((0.03, y, z), (1, 0, 0))[0], 3) if ray((0.03, y, z), (1, 0, 0)) else None] for z in (0.10, 0.23, 0.36)] + [[round(ray((x, y, 0.23), (0, 0, -1))[2], 3) if ray((x, y, 0.23), (0, 0, -1)) else None, round(ray((x, y, 0.23), (0, 0, 1))[2], 3) if ray((x, y, 0.23), (0, 0, 1)) else None] for x in (-0.15, 0.03, 0.2)]
PT['face'] = [[round(ray((x, -2, z), (0, 1, 0))[1], 3) for x in (-0.45, 0.03, 0.5)] for z in (0.1, 0.3, 0.55)]; PT['vault floor'] = [round(ray((x, y, 0.3), (0, 0, -1))[2], 3) for x, y in ((0.11, -0.08), (-0.4, -0.08), (0.45, -0.1), (0.1, 0.4), (0.1, -0.45))]
json.dump(PT, open(os.path.join(OUT, 'port.json'), 'w'), indent=0); log('port', PT)
# a man must get in: free width of the doorway and of the room, and a standing man's cylinder up the steps to the slot, measured on the collider's shape (LOD1)
CB = BVHTree.FromPolygons(M.tolist(), [tuple(f) for f in LODS[1][0]]); WLK = {}
def span(y, z, xs=-0.04): a, b = CB.ray_cast(Vector((xs, y, z)), Vector((-1, 0, 0)))[0], CB.ray_cast(Vector((xs, y, z)), Vector((1, 0, 0)))[0]; return round(b[0] - a[0], 2) if a and b else None
WLK['doorway width'] = {('%.2f' % h): min(filter(None, (span(y, FL0 + h) for y in (1.50, 1.58, 1.66)))) for h in (0.3, 0.8, 1.3, 1.8)}; WLK['room width'] = [span(y, FL0 + 1.0) for y in (-0.3, 0.4, 1.0)]
r_ = []
for y in np.arange(3.0, 0.0, -0.05):
    x = -0.04; gz = CB.ray_cast(Vector((x, y, FL0 + 0.6)), Vector((0, 0, -1)))[0]; gz = max(0, gz[2]) if gz else 0
    r_.append(min(CB.find_nearest(Vector((x, y, gz + h)))[3] for h in np.arange(0.55, 1.95, 0.1)))
WLK['free radius on the way in'] = round(min(r_), 2); json.dump(WLK, open(os.path.join(OUT, 'walk.json'), 'w'), indent=0); log('walk', WLK)
