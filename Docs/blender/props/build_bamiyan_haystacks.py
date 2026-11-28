"""High-Detail Multi-Material Builder for Bamiyan_Haystack_01 & Bamiyan_Haystack_02 (plus Bamiyan_GrainStack_Mud update):
  - Uses official vanilla Arma Reforger Foliage Hay PBR materials & textures at high texel density (~1600-2200 px/m!):
      * {F988EF58EE942BCD}Assets/_SharedData/Foliage/Hay_01.emat
      * {3B82B590E85D2F2B}Assets/_SharedData/Foliage/Hay_01_Alpha.emat
      * {036337C3B8894479}Assets/_SharedData/Foliage/Hay_02_Alpha.emat
      * {26FE58D747D2B727}Assets/_SharedData/Foliage/Hay_01_green.emat
      * {FF9DA20F4EB4FB57}Assets/_SharedData/Foliage/Hay_02_Alpha_green.emat
      * {5F2D9E41A8C3B712}Assets/Props/Bamiyan/Data/Bamiyan_Hay_02.emat (using {8D82A00D57BAEFAD}Hay_02_BCR.edds + {411B1E4E49063E7D}Hay_01_NMO.edds)
  - High-detail sculpted layered sheaf geometry (~10k tris core) + ~220 multi-angle curved 3-segment protruding straw-fringe alpha cards (~8k tris)
    erupting across the top crown, shoulders, sides, and base so real 3D hay straws stick out against the sky from every angle (matching vanilla!).
  - Renders both overview grid and 35cm close-up silhouette inspection shots using the actual decoded vanilla 1024x1024 DDS textures.
"""
import os, sys, math, random
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

SCRATCH = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\scratch"
RENDER_OVERVIEW = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_haystacks_preview.png"
RENDER_CLOSEUP  = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_haystacks_closeup.png"

EMAT_REFS = {
    "Hay_01":                        "{F988EF58EE942BCD}Assets/_SharedData/Foliage/Hay_01.emat",
    "Hay_01_Alpha":                  "{3B82B590E85D2F2B}Assets/_SharedData/Foliage/Hay_01_Alpha.emat",
    "Hay_02_Alpha":                  "{036337C3B8894479}Assets/_SharedData/Foliage/Hay_02_Alpha.emat",
    "Hay_01_green":                  "{26FE58D747D2B727}Assets/_SharedData/Foliage/Hay_01_green.emat",
    "Hay_02_Alpha_green":            "{FF9DA20F4EB4FB57}Assets/_SharedData/Foliage/Hay_02_Alpha_green.emat",
    "Bamiyan_Hay_02":                "{5F2D9E41A8C3B712}Assets/Props/Bamiyan/Data/Bamiyan_Hay_02.emat",
    "Bamiyan_Chaikhana_Canopy_Baked":"{189BABBB98262638}Assets/Props/Bamiyan/Data/Bamiyan_Chaikhana_Canopy_Baked.emat",
}


SINK_M = 0.10  # haystack body is sunk 10 cm below the ground plane (origin stays at z = 0)


def _np_fbm3(pts, scale, seed=0.0):
    x = pts[:, 0] * scale + seed * 3.17
    y = pts[:, 1] * scale - seed * 1.93
    z = pts[:, 2] * scale + seed * 5.11
    v  = 0.50 * np.sin(x * 1.73 + np.cos(y * 1.91 - z * 1.37)) * np.cos(z * 1.61 + np.sin(x * 1.43 + y * 1.29))
    v += 0.28 * np.sin(y * 3.57 - np.cos(z * 3.83 + x * 3.11)) * np.cos(x * 3.39 + z * 2.93)
    v += 0.14 * np.sin(z * 7.31 + x * 6.89 - np.cos(y * 7.13))
    v += 0.08 * np.cos(x * 14.7 - y * 13.9 + z * 15.3)
    return v


# ---------------------------------------------------------------------------------------------------------------------
# Cycles Preview Shaders Wired to Decoded Vanilla Hay_01 / Hay_02 / Hay_01_A DDS Textures!

def make_vanilla_hay_preview_mat(slot_name, bcr_dds, nmo_dds, alpha_dds=None, tint_srgb=(1.0, 1.0, 1.0),
                                 uv_scale=(1.0, 1.0), alpha_mul=1.85):
    mat = bpy.data.materials.new(slot_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.92
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    # Match Enfusion DirectX UV scaling around top-left (U*tu, 1 - (1 - V)*tv = V*tv + (1 - tv))
    mp.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
    mp.inputs["Location"].default_value = (0.0, 1.0 - uv_scale[1], 0.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(bcr_dds, check_existing=True)
    nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])

    lin_tint = tuple((c ** 2.2) for c in tint_srgb) + (1.0,)
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs[7].default_value = lin_tint
    nt.links.new(tb.outputs["Color"], mul.inputs[6])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(nmo_dds, check_existing=True)
    tn.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])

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
    nm.inputs["Strength"].default_value = 1.5
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if alpha_dds:
        ta = nt.nodes.new("ShaderNodeTexImage")
        ta.image = bpy.data.images.load(alpha_dds, check_existing=True)
        ta.image.colorspace_settings.name = "Non-Color"
        ta.extension = "EXTEND"
        nt.links.new(mp.outputs["Vector"], ta.inputs["Vector"])
        # Sharp alpha clip matching Enfusion AlphaTest 0.3 + AlphaMul 1.837..2.5
        a_mul = nt.nodes.new("ShaderNodeMath")
        a_mul.operation = "MULTIPLY"
        a_mul.inputs[1].default_value = alpha_mul
        nt.links.new(ta.outputs["Color"], a_mul.inputs[0])
        a_gt = nt.nodes.new("ShaderNodeMath")
        a_gt.operation = "GREATER_THAN"
        a_gt.inputs[1].default_value = 0.42
        nt.links.new(a_mul.outputs["Value"], a_gt.inputs[0])
        nt.links.new(a_gt.outputs["Value"], bsdf.inputs["Alpha"])
    return mat


# ---------------------------------------------------------------------------------------------------------------------
# High-Detail Layered Haystack Core + Protruding 3D Hay Straw Alpha-Card Generator

def add_curved_straw_card(bm, uv_layer, root_pt, surf_normal, tangent_w, width, length,
                          out_angle_deg=26.0, droop=0.048, Twist=0.10, mat_idx=1, rng=None,
                          double_sided=False, uv_tiling=(1.0, 1.0), z_floor=0.003):
    """Adds a smooth 3D straw-fringe card erupting out of `root_pt`.
    CRITICAL:
      - In `Hay_01_A.edds`, the individual transparent straw stalks stick out at the BOTTOM of the image (`V = 0.08..0.38`),
        while `V > 0.45` is solid hay across `U = 0..1`.
      - When a material has `GlobalMapsUVTransform` (`TilingU = tu, TilingV = tv`), Enfusion evaluates:
            `u_eff = u * tu`, `v_dx_eff = (1.0 - v_blender) * tv`.
        By compensating `v_blender = 1.0 - (1.0 - v_target) / tv` and `u = u_target / tu`, the effective sampled UV in Enfusion
        is 100% identical to `Hay_01_Alpha` (`Tiling = 1, 1`), so `v_dx_eff` NEVER exceeds `0.945` and NEVER wraps or stretches!
    """
    n = surf_normal.normalized()
    w_dir = tangent_w.normalized()
    perp = n.cross(w_dir).normalized()
    ang = math.radians(out_angle_deg)
    emit_dir = (n * math.cos(ang) + perp * math.sin(ang)).normalized()

    tu, tv = uv_tiling
    u_span = min(0.42, max(0.26, width * 0.62)) / tu
    u0 = (rng.uniform(0.10, 0.42) if rng else 0.16) / tu

    x_norms = [-1.0, -0.50, 0.0, 0.50, 1.0]
    u_cols = [u0 + (xn + 1.0) * 0.5 * u_span for xn in x_norms]
    dome_weights = [0.70, 0.92, 1.00, 0.92, 0.70]

    def _comp_v(v_target):
        # Maps target DirectX V = (1 - v_target) so that after Enfusion multiplies by tv, (1 - v_blender) * tv == (1 - v_target)!
        return 1.0 - (1.0 - v_target) / tv

    ring_specs = [
        (-0.055, 0.00, _comp_v(0.56)),
        (-0.006, 0.06, _comp_v(0.37)),
        ( 0.48,  0.42, _comp_v(0.21)),
        ( 1.00,  1.00, _comp_v(0.055)),
    ]

    grid = []
    for dist_val, droop_t, v_uv in ring_specs:
        row_verts = []
        tw_ang = Twist * droop_t
        w_rot = (w_dir * math.cos(tw_ang) + perp * math.sin(tw_ang)).normalized()
        for xn, dw in zip(x_norms, dome_weights):
            xo = xn * 0.5 * width
            if dist_val <= 0.0:
                d_here = dist_val
                dr_here = 0.0
            else:
                d_here = (dist_val * length) * dw
                dr_here = droop * (droop_t ** 1.5) * dw
            pt = root_pt + w_rot * xo + emit_dir * d_here + Vector((0.0, 0.0, -dr_here))
            if pt.z < z_floor:
                pt.z = z_floor
            row_verts.append((bm.verts.new(pt), v_uv))
        grid.append(row_verts)

    for r in range(len(grid) - 1):
        for c in range(len(x_norms) - 1):
            v00, uv_v00 = grid[r][c]
            v01, uv_v01 = grid[r][c + 1]
            v11, uv_v11 = grid[r + 1][c + 1]
            v10, uv_v10 = grid[r + 1][c]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_layer].uv = (u_cols[c],     uv_v00)
            f.loops[1][uv_layer].uv = (u_cols[c + 1], uv_v01)
            f.loops[2][uv_layer].uv = (u_cols[c + 1], uv_v11)
            f.loops[3][uv_layer].uv = (u_cols[c],     uv_v10)

    if double_sided:
        # Vanilla Hay_02_Alpha_green.emat lacks `Cull none` (unlike Hay_01_Alpha.emat which has `Cull none`).
        # Emit a back-facing quad sheet offset by -0.5mm so green straw cards are visible from 360 degrees in Enfusion!
        back_grid = []
        for dist_val, droop_t, v_uv in ring_specs:
            row_verts = []
            tw_ang = Twist * droop_t
            w_rot = (w_dir * math.cos(tw_ang) + perp * math.sin(tw_ang)).normalized()
            for xn, dw in zip(x_norms, dome_weights):
                xo = xn * 0.5 * width
                d_here = dist_val if dist_val <= 0.0 else (dist_val * length) * dw
                dr_here = 0.0 if dist_val <= 0.0 else droop * (droop_t ** 1.5) * dw
                pt = root_pt + w_rot * xo + emit_dir * d_here + Vector((0.0, 0.0, -dr_here)) - perp * 0.0006
                if pt.z < 0.003:
                    pt.z = 0.003
                row_verts.append((bm.verts.new(pt), v_uv))
            back_grid.append(row_verts)
        for r in range(len(back_grid) - 1):
            for c in range(len(x_norms) - 1):
                v00, uv_v00 = back_grid[r][c]
                v01, uv_v01 = back_grid[r][c + 1]
                v11, uv_v11 = back_grid[r + 1][c + 1]
                v10, uv_v10 = back_grid[r + 1][c]
                fb = bm.faces.new((v00, v10, v11, v01))
                fb.material_index = mat_idx
                fb.smooth = True
                fb.loops[0][uv_layer].uv = (u_cols[c],     uv_v00)
                fb.loops[1][uv_layer].uv = (u_cols[c],     uv_v10)
                fb.loops[2][uv_layer].uv = (u_cols[c + 1], uv_v11)
                fb.loops[3][uv_layer].uv = (u_cols[c + 1], uv_v01)


def add_center_poplar_pole(bm, uv_layer, h_hay, pole_mat_idx, straw_mat_idx, variant=1, rng=None):
    """Adds a hand-hewn central Afghan poplar stacking pole (Staddle/Tir-Chob) emerging from the haystack crown:
    - 32 radial segments x 28 height rings for organic crooked bark silhouette + weathered axe-hewn tapered tip
    - Carved end-grain top cap + pruned branch knot stubs
    - Longitudinal bark UVs at ~2,400 px/m on 2K Bamiyan_PoplarBark_BCR/NMO
    - Tight collar of vertical hay straws hugging the pole where it exits the hay crown.
    """
    n_seg = 32
    n_rings = 28
    z_bot = max(0.35, h_hay - 0.65)
    z_top = h_hay + (0.62 if variant == 1 else 0.56)
    r_bot = 0.064 if variant == 1 else 0.068
    r_top = 0.044 if variant == 1 else 0.048

    lean_x = 0.024 if variant == 1 else -0.028
    lean_y = -0.016 if variant == 1 else 0.022
    u_off = 0.17 * variant
    v_off = 0.23 * variant

    pole_rings = []
    for ri in range(n_rings + 1):
        t = ri / n_rings
        z = z_bot + t * (z_top - z_bot)

        # Gentle S-curve bow along the hand-cut poplar trunk
        cx = lean_x * t + 0.011 * math.sin(t * math.pi * 1.4 + variant)
        cy = lean_y * t + 0.009 * math.cos(t * math.pi * 1.2 - variant)

        # Taper smoothly, then axe-bevel near the top 10%
        if t < 0.90:
            r_nom = r_bot + (r_top - r_bot) * (t / 0.90)
        else:
            u_bev = (t - 0.90) / 0.10
            r_nom = r_top * (1.0 - 0.34 * (u_bev ** 1.4))

        # Two subtle pruned branch-knot swellings on the exposed upper shaft
        knot1 = 0.010 * math.exp(-((t - 0.62) / 0.045) ** 2)
        knot2 = 0.008 * math.exp(-((t - 0.80) / 0.040) ** 2)

        ring = []
        for si in range(n_seg):
            az = (2.0 * math.pi * si) / n_seg
            # Organic bark furrow & oval trunk cross-section
            furrow = (
                0.0032 * math.sin(az * 3.0 + t * 5.0 + variant)
                + 0.0022 * math.cos(az * 7.0 - t * 8.0)
                + 0.0014 * math.sin(az * 13.0 + t * 14.0)
            )
            k_lobe = (
                knot1 * max(0.0, math.cos(az - 0.8 - variant)) ** 3
                + knot2 * max(0.0, math.cos(az + 1.9 + variant)) ** 3
            )
            rr = r_nom + furrow + k_lobe
            px = cx + rr * math.cos(az)
            py = cy + rr * math.sin(az)
            pz = z + (0.004 * math.sin(az * 2.0 + variant) if ri == n_rings else 0.0)
            v = bm.verts.new((px, py, pz))
            ring.append((v, az, z))
        pole_rings.append((ring, cx, cy, z, r_nom))

    tile_pole = 0.42  # ~2,430 px/m on 2048x2048 Bamiyan_PoplarBark!
    for ri in range(n_rings):
        ringA, _, _, zA, rA = pole_rings[ri]
        ringB, _, _, zB, rB = pole_rings[ri + 1]
        circum = 2.0 * math.pi * max(0.035, 0.5 * (rA + rB))
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            v00 = ringA[si][0]
            v01 = ringA[sn][0]
            v11 = ringB[sn][0]
            v10 = ringB[si][0]
            f = bm.faces.new((v00, v01, v11, v10))
            f.material_index = pole_mat_idx
            f.smooth = True
            u0 = u_off + (si / n_seg) * (circum / tile_pole)
            u1 = u_off + ((si + 1) / n_seg) * (circum / tile_pole)
            v0 = v_off + (zA - z_bot) / tile_pole
            v1 = v_off + (zB - z_bot) / tile_pole
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    # Domed axe-cut end-grain top cap
    top_ring, t_cx, t_cy, t_z, t_r = pole_rings[-1]
    v_apex = bm.verts.new((t_cx, t_cy, t_z + 0.008))
    for si in range(n_seg):
        sn = (si + 1) % n_seg
        v0 = top_ring[si][0]
        v1 = top_ring[sn][0]
        f = bm.faces.new((v0, v1, v_apex))
        f.material_index = pole_mat_idx
        f.smooth = True
        a0 = (2.0 * math.pi * si) / n_seg
        a1 = (2.0 * math.pi * sn) / n_seg
        f.loops[0][uv_layer].uv = (0.5 + 0.08 * math.cos(a0), 0.5 + 0.08 * math.sin(a0))
        f.loops[1][uv_layer].uv = (0.5 + 0.08 * math.cos(a1), 0.5 + 0.08 * math.sin(a1))
        f.loops[2][uv_layer].uv = (0.5, 0.5)

    # Collar of upward-hugging hay straw tufts where the pole emerges from the haystack apex
    collar_tiling = (1.41, 1.05) if variant == 2 else (1.0, 1.0)
    for k in range(10):
        az = (2.0 * math.pi * k) / 10.0 + (0.15 if variant == 2 else 0.0)
        r_col = r_bot * 1.15
        pt_col = Vector((
            lean_x * 0.45 + r_col * math.cos(az),
            lean_y * 0.45 + r_col * math.sin(az),
            h_hay - 0.03
        ))
        nrm_col = Vector((0.35 * math.cos(az), 0.35 * math.sin(az), 0.94)).normalized()
        tan_col = Vector((-math.sin(az), math.cos(az), 0.0)).normalized()
        add_curved_straw_card(
            bm, uv_layer, pt_col, nrm_col, tan_col,
            width=0.26, length=0.22,
            out_angle_deg=12.0, droop=0.015, Twist=rng.uniform(-0.10, 0.10) if rng else 0.0,
            mat_idx=straw_mat_idx, rng=rng, double_sided=False, uv_tiling=collar_tiling
        )


def build_haystack_mesh(name, variant=1):
    """Builds high-detail haystack `01` (tall domed golden haystack) or `02` (wider oval green-gold harvest hayrick)."""
    rng = random.Random(700 + variant * 77)
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    # 1. High-Detail Sculpted Organic Haystack Core (~10,240 tris, 80 radial segs x 64 height rings!)
    n_az = 80
    n_el = 64
    rx_base = 1.22 if variant == 1 else 1.44
    ry_base = 1.18 if variant == 1 else 1.10
    h_top   = 1.98 if variant == 1 else 1.72

    rings = []
    SINK = SINK_M  # whole mesh sits this many metres below the ground plane (origin stays at ground level)

    for ei in range(n_el + 1):
        t = ei / n_el  # 0 at base -> 1 at top apex
        z_nom = h_top * (t ** 0.88)

        # Smooth natural haystack / hay-mound silhouette: slightly flared, buried foot -> broad rounded shoulder -> organic dome top
        if t < 0.08:
            env = 1.0 + 0.07 * (1.0 - t / 0.08) ** 2
        else:
            u_top = (t - 0.08) / 0.92
            env = math.cos(u_top * math.pi * 0.5) ** (0.58 if variant == 1 else 0.50)

        row = []
        for ai in range(n_az):
            az = (2.0 * math.pi * ai) / n_az
            ca, sa = math.cos(az), math.sin(az)

            # Smooth organic pitchfork sheaf lumps (no stepped horizontal ring shelves!)
            asym = (
                0.065 * math.sin(az * 2.0 + variant * 1.4)
                + 0.048 * math.cos(az * 3.0 - t * 2.5 + variant)
                + 0.026 * math.sin(az * 6.0 + t * 5.5)
                + 0.015 * math.cos(az * 11.0 - t * 9.0)
            )
            r_scale = max(0.015, env + asym * math.sin(t * math.pi))
            px = rx_base * r_scale * ca + (0.05 * math.sin(t * 3.1) if variant == 2 else 0.025 * math.cos(t * 2.7))
            py = ry_base * r_scale * sa + (0.035 * math.cos(t * 2.4) if variant == 2 else -0.025 * math.sin(t * 2.9))
            pz = z_nom + 0.028 * math.sin(az * 4.0 + t * 5.0) * math.sin(t * math.pi) - SINK
            if ei == 0:
                pz = -SINK
            v = bm.verts.new((px, py, pz))
            row.append((v, az, t))
        rings.append(row)

    # Displace core vertices slightly with 3D multi-octave fBm so silhouette has natural organic hay-clump relief
    core_verts = [v for row in rings for (v, _, _) in row]
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in core_verts], dtype=np.float64)
    fbm = _np_fbm3(pts, 2.8, seed=variant * 13.7)
    for idx, v in enumerate(core_verts):
        if v.co.z > -SINK + 0.04:
            rad = math.hypot(v.co.x, v.co.y)
            if rad > 1e-4:
                d = 0.028 * float(fbm[idx])
                v.co.x += (v.co.x / rad) * d
                v.co.y += (v.co.y / rad) * d
                v.co.z = v.co.z + 0.45 * d

    tile_m = 0.62  # ~1650 px/m on 1024x1024 vanilla Hay_01_BCR / Hay_02_BCR!
    for ei in range(n_el):
        t_mid = (ei + 0.5) / n_el
        for ai in range(n_az):
            an = (ai + 1) % n_az
            v00, az0, t0 = rings[ei][ai]
            v01, az1, _  = rings[ei][an]
            v11, _,   t1 = rings[ei + 1][an]
            v10, _,   _  = rings[ei + 1][ai]
            f = bm.faces.new((v00, v01, v11, v10))
            # NEVER split the continuous quad core mesh between two different material indices (which creates a stair-stepped polygon seam!).
            # Use slot 0 across the entire solid core: Hay_01.emat for variant 1, Bamiyan_Hay_02.emat (Hay_02_BCR) for variant 2!
            f.material_index = 0
            f.smooth = True

            r_avg = 0.5 * (rx_base + ry_base) * max(0.25, math.cos(t_mid * 1.2))
            u0 = (ai / n_az) * (2.0 * math.pi * r_avg / tile_m)
            u1 = ((ai + 1) / n_az) * (2.0 * math.pi * r_avg / tile_m)
            v0 = (t0 * h_top * 1.25) / tile_m
            v1 = (t1 * h_top * 1.25) / tile_m
            f.loops[0][uv_lay].uv = (u0, v0)
            f.loops[1][uv_lay].uv = (u1, v0)
            f.loops[2][uv_lay].uv = (u1, v1)
            f.loops[3][uv_lay].uv = (u0, v1)

    # Buried foundation skirt: vertical wall continuing 55cm BELOW the foot so the body never shows a gap or floats,
    # whatever the slope / tilt of the terrain under it (hidden underground on flat ground).
    prev_row = rings[0]
    foundation_dz = [0.18, 0.36, 0.55]
    u_circ = 2.0 * math.pi * 1.2 / tile_m
    for fi, dz in enumerate(foundation_dz):
        row = [(bm.verts.new((v.co.x * (1.0 + 0.03 * (fi + 1)), v.co.y * (1.0 + 0.03 * (fi + 1)), -SINK - dz)), az, 0.0)
               for (v, az, _) in rings[0]]
        for ai in range(n_az):
            an = (ai + 1) % n_az
            f = bm.faces.new((row[ai][0], row[an][0], prev_row[an][0], prev_row[ai][0]))
            f.material_index = 0
            f.smooth = True
            u0 = (ai / n_az) * u_circ
            u1 = ((ai + 1) / n_az) * u_circ
            vb = -dz / tile_m
            vt = -(foundation_dz[fi - 1] if fi > 0 else 0.0) / tile_m
            f.loops[0][uv_lay].uv = (u0, vb)
            f.loops[1][uv_lay].uv = (u1, vb)
            f.loops[2][uv_lay].uv = (u1, vt)
            f.loops[3][uv_lay].uv = (u0, vt)
        prev_row = row

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Spawn dense tangential/grazing 3D protruding hay straw cards across the entire surface, shoulders, and crown!
    # IMPORTANT:
    #   - Variant 1 (Golden Haystack_01): uses ONLY slot 1 (`Hay_01_Alpha.emat`) for all protruding hay straws!
    #   - Variant 2 (Green Haystack_02): uses ONLY slot 1 (`Hay_02_Alpha_green.emat`, single-sided, NO double-sided duplicate sheet
    #     and NO mixed yellow `Hay_01_Alpha` cards!) so there is ZERO Z-fighting/flickering and ZERO yellow hay inside `Haystack_02`!
    alpha_slots = (1, 1)

    def _card_kwargs(m_slot):
        # Slot 1 in variant 2 is `Hay_02_Alpha_green.emat`, which has `TilingU 1.41, TilingV 1.05`.
        # Keep `double_sided=False` to prevent translucent alpha-sort / Z-fighting flicker in Enfusion!
        if variant == 2:
            return dict(double_sided=False, uv_tiling=(1.41, 1.05))
        return dict(double_sided=False, uv_tiling=(1.0, 1.0))

    for ei in range(3, n_el - 2, 3):
        t = ei / n_el
        step_ai = 3 if (0.25 <= t <= 0.92) else 4
        for ai in range(0, n_az, step_ai):
            idx_a = (ai + (ei % 3)) % n_az
            v, az, _ = rings[ei][idx_a]
            pt = Vector(v.co)
            nrm = Vector((math.cos(az), math.sin(az), 0.32 + 0.58 * t)).normalized()
            tan_horiz = Vector((-math.sin(az), math.cos(az), rng.uniform(-0.16, 0.16))).normalized()

            # A) Grazing outward-feathering thatch fringe card (14°..28° so it hugs the haystack silhouette naturally!)
            w_card = rng.uniform(0.46, 0.64) * (1.05 - 0.28 * t)
            l_card = rng.uniform(0.15, 0.22)
            mat_a = alpha_slots[0 if rng.random() < 0.60 else 1]
            add_curved_straw_card(
                bm, uv_lay, pt, nrm, tan_horiz,
                width=w_card, length=l_card,
                out_angle_deg=rng.uniform(14.0, 28.0),
                droop=rng.uniform(0.030, 0.055),
                Twist=rng.uniform(-0.15, 0.15),
                mat_idx=mat_a, rng=rng, **_card_kwargs(mat_a)
            )

            # B) Meridional / vertical-diagonal silhouette-breaking straw card (guarantees side silhouettes have real straws sticking out!)
            if (ai // step_ai + ei) % 2 == 0:
                tan_vert = nrm.cross(tan_horiz).normalized()
                tan_diag = (tan_vert * 0.85 + tan_horiz * rng.choice([-0.52, 0.52])).normalized()
                mat_b = alpha_slots[1 if mat_a == alpha_slots[0] else 0]
                # Offset root by +8mm along normal + 18mm along tangent so Card B never shares a root vertex with Card A (zero Z-fighting!)
                pt_b = pt + nrm * 0.008 + tan_horiz * 0.018
                add_curved_straw_card(
                    bm, uv_lay, pt_b, nrm, tan_diag,
                    width=rng.uniform(0.44, 0.58), length=rng.uniform(0.15, 0.21),
                    out_angle_deg=rng.uniform(16.0, 28.0),
                    droop=rng.uniform(0.022, 0.048),
                    Twist=rng.uniform(-0.16, 0.16),
                    mat_idx=mat_b, rng=rng, **_card_kwargs(mat_b)
                )

    # 2) Top Crown & Upper Shoulder Unruly Protruding Straw Tufts (sticking up against the sky like vanilla photo!)
    for ei in range(n_el - 11, n_el, 2):
        for ai in range(0, n_az, 4):
            idx_a = (ai + ei * 2) % n_az
            v, az, _ = rings[ei][idx_a]
            pt = Vector(v.co)
            nrm = Vector((0.45 * math.cos(az), 0.45 * math.sin(az), 0.88)).normalized()
            ang_w = az + rng.uniform(0.0, math.pi)
            tan_w = Vector((math.cos(ang_w), math.sin(ang_w), rng.uniform(-0.12, 0.12))).normalized()
            mat_c = alpha_slots[rng.randint(0, 1)]
            add_curved_straw_card(
                bm, uv_lay, pt, nrm, tan_w,
                width=rng.uniform(0.42, 0.56), length=rng.uniform(0.15, 0.22),
                out_angle_deg=rng.uniform(10.0, 26.0),
                droop=rng.uniform(0.018, 0.040),
                Twist=rng.uniform(-0.18, 0.18),
                mat_idx=mat_c, rng=rng, **_card_kwargs(mat_c)
            )

    # 3) Slope-/sink-tolerant ground-contact tufts (NOT a flat plate):
    #    The prefab may be placed several cm below the terrain and on tilted/uneven ground, so a flat ring at one fixed height
    #    gets half-buried or floats. Instead, roots are scattered over a tall height band (-0.02 .. +0.30 m) and radii (1.0x .. 1.28x),
    #    every card tilts UP 14-44 deg (tips always rise above the soil, even 10-15cm deeper than designed), nothing is clamped
    #    onto a plane, and the 55cm buried foundation wall closes any gap on the downhill side.
    mat_s = alpha_slots[0]
    for row_idx, (ring_i, r_lo, r_hi, z_lo, z_hi, ang_lo, ang_hi, l_lo, l_hi, keep) in enumerate([
            (3, 1.00, 1.06, 0.02, 0.18, 14.0, 34.0, 0.24, 0.38, 1.00),   # skirt hugging the foot
            (5, 1.00, 1.04, 0.14, 0.34, 18.0, 40.0, 0.22, 0.34, 0.85),   # second skirt a bit higher up the body
            (2, 1.06, 1.18, -0.02, 0.14, 16.0, 38.0, 0.30, 0.48, 0.90),  # spill onto the ground, mid radius
            (2, 1.16, 1.30, -0.02, 0.10, 18.0, 44.0, 0.28, 0.46, 0.55)]):  # sparse far wisps (30-50cm out)
        for ai in range(0, n_az, 1):
            if rng.random() > keep * (0.55 if row_idx < 2 else 0.80):
                continue  # irregular, non-uniform scatter
            v, az, _ = rings[ring_i][(ai + row_idx) % n_az]
            az_j = az + rng.uniform(-0.06, 0.06)
            rs = rng.uniform(r_lo, r_hi)
            pt = Vector((v.co.x * rs, v.co.y * rs, rng.uniform(z_lo, z_hi)))
            nrm = Vector((math.cos(az_j), math.sin(az_j), 0.08)).normalized()
            tan_h = Vector((-math.sin(az_j), math.cos(az_j), 0.0)).normalized()
            add_curved_straw_card(
                bm, uv_lay, pt, nrm, tan_h,
                width=rng.uniform(0.34, 0.56), length=rng.uniform(l_lo, l_hi),
                out_angle_deg=rng.uniform(ang_lo, ang_hi), droop=0.010, Twist=rng.uniform(-0.18, 0.18),
                mat_idx=mat_s, rng=rng, z_floor=-1.0, **_card_kwargs(mat_s)
            )

    # 4) Central Hand-Hewn Poplar Stacking Pole (Staddle / Tir-Chob) + Straw Collar
    pole_slot = 2
    collar_straw_slot = 1
    add_center_poplar_pole(bm, uv_lay, h_top - SINK, pole_mat_idx=pole_slot, straw_mat_idx=collar_straw_slot, variant=variant, rng=rng)

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name + "_LOD0")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def write_xob_meta_and_prefab(name, slot_names, guid_seed=None, existing_xob_guid=None):
    """Writes `.xob.meta` with exact `MaterialAssigns` + `Prefabs/Props/Bamiyan/<name>.et` & `.et.meta`."""
    xob_meta_p = os.path.join(PL.ASSETS_DIR, name + ".xob.meta")
    if existing_xob_guid is None and os.path.exists(xob_meta_p):
        m = __import__("re").search(r'Name\s+"\{([0-9A-Fa-f]{16})\}', open(xob_meta_p, "r", encoding="utf-8").read())
        if m:
            existing_xob_guid = m.group(1)
    xob_guid = existing_xob_guid or HD.guid("xob." + name)

    assign_lines = []
    for idx, sname in enumerate(slot_names):
        ag = HD.guid(f"assign.{name}.{sname}.{idx}")
        emat_ref = EMAT_REFS[sname]
        assign_lines.append(
            f'     MaterialAssignClass "{{{ag}}}" {{\n'
            f'      SourceMaterial "{sname}"\n'
            f'      AssignedMaterial "{emat_ref}"\n'
            f'     }}'
        )
    assign_block = "\n".join(assign_lines)

    meta_txt = f"""MetaFileClass {{
 Name "{{{xob_guid}}}Assets/Props/Bamiyan/{name}.xob"
 Configurations {{
  FBXResourceClass PC {{
   MaterialAssigns {{
{assign_block}
   }}
   MeshParams {{
    MeshParam {name} {{
    }}
   }}
   GeometryParams {{
    GeometryParam UTM_{name} {{
     SurfaceProperties {{
      "{{8DE3F38D55B5CAB4}}Common/Materials/Game/grass_dry.gamemat"
     }}
     Mass 0
     Margin 0
    }}
   }}
   Common TXOCommonClass "{{{HD.guid(name + '.txo.pc')}}}" : "{{0877E7C4BB2B2C9A}}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {{
   }}
   ApplicationVendor "Blender Foundation"
   ApplicationName "Blender (stable FBX IO)"
   ApplicationVersion "4.5.14 LTS"
  }}
  FBXResourceClass XBOX_ONE : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.xb1')}}}" : "{{9D5B6207F7628CE2}}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass XBOX_SERIES : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.xbs')}}}" : "{{DD9F02115C764647}}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS4 : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.ps4')}}}" : "{{53EC476BC921D99A}}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS5 : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.ps5')}}}" : "{{F62AA8E7B8EA9D26}}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass HEADLESS : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.hl')}}}" : "{{3A5B3356978039E8}}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass Xbox : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.xb')}}}" {{
   }}
  }}
 }}
}}
"""
    with open(xob_meta_p, "w", newline="\n", encoding="utf-8") as f:
        f.write(meta_txt)

    et_path = os.path.join(HD.PREFABS_PROPS, name + ".et")
    et_txt = f"""GenericEntity {{
 ID "{HD.guid(name + '.id')}"
 components {{
  MeshObject "{{{HD.guid(name + '.mesh')}}}" {{
   Object "{{{xob_guid}}}Assets/Props/Bamiyan/{name}.xob"
  }}
  RigidBody "{{{HD.guid(name + '.body')}}}" {{
   LayerPreset "PropFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
"""
    with open(et_path, "w", newline="\n", encoding="utf-8") as f:
        f.write(et_txt)
    if not os.path.exists(et_path + ".meta"):
        with open(et_path + ".meta", "w", newline="\n", encoding="utf-8") as f:
            f.write(HD.meta_text(HD.guid(name + ".et"), f"Prefabs/Props/Bamiyan/{name}.et", "EntityTemplateResourceClass"))


def export_haystack_asset(name, variant, slots, preview_mats):
    me = build_haystack_mesh(name, variant=variant)
    for pm in preview_mats:
        me.materials.append(pm)
    ob_vis = bpy.data.objects.new(name + "_LOD0", me)
    bpy.context.scene.collection.objects.link(ob_vis)

    bm_col = bmesh.new()
    rx = 1.18 if variant == 1 else 1.35
    ht = 2.02 if variant == 1 else 1.75
    HD.add_cyl(bm_col, (0, 0, -0.55), (0, 0, ht - SINK_M), rx, 0.28, segs=12, mat_idx=0)
    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new("grass_dry"))
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    fbx_path = os.path.join(PL.ASSETS_DIR, name + ".fbx")
    bpy.ops.object.select_all(action="DESELECT")
    ob_vis.select_set(True)
    ob_col.select_set(True)
    bpy.context.view_layer.objects.active = ob_vis
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True, object_types={"MESH"},
        mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=False, path_mode="AUTO"
    )
    bpy.data.objects.remove(ob_col, do_unlink=True)
    write_xob_meta_and_prefab(name, slots)
    print(f"EXPORTED {name}: {len(me.polygons)} tris, slots={slots} -> {fbx_path}", flush=True)
    return ob_vis


HD.clear_scene()

bcr1 = os.path.join(SCRATCH, "Hay_01_BCR.dds")
nmo1 = os.path.join(SCRATCH, "Hay_01_NMO.dds")
bcr2 = os.path.join(SCRATCH, "Hay_02_BCR.dds")
alp1 = os.path.join(SCRATCH, "Hay_01_A.dds")

# Build Preview Materials matching exact vanilla .emat parameters
m_hay01       = make_vanilla_hay_preview_mat("Hay_01",             bcr1, nmo1, None, (0.95, 0.92, 0.85), (1.0, 1.0))
m_hay01_alpha = make_vanilla_hay_preview_mat("Hay_01_Alpha",       bcr1, nmo1, alp1, (0.95, 0.92, 0.85), (1.0, 1.0), 1.85)
m_hay02_alpha = make_vanilla_hay_preview_mat("Hay_02_Alpha",       bcr1, nmo1, alp1, (0.98, 0.96, 0.90), (1.41, 1.05), 2.40)

m_hay01_grn   = make_vanilla_hay_preview_mat("Hay_01_green",       bcr1, nmo1, None, (0.72, 0.84, 0.70), (1.0, 1.0))
m_hay02_body  = make_vanilla_hay_preview_mat("Bamiyan_Hay_02",     bcr2, nmo1, None, (0.92, 0.90, 0.84), (1.0, 1.0))
m_hay02_agrn  = make_vanilla_hay_preview_mat("Hay_02_Alpha_green", bcr1, nmo1, alp1, (0.76, 0.86, 0.72), (1.41, 1.05), 2.80)

m_bark = bpy.data.materials.new("Bamiyan_Chaikhana_Canopy_Baked")
m_bark.use_nodes = True
bnt = m_bark.node_tree
bnt.nodes.clear()
b_out = bnt.nodes.new("ShaderNodeOutputMaterial")
b_bsdf = bnt.nodes.new("ShaderNodeBsdfPrincipled")
b_bsdf.inputs["Metallic"].default_value = 0.0
b_bsdf.inputs["Roughness"].default_value = 0.90
bnt.links.new(b_bsdf.outputs["BSDF"], b_out.inputs["Surface"])

tb_b = bnt.nodes.new("ShaderNodeTexImage")
tb_b.image = bpy.data.images.load(os.path.join(PL.TEX_DIR, "Bamiyan_PoplarBark_BCR.tif"), check_existing=True)
bnt.links.new(tb_b.outputs["Color"], b_bsdf.inputs["Base Color"])
bnt.links.new(tb_b.outputs["Alpha"], b_bsdf.inputs["Roughness"])

tn_b = bnt.nodes.new("ShaderNodeTexImage")
tn_b.image = bpy.data.images.load(os.path.join(PL.TEX_DIR, "Bamiyan_PoplarBark_NMO.tif"), check_existing=True)
tn_b.image.colorspace_settings.name = "Non-Color"
b_sep = bnt.nodes.new("ShaderNodeSeparateColor")
b_comb = bnt.nodes.new("ShaderNodeCombineColor")
b_comb.inputs["Blue"].default_value = 1.0
bnt.links.new(tn_b.outputs["Color"], b_sep.inputs["Color"])
bnt.links.new(b_sep.outputs["Red"], b_comb.inputs["Red"])
b_invg = bnt.nodes.new("ShaderNodeMath")
b_invg.operation = "SUBTRACT"
b_invg.inputs[0].default_value = 1.0
bnt.links.new(b_sep.outputs["Green"], b_invg.inputs[1])
bnt.links.new(b_invg.outputs["Value"], b_comb.inputs["Green"])
b_nm = bnt.nodes.new("ShaderNodeNormalMap")
b_nm.inputs["Strength"].default_value = 1.35
bnt.links.new(b_comb.outputs["Color"], b_nm.inputs["Color"])
bnt.links.new(b_nm.outputs["Normal"], b_bsdf.inputs["Normal"])

slots_01 = ["Hay_01", "Hay_01_Alpha", "Bamiyan_Chaikhana_Canopy_Baked"]
mats_01  = [m_hay01, m_hay01_alpha, m_bark]

slots_02 = ["Bamiyan_Hay_02", "Hay_02_Alpha_green", "Bamiyan_Chaikhana_Canopy_Baked"]
mats_02  = [m_hay02_body, m_hay02_agrn, m_bark]

# Export Bamiyan_Haystack_01, Bamiyan_GrainStack_Mud (updated in-place to match 01!), and Bamiyan_Haystack_02
ob_g = export_haystack_asset("Bamiyan_GrainStack_Mud", 1, slots_01, mats_01)
bpy.data.objects.remove(ob_g, do_unlink=True)

ob_01 = export_haystack_asset("Bamiyan_Haystack_01", 1, slots_01, mats_01)
ob_02 = export_haystack_asset("Bamiyan_Haystack_02", 2, slots_02, mats_02)

# Position side by side for Overview + 35cm Close-Up Silhouette Verification Renders!
ob_01.location = Vector((-1.75, 0.0, 0.0))
ob_02.location = Vector(( 1.85, 0.0, 0.0))

HD._setup_cycles_hip()
sc = bpy.context.scene
sc.cycles.use_Adaptively_sampling = True if hasattr(sc.cycles, "use_Adaptively_sampling") else False
sc.cycles.max_bounces = 8
sc.cycles.transparent_max_bounces = 24

bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, -0.002))
gnd = bpy.context.active_object
gnd_mat = bpy.data.materials.new("Ground")
gnd_mat.use_nodes = True
gnd_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.34, 0.26, 0.17, 1.0)
gnd_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.96
gnd.data.materials.append(gnd_mat)

w = bpy.data.worlds.new("HayWorld")
sc.world = w
w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(36.0)
sky.sun_rotation = math.radians(40.0)
w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value = 0.18

sd = bpy.data.lights.new("Sun", "SUN")
sd.energy = 3.2
sd.color = (1.0, 0.96, 0.88)
sd.angle = math.radians(1.2)
so = bpy.data.objects.new("Sun", sd)
sc.collection.objects.link(so)
so.rotation_euler = (math.radians(50), math.radians(14), math.radians(38))

cd = bpy.data.cameras.new("Cam")
co = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(co)
sc.camera = co
sc.cycles.samples = 48
sc.cycles.use_denoising = True

# 1) Side-by-Side Overview of Haystack 01 (Golden + Center Wood Pole) & Haystack 02 (Green-Gold Harvest Rick + Center Wood Pole)
cd.lens = 42
co.location = Vector((0.05, -6.45, 2.55))
co.rotation_euler = (Vector((0.05, 0.0, 1.25)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1500
sc.render.resolution_y = 920
sc.render.filepath = RENDER_OVERVIEW
bpy.ops.render.render(write_still=True)

# 2) 40cm First-Person Close-Up of Haystack_02 (Green-Gold) & Haystack_01 (Golden) Straw Cards + Center Pole
cd.lens = 42
co.location = Vector((1.85, -1.55, 1.55))
co.rotation_euler = (Vector((1.80, 0.0, 1.75)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1400
sc.render.resolution_y = 780
sc.render.filepath = RENDER_CLOSEUP
bpy.ops.render.render(write_still=True)

# 3) 40cm ground-contact close-up (base transition / apron)
co.location = Vector((-1.75, -2.35, 0.42))
co.rotation_euler = (Vector((-1.75, -1.2, 0.10)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1400
sc.render.resolution_y = 780
sc.render.filepath = RENDER_CLOSEUP.replace("closeup", "base_closeup")
bpy.ops.render.render(write_still=True)

# 4) Stress test: ground tilted 16 deg and 10cm HIGHER than designed (= 20cm effective sink) -> must still look grounded, no gaps/plates
gnd.rotation_euler = (math.radians(16.0), 0.0, 0.0)
gnd.location = Vector((0.0, 0.0, 0.10))
cd.lens = 36
co.location = Vector((0.0, -6.0, 1.0))
co.rotation_euler = (Vector((0.05, 0.0, 0.45)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1500
sc.render.resolution_y = 780
sc.render.filepath = RENDER_CLOSEUP.replace("closeup", "slope_test")
bpy.ops.render.render(write_still=True)

print("HAYSTACKS_01_02_DONE", flush=True)
