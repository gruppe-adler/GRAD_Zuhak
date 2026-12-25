"""Indoor lighting solids of a compound: BSP_01 (hollow hull, material = wall), PRT_ portals, BOXVOL_ probe volumes. Used by ch_parts.py, or alone on a
finished FBX:  blender --factory-startup -b --python-exit-code 1 --python ch_lights.py -- <id>      (swaps only these solids, the rest is compared)
All floors belong to the one hull and the one set of volumes, cellar, stable and stairs too: with probes of their own for the lower floor the stairs stood in
full daylight seen from the living room (user 2026-12-25); vanilla houses have one probe each.
The hull is made of cells between snapped planes, no booleans: slivers make Workbench drop the whole tree ('Face is too thin', 'BSP mesh is not valid')."""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
WL, SNAP, DOMEH = 0.28, 0.10, 1.32
top = lambda r: r[5] + (1.2 if r[6] == 'dome' else 0.0)
MATS = {'door': 'PRT_ClayCompound_Door', 'gate': 'PRT_ClayCompound_Door', 'win': 'PRT_ClayCompound_Window'}


def mesh(name, V, F, mat):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.update(); me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def along(o, L0, L1):
    x, y, d, w, h, z, kind = o; q = (-d[1], d[0]); c0, c1 = np.array([x, y]) + np.array(d) * L0, np.array([x, y]) + np.array(d) * L1; s = np.abs(np.array(q)) * w / 2
    a, b = np.minimum(c0, c1) - s, np.maximum(c0, c1) + s; return (a[0], b[0], a[1], b[1], z, z + h)


def stairwell(H):
    """the way down: boxes of air for the hull, boxes for the volumes"""
    s = H['stairs'][0]; ak = 0 if s['dir'][0] else 1; g = s['dir'][ak]; a, y, w = s['start'][ak], s['start'][1 - ak], s['w'] / 2; n, ru, ri, hd = s['n'], s['run'], s['rise'], min(s.get('head', 2.12), 2.3)
    bx = lambda p, t, e, lo, hi: (min(p, t), max(p, t), y - e, y + e, lo, hi) if ak == 0 else (y - e, y + e, min(p, t), max(p, t), lo, hi); at = lambda i: a + g * i * ru
    if s.get('solid'): L = (s['z'] + hd - ri) / ri; return [bx(a, at(L), w, CEIL_C - 0.02, s['z'] + 0.02)], [bx(a - 0.35 * g, at(L) + 0.75 * g, w + 0.35, CEIL_C - 0.35, s['z'] + 0.05)]      # through the ceiling of the stable
    k = [0, 5, 10, 15, n]; air = [bx(at(i), at(j) + (0.45 * g if j == n else 0), w, max(s['z'] - j * ri, FLOOR_C), s['z'] - (i + 1) * ri + hd) for i, j in zip(k, k[1:])]; m = at(n / 2 + 1.2)
    return air, [bx(a - 0.3 * g, m + 0.1 * g, w + 0.23, s['z'] - 2.55, s['z'] - 0.08), bx(m, at(n) + 0.35 * g, w + 0.23, FLOOR_C - 0.25, s['z'] - 0.10)]


def lights(H, lod0):
    lit = {n: r for n, r in H['rooms'].items() if r[6] in ('flat', 'dome', 'stable', 'cellar')}; ups = H['openings']; out = []; dum = 'dummyvolume_D3975B51F51E6BD5'
    voids = [(*r[:5], top(r)) for r in lit.values()]; cuts = []; own = {}
    for k, o in enumerate(ups):
        if o[6] == 'pass': cuts.append(along(o, -0.4, 0.4)); continue
        r = [n for n, r in lit.items() if r[0] < o[0] - o[2][0] * 0.6 < r[1] and r[2] < o[1] - o[2][1] * 0.6 < r[3] and r[4] - 0.1 < o[5] < r[5]]; assert len(r) == 1, o
        own[k] = r[0]; cuts.append(along(o, -0.35, 0.36))
    sky = None
    if 'skylight' in H:                                         # a hole in the ceiling: portal lying in the ceiling's plane
        kx, ky, kh = H['skylight']; sr = next(n for n, r in lit.items() if r[0] < kx < r[1] and r[2] < ky < r[3]); zt_ = top(lit[sr]); sky = (sr, len(cuts)); cuts.append((kx - kh, kx + kh, ky - kh, ky + kh, zt_ - 0.4, zt_ + WL + 0.1))
    shells = [(r[0] - WL, r[1] + WL, r[2] - WL, r[3] + WL, r[4] - WL, top(r) + WL) for r in lit.values()]
    well, wellv = stairwell(H); voids += well; shells += [tuple(v + (WL if i % 2 else -WL) for i, v in enumerate(b)) for b in well]
    shells += [tuple(v + (WL if i % 2 else -WL) for i, v in enumerate(along(o, -0.4 + WL, 0.4 - WL))) for o in ups if o[6] == 'pass']      # floor, sides and lintel of a passage where two walls stand apart
    grid = [[], [], []]                                          # planes: rooms first, then openings, then the outer skin; near ones become one
    for bs in (voids, cuts, shells):
        for b in bs:
            for i, v in enumerate(b):
                g = grid[i // 2]
                if not g or min(abs(v - u) for u in g) > SNAP: g.append(v)
    grid = [np.array(sorted(g)) for g in grid]; sn = lambda b: [int(np.abs(grid[i // 2] - v).argmin()) for i, v in enumerate(b)]
    S = np.zeros([len(g) + 1 for g in grid], bool); air = S.copy()   # cell i lies between plane i-1 and i
    fill = lambda A, b, v: A.__setitem__(tuple(slice(b[2 * k] + 1, b[2 * k + 1] + 1) for k in range(3)), v)
    for b in shells: fill(S, sn(b), True)
    for b in voids + cuts: fill(S, sn(b), False); fill(air, sn(b), True)
    for _ in range(20):                                          # cells that touch only along an edge: fill one of the outdoor ones
        n = 0
        for a in range(3):
            u, v = [k for k in range(3) if k != a]; T = np.moveaxis(S, a, 2) if 0 else np.transpose(S, (u, v, a)); W = np.transpose(air, (u, v, a))
            for p, q in (((0, 0), (1, 1)), ((0, 1), (1, 0))):
                c = lambda i, j: T[i:T.shape[0] - 1 + i, j:T.shape[1] - 1 + j]; r_ = (p[0], q[1]); t_ = (q[0], p[1])
                for i, j, k in np.argwhere(c(*p) & c(*q) & ~c(*r_) & ~c(*t_)):
                    e = [(i + r_[0], j + r_[1], k), (i + t_[0], j + t_[1], k)]; e = [x for x in e if not W[x]]
                    if e: T[e[0]] = True; n += 1
        if not n: break
    V, F, ix = [], [], {}

    def vert(*k):
        if k not in ix: ix[k] = len(V); V.append([grid[i][k[i]] for i in range(3)])
        return ix[k]
    for a in range(3):
        u, v = (a + 1) % 3, (a + 2) % 3
        lo, hi = [slice(None)] * 3, [slice(None)] * 3; lo[a], hi[a] = slice(0, -1), slice(1, None); d = S[tuple(lo)].astype(int) - S[tuple(hi)]
        for c in np.argwhere(d):
            q = []
            for du, dv in ((-1, -1), (0, -1), (0, 0), (-1, 0)): k = [0, 0, 0]; k[a] = int(c[a]); k[u] = int(c[u]) + du; k[v] = int(c[v]) + dv; q.append(vert(*k))
            F.append(q if d[tuple(c)] > 0 else q[::-1])
    bsp = mesh('BSP_01', V, F, dum); best = None                 # slivers make Workbench drop the tree: of the ways to cut the faces, the one with the fewest among those without slivers
    for step in (99, 6.0, 4.0, 3.0, 2.2, 1.6, 1.2):
        for how in ('BEAUTY', 'EAR_CLIP'):
            bm = bmesh.new(); bm.from_mesh(bsp.data); keep = [[], [], []]      # faces are joined up to a few planes that stay as cuts
            for g, k in zip(grid, keep): [k.append(v) for v in g[1:-1] if step < 99 and v - (k[-1] if k else g[0]) >= step]
            on = lambda e: any(abs(e.verts[0].co[i] - v) < 1e-4 and abs(e.verts[1].co[i] - v) < 1e-4 for i in range(3) for v in keep[i]); es = [e for e in bm.edges if step == 99 or not on(e)]
            bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts if step == 99 else [], edges=es); two = [v for v in bm.verts if len(v.link_edges) == 2 and abs((v.link_edges[0].other_vert(v).co - v.co).normalized().dot((v.link_edges[1].other_vert(v).co - v.co).normalized()) + 1) < 1e-5]; two and bmesh.ops.dissolve_verts(bm, verts=two); bmesh.ops.triangulate(bm, faces=bm.faces, ngon_method=how); alt = min(2 * f.calc_area() / max(e.calc_length() for e in f.edges) for f in bm.faces)
            if best is None or alt > best[0]: best and best[1].free(); best = (alt, bm)
            else: bm.free()
            if best[0] > 0.02: break
        if best[0] > 0.02: break
    alt, bm = best; rep = dict(faces=len(bm.faces), bad_edges=sum(len(e.link_faces) != 2 for e in bm.edges), thinnest=round(alt, 3), volume=round(bm.calc_volume(signed=True), 1))
    bm.to_mesh(bsp.data); bm.free(); out.append(bsp); n = 0
    for k, r in own.items():                                     # portals: in the room's wall plane, exactly the hole, normal into the room
        b = [grid[i // 2][j] for i, j in enumerate(sn(cuts[k]))]; o = ups[k]; a = 0 if o[2][0] else 1; e = [grid[i // 2][j] for i, j in enumerate(sn((*lit[r][:5], top(lit[r]))))]; w = e[2 * a + (o[2][a] > 0)]; n += 1
        c = [(w, s, z) if a == 0 else (s, w, z) for s, z in ((b[2 - 2 * a], b[4]), (b[3 - 2 * a], b[4]), (b[3 - 2 * a], b[5]), (b[2 - 2 * a], b[5]))]; p = mesh('PRT_%02d' % n, c, [(0, 1, 2, 3)], MATS[o[6]])
        if p.data.polygons[0].normal.dot(Vector((*o[2], 0))) > 0: p.data.flip_normals()
        out.append(p)
    if sky:
        b = [grid[i // 2][j] for i, j in enumerate(sn(cuts[sky[1]]))]; w = grid[2][sn((*lit[sky[0]][:5], top(lit[sky[0]])))[5]]; n += 1; p = mesh('PRT_%02d' % n, [(b[0], b[2], w), (b[1], b[2], w), (b[1], b[3], w), (b[0], b[3], w)], [(0, 1, 2, 3)], MATS['win'])
        if p.data.polygons[0].normal.z > 0: p.data.flip_normals()
        out.append(p)
    rep['portals'] = n
    # flood from every room: the outdoors may only be reached through a portal, else the engine calls the model leaking
    stop = set()
    for k, r in own.items():
        c = sn(cuts[k]); e = sn((*lit[r][:5], top(lit[r]))); a = 0 if ups[k][2][0] else 1; w = e[2 * a + (ups[k][2][a] > 0)]; u = 1 - a
        for i in range(c[2 * u] + 1, c[2 * u + 1] + 1):
            for j in range(c[4] + 1, c[5] + 1): x = [0, 0, j]; x[u] = i; x[a] = w; stop.add((a, tuple(x)))
    if sky: c = sn(cuts[sky[1]]); w = sn((*lit[sky[0]][:5], top(lit[sky[0]])))[5]; stop |= {(2, (i, j, w)) for i in range(c[0] + 1, c[1] + 1) for j in range(c[2] + 1, c[3] + 1)}
    rep['leaks'] = {}
    for r, b in lit.items():
        e = sn((*b[:5], top(b))); q = [(e[0] + 1, e[2] + 1, e[4] + 1)]; seen = {q[0]: None}
        while q:
            c = q.pop(0)
            if min(c) == 0 or any(c[i] == S.shape[i] - 1 for i in range(3)):
                way = []
                while c: way.append(c); c = seen[c]
                rep['leaks'][r] = [[round(float((grid[i][min(max(x[i] - 1, 0), len(grid[i]) - 1)] + grid[i][min(x[i], len(grid[i]) - 1)]) / 2), 2) for i in range(3)] for x in way[::-1] if not air[x]][:3]; break
            for a in range(3):
                for g in (-1, 1):
                    y = list(c); y[a] += g; y = tuple(y)
                    if y in seen or min(y) < 0 or any(y[i] >= S.shape[i] for i in range(3)) or S[y] or (a, min(c, y)) in stop: continue
                    seen[y] = c; q.append(y)
    # probe volumes: a box per room; over it, for a dome, slabs with eight sloping sides laid on the clay inside
    me = lod0.data; mw = np.array(lod0.matrix_world); nm = [m.name.split('.')[0] for m in me.materials]; ins = {i for p in me.polygons if nm[p.material_index].endswith('_Inside') for i in p.vertices}
    P = np.array([me.vertices[i].co[:] for i in ins]) @ mw[:3, :3].T + mw[:3, 3]; nb = 0

    VL, rep_w = [], []

    def vol(planes):                                             # convex solid from planes n.x <= d
        nonlocal nb
        VL.append([tuple(q) + (d,) for q, d in planes])
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=60)
        ax = [Vector([g if i == k else 0 for i in range(3)]) for k in range(3) for g in (1, -1)]
        for q, d in planes + [(a_, None) for a_ in ax]:          # Workbench wants the six straight faces in every volume: where a slanting one took a straight one's place, 2 cm come off its edge
            if d is None:
                bmesh.ops.dissolve_limit(bm, angle_limit=0.002, verts=bm.verts, edges=bm.edges); bm.normal_update(); q = Vector(q)
                if any(abs(f.normal.dot(q)) > 0.9999 and f.calc_center_median().dot(q) > max(v.co.dot(q) for v in bm.verts) - 1e-3 for f in bm.faces): continue
                d = max(v.co.dot(q) for v in bm.verts) - 0.02
            q = Vector(q); L = q.length; r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=q * (d / L / L), plane_no=q / L, clear_outer=True, dist=1e-5); e = [x for x in r['geom_cut'] if isinstance(x, bmesh.types.BMEdge)]
            if e: bmesh.ops.contextual_create(bm, geom=e)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); assert all(len(e.link_faces) == 2 for e in bm.edges); bm.normal_update(); st = [max(abs(c) for c in f.normal) > 0.9999 for f in bm.faces]; assert sum(st) == 6 and len(st) - 6 <= 8, ('volume', nb, sum(st), len(st)); nb += 1
        for f in bm.faces: f.index = min((i for i, q in enumerate(ax) if f.normal.dot(q) > 0.99995), default=9)      # Workbench pairs opposite faces in the order they come and may take a slightly leaning one for the straight one: straight pairs first
        bm.faces.sort(); o = mesh('BOXVOL_%02d' % nb, [], [], dum); bm.to_mesh(o.data); bm.free(); out.append(o)
    out_ = np.array([p.vertices[:] for p in me.polygons if nm[p.material_index].endswith('_Outside')]); PV = np.array([v.co[:] for v in me.vertices]) @ mw[:3, :3].T + mw[:3, 3]; OUTP = PV[out_]; OUTP = np.concatenate([OUTP.reshape(-1, 3), OUTP.mean(1), (OUTP + OUTP[:, [1, 2, 0]]).reshape(-1, 3) / 2])
    inn_ = np.array([p.vertices[:] for p in me.polygons if nm[p.material_index].endswith(('_Inside', '_Cellar'))]); INP = PV[inn_]; INP = np.concatenate([INP.reshape(-1, 3), INP.mean(1)]); tight = []
    for o in H['openings']:                                    # reveals belong to both sides
        if o[6] == 'pass': continue
        for k_, A_ in enumerate((OUTP, INP)): q = A_ - np.array([o[0], o[1], o[5]]); a = q[:, 0] * o[2][0] + q[:, 1] * o[2][1]; l = np.abs(-q[:, 0] * o[2][1] + q[:, 1] * o[2][0]); m = ~((np.abs(a) < 0.62) & (l < o[3] / 2 + 0.28) & (q[:, 2] > -0.3) & (q[:, 2] < o[4] + 0.3)); OUTP, INP = (A_[m], INP) if k_ == 0 else (OUTP, A_[m])

    for n in H['niches']: q = INP - np.array([n[0], n[1], n[3]]); a = q[:, 0] * n[2][0] + q[:, 1] * n[2][1]; l = np.abs(-q[:, 0] * n[2][1] + q[:, 1] * n[2][0]); INP = INP[~((a > 0.06) & (a < n[6] + 0.15) & (l < n[4] / 2 + 0.06) & (q[:, 2] > -0.06) & (q[:, 2] < n[5] + 0.06))]      # a niche may get a box of its own, it must not push the whole wall out
    for cx, cy, rr, zr, _ in H.get('rounds', []): OUTP, INP = (A_[~((A_[:, 0] < cx) & (A_[:, 1] < cy))] for A_ in (OUTP, INP))      # the round corner has planes of its own

    def wall(r, d, g, lo, hi, ends):
        """side of a room's volume between the inner and the outer skin of its wall: straight at g if that is free, else leaning as the wall does"""
        a = 0 if d[0] else 1; w = r[2 * a + (d[a] > 0)] * d[a]; b = 1 - a; zm = (lo + hi) / 2
        pick = lambda A, e, f: (lambda q: np.c_[q[:, a] * d[a] - w, q[:, 2] - zm, q[:, b]])(A[(A[:, b] > r[2 * b] - e[0]) & (A[:, b] < r[2 * b + 1] + e[1]) & (A[:, 2] > lo) & (A[:, 2] < hi) & (A[:, a] * d[a] - w > f) & (A[:, a] * d[a] - w < 1.2)])
        O, I = pick(OUTP, ends, 0.02), pick(INP, (0.06, 0.06), -0.3); I = I[I[:, 0] < g + 0.02]
        if not len(O) or O[:, 0].min() > g + 0.015: return None
        best = None; bm_ = (r[2 * b] + r[2 * b + 1]) / 2
        for s_ in [0.0] + [g_ * v for v in np.arange(0.17, 0.45, 0.02) for g_ in (1, -1)]:      # straight or clearly slanting: a face 1 to 5 degrees off gets mixed up with the straight one, and Workbench drops the volume
            for t_ in (0.0,): f = lambda A: A[:, 0] + s_ * A[:, 1] + t_ * (A[:, 2] - bm_); i_ = f(I).max() if len(I) else 0.0; o_ = f(O).min(); best = max(best or (-9,), (o_ - i_ - 0.05 * abs(s_), s_, t_, (o_ + i_) / 2 if o_ - i_ < 0.06 else o_ - 0.03))
        _, s_, t_, m_ = best; q = [0.0, 0.0, float(s_)]; q[a] = d[a]; q[b] = float(t_); tight.append(round(float(best[0]), 3)); return tuple(q), m_ + w + s_ * zm + t_ * bm_, m_ + abs(s_) * (hi - lo) / 2
    X = ((1, 0), (-1, 0), (0, 1), (0, -1)); h = 0.5 ** 0.5; Dg = ((h, h), (h, -h), (-h, h), (-h, -h))
    for r in lit.values():
        g_ = [max([0.30] + [n[6] + 0.10 for n in H['niches'] if tuple(n[2]) == d and r[0] - 0.1 < n[0] < r[1] + 0.1 and r[2] - 0.1 < n[1] < r[3] + 0.1 and r[4] - 0.1 < n[3] < r[5]] + [q + 0.08 for o in ups if o[6] == 'win' for q in [(o[0] - r[1] if d[0] > 0 else r[0] - o[0]) if d[0] else (o[1] - r[3] if d[1] > 0 else r[2] - o[1])] if tuple(o[2]) == d and 0 < q < 0.6 and (r[2] < o[1] < r[3] if d[0] else r[0] < o[0] < r[1])]) for d in X]      # as deep as the deepest niche or window recess of that wall
        low, dug = r[6] in ('stable', 'cellar'), r[6] == 'cellar'; zt = r[5] + (0.25 if low else 0.10) if r[6] != 'dome' else r[5] - 0.16
        if dug:                                                  # hand-dug in the earth; at the tunnel up to the joint
            g_ = [max(v, 0.42) for v in g_]
        k_ = next((k for k, d in enumerate(X) if tuple(H['socket'][2]) == d), None); s_ = H['socket']; a_ = 0 if s_[2][0] else 1; far = (s_[a_] - (r[1 + 2 * a_] if s_[2][a_] > 0 else r[2 * a_])) * s_[2][a_]; neck = low and 0 < far < 1.6 and r[2 - 2 * a_] < s_[1 - a_] < r[3 - 2 * a_]
        pl = [((1, 0, 0), r[1] + g_[0]), ((-1, 0, 0), g_[1] - r[0]), ((0, 1, 0), r[3] + g_[2]), ((0, -1, 0), g_[3] - r[2]), ((0, 0, 1), zt), ((0, 0, -1), (0.25 if low else 0.14) - r[4])]
        for cx, cy, rr, zr, _ in H.get('rounds', []):            # a round corner of the house: the box follows it, or its corner stands out of the wall (a black patch outside)
            if r[4] > -1 and r[0] < cx < r[1] and r[2] < cy < r[3]: pl += [((math.cos(math.radians(t)), math.sin(math.radians(t)), 0), rr - 0.13 + cx * math.cos(math.radians(t)) + cy * math.sin(math.radians(t))) for t in (189, 207, 225, 243, 261)]
        lo_ = r[4] - (0.25 if low else 0.14)
        def sides(a, b):
            m = [0.0] * 4
            for _ in range(2):                                   # first each wall by itself, then as wide as the volume really gets: beyond its ends stands the skin of the next wall
                k = len(tight); w4 = [wall(r, d, g, a, b, (m[3], m[2]) if d[0] else (m[1], m[0])) for d, g in zip(X, g_)]; f = min(tight[k:] or [9]); del tight[k:]; m = [min(g, v[2]) if v else g for v, g in zip(w4, g_)]
            return [v[:2] for v in w4 if v], f
        parts = [(lo_, zt, [])]
        if r[4] > -1 or ZO:
            lw = lo_ if ZO else max(lo_, 0.0); q, f = sides(lw, zt); parts = [(lo_, zt, q)]; zm_ = (lw + zt) / 2
            if f < 0.02:                                         # one flat side does not fit between the skins of this wall: a lower and an upper volume
                (q0, f0), (q1, f1) = sides(lw, zm_), sides(zm_, zt)
                if min(f0, f1) > f + 0.02: parts = [(lo_, zm_ + 0.02, q0), (zm_ - 0.02, zt, q1)]; f = min(f0, f1)
            tight.append(f)
        for a, b, q in parts: vol(pl[:4] + pl[6:] + q + [((0, 0, 1), b), ((0, 0, -1), -a)])
        if neck: w_ = 1.4; e_ = s_[a_] + 0.30 * s_[2][a_]; i_ = (r[1 + 2 * a_] if s_[2][a_] > 0 else r[2 * a_]); b = [0.0] * 4; b[2 * a_], b[2 * a_ + 1] = min(e_, i_), max(e_, i_); b[2 - 2 * a_], b[3 - 2 * a_] = s_[1 - a_] - w_, s_[1 - a_] + w_; vol([((1, 0, 0), b[1]), ((-1, 0, 0), -b[0]), ((0, 1, 0), b[3]), ((0, -1, 0), -b[2]), ((0, 0, 1), FLOOR_C + 2.7), ((0, 0, -1), 0.25 - FLOOR_C)])
        if r[6] != 'dome': continue
        cx, cy = (r[0] + r[1]) / 2, (r[2] + r[3]) / 2; Q = P[(P[:, 0] > r[0] - 0.12) & (P[:, 0] < r[1] + 0.12) & (P[:, 1] > r[2] - 0.12) & (P[:, 1] < r[3] + 0.12) & (P[:, 2] > zt - 0.1) & (P[:, 2] < r[5] + DOMEH + 0.2)] - (cx, cy, 0)
        t_ = np.clip((Q[:, 2] - r[5] + 0.15) / DOMEH, 0, 1.2); e_ = 2 + 7 * np.clip(1 - 1.8 * t_, 0, 1) ** 1.5; q_ = ((np.abs(Q[:, 0]) / ((r[1] - r[0]) / 2)) ** e_ + (np.abs(Q[:, 1]) / ((r[3] - r[2]) / 2)) ** e_) ** (1 / e_)
        Q = Q[(np.hypot(q_, t_) - 1) * min(r[1] - r[0], r[3] - r[2]) / 2 < 0.09]; zz = Q[:, 2].max() + 0.06      # only the dome's own inner skin
        cut = [zt] + [zt + (zz - zt) * f for f in ((0.5, 1.0) if sum(q[6] == 'dome' for q in lit.values()) > 3 else (0.38, 0.72, 1.0))]      # Workbench warns from about 40 volumes
        for z0, z1 in zip(cut, cut[1:]):
            q = Q[(Q[:, 2] > z0 - 0.07) & (Q[:, 2] < z1 + 0.07)]; pl = []; box = []
            for d in X + Dg:
                R = q[:, 0] * d[0] + q[:, 1] * d[1]; best = None
                for s in np.r_[0, 0.17, np.arange(0.2, 6.01, 0.05)]:                # the slope that leaves the least room around the clay
                    m = (R + s * (q[:, 2] - z0)).max() + 0.045; c = m - s * (z1 - z0) / 2; best = min(best or (9e9,), (c, s, m))
                _, s, m = best; pl.append(((d[0], d[1], s), m + d[0] * cx + d[1] * cy + s * z0))
                if d in X: box.append(((d[0], d[1], 0), m - 0.03 * s + d[0] * cx + d[1] * cy))
            vol(box + [((0, 0, 1), z1 + 0.015), ((0, 0, -1), 0.02 - z0)] + pl)
    # volumes must overlap: where two only meet, a line of daylight shows; and the arch between two rooms belongs to neither
    for n in H['niches']:
        t = (-n[2][1], n[2][0]); c = lambda a_, l_, z_: any(all(e[0] * x_ + e[1] * y_ + e[2] * z_ <= e[3] + 0.005 for e in v) for v in VL for x_, y_ in [(n[0] + n[2][0] * a_ + t[0] * l_, n[1] + n[2][1] * a_ + t[1] * l_)])
        if all(c(n[6] + 0.02, l_ * n[4] / 2, n[3] + f_ * n[5]) for l_ in (-1, 0, 1) for f_ in (0.0, 0.5, 0.9)): continue
        b = list(along((n[0], n[1], n[2], n[4] + 0.12, n[5], n[3], 'niche'), -0.4, n[6] + 0.06)); rep_w.append(('niche',) + tuple(round(v, 2) for v in n[:2])); vol([((1, 0, 0), b[1]), ((-1, 0, 0), -b[0]), ((0, 1, 0), b[3]), ((0, -1, 0), -b[2]), ((0, 0, 1), b[5] + 0.06), ((0, 0, -1), 0.06 - b[4])])
    for o in ups:
        if o[6] == 'win':                                        # the recess of a window: a narrow box of its own where the room's volume stops short of it
            t = (-o[2][1], o[2][0]); ok = lambda a_, l_, z_: any(all(n[0] * x_ + n[1] * y_ + n[2] * z_ <= d_ + 0.005 for *n, d_ in v) for v in VL for x_, y_ in [(o[0] + o[2][0] * a_ + t[0] * l_, o[1] + o[2][1] * a_ + t[1] * l_)])
            if all(ok(-0.03, l_ * (o[3] / 2 + 0.04), o[5] + f_ * o[4]) for l_ in (-1, 0, 1) for f_ in (0.0, 0.5, 1.0)): continue
            b = along(o, -0.62, 0.02); i = 2 if o[2][0] else 0; b = list(b); b[i] -= 0.08; b[i + 1] += 0.08; rep_w.append(tuple(round(v, 2) for v in o[:2]))
            vol([((1, 0, 0), b[1]), ((-1, 0, 0), -b[0]), ((0, 1, 0), b[3]), ((0, -1, 0), -b[2]), ((0, 0, 1), b[5] + 0.06), ((0, 0, -1), 0.06 - b[4])]); continue
        b = along(o, -0.62, 0.62 if o[6] == 'pass' else 0.15 if o[6] == 'door' else 0.11)      # the planks of a door leaf stand at 0.15 +- 0.013: the volume ends in the middle of them, so the leaf is dark inside and lit outside
        a = 0 if o[2][0] else 1; e = 0.24 if o[5] > -1 or ZO else 0.42; g = [0.0] * 4; g[2 * (1 - a)] = -e; e = 0.04 if o[6] == 'door' else e; g[2 * (1 - a)] = -e; g[2 * (1 - a) + 1] = e; b = [b[0] + g[0], b[1] + g[1], b[2] + g[2], b[3] + g[3], b[4] - (0.03 if o[6] == 'door' else 0.14), b[5] + (0.05 if o[6] == 'door' else 0.22)]      # at a door no wider than its frame, or it blackens the wall beside it
        vol([((1, 0, 0), b[1]), ((-1, 0, 0), -b[0]), ((0, 1, 0), b[3]), ((0, -1, 0), -b[2]), ((0, 0, 1), b[5]), ((0, 0, -1), -b[4])])
    s = H['stairs'][0]; k_ = s['rise'] / s['run']; a = 0 if s['dir'][0] else 1; q = [0.0, 0.0, 1.0]; q[a] = k_ * s['dir'][a]; roof = [] if s.get('solid') else [(tuple(q), s['z'] + min(s.get('head', 2.12), 2.3) + 0.22 + q[a] * s['start'][a])]      # over the flight the volume slopes with it: level, it came out at the foot of the house wall
    for b in wellv: vol(roof + [((1, 0, 0), b[1]), ((-1, 0, 0), -b[0]), ((0, 1, 0), b[3]), ((0, -1, 0), -b[2]), ((0, 0, 1), b[5]), ((0, 0, -1), -b[4])])
    if sky: vol([((1, 0, 0), kx + kh + 0.26), ((-1, 0, 0), kh + 0.26 - kx), ((0, 1, 0), ky + kh + 0.26), ((0, -1, 0), kh + 0.26 - ky), ((0, 0, 1), zt_ + 0.29), ((0, 0, -1), 0.3 - zt_)])
    for o in out:
        if o.name.startswith('BOXVOL'):
            n_ = [max(abs(c) for c in p.normal) for p in o.data.polygons]; assert not any(0.9875 < c < 0.9999 for c in n_), (o.name, n_)
    rep['volumes'] = nb; rep['leaning'] = tight; rep['window_boxes'] = rep_w; return out, rep


def snapshot():
    r = {}
    for o in bpy.data.objects:
        if o.name.startswith(('BSP_', 'PRT_', 'BOXVOL_')): continue
        mw = np.array(o.matrix_world); a = [mw.ravel()]
        if o.type == 'MESH':
            me = o.data; v = np.array([x.co[:] for x in me.vertices]); a += [v @ mw[:3, :3].T + mw[:3, 3], np.array([p.vertices[:] for p in me.polygons], float), np.array([p.material_index for p in me.polygons], float), np.array([n.vector[:] for n in me.corner_normals]) @ mw[:3, :3].T]
            for l in me.uv_layers: u = np.empty(len(me.loops) * 2); l.data.foreach_get('uv', u); a.append(u)
            r[o.name + '|mats'] = [m.name for m in me.materials]
        r[o.name] = a
    return r


if __name__ == '__main__':
    ID = sys.argv[sys.argv.index('--') + 1]; N = PREFIX + ID; f = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', N, N + '.fbx'); t = f[:-4] + '_new.fbx'
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f); A = snapshot()
    for o in list(bpy.data.objects):
        if o.name.startswith(('BSP_', 'PRT_', 'BOXVOL_')): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): m.users or bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials): m.users or bpy.data.materials.remove(m)
    _, rep = lights(HOUSES[ID], bpy.data.objects[N + '_LOD0']); print('LIGHTS', ID, rep)
    if os.environ.get('CH_DRY'): sys.exit()
    assert not rep['leaks'], rep['leaks']
    for o in bpy.context.scene.objects: o.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects[N + '_LOD0']
    bpy.ops.export_scene.fbx(filepath=t, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=t); B = snapshot(); assert A.keys() == B.keys(), set(A) ^ set(B); w = [0.0] * 8
    for k in A:
        if '|' in k: assert A[k] == B[k], (k, A[k], B[k]); continue
        for i, (x, y) in enumerate(zip(A[k], B[k])): assert x.shape == y.shape, k; w[i] = max(w[i], float(np.abs(x - y).max()) if x.size else 0)
    print('LIGHTS', ID, 'largest change: matrix, vertex, face, material, normal, uv', ['%.1e' % x for x in w]); assert max(w[1:4]) < 1e-4 and w[4] < 0.02 and max(w[5:]) < 1e-5
    j = os.path.join(os.path.dirname(f), 'report.json'); R = json.load(open(j)); R['lights'] = rep; R['box_volumes'] = rep['volumes']; json.dump(R, open(j, 'w'), indent=1)
    os.replace(t, f)
    if ZO:                                                     # the engine's copy stands on the lower floor (as in ch_parts.py)
        for o in [o for o in bpy.context.scene.objects if o.parent is None]: o.matrix_world = Matrix.Translation((0, 0, ZO)) @ o.matrix_world
        bpy.context.view_layer.update(); [o.select_set(True) for o in bpy.context.scene.objects]; bpy.ops.export_scene.fbx(filepath=f[:-4] + '_engine.fbx', use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    print('LIGHTS', ID, 'written')
