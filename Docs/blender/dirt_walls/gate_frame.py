"""Dirt walls: the gate's old timber and rusty hinges, built as geometry (tiling materials, nothing baked).

Coordinates: x along the wall from the middle of the doorway, y depth, z up. The lintel belongs to the gate wall
model; the two posts and the iron are one small model per door, because the doors differ in width.
"""
import math
import random
import zlib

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
    "Gate_Wood": {"name": "Wood", "hinge_face": -0.025, "latch_face": 1.355, "latch_z": 1.25,
                  "knuckles": ((0.45, 0.58), (1.82, 1.95)), "door_has_pin": False, "seed": 17, "sill": True},
    "Gate_USSR": {"name": "USSR", "hinge_face": -0.015, "latch_face": 1.262, "latch_z": 1.19,
                  "knuckles": ((0.459, 0.596), (1.786, 1.922)), "door_has_pin": True, "seed": 29},
}


def door_x(door):
    """Where the door's pivot sits, so that the leaf is centred between the posts."""
    return -(door["hinge_face"] + door["latch_face"]) / 2


WEAR_EDGE = 0.03     # iron edges longer than this are split (twice at most), so dents have vertices to move
WEAR_DENT = 0.0011   # m: low-frequency dents and bends in the iron
WEAR_PITTING = 0.0004  # m: fine pitting


def _wear(bm, name):
    """Forged, used iron: more polygons and a small irregularity (position-based, so the verts of a seam stay together)."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(2):
        long_edges = [e for e in bm.edges if e.calc_length() > WEAR_EDGE]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    seed = Vector(((zlib.crc32(name.encode()) % 997) * 0.37, (zlib.crc32(name.encode()[::-1]) % 991) * 0.41, 3.1))
    for v in bm.verts:
        d = noise.noise_vector(v.co * 38.0 + seed) * WEAR_DENT + noise.noise_vector(v.co * 190.0 + seed) * WEAR_PITTING
        v.co += d


def _object(name, bm, slot):
    if slot == 1:
        _wear(bm, name)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for slot_name in ("gate_timber", "gate_iron", "gate_timber_end"):     # without slots, joining would put every face in slot 0
        me.materials.append(bpy.data.materials.get(slot_name) or bpy.data.materials.new(slot_name))
    if slot is not None:                 # None: the faces already carry their own slots
        me.polygons.foreach_set("material_index", [slot] * len(me.polygons))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


SECTION_EXP = 0.44   # 0.34 left near-square corners on the hewn posts and the lintel (0.5 would be an ellipse)


def _outline(a, b, count):
    """Eased rectangle with half sizes a, b as evenly spaced points, with outward normals."""
    dense = []
    for i in range(720):
        t = 2 * math.pi * i / 720
        c, s = math.cos(t), math.sin(t)
        dense.append(Vector((a * math.copysign(abs(c) ** SECTION_EXP, c), b * math.copysign(abs(s) ** SECTION_EXP, s))))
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


END_DEPTHS = (0.0, 0.003, 0.007, 0.012, 0.019, 0.028, 0.040, 0.055)   # extra rings at each end: rounding, cut surface
CAP_LEVELS = (0.84, 0.66, 0.48, 0.32, 0.18, 0.07)                      # rings of the end face, outside in
ROUND_REACH = 0.05                                                      # how far from the end the arris is worn round


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def beam(name, axis, lo, hi, centre, half, rnd, flat=None, ragged=0.02, slot=0, end_slot=None,
         around=128, step=0.03, detail=1.0, bow=1.0):
    """An old hewn timber along `axis` (0 = x, 2 = z): uneven section, a slight bow, drying cracks, knots and
    weathered ends. `flat` = (side axis, limit, sign) keeps one face straight where a door has to pass.

    The ends are what hand saw and sun leave: a cut that is not quite square and a little wavy, an arris worn
    round, a chipped corner, and checks that open from the middle of the end grain and run on down the sides.
    The end faces get their own faces (`end_slot`, planar UVs into one of the two cells of the end grain atlas,
    cell 0 at the low end and cell 1 at the high end); without `end_slot` they use `slot` and the side grain."""
    wear = ragged / 0.02                     # `around` / `step`: points round the section, spacing along it (planks use fewer)
    across = [i for i in range(3) if i != axis]
    section, girth = _outline(half[0], half[1], around)
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
    cracks = []
    for _ in range(int(5 + (hi - lo) * 3)):
        long = rnd.uniform(0.15, 0.9)
        cracks.append((rnd.uniform(0, girth), rnd.uniform(lo - 0.1, hi - long * 0.5), long,
                       rnd.uniform(0.006, 0.019), rnd.uniform(0.004, 0.010), rnd.uniform(-0.05, 0.05)))
    # checks that start at an end: (where on the outline, end, length along the beam, depth in the side,
    # depth in the end grain, half width, drift)
    end_cracks = []
    for end in (0, 1):
        for _ in range(rnd.randint(3, 5) if half[0] > 0.12 else rnd.randint(2, 3)):
            end_cracks.append((rnd.uniform(0, girth), end, rnd.uniform(0.12, 0.45), rnd.uniform(0.008, 0.020),
                               rnd.uniform(0.008, 0.020), rnd.uniform(0.004, 0.008), rnd.uniform(-0.04, 0.04)))
    knots = [(rnd.uniform(0, girth), rnd.uniform(lo + 0.2, hi - 0.2), rnd.uniform(0.025, 0.05)) for _ in range(4)]
    tilt = (rnd.uniform(-1, 1), rnd.uniform(-1, 1))
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    def cut(px, py, end):
        """How far the end face lies behind the nominal end at this spot of the section: a saw cut that is a bit
        tilted and wavy, rough with torn fibres, with a chipped corner."""
        c = (0.005 + 0.004 * tilt[0] * px / half[0] + 0.003 * tilt[1] * py / half[1]
             + 0.006 * noise.noise(off + Vector((px * 14, py * 14, 5 + end)))
             + 0.0025 * noise.noise(off + Vector((px * 47, py * 47, 6 + end))))
        c = max(0.0015, c) * wear
        c += 0.022 * wear * max(0.0, noise.noise(off + Vector((px * 6, py * 6, 8 + end))) - 0.30) ** 1.5
        return c

    def crack_depth(s, end, d, k):
        """Axial depth (m) of the end checks at outline position s, `d` along the beam from the end and `k` of
        the way out from the middle of the end face."""
        total = 0.0
        for s0, e, long, deep, deep_end, wide, drift in end_cracks:
            if e != end or d >= 0.04:
                continue
            ds = abs((s - s0 + girth / 2) % girth - girth / 2) * k
            if ds < wide:
                radial = _smooth((k - 0.45) / 0.4)       # the checks open at the rim and die out before the middle
                total = max(total, deep_end * (1 - ds / wide) ** 1.4 * radial * (1 - d / 0.04) ** 2)
        return total

    zs = [lo + d for d in END_DEPTHS]
    mid_n = max(1, int(round((hi - lo - 0.12) / step)))
    zs += [lo + 0.06 + (hi - lo - 0.12) * i / mid_n for i in range(mid_n + 1)]
    zs += [hi - d for d in reversed(END_DEPTHS)]
    grid, along, local = [], [], []
    for z in zs:
        d_lo, d_hi = z - lo, hi - z
        end = 0 if d_lo <= d_hi else 1
        d = min(d_lo, d_hi)
        swell = 1.0 + 0.11 * noise.noise(off + Vector((z * 1.9, 0, 0)))
        bow_v = Vector((0.016 * noise.noise(off + Vector((z * 1.1, 3, 0))), 0.016 * noise.noise(off + Vector((z * 1.1, 7, 0))))) * bow
        ring, where = [], []
        for p, n, s in section:
            d_surf = 0.012 * noise.noise(off + Vector((s * 11, z * 1.4, 0))) + 0.005 * noise.noise(off + Vector((s * 34, z * 5, 2)))
            for s0, z0, long, deep, wide, drift in cracks:
                if not z0 < z < z0 + long:
                    continue
                wiggle = drift * (z - z0) + 0.006 * noise.noise(off + Vector((z * 9, s0 * 7, 4)))
                ds = abs((s - s0 - wiggle + girth / 2) % girth - girth / 2)
                if ds < wide:
                    d_surf -= deep * (1 - ds / wide) * math.sin(math.pi * (z - z0) / long) ** 0.5
            for s0, z0, size in knots:
                ds = (s - s0 + girth / 2) % girth - girth / 2
                q = math.hypot(ds, (z - z0) * 0.55) / size
                if q < 1:
                    d_surf += 0.010 * (1 - q) ** 0.5 - (0.014 * (1 - q / 0.35) if q < 0.35 else 0)
            for s0, e, long, deep, deep_end, wide, drift in end_cracks:      # the checks run on down the sides
                if e != end or d >= long:
                    continue
                ds = abs((s - s0 - drift * d + girth / 2) % girth - girth / 2)
                if ds < wide:
                    d_surf -= deep * (1 - ds / wide) * (1 - d / long) ** 1.3
            if d < ROUND_REACH:                  # the arris worn round, more in places
                amp = (0.015 + 0.007 * noise.noise(off + Vector((s * 6, end, 1)))) * wear ** 0.5
                d_surf -= amp * (1 - math.sqrt(max(0.0, 1 - ((ROUND_REACH - d) / ROUND_REACH) ** 2)))
            q = p * swell + n * (d_surf * detail) + bow_v
            co = [0.0, 0.0, 0.0]
            co[across[0]], co[across[1]] = centre[0] + q.x, centre[1] + q.y
            co[axis] = z
            if d < 0.06:                         # the cut surface seen along the end
                inward = cut(p.x, p.y, end) * (1 - d / 0.06) ** 2 + crack_depth(s, end, d, 1.0)
                co[axis] += inward if end == 0 else -inward
            if flat:
                k, limit, sign = flat
                if (co[k] - limit) * sign < 0:
                    co[k] = limit + (co[k] - limit) * 0.1
            ring.append(bm.verts.new(co))
            where.append(s)
        grid.append(ring)
        along.append(z)
        local.append(where)
    u0, v0 = rnd.random(), rnd.random()
    # the grain runs along the beam; across it the texture follows the real distance round each ring, so a face that
    # was squeezed flat (the underside beside a door) or swollen is not smeared
    arcs = []
    for ring in grid:
        walk = [0.0]
        for i in range(1, around + 1):
            walk.append(walk[-1] + (ring[i % around].co - ring[i - 1].co).length)
        arcs.append(walk)
    for r in range(len(zs) - 1):
        for i in range(around):
            j = (i + 1) % around
            f = bm.faces.new((grid[r][i], grid[r][j], grid[r + 1][j], grid[r + 1][i]))
            f.material_index = slot
            s0, s1 = arcs[r][i], arcs[r][i + 1]
            t0, t1 = arcs[r + 1][i], arcs[r + 1][i + 1]
            for loop, (s, z) in zip(f.loops, ((s0, along[r]), (s1, along[r]), (t1, along[r + 1]), (t0, along[r + 1]))):
                loop[uv].uv = (u0 + s / WOOD_TILE, v0 + z / WOOD_TILE)
    cap_slot = slot if end_slot is None else end_slot
    for end, ring in enumerate((grid[0], grid[-1])):
        mid = sum((v.co for v in ring), Vector()) / len(ring)
        end_z = lo if end == 0 else hi
        sign = 1 if end == 0 else -1
        a0, a1 = across
        u1, v1 = rnd.random(), rnd.random()

        def cap_uv(co):
            if end_slot is None:                 # no end grain texture: the same planar wood as before
                return (u1 + co[a0] / WOOD_TILE, v1 + co[a1] / WOOD_TILE)
            u = (co[a0] - centre[0]) / (2 * half[0] * 1.12) + 0.5
            v = (co[a1] - centre[1]) / (2 * half[1] * 1.12) + 0.5
            if end:
                u = 1 - u                        # seen from the other side
            return (min(0.995, max(0.005, u)), min(0.995, max(0.005, v)) * 0.5 + (0.5 if end == 0 else 0.0))

        levels = [list(ring)]
        for k in CAP_LEVELS:
            row = []
            for i, v in enumerate(ring):
                p = section[i][0]
                s = section[i][2]
                co = mid + (v.co - mid) * k
                dish = 0.004 * wear * (1 - k * k)
                axial = cut(p.x * k, p.y * k, end) + dish + crack_depth(s, end, 0.0, k)
                co[axis] = end_z + sign * axial
                row.append(bm.verts.new(co))
            levels.append(row)
        centre_co = Vector(mid)
        centre_co[axis] = end_z + sign * (cut(0.0, 0.0, end) + 0.004 * wear)
        tip = bm.verts.new(centre_co)
        for a, b in zip(levels, levels[1:]):
            for i in range(around):
                j = (i + 1) % around
                f = bm.faces.new((a[i], a[j], b[j], b[i]) if end == 0 else (a[j], a[i], b[i], b[j]))
                f.material_index = cap_slot
                for loop in f.loops:
                    loop[uv].uv = cap_uv(loop.vert.co)
        last = levels[-1]
        for i in range(around):
            j = (i + 1) % around
            f = bm.faces.new((last[i], last[j], tip) if end == 0 else (last[j], last[i], tip))
            f.material_index = cap_slot
            for loop in f.loops:
                loop[uv].uv = cap_uv(loop.vert.co)
    return _object(name, bm, None)


def lintel(name, slot):
    rnd = random.Random(5)
    o = beam(name, 0, -1.11, 1.07, (0.0, LINTEL_UNDER + 0.078), (0.16, 0.078), rnd,
             flat=(2, LINTEL_UNDER, 1), ragged=0.035, slot=slot, end_slot=slot + 1)
    for v in o.data.vertices:            # beyond the posts the underside thickens into the uneven wall top, eased over
        height = (v.co.z - LINTEL_UNDER) / 0.156                  # the whole section: a step would smear the textures
        if height < 1.0:
            v.co.z -= 0.06 * min(1.0, max(0.0, abs(v.co.x) - 0.90) / 0.06) * (1 - _smooth(max(0.0, height)))
    return o


# ---------------------------------------------------------------- iron
def _box_uv(bm, rnd):
    uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")   # the same name as the beams: a join keeps a layer per name, and the FBX takes the first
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
            if door["door_has_pin"]:              # the door brings its own pin: only the stubs above and below
                iron.append(_pin(f"{name}_pin{k}{tag}", pivot, z0, z1, 0.02, rnd))
            iron.append(_box(f"{name}_arm{k}{tag}", (left - 0.012, -0.011, mid - 0.017), (pivot, 0.011, mid + 0.017), rnd))
            iron += _wrap(f"{name}_band{k}{tag}", hinge_tree, left, 1, 0.16, mid, 0.048, rnd)
        if not door["door_has_pin"]:              # one rod through the whole hinge, so the eye hangs on it and does not float
            iron.append(_pin(f"{name}_pin{k}", pivot, lo - 0.058, hi + 0.052, 0.0178, rnd))
    iron += _wrap(f"{name}_keeper", latch_tree, right, -1, 0.11, door["latch_z"], 0.085, rnd)
    if door.get("sill"):                  # a worn threshold timber between the posts, below the leaf
        iron_sill = beam(f"{name}_sill", 0, left - 0.03, right + 0.03, (0.0, 0.0), (0.12, 0.036), rnd, ragged=0.03,
                         slot=0, end_slot=None, around=28, step=0.1, detail=0.6)
        posts_extra = [iron_sill]
    else:
        posts_extra = []
    parts = posts + iron + posts_extra
    for x in bpy.context.view_layer.objects:
        if x:
            x.select_set(False)
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    out = parts[0]
    out.name = out.data.name = name
    out.data.materials.pop(index=2)      # the posts' ends are hidden in the ground and under the lintel: no end slot
    return out, bounds


def replace_timber(wall_object, slot):
    """Swap the gate wall's plain placeholder beams (slot `slot`) for the old lintel; the posts come with the door."""
    me = wall_object.data
    while len(me.materials) <= slot + 1:                 # slot + 1 holds the end grain of the lintel
        me.materials.append(bpy.data.materials.get("TimberEnd") or bpy.data.materials.new("TimberEnd"))
    beam_object = lintel("lintel", slot)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in (slot, slot + 1)], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    beam_object.data.uv_layers[0].name = me.uv_layers[0].name
    bm.from_mesh(beam_object.data)
    bm.to_mesh(me)
    bm.free()
    bpy.data.objects.remove(beam_object)
