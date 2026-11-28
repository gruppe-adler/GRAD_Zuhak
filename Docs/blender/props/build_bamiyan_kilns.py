"""Photogrammetry-grade High-Poly -> Low-Poly builder for 3 traditional Afghan / Bamiyan mud & brick kilns:
  1. Bamiyan_Kiln_Pottery_Beehive  (Voxel-sculpted mudbrick beehive kiln + soot flue + stone base + terracotta jars + firewood)
  2. Bamiyan_Kiln_Brick_Clamp      (Voxel-sculpted battered mudbrick clamp kiln + twin fire arches + stacked brick courses)
  3. Bamiyan_Kiln_Lime_Dome        (Voxel-sculpted stone & lime-dusted conical kiln + stoke tunnel + limestone boulders + lime sacks)

Uses Voxel-Remesh sculpts + Exploded High-to-Low 2K Cycles HIP bake + photorealistic Cycles HIP contact sheet verification.
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

PREFABS_PROPS = HD.PREFABS_PROPS
RENDER_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\89a38052-76fe-4c3b-9c64-9ce32327ce5f\prop_renders\bamiyan_kilns_grid.png"


def build_kiln_pottery_beehive(name):
    rng = random.Random(801)
    m_mud = PL.mat_mud_kiln("HP_BeehiveMud", "Bamiyan_ClayPlaster", (0.86, 0.72, 0.56),
                            soot_centers=((0.0, -1.25, 0.42, 0.65), (0.0, 0.0, 2.55, 0.68)), scale=1.3)
    m_stone = PL.mat_pbr_tex("HP_KilnStone", "Cave_Sandstone", (0.90, 0.80, 0.66), 0.93, 0.0, 1.8, 1.25, from_cave=True)
    m_coal = PL.mat_ash_charcoal("HP_KilnCoal", dark=True)
    m_ash = PL.mat_ash_charcoal("HP_KilnAsh", dark=False)
    m_wood = PL.mat_pbr_tex("HP_Firewood", "Bamiyan_PoplarBark", (0.68, 0.56, 0.42), 0.90, 0.0, 2.6, 1.3)
    m_terra = PL.mat_pbr_tex("HP_TerracottaPot", "Cave_Sandstone", (0.76, 0.42, 0.25), 0.68, 0.0, 3.0, 0.85, from_cave=True)

    comps = []

    # 1. Hollow beehive dome shell -> Voxel-Remeshed & sculpted for organic hand-plastered Afghan mud!
    bm_dome = bmesh.new()
    segs = 36
    prof = [
        (1.42, 0.0, 1.00, 0.0),
        (1.36, 0.55, 0.96, 0.55),
        (1.20, 1.15, 0.84, 1.15),
        (0.92, 1.75, 0.62, 1.75),
        (0.58, 2.28, 0.36, 2.28),
        (0.46, 2.58, 0.30, 2.56),
    ]
    out_r, in_r = [], []
    for r_o, z_o, r_i, z_i in prof:
        ro_row, ri_row = [], []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ro_row.append(bm_dome.verts.new((r_o * math.cos(a), r_o * math.sin(a), z_o)))
            ri_row.append(bm_dome.verts.new((r_i * math.cos(a), r_i * math.sin(a), z_i)))
        out_r.append(ro_row)
        in_r.append(ri_row)
    for zi in range(len(prof) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm_dome.faces.new((out_r[zi][k2], out_r[zi + 1][k2], out_r[zi + 1][k], out_r[zi][k]))
            bm_dome.faces.new((in_r[zi][k], in_r[zi + 1][k], in_r[zi + 1][k2], in_r[zi][k2]))
    for k in range(segs):
        k2 = (k + 1) % segs
        bm_dome.faces.new((in_r[-1][k], out_r[-1][k], out_r[-1][k2], in_r[-1][k2]))
        bm_dome.faces.new((out_r[0][k], in_r[0][k], in_r[0][k2], out_r[0][k2]))
    # Add thick stoke-hole mud arch collar directly into dome before voxel remesh
    HD.add_hd_box(bm_dome, -0.42, -1.26, 0.34, 0.24, 0.42, 0.68, 0, cuts=2, bevel=0.04)
    HD.add_hd_box(bm_dome, 0.42, -1.26, 0.34, 0.24, 0.42, 0.68, 0, cuts=2, bevel=0.04)
    HD.add_hd_box(bm_dome, 0.0, -1.26, 0.78, 1.08, 0.44, 0.24, 0, cuts=2, bevel=0.05)

    # Watertight Voxel-Remeshed beehive dome, then carve arched stoke-hole opening via Boolean DIFFERENCE!
    ob_dome = PL.make_voxel_from_bmesh("KilnDome", bm_dome, voxel=0.032, disp_macro=0.045, disp_micro=0.012, seed=801, mat=m_mud)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -1.12, 0.34))
    cut_ob = bpy.context.active_object
    cut_ob.scale = (0.64, 0.95, 0.68)
    bpy.ops.object.transform_apply(scale=True)
    bool_m = ob_dome.modifiers.new("StokeCut", "BOOLEAN")
    bool_m.operation = "DIFFERENCE"
    bool_m.object = cut_ob
    bpy.context.view_layer.objects.active = ob_dome
    bpy.ops.object.modifier_apply(modifier="StokeCut")
    bpy.data.objects.remove(cut_ob, do_unlink=True)
    comps.append((ob_dome, 3800, 0.045))

    # 2. Foundation ring of sculpted sandstone boulders (joined into one voxel-remeshed ring)
    bm_st = bmesh.new()
    for k in range(18):
        a = 2.0 * math.pi * k / 18.0
        if abs(a + math.pi * 0.5) < 0.42:
            continue
        HD.add_rock(bm_st, 1.38 * math.cos(a), 1.38 * math.sin(a), 0.11, 0.26, 0.22, 0.15, 0,
                    rot=(0, 0, a + rng.uniform(-0.2, 0.2)), detail=3, angular=0.38, flat_z=0.60, seed=k * 2.1)
    comps.append((PL.bmesh_to_obj("StoneRing", bm_st, [m_stone]), 1600, 0.025))

    # 3. Granular 3D ash & charcoal chunks inside & spilling from stoke-hole + charred logs (NO flat ash pancake!)
    bm_fire = bmesh.new()
    for k in range(38):
        ax = rng.uniform(-0.42, 0.42)
        ay = rng.uniform(-1.72, -0.45)
        HD.add_rock(bm_fire, ax, ay, rng.uniform(0.012, 0.045),
                    rng.uniform(0.035, 0.085), rng.uniform(0.030, 0.075), rng.uniform(0.014, 0.036),
                    mat_idx=0 if k < 22 else 1, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                    detail=2, angular=0.45, flat_z=0.6, seed=k * 3.1)
    for lx in (-0.14, 0.06, 0.18):
        HD.add_gnarled_log(bm_fire, (lx, -1.92, 0.038), (lx * 0.5, -1.10, 0.10), 0.038, 0.026, segs=10, rings=5, bend=0.022, mat_idx=0, seed=lx * 10)
    comps.append((PL.bmesh_to_obj("StokeFire", bm_fire, [m_coal, m_ash]), None, 0.008))

    # 4. Stacked poplar firewood logs on left
    bm_wd = bmesh.new()
    for row, cnt in [(0, 4), (1, 3), (2, 2)]:
        for i in range(cnt):
            lx = -1.78 - (i - (cnt - 1) * 0.5) * 0.135
            lz = 0.065 + row * 0.102
            HD.add_gnarled_log(bm_wd, (lx, -0.48, lz), (lx + rng.uniform(-0.02, 0.02), 0.48, lz),
                               0.056, 0.048, segs=12, rings=5, bend=0.018, mat_idx=0, seed=i + row * 5)
    comps.append((PL.bmesh_to_obj("FirewoodStack", bm_wd, [m_wood]), None, 0.008))

    # 5. 3 Smooth 48-seg hand-thrown terracotta pottery jars cleanly outside stone foundation ring (ZERO clipping!)
    bm_pot = bmesh.new()
    for jx, jy, sc in [(1.88, -0.58, 1.0), (2.16, -0.22, 0.86), (1.88, 0.24, 0.94)]:
        prof_j = [
            (0.005, 0.0), (0.095 * sc, 0.0), (0.165 * sc, 0.21 * sc), (0.145 * sc, 0.36 * sc),
            (0.064 * sc, 0.46 * sc), (0.084 * sc, 0.52 * sc), (0.072 * sc, 0.525 * sc),
            (0.052 * sc, 0.45 * sc), (0.115 * sc, 0.22 * sc), (0.070 * sc, 0.04 * sc), (0.005, 0.04 * sc)
        ]
        HD.add_lathe(bm_pot, jx, jy, prof_j, segs=40, mat_idx=0, disp=0.003, seed=jx * 10)
    comps.append((PL.bmesh_to_obj("PotteryJars", bm_pot, [m_terra]), None, 0.006))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 2.58), 1.45, 0.50, segs=12, mat_idx=0)
    return comps, bm_col


def build_kiln_brick_clamp(name):
    rng = random.Random(810)
    m_mud = PL.mat_mud_kiln("HP_ClampMud", "Bamiyan_ClayPlaster", (0.85, 0.72, 0.56),
                            soot_centers=((-0.60, -1.15, 0.55, 0.65), (0.60, -1.15, 0.55, 0.65)), scale=1.2)
    m_brick_a = PL.mat_pbr_tex("HP_FiredBrick", "Cave_Sandstone", (0.84, 0.56, 0.36), 0.90, 0.0, 2.2, 1.15, from_cave=True)
    m_brick_b = PL.mat_pbr_tex("HP_RawMudbrick", "Bamiyan_ClayPlaster", (0.84, 0.73, 0.58), 0.94, 0.0, 2.4, 1.1)
    m_coal = PL.mat_ash_charcoal("HP_ClampCoal", dark=True)

    comps = []

    # 1. Battered mudbrick clamp walls -> Voxel-Remeshed & sculpted!
    bm_w = bmesh.new()
    HD.add_hd_box(bm_w, 0.0, 1.15, 0.92, 3.25, 0.45, 1.85, 0, rot=(0.08, 0, 0), cuts=4, bevel=0.04)
    HD.add_hd_box(bm_w, -1.45, 0.0, 0.92, 0.45, 2.50, 1.85, 0, rot=(0, 0.08, 0), cuts=4, bevel=0.04)
    HD.add_hd_box(bm_w, 1.45, 0.0, 0.92, 0.45, 2.50, 1.85, 0, rot=(0, -0.08, 0), cuts=4, bevel=0.04)
    for px, w in [(-1.20, 0.56), (0.0, 0.66), (1.20, 0.56)]:
        HD.add_hd_box(bm_w, px, -1.15, 0.90, w, 0.44, 1.80, 0, rot=(-0.06, 0, 0), cuts=2, bevel=0.03)
    HD.add_hd_box(bm_w, 0.0, -1.12, 1.38, 2.92, 0.44, 0.85, 0, rot=(-0.06, 0, 0), cuts=3, bevel=0.03)
    ob_w = PL.make_voxel_from_bmesh("ClampWalls", bm_w, voxel=0.036, disp_macro=0.040, disp_micro=0.011, seed=811, mat=m_mud)
    comps.append((ob_w, 3800, 0.045))

    # 2. Twin soot-blackened recessed firebox tunnels + granular 3D charcoal chunks
    bm_fb = bmesh.new()
    for fx in (-0.60, 0.60):
        HD.add_hd_box(bm_fb, fx, -0.96, 0.38, 0.46, 0.42, 0.72, 0, cuts=2, bevel=0.04, disp=0.015, seed=816 + fx)
        for k in range(18):
            HD.add_rock(bm_fb, fx + rng.uniform(-0.24, 0.24), -1.35 + rng.uniform(-0.35, 0.25), rng.uniform(0.014, 0.042),
                        rng.uniform(0.03, 0.07), rng.uniform(0.025, 0.06), rng.uniform(0.015, 0.03),
                        0, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)), detail=2, angular=0.45, seed=k + fx * 10)
    comps.append((PL.bmesh_to_obj("Fireboxes", bm_fb, [m_coal]), None, 0.008))

    # 3. Interior stepped courses of clay bricks being fired + neat exterior stack
    bm_br = bmesh.new()
    for layer in range(5):
        z = 0.25 + layer * 0.28
        for ix in range(-3, 4):
            for iy in range(-2, 3):
                if layer == 4 and (abs(ix) > 2 or abs(iy) > 1):
                    continue
                HD.add_hd_box(bm_br, ix * 0.34 + rng.uniform(-0.02, 0.02), iy * 0.38 + rng.uniform(-0.02, 0.02), z,
                              0.28, 0.32, 0.22, 0 if layer % 2 == 0 else 1,
                              rot=(0, 0, rng.uniform(-0.05, 0.05)), cuts=1, bevel=0.014, disp=0.010, seed=layer * 20 + ix * 3 + iy)
    for row in range(3):
        for bx in range(3):
            HD.add_hd_box(bm_br, 2.05 + bx * 0.26, -0.45 + (row % 2) * 0.04, 0.07 + row * 0.135,
                          0.23, 0.38, 0.12, 1, cuts=1, bevel=0.012, disp=0.007, seed=row * 10 + bx)
    comps.append((PL.bmesh_to_obj("BrickCourses", bm_br, [m_brick_a, m_brick_b]), None, 0.008))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0, 0, 0.92, 3.35, 2.60, 1.85, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_kiln_lime_dome(name):
    rng = random.Random(820)
    m_lime_mud = PL.mat_mud_kiln("HP_LimeKilnMud", "Bamiyan_WhitePlaster", (0.94, 0.90, 0.82),
                                 soot_centers=((0.0, -1.35, 0.35, 0.60),), scale=1.3)
    m_stone = PL.mat_pbr_tex("HP_LimeStoneRing", "Cave_Sandstone", (0.86, 0.78, 0.66), 0.93, 0.0, 1.8, 1.3, from_cave=True)
    m_white = PL.mat_pbr_tex("HP_RawLimestone", "Bamiyan_WhitePlaster", (0.96, 0.95, 0.91), 0.92, 0.0, 2.8, 1.2)
    m_coal = PL.mat_ash_charcoal("HP_LimeCoal", dark=True)
    m_sack = PL.mat_pbr_tex("HP_LimeSack", "Bamiyan_Burlap", (0.88, 0.84, 0.74), 0.94, 0.0, 4.0, 1.35)
    m_rope = PL.mat_pbr_tex("HP_SackRope", "Bamiyan_ReedThatch", (0.70, 0.58, 0.38), 0.92, 0.0, 5.0)

    comps = []

    # 1. Tapered conical lime kiln dome + earth insulation skirt -> Voxel-Remeshed & sculpted!
    bm_cone = bmesh.new()
    segs = 36
    prof = [
        (1.62, 0.00, 0.92, 0.00),
        (1.42, 0.45, 0.88, 0.45),
        (1.24, 0.95, 0.78, 0.95),
        (1.02, 1.52, 0.64, 1.52),
        (0.76, 2.02, 0.48, 2.02),
        (0.56, 2.38, 0.36, 2.36),
    ]
    out_r, in_r = [], []
    for r_o, z_o, r_i, z_i in prof:
        ro_row, ri_row = [], []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ro_row.append(bm_cone.verts.new((r_o * math.cos(a), r_o * math.sin(a), z_o)))
            ri_row.append(bm_cone.verts.new((r_i * math.cos(a), r_i * math.sin(a), z_i)))
        out_r.append(ro_row)
        in_r.append(ri_row)
    for zi in range(len(prof) - 1):
        for k in range(segs):
            k2 = (k + 1) % segs
            bm_cone.faces.new((out_r[zi][k2], out_r[zi + 1][k2], out_r[zi + 1][k], out_r[zi][k]))
            bm_cone.faces.new((in_r[zi][k], in_r[zi + 1][k], in_r[zi + 1][k2], in_r[zi][k2]))
    for k in range(segs):
        k2 = (k + 1) % segs
        bm_cone.faces.new((in_r[-1][k], out_r[-1][k], out_r[-1][k2], in_r[-1][k2]))
        bm_cone.faces.new((out_r[0][k], in_r[0][k], in_r[0][k2], out_r[0][k2]))
    ob_cone = PL.make_voxel_from_bmesh("LimeCone", bm_cone, voxel=0.032, disp_macro=0.045, disp_micro=0.012, seed=821, mat=m_lime_mud)
    comps.append((ob_cone, 3600, 0.045))

    # 2. Dry-stone retaining ring + stoke tunnel arch
    bm_st = bmesh.new()
    for k in range(24):
        a = 2.0 * math.pi * k / 24.0
        if abs(a + math.pi * 0.5) < 0.42:
            continue
        rr = 1.44 + rng.uniform(-0.06, 0.06)
        HD.add_rock(bm_st, rr * math.cos(a), rr * math.sin(a), 0.24 + rng.uniform(-0.04, 0.08),
                    0.26, 0.22, 0.20, 0, rot=(0, 0, a), detail=3, angular=0.38, seed=k * 3.1)
    for sx in (-0.38, 0.38):
        HD.add_rock(bm_st, sx, -1.52, 0.18, 0.20, 0.30, 0.24, 0, detail=3, angular=0.38, seed=823 + sx)
    HD.add_rock(bm_st, 0.0, -1.52, 0.48, 0.52, 0.30, 0.18, 0, detail=3, angular=0.35, seed=824)
    comps.append((PL.bmesh_to_obj("StoneRetainer", bm_st, [m_stone]), 1800, 0.025))

    # 3. Stoke firebox + granular charcoal chunks
    bm_fb = bmesh.new()
    HD.add_hd_box(bm_fb, 0.0, -1.32, 0.22, 0.44, 0.48, 0.36, 0, cuts=1, bevel=0.02, disp=0.01, seed=825)
    for k in range(22):
        HD.add_rock(bm_fb, rng.uniform(-0.32, 0.32), -1.68 + rng.uniform(-0.28, 0.22), rng.uniform(0.012, 0.036),
                    rng.uniform(0.03, 0.07), rng.uniform(0.025, 0.06), rng.uniform(0.014, 0.03),
                    0, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)), detail=2, angular=0.45, seed=k * 4.1)
    comps.append((PL.bmesh_to_obj("StokeCharcoal", bm_fb, [m_coal]), None, 0.008))

    # 4. Grounded pile of raw white limestone boulders on right (clean non-overlapping cluster!) + 2 burlap lime sacks on left
    bm_lm = bmesh.new()
    lm_pts = [
        (1.88, -0.45, 0.08), (2.18, -0.52, 0.08), (2.14, -0.20, 0.08),
        (1.84, -0.14, 0.08), (1.66, -0.34, 0.08), (2.00, -0.74, 0.08),
        (1.96, -0.34, 0.22), (2.06, -0.42, 0.21),
    ]
    for k, (lx, ly, lz) in enumerate(lm_pts):
        HD.add_rock(bm_lm, lx, ly, lz, 0.16, 0.14, 0.10, 0,
                    rot=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, 3.14)),
                    detail=3, angular=0.38, flat_z=0.55, seed=830 + k)
    comps.append((PL.bmesh_to_obj("LimestonePile", bm_lm, [m_white]), 900, 0.02))

    bm_sk = bmesh.new()
    for sx, sy in [(-1.62, -0.55), (-1.82, -0.18)]:
        HD.add_burlap_sack_hd(bm_sk, sx, sy, 0.11, 0.28, 0.18, 0.13, 0, 1, rot=(0.0, 0, sx), seed=sx * 10)
    comps.append((PL.bmesh_to_obj("LimeSacks", bm_sk, [m_sack, m_rope]), None, 0.008))

    bm_col = bmesh.new()
    HD.add_cyl(bm_col, (0, 0, 0), (0, 0, 2.38), 1.65, 0.72, segs=12, mat_idx=0)
    return comps, bm_col


ITEMS = [
    ("Bamiyan_Kiln_Pottery_Beehive", build_kiln_pottery_beehive),
    ("Bamiyan_Kiln_Lime_Dome", build_kiln_lime_dome),
]

for name, fn in ITEMS:
    HD.clear_scene()
    comps, bm_col = fn(name)
    PL.bake_and_export_photogram(
        name, comps, bm_col, res=2048,
        prefab_dir=PREFABS_PROPS, prefab_rel="Prefabs/Props/Bamiyan",
        explode_step=9.0, samples=12
    )

PL.render_photogram_grid([n for n, _ in ITEMS], RENDER_OUT, cols=3, tile_w=720, tile_h=540, samples=32)
print("ALL_PHOTOGRAM_KILNS_DONE")
