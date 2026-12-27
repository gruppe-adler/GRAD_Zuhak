"""Small wooden river pieces, built from the poplar poles of the clay compounds (../clay_houses/ch_wood.py) with their materials:
GZ_PoleBridge_01/02 (across +Y), GZ_BrushDam_01 and GZ_LogSill_01 (water runs to +Y). Stones are children in the prefabs (rp_write.py).
  blender --factory-startup -b --python-exit-code 1 --python rp_build.py -- <name>"""
import bpy, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'clay_houses'), os.path.join(HERE, '..', 'rooms_rework')]
import ch_wood
NAME = sys.argv[sys.argv.index('--') + 1]; OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_river_pieces', 'build'); os.makedirs(OUT, exist_ok=True)
W = ch_wood.Wood(sum(map(ord, NAME)) + {'GZ_PoleBridge_02': 3}.get(NAME, 0)); R = W.r; U = R.uniform; BOX = []      # the 3: a seed without a splinter standing off a log's end


def tube(P, r0, r1, sides=5, tag='twig'):
    """a bent stick along the points P, thinner towards its end"""
    P = np.array(P, float); n = len(P); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; a = np.cross(t[0], [0.31, 0.2, 0.93]); a /= np.linalg.norm(a); le = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; base = len(W.v); o = U(0, 4, 2)
    for i in range(n):
        a = a - t[i] * (a @ t[i]); a /= np.linalg.norm(a); b = np.cross(t[i], a); r = r0 + (r1 - r0) * le[i] / le[-1]
        for k in range(sides): x = 6.28318 * k / sides; W.v.append(P[i] + (a * math.cos(x) + b * math.sin(x)) * r)
    uv = lambda i, k: (o[0] + 6.28 * r0 * k / sides / 0.8, o[1] + le[i] / 0.8)
    for i in range(n - 1):
        for k in range(sides):
            q = ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k))
            for tr in ((q[0], q[1], q[2]), (q[0], q[2], q[3])): W.tri(tuple(base + g * sides + h % sides for g, h in tr), tuple(uv(*x) for x in tr), 4, tag)
    for i in (0, n - 1):
        for k in range(1, sides - 1): q = (0, k + 1, k) if i == 0 else (0, k, k + 1); W.tri(tuple(base + i * sides + e for e in q), tuple((o[0] + r0 * math.cos(6.28 * e / sides) / .8, o[1] + r0 * math.sin(6.28 * e / sides) / .8) for e in q), 4, tag)


def bridge(xs, half, rad, deck):
    """poplar trunks from bank to bank, butt and top end by turns; deck = sticks laid across, held down by two thin poles"""
    top = 0
    for i, x in enumerate(xs):
        s = 1 if i % 2 else -1; r = rad * U(0.92, 1.08); e = half + U(-0.16, 0.16); W.pole([x + U(-.015, .015), -s * e, 0.03 + U(-.01, .01)], [x + U(-.02, .02), s * (half + U(-0.16, 0.16)), 0.035], r * 1.08, r * 0.86, sides=12, segs=8, bend=0.014, open_=(True, True)); top = max(top, 0.03 + r * 1.02)
    w = max(xs) - min(xs) + 2 * rad
    for y in (-half + 0.34, half - 0.34): W.pole([-w / 2 - U(.12, .22), y, -0.03 - rad - 0.035], [w / 2 + U(.12, .22), y + U(-.05, .05), -0.03 - rad - 0.03], 0.055, 0.046, sides=9, segs=3, bend=0.012, tag='post', open_=(True, True))      # a pole across under each end, on the bank
    if not deck:                                               # tied together instead
        for y in (-half * 0.36, half * 0.4):
            z = 0.03 - rad - 0.03; W.pole([-w / 2 - 0.10, y, z], [w / 2 + 0.13, y + 0.04, z], 0.034, 0.028, sides=8, segs=2, bend=0.01, tag='post', open_=(True, True))
            for x in (xs[0], xs[-1]): W.lash((x, y + 0.02, (0.03 + z) / 2 - 0.01), (0, 1, 0), (1, 0, 0), turns=3)
        return top
    y = -half + 0.42
    while y < half - 0.40:
        r = U(0.017, 0.028); l_ = w / 2 + U(0.03, 0.13)
        if R.rand() > 0.07: W.pole([-l_, y + U(-.03, .03), top + r * 0.75], [w / 2 + U(0.03, 0.13), y + U(-.03, .03), top + r * 0.75], r, r * 0.8, sides=7, segs=3, bend=0.012, tag='cover', open_=(True, True))
        y += U(0.075, 0.12)
    for x in (-w / 2 + 0.05, w / 2 - 0.05):
        z = top + 0.066; W.pole([x, -half + 0.30, z], [x + U(-.02, .02), half - 0.28, z], 0.024, 0.018, sides=8, segs=6, bend=0.006, tag='cover', open_=(True, True))
        for y in (-half * 0.62, U(-.1, .1), half * 0.60): W.lash((x, y, top + 0.036), (1, 0, 0), (0, 1, 0), turns=2)
    BOX.append((-w / 2 - 0.05, w / 2 + 0.05, -half + 0.38, half - 0.38, top - 0.10, top + 0.055)); return top


def dam():
    """wattle: driven stakes with willow rods woven through, brushwood with its butts upstream leaning on it. z = 0 is the water above it"""
    S = []; x = -1.62
    while x < 1.66: S.append((x + U(-.03, .03), U(-.03, .03), U(0.034, 0.046), U(-.03, .05), U(0.02, 0.10))); x += U(0.36, 0.46)
    H = [U(0.38, 0.62) for _ in S]
    for (x, y, r, lx, ly), t in zip(S, H): W.pole([x - lx, y - ly * 1.6, -1.25], [x + lx * 0.4, y + ly * 0.6, t], r * 1.1, r * 0.9, sides=9, segs=4, bend=0.012, tag='post', open_=(False, True))
    at = lambda s, z: (s[0] + s[3] * (0.4 - 1.4 * (0.3 - z) / 1.55), s[1] + s[4] * (0.6 - 2.2 * (0.3 - z) / 1.55)); z, row = -0.62, 0
    while z < 0.27:
        r = U(0.010, 0.017); a = 0 if R.rand() < 0.7 else R.randint(1, 3); b = len(S) if R.rand() < 0.7 else len(S) - R.randint(1, 3); P = []; sg = 1 if row % 2 else -1; first = at(S[a], z); P.append([first[0] - U(0.10, 0.30), first[1] + sg * 0.02 + U(-.04, .04), z + U(-.03, .02)])
        for k in range(a, b): c = at(S[k], z); P.append([c[0], c[1] + sg * (1 if k % 2 else -1) * (S[k][2] + r * 0.9), z + U(-.006, .006)])
        last = at(S[b - 1], z); P.append([last[0] + U(0.10, 0.34), last[1] + U(-.05, .05), z + U(-.05, .03)]); Q = []
        for i in range(len(P) - 1): Q += [P[i], [(p + q) / 2 for p, q in zip(P[i], P[i + 1])]]
        Q.append(P[-1]); Q = Q if R.rand() < 0.5 else Q[::-1]; tube(Q, r, r * 0.55, 5, 'weave'); z += r * U(1.7, 2.6); row += 1
    for i in range(170):                                        # brushwood
        x = U(-1.7, 1.7); l_ = U(0.8, 1.5); a = U(0.35, 1.0); z1 = U(0.0, 0.52); y1 = U(-0.16, -0.05); d = np.array([U(-.35, .35), -math.cos(a), -math.sin(a)]); d /= np.linalg.norm(d); T = np.array([x, y1, z1]); B_ = T + d * l_; k = np.array([U(-.06, .06), 0, U(-.10, .04)]); r = U(0.006, 0.015)
        P = [B_ + (T - B_) * f + k * math.sin(3.14 * f) for f in np.linspace(0, 1, 5)]; tube(P, r, r * 0.45, 4)
        if r > 0.009:                                          # its side twigs
            for f in (U(.45, .6), U(.65, .8)): q = P[0] + (P[-1] - P[0]) * f + k * math.sin(3.14 * f); e = (T - B_) / l_ * U(.18, .34) + np.array([U(-.16, .16), U(-.10, .02), U(-.02, .12)]); tube([q, q + e * 0.5 + [0, 0, 0.012], q + e], r * 0.5, r * 0.25, 4)
    BOX.append((-1.7, 1.7, -0.07, 0.07, -1.2, 0.28))


def sill():
    """two trunks across the bed behind stakes; z = 0 is the water, which just runs over the upper one"""
    W.pole([-3.3, 0.02, -0.13], [3.25, -0.03, -0.09], 0.165, 0.130, sides=14, segs=12, bend=0.010, open_=(True, True)); W.pole([3.0, 0.26, -0.40], [-2.7, 0.23, -0.41], 0.145, 0.115, sides=13, segs=10, bend=0.010, open_=(True, True))
    for x in (-2.75, -1.55, -0.35, 0.95, 2.2, 2.9): y = 0.225 + 0.02 * U(-1, 1); W.pole([x, y + (0.20 if abs(x) < 2.6 else 0.02), -1.3], [x + U(-.05, .05), y + U(-.02, .02) - (0.0 if abs(x) > 2.6 else -0.01), U(0.10, 0.30)], 0.056, 0.044, sides=9, segs=5, bend=0.010, tag='post', open_=(False, True))


def flume():
    """a hollowed trunk on two trestles, 4 m, for the last stretch of a mill's ditch. Water runs to +Y; origin = water surface at its lower end, which lies in the
    intake of GZ_WaterMill_01 or in the wide end of the next flume (0, -4, +0.07). In the mill's own axes: (1.8, -6.55, 2.905). The legs go 3.4 m down: what is too long ends in the ground"""
    P0, P1 = np.array([0, -4.16, 0.14]), np.array([0, 0.0, 0.05]); D = (P1 - P0) / np.linalg.norm(P1 - P0); LC = np.linalg.norm(P1 - P0); X1 = np.array([1.0, 0, 0]); SN = np.cross(X1, D); wide = lambda f: 1 - min(f / 0.16, 1) ** 2 * (3 - 2 * min(f / 0.16, 1))
    ro = lambda f: 0.250 - 0.018 * f + 0.075 * wide(f); ri = lambda f: 0.178 - 0.012 * f + 0.085 * wide(f); ctr = lambda f: P0 + D * LC * f + X1 * 0.022 * math.sin(5 * f) + SN * 0.018 * math.sin(4.2 * f + 0.4) * min(f, 1 - f) * 3; NO, seg = 15, 15; nn = 2 * NO - 1; b = len(W.v); o = U(0, 4, 2)
    cs = lambda f: [(ro(f) * math.cos(q), ro(f) * math.sin(q)) for q in np.linspace(2.98, 6.44, NO)] + [(ri(f) * math.cos(q), ri(f) * math.sin(q) + 0.008) for q in np.linspace(6.40, 3.02, NO - 1)]; per = np.r_[0, np.cumsum([math.dist(cs(0.5)[k], cs(0.5)[(k + 1) % nn]) for k in range(nn)])]
    for i in range(seg):
        for x, y in cs(i / (seg - 1)): W.v.append(ctr(i / (seg - 1)) + X1 * (x + U(-.004, .004)) + SN * (y + U(-.004, .004)))
    for i in range(seg - 1):
        for k in range(nn):
            q = ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)); I = [b + g * nn + h % nn for g, h in q]; uv = [(o[0] + per[h] / 0.8, o[1] + LC * g / (seg - 1) / 0.8) for g, h in q]
            for t in ((0, 1, 2), (0, 2, 3)): W.tri(tuple(I[x] for x in t), tuple(uv[x] for x in t), 4, 'beam')
    for i in (0, seg - 1):
        for q in [[k, k + 1, nn - 2 - k, nn - 1 - k] for k in range(NO - 2)] + [[NO - 2, NO - 1, NO]]:
            for t in ((0, 1, 2), (0, 2, 3))[:len(q) - 2]: t = t[::-1] if i == 0 else t; W.tri(tuple(b + i * nn + q[x] for x in t), tuple((o[0] + cs(0.5)[q[x]][0] / .8, o[1] + cs(0.5)[q[x]][1] / .8) for x in t), 4, 'beam')
    for f in (0.20, 0.78):                                      # trestles as under the mill's trunk: a cross bar between two posts, tied
        c = ctr(f); z = c[2] - ro(f) - 0.046; s_ = U(-.03, .03); W.pole([-0.55 + s_, c[1], z + 0.008], [0.57 + s_, c[1] + 0.02, z - 0.008], 0.052, 0.045, sides=9, segs=5, bend=0.006, tag='post', open_=(True, True))
        for sx in (-1, 1): h = U(0.20, 0.36); W.pole([0.62 * sx, c[1] + 0.105, -3.4], [0.39 * sx, c[1] + 0.105, h], 0.064, 0.048, sides=9, segs=6, bend=0.007, tag='post', open_=(False, True)); W.lash((0.415 * sx, c[1] + 0.05, z), (-0.07 * sx, 0, 1), (1, 0.02, -0.02), turns=3)
    lev = lambda f: np.array([0, 0, 0.04 * (1 - f)]); deep = lambda f: ctr(f)[2] - lev(f)[2]      # the water falls 4 cm on its way
    print('river', [[*[round(float(q), 3) for q in (ctr(f)[0], lev(f)[2], ctr(f)[1])], round(2.06 * math.sqrt(ri(f) ** 2 - deep(f) ** 2), 3)] for f in (0, 0.08, 0.16, 0.5, 1)], 'depth', [round(float(ri(f) - deep(f)), 3) for f in (0, 0.25, 0.5, 0.75, 1)])      # for GZ_MillWaterPlugin.c


top = {'GZ_MillFlume_4m': flume, 'GZ_PoleBridge_01': lambda: bridge((-0.27, -0.09, 0.10, 0.28), 1.9, 0.088, True), 'GZ_PoleBridge_02': lambda: bridge((-0.22, 0.02, 0.24), 2.75, 0.110, False), 'GZ_BrushDam_01': dam, 'GZ_LogSill_01': sill}[NAME]()
bpy.ops.wm.read_factory_settings(use_empty=True); A = ch_wood.arrays(W); L = ch_wood.levels(A); used = [i + 4 for i in range(5) if (A[3] == i + 4).any()]; MI = {m: i for i, m in enumerate(used)}
if NAME == 'GZ_BrushDam_01':                                   # many thin rods: the wood kit's own shares are too small for them
    f = lambda q: ch_wood.lighter(A, q); L = [A[:5], f(0.5), f(0.25), f(0.12)]
for i, (V, F, UV, M, N) in enumerate([x[:5] for x in L]):
    me = bpy.data.meshes.new('%s_LOD%d' % (NAME, i)); me.from_pydata(np.asarray(V).tolist(), [], np.asarray(F).tolist()); [me.materials.append(bpy.data.materials.get(ch_wood.SLOTS[m - 4]) or bpy.data.materials.new(ch_wood.SLOTS[m - 4])) for m in used]
    me.polygons.foreach_set('material_index', [MI.get(int(m), 0) for m in M]); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(UV, np.float32).ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); me.update(); assert len(me.polygons) == len(F); me.normals_split_custom_set(np.asarray(N).reshape(-1, 3).tolist()); o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o)
solid = np.isin(A[5], ['beam', 'post']); u, r_ = np.unique(A[1][solid], return_inverse=True); S_ = (A[0][u], r_.reshape(-1, 3), A[2][solid], A[3][solid], A[4][solid]); q = ch_wood.lighter(S_, min(1.0, 900 / solid.sum())); ch_wood.collider((q[0], q[1], q[2], q[3], q[4], np.array(['beam'] * len(q[1]))), 'UTM_%s_Wood' % NAME)
for i, (x0, x1, y0, y1, z0, z1) in enumerate(BOX):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]; f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; me = bpy.data.meshes.new('b'); me.from_pydata(v, [], [t for q in f for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]); me.materials.append(bpy.data.materials['ClayCompound_Wood']); o = bpy.data.objects.new('UCX_%s_%02d' % (NAME, i), me); bpy.context.scene.collection.objects.link(o)
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects[NAME + '_LOD0']; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
rep = dict(lods=[len(x[1]) for x in L], slots=[ch_wood.SLOTS[m - 4] for m in used], colliders=[o.name for o in bpy.context.scene.objects if o.name[:3] in ('UTM', 'UCX')], collider_tris=len(bpy.data.objects['UTM_%s_Wood' % NAME].data.polygons), lo=np.asarray(A[0]).min(0).round(2).tolist(), hi=np.asarray(A[0]).max(0).round(2).tolist()); json.dump(rep, open(os.path.join(OUT, NAME + '.json'), 'w'), indent=1); print('DONE', NAME, rep)
