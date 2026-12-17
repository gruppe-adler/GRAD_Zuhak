"""Irrigation canal kit: banks and water in one mesh per piece, no river entity.

  blender --factory-startup -b --python-exit-code 1 --python canal_build.py -- <staging dir> [preview]

Writes for the widths S, M, L (0.15, 0.25, 0.35 m of water) one FBX (LOD0-2 + UTM_ collider, triangles only) per piece:
straight 1 m, curves of 5, 10, 15 and 30 degrees to either side (1 m along the middle), a T junction (2 m, branch to the
right), a 1 m piece with an outlet to the left or right, a start (1.2 m, a buried pipe spilling into the closed head),
an end (1.2 m, closed), a 1 m crossing: the water runs through a pipe with packed earth over it, a 3 m crossing for cars
(about 2 m of deck with ramps on both sides) and 1 m adapters to the next width up and down (S-M, M-L). canal_pieces.json (beside this script) lists the pieces and
their ends. With 'preview' also renders of all pieces of each width joined up, and a check of the joints.

Piece axes: +Y along the canal (water flows that way), +X to the right, pivot at the entry, z 0 = ground.

Materials: Graben_Ground (the berms' terrain-blend material, vertex colour R 0 as on them: the ground's texture) and
Canal_Water (Canal/Data/Canal_Water.emat) and on the pipes Canal_Pipe (Bamiyan_Rust.emat). Inside the start's pipe
Canal_PipeShade (the rust without ambient light) and Canal_Dark (black), so it reads as a hole going on.

Joints: every end has the same cross section, mirrored left to right, so any end fits any end of the same width. The
lumps of the banks repeat every metre along the canal; between the ends each piece has its own.
"""
import json
import math
import os
import sys

import bpy
from mathutils.kdtree import KDTree
from mathutils import Vector, noise

ARGS = sys.argv[sys.argv.index('--') + 1:]
OUT = ARGS[0]
HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', '..', '..'))

WIDTHS = {'S': 0.15, 'M': 0.25, 'L': 0.35}
WATER_Z = 0.055          # nothing stands higher than 10 cm above the ground
# right half of the cross section of the 0.25 m canal (x out from the centre line, z above ground), after the user's
# sketch: the bed a little above the ground, one broad rounded bank, flat ground again. No second ridge, no furrow
# (that looked ploughed). Ends in a skirt below ground.
HALF = [(0.0, 0.025), (0.06, 0.027), (0.10, 0.035), (0.125, 0.055), (0.15, 0.070), (0.18, 0.083), (0.215, 0.091),
        (0.25, 0.093), (0.285, 0.090), (0.315, 0.080), (0.34, 0.063), (0.365, 0.042), (0.39, 0.022), (0.415, 0.010),
        (0.44, 0.003), (0.47, -0.012), (0.51, -0.12)]
LOD_POINTS = [range(len(HALF)), (0, 1, 3, 5, 7, 9, 11, 12, 14, 15, 16), (0, 3, 7, 11, 15, 16)]
LOD_STEPS = [16, 6, 3]
BOTTOM = -0.12
TOP = 0.10
INNER_SHIFT = (0.019, 0.004)    # the channel's own banks wander sideways: slow and quick part 
INNER_HEIGHT = 0.12             # and the bank over the water goes up and down by this share
OUTER_SHIFT = (0.022, 0.008)    # the bank's outer side wanders a little more than the water's edge
TEE_LENGTH = 2.0
# the outlet's notch: its floor and the water running out over it, by distance from the centre line
NOTCH_FLOOR = [(0.0, 0.025), (0.16, 0.025), (0.28, 0.012), (0.40, -0.002), (0.51, -0.02)]
SPILL = [(0.0, 0.055), (0.16, 0.055), (0.24, 0.040), (0.30, 0.022), (0.38, 0.008), (0.46, -0.004)]
SPILL_ROWS = [0.16, 0.22, 0.26, 0.30, 0.34, 0.37, 0.40, 0.415, 0.425]
HEAD_LENGTH = 1.2       # start and end pieces
# crossing: pipe radius and top per width
BRIDGE_PIPE = {0.15: (0.060, 0.110), 0.25: (0.075, 0.125), 0.35: (0.090, 0.135)}
SPRING_PIPE = {0.15: 0.045, 0.25: 0.055, 0.35: 0.065}      # start: radius of the pipe
PIPE_WALL = 0.011
SPRING_SUBMERGED = 0.4     # start: share of the pipe's inner height under water
SPRING_PLUG_Y = 0.40       # start: where the pipe ends in black. No further back, or the head's bank shows inside it
SPRING_DEPTH = 0.065       # start: from the mouth in to the black
SPRING_RUST, SPRING_SHADE = 0.014, 0.034     # start: lit rust up to here from the mouth, shaded rust up to here
NOTCH_LINES = [(0.0, 0.04, 0.07, 0.10, 0.13, 0.17, 0.22, 0.28), (0.0, 0.07, 0.13, 0.22), (0.0, 0.07)]


def ramp(v, a, b):
    s = min(1.0, max(0.0, (v - a) / (b - a)))
    return s * s * (3 - 2 * s)


def interp(table, d):
    if d <= table[0][0]:
        return table[0][1]
    for (x0, z0), (x1, z1) in zip(table, table[1:]):
        if d <= x1:
            return z0 + (z1 - z0) * (d - x0) / (x1 - x0)
    return table[-1][1]


def wave(s, seed, radius=1.1):
    """Noise in -1..1 that repeats exactly every metre along the canal"""
    a = 2 * math.pi * s
    n = noise.noise(Vector((radius * math.cos(a) + seed, radius * math.sin(a) - seed, seed * 0.37)))
    return max(-1.0, min(1.0, n * 1.7))


class Width:
    def __init__(self, water):
        self.water = water
        self.delta = (water - WATER_W_REF) / 2
        self.half = [(x + self.delta if x > 0 else 0.0, z) for x, z in HALF]
        self.edge = self.half[-1][0]
        self.wobble = min(1.0, 0.6 + 1.6 * water)      # the narrow canal's banks wander a little less
        # into the wall far enough that the water still reaches a bank that wandered outwards
        self.half_water = water / 2 + 0.01 + self.wobble * sum(INNER_SHIFT)

    def offsets(self, lod):
        right = [self.half[i][0] for i in LOD_POINTS[lod]]
        return [-x for x in reversed(right[1:])] + right


WATER_W_REF = 0.25


def modulation(w, d, s, side, variant, inner=1.0):
    """(lump, 1.0, sideways shift, bank height factor) at distance d from a centre line. At whole metres it is the same
    for every piece and both sides; in between each piece and side has its own"""
    dm = d - w.delta
    blend = math.sin(math.pi * s) ** 2
    own = 20.0 + variant * 7.3 + (0.0 if side > 0 else 40.5)

    def mix(offset, radius=1.1):
        base = wave(s, 3.1 + offset, radius)
        return base + blend * (wave(s, own + offset, radius) - base)

    lump = 0.0
    if dm > 0.17:
        lump = 0.004 * mix(dm * 9.0, 1.4) * ramp(dm, 0.17, 0.23) * (1.0 - ramp(dm, 0.34, 0.42))
    # the water's edge: the bed (0.08) stays, the wall beside it moves
    water = inner * ramp(dm, 0.08, 0.115) * (1.0 - ramp(dm, 0.19, 0.27))
    shift = water * w.wobble * (INNER_SHIFT[0] * mix(11.0, 1.4) + INNER_SHIFT[1] * mix(17.0, 2.0))
    # the outer side
    outer = ramp(dm, 0.25, 0.33)
    shift += outer * (OUTER_SHIFT[0] * mix(2.0) + OUTER_SHIFT[1] * mix(5.0, 2.0))
    height = 1.0 + INNER_HEIGHT * mix(23.0, 1.6) * ramp(dm, 0.11, 0.17)
    return lump, 1.0, shift, height


def ground(z, lump, height, crest=1.0):
    if z <= BOTTOM + 0.001:
        return z
    if z > WATER_Z:
        z = WATER_Z + (z - WATER_Z) * crest
    return min(TOP, z + lump)


class Path:
    """A piece along one centre line: straight, a curve (turn in degrees, left positive) or a straight with an outlet
    (outlet -1 left, +1 right). surface(u, s): u across (right positive), s metres along the middle"""
    kind = 'path'
    LENGTH = 1.0

    def __init__(self, w, variant, turn=0.0, outlet=0):
        self.w, self.variant, self.k, self.outlet = w, variant, math.radians(turn), outlet

    def frame(self, s):
        k = self.k
        if abs(k) < 1e-9:
            return Vector((0.0, s, 0.0)), Vector((1.0, 0.0, 0.0)), 0.0
        psi = k * s
        pos = Vector(((math.cos(psi) - 1) / k, math.sin(psi) / k, 0.0))
        return pos, Vector((math.cos(psi), math.sin(psi), 0.0)), psi

    def place(self, u, s, z):
        pos, right, _ = self.frame(s)
        return pos + right * u + Vector((0.0, 0.0, z))

    def surface(self, u, s):
        w = self.w
        d, side = abs(u), 1.0 if u >= 0 else -1.0
        z = interp(w.half, d)
        lump, height, shift, crest = modulation(w, d, s, side, self.variant, self.inner(s))
        z = ground(z, lump, height, crest)
        if self.outlet and side == self.outlet and z > BOTTOM + 0.001:
            z = min(z, self.notch(d, s))
        return self.place(u + side * shift, s, z)

    def inner(self, s):
        """how much of the channel banks' wandering there is at s"""
        return 1.0

    def gap(self, d):
        return 0.07 + 0.05 * ramp(d - self.w.delta, 0.14, 0.42)

    def notch(self, d, s):
        floor = interp(NOTCH_FLOOR, max(0.0, d - self.w.delta))
        return floor + max(0.0, abs(s - 0.5) - self.gap(d)) * 1.1

    def lines(self, lod):
        steps = LOD_STEPS[lod]
        s = {j / steps for j in range(steps + 1)}
        if self.outlet:
            s |= {0.5 + sign * v for v in NOTCH_LINES[lod] for sign in (-1, 1)}
        return self.w.offsets(lod), sorted(s)

    def bank(self, lod):
        """rows of (u, s), one row per s"""
        us, ss = self.lines(lod)
        return [[(u, self.follow(u, s)) for u in us] for s in ss], None

    def follow(self, u, s):
        """on the outlet's side, move the grid row at 0.07 from the middle onto the notch's edge"""
        if not self.outlet or u * self.outlet <= 0:
            return s
        a, gap = abs(s - 0.5), self.gap(abs(u))
        if a <= 0.07:
            a *= gap / 0.07
        elif a < 0.3:
            a = gap + (a - 0.07) * (0.3 - gap) / 0.23
        return 0.5 + math.copysign(a, s - 0.5)

    def parts(self, lod):
        """grids making up the bank: (rows of (a, b), cells left out, surface(a, b))"""
        rows, skip = self.bank(lod)
        return [(rows, skip, self.surface)]

    def extras(self, data, lod, collider):
        pass

    def ends(self):
        """(centre, heading) of the entry and the exit; heading in radians, anticlockwise from +Y"""
        pos, _, psi = self.frame(self.LENGTH)
        return [(Vector((0.0, 0.0, 0.0)), 0.0), (pos, psi)]

    def cap_lines(self, lod):
        us = self.w.offsets(lod)
        return [([(u, 0.0) for u in us], Vector((0, -1, 0))),
                ([(u, self.LENGTH) for u in us], Vector((-math.sin(self.k), math.cos(self.k), 0)))]

    def water(self, lod):
        """quads as lists of (position, uv)"""
        w, hw = self.w, self.w.half_water
        steps = max(1, {0: 8, 1: 4, 2: 2}[lod]) if self.k else 1
        quads = []
        for j in range(steps):
            a, b = j / steps * self.LENGTH, (j + 1) / steps * self.LENGTH
            quads.append([(self.place(u, s, WATER_Z), (u + hw, s)) for u, s in ((-hw, a), (hw, a), (hw, b), (-hw, b))])
        if self.outlet:
            ds = [hw] + [x + w.delta for x in SPILL_ROWS]
            rows = []
            for d in ds:
                m = max(0.0, d - w.delta)
                z = interp(SPILL, m)
                half = self.gap(d) + (z - interp(NOTCH_FLOOR, m)) / 1.1 + 0.004   # up to the notch's sides
                if m > 0.24:
                    half *= math.sqrt(max(0.0, 1.0 - ((m - 0.24) / 0.19) ** 2))
                rows.append((d, z, max(0.0, half)))
            for (d0, z0, h0), (d1, z1, h1) in zip(rows, rows[1:]):
                quad = [(d0, 0.5 - h0, z0), (d1, 0.5 - h1, z1), (d1, 0.5 + h1, z1), (d0, 0.5 + h0, z0)]
                if self.outlet < 0:
                    quad = [(-d, s, z) for d, s, z in reversed(quad)]
                quads.append([(self.place(u, s, z), (s, abs(u))) for u, s, z in quad])
        return quads


def add_sheet(data, a, b, out, mat=0):
    """faces between two rows of points, turned towards out; flat shaded"""
    for i in range(len(a) - 1):
        quad = [a[i], a[i + 1], b[i + 1], b[i]]
        normal = (quad[2] - quad[0]).cross(quad[3] - quad[1])
        if normal.dot(out) < 0:
            quad.reverse()
        across = Vector((-out.y, out.x, 0))
        data.quad([data.vert(v, out) for v in quad], [(v.dot(across), v.z) for v in quad], mat)


def add_pipe(data, p0, p1, radius, rim_back=True, sides=28, seed=0.0, dark=0.0):
    """open pipe from p0 to p1 (the mouth): outside, inside and the rims. A little out of round and dented, with a
    rolled lip at each open end. dark: the inside goes on only this far from the mouth, turning black, and is closed
    there"""
    axis = (p1 - p0).normalized()
    x = axis.cross(Vector((0, 0, 1))).normalized()
    y = x.cross(axis)
    length = (p1 - p0).length
    inner = radius - PIPE_WALL
    lip, width = 0.004, 0.018
    stations = [(0.0, lip if rim_back else 0.0), (width, lip if rim_back else 0.0), (width + 0.002, 0.0)]
    stations += [(length * k / 6, 0.0) for k in range(1, 6)]
    stations += [(length - width - 0.002, 0.0), (length - width, lip), (length, lip)]
    if dark:
        stations += [(length - v, 0.0) for v in (dark, SPRING_SHADE, SPRING_RUST)]
        stations = sorted(stations, key=lambda v: v[0])

    def point(i, j, outer):
        """(position, direction outwards, angle) of side i at station j"""
        a = 2 * math.pi * (i % sides) / sides
        along, bead = stations[j]
        out = x * math.cos(a) + y * math.sin(a)
        oval = 1.0 + 0.022 * math.cos(2 * a + seed)
        dent = 0.0022 * math.sin(math.pi * along / length) * noise.noise(Vector((math.cos(a) * 2.2 + seed, math.sin(a) * 2.2, along * 14.0))) * 2.0
        r = (radius + bead if outer else inner) * oval + dent
        return p0 + axis * along + out * r, out, a

    for j in range(len(stations) - 1):
        for i in range(sides):
            for outer, sign in ((True, 1.0), (False, -1.0)):
                mat = 2
                if dark and not outer:
                    depth = length - (stations[j][0] + stations[j + 1][0]) / 2
                    if depth > dark:
                        continue
                    mat = 4 if depth > SPRING_SHADE else 3 if depth > SPRING_RUST else 2
                corners = [(point(i, j, outer), i, j), (point(i + 1, j, outer), i + 1, j),
                           (point(i + 1, j + 1, outer), i + 1, j + 1), (point(i, j + 1, outer), i, j + 1)]
                vals = [(c, out * sign, (2 * math.pi * radius * ii / sides, stations[jj][0]))
                        for (c, out, _), ii, jj in corners]
                if (vals[1][0] - vals[0][0]).cross(vals[2][0] - vals[0][0]).dot(vals[0][1]) < 0:
                    vals.reverse()
                data.quad([data.vert(c, n) for c, n, _ in vals], [uv for _, _, uv in vals], mat)
    if dark:
        a = length - dark
        centre = p0 + axis * a
        for i in range(sides):
            rim = [centre + (x * math.cos(v) + y * math.sin(v)) * (inner * 1.03)
                   for v in (2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides)]
            tri = [centre] + rim
            if (tri[1] - tri[0]).cross(tri[2] - tri[0]).dot(axis) < 0:
                tri.reverse()
            data.face([data.vert(c, axis) for c in tri], [(c.dot(x), c.dot(y)) for c in tri], 4)
    for j, way in ((len(stations) - 1, axis), (0, -axis)):
        if j == 0 and not rim_back:
            continue
        for i in range(sides):
            quad = [point(i, j, True)[0], point(i + 1, j, True)[0], point(i + 1, j, False)[0], point(i, j, False)[0]]
            if (quad[1] - quad[0]).cross(quad[2] - quad[0]).dot(way) < 0:
                quad.reverse()
            data.quad([data.vert(c, way) for c in quad], [(c.dot(x), c.dot(y)) for c in quad], 2)


class Bridge(Path):
    """A straight where the water runs through a pipe with packed earth heaped over it to walk across. Nothing about it
    is regular: it lies a little skew, one side runs out longer than the other, its edges wander and the faces round
    the pipe's mouths are bellied. At the ends of the piece it is the plain cross section.

    Made of the bank up to each foot line, a rounded face from there up to the earth's edge, and the earth on top."""

    SKEW = 0.11                 # along the canal per metre across
    FOOT = {-1: 0.245, 1: 0.185}        # half length of the earth at the near and far mouth
    STICK = {-1: 0.085, 1: 0.050}       # how far the pipe sticks out of each face
    ROWS = [(10, 12, 6), (4, 5, 3), (2, 2, 2)]      # per LOD: rows of bank, earth top, face

    def __init__(self, w, variant):
        super().__init__(w, variant)
        self.radius, top = BRIDGE_PIPE[w.water]
        self.centre = top - self.radius
        self.height = top + 0.016
        self.lod = 0

    def inner(self, s):
        return 1.0 - ramp(s, 0.03, 0.17) * (1.0 - ramp(s, self.LENGTH - 0.17, self.LENGTH - 0.03))

    def rough(self, a, b, seed):
        return max(-1.0, min(1.0, 1.7 * noise.noise(Vector((a + seed, b - seed, seed * 0.31)))))

    def axis(self, s):
        """the pipe's centre line: it lies a little askew"""
        k = (s - self.LENGTH / 2) / (self.LENGTH / 2)
        return 0.002 + 0.028 * k, self.centre + 0.008 * k

    def foot(self, u, end):
        """where the face toward the near (-1) or far (1) mouth stands, along the canal"""
        s = (self.LENGTH / 2 + end * self.FOOT[end] + self.SKEW * u + 0.032 * self.rough(u * 5.0, 0.0, 2.0 + end * 7)
             + 0.014 * self.rough(u * 17.0, 0.0, 5.0 + end * 3))
        return min(self.LENGTH - 0.07, max(0.07, s))

    def earth(self, u, s):
        d, side = abs(u), 1.0 if u >= 0 else -1.0
        inner, outer = (0.10, 0.43) if side < 0 else (0.14, 0.36)
        wander = 0.035 * self.rough(s * 5.0, side * 3.0, 9.0)
        across = 1.0 - ramp(d - self.w.delta, inner + wander * 0.4, outer + wander)
        if across <= 0.0:
            return 0.0
        height = self.height * (1.0 + 0.10 * self.rough(u * 6.0, s * 6.0, 13.0))
        if d < self.radius + 0.01:
            height = max(height, self.centre + self.radius + 0.011)
        lumps = 0.005 * self.rough(u * 13.0, s * 13.0, 17.0)
        return max(0.0, height * across + lumps * min(1.0, across * 2.0))

    def surface(self, u, s):
        """the bank as the next piece has it: straight between the cross section's own points, also under the columns
        added for the earth. Following the noise there would show at the joints"""
        us = self.w.offsets(self.lod)
        for a, b in zip(us, us[1:]):
            if a <= u <= b:
                return Path.surface(self, a, s).lerp(Path.surface(self, b, s), (u - a) / (b - a))
        return Path.surface(self, u, s)

    def base(self, u, s):
        """what the earth lies on"""
        return self.surface(u, s)

    def deck_columns(self, lod):
        """columns of the earth's top and faces"""
        return self.columns(lod)

    def heaped(self, u, s):
        v = self.base(u, s)
        earth = self.earth(u, s)
        if earth > 0.0 and v.z > BOTTOM + 0.001:     # without earth the buried skirt stays below ground
            k = 0.022 * min(1.0, earth / 0.03)      # rounds off the line where the heap runs into the bank
            h = max(k - abs(earth - v.z), 0.0) / k
            v.z = max(v.z, earth) + h * h * k / 4
        return v

    def batter(self, u, end):
        """how far the face leans back from its foot: more the higher it is"""
        s = self.foot(u, end)
        rise = max(0.0, self.earth(u, s) - self.base(u, s).z)
        return min(0.095, rise * (0.85 + 0.35 * self.rough(u * 7.0, end, 29.0)))

    def edge(self, u, end):
        return self.foot(u, end) - end * self.batter(u, end)

    def relax(self, data, lod):
        """The bank, the two faces and the earth on top are built apart. Weld them into one skin, ease its creases and
        give it one set of normals. The piece's two ends and the open edges (pipe mouths, buried skirt) don't move"""
        rounds = [6, 3, 0][lod]
        # weld
        kd = KDTree(len(data.verts))
        for i, v in enumerate(data.verts):
            kd.insert(v, i)
        kd.balance()
        to = list(range(len(data.verts)))
        for i, v in enumerate(data.verts):
            to[i] = min([to[j] for _, j, _ in kd.find_range(v, 2e-4) if j < i] + [i])
        faces, uvs, mats = [], [], []
        for f, uv, m in zip(data.faces, data.uvs, data.mats):
            f = [to[i] for i in f]
            if len(set(f)) == 3:
                faces.append(f)
                uvs.append(uv)
                mats.append(m)
        near, edges = {}, {}
        for f in faces:
            for a, b in zip(f, f[1:] + f[:1]):
                near.setdefault(a, set()).add(b)
                near.setdefault(b, set()).add(a)
                key = (min(a, b), max(a, b))
                edges[key] = edges.get(key, 0) + 1
        held = {i for key, n in edges.items() if n != 2 for i in key}
        co = {i: data.verts[i].copy() for i in near}
        weight = {}
        for i, v in co.items():
            if i in held:
                continue
            a, b = self.foot(v.x, -1), self.foot(v.x, 1)
            weight[i] = ramp(v.y, a - 0.11, a - 0.02) * (1.0 - ramp(v.y, b + 0.02, b + 0.11)) * ramp(v.y, 0.02, 0.07) * (
                1.0 - ramp(v.y, self.LENGTH - 0.07, self.LENGTH - 0.02))
        # smooth and swell back in turn, so the heap keeps its size
        for k in range(rounds * 2):
            step = 0.6 if k % 2 == 0 else -0.45
            moved = {i: co[i] + (sum((co[j] for j in near[i]), Vector()) / len(near[i]) - co[i]) * (step * w)
                     for i, w in weight.items() if w > 0.0}
            co.update(moved)
        for i in weight:
            # never down into the pipe
            was, v = data.verts[i], co[i]
            cx, zc = self.axis(v.y)
            off = abs(v.x - cx)
            if off < self.radius:
                over = zc + math.sqrt(self.radius ** 2 - off ** 2) + 0.004
                if was.z >= over > v.z:
                    v.z = over
        normal = {i: Vector() for i in near}
        for f in faces:
            a, b, c = (co[i] for i in f)
            n = (b - a).cross(c - a)        # length is twice the area, so large faces weigh more
            for i in f:
                normal[i] += n
        index = {}
        verts, normals = [], []
        for i in sorted(near):
            index[i] = len(verts)
            verts.append(co[i])
            # end vertices keep the normal they share with the next piece
            on_end = co[i].y < 0.002 or co[i].y > self.LENGTH - 0.002
            normals.append(data.normals[i] if on_end else normal[i].normalized())
        data.verts, data.normals = verts, normals
        data.faces, data.uvs, data.mats = [[index[i] for i in f] for f in faces], uvs, mats

    def columns(self, lod):
        us = set(self.w.offsets(lod))
        for end in (-1, 1):
            cx, _ = self.axis(self.foot(0.0, end))
            r = self.radius
            us |= {cx + k * v for v in (r, r + 0.004) for k in (-1, 1)} | {cx + r * k for k in (-0.7, -0.35, 0.0, 0.35, 0.7)}
        fixed = set(self.w.offsets(lod))
        kept = sorted(fixed)
        for u in sorted(us - fixed):
            if min(abs(u - v) for v in kept) > 0.002:
                kept.append(u)
        # the long slopes need more points across than the plain cross section has
        step = [0.045, 0.10, None][lod]
        if step:
            n = int(self.w.edge / step)
            for u in (k * step for k in range(-n, n + 1)):
                if abs(u) >= self.w.half[-2][0]:
                    continue
                if min(abs(u - v) for v in kept) > step * 0.35:
                    kept.append(u)
        return sorted(kept)

    def face_point(self, u, w, end):
        """w 0 at the foot, 1 at the earth's edge: a quarter round"""
        angle = w * math.pi / 2
        out, up = self.profile(u, w)
        foot, lean = self.foot(u, end), self.batter(u, end)
        s = foot - end * lean * out
        cx, zc = self.axis(foot)
        off = abs(u - cx)
        low = zc + math.sqrt(max(0.0, self.radius ** 2 - off ** 2)) if off <= self.radius + 1e-6 else self.base(u, foot).z
        high = max(low, self.heaped(u, foot - end * lean).z)
        belly = math.sin(2 * angle) * min(1.0, (high - low) / 0.03) * (1.0 - self.shoulder(u))
        s += end * 0.012 * belly * self.rough(u * 23.0, w * 3.0, 31.0 + end)
        return Vector((self.base(u, s).x, s, low + (high - low) * up))

    def shoulder(self, u):
        """0 where the face is a wall round the pipe's mouth, 1 where it is a slope to roll over"""
        return 0.0

    def profile(self, u, w):
        """the face's shape at w (0 foot, 1 top): share of the way in, share of the way up. A quarter round"""
        return 1.0 - math.cos(w * math.pi / 2), math.sin(w * math.pi / 2)

    def parts(self, lod):
        self.lod = lod
        us, deck = self.columns(lod), self.deck_columns(lod)
        n_bank, n_top, n_face = self.ROWS[lod]

        def near(u, t):
            return self.surface(u, t * self.foot(u, -1))

        def far(u, t):
            foot = self.foot(u, 1)
            return self.surface(u, foot + t * (self.LENGTH - foot))

        def top(u, t):
            a = self.edge(u, -1)
            return self.heaped(u, a + t * (self.edge(u, 1) - a))

        def grid(columns, n):
            return [[(u, j / n) for u in columns] for j in range(n + 1)]

        def face(end):
            return lambda u, w: self.face_point(u, w, end)

        def near_uv(u, t):
            return u, t * self.foot(u, -1)

        def far_uv(u, t):
            foot = self.foot(u, 1)
            return u, foot + t * (self.LENGTH - foot)

        def top_uv(u, t):
            a = self.edge(u, -1)
            return u, a + t * (self.edge(u, 1) - a)

        def face_uv(end):
            # the face unrolled from the top's edge downwards, so the texture runs over that edge unbroken
            def uv(u, w):
                p = self.face_point(u, w, end)
                return u, p.y + end * (self.face_point(u, 1.0, end).z - p.z)
            return uv

        return [(grid(us, n_bank), None, near, near_uv), (grid(us, n_bank), None, far, far_uv),
                (grid(deck, n_top), None, top, top_uv),
                (grid(deck, n_face), None, face(-1), 'auto', face_uv(-1)),
                (grid(deck[::-1], n_face), None, face(1), 'auto', face_uv(1))]

    def extras(self, data, lod, collider):
        r = self.radius
        for end in (-1, 1):
            # under the pipe's sides, between the bed and its underside
            angles = [math.pi * i / 10 for i in range(11)]
            cx, zc = self.axis(self.foot(0.0, end))
            us = [cx - r * math.cos(v) for v in angles]
            bed = [self.surface(u, self.foot(u, end)) for u in us]
            under = [Vector((b.x, b.y, max(b.z, zc - r * math.sin(v)))) for b, v in zip(bed, angles)]
            add_sheet(data, bed, under, Vector((0, end, 0)))
        ends = []
        for end in (-1, 1):
            s = self.foot(0.0, end) + end * self.STICK[end]
            cx, zc = self.axis(s)
            ends.append(Vector((cx, s, zc)))
        add_pipe(data, ends[0], ends[1], r, sides=[28, 16, 10][lod], seed=1.7)


class CarBridge(Bridge):
    """The crossing made wide enough for a car: about 2 m of deck along the canal, and the earth running out in a long
    ramp on both sides of it so wheels roll up. The car drives across the canal, along the piece's X axis"""
    LENGTH = 3.0                # whole metres: the noise along the canal matches the next piece only there
    SKEW = 0.04
    FOOT = {-1: 1.11, 1: 1.05}
    SPREAD = 0.22               # beyond the canal the slope's foot stands this much further out, as far as it is high
    CORNER = 0.24               # and the four corners are drawn in this much, so the plan is no square
    ROWS = [(10, 44, 7), (5, 16, 4), (3, 7, 2)]
    FLAT = 0.30                 # level out to here from the centre line (of the 0.25 m canal) ...
    RAMP_END = 1.05             # ... and down to the ground by here
    GROUND = -0.015             # just under the terrain, beyond the canal's own banks

    def reach(self):
        return self.w.delta + self.RAMP_END + 0.06

    def shoulder(self, u):
        return ramp(abs(u) - self.w.delta, 0.10, 0.42)

    def foot(self, u, end):
        high = min(1.0, self.earth(u, self.LENGTH / 2) / self.height)
        corner = ramp(abs(u) - self.w.delta, 0.55, self.RAMP_END + 0.05)
        s = super().foot(u, end) + end * (self.SPREAD * self.shoulder(u) * high - self.CORNER * corner * corner)
        return min(self.LENGTH - 0.07, max(0.07, s))

    def batter(self, u, end):
        s = self.foot(u, end)
        rise = max(0.0, self.earth(u, s) - self.base(u, s).z)
        t = self.shoulder(u)
        return min(0.095 + 0.235 * t, rise * (0.85 + 1.45 * t + 0.35 * self.rough(u * 7.0, end, 29.0)))

    def profile(self, u, w):
        t = self.shoulder(u)
        out, up = super().profile(u, w)
        return out + (w - out) * t, up + (w * w * (3 - 2 * w) - up) * t

    def limit(self):
        """the outermost point of the cross section that is not the buried skirt"""
        return self.w.half[-2][0]

    def base(self, u, s):
        limit = self.limit()
        if abs(u) <= limit:
            return self.surface(u, s)
        side = math.copysign(1.0, u)
        v = self.surface(side * limit, s)
        v.x += u - side * limit
        v.z = self.GROUND
        return v

    def earth(self, u, s):
        d, side = abs(u), 1.0 if u >= 0 else -1.0
        wander = 0.045 * self.rough(s * 3.0, side * 3.0, 9.0)
        across = 1.0 - ramp(d - self.w.delta, self.FLAT + wander * 0.4, self.RAMP_END + wander)
        if across <= 0.0:
            return 0.0
        height = self.height * (1.0 + 0.06 * self.rough(u * 6.0, s * 3.0, 13.0))
        if d < self.radius + 0.01:
            height = max(height, self.centre + self.radius + 0.011)
        lumps = 0.004 * self.rough(u * 9.0, s * 9.0, 17.0)
        return max(0.0, height * across + lumps * min(1.0, across * 2.0))

    def deck_columns(self, lod):
        limit, reach = self.limit(), self.reach()
        columns = [u for u in self.columns(lod) if abs(u) <= limit + 1e-6]
        step = [0.07, 0.14, 0.24][lod]
        n = max(1, math.ceil((reach - limit) / step))
        out = [limit + (reach - limit) * i / n for i in range(1, n + 1)]
        return [-u for u in reversed(out)] + columns + out


class Adapter(Path):
    """1 m from one width to another: the banks move apart or together on the way. u is measured on the entry's cross
    section"""

    def __init__(self, w, to, variant):
        super().__init__(w, variant)
        self.entry, self.exit = w, to

    def at(self, s):
        """the width s metres along"""
        return Width(self.entry.water + (self.exit.water - self.entry.water) * ramp(s, 0.0, 1.0))

    def surface(self, u, s):
        here = self.at(s)
        if u:
            u += math.copysign(1.0, u) * (here.delta - self.entry.delta) * min(1.0, abs(u) / self.entry.half[1][0])
        self.w = here
        try:
            return Path.surface(self, u, s)
        finally:
            self.w = self.entry

    def water(self, lod):
        steps = [8, 4, 2][lod]
        quads = []
        for j in range(steps):
            a, b = j / steps, (j + 1) / steps
            ha, hb = self.at(a).half_water, self.at(b).half_water
            quads.append([(Vector((x, y, WATER_Z)), (x + h, y)) for x, y, h in
                          ((-ha, a, ha), (ha, a, ha), (hb, b, hb), (-hb, b, hb))])
        return quads


class Head:
    """A closed end of the canal: the bank runs round it in a half circle. surface(r, t): r from the centre
    line, t 0..1 round the U from the mouth's right bank to its left. end: mouth at y 0; start: turned round, mouth at
    y HEAD_LENGTH, with a buried pipe spilling into the head"""
    kind = 'head'
    ROUND = 0.34            # radius at which the half circle's length is measured

    def __init__(self, w, variant, start=False):
        self.w, self.variant, self.start = w, variant, start
        self.straight = HEAD_LENGTH - w.edge           # mouth to the head's middle
        self.total = 2 * self.straight + math.pi * self.ROUND
        self.metres = round(self.total)                # whole metres of noise round the U: the mouth matches

    def contour(self, r, t):
        run, a = t * self.total, self.straight
        if run <= a:
            return Vector((r, run, 0)), Vector((1, 0, 0))
        if run <= a + math.pi * self.ROUND:
            phi = (run - a) / self.ROUND
            out = Vector((math.cos(phi), math.sin(phi), 0))
            return Vector((0, a, 0)) + out * r, out
        return Vector((-r, a - (run - a - math.pi * self.ROUND), 0)), Vector((-1, 0, 0))

    def turn(self, v):
        return Vector((-v.x, HEAD_LENGTH - v.y, v.z)) if self.start else v

    def surface(self, r, t):
        w = self.w
        pos, out = self.contour(r, t)
        d = max(0.0, r)
        z = interp(w.half, d)
        lump, height, shift, crest = modulation(w, d, t * self.metres, 1.0, self.variant)
        z = ground(z, lump, height, crest)
        pos = self.turn(Vector((pos.x + out.x * shift, pos.y + out.y * shift, z)))
        if self.start and z > BOTTOM + 0.001:
            earth = self.mound(pos.x, pos.y) * (1.0 - ramp(d - w.delta, 0.40, 0.49))
            if earth > 0.0:
                pos.z = max(pos.z, earth)
        return pos

    # ---- the start's pipe
    def pipe(self):
        """radius, mouth, buried end (centres)"""
        radius = SPRING_PIPE[self.w.water]
        inner = radius - PIPE_WALL
        mouth_y = SPRING_PLUG_Y + SPRING_DEPTH
        zc = WATER_Z + inner * (1.0 - 2.0 * SPRING_SUBMERGED)
        return radius, Vector((0, mouth_y, zc)), Vector((0, mouth_y - 0.25, zc - 0.006))

    def mound(self, x, y):
        radius, mouth, back = self.pipe()
        dist = math.hypot(x, y - (mouth.y - 0.26))
        return (back.z + radius + 0.022) * (1.0 - ramp(dist, 0.09, 0.26))

    def bank(self, lod):
        rs = [self.w.half[i][0] for i in LOD_POINTS[lod]]
        n_straight, n_round = [(5, 28), (2, 12), (1, 7)][lod]
        a, arc = self.straight / self.total, math.pi * self.ROUND / self.total
        ts = ([a * i / n_straight for i in range(n_straight)] + [a + arc * i / n_round for i in range(n_round)]
              + [a + arc + a * i / n_straight for i in range(n_straight + 1)])
        return [[(r, t) for r in rs] for t in ts], None

    def parts(self, lod):
        rows, skip = self.bank(lod)
        return [(rows, skip, self.surface, lambda r, t: (r, t * self.total))]

    def ends(self):
        if self.start:
            return [(Vector((0, 0, 0)), 0.0), (Vector((0, HEAD_LENGTH, 0)), 0.0)]
        return [(Vector((0, 0, 0)), 0.0)]

    def cap_lines(self, lod):
        line = [(abs(u), 0.0 if u >= 0 else 1.0) for u in self.w.offsets(lod)]
        return [(line, Vector((0, 1 if self.start else -1, 0)))]

    def water(self, lod):
        hw, a = self.w.half_water, self.straight
        quads = [[(Vector((x, y, WATER_Z)), (x + hw, y)) for x, y in ((-hw, 0.0), (hw, 0.0), (hw, a), (-hw, a))]]
        n = [6, 4, 2][lod]
        rim = [Vector((hw * math.cos(math.pi * i / (2 * n)), a + hw * math.sin(math.pi * i / (2 * n)), WATER_Z))
               for i in range(2 * n + 1)]
        for i in range(0, 2 * n, 2):
            quads.append([(v, (v.x + hw, v.y)) for v in (Vector((0, a, WATER_Z)), rim[i], rim[i + 1], rim[i + 2])])
        return [[(self.turn(v), uv) for v, uv in quad] for quad in quads]

    def extras(self, data, lod, collider):
        if not self.start:
            return
        radius, mouth, back = self.pipe()
        add_pipe(data, back, mouth, radius, rim_back=False, sides=[28, 16, 10][lod], seed=0.6, dark=SPRING_DEPTH)
        if collider:
            return
        # black where the water would stand inside: hides the bed and whatever else lies below
        inner = radius - PIPE_WALL
        off = WATER_Z - mouth.z
        half = math.sqrt(inner * inner - off * off) + 0.002
        z, y0, y1 = WATER_Z - 0.001, mouth.y - SPRING_DEPTH, mouth.y - 0.001
        quad = [Vector((-half, y0, z)), Vector((half, y0, z)), Vector((half, y1, z)), Vector((-half, y1, z))]
        data.quad([data.vert(v, Vector((0, 0, 1))) for v in quad], [(v.x, v.y) for v in quad], 4)


class Tee:
    """Main canal along Y, a branch leaving to the right from its middle. surface(x, y): plan position. The banks follow
    the distance to the nearer of the two centre lines, so channel and bank turn the corners mitred"""
    kind = 'tee'

    def __init__(self, w, variant):
        self.w, self.variant = w, variant
        self.c = TEE_LENGTH / 2
        self.x_end = 1.0 + w.delta

    def surface(self, x, y):
        w, c = self.w, self.c
        d1 = abs(x)
        d2 = abs(y - c) if x >= 0 else math.hypot(x, y - c)
        d = min(d1, d2)
        side1, side2 = (1.0 if x >= 0 else -1.0), (1.0 if y >= c else -1.0)
        main = ramp(d2 + max(0.0, -x) - d1, -0.12, 0.12)     # no branch on the far side: all main there
        lump1, height1, shift1, crest1 = modulation(w, d, y, side1, self.variant)
        lump2, height2, shift2, crest2 = modulation(w, d, x - self.x_end, side2, self.variant + 1)
        z = ground(interp(w.half, d), lump2 + (lump1 - lump2) * main, height2 + (height1 - height2) * main,
                   crest2 + (crest1 - crest2) * main)
        return Vector((x + main * side1 * shift1, y + (1.0 - main) * side2 * shift2, z))

    def bank(self, lod):
        offsets = self.w.offsets(lod)
        step = [0.07, 0.17, None][lod]

        def between(a, b):
            n = max(1, int(round((b - a) / step))) if step else 1
            return [a + (b - a) * i / n for i in range(1, n)]

        reach = self.w.edge
        xs = offsets + between(reach, self.x_end) + [self.x_end]
        ys = ([0.0] + between(0.0, self.c - reach) + [self.c + o for o in offsets]
              + between(self.c + reach, TEE_LENGTH) + [TEE_LENGTH])
        edge = self.w.edge - 1e-6

        def outside(x, y):
            return min(abs(x), abs(y - self.c) if x >= 0 else math.hypot(x, y - self.c)) >= edge

        skip = {(i, j) for j in range(len(ys) - 1) for i in range(len(xs) - 1)
                if all(outside(x, y) for x in xs[i:i + 2] for y in ys[j:j + 2])}
        return [[(x, y) for x in xs] for y in ys], skip

    def diagonal(self, quad):
        """split a cell along the mitre: the diagonal whose corners are about as far from one line as from the other"""
        def unequal(p):
            return abs(abs(p[0]) - abs(p[1] - self.c))
        return unequal(quad[1]) + unequal(quad[3]) < unequal(quad[0]) + unequal(quad[2])

    def parts(self, lod):
        rows, skip = self.bank(lod)
        return [(rows, skip, self.surface)]

    def extras(self, data, lod, collider):
        pass

    def ends(self):
        return [(Vector((0, 0, 0)), 0.0), (Vector((0, TEE_LENGTH, 0)), 0.0), (Vector((self.x_end, self.c, 0)), -math.pi / 2)]

    def cap_lines(self, lod):
        us = self.w.offsets(lod)
        return [([(u, 0.0) for u in us], Vector((0, -1, 0))),
                ([(u, TEE_LENGTH) for u in us], Vector((0, 1, 0))),
                ([(self.x_end, self.c - u) for u in us], Vector((1, 0, 0)))]

    def water(self, lod):
        hw, c = self.w.half_water, self.c
        quads = []
        for a, b in ((0.0, c - hw), (c - hw, c + hw), (c + hw, TEE_LENGTH)):
            quads.append([(Vector((x, y, WATER_Z)), (x + hw, y)) for x, y in ((-hw, a), (hw, a), (hw, b), (-hw, b))])
        quads.append([(Vector((x, y, WATER_Z)), (c + hw - y, x))
                      for x, y in ((hw, c - hw), (self.x_end, c - hw), (self.x_end, c + hw), (hw, c + hw))])
        return quads


class MeshData:
    def __init__(self):
        self.verts, self.normals, self.faces, self.uvs, self.mats = [], [], [], [], []

    def vert(self, co, normal):
        self.verts.append(co)
        self.normals.append(normal)
        return len(self.verts) - 1

    def face(self, idx, uvs, mat=0):
        a, b, c = (self.verts[i] for i in idx)
        if (b - a).cross(c - a).length < 1e-9:
            return
        self.faces.append(idx)
        self.uvs.append(uvs)
        self.mats.append(mat)

    def quad(self, idx, uvs, mat=0, other_diagonal=False):
        for tri in (((0, 1, 3), (1, 2, 3)) if other_diagonal else ((0, 1, 2), (0, 2, 3))):
            self.face([idx[i] for i in tri], [uvs[i] for i in tri], mat)

    def to_object(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        for m in mats[:1 + max(self.mats)]:
            me.materials.append(m)
        me.uv_layers.new(name='UVMap')
        me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        # fetched after both exist: adding a layer moves the others' data
        uv = me.uv_layers['UVMap'].data
        col = me.color_attributes['Col'].data
        for poly, uvs, mat in zip(me.polygons, self.uvs, self.mats):
            poly.material_index = mat
            poly.use_smooth = True
            for li, t in zip(poly.loop_indices, uvs):
                uv[li].uv = t
                col[li].color = (0.0 if mat == 0 else 1.0, 1.0, 1.0, 1.0)     # ground: R 0, the terrain shows through
        me.normals_split_custom_set_from_vertices([tuple(n) for n in self.normals])
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def normal_at(surface, a, b, e=0.004):
    across = surface(a + e, b) - surface(a - e, b)
    along = surface(a, b + e) - surface(a, b - e)
    n = across.cross(along).normalized()
    return n if n.length > 0.5 else Vector((0, 0, 1))      # a head's middle, where the rows meet in a point


def build(piece, name, lod, mats, collider=False):
    data = MeshData()
    for rows, skip, surface, *more in piece.parts(lod):
        # after the surface: 'auto' for normals from the faces, a function (a, b) -> uv where (a, b) aren't metres
        auto = 'auto' in more
        uv_of = next((f for f in more if callable(f)), lambda a, b: (a, b))
        index = [[None] * len(row) for row in rows]

        def vertex(i, j):
            if index[j][i] is None:
                p, q = rows[j][i]
                # a zero normal: Blender takes the faces' own
                index[j][i] = data.vert(surface(p, q), Vector((0, 0, 0)) if auto else normal_at(surface, p, q))
            return index[j][i]

        for j in range(len(rows) - 1):
            for i in range(len(rows[0]) - 1):
                if skip and (i, j) in skip:
                    continue
                corners = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                plan = [rows[jj][ii] for ii, jj in corners]
                flip = piece.kind == 'tee' and piece.diagonal(plan)
                data.quad([vertex(ii, jj) for ii, jj in corners], [uv_of(*c) for c in plan], 0, flip)
    if hasattr(piece, 'relax'):
        piece.relax(data, lod)
    piece.extras(data, lod, collider)
    if not collider:
        # closed ends, so a free end doesn't show the hollow underside; hidden where pieces meet
        for line, out in piece.cap_lines(lod):
            top = [piece.surface(a, b) for a, b in line]
            for p, q in zip(top, top[1:]):
                quad = [Vector((p.x, p.y, BOTTOM)), Vector((q.x, q.y, BOTTOM)), q, p]
                if (quad[2] - quad[0]).cross(quad[3] - quad[1]).dot(out) < 0:
                    quad.reverse()
                across = Vector((-out.y, out.x, 0))
                data.quad([data.vert(v, out) for v in quad], [(v.dot(across), v.z) for v in quad])
        for quad in piece.water(lod):
            data.quad([data.vert(p, Vector((0, 0, 1))) for p, _ in quad], [t for _, t in quad], 1)
    return data.to_object(name, mats)


def pieces():
    for size, water in WIDTHS.items():
        w = Width(water)
        kit = [('Straight_1', Path(w, 0))]
        for turn in (5, 10, 15):
            kit.append(('Curve_%d_L' % turn, Path(w, turn // 5, turn=turn)))
            kit.append(('Curve_%d_R' % turn, Path(w, turn // 5 + 3, turn=-turn)))
        kit.append(('Curve_30_L', Path(w, 16, turn=30)))
        kit.append(('Curve_30_R', Path(w, 17, turn=-30)))
        kit.append(('Outlet_L', Path(w, 7, outlet=-1)))
        kit.append(('Outlet_R', Path(w, 8, outlet=1)))
        kit.append(('T', Tee(w, 9)))
        kit.append(('Start', Head(w, 10, start=True)))
        kit.append(('End', Head(w, 11)))
        kit.append(('Bridge_1', Bridge(w, 12)))
        kit.append(('CarBridge', CarBridge(w, 15)))
        sizes = list(WIDTHS)
        at = sizes.index(size)
        if at + 1 < len(sizes):
            kit.append(('Widen', Adapter(w, Width(WIDTHS[sizes[at + 1]]), 13)))
        if at > 0:
            kit.append(('Narrow', Adapter(w, Width(WIDTHS[sizes[at - 1]]), 14)))
        for short, piece in kit:
            yield size, short, piece


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def node(m, kind):
    return next(n for n in m.node_tree.nodes if n.type == kind)


def chain(size, kit):
    """Every piece of one width joined up: [(piece name, position, heading)]"""
    order = ['Start', 'Straight_1', 'Bridge_1', 'Curve_5_L', 'Curve_10_L', 'Curve_15_L', 'Outlet_L', 'Curve_15_R',
             'Curve_10_R', 'Curve_5_R', 'Outlet_R', 'T']
    placed, joints = [], []
    pos, psi = Vector((0, 0, 0)), 0.0

    def rotate(v, a):
        return Vector((v.x * math.cos(a) - v.y * math.sin(a), v.x * math.sin(a) + v.y * math.cos(a), v.z))

    def put(short, pos, psi):
        placed.append((short, pos, psi))
        return [(pos + rotate(p, psi), psi + a) for p, a in kit[short].ends()]

    for i, short in enumerate(order):
        if i:
            joints.append((len(placed) - 1, len(placed), pos, psi))
        exits = put(short, pos, psi)
        pos, psi = exits[1]
    tee = len(placed) - 1
    for before, (end_pos, end_psi) in zip(('Straight_1', 'Curve_15_R'), exits[1:]):
        joints.append((tee, len(placed), end_pos, end_psi))
        after = put(before, end_pos, end_psi)[1]
        joints.append((len(placed) - 1, len(placed), after[0], after[1]))
        put('End', *after)
    return placed, joints


def check_joints(objects, joints, label):
    """largest distance of a bank vertex on a joint plane from the neighbour's edge line there"""
    worst = 0.0
    for a, b, pos, psi in joints:
        forward = Vector((-math.sin(psi), math.cos(psi), 0))
        right = Vector((math.cos(psi), math.sin(psi), 0))

        def rim(ob):
            me, m = ob.data, ob.matrix_world
            bank = {v for p in me.polygons if p.material_index == 0 for v in p.vertices}
            pts = [m @ me.vertices[i].co for i in bank]
            return [p for p in pts if abs((p - pos).dot(forward)) < 1e-3 and abs((p - pos).dot(right)) < 1.0 and p.z > -0.1]

        one, two = (sorted(rim(objects[k]), key=lambda p: (p - pos).dot(right)) for k in (a, b))
        assert one and two, (label, a, b)

        def off(p, line):
            best = min((p - q).length for q in line)
            for q, r in zip(line, line[1:]):
                d = r - q
                if d.length > 1e-6:
                    best = min(best, (p - q - d * max(0.0, min(1.0, (p - q).dot(d) / d.length_squared))).length)
            return best

        for first, second in ((one, two), (two, one)):
            worst = max(worst, max(off(p, second) for p in first))
    print('CANAL joints %s: %d joints, largest gap %.5f m' % (label, len(joints), worst))


def preview(mats, lod0, kits):
    scene = bpy.context.scene
    soil, water, rust, shade, black = mats
    sb = node(shade, 'BSDF_PRINCIPLED')
    sb.inputs['Base Color'].default_value = (0.02, 0.01, 0.006, 1)
    sb.inputs['Roughness'].default_value = 1.0
    kb = node(black, 'BSDF_PRINCIPLED')
    kb.inputs['Base Color'].default_value = (0.001, 0.001, 0.001, 1)
    kb.inputs['Roughness'].default_value = 1.0
    kb.inputs['Specular IOR Level'].default_value = 0.0
    img = rust.node_tree.nodes.new('ShaderNodeTexImage')
    img.image = bpy.data.images.load(os.path.join(ADDON, 'Assets/Props/Bamiyan/Textures/Bamiyan_RustCoarse_BCR.tif'))
    img.image.alpha_mode = 'CHANNEL_PACKED'
    rb = node(rust, 'BSDF_PRINCIPLED')
    rust.node_tree.links.new(img.outputs['Color'], rb.inputs['Base Color'])
    rb.inputs['Roughness'].default_value = 0.7
    rb.inputs['Metallic'].default_value = 0.4
    tex = soil.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(os.path.join(ADDON, 'Assets/Structures/Irrigation/Graben/Data/Graben_Lehm_BCR.tif'))
    tex.image.alpha_mode = 'CHANNEL_PACKED'
    bsdf = node(soil, 'BSDF_PRINCIPLED')
    soil.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.9
    w = node(water, 'BSDF_PRINCIPLED')
    w.inputs['Base Color'].default_value = (0.03, 0.09, 0.11, 1)
    w.inputs['Roughness'].default_value = 0.08
    chains = {}
    for x, size in zip((-6.0, 0.0, 6.0), WIDTHS):
        placed, joints = chain(size, kits[size])
        objects = []
        for short, pos, psi in placed:
            ob = bpy.data.objects.new('%s_%s' % (size, short), lod0[size, short])
            ob.location = pos + Vector((x, 0, 0))
            ob.rotation_euler = (0, 0, psi)
            scene.collection.objects.link(ob)
            objects.append(ob)
        bpy.context.view_layer.update()
        check_joints(objects, [(a, b, p + Vector((x, 0, 0)), h) for a, b, p, h in joints], size)
        chains[size] = (x, placed)
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 6, 0))
    bpy.context.object.data.materials.append(soil)
    for d in bpy.context.object.data.uv_layers[0].data:
        d.uv *= 40
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(62), math.radians(40), 0)
    scene.collection.objects.link(sun)
    scene.world = bpy.data.worlds.new('w')
    scene.world.use_nodes = True
    bg = node(scene.world, 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.45, 0.6, 0.85, 1)
    bg.inputs['Strength'].default_value = 0.7
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32

    def shot(tag, eye, look, lens, size=(1600, 1000), ortho=None):
        if not tag.startswith(os.environ.get('CANAL_SHOTS', '')):
            return
        cam.location = eye
        cam.data.type = 'ORTHO' if ortho else 'PERSP'
        if ortho:
            cam.data.ortho_scale = ortho
        cam.data.lens = lens
        cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = os.path.join(OUT, 'preview_%s.png' % tag)
        bpy.ops.render.render(write_still=True)

    x, placed = chains['M']
    where = {short: (pos + Vector((x, 0, 0)), psi) for short, pos, psi in placed[:12]}
    xs = [p.x + cx for cx, pl in chains.values() for _, p, _ in pl]
    ys = [p.y for _, pl in chains.values() for _, p, _ in pl]
    mid = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2 + 0.5, 0))
    shot('all_top', mid + Vector((0, -0.01, 20)), mid, 50, (1700, 1300), ortho=max(max(xs) - min(xs) + 4, (max(ys) - min(ys) + 4) * 1.31))
    shot('all', mid + Vector((10.0, -13.0, 11.0)), mid, 35)
    # close-ups: (piece, point looked at and camera's offset from it, both in the piece's axes)
    for tag, short, at, off in (('tee', 'T', (0.15, 1.0, 0.04), (0.75, 0.2, 0.5)),
                                ('outlet', 'Outlet_R', (0.3, 0.5, 0.04), (0.95, -0.35, 0.45)),
                                ('start', 'Start', (0.0, 0.78, 0.07), (0.36, 0.42, 0.30)),
                                ('bridge', 'Bridge_1', (0.0, 0.62, 0.07), (0.55, 0.75, 0.42))):
        base, psi = where[short]
        c, s = math.cos(psi), math.sin(psi)
        turned = lambda v: Vector((v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]))
        target = base + turned(at)
        shot(tag, target + turned(off), target, 30, (1280, 900))
        if tag == 'start':
            behind = base + turned((0.0, 0.2, 0.05))
            shot('start_back', behind + turned((0.35, -0.6, 0.35)), behind, 35, (1280, 900))
        if tag == 'bridge':
            mid_of = base + turned((0.0, 0.5, 0.05))
            shot('bridge_top', mid_of + Vector((0, -0.01, 3)), mid_of, 50, (1280, 900), ortho=2.4)
            shot('bridge_close', mid_of + turned((-0.20, -0.55, 0.30)), mid_of + turned((0.0, -0.22, 0.02)), 30, (1280, 900))
            shot('bridge_side', mid_of + turned((-1.15, 0.05, 0.55)), mid_of, 35, (1280, 900))
    # the adapters and car crossings: one run from S up to L and back
    run = [('S', 'Start'), ('S', 'Widen'), ('M', 'Straight_1'), ('M', 'Widen'), ('L', 'Straight_1'), ('L', 'CarBridge'),
           ('L', 'Narrow'), ('M', 'CarBridge'), ('M', 'Narrow'), ('S', 'CarBridge'), ('S', 'End')]
    pos, psi = Vector((12.0, 0.0, 0.0)), 0.0
    objects, joints, spots = [], [], {}
    for i, (size, short) in enumerate(run):
        ob = bpy.data.objects.new('run_%s_%s' % (size, short), lod0[size, short])
        ob.location = pos
        scene.collection.objects.link(ob)
        objects.append(ob)
        spots.setdefault((size, short), pos.copy())
        if i:
            joints.append((i - 1, i, pos.copy(), psi))
        ends = kits[size][short].ends()
        if len(ends) > 1:
            pos = pos + ends[1][0]
    bpy.context.view_layer.update()
    check_joints(objects, joints, 'S-L-S')
    mid = Vector((12.0, pos.y / 2, 0.0))
    shot('new_run', mid + Vector((0, -0.01, 20)), mid, 50, (600, 1700), ortho=pos.y + 2.0)
    at = spots['L', 'CarBridge']
    target = at + Vector((0.0, 1.5, 0.05))
    shot('new_car', target + Vector((3.2, -2.4, 2.0)), target, 35, (1600, 1000))
    shot('new_car_side', target + Vector((2.6, 0.0, 0.55)), target, 40, (1600, 800))
    target = at + Vector((0.05, 0.42, 0.08))
    shot('new_car_close', target + Vector((0.28, -0.36, 0.22)), target, 30, (1280, 900))
    target = spots['M', 'Widen'] + Vector((0.0, 0.5, 0.05))
    shot('new_adapter', target + Vector((0.95, -0.85, 0.95)), target, 35, (1280, 900))
    target = spots['S', 'Widen'] + Vector((0.1, 0.5, 0.05))
    shot('new_adapter_close', target + Vector((0.30, -0.30, 0.30)), target, 30, (1280, 900))
    for tag, size in (('new_start_s', 'S'), ('new_start_m', 'M'), ('new_start_l', 'L')):
        cx, pl = chains[size]
        mouth = pl[0][1] + Vector((cx, 0.465, 0.065))
        shot(tag, mouth + Vector((0.10, 0.34, 0.17)), mouth, 45, (900, 700))
    base = placed[-1]
    end_at = base[1] + Vector((x, 0, 0))
    c, s = math.cos(base[2]), math.sin(base[2])
    turned = lambda v: Vector((v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]))
    target = end_at + turned((0, 0.45, 0.04))
    shot('end', target + turned((0.7, 0.9, 0.65)), target, 30, (1280, 900))


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    os.makedirs(OUT, exist_ok=True)
    mats = (material('Graben_Ground'), material('Canal_Water'), material('Canal_Pipe'), material('Canal_PipeShade'),
            material('Canal_Dark'))
    listing, lod0, kits = [], {}, {}
    for size, short, piece in pieces():
        name = 'GZ_Canal_%s_%s' % (size, short)
        objs = [build(piece, '%s_LOD%d' % (name, lod), lod, mats) for lod in range(3)]
        objs.append(build(piece, 'UTM_' + name, 2, mats, collider=True))
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'},
                                 use_mesh_modifiers=True, mesh_smooth_type='OFF', add_leaf_bones=False, bake_anim=False,
                                 path_mode='AUTO')
        top = max(v.co.z for o in objs for v in o.data.vertices)
        tris = [len(o.data.polygons) for o in objs]
        print('CANAL %s tris %s top %.3f' % (name, tris, top))
        assert top <= TOP + 1e-4 or short in ('Start', 'Bridge_1', 'CarBridge'), (name, top)
        lod0[size, short] = objs[0].data
        kits.setdefault(size, {})[short] = piece
        listing.append(dict(name=name, width=WIDTHS[size], tris=tris, materials=[m.name for m in objs[0].data.materials],
                            ends=[dict(pos=[round(c, 5) for c in p], heading=round(math.degrees(a), 3)) for p, a in piece.ends()]))
        for o in objs:
            bpy.data.objects.remove(o)
    with open(os.path.join(HERE, 'canal_pieces.json'), 'w') as f:
        json.dump(listing, f, indent=1)
    if 'preview' in ARGS[1:]:
        preview(mats, lod0, kits)


main()
