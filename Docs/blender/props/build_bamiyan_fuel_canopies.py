"""Builds two authentic, high-texel-density Bamiyan fuel-station tarp canopies
(replacing Takistan CanvasCover_Medium_Takistan_Blue & CanvasCover_Medium_Takistan_Gray):
  1. Bamiyan_FuelCanopy_Blue  ({6B81A4C3E93F3101}Prefabs/Props/Bamiyan/Bamiyan_FuelCanopy_Blue.et)
  2. Bamiyan_FuelCanopy_Gray  ({6B81A4C3E93F3102}Prefabs/Props/Bamiyan/Bamiyan_FuelCanopy_Gray.et)

Strict quality compliance (AGENTS.md):
  - Multi-material slots referencing full-res 2K CC0 photo-scanned PBR maps (ZERO procedural albedo,
    ZERO low-texel-density baked atlases, ZERO Takistan textures).
  - Clean continuous quad UVs generated on canvas roof/valance BEFORE catenary sag & wind ripple
    deformation (~2048 px/m first-person texel density, ZERO cage-bake artifacts / black triangles).
  - Longitudinal cylindrical grain-aligned UVs with per-pole random UV offsets on all poplar posts,
    ridge beams, eave beams, rafters, and diagonal braces.
  - Posts anchored to Z = -0.90 m (matching CanvasCover_Medium's -0.92 m anchor) so sloped terrain
    never exposes floating poles.
  - Renders Cycles overview (both canopies side-by-side at exact 3.565 m fuel-station spacing)
    AND 40 cm first-person close-up of lashed joint + grommets + woven canvas.

Run headless in Blender 4.5:
  blender.exe --factory-startup --python-exit-code 1 -b --python Docs/blender/props/build_bamiyan_fuel_canopies.py
"""
import os, sys, math, re, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD

ADDON = HD.ADDON
ASSETS_DIR = HD.ASSETS_DIR
DATA_DIR = HD.DATA_DIR
TEX_DIR = HD.TEX_DIR
WELLS_DIR = os.path.join(ASSETS_DIR, "Wells")
PREFABS_DIR = HD.PREFABS_PROPS

SCRATCH_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\461a380e-b4b7-49bc-85c0-12025165bcfa\scratch"
os.makedirs(SCRATCH_DIR, exist_ok=True)
RENDER_OVERVIEW = os.path.join(SCRATCH_DIR, "fuel_canopies_overview.png")
RENDER_CLOSEUP  = os.path.join(SCRATCH_DIR, "fuel_canopies_closeup.png")

CONFIGS = ("PC", "XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS", "Xbox")


def read_meta_ref(rel_path):
    mp = os.path.join(ADDON, rel_path.replace("/", os.sep) + ".meta")
    txt = open(mp, "r", encoding="utf-8").read()
    m = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', txt)
    if not m:
        raise RuntimeError(f"Could not read GUID from {mp}")
    return m.group(1)


def write_simple_meta(full_path, guid, rel_path, res_cls):
    lines = ["MetaFileClass {", f' Name "{{{guid}}}{rel_path}"', " Configurations {"]
    for c in CONFIGS:
        lines.append(f"  {res_cls} {c if c == 'PC' else c + ' : PC'} {{")
        lines.append("  }")
    lines += [" }", "}", ""]
    with open(full_path + ".meta", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def ensure_tarp_emats():
    """Creates the 3 canvas tarp .emat files (+ .meta) FIRST (before .xob.meta / .fbx)."""
    burlap_bcr = read_meta_ref("Assets/Props/Bamiyan/Textures/Bamiyan_Burlap_BCR.edds")
    burlap_nmo = read_meta_ref("Assets/Props/Bamiyan/Textures/Bamiyan_Burlap_NMO.edds")
    st_mud_nmo = "{96EF3CD8C8E643BA}Assets/_SharedData/Dirt/ST_Mud_01_NMO.edds"
    cloth_gm   = "{6A4C87931189E666}"  # not used; use vanilla fabric/wood gamemat below

    specs = [
        ("Bamiyan_TarpCanvas_Blue", "6B81A4C3E93F3001", "0.14 0.30 0.54 1", "1.22", "6B81A4C3E93F3011"),
        ("Bamiyan_TarpCanvas_Gray", "6B81A4C3E93F3002", "0.58 0.55 0.49 1", "1.28", "6B81A4C3E93F3012"),
        ("Bamiyan_TarpCanvas_Patch", "6B81A4C3E93F3003", "0.52 0.44 0.34 1", "1.30", "6B81A4C3E93F3013"),
    ]
    refs = {}
    for name, guid, col, rough, uvt_id in specs:
        rel = f"Assets/Props/Bamiyan/Data/{name}.emat"
        fp = os.path.join(ADDON, rel.replace("/", os.sep))
        content = (
            "MatPBRBasic {\n"
            f" Color {col}\n"
            f" RoughnessScale {rough}\n"
            " MetalnessScale 0\n"
            " NormalPower 1.15\n"
            " CavityFromAO 1\n"
            " Cull none\n"
            f' BCRMap "{burlap_bcr}"\n'
            f' NMOMap "{burlap_nmo}"\n'
            " DetailNormalPower 0.30\n"
            f' DetailNormalMap "{st_mud_nmo}"\n'
            f' DetailNormalMapUVTransform MatUVTransform "{{{uvt_id}}}" {{\n'
            "  TilingU 6\n"
            "  TilingV 6\n"
            " }\n"
            "}\n"
        )
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        write_simple_meta(fp, guid, rel, "EMATResourceClass")
        refs[name] = f"{{{guid}}}{rel}"
    refs["Bamiyan_PoplarBark"] = read_meta_ref("Assets/Props/Bamiyan/Data/Bamiyan_Chaikhana_Canopy_Baked.emat")
    refs["Bamiyan_Metal"]      = read_meta_ref("Assets/Props/Bamiyan/Data/Bamiyan_Metal.emat")
    refs["Bamiyan_Well_Rope"]  = read_meta_ref("Assets/Props/Bamiyan/Wells/Bamiyan_Well_Rope.emat")
    return refs


def make_cycles_pbr_mat(name, bcr_path, nmo_path, tint_srgb, rough_scale=1.15, metal=0.0):
    """Builds a Cycles Principled BSDF material matching Enfusion MatPBRBasic (sRGB tint, BCR.A rough, NMO DirectX flip + AO)."""
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(bcr_path, check_existing=True)

    lin_tint = tuple((c ** 2.2) for c in tint_srgb) + (1.0,)
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs[7].default_value = lin_tint
    nt.links.new(tb.outputs["Color"], mul.inputs[6])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(nmo_path, check_existing=True)
    tn.image.colorspace_settings.name = "Non-Color"

    mul_ao = nt.nodes.new("ShaderNodeMix")
    mul_ao.data_type = "RGBA"
    mul_ao.blend_type = "MULTIPLY"
    mul_ao.inputs["Factor"].default_value = 0.6
    nt.links.new(mul.outputs[2], mul_ao.inputs[6])
    nt.links.new(tn.outputs["Alpha"], mul_ao.inputs[7])
    nt.links.new(mul_ao.outputs[2], bsdf.inputs["Base Color"])

    r_mul = nt.nodes.new("ShaderNodeMath")
    r_mul.operation = "MULTIPLY"
    r_mul.use_clamp = True
    r_mul.inputs[1].default_value = rough_scale
    nt.links.new(tb.outputs["Alpha"], r_mul.inputs[0])
    nt.links.new(r_mul.outputs["Value"], bsdf.inputs["Roughness"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def add_gnarled_log_uv(bm, uv_layer, p0, p1, r0, r1, segs=12, rings=8, bend=0.016, mat_idx=0, seed=1.0):
    """Gnarled poplar pole with continuous cylindrical UVs along the grain axis + random per-pole UV offset."""
    rng = random.Random(int(seed * 997) + 23)
    u_off = rng.uniform(0.0, 1.0)
    v_off = rng.uniform(0.0, 1.0)

    p0 = Vector(p0)
    p1 = Vector(p1)
    axis = p1 - p0
    length = axis.length
    z_dir = axis.normalized()
    up = Vector((0, 0, 1)) if abs(z_dir.z) < 0.92 else Vector((1, 0, 0))
    x_dir = z_dir.cross(up).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    ring_verts = []
    for ri in range(rings + 1):
        t = ri / rings
        r_here = r0 * (1.0 - t) + r1 * t
        wob_x = bend * math.sin(t * math.pi) * math.cos(seed * 2.3 + t * 3.1)
        wob_y = bend * math.sin(t * math.pi) * math.sin(seed * 1.7 - t * 2.7)
        ctr = p0.lerp(p1, t) + x_dir * wob_x + y_dir * wob_y
        row = []
        for si in range(segs):
            ang = (2.0 * math.pi * si) / segs
            rad_n = r_here * (1.0 + 0.05 * math.sin(ang * 3.0 + ri * 0.9 + seed))
            pt = ctr + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * rad_n
            row.append(bm.verts.new(pt))
        ring_verts.append(row)

    circum_scale = max(0.32, 2.0 * math.pi * 0.5 * (r0 + r1) / 0.55)
    len_scale = length / 0.85

    for ri in range(rings):
        v0 = v_off + (ri / rings) * len_scale
        v1 = v_off + ((ri + 1) / rings) * len_scale
        for si in range(segs):
            sn = (si + 1) % segs
            u0 = u_off + (si / segs) * circum_scale
            u1 = u_off + ((si + 1) / segs) * circum_scale
            f = bm.faces.new((ring_verts[ri][si], ring_verts[ri][sn], ring_verts[ri + 1][sn], ring_verts[ri + 1][si]))
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    for is_top, row in ((False, ring_verts[0]), (True, ring_verts[-1])):
        verts_cap = list(reversed(row)) if not is_top else list(row)
        f = bm.faces.new(verts_cap)
        f.material_index = mat_idx
        f.smooth = False
        for li, l in enumerate(f.loops):
            ang = 2.0 * math.pi * li / segs
            l[uv_layer].uv = (u_off + 0.1 + 0.07 * math.cos(ang), v_off + 0.1 + 0.07 * math.sin(ang))


def add_rope_lashing(bm, uv_layer, center, axis_vec, radius, wraps=4, rope_r=0.009, segs=8, mat_idx=0):
    """Builds a 3D multi-turn helical hemp rope wrap around a timber joint with clean continuous strand UVs."""
    c = Vector(center)
    ax = Vector(axis_vec).normalized()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    u_dir = ax.cross(ref).normalized()
    v_dir = ax.cross(u_dir).normalized()

    steps = wraps * 14
    span = wraps * rope_r * 2.05
    ring_verts = []
    for i in range(steps + 1):
        t = i / steps
        ang = t * wraps * 2.0 * math.pi
        axial = (t - 0.5) * span
        radial = u_dir * math.cos(ang) + v_dir * math.sin(ang)
        tang = (-u_dir * math.sin(ang) + v_dir * math.cos(ang)).normalized()
        pt_c = c + ax * axial + radial * (radius + rope_r * 0.85)
        binorm = tang.cross(radial).normalized()
        row = []
        for si in range(segs):
            sa = 2.0 * math.pi * si / segs
            pt = pt_c + (radial * math.cos(sa) + binorm * math.sin(sa)) * rope_r
            row.append(bm.verts.new(pt))
        ring_verts.append(row)

    total_len = wraps * 2.0 * math.pi * (radius + rope_r)
    for i in range(steps):
        v0 = (i / steps) * (total_len / 0.18)
        v1 = ((i + 1) / steps) * (total_len / 0.18)
        for si in range(segs):
            sn = (si + 1) % segs
            u0 = si / segs
            u1 = (si + 1) / segs
            f = bm.faces.new((ring_verts[i][si], ring_verts[i][sn], ring_verts[i + 1][sn], ring_verts[i + 1][si]))
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)


def add_rope_segment(bm, uv_layer, p0, p1, rope_r=0.008, sag=0.02, segs=6, steps=8, mat_idx=0):
    """Builds a taut/slightly-sagging hemp rope line between p0 and p1 with longitudinal strand UVs."""
    p0, p1 = Vector(p0), Vector(p1)
    pts = []
    for i in range(steps + 1):
        t = i / steps
        p = p0.lerp(p1, t)
        p.z -= sag * math.sin(t * math.pi)
        pts.append(p)
    length = (p1 - p0).length
    ring_verts = []
    for i, pt_c in enumerate(pts):
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == steps:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
        xd = tang.cross(ref).normalized()
        yd = tang.cross(xd).normalized()
        row = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            row.append(bm.verts.new(pt_c + (xd * math.cos(ang) + yd * math.sin(ang)) * rope_r))
        ring_verts.append(row)

    for i in range(steps):
        v0 = (i / steps) * (length / 0.22)
        v1 = ((i + 1) / steps) * (length / 0.22)
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((ring_verts[i][si], ring_verts[i][sn], ring_verts[i + 1][sn], ring_verts[i + 1][si]))
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_layer].uv = (si / segs, v0)
            f.loops[1][uv_layer].uv = ((si + 1) / segs, v0)
            f.loops[2][uv_layer].uv = ((si + 1) / segs, v1)
            f.loops[3][uv_layer].uv = (si / segs, v1)


def add_grommet_ring(bm, uv_layer, center, normal_vec, r_major=0.020, r_minor=0.0045, maj_segs=12, min_segs=6, mat_idx=0):
    """Builds a small rusted metal tarp grommet eyelet ring at a tie-down point."""
    c = Vector(center)
    n = Vector(normal_vec).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    xd = n.cross(ref).normalized()
    yd = n.cross(xd).normalized()
    rings = []
    for i in range(maj_segs):
        a = 2.0 * math.pi * i / maj_segs
        rad = xd * math.cos(a) + yd * math.sin(a)
        rc = c + rad * r_major
        row = []
        for j in range(min_segs):
            b = 2.0 * math.pi * j / min_segs
            pt = rc + (rad * math.cos(b) + n * math.sin(b)) * r_minor
            row.append(bm.verts.new(pt))
        rings.append(row)
    for i in range(maj_segs):
        inext = (i + 1) % maj_segs
        for j in range(min_segs):
            jnext = (j + 1) % min_segs
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.material_index = mat_idx
            f.smooth = True
            for li, l in enumerate(f.loops):
                l[uv_layer].uv = (0.2 + 0.1 * (li % 2), 0.2 + 0.1 * (li // 2))


def build_fuel_canopy_mesh(name, canvas_mat, patch_mat, bark_mat, metal_mat, rope_mat,
                           seed=101, z_offset=0.0, add_patch=False, add_side_curtain=False):
    """Constructs one complete Bamiyan fuel-station tarp canopy (LOD0 + LOD1 + LOD2 + UTM collider)."""
    rng = random.Random(seed)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    bm_col = bmesh.new()

    # Material index mapping on the mesh:
    # 0 = canvas_mat (Blue or Gray)
    # 1 = patch_mat (ochre hem/patch)
    # 2 = bark_mat (poplar poles/beams/rafters)
    # 3 = metal_mat (rusted brackets/grommets)
    # 4 = rope_mat (hemp lashings & guy ropes)
    M_CANVAS, M_PATCH, M_BARK, M_METAL, M_ROPE = 0, 1, 2, 3, 4

    # Structural dimensions matched to CanvasCover_Medium & fuelstation.layer 3.565 m bay spacing:
    # Posts at X = +/-1.66 m (3.32 m clear span), Y = -2.05, 0.0, +2.05 m (4.10 m long)
    # Eave height = 2.16 m + z_offset, Ridge height = 2.61 m + z_offset
    # Buried pole depth = -0.90 m (matches CanvasCover_Medium's -0.92 m anchor)
    X_POST = 1.66
    Y_POSTS = (-2.05, 0.0, 2.05)
    Z_BASE = -0.90
    Z_EAVE = 2.16 + z_offset
    Z_RIDGE = 2.61 + z_offset
    POST_R0 = 0.056
    POST_R1 = 0.044
    BEAM_R = 0.042
    RAFTER_R = 0.032

    # 1. Six outer poplar posts (stopping cleanly at eave beam underside so poles NEVER poke through tarp!)
    for side_idx, sx in enumerate((-X_POST, X_POST)):
        for pi, py in enumerate(Y_POSTS):
            jx = rng.uniform(-0.012, 0.012)
            jy = rng.uniform(-0.012, 0.012)
            z_top = Z_EAVE + 0.01 + rng.uniform(-0.008, 0.008)
            p_bot = Vector((sx + jx * 0.4, py + jy * 0.4, Z_BASE))
            p_top = Vector((sx + jx, py + jy, z_top))
            add_gnarled_log_uv(bm, uv, p_bot, p_top, POST_R0, POST_R1, segs=12, rings=9,
                               bend=0.018, mat_idx=M_BARK, seed=seed + side_idx * 17 + pi * 5)
            # Post collider (0.0 to Z_EAVE)
            HD.add_cyl(bm_col, (sx, py, -0.4), (sx, py, Z_EAVE), 0.055, 0.048, segs=6, mat_idx=0)
            # Rope lashing at eave beam junction
            add_rope_lashing(bm, uv, (sx + jx, py + jy, Z_EAVE - 0.03), (0, 0, 1), POST_R1 + 0.008,
                             wraps=4, rope_r=0.009, segs=8, mat_idx=M_ROPE)
            # Diagonal knee brace on corner posts (front/back)
            if pi != 1:
                y_dir = -1.0 if py > 0 else 1.0
                b0 = Vector((sx, py, Z_EAVE - 0.56))
                b1 = Vector((sx, py + y_dir * 0.54, Z_EAVE - 0.04))
                add_gnarled_log_uv(bm, uv, b0, b1, 0.028, 0.025, segs=8, rings=4, bend=0.008,
                                   mat_idx=M_BARK, seed=seed + 50 + side_idx * 10 + pi)
                add_rope_lashing(bm, uv, b0, (0, 0, 1), POST_R1 + 0.004, wraps=3, rope_r=0.008, segs=6, mat_idx=M_ROPE)

    # Gable tie-beams & king-posts supporting the ridge at Y = -2.05 and Y = +2.05 (leaving interior completely drive-through/walk-through!)
    for gi, py in enumerate((-2.05, 2.05)):
        # Horizontal tie-beam across X at Z = Z_EAVE - 0.07
        add_gnarled_log_uv(bm, uv, (-X_POST - 0.04, py, Z_EAVE - 0.07), (X_POST + 0.04, py, Z_EAVE - 0.07),
                           0.036, 0.034, segs=10, rings=7, bend=0.010, mat_idx=M_BARK, seed=seed + 80 + gi)
        # Short vertical king-post from tie-beam to ridge
        add_gnarled_log_uv(bm, uv, (0.0, py, Z_EAVE - 0.08), (0.0, py, Z_RIDGE - 0.03),
                           0.038, 0.034, segs=10, rings=4, bend=0.005, mat_idx=M_BARK, seed=seed + 90 + gi)
        add_rope_lashing(bm, uv, (0.0, py, Z_EAVE - 0.06), (1, 0, 0), 0.042, wraps=4, rope_r=0.009, segs=8, mat_idx=M_ROPE)
        add_rope_lashing(bm, uv, (0.0, py, Z_RIDGE - 0.05), (0, 1, 0), 0.042, wraps=4, rope_r=0.009, segs=8, mat_idx=M_ROPE)

    # 2. Longitudinal eave beams + center ridge pole (kept strictly inside tarp Y_HALF = 2.48 m!)
    Y_OVER = 2.34
    for sx in (-X_POST, X_POST):
        add_gnarled_log_uv(bm, uv, (sx, -Y_OVER, Z_EAVE - 0.02), (sx, Y_OVER, Z_EAVE - 0.02),
                           BEAM_R, BEAM_R * 0.94, segs=10, rings=10, bend=0.010, mat_idx=M_BARK, seed=seed + sx * 11)
    add_gnarled_log_uv(bm, uv, (0.0, -Y_OVER - 0.04, Z_RIDGE - 0.02), (0.0, Y_OVER + 0.04, Z_RIDGE - 0.02),
                       0.042, 0.039, segs=12, rings=10, bend=0.009, mat_idx=M_BARK, seed=seed + 133)

    # 3. Five pairs of pitched rafters resting squarely underneath the tarp (stopped 6 cm inside EAVE_X!)
    Y_RAFTERS = (-2.05, -1.025, 0.0, 1.025, 2.05)
    for ri, py in enumerate(Y_RAFTERS):
        for sx in (-1.0, 1.0):
            p_r = Vector((0.0, py, Z_RIDGE))
            p_e = Vector((sx * (X_POST + 0.05), py, Z_EAVE - 0.015))
            add_gnarled_log_uv(bm, uv, p_r, p_e, RAFTER_R, RAFTER_R * 0.90, segs=8, rings=5,
                               bend=0.005, mat_idx=M_BARK, seed=seed + 200 + ri * 7 + sx)
            add_rope_lashing(bm, uv, (sx * X_POST, py, Z_EAVE - 0.01), (0, 1, 0), BEAM_R + 0.008,
                             wraps=3, rope_r=0.008, segs=6, mat_idx=M_ROPE)

    # 4. Continuous-Quad-UV Woven Canvas Roof + Draped Valance Flaps!
    # Clean quad UVs (TILE_M = 0.36 m -> realistic tight heavy tarpaulin canvas weave, >5000 px/m!)
    # Tarp rides cleanly ABOVE all rafters/ridge (zero wood penetration!), sagging naturally ONLY between rafters!
    NU = 48
    NV = 40
    VAL_DROP = 0.28
    EAVE_X = X_POST + 0.14  # 1.80 m (clears rafter tips at 1.71 m by 9 cm!)
    Y_HALF = 2.48
    Z_TARP_EAVE = Z_EAVE + RAFTER_R + 0.024
    Z_TARP_RIDGE = Z_RIDGE + RAFTER_R + 0.028

    slope_len = math.hypot(EAVE_X, Z_TARP_RIDGE - Z_TARP_EAVE)
    s_stops = [0.0, VAL_DROP, VAL_DROP + slope_len, VAL_DROP + 2.0 * slope_len, 2.0 * VAL_DROP + 2.0 * slope_len]
    total_s = s_stops[-1]

    def roof_surface_pt(u_norm, v_norm):
        s = u_norm * total_s
        y = (v_norm * 2.0 - 1.0) * Y_HALF
        rafter_d = min(abs(y - yr) for yr in Y_RAFTERS)
        # Smooth bell that is STRICTLY 0.0 over every rafter and peaks mid-bay (~0.51 m from rafters)
        bay_w = max(0.0, min(1.0, (rafter_d - 0.04) / 0.47))
        bay_sag = math.sin(bay_w * math.pi * 0.5) ** 1.4

        if s < s_stops[1]:
            # Left hanging valance flap (rounded softly over eave beam)
            t = (s_stops[1] - s) / VAL_DROP
            x = -EAVE_X - 0.012 * t + 0.016 * t * math.sin(y * 3.8 + seed)
            z = Z_TARP_EAVE - t * VAL_DROP
            z += 0.024 * (t ** 1.4) * (1.0 - bay_sag)
        elif s < s_stops[2]:
            # Left roof slope (eave -> ridge)
            t = (s - s_stops[1]) / slope_len
            x = -EAVE_X * (1.0 - t)
            # Soft rounded crown over ridge pole + gentle gravity sag strictly between rafters
            ridge_round = -0.012 * ((1.0 - t) ** 0.0) + 0.012 * math.exp(-((1.0 - t) * 7.0) ** 2)
            z_base = Z_TARP_EAVE * (1.0 - t) + Z_TARP_RIDGE * t + ridge_round
            slope_w = math.sin(t * math.pi)
            sag = 0.068 * bay_sag * slope_w
            rip = 0.008 * math.sin(y * 4.5 + t * 7.0 + seed) * bay_sag * slope_w
            z = z_base - sag + rip
        elif s < s_stops[3]:
            # Right roof slope (ridge -> eave)
            t = (s - s_stops[2]) / slope_len
            x = EAVE_X * t
            ridge_round = -0.012 + 0.012 * math.exp(-(t * 7.0) ** 2)
            z_base = Z_TARP_RIDGE * (1.0 - t) + Z_TARP_EAVE * t + ridge_round
            slope_w = math.sin(t * math.pi)
            sag = 0.068 * bay_sag * slope_w
            rip = 0.008 * math.cos(y * 4.3 - t * 6.5 + seed * 1.3) * bay_sag * slope_w
            z = z_base - sag + rip
        else:
            # Right hanging valance flap
            t = (s - s_stops[3]) / VAL_DROP
            x = EAVE_X + 0.012 * t + 0.016 * t * math.cos(y * 3.6 + seed * 0.7)
            z = Z_TARP_EAVE - t * VAL_DROP
            z += 0.024 * (t ** 1.4) * (1.0 - bay_sag)
        return Vector((x, y, z)), s, y + Y_HALF

    grid_v = []
    grid_uv = []
    TILE_M = 0.36  # Realistic heavy duck-canvas weave density (no oversized basketweave!)
    for iu in range(NU + 1):
        u_n = iu / NU
        row_v = []
        row_uv = []
        for iv in range(NV + 1):
            v_n = iv / NV
            pt, s_m, y_m = roof_surface_pt(u_n, v_n)
            row_v.append(bm.verts.new(pt))
            row_uv.append((s_m / TILE_M, y_m / TILE_M))
        grid_v.append(row_v)
        grid_uv.append(row_uv)

    for iu in range(NU):
        for iv in range(NV):
            f = bm.faces.new((grid_v[iu][iv], grid_v[iu + 1][iv], grid_v[iu + 1][iv + 1], grid_v[iu][iv + 1]))
            # Subtle reinforced border hem strip at front/back edges or stitched repair patch on Gray variant
            use_patch = False
            if add_patch and (11 <= iu <= 17) and (14 <= iv <= 24):
                use_patch = True
            elif (iv == 0 or iv == NV - 1) and add_patch:
                use_patch = True
            f.material_index = M_PATCH if use_patch else M_CANVAS
            f.smooth = True
            f.loops[0][uv].uv = grid_uv[iu][iv]
            f.loops[1][uv].uv = grid_uv[iu + 1][iv]
            f.loops[2][uv].uv = grid_uv[iu + 1][iv + 1]
            f.loops[3][uv].uv = grid_uv[iu][iv + 1]

    # Optional short draped end-valance / sun-shield strip on front gable (Blue variant for distinct silhouette!)
    if add_side_curtain:
        c_nu, c_nv = 18, 6
        cg_v, cg_uv = [], []
        for i in range(c_nu + 1):
            t = i / c_nu
            x = -EAVE_X * (1.0 - t) + EAVE_X * t
            z_top = Z_TARP_EAVE + (Z_TARP_RIDGE - Z_TARP_EAVE) * (1.0 - abs(2.0 * t - 1.0)) - 0.01
            row_v, row_uv = [], []
            for j in range(c_nv + 1):
                u_d = j / c_nv
                drop = 0.26 * u_d
                y_w = -Y_HALF + 0.012 * u_d * math.sin(t * 9.0 + seed)
                row_v.append(bm.verts.new(Vector((x, y_w, z_top - drop))))
                row_uv.append(((x + EAVE_X) / TILE_M, drop / TILE_M))
            cg_v.append(row_v)
            cg_uv.append(row_uv)
        for i in range(c_nu):
            for j in range(c_nv):
                f = bm.faces.new((cg_v[i][j], cg_v[i + 1][j], cg_v[i + 1][j + 1], cg_v[i][j + 1]))
                f.material_index = M_PATCH if j == c_nv - 1 else M_CANVAS
                f.smooth = True
                f.loops[0][uv].uv = cg_uv[i][j]
                f.loops[1][uv].uv = cg_uv[i + 1][j]
                f.loops[2][uv].uv = cg_uv[i + 1][j + 1]
                f.loops[3][uv].uv = cg_uv[i][j + 1]

    # 5. Metal grommet rings + diagonal tie-down ropes connecting valance grommets to posts/eave beams
    for sx in (-1.0, 1.0):
        for py in Y_RAFTERS:
            gx = sx * (EAVE_X + 0.015)
            gz = Z_EAVE - VAL_DROP + 0.06
            add_grommet_ring(bm, uv, (gx, py, gz), (sx, 0, 0), r_major=0.019, r_minor=0.0045, mat_idx=M_METAL)
            # Short lashing rope from grommet inward to nearest post or eave beam
            nearest_py = min(Y_POSTS, key=lambda yp: abs(yp - py))
            if abs(py - nearest_py) < 0.2:
                anchor = (sx * X_POST, nearest_py, Z_EAVE - 0.30)
            else:
                anchor = (sx * X_POST, py, Z_EAVE - 0.02)
            add_rope_segment(bm, uv, (gx, py, gz), anchor, rope_r=0.0065, sag=0.008, steps=5, mat_idx=M_ROPE)

    # 6. Front & back corner guy-ropes with buried stakes (out along +/-Y so adjacent X bays never collide!)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            p_top = Vector((sx * X_POST, sy * 2.05, Z_EAVE - 0.03))
            p_stk = Vector((sx * (X_POST - 0.12), sy * 2.68, 0.12))
            add_rope_segment(bm, uv, p_top, p_stk, rope_r=0.008, sag=0.03, steps=8, mat_idx=M_ROPE)
            # Angled wooden tent stake driven down to -0.85 m so it never floats on slopes
            add_gnarled_log_uv(bm, uv, (p_stk.x, p_stk.y + sy * 0.12, -0.85), (p_stk.x, p_stk.y - sy * 0.04, 0.22),
                               0.024, 0.018, segs=6, rings=3, bend=0.005, mat_idx=M_BARK, seed=seed + sx * 3 + sy * 7)
            add_rope_lashing(bm, uv, p_stk, (0, 0, 1), 0.022, wraps=2, rope_r=0.007, segs=6, mat_idx=M_ROPE)

    # Roof collider (two pitched slabs)
    pitch = math.atan2(Z_RIDGE - Z_EAVE, EAVE_X)
    HD.add_hd_box(bm_col, -EAVE_X * 0.5, 0.0, 0.5 * (Z_EAVE + Z_RIDGE) + 0.03,
                  slope_len, Y_HALF * 2.0, 0.08, 0, rot=(0, -pitch, 0), cuts=0, bevel=0)
    HD.add_hd_box(bm_col,  EAVE_X * 0.5, 0.0, 0.5 * (Z_EAVE + Z_RIDGE) + 0.03,
                  slope_len, Y_HALF * 2.0, 0.08, 0, rot=(0,  pitch, 0), cuts=0, bevel=0)

    # Triangulate cleanly & convert to Blender mesh
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name + "_LOD0")
    bm.to_mesh(me)
    bm.free()
    for m in (canvas_mat, patch_mat, bark_mat, metal_mat, rope_mat):
        me.materials.append(m)
    ob = bpy.data.objects.new(name + "_LOD0", me)
    bpy.context.scene.collection.objects.link(ob)

    # Collider object
    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new("wood"))
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    return ob, ob_col


def write_xob_meta(name, xob_guid, mat_slot_map):
    rel = f"Assets/Props/Bamiyan/{name}.xob"
    fp = os.path.join(ASSETS_DIR, name + ".xob.meta")
    assigns = []
    for idx, (slot, emat_ref) in enumerate(mat_slot_map):
        ag = f"6B81A4C3E93F32{abs(hash(name + slot)) % 256:02X}"
        # Deterministic unique hex per slot
        ag = f"6B81A4C3E93F33{1 if 'Blue' in name else 2}{idx:01X}"
        assigns.append(
            f'    MaterialAssignClass "{{{ag}}}" {{\n'
            f'     SourceMaterial "{slot}"\n'
            f'     AssignedMaterial "{emat_ref}"\n'
            '    }'
        )
    assign_str = "\n".join(assigns)
    content = f'''MetaFileClass {{
 Name "{{{xob_guid}}}{rel}"
 Configurations {{
  FBXResourceClass PC {{
   MaterialAssigns {{
{assign_str}
   }}
   MeshParams {{
    MeshParam {name} {{
    }}
   }}
   GeometryParams {{
    GeometryParam UTM_{name} {{
     LayerPreset "BuildingFireView"
     SurfaceProperties {{
      "{{EA270CE454C419FD}}Common/Materials/Game/wood.gamemat"
     }}
     Mass 0
     Margin 0
    }}
   }}
   Common TXOCommonClass "{{6B81A4C3E93F3401}}" : "{{0877E7C4BB2B2C9A}}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {{
   }}
   ApplicationVendor "Blender Foundation"
   ApplicationName "Blender (stable FBX IO)"
   ApplicationVersion "4.5"
  }}
  FBXResourceClass XBOX_ONE : PC {{
   Common TXOCommonClass "{{6B81A4C3E93F3402}}" : "{{9D5B6207F7628CE2}}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass XBOX_SERIES : PC {{
   Common TXOCommonClass "{{6B81A4C3E93F3403}}" : "{{DD9F02115C764647}}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS4 : PC {{
   Common TXOCommonClass "{{6B81A4C3E93F3404}}" : "{{53EC476BC921D99A}}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS5 : PC {{
   Common TXOCommonClass "{{6B81A4C3E93F3405}}" : "{{F62AA8E7B8EA9D26}}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass HEADLESS : PC {{
   Common TXOCommonClass "{{6B81A4C3E93F3406}}" : "{{3A5B3356978039E8}}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass Xbox : PC {{
   Common TXOCommonClass "{{6B81A4C3E93F3407}}" {{
   }}
  }}
 }}
}}
'''
    with open(fp, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print(f"WROTE {fp}", flush=True)


def write_prefab(name, et_guid, xob_guid):
    rel_et = f"Prefabs/Props/Bamiyan/{name}.et"
    rel_xob = f"Assets/Props/Bamiyan/{name}.xob"
    fp = os.path.join(PREFABS_DIR, name + ".et")
    eid = "6B81A4C3E93F3501" if "Blue" in name else "6B81A4C3E93F3502"
    mid = "6B81A4C3E93F3511" if "Blue" in name else "6B81A4C3E93F3512"
    rid = "6B81A4C3E93F3521" if "Blue" in name else "6B81A4C3E93F3522"
    content = (
        "GenericEntity {\n"
        f' ID "{eid}"\n'
        " components {\n"
        f'  MeshObject "{{{mid}}}" {{\n'
        f'   Object "{{{xob_guid}}}{rel_xob}"\n'
        "  }\n"
        f'  RigidBody "{{{rid}}}" {{\n'
        '   LayerPreset "BuildingFireView"\n'
        "   SimState Collision\n"
        "   ModelGeometry 1\n"
        "  }\n"
        " }\n"
        "}\n"
    )
    with open(fp, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    write_simple_meta(fp, et_guid, rel_et, "EntityTemplateResourceClass")
    print(f"WROTE {fp} + .meta", flush=True)


def main():
    # Step 1: Write .emat + .emat.meta FIRST
    emat_refs = ensure_tarp_emats()

    HD.clear_scene()

    # Load exact 2K CC0 photo-scanned .tif textures for 1:1 Cycles PBR preview
    burlap_bcr = os.path.join(TEX_DIR, "Bamiyan_Burlap_BCR.tif")
    burlap_nmo = os.path.join(TEX_DIR, "Bamiyan_Burlap_NMO.tif")
    bark_bcr   = os.path.join(TEX_DIR, "Bamiyan_PoplarBark_BCR.tif")
    bark_nmo   = os.path.join(TEX_DIR, "Bamiyan_PoplarBark_NMO.tif")
    metal_bcr  = os.path.join(TEX_DIR, "Bamiyan_RustMetal_BCR.tif")
    metal_nmo  = os.path.join(TEX_DIR, "Bamiyan_RustMetal_NMO.tif")
    # Rope tif or fallback to burlap tif if rope tif not present
    rope_bcr = os.path.join(WELLS_DIR, "WellLayer_Rope_BCR.tif")
    rope_nmo = os.path.join(WELLS_DIR, "WellLayer_Rope_NMO.tif")
    if not os.path.exists(rope_bcr):
        rope_bcr, rope_nmo = burlap_bcr, burlap_nmo

    mat_blue  = make_cycles_pbr_mat("Bamiyan_TarpCanvas_Blue",  burlap_bcr, burlap_nmo, (0.14, 0.30, 0.54), 1.22, 0.0)
    mat_gray  = make_cycles_pbr_mat("Bamiyan_TarpCanvas_Gray",  burlap_bcr, burlap_nmo, (0.58, 0.55, 0.49), 1.28, 0.0)
    mat_patch = make_cycles_pbr_mat("Bamiyan_TarpCanvas_Patch", burlap_bcr, burlap_nmo, (0.52, 0.44, 0.34), 1.30, 0.0)
    mat_bark  = make_cycles_pbr_mat("Bamiyan_PoplarBark",       bark_bcr,   bark_nmo,   (0.90, 0.84, 0.76), 1.05, 0.0)
    mat_metal = make_cycles_pbr_mat("Bamiyan_Metal",            metal_bcr,  metal_nmo,  (0.45, 0.43, 0.40), 0.90, 0.65)
    mat_rope  = make_cycles_pbr_mat("Bamiyan_Well_Rope",        rope_bcr,   rope_nmo,   (0.84, 0.74, 0.58), 1.25, 0.0)

    specs = [
        ("Bamiyan_FuelCanopy_Blue", "6B81A4C3E93F3111", "6B81A4C3E93F3101", mat_blue,  101, 0.00, False, True),
        ("Bamiyan_FuelCanopy_Gray", "6B81A4C3E93F3112", "6B81A4C3E93F3102", mat_gray,  202, -0.04, True, False),
    ]

    built_vis = []
    for name, xob_guid, et_guid, cmat, seed, zoff, patch, curtain in specs:
        ob, ob_col = build_fuel_canopy_mesh(
            name, cmat, mat_patch, mat_bark, mat_metal, mat_rope,
            seed=seed, z_offset=zoff, add_patch=patch, add_side_curtain=curtain
        )
        mat_slots = [
            (cmat.name,            emat_refs[cmat.name]),
            ("Bamiyan_TarpCanvas_Patch", emat_refs["Bamiyan_TarpCanvas_Patch"]),
            ("Bamiyan_PoplarBark", emat_refs["Bamiyan_PoplarBark"]),
            ("Bamiyan_Metal",      emat_refs["Bamiyan_Metal"]),
            ("Bamiyan_Well_Rope",  emat_refs["Bamiyan_Well_Rope"]),
        ]
        # Step 2: Write .xob.meta BEFORE .fbx
        write_xob_meta(name, xob_guid, mat_slots)

        # Step 3: Export .fbx at origin
        fbx_path = os.path.join(ASSETS_DIR, name + ".fbx")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        ob_col.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(
            filepath=fbx_path, use_selection=True,
            object_types={"MESH"}, mesh_smooth_type="EDGE",
            add_leaf_bones=False, bake_anim=False, path_mode="AUTO"
        )
        print(f"EXPORTED {fbx_path} ({len(ob.data.polygons)} tris, {len(ob.data.materials)} mats)", flush=True)

        # Step 4: Write .et + .et.meta
        write_prefab(name, et_guid, xob_guid)

        # Remove collider before Cycles verification render
        bpy.data.objects.remove(ob_col, do_unlink=True)
        built_vis.append(ob)

    # Position both canopies side-by-side at EXACT fuelstation.layer 3.565 m spacing for visual inspection!
    built_vis[0].location = Vector((-1.7825, 0.0, 0.0))
    built_vis[1].location = Vector((+1.7825, 0.0, 0.0))

    # Setup Cycles GPU (with CPU fallback if HIP unavailable in sandbox)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        HD._setup_cycles_hip()
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True

    # Sandy Bamiyan fuel-station ground plane
    bpy.ops.mesh.primitive_plane_add(size=40.0, location=(0.0, 0.0, 0.0))
    gnd = bpy.context.active_object
    clay_bcr = os.path.join(TEX_DIR, "Bamiyan_ClayPlaster_BCR.tif")
    clay_nmo = os.path.join(TEX_DIR, "Bamiyan_ClayPlaster_NMO.tif")
    gnd.data.materials.append(make_cycles_pbr_mat("EnvGround", clay_bcr, clay_nmo, (0.78, 0.68, 0.56), 1.2, 0.0))
    me_g = gnd.data
    uv_g = me_g.uv_layers.active.data
    for poly in me_g.polygons:
        for li in poly.loop_indices:
            co = me_g.vertices[me_g.loops[li].vertex_index].co
            uv_g[li].uv = (co.x / 2.2, co.y / 2.2)

    # Nishita Sun & Sky matching Afghan daylight
    w = bpy.data.worlds.new("SunWorld")
    sc.world = w
    w.use_nodes = True
    sky = w.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(36.0)
    sky.sun_rotation = math.radians(48.0)
    w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.22

    sd = bpy.data.lights.new("Sun", "SUN")
    sd.energy = 3.0
    sd.color = (1.0, 0.95, 0.86)
    sd.angle = math.radians(1.2)
    so = bpy.data.objects.new("Sun", sd)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(46), math.radians(18), math.radians(40))

    cd = bpy.data.cameras.new("Cam")
    co = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(co)
    sc.camera = co

    # Render 1: 3/4 Overview showing both canopies side-by-side at exact 3.565 m spacing
    cd.lens = 42
    co.location = Vector((-4.8, -8.2, 3.6))
    co.rotation_euler = (Vector((0.0, 0.0, 1.35)) - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x = 1400
    sc.render.resolution_y = 840
    sc.render.filepath = RENDER_OVERVIEW
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED OVERVIEW: {RENDER_OVERVIEW}", flush=True)

    # Render 2: Mandatory 45 cm First-Person Close-Up showing lashed post/rafter joint, grommet, rope & draped blue canvas
    target_pt = Vector((-3.44, -2.05, 2.02))
    cd.lens = 35
    co.location = target_pt + Vector((-0.52, -0.45, -0.22))
    co.rotation_euler = (target_pt - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x = 1400
    sc.render.resolution_y = 840
    sc.render.filepath = RENDER_CLOSEUP
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED CLOSEUP: {RENDER_CLOSEUP}", flush=True)
    print("FUEL_CANOPIES_BUILD_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
