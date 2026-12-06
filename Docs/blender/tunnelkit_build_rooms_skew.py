"""Irregular TT dug rooms: no right angles, three or four openings at their own angles. Structure only, no props.
Extends tunnelkit_build_rooms.py (same earth, walk-ring openings, joints, materials).

Run (headless):  blender --factory-startup -b --python Docs/blender/tunnelkit_build_rooms_skew.py
  CL_OUT_DIR=<folder>  default Docs/blender/redesign_staging/rooms_skew
  CL_ONLY=a,b          only rooms whose name contains one of these
In a live Blender:  SKEW_NORUN = True ; exec(open(...).read())

A room is a plan outline (corners counter-clockwise, metres). Wall i runs from corner i to corner i+1; an opening sits on a
wall and leaves square to it, so its heading is the wall's. Walls with an opening need 2.4 m or more.
The catalog reads each opening's heading from its memory point (GZ_TunnelCatalog.c).
"""
import math
import os

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
_name = globals().get('__name__')
ROOMS_NORUN = True
exec(open(os.path.join(ADDON, "Docs", "blender", "tunnelkit_build_rooms.py"), encoding="utf-8").read(), globals())
__name__ = _name
OUT = os.environ.get("CL_OUT_DIR", os.path.join(ADDON, "Docs", "blender", "redesign_staging", "rooms_skew"))


def inset(corners, d):
    """The outline pushed out by d (negative: in)"""
    return [Vector((x, y)) for x, y in offset([tuple(c) for c in corners], d)]


def extrude(corners, z0, tops, bevel=0.0, crown=None, mat=MAT_EARTH):
    """A solid on a plan outline: flat bottom at z0, a top height per corner (or one for all), 'crown' = (x, y, z) a high or low
    point in the top. bevel rounds the wall corners and the wall-to-top edges"""
    n = len(corners)
    if not isinstance(tops, (list, tuple)):
        tops = [tops] * n
    bm = bmesh.new()
    low = [bm.verts.new((x, y, z0)) for x, y in corners]
    high = [bm.verts.new((x, y, tops[i])) for i, (x, y) in enumerate(corners)]
    walls = [bm.faces.new((low[i], low[(i + 1) % n], high[(i + 1) % n], high[i])) for i in range(n)]
    bm.faces.new(list(reversed(low)))
    if crown:
        tip = bm.verts.new(crown)
        for i in range(n):
            bm.faces.new((high[i], high[(i + 1) % n], tip))
    else:
        bm.faces.new(high)
    for f in bm.faces:
        f.material_index = mat
    if bevel > 0:
        edges = [e for e in bm.edges if any(f in walls for f in e.link_faces)
                 and not (e.verts[0] in low and e.verts[1] in low)]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


class SkewRoom(Room):
    def add(self, bm):
        """Earth left standing. Each piece's top and foot a few mm off the others': faces lying in one plane make the boolean
        leave holes"""
        k = len(self.adds) + 1
        for v in bm.verts:
            v.co.z += 0.0023 * k if v.co.z > 0 else -0.0071 * k
        self.adds.append(bm)

    def outline(self, corners, heights, crown=None, r=0.35):
        """The room's air"""
        self.corners = [Vector(c) for c in corners]
        self.height = max(heights) if crown is None else max(max(heights), crown[2])
        self.r = r
        self.cut(extrude(corners, 0.0, list(heights), r, crown))
        self.air = [tuple(c) for c in corners]

    def wall(self, i):
        a, b = self.corners[i], self.corners[(i + 1) % len(self.corners)]
        along = (b - a).normalized()
        return a, b, along, Vector((along.y, -along.x))      # the last: out of the room

    def on_wall(self, i, t, out=0.0):
        a, b, _, n = self.wall(i)
        p = a.lerp(b, t) + n * out
        return Vector((p.x, p.y, 0))

    def opening(self, i, t=0.5):
        a, b, _, n = self.wall(i)
        assert (b - a).length >= 2.4, (self.name, i, 'wall too short for an opening', (b - a).length)
        self.doors.append((self.on_wall(i, t), Vector((n.x, n.y, 0))))

    def niche(self, i, t, width=0.36, z0=1.15, height=0.4, depth=0.25):
        _, _, _, n = self.wall(i)
        self.cut(arched(self.on_wall(i, t), (n.x, n.y, 0), width, z0, height, depth))

    def strip(self, i, t0, t1, deep, into=0.15):
        """The plan of a strip along wall i, from the room's side into the earth"""
        a, b, _, n = self.wall(i)
        p, q = a.lerp(b, t0), a.lerp(b, t1)
        return [p - n * deep, p + n * into, q + n * into, q - n * deep]

    def ledge(self, i, t0, t1, deep, height, bevel=0.06):
        """A platform left standing along a wall"""
        pts = ccw_plan(self.strip(i, t0, t1, deep))
        self.add(extrude(pts, -0.1, height, bevel))

    def recess(self, i, t, width, deep, height, floor=0.0, flare=0.0):
        """A bay dug out of a wall, wider at the back by flare"""
        a, b, along, n = self.wall(i)
        c = a.lerp(b, t)
        pts = [c - along * width / 2 - n * 0.15, c + along * width / 2 - n * 0.15,
               c + along * (width / 2 + flare) + n * deep, c - along * (width / 2 + flare) + n * deep]
        self.cut(extrude(ccw_plan(pts), floor + 0.0019 * len(self.cuts), height - 0.0037 * len(self.cuts), 0.22))

    def pillar(self, corners, top=None, bevel=0.18):
        self.add(extrude(ccw_plan([Vector(c) for c in corners]), -0.1, top or self.height + 0.15, bevel))

    def slab(self, p0, p1, thick, z0=-0.1, top=None, bevel=0.1):
        """A wall left standing between two plan points"""
        p0, p1 = Vector(p0), Vector(p1)
        along = (p1 - p0).normalized()
        n = Vector((along.y, -along.x)) * thick / 2
        self.add(extrude(ccw_plan([p0 + n, p1 + n, p1 - n, p0 - n]), z0, top or self.height + 0.15, bevel))

    def slit(self, p0, p1, thick, along_wall, z=1.46):
        """A firing slit through the wall p0-p1, 'along_wall' metres from p0; widening on the side of p0->p1's left"""
        p0, p1 = Vector(p0), Vector(p1)
        along = (p1 - p0).normalized()
        left = Vector((-along.y, along.x))
        c = p0 + along * along_wall
        for half, front, back, z0, z1 in ((0.28, -thick / 2 - 0.2, thick / 2 + 0.2, z - 0.08, z + 0.08),
                                          (0.42, 0.02, thick / 2 + 0.2, z - 0.18, z + 0.22)):
            pts = [c - along * half + left * front, c + along * half + left * front,
                   c + along * half + left * back, c - along * half + left * back]
            self.cut_late(extrude(ccw_plan(pts), z0, z1))

    def build(self):
        piece = Piece(self.name, 'S')
        piece.noise = NOISE
        ring_in = ring_profile('S')
        shell = inset(self.corners, SHELL)
        # recesses and shafts reach past the outline: the shell goes round them too
        extra = [v.co.copy() for bm in self.cuts for v in bm.verts]
        top = max(max(p.z for p in extra), self.height) + SHELL
        boxes = []
        for bm in self.cuts[1:]:
            lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
            hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
            boxes.append((lo, hi))
        ends = []
        stuff = shell + [Vector((x, y)) for lo, hi in boxes for x in (lo[0] - SHELL, hi[0] + SHELL) for y in (lo[1] - SHELL, hi[1] + SHELL)]
        for base, out in self.doors:
            side = Vector((-out.y, out.x))
            # the joint stands clear of everything of the room's within the next piece's width
            reach = [(p - Vector((base.x, base.y))).dot(Vector((out.x, out.y))) for p in stuff
                     if abs((p - Vector((base.x, base.y))).dot(side)) < 2.2]
            length = max([SHELL + 0.6] + [d + 0.15 for d in reach])
            ends.append(base + out * length)
            hole = bmesh.new()
            prism(hole, [(base - out * (self.r + 0.25), out), (base + out * (length + 0.3), out)],
                  [(x, max(z, 0.0)) for x, z in offset(ring_in, 0.04)])
            self.cuts.append(hole)
        # the shell: the outline grown by the earth's thickness, plus a block round every recess. MAT_HIDDEN keeps its faces coarse
        solids = [extrude(shell, -SHELL, top, mat=MAT_HIDDEN)]
        for lo, hi in boxes:
            blk = bmesh.new()
            box(blk, [lo[0] - SHELL, lo[1] - SHELL, -SHELL + 0.003], [hi[0] + SHELL, hi[1] + SHELL, min(top, hi[2] + SHELL) - 0.003], mat=MAT_HIDDEN)
            solids.append(blk)
        for (base, out), end in zip(self.doors, ends):
            neck = bmesh.new()
            prism(neck, [(base + out * 0.05, out), (end - out * 0.003, out)], offset(ring_in, SHELL - 0.013), mat=MAT_HIDDEN)
            solids.append(neck)
        obj = to_object(solids[0], self.name + '_tmp_shell')
        helpers = []
        for op, parts in (('UNION', solids[1:]), ('DIFFERENCE', self.cuts), ('UNION', self.adds), ('DIFFERENCE', self.late)):
            for bm in parts:
                other = to_object(bm, self.name + '_tmp_part')
                helpers.append(other)
                m = obj.modifiers.new('b', 'BOOLEAN')
                m.operation = op
                m.solver = 'MANIFOLD'          # EXACT left slots open where a rounded corner met a bay
                m.object = other
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
        for o in helpers + [obj]:
            data = o.data
            bpy.data.objects.remove(o)
            bpy.data.meshes.remove(data)
        piece.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        collapse_slivers(piece.bm)
        uv_layers(piece.bm)
        for (base, out), end in zip(self.doors, ends):       # the doorway: a short tunnel from the wall's face to the joint
            length = (end - base).length
            sweep(piece.bm, [(base, out), (end, out)], ring_in, offset(ring_in, 0.1), mat=MAT_EARTH, us=[-length, 0.0])
            piece.socket(end, out)
        return piece


def ccw_plan(pts):
    area = sum(pts[i - 1].x * pts[i].y - pts[i].x * pts[i - 1].y for i in range(len(pts)))
    return list(pts) if area > 0 else list(reversed(pts))


# ---------------------------------------------------------------------------------------------------------------------
# The rooms

def crossroads():
    """Where several runs meet: a lopsided seven-sided chamber round an off-centre earth pillar, four ways out. The pillar and
    the angles keep one opening from seeing straight into another"""
    r = SkewRoom('TT_Room_Crossroads')
    r.outline([(-1.1, -3.3), (1.9, -2.8), (3.5, -0.4), (2.2, 2.5), (-0.6, 3.1), (-2.9, 1.7), (-3.2, -1.2)],
              [2.45, 2.55, 2.4, 2.6, 2.45, 2.35, 2.5], crown=(0.2, -0.1, 2.85))
    r.pillar([(-0.75, -0.55), (0.35, -0.8), (0.95, 0.25), (0.15, 0.95), (-0.7, 0.5)], bevel=0.22)
    r.niche(4, 0.5, 0.5, 1.1, 0.55, 0.3)
    r.niche(5, 0.3)
    r.niche(1, 0.82)
    r.opening(0, 0.5)
    r.opening(2, 0.52)
    r.opening(3, 0.5)
    r.opening(6, 0.55)
    return r


def commander():
    """Commander's room: a skewed chamber with a raised sitting floor in the sharp end, a sleeping nook dug off to one side, a
    deep map niche. Three ways out, one of them the way to slip off"""
    r = SkewRoom('TT_Room_Commander')
    r.outline([(-2.6, -2.5), (1.4, -3.0), (3.0, -0.3), (2.5, 2.4), (0.4, 3.4), (-2.9, 1.2)],
              [2.4, 2.5, 2.35, 2.2, 2.45, 2.55])
    r.pillar([(0.45, 3.6), (-0.25, 2.2), (0.9, 0.55), (3.25, 0.05), (2.7, 2.6)], top=0.2, bevel=0.05)       # the raised floor
    r.recess(5, 0.52, 2.3, 1.15, 1.9, floor=0.0, flare=0.12)                                                # sleeping nook
    a, b, along, n = r.wall(5)
    c = a.lerp(b, 0.52)
    r.pillar([c - along * 1.3 + n * 0.3, c + along * 1.3 + n * 0.3, c + along * 1.35 + n * 1.35, c - along * 1.35 + n * 1.35],
             top=0.4, bevel=0.06)
    r.niche(3, 0.5, 0.9, 0.85, 0.75, 0.45)
    r.niche(4, 0.2)
    r.niche(4, 0.42)
    r.opening(0, 0.45)
    r.opening(1, 0.5)
    r.opening(4, 0.68)
    return r


def barracks():
    """A bent dormitory dug round a corner of harder ground: sleeping platforms follow the crooked walls, three ways out. The bend
    hides one end from the other"""
    r = SkewRoom('TT_Room_Barracks')
    r.outline([(-5.0, -1.9), (-1.2, -2.5), (2.2, -1.2), (4.6, 2.1), (2.2, 3.8), (0.5, 1.5), (-1.9, 0.7), (-4.7, 1.0)],
              [2.35, 2.55, 2.45, 2.3, 2.4, 2.6, 2.45, 2.3], r=0.3)
    r.ledge(6, 0.04, 0.96, 0.95, 0.42)       # along the inner wall, west arm
    r.ledge(4, 0.27, 0.8, 0.95, 0.42)        # and the east arm
    r.ledge(1, 0.55, 0.97, 0.9, 0.42)        # outer wall, past the bend
    for i, t in ((6, 0.25), (6, 0.72), (4, 0.5), (1, 0.78)):
        r.niche(i, t, 0.34, 1.15, 0.36, 0.22)
    r.opening(7, 0.5)        # west end
    r.opening(0, 0.5)        # south
    r.opening(3, 0.5)        # far end
    return r


def ambush():
    """A fighting position: whoever comes in from the first opening faces a crooked wall with firing slits; the defenders come and
    go by the two openings behind it, and the only way past is the gap at one end"""
    r = SkewRoom('TT_Room_Ambush')
    r.outline([(-1.9, -3.4), (1.5, -3.2), (3.4, -0.6), (3.0, 2.3), (0.2, 3.6), (-2.6, 2.6), (-3.3, -0.5)],
              [2.45, 2.35, 2.55, 2.4, 2.5, 2.3, 2.45])
    p0, p1, p2 = (-3.35, -0.35), (-0.5, 0.25), (1.8, -0.15)
    r.slab(p0, p1, 0.55)
    r.slab(p1, p2, 0.55)
    r.slit(p0, p1, 0.55, 1.65)
    r.slit(p1, p2, 0.55, 1.2)
    r.niche(5, 0.5, 0.8, 0.45, 0.65, 0.45)        # ready ammunition
    r.niche(2, 0.7)
    r.opening(0, 0.5)
    r.opening(3, 0.55)
    r.opening(4, 0.5)
    return r


def cache():
    """Weapons cache: a squeezed chamber with bays dug off at odd angles, their floors raised against the damp, a low long bench.
    Three ways out"""
    r = SkewRoom('TT_Room_Cache')
    r.outline([(-1.6, -2.9), (1.7, -2.4), (3.2, 0.4), (1.4, 2.9), (-1.5, 2.3), (-3.1, -0.4)],
              [2.3, 2.45, 2.35, 2.5, 2.3, 2.4], r=0.3)
    for i, t, w, deep in ((3, 0.3, 1.15, 1.35), (3, 0.76, 0.95, 1.0), (5, 0.28, 1.1, 1.1), (5, 0.75, 1.0, 1.4), (1, 0.8, 0.9, 0.9)):
        r.recess(i, t, w, deep, 2.15, flare=0.18)
        a, b, along, n = r.wall(i)
        c = a.lerp(b, t)
        r.pillar([c - along * (w / 2 + 0.25) + n * 0.1, c + along * (w / 2 + 0.25) + n * 0.1,
                  c + along * (w / 2 + 0.35) + n * (deep + 0.15), c - along * (w / 2 + 0.35) + n * (deep + 0.15)], top=0.16, bevel=0.03)
    r.ledge(1, 0.06, 0.52, 0.55, 0.7, 0.05)
    r.opening(0, 0.5)
    r.opening(2, 0.5)
    r.opening(4, 0.5)
    return r


def aid():
    """Aid post: wounded lie on two raised beds in their own bays at different angles, a basin shelf and water-jar recess between.
    Three ways out, wide enough to carry a man through"""
    r = SkewRoom('TT_Room_Aid')
    r.outline([(-2.3, -2.6), (1.0, -3.1), (3.1, -1.0), (2.6, 1.9), (0.0, 3.0), (-3.0, 2.0), (-3.5, -0.4)],
              [2.4, 2.5, 2.45, 2.35, 2.55, 2.4, 2.35], crown=(-0.1, -0.2, 2.75))
    for i, t in ((4, 0.52), (2, 0.5)):
        a, b, along, n = r.wall(i)
        c = a.lerp(b, t)
        r.recess(i, t, 2.2, 0.95, 1.95, flare=0.08)
        r.pillar([c - along * 1.25 - n * 0.1, c + along * 1.25 - n * 0.1, c + along * 1.3 + n * 1.1, c - along * 1.3 + n * 1.1],
                 top=0.5, bevel=0.06)
        r.niche(i, t, 0.3, 1.1, 0.32, 1.15)
    r.niche(6, 0.5, 0.7, 0.8, 0.6, 0.4)
    r.opening(0, 0.5)
    r.opening(3, 0.5)
    r.opening(5, 0.5)
    return r


SKEW = [crossroads, commander, barracks, ambush, cache, aid]


def run_skew():
    for make in SKEW:
        room = make()
        if ONLY and not any(s in room.name for s in ONLY):
            continue
        export(room.build())
    print('exported', flush=True)


if not globals().get('SKEW_NORUN'):
    run_skew()
