"""ClayCompound_LatrinePile: what lies under the squatting slot. A low mound of old waste, earth and ash, with separately modelled lumps on it: grey and
slumped at the foot, brown further up, dark and moist on top.
  blender --factory-startup -b --python-exit-code 1 --python ch_pile.py
Origin = middle of the heap on the vault floor. Every lump is a swept roll with its own clean UVs; the lumps share twelve relief patches (4 per age) in the
atlas, the mound has the big patch. Mask: R ash and earth, G fresh and dark, B straw."""
import ast, bpy, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); NAME = 'ClayCompound_LatrinePile'; OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); RES = 2048
src = open(os.path.join(HERE, 'ch_door.py'), encoding='utf-8').read(); exec(compile(ast.Module([n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ('noise', 'save')], []), 'ch_door', 'exec'))
rs = np.random.RandomState(2031); S, N = 0.96, 385; ax = np.linspace(-S / 2, S / 2, N); X, Y = np.meshgrid(ax, ax); D = ax[1] - ax[0]
q = np.hypot((X + 0.03 * noise(rs, N, N, 4, 4)) / 0.44, (Y + 0.03 * noise(rs, N, N, 4, 4)) / 0.41); H0 = 0.115 * (1 - np.clip(q, 0, 1.25) ** 1.6) * (1 + .15 * noise(rs, N, N, 5, 5)) + 0.007 * noise(rs, N, N, 14, 14); H = H0.copy()
at = lambda A, x, y: A[np.clip(((np.asarray(y) + S / 2) / D).astype(int), 0, N - 1), np.clip(((np.asarray(x) + S / 2) / D).astype(int), 0, N - 1)]
COILS = []
for age, n, spread, sink in ((0, 40, .235, .40), (1, 34, .140, .20), (2, 16, .070, .08)):
    for _ in range(n):
        c = rs.normal(0, spread, 2); d = np.hypot(*c); c = c * min(1, .36 / max(d, 1e-6)); ln = rs.uniform(.045, .15) if rs.rand() < .75 else rs.uniform(.025, .045); r = rs.uniform(.0135, .0215); a = rs.uniform(0, 6.28); bend = rs.uniform(-1, 1) * rs.choice([4, 11, 20]); m = 25
        t = np.linspace(-.5, .5, m); an = a + bend * t * ln + .5 * np.sin(t * 5 + a); P = np.stack([np.cos(an).cumsum(), np.sin(an).cumsum()], 1) * ln / m; P += c - P.mean(0); w = lambda v, k: np.convolve(np.pad(v, k, 'edge'), np.ones(2 * k + 1) / (2 * k + 1), 'valid')
        h = np.maximum(at(H, P[:, 0], P[:, 1]), 0.0); sl = np.arange(m) * ln / m; h = w((h[None] - 0.55 * np.abs(sl[None] - sl[:, None])).max(1), 4); k_ = 0.6 + 0.4 * (age / 2); z = h + r * k_ * (1 - 2 * sink); ends = rs.uniform(.25, .75, 2); T = np.linspace(0, 1, m)
        rad = r * np.minimum(1, np.minimum((T / (.10 + .22 * ends[0]) + .02) ** .5, ((1 - T) / (.10 + .22 * ends[1]) + .02) ** .5)) * (1 + .09 * np.sin(T * ln / r * 2.3 + a) + .05 * np.sin(T * ln / r * 5.1))
        COILS.append((age, np.column_stack([P, z]), rad, k_, ln, r, rs.randint(4)))
        for (x, y, z0), q_ in zip(COILS[-1][1], rad): d2 = (X - x) ** 2 + (Y - y) ** 2; s = d2 < q_ * q_; H[s] = np.maximum(H[s], z0 + np.sqrt(q_ * q_ - d2[s]) * k_ * .9)
# ---- relief, occlusion and mask: mound patch (1340 px a side) + 12 roll patches
R_, A_, M_, own = np.zeros((RES, RES), np.float32), np.ones((RES, RES), np.float32), np.zeros((RES, RES, 3), np.float32), np.zeros((RES, RES), bool); PM = 1340; PW, PH, GAP = 210, 250, 14


def blur(a, r):
    k = np.exp(-0.5 * (np.arange(-3 * r, 3 * r + 1) / r) ** 2); k /= k.sum()
    for _ in range(2): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 3 * r, 'edge'), k, 'valid'), 0, a).T
    return a


def crack(rs, h, w, cy, cx, wd): return np.clip(1 - np.abs(noise(rs, h, w, cy, cx) + .25 * noise(rs, h, w, cy * 3, cx * 3)) / wd, 0, 1)


ix = np.linspace(0, N - 1.001, PM); i0 = ix.astype(int); fr = ix - i0; rz = lambda a: (lambda b: b[:, i0] * (1 - fr) + b[:, i0 + 1] * fr)(a[i0] * (1 - fr)[:, None] + a[i0 + 1] * fr[:, None]); n_ = lambda k: noise(rs, PM, PM, k, k)
hh = 0.0030 * n_(22) + 0.0024 * n_(44) + 0.0012 * n_(90) + 0.0005 * n_(260); ck = crack(rs, PM, PM, 13, 13, .10) * np.clip(n_(9) * 1.6 - .1, 0, 1) * np.clip(.7 + .6 * n_(70), 0, 1); hh -= .0026 * ck; occ = blur(H - H0, 7); lo = blur(H, 4) - H; ao = np.clip(1 - rz(np.clip(occ, 0, .03)) * 16, .35, 1) * (1 - .55 * ck)
R_[:PM, :PM] = hh; A_[:PM, :PM] = ao; M_[:PM, :PM] = np.stack([np.clip(.50 + .45 * n_(6) + .3 * n_(30), 0, 1), np.clip(rz(occ) * 40 * (rz(np.hypot(X, Y)) < .16) - .1, 0, .8), np.clip((n_(48) - .45) * 4, 0, .45) * np.clip(n_(7) + .3, 0, 1)], 2); own[:PM, :PM] = True
PATCH = {}
for j in range(12):
    age, x0, y0 = j // 4, PM + GAP + (j % 3) * (PW + GAP), 6 + (j // 3) * (PH + GAP); n_ = lambda a, b: noise(rs, PH, PW, a, b); u, v = np.meshgrid(np.linspace(0, 1, PW), np.linspace(0, 1, PH))
    h = .0011 * n_(9, 5) + .0006 * n_(22, 16) + .0003 * n_(60, 44); c1 = crack(rs, PH, PW, 6, 3, (.10, .07, .03)[age]); c2 = np.clip(1 - np.abs(np.sin(v * math.pi * rs.randint(4, 7) + 1.2 * n_(3, 3)) / .10), 0, 1) * np.clip(n_(5, 4) + .35, 0, 1); h -= (.0018, .0014, .0006)[age] * c1 + (.0008, .0014, .0018)[age] * c2      # drying cracks along, the pinches across
    s = np.s_[y0:y0 + PH, x0:x0 + PW]; under = np.clip(np.cos(u * 2 * math.pi) - .35, 0, 1); R_[s] = h; A_[s] = np.clip((1 - .32 * c1 - .25 * c2) * (1 - .55 * under), .2, 1); top = np.clip(.5 - np.cos(u * 2 * math.pi) * .6, 0, 1); ash = (.55, .16, 0)[age]
    M_[s] = np.stack([np.clip(ash + (.5, .3, 0)[age] * n_(7, 5) * 1.3, 0, 1) * (.35 + .65 * top) * (age < 2), np.clip((.0, .42, .95)[age] + (.05, .35, .08)[age] * n_(6, 4), 0, 1), np.clip((n_(12, 8) - .6) * 4, 0, .4) * (age == 0)], 2); own[s] = True; PATCH[j] = (x0, y0)
for _ in range(6):
    for ax_, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
        o2 = np.roll(own, sh, ax_) & ~own
        for a in (R_, A_, M_): a[o2] = np.roll(a, sh, ax_)[o2]
        own |= o2
PXM = PM / S; gy, gx = np.gradient(R_ * PXM); l = np.sqrt(gx * gx + gy * gy + 1); bpy.ops.wm.read_factory_settings(use_empty=True)
save(np.stack([.5 - .5 * gx / l, .5 + .5 * gy / l, np.zeros((RES, RES)), A_], 2), os.path.join(OUT, NAME + '_NMO.tif'), True); save(M_, os.path.join(OUT, NAME + '_MASK.tif'), False); print('PILE tilt', round(float(np.degrees(np.arccos(1 / l))[own].mean()), 1))
mat = bpy.data.materials.new(NAME); obs = []
for lod, (step, sides, segs, keep) in enumerate(((14, 8, 7, 0), (19, 6, 4, 0), (28, 5, 3, 0), (48, 4, 2, 1))):
    V, F, U, W = [], [], [], []; idx = list(range(0, N, step)); idx[-1] = N - 1; n = len(idx)
    for j in idx:
        for i in idx: V.append((ax[i], ax[j], max(H0[j, i], -.045)))
    pt = lambda k: (V[k][0], V[k][1])
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i; qd = (a, a + 1, a + n + 1, a + n)
            if max(V[k][2] for k in qd) < -.028: continue
            for tr in ((qd[0], qd[1], qd[2]), (qd[0], qd[2], qd[3])): F.append(tr); U.append([((pt(k)[0] + .7) / 32, (pt(k)[1] + .7) / 32) for k in tr]); W.append([(((pt(k)[0] / S + .5) * (PM - 1) + .5) / RES, ((pt(k)[1] / S + .5) * (PM - 1) + .5) / RES) for k in tr])
    for ci, (age, P, rad, flat, ln, r, var) in enumerate(COILS):
        if age < keep or lod == 2 and age == 0 and ci % 2: continue
        sg = max(2, round(segs * (.45 + .55 * ln / .15))); I = np.linspace(0, len(P) - 1, sg + 1).round().astype(int); tn = np.gradient(P, axis=0); tn /= np.linalg.norm(tn, axis=1)[:, None]; base = len(V); x0, y0 = PATCH[age * 4 + var]; off = (ci * .137 % 1, ci * .291 % 1); g = 2 * math.pi * r
        for k in I:
            sd = np.cross(tn[k], (0, 0, 1)); sd /= np.linalg.norm(sd); up = np.cross(sd, tn[k])
            for e in range(sides): an = 2 * math.pi * e / sides; V.append(tuple(P[k] + rad[k] * (-math.sin(an) * sd - math.cos(an) * up * flat)))
        fu = lambda j, e: ((e / sides * g + off[0]) / 32, (I[j] / 24 * ln + off[1]) / 32); fw = lambda j, e: ((x0 + 1 + e / sides * (PW - 2)) / RES, (y0 + 1 + I[j] / 24 * (PH - 2)) / RES)
        for j in range(sg):
            for e in range(sides):
                for tr in (((j, e), (j + 1, e + 1), (j + 1, e)), ((j, e), (j, e + 1), (j + 1, e + 1))): F.append([base + a * sides + b % sides for a, b in tr]); U.append([fu(*c) for c in tr]); W.append([fw(*c) for c in tr])
        for j, o_ in ((0, 1), (sg, -1)):
            V.append(tuple(P[I[j]] - tn[I[j]] * o_ * rad[I[j]] * .5)); tip = len(V) - 1
            for e in range(sides): tr = ((j, e + 1), (j, e)) if o_ > 0 else ((j, e), (j, e + 1)); F.append([base + a * sides + b % sides for a, b in tr] + [tip]); m_ = (j, e + .5); U.append([fu(*tr[0]), fu(*tr[1]), fu(*m_)]); W.append([fw(*tr[0]), fw(*tr[1]), fw(*m_)])
    me = bpy.data.meshes.new('%s_LOD%d' % (NAME, lod)); me.from_pydata([tuple(map(float, v)) for v in V], [], [list(map(int, f)) for f in F]); me.materials.append(mat); me.shade_smooth()
    for k, a in (('Float2', U), ('Atlas', W)): me.uv_layers.new(name=k).data.foreach_set('uv', np.array(a, np.float32).ravel())
    if lod == 0: vol = sum(p.normal.z * p.area for p in me.polygons if p.index < 2 * (n - 1) ** 2); C0 = np.array([p.center for p in me.polygons]); print('PILE first faces look up', me.polygons[0].normal.z > 0)
    o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); obs.append(o)
# rolls must face outwards: rays from outside may not meet a back face first
from mathutils import Vector; import random
random.seed(1); o = obs[0]; bk = 0
for _ in range(4000):
    e = Vector((random.uniform(-.4, .4), random.uniform(-.4, .4), .6)); d = (Vector((random.uniform(-.3, .3), random.uniform(-.3, .3), .05)) - e).normalized(); h = o.ray_cast(e, d); bk += h[0] and h[2].dot(d) > 0
print('PILE rays meeting a back face', bk, 'of 4000')
c = obs[3].copy(); c.data = obs[3].data.copy(); c.name = 'UTM_%s_Heap' % NAME; bpy.context.scene.collection.objects.link(c); obs.append(c)
for o in bpy.context.scene.objects: o.select_set(True)
bpy.context.view_layer.objects.active = obs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH'}, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO'); print('PILE tris', [len(o.data.polygons) for o in obs], 'height', round(float(H.max()), 3), 'size', [round(v, 2) for v in obs[0].dimensions])
