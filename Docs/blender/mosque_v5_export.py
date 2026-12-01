"""Mosque_01 v5 -> FBX: LOD0..3, trimesh collider and the lighting package. Saves no .blend.

    blender --factory-startup -b <...>\\mosque_v5_baked.blend --python mosque_v5_export.py -- <out.fbx>

Windows and glass are not exported: the prefab uses its own window children (glass from vanilla assets).
Lighting (replaces mosque_lighting.py for v5). The .xob.meta needs "GenerateBSP 1" in every platform's
Common block, or the model gets no room data (no BSP3 chunk) at all. Tested in Workbench on 2026-12-01:
the room tree is built from BSP_ objects only; BSP_ is read as solid material, so it must be hollow walls with an
opening exactly the size of each portal; separate room prisms, a closed solid shell or oversized openings leak.
No PRTVOL_ objects. The tree may be 32 deep at most, so the shell cannot follow the dome's curve.
Window portals are placed from matrix_basis: matrix_world of the hidden panes had put all 35 at the origin.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Euler

OUT = sys.argv[sys.argv.index("--") + 1]
SECTIONS = ("Plaster", "Stone", "Paint", "Wood", "Gold", "Carpet", "Rib", "Roof", "Trim", "Dome", "Interior", "Floor")
LODS = ((1, 0.50, False), (2, 0.25, True), (3, 0.10, True))      # level, share of LOD0 triangles, drop small trim

src = bpy.data.objects["Mosque_LOD0"]
coll = bpy.context.scene.collection


def link(ob):
    coll.objects.link(ob)
    return ob


# ---------------------------------------------------------------- one clean copy of the mesh with engine slot names
base = src.data.copy()
names = [m.name for m in base.materials]
for i, name in enumerate(names):
    if not name.startswith("MOS_"):
        raise SystemExit("unexpected material " + name)
    label = name[4:].capitalize()
    assert label in SECTIONS, name
    mat = bpy.data.materials.new("Mosque_01_" + label)
    assert mat.name == "Mosque_01_" + label
    base.materials[i] = mat                                    # empty materials: no texture paths in the FBX
white = base.color_attributes
for name in [a.name for a in white]:                     # by name: removing shifts the other references
    white.remove(white[name])
col = white.new("Col", 'BYTE_COLOR', 'CORNER')
for d in col.data:
    d.color = (1.0, 1.0, 1.0, 1.0)
assert [u.name for u in base.uv_layers] == ["UVMap"]

bm = bmesh.new()
bm.from_mesh(base)
bm.normal_update()
seen, doubled, backed = {}, [], 0
for f in bm.faces:
    key = tuple(sorted(tuple(round(c, 4) for c in v.co) for v in f.verts))
    other = seen.setdefault(key, f)
    if other is f:
        continue
    if other.normal.dot(f.normal) > 0:                         # same side twice: z-fighting. Back to back stays.
        doubled.append(f)
    else:
        backed += 1
bmesh.ops.delete(bm, geom=doubled, context='FACES_ONLY')


def open_drains(bm):
    """The roof drains as built have outward-facing shaft walls (the engine looks straight through them), a floor, and a
    capped pipe below. Turn the walls inward, join shaft and pipe with a funnel and an inner tube, and open the outlet.
    Done here and not in mosque_v5_detail.py so the baked textures stay as they are: new faces borrow the dark UVs of
    the shaft wall."""
    uv = bm.loops.layers.uv["UVMap"]
    detail = bm.faces.layers.int.get("detail")
    k22 = 1.0 / math.cos(math.radians(22.5))

    def around(centre, axis, radius, angles, u):
        v = axis.cross(u)
        return [bm.verts.new(centre + (u * math.cos(t) + v * math.sin(t)) * radius) for t in angles]

    def face(verts, towards, material, dark):
        f = bm.faces.new(verts)
        f.normal_update()
        if f.normal.dot(towards - f.calc_center_median()) < 0:
            f.normal_flip()
        f.material_index, f.smooth = material, False
        f[detail] = 1
        for loop, value in zip(f.loops, dark * 3):
            loop[uv].uv = value

    def tube(a, b, material, dark, axis_point):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            quad = [a[i], a[j], b[j], b[i]]
            middle = sum((v.co for v in quad), Vector()) / 4
            face(quad, axis_point(middle), material, dark)

    for corner in (157.5, 22.5, 247.5, 292.5):
        a = math.radians(corner + 1.875)
        c = Vector((9.98 * math.cos(a), 9.98 * math.sin(a), 0))
        off = lambda co: math.hypot(co.x - c.x, co.y - c.y)
        near = [f for f in bm.faces if all(off(v.co) < 0.135 and 5.65 < v.co.z < 6.11 for v in f.verts)]
        walls = [f for f in near if all(abs(off(v.co) - 0.125) < 0.002 for v in f.verts)
                 and min(v.co.z for v in f.verts) < 5.81 and max(v.co.z for v in f.verts) > 6.09]
        closed = [f for f in near if all(abs(v.co.z - 5.80) < 0.002 and off(v.co) < 0.127 for v in f.verts)]
        cap = [f for f in near if all(abs(v.co.z - 5.72) < 0.002 and off(v.co) < 0.065 for v in f.verts)]
        assert len(walls) == 16 and closed and cap, ("drain not found", corner, len(walls), len(closed), len(cap))
        for f in walls:
            f.normal_update()
            if f.normal.dot(Vector((c.x, c.y, f.calc_center_median().z)) - f.calc_center_median()) < 0:
                f.normal_flip()
        dark, material = [l[uv].uv.copy() for l in walls[0].loops], walls[0].material_index
        bottom = sorted({v for f in walls for v in f.verts if v.co.z < 5.81},
                        key=lambda v: math.atan2(v.co.y - c.y, v.co.x - c.x))
        bmesh.ops.delete(bm, geom=closed + cap, context='FACES')
        angles = [math.atan2(v.co.y - c.y, v.co.x - c.x) for v in bottom]
        up, east = Vector((0, 0, 1)), Vector((1, 0, 0))
        neck = around(c + up * 5.72, up, 0.055, angles, east)
        deep = around(c + up * 5.32, up, 0.055, angles, east)
        axis_at = lambda q: Vector((c.x, c.y, q.z + 0.05))              # inward, and upward on the funnel
        tube(bottom, neck, material, dark, axis_at)
        tube(neck, deep, material, dark, lambda q: Vector((c.x, c.y, q.z)))
        face(deep, c + up * 9.0, material, dark)

        # the outlet at the walkway
        rad = Vector((math.cos(math.radians(corner)), math.sin(math.radians(corner)), 0))
        radius = (8.93 + 0.30) * k22
        start = rad * (radius + 0.16) + up * 0.99
        along = (rad * radius + up * 1.20 - start).normalized()
        end = [f for f in bm.faces if all((v.co - start).length < 0.065 and abs((v.co - start).dot(along)) < 0.004
                                           for v in f.verts)]
        assert end, ("outlet not found", corner)
        side = along.orthogonal().normalized()
        other = along.cross(side)
        turn = lambda v: math.atan2((v.co - start).dot(other), (v.co - start).dot(side))
        lip = sorted({v for f in end for v in f.verts if (v.co - start).length > 0.05}, key=turn)
        angles = [turn(v) for v in lip]
        bmesh.ops.delete(bm, geom=end, context='FACES_ONLY')
        inner = around(start, along, 0.048, angles, side)
        back = around(start + along * 0.16, along, 0.048, angles, side)
        for i in range(len(lip)):
            j = (i + 1) % len(lip)
            face([lip[i], lip[j], inner[j], inner[i]], start - along, material, dark)
        tube(inner, back, material, dark, lambda q: start + along * (q - start).dot(along))
        face(back, start - along, material, dark)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')


open_drains(bm)
bm.to_mesh(base)
bm.free()
for d in base.color_attributes["Col"].data:
    d.color = (1.0, 1.0, 1.0, 1.0)
print("EXP doubled faces removed", len(doubled), "| back-to-back pairs kept", backed)


def is_shaft(f):
    """Walls and floor of the roof drains: without them the roof would show holes."""
    c = f.calc_center_median()
    off = min(math.hypot(c.x - 9.98 * math.cos(math.radians(a + 1.875)), c.y - 9.98 * math.sin(math.radians(a + 1.875)))
              for a in (157.5, 22.5, 247.5, 292.5))
    return (5.7 < c.z < 6.11 and off < 0.14) or (5.3 < c.z <= 5.7 and off < 0.059)


def variant(name, drop_detail=False):
    me = base.copy()
    me.name = name
    if drop_detail:
        b = bmesh.new()
        b.from_mesh(me)
        detail = b.faces.layers.int.get("detail")
        bmesh.ops.delete(b, geom=[f for f in b.faces if f[detail] and not is_shaft(f)], context='FACES')
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
        b.to_mesh(me)
        b.free()
    for attr in ("detail", "Zone"):
        if attr in me.attributes:
            me.attributes.remove(me.attributes[attr])
    return link(bpy.data.objects.new(name, me))


def count(ob):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    ev.to_mesh_clear()
    return n


def dissolve(ob):
    d = ob.modifiers.new("dis", 'DECIMATE')
    d.decimate_type = 'DISSOLVE'
    d.angle_limit = math.radians(3)
    d.delimit = {'MATERIAL', 'UV'}


def triangulate(ob):
    t = ob.modifiers.new("tri", 'TRIANGULATE')
    t.min_vertices, t.quad_method, t.ngon_method = 4, 'BEAUTY', 'BEAUTY'


# triangles only: Enfusion breaks concave n-gons
lod0 = variant("Mosque_01_LOD0")
triangulate(lod0)
full = count(lod0)
objects = [lod0]
for level, share, drop in LODS:
    ob = variant("Mosque_01_LOD%d" % level, drop)
    dissolve(ob)
    now, goal = count(ob), full * share
    if now > goal:
        c = ob.modifiers.new("dec", 'DECIMATE')
        c.decimate_type, c.ratio, c.use_collapse_triangulate = 'COLLAPSE', goal / now, True
    triangulate(ob)
    objects.append(ob)

# collider: what is walkable or solid (no mouldings, sills, pipes, grates)
utm = variant("UTM_Mosque_01")
b = bmesh.new()
b.from_mesh(base)
detail = b.faces.layers.int.get("detail")
bmesh.ops.delete(b, geom=[f for f in b.faces if f[detail]], context='FACES')
bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
b.to_mesh(utm.data)
b.free()
utm.data.attributes.remove(utm.data.attributes["detail"])
dissolve(utm)
triangulate(utm)
objects.append(utm)
for ob in objects:
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    me.calc_loop_triangles()
    per = {}
    for t in me.loop_triangles:
        key = me.materials[t.material_index].name[10:]
        per[key] = per.get(key, 0) + 1
    assert max(per.values()) < 65000, per
    print("EXP", ob.name, len(me.loop_triangles), per)
    ev.to_mesh_clear()

# ---------------------------------------------------------------- lighting: sockets, portals, volumes
dummy = bpy.data.materials.new("dummyvolume_D3975B51F51E6BD5")


def socket(name, matrix, size):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type, e.empty_display_size = 'ARROWS', size
    link(e)
    e.matrix_world = matrix
    return e


def portal(number, matrix, w, h, material):
    me = bpy.data.meshes.new("PRT_%02d" % number)
    b = bmesh.new()
    quad = [b.verts.new((sx * w / 2, 0, sz)) for sx, sz in ((-1, h[0]), (1, h[0]), (1, h[1]), (-1, h[1]))]
    f = b.faces.new(quad)
    f.normal_update()
    if f.normal.y > 0:
        f.normal_flip()                                        # normal points into the building
    b.to_mesh(me)
    b.free()
    me.materials.append(bpy.data.materials.get(material) or bpy.data.materials.new(material))
    ob = link(bpy.data.objects.new("PRT_%02d" % number, me))
    ob.matrix_world = matrix
    return ob


HALL, DRUM = 8.71, 5.32                      # portal planes = side faces of the hall and drum volumes
lights = [socket("socket_door_ext_01", Matrix.Translation((0, HALL, 0.95)), 0.4)]
# the entrance portal keeps the shipped one's size: 2.45 x 3.035 m, from z 0.875
lights.append(portal(1, Matrix.Translation((0, HALL, 0.0)), 2.45, (0.875, 3.91), "PRT_195x182_A_EM_"))
number, body, drum, outward = 1, 0, 0, 0
for pane in sorted((o for o in bpy.data.objects if o.name.startswith(("Pane_Body_", "Pane_Drum_"))), key=lambda o: o.name):
    is_body = pane.name.startswith("Pane_Body")
    height = max(v.co.z for v in pane.data.vertices)
    m = pane.matrix_basis.copy()
    centre = m @ Vector((0, 0, height / 2))
    if not is_body:                              # out to the face of the drum volume
        radial = Vector((centre.x, centre.y, 0)).normalized()
        centre = radial * DRUM + Vector((0, 0, centre.z))
    matrix = Matrix.Translation(centre) @ m.to_3x3().to_4x4()
    if is_body:
        body += 1
        name, w, h, material = "socket_win1_%02d" % body, 1.35, 2.2, "PRT_130x182_ARCH_A_EM_"
    else:
        drum += 1
        name, w, h, material = "socket_win2_%02d" % drum, 0.9, 1.25, "PRT_70x142_A_EM_"
    lights.append(socket(name, matrix, 0.25))
    number += 1
    p = portal(number, matrix, w, (-h / 2, h / 2), material)
    lights.append(p)
    normal = matrix.to_3x3() @ p.data.polygons[0].normal
    outward += normal.dot(-matrix.translation) <= 0
    assert matrix.translation.xy.length > 4.5, ("portal near the axis", pane.name)
print("EXP sockets body", body, "drum", drum, "door 1 | portals", number, "facing outwards", outward)
assert outward == 0



WALL = 0.25                                   # thickness of the BSP walls
FLOOR, CEILING, TOP = 0.85, 5.68, 11.0        # ceiling surface is at 5.6; above 11 m the dome's skin curves inside the drum radius


def ring(bm, sides, apothem, z):
    """Corners of a regular polygon with one side facing +Y (the entrance, and the first drum window)."""
    k = apothem / math.cos(math.pi / sides)
    angles = (math.radians(90) + (2 * i + 1) * math.pi / sides for i in range(sides))
    return [bm.verts.new((k * math.cos(a), k * math.sin(a), z)) for a in angles]


def room(name, grow):
    """Closed shell of the whole interior: octagon hall, flat ceiling, 14-sided drum. grow = outer wall skin."""
    bm = bmesh.new()
    low = ring(bm, 8, HALL + grow, FLOOR - grow)
    high = ring(bm, 8, HALL + grow, CEILING + grow)
    neck = ring(bm, 14, DRUM + grow, CEILING + grow)
    top = ring(bm, 14, DRUM + grow, TOP + grow)
    bm.faces.new(low[::-1])
    bm.faces.new(top)
    for lo, hi in ((low, high), (neck, top)):
        for i in range(len(lo)):
            j = (i + 1) % len(lo)
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    edges = [bm.edges.get((r[i], r[(i + 1) % len(r)])) for r in (high, neck) for i in range(len(r))]
    bmesh.ops.triangle_fill(bm, edges=edges, use_beauty=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    assert all(len(e.link_faces) == 2 for e in bm.edges), "room shell is not closed"
    return solid(name, bm)


def solid(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(dummy)
    return link(bpy.data.objects.new(name, me))


def cut(target, cutter):
    m = target.modifiers.new("cut", 'BOOLEAN')
    m.operation, m.object, m.solver = 'DIFFERENCE', cutter, 'EXACT'
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


# BSP_01: outer skin minus the room minus one opening per portal, exactly the portal's size
bpy.context.view_layer.update()
portals = [o for o in lights if o.name.startswith("PRT_")]
walls = room("BSP_01", WALL)
cut(walls, room("cut_room", 0.0))
for p in portals:
    inward = (p.matrix_world.to_3x3() @ p.data.polygons[0].normal).normalized()
    corners = [p.matrix_world @ p.data.vertices[i].co for i in p.data.polygons[0].vertices]
    bm = bmesh.new()
    near = [bm.verts.new(c + inward * 0.03) for c in corners]
    far = [bm.verts.new(c - inward * 0.45) for c in corners]
    bm.faces.new(near[::-1])
    bm.faces.new(far)
    for i in range(4):
        bm.faces.new((near[i], near[(i + 1) % 4], far[(i + 1) % 4], far[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cut(walls, solid("cut_opening", bm))
walls.data.materials.clear()
walls.data.materials.append(dummy)
check = bmesh.new()
check.from_mesh(walls.data)
not_closed = sum(len(e.link_faces) != 2 for e in check.edges)
print("EXP BSP walls: openings", len(portals), "faces", len(check.faces), "open edges", not_closed)
check.free()
assert not_closed == 0
lights.append(walls)


def probe_box(name, apothem, z0, z1, turn, boxes_in_ring):
    side = 2 * apothem * math.tan(math.pi / (2 * boxes_in_ring))
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    for v in b.verts:
        v.co.x *= 2 * apothem
        v.co.y *= side
        v.co.z *= z1 - z0
    me = bpy.data.meshes.new(name)
    b.to_mesh(me)
    b.free()
    me.materials.append(dummy)
    ob = link(bpy.data.objects.new(name, me))
    ob.location, ob.rotation_euler = (0, 0, (z0 + z1) / 2), (0, 0, math.radians(turn))
    return ob


DOOR_SIDE = 8.55        # the entrance side of the hall stops short of the door leaves (at 8.68), or they render black
# the dome is a double shell, 34 cm or more apart: (height, radius) of probe volumes that stay in that gap.
# The importer wants 3 square face pairs (so the lowest end faces are exactly upright) and keeps at most 8 other
# planes per volume, hence 4 sloped faces at each end of a turned strip.
DOME = ((8.65, 5.40), (10.0, 5.40), (11.25, 4.92), (12.5, 4.10), (13.4, 3.10), (14.25, 1.00))
DOME_STRIPS = 7


def dome_strip(name, turn):
    half = DOME[0][1] * math.tan(math.pi / (2 * DOME_STRIPS))
    outline = [(-r, z) for z, r in DOME[::-1]] + [(r, z) for z, r in DOME]       # one vertical slice of the dome
    bm = bmesh.new()
    front = [bm.verts.new((x, -half, z)) for x, z in outline]
    back = [bm.verts.new((x, half, z)) for x, z in outline]
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((front[j], front[i], back[i], back[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = solid(name, bm)
    ob.rotation_euler = (0, 0, math.radians(turn))
    return ob


boxes = []
# Probe volumes. Whatever lies inside one gets the indoor probe, so none may reach an outdoor surface.
# n turned boxes make a 2n-sided polygon: hall and ceiling hole are octagons, the round drum takes 14 boxes.
for apothem, z0, z1, n in ((HALL, FLOOR, CEILING, 4), (4.5, 5.0, 6.2, 4), (DRUM, 5.58, 8.7, 14)):
    for i in range(n):
        box = probe_box("BOXVOL_%02d" % (len(boxes) + 1), apothem, z0, z1, i * 180.0 / n, n)
        if apothem == HALL and i * 180.0 / n == 90.0:          # this one runs from the back wall to the entrance
            for v in box.data.vertices:
                if v.co.x > 0:
                    v.co.x = DOOR_SIDE
        boxes.append(box)
for i in range(DOME_STRIPS):
    boxes.append(dome_strip("BOXVOL_%02d" % (len(boxes) + 1), i * 180.0 / DOME_STRIPS))
lights += boxes

bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
for o in objects + lights:
    o.hide_set(False)
    o.select_set(True)
bpy.context.view_layer.objects.active = lod0
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
print("EXP written", OUT, "objects", len(objects) + len(lights))
