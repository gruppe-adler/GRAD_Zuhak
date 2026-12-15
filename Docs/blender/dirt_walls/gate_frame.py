"""Dirt walls: the gate's old timber and rusty hinges, built as geometry (tiling materials, nothing baked).

Coordinates: x along the wall from the middle of the doorway, y depth, z up. The lintel belongs to the gate wall
model; the two posts and the iron are one small model per door, because the doors differ in width.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

WOOD_TILE = 1.4      # m per repeat of the timber scan; smaller and its saw marks repeat like brick joints
IRON_TILE = 0.5
LINTEL_UNDER = 2.56  # the doors reach 2.48 and 2.544
POST_OUT = 0.875     # outer face of the posts, inside the ragged cut of the doorway (0.80 .. 0.88)

# x in the door's own coordinates (0 = its pivot), heights above its origin; measured from the base game .xob
DOORS = {
    "Gate": {"name": "Metal04", "hinge_face": -0.025, "latch_face": 1.355, "latch_z": 1.29,
             "knuckles": ((0.45, 0.59), (1.80, 1.94)), "door_has_pin": False, "seed": 11},
    "Gate_USSR": {"name": "USSR", "hinge_face": -0.015, "latch_face": 1.262, "latch_z": 1.19,
                  "knuckles": ((0.459, 0.596), (1.786, 1.922)), "door_has_pin": True, "seed": 29},
}


def door_x(door):
    """Where the door's pivot sits, so that the leaf is centred between the posts."""
    return -(door["hinge_face"] + door["latch_face"]) / 2


def _object(name, bm, slot):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for slot_name in ("gate_timber", "gate_iron"):     # without slots, joining would put every face in slot 0
        me.materials.append(bpy.data.materials.get(slot_name) or bpy.data.materials.new(slot_name))
    me.polygons.foreach_set("material_index", [slot] * len(me.polygons))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _outline(a, b, count):
    """Eased rectangle with half sizes a, b as evenly spaced points, with outward normals."""
    dense = []
    for i in range(720):
        t = 2 * math.pi * i / 720
        c, s = math.cos(t), math.sin(t)
        dense.append(Vector((a * math.copysign(abs(c) ** 0.34, c), b * math.copysign(abs(s) ** 0.34, s))))
    length = [0.0]
    for i in range(1, 721):
        length.append(length[-1] + (dense[i % 720] - dense[i - 1]).length)
    out, j = [], 0
    for k in range(count):
        want = length[-1] * k / count
        while length[j + 1] < want:
            j += 1
        f = (want - length[j]) / max(length[j + 1] - length[j], 1e-9)
        p = dense[j].lerp(dense[(j + 1) % 720], f)
        d = dense[(j + 1) % 720] - dense[j]
        out.append((p, Vector((d.y, -d.x)).normalized(), want))
    return out, length[-1]


def beam(name, axis, lo, hi, centre, half, rnd, flat=None, ragged=0.02, slot=0):
    """An old hewn timber along `axis` (0 = x, 2 = z): uneven section, a slight bow, drying cracks, knots and
    rough ends. `flat` = (side axis, limit, sign) keeps one face straight where a door has to pass."""
    around, step = 128, 0.03
    rings = max(2, int(round((hi - lo) / step)))
    across = [i for i in range(3) if i != axis]
    section, girth = _outline(half[0], half[1], around)
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
    cracks = []
    for _ in range(int(5 + (hi - lo) * 3)):
        long = rnd.uniform(0.15, 0.9)
        cracks.append((rnd.uniform(0, girth), rnd.uniform(lo - 0.1, hi - long * 0.5), long,
                       rnd.uniform(0.006, 0.019), rnd.uniform(0.004, 0.010), rnd.uniform(-0.05, 0.05)))
    knots = [(rnd.uniform(0, girth), rnd.uniform(lo + 0.2, hi - 0.2), rnd.uniform(0.025, 0.05)) for _ in range(4)]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    grid, along = [], []
    for r in range(rings + 1):
        z = lo + (hi - lo) * r / rings
        swell = 1.0 + 0.11 * noise.noise(off + Vector((z * 1.9, 0, 0)))
        bow = Vector((0.016 * noise.noise(off + Vector((z * 1.1, 3, 0))), 0.016 * noise.noise(off + Vector((z * 1.1, 7, 0)))))
        ring, where = [], []
        for p, n, s in section:
            d = 0.012 * noise.noise(off + Vector((s * 11, z * 1.4, 0))) + 0.005 * noise.noise(off + Vector((s * 34, z * 5, 2)))
            for s0, z0, long, deep, wide, drift in cracks:
                if not z0 < z < z0 + long:
                    continue
                wiggle = drift * (z - z0) + 0.006 * noise.noise(off + Vector((z * 9, s0 * 7, 4)))
                ds = abs((s - s0 - wiggle + girth / 2) % girth - girth / 2)
                if ds < wide:
                    d -= deep * (1 - ds / wide) * math.sin(math.pi * (z - z0) / long) ** 0.5
            for s0, z0, size in knots:
                ds = (s - s0 + girth / 2) % girth - girth / 2
                q = math.hypot(ds, (z - z0) * 0.55) / size
                if q < 1:
                    d += 0.010 * (1 - q) ** 0.5 - (0.014 * (1 - q / 0.35) if q < 0.35 else 0)
            q = p * swell + n * d + bow
            co = [0.0, 0.0, 0.0]
            co[across[0]], co[across[1]] = centre[0] + q.x, centre[1] + q.y
            co[axis] = z
            if r in (0, rings):                  # sawn and weathered ends, never square
                co[axis] += (ragged * noise.noise(off + Vector((s * 23, r, 9))) * 2
                             + ragged * 0.8 * (p.x / half[0]) * (1 if r else -1))
            if flat:
                k, limit, sign = flat
                if (co[k] - limit) * sign < 0:
                    co[k] = limit + (co[k] - limit) * 0.1
            ring.append(bm.verts.new(co))
            where.append(s)
        grid.append(ring)
        along.append(z)
    u0, v0 = rnd.random(), rnd.random()
    for r in range(rings):
        for i in range(around):
            j = (i + 1) % around
            f = bm.faces.new((grid[r][i], grid[r][j], grid[r + 1][j], grid[r + 1][i]))
            s0, s1 = section[i][2], section[j][2] if j else girth
            for loop, (s, z) in zip(f.loops, ((s0, along[r]), (s1, along[r]), (s1, along[r + 1]), (s0, along[r + 1]))):
                loop[uv].uv = (u0 + s / WOOD_TILE, v0 + z / WOOD_TILE)
    for ring in (grid[0], grid[-1]):
        mid = bm.verts.new(sum((v.co for v in ring), Vector()) / len(ring))
        u1, v1 = rnd.random(), rnd.random()
        for i in range(around):
            f = bm.faces.new((ring[i], ring[(i + 1) % around], mid))
            for loop in f.loops:
                loop[uv].uv = (u1 + loop.vert.co[across[0]] / WOOD_TILE, v1 + loop.vert.co[across[1]] / WOOD_TILE)
    return _object(name, bm, slot)


def lintel(name, slot):
    rnd = random.Random(5)
    o = beam(name, 0, -1.11, 1.07, (0.0, LINTEL_UNDER + 0.078), (0.16, 0.078), rnd,
             flat=(2, LINTEL_UNDER, 1), ragged=0.035, slot=slot)
    for v in o.data.vertices:            # beyond the posts the underside thickens into the uneven wall top
        if v.co.z < LINTEL_UNDER + 0.07:
            v.co.z -= 0.06 * min(1.0, max(0.0, abs(v.co.x) - 0.90) / 0.06)
    return o


# ---------------------------------------------------------------- iron
def _box_uv(bm, rnd):
    uv = bm.loops.layers.uv.verify()
    u0, v0 = rnd.random(), rnd.random()
    bm.normal_update()
    for f in bm.faces:
        k = max(range(3), key=lambda i: abs(f.normal[i]))
        a, b = [i for i in range(3) if i != k]
        for loop in f.loops:
            loop[uv].uv = (u0 + loop.vert.co[a] / IRON_TILE, v0 + loop.vert.co[b] / IRON_TILE)


def _box(name, lo, hi, rnd):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    size = Vector(hi) - Vector(lo)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(Vector(lo) + Vector(hi)) / 2)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(size) * 0.22, segments=1, affect="EDGES")
    _box_uv(bm, rnd)
    return _object(name, bm, 1)


def _pin(name, x, z0, z1, radius, rnd):
    """A knuckle on the pivot axis, with a rounded head."""
    bm = bmesh.new()
    profile = [(radius * 0.7, z0), (radius, z0 + 0.004), (radius, z1 - 0.004), (radius * 0.7, z1),
               (radius * 0.35, z1 + 0.006)]
    rows = [[bm.verts.new((x + r * math.cos(i * math.pi / 7), r * math.sin(i * math.pi / 7), z)) for i in range(14)]
            for r, z in profile]
    for a, b in zip(rows, rows[1:]):
        for i in range(14):
            bm.faces.new((a[i], a[(i + 1) % 14], b[(i + 1) % 14], b[i]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    _box_uv(bm, rnd)
    return _object(name, bm, 1)


def _band_path(face, inward, leg, half=0.11, bend=0.035):
    """A U round the post's cross-section: along the front, across the side the door is on, back along the rear.
    Returns points with outward normals, evenly spaced along the band."""
    cx = face - inward * bend
    pts = []
    for i in range(12):
        pts.append((Vector((face - inward * (leg - (leg - bend) * i / 12), -half)), Vector((0, -1))))
    for i in range(9):
        a = math.pi / 2 * i / 8
        n = Vector((inward * math.sin(a), -math.cos(a)))
        pts.append((Vector((cx, -half + bend)) + n * bend, n))
    for i in range(1, 16):
        pts.append((Vector((face, -half + bend + (2 * half - 2 * bend) * i / 16)), Vector((inward, 0))))
    for i in range(9):
        a = math.pi / 2 * i / 8
        n = Vector((inward * math.cos(a), math.sin(a)))
        pts.append((Vector((cx, half - bend)) + n * bend, n))
    for i in range(1, 13):
        pts.append((Vector((face - inward * (bend + (leg - bend) * i / 12), half)), Vector((0, 1))))
    return pts


def _wrap(name, tree, face, inward, leg, z, width, rnd):
    """A forged band lying on the post. It is stiff: it bridges drying cracks instead of dipping into them."""
    path = _band_path(face, inward, leg)
    last = len(path) - 1
    lift = []
    for p, n in path:
        hit = tree.ray_cast(Vector((p.x + n.x * 0.3, p.y + n.y * 0.3, z)), Vector((-n.x, -n.y, 0)), 0.6)[0]
        lift.append((Vector((hit.x, hit.y)) - p).dot(n) if hit else None)
    for i, h in enumerate(lift):
        if h is None:
            lift[i] = next((v for v in lift[i:] + lift[::-1] if v is not None), 0.0)
    for _ in range(2):
        lift = [max(h, (lift[max(0, i - 3)] + lift[min(last, i + 3)]) / 2) for i, h in enumerate(lift)]
    lift = [(lift[max(0, i - 1)] + lift[i] * 2 + lift[min(last, i + 1)]) / 4 for i in range(len(lift))]
    bm = bmesh.new()
    top, low = [], []
    for i, ((p, n), h) in enumerate(zip(path, lift)):
        end = min(i, last - i)
        w = width * min(1.0, 0.6 + 0.4 * end / 10) * (0.45 if end == 0 else 0.85 if end == 1 else 1.0)
        for rows, off in ((top, 0.008), (low, -0.002)):
            q = p + n * (h + off)
            rows.append([bm.verts.new((q.x, q.y, z + w * (j / 4 - 0.5))) for j in range(5)])
    for i in range(last):
        for j in range(4):
            bm.faces.new((top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]))
    rim = ([(i, 0) for i in range(last + 1)] + [(last, j) for j in range(1, 5)]
           + [(i, 4) for i in range(last - 1, -1, -1)] + [(0, j) for j in range(3, 0, -1)])
    for (i, j), (k, m) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((top[i][j], top[k][m], low[k][m], low[i][j]))
    _box_uv(bm, rnd)
    out = [_object(name, bm, 1)]
    for k, i in enumerate((2, 8, 28, last - 8, last - 2)):      # nails through both legs and the side
        p, n = path[i]
        q = p + n * (lift[i] + 0.008)
        out.append(_nail(f"{name}_nail{k}", Vector((q.x, q.y, z + rnd.uniform(-0.006, 0.006))), Vector((n.x, n.y, 0)), rnd))
    return out


def _nail(name, at, out, rnd):
    bm = bmesh.new()
    side = out.orthogonal().normalized()
    other = out.cross(side)
    rows = [[bm.verts.new(at + out * h + (side * math.cos(i * math.pi / 4) + other * math.sin(i * math.pi / 4)) * r)
             for i in range(8)] for r, h in ((0.012, -0.002), (0.009, 0.005))]
    tip = bm.verts.new(at + out * 0.009)
    for i in range(8):
        bm.faces.new((rows[0][i], rows[0][(i + 1) % 8], rows[1][(i + 1) % 8], rows[1][i]))
        bm.faces.new((rows[1][i], rows[1][(i + 1) % 8], tip))
    _box_uv(bm, rnd)
    return _object(name, bm, 1)


def _tree(o):
    return BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [list(p.vertices) for p in o.data.polygons])


def frame(door, name):
    """Two posts and the iron for one door. Returns the joined object (slots: 0 timber, 1 iron) and the post
    bounds for the colliders."""
    rnd = random.Random(door["seed"])
    pivot = door_x(door)
    left, right = pivot + door["hinge_face"], pivot + door["latch_face"]
    posts = []
    for tag, face, sign in (("post_l", left, -1), ("post_r", right, 1)):
        a = (POST_OUT - abs(face)) / 2
        posts.append(beam(f"{name}_{tag}", 2, -0.22, LINTEL_UNDER + 0.03, (face + sign * a, rnd.uniform(-0.008, 0.008)),
                          (a, 0.11), rnd, flat=(0, face, sign), ragged=0.012))
    bounds = [([min(v.co[i] for v in p.data.vertices) for i in range(3)],
               [max(v.co[i] for v in p.data.vertices) for i in range(3)]) for p in posts]
    hinge_tree, latch_tree = _tree(posts[0]), _tree(posts[1])
    iron = []
    for k, (lo, hi) in enumerate(door["knuckles"]):
        for tag, z0, z1 in (("under", lo - 0.058, lo - 0.003), ("over", hi + 0.003, hi + 0.052)):
            mid = (z0 + z1) / 2
            iron.append(_pin(f"{name}_pin{k}{tag}", pivot, z0, z1, 0.02, rnd))
            iron.append(_box(f"{name}_arm{k}{tag}", (left - 0.012, -0.011, mid - 0.017), (pivot, 0.011, mid + 0.017), rnd))
            iron += _wrap(f"{name}_band{k}{tag}", hinge_tree, left, 1, 0.16, mid, 0.048, rnd)
        if not door["door_has_pin"]:
            iron.append(_pin(f"{name}_pin{k}mid", pivot, lo, hi - 0.004, 0.018, rnd))
    iron += _wrap(f"{name}_keeper", latch_tree, right, -1, 0.11, door["latch_z"], 0.085, rnd)
    parts = posts + iron
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    out = parts[0]
    out.name = out.data.name = name
    return out, bounds


def replace_timber(wall_object, slot):
    """Swap the gate wall's plain placeholder beams (slot `slot`) for the old lintel; the posts come with the door."""
    me = wall_object.data
    beam_object = lintel("lintel", slot)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == slot], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    beam_object.data.uv_layers[0].name = me.uv_layers[0].name
    bm.from_mesh(beam_object.data)
    bm.to_mesh(me)
    bm.free()
    bpy.data.objects.remove(beam_object)
