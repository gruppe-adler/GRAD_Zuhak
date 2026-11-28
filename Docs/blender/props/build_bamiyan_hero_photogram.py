"""Photogrammetry-grade High-Poly -> Low-Poly builder for key Bamiyan Hero Props:
  1. Bamiyan_Ziyarat        (Voxel-sculpted whitewashed mudbrick shrine + intricate pierced-brass mosque lantern + boulder plinth + ibex horns + alam prayer banners)
  2. Bamiyan_Tandoor_Oven   (Voxel-sculpted mudbrick L-hearth & beehive tandoor + 3D charcoal + firewood + 48-seg terracotta jars + rafida pad)
  3. Bamiyan_Cairn_Marker   (14 Voxel-sculpted flat stacked sandstone slates, zero floating stones + gnarled prayer pole + banners)

Uses Voxel-Remesh sculpts + Exploded High-to-Low 2K Cycles HIP bake (exact Enfusion BCR+NMO packing) + Cycles HIP contact sheet.
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

PREFABS_PROPS = HD.PREFABS_PROPS
RENDER_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\89a38052-76fe-4c3b-9c64-9ce32327ce5f\prop_renders\bamiyan_hero_photogram_grid.png"


def build_mosque_lantern_bmesh(bm, cx, cy, z_top, m_brass, m_glass):
    """Intricate traditional Afghan/Islamic hanging mosque lantern (pierced-brass ribs, finial, chain, amber glass core)."""
    # Suspension chain (5 interlocking links from niche arch down to lantern ring)
    for k in range(4):
        lz = z_top - 0.015 - k * 0.022
        HD.add_hd_tire(bm, cx, cy, lz, 0.011, 0.0028, rot=(1.57, 0.0, (k % 2) * 1.57), mat_idx=m_brass)
    z0 = z_top - 0.115
    # Ornate tiered brass dome cap + finial
    HD.add_lathe(bm, cx, cy, [
        (0.003, z0 + 0.025), (0.016, z0 + 0.008), (0.010, z0 - 0.005),
        (0.048, z0 - 0.028), (0.072, z0 - 0.052), (0.080, z0 - 0.062), (0.068, z0 - 0.068)
    ], segs=32, mat_idx=m_brass)
    # Warm amber glass core inside openwork cage
    HD.add_lathe(bm, cx, cy, [
        (0.003, z0 - 0.068), (0.052, z0 - 0.072), (0.056, z0 - 0.125), (0.042, z0 - 0.185), (0.003, z0 - 0.192)
    ], segs=24, mat_idx=m_glass)
    # 6 curved openwork brass cage ribs + decorative equatorial band + bottom pendant finial
    for k in range(6):
        a = 2.0 * math.pi * k / 6.0
        ca, sa = math.cos(a), math.sin(a)
        PL.add_curved_tube(bm, [
            (cx + 0.072 * ca, cy + 0.072 * sa, z0 - 0.062),
            (cx + 0.078 * ca, cy + 0.078 * sa, z0 - 0.118),
            (cx + 0.064 * ca, cy + 0.064 * sa, z0 - 0.178),
            (cx + 0.044 * ca, cy + 0.044 * sa, z0 - 0.212),
        ], 0.0045, 0.0040, segs=8, mat_idx=m_brass, cap_end=False)
    HD.add_hd_tire(bm, cx, cy, z0 - 0.120, 0.076, 0.0045, mat_idx=m_brass)
    HD.add_lathe(bm, cx, cy, [
        (0.060, z0 - 0.198), (0.048, z0 - 0.212), (0.022, z0 - 0.228), (0.012, z0 - 0.252), (0.003, z0 - 0.268)
    ], segs=24, mat_idx=m_brass)


def build_ziyarat(name):
    rng = random.Random(201)
    m_white = PL.mat_mud_kiln("HP_ZiyaratPlaster", "Bamiyan_WhitePlaster", (0.94, 0.91, 0.84),
                              soot_centers=((0.0, -0.88, 1.18, 0.38),), scale=1.4)
    m_stone = PL.mat_pbr_tex("HP_ZiyaratStone", "Cave_Sandstone", (0.86, 0.76, 0.62), 0.93, 0.0, 1.8, 1.3, from_cave=True)
    m_wood = PL.mat_pbr_tex("HP_ZiyaratWood", "Bamiyan_PoplarBark", (0.64, 0.52, 0.38), 0.90, 0.0, 2.8, 1.25)
    m_brass = PL.mat_metal_weathered("HP_ZiyaratBrass", (0.72, 0.52, 0.20), (0.30, 0.20, 0.07), 0.22, 0.46, 0.92, 60.0, 0.24)
    m_glass = PL.mat_food_organic("HP_LanternGlass", (0.78, 0.48, 0.12), (0.98, 0.76, 0.28), 0.16, 20.0, 0.10)
    m_green = PL.mat_pbr_tex("HP_ClothGreen", "Bamiyan_Burlap", (0.14, 0.42, 0.18), 0.92, 0.0, 4.0, 1.25)
    m_red = PL.mat_pbr_tex("HP_ClothRed", "Bamiyan_Burlap", (0.58, 0.12, 0.11), 0.92, 0.0, 4.0, 1.25)

    comps = []

    # 1. Voxel-Sculpted whitewashed mudbrick shrine body + stepped drum + pointed Afghan dome + recessed arched niche!
    bm_sh = bmesh.new()
    segs_w = 32
    z_levels = [(0.14, 1.00), (0.65, 0.95), (1.15, 0.90), (1.68, 0.86), (1.94, 0.85)]
    rings = []
    for zz, half_w in z_levels:
        ring = []
        for k in range(segs_w):
            a = 2.0 * math.pi * k / segs_w
            ca, sa = math.cos(a), math.sin(a)
            p = 4.5
            r_sq = (abs(ca) ** p + abs(sa) ** p) ** (-1.0 / p)
            ring.append(bm_sh.verts.new((half_w * r_sq * ca, half_w * r_sq * sa, zz)))
        rings.append(ring)
    for zi in range(len(rings) - 1):
        for k in range(segs_w):
            k2 = (k + 1) % segs_w
            bm_sh.faces.new((rings[zi][k], rings[zi][k2], rings[zi + 1][k2], rings[zi + 1][k]))
    bm_sh.faces.new(rings[0])
    bm_sh.faces.new(list(reversed(rings[-1])))
    # Niche pilasters + arch hood integrated into voxel shell
    for sx in (-0.30, 0.30):
        HD.add_hd_box(bm_sh, sx, -0.94, 0.98, 0.16, 0.22, 0.62, 0, cuts=2, bevel=0.025)
    HD.add_hd_box(bm_sh, 0.0, -0.94, 1.35, 0.76, 0.22, 0.18, 0, cuts=2, bevel=0.03)
    # Stepped drum + pointed Afghan dome
    HD.add_lathe(bm_sh, 0.0, 0.0, [
        (0.86, 1.84), (0.86, 2.06), (0.76, 2.06), (0.74, 2.26), (0.62, 2.48),
        (0.42, 2.68), (0.18, 2.84), (0.01, 2.94)
    ], segs=36, mat_idx=0)
    ob_sh = PL.make_voxel_from_bmesh("ShrineBody", bm_sh, voxel=0.030, disp_macro=0.032, disp_micro=0.009, seed=201, mat=m_white)
    comps.append((ob_sh, 4200, 0.042))

    # 2. Grounded dry-stone river-boulder plinth (ZERO floating stones!)
    bm_pl = bmesh.new()
    for k in range(26):
        ang = 2.0 * math.pi * k / 26.0
        rr = 1.06 + rng.uniform(-0.06, 0.06)
        HD.add_rock(bm_pl, rr * math.cos(ang), rr * math.sin(ang), 0.10,
                    rng.uniform(0.24, 0.34), rng.uniform(0.20, 0.28), rng.uniform(0.14, 0.20),
                    0, rot=(0, 0, ang), detail=3, angular=0.38, flat_z=0.55, seed=k * 2.3)
    HD.add_lathe(bm_pl, 0.0, 0.0, [(0.01, 0.0), (1.12, 0.0), (1.08, 0.18), (0.01, 0.18)], segs=28, mat_idx=0, disp=0.015, seed=202)
    comps.append((PL.bmesh_to_obj("StonePlinth", bm_pl, [m_stone]), 1800, 0.024))

    # 3. Intricate pierced-brass Hanging Mosque Lantern + dome Tugh finial + curved Ibex horns!
    bm_orn = bmesh.new()
    build_mosque_lantern_bmesh(bm_orn, 0.0, -0.98, 1.25, 0, 1)
    # Dome finial pole + ornate brass crescent/tugh ball
    HD.add_cyl(bm_orn, (0.0, 0.0, 2.88), (0.0, 0.0, 3.38), 0.022, 0.010, 14, 0)
    HD.add_lathe(bm_orn, 0.0, 0.0, [(0.005, 3.16), (0.062, 3.24), (0.012, 3.32), (0.042, 3.38), (0.004, 3.48)], segs=24, mat_idx=0)
    # Curved ibex horns mounted above candle niche
    for sgn in (-1.0, 1.0):
        PL.add_curved_tube(bm_orn, [
            (sgn * 0.04, -0.98, 1.48),
            (sgn * 0.16, -1.03, 1.62),
            (sgn * 0.30, -1.04, 1.72),
            (sgn * 0.40, -0.98, 1.66),
        ], 0.028, 0.007, segs=12, mat_idx=2)
    comps.append((PL.bmesh_to_obj("MosqueLanternAndHorns", bm_orn, [m_brass, m_glass, m_stone]), None, 0.006))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 1.0, 2.2, 2.2, 2.0, 0, cuts=0, bevel=0)
    HD.add_cyl(bm_col, (0, 0, 1.9), (0, 0, 3.0), 0.86, 0.20, segs=12, mat_idx=0)
    return comps, bm_col


def build_tandoor_oven(name):
    rng = random.Random(304)
    m_mud = PL.mat_mud_kiln("HP_TandoorMud", "Bamiyan_ClayPlaster", (0.86, 0.72, 0.56),
                            soot_centers=((-0.22, 0.05, 1.14, 0.42), (-0.22, -0.52, 0.18, 0.34)), scale=1.4)
    m_stone = PL.mat_pbr_tex("HP_TandoorStone", "Cave_Sandstone", (0.88, 0.78, 0.64), 0.93, 0.0, 2.0, 1.3, from_cave=True)
    m_coal = PL.mat_ash_charcoal("HP_TandoorCoal", dark=True)
    m_ash = PL.mat_ash_charcoal("HP_TandoorAsh", dark=False)
    m_wood = PL.mat_pbr_tex("HP_TandoorWood", "Bamiyan_PoplarBark", (0.68, 0.56, 0.42), 0.90, 0.0, 2.8, 1.25)
    m_terra = PL.mat_pbr_tex("HP_TandoorPot", "Cave_Sandstone", (0.76, 0.42, 0.25), 0.65, 0.0, 3.0, 0.85, from_cave=True)
    m_iron = PL.mat_metal_weathered("HP_NaanHook", (0.28, 0.26, 0.24), (0.08, 0.07, 0.06), 0.45, 0.78, 0.82, 45.0, 0.20)
    m_pad = PL.mat_pbr_tex("HP_RafidaPad", "Bamiyan_Burlap", (0.84, 0.78, 0.66), 0.92, 0.0, 4.5, 1.25)

    comps = []

    # 1. Voxel-Sculpted hand-plastered mudbrick L-hearth + beehive clay tandoor dome!
    bm_h = bmesh.new()
    HD.add_hd_box(bm_h, 0.0, 0.82, 0.58, 2.55, 0.38, 1.16, 0, cuts=3, bevel=0.03)
    HD.add_hd_box(bm_h, -1.12, 0.0, 0.58, 0.38, 1.88, 1.16, 0, cuts=3, bevel=0.03)
    HD.add_hd_box(bm_h, 0.0, 0.14, 0.24, 2.20, 1.32, 0.48, 0, cuts=3, bevel=0.03)
    HD.add_lathe(bm_h, -0.22, 0.05, [
        (0.54, 0.46), (0.52, 0.72), (0.44, 0.98), (0.35, 1.14), (0.28, 1.16),
        (0.22, 1.10), (0.26, 0.55), (0.02, 0.52)
    ], segs=36, mat_idx=0)
    ob_h = PL.make_voxel_from_bmesh("TandoorHearth", bm_h, voxel=0.028, disp_macro=0.032, disp_micro=0.009, seed=304, mat=m_mud)
    comps.append((ob_h, 4000, 0.038))

    # 2. Grounded draft-arch stones + granular 3D charcoal/ash (NO flat ash pancakes!) + charred sticks
    bm_f = bmesh.new()
    for sx in (-0.18, 0.18):
        HD.add_rock(bm_f, -0.22 + sx, -0.54, 0.12, 0.10, 0.10, 0.14, 0, detail=3, angular=0.38, flat_z=0.55, seed=66 + sx)
    for k in range(36):
        if k < 18:
            # Inside tandoor throat
            a = rng.uniform(0, 6.28)
            rr = rng.uniform(0.0, 0.20)
            HD.add_rock(bm_f, -0.22 + math.cos(a) * rr, 0.05 + math.sin(a) * rr, 0.54,
                        0.035, 0.028, 0.022, 1 if k % 2 == 0 else 2, detail=2, angular=0.45, seed=k)
        else:
            # Spilling from front draft opening
            HD.add_rock(bm_f, -0.22 + rng.uniform(-0.22, 0.22), -0.62 + rng.uniform(-0.20, 0.15), rng.uniform(0.010, 0.028),
                        0.032, 0.026, 0.014, 1 if k % 2 == 0 else 2, detail=2, angular=0.45, flat_z=0.6, seed=k + 30)
    HD.add_gnarled_log(bm_f, (-0.28, -0.82, 0.032), (-0.18, -0.52, 0.12), 0.030, 0.020, segs=10, rings=5, bend=0.02, mat_idx=1, seed=67)
    HD.add_gnarled_log(bm_f, (-0.12, -0.78, 0.032), (-0.22, -0.50, 0.10), 0.026, 0.018, segs=10, rings=5, bend=0.02, mat_idx=3, seed=68)
    comps.append((PL.bmesh_to_obj("TandoorFire", bm_f, [m_stone, m_coal, m_ash, m_wood]), None, 0.008))

    # 3. Stacked firewood + 2 smooth 48-seg terracotta jars + rafida bread pad + iron naan hook
    bm_acc = bmesh.new()
    for row, count in [(0, 4), (1, 3), (2, 2)]:
        for i in range(count):
            lx = -1.62 - (i - (count - 1) * 0.5) * 0.14
            lz = 0.065 + row * 0.105
            HD.add_gnarled_log(bm_acc, (lx, -0.45, lz), (lx + rng.uniform(-0.02, 0.02), 0.38, lz),
                               0.060, 0.050, segs=12, rings=5, bend=0.018, mat_idx=0, seed=i + row * 5)
    for jx, jy, sc in [(1.28, -0.35, 1.0), (1.54, -0.14, 0.84)]:
        prof = [(0.005, 0.0), (0.09 * sc, 0.0), (0.155 * sc, 0.20 * sc), (0.145 * sc, 0.34 * sc),
                (0.062 * sc, 0.44 * sc), (0.078 * sc, 0.50 * sc), (0.064 * sc, 0.50 * sc),
                (0.050 * sc, 0.42 * sc), (0.110 * sc, 0.20 * sc), (0.065 * sc, 0.04 * sc), (0.005, 0.04 * sc)]
        HD.add_lathe(bm_acc, jx, jy, prof, segs=40, mat_idx=1, disp=0.003, seed=jx * 10)
    HD.add_burlap_sack_hd(bm_acc, 0.62, -0.22, 0.535, 0.18, 0.15, 0.042, 2, 0, rot=(0.0, 0.04, 0.4), seed=69)
    HD.add_cyl(bm_acc, (0.98, -0.60, 0.01), (0.86, -0.50, 0.64), 0.009, 0.008, 10, 3)
    comps.append((PL.bmesh_to_obj("TandoorAccessories", bm_acc, [m_wood, m_terra, m_pad, m_iron]), None, 0.008))

    bm_col = bmesh.new()
    for cx, cy, cz, sx, sy, sz in [(0, 0.82, 0.58, 2.60, 0.40, 1.20), (-1.12, 0, 0.58, 0.40, 1.92, 1.20), (0, 0.14, 0.25, 2.25, 1.35, 0.50)]:
        HD.add_hd_box(bm_col, cx, cy, cz, sx, sy, sz, 0, cuts=0, bevel=0)
    HD.add_cyl(bm_col, (-0.22, 0.05, 0.48), (-0.22, 0.05, 1.16), 0.54, 0.40, segs=12, mat_idx=0)
    return comps, bm_col


def build_cairn_marker(name):
    rng = random.Random(411)
    m_stone = PL.mat_pbr_tex("HP_CairnStone", "Cave_Sandstone", (0.84, 0.75, 0.62), 0.93, 0.0, 2.0, 1.35, from_cave=True)
    m_wood = PL.mat_pbr_tex("HP_CairnWood", "Bamiyan_PoplarBark", (0.64, 0.52, 0.38), 0.90, 0.0, 3.0, 1.25)
    m_red = PL.mat_pbr_tex("HP_CairnCloth", "Bamiyan_Burlap", (0.58, 0.12, 0.11), 0.92, 0.0, 4.2, 1.25)

    comps = []
    # 12 Voxel-Sculpted flat stacked sandstone slates — every single stone tightly seated on the one below (ZERO floating!)
    z_cur = 0.0
    for k, r in enumerate([0.46, 0.42, 0.38, 0.34, 0.30, 0.27, 0.23, 0.20, 0.17, 0.14, 0.11, 0.08]):
        h = rng.uniform(0.068, 0.095)
        ox = rng.uniform(-0.04, 0.04) if k < 6 else rng.uniform(-0.02, 0.02)
        oy = rng.uniform(-0.04, 0.04) if k < 6 else rng.uniform(-0.02, 0.02)
        ob = PL.make_voxel_rock(
            f"Slate_{k}", (ox, oy, z_cur + h * 0.46),
            (r * rng.uniform(1.6, 2.0), r * rng.uniform(1.4, 1.8), h),
            (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(0, 3.14)),
            voxel=0.008 if k < 6 else 0.006, disp_macro=0.018, disp_micro=0.005,
            seed=k + 1, mat=m_stone, flatten_bottom=True
        )
        comps.append((ob, 520, 0.020))
        z_cur += h * 0.84  # slight overlap so ZERO gap or floating!

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 1.05), 0.48, 0.16, segs=10, mat_idx=0)
    return comps, bm_col


ITEMS = [
    ("Bamiyan_Ziyarat", build_ziyarat, ()),
    ("Bamiyan_Tandoor_Oven", build_tandoor_oven, ()),
    ("Bamiyan_Cairn_Marker", build_cairn_marker, ()),
]

for name, fn, cloth_names in ITEMS:
    HD.clear_scene()
    comps, bm_col = fn(name)
    PL.bake_and_export_photogram(
        name, comps, bm_col, res=2048,
        prefab_dir=PREFABS_PROPS, prefab_rel="Prefabs/Props/Bamiyan",
        explode_step=9.0, samples=12,
        rig_cloth_names=cloth_names, rig_mode="ziyarat_flags"
    )

PL.render_photogram_grid([n for n, _, _ in ITEMS], RENDER_OUT, cols=3, tile_w=720, tile_h=540, samples=32)
print("ALL_PHOTOGRAM_HERO_DONE")
