"""Checks of a reworked room against the installed one (both FBX), from inside the room:
  holes      rays from eye points in the room's air that leave the model other than through an opening (LOD0, LOD1, LOD2, UTM)
  back       rays whose first hit is a back face (inside-out faces, slivers of the outer skin)
  clearance  floor-to-ceiling height on a 0.25 m grid: where the old room had >= 2.0 m (standing), the new one must too
  flatness   share of the floor area within 3 degrees of horizontal (cave rule: no flat floor), and the steepest floor
  openings   largest vertex move within 0.4 m of a joint plane (joint ring, sleeve, tongue: must be 0), between old and new LOD0 /
             UTM; for information also within 1.45 m (the whole doorway tube, which the fillet reshapes)
  seam       rays from points in front of each doorway at its edge: first hit on the room, the tube, or the tube's start cap
             (a visible ledge), and room faces seen deeper than 3 cm behind the tube's start (room standing through the tube)
  pow        the TT_Pow model's (lamp arms, cables) nearest distance to the wall, old and new
  blender --factory-startup -b --python-exit-code 1 --python rw_check.py -- <old.fbx> <new.fbx> [<pow.fbx>]"""
import bpy, bmesh, math, os, sys, json, random
import numpy as np
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
OLD, NEW = args[0], args[1]
POW = args[2] if len(args) > 2 else None
Z = Vector((0, 0, 1))
random.seed(5)
HERE = os.path.dirname(os.path.abspath(__file__))
exec(compile(open(os.path.join(HERE, 'rw_doors.py'), encoding='utf-8').read(), 'rw_doors.py', 'exec'))


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path, use_custom_normals=False)
    meshes = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}
    socks = []
    for e in bpy.data.objects:
        if e.type == 'EMPTY' and e.name.split('.')[0].isdigit():
            m = e.matrix_world
            out = m.to_3x3() @ Vector((0, 0, 1))
            out.z = 0
            socks.append((m.translation.copy(), out.normalized()))
    data = {}
    for n, o in meshes.items():
        me = o.data
        data[n] = dict(co=[o.matrix_world @ v.co for v in me.vertices], tris=[list(p.vertices) for p in me.polygons],
                       normals=[(o.matrix_world.to_3x3() @ p.normal).normalized() for p in me.polygons],
                       areas=[p.area for p in me.polygons], mats=[me.materials[p.material_index].name.split('.')[0] for p in me.polygons])
    return data, socks


def tree_of(d):
    return BVHTree.FromPolygons(d['co'], d['tris'])


def eyes_of(tree, d):
    inner = [d['co'][i] for t, m in zip(d['tris'], d['mats']) if m == 'TT_Earth' for i in t]
    lo = Vector([min(c[i] for c in inner) for i in range(3)])
    hi = Vector([max(c[i] for c in inner) for i in range(3)])
    dirs = [Z, -Z, Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    eyes = []
    x = lo.x + 0.2
    while x < hi.x:
        y = lo.y + 0.2
        while y < hi.y:
            for h in (0.4, 1.0, 1.6, 2.2):
                p = Vector((x, y, h))
                ok = True
                hits = 0
                for dd in dirs:
                    hit = tree.ray_cast(p, dd, 20.0)
                    if hit[0] is None:
                        continue
                    if hit[1].dot(dd) > 0 or (hit[0] - p).length < 0.15 or d['mats'][hit[2]] != 'TT_Earth':
                        ok = False
                        break
                    hits += 1
                ok = ok and hits >= 4 and all((p - sp).dot(out) < -0.2 for sp, out in SOCKS)
                if ok:
                    eyes.append(p)
            y += 0.5
        x += 0.5
    return eyes


def through_opening(o, d, socks):
    for sp, out in socks:
        dn = d.dot(out)
        if dn <= 0.05:
            continue
        t = (sp - o).dot(out) / dn
        if t <= 0:
            continue
        q = o + d * t - sp
        lat = q - out * q.dot(out)
        if math.hypot(lat.x, lat.y) < 1.0 and -1.2 < lat.z < 1.4:
            return True
    return False


def rays(tree, eyes, socks, n=40):
    holes = back = tot = 0
    where = []
    for e in eyes:
        for _ in range(n):
            d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
            tot += 1
            hit = tree.ray_cast(e, d, 60.0)
            if hit[0] is None:
                if not through_opening(e, d, socks):
                    holes += 1
                    where.append(['hole'] + [round(x, 2) for x in e] + [round(x, 2) for x in d])
            elif hit[1].dot(d) > 0:
                back += 1
                where.append(['back'] + [round(x, 2) for x in hit[0]])
    return dict(rays=tot, holes=holes, back=back, examples=[w for w in where if w[0] == 'hole'][:6] + [w for w in where if w[0] == 'back'][:10])


def heights(tree, socks):
    """floor and ceiling height on a grid, only in the room's air (away from the openings' tubes)"""
    res = {}
    for ix in range(-40, 41):
        for iy in range(-40, 41):
            x, y = ix * 0.25, iy * 0.25
            p = Vector((x, y, 1.2))
            dn = tree.ray_cast(p, -Z, 5.0)
            up = tree.ray_cast(p, Z, 5.0)
            if dn[0] is None or up[0] is None or dn[1].dot(-Z) > 0 or up[1].dot(Z) > 0:
                continue
            res[(ix, iy)] = (dn[0].z, up[0].z)
    return res


def ceil_stats(d):
    flat = area = 0.0
    for nrm, a, m, t in zip(d['normals'], d['areas'], d['mats'], d['tris']):
        zc = sum(d['co'][i].z for i in t) / 3
        if m != 'TT_Earth' or nrm.z > -0.5 or zc < 1.9 or zc > 3.0:
            continue
        area += a
        flat += a if math.degrees(math.acos(min(1.0, -nrm.z))) < 3.0 else 0.0
    return dict(ceiling_area_m2=round(area, 2), flat_within_3deg_pct=round(100 * flat / max(area, 1e-9), 1))


def floor_stats(d):
    flat = area = 0.0
    steep = 0.0
    for nrm, a, m, t in zip(d['normals'], d['areas'], d['mats'], d['tris']):
        if m != 'TT_Earth' or nrm.z < 0.5:
            continue
        zc = sum(d['co'][i].z for i in t) / 3
        if zc > 0.3:
            continue
        area += a
        ang = math.degrees(math.acos(min(1.0, nrm.z)))
        flat += a if ang < 3.0 else 0.0
        steep = max(steep, ang) if a > 0.002 else steep
    return dict(floor_area_m2=round(area, 2), flat_within_3deg_pct=round(100 * flat / max(area, 1e-9), 1), steepest_deg=round(steep, 1))


old, socks = load(OLD)
new, socks_n = load(NEW)
SOCKS = socks_n
room = next(n[:-5] for n in new if n.endswith('_LOD0'))
rep = {'room': room}
t_old = tree_of(old[room + '_LOD0'])
t_new = tree_of(new[room + '_LOD0'])
eyes = eyes_of(t_new, new[room + '_LOD0'])
eyes_old = eyes_of(t_old, old[room + '_LOD0'])
rep['eyes'] = len(eyes)
for nm in sorted(new):
    rep['rays_new_' + nm] = rays(tree_of(new[nm]), eyes, socks_n)
for nm in sorted(old):
    rep['rays_old_' + nm] = rays(tree_of(old[nm]), eyes_old, socks)
ho, hn = heights(t_old, socks), heights(t_new, socks_n)
lost, lowest = [], 9.0
for k, (f0, c0) in ho.items():
    if k not in hn:
        continue
    f1, c1 = hn[k]
    if c0 - f0 >= 2.0 and c1 - f1 < 2.0:
        lost.append([k[0] * 0.25, k[1] * 0.25, round(c0 - f0, 2), round(c1 - f1, 2)])
standing_old = sum(1 for f, c in ho.values() if c - f >= 2.0)
standing_new = sum(1 for f, c in hn.values() if c - f >= 2.0)
hs_new = sorted(c - f for f, c in hn.values())
rep['clearance'] = dict(grid_points_old=len(ho), grid_points_new=len(hn), standing_old=standing_old, standing_new=standing_new,
                        lost_standing=len(lost), lost_examples=lost[:20],
                        height_new_pct=[round(x, 2) for x in np.percentile(hs_new, [5, 50, 95])] if hs_new else None,
                        height_old_pct=[round(x, 2) for x in np.percentile(sorted(c - f for f, c in ho.values()), [5, 50, 95])])
rep['floor_old'] = floor_stats(old[room + '_LOD0'])
rep['floor_new'] = floor_stats(new[room + '_LOD0'])
rep['ceiling_old'] = ceil_stats(old[room + '_LOD0'])
rep['ceiling_new'] = ceil_stats(new[room + '_LOD0'])
for nm in (room + '_LOD0', 'UTM_' + room):
    a, b = old[nm]['co'], new[nm]['co']
    if len(a) == len(b):
        worst = tube = 0.0
        for p, q in zip(a, b):
            for sp, out in socks:
                rel = p - sp
                al = rel.dot(out)
                lat = rel - out * al
                if -al < 0.4 and math.hypot(lat.x, lat.y) < 2.0:
                    worst = max(worst, (p - q).length)
                if -al < 1.45 and math.hypot(lat.x, lat.y) < 1.3:
                    tube = max(tube, (p - q).length)
        rep['openings_' + nm] = 'joint ring max move %.3f mm (doorway tube %.1f mm)' % (worst * 1000, tube * 1000)
    else:
        kd_b = kdtree.KDTree(len(b))
        for i_, q_ in enumerate(b):
            kd_b.insert(q_, i_)
        kd_b.balance()
        kd_a = kdtree.KDTree(len(a))
        for i_, p_ in enumerate(a):
            kd_a.insert(p_, i_)
        kd_a.balance()
        worst = 0.0
        for p in a:
            for sp, out in socks:
                rel = p - sp
                al = rel.dot(out)
                lat = rel - out * al
                if -al < 0.4 and math.hypot(lat.x, lat.y) < 2.0:
                    worst = max(worst, kd_b.find(p)[2])
        for q in b:
            for sp, out in socks_n:
                rel = q - sp
                al = rel.dot(out)
                lat = rel - out * al
                if -al < 0.4 and math.hypot(lat.x, lat.y) < 2.0:
                    worst = max(worst, kd_a.find(q)[2])
        rep['openings_' + nm] = 'joint ring max move %.3f mm (verts %d -> %d)' % (worst * 1000, len(a), len(b))


def comps(d):
    par = list(range(len(d['co'])))

    def fd(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for t in d['tris']:
        for i in t[1:]:
            a_, b_ = fd(t[0]), fd(i)
            if a_ != b_:
                par[a_] = b_
    return [fd(t[0]) for t in d['tris']]


def cap_faces(d, socks):
    """the doorway tubes' start caps (faces at the wall end facing the room), found on the installed model; the reworked one keeps
    the face order"""
    comp = comps(d)
    cnt = {}
    for c in comp:
        cnt[c] = cnt.get(c, 0) + 1
    room_c = max(cnt, key=cnt.get)
    caps = []
    for sp, out in socks:
        lat = Z.cross(out)
        span = {}
        for fi, t in enumerate(d['tris']):
            c = comp[fi]
            if c == room_c:
                continue
            al = [(d['co'][i] - sp).dot(out) for i in t]
            lx = [abs((d['co'][i] - sp).dot(lat)) for i in t]
            if max(lx) > 1.6:
                continue
            lo, hi = span.get(c, (9, -9))
            span[c] = (min(lo, min(al)), max(hi, max(al)))
        cands = [(lo, c) for c, (lo, hi) in span.items() if -0.08 < hi < 0.08 and -2.5 < lo < -0.9]
        tube_len = -cands[0][0] if cands else 1.2
        base = Vector((sp.x - out.x * tube_len, sp.y - out.y * tube_len, 0.0))
        cs = set()
        for fi, t in enumerate(d['tris']):
            if comp[fi] == room_c or d['normals'][fi].dot(-out) < 0.7:
                continue
            tt = [(d['co'][i] - base).dot(out) for i in t]
            q = [Vector(((d['co'][i] - base).dot(lat), d['co'][i].z)) for i in t]
            if max(tt) < 0.06 and min(tt) > -0.05 and all(abs(x.x) < 1.6 for x in q):
                cs.add(fi)
        caps.append(cs)
    return caps


def seam(d, socks, caps, n_per=900):
    comp = comps(d)
    cnt = {}
    for c in comp:
        cnt[c] = cnt.get(c, 0) + 1
    room_c = max(cnt, key=cnt.get)
    tree = tree_of(d)
    res = []
    for di, (sp, out) in enumerate(socks):
        lat = Z.cross(out)
        span = {}
        for fi, t in enumerate(d['tris']):
            c = comp[fi]
            if c == room_c:
                continue
            al = [(d['co'][i] - sp).dot(out) for i in t]
            lx = [abs((d['co'][i] - sp).dot(lat)) for i in t]
            if max(lx) > 1.6:
                continue
            lo, hi = span.get(c, (9, -9))
            span[c] = (min(lo, min(al)), max(hi, max(al)))
        tubes = [(c, lo) for c, (lo, hi) in span.items() if -0.08 < hi < 0.08 and -2.5 < lo < -0.8]
        if not tubes:
            res.append(dict(door=di, error='no tube'))
            continue
        tc, tube_lo = tubes[0]
        tube_len = max(1.2, -tube_lo)
        base = Vector((sp.x - out.x * tube_len, sp.y - out.y * tube_len, 0.0))

        def loc(p):
            rel = p - base
            return rel.dot(out), Vector((rel.dot(lat), p.z))

        tmin = min(tube_lo + tube_len, 0.0)
        start_t = {}
        for fi, t in enumerate(d['tris']):
            if comp[fi] != tc:
                continue
            for i in t:
                tt, q = loc(d['co'][i])
                dd, s, pn = prof_query(q)
                b = int(s / PERIM * NBINS) % NBINS
                start_t[b] = min(start_t.get(b, 9.0), tt)
        cap = caps[di]
        hits = dict(room=0, tube=0, cap=0, other=0, miss=0, room_deep=0)
        deep = []
        rnd = random.Random(11 + di)
        for _ in range(n_per):
            s = rnd.uniform(0, PERIM * 0.80)            # round the profile from the right foot over the crown to the left foot
            s = (s + PERIM * 0.0) % PERIM
            acc = 0.0
            for i in range(len(PROF)):
                if acc + SEGL[i] >= s:
                    a, b = PROF[i], PROF[(i + 1) % len(PROF)]
                    pt = a + (b - a) * ((s - acc) / SEGL[i])
                    nrm = Vector(((b - a).y, -(b - a).x)).normalized()
                    break
                acc += SEGL[i]
            if nrm.y < -0.9:
                continue
            dd, tt = rnd.uniform(-0.02, 0.3), rnd.uniform(-0.05, 0.3)
            q = pt + nrm * dd
            target = base + out * tt + lat * q.x + Z * q.y
            eye = base - out * rnd.uniform(0.35, 0.9) + lat * (q.x * rnd.uniform(-0.3, 0.6)) + Z * min(max(q.y + rnd.uniform(-0.5, 0.3), 0.4), 2.2)
            dv = (target - eye).normalized()
            h = tree.ray_cast(eye, dv, 4.0)
            if h[0] is None:
                hits['miss'] += 1
                continue
            fi = h[2]
            if comp[fi] == room_c:
                hits['room'] += 1
                th, qh = loc(h[0])
                dh, sh, _ = prof_query(qh)
                b = int(sh / PERIM * NBINS) % NBINS
                if dh < 0.17 and th > start_t.get(b, 9.0) + 0.03:
                    hits['room_deep'] += 1
                    deep.append([round(x, 3) for x in h[0]] + [round(th - start_t.get(b, 9.0), 3), round(dh, 3)])
            elif fi in cap:
                hits['cap'] += 1
            elif comp[fi] == tc:
                hits['tube'] += 1
            else:
                hits['other'] += 1
        res.append(dict(door=di, tube_component=tc, cap_faces=len(cap), hits=hits, room_deep_examples=deep[:8]))
    return res


def doorway_clear(d, eyes, socks):
    """rays from the room's eye points to points of each opening (the ring shrunk by 0.15 m, at the joint plane): none may
    hit anything (a LOD face across a doorway)"""
    tree = tree_of(d)
    rg = random.Random(7)
    blocked, tot, where = 0, 0, []
    for base, out, lat in door_frames(socks):
        for e in eyes:
            for _ in range(3):
                s_ = rg.uniform(0, PERIM)
                acc = 0.0
                for i in range(len(PROF)):
                    if acc + SEGL[i] >= s_:
                        a_, b_ = PROF[i], PROF[(i + 1) % len(PROF)]
                        pt = a_ + (b_ - a_) * ((s_ - acc) / SEGL[i])
                        break
                    acc += SEGL[i]
                pt = Vector((0.0, 1.1)) + (pt - Vector((0.0, 1.1))) * rg.uniform(0.0, 0.8)
                tgt = base + out * 1.2 + lat * pt.x + Z * pt.y
                dv = tgt - e
                L = dv.length
                h = tree.ray_cast(e, dv / L, L)
                tot += 1
                if h[0] is not None and (h[0] - e).dot(out) > (base - e).dot(out) - 0.3:
                    blocked += 1
                    where.append([round(x, 2) for x in h[0]])
    return dict(rays=tot, blocked=blocked, examples=where[:8])


for nm in sorted(new):
    rep['doorway_clear_new_' + nm] = doorway_clear(new[nm], eyes, socks_n)
for nm in sorted(old):
    rep['doorway_clear_old_' + nm] = doorway_clear(old[nm], eyes, socks)
CAPS = cap_faces(old[room + '_LOD0'], socks)
rep['seam_new'] = seam(new[room + '_LOD0'], socks_n, CAPS)
rep['seam_old'] = seam(old[room + '_LOD0'], socks, CAPS)
if POW and os.path.exists(POW):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=POW, use_custom_normals=False)
    pts = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_LOD0') for v in o.data.vertices]
    do = np.array([t_old.find_nearest(p)[3] for p in pts])
    dn_ = np.array([t_new.find_nearest(p)[3] for p in pts])
    rep['pow'] = dict(vertices=len(pts), nearest_old_mm=round(1000 * float(do.min()), 1), nearest_new_mm=round(1000 * float(dn_.min()), 1),
                      max_change_of_wall_distance_mm=round(1000 * float(np.abs(do - dn_).max()), 1),
                      anchors_within_5cm_old=int((do < 0.05).sum()), anchors_within_5cm_new=int((dn_ < 0.05).sum()))
out = os.path.splitext(NEW)[0] + '_check.json'
with open(out, 'w') as f:
    json.dump(rep, f, indent=1)
print('CHECK', json.dumps(rep, indent=1), flush=True)
