"""Build clean, watertight, precision-traced architectural geometry for Bamiyan Farewell/Welcome Gate.

    blender --background --factory-startup --python build_gate.py

Traces exact proportions from _scratch/00_reference.blend (12.025x Meshy scale matching existing
gate_collider_manual.xob: width 22.87m, depth 3.40m, height 9.98m, road at Z=0.0) while correcting
all Meshy defects and building both distinct real-world faces:
  -Y face = Farewell / Departure ("Good bye" / "خدا نگهدار" + 2 marble poem plaques, Photo 2)
  +Y face = Welcome / Arrival ("Welcome to Bamiyan City" / "به شهر باستانی بامیان خوش آمدید" + 2 3D Buddha relief niches, Photo 1)

Outputs _scratch/gate_geo.blend with separate clean objects per material slot + UV layout.
"""
import bpy, bmesh, math, os, random, json
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
os.makedirs(SCRATCH, exist_ok=True)

random.seed(42)

# Clean scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Create named material placeholders
MAT_NAMES = ("FG_BRICK", "FG_TRIM", "FG_PLINTH", "FG_WOOD", "FG_GLASS", "FG_METAL", "FG_PLAQUE", "FG_DARK")
MATS = {}
for mn in MAT_NAMES:
    m = bpy.data.materials.new(mn)
    MATS[mn] = m

COLL = bpy.context.scene.collection


def new_mesh_obj(name, bm, mat_name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    me.materials.append(MATS[mat_name])
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    return ob


def activate(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def bool_op(target, cutter, op="DIFFERENCE"):
    m = target.modifiers.new("b", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = "EXACT"
    activate(target)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def add_box_bm(bm, x0, x1, y0, y1, z0, z1, bevel=0.0, segs=1):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    for v in verts:
        v.co.x = cx + v.co.x * sx
        v.co.y = cy + v.co.y * sy
        v.co.z = cz + v.co.z * sz
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True)
    return verts


def make_arch_prism(name, xc, width, z_bottom, z_spring, radius, y0, y1, n_arc=48):
    """Extruded arch cutter/volume along Y from y0 to y1.
    For circular segmental arch: center of circle is (xc, zc) where (width/2)^2 + (z_spring - zc)^2 = radius^2.
    """
    hw = width * 0.5
    dy_c = math.sqrt(max(0.0, radius * radius - hw * hw))
    zc = z_spring - dy_c
    a_max = math.asin(min(1.0, hw / radius))

    pts_2d = [(xc - hw, z_bottom)]
    for i in range(n_arc + 1):
        t = -a_max + (2.0 * a_max) * (i / n_arc)
        pts_2d.append((xc + radius * math.sin(t), zc + radius * math.cos(t)))
    pts_2d.append((xc + hw, z_bottom))

    bm = bmesh.new()
    front = [bm.verts.new((x, y0, z)) for (x, z) in pts_2d]
    back = [bm.verts.new((x, y1, z)) for (x, z) in pts_2d]
    bm.faces.new(front[::-1])
    bm.faces.new(back)
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    return new_mesh_obj(name, bm, "FG_BRICK")


def make_profile_extrusion_y(bm, pts_xz, y0, y1, bevel=0.0):
    """Extrude a closed counter-clockwise XZ polygon from y0 to y1 into existing bmesh."""
    # Ensure CCW winding in XZ so front (y0) faces -Y and back (y1) faces +Y
    area = 0.0
    for i in range(len(pts_xz)):
        x1, z1 = pts_xz[i]
        x2, z2 = pts_xz[(i + 1) % len(pts_xz)]
        area += (x1 * z2 - x2 * z1)
    if area < 0:
        pts_xz = list(reversed(pts_xz))

    f_verts = [bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
    b_verts = [bm.verts.new((x, y1, z)) for (x, z) in pts_xz]
    f_front = bm.faces.new(f_verts[::-1])
    f_back = bm.faces.new(b_verts)
    n = len(pts_xz)
    side_faces = []
    for i in range(n):
        j = (i + 1) % n
        side_faces.append(bm.faces.new((f_verts[i], f_verts[j], b_verts[j], b_verts[i])))
    if bevel > 0.0:
        edges = list({e for v in f_verts + b_verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)


# ==============================================================================
# 1. MAIN MASONRY STRUCTURE (FG_BRICK)
# ==============================================================================
# Key architectural constants (in meters, road level Z = 0.00, foundations Z = -0.35)
W_HALF = 11.435        # total width 22.87 m
Y_WALL = 1.70          # main brick depth 3.40 m (-1.70 .. +1.70)
Z_BASE = -0.35         # buried footing depth
Z_PLINTH = 1.14        # white stone plinth height

# Arch constants
MAIN_HW = 5.04         # 10.08 m clear two-lane road width
MAIN_ZC = -1.85        # circle center Z
MAIN_R = 8.73          # crown Z = 6.88 m, springing Z = 5.272 m at X = +-5.04 m
MAIN_SPRING = MAIN_ZC + math.sqrt(MAIN_R**2 - MAIN_HW**2)

PED_XC = 8.21          # center of pedestrian arches (+-8.21 m)
PED_W = 1.50           # 1.50 m clear width (7.46 .. 8.96 m)
PED_SPRING = 1.85
PED_R = 0.75           # crown at 2.60 m

# Upper silhouette curve z_bridge(x) for |x| in [0, 5.32]
TURRET_X0 = 5.32
TURRET_X1 = 7.36
Z_BRIDGE_DECK = 7.36
Z_BRIDGE_PARAPET = 8.28
Z_RAMP_TOP = 9.42
Z_TURRET_DECK = 8.84
Z_TURRET_WALL = 9.50
Z_TURRET_MERLON = 10.02
Z_WING_DECK = 7.36
Z_WING_WALL = 7.72
Z_WING_MERLON = 8.24


def z_rampart(ax):
    """Upper silhouette between bridge center (|x|<=3.92 -> 8.28) and turret inner face (5.32 -> 9.42)."""
    if ax <= 3.92:
        return Z_BRIDGE_PARAPET
    if ax >= TURRET_X0:
        return Z_RAMP_TOP
    t = (ax - 3.92) / (TURRET_X0 - 3.92)
    # Smooth concave circular/quadratic sweep matching real Bamiyan Gate
    return Z_BRIDGE_PARAPET + (Z_RAMP_TOP - Z_BRIDGE_PARAPET) * (t * t * (0.75 + 0.25 * t))


# Build core solid mass out of clean silhouette profile extruded -Y_WALL..+Y_WALL,
# up to deck heights, then parapet walls + merlons on top so roofs are real solid walkable decks!
bm_brick = bmesh.new()

# Core mass top profile (up to roof decks: wing 7.42, turret 8.92, bridge 7.82)
core_top_r = [
    (0.0, Z_BRIDGE_DECK),
    (TURRET_X0, Z_BRIDGE_DECK),
    (TURRET_X0, Z_TURRET_DECK),
    (TURRET_X1, Z_TURRET_DECK),
    (TURRET_X1, Z_WING_DECK),
    (W_HALF, Z_WING_DECK),
]
core_pts = [(-x, z) for (x, z) in reversed(core_top_r[1:])] + core_top_r + [(W_HALF, Z_BASE), (-W_HALF, Z_BASE)]
make_profile_extrusion_y(bm_brick, core_pts, -Y_WALL, Y_WALL)

# Add Bridge Front & Back Parapets + Concave Rampart Sweeps (|x| <= 5.32, thickness 0.38m)
PAR_T = 0.38
ramp_xs = np.linspace(-TURRET_X0, TURRET_X0, 65)
ramp_poly = [(float(x), z_rampart(abs(float(x)))) for x in ramp_xs] + [
    (TURRET_X0, Z_BRIDGE_DECK - 0.10),
    (-TURRET_X0, Z_BRIDGE_DECK - 0.10),
]
for y0, y1 in ((-Y_WALL, -Y_WALL + PAR_T), (Y_WALL - PAR_T, Y_WALL)):
    make_profile_extrusion_y(bm_brick, ramp_poly, y0, y1)

# Add Twin Turret Parapet Walls + Merlons (|x| in [5.32, 7.36], 4 walls around turret deck)
TUR_T = 0.36
for sx in (-1.0, 1.0):
    txa, txb = sorted((sx * TURRET_X0, sx * TURRET_X1))
    # Front & back turret walls
    for y0, y1 in ((-Y_WALL, -Y_WALL + TUR_T), (Y_WALL - TUR_T, Y_WALL)):
        add_box_bm(bm_brick, txa, txb, y0, y1, Z_TURRET_DECK - 0.15, Z_TURRET_WALL)
    # Left & right turret side walls (between front & back walls)
    add_box_bm(bm_brick, txa, txa + TUR_T, -Y_WALL + TUR_T, Y_WALL - TUR_T, Z_TURRET_DECK - 0.15, Z_TURRET_WALL)
    add_box_bm(bm_brick, txb - TUR_T, txb, -Y_WALL + TUR_T, Y_WALL - TUR_T, Z_TURRET_DECK - 0.15, Z_TURRET_WALL)

# Add Outer Wing Parapet Walls (|x| in [7.36, 11.435], front, back, and outer X end)
for sx in (-1.0, 1.0):
    wxa, wxb = sorted((sx * TURRET_X1, sx * W_HALF))
    for y0, y1 in ((-Y_WALL, -Y_WALL + PAR_T), (Y_WALL - PAR_T, Y_WALL)):
        add_box_bm(bm_brick, wxa, wxb, y0, y1, Z_WING_DECK - 0.10, Z_WING_WALL)
    # Outer end wall
    ox0, ox1 = (sx * W_HALF - PAR_T, sx * W_HALF) if sx > 0 else (sx * W_HALF, sx * W_HALF + PAR_T)
    add_box_bm(bm_brick, ox0, ox1, -Y_WALL + PAR_T, Y_WALL - PAR_T, Z_WING_DECK - 0.10, Z_WING_WALL)


def add_pointed_merlon(bm, xc, yc, width, thickness, z0, z1, along_x=True, is_cap=False):
    """Pointed Afghan brick merlon rising from z0 to z1 (or chevron coping cap when is_cap=True)."""
    hw = width * 0.5
    ht = thickness * 0.5
    if not is_cap:
        shoulder = z0 + (z1 - z0) * 0.18
        pts = [(-hw, z0 - 0.05), (-hw, shoulder)]
        n_seg = 12
        for i in range(1, n_seg):
            u = i / n_seg
            ang = (u - 0.5) * math.pi
            x = math.sin(ang) * hw
            # Crisp pointed two-centered arch matching Bamiyan Gate photos
            z = shoulder + (z1 - shoulder) * ((1.0 - abs(2.0 * u - 1.0) ** 1.35))
            pts.append((x, z))
        pts += [(hw, shoulder), (hw, z0 - 0.05)]
    else:
        # Chevron coping cap hugging the pointed crest of the merlon!
        cap_t = 0.052
        shoulder = z0 + (z1 - z0) * 0.18
        n_seg = 12
        lower, upper = [], []
        for i in range(n_seg + 1):
            u = i / n_seg
            x = (2.0 * u - 1.0) * (hw + 0.025)
            z_arch = shoulder + (z1 - shoulder) * (max(0.0, 1.0 - abs(2.0 * u - 1.0) ** 1.35))
            lower.append((x, z_arch - 0.015))
            upper.append((x, z_arch + cap_t))
        pts = lower + list(reversed(upper))

    if along_x:
        xz = [(xc + px, pz) for (px, pz) in pts]
        make_profile_extrusion_y(bm, xz, yc - ht, yc + ht)
    else:
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
        if area < 0:
            pts = list(reversed(pts))
        fv = [bm.verts.new((xc - ht, yc + py, pz)) for (py, pz) in pts]
        bv = [bm.verts.new((xc + ht, yc + py, pz)) for (py, pz) in pts]
        bm.faces.new(fv)
        bm.faces.new(bv[::-1])
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            bm.faces.new((fv[j], fv[i], bv[i], bv[j]))


# Merlon placements (recorded so we also place pointed chevron white coping caps on every merlon!)
MERLON_SPECS = []  # (xc, yc, width, thickness, z0, z1, along_x)

# 3 merlons on front & back of each turret, and 3 on outer/inner sides of each turret
for sx in (-1.0, 1.0):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    # 3 merlons across turret width 2.04m: centers -0.66, 0, +0.66, width 0.64m (nearly touching at base!)
    for dx in (-0.66, 0.0, 0.66):
        for sy in (-1.0, 1.0):
            spec = (tx_mid + dx, sy * (Y_WALL - TUR_T * 0.5), 0.64, TUR_T, Z_TURRET_WALL, Z_TURRET_MERLON, True)
            MERLON_SPECS.append(spec)
            add_pointed_merlon(bm_brick, *spec)
    for dy in (-0.56, 0.56):
        for tx_edge in (sx * (TURRET_X0 + TUR_T * 0.5), sx * (TURRET_X1 - TUR_T * 0.5)):
            spec = (tx_edge, dy, 0.68, TUR_T, Z_TURRET_WALL, Z_TURRET_MERLON, False)
            MERLON_SPECS.append(spec)
            add_pointed_merlon(bm_brick, *spec)

    # 5 pointed merlons along X on each Outer Wing (7.36 .. 11.435 -> span 4.075m, pitch 0.80m, width 0.76m!)
    wing_xs = np.linspace(TURRET_X1 + 0.41, W_HALF - 0.40, 5) * sx
    for wx in wing_xs:
        for sy in (-1.0, 1.0):
            spec = (float(wx), sy * (Y_WALL - PAR_T * 0.5), 0.76, PAR_T, Z_WING_WALL, Z_WING_MERLON, True)
            MERLON_SPECS.append(spec)
            add_pointed_merlon(bm_brick, *spec)
    # 4 pointed merlons along Y on outer +-X wing end wall (span 3.40m)
    ox_c = sx * (W_HALF - PAR_T * 0.5)
    for dy in np.linspace(-1.24, 1.24, 4):
        spec = (ox_c, float(dy), 0.76, PAR_T, Z_WING_WALL, Z_WING_MERLON, False)
        MERLON_SPECS.append(spec)
        add_pointed_merlon(bm_brick, *spec)

brick_obj = new_mesh_obj("Gate_Brick", bm_brick, "FG_BRICK")
activate(brick_obj)
# Self-union Gate_Brick with an empty helper cube far outside and delete none -> resolves all overlapping
# core/parapet/merlon intersections into a single watertight outer shell with zero hidden internal faces!
bm_empty = bmesh.new()
empty_cut = new_mesh_obj("_self_union_helper", bm_empty, "FG_BRICK")
bm_empty.free()
m_su = brick_obj.modifiers.new("su", "BOOLEAN")
m_su.operation = "UNION"
m_su.object = empty_cut
m_su.solver = "EXACT"
m_su.use_self = True
activate(brick_obj)
bpy.ops.object.modifier_apply(modifier=m_su.name)
bpy.data.objects.remove(empty_cut, do_unlink=True)

# Boolean CUTTERS on Gate_Brick:
# 1. Central roadway arch (-5.04 .. +5.04)
c_main = make_arch_prism("cut_main", 0.0, MAIN_HW * 2.0, -0.60, MAIN_SPRING, MAIN_R, -Y_WALL - 0.5, Y_WALL + 0.5, n_arc=72)
bool_op(brick_obj, c_main, "DIFFERENCE")

# 2. Left & Right pedestrian arches (+-8.21, width 1.50m)
for sx in (-1.0, 1.0):
    c_ped = make_arch_prism(f"cut_ped_{sx}", sx * PED_XC, PED_W, -0.60, PED_SPRING, PED_R, -Y_WALL - 0.5, Y_WALL + 0.5, n_arc=32)
    bool_op(brick_obj, c_ped, "DIFFERENCE")

# 3. 4 Upper Spandrel Arched Openings (X = -3.10, -1.65, +1.65, +3.10; piercing front & back bridge/parapet!)
SPANDREL_NICHES_X = (-3.10, -1.65, 1.65, 3.10)
for nx in SPANDREL_NICHES_X:
    # Pierces through both front and back parapets (and bridge top above 7.56m)
    c_sp = make_arch_prism(f"cut_sp_{nx}", nx, 0.46, 7.56, 7.82, 0.23, -Y_WALL - 0.3, Y_WALL + 0.3, n_arc=20)
    bool_op(brick_obj, c_sp, "DIFFERENCE")

# 4. Turret Twin Arched Crown Openings (2 per turret, piercing front & back turret walls at Z=8.98..9.44m)
TURRET_NICHES_DX = (-0.38, 0.38)
for sx in (-1.0, 1.0):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    for dx in TURRET_NICHES_DX:
        c_tn = make_arch_prism(f"cut_tn_{sx}_{dx}", tx_mid + dx, 0.34, 8.98, 9.27, 0.17, -Y_WALL - 0.3, Y_WALL + 0.3, n_arc=16)
        bool_op(brick_obj, c_tn, "DIFFERENCE")

# 5. 4 Recessed Arched Window Alcoves (X = +-8.21, Z = 4.22..5.86, depth 0.30m on -Y and +Y)
WIN_W = 0.86
WIN_Z0 = 4.22
WIN_SPRING = 5.43
WIN_R = 0.43  # crown at 5.86m
WIN_DEPTH = 0.30
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        y0 = -Y_WALL - 0.15 if sy < 0 else Y_WALL - WIN_DEPTH
        y1 = -Y_WALL + WIN_DEPTH if sy < 0 else Y_WALL + 0.15
        c_win = make_arch_prism(f"cut_win_{sx}_{sy}", sx * PED_XC, WIN_W, WIN_Z0, WIN_SPRING, WIN_R, y0, y1, n_arc=24)
        bool_op(brick_obj, c_win, "DIFFERENCE")

# 6. Recessed Buddha Cliff-Alcove Pocket on +Y (1.24m wide > 1.06m alcove, strictly inside 1.38m Gate_Plaque panel!)
PLAQUE_XC = 10.17
for sx in (-1.0, 1.0):
    c_bud = make_arch_prism(f"cut_bud_{sx}", sx * PLAQUE_XC, 1.24, 3.56, 5.14, 0.62, Y_WALL - 0.16, Y_WALL + 0.15, n_arc=28)
    bool_op(brick_obj, c_bud, "DIFFERENCE")

# Clean up internal overlapping coplanar faces in Gate_Brick via self-union / bmesh cleanup
bm_clean = bmesh.new()
bm_clean.from_mesh(brick_obj.data)
bmesh.ops.remove_doubles(bm_clean, verts=bm_clean.verts[:], dist=1e-4)
bmesh.ops.dissolve_degenerate(bm_clean, dist=1e-4, edges=bm_clean.edges[:])
# Triangulate n-gons (>4 verts) so UV unwrap and shading have zero concave n-gon artifacts
ngons = [f for f in bm_clean.faces if len(f.verts) > 4]
bmesh.ops.triangulate(bm_clean, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
bmesh.ops.recalc_face_normals(bm_clean, faces=bm_clean.faces[:])
bm_clean.to_mesh(brick_obj.data)
bm_clean.free()


# ==============================================================================
# 2. WHITE STONE / MARBLE DADO PLINTH (FG_PLINTH)
# ==============================================================================
bm_plinth = bmesh.new()
PLINTH_OUT = 0.042  # 4.2 cm proud of brick face
# Four ground piers: [-11.435, -8.96], [-7.46, -5.04], [5.04, 7.46], [8.96, 11.435]
PIER_RANGES = [
    (-W_HALF, -(PED_XC + PED_W * 0.5)),
    (-(PED_XC - PED_W * 0.5), -MAIN_HW),
    (MAIN_HW, PED_XC - PED_W * 0.5),
    (PED_XC + PED_W * 0.5, W_HALF),
]
for px0, px1 in PIER_RANGES:
    # Subdivide plinth into individual cut-stone blocks (~0.82m wide, 2 courses: -0.35..0.55 and 0.55..1.14)
    # with subtle 3mm beveled seams so close-up 30cm view has crisp real stone masonry joints!
    nx = max(2, round((px1 - px0) / 0.82))
    ny = 4
    xs = np.linspace(px0 - PLINTH_OUT, px1 + PLINTH_OUT, nx + 1)
    ys = np.linspace(-Y_WALL - PLINTH_OUT, Y_WALL + PLINTH_OUT, ny + 1)
    # Core solid backing behind joints so zero gaps exist
    add_box_bm(bm_plinth, px0 - PLINTH_OUT + 0.008, px1 + PLINTH_OUT - 0.008,
               -Y_WALL - PLINTH_OUT + 0.008, Y_WALL + PLINTH_OUT - 0.008, Z_BASE, Z_PLINTH)
    for z0, z1 in ((Z_BASE, 0.56), (0.56, Z_PLINTH)):
        # Front & back stone slabs
        for ix in range(nx):
            add_box_bm(bm_plinth, float(xs[ix]) + 0.002, float(xs[ix + 1]) - 0.002,
                       -Y_WALL - PLINTH_OUT, -Y_WALL - PLINTH_OUT + 0.025, z0 + 0.002, z1 - 0.002, bevel=0.004)
            add_box_bm(bm_plinth, float(xs[ix]) + 0.002, float(xs[ix + 1]) - 0.002,
                       Y_WALL + PLINTH_OUT - 0.025, Y_WALL + PLINTH_OUT, z0 + 0.002, z1 - 0.002, bevel=0.004)
        # Left & right pier return slabs (inside arches & outer ends)
        for iy in range(ny):
            add_box_bm(bm_plinth, px0 - PLINTH_OUT, px0 - PLINTH_OUT + 0.025,
                       float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, z0 + 0.002, z1 - 0.002, bevel=0.004)
            add_box_bm(bm_plinth, px1 + PLINTH_OUT - 0.025, px1 + PLINTH_OUT,
                       float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, z0 + 0.002, z1 - 0.002, bevel=0.004)
    # Molded Plinth Drip Cap Ledge (Z = 1.14 .. 1.195, projecting 6.2cm)
    CAP_OUT = 0.062
    add_box_bm(bm_plinth, px0 - CAP_OUT, px1 + CAP_OUT,
               -Y_WALL - CAP_OUT, Y_WALL + CAP_OUT, Z_PLINTH, Z_PLINTH + 0.055, bevel=0.010)

plinth_obj = new_mesh_obj("Gate_Plinth", bm_plinth, "FG_PLINTH")


# ==============================================================================
# 3. WHITE ARCHITECTURAL TRIM, ARCHITRAVES, COPINGS & DIAMOND INLAYS (FG_TRIM)
# ==============================================================================
bm_trim = bmesh.new()


def add_arch_band(bm, xc, r_in, r_out, hw, zc, y0, y1, n_seg=72, bevel=0.006):
    """Curved arch molding band spanning x in [-hw, +hw] around circle center (xc, zc)."""
    xs = np.linspace(-hw, hw, n_seg + 1)
    inner = [(xc + float(x), zc + math.sqrt(max(0.01, r_in * r_in - x * x))) for x in xs]
    outer = [(xc + float(x), zc + math.sqrt(max(0.01, r_out * r_out - x * x))) for x in reversed(xs)]
    make_profile_extrusion_y(bm, inner + outer, y0, y1, bevel=bevel)


# A. Molded Central Architrave Frames on -Y and +Y + Vertical Pilasters
ARCH_R_IN = MAIN_R - 0.01     # 8.72 m
ARCH_R_PANEL_LO = MAIN_R + 0.10  # 8.83 m
ARCH_R_PANEL_HI = MAIN_R + 0.65  # 9.38 m
ARCH_R_OUT = MAIN_R + 0.78       # 9.51 m
ARCH_HW = MAIN_HW + 0.10         # +-5.14 m

for sy in (-1.0, 1.0):
    # Backing band from R_IN to R_OUT (5cm proud)
    yb0 = -Y_WALL - 0.055 if sy < 0 else Y_WALL - 0.01
    yb1 = -Y_WALL + 0.01 if sy < 0 else Y_WALL + 0.055
    add_arch_band(bm_trim, 0.0, ARCH_R_IN, ARCH_R_OUT, ARCH_HW, MAIN_ZC, yb0, yb1, n_seg=72, bevel=0.005)

    # Lower intrados stepped molding (9.5cm proud)
    ym0 = -Y_WALL - 0.095 if sy < 0 else Y_WALL + 0.04
    ym1 = -Y_WALL - 0.04 if sy < 0 else Y_WALL + 0.095
    add_arch_band(bm_trim, 0.0, ARCH_R_IN, ARCH_R_PANEL_LO, ARCH_HW, MAIN_ZC, ym0, ym1, n_seg=72, bevel=0.006)

    # Upper cornice drip molding (12cm proud)
    yc0 = -Y_WALL - 0.125 if sy < 0 else Y_WALL + 0.04
    yc1 = -Y_WALL - 0.04 if sy < 0 else Y_WALL + 0.125
    add_arch_band(bm_trim, 0.0, ARCH_R_PANEL_HI, ARCH_R_OUT, ARCH_HW + 0.03, MAIN_ZC, yc0, yc1, n_seg=72, bevel=0.008)

    # Central Keystone Emblem Crest / Hood above arch crown (X in [-0.34, +0.34], Z = 7.56..8.18)
    kh0 = -Y_WALL - 0.14 if sy < 0 else Y_WALL + 0.02
    kh1 = -Y_WALL - 0.02 if sy < 0 else Y_WALL + 0.14
    add_box_bm(bm_trim, -0.35, 0.35, kh0, kh1, 7.56, 8.16, bevel=0.010)
    # Top cornice cap on keystone crest
    kc0 = -Y_WALL - 0.18 if sy < 0 else Y_WALL + 0.02
    kc1 = -Y_WALL - 0.02 if sy < 0 else Y_WALL + 0.18
    add_box_bm(bm_trim, -0.41, 0.41, kc0, kc1, 8.14, 8.23, bevel=0.008)

    # Vertical Flanking Pilaster Strips at X = +-5.10 m (from plinth cap 1.19m up to architrave top ~5.98m)
    for sx in (-1.0, 1.0):
        px = sx * 5.10
        add_box_bm(bm_trim, px - 0.075, px + 0.075, ym0, ym1, Z_PLINTH + 0.05, 5.98, bevel=0.006)
        # Pilaster capital at arch springing
        add_box_bm(bm_trim, px - 0.11, px + 0.11, yc0, yc1, 5.20, 5.34, bevel=0.008)

# B. White Plaster Lining & Sills for the 4 Upper Spandrel Niches + Turret Twin Niches + 4 Windows
for nx in SPANDREL_NICHES_X:
    for sy in (-1.0, 1.0):
        # Projecting sill + inner white arch trim ring on front & back parapets
        ys0 = -Y_WALL - 0.05 if sy < 0 else Y_WALL - PAR_T - 0.02
        ys1 = -Y_WALL + PAR_T + 0.02 if sy < 0 else Y_WALL + 0.05
        add_box_bm(bm_trim, nx - 0.27, nx + 0.27, ys0, ys1, 7.51, 7.57, bevel=0.005)
        add_arch_band(bm_trim, nx, 0.225, 0.275, 0.26, 7.82,
                      -Y_WALL - 0.03 if sy < 0 else Y_WALL - 0.02,
                      -Y_WALL + 0.02 if sy < 0 else Y_WALL + 0.03, n_seg=18, bevel=0.004)

for sx in (-1.0, 1.0):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    for dx in TURRET_NICHES_DX:
        for sy in (-1.0, 1.0):
            ys0 = -Y_WALL - 0.04 if sy < 0 else Y_WALL - TUR_T - 0.02
            ys1 = -Y_WALL + TUR_T + 0.02 if sy < 0 else Y_WALL + 0.04
            add_box_bm(bm_trim, tx_mid + dx - 0.20, tx_mid + dx + 0.20, ys0, ys1, 8.94, 8.99, bevel=0.004)

# Projecting Stone Sills for the 4 Arched Windows (X = +-8.21, Z = 4.15..4.23)
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        ys0 = -Y_WALL - 0.075 if sy < 0 else Y_WALL - WIN_DEPTH - 0.02
        ys1 = -Y_WALL + WIN_DEPTH + 0.02 if sy < 0 else Y_WALL + 0.075
        add_box_bm(bm_trim, sx * PED_XC - 0.50, sx * PED_XC + 0.50, ys0, ys1, WIN_Z0 - 0.065, WIN_Z0 + 0.005, bevel=0.006)

# C. White Chevron Coping Trim on All Merlons + Concave Rampart Sweeps
for (mxc, myc, mw, mt, mz0, mz1, along_x) in MERLON_SPECS:
    add_pointed_merlon(bm_trim, mxc, myc, mw, mt + 0.045, mz0, mz1, along_x=along_x, is_cap=True)

# Concave rampart coping strip along |x| in [-5.32, +5.32] on front & back parapets
cop_xs = np.linspace(-TURRET_X0, TURRET_X0, 65)
cop_lo = [(float(x), z_rampart(abs(float(x))) - 0.02) for x in cop_xs]
cop_hi = [(float(x), z_rampart(abs(float(x))) + 0.045) for x in reversed(cop_xs)]
for y0, y1 in ((-Y_WALL - 0.03, -Y_WALL + PAR_T + 0.03), (Y_WALL - PAR_T - 0.03, Y_WALL + 0.03)):
    make_profile_extrusion_y(bm_trim, cop_lo + cop_hi, y0, y1, bevel=0.005)


# D. Molded Rectangular Stone Frames Around Outer Tall Plaques & Turret Plaques
def add_frame_bm(bm, xc, z0, z1, width, frame_w, sy, depth=0.065):
    hw = width * 0.5
    y0 = -Y_WALL - depth if sy < 0 else Y_WALL - 0.01
    y1 = -Y_WALL + 0.01 if sy < 0 else Y_WALL + depth
    # Top, bottom, left, right frame bars
    add_box_bm(bm, xc - hw - frame_w, xc + hw + frame_w, y0, y1, z1, z1 + frame_w, bevel=0.006)
    add_box_bm(bm, xc - hw - frame_w, xc + hw + frame_w, y0, y1, z0 - frame_w, z0, bevel=0.006)
    add_box_bm(bm, xc - hw - frame_w, xc - hw, y0, y1, z0, z1, bevel=0.006)
    add_box_bm(bm, xc + hw, xc + hw + frame_w, y0, y1, z0, z1, bevel=0.006)
    # Upper cornice cap on plaque frame
    yc0 = -Y_WALL - depth - 0.035 if sy < 0 else Y_WALL - 0.01
    yc1 = -Y_WALL + 0.01 if sy < 0 else Y_WALL + depth + 0.035
    add_box_bm(bm, xc - hw - frame_w - 0.03, xc + hw + frame_w + 0.03, yc0, yc1, z1 + frame_w, z1 + frame_w + 0.045, bevel=0.006)


OUTER_PLAQUE_W = 1.38
OUTER_PLAQUE_Z0 = 2.45
OUTER_PLAQUE_Z1 = 5.80
TURRET_PLAQUE_W = 0.74
TURRET_PLAQUE_Z0 = 7.72
TURRET_PLAQUE_Z1 = 8.74

for sx in (-1.0, 1.0):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    for sy in (-1.0, 1.0):
        add_frame_bm(bm_trim, sx * PLAQUE_XC, OUTER_PLAQUE_Z0, OUTER_PLAQUE_Z1, OUTER_PLAQUE_W, 0.085, sy, depth=0.065)
        if sy > 0:
            # Horizontal divider bar on +Y Welcome panel separating upper Buddha niche (3.55..5.80) from lower tablet (2.45..3.48)
            add_box_bm(bm_trim, sx * PLAQUE_XC - OUTER_PLAQUE_W * 0.5 - 0.02, sx * PLAQUE_XC + OUTER_PLAQUE_W * 0.5 + 0.02,
                       Y_WALL - 0.01, Y_WALL + 0.065, 3.48, 3.56, bevel=0.005)
        add_frame_bm(bm_trim, tx_mid, TURRET_PLAQUE_Z0, TURRET_PLAQUE_Z1, TURRET_PLAQUE_W, 0.065, sy, depth=0.055)


# E. Traced Stepped White Brick-Inlay Diamond Motifs on BOTH -Y and +Y Facades!
def add_diamond_tile_45(bm, xc, zc, diag_half, sy, proud=0.020):
    """45-degree rotated white square ceramic/lime tile inlay."""
    y0 = -Y_WALL - proud if sy < 0 else Y_WALL - 0.005
    y1 = -Y_WALL + 0.005 if sy < 0 else Y_WALL + proud
    pts = [(xc, zc - diag_half), (xc + diag_half, zc), (xc, zc + diag_half), (xc - diag_half, zc)]
    make_profile_extrusion_y(bm, pts, y0, y1, bevel=0.003)


def add_stepped_medallion(bm, xc, zc, sy, steps=4, course_h=0.085, step_w=0.095, satellites=True):
    """Traditional Afghan stepped-brick white diamond medallion + 4 corner 45-deg satellite tiles."""
    y0 = -Y_WALL - 0.022 if sy < 0 else Y_WALL - 0.005
    y1 = -Y_WALL + 0.005 if sy < 0 else Y_WALL + 0.022
    # Build horizontal brick courses from -(steps-1) to +(steps-1)
    for k in range(-(steps - 1), steps):
        hw = (steps - abs(k)) * step_w
        z_lo = zc + (k - 0.5) * course_h + 0.002
        z_hi = zc + (k + 0.5) * course_h - 0.002
        add_box_bm(bm, xc - hw, xc + hw, y0, y1, z_lo, z_hi, bevel=0.003)
    if satellites:
        sat_off_x = (steps * 0.62) * step_w + 0.14
        sat_off_z = (steps * 0.62) * course_h + 0.13
        for dx in (-sat_off_x, sat_off_x):
            for dz in (-sat_off_z, sat_off_z):
                add_diamond_tile_45(bm, xc + dx, zc + dz, 0.082, sy)


def add_horizontal_3diamond_bar(bm, xc, zc, sy):
    """Horizontal motif: central 3-step diamond flanked by two 45-deg diamonds on each side."""
    add_stepped_medallion(bm, xc, zc, sy, steps=3, course_h=0.075, step_w=0.085, satellites=False)
    for dx in (-0.38, -0.58, 0.38, 0.58):
        sz = 0.085 if abs(dx) < 0.45 else 0.068
        add_diamond_tile_45(bm, xc + dx, zc, sz, sy)
    for dz in (-0.28, 0.28):
        add_diamond_tile_45(bm, xc, zc + dz, 0.068, sy)


def add_inverted_pediment(bm, xc, z_top, sy):
    """Lower turret inverted stepped brick triangle/chevron + side satellite diamonds (Photos 1 & 2)."""
    y0 = -Y_WALL - 0.022 if sy < 0 else Y_WALL - 0.005
    y1 = -Y_WALL + 0.005 if sy < 0 else Y_WALL + 0.022
    course_h = 0.078
    for k in range(5):
        hw = (5 - k) * 0.088
        z_hi = z_top - k * course_h - 0.002
        z_lo = z_top - (k + 1) * course_h + 0.002
        add_box_bm(bm, xc - hw, xc + hw, y0, y1, z_lo, z_hi, bevel=0.003)
    for dx in (-0.56, 0.56):
        add_diamond_tile_45(bm, xc + dx, z_top - 0.08, 0.078, sy)


for sx in (-1.0, 1.0):
    tx_mid = sx * 6.24  # centered on inner pier/turret column
    for sy in (-1.0, 1.0):
        # 1. Vertical chains of 45-deg white diamond tiles framing outer wing (X = +-9.20 and +-11.16)
        for bx in (sx * 9.20, sx * 11.16):
            for cz in np.linspace(1.46, 7.30, 13):
                add_diamond_tile_45(bm_trim, bx, float(cz), 0.088, sy)

        # 2. Inner Turret Column (X = +-6.24):
        add_inverted_pediment(bm_trim, tx_mid, 1.76, sy)
        add_stepped_medallion(bm_trim, tx_mid, 2.86, sy, steps=4)
        add_horizontal_3diamond_bar(bm_trim, tx_mid, 4.18, sy)
        add_horizontal_3diamond_bar(bm_trim, tx_mid, 5.48, sy)
        add_stepped_medallion(bm_trim, tx_mid, 6.84, sy, steps=4)

        # 3. Pedestrian Arch / Window Column (X = +-8.21):
        add_horizontal_3diamond_bar(bm_trim, sx * PED_XC, 3.42, sy)
        add_stepped_medallion(bm_trim, sx * PED_XC, 6.76, sy, steps=4)

        # 4. Outer Plaque Column (X = +-10.17):
        add_stepped_medallion(bm_trim, sx * PLAQUE_XC, 1.78, sy, steps=4, course_h=0.072, step_w=0.082)
        add_stepped_medallion(bm_trim, sx * 10.17, 6.76, sy, steps=4)

trim_obj = new_mesh_obj("Gate_Trim", bm_trim, "FG_TRIM")


# ==============================================================================
# 4. YELLOW PAINTED WOODEN ARCHED WINDOWS + GLASS + DARK BACKING (FG_WOOD, FG_GLASS, FG_DARK)
# ==============================================================================
bm_wood = bmesh.new()
bm_glass = bmesh.new()
bm_dark = bmesh.new()
uv_wood = bm_wood.loops.layers.uv.new("UVMap")


def add_wood_bar(bm, uv_layer, p0, p1, w_perp, d_y):
    """Create a timber bar from 3D point p0 to p1 with longitudinal grain-aligned UVs (Rule 4!)."""
    p0, p1 = Vector(p0), Vector(p1)
    axis = p1 - p0
    length = axis.length
    if length < 1e-4:
        return
    tangent = axis / length
    # In XZ plane, perpendicular in XZ is (-tz, 0, tx), depth along Y is (0, 1, 0)
    perp_xz = Vector((-tangent.z, 0.0, tangent.x)).normalized() * (w_perp * 0.5)
    perp_y = Vector((0.0, d_y * 0.5, 0.0))

    u_off = random.uniform(0.0, 0.75)
    v_off = random.uniform(0.0, 0.75)
    # 1 UV unit = 0.85 m -> 2048 px / 0.85 m = 2409 px/m longitudinal wood grain!
    S = 1.0 / 0.85

    corners = [
        (-perp_xz - perp_y, 0.0),
        ( perp_xz - perp_y, w_perp),
        ( perp_xz + perp_y, w_perp + d_y),
        (-perp_xz + perp_y, w_perp + d_y + w_perp),
    ]
    v_start = [bm.verts.new(p0 + c) for c, _ in corners]
    v_end = [bm.verts.new(p1 + c) for c, _ in corners]
    bm.faces.new(v_start[::-1])
    bm.faces.new(v_end)
    perim = [0.0, w_perp, w_perp + d_y, 2 * w_perp + d_y, 2 * (w_perp + d_y)]
    for i in range(4):
        j = (i + 1) % 4
        f = bm.faces.new((v_start[i], v_start[j], v_end[j], v_end[i]))
        uvs = [
            (u_off + perim[i] * S, v_off),
            (u_off + perim[i + 1] * S, v_off),
            (u_off + perim[i + 1] * S, v_off + length * S),
            (u_off + perim[i] * S, v_off + length * S),
        ]
        for loop, uv_co in zip(f.loops, uvs):
            loop[uv_layer].uv = uv_co


for sx in (-1.0, 1.0):
    wxc = sx * PED_XC
    for sy in (-1.0, 1.0):
        wy = (-Y_WALL + 0.18) if sy < 0 else (Y_WALL - 0.18)
        y_glass = wy + (0.025 if sy < 0 else -0.025)
        y_back = wy + (0.10 if sy < 0 else -0.10)

        # Outer vertical stiles (left & right from Z=4.23 to Z=5.43)
        hw = WIN_W * 0.5 - 0.028
        add_wood_bar(bm_wood, uv_wood, (wxc - hw, wy, WIN_Z0 + 0.025), (wxc - hw, wy, WIN_SPRING), 0.056, 0.075)
        add_wood_bar(bm_wood, uv_wood, (wxc + hw, wy, WIN_Z0 + 0.025), (wxc + hw, wy, WIN_SPRING), 0.056, 0.075)
        # Bottom sill rail
        add_wood_bar(bm_wood, uv_wood, (wxc - WIN_W * 0.5, wy, WIN_Z0 + 0.028), (wxc + WIN_W * 0.5, wy, WIN_Z0 + 0.028), 0.056, 0.080)
        # Horizontal transom bar at Z = 5.36m
        Z_TRANS = 5.36
        add_wood_bar(bm_wood, uv_wood, (wxc - hw, wy, Z_TRANS), (wxc + hw, wy, Z_TRANS), 0.052, 0.075)
        # Central vertical mullion/meeting stile (from bottom rail all the way up to arch crown -> cross pattern!)
        add_wood_bar(bm_wood, uv_wood, (wxc, wy, WIN_Z0 + 0.04), (wxc, wy, WIN_SPRING + WIN_R - 0.03), 0.048, 0.068)
        # Inner casement rails spanning cleanly from outer stiles (-hw) to central mullion (0) with zero gap!
        add_wood_bar(bm_wood, uv_wood, (wxc - hw, wy, 4.80), (wxc + hw, wy, 4.80), 0.036, 0.052)

        # Arched top timber frame segments (grain follows tangent along each segment!)
        n_wseg = 16
        r_m = WIN_R - 0.028
        for i in range(n_wseg):
            a0 = -math.pi * 0.5 + math.pi * (i / n_wseg)
            a1 = -math.pi * 0.5 + math.pi * ((i + 1) / n_wseg)
            q0 = (wxc + r_m * math.sin(a0), wy, WIN_SPRING + r_m * math.cos(a0))
            q1 = (wxc + r_m * math.sin(a1), wy, WIN_SPRING + r_m * math.cos(a1))
            add_wood_bar(bm_wood, uv_wood, q0, q1, 0.056, 0.075)

        # Glass pane + Dark interior backing plate (arched shape filling window opening)
        for target_bm, y_plane, flip in ((bm_glass, y_glass, sy < 0), (bm_dark, y_back, sy < 0)):
            g_pts = [(wxc - WIN_W * 0.48, y_plane, WIN_Z0 + 0.02)]
            for i in range(17):
                a = -math.pi * 0.5 + math.pi * (i / 16)
                g_pts.append((wxc + WIN_R * 0.96 * math.sin(a), y_plane, WIN_SPRING + WIN_R * 0.96 * math.cos(a)))
            g_pts.append((wxc + WIN_W * 0.48, y_plane, WIN_Z0 + 0.02))
            vs = [target_bm.verts.new(p) for p in (g_pts[::-1] if flip else g_pts)]
            target_bm.faces.new(vs)

wood_obj = new_mesh_obj("Gate_Wood", bm_wood, "FG_WOOD")
glass_obj = new_mesh_obj("Gate_Glass", bm_glass, "FG_GLASS")
dark_obj = new_mesh_obj("Gate_Dark", bm_dark, "FG_DARK")


# ==============================================================================
# 5. GALVANIZED STEEL FLAGPOLES & DOWNPIPES (FG_METAL)
# ==============================================================================
bm_metal = bmesh.new()


def add_cylinder_z(bm, xc, yc, z0, z1, r0, r1, segs=16):
    rings = []
    for z, r in ((z0, r0), (z1, r1)):
        rings.append([bm.verts.new((xc + r * math.cos(2 * math.pi * i / segs),
                                    yc + r * math.sin(2 * math.pi * i / segs), z)) for i in range(segs)])
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[1])
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))


# Twin Flagpoles on Turrets (visible in Photos 1 & 2!)
for sx in (-1.0, 1.0):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    add_cylinder_z(bm_metal, tx_mid, 0.0, Z_TURRET_DECK - 0.05, 11.85, 0.032, 0.018, segs=16)
    # Base flange + top finial sphere
    add_cylinder_z(bm_metal, tx_mid, 0.0, Z_TURRET_DECK - 0.02, Z_TURRET_DECK + 0.06, 0.09, 0.07, segs=16)
    res = bmesh.ops.create_icosphere(bm_metal, subdivisions=2, radius=0.055)
    for v in res["verts"]:
        v.co += Vector((tx_mid, 0.0, 11.89))

# Galvanized Rainwater Downpipes tucked next to inner arch pilasters (visible in Photo 1!)
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        px = sx * 5.21
        py = sy * (Y_WALL + 0.042)
        add_cylinder_z(bm_metal, px, py, 0.05, 5.25, 0.028, 0.028, segs=12)
        # Mounting brackets every 1.25m
        for bz in (0.65, 1.90, 3.15, 4.40):
            add_box_bm(bm_metal, px - 0.042, px + 0.042,
                       min(py, sy * Y_WALL) - 0.01, max(py, sy * Y_WALL) + 0.01, bz - 0.018, bz + 0.018)

metal_obj = new_mesh_obj("Gate_Metal", bm_metal, "FG_METAL")


# ==============================================================================
# 6. HERO PLAQUES, ARCHITRAVE INSCRIPTION PANELS & 3D BUDDHA RELIEFS (FG_PLAQUE)
# ==============================================================================
# Layout of UV [0, 1]^2 for 4096x4096 FarewellGate_01_Plaques sheet:
#   v in [0.84, 0.98], u in [0.02, 0.98]: +Y Welcome Architrave ("Welcome to Bamiyan City" | Crest | "به شهر باستانی بامیان خوش آمدید")
#   v in [0.68, 0.82], u in [0.02, 0.98]: -Y Farewell Architrave ("Good bye" | Crest | "خدا نگهدار")
#   v in [0.03, 0.65], u in [0.02, 0.24]: +Y Left Welcome Panel (Salsal Buddha Niche + Lower Tablet)
#   v in [0.03, 0.65], u in [0.26, 0.48]: +Y Right Welcome Panel (Shamama Buddha Niche + Lower Tablet)
#   v in [0.03, 0.65], u in [0.51, 0.73]: -Y Left Farewell Marble Poem Tablet
#   v in [0.03, 0.65], u in [0.75, 0.97]: -Y Right Farewell Marble Poem Tablet
#   v in [0.68, 0.97]? No, let's reserve u in [0.02..0.98] cleanly with zero overlap!
# Let's check exact non-overlapping UV rectangles on [0, 1]^2:
UV_RECTS = {
    "arch_welcome":  (0.02, 0.86, 0.98, 0.98),   # 3932 x 491 px for 10.6m x 0.55m -> ~890 px/m
    "arch_farewell": (0.02, 0.72, 0.98, 0.84),   # 3932 x 491 px
    "buddha_left":   (0.02, 0.02, 0.21, 0.69),   # 778 x 2744 px for 1.38m x 3.35m -> ~820 px/m + 3D relief!
    "buddha_right":  (0.23, 0.02, 0.42, 0.69),
    "poem_left":     (0.44, 0.02, 0.63, 0.69),
    "poem_right":    (0.65, 0.02, 0.84, 0.69),
    "turret_wl":     (0.86, 0.52, 0.98, 0.69),   # 491 x 696 px for 0.74m x 1.02m -> ~680 px/m
    "turret_wr":     (0.86, 0.35, 0.98, 0.51),
    "turret_fl":     (0.86, 0.18, 0.98, 0.34),
    "turret_fr":     (0.86, 0.02, 0.98, 0.17),
}

bm_plaque = bmesh.new()
uv_plaque = bm_plaque.loops.layers.uv.new("UVMap")


def add_uv_quad(bm, uv_layer, p_bl, p_br, p_tr, p_tl, rect):
    u0, v0, u1, v1 = rect
    vs = [bm.verts.new(p) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(vs)
    for loop, uv_co in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        loop[uv_layer].uv = uv_co
    return f


# 1. Curved Architrave Inscription Strips (-Y Farewell, +Y Welcome)
n_aseg = 72
xs_a = np.linspace(-ARCH_HW + 0.02, ARCH_HW - 0.02, n_aseg + 1)
for sy, key in ((-1.0, "arch_farewell"), (1.0, "arch_welcome")):
    u0, v0, u1, v1 = UV_RECTS[key]
    yp = -Y_WALL - 0.058 if sy < 0 else Y_WALL + 0.058
    for i in range(n_aseg):
        # Viewed from outside facing the gate:
        # On -Y face (viewer at -Y looking +Y): viewer's LEFT is -X, viewer's RIGHT is +X.
        # On +Y face (viewer at +Y looking -Y): viewer's LEFT is +X, viewer's RIGHT is -X!
        xa = float(xs_a[i]) if sy < 0 else float(xs_a[n_aseg - i])
        xb = float(xs_a[i + 1]) if sy < 0 else float(xs_a[n_aseg - i - 1])
        za_lo = MAIN_ZC + math.sqrt(ARCH_R_PANEL_LO**2 - xa * xa)
        zb_lo = MAIN_ZC + math.sqrt(ARCH_R_PANEL_LO**2 - xb * xb)
        za_hi = MAIN_ZC + math.sqrt(ARCH_R_PANEL_HI**2 - xa * xa)
        zb_hi = MAIN_ZC + math.sqrt(ARCH_R_PANEL_HI**2 - xb * xb)
        ua = u0 + (u1 - u0) * (i / n_aseg)
        ub = u0 + (u1 - u0) * ((i + 1) / n_aseg)
        add_uv_quad(
            bm_plaque, uv_plaque,
            (xa, yp, za_lo), (xb, yp, zb_lo), (xb, yp, zb_hi), (xa, yp, za_hi),
            (ua, v0, ub, v1)
        )

# 2. Farewell (-Y) Left & Right White Marble Poem Tablets (viewer facing +Y: left=-10.17, right=+10.17)
yp_f = -Y_WALL - 0.022
for sx, key in ((-1.0, "poem_left"), (1.0, "poem_right")):
    xc = sx * PLAQUE_XC
    hw = OUTER_PLAQUE_W * 0.5
    add_uv_quad(
        bm_plaque, uv_plaque,
        (xc - hw, yp_f, OUTER_PLAQUE_Z0), (xc + hw, yp_f, OUTER_PLAQUE_Z0),
        (xc + hw, yp_f, OUTER_PLAQUE_Z1), (xc - hw, yp_f, OUTER_PLAQUE_Z1),
        UV_RECTS[key]
    )

# 3. Welcome (+Y) Left & Right Panels WITH Real 3D Bas-Relief Standing Buddha Statue inside Recessed Niche!
# Viewer at +Y looking -Y: viewer's LEFT is +X (+10.17), viewer's RIGHT is -X (-10.17)!
yp_w = Y_WALL + 0.022
for sx, key, stature in ((1.0, "buddha_left", 1.0), (-1.0, "buddha_right", 0.93)):
    xc = sx * PLAQUE_XC
    hw = OUTER_PLAQUE_W * 0.5
    u0, v0, u1, v1 = UV_RECTS[key]
    # Subdivide panel into a 28 x 68 grid over [xc+hw .. xc-hw] x [Z0 .. Z1] and displace inward for the cliff niche
    # and outward inside the niche for the standing Bamiyan Buddha bas-relief!
    NX, NZ = 28, 68
    grid_v = []
    for iz in range(NZ + 1):
        vz = iz / NZ
        z = OUTER_PLAQUE_Z0 + (OUTER_PLAQUE_Z1 - OUTER_PLAQUE_Z0) * vz
        row = []
        for ix in range(NX + 1):
            ux = ix / NX
            # Viewer left-to-right on +Y goes from +hw down to -hw
            x = (xc + hw) - (2.0 * hw) * ux
            dx = (x - xc) / hw            # -1..+1
            # Upper niche region: z in [3.58, 5.74]
            disp_y = yp_w
            if z > 3.58:
                # Trilobed / arched Bamiyan cliff niche boundary
                zn = (z - 3.60) / (5.70 - 3.60)  # 0 at feet, 1 at top of halo arch
                # Niche half-width profile: 0.76 at bottom, narrowing slightly then trilobed halo at top
                if zn < 0.72:
                    niche_hw = 0.76 - 0.08 * zn
                else:
                    t_arch = (zn - 0.72) / 0.28
                    niche_hw = 0.70 * math.sqrt(max(0.0, 1.0 - t_arch * t_arch))
                inside = niche_hw - abs(dx)
                if inside > 0.0:
                    # Smooth recessed cliff alcove (-0.11m into wall)
                    alcove = -0.135 * min(1.0, inside / 0.10)
                    # Standing Buddha silhouette inside alcove (centered at dx=0, zn in 0.04..0.88 * stature)
                    zb = zn / stature
                    buddha_h = 0.0
                    # Pedestal lotus base (zb in 0.0..0.08)
                    if 0.0 <= zb < 0.08 and abs(dx) < 0.34:
                        buddha_h = 0.075 * math.sqrt(max(0.0, 1.0 - (dx / 0.34) ** 2))
                    # Flowing monastic robe & body (zb in 0.08..0.68)
                    elif 0.08 <= zb < 0.68:
                        shoulder_w = (0.25 + 0.11 * math.sin((zb - 0.08) / 0.60 * math.pi * 0.85))
                        if abs(dx) < shoulder_w:
                            prof = math.sqrt(max(0.0, 1.0 - (dx / shoulder_w) ** 2))
                            # Draped U-shaped robe folds
                            folds = 0.008 * math.cos(26.0 * math.hypot(dx * 1.2, zb - 0.58))
                            buddha_h = 0.095 * prof + folds
                    # Serene head + ushnisha topknot (zb in 0.68..0.88)
                    elif 0.68 <= zb < 0.90:
                        head_r = 0.145 if zb < 0.84 else 0.085
                        dz_h = (zb - 0.76) * 1.4
                        r2 = (dx / head_r) ** 2 + (dz_h / 0.16) ** 2
                        if r2 < 1.0:
                            buddha_h = 0.092 * math.sqrt(1.0 - r2)
                    disp_y = Y_WALL + 0.022 + alcove + buddha_h
            row.append(bm_plaque.verts.new((x, disp_y, z)))
        grid_v.append(row)

    for iz in range(NZ):
        for ix in range(NX):
            v_bl = grid_v[iz][ix]
            v_br = grid_v[iz][ix + 1]
            v_tr = grid_v[iz + 1][ix + 1]
            v_tl = grid_v[iz + 1][ix]
            # Winding facing +Y: (x decreases as ix increases, z increases as iz increases)
            # d1 = (-dx, 0, 0), d2 = (0, 0, +dz) -> d1 x d2 = (0, +dx*dz, 0) = +Y!
            f = bm_plaque.faces.new((v_bl, v_br, v_tr, v_tl))
            f.smooth = True
            ua = u0 + (u1 - u0) * (ix / NX)
            ub = u0 + (u1 - u0) * ((ix + 1) / NX)
            va = v0 + (v1 - v0) * (iz / NZ)
            vb = v0 + (v1 - v0) * ((iz + 1) / NZ)
            for loop, uv_co in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                loop[uv_plaque].uv = uv_co

# 4. 4 Turret Emblem Plaques
for sx, sy, key in (
    ( 1.0,  1.0, "turret_wl"), (-1.0,  1.0, "turret_wr"),
    (-1.0, -1.0, "turret_fl"), ( 1.0, -1.0, "turret_fr"),
):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    hw = TURRET_PLAQUE_W * 0.5
    yp = -Y_WALL - 0.018 if sy < 0 else Y_WALL + 0.018
    x_left = tx_mid - hw if sy < 0 else tx_mid + hw
    x_right = tx_mid + hw if sy < 0 else tx_mid - hw
    add_uv_quad(
        bm_plaque, uv_plaque,
        (x_left, yp, TURRET_PLAQUE_Z0), (x_right, yp, TURRET_PLAQUE_Z0),
        (x_right, yp, TURRET_PLAQUE_Z1), (x_left, yp, TURRET_PLAQUE_Z1),
        UV_RECTS[key]
    )

plaque_obj = new_mesh_obj("Gate_Plaque", bm_plaque, "FG_PLAQUE")


# ==============================================================================
# 7. UPRIGHT ARCHITECTURAL UVs FOR MatPBRMulti SLOTS (BRICK, TRIM, PLINTH)
# ==============================================================================
def unwrap_upright_multi_sheet(ob, angle_deg=62.0):
    """Project every face upright (horizontal world axis -> +U, vertical Z -> +V) FIRST,
    split by sharp/angle seams, average scale, and pack onto [0, 1]^2 with rotate=False
    so running-bond brick courses NEVER rotate sideways!
    """
    me = ob.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uv_layer = me.uv_layers.new(name="UVMap")

    # Initial world-aligned upright cubic projection per polygon!
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    uv_bm = bm.loops.layers.uv["UVMap"]

    # Mark seams along sharp edges (> 48 deg) so islands separate cleanly before packing
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0)
            if ang > math.radians(48.0):
                e.seam = True
        else:
            e.seam = True

    for f in bm.faces:
        n = f.normal
        anx, any_, anz = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if anz > 0.72 and anz >= anx and anz >= any_:
                grp = 400.0 if n.z >= 0 else 500.0
                loop[uv_bm].uv = (co.x + grp, co.y)
            elif any_ >= anx:
                if n.y < 0:
                    loop[uv_bm].uv = (co.x, co.z)
                else:
                    loop[uv_bm].uv = (-co.x + 100.0, co.z)
            else:
                if n.x > 0:
                    loop[uv_bm].uv = (co.y + 200.0, co.z)
                else:
                    loop[uv_bm].uv = (-co.y + 300.0, co.z)

    bm.to_mesh(me)
    bm.free()

    # Pack islands in Blender WITH rotate=False so upright V=Z brick course orientation is strictly preserved!
    activate(ob)
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    mrg = 0.0008 if len(me.polygons) > 10000 else 0.0020
    bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method="FRACTION", margin=mrg)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Compute exact metres_per_uv for MatPBRMulti tiling calculation!
    me.calc_loop_triangles()
    n_tri = len(me.loop_triangles)
    loops = np.empty(n_tri * 3, np.int32)
    me.loop_triangles.foreach_get("loops", loops)
    loops = loops.reshape(-1, 3)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", lv)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    P = co[lv[loops]]
    T = uv[loops]
    area3d = float((np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) * 0.5).sum())
    d1, d2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    areauv = float((np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) * 0.5).sum())
    metres_per_uv = math.sqrt(area3d / max(areauv, 1e-6))
    print(f"UV sheet {ob.name:12s}: tris={n_tri:6d} area3d={area3d:7.2f} m^2 areauv={areauv:.3f} metres_per_uv={metres_per_uv:.3f} m")
    return metres_per_uv


# Also give Gate_Glass, Gate_Dark, and Gate_Metal clean UVs
for simple_ob in (glass_obj, dark_obj, metal_obj):
    unwrap_upright_multi_sheet(simple_ob)

uv_metrics = {}
for m_ob, key in ((brick_obj, "Brick"), (trim_obj, "Trim"), (plinth_obj, "Plinth")):
    uv_metrics[key] = round(unwrap_upright_multi_sheet(m_ob), 4)

# Verify total triangle counts per object
summary = {}
for ob in bpy.context.scene.objects:
    if ob.type == "MESH":
        ob.data.calc_loop_triangles()
        summary[ob.name] = len(ob.data.loop_triangles)
print("Geometry triangle summary:", summary, "Total tris:", sum(summary.values()))

with open(os.path.join(SCRATCH, "geo_metrics.json"), "w") as f:
    json.dump({"uv_metres_per_uv": uv_metrics, "tris": summary}, f, indent=2)

out_blend = os.path.join(SCRATCH, "gate_geo.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=False)
print("Saved", out_blend)
