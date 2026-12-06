"""TT_Cave_Hall_TwoLevel, opening 1: the mouth tube's noisy end crossed in and out of the room rock (ragged plates).
The tube's inner wall now blends from the clean mouth into the rock's own bore, meets the rock where the rock begins
(about 1.34 m in) and runs on a few cm behind it. Only the tube moves (visual, LOD1 and collider); the rock does not.
Starts from the current model (with the opening fixes of Docs/blender/caves/fix_openings.py in it).
    blender --factory-startup -b --python fix_hall.py       -> staging"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
from lib import ADDON

REL = 'Assets/Tunnels/Cave/TT_Cave_Hall_TwoLevel.fbx'
CENTRE = 1.05
S_FROM = 0.60           # the blend starts here
S_ROCK = 1.34           # the room rock begins here
UV_PER_M = 0.02689      # the cave rooms' base UV scale
BEHIND = 0.035          # how far behind the rock's surface the tube runs on
RIGHT = [(0.5, 0.0), (0.614805, 0.022836), (0.712132, 0.087868), (0.777164, 0.185195), (0.8, 0.3), (0.8, 1.345),
         (0.782963, 1.56629), (0.733013, 1.7725), (0.653553, 1.949576), (0.55, 2.085452), (0.42941, 2.170867), (0.3, 2.2)]
RING = RIGHT + [(-x, z) for x, z in reversed(RIGHT)]


def reach(du, dz):
    best = None
    for i, (au, az) in enumerate(RING):
        bu, bz = RING[(i + 1) % len(RING)]
        eu, ez = bu - au, bz - az
        den = du * ez - dz * eu
        if abs(den) < 1e-12:
            continue
        wu, wz = au, az - CENTRE
        t = (wu * ez - wz * eu) / den
        v = (wu * dz - wz * du) / den
        if t > 0 and -1e-6 <= v <= 1 + 1e-6 and (best is None or t < best):
            best = t
    return best


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def components(bm):
    seen, out = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, part = [v], [v]
        seen.add(v)
        while stack:
            for e in stack.pop().link_edges:
                for w in e.verts:
                    if w not in seen:
                        seen.add(w)
                        stack.append(w)
                        part.append(w)
        out.append(part)
    return out


def repaint(o):
    """What was the flat top of a ledge keeps its grey sediment paint although it is upright wall now: those faces take a
    texel of the mask that has none (plain base rock)"""
    img = bpy.data.images.load(os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'TT_Cave_Hall_TwoLevel_MASK.tif'), check_existing=True)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[:, :, :3]
    clean = None
    for y in range(8, h - 8, 16):
        for x in range(8, w - 8, 16):
            if px[y - 6:y + 7, x - 6:x + 7].max() < 0.02:
                clean = ((x + 0.5) / w, (y + 0.5) / h)
                break
        if clean:
            break
    assert clean
    me, M = o.data, o.matrix_world
    mask = me.uv_layers['UVMask'].data
    R = M.to_3x3().normalized()
    n = 0
    for p in me.polygons:
        c = M @ p.center
        s, u, z = local(c)
        if not (0.85 < s < S_ROCK + 0.02 and 0.2 < z < 2.0 and 0.3 < abs(u) < 1.3) or abs((R @ p.normal).z) > 0.85 or z > 1.75 or z < 1.1:
            continue
        if (R @ p.normal).dot(lat * u) >= 0:          # inner wall only: it looks back at the passage
            continue
        uvs = [mask[l].uv.copy() for l in p.loop_indices]
        uvs.append(sum(uvs, Vector((0, 0))) / len(uvs))
        if max(px[int(q.y % 1 * (h - 1)), int(q.x % 1 * (w - 1))].max() for q in uvs) > 0.06:
            for l in p.loop_indices:
                mask[l].uv = clean
            n += 1
    return n


def reproject(o):
    """The base UVs of those ledge faces were laid on from above; upright, they smear. Every smeared face of the two side
    walls takes the projection the unsmeared wall round it has (fitted per side). Returns the number of faces"""
    me, M = o.data, o.matrix_world
    uv = me.uv_layers['UVMap'].data
    R = M.to_3x3().normalized()
    n = 0
    for side in (1, -1):
        faces = []
        for p in me.polygons:
            s, u, z = local(M @ p.center)
            if 0.7 < s < S_ROCK + 0.02 and 0.15 < z < 2.0 and 0.3 < u * side < 1.3 and (R @ p.normal).dot(lat * side) < -0.75 and p.area > 1e-6:
                faces.append(p)
        rows, good, stretched = [], [], []
        for p in faces:
            co = [local(M @ me.vertices[v].co) for v in p.vertices]
            st = [Vector((c[0], c[2])) for c in co]
            t = [uv[l].uv for l in p.loop_indices]
            e = np.array([[st[1].x - st[0].x, st[2].x - st[0].x], [st[1].y - st[0].y, st[2].y - st[0].y]])
            if abs(np.linalg.det(e)) < 1e-7:
                continue
            j = np.array([[t[1].x - t[0].x, t[2].x - t[0].x], [t[1].y - t[0].y, t[2].y - t[0].y]]) @ np.linalg.inv(e)
            big, small = np.linalg.svd(j, compute_uv=False)
            if small > 0.7 * UV_PER_M and big < 1.4 * UV_PER_M:
                good.append((p, j))
            else:
                stretched.append(p)
        if not good or not stretched:
            continue
        j = np.median(np.array([g[1] for g in good]), axis=0)
        offsets = []
        for p, _ in good:
            for v, l in zip(p.vertices, p.loop_indices):
                c = local(M @ me.vertices[v].co)
                offsets.append(np.array(uv[l].uv) - j @ np.array([c[0], c[2]]))
        off = np.median(np.array(offsets), axis=0)
        for p in stretched:
            for v, l in zip(p.vertices, p.loop_indices):
                c = local(M @ me.vertices[v].co)
                uv[l].uv = Vector(j @ np.array([c[0], c[2]]) + off)
        n += len(stretched)
    return n


objs = load_fbx(bpy, src(REL))
floor, out = opening(bpy, '1')
inward = -out
lat = out.cross(Vector((0, 0, 1)))


def local(p):
    q = p - floor
    return q.dot(inward), q.dot(lat), q.z


for o in sorted((o for o in objs if o.type == 'MESH'), key=lambda o: o.name):
    me, M = o.data, o.matrix_world
    Mi = M.inverted()
    bm = bmesh.new()
    bm.from_mesh(me)
    parts = sorted(components(bm), key=len, reverse=True)
    near = []
    for part in parts[1:]:
        loc = [local(M @ v.co) for v in part]
        s_lo, s_hi = min(c[0] for c in loc), max(c[0] for c in loc)
        u_w = max(c[1] for c in loc) - min(c[1] for c in loc)
        if -0.05 < s_lo < 0.05 and 1.5 < s_hi < 1.75 and u_w > 2.4:
            near.append(part)
    if len(near) != 1:
        print('HALL %s: no mouth tube of its own, left as it is' % o.name)
        bm.free()
        continue
    tube = set(near[0])
    rock_verts = set(parts[0])
    rock_faces = [f for f in bm.faces if f.verts[0] in rock_verts]
    bm.verts.index_update()
    co = [M @ v.co for v in bm.verts]
    rock = BVHTree.FromPolygons(co, [[v.index for v in f.verts] for f in rock_faces])

    def inner(v):
        s, u, z = local(M @ v.co)
        r = math.hypot(u, z - CENTRE)
        if r < 1e-4:
            return True
        ring = reach(u / r, (z - CENTRE) / r)
        return r < ring + 0.27                          # the tube's outer skin stays

    # cuts where the new shape bends, so the long faces can follow it
    faces_before = len(bm.faces)
    for at in (0.95, 1.15, S_ROCK, 1.40):
        pick = [f for f in bm.faces if tube.issuperset(f.verts) and all(inner(v) for v in f.verts)]
        geom = list({v for f in pick for v in f.verts}) + list({e for f in pick for e in f.edges}) + pick
        cut = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Mi @ (floor + inward * at), plane_no=(Mi.to_3x3() @ inward).normalized(), dist=0.002)
        tube |= {x for x in cut['geom_cut'] if isinstance(x, bmesh.types.BMVert)}
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])

    def bore(s, du, dz):
        """The rock's inner radius seen from the axis, in direction (du, dz)"""
        d = lat * du + Vector((0, 0, dz))
        for step in (0.0, 0.04, 0.10, 0.18):
            hit = rock.ray_cast(floor + inward * (s + step) + Vector((0, 0, CENTRE)), d, 2.2)
            if hit[0] is not None and hit[3] < 1.75:
                return hit[3]
        return None

    # the old wall doubles back on itself in places; relax it across (never along) before it is laid onto the rock
    zone = [v for v in tube if 0.85 < local(M @ v.co)[0] <= S_ROCK + 0.025 and inner(v)]
    for step in range(14):
        new_at = []
        for v in zone:
            p = M @ v.co
            around = [M @ e.other_vert(v).co for e in v.link_edges]
            mean = sum(around, Vector()) / len(around)
            amount = 0.5 * smooth((local(p)[0] - 0.85) / 0.3)
            shift = (mean - p) * amount
            new_at.append(p + shift - inward * shift.dot(inward))
        for v, p in zip(zone, new_at):
            v.co = Mi @ p
    moves, most, lost = [], 0.0, 0
    for v in tube:
        s, u, z = local(M @ v.co)
        if s <= S_FROM:
            continue
        wall = inner(v)
        r = math.hypot(u, z - CENTRE)
        if r < 1e-4:
            continue
        du, dz = u / r, (z - CENTRE) / r
        found = bore(max(s, S_ROCK + 0.025), du, dz)
        if found is None:
            lost += 1
            continue
        w = smooth((s - S_FROM) / (S_ROCK - S_FROM))
        if s <= S_ROCK + 0.025:             # up to the rock's first ring: blend onto its bore and meet it
            if wall:
                new = r + (found - r) * w
            else:                           # the skin only gives way
                new = max(r, reach(du, dz) + (found - reach(du, dz)) * w + 0.006)
        else:                               # past it the tube only has to stay behind the rock; points keep their order
            behind = found + BEHIND + 0.1 * min(max(r - reach(du, dz) + 0.15, 0.0), 0.4)
            new = max(r, behind)
        if abs(new - r) < 1e-4:
            continue
        moves.append((v, M @ v.co + (lat * du + Vector((0, 0, dz))) * (new - r)))
        most = max(most, abs(new - r))
    for v, p in moves:
        v.co = Mi @ p
    bm.normal_update()
    if not o.name.startswith('UTM_'):
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            if e.verts[0] in tube and len(e.link_faces) == 2:
                e.smooth = e.calc_face_angle(0.0) <= math.radians(50)
    bm.to_mesh(me)
    bm.free()
    me.update()
    if not o.name.startswith('UTM_'):
        print('HALL %s: faces that were ledge tops given clean rock in the mask: %d' % (o.name, repaint(o)), flush=True)
        print('HALL %s: smeared side-wall faces given the projection of the wall round them: %d' % (o.name, reproject(o)), flush=True)
    tris = {}
    for p in me.polygons:
        k = me.materials[p.material_index].name
        tris[k] = tris.get(k, 0) + len(p.vertices) - 2
    print('HALL %s: faces %d -> %d, tube points moved %d, largest move %.0f cm, no rock in that direction %d; triangles %s'
          % (o.name, faces_before, len(me.polygons), len(moves), most * 100, lost, tris), flush=True)

export_fbx(bpy, stage(REL))
