"""Adds LOD1..3 to finished FBX files that have only LOD0. LOD0, colliders, sockets and materials are written back as they were read; every export is read in again and
compared number by number.
  blender --factory-startup -b --python-exit-code 1 --python add_lods.py -- <out folder> <fbx> [<fbx> ...]
Kinds (by folder / name, or AL_KIND): shell = tunnel walls: joint planes (LOD1), open borders and the water stay; stones = many small bodies: the smallest drop out, the
rest get simpler; heap = crumpled cloth full of little holes, where collapsing edges gets stuck: points are merged on a grid; solid = anything else. Env: AL_RATIOS, default 0.4,0.12,0.03 (up to 2500 triangles 0.55,0.2,0.06). The second UV set (baked maps) and the normals are read back from the LOD0 surface.
Prints for each LOD: triangles, distance to LOD0 as pixels on a 1080 screen at the size where the engine switches to it, share of the area where a texture is more than 2x stretched or squeezed."""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT, *FILES = sys.argv[sys.argv.index('--') + 1:]; os.makedirs(OUT, exist_ok=True); SWITCH = (0.5, 0.15, 0.02)      # screen height share below which LOD1, 2, 3 are used (engine default)


def kind(p):
    n = os.path.basename(p); return os.environ.get('AL_KIND') or ('stones' if 'TT_Sup_Detail' in n or 'Kindling' in n else 'heap' if '_Fallen' in n else 'shell' if '/Karez/' in p.replace(os.sep, '/') and 'Bed' not in n else 'solid')


def get(d, a, n, t=np.float32): x = np.empty(n, t); d.foreach_get(a, x); return x


class M:
    """arrays of a triangle mesh"""
    def __init__(s, me):
        s.n = len(me.polygons); assert len(me.loops) == 3 * s.n, 'triangles only'; s.v = get(me.vertices, 'co', 3 * len(me.vertices)).reshape(-1, 3).astype(float); s.f = get(me.loops, 'vertex_index', 3 * s.n, np.int32).reshape(-1, 3); s.m = get(me.polygons, 'material_index', s.n, np.int32)
        s.uv = [get(u.data, 'uv', 6 * s.n).reshape(-1, 3, 2) for u in me.uv_layers]; s.nor = get(me.corner_normals, 'vector', 9 * s.n).reshape(-1, 3, 3); s.col = [get(c.data, 'color', 4 * len(c.data)) for c in me.color_attributes]

    def area(s): p = s.v[s.f]; return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2


def bodies(n, e):
    p = np.arange(n)
    while 1:
        q = p.copy(); np.minimum.at(q, e[:, 0], p[e[:, 1]]); np.minimum.at(q, e[:, 1], p[e[:, 0]]); q = q[q]
        if (q == p).all(): return p
        p = q


def edges(d):
    """edge -> its one or two faces; same UV on both sides, per set"""
    E = np.sort(np.stack([d.f, np.roll(d.f, -1, 1)], -1).reshape(-1, 2), 1); F = np.repeat(np.arange(d.n), 3); u, ix, c = np.unique(E, axis=0, return_inverse=True, return_counts=True); ix = ix.ravel(); o = np.argsort(ix, kind='stable'); st = np.r_[0, np.cumsum(c)[:-1]]
    two = c == 2; a, b = o[st[two]], o[st[two] + 1]; cont = []      # loop numbers (3 * face + corner) on both sides
    for U in d.uv:
        L = U.reshape(-1, 2); nx = lambda l: l // 3 * 3 + (l + 1) % 3; V = d.f.ravel(); fl = V[a] != V[b]; b0, b1 = np.where(fl, nx(b), b), np.where(fl, b, nx(b)); cont.append((np.abs(L[a] - L[b0]).max(1) < 1e-5) & (np.abs(L[nx(a)] - L[b1]).max(1) < 1e-5))
    return u, c, two, F[a], F[b], cont


def near(tree, P):
    r = [tree.find_nearest(Vector(p)) for p in P]; return np.array([x[0] for x in r], float), np.array([x[2] for x in r]), np.array([x[3] for x in r], float)


def bary(d, loc, i):
    p = d.v[d.f[i]]; a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]; w = loc - p[:, 0]; aa, ab, bb, wa, wb = [(x * y).sum(1) for x, y in ((a, a), (a, b), (b, b), (w, a), (w, b))]; q = np.maximum(aa * bb - ab * ab, 1e-18); s, t = (bb * wa - ab * wb) / q, (aa * wb - ab * wa) / q; return np.clip(np.stack([1 - s - t, s, t], 1), 0, 1)


GRID = 1024; BC = np.array([(i / 7, j / 7, 1 - (i + j) / 7) for i in range(8) for j in range(8 - i)])


def sheet(uv):
    """which pixels of a texture sheet the model uses (one pixel of margin); None for tiling textures, there no place is empty"""
    if uv.min() < -0.02 or uv.max() > 1.02: return None
    m = np.zeros((GRID, GRID), bool); q = uv * GRID - 0.5
    for t in q:
        lo = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0); hi = np.minimum(np.ceil(t.max(0)).astype(int) + 2, GRID); X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); a, b, c = t; D = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(D) < 1e-9: continue
        u = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / D; v = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / D; m[lo[1]:hi[1], lo[0]:hi[0]] |= (u >= 0) & (v >= 0) & (u + v <= 1)
    P = np.clip((np.einsum('kc,ncd->nkd', BC, uv) * GRID).astype(int), 0, GRID - 1); m[P[:, :, 1], P[:, :, 0]] = True; g = m.copy()  # also skins that sit on one point of the sheet
    for ax in (0, 1): g |= np.roll(g, 1, ax) | np.roll(g, -1, ax)
    return g


def empty(m, uv): P = np.clip((np.einsum('kc,ncd->nkd', BC, uv) * GRID).astype(int), 0, GRID - 1); return (~m[P[:, :, 1], P[:, :, 0]]).mean(1)


def share(key, X, close):
    """corners with the same key and nearly the same value get their common mean: only equal corners share a vertex in the engine"""
    X = X.copy(); left = np.arange(len(X))
    while len(left):
        _, first, ix = np.unique(key[left], return_index=True, return_inverse=True); ix = ix.ravel(); v = X[left]; ok = close(v, v[first][ix]); ok[first] = True; n = np.bincount(ix[ok], minlength=len(first)); X[left[ok]] = np.stack([np.bincount(ix[ok], v[ok][:, k], len(first)) / n for k in range(v.shape[1])], 1)[ix[ok]]; left = left[~ok]
    return X


def lod(ob, d, level, ratio, knd, planes, tree, isl):
    me = ob.data.copy(); o = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(o); o.matrix_world = ob.matrix_world; u, c, two, fa, fb, cont = isl['e']; keep = np.ones(d.n, bool); W = np.ones(len(d.v)); names = [m.name.split('.')[0] if m else '' for m in ob.data.materials]
    if knd == 'stones':
        b = isl['b'][d.f[:, 0]]; A = d.area(); ids, ix = np.unique(b, return_inverse=True); s = np.bincount(ix, A); o_ = np.argsort(-s); n = max(1, int(len(ids) * (0.8, 0.40, 0.14)[level - 1])); ratio = max(ratio, n * min((12, 9, 5)[level - 1], d.n / len(ids) * (0.7, 0.6, 0.4)[level - 1]) / d.n); big = np.zeros(len(ids), bool); big[o_[:n]] = True; keep = big[ix]
    else:
        # weight 0 = stays. Tunnel walls: joints, holes, water; joints at LOD1 only (from LOD2 on the gap is under a pixel). Seams of the textures only
        # near by and where there are few: on a mesh full of seams everything between them would have to give way
        P = lambda v: W.__setitem__(np.unique(v), 0.0)
        if knd == 'shell' and level < 3: P(u[c != 2]); q0 = (W == 0).sum(); q1 = (W == 0).sum(); [P(d.f[d.m == i]) for i, n in enumerate(names) if 'Water' in n]; q2 = (W == 0).sum()
        if level == 1: [P(u[two][~k]) for k in cont if len(np.unique(u[two][~k])) < 0.12 * len(d.v)]
        mw = np.array(ob.matrix_world); pw = d.v @ mw[:3, :3].T + mw[:3, 3]
        for pt, ax in planes if level < 2 else (): W[(np.abs((pw - pt) @ ax) < 0.03) & (np.linalg.norm(pw - pt, axis=1) < 6)] = 0.0
    if knd == 'shell' and level < 3: print('    stay: open borders %d, material borders %d, water %d, seams and joints %d of %d points' % (q0, q1 - q0, q2 - q1, (W == 0).sum() - q2, len(W)))
    if knd == 'shell' and level == 1: ratio = max(ratio, min(0.6, 0.22 + 2 * (W == 0).sum() / d.n))  # points that stay need their triangles on top
    g = o.vertex_groups.new(name='w'); [g.add(np.nonzero(W == w)[0].tolist(), float(w), 'REPLACE') for w in np.unique(W)]
    if not keep.all():
        me.polygons.foreach_set('select', ~keep); import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[f.index]], context='FACES'); bm.to_mesh(me); bm.free()
    if knd == 'heap':
        lo, hi = 0.0, 0.3 * np.ptp(d.v, axis=0).max()

        def merge(cell):
            _, ix = np.unique(np.floor(d.v / cell + 0.5).astype(int), axis=0, return_inverse=True); ix = ix.ravel(); c_ = np.stack([np.bincount(ix, d.v[:, k]) / np.bincount(ix) for k in range(3)], 1); f = ix[d.f]; ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2]); q_ = c_[f]; ok &= np.linalg.norm(np.cross(q_[:, 1] - q_[:, 0], q_[:, 2] - q_[:, 0]), axis=1) > 1e-9
            n_ = np.cross(q_[:, 1] - q_[:, 0], q_[:, 2] - q_[:, 0]); ok &= (n_ * isl['n']).sum(1) > 0; f, m_ = f[ok], d.m[ok]; _, one = np.unique(np.sort(f, 1), axis=0, return_index=True); return c_, f[one], m_[one]
        for _ in range(18): c1 = (lo + hi) / 2; lo, hi = (c1, hi) if len(merge(c1)[1]) > ratio * d.n else (lo, c1)
        c_, f_, m_ = merge(hi); use = np.unique(f_); inv = np.zeros(len(c_), int); inv[use] = np.arange(len(use)); me = bpy.data.meshes.new('h'); me.from_pydata(c_[use].tolist(), [], inv[f_].tolist()); [me.materials.append(k) for k in ob.data.materials]; me.polygons.foreach_set('material_index', m_.astype(np.int32)); [me.uv_layers.new(name=k.name) for k in ob.data.uv_layers]; me.update(); bpy.data.objects.remove(o); o = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(o); keep = np.ones(d.n, bool); ratio = len(f_) / d.n
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1.0, ratio * d.n / keep.sum()); m.use_collapse_triangulate = True; m.vertex_group = 'w'; m.vertex_group_factor = 1.0; m.show_viewport = knd != 'heap'
    new = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); new.validate(); x = M(new); r = bpy.data.objects.new(ob.name.split('_LOD0')[0] + '_LOD%d' % level, new); new.name = r.name; bpy.context.scene.collection.objects.link(r); r.matrix_world = ob.matrix_world
    # what belongs to the surface comes from LOD0: corner points a little inside the triangle, so a corner on a seam picks its own side; on thin things the side that looks the same way
    q = x.v[x.f]; mid = q.mean(1, keepdims=True); fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12); fn3 = np.repeat(fn, 3, 0); size = np.ptp(d.v, axis=0).max()

    def hit1(P, n, tree, ids):
        loc, i, _ = near(tree, P); i = ids[i]
        for k in (0.004, 0.012, 0.03):
            j = np.nonzero((isl['n'][i] * n).sum(1) < 0.2)[0]
            if not len(j): break
            l2, i2, _ = near(tree, P[j] + n[j] * k * size); i2 = ids[i2]; ok = (isl['n'][i2] * n[j]).sum(1) >= 0.2; loc[j[ok]], i[j[ok]] = l2[ok], i2[ok]
        return loc, i
    own = isl['b'][d.f[:, 0]]; xb = bodies(len(x.v), edges(x)[0])[x.f[:, 0]]; split = 1 < len(np.unique(own)) <= 40; votes = {}

    def hit(P, n):
        loc, i = hit1(P, n, tree, np.arange(d.n))
        if not split: return loc, i
        tb = np.repeat(xb, len(P) // x.n)                       # grain in a basket, a lid on a pot: only the same body counts, not the nearest surface
        for t in np.unique(tb):
            g = np.nonzero(tb == t)[0]
            if t not in votes: u_, c_ = np.unique(own[i[g]], return_counts=True); votes[t] = u_[c_.argmax()]
            w_ = g[own[i[g]] != votes[t]]
            if len(w_): fs = np.nonzero(own == votes[t])[0]; loc[w_], i[w_] = hit1(P[w_], n[w_], BVHTree.FromPolygons(d.v.tolist(), d.f[fs].tolist()), fs)
        return loc, i
    loc, i = hit((q + 0.12 * (mid - q)).reshape(-1, 3), fn3); w = bary(d, loc, i); N = (d.nor[i] * w[:, :, None]).sum(1); vn = get(new.vertices, 'normal', 3 * len(x.v)).reshape(-1, 3)[x.f.ravel()]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    bad = (N * fn3).sum(1) < 0.25; N[bad] = vn[bad]; b2 = (N * fn3).sum(1) < 0.25; N[b2] = fn3[b2]; vk = x.f.ravel().astype(np.int64); N = share(vk, N, lambda a, b: (a * b).sum(1) > 0.85); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    # texture places: all corners in one UV part = as on LOD0; else the map of the part under the middle, carried on over its edge
    mloc, mi = hit(mid[:, 0], fn); off = []; tri = d.v[d.f[mi]]; e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]; aa, ab, bb = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1); det = np.maximum(aa * bb - ab * ab, 1e-18); ww = q - tri[:, :1]; wa, wb = (ww * e1[:, None]).sum(2), (ww * e2[:, None]).sum(2); ss, tt = (bb[:, None] * wa - ab[:, None] * wb) / det[:, None], (aa[:, None] * wb - ab[:, None] * wa) / det[:, None]; hard = det > 1e-16; void = []
    for k in range(len(x.uv)):
        want = (d.uv[k][i] * w[:, :, None]).sum(1).reshape(-1, 3, 2); part = isl['u'][k][i].reshape(-1, 3); one = (part == part[:, :1]).all(1); c0 = want.mean(1, keepdims=True); T = d.uv[k][mi]; ext = T[:, :1] + ss[:, :, None] * (T[:, 1:2] - T[:, :1]) + tt[:, :, None] * (T[:, 2:] - T[:, :1]); mine = part == isl['u'][k][mi][:, None]
        full = c0 + (want - c0) / 0.88; ext = np.where(mine[:, :, None], want + 0.12 * (want - ext.mean(1, keepdims=True)), ext); have = x.uv[k]; err = np.abs(have + 0.12 * (have.mean(1, keepdims=True) - have) - want).max((1, 2)); span = np.ptp(d.uv[k].reshape(-1, 2), axis=0).max(); wrong = err > 0.012 * span
        new_ = np.where((wrong & one)[:, None, None], full, have); new_ = new_.astype(float); sh = isl['sheet'][k]
        lab = np.where(one[:, None], part, isl['u'][k][mi][:, None]).ravel().astype(np.int64)

        def weld(): new_[:] = share(vk * (d.n + 1) + lab, new_.reshape(-1, 2).astype(float), lambda a, b: np.abs(a - b).max(1) < 0.012 * span).reshape(-1, 3, 2)
        if sh is None: new_ = np.where((wrong & ~one & hard)[:, None, None], ext, new_); weld()
        else:
            # a texture sheet has gaps between its parts: such triangles stay inside the part under their middle, corners go to its nearest place; what still touches a gap is drawn in towards that middle
            un = isl['u'][k]; todo = np.nonzero(~one)[0]
            for pt in np.unique(un[mi[todo]]):
                fs = np.nonzero(un == pt)[0]; g = todo[un[mi[todo]] == pt]; bt = BVHTree.FromPolygons(d.v.tolist(), d.f[fs].tolist()); l3, i3, _ = near(bt, q[g].reshape(-1, 3)); i3 = fs[i3]; new_[g] = (d.uv[k][i3] * bary(d, l3, i3)[:, :, None]).sum(1).reshape(-1, 3, 2)
            weld(); cen = (d.uv[k][mi] * bary(d, mloc, mi)[:, :, None]).sum(1)[:, None]; base = new_.copy()
            for f_ in (0.8, 0.6, 0.4, 0.2, 0.05): e_ = empty(sh, new_) > 0.03; new_[e_] = (cen + (base - cen) * f_)[e_]
            void.append(100 * (x.area() * empty(sh, new_)).sum() / x.area().sum())
        x.uv[k] = new_; new.uv_layers[k].data.foreach_set('uv', new_.astype(np.float32).ravel())
        A = x.area(); dens = lambda U, A: np.sqrt(np.abs((U[:, 1, 0] - U[:, 0, 0]) * (U[:, 2, 1] - U[:, 0, 1]) - (U[:, 1, 1] - U[:, 0, 1]) * (U[:, 2, 0] - U[:, 0, 0])) / 2 / np.maximum(A, 1e-12)); r0 = dens(d.uv[k], d.area())[mi]; r1 = dens(new_, A); off.append(100 * A[(r1 > 2 * r0) | (r1 < 0.5 * r0)].sum() / A.sum())
    new.polygons.foreach_set('use_smooth', np.ones(x.n, bool)); new.update(); new.normals_split_custom_set(N.tolist())
    cor = np.concatenate([x.f.reshape(-1, 1).astype(float), np.round(N, 3)] + [np.round(k.reshape(-1, 2), 5) for k in x.uv], 1); nv = len(np.unique(cor, axis=0))
    # both ways: how far the simpler surface is off the first one (stones that dropped out are not counted)
    t2 = BVHTree.FromPolygons(x.v.tolist(), x.f.tolist()); rng = np.random.default_rng(1); fc = np.nonzero(keep)[0]; pick = rng.choice(fc, min(4000, len(fc)), p=d.area()[fc] / d.area()[fc].sum()); dev = np.r_[near(tree, x.v)[2], near(t2, d.v[d.f[pick]].mean(1))[2]]; px = SWITCH[level - 1] * 1080 / size
    return r, 'LOD%d %6d tris %4.1f%% %5d verts | off mean %.2f 99%% %.2f max %.1f px | textures stretched %s %% | own normals %.1f %% | empty texture %s %%' % (level, x.n, 100 * x.n / d.n, nv, dev.mean() * px, np.quantile(dev, .99) * px, dev.max() * px, '/'.join('%.1f' % v for v in off), 100 * bad.mean(), '/'.join('%.2f' % v for v in void) or '-')


def load(p): bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=p, colors_type='LINEAR'); [bpy.data.images.remove(i) for i in list(bpy.data.images)]; return list(bpy.data.objects)  # no image links: they carry folder names of the PC that made them, the engine takes textures from the .emat


def state(obs):
    r = {}
    for o in obs:
        if '_LOD' in o.name and '_LOD0' not in o.name: continue
        d = M(o.data) if o.type == 'MESH' else None; r[o.name.replace('_LOD0.001', '_LOD0')] = (np.array(o.matrix_world), o.parent.name if o.parent else '', d, [m.name if m else '' for m in o.data.materials] if d else [], [u.name for u in o.data.uv_layers] if d else [])
    return r


def same(a, b):
    if a.keys() != b.keys(): return 'objects %s' % (a.keys() ^ b.keys())
    for k in a:
        (m, p, d, t, u), (m2, p2, d2, t2, u2) = a[k], b[k]
        if np.abs(m - m2).max() > 1e-5 or p != p2 or t != t2 or u != u2: return k + ' transform, material or UV names'
        if d and (d.n != d2.n or len(d.v) != len(d2.v) or (d.f != d2.f).any() or (d.m != d2.m).any() or np.abs(d.v - d2.v).max() > 1e-5 or any(np.abs(x - y).max() > 1e-6 for x, y in zip(d.uv, d2.uv)) or len(d.col) != len(d2.col) or any(np.abs(x - y).max() > 0.003 for x, y in zip(d.col, d2.col))): return k + ' mesh'
        if d and '_LOD0' in k and np.degrees(np.arccos(np.clip((d.nor * d2.nor).sum(2), -1, 1))).max() > 1.0: return k + ' normals %.2f deg' % np.degrees(np.arccos(np.clip((d.nor * d2.nor).sum(2), -1, 1))).max()
    return ''


for p in FILES:
    name = os.path.basename(p)[:-4]; obs = load(p); first = state(obs); L = [o for o in obs if o.type == 'MESH' and '_LOD' in o.name]; assert len(L) == 1, 'has LODs: %s' % [o.name for o in L]
    ob = L[0]; ob.name = ob.name.replace('_LOD0.001', '_LOD0'); d = M(ob.data); knd = kind(p); e = edges(d); tree = BVHTree.FromPolygons(d.v.tolist(), d.f.tolist()); planes = []
    for x in obs:
        if x.type == 'EMPTY' and x.name.split('.')[0].isdigit(): ax = np.array(x.matrix_world.to_3x3() @ Vector((0, 0, 1))); ax[2] = 0; planes.append((np.array(x.matrix_world.translation), ax / max(np.linalg.norm(ax), 1e-9)))
    fn = np.cross(d.v[d.f[:, 1]] - d.v[d.f[:, 0]], d.v[d.f[:, 2]] - d.v[d.f[:, 0]]); isl = dict(sheet=[sheet(k) for k in d.uv], n=fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12), e=e, b=bodies(len(d.v), e[0]), u=[bodies(d.n, np.c_[e[3], e[4]][k]) for k in e[5]]); print('MODEL', name, knd, d.n, 'tris,', len(np.unique(isl['b'])), 'bodies, UV parts', [len(np.unique(k)) for k in isl['u']], 'seam points %s %%' % [round(100 * len(np.unique(e[0][e[2]][~k])) / len(d.v)) for k in e[5]]); made = []; last = d.n
    for lv, r in enumerate([float(x) for x in os.environ.get('AL_RATIOS', '0.4,0.12,0.03' if d.n > 2500 else '0.55,0.2,0.06').split(',')], 1):
        o, t = lod(ob, d, lv, r, knd, planes, tree, isl); n = len(o.data.polygons)
        if n > 0.75 * last: print('  dropped', t); bpy.data.objects.remove(o); continue
        if made and o.name[-1] != str(len(made) + 1): o.name = name + '_LOD%d' % (len(made) + 1)
        made.append(o); last = n; print('  ' + t)
    bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active = ob; f = os.path.join(OUT, name + '.fbx')
    bpy.ops.export_scene.fbx(filepath=f, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO', colors_type='LINEAR')
    bad = same(first, state(load(f))); print('  LOD0, colliders, sockets', 'DIFFER: ' + bad if bad else 'identical', '| objects', sorted(o.name for o in bpy.data.objects))
