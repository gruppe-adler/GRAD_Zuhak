"""Bakes the detail of a generated cave shell into a normal map for its reduced engine model (2026-12-21).
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_bake.py -- <built fbx> <shellgen fbx> <shell_mask.json> <out folder> <model name>
  <built fbx>     result of cave_shell_build.py (LOD0..2, UTM_, sockets): the low poly, its triangles are not changed
  <shellgen fbx>  the full resolution generator output: the high poly; it gets extra micro relief (bump graph) before the bake
Output in <out folder> (outside the addon): <model>.fbx (UV1 kept, UV2 = unique atlas), <model>_NMO.tif (RG tangent normal, A cavity AO),
<model>_MASK.tif (the layer mask of the build, looked up through its 1D ramp and baked onto the atlas), <model>_bake.json.
Env: CAVE_NMO_RES 4096, CAVE_MASK_RES 1024, CAVE_MICRO 1.0, CAVE_WALL_BOOST 1.7, CAVE_AO 1, CAVE_AO_FLOOR 0.55, CAVE_CAGE 0.10, CAVE_RAY 0.22.
Atlas unwrap and micro relief are taken from cave_reduce.py (the Hall_Lake pilot)."""
import json, math, os, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils import geometry as geo

E = os.environ.get
FORM = -1                                # these shells have no formation slot: every face is rock
SMALL_BODY = 80
UV_FORM = 0.0205
NMO_RES, MASK_RES = int(E('CAVE_NMO_RES', '4096')), int(E('CAVE_MASK_RES', '1024'))
MICRO = float(E('CAVE_MICRO', '1.0'))
WALL_BOOST = float(E('CAVE_WALL_BOOST', '1.7'))
DO_AO, FORM_DENS = E('CAVE_AO', '1') == '1', 1.0
SHARP = math.radians(60)
low_fbx, high_fbx, mask_json, OUT, name = sys.argv[sys.argv.index('--') + 1:][:5]
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
REPORT = {'model': name}


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


def finish_mesh(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    if ob.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > SHARP)
    bm.to_mesh(ob.data)
    bm.free()


def hit_uv(F, loc, layer):
    va, vb, vc = [q.vert.co for q in F.loops]
    ua, ub, uc = [Vector((q[layer].uv.x, q[layer].uv.y, 0.0)) for q in F.loops]
    r = geo.barycentric_transform(loc, va, vb, vc, ua, ub, uc)
    return ua.copy() if not all(math.isfinite(x) for x in r) else r


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=low_fbx)
lp = bpy.data.objects[name + '_LOD0']
lods = [bpy.data.objects[n] for n in (name + '_LOD1', name + '_LOD2') if n in bpy.data.objects]
utm = bpy.data.objects['UTM_' + name]
empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
for o in [lp, utm] + lods:
    assert max(abs(a - b) for ra, rb in zip(o.matrix_world, Matrix.Identity(4)) for a, b in zip(ra, rb)) < 1e-4, 'object transform is not identity: ' + o.name
finish_mesh(lp)
me = lp.data
assert [l.name for l in me.uv_layers] == ['UVMap', 'UVMask'], [l.name for l in me.uv_layers]
me.uv_layers['UVMask'].name = 'MaskU'      # the build's 1D mask coordinate, kept for the mask bake
log('low poly %d tris, LODs %s' % (len(me.polygons), [len(o.data.polygons) for o in lods]))

# ------------------------------------------------------------------------------------------------ unique atlas on UV2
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
        h_f = math_(nt, 'ADD', math_(nt, 'MULTIPLY', math_(nt, 'MULTIPLY', crack, maprange(nt, noise(nt, pos, 0.45, 2.0), 0.50, 0.66, 0.0, 1.0, True)), 0.40), math_(nt, 'MULTIPLY', lump, 0.45))
        nsep = N(nt, 'ShaderNodeSeparateXYZ')
        L(nt, N(nt, 'ShaderNodeNewGeometry').outputs['Normal'], nsep.inputs[0])
        f = maprange(nt, nsep.outputs['Z'], 0.35, 0.75, 0.0, 1.0, True)
        h = math_(nt, 'ADD', math_(nt, 'MULTIPLY', h_w, math_(nt, 'SUBTRACT', 1.0, f)), math_(nt, 'MULTIPLY', h_f, f))
        depth = 0.045
        depth_sock = math_(nt, 'ADD', math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', 1.0, f), 0.060 * MICRO * WALL_BOOST), math_(nt, 'MULTIPLY', f, 0.028 * MICRO))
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



# ------------------------------------------------------------------------------------------------ high poly
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=high_fbx)
new = [o for o in bpy.data.objects if o not in before]
hp = max((o for o in new if o.type == 'MESH'), key=lambda o: len(o.data.polygons))
for o in new:
    if o is not hp:
        bpy.data.objects.remove(o)
hp.name = 'HP'
finish_mesh(hp)
log('high poly %d tris' % len(hp.data.polygons))
rock, cav = hp_material('rock')
for i in range(len(hp.material_slots)):
    hp.material_slots[i].material = rock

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


def bake(kind, res, fill, from_hp=True, **kw):
    im = new_image('_b_' + kind, res, fill)
    img_node.image = im
    bpy.ops.object.select_all(action='DESELECT')
    hp.select_set(from_hp)
    bk.select_set(True)
    bpy.context.view_layer.objects.active = bk
    bpy.ops.object.bake(type=kind, use_selected_to_active=from_hp, use_clear=False, margin=6, margin_type='EXTEND', **kw)
    a = to_np(im, res)
    bpy.data.images.remove(im)
    return a


CAGE, RAY = float(E('CAVE_CAGE', '0.10')), float(E('CAVE_RAY', '0.22'))
sc.cycles.samples = 8
log('baking normals %d' % NMO_RES)
nrm = bake('NORMAL', NMO_RES, (0.5, 0.5, 1.0, 1.0), normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z', cage_extrusion=CAGE, max_ray_distance=RAY)
nx, ny, nz = nrm[..., 0] * 2 - 1, nrm[..., 1] * 2 - 1, nrm[..., 2] * 2 - 1
miss = nz < 0.15
rad = np.hypot(nx, ny)
sc_ = np.minimum(1.0, 0.85 / np.maximum(rad, 1e-6))
nmo = np.zeros((NMO_RES, NMO_RES, 4), dtype=np.float32)
nmo[..., 0] = 0.5 + 0.5 * nx * sc_
nmo[..., 1] = 0.5 + 0.5 * ny * sc_
nmo[..., 3] = 1.0
REPORT['normal_near_flat_z_share'] = float(miss.mean())
REPORT['normal_tilt_mean_deg'] = float(np.degrees(np.arcsin(np.clip(rad[~miss], 0, 1))).mean())
log('normal bake: near-flat z %.4f%%, mean tilt %.1f deg' % (100 * miss.mean(), REPORT['normal_tilt_mean_deg']))

if DO_AO:
    log('baking cavity AO')
    nt = rock.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    ao = N(nt, 'ShaderNodeAmbientOcclusion', samples=8, only_local=True)
    ao.inputs['Distance'].default_value = 0.6
    em = N(nt, 'ShaderNodeEmission')
    L(nt, math_(nt, 'MULTIPLY', ao.outputs['AO'], cav), em.inputs['Color'])
    L(nt, em.outputs['Emission'], out.inputs['Surface'])
    sc.cycles.samples = 16
    ao_img = bake('EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), cage_extrusion=CAGE, max_ray_distance=RAY)
    floor_ = float(E('CAVE_AO_FLOOR', '0.55'))
    nmo[..., 3] = floor_ + (1.0 - floor_) * np.clip(ao_img[..., 0], 0.0, 1.0)
    REPORT['ao_mean'] = float(nmo[..., 3].mean())

log('baking mask %d' % MASK_RES)
ramp = np.array(json.load(open(mask_json))['rgb'], dtype=np.float32) / 255.0      # (256, 3)
lut = bpy.data.images.new('lut', 256, 16, alpha=True)
lut.colorspace_settings.name = 'Non-Color'
px = np.ones((16, 256, 4), dtype=np.float32)
px[..., :3] = ramp[None, :, :]
lut.pixels.foreach_set(px.ravel())
mnt = tgt_mat.node_tree
tx = N(mnt, 'ShaderNodeTexImage', interpolation='Linear', extension='EXTEND')
tx.image = lut
uvn = N(mnt, 'ShaderNodeUVMap', uv_map='MaskU')
L(mnt, uvn.outputs['UV'], tx.inputs['Vector'])
em = N(mnt, 'ShaderNodeEmission')
L(mnt, tx.outputs['Color'], em.inputs['Color'])
mo = next(n for n in mnt.nodes if n.type == 'OUTPUT_MATERIAL')
L(mnt, em.outputs['Emission'], mo.inputs['Surface'])
mnt.nodes.active = img_node
sc.cycles.samples = 4
msk = bake('EMIT', MASK_RES, (0.0, 0.0, 0.0, 1.0), from_hp=False)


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

# ------------------------------------------------------------------------------------------------ atlas UVs on LOD1 / LOD2, export
bpy.data.objects.remove(bk)
bpy.data.objects.remove(hp)
for o in [lp, utm] + lods + empties:
    o.hide_set(False)
    o.hide_render = False
me.uv_layers.remove(me.uv_layers['MaskU'])
bm_lp = bmesh.new()
bm_lp.from_mesh(me)
bm_lp.faces.ensure_lookup_table()
uvm = bm_lp.loops.layers.uv['UVMask']
tree = BVHTree.FromBMesh(bm_lp)


def atlas_island_of_faces(bm_, layer):
    par = list(range(len(bm_.faces)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for e in bm_.edges:
        if len(e.link_faces) == 2:
            f, g = e.link_faces
            same = all((next(l for l in f.loops if l.vert is v)[layer].uv - next(l for l in g.loops if l.vert is v)[layer].uv).length < 1e-5 for v in e.verts)
            if same:
                par[find(f.index)] = find(g.index)
    return [find(i) for i in range(len(bm_.faces))]


isl = atlas_island_of_faces(bm_lp, uvm)
half = 0.5 / NMO_RES
for ob in lods:
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv2 = bm.loops.layers.uv['UVMask']
    straddle = 0
    for f in bm.faces:
        hits = [tree.find_nearest(l.vert.co) for l in f.loops]
        if len({isl[h[2]] for h in hits}) == 1:
            for l, h in zip(f.loops, hits):
                r = hit_uv(bm_lp.faces[h[2]], h[0], uvm)
                l[uv2].uv = (min(max(r.x, 0.0), 1.0), min(max(r.y, 0.0), 1.0))
        else:
            straddle += 1
            loc, nor, idx, dist = tree.find_nearest(f.calc_center_median())
            c = hit_uv(bm_lp.faces[idx], loc, uvm)
            for l, (dx, dy) in zip(f.loops, ((-half, -half), (half, -half), (0.0, half))):
                l[uv2].uv = (min(max(c.x + dx, 0.0), 1.0), min(max(c.y + dy, 0.0), 1.0))
    bm.to_mesh(ob.data)
    bm.free()
    finish_mesh(ob)
    REPORT.setdefault('lod_straddling_tris', []).append(straddle)
    log('%s: atlas transferred, %d of %d triangles straddle islands' % (ob.name, straddle, len(ob.data.polygons)))
bm_lp.free()
assert [l.name for l in me.uv_layers] == ['UVMap', 'UVMask']
for o in bpy.context.view_layer.objects:
    o.select_set(False)
for o in [lp, utm] + lods + empties:
    o.select_set(True)
bpy.context.view_layer.objects.active = lp
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
REPORT['seconds'] = round(time.time() - T0, 1)
json.dump(REPORT, open(os.path.join(OUT, name + '_bake.json'), 'w'), indent=1)
log('DONE ' + json.dumps(REPORT))
