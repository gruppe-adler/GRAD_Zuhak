"""Rock crawl pieces (TT_P_*_Rock, TT_Trans_*_P_Rock): why one has to lie down here. The diggers met a bed of hard rock,
picked at it and went underneath. The earth shell, its joints and openings are the standard kit piece (built by the kit's own
code); inside it hang a broken rock bed, blocks in the walls and the spoil on the floor.

  blender --factory-startup -b --python rock_build.py            builds every piece into staging/ (FBX, masks, manifest.json)
  CL_ONLY=Straight_4 ...                                          only names containing one of these

Movement: no rock vertex may enter the crawl space (half width KEEP_HW, height KEEP_H; towards a standing opening the height
follows the ceiling), see Piece shape in `keep()`.
"""
import bpy, bmesh, math, os, json, random, hashlib
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
_name, __name__ = globals().get('__name__'), 'tt_lib'
CL_NORUN = True
exec(open(os.path.join(ADDON, "Docs", "blender", "tunnelkit_build_asym.py"), encoding="utf-8").read(), globals())
__name__ = _name
HERE = os.path.join(ADDON, 'Docs', 'blender', 'tunnel_rock')
STAGE = os.path.join(HERE, 'staging')
ONLY = [s for s in os.environ.get('CL_ONLY', '').split(',') if s]

LOD_RES = (1.0, 0.5, 0.25)
COL_RES = 0.28
GRID = 0.016                 # m between the rock bed's vertices at full detail
KEEP_HW, KEEP_H = 0.50, 0.70
MASK_PX = 1024
PAD = 0.012
# the join of rock and earth
BANK_R, BANK_H = 0.2, 0.072      # earth within this reach of rock is banked up over it by this much
BANK_EDGE = (0.034, 0.065, 0.2)  # the earth is refined there to this edge length, per level of detail
DUST_REACH = 0.19                 # the rock takes on the earth's texture within this distance of it

PIECES = {   # name: (base piece, kind)
    'TT_P_Straight_2_Rock': ('TT_P_Straight_2', lambda: build_straight(2, 'P')),
    'TT_P_Straight_4_Rock': ('TT_P_Straight_4', lambda: build_straight(4, 'P')),
    'TT_P_Turn90_Rock': ('TT_P_Turn90', lambda: build_turn('P')),
    'TT_P_Dogleg_L_Rock': ('TT_P_Dogleg_L', lambda: build_dogleg('L', 'P')),
    'TT_P_Dogleg_R_Rock': ('TT_P_Dogleg_R', lambda: build_dogleg('R', 'P')),
    'TT_Trans_S_P_Rock': ('TT_Trans_S_P', lambda: build_trans('S', 'P')),
    'TT_Trans_C_P_Rock': ('TT_Trans_C_P', lambda: build_trans('C', 'P')),
}
# transitions: where the rock bed's front face stands, and where it goes back into the ceiling
TRANS_LIP = {'TT_Trans_S_P_Rock': (0.85, 2.58), 'TT_Trans_C_P_Rock': (1.05, 2.58)}


def hash01(*k):
    return int(hashlib.md5(repr(k).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


# ---------------------------------------------------------------------------------------------------------------------
# The shell, measured

class Shell:
    """Centre line of the piece and where its ceiling and walls are, every 5 cm"""

    def __init__(self, path, me):
        self.path = path
        self.d = arc_lengths(path)
        self.L = self.d[-1]
        earth = [list(p.vertices) for p in me.polygons if p.material_index == 0]
        tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], earth)
        self.tree = tree
        self.n = max(2, int(self.L / 0.05))
        raw = []
        for i in range(self.n + 1):
            s = min(max(self.L * i / self.n, 0.02), self.L - 0.02)
            pos, right, _ = self.at(s)
            eye = pos + Z * 0.4
            row = []
            for way in (Z, right, -right, -Z):
                hit = tree.ray_cast(eye, way, 4.0)
                row.append(hit[3] if hit[0] is not None else 0.6)
            raw.append((row[0] + 0.4, row[1], row[2], 0.4 - row[3]))
        k = 3
        self.data = [tuple(sum(raw[j][c] for j in range(max(0, i - k), min(self.n, i + k) + 1)) /
                           (min(self.n, i + k) - max(0, i - k) + 1) for c in range(4)) for i in range(self.n + 1)]

    def at(self, s):
        d = self.d
        s = min(max(s, 0.0), self.L)
        i = 1
        while i < len(d) - 1 and d[i] < s:
            i += 1
        k = (s - d[i - 1]) / max(d[i] - d[i - 1], 1e-9)
        pos = self.path[i - 1][0].lerp(self.path[i][0], k)
        tan = self.path[i - 1][1].lerp(self.path[i][1], k)
        tan = Vector((tan.x, tan.y, 0)).normalized()
        return pos, tan.cross(Z).normalized(), tan

    def dims(self, s):
        """ceiling height, wall to the right, wall to the left, floor height"""
        t = min(max(s / self.L, 0.0), 1.0) * self.n
        i = min(int(t), self.n - 1)
        k = t - i
        return tuple(self.data[i][c] * (1 - k) + self.data[i + 1][c] * k for c in range(4))

    def wall(self, s, z, side):
        """distance from the centre line to the earth at height z, side +1 right / -1 left"""
        pos, right, _ = self.at(s)
        hit = self.tree.ray_cast(pos + Z * z, right * side, 4.0)
        return hit[3] if hit[0] is not None else self.dims(s)[1 if side > 0 else 2]

    def world(self, s, x, z):
        pos, right, _ = self.at(s)
        return pos + right * x + Z * z

    def keep(self, s):
        """half width and height of the space no rock may enter"""
        H = self.dims(s)[0]
        return KEEP_HW, max(KEEP_H, H - 0.30 - 0.15 * clamp01((1.35 - H) / 0.2))


# ---------------------------------------------------------------------------------------------------------------------
# Broken rock

CELL = Vector((0.26, 0.26, 0.13))        # joints and beds: blocks are wider than they are high


def facets(p):
    """(displacement, how close to a joint 0..1, this block is freshly broken) of broken, bedded rock at p"""
    q = Vector((p.x / CELL.x, p.y / CELL.y, (p.z + 0.18 * p.x + 0.07 * p.y) / CELL.z))        # the beds dip
    base = (math.floor(q.x), math.floor(q.y), math.floor(q.z))
    best = [(9.0, None), (9.0, None)]
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = (base[0] + dx, base[1] + dy, base[2] + dz)
                r = CELLS.get(c)
                if r is None:
                    rnd = random.Random(c[0] * 73856093 ^ c[1] * 19349663 ^ c[2] * 83492791)
                    r = CELLS[c] = (Vector((c[0] + rnd.random(), c[1] + rnd.random(), c[2] + rnd.random())), rnd.uniform(-1, 1),
                                    Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))), rnd.random() < 0.14)
                d = (q - r[0]).length
                if d < best[0][0]:
                    best = [(d, r), best[0]]
                elif d < best[1][0]:
                    best[1] = (d, r)
    (d1, a), (d2, b) = best
    value = lambda r: 0.048 * r[1] + 0.032 * r[2].dot(q - r[0])
    edge = d2 - d1
    w = smooth(clamp01(edge / 0.13))
    out = value(a) * w + 0.5 * (value(a) + value(b)) * (1 - w)
    joint = math.exp(-(edge / 0.06) ** 2)
    return out - 0.018 * joint, joint, a[3]


CELLS = {}


class Picks:
    """Strokes of a pick: short parallel grooves in clusters, where the diggers worked at the rock"""

    def __init__(self):
        self.strokes = []
        self.bins = {}

    def cluster(self, centre, along, across, rnd):
        for i in range(rnd.randint(5, 11)):
            c = centre + across * ((i - 4) * rnd.uniform(0.022, 0.04)) + along * rnd.uniform(-0.05, 0.05)
            d = (along + across * rnd.uniform(-0.25, 0.25)).normalized()
            self.add(c, d, rnd.uniform(0.03, 0.075), rnd.uniform(0.006, 0.011), rnd.uniform(0.008, 0.016))

    def add(self, c, d, half, width, depth):
        stroke = (c, d, half, width, depth)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    self.bins.setdefault((int(c.x / 0.1) + dx, int(c.y / 0.1) + dy, int(c.z / 0.1) + dz), []).append(stroke)

    def at(self, p):
        """(depth of the grooves at p, how fresh the stone is there 0..1)"""
        depth = fresh = 0.0
        for c, d, half, width, deep in self.bins.get((int(p.x / 0.1), int(p.y / 0.1), int(p.z / 0.1)), ()):
            rel = p - c
            a = rel.dot(d)
            if abs(a) >= half:
                continue
            perp = (rel - d * a).length
            if perp > 3 * width:
                continue
            fall = 1 - (a / half) ** 4
            depth = max(depth, deep * math.exp(-(perp / width) ** 2) * fall)
            fresh = max(fresh, math.exp(-(perp / (1.5 * width)) ** 2) * fall)
        return depth, fresh


def fine(p):
    return 0.011 * noise.noise(p * 9.0) + 0.0045 * noise.noise(p * 29.0 + Vector((3.1, 1.2, 7.7)))


# ---------------------------------------------------------------------------------------------------------------------
# Mesh of rock with strips for the mask atlas

class RockMesh:
    def __init__(self):
        self.v, self.f, self.uv, self.mk, self.strips = [], [], [], [], {}
        self.group, self.groups = 0, []        # 0 the bed, 1 blocks and stones: one material slot each (< 65k)

    def strip(self, key, w, h):
        self.strips[key] = (w + 2 * PAD, h + 2 * PAD)

    def grid(self, key, pts, uvs, mk, flip):
        """pts[i][j] world points, uvs[i][j] metres in the strip, mk[i][j] (r, g, b)"""
        base = len(self.v)
        ni, nj = len(pts), len(pts[0])
        for row in pts:
            self.v += row
        for i in range(ni - 1):
            for j in range(nj - 1):
                corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if flip:
                    corners.reverse()
                self.f.append([base + a * nj + b for a, b in corners])
                self.uv.append((key, [(uvs[a][b][0] + PAD, uvs[a][b][1] + PAD) for a, b in corners]))
                self.mk.append([mk[a][b] for a, b in corners])
                self.groups.append(self.group)

    def tri(self, key, pts, uvs, mk):
        base = len(self.v)
        self.v += pts
        self.f.append([base, base + 1, base + 2])
        self.uv.append((key, uvs))
        self.mk.append(mk)
        self.groups.append(self.group)


def rock_mask(p, joint, fresh_block, fresh, steep, up, side_near, shell_floor):
    """R: beds (steep broken faces), G: earth and dust, B: freshly picked or broken, pale"""
    bed = clamp01(steep * 1.7 - 0.35 + 0.5 * noise.noise(p * 3.1))
    dust = max(0.8 * joint, clamp01(up * 1.6 - 0.4), clamp01(side_near), clamp01(1 - (p.z - shell_floor) / 0.18),
               clamp01(noise.noise(p * 4.2 + Vector((11.0, 3.0, 5.0))) * 2.2 - 0.55))
    pale = max(fresh, 0.55 if fresh_block else 0.0)
    return (bed * (1 - pale), dust * (1 - 0.7 * fresh), pale)


# ---------------------------------------------------------------------------------------------------------------------
# The rock bed

def bed_shape(name, shell):
    """height(s, x) of the rock bed's underside before it is broken up, and its extent along the piece"""
    L = shell.L
    rnd = random.Random(int(hash01(name) * 1e9))
    skew0, skew1 = rnd.uniform(0.12, 0.3) * rnd.choice((-1, 1)), rnd.uniform(0.12, 0.3) * rnd.choice((-1, 1))
    tilt = rnd.uniform(0.04, 0.09) * rnd.choice((-1, 1))
    step_at = L * rnd.uniform(0.45, 0.6)
    if name in TRANS_LIP:
        s0, s1 = TRANS_LIP[name]
        lead, trail = 0.07, 0.22                 # a standing face towards the walker, a ramp back into the roof
        skew1 *= 0.3
    else:
        s0, s1 = 0.5, L - 0.5
        lead = trail = 0.14

    def height(s, x):
        H = shell.dims(s)[0]
        e = smooth(clamp01((s - s0 - skew0 * x) / lead)) * smooth(clamp01((s1 - s - skew1 * x) / trail))
        hang = max(KEEP_H + 0.085, shell.keep(s)[1] + 0.07 if name in TRANS_LIP else H - 0.5)
        hang = min(hang, H - 0.12)
        z = hang + tilt * x + 0.035 * noise.noise(Vector((s * 1.7, x * 2.3, 4.0)))
        if L > 2.5 and name not in TRANS_LIP:      # a bed breaks off: the roof steps up for the second half
            z += 0.085 * smooth(clamp01((s - step_at - 0.12 * x) / 0.12))
        return (H + 0.14) * (1 - e) + z * e

    return height, s0 - 0.35, s1 + 0.35, s0, s1


def rock_bed(m, name, shell, res, picks):
    height, lo, hi, _, _ = bed_shape(name, shell)
    lo, hi = max(lo, 0.36), min(hi, shell.L - 0.36)
    step = GRID / res
    mids = [lo + (hi - lo) * i / 40 for i in range(41)]
    left = max(shell.dims(s)[2] for s in mids) + 0.2
    right_ = max(shell.dims(s)[1] for s in mids) + 0.2
    nj = max(6, int((left + right_) / step))
    fine_n = int((hi - lo) / 0.004)
    columns = []                                 # for every x: (s, surface length so far)
    for j in range(nj + 1):
        x = -left + (left + right_) * j / nj
        run, total, prev = [(lo, 0.0)], 0.0, height(lo, x)
        for i in range(1, fine_n + 1):
            s_ = lo + (hi - lo) * i / fine_n
            z = height(s_, x)
            total += math.hypot((hi - lo) / fine_n, z - prev)
            prev = z
            run.append((s_, total))
        columns.append((x, run, total))
    longest = max(c[2] for c in columns)
    ni = max(8, int(longest / step))
    along = []                                   # per column: (s, length) for every row
    for x, run, total in columns:
        out, k = [], 0
        for i in range(ni + 1):
            want = total * i / ni
            while k < len(run) - 1 and run[k][1] < want:
                k += 1
            (s_a, len_a), (s_b, len_b) = run[max(k - 1, 0)], run[k]
            f = clamp01((want - len_a) / (len_b - len_a)) if len_b > len_a else 1.0
            out.append((s_a + (s_b - s_a) * f, want))
        along.append(out)
    pts, uvs, mks = [], [], []
    for i in range(ni + 1):
        row, urow, mrow = [], [], []
        for j in range(nj + 1):
            x = columns[j][0]
            s, length = along[j][i]
            H, wr, wl, floor = shell.dims(s)
            hw, kh = shell.keep(s)
            z = height(s, x)
            # normal into the void, in (s, x, z)
            ds = (height(s + 0.012, x) - height(s - 0.012, x)) / 0.024
            dx = (height(s, x + 0.012) - height(s, x - 0.012)) / 0.024
            n = Vector((ds, dx, -1)).normalized()
            p = shell.world(s, x, z)
            d, joint, fresh_block = facets(p)
            deep, fresh = picks.at(p)
            steep = math.hypot(n.x, n.y)
            d += 0.045 * steep * noise.noise(Vector((x * 1.9, z * 13.0, 2.0)))        # the beds stand out of the broken face
            hidden = clamp01((z - H) / 0.1)                  # up in the roof: leave it smooth
            amount = (d + fine(p)) * (1 - hidden) - deep
            s2, x2, z2 = s + n.x * amount, x + n.y * amount, z + n.z * amount
            floor_of_rock = kh - 0.5 * clamp01((abs(x2) - hw) / 0.2)
            if z2 < floor_of_rock:
                z2 = floor_of_rock + 0.006 * (1 + noise.noise(p * 21.0))
            row.append(shell.world(s2, x2, z2))
            urow.append((x + left, length))
            side = max((x - (wr - 0.1)) / 0.12, (-x - (wl - 0.1)) / 0.12)
            mrow.append(rock_mask(p, joint, fresh_block, fresh, steep, 0.0, side, floor))
        pts.append(row)
        uvs.append(urow)
        mks.append(mrow)
    m.strip('bed', left + right_, longest)
    m.grid('bed', pts, uvs, mks, flip=False)      # (along, right, up) is left-handed: this winding faces down into the void


# ---------------------------------------------------------------------------------------------------------------------
# Blocks in the walls

def block(m, key, shell, s, x, z, half, yaw, roll, side, res, picks):
    """A broken block: a closed box with rounded edges, broken up like the bed. half = (along, across, up); side: which wall
    holds it"""
    rot = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(roll, 3, 'X')
    scale = min(1.0, min(half) / 0.1)
    P = 5.0
    cut = random.Random(int(hash01(key, half) * 1e9))
    planes = []
    for _ in range(11):                          # broken faces: what sticks out past a plane is pressed back onto it
        n = Vector((cut.uniform(-1, 1), cut.uniform(-1, 1), cut.uniform(-1, 1))).normalized()
        reach = math.sqrt((n.x * half[0]) ** 2 + (n.y * half[1]) ** 2 + (n.z * half[2]) ** 2)
        planes.append((n, reach * cut.uniform(0.62, 0.9)))
    for axis in (0, 1, 2):
        for sign in (-1, 1):
            a, b = [k for k in (0, 1, 2) if k != axis]
            na = max(3, int(2 * half[a] / (GRID * 1.25 / res)))
            nb = max(3, int(2 * half[b] / (GRID * 1.25 / res)))
            pts, uvs, mks = [], [], []
            for i in range(na + 1):
                row, urow, mrow = [], [], []
                for j in range(nb + 1):
                    c = [0.0, 0.0, 0.0]
                    c[axis], c[a], c[b] = sign, 2 * i / na - 1, 2 * j / nb - 1
                    norm = (abs(c[0]) ** P + abs(c[1]) ** P + abs(c[2]) ** P) ** (1 / P)
                    q = [v / norm for v in c]
                    local = Vector((q[0] * half[0], q[1] * half[1], q[2] * half[2]))      # (along, across, up)
                    g = Vector((math.copysign(abs(q[0]) ** (P - 1) / half[0], q[0]), math.copysign(abs(q[1]) ** (P - 1) / half[1], q[1]),
                                math.copysign(abs(q[2]) ** (P - 1) / half[2], q[2]))).normalized()
                    # everything moves along the ray from the block's centre: a surface built so cannot fold through itself
                    for pn, pd in planes:
                        out = local.dot(pn)
                        if out > pd:
                            local *= pd / out
                            g = pn
                    local, g = rot @ local, rot @ g
                    s1, x1, z1 = s + local.x, x + local.y, z + local.z
                    p = shell.world(s1, x1, z1)
                    d, joint, fresh_block = facets(p * 1.35 + Vector((7.3, 2.1, 5.9)))
                    deep, fresh = picks.at(p)
                    amount = (d * 0.75 + fine(p)) * scale - deep
                    k = max(0.55, 1 + amount / max(local.length, 1e-6))
                    s2, x2, z2 = s + local.x * k, x + local.y * k, z + local.z * k
                    s2 = min(max(s2, 0.36), shell.L - 0.36)
                    hw, kh = shell.keep(s2)
                    least = hw - 0.5 * clamp01((z2 - kh) / 0.2)          # fades out above the protected height
                    if least > 0 and x2 * side < least:
                        x2 = side * (least + 0.006 * (1 + noise.noise(p * 21.0)))
                    row.append(shell.world(s2, x2, z2))
                    urow.append((i / na * 2 * half[a], j / nb * 2 * half[b]))
                    mrow.append(rock_mask(p, joint, fresh_block, fresh, 0.55 * math.hypot(g.x, g.y), max(g.z, 0.0), 0.0, shell.dims(s1)[3]))
                pts.append(row)
                uvs.append(urow)
                mks.append(mrow)
            name = '%s_%d%+d' % (key, axis, sign)
            m.strip(name, 2 * half[a], 2 * half[b])
            # outward winding: the (a, b) grid turns the other way on every second face, and shell.world() mirrors
            # (along, right, up), which turns all of them over once more
            flip = (sign > 0) != (axis == 1)
            m.grid(name, pts, uvs, mks, flip=flip)


def wall_blocks(m, name, shell, res, picks):
    rnd = random.Random(int(hash01(name, 'blocks') * 1e9))
    _, _, _, s0, s1 = bed_shape(name, shell)
    spots = []
    # jambs where the bed's faces stand: what the diggers had to squeeze between
    for end, s in (('a', s0 + 0.04), ('b', s1 - 0.04)):
        if name in TRANS_LIP and end == 'b':
            continue
        for side in (-1, 1):
            H = shell.dims(s)[0]
            tall = max(0.3, min(H - 0.3, 1.5) * 0.5)
            spots.append(('jamb%s%+d' % (end, side), s, side, tall * rnd.uniform(0.7, 1.1),
                          (rnd.uniform(0.13, 0.2), rnd.uniform(0.15, 0.2), tall * rnd.uniform(0.9, 1.15))))
    count = int((s1 - s0) * 3.2)
    for i in range(count):
        side = 1 if i % 2 else -1
        s = s0 + (s1 - s0) * (i + rnd.random()) / count
        size = rnd.uniform(0.07, 0.17)
        spots.append(('block%02d' % i, s, side, rnd.uniform(0.04, 0.7),
                      (size * rnd.uniform(0.9, 1.7), size * rnd.uniform(0.9, 1.3), size * rnd.uniform(0.6, 1.2))))
    placed = []
    for key, s, side, z, half in spots:
        H, wr, wl, floor = shell.dims(s)
        zc = min(floor + z, H - 0.12)
        wall = min(shell.wall(s, zc - 0.4 * half[2], side), shell.wall(s, zc, side), shell.wall(s, zc + 0.4 * half[2], side))
        x = side * (wall + half[1] * rnd.uniform(0.2, 0.5))
        block(m, key, shell, s, x, zc, half, rnd.uniform(-0.3, 0.3), rnd.uniform(-0.25, 0.25), side, res, picks)
        placed.append((s, side, zc, half))
    return placed


def stone(m, c, up, size, rnd, dust, pale, keep=True):
    """A small sharp stone, flat side to the surface it lies on or sticks in (up: that surface's normal)"""
    u = up.orthogonal().normalized()
    v = up.cross(u)
    sides = rnd.randint(4, 6)
    turn = rnd.uniform(0, 6.3)
    ring = []
    for k in range(sides):
        a = turn + 2 * math.pi * k / sides + rnd.uniform(-0.35, 0.35)
        r = size * rnd.uniform(0.5, 1.7)
        ring.append(c + u * (math.cos(a) * r) + v * (math.sin(a) * r) + up * (rnd.uniform(-0.3, 0.3) * size))
    top = c + u * (rnd.uniform(-0.2, 0.2) * size) + v * (rnd.uniform(-0.2, 0.2) * size) + up * (size * rnd.uniform(0.35, 1.0))
    low = c - up * (size * 0.7)
    off = (rnd.uniform(0.02, 0.5), rnd.uniform(0.02, 0.5))
    if not keep:
        return
    for k in range(sides):
        for tri in ((ring[k], ring[(k + 1) % sides], top), (ring[(k + 1) % sides], ring[k], low)):
            e1, e2 = tri[1] - tri[0], tri[2] - tri[0]
            a = e1.normalized()
            b = e1.cross(e2).normalized().cross(a)
            uv = [(PAD + off[0] + (p - tri[0]).dot(a), PAD + off[1] + (p - tri[0]).dot(b)) for p in tri]
            m.tri('chips', list(tri), uv, [(0.0, dust, pale)] * 3)


def chips(m, name, shell, res, placed):
    """The spoil on the floor, swept into heaps at the sides, and small stones sticking in the earth round the rock"""
    rnd = random.Random(int(hash01(name, 'chips') * 1e9))
    height, _, _, s0, s1 = bed_shape(name, shell)
    m.strip('chips', 0.6, 0.6)
    keep_every = 1 if res > 0.7 else (2 if res > 0.35 else 6)
    inside = lambda s: min(max(s, 0.38), shell.L - 0.38)
    heaps = []
    for h in range(int((s1 - s0) * 2.5) + 2):
        s = (s0 + rnd.uniform(-0.15, 0.25)) if h < 2 else rnd.uniform(s0 - 0.3, s1 + 0.3)
        heaps.append((s, rnd.choice((-1, 1)), rnd.uniform(0.07, 0.2)))
    for i in range(int((s1 - s0 + 0.8) * 150)):
        hs, side, spread = rnd.choice(heaps)
        s = inside(hs + rnd.gauss(0, spread))
        floor = shell.dims(s)[3]
        x = side * (shell.wall(s, floor + 0.06, side) - abs(rnd.gauss(0, 0.13)) + 0.02)
        size = 0.006 + 0.03 * rnd.random() ** 3 * (1.6 if rnd.random() < 0.06 else 1.0)
        if abs(x) < 0.32:
            size = min(size, 0.012)
        pale = 0.5 if rnd.random() < 0.1 else 0.0
        stone(m, shell.world(s, x, floor + size * 0.2), Z, size, rnd, rnd.uniform(0.55, 1.0) * (1 - pale), pale, not i % keep_every)
    # in the walls: round every block, and along the line where the bed goes into them
    spots = []
    for s, side, z, half in placed:
        for i in range(34):
            a = rnd.uniform(0, 6.3)
            r = rnd.uniform(0.9, 1.9)
            spots.append((s + math.cos(a) * half[0] * r + rnd.gauss(0, 0.02), side, z + math.sin(a) * half[2] * r + rnd.gauss(0, 0.02)))
    for i in range(int((s1 - s0) * 90)):
        s = rnd.uniform(s0, s1)
        side = rnd.choice((-1, 1))
        H, wr, wl, _ = shell.dims(s)
        edge = height(s, side * (wr if side > 0 else wl))
        spots.append((s, side, edge - abs(rnd.gauss(0, 0.07))))
    for i, (s, side, z) in enumerate(spots):
        s = inside(s)
        H, wr, wl, floor = shell.dims(s)
        z = min(max(z, floor + 0.01), H - 0.08)
        wall = shell.wall(s, z, side)
        size = 0.006 + 0.022 * rnd.random() ** 3
        hw, kh = shell.keep(s)
        x = side * max(wall - size * 0.15, hw + size if z < kh else 0.0)
        _, right, _ = shell.at(s)
        stone(m, shell.world(s, x, z), right * -side, size, rnd, rnd.uniform(0.45, 0.95), 0.0, not i % keep_every)


def rock_model(name, shell, res, solid_only=False):
    m = RockMesh()
    picks = Picks()
    res *= min(1.0, math.sqrt(4.0 / shell.L))        # the long pieces: coarser, to stay under 65k triangles a material
    rnd = random.Random(int(hash01(name, 'picks') * 1e9))
    height, lo, hi, s0, s1 = bed_shape(name, shell)
    spots = [(s0 + 0.04, rnd.uniform(-0.45, 0.45)) for _ in range(4)]            # most work went into the face
    spots += [(rnd.uniform(s0 + 0.2, s1 - 0.2), rnd.uniform(-0.5, 0.5)) for _ in range(int((s1 - s0) * 4))]
    for s, x in spots:
        _, right, tan = shell.at(s)
        a = rnd.uniform(-0.45, 0.45)
        along = (tan * math.cos(a) + right * math.sin(a)).normalized()
        across = (right * math.cos(a) - tan * math.sin(a)).normalized()
        if abs(s - s0 - 0.04) < 0.01:              # on the standing face the strokes run down
            along = (Z * -1 + right * rnd.uniform(-0.6, 0.6)).normalized()
            across = right
        picks.cluster(shell.world(s, x, height(s, x) - 0.01), along, across, rnd)
    rock_bed(m, name, shell, res, picks)
    m.group = 1
    placed = wall_blocks(m, name, shell, res, picks)
    if not solid_only:
        chips(m, name, shell, res, placed)
    return m


# ---------------------------------------------------------------------------------------------------------------------
# Atlas, mask, Blender meshes

def pack(m):
    keys = sorted(m.strips, key=lambda k: (-m.strips[k][1], -m.strips[k][0], k))
    size = max(math.sqrt(sum(w * h for w, h in m.strips.values())) * 1.05, max(max(w, h) for w, h in m.strips.values()))
    while True:
        x = y = shelf = 0.0
        at = {}
        for k in keys:
            w, h = m.strips[k]
            if x + w > size:
                x, y, shelf = 0.0, y + shelf, 0.0
            at[k] = (x, y)
            x += w
            shelf = max(shelf, h)
        if y + shelf <= size:
            return {'size': size, 'at': at}
        size *= 1.02


def atlas_uv(layout, key, uv):
    x, y = layout['at'][key]
    return ((x + uv[0]) / layout['size'], (y + uv[1]) / layout['size'])


def value_noise(np, p, seed):
    """Smooth 3D value noise 0..1 of points p (n x 3)"""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)

    def lattice(dx, dy, dz):
        h = (i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 1440662683 + seed * 1274126177
        h = (h ^ (h >> 13)) * 1103515245
        return ((h ^ (h >> 16)) & 0xffff) / 65535.0

    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * lattice(dx, dy, dz)
    return out


def bake_mask(m, layout, path, px=MASK_PX):
    import numpy as np
    img = np.zeros((px, px, 3), np.float32)
    done = np.zeros((px, px), bool)
    where = np.zeros((px, px, 3), np.float64)
    for ids, (key, uv), mk in zip(m.f, m.uv, m.mk):
        q = np.array([atlas_uv(layout, key, u) for u in uv]) * px
        for k in range(1, len(ids) - 1):
            tri = [0, k, k + 1]
            t = q[tri]
            lo = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
            hi = np.minimum(np.ceil(t.max(0)).astype(int) + 1, px - 1)
            e1, e2 = t[1] - t[0], t[2] - t[0]
            det = e1[0] * e2[1] - e1[1] * e2[0]
            if (hi < lo).any() or abs(det) < 1e-9:
                continue
            xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            rel = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1) - t[0]
            w1 = (rel[:, 0] * e2[1] - rel[:, 1] * e2[0]) / det
            w2 = (e1[0] * rel[:, 1] - e1[1] * rel[:, 0]) / det
            w0 = 1 - w1 - w2
            reach = 1.0 / max(1.0, math.sqrt(abs(det)))
            inside = (w0 >= -reach) & (w1 >= -reach) & (w2 >= -reach)
            if not inside.any():
                continue
            w = np.clip(np.stack([w0[inside], w1[inside], w2[inside]], 1), 0, 1)
            w /= w.sum(1, keepdims=True)
            cx, cy = xs.ravel()[inside], ys.ravel()[inside]
            img[cy, cx] = w @ np.array([mk[i] for i in tri], np.float64)
            where[cy, cx] = w @ np.array([tuple(m.v[ids[i]]) for i in tri])
            done[cy, cx] = True
    pts = where[done]
    n1 = value_noise(np, pts * 38.0, 1)
    n2 = value_noise(np, pts * 11.0, 2)
    g = img[done]
    g[:, 1] = np.clip((g[:, 1] + 0.6 * (n1 - 0.5) + 0.45 * (n2 - 0.5) - 0.1) / 0.66, 0, 1)
    g[:, 2] *= 1 - 0.8 * g[:, 1]
    img[done] = g
    for _ in range(8):
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            take = ~done & np.roll(done, step, axis)
            img[take] = np.roll(img, step, axis)[take]
            done |= take
    rgba = np.ones((px, px, 4), np.float32)
    rgba[..., :3] = np.clip(img, 0, 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bi = bpy.data.images.new('rockmask', px, px, alpha=True)
    bi.pixels.foreach_set(rgba.ravel())
    bi.filepath_raw = path
    bi.file_format = 'PNG'
    bi.save()
    bpy.data.images.remove(bi)


def rock_tree(m):
    """The bed and the blocks (not the small stones) as a search tree"""
    return BVHTree.FromPolygons(m.v, [f for f, uv in zip(m.f, m.uv) if uv[0] != 'chips'])


def locator(shell):
    samples = [(shell.at(shell.L * i / 160)[0], shell.at(shell.L * i / 160)[1], shell.L * i / 160) for i in range(161)]

    def local(p):
        pos, right, s = min(samples, key=lambda q: (p.x - q[0].x) ** 2 + (p.y - q[0].y) ** 2)
        along = (p - pos).dot(Z.cross(right))
        return s + along, (p - pos).dot(right), p.z - pos.z
    return local


def bank_earth(me, tree, shell, edge):
    """Earth banked up against the rock: refined where rock is near, then pushed into the void over the rock's edges, in
    clumps, so the line where they meet is ragged. The openings are not touched and nothing enters the crawl space"""
    local = locator(shell)
    bm = bmesh.new()
    bm.from_mesh(me)
    near = {}

    def close(v):
        k = v.co.to_tuple(5)
        if k not in near:
            s = local(v.co)[0]
            near[k] = 0.36 < s < shell.L - 0.36 and tree.find_nearest(v.co, BANK_R)[0] is not None
        return near[k]

    for _ in range(7):
        long = [e for e in bm.edges if e.calc_length() > edge and any(f.material_index == 0 for f in e.link_faces)
                and (close(e.verts[0]) or close(e.verts[1]))]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.normal_update()
    lifts, ways = {}, {}
    for v in bm.verts:
        faces = [f for f in v.link_faces if f.material_index == 0]
        if not faces:
            continue
        n = Vector()
        for f in faces:
            n += f.normal * f.calc_area()
        if n.length < 1e-9:
            continue
        ways[v] = n.normalized()
        lifts[v] = 0.0
        hit = tree.find_nearest(v.co, BANK_R)
        if hit[0] is None:
            continue
        st = local(v.co)[0]
        fade = clamp01((min(st, shell.L - st) - 0.36) / 0.2)
        p = v.co
        clump = 0.7 * noise.noise(p * 9.0 + Vector((4.0, 2.0, 9.0))) + 0.5 * noise.noise(p * 21.0)
        lift = BANK_H * (1 - hit[3] / BANK_R) ** 1.8 * clamp01(0.75 + clump)
        # a slope up to the rock, not a collar over it: never much further than the rock is away
        lifts[v] = min(lift, 0.8 * hit[3] + 0.016) * fade
    for _ in range(3):
        smoothed = {}
        for v, l in lifts.items():
            around = [lifts[e.other_vert(v)] for e in v.link_edges if e.other_vert(v) in lifts]
            smoothed[v] = 0.5 * l + 0.5 * sum(around) / len(around) if around else l
        lifts = smoothed
    moves = []
    for v, lift in lifts.items():
        st = local(v.co)[0]
        if lift <= 1e-4 or not 0.36 < st < shell.L - 0.36:
            continue
        n = ways[v]
        lift += 0.005 * noise.noise(v.co * 33.0) * clamp01(lift / 0.012)
        hw, kh = shell.keep(min(max(st, 0.0), shell.L))
        floor = shell.dims(st)[3]
        for k in (1.0, 0.6, 0.3, 0.0):
            _, qx, qz = local(v.co + n * (lift * k))
            if k == 0.0 or not (abs(qx) < hw and floor + 0.04 < qz < kh):
                break
        moves.append((v, n * (lift * k)))
    for v, d in moves:
        v.co += d
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons if p.material_index == 0])


def dust_by_earth(m, etree):
    """The mask's earth layer by how near the earth is"""
    near = []
    for p in m.v:
        hit = etree.find_nearest(p, DUST_REACH)
        near.append(0.0 if hit[0] is None else clamp01(1 - (hit[3] - 0.012) / DUST_REACH) ** 0.8)
    for ids, mk in zip(m.f, m.mk):
        for j, i in enumerate(ids):
            r, g, b = mk[j]
            c = near[i]
            mk[j] = (r * (1 - c), max(g, c, 0.2), b * (1 - c))


def blend_normals(me, etree, slots, reach=0.04):
    """Where rock meets earth the rock is shaded like the earth, so no hard edge shows"""
    normals = [Vector(c.vector) for c in me.corner_normals]
    for poly in me.polygons:
        if poly.material_index not in slots:
            continue
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            hit = etree.find_nearest(co, reach)
            if hit[0] is None:
                continue
            # a face turned well away from the earth keeps its own: a shading normal far off its face renders black
            w = clamp01(1 - hit[3] / reach) * clamp01((hit[1].dot(poly.normal) - 0.1) / 0.5)
            n = normals[li].lerp(hit[1], w)
            if n.length > 1e-6:
                normals[li] = n.normalized()
    me.normals_split_custom_set(normals)


def rock_mesh(m, layout, name, group=None):
    me = bpy.data.meshes.new(name)
    pick = [i for i in range(len(m.f)) if group is None or m.groups[i] == group]
    used = sorted({v for i in pick for v in m.f[i]})
    new = {v: k for k, v in enumerate(used)}
    me.from_pydata([m.v[v] for v in used], [], [[new[v] for v in m.f[i]] for i in pick])
    uvl = me.uv_layers.new(name='UVMap')
    for poly, (key, uv) in zip(me.polygons, [m.uv[i] for i in pick]):
        for j in range(poly.loop_total):
            uvl.data[poly.loop_start + j].uv = atlas_uv(layout, key, uv[j])
    return me


def join(target, extra, material='TT_Rock'):
    """Appends a rock mesh to a kit mesh as a further material"""
    mat = bpy.data.materials.get(material) or bpy.data.materials.new(material)
    target.materials.append(mat)
    slot = len(target.materials) - 1
    extra.uv_layers[0].name = target.uv_layers[0].name      # the kit's layer, or the UVs get lost
    bm = bmesh.new()
    bm.from_mesh(extra)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0004)
    bmesh.ops.dissolve_degenerate(bm, dist=0.0004, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='SHORT_EDGE', ngon_method='BEAUTY')
    col = bm.loops.layers.color.new('Col')
    for f in bm.faces:
        f.material_index = slot
        f.smooth = True
        for l in f.loops:
            l[col] = EARTH_COL
    bm.normal_update()
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40))
    tmp = bpy.data.meshes.new('tmp_rock')
    for m_ in target.materials:
        tmp.materials.append(m_)
    bm.to_mesh(tmp)
    bm.free()
    out = bmesh.new()
    out.from_mesh(target)
    out.from_mesh(tmp)
    out.to_mesh(target)
    out.free()
    bpy.data.meshes.remove(tmp)
    return sum(1 for p in target.polygons if p.material_index == slot)


def build_piece(name, collection=None, at=Vector((0, 0, 0))):
    """Returns (objects, info). collection None: for export (LOD0..2, UTM_, memory points in the scene collection)"""
    base, make = PIECES[name]
    levels = LOD_RES if collection is None else (1.0,)
    piece = make()
    piece.name = base                       # the shell is exactly the standard piece's
    path = piece.path if hasattr(piece, 'path') else path_straight(TRANS_LEN, step=0.1)
    piece.name = name
    objs = finish(piece, at, collection)
    lod, utm = objs[0], objs[1]
    shell_me = lod.data.copy()
    shell = Shell(path, shell_me)
    coll = collection or bpy.context.scene.collection
    layout, tris, rock_tris, earth_tris = None, [], [], []
    lods = [lod]
    for i, res in enumerate(levels):
        m = rock_model(name, shell, res)
        if i:
            ob = bpy.data.objects.new('%s_LOD%d' % (name, i), shell_me.copy())
            ob.data.name = ob.name
            coll.objects.link(ob)
            ob.location = at
            lods.append(ob)
        me = lods[i].data
        plain, edge = me.copy(), BANK_EDGE[i]
        while True:                              # the long pieces: the earth by the rock coarser, until it fits one slot
            etree = bank_earth(me, rock_tree(m), shell, edge)
            count = sum(1 for p in me.polygons if p.material_index == 0)
            if count < 64000 or edge > 3 * BANK_EDGE[i]:
                break
            edge *= 1.2
            bm = bmesh.new()
            bm.from_mesh(plain)
            bm.to_mesh(me)
            bm.free()
        bpy.data.meshes.remove(plain)
        earth_tris.append(count)
        dust_by_earth(m, etree)
        if layout is None:
            layout = pack(m)
            bake_mask(m, layout, os.path.join(STAGE, 'masks', name + '_MASK.png'))
        counts = []
        for group, material in ((0, 'TT_Rock'), (1, 'TT_Rock2')):
            extra = rock_mesh(m, layout, 'rock', group)
            counts.append(join(me, extra, material))
            bpy.data.meshes.remove(extra)
        blend_normals(me, etree, (2, 3))
        rock_tris.append(counts)
        tris.append(len(me.polygons))
        assert max(counts + [earth_tris[-1]]) < 65000, (name, i, counts, earth_tris[-1])
    low = rock_model(name, shell, COL_RES, solid_only=True)
    extra = rock_mesh(low, {'size': 100.0, 'at': {k: (0, 0) for k in low.strips}}, 'rockcol')
    join(utm.data, extra)
    bpy.data.meshes.remove(extra)
    bpy.data.meshes.remove(shell_me)
    info = {'base': base, 'tris': tris, 'rock_tris': rock_tris, 'earth_tris': earth_tris, 'collider_tris': len(utm.data.polygons), 'atlas': layout['size']}
    return lods + objs[1:], info, shell, rock_model


def clearance(name, shell, m):
    """Lowest rock above the crawl floor strip and narrowest rock beside it, for the report"""
    low, narrow = 9.0, 9.0
    samples = [(shell.at(shell.L * i / 200)[0], i) for i in range(201)]
    for p in m.v:
        pos, i = min(samples, key=lambda q: (Vector((p.x, p.y)) - Vector((q[0].x, q[0].y))).length_squared)
        s = shell.L * i / 200
        _, right, _ = shell.at(s)
        x, z = (p - pos).dot(right), p.z - pos.z
        floor = shell.dims(s)[3]
        if abs(x) < KEEP_HW - 0.02:
            low = min(low, z) if z > floor + 0.1 else low
        elif floor + 0.1 < z < KEEP_H:
            narrow = min(narrow, abs(x))
    return round(low, 3), round(narrow, 3)


def main():
    os.makedirs(STAGE, exist_ok=True)
    manifest_path = os.path.join(STAGE, 'manifest.json')
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}
    for name in PIECES:
        if ONLY and not any(o in name for o in ONLY):
            continue
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        for me in list(bpy.data.meshes):
            bpy.data.meshes.remove(me)
        objs, info, shell, _ = build_piece(name)
        info['clear_height'], info['clear_half_width'] = clearance(name, shell, rock_model(name, shell, 1.0, solid_only=True))
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(STAGE, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                                 use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
        manifest[name] = info
        json.dump(manifest, open(manifest_path, 'w'), indent=1)
        print('BUILT', name, info, flush=True)


from mathutils import Matrix

if __name__ == '__main__':
    main()
