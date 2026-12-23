"""Phase 1 of the modular cave plan: the bare shell of a finished cave room, plus the numbers the dresser needs.
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_export.py -- <source fbx> <out folder> <model name>
  <source fbx>: the ORIGINAL high-poly <model>.fbx (the addon holds a reduced one after cave_reduce_install), <out folder> must lie OUTSIDE the addon.
Reads <model>_LOD0 and the empties (sockets); drops LOD1+/UTM_. Strips the formation slot (material name containing 'Glow': stalactites, straws,
stalagmites, columns, candles, curtains as the generator makes them); everything in the rock slots (ledges, knobs, flowstone, gour terraces, root mounds) stays.
Output:  <model>_Shell.fbx   the shell (LOD0 only, empties kept, three slots kept so the shared emat still fits)
         shell.json          sockets, stances, ceiling and floor anchors, walkable-route results, irregularity metrics, mesh checks
         walk_cells.json     every walkable floor cell per stance (x, y, floor z, headroom)
         view_*.png          Workbench renders (back faces culled: outside the rock you look into the room)
Nothing in the addon is touched. Parameters by environment: SHELL_CELL 0.25 (route grid), SHELL_ANCHOR_STEP 0.5, SHELL_FLAT_R 0.9, SHELL_RENDER 1.
Stance numbers (source: Docs/blender/tunnelkit_build_clear.py CLASSES + Docs/TunnelKit_Clearance.md 'Rings'; not measured from the character prefab):
  S walk  half width 0.80, height 2.20, mid-body height 1.00   C crouch 0.70 / 1.64 / 0.80   P prone 0.60 / 0.965 / 0.475
Thresholds taken from traverse_check in cave_dripstone_v4.py: floor slope <= 45 deg, step <= 0.6 m per 0.5 m."""
import heapq, json, math, os, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

E = os.environ.get
SRC_FBX, OUT, NAME = sys.argv[sys.argv.index('--') + 1:][:3]
CELL = float(E('SHELL_CELL', '0.25'))
ASTEP = float(E('SHELL_ANCHOR_STEP', '0.5'))
FLAT_R = float(E('SHELL_FLAT_R', '0.9'))
DO_RENDER = E('SHELL_RENDER', '1') == '1'
STANCES = {'S': dict(hw=0.80, H=2.20, mp=1.00), 'C': dict(hw=0.70, H=1.64, mp=0.80), 'P': dict(hw=0.60, H=0.965, mp=0.475),
           # the clearances the wave-2 generator checks its routes against (W2_assets.py docstring: walk >= 2.0 m, crouch >= 1.6, prone >= 0.92; route width >= 1.2 walk, 1.3 crouch/prone)
           'S_w2': dict(hw=0.60, H=2.00, mp=1.00), 'C_w2': dict(hw=0.65, H=1.60, mp=0.80), 'P_w2': dict(hw=0.65, H=0.92, mp=0.475)}
STEP_MAX = float(E('SHELL_STEP', '0.35'))      # largest height change between neighbouring 0.25 m cells (the basin terraces are 0.31 m risers)
MAX_SLOPE_NZ = math.cos(math.radians(45))
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
R = {'model': NAME, 'source': os.path.basename(SRC_FBX)}


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


# ------------------------------------------------------------------ import and strip
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC_FBX)
lod0 = bpy.data.objects[NAME + '_LOD0']
empties = sorted([o for o in bpy.data.objects if o.type == 'EMPTY'], key=lambda o: o.name)
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o is not lod0:
        bpy.data.objects.remove(o)
GEN = E('SHELL_GEN_FBX')
if GEN:      # the bare shell comes from the generator (cave_shell_gen.py); the sockets still come from the source FBX
    bpy.data.objects.remove(lod0)
    for m_ in [m_ for m_ in bpy.data.materials if m_.users == 0]:      # so the generator's materials keep their plain names (no .001)
        bpy.data.materials.remove(m_)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=GEN)
    lod0 = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH')
    for o in set(bpy.data.objects) - before:
        if o is not lod0:
            bpy.data.objects.remove(o)
    import re
    for m_ in lod0.data.materials:
        if m_ and re.search(r'\.\d{3}$', m_.name):
            base_ = re.sub(r'\.\d{3}$', '', m_.name)
            if base_ in bpy.data.materials and bpy.data.materials[base_] is not m_:
                bpy.data.materials[base_].name = base_ + '_unused_source'
            m_.name = base_          # the generator's FBX carries 'TT_Earth.001'
    R['shell_from'] = 'generator (no formations built): ' + os.path.basename(GEN)
else:
    R['shell_from'] = 'source FBX, slot strip'
assert all(abs(a - b) < 1e-5 for ra, rb in zip(lod0.matrix_world, Matrix.Identity(4)) for a, b in zip(ra, rb)), 'LOD0 transform is not identity'
MATS = [s.material for s in lod0.material_slots]
FORM = next((i for i, m in enumerate(MATS) if m and 'Glow' in m.name), -1)
me = lod0.data
if not all(len(p.vertices) == 3 for p in me.polygons):
    assert GEN, 'source is not triangulated'
    tb = bmesh.new()
    tb.from_mesh(me)
    n_ng = sum(1 for f in tb.faces if len(f.verts) > 3)
    bmesh.ops.triangulate(tb, faces=tb.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    tb.to_mesh(me)
    tb.free()
    R['triangulated_non_tri_faces'] = n_ng
mi0 = np.zeros(len(me.polygons), np.int32)
me.polygons.foreach_get('material_index', mi0)
R['slots'] = [m.name for m in MATS]
R['tris_source'] = np.bincount(mi0, minlength=len(MATS)).tolist()
log('imported: %d tris, slots %s %s' % (len(mi0), R['slots'], R['tris_source']))


def boundary_edges(bm):
    return [e for e in bm.edges if len(e.link_faces) != 2]


bm = bmesh.new()
bm.from_mesh(me)
b0 = boundary_edges(bm)
R['open_edges_source'] = len(b0)
glow_faces = [f for f in bm.faces if f.material_index == FORM] if not GEN else []
bmesh.ops.delete(bm, geom=glow_faces, context='FACES')
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context='VERTS')
b1 = boundary_edges(bm)
R['open_edges_shell'] = len(b1)
R['loose_verts_removed'] = len(loose)
if b1:
    pts = np.array([(e.verts[0].co + e.verts[1].co) / 2 for e in b1])
    R['open_edge_bbox'] = [np.round(pts.min(0), 2).tolist(), np.round(pts.max(0), 2).tolist()]
# the rock itself: islands of connected faces (a disconnected scrap would be a left-over formation root)
seen, comps = set(), []
bm.faces.ensure_lookup_table()
for f in bm.faces:
    if f.index in seen:
        continue
    st, c = [f], 0
    seen.add(f.index)
    while st:
        x = st.pop()
        c += 1
        for e in x.edges:
            for y in e.link_faces:
                if y.index not in seen:
                    seen.add(y.index)
                    st.append(y)
    comps.append(c)
comps.sort(reverse=True)
R['shell_components_faces'] = comps[:12]
bm.to_mesh(me)
bm.free()
me.update()
mi1 = np.zeros(len(me.polygons), np.int32)
me.polygons.foreach_get('material_index', mi1)
R['tris_per_slot'] = np.bincount(mi1, minlength=len(MATS)).tolist()
R['tris_total'] = int(len(mi1))
R['slot_limit_65000_ok'] = bool(max(R['tris_per_slot']) < 65000)     # of the full shell; see 'decimated' for the engine file
log('shell: tris per slot %s, open edges %d (source %d)' % (R['tris_per_slot'], R['open_edges_shell'], R['open_edges_source']))
lod0.name = NAME + '_Shell_LOD0'
bpy.ops.object.select_all(action='DESELECT')
lod0.select_set(True)
for o in empties:
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '_Shell.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('fbx written')
TARGET = int(E('SHELL_TARGET_TRIS', '200000'))
if R['tris_total'] > TARGET or max(R['tris_per_slot']) >= 62000:
    # a second file for the engine: the same shell reduced to about TARGET triangles (Blender collapse, material borders kept), then every slot that is
    # still over 60,000 split into spatial slices that share the material (same name + _2, _3 ...; the XOB limit is 65,000 per slot)
    os.replace(os.path.join(OUT, NAME + '_Shell.fbx'), os.path.join(OUT, NAME + '_Shell_full.fbx'))
    full_me = me.copy()
    full_bm = bmesh.new()
    full_bm.from_mesh(me)
    full_tree = BVHTree.FromBMesh(full_bm)
    ratio = min(1.0, TARGET / float(R['tris_total']))
    dm = lod0.modifiers.new('dec', 'DECIMATE')
    dm.decimate_type, dm.ratio, dm.use_collapse_triangulate = 'COLLAPSE', ratio, True
    dm.delimit = {'MATERIAL'}
    bpy.ops.object.select_all(action='DESELECT')
    lod0.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.object.modifier_apply(modifier=dm.name)
    dm_me = lod0.data
    mi_ = np.zeros(len(dm_me.polygons), np.int32)
    dm_me.polygons.foreach_get('material_index', mi_)
    cen = np.zeros(len(dm_me.polygons) * 3, np.float64)
    dm_me.polygons.foreach_get('center', cen)
    cen = cen.reshape(-1, 3)
    split = {}
    for slot in range(len(MATS)):
        idx = np.where(mi_ == slot)[0]
        k = int(math.ceil(len(idx) / 58000.0))
        if k > 1:
            order = idx[np.argsort(cen[idx, 0])]        # slices along x (the long axis of this room)
            chunks = np.array_split(order, k)
            for c, ch in enumerate(chunks[1:], start=2):
                m2 = MATS[slot].copy()
                m2.name = '%s_%d' % (MATS[slot].name, c)
                lod0.data.materials.append(m2)
                mi_[ch] = len(lod0.data.materials) - 1
            split[MATS[slot].name] = k
    dm_me.polygons.foreach_set('material_index', mi_)
    dm_me.update()
    cnt = np.bincount(mi_, minlength=len(lod0.data.materials))
    names = [m.name for m in lod0.data.materials]
    dists = np.array([full_tree.find_nearest(v.co)[3] for v in dm_me.vertices])
    R['decimated'] = dict(ratio=round(ratio, 3), tris_total=int(cnt.sum()), slots={n: int(c) for n, c in zip(names, cnt)}, split_into_slices=split,
                          slot_limit_65000_ok=bool(cnt.max() < 65000),
                          vertex_to_full_surface_m=dict(mean=round(float(dists.mean()), 4), p95=round(float(np.percentile(dists, 95)), 4), p99=round(float(np.percentile(dists, 99)), 4), max=round(float(dists.max()), 3)),
                          note='UVs are carried by the collapse, not re-unwrapped; the extra slots (_2, _3) are copies of the same material, assign the same emat to them in xob.meta')
    R['slot_limit_65000_ok'] = bool(cnt.max() < 65000)
    bpy.ops.object.select_all(action='DESELECT')
    lod0.select_set(True)
    for o in empties:
        o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '_Shell.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    full_bm.free()
    log('decimated %s' % R['decimated'])
    me = full_me          # the analysis below runs on the full shell


# ------------------------------------------------------------------ ray helpers (world == local, identity transform)
bm = bmesh.new()
bm.from_mesh(me)
bm.transform(lod0.matrix_world)
tree = BVHTree.FromBMesh(bm)
bb_min = Vector(np.min([v.co[:] for v in bm.verts], axis=0))
bb_max = Vector(np.max([v.co[:] for v in bm.verts], axis=0))
ZTOP = bb_max.z + 1.0
R['bbox'] = [np.round(bb_min[:], 2).tolist(), np.round(bb_max[:], 2).tolist()]
DOWN = Vector((0, 0, -1))
UP = Vector((0, 0, 1))
dirs12 = [Vector((math.cos(a), math.sin(a), 0)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
dirs16 = [Vector((math.cos(a), math.sin(a), 0)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]


def column(x, y):
    """Layers of the room at (x, y): list of dict(z floor, nz, head, ceil, cnz) from every upward facing hit that has a downward facing hit above it"""
    hits, o = [], Vector((x, y, ZTOP))
    while len(hits) < 24:
        loc, n, idx, dist = tree.ray_cast(o, DOWN)
        if loc is None:
            break
        hits.append((loc.z, n.z))
        o = Vector((x, y, loc.z - 1e-4))
    out = []
    for i, (z, nz) in enumerate(hits):
        if nz >= 0.3 and i > 0 and hits[i - 1][1] <= -0.05:      # any downward facing surface above counts as the roof here (steep funnels at the openings are ~85 deg)
            out.append(dict(z=z, nz=nz, ceil=hits[i - 1][0], head=hits[i - 1][0] - z, cnz=hits[i - 1][1]))
    return out


def wall_clear(x, y, z, reach):
    """Distance to the nearest wall around (x, y, z) in 12 directions (horizontal), capped at reach"""
    best = reach
    o = Vector((x, y, z))
    for d in dirs12:
        loc, n, idx, dist = tree.ray_cast(o, d, reach)
        if loc is not None:
            best = min(best, dist)
    return best


# ------------------------------------------------------------------ sockets
c_room = Vector((float(np.mean([o.matrix_world.translation.x for o in empties])), float(np.mean([o.matrix_world.translation.y for o in empties])), 0.0))
sockets = []
AX = {'+X': Vector((1, 0, 0)), '-X': Vector((-1, 0, 0)), '+Y': Vector((0, 1, 0)), '-Y': Vector((0, -1, 0)), '+Z': Vector((0, 0, 1)), '-Z': Vector((0, 0, -1))}
for o in empties:
    mw = o.matrix_world
    p = mw.translation.copy()
    out_dir = Vector((p.x - c_room.x, p.y - c_room.y, 0)).normalized()
    axes = {}
    for nm, loc_ax in (('X', Vector((1, 0, 0))), ('Y', Vector((0, 1, 0))), ('Z', Vector((0, 0, 1)))):
        w = (mw.to_3x3() @ loc_ax).normalized()
        axes[nm] = w
    # which local axis (either sign) points out of the room: the one with the best alignment to the outward direction
    best = max(((nm, s) for nm in 'XYZ' for s in (1, -1)), key=lambda t: (axes[t[0]] * t[1]).dot(out_dir))
    if E('SHELL_SOCKET_AXIS'):          # e.g. '+Z': the generator's empties all have the arrow (local +Z) pointing out; needed when a socket is turned ~45 degrees off the line from the room centre (free sockets)
        best = (E('SHELL_SOCKET_AXIS')[1], 1 if E('SHELL_SOCKET_AXIS')[0] == '+' else -1)
    hv = axes[best[0]] * best[1]
    sockets.append(dict(name=o.name, pos=np.round(p[:], 3).tolist(), euler_xyz_rad=[round(a, 4) for a in o.matrix_world.to_euler('XYZ')],
                        local_axis_out=('+' if best[1] > 0 else '-') + best[0], heading_out=np.round(hv[:], 4).tolist(),
                        heading_azimuth_deg=round(math.degrees(math.atan2(hv.y, hv.x)), 2),
                        align_with_outward=round(float(hv.dot(out_dir)), 3), off_world_axis_deg=round(min(abs(((math.degrees(math.atan2(hv.y, hv.x)) + 45) % 90) - 45), 90), 2)))
R['sockets'] = sockets
R['socket_axis_consistent'] = len({s['local_axis_out'] for s in sockets}) == 1
log('sockets %s' % [(s['name'], s['local_axis_out'], s['align_with_outward']) for s in sockets])

for sk in sockets:
    hv = Vector(sk['heading_out'])
    q = Vector(sk['pos']) - hv * 0.5
    L = column(q.x, q.y)
    below = [ly for ly in L if ly['z'] <= sk['pos'][2] + 0.1]
    sk['floor_z'] = round(max(ly['z'] for ly in below), 3) if below else None
    sk['pos_above_floor'] = round(sk['pos'][2] - sk['floor_z'], 3) if below else None
    sk['headroom_0p5_inside'] = round(max(ly['head'] for ly in below), 3) if below else None
log('socket floors %s' % [(s['name'], s['floor_z'], s['pos_above_floor'], s['headroom_0p5_inside']) for s in sockets])

# ------------------------------------------------------------------ columns on the route grid
xs = np.arange(math.floor(bb_min.x / CELL) * CELL + CELL / 2, bb_max.x, CELL)
ys = np.arange(math.floor(bb_min.y / CELL) * CELL + CELL / 2, bb_max.y, CELL)
cols = {}
n_layers = 0
for i, x in enumerate(xs):
    for j, y in enumerate(ys):
        L = column(float(x), float(y))
        if L:
            cols[(i, j)] = L
            n_layers += len(L)
R['route_grid'] = dict(cell=CELL, nx=len(xs), ny=len(ys), columns_with_floor=len(cols), floor_layers=n_layers)
log('columns %d layers %d' % (len(cols), n_layers))

nodes = {}   # (i, j, k) -> dict
for (i, j), L in cols.items():
    for k, ly in enumerate(L):
        x, y = float(xs[i]), float(ys[j])
        nd = dict(x=x, y=y, z=ly['z'], head=ly['head'], nz=ly['nz'], ok={})
        for s, st in STANCES.items():
            good = ly['nz'] >= MAX_SLOPE_NZ and ly['head'] >= st['H'] - 0.01
            if good:
                # clearance cylinder: nothing within half width at mid body height (and the same at knee height for prone)
                good = wall_clear(x, y, ly['z'] + st['mp'], st['hw'] - 0.02) >= st['hw'] - 0.02
            nd['ok'][s] = good
        nodes[(i, j, k)] = nd
cells_out = {s: [[round(n['x'], 2), round(n['y'], 2), round(n['z'], 2), round(n['head'], 2)] for n in nodes.values() if n['ok'][s]] for s in STANCES}
R['walkable_cells'] = {s: len(v) for s, v in cells_out.items()}
R['floor_cells_total'] = len(nodes)
json.dump(dict(cell=CELL, origin=[float(xs[0]), float(ys[0])], stances=STANCES, cells=cells_out), open(os.path.join(OUT, 'walk_cells.json'), 'w'))
log('walkable cells %s of %d' % (R['walkable_cells'], len(nodes)))

# start nodes. The sleeves at the openings are the kit's own pieces (1.4 x 2.1 m in this generator, narrower than the 1.6 x 2.2 kit ring), so a
# stance cylinder can fail right inside the sleeve. The route therefore starts at the walkable cell of that stance that is nearest to the socket (within 4.5 m,
# at most 1.0 m above or below the socket's floor) and sits in a connected area of at least 500 cells; the distance from the socket to it is reported (portal_gap_m).
col_index = {}
for key in nodes:
    col_index.setdefault((key[0], key[1]), []).append(key)
NB = [(di, dj) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj]


def dijkstra(src_keys, s):
    dist = {k: 0.0 for k in src_keys}
    prev = {}
    pq = [(0.0, k) for k in src_keys]
    heapq.heapify(pq)
    while pq:
        d, k = heapq.heappop(pq)
        if d > dist.get(k, 1e18):
            continue
        n = nodes[k]
        for di, dj in NB:
            for k2 in col_index.get((k[0] + di, k[1] + dj), ()):
                n2 = nodes[k2]
                if not n2['ok'][s]:
                    continue
                dd = math.hypot(di, dj) * CELL
                dz = abs(n2['z'] - n['z'])
                if dz > STEP_MAX:
                    continue
                nd_ = d + math.hypot(dd, dz)
                if nd_ < dist.get(k2, 1e18):
                    dist[k2] = nd_
                    prev[k2] = k
                    heapq.heappush(pq, (nd_, k2))
    return dist, prev


def path_to(prev, k):
    p = [k]
    while k in prev:
        k = prev[k]
        p.append(k)
    return p[::-1]




def find_start(sk, s):
    px, py, pz = sk['pos']
    fl = sk['floor_z']
    c = sorted((math.hypot(n['x'] - px, n['y'] - py), key) for key, n in nodes.items()
               if n['ok'][s] and math.hypot(n['x'] - px, n['y'] - py) <= 4.5 and abs(n['z'] - fl) <= 1.0)
    for gap, key in c[:25]:
        dist, prev = dijkstra([key], s)
        if len(dist) >= 500:
            return key, gap, dist, prev
    return None


routes = {}
route_polys = {}
for s, st in STANCES.items():
    st_ = [find_start(sk, s) for sk in sockets]
    routes[s] = dict(socket_has_start=[x is not None for x in st_], portal_gap_m=[round(x[1], 2) if x else None for x in st_],
                     reachable_cells=[len(x[2]) if x else 0 for x in st_], pairs=[])
    for a in range(len(sockets)):
        for b in range(a + 1, len(sockets)):
            pair = dict(a=sockets[a]['name'], b=sockets[b]['name'], connected=False)
            if st_[a] is None or st_[b] is None:
                pair['reason'] = 'no start for socket %s' % (sockets[a]['name'] if st_[a] is None else sockets[b]['name'])
            elif st_[b][0] in st_[a][2]:
                ka, kb = st_[a][0], st_[b][0]
                dist, prev = st_[a][2], st_[a][3]
                pk = path_to(prev, kb)
                pts = [nodes[k] for k in pk]
                samp, acc, last = [], 0.0, None
                for q, n in enumerate(pts):
                    if last is not None:
                        acc += math.hypot(n['x'] - last['x'], n['y'] - last['y'])
                    last = n
                    if q == 0 or acc >= 0.5 or q == len(pts) - 1:
                        acc = 0.0
                        samp.append(dict(x=round(n['x'], 2), y=round(n['y'], 2), z=round(n['z'], 2), head=round(n['head'], 2),
                                         clear=round(wall_clear(n['x'], n['y'], n['z'] + st['mp'], 2.5), 2), slope_deg=round(math.degrees(math.acos(min(1.0, n['nz']))), 1)))
                step = max([abs(pts[q + 1]['z'] - pts[q]['z']) for q in range(len(pts) - 1)] + [0.0])
                pair.update(connected=True, length_m=round(dist[kb], 1), min_head=min(p['head'] for p in samp), min_clear=min(p['clear'] for p in samp),
                            max_slope_deg=max(p['slope_deg'] for p in samp), max_step_per_cell=round(step, 2), z_range=[min(p['z'] for p in samp), max(p['z'] for p in samp)], samples=len(samp))
                route_polys['%s:%s-%s' % (s, sockets[a]['name'], sockets[b]['name'])] = samp
            else:
                pair['reason'] = 'starts are in different connected areas'
            routes[s]['pairs'].append(pair)
    log('stance %s: starts %s gaps %s pairs %s' % (s, routes[s]['socket_has_start'], routes[s]['portal_gap_m'], [(p['a'] + p['b'], p['connected'], p.get('length_m')) for p in routes[s]['pairs']]))
R['stances'] = {s: dict(st, source=('W2_assets.py docstring' if s.endswith('_w2') else 'tunnelkit_build_clear.py CLASSES / TunnelKit_Clearance.md Rings')) for s, st in STANCES.items()}
R['step_max_per_cell_m'] = STEP_MAX
R['routes'] = routes
R['route_polylines'] = route_polys
# widest stance that links each pair
best_by_pair = {}
for s in STANCES:
    for p in routes[s]['pairs']:
        key = p['a'] + '-' + p['b']
        if p['connected']:
            best_by_pair.setdefault(key, []).append(s)
R['stances_that_connect_per_pair'] = best_by_pair


# the old straight-line check of cave_dripstone_v4.traverse_check on the same shell (same thresholds), for comparison
def probe_n(x, y, z0=1.0):
    up = tree.ray_cast(Vector((x, y, z0)), UP)
    dn = tree.ray_cast(Vector((x, y, z0)), DOWN)
    if up[0] is None or dn[0] is None or up[1].z > -0.3 or dn[1].z < 0.3:
        return None
    return dn[0].z, up[0].z, dn[1].normalized(), up[1].normalized()


bases = [Vector(s['pos']) for s in sockets]
lines = [(Vector((0, 0, 0)), b) for b in bases] + [(bases[i], bases[j]) for i in range(len(bases)) for j in range(i + 1, len(bases))]
wh, ws, wst, ns = 99.0, 0.0, 0.0, 0
for a, b in lines:
    n = max(2, int(math.hypot(b.x - a.x, b.y - a.y) / 0.5))
    prev_z = None
    for k in range(n + 1):
        pr = probe_n(a.x + (b.x - a.x) * k / n, a.y + (b.y - a.y) * k / n)
        if not pr:
            prev_z = None
            continue
        ns += 1
        wh = min(wh, pr[1] - pr[0])
        ws = max(ws, math.degrees(math.acos(max(-1.0, min(1.0, pr[2].z)))))
        if prev_z is not None:
            wst = max(wst, abs(pr[0] - prev_z))
        prev_z = pr[0]
R['traverse_check_straight_lines'] = dict(samples=ns, min_headroom=round(wh, 2), max_floor_slope_deg=round(ws, 1), max_step_per_half_m=round(wst, 2),
                                          note='same logic as cave_dripstone_v4.traverse_check; probes at z=1.0 from middle and between socket bases; first-hit based, so ledges and the lake basin are not told apart')

# ------------------------------------------------------------------ anchors
def plane_fit(p, n, r, up_into_room):
    """Rays from the room side towards the surface in a polar grid of radius r around p; returns (fitted normal, rms, max abs residual, misses, pts)"""
    n = n.normalized()
    t1 = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized()
    t2 = n.cross(t1).normalized()
    offs = [(0.0, 0.0)] + [(rr * math.cos(a), rr * math.sin(a)) for rr, m in ((r / 3, 6), (2 * r / 3, 12), (r, 18)) for a in np.linspace(0, 2 * math.pi, m, endpoint=False)]
    pts, miss = [], 0
    for u, v in offs:
        o = p + n * up_into_room + t1 * u + t2 * v
        loc, nn, idx, dist = tree.ray_cast(o, -n, up_into_room + 0.5)
        if loc is None or dist < 0.02:
            miss += 1
        else:
            pts.append(loc[:])
    if len(pts) < 8:
        return None
    P_ = np.array(pts)
    c = P_.mean(0)
    u_, s_, vt = np.linalg.svd(P_ - c)
    nrm = vt[2]
    if np.dot(nrm, np.array(n[:])) < 0:
        nrm = -nrm
    res = (P_ - c) @ nrm
    return nrm, float(np.sqrt((res ** 2).mean())), float(np.abs(res).max()), miss, c


anchors_c, anchors_f = [], []
ai = max(1, int(round(ASTEP / CELL)))
for (i, j), L in cols.items():
    if i % ai or j % ai:
        continue
    x, y = float(xs[i]), float(ys[j])
    for ly in L:
        # ceiling anchor
        zc = ly['ceil']
        if ly['head'] >= 0.8 and ly['cnz'] <= -0.3:
            p = Vector((x, y, zc))
            n0 = Vector((0, 0, -1))
            # hit normal at the ceiling: take it from a ray at the anchor
            loc, nn, idx, dist = tree.ray_cast(Vector((x, y, zc - 0.3)), UP, 0.6)
            if loc is not None:
                p = loc
                n0 = nn if nn.z < 0 else -nn
            pf = plane_fit(p, n0, FLAT_R, 0.3)
            if pf is not None:
                nrm, rms, mx, miss, cen = pf
                nv = Vector(nrm)
                # free length: straight down (formations hang plumb) from just below the ceiling to the first surface
                dloc, dn_, didx, ddist = tree.ray_cast(Vector((x, y, p.z - 0.02)), DOWN)
                free_len = ddist if dloc is not None else 99.0
                dep = min(0.3, free_len / 2)
                fr = min(wall_clear(x, y, p.z - dep, 3.0), 3.0)
                anchors_c.append(dict(pos=[round(x, 2), round(y, 2), round(p.z, 3)], normal=[round(a, 3) for a in nrm], tilt_deg=round(math.degrees(math.acos(min(1.0, abs(nrm[2])))), 1),
                                      free_length=round(free_len, 2), free_radius=round(fr, 2), flat_rms=round(rms, 4), flat_max=round(mx, 4), misses=miss, floor_z=round(ly['z'], 2)))
        # floor anchor
        if ly['head'] >= 0.8:
            fp = Vector((x, y, ly['z']))
            n0 = Vector((0, 0, 1))
            loc, nn, idx, dist = tree.ray_cast(Vector((x, y, ly['z'] + 0.3)), DOWN, 0.6)
            if loc is not None:
                fp = loc
                n0 = nn if nn.z > 0 else -nn
            pf = plane_fit(fp, n0, FLAT_R, 0.3)
            if pf is not None:
                nrm, rms, mx, miss, cen = pf
                dep = min(0.3, ly['head'] / 2)
                fr = min(wall_clear(x, y, fp.z + dep, 3.0), 3.0)
                anchors_f.append(dict(pos=[round(x, 2), round(y, 2), round(fp.z, 3)], normal=[round(a, 3) for a in nrm], tilt_deg=round(math.degrees(math.acos(min(1.0, abs(nrm[2])))), 1),
                                      free_height=round(ly['head'], 2), free_radius=round(fr, 2), flat_rms=round(rms, 4), flat_max=round(mx, 4), misses=miss))
log('anchors ceiling %d floor %d' % (len(anchors_c), len(anchors_f)))


def hist(vals, edges):
    h, _ = np.histogram(vals, bins=edges)
    return {('<%g' % edges[1]) if i == 0 else ('%g-%g' % (edges[i], edges[i + 1])): int(v) for i, v in enumerate(h)}


mx_c = np.array([a['flat_max'] for a in anchors_c]) if anchors_c else np.zeros(0)
R['ceiling_anchor_count'] = len(anchors_c)
R['floor_anchor_count'] = len(anchors_f)
R['flatness_radius_m'] = FLAT_R
R['ceiling_flat_max_residual_hist_m'] = hist(mx_c, [0, 0.02, 0.04, 0.06, 0.10, 0.20, 0.5, 5]) if len(mx_c) else {}
ok_def = [a for a in anchors_c if a['flat_max'] <= 0.05 and a['misses'] == 0 and a['free_length'] >= 0.8 and a['free_radius'] >= 0.5]
R['island_slot_candidates'] = dict(rule='flat_max <= 0.05 m over r=%.1f m, no missed rays, free_length >= 0.8, free_radius >= 0.5 (thresholds are mine, not agreed)' % FLAT_R,
                                   count=len(ok_def), by_tilt_deg=hist([a['tilt_deg'] for a in ok_def], [0, 5, 10, 20, 35, 90]) if ok_def else {})
mx_f = np.array([a['flat_max'] for a in anchors_f]) if anchors_f else np.zeros(0)
R['floor_flat_max_residual_hist_m'] = hist(mx_f, [0, 0.02, 0.04, 0.06, 0.10, 0.20, 0.5, 5]) if len(mx_f) else {}

# left-over pendants / spikes after stripping: ceiling and floor height against the median of a 1.5 m window (main layer = most headroom)
zc_grid, zf_grid = {}, {}
for (i, j), L in cols.items():
    ly = max(L, key=lambda q: q['head'])
    zc_grid[(i, j)] = ly['ceil']
    zf_grid[(i, j)] = ly['z']
w = int(round(0.75 / CELL))
pend, spike = 0, 0
pend_max = spike_max = 0.0
for (i, j), z in zc_grid.items():
    nb = [zc_grid[(i + a, j + b)] for a in range(-w, w + 1) for b in range(-w, w + 1) if (i + a, j + b) in zc_grid]
    d = np.median(nb) - z
    if d > 0.25:
        pend += 1
    pend_max = max(pend_max, d)
    nb = [zf_grid[(i + a, j + b)] for a in range(-w, w + 1) for b in range(-w, w + 1) if (i + a, j + b) in zf_grid]
    d = zf_grid[(i, j)] - np.median(nb)
    if d > 0.25:
        spike += 1
    spike_max = max(spike_max, d)
R['left_over_relief'] = dict(ceiling_columns_lower_than_1p5m_median_by_over_25cm=pend, max_ceiling_drop_m=round(pend_max, 2), floor_columns_higher_than_median_by_over_25cm=spike,
                             max_floor_rise_m=round(spike_max, 2), columns=len(zc_grid), note='window 1.5 m; ledges and gour rims count as floor rise, so this is an upper bound for left-over formation stubs')

# ------------------------------------------------------------------ irregularity checks
bm.faces.ensure_lookup_table()
areas, nrms = [], []
for f in bm.faces:
    areas.append(f.calc_area())
    nrms.append(f.normal[:])
areas = np.array(areas)
nrms = np.array(nrms)
tot = areas.sum()
wall = np.abs(nrms[:, 2]) < 0.5
az = np.degrees(np.arctan2(nrms[wall, 1], nrms[wall, 0])) % 90.0
wa = areas[wall]
bins = np.arange(0, 95, 5)
hw_, _ = np.histogram(az, bins=bins, weights=wa)
near_axis = float(wa[(az < 5) | (az > 85)].sum() / wa.sum())
ax3 = np.maximum.reduce([np.abs(nrms[:, 0]), np.abs(nrms[:, 1]), np.abs(nrms[:, 2])])
near3 = float(areas[ax3 > math.cos(math.radians(5))].sum() / tot)
R['axis_alignment'] = dict(area_m2=round(float(tot), 1), wall_area_m2=round(float(wa.sum()), 1), wall_azimuth_hist_5deg_bins_share=[round(float(v / hw_.sum()), 3) for v in hw_],
                           wall_share_within_5deg_of_axis=round(near_axis, 3), random_expectation=0.111,
                           all_faces_share_within_5deg_of_a_world_axis=round(near3, 3),
                           floor_ceiling_share_normal_within_5deg_of_vertical=round(float(areas[np.abs(nrms[:, 2]) > math.cos(math.radians(5))].sum() / tot), 3))


def resample(poly, step):
    q = np.vstack([poly, poly[:1]])
    seg = np.hypot(*(np.diff(q, axis=0).T))
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.arange(0, s[-1], step)
    return np.column_stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])]), s[-1]


def footprint_metrics(poly):
    pts, perim = resample(poly, 0.1)
    n = len(pts)
    # radius of curvature at 0.3 m scale: circumradius of triples 3 samples apart
    k = 3
    a, b, c = pts, np.roll(pts, -k, 0), np.roll(pts, -2 * k, 0)
    ab, bc, ca = np.hypot(*(b - a).T), np.hypot(*(c - b).T), np.hypot(*(a - c).T)
    cross = np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
    rad = ab * bc * ca / np.maximum(2 * cross, 1e-9)
    rad = np.where(cross < 1e-6, 1e3, rad)
    # collinear runs: longest stretch whose points all lie within 2 cm of the chord
    best_run = 0.0
    i = 0
    while i < n:
        j = i + 2
        while j < n + i and j - i < 400:
            ch = pts[j % n] - pts[i]
            L = np.hypot(*ch)
            idx = np.arange(i, j + 1) % n
            d = np.abs((pts[idx, 0] - pts[i, 0]) * ch[1] - (pts[idx, 1] - pts[i, 1]) * ch[0]) / max(L, 1e-9)
            if d.max() > 0.02:
                break
            j += 1
        best_run = max(best_run, 0.1 * (j - 1 - i))
        i += 5
    # polygon area, and the area of its smallest oriented bounding rectangle
    x, y = poly[:, 0], poly[:, 1]
    area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    obb = 1e18
    for t in np.radians(np.arange(0, 90, 1.0)):
        cs, sn = math.cos(t), math.sin(t)
        u = poly[:, 0] * cs + poly[:, 1] * sn
        v = -poly[:, 0] * sn + poly[:, 1] * cs
        obb = min(obb, (u.max() - u.min()) * (v.max() - v.min()))
    return dict(perimeter_m=round(float(perim), 1), area_m2=round(float(area), 1), obb_fill=round(float(area / obb), 3), longest_collinear_run_m=round(best_run, 2),
                curvature_radius_min_m=round(float(rad.min()), 3), curvature_radius_p05_m=round(float(np.percentile(rad, 5)), 3), curvature_radius_median_m=round(float(np.median(rad)), 2))


# footprints: rays from the room middle at three heights above the floor there
cx0, cy0 = float(np.mean([s['pos'][0] for s in sockets])), float(np.mean([s['pos'][1] for s in sockets]))
cand = [n for n in nodes.values() if n['ok']['S_w2']]
nn_ = min(cand, key=lambda n: math.hypot(n['x'] - cx0, n['y'] - cy0))
cx, cy = nn_['x'], nn_['y']
fz = float(np.median([n['z'] for n in cand]))       # the level most of the walkable floor is at (the rim walk), not the lake basin under the centre
R['footprint_reference'] = dict(centre=[round(cx, 2), round(cy, 2)], floor_z_median_walkable=round(fz, 2), basin_floor_z_at_centre=round(nn_['z'], 2))
foot = {}
for h in (0.5, 1.2, 2.0):
    poly, miss = [], 0
    for a in np.linspace(0, 2 * math.pi, 1440, endpoint=False):
        d = Vector((math.cos(a), math.sin(a), 0))
        loc, nn, idx, dist = tree.ray_cast(Vector((cx, cy, fz + h)), d)
        if loc is None:
            miss += 1
        else:
            poly.append((loc.x, loc.y))
    m = footprint_metrics(np.array(poly))
    m.update(rays_missed=miss, centre=[round(cx, 2), round(cy, 2)], z=round(fz + h, 2), note='star-shaped outline seen from the centre (ledges and pockets that are hidden from it are not in it)')
    foot['h=%.1f' % h] = m
R['footprint_irregularity'] = foot
R['proposed_limits_not_agreed'] = dict(curvature_radius_p05_m='>= 0.30', longest_collinear_run_m='<= 1.5', wall_share_within_5deg_of_axis='<= 0.20 (random is 0.111)', obb_fill='<= 0.80')
bm.free()

json.dump(R, open(os.path.join(OUT, 'shell.json'), 'w'), indent=1)
json.dump(dict(model=NAME, ceiling=anchors_c, floor=anchors_f), open(os.path.join(OUT, 'anchors.json'), 'w'))
log('json written')

# ------------------------------------------------------------------ renders (Workbench, back faces culled so outside the rock one looks into the room)
if DO_RENDER:
    try:
        sc = bpy.context.scene
        sc.render.engine = 'BLENDER_WORKBENCH'
        sc.render.resolution_x, sc.render.resolution_y = 1280, 800
        sh = sc.display.shading
        sh.light, sh.color_type = 'STUDIO', 'SINGLE'
        sh.single_color = (0.75, 0.7, 0.62)
        sh.show_backface_culling = True
        sc.display.render_aa = '8'
        for m in MATS:
            if m:
                m.use_backface_culling = True
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(cam)
        sc.camera = cam

        def shot(fn, loc, tgt, lens=28, ortho=None):
            cam.location = loc
            d = Vector(tgt) - Vector(loc)
            cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
            cam.data.type = 'ORTHO' if ortho else 'PERSP'
            if ortho:
                cam.data.ortho_scale = ortho
            cam.data.lens = lens
            cam.data.clip_start, cam.data.clip_end = 0.05, 200
            sc.render.filepath = os.path.join(OUT, fn)
            bpy.ops.render.render(write_still=True)

        shot('view_plan.png', (cx, cy, 40), (cx, cy, 0), ortho=40)
        s0 = sockets[0]
        hv = Vector(s0['heading_out'])
        eye = Vector(s0['pos']) - hv * 1.5 + Vector((0, 0, 1.6))
        shot('view_from_socket1.png', eye, (cx, cy, fz + 3.0), lens=22)
        a = anchors_c[len(anchors_c) // 2] if anchors_c else None
        if a:
            p = Vector(a['pos'])
            shot('view_ceiling_closeup.png', p - Vector((0, 0, 0.45)) + Vector((0.4, 0, 0)), p, lens=24)
        shot('view_side_cut.png', (cx, cy - 60, fz + 2), (cx, cy, fz + 2), ortho=40)
        log('renders written')
    except Exception as ex:
        log('render failed: %r' % ex)
log('DONE')
