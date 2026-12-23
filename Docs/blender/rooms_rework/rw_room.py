"""Rework of an old dug TT room (tunnelkit_build_rooms*.py, 2026-12-06) after the karez / cave bake approach:
  * big forms on the ENGINE model, by moving its existing vertices (no new triangles): rounder corners (floor and ceiling too),
    the room's own asymmetric forms (rw_recipes.py: vault, sag, lean, a slump, heaps, worn paths) and a stronger mid relief
  * small forms (pick marks, pockmarks, spalls, cracks, gouges, clods, plaster cracks) only on a dense copy (high poly), baked
    into the room's own global normal map + cavity AO (<room>_NMO.tif) on UV set 2 'Atlas' (inside faces seen from the room only)
  * a layer mask (<room>_MASK.tif, R fresh earth, G trodden floor dust, B soot) baked from the high poly's colours
  * LOD1 / LOD2 decimated again from the new LOD0 (UV seams of both sets, material borders and the joint planes kept), never more
    triangles than before; the collider (UTM_) is the new LOD0, as before
Openings: only the joint ring stays exact (nothing moves within 0.4 m of the joint plane, full effect from 0.8 m); the doorway's
edge (tube against room wall) gets a fillet of RW_DOOR_R (rw_doors.py) before anything else moves. RW_DOOR_ZONE=wide: the v1 rule
(nothing moves in the doorway tube and 0.25 m in front of the wall, full effect 1.25 m further in, no fillet). The vertices
near the TT_Pow_<room> model (lamp arms, cables) stay where they are (RW_POW_KEEP=0: ignore it).

  blender --factory-startup -b --python-exit-code 1 --python rw_room.py
Env: RW_ROOM (TT_Room_Kitchen), RW_SRC (the installed FBX), RW_POW (the TT_Pow model), RW_OUT (staging folder, never the addon),
     RW_BAKE 1, RW_NMO_RES 4096, RW_MASK_RES 2048, RW_HP_EDGE 0.02, RW_AMP 1.0 (big forms), RW_RELIEF 1.0 (mid relief),
     RW_ROUND 1.0 (corner rounding), RW_FINE 1.0 (baked detail depth), RW_POW_KEEP 1,
     RW_DOOR_ZONE ring|wide (ring), RW_DOOR_R 0.2 (doorway fillet radius, 0: no fillet), RW_DOOR_KEEP 0.4 (exact this far in front
     of the joint plane, full effect from twice that), RW_DOOR_MODE dive|flush (dive, see rw_doors.py), RW_DOOR_UV 1|2|0 (1: the
     tube's UV1 re-measured along it; 2: also round it; 0: kit UV1), RW_DOOR_FOOT 0 (m: the fillet also fades in over this
     height from the doorway's floor; 0: by the profile normal only), RW_DOOR_FOOT_FLAT 0, RW_DOOR_SHEAR_K 0 (see rw_doors.py),
     LODs: RW_LOD_FILLET 0 (1: decimate the filleted LOD0; 0: the LODs are decimated without the doorway fillet), RW_LOD_DOOR_TUBE
     0|1|2 (protect nothing / the tubes' start rings / their first 0.36 m), RW_LOD_PER_ISLAND 0, RW_LOD_FLIP_ROUNDS 1,
     RW_LOD_FLIP_R 0.12, RW_LOD_TURN_BACK 1 (faces the decimator turned over, seen from the room, are turned back),
     RW_SHARP_HIDDEN 25 (deg; edges between a visible and a hidden face bent more than this are sharp; 0: off),
     RW_DOOR_WEAR 0.75 (pick marks and gouges cut by this within 12-45 cm of the doorway seams; 0: off),
     RW_FOLD_ROUNDS 20 (fallback rounds per stage for faces still folded after the even-out; v1 6)"""
import bpy, bmesh, math, os, sys, json, time
import numpy as np
from mathutils import Vector, noise as mn, kdtree
from mathutils.bvhtree import BVHTree

T0 = time.time()
E = lambda k, d: os.environ.get(k, d)
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ROOM = E('RW_ROOM', 'TT_Room_Kitchen')
SRC = E('RW_SRC', os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', ROOM + '.fbx'))
POW = E('RW_POW', os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Rooms', 'TT_Pow_' + ROOM[3:] + '.fbx'))
OUT = E('RW_OUT', os.path.join(os.environ.get('TEMP', 'C:/Temp'), 'rooms_rework'))
assert not os.path.abspath(OUT).lower().startswith(ADDON.lower()), 'never stage inside the addon'
BAKE = E('RW_BAKE', '1') == '1'
NMO_RES = int(E('RW_NMO_RES', '4096'))
MASK_RES = int(E('RW_MASK_RES', '2048'))
HP_EDGE = float(E('RW_HP_EDGE', '0.02'))
AMP = float(E('RW_AMP', '1.0'))
RELIEF = float(E('RW_RELIEF', '1.0'))
ROUND = float(E('RW_ROUND', '1.0'))
FINE = float(E('RW_FINE', '1.0'))
FROM_REWORKED = E('RW_FROM_REWORKED', '0') == '1'
LOD0_OPT = E('RW_LOD0_OPT', '1') == '1'
LOD0_RATIO = float(E('RW_LOD0_RATIO', '0.42'))
LOD0_PLANAR_DEG = float(E('RW_LOD0_PLANAR_DEG', '4.5'))
LOD0_CURV_DEG = float(E('RW_LOD0_CURV_DEG', '15.0'))
BUMP_BOOST = float(E('RW_BUMP_BOOST', '1.35'))
if LOD0_OPT:
    FINE *= BUMP_BOOST
POW_KEEP = E('RW_POW_KEEP', '1') == '1'
DOOR_ZONE = E('RW_DOOR_ZONE', 'ring')
DOOR_R_ENV = float(E('RW_DOOR_R', '0.2'))
DOOR_KEEP = float(E('RW_DOOR_KEEP', '0.4'))
CAGE, RAY = 0.06, 0.14
Z = Vector((0, 0, 1))
os.makedirs(OUT, exist_ok=True)
REPORT = {'room': ROOM, 'src': SRC, 'env': {k: v for k, v in os.environ.items() if k.startswith('RW_')}}


def log(*a):
    print('[rw %6.1fs]' % (time.time() - T0), *a, flush=True)


def clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def smoothstep(a, b, x):
    if a == b:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


exec(compile(open(os.path.join(HERE, 'rw_recipes.py'), encoding='utf-8').read(), 'rw_recipes.py', 'exec'))
exec(compile(open(os.path.join(HERE, 'rw_doors.py'), encoding='utf-8').read(), 'rw_doors.py', 'exec'))
R = recipe(ROOM)
SEED = Vector((R['seed'] * 1.37, R['seed'] * 2.11, R['seed'] * 0.53))

# ---------------------------------------------------------------------------------------------------------------------
# Read the installed model

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC, use_custom_normals=False)
objs = {o.name: o for o in bpy.data.objects}
lod0 = objs[ROOM + '_LOD0']
old_lods = [objs[n] for n in sorted(objs) if n.startswith(ROOM + '_LOD') and n != ROOM + '_LOD0']
utm = objs['UTM_' + ROOM]
empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
others = [o for o in bpy.data.objects if o.type == 'MESH' and o not in [lod0, utm] + old_lods]
assert not others, 'unexpected meshes: %s' % [o.name for o in others]


def tri_count(o):
    me = o.data
    me.calc_loop_triangles()
    per = {}
    for t in me.loop_triangles:
        nm = me.materials[t.material_index].name.split('.')[0]
        per[nm] = per.get(nm, 0) + 1
    return {'tris': len(me.loop_triangles), 'per_material': per}


REPORT['before'] = {o.name: tri_count(o) for o in [lod0] + old_lods + [utm]}
log('before', json.dumps(REPORT['before']))
assert all(len(p.vertices) == 3 for p in lod0.data.polygons), 'LOD0 is not triangles only'
sockets = []
for e in empties:
    if e.name.split('.')[0].isdigit():
        m = e.matrix_world
        out = m.to_3x3() @ Vector((0, 0, 1))
        out.z = 0
        sockets.append((m.translation.copy(), out.normalized()))
REPORT['sockets'] = [[list(map(lambda x: round(x, 4), s)), list(map(lambda x: round(x, 4), o))] for s, o in sockets]
log('sockets', REPORT['sockets'])

pow_tree = None
if POW_KEEP and os.path.exists(POW):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=POW, use_custom_normals=False)
    fresh = [o for o in bpy.data.objects if o not in before]
    pts = []
    for o in fresh:
        if o.type == 'MESH' and o.name.endswith('_LOD0'):
            pts += [o.matrix_world @ v.co for v in o.data.vertices]
    pow_tree = kdtree.KDTree(len(pts))
    for i, p in enumerate(pts):
        pow_tree.insert(p, i)
    pow_tree.balance()
    for o in fresh:
        d = o.data
        bpy.data.objects.remove(o)
        if d and d.users == 0 and isinstance(d, bpy.types.Mesh):
            bpy.data.meshes.remove(d)
    log('pow model: %d vertices kept clear of (%s)' % (len(pts), os.path.basename(POW)))
REPORT['pow'] = os.path.basename(POW) if pow_tree else None


def door_w(p):
    """ring: 0 within RW_DOOR_KEEP of the joint plane (the joint ring, sleeve and tongue), 1 from twice that.
    wide (v1): 0 in the doorway tube and 0.25 m in front of the wall, 1 from 1.25 m further in or 2.2 m to the side"""
    w = 1.0
    for sp, out in sockets:
        rel = p - sp
        along = rel.dot(out)
        lat = rel - out * along
        side = math.hypot(lat.x, lat.y)
        if side > 2.3:
            continue
        if DOOR_ZONE == 'wide':
            wa = smoothstep(1.45, 2.45, -along)
            wl = smoothstep(1.3, 2.2, side)
            w = min(w, max(wa, wl))
        else:
            w = min(w, smoothstep(DOOR_KEEP, 2 * DOOR_KEEP, -along))
    return w


def pow_w(p):
    if pow_tree is None:
        return 1.0
    _, _, d = pow_tree.find(p)
    return smoothstep(0.15, 0.6, d)


def keep_w(p):
    return door_w(p) * pow_w(p)


# ---------------------------------------------------------------------------------------------------------------------
# Big forms on LOD0

def uv1_ratios(me):
    uv = me.uv_layers[0].data
    r = []
    for p in me.polygons:
        q = [uv[i].uv for i in p.loop_indices]
        ua = 0.5 * abs((q[1].x - q[0].x) * (q[2].y - q[0].y) - (q[2].x - q[0].x) * (q[1].y - q[0].y))
        r.append(ua / max(p.area, 1e-12))
    return np.array(r)



me0 = lod0.data
MAT = {m.name.split('.')[0]: i for i, m in enumerate(me0.materials)}
M_EARTH, M_GROUND = MAT['TT_Earth'], MAT['TT_Ground']
RAT_OLD = uv1_ratios(me0)
JUNCTION, ROOM_ISL, ISL = [], None, None
if not FROM_REWORKED:
    bm = bmesh.new()
    bm.from_mesh(me0)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    src_co = {v: v.co.copy() for v in bm.verts}
    src_fn = {f: f.normal.copy() for f in bm.faces}
    # the doorways' edges first (rw_doors.py): a fillet over the seam of room wall and doorway tube
    if DOOR_ZONE != 'wide' and DOOR_R_ENV > 0:
        REPORT['doors'], JUNCTION, ROOM_ISL, ISL = fillet_doors(bm, sockets, DOOR_R_ENV, log)
        bm.normal_update()
        _ff = [f for f in bm.faces if f.calc_area() > 1e-7 and f.normal.dot(src_fn[f]) < 0.3]
        REPORT['doors_folded_by_fillet'] = len(_ff)
        REPORT['doors_folded_at'] = [[round(x, 2) for x in f.calc_center_median()] + [round(f.normal.dot(src_fn[f]), 2)] for f in _ff[:30]]
        fmv = [(v.co - src_co[v]).length for v in bm.verts]
        FILLET_DISP = {v.index: v.co - src_co[v] for v in bm.verts if (v.co - src_co[v]).length > 1e-6}
        REPORT['doors_fillet_moves'] = dict(vertices=sum(1 for m in fmv if m > 1e-6), max_mm=round(1000 * max(fmv), 1))
        log('doorway fillet:', REPORT['doors_fillet_moves'])
    inner = [v for v in bm.verts if v.link_faces and all(f.material_index == M_EARTH for f in v.link_faces)]
    inner_set = set(inner)
    orig = {v: v.co.copy() for v in bm.verts}
    facing = {f: f.normal.copy() for f in bm.faces}
    W = {v: keep_w(v.co) for v in inner}
    PROT = {v: R['protect'](v.co) for v in inner}
    # normal-based moves (rounding, relief, floor bowl) stay off the doorway tubes and fade in from the seam with the room
    if JUNCTION:
        _jkd = kdtree.KDTree(len(JUNCTION))
        for _i, _p in enumerate(JUNCTION):
            _jkd.insert(_p, _i)
        _jkd.balance()
        JW = {v: (smoothstep(0.08, 0.3, _jkd.find(v.co)[2]) if ISL[v] == ROOM_ISL else 0.0) for v in inner}
    else:
        JW = {v: 1.0 for v in inner}


    def smoothed_normals(iters=4):
        n = {}
        for v in inner:
            s = Vector()
            for f in v.link_faces:
                s += f.normal * f.calc_area()
            n[v] = s.normalized() if s.length > 1e-12 else Vector(v.normal)
        for _ in range(iters):
            nn = {}
            for v in inner:
                s = n[v] * 2.0
                for e in v.link_edges:
                    o = e.other_vert(v)
                    if o in n:
                        s += n[o]
                nn[v] = s.normalized() if s.length > 1e-12 else n[v]
            n = nn
        return n


    # A: rounder corners: normal-only relaxation on and next to creases (floor/wall, wall/ceiling, niche and platform edges)
    sharp = set()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(22):
            sharp.update(v for v in e.verts if v in inner_set)
    ring = set(sharp)
    for _ in range(3):
        ring |= {e.other_vert(v) for v in ring for e in v.link_edges if e.other_vert(v) in inner_set}
    start = {v: v.co.copy() for v in ring}
    for it in range(14 if ROUND > 0 else 0):
        nrm = smoothed_normals(1) if it % 4 == 0 else nrm
        new = {}
        for v in ring:
            k = 0.5 * ROUND * W[v] * JW[v] * (0.25 + 0.75 * PROT[v]) * (1.0 if v in sharp else 0.6)
            if k <= 0 or not v.link_edges:
                continue
            avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            n = nrm[v]
            new[v] = v.co + n * ((avg - v.co).dot(n) * k)
        for v, p in new.items():
            d = p - start[v]
            lim = 0.15 * (0.3 + 0.7 * PROT[v])
            if d.length > lim:
                p = start[v] + d.normalized() * lim
            v.co = p
    bm.normal_update()
    round_moves = [(v.co - orig[v]).length for v in ring]
    log('rounding: %d vertices near creases, mean %.1f mm, max %.0f mm' % (len(ring), 1000 * np.mean(round_moves), 1000 * max(round_moves)))

    # B + C: the recipe's forms and the mid relief
    nrm = smoothed_normals(5)


    def fbm(p, f, octaves=3):
        s, a, tot = 0.0, 1.0, 0.0
        for i in range(octaves):
            s += a * mn.noise(p * f * (2.03 ** i) + SEED + Vector((i * 3.1, i * 1.7, i * 5.3)))
            tot += a
            a *= 0.5
        return s / tot


    FLOOR_RELIEF = float(E('RW_FLOOR_RELIEF', '0.03'))
    FLOOR_BOWL = float(E('RW_FLOOR_BOWL', '0.05'))
    wall_pts = [Vector((v.co.x, v.co.y, 0.0)) for v in inner if abs(nrm[v].z) < 0.3 and 0.4 < v.co.z < 1.6]
    wall_kd = kdtree.KDTree(len(wall_pts)) if wall_pts else None
    for i, q in enumerate(wall_pts):
        wall_kd.insert(q, i)
    if wall_kd:
        wall_kd.balance()
    moves = {}
    for v in inner:
        w = W[v]
        if w <= 0:
            continue
        p, n = v.co.copy(), nrm[v]
        fl = smoothstep(0.45, 0.85, n.z)
        ce = smoothstep(0.45, 0.85, -n.z)
        wa = clamp01(1.0 - fl - ce)
        d = R['warp'](p) * AMP * (JW[v] if JUNCTION else 1.0)
        # mid relief, along the normal (positive = into the earth): walls most, then the ceiling, the floor least
        amp = (0.055 * wa + 0.035 * ce + FLOOR_RELIEF * fl) * RELIEF * PROT[v] * JW[v]
        if fl > 0.05 and p.z < 0.35:                 # the floor rises a little towards the walls (swept and trodden in the middle)
            dw = wall_kd.find(Vector((p.x, p.y, 0.0)))[2] if wall_kd else 9.0
            d += Z * (fl * FLOOR_BOWL * (1.0 - smoothstep(0.1, 0.8, dw)) * AMP * JW[v])
        rel = fbm(p, 0.75) + 0.45 * fbm(p * Vector((1.0, 1.0, 1.8)), 1.9, 2)      # flatter horizontal swells: the dig courses
        d += -n * (amp * rel)
        moves[v] = d * w
    for v, d in moves.items():
        v.co += d
    bm.normal_update()

    # folds: where a triangle turned over, even the move out with the neighbours' (as tunnelkit_build_rooms.roughen does)
    held = {v for v in bm.verts if (v.co - orig[v]).length < 1e-7}
    folded_total = 0
    for _ in range(30):
        folded = {v for f in bm.faces if f.calc_area() > 1e-7 and f.normal.dot(facing[f]) < 0.3 for v in f.verts}
        if not folded:
            break
        folded_total += len(folded)
        spread = (folded | {e.other_vert(v) for v in folded for e in v.link_edges}) - held
        mv = {v: v.co - orig[v] for v in bm.verts}
        for v in spread:
            if not v.link_edges:
                continue
            avg = sum((mv[e.other_vert(v)] for e in v.link_edges), Vector()) / len(v.link_edges)
            v.co = orig[v] + mv[v].lerp(avg, 0.6)
        bm.normal_update()
    # what is still folded: its vertices (and their neighbours) fall back to the old position plus the smooth field alone, then
    # to the old position
    fallback = 0
    # 2026-12-22 v2: 6 rounds left 7 faces folded at the foot of the SE slump (half their vertices reset, half not); the 'orig'
    # stage only converges once the reset ring is wide enough. RW_FOLD_ROUNDS rounds per stage (v1: 6).
    FOLD_ROUNDS = int(E('RW_FOLD_ROUNDS', '20'))
    for stage in ('warp', 'orig'):
        for _ in range(FOLD_ROUNDS):
            bm.normal_update()
            bad = {v for f in bm.faces if f.calc_area() > 1e-7 and f.normal.dot(facing[f]) < 0.3 for v in f.verts}
            if not bad:
                break
            bad |= {e.other_vert(v) for v in bad for e in v.link_edges}
            for v in bad:
                if v in inner_set and stage == 'warp' and W.get(v, 0) > 0:
                    v.co = orig[v] + R['warp'](orig[v]) * AMP * W[v]
                else:
                    v.co = orig[v].copy()
                fallback += 1
    bm.normal_update()
    REPORT['fold_fallback_vertex_visits'] = fallback
    left_f = [f for f in bm.faces if f.calc_area() > 1e-7 and f.normal.dot(facing[f]) < 0.3]
    left_folded = len(left_f)
    REPORT['folded_left_at'] = [[round(x, 2) for x in f.calc_center_median()] + [round(f.normal.dot(facing[f]), 2), round(f.calc_area() * 1e4, 1)] for f in left_f[:60]]
    tiny = sum(1 for f in bm.faces if f.calc_area() < 1e-7)
    mv_all = np.array([(v.co - orig[v]).length for v in bm.verts])
    moved_doors = max([(v.co - src_co[v]).length for v in bm.verts if door_w(src_co[v]) <= 0.0] + [0.0])
    REPORT['deform'] = dict(rounded_vertices=len(ring), mean_move_mm=round(1000 * float(mv_all[mv_all > 1e-7].mean()), 1),
                            max_move_mm=round(1000 * float(mv_all.max()), 0), fold_fix_vertex_visits=folded_total,
                            folded_left=left_folded, tiny_faces=tiny, max_move_in_door_zone_mm=round(1000 * moved_doors, 3))
    log('deform', REPORT['deform'])
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(60))
    bm.to_mesh(me0)
    bm.free()
    me0.update()
else:
    log('FROM_REWORKED=1: keeping existing reworked big forms on LOD0')
    REPORT['deform'] = dict(skipped=True, from_reworked=True)
    # rebuild doorway junction points for door_wear() during high-poly bake
    for sp, out in sockets:
        base = sp - out * 1.2
        base = Vector((base.x, base.y, 0.0))
        lat = Z.cross(out)
        for q in PROF:
            JUNCTION.append(base + lat * q.x + Z * q.y)
    if JUNCTION:
        _jkd = kdtree.KDTree(len(JUNCTION))
        for _i, _p in enumerate(JUNCTION):
            _jkd.insert(_p, _i)
        _jkd.balance()


# UV1 (tiling) stretch from the moves: per face, the change of UV area per m2
rat_new = uv1_ratios(me0)
areas = np.array([p.area for p in me0.polygons])
chg = rat_new / np.maximum(RAT_OLD, 1e-12)
bad = (chg > 1.25) | (chg < 0.8)
REPORT['uv1_stretch_pct_area_over_25pct'] = round(100.0 * float(areas[bad].sum() / areas.sum()), 2)
log('UV1 tiling: %.2f%% of the area changed its texel density by more than 25%%' % REPORT['uv1_stretch_pct_area_over_25pct'])


# ---------------------------------------------------------------------------------------------------------------------
# Atlas (UV set 2) on the inside faces the room can see

def eye_points(me):
    """points in the room's air on a 0.35 m grid at four heights, plus a few in each doorway"""
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    inner_v = [me.vertices[i].co for p in me.polygons if p.material_index == M_EARTH for i in p.vertices]
    lo = Vector([min(c[i] for c in inner_v) for i in range(3)])
    hi = Vector([max(c[i] for c in inner_v) for i in range(3)])
    dirs = [Z, -Z, Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    eyes = []
    x = lo.x + 0.15
    while x < hi.x:
        y = lo.y + 0.15
        while y < hi.y:
            for h in (0.3, 0.9, 1.5, 2.1, 2.7, 3.4):
                p = Vector((x, y, h))
                ok = True
                hits = 0
                for d in dirs:
                    hit = tree.ray_cast(p, d, 20.0)
                    if hit[0] is None:
                        continue                        # out through an opening
                    if hit[1].dot(d) > 0 or (hit[0] - p).length < 0.12 or me.polygons[hit[2]].material_index != M_EARTH:
                        ok = False
                        break
                    hits += 1
                if ok and hits >= 4:
                    eyes.append(p)
            y += 0.35
        x += 0.35
    for sp, out in sockets:
        for k in (0.2, 0.6, 1.0):
            for h in (-0.6, 0.0, 0.7):
                eyes.append(sp - out * k + Z * h)
    return tree, eyes


def visible_faces(me):
    tree, eyes = eye_points(me)
    kd = kdtree.KDTree(len(eyes))
    for i, e in enumerate(eyes):
        kd.insert(e, i)
    kd.balance()
    vis = set()
    for p in me.polygons:
        if p.material_index != M_EARTH:
            continue
        c = p.center
        nrm_ = p.normal
        for e, _, dist in kd.find_n(c, 80):
            d = c - e
            if d.length < 1e-6 or nrm_.dot(-d) <= 0:
                continue
            L = d.length
            hit = tree.ray_cast(e, d / L, L + 0.02)
            if hit[2] == p.index or (hit[0] is not None and (hit[0] - c).length < 0.01):
                vis.add(p.index)
                break
    n_in = sum(1 for p in me.polygons if p.material_index == M_EARTH)
    log('eyes %d; visible inside faces %d of %d' % (len(eyes), len(vis), n_in))
    return vis, eyes


def add_atlas(ob, vis):
    """charts by the dominant direction of the smoothed normal (six), planar projection, packed; buried faces on one corner point"""
    me = ob.data
    fv = np.array([list(p.vertices) for p in me.polygons])
    fn = np.array([list(p.normal) for p in me.polygons])
    fa = np.array([p.area for p in me.polygons])
    nv = len(me.vertices)
    vn = np.zeros((nv, 3))
    for k in range(3):
        np.add.at(vn, fv[:, k], fn * fa[:, None])
    ed = np.unique(np.sort(np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]]), axis=1), axis=0)
    deg = np.bincount(ed.ravel(), minlength=nv).astype(np.float64)
    for _ in range(6):
        s_ = np.zeros_like(vn)
        np.add.at(s_, ed[:, 0], vn[ed[:, 1]])
        np.add.at(s_, ed[:, 1], vn[ed[:, 0]])
        vn = (vn + s_) / (1.0 + deg[:, None])
    sfn = vn[fv].mean(axis=1)
    sfn /= np.maximum(np.linalg.norm(sfn, axis=1, keepdims=True), 1e-9)
    dirs = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], dtype=np.float64)
    label = np.argmax(sfn @ dirs.T, axis=1)
    own = np.argmax(fn @ dirs.T, axis=1)
    weak = (fn * dirs[label]).sum(axis=1) < 0.2
    label[weak] = own[weak]
    visv = np.zeros(len(fv), bool)
    visv[list(vis)] = True
    bm_ = bmesh.new()
    bm_.from_mesh(me)
    bm_.faces.ensure_lookup_table()
    nb = [[g.index for e in f.edges for g in e.link_faces if g is not f] for f in bm_.faces]
    bm_.free()
    chart = np.full(len(fv), -1, np.int64)
    cid = 0
    from collections import deque
    for i in range(len(fv)):
        if chart[i] >= 0 or not visv[i]:
            continue
        q = deque([i])
        chart[i] = cid
        while q:
            u = q.popleft()
            for g in nb[u]:
                if chart[g] < 0 and visv[g] and label[g] == label[i]:
                    chart[g] = cid
                    q.append(g)
        cid += 1
    # small charts join a neighbour if that keeps the projection facing (no fold-over)
    for _ in range(3):
        counts = np.bincount(chart[chart >= 0], minlength=cid)
        for c_small in np.flatnonzero((counts > 0) & (counts < int(E('RW_CHART_MIN', '40')))):
            fs_ = np.flatnonzero(chart == c_small)
            votes = {}
            for f in fs_:
                for g in nb[f]:
                    if chart[g] >= 0 and chart[g] != c_small:
                        votes[int(chart[g])] = votes.get(int(chart[g]), 0) + 1
            for cand in sorted(votes, key=votes.get, reverse=True):
                lab = label[np.flatnonzero(chart == cand)[0]]
                if ((fn[fs_] * dirs[lab]).sum(axis=1) > 0.15).all():
                    chart[fs_] = cand
                    label[fs_] = lab
                    break
    if 'Atlas' in me.uv_layers:
        me.uv_layers.remove(me.uv_layers['Atlas'])
    uvl = me.uv_layers.new(name='Atlas')
    me.uv_layers[0].active_render = True
    co = np.array([list(v.co) for v in me.vertices])
    axes = {0: (1, 2), 1: (1, 2), 2: (0, 2), 3: (0, 2), 4: (0, 1), 5: (0, 1)}
    flips = {0: (1, 1), 1: (-1, 1), 2: (-1, 1), 3: (1, 1), 4: (1, 1), 5: (-1, 1)}   # n . (u x v) > 0: no chart mirrored
    for p in me.polygons:
        if not visv[p.index]:
            for li in p.loop_indices:
                uvl.data[li].uv = (0.5, 0.5)
            continue
        lab = int(label[p.index])
        a, b = axes[lab]
        sa, sb = flips[lab]
        for li, vi in zip(p.loop_indices, p.vertices):
            uvl.data[li].uv = (sa * co[vi, a] * 0.05, sb * co[vi, b] * 0.05)
    # every chart its own island: loops of one vertex on two charts already differ; pack
    me.uv_layers.active = uvl
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    ebm = bmesh.from_edit_mesh(me)
    for f in ebm.faces:
        f.select_set(bool(visv[f.index]))
    ebm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    bpy.ops.uv.select_all(action='SELECT')
    try:
        bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.003, shape_method='CONCAVE')
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    uvl = me.uv_layers['Atlas']
    area_uv = area_3d = 0.0
    flipped = 0
    for p in me.polygons:
        if not visv[p.index]:
            for li in p.loop_indices:
                uvl.data[li].uv = (0.997, 0.997)
            continue
        for li in p.loop_indices:
            uvl.data[li].uv = uvl.data[li].uv * 0.99
        a, b, c = [uvl.data[li].uv for li in p.loop_indices[:3]]
        sa_ = ((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)) / 2
        flipped += sa_ < 0
        area_uv += abs(sa_)
        area_3d += p.area
    dens = math.sqrt(area_uv / max(area_3d, 1e-9)) * NMO_RES
    n_ch = len(np.unique(chart[chart >= 0]))
    global CHART
    CHART = chart
    log('atlas: %d charts, coverage %.1f%%, %.0f px/m at %d, %d mirrored triangles' % (n_ch, 100 * area_uv, dens, NMO_RES, flipped))
    return dict(charts=n_ch, coverage_pct=round(100 * area_uv, 1), px_per_m=round(dens), mirrored_tris=int(flipped),
                visible_area_m2=round(area_3d, 1))


# ---------------------------------------------------------------------------------------------------------------------
# High poly: the small forms

def cell_rand(pt, k=0.0):
    return (math.sin(pt.x * 127.1 + pt.y * 311.7 + pt.z * 74.7 + k * 19.3) * 43758.5453) % 1.0


def frame(n):
    t = Z.cross(n)
    if t.length < 0.3:
        t = Vector((1, 0, 0))
    t.normalize()
    return t, n.cross(t).normalized()


def strokes(p, n, f, off, chance, L, Wd, depth, ang_base, ang_jit, asym=0.5):
    """elongated scoops (pick marks, gouges) on the surface: the four nearest feature points of a 3D Voronoi each may carry one"""
    d, pts = mn.voronoi(p * f + off, distance_metric='DISTANCE', exponent=2.0)
    t, b = frame(n)
    h = 0.0
    for k in range(4):
        c = pts[k]
        r = cell_rand(c)
        if r >= chance:
            continue
        cw = (c - off) / f                                    # the feature point in metres
        rel = p - cw
        a = ang_base + ang_jit * (cell_rand(c, 1.0) - 0.5) * 2
        dirv = t * math.cos(a) + b * math.sin(a)
        s = rel.dot(dirv)
        q = rel.dot(n.cross(dirv))
        Lk = L * (0.6 + 0.8 * cell_rand(c, 2.0))
        Wk = Wd * (0.7 + 0.6 * cell_rand(c, 3.0))
        e = (s / Lk) ** 2 + (q / Wk) ** 2
        if e < 1.0:
            prof = (1.0 - e) ** 0.8
            bite = 1.0 + asym * (s / Lk)                      # deeper where the blade went in
            h -= depth * (0.6 + 0.8 * cell_rand(c, 4.0)) * prof * bite
        elif e < 1.5 and s / Lk > 0.4:
            h += 0.25 * depth * (1.5 - e) * 2                 # the little ridge of pushed earth at the end
    return h


# 2026-12-22 v2 previews: the room lamp hangs 8 cm under the S doorway's lintel; its grazing light turned the pick marks on the
# new fillet into a row of dark teeth along the arch. Doorway edges are rubbed smooth by shoulders and hands anyway: within
# 12 cm of the seam of room wall and doorway (fading out by 45 cm) pick marks and gouges are cut by RW_DOOR_WEAR (0: off).
DOOR_WEAR = float(E('RW_DOOR_WEAR', '0.75'))


def door_wear(p):
    if DOOR_WEAR <= 0 or not JUNCTION:
        return 0.0
    return DOOR_WEAR * (1.0 - smoothstep(0.12, 0.45, _jkd.find(p)[2]))


def fine(p, n):
    """metres along the normal INTO THE VOID (negative: into the earth) of the small forms, and the mask (r, g, b)"""
    dwear = door_wear(p)
    fl = smoothstep(0.55, 0.85, n.z)
    ce = smoothstep(0.55, 0.85, -n.z)
    wa = clamp01(1.0 - fl - ce)
    plaster = R['plaster'](p)
    slump = R['slump'](p)
    worn = R['worn'](p) * fl
    # grain
    h = 0.0028 * mn.noise(p * 34.0 + SEED) + 0.0014 * mn.noise(p * 83.0 + SEED * 2.0)
    # dig courses: shallow horizontal swells of the work faces
    h += 0.0045 * wa * (1 - plaster) * math.sin(p.z * 2 * math.pi / 0.42 + 2.2 * mn.noise(p * 0.6 + SEED))
    # pick / mattock marks, in patches of one swing direction; on walls and the ceiling, few on the floor, none on plaster
    work = (wa + 0.8 * ce + 0.15 * fl) * (1.0 - plaster) * (1.0 - 0.6 * worn) * (1.0 - dwear)
    rough = 0.0
    if work > 0.02:
        patch = mn.noise(p * 0.45 + SEED * 3.0)
        ang = math.radians(60 + 55 * patch)                   # 5..115 deg from the horizontal, by patch
        dens = 0.55 + 0.35 * smoothstep(-0.3, 0.4, mn.noise(p * 0.8 + Vector((4.4, 1.2, 0.3))))
        rough += strokes(p, n, 7.5, SEED, dens, 0.065, 0.022, 0.009, ang, 0.5)
        rough += 0.6 * strokes(p, n, 12.0, SEED + Vector((9.1, 2.2, 7.7)), 0.4, 0.04, 0.014, 0.006, ang + 0.3, 0.8)
        h += work * rough
    # gouges: a few long deep scrapes
    if wa > 0.05:
        h += wa * (1 - plaster) * (1.0 - dwear) * strokes(p, n, 1.6, SEED + Vector((3.3, 8.8, 1.1)), 0.22, 0.24, 0.02, 0.022, math.radians(8), 0.6, 0.2)
    # pockmarks (fallen-out grit) and small embedded stones
    d, pts = mn.voronoi(p * 16.0 + SEED * 0.7, distance_metric='DISTANCE', exponent=2.5)
    r0 = cell_rand(pts[0])
    if r0 < 0.18 * (1 - plaster):
        k = max(0.0, 1.0 - d[0] / (0.32 + 0.2 * r0))
        h -= (0.004 + 0.008 * r0) * k ** 1.5
    elif r0 > 0.94:
        k = max(0.0, 1.0 - (d[0] / (0.3 + 0.15 * r0)) ** 2)
        h += 0.006 * math.sqrt(k) * (1 - plaster)
    # spalled patches: a flake of the face fell off, crisp rim, rough bed, fresh earth in it
    blob = mn.noise(p * 1.7 + SEED * 1.9) + 0.35 * mn.noise(p * 4.6 + SEED * 0.3)
    region = smoothstep(-0.1, 0.3, mn.noise(p * 0.5 + Vector((2.0, 7.0, 1.0))))
    spall = smoothstep(0.42, 0.47, blob) * region * (wa + 0.6 * ce) * (1 - plaster) * (1.0 - 0.5 * dwear)
    h -= spall * (0.022 + 0.006 * mn.noise(p * 13.0 + SEED))
    # cracks: ridged noise lines, mostly vertical on walls; tension cracks round the slump; a net of shrink cracks on plaster
    q = p + Vector((0.3, 0.3, 0.3)) * mn.noise(p * 1.1 + SEED * 5.0)
    rid = 1.0 - abs(mn.noise(Vector((q.x * 1.3, q.y * 1.3, q.z * 0.45)) + SEED * 0.9))
    cmask = max(smoothstep(0.05, 0.4, mn.noise(p * 0.33 + Vector((5.5, 3.3, 9.9)))), slump)
    crack = smoothstep(0.972, 0.993, rid) * cmask * (1 - plaster * 0.7)
    h -= 0.011 * crack
    if plaster > 0.02 or fl > 0.3:
        dv, _ = mn.voronoi(p * (6.0 if plaster > 0.02 else 3.2) + SEED * 0.4, distance_metric='DISTANCE')
        net = 1.0 - smoothstep(0.0, 0.05, dv[1] - dv[0])
        patchy = plaster + fl * smoothstep(0.1, 0.5, mn.noise(p * 0.7 + SEED * 2.6)) * (1 - worn)
        h -= 0.0035 * net * clamp01(patchy)
        h += plaster * 0.0025 * mn.noise(p * Vector((9.0, 9.0, 3.0)) + SEED)   # hand-smeared mud
    # the slump: broken clods and lumps
    if slump > 0.02:
        dc, pc = mn.voronoi(p * 5.0 + SEED * 1.3, distance_metric='DISTANCE', exponent=2.0)
        clod = max(0.0, 1.0 - (dc[0] / 0.55) ** 2)
        h += slump * (0.022 * math.sqrt(clod) * cell_rand(pc[0]) + 0.012 * mn.noise(p * 9.0 + SEED))
    # floor: grit and small stones, pressed in where people walk
    if fl > 0.05:
        dp, pp = mn.voronoi(p * 20.0 + SEED * 2.4, distance_metric='DISTANCE', exponent=2.0)
        rp = cell_rand(pp[0])
        if rp < 0.22 * (1 - 0.6 * worn):
            k = max(0.0, 1.0 - (dp[0] / (0.3 + 0.15 * rp)) ** 2)
            h += fl * (0.003 + 0.006 * rp) * math.sqrt(k)
        h -= fl * worn * 0.003 * mn.noise(p * 3.0 + SEED)
    h *= FINE
    # mask: R fresh / pale earth, G trodden floor dust, B soot
    fresh = clamp01(0.9 * spall + 0.8 * slump * (0.6 + 0.4 * mn.noise(p * 2.0 + SEED)) + 0.5 * crack
                    + 0.35 * smoothstep(0.3, 0.7, mn.noise(p * 0.9 + SEED * 4.0)) * wa)
    dust = clamp01(fl * (0.55 + 0.45 * smoothstep(-0.4, 0.5, mn.noise(p * 1.3 + SEED * 1.1))) * (1 - 0.7 * slump)
                   + 0.5 * worn + 0.25 * (1.0 - smoothstep(0.0, 0.45, p.z)) * wa)
    soot = clamp01(R['soot'](p, n) * (0.75 + 0.25 * mn.noise(p * 2.5 + SEED * 0.8)) * (1 - 0.6 * spall))
    return h, (fresh, dust, soot)


def make_hp(ob, vis):
    me = ob.data
    bm_ = bmesh.new()
    bm_.from_mesh(me)
    bm_.faces.ensure_lookup_table()
    keep = set()
    for i in vis:
        f = bm_.faces[i]
        keep.add(f)
        for v in f.verts:
            keep.update(g for g in v.link_faces if g.material_index == M_EARTH)
    bmesh.ops.delete(bm_, geom=[f for f in bm_.faces if f not in keep], context='FACES')
    for f in bm_.faces:
        f.smooth = True
    for rnd in range(14):
        long = [e for e in bm_.edges if e.calc_length() > HP_EDGE]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm_, edges=long, cuts=1, use_grid_fill=False, smooth=(0.6 if rnd < 3 else 0.0))
        bmesh.ops.triangulate(bm_, faces=[f for f in bm_.faces if len(f.verts) > 3])
    bm_.normal_update()
    log('high poly: %d triangles, displacing' % len(bm_.faces))
    col = bm_.verts.layers.float_color.new('RWMask')
    moves_ = []
    for v in bm_.verts:
        n = v.normal
        h, (r, g, b) = fine(v.co, n)
        moves_.append((v, n * h))
        v[col] = (r, g, b, 1.0)
    for v, d in moves_:
        v.co += d
    hme = bpy.data.meshes.new(ROOM + '_HP')
    bm_.to_mesh(hme)
    bm_.free()
    hp = bpy.data.objects.new(ROOM + '_HP', hme)
    bpy.context.scene.collection.objects.link(hp)
    log('high poly done: %d triangles' % len(hme.polygons))
    return hp


def _img(name, res, fill):
    im = bpy.data.images.new(name, res, res, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.tile(np.array(fill, dtype=np.float32), res * res))
    return im


def emit_material(name, attr=None, ao=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    em = nt.nodes.new('ShaderNodeEmission')
    if ao:
        a = nt.nodes.new('ShaderNodeAmbientOcclusion')
        a.samples = 16
        a.only_local = True
        a.inputs['Distance'].default_value = 0.2
        nt.links.new(a.outputs['AO'], em.inputs['Color'])
    elif attr:
        a = nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name = attr
        nt.links.new(a.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m


def bake_to(ob, hp, kind, res, fill, hp_mat=None, **kw):
    """bakes from the high poly onto a copy of the engine model through 'Atlas' (the bake material on every slot)"""
    bk = ob.copy()
    bk.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(bk)
    m = bpy.data.materials.new('_rw_bake_' + kind)
    m.use_nodes = True
    tex = m.node_tree.nodes.new('ShaderNodeTexImage')
    im = _img('_rw_' + kind, res, fill)
    tex.image = im
    m.node_tree.nodes.active = tex
    for i in range(len(bk.data.materials)):
        bk.data.materials[i] = m
    bk.data.uv_layers.active = bk.data.uv_layers['Atlas']
    bk.data.uv_layers['Atlas'].active_render = True
    if hp_mat:
        hp.data.materials.clear()
        hp.data.materials.append(hp_mat)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    hp.select_set(True)
    bk.select_set(True)
    bpy.context.view_layer.objects.active = bk
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, use_clear=False, margin=12, margin_type='EXTEND',
                        cage_extrusion=CAGE, max_ray_distance=RAY, **kw)
    a = np.empty(res * res * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    d = bk.data
    bpy.data.objects.remove(bk)
    bpy.data.meshes.remove(d)
    return a.reshape(res, res, 4)


def save_tif(arr, path, alpha):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = np.round(np.clip(arr, 0, 1) * 255) / 255
    im = bpy.data.images.new('_rw_save', w, h, alpha=alpha, float_buffer=False)
    im.colorspace_settings.name = 'Non-Color'
    if alpha:
        im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(rgba.ravel())
    s = bpy.context.scene
    s.view_settings.view_transform = 'Standard'
    s.render.image_settings.file_format = 'TIFF'
    s.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'
    s.render.image_settings.color_depth = '8'
    s.render.image_settings.tiff_codec = 'LZW'
    im.save_render(path, scene=s)
    bpy.data.images.remove(im)
    log('wrote', path)


def decimate_lod0_curvature(ob, sockets_list):
    """Curvature-aware / planar-weighted decimation of LOD0: collapses redundant polygons on flat walls, floors, and
    ceilings while keeping high-curvature silhouettes, corners, doorway fillets, jamb feet, steps, UV seams, material
    borders, and the 0.45 m joint-ring keep zone at 0.000 mm drift."""
    me = ob.data
    n_before = len(me.polygons)
    bm_ = bmesh.new()
    bm_.from_mesh(me)
    bm_.verts.ensure_lookup_table()
    bm_.edges.ensure_lookup_table()
    bm_.faces.ensure_lookup_table()
    bm_.normal_update()

    uv_layers = [bm_.loops.layers.uv[me.uv_layers[0].name]]
    if 'Atlas' in me.uv_layers:
        uv_layers.append(bm_.loops.layers.uv['Atlas'])

    hard_prot = set()
    for e in bm_.edges:
        if len(e.link_faces) != 2:
            hard_prot.update(v.index for v in e.verts)
            continue
        f0, f1 = e.link_faces
        if f0.material_index != f1.material_index:
            hard_prot.update(v.index for v in e.verts)
            continue
        for uvl in uv_layers:
            seam = False
            for v in e.verts:
                u0 = [l[uvl].uv for l in f0.loops if l.vert is v][0]
                u1 = [l[uvl].uv for l in f1.loops if l.vert is v][0]
                if (u0 - u1).length > 1e-6:
                    seam = True
            if seam:
                hard_prot.update(v.index for v in e.verts)
                break

    weights = {}
    n_flat = n_curv = n_joint = 0
    for v in bm_.verts:
        idx = v.index
        # protect full 0.45 m joint-ring / sleeve keep zone -> 0.000 mm drift
        in_joint = False
        for sp, out in sockets_list:
            rel = v.co - sp
            al = rel.dot(out)
            if abs(al) < 0.45 and rel.length < 2.8:
                in_joint = True
                break
        if in_joint:
            weights[idx] = 0.0
            n_joint += 1
            continue
        if idx in hard_prot:
            weights[idx] = 0.0
            continue
        max_ang = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                ang = math.degrees(e.calc_face_angle(0.0))
                if ang > max_ang:
                    max_ang = ang
        if max_ang >= LOD0_CURV_DEG:
            weights[idx] = 0.0
            n_curv += 1
        elif max_ang <= LOD0_PLANAR_DEG:
            weights[idx] = 1.0
            n_flat += 1
        else:
            weights[idx] = 1.0 - smoothstep(LOD0_PLANAR_DEG, LOD0_CURV_DEG, max_ang)

    bm_.free()
    vg = ob.vertex_groups.new(name='flat_dec')
    for idx, w in weights.items():
        vg.add([idx], w, 'REPLACE')

    d = ob.modifiers.new('lod0_flat_dec', 'DECIMATE')
    d.ratio = min(1.0, max(0.15, LOD0_RATIO))
    d.use_collapse_triangulate = True
    d.vertex_group = 'flat_dec'
    d.vertex_group_factor = 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    me_d = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.vertex_groups.clear()
    old_m = ob.data
    ob.data = me_d
    ob.data.name = ROOM + '_LOD0'
    bpy.data.meshes.remove(old_m)

    # re-apply sharp creases (> 60 deg) on decimated LOD0
    bm_s = bmesh.new()
    bm_s.from_mesh(ob.data)
    bm_s.normal_update()
    for e in bm_s.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(60))
    bm_s.to_mesh(ob.data)
    bm_s.free()
    ob.data.update()

    n_after = len(ob.data.polygons)
    pct = 100.0 * (1.0 - n_after / max(n_before, 1))
    info = dict(before_tris=n_before, after_tris=n_after, saved_pct=round(pct, 1),
                flat_verts=n_flat, curv_prot_verts=n_curv, joint_prot_verts=n_joint,
                planar_deg=LOD0_PLANAR_DEG, curv_deg=LOD0_CURV_DEG, ratio=LOD0_RATIO, bump_boost=BUMP_BOOST)
    log('LOD0 curvature-aware decimation: %d -> %d tris (-%.1f%%; flat=%d, curv_prot=%d, joint_prot=%d)' % (
        n_before, n_after, pct, n_flat, n_curv, n_joint))
    return info


vis, eyes = visible_faces(me0)
# Build high poly from the FULL dense reworked LOD0 BEFORE planar decimation so all organic relief + aggressive
# fine bump detail is preserved on hp and baked onto the decimated LOD0's exact tangent space.
hp = None
if BAKE:
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    hp = make_hp(lod0, vis)
    REPORT['hp_tris'] = len(hp.data.polygons)

if LOD0_OPT:
    REPORT['lod0_opt'] = decimate_lod0_curvature(lod0, sockets)
    me0 = lod0.data
    if globals().get('FILLET_DISP'):
        FILLET_DISP = {}
    vis, eyes = visible_faces(me0)

# 2026-12-22 v2 bake: a hidden face bent the smooth normal of the visible face next to it (the doorway tube's start dives back
# into the wall at ~60 deg, right at the fillet's end): the bake's cage rays then started tilted, a row of dark notches along
# every arch. Edges between a visible and a hidden face, bent by more than RW_SHARP_HIDDEN deg, are made sharp (engine normals
# too, so the tangent space matches the bake). 0: off.
SHARP_HIDDEN = float(E('RW_SHARP_HIDDEN', '25'))
if SHARP_HIDDEN > 0:
    bm_s = bmesh.new()
    bm_s.from_mesh(me0)
    bm_s.faces.ensure_lookup_table()
    n_sh = 0
    for e in bm_s.edges:
        if e.smooth and len(e.link_faces) == 2:
            a, b = e.link_faces
            if ((a.index in vis) != (b.index in vis)) and e.calc_face_angle(0.0) > math.radians(SHARP_HIDDEN):
                e.smooth = False
                n_sh += 1
    bm_s.to_mesh(me0)
    bm_s.free()
    me0.update()
    REPORT['sharp_hidden_edges'] = n_sh
    log('sharp edges between visible and hidden faces: %d' % n_sh)
REPORT['atlas'] = add_atlas(lod0, vis)
REPORT['eyes'] = len(eyes)
if BAKE:
    sc.cycles.samples = 4
    nrm_img = bake_to(lod0, hp, 'NORMAL', NMO_RES, (0.5, 0.5, 1.0, 1.0), normal_space='TANGENT', normal_r='POS_X',
                      normal_g='NEG_Y', normal_b='POS_Z')
    nx, ny = nrm_img[..., 0] * 2 - 1, nrm_img[..., 1] * 2 - 1
    rad = np.hypot(nx, ny)
    k = np.minimum(1.0, 0.85 / np.maximum(rad, 1e-6))
    nmo = np.zeros((NMO_RES, NMO_RES, 4), dtype=np.float32)
    nmo[..., 0] = 0.5 + 0.5 * nx * k
    nmo[..., 1] = 0.5 + 0.5 * ny * k
    sc.cycles.samples = int(E('RW_AO_SAMPLES', '24'))
    ao = bake_to(lod0, hp, 'EMIT', NMO_RES, (1.0, 1.0, 1.0, 1.0), hp_mat=emit_material('_rw_ao', ao=True))
    nmo[..., 3] = 0.3 + 0.7 * np.clip(ao[..., 0], 0, 1) ** 1.8
    sc.cycles.samples = 1
    msk = bake_to(lod0, hp, 'EMIT', MASK_RES, (0.0, 0.0, 0.0, 1.0), hp_mat=emit_material('_rw_mask', attr='RWMask'))
    tilt = np.degrees(np.arcsin(np.clip(rad, 0, 1)))
    used = np.abs(nrm_img[..., 2] - 1.0) > 1e-4
    REPORT['bake'] = dict(nmo_res=NMO_RES, mask_res=MASK_RES, normal_tilt_mean_deg=round(float(tilt[used].mean()), 2) if used.any() else 0,
                          texels_off_flat_pct=round(100.0 * float((tilt > 2.0).mean()), 1), ao_mean=round(float(nmo[..., 3][used].mean()), 3) if used.any() else 1,
                          mask_mean_rgb=[round(float(msk[..., i].mean()), 3) for i in range(3)])
    log('bake', REPORT['bake'])
    save_tif(nmo, os.path.join(OUT, ROOM + '_NMO.tif'), True)
    gains = [float(x) for x in E('RW_MASK_GAIN', '0.65,0.6,1.0').split(',')]   # 2026-12-22 previews: fresh patches and floor dust too strong
    save_tif(np.clip(msk[..., :3] * np.array(gains, dtype=np.float32), 0, 1), os.path.join(OUT, ROOM + '_MASK.tif'), False)
    REPORT['mask_gain'] = gains
    hme = hp.data
    bpy.data.objects.remove(hp)
    bpy.data.meshes.remove(hme)

# ---------------------------------------------------------------------------------------------------------------------
# LODs again from the new LOD0, never above the old counts


def make_lod(src, level, ratio, free_uv1, free_atlas=False, extra=(), free_mat=False):
    me = src.data
    if E('RW_LOD_FILLET', '0') != '1' and globals().get('FILLET_DISP'):
        # the LODs are decimated from LOD0 without the doorway fillet (the decimator turned the fillet's faces over and pulled
        # giant slivers across the doorway, 2026-12-22): every later move stays, only the fillet's own displacement is taken off
        me = me.copy()
        for i, dv in FILLET_DISP.items():
            me.vertices[i].co -= dv
        me.update()
    bm_ = bmesh.new()
    bm_.from_mesh(me)
    bm_.verts.ensure_lookup_table()
    layers = [bm_.loops.layers.uv[me.uv_layers[0].name], bm_.loops.layers.uv['Atlas']]
    if free_uv1:
        layers = layers[1:]
    if free_atlas:
        layers = [l for l in layers if l.name != 'Atlas']
    prot = set()
    cat = {'open': set(), 'material': set(), 'uv1': set(), 'atlas': set(), 'joint': set()}
    for e in bm_.edges:
        if len(e.link_faces) != 2:
            prot.update(v.index for v in e.verts)
            cat['open'].update(v.index for v in e.verts)
            continue
        f0, f1 = e.link_faces
        if not free_mat and f0.material_index != f1.material_index:
            prot.update(v.index for v in e.verts)
            cat['material'].update(v.index for v in e.verts)
            continue
        for li_, uvl in enumerate(layers):
            seam = False
            for v in e.verts:
                u0 = [l[uvl].uv for l in f0.loops if l.vert is v][0]
                u1 = [l[uvl].uv for l in f1.loops if l.vert is v][0]
                if (u0 - u1).length > 1e-6:
                    seam = True
            if seam:
                prot.update(v.index for v in e.verts)
                cat['atlas' if uvl.name == 'Atlas' else 'uv1'].update(v.index for v in e.verts)
                break
    for v in bm_.verts:
        for sp, out in sockets:
            # the joint: only the rims of the flat end face (the opening ring, the shell's edge); inside that face is free
            # radius 2.2 m covers the full joint ring + shell rim (~1.5 m) without catching skewed room walls 4-5 m away
            if abs((v.co - sp).dot(out)) < 0.05 and (v.co - sp).length < 2.2 and any(abs(f.normal.dot(out)) < 0.99 for f in v.link_faces):
                prot.add(v.index)
                cat['joint'].add(v.index)
                break
    if E('RW_LOD_DOORS', '0') == '1':          # 1: the doorway tube and its lip stay exact in every LOD (too many vertices for the LOD budget)
        cat['door'] = set()
        for v in bm_.verts:
            if door_w(v.co) <= 0.0 and any(f.material_index == M_EARTH for f in v.link_faces):
                prot.add(v.index)
                cat['door'].add(v.index)
    if extra:
        cat['flip_fix'] = set(extra)
        prot |= set(extra)
    # the reshaped start of the doorway tubes (the decimator turned faces over there): 0 nothing, 1 the start rings, 2 the first 0.36 m
    keep_ = {'1': DOOR_LOD_KEEP, '2': DOOR_LOD_KEEP2}.get(E('RW_LOD_DOOR_TUBE', '0'), set())
    if keep_:
        cat['door_tube'] = set(keep_)
        prot |= keep_
    bm_.free()
    log('LOD%d protected by kind: %s' % (level, {k: len(x) for k, x in cat.items()}))
    name_ = '%s_LOD%d' % (ROOM, level)
    ob = bpy.data.objects.new(name_, me.copy())
    ob.data.name = name_
    bpy.context.scene.collection.objects.link(ob)
    vg = ob.vertex_groups.new(name='prot')
    vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    vg.add(sorted(prot), 0.0, 'REPLACE')

    def decimate(o):
        d = o.modifiers.new('dec', 'DECIMATE')
        d.ratio = min(1.0, max(0.01, ratio))
        d.use_collapse_triangulate = True
        d.vertex_group = 'prot'
        d.vertex_group_factor = 1.0
        dg = bpy.context.evaluated_depsgraph_get()
        me_d = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.clear()
        old = o.data
        o.data = me_d
        bpy.data.meshes.remove(old)

    if E('RW_LOD_PER_ISLAND', '0') == '1':
        # every loose part (room, doorway tubes, joint sleeves) decimated on its own at the same ratio: protecting part of one
        # must not push the collapses into another (2026-12-22: the sleeves then grew faces across the doorway)
        bmi = bmesh.new()
        bmi.from_mesh(ob.data)
        isl_ = islands(bmi)
        fis = {}
        for f in bmi.faces:
            fis.setdefault(isl_[f.verts[0]], []).append(f.index)
        bmi.free()
        parts = []
        for k, fl_ in fis.items():
            keep_ = set(fl_)
            mp = ob.data.copy()
            bp = bmesh.new()
            bp.from_mesh(mp)
            bp.faces.ensure_lookup_table()
            bmesh.ops.delete(bp, geom=[f for f in bp.faces if f.index not in keep_], context='FACES')
            bmesh.ops.delete(bp, geom=[v for v in bp.verts if not v.link_faces], context='VERTS')
            bp.to_mesh(mp)
            bp.free()
            po = bpy.data.objects.new('%s_part%d' % (name_, k), mp)
            bpy.context.scene.collection.objects.link(po)
            po.vertex_groups.new(name='prot') if 'prot' not in po.vertex_groups else None
            decimate(po)
            parts.append(po)
        old = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(old)
        for o_ in bpy.context.view_layer.objects:
            o_.select_set(False)
        for po in parts:
            po.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        ob = parts[0]
        ob.name = name_
    else:
        decimate(ob)
    ob.data.name = name_
    ob.vertex_groups.clear()
    if me is not src.data:
        bpy.data.meshes.remove(me)
    return ob, len(prot)


def reproject_atlas(ob):
    """A LOD decimated across the atlas seams gets its UV set 2 again from LOD0: every face takes the chart of the LOD0 face
    nearest its centre, every corner the atlas UV of the nearest point OF THAT CHART (so a face at a chart's border stays on
    its own island instead of reaching into a neighbour's texels); faces nearest a buried LOD0 face get the corner texel"""
    me = lod0.data
    uv0 = me.uv_layers['Atlas'].data
    tris = [list(p.vertices) for p in me.polygons]
    co0 = [v.co.copy() for v in me.vertices]
    tree_all = BVHTree.FromPolygons(co0, tris)
    chart_of = CHART
    per = {}
    for i, c in enumerate(chart_of):
        if c >= 0:
            per.setdefault(int(c), []).append(i)
    trees = {c: (BVHTree.FromPolygons(co0, [tris[i] for i in fl]), fl) for c, fl in per.items()}
    me_l = ob.data
    uvl = me_l.uv_layers['Atlas'].data
    nbad = 0
    for p in me_l.polygons:
        loc, nrm_, fi, _ = tree_all.find_nearest(p.center)
        c = chart_of[fi] if fi is not None else -1
        if c < 0:
            for li in p.loop_indices:
                uvl[li].uv = (0.997, 0.997)
            continue
        tr, fl = trees[int(c)]
        for li, vi in zip(p.loop_indices, p.vertices):
            q = me_l.vertices[vi].co
            loc, _, k, _ = tr.find_nearest(q)
            f0 = me.polygons[fl[k]]
            a, b, cc = [co0[j] for j in f0.vertices]
            from mathutils.geometry import barycentric_transform
            ua, ub, uc = [uv0[j].uv.to_3d() for j in f0.loop_indices]
            u = barycentric_transform(loc, a, b, cc, ua, ub, uc)
            uvl[li].uv = (u.x, u.y)
            nbad += (loc - q).length > 0.01
    log('%s: atlas UVs reprojected from LOD0 (%d corners clamped onto their chart)' % (ob.name, nbad))
    return nbad


old_counts = {o.name: len(o.data.polygons) for o in old_lods}
for o in old_lods:
    d = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(d)
n0 = len(me0.polygons)
new_lods = []
_bm0 = bmesh.new()
_bm0.from_mesh(me0)
_bm0.normal_update()
_tree0 = BVHTree.FromBMesh(_bm0)
_bm0.faces.ensure_lookup_table()
_kd0 = kdtree.KDTree(len(me0.vertices))
for _v in me0.vertices:
    _kd0.insert(_v.co, _v.index)
_kd0.balance()


_eyes0 = [e for e in eye_points(me0)[1] if all((e - sp).dot(o_) < -0.2 for sp, o_ in sockets)]   # the room's air, as rw_check
import random as _rnd


def flipped_faces(ob, faces=False, n_rays=24):
    """back faces the room sees in a LOD (rays from the atlas's eye points): faces the decimator turned over"""
    me_ = ob.data
    tr = BVHTree.FromPolygons([v.co for v in me_.vertices], [p.vertices for p in me_.polygons])
    rg = _rnd.Random(3)
    out_ = []
    idx = {}
    for e in _eyes0:
        for _ in range(n_rays):
            d = Vector((rg.gauss(0, 1), rg.gauss(0, 1), rg.gauss(0, 1))).normalized()
            h = tr.ray_cast(e, d, 30.0)
            if h[0] is not None and h[1].dot(d) > 0 and (h[0] - e).length > 0.05:
                out_.append(h[0].copy())
                idx[h[2]] = idx.get(h[2], 0) + 1
    return idx if faces else out_


def turn_back(ob):
    """faces the room sees from behind (the decimator turned them over: slivers from the doorway's start cap to the jamb) are
    turned to face the room again; repeated until none is left or nothing changes"""
    turned = 0
    for _ in range(4):
        idx = flipped_faces(ob, faces=True, n_rays=60)
        if not idx:
            break
        bmt = bmesh.new()
        bmt.from_mesh(ob.data)
        bmt.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bmt, faces=[bmt.faces[i] for i in idx])
        bmt.to_mesh(ob.data)
        bmt.free()
        ob.data.update()
        turned += len(idx)
    return turned


for level in range(1, len(old_counts) + 1):
    old_target = old_counts['%s_LOD%d' % (ROOM, level)]
    if LOD0_OPT:
        cap_frac = 0.52 if level == 1 else 0.26
        target = min(old_target, max(1200, int(n0 * cap_frac)))
    else:
        target = old_target
    extra = set()
    for flip_round in range(int(E('RW_LOD_FLIP_ROUNDS', '1'))):
        ratio = target / n0 * 0.97
        best = None                    # the attempt with the most triangles at or under the old count (an undershoot is spent again)
        tries = int(E('RW_LOD_TRIES', '8'))
        for attempt in range(tries):
            free_at = level >= int(E('RW_ATLAS_FREE_FROM', '2'))
            free_u1 = (level >= 2 or attempt >= 4)
            free_mt = (level >= 2)
            if level == 1 and attempt == 4:
                ratio = target / n0 * 0.97
            ob, nprot = make_lod(lod0, level, ratio, free_uv1=free_u1, free_atlas=free_at, extra=extra, free_mat=free_mt)
            n = len(ob.data.polygons)
            if n <= target and (best is None or n > best[1]):
                if best is not None:
                    d = best[0].data
                    bpy.data.objects.remove(best[0])
                    bpy.data.meshes.remove(d)
                ob.name = '%s_LOD%d' % (ROOM, level)
                ob.data.name = ob.name
                best = (ob, n, nprot)
                if n >= 0.95 * target or ratio >= 1.0:
                    break
                log('LOD%d attempt %d: %d well under %d (protected %d), ratio %.3f' % (level, attempt, n, target, nprot, ratio))
                ratio = min(1.0, ratio * 0.99 * target / n)
                continue
            if attempt == tries - 1 and best is None:
                best = (ob, n, nprot)
                break
            log('LOD%d attempt %d: %d (target %d, protected %d), ratio %.3f' % (level, attempt, n, target, nprot, ratio))
            d = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(d)
            if n > target:
                ratio *= 0.85 * target / n if best is None else 0.5 * (1 + target / n)
            else:
                ratio = min(1.0, ratio * 0.99 * target / n)
        ob, n, nprot = best
        flips = flipped_faces(ob)
        REPORT.setdefault('lod_flipped_faces', {}).setdefault(ob.name, []).append(len(flips))
        log('LOD%d: %d faces turned over by the decimator (round %d) at %s' % (level, len(flips), flip_round, [[round(x, 2) for x in c] for c in flips[:14]]))
        if not flips or flip_round == int(E('RW_LOD_FLIP_ROUNDS', '1')) - 1:
            break
        # keep the LOD0 vertices round them and decimate again
        for c in flips:
            for _co, _i, _d in _kd0.find_range(c, float(E('RW_LOD_FLIP_R', '0.12'))):
                extra.add(_i)
        d = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(d)
    if n > target and E('RW_LOD_OVER', '0') != '1':
        raise AssertionError('LOD%d stays above the old count' % level)
    if E('RW_LOD_TURN_BACK', '1') == '1':
        nt = turn_back(ob)
        left = len(flipped_faces(ob, n_rays=60))
        REPORT.setdefault('lod_turned_back', {})[ob.name] = dict(faces_turned=nt, back_hits_left=left)
        log('LOD%d: %d faces turned back to the room, %d back hits left' % (level, nt, left))
    if free_at:
        REPORT.setdefault('lod_atlas_reprojected', {})[ob.name] = reproject_atlas(ob)
    new_lods.append(ob)
    log('LOD%d: %d triangles (old %d), %d vertices protected' % (level, n, target, nprot))

# collider = the new LOD0, as before
ud = utm.data
utm.data = me0.copy()
utm.data.name = 'UTM_' + ROOM
bpy.data.meshes.remove(ud)

for o in [lod0] + new_lods + [utm]:
    for p in o.data.polygons:
        p.use_smooth = p.material_index == M_EARTH
REPORT['after'] = {o.name: tri_count(o) for o in [lod0] + new_lods + [utm]}
log('after', json.dumps(REPORT['after']))


def lod_dev(ob):
    bm_ = bmesh.new()
    bm_.from_mesh(lod0.data)
    tree = BVHTree.FromBMesh(bm_)
    ds = np.array([tree.find_nearest(v.co)[3] for v in ob.data.vertices])
    bm_.free()
    return round(float(ds.mean()) * 1000, 1), round(float(ds.max()) * 1000, 0)


REPORT['lod_deviation_mm'] = {o.name: lod_dev(o) for o in new_lods}
for o in bpy.context.view_layer.objects:
    o.select_set(False)
for o in [lod0] + new_lods + [utm] + empties:
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
path = os.path.join(OUT, ROOM + '.fbx')
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
log('exported', path)
REPORT['seconds'] = round(time.time() - T0)
with open(os.path.join(OUT, ROOM + '_report.json'), 'w') as f:
    json.dump(REPORT, f, indent=1)
log('DONE')
