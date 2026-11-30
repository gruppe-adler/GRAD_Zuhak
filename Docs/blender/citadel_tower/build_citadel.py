"""Geometry library for CitadelTower_01, a ruined red mud-brick watch tower rebuilt from a Meshy reference.

Not run on its own: build_photoreal.py loads it and drives the whole pipeline (see its docstring).
Units are metres, Z up, pivot = tower centre at floor level, entrance faces -Y.
phi = angle around the tower measured from the entrance (-Y), degrees, counter-clockwise.
s   = the same angle as -180..180 (negative = left of the door seen from outside).
"""

import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
OUT = os.path.join(ADDON, "Prefabs", "Structures", "CitadelTower_01")
LAYERS = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers")
BAMIYAN = os.path.join(ADDON, "Assets", "Props", "Bamiyan", "Textures")

NAME = "CitadelTower_01"
COLL = "Citadel_Rebuild"

# ---------------------------------------------------------------- proportions (from the reference)
REF_C = (0.106, 0.181, -0.212)      # tower centre / floor height in reference units
REF_S = 4.5 / 0.585                 # reference units -> metres
R_IN = 3.45
CREN_Z = 5.05                       # bottom of the crenel gaps
MERLON_Z = 6.40
DOOR_X = (-1.00, 0.55)              # straight passage through the broken front
COURSE = 0.155                      # brick course height

# ornament band heights (outer wall)
LEDGES = (2.92, 3.35, 4.40, 4.90)
TILE_ROW = (2.97, 3.30)
LATTICE = (3.40, 4.35)
HOLES = (4.46, 4.85)

NICHES = [  # (phi, width, z0, z1, depth)
    (232.0, 1.50, 1.65, 3.20, 0.45),
    (184.0, 1.70, 1.65, 3.25, 0.50),
    (138.0, 1.55, 1.65, 3.20, 0.45),
]
WINDOWS = [(233.0, 0.50, 0.40, 1.00), (182.0, 0.55, 0.40, 1.00)]       # square, through
SLITS = [(66.0, 1.30), (112.0, 1.45), (160.0, 1.30), (207.0, 1.45), (254.0, 1.30), (300.0, 1.45)]  # (phi, z0)
SLIT_W, SLIT_H = 0.20, 0.85
BEAMS_PHI = [62, 90, 118, 146, 174, 202, 230, 258, 286]
BEAM_Z = 2.62
MERLON_PHI = [((22.5 + 25.714 * k) - 270.0) % 360.0 for k in range(14)]


def sgn(phi):
    return ((phi + 180.0) % 360.0) - 180.0


def r_out(z):
    return 4.60 - 0.14 * max(0.0, min(1.0, z / MERLON_Z))


def er(phi):
    t = math.radians(phi + 270.0)
    return Vector((math.cos(t), math.sin(t), 0.0))


def phi_of(x, y):
    return (math.degrees(math.atan2(y, x)) - 270.0) % 360.0


def nz1(x, y=0.0, z=0.0):
    return noise.noise(Vector((x, y, z)))


def top_height(phi):
    """Top of the ring wall (without merlons)."""
    s = sgn(phi)
    if -47.0 < s < 38.0:
        base = 3.10 if s < 0 else 2.90
        base += nz1(s * 0.11, 3.1) * 0.35
        if s < -38.0:
            base += (-38.0 - s) / 9.0 * (CREN_Z - base)
        if s > 32.0:
            base += (s - 32.0) / 6.0 * (CREN_Z - base)
        return round(base / COURSE) * COURSE
    return CREN_Z


def front_broken(phi):
    return -50.0 < sgn(phi) < 41.0


def coverage(phi, z):
    """0..1: how well the ornament survived. Full on the back, gone toward the front."""
    s = abs(sgn(phi))
    base = (s - 62.0) / 55.0                       # 0 at 62 deg from the door, 1 beyond 117
    wear = nz1(phi * 0.055, z * 1.3, 7.7) * 0.85 + nz1(phi * 0.17, z * 4.0, 1.2) * 0.35
    return max(0.0, min(1.0, base + 0.02 + wear))


def ornament_survives(phi, z):
    """Raw wear noise at one point. Only used to decide the fate of whole motif units."""
    if front_broken(phi) or z > CREN_Z:
        return False
    c = coverage(phi, z)
    big_loss = nz1(phi * 0.05 + 11.0, z * 1.0, 4.0) > 0.22         or nz1(phi * 0.13 + 3.0, z * 2.6, 9.0) > 0.40
    return c > 0.42 and not big_loss


# The ornament falls off in whole motif units, never brick by brick: a unit is either standing
# (ornament pieces, no wall bricks) or gone (wall bricks, no ornament pieces).
LATTICE_REPEATS = 14
DIAMOND_HALF = 5.76                                  # degrees: half width of the diamond in a repeat
TILE_UNITS, RING_UNITS = 25, 30


def ornament_unit(phi, z):
    """The motif unit at (phi, z) as (band, phi_start, phi_width, z0, z1); None between the bands."""
    if TILE_ROW[0] - 0.04 <= z <= TILE_ROW[1] + 0.03:
        w = 360.0 / TILE_UNITS
        return "tile", math.floor(phi % 360.0 / w) * w, w, TILE_ROW[0], TILE_ROW[1]
    if LATTICE[0] - 0.02 <= z <= LATTICE[1] + 0.02:
        pitch = 360.0 / LATTICE_REPEATS
        start = 180.0 - DIAMOND_HALF                 # a diamond is centred on phi = 180
        rep = math.floor((phi - start) / pitch)
        left = start + rep * pitch
        if (phi - left) < 2 * DIAMOND_HALF:
            return "diamond", left % 360.0, 2 * DIAMOND_HALF, LATTICE[0], LATTICE[1]
        return "cross", (left + 2 * DIAMOND_HALF) % 360.0, pitch - 2 * DIAMOND_HALF, LATTICE[0], LATTICE[1]
    if HOLES[0] - 0.03 <= z <= HOLES[1] + 0.03:
        w = 360.0 / RING_UNITS
        return "ring", math.floor(phi % 360.0 / w) * w, w, HOLES[0], HOLES[1]
    return None


_UNITS = {}


def unit_standing(unit):
    key = (unit[0], round(unit[1], 3))
    if key not in _UNITS:
        _, start, width, z0, z1 = unit
        samples = [ornament_survives((start + width * u) % 360.0, z0 + (z1 - z0) * v)
                   for u in (0.1, 0.3, 0.5, 0.7, 0.9) for v in (0.2, 0.5, 0.8)]
        _UNITS[key] = sum(samples) >= len(samples) / 2
    return _UNITS[key]


def ornament_present(phi, z):
    if front_broken(phi) or z > CREN_Z:
        return False
    unit = ornament_unit(phi % 360.0, z)
    return unit is not None and unit_standing(unit)


def brick_hits_ornament(phi, half_phi, z, half_z):
    """True if any part of a wall brick would reach into a standing unit."""
    inner = max(0.0, half_z - 0.03)                  # a 3 cm graze of a band edge is hidden by the ledges
    return any(ornament_present((phi + half_phi * u) % 360.0, z + dz)
               for u in (-1.0, -0.5, 0.0, 0.5, 1.0) for dz in (-inner, 0.0, inner))


def plaster_outer(phi, z):
    """Remaining plaster patches on the lower outer wall (and a few higher up)."""
    n = nz1(phi * 0.045, z * 0.75, 21.0) + 0.35 * nz1(phi * 0.19, z * 2.8, 5.0) \
        + 0.16 * nz1(phi * 0.75, z * 11.0, 2.0) + 0.09 * nz1(phi * 2.1, z * 30.0, 6.0)
    if z < LEDGES[0] - 0.08:
        return n > 0.20 and not (-50 < sgn(phi) < 0)
    return False


def plaster_inner(phi, z):
    n = nz1(phi * 0.04 + 40.0, z * 0.7, 9.0) + 0.3 * nz1(phi * 0.2, z * 3.0, 2.0)
    return z + n * 1.6 < 3.7


# ---------------------------------------------------------------- scene helpers
def get_coll():
    c = bpy.data.collections.get(COLL)
    if c is None:
        c = bpy.data.collections.new(COLL)
        bpy.context.scene.collection.children.link(c)
    return c


def remove_obj(name):
    o = bpy.data.objects.get(name)
    if o is not None:
        me = o.data
        bpy.data.objects.remove(o)
        if isinstance(me, bpy.types.Mesh) and me.users == 0:
            bpy.data.meshes.remove(me)


def new_obj(name, me, link=True):
    remove_obj(name)
    o = bpy.data.objects.new(name, me)
    if link:
        get_coll().objects.link(o)
    return o


def mesh_from(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    return me


def eval_mesh(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(dg))


def apply_mods(obj):
    me = eval_mesh(obj)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def remesh(obj, voxel):
    m = obj.modifiers.new("r", 'REMESH')
    m.mode = 'VOXEL'
    m.voxel_size = voxel
    m.adaptivity = 0.0
    return apply_mods(obj)


def decimate(obj, target_tris):
    n = len(obj.data.polygons) * 2
    if n > target_tris:
        m = obj.modifiers.new("d", 'DECIMATE')
        m.ratio = target_tris / n
        m.use_collapse_triangulate = True
        apply_mods(obj)
    return obj


def boolean(obj, cutter, op='DIFFERENCE'):
    m = obj.modifiers.new("b", 'BOOLEAN')
    m.operation = op
    m.object = cutter
    try:
        m.solver = 'MANIFOLD'
    except TypeError:
        m.solver = 'EXACT'
    before = len(obj.data.polygons)
    apply_mods(obj)
    if len(obj.data.polygons) in (0, before):
        raise RuntimeError("boolean on %s had no effect (%d faces)" % (obj.name, len(obj.data.polygons)))
    return obj


class Soup:
    """Collects closed solids / faces and turns them into one mesh."""

    def __init__(self):
        self.v, self.f = [], []

    def add(self, verts, faces):
        n = len(self.v)
        self.v.extend(verts)
        self.f.extend([[i + n for i in f] for f in faces])

    def box(self, centre, ax, ay, az):
        c = Vector(centre)
        vs = [c + sx * ax + sy * ay + sz * az for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
        fs = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)]
        if ax.cross(ay).dot(az) < 0:
            fs = [f[::-1] for f in fs]
        self.add(vs, fs)

    def prism(self, ring_a, ring_b):
        """Closed solid between two loops with the same vertex count."""
        n = len(ring_a)
        verts = list(ring_a) + list(ring_b)
        faces = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        faces.append(list(range(n))[::-1])
        faces.append([n + i for i in range(n)])
        self.add(verts, faces)

    def obj(self, name, link=True):
        o = new_obj(name, mesh_from(name, self.v, self.f), link)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        return o


# ---------------------------------------------------------------- wall core
def ring_solid(soup):
    n = 240
    rows = []
    for i in range(n):
        phi = i * 360.0 / n
        h = top_height(phi)
        e = er(phi)
        rows.append([e * (r_out(-0.4) + 0.02) + Vector((0, 0, -0.90)),
                     e * r_out(h) + Vector((0, 0, h)),
                     e * R_IN + Vector((0, 0, h)),
                     e * R_IN + Vector((0, 0, -0.90))])
    verts = [v for r in rows for v in r]
    faces = []
    for i in range(n):
        a, b = i * 4, ((i + 1) % n) * 4
        for k in range(4):
            faces.append([a + k, b + k, b + (k + 1) % 4, a + (k + 1) % 4])
    soup.add(verts, faces)


def merlon_solid(soup, phi, rnd):
    w = rnd.uniform(1.32, 1.50)
    h = MERLON_Z + rnd.uniform(-0.18, 0.10)
    broken = abs(sgn(phi) - 180) < 14 or abs(sgn(phi) + 180) < 14
    z0 = CREN_Z - 0.2
    zs = h - w * 0.46
    prof = [(-w / 2, z0), (w / 2, z0), (w / 2 * 0.99, zs)]
    for k in range(1, 8):
        a = k / 8.0 * math.pi
        prof.append((w / 2 * 0.97 * math.cos(a), zs + (h - zs) * math.sin(a) ** 0.9))
    prof.append((-w / 2 * 0.99, zs))
    if broken:
        prof = [(x, min(z, h - 0.35 + 0.28 * nz1(x * 3.0, 8.0))) for x, z in prof]
    e = er(phi)
    t = Vector((0, 0, 1)).cross(e)
    r0, r1 = R_IN + 0.06, r_out(5.7) + 0.0
    # slight bend: the two faces follow the circle
    inner = [er(phi + math.degrees(x / r0)) * r0 + Vector((0, 0, z)) for x, z in prof]
    outer = [er(phi + math.degrees(x / r1)) * r1 + Vector((0, 0, z)) for x, z in prof]
    soup.prism(inner, outer)


def lump(soup, centre, radius, rnd, squash=(1, 1, 1), rough=0.25, sub=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    off = Vector((rnd.uniform(-50, 50), rnd.uniform(-50, 50), rnd.uniform(-50, 50)))
    verts = []
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        k = 1.0 + rough * 2.0 * noise.noise(v.co * 1.4 + off)
        verts.append(Vector((v.co.x * squash[0], v.co.y * squash[1], v.co.z * squash[2])) * radius * k + Vector(centre))
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    soup.add(verts, faces)


def rock_chunk(soup, centre, radius, rnd, squash=(1, 1, 1), cuts=11, sub=3):
    """Broken, flat-faceted rock: an icosphere shaved by random planes."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    bm.verts.ensure_lookup_table()
    pts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    for _ in range(cuts):
        n = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.7))).normalized()
        d = rnd.uniform(0.48, 0.82)
        for p in pts:
            over = p.dot(n) - d
            if over > 0:
                p -= n * over
    soup.add([Vector((p.x * squash[0], p.y * squash[1], p.z * squash[2])) * radius * 1.25 + Vector(centre)
              for p in pts], faces)


# right side wall running down the rock: (x, y, top z)
SIDE_WALL = [(1.85, -3.75, 2.75), (2.05, -4.45, 2.35), (2.30, -5.05, 1.65), (2.55, -5.75, 1.25), (2.80, -6.55, 0.80)]
SIDE_W = 0.62
# front-left buttress, running down and out from the door jamb: (x, y, top z)
LEFT_WALL = [(-1.70, -4.15, 2.95), (-2.30, -4.40, 2.30), (-2.80, -4.40, 1.45), (-3.30, -4.05, 0.75), (-3.65, -3.50, 0.35)]
LEFT_W = 0.80


def buttresses(soup, rnd):
    # right side wall and left buttress
    segments = [(p, q, SIDE_W) for p, q in zip(SIDE_WALL[:-1], SIDE_WALL[1:])]
    segments += [(p, q, LEFT_W) for p, q in zip(LEFT_WALL[:-1], LEFT_WALL[1:])]
    for a, b, width in segments:
        pa, pb = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
        d = (pb - pa).normalized()
        side = d.cross(Vector((0, 0, 1))) * (width / 2)
        pa2, pb2 = pa - d * 0.08, pb + d * 0.08
        lo = -1.5
        ra = [pa2 - side + Vector((0, 0, lo)), pa2 + side + Vector((0, 0, lo)),
              pa2 + side + Vector((0, 0, a[2])), pa2 - side + Vector((0, 0, a[2]))]
        rb = [pb2 - side + Vector((0, 0, lo)), pb2 + side + Vector((0, 0, lo)),
              pb2 + side + Vector((0, 0, b[2])), pb2 - side + Vector((0, 0, b[2]))]
        soup.prism(ra, rb)
    # door jambs: squared masonry blocks that stand proud of the ring
    for x0, x1, y0, y1, z in ((DOOR_X[0] - 0.95, DOOR_X[0] + 0.05, -4.72, -3.60, 3.02),
                              (DOOR_X[1] - 0.05, DOOR_X[1] + 1.05, -4.62, -3.62, 2.82)):
        soup.box(((x0 + x1) / 2, (y0 + y1) / 2, (z - 0.6) / 2),
                 Vector(((x1 - x0) / 2, 0, 0)), Vector((0, (y1 - y0) / 2, 0)), Vector((0, 0, (z + 0.6) / 2)))
    # a little slumped mud where the buttress meets the wall
    for (x, y, z, r) in [(-2.15, -3.95, 1.75, 0.55), (-2.75, -3.90, 0.55, 0.62)]:
        rock_chunk(soup, (x, y, z), r, rnd, squash=(1.0, 0.85, 1.1), cuts=13)


def cutter_soup(rnd):
    c = Soup()
    Z = Vector((0, 0, 1))
    # door passage
    c.box(((DOOR_X[0] + DOOR_X[1]) / 2, -4.6, 2.9),
          Vector(((DOOR_X[1] - DOOR_X[0]) / 2, 0, 0)), Vector((0, 1.7, 0)), Vector((0, 0, 3.55)))
    for phi, w, z0, z1, depth in NICHES:
        e, t = er(phi), Z.cross(er(phi))
        c.box(e * (R_IN + depth / 2 - 0.15) + Vector((0, 0, (z0 + z1) / 2)),
              t * (w / 2), e * (depth / 2 + 0.15), Z * ((z1 - z0) / 2))
        if abs(phi - 184.0) < 1:    # arched break above the centre niche
            lump(c, e * (R_IN + 0.05) + Vector((0, 0, z1 + 0.05)) + t * -0.35, 0.42, rnd, rough=0.2)
    for phi, w, z0, z1 in WINDOWS:
        e, t = er(phi), Z.cross(er(phi))
        c.box(e * 4.0 + Vector((0, 0, (z0 + z1) / 2)), t * (w / 2), e * 0.9, Z * ((z1 - z0) / 2))
    for phi, z0 in SLITS:
        e, t = er(phi), Z.cross(er(phi))
        zc = Vector((0, 0, z0 + SLIT_H / 2))
        # splayed: narrow outside, wide inside
        def loop(r, w, h):
            return [e * r + zc + t * sx * w / 2 + Z * sz * h / 2 for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        c.prism(loop(R_IN - 0.2, 0.62, SLIT_H + 0.25), loop(4.05, SLIT_W, SLIT_H))
        c.prism(loop(4.0, SLIT_W, SLIT_H), loop(5.0, SLIT_W, SLIT_H))
    # small putlog holes
    for phi, z in [(95, 3.9), (130, 4.4), (205, 4.2), (262, 3.8), (300, 4.5), (215, 0.7), (155, 4.0), (75, 2.0)]:
        e, t = er(phi), Z.cross(er(phi))
        c.box(e * (R_IN + 0.05) + Vector((0, 0, z)), t * 0.10, e * 0.30, Z * 0.11)
    # bites out of the broken edges and a few wall scars
    for phi in np.arange(-46, 40, 7.0):
        if -14 < phi < 9:
            continue
        h = top_height(phi % 360)
        e = er(phi % 360)
        lump(c, e * rnd.uniform(R_IN, 4.6) + Vector((0, 0, h + rnd.uniform(0.12, 0.28))), rnd.uniform(0.22, 0.40), rnd)
    for phi in (176, 188):      # damaged top at the back (pale stones show here)
        lump(c, er(phi) * (R_IN - 0.05) + Vector((0, 0, 5.25)), 0.45, rnd, squash=(1, 1, 0.9))
    for k in range(26):
        phi = rnd.uniform(0, 360)
        z = rnd.uniform(4.2, 6.3)
        if front_broken(phi):
            continue
        lump(c, er(phi) * (R_IN - 0.12) + Vector((0, 0, z)), rnd.uniform(0.14, 0.30), rnd)
    return c


def build_core(seed=4, voxel=0.055, tris=70000):
    rnd = random.Random(seed)
    s = Soup()
    ring_solid(s)
    for phi in MERLON_PHI:
        if not front_broken(phi):
            merlon_solid(s, phi, rnd)
    buttresses(s, rnd)
    core = s.obj(NAME + "_Core")
    remesh(core, voxel)

    cut = cutter_soup(rnd).obj("tmp_cutter")
    remesh(cut, 0.04)
    boolean(core, cut)
    remove_obj("tmp_cutter")
    remesh(core, voxel)

    # erosion, plaster thickness and the recess behind the hole band
    me = core.data
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    no = np.empty(n * 3); me.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    out = co.copy()
    for i in range(n):
        p = Vector(co[i]); nv = Vector(no[i])
        r = math.hypot(p.x, p.y)
        phi = phi_of(p.x, p.y)
        radial = Vector((p.x / r, p.y / r, 0)) if r > 1e-4 else Vector((0, 0, 0))
        nr = nv.dot(radial)
        d = noise.noise(p * 1.1) * 0.045 + noise.noise(p * 3.7 + Vector((9, 1, 3))) * 0.022 \
            + noise.noise(p * 11.0) * 0.008
        if p.z > 4.9:
            d += noise.noise(p * 2.3 + Vector((3, 7, 1))) * 0.05
        front = front_broken(phi) or r > 4.75
        if front:       # broken masonry is much lumpier
            d += noise.noise(p * 2.6) * 0.07 + abs(noise.noise(p * 6.0)) * -0.05
        if not front and r > 4.2 and nr > 0.6:
            # the mud around a fallen motif breaks off raggedly, not along the unit's straight edge
            ragged = phi + noise.noise(p * 5.0) * 2.4 + noise.noise(p * 15.0) * 0.9
            if plaster_outer(phi, p.z):
                d = d * 0.35 + 0.045
            elif HOLES[0] < p.z < HOLES[1] and ornament_present(ragged, (HOLES[0] + HOLES[1]) / 2):
                d = d * 0.2 - 0.10
            elif LATTICE[0] < p.z < LATTICE[1] and ornament_present(ragged, p.z):
                d = d * 0.25 - 0.045
        if r < 3.75 and nr < -0.6 and plaster_inner(phi, p.z):
            d = d * 0.45 + 0.035
        if r > 4.65 and p.z < 0.45 and p.x < -1.5:      # mound foot: broken rock, not melted clay
            q = Vector((p.x * 2.1, p.y * 2.1, p.z * 2.8))
            dist, cells = noise.voronoi(q)
            cid = cells[0]
            fade = min(1.0, (0.45 - p.z) / 0.5)
            d += fade * (noise.noise(cid * 1.91) * 0.17 + (q - cid).dot(noise.noise_vector(cid * 3.17)) * 0.10
                         - max(0.0, 0.10 - (dist[1] - dist[0])) * 0.8)
        out[i] = co[i] + no[i] * d
    me.vertices.foreach_set("co", out.ravel())
    me.update()
    decimate(core, tris)
    print("core tris", len(core.data.polygons))
    return core


# ---------------------------------------------------------------- brick builders
class Pieces:
    """Bricks and ornament blocks. Every face stores its own chart UVs and mask colour."""

    def __init__(self):
        self.v, self.f, self.uv, self.col, self.chart = [], [], [], [], []

    def face(self, pts, uvs, col, chart):
        n = len(self.v)
        self.v.extend(pts)
        self.f.append(list(range(n, n + len(pts))))
        self.uv.append(uvs)
        self.col.append(col)
        self.chart.append(chart)

    def frustum(self, origin, T, N, back, front, d0, d1, uv0, col, chart, shoulder=None):
        """back/front: matching 2D loops (t, z) counter-clockwise; d0/d1 distances along N."""
        Z = Vector((0, 0, 1)) if abs(N.z) < 0.9 else N.cross(T)
        P = lambda q, d: origin + T * q[0] + Z * q[1] + N * d
        U = lambda q: (uv0[0] + q[0], uv0[1] + q[1])
        k = len(front)
        loops = [(back, d0)]
        if shoulder:
            loops.append((shoulder[0], shoulder[1]))
        loops.append((front, d1))
        # UVs: every side strip unfolds outward across its own front edge, at true length
        face_uv = [U(q) for q in front]
        pts = [[P(q, d) for q in lp] for lp, d in loops]
        self.face(pts[-1], face_uv, col, chart)
        self.face(pts[0][::-1], [U(q) for q in back][::-1], col, chart)
        for i in range(k):
            j = (i + 1) % k
            ex, ey = front[j][0] - front[i][0], front[j][1] - front[i][1]
            ln = math.hypot(ex, ey) or 1.0
            ox, oy = ey / ln, -ex / ln
            out = 0.0
            for li in range(len(loops) - 2, -1, -1):
                step = (pts[li + 1][i] + pts[li + 1][j] - pts[li][i] - pts[li][j]).length / 2
                near, far = out, out + max(step, 0.004)
                A = lambda m, o: (face_uv[m][0] + ox * o, face_uv[m][1] + oy * o)
                self.face([pts[li][i], pts[li][j], pts[li + 1][j], pts[li + 1][i]],
                          [A(i, far), A(j, far), A(j, near), A(i, near)], col, chart)
                out = far

    def obj(self, name):
        me = mesh_from(name, self.v, self.f)
        return new_obj(name, me)


def rect(w, h, rnd=None, j=0.0):
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    if rnd:
        pts = [(x + rnd.uniform(-j, j), y + rnd.uniform(-j, j)) for x, y in pts]
    return pts


def brick(pc, origin, N, w, h, d0, d1, uv0, rnd, col, chart, chamfer=0.022, jit=0.012, roll=0.0):
    Z = Vector((0, 0, 1)) if abs(N.z) < 0.9 else Vector((0, 1, 0))
    T = Z.cross(N).normalized()
    back = rect(w, h, rnd, jit)
    shoulder = [(x * (1 - 0.008 / w) + rnd.uniform(-jit, jit) * 0.5,
                 y * (1 - 0.008 / h) + rnd.uniform(-jit, jit) * 0.5) for x, y in back]
    front = [(x * (1 - 2 * chamfer / w) + rnd.uniform(-jit, jit) * 0.8,
              y * (1 - 2 * chamfer / h) + rnd.uniform(-jit, jit) * 0.8) for x, y in shoulder]
    if rnd.random() < 0.16:             # a knocked-off corner
        i = rnd.randrange(4)
        front[i] = (front[i][0] * rnd.uniform(0.62, 0.85), front[i][1] * rnd.uniform(0.45, 0.8))
    if roll:
        c_, s_ = math.cos(roll), math.sin(roll)
        turn = lambda lp: [(x * c_ - y * s_, x * s_ + y * c_) for x, y in lp]
        back, shoulder, front = turn(back), turn(shoulder), turn(front)
    d1 += rnd.uniform(-0.005, 0.005)
    bevel = min(0.018, (d1 - d0) * 0.4)
    pc.frustum(origin, T, N, back, front, d0, d1, uv0, col, chart, shoulder=(shoulder, d1 - bevel))


def brick_colour(rnd, p):
    """Mask value of one brick: R pale sandstone, G tan clay, B dark."""
    big = nz1(p.x * 0.6, p.y * 0.6, p.z * 0.9)
    r = min(1.0, max(0.0, 0.62 + big * 1.1 + rnd.uniform(-0.55, 0.40)))
    g = rnd.uniform(0.35, 0.8) if rnd.random() < 0.10 else 0.0
    b = rnd.uniform(0.35, 0.85) if rnd.random() < 0.17 else 0.0
    if p.z < 0.7:
        b = max(b, (0.7 - p.z) * 0.7)
    return (r, g, b)


def surface_hit(bvh, origin, direction, expect, tol):
    h = bvh.ray_cast(origin, direction, 12.0)
    if h[0] is None or abs(h[3] - expect) > tol:
        return None
    return h


def uv_cyl(phi, z, inner):
    if inner:
        return (math.radians(360.0 - phi) * R_IN, z)
    return (math.radians(phi) * 4.55, z)


def wall_bricks(pc, bvh, rnd, inner):
    R = R_IN if inner else None
    z = 0.02
    row = 0
    count = 0
    while z + COURSE < MERLON_Z + 0.1:
        course = rnd.uniform(0.128, 0.176)
        zc = z + course / 2
        rad = R_IN if inner else r_out(zc)
        phi = (row % 2) * 2.0 + rnd.uniform(0, 1.5)
        while phi < 359.0:
            w = rnd.uniform(0.17, 0.43)
            dphi = math.degrees(w / rad)
            pc_phi = phi + dphi / 2
            phi += dphi + math.degrees(rnd.uniform(0.012, 0.030) / rad)
            if rnd.random() < 0.045:
                continue
            if not inner and -26 < sgn(pc_phi) < 22:      # the door jambs get flat courses
                continue
            if inner:
                if plaster_inner(pc_phi, zc):
                    continue
                if nz1(pc_phi * 0.09, zc * 1.7, 60.0) > 0.42:
                    continue
            else:
                if plaster_outer(pc_phi, zc):
                    continue
                if zc < LEDGES[0] - 0.08 and nz1(pc_phi * 0.1, zc * 2.0, 14.0) > 0.38:
                    continue
                if brick_hits_ornament(pc_phi, dphi / 2, zc, course / 2):
                    continue
            e = er(pc_phi)
            N = -e if inner else e
            T = Vector((0, 0, 1)).cross(N)
            origin_r = 0.4 if inner else 7.0
            hits = []
            ok = True
            for dt, dz in ((-0.46, -0.4), (0.46, -0.4), (0.46, 0.4), (-0.46, 0.4), (0.0, 0.0)):
                q = T * (dt * w)
                o = e * origin_r + q + Vector((0, 0, zc + dz * course))
                d = e if inner else -e
                expect = abs(rad - origin_r)
                h = surface_hit(bvh, o, d, expect, 0.20)
                if h is None:
                    ok = False
                    break
                hits.append(origin_r + h[3] if inner else origin_r - h[3])
            if not ok:
                continue
            if max(hits) - min(hits) > 0.16:
                continue
            mid = sorted(hits)[2]
            # patches where the mud has slumped over the courses and patches where it washed out
            ero = nz1(pc_phi * 0.075, zc * 1.1, 33.0) + 0.5 * nz1(pc_phi * 0.23, zc * 3.0, 8.0)
            proud = max(0.004, 0.036 - max(0.0, ero) * 0.050 + max(0.0, -ero) * 0.018) + rnd.uniform(-0.008, 0.012)
            if rnd.random() < 0.03:
                proud += 0.035
            p = e * mid + Vector((0, 0, zc + rnd.uniform(-0.008, 0.008)))
            if inner:
                d0 = -((max(hits) - mid) + 0.04)
                d1 = (mid - min(hits)) * 0.5 + proud
            else:
                d0 = -((mid - min(hits)) + 0.04)
                d1 = (max(hits) - mid) * 0.5 + proud
            uv0 = uv_cyl(pc_phi, zc, inner)
            brick(pc, p + Vector((0, 0, rnd.uniform(-0.012, 0.012))), N, w, course - rnd.uniform(0.014, 0.030),
                  d0, d1, uv0, rnd, brick_colour(rnd, p), "brick_in" if inner else "brick_out",
                  chamfer=rnd.uniform(0.011, 0.024), jit=0.017, roll=rnd.gauss(0.0, 0.028))
            count += 1
        z += course
        row += 1
    return count


def planar_bricks(pc, bvh, rnd, origin, N, T, length, z0, z1, max_dist=1.0):
    """Courses on a flat-ish face. origin = left end at z=0, 0.5 m in front of the face."""
    z = z0
    row = 0
    n = 0
    while z + COURSE < z1:
        t = (row % 2) * 0.12
        while t < length:
            w = rnd.uniform(0.20, 0.36)
            tc = t + w / 2
            t += w + 0.012
            if rnd.random() < 0.16:
                continue
            zc = z + COURSE / 2
            hits = []
            for dt, dz in ((-0.45, -0.4), (0.45, -0.4), (0.45, 0.4), (-0.45, 0.4)):
                o = origin + T * (tc + dt * w) + Vector((0, 0, zc + dz * COURSE))
                h = bvh.ray_cast(o, -N, max_dist)
                if h[0] is None:
                    break
                hits.append(h[3])
            if len(hits) < 4 or max(hits) - min(hits) > 0.18:
                continue
            mid = sum(hits) / 4
            p = origin + T * tc + Vector((0, 0, zc)) - N * mid
            d0 = -(max(hits) - mid) - 0.05
            d1 = max(0.0, mid - min(hits)) * 0.4 + rnd.uniform(0.012, 0.04)
            brick(pc, p, N, w, COURSE - 0.014, d0, d1, (tc + 1.0, zc), rnd, brick_colour(rnd, p), "brick_flat")
            n += 1
        z += COURSE
        row += 1
    return n


def cap_bricks(pc, bvh, rnd):
    """Flat stones lying on the broken wall tops."""
    for s in np.arange(-44, 38, 3.3):
        if -13 < s < 8:
            continue
        phi = s % 360
        for r in (3.68, 4.05, 4.38):
            if rnd.random() < 0.45:
                continue
            e = er(phi)
            o = e * r + Vector((0, 0, 7.0))
            h = bvh.ray_cast(o, Vector((0, 0, -1)), 8.0)
            if h[0] is None or h[0].z < 1.5:
                continue
            t = Vector((0, 0, 1)).cross(e)
            up = Vector((0, 0, 1))
            w, l = rnd.uniform(0.2, 0.34), rnd.uniform(0.14, 0.26)
            back = rect(w, l, rnd, 0.02)
            front = [(x * 0.86, y * 0.82) for x, y in back]
            c = h[0]
            P = lambda q, d: c + t * q[0] + e * -q[1] + up * d
            pb = [P(q, -0.05) for q in back]
            pf = [P(q, rnd.uniform(0.035, 0.07)) for q in front]
            col = brick_colour(rnd, c)
            u0 = (c.x + 5.0, c.y + 7.5)
            uv = lambda q: (u0[0] + q[0], u0[1] + q[1])
            pc.face(pf, [uv(q) for q in front], col, "top")
            pc.face(pb[::-1], [uv(q) for q in back][::-1], col, "top")
            for i in range(4):
                j = (i + 1) % 4
                pc.face([pb[i], pb[j], pf[j], pf[i]], [uv(back[i]), uv(back[j]), uv(front[j]), uv(front[i])], col, "top")


# ---------------------------------------------------------------- ornament
def lattice_motif():
    """Brick lines of one repeat, in metres: u = -P/2..P/2 (0 = diamond), v = -h..h."""
    P = 2.0 * math.pi * 4.53 / 14
    h = (LATTICE[1] - LATTICE[0]) / 2 - 0.035
    segs = []

    def line(*pts):
        for p, q in zip(pts[:-1], pts[1:]):
            segs.append((p, q))

    # diamond with an inner lattice
    line((-h, 0), (0, h), (h, 0), (0, -h), (-h, 0))
    d = h * 0.60
    line((-d, 0), (0, d), (d, 0), (0, -d), (-d, 0))
    for k in (-d / 3, d / 3):
        line(((-d + k) / 2, (d + k) / 2), ((d + k) / 2, (-d + k) / 2))
        line(((-d - k) / 2, (-d + k) / 2), ((d - k) / 2, (d + k) / 2))
    # crossed double diagonals with chevrons above and below
    c = P / 2
    for off in (-0.10, 0.10):
        line((c - h + off, -h), (c + h + off, h))
        line((c - h + off, h), (c + h + off, -h))
    line((c - 0.24, -h), (c, -h + 0.24), (c + 0.24, -h))
    line((c - 0.24, h), (c, h - 0.24), (c + 0.24, h))
    return P, segs


def build_ornament(pc, bvh, rnd):
    Z = Vector((0, 0, 1))
    counts = {"ledge": 0, "tile": 0, "lattice": 0, "ring": 0}

    def place(phi, z):
        e = er(phi)
        o = e * 7.0 + Vector((0, 0, z))
        h = bvh.ray_cast(o, -e, 4.0)
        if h[0] is None:
            return None
        r = 7.0 - h[3]
        rad = r_out(z)
        if abs(r - rad) > 0.28:
            return None
        return e, rad

    # protruding ledge courses
    for k, z in enumerate(LEDGES):
        phi = 0.0
        while phi < 360:
            w = rnd.uniform(0.22, 0.34)
            dphi = math.degrees(w / 4.55)
            c = phi + dphi / 2
            phi += dphi + 0.12
            if front_broken(c) or coverage(c, z) < (0.25 if k == 3 else 0.38) or rnd.random() < 0.05:
                continue
            got = place(c, z)
            if not got:
                continue
            e, rad = got
            sag = rnd.uniform(-0.01, 0.01)
            brick(pc, e * rad + Vector((0, 0, z + sag)), e, w, 0.085, -0.08,
                  rnd.uniform(0.085, 0.12), uv_cyl(c, z, False), rnd,
                  brick_colour(rnd, e * rad + Z * z), "brick_out", chamfer=0.014, jit=0.007)
            counts["ledge"] += 1

    # row of square tiles standing on a corner
    side = (TILE_ROW[1] - TILE_ROW[0]) / math.sqrt(2) * 0.97
    pitch = 0.375
    zc = sum(TILE_ROW) / 2
    n = int(2 * math.pi * 4.55 / pitch)
    for i in range(n):
        phi = i * 360.0 / n
        if not ornament_present(phi, zc) or rnd.random() < 0.05:
            continue
        got = place(phi, zc)
        if not got:
            continue
        e, rad = got
        T = Z.cross(e)
        h = side / math.sqrt(2)
        back = [(0, -h), (h, 0), (0, h), (-h, 0)]
        back = [(x + rnd.uniform(-.008, .008), y + rnd.uniform(-.008, .008)) for x, y in back]
        front = [(x * 0.80, y * 0.80) for x, y in back]
        p = e * rad + Z * zc
        d1 = rnd.uniform(0.055, 0.08)
        pc.frustum(p, T, e, back, front, -0.06, d1, uv_cyl(phi, zc, False),
                   brick_colour(rnd, p), "brick_out",
                   shoulder=([(x * 0.95, y * 0.95) for x, y in back], d1 - 0.018))
        counts["tile"] += 1

    # lattice band: small bricks laid along the lines of the motif
    zmid = sum(LATTICE) / 2
    P, segs = lattice_motif()
    Rm = 4.53
    for rep in range(14):
        u0 = math.radians(180.0) * Rm + rep * P
        for k, (p0, p1) in enumerate(segs):
            dx, dz = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(dx, dz)
            nb = max(1, int(round(ln / 0.125)))
            ang = math.atan2(dz, dx)
            lift = (k % 4) * 0.0035          # crossing lines never share a plane
            for i in range(nb):
                t = (i + 0.5) / nb
                u, z = u0 + p0[0] + dx * t, zmid + p0[1] + dz * t
                phi = math.degrees(u / Rm) % 360.0
                if not ornament_present(phi, z) or rnd.random() < 0.035:
                    continue
                got = place(phi, z)
                if not got:
                    continue
                e, rad = got
                T = Z.cross(e)
                half_l, half_w = ln / nb * 0.52, 0.037
                ca, sa = math.cos(ang), math.sin(ang)
                back = []
                for lx, ly in ((-half_l, -half_w), (half_l, -half_w), (half_l, half_w), (-half_l, half_w)):
                    lx += rnd.uniform(-0.005, 0.005); ly += rnd.uniform(-0.004, 0.004)
                    back.append((lx * ca - ly * sa, lx * sa + ly * ca))
                front = [(x * 0.86, y * 0.78) for x, y in back]
                pt = e * rad + Z * z
                d1 = 0.052 + lift + rnd.uniform(0.0, 0.01)
                pc.frustum(pt, T, e, back, front, -0.09, d1,
                           uv_cyl(phi, z, False), brick_colour(rnd, pt), "brick_out",
                           shoulder=([(x * 0.97, y * 0.95) for x, y in back], d1 - 0.014))
                counts["lattice"] += 1

    # two staggered rows of round vent rings
    ro, ri = 0.108, 0.060
    pitch = 0.235
    n = int(2 * math.pi * 4.50 / pitch)
    for row, z in enumerate((HOLES[0] + 0.095, HOLES[1] - 0.095)):
        for i in range(n):
            phi = (i + 0.5 * row) * 360.0 / n
            if not ornament_present(phi, sum(HOLES) / 2) or rnd.random() < 0.04:
                continue
            got = place(phi, z)
            if got is None:
                got = (er(phi), r_out(z))
            e, rad = got
            T = Z.cross(e)
            p = e * rad + Z * z
            col = brick_colour(rnd, p)
            uv0 = uv_cyl(phi, z, False)
            d1 = rnd.uniform(0.055, 0.075)
            d0 = -0.13
            k = 8
            ang = [(a + 0.5) * 2 * math.pi / k for a in range(k)]
            jr = [rnd.uniform(0.93, 1.07) for _ in range(k)]
            O = [(math.cos(a) * ro * j, math.sin(a) * ro * j) for a, j in zip(ang, jr)]
            I = [(math.cos(a) * ri * j, math.sin(a) * ri * j) for a, j in zip(ang, jr)]
            P = lambda q, d: p + T * q[0] + Z * q[1] + e * d
            U = lambda q, s=1.0: (uv0[0] + q[0] * s, uv0[1] + q[1] * s)
            for a in range(k):
                b = (a + 1) % k
                Of = (O[a][0] * 0.9, O[a][1] * 0.9)
                Ofb = (O[b][0] * 0.9, O[b][1] * 0.9)
                pc.face([P(I[a], d1), P(Of, d1), P(Ofb, d1), P(I[b], d1)],
                        [U(I[a]), U(Of), U(Ofb), U(I[b])], col, "brick_out")
                pc.face([P(O[a], d0), P(O[b], d0), P(Ofb, d1), P(Of, d1)],
                        [U(O[a], 1.8), U(O[b], 1.8), U(Ofb), U(Of)], col, "brick_out")
                pc.face([P(I[a], d0), P(O[a], d0), P(O[b], d0), P(I[b], d0)][::-1],
                        [U(I[a]), U(O[a]), U(O[b]), U(I[b])][::-1], col, "brick_out")
                pc.face([P(I[b], d0), P(I[a], d0), P(I[a], d1), P(I[b], d1)],
                        [U(I[b], 0.2), U(I[a], 0.2), U(I[a]), U(I[b])], (col[0] * 0.5, 0, 0.85), "brick_out")
            counts["ring"] += 1
    return counts


def build_bricks(core, seed=11):
    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(core, dg)
    pc = Pieces()
    a = wall_bricks(pc, bvh, rnd, inner=False)
    b = wall_bricks(pc, bvh, rnd, inner=True)
    Z = Vector((0, 0, 1))
    c = 0
    # door reveals
    for x, N in ((DOOR_X[0], Vector((1, 0, 0))), (DOOR_X[1], Vector((-1, 0, 0)))):
        T = Z.cross(N)
        y0 = -4.75 if T.y > 0 else -3.35
        c += planar_bricks(pc, bvh, rnd, Vector((x, y0, 0)) + N * 0.5, N, T, 1.40, 0.0, 3.1, 0.8)
    # jamb fronts
    for x0, x1, y, z in ((DOOR_X[0] - 0.95, DOOR_X[0] + 0.02, -4.72, 3.0),
                         (DOOR_X[1] + 0.0, DOOR_X[1] + 1.05, -4.62, 2.8)):
        c += planar_bricks(pc, bvh, rnd, Vector((x0, y - 0.5, 0)), Vector((0, -1, 0)), Vector((1, 0, 0)),
                           x1 - x0, 0.0, z, 0.75)
    # both faces of the right side wall
    runs = [(p, q, SIDE_W) for p, q in zip(SIDE_WALL[:-1], SIDE_WALL[1:])]
    runs += [(p, q, LEFT_W) for p, q in zip(LEFT_WALL[:-1], LEFT_WALL[1:])]
    for a_, b_, width in runs:
        pa, pb = Vector((a_[0], a_[1], 0)), Vector((b_[0], b_[1], 0))
        d = (pb - pa).normalized()
        ln = (pb - pa).length
        for sign in (1, -1):
            N = (d.cross(Z) * sign).normalized()
            T = Z.cross(N)
            start = pa if T.dot(d) > 0 else pb
            c += planar_bricks(pc, bvh, rnd, start + N * (width / 2 + 0.4), N, T, ln, -0.8,
                               max(a_[2], b_[2]) + 0.1, 0.75)
    # sides of the merlons, seen through the gaps
    for m in MERLON_PHI:
        if front_broken(m):
            continue
        e, t = er(m), Z.cross(er(m))
        for sign in (1, -1):
            N = t * sign
            T = Z.cross(N)
            inner_end = e * (R_IN + 0.12)
            start = inner_end if T.dot(e) > 0 else e * 4.46
            c += planar_bricks(pc, bvh, rnd, start + N * 0.92, N, T, 0.92, CREN_Z, MERLON_Z - 0.55, 0.42)
    cap_bricks(pc, bvh, rnd)
    orn = build_ornament(pc, bvh, rnd)
    o = pc.obj(NAME + "_Bricks")
    store_piece_data(o, pc)
    print("bricks outer %d inner %d flat %d ornament %s faces %d" % (a, b, c, orn, len(o.data.polygons)))
    return o


def store_piece_data(o, pc):
    me = o.data
    uvl = me.uv_layers.new(name="UVMap")
    loop_uv = np.array([uv for f in pc.uv for uv in f], np.float32)
    uvl.data.foreach_set("uv", loop_uv.ravel())
    col = me.attributes.new("mcol", 'FLOAT_VECTOR', 'FACE')
    col.data.foreach_set("vector", np.array(pc.col, np.float32).ravel())
    ch = me.attributes.new("chart", 'INT', 'FACE')
    ch.data.foreach_set("value", np.array([CHART_ID[c] for c in pc.chart], np.int32))


# ---------------------------------------------------------------- pale stones and wooden beams
def build_wall_stones(core, seed=23):
    """Pale field stones set into the damaged spots, as in the reference."""
    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(core, dg)
    s = Soup()
    spots = [(180, 5.35, True, 14), (171, 5.0, True, 6), (219, 4.75, True, 4), (300, 5.4, True, 3),
             (30, 1.4, False, 3)]
    for phi, z, inner, n in spots:
        for _ in range(n):
            ph = phi + rnd.uniform(-4.5, 4.5)
            zz = z + rnd.uniform(-0.28, 0.28)
            e = er(ph % 360)
            o = e * (0.4 if inner else 7.5) + Vector((0, 0, zz))
            h = bvh.ray_cast(o, e if inner else -e, 10)
            if h[0] is None:
                continue
            r = rnd.uniform(0.055, 0.12)
            lump(s, h[0] + h[1] * r * 0.25, r, rnd, squash=(1.0, 1.0, 0.72), rough=0.18, sub=2)
    o = s.obj(NAME + "_WallStones")
    col = o.data.attributes.new("mcol", 'FLOAT_VECTOR', 'FACE')
    col.data.foreach_set("vector", np.tile(np.array((0.0, 0.0, 1.0), np.float32), len(o.data.polygons)))
    return o


def build_wood(core, seed=31):
    rnd = random.Random(seed)
    v, f, uvs = [], [], []
    Z = Vector((0, 0, 1))

    def log(base, axis, length, radius):
        side = axis.orthogonal().normalized()
        up = axis.cross(side)
        k = 12
        stations = [0.0, length * 0.35, length * 0.7, length * 0.96, length]
        rads = [radius, radius * rnd.uniform(0.94, 1.04), radius * rnd.uniform(0.9, 1.0), radius * 0.92, radius * 0.80]
        jit = [rnd.uniform(0.88, 1.12) for _ in range(k)]
        n0 = len(v)
        for t, r in zip(stations, rads):
            for i in range(k):
                a = i / k * 2 * math.pi
                v.append(base + axis * t + (side * math.cos(a) + up * math.sin(a)) * r * jit[i])
        uoff, voff = rnd.random(), rnd.random()
        circ = 2 * math.pi * radius
        for s_ in range(len(stations) - 1):
            for i in range(k):
                a, b = n0 + s_ * k + i, n0 + s_ * k + (i + 1) % k
                f.append([a, b, b + k, a + k])
                u0, u1 = uoff + i / k * circ, uoff + (i + 1) / k * circ
                v0_, v1_ = voff + stations[s_], voff + stations[s_ + 1]
                uvs.append([(u0, v0_), (u1, v0_), (u1, v1_), (u0, v1_)])
        last = n0 + (len(stations) - 1) * k
        cap = [last + i for i in range(k)]
        f.append(cap)
        uvs.append([(0.5 + math.cos(i / k * 2 * math.pi) * radius, 0.5 + math.sin(i / k * 2 * math.pi) * radius)
                    for i in range(k)])

    for phi in BEAMS_PHI:
        ph = phi + rnd.uniform(-2, 2)
        e = er(ph)
        axis = (e + Vector((0, 0, rnd.uniform(-0.06, 0.03))) + Z.cross(e) * rnd.uniform(-0.05, 0.05)).normalized()
        z = BEAM_Z + rnd.uniform(-0.025, 0.025)
        log(e * (r_out(z) - 0.25) + Z * z, axis, 0.25 + rnd.uniform(0.24, 0.46), rnd.uniform(0.10, 0.125))

    me = mesh_from(NAME + "_Wood", v, f)
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", np.array([uv for fc in uvs for uv in fc], np.float32).ravel())
    return new_obj(NAME + "_Wood", me)


# ---------------------------------------------------------------- rock base
def build_base(tris=45000):
    ref = bpy.data.objects.get("Mesh_0")
    if ref is None:
        raise RuntimeError("reference mesh Mesh_0 is missing")
    me = ref.data.copy()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    co = (co - np.array(REF_C, np.float32)) * np.float32(REF_S)
    me.vertices.foreach_set("co", co.ravel())
    me.materials.clear()
    me.update()
    base = new_obj(NAME + "_Base", me)
    remesh(base, 0.085)
    cut = Soup()
    cut.box((0, 0, 6.03), Vector((12, 0, 0)), Vector((0, 12, 0)), Vector((0, 0, 6.0)))
    c = cut.obj("tmp_cut")
    boolean(base, c)
    remove_obj("tmp_cut")
    remesh(base, 0.085)

    me = base.data
    n = len(me.vertices)
    co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    no = np.empty(n * 3); me.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    out = co.copy()
    for i in range(n):
        p = Vector(co[i]); nv = Vector(no[i])
        r = math.hypot(p.x, p.y)
        steep = max(0.0, min(1.0, (0.85 - nv.z) / 0.4))
        if nv.z < -0.7 or r < R_IN + 0.1:
            d = noise.noise(p * 1.6) * 0.015
        else:
            # broken rock: tilted blocks on the steep faces, soft sand on top
            q = Vector((p.x * 1.25, p.y * 1.25, p.z * 2.1))
            dist, cells = noise.voronoi(q)
            cid = cells[0]
            tilt = noise.noise_vector(cid * 3.17)
            crag = noise.noise(cid * 1.91) * 0.26 + (q - cid).dot(tilt) * 0.16
            crag -= max(0.0, 0.09 - (dist[1] - dist[0])) * 1.1          # sharp joint
            crag += noise.noise(p * 6.0) * 0.025
            d = crag * steep + (noise.noise(p * 2.2) * 0.035 + noise.noise(p * 7.0) * 0.012) * (1 - steep)
        out[i] = co[i] + no[i] * d
    me.vertices.foreach_set("co", out.ravel())
    me.update()
    decimate(base, tris)
    print("base tris", len(base.data.polygons))
    return base


def build_crags(base, seed=47):
    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(base, dg)
    s = Soup()
    n = 0
    for _ in range(900):
        if n >= 100:
            break
        e = er(rnd.uniform(0, 360))
        z = rnd.uniform(-2.9, -0.45)
        h = bvh.ray_cast(e * 14 + Vector((0, 0, z)), -e, 14)
        if h[0] is None or math.hypot(h[0].x, h[0].y) < 4.9 or abs(h[1].z) > 0.8:
            continue
        r = rnd.uniform(0.22, 0.62) * (1.0 if z < -0.9 else 0.65)
        rock_chunk(s, h[0] - e * r * 0.42, r, rnd,
                   squash=(rnd.uniform(0.75, 1.1), rnd.uniform(0.75, 1.1), rnd.uniform(0.55, 1.0)), sub=2)
        n += 1
    # fallen blocks heaped against the foot of the front-left mound
    for x, y, rad in ((-3.15, -4.55, 0.55), (-2.55, -5.05, 0.50), (-3.75, -3.80, 0.52), (-1.85, -4.90, 0.34),
                      (-4.05, -3.10, 0.42), (-3.55, -4.40, 0.36)):
        h = bvh.ray_cast(Vector((x, y, 4)), Vector((0, 0, -1)), 12)
        if h[0] is not None:
            rock_chunk(s, h[0] + Vector((0, 0, rad * 0.35)), rad, rnd,
                       squash=(1.0, rnd.uniform(0.8, 1.0), rnd.uniform(0.65, 0.9)), cuts=10, sub=2)
    return s.obj(NAME + "_Crags")


def build_rubble(base, core, seed=51):
    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    bvh_b = BVHTree.FromObject(base, dg)
    bvh_c = BVHTree.FromObject(core, dg)
    s = Soup()
    cols = []

    def ground(x, y):
        hb = bvh_b.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1)), 20)
        if hb[0] is None:
            return None
        hc = bvh_c.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1)), 20)
        if hc[0] is not None and hc[0].z > hb[0].z + 0.05:
            return None
        return hb

    def scatter(n, sampler, rmin, rmax, power=2.5):
        placed = 0
        tries = 0
        while placed < n and tries < n * 6:
            tries += 1
            x, y = sampler()
            h = ground(x, y)
            if h is None or h[1].z < 0.55:
                continue
            r = rmin + (rmax - rmin) * rnd.random() ** power
            if DOOR_X[0] + 0.15 < x < DOOR_X[1] - 0.15 and -6 < y < -2.5 and r > 0.06:
                continue
            before = len(s.f)
            squash = (1.0, rnd.uniform(0.65, 1.0), rnd.uniform(0.45, 0.75))
            if r > 0.17:
                rock_chunk(s, (x, y, h[0].z + r * 0.2), r * 0.95, rnd, squash=squash, cuts=7, sub=3)
            else:
                lump(s, (x, y, h[0].z + r * 0.22), r, rnd, squash=squash, rough=0.22,
                     sub=2 if r > 0.09 else 1)
            kind = rnd.random()
            col = (0.0, 0.0, 0.85) if kind < 0.28 else ((1.0, 0.0, 0.25) if kind < 0.66 else (0.0, 0.0, 0.0))
            cols.extend([col] * (len(s.f) - before))
            placed += 1

    def ring(r0, r1, phi0=0, phi1=360):
        def f():
            e = er(rnd.uniform(phi0, phi1))
            p = e * rnd.uniform(r0, r1)
            return p.x, p.y
        return f

    def box(x0, x1, y0, y1):
        return lambda: (rnd.uniform(x0, x1), rnd.uniform(y0, y1))

    scatter(240, ring(2.5, 3.35), 0.025, 0.14)            # inside, against the wall
    scatter(90, ring(0.2, 2.6), 0.02, 0.08)
    scatter(380, ring(4.55, 5.5), 0.03, 0.22)             # foot of the outer wall
    scatter(220, ring(5.2, 7.2), 0.025, 0.16)
    scatter(170, box(-3.2, 2.6, -7.2, -4.4), 0.022, 0.17)  # in front of the entrance
    scatter(60, box(1.2, 3.8, -6.2, -3.6), 0.06, 0.26)
    scatter(22, ring(4.9, 6.6), 0.24, 0.48, 1.5)          # a few boulders
    o = s.obj(NAME + "_Rubble")
    col = o.data.attributes.new("mcol", 'FLOAT_VECTOR', 'FACE')
    col.data.foreach_set("vector", np.array(cols, np.float32).ravel())
    print("rubble tris", len(o.data.polygons))
    return o


# ---------------------------------------------------------------- UV charts
SQUARE = 44.0      # metres per UV unit for both materials
CHART_ID = {"core_out": 0, "core_in": 1, "brick_out": 2, "brick_in": 3, "brick_flat": 4, "top": 5,
            "side": 6, "base_top": 7, "base_side": 8, "stones": 9}
# chart origin inside the 44 m square (metres); the charts are unwrapped in true metres
CHART_ORIGIN = {
    "core_out": (0.5, 1.0), "core_in": (0.5, 9.0), "brick_out": (0.5, 17.0), "brick_in": (0.5, 25.0),
    "brick_flat": (30.5, 17.0), "top": (29.5, 1.0), "side": (0.5, 33.0),
    "base_top": (0.5, 0.5), "base_side": (0.5, 20.0), "stones": (18.0, 1.0),
}


def apply_chart_origins(obj):
    """Brick UVs are stored chart-local; move them to their chart and scale to 0..1."""
    me = obj.data
    uvl = me.uv_layers["UVMap"]
    n = len(me.loops)
    uv = np.empty(n * 2, np.float32); uvl.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    ids = np.array([d.value for d in me.attributes["chart"].data])
    names = {v: k for k, v in CHART_ID.items()}
    for p in me.polygons:
        name = names[int(ids[p.index])]
        ox, oy = CHART_ORIGIN[name]
        zoff = 0.0
        if name == "top":
            ox, oy = CHART_ORIGIN[name]
        for li in p.loop_indices:
            uv[li] = ((uv[li][0] + ox) / SQUARE, (uv[li][1] + oy + zoff) / SQUARE)
    uvl.data.foreach_set("uv", uv.ravel())


def unwrap_core(core):
    me = core.data
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    uv = np.zeros((len(me.loops), 2), np.float32)
    ids = np.zeros(len(me.polygons), np.int32)
    verts = me.vertices
    for p in me.polygons:
        c, n = p.center, p.normal
        r = math.hypot(c.x, c.y)
        phi = phi_of(c.x, c.y)
        radial = Vector((c.x / r, c.y / r, 0)) if r > 1e-4 else Vector((1, 0, 0))
        nr = n.dot(radial)
        ring = r < 4.8
        if abs(n.z) > 0.7:
            name = "top"
        elif ring and abs(nr) > 0.6:
            name = "core_out" if nr > 0 else "core_in"
        else:
            name = "side"
        ox, oy = CHART_ORIGIN[name]
        for li in p.loop_indices:
            v = verts[me.loops[li].vertex_index].co
            if name in ("core_out", "core_in"):
                ph = phi_of(v.x, v.y)
                if ph - phi > 180:
                    ph -= 360
                if phi - ph > 180:
                    ph += 360
                u, w = uv_cyl(ph, v.z, name == "core_in")
            elif name == "top":
                u, w = v.x + 5.0, v.y + 7.5
            else:
                # tangential faces: project along the dominant horizontal axis
                u = (v.y + 7.5) if abs(n.x) > abs(n.y) else (v.x + 5.0)
                w = v.z + 1.6
            uv[li] = ((u + ox) / SQUARE, (w + oy) / SQUARE)
        ids[p.index] = CHART_ID[name]
    uvl.data.foreach_set("uv", uv.ravel())
    ch = me.attributes.get("chart") or me.attributes.new("chart", 'INT', 'FACE')
    ch.data.foreach_set("value", ids)


def unwrap_box(obj, chart_top, chart_side, cyl_radius=None):
    me = obj.data
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    uv = np.zeros((len(me.loops), 2), np.float32)
    ids = np.zeros(len(me.polygons), np.int32)
    verts = me.vertices
    for p in me.polygons:
        c, n = p.center, p.normal
        phi = phi_of(c.x, c.y)
        top = abs(n.z) > 0.65
        name = chart_top if top else chart_side
        ox, oy = CHART_ORIGIN[name]
        for li in p.loop_indices:
            v = verts[me.loops[li].vertex_index].co
            if top:
                u, w = v.x + 8.0, v.y + 9.0
            elif cyl_radius:
                ph = phi_of(v.x, v.y)
                if ph - phi > 180:
                    ph -= 360
                if phi - ph > 180:
                    ph += 360
                u, w = math.radians(ph) * cyl_radius, v.z + 4.0
            else:
                u = (v.y + 9.0) if abs(n.x) > abs(n.y) else (v.x + 8.0)
                w = v.z + 4.0
            uv[li] = ((u + ox) / SQUARE, (w + oy) / SQUARE)
        ids[p.index] = CHART_ID[name]
    uvl.data.foreach_set("uv", uv.ravel())
    ch = me.attributes.get("chart") or me.attributes.new("chart", 'INT', 'FACE')
    ch.data.foreach_set("value", ids)


def unwrap_stones(obj):
    """Stones: planar projection per face; each colour type has its own square of the mask."""
    me = obj.data
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    uv = np.zeros((len(me.loops), 2), np.float32)
    ox, oy = CHART_ORIGIN["stones"]
    mc = me.attributes["mcol"].data
    verts = me.vertices
    for p in me.polygons:
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        col = mc[p.index].vector
        sx, sy = (0.0, 0.0) if col[2] > 0.5 else ((7.0, 0.0) if col[0] > 0.5 else (0.0, 7.0))
        pts = [verts[me.loops[li].vertex_index].co for li in p.loop_indices]
        two = [[v[i] for i in range(3) if i != ax] for v in pts]
        base = [math.floor(min(q[k] for q in two) / 5.5) * 5.5 for k in (0, 1)]
        for li, (a_, b_) in zip(p.loop_indices, two):
            uv[li] = ((a_ - base[0] + 0.3 + sx + ox) / SQUARE, (b_ - base[1] + 0.3 + sy + oy) / SQUARE)
    uvl.data.foreach_set("uv", uv.ravel())
    ch = me.attributes.get("chart") or me.attributes.new("chart", 'INT', 'FACE')
    ch.data.foreach_set("value", np.full(len(me.polygons), CHART_ID["stones"], np.int32))


# ---------------------------------------------------------------- masks
def vnoise(p, freq, seed):
    """Vectorised 3D value noise, 0..1."""
    q = p * freq + seed * 17.13
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        n = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0

    x00 = h(0, 0, 0) * (1 - f[:, 0]) + h(1, 0, 0) * f[:, 0]
    x10 = h(0, 1, 0) * (1 - f[:, 0]) + h(1, 1, 0) * f[:, 0]
    x01 = h(0, 0, 1) * (1 - f[:, 0]) + h(1, 0, 1) * f[:, 0]
    x11 = h(0, 1, 1) * (1 - f[:, 0]) + h(1, 1, 1) * f[:, 0]
    y0 = x00 * (1 - f[:, 1]) + x10 * f[:, 1]
    y1 = x01 * (1 - f[:, 1]) + x11 * f[:, 1]
    return y0 * (1 - f[:, 2]) + y1 * f[:, 2]


def fbm(p, freq, seed):
    return (vnoise(p, freq, seed) * 0.55 + vnoise(p, freq * 2.7, seed + 1) * 0.3
            + vnoise(p, freq * 7.0, seed + 2) * 0.15)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rasterize(objs, res):
    pos = np.zeros((res, res, 3), np.float32)
    nrm = np.zeros((res, res, 3), np.float32)
    fix = np.zeros((res, res, 3), np.float32)
    kind = np.full((res, res), -1, np.int8)      # 0 core, 1 pieces with own colour, 2 base
    for obj, k in objs:
        me = obj.data
        me.calc_loop_triangles()
        uvl = me.uv_layers["UVMap"].data
        mc = me.attributes.get("mcol")
        cols = None
        if mc is not None:
            cols = np.empty(len(me.polygons) * 3, np.float32)
            mc.data.foreach_get("vector", cols)
            cols = cols.reshape(-1, 3)
        for t in me.loop_triangles:
            uv = np.array([uvl[li].uv[:] for li in t.loops]) * res - 0.5
            lo = np.floor(uv.min(0) - 1).astype(int)
            hi = np.ceil(uv.max(0) + 1).astype(int)
            lo = np.maximum(lo, 0); hi = np.minimum(hi, res - 1)
            if np.any(hi < lo):
                continue
            (x0, y0), (x1, y1), (x2, y2) = uv
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-9:
                continue
            xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            a = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
            b = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
            c = 1 - a - b
            inside = (a >= -0.02) & (b >= -0.02) & (c >= -0.02)
            if not inside.any():
                continue
            P = np.array([me.vertices[i].co[:] for i in t.vertices], np.float32)
            w = np.stack([a[inside], b[inside], c[inside]], 1).astype(np.float32)
            iy, ix = ys[inside], xs[inside]
            pos[iy, ix] = w @ P
            nrm[iy, ix] = t.normal[:]
            kind[iy, ix] = k
            if cols is not None:
                fix[iy, ix] = cols[t.polygon_index]
    return pos, nrm, fix, kind


def wall_mask(pos, nrm, fix, kind):
    out = np.zeros_like(pos)
    m = kind >= 0
    p = pos[m]; n = nrm[m]
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, y)
    phi = (np.degrees(np.arctan2(y, x)) - 270.0) % 360.0
    nr = (n[:, 0] * x + n[:, 1] * y) / np.maximum(r, 1e-4)
    k = kind[m]
    big = fbm(p, 0.55, 1)
    mid = fbm(p, 1.7, 5)
    fine = fbm(p, 6.0, 9)

    # core / mortar: mostly the red clay base, some paler weathered areas
    R = smooth(0.50, 0.68, mid) * 0.55
    G = np.zeros_like(R)
    B = smooth(0.55, 0.72, fine) * 0.25

    outer = (nr > 0.4) & (r > 4.15) & (r < 4.85)
    inner = (nr < -0.4) & (r < 3.8)
    # lower outer plaster: paler, tan where it flakes
    lowp = outer & (z < LEDGES[0] - 0.05)
    R = np.where(lowp, 0.55 + 0.45 * smooth(0.40, 0.62, big), R)
    G = np.where(lowp, smooth(0.56, 0.66, fbm(p, 0.8, 13) + (fine - 0.5) * 0.25), G)
    # inner mud plaster: smooth red-brown with darker lower part
    R = np.where(inner, 0.25 * smooth(0.45, 0.65, mid) + 0.35 * smooth(0.55, 0.7, big), R)
    B = np.where(inner, np.maximum(B, 0.45 * smooth(2.8, 0.4, z + (mid - 0.5) * 2.0)), B)
    G = np.where(inner, 0.35 * smooth(0.60, 0.70, fbm(p, 0.9, 31)), G)
    # plaster patch low on the right of the door, as on the reference
    s = (phi + 180) % 360 - 180
    patch = smooth(0.0, 0.25, 1.0 - np.hypot((s - 52) / 19.0, (z - 1.15) / 1.15) + (mid - 0.5) * 1.1 + (fine - 0.5) * 0.5)
    G = np.maximum(G, patch * outer)

    # dust on everything that faces up, grime at the foot and below the ledges
    up = smooth(0.55, 0.9, n[:, 2])
    R = np.maximum(R, up * smooth(0.35, 0.6, mid))
    foot = smooth(0.85, 0.0, z + (fine - 0.5) * 0.9)
    B = np.maximum(B, foot * 0.75)
    streak = vnoise(np.stack([phi * 0.16, np.zeros_like(z), z * 0.35], 1), 1.0, 77)
    under = np.zeros_like(z)
    for lz in LEDGES:
        under = np.maximum(under, smooth(0.55, 0.02, lz - 0.05 - z) * (z < lz - 0.04))
    B = np.maximum(B, outer * under * smooth(0.45, 0.7, streak) * 0.55)

    # bricks keep their own value, softly varied
    own = k == 1
    R = np.where(own, np.clip(fix[m][:, 0] + (fine - 0.5) * 0.35, 0, 1), R)
    G = np.where(own, np.maximum(fix[m][:, 1] * smooth(0.3, 0.6, mid), patch * outer * 0.0), G)
    B = np.where(own, np.clip(fix[m][:, 2] + foot * 0.5 + (fine > 0.68) * 0.18, 0, 1), B)

    out[m] = np.stack([R, G, B], 1)
    return out


def base_mask(pos, nrm, fix, kind):
    out = np.zeros_like(pos)
    m = kind >= 0
    p = pos[m]; n = nrm[m]
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, y)
    big = fbm(p, 0.4, 41)
    mid = fbm(p, 1.4, 45)
    fine = fbm(p, 5.0, 49)
    up = smooth(0.55, 0.88, n[:, 2] + (fine - 0.5) * 0.3)
    # R: sandy floor/dust. G: gravel. B: pale stone highlights on exposed rock edges
    R = up * smooth(0.30, 0.55, mid)
    G = up * smooth(0.56, 0.68, fbm(p, 0.9, 53)) * 0.9
    G = np.maximum(G, up * smooth(1.2, 0.0, np.abs(r - 4.9)) * smooth(0.45, 0.65, fine))
    side = 1 - up
    G = np.maximum(G, side * smooth(0.52, 0.66, big) * 0.65)
    R = np.maximum(R, side * smooth(0.58, 0.70, fbm(p, 1.1, 57)) * 0.8)
    B = side * smooth(0.66, 0.74, fbm(p, 2.0, 61)) * 0.35
    inside = r < R_IN
    G = np.where(inside, smooth(0.48, 0.68, mid) * 0.85, G)
    R = np.where(inside, smooth(0.35, 0.65, big) * 0.6, R)
    own = kind[m] == 1
    R = np.where(own, fix[m][:, 0], R)
    G = np.where(own, fix[m][:, 1], G)
    B = np.where(own, fix[m][:, 2], B)
    out[m] = np.stack([R, G, B], 1)
    return out


def dilate(img, covered, n=12):
    img = img.copy()
    cov = covered.copy()
    for _ in range(n):
        acc = np.zeros_like(img)
        cnt = np.zeros(cov.shape, np.float32)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c = np.roll(cov, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * c[..., None]
            cnt += c
        new = (~cov) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        cov |= new
    return img


def save_mask(name, rgb):
    os.makedirs(OUT, exist_ok=True)
    res = rgb.shape[0]
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, res, res, alpha=False, is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((res, res, 4), np.float32)
    rgba[..., :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = os.path.join(OUT, name + ".tif")
    im.file_format = 'TIFF'
    im.save()
    return im


# ---------------------------------------------------------------- preview materials
# layer file stem, repeat in metres, tint (linear multiplier like the emat Color_N)
WALL_LAYERS = [("CliffLayer_RockPorous", 2.0, (0.86, 0.80, 0.78)),
               ("CliffLayer_SandstonePale", 1.9, (0.95, 0.92, 0.90)),
               ("CliffLayer_Sand", 1.7, (0.98, 0.72, 0.67)),
               ("CliffLayer_Scree", 1.6, (0.85, 0.80, 0.78))]
BASE_LAYERS = [("CliffLayer_RockPorous", 2.0, (0.92, 0.80, 0.74)),
               ("CliffLayer_SandstonePale", 1.8, (0.93, 0.82, 0.76)),
               ("CliffLayer_Scree", 1.5, (0.95, 0.90, 0.86)),
               ("CliffLayer_StoneTan", 1.3, (0.56, 0.45, 0.40))]


def img(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im


def multi_material(name, layers, mask_name):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links.new
    out = N("ShaderNodeOutputMaterial")
    bsdf = N("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs[0], out.inputs[0])
    uv = N("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    mask = N("ShaderNodeTexImage")
    mask.image = bpy.data.images[mask_name]
    L(uv.outputs[0], mask.inputs[0])
    sep = N("ShaderNodeSeparateColor")
    L(mask.outputs[0], sep.inputs[0])

    col = nrm = rough = None

    def mix(a, b, fac, blend='MIX'):
        m = N("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = blend
        if isinstance(fac, float):
            m.inputs[0].default_value = fac
        else:
            L(fac, m.inputs[0])
        for sock, val in ((m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(val, tuple):
                sock.default_value = val
            else:
                L(val, sock)
        return m.outputs[2]

    for i, (stem, rep, tint) in enumerate(layers):
        mp = N("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (SQUARE / rep, SQUARE / rep, 1)
        if i == 3:
            mp.inputs["Rotation"].default_value = (0, 0, math.radians(90))
        L(uv.outputs[0], mp.inputs[0])
        bcr = N("ShaderNodeTexImage"); bcr.image = img(os.path.join(LAYERS, stem + "_BCR.tif"))
        nmo = N("ShaderNodeTexImage"); nmo.image = img(os.path.join(LAYERS, stem + "_NMO.tif"), True)
        L(mp.outputs[0], bcr.inputs[0]); L(mp.outputs[0], nmo.inputs[0])
        c = mix(bcr.outputs["Color"], (*tint, 1.0), 1.0, 'MULTIPLY')
        r = bcr.outputs["Alpha"]
        if col is None:
            col, nrm = c, nmo.outputs["Color"]
            rough = r
        else:
            fac = sep.outputs[i - 1]
            col = mix(col, c, fac)
            nrm = mix(nrm, nmo.outputs["Color"], fac)
            mr = N("ShaderNodeMix")
            L(fac, mr.inputs[0]); L(rough, mr.inputs[2]); L(r, mr.inputs[3])
            rough = mr.outputs[0]
    L(col, bsdf.inputs["Base Color"])
    L(rough, bsdf.inputs["Roughness"])
    # Enfusion normals are DirectX: flip green for Blender
    s2 = N("ShaderNodeSeparateColor"); L(nrm, s2.inputs[0])
    inv = N("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    L(s2.outputs[1], inv.inputs[1])
    cmb = N("ShaderNodeCombineColor")
    L(s2.outputs[0], cmb.inputs[0]); L(inv.outputs[0], cmb.inputs[1]); cmb.inputs[2].default_value = 1.0
    nm = N("ShaderNodeNormalMap"); nm.uv_map = "UVMap"; nm.inputs["Strength"].default_value = 1.0
    L(cmb.outputs[0], nm.inputs["Color"])
    L(nm.outputs[0], bsdf.inputs["Normal"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    return mat


def wood_material():
    name = NAME + "_Wood"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img(os.path.join(BAMIYAN, "Bamiyan_PoplarBark_BCR.tif"))
    nt.links.new(uv.outputs[0], t.inputs[0])
    m = nt.nodes.new("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = 'MULTIPLY'
    m.inputs[0].default_value = 1.0
    nt.links.new(t.outputs["Color"], m.inputs[6])
    m.inputs[7].default_value = (3.0, 2.0, 1.45, 1.0)
    nt.links.new(m.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    return mat


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = False


REF_FBX = os.path.join(os.path.expanduser("~"), "Downloads", "Meshy_AI_Crimson_Citadel_Ruins_20261130_generate.fbx")
