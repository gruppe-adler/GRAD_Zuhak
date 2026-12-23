"""Modular cave plan, step 3: the engine model of a bare shell, with new UVs, LOD1/LOD2 and a collider.
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_build.py -- <slotted shell fbx> <source fbx with the sockets> <out folder> <model name>
  <slotted shell fbx>  <name>_slotted.fbx from cave_shell_slots.py (or <name>_shellgen.fbx from cave_shell_gen.py)
  <source fbx>         the original room FBX: only its empties (the sockets) are used
  <out folder>         OUTSIDE the addon.   <model name>: the engine model, e.g. TT_Cave_Shell_Hall_Lake
Output: <model>.fbx (LOD0, LOD1, LOD2, UTM_<model>, the empties), shell_mask.json (the 1D mask, written to a TIFF by cave_shell_install.py), shell_build.json.
What it does, in order:
  1. The shell is reduced to about SHELL_TARGET_TRIS (Blender collapse, material borders kept) and every slot over 58,000 triangles is cut into slices that share
     the material (name_2, name_3: the XOB limit is 65,000 per slot). LOD1 and LOD2 are collapses of LOD0 (CAVE_LODS 0.30,0.17: the Hall_Lake pilot used 30 % and 17 %).
  2. New UVs on every LOD, from the geometry, with no atlas and no per-triangle chart noise:
     UV1 = box projection. The axis is chosen per VERTEX from a smoothed normal (about 0.6 m of smoothing) and a triangle takes the majority, so chart borders are
          smooth contours, not triangle noise. Scale UV_E = 1/2.2/16 per metre, as the cave earth. A different offset per chart.
     UV2 = one smooth scalar per vertex (v = 0.5): floor-ness from the smoothed normal and a low-frequency wetness noise, to be read by a 256x16 mask in
          MatPBRMulti (UVSrcGlobalMaps UV set 2): chalk, flowstone patches on walls and roof, sediment on floors, dirty junction between them.
  3. Collider UTM_<model>: the LOD0 collapsed to about SHELL_COLLIDER_TRIS in two slots (earth, ground).
"""
import json, math, os, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

E = os.environ.get
SLOTTED, SRC, OUT, MODEL = sys.argv[sys.argv.index('--') + 1:][:4]
DENSITY = float(E('SHELL_TRIS_PER_M2', '0'))       # 0 = off (fixed SHELL_TARGET_TRIS). 30 = about the Hall_Lake shell density with a margin; target = density x area, at most SHELL_TARGET_TRIS
MIN_TARGET = int(E('SHELL_MIN_TRIS', '15000'))
AREA_SHRINK = float(E('SHELL_AREA_SHRINK', '1.0'))  # full-resolution area to decimated area: measured 1.0 on Jct_Tri (971 vs 970 m2)
TARGET = int(E('SHELL_TARGET_TRIS', '90000'))       # was 200000: floor and roof relief is carried by the layer normal maps, not by triangles
POST_MAX_FACES = int(E('SHELL_DROP_SMALL_COMPONENTS', '12'))   # separate bodies of at most this many faces are the generator's leak-plug boxes (8 cm posts): 0 keeps them
PRESMOOTH = int(E('SHELL_PRESMOOTH', '10'))          # Taubin passes over the full-resolution shell before the collapse (0 = off); sockets and open borders stay fixed
PRESMOOTH_KEEP_M = float(E('SHELL_PRESMOOTH_KEEP_M', '1.8'))
LOD_RATIOS = [float(x) for x in E('CAVE_LODS', '0.30,0.17').split(',')]
SLICE_MAX = float(E('SHELL_SLICE_MAX', '58000'))      # triangles per slice of one material; 20000 keeps the three TT_Earth slots of the installed xob.meta in use (a removed slot opens a modal dialog)
SMALL_BODY_MAX = int(E('SHELL_SMALL_BODY_MAX', '5000'))     # separate bodies up to this many faces (sleeves, frames) are kept out of the collapse and the smoothing: the collapse made wedge triangles of them
SMALL_KEEP_LOD = float(E('SHELL_SMALL_KEEP_LOD', '0.4'))     # share of their triangles the small bodies keep in LOD1 / LOD2
SMALL_KEEP_COLLIDER = float(E('SHELL_SMALL_KEEP_COLLIDER', '0.5'))
COLLIDER_TRIS = int(E('SHELL_COLLIDER_TRIS', '6000'))
UV_E = 1 / 2.2 / 16
CHART_OFF = {2: (0.0, 0.0), 0: (0.37, 0.19), 1: (0.61, 0.53)}
SMOOTH_M = 0.6
ICM_MIN_N = float(E('SHELL_ICM_MIN_N', '0.5'))
ICM_ITERS = int(E('SHELL_ICM_ITERS', '12'))
ICM_LAMBDA = float(E('SHELL_ICM_LAMBDA', '1.0'))
MAX_TRI_AREA = float(E('SHELL_MAX_TRI_AREA', '0.30'))    # m2: after the LOD0 collapse every triangle larger than this is split (longest edge, repeated); 0 = off. Mean triangle at 92 tris/m2 is 0.011 m2
MAX_TRI_EDGE = float(E('SHELL_MAX_TRI_EDGE', '1.5'))      # m: ... and every triangle with an edge longer than this (slivers); 0 = off
SPLIT_SNAP = float(E('SHELL_SPLIT_SNAP', '0'))            # m: new vertices of the split are moved onto the full-resolution surface when it is closer than this (0 = stay on the old triangle plane)
REPAIR = E('SHELL_REPAIR', '1') == '1'                    # repair of the full-resolution shell before the reduction (small holes, extra faces on non-manifold edges)
REPAIR_SIDES = int(E('SHELL_REPAIR_SIDES', '40'))         # boundary loops of at most this many edges ...
REPAIR_LEN = float(E('SHELL_REPAIR_LEN', '1.2'))          # ... and at most this perimeter in m are closed (outlet rims are 5 m and more: they stay open)
T0 = time.time()
os.makedirs(OUT, exist_ok=True)


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def tri_component_sizes(me):
    """face count of the connected body each triangle belongs to (python union-find over the triangles)."""
    L = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', L)
    T = L.reshape(-1, 3)
    par = list(range(len(me.vertices)))

    def fnd(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in T.tolist():
        ra, rb, rc = fnd(a), fnd(b), fnd(c)
        if ra != rb:
            par[rb] = ra
        rc = fnd(c)
        ra = fnd(a)
        if rc != ra:
            par[rc] = ra
    root = np.array([fnd(a) for a in T[:, 0].tolist()])
    u, inv, cnt = np.unique(root, return_inverse=True, return_counts=True)
    return cnt[inv], T


def collapse(ob, mesh, ratio):
    """Blender collapse decimate on a mesh object, material borders kept."""
    ob.data = mesh
    for m_ in list(ob.modifiers):
        ob.modifiers.remove(m_)
    d_ = ob.modifiers.new('dec', 'DECIMATE')
    d_.decimate_type, d_.ratio, d_.use_collapse_triangulate = 'COLLAPSE', float(min(1.0, max(0.003, ratio))), True
    d_.delimit = {'MATERIAL'}
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=d_.name)


def decimate_protect(ob, ratio, small_keep, tag):
    """Reduce ob to about ratio * its triangles. Separate bodies of at most SMALL_BODY_MAX faces (sleeves, frames) are cut off first and put back
    after: they keep small_keep of their triangles (1.0 = untouched), the rest takes the whole reduction."""
    me_ = ob.data
    n_ = len(me_.polygons)
    sz, _t = tri_component_sizes(me_)
    small = sz <= SMALL_BODY_MAX
    nS, nM = int(small.sum()), int((~small).sum())
    if nS == 0 or nM == 0:
        collapse(ob, me_, ratio)
        return
    bm_m = bmesh.new()
    bm_m.from_mesh(me_)
    bm_m.faces.ensure_lookup_table()
    bm_s = bm_m.copy()
    bm_s.faces.ensure_lookup_table()
    bmesh.ops.delete(bm_m, geom=[bm_m.faces[i] for i in np.where(small)[0]], context='FACES')
    bmesh.ops.delete(bm_s, geom=[bm_s.faces[i] for i in np.where(~small)[0]], context='FACES')
    for b_ in (bm_m, bm_s):
        bmesh.ops.delete(b_, geom=[v for v in b_.verts if not v.link_faces], context='VERTS')
    mats_ = list(me_.materials)
    parts = []
    for b_, keep_r, nm in ((bm_m, None, 'main'), (bm_s, small_keep, 'small')):
        mm = bpy.data.meshes.new('part_' + nm)
        b_.to_mesh(mm)
        b_.free()
        for m_ in mats_:
            mm.materials.append(m_)
        parts.append((mm, keep_r))
    out = bmesh.new()
    for mm, keep_r in parts:
        r_ = (ratio * n_ - nS * small_keep) / float(nM) if keep_r is None else keep_r
        if r_ < 0.999:
            tmp = bpy.data.objects.new('tmp_dec', mm)
            bpy.context.scene.collection.objects.link(tmp)
            collapse(tmp, mm, r_)
            bpy.data.objects.remove(tmp)
        out.from_mesh(mm)
    me_.clear_geometry()
    out.to_mesh(me_)
    out.free()
    me_.update()
    log('%s: body-protected reduction %d -> %d tris (%d small-body tris kept at %.2f)' % (tag, n_, len(me_.polygons), nS, small_keep))


def drop_double_faces(bm_):
    """Deletes every face whose three corners are shared with another face (a flap of two triangles on the same vertices, as the collapse leaves it: each edge then counts two faces, so the
    open-edge count does not see it, but Blender's validation / the FBX re-import keeps only one of them and leaves a triangle-shaped hole). Returns the number of faces deleted."""
    bm_.verts.index_update()
    seen = {}
    for f_ in bm_.faces:
        seen.setdefault(tuple(sorted(v_.index for v_ in f_.verts)), []).append(f_)
    dbl = [f_ for fl_ in seen.values() if len(fl_) > 1 for f_ in fl_]
    if dbl:
        bmesh.ops.delete(bm_, geom=dbl, context='FACES')
    return len(dbl)


def edge_stats(bm_):
    """(open edges, non-manifold edges) of a bmesh."""
    return (sum(1 for e_ in bm_.edges if len(e_.link_faces) == 1), sum(1 for e_ in bm_.edges if len(e_.link_faces) > 2))


def repair_mesh(bm_, max_sides=40, max_len=1.2, stray_area=0.01, drop_extra=False, weld=1e-5):
    """Safe repair of a (full-resolution) triangle bmesh. (1) vertices closer than 0.01 mm are welded, degenerate (zero-area) faces are deleted;
    (2) only with drop_extra: on an edge with more than two faces only the two largest faces stay (the generator's boolean unions leave a few of these: 2-4 faces per defect; deleting the extra
    faces leaves tiny slits that cannot be filled, so it is off by default);
    (3) a triangle whose three edges are all open (a stray, touching the surface only at its corners) is deleted; (4) boundary loops of at most max_sides edges
    and max_len metres perimeter are closed with triangles that take the material of a neighbour. Larger loops (the open outer end of an outlet tube, 5 m and more) stay open.
    Returns a dict with the counts before and after."""
    out = dict(before=edge_stats(bm_))
    nv0 = len(bm_.verts)
    if weld > 0:
        bmesh.ops.remove_doubles(bm_, verts=bm_.verts[:], dist=weld)
    bm_.faces.ensure_lookup_table()
    degen = [f_ for f_ in bm_.faces if f_.calc_area() < 1e-10]
    if degen:
        bmesh.ops.delete(bm_, geom=degen, context='FACES')
    out['welded_vertices'] = nv0 - len(bm_.verts)
    out['degenerate_faces'] = len(degen)
    extra = set()
    for e_ in bm_.edges:
        if drop_extra and len(e_.link_faces) > 2:
            fl_ = sorted(e_.link_faces, key=lambda f_: -f_.calc_area())
            extra.update(fl_[2:])
    if extra:
        bmesh.ops.delete(bm_, geom=list(extra), context='FACES')
    out['extra_faces_deleted'] = len(extra)
    stray = [f_ for f_ in bm_.faces if f_.calc_area() < stray_area and all(len(e_.link_faces) == 1 for e_ in f_.edges)]
    if stray:
        bmesh.ops.delete(bm_, geom=stray, context='FACES')
    out['stray_faces_deleted'] = len(stray)
    bm_.verts.index_update()
    bnd = [e_ for e_ in bm_.edges if len(e_.link_faces) == 1]
    par_ = {}

    def fnd_(a_):
        while par_.setdefault(a_, a_) != a_:
            par_[a_] = par_[par_[a_]]
            a_ = par_[a_]
        return a_
    for e_ in bnd:
        ra_, rb_ = fnd_(e_.verts[0].index), fnd_(e_.verts[1].index)
        if ra_ != rb_:
            par_[rb_] = ra_
    comp = {}
    for e_ in bnd:
        comp.setdefault(fnd_(e_.verts[0].index), []).append(e_)
    small = [e_ for es_ in comp.values() if len(es_) <= max_sides and sum(x_.calc_length() for x_ in es_) <= max_len for e_ in es_]
    nfill = 0
    if small:
        res_ = bmesh.ops.holes_fill(bm_, edges=small, sides=max_sides)
        nf_ = res_['faces']
        for f_ in nf_:
            nb_ = [lf_ for e_ in f_.edges for lf_ in e_.link_faces if lf_ not in nf_]
            f_.material_index = nb_[0].material_index if nb_ else 0
        if nf_:
            bmesh.ops.triangulate(bm_, faces=nf_, quad_method='BEAUTY', ngon_method='BEAUTY')
        nfill = len(nf_)
    out['hole_fill_faces'] = nfill
    out['loops_left_open'] = len([1 for es_ in comp.values() if not (len(es_) <= max_sides and sum(x_.calc_length() for x_ in es_) <= max_len)])
    out['after'] = edge_stats(bm_)
    return out


def repair_best(bm_, max_sides=40, max_len=1.2):
    """Runs repair_mesh in four variants on copies (weld 0.01 mm yes / no, delete the extra faces of non-manifold edges yes / no), keeps the one with the fewest open + non-manifold edges and applies it to bm_
    (nothing at all if no variant beats the source: on Lake and Travertine the weld turns near-duplicate sheets into more non-manifold edges than it closes). Returns the table and the choice."""
    base_ = edge_stats(bm_)
    best_ = (sum(base_), None, 'none')
    table = {'none': base_}
    for nm_, kw_ in (('fill only', dict(weld=0, drop_extra=False)), ('weld + fill', dict(weld=1e-5, drop_extra=False)), ('extras + fill', dict(weld=0, drop_extra=True)), ('weld + extras + fill', dict(weld=1e-5, drop_extra=True))):
        c_ = bm_.copy()
        r_ = repair_mesh(c_, max_sides, max_len, **kw_)
        c_.free()
        table[nm_] = r_['after']
        if sum(r_['after']) < best_[0]:
            best_ = (sum(r_['after']), kw_, nm_)
    out_ = dict(table=table, chosen=best_[2])
    if best_[1] is not None:
        out_['result'] = repair_mesh(bm_, max_sides, max_len, **best_[1])
    return out_


def split_big(me_, max_area, max_edge, snap_tree=None, snap_max=0.0, tag=''):
    """Splits triangles with an area above max_area or an edge above max_edge (0 = that limit is off) at the midpoint of their longest edge, repeated up to 10 times.
    The collapse (quadric) leaves 1-3 m2 triangles where the surface is flat or a smooth tube; the first-person view shows them as hard flat facets. The new vertices stay on the old
    plane (snap_max 0) or move onto snap_tree (the full-resolution surface) when it is closer than snap_max. Material index is inherited. Returns (triangles added, passes, largest area after)."""
    if max_area <= 0 and max_edge <= 0:
        return 0, 0, 0.0
    bm_ = bmesh.new()
    bm_.from_mesh(me_)
    n0 = len(bm_.faces)
    passes = 0
    for passes in range(1, 11):
        cuts = set()
        for f_ in bm_.faces:
            ls_ = [(e_.calc_length(), e_) for e_ in f_.edges]
            lmax, emax = max(ls_, key=lambda t_: t_[0])
            if (max_area > 0 and f_.calc_area() > max_area) or (max_edge > 0 and lmax > max_edge):
                cuts.add(emax)
        if not cuts:
            passes -= 1
            break
        old_v = set(bm_.verts)
        res_ = bmesh.ops.subdivide_edges(bm_, edges=list(cuts), cuts=1, use_grid_fill=True)
        quads = [f_ for f_ in bm_.faces if len(f_.verts) != 3]
        if quads:
            bmesh.ops.triangulate(bm_, faces=quads, quad_method='BEAUTY', ngon_method='BEAUTY')
        if snap_tree is not None and snap_max > 0:
            for v_ in bm_.verts:
                if v_ not in old_v:
                    loc_, nrm_, idx_, dist_ = snap_tree.find_nearest(v_.co)
                    if loc_ is not None and dist_ <= snap_max:
                        v_.co = loc_
    mx = max((f_.calc_area() for f_ in bm_.faces), default=0.0)
    added = len(bm_.faces) - n0
    bm_.to_mesh(me_)
    bm_.free()
    me_.update()
    log('%s: split_big: %d triangles added in %d passes (area limit %.2f m2, edge limit %.2f m), largest triangle now %.2f m2' % (tag, added, passes, max_area, max_edge, mx))
    return added, passes, mx


# ------------------------------------------------------------------ import: sockets from the source, the shell from the slotted file
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
for o in list(bpy.data.objects):
    if o.type != 'EMPTY':
        bpy.data.objects.remove(o)
for m_ in list(bpy.data.materials):
    bpy.data.materials.remove(m_)
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=SLOTTED)
new = [o for o in bpy.data.objects if o not in before]
lod0 = next(o for o in new if o.type == 'MESH')
for o in new:
    if o is not lod0:
        bpy.data.objects.remove(o)
import re
for m_ in lod0.data.materials:
    if m_ and re.search(r'\.\d{3}$', m_.name):
        m_.name = re.sub(r'\.\d{3}$', '', m_.name)
MATS = [m_ for m_ in lod0.data.materials]
log('imported %d tris, slots %s, %d empties' % (len(lod0.data.polygons), [m.name for m in MATS], len(empties)))
bm = bmesh.new()
bm.from_mesh(lod0.data)
nng = sum(1 for f in bm.faces if len(f.verts) > 3)
if POST_MAX_FACES > 0:
    bm.verts.ensure_lookup_table()
    par_ = list(range(len(bm.verts)))

    def fnd(a):
        while par_[a] != a:
            par_[a] = par_[par_[a]]
            a = par_[a]
        return a
    for e_ in bm.edges:
        a_, b_ = fnd(e_.verts[0].index), fnd(e_.verts[1].index)
        if a_ != b_:
            par_[a_] = b_
    cf_ = {}
    for f_ in bm.faces:
        cf_.setdefault(fnd(f_.verts[0].index), []).append(f_)
    drop_ = [f_ for fl_ in cf_.values() if len(fl_) <= POST_MAX_FACES for f_ in fl_]
    n_comp_dropped = sum(1 for fl_ in cf_.values() if len(fl_) <= POST_MAX_FACES)
    bmesh.ops.delete(bm, geom=drop_, context='FACES')
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v_ for v_ in bm.verts if not v_.link_faces], context='VERTS')
    log('dropped %d small separate bodies (%d faces)' % (n_comp_dropped, len(drop_)))
else:
    n_comp_dropped = 0
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
REP = None
if REPAIR:
    REP = repair_best(bm, REPAIR_SIDES, REPAIR_LEN)
    log('repair (full resolution): %s' % REP)
bm.to_mesh(lod0.data)
bm.free()
full_tris = len(lod0.data.polygons)
R = dict(model=MODEL, slotted_source=os.path.basename(SLOTTED), full_tris=full_tris, non_triangle_faces_triangulated=nng, small_bodies_dropped=n_comp_dropped)
R['repair'] = REP

# the full shell as a reference for the distance of the reduced one
full_me = lod0.data.copy()
fv = np.empty(len(full_me.vertices) * 3)
full_me.vertices.foreach_get('co', fv)
fv = fv.reshape(-1, 3)
full_me.calc_loop_triangles()
ft = np.empty(len(full_me.loop_triangles) * 3, np.int64)
full_me.loop_triangles.foreach_get('vertices', ft)
full_tree = BVHTree.FromPolygons([Vector(v) for v in fv], [tuple(int(i) for i in t) for t in ft.reshape(-1, 3)])

# ------------------------------------------------------------------ low-pass the micro-relief (Taubin), so the collapse spends triangles on real shape
smooth_info = {}
if PRESMOOTH > 0:
    me0 = lod0.data
    Vs = np.empty(len(me0.vertices) * 3)
    me0.vertices.foreach_get('co', Vs)
    Vs = Vs.reshape(-1, 3)
    Es = np.empty(len(me0.edges) * 2, np.int64)
    me0.edges.foreach_get('vertices', Es)
    Es = Es.reshape(-1, 2)
    Ls = np.empty(len(me0.loops), np.int64)
    me0.loops.foreach_get('vertex_index', Ls)
    Ts = Ls.reshape(-1, 3)
    ek_ = np.sort(np.concatenate([Ts[:, [0, 1]], Ts[:, [1, 2]], Ts[:, [2, 0]]]), axis=1)
    key_ = ek_[:, 0] * len(Vs) + ek_[:, 1]
    uq_, ct_ = np.unique(key_, return_counts=True)
    bd_ = uq_[ct_ == 1]
    keep = np.zeros(len(Vs), bool)
    keep[bd_ // len(Vs)] = True
    keep[bd_ % len(Vs)] = True
    for em_ in empties:
        keep |= np.linalg.norm(Vs - np.array(em_.matrix_world.translation), axis=1) < PRESMOOTH_KEEP_M
    szs, _t = tri_component_sizes(me0)
    keep[np.unique(Ts[szs <= SMALL_BODY_MAX])] = True
    ea_ = np.concatenate([Es[:, 0], Es[:, 1]])
    eb_ = np.concatenate([Es[:, 1], Es[:, 0]])
    dg_ = np.maximum(np.bincount(ea_, minlength=len(Vs)), 1).astype(float)
    mv_ = ~keep
    for it_ in range(PRESMOOTH):
        for lam_ in (0.5, -0.53):
            acc_ = np.zeros_like(Vs)
            for ax_ in range(3):
                acc_[:, ax_] = np.bincount(ea_, weights=Vs[eb_, ax_], minlength=len(Vs))
            Vs[mv_] += lam_ * (acc_ / dg_[:, None] - Vs)[mv_]
    me0.vertices.foreach_set('co', Vs.reshape(-1))
    me0.update()
    smooth_info = dict(passes=PRESMOOTH, fixed_vertices=int(keep.sum()), of=len(Vs))
    log('presmooth %s' % smooth_info)

# ------------------------------------------------------------------ LOD0: collapse, then slices under 58,000
if DENSITY > 0:
    # triangle budget from the surface area (the Hall_Lake shell the user accepted is 24 triangles per m2 of its decimated area; 90,000 on a 16 x 14 m room would be 93)
    area_full = sum(p_.area for p_ in lod0.data.polygons)
    TARGET = int(min(TARGET, max(MIN_TARGET, DENSITY * area_full * AREA_SHRINK)))
    log('density target: area %.0f m2 -> %d triangles' % (area_full, TARGET))
R['target_tris'] = TARGET
ratio = min(1.0, TARGET / float(full_tris))
decimate_protect(lod0, ratio, 1.0, 'LOD0')
R['split_big'] = dict(zip(('triangles_added', 'passes', 'largest_area_m2'), split_big(lod0.data, MAX_TRI_AREA, MAX_TRI_EDGE, full_tree, SPLIT_SNAP, 'LOD0')))
me = lod0.data
mi = np.zeros(len(me.polygons), np.int32)
me.polygons.foreach_get('material_index', mi)
cen = np.zeros(len(me.polygons) * 3)
me.polygons.foreach_get('center', cen)
cen = cen.reshape(-1, 3)
split = {}
for slot in range(len(MATS)):
    idx = np.where(mi == slot)[0]
    k = int(math.ceil(len(idx) / (SLICE_MAX if MATS[slot].name == 'TT_Earth' else 58000.0)))
    if k > 1:
        order = idx[np.argsort(cen[idx, 0])]
        for c, ch in enumerate(np.array_split(order, k)[1:], start=2):
            m2 = MATS[slot].copy()
            m2.name = '%s_%d' % (MATS[slot].name, c)
            me.materials.append(m2)
            mi[ch] = len(me.materials) - 1
        split[MATS[slot].name] = k
me.polygons.foreach_set('material_index', mi)
me.update()
ALLMATS = [m_ for m_ in me.materials]
dv = np.array([full_tree.find_nearest(v.co)[3] for v in me.vertices])
R['lod0_reduction'] = dict(presmooth=smooth_info, ratio=round(ratio, 3), split_into_slices=split,
                           vertex_to_full_surface_m=dict(mean=round(float(dv.mean()), 4), p99=round(float(np.percentile(dv, 99)), 4), max=round(float(dv.max()), 3)))
log('LOD0 %d tris, slots %s' % (len(me.polygons), np.bincount(mi, minlength=len(ALLMATS)).tolist()))


# ------------------------------------------------------------------ UVs
def hashn(ix, iy, iz):
    h = np.sin(ix * 127.1 + iy * 311.7 + iz * 74.7) * 43758.5453
    return h - np.floor(h)


def vnoise(P):
    i = np.floor(P)
    f = P - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * hashn(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return out


def uv_pass(me, tag):
    nv = len(me.vertices)
    V = np.empty(nv * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    assert all(len(p.vertices) == 3 for p in me.polygons)
    Lv = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', Lv)
    T = Lv.reshape(-1, 3)
    ls = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get('loop_start', ls)
    assert (ls == np.arange(len(ls)) * 3).all(), 'loops are not contiguous per triangle'
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(fn, axis=1)
    fnn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    vn = np.zeros_like(V)
    for k in range(3):
        for ax in range(3):
            vn[:, ax] += np.bincount(T[:, k], weights=fn[:, ax], minlength=nv)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    ed = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    ed = np.concatenate([ed, ed[:, ::-1]])
    elen = np.linalg.norm(V[ed[:, 0]] - V[ed[:, 1]], axis=1)
    mean_edge = float(elen.mean())
    it = int(np.clip(round(SMOOTH_M / max(mean_edge, 1e-3)), 1, 8))
    deg = np.bincount(ed[:, 0], minlength=nv).astype(float)
    S = vn.copy()
    for _ in range(it):
        acc = np.zeros_like(S)
        for ax in range(3):
            acc[:, ax] = np.bincount(ed[:, 0], weights=S[ed[:, 1], ax], minlength=nv)
        S = S + acc / np.maximum(deg, 1)[:, None]
        S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-12)
    vax = np.argmax(np.abs(S), axis=1)
    ax3 = vax[T]
    tax = np.where((ax3[:, 0] == ax3[:, 1]) | (ax3[:, 0] == ax3[:, 2]), ax3[:, 0], np.where(ax3[:, 1] == ax3[:, 2], ax3[:, 1], np.argmax(np.abs(fnn), axis=1)))
    mixed = int(((ax3[:, 0] != ax3[:, 1]) | (ax3[:, 1] != ax3[:, 2])).sum())
    # chart relaxation: every triangle may only take an axis whose stretch is <= 1 / ICM_MIN_N (face dominant axis always qualifies: |n.a| >= 0.577);
    # among those, prefer the axis most neighbours use, so the borders become smooth contours instead of noise
    nT = len(T)
    ekk = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    kq = ekk[:, 0].astype(np.int64) * nv + ekk[:, 1]
    tq = np.concatenate([np.arange(nT)] * 3)
    oq = np.argsort(kq, kind='stable')
    ksq, tsq = kq[oq], tq[oq]
    pair = ksq[1:] == ksq[:-1]
    pa, pb = tsq[:-1][pair], tsq[1:][pair]
    allowed = np.abs(fnn) >= ICM_MIN_N
    allowed[np.arange(nT), np.argmax(np.abs(fnn), axis=1)] = True
    tax = np.where(allowed[np.arange(nT), tax], tax, np.argmax(np.abs(fnn), axis=1))
    for itr in range(ICM_ITERS):
        cnt = np.zeros((nT, 3))
        for ax_ in range(3):
            m_ = (tax[pb] == ax_).astype(float)
            cnt[:, ax_] += np.bincount(pa, weights=m_, minlength=nT)
            m_ = (tax[pa] == ax_).astype(float)
            cnt[:, ax_] += np.bincount(pb, weights=m_, minlength=nT)
        score = ICM_LAMBDA * cnt / 3.0 + np.abs(fnn) * 0.5 + 0.3 * (np.arange(3)[None, :] == tax[:, None])
        score[~allowed] = -1e9
        new_ = np.argmax(score, axis=1)
        par = (np.arange(nT) + itr) % 2 == 0
        tax = np.where(par, new_, tax)
    uv = np.zeros((len(T), 3, 2))
    for k in range(3):
        P = V[T[:, k]]
        for axis, (ca, cb) in ((2, (0, 1)), (0, (1, 2)), (1, (0, 2))):
            sel = tax == axis
            uv[sel, k, 0] = P[sel, ca] * UV_E + CHART_OFF[axis][0]
            uv[sel, k, 1] = P[sel, cb] * UV_E + CHART_OFF[axis][1]
    # stretch: UV area is the projected area, so the texture is stretched by 1 / |n . axis| (area)
    nax = np.abs(fnn[np.arange(len(T)), tax])
    stretch = 1.0 / np.maximum(nax, 1e-3)
    w = area / area.sum()
    order = np.argsort(stretch)
    cw = np.cumsum(w[order])
    pq = lambda q: float(stretch[order][np.searchsorted(cw, q)])
    # seams: interior edges whose two triangles are in different charts
    ek = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    tri_of = np.concatenate([np.arange(len(T))] * 3)
    key = ek[:, 0] * nv + ek[:, 1]
    o = np.argsort(key)
    ks, ts = key[o], tri_of[o]
    same = ks[1:] == ks[:-1]
    t1, t2 = ts[:-1][same], ts[1:][same]
    kk = ks[:-1][same]
    seam = tax[t1] != tax[t2]
    sa, sb = kk[seam] // nv, kk[seam] % nv
    seam_len = float(np.linalg.norm(V[sa] - V[sb], axis=1).sum())
    boundary = int(((np.diff(np.concatenate([[-1], ks])) != 0) & (np.concatenate([ks[1:] != ks[:-1], [True]]))).sum())
    # UV2: one smooth scalar per vertex
    floor_w = sstep(0.30, 0.75, S[:, 2])
    wet = 0.6 * vnoise(V / 1.7) + 0.4 * vnoise(V / 0.55 + 31.7)
    wet = sstep(0.25, 0.75, wet)
    u_wall = 0.28 + 0.40 * wet
    u_floor = 0.90 + 0.06 * wet
    u = (1 - floor_w) * u_wall + floor_w * u_floor
    u = np.clip(u, 0.01, 0.99)
    du = np.abs(u[ed[:, 0]] - u[ed[:, 1]]) / np.maximum(elen, 1e-4)        # per metre
    for nm in [l.name for l in me.uv_layers]:
        me.uv_layers.remove(me.uv_layers[nm])
    l1 = me.uv_layers.new(name='UVMap')
    l1.data.foreach_set('uv', uv.reshape(-1).astype(np.float32))
    l2 = me.uv_layers.new(name='UVMask')
    uv2 = np.stack([u[Lv], np.full(len(Lv), 0.5)], 1)
    l2.data.foreach_set('uv', uv2.reshape(-1).astype(np.float32))
    me.update()
    st = dict(tris=len(T), mean_edge_m=round(mean_edge, 3), smoothing_iterations=it, chart_share={'z(x,y)': round(float((tax == 2).mean()), 3), 'x(y,z)': round(float((tax == 0).mean()), 3), 'y(x,z)': round(float((tax == 1).mean()), 3)},
              triangles_with_mixed_vertex_axes=mixed, area_stretch_p50=round(pq(0.5), 3), area_stretch_p90=round(pq(0.9), 3), area_stretch_p99=round(pq(0.99), 3), area_stretch_max=round(float(stretch.max()), 3),
              area_share_stretch_over_1p5=round(float(w[stretch > 1.5].sum()), 4), area_share_stretch_over_2=round(float(w[stretch > 2.0].sum()), 4),
              seam_edge_length_m=round(seam_len, 1), seam_edge_length_per_m2=round(seam_len / float(area.sum()), 3), open_boundary_edges=boundary,
              mask_u_range=[round(float(u.min()), 3), round(float(u.max()), 3)], mask_u_change_per_m_p50=round(float(np.percentile(du, 50)), 3), mask_u_change_per_m_p99=round(float(np.percentile(du, 99)), 3),
              mask_u_change_per_m_max=round(float(du.max()), 3), floor_share=round(float((floor_w > 0.5).mean()), 3))
    log('UV %s: %s' % (tag, st))
    return st


R['uv'] = {}
R['uv']['LOD0'] = uv_pass(me, 'LOD0')
lod0.name = MODEL + '_LOD0'
objs = [lod0]
R['tris'] = {'LOD0': len(me.polygons)}
R['slot_tris'] = {'LOD0': {m_.name: int(c) for m_, c in zip(ALLMATS, np.bincount(np.array([p.material_index for p in me.polygons]), minlength=len(ALLMATS)))}}

# ------------------------------------------------------------------ LOD1, LOD2
for li, r_ in enumerate(LOD_RATIOS, start=1):
    ob = lod0.copy()
    ob.data = lod0.data.copy()
    ob.name = '%s_LOD%d' % (MODEL, li)
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.clear()
    decimate_protect(ob, r_, SMALL_KEEP_LOD, 'LOD%d' % li)
    R['uv']['LOD%d' % li] = uv_pass(ob.data, 'LOD%d' % li)
    cnt = np.bincount(np.array([p.material_index for p in ob.data.polygons]), minlength=len(ALLMATS))
    R['tris']['LOD%d' % li] = int(cnt.sum())
    R['slot_tris']['LOD%d' % li] = {m_.name: int(c) for m_, c in zip(ALLMATS, cnt)}
    objs.append(ob)
    log('LOD%d %d tris %s' % (li, cnt.sum(), cnt.tolist()))
R['slot_limit_65000_ok'] = bool(all(max(v.values()) < 65000 for v in R['slot_tris'].values()))
R['lod_ratios_of_lod0'] = {k: round(v / R['tris']['LOD0'], 3) for k, v in R['tris'].items()}

# ------------------------------------------------------------------ collider: two slots (earth, ground)
col = lod0.copy()
col.data = lod0.data.copy()
col.name = 'UTM_' + MODEL
bpy.context.scene.collection.objects.link(col)
cm = col.data
for nm in [l.name for l in cm.uv_layers]:
    cm.uv_layers.remove(cm.uv_layers[nm])
names = [m_.name for m_ in ALLMATS]
mi_c = np.array([p.material_index for p in cm.polygons])
remap = np.array([1 if n_.startswith('TT_Ground') or n_.startswith('TT_Wood') else 0 for n_ in names])
mi_c = remap[mi_c]
cm.polygons.foreach_set('material_index', mi_c.astype(np.int32))
cm.materials.clear()
e_ = next(m_ for m_ in ALLMATS if m_.name == 'TT_Earth')
g_ = next(m_ for m_ in ALLMATS if m_.name == 'TT_Ground')
cm.materials.append(e_)
cm.materials.append(g_)
decimate_protect(col, min(1.0, COLLIDER_TRIS / float(len(cm.polygons))), SMALL_KEEP_COLLIDER, 'collider')
cdv = np.array([full_tree.find_nearest(v.co)[3] for v in col.data.vertices])
R['collider'] = dict(tris=len(col.data.polygons), slots=['TT_Earth', 'TT_Ground'], vertex_to_full_surface_m=dict(mean=round(float(cdv.mean()), 3), p99=round(float(np.percentile(cdv, 99)), 3), max=round(float(cdv.max()), 3)))
log('collider %s' % R['collider'])

# ------------------------------------------------------------------ mask (256 x 16, one row repeated): u = 0 .. 1
Rr, Gg, Bb = np.zeros(256), np.zeros(256), np.zeros(256)
uu = np.linspace(0, 1, 256)
Rr = 0.88 * sstep(0.30, 0.50, uu) * (1 - sstep(0.68, 0.80, uu))
Gg = 0.10 * sstep(0.30, 0.50, uu) * (1 - sstep(0.68, 0.80, uu))
Bb = 0.90 * sstep(0.86, 1.00, uu)
rgb = np.stack([np.round(Rr * 255), np.round(Gg * 255), np.round(Bb * 255)], 1).astype(np.uint8)
json.dump({'path': 'TT_Shell_MASK.tif', 'shape': [16, 256, 3], 'rgb': rgb.tolist()}, open(os.path.join(OUT, 'shell_mask.json'), 'w'))

# ------------------------------------------------------------------ vertex colour: the generator's 'Col' tags the TT_Ground slot with (0,1,1) (W2_v5 finish_surface, GROUND_COL); the cave
# material (MatPBRMulti) multiplies it into the albedo and the ground faces (43 % of the Bubble shell, the outer top skin too) came out glossy cyan in the engine
# (engine test 1, 2026-12-20). Links and plugs carry no colour attribute. SHELL_KEEP_COL=1 keeps the attribute as it was.
if E('SHELL_KEEP_COL', '0') != '1':
    for o_ in objs + [col]:
        me_ = o_.data
        for ca_ in [c_.name for c_ in me_.color_attributes]:
            me_.color_attributes.remove(me_.color_attributes[ca_])
    log('vertex colour attributes removed (SHELL_KEEP_COL=1 keeps them)')

# ------------------------------------------------------------------ export
bpy.ops.object.select_all(action='DESELECT')
for o in objs + [col] + empties:
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, MODEL + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
R['slots_in_fbx'] = names
R['empties'] = [o.name for o in empties]
json.dump(R, open(os.path.join(OUT, 'shell_build.json'), 'w'), indent=1)
log('fbx written')

# ------------------------------------------------------------------ check renders: UV1 checker (chart borders and stretch) from inside the room
try:
    img = bpy.data.images.new('chk', 2048, 2048, alpha=False)
    img.generated_type = 'COLOR_GRID'
    for m_ in ALLMATS:
        m_.use_nodes = True
        nt = m_.node_tree
        for nd in list(nt.nodes):
            nt.nodes.remove(nd)
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = img
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        out_ = nt.nodes.new('ShaderNodeOutputMaterial')
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        nt.links.new(bsdf.outputs['BSDF'], out_.inputs['Surface'])
        nt.nodes.active = tex
        m_.use_backface_culling = True
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    sh = sc.display.shading
    sh.light, sh.color_type = 'FLAT', 'TEXTURE'
    sh.show_backface_culling = True
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    for o in objs[1:] + [col]:
        o.hide_render = True
    sk = empties[0].matrix_world.translation
    cam.location = Vector((sk.x, sk.y, 1.6)) + Vector((0, 1.5, 0)) * (1 if sk.y < 0 else -1)
    tgt = Vector((0, 0, 3.0))
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 20
    cam.data.clip_start = 0.05
    sc.render.filepath = os.path.join(OUT, 'shell_uv1_checker.png')
    bpy.ops.render.render(write_still=True)
    log('checker render written')
    # first-person close-ups (about 0.45 m from a wall, 0.45 m above the floor looking down) with the same checker: texel density, stretch and chart borders
    base = Vector((sk.x, sk.y, 1.2)) + Vector((0, 3.0, 0)) * (1 if sk.y < 0 else -1)
    wall = None
    for dvec in (Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))):
        hit = full_tree.ray_cast(base, dvec, 12.0)
        if hit[0] is not None and (wall is None or hit[3] < wall[3]):
            wall = (hit[0], dvec, hit[1], hit[3])
    if wall is not None:
        cam.location = wall[0] - wall[1] * 0.45
        cam.rotation_euler = ((cam.location + wall[1]) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = 24
        sc.render.resolution_x, sc.render.resolution_y = 1200, 800
        sc.render.filepath = os.path.join(OUT, 'shell_closeup_wall.png')
        bpy.ops.render.render(write_still=True)
        log('close-up wall render, wall at %.2f m from the start point' % wall[3])
    hit = full_tree.ray_cast(base, Vector((0, 0, -1)), 12.0)
    if hit[0] is not None:
        cam.location = hit[0] + Vector((0, 0, 0.45))
        cam.rotation_euler = (Vector((0, 0.35, -1))).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(OUT, 'shell_closeup_floor.png')
        bpy.ops.render.render(write_still=True)
        log('close-up floor render')
except Exception as ex:
    log('render failed: %r' % ex)
log('DONE')
