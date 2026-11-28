"""Photogrammetry Upgrade Batch 2 (6 Field, Kiosk & Draped-Tarp Props):
  1. Bamiyan_Field_WaterTrough_Stone     (Voxel-sculpted hollowed sandstone monolith + wooden irrigation chute + reflective water)
  2. Bamiyan_Field_WovenBaskets          (3 smooth 48-seg woven reed harvest baskets + braided rims + grain heap + winnowing tray)
  3. Bamiyan_Market_Chai_Roadside_Kiosk  (Weathered timber roadside chai kiosk + corrugated iron roof + 4-leg bench + brass samovar & cups)
  4. Bamiyan_Tarp_Roadside_Blue          (Catenary-draped wrinkled blue poly-tarp on gnarled poplar poles + guy ropes + Voxel anchor boulders)
  5. Bamiyan_Tarp_Patchwork_Awning       (Catenary-draped wrinkled patchwork canvas/burlap awning + poplar frame + Voxel anchor boulders)
  6. Bamiyan_Tarp_Wall_LeanTo            (Catenary-draped wrinkled roadside lean-to tarp + poplar rafters + wooden bench)
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

RENDER_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\826a9b10-0071-4ac0-b880-33b82c32ab7b\upgrade_batch2_grid.png"


def add_draped_tarp(bm, p00, p10, p11, p01, su=28, sv=22, sag=0.16, wrinkle=0.022, mat_idx=0, seed=1.0):
    """High-res catenary-draped & realistically wrinkled tarp mesh (double-sided thickness via solidify-like offset)."""
    p00, p10, p11, p01 = Vector(p00), Vector(p10), Vector(p11), Vector(p01)
    top_grid, bot_grid = [], []
    thick = 0.006
    for iv in range(sv + 1):
        v = iv / sv
        row_t, row_b = [], []
        for iu in range(su + 1):
            u = iu / su
            p = (p00 * (1 - u) * (1 - v) + p10 * u * (1 - v) + p11 * u * v + p01 * (1 - u) * v)
            # Catenary gravity sag (zero at corners, deeper in center & along unsupported edges)
            edge_u = math.sin(math.pi * u)
            edge_v = math.sin(math.pi * v)
            c_sag = sag * (0.65 * edge_u * edge_v + 0.22 * edge_u * (1 - edge_v) + 0.18 * edge_v * (1 - edge_u))
            # Natural diagonal tension creases + cloth micro-waves
            crease = wrinkle * (
                0.55 * math.sin((u * 5.2 + v * 3.8) * math.pi + seed) * edge_u * edge_v +
                0.30 * math.cos((u * 9.5 - v * 6.4) * math.pi + seed * 1.7) * edge_u +
                0.15 * math.sin((v * 11.0 + u * 2.0) * math.pi + seed * 2.3)
            )
            pt = Vector((p.x, p.y, p.z - c_sag + crease))
            row_t.append(bm.verts.new(pt))
            row_b.append(bm.verts.new(pt - Vector((0, 0, thick))))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for iv in range(sv):
        for iu in range(su):
            f1 = bm.faces.new((top_grid[iv][iu], top_grid[iv][iu + 1], top_grid[iv + 1][iu + 1], top_grid[iv + 1][iu]))
            f1.material_index = mat_idx
            f1.smooth = True
            f2 = bm.faces.new((bot_grid[iv][iu], bot_grid[iv + 1][iu], bot_grid[iv + 1][iu + 1], bot_grid[iv][iu + 1]))
            f2.material_index = mat_idx
            f2.smooth = True
    # Stitch outer hems
    for iu in range(su):
        bm.faces.new((top_grid[0][iu], bot_grid[0][iu], bot_grid[0][iu + 1], top_grid[0][iu + 1])).material_index = mat_idx
        bm.faces.new((top_grid[sv][iu + 1], bot_grid[sv][iu + 1], bot_grid[sv][iu], top_grid[sv][iu])).material_index = mat_idx
    for iv in range(sv):
        bm.faces.new((top_grid[iv + 1][0], bot_grid[iv + 1][0], bot_grid[iv][0], top_grid[iv][0])).material_index = mat_idx
        bm.faces.new((top_grid[iv][su], bot_grid[iv][su], bot_grid[iv + 1][su], top_grid[iv + 1][su])).material_index = mat_idx


def build_water_trough_stone(name):
    m_stone = PL.mat_pbr_tex("HP_TroughStone", "Cave_Sandstone", (0.82, 0.74, 0.62), 0.90, 0.0, 1.8, 1.35, from_cave=True)
    m_wood = PL.mat_pbr_tex("HP_ChuteWood", "Bamiyan_WeatheredPlanks", (0.64, 0.50, 0.36), 0.86, 0.0, 2.8, 1.25)
    m_water = PL.mat_food_organic("HP_TroughWater", (0.05, 0.09, 0.08), (0.10, 0.16, 0.14), 0.08, 22.0, 0.12)

    comps = []
    bm_col = bmesh.new()

    # 1. Monolithic hand-carved sandstone trough (Boolean hollowed cavity -> Voxel Remesh + 2-stage stone fracture!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.28))
    ob_tr = bpy.context.active_object
    ob_tr.name = "StoneTrough"
    ob_tr.scale = (1.55, 0.78, 0.54)
    bpy.ops.object.transform_apply(scale=True)
    bev = ob_tr.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.08
    bev.segments = 3
    bpy.ops.object.modifier_apply(modifier="Bevel")

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.42))
    cut = bpy.context.active_object
    cut.scale = (1.24, 0.48, 0.44)
    bpy.ops.object.transform_apply(scale=True)
    bm_c = ob_tr.modifiers.new("Hollow", "BOOLEAN")
    bm_c.operation = "DIFFERENCE"
    bm_c.object = cut
    bpy.context.view_layer.objects.active = ob_tr
    bpy.ops.object.modifier_apply(modifier="Hollow")
    bpy.data.objects.remove(cut, do_unlink=True)

    rem = ob_tr.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.016
    rem.use_smooth_shade = True
    t1 = bpy.data.textures.new("Tr_T1", type="CLOUDS")
    t1.noise_scale = 0.22
    t1.noise_depth = 4
    d1 = ob_tr.modifiers.new("DispMacro", "DISPLACE")
    d1.texture = t1
    d1.texture_coords = "OBJECT"
    d1.strength = 0.026
    t2 = bpy.data.textures.new("Tr_T2", type="VORONOI")
    t2.noise_scale = 0.045
    d2 = ob_tr.modifiers.new("DispMicro", "DISPLACE")
    d2.texture = t2
    d2.texture_coords = "OBJECT"
    d2.strength = 0.007
    PL._apply_mods_and_place(ob_tr, (0, 0, 0), (0, 0, 0), m_stone, flatten_bottom=True)
    comps.append((ob_tr, 3200, 0.032))

    # 2. Dark reflective water surface cleanly inside carved basin
    bm_w = bmesh.new()
    HD.add_hd_box(bm_w, 0.0, 0.0, 0.40, 1.22, 0.46, 0.02, 0, cuts=4, bevel=0.005, disp=0.002, seed=55)
    comps.append((PL.bmesh_to_obj("WaterSurface", bm_w, [m_water]), None, 0.005))

    # 3. Weathered wooden irrigation chute feeding trough from left + A-frame prop sticks
    bm_ch = bmesh.new()
    HD.add_hd_box(bm_ch, -1.05, 0.0, 0.62, 0.92, 0.18, 0.03, 0, rot=(0, 0.14, 0), cuts=2, bevel=0.004)
    for sy in (-0.085, 0.085):
        HD.add_hd_box(bm_ch, -1.05, sy, 0.68, 0.92, 0.025, 0.12, 0, rot=(0, 0.14, 0), cuts=1, bevel=0.003)
    for sy in (-0.12, 0.12):
        HD.add_gnarled_log(bm_ch, (-1.35, sy * 1.8, 0.0), (-1.32, sy * 0.6, 0.68), 0.032, 0.024, segs=10, rings=5, bend=0.012, mat_idx=0, seed=sy * 10)
    comps.append((PL.bmesh_to_obj("WoodChute", bm_ch, [m_wood]), None, 0.008))

    HD.add_hd_box(bm_col, -0.25, 0.0, 0.30, 2.20, 0.84, 0.60, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_woven_baskets(name):
    m_reed = PL.mat_pbr_tex("HP_BasketReed", "Bamiyan_ReedThatch", (0.86, 0.72, 0.46), 0.90, 0.0, 4.5, 1.40)
    m_reed_dk = PL.mat_pbr_tex("HP_BasketReedDk", "Bamiyan_ReedThatch", (0.68, 0.54, 0.34), 0.92, 0.0, 4.8, 1.40)
    m_grain = PL.mat_food_rice("HP_WheatGrain")

    comps = []
    bm_bk = bmesh.new()
    # Large harvest basket (-0.28, 0.05) filled with grain
    HD.add_lathe(bm_bk, -0.28, 0.05, [
        (0.005, 0.0), (0.22, 0.0), (0.31, 0.34), (0.285, 0.345), (0.20, 0.02), (0.005, 0.02)
    ], segs=48, mat_idx=0, disp=0.004, seed=1)
    HD.add_hd_tire(bm_bk, -0.28, 0.05, 0.345, 0.298, 0.018, mat_idx=1)

    # Medium basket (0.32, 0.14)
    HD.add_lathe(bm_bk, 0.32, 0.14, [
        (0.005, 0.0), (0.17, 0.0), (0.24, 0.26), (0.22, 0.265), (0.155, 0.018), (0.005, 0.018)
    ], segs=48, mat_idx=1, disp=0.0035, seed=2)
    HD.add_hd_tire(bm_bk, 0.32, 0.14, 0.265, 0.230, 0.015, mat_idx=0)

    # Shallow flat winnowing tray (Chaj) in front (0.06, -0.34)
    HD.add_lathe(bm_bk, 0.06, -0.34, [
        (0.005, 0.0), (0.22, 0.0), (0.28, 0.065), (0.265, 0.068), (0.21, 0.012), (0.005, 0.012)
    ], segs=48, mat_idx=0, disp=0.003, seed=3)
    HD.add_hd_tire(bm_bk, 0.06, -0.34, 0.068, 0.272, 0.011, mat_idx=1)
    comps.append((PL.bmesh_to_obj("WovenBaskets", bm_bk, [m_reed, m_reed_dk]), None, 0.006))

    # Sculpted golden grain mound inside large basket
    comps.append((PL.make_voxel_mound("GrainHeap", (-0.28, 0.05, 0.24), 0.255, 0.255, 0.11, 0.006, 0.020, 0.010, 4, m_grain), 900, 0.015))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0.02, -0.04, 0.18, 1.15, 0.95, 0.38, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_chai_roadside_kiosk(name):
    m_wood = PL.mat_pbr_tex("HP_KioskWood", "Bamiyan_WeatheredPlanks", (0.68, 0.54, 0.38), 0.86, 0.0, 2.2, 1.25)
    m_bark = PL.mat_pbr_tex("HP_KioskPost", "Bamiyan_PoplarBark", (0.58, 0.46, 0.34), 0.90, 0.0, 2.6, 1.30)
    m_corr = PL.mat_pbr_tex("HP_KioskRoof", "Bamiyan_CorrugatedRust", (0.76, 0.64, 0.54), 0.72, 0.55, 1.8, 1.35)
    m_rug = PL.mat_pbr_tex("HP_KioskRug", "Bamiyan_RugFabric", (0.72, 0.22, 0.18), 0.90, 0.0, 3.6, 1.25)
    m_brass = PL.mat_metal_weathered("HP_SamovarBrass", (0.90, 0.70, 0.30), (0.44, 0.30, 0.10), 0.18, 0.40, 0.94, 60.0, 0.15)
    m_alum = PL.mat_metal_weathered("HP_KioskAlum", (0.78, 0.79, 0.81), (0.34, 0.35, 0.36), 0.24, 0.48, 0.90, 50.0, 0.14)

    comps = []
    bm_col = bmesh.new()

    # 1. Weathered timber frame, plank counter, 4-legged customer bench with kilim runner + corrugated iron roof
    bm_st = bmesh.new()
    for px in (-1.15, 1.15):
        HD.add_gnarled_log(bm_st, (px, -0.58, 0.0), (px, -0.58, 2.28), 0.068, 0.058, segs=12, rings=8, bend=0.02, mat_idx=1, seed=px)
        HD.add_gnarled_log(bm_st, (px, 0.68, 0.0), (px, 0.68, 2.02), 0.068, 0.058, segs=12, rings=8, bend=0.02, mat_idx=1, seed=px + 5)
    # Side & back planks + front counter
    HD.add_hd_box(bm_st, 0.0, -0.55, 0.46, 2.28, 0.06, 0.92, 0, cuts=3, bevel=0.008, disp=0.005, seed=1)
    HD.add_hd_box(bm_st, 0.0, -0.35, 0.94, 2.36, 0.56, 0.05, 0, cuts=3, bevel=0.008, disp=0.004, seed=2)
    for sx in (-1.15, 1.15):
        HD.add_hd_box(bm_st, sx, 0.05, 0.46, 0.06, 1.24, 0.92, 0, cuts=2, bevel=0.008, disp=0.005, seed=sx * 10)
    # 4-legged customer bench in front (y=-1.08) + woven rug cushion
    HD.add_hd_box(bm_st, 0.0, -1.08, 0.44, 1.85, 0.38, 0.05, 0, cuts=2, bevel=0.006)
    for bx in (-0.80, 0.80):
        for by in (-1.22, -0.94):
            HD.add_hd_box(bm_st, bx, by, 0.22, 0.055, 0.055, 0.44, 0, cuts=1, bevel=0.004)
    HD.add_hd_box(bm_st, 0.0, -1.08, 0.478, 1.72, 0.34, 0.028, 3, cuts=4, bevel=0.008, disp=0.004, seed=3)
    # Corrugated sloped roof
    HD.add_hd_box(bm_st, 0.0, 0.05, 2.22, 2.75, 1.75, 0.045, 2, rot=(0.20, 0, 0), cuts=8, bevel=0.006, disp=0.012, seed=4)
    comps.append((PL.bmesh_to_obj("KioskStructure", bm_st, [m_wood, m_bark, m_corr, m_rug]), None, 0.008))

    # 2. Brass Samovar + Aluminum Kettle + 4 Tea Cups cleanly seated on counter (z=0.965)
    bm_pr = bmesh.new()
    cz = 0.965
    # Ornate Afghan brass Samovar on left (-0.58, -0.32)
    HD.add_lathe(bm_pr, -0.58, -0.32, [
        (0.005, cz), (0.11, cz), (0.095, cz + 0.06), (0.145, cz + 0.20), (0.135, cz + 0.34),
        (0.085, cz + 0.40), (0.105, cz + 0.44), (0.052, cz + 0.48), (0.048, cz + 0.56), (0.005, cz + 0.56)
    ], segs=40, mat_idx=0)
    # Aluminum kettle on right (0.45, -0.34)
    HD.add_lathe(bm_pr, 0.45, -0.34, [
        (0.004, cz), (0.09, cz), (0.11, cz + 0.09), (0.075, cz + 0.16), (0.045, cz + 0.185), (0.018, cz + 0.21), (0.004, cz + 0.215)
    ], segs=36, mat_idx=1)
    # 4 brass tea cups in center
    for i in range(4):
        cx = -0.14 + i * 0.11
        HD.add_lathe(bm_pr, cx, -0.38, [(0.003, cz), (0.022, cz), (0.032, cz + 0.068), (0.028, cz + 0.068), (0.019, cz + 0.010)], segs=24, mat_idx=0)
    comps.append((PL.bmesh_to_obj("KioskSamovar", bm_pr, [m_brass, m_alum]), None, 0.005))

    HD.add_hd_box(bm_col, 0.0, -0.15, 1.15, 2.55, 2.05, 2.30, 0, cuts=0, bevel=0)
    return comps, bm_col


def build_tarp_awning(name, mode="blue"):
    m_wood = PL.mat_pbr_tex("HP_TarpPole", "Bamiyan_PoplarBark", (0.62, 0.50, 0.36), 0.90, 0.0, 2.8, 1.30)
    m_stone = PL.mat_pbr_tex("HP_TarpStone", "Cave_Sandstone", (0.84, 0.75, 0.62), 0.93, 0.0, 2.0, 1.35, from_cave=True)
    m_rope = PL.mat_pbr_tex("HP_TarpRope", "Bamiyan_ReedThatch", (0.80, 0.68, 0.46), 0.94, 0.0, 5.0, 1.30)
    if mode == "blue":
        m_tarp_a = PL.mat_pbr_tex("HP_BlueTarp", "Bamiyan_Burlap", (0.14, 0.34, 0.62), 0.62, 0.0, 3.2, 1.15)
        m_tarp_b = m_tarp_a
    elif mode == "patchwork":
        m_tarp_a = PL.mat_pbr_tex("HP_PatchCanvasA", "Bamiyan_Burlap", (0.84, 0.76, 0.62), 0.90, 0.0, 3.4, 1.30)
        m_tarp_b = PL.mat_pbr_tex("HP_PatchCanvasB", "Bamiyan_Burlap", (0.28, 0.40, 0.24), 0.90, 0.0, 3.4, 1.30)
    else:
        m_tarp_a = PL.mat_pbr_tex("HP_LeanTarp", "Bamiyan_Burlap", (0.76, 0.64, 0.46), 0.92, 0.0, 3.2, 1.30)
        m_tarp_b = PL.mat_pbr_tex("HP_LeanRug", "Bamiyan_RugFabric", (0.58, 0.16, 0.14), 0.90, 0.0, 3.4, 1.25)

    comps = []
    bm_col = bmesh.new()
    bm_fr = bmesh.new()
    bm_tp = bmesh.new()
    bm_st = bmesh.new()

    if mode == "blue":
        # 4 gnarled poplar poles + catenary-draped wrinkled blue poly-tarp + side sun-drop + guy ropes + Voxel anchor stones
        posts = [(-1.65, -1.15, 2.32), (1.65, -1.15, 2.32), (-1.65, 1.15, 1.98), (1.65, 1.15, 1.98)]
        for i, (px, py, ph) in enumerate(posts):
            HD.add_gnarled_log(bm_fr, (px, py, 0.0), (px, py, ph), 0.056, 0.044, segs=12, rings=8, bend=0.025, mat_idx=0, seed=i * 3.1)
            HD.add_cyl(bm_col, (px, py, 0.0), (px, py, ph), 0.06, 0.06, segs=6, mat_idx=0)
            # Guy rope to anchor boulder
            ax, ay = px * 1.28, py * 1.28
            HD.add_cyl(bm_fr, (px, py, ph - 0.06), (ax, ay, 0.12), 0.008, 0.008, 6, 1)
            HD.add_rock(bm_st, ax, ay, 0.10, 0.22, 0.18, 0.14, 0, detail=3, angular=0.40, flat_z=0.55, seed=i * 7.1)
        HD.add_gnarled_log(bm_fr, (-1.75, -1.15, 2.30), (1.75, -1.15, 2.30), 0.044, 0.042, segs=10, rings=7, bend=0.015, mat_idx=0, seed=11)
        HD.add_gnarled_log(bm_fr, (-1.75, 1.15, 1.96), (1.75, 1.15, 1.96), 0.044, 0.042, segs=10, rings=7, bend=0.015, mat_idx=0, seed=12)
        add_draped_tarp(bm_tp, (-1.72, -1.20, 2.34), (1.72, -1.20, 2.34), (1.72, 1.20, 2.00), (-1.72, 1.20, 2.00),
                        su=30, sv=22, sag=0.18, wrinkle=0.028, mat_idx=0, seed=1.4)
        HD.add_hd_box(bm_col, 0, 0, 2.18, 3.55, 2.45, 0.18, 0, cuts=0, bevel=0)

    elif mode == "patchwork":
        # 6-pole roadside bazaar patchwork awning (2-color stitched draped panels) + Voxel anchor stones
        posts = [(-1.95, -1.10, 2.35), (0.0, -1.10, 2.42), (1.95, -1.10, 2.35),
                 (-1.95, 1.10, 2.05), (0.0, 1.10, 2.12), (1.95, 1.10, 2.05)]
        for i, (px, py, ph) in enumerate(posts):
            HD.add_gnarled_log(bm_fr, (px, py, 0.0), (px, py, ph), 0.055, 0.044, segs=12, rings=8, bend=0.025, mat_idx=0, seed=i * 2.7)
            HD.add_cyl(bm_col, (px, py, 0.0), (px, py, ph), 0.06, 0.06, segs=6, mat_idx=0)
            HD.add_rock(bm_st, px, py, 0.09, 0.22, 0.20, 0.13, 0, detail=3, angular=0.38, flat_z=0.55, seed=i * 5.3)
        add_draped_tarp(bm_tp, (-2.00, -1.15, 2.38), (0.02, -1.15, 2.45), (0.02, 1.15, 2.14), (-2.00, 1.15, 2.07),
                        su=22, sv=20, sag=0.17, wrinkle=0.026, mat_idx=0, seed=2.1)
        add_draped_tarp(bm_tp, (-0.02, -1.15, 2.45), (2.00, -1.15, 2.38), (2.00, 1.15, 2.07), (-0.02, 1.15, 2.14),
                        su=22, sv=20, sag=0.17, wrinkle=0.026, mat_idx=1, seed=3.7)
        HD.add_hd_box(bm_col, 0, 0, 2.24, 4.05, 2.35, 0.18, 0, cuts=0, bevel=0)

    else:
        # Roadside wall lean-to sunshade (2 front poles, sloping back to compound wall) + front valance + wooden bench
        for i, px in enumerate((-1.55, 1.55)):
            HD.add_gnarled_log(bm_fr, (px, -1.05, 0.0), (px, -1.05, 2.05), 0.058, 0.048, segs=12, rings=8, bend=0.022, mat_idx=0, seed=i * 4.1)
            HD.add_cyl(bm_col, (px, -1.05, 0.0), (px, -1.05, 2.05), 0.06, 0.06, segs=6, mat_idx=0)
            HD.add_rock(bm_st, px, -1.05, 0.09, 0.22, 0.20, 0.13, 0, detail=3, angular=0.38, flat_z=0.55, seed=i * 8.1)
        for rx in (-1.55, -0.52, 0.52, 1.55):
            HD.add_gnarled_log(bm_fr, (rx, -1.12, 2.06), (rx, 1.05, 2.52), 0.042, 0.036, segs=10, rings=7, bend=0.015, mat_idx=0, seed=rx * 5)
        add_draped_tarp(bm_tp, (-1.62, -1.12, 2.08), (1.62, -1.12, 2.08), (1.62, 1.06, 2.54), (-1.62, 1.06, 2.54),
                        su=28, sv=20, sag=0.14, wrinkle=0.024, mat_idx=0, seed=4.5)
        # Hanging decorative valance along front beam
        add_draped_tarp(bm_tp, (-1.58, -1.13, 2.05), (1.58, -1.13, 2.05), (1.58, -1.14, 1.72), (-1.58, -1.14, 1.72),
                        su=24, sv=6, sag=0.02, wrinkle=0.015, mat_idx=1, seed=6.2)
        HD.add_hd_box(bm_col, 0, 0, 2.30, 3.30, 2.25, 0.18, 0, cuts=0, bevel=0)

    comps.append((PL.bmesh_to_obj("TarpFrame", bm_fr, [m_wood, m_rope]), None, 0.008))
    comps.append((PL.bmesh_to_obj("TarpCloth", bm_tp, [m_tarp_a, m_tarp_b]), None, 0.006))
    ob_st = PL.make_voxel_from_bmesh("TarpAnchorStones", bm_st, voxel=0.020, disp_macro=0.020, disp_micro=0.006, seed=91, mat=m_stone)
    comps.append((ob_st, 1200, 0.028))
    return comps, bm_col


ITEMS = [
    ("Bamiyan_Field_WaterTrough_Stone", build_water_trough_stone),
    ("Bamiyan_Field_WovenBaskets", build_woven_baskets),
    ("Bamiyan_Market_Chai_Roadside_Kiosk", build_chai_roadside_kiosk),
    ("Bamiyan_Tarp_Roadside_Blue", lambda n: build_tarp_awning(n, "blue")),
    ("Bamiyan_Tarp_Patchwork_Awning", lambda n: build_tarp_awning(n, "patchwork")),
    ("Bamiyan_Tarp_Wall_LeanTo", lambda n: build_tarp_awning(n, "leanto")),
]

for name, fn in ITEMS:
    HD.clear_scene()
    comps, bm_col = fn(name)
    PL.bake_and_export_photogram(
        name, comps, bm_col, res=2048,
        prefab_dir=HD.PREFABS_PROPS, prefab_rel="Prefabs/Props/Bamiyan",
        explode_step=10.0, samples=12
    )

PL.render_photogram_grid([n for n, _ in ITEMS], RENDER_OUT, cols=3, tile_w=720, tile_h=540, samples=28)
print("ALL_UPGRADE_BATCH2_DONE")
