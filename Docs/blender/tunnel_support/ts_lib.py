"""Tunnel support kit (TT_Sup_): own models for timber frames, collapse states, wiring and wall detail.
Imported by ts_build.py (FBX export) and ts_render.py (demo renders). Needs bpy.

Blender axes as in the tunnel kit: X across, Y along the tunnel, Z up, origin on the floor at the joint.
Everything is sized to the standing ring (1.6 x 2.2 m, fillet 0.30, straight wall up to z 1.345, then the shoulder)."""
import bpy, bmesh, math, os, random
from mathutils.bvhtree import BVHTree
from mathutils import Vector, Matrix, noise

# the two wood slots are per model (each has its own mask): to_object names them TT_Sup_<model>_WoodA / B
MATS = ['WoodA', 'WoodB', 'TT_Sup_EndGrain', 'TT_Sup_Iron', 'TT_Sup_Rubble', 'TT_Sup_Stone', 'TT_Sup_Cable', 'TT_Sup_Glass', 'TT_Sup_GlassOff',
        'TT_Sup_Bark', 'TT_Sup_Rope']
WOOD_A, WOOD_B, ENDGRAIN, IRON, RUBBLE, STONE, CABLE, GLASS, GLASSOFF, BARK, ROPE = range(11)
# metres per texture repeat of the tiled materials: rubble 1575 px/m, stone 1700, iron 4096, bark 1860, rope 3200
REP = {IRON: 0.5, RUBBLE: 1.3, STONE: 1.2, CABLE: 0.15, GLASS: 0.2, GLASSOFF: 0.2, ENDGRAIN: 1.0, BARK: 0.55, ROPE: 0.08}

# Low-poly mode for ts_lowpoly.py (None: the full models). Set to a dict of its LEVELS: outlines, breaks and wide splits stay
# geometry; the rest of the relief is baked from the full model into the normal map
LP = None

Z = Vector((0, 0, 1))
Y = Vector((0, 1, 0))
X = Vector((1, 0, 0))


def ring_half_width(z, hw=0.8, H=2.2, r=0.3):
    """Half width of the standing ring at height z (0 outside the opening)"""
    cr = min(0.3, hw * 0.45)
    zws = r + 0.55 * (H - r)
    if z < 0 or z > H:
        return 0.0
    if z < r:
        return hw - r + math.sqrt(max(0.0, r * r - (r - z) ** 2))
    if z <= zws:
        return hw
    s = (z - zws) / (H - zws)
    return cr + (hw - cr) * math.sqrt(max(0.0, 1 - s * s))


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.m, self.s = [], [], [], [], []
        self.hulls = []        # (kind 'wood'|'dirt'|'stone', [points]) convex colliders
        self.c, self.st = [], []   # per face: mask values per corner, atlas strip (None: tiled UVs)
        self.strips = []
        self.sides = []        # faces that lie on the baked atlas at the same place at every level of detail
        self.n = []            # per face: custom normals per corner, or None
        self.key, self.atlas = '', 0.0

    def add_v(self, p):
        self.v.append(Vector(p))
        return len(self.v) - 1

    def face(self, idx, uvs, mat, smooth=False, mask=None, strip=None):
        self.c.append([tuple(v) for v in mask] if mask else None)
        self.st.append(strip)
        self.f.append(list(idx))
        self.uv.append([tuple(u) for u in uvs])
        self.m.append(mat)
        self.s.append(smooth)
        self.n.append(None)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def merge(self, other, matrix=Matrix.Identity(4)):
        base = len(self.v)
        self.v += [matrix @ p for p in other.v]
        self.f += [[i + base for i in f] for f in other.f]
        self.uv += other.uv
        self.m += other.m
        self.s += other.s
        self.c += other.c
        turn = matrix.to_3x3()
        self.n += [None if c is None else [tuple(turn @ Vector(x)) for x in c] for c in other.n]
        self.st += [None if i is None else i + len(self.strips) for i in other.st]
        self.strips += other.strips
        self.sides += [i + len(self.f) - len(other.f) for i in other.sides]
        self.hulls += [(k, [matrix @ p for p in pts]) for k, pts in other.hulls]


def frame_of(direction, up_hint=Z):
    d = direction.normalized()
    a = d.cross(up_hint)
    if a.length < 1e-4:
        a = d.cross(Y)
    a.normalize()
    b = d.cross(a).normalized()     # (a, b, d) right-handed: sections wound a -> b face outwards
    return a, b


def hull_box(m, kind, p0, p1, w, h, up=Z):
    d = (p1 - p0)
    a, b = frame_of(d, up)
    pts = [p + a * (sa * w / 2) + b * (sb * h / 2) for p in (p0, p1) for sa in (-1, 1) for sb in (-1, 1)]
    m.hulls.append((kind, pts))


def sleeve(m, p0, p1, thin, thick, sides, mat=None):
    """A wrapped joint: swells out of the cable and back into it"""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).length
    e = min(0.3, 0.011 / max(d, 1e-5))
    tube(m, [p0, p0.lerp(p1, e * 0.45), p0.lerp(p1, e), p0.lerp(p1, 1 - e), p0.lerp(p1, 1 - e * 0.45), p1],
         [thin, thick * 0.9, thick, thick, thick * 0.9, thin], sides, CABLE if mat is None else mat)


def tube(m, pts, radius, sides, mat, caps=True, smooth=True, radius2=None):
    """Swept circle along a polyline"""
    pts = [Vector(p) for p in pts]
    if LP:
        sides = max(4, int(round(sides * (LP['iron'] if mat == IRON else 0.6))))
    rings = []
    prev_a = None
    dist = 0.0
    ds = []
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d.normalize()
        if prev_a is None:
            a, b = frame_of(d)
        else:
            a = (prev_a - d * prev_a.dot(d)).normalized()
            b = d.cross(a).normalized()
        prev_a = a
        r = radius[i] if isinstance(radius, list) else radius if radius2 is None else radius + (radius2 - radius) * i / (len(pts) - 1)
        rings.append([m.add_v(p + a * (r * math.cos(math.tau * s / sides)) + b * (r * math.sin(math.tau * s / sides))) for s in range(sides)])
        if i:
            dist += (p - pts[i - 1]).length
        ds.append(dist)
    rep = REP[mat]
    peri = math.tau * (max(radius) if isinstance(radius, list) else radius)
    for i in range(len(pts) - 1):
        for s in range(sides):
            t = (s + 1) % sides
            uvs = [(peri * s / sides / rep, ds[i] / rep), (peri * (s + 1) / sides / rep, ds[i] / rep),
                   (peri * (s + 1) / sides / rep, ds[i + 1] / rep), (peri * s / sides / rep, ds[i + 1] / rep)]
            quad = [rings[i][s], rings[i][t], rings[i + 1][t], rings[i + 1][s]]
            m.face(quad, uvs, mat, smooth)
    if caps:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            ids = list(reversed(ring)) if rev else ring
            m.face(ids, [(0.5 + 0.1 * math.cos(math.tau * s / sides), 0.5 + 0.1 * math.sin(math.tau * s / sides)) for s in range(sides)], mat)


_ICO = {}


def ico(sub):
    if sub not in _ICO:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        bm.verts.ensure_lookup_table()
        _ICO[sub] = ([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces])
        bm.free()
    return _ICO[sub]


def rock(m, centre, radius, seed, mat=STONE, squash=(1.0, 0.85, 0.65), sub=2, collide=False):
    """An angular broken stone: a noisy icosphere cut by a few random planes"""
    rnd = random.Random(seed)
    verts, faces = ico(min(sub, LP['stone']) if LP else sub)
    rot = Matrix.Rotation(rnd.random() * math.tau, 3, 'Z') @ Matrix.Rotation(rnd.uniform(-0.6, 0.6), 3, 'X') @ Matrix.Rotation(rnd.uniform(-0.6, 0.6), 3, 'Y')
    cuts = [(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(), rnd.uniform(0.55, 0.85)) for _ in range(6)]
    off = Vector((rnd.random() * 30, rnd.random() * 30, rnd.random() * 30))
    pts = []
    for v in verts:
        p = v.copy()
        for n_, d in cuts:
            e = p.dot(n_) - d
            if e > 0:
                p -= n_ * e
        p *= 1.0 + 0.28 * noise.noise(off + v * 1.7) + 0.16 * noise.noise(off + v * 3.9) + (0.09 * noise.noise(off + v * 9.0) if sub > 2 else 0.0)
        p = Vector((p.x * squash[0], p.y * squash[1], p.z * squash[2])) * radius
        pts.append(rot @ p + Vector(centre))
    ids = [m.add_v(p) for p in pts]
    uo, vo = rnd.random(), rnd.random()
    rep = REP[mat]
    for f in faces:
        p = [pts[i] for i in f]
        n_ = (p[1] - p[0]).cross(p[2] - p[0])
        ax = max(range(3), key=lambda i: abs(n_[i]))
        ua, va = [(1, 2), (0, 2), (0, 1)][ax]
        m.face([ids[i] for i in f], [(q[ua] / rep + uo, q[va] / rep + vo) for q in p], mat, False)
    if collide:
        m.hulls.append(('stone', pts))


# ---------------------------------------------------------------------------------------------------------------------
# Soft edges: nothing man-made here has a knife edge

def soften(m, faces, angle=50.0):
    """Area-weighted normals over these faces; an edge stays hard only where two faces meet at more than `angle`.
    Flat faces keep their own normal almost to the edge, the arris carries the turn"""
    lim = math.cos(math.radians(angle))
    full, unit, around = {}, {}, {}
    for i in faces:
        p = [m.v[v] for v in m.f[i]]
        n = Vector((0.0, 0.0, 0.0))
        for a, b in zip(p[1:], p[2:]):
            n += (a - p[0]).cross(b - p[0])
        full[i] = n
        unit[i] = n.normalized()
        for v in m.f[i]:
            around.setdefault(v, []).append(i)
    for i in faces:
        corners = []
        for v in m.f[i]:
            s = Vector((0.0, 0.0, 0.0))
            for j in around[v]:
                if unit[j].dot(unit[i]) >= lim:
                    s += full[j]
            corners.append(tuple(s.normalized() if s.length > 1e-12 else unit[i]))
        m.n[i] = corners
        m.s[i] = True


def loft(m, rings, mat, caps=(True, True), uvoff=(0.0, 0.0), angle=50.0):
    """Joins closed rings of equal size (points anticlockwise seen looking back along the sweep), softened, tiled UVs"""
    first = len(m.f)
    rep = REP[mat]
    uo, vo = uvoff
    k = len(rings[0])
    ids = [[m.add_v(p) for p in r] for r in rings]
    u = [0.0]
    for i in range(k):
        u.append(u[-1] + (Vector(rings[0][(i + 1) % k]) - Vector(rings[0][i])).length)
    v = 0.0
    for j in range(len(rings) - 1):
        step = (Vector(rings[j + 1][0]) - Vector(rings[j][0])).length
        for i in range(k):
            n = (i + 1) % k
            m.face([ids[j][i], ids[j][n], ids[j + 1][n], ids[j + 1][i]],
                   [(uo + u[i] / rep, vo + v / rep), (uo + u[i + 1] / rep, vo + v / rep),
                    (uo + u[i + 1] / rep, vo + (v + step) / rep), (uo + u[i] / rep, vo + (v + step) / rep)], mat)
        v += step
    for on, ring, flip in ((caps[0], ids[0], True), (caps[1], ids[-1], False)):
        if not on:
            continue
        loop = ring[::-1] if flip else ring
        pts = [m.v[x] for x in loop]
        c = sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)
        ax = (pts[0] - c).normalized()
        n = (pts[0] - c).cross(pts[len(pts) // 3] - c).normalized()
        ay = n.cross(ax)
        m.face(loop, [(uo + (p - c).dot(ax) / rep, vo + (p - c).dot(ay) / rep) for p in pts], mat)
    soften(m, range(first, len(m.f)), angle)


def rounded_rect(hw, hh, r, seg=3):
    r = min(r, hw * 0.95, hh * 0.95)
    seg = 1 if LP else seg
    out = []
    for cx, cy, a0 in ((hw - r, hh - r, 0.0), (r - hw, hh - r, 90.0), (r - hw, r - hh, 180.0), (hw - r, r - hh, 270.0)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def circle(sides):
    sides = max(6, int(round(sides * LP['iron']))) if LP else sides
    return [(math.cos(math.tau * i / sides), math.sin(math.tau * i / sides)) for i in range(sides)]


def hexagon(corner, seg=2, phase=0.0):
    """Unit hexagon with its corners rounded by radius `corner`"""
    out = []
    seg = 1 if LP else seg
    half = math.pi / 6
    for k in range(6):
        a = phase + math.tau * k / 6
        d = 1.0 - corner / math.cos(half)
        for j in range(seg + 1):
            b = a - half + 2 * half * j / seg
            out.append((d * math.cos(a) + corner * math.cos(b), d * math.sin(a) + corner * math.sin(b)))
    return out


def turned(m, at, axis, layers, outline, mat, uvoff=(0.0, 0.0), caps=(True, True), angle=50.0):
    """A turned or forged part: layers [(height along axis, size)] of one outline"""
    at, axis = Vector(at), Vector(axis).normalized()
    a, b = frame_of(axis, Y if abs(axis.y) < 0.9 else Z)
    loft(m, [[at + axis * h + a * (x * s) + b * (y * s) for x, y in outline] for h, s in layers], mat, caps, uvoff, angle)


def fillet(pts, radius, seg=5):
    """A bar's centre line with its corners bent round"""
    pts = [Vector(p) for p in pts]
    seg = LP['bend'] if LP else seg
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        p = pts[i]
        u, v = pts[i - 1] - p, pts[i + 1] - p
        d = min(radius, u.length * 0.45, v.length * 0.45)
        a, b = p + u.normalized() * d, p + v.normalized() * d
        for k in range(seg + 1):
            f = k / seg
            out.append(a * (1 - f) ** 2 + p * (2 * f * (1 - f)) + b * f ** 2)
    out.append(pts[-1])
    return out


def wood_bvh(m):
    from mathutils.bvhtree import BVHTree
    faces = [f for f, k in zip(m.f, m.m) if k in (WOOD_A, WOOD_B)]
    return BVHTree.FromPolygons(m.v, faces) if faces else None


def seat(bvh, p, normal, reach=0.045):
    """How far above p (along normal) the timber under it comes, or None"""
    if bvh is None:
        return None
    hit = bvh.ray_cast(p + normal * reach, -normal, reach * 2)[0]
    return None if hit is None else (hit - p).dot(normal)


def bolt(m, at, normal, seed, size=1.0):
    """Washer, hexagon head with its corners worn round, and the end of the thread"""
    if LP and not LP['nails']:
        return
    rnd = random.Random(seed)
    at, normal = Vector(at), Vector(normal).normalized()
    uv = (rnd.random(), rnd.random())
    turned(m, at, normal, [(-0.001, 0.0172 * size), (0.0008, 0.019 * size), (0.0024, 0.0188 * size), (0.0034, 0.0172 * size)], circle(18), IRON, uv)
    turned(m, at, normal, [(0.003, 0.0126 * size), (0.0044, 0.0134 * size), (0.0100, 0.0134 * size), (0.0115, 0.0122 * size), (0.0121, 0.0098 * size)],
           hexagon(0.17, 2, rnd.random()), IRON, uv)
    turned(m, at, normal, [(0.0115, 0.0058 * size), (0.0158, 0.0058 * size), (0.0170, 0.0044 * size)], circle(10), IRON, uv)


def flat_bar(m, centres, wides, normals, width, thick, seed):
    """A forged strip along `centres`: rounded section, rounded ends, edges not quite straight"""
    rnd = random.Random(seed)
    outline = rounded_rect(1.0, 1.0, 0.3, 1)
    rings = []
    last = len(centres) - 1
    for i, (c, side, nor) in enumerate(zip(centres, wides, normals)):
        w = width / 2 + 0.0012 * noise.noise(Vector((i * 0.6, seed * 7.0, 0)))
        h = thick / 2
        if i in (0, last):
            w, h = w * 0.66, h * 0.55
        elif i in (1, last - 1):
            w, h = w * 0.93, h * 0.92
        rr = min(0.0024, w * 0.5, h * 0.8)
        rings.append([c + side * x + nor * y for x, y in rounded_rect(w, h, rr, 3)])
    loft(m, rings, IRON, uvoff=(rnd.random(), rnd.random()))


def ends_in(length, step=0.014):
    """Stations along a bar: close together at its rounded ends"""
    step = step * 3 if LP else step
    inner = max(2, int(math.ceil((length - 0.024) / step)))
    return [0.0, 0.0035, 0.012] + [0.012 + (length - 0.024) * k / inner for k in range(1, inner)] + [length - 0.012, length - 0.0035, length]


# ---------------------------------------------------------------------------------------------------------------------
# Support frames

POST_X, POST_W = 0.815, 0.12       # inner faces at x = +-0.755 (the ring is +-0.8)
CAP_UNDER = 2.155                   # the ring's crown is 2.2
# Where frames go in a 4 m straight, metres from its entry joint. Within 0.5 m of a joint the earth is exactly the walk ring and
# would swallow a frame; here it has opened to about +-0.9, so the timber stands clear of it and out of the way
STATIONS = (0.9, 3.0)


def strap(m, at, normal, length, seed, vertical=True):
    """Rusty forged strap with two bolts, bedded on the timber under it"""
    rnd = random.Random(seed)
    at, normal = Vector(at), Vector(normal).normalized()
    up = Z if vertical else X
    side = normal.cross(up).normalized()
    up = side.cross(normal).normalized()
    bvh = wood_bvh(m)
    ds = ends_in(length)
    lie = []
    for d in ds:
        p = at + up * (d - length / 2)
        hs = [seat(bvh, p + side * s, normal) for s in (-0.024, -0.012, 0.0, 0.012, 0.024)]
        hs = [h for h in hs if h is not None]
        lie.append(max(hs) if hs else 0.0)
    for _ in range(2):          # a stiff bar rides the high spots
        lie = [max(lie[i], (lie[max(0, i - 1)] + lie[min(len(lie) - 1, i + 1)]) / 2) for i in range(len(lie))]
    thick = 0.007
    centres = [at + up * (d - length / 2) + normal * (h + thick / 2 - 0.0012) for d, h in zip(ds, lie)]
    flat_bar(m, centres, [side] * len(ds), [normal] * len(ds), 0.052, thick, seed)
    for s in (-0.31, 0.31):
        d = s * length + length / 2
        i = min(range(len(ds)), key=lambda k: abs(ds[k] - d))
        bolt(m, at + up * (s * length) + normal * (lie[i] + thick - 0.0022), normal, seed + s)


def u_band(m, x, y_half, z_low, z_top, seed):
    """A strap bent under a beam and up both its sides, one bolt through each leg"""
    path = fillet([(x, -y_half, z_top), (x, -y_half, z_low), (x, y_half, z_low), (x, y_half, z_top)], 0.036, 7)
    pts = [path[0]]
    for a, b in zip(path, path[1:]):
        n = max(1, int((b - a).length / (0.05 if LP else 0.016)))
        pts += [a.lerp(b, k / n) for k in range(1, n + 1)]
    pts = [pts[0], pts[0].lerp(pts[1], 0.25)] + pts[1:-1] + [pts[-1].lerp(pts[-2], 0.25), pts[-1]]
    normals = []
    for i in range(len(pts)):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        normals.append(d.cross(X).normalized())          # outwards, for a path going down, across, up
    flat_bar(m, pts, [X] * len(pts), normals, 0.052, 0.0065, seed)
    mid = (z_low + z_top) / 2 + 0.012
    for sg in (-1, 1):
        bolt(m, (x, sg * (y_half + 0.0018), mid), (0, sg, 0), seed + sg)


def dog(m, a_, b_, out, r=0.009, bedded=True):
    """Mine dog: a bar bent over at both ends and driven into two timbers it ties"""
    a_, b_, out = Vector(a_), Vector(b_), Vector(out).normalized()
    if bedded:
        bvh = wood_bvh(m)
        ha, hb = seat(bvh, a_, out), seat(bvh, b_, out)
        a_ = a_ + out * ((ha if ha is not None else 0.0) + r * 0.55)
        b_ = b_ + out * ((hb if hb is not None else 0.0) + r * 0.55)
    else:
        a_, b_ = a_ + out * 0.016, b_ + out * 0.016
    along = (b_ - a_).normalized()
    path = fillet([a_ - out * 0.034 + along * 0.004, a_, a_.lerp(b_, 0.5) + out * 0.0015, b_, b_ - out * 0.034 - along * 0.004], 0.019, 6)
    tube(m, path, [r * (0.45 if i == 0 or i == len(path) - 1 else 1.0) for i in range(len(path))], 10, IRON)


def frame_model(variant, res=1.0):
    """One timber set that follows the arch, so it takes next to nothing from the walk ring: two posts, two raking timbers over
    the shoulders, a cap, boards on the roof and behind the posts, iron, rope, and what has splintered off onto the floor.
    A: sound, a side board gone and one hanging. B: split cap banded with iron, a sister timber, a forked board.
    C: a snapped post splinted with a second pole and lashed, boards broken.
    Clear passage about 1.46 m wide and 2.13 m high; its colliders only stop bullets and blasts"""
    m = Mesh()
    m.key = 'Frame_' + variant
    rnd = random.Random(1000 + ord(variant))
    for sg in (-1, 1):
        inner = math.pi if sg < 0 else 0.0                      # the angle of the face towards the passage
        foot = Vector((sg * (POST_X + rnd.uniform(0.0, 0.01)), 0.0, -0.05))
        knee = Vector((sg * POST_X, 0.0, 1.69))
        k1, k2, k3, k4 = (rnd.random() for _ in range(4))
        seen = (inner, math.pi / 2, 3 * math.pi / 2)
        if variant == 'C' and sg < 0:                           # snapped, and splinted
            wood(m, foot, (sg * POST_X, 0.0, 0.93), POST_W, 0.128, k1, up=Y, res=res, n=2.7, broken=(0, 0.11), splits=3,
                 split_faces=seen, knots=2, collide=True)
            wood(m, (sg * (POST_X + 0.006), 0.016, 0.96), knee, POST_W * 0.96, 0.124, k2, up=Y, res=res, n=2.7, broken=(0.1, 0),
                 splits=2, split_faces=seen, knots=1, collide=True)
            wood(m, (sg * (POST_X + 0.004), 0.112, 0.46), (sg * (POST_X - 0.002), 0.104, 1.42), 0.088, 0.082, k3, up=Y, res=res,
                 n=2.2, lump=0.005, splits=2, split_faces=seen, knots=2, bark=2)
            for z, turns in ((0.68, 6), (1.2, 5)):
                lashing(m, (sg * POST_X, 0.045, z), Z, 0.064, 0.108, turns, k4 + z, tail=0.2 if z > 1 else 0.0,
                        tail_from=(sg * (POST_X - 0.062), 0.1, z - 0.04), res=res)
        else:
            wood(m, foot, knee, POST_W, 0.13, k1, up=Y, res=res, n=2.7 + 0.5 * k2, lump=0.0042, bend=(k3 - 0.5) * 0.012,
                 taper=0.02, splits=3, split_faces=seen, knots=2, flats=4, bark=2 if (variant == 'A') == (sg < 0) else 0, collide=True)
        # the raking timber; the right one carries the lamp's wire on its inner face, so no split there
        k5 = rnd.random()
        wood(m, (sg * POST_X, 0.0, 1.655), (sg * 0.553, 0.0, 2.195), 0.11, 0.125, k5, up=Y, res=res, n=3.2, lump=0.0028, taper=0.0,
             splits=2, split_faces=(math.pi / 2, 3 * math.pi / 2), knots=1, flats=2, collide=True)
        tie = variant != 'C' and sg < 0
        if tie:                                                  # lashed instead of strapped
            z = 1.58 if variant == 'A' else 1.02
            lashing(m, (sg * POST_X, 0.0, z), Z, 0.063, 0.068, 6, rnd.random(), tail=0.36 if variant == 'A' else 0.22,
                    tail_from=(sg * (POST_X - 0.055), -0.074, z - 0.045), res=res)
        else:
            rnd.random()
        if not (tie and variant == 'A'):
            strap(m, (sg * (POST_X - POST_W / 2 - 0.002), 0.0, 1.55), (-sg, 0, 0), 0.2, rnd.random())
        else:
            rnd.random()
        for face_y in (-1, 1):
            dog(m, (sg * 0.80, face_y * 0.062, 1.55), (sg * 0.715, face_y * 0.062, 1.86), (0, face_y, 0), r=0.0065)
        # wedge driven in on the cap end
        board(m, (sg * 0.45, -0.01, 2.297), (sg * 0.63, -0.005, 2.302), 0.09, 0.034, rnd.random(), res=res, flat_up=True,
              broken=(0, 0.02), splits=1)
        nail(m, (sg * (POST_X - 0.02), -0.066, rnd.uniform(0.9, 1.4)), (0, -1, 0), rnd.random())

    # the cap: its underside carries the lamp's wire on the right half
    tilt = rnd.uniform(-0.004, 0.004)
    key = rnd.random()
    wood(m, (-0.615, 0, CAP_UNDER + 0.062 - tilt), (0.615, 0, CAP_UNDER + 0.062 + tilt), 0.124, 0.145, key, up=Y, res=res, n=3.0,
         lump=0.0032, taper=0.0, splits=3, split_faces=(math.pi / 2, 3 * math.pi / 2), knots=2, flats=3, collide=True,
         broken=(0.025, 0.0) if variant == 'C' else (0, 0), bark=1 if variant == 'B' else 0,
         big_split=(math.pi / 2, 0.16, 0.74, 0.024, 0.05) if variant == 'B' else None)
    if variant == 'B':
        band_seed = rnd.random()
        rnd.random()
        u_band(m, -0.12, 0.0765, CAP_UNDER - 0.0045, CAP_UNDER + 0.128, band_seed)
        # on the left post: the cable passes the right one at knee height, whichever way the frame is turned
        wood(m, (-(POST_X - 0.01), 0.116, 1.5), (-0.5, 0.112, 2.2), 0.085, 0.09, rnd.random(), up=Y, res=res, n=2.3, lump=0.005,
             broken=(0.05, 0), splits=2, bark=2)

    # boards on the cap, along the tunnel
    top = CAP_UNDER + 0.14
    for i, x in enumerate((-0.43, -0.22, -0.01, 0.2, 0.43)):
        x += rnd.uniform(-0.025, 0.025)
        y0, y1 = -rnd.uniform(0.34, 0.54), rnd.uniform(0.34, 0.54)
        width, thick, key = rnd.uniform(0.13, 0.19), rnd.uniform(0.026, 0.034), rnd.random()
        skew, b0, b1 = rnd.uniform(-0.03, 0.03), rnd.uniform(0.0, 0.09), rnd.uniform(0.0, 0.09)
        z = top + rnd.uniform(0.0, 0.008)
        if i == {'C': 0}.get(variant):                          # one snapped, its end sagging: on C only, it stands out
            board(m, (x, y0, z), (x, -0.02, z), width, thick, key, res=res, flat_up=True, broken=(b0, 0.07))
            board(m, (x, 0.06, z - 0.008), (x + skew, y1, z - 0.105), width * 0.92, thick, key * 0.5, res=res, flat_up=True,
                  broken=(0.08, b1))
        elif i == {'A': 3, 'B': 0, 'C': 2}[variant]:
            forked_board(m, (x, y0, z), (x + skew, y1, z), width, thick, key, 0.26, res=res, flat_up=True)
        else:
            board(m, (x - skew, y0, z), (x + skew, y1, z), width, thick, key, res=res, flat_up=True, broken=(b0 if b0 > 0.035 else 0, b1 if b1 > 0.035 else 0))
    for sg in (-1, 1):                                          # blocking packed up into the roof
        wood(m, (sg * 0.3, 0.0, top + 0.012), (sg * 0.3 + rnd.uniform(-0.02, 0.02), 0.0, 2.57), 0.11, 0.12, rnd.random(), up=Y,
             res=res * 0.6, n=3.5, splits=1, knots=0, taper=0.0)

    # side lagging: uneven boards behind the posts
    heights = {'A': [0.33, 0.70, 1.12, 1.46], 'B': [0.42, 0.83, 1.10, 1.50], 'C': [0.30, 0.66, 1.04, 1.44]}[variant]
    for sg in (-1, 1):
        for i, z in enumerate(heights):
            x = sg * (POST_X + POST_W / 2 + 0.017)
            half, shift = rnd.uniform(0.22, 0.34), rnd.uniform(-0.05, 0.05)
            sag, width, key = rnd.uniform(-0.03, 0.03), rnd.uniform(0.11, 0.19), rnd.random()
            b0, b1 = rnd.uniform(0.0, 0.08), rnd.uniform(0.0, 0.08)
            what = {('A', 1, 2): 'gone', ('A', -1, 3): 'hang', ('B', -1, 2): 'fork', ('B', 1, 0): 'gone',
                    ('C', -1, 1): 'snap', ('C', 1, 2): 'hang', ('C', 1, 1): 'gone'}.get((variant, sg, i))
            if what == 'gone':
                nail(m, (sg * (POST_X - 0.01), 0.068, z), (0, 1, 0), key)
            elif what == 'hang':
                board(m, (x, -half, z + 0.02), (x - sg * 0.006, half * 0.8, z - 0.17), width, 0.028, key, res=res, broken=(0, 0.05))
            elif what == 'fork':
                forked_board(m, (x, -half, z), (x, half + 0.04, z + sag), width, 0.028, key, 0.24, res=res)
            elif what == 'snap':
                board(m, (x, -half, z), (x, -0.04, z - 0.012), width, 0.028, key, res=res, broken=(b0, 0.09))
                board(m, (x, 0.03, z - 0.06), (x, half, z), width * 0.9, 0.028, key * 0.5, res=res, broken=(0.1, b1))
            else:
                board(m, (x, -half + shift, z - sag), (x, half + shift, z + sag), width, 0.028, key, res=res,
                      broken=(b0 if b0 > 0.045 else 0, b1 if b1 > 0.045 else 0))
    # sleeper half sunk in the floor (visual only, nobody should trip over it)
    wood(m, (-0.86, 0.0, -0.035), (0.86, 0.01, -0.03), 0.17, 0.09, rnd.random(), res=res, n=3.5, splits=3,
         split_faces=(3 * math.pi / 2,), knots=2, broken=(0.03, 0.04), look=(0.5, 0.5, 0.9))
    litter(m, 300 + ord(variant), 34 if variant == 'C' else 22, res=res)
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Collapse

def heap_face(half_len, seed, x, z, side):
    """Where the face of a fall is (y) on the given side (-1 / +1); the same at every level of detail"""
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.9))
    p = Vector((x, side * 7.0, z))
    lumps = 0.24 * noise.noise(off + p * 1.9) + 0.11 * noise.noise(off + p * 4.8) + 0.045 * noise.noise(off + p * 13.0)
    clods = max(0.0, noise.noise(off + p * 8.0)) * 0.11
    return max(0.12, half_len(x, z) + lumps + clods) * side


def heap(m, half_len, seed, notch=None, x_half=1.15, z0=-0.12, z1=2.72, res=1.0, roof=None):
    """The fallen earth: a closed solid whose two faces are height fields over the tunnel's cross-section. half_len(x, z): how far
    it reaches along the tunnel either side of the joint. notch = (x0, x1, ztop): a crawl hole left at floor level, right through.
    The section is far larger than the ring: its rim is buried in the surrounding earth"""
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.9))

    def lines(lo, hi, step, must):
        keys = sorted(set([lo, hi] + [v for v in must if lo < v < hi]))
        out = [keys[0]]
        for a, b in zip(keys, keys[1:]):
            n = max(1, round((b - a) / step))
            out += [a + (b - a) * i / n for i in range(1, n + 1)]
        return out

    step = 0.07 / max(0.12 if LP else 0.3, res)
    xs = lines(-x_half, x_half, step, notch[:2] if notch else [])
    zs = lines(z0, z1, step, [notch[2]] if notch else [])

    def inside(i, k):
        if notch is None:
            return False
        cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[k] + zs[k + 1]) / 2
        return notch[0] < cx < notch[1] and cz < notch[2]

    cells = [(i, k) for i in range(len(xs) - 1) for k in range(len(zs) - 1) if not inside(i, k)]

    def jitter(x, z):
        j = noise.noise_vector(off + Vector((x * 6.0, 0, z * 6.0))) * 0.03
        dx, dz = j.x, j.z
        if notch and abs(z - notch[2]) < 1e-6 and notch[0] - 1e-6 <= x <= notch[1] + 1e-6:
            dz = abs(dz)                                   # only ever opens the hole up
        if notch and z <= notch[2] + 1e-6:
            if abs(x - notch[0]) < 1e-6:
                dx = -abs(dx)
            if abs(x - notch[1]) < 1e-6:
                dx = abs(dx)
        return x + dx, z + dz

    pos = {}
    ids = [{}, {}]

    def vert(side, i, k):
        if (i, k) not in ids[side]:
            if (i, k) not in pos:
                pos[(i, k)] = jitter(xs[i], zs[k])
            x, z = pos[(i, k)]
            y = heap_face(half_len, seed, x, z, -1 if side == 0 else 1)
            ids[side][(i, k)] = m.add_v((x, y, z))
        return ids[side][(i, k)]

    rep = REP[RUBBLE]
    uo = (seed * 0.37) % 1.0

    def uv_face(i_):
        p = m.v[i_]
        return (p.x / rep + uo, p.z / rep + abs(p.y) * 0.6 / rep)

    for side in (0, 1):
        for i, k in cells:
            q = [vert(side, i, k), vert(side, i + 1, k), vert(side, i + 1, k + 1), vert(side, i, k + 1)]
            if side == 1:
                q.reverse()
            m.face(q, [uv_face(a) for a in q], RUBBLE, True)
    # the rim: every cell edge used once, front joined to back
    edges = {}
    for i, k in cells:
        cyc = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
        for a, b in zip(cyc, cyc[1:] + cyc[:1]):
            edges[(a, b)] = True
    rim = [(a, b) for a, b in edges if (b, a) not in edges]
    columns = {}
    steps = 5 if LP and res < 0.4 else 14

    def column(key):
        if key not in columns:
            f, b = vert(0, *key), vert(1, *key)
            col = [f]
            x, z = pos[key]
            on_notch = notch and notch[0] - 0.01 <= x <= notch[1] + 0.01 and z <= notch[2] + 0.06 and not abs(z - z0) < 0.05
            for s in range(1, steps):
                p = m.v[f].lerp(m.v[b], s / steps)
                if on_notch:                               # lumpy walls of the crawl hole, bumps into the earth only
                    away = Vector((p.x - (notch[0] + notch[1]) / 2, 0, p.z - 0.2)).normalized()
                    p = p + away * (abs(noise.noise(off + p * 7.0)) * 0.09)
                col.append(m.add_v(p))
            col.append(b)
            columns[key] = col
        return columns[key]

    for a, b in rim:
        ca, cb = column(a), column(b)
        for s in range(steps):
            q = [cb[s], ca[s], ca[s + 1], cb[s + 1]]
            m.face(q, [(0, 0)] * 4, RUBBLE, True)
    if roof:          # bend the level roof of the hole into the broken one; the earth above and below stretches with it
        x0, x1, zref = notch
        for i, p in enumerate(m.v):
            beside = max(x0 - p.x, p.x - x1, 0.0)
            blend = 1.0 - smooth(beside / 0.22)
            if blend <= 0.0:
                continue
            w = roof(clamp(p.x, x0, x1), p.y)
            nz = z0 + (p.z - z0) * (w - z0) / (zref - z0) if p.z <= zref else w + (p.z - zref) * (z1 - w) / (z1 - zref)
            m.v[i] = Vector((p.x, p.y, p.z + (nz - p.z) * blend))
    box_uv(m, uo)


def box_uv(m, offset):
    """Each face projected along its own main axis: no stretching, whatever the slope"""
    for i, f in enumerate(m.f):
        p = [m.v[v] for v in f]
        n = (p[2] - p[0]).cross(p[-1] - p[1])
        ax = max(range(3), key=lambda k: abs(n[k]))
        ua, va = [(1, 2), (0, 2), (0, 1)][ax]
        rep = REP[m.m[i]]
        m.uv[i] = [(q[ua] / rep + offset, q[va] / rep) for q in p]


def surface_y(m_front, x, z, side):
    best = None
    for p in m_front:
        d = (p.x - x) ** 2 + (p.z - z) ** 2
        if (p.y < 0) == (side < 0) and (best is None or d < best[0]):
            best = (d, p.y)
    return best[1] if best else side * 0.4


def scatter_rubble(m, heap_verts, half_len, seed, n, notch=None, res=1.0, roof=None):
    rnd = random.Random(seed)
    placed = 0
    while placed < n:
        side = rnd.choice((-1, 1))
        z = rnd.random() ** 1.9 * 1.9
        x = rnd.uniform(-0.82, 0.82)
        big = rnd.random() < 0.22
        r = rnd.uniform(0.12, 0.27) if big else rnd.uniform(0.025, 0.09)
        if big:
            z *= 0.7
        if abs(x) > ring_half_width(max(z, 0.1)) + 0.03:
            continue
        if notch and notch[0] - r < x < notch[1] + r and z < (roof(clamp(x, notch[0], notch[1]), side * half_len(x, notch[2])) + 0.1 if roof else notch[2]) + r * 0.8:
            continue
        y = surface_y(heap_verts, x, z, side)
        key, mat_ = rnd.random(), STONE if rnd.random() < 0.4 else RUBBLE
        if res > 0.5 or r > 0.06:
            rock(m, (x, y + side * r * 0.12, z), r, key, mat=mat_, sub=max(1, (3 if r > 0.11 else 2 if r > 0.05 else 1) - (res < 0.6)))
        placed += 1
    # spill on the floor in front of both faces
    for i in range(int(n * 0.75)):
        side = rnd.choice((-1, 1))
        x = rnd.uniform(-0.66, 0.66)
        reach = half_len(x, 0.0) + rnd.random() ** 1.6 * 0.75
        r = rnd.uniform(0.015, 0.06)
        in_way = roof and -0.55 < x < 0.35
        if notch and notch[0] - r < x < notch[1] + r and rnd.random() < 0.85:
            r *= 0.5
        if in_way:
            r = min(r, 0.028)
        key, mat_ = rnd.random(), STONE if rnd.random() < 0.5 else RUBBLE
        if res > 0.5:
            rock(m, (x, side * reach, r * 0.2), r, key, mat=mat_, sub=1)


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


# The two states a man can still get through. Heights are the clear height under the broken timber, by x: high on the left,
# low to the right, with the sag where the cap snapped. lo/hi: the opening's sides. mouth: how much it lifts at both ends
BROKEN = {
    # stooping: nowhere high enough to stand (a standing man needs about 1.8 m)
    'Crouch': dict(lo=-0.9, hi=0.9, line=((-0.9, 1.73), (-0.55, 1.67), (-0.2, 1.54), (0.17, 1.30), (0.5, 1.37), (0.9, 1.26)),
                   mouth=0.09, kink=0.17, reach=0.42, seed=5),
    # crawling: a squeeze under the left side, hardly anything on the right
    'Prone': dict(lo=-0.78, hi=0.62, line=((-0.78, 1.02), (-0.5, 0.93), (-0.15, 0.86), (0.13, 0.69), (0.37, 0.72), (0.62, 0.60)),
                  mouth=0.06, kink=0.13, reach=0.5, seed=11),
}


def clear_height(kind, x, y=0.0):
    line = BROKEN[kind]['line']
    x = clamp(x, line[0][0], line[-1][0])
    for (xa, za), (xb, zb) in zip(line, line[1:]):
        if x <= xb:
            z = za + (zb - za) * (x - xa) / (xb - xa)
            break
    return z + BROKEN[kind]['mouth'] * min(1.0, (y / 0.75) ** 2)


def collapse_model(kind, res=1.0):
    """'Crouch': the cap has snapped and the roof hangs low and lopsided. 'Prone': it has come further down, a crawl hole is
    left under it. 'Blocked': full to the crown. The old frame's timber is in it, snapped, still carrying what it can"""
    m = Mesh()
    m.key = 'Collapse_' + kind
    rnd = random.Random({'Crouch': 63, 'Prone': 77, 'Blocked': 91}[kind])
    spec = BROKEN.get(kind)
    if spec:
        lo_, hi_, reach = spec['lo'], spec['hi'], spec['reach']
        zref = {'Crouch': 1.4, 'Prone': 0.85}[kind]
        notch = (lo_, hi_, zref)
        off = Vector((spec['seed'] * 2.3, 1.0, 4.0))

        def half_len(x, z):
            above = max(0.0, z - zref)
            ragged = 0.2 * noise.noise(off + Vector((x * 2.6, z * 2.0, 0)))
            low = reach + 0.35 * max(0.0, 1 - z / 1.4) * clamp((abs(x + 0.1) - 0.45) / 0.35)
            return max(0.2, low + ragged + above * 0.2 + 0.1 * x)

        def roof(x, y):
            # the earth lies above the timber: broken into blocks, never hanging below the clear height
            n1 = noise.noise(off + Vector((x * 4.0, y * 4.0, 0)))
            n2 = noise.noise(off + Vector((x * 9.0 + 7, y * 9.0, 2)))
            return clear_height(kind, x, y) + 0.2 + abs(n1) * 0.17 + abs(n2) * 0.07
    else:
        notch = roof = None

        def half_len(x, z):
            centre = 1.0 - 0.45 * min(1.0, abs(x + 0.15) / 0.8) ** 2
            return 0.28 + 1.25 * max(0.0, 1 - z / 1.9) ** 1.15 * centre + max(0.0, (z - 1.7)) * 0.3
    body = Mesh()
    earth = LP['earth'] if LP else res              # the fallen earth has its own level in low-poly mode
    heap(body, half_len, {'Crouch': 3, 'Prone': 5, 'Blocked': 9}[kind], notch=notch, res=earth, roof=roof)
    m.merge(body)
    front = [p for p in body.v]
    scatter_rubble(m, front, half_len, rnd.random(), {'Crouch': 120, 'Prone': 160, 'Blocked': 220}[kind], notch=notch, res=earth, roof=roof)

    def look():
        return (rnd.uniform(0.3, 1.0), rnd.uniform(0.2, 0.7), 0.35)

    def log(p0, p1, w, h, key, broken, **kw):
        kw.setdefault('splits', 3)
        wood(m, p0, p1, w, h, key, up=Y, res=res, n=2.8, lump=0.006, broken=broken, split_faces=(math.pi / 2, 3 * math.pi / 2, 0.0, math.pi),
             look=look(), **kw)

    def plank(p0, p1, width, thick, key, broken, flat=False):
        board(m, p0, p1, width, thick, key, res=res, broken=broken, splits=2, look=look(), flat_up=flat)

    wood(m, (-0.86, 0.0, -0.035), (0.86, 0.01, -0.03), 0.17, 0.09, rnd.random(), res=res, n=3.5, split_faces=(3 * math.pi / 2,))

    def under(x, y, up=0.0):
        """A point whose underside-of-timber height is the clear height there"""
        return Vector((x, y, clear_height(kind, x, y) + up))

    if kind in BROKEN:
        k = spec['kink']
        left_post = -0.80 if kind == 'Crouch' else -0.75
        # ---- the old cap and its neighbour, snapped at the sag, each half lying at the angle the earth came down at
        for i, yy in enumerate((-0.30, 0.27)):
            at_k = k + (0.0 if i == 0 else -0.28)
            skew = rnd.uniform(-0.06, 0.06)
            seg = [(left_post - 0.02, yy), (at_k + 0.03, yy + skew)]
            log(under(seg[0][0], seg[0][1], 0.075), under(seg[1][0], seg[1][1], 0.062), 0.14, 0.15, rnd.random(), (0, 0.17), bend=0.012,
                big_split=(3 * math.pi / 2, 0.45, 1.02, 0.018, 0.04))
            log(under(at_k - 0.04, yy + skew + 0.07, 0.115), under(hi_ + 0.02, yy - skew, 0.07), 0.135, 0.145, rnd.random(), (0.19, 0.03), bend=-0.01)
        # ---- what still holds it. Left: a post, leaning now. Right: a post snapped and kinked under the load
        for yy, lean in ((-0.31, 0.05), (0.28, -0.03)):
            log((left_post - 0.02, yy, -0.05), (left_post + lean * 0.3, yy + lean, clear_height(kind, left_post, yy) + 0.02), 0.125, 0.13,
                rnd.random(), (0, 0.04))
        top_r = clear_height(kind, hi_ - 0.14, -0.3)
        log((hi_ - 0.04 if kind == 'Prone' else 0.78, -0.34, -0.05), (0.74 if kind == 'Crouch' else 0.66, -0.31, top_r * 0.46), 0.125, 0.13,
            rnd.random(), (0, 0.16))
        log((0.60 if kind == 'Crouch' else 0.58, -0.25, top_r * 0.40), (0.76 if kind == 'Crouch' else 0.64, -0.30, top_r + 0.02), 0.115, 0.12,
            rnd.random(), (0.15, 0.03))
        # a prop jammed from the right wall foot up under the sag
        log((0.80 if kind == 'Crouch' else 0.78, 0.10, -0.03), under(0.50 if kind == 'Crouch' else 0.46, 0.04, 0.03), 0.105, 0.11, rnd.random(), (0, 0.07), bark=1)
        # ---- roof boards riding on the broken caps, along the tunnel, some torn through
        xs = (-0.66, -0.43, -0.2, 0.04, 0.3, 0.55)
        for i, x in enumerate(xs):
            if kind == 'Prone' and x > 0.5:
                continue
            x += rnd.uniform(-0.04, 0.04)
            skew = rnd.uniform(-0.09, 0.09)
            y0, y1 = -half_len(x, zref) - rnd.uniform(0.03, 0.16), half_len(x, zref) + rnd.uniform(-0.06, 0.14)
            width, key = rnd.uniform(0.12, 0.18), rnd.random()
            b0, b1 = rnd.uniform(0.03, 0.12), rnd.uniform(0.03, 0.13)
            up = 0.165 + rnd.uniform(-0.012, 0.02)
            if i in (1, 4):               # snapped between the caps, one end dropped
                ym = rnd.uniform(-0.1, 0.12)
                plank(under(x, y0, up), under(x + skew * 0.4, ym - 0.02, up), width, 0.032, key, (b0, 0.11), flat=True)
                plank(under(x + skew * 0.5, ym + 0.05, up - 0.055), under(x + skew, y1, up - 0.02), width * 0.9, 0.032, key * 0.5, (0.1, b1), flat=True)
            else:
                plank(under(x - skew, y0, up), under(x + skew, y1, up), width, 0.032, key, (b0, b1), flat=True)
        # ---- boards hanging out of both mouths, high side only, clear of the way through
        drop = 0.13 if kind == 'Crouch' else 0.08
        for sg in (-1, 1):
            x = -0.62 + rnd.uniform(-0.06, 0.04)
            y = sg * (half_len(x, zref) + 0.05)
            plank(under(x + 0.16, y - sg * 0.22, 0.14), under(x - 0.09, y + sg * 0.12, -drop), 0.13, 0.028, rnd.random(), (0.03, 0.11))
        # ---- right side lagging pushed in, and the second timber of the roof come to rest outside the hole
        for z, sg in ((0.28, -1), (0.52, 1), (0.74 if kind == 'Crouch' else 0.2, -1)):
            plank((0.80, sg * 0.1, z), (0.66 if kind == 'Crouch' else 0.62, sg * 0.62, z - 0.11), 0.14, 0.028, rnd.random(), (0.05, 0.1))
        def on_face(x, z, side):                     # bedded in the face of the fall, whatever its lumps do there
            w = roof(x, side * half_len(x, zref))           # the earth over the hole has been stretched: look where it came from
            was = zref + (z - w) * (2.72 - zref) / max(0.2, 2.72 - w) if z > w else zref
            return Vector((x, heap_face(half_len, {'Crouch': 3, 'Prone': 5}[kind], x, was, side) + side * 0.035, z))
        crouched = kind == 'Crouch'
        log(on_face(-0.76, 1.98 if crouched else 1.62, -1), on_face(0.12, 1.74 if crouched else 1.12, -1), 0.12, 0.125, rnd.random(), (0, 0.16))
        log(on_face(0.22, 1.62 if crouched else 1.05, 1), on_face(0.74, 1.80 if crouched else 1.4, 1), 0.11, 0.115, rnd.random(), (0.15, 0))
        # ---- clods and stones caught between the timber
        for i in range(46):                  # half in the earth overhead, or lying on the snapped caps; none in mid air
            x, y = rnd.uniform(lo_ + 0.1, hi_ - 0.1), rnd.uniform(-1.0, 1.0) * reach * 1.1
            r = rnd.uniform(0.025, 0.07)
            key, mat_ = rnd.random(), STONE if rnd.random() < 0.3 else RUBBLE
            if i % 3:
                z = roof(x, y) + r * 0.1
            else:
                y = (-0.30 if y < 0 else 0.27) + rnd.uniform(-0.03, 0.03)
                z = clear_height(kind, x, y) + 0.15 + r * 0.3
                r = min(r, 0.045)
            rock(m, (x, y, z), r, key, mat=mat_, sub=2 if earth > 0.6 else 1)
        # ---- earth slumped in along the low right side
        for _ in range(55):
            y = rnd.uniform(-1.0, 1.0) * (reach + 0.35)
            x = rnd.uniform(0.55, 0.8) if kind == 'Crouch' else rnd.uniform(0.54, 0.74)
            heap_h = max(0.0, (x - 0.5) / 0.3) * (0.36 if kind == 'Crouch' else 0.22) * max(0.2, 1 - (y / (reach + 0.4)) ** 2)
            r = rnd.uniform(0.04, 0.1)
            key, mat_ = rnd.random(), STONE if rnd.random() < 0.3 else RUBBLE
            rock(m, (x, y, rnd.uniform(0.0, 1.0) * heap_h), r, key, mat=mat_, sub=2 if earth > 0.6 else 1)
        plank((0.66, -1.0, 0.02), (0.74, -0.52, 0.62), 0.16, 0.03, rnd.random(), (0, 0.12))
        plank((-0.76, -0.98, 0.03), (-0.72, -0.72, 0.26), 0.13, 0.03, rnd.random(), (0.07, 0.1))
    else:
        for sg in (-1, 1):
            y0 = sg * 0.72
            log((-0.78, y0, 1.35 + 0.1 * sg), (-0.02, sg * 1.18, 0.55), 0.15, 0.14, rnd.random(), (0, 0.2),
                big_split=(math.pi / 2, 0.25, 0.8, 0.02, 0.045))
            log((0.76, sg * 0.55, 1.60), (0.18, sg * 1.02, 0.92), 0.14, 0.145, rnd.random(), (0, 0.18))
            log((-0.68, sg * 1.2, -0.04), (-0.66, sg * 1.02, 0.72), 0.125, 0.13, rnd.random(), (0, 0.15))
            plank((0.60, sg * 1.5, 0.05), (-0.15, sg * 1.12, 0.62), 0.15, 0.032, rnd.random(), (0.11, 0.08))
            plank((0.30, sg * 0.52, 1.95), (0.55, sg * 1.30, 0.45), 0.17, 0.03, rnd.random(), (0.07, 0.13))
            log((-0.5, sg * 0.7, 0.9), (0.35, sg * 1.35, 0.3), 0.08, 0.085, rnd.random(), (0.09, 0.14))
    litter(m, {'Crouch': 400, 'Prone': 500, 'Blocked': 600}[kind], 30, x_range=(0.45, 0.72), y_range=(-1.5, -0.8), res=res)
    litter(m, {'Crouch': 401, 'Prone': 501, 'Blocked': 601}[kind], 30, x_range=(0.45, 0.72), y_range=(0.8, 1.5), res=res)
    if kind == 'Blocked':
        loose = (((0.35, -0.9, 0.35), (0.52, -1.08, 0.22)), ((-0.2, 1.0, 0.7), (-0.05, 1.15, 0.52)))
    else:                 # loose iron: lying on the floor beside the way through
        loose = (((0.55, -0.86, -0.008), (0.69, -1.04, -0.008)), ((-0.70, 0.86, -0.008), (-0.58, 1.02, -0.008)))
    for p0, p1 in loose:
        if kind == 'Blocked':
            dog(m, p0, p1, (0, -1 if p0[1] < 0 else 1, 0.3), bedded=False)
        else:                      # flat on its side
            along = Vector(p1) - Vector(p0)
            dog(m, p0, p1, (along.y, -along.x, 0), bedded=False)

    # ---- colliders: simple convex blocks
    def block(xa, xb, za, zb, ya):
        m.hulls.append(('dirt', [Vector((x, y, z)) for x in (xa, xb) for y in (-ya, ya) for z in (za, zb)]))

    def wedge(xa, xb, ya, yb, zb, sg):
        m.hulls.append(('dirt', [Vector((x, sg * y, z)) for x in (xa, xb) for y, z in ((ya, -0.1), (yb, -0.1), (ya, zb))]))

    if kind in BROKEN:
        L = reach + 0.12
        cuts = [x for x, z in spec['line']]
        for xa, xb in zip(cuts, cuts[1:]):                  # the sloping roof, one slab per bend of the line
            for ya, yb in ((-L, 0.0), (0.0, L)):
                m.hulls.append(('dirt', [Vector((x, y, z)) for x in (xa, xb) for y in (ya, yb) for z in (clear_height(kind, x, y), 2.7)]))
        block(-1.15, lo_, -0.12, 2.7, L)
        block(hi_, 1.15, -0.12, 2.7, L)
        # the slump on the right
        h = 0.34 if kind == 'Crouch' else 0.2
        m.hulls.append(('dirt', [Vector((x, y, z)) for y in (-L, L) for x, z in ((0.55, -0.1), (0.85, -0.1), (0.85, h))]))
    else:
        block(-1.15, 1.15, -0.12, 2.7, 0.42)
        for sg in (-1, 1):
            wedge(-1.15, 1.15, 0.40, 1.35, 1.25, sg)
    return m


def clamp(t, lo=0.0, hi=1.0):
    return min(hi, max(lo, t))


# ---------------------------------------------------------------------------------------------------------------------
# Wiring

CABLE_X, CABLE_Z = 0.725, 1.68         # 3 cm off the inner face of the right post, at the knee
CABLE_SAG = 0.09
LAMP_AT = Vector((0.40, 0.0, CAP_UNDER))   # the lamp's origin (its hook) in frame space


def insulator(m, p, inward, reach=0.095):
    """Iron spike (reaching `reach` behind the cable, into timber or earth) with a collar the cable lies on"""
    p, inward = Vector(p), Vector(inward).normalized()
    turned(m, p, inward, [(-reach, 0.004), (-reach + 0.018, 0.0066), (-0.012, 0.0068)], circle(8), IRON)
    turned(m, p, inward, [(-0.021, 0.016), (-0.0195, 0.0205), (-0.012, 0.022), (-0.007, 0.0205), (-0.004, 0.0165),
                          (-0.001, 0.0165), (0.0015, 0.0135), (0.0025, 0.007)], circle(16), IRON)


def wire_model(path, sags=CABLE_SAG, offset=CABLE_X, z=CABLE_Z, clip_every=None, bvh=None, pins=()):
    """path: [(point, tangent)] along the tunnel floor centre (the kit's path format). The cable runs offset to the right,
    pinned at both ends (that's where the next piece's cable starts) and optionally in between"""
    m = Mesh()
    offsets = offset if isinstance(offset, (list, tuple)) else [offset] * len(path)       # one per sample: necks pull the cable in
    pts = [p + Vector((t.y, -t.x, 0)) * o for (p, t), o in zip(path, offsets)]
    dist = [0.0]
    for a, b in zip(pts, pts[1:]):
        dist.append(dist[-1] + (b - a).length)
    total = dist[-1]
    spans = max(1, round(total / clip_every)) if clip_every else 1
    # where the cable is held: both ends, every clip_every, and the given distances (the frame stations)
    held = sorted(set([total * s / spans for s in range(spans + 1)] + [d for d in pins if 0 < d < total]))

    def at(d):
        for i in range(len(pts) - 1):
            if dist[i + 1] >= d:
                f = (d - dist[i]) / max(1e-6, dist[i + 1] - dist[i])
                t = path[i][1].lerp(path[i + 1][1], f).normalized()
                return pts[i].lerp(pts[i + 1], f), t
        return pts[-1], path[-1][1]

    n = max(12, int(total / 0.1))
    for strand, (dz, dx, rad, sag_k) in enumerate(((0.0, 0.0, 0.007, 1.0), (-0.012, 0.012, 0.0045, 1.35))):
        line = []
        for d in sorted(set([total * i / n for i in range(n + 1)] + held)):
            p, t = at(d)
            a_ = max(h for h in held if h <= d)
            b_ = min([h for h in held if h > d] or [a_])
            u = (d - a_) / (b_ - a_) if b_ > a_ else 0.0
            sag = sags * sag_k * 4 * u * (1 - u) * min(1.0, (b_ - a_) / 2.0)
            left = Vector((-t.y, t.x, 0))
            free = min(1.0, 8 * u * (1 - u))                      # no kinks where it's held
            kink = Z * (0.007 * free * noise.noise(Vector((d * 6.0, strand * 5.0, 0)))) + left * (0.006 * free * noise.noise(Vector((d * 5.0, strand * 5.0, 7))))
            line.append(p + left * (dx * 4 * u * (1 - u)) + Z * (z + dz * 4 * u * (1 - u) - sag) + kink)
        tube(m, line, rad, 8, CABLE, caps=True)
        for i in range(3 + strand * 4, len(line) - 3, 11):          # taped splices
            sleeve(m, line[i], line[i + 1], rad, rad * 1.75, 10)
    for s, d in enumerate(held[:-1]):           # a clip wherever it's held (the far end's belongs to the next piece)
        p, t = at(d)
        at_ = p + Z * (z - 0.004)
        inward = Vector((-t.y, t.x, 0))
        reach = 0.095
        if s and bvh:                # a clip between two joints has no post: its spike goes on into the wall
            hit = bvh.ray_cast(at_, -inward, 1.0)[0]
            if hit:
                reach = (hit - at_).length + 0.04
        insulator(m, at_, inward, reach)
    return m


def drop_wire(m, with_hull=False):
    """The lamp's feed: from its hook along the underside of the cap and down the raking timber to a tap clamp on the main
    cable. Lamp space (origin: the hook); the points are frame space"""
    run = [(0.40, 0.0, CAP_UNDER - 0.006), (0.45, 0.0, CAP_UNDER - 0.019), (0.492, 0.0, CAP_UNDER - 0.018), (0.550, 0.0, 2.028),
           (0.597, 0.0, 1.93), (0.630, 0.0, 1.862), (0.676, 0.0, 1.77), (CABLE_X, 0.0, CABLE_Z)]
    pts = [Vector(p) - LAMP_AT for p in run]
    tube(m, pts, 0.006, 8, CABLE)
    # staples holding it to the timber
    for p, out in (((0.492, 0.0, CAP_UNDER - 0.018), (0, 0, 1)), ((0.630, 0.0, 1.862), (0.90, 0, 0.44))):
        c, o = Vector(p) - LAMP_AT, Vector(out).normalized()
        tube(m, fillet([c + Y * 0.012 + o * 0.02, c + Y * 0.008 - o * 0.007, c - Y * 0.008 - o * 0.007, c - Y * 0.012 + o * 0.02], 0.006, 3), 0.0022, 8, IRON)
    # the tap: a taped splice and clamp round the main cable (which runs along Y)
    t = Vector((CABLE_X, 0.0, CABLE_Z)) - LAMP_AT
    sleeve(m, t - Y * 0.036, t + Y * 0.036, 0.0075, 0.0125, 12)
    for dy in (-0.022, 0.022):
        turned(m, t + Y * dy, Y, [(-0.0058, 0.0126), (-0.0045, 0.0146), (0.0045, 0.0146), (0.0058, 0.0126)], circle(16), IRON)


def lamp_model(broken=False):
    """Caged bulb on a short drop with its feed wire. Origin: the hook under the cap; the bulb hangs 0.14 m below.
    broken: the bulb is gone (jagged neck left) and the cage is bent"""
    m = Mesh()
    rnd = random.Random(4)
    tube(m, [(0, 0, 0.002), (0, 0, -0.045)], 0.0055, 8, CABLE)
    turned(m, (0, 0, 0), Z, [(-0.008, 0.012), (-0.0065, 0.0172), (-0.001, 0.019), (0.0045, 0.0182), (0.0085, 0.0145), (0.012, 0.0085)], circle(24), IRON)
    turned(m, (0, 0, 0), -Z, [(0.039, 0.0165), (0.0415, 0.023), (0.045, 0.0245), (0.057, 0.0245), (0.059, 0.022), (0.063, 0.022),
                             (0.065, 0.0245), (0.083, 0.0245), (0.086, 0.0262), (0.0915, 0.0262), (0.0935, 0.0235)], circle(28), IRON)

    def bent(p):
        p = Vector(p)
        if not broken:
            return p
        d = min(1.0, max(0.0, (-0.09 - p.z) / 0.09))
        return p + Vector((0.034 * d * d, -0.018 * d * d, 0.022 * d * d))

    if not broken:
        verts, faces = ico(4)
        ids = []
        for v in verts:
            r = 0.032 if v.z < 0.2 else 0.032 * max(0.45, 1 - (v.z - 0.2) * 0.8)
            ids.append(m.add_v((v.x * r, v.y * r, v.z * 0.04 - 0.125)))
        for f in faces:
            m.face([ids[i] for i in f], [(0.5, 0.5)] * 3, GLASS, True)
    else:                          # shards left round the neck, both sides modelled
        n = 14
        top = [Vector((0.016 * math.cos(math.tau * i / n), 0.016 * math.sin(math.tau * i / n), -0.09)) for i in range(n)]
        low = []
        for i in range(n):
            a = math.tau * i / n
            drop = rnd.uniform(0.004, 0.014) if i % 3 else rnd.uniform(0.02, 0.038)
            rad = 0.017 + drop * 0.4
            low.append(Vector((rad * math.cos(a), rad * math.sin(a), -0.09 - drop)))
        for inner, flip in ((1.0, False), (0.93, True)):
            ids_t = [m.add_v((p.x * inner, p.y * inner, p.z)) for p in top]
            ids_l = [m.add_v((p.x * inner, p.y * inner, p.z)) for p in low]
            for i in range(n):
                j = (i + 1) % n
                q = [ids_t[i], ids_l[i], ids_l[j], ids_t[j]]
                if flip:
                    q.reverse()
                m.face(q, [(0.5, 0.5)] * 4, GLASSOFF, False)
        tube(m, [(0.0, 0.0, -0.09), (0.003, 0.002, -0.112), (-0.004, 0.001, -0.121)], 0.0012, 5, IRON, caps=True)
    for k in range(6):
        a = math.tau * k / 6
        c, s_ = math.cos(a), math.sin(a)
        wire = [bent((r * c, r * s_, z)) for r, z in ((0.027, -0.082), (0.044, -0.098), (0.053, -0.115), (0.056, -0.130), (0.052, -0.147),
                                                        (0.043, -0.161), (0.030, -0.173), (0.016, -0.180), (0.004, -0.182))]
        if broken and k == 2:      # one bar snapped
            tube(m, wire[:4], 0.0022, 8, IRON)
            continue
        tube(m, wire, 0.0022, 8, IRON)
    turned(m, bent((0, 0, -0.182)), -Z, [(-0.003, 0.004), (-0.001, 0.0072), (0.0025, 0.0068), (0.0045, 0.0036)], circle(14), IRON)
    for z, r in ((-0.083, 0.028), (-0.128, 0.056)):
        tube(m, [bent((r * math.cos(math.tau * i / 32), r * math.sin(math.tau * i / 32), z)) for i in range(33)], 0.0024, 8, IRON, caps=False)
    drop_wire(m)
    # colliders: the cage (glass) and the socket (metal)
    m.hulls.append(('glass', [Vector((r * math.cos(math.tau * i / 8), r * math.sin(math.tau * i / 8), z)) for i in range(8)
                              for r, z in ((0.058, -0.10), (0.058, -0.155), (0.012, -0.183))]))
    m.hulls.append(('metal', [Vector((r * math.cos(math.tau * i / 8), r * math.sin(math.tau * i / 8), z)) for i in range(8)
                              for r, z in ((0.027, 0.01), (0.03, -0.095))]))
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Wall and floor detail, fitted to a built tunnel mesh

def detail_model(bvh, path, seed=3, n_wall=170, n_floor=260):
    """Stones half sunk in the walls and loose pebbles along the wall foot. bvh: the tunnel piece's mesh. Visual only"""
    m = Mesh()
    rnd = random.Random(seed)
    total = sum((b[0] - a[0]).length for a, b in zip(path, path[1:]))

    def at(d):
        acc = 0.0
        for a, b in zip(path, path[1:]):
            seg = (b[0] - a[0]).length
            if acc + seg >= d:
                f = (d - acc) / seg
                return a[0].lerp(b[0], f), a[1].lerp(b[1], f).normalized()
            acc += seg
        return path[-1]

    def shoot(origin, direction):
        hit = bvh.ray_cast(origin, direction, 3.0)
        return hit[0], hit[1]

    placed = 0
    while placed < n_wall:
        d = rnd.uniform(0.15, total - 0.15)
        c, t = at(d)
        right = Vector((t.y, -t.x, 0))
        ang = rnd.uniform(-0.25, math.pi + 0.25)
        direction = right * math.cos(ang) + Z * math.sin(ang)
        hit, nor = shoot(c + Z * 1.0, direction.normalized())
        if hit is None:
            continue
        big = rnd.random() < 0.12
        r = rnd.uniform(0.07, 0.12) if big else rnd.uniform(0.014, 0.05)
        inward = -direction.normalized()
        rock(m, hit - inward * (r * 0.42), r, rnd.random(), mat=STONE if rnd.random() < 0.5 else RUBBLE, squash=(1.0, 1.0, 0.6), sub=2 if big else 1)
        placed += 1
    placed = 0
    while placed < n_floor:
        d = rnd.uniform(0.1, total - 0.1)
        c, t = at(d)
        right = Vector((t.y, -t.x, 0))
        side = rnd.choice((-1, 1))
        lateral = side * (0.78 - rnd.random() ** 2.2 * 0.7)
        hit, nor = shoot(c + right * lateral + Z * 0.9, -Z)
        if hit is None:
            continue
        r = rnd.uniform(0.008, 0.045) if abs(lateral) > 0.4 else rnd.uniform(0.006, 0.018)
        rock(m, hit + Z * (r * 0.18), r, rnd.random(), mat=STONE if rnd.random() < 0.45 else RUBBLE, sub=1)
        placed += 1
    return m


# ---------------------------------------------------------------------------------------------------------------------
# To Blender objects

def blender_mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def to_object(m, name, collection, location=(0, 0, 0)):
    used = sorted(set(m.m))
    me = bpy.data.meshes.new(name)
    me.from_pydata(m.v, [], m.f)
    if m.strips and not m.atlas:
        apply_layout(m, pack(m))
    for i in used:
        me.materials.append(blender_mat('TT_Sup_%s_%s' % (m.key, MATS[i]) if i in (WOOD_A, WOOD_B) else MATS[i]))
    uv = me.uv_layers.new(name='UVMap')
    li = 0
    for pi, poly in enumerate(me.polygons):
        poly.material_index = used.index(m.m[pi])
        poly.use_smooth = m.s[pi]
        for j in range(poly.loop_total):
            uv.data[poly.loop_start + j].uv = m.uv[pi][j]
    if any(n is not None for n in m.n):                # (0, 0, 0) leaves a corner to Blender
        loops = []
        for pi, poly in enumerate(me.polygons):
            loops += m.n[pi] if m.n[pi] else [(0.0, 0.0, 0.0)] * poly.loop_total
        me.normals_split_custom_set(loops)
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    collection.objects.link(ob)
    return ob


def collider_objects(m, name, collection):
    """UCX_ convex hulls; returns [(object, kind)]"""
    out = []
    for i, (kind, pts) in enumerate(m.hulls):
        bm = bmesh.new()
        verts = [bm.verts.new(p) for p in pts]
        res = bmesh.ops.convex_hull(bm, input=verts)
        junk = [g for g in res.get('geom_interior', []) + res.get('geom_unused', []) if isinstance(g, bmesh.types.BMVert) and g.is_valid]
        if junk:
            bmesh.ops.delete(bm, geom=junk, context='VERTS')
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        nm = 'UCX_%s_%02d' % (name, i + 1)
        me = bpy.data.meshes.new(nm)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(blender_mat('TT_Sup_Col_' + kind))
        ob = bpy.data.objects.new(nm, me)
        collection.objects.link(ob)
        out.append((ob, kind))
    return out


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ts_wood.py'), encoding='utf-8').read())
