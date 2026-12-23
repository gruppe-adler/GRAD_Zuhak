"""New tunnel rooms from the three Tripo reference models (2026-12-21): structure only, props are separate models.
Builds one room per run: tunnel-kit structure (SkewRoom booleans, same openings and joints as the installed rooms) ->
low-frequency deformation (no flat floor / ceiling, irregular walls) -> HIGH mesh (subdivided + fine rock relief) and LOW mesh
(decimated to the budget, openings untouched) -> UV1 tiling box charts (real-world 1.6 m per texture repeat), UV2 unique atlas ->
baked tangent normal + AO (NMO, DirectX) and a procedural layer MASK (RGB = layers 2/3/4) -> LOD1/LOD2, UTM_ collider, FBX
-> checks (inside rays: leaks and back faces, openings unchanged, slot triangle counts) -> pictures.

  blender --factory-startup -b --python-exit-code 1 --python rn_build.py
  env: RN_ROOM = alcove | dwelling        (default alcove)
       RN_OUT  = output root (default C:/Users/nomisum/Documents/Shashpul_rooms_new)  - never inside the addon
       RN_QUICK=1  quick test (subdiv 1, 1024 px, 4 samples)
       RN_LOD0 = LOD0 triangle target (default alcove 26000 / dwelling 32000)
       RN_NMO  = NMO resolution (default 4096), RN_SUB = subdivision cuts of the high mesh (default 2)
"""
import bpy, bmesh, os, sys, json, math, random, struct, time
import numpy as np
from mathutils import Vector, Matrix, noise, kdtree
from mathutils.bvhtree import BVHTree

E = os.environ.get
ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
ROOT = E('RN_OUT', r"C:\Users\nomisum\Documents\Shashpul_rooms_new")
ROOM = E('RN_ROOM', 'alcove')
QUICK = E('RN_QUICK', '0') == '1'
T0 = time.time()
REPORT = {'room': ROOM, 'quick': QUICK}


def log(m):
    print('[%6.1fs] %s' % (time.time() - T0, m), flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
SKEW_NORUN = True
ROOMS_NORUN = True
CL_NORUN = True
exec(open(os.path.join(ADDON, "Docs", "blender", "tunnelkit_build_rooms_skew.py"), encoding="utf-8").read(), globals())
exec(open(os.path.join(ADDON, "Docs", "blender", "rooms_new", "rn_rooms.py"), encoding="utf-8").read(), globals())
exec(open(os.path.join(ADDON, "Docs", "blender", "rooms_new", "rn_layers.py"), encoding="utf-8").read(), globals())
OUT = os.path.join(ROOT, ROOM + ('_quick' if QUICK else ''))      # AFTER the kit exec: it has an OUT of its own (inside the addon)
os.makedirs(OUT, exist_ok=True)
log('kit loaded')

NMO_RES = int(E('RN_NMO', '1024' if QUICK else '4096'))
MASK_RES = 1024 if QUICK else 2048
SUB = int(E('RN_SUB', '1' if QUICK else '2'))
LOD0_TARGET = int(E('RN_LOD0', {'alcove': 26000, 'dwelling': 32000}[ROOM]))
SAMPLES = 4 if QUICK else 32
UV_K = 1.0 / UV1_M_PER_UNIT      # UV1 = metres / 90, the unit of the tan sandstone cliffs (see rn_layers.py)
LOD1_R, LOD2_R = 0.5, 0.25
SOCKET_FREEZE = (1.45, 2.0)     # nothing is deformed this close behind a joint (the doorway tube's skin must stay level with the wall round it)
DEC_PIN = {0: (0.3, 0.55), 1: (0.12, 0.35), 2: (0.12, 0.35)}      # the decimation keeps the joint ring (sleeve + tongue) exact; LOD1/2 only the ring itself     # along-axis behind the joint: untouched up to here, blended in by here

room, spec = ROOMS[ROOM]()
piece = room.build()
sockets = [(pos.copy(), out.copy()) for pos, out, cls in piece.sockets]
log('structure built: %d sockets' % len(sockets))
objs = finish(piece)
mid = objs[0]
empties = [o for o in objs if o.type == 'EMPTY']
for o in objs:
    if o.type == 'MESH' and o is not mid:
        bpy.data.objects.remove(o)
mid.name = ROOM + '_mid'
if getattr(spec, 'door', None):
    # memory point 'door': centre of the threshold, arrow (local +Z) laid along +Y and turned out, like the sockets' empties
    dd = spec.door
    de = bpy.data.objects.new('door', None)
    de.empty_display_type = 'SINGLE_ARROW'
    de.empty_display_size = 0.6
    de.location = Vector(dd['pos'])
    de.rotation_euler = (math.radians(-90), 0, math.atan2(-dd['out'][0], dd['out'][1]))
    bpy.context.scene.collection.objects.link(de)
    empties.append(de)

NAME = room.name
log('kit mesh (mid): %d tris' % len(mid.data.polygons))
REPORT['mid_tris'] = len(mid.data.polygons)


if E('RN_STOP') == 'mid':
    vs = [v.co.copy() for v in mid.data.vertices]
    for si, (pos, out) in enumerate(sockets):
        hist = {}
        for p in vs:
            rel = p - pos
            a = rel.dot(out)
            lat = math.hypot(rel.x - out.x * a, rel.y - out.y * a)
            if lat < 1.7:
                k = round(a * 2) / 2
                hist[k] = hist.get(k, 0) + 1
        print('SOCKET', si, tuple(pos), tuple(out), sorted(hist.items()), flush=True)
    print('TOTAL verts', len(vs), 'tris', len(mid.data.polygons), flush=True)
    _b = bmesh.new(); _b.from_mesh(mid.data)
    print('NONMANIFOLD edges', sum(1 for e in _b.edges if not e.is_manifold), 'boundary', sum(1 for e in _b.edges if e.is_boundary), 'loose verts', sum(1 for v in _b.verts if not v.link_edges), flush=True)
    _b.free()
    if ROOM == 'dwelling':
        for pg in mid.data.polygons:
            c = pg.center
            if math.hypot(c.x - 0.3, c.y + 0.2) < 0.7 and -0.3 < c.z < 0.1:
                print('PIT', tuple(round(x, 2) for x in c), 'nz', round(pg.normal.z, 2), flush=True)
    sys.exit(0)

# ---------------------------------------------------------------------------------------------------------------------
# pin weight: 0 = untouched. Every socket's doorway tube (wall to joint plus a margin) stays exactly where the kit put it.

def sm(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def zone_w(p, near, far, lat_full=1.6):
    """0 = in the zone (frozen / kept), 1 = free. Zone: from 'near' metres behind each joint to everything in front of it, 1.6 m to the sides"""
    w = 1.0
    for pos, out in sockets:
        rel = p - pos
        a = rel.dot(out)
        lat = math.hypot(rel.x - out.x * a, rel.y - out.y * a)
        wa = sm((-a - near) / (far - near)) if a < 0 else 0.0
        wl = sm((lat - lat_full) / 0.6)
        wz = sm((rel.z - 3.0) / 0.5)
        w = min(w, max(wa, wl, wz))
    return w


def flue_dist(p):
    """distance of p from the flue's centre line (inf when there is none)"""
    if not spec.flue:
        return 1e9
    pts = [Vector(q) for q in spec.flue['points']]
    best = 1e9
    for a_, b_ in zip(pts[:-1], pts[1:]):
        ab = b_ - a_
        t = max(0.0, min(1.0, (p - a_).dot(ab) / max(ab.length_squared, 1e-9)))
        best = min(best, (p - (a_ + ab * t)).length)
    return best


_SCR = getattr(spec, 'screen', None)
if _SCR:
    _SCR_C = Vector((_SCR['c'][0], _SCR['c'][1], 0.0))
    _SCR_O = Vector((_SCR['out'][0], _SCR['out'][1], 0.0))
    _SCR_A = Vector((_SCR['across'][0], _SCR['across'][1], 0.0))      # the profile's x axis
    _pr = list(_SCR['profile'])
    _SCR_SEG = list(zip(_pr, _pr[1:] + _pr[:1]))          # closed: the floor under the screen too


def screen_w(p):
    """0 = kept as cut: the mouth's reveal round the screen plane (the frame prop and its plastic laps sit on it), blended out by 0.45 m"""
    if not _SCR:
        return 1.0
    rel = p - _SCR_C
    dd = abs(rel.dot(_SCR_O) - _SCR['d_screen'])
    if dd > 0.45:
        return 1.0
    uu = rel.dot(_SCR_A)
    best = 1e9
    for (ax, az), (bx, bz) in _SCR_SEG:
        ex, ez = bx - ax, bz - az
        t = max(0.0, min(1.0, ((uu - ax) * ex + (p.z - az) * ez) / max(ex * ex + ez * ez, 1e-9)))
        best = min(best, math.hypot(uu - ax - ex * t, p.z - az - ez * t))
    if best > 0.6:
        return 1.0
    return max(sm((dd - 0.12) / 0.33), sm((best - 0.25) / 0.35))


def pin_w(p):
    # the bored flue stays exactly as cut: its wall must not be pushed outwards (the stove pipe fills it, light-tight)
    return min(zone_w(p, *SOCKET_FREEZE), sm((flue_dist(p) - 0.24) / 0.4), screen_w(p))


def dec_w(p, lod=0):
    return min(zone_w(p, *DEC_PIN[lod]), sm((flue_dist(p) - 0.2) / 0.1), screen_w(p))


def smooth_normals(bm, iters=2):
    bm.normal_update()
    vn = {v: v.normal.copy() for v in bm.verts}
    for _ in range(iters):
        nxt = {}
        for v in bm.verts:
            s = vn[v].copy()
            for e in v.link_edges:
                s += vn[e.other_vert(v)]
            nxt[v] = s.normalized() if s.length > 1e-9 else vn[v]
        vn = nxt
    return vn


# ---------------------------------------------------------------------------------------------------------------------
# exterior test: a face is interior if a ray from just in front of it hits the model within 40 m (any of 6 directions in its hemisphere)

def classify_exterior(bm_or_obj_bm):
    bm = bm_or_obj_bm
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    out = []
    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        t = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized()
        bt = n.cross(t)
        dirs = [n] + [(n * 0.7 + (t * math.cos(a) + bt * math.sin(a)) * 0.7).normalized() for a in (0.3, 1.45, 2.6, 3.7, 4.9)]
        p = c + n * 0.02
        out.append(not any(tree.ray_cast(p, d, 40.0)[0] is not None for d in dirs))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# 1. low-frequency deformation of the kit mesh: no flat floor, no flat ceiling, irregular walls. All moves along the vertex normal; the
#    normal points into the air on the inside and out of the rock on the outside, so a negative d is always INTO the rock.

SEED = {'alcove': 11, 'dwelling': 23}[ROOM]
rnd = random.Random(SEED)
OFF = Vector((rnd.uniform(0, 400), rnd.uniform(0, 400), rnd.uniform(0, 400)))


def nz_(p, f, o=0.0):
    return noise.noise(p * f + OFF + Vector((o, o * 0.7, o * 1.3)))


def ridged(p, f):
    return 1.0 - abs(nz_(p, f, 7.0)) * 2.0       # 0..1, sharp creases


def pebble(p):
    """conglomerate: pebbles of 4-7 cm standing up to 3.5 cm out of the face, in bands and patches (HIGH mesh only, goes into the bake)"""
    dens = sm((nz_(Vector((p.x * 0.25, p.y * 0.25, p.z * 0.95)), 1.0) + 0.05) * 2.2)
    if dens <= 0.0:
        return 0.0
    ds, cps = noise.voronoi(p * 7.0 + OFF, distance_metric='DISTANCE', exponent=2.5)
    cp = cps[0]
    h = (math.sin(cp[0] * 12.9898 + cp[1] * 78.233 + cp[2] * 37.719) * 43758.5453) % 1.0
    if h > 0.6 * dens:
        return 0.0
    rad = 0.28 + 0.2 * ((h * 7.13) % 1.0)
    t = 1.0 - ds[0] / rad
    if t <= 0.0:
        return 0.0
    return 0.035 * dens * math.sqrt(t) * (0.6 + 0.4 * ((h * 3.7) % 1.0))


def deform(bm, ext, fine):
    """fine=False: the shape that stays in the low mesh. fine=True: extra relief for the HIGH mesh only (on top of the same shape)"""
    bm.normal_update()
    vn = smooth_normals(bm, 1)
    ev = {}
    for f, e in zip(bm.faces, ext):
        for v in f.verts:
            ev[v] = ev.get(v, 0) + (1 if e else 0)
    moved = 0.0
    for v in bm.verts:
        p = v.co.copy()
        w = pin_w(p)
        if w <= 0.0:
            continue
        n = vn[v]
        exterior = ev.get(v, 0) > 0 and ev.get(v, 0) >= len(v.link_faces) * 0.5
        d = 0.0
        if not fine:
            if exterior:
                if n.z > 0.6:         # terrace tops, the cliff's top (buried in the terrain)
                    d = 0.10 * nz_(p, 0.7) + 0.05 * nz_(p, 1.9, 3.0)
                else:                 # the cliff face: blocky relief cut into the rock, strata steps
                    # relief cut into the rock, at most 0.45 m: the shell is 0.6 m thick (the old 0.65 m pushed the underside up through the floor);
                    # the big shapes of the facade are the rock blocks added in the room, not this noise. The underside is buried: left alone.
                    d = 0.0 if n.z < -0.6 else -(0.04 + 0.22 * (0.5 + 0.5 * ridged(p, 0.5)) + 0.09 * (0.5 + 0.5 * ridged(p, 1.25)) + 0.05 * (0.5 + 0.5 * nz_(p, 1.6)))
                    if n.z >= -0.6:
                        d -= 0.05 * sm(abs(((p.z / 0.9 + 1.8 * nz_(p, 0.35, 2.0)) % 1.0) - 0.5) * 4.0 - 0.7)
                    d *= getattr(spec, 'ext_scale', 1.0)          # dwelling v2: the sculpted face slab carries the big shapes
            elif n.z > 0.6:           # floor and ledge tops: gently uneven, humps and hollows
                d = 0.055 * nz_(p, 0.55) + 0.025 * nz_(p, 1.7, 5.0)
            elif n.z < -0.6:          # ceiling: pushed up into the rock in broad domes, never down
                d = -(0.05 + 0.13 * (0.5 + 0.5 * nz_(p, 0.6)) + 0.04 * (0.5 + 0.5 * ridged(p, 1.4)))
            else:                     # walls
                d = -(0.03 + 0.09 * (0.5 + 0.5 * nz_(p, 0.75)) + 0.04 * (0.5 + 0.5 * ridged(p, 1.8)))
        else:
            if exterior and n.z <= 0.6:
                d = -(0.022 * (0.5 + 0.5 * ridged(p, 2.2)) + 0.012 * nz_(p, 9.0) + 0.005 * nz_(p, 26.0))
                if getattr(spec, 'pebbles', False):
                    d += pebble(p)
            elif n.z > 0.6:
                d = 0.008 * nz_(p, 7.0) + 0.004 * nz_(p, 21.0)
            else:
                d = -(0.018 * (0.5 + 0.5 * ridged(p, 2.2)) + 0.009 * (0.5 + 0.5 * nz_(p, 8.5)) + 0.005 * nz_(p, 27.0))
        v.co = p + n * d * w
        moved = max(moved, abs(d * w))
    bm.normal_update()
    return moved


def round_corners(bm, iters=8, lam=0.55, angle=28.0, max_move=0.16, skip=None):
    """every wall-floor, wall-ceiling, niche and pillar edge turned into a rounded one: vertices on or next to a crease are relaxed towards their
    neighbours (Laplacian), more where the crease is sharper; nothing within the opening zone moves"""
    bm.normal_update()
    start = {v: v.co.copy() for v in bm.verts}
    sharp = set()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(angle):
            sharp.update(e.verts)
    ring = set(sharp)
    for _ in range(2):
        ring |= {e.other_vert(v) for v in ring for e in v.link_edges}
    if skip:
        ring -= skip                               # e.g. the dwelling's outer cliff face: its fracture edges stay crisp
    free = {v: pin_w(v.co) for v in ring}
    for _ in range(iters):
        new = {}
        for v in ring:
            if free[v] <= 0.0 or not v.link_edges:
                continue
            avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            k = lam * free[v] * (1.0 if v in sharp else 0.6)
            new[v] = v.co.lerp(avg, k)
        for v, p in new.items():
            d = p - start[v]
            if d.length > max_move:
                p = start[v] + d.normalized() * max_move
            v.co = p
    bm.normal_update()
    return len(ring)


def refine_exterior(bm, ext, edge=0.5):
    """the cliff face of the dwelling is seen: its big flat outer triangles get cut down to about 0.5 m"""
    for _ in range(6):
        bm.faces.ensure_lookup_table()
        es = {e for f, x in zip(bm.faces, ext) if x for e in f.edges if e.calc_length() > edge}
        if not es:
            break
        bmesh.ops.subdivide_edges(bm, edges=list(es), cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.faces.ensure_lookup_table()
        ext = classify_exterior(bm)
    return ext


def deform_safe(bm, ext, fine):
    """deform(), then every triangle that folded over (normal turned more than ~70 degrees) goes back, with its neighbours halfway"""
    bm.normal_update()
    before = {f: f.normal.copy() for f in bm.faces}
    start = {v: v.co.copy() for v in bm.verts}
    mv_ = deform(bm, ext, fine)
    n_reverted = 0
    for _ in range(6):
        bm.normal_update()
        bad = {v for f, n0 in before.items() if f.is_valid and f.calc_area() > 1e-9 and f.normal.dot(n0) < 0.35 for v in f.verts}
        if not bad:
            break
        ring = {e.other_vert(v) for v in bad for e in v.link_edges} - bad
        for v in bad:
            v.co = start[v]
        for v in ring:
            v.co = start[v].lerp(v.co, 0.5)
        n_reverted += len(bad)
    bm.normal_update()
    log('deform(fine=%s): %d vertex reverts after folds' % (fine, n_reverted))
    return mv_


bm = bmesh.new()
bm.from_mesh(mid.data)
bm.faces.ensure_lookup_table()
ext0 = classify_exterior(bm)
if ROOM == 'dwelling':
    ext0 = refine_exterior(bm, ext0)
log('mid: %d exterior faces of %d' % (sum(ext0), len(ext0)))
if E('RN_DBGPIT'):
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        if math.hypot(c.x - 0.3, c.y + 0.1) < 0.45 and c.z < 0.0 and f.normal.z < 0.3:
            print('PITB', tuple(round(x, 2) for x in c), 'n', tuple(round(x, 2) for x in f.normal), 'area', round(f.calc_area(), 3), 'ext', ext0[f.index], flush=True)
orig_pos = {v.index: v.co.copy() for v in bm.verts}
mv = deform_safe(bm, ext0, False)
_skip = None
if getattr(spec, 'crisp_exterior', False):
    bm.faces.ensure_lookup_table()
    _skip = {v for f, e in zip(bm.faces, ext0) if e for v in f.verts}
nr = round_corners(bm, skip=_skip)
log('corners rounded (%d vertices relaxed)' % nr)
REPORT['corner_round_verts'] = nr
log('mid deformed (max move %.3f m)' % mv)
bm.to_mesh(mid.data)
mid.data.update()
if E('RN_DBGPIT'):
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        if math.hypot(c.x - 0.3, c.y + 0.1) < 0.45 and c.z < -0.05:
            print('PITD', tuple(round(x, 2) for x in c), 'n', tuple(round(x, 2) for x in f.normal), 'area', round(f.calc_area(), 3), flush=True)
shape_bm = bm.copy()                           # the deformed shape, source of the HIGH mesh
bm.free()
REPORT['mid_max_move'] = round(mv, 4)


# ---------------------------------------------------------------------------------------------------------------------
# 2. HIGH mesh

def make_high():
    hb = shape_bm.copy()
    hb.faces.ensure_lookup_table()
    ext = classify_exterior(hb)
    # an interior surface that is only a thin skin must not be thinned: only subdivide
    bmesh.ops.subdivide_edges(hb, edges=hb.edges[:], cuts=SUB, use_grid_fill=True)
    hb.faces.ensure_lookup_table()
    ext_sub = classify_exterior(hb)
    mv = deform_safe(hb, ext_sub, True)
    me = bpy.data.meshes.new(ROOM + '_HIGH')
    hb.to_mesh(me)
    hb.free()
    ob = bpy.data.objects.new(ROOM + '_HIGH', me)
    bpy.context.scene.collection.objects.link(ob)
    log('high: %d tris, fine relief max %.3f m' % (len(me.polygons), mv))
    REPORT.update(high_tris=len(me.polygons), high_fine_max=round(mv, 4))
    return ob


high = make_high()
shape_bm.free()


# ---------------------------------------------------------------------------------------------------------------------
# 3. LOW mesh: decimate to the budget; the doorway tubes are protected through a vertex group

def decimate(ob, target_tris, nm, protect=True, lod=0):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = nm
    bpy.context.scene.collection.objects.link(c)
    n0 = len(c.data.polygons)
    if protect:
        vg = c.vertex_groups.new(name='pin')
        fp_ = getattr(spec, 'fire', None)
        for v in c.data.vertices:
            wv_ = 1.0 - dec_w(v.co, lod)
            if fp_ is not None and lod == 0 and math.hypot(v.co.x - fp_[0], v.co.y - fp_[1]) < 0.95 and v.co.z < 0.2:
                wv_ = 1.0                  # the fire bowl keeps its triangles (collapsing its shallow floor turned faces over)
            vg.add([v.index], wv_, 'REPLACE')
    mod = c.modifiers.new('dec', 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = min(1.0, target_tris / n0)
    if protect:
        mod.vertex_group = 'pin'
        mod.vertex_group_factor = 10.0
        mod.invert_vertex_group = E('RN_INV', '1') == '1'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(c.evaluated_get(dg))
    me.name = nm
    old = c.data
    c.modifiers.clear()
    if protect:
        c.vertex_groups.clear()
    c.data = me
    bpy.data.meshes.remove(old)
    return c


low = decimate(mid, LOD0_TARGET, NAME + '_LOD0')
log('low: %d tris (target %d)' % (len(low.data.polygons), LOD0_TARGET))


def pins_moved(ob, lod=0):
    """how far the vertices of the pinned zone ended up from the kit's: the nearest original vertex of the zone"""
    kd = kdtree.KDTree(len(mid.data.vertices))
    zone = []
    for v in mid.data.vertices:
        if dec_w(v.co, lod) <= 0.0:
            kd.insert(v.co, v.index)
            zone.append(v.co)
    kd.balance()
    tree = BVHTree.FromObject(mid, bpy.context.evaluated_depsgraph_get())
    worst, n, surf = 0.0, 0, 0.0
    for v in ob.data.vertices:
        if dec_w(v.co, lod) <= 0.0:
            n += 1
            d = kd.find(v.co)[2]
            worst = max(worst, d)
            loc = tree.find_nearest(v.co)[0]
            if loc is not None:
                surf = max(surf, (loc - v.co).length)
    REPORT['pin_max_off_surface'] = round(surf, 5)
    log('opening zone: farthest low vertex from the kit surface %.5f m' % surf)
    return worst, n


if E('RN_DBGPIT'):
    for pg in low.data.polygons:
        c = pg.center
        if math.hypot(c.x - 0.3, c.y + 0.1) < 0.45 and c.z < -0.05 and pg.normal.z < 0.3:
            print('PITL', tuple(round(x, 2) for x in c), 'n', tuple(round(x, 2) for x in pg.normal), 'area', round(pg.area, 3), flush=True)
w, n = pins_moved(low)
log('opening zone: %d low verts inside, farthest from a kit vertex %.4f m' % (n, w))
REPORT.update(pin_verts=n, pin_max_off_kit_vertex=round(w, 5))

def flipped_faces(ob, ref):
    tree = BVHTree.FromObject(ref, bpy.context.evaluated_depsgraph_get())
    b = bmesh.new()
    b.from_mesh(ob.data)
    b.normal_update()
    n = 0
    for f in b.faces:
        hit = tree.find_nearest(f.calc_center_median())
        if hit[0] is not None and hit[1].dot(f.normal) < -0.2:
            n += 1
    b.free()
    return n


REPORT['lod0_flipped_faces_vs_kit_mesh'] = flipped_faces(low, mid)


def fix_flipped(ob, ref):
    """decimation can leave a triangle wound the wrong way round (e.g. in the shallow fire bowl): turn every one that points against the
    surface it was made from, and say how many"""
    tree = BVHTree.FromObject(ref, bpy.context.evaluated_depsgraph_get())
    b = bmesh.new()
    b.from_mesh(ob.data)
    b.normal_update()
    bad = []
    for f in b.faces:
        hit = tree.find_nearest(f.calc_center_median())
        if hit[0] is not None and hit[1].dot(f.normal) < -0.2:
            bad.append(f)
    if bad:
        bmesh.ops.reverse_faces(b, faces=bad)
        b.to_mesh(ob.data)
        ob.data.update()
    b.free()
    return len(bad)


REPORT['lod0_flipped_faces_fixed'] = fix_flipped(low, mid)
log('flipped low faces turned back: %d (against the kit surface before: %d)' % (REPORT['lod0_flipped_faces_fixed'], REPORT['lod0_flipped_faces_vs_kit_mesh']))
log('low faces turned against the kit surface: %d' % REPORT['lod0_flipped_faces_vs_kit_mesh'])

# material slots, exterior flags and vertex colour on the low mesh
lb = bmesh.new()
lb.from_mesh(low.data)
lb.faces.ensure_lookup_table()
ext = classify_exterior(lb)
REPORT['lod0_interior_tris'] = sum(1 for e in ext if not e)
REPORT['lod0_exterior_tris'] = sum(1 for e in ext if e)
log('low: interior %d / exterior %d' % (REPORT['lod0_interior_tris'], REPORT['lod0_exterior_tris']))


# ---------------------------------------------------------------------------------------------------------------------
# 4. UV1: tiling box charts on smoothed normals, a random offset per chart; Col

def flip_u(a, sgn):
    """True when planar (u, v) of this axis pair would mirror the surface seen from outside"""
    return sgn > 0 if a == 1 else sgn < 0


EXT_UV2 = 0.3 if ROOM == 'alcove' else 1.0       # the alcove's outer shell is underground and never seen: a smaller share of the atlas


def uv_all(bm, ext):
    """charts: connected faces with one dominant axis of the smoothed normal (and the same interior/exterior class). UV1 = tiling
    planar projection with a random offset per chart; UV2 = the same charts at metre scale (packed afterwards)"""
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    vn = smooth_normals(bm, 3)
    axis = []
    for f, e in zip(bm.faces, ext):
        s_ = sum((vn[v] for v in f.verts), Vector())
        a = max(range(3), key=lambda i: abs(s_[i]))
        axis.append((a, 1 if s_[a] > 0 else -1, e))
    # majority filter: a face whose neighbours (two or more) agree on another axis joins them (no one-triangle charts)
    for _ in range(3):
        new_axis = list(axis)
        for f in bm.faces:
            cnt = {}
            for e in f.edges:
                for h in e.link_faces:
                    if h is not f and axis[h.index][2] == axis[f.index][2]:
                        cnt[axis[h.index][:2]] = cnt.get(axis[h.index][:2], 0) + 1
            best = max(cnt.items(), key=lambda kv: kv[1], default=None)
            if best and best[1] >= 2 and best[0] != axis[f.index][:2]:
                new_axis[f.index] = best[0] + (axis[f.index][2],)
        axis = new_axis
    # 2026-12-22 (Workbench: stretched stripes on the bench fronts and the doorway reveal): on rounded edges the SMOOTHED normal
    # still points up, so steep faces got the top-down projection. A face more than ~63 deg off its chart axis takes the axis of
    # its own normal (RN_UV_STRETCH = the |cos| limit, 0 = off)
    lim_ = float(E('RN_UV_STRETCH', '0.45'))
    nfix = 0
    for f in bm.faces:
        a, sgn, e = axis[f.index]
        if abs(f.normal[a]) < lim_:
            a2 = max(range(3), key=lambda i: abs(f.normal[i]))
            axis[f.index] = (a2, 1 if f.normal[a2] > 0 else -1, e)
            nfix += 1
    log('uv1 stretch fix: %d faces moved to their own axis' % nfix)
    chart = [-1] * len(bm.faces)
    k = 0
    for f in bm.faces:
        if chart[f.index] >= 0:
            continue
        stack = [f]
        chart[f.index] = k
        while stack:
            g = stack.pop()
            for e in g.edges:
                for h in e.link_faces:
                    if chart[h.index] < 0 and axis[h.index] == axis[g.index]:
                        chart[h.index] = k
                        stack.append(h)
        k += 1
    r = random.Random(SEED + 99)
    # UV1 offset per (axis, sign, class), NOT per chart: faces of one projection direction share one continuous UV, so no per-triangle patchwork
    axis_off = {(a_, s_, e_): (r.uniform(0, 9.7), r.uniform(0, 9.7)) for a_ in range(3) for s_ in (-1, 1) for e_ in (False, True)}
    uv1 = bm.loops.layers.uv.verify()
    uv2 = bm.loops.layers.uv.new('UVMask')
    col = bm.loops.layers.color[0] if bm.loops.layers.color else bm.loops.layers.color.new('Col')
    for f in bm.faces:
        a, sgn, e = axis[f.index]
        ua, va = [(1, 2), (0, 2), (0, 1)][a]
        fl = -1.0 if flip_u(a, sgn) else 1.0
        o = axis_off[(a, sgn, e)]
        for l in f.loops:
            co = l.vert.co
            l[uv1].uv = (co[ua] * UV_K * fl + o[0], co[va] * UV_K + o[1])
            sc_ = EXT_UV2 if e else 1.0
            l[uv2].uv = (co[ua] * fl * sc_ * 0.1, co[va] * sc_ * 0.1)       # 10 units per metre: metres/10
            l[col] = (0.0, 1.0, 1.0, 1.0) if e else (1.0, 1.0, 1.0, 1.0)
        f.material_index = 1 if e else 0
    return k


me_low = low.data
for nm_ in list(me_low.uv_layers.keys()):
    me_low.uv_layers.remove(me_low.uv_layers[nm_])
slot_idx = [1 if e else 0 for e in ext]
nch = uv_all(lb, ext)
lb.to_mesh(me_low)
lb.free()
log('charts: %d' % nch)
REPORT['uv_charts'] = nch
me_low.uv_layers[0].name = 'UVMap'
SLOT_NAMES = [NAME + '_Shell', NAME + '_Outer']
me_low.materials.clear()
for nm_, colr in zip(SLOT_NAMES, ((0.46, 0.35, 0.24, 1), (0.3, 0.3, 0.26, 1))):
    m = bpy.data.materials.new(nm_)
    m.diffuse_color = colr
    me_low.materials.append(m)
n_sharp = sum(1 for e in me_low.edges if e.use_edge_sharp)
for p, si in zip(me_low.polygons, slot_idx):
    p.material_index = si
    p.use_smooth = True
for e in me_low.edges:
    e.use_edge_sharp = False          # the mask graph reads the shading normal: sharp edges / flat faces would make it constant per triangle
log('sharp edges cleared: %d of %d, smooth polys %d of %d' % (n_sharp, len(me_low.edges), sum(1 for p in me_low.polygons if p.use_smooth), len(me_low.polygons)))
me_low.uv_layers.active = me_low.uv_layers['UVMask']
low.data.update()

# pack the UV2 charts (uniform scale, so one texel density over the whole mesh; exterior charts were pre-scaled)
bpy.context.view_layer.objects.active = low
for o in bpy.context.view_layer.objects:
    o.select_set(o is low)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
try:
    bpy.ops.uv.select_all(action='SELECT')
except Exception:
    pass
bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.003 if NMO_RES >= 2048 else 0.008, shape_method='CONCAVE' if not QUICK else 'AABB')
bpy.ops.object.mode_set(mode='OBJECT')
uvd = np.zeros(len(me_low.loops) * 2, np.float32)
me_low.uv_layers['UVMask'].data.foreach_get('uv', uvd)
uvd = uvd.reshape(-1, 2)
cover = 0.0
tri_area_uv = 0.0
for p in me_low.polygons:
    pts = [uvd[li] for li in p.loop_indices]
    for i in range(1, len(pts) - 1):
        tri_area_uv += abs((pts[i][0] - pts[0][0]) * (pts[i + 1][1] - pts[0][1]) - (pts[i + 1][0] - pts[0][0]) * (pts[i][1] - pts[0][1])) / 2
REPORT['uv2_used_fraction'] = round(float(tri_area_uv), 3)
REPORT['uv2_min_max'] = [round(float(uvd.min()), 3), round(float(uvd.max()), 3)]
log('UV2 packed: %.0f %% of the atlas covered by faces, range %s' % (tri_area_uv * 100, REPORT['uv2_min_max']))


# ---------------------------------------------------------------------------------------------------------------------
# 6. bake: normal (DirectX G) + AO from the high mesh; layer mask from a procedural graph

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dt in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            if any(d.type == dt for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == dt
                sc.cycles.device = 'GPU'
                log('bake device: ' + dt)
                break
        except Exception:
            continue
except Exception as ex:
    log('no GPU: %r' % ex)
sc.cycles.samples = SAMPLES


def bake_image(nm, res, fill, cs='Non-Color'):
    im = bpy.data.images.new(nm, res, res, float_buffer=False)
    im.generated_color = fill
    im.colorspace_settings.name = cs
    return im


nrm_img = bake_image('rn_nrm', NMO_RES, (0.5, 0.5, 1.0, 1.0))
ao_img = bake_image('rn_ao', NMO_RES, (1.0, 1.0, 1.0, 1.0))
mask_img = bake_image('rn_mask', MASK_RES, (0.0, 0.0, 0.0, 1.0))
dirt_img = bake_image('rn_dirt', (4096 if (ROOM == 'dwelling' and not QUICK) else MASK_RES), (0.0, 0.0, 0.0, 1.0))


def bake_mat(nm, img):
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMask'
    nt.links.new(uvn.outputs['UV'], tex.inputs['Vector'])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    nt.nodes.active = tex
    return m, nt, tex, em


def assign_all(ob, m):
    for i in range(len(ob.data.materials)):
        ob.data.materials[i] = m


orig_mats = list(low.data.materials)
bpy.ops.object.select_all(action='DESELECT')
high.select_set(True)
low.select_set(True)
bpy.context.view_layer.objects.active = low

m_n, nt_n, tex_n, _ = bake_mat('rn_bake_n', nrm_img)
assign_all(low, m_n)
t1 = time.time()
bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, use_clear=False, margin=8, margin_type='EXTEND',
                    normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z',
                    cage_extrusion=0.12, max_ray_distance=0.4)
log('normal baked in %.0f s' % (time.time() - t1))
# --- AO: per vertex by ray casting against the low mesh (hemisphere, 1.2 m, 40 rays), then baked as an attribute. The Cycles AO bake gave pure black /
#     white triangles on this mesh (seen 2026-12-22 in the NMO alpha), so it is not used.
t1 = time.time()
low_bm = bmesh.new()
low_bm.from_mesh(low.data)
low_bm.normal_update()
low_tree = BVHTree.FromBMesh(low_bm)
rng_ao = random.Random(SEED + 5)
dirs_ao = []
for i in range(40):                      # cosine-weighted hemisphere samples (z up)
    u1, u2 = (i + 0.5) / 40.0, (i * 0.618034) % 1.0
    r_ = math.sqrt(u1)
    dirs_ao.append(Vector((r_ * math.cos(2 * math.pi * u2), r_ * math.sin(2 * math.pi * u2), math.sqrt(max(0.0, 1 - u1)))))
ao_vals = []
for v in low_bm.verts:
    n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
    t_ = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))).normalized()
    b_ = n.cross(t_)
    rot_ = rng_ao.uniform(0, 6.283)
    cr, sr = math.cos(rot_), math.sin(rot_)
    org = v.co + n * 0.015
    occ = 0.0
    for d in dirs_ao:
        dx, dy = d.x * cr - d.y * sr, d.x * sr + d.y * cr
        w = t_ * dx + b_ * dy + n * d.z
        h = low_tree.ray_cast(org, w, 1.2)
        if h[0] is not None:
            occ += 1.0 - h[3] / 1.2
    ao_vals.append(max(0.0, 1.0 - occ / len(dirs_ao) * 1.25))
low_bm.free()
cattr = low.data.color_attributes.new('AOv', 'FLOAT_COLOR', 'POINT')
for i, a_ in enumerate(ao_vals):
    cattr.data[i].color = (a_, a_, a_, 1.0)
m_a, nt_a, tex_a, em_a = bake_mat('rn_bake_ao', ao_img)
attr_n = N(nt_a, 'ShaderNodeAttribute', attribute_name='AOv') if 'N' in globals() else nt_a.nodes.new('ShaderNodeAttribute')
attr_n.attribute_name = 'AOv'
nt_a.links.new(attr_n.outputs['Color'], em_a.inputs['Color'])
assign_all(low, m_a)
bpy.ops.object.select_all(action='DESELECT')
low.select_set(True)
bpy.context.view_layer.objects.active = low
sc.cycles.samples = max(SAMPLES, 16)
bpy.ops.object.bake(type='EMIT', use_selected_to_active=False, use_clear=False, margin=8, margin_type='EXTEND')
sc.cycles.samples = SAMPLES
REPORT['ao_vertex_mean'] = round(sum(ao_vals) / len(ao_vals), 3)
log('AO (vertex ray casts, 1.2 m) baked in %.0f s, mean %.3f' % (time.time() - t1, REPORT['ao_vertex_mean']))

# --- layer mask (R = layer 2: floor dust, G = layer 3: soot, B = layer 4: niche plaster)
m_m, nt_m, tex_m, em_m = bake_mat('rn_bake_mask', mask_img)
for l in list(nt_m.links):
    if l.to_node is nt_m.nodes['Material Output']:
        nt_m.links.remove(l)


def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def L(nt, a, b):
    nt.links.new(a, b)


def math_node(nt, op, a, b=None, clamp=False):
    n = N(nt, 'ShaderNodeMath', operation=op)
    n.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            L(nt, x, n.inputs[i])
    return n.outputs[0]


def build_mask_graph(nt):
    geo = N(nt, 'ShaderNodeNewGeometry')
    tc = N(nt, 'ShaderNodeTexCoord')
    sep_n = N(nt, 'ShaderNodeSeparateXYZ')
    L(nt, geo.outputs['Normal'], sep_n.inputs[0])
    nzv = sep_n.outputs['Z']
    sep_p = N(nt, 'ShaderNodeSeparateXYZ')
    L(nt, tc.outputs['Object'], sep_p.inputs[0])
    pz = sep_p.outputs['Z']
    nse = N(nt, 'ShaderNodeTexNoise', noise_dimensions='3D')
    nse.inputs['Scale'].default_value = 1.3
    nse.inputs['Detail'].default_value = 5.0
    L(nt, tc.outputs['Object'], nse.inputs['Vector'])
    nse2 = N(nt, 'ShaderNodeTexNoise', noise_dimensions='3D')
    nse2.inputs['Scale'].default_value = 4.5
    nse2.inputs['Detail'].default_value = 4.0
    L(nt, tc.outputs['Object'], nse2.inputs['Vector'])
    n1, n2 = nse.outputs['Fac'], nse2.outputs['Fac']

    def smoothstep(x, a, b):          # map range
        mr = N(nt, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        mr.inputs[1].default_value, mr.inputs[2].default_value = a, b
        mr.inputs[3].default_value, mr.inputs[4].default_value = 0.0, 1.0
        L(nt, x, mr.inputs[0])
        return mr.outputs[0]

    # R: floor dust: faces looking up, broken up by noise; plus the wall foot
    # NOTE: no use of the surface normal here: the baked normal came out constant per triangle (triangle-shaped patches in the first full pictures),
    # so the layers are placed by height and position only
    floor = smoothstep(pz, 0.30, 0.02)
    foot = math_node(nt, 'MULTIPLY', smoothstep(pz, 0.55, 0.0), 0.55)
    rr = math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', floor, foot, True), smoothstep(n1, 0.28, 0.62))
    # G: soot: the ceiling, thin; plus the blobs round the fire / smoke crack
    c0 = 2.05 if ROOM == 'dwelling' else 2.3
    ceil = math_node(nt, 'MULTIPLY', smoothstep(pz, c0, c0 + 0.55), smoothstep(n2, 0.25, 0.7))
    mi = getattr(spec, 'mask_inside', None)
    if mi is not None:
        # the ceiling soot goes by height only: without this the whole outer cliff face above c0 got the Scree layer in noise blotches
        # (dark patches all over the dwelling's face, 2026-12-22). mask_inside = (point on the screen plane, out, fade width)
        rel_m = N(nt, 'ShaderNodeVectorMath', operation='SUBTRACT')
        rel_m.inputs[1].default_value = mi[0]
        L(nt, tc.outputs['Object'], rel_m.inputs[0])
        dm = N(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT')
        dm.inputs[1].default_value = mi[1]
        L(nt, rel_m.outputs['Vector'], dm.inputs[0])
        ceil = math_node(nt, 'MULTIPLY', ceil, smoothstep(dm.outputs['Value'], mi[2], 0.0))
    gg = ceil
    for c, rad in spec.mask_soot:
        d = N(nt, 'ShaderNodeVectorMath', operation='DISTANCE')
        d.inputs[1].default_value = c
        L(nt, tc.outputs['Object'], d.inputs[0])
        f = math_node(nt, 'MULTIPLY', smoothstep(d.outputs['Value'], rad, rad * 0.25), smoothstep(n2, 0.15, 0.6))
        gg = math_node(nt, 'MAXIMUM', gg, f)
    gg = math_node(nt, 'MULTIPLY', gg, 0.95, True) if spec.mask_soot else math_node(nt, 'MULTIPLY', gg, 0.55, True)
    # B: niche plaster: blobs on the niche reveals
    bb = None
    for c, rad in spec.mask_niches:
        d = N(nt, 'ShaderNodeVectorMath', operation='DISTANCE')
        d.inputs[1].default_value = c
        L(nt, tc.outputs['Object'], d.inputs[0])
        f = math_node(nt, 'MULTIPLY', smoothstep(d.outputs['Value'], rad, rad * 0.35), smoothstep(n2, 0.12, 0.5))
        bb = f if bb is None else math_node(nt, 'MAXIMUM', bb, f)
    if bb is None:
        bb = math_node(nt, 'MULTIPLY', n1, 0.0)
    comb = N(nt, 'ShaderNodeCombineXYZ')
    L(nt, rr, comb.inputs[0])
    L(nt, gg, comb.inputs[1])
    L(nt, bb, comb.inputs[2])
    return comb.outputs[0]


L(nt_m, build_mask_graph(nt_m), em_m.inputs['Color'])
L(nt_m, em_m.outputs['Emission'], nt_m.nodes['Material Output'].inputs['Surface'])
assign_all(low, m_m)
bpy.ops.object.select_all(action='DESELECT')
low.select_set(True)
bpy.context.view_layer.objects.active = low
t1 = time.time()
bpy.ops.object.bake(type='EMIT', use_selected_to_active=False, use_clear=False, margin=6, margin_type='EXTEND')
log('mask baked in %.0f s' % (time.time() - t1))

def build_dirt_graph(nt):
    """soot for the Dirt layer of the emat: blobs (hearth, ceiling over the flue, lamp niches) and the streak up the outer face above the flue exit"""
    geo = N(nt, 'ShaderNodeNewGeometry')
    tc = N(nt, 'ShaderNodeTexCoord')
    nse = N(nt, 'ShaderNodeTexNoise', noise_dimensions='3D')
    nse.inputs['Scale'].default_value = 5.5
    nse.inputs['Detail'].default_value = 5.0
    L(nt, tc.outputs['Object'], nse.inputs['Vector'])
    nse2 = N(nt, 'ShaderNodeTexNoise', noise_dimensions='3D')
    nse2.inputs['Scale'].default_value = 17.0
    nse2.inputs['Detail'].default_value = 3.0
    L(nt, tc.outputs['Object'], nse2.inputs['Vector'])

    def smoothstep(x, a, b):
        mr = N(nt, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        for k, v in ((1, a), (2, b)):
            if isinstance(v, (int, float)):
                mr.inputs[k].default_value = v
            else:
                L(nt, v, mr.inputs[k])
        mr.inputs[3].default_value, mr.inputs[4].default_value = 0.0, 1.0
        L(nt, x, mr.inputs[0])
        return mr.outputs[0]

    ragged = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', nse.outputs['Fac'], 0.75), math_node(nt, 'MULTIPLY', nse2.outputs['Fac'], 0.25))
    out = None
    for c, rad, k in spec.dirt_blobs:
        d = N(nt, 'ShaderNodeVectorMath', operation='DISTANCE')
        d.inputs[1].default_value = c
        L(nt, tc.outputs['Object'], d.inputs[0])
        f = math_node(nt, 'MULTIPLY', smoothstep(d.outputs['Value'], rad, rad * 0.2), smoothstep(ragged, 0.22, 0.62))
        f = math_node(nt, 'MULTIPLY', f, k)
        out = f if out is None else math_node(nt, 'MAXIMUM', out, f)
    if spec.dirt_streak is not None:
        e, o, al, hgt = spec.dirt_streak
        rel = N(nt, 'ShaderNodeVectorMath', operation='SUBTRACT')
        rel.inputs[1].default_value = e
        L(nt, tc.outputs['Object'], rel.inputs[0])
        sepr = N(nt, 'ShaderNodeSeparateXYZ')
        L(nt, rel.outputs['Vector'], sepr.inputs[0])
        h = sepr.outputs['Z']
        lat = N(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT')
        lat.inputs[1].default_value = al
        L(nt, rel.outputs['Vector'], lat.inputs[0])
        lat_a = math_node(nt, 'ABSOLUTE', lat.outputs['Value'])
        hp = math_node(nt, 'MAXIMUM', h, 0.0)
        # a streak: narrow at the exit (rises from the pipe), a little wider and ragged higher up, long vertical stripes inside it
        sw0, sw1 = getattr(spec, 'streak_width', (0.28, 0.09))       # width at the exit, growth per metre up
        wid = math_node(nt, 'ADD', sw0, math_node(nt, 'MULTIPLY', hp, sw1))
        wid = math_node(nt, 'ADD', wid, math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', ragged, 0.5), 0.10))
        across = smoothstep(lat_a, wid, math_node(nt, 'MULTIPLY', wid, 0.45))
        sv = N(nt, 'ShaderNodeVectorMath', operation='MULTIPLY')
        sv.inputs[1].default_value = (16.0, 16.0, 1.3)
        L(nt, tc.outputs['Object'], sv.inputs[0])
        sn = N(nt, 'ShaderNodeTexNoise', noise_dimensions='3D')
        sn.inputs['Scale'].default_value = 1.0
        sn.inputs['Detail'].default_value = 2.0
        L(nt, sv.outputs['Vector'], sn.inputs['Vector'])
        stripes = math_node(nt, 'ADD', 0.55, math_node(nt, 'MULTIPLY', smoothstep(sn.outputs['Fac'], 0.3, 0.62), 0.45))
        up = math_node(nt, 'MULTIPLY', smoothstep(h, -0.3, 0.05), smoothstep(h, hgt, 0.2))
        if getattr(spec, 'streak_diffuse', False):
            # a diffuse plume (user 2026-12-22: "too streaked, blob like"): bell-shaped across, no hard edge, thinning out with height,
            # only faint long streaks, broken up by large soft noise
            across = smoothstep(lat_a, math_node(nt, 'MULTIPLY', wid, 1.35), 0.0)
            across = math_node(nt, 'MULTIPLY', across, across)
            sv.inputs[1].default_value = (5.0, 5.0, 0.9)
            stripes = math_node(nt, 'ADD', 0.82, math_node(nt, 'MULTIPLY', smoothstep(sn.outputs['Fac'], 0.3, 0.7), 0.18))
            stripes = math_node(nt, 'MULTIPLY', stripes, math_node(nt, 'ADD', 0.6, math_node(nt, 'MULTIPLY', smoothstep(nse.outputs['Fac'], 0.3, 0.7), 0.4)))
            up = math_node(nt, 'MULTIPLY', smoothstep(h, -0.45, 0.1), math_node(nt, 'POWER', smoothstep(h, hgt, 0.0), 0.9))
        fac = N(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT')
        fac.inputs[1].default_value = o
        L(nt, rel.outputs['Vector'], fac.inputs[0])
        facing = smoothstep(fac.outputs['Value'], -2.6, -2.0)        # only the outer side of the face (surface normals are not usable in the bake)
        st = math_node(nt, 'MULTIPLY', math_node(nt, 'MULTIPLY', across, up), facing)
        st = math_node(nt, 'MULTIPLY', st, stripes)
        st = math_node(nt, 'MULTIPLY', st, 1.6 if getattr(spec, 'streak_diffuse', False) else 1.15)
        out = st if out is None else math_node(nt, 'MAXIMUM', out, st)
    if out is None:
        out = math_node(nt, 'MULTIPLY', ragged, 0.0)
    comb = N(nt, 'ShaderNodeCombineXYZ')
    for i in range(3):
        L(nt, out, comb.inputs[i])
    return comb.outputs[0]


m_d, nt_d, tex_d, em_d = bake_mat('rn_bake_dirt', dirt_img)
for l in list(nt_d.links):
    if l.to_node is nt_d.nodes['Material Output']:
        nt_d.links.remove(l)
L(nt_d, build_dirt_graph(nt_d), em_d.inputs['Color'])
L(nt_d, em_d.outputs['Emission'], nt_d.nodes['Material Output'].inputs['Surface'])
assign_all(low, m_d)
bpy.ops.object.select_all(action='DESELECT')
low.select_set(True)
bpy.context.view_layer.objects.active = low
bpy.ops.object.bake(type='EMIT', use_selected_to_active=False, use_clear=False, margin=6, margin_type='EXTEND')
log('dirt (soot) mask baked')

# all slots of the FBX come back
for i, m in enumerate(orig_mats):
    low.data.materials[i] = m


def img_np(im):
    return np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)


nrm, ao, msk = img_np(nrm_img), img_np(ao_img), img_np(mask_img)
dirt = img_np(dirt_img)
# rays that hit steep or back-facing high mesh at a rim give extreme tilts: limit the tilt of the tangent normal to 0.6 (about 37 degrees)
tx, ty = (nrm[..., 0] - 0.5) * 2, (nrm[..., 1] - 0.5) * 2
tl = np.hypot(tx, ty)
bad = tl > 0.45
REPORT['nmo_pixels_tilt_clamped'] = round(float(bad.mean()), 5)
fac = np.where(bad, 0.45 / np.maximum(tl, 1e-6), 1.0)
nrm[..., 0] = 0.5 + tx * fac * 0.5
nrm[..., 1] = 0.5 + ty * fac * 0.5
nrm_img.pixels.foreach_set(nrm.ravel())
nrm_img.update()
log('NMO: %.3f %% of the pixels had a tilt over 0.45 and were clamped' % (bad.mean() * 100))
dev = float(np.std(nrm[..., 0])) , float(np.std(nrm[..., 1]))
REPORT['nmo_std_xy'] = [round(dev[0], 4), round(dev[1], 4)]
REPORT['nmo_mean_xy'] = [round(float(nrm[..., 0].mean()), 4), round(float(nrm[..., 1].mean()), 4)]
REPORT['ao_mean'] = round(float(ao[..., 0].mean()), 4)
REPORT['mask_mean_rgb'] = [round(float(msk[..., i].mean()), 4) for i in range(3)]
log('NMO deviation (std of X/Y) %s, AO mean %.3f, mask mean %s' % (REPORT['nmo_std_xy'], REPORT['ao_mean'], REPORT['mask_mean_rgb']))
if dev[0] < 0.01 and dev[1] < 0.01:
    log('WARNING: the baked normal map is flat')


def save_tiff(path, rgba8):
    h, w = rgba8.shape[:2]
    ch = rgba8.shape[2]
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, ch, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None),
            (277, 3, 1, ch), (278, 4, 1, h), (279, 4, 1, h * w * ch)] + ([(338, 3, 1, 2)] if ch == 4 else []) + [(284, 3, 1, 1)]
    tags.sort()
    ifd = 8
    n = len(tags)
    bits_at = ifd + 2 + 12 * n + 4
    data_at = bits_at + (8 if ch == 4 else 8)
    o = [b'II', struct.pack('<HI', 42, ifd), struct.pack('<H', n)]
    for t, ty, c, v in tags:
        if t == 258:
            v = bits_at
        if t == 273:
            v = data_at
        o.append(struct.pack('<HHII', t, ty, c, v) if not (ty == 3 and c == 1) else struct.pack('<HHIHH', t, ty, c, v, 0))
    o.append(struct.pack('<I', 0))
    o.append(struct.pack('<4H', 8, 8, 8, 8))
    o.append(np.ascontiguousarray(rgba8).tobytes())
    open(path, 'wb').write(b''.join(o))


nmo8 = np.round(np.stack([nrm[..., 0], nrm[..., 1], np.zeros_like(ao[..., 0]), ao[..., 0]], -1) * 255).astype(np.uint8)
save_tiff(os.path.join(OUT, NAME + '_NMO.tif'), nmo8)
mask8 = np.round(msk[..., :3] * 255).astype(np.uint8)
# the mask as RGB 8 bit (3 channel)
def save_rgb(path, rgb8):
    h, w = rgb8.shape[:2]
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 3, None), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, None), (277, 3, 1, 3),
            (278, 4, 1, h), (279, 4, 1, h * w * 3), (284, 3, 1, 1)]
    n = len(tags)
    bits_at = 8 + 2 + 12 * n + 4
    data_at = bits_at + 6
    o = [b'II', struct.pack('<HI', 42, 8), struct.pack('<H', n)]
    for t, ty, c, v in tags:
        if t == 258:
            v = bits_at
        if t == 273:
            v = data_at
        o.append(struct.pack('<HHII', t, ty, c, v) if not (ty == 3 and c == 1) else struct.pack('<HHIHH', t, ty, c, v, 0))
    o.append(struct.pack('<I', 0))
    o.append(struct.pack('<3H', 8, 8, 8))
    o.append(np.ascontiguousarray(rgb8).tobytes())
    open(path, 'wb').write(b''.join(o))


save_rgb(os.path.join(OUT, NAME + '_MASK.tif'), mask8)
save_rgb(os.path.join(OUT, NAME + '_DIRT.tif'), np.round(dirt[..., :3] * 255).astype(np.uint8))
REPORT['dirt_mean'] = round(float(dirt[..., 0].mean()), 4)
REPORT['dirt_max'] = round(float(dirt[..., 0].max()), 4)
nrm_img.save_render(os.path.join(OUT, NAME + '_nrm_raw.png'))
dirt_img.save_render(os.path.join(OUT, NAME + '_dirt_raw.png'))
mask_img.save_render(os.path.join(OUT, NAME + '_mask_raw.png'))
log('NMO + MASK written')


# ---------------------------------------------------------------------------------------------------------------------
# 7. LODs, collider, export

lod1 = decimate(low, int(len(low.data.polygons) * LOD1_R), NAME + '_LOD1', lod=1)
lod2 = decimate(low, int(len(low.data.polygons) * LOD2_R), NAME + '_LOD2', lod=2)
for o in (lod1, lod2):
    mi_ = [p.material_index for p in o.data.polygons]
    o.data.materials.clear()
    for m in orig_mats:
        o.data.materials.append(m)
    for p, mi in zip(o.data.polygons, mi_):          # materials.clear() reset every slot index to 0: put them back
        p.material_index = mi
    for p in o.data.polygons:
        p.use_smooth = True
utm = lod1.copy()
utm.data = lod1.data.copy()
utm.name = 'UTM_' + NAME
bpy.context.scene.collection.objects.link(utm)
slot_tris = {}
for o in (low, lod1, lod2):
    cnt = [0, 0]
    for p in o.data.polygons:
        cnt[p.material_index] += 1
    slot_tris[o.name.split('_')[-1]] = cnt
REPORT['tris'] = {k: sum(v) for k, v in slot_tris.items()}
REPORT['slot_tris'] = slot_tris
REPORT['slot_limit_65000_ok'] = all(c < 65000 for v in slot_tris.values() for c in v)
REPORT['utm_tris'] = len(utm.data.polygons)
log('tris %s  (per slot %s)' % (REPORT['tris'], slot_tris))
w1, _ = pins_moved(lod1, 1)
w2, _ = pins_moved(lod2, 2)
REPORT['pin_max_off_kit_vertex_lod1'] = round(w1, 5)
REPORT['pin_max_off_kit_vertex_lod2'] = round(w2, 5)

for e in empties:
    e.name = e.name        # memory points stay untouched
exp = [low, lod1, lod2, utm] + empties
bpy.ops.object.select_all(action='DESELECT')
for o in exp:
    o.select_set(True)
bpy.context.view_layer.objects.active = low
fbx_out = os.path.join(OUT, NAME + '.fbx')
bpy.ops.export_scene.fbx(filepath=fbx_out, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('FBX: ' + fbx_out)
REPORT['fbx'] = fbx_out
REPORT['sockets'] = [[round(p.x, 3), round(p.y, 3), round(p.z, 3), round(o.x, 3), round(o.y, 3)] for p, o in sockets]


# ---------------------------------------------------------------------------------------------------------------------
# 8. checks: topology, placement of the props, rays from inside

def topology(ob):
    b = bmesh.new()
    b.from_mesh(ob.data)
    bad = [e for e in b.edges if len(e.link_faces) != 2]
    REPORT['open_edge_positions'] = [[round(c, 2) for c in (e.verts[0].co + e.verts[1].co) / 2] + [len(e.link_faces)] for e in bad[:20]]
    b.free()
    return len(bad)


REPORT['open_or_nonmanifold_edges_lod0'] = topology(low)
log('LOD0 edges not shared by exactly two faces: %d' % REPORT['open_or_nonmanifold_edges_lod0'])

bvh = BVHTree.FromObject(low, bpy.context.evaluated_depsgraph_get())
apertures = list(spec.apertures) + [(Vector((p.x, p.y)), Vector((o.x, o.y)), 0.95, 2.4) for p, o in sockets]


def through_aperture(p, d):
    for c, o, hw, hh in apertures:
        dn = d.x * o.x + d.y * o.y
        if dn <= 0.02:
            continue
        t = ((c.x - p.x) * o.x + (c.y - p.y) * o.y) / dn
        if t <= 0:
            continue
        q = p + d * t
        lat = abs((q.x - c.x) * (-o.y) + (q.y - c.y) * o.x)
        if lat < hw + 0.35 and -0.3 < q.z < hh + 0.4:
            return True
    return False


def in_plan(x, y):
    pts = [(c.x, c.y) for c in room.corners]
    inside = False
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def ray_checks():
    pts = []
    for p in spec.interior_pts:
        p = Vector(p)
        h = bvh.ray_cast(p, Vector((0, 0, -1)), 6.0)
        if h[0] is None:
            continue
        for z in (h[0].z + 0.5, h[0].z + 1.4):
            pts.append(Vector((p.x, p.y, z)))
    # a regular grid, too
    bb = [low.matrix_world @ Vector(c) for c in low.bound_box]
    xs = np.linspace(min(v.x for v in bb) + 0.8, max(v.x for v in bb) - 0.8, 13)
    ys = np.linspace(min(v.y for v in bb) + 0.8, max(v.y for v in bb) - 0.8, 13)
    for x in xs:
        for y in ys:
            q = Vector((x, y, 3.0))
            if not in_plan(x, y):
                continue
            h = bvh.ray_cast(q, Vector((0, 0, -1)), 8.0)
            if h[0] is not None and h[1].z > 0.3 and h[0].z < 1.0 and bvh.ray_cast(Vector((x, y, h[0].z + 0.3)), Vector((0, 0, 1)), 6.0)[0] is not None:
                pts.append(Vector((x, y, h[0].z + 1.2)))
    tested, leaks, backs = 0, [], []
    for p in pts:
        for i in range(192):
            a = i * 2.399963
            zc = 1.0 - 2.0 * ((i + 0.5) / 192.0)
            s = math.sqrt(max(0.0, 1 - zc * zc))
            d = Vector((s * math.cos(a), s * math.sin(a), zc))
            tested += 1
            h = bvh.ray_cast(p, d, 60.0)
            if h[0] is None:
                if not through_aperture(p, d):
                    leaks.append((p, d))
            elif h[1].dot(d) > 0.05:
                backs.append((h[0], p))
                if len(backs) <= 3:
                    _f = low.data.polygons[h[2]]
                    log('BACKHIT face %d normal %s dir %s verts %s' % (h[2], tuple(round(x, 2) for x in h[1]), tuple(round(x, 2) for x in d), [tuple(round(x, 2) for x in low.data.vertices[i].co) for i in _f.vertices]))
    log('ray test: %d points, %d rays, leaks %d, back-face hits %d' % (len(pts), tested, len(leaks), len(backs)))
    REPORT.update(ray_points=len(pts), rays=tested, ray_leaks=len(leaks), ray_back_face_hits=len(backs),
                  leak_points=[[round(c, 2) for c in p] + [round(c, 2) for c in d] for p, d in leaks[:12]],
                  back_hit_points=[[round(c, 2) for c in h] for h, p in backs[:12]])


ray_checks()


def flue_test():
    """the bore must be open (the axis ray leaves), as wide as the pipe, and light-tight: rays from inside it may only escape along the bore"""
    if not spec.flue:
        return
    fl = spec.flue
    pts = [Vector(p) for p in fl['points']]
    out = Vector((fl['out'][0], fl['out'][1], 0))
    res = dict(radius_design=fl['radius'])
    # ceiling above the hearth and the face where the bore leaves
    top = pts[0]
    h = bvh.ray_cast(Vector((top.x, top.y, 1.0)), Vector((0, 0, 1)), 8.0)
    cz_ = []
    for dx_, dy_ in ((0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4)):
        hc = bvh.ray_cast(Vector((top.x + dx_, top.y + dy_, 1.0)), Vector((0, 0, 1)), 8.0)
        if hc[0] is not None:
            cz_.append(hc[0].z)
    res['ceiling_z'] = round(sum(cz_) / len(cz_), 3) if cz_ else None
    perp = Vector((-out.y, out.x, 0))
    fd = []
    for lat_ in (-0.9, -0.6, -0.4, 0.4, 0.6, 0.9):
        for dz_ in (-0.5, -0.3, 0.3, 0.5):
            e_ = pts[-1] + out * 1.5 + perp * lat_ + Z * dz_
            hf = bvh.ray_cast(e_, -out, 6.0)
            if hf[0] is not None:
                fd.append((hf[0] - pts[0]).dot(out))
    fd.sort()
    res['face_d'] = round(fd[len(fd) // 2], 3) if fd else None
    # the outer riser of the pipe goes up the face from the exit: the face's furthest point over that height (+-0.2 m to the sides)
    fr_ = []
    for lat_ in (-0.2, -0.1, 0.0, 0.1, 0.2):
        for dz_ in [0.05 * k for k in range(0, 23)]:
            e_ = pts[-1] + out * 4.0 + perp * lat_ + Z * dz_
            hf = bvh.ray_cast(e_, -out, 8.0)
            if hf[0] is not None:
                fr_.append((hf[0] - pts[0]).dot(out))
    res['face_d_riser'] = round(max(fr_), 3) if fr_ else None
    # axis rays: vertical run from the first point and the horizontal run from the end of the elbow
    vert = bvh.ray_cast(pts[0], Vector((0, 0, 1)), pts[1].z - pts[0].z + 0.01)
    res['vertical_run_clear'] = vert[0] is None
    hz = bvh.ray_cast(pts[-3 - 0], out, 30.0) if False else bvh.ray_cast(pts[-2], out, 30.0)
    res['horizontal_run_clear_to_outside'] = hz[0] is None
    # clearance: 16 radial rays at samples along the straight runs
    mins = []
    for a_, b_ in ((pts[0], pts[1]), (pts[-2], pts[-1])):
        d = (b_ - a_).normalized()
        u = d.cross(Z)
        u = u.normalized() if u.length > 1e-4 else Vector((1, 0, 0))
        v = d.cross(u).normalized()
        for k in range(1, 9):
            c = a_.lerp(b_, k / 9.0)
            for j in range(16):
                ang = 2 * math.pi * j / 16
                rd = u * math.cos(ang) + v * math.sin(ang)
                hh = bvh.ray_cast(c, rd, 0.6)
                if hh[0] is not None:
                    mins.append((hh[0] - c).length)
    res['min_radius_m'] = round(min(mins), 3) if mins else None
    res['mean_radius_m'] = round(sum(mins) / len(mins), 3) if mins else None
    # leaks: from points along the bore, 96 directions; escaping rays must lie within 35 degrees of the exit heading
    tested = bad = esc = 0
    for a_, b_ in zip(pts[:-1], pts[1:]):
        last = (b_ - pts[-1]).length < 1e-6
        for k in range(0, 2 if last else 4):
            c = a_.lerp(b_, k / 4.0)
            for i in range(96):
                ang = i * 2.399963
                zc_ = 1.0 - 2.0 * ((i + 0.5) / 96.0)
                ss = math.sqrt(max(0.0, 1 - zc_ * zc_))
                d = Vector((ss * math.cos(ang), ss * math.sin(ang), zc_))
                tested += 1
                if bvh.ray_cast(c, d, 60.0)[0] is None:
                    esc += 1
                    if d.dot(out) < math.cos(math.radians(35)):
                        bad += 1
    res.update(rays=tested, escaped=esc, escaped_off_axis=bad)
    REPORT['flue_test'] = res
    log('flue test: %s' % res)


flue_test()


def place_props():
    """floor height under each prop, spread of the floor across its footprint, clear height above it"""
    out = []
    for pr in spec.props:
        x, y, z = pr['pos']
        w, l, h = pr['size']
        if pr.get('abs'):
            out.append(dict(pr, floor_ref=0.0, floor_z_here=0.0, footprint_floor_min=None, footprint_floor_max=None, min_headroom=None, points_without_floor=0, fits_height=True))
            continue
        yaw = math.radians(pr['yaw'])
        cs, sn = math.cos(yaw), math.sin(yaw)
        fl, clear, blocked = [], [], 0
        for i in range(-3, 4):
            for j in range(-3, 4):
                lx, ly = w / 2 * i / 3.0, l / 2 * j / 3.0
                px, py = x + lx * cs - ly * sn, y + lx * sn + ly * cs
                hit = bvh.ray_cast(Vector((px, py, 1.6)), Vector((0, 0, -1)), 4.0)
                if hit[0] is None:
                    blocked += 1
                    continue
                fl.append(hit[0].z)
                up = bvh.ray_cast(Vector((px, py, hit[0].z + 0.05)), Vector((0, 0, 1)), 6.0)
                clear.append((up[0].z - hit[0].z) if up[0] is not None else 9.0)
        c = bvh.ray_cast(Vector((x, y, 1.6)), Vector((0, 0, -1)), 4.0)
        out.append(dict(pr, floor_ref=round(sorted(fl)[len(fl) // 2], 3) if fl else None, floor_z_here=None if c[0] is None else round(c[0].z, 3), footprint_floor_min=round(min(fl), 3) if fl else None,
                        footprint_floor_max=round(max(fl), 3) if fl else None, min_headroom=round(min(clear), 2) if clear else None, points_without_floor=blocked,
                        fits_height=bool(clear and min(clear) > h + 0.05)))
    return out


def measure_windows():
    """the inner wall plane round each window (rays from 1 m inside, along the window's out direction, at the places the tarp's margin covers):
    the tarp prop is put at the nearest one, so it never clips the wall; the spread is its worst gap"""
    for wi, wd in enumerate(spec.windows):
        wc = Vector(wd['center'])
        wo = Vector((wd['out'][0], wd['out'][1], 0))
        al = Vector((wd['along'][0], wd['along'][1], 0)).normalized()
        offs = []
        for lat in (-0.78, -0.65, 0.65, 0.78):
            for z in (0.95, 1.4, 1.85):
                o = wc - wo * 1.0 + al * lat
                o.z = z
                h = bvh.ray_cast(o, wo, 3.0)
                if h[0] is not None:
                    offs.append((h[0] - o).dot(wo) - 1.0)
        for lat in (-0.35, 0.0, 0.35):
            for z in (0.9, 1.95, 2.05):
                o = wc - wo * 1.0 + al * lat
                o.z = z
                h = bvh.ray_cast(o, wo, 3.0)
                if h[0] is not None:
                    offs.append((h[0] - o).dot(wo) - 1.0)
        offs.sort()
        wd['wall_offset_min'] = round(offs[0], 3) if offs else None
        wd['wall_offset_max'] = round(offs[-1], 3) if offs else None
        wd['wall_offset_median'] = round(offs[len(offs) // 2], 3) if offs else None
        if offs:
            for pr in spec.props:
                if pr['model'] == 'Room_TarpWindow' + 'AB'[wi]:
                    off_ = offs[0] - 0.012
                    pr['pos'] = (wc.x + wo.x * off_, wc.y + wo.y * off_, 1.05)
        log('window %d: inner wall plane offsets %s' % (wi + 1, (wd['wall_offset_min'], wd['wall_offset_median'], wd['wall_offset_max'])))


measure_windows()
REPORT['props'] = place_props()
if spec.flue:
    REPORT['flue'] = spec.flue
if getattr(spec, 'door', None):
    REPORT['door'] = spec.door
if getattr(spec, 'screen', None):
    REPORT['screen'] = spec.screen
    REPORT['cliff'] = getattr(spec, 'cliff', None)
REPORT['windows'] = spec.windows
bb_ = [low.matrix_world @ Vector(c) for c in low.bound_box]
REPORT['bbox_lo'] = [round(min(v[i] for v in bb_), 3) for i in range(3)]
REPORT['bbox_hi'] = [round(max(v[i] for v in bb_), 3) for i in range(3)]
json.dump(REPORT, open(os.path.join(OUT, NAME + '_report.json'), 'w'), indent=1, default=str)
log('report written')


# ---------------------------------------------------------------------------------------------------------------------
# 9. pictures (the baked normal map applied; colours from the mask)

PAL = {'alcove': [(0.17, 0.12, 0.085), (0.24, 0.17, 0.11), (0.05, 0.045, 0.04), (0.26, 0.2, 0.14)],
       'dwelling': [(0.5, 0.38, 0.25), (0.62, 0.5, 0.34), (0.07, 0.06, 0.05), (0.42, 0.31, 0.2)]}[ROOM]


def preview_mat(nm, outer=False):
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    uv2 = N(nt, 'ShaderNodeUVMap', uv_map='UVMask')
    tn = N(nt, 'ShaderNodeTexImage')
    tn.image = nrm_img
    tn.interpolation = 'Linear'
    tm = N(nt, 'ShaderNodeTexImage')
    tm.image = mask_img
    ta = N(nt, 'ShaderNodeTexImage')
    ta.image = ao_img
    for t in (tn, tm, ta):
        L(nt, uv2.outputs['UV'], t.inputs['Vector'])
    sep = N(nt, 'ShaderNodeSeparateColor')
    com = N(nt, 'ShaderNodeCombineColor')
    inv = N(nt, 'ShaderNodeMath', operation='SUBTRACT')
    inv.inputs[0].default_value = 1.0
    nmap = N(nt, 'ShaderNodeNormalMap')
    L(nt, tn.outputs['Color'], sep.inputs['Color'])
    L(nt, sep.outputs['Red'], com.inputs['Red'])
    L(nt, sep.outputs['Green'], inv.inputs[1])
    L(nt, inv.outputs['Value'], com.inputs['Green'])
    L(nt, sep.outputs['Blue'], com.inputs['Blue'])
    com.inputs['Blue'].default_value = 1.0
    L(nt, com.outputs['Color'], nmap.inputs['Color'])
    L(nt, nmap.outputs['Normal'], bsdf.inputs['Normal'])
    ms = N(nt, 'ShaderNodeSeparateColor')
    L(nt, tm.outputs['Color'], ms.inputs['Color'])
    cols = []
    base = N(nt, 'ShaderNodeRGB')
    base.outputs[0].default_value = PAL[0] + (1,)
    cur = base.outputs[0]
    for k, ch in zip((1, 2, 3), ('Red', 'Green', 'Blue')):
        c = N(nt, 'ShaderNodeRGB')
        c.outputs[0].default_value = PAL[k] + (1,)
        mx = N(nt, 'ShaderNodeMix', data_type='RGBA')
        L(nt, ms.outputs[ch], mx.inputs['Factor'])
        L(nt, cur, mx.inputs['A'])
        L(nt, c.outputs[0], mx.inputs['B'])
        cur = mx.outputs['Result']
    # ambient occlusion from the NMO alpha channel
    aos = N(nt, 'ShaderNodeSeparateColor')
    L(nt, ta.outputs['Color'], aos.inputs['Color'])
    mul = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    mul.inputs['Factor'].default_value = 0.8
    L(nt, cur, mul.inputs['A'])
    L(nt, ta.outputs['Color'], mul.inputs['B'])
    L(nt, mul.outputs['Result'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.92
    return m


CLDIR = os.path.join(ADDON, 'Prefabs', 'Rocks', 'Cliffs', '_Layers')


def layer_mat(nm, spec, mask_i=None, nrm_i=None, ao_i=None, uv1n='UVMap', uv2n='UVMask', dirt_i=None, nmode='bake'):
    """the real thing as far as Blender can show it: the emat's four tiling layers (UV1, tiling as in the emat, real BCR / NMO files), mixed by the
    baked MASK (UV2), the baked NMO on top (UV2). Layer normals and the baked one are added (re-oriented sum)."""
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    mask_i, nrm_i = mask_i or mask_img, nrm_i or nrm_img
    ao_i = ao_i if ao_i is not None else ao_img
    dirt_i = dirt_i if dirt_i is not None else dirt_img
    uv1 = N(nt, 'ShaderNodeUVMap', uv_map=uv1n)
    uv2 = N(nt, 'ShaderNodeUVMap', uv_map=uv2n)
    tm = N(nt, 'ShaderNodeTexImage')
    tm.image = mask_i
    ta = N(nt, 'ShaderNodeTexImage')
    ta.image = ao_i if ao_i is not False else mask_i
    tg = N(nt, 'ShaderNodeTexImage')
    tg.image = nrm_i
    td = N(nt, 'ShaderNodeTexImage')
    td.image = dirt_i
    for t in (tm, ta, tg, td):
        L(nt, uv2.outputs['UV'], t.inputs['Vector'])
    ms = N(nt, 'ShaderNodeSeparateColor')
    L(nt, tm.outputs['Color'], ms.inputs['Color'])
    col = nxy = rough = None
    c = spec[1]
    for i, (bn, nn, dm, tiling, dnn, shp, rot) in enumerate(LAYERS):
        mp = N(nt, 'ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (tiling, tiling, 1.0)
        L(nt, uv1.outputs['UV'], mp.inputs['Vector'])
        tb = N(nt, 'ShaderNodeTexImage')
        tb.image = bpy.data.images.load(os.path.join(CLDIR, 'CliffLayer_%s_BCR.tif' % bn), check_existing=True)
        tb.image.colorspace_settings.name = 'sRGB'
        tb.image.alpha_mode = 'CHANNEL_PACKED'
        tn = N(nt, 'ShaderNodeTexImage')
        tn.image = bpy.data.images.load(os.path.join(CLDIR, 'CliffLayer_%s_NMO.tif' % nn), check_existing=True)
        tn.image.colorspace_settings.name = 'Non-Color'
        tn.image.alpha_mode = 'CHANNEL_PACKED'
        L(nt, mp.outputs['Vector'], tb.inputs['Vector'])
        L(nt, mp.outputs['Vector'], tn.inputs['Vector'])
        tint = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        tint.inputs['Factor'].default_value = 1.0
        L(nt, tb.outputs['Color'], tint.inputs['A'])
        tint.inputs['B'].default_value = tuple(c) + (1.0,)
        lay_col = tint.outputs['Result']
        lay_n = tn.outputs['Color']
        lay_r = tb.outputs['Alpha']
        if col is None:
            col, nxy, rough = lay_col, lay_n, lay_r
        else:
            if E('RN_DBG') == 'layer1':
                continue
            w = ms.outputs[['Red', 'Green', 'Blue'][i - 1]]
            mc = N(nt, 'ShaderNodeMix', data_type='RGBA')
            L(nt, w, mc.inputs['Factor']); L(nt, col, mc.inputs['A']); L(nt, lay_col, mc.inputs['B'])
            mn = N(nt, 'ShaderNodeMix', data_type='RGBA')
            L(nt, w, mn.inputs['Factor']); L(nt, nxy, mn.inputs['A']); L(nt, lay_n, mn.inputs['B'])
            mr = N(nt, 'ShaderNodeMix', data_type='FLOAT')
            L(nt, w, mr.inputs['Factor']); L(nt, rough, mr.inputs[2]); L(nt, lay_r, mr.inputs[3])
            col, nxy, rough = mc.outputs['Result'], mn.outputs['Result'], mr.outputs['Result']
    # layer normal (DirectX G flipped back for Blender), tangent space on UV1
    def nmap(color_out, uvname):
        sep = N(nt, 'ShaderNodeSeparateColor')
        comb = N(nt, 'ShaderNodeCombineColor')
        inv = N(nt, 'ShaderNodeMath', operation='SUBTRACT')
        inv.inputs[0].default_value = 1.0
        nm_ = N(nt, 'ShaderNodeNormalMap', uv_map=uvname)
        L(nt, color_out, sep.inputs['Color'])
        L(nt, sep.outputs['Red'], comb.inputs['Red'])
        L(nt, sep.outputs['Green'], inv.inputs[1])
        L(nt, inv.outputs['Value'], comb.inputs['Green'])
        comb.inputs['Blue'].default_value = 1.0
        L(nt, comb.outputs['Color'], nm_.inputs['Color'])
        return nm_.outputs['Normal']
    n_layer = nmap(nxy, uv1n)
    n_glob = nmap(tg.outputs['Color'], uv2n)
    geo = N(nt, 'ShaderNodeNewGeometry')
    add = N(nt, 'ShaderNodeVectorMath', operation='ADD')
    sub = N(nt, 'ShaderNodeVectorMath', operation='SUBTRACT')
    nrmz = N(nt, 'ShaderNodeVectorMath', operation='NORMALIZE')
    # Cycles shows a triangle mosaic when two NormalMap nodes on two different UV sets act in one shader (each alone is clean, see
    # RN_DBG tests 2026-12-22), so a picture uses ONE of them: 'bake' = the baked NMO (UV2), 'layers' = the tiling layers' normals (UV1)
    if nmode == 'bake':
        n_layer = geo.outputs['Normal']
    elif nmode == 'layers':
        n_glob = geo.outputs['Normal']
    L(nt, n_layer, add.inputs[0]); L(nt, n_glob, add.inputs[1])
    L(nt, add.outputs['Vector'], sub.inputs[0]); L(nt, geo.outputs['Normal'], sub.inputs[1])
    L(nt, sub.outputs['Vector'], nrmz.inputs[0])
    if E('RN_DBG') != 'nonormal':
        L(nt, nrmz.outputs['Vector'], bsdf.inputs['Normal'])
    # the Dirt layer of the emat: DirtColor over the colour by (DirtMask R x DirtOpacity)
    dm_ = N(nt, 'ShaderNodeMix', data_type='RGBA')
    dop = N(nt, 'ShaderNodeMath', operation='MULTIPLY', use_clamp=True)
    dsep = N(nt, 'ShaderNodeSeparateColor')
    L(nt, td.outputs['Color'], dsep.inputs['Color'])
    L(nt, dsep.outputs['Red'], dop.inputs[0])
    dop.inputs[1].default_value = spec[2]
    L(nt, dop.outputs['Value'], dm_.inputs['Factor'])
    L(nt, col, dm_.inputs['A'])
    dm_.inputs['B'].default_value = (0.05, 0.024, 0.017, 1.0)
    col = dm_.outputs['Result']
    if ao_i is not False:
        mul = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        mul.inputs['Factor'].default_value = 0.6
        L(nt, col, mul.inputs['A'])
        L(nt, ta.outputs['Color'], mul.inputs['B'])
        col = mul.outputs['Result']
    L(nt, col, bsdf.inputs['Base Color'])
    L(nt, rough, bsdf.inputs['Roughness'])
    return m


def plain_mat(nm):
    mm = bpy.data.materials.new(nm)
    mm.use_nodes = True
    b = next(n for n in mm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = PAL[0] + (1,)
    b.inputs['Roughness'].default_value = 0.95
    return mm


def set_prev(mode):
    for i, slot in enumerate(('Shell', 'Outer')):
        lspec = EMATS[NAME][slot]
        low.data.materials[i] = layer_mat('rn_prev_%s_%s' % (slot, mode), lspec, nmode=mode) if lspec else plain_mat('rn_prev_' + slot)


set_prev('bake')
low.hide_render = False
for o in (high, mid, lod1, lod2, utm):
    o.hide_render = True
    o.hide_viewport = True
if E('RN_DBG') == 'high':          # the bake check: the same pictures of the HIGH mesh with a plain material, to compare with low + baked normal map
    low.hide_render = True
    high.hide_render = False
    high.hide_viewport = False
    high.data.materials.clear()
    high.data.materials.append(plain_mat('rn_prev_high'))
    for p in high.data.polygons:
        p.use_smooth = True

sc.render.resolution_x, sc.render.resolution_y = 1280, 800
sc.cycles.samples = 12 if QUICK else 48
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
world = bpy.data.worlds.new('rn_world')
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']


def set_sky(day):
    if day:
        bg.inputs[0].default_value = (0.55, 0.7, 0.95, 1.0)
        bg.inputs[1].default_value = 1.3
    else:
        bg.inputs[0].default_value = (0.01, 0.01, 0.012, 1.0)
        bg.inputs[1].default_value = 1.0


def shot(eye, target, name, energy, side=0.0, day=False, sun=False, lamp_at=None, fov=None):
    set_sky(day)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    cam.location = Vector(eye)
    d = Vector(target) - Vector(eye)
    cam.rotation_euler = d.normalized().to_track_quat('-Z', 'Y').to_euler()
    if fov:
        cam.data.angle = math.radians(fov)
    cam.data.clip_start = 0.05
    sc.camera = cam
    lamps = []
    if energy:
        lp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT'))
        lp.data.shadow_soft_size = 0.08
        right = d.normalized().cross(Vector((0, 0, 1)))
        right = right.normalized() if right.length > 1e-6 else Vector((1, 0, 0))
        lp.location = Vector(lamp_at) if lamp_at else Vector(eye) + Vector((0, 0, 0.25)) + right * side
        lp.data.energy = energy
        sc.collection.objects.link(lp)
        lamps.append(lp)
    if sun:
        sn = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
        sn.data.energy = 4.0
        sn.rotation_euler = (math.radians(50), 0, math.radians(35))
        sc.collection.objects.link(sn)
        lamps.append(sn)
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    for l in lamps:
        bpy.data.objects.remove(l)
    log('picture ' + name)


# the props, as the prefab composes them (LOD0 of each prop FBX, textured with the prop's real texture), only for the pictures
PLASTIC = {'BCR': os.path.join(ROOT, 'props', '_tex', 'RoomProp_Plastic_BCR.tif')}
PROP_TEX = {'Room_StovePipeMetal': 'Assets/Props/Bamiyan/Textures/Bamiyan_RustCoarse_BCR.tif', 'Room_TarpBlue': PLASTIC['BCR'].replace('Plastic_', 'PlasticBlue_'), 'Room_TarpGrey': PLASTIC['BCR'].replace('Plastic_', 'PlasticGrey_'), 'Room_TarpClear': PLASTIC['BCR'].replace('Plastic_', 'PlasticClear_'), 'Room_Log': 'Assets/Props/Bamiyan/Textures/Bamiyan_PoplarBark_BCR.tif', 'Room_Plank': 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Timber_BCR.tif',
            'Room_PlankB': 'Assets/Tunnels/TT/Support/Textures/TT_Sup_Timber_BCR.tif', 'Room_FireStone': 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneDark_BCR.tif'}
PROP_TINT = {'Room_StovePipeMetal': (0.5, 0.46, 0.44), 'Room_TarpBlue': (1.0, 1.0, 1.0), 'Room_TarpGrey': (1.0, 1.0, 1.0), 'Room_TarpClear': (1.0, 1.0, 1.0), 'Room_Log': (0.72, 0.62, 0.52), 'Room_Plank': (0.78, 0.66, 0.52), 'Room_PlankB': (0.66, 0.55, 0.43), 'Room_FireStone': (0.55, 0.5, 0.46)}
prop_objs = []
for pr in REPORT['props']:
    fb = os.path.join(ROOT, 'props', pr['model'], pr['model'] + '.fbx')
    if not os.path.exists(fb):
        log('NOTE: prop FBX not built yet: ' + fb)
        continue
    known = set(o.name for o in bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fb)
    fresh = [o for o in bpy.data.objects if o.name not in known]
    lod0 = next(o for o in fresh if o.type == 'MESH' and o.name.endswith('_LOD0'))
    for o in fresh:
        if o is not lod0:
            bpy.data.objects.remove(o)
    for i, mslot in enumerate(lod0.data.materials):
        mm = bpy.data.materials.new('pp_' + mslot.name)
        mm.use_nodes = True
        b = next(n for n in mm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        tx = N(mm.node_tree, 'ShaderNodeTexImage')
        pth = PROP_TEX[mslot.name.split('.')[0]]
        tx.image = bpy.data.images.load(pth if os.path.isabs(pth) else os.path.join(ADDON, pth.replace('/', os.sep)), check_existing=True)
        tint = N(mm.node_tree, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        tint.inputs['Factor'].default_value = 1.0
        tint.inputs['B'].default_value = PROP_TINT[mslot.name.split('.')[0]] + (1.0,)
        L(mm.node_tree, tx.outputs['Color'], tint.inputs['A'])
        L(mm.node_tree, tint.outputs['Result'], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = 0.25 if 'Tarp' in mslot.name else 0.85      # plastic: glossy
        if True:                                  # the engine reads roughness from BCR.A: show the same (all maps; alpha had darkened the colour)
            tx.image.alpha_mode = 'CHANNEL_PACKED'
            L(mm.node_tree, tx.outputs['Alpha'], b.inputs['Roughness'])
        lod0.data.materials[i] = mm
    x, y, z = pr['pos']
    lod0.location = (x, y, (0.0 if pr.get('abs') else (pr['floor_z_here'] or 0.0)) + z)
    lod0.rotation_euler = (0, 0, math.radians(pr['yaw']))
    prop_objs.append(lod0)
log('%d props placed for the pictures' % len(prop_objs))

cams = spec.camera
# overviews from inside
for nm_, key in (('overview_inside_1.png', 'overview'), ('overview_inside_2.png', 'overview2')):
    eye, tgt = cams[key]
    shot(eye, tgt, nm_, 900.0 if ROOM == 'alcove' else 700.0, side=0.0, lamp_at=(eye[0], eye[1], eye[2] + 0.6), fov=80)


def closeup(anchor, name, dist=0.42, side=0.45, up=0.0, energy=22.0):
    loc, nrm_, _, _ = bvh.find_nearest(Vector(anchor))
    if loc is None:
        return
    nv = Vector(nrm_).normalized()
    eye = loc + nv * dist + Vector((0, 0, up))
    t = nv.cross(Vector((0, 0, 1)))
    t = t.normalized() if t.length > 1e-4 else Vector((1, 0, 0))
    lamp = None
    for sd in (side, -side, side * 0.5, -side * 0.5, 0.0):        # a grazing lamp beside the camera that is not inside the rock
        cand = eye + t * sd + nv * 0.05
        if bvh.ray_cast(eye, (cand - eye).normalized(), (cand - eye).length + 0.05)[0] is None:
            lamp = cand
            break
    shot(eye, loc, name, energy, lamp_at=lamp or (eye + nv * 0.1))
    set_prev('layers')
    shot(eye, loc, name.replace('.png', '_layers.png'), energy, lamp_at=lamp or (eye + nv * 0.1))
    set_prev('bake')
    REPORT.setdefault('closeups', {})[name] = dict(eye=[round(c, 2) for c in eye], target=[round(c, 2) for c in loc], distance_m=round((eye - loc).length, 2))
    return loc, nv


# close-ups at 30-50 cm with the lamp beside the camera (grazing)
if ROOM == 'alcove':
    c0 = spec.mask_niches[0][0]
    ca, cb, calong, cn = room.wall(4)
    cc = ca.lerp(cb, 0.5)
    closeup((cc.x + calong.x * 1.55, cc.y + calong.y * 1.55, 1.3), 'closeup_niche_wall.png', 0.42)
    pit_c = spec.props[0]['pos']
    closeup((pit_c[0] + 1.0, pit_c[1], 0.0), 'closeup_floor.png', 0.45, up=0.0, side=0.5)
    closeup((-3.0, 1.6, 2.5), 'closeup_ceiling.png', 0.45, side=0.4)
else:
    f = spec.fire
    closeup((f[0] + 0.7, f[1] + 0.2, 2.75), 'closeup_soot_ceiling.png', 0.45, side=0.4)
    closeup((f[0] + 1.2, f[1] - 0.3, 0.0), 'closeup_floor.png', 0.45, side=0.5)
    c0 = spec.mask_niches[0][0]
    closeup((c0.x, c0.y, 1.3), 'closeup_niche_wall.png', 0.42)

# an opening, with the neighbouring tunnel piece
NEIGH = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'TT_Straight_4.fbx')
try:
    pos, out = sockets[-1] if ROOM == 'dwelling' else sockets[0]
    known = set(o.name for o in bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=NEIGH)
    fresh = [o for o in bpy.data.objects if o.name not in known]
    pc = max([o for o in fresh if o.type == 'MESH'], key=lambda o: len(o.data.polygons))
    pe = next(o for o in fresh if o.type == 'EMPTY')
    arrow = pe.matrix_world.col[2]
    yaw = math.atan2(-out.y, -out.x) - math.atan2(arrow.y, arrow.x)
    pc.rotation_euler = (0.0, 0.0, yaw)
    off = Matrix.Rotation(yaw, 4, 'Z') @ pe.location.copy()
    pc.location = Vector((pos.x, pos.y, 0)) - off
    for o in fresh:
        o.hide_render = o is not pc
    pmat = bpy.data.materials.new('rn_neigh')
    pmat.diffuse_color = (0.4, 0.3, 0.2, 1)
    # the neighbour has no UV2 bake: plain colour instead
    for s in range(len(pc.data.materials)):
        mm = bpy.data.materials.new('rn_plain%d' % s)
        mm.use_nodes = True
        b = next(n for n in mm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs['Base Color'].default_value = PAL[0] + (1,)
        b.inputs['Roughness'].default_value = 0.95
        pc.data.materials[s] = mm
    eye = Vector((pos.x, pos.y, 0)) - out * 2.4 + Vector((0, 0, 1.5))
    shot(eye, Vector((pos.x, pos.y, 1.0)) + out * 1.5, 'opening_with_neighbour.png', 500.0, lamp_at=(eye.x, eye.y, eye.z + 0.5), fov=75)
    # the same opening seen from inside the neighbour tunnel
    eye2 = Vector((pos.x, pos.y, 0)) + out * 2.6 + Vector((0, 0, 1.4))
    shot(eye2, Vector((pos.x, pos.y, 1.2)) - out * 2.0, 'opening_from_tunnel.png', 500.0, lamp_at=(eye2.x, eye2.y, eye2.z + 0.4), fov=75)
except Exception as ex:
    log('NOTE: opening picture with neighbour failed: %r' % ex)

if ROOM == 'dwelling':
    mc, mo, ma = spec.mouth
    mc = Vector((mc.x, mc.y, 0.0))
    mo = Vector((mo.x, mo.y, 0.0))
    ma = Vector((ma.x, ma.y, 0.0))
    # a close-up of the soot on the ceiling right round the flue's lower end (from below, 45 cm)
    fl = spec.flue
    f0 = Vector(fl['points'][0])
    hit = bvh.ray_cast(Vector((f0.x + 0.35, f0.y, 1.2)), Vector((0, 0, 1)), 6.0)
    if hit[0] is not None:
        eye_ = Vector((f0.x + 0.55, f0.y - 0.35, hit[0].z - 0.5))
        shot(eye_, Vector((f0.x, f0.y, hit[0].z - 0.05)), 'closeup_flue_ceiling_soot.png', 24.0, lamp_at=(eye_.x + 0.3, eye_.y, eye_.z - 0.05), fov=75)
    # outside: the whole face in daylight, and the flue exit with the soot streak
    eye = mc + mo * 9.0 + Vector((0, 0, 3.2)) + ma * 1.5
    shot(eye, Vector((mc.x, mc.y, 3.0)), 'exterior_cliff_face_day.png', 0.0, day=True, sun=True, fov=60)
    ex = Vector(fl['points'][-1])
    eye = ex + mo * 3.2 + Vector((0, 0, 0.9)) + ma * 0.6
    shot(eye, ex + Vector((0, 0, 1.0)), 'exterior_flue_soot_streak_day.png', 0.0, day=True, sun=True, fov=55)
    # the door opening from the terrace, and one window with its tarp from inside
    eye = mc + mo * 4.0 + Vector((0, 0, 1.6))
    shot(eye, mc + Vector((0, 0, 1.2)), 'exterior_door_opening_day.png', 0.0, day=True, sun=True, fov=60)
    for wi, wd in enumerate(spec.windows):
        wc_ = Vector(wd['center'])
        wo_ = Vector((wd['out'][0], wd['out'][1], 0))
        eye = wc_ - wo_ * 1.6 + Vector((0, 0, 0.5))
        shot(eye, wc_ + Vector((0, 0, 0.3)), 'window_tarp_inside_%d.png' % (wi + 1), 160.0, lamp_at=(eye.x, eye.y, eye.z + 0.5), fov=70)
        eye = wc_ + wo_ * 3.2 + Vector((0, 0, 0.6))
        shot(eye, wc_ + Vector((0, 0, 0.3)), 'window_outside_%d.png' % (wi + 1), 0.0, day=True, sun=True, fov=60)
    if getattr(spec, 'screen', None):
        # v2: the front screen in the mouth. Three-quarter view as in the reference, the screen from the terrace, a 40 cm close-up of a
        # nailed sheet (outside, daylight) and the screen from inside
        scs = spec.screen
        sc3 = Vector((scs['centre'][0], scs['centre'][1], 0.0))
        ac3 = Vector((scs['across'][0], scs['across'][1], 0.0))
        eye = mc + mo * 17.0 - ma * 3.0 + Vector((0, 0, 4.2))
        shot(eye, mc + mo * 1.0 + Vector((0, 0, 4.6)), 'exterior_full_face_day.png', 0.0, day=True, sun=True, fov=52)
        eye = mc + mo * 8.5 - ma * 4.5 + Vector((0, 0, 3.4))
        shot(eye, mc + mo * 1.0 + Vector((0, 0, 2.4)), 'exterior_three_quarter_day.png', 0.0, day=True, sun=True, fov=60)
        eye = sc3 + mo * 3.6 + Vector((0, 0, 1.5))
        shot(eye, sc3 + Vector((0, 0, 1.35)), 'exterior_screen_day.png', 0.0, day=True, sun=True, fov=58)
        for k_, (xx, zz) in enumerate(((scs['door_x'] + scs['door_w'] / 2 + 0.55, 1.62), (scs['door_x'] - 0.25, scs['door_h'] + 0.2))):
            tgt = sc3 + ac3 * xx + Vector((0, 0, zz))
            eye = tgt + mo * 0.4 + ac3 * 0.12 + Vector((0, 0, 0.06))
            shot(eye, tgt, 'closeup_screen_plastic_%d_day.png' % (k_ + 1), 0.0, day=True, sun=True, fov=60)
        eye = sc3 - mo * 2.6 + Vector((0, 0, 1.5)) + ac3 * 0.4
        shot(eye, sc3 + Vector((0, 0, 1.3)), 'screen_inside_day.png', 60.0, day=True, sun=True, lamp_at=(eye.x, eye.y, eye.z + 0.5), fov=75)
    # from inside towards the door, daylight
    eye = mc - mo * 3.2 + Vector((0, 0, 1.5))
    shot(eye, mc + Vector((0, 0, 1.2)) + mo * 2.0, 'inside_to_door_day.png', 150.0, day=True, sun=True, lamp_at=(eye.x, eye.y, eye.z + 0.5), fov=80)
    # the cliff comparison: a piece of Cliff_ErodedSandstoneWall (its own tan sandstone material) standing next to the room's outer face
    try:
        cf = os.path.join(ADDON, 'Prefabs', 'Rocks', 'Cliffs', 'Cliff_ErodedSandstoneWall', 'Cliff_ErodedSandstoneWall.fbx')
        known = set(o.name for o in bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=cf)
        fresh = [o for o in bpy.data.objects if o.name not in known]
        cl = [o for o in fresh if o.type == 'MESH']
        cl0 = max(cl, key=lambda o: len(o.data.polygons))
        for o in fresh:
            o.hide_render = o is not cl0
        bb = [cl0.matrix_world @ Vector(c) for c in cl0.bound_box]
        ext = [max(v[i] for v in bb) - min(v[i] for v in bb) for i in range(3)]
        log('cliff piece: %s extent %s uv layers %s' % (cl0.name, [round(e, 1) for e in ext], [u.name for u in cl0.data.uv_layers]))
        REPORT['cliff_piece'] = dict(extent=[round(e, 1) for e in ext], uv_layers=[u.name for u in cl0.data.uv_layers])
        # face direction: area-weighted horizontal mean normal of the piece's large faces
        me_ = cl0.data
        nacc = Vector((0, 0, 0))
        for p in me_.polygons:
            nw = (cl0.matrix_world.to_3x3() @ p.normal)
            if abs(nw.z) < 0.5:
                nacc += nw * p.area
        fd_ = Vector((nacc.x, nacc.y, 0.0))
        fd_ = fd_.normalized() if fd_.length > 1e-6 else Vector((0, -1, 0))
        # turn the piece so its face looks along the room's 'out', put it beside the room: its face plane through the room's outer face
        rot = fd_.rotation_difference(mo).to_matrix().to_4x4()
        cl0.matrix_world = rot @ cl0.matrix_world
        bb = [cl0.matrix_world @ Vector(c) for c in cl0.bound_box]
        cen = sum(bb, Vector()) / 8.0
        face_pl = (Vector(fl['points'][0]) - Vector(fl['points'][0])).dot(mo)
        facepts = [v for v in bb]
        far = max(v.dot(mo) for v in facepts)
        room_face = (mc.dot(mo)) + SHELL
        cl0.location += mo * (room_face - far)
        bb = [cl0.matrix_world @ Vector(c) for c in cl0.bound_box]
        lat_lo = min(v.dot(ma) for v in bb)
        lat_hi = max(v.dot(ma) for v in bb)
        room_lo = min((Vector((c.x, c.y, 0))).dot(ma) for c in room.corners)
        cl0.location += ma * ((room_lo - 0.1) - lat_hi)
        cl0.location.z -= min((cl0.matrix_world @ Vector(c)).z for c in cl0.bound_box) - (-2.0)
        cmat = layer_mat('rn_cliff_cmp', (False, CLIFF_COLOUR, 0.0), nmode='both', mask_i=bpy.data.images.load(os.path.join(ADDON, 'Prefabs', 'Rocks', 'Cliffs', 'Cliff_ErodedSandstoneWall', 'Cliff_ErodedSandstoneWall_MASK.tif'), check_existing=True),
                         nrm_i=bpy.data.images.load(os.path.join(ADDON, 'Prefabs', 'Rocks', 'Cliffs', 'Cliff_ErodedSandstoneWall', 'Cliff_ErodedSandstoneWall_NMO.tif'), check_existing=True),
                         ao_i=False, uv1n=cl0.data.uv_layers[0].name, uv2n=cl0.data.uv_layers[0].name, dirt_i=bpy.data.images.new('blank', 4, 4))
        for i in range(len(cl0.data.materials)):
            cl0.data.materials[i] = cmat
        cl0.hide_render = False
        # the cliff material of the cliff piece: tilings of the CLIFF (10 / 32.6 / 26.6 / 21.4), not the room's: show the real neighbour
        nt_c = cmat.node_tree
        cliff_til = {0: 10.0, 1: 32.6, 2: 26.6, 3: 21.4}
        k = 0
        for n_ in nt_c.nodes:
            if n_.type == 'MAPPING':
                t_ = cliff_til[k]
                n_.inputs['Scale'].default_value = (t_, t_, 1.0)
                k += 1
        eye = mc + mo * 14.0 + Vector((0, 0, 4.0)) + ma * 1.0
        shot(eye, Vector((room_lo - 3.0, mc.y, 3.0)) if False else (mc + mo * 0.0 + ma * -2.5 + Vector((0, 0, 3.0))), 'cliff_comparison_day.png', 0.0, day=True, sun=True, fov=55)
        eye = mc + mo * 5.0 + Vector((0, 0, 3.6)) + ma * -1.0
        shot(eye, mc + ma * -3.2 + Vector((0, 0, 3.3)), 'cliff_comparison_close_day.png', 0.0, day=True, sun=True, fov=45)
    except Exception as ex_:
        import traceback
        log('NOTE: cliff comparison failed: %r' % (ex_,))
        traceback.print_exc()
log('DONE')
