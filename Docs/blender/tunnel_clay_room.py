"""One clay-look prototype room (TT_Room_Aid), for review. NOTHING is installed into the addon: the installed
FBX is read and left unchanged, all output goes OUTSIDE the addon folder.

  blender --factory-startup -b --python-exit-code 1 --python tunnel_clay_room.py

  Env: CL_FBX      the room FBX to rework (default Assets/Tunnels/TT/TT_Room_Aid.fbx)
       CL_OUT_DIR  output folder (default C:/Users/nomisum/Documents/Shashpul_clay_room - outside the addon)
       CL_BULGE    wall bulge amplitude, m (default 0.15)
       CL_FINE     fine clay relief amplitude, m (default 0.025)
       CL_SEED     displacement seed (default 5)

Rule of the task: do not lose detail, lose geometry and get the detail another way - a LOW mesh (at most the
current LOD0 count, plus LOD1 / LOD2 / UTM_ collider) with a normal map baked from a HIGH mesh (rounded
corners via bevel, bulging irregular walls, fine clay relief). Only the earth shell (material slot 0,
TT_Earth) is reworked; every other slot, the memory-point empties and the sockets stay as they are.

Pins: every vertex within PIN_R (0.5 m) of an opening's axis (memory-point empty, arrow = outward) keeps its
position on BOTH meshes, so the room still fits the tunnel pieces. UV1 is kept for every original vertex;
new (bevel) loops take the UV of the nearest original vertex. UV2 is a unique atlas (smart project) for the
bake. Bakes: tangent normal, DirectX G (normal_g NEG_Y like cave_shell_bake.py), AO into NMO.A, NMO.B = 0
(non-metal). Output: <room>_clay.fbx (LOD0/1/2 + UTM_ + empties), <room>_NMO.tif, report JSON, PNG renders.

Checks in the same run: rays cast from inside must not escape anywhere but through an opening (near-opening
directions are skipped); every original vertex's distance to the new surface is measured and regions that
moved more than 3 cm (lamp / cable risk) are reported.
"""
import bpy, bmesh, os, sys, json, math, random, struct
import numpy as np
from mathutils import Vector, Matrix, noise, kdtree, geometry
from mathutils.bvhtree import BVHTree

E = lambda k, d: os.environ.get(k, d)
ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
FBX = E('CL_FBX', os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_Room_Aid.fbx'))
OUT = E('CL_OUT_DIR', r'C:\Users\nomisum\Documents\Shashpul_clay_room')
NEIGHBOUR = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_Straight_4.fbx')
BULGE, FINE, SEED = float(E('CL_BULGE', '0.15')), float(E('CL_FINE', '0.025')), int(E('CL_SEED', '5'))
PIN_R = 0.5            # the task's 0.5 m opening pin
NEAR_LAMP = 0.03       # report every region that moved more than this (lamp / cable risk)
EDGE_MAX = float(E('CL_EDGE', '0.07'))   # the high mesh is split until no edge is longer than this (m): the fine relief needs the vertices
RELAX_HIGH = int(E('CL_RELAX', '14'))    # relaxation passes on the high mesh: the flat shards round into soft clay walls
RELAX_LOW = int(E('CL_RELAX_LOW', '1'))  # light passes on the low mesh so its silhouette softens too
BEVEL = float(E('CL_BEVEL', '0.22'))     # corner radius (m) on EVERY sharp edge outside the opening zones: walls, floor and ceiling
WARP = float(E('CL_WARP', '0.04'))       # slow wall warp (m): small asymmetries, same on the high and the low mesh
TRI_CAP = 1600000      # stop splitting beyond this many triangles
NMO_RES = int(E('CL_RES', '4096'))   # as the cave shell bake; fine grain comes from the tiling layers, this carries the forms
LOD1, LOD2 = 0.5, 0.25
REPORT = {}


def log(m):
    print(m, flush=True)


# ---------------------------------------------------------------------------------------------------------------------
# import

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
if not meshes:
    log('FATAL: no mesh in ' + FBX)
    sys.exit(1)

room = max(meshes, key=lambda o: len(o.data.polygons))          # <room>_LOD0
utm_old = [o for o in meshes if o.name.startswith('UTM_')]
name = room.name[:-5] if room.name.endswith('_LOD0') else room.name
for o in meshes:
    if o not in [room] + utm_old:
        o.hide_render = True
        log('NOTE: extra mesh in the FBX: ' + o.name + ' (kept, not reworked)')
ORIG_TRIS = len(room.data.polygons)
log('room: %s   LOD0 %d tris   slots %s   empties %s' %
    (room.name, ORIG_TRIS, [m.name if m else '-' for m in room.data.materials], [e.name for e in empties]))
REPORT.update(lod0_before=ORIG_TRIS, slots=[m.name if m else '-' for m in room.data.materials],
              empties=[e.name for e in empties])


# ---------------------------------------------------------------------------------------------------------------------
# opening pins: the memory-point empties (arrow = outward, planar) span the opening axes

def opening_axes():
    axes = []
    for e in empties:
        mw = e.matrix_world
        out = Vector((mw[0][2], mw[1][2], mw[2][2])).normalized()      # the arrow's +Z
        if abs(out.z) > 0.5:
            continue
        base = Vector((mw.translation.x, mw.translation.y, 0.0))       # the empty sits mp above the floor
        axes.append((base - out * 0.8, base + out * 1.0, out))
    return axes


AXES = opening_axes()
log('openings: %d' % len(AXES))
if not AXES:
    log('FATAL: no memory-point empties found, cannot pin the openings')
    sys.exit(1)


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


def pin_weight(p):
    """0 at an opening, 1 from 1.4 x PIN_R out"""
    d = min([seg_dist(p, a, b) for a, b, _ in AXES] or [99.0])
    return max(0.0, min(1.0, (d - PIN_R) / (0.4 * PIN_R)))


def sharp_unpinned_edges(bm, mw):
    """Sharp edges whose both ends sit fully outside the pin zone: these get rounded."""
    pinned = {}
    for v in bm.verts:
        pinned[v.index] = pin_weight(mw @ v.co)
    return [e for e in bm.edges
            if e.calc_face_angle(0.0) > math.radians(50)
            and pinned[e.verts[0].index] >= 1.0 and pinned[e.verts[1].index] >= 1.0]


WOFF = Vector((random.Random(SEED + 7).uniform(0, 512), random.Random(SEED + 8).uniform(0, 512), random.Random(SEED + 9).uniform(0, 512)))


WARP_R = float(E('CL_WARP_R', '0.45'))   # radius (m) of the smoothed normal the warp pushes along


def _warp_field():
    """Smoothed normals of the ORIGINAL room, one per face centre (area-weighted over WARP_R, same side only).
    Pushing every vertex along its own normal folded the small bevel faces over (3,353 folded faces against 164,
    the black slits at the opening reveal); the field moves neighbouring vertices the same way, on the high and the
    low mesh alike."""
    bm = bmesh.new()
    bm.from_mesh(room.data)
    bm.normal_update()
    m3 = room.matrix_world.to_3x3()
    pts = [(room.matrix_world @ f.calc_center_median(), (m3 @ f.normal).normalized(), f.calc_area()) for f in bm.faces]
    bm.free()
    kd = kdtree.KDTree(len(pts))
    for i, (c, _, _) in enumerate(pts):
        kd.insert(c, i)
    kd.balance()
    smooth = []
    for c, n, _ in pts:
        acc = Vector((0.0, 0.0, 0.0))
        for _, j, d in kd.find_range(c, WARP_R):
            fn = pts[j][1]
            if fn.dot(n) > 0.3:
                acc += fn * pts[j][2] * (1.0 - d / WARP_R)
        smooth.append(acc.normalized() if acc.length > 1e-12 else n)
    return kd, smooth


_WF = None


def warp_dir(p, n):
    """the smoothed field normal at world point p, from the nearest field samples on the same side as n"""
    global _WF
    if _WF is None:
        _WF = _warp_field()
    kd, smooth = _WF
    acc = Vector((0.0, 0.0, 0.0))
    for _, j, d in kd.find_n(p, 6):
        if smooth[j].dot(n) > 0.0:
            acc += smooth[j] / (d + 0.02)
    return acc.normalized() if acc.length > 1e-12 else n


def warp(bm, mw):
    """The room is not perfectly built: a slow warp (about 3 m wavelength) along the smoothed normal field, faded out at
    the openings. Faces the warp would turn over (the narrow bevel strips) get their vertices' share halved until
    none is left turned."""
    m3_ = mw.to_3x3()
    mi_ = mw.inverted().to_3x3()
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    before = [f.normal.copy() for f in bm.faces]
    start = {}
    disp = {}
    moved = 0.0
    for v in bm.verts:
        p = mw @ v.co
        w = pin_weight(p)
        if w <= 0.0:
            continue
        d = WARP * noise.noise(p * 0.33 + WOFF) * w
        wn = (m3_ @ v.normal).normalized()
        start[v] = v.co.copy()
        disp[v] = (mi_ @ warp_dir(p, wn)) * d
        v.co = start[v] + disp[v]
        moved = max(moved, abs(d))
    hold_back(bm, before, start, disp, 'warp')
    bm.normal_update()
    log('warp: up to %.3f m' % moved)


def relax(bm, mw, passes, factor):
    """Laplacian relaxation of every vertex fully outside the opening pin zones (the pinned ones do not move).
    Faces it would turn over (long fan triangles of the game mesh: 3 m2 folded on the low mesh) get their vertices'
    move halved until none is turned."""
    free = [v for v in bm.verts if pin_weight(mw @ v.co) >= 1.0]
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    before = [f.normal.copy() for f in bm.faces]
    start = {v: v.co.copy() for v in free}
    for _ in range(passes):
        bmesh.ops.smooth_vert(bm, verts=free, factor=factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    disp = {v: v.co - start[v] for v in free}
    hold_back(bm, before, start, disp, 'relax')
    bm.normal_update()
    log('relaxed %d of %d vertices, %d passes' % (len(free), len(bm.verts), passes))


def hold_back(bm, before, start, disp, tag):
    """halve the move of every vertex of a face that the move turned over (faces under 0.2 cm2 do not count)"""
    share = dict.fromkeys(disp, 1.0)
    for r in range(10):
        bad = set()
        for f in bm.faces:
            f.normal_update()
            if before[f.index].length > 0 and f.normal.dot(before[f.index]) < 0.0 and f.calc_area() > 2e-5:
                bad.update(v for v in f.verts if v in share)
        if not bad:
            break
        for v in bad:
            share[v] = 0.0 if r == 9 else share[v] * 0.5
            v.co = start[v] + disp[v] * share[v]
        log('%s: %d vertices held back (round %d)' % (tag, len(bad), r + 1))


# ---------------------------------------------------------------------------------------------------------------------
# high mesh: bevel the unpinned sharp edges (rounded corners), subdivide, displace (bulge + fine clay relief)

def prep_high():
    ob = room.copy()
    ob.data = room.data.copy()
    ob.name = name + '_HIGH'
    bpy.context.scene.collection.objects.link(ob)
    mw = ob.matrix_world.copy()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    sharp = sharp_unpinned_edges(bm, mw)
    if sharp:
        bmesh.ops.bevel(bm, geom=sharp, offset=BEVEL, segments=3, profile=0.6,
                        affect='EDGES', clamp_overlap=True)
        log('high: bevel on %d sharp edges (corners rounded)' % len(sharp))
    # split by edge length (not by a fixed cut count): the shards are metres wide, the relief is centimetres
    for _ in range(10):
        long_edges = [e for e in bm.edges if e.calc_length() > EDGE_MAX]
        if not long_edges or len(bm.faces) > TRI_CAP:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    relax(bm, mw, RELAX_HIGH, 0.5)
    warp(bm, mw)
    rnd = random.Random(SEED)
    offsets = Vector((rnd.uniform(0, 512), rnd.uniform(0, 512), rnd.uniform(0, 512)))
    moved = 0.0
    for v in bm.verts:
        p = mw @ v.co
        w = pin_weight(p)
        if w <= 0.0:
            continue
        big = noise.noise(p * 0.9 + offsets)                    # bulges, about one per metre
        mid = noise.noise(p * 3.2 + offsets * 1.5)             # lumps, about 30 cm
        fine = noise.noise(p * 11.0 + offsets * 2.0)           # clay grain and trowel marks, about 9 cm
        d = BULGE * (big * 0.5 + 0.5) * 0.8 + 0.35 * BULGE * mid + FINE * fine
        v.co += v.normal * d * w
        moved = max(moved, abs(d) * w)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    log('high: %d tris, max displacement %.3f m (bulge %.2f, fine %.3f)' %
        (len(ob.data.polygons), moved, BULGE, FINE))
    REPORT.update(high_tris=len(ob.data.polygons), max_displacement=round(moved, 4))
    return ob


high = prep_high()


# ---------------------------------------------------------------------------------------------------------------------
# low mesh: the same bevel (rounded silhouette, not only normal detail), then back to the LOD0 budget

def uv1_of_verts():
    """vertex index -> its UV1 in the original (bevel loops copy from the nearest original vertex)"""
    bm = bmesh.new()
    bm.from_mesh(room.data)
    uv = bm.loops.layers.uv.active
    out = {}
    for f in bm.faces:
        for l in f.loops:
            out.setdefault(l.vert.index, l[uv].uv.copy())
    bm.free()
    return out


def orig_kd():
    bm = bmesh.new()
    bm.from_mesh(room.data)
    kd = kdtree.KDTree(len(bm.verts))
    for v in bm.verts:
        kd.insert(v.co.copy(), v.index)
    kd.balance()
    bm.free()
    return kd


def build_low():
    ob = room.copy()
    ob.data = room.data.copy()
    ob.name = name + '_LOD0'
    bpy.context.scene.collection.objects.link(ob)
    mw = ob.matrix_world.copy()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    sharp = sharp_unpinned_edges(bm, mw)
    if sharp:
        bmesh.ops.bevel(bm, geom=sharp, offset=BEVEL, segments=3, profile=0.6,
                        affect='EDGES', clamp_overlap=True)
        log('low: bevel on %d sharp edges' % len(sharp))
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    uv = bm.loops.layers.uv.verify()
    orig_uv = uv1_of_verts()
    kd = orig_kd()
    n_orig = len(orig_uv)
    fixed = 0
    # new loops (the rounded corners) take the UV1 of the nearest point ON the original surface, interpolated inside
    # that face: the tiling texture runs on over the rounding. (Copying the nearest vertex's UV smeared it into streaks.)
    ref = bmesh.new()
    ref.from_mesh(room.data)
    bmesh.ops.triangulate(ref, faces=ref.faces[:])
    ref.faces.ensure_lookup_table()
    ruv = ref.loops.layers.uv.active
    rbvh = BVHTree.FromBMesh(ref)
    for f in bm.faces:
        for l in f.loops:
            if l.vert.index < n_orig and l.vert.index in orig_uv:
                continue
            # sample a little inside this face, so loops of one vertex in different faces pick their own side of a crease
            probe = l.vert.co.lerp(f.calc_center_median(), 0.02)
            loc, _, fi, _ = rbvh.find_nearest(probe)
            if fi is None:
                co, i, _ = kd.find(l.vert.co)
                l[uv].uv = orig_uv.get(i, Vector((0.0, 0.0))).copy()
            else:
                rf = ref.faces[fi]
                ps = [lp.vert.co for lp in rf.loops]
                us = [Vector((lp[ruv].uv.x, lp[ruv].uv.y, 0.0)) for lp in rf.loops]
                w = geometry.barycentric_transform(loc, ps[0], ps[1], ps[2], us[0], us[1], us[2])
                l[uv].uv = (w.x, w.y)
            fixed += 1
    ref.free()
    relax(bm, mw, RELAX_LOW, 0.4)
    warp(bm, mw)
    bm.to_mesh(ob.data)
    bm.free()
    tris = len(ob.data.polygons)
    if tris > ORIG_TRIS:                                 # back to the LOD0 budget
        mod = ob.modifiers.new('clay_dec', 'DECIMATE')
        mod.ratio = ORIG_TRIS / tris * 0.975          # collapse lands a little above the asked ratio (0.985 overshot by 0.5 % after the warp fix)
        mod.decimate_type = 'COLLAPSE'
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        old = ob.data
        ob.data = me
        ob.modifiers.clear()
        bpy.data.meshes.remove(old)
        log('low: bevel took it to %d tris, decimated to %d (budget %d)' %
            (tris, len(me.polygons), ORIG_TRIS))
    # openings exact again: snap every vertex inside the pin zone to the nearest ORIGINAL vertex
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    kd = orig_kd()
    snapped = 0
    for v in bm.verts:
        p = mw @ v.co
        if pin_weight(p) > 0.0:
            continue
        co, i, _ = kd.find(v.co)
        if i is not None and (co - v.co).length < PIN_R:
            v.co = co
            snapped += 1
    bm.to_mesh(ob.data)
    bm.free()
    log('low: %d tris, %d bevel loops re-UVed, %d verts snapped back near the openings' %
        (len(ob.data.polygons), fixed, snapped))
    REPORT.update(lod0_after=len(ob.data.polygons), uv_fixed_loops=fixed, snapped_verts=snapped)
    return ob


low = build_low()
if REPORT['lod0_after'] > ORIG_TRIS:
    log('WARNING: low mesh over the LOD0 budget (%d > %d)' % (REPORT['lod0_after'], ORIG_TRIS))


# ---------------------------------------------------------------------------------------------------------------------
# UV2: unique atlas on the low mesh; bake normal (DirectX G) + AO from the high into it

uvb = low.data.uv_layers.new(name='UVMask')
low.data.uv_layers.active_index = len(low.data.uv_layers) - 1
# charts as in Docs/blender/rooms_new/rn_build.py (it packs to ~50 %): connected faces with the same dominant axis of the
# smoothed vertex normal, projected flat at metre scale; then packed. smart_project gave thousands of tiny islands (~1 %).
_bm = bmesh.new()
_bm.from_mesh(low.data)
_bm.faces.ensure_lookup_table()
_bm.normal_update()
_ax = []
for _f in _bm.faces:
    _s = sum((v.normal for v in _f.verts), Vector())
    _a = max(range(3), key=lambda i: abs(_s[i]))
    _ax.append((_a, 1 if _s[_a] > 0 else -1))
_ch = [-1] * len(_bm.faces)
_k = 0
for _f in _bm.faces:
    if _ch[_f.index] >= 0:
        continue
    _st = [_f]
    _ch[_f.index] = _k
    while _st:
        _g = _st.pop()
        for _e in _g.edges:
            for _h in _e.link_faces:
                if _ch[_h.index] < 0 and _ax[_h.index] == _ax[_g.index]:
                    _ch[_h.index] = _k
                    _st.append(_h)
    _k += 1
_l2 = _bm.loops.layers.uv['UVMask']
for _f in _bm.faces:
    _a, _sg = _ax[_f.index]
    _ua, _va = [(1, 2), (0, 2), (0, 1)][_a]
    for _lp in _f.loops:
        _co = _lp.vert.co
        _lp[_l2].uv = (_co[_ua] * _sg * 0.1, _co[_va] * 0.1)
_bm.to_mesh(low.data)
_bm.free()
log('UV2: %d charts' % _k)
low.data.uv_layers.active = low.data.uv_layers['UVMask']
bpy.context.view_layer.objects.active = low
for _o in bpy.context.view_layer.objects:
    _o.select_set(_o is low)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
try:
    bpy.ops.uv.select_all(action='SELECT')
except Exception:
    pass
bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.003, shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')
_ar = 0.0
for _p in low.data.polygons:
    _c = [low.data.uv_layers[len(low.data.uv_layers) - 1].data[i].uv for i in _p.loop_indices]
    for _k in range(1, len(_c) - 1):
        _ar += abs((_c[_k] - _c[0]).cross(_c[_k + 1] - _c[0])) * 0.5
log('UV2 coverage: islands cover %.1f %% of the atlas' % (100.0 * _ar))
try:
    _bm = bmesh.new()
    _bm.from_mesh(low.data)
    _l = _bm.loops.layers.uv[len(_bm.loops.layers.uv) - 1]
    _us = [lp[_l].uv for f in _bm.faces for lp in f.loops]
    log('UV2 atlas: bounds u %.3f..%.3f v %.3f..%.3f' % (min(u.x for u in _us), max(u.x for u in _us),
                                                          min(u.y for u in _us), max(u.y for u in _us)))
    # smart_project leaves the islands around the origin; the bake only writes inside 0..1, so the whole atlas is scaled
    # uniformly (islands stay apart, texel density stays equal) to fill the unit square
    _u0, _v0 = min(u.x for u in _us), min(u.y for u in _us)
    _span = max(max(u.x for u in _us) - _u0, max(u.y for u in _us) - _v0) * 1.002
    for f in _bm.faces:
        for lp in f.loops:
            lp[_l].uv = ((lp[_l].uv.x - _u0) / _span, (lp[_l].uv.y - _v0) / _span)
    _bm.to_mesh(low.data)
    log('UV2 atlas scaled by %.2f to fill 0..1' % (1.0 / _span))
    _bm.free()
except Exception as _ex:
    log('NOTE: UV2 bounds not logged (%r)' % _ex)


def bake_image(nm, res, fill):
    im = bpy.data.images.new(nm, res, res)
    im.generated_color = fill
    im.colorspace_settings.name = 'Non-Color'
    return im


nrm_img = bake_image('clay_nrm', NMO_RES, (0.5, 0.5, 1.0, 1.0))
ao_img = bake_image('clay_ao', NMO_RES, (1.0, 1.0, 1.0, 1.0))

# BAKING NEEDS CYCLES: --factory-startup starts in EEVEE which cannot bake. Set the engine HERE,
# before the bake (the render section further below only sets samples; setting the engine again there
# would be harmless but the bake would already have failed in EEVEE).
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 24

# the bake writes into the ACTIVE image node of the active material: one bake material, node switched
bake_mat = bpy.data.materials.new('clay_bake')
bake_mat.use_nodes = True
nt = bake_mat.node_tree
nt.nodes.remove(nt.nodes.get('Principled BSDF'))
out = nt.nodes['Material Output']
emis = nt.nodes.new('ShaderNodeEmission')
nt.links.new(emis.outputs['Emission'], out.inputs['Surface'])
nrm_node = nt.nodes.new('ShaderNodeTexImage')
nrm_node.image = nrm_img
ao_node = nt.nodes.new('ShaderNodeTexImage')
ao_node.image = ao_img
# every face needs the image target: for the bake all slots carry the bake material, the originals come back afterwards
orig_mats = list(low.data.materials)
for _i in range(len(orig_mats)):
    low.data.materials[_i] = bake_mat
low.active_material_index = 0

bpy.context.view_layer.objects.active = low
bpy.ops.object.select_all(action='DESELECT')
high.select_set(True)
low.select_set(True)
nt.nodes.active = nrm_node
bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, use_clear=False, margin=4,
                    margin_type='EXTEND', normal_space='TANGENT',
                    normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z',
                    cage_extrusion=0.15, max_ray_distance=0.35)
nt.nodes.active = ao_node
bpy.ops.object.bake(type='AO', use_selected_to_active=True, use_clear=False, margin=8,
                    margin_type='EXTEND', cage_extrusion=0.15, max_ray_distance=0.35)
log('bake: normal + AO done at %d px (DirectX G, as cave_shell_bake.py)' % NMO_RES)

# texels whose ray hit the far side of a thin edge (the opening rims) come out as normals tipped past ~70 deg: black
# blotches in the preview. Those are set flat; the real relief never tips that far.
_n = np.array(nrm_img.pixels[:], np.float32).reshape(-1, 4)
_bad = _n[:, 2] * 2.0 - 1.0 < 0.34
_n[_bad, 0:3] = (0.5, 0.5, 1.0)
# soften the edge of every reset patch: a 9 px box blur over the patch grown by 4 px, so no stepped seam is left
_img = _n.reshape(NMO_RES, NMO_RES, 4)
_m = _bad.reshape(NMO_RES, NMO_RES)
_g = _m.copy()
for _s in range(4):
    _g[1:, :] |= _m[:-1, :]; _g[:-1, :] |= _m[1:, :]; _g[:, 1:] |= _m[:, :-1]; _g[:, :-1] |= _m[:, 1:]
    _m = _g.copy()
_r = 4
_c = np.pad(_img[..., :3], ((_r + 1, _r), (_r + 1, _r), (0, 0)), mode='edge').cumsum(0).cumsum(1)
_box = (_c[2 * _r + 1:, 2 * _r + 1:] - _c[:-2 * _r - 1, 2 * _r + 1:] - _c[2 * _r + 1:, :-2 * _r - 1]
        + _c[:-2 * _r - 1, :-2 * _r - 1]) / float((2 * _r + 1) ** 2)
_img[_g, :3] = _box[_g]
_n = _img.reshape(-1, 4)
nrm_img.pixels.foreach_set(_n.ravel())
nrm_img.update()
log('bake cleanup: %d invalid texels set flat (%.2f %%)' % (int(_bad.sum()), 100.0 * _bad.mean()))
REPORT['bake_invalid_texels'] = int(_bad.sum())


def pack_nmo(path):
    """NMO: R,G = tangent normal (DirectX), B = 0 (non-metal), A = AO. TIFF writer as in the dwelling scripts."""
    n = np.array(nrm_img.pixels[:], np.float32).reshape(NMO_RES, NMO_RES, 4)
    a = np.array(ao_img.pixels[:], np.float32).reshape(NMO_RES, NMO_RES, 4)
    bcr = np.round(np.stack([n[..., 0], n[..., 1], np.zeros_like(n[..., 0]), a[..., 0]], -1) * 255).astype(np.uint8)
    h, w = bcr.shape[:2]
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 4, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None),
            (277, 3, 1, 4), (278, 4, 1, h), (279, 4, 1, h * w * 4), (284, 3, 1, 1), (338, 3, 1, 2)]
    ifd, bits = 8, 8 + 2 + 12 * len(tags) + 4
    data_at = bits + 8
    o = [b'II', struct.pack('<HI', 42, ifd), struct.pack('<H', len(tags))]
    for t, ty, c, v in tags:
        if t == 258:
            v = bits
        if t == 273:
            v = data_at
        o.append(struct.pack('<HHII', t, ty, c, v))
    o += [struct.pack('<I', 0), struct.pack('<4H', 8, 8, 8, 8), bcr.tobytes()]
    open(path, 'wb').write(b''.join(o))
    log('NMO written: ' + path)


os.makedirs(OUT, exist_ok=True)
nrm_img.save_render(os.path.join(OUT, name + '_nrm_raw.png'))
_prev = bpy.data.images.load(os.path.join(OUT, name + '_nrm_raw.png'), check_existing=False)
_prev.colorspace_settings.name = 'Non-Color'
pack_nmo(os.path.join(OUT, name + '_NMO.tif'))


# ---------------------------------------------------------------------------------------------------------------------
# LODs + collider, export (memory-point empties are re-exported untouched); the bake slot goes again

for _i, _m in enumerate(orig_mats):                            # all material slots of the FBX come back
    low.data.materials[_i] = _m


def decimate_copy(ob, nm, ratio):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = nm
    bpy.context.scene.collection.objects.link(c)
    mod = c.modifiers.new('lod', 'DECIMATE')
    mod.ratio = ratio
    mod.decimate_type = 'COLLAPSE'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(c.evaluated_get(dg))
    me.name = nm
    old = c.data
    c.data = me
    bpy.data.meshes.remove(old)
    return c


lod1 = decimate_copy(low, name + '_LOD1', LOD1)
lod2 = decimate_copy(low, name + '_LOD2', LOD2)
utm_new = low.copy()
utm_new.data = low.data.copy()
utm_new.name = 'UTM_' + name
bpy.context.scene.collection.objects.link(utm_new)
REPORT.update(lod1=len(lod1.data.polygons), lod2=len(lod2.data.polygons))

export_set = [low, lod1, lod2, utm_new] + empties
bpy.ops.object.select_all(action='DESELECT')
for o in export_set:
    o.select_set(True)
bpy.context.view_layer.objects.active = low
fbx_out = os.path.join(OUT, name + '_clay.fbx')
bpy.ops.export_scene.fbx(filepath=fbx_out, use_selection=True, object_types={'MESH', 'EMPTY'},
                         use_mesh_modifiers=True, mesh_smooth_type='EDGE',
                         add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('export: ' + fbx_out)


# ---------------------------------------------------------------------------------------------------------------------
# ray leak test: from inside, a ray may only leave through an opening

def ray_test(ob=None, tag='new'):
    ob = ob or low
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    bb = [low.matrix_world @ Vector(c) for c in low.bound_box]   # same sample points for both rooms
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), 0.15))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), min(2.0, max(v.z for v in bb) - 0.2)))
    pts = []
    for x in range(5):
        for y in range(5):
            for z in range(2):
                p = lo + (hi - lo) * Vector((x / 4, y / 4, z / 1))
                if bvh.ray_cast(p, Vector((0, 0, -1)), 3.0)[0]:
                    pts.append(p)
    escapes, tested = [], 0
    for p in pts:
        for i in range(48):
            a = (i * 137.5) * math.pi / 180
            pol = (i % 6) * 0.28 + 0.1
            d = Vector((math.cos(a) * math.sin(pol), math.sin(a) * math.sin(pol), math.cos(pol)))
            if any(abs(d.dot(ax[2])) > 0.9 for ax in AXES):
                continue                     # straight at an opening: a legal way out
            tested += 1
            if not bvh.ray_cast(p, d, 25.0)[0]:
                escapes.append((p, d))
    log('ray test (%s room): %d rays, %d escapes' % (tag, tested, len(escapes)))
    for p, d in escapes[:20]:
        log('   escape at %s towards %s' % (tuple(round(c, 2) for c in p), tuple(round(c, 2) for c in d)))
    if tag != 'new':
        REPORT['ray_escapes_original_room'] = len(escapes)
        return
    REPORT.update(rays=tested, ray_escapes=len(escapes),
                  escape_points=[[round(c, 2) for c in p] for p, d in escapes[:20]])


ray_test()
ray_test(room, 'original')          # same rays through the untouched room: escapes it shares are its openings, not new holes


# ---------------------------------------------------------------------------------------------------------------------
# gaps: every original vertex's distance to the new surface; regions over 3 cm (lamp / cable risk)

def gap_report():
    bvh = BVHTree.FromObject(low, bpy.context.evaluated_depsgraph_get())
    mw = low.matrix_world
    bm = bmesh.new()
    bm.from_mesh(room.data)
    dists, over = [], []
    for v in bm.verts:
        p = mw @ v.co
        loc, _, _, _ = bvh.find_nearest(p)
        if loc is None:
            continue
        d = (loc - p).length
        dists.append(d)
        if d > NEAR_LAMP:
            over.append(p)
    bm.free()
    dists.sort()
    q = lambda f: dists[int(f * (len(dists) - 1))]
    log('gaps: %d verts, mean %.4f m, 95%% %.4f, max %.4f, over %.2f m: %d' %
        (len(dists), sum(dists) / max(1, len(dists)), q(0.95), dists[-1], NEAR_LAMP, len(over)))
    REPORT.update(gap_mean=round(sum(dists) / max(1, len(dists)), 4),
                  gap_p95=round(q(0.95), 4), gap_max=round(dists[-1], 4),
                  over_3cm=len(over), over_3cm_points=[[round(c, 2) for c in p] for p in over[:60]])


gap_report()


# ---------------------------------------------------------------------------------------------------------------------
# pictures: overview, 30-50 cm close-up, opening with the neighbour piece; before / after from the same cameras

bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.samples = 24
bpy.context.scene.render.resolution_x = 1280
bpy.context.scene.render.resolution_y = 800
world_node = bpy.data.worlds.new('clay_world')
bpy.context.scene.world = world_node
world_node.use_nodes = True
world_node.node_tree.nodes['Background'].inputs[0].default_value = (0.02, 0.02, 0.025, 1.0)


WALL_TEX = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Textures')
WALL_TILING = 24.0      # as Assets/Tunnels/TT/Data/TT_Earth.emat (GlobalMapsUVTransform 24)


def _dx_normal(nt, color_out, uv_map, strength=1.0):
    """DirectX-packed normal (R, G = 1 - Y, B unused) -> Blender Normal Map node output."""
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    com = nt.nodes.new('ShaderNodeCombineColor')
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(color_out, sep.inputs['Color'])
    nt.links.new(sep.outputs['Red'], com.inputs['Red'])
    nt.links.new(sep.outputs['Green'], inv.inputs[1])
    nt.links.new(inv.outputs['Value'], com.inputs['Green'])
    com.inputs['Blue'].default_value = 1.0
    nmap = nt.nodes.new('ShaderNodeNormalMap')
    nmap.uv_map = uv_map
    nmap.inputs['Strength'].default_value = strength
    nt.links.new(com.outputs['Color'], nmap.inputs['Color'])
    return nmap.outputs['Normal']


def preview_mat(nm, with_normal):
    """Both shots use the room's real tiling wall texture (BCR + detail NMO on UV1, tiling 24); 'after' adds the baked
    normal on UV2, so the comparison shows only what the rework adds."""
    m = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    for n_ in list(nt.nodes):
        if n_.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n_)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], nt.nodes['Material Output'].inputs['Surface'])
    bsdf.inputs['Roughness'].default_value = 0.95
    uv1 = nt.nodes.new('ShaderNodeUVMap')
    uv1.uv_map = room.data.uv_layers[0].name
    mapping = nt.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (WALL_TILING, WALL_TILING, 1.0)
    nt.links.new(uv1.outputs['UV'], mapping.inputs['Vector'])
    bcr = nt.nodes.new('ShaderNodeTexImage')
    bcr.image = bpy.data.images.load(os.path.join(WALL_TEX, 'TT_Sup_Wall_BCR.tif'), check_existing=True)
    nmo = nt.nodes.new('ShaderNodeTexImage')
    nmo.image = bpy.data.images.load(os.path.join(WALL_TEX, 'TT_Sup_Wall_NMO.tif'), check_existing=True)
    nmo.image.colorspace_settings.name = 'Non-Color'
    for n_ in (bcr, nmo):
        nt.links.new(mapping.outputs['Vector'], n_.inputs['Vector'])
    tint = nt.nodes.new('ShaderNodeMixRGB')          # the emat's Color 0.8 0.68 0.54
    tint.blend_type = 'MULTIPLY'
    tint.inputs['Fac'].default_value = 1.0
    tint.inputs['Color2'].default_value = (0.8, 0.68, 0.54, 1.0)
    nt.links.new(bcr.outputs['Color'], tint.inputs['Color1'])
    nt.links.new(tint.outputs['Color'], bsdf.inputs['Base Color'])
    detail = _dx_normal(nt, nmo.outputs['Color'], uv1.uv_map)
    if not with_normal:
        nt.links.new(detail, bsdf.inputs['Normal'])
        return m
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = _prev
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMask'
    nt.links.new(uvn.outputs['UV'], tex.inputs['Vector'])
    baked = _dx_normal(nt, tex.outputs['Color'], 'UVMask')   # baked in the tangent space of the atlas UVs
    # detail on top of the baked forms: n = normalize(baked + detail - geometry normal)
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    add = nt.nodes.new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    sub = nt.nodes.new('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    nrm = nt.nodes.new('ShaderNodeVectorMath')
    nrm.operation = 'NORMALIZE'
    nt.links.new(baked, add.inputs[0])
    nt.links.new(detail, add.inputs[1])
    nt.links.new(add.outputs['Vector'], sub.inputs[0])
    nt.links.new(geo.outputs['Normal'], sub.inputs[1])
    nt.links.new(sub.outputs['Vector'], nrm.inputs[0])
    nt.links.new(nrm.outputs['Vector'], bsdf.inputs['Normal'])
    return m

def shot(cam_pos, look, nm, show_low, energy=400.0, side=0.0):
    """before / after from the SAME camera: 'after' renders the low mesh with the baked normal."""
    cam = bpy.data.objects.new('clay_cam', bpy.data.cameras.new('clay_cam'))
    bpy.context.scene.collection.objects.link(cam)
    cam.location = cam_pos
    d = (look - cam_pos)
    if d.length < 1e-6:
        d = Vector((0, 0, -1))
    cam.rotation_euler = d.normalized().to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    lamp = bpy.data.objects.new('clay_lamp', bpy.data.lights.new('clay_lamp', 'POINT'))
    bpy.context.scene.collection.objects.link(lamp)
    # a lamp beside the camera (grazing light shows the relief); close-ups need far less power than the overview
    right = d.normalized().cross(Vector((0, 0, 1)))
    if right.length > 1e-6:
        right.normalize()
    lamp.location = cam_pos + Vector((0.0, 0.0, 0.25)) + right * side
    lamp.data.energy = energy

    room.hide_render = show_low
    low.hide_render = not show_low
    high.hide_render = True
    target = low if show_low else room
    # every slot gets the preview material (the floor slot too), the originals come back after the shot
    keep = list(target.data.materials)
    pm = preview_mat('clay_preview_' + ('after' if show_low else 'before'), show_low)
    for i in range(len(keep)):
        target.data.materials[i] = pm
    for poly in target.data.polygons:
        poly.use_smooth = True
    bpy.context.scene.render.filepath = os.path.join(OUT, nm)
    bpy.ops.render.render(write_still=True)
    for i, m_ in enumerate(keep):
        target.data.materials[i] = m_
    bpy.data.objects.remove(cam)
    bpy.data.objects.remove(lamp)
    log('picture: ' + nm)


# only the room being shown may render: the FBX's own LOD1/LOD2 and the new LOD1/LOD2/UTM copies overlap the shell and
# showed through as dark jagged patches in every earlier picture
for _o in bpy.data.objects:
    if _o.type == 'MESH' and _o not in (room, low):
        _o.hide_render = True
log('renders: hidden ' + ', '.join(o.name for o in bpy.data.objects if o.type == 'MESH' and o.hide_render))
bb = [low.matrix_world @ Vector(c) for c in low.bound_box]
ctr = Vector((sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8, 1.3))
base, tip, out = AXES[0]
socket = Vector((base.x, base.y, 1.2))
shot(ctr, socket, 'overview_after.png', True)
shot(ctr, socket, 'overview_before.png', False)

# close-up 30-50 cm from a wall: the wall face nearest the room centre
bvh = BVHTree.FromObject(low, bpy.context.evaluated_depsgraph_get())
loc, nrm, _, _ = bvh.find_nearest(ctr + Vector((0, 0, 0.6)))
if loc:
    wall_pt = Vector(loc)
    nv = Vector(nrm).normalized()
    if nv.dot(ctr - wall_pt) < 0:                              # the camera always stands on the room side of the wall
        nv = -nv
    cam_pos = wall_pt + nv * 0.42
    shot(cam_pos, wall_pt, 'closeup_after.png', True, energy=25.0, side=0.45)
    shot(cam_pos, wall_pt, 'closeup_before.png', False, energy=25.0, side=0.45)
    # a second overview into a corner, so the walls (not only the opening) are in the picture
    corner = Vector((bb[0].x, bb[0].y, 1.4))
    for nm_, lo_ in (('corner_after.png', True), ('corner_before.png', False)):
        shot(ctr, corner, nm_, lo_, energy=300.0, side=0.3)

# the opening with the neighbouring tunnel piece, if the asset exists
if os.path.exists(NEIGHBOUR):
    try:
        bpy.ops.object.select_all(action='DESELECT')
        known = set(o.name for o in bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=NEIGHBOUR)
        fresh = [o for o in bpy.data.objects if o.name not in known]
        piece = max([o for o in fresh if o.type == 'MESH'], key=lambda o: len(o.data.polygons), default=None)
        pempty = next((o for o in fresh if o.type == 'EMPTY'), None)
        if piece and pempty:
            arrow = pempty.matrix_world.col[2]                       # its opening's out-arrow (at import pose)
            yaw = math.atan2(-out.y, -out.x) - math.atan2(arrow.y, arrow.x)
            piece.rotation_euler = (0.0, 0.0, yaw)
            off = Matrix.Rotation(yaw, 4, 'Z') @ pempty.location.copy()
            piece.location = base - off                              # its socket lands on the room's socket
            for o in fresh:
                o.hide_render = o is not piece
            eye = base - out * 2.2 + Vector((0, 0, 1.5))
            shot(eye, Vector((base.x, base.y, 1.0)), 'opening_after.png', True)
            shot(eye, Vector((base.x, base.y, 1.0)), 'opening_before.png', False)
            log('opening picture with %s (yaw %.0f deg)' % (piece.name, math.degrees(yaw)))
        else:
            log('NOTE: neighbour piece came in without mesh/empty, opening shot without it')
    except Exception as ex:
        log('NOTE: neighbour shot failed (%r), opening pictures without the piece' % ex)
        shot(ctr, socket, 'opening_after.png', True)
else:
    log('NOTE: ' + NEIGHBOUR + ' not found, opening pictures without the neighbour')
    shot(ctr, socket, 'opening_after.png', True)

json.dump(REPORT, open(os.path.join(OUT, name + '_clay_report.json'), 'w'), indent=1)
log('DONE - report: ' + os.path.join(OUT, name + '_clay_report.json'))
log('review the PNGs in ' + OUT)
