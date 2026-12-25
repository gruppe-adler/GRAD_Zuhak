"""The two canopies at the fuel station: Bamiyan_FuelCanopy_Blue (synthetic tarpaulin that falls over all four sides) and Bamiyan_FuelCanopy_Gray (cotton canvas, open gables,
corners drawn to the posts). Poplar poles lashed together; the cloth falls onto them (fc_cloth.py), cords go through its eyelets and round the posts and are pulled tight
against the real wood (we_rope.py of the wells), guy ropes are clove-hitched to the corner posts and to pegs in the ground.
  blender --factory-startup -b --python-exit-code 1 --python fc_build.py -- blue|gray      -> <staging>/build/<name>/ (two fbx: _Frame = wood, lashings, colliders; _Cloth = roof with bones that the wind moves; MASK and NMO as .npy, report)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'wells')]
from we_kit import *
import we_kit
from we_rope import curve, eased, settle, spaced, tree, tube, unit
import fc_cloth as fc, fc_rope, fc_wind
WHICH = sys.argv[sys.argv.index('--') + 1]; BLUE = WHICH == 'blue'; NAME = 'Bamiyan_FuelCanopy_' + ('Blue' if BLUE else 'Gray'); OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_canopies', 'build', NAME); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); V3 = lambda *a: np.array(a, float); UP = V3(0, 0, 1)
K = Parts(21 if BLUE else 34); q = K.r; PY = (-2.05, 0.0, 2.05); PX, ZB = 1.55, (2.07 if BLUE else 2.03); ZR = ZB + (0.49 if BLUE else 0.43); poles = []


def at(X, ax, v):
    """the pole's centre and radius where its coordinate ax is v"""
    i = np.argsort(X[:, ax]); return np.array([np.interp(v, X[i, ax], X[i, k]) for k in range(4)])


def limb(*a, cloth=True, **k): X = K.limb(*a, **k); cloth and poles.append(X[np.linspace(0, len(X) - 1, 6).round().astype(int)]); return X


# posts, set into the ground; the eave poles run along their outer side, the ties along their inner side carry the short posts under the ridge
j = lambda s: q.uniform(-s, s); posts, eaves, ties, kings = {}, {}, {}, {}
for sx in (-1, 1):
    for i, y in enumerate(PY): r = q.uniform(0.94, 1.08); posts[sx, i] = limb([(sx * PX + j(0.02), y + j(0.02), -0.9), (sx * PX + j(0.022), y + j(0.022), 0.2), (sx * PX + j(0.02), y + j(0.02), 1.2), (sx * PX, y, ZB + 0.035 + j(0.008))], [0.060 * r, 0.056 * r, 0.051 * r, 0.045 * r], sides=11, step=0.22, tag='post', open_=(False, True), knots=3, buried=(True, False))
    P = [at(posts[sx, i], 2, ZB) for i in range(3)]; rb = 0.041; X = lambda k: P[k][0] + sx * (P[k][3] * 1.02 + rb); eaves[sx] = limb([(X(0) + sx * j(0.01), -2.44 + j(0.03), ZB + j(0.006)), (X(0), PY[0], ZB), ((X(0) + X(1)) / 2 + sx * 0.004, -1.0, ZB - 0.012), (X(1), PY[1], ZB), ((X(1) + X(2)) / 2 + sx * 0.004, 1.05, ZB - 0.010), (X(2), PY[2], ZB), (X(2) + sx * j(0.01), 2.44 + j(0.03), ZB + j(0.006))], [0.045, 0.043, rb, rb, rb, 0.040, 0.037][::sx], sides=10, step=0.24, open_=(True, True), knots=4)
for i, y in enumerate(PY):
    s = -1 if i == 2 else 1; rt = 0.034; a, b = [at(posts[sx, i], 2, ZB - 0.075) for sx in (-1, 1)]; ya, yb = a[1] + s * (a[3] + rt), b[1] + s * (b[3] + rt); z = ZB - 0.041 - rt
    ties[i] = limb([(-1.69 - q.uniform(0, 0.02), ya, z), (-0.8, ya * 0.7 + yb * 0.3 + j(0.012), z + 0.012), (0.8, ya * 0.3 + yb * 0.7 + j(0.012), z + 0.010), (1.69 + q.uniform(0, 0.02), yb, z)], [rt, rt * 1.05, rt * 1.02, rt * 0.95], sides=10, step=0.3, open_=(True, True), knots=3); t = at(ties[i], 0, 0.0); yk = t[1] - s * (t[3] + 0.031)
    kings[i] = limb([(j(0.006), yk, z - 0.11), (j(0.006), yk, z + 0.2), (0, yk, ZR - 0.034)], [0.032, 0.031, 0.030], sides=9, step=0.3, open_=(True, True), knots=1)
ridge = limb([(j(0.01), -2.46, ZR + 0.004), (0, kings[0][-1][1], ZR), (0.006, -1.0, ZR - 0.014), (0, 0, ZR), (-0.005, 1.1, ZR - 0.012), (0, kings[2][-1][1], ZR), (j(0.01), 2.47, ZR + 0.002)], [0.043, 0.042, 0.040, 0.040, 0.039, 0.037, 0.034], sides=10, step=0.24, open_=(True, True), knots=4)
raft = {}
for k, y in enumerate((-2.21, -1.10, 0.22, 1.12, 2.21)):
    for sx in (-1, 1):
        y0, y1, r0 = y + sx * 0.027 + j(0.006), y + sx * 0.02 + j(0.035), q.uniform(0.024, 0.028); a, b = at(ridge, 1, y0), at(eaves[sx], 1, y1); p0, p1 = V3(a[0], y0, a[2] + a[3] * 1.04 + r0), V3(b[0], y1, b[2] + b[3] * 1.04 + r0); d = p1 - p0
        raft[sx, k] = limb([p0 - d * 0.024, p0 + d * 0.33 + (0, j(0.012), 0.004), p0 + d * 0.66 + (0, j(0.012), 0.003), p1 + d * 0.022], [r0, r0 * 1.02, r0, r0 * 0.93], sides=8, step=0.32, open_=(True, True), knots=2)
for sx, i, s in ([(-1, 0, 1), (1, 2, -1)] if BLUE else [(1, 0, 1), (-1, 2, -1), (-1, 1, 1)]):      # a few braces, nailed
    a, zb = posts[sx, i], 1.46 + j(0.06); p = at(a, 2, zb); e = at(eaves[sx], 1, p[1] + s * 0.55); u = p[:3] + V3(0, s * p[3] * 0.75, 0); v = e[:3] - V3(sx * 0.012, 0, e[3] * 0.8); d = unit(v - u); X = K.limb([u - d * 0.01, (u + v) / 2 + (0, 0, 0.008), v + d * 0.01], [0.024, 0.024, 0.022], sides=8, step=0.3, open_=(False, False), knots=1)
    for f, o in ((0.055, -1), (0.94, 1)): c = u + (v - u) * f; K.nail(c - V3(sx, 0, 0) * 0.0225, V3(-sx, 0, 0), 0.006)

# --- lashings: before the cloth, which lies over them ---
lashed = lambda *a, **k: fc_rope.lash(K, *a, **k)
for (sx, i), p in posts.items():                               # post, eave pole and tie in one lashing
    c = at(p, 2, ZB); b = at(eaves[sx], 1, p[-1][1]); lashed((c[:3] + b[:3]) / 2 - V3(0, 0, 0.012), UP, [0, 1, 0], r=0.0050, turns=3, tails=(q.uniform(0.06, 0.10), q.uniform(0.09, 0.16)), front=(-sx, 0, 0))
for i in range(3):
    a = kings[i]; t = at(ties[i], 0, 0.0); s = 1 if t[1] > a[0][1] else -1; lashed([0, (t[1] + a[0][1]) / 2, t[2]], UP, [1, 0, 0], r=0.0045, turns=2, tails=(0.05, 0.10), front=(0, -s, 0)); lashed([0, a[-1][1], ZR - 0.022], UP, [0, 1, 0], r=0.0042, turns=1, tails=(0.05, 0.08), front=(1 if i % 2 else -1, 0, 0))
for (sx, k), X_ in raft.items():
    y1 = X_[-1][1]; e = at(eaves[sx], 1, y1); lashed([e[0], y1, e[2] + e[3] * 0.6], unit(X_[-1][:3] - X_[0][:3]), [0, 1, 0], r=0.0040, turns=1, tails=(q.uniform(0.03, 0.06), q.uniform(0.05, 0.10)), front=(-sx * 0.4, 0, -1))      # the knot sits below, where the hands reach
    if sx == 1: y0 = (X_[0][1] + raft[-1, k][0][1]) / 2; e = at(ridge, 1, y0); lashed([e[0], y0, e[2] + e[3] * 0.6], [1, 0, 0], [0, 1, 0], r=0.0040, turns=1, tails=(0.04, 0.07), front=(0, 0, -1))      # both rafters of a pair and the ridge

def slack():
    """how taut the lashings are: where rope touches nothing it must run straight. Bend = turn in degrees per centimetre of free rope; knot = gap between knot and wood"""
    W_ = tree(np.array(K.v), np.array(K.f)); out_ = []
    for l in K.lines:
        if 'knot' not in l: continue
        P = np.asarray(l['P']); r = l['r']; n = len(P); gap = lambda Q: np.array([(lambda h: h[3] if h[0] else 0.2)(W_.find_nearest(Vector(p), 0.2)) for p in Q]) - r; g = gap(P); D = np.linalg.norm(P[:, None] - P[None], axis=2); D[np.abs(np.arange(n)[:, None] - np.arange(n)[None]) < 9] = 1; free = (g > 0.003) & (D.min(1) > 2.6 * r); free[:n // 7] = free[-n // 7:] = False
        t = P[3:] - P[:-3]; t /= np.linalg.norm(t, axis=1)[:, None]; b = np.degrees(np.arccos((t[3:] * t[:-3]).sum(1).clip(-1, 1))) / (3 * np.linalg.norm(np.diff(P, axis=0), axis=1).mean() * 100); f = free[3:-3][:len(b)]; k = P[np.linalg.norm(P - l['knot'][2], axis=1) < 3.2 * r]; out_.append((round(float(np.median(b[f])), 1) if f.any() else 0.0, round(1000 * float(gap(k).min()), 1) if len(k) else -1, round(float(g[n // 7:-n // 7].max()) * 1000, 1), round(r * 1000, 1), P.mean(0).round(2).tolist()))
    print('SLACK bend of free rope (degrees/cm), gap under the knot mm, largest gap mm, radius, where'); [print('  ', *x) for x in sorted(out_, reverse=True)]


from mathutils import Vector
if os.environ.get('FC_LASH'):                                  # only wood and lashings: quick look at the knots
    slack(); r_ = K.rope_mesh(0)
    for n, v, f, c in (('wood', K.v, K.f, (0.20, 0.12, 0.07)), ('rope', r_[0], r_[1], (0.55, 0.42, 0.25))): me = bpy.data.meshes.new(n); me.from_pydata([list(map(float, x)) for x in v], [], [list(map(int, x)) for x in f]); m = bpy.data.materials.new(n); m.use_nodes = True; next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (*c, 1); me.materials.append(m); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); bpy.context.scene.collection.objects.link(bpy.data.objects.new(n, me))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'lash.blend')); sys.exit(0)

# --- the cloth -----------------------------------------------------------------------------------------------------------------------------------------------------------
WD, LN = (4.14, 5.04) if BLUE else (4.08, 4.70); E = 0.036; HX, HY = WD / 2 - E, LN / 2 - E; low = ZB - 0.195; ties_ = []; pins = []
for sx in (-1, 1):
    for i, y in enumerate(PY):
        p = at(posts[sx, i], 2, low); c = i != 1 and not BLUE; f = (sx * HX, np.sign(y) * HY if c else p[1]); d = unit(V3(sx, 1.1 * np.sign(y) if c else 0, 0)); g = V3(p[0], p[1], low + (0.02 if c else 0)) + d * (p[3] + (0.075 if c else 0.044)); pins.append((f, tuple(g), 45, 95)); ties_.append((f, sx, i))
poles_ = [p[-2:] if abs(p[-1][2] - p[0][2]) > 1.2 else p for p in poles];      # of the posts only the upper end
hang = lambda x, y: 0 * x + ZR + 0.16; U0 = fc.sheet(WD, LN, 0.08); X0, v0, _ = fc.drape(U0, hang, poles_, pins, steps=130, gap=0.032, seed=5, wind=(0.35, 0.5))
U = fc.sheet(WD, LN, 0.04); X, v1, at_ = fc.drape(U, None, poles_, [(f, t, -2, -1) for f, t, *_ in pins], steps=int(os.environ.get('FC_STEPS', 50)), gap=0.0075, seed=6, wind=(0.25, 0.4), start=fc.finer(U0, X0, U), slack=1.006); N = fc.normals(X); N = N if N[N.shape[0] // 2, N.shape[1] // 2, 2] > 0 else -N; print('cloth', U.shape, 'speed', round(v0, 3), round(v1, 3), 'box', X.min((0, 1)).round(2), X.max((0, 1)).round(2))
tented = 0


def skin(h=0.011):
    """points all over the upper wood, not only its corners: long poles have few of those"""
    T = np.array(K.v)[np.array(K.f)]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1); m = (T[:, :, 2].min(1) > ZB - 0.02) & (n[:, 2] > -0.3 * a) & (a > 1e-10); T, a = T[m], a[m]; k = np.maximum(3, (a / 2 / h ** 2 * 1.6)).astype(int); i = np.repeat(np.arange(len(T)), k); g = np.random.RandomState(4).rand(len(i), 2); g = np.where(g.sum(1, keepdims=True) > 1, 1 - g, g); t = T[i]; return np.r_[t[:, 0] + g[:, :1] * (t[:, 1] - t[:, 0]) + g[:, 1:] * (t[:, 2] - t[:, 0]), T.reshape(-1, 3), T.mean(1)]


under = np.concatenate([spaced(l['P'], 0.004) for l in K.lines]); ur = np.concatenate([np.full(len(spaced(l['P'], 0.004)), l['r']) for l in K.lines]); wv = skin(); under = np.r_[under, wv]; ur = np.r_[ur, np.zeros(len(wv))]
def through():
    """how far ropes and wood stand out of the cloth: per point of theirs, against the nearest place of the sheet"""
    b = BVHTree.FromPolygons(X.reshape(-1, 3).tolist(), QUADS); out = np.full(len(under), -9.0); W_ = np.full((len(under), 3), 0.0)
    for i, p in enumerate(under):
        h = b.find_nearest(Vector(p), 0.05)
        if h[0] is None: continue
        k = QUADS[h[2]]; c = X.reshape(-1, 3)[list(k)]; m = N.reshape(-1, 3)[k[int(np.linalg.norm(c - np.array(h[0]), axis=1).argmin())]]; o = p - np.array(h[0]); side = np.linalg.norm(o - m * (o @ m)); W_[i] = h[0]
        if side < 0.006: out[i] = o @ m + ur[i]      # what lies beyond the hem does not count
    return out, W_


from mathutils import Vector
from mathutils.bvhtree import BVHTree
ny, nx = X.shape[:2]; I_ = np.arange(nx * ny).reshape(ny, nx); QUADS = [tuple(int(t) for t in q_) for q_ in np.stack([I_[:-1, :-1], I_[:-1, 1:], I_[1:, 1:], I_[1:, :-1]], -1).reshape(-1, 4)]
for k in range(7):                                             # the cloth is lifted over every lashing, like a tent over a tent pole
    e, W_ = through(); m = e > -0.0035; tented = max(tented, int((e > 0).sum()))
    if not (e > -0.002).any(): break
    up = np.zeros((ny, nx))
    for a, w_ in zip(np.array_split(e[m] + 0.0050, max(1, m.sum() // 200)), np.array_split(W_[m], max(1, m.sum() // 200))): d2 = ((X[:, :, None] - w_[None, None]) ** 2).sum(-1); up = np.maximum(up, (a * np.exp(-d2 / 0.040 ** 2)).max(-1))
    X = X + N * (up * 1.3)[..., None]; N = fc.normals(X); N = N if N[ny // 2, nx // 2, 2] > 0 else -N
np.savez(os.path.join(OUT, 'cloth.npz'), U=U, X=X, N=N); e, _ = through(); print('stood out of the cloth', tented, 'points, now', int((e > 0).sum()), 'highest', round(float(e.max()) * 1000, 1), 'mm')
print('threads', (np.linalg.norm(np.diff(X, axis=1), axis=2).max() / 0.04).round(3), 'times their length at most, on average', (np.linalg.norm(np.diff(X, axis=1), axis=2).mean() / (U[0, 1, 0] - U[0, 0, 0])).round(3))
if os.environ.get('FC_CLOTH'): sys.exit(0)
grid = lambda A, u: fc.finer(U, A, np.clip(np.asarray(u, float), [-WD / 2, -LN / 2], [WD / 2 - 1e-6, LN / 2 - 1e-6]).reshape(1, -1, 2))[0]; surf = lambda u: grid(X, u); face = lambda u: (lambda n: n / np.linalg.norm(n, axis=1)[:, None])(grid(N, u))

EY = []
# eyelets along the hem: brass rings pressed into the cloth; those at the posts are tied, a few others have a bit of old cord left
def eyelet(f, r=0.0105): g, n = surf([f])[0], face([f])[0]; EY.append(g); K.lathe(g, n, [(r - 0.001, -0.0030), (r + 0.004, -0.0046), (r + 0.0095, -0.0022), (r + 0.0095, 0.0022), (r + 0.004, 0.0046), (r - 0.001, 0.0030), (r - 0.001, -0.0030)], 10, IRON, 'iron', 0.3); return g, n


loose = [(sx * HX, y) for sx in (-1, 1) for y in ((-HY, -1.03, 1.03, HY) if BLUE else (-1.55, -0.78, 0.78, 1.55))] + [(x, s * HY) for s in (-1, 1) for x in (-1.03, 0.0, 1.03)]
hem = [curve(surf(np.c_[np.full(60, s * (WD / 2 - 0.004)), np.linspace(-LN / 2, LN / 2, 60)]), 0.02) for s in (-1, 1)]; RC = 0.0036
report = []
for f, sx, i in ties_:                                         # cord: from the knot behind the post through the eyelet, under the hem and back
    g, n = eyelet(f); n = n if n @ V3(sx, 0, 0) > 0 else -n; c = at(posts[sx, i], 2, g[2]); d = unit((g - c[:3]) * (1, 1, 0)); p = np.cross(UP, d); r = RC; D = np.linalg.norm((g - c[:3])[:2]); R = c[3] + 1.6 * r; ring = lambda a, z: c[:3] + (d * math.cos(a) + p * math.sin(a)) * R + V3(0, 0, z)
    e = surf([(f[0] + math.copysign(E * 0.93, f[0]), f[1])])[0]; L = [ring(a, 0.004) for a in np.linspace(2.75, 1.35, 7)] + [g - n * 0.016 + p * 0.004, g - n * 0.006, g + n * 0.007, g + n * 0.011 + (e - g) * 0.45, e + n * 0.008 + (e - g) * 0.12, e - n * 0.010 + (e - g) * 0.10 - d * 0.004] + [ring(a, -0.010) for a in np.linspace(-1.35, -2.75, 7)]
    bead = curve(surf(np.c_[np.full(9, f[0] + math.copysign(E * 0.93, f[0])), f[1] + np.linspace(-0.05, 0.05, 9) if abs(f[1]) < HY - 0.05 else np.clip(f[1] + np.linspace(-0.08, 0.08, 9), -LN / 2, LN / 2)]), 0.004); L = curve(L, r); V, F, _, _ = tube(bead, 0.0022, 6, 0.0003); lo, hi = L.min(0) - 0.05, L.max(0) + 0.05; Fa = np.r_[np.array(K.f), F + len(K.v)]; wood = tree(np.r_[np.array(K.v), V], Fa, L)
    for h_, n_ in ((2.2, 200), (1.4, 160)): L = settle([L], r, wood, steps=n_, T=0.9, stiff=0.03, mu=0.05, h=h_, hold=1, still=K.done(L))[0]      # first pulled taut, its ends held on the wood
    L = spaced(L, r); k = c[:3] - d * (c[3] + 2.45 * r) + V3(0, 0, -0.003); Y = K.knotted(L, k, p, UP, -d, r, (q.uniform(0.05, 0.09), q.uniform(0.08, 0.15)), wood, K.done(L), 420, seed=q.randint(999)); report.append(round(float(np.linalg.norm(Y - g, axis=1).min()) * 1000, 1))
print('cords pass the middle of their eyelets at mm', report)
for m, f in enumerate(loose):
    g, n = eyelet(f); first = len(K.lines)
    if m % 3 == 1: S = K.solid(np.array([g - 0.3, g + 0.3])); a = K.tail(np.array([g - n * 0.004, g + n * 0.002, g + n * 0.008]), 0.0030, S, None, q.randint(999)) if False else None; L1 = q.uniform(0.07, 0.17); P1 = spaced([g - n * 0.003, g + n * (L1)], 0.003); P2 = spaced([g + n * 0.003, g - n * (0.20 - L1 * 0.6)], 0.003); A1, A2 = K.tail(P1, 0.0030, S, None, q.randint(999)), K.tail(P2, 0.0030, S, None, q.randint(999)); K.lay(eased(np.r_[A2[::-1][:-2], A1[2:]], 0.003, 1), 0.0030)
    for l in K.lines[first:]: l['on'] = g                      # moves with its eyelet

# guy ropes: round turns and a clove hitch on the corner post, the same on a peg driven in at a slant
RG = 0.0055
for sx in (-1, 1):
    for i, s in ((0, -1), (2, 1)):
        y = s * q.uniform(2.80, 2.95); x = posts[sx, i][-1][0] + j(0.06); G = K.limb([(x, y - s * 0.09, -0.38), (x + j(0.004), y - s * 0.02, 0.02), (x, y + s * 0.025, 0.25 + j(0.03))], [0.017, 0.024, 0.026], sides=8, step=0.15, tag='post', open_=(False, True), buried=(True, False), knots=1); c1, c2 = at(posts[sx, i], 2, 1.74 + j(0.04)), at(G, 2, 0.105); f = V3(0, s, 0); w = V3(sx, 0, 0); h1, h2 = c1[:3] + f * 0.10 + w * (c1[3] + RG) + V3(0, 0, 0.035 - 0.06), c2[:3] - f * 0.07 + w * (c2[3] + RG) + V3(0, 0, 0.05 + 0.10); M = (h1 + h2) / 2; got = []
        for c, h, fr, tl in ((c1, h1, f, 0.30), (c2, h2, -f, 0.16)): lead = spaced([M, h], RG); S = K.solid(np.array([c[:3] - 0.12, c[:3] + 0.12])); K.hitch(lead, c[:3], RG, S, turns=1, front=fr, tail=tl * q.uniform(0.8, 1.2), steps=420); got.append(K.lines.pop())
        A, B = got[1]['P'][::-1], got[0]['P']; Y = np.r_[A[:-1], B]; a = np.linalg.norm(Y - c1[:3], axis=1); b = np.linalg.norm(Y - c2[:3], axis=1); m = np.flatnonzero((a > 0.14) & (b > 0.14) & (np.arange(len(Y)) > np.argmin(np.where(np.arange(len(Y)) < len(A), b, 9)))); t = np.linspace(0, 1, len(m)); Y[m, 2] -= 4 * t * (1 - t) * q.uniform(0.012, 0.035); K.lay(Y, RG)      # hemp hangs through a little

# patches sewn on, one piece of sacking each
sheets = []; spots = [((0.62, -1.35), 0.21, (0.36, 0.27))] if BLUE else [((-0.95, 0.62), -0.12, (0.42, 0.30)), ((1.15, -1.62), 0.42, (0.24, 0.30))]
def patch(c, a, sz):
    nx, ny = 9, 7; u, v = np.meshgrid(np.linspace(-0.5, 0.5, nx), np.linspace(-0.5, 0.5, ny)); wob = 0.012 * noise(np.c_[u.ravel(), v.ravel(), 0 * u.ravel()] * 1.0 + c[0], 0.35, 7).reshape(u.shape); lu, lv = u * sz[0] * (1 + wob * 2), v * sz[1] * (1 - wob * 2); R = lambda x, y: np.stack([c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a)], -1); W_ = R(lu, lv); P, n = surf(W_.reshape(-1, 2)), face(W_.reshape(-1, 2)); edge = (np.abs(u) > 0.49) | (np.abs(v) > 0.49); P = P + n * np.where(edge, 0.0030, 0.0052).ravel()[:, None]; I = np.arange(nx * ny).reshape(ny, nx); F = np.concatenate([np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:]], -1).reshape(-1, 3), np.stack([I[:-1, :-1], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 3)]); uv = np.stack([lu, lv], -1).reshape(-1, 2) * 1.0 + q.uniform(0, 1, 2); sheets.append((P, F, uv, n))
    per = [(x, y) for x, y in zip(np.linspace(-0.5, 0.5, int(sz[0] / 0.026)), np.full(99, -0.5))] + [(0.5, y) for y in np.linspace(-0.5, 0.5, int(sz[1] / 0.026))[1:]] + [(x, 0.5) for x in np.linspace(0.5, -0.5, int(sz[0] / 0.026))[1:]] + [(-0.5, y) for y in np.linspace(0.5, -0.5, int(sz[1] / 0.026))[1:-1]]
    for x, y in per:                                           # overcast stitches, by hand: never quite the same
        i_, o_ = V3(x * sz[0], y * sz[1], 0), unit(V3(0 if abs(y) == 0.5 and abs(x) < 0.5 else x, 0 if abs(x) == 0.5 and abs(y) < 0.5 else y, 0)); sk = V3(-o_[1], o_[0], 0) * q.uniform(0.002, 0.008); a_, b_ = i_ - o_ * q.uniform(0.010, 0.015), i_ + o_ * q.uniform(0.004, 0.008) + sk; w = R(np.array([a_[0], (a_ + b_)[0] / 2, b_[0]]), np.array([a_[1], (a_ + b_)[1] / 2, b_[1]])); p, n = surf(w), face(w); K.lay(p + n * np.array([[0.0050], [0.0062], [0.0008]]), 0.0013, cap=(False, False), sides=(3, 3, 0, 0)); K.lines[-1].update(fibre=True, on='cloth')


[patch(*s) for s in spots]

# --- meshes --------------------------------------------------------------------------------------------------------------------------------------------------------------
AT = 2048; SC = 5.12; to = lambda u, below=0: np.stack([((u[..., 0] + WD / 2 + 0.03) / SC + below) / 2, (u[..., 1] + LN / 2 + 0.03) / SC], -1)      # left half of the picture = upper side, right half = underside; ny, nx = U.shape[:2]


def cloth(n):
    """the simulated sheet with n triangles on each side: collapse of edges, so flat parts cost little; position and normal come from the full simulation"""
    I = np.arange(nx * ny).reshape(ny, nx); me = bpy.data.meshes.new('c'); me.from_pydata(X.reshape(-1, 3).tolist(), [], np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 4).tolist()); l = np.array([x.vertex_index for x in me.loops]); me.uv_layers.new(name='u').data.foreach_set('uv', U.reshape(-1, 2)[l].astype(np.float32).ravel()); o = bpy.data.objects.new('c', me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = n / (2 * (nx - 1) * (ny - 1)); m.use_collapse_triangulate = True
    r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); F = np.array([p.vertices[:] for p in r.polygons]); V = np.array([v.co[:] for v in r.vertices]); uv = np.zeros((len(V), 2)); w = np.array([d.uv[:] for d in r.uv_layers[0].data]).reshape(-1, 3, 2); uv[F.ravel()] = w.reshape(-1, 2); bpy.data.objects.remove(o); f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); nn = face(uv); F = F if (f * nn[F[:, 0]]).sum() > 0 else F[:, ::-1]; f = np.linalg.norm(f, axis=1) > 1e-9; return V, F[f], uv, nn


def clear(V, F, nn, t, rounds=14):
    """the thinned-out sheet cuts corners: lift it until no wood and no rope comes through its underside"""
    V = V.copy(); fn = lambda: np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); first = None
    for k in range(rounds):
        b = BVHTree.FromPolygons(V.tolist(), F.tolist()); G = fn(); G /= np.maximum(np.linalg.norm(G, axis=1), 1e-12)[:, None]; up = np.zeros(len(V)); bad = 0
        for p, r_ in zip(under, ur):
            h = b.find_nearest(Vector(p), 0.05)
            if h[0] is None: continue
            f = F[h[2]]; o = p - np.array(h[0]); g = G[h[2]]; e = o @ g + r_ + t + 0.0006
            if e <= 0 or np.linalg.norm(o - g * (o @ g)) > 0.006: continue
            bad += e > 0.0006; A, B, C = V[f]; w = np.linalg.lstsq(np.c_[A, B, C], np.array(h[0]), rcond=None)[0].clip(0, 1); w /= max(w.sum(), 1e-9); up[f] = np.maximum(up[f], w * e / (w @ w))
        first = bad if first is None else first
        if not up.any(): break
        V += nn * np.minimum(up, 0.03)[:, None]
    print('sheet of', len(F), 'came through at', first, 'points, now', bad); return V


SL = ['Bamiyan_TarpCanvas_' + ('Blue' if BLUE else 'Gray'), 'Bamiyan_TarpCanvas_Patch', 'Bamiyan_PoplarBark', 'Bamiyan_Metal', 'Bamiyan_Well_Rope', 'Bamiyan_PoplarEnd']; we_kit.WSLOT.update({WOOD: SL[2], END: SL[5], ROPE: SL[4], IRON: SL[3]}); w = ch_wood.arrays(K); LV = ch_wood.levels(w); LV[3] = ch_wood.lighter(LV[1], min(1, 700 / len(LV[1][1]))); lods = []; far = None
for l_ in K.lines:                                             # lashings and cords: thin, so rounder than six sides nobody can tell; gone at the last LOD
    if not l_['sides'] and l_['r'] < 0.0055 and l_['mat'] == ROPE: l_.update(sides=(6, 4, 3, 0), stray=2.6)
print('ropes', [len(K.rope_mesh(i)[1]) for i in range(4)], K.costs())


# --- bones: each moves one free piece of cloth. The weights end at every pole, cord and lashing, so what is tied stays tied ---
ya = {sx: [raft[sx, k][np.argsort(np.abs(raft[sx, k][:, 0]))] for k in range(5)] for sx in (-1, 1)}; BONES = ['root']; LO, HI = {}, {}
bumpf = lambda t: ss(0.06, 0.5, t) * ss(0.94, 0.5, t)


def weights(P):
    """how much each bone moves the points P"""
    P = np.asarray(P, float); W = {}
    for sx, h in ((-1, 'L'), (1, 'R')):
        E_ = eaves[sx][np.argsort(eaves[sx][:, 1])]; ex, ez, er = (np.interp(P[:, 1], E_[:, 1], E_[:, k]) for k in (0, 2, 3)); ax, ex = P[:, 0] * sx, np.abs(ex); pp = (ax - 0.045) / (ex - er - 0.01 - 0.045); on = (ax > 0) & (pp > 0) & (pp < 1); Y = [np.interp(ax, np.abs(R[:, 0]), R[:, 1]) for R in ya[sx]]; low_ = ss(0.30, 0.70, pp)
        for k in range(4): q_ = (P[:, 1] - Y[k]) / (Y[k + 1] - Y[k]); w_ = np.where(on & (q_ > 0) & (q_ < 1), bumpf(pp) * bumpf(q_), 0); W['panel_%s%da' % (h, k)] = w_ * (1 - low_); W['panel_%s%db' % (h, k)] = w_ * low_
        for k, e, sg in ((0, 'F', -1), (4, 'B', 1)): W['gable_%s%s' % (h, e)] = np.where(on, bumpf(pp) * ss(0.055, 0.26, (P[:, 1] - Y[k]) * sg), 0)
        hang_ = np.where(ax > ex, ss(ez + er * 0.6, ez - 0.17, P[:, 2]), 0); T_ = sorted(f[1] for f, s_, _ in ties_ if s_ == sx)
        for k, (a, b_) in enumerate(zip(T_, T_[1:])): q_ = (P[:, 1] - a) / (b_ - a); W['flap_%s%d' % (h, k)] = np.where((q_ > 0) & (q_ < 1), hang_ * bumpf(q_), 0)
        if T_[-1] < HY - 0.1: W['corner_%sF' % h], W['corner_%sB' % h] = hang_ * ss(0.05, 0.40, T_[0] - P[:, 1]), hang_ * ss(0.05, 0.40, P[:, 1] - T_[-1])
    return W


w0 = weights(X.reshape(-1, 3)); BONES += [n for n in w0 if w0[n].max() > 0.2]; REST = {n: (X.reshape(-1, 3) * (w0[n] ** 2)[:, None]).sum(0) / (w0[n] ** 2).sum() for n in BONES[1:]}; print('bones', len(BONES), {n: round(float(w0[n].max()), 2) for n in BONES[1:]})
wmat = lambda P: np.stack([weights(P)[n] for n in BONES[1:]], 1)
RL = [l for l in K.lines if 'on' in l]; FL = [l for l in K.lines if 'on' not in l]


def ropes(L, i):
    keep_ = K.lines; K.lines = L; o = K.rope_mesh(i); K.lines = keep_; return o


def split(a):
    """wood arrays -> frame, and the eyelets that belong to the cloth"""
    c = a[0][a[1]].mean(1); e = (np.linalg.norm(c[:, None] - np.array(EY)[None], axis=2).min(1) < 0.030) & (a[3] == IRON)
    def part(k): used, F_ = np.unique(a[1][k], return_inverse=True); return a[0][used], F_.reshape(-1, 3), a[2][k], a[3][k], a[4][k]
    return part(~e), part(e)


def joined(P):
    k = np.cumsum([0] + [len(p[0]) for p in P]); return tuple(np.concatenate([p[c] + (k[i] if c == 1 else 0) for i, p in enumerate(P)]) for c in range(5))


def plain(a): return (a[0], a[1], a[2], np.full((len(a[1]), 3, 2), 0.998), a[4], [we_kit.WSLOT[int(m)] for m in a[3]])


frames, roofs, TOP = [], [], []
for i, n in enumerate((6400, 2600, 900, 260)):
    S = Sheets(); SW = []; V, F, uv, nn = cloth(n); V = clear(V, F, nn, 0.0024) if i < 3 else V; far = (V, F) if i == 2 else far; b = np.minimum(WD / 2 - np.abs(uv[:, 0]), LN / 2 - np.abs(uv[:, 1])); t = (0.0010 + 0.0014 * ss(0.040, 0.030, b))[:, None]; m = len(V); T = SL[0]

    def add(P, F_, u, w_, N_, slot, on=None): S.v.append(P); S.f.append(F_ + S.k); S.u.append(u); S.w.append(w_); S.n.append(N_); S.m.append(np.full(len(F_), slot)); S.k += len(P); SW.append(wmat(P if on is None else on))
    u1 = uv; add(V + nn * t, F, u1[F], to(uv)[F], nn[F], T, V); B = F[:, ::-1]; add(V - nn * t, B, u1[B], to(uv, 1)[B], -nn[B], T, V)
    e = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1); D = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]; _, inv, cnt = np.unique(e, axis=0, return_inverse=True, return_counts=True); D = D[cnt[inv.ravel()] == 1]
    if i < 3: P = np.r_[V + nn * t, V - nn * t]; Q = np.r_[np.c_[D[:, 1], D[:, 0], D[:, 0] + m], np.c_[D[:, 1], D[:, 0] + m, D[:, 1] + m]]; uu = np.r_[uv, uv + 0.003]; fn = np.cross(P[Q[:, 1]] - P[Q[:, 0]], P[Q[:, 2]] - P[Q[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]; add(P, Q, uu[Q], to(np.r_[uv, uv])[Q], np.repeat(fn[:, None], 3, 1), T, np.r_[V, V])
    for P, F_, u, n_ in sheets: add(P, F_, u[F_], np.full((len(F_), 3, 2), 0.998), n_[F_], SL[1])
    fr, ey = split(LV[i]); q_ = [p for p in [ropes([l], i) if l['sides'] is None or l['sides'][i] else None for l in RL] if p is not None]; on_ = [np.repeat(np.asarray(l['on'])[None], len(p[0]), 0) if not isinstance(l['on'], str) else p[0] for l, p in zip([l for l in RL if l['sides'] is None or l['sides'][i]], q_)]
    G = [S.v, S.f, S.u, S.w, S.n]; TOP.append(len(S.f[0])); base = tuple(np.concatenate(g) for g in G); names_ = [str(x) for m_ in S.m for x in m_]; more = joined([ey] + q_) if q_ else ey; pm = plain(more); k0 = len(base[0]); roofs.append((np.r_[base[0], pm[0]], np.r_[base[1], pm[1] + k0], np.r_[base[2], pm[2]], np.r_[base[3], pm[3]], np.r_[base[4], pm[4]], names_ + pm[5], np.concatenate(SW + [wmat(ey[0])] + [wmat(o) for o in on_])))
    fl = [l for l in FL if l['sides'] is None or l['sides'][i]]; frames.append(plain(joined([fr, ropes(fl, i)]) if fl else fr))


# --- wear: masks and relief on the flat sheet ------------------------------------------------------------------------------------------------------------------------------
px = (np.arange(AT) + 0.5) / AT * SC; gx, gy = np.meshgrid(px - WD / 2 - 0.03, px[::-1] - LN / 2 - 0.03); fl = np.stack([gx, gy], -1); inside = (np.abs(gx) < WD / 2 + 0.02) & (np.abs(gy) < LN / 2 + 0.02)
c = np.clip(fl, [-WD / 2, -LN / 2], [WD / 2 - 1e-6, LN / 2 - 1e-6]); wp, wn = [np.concatenate([fc.finer(U, Z, part) for part in np.array_split(c, 8)]) for Z in (X, N)]; nz = wn[..., 2]; z = wp[..., 2]; sm = lambda a, r: blur(a, r)
nse = lambda s, sd: gn(np.stack([gx, gy, 0 * gx], -1).reshape(-1, 3).astype(np.float32), 1 / s, sd).reshape(gx.shape).astype(float); n1, n2, n3, n4 = nse(1.1, 1), nse(0.36, 2), nse(0.11, 3), nse(0.035, 4); streak = gn(np.stack([gx * 0.10, gy, 0 * gx], -1).reshape(-1, 3).astype(np.float32), 1 / 0.07, 5).reshape(gx.shape).astype(float); b = np.minimum(WD / 2 - np.abs(gx), LN / 2 - np.abs(gy))
sag = np.clip((sm(z, 90) - z) / 0.03, -1, 1); top = ss(0.55, 0.92, nz)                                   # where the cloth hangs through between the rafters; what lies open to the sky
rub = np.zeros_like(z)                                         # rubbed thin where it lies on a pole
for P in [p for p in poles_ if len(p) > 2]:                  # posts end below the eave pole: no mark of their own
    for s0, s1 in zip(P[:-1], P[1:]): lo, hi = np.minimum(s0, s1)[:3] - 0.09, np.maximum(s0, s1)[:3] + 0.09; m = ((wp > lo) & (wp < hi)).all(-1); o = wp[m] - s0[:3]; d = (s1 - s0)[:3]; t = np.clip(o @ d / (d @ d), 0, 1); rub[m] = np.maximum(rub[m], ss(0.034, 0.010, np.linalg.norm(o - t[:, None] * d, axis=1) - s0[3] + (0.016 * n2 + 0.012 * n3)[m]))
fold = np.zeros_like(z); kr = np.random.RandomState(9 + BLUE)  # it was folded in the shop: a net of creases, up and down in turn, half worn out
for ax, g_, step in ((0, gx, WD / 8), (1, gy, LN / 8)):
    for k in range(-3, 4): d = g_ - k * step - 0.006 * n1 - kr.uniform(-0.01, 0.01); fold += (-1) ** k * np.exp(-np.abs(d) / 0.010) * (0.55 + 0.6 * n1 + 0.4 * n2).clip(0.1, 1)
crump = -(np.abs(n2 + 0.55 * n3 + 0.35 * n4) ** 0.6) * 0.0034 - (np.abs(nse(0.17, 11) + 0.5 * n3 + 0.3 * n4) ** 0.6) * 0.0026; near = np.zeros_like(z)
for f, *_ in ties_: near = np.maximum(near, np.exp(-np.hypot(gx - f[0], gy - f[1]) / 0.16))
weld = sum(ss(0.0145, 0.0125, np.abs(gx - s)) for s in (-0.72, 0.71)) if BLUE else sum(ss(0.0125, 0.0105, np.abs(gy - s)) for s in (-1.02, 0.55)); hemw = ss(0.0345, 0.0325, b); seam = np.exp(-((b - 0.030) / 0.0016) ** 2) * (0.5 + 0.5 * np.sin((gx + gy) * 2 * math.pi / 0.006))
relief = (0.0016 if BLUE else 0.0011) * fold + crump * (0.40 + 0.8 * near + 0.35 * (1 - top)) + 0.0008 * weld + 0.0010 * hemw - 0.0005 * seam + 0.0004 * n4
bleach = np.clip(top * (0.40 + 0.45 * n1 + 0.25 * n2) + 0.55 * rub * (0.7 + 0.6 * n3) + 0.30 * np.abs(fold).clip(0, 1) * (0.7 + n3) + 0.12 * hemw, 0, 1)
dust = np.clip(top * (0.20 + 0.60 * sag.clip(0, 1) + 0.40 * n2 + 0.45 * ss(0.05, 0.5, streak) * ss(0.5, 1.7, np.abs(gx))) + (1 - top) * (0.08 + 0.40 * ss(0.16, 0.0, b) + 0.3 * n2) + 0.35 * weld * ss(-0.1, 0.3, n2), 0, 1) * (1 - 0.5 * rub)
ring = np.exp(-((sag - 0.45 - 0.9 * n2 - 0.5 * n3) / 0.10) ** 2) * top * ss(-0.05, 0.35, n1 + 0.4 * n2); run = ss(0.18, 0.5, streak + 0.3 * n2) * ss(1.50, 1.90, np.abs(gx)); stain = np.clip(0.16 * ring + 0.42 * run + 0.6 * ss(0.022, 0.0, b + 0.012 * n3) + 0.22 * ss(0.30, 0.60, n1 + 0.6 * n2), 0, 1)
in_ = [np.clip(0.10 + 0.30 * n1, 0, 1), np.clip(0.55 * ss(0.10, 0.0, b + 0.02 * n2) + 0.16 * ss(0.1, 0.5, n2 + n1), 0, 1), np.clip(0.14 * ring + 0.30 * run + 0.5 * ss(0.022, 0.0, b + 0.012 * n3) + 0.35 * ss(0.16, 0.0, np.abs(gx) + 0.06 * n2) * ss(-0.2, 0.3, n2 + n3), 0, 1)]      # from below: the dye as it was, damp that came through, soot under the ridge
if BLUE: dust *= 0.8
for c_, a, sz in spots: d = np.stack([gx - c_[0], gy - c_[1]], -1); u_, v_ = d[..., 0] * math.cos(a) + d[..., 1] * math.sin(a), -d[..., 0] * math.sin(a) + d[..., 1] * math.cos(a); e = np.maximum(np.abs(u_) - sz[0] / 2, np.abs(v_) - sz[1] / 2); stain = np.maximum(stain, 0.55 * ss(0.025, 0.0, e)); relief -= 0.0012 * np.exp(-np.abs(e) / 0.02)      # the cloth is drawn together round a patch
def nmo(h): x, y = np.gradient(h, axis=1) / (SC / AT), -np.gradient(h, axis=0) / (SC / AT); l = np.sqrt(x ** 2 + y ** 2 + 1); ao = np.clip(1 - 8 * np.clip(sm(h, 5) - h, 0, 0.02) / 0.012 * 0.1, 0.45, 1); return np.stack([0.5 - 0.5 * x / l, 0.5 + 0.5 * y / l, 0 * l, ao], -1)


byte = lambda a: (np.clip(a, 0, 1) * 255).round().astype(np.uint8); half = lambda a: a.reshape(AT // 2, 2, AT // 2, 2, -1).mean((1, 3)); np.save(os.path.join(OUT, NAME + '_MASK.npy'), byte(np.concatenate([half(np.stack([bleach, dust, stain], -1)), half(np.stack(in_, -1))], 1))); np.save(os.path.join(OUT, NAME + '_NMO.npy'), byte(np.concatenate([nmo(relief), nmo(-relief)], 1))); print('masks', [round(float(m[inside].mean()), 2) for m in [bleach, dust, stain] + in_])


def tint(slots, C):
    """vertex colour multiplies the material: poles and cords are splashed and dusty near the ground, cords blotched along their length"""
    P = C.reshape(-1, 3); c = np.ones((len(P), 3)); s = np.repeat(slots, 3); lowk = ss(0.55, 0.03, P[:, 2] + 0.12 * noise(P, 0.3, 61)); rope, wood_ = s == SL[4], np.isin(s, [SL[2], SL[5]]); mixc = lambda k, a: c[k] * (1 - a[k][:, None]) + a[k][:, None]
    n = noise(P, 0.13, 62), noise(P, 0.045, 63); c[rope] = 1 - (0.34 * ss(-0.25, 0.45, n[0] + 0.5 * n[1]))[rope][:, None] * (0.85, 1.0, 1.10); c[rope] *= 1 - (0.55 * lowk)[rope][:, None] * (0.75, 0.95, 1.15); c[wood_] *= 1 - (0.42 * lowk)[wood_][:, None] * (0.65, 0.95, 1.25); return c.reshape(C.shape[0], 3, 3).clip(0, 1)


def out(name, lods, slots, colliders=(), bones=()):
    """one FBX: LODs with two UV sets and a vertex colour, colliders, and bones if the wind is to move it"""
    mats = {n: bpy.data.materials.get(n) or bpy.data.materials.new(n) for n in slots + [c[3] for c in colliders]}; link = bpy.context.scene.collection.objects.link; obs, rep, arm = [], [], None
    if bones:
        a = bpy.data.armatures.new(name + '_Armature'); arm = bpy.data.objects.new('Armature', a); link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT'); root = a.edit_bones.new('root'); root.head, root.tail = (0, 0, 2.0), (0, 0, 2.2)
        for n in bones: b_ = a.edit_bones.new(n); b_.head = REST[n]; b_.tail = REST[n] + V3(0, 0, 0.12); b_.parent = root
        bpy.ops.object.mode_set(mode='OBJECT'); obs.append(arm)
    for i, (V, F, U1, U2, N_, sl, *W) in enumerate(lods):
        used = np.unique(F); r = -np.ones(len(V), int); r[used] = np.arange(len(used)); me = bpy.data.meshes.new(name); me.from_pydata(V[used].tolist(), [], r[F].tolist()); [me.materials.append(mats[n]) for n in slots]; sl = np.array(sl); me.polygons.foreach_set('material_index', np.array([slots.index(x) for x in sl], np.int32))
        for n, a in (('Float2', U1), ('Atlas', U2)): me.uv_layers.new(name=n).data.foreach_set('uv', a.astype(np.float32).ravel())
        c = np.ones((len(F), 3, 4), np.float32); c[..., :3] = tint(sl, V[F]); me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', c.ravel()); me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True; me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); me.update(); me.normals_split_custom_set(N_.reshape(-1, 3).tolist())
        o = bpy.data.objects.new('%s_LOD%d' % (name, i), me); link(o); obs.append(o); rep.append({n: int((sl == n).sum()) for n in slots} | {'all': len(F)})
        if bones:
            w = W[0][used].clip(0, 1); w = np.where(w < np.sort(w, 1)[:, -3:-2], 0, w); w = np.where(w < 0.004, 0, w); w /= np.maximum(w.sum(1), 1)[:, None]; full = np.c_[1 - w.sum(1), w]      # at most three bones and the root
            for k, n in enumerate(['root'] + list(bones)): g = o.vertex_groups.new(name=n); [g.add([int(v)], float(full[v, k]), 'REPLACE') for v in np.flatnonzero(full[:, k] > 0)]
            o.parent = arm; o.modifiers.new('Armature', 'ARMATURE').object = arm
    for n, V, F, m in colliders: used = np.unique(F); r = -np.ones(len(V), int); r[used] = np.arange(len(used)); me = bpy.data.meshes.new(n); me.from_pydata(np.array(V)[used].tolist(), [], r[np.array(F)].tolist()); me.materials.append(mats[m]); o = bpy.data.objects.new(n, me); link(o); obs.append(o)
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'ARMATURE'} if bones else {'MESH'}, use_mesh_modifiers=False, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='STRIP', colors_type='LINEAR'); print('OUT', name, [x['all'] for x in rep], rep[0]); return rep


def storm():
    """what fc_storm.py needs to see whether wood or rope comes through the roof when it moves"""
    P = np.concatenate([spaced(l['P'], 0.006) for l in FL]); R_ = np.concatenate([np.full(len(spaced(l['P'], 0.006)), l['r']) for l in FL]); sk = skin(0.02); P = np.r_[P, sk]; R_ = np.r_[R_, np.zeros(len(sk))]; hi = P[:, 2] > ZB - 0.25; np.savez_compressed(os.path.join(OUT, 'storm.npz'), P=P[hi], R=R_[hi], names=np.array(BONES[1:]), rest=np.array([REST[n] for n in BONES[1:]]), **{'%s%d' % (k, i): v for i in range(3) for k, v in (('V', roofs[i][0]), ('F', roofs[i][1][:TOP[i]]), ('W', roofs[i][6]))})


SF, SC_ = [SL[2], SL[3], SL[4], SL[5]], [SL[0], SL[1], SL[3], SL[4]]
rep = {'frame': out(NAME + '_Frame', frames, SF, [('UTM_%s_Wood' % NAME, np.array(K.cv), np.array(K.cf), SL[2]), ('UTM_%s_Cloth' % NAME, far[0], far[1], SL[0])]), 'cloth': out(NAME + '_Cloth', roofs, SC_, (), BONES[1:]), 'bones': {n: REST[n].round(3).tolist() for n in BONES[1:]}}; json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w'), indent=1); storm()
