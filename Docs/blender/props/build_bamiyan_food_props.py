"""Photogrammetry-grade High-Poly -> Low-Poly builder for all 10 Afghan Food Props:
  1. Bamiyan_Food_Naan_Stack
  2. Bamiyan_Food_Kabuli_Pulao_Platter
  3. Bamiyan_Food_Mantu_Steamer
  4. Bamiyan_Food_Kebab_Skewers_Grill
  5. Bamiyan_Food_Bolani_Platter
  6. Bamiyan_Food_Ashak_Bowl
  7. Bamiyan_Food_Tea_And_Sweets_Tray
  8. Bamiyan_Food_Melons_And_Pomegranates
  9. Bamiyan_Food_DriedFruit_Nuts_Bowls
 10. Bamiyan_Food_Yogurt_And_Lassi_Jars

Uses Voxel-Remesh sculpts + un-decimated 48-seg metalwork/pottery + Exploded High-to-Low 2K Cycles HIP bake
(BCR + NMO with Normal.XY, Metallic, Roughness) + photorealistic Cycles HIP contact sheet verification.
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

PREFABS_FOOD = os.path.join(HD.PREFABS_PROPS, "Food")
RENDER_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\89a38052-76fe-4c3b-9c64-9ce32327ce5f\prop_renders\bamiyan_food_grid.png"


def add_smooth_platter(bm, cx, cy, cz, rx, ry, h=0.036, mat_idx=0, segs=48, disp=0.0020, seed=1):
    rings = []
    for r_s, z in [(0.01, 0.0), (0.78, 0.0), (0.97, h * 0.78), (1.03, h), (0.98, h * 1.03), (0.93, h * 0.88), (0.76, 0.012), (0.01, 0.012)]:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            wob = 0.0
            if disp > 0.0 and r_s > 0.1 and z > 0.004:
                wob = disp * (0.55 * math.sin(a * 5.0 + seed * 1.7 + z * 45.0)
                              + 0.45 * math.cos(a * 9.0 - seed * 2.3 + r_s * 6.0))
            ring.append(bm.verts.new((cx + (rx * r_s + wob) * math.cos(a),
                                      cy + (ry * r_s + wob) * math.sin(a),
                                      cz + z + wob * 0.35)))
        rings.append(ring)
    new_faces = []
    for zi in range(len(rings) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((rings[zi][k], rings[zi][k2], rings[zi + 1][k2], rings[zi + 1][k]))
            f.material_index = mat_idx
            f.smooth = True
            new_faces.append(f)
    # Cap bottom & inner floor so platter is 100% watertight solid (zero see-through!)
    vc0 = bm.verts.new((cx, cy, cz))
    vc1 = bm.verts.new((cx, cy, cz + 0.012))
    for k in range(segs):
        k2 = (k + 1) % segs
        f0 = bm.faces.new((rings[0][k2], rings[0][k], vc0)); f0.material_index = mat_idx; f0.smooth = True; new_faces.append(f0)
        f1 = bm.faces.new((rings[-1][k], rings[-1][k2], vc1)); f1.material_index = mat_idx; f1.smooth = True; new_faces.append(f1)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def build_naan_stack(name):
    rng = random.Random(951)
    m_naan = PL.mat_food_naan("HP_Naan")
    m_cloth = PL.mat_pbr_tex("HP_CrimsonCloth", "Bamiyan_RugFabric", (0.58, 0.10, 0.09), 0.90, 0.0, 4.5, 1.2)
    comps = []
    # Soft folded woven cloth base
    comps.append((PL.make_voxel_rock("Cloth", (0, 0, 0.008), (0.60, 0.48, 0.016), (0, 0, 0.04),
                                     0.006, 0.006, 0.002, 1, m_cloth, flatten_bottom=True), 650))
    for k in range(5):
        ob = PL.make_voxel_bread(f"Naan_{k}", (rng.uniform(-0.016, 0.016), rng.uniform(-0.016, 0.016), 0.028 + k * 0.026),
                                 0.225, 0.132, 0.022, rng.uniform(-0.22, 0.22), 0.0045, k + 1, m_naan)
        comps.append((ob, 750))
    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 0.08, 0.64, 0.50, 0.16, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_kabuli_pulao(name):
    rng = random.Random(952)
    m_brass = PL.mat_metal_weathered("HP_Brass", (0.68, 0.48, 0.18), (0.26, 0.16, 0.05), 0.22, 0.46, 0.92, 65.0, 0.26)
    m_rice = PL.mat_food_rice("HP_BasmatiRice")
    m_meat = PL.mat_food_meat("HP_LambMeat")
    m_carrot = PL.mat_food_organic("HP_CaramelCarrot", (0.65, 0.22, 0.03), (0.90, 0.42, 0.08), 0.30, 50.0, 0.35)
    m_raisin = PL.mat_food_organic("HP_Raisin", (0.06, 0.02, 0.02), (0.20, 0.07, 0.04), 0.28, 60.0, 0.4)

    comps = []
    bm_pl = bmesh.new()
    add_smooth_platter(bm_pl, 0, 0, 0, 0.34, 0.24, 0.042, 0, segs=48)
    comps.append((PL.bmesh_to_obj("Platter", bm_pl, [m_brass]), None))

    comps.append((PL.make_voxel_mound("RiceMound", (0, 0, 0.018), 0.26, 0.18, 0.115, 0.005, 0.018, 0.012, 2, m_rice), 1800))

    for idx, (sx, sy, sz, rz) in enumerate([(-0.075, -0.02, 0.105, 0.4), (0.075, 0.03, 0.105, -0.5), (0.0, -0.055, 0.112, 1.1), (-0.01, 0.05, 0.108, -1.2)]):
        comps.append((PL.make_voxel_rock(f"Lamb_{idx}", (sx, sy, sz), (0.078, 0.052, 0.044), (0.2, 0.1, rz),
                                         0.004, 0.009, 0.003, idx + 10, m_meat, flatten_bottom=False), 320))

    # Julienne caramelized carrots & raisins draped over rice peak
    bm_gar = bmesh.new()
    for k in range(22):
        a = rng.uniform(0, 6.28)
        r0 = rng.uniform(0.02, 0.09)
        r1 = r0 + rng.uniform(0.045, 0.085)
        z0 = 0.125 - r0 * 0.22
        z1 = 0.112 - r1 * 0.30
        HD.add_cyl(bm_gar, (math.cos(a) * r0, math.sin(a) * r0 * 0.72, z0),
                   (math.cos(a + 0.15) * r1, math.sin(a + 0.15) * r1 * 0.72, z1), 0.0045, 0.0038, 6, 0)
    for k in range(18):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(0.03, 0.17)
        HD.add_rock(bm_gar, math.cos(a) * r, math.sin(a) * r * 0.72, 0.128 - r * 0.30, 0.007, 0.005, 0.005, 1, detail=1, angular=0.25, seed=k)
    comps.append((PL.bmesh_to_obj("Garnish", bm_gar, [m_carrot, m_raisin]), None))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 0.08, 0.70, 0.50, 0.16, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_mantu_steamer(name):
    m_alum = PL.mat_metal_weathered("HP_AlumSteamer", (0.56, 0.57, 0.59), (0.24, 0.25, 0.26), 0.24, 0.50, 0.90, 52.0, 0.26)
    m_dough = PL.mat_food_organic("HP_MantuDough", (0.86, 0.80, 0.66), (0.96, 0.92, 0.80), 0.42, 32.0, 0.22)
    m_sauce = PL.mat_food_organic("HP_TomatoLentil", (0.45, 0.08, 0.04), (0.76, 0.19, 0.08), 0.22, 42.0, 0.30)
    m_yog = PL.mat_food_organic("HP_YogurtDrizzle", (0.90, 0.88, 0.82), (0.98, 0.97, 0.94), 0.20, 28.0, 0.15)
    m_herb = PL.mat_food_organic("HP_Mint", (0.06, 0.26, 0.06), (0.18, 0.46, 0.12), 0.58, 55.0, 0.45)

    comps = []
    bm_st = bmesh.new()
    HD.add_lathe(bm_st, 0, 0, [
        (0.005, 0.0), (0.185, 0.0), (0.198, 0.130), (0.212, 0.144), (0.196, 0.156),
        (0.206, 0.270), (0.222, 0.286), (0.214, 0.292), (0.198, 0.284), (0.190, 0.208), (0.005, 0.208)
    ], segs=48, mat_idx=0, disp=0.0032, seed=11)
    for sgn in (-1.0, 1.0):
        HD.add_hd_box(bm_st, sgn * 0.205, 0.0, 0.242, 0.012, 0.048, 0.026, 0, cuts=1, bevel=0.003)
        HD.add_hd_tire(bm_st, sgn * 0.224, 0.0, 0.246, 0.030, 0.007, rot=(1.57, 0.25 * sgn, 1.57), mat_idx=0)
    comps.append((PL.bmesh_to_obj("Steamer", bm_st, [m_alum]), None))

    # 9 pleated Mantu dumplings inside top tier
    bm_dum = bmesh.new()
    for k in range(9):
        a = k * (2.0 * math.pi / 8.0) if k > 0 else 0.0
        r = 0.0 if k == 0 else 0.106
        HD.add_lathe(bm_dum, r * math.cos(a), r * math.sin(a), [
            (0.004, 0.210), (0.036, 0.216), (0.040, 0.234), (0.022, 0.254), (0.009, 0.264), (0.003, 0.260)
        ], segs=20, mat_idx=0, disp=0.0022, seed=k * 3.7)
    comps.append((PL.bmesh_to_obj("Dumplings", bm_dum, [m_dough]), None))

    comps.append((PL.make_voxel_mound("Sauce", (0, 0, 0.252), 0.11, 0.10, 0.018, 0.004, 0.016, 0.006, 3, m_sauce), 500))
    comps.append((PL.make_voxel_mound("Yogurt", (0.015, -0.01, 0.264), 0.065, 0.055, 0.012, 0.0035, 0.014, 0.004, 4, m_yog), 350))
    comps.append((PL.make_voxel_mound("Herb", (-0.01, 0.01, 0.272), 0.032, 0.028, 0.009, 0.003, 0.010, 0.004, 5, m_herb), 220))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 0.30), 0.22, 0.22, 12, 0)
    return comps, bm_col


def build_kebab_grill(name):
    rng = random.Random(954)
    m_iron = PL.mat_metal_weathered("HP_MangalIron", (0.20, 0.16, 0.14), (0.05, 0.04, 0.035), 0.62, 0.90, 0.72, 35.0, 0.32)
    m_steel = PL.mat_metal_weathered("HP_SkewerSteel", (0.74, 0.75, 0.77), (0.28, 0.29, 0.30), 0.24, 0.45, 0.92, 60.0, 0.10)
    m_wood = PL.mat_pbr_tex("HP_HandleWood", "Bamiyan_WeatheredPlanks", (0.72, 0.56, 0.38), 0.82, 0.0, 4.0)
    m_coal = PL.mat_ash_charcoal("HP_GrillCoal", dark=True)
    m_ash = PL.mat_ash_charcoal("HP_GrillAsh", dark=False)
    m_meat = PL.mat_food_meat("HP_KebabMeat")

    comps = []
    bm_gr = bmesh.new()
    HD.add_hd_box(bm_gr, 0.0, 0.0, 0.30, 0.70, 0.30, 0.02, 0, cuts=2, bevel=0.003)
    for sy in (-0.145, 0.145):
        HD.add_hd_box(bm_gr, 0.0, sy, 0.36, 0.70, 0.016, 0.13, 0, cuts=2, bevel=0.003)
    for sx in (-0.342, 0.342):
        HD.add_hd_box(bm_gr, sx, 0.0, 0.36, 0.016, 0.30, 0.13, 0, cuts=2, bevel=0.003)
    for lx in (-0.32, 0.32):
        for ly in (-0.125, 0.125):
            HD.add_hd_box(bm_gr, lx, ly, 0.15, 0.022, 0.022, 0.30, 0, cuts=1, bevel=0.002)
        HD.add_hd_box(bm_gr, lx, 0.0, 0.10, 0.016, 0.25, 0.016, 0, cuts=1, bevel=0.002)
    comps.append((PL.bmesh_to_obj("Brazier", bm_gr, [m_iron]), None))

    # 40 real 3D charcoal & ash chunks inside brazier
    bm_c = bmesh.new()
    for k in range(40):
        HD.add_rock(bm_c, rng.uniform(-0.30, 0.30), rng.uniform(-0.11, 0.11), rng.uniform(0.320, 0.348),
                    rng.uniform(0.018, 0.036), rng.uniform(0.014, 0.028), rng.uniform(0.010, 0.022),
                    mat_idx=0 if k < 28 else 1, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                    detail=2, angular=0.45, seed=k * 2.7)
    comps.append((PL.bmesh_to_obj("CharcoalBed", bm_c, [m_coal, m_ash]), None))

    # 5 flat skewers + turned wooden handles
    bm_sk = bmesh.new()
    for i in range(5):
        sx = -0.24 + i * 0.12
        HD.add_hd_box(bm_sk, sx, 0.02, 0.432, 0.009, 0.44, 0.0035, 0, cuts=1, bevel=0.001)
        HD.add_cyl(bm_sk, (sx, -0.285, 0.432), (sx, -0.188, 0.432), 0.013, 0.010, 14, 1)
    comps.append((PL.bmesh_to_obj("Skewers", bm_sk, [m_steel, m_wood]), None))

    # 20 Voxel-Sculpted charred lamb kebab chunks on the skewers!
    bm_k = bmesh.new()
    for i in range(5):
        sx = -0.24 + i * 0.12
        for p in range(4):
            py = -0.095 + p * 0.064
            HD.add_rock(bm_k, sx, py, 0.434, 0.024, 0.027, 0.021, 0, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                        detail=3, angular=0.32, seed=i * 10 + p)
    comps.append((PL.bmesh_to_obj("KebabChunks", bm_k, [m_meat]), None))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 0.24, 0.76, 0.50, 0.46, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_bolani_platter(name):
    m_brass = PL.mat_metal_weathered("HP_BrassBolani", (0.68, 0.48, 0.18), (0.26, 0.16, 0.05), 0.22, 0.46, 0.92, 65.0, 0.26)
    m_bolani = PL.mat_food_naan("HP_Bolani", crispy_bolani=True)
    m_chut = PL.mat_food_organic("HP_GreenChutney", (0.07, 0.28, 0.05), (0.20, 0.48, 0.11), 0.24, 48.0, 0.40)

    comps = []
    bm_pl = bmesh.new()
    add_smooth_platter(bm_pl, 0, 0, 0, 0.28, 0.28, 0.028, 0, segs=48, disp=0.0020, seed=4)
    HD.add_lathe(bm_pl, 0.125, 0.085, [
        (0.004, 0.013), (0.044, 0.013), (0.058, 0.056), (0.054, 0.059), (0.040, 0.018), (0.004, 0.018)
    ], segs=36, mat_idx=0, disp=0.0014, seed=5)
    comps.append((PL.bmesh_to_obj("PlatterAndBowl", bm_pl, [m_brass]), None))

    for k, (bx, by, bz, rz) in enumerate([(-0.085, 0.045, 0.022, 0.3), (-0.065, -0.095, 0.022, -0.5), (-0.045, -0.020, 0.042, 1.1)]):
        comps.append((PL.make_voxel_bread(f"Bolani_{k}", (bx, by, bz), 0.112, 0.064, 0.014, rz, 0.0038, k + 5, m_bolani, bolani=True), 550))

    comps.append((PL.make_voxel_mound("Chutney", (0.125, 0.085, 0.045), 0.046, 0.046, 0.012, 0.003, 0.012, 0.004, 8, m_chut), 320))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 0.08), 0.28, 0.28, 12, 0)
    return comps, bm_col


def build_ashak_bowl(name):
    m_clay = PL.mat_pbr_tex("HP_GlazedClay", "Cave_Sandstone", (0.78, 0.44, 0.26), 0.36, 0.0, 3.2, 0.65, from_cave=True)
    m_yog = PL.mat_food_organic("HP_AshakYogurt", (0.90, 0.88, 0.82), (0.98, 0.97, 0.94), 0.20, 30.0, 0.20)
    m_sauce = PL.mat_food_organic("HP_AshakSauce", (0.44, 0.08, 0.04), (0.74, 0.18, 0.08), 0.22, 42.0, 0.32)
    m_herb = PL.mat_food_organic("HP_AshakMint", (0.06, 0.26, 0.06), (0.18, 0.46, 0.12), 0.56, 55.0, 0.45)
    m_wood = PL.mat_pbr_tex("HP_SpoonWood", "Bamiyan_WeatheredPlanks", (0.74, 0.58, 0.40), 0.80, 0.0, 4.0)

    comps = []
    bm_bw = bmesh.new()
    HD.add_lathe(bm_bw, 0, 0, [
        (0.005, 0.0), (0.098, 0.0), (0.155, 0.052), (0.178, 0.106), (0.172, 0.110),
        (0.162, 0.104), (0.092, 0.018), (0.005, 0.018)
    ], segs=48, mat_idx=0, disp=0.0024, seed=6)
    PL.add_wooden_spoon(bm_bw, (-0.12, -0.22, 0.012), (0.14, -0.24, 0.012), bowl_len=0.072, bowl_w=0.042, bowl_d=0.016, mat_idx=1)
    comps.append((PL.bmesh_to_obj("BowlAndSpoon", bm_bw, [m_clay, m_wood]), None))

    comps.append((PL.make_voxel_mound("YogurtBed", (0, 0, 0.068), 0.146, 0.146, 0.036, 0.0045, 0.018, 0.009, 1, m_yog), 900))
    comps.append((PL.make_voxel_mound("MeatSauce", (0, 0, 0.096), 0.088, 0.088, 0.020, 0.004, 0.015, 0.007, 2, m_sauce), 550))
    comps.append((PL.make_voxel_mound("MintGarnish", (0.018, -0.018, 0.112), 0.038, 0.036, 0.010, 0.003, 0.010, 0.004, 3, m_herb), 260))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 0.13), 0.20, 0.20, 10, 0)
    return comps, bm_col


def build_tea_sweets_tray(name):
    m_brass = PL.mat_metal_weathered("HP_BrassTea", (0.68, 0.48, 0.18), (0.26, 0.16, 0.05), 0.20, 0.44, 0.94, 65.0, 0.24)
    m_porc = PL.mat_food_organic("HP_Porcelain", (0.88, 0.89, 0.90), (0.97, 0.97, 0.98), 0.16, 20.0, 0.08)
    m_tea = PL.mat_food_organic("HP_GreenTea", (0.36, 0.26, 0.06), (0.56, 0.42, 0.10), 0.12, 18.0, 0.05)
    m_sweet = PL.mat_food_naan("HP_AfghanSweets", crispy_bolani=True)

    comps = []
    bm_br = bmesh.new()
    add_smooth_platter(bm_br, 0, 0, 0, 0.30, 0.24, 0.026, 0, segs=48, disp=0.0020, seed=7)
    # Afghan brass teapot (48 segs + curved spout + arched handle)
    tx, ty = -0.11, 0.02
    HD.add_lathe(bm_br, tx, ty, [
        (0.004, 0.013), (0.064, 0.013), (0.086, 0.062), (0.088, 0.100), (0.068, 0.145),
        (0.040, 0.165), (0.048, 0.182), (0.022, 0.198), (0.012, 0.214), (0.003, 0.218)
    ], segs=48, mat_idx=0, disp=0.0018, seed=8)
    PL.add_curved_tube(bm_br, [(tx + 0.075, ty, 0.080), (tx + 0.108, ty, 0.115), (tx + 0.125, ty, 0.160)], 0.013, 0.007, 16, 0)
    HD.add_hd_tire(bm_br, tx - 0.082, ty, 0.108, 0.044, 0.007, rot=(1.57, 0.0, 0.0), mat_idx=0)
    # Sweets dish
    HD.add_lathe(bm_br, -0.01, -0.105, [
        (0.004, 0.013), (0.044, 0.013), (0.058, 0.036), (0.054, 0.038), (0.040, 0.018), (0.004, 0.018)
    ], segs=36, mat_idx=0)
    comps.append((PL.bmesh_to_obj("BrassTeaSet", bm_br, [m_brass]), None))

    # 3 porcelain Piyala tea cups with amber green tea liquid
    bm_cp = bmesh.new()
    for cx, cy in [(0.095, -0.09), (0.165, 0.01), (0.085, 0.10)]:
        HD.add_lathe(bm_cp, cx, cy, [
            (0.004, 0.013), (0.023, 0.013), (0.038, 0.042), (0.042, 0.064), (0.038, 0.065), (0.020, 0.019), (0.004, 0.019)
        ], segs=36, mat_idx=0)
        HD.add_lathe(bm_cp, cx, cy, [(0.003, 0.048), (0.034, 0.048), (0.034, 0.044)], segs=24, mat_idx=1)
    comps.append((PL.bmesh_to_obj("PiyalaCups", bm_cp, [m_porc, m_tea]), None))

    # Sculpted sweets pile
    comps.append((PL.make_voxel_mound("Sweets", (-0.01, -0.105, 0.020), 0.045, 0.045, 0.024, 0.0035, 0.012, 0.006, 7, m_sweet), 380))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 0.22), 0.30, 0.24, 12, 0)
    return comps, bm_col


def build_melons_pomegranates(name):
    m_straw = PL.mat_pbr_tex("HP_WovenBasket", "Bamiyan_ReedThatch", (0.86, 0.72, 0.48), 0.90, 0.0, 4.5, 1.35)
    m_wmel = PL.mat_food_melon("HP_Watermelon", striped=True)
    m_ymel = PL.mat_food_melon("HP_YellowMelon", striped=False)
    m_pom = PL.mat_food_organic("HP_Pomegranate", (0.34, 0.03, 0.04), (0.74, 0.09, 0.10), 0.34, 38.0, 0.30)

    comps = []
    bm_bk = bmesh.new()
    HD.add_lathe(bm_bk, 0, 0, [
        (0.005, 0.0), (0.28, 0.0), (0.36, 0.22), (0.33, 0.22), (0.26, 0.02), (0.005, 0.02)
    ], segs=48, mat_idx=0, disp=0.004, seed=962)
    HD.add_hd_tire(bm_bk, 0, 0, 0.22, 0.345, 0.016, mat_idx=0)
    comps.append((PL.bmesh_to_obj("Basket", bm_bk, [m_straw]), None))

    # 3 smooth organic ellipsoidal melons cleanly spaced inside basket (ZERO melon-to-melon clipping!)
    bm_ml = bmesh.new()
    HD.add_rock(bm_ml, -0.115, -0.055, 0.115, 0.110, 0.088, 0.088, 0, rot=(0.08, 0.04, 0.2), detail=4, angular=0.022, seed=1)
    HD.add_rock(bm_ml, 0.115, 0.045, 0.115, 0.112, 0.086, 0.086, 1, rot=(0.04, -0.08, 0.6), detail=4, angular=0.022, seed=2)
    HD.add_rock(bm_ml, 0.000, 0.005, 0.258, 0.096, 0.082, 0.082, 0, rot=(-0.06, 0.08, -0.3), detail=4, angular=0.022, seed=3)
    comps.append((PL.bmesh_to_obj("Melons", bm_ml, [m_wmel, m_ymel]), None))

    # 4 Pomegranates with 3D crown calyxes
    bm_pm = bmesh.new()
    for idx, (px, py, pz) in enumerate([(0.42, -0.10, 0.048), (0.49, 0.02, 0.046), (0.38, 0.09, 0.046), (-0.06, 0.11, 0.225)]):
        HD.add_rock(bm_pm, px, py, pz, 0.050, 0.050, 0.048, 0, detail=3, angular=0.07, seed=idx * 13)
        HD.add_cyl(bm_pm, (px, py, pz + 0.044), (px, py, pz + 0.058), 0.012, 0.016, 8, 0)
    comps.append((PL.bmesh_to_obj("Pomegranates", bm_pm, [m_pom]), None))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 0.34), 0.48, 0.36, 12, 0)
    return comps, bm_col


def build_dried_fruit_nuts(name):
    m_cloth = PL.mat_pbr_tex("HP_NutCloth", "Bamiyan_RugFabric", (0.58, 0.10, 0.09), 0.90, 0.0, 4.5, 1.2)
    m_wood = PL.mat_pbr_tex("HP_TurnedWood", "Bamiyan_WeatheredPlanks", (0.64, 0.44, 0.26), 0.65, 0.0, 3.8)
    m_apricot = PL.mat_food_organic("HP_Apricots", (0.72, 0.32, 0.04), (0.94, 0.56, 0.12), 0.46, 75.0, 0.65)
    m_almond = PL.mat_food_organic("HP_Almonds", (0.46, 0.26, 0.11), (0.74, 0.50, 0.26), 0.52, 85.0, 0.70)
    m_pist = PL.mat_food_organic("HP_Pistachios", (0.28, 0.42, 0.14), (0.76, 0.72, 0.52), 0.58, 90.0, 0.75)
    m_rais = PL.mat_food_organic("HP_DarkRaisins", (0.08, 0.03, 0.03), (0.28, 0.10, 0.06), 0.36, 95.0, 0.70)

    comps = []
    comps.append((PL.make_voxel_rock("Mat", (0, 0, 0.008), (0.66, 0.54, 0.016), (0, 0, 0.02), 0.006, 0.005, 0.002, 9, m_cloth, True), 600))

    bm_bw = bmesh.new()
    specs = [(-0.15, -0.11, m_apricot, "Apricot"), (0.15, -0.11, m_almond, "Almond"),
             (-0.15, 0.11, m_pist, "Pistachio"), (0.15, 0.11, m_rais, "Raisin")]
    for bx, by, fmat, fnm in specs:
        HD.add_lathe(bm_bw, bx, by, [
            (0.004, 0.016), (0.072, 0.016), (0.116, 0.084), (0.108, 0.086), (0.068, 0.024), (0.004, 0.024)
        ], segs=40, mat_idx=0, disp=0.0018, seed=hash(fnm) % 100)
        comps.append((PL.make_voxel_mound(f"Heap_{fnm}", (bx, by, 0.062), 0.096, 0.096, 0.048, 0.004, 0.014, 0.010, hash(fnm) % 10, fmat), 550))
    comps.append((PL.bmesh_to_obj("WoodBowls", bm_bw, [m_wood]), None))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 0.07, 0.70, 0.58, 0.14, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_yogurt_lassi_jars(name):
    m_board = PL.mat_pbr_tex("HP_BoardWood", "Bamiyan_WeatheredPlanks", (0.72, 0.56, 0.38), 0.84, 0.0, 3.0)
    m_clay = PL.mat_pbr_tex("HP_Terracotta", "Cave_Sandstone", (0.78, 0.46, 0.28), 0.62, 0.0, 3.2, 0.85, from_cave=True)
    m_churn = PL.mat_pbr_tex("HP_ChurnWood", "Bamiyan_WeatheredPlanks", (0.58, 0.38, 0.22), 0.74, 0.0, 3.5)
    m_yog = PL.mat_food_organic("HP_CreamYogurt", (0.91, 0.89, 0.84), (0.98, 0.97, 0.94), 0.18, 28.0, 0.16)

    comps = []
    bm_all = bmesh.new()
    HD.add_hd_box(bm_all, 0, 0, 0.015, 0.66, 0.46, 0.030, 0, cuts=2, bevel=0.006, disp=0.002, seed=970)
    # Terracotta yogurt crock
    HD.add_lathe(bm_all, -0.16, 0.02, [
        (0.005, 0.030), (0.088, 0.030), (0.126, 0.145), (0.106, 0.240), (0.098, 0.266),
        (0.086, 0.266), (0.084, 0.180), (0.005, 0.180)
    ], segs=48, mat_idx=1, disp=0.0028, seed=971)
    # Traditional wooden butter/doogh churn + dasher stick
    HD.add_lathe(bm_all, 0.15, 0.06, [
        (0.005, 0.030), (0.082, 0.030), (0.090, 0.268), (0.072, 0.292), (0.005, 0.292)
    ], segs=40, mat_idx=2, disp=0.0022, seed=973)
    HD.add_gnarled_log(bm_all, (0.15, 0.06, 0.27), (0.15, 0.06, 0.47), 0.013, 0.011, segs=12, rings=4, bend=0.006, mat_idx=2, seed=972)
    # 2 clay lassi tumblers cleanly in front
    for cx, cy in [(0.03, -0.13), (0.17, -0.13)]:
        HD.add_lathe(bm_all, cx, cy, [
            (0.004, 0.030), (0.034, 0.030), (0.044, 0.116), (0.039, 0.116), (0.030, 0.042), (0.004, 0.042)
        ], segs=36, mat_idx=1, disp=0.0016, seed=int(cx * 100))
    comps.append((PL.bmesh_to_obj("JarsAndBoard", bm_all, [m_board, m_clay, m_churn]), None))

    comps.append((PL.make_voxel_mound("CrockYogurt", (-0.16, 0.02, 0.220), 0.082, 0.082, 0.020, 0.004, 0.016, 0.005, 1, m_yog), 420))
    for idx, (cx, cy) in enumerate([(0.03, -0.13), (0.17, -0.13)]):
        comps.append((PL.make_voxel_mound(f"CupYog_{idx}", (cx, cy, 0.100), 0.036, 0.036, 0.009, 0.003, 0.012, 0.003, idx + 2, m_yog), 220))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 0.24, 0.68, 0.48, 0.48, 0, cuts=0, bevel=0)
    return comps, bm_col


ITEMS = [
    ("Bamiyan_Food_Naan_Stack", build_naan_stack),
    ("Bamiyan_Food_Kabuli_Pulao_Platter", build_kabuli_pulao),
    ("Bamiyan_Food_Mantu_Steamer", build_mantu_steamer),
    ("Bamiyan_Food_Bolani_Platter", build_bolani_platter),
    ("Bamiyan_Food_Ashak_Bowl", build_ashak_bowl),
    ("Bamiyan_Food_Tea_And_Sweets_Tray", build_tea_sweets_tray),
    ("Bamiyan_Food_Melons_And_Pomegranates", build_melons_pomegranates),
    ("Bamiyan_Food_DriedFruit_Nuts_Bowls", build_dried_fruit_nuts),
    ("Bamiyan_Food_Yogurt_And_Lassi_Jars", build_yogurt_lassi_jars),
]

for name, fn in ITEMS:
    HD.clear_scene()
    comps, bm_col = fn(name)
    PL.bake_and_export_photogram(
        name, comps, bm_col, res=2048,
        prefab_dir=PREFABS_FOOD, prefab_rel="Prefabs/Props/Bamiyan/Food",
        explode_step=2.5, samples=12
    )

PL.render_photogram_grid([n for n, _ in ITEMS], RENDER_OUT, cols=5, tile_w=640, tile_h=480, samples=28)
print("ALL_PHOTOGRAM_FOOD_DONE")
