"""Models of the concrete canal. Blender x = right, y = along the canal (engine z), z = up, 0 = water.
  blender --factory-startup -b --python-exit-code 1 --python cc_build.py            all pieces -> ~/Documents/Shashpul_concrete_canal/build
Straight pieces start at y = 0 and run to +y. Corner pieces: origin on the corner, water comes along +y and turns right by the angle in the name; turned round they serve left bends."""
import bpy, json, os, sys, zlib
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from cc_profile import *
import cc_place
OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_concrete_canal', 'build'); os.makedirs(OUT, exist_ok=True); MAT = 'GZ_ConcreteCanal'; PROUD = 0.012; FOOTH = 1.0
FH = np.array([(0.0, 0.0), (0.425, 0.0), (0.445, -0.02), (0.460, -FOOTH)]); FV = np.array([0.93, 0.965, 0.985, V[-1]])      # the block below: half cross-section, place on the strip
bpy.ops.wm.read_factory_settings(use_empty=True)


def normals(P):
    d = np.diff(P, axis=0); n = np.stack([-d[:, 1], d[:, 0]], 1); n /= np.linalg.norm(n, axis=1)[:, None]; o = np.zeros_like(P); o[0], o[-1] = n[0], n[-1]; m = n[:-1] + n[1:]; o[1:-1] = m / (1 + (n[:-1] * n[1:]).sum(1))[:, None]; return o


class Mesh:
    def __init__(s): s.v, s.f, s.u1, s.u2, s.ix = [], [], [], [], {}

    def vert(s, p):
        k = tuple(np.round(p, 5)); i = s.ix.get(k)
        if i is None: i = s.ix[k] = len(s.v); s.v.append(tuple(float(q) for q in p))
        return i

    def tri(s, P, A, B):
        i = [s.vert(p) for p in P]
        if len(set(i)) == 3: s.f.append(i); s.u1 += [tuple(a) for a in A]; s.u2 += [tuple(b) for b in B]

    def grid(s, P, A, B):                                       # [rings][points across], outside when seen with the rings going up
        for i in range(len(P) - 1):
            for k in range(len(P[0]) - 1):
                q = ((i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)); w = ((0, 1, 2), (0, 2, 3)) if np.linalg.norm(P[i][k] - P[i + 1][k + 1]) <= np.linalg.norm(P[i][k + 1] - P[i + 1][k]) else ((0, 1, 3), (1, 2, 3))
                for t in w: s.tri([P[q[x][0]][q[x][1]] for x in t], [A[q[x][0]][q[x][1]] for x in t], [B[q[x][0]][q[x][1]] for x in t])


def half(u, lod, proud=0.0, prof=None, fade=1.0):
    """points (x, z) and v across one half at strip positions u (one per point is found by the caller: chips are read at u)"""
    if prof is not None: vs, P = prof; return P + normals(P) * proud, vs
    if lod >= 2: vs = V[[0, 2, 3, 4, 7]] if lod == 3 else V[[0, 1, 2, 3, 4, 5, 6, 7]]; P = at(vs); return P + normals(P) * proud, vs
    a, b = (float(q) for q in edge(0, u)); a2, b2 = (float(q) for q in edge(1, u)); a, b, a2, b2 = (0.012 + (q - 0.012) * fade for q in (a, b, a2, b2)); base = normals(HALF); N = lambda v: np.stack([np.interp(v, V, base[:, 0]), np.interp(v, V, base[:, 1])], -1)
    L, R_, L2, R2 = VI - a, VI + b, VO - b2, VO + a2; vs = [0, V[1], V[2], 0.5 * (V[2] + VI - 0.09), L, L + 0.3 * (R_ - L), L + 0.68 * (R_ - L), R_, L2, L2 + 0.32 * (R2 - L2), L2 + 0.7 * (R2 - L2), R2, max(V[5], R2 + 0.004), max(V[6], R2 + 0.03), V[6] + 0.25, V[7]] if lod == 0 else [0, V[1], V[2], L, R_, L2, R2, max(V[5], R2 + 0.004), max(V[6], R2 + 0.03), V[7]]
    vs = np.array(vs); P = at(vs)
    for i, v in enumerate(vs):                                  # inside a broken edge: on the chord, a little rough
        for lo, hi, c in ((L, R_, HALF[3]), (L2, R2, HALF[4])):
            if lo < v < hi: d = max(a, b) if lo == L else max(a2, b2); q = at(np.array([lo, hi])); w = (v - lo) / (hi - lo); m = q[0] + (q[1] - q[0]) * w; r = np.random.RandomState(int(u * 1000) % 7919 + i); P[i] = m + (c - m) * (0.27 if d < 0.02 else 0.05 + r.uniform(-0.20, 0.16))
    nn = np.array([N(v) for v in vs]); nn /= np.maximum(np.linalg.norm(nn, axis=1), 0.8)[:, None]; return P + nn * proud, vs


def sweep(m, rings, u_of, place, lod, side, prof=None, offs=(0, 0), under=True, seam=None, end=None):
    """rings: list of (f, proud); place(side * x, f) -> (ground position, y along); u_of(y) -> strip u"""
    P, A, B = [], [], []
    for f, pr in rings:
        u0 = u_of(seam[1] if seam and f == seam[0] else place(side * 0.3, f)[1]); pts, vs = half(u0, lod, pr, prof, 1.0 if end is None else float(np.clip((end(f) - 0.02) / 0.06, 0, 1))); row, ra, rb = [], [], []
        for (x, z), v in zip(pts, vs):
            g, y = place(side * x, f); u = u_of(y); row.append(np.array([g[0], g[1], z])); ra.append((u + offs[0], v + offs[1])); rb.append((u / LEN, 1 - v / VH))
        if under: g, y = place(0.0, f); row.append(np.array([g[0], g[1], pts[-1][1]])); u = u_of(y); ra.append((u + offs[0], vs[-1] + 0.4 + offs[1])); rb.append((u / LEN, 1 - (vs[-1] - 0.02) / VH))
        P.append(row); A.append(ra); B.append(rb)
    if side < 0: P, A, B = P[::-1], A[::-1], B[::-1]            # the turned half
    m.grid(P, A, B); return P


def cap(m, R, L, out, u0):
    """closes an end: R, L = rings of the right and left half, each from the middle of the floor round to the middle of the underside"""
    R, L = R[:-1], L[:-1]; ring = [np.asarray(p) for p in R] + [np.asarray(p) for p in L[::-1][:-1]]; c = ring[0]; ax = np.cross(out, (0, 0, 1)); T = tessellate_polygon([[Vector((float((p - c) @ ax), float(p[2]), 0)) for p in ring]])
    for t in T:
        p = [ring[i] for i in t]; n = np.cross(p[1] - p[0], p[2] - p[0])
        if n @ out < 0: p = p[::-1]
        a = [(float((q - c) @ ax) + u0, float(q[2]) + 3.3) for q in p]; b = [((u0 + 0.3 * float((q - c) @ ax)) / LEN, 1 - np.interp(-q[2], [-TOP, -FOOT], [VO + 0.03, V[-1] - 0.02]) / VH) for q in p]; m.tri(p, a, b)


def rings_for(length, us, lod):
    """where a ring is needed along a straight piece: closer together where an edge is broken"""
    if lod >= 2: return np.linspace(0, length, max(2, int(length) + 1) if lod == 2 else 2)[1:-1]
    st = 0.02 if lod == 0 else 0.07; g = np.arange(st, length - st / 2, st); need = np.zeros(len(g), bool)
    for u in us:
        for k in (0, 1): c = np.array([np.maximum(*edge(k, u(q))) for q in np.r_[g - st, g + st, g].reshape(3, -1)]); need |= c.max(0) > 0.021
    pl = np.abs(((g + 1e-6) / (0.24 if lod == 0 else 0.5)) % 1) < st / (0.24 if lod == 0 else 0.5); return g[need | pl]


def straight(name, length, u0, lod, foot=False):
    m = Mesh(); of = np.random.RandomState(zlib.crc32(name.encode())).uniform(0, 3.2, 2); ur, ul = (lambda y: u0 + y), (lambda y: u0 + LEN / 2 + length - y); place = lambda x, f: ((x, f), f); prof = (FV, FH) if foot else None; e = 0.010
    mid = np.union1d(rings_for(length, (ur, ul), lod), [0.03, 0.08, length - 0.08, length - 0.03] if lod == 0 else []) if not foot else (np.linspace(0, length, 5)[1:-1] if lod < 2 else []); r = [(0.0, -0.007), (e, 0.0)] + [(q, 0.0) for q in mid if e + 0.004 < q < length - e - 0.004] + [(length - e, 0.0), (length, -0.007)] if lod < 2 else [(0.0, 0.0)] + [(q, 0.0) for q in mid] + [(length, 0.0)]
    en = lambda f: min(f, length - f); R, L = sweep(m, r, ur, place, lod, 1, prof, of, end=en), sweep(m, r, ul, place, lod, -1, prof, of, end=en)[::-1]; cap(m, R[0], L[0], np.array([0, -1.0, 0]), u0 + 0.4); cap(m, R[-1], L[-1], np.array([0, 1.0, 0]), u0 + 1.1)
    if lod < 2 and not foot:                                    # a core reaches 5 cm into the next piece: no light through a joint that stands open
        for a, b, d in ((-0.05, 0.02, -1.0), (length - 0.02, length + 0.05, 1.0)):
            q = [(a, -0.022), (b, -0.022)]; R, L = sweep(m, q, ur, place, 2, 1, None, of), sweep(m, q, ul, place, 2, -1, None, of)[::-1]; cap(m, R[0 if d < 0 else -1], L[0 if d < 0 else -1], np.array([0, d, 0]), u0 + 0.7)
    return m


def corner(name, turn, lod):
    m = Mesh(); th = np.radians(turn); t = np.tan(th / 2); a = float(reach(turn)); d2, r2 = np.array([np.sin(th), np.cos(th)]), np.array([np.cos(th), -np.sin(th)]); rs = np.random.RandomState(zlib.crc32(name.encode())); of = rs.uniform(0, 3.2, 2); u0 = 2.0 * rs.randint(0, 4) + 0.5 + rs.uniform(0, 0.6)
    p1 = lambda x, f: ((x, -a + f * (a - x * t)), f * (a - x * t)); p2 = lambda x, f: (tuple(d2 * (x * t + f * (a - x * t)) + r2 * x), a + x * t + f * (a - x * t)); tot = 2 * a; ur, ul = (lambda y: u0 + y), (lambda y: u0 + LEN / 2 + tot - y)
    n = {0: max(4, int(a / 0.035)), 1: 4, 2: 1, 3: 1}[lod]; g = [(f, PROUD) for f in np.linspace(0, 1, n + 1)[1:]]; g[-1] = (1.0, PROUD); e = 0.014 / a; r1 = ([(0.0, -0.010), (0.001, 0.002), (e, PROUD)] + [q for q in g if q[0] > e * 1.4] if lod < 2 else [(0.0, -0.004), (0.001, PROUD)] + g if lod == 2 else [(0.0, PROUD)] + g); rr = [(1 - f, p) for f, p in r1[::-1]]
    R1, L1 = sweep(m, r1, ur, p1, lod, 1, None, of, True, (1.0, a), lambda f: f * a - 0.27), sweep(m, r1, ul, p1, lod, -1, None, of, True, (1.0, a), lambda f: f * a - 0.27)[::-1]; R2, L2 = sweep(m, rr, ur, p2, lod, 1, None, of, True, (0.0, a), lambda f: (1 - f) * a - 0.27), sweep(m, rr, ul, p2, lod, -1, None, of, True, (0.0, a), lambda f: (1 - f) * a - 0.27)[::-1]
    # the 0.27: no broken edges over the ends of the straight pieces, which would show through
    cap(m, R1[0], L1[0], np.array([0, -1.0, 0]), u0); cap(m, R2[-1], L2[-1], np.array([d2[0], d2[1], 0]), u0 + 1); return m


def loft(name, A, lod):
    """a channel between two given wall lines (cc_place.py): ring i from A['L'][i] to A['R'][i], height A['z'][i]"""
    m = Mesh(); rs = np.random.RandomState(zlib.crc32(name.encode())); of = rs.uniform(0, 3.2, 2); u0 = 0.7; n = len(A['L']); pick = {0: np.arange(n), 1: np.unique(np.r_[np.arange(0, n, 2), n - 1]), 2: np.unique(np.r_[0, np.linspace(0, n - 1, 9).astype(int)]), 3: np.unique(np.linspace(0, n - 1, 6).astype(int))}[lod]
    if A['sill'] is None: pick = np.unique(np.r_[pick, [i for i in range(1, n - 1) if abs(A['z'][i + 1] - 2 * A['z'][i] + A['z'][i - 1]) > 1e-4]])      # the bends of the chute
    M = (A['L'] + A['R']) / 2; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.c_[M, A['z']], axis=0), axis=1))]; tot = s[-1]; HH = np.linalg.norm(A['R'] - A['L'], axis=1) / 2; Rg, Lg = [], []; soft = 'adapter' if A['sill'] is not None else 'chute'

    def ring(i, pr, off, side):                                 # off = shift along the canal, for the bevel at the ends
        e = (A['R'][i] - A['L'][i]) / (2 * HH[i]); f = np.array([-e[1], e[0]]); u = u0 + s[i] + off if side > 0 else u0 + LEN / 2 + tot - s[i] - off; near = s[i] if soft == 'chute' else tot - s[i]; far = tot - s[i] if soft == 'chute' else s[i]
        fade = float(np.clip((min(near, far - 0.27) - 0.02) / 0.06, 0, 1)); pts, vs = half(u, lod, pr, None, fade); x = widen(pts[:, 0], HH[i]); g = M[i] + np.outer(side * x, e) + f * off; row = [np.array([*q, z + A['z'][i]]) for q, z in zip(g, pts[:, 1])]; q = M[i] + f * off; row.append(np.array([*q, pts[-1][1] + A['z'][i]])); vs = np.r_[vs, vs[-1] + 0.4]
        return row, [(u + of[0], v + of[1]) for v in vs], [(u / LEN, 1 - min(v, V[-1] - 0.02) / VH) for v in vs]
    seq = [(int(i), PROUD, 0.0) for i in pick]; seq = [(0, -0.010 if soft == 'adapter' else 0.002, 0.0), (0, PROUD, 0.014)] + seq[1:-1] + [(n - 1, PROUD, -0.014), (n - 1, 0.002 if soft == 'adapter' else -0.010, 0.0)] if lod < 2 else seq
    for side in (1, -1):
        q = [ring(*k, side) for k in seq]; P, a, b = [w[0] for w in q], [w[1] for w in q], [w[2] for w in q]; (Rg if side > 0 else Lg).extend(P)
        if side < 0: P, a, b = P[::-1], a[::-1], b[::-1]
        m.grid(P, a, b)
    for w, sg in ((0, -1.0), (-1, 1.0)): e = Rg[w][-2] - Lg[w][-2]; e /= np.linalg.norm(e); cap(m, Rg[w], Lg[w], np.array([-e[1], e[0], 0]) * sg, u0 + 0.6 + w)
    if A['sill'] is not None:                                   # the floor goes on through the weir, which has none
        q = A['sill']; z0, z1 = FLOOR + PROUD - 0.002, -1.55; T, B_ = [np.array([*p, z0]) for p in q], [np.array([*p, z1]) for p in q]; ax = (q[1] - q[0]) / np.linalg.norm(q[1] - q[0]); ay = np.array([-ax[1], ax[0]]); c = lambda p: ((p[:2] - q[0]) @ ax, (p[:2] - q[0]) @ ay)

        def quad(P, vfix=None):
            a = [(c(p)[0] + c(p)[1] + 1.3, p[2] + 2.1) if vfix else (c(p)[0] + 5.1, c(p)[1] + 1.7) for p in P]; b = [((u0 + 0.6 + a_[0]) / LEN, 1 - (V[2] + 0.10 + (z0 - p[2]) * 0.08 if vfix else 0.03 + 0.08 * c(p)[1]) / VH) for p, a_ in zip(P, a)]
            for t in ((0, 1, 2), (0, 2, 3)): m.tri([P[k] for k in t], [a[k] for k in t], [b[k] for k in t])
        quad([T[0], T[1], T[2], T[3]]); [quad([B_[i], B_[(i + 1) % 4], T[(i + 1) % 4], T[i]], True) for i in range(4)]
    return m


def make(name, fn, slot):
    rep = {'tris': []}; objs = []
    for lod in range(4):
        m = fn(lod); me = bpy.data.meshes.new('%s_LOD%d' % (name, lod)); me.from_pydata(m.v, [], m.f); me.materials.append(slot)
        for n, d in (('UVMap', m.u1), ('Mask', m.u2)): me.uv_layers.new(name=n).data.foreach_set('uv', np.asarray(d, np.float32).ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(m.f), bool)); me.update(); assert len(me.polygons) == len(m.f); me.set_sharp_from_angle(angle=np.radians(38 if lod < 2 else 30)); N = np.zeros(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', N); me.normals_split_custom_set(N.reshape(-1, 3).tolist())
        o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); objs.append(o); rep['tris'].append(len(m.f)); top = [p for p in me.polygons if abs(p.normal.z) > 0.95 and p.center.z > TOP - 0.02 and 'Foot' not in name and 'Chute' not in name]; assert all(p.normal.z > 0 for p in top), 'inside out'
        ed = {}
        for q in m.f:
            for i in range(3): k = (q[i], q[(i + 1) % 3]); ed[k] = ed.get(k, 0) + 1
        rep.setdefault('open', []).append(sum((b, a) not in ed for a, b in ed))
    c = objs[3].copy(); c.data = objs[3].data.copy(); c.name = c.data.name = 'UTM_%s_Concrete' % name; bpy.context.scene.collection.objects.link(c); objs.append(c)
    for o in bpy.context.scene.objects: o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO'); json.dump(rep, open(os.path.join(OUT, name + '.json'), 'w')); print('DONE', name, rep)
    for o in objs[1:]: o.hide_render = True


slot = bpy.data.materials.new(MAT)
for n, (l_, u_) in PIECES.items(): make(n, lambda lod: straight(n, l_, u_, lod), slot)
for n, a_ in CORNERS.items(): make(n, lambda lod: corner(n, a_, lod), slot)
for n, k in SPECIAL.items(): make(n, lambda lod: loft(n, getattr(cc_place, k)(), lod), slot)
make('GZ_ConcreteCanal_Foot', lambda lod: straight('GZ_ConcreteCanal_Foot', 2.0, 0.0, lod, True), slot)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'canal.blend'))
