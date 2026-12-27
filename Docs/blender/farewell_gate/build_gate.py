"""Build clean, watertight, precision-traced architectural geometry for Bamiyan Farewell/Welcome Gate.

    blender --background --factory-startup --python build_gate.py

Traces exact proportions from _scratch/00_reference.blend (12.025x Meshy scale matching existing
gate_collider_manual.xob: width 22.87m, depth 3.40m, height 9.98m, road at Z=0.0) while correcting
all Meshy defects and building both distinct real-world faces:
  -Y face = Farewell / Departure ("Good bye" / "خدا نگهدار" + 2 marble poem plaques, Photo 2)
  +Y face = Welcome / Arrival ("Welcome to Bamiyan City" / "به شهر باستانی بامیان خوش آمدید" + 2 3D Buddha relief niches, Photo 1)

Outputs _scratch/gate_geo.blend with separate clean objects per material slot + UV layout.
"""
import bpy, bmesh, math, os, sys, random, json
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
os.makedirs(SCRATCH, exist_ok=True)
sys.path.insert(0, HERE)
from adler_relief import build_adler_height_and_masks
import plaque_layout as PL   # equal texel density atlas layout, shared with make_textures.py

random.seed(42)

# Clean scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Create named material placeholders
MAT_NAMES = ("FG_BRICK", "FG_TRIM", "FG_PLINTH", "FG_WOOD", "FG_GLASS", "FG_METAL", "FG_PLAQUE")
MATS = {}
for mn in MAT_NAMES:
    m = bpy.data.materials.new(mn)
    MATS[mn] = m

COLL = bpy.context.scene.collection


def new_mesh_obj(name, bm, mat_name, recalc=True):
    if recalc:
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


def bool_op(target, cutter, op="DIFFERENCE", use_self=False):
    m = target.modifiers.new("b", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = "EXACT"
    if use_self:
        m.use_self = True      # the cutter overlaps itself (boxes inside extrusions): exact boolean needs this, else it drops the target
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


def make_arch_prism_x(name, yc, width, z_bottom, z_spring, radius, x0, x1, n_arc=24):
    """Extruded arch cutter/volume along X from min(x0,x1) to max(x0,x1)."""
    xa, xb = min(x0, x1), max(x0, x1)
    hw = width * 0.5
    dx_c = math.sqrt(max(0.0, radius * radius - hw * hw))
    zc = z_spring - dx_c
    a_max = math.asin(min(1.0, hw / radius))

    pts_2d = [(yc - hw, z_bottom)]
    for i in range(n_arc + 1):
        t = -a_max + (2.0 * a_max) * (i / n_arc)
        pts_2d.append((yc + radius * math.sin(t), zc + radius * math.cos(t)))
    pts_2d.append((yc + hw, z_bottom))

    bm = bmesh.new()
    left = [bm.verts.new((xa, y, z)) for (y, z) in pts_2d]
    right = [bm.verts.new((xb, y, z)) for (y, z) in pts_2d]
    bm.faces.new(left)
    bm.faces.new(right[::-1])
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((left[j], left[i], right[i], right[j]))
    return new_mesh_obj(name, bm, "FG_BRICK")


def make_xz_prism(name, pts_xz, y0, y1):
    """Extruded closed XZ polygon along Y from min(y0,y1) to max(y0,y1)."""
    bm = bmesh.new()
    make_profile_extrusion_y(bm, pts_xz, min(y0, y1), max(y0, y1))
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
PED_SPRING = 1.75
PED_R = 0.75           # crown at 2.50 m (leaves >= 0.37m solid vault under Flight 1)

# Upper silhouette curve z_bridge(x) for |x| in [0, 5.32]
TURRET_X0 = 5.32
TURRET_X1 = 7.36
Z_BRIDGE_DECK = 7.36
Z_BRIDGE_PARAPET = 8.28
Z_RAMP_TOP = 9.42
Z_TURRET_DECK = 7.36
Z_TURRET_WALL = 9.50
Z_TURRET_MERLON = 10.02
Z_WING_DECK = 7.36
Z_WING_WALL = 8.00
Z_WING_MERLON = 8.44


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
    # Raised turret south corner step-box (covers Flight 2 ceiling at |X|=7.36 & acts as firing step for south turret embrasures)
    step_x0, step_x1 = sorted((sx * 6.36, sx * 7.36))
    add_box_bm(bm_brick, step_x0, step_x1, -Y_WALL + TUR_T, -0.14, Z_TURRET_DECK - 0.15, 8.16)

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
        # Chevron coping cap hugging the pointed crest of the merlon.
        # Built from the SAME sine-spaced crest points as the brick merlon above (it used evenly spaced x before, which let the
        # brick climb up to 13 cm above the cap's top on the flanks: brick patches on every cap in game).
        cap_t = 0.052
        shoulder = z0 + (z1 - z0) * 0.18
        n_seg = 12
        s_out = (hw + 0.025) / hw          # the cap overhangs the brick by 2.5 cm on each side
        lower, upper = [], []
        for i in range(n_seg + 1):
            u = i / n_seg
            ang = (u - 0.5) * math.pi
            x = math.sin(ang) * hw
            z_arch = shoulder + (z1 - shoulder) * (max(0.0, 1.0 - abs(2.0 * u - 1.0) ** 1.35))
            lower.append((x * s_out, z_arch - 0.015))
            upper.append((x * s_out, z_arch + cap_t))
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

# 5. 4 Recessed / Two-Sided Arched Windows (X = +-8.21, Z = 4.22..5.86, depth 0.48m piercing into stair shafts!)
WIN_W = 0.86
WIN_Z0 = 4.22
WIN_SPRING = 5.43
WIN_R = 0.43  # crown at 5.86m
WIN_DEPTH = 0.48
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        y0 = -Y_WALL - 0.15 if sy < 0 else Y_WALL - WIN_DEPTH
        y1 = -Y_WALL + WIN_DEPTH if sy < 0 else Y_WALL + 0.15
        c_win = make_arch_prism(f"cut_win_{sx}_{sy}", sx * PED_XC, WIN_W, WIN_Z0, WIN_SPRING, WIN_R, y0, y1, n_arc=24)
        bool_op(brick_obj, c_win, "DIFFERENCE")

# 6. Recessed Monk-Eagle Cliff-Alcove Pocket on +Y (1.24m wide, strictly inside 1.38m Gate_Plaque panel!)
PLAQUE_XC = 10.17
for sx in (-1.0, 1.0):
    c_bud = make_arch_prism(f"cut_bud_{sx}", sx * PLAQUE_XC, 1.24, 3.58, 5.14, 0.62, Y_WALL - 0.16, Y_WALL + 0.15, n_arc=28)
    bool_op(brick_obj, c_bud, "DIFFERENCE")

# 7. Outermost-End Arched Entrances, 2-Flight Interior Stairwells, Mid U-Turn Landing & Rooftop Turret Portals!
for sx in (-1.0, 1.0):
    # 7A. Outermost-end arched entrance doorway (|X| = 11.435, Y in [+0.16, +1.28], Z = 0.54..2.86)
    xa, xb = sorted((sx * 10.95, sx * 11.75))
    c_door = make_arch_prism_x(f"cut_door_{sx}", 0.72, 1.12, 0.54, 2.30, 0.56, xa, xb, n_arc=24)
    bool_op(brick_obj, c_door, "DIFFERENCE")

    # 7B. Interior North Stair Shaft (Flight 1, Y in [+0.14, +1.30])
    f1_poly = [(sx * x, z) for (x, z) in (
        (11.25, 0.54), (11.08, 0.54), (6.44, 4.32), (5.40, 4.32), (5.40, 7.08), (11.25, 7.08)
    )]
    c_f1 = make_xz_prism(f"cut_f1_{sx}", f1_poly, 0.14, 1.30)
    bool_op(brick_obj, c_f1, "DIFFERENCE")

    # 7C. Mid-level U-Turn Landing (|X| in [5.40, 6.44], Y in [-1.30, +1.30], Z = 4.32..7.08)
    lxa, lxb = sorted((sx * 5.39, sx * 6.45))
    bm_l = bmesh.new()
    add_box_bm(bm_l, lxa, lxb, -1.305, 1.305, 4.315, 7.09)
    c_land = new_mesh_obj(f"cut_land_{sx}", bm_l, "FG_BRICK")
    bool_op(brick_obj, c_land, "DIFFERENCE")

    # 7D. Interior South Stair Shaft (Flight 2, Y in [-1.30, -0.14], opening onto Z=7.36 outer wing roof)
    f2_poly = [(sx * x, z) for (x, z) in (
        (6.40, 4.32), (6.44, 4.32), (10.04, 7.36), (10.08, 7.36),
        (10.08, 8.60), (7.36, 8.60), (7.36, 7.90), (6.40, 7.90)
    )]
    c_f2 = make_xz_prism(f"cut_f2_{sx}", f2_poly, -1.30, -0.14)
    bool_op(brick_obj, c_f2, "DIFFERENCE")

    # 7E. Outer Turret Walk-Through Portal (|X| = 7.36, Y in [+0.08, +1.24], Z = 7.36..9.44)
    pxa, pxb = sorted((sx * 6.90, sx * 7.50))
    c_tp_out = make_arch_prism_x(f"cut_tp_out_{sx}", 0.66, 1.16, 7.36, 8.86, 0.58, pxa, pxb, n_arc=24)
    bool_op(brick_obj, c_tp_out, "DIFFERENCE")

    # 7F. Inner Turret Walk-Through Portal onto Central Bridge (|X| = 5.32, Y in [-0.14, +1.18], Z = 7.36..9.44)
    qxa, qxb = sorted((sx * 5.15, sx * 5.80))
    c_tp_in = make_arch_prism_x(f"cut_tp_in_{sx}", 0.52, 1.32, 7.36, 8.78, 0.66, qxa, qxb, n_arc=24)
    bool_op(brick_obj, c_tp_in, "DIFFERENCE")

# Clean up internal overlapping coplanar faces in Gate_Brick via bmesh cleanup
bm_clean = bmesh.new()
bm_clean.from_mesh(brick_obj.data)
bmesh.ops.remove_doubles(bm_clean, verts=bm_clean.verts[:], dist=1e-4)
bmesh.ops.dissolve_degenerate(bm_clean, dist=1e-4, edges=bm_clean.edges[:])
ngons = [f for f in bm_clean.faces if len(f.verts) > 4]
bmesh.ops.triangulate(bm_clean, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
bmesh.ops.recalc_face_normals(bm_clean, faces=bm_clean.faces[:])
bm_clean.to_mesh(brick_obj.data)
bm_clean.free()

# ==============================================================================
# 1B. SMOOTH-RAMP PHYSICS COLLIDER (Gate_Collider, hide_render=True)
# ==============================================================================
# Built from the clean cut shell BEFORE adding stepped brick tread teeth so soldiers glide smoothly!
col_obj = brick_obj.copy()
col_obj.data = brick_obj.data.copy()
col_obj.name = col_obj.data.name = "Gate_Collider"
COLL.objects.link(col_obj)

bm_col_add = bmesh.new()
for sx in (-1.0, 1.0):
    # Rooftop stairwell safety balustrade guard wall (|X| in [6.34, 10.06], Y in [-0.15, +0.03], Z = 7.28..8.24).
    # It now starts at the west edge of the tower bench (6.36): the stair shaft carve had cut the bench open on its deck side.
    bxa, bxb = sorted((sx * 6.34, sx * 10.06))
    add_box_bm(bm_col_add, bxa, bxb, -0.15, 0.03, 7.28, 8.24)
    # Smooth exterior stoop ramp (|X| from 12.28 -> 11.435 rising Z = 0.02 -> 0.538, Y in [+0.05, +1.39])
    stoop_poly = [(sx * x, z) for (x, z) in ((11.34, -0.34), (12.28, -0.34), (12.28, 0.02), (11.435, 0.538), (11.34, 0.538))]
    make_profile_extrusion_y(bm_col_add, stoop_poly, 0.05, 1.39)
    # Exterior stoop cheek curbs
    cxa, cxb = sorted((sx * 11.36, sx * 12.285))
    add_box_bm(bm_col_add, cxa, cxb, -0.06, 0.07, -0.34, 0.72)
    add_box_bm(bm_col_add, cxa, cxb, 1.37, 1.50, -0.34, 0.72)
col_addon = new_mesh_obj("_col_addon", bm_col_add, "FG_BRICK")
bool_op(col_obj, col_addon, "UNION", use_self=True)

bm_cc = bmesh.new()
bm_cc.from_mesh(col_obj.data)
bmesh.ops.remove_doubles(bm_cc, verts=bm_cc.verts[:], dist=1e-4)
bmesh.ops.dissolve_degenerate(bm_cc, dist=1e-4, edges=bm_cc.edges[:])
bmesh.ops.triangulate(bm_cc, faces=bm_cc.faces[:])
bmesh.ops.recalc_face_normals(bm_cc, faces=bm_cc.faces[:])
bm_cc.to_mesh(col_obj.data)
bm_cc.free()
col_obj.hide_render = True

# ==============================================================================
# 1C. VISUAL STAIR TREADS & ROOFTOP STAIRWELL SAFETY BALUSTRADE (Gate_Brick)
# ==============================================================================
bm_vis = bmesh.new()
bm_vis.from_mesh(brick_obj.data)
for sx in (-1.0, 1.0):
    # Rooftop safety balustrade guarding open Flight 2 shaft (runs over the tower bench too: closes its open face)
    bxa, bxb = sorted((sx * 6.36, sx * 10.04))
    add_box_bm(bm_vis, bxa, bxb, -0.14, 0.02, 7.34, 8.20)
    # Flight 1 visual brick steps (20 steps: |X|=11.08, Z=0.54 -> |X|=6.44, Z=4.32, Y in [+0.14, +1.30])
    n1 = 20
    for i in range(n1):
        ax0 = 11.08 - i * (4.64 / n1)
        ax1 = 11.08 - (i + 1) * (4.64 / n1)
        z0 = 0.54 + i * (3.78 / n1) - 0.04
        z1 = 0.54 + (i + 1) * (3.78 / n1) - 0.025  # leave 2.5cm for white stone nosing
        sxa, sxb = sorted((sx * ax0, sx * ax1))
        add_box_bm(bm_vis, sxa, sxb, 0.14, 1.30, z0, z1)
    # Flight 2 visual steps (16 steps: |X|=6.44, Z=4.32 -> |X|=10.04, Z=7.36, Y in [-1.30, -0.14])
    n2 = 16
    for i in range(n2):
        ax0 = 6.44 + i * (3.60 / n2)
        ax1 = 6.44 + (i + 1) * (3.60 / n2)
        z0 = 4.32 + i * (3.04 / n2) - 0.04
        z1 = 4.32 + (i + 1) * (3.04 / n2) - 0.025
        sxa, sxb = sorted((sx * ax0, sx * ax1))
        add_box_bm(bm_vis, sxa, sxb, -1.30, -0.14, z0, z1)

ngons_v = [f for f in bm_vis.faces if len(f.verts) > 4]
bmesh.ops.triangulate(bm_vis, faces=ngons_v, quad_method="BEAUTY", ngon_method="BEAUTY")
bmesh.ops.recalc_face_normals(bm_vis, faces=bm_vis.faces[:])
bm_vis.to_mesh(brick_obj.data)
bm_vis.free()


# ==============================================================================
# 2. WHITE STONE / MARBLE DADO PLINTH (FG_PLINTH)
# ==============================================================================
bm_plinth = bmesh.new()
PLINTH_OUT = 0.042  # 4.2 cm proud of brick face
CAP_OUT = 0.062

# Inner piers: [-7.46, -5.04] and [5.04, 7.46]
INNER_PIERS = [
    (-(PED_XC - PED_W * 0.5), -MAIN_HW),
    (MAIN_HW, PED_XC - PED_W * 0.5),
]
for px0, px1 in INNER_PIERS:
    nx = max(2, round((px1 - px0) / 0.82))
    ny = 4
    xs = np.linspace(px0 - PLINTH_OUT, px1 + PLINTH_OUT, nx + 1)
    ys = np.linspace(-Y_WALL - PLINTH_OUT, Y_WALL + PLINTH_OUT, ny + 1)
    add_box_bm(bm_plinth, px0 - PLINTH_OUT + 0.008, px1 + PLINTH_OUT - 0.008,
               -Y_WALL - PLINTH_OUT + 0.008, Y_WALL + PLINTH_OUT - 0.008, Z_BASE, Z_PLINTH)
    for z0, z1 in ((Z_BASE, 0.56), (0.56, Z_PLINTH)):
        for ix in range(nx):
            add_box_bm(bm_plinth, float(xs[ix]) + 0.002, float(xs[ix + 1]) - 0.002,
                       -Y_WALL - PLINTH_OUT, -Y_WALL - PLINTH_OUT + 0.025, z0 + 0.002, z1 - 0.002, bevel=0.004)
            add_box_bm(bm_plinth, float(xs[ix]) + 0.002, float(xs[ix + 1]) - 0.002,
                       Y_WALL + PLINTH_OUT - 0.025, Y_WALL + PLINTH_OUT, z0 + 0.002, z1 - 0.002, bevel=0.004)
        for iy in range(ny):
            add_box_bm(bm_plinth, px0 - PLINTH_OUT, px0 - PLINTH_OUT + 0.025,
                       float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, z0 + 0.002, z1 - 0.002, bevel=0.004)
            add_box_bm(bm_plinth, px1 + PLINTH_OUT - 0.025, px1 + PLINTH_OUT,
                       float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, z0 + 0.002, z1 - 0.002, bevel=0.004)
    add_box_bm(bm_plinth, px0 - CAP_OUT, px1 + CAP_OUT,
               -Y_WALL - CAP_OUT, Y_WALL + CAP_OUT, Z_PLINTH, Z_PLINTH + 0.055, bevel=0.010)

# Outer piers (|X| in [8.96, 11.435]): constructed cleanly around outermost-end doorway (Y in [0.16, 1.28], Z >= 0.54)
# with ZERO boolean cuts so every stone course & seam stays 100% crisp!
AX_IN = PED_XC + PED_W * 0.5   # 8.96
AX_OUT = W_HALF                # 11.435
for sx in (-1.0, 1.0):
    def sx_box(ax0, ax1, y0, y1, z0, z1, bevel=0.0):
        x0, x1 = sorted((sx * ax0, sx * ax1))
        add_box_bm(bm_plinth, x0, x1, y0, y1, z0, z1, bevel=bevel)

    nx = max(2, round((AX_OUT - AX_IN) / 0.82))
    ny = 4
    axs = np.linspace(AX_IN - PLINTH_OUT, AX_OUT + PLINTH_OUT, nx + 1)
    ys = np.linspace(-Y_WALL - PLINTH_OUT, Y_WALL + PLINTH_OUT, ny + 1)

    # Lower foundation course (Z_BASE = -0.35 .. 0.54): full-pier core + doorway threshold + lower slabs
    sx_box(AX_IN - PLINTH_OUT + 0.008, AX_OUT + PLINTH_OUT - 0.008,
           -Y_WALL - PLINTH_OUT + 0.008, Y_WALL + PLINTH_OUT - 0.008, Z_BASE, 0.54)
    for ix in range(nx):
        sx_box(float(axs[ix]) + 0.002, float(axs[ix + 1]) - 0.002,
               -Y_WALL - PLINTH_OUT, -Y_WALL - PLINTH_OUT + 0.025, Z_BASE + 0.002, 0.54 - 0.002, bevel=0.004)
        sx_box(float(axs[ix]) + 0.002, float(axs[ix + 1]) - 0.002,
               Y_WALL + PLINTH_OUT - 0.025, Y_WALL + PLINTH_OUT, Z_BASE + 0.002, 0.54 - 0.002, bevel=0.004)
    for iy in range(ny):
        sx_box(AX_IN - PLINTH_OUT, AX_IN - PLINTH_OUT + 0.025,
               float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, Z_BASE + 0.002, 0.54 - 0.002, bevel=0.004)
        sx_box(AX_OUT + PLINTH_OUT - 0.025, AX_OUT + PLINTH_OUT,
               float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, Z_BASE + 0.002, 0.54 - 0.002, bevel=0.004)

    # Upper course (0.54 .. Z_PLINTH): core split cleanly around Flight 1 stairwell (|X| >= 10.10, Y in [0.14, 1.30])
    sx_box(AX_IN - PLINTH_OUT + 0.008, 10.10, -Y_WALL - PLINTH_OUT + 0.008, Y_WALL + PLINTH_OUT - 0.008, 0.54, Z_PLINTH)
    sx_box(10.08, AX_OUT + PLINTH_OUT - 0.008, -Y_WALL - PLINTH_OUT + 0.008, 0.152, 0.54, Z_PLINTH)
    sx_box(10.08, AX_OUT + PLINTH_OUT - 0.008, 1.288, Y_WALL + PLINTH_OUT - 0.008, 0.54, Z_PLINTH)

    # Full-span -Y & +Y upper-course slabs (seam at Z=0.54 aligns with lower foundation & stoop landing)
    for ix in range(nx):
        sx_box(float(axs[ix]) + 0.002, float(axs[ix + 1]) - 0.002,
               -Y_WALL - PLINTH_OUT, -Y_WALL - PLINTH_OUT + 0.025, 0.542, Z_PLINTH - 0.002, bevel=0.004)
        sx_box(float(axs[ix]) + 0.002, float(axs[ix + 1]) - 0.002,
               Y_WALL + PLINTH_OUT - 0.025, Y_WALL + PLINTH_OUT, 0.542, Z_PLINTH - 0.002, bevel=0.004)
    # Inner pedestrian-arch return slabs
    for iy in range(ny):
        sx_box(AX_IN - PLINTH_OUT, AX_IN - PLINTH_OUT + 0.025,
               float(ys[iy]) + 0.002, float(ys[iy + 1]) - 0.002, 0.542, Z_PLINTH - 0.002, bevel=0.004)
    # Outer-end upper slabs ONLY outside doorway Y in [0.16, 1.28] + doorway reveal returns
    for y_lo, y_hi in ((-Y_WALL - PLINTH_OUT + 0.002, -0.79), (-0.786, 0.158), (1.282, Y_WALL + PLINTH_OUT - 0.002)):
        sx_box(AX_OUT + PLINTH_OUT - 0.025, AX_OUT + PLINTH_OUT, y_lo, y_hi, 0.542, Z_PLINTH - 0.002, bevel=0.004)
    sx_box(11.08, AX_OUT + PLINTH_OUT - 0.002, 0.135, 0.160, 0.542, Z_PLINTH - 0.002, bevel=0.004)
    sx_box(11.08, AX_OUT + PLINTH_OUT - 0.002, 1.280, 1.305, 0.542, Z_PLINTH - 0.002, bevel=0.004)

    # Molded Plinth Drip Cap Ledge split cleanly around doorway
    sx_box(AX_IN - CAP_OUT, 10.10, -Y_WALL - CAP_OUT, Y_WALL + CAP_OUT, Z_PLINTH, Z_PLINTH + 0.055, bevel=0.010)
    sx_box(10.05, AX_OUT + CAP_OUT, -Y_WALL - CAP_OUT, 0.16, Z_PLINTH, Z_PLINTH + 0.055, bevel=0.010)
    sx_box(10.05, AX_OUT + CAP_OUT, 1.28, Y_WALL + CAP_OUT, Z_PLINTH, Z_PLINTH + 0.055, bevel=0.010)

    # 3-step exterior stone stoop + flanking stone cheek curbs outside |X| = 11.435 m
    for (ax0, ax1, z_top) in ((11.995, 12.275, 0.18), (11.715, 11.995, 0.36), (11.435, 11.715, 0.54)):
        sx_box(ax0, ax1, 0.06, 1.38, Z_BASE, z_top, bevel=0.006)
    sx_box(11.435, 12.275, -0.06, 0.06, Z_BASE, 0.72, bevel=0.006)
    sx_box(11.435, 12.275, 1.38, 1.50, Z_BASE, 0.72, bevel=0.006)

ngons_p = [f for f in bm_plinth.faces if len(f.verts) > 4]
if ngons_p:
    bmesh.ops.triangulate(bm_plinth, faces=ngons_p, quad_method="BEAUTY", ngon_method="BEAUTY")
bmesh.ops.recalc_face_normals(bm_plinth, faces=bm_plinth.faces[:])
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


def add_arch_band_x(bm, yc, r_in, r_out, hw, zc, x0, x1, n_seg=24, bevel=0.005):
    """Curved arch molding band extruded along X from min(x0,x1) to max(x0,x1)."""
    xa, xb = min(x0, x1), max(x0, x1)
    ys = np.linspace(-hw, hw, n_seg + 1)
    inner = [(yc + float(y), zc + math.sqrt(max(0.01, r_in * r_in - y * y))) for y in ys]
    outer = [(yc + float(y), zc + math.sqrt(max(0.01, r_out * r_out - y * y))) for y in reversed(ys)]
    pts = inner + outer
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0:
        pts = list(reversed(pts))
    lv = [bm.verts.new((xa, py, pz)) for (py, pz) in pts]
    rv = [bm.verts.new((xb, py, pz)) for (py, pz) in pts]
    bm.faces.new(lv)
    bm.faces.new(rv[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((lv[j], lv[i], rv[i], rv[j]))
    if bevel > 0.0:
        edges = list({e for v in lv + rv for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)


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

# Projecting Stone Sills for the 4 Arched Windows (X = +-8.21, Z = 4.15..4.23, extended inward to stairwell)
for sx in (-1.0, 1.0):
    for sy in (-1.0, 1.0):
        ys0 = -Y_WALL - 0.075 if sy < 0 else 1.26
        ys1 = -1.26 if sy < 0 else Y_WALL + 0.075
        add_box_bm(bm_trim, sx * PED_XC - 0.50, sx * PED_XC + 0.50, ys0, ys1, WIN_Z0 - 0.065, WIN_Z0 + 0.005, bevel=0.006)

# B2. Molded Arched Surrounds for Outermost Entrances & Rooftop Turret Portals, Stairwell Balustrade Coping & Stair Nosings
for sx in (-1.0, 1.0):
    # Outermost-end arched doorway surround (|X| = 11.435)
    dxa, dxb = sorted((sx * 11.425, sx * 11.480))
    add_box_bm(bm_trim, dxa, dxb, 0.04, 0.16, Z_PLINTH + 0.055, 2.32, bevel=0.005)
    add_box_bm(bm_trim, dxa, dxb, 1.28, 1.40, Z_PLINTH + 0.055, 2.32, bevel=0.005)
    add_arch_band_x(bm_trim, 0.72, 0.56, 0.68, 0.66, 2.30, dxa, dxb, n_seg=24, bevel=0.005)

    # Outer Turret Portal surround (|X| = 7.00..7.36 -> trim protruding 3cm on both faces)
    txa, txb = sorted((sx * 6.97, sx * 7.39))
    add_arch_band_x(bm_trim, 0.66, 0.58, 0.68, 0.66, 8.86, txa, txb, n_seg=24, bevel=0.004)
    # Inner Turret Portal surround (|X| = 5.32..5.68 -> trim protruding 3cm on both faces)
    ixa, ixb = sorted((sx * 5.29, sx * 5.71))
    add_arch_band_x(bm_trim, 0.52, 0.66, 0.76, 0.74, 8.78, ixa, ixb, n_seg=24, bevel=0.004)

    # Rooftop stairwell safety balustrade coping (Z = 8.20..8.26), same length as the wall
    bxa, bxb = sorted((sx * 6.36, sx * 10.04))
    add_box_bm(bm_trim, bxa, bxb, -0.16, 0.04, 8.20, 8.26, bevel=0.006)

    # White stone stair tread nosings (Flight 1: 20 steps, Flight 2: 16 steps)
    n1 = 20
    for i in range(n1):
        ax0 = 11.08 - i * (4.64 / n1)
        ax1 = 11.08 - (i + 1) * (4.64 / n1)
        z_top = 0.54 + (i + 1) * (3.78 / n1)
        sxa, sxb = sorted((sx * (ax0 + 0.018), sx * ax1))
        add_box_bm(bm_trim, sxa, sxb, 0.14, 1.30, z_top - 0.028, z_top, bevel=0.004)
    n2 = 16
    for i in range(n2):
        ax0 = 6.44 + i * (3.60 / n2)
        ax1 = 6.44 + (i + 1) * (3.60 / n2)
        z_top = 4.32 + (i + 1) * (3.04 / n2)
        sxa, sxb = sorted((sx * (ax0 - 0.018), sx * ax1))
        add_box_bm(bm_trim, sxa, sxb, -1.30, -0.14, z_top - 0.028, z_top, bevel=0.004)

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
# 4. YELLOW PAINTED WOODEN ARCHED WINDOWS + TWO-SIDED GLASS (FG_WOOD, FG_GLASS)
# ==============================================================================
bm_wood = bmesh.new()
bm_glass = bmesh.new()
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
        wy = (-Y_WALL + 0.24) if sy < 0 else (Y_WALL - 0.24)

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

        # Two-sided glass pane (front & back faces at +-4mm with opposite normals so visible inside & outside!)
        for y_plane, flip in ((wy - 0.004, True), (wy + 0.004, False)):
            g_pts = [(wxc - WIN_W * 0.48, y_plane, WIN_Z0 + 0.02)]
            for i in range(17):
                a = -math.pi * 0.5 + math.pi * (i / 16)
                g_pts.append((wxc + WIN_R * 0.96 * math.sin(a), y_plane, WIN_SPRING + WIN_R * 0.96 * math.cos(a)))
            g_pts.append((wxc + WIN_W * 0.48, y_plane, WIN_Z0 + 0.02))
            vs = [bm_glass.verts.new(p) for p in (g_pts[::-1] if flip else g_pts)]
            bm_glass.faces.new(vs)

wood_obj = new_mesh_obj("Gate_Wood", bm_wood, "FG_WOOD")
glass_obj = new_mesh_obj("Gate_Glass", bm_glass, "FG_GLASS")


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


# Twin Flagpoles on Turret South Parapet Piers (leaving Z=7.36 Turret Court walkway 100% unobstructed!)
for sx in (-1.0, 1.0):
    tx_mid = sx * (TURRET_X0 + TURRET_X1) * 0.5
    add_cylinder_z(bm_metal, tx_mid, -1.52, Z_TURRET_WALL - 0.05, 11.95, 0.032, 0.018, segs=16)
    # Base flange + top finial sphere
    add_cylinder_z(bm_metal, tx_mid, -1.52, Z_TURRET_WALL - 0.02, Z_TURRET_WALL + 0.06, 0.09, 0.07, segs=16)
    res = bmesh.ops.create_icosphere(bm_metal, subdivisions=2, radius=0.055)
    for v in res["verts"]:
        v.co += Vector((tx_mid, -1.52, 11.99))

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
UV_RECTS = dict(PL.UV_RECTS)   # 612 px/m in both directions on every piece (see plaque_layout.py)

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
# Segments are equal in ARC length (radial cuts), so letters are not skewed towards the ends; each strip is cut into
# three atlas pieces (text | crest | text) of equal texel density. k runs along the viewer's left -> right.
n_aseg = PL.N_SEG
ARCH_STRIP_CLIP_X = 5.12          # inner face of the pilasters / end of the moulding
for sy, tag in ((-1.0, "farewell"), (1.0, "welcome")):
    # 8 cm off the wall: the Trim arch band's front face is only 2.5 mm behind 5.8 cm (z-fighting bars in game), so 2.5 cm clear of it
    yp = -Y_WALL - 0.080 if sy < 0 else Y_WALL + 0.080
    side = PL.SIDE_SEGS
    for k in range(n_aseg):
        # On -Y face (viewer at -Y looking +Y) the viewer's left is -X; on +Y face it is +X
        th_a = -PL.THETA_MAX + 2.0 * PL.THETA_MAX * k / n_aseg
        th_b = -PL.THETA_MAX + 2.0 * PL.THETA_MAX * (k + 1) / n_aseg
        xs = 1.0 if sy < 0 else -1.0
        def rpt(th, r):
            return (xs * r * math.sin(th), yp, MAIN_ZC + r * math.cos(th))
        if k < side:
            piece, j, n_p = "L", k, side
        elif k < side + PL.CREST_SEGS:
            piece, j, n_p = "C", k - side, PL.CREST_SEGS
        else:
            piece, j, n_p = "R", k - side - PL.CREST_SEGS, side
        u0, v0, u1, v1 = UV_RECTS["arch_%s_%s" % (tag, piece)]
        ua = u0 + (u1 - u0) * (j / n_p)
        ub = u0 + (u1 - u0) * ((j + 1) / n_p)
        # The radial end cut of the first/last segment reaches x = R_HI * sin(THETA_MAX) = 5.27 m at its outer corner, but the
        # arch moulding behind it ends at 5.14 m (the strip used to poke out beside the pilaster): clip every segment to
        # |x| <= ARCH_STRIP_CLIP_X, carrying the UV along the straight edges so the lettering does not move.
        quad = [(rpt(th_a, ARCH_R_PANEL_LO), (ua, v0)), (rpt(th_b, ARCH_R_PANEL_LO), (ub, v0)),
                (rpt(th_b, ARCH_R_PANEL_HI), (ub, v1)), (rpt(th_a, ARCH_R_PANEL_HI), (ua, v1))]
        for sgn in (1.0, -1.0):
            clipped = []
            for i in range(len(quad)):
                (p, uvp), (q, uvq) = quad[i], quad[(i + 1) % len(quad)]
                fp, fq = sgn * p[0] - ARCH_STRIP_CLIP_X, sgn * q[0] - ARCH_STRIP_CLIP_X
                if fp <= 0.0:
                    clipped.append((p, uvp))
                if (fp < 0.0 < fq) or (fq < 0.0 < fp):
                    t = fp / (fp - fq)
                    clipped.append((tuple(p[a] + t * (q[a] - p[a]) for a in range(3)),
                                    (uvp[0] + t * (uvq[0] - uvp[0]), uvp[1] + t * (uvq[1] - uvp[1]))))
            quad = clipped
        if len(quad) < 3:
            continue
        f_strip = bm_plaque.faces.new([bm_plaque.verts.new(p) for p, _ in quad])
        for loop, (_, uv_co) in zip(f_strip.loops, quad):
            loop[uv_plaque].uv = uv_co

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

# 3. Welcome (+Y) Left & Right Panels WITH Real 3D Bas-Relief Monk-Robed Winged Eagle inside Recessed Niche!
# Viewer at +Y looking -Y: viewer's LEFT is +X (+10.17), viewer's RIGHT is -X (-10.17)!
yp_w = Y_WALL + 0.022
NX, NZ, RELIEF_TRIS = 138, 224, 19000          # 1 cm cells, then thinned out where the stone is flat
_, h_adler_mesh, _, _ = build_adler_height_and_masks(NX + 1, NZ + 1)
# Lower tablet spans Z in [2.45, 3.48], upper relief niche spans Z in [3.56, 5.80]
# (3.48..3.56 is covered by FG_TRIM horizontal divider bar)
V_TAB_TOP_FRAC = (3.48 - OUTER_PLAQUE_Z0) / (OUTER_PLAQUE_Z1 - OUTER_PLAQUE_Z0)   # 0.3075
V_NICHE_BOT_FRAC = (3.56 - OUTER_PLAQUE_Z0) / (OUTER_PLAQUE_Z1 - OUTER_PLAQUE_Z0) # 0.3313

for sx, key in ((1.0, "buddha_left"), (-1.0, "buddha_right")):
    xc = sx * PLAQUE_XC
    hw = OUTER_PLAQUE_W * 0.5
    u0, v0, u1, v1 = UV_RECTS[key]
    dv = v1 - v0

    # 3A. Lower flat historical inscription quad (Z = 2.45..3.48)
    add_uv_quad(
        bm_plaque, uv_plaque,
        (xc + hw, yp_w, OUTER_PLAQUE_Z0), (xc - hw, yp_w, OUTER_PLAQUE_Z0),
        (xc - hw, yp_w, 3.48), (xc + hw, yp_w, 3.48),
        (u0, v0, u1, v0 + dv * V_TAB_TOP_FRAC)
    )

    # 3B. Upper displaced Monk-Eagle relief (Z = 3.56..5.80)
    bm_rel = bmesh.new()
    uv_rel = bm_rel.loops.layers.uv.new("UVMap")
    v_sub0 = v0 + dv * V_NICHE_BOT_FRAC
    grid_v = []
    for iz in range(NZ + 1):
        vz = iz / NZ
        z = 3.56 + (OUTER_PLAQUE_Z1 - 3.56) * vz
        row = []
        for ix in range(NX + 1):
            ux = ix / NX
            x = (xc + hw) - (2.0 * hw) * ux
            disp_y = yp_w + float(h_adler_mesh[NZ - iz, ix])
            row.append(bm_rel.verts.new((x, disp_y, z)))
        grid_v.append(row)

    for iz in range(NZ):
        for ix in range(NX):
            v_bl = grid_v[iz][ix]
            v_br = grid_v[iz][ix + 1]
            v_tr = grid_v[iz + 1][ix + 1]
            v_tl = grid_v[iz + 1][ix]
            f = bm_rel.faces.new((v_bl, v_br, v_tr, v_tl))
            f.smooth = True
            ua = u0 + (u1 - u0) * (ix / NX)
            ub = u0 + (u1 - u0) * ((ix + 1) / NX)
            va = v_sub0 + (v1 - v_sub0) * (iz / NZ)
            vb = v_sub0 + (v1 - v_sub0) * ((iz + 1) / NZ)
            for loop, uv_co in zip(f.loops, ((ua, va), (ub, va), (ub, vb), (ua, vb))):
                loop[uv_rel].uv = uv_co
    me_rel = bpy.data.meshes.new("relief")
    bm_rel.to_mesh(me_rel)
    bm_rel.free()
    ob_rel = bpy.data.objects.new("relief", me_rel)
    bpy.context.scene.collection.objects.link(ob_rel)
    thin = ob_rel.modifiers.new("thin", "DECIMATE")
    thin.ratio = RELIEF_TRIS / (2.0 * NX * NZ)
    thin.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    me_thin = bpy.data.meshes.new_from_object(ob_rel.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm_plaque.from_mesh(me_thin)
    print("relief %s: %d triangles" % (key, len(me_thin.polygons)))
    bpy.data.objects.remove(ob_rel, do_unlink=True)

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

# Every plaque face must look away from the gate: +Y faces towards +Y, -Y faces towards -Y. recalc_face_normals cannot decide this
# for isolated single quads (the arch inscription strips) and flipped about 1 in 5 of them, which the game then culls (dark
# recessed bars in the band). So orient explicitly instead of recalculating.
bm_plaque.normal_update()
_wrong = [f for f in bm_plaque.faces if f.normal.y * (1.0 if f.calc_center_median().y > 0 else -1.0) < 0.0]
if _wrong:
    bmesh.ops.reverse_faces(bm_plaque, faces=_wrong)
print("plaque faces turned to face outward:", len(_wrong), "of", len(bm_plaque.faces))
bm_plaque.normal_update()
assert not [f for f in bm_plaque.faces if f.normal.y * (1.0 if f.calc_center_median().y > 0 else -1.0) < 0.0], "plaque face still faces the wall"
plaque_obj = new_mesh_obj("Gate_Plaque", bm_plaque, "FG_PLAQUE", recalc=False)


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


# Also give Gate_Glass and Gate_Metal clean UVs
for simple_ob in (glass_obj, metal_obj):
    unwrap_upright_multi_sheet(simple_ob)

uv_metrics = {}
for m_ob, key in ((brick_obj, "Brick"), (trim_obj, "Trim"), (plinth_obj, "Plinth")):
    uv_metrics[key] = round(unwrap_upright_multi_sheet(m_ob), 4)

# Verify total triangle counts per visual object (keep Gate_Collider hidden from renders & recorded separately)
summary = {}
for ob in bpy.context.scene.objects:
    if ob.type == "MESH" and ob.name != "Gate_Collider":
        ob.data.calc_loop_triangles()
        summary[ob.name] = len(ob.data.loop_triangles)
col_obj.data.calc_loop_triangles()
col_obj.hide_render = True
print("Geometry triangle summary:", summary, "Total visual tris:", sum(summary.values()), "Collider tris:", len(col_obj.data.loop_triangles))

with open(os.path.join(SCRATCH, "geo_metrics.json"), "w") as f:
    json.dump({"uv_metres_per_uv": uv_metrics, "tris": summary, "collider_tris": len(col_obj.data.loop_triangles)}, f, indent=2)

out_blend = os.path.join(SCRATCH, "gate_geo.blend")
bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=False)
print("Saved", out_blend)
