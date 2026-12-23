"""Engine model of a link piece or an outlet plug: reduced LOD0, LOD1/LOD2, new UVs (same scheme as cave_shell_build.py), collider, FBX. (modular cave, engine test 1)
  blender --factory-startup -b --python-exit-code 1 --python cave_piece_build.py -- <piece.fbx (LOD0/LOD1/LOD2/UTM_ + empties)> <out folder> <model name>
  <out folder> OUTSIDE the addon.  Output: <model>.fbx, piece_build.json (triangles per LOD and slot, open / non-manifold edges per LOD, distance of the reduced mesh to the full one, UV stats).
Reuses the helpers of cave_shell_build.py by reading their source from that file (collapse / decimate_protect / uv_pass), so the UV1 box projection, the UV2 mask scalar
(floor = sediment, walls = chalk with flowstone patches) and the reduction are identical to the shell's, and a rule change there is picked up here.
Env: PIECE_TRIS_PER_M2 (default 92 = the Bubble shell: 90,000 triangles on 976 m2; 0 = keep the input LOD0), PIECE_MIN_TRIS (6000), PIECE_COLLIDER_TRIS (5000),
     CAVE_LODS (0.30,0.17), SLICE_MAX (58000: a slot above that is cut into slices that share the material).
A plug (one slot TT_Earth, 8,000 triangles) is below the density target and is not reduced, only given UV2 and the LOD / collider rebuild."""
import json, math, os, re, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

E = os.environ.get
HERE = os.path.dirname(os.path.abspath(__file__))
SRC, OUT, MODEL = sys.argv[sys.argv.index('--') + 1:][:3]
DENS = float(E('PIECE_TRIS_PER_M2', '92'))
MIN_T = int(E('PIECE_MIN_TRIS', '6000'))
COLLIDER_TRIS = int(E('PIECE_COLLIDER_TRIS', '5000'))
LOD_RATIOS = [float(x) for x in E('CAVE_LODS', '0.30,0.17').split(',')]
SLICE_MAX = float(E('SLICE_MAX', '58000'))
SMALL_BODY_MAX, SMALL_KEEP_LOD, SMALL_KEEP_COLLIDER = 5000, 0.4, 0.5
UV_E = 1 / 2.2 / 16
CHART_OFF = {2: (0.0, 0.0), 0: (0.37, 0.19), 1: (0.61, 0.53)}
SMOOTH_M, ICM_MIN_N, ICM_ITERS, ICM_LAMBDA = 0.6, 0.5, 12, 1.0
T0 = time.time()
os.makedirs(OUT, exist_ok=True)


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---- helpers read from cave_shell_build.py (one source of truth)
txt = open(os.path.join(HERE, 'cave_shell_build.py'), encoding='utf-8').read().split('\n')


def region(first, last_excl):
    a = next(i for i, l in enumerate(txt) if l.startswith(first))
    b = next(i for i, l in enumerate(txt) if l.startswith(last_excl) and i > a)
    return '\n'.join(txt[a:b])


G = globals()
exec(region('def tri_component_sizes', '# ------------------------------------------------------------------ import'), G)
exec(region('def hashn', "R['uv'] = {}"), G)

# ---- import
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
lod0 = next(o for o in meshes if 'LOD0' in o.name)
# PIECE_COLLIDER_FROM_UTM=1: the collider is the source's own UTM_ mesh (decimated), not the LOD0 (dressing layers: only the parts that collide)
SRC_UTM = next((o for o in meshes if o.name.startswith('UTM_')), None) if E('PIECE_COLLIDER_FROM_UTM', '0') == '1' else None
for o in meshes:
    if o is not lod0 and o is not SRC_UTM:
        bpy.data.objects.remove(o)
for m_ in lod0.data.materials:
    if m_ and re.search(r'\.\d{3}$', m_.name):
        m_.name = re.sub(r'\.\d{3}$', '', m_.name)
MATS = [m_ for m_ in lod0.data.materials]
bm = bmesh.new()
bm.from_mesh(lod0.data)
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
REPAIR = int(E('PIECE_REPAIR', '1'))          # 1 = weld, drop zero-area faces, thin edges with 3+ faces, close small holes of the SOURCE (plug sources are non-manifold); 0 = off
SRC_REPAIR = repair_best(bm, int(E('PIECE_REPAIR_SIDES', '40')), float(E('PIECE_REPAIR_LEN', '1.2'))) if REPAIR else None
bm.to_mesh(lod0.data)
bm.free()
full_tris = len(lod0.data.polygons)
area_full = sum(p_.area for p_ in lod0.data.polygons)
log('imported %d tris, %.0f m2, slots %s, %d empties' % (full_tris, area_full, [m.name for m in MATS], len(empties)))
full_me = lod0.data.copy()
full_me.calc_loop_triangles()
fv = np.empty(len(full_me.vertices) * 3)
full_me.vertices.foreach_get('co', fv)
fv = fv.reshape(-1, 3)
ft = np.empty(len(full_me.loop_triangles) * 3, np.int64)
full_me.loop_triangles.foreach_get('vertices', ft)
full_tree = BVHTree.FromPolygons([Vector(v) for v in fv], [tuple(int(i) for i in t) for t in ft.reshape(-1, 3)])
R = dict(model=MODEL, source=os.path.basename(SRC), full_tris=full_tris, area_m2=round(area_full, 1))
R['source_repair'] = SRC_REPAIR

# ---- LOD0: collapse to the density target (never up), slices under SLICE_MAX
target = full_tris if DENS <= 0 else int(min(full_tris, max(MIN_T, DENS * area_full)))
R['target_tris'] = target
if target < full_tris * 0.98:
    decimate_protect(lod0, target / float(full_tris), 1.0, 'LOD0')


def fill_small_holes(me_, max_sides):
    """Repairs small open spots after the LOD0 collapse (the collapse leaves a stray triangle on Teardrop and Terraces; plug sources have 2 open edges). (1) A stray triangle whose three edges are all open
    (it touches the surface only at its corners, about 5 cm) is deleted. (2) Boundary loops of at most max_sides edges are closed with triangles that take the material of the neighbouring face
    (not possible where the loop touches non-manifold edges: the two open edges of the Columns and Talus plug sources stay). UVs are rebuilt afterwards (uv_pass). Returns (open edges before, after)."""
    bm_ = bmesh.new()
    bm_.from_mesh(me_)
    ndbl = drop_double_faces(bm_) if int(E('PIECE_DROP_DOUBLE', '1')) else 0
    n0 = len([e for e in bm_.edges if e.is_boundary])
    if ndbl:
        R.setdefault('double_faces_deleted', []).append(ndbl)
    if (n0 or ndbl) and max_sides > 0:
        stray = [f for f in bm_.faces if all(e.is_boundary for e in f.edges) and f.calc_area() < 0.01]
        if stray:
            bmesh.ops.delete(bm_, geom=stray, context='FACES_ONLY')
        be = [e for e in bm_.edges if e.is_boundary]
        if be:
            res = bmesh.ops.holes_fill(bm_, edges=be, sides=max_sides)
            nf = res['faces']
            for f in nf:
                nb = [lf for e in f.edges for lf in e.link_faces if lf not in nf]
                f.material_index = nb[0].material_index if nb else 0
            if nf:
                bmesh.ops.triangulate(bm_, faces=nf, quad_method='BEAUTY', ngon_method='BEAUTY')
        bm_.to_mesh(me_)
        me_.update()
    n1 = len([e for e in bm_.edges if e.is_boundary])
    bm_.free()
    return n0, n1


FILL = int(E('PIECE_FILL_HOLES', '8'))      # boundary loops up to this many edges are closed after the LOD0 collapse (0 = off)
R['hole_fill'] = dict(zip(('open_edges_before', 'open_edges_after'), fill_small_holes(lod0.data, FILL)))
log('hole fill (<= %d edges): %s' % (FILL, R['hole_fill']))
me = lod0.data
mi = np.zeros(len(me.polygons), np.int32)
me.polygons.foreach_get('material_index', mi)
cen = np.zeros(len(me.polygons) * 3)
me.polygons.foreach_get('center', cen)
cen = cen.reshape(-1, 3)
split = {}
for slot in range(len(MATS)):
    idx = np.where(mi == slot)[0]
    k = int(math.ceil(len(idx) / SLICE_MAX))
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
R['lod0_reduction'] = dict(split_into_slices=split, vertex_to_full_surface_m=dict(mean=round(float(dv.mean()), 4), p99=round(float(np.percentile(dv, 99)), 4), max=round(float(dv.max()), 3)))
log('LOD0 %d tris' % len(me.polygons))

R['uv'] = {'LOD0': uv_pass(me, 'LOD0')}
lod0.name = MODEL + '_LOD0'
objs = [lod0]
R['tris'] = {'LOD0': len(me.polygons)}


def slot_counts(me_):
    return {m_.name: int(c) for m_, c in zip(ALLMATS, np.bincount(np.array([p.material_index for p in me_.polygons]), minlength=len(ALLMATS)))}


R['slot_tris'] = {'LOD0': slot_counts(me)}
for li, r_ in enumerate(LOD_RATIOS, start=1):
    ob = lod0.copy()
    ob.data = lod0.data.copy()
    ob.name = '%s_LOD%d' % (MODEL, li)
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.clear()
    decimate_protect(ob, r_, SMALL_KEEP_LOD, 'LOD%d' % li)
    R.setdefault('hole_fill_lod', {})['LOD%d' % li] = fill_small_holes(ob.data, FILL)
    R['uv']['LOD%d' % li] = uv_pass(ob.data, 'LOD%d' % li)
    R['tris']['LOD%d' % li] = len(ob.data.polygons)
    R['slot_tris']['LOD%d' % li] = slot_counts(ob.data)
    objs.append(ob)

# ---- collider: two slots (earth, ground) as in the shell
if SRC_UTM is not None:
    col = SRC_UTM
    bpy.context.scene.collection.objects.unlink(col)      # linked again below like the copy of the LOD0
else:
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
cm.polygons.foreach_set('material_index', remap[mi_c].astype(np.int32))
e_ = next((m_ for m_ in ALLMATS if m_.name == 'TT_Earth'), None) or ALLMATS[0]
g_ = next((m_ for m_ in ALLMATS if m_.name == 'TT_Ground'), None)
if g_ is None:
    g_ = bpy.data.materials.new('TT_Ground')
cm.materials.clear()
cm.materials.append(e_)
cm.materials.append(g_)
decimate_protect(col, min(1.0, COLLIDER_TRIS / float(len(cm.polygons))), SMALL_KEEP_COLLIDER, 'collider')
R.setdefault('hole_fill_lod', {})['collider'] = fill_small_holes(col.data, FILL)
cdv = np.array([full_tree.find_nearest(v.co)[3] for v in col.data.vertices])
R['collider'] = dict(tris=len(col.data.polygons), vertex_to_full_surface_m=dict(mean=round(float(cdv.mean()), 3), p99=round(float(np.percentile(cdv, 99)), 3), max=round(float(cdv.max()), 3)))
if not any(m_.name == 'TT_Ground' for m_ in ALLMATS):
    names.append('TT_Ground')


# ---- mesh checks per LOD / collider
def edge_check(me_):
    L = np.empty(len(me_.loops), np.int64)
    me_.loops.foreach_get('vertex_index', L)
    T = L.reshape(-1, 3)
    ek = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    key = ek[:, 0] * len(me_.vertices) + ek[:, 1]
    _u, c = np.unique(key, return_counts=True)
    return dict(open_edges=int((c == 1).sum()), nonmanifold_edges=int((c > 2).sum()), non_triangles=int(sum(1 for p in me_.polygons if len(p.vertices) != 3)))


VALIDATE = int(E('PIECE_VALIDATE', '1'))     # 1 = Blender's own mesh validation (drops degenerate faces / duplicate edges) on every LOD and the collider before the export, as the FBX re-import does it
R['validate'] = {}
if VALIDATE:
    for o in objs + [col]:
        nb = len(o.data.polygons)
        _pre = {tuple(sorted(p_.vertices)): (p_.index, p_.area, [tuple(round(c_, 4) for c_ in o.data.vertices[i_].co) for i_ in p_.vertices]) for p_ in o.data.polygons}
        ch = o.data.validate(verbose=False, clean_customdata=False)
        _post = {tuple(sorted(p_.vertices)) for p_ in o.data.polygons}
        R['validate_removed_' + o.name.replace(MODEL, '').strip('_')] = [dict(area=round(v_[1], 5), corners=v_[2]) for k_, v_ in _pre.items() if k_ not in _post][:5]
        R['validate'][o.name.replace(MODEL, '').strip('_')] = dict(changed=bool(ch), faces_before=nb, faces_after=len(o.data.polygons))
        if ch:
            o.data.update()
            R.setdefault('hole_fill_lod', {})['post_validate_' + o.name.replace(MODEL, '').strip('_')] = fill_small_holes(o.data, FILL)
R['edges'] = {o.name.replace(MODEL, '').strip('_'): edge_check(o.data) for o in objs + [col]}
R['slot_limit_65000_ok'] = bool(all(max(v.values()) < 65000 for v in R['slot_tris'].values()))
R['slots_in_fbx'] = names
R['empties'] = [o.name for o in empties]
bpy.ops.object.select_all(action='DESELECT')
for o in objs + [col] + empties:
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, MODEL + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
# ---- round trip: import the written FBX again and count open / non-manifold edges there (the in-memory check misses what the importer drops)
_before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, MODEL + '.fbx'))
_new = [o for o in bpy.data.objects if o not in _before and o.type == 'MESH']
R['edges_reimport'] = {o.name.replace(MODEL, '').strip('_'): dict(tris=len(o.data.polygons), **edge_check(o.data)) for o in _new}
log('re-import edges: %s' % json.dumps({k: (v['open_edges'], v['nonmanifold_edges']) for k, v in R['edges_reimport'].items()}))
json.dump(R, open(os.path.join(OUT, 'piece_build.json'), 'w'), indent=1)
log('DONE %s' % json.dumps({k: R[k] for k in ('tris', 'slot_tris', 'edges', 'slot_limit_65000_ok')}))
