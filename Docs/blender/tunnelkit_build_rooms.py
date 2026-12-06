"""TT dug rooms for a mujahideen / Taliban tunnel complex: structure only (platforms, niches, bays, pillars, walls), no props.
Extends tunnelkit_build_clear.py / _asym.py: same earth, openings (walk ring), joints and materials.

Run (headless):  blender --factory-startup -b --python Docs/blender/tunnelkit_build_rooms.py
  CL_OUT_DIR=<folder>  default Docs/blender/redesign_staging/rooms
  CL_ONLY=a,b          only rooms whose name contains one of these
In a live Blender:  ROOMS_NORUN = True ; exec(open(...).read())

Room space: X across, Y deep, Z up; floor at 0, centred. Walls 'S' (-Y), 'N' (+Y), 'W' (-X), 'E' (+X).
Names must start TT_Room_ and hold none of Straight / Curve_ / Turn / Dogleg / Slope / End (the catalog reads the kind off them).
"""
import math
import os

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
_name, __name__ = globals().get('__name__'), 'tt_lib'      # the asym builder must not run its own set
CL_NORUN = True
exec(open(os.path.join(ADDON, "Docs", "blender", "tunnelkit_build_asym.py"), encoding="utf-8").read(), globals())
__name__ = _name
OUT = os.environ.get("CL_OUT_DIR", os.path.join(ADDON, "Docs", "blender", "redesign_staging", "rooms"))

NOISE = 0.55          # share of the tunnels' wall roughness: dug rooms are trimmed more carefully, and niches stay readable
DOOR_LIP = 0.32       # a doorway's tube is thin this far behind the room's wall, further than the wall's roughness reaches


# ---------------------------------------------------------------------------------------------------------------------
# Solids

def block(lo, hi, bevel=0.0):
    bm = bmesh.new()
    box(bm, lo, hi)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    return bm


def cylinder(centre, radius, z0, z1, sides=14):
    bm = bmesh.new()
    low = [bm.verts.new((centre[0] + radius * math.cos(2 * math.pi * i / sides), centre[1] + radius * math.sin(2 * math.pi * i / sides), z0))
           for i in range(sides)]
    high = [bm.verts.new((v.co.x, v.co.y, z1)) for v in low]
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((low[i], low[j], high[j], high[i]))
    bm.faces.new(list(reversed(low)))
    bm.faces.new(high)
    return bm


def arched(wall_point, into, width, z0, height, depth, steps=8):
    """A niche or doorway with a round head: wall_point on the wall's face (z ignored), 'into' the way into the earth. Starts
    0.1 m inside the room so it cuts cleanly through a rounded or lumpy face"""
    into = Vector(into).normalized()
    across = into.cross(Z).normalized()
    r = width / 2
    spring = max(z0 + 0.05, z0 + height - r)
    outline = [(-r, z0), (r, z0)]
    outline += [(r * math.cos(math.pi * i / steps), spring + min(r, height) * math.sin(math.pi * i / steps)) for i in range(steps + 1)]
    bm = bmesh.new()
    rings = []
    for d in (-0.1, depth):
        base = Vector((wall_point[0], wall_point[1], 0)) + into * d
        rings.append([bm.verts.new(base + across * x + Z * z) for x, z in outline])
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    return bm


def collapse_slivers(bm, height=0.006):
    """Needle triangles (a platform's edge a few mm off a rounded wall) turn into doubled faces when refine halves them: each one's
    tip is welded into its long edge, which keeps the mesh closed"""
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    for _ in range(12):
        bmesh.ops.dissolve_degenerate(bm, dist=0.003, edges=bm.edges[:])
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')
        used, jobs = set(), []
        for f in bm.faces:
            e = max(f.edges, key=lambda e: e.calc_length())
            if 2 * f.calc_area() / max(e.calc_length(), 1e-9) >= height:
                continue
            tip = next(v for v in f.verts if v not in e.verts)
            near = {tip, e.verts[0], e.verts[1]}
            if near & used:
                continue
            used |= near
            jobs.append((e, tip))
        if not jobs:
            break
        weld = {}
        for e, tip in jobs:
            a, b = e.verts
            along = b.co - a.co
            k = min(max((tip.co - a.co).dot(along) / along.length_squared, 0.02), 0.98)
            _, new = bmesh.utils.edge_split(e, a, k)
            weld[new] = tip
        bmesh.ops.weld_verts(bm, targetmap=weld)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method='BEAUTY', ngon_method='BEAUTY')


def refine(bm):
    """Replaces the tunnels' refine for this builder: the slivers are cleared between the halvings too"""
    for _ in range(8):
        long = [e for e in bm.edges if e.calc_length() > REFINE and any(f.material_index == MAT_EARTH for f in e.link_faces)]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
        collapse_slivers(bm, 0.004)


_kit_roughen = roughen


def roughen(bm, keep, cls, scale=1.0):
    """The kit's roughening, held back where it would fold a triangle over: at a niche's edge the triangles are smaller than the
    push, and a folded one shows as a wrongly lit splinter"""
    bm.normal_update()
    before = {v: v.co.copy() for v in bm.verts}
    facing = {f: f.normal.copy() for f in bm.faces}
    _kit_roughen(bm, keep, cls, scale)
    moved = {v: v.co - before[v] for v in bm.verts}
    held = {v for v, m in moved.items() if m.length < 1e-6}        # joints and the like stay where the kit left them
    for _ in range(30):
        bm.normal_update()
        folded = {v for f in bm.faces if f.calc_area() > 1e-7 and f.normal.dot(facing[f]) < 0.35 for v in f.verts}
        if not folded:
            break
        # even the push out with the neighbours': pulling one vertex back alone leaves it standing proud as a blade
        spread = (folded | {e.other_vert(v) for v in folded for e in v.link_edges}) - held
        even = {v: moved[v].lerp(sum((moved[e.other_vert(v)] for e in v.link_edges), Vector()) / len(v.link_edges), 0.6)
                for v in spread if v.link_edges}
        for v, m in even.items():
            moved[v] = m
            v.co = before[v] + m
    bm.normal_update()


class Room:
    def __init__(self, name):
        self.name = name
        self.cuts, self.adds, self.late, self.doors = [], [], [], []

    def cut(self, bm):
        """Air"""
        self.cuts.append(bm)

    def add(self, bm):
        """Earth left standing (platforms, pillars, walls)"""
        self.adds.append(bm)

    def cut_late(self, bm):
        """Air cut out of the standing earth too (pot holes, firing slits)"""
        self.late.append(bm)

    def hall(self, w, d, h, r=0.35):
        self.size = (w, d, h, r)
        self.cut(block((-w / 2, -d / 2, 0), (w / 2, d / 2, h), r))

    def door(self, side, along):
        w, d, _, _ = self.size
        out, base = {'S': (Vector((0, -1, 0)), Vector((along, -d / 2, 0))), 'N': (Vector((0, 1, 0)), Vector((along, d / 2, 0))),
                     'E': (Vector((1, 0, 0)), Vector((w / 2, along, 0))), 'W': (Vector((-1, 0, 0)), Vector((-w / 2, along, 0)))}[side]
        self.doors.append((base, out))

    def build(self):
        piece = Piece(self.name, 'S')
        piece.noise = NOISE
        ring_in = ring_profile('S')
        reach = self.size[3] + 0.25
        for base, out in self.doors:
            hole = bmesh.new()
            prism(hole, [(base - out * reach, out), (base + out * (SHELL + 0.3), out)], [(x, max(z, 0.0)) for x, z in offset(ring_in, 0.04)])
            self.cuts.append(hole)
        # the shell: a box of earth round all the air
        points = [v.co.copy() for bm in self.cuts[:len(self.cuts) - len(self.doors)] for v in bm.verts]
        lo = [min(p[i] for p in points) - SHELL for i in range(3)]
        hi = [max(p[i] for p in points) + SHELL for i in range(3)]
        obj = to_object(block(lo, hi), self.name + '_tmp_shell')
        helpers = []
        for op, solids in (('DIFFERENCE', self.cuts), ('UNION', self.adds), ('DIFFERENCE', self.late)):
            for bm in solids:
                other = to_object(bm, self.name + '_tmp_part')
                helpers.append(other)
                m = obj.modifiers.new('b', 'BOOLEAN')
                m.operation = op
                m.solver = 'EXACT'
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
        for base, out in self.doors:       # the doorway: a short tunnel from the wall's face to the joint, with the tunnels' UVs
            end = base + out * (SHELL + 0.6)
            # Thin behind the wall: the tube's full skin stuck out through the roughened wall, in the outside (terrain) material
            # that shows bright underground. Its last section starts where the room's earth ends, so only that is "outside"
            depths = (0.0, DOOR_LIP, DOOR_LIP + 0.02, SHELL, SHELL + 0.6)
            lip, full = offset(ring_in, 0.08), offset(ring_in, SHELL)
            sweep(piece.bm, [(base + out * d, out) for d in depths], [ring_in] * 5, [lip, lip, full, full, full], mat=MAT_EARTH,
                  us=[d - (SHELL + 0.6) for d in depths])
            piece.socket(end, out)
        return piece


# ---------------------------------------------------------------------------------------------------------------------
# The rooms

def sleeping():
    """Dormitory: raised earth sleeping platforms along both long walls, an aisle between, lamp niches over them"""
    r = Room('TT_Room_Sleeping')
    r.hall(4.4, 7.0, 2.7, 0.45)
    r.add(block((-2.3, -2.7, -0.1), (-1.05, 2.7, 0.42), 0.06))
    r.add(block((1.05, -2.7, -0.1), (2.3, 1.05, 0.42), 0.06))      # shorter: leaves the side door free
    for y in (-1.8, 0.0, 1.8):
        r.cut(arched((-2.2, y), (-1, 0, 0), 0.34, 1.15, 0.38, 0.24))
    for y in (-1.8, -0.1):
        r.cut(arched((2.2, y), (1, 0, 0), 0.34, 1.15, 0.38, 0.24))
    r.door('S', 0.0)
    r.door('E', 2.2)
    return r


def armory():
    """Weapons and ammunition store: one guarded entrance, deep bays between earth piers (raised floors against damp), a long
    carved bench"""
    r = Room('TT_Room_Armory')
    r.hall(5.2, 4.8, 2.5, 0.3)
    for x in (-1.65, 0.0, 1.65):                       # bays in the back wall
        r.cut(arched((x, 2.4), (0, 1, 0), 1.25, 0.0, 2.2, 1.3))
        r.add(block((x - 0.7, 2.45, -0.1), (x + 0.7, 3.8, 0.16), 0.03))
    for y in (-1.0, 0.75):                             # and in the left one
        r.cut(arched((-2.6, y), (-1, 0, 0), 1.25, 0.0, 2.2, 1.3))
        r.add(block((-4.0, y - 0.7, -0.1), (-2.65, y + 0.7, 0.16), 0.03))
    r.add(block((2.05, -0.9, -0.1), (2.7, 2.1, 0.75), 0.05))      # bench along the right wall
    r.door('S', 1.2)
    return r


def shura():
    """Council / command room: a low dais over the back, two pillars left standing to carry the roof, niches, a side alcove with
    a table-high ledge (radio, maps)"""
    r = Room('TT_Room_Shura')
    r.hall(6.4, 6.0, 2.8, 0.4)
    r.add(block((-3.3, 0.0, -0.1), (3.3, 3.1, 0.2), 0.05))
    for x in (-1.45, 1.45):
        r.add(block((x - 0.33, -0.55, -0.1), (x + 0.33, 0.11, 2.9), 0.12))
    for x in (-1.5, 0.0, 1.5):
        r.cut(arched((x, 3.0), (0, 1, 0), 0.5, 1.15, 0.65, 0.28))
    r.cut(block((2.9, 0.7, 0.2), (4.4, 2.5, 2.15), 0.2))          # the radio alcove
    r.add(block((3.85, 0.6, 0.1), (4.5, 2.6, 0.95), 0.04))
    r.cut(arched((4.4, 1.6), (1, 0, 0), 0.45, 1.25, 0.5, 0.25))
    r.door('S', -1.6)
    r.door('W', -1.6)
    return r


def prayer():
    """Prayer room: an arched mihrab niche in the back wall (turn the piece so it faces Mecca, about west-south-west here), a
    raised floor with a strip by the doors for shoes, shelves for books"""
    r = Room('TT_Room_Prayer')
    r.hall(6.0, 4.4, 2.7, 0.3)
    r.add(block((-3.1, -0.9, -0.1), (3.1, 2.3, 0.15), 0.04))
    r.cut(arched((0.0, 2.2), (0, 1, 0), 1.05, 0.15, 1.9, 0.65))
    for x in (-1.9, 1.9):
        r.cut(block((x - 0.4, 2.05, 1.2), (x + 0.4, 2.45, 1.55), 0.04))
    r.door('S', -1.8)
    r.door('S', 1.8)
    return r


def kitchen():
    """Kitchen: a raised hearth with two pot holes and fire mouths, a tandoor pit in its own plinth, a blind smoke shaft over the
    fires, a cool recess for water jars"""
    r = Room('TT_Room_Kitchen')
    r.hall(4.4, 4.0, 2.5, 0.3)
    r.add(block((-1.9, 1.2, -0.1), (0.5, 2.1, 0.55), 0.06))                     # hearth
    for x in (-1.35, -0.25):
        r.cut_late(cylinder((x, 1.62), 0.2, 0.25, 0.8))                          # pot holes
        r.cut_late(arched((x, 1.2), (0, 1, 0), 0.3, 0.05, 0.32, 0.45))           # fire mouths, under the pots
    r.add(block((0.95, 0.95, -0.1), (2.3, 2.1, 0.36), 0.12))                   # tandoor plinth
    r.cut_late(cylinder((1.55, 1.5), 0.33, -0.12, 0.6))
    r.cut(cylinder((-0.8, 1.55), 0.22, 2.2, 4.4))                              # smoke shaft, closed at the top
    r.cut(arched((2.2, -0.7), (1, 0, 0), 1.2, 0.0, 1.25, 0.6))                 # water jars
    r.door('S', -0.9)
    r.door('W', -0.7)
    return r


def cells():
    """Holding cells: a guard's gallery with three small cells behind narrow openings, high enough to walk through standing
    (bars or doors are props)"""
    r = Room('TT_Room_Cells')
    r.hall(7.4, 2.6, 2.5, 0.25)
    for x in (-2.35, 0.0, 2.35):
        r.cut(arched((x, 1.3), (0, 1, 0), 1.1, 0.0, 2.15, 0.55))                # through a 0.45 m wall
        r.cut(block((x - 0.9, 1.75, 0), (x + 0.9, 3.55, 2.25), 0.25))
    r.door('S', -2.4)
    r.door('E', 0.0)
    return r


def guardpost():
    """Guard post / ambush chamber: a wall across the room with two firing slits and one way round it. Whoever comes in from 'S'
    faces the slits; the defenders' door is behind the wall. No straight line from door to door"""
    r = Room('TT_Room_Guardpost')
    r.hall(5.2, 5.2, 2.5, 0.3)
    r.add(block((-2.75, -0.1, -0.1), (1.15, 0.4, 2.6), 0.08))                   # the wall; the way round it on the right
    for x in (-1.75, -0.35):
        for part in (block((x - 0.28, -0.3, 1.38), (x + 0.28, 0.62, 1.54)),      # the slit
                     block((x - 0.4, 0.22, 1.28), (x + 0.4, 0.62, 1.68), 0.03)):  # widening on the defenders' side
            r.cut_late(part)
    r.cut(arched((-2.6, 1.5), (-1, 0, 0), 1.0, 0.45, 0.8, 0.55))                # ready ammunition behind the wall
    r.door('S', -1.2)
    r.door('N', -1.2)
    return r


ROOMS = [sleeping, armory, shura, prayer, kitchen, cells, guardpost]


def run_rooms():
    for make in ROOMS:
        room = make()
        if ONLY and not any(s in room.name for s in ONLY):
            continue
        export(room.build())
    print('exported', flush=True)


if not globals().get('ROOMS_NORUN'):
    run_rooms()
