"""Plan A for a finished cave room: LOD0 down to about a quarter, the detail moves into a baked global normal map (NMO) on a new
unique UV set 2 that also carries the (resampled) mask. The old LOD0 is the high poly; it gets extra micro relief (a bump graph per
material slot) first, so the bake carries more than the old mesh did.
  blender --factory-startup -b --python-exit-code 1 --python cave_reduce.py -- <out folder> <model name>
Output (in <out folder>/<model>/): <model>.fbx, <model>_NMO.tif, <model>_MASK.tif, <model>_reduce.json. The addon is not touched.
Environment (all optional):
  CAVE_RATIO_ROCK 0.22   share of LOD0 triangles kept on walls and floor      CAVE_RATIO_FORM 0.38   same on formations
  CAVE_MICRO 1.0         strength of the added micro relief (0 = bake the old geometry only)      CAVE_WALL_BOOST 1.7  extra factor on the wall relief only
  CAVE_NMO_RES 4096      CAVE_MASK_RES 2048      CAVE_LODS 0.40,0.16 (of the new LOD0)      CAVE_AO 1 (micro cavity AO in NMO.A)
  CAVE_FORM_DENS 2.0     linear texel density factor of formation islands      CAVE_BAKE 0 only builds the mesh and UVs"""
import json, math, os, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils import geometry as geo

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
UV_EARTH = 1 / 2.2 / 16
E = os.environ.get
SRC = E('CAVE_SRC') or os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave')      # CAVE_SRC: folder with the ORIGINAL <model>.fbx and <model>_MASK.tif (after an install the addon holds the reduced ones)
log_src = SRC
UV_FORM = float(E('CAVE_UV_FORM', '0.0205'))        # tiling UV per metre on formations (the old planar projection measured 0.0204)
SMALL_BODY = int(E('CAVE_SMALL_BODY', '80'))
R_ROCK, R_FORM = float(E('CAVE_RATIO_ROCK', '0.22')), float(E('CAVE_RATIO_FORM', '0.38'))
MICRO = float(E('CAVE_MICRO', '1.0'))
WALL_BOOST = float(E('CAVE_WALL_BOOST', '1.7'))       # extra depth on walls only: floor cracks are already at what the 2 cm texels can carry
NMO_RES, MASK_RES = int(E('CAVE_NMO_RES', '2048')), int(E('CAVE_MASK_RES', '2048'))
LOD_RATIOS = [float(x) for x in E('CAVE_LODS', '0.40,0.16').split(',') if x]
DO_AO, FORM_DENS, DO_BAKE = E('CAVE_AO', '1') == '1', float(E('CAVE_FORM_DENS', '1.5')), E('CAVE_BAKE', '1') == '1'
SHARP = math.radians(60)
out_root, name = sys.argv[sys.argv.index('--') + 1:][:2]
OUT = os.path.join(out_root, name)
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
REPORT = {'model': name}


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


# ------------------------------------------------------------------------------------------------ import
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + '.fbx'))
lod0 = bpy.data.objects[name + '_LOD0']
utm = bpy.data.objects.get('UTM_' + name)
empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
for o in list(bpy.data.objects):
    if o.type == 'MESH' and '_LOD' in o.name and not o.name.endswith('_LOD0'):
        bpy.data.objects.remove(o)
assert all(max(abs(a - b) for ra, rb in zip(o.matrix_world, Matrix.Identity(4)) for a, b in zip(ra, rb)) < 1e-5 for o in [lod0] + ([utm] if utm else [])), 'object transform is not identity'
MATS = [s.material for s in lod0.material_slots]
FORM = next(i for i, m in enumerate(MATS) if m and 'Glow' in m.name)
n0 = len(lod0.data.polygons)
assert all(len(p.vertices) == 3 for p in lod0.data.polygons)
REPORT['tris_old'] = n0
log('imported %s: %d tris, slots %s' % (name, n0, [m.name for m in MATS]))
centre = sum((Vector(c) for c in lod0.bound_box), Vector()) / 8
centre = lod0.matrix_world @ centre


# ------------------------------------------------------------------------------------------------ helpers
def clear_custom_normals(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    if 'custom_normal' in ob.data.attributes or ob.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()


def finish_mesh(ob, sharp_deg=SHARP):
    clear_custom_normals(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > sharp_deg)
    bm.to_mesh(ob.data)
    bm.free()


def decimate_object(ob, ratio, prot_idx):
    """Quadric collapse to ratio, vertices in prot_idx (and the edges at them) stay."""
    vg = ob.vertex_groups.new(name='prot')
    vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    if prot_idx:
        vg.add(sorted(prot_idx), 0.0, 'REPLACE')
    d = ob.modifiers.new('dec', 'DECIMATE')
    d.ratio = min(1.0, max(0.005, ratio))
    d.use_collapse_triangulate = True
    d.vertex_group = 'prot'
    d.vertex_group_factor = 1.0
    bpy.context.view_layer.update()
    me_d = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.vertex_groups.clear()
    old = ob.data
    ob.data = me_d
    bpy.data.meshes.remove(old)
    return ob


def socket_planes():
    """(position, plane normal) of every socket: the local axis most aligned with the horizontal direction from the room's centre."""
    res = []
    for e in empties:
        p = e.matrix_world.translation
        d = Vector((p.x - centre.x, p.y - centre.y, 0.0)).normalized()
        axes = [(e.matrix_world.to_3x3() @ Vector(a)).normalized() for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
        n = max(axes, key=lambda a: abs(a.dot(d)))
        res.append((p.copy(), n))
    return res


SOCK = socket_planes()


def near_socket(co, slab=0.5, rad=3.8):
    for p, n in SOCK:
        v = co - p
        if abs(v.dot(n)) < slab and (v - n * v.dot(n)).length < rad:
            return True
    return False


def uv_islands(bm, layer):
    """island id per face: faces joined through edges whose UV agree at both ends."""
    par = list(range(len(bm.faces)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces
        ok = True
        for v in e.verts:
            u0 = [l[layer].uv for l in f0.loops if l.vert is v][0]
            u1 = [l[layer].uv for l in f1.loops if l.vert is v][0]
            if (u0 - u1).length > 1e-6:
                ok = False
                break
        if ok:
            par[find(f0.index)] = find(f1.index)
    return [find(f.index) for f in bm.faces]


def hit_uv(F, loc, layer):
    va, vb, vc = [q.vert.co for q in F.loops]
    ua, ub, uc = [Vector((q[layer].uv.x, q[layer].uv.y, 0.0)) for q in F.loops]
    r = geo.barycentric_transform(loc, va, vb, vc, ua, ub, uc)
    return ua.copy() if not all(math.isfinite(x) for x in r) else r


# ------------------------------------------------------------------------------------------------ 1. low poly
def build_lowpoly():
    pieces = []
    for slot in range(len(MATS)):
        ob = lod0.copy()
        ob.data = lod0.data.copy()
        ob.name = 'piece%d' % slot
        bpy.context.scene.collection.objects.link(ob)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != slot], context='FACES')
        bm.verts.ensure_lookup_table()
        prot = set()
        for e in bm.edges:
            if len(e.link_faces) != 2:
                prot.update(v.index for v in e.verts)
        for v in bm.verts:
            if near_socket(v.co):
                prot.add(v.index)
        if slot == FORM:
            # small bodies (soda straws, little crystals) keep their shape: decimated they turn into square or flat shards
            bm.faces.ensure_lookup_table()
            seen_ = set()
            n_small = 0
            keep_faces = 0
            for f0 in bm.faces:
                if f0.index in seen_:
                    continue
                st_, body = [f0], []
                seen_.add(f0.index)
                while st_:
                    g = st_.pop()
                    body.append(g)
                    for e in g.edges:
                        for h in e.link_faces:
                            if h.index not in seen_:
                                seen_.add(h.index)
                                st_.append(h)
                if len(body) < SMALL_BODY:
                    n_small += 1
                    keep_faces += len(body)
                    prot.update(v.index for g in body for v in g.verts)
            log('formations: %d small bodies (< %d faces) kept as they are' % (n_small, SMALL_BODY))
        bm.to_mesh(ob.data)
        bm.free()
        n_in = len(ob.data.polygons)
        if n_in:
            if slot == FORM:
                # the ratio applies to the bodies that are decimated; the small ones come on top
                ratio_ = (R_FORM * (n_in - keep_faces) + keep_faces) / n_in
            else:
                ratio_ = R_ROCK
            decimate_object(ob, ratio_, prot)
        log('slot %d %-16s %6d -> %6d tris (%d protected)' % (slot, MATS[slot].name, n_in, len(ob.data.polygons), len(prot)))
        pieces.append(ob)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in pieces:
        o.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    lp = bpy.context.view_layer.objects.active
    lp.name = name + '_LOD0new'
    bm = bmesh.new()
    bm.from_mesh(lp.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bm.to_mesh(lp.data)
    bm.free()
    idx = [q.material_index for q in lp.data.polygons]
    lp.data.materials.clear()
    for m in MATS:
        lp.data.materials.append(m)
    lp.data.polygons.foreach_set('material_index', idx)
    lp.data.update()
    return lp


lp = build_lowpoly()
finish_mesh(lp)
bmt = bmesh.new()
bmt.from_mesh(lp.data)
open_edges = sum(1 for e in bmt.edges if len(e.link_faces) != 2)
bmt.free()
bm0 = bmesh.new()
bm0.from_mesh(lod0.data)
bm0.faces.ensure_lookup_table()
open0 = sum(1 for e in bm0.edges if len(e.link_faces) != 2)
log('low poly: %d tris (%.1f%%), open edges %d (old %d)' % (len(lp.data.polygons), 100 * len(lp.data.polygons) / n0, open_edges, open0))
REPORT.update(tris_new=len(lp.data.polygons), open_edges_new=open_edges, open_edges_old=open0)

# the ring at every socket must survive exactly
ring_old = [v.co.copy() for v in bm0.verts if any(abs((v.co - p).dot(n)) < 0.02 and (v.co - (p + n * (v.co - p).dot(n))).length < 3.5 for p, n in SOCK)]
tree_lp = BVHTree.FromObject(lp, bpy.context.evaluated_depsgraph_get())
ring_err = max([tree_lp.find_nearest(c)[3] for c in ring_old] or [0.0])
log('socket ring: %d old vertices, worst distance to the new surface %.6f m' % (len(ring_old), ring_err))
REPORT['ring_points'], REPORT['ring_worst_m'] = len(ring_old), ring_err

# ------------------------------------------------------------------------------------------------ 2. UV set 1 (tiling layers)
me = lp.data
for n_ in list(me.uv_layers.keys()):
    me.uv_layers.remove(me.uv_layers[n_])
me.uv_layers.new(name='UVMap')
bm = bmesh.new()
bm.from_mesh(me)
uvl = bm.loops.layers.uv['UVMap']
tree_form = None
form_faces_old = [f for f in bm0.faces if f.material_index == FORM]
uv_old1 = bm0.loops.layers.uv['UVMap']
# nearest old formation face for the planar formation UVs: BVH of the formation faces only
fb = bmesh.new()
fmap = []
for f in form_faces_old:
    fb.faces.new([fb.verts.new(l.vert.co) for l in f.loops])
    fmap.append(f)
fb.faces.ensure_lookup_table()
tree_form = BVHTree.FromBMesh(fb)
for f in bm.faces:
    if f.material_index == FORM:
        for l in f.loops:
            loc, nor, idx, dist = tree_form.find_nearest(l.vert.co)
            r = hit_uv(fmap[idx], loc, uv_old1)
            l[uvl].uv = (r.x, r.y)
    else:
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        ua, va = [(1, 2), (0, 2), (0, 1)][ax]
        for l in f.loops:
            l[uvl].uv = (l.vert.co[ua] * UV_EARTH, l.vert.co[va] * UV_EARTH)
bm.to_mesh(me)
bm.free()
fb.free()
log('UV set 1 done (box projection on rock, planar transfer on formations)')

# ------------------------------------------------------------------------------------------------ 3. UV set 2 (the unique atlas)
from collections import deque
MAX_ANISO = float(E('CAVE_MAX_ANISO', '1.45'))
UV_MARGIN = float(E('CAVE_UV_MARGIN', '0.0015'))


def face_arrays(me_):
    nf_ = len(me_.polygons)
    fv_ = np.empty(nf_ * 3, dtype=np.int64)
    me_.polygons.foreach_get('vertices', fv_)
    fn_ = np.empty(nf_ * 3, dtype=np.float64)
    me_.polygons.foreach_get('normal', fn_)
    fa_ = np.empty(nf_, dtype=np.float64)
    me_.polygons.foreach_get('area', fa_)
    fc_ = np.empty(nf_ * 3, dtype=np.float64)
    me_.polygons.foreach_get('center', fc_)
    return fv_.reshape(-1, 3), fn_.reshape(-1, 3), fa_, fc_.reshape(-1, 3)


def uv_metrics(me_, layer='UVMask'):
    """per face: anisotropy (ratio of the Jacobian's singular values), texel scale, signed UV area"""
    nf_, nv_ = len(me_.polygons), len(me_.vertices)
    co = np.empty(nv_ * 3, dtype=np.float64)
    me_.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    fv_, _, fa_, _ = face_arrays(me_)
    uv = np.empty(nf_ * 6, dtype=np.float64)
    me_.uv_layers[layer].data.foreach_get('uv', uv)
    uv = uv.reshape(nf_, 3, 2)
    p0, p1, p2 = co[fv_[:, 0]], co[fv_[:, 1]], co[fv_[:, 2]]
    e1, e2 = p1 - p0, p2 - p0
    u1, u2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    t1l = np.maximum(np.linalg.norm(e1, axis=1), 1e-12)
    t1 = e1 / t1l[:, None]
    nr = np.cross(e1, e2)
    nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-12)
    t2 = np.cross(nr, t1)
    x1, x2, y2 = t1l, (e2 * t1).sum(axis=1), (e2 * t2).sum(axis=1)
    det_u = u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]
    valid = (np.abs(det_u) > 1e-14) & (fa_ > 1e-10)
    ys = np.where(np.abs(y2) > 1e-12, y2, 1.0)
    j00 = np.where(valid, u1[:, 0] / x1, 1.0)
    j10 = np.where(valid, u1[:, 1] / x1, 0.0)
    j01 = np.where(valid, (u2[:, 0] - j00 * x2) / ys, 0.0)
    j11 = np.where(valid, (u2[:, 1] - j10 * x2) / ys, 1.0)
    a_, b_, c_ = j00 * j00 + j10 * j10, j00 * j01 + j10 * j11, j01 * j01 + j11 * j11
    disc = np.sqrt(np.maximum((a_ - c_) ** 2 + 4 * b_ * b_, 0.0))
    lmax, lmin = np.maximum(0.5 * (a_ + c_ + disc), 1e-18), np.maximum(0.5 * (a_ + c_ - disc), 1e-18)
    uva = 0.5 * np.abs(det_u)
    return np.sqrt(lmax / lmin), np.sqrt(np.maximum(uva, 1e-18) / np.maximum(fa_, 1e-12)), 0.5 * det_u, valid, fa_


def seam_islands(bm_):
    seen, out = set(), []
    for f in bm_.faces:
        if f.index in seen:
            continue
        st, isl = [f], []
        seen.add(f.index)
        while st:
            g = st.pop()
            isl.append(g)
            for e in g.edges:
                if e.seam:
                    continue
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        st.append(h)
        out.append(isl)
    return out


def pca_cut(isl, fc_):
    """edges that cut an island in two across its long axis"""
    if len(isl) < 3:
        return []
    idx = np.array([g.index for g in isl])
    pts = fc_[idx]
    ctr = pts.mean(axis=0)
    cv = np.cov((pts - ctr).T)
    if not np.isfinite(cv).all():
        return []
    vals, vecs = np.linalg.eigh(cv)
    side = dict(zip(idx.tolist(), (((pts - ctr) @ vecs[:, np.argmax(vals)]) >= 0).tolist()))
    cut = []
    for g in isl:
        for e in g.edges:
            if not e.seam and len(e.link_faces) == 2:
                o = e.link_faces[0] if e.link_faces[1] is g else e.link_faces[1]
                if o.index in side and side[o.index] != side[g.index]:
                    cut.append(e)
    return cut


def conformal_unwrap():
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='CONFORMAL', margin=0.002)
    bpy.ops.object.mode_set(mode='OBJECT')


me.uv_layers.new(name='UVMask')
me.uv_layers.active = me.uv_layers['UVMask']
bpy.context.view_layer.objects.active = lp
for o in bpy.context.view_layer.objects:
    o.select_set(o is lp)

# charts: the six cardinal directions of the smoothed normal on rock, one chart per formation body
fv, fn, fa, fc = face_arrays(me)
nf, nv = len(fv), len(me.vertices)
fmat = np.array([p.material_index for p in me.polygons])
vn = np.zeros((nv, 3))
for k in range(3):
    np.add.at(vn, fv[:, k], fn * fa[:, None])
ed = np.unique(np.sort(np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]]), axis=1), axis=0)
deg = np.bincount(ed.ravel(), minlength=nv).astype(np.float64)
for _ in range(int(E('CAVE_UV_NSMOOTH', '8'))):
    s_ = np.zeros_like(vn)
    np.add.at(s_, ed[:, 0], vn[ed[:, 1]])
    np.add.at(s_, ed[:, 1], vn[ed[:, 0]])
    vn = (vn + s_) / (1.0 + deg[:, None])
sfn = vn[fv].mean(axis=1)
sfn /= np.maximum(np.linalg.norm(sfn, axis=1, keepdims=True), 1e-9)
dirs = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], dtype=np.float64)
label = np.argmax(sfn @ dirs.T, axis=1)
label[fmat == FORM] = 6
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()
nb = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm.faces]
chart = np.full(nf, -1, dtype=np.int32)
cid = 0
for i in range(nf):
    if chart[i] >= 0:
        continue
    q = deque([i])
    chart[i] = cid
    while q:
        u = q.popleft()
        for v in nb[u]:
            if chart[v] < 0 and label[v] == label[i]:
                chart[v] = cid
                q.append(v)
    cid += 1
counts = np.bincount(chart, minlength=cid)
for c_small in np.flatnonzero(counts < int(E('CAVE_MIN_CHART', '30'))):
    fs_ = np.flatnonzero(chart == c_small)
    if len(fs_) == 0 or label[fs_[0]] == 6:
        continue
    votes = {}
    for f in fs_:
        for g in nb[f]:
            if chart[g] != c_small and label[g] != 6:
                votes[int(chart[g])] = votes.get(int(chart[g]), 0) + 1
    if votes:
        chart[fs_] = max(votes, key=votes.get)
for e in bm.edges:
    e.seam = len(e.link_faces) != 2 or chart[e.link_faces[0].index] != chart[e.link_faces[1].index]
log('charts: %d (%d formation bodies)' % (len(np.unique(chart)), len(np.unique(chart[fmat == FORM]))))
# every island a topological disk before the unwrap
for _ in range(6):
    cuts = []
    for isl in seam_islands(bm):
        if len(isl) < 4:
            continue
        vs, es = {v.index for g in isl for v in g.verts}, {e.index for g in isl for e in g.edges}
        if len(vs) - len(es) + len(isl) != 1:
            cuts += pca_cut(isl, fc)
    if not cuts:
        break
    for e in cuts:
        e.seam = True
bm.to_mesh(me)
conformal_unwrap()
rounds = []
for rnd in range(int(E('CAVE_UV_ROUNDS', '8'))):
    aniso, tscale, sa, valid, _ = uv_metrics(me)
    bm.clear()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    med = max(float(np.median(tscale[valid])), 1e-9)
    cuts, nbad = [], 0
    for isl in seam_islands(bm):
        idx = np.array([g.index for g in isl])
        flip = bool((sa[idx] <= 0.0).any())
        if len(isl) < 40 and not flip:
            continue
        sc_p5, sc_p95 = max(float(np.percentile(tscale[idx], 5)), 1e-9), float(np.percentile(tscale[idx], 95))
        degenerate = float(tscale[idx].min()) < 0.05 * med or float(tscale[idx].max()) > 8.0 * med
        if flip or float(np.percentile(aniso[idx], 95)) > MAX_ANISO or sc_p95 / sc_p5 > 2.2 or degenerate:
            c_ = pca_cut(isl, fc)
            if c_:
                cuts += c_
                nbad += 1
    if not cuts:
        break
    for e in cuts:
        e.seam = True
    bm.to_mesh(me)
    conformal_unwrap()
    rounds.append(nbad)
bm.clear()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
uv2 = bm.loops.layers.uv['UVMask']
uv1_ = bm.loops.layers.uv['UVMap']
rng_uv = np.random.default_rng(11)


def small_body_cylinders():
    """soda straws and little crystals: one island per body, a cylinder map (angle x length), no chart splitting"""
    seen_, n_b = set(), 0
    for f0 in bm.faces:
        if f0.index in seen_ or f0.material_index != FORM:
            continue
        st_, body = [f0], []
        seen_.add(f0.index)
        while st_:
            g = st_.pop()
            body.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen_ and h.material_index == FORM:
                        seen_.add(h.index)
                        st_.append(h)
        if len(body) >= SMALL_BODY:
            continue
        vs = {v.index: v.co.copy() for g in body for v in g.verts}
        P = np.array([c[:] for c in vs.values()])
        ctr = P.mean(axis=0)
        w, V = np.linalg.eigh(np.cov((P - ctr).T)) if len(P) > 3 else (np.ones(3), np.eye(3))
        ax_, b1, b2 = V[:, 2], V[:, 1], V[:, 0]
        rad = float(np.mean(np.hypot((P - ctr) @ b1, (P - ctr) @ b2))) + 1e-4
        for g in body:
            ang = [math.atan2(float((l.vert.co - Vector(ctr)).dot(Vector(b2))), float((l.vert.co - Vector(ctr)).dot(Vector(b1)))) for l in g.loops]
            for k_ in (1, 2):
                while ang[k_] - ang[0] > math.pi:
                    ang[k_] -= 2 * math.pi
                while ang[k_] - ang[0] < -math.pi:
                    ang[k_] += 2 * math.pi
            for l, a_ in zip(g.loops, ang):
                l[uv2].uv = (a_ * rad, float((l.vert.co - Vector(ctr)).dot(Vector(ax_))))
            for e in g.edges:
                if all(h.material_index == FORM and h.index in seen_ for h in e.link_faces):
                    e.seam = False
        n_b += 1
    return n_b


log('small bodies on a cylinder map: %d' % small_body_cylinders())
by_isl = dict(enumerate(seam_islands(bm)))
for fs in by_isl.values():
    # exact target density per island: formations FORM_DENS times the rock
    pts = [l[uv2].uv for f in fs for l in f.loops]
    cx = sum(p.x for p in pts) / len(pts)
    cy = sum(p.y for p in pts) / len(pts)
    uva = sum(0.5 * abs((f.loops[1][uv2].uv.x - f.loops[0][uv2].uv.x) * (f.loops[2][uv2].uv.y - f.loops[0][uv2].uv.y) - (f.loops[2][uv2].uv.x - f.loops[0][uv2].uv.x) * (f.loops[1][uv2].uv.y - f.loops[0][uv2].uv.y)) for f in fs)
    a3_ = sum(f.calc_area() for f in fs)
    if uva < 1e-14 or a3_ < 1e-12:
        continue
    is_form = fs[0].material_index == FORM
    fd_ = FORM_DENS if is_form else 1.0
    k = math.sqrt(a3_ / uva) * 0.01 * fd_
    off = rng_uv.random(2)
    for f in fs:
        for l in f.loops:
            u = l[uv2].uv
            l[uv2].uv = (cx + (u.x - cx) * k, cy + (u.y - cy) * k)
            if is_form:
                # tiling UVs of the formations follow the chart: no planar stretch, a random offset per island
                l[uv1_].uv = ((l[uv2].uv.x - cx) * (100.0 / fd_) * UV_FORM + off[0], (l[uv2].uv.y - cy) * (100.0 / fd_) * UV_FORM + off[1])
n_form_isl = sum(1 for fs in by_isl.values() if fs[0].material_index == FORM)
bm.to_mesh(me)
bm.free()
log('conformal unwrap: %d islands (%d rock, %d formation), split rounds %s' % (len(by_isl), len(by_isl) - n_form_isl, n_form_isl, rounds))
bpy.context.scene.tool_settings.use_uv_select_sync = True
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=UV_MARGIN, shape_method=E('CAVE_PACK_SHAPE', 'CONCAVE'))
bpy.ops.object.mode_set(mode='OBJECT')
an_, _, _, v_, fa_ = uv_metrics(me)
log('anisotropy (area weighted): median %.2f, p95 %.2f, p99 %.2f' % tuple(float(np.interp(q, np.cumsum(fa_[v_][np.argsort(an_[v_])]) / fa_[v_].sum(), np.sort(an_[v_]))) for q in (0.5, 0.95, 0.99)))
REPORT['aniso_area_weighted_p95'] = float(np.interp(0.95, np.cumsum(fa_[v_][np.argsort(an_[v_])]) / fa_[v_].sum(), np.sort(an_[v_])))

uvd = np.empty(len(me.loops) * 2, dtype=np.float32)
me.uv_layers['UVMask'].data.foreach_get('uv', uvd)
uvd = uvd.reshape(-1, 2)
tri = np.array([p.vertices[:] for p in me.polygons])
loops = np.array([p.loop_indices[:] for p in me.polygons])
uvt = uvd[loops]                                                       # (n,3,2)
uv_area = 0.5 * np.abs((uvt[:, 1, 0] - uvt[:, 0, 0]) * (uvt[:, 2, 1] - uvt[:, 0, 1]) - (uvt[:, 2, 0] - uvt[:, 0, 0]) * (uvt[:, 1, 1] - uvt[:, 0, 1]))
a3 = np.array([p.area for p in me.polygons])
fm = np.array([p.material_index for p in me.polygons])
cover = float(uv_area.sum())
dens = lambda sel: (math.sqrt(uv_area[sel].sum() / max(a3[sel].sum(), 1e-9)) * NMO_RES)
log('atlas coverage %.1f%%, texel density rock %.1f px/m, formations %.1f px/m at %d px (outside the unit square: %d loops)' % (
    100 * cover, dens(fm != FORM), dens(fm == FORM) if (fm == FORM).any() else 0, NMO_RES, int(((uvd < 0) | (uvd > 1)).any(axis=1).sum())))
rel = np.sqrt(uv_area / np.maximum(a3, 1e-12))
rel = rel[(fm != FORM) & (uv_area > 0)]
rel = rel / np.median(rel)
log('rock texel density spread (area weighted p5 / p95 vs median): %.2f / %.2f' % tuple(np.percentile(rel, [5, 95])))
REPORT.update(density_spread_p5_p95=[float(x) for x in np.percentile(rel, [5, 95])], atlas_coverage=cover, density_rock_px_m=dens(fm != FORM), density_form_px_m=dens(fm == FORM) if (fm == FORM).any() else 0, islands=len(by_isl))
lp.data.update()
if not DO_BAKE:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + '_stage.blend'))
    log('CAVE_BAKE=0: stopped after the mesh and UVs')
    sys.exit(0)

# ------------------------------------------------------------------------------------------------ 4. high poly with micro relief
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
for backend in ('HIP', 'OPTIX', 'CUDA', 'ONEAPI'):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        if [d for d in prefs.devices if d.type != 'CPU']:
            for d in prefs.devices:
                d.use = d.type != 'CPU'
            sc.cycles.device = 'GPU'
            break
    except Exception:
        continue
sc.cycles.use_adaptive_sampling = False
sc.cycles.use_denoising = False
sc.view_settings.view_transform = 'Raw'
sc.view_settings.look = 'None'
log('cycles device %s' % sc.cycles.device)


def N(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def L(nt, a, b):
    nt.links.new(a, b)


def math_(nt, op, a=None, b=None):
    n = N(nt, 'ShaderNodeMath', operation=op)
    for i, x in enumerate((a, b)):
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        elif x is not None:
            L(nt, x, n.inputs[i])
    return n.outputs[0]


def maprange(nt, v, a, b, c=0.0, d=1.0, smooth=False):
    n = N(nt, 'ShaderNodeMapRange', clamp=True, interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR')
    L(nt, v, n.inputs['Value'])
    for k, x in zip(('From Min', 'From Max', 'To Min', 'To Max'), (a, b, c, d)):
        n.inputs[k].default_value = x
    return n.outputs['Result']


def noise(nt, vec, scale, detail=3.0, rough=0.55, distortion=0.0):
    n = N(nt, 'ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = distortion
    L(nt, vec, n.inputs['Vector'])
    return n.outputs['Fac']


def voronoi(nt, vec, scale, feature='F1', rnd=1.0, smooth=0.0):
    n = N(nt, 'ShaderNodeTexVoronoi', feature=feature)
    n.inputs['Scale'].default_value = scale
    n.inputs['Randomness'].default_value = rnd
    if feature == 'SMOOTH_F1':
        n.inputs['Smoothness'].default_value = smooth
    L(nt, vec, n.inputs['Vector'])
    return n.outputs['Distance']


def hp_material(kind):
    """Micro relief on top of the old geometry. Height 0..1; Bump distance = relief depth in metres. Returns the material and a
    socket with the cavity darkening of the same height field."""
    m = bpy.data.materials.new('HP_' + kind)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    pos = N(nt, 'ShaderNodeNewGeometry').outputs['Position']
    if kind == 'rock':
        # Only relief the atlas can carry (a texel is ~2 cm, so 8 cm and up); finer grain comes from the tiling layers in the engine.
        # walls and ceiling: dissolution scallops 20 cm and 9 cm, patchy, soft lumps ~10 cm
        cell = voronoi(nt, noise_warp(nt, pos, 2.0, 0.06), 5.0, 'SMOOTH_F1', 1.0, 0.7)
        big = maprange(nt, cell, 0.05, 0.95, 0.0, 1.0, True)
        cell2 = voronoi(nt, noise_warp(nt, pos, 4.0, 0.04), 10.0, 'SMOOTH_F1', 1.0, 0.7)
        small = maprange(nt, cell2, 0.05, 0.90, 0.0, 1.0, True)
        patch = maprange(nt, noise(nt, pos, 0.8, 2.0), 0.35, 0.65, 0.2, 1.0, True)
        lumps = noise(nt, pos, 8.0, 2.0, 0.5)
        h_w = math_(nt, 'ADD', math_(nt, 'MULTIPLY', math_(nt, 'MULTIPLY', big, patch), 0.50),
                    math_(nt, 'ADD', math_(nt, 'MULTIPLY', math_(nt, 'MULTIPLY', small, patch), 0.22), math_(nt, 'MULTIPLY', lumps, 0.28)))
        # floor-like faces: mud-crack polygons ~30 cm with 4 cm grooves, lumps
        edge = N(nt, 'ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE')
        edge.inputs['Scale'].default_value = 3.5
        L(nt, noise_warp(nt, pos, 1.5, 0.08), edge.inputs['Vector'])
        crack = maprange(nt, edge.outputs['Distance'], 0.0, 0.22, 0.0, 1.0, True)
        lump = noise(nt, pos, 7.0, 2.0, 0.5)
        h_f = math_(nt, 'ADD', math_(nt, 'MULTIPLY', crack, 0.55), math_(nt, 'MULTIPLY', lump, 0.45))
        nsep = N(nt, 'ShaderNodeSeparateXYZ')
        L(nt, N(nt, 'ShaderNodeNewGeometry').outputs['Normal'], nsep.inputs[0])
        f = maprange(nt, nsep.outputs['Z'], 0.35, 0.75, 0.0, 1.0, True)
        h = math_(nt, 'ADD', math_(nt, 'MULTIPLY', h_w, math_(nt, 'SUBTRACT', 1.0, f)), math_(nt, 'MULTIPLY', h_f, f))
        depth = 0.045
        depth_sock = math_(nt, 'ADD', math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', 1.0, f), 0.060 * MICRO * WALL_BOOST), math_(nt, 'MULTIPLY', f, 0.035 * MICRO))
    else:
        # flowstone: vertical flutes and soft ripples (stretched in z)
        sep = N(nt, 'ShaderNodeSeparateXYZ')
        L(nt, pos, sep.inputs[0])
        st = N(nt, 'ShaderNodeCombineXYZ')
        L(nt, math_(nt, 'MULTIPLY', sep.outputs['X'], 1.0), st.inputs['X'])
        L(nt, math_(nt, 'MULTIPLY', sep.outputs['Y'], 1.0), st.inputs['Y'])
        L(nt, math_(nt, 'MULTIPLY', sep.outputs['Z'], 0.12), st.inputs['Z'])
        flute = noise(nt, st.outputs[0], 12.0, 2.0, 0.5)
        ripple = noise(nt, pos, 9.0, 2.0, 0.5)
        h = math_(nt, 'ADD', math_(nt, 'MULTIPLY', flute, 0.65), math_(nt, 'MULTIPLY', ripple, 0.35))
        depth = 0.012
    bump = N(nt, 'ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = depth * MICRO
    if kind == 'rock':
        L(nt, depth_sock, bump.inputs['Distance'])
    L(nt, h, bump.inputs['Height'])
    L(nt, bump.outputs['Normal'], bsdf.inputs['Normal'])
    cav = maprange(nt, h, 0.0, 1.0, 0.80, 1.0)
    return m, cav


def noise_warp(nt, pos, scale, amount):
    """pos pushed by noise: breaks the straight look of Voronoi cells"""
    n = N(nt, 'ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 2.0
    L(nt, pos, n.inputs['Vector'])
    mix = N(nt, 'ShaderNodeVectorMath', operation='SCALE')
    mix.inputs['Scale'].default_value = amount
    sub = N(nt, 'ShaderNodeVectorMath', operation='SUBTRACT')
    L(nt, n.outputs['Color'], sub.inputs[0])
    sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    L(nt, sub.outputs[0], mix.inputs[0])
    add = N(nt, 'ShaderNodeVectorMath', operation='ADD')
    L(nt, pos, add.inputs[0])
    L(nt, mix.outputs[0], add.inputs[1])
    return add.outputs[0]


hp = lod0
hp.name = 'HP'
finish_mesh(hp)
hp_mats = {}
cav_sock = {}
for slot in range(len(MATS)):
    hp_mats[slot], cav_sock[slot] = hp_material('form' if slot == FORM else 'rock')
for i, m in enumerate(hp_mats.values()):
    hp.material_slots[i].material = m

# the bake target: LP copy with one material and the atlas as the active UV set
bk = lp.copy()
bk.data = lp.data.copy()
bk.name = 'BAKE'
bpy.context.scene.collection.objects.link(bk)
bk.data.materials.clear()
tgt_mat = bpy.data.materials.new('TGT')
tgt_mat.use_nodes = True
img_node = tgt_mat.node_tree.nodes.new('ShaderNodeTexImage')
tgt_mat.node_tree.nodes.active = img_node
bk.data.materials.append(tgt_mat)
for p in bk.data.polygons:
    p.material_index = 0
bk.data.uv_layers.active = bk.data.uv_layers['UVMask']
bk.data.uv_layers['UVMask'].active_render = True
for o in bpy.data.objects:
    if o.type == 'MESH' and o not in (hp, bk):
        o.hide_render = True
        o.hide_set(True)


def new_image(nm, res, fill):
    im = bpy.data.images.new(nm, res, res, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.tile(np.array(fill, dtype=np.float32), res * res))
    return im


def to_np(im, res):
    a = np.empty(res * res * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(res, res, 4)


def bake(kind, res, fill, **kw):
    im = new_image('_b_' + kind, res, fill)
    img_node.image = im
    bpy.ops.object.select_all(action='DESELECT')
    hp.select_set(True)
    bk.select_set(True)
    bpy.context.view_layer.objects.active = bk
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, use_clear=False, **kw)
    a = to_np(im, res)
    bpy.data.images.remove(im)
    return a


CAGE, RAY = float(E('CAVE_CAGE', '0.06')), float(E('CAVE_RAY', '0.14'))
sc.cycles.samples = 8
log('baking normals %d' % NMO_RES)
nrm = bake('NORMAL', NMO_RES, (0.5, 0.5, 1.0, 1.0), normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z',
           cage_extrusion=CAGE, max_ray_distance=RAY, margin=6, margin_type='EXTEND')
nx, ny, nz = nrm[..., 0] * 2 - 1, nrm[..., 1] * 2 - 1, nrm[..., 2] * 2 - 1
miss = nz < 0.15
log('normal bake: %.4f%% of texels read a near-flat z (ray miss or empty)' % (100 * float(miss.mean())))
rad = np.hypot(nx, ny)
sc_ = np.minimum(1.0, 0.85 / np.maximum(rad, 1e-6))
nmo = np.zeros((NMO_RES, NMO_RES, 4), dtype=np.float32)
nmo[..., 0] = 0.5 + 0.5 * nx * sc_
nmo[..., 1] = 0.5 + 0.5 * ny * sc_
nmo[..., 2] = 0.0
nmo[..., 3] = 1.0
REPORT['normal_tilt_mean_deg'] = float(np.degrees(np.arcsin(np.clip(rad[~miss], 0, 1))).mean()) if (~miss).any() else 0.0

if E('CAVE_SAVE_BLEND', '0') == '1':
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + '_hp.blend'), copy=True)
if DO_AO:
    log('baking cavity AO')
    # geometry cavities of the old mesh (0.6 m) times the cavity of the micro height field
    mat_nodes = []
    for slot in range(len(MATS)):
        nt = hp_mats[slot].node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        ao = N(nt, 'ShaderNodeAmbientOcclusion', samples=8, only_local=True)
        ao.inputs['Distance'].default_value = 0.6
        em = N(nt, 'ShaderNodeEmission')
        prod = math_(nt, 'MULTIPLY', ao.outputs['AO'], cav_sock[slot])
        L(nt, prod, em.inputs['Color'])
        L(nt, em.outputs['Emission'], out.inputs['Surface'])
        mat_nodes.append((nt, out, bs, em))
    sc.cycles.samples = 16
    ao_img = bake('EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), cage_extrusion=CAGE, max_ray_distance=RAY, margin=6, margin_type='EXTEND')
    for nt, out, bs, em in mat_nodes:
        L(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    sc.cycles.samples = 1
    AO_FLOOR = float(E('CAVE_AO_FLOOR', '0.55'))      # a cave is lit by ambient probes alone: full AO would black out every crevice
    nmo[..., 3] = AO_FLOOR + (1.0 - AO_FLOOR) * np.clip(ao_img[..., 0], 0.0, 1.0)
    REPORT['ao_mean'] = float(nmo[..., 3].mean())

# the old mask, looked up through the old atlas on the old surface and baked onto the new atlas
log('baking mask %d' % MASK_RES)
old_mask = bpy.data.images.load(os.path.join(SRC, name + '_MASK.tif'))
old_mask.colorspace_settings.name = 'Non-Color'
REPORT['old_mask_px'] = list(old_mask.size)
log('old mask %s, %d channels' % (list(old_mask.size), old_mask.channels))
mm = bpy.data.materials.new('MASKSRC')
mm.use_nodes = True
mnt = mm.node_tree
for n in list(mnt.nodes):
    mnt.nodes.remove(n)
tx = N(mnt, 'ShaderNodeTexImage', interpolation='Linear')
tx.image = old_mask
uvn = N(mnt, 'ShaderNodeUVMap', uv_map='UVMask')
L(mnt, uvn.outputs['UV'], tx.inputs['Vector'])
em = N(mnt, 'ShaderNodeEmission')
L(mnt, tx.outputs['Color'], em.inputs['Color'])
mo = N(mnt, 'ShaderNodeOutputMaterial')
L(mnt, em.outputs['Emission'], mo.inputs['Surface'])
hp.data.materials.clear()
hp.data.materials.append(mm)
for p in hp.data.polygons:
    p.material_index = 0
sc.cycles.samples = 4
msk = bake('EMIT', MASK_RES, (0.0, 0.0, 0.0, 1.0), cage_extrusion=CAGE, max_ray_distance=RAY, margin=6, margin_type='EXTEND')

# ------------------------------------------------------------------------------------------------ 5. textures out


def save_tiff(arr, path, alpha):
    h, w = arr.shape[:2]
    q = np.round(np.clip(arr, 0, 1) * 255) / 255
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = q[..., :arr.shape[2]]
    im = bpy.data.images.new('_save', w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    if alpha:
        im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(rgba.ravel())
    s = bpy.context.scene
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'TIFF'
    s.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.tiff_codec = 'LZW'
    im.save_render(path, scene=s)
    bpy.data.images.remove(im)


save_tiff(nmo, os.path.join(OUT, name + '_NMO.tif'), True)
save_tiff(msk[..., :3], os.path.join(OUT, name + '_MASK.tif'), False)
log('textures written')

# ------------------------------------------------------------------------------------------------ 6. LODs and export
lp.hide_set(False)
lp.name = name + '_LOD0'
bm_lp = bmesh.new()
bm_lp.from_mesh(lp.data)
bm_lp.faces.ensure_lookup_table()
uvm_lp = bm_lp.loops.layers.uv['UVMask']
isl_lp = uv_islands(bm_lp, uvm_lp)
tree_lp = BVHTree.FromBMesh(bm_lp)


def make_lod(level, ratio):
    ob = lp.copy()
    ob.data = lp.data.copy()
    ob.name = '%s_LOD%d' % (name, level)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if level >= 2:                         # small formation bodies drop out of the far LOD
        seen, drop = set(), []
        for f0 in bm.faces:
            if f0 in seen or f0.material_index != FORM:
                continue
            comp, st = [], [f0]
            seen.add(f0)
            while st:
                g = st.pop()
                comp.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h not in seen and h.material_index == FORM:
                            seen.add(h)
                            st.append(h)
            if len(comp) < 1500:
                drop.extend(comp)
        bmesh.ops.delete(bm, geom=drop, context='FACES')
    bm.verts.ensure_lookup_table()
    prot = set()
    for e in bm.edges:
        if len(e.link_faces) != 2 or e.link_faces[0].material_index != e.link_faces[1].material_index:
            prot.update(v.index for v in e.verts)
    for v in bm.verts:
        if near_socket(v.co):
            prot.add(v.index)
    n_now = len(bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    decimate_object(ob, ratio * len(lp.data.polygons) / max(n_now, 1), prot)
    # UV1 again from the rule, UV2 from the new LOD0 surface
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv1 = bm.loops.layers.uv['UVMap']
    uv2_ = bm.loops.layers.uv['UVMask']
    half = 0.5 / NMO_RES
    flat = 0
    for f in bm.faces:
        hits = [tree_lp.find_nearest(l.vert.co) for l in f.loops]
        if f.material_index == FORM:
            for l, h in zip(f.loops, hits):
                r = hit_uv(bm_lp.faces[h[2]], h[0], bm_lp.loops.layers.uv['UVMap'])
                l[uv1].uv = (r.x, r.y)
        else:
            ax = max(range(3), key=lambda i: abs(f.normal[i]))
            ua, va = [(1, 2), (0, 2), (0, 1)][ax]
            for l in f.loops:
                l[uv1].uv = (l.vert.co[ua] * UV_EARTH, l.vert.co[va] * UV_EARTH)
        if len({isl_lp[h[2]] for h in hits}) == 1:
            for l, h in zip(f.loops, hits):
                r = hit_uv(bm_lp.faces[h[2]], h[0], uvm_lp)
                l[uv2_].uv = (min(max(r.x, 0.0), 1.0), min(max(r.y, 0.0), 1.0))
        else:
            flat += 1
            loc, nor, idx, dist = tree_lp.find_nearest(f.calc_center_median())
            c = hit_uv(bm_lp.faces[idx], loc, uvm_lp)
            for l, (dx, dy) in zip(f.loops, ((-half, -half), (half, -half), (0.0, half))):
                l[uv2_].uv = (min(max(c.x + dx, 0.0), 1.0), min(max(c.y + dy, 0.0), 1.0))
    bm.to_mesh(ob.data)
    bm.free()
    finish_mesh(ob)
    log('LOD%d: %d tris (%.0f%% of the new LOD0), %d triangles straddle atlas islands' % (level, len(ob.data.polygons), 100 * len(ob.data.polygons) / len(lp.data.polygons), flat))
    return ob


lods = []
for lv, r in enumerate(LOD_RATIOS, 1):
    o = make_lod(lv, r)
    if lods and len(o.data.polygons) > 0.9 * len(lods[-1].data.polygons):
        bpy.data.objects.remove(o)
        break
    lods.append(o)
REPORT['lod_tris'] = [len(o.data.polygons) for o in lods]
REPORT['slot_tris_lod0'] = {MATS[s].name: int(((fm == s)).sum()) for s in range(len(MATS))}
assert max(REPORT['slot_tris_lod0'].values()) < 65000, 'a slot has 65000 triangles or more'

for o in bpy.data.objects:
    o.hide_set(False)
    o.hide_render = False
for o in list(bpy.data.objects):
    if o.name in ('HP', 'BAKE') or o.name.startswith('piece'):
        bpy.data.objects.remove(o)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
for o in [lp, utm] + lods + empties:
    if o:
        o.select_set(True)
bpy.context.view_layer.objects.active = lp
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
REPORT['seconds'] = round(time.time() - T0, 1)
json.dump(REPORT, open(os.path.join(OUT, name + '_reduce.json'), 'w'), indent=1)
log('DONE ' + json.dumps(REPORT))
