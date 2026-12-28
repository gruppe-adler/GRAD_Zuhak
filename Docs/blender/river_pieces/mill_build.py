"""ClayCompound_WaterMill: an old Afghan mill (asiab) with a lying wheel, after photos of a mill in Bamiyan and of 1879 and the description of the
Hazarajat mills (hazarainternational.com ?p=6795): a low long house at a bank, rubble foot and rough clay, earth roof on brushwood. Behind it (-Y) the
naw, one hollowed willow trunk at 25 degrees (the old ones: about 40; lowered to what the river falls at the west weir, user 2026-12-28), brings the water to the paddle wheel in the low chamber under the floor; it leaves through the foot
of the front wall (+Y = downstream = +Z in the engine). Inside: stones on a clay bench, flour pit, wide hopper on heavy beams with its shaking shoe.
Origin = threshold of the door. The ground falls towards +X: about 1.3 m lower at the outlet. Half of the roof has come down: no interior lighting.
Same way of building as ../clay_houses/ch_latrine.py, helpers from ch_build.py.
  blender --factory-startup -b --python-exit-code 1 --python mill_build.py      then ch_bake.py with CH_HOUSE=WaterMill CH_ZONES=Outside"""
import ast, bpy, json, math, os, sys, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import openvdb as vdb
T0 = time.time(); HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'clay_houses'); RR = os.path.join(HERE, '..', 'rooms_rework'); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, RR, os.path.dirname(os.path.abspath(__file__))]
from rq_noise import *
import rq_qem, ch_wood, rp_rope, rp_extra
from ch_layout import *
ID = 'WaterMill'; H = EXTRA[ID]; NAME = 'ClayCompound_WaterMill'; SEED = H['seed']; OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build', NAME); os.makedirs(OUT, exist_ok=True)
E = os.environ.get; VOX = 0.032; CLIP = 0.28; REP = {}; rng = np.random.RandomState(SEED); OPEN, ROOMS, STAIRS = [], {}, []; exec(compile(open(os.path.join(HERE, 'ch_surface.py'), encoding='utf-8').read(), 'ch_surface', 'exec'))
src = open(os.path.join(HERE, 'ch_build.py'), encoding='utf-8').read(); tree = ast.parse(src)
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('log', 'up3', 'win_', 'boxsd', 'add', 'cut', 'blur', 'edges_of', 'compact', 'biggest', 'smooth_attr', 'vnormals', 'blender_decimate', 'jagged', 'cut_level')], []), 'helpers', 'exec'))
lo, hi = np.array([-4.3, -7.2, -2.15]), np.array([4.3, 2.95, 3.75]); ilo = np.floor(lo / VOX).astype(int); sh = np.ceil(hi / VOX).astype(int) - ilo; ax = [((np.arange(sh[k]) + ilo[k]) * VOX).astype(np.float32) for k in range(3)]; ST = 6
cs = [int(math.ceil(n / ST)) + 2 for n in sh]; CP = np.stack(np.meshgrid(*[((np.arange(cs[k]) * ST + ilo[k]) * VOX).astype(np.float32) for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
W_ = [up3((0.085 * gn(CP, 0.6, SEED + 1 + 2 * k) * (1, 1, .4)[k] + 0.045 * gn(CP, 1.5, SEED + 2 + 2 * k) * (1, 1, .5)[k]).reshape(cs), sh) for k in range(3)]
X = ax[0][:, None, None] + W_[0]; Y = ax[1][None, :, None] + W_[1]; Z_ = ax[2][None, None, :] + W_[2]; Xr, Yr, Zr = np.broadcast_arrays(ax[0][:, None, None], ax[1][None, :, None], ax[2][None, None, :]); g = np.full(tuple(sh), -CLIP, np.float32)
FL0 = 0.0; ZB = -1.95; MX, MY = 1.8, -0.30; LOW = 1.585                       # mill floor; foundation; axis of wheel and stones
add((-3.6, 3.6, -2.2, 2.2, -2.2, 2.42), taper=0.06, rd=0.34)
add((2.42, 2.86, -6.4, -2.0, -2.2, 0.15), taper=0.03, rd=0.12, k=0.10)                                # wing wall that holds the bank beside the chute
add((1.18, 2.60, -6.9, -5.75, -2.2, 3.05 - LOW), taper=0.05, rd=0.18, k=0.10)                               # head of the chute, where the ditch arrives
g2 = np.stack(np.meshgrid(ax[0], ax[1], indexing='ij') + [np.zeros((sh[0], sh[1]), np.float32)], -1).reshape(-1, 3).astype(np.float32); inhouse = (g2[:, 1] > -2.7).astype(np.float32)
topz = (3.4 - inhouse * (1.02 - 0.10 * gn(g2, 0.9, SEED + 21) - 0.05 * gn(g2, 2.4, SEED + 22) + 0.75 * ss(0.1, 1.7, -g2[:, 0] - 2.0 + 0.5 * gn(g2, 0.8, SEED + 23)))).reshape(sh[0], sh[1]); g = np.minimum(g, np.clip((topz[:, :, None] - Zr) * 0.8, -CLIP, CLIP))      # walls washed down where the roof is gone
cut((-3.02, 3.02, -1.62, 1.62, FL0, 4.4), k=0.05, rd=0.22)                                          # the room
sag = (0.10 * gn(g2, 0.55, SEED + 31) + 0.05 * gn(g2, 1.6, SEED + 32) - 0.10 * np.exp(-((g2[:, 0] - 1.2) / 1.2) ** 2 - (g2[:, 1] / 1.3) ** 2)).reshape(sh[0], sh[1])[:, :, None]; edge = (0.35 * gn(g2, 0.9, SEED + 33) + 0.18 * gn(g2, 2.6, SEED + 34)).reshape(sh[0], sh[1])[:, :, None]
def earth(s):                                                  # the roof: a thick soft hide of clay, broken off over the door
    x, y, e, q = Xr[s], Yr[s], edge[s[0], s[1]], sag[s[0], s[1]]; h = 0.32 * np.clip(1 - (np.abs(y) / 2.55) ** 2.8, 0, 1) * np.clip(1 - (np.maximum(x - 2.3, 0) / 1.6) ** 2.4, 0, 1) * (0.55 + 0.45 * ss(-1.0, 0.6, x + 0.75 - e)); d = np.maximum(np.maximum(np.abs(y) - 2.36 - 0.25 * e, x - 3.78 - 0.2 * e), -0.75 + e - x); return np.maximum(np.maximum(Zr[s] - 2.50 - q - h, 2.46 + 0.7 * q - Zr[s]), d * 0.9)
add((-1.6, 4.1, -2.8, 2.8, 2.2, 3.1), sd=earth, k=0.02)
cut((-2.62, -1.58, 1.2, 2.9, FL0, 1.97), k=0.03)                                                    # low doorway in the front
for x in (0.35, 1.05): cut((x, x + 0.24, -2.8, -1.4, 1.36, 1.64), k=0.02, rd=0.03)                   # two small holes for light
def vault(s): u = np.minimum(np.abs(X[s] - MX) / 0.74, 1.3); top_ = np.where(Yr[s] > 1.0, -0.42, -0.24); return np.maximum(boxsd((MX - 0.74, MX + 0.74, -1.55, 3.2, -1.42, -0.2), s, rd=0.04), (Z_[s] - top_ + 0.20 * u ** 2.6) * 0.8)
cut((MX - 0.95, MX + 0.95, -1.7, 2.95, -1.5, -0.1), sd=vault, k=0.04)                               # wheel chamber, out through the foot of the wall
A0_, A1_ = np.array([MX, -6.15, 3.02 - LOW]), np.array([MX, -0.92, -0.98]); AD = (A1_ - A0_) / np.linalg.norm(A1_ - A0_)      # line of the chute
def slot(s): x, y, z = X[s] - A0_[0], Y[s] - A0_[1], Z_[s] - A0_[2]; t = y * AD[1] + z * AD[2]; return np.maximum(np.maximum(np.sqrt(np.maximum(x * x + (y - t * AD[1]) ** 2 + (z - t * AD[2]) ** 2, 1e-9)) - 0.40, Zr[s] + 0.15 - 3 * np.maximum(-1.84 - Yr[s], 0)), -0.5 - t)
cut((MX - 0.6, MX + 0.6, -6.7, -0.9, -1.5, 3.4), sd=slot, k=0.03)                                   # where it goes through the wall and lies on its head
cut((MX - 0.26, MX + 0.26, -7.2, -5.9, 2.72 - LOW, 3.6 - LOW), k=0.04, rd=0.10)                                 # end of the ditch
add((0.98, 2.62, -1.12, 0.52, -0.1, 0.20), k=0.05, rd=0.16)                                         # clay bench under the stones
for b, h in (((0.98, 1.14, 0.45, 1.38), 0.26), ((2.46, 2.62, 0.45, 1.38), 0.26), ((0.98, 2.62, 1.26, 1.42), 0.22)): add((*b, -0.1, h), k=0.04, rd=0.06)      # rim of the flour pit
add((0.42, 0.78, -1.75, -0.75, -0.1, 0.98), k=0.04, rd=0.10); add((0.40, 0.95, -0.70, -0.28, -0.1, 0.36), k=0.04, rd=0.08)      # pier for the hopper's beams, a step up to it
cut((MX - 0.10, MX + 0.10, MY - 0.10, MY + 0.10, -0.5, 0.5), k=0.02, rd=0.05)                       # the shaft's hole
g = np.maximum(g, np.clip(ZB - Zr, -CLIP, CLIP)); g = blur(g, 0.026); log('volume', sh.tolist())
gg = vdb.FloatGrid(); gg.background = CLIP; gg.copyFromArray(-g, ijk=tuple(int(x) for x in ilo)); gg.transform = vdb.createLinearTransform(VOX); pts, quads = gg.convertToQuads(isovalue=0.0); pts = np.asarray(pts, float); quads = np.asarray(quads, np.int64)
F = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]); cr = np.cross(pts[F[:, 1]] - pts[F[:, 0]], pts[F[:, 2]] - pts[F[:, 0]])
if (pts[F].mean(1) * cr).sum() < 0: F = F[:, ::-1]; cr = -cr
c = pts[F].mean(1); nz = cr[:, 2] / np.maximum(np.linalg.norm(cr, axis=1), 1e-12); mg = ((c < (ilo + 3) * VOX) | (c > (ilo + sh - 4) * VOX)).any(1); F = F[~(mg | ((np.abs(c[:, 2] - ZB) < 0.05) & (nz > 0.6)))]; F, dr = biggest(pts, F); P, F = compact(pts, F); ED = edges_of(F); log('surface', len(F), 'dropped', dr)
NS = vnormals(P, F, 14, ED); P32 = P.astype(np.float32); inn = (np.abs(P[:, 0]) < 3.12) & (np.abs(P[:, 1]) < 1.72) & (P[:, 2] > -0.12) & (P[:, 2] < 2.6); under = (np.abs(P[:, 0] - MX) < 0.80) & (P[:, 1] > -1.75) & (P[:, 1] < 2.35) & (P[:, 2] < -0.15); step = np.zeros(len(P), bool)
hh = np.where(inn, shape_inside(P32, NS, SEED) * 0.7, shape_outside(P32, NS, SEED, H) * 0.75) * np.where(step | (np.abs(P[:, 2] - FL0) < 0.10), 0.25, 1); P = P + NS * smooth_attr(hh, F, 5, ED)[:, None]
for lam in (0.5, -0.52): P = smooth_attr(P, F, 1, ED, lam)
D_N = vnormals(P, F, 1, ED); ZN = np.zeros(len(P), int); D_BVH = BVHTree.FromPolygons(P.tolist(), F.tolist()); KW = np.zeros(1)
# ---- charts and atlas: the compounds' own code, one zone
jrim = np.zeros(len(P), bool); e3 = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); ue, k_ = np.unique(e3, axis=0, return_counts=True); jrim[ue[k_ == 1].ravel()] = True; zones = lambda A, B: np.zeros(len(A), int)
seg = src[src.index("M, MF = blender_decimate("):src.index("# ---------------------------------------------------------------------------------------------- 4 joint")].replace("('Outside', 'Inside', 'Cellar')", "('Outside',)").replace("'190000'", "'150000'"); exec(compile(seg, 'charts', 'exec'))
TR = 34000; import hashlib, pickle; key = hashlib.sha1(b''.join(np.asarray(a).tobytes() for a in (M, MF, CH)) + str(TR).encode()).hexdigest()[:16]; KEEP = os.path.join(OUT, 'lods_%s.pkl' % key)      # the reduction takes six minutes: kept as long as the clay stays the same
if os.path.exists(KEEP): LODS = pickle.load(open(KEEP, 'rb')); log('clay unchanged, reduced meshes from', os.path.basename(KEEP))
else:
    lock = np.zeros(len(M), bool); rim = np.zeros(len(M), bool); m = rq_qem.Mesh(M, [tuple(f) for f in MF.tolist()], [(int(q),) * 3 for q in CH], lock, np.ones(len(MF))); m.run(TR, log); ids, F0, K0 = m.out(); LODS = [(F0, K0)]
    for fr, fl_, ql in ((0.45, .25, .10), (0.18, .2, .08), (0.06, .1, .04)):
        Fp, Kp = LODS[-1]; us = np.unique(np.array(Fp)); r = -np.ones(len(M), int); r[us] = np.arange(len(us)); m = rq_qem.Mesh(M[us], r[np.array(Fp)], Kp, rim[us], np.ones(len(Fp))); m.run(int(TR * fr), log, flip=fl_, qual=ql); ids, Fn, Kn = m.out(); LODS.append(([tuple(int(us[v]) for v in f) for f in Fn], Kn))
    pickle.dump(LODS, open(KEEP, 'wb'))
VN = np.zeros((len(M), 3))
for v in np.unique(np.array(LODS[0][0])): VN[v] = D_N[F[D_BVH.find_nearest(Vector(M[v]))[2]]].mean(0)
VN /= np.maximum(np.linalg.norm(VN, axis=1), 1e-9)[:, None]
# ---- wood and stones
W = ch_wood.Wood(SEED); R = W.r; U = R.uniform


def poly(V, F, m, tag, s=1 / 0.8, turn=0):                      # flat-faced part: every face has its own texture place along its longest edge
    V = [np.array(v, float) for v in V]; o = U(0, 4, 2)
    for f in F:
        p = [V[i] for i in f]; e = max(((p[(i + 1) % len(p)] - p[i]) for i in range(len(p))), key=np.linalg.norm); e = e / np.linalg.norm(e); n = np.cross(p[1] - p[0], p[2] - p[0]); n /= max(np.linalg.norm(n), 1e-9); b_ = np.cross(n, e); base = len(W.v); W.v += p; uv = [(o[0] + (q - p[0]) @ b_ * s, o[1] + (q - p[0]) @ e * s) for q in p]
        for k in range(1, len(p) - 1): W.tri((base, base + k, base + k + 1), (uv[0], uv[k], uv[k + 1]), m, tag)


def board(c, a, b, n, la, lb, th, tag='board'):                 # centre, three directions, three sizes
    c, a, b, n = (np.array(q, float) for q in (c, a, b, n)); V = [c + a * la / 2 * i + b * lb / 2 * j + n * th / 2 * k for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]; poly(V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], 4, tag)


def disc(z0, z1, r, hole, tag, wob):                            # a dressed millstone: worn rim, eye in the middle
    n = 40; an = np.linspace(0, 6.28318, n + 1)[:-1]; pr = [(hole, z0), (r - 0.012, z0), (r, z0 + 0.02), (r, z1 - 0.03), (r - 0.03, z1), (hole + 0.02, z1 - 0.012), (hole, z1 - 0.03)]; k_ = 1 + wob * np.sin(3 * an + 1) + 0.5 * wob * np.sin(7 * an); V = [[(np.cos(a) * q * (k_[i] if q > hole + 0.1 else 1), np.sin(a) * q * (k_[i] if q > hole + 0.1 else 1), z) for q, z in pr] for i, a in enumerate(an)]; o = U(0, 3, 2); m = len(pr); base = len(W.v)
    for q in V: W.v += [np.array(x) for x in q]
    le = np.r_[0, np.cumsum([math.hypot(pr[(j + 1) % m][0] - pr[j][0], pr[(j + 1) % m][1] - pr[j][1]) for j in range(m)])]
    for i in range(n):
        for j in range(m):
            q = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)); I = [base + (g % n) * m + h % m for g, h in q]; flat = j in (0, 4)
            uv = [((o[0] + W.v[x][0] / 1.5, o[1] + W.v[x][1] / 1.5) if flat else (o[0] + g / n * 6.28 * r / 1.5, o[1] + le[h] / 1.5)) for x, (g, h) in zip(I, q)]
            for t in ((0, 1, 2), (0, 2, 3)): W.tri(tuple(I[x] for x in t), tuple(uv[x] for x in t), 7, tag)


ROT = []; disc(0.16, 0.36, 0.64, 0.085, 'beam', 0.004); ROT.append(len(W.f)); disc(0.375, 0.59, 0.60, 0.10, 'beam', 0.006);  W.v[:] = [v + np.array([MX, MY, 0]) for v in W.v]      # the runner is a hand thick, its eye as wide as a fist
C0 = np.array([MX, MY, 0]); W.pole(C0 + [0, 0, -1.40], C0 + [0.01, 0, 0.42], 0.045, 0.035, sides=8, segs=5, bend=0.002, tag='post')
for z0, z1, r0, r1 in ((-1.22, -1.08, 0.085, 0.165), (-1.08, -0.84, 0.165, 0.165), (-0.84, -0.60, 0.165, 0.075)): W.pole(C0 + [0, 0, z0], C0 + [0, 0, z1], r0, r1, sides=12, segs=2, bend=0.0, tag='post')      # its egg-shaped hub, cut from mulberry
ROT.append(len(W.f)); board(C0 + [0, 0, -1.40], (0, 1, 0), (1, 0, 0), (0, 0, 1), 1.3, 0.22, 0.10)                              # the bearing plank
ROT.append(len(W.f))
for i in range(14):                                             # paddles, set on a slant; one is broken off short, one is missing
    if i == 8: continue
    a = 6.28318 * i / 14 + U(-.03, .03); d = np.array([math.cos(a), math.sin(a), 0]); t = np.array([-d[1], d[0], 0]); l_ = 0.16 if i == 3 else 0.40 + U(-.015, .015); w_ = np.array([0, 0, 1.0]) * math.cos(0.6) + t * math.sin(0.6); board(C0 + d * (0.13 + l_ / 2) + np.array([0, 0, -0.96]), d, w_, np.cross(d, w_), l_, 0.19, 0.042)
_st = R.get_state()      # the bar through the stone's eye: let into the stone, wedged on the shaft, so that wheel, shaft and runner turn as one
W.pole(C0 + [0.01, 0, 0.40], C0 + [0.01, 0, 0.545], 0.035, 0.030, sides=8, segs=1, bend=0.0, tag='post', open_=(False, True)); a = 0.6; d = np.array([math.cos(a), math.sin(a), 0]); e = np.array([-d[1], d[0], 0])
for k in (-1, 1): board(C0 + d * 0.082 * k + [0.005, 0, 0.492], d, e, (0, 0, 1), 0.115, 0.062, 0.050); board(C0 + e * 0.036 * k + [0.008, 0, 0.512], (0, 0, 1), d, e, 0.075, 0.034, 0.013)
R.set_state(_st); ROT.append(len(W.f))
P0, P1 = A0_ + [0, 0.05, 0.02], A1_ + [0.02, 0, 0]; D = (P1 - P0) / np.linalg.norm(P1 - P0); SX = np.array([1.0, 0, 0]); SX = SX - D * (SX @ D); SX /= np.linalg.norm(SX); SN = np.cross(SX, D); LC = np.linalg.norm(P1 - P0)      # the naw: one willow trunk, hollowed out, its thick end up
flare = lambda f: 1 - min(max(f / 0.24, 0), 1) ** 2 * (3 - 2 * min(max(f / 0.24, 0), 1))      # the root end swells and sits in the clay of the ditch's end, no gap beside it
ro = lambda f: 0.345 - 0.145 * f + 0.085 * flare(f); ri = lambda f: 0.245 - 0.120 * f + 0.100 * flare(f)
NO = 17; cs = lambda f: [(ro(f) * math.cos(q), ro(f) * math.sin(q)) for q in np.linspace(2.98, 6.44, NO)] + [(ri(f) * math.cos(q), ri(f) * math.sin(q) + 0.01) for q in np.linspace(6.40, 3.02, NO - 1)]
nn = 2 * NO - 1; seg = 19; base = len(W.v); U(0, 1, 512); UT = np.random.RandomState(SEED + 5).uniform; o_ = UT(0, 4, 2)      # numbers of its own: the ropes were checked with the beams that the other row gives, so changes to the trunk must not move them
for i in range(seg):
    f = i / (seg - 1); c = P0 + D * LC * f + SX * 0.035 * math.sin(4 * f) - SN * 0.07 * math.sin(3.1 * f)
    for x, y in cs(f): W.v.append(c + SX * (x + UT(-.004, .004)) + SN * (y + UT(-.004, .004)))
per = np.r_[0, np.cumsum([math.dist(cs(0)[k], cs(0)[(k + 1) % nn]) for k in range(nn)])]
for i in range(seg - 1):
    for k in range(nn):
        q = ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)); I = [base + g_ * nn + h_ % nn for g_, h_ in q]; uv = [(o_[0] + per[h_] / 0.8, o_[1] + LC * g_ / (seg - 1) / 0.8) for g_, h_ in q]
        for t in ((0, 1, 2), (0, 2, 3)): W.tri(tuple(I[x] for x in t), tuple(uv[x] for x in t), 4, 'beam')
for i in (0, seg - 1):                                         # its two cut ends: strips between the outer and the inner curve
    for k in range(NO - 2):
        q = [k, k + 1, nn - 2 - k, nn - 1 - k]; I = [base + i * nn + x for x in q]; uv = [(o_[0] + cs(0)[x][0] / .8, o_[1] + cs(0)[x][1] / .8) for x in q]
        for t in ((0, 1, 2), (0, 2, 3)): t = t[::-1] if i == 0 else t; W.tri(tuple(I[x] for x in t), tuple(uv[x] for x in t), 4, 'beam')
    I = [base + i * nn + x for x in (NO - 2, NO - 1, NO)]; uv = [(o_[0], o_[1]), (o_[0] + .05, o_[1]), (o_[0], o_[1] + .05)]; t = (2, 1, 0) if i == 0 else (0, 1, 2); W.tri(tuple(I[x] for x in t), tuple(uv[x] for x in t), 4, 'beam')
TR0 = len(W.v); FT = 0.42; cx = P0 + D * LC * FT + SX * 0.035 * math.sin(4 * FT) - SN * 0.07 * math.sin(3.1 * FT); up1 = SN if SN[2] > 0 else -SN; cb = cx - up1 * (ro(FT) + 0.050)      # a trestle holds it halfway: the trunk lies on a cross bar between two posts, nothing goes through it
W.pole([cb[0] - 0.56, cb[1], cb[2] + 0.012], [cb[0] + 0.58, cb[1] + 0.02, cb[2] - 0.010], 0.056, 0.050, sides=9, segs=5, bend=0.006, tag='post', open_=(True, True))
for sx_ in (-1, 1): W.pole([cb[0] + 0.66 * sx_, cb[1] + 0.115, -1.7], [cb[0] + 0.40 * sx_, cb[1] + 0.112, cb[2] + 0.42 + 0.05 * sx_], 0.066, 0.052, sides=9, segs=6, bend=0.008, tag='post', open_=(False, True)); W.lash((cb[0] + 0.455 * sx_, cb[1] + 0.055, cb[2]), (-0.26 * sx_, 0, cb[2] + 2.12), (1, 0.02, -0.02), turns=3)
TR1 = len(W.v)
# roof: poles over the short span, sticks and brushwood on them, then the earth; over the door it has come down
for i, x in enumerate((-2.75, -2.05, -1.38, -0.62, -0.05, 0.52, 1.10, 1.66, 2.25, 2.82, 3.35)):
    z = 2.345 + 0.02 * U(-1, 1); q = -1 if i % 2 else 1; r_ = U(0.066, 0.082)
    if i == 0: W.pole([x, 1.95, z - 0.62], [x + 0.35, -1.25, 0.06], r_, r_ * 0.8, sides=9, segs=5, bend=0.012, open_=(False, True)); continue
    if i == 1: W.pole([x, -2.55, z - 0.25], [x + 0.05, -0.7, z - 0.32], r_, r_ * 0.95, sides=10, segs=3, bend=0.012, open_=(True, True)); continue
    W.pole([x + U(-.05, .05), -q * (2.62 + U(-.12, .16)), z], [x + U(-.05, .05), q * (2.62 + U(-.12, .16)), z], r_, r_ * 0.82, sides=10, segs=6, bend=0.012, open_=(True, True))
y = -2.45
while y < 2.48: r_ = U(0.014, 0.024); W.pole([3.72 + U(-.15, .15), y + U(-.03, .03), 2.435], [-0.75 + U(-.45, .35), y + U(-.05, .05), 2.437 + U(-.01, .015)], r_, r_ * 0.7, sides=5, segs=4, bend=0.02, tag='cover', open_=(False, False)); y += U(0.06, 0.12)
def twig(p, d, l_, r):                                         # brushwood of the eaves, bent down by its age
    d = np.array(d) / np.linalg.norm(d); e = np.array([0, 0, -1.0]); Q = [np.array(p) + d * l_ * f + e * l_ * 0.45 * f * f for f in (0, 1 / 3, 2 / 3, 1)]; b_ = np.cross(d, e); b_ /= np.linalg.norm(b_); base = len(W.v); o = U(0, 4, 2)
    for i, q in enumerate(Q): c_ = np.cross(b_, d); W.v += [q + (b_ * math.cos(k) + c_ * math.sin(k)) * r * (1 - 0.2 * i) for k in (0, 2.094, 4.189)]
    for i in range(3):
        for k in range(3): I = [base + (i + g_) * 3 + (k + h_) % 3 for g_, h_ in ((0, 0), (0, 1), (1, 1), (1, 0))]; uv = [(o[0] + 0.012 * (k + h_), o[1] + (i + g_) * l_ / 2.4) for g_, h_ in ((0, 0), (0, 1), (1, 1), (1, 0))]; [W.tri(tuple(I[x] for x in t), tuple(uv[x] for x in t), 4, 'twig') for t in ((0, 1, 2), (0, 2, 3))]
    W.tri((base + 9, base + 10, base + 11), ((o[0], o[1]), (o[0] + .01, o[1]), (o[0], o[1] + .01)), 4, 'twig')
for sy_ in (-1, 1):
    for _ in range(330): x = U(-0.75, 3.75); twig((x, sy_ * U(2.0, 2.3), U(2.44, 2.52)), (U(-.45, .45), sy_, U(-.05, .22)), U(0.35, 0.78), U(0.004, 0.010))
for _ in range(170): twig((U(3.35, 3.6), U(-2.2, 2.2), U(2.44, 2.52)), (1, U(-.45, .45), U(-.05, .2)), U(0.3, 0.65), U(0.004, 0.010))
for _ in range(130): twig((U(-0.55, -0.1), U(-1.6, 1.6), U(2.43, 2.50)), (-1, U(-.5, .5), U(-.25, .12)), U(0.35, 0.9), U(0.004, 0.010))      # torn edge over the room
for i, y_ in enumerate((1.72, 1.89, 2.06)): W.pole([-2.98, y_, 2.02], [-1.22, y_ + U(-.02, .02), 2.03], 0.052, 0.045, sides=8, segs=3, bend=0.012, tag='lintel')      # over the doorway
# hopper: heavy beams from the clay pier to two posts, the wide wooden funnel on them, a shoe slung under them
_v = np.array(W.v); _pt = [np.array(q) for q in _v[TR0:TR1]]; _in = 0
for q in _pt: f = float((q - P0) @ D / LC); w = q - (P0 + D * LC * f + SX * 0.035 * math.sin(4 * f) - SN * 0.07 * math.sin(3.1 * f)); _in += (math.hypot(w @ SX, w @ SN) < ro(f) - 0.015) and (w @ up1) < 0.12
log('trestle points inside the trunk', _in, 'of', len(_pt)); REP['trestle_in_trunk'] = int(_in)
BEAMS = []
for y_ in (-1.238, -0.613): BEAMS.append([len(W.f)]); W.pole([0.45, y_, 1.04], [2.86, y_ + 0.03, 1.05], 0.072, 0.060, sides=10, segs=5, bend=0.010, tag='rail', open_=(True, True)); BEAMS[-1].append(len(W.f)); W.pole([2.68, y_, -0.05], [2.68, y_ + 0.01, 0.99], 0.062, 0.055, sides=9, segs=3, bend=0.008, tag='post')
W.pole([0.86, -0.618, 0.30], [0.87, -0.618, 0.99], 0.058, 0.052, sides=9, segs=3, bend=0.008, tag='post')      # on the step: the pier ends before the front beam
H0 = np.array([MX, -0.92, 0]); hop = lambda k, z, e=0.0: [H0 + (-k - e, -k - e, z), H0 + (k + e, -k - e, z), H0 + (k + e, k + e, z), H0 + (-k - e, k + e, z)]; A_, B_, C_, D_ = hop(0.075, 0.86, 0.024), hop(0.47, 1.52, 0.024), hop(0.47, 1.52), hop(0.075, 0.86)
for i in range(4): j = (i + 1) % 4; poly([A_[i], A_[j], B_[j], B_[i], C_[i], C_[j], D_[j], D_[i]], [(0, 1, 2, 3), (3, 2, 5, 4), (4, 5, 6, 7), (7, 6, 1, 0)], 4, 'board')
for i in range(4): j = (i + 1) % 4; a, b = B_[i], B_[j]; d = (b - a) / np.linalg.norm(b - a); board((a + b) / 2 + [0, 0, -0.03], d, (0, 0, 1), np.cross(d, (0, 0, 1)), np.linalg.norm(b - a) + 0.10, 0.075, 0.035)      # rim
S0, S1 = np.array([MX, -1.42, 0.832]), np.array([MX + 0.01, -0.34, 0.675]); d = (S1 - S0) / np.linalg.norm(S1 - S0); up_ = np.cross((1, 0, 0), d); LS = np.linalg.norm(S1 - S0); SHOE = [len(W.f)]; board((S0 + S1) / 2, d, (1, 0, 0), up_, LS, 0.17, 0.022)
[board((S0 + S1) / 2 + np.array([sx_ * 0.085, 0, 0]) + up_ * 0.035, d, up_, (1, 0, 0), LS, 0.09, 0.020) for sx_ in (-1, 1)]; SHOE.append(len(W.f)); RG = rp_rope.Rigging(W)
W.pole([MX + 0.106, -0.46, 0.80], [MX + 0.128, -0.15, 0.585], 0.014, 0.011, sides=6, segs=2, bend=0.01, tag='stick', open_=(True, True)); SHOE.append(len(W.f))      # the clapper: the turning stone knocks it, and it shakes the shoe
for (b0, b1), y_ in zip(BEAMS, (-1.221, -0.596)): z_ = S0[2] + (y_ - S0[1]) * d[2] / d[1]; log('sling', RG.sling((MX, y_, (z_ + 1.05) / 2), (b0, b1), SHOE[:2], (1, 0, 0), d, (0, 1 if y_ > -0.9 else -1, 0)))
LASH = [len(W.f)]; tie = lambda y, x, u_: np.array([MX + x, y, S0[2] + (y - S0[1]) * d[2] / d[1]]) + up_ * u_      # the clapper is tied to the side board: the cord goes over its edge and back through a hole above the floor board
for k, y_ in enumerate((-0.402, -0.393, -0.384)):
    x_ = 0.106 + 0.022 * (y_ + 0.46) / 0.31; e_ = 0.0042; W.cord([tie(y_ + dy, x, u_) for x, u_, dy in ((0.071, 0.050, 0), (0.071, 0.079, 0), (0.077, 0.0845, 0), (0.090, 0.0850, 0.001), (x_, 0.0850, 0.002), (x_ + 0.012, 0.079, 0.002), (x_ + 0.0175, 0.066, 0.002), (x_ + 0.014, 0.046, 0.001), (x_ + 0.002, 0.030, 0), (0.094, 0.022, 0), (0.078, 0.022, 0), (0.071, 0.030, 0))], e_ * (1 + 0.04 * (k - 1)), closed=True)
kn = tie(-0.393, 0.135, 0.079); W.cord([kn + np.array([0.003 * math.sin(2 * f), 0.0095 * math.cos(f), 0.0080 * math.sin(f)]) for f in np.linspace(0, 6.28318, 9)[:-1]], 0.0043, closed=True)
for sd, l_ in ((-1, 0.055), (1, 0.085)): W.cord([kn + np.array([0.004 + 0.012 * f * (2 - f), sd * (0.006 + 0.020 * f), -l_ * f ** 1.3]) for f in np.linspace(0, 1, 7)], 0.0039)
LASH.append(len(W.f)); OS = np.array([MX, -1.221, S0[2] + (-1.221 - S0[1]) * d[2] / d[1]])
WF = ch_wood.arrays(W); shaking = np.zeros(len(WF[1]), bool); shaking[SHOE[0]:SHOE[2]] = shaking[LASH[0]:LASH[1]] = True; turning = np.zeros(len(WF[1]), bool); turning[ROT[0]:ROT[1]] = turning[ROT[2]:ROT[3]] = True      # runner, shaft and hub; paddles and bar. The bearing plank stays
def part(k): u, q = np.unique(WF[1][k], return_inverse=True); return (WF[0][u], q.reshape(-1, 3), WF[2][k], WF[3][k], WF[4][k], WF[5][k])
WL = [rp_rope.joined(a, RG.mesh(i)) for i, a in enumerate(ch_wood.levels(part(~(turning | shaking))))]; H['open_ends'] = W.ends; WA = ch_wood.arrays(W); MATS = [NAME + '_Outside', 'ClayCompound_Wood', 'ClayCompound_WoodEnd', 'ClayCompound_Slab', 'ClayCompound_Rope']; MI = {4: 1, 6: 2, 7: 3, 8: 4}; CORNER = 0.996


def make(name, L, wood):
    Fk = np.array(L[0]); ck = np.array([k[0] for k in L[1]]); u1, u2 = np.zeros((len(Fk), 3, 2)), np.zeros((len(Fk), 3, 2))
    for q in np.unique(ck): i = np.flatnonzero(ck == q); p = uvp(q, M[Fk[i]]); u1[i] = (p + OFFU[q]) / 32.0; u2[i] = p * AT[q, 0] + AT[q, 1:]
    us = np.unique(Fk); r = -np.ones(len(M), int); r[us] = np.arange(len(us)); V_, F_, a1, a2, N_, m_ = [M[us]], [r[Fk]], [u1], [u2], [VN[Fk]], [np.zeros(len(Fk), int)]
    if wood: V_.append(wood[0]); F_.append(wood[1] + len(us)); a1.append(wood[2]); a2.append(np.full((len(wood[1]), 3, 2), CORNER)); N_.append(wood[4]); m_.append(np.array([MI[int(x)] for x in wood[3]]))
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V_).tolist(), [], np.concatenate(F_).tolist()); [me.materials.append(bpy.data.materials.get(x) or bpy.data.materials.new(x)) for x in MATS]; me.polygons.foreach_set('material_index', np.concatenate(m_))
    for n, a in (('Float2', a1), ('Atlas', a2)): me.uv_layers.new(name=n).data.foreach_set('uv', np.concatenate(a).astype(np.float32).ravel())
    me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True; me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.update(); me.normals_split_custom_set(np.concatenate(N_).reshape(-1, 3).tolist()); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sho = part(shaking); REP['shoe'] = rp_extra.model('GZ_WaterMill_01_Shoe', ch_wood.levels((sho[0] - OS,) + sho[1:])); REP['shoe_at'] = OS.round(4).tolist()      # hangs on its rear sling: origin there
rot = part(turning); rot = (rot[0] - C0,) + rot[1:]; REP['rotor'] = rp_extra.model('GZ_WaterMill_01_Rotor', ch_wood.levels(rot)); q = np.hypot(rot[0][:, 0], rot[0][:, 1]); REP['rotor_reach'] = [round(float(q.max()), 3), round(float(rot[0][:, 2].min()), 2), round(float(rot[0][:, 2].max()), 2)]
ctr = lambda f: P0 + D * LC * f + SX * 0.035 * math.sin(4 * f) - SN * 0.07 * math.sin(3.1 * f); wet = lambda f: ri(f) - (0.085 - 0.040 * f)      # shallower the faster it runs
# the water is a real river, laid by GZ_MillWaterPlugin.c: these are its points in the mill's own axes (engine: x, y up, z) and its widths
REP['river'] = [[*[round(float(q), 3) for q in (ctr(f) - up1 * wet(f))[[0, 2, 1]]], round(2.06 * math.sqrt(ri(f) ** 2 - wet(f) ** 2), 3)] for f in (0, 0.08, 0.16, 0.24, 0.4, 0.6, 0.8, 1)]
a, b = ctr(0) - up1 * wet(0), ctr(1.0) - up1 * wet(1.0); REP['chute'] = dict(top=a.round(3).tolist(), foot=b.round(3).tolist(), slope=round(math.degrees(math.atan2(a[2] - b[2], b[1] - a[1])), 2), lip=round(float((ctr(0) - up1 * ri(0))[2]), 3))
obs = [make('%s_LOD%d' % (NAME, i), L, WL[i]) for i, L in enumerate(LODS)]; make('UTM_%s_Clay' % NAME, LODS[1], None); keep = np.isin(WA[5], ['beam', 'post', 'rail', 'lintel', 'board']) & (WA[3] != 8); u_, r_ = np.unique(WA[1][keep], return_inverse=True); q = ch_wood.lighter((WA[0][u_], r_.reshape(-1, 3), WA[2][keep], WA[3][keep], WA[4][keep]), min(1.0, 2600 / keep.sum())); ch_wood.collider((*q[:5], np.array(['beam'] * len(q[1]))), 'UTM_%s_Wood' % NAME); REP['lods'] = [len(o.data.polygons) for o in obs]; REP['box_volumes'] = 0
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
np.savez(os.path.join(OUT, 'state.npz'), P=P, F=F, D_N=D_N, ZN=ZN, stm=step.astype(float), shade=np.where(under, 0.30 + 0.6 * ss(0.8, 2.3, P[:, 1]), np.where(inn, 1 - 0.55 * ss(-1.6, 0.6, P[:, 0]), 1.0)), wet=np.where(under, 0.9 * (1 - ss(-1.15, -0.75, P[:, 2])), np.where((np.abs(P[:, 0] - MX) < 0.36) & (P[:, 1] < -5.7) & (P[:, 2] > 2.5 - LOW), 0.6, 0.0)))
json.dump(REP, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); log('DONE', REP)
# a man must get in: a standing man's cylinder up the steps and beside the stones, measured on the collider's shape (LOD1)
CB = BVHTree.FromPolygons(M.tolist(), [tuple(f) for f in LODS[1][0]]); WLK = {}; ray = lambda o, d: CB.ray_cast(Vector(o), Vector(d))[0]; WLK['doorway width'] = {}
for h in (0.3, 1.0, 1.7): a, b = ray((-2.1, 1.93, h), (-1, 0, 0)), ray((-2.1, 1.93, h), (1, 0, 0)); WLK['doorway width'][str(h)] = round(b[0] - a[0], 2)
a = ray((-2.1, 1.93, 1.0), (0, 0, 1)); WLK['doorway head'] = round(a[2], 2) if a else None; a = ray((1.0, 0.9, 1.2), (0, 0, 1)); WLK['ceiling'] = round(a[2], 2) if a else None; WLK['outlet'] = [round(ray((MX, 2.0, -0.9), v)[k], 2) for v, k in (((0, 0, 1), 2), ((0, 0, -1), 2), ((1, 0, 0), 0), ((-1, 0, 0), 0))]
WC = BVHTree.FromPolygons(np.asarray(q[0]).tolist(), np.asarray(q[1]).tolist()); r_ = []
for x, y in [(-2.1, y) for y in np.arange(3.0, 0.4, -0.1)] + [(x, 0.4) for x in np.arange(-2.0, 0.5, 0.1)]:
    gz = ray((x, y, 0.7), (0, 0, -1)); gz = max(0, gz[2]) if gz else 0; r_.append((round(min(min(T.find_nearest(Vector((x, y, gz + h)))[3] for h in np.arange(0.5, 1.8, 0.1)) for T in (CB, WC)), 2), round(x, 1), round(y, 1), round(gz, 2)))
fl = [(round(x, 2), round(y, 2)) for x in np.arange(-2.9, 2.95, 0.04) for y in np.arange(-1.62, 1.6, 0.04) if (abs(x - MX) > 0.2 or abs(y - MY) > 0.2) and ((h := ray((x, y, 1.2), (0, 0, -1))) is None or h[2] < -0.12)]; WLK['holes in the floor'] = [len(fl), fl[:5]]; WLK['tightest'] = sorted(r_)[:4]; json.dump(WLK, open(os.path.join(OUT, 'walk.json'), 'w'), indent=0); log('walk', WLK)
