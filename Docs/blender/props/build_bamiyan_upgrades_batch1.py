"""Photogrammetry Upgrade Batch 1 (5 Hero Structures):
  1. TT_Bamiyan_Karez_Wellhead_Entrance (Voxel sandstone parapet + rock shaft + snapped frayed rope + full-depth ladder + TT_ tunnel stub + Empty socket "1")
  2. Bamiyan_Karez_Wellhead             (Voxel sandstone parapet + timber A-frame windlass + iron-banded wooden bucket, NO fake ground berm)
  3. Bamiyan_Chaikhana_Canopy           (Voxel mudbrick L-alcove + poplar/reed pergola + Takht daybed + Afghan rug + brass tea set, zero floating)
  4. Bamiyan_LogBridge_Small            (Gnarled poplar logs + cross-bearers + Voxel sandstone abutments, NO fake dirt slab)
  5. Bamiyan_GrainStack_Mud             (Voxel sculpted Afghan Kandak mud-plastered straw/grain storage dome, NO fake ground pancake)
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

RENDER_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\826a9b10-0071-4ac0-b880-33b82c32ab7b\upgrade_batch1_grid.png"


def build_wellhead_photogram(name, deep_shaft=False):
    rng = random.Random(101)
    m_shaft = PL.mat_pbr_tex("HP_WellShaft", "Cave_Sandstone", (0.76, 0.64, 0.50), 0.94, 0.0, 1.4, 1.35, from_cave=True)
    m_coping = PL.mat_pbr_tex("HP_WellCoping", "Cave_Sandstone", (0.88, 0.78, 0.64), 0.92, 0.0, 2.0, 1.35, from_cave=True)
    m_wood = PL.mat_pbr_tex("HP_WellWood", "Bamiyan_PoplarBark", (0.66, 0.54, 0.40), 0.88, 0.0, 2.8, 1.30)
    m_plank = PL.mat_pbr_tex("HP_WellPlank", "Bamiyan_WeatheredPlanks", (0.72, 0.58, 0.42), 0.85, 0.0, 2.6, 1.20)
    m_rope = PL.mat_pbr_tex("HP_WellRope", "Bamiyan_ReedThatch", (0.80, 0.68, 0.46), 0.94, 0.0, 5.5, 1.35)
    m_iron = PL.mat_metal_weathered("HP_WellIron", (0.28, 0.24, 0.22), (0.09, 0.07, 0.06), 0.45, 0.82, 0.82, 42.0, 0.25)

    comps = []
    bm_col = bmesh.new()
    r_in, r_out = 1.05, 1.48
    z_bot = -6.0 if deep_shaft else -0.60

    # 1. Rock-lined well shaft + parapet ring (NO fake circular spoil-berm pancake!)
    bm_sh = bmesh.new()
    HD.add_ring_wall_hd(bm_sh, 0.0, 0.0, z_bot, 0.44, r_in, r_out, segs=48, z_segs=(20 if deep_shaft else 6),
                        mat_idx=0, disp=0.036, seed=1.1, skip_portal=deep_shaft)
    HD.add_ring_wall_hd(bm_col, 0.0, 0.0, z_bot, 0.60, r_in, r_out, segs=24, z_segs=(12 if deep_shaft else 2),
                        mat_idx=0, skip_portal=deep_shaft)

    if deep_shaft:
        # Bottom chamber floor (-6.0m) + TT_ standard tunnel corridor stub along -Y (y=-0.95..-4.20) + TT_SLEEVE
        TT_INNER = [(-0.7, 0.0), (0.7, 0.0), (0.74, 0.8), (0.7, 1.4), (0.56, 1.78), (0.32, 2.02), (0.0, 2.1),
                    (-0.32, 2.02), (-0.56, 1.78), (-0.7, 1.4), (-0.74, 0.8)]
        TT_OUTER = [(-1.30, -0.60), (1.30, -0.60), (1.34, 0.8), (1.30, 1.55), (1.05, 2.15), (0.55, 2.55), (0.0, 2.70),
                    (-0.55, 2.55), (-1.05, 2.15), (-1.30, 1.55), (-1.34, 0.8)]
        TT_SLEEVE_A = [(-1.20, -0.50), (1.20, -0.50), (1.24, 0.8), (1.20, 1.48), (0.96, 2.06), (0.48, 2.45), (0.0, 2.60),
                       (-0.48, 2.45), (-0.96, 2.06), (-1.20, 1.48), (-1.24, 0.8)]
        TT_SLEEVE_B = [(-1.60, -0.90), (1.60, -0.90), (1.64, 0.8), (1.60, 1.70), (1.25, 2.42), (0.70, 2.85), (0.0, 3.00),
                       (-0.70, 2.85), (-1.25, 2.42), (-1.60, 1.70), (-1.64, 0.8)]

        def sweep_tt_ring(bm_t, y_vals, prof_in, prof_out, z_off=-6.0, mat_in=0, mat_out=0, disp=0.0):
            n_p = len(prof_in)
            in_rings, out_rings = [], []
            for yv in y_vals:
                in_rings.append([bm_t.verts.new((px, yv, pz + z_off)) for px, pz in prof_in])
                out_rings.append([bm_t.verts.new((px, yv, pz + z_off)) for px, pz in prof_out])
            if disp > 0.0:
                # Slightly roughen interior rock walls (keep end-rings exact for seamless TT_ snap!)
                mid_verts = [v for row in in_rings[1:-1] for v in row]
                HD.displace_verts_fbm(mid_verts, amp=disp, freq=1.6, seed=42.0)
            for yi in range(len(y_vals) - 1):
                for k in range(n_p):
                    k2 = (k + 1) % n_p
                    bm_t.faces.new((in_rings[yi][k], in_rings[yi + 1][k], in_rings[yi + 1][k2], in_rings[yi][k2])).material_index = mat_in
                    bm_t.faces.new((out_rings[yi][k2], out_rings[yi + 1][k2], out_rings[yi + 1][k], out_rings[yi][k])).material_index = mat_out
            for end_in, end_out, flip in ((in_rings[0], out_rings[0], False), (in_rings[-1], out_rings[-1], True)):
                for k in range(n_p):
                    k2 = (k + 1) % n_p
                    quad = (end_in[k2], end_in[k], end_out[k], end_out[k2]) if flip else (end_in[k], end_in[k2], end_out[k2], end_out[k])
                    bm_t.faces.new(quad).material_index = mat_out

        HD.add_hd_box(bm_sh, 0.0, 0.0, -6.25, 2.95, 2.95, 0.50, 0, cuts=3, bevel=0.02, disp=0.020, seed=711)
        HD.add_hd_box(bm_col, 0.0, 0.0, -6.25, 2.95, 2.95, 0.50, 0, cuts=0, bevel=0)
        sweep_tt_ring(bm_sh, [-0.95, -1.60, -2.30, -3.00, -3.65, -4.20], TT_INNER, TT_OUTER, z_off=-6.0, disp=0.032)
        sweep_tt_ring(bm_col, [-0.95, -4.20], TT_INNER, TT_OUTER, z_off=-6.0, disp=0.0)
        sweep_tt_ring(bm_sh, [-3.95, -4.45], TT_SLEEVE_A, TT_SLEEVE_B, z_off=-6.0, disp=0.0)

    comps.append((PL.bmesh_to_obj("WellShaft", bm_sh, [m_shaft]), None, 0.010))

    # 2. 18 Voxel-Sculpted weathered Bamiyan sandstone coping blocks seated solidly on parapet rim + scattered base cobbles
    bm_cop = bmesh.new()
    n_blocks = 18
    for k in range(n_blocks):
        a = 2.0 * math.pi * k / n_blocks + rng.uniform(-0.03, 0.03)
        r_mid = (r_in + r_out) * 0.5 + rng.uniform(-0.02, 0.02)
        HD.add_hd_box(bm_cop, r_mid * math.cos(a), r_mid * math.sin(a), 0.46 + rng.uniform(-0.015, 0.015),
                      0.46, 0.44, 0.16, 0, rot=(rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), a),
                      cuts=2, bevel=0.025, disp=0.012, seed=k * 3.1)
    # Natural dry-stone rubble collar tightly hugging the outside base (z=0.0..0.28, NO flat ground disc!)
    for k in range(20):
        a = 2.0 * math.pi * k / 20.0 + rng.uniform(-0.08, 0.08)
        rr = 1.54 + rng.uniform(-0.05, 0.08)
        HD.add_rock(bm_cop, rr * math.cos(a), rr * math.sin(a), 0.11,
                    rng.uniform(0.20, 0.30), rng.uniform(0.18, 0.26), rng.uniform(0.12, 0.19),
                    0, rot=(0, 0, a), detail=3, angular=0.40, flat_z=0.55, seed=k * 5.2)
    ob_cop = PL.make_voxel_from_bmesh("WellCopingStones", bm_cop, voxel=0.024, disp_macro=0.028, disp_micro=0.008, seed=101, mat=m_coping)
    comps.append((ob_cop, 4200, 0.035))

    # 3. Gnarled poplar A-frame windlass + rope lashings + helical windlass rope + iron crank + frayed rope or bucket
    bm_win = bmesh.new()
    for sx in (-1.25, 1.25):
        HD.add_gnarled_log(bm_win, (sx, -0.78, 0.36), (sx * 0.85, 0.0, 2.08), 0.088, 0.060, segs=14, rings=9, bend=0.028, mat_idx=0, seed=sx)
        HD.add_gnarled_log(bm_win, (sx, 0.78, 0.36), (sx * 0.85, 0.0, 2.08), 0.088, 0.060, segs=14, rings=9, bend=0.028, mat_idx=0, seed=sx + 5)
        HD.add_cyl(bm_col, (sx, -0.78, 0.40), (sx * 0.85, 0.0, 2.08), 0.08, 0.07, segs=6, mat_idx=0)
        HD.add_cyl(bm_col, (sx, 0.78, 0.40), (sx * 0.85, 0.0, 2.08), 0.08, 0.07, segs=6, mat_idx=0)
        HD.add_helical_rope(bm_win, (sx * 0.86, -0.06, 1.94), (sx * 0.86, 0.06, 2.04), 0.085, 0.013, turns=5, mat_idx=2)
    # Axle & windlass drum + rope coils + rusted iron crank handle
    HD.add_gnarled_log(bm_win, (-1.28, 0.0, 1.98), (1.28, 0.0, 1.98), 0.068, 0.064, segs=14, rings=8, bend=0.012, mat_idx=0, seed=9.1)
    HD.add_cyl(bm_win, (-0.58, 0.0, 1.98), (0.58, 0.0, 1.98), 0.136, 0.136, segs=28, mat_idx=1)
    HD.add_helical_rope(bm_win, (-0.42, 0.0, 1.98), (0.42, 0.0, 1.98), 0.144, 0.019, turns=11, mat_idx=2)
    HD.add_cyl(bm_win, (1.25, 0.0, 1.98), (1.45, 0.0, 1.98), 0.024, 0.024, segs=14, mat_idx=3)
    HD.add_cyl(bm_win, (1.45, 0.0, 1.98), (1.45, 0.0, 1.70), 0.022, 0.022, segs=14, mat_idx=3)
    HD.add_cyl(bm_win, (1.45, 0.0, 1.70), (1.64, 0.0, 1.70), 0.026, 0.026, segs=14, mat_idx=1)

    if deep_shaft:
        # Snapped, frayed dangling hemp rope (NO bucket!)
        HD.add_gnarled_log(bm_win, (0.0, 0.0, 1.98), (0.04, -0.05, 1.15), 0.018, 0.016, segs=10, rings=8, bend=0.045, knot=0.003, mat_idx=2, seed=77)
        for fi, (fx, fy) in enumerate([(-0.045, -0.03), (0.05, 0.025), (0.0, 0.05), (-0.02, 0.04)]):
            HD.add_gnarled_log(bm_win, (0.04, -0.05, 1.16), (0.04 + fx, -0.05 + fy, 1.02), 0.008, 0.0025, segs=6, rings=3, bend=0.02, knot=0.001, mat_idx=2, seed=78 + fi)
        # Timber portal shoring inside tunnel opening + full-depth wooden ladder (-6.0..+0.65m)
        for sx in (-0.68, 0.68):
            HD.add_hd_box(bm_win, sx, -4.12, -5.05, 0.12, 0.14, 1.90, 1, cuts=2, bevel=0.010, disp=0.005, seed=sx * 10)
        HD.add_hd_box(bm_win, 0.0, -4.12, -4.02, 1.48, 0.14, 0.12, 1, cuts=2, bevel=0.010, disp=0.005, seed=31)
        for lx in (-0.26, 0.26):
            HD.add_gnarled_log(bm_win, (lx, 0.88, -6.0), (lx, 0.88, 0.65), 0.036, 0.034, segs=10, rings=12, bend=0.006, mat_idx=0, seed=lx)
            HD.add_cyl(bm_col, (lx, 0.88, -6.0), (lx, 0.88, 0.65), 0.04, 0.04, segs=6, mat_idx=0)
        z_rung = -5.70
        while z_rung <= 0.50:
            HD.add_cyl(bm_win, (-0.26, 0.88, z_rung), (0.26, 0.88, z_rung), 0.024, 0.024, segs=10, mat_idx=1)
            z_rung += 0.32
    else:
        # Iron-banded wooden stave bucket hanging cleanly on rope
        HD.add_cyl(bm_win, (0.0, 0.0, 1.98), (0.0, 0.0, 1.04), 0.018, 0.018, segs=10, mat_idx=2)
        HD.add_lathe(bm_win, 0.0, 0.0, [
            (0.005, 0.68), (0.125, 0.68), (0.155, 1.02), (0.142, 1.03), (0.134, 1.02), (0.108, 0.71), (0.005, 0.71)
        ], segs=36, mat_idx=1)
        HD.add_ring_wall_hd(bm_win, 0.0, 0.0, 0.74, 0.78, 0.126, 0.138, segs=36, z_segs=1, mat_idx=3)
        HD.add_ring_wall_hd(bm_win, 0.0, 0.0, 0.93, 0.97, 0.145, 0.157, segs=36, z_segs=1, mat_idx=3)
        HD.add_hd_tire(bm_win, 0.0, 0.0, 1.03, 0.148, 0.008, rot=(1.57, 0.0, 0.0), mat_idx=3)

    comps.append((PL.bmesh_to_obj("WellTimberAndRig", bm_win, [m_wood, m_plank, m_rope, m_iron]), None, 0.008))

    empties = [("1", (0.0, -4.20, -5.00), (math.radians(-90.0), 0.0, math.pi))] if deep_shaft else None
    return comps, bm_col, empties


def build_chaikhana_photogram(name):
    rng = random.Random(301)
    m_mud = PL.mat_pbr_tex("HP_ChaiMud", "Bamiyan_ClayPlaster", (0.86, 0.74, 0.58), 0.94, 0.0, 1.4, 1.30)
    m_wood = PL.mat_pbr_tex("HP_ChaiWood", "Bamiyan_PoplarBark", (0.64, 0.52, 0.38), 0.88, 0.0, 2.8, 1.30)
    m_plank = PL.mat_pbr_tex("HP_ChaiPlank", "Bamiyan_WeatheredPlanks", (0.68, 0.52, 0.36), 0.84, 0.0, 2.6, 1.20)
    m_reed = PL.mat_pbr_tex("HP_ChaiReed", "Bamiyan_ReedThatch", (0.84, 0.72, 0.48), 0.94, 0.0, 2.5, 1.35)
    m_rug = PL.mat_pbr_tex("HP_ChaiRug", "Bamiyan_RugFabric", (0.78, 0.24, 0.18), 0.90, 0.0, 3.2, 1.25)
    m_bol = PL.mat_pbr_tex("HP_ChaiBolster", "Bamiyan_RugFabric", (0.22, 0.36, 0.44), 0.90, 0.0, 3.6, 1.20)
    m_brass = PL.mat_metal_weathered("HP_ChaiBrass", (0.90, 0.70, 0.30), (0.44, 0.30, 0.10), 0.20, 0.44, 0.92, 60.0, 0.16)

    comps = []
    bm_col = bmesh.new()

    # 1. Voxel-Sculpted weathered mudbrick U-alcove walls (grounded cleanly at z=0)
    bm_w = bmesh.new()
    HD.add_hd_box(bm_w, 0.0, 1.35, 0.60, 3.55, 0.36, 1.20, 0, cuts=4, bevel=0.03)
    HD.add_hd_box(bm_w, -1.62, 0.0, 0.60, 0.36, 2.95, 1.20, 0, cuts=4, bevel=0.03)
    HD.add_hd_box(bm_w, 1.62, 0.0, 0.60, 0.36, 2.95, 1.20, 0, cuts=4, bevel=0.03)
    ob_w = PL.make_voxel_from_bmesh("ChaiWalls", bm_w, voxel=0.034, disp_macro=0.034, disp_micro=0.009, seed=301, mat=m_mud)
    comps.append((ob_w, 3400, 0.042))
    for cx, cy, sx, sy in [(0, 1.35, 3.6, 0.4), (-1.62, 0, 0.4, 3.0), (1.62, 0, 0.4, 3.0)]:
        HD.add_hd_box(bm_col, cx, cy, 0.60, sx, sy, 1.20, 0, cuts=0, bevel=0)

    # 2. Gnarled poplar pergola posts, crossbeams & woven reed-thatch canopy roof
    bm_rf = bmesh.new()
    for px in (-1.60, 1.60):
        for py in (-1.30, 1.30):
            HD.add_gnarled_log(bm_rf, (px, py, 0.0), (px, py, 2.38), 0.082, 0.068, segs=12, rings=8, bend=0.025, mat_idx=0, seed=px + py * 3)
            HD.add_cyl(bm_col, (px, py, 0.0), (px, py, 2.38), 0.08, 0.08, segs=6, mat_idx=0)
    for py in (-1.30, 1.30):
        HD.add_gnarled_log(bm_rf, (-1.85, py, 2.34), (1.85, py, 2.34), 0.072, 0.066, segs=12, rings=8, bend=0.02, mat_idx=0, seed=py * 10)
    for i in range(9):
        rx = -1.65 + i * 0.4125
        HD.add_gnarled_log(bm_rf, (rx, -1.55, 2.44), (rx, 1.55, 2.44), 0.045, 0.040, segs=10, rings=7, bend=0.015, mat_idx=0, seed=i * 2.1)
    HD.add_hd_box(bm_rf, 0.0, 0.0, 2.53, 3.85, 3.25, 0.085, 1, cuts=6, bevel=0.02, disp=0.018, seed=302)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.52, 3.85, 3.25, 0.14, 0, cuts=0, bevel=0)
    comps.append((PL.bmesh_to_obj("ChaiPergola", bm_rf, [m_wood, m_reed]), None, 0.008))

    # 3. Carved Afghan Takht daybed + woven Afghan kilim rug + 3 bolsters (ZERO floating!)
    bm_tk = bmesh.new()
    for lx in (-1.15, 1.15):
        for ly in (-0.65, 0.78):
            HD.add_hd_box(bm_tk, lx, ly, 0.24, 0.08, 0.08, 0.48, 0, cuts=1, bevel=0.008)
    HD.add_hd_box(bm_tk, 0.0, 0.065, 0.49, 2.42, 1.56, 0.07, 0, cuts=3, bevel=0.010, disp=0.004, seed=303)
    # Kilim rug resting flush on Takht (z=0.525..0.555)
    HD.add_hd_box(bm_tk, 0.0, 0.065, 0.540, 2.28, 1.44, 0.032, 1, cuts=5, bevel=0.012, disp=0.005, seed=304)
    # 3 cylindrical bolsters resting cleanly on rug (z=0.555 + r=0.11 -> cz=0.655)
    HD.add_cyl(bm_tk, (-0.85, 0.62, 0.655), (0.85, 0.62, 0.655), 0.11, 0.11, 24, 2)
    HD.add_cyl(bm_tk, (-1.02, -0.40, 0.655), (-1.02, 0.48, 0.655), 0.105, 0.105, 24, 2)
    HD.add_cyl(bm_tk, (1.02, -0.40, 0.655), (1.02, 0.48, 0.655), 0.105, 0.105, 24, 2)
    HD.add_hd_box(bm_col, 0.0, 0.065, 0.30, 2.45, 1.60, 0.60, 0, cuts=0, bevel=0)
    comps.append((PL.bmesh_to_obj("ChaiTakht", bm_tk, [m_plank, m_rug, m_bol]), None, 0.008))

    # 4. Smooth 48-seg brass tea tray + teapot + 2 piyala cups seated flush on rug (z=0.556)
    bm_tea = bmesh.new()
    tz = 0.556
    HD.add_lathe(bm_tea, 0.25, -0.10, [(0.005, tz), (0.20, tz), (0.24, tz + 0.022), (0.22, tz + 0.024), (0.18, tz + 0.008), (0.005, tz + 0.008)], segs=40, mat_idx=0)
    HD.add_lathe(bm_tea, 0.18, -0.08, [(0.004, tz + 0.009), (0.055, tz + 0.009), (0.075, tz + 0.08), (0.055, tz + 0.14), (0.032, tz + 0.165), (0.010, tz + 0.19)], segs=36, mat_idx=0)
    for cx, cy in [(0.33, -0.16), (0.35, -0.02)]:
        HD.add_lathe(bm_tea, cx, cy, [(0.004, tz + 0.009), (0.024, tz + 0.009), (0.038, tz + 0.055), (0.034, tz + 0.055), (0.020, tz + 0.015)], segs=28, mat_idx=0)
    comps.append((PL.bmesh_to_obj("ChaiTeaSet", bm_tea, [m_brass]), None, 0.005))

    return comps, bm_col, None


def build_log_bridge_photogram(name):
    rng = random.Random(413)
    m_wood = PL.mat_pbr_tex("HP_BridgeLog", "Bamiyan_PoplarBark", (0.64, 0.52, 0.38), 0.90, 0.0, 2.2, 1.35)
    m_stone = PL.mat_pbr_tex("HP_BridgeStone", "Cave_Sandstone", (0.84, 0.75, 0.62), 0.93, 0.0, 1.8, 1.35, from_cave=True)
    m_rope = PL.mat_pbr_tex("HP_BridgeRope", "Bamiyan_ReedThatch", (0.78, 0.66, 0.44), 0.94, 0.0, 5.0, 1.30)

    comps = []
    bm_col = bmesh.new()

    # 1. 7 gnarled poplar deck logs + 2 heavy cross-bearer beams + rope lashings (NO fake clipping dirt slab!)
    bm_lg = bmesh.new()
    for by in (-1.55, 1.55):
        HD.add_gnarled_log(bm_lg, (-0.95, by, 0.14), (0.95, by, 0.14), 0.115, 0.108, segs=16, rings=10, bend=0.018, mat_idx=0, seed=by * 10)
    for i in range(7):
        lx = -0.72 + i * 0.24
        HD.add_gnarled_log(bm_lg, (lx, -2.05, 0.30 + rng.uniform(-0.01, 0.01)),
                           (lx + rng.uniform(-0.02, 0.02), 2.05, 0.30 + rng.uniform(-0.01, 0.01)),
                           0.105, 0.095, segs=16, rings=14, bend=0.022, mat_idx=0, seed=i * 3.1)
    # Cross-lashings at outer logs
    for sx in (-0.72, 0.72):
        for sy in (-1.55, 1.55):
            HD.add_helical_rope(bm_lg, (sx - 0.06, sy, 0.22), (sx + 0.06, sy, 0.22), 0.125, 0.014, turns=4, mat_idx=1)
    comps.append((PL.bmesh_to_obj("BridgeLogs", bm_lg, [m_wood, m_rope]), None, 0.008))

    # 2. Voxel-Sculpted sandstone abutment boulders anchoring both ends cleanly to ground
    bm_st = bmesh.new()
    for sy in (-1.75, 1.75):
        for sx in (-0.85, -0.35, 0.35, 0.85):
            HD.add_rock(bm_st, sx + rng.uniform(-0.06, 0.06), sy + rng.uniform(-0.08, 0.08), 0.10,
                        0.28, 0.24, 0.15, 0, rot=(0, 0, rng.uniform(0, 3)), detail=3, angular=0.38, flat_z=0.55, seed=sx * 10 + sy)
    ob_st = PL.make_voxel_from_bmesh("BridgeAbutments", bm_st, voxel=0.022, disp_macro=0.024, disp_micro=0.007, seed=413, mat=m_stone)
    comps.append((ob_st, 2200, 0.030))

    HD.add_hd_box(bm_col, 0.0, 0.0, 0.22, 1.75, 4.15, 0.38, 0, cuts=0, bevel=0)
    return comps, bm_col, None


def build_grain_stack_photogram(name):
    m_mud = PL.mat_pbr_tex("HP_KandakMud", "Bamiyan_ClayPlaster", (0.86, 0.74, 0.58), 0.94, 0.0, 1.5, 1.35)
    m_straw = PL.mat_pbr_tex("HP_KandakStraw", "Bamiyan_ReedThatch", (0.88, 0.76, 0.50), 0.95, 0.0, 2.4, 1.40)

    comps = []
    bm_col = bmesh.new()

    # 1. Voxel-Sculpted organic mud-plastered Afghan grain/straw mound (NO fake circular ground disc!)
    bm_st = bmesh.new()
    HD.add_lathe(bm_st, 0.0, 0.0, [
        (0.01, 0.0), (1.38, 0.0), (1.32, 0.58), (1.08, 1.22), (0.68, 1.78), (0.24, 2.22), (0.01, 2.30)
    ], segs=40, mat_idx=0)
    ob_st = PL.make_voxel_from_bmesh("StrawBody", bm_st, voxel=0.032, disp_macro=0.055, disp_micro=0.016, seed=412, mat=m_straw)
    comps.append((ob_st, 3200, 0.045))

    # 2. Hand-plastered clay rain-cap draped over the upper dome
    bm_cp = bmesh.new()
    HD.add_lathe(bm_cp, 0.0, 0.0, [
        (0.74, 1.74), (0.48, 2.06), (0.24, 2.28), (0.01, 2.36), (0.01, 1.74)
    ], segs=36, mat_idx=0)
    ob_cp = PL.make_voxel_from_bmesh("MudCap", bm_cp, voxel=0.024, disp_macro=0.030, disp_micro=0.009, seed=413, mat=m_mud)
    comps.append((ob_cp, 1600, 0.032))

    HD.add_cyl(bm_col, (0.0, 0.0, 0.0), (0.0, 0.0, 2.34), 1.38, 0.22, segs=12, mat_idx=0)
    return comps, bm_col, None


ITEMS = [
    ("TT_Bamiyan_Karez_Wellhead_Entrance", lambda n: build_wellhead_photogram(n, deep_shaft=True), False),
    ("Bamiyan_Karez_Wellhead", lambda n: build_wellhead_photogram(n, deep_shaft=False), True),
    ("Bamiyan_Chaikhana_Canopy", build_chaikhana_photogram, True),
    ("Bamiyan_LogBridge_Small", build_log_bridge_photogram, True),
    ("Bamiyan_GrainStack_Mud", build_grain_stack_photogram, True),
]

for name, fn, write_et in ITEMS:
    HD.clear_scene()
    comps, bm_col, empties = fn(name)
    PL.bake_and_export_photogram(
        name, comps, bm_col, res=2048,
        prefab_dir=(HD.PREFABS_PROPS if write_et else None),
        prefab_rel=("Prefabs/Props/Bamiyan" if write_et else None),
        explode_step=12.0, samples=12, extra_empties=empties
    )

PL.render_photogram_grid([n for n, _, _ in ITEMS], RENDER_OUT, cols=3, tile_w=720, tile_h=540, samples=28)
print("ALL_UPGRADE_BATCH1_DONE")
