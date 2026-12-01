"""Mosque_01 v5: detail pass inspired by the Meshy reference (2026-11-30).

Always starts from mosque_v4_baked.blend (never edited) and saves mosque_v5.blend, so a rerun does not stack.
Added geometry only, except the front steps, which are replaced by steps that wrap three sides of the porch:
window surrounds (hood moulding, keystone, imposts, sill, corbels), fuller pane frames, plinth course,
downpipes, roof and porch parapet lips, porch column bases / capitals / diamond inlays, separate roof material.
Every new face carries the face attribute "detail" (1 = leave out of the collider, 0 = walkable / solid).

Run in Blender (MCP or headless):  exec(open(r"<this file>", encoding="utf-8").read())
"""
import bpy, bmesh, math
from mathutils import Vector

DIR = r"D:\gronom\Auftraege\2016\GruppeAdler\Modding\bamiyan_highway\blender\mosque"
SRC, OUT = DIR + r"\mosque_v4_baked.blend", DIR + r"\mosque_v5.blend"

# existing geometry (mosque_rebuild.py)
A_O = 8.93                    # octagon wall, outer apothem
Z_SILL = 2.9
WIN_W, WIN_H, WIN_PITCH = 1.20, 2.05, 1.65
D_N, D_PHASE, D_W, D_H, D_ZS, R_DRUM = 14, 90.0, 0.75, 1.10, 6.52, 5.36
ROOF_A, ROOF_Z = 9.53, 6.10
PORCH_ROOF = (3.83, 8.68, 13.84, 4.52)          # half width, y back, y front, top z
SEG = 12
K22 = 1.0 / math.cos(math.radians(22.5))
Z = Vector((0, 0, 1))

bpy.ops.wm.open_mainfile(filepath=SRC, load_ui=False)
main = bpy.data.objects["Mosque_LOD0"]
me = main.data
names = [m.name for m in me.materials]
PLASTER, STONE, PAINT, RIB = (names.index(n) for n in ("MOS_PLASTER", "MOS_STONE", "MOS_PAINT", "MOS_RIB"))
# sections: each becomes its own MatPBRMulti with its own mask and UV sheet. New slots are only ever added.
for new_name in ("MOS_ROOF", "MOS_TRIM", "MOS_DOME"):
    if new_name not in [m.name for m in me.materials]:
        me.materials.append(bpy.data.materials.get(new_name) or bpy.data.materials.new(new_name))
ROOF, TRIM, DOME = ([m.name for m in me.materials].index(n) for n in ("MOS_ROOF", "MOS_TRIM", "MOS_DOME"))

bm = bmesh.new()
bm.from_mesh(me)
detail = bm.faces.layers.int.new("detail")
counts = {}


# ---------------------------------------------------------------- building blocks
def add(solid, mat, kind, collide=False, bevel=0.01):
    """Bevel the sharp edges of a closed solid and merge it into the mosque."""
    bmesh.ops.recalc_face_normals(solid, faces=solid.faces[:])
    if bevel:
        edges = [e for e in solid.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40)]
        bmesh.ops.bevel(solid, geom=edges, offset=bevel, offset_type='OFFSET', segments=1, affect='EDGES',
                        clamp_overlap=True, profile=0.5)
    verts = {v: bm.verts.new(v.co) for v in solid.verts}
    for f in solid.faces:
        nf = bm.faces.new([verts[v] for v in f.verts])
        nf.material_index = mat
        nf.smooth = False
        nf[detail] = 0 if collide else 1
    counts[kind] = counts.get(kind, 0) + 1
    solid.free()


def hexa(corners):
    """Closed box from 8 corners: 4 of the bottom loop, then the 4 above them."""
    s = bmesh.new()
    v = [s.verts.new(c) for c in corners]
    for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        s.faces.new([v[i] for i in q])
    return s


def box(x0, x1, y0, y1, z0, z1):
    return hexa([Vector((x, y, z)) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def face_frame(angle_deg):
    a = math.radians(angle_deg)
    rad = Vector((math.cos(a), math.sin(a), 0))
    return rad, Vector((-math.sin(a), math.cos(a), 0))


def on_wall(rad, tan, offset, zs):
    """P(x along the wall, depth from the axis, height above the sill)."""
    return lambda x, d, z: rad * d + tan * (offset + x) + Z * (zs + z)


def block(P, x0, x1, d0, d1, z0, z1, top_x=None):
    """Box on a wall; top_x=(x0, x1) makes a trapezoid (keystone, corbel)."""
    tx0, tx1 = top_x or (x0, x1)
    return hexa([P(x0, d0, z0), P(x1, d0, z0), P(x1, d1, z0), P(x0, d1, z0),
                 P(tx0, d0, z1), P(tx1, d0, z1), P(tx1, d1, z1), P(tx0, d1, z1)])


def arch_outline(w, h):
    """Open outline of an arched opening, from the bottom left jamb over the arch to the bottom right."""
    r = w / 2
    pts = [(-r, 0.0), (-r, h - r)]
    pts += [(r * math.cos(a), h - r + r * math.sin(a)) for a in (math.pi * (1 - k / SEG) for k in range(1, SEG))]
    pts += [(r, h - r), (r, 0.0)]
    return pts


def arch_ring(P, inner, outer, d0, d1, chamfer=0.018):
    """Moulding running up both jambs and over the arch, with a chamfered outer edge."""
    pi, po = arch_outline(*inner), arch_outline(*outer)
    s = bmesh.new()
    loops = []
    for pts, depth in ((pi, d0), (po, d0), (po, d1 - chamfer), (po, d1), (pi, d1)):
        loops.append([s.verts.new(P(x, depth, z)) for x, z in pts])
    loops[3] = [s.verts.new(P(x * (1 - 2 * chamfer / outer[0]), d1, z - (chamfer if 0 < i < len(po) - 1 else 0)))
                for i, (x, z) in enumerate(po)] if False else loops[3]
    for i, (x, z) in enumerate(po):                       # pull the front edge in to make the chamfer
        px, pz = x, z
        if 0 < i < len(po) - 1:
            cz = outer[1] - outer[0] / 2
            if pz > cz:
                length = math.hypot(px, pz - cz)
                px, pz = px - px / length * chamfer, pz - (pz - cz) / length * chamfer
            else:
                px -= math.copysign(chamfer, px)
        else:
            px -= math.copysign(chamfer, px)
        loops[3][i].co = P(px, d1, pz)
    n = len(pi)
    for i in range(n - 1):
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 0)):
            s.faces.new((loops[a][i], loops[a][i + 1], loops[b][i + 1], loops[b][i]))
    for i in (0, n - 1):                                  # jamb feet
        s.faces.new([loops[k][i] for k in range(5)])
    return s


def band(a_in, a_out, z0, z1, sides, mat, kind, collide=False):
    """Mitred course around the octagon (side 0 faces +Y, the porch)."""
    for k in sides:
        c0, c1 = math.radians(90 + 45 * k - 22.5), math.radians(90 + 45 * k + 22.5)
        pt = lambda a, c, z: Vector((a * K22 * math.cos(c), a * K22 * math.sin(c), z))
        add(hexa([pt(a_in, c0, z0), pt(a_out, c0, z0), pt(a_out, c1, z0), pt(a_in, c1, z0),
                  pt(a_in, c0, z1), pt(a_out, c0, z1), pt(a_out, c1, z1), pt(a_in, c1, z1)]),
            mat, kind, collide, bevel=0.008)


# ---------------------------------------------------------------- 1. body windows
for k in range(1, 8):
    rad, tan = face_frame(90 + 45 * k)
    for j in (-1, 0, 1):
        P = on_wall(rad, tan, j * WIN_PITCH, Z_SILL)
        spring = WIN_H - WIN_W / 2
        add(arch_ring(P, (WIN_W + 0.27, WIN_H + 0.135), (WIN_W + 0.41, WIN_H + 0.205), A_O - 0.02, A_O + 0.125),
            TRIM, "hood", bevel=0)
        add(arch_ring(P, (WIN_W - 0.005, WIN_H - 0.002), (WIN_W + 0.085, WIN_H + 0.043), A_O + 0.02, A_O + 0.095,
                      chamfer=0.012), TRIM, "bead", bevel=0)
        add(block(P, -0.075, 0.075, A_O, A_O + 0.17, WIN_H - 0.03, WIN_H + 0.27, top_x=(-0.115, 0.115)),
            TRIM, "keystone")
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (WIN_W / 2 + 0.065), sx * (WIN_W / 2 + 0.215)))
            add(block(P, x0, x1, A_O, A_O + 0.155, spring - 0.055, spring + 0.035), TRIM, "impost")
            cx = sx * 0.56
            add(block(P, cx - 0.05, cx + 0.05, A_O, A_O + 0.10, -0.34, -0.155, top_x=(cx - 0.075, cx + 0.075)),
                STONE, "corbel")
        add(block(P, -0.80, 0.80, A_O - 0.02, A_O + 0.355, -0.04, 0.014), STONE, "sill")
        add(block(P, -0.74, 0.74, A_O - 0.02, A_O + 0.325, -0.155, -0.095), STONE, "sill_drip")

# ---------------------------------------------------------------- 2. drum windows
for k in range(D_N):
    rad, tan = face_frame(D_PHASE + k * 360.0 / D_N)
    P = on_wall(rad, tan, 0.0, D_ZS)
    spring = D_H - D_W / 2
    add(arch_ring(P, (D_W + 0.19, D_H + 0.095), (D_W + 0.31, D_H + 0.155), R_DRUM - 0.07, R_DRUM + 0.095,
                  chamfer=0.014), TRIM, "drum_hood", bevel=0)
    add(block(P, -0.05, 0.05, R_DRUM - 0.03, R_DRUM + 0.125, D_H - 0.01, D_H + 0.185, top_x=(-0.078, 0.078)),
        TRIM, "drum_key")
    add(block(P, -0.55, 0.55, R_DRUM - 0.08, R_DRUM + 0.155, -0.035, 0.012), STONE, "drum_sill")

# ---------------------------------------------------------------- 3. plinth course and downpipes
walls = range(1, 8)
band(A_O - 0.02, A_O + 0.095, 0.896, 1.36, walls, STONE, "plinth", collide=True)
band(A_O - 0.02, A_O + 0.135, 1.362, 1.455, walls, STONE, "plinth_cap")


DRAIN_R = 9.98                     # roof drains and the pipes below them


def pipe(points, r=0.062, sides=10):
    s = bmesh.new()
    rings = []
    for i, p in enumerate(points):
        d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        u = d.orthogonal().normalized()
        if i:                                              # keep the ring from twisting
            u = (prev_u - d * prev_u.dot(d)).normalized()
        prev_u = u
        v = d.cross(u)
        rings.append([s.verts.new(p + (u * math.cos(2 * math.pi * q / sides) + v * math.sin(2 * math.pi * q / sides)) * r)
                      for q in range(sides)])
    for a, b in zip(rings[:-1], rings[1:]):
        for q in range(sides):
            s.faces.new((a[q], a[(q + 1) % sides], b[(q + 1) % sides], b[q]))
    s.faces.new(rings[0][::-1])
    s.faces.new(rings[-1])
    return s


for corner in (157.5, 22.5, 247.5, 292.5):
    rad, tan = face_frame(corner)
    R = (A_O + 0.30) * K22
    out = rad * R
    inlet = face_frame(corner + 1.875)[0] * DRAIN_R                    # right under the roof drain
    # the cornice (z 5.35-5.65) reaches radius 9.90 at the corner: the pipe stays outside it up to the roof soffit
    run = [rad * (R + 0.16) + Z * 0.99, out + Z * 1.20, out + Z * 1.6, out + Z * 3.3, out + Z * 4.65, out + Z * 4.80,
           inlet + Z * 5.12, inlet + Z * 5.30, inlet + Z * 5.72]
    add(pipe(run), STONE, "downpipe", bevel=0)
    wall = A_O * K22 - 0.012
    for z in (1.75, 3.1, 4.55):
        add(pipe([out + Z * z, out + Z * (z + 0.07)], r=0.082), STONE, "bracket", bevel=0)
        add(hexa([rad * d + tan * t + Z * h for h in (z + 0.018, z + 0.052)
                  for d, t in ((wall, -0.02), (R - 0.05, -0.02), (R - 0.05, 0.02), (wall, 0.02))]), STONE, "bracket_arm", bevel=0)

# ---------------------------------------------------------------- 4. roof drains above the downpipes
from mathutils.geometry import delaunay_2d_cdt

DRAIN_HOLE, DRAIN_DEPTH = 0.125, 0.30
DRAIN_ANGLES = tuple(corner + 1.875 for corner in (157.5, 22.5, 247.5, 292.5))   # mid roof segment next to the corner


def inside_outline(point, outline):
    hit = False
    for i in range(len(outline)):
        p, q = outline[i], outline[i - 1]
        if (p.y > point.y) != (q.y > point.y) and point.x < p.x + (point.y - p.y) / (q.y - p.y) * (q.x - p.x):
            hit = not hit
    return hit


def drain(angle):
    """Cut a round opening into the roof surface and give it a shaft, a collar and grate bars."""
    a = math.radians(angle)
    centre = Vector((math.cos(a), math.sin(a))) * DRAIN_R
    bm.normal_update()
    face = next(f for f in bm.faces if not f[detail] and f.normal.z > 0.99 and abs(f.calc_center_median().z - ROOF_Z) < 0.02
                and inside_outline(centre, [v.co.xy for v in f.verts]))
    outline = list(face.verts)
    n, steps = len(outline), 16
    circle = [centre + Vector((math.cos(2 * math.pi * i / steps), math.sin(2 * math.pi * i / steps))) * DRAIN_HOLE
              for i in range(steps)]
    points = [v.co.xy.copy() for v in outline] + circle
    assert all(inside_outline(p, points[:n]) for p in circle), ("drain leaves its roof face", angle)
    edges = [(i, (i + 1) % n) for i in range(n)] + [(n + i, n + (i + 1) % steps) for i in range(steps)]
    out_v, _, out_f, source, _, _ = delaunay_2d_cdt(points, edges, [], 0, 1e-6)
    made = {}
    for i, co in enumerate(out_v):
        old = [k for k in source[i] if k < n]
        made[i] = outline[old[0]] if old else bm.verts.new((co.x, co.y, ROOF_Z))
    ring = [made[next(i for i in range(len(out_v)) if n + k in source[i])] for k in range(steps)]
    material = face.material_index
    bm.faces.remove(face)
    for tri in out_f:
        mid = sum((out_v[i] for i in tri), Vector((0, 0))) / 3
        if (mid - centre).length < DRAIN_HOLE * 0.995 or not inside_outline(mid, points[:n]):
            continue
        p, q, r = (out_v[i] for i in tri)
        order = tri if (q - p).cross(r - p) > 0 else tri[::-1]
        nf = bm.faces.new([made[i] for i in order])
        nf.material_index = material
        nf[detail] = 0
    low = [bm.verts.new((v.co.x, v.co.y, ROOF_Z - DRAIN_DEPTH)) for v in ring]
    shaft = [bm.faces.new((ring[(i + 1) % steps], ring[i], low[i], low[(i + 1) % steps])) for i in range(steps)]
    shaft.append(bm.faces.new(low))
    for f in shaft:
        f.material_index = STONE
        f[detail] = 1
    # collar around the opening and two grate bars just below the roof surface
    for i in range(steps):
        c0, c1 = 2 * math.pi * i / steps, 2 * math.pi * (i + 1) / steps
        pt = lambda rad, c, z: Vector((centre.x + rad * math.cos(c), centre.y + rad * math.sin(c), z))
        add(hexa([pt(DRAIN_HOLE, c0, ROOF_Z - 0.004), pt(DRAIN_HOLE + 0.055, c0, ROOF_Z - 0.004),
                  pt(DRAIN_HOLE + 0.055, c1, ROOF_Z - 0.004), pt(DRAIN_HOLE, c1, ROOF_Z - 0.004),
                  pt(DRAIN_HOLE, c0, ROOF_Z + 0.016), pt(DRAIN_HOLE + 0.045, c0, ROOF_Z + 0.012),
                  pt(DRAIN_HOLE + 0.045, c1, ROOF_Z + 0.012), pt(DRAIN_HOLE, c1, ROOF_Z + 0.016)]),
            STONE, "drain_collar", bevel=0)
    for off in (-0.042, 0.042):
        half = math.sqrt(DRAIN_HOLE ** 2 - off ** 2) + 0.005
        add(box(centre.x - half, centre.x + half, centre.y + off - 0.011, centre.y + off + 0.011,
                ROOF_Z - 0.030, ROOF_Z - 0.008), STONE, "grate", bevel=0)
    counts["drain"] = counts.get("drain", 0) + 1


for angle in DRAIN_ANGLES:
    drain(angle)

# ---------------------------------------------------------------- 5. porch columns
for sx in (-1, 1):
    x0, x1 = sorted((sx * 2.90, sx * 3.45))
    add(box(x0 - 0.05, x1 + 0.05, 12.78, 13.49, 0.896, 1.13), STONE, "col_base", True)
    add(box(x0 - 0.025, x1 + 0.025, 12.805, 13.465, 1.132, 1.22), STONE, "col_base")
    add(box(x0 - 0.028, x1 + 0.028, 12.80, 13.47, 3.93, 4.02), TRIM, "col_neck")
    add(box(x0 - 0.06, x1 + 0.06, 12.77, 13.50, 4.105, 4.292), TRIM, "col_capital")
    cx = (x0 + x1) / 2
    for zc in (2.05, 3.05):
        s = bmesh.new()
        pts = [(cx, zc - 0.34), (cx + 0.185, zc), (cx, zc + 0.34), (cx - 0.185, zc)]
        back = [s.verts.new((x, 13.43, z)) for x, z in pts]
        front = [s.verts.new((cx + (x - cx) * 0.9, 13.462, zc + (z - zc) * 0.9)) for x, z in pts]
        s.faces.new(back[::-1])
        s.faces.new(front)
        for i in range(4):
            s.faces.new((back[i], back[(i + 1) % 4], front[(i + 1) % 4], front[i]))
        add(s, RIB, "diamond", bevel=0)


# ---------------------------------------------------------------- 5b. no raised slab on the porch floor
bm.normal_update()
slab = [f for f in bm.faces if not f[detail] and all(0.895 < v.co.z < 0.945 and abs(v.co.x) < 3.50 and 8.90 < v.co.y < 13.45
                                                      for v in f.verts)
        and (max(v.co.z for v in f.verts) > 0.905 or f.normal.z < -0.5)]
assert slab, "porch slab not found"
bmesh.ops.delete(bm, geom=slab, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
counts["porch_slab_faces_removed"] = len(slab)

# ---------------------------------------------------------------- 6. steps wrapping the porch
def loose_parts(faces):
    seen = set()
    for f in faces:
        if f in seen:
            continue
        part, stack = [f], [f]
        seen.add(f)
        while stack:
            for e in stack.pop().edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        part.append(g)
                        stack.append(g)
        yield part


old = []
for part in loose_parts([f for f in bm.faces if not f[detail] and f.calc_center_median().y > 13.0]):
    co = [v.co for f in part for v in f.verts]
    if min(c.y for c in co) > 13.7 and max(c.z for c in co) < 0.92 and max(c.y for c in co) > 15.5:
        old.extend(part)
assert len(old) > 100, ("old front steps not found", len(old))
bmesh.ops.delete(bm, geom=old, context='FACES')
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
counts["old_step_faces_removed"] = len(old)

HALF, FRONT, BACK, RISE, TREAD, TOP = 3.78, 14.13, 10.0, 0.18, 0.40, 0.90


def step_slab(x0, x1, y0, y1, z):
    """One part of a step: a recessed riser below a tread slab with a nosing."""
    add(box(x0, x1, y0, y1, z - 0.06, z), STONE, "tread", True, bevel=0.012)


add(box(-HALF, HALF, 13.74, FRONT - 0.04, 0.0, TOP - 0.06), STONE, "riser", True, bevel=0)
add(box(-HALF, HALF, 13.74, FRONT, TOP - 0.06, TOP), STONE, "tread", True, bevel=0)
for i in range(1, 5):
    z = TOP - RISE * i
    xo, yo = HALF + TREAD * i, FRONT + TREAD * i                 # outer edge of this step
    xi, yi = HALF + TREAD * (i - 1), FRONT + TREAD * (i - 1)     # edge of the step above
    if z - 0.06 > 0.001:
        for x0, x1, y0, y1 in ((-(xo - 0.04), xo - 0.04, yi - 0.04, yo - 0.04),
                               (-(xo - 0.04), -(xi - 0.04), BACK, yi - 0.042),
                               (xi - 0.04, xo - 0.04, BACK, yi - 0.042)):
            add(box(x0, x1, y0, y1, 0.0, z - 0.06), STONE, "riser", True, bevel=0)
    step_slab(-xo, xo, yi - 0.04, yo, z)
    step_slab(-xo, -(xi - 0.04), BACK, yi - 0.042, z)
    step_slab(xi - 0.04, xo, BACK, yi - 0.042, z)

# ---------------------------------------------------------------- 7. roof material
bm.normal_update()
roofed = 0
for f in bm.faces:
    c = f.calc_center_median()
    if f.normal.z < 0.9 or f[detail]:
        continue
    main_roof = abs(c.z - ROOF_Z) < 0.02 and 4.9 < math.hypot(c.x, c.y) < 10.4
    porch_roof = abs(c.z - PORCH_ROOF[3]) < 0.02 and abs(c.x) < 3.9 and c.y > 8.6
    if main_roof or porch_roof:
        f.material_index = ROOF
        roofed += 1
counts["roof_faces"] = roofed
domed = 0
for f in bm.faces:
    c = f.calc_center_median()
    if f.material_index == PLASTER and not f[detail] and c.z > 8.80 and math.hypot(c.x, c.y) < 6.3:
        f.material_index = DOME
        domed += 1
counts["dome_faces"] = domed

# ---------------------------------------------------------------- 7b. interior: its own clean sections, no weathering
from mathutils.bvhtree import BVHTree
import random

BODY_GLASS, DRUM_GLASS = 8.71, 5.16                          # distance of the glass planes from the axis


def split_reveals(angle, glass, offset, half, z0, z1):
    """Cut the faces of one window or door reveal at the glass, so inside and outside get their own material."""
    rad, tan = face_frame(angle)
    faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if f[detail] or abs(tan.dot(c) - offset) > half + 0.15 or not (z0 - 0.15 < c.z < z1 + 0.15):
            continue
        if not glass - 0.45 < rad.dot(c) < glass + 0.40:
            continue
        depths = [rad.dot(v.co) for v in f.verts]
        if min(depths) < glass - 0.004 and max(depths) > glass + 0.004:
            faces.append(f)
    if faces:
        geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=rad * glass, plane_no=rad)
    return len(faces)


split = 0
for k in range(1, 8):
    for j in (-1, 0, 1):
        split += split_reveals(90 + 45 * k, BODY_GLASS, j * WIN_PITCH, WIN_W / 2, Z_SILL, Z_SILL + WIN_H)
split += split_reveals(90, BODY_GLASS, 0.0, 2.0, 0.93, 4.6)
for k in range(D_N):
    split += split_reveals(D_PHASE + k * 360.0 / D_N, DRUM_GLASS, 0.0, D_W / 2, D_ZS, D_ZS + D_H)
counts["reveal_faces_split"] = split

# the roof underside runs from the ceiling out to the eave in one piece: cut it inside the wall
split = 0
for k in range(8):
    rad, _ = face_frame(90 + 45 * k)
    bm.normal_update()
    faces = [f for f in bm.faces if not f[detail] and f.normal.z < -0.9 and 5.0 < f.calc_center_median().z < 6.0
             and min(rad.dot(v.co) for v in f.verts) < BODY_GLASS - 0.004 and max(rad.dot(v.co) for v in f.verts) > BODY_GLASS + 0.004]
    if faces:
        geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=rad * BODY_GLASS, plane_no=rad)
        split += len(faces)
counts["ceiling_faces_split"] = split

bm.verts.ensure_lookup_table()
bm.verts.index_update()
shell = [f for f in bm.faces if not f[detail]]                # trim must not count as a ceiling
verts = [v.co.copy() for v in bm.verts]
polys = [[v.index for v in f.verts] for f in shell]
for pane in (o for o in bpy.data.objects if o.name.startswith("Pane_")):       # the glass closes the windows
    off = len(verts)
    m = pane.matrix_basis
    verts.extend(m @ v.co for v in pane.data.vertices)
    polys.extend([off + i for i in p.vertices] for p in pane.data.polygons)
off = len(verts)                                                                # a stand-in door closes the entrance
verts.extend(Vector(c) for c in ((-2.2, 8.7, 0.8), (2.2, 8.7, 0.8), (2.2, 8.7, 4.6), (-2.2, 8.7, 4.6)))
polys.append([off, off + 1, off + 2, off + 3])
blockers = BVHTree.FromPolygons(verts, polys)
rnd = random.Random(5)
dirs = []
while len(dirs) < 40:
    v = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    if 0.05 < v.length <= 1.0:
        dirs.append(v.normalized())
for name in ("MOS_INTERIOR", "MOS_FLOOR"):
    if name not in [m.name for m in me.materials]:
        me.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
INTERIOR, FLOOR = ([m.name for m in me.materials].index(n) for n in ("MOS_INTERIOR", "MOS_FLOOR"))


def apothem(p):
    return max(p.x * math.cos(math.radians(90 + 45 * k)) + p.y * math.sin(math.radians(90 + 45 * k)) for k in range(8))


def enclosed(c, n):
    open_sky = seen = 0
    for d in dirs:
        if d.dot(n) < 0.15:
            continue
        seen += 1
        if blockers.ray_cast(c + n * 0.003, d)[0] is None:
            open_sky += 1
    return bool(seen) and open_sky / seen < 0.05


bm.normal_update()
inside = floored = 0
for f in bm.faces:
    if f[detail]:
        continue
    c, n = f.calc_center_median(), f.normal
    if n.z > 0.7 and 0.915 < c.z < 0.945 and abs(c.x) < 1.2 and c.y > 8.4:          # the door threshold
        f.material_index = STONE
        continue
    if n.z > 0.7 and 0.915 < c.z < 0.945 and apothem(c) < 8.47:
        f.material_index = FLOOR
        floored += 1
        continue
    if c.z < 0.915 or f.material_index == names.index("MOS_GOLD"):
        continue
    if c.z < 6.0:
        indoor = apothem(c) < BODY_GLASS + 0.004
    elif c.z < 8.7:                                            # drum: its inner wall has recessed panels out to 5.31
        r = math.hypot(c.x, c.y)
        indoor = r < DRUM_GLASS + 0.004 or (r < R_DRUM - 0.005 and enclosed(c, n))
    else:                                                      # the dome: indoor faces cannot see the sky
        indoor = enclosed(c, n)
    if indoor:
        f.material_index = INTERIOR
        inside += 1
counts["interior_faces"], counts["floor_faces"] = inside, floored
counts["interior_faces_reaching_outside"] = sum(
    1 for f in bm.faces if f.material_index == INTERIOR and f.calc_center_median().z < 6.0 and
    max(apothem(v.co) for v in f.verts) > 8.95)
bm.to_mesh(me)
bm.free()


# ---------------------------------------------------------------- 8. pane frames (same outline, same glass)
def pane_frame(mesh_name):
    pm = bpy.data.meshes[mesh_name]
    frame_index = [m.name for m in pm.materials].index("Rahmen_weiss")
    w = max(v.co.x for v in pm.vertices) - min(v.co.x for v in pm.vertices)
    h = max(v.co.z for v in pm.vertices) - min(v.co.z for v in pm.vertices)
    b = bmesh.new()
    b.from_mesh(pm)
    rail = 0.062 if w > 1.0 else 0.048
    P = lambda x, d, z: Vector((x, d, z))
    spring = h - w / 2
    solids = []
    # outer frame: arch ring plus a bottom rail
    outer = arch_outline(w - 0.004, h - 0.002)
    inner = [(x * (1 - 2 * rail / w), max(z, rail) if z < spring else spring + (z - spring) * (1 - 2 * rail / w))
             for x, z in outer]
    s = bmesh.new()
    loops = [[s.verts.new((x, d, z)) for x, z in pts] for pts, d in
             ((outer, -0.036), (inner, -0.036), (inner, 0.036), (outer, 0.036))]
    n = len(outer)
    for i in range(n):
        for a, c in ((0, 1), (1, 2), (2, 3), (3, 0)):
            s.faces.new((loops[a][i], loops[a][(i + 1) % n], loops[c][(i + 1) % n], loops[c][i]))
    solids.append(s)
    for zc, t in ((spring, rail * 0.75),):
        solids.append(box(-w / 2 + rail * 0.5, w / 2 - rail * 0.5, -0.033, 0.033, zc - t / 2, zc + t / 2))
    for s in solids:
        bmesh.ops.recalc_face_normals(s, faces=s.faces[:])
        verts = {v: b.verts.new(v.co) for v in s.verts}
        for f in s.faces:
            nf = b.faces.new([verts[v] for v in f.verts])
            nf.material_index = frame_index
        s.free()
    b.to_mesh(pm)
    b.free()
    return len(pm.polygons)


pane_faces = {n: pane_frame(n) for n in ("Pane_Body", "Pane_Drum")}

me.calc_loop_triangles()
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("V5 added:", counts)
print("V5 pane faces:", pane_faces)
print("V5 tris LOD0:", len(me.loop_triangles), "| saved", OUT)
per = {}
for t in me.loop_triangles:
    name = me.materials[t.material_index].name
    per[name] = per.get(name, 0) + 1
print("V5 tris per section:", per)
