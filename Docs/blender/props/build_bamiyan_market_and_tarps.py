"""Builds 8 high-detail Afghan roadside tarp sunshades & bazaar market stalls
(Assets/Props/Bamiyan + Prefabs/Props/Bamiyan/Market):
  Sunshades / Tarps:
    1. Bamiyan_Tarp_Roadside_Blue
    2. Bamiyan_Tarp_Patchwork_Awning
    3. Bamiyan_Tarp_Wall_LeanTo
    4. Bamiyan_Tarp_Cart_Canopy
  Market Stalls:
    5. Bamiyan_Market_Produce_Stall
    6. Bamiyan_Market_Hardware_Kettle_Stall
    7. Bamiyan_Market_Rug_And_Cloth_Stall
    8. Bamiyan_Market_Chai_Roadside_Kiosk

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_market_and_tarps.py
"""
import os, sys, math, random
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD

ADDON = HD.ADDON
ASSETS_DIR = HD.ASSETS_DIR
PREFABS_MARKET = os.path.join(HD.PREFABS_PROPS, "Market")


def add_sagging_tarp(bm, p00, p10, p11, p01, segs_u=16, segs_v=14, sag=0.14, ripple=0.025, mat_idx=0, seed=0.0):
    """Builds a catenary-sagging, wind-rippled tarp/awning between 4 3D corner points."""
    c00, c10, c11, c01 = Vector(p00), Vector(p10), Vector(p11), Vector(p01)
    grid = []
    for i in range(segs_u + 1):
        u = i / segs_u
        row = []
        for j in range(segs_v + 1):
            v = j / segs_v
            p = c00.lerp(c10, u).lerp(c01.lerp(c11, u), v)
            # Gravity sag strongest in center, 0 at corners/edges
            edge_w = math.sin(u * math.pi) * math.sin(v * math.pi)
            p.z -= sag * edge_w
            p.z += ripple * math.sin(u * 9.0 + v * 4.0 + seed) * (0.3 + 0.7 * edge_w)
            row.append(bm.verts.new(p))
        grid.append(row)
    for i in range(segs_u):
        for j in range(segs_v):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])).material_index = mat_idx


def add_guy_rope_and_stake(bm, p_top, p_ground, rope_mat, wood_mat, seed=0.0):
    HD.add_cyl(bm, p_top, p_ground, 0.008, 0.008, segs=6, mat_idx=rope_mat)
    pg = Vector(p_ground)
    HD.add_gnarled_log(bm, pg + Vector((0, 0, -0.06)), pg + Vector((0.04, 0.02, 0.18)), 0.020, 0.014, segs=6, rings=3, bend=0.01, mat_idx=wood_mat, seed=seed)


def add_open_produce_sack(bm, cx, cy, cz, r, h, sack_mat, fill_mat, rot_z=0.0, seed=0.0):
    """Open folded-rim burlap sack filled with produce/spices/grain."""
    prof = [(0.01, 0.0), (r * 0.88, 0.0), (r * 1.06, h * 0.45), (r * 0.96, h * 0.85),
            (r * 1.08, h * 0.92), (r * 0.94, h * 1.0), (r * 0.86, h * 0.75), (0.01, h * 0.72)]
    HD.add_lathe(bm, cx, cy, prof, segs=18, mat_idx=sack_mat, disp=0.016, seed=seed)
    for v in bm.verts[-18 * len(prof):]:
        v.co.z += cz
    HD.add_hd_mound(bm, cx, cy, r * 0.86, r * 0.86, h * 0.28, fill_mat, seed=seed + 3.1, z_base=cz + h * 0.78)


# ---------------------------------------------------------------------------------------------------------------------
# 4 Roadside Tarp Sunshades

def tarp_roadside_blue(name):
    rng = random.Random(601)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_blue = HD.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")
    m_card = HD.get_mat_idx(me, "Bamiyan_Cardboard")
    m_rub = HD.get_mat_idx(me, "Bamiyan_Rubber")

    # 4 crooked poplar posts anchored in stone/tire bases
    posts = [(-1.55, -1.10, 2.05), (1.55, -1.10, 2.08), (-1.55, 1.10, 2.38), (1.55, 1.10, 2.42)]
    for i, (px, py, ph) in enumerate(posts):
        HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.052, 0.036, segs=10, rings=7, bend=0.03, mat_idx=m_wood, seed=i * 2.1)
        HD.add_cyl(bm_col, (px, py, 0.0), (px, py, ph), 0.05, 0.04, segs=6, mat_idx=0)
        if i < 2:
            HD.add_hd_tire(bm_vis, px, py, 0.08, 0.24, 0.075, rot=(0.04, 0.04, i), mat_idx=m_rub)
        for k in range(3):
            HD.add_rock(bm_vis, px + rng.uniform(-0.14, 0.14), py + rng.uniform(-0.14, 0.14), 0.06, 0.12, 0.10, 0.07, m_sand, detail=1, seed=i * 10 + k)
    # Ridge/eave poles + cross-poles
    HD.add_gnarled_log(bm_vis, (-1.75, -1.10, 2.04), (1.75, -1.10, 2.06), 0.038, 0.032, segs=8, rings=6, bend=0.02, mat_idx=m_wood, seed=11)
    HD.add_gnarled_log(bm_vis, (-1.75, 1.10, 2.36), (1.75, 1.10, 2.40), 0.038, 0.032, segs=8, rings=6, bend=0.02, mat_idx=m_wood, seed=12)
    HD.add_gnarled_log(bm_vis, (-1.55, -1.20, 2.05), (-1.55, 1.20, 2.38), 0.032, 0.028, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=13)
    HD.add_gnarled_log(bm_vis, (1.55, -1.20, 2.08), (1.55, 1.20, 2.42), 0.032, 0.028, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=14)

    # Sagging royal-blue plastic tarp roof + hanging burlap side curtain + guy ropes
    add_sagging_tarp(bm_vis, (-1.65, -1.15, 2.08), (1.65, -1.15, 2.10), (1.65, 1.15, 2.44), (-1.65, 1.15, 2.40),
                     segs_u=18, segs_v=14, sag=0.16, ripple=0.03, mat_idx=m_blue, seed=601)
    # Hanging side dust curtain on right side
    add_sagging_tarp(bm_vis, (1.58, -1.08, 2.06), (1.58, 1.08, 2.40), (1.68, 1.08, 0.45), (1.68, -1.08, 0.42),
                     segs_u=10, segs_v=10, sag=0.08, ripple=0.04, mat_idx=m_card, seed=602)
    add_guy_rope_and_stake(bm_vis, (-1.55, -1.10, 2.02), (-2.25, -1.75, 0.0), m_card, m_wood, seed=1)
    add_guy_rope_and_stake(bm_vis, (1.55, -1.10, 2.04), (2.25, -1.75, 0.0), m_card, m_wood, seed=2)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.24, 3.3, 2.3, 0.12, 0, rot=(-0.14, 0, 0), cuts=0, bevel=0)
    return bm_vis, bm_col, me


def tarp_patchwork_awning(name):
    rng = random.Random(602)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_white = HD.get_mat_idx(me, "Bamiyan_Whitewash")
    m_green = HD.get_mat_idx(me, "Bamiyan_Cloth_Green")
    m_blue = HD.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_rug = HD.get_mat_idx(me, "Bamiyan_Rug")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")

    posts = [(-1.80, -1.0, 2.18), (0.0, -1.05, 2.25), (1.80, -1.0, 2.15),
             (-1.80, 1.05, 2.28), (0.0, 1.10, 2.35), (1.80, 1.05, 2.24)]
    for i, (px, py, ph) in enumerate(posts):
        HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.048, 0.032, segs=8, rings=6, bend=0.035, mat_idx=m_wood, seed=i * 3.1)
        HD.add_cyl(bm_col, (px, py, 0.0), (px, py, ph), 0.05, 0.04, segs=6, mat_idx=0)
        for k in range(3):
            HD.add_rock(bm_vis, px + rng.uniform(-0.12, 0.12), py + rng.uniform(-0.12, 0.12), 0.05, 0.10, 0.09, 0.06, m_sand, detail=1, seed=i * 7 + k)
    for py, pz in [(-1.02, 2.18), (1.07, 2.28)]:
        HD.add_gnarled_log(bm_vis, (-1.95, py, pz), (1.95, py, pz - 0.03), 0.036, 0.030, segs=8, rings=7, bend=0.02, mat_idx=m_wood, seed=py * 10)

    # 3 overlapping mismatched tarps: cream canvas + forest green + blue patch
    add_sagging_tarp(bm_vis, (-1.88, -1.08, 2.20), (0.15, -1.08, 2.26), (0.15, 1.12, 2.36), (-1.88, 1.12, 2.30),
                     segs_u=14, segs_v=12, sag=0.14, ripple=0.025, mat_idx=m_white, seed=11)
    add_sagging_tarp(bm_vis, (-0.15, -1.06, 2.27), (1.88, -1.06, 2.17), (1.88, 1.10, 2.26), (-0.15, 1.10, 2.37),
                     segs_u=14, segs_v=12, sag=0.15, ripple=0.030, mat_idx=m_green, seed=22)
    add_sagging_tarp(bm_vis, (-0.45, -0.60, 2.28), (0.45, -0.60, 2.28), (0.45, 0.65, 2.34), (-0.45, 0.65, 2.34),
                     segs_u=8, segs_v=8, sag=0.11, ripple=0.02, mat_idx=m_blue, seed=33)
    # Worn kilim rug on ground underneath + water jerrycan
    HD.add_hd_box(bm_vis, -0.2, 0.0, 0.02, 1.85, 1.25, 0.025, m_rug, rot=(0, 0, 0.08), cuts=4, bevel=0.008, disp=0.010, seed=603)
    HD.add_hd_box(bm_vis, 1.15, 0.25, 0.21, 0.17, 0.30, 0.40, m_blue, rot=(0, 0, -0.4), cuts=2, bevel=0.02, disp=0.006, seed=604)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.26, 3.8, 2.2, 0.14, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def tarp_wall_leanto(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_green = HD.get_mat_idx(me, "Bamiyan_Cloth_Green")
    m_red = HD.get_mat_idx(me, "Bamiyan_Cloth_Crimson")
    m_card = HD.get_mat_idx(me, "Bamiyan_Cardboard")

    # 2 front poles + angled rafters braced against a wall at y = +0.95 (z=2.55)
    for px in (-1.45, 1.45):
        HD.add_gnarled_log(bm_vis, (px, -0.95, -0.05), (px, -0.95, 1.95), 0.05, 0.036, segs=10, rings=6, bend=0.025, mat_idx=m_wood, seed=px)
        HD.add_cyl(bm_col, (px, -0.95, 0.0), (px, -0.95, 1.95), 0.05, 0.04, segs=6, mat_idx=0)
    HD.add_gnarled_log(bm_vis, (-1.65, -0.95, 1.93), (1.65, -0.95, 1.95), 0.038, 0.034, segs=8, rings=6, bend=0.015, mat_idx=m_wood, seed=21)
    HD.add_gnarled_log(bm_vis, (-1.65, 0.95, 2.52), (1.65, 0.95, 2.54), 0.042, 0.038, segs=8, rings=6, bend=0.01, mat_idx=m_wood, seed=22)
    for rx in (-1.42, -0.48, 0.48, 1.42):
        HD.add_gnarled_log(bm_vis, (rx, -1.02, 1.94), (rx, 0.98, 2.53), 0.032, 0.026, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=rx * 5)

    # Sloped green tarp + hanging crimson/canvas front valance flap + simple wooden bench
    add_sagging_tarp(bm_vis, (-1.58, -1.02, 1.96), (1.58, -1.02, 1.98), (1.58, 0.98, 2.56), (-1.58, 0.98, 2.54),
                     segs_u=16, segs_v=12, sag=0.14, ripple=0.025, mat_idx=m_green, seed=605)
    add_sagging_tarp(bm_vis, (-1.52, -1.02, 1.95), (1.52, -1.02, 1.97), (1.52, -1.06, 1.50), (-1.52, -1.06, 1.48),
                     segs_u=14, segs_v=5, sag=0.04, ripple=0.03, mat_idx=m_red, seed=606)
    HD.add_hd_box(bm_vis, 0.0, 0.25, 0.44, 1.95, 0.48, 0.05, m_wood, cuts=2, bevel=0.008, disp=0.004, seed=607)
    for lx in (-0.82, 0.82):
        HD.add_gnarled_log(bm_vis, (lx, 0.25, 0.0), (lx, 0.25, 0.43), 0.04, 0.035, segs=8, rings=3, bend=0.01, mat_idx=m_wood, seed=lx)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.25, 3.2, 2.0, 0.12, 0, rot=(-0.29, 0, 0), cuts=0, bevel=0)
    return bm_vis, bm_col, me


def tarp_cart_canopy(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_rust = HD.get_mat_idx(me, "Bamiyan_Rust")
    m_blue = HD.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_card = HD.get_mat_idx(me, "Bamiyan_Cardboard")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")

    # 2-wheel vendor handcart (karachi) + overhead pole canopy + blue tarp + produce crates
    HD.add_open_tray(bm_vis, 0.0, 0.0, 0.56, 1.55, 0.98, 0.22, 0.032, m_wood, flare=0.02, seed=610)
    for sy in (-0.38, 0.38):
        HD.add_gnarled_log(bm_vis, (-0.75, sy, 0.48), (-1.45, sy, 0.52), 0.030, 0.024, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=sy)
    HD.add_gnarled_log(bm_vis, (-0.52, -0.35, 0.44), (-0.52, -0.35, 0.0), 0.028, 0.022, segs=8, rings=3, bend=0.01, mat_idx=m_wood, seed=611)
    HD.add_gnarled_log(bm_vis, (-0.52, 0.35, 0.44), (-0.52, 0.35, 0.0), 0.028, 0.022, segs=8, rings=3, bend=0.01, mat_idx=m_wood, seed=612)
    for wy in (-0.56, 0.56):
        HD.add_hd_tire(bm_vis, 0.15, wy, 0.34, 0.34, 0.04, rot=(1.57, 0.0, 0.0), mat_idx=m_rust)
        for k in range(8):
            a = k * math.pi / 4.0
            HD.add_cyl(bm_vis, (0.15, wy, 0.34), (0.15 + 0.32 * math.cos(a), wy, 0.34 + 0.32 * math.sin(a)), 0.016, 0.014, 6, m_wood)
    # 4 corner canopy poles rising from cart + stretched blue tarp
    for cx in (-0.70, 0.70):
        for cy in (-0.44, 0.44):
            HD.add_gnarled_log(bm_vis, (cx, cy, 0.56), (cx, cy, 2.02), 0.026, 0.020, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=cx + cy)
    add_sagging_tarp(bm_vis, (-0.85, -0.58, 2.04), (0.85, -0.58, 2.04), (0.85, 0.58, 2.06), (-0.85, 0.58, 2.06),
                     segs_u=12, segs_v=10, sag=0.10, ripple=0.02, mat_idx=m_blue, seed=615)
    HD.add_open_tray(bm_vis, -0.25, 0.0, 0.68, 0.52, 0.62, 0.22, 0.018, m_card, seed=616)
    HD.add_hd_mound(bm_vis, -0.25, 0.0, 0.22, 0.26, 0.14, m_mud, seed=617, z_base=0.68)
    add_open_produce_sack(bm_vis, 0.38, -0.18, 0.60, 0.18, 0.32, m_card, m_mud, seed=618)
    HD.add_hd_box(bm_col, -0.2, 0.0, 1.0, 2.1, 1.25, 2.05, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


# ---------------------------------------------------------------------------------------------------------------------
# 4 Afghan Bazaar Market Stalls

def market_produce_stall(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_blue = HD.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_white = HD.get_mat_idx(me, "Bamiyan_Whitewash")
    m_card = HD.get_mat_idx(me, "Bamiyan_Cardboard")
    m_straw = HD.get_mat_idx(me, "Bamiyan_Straw")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_red = HD.get_mat_idx(me, "Bamiyan_Cloth_Crimson")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")

    # 4-post stall frame + blue/white layered tarp awning
    for i, (px, py, ph) in enumerate([(-1.35, -0.85, 2.05), (1.35, -0.85, 2.05), (-1.35, 0.85, 2.38), (1.35, 0.85, 2.38)]):
        HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.052, 0.036, segs=10, rings=6, bend=0.025, mat_idx=m_wood, seed=i)
    HD.add_gnarled_log(bm_vis, (-1.50, -0.85, 2.04), (1.50, -0.85, 2.04), 0.038, 0.034, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=11)
    HD.add_gnarled_log(bm_vis, (-1.50, 0.85, 2.36), (1.50, 0.85, 2.36), 0.038, 0.034, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=12)
    add_sagging_tarp(bm_vis, (-1.48, -0.95, 2.06), (1.48, -0.95, 2.06), (1.48, 0.92, 2.40), (-1.48, 0.92, 2.40),
                     segs_u=16, segs_v=12, sag=0.14, ripple=0.025, mat_idx=m_blue, seed=620)
    add_sagging_tarp(bm_vis, (-1.42, -0.96, 2.05), (1.42, -0.96, 2.05), (1.42, -1.00, 1.65), (-1.42, -1.00, 1.65),
                     segs_u=12, segs_v=5, sag=0.04, ripple=0.02, mat_idx=m_white, seed=621)

    # Angled wooden display counter + 3 produce crates + 4 open spice/pulse sacks + woven baskets + hanging scale
    HD.add_hd_box(bm_vis, 0.0, -0.15, 0.72, 2.50, 0.85, 0.05, m_wood, rot=(0.14, 0, 0), cuts=2, bevel=0.008, disp=0.004, seed=622)
    for lx in (-1.10, 1.10):
        for ly in (-0.48, 0.18):
            HD.add_gnarled_log(bm_vis, (lx, ly, 0.0), (lx, ly, 0.70), 0.038, 0.032, segs=8, rings=3, bend=0.01, mat_idx=m_wood, seed=lx + ly)
    for cx, fill in [(-0.78, m_red), (0.0, m_straw), (0.78, m_mud)]:
        HD.add_open_tray(bm_vis, cx, -0.16, 0.82, 0.62, 0.56, 0.16, 0.020, m_wood, rot=(0.14, 0, 0), flare=0.02, seed=cx * 10)
        HD.add_hd_mound(bm_vis, cx, -0.16, 0.25, 0.22, 0.12, fill, seed=cx * 20, z_base=0.84)
    for sx, fill in [(-0.95, m_red), (-0.45, m_straw), (0.45, m_mud), (0.95, m_white)]:
        add_open_produce_sack(bm_vis, sx, -0.78, 0.0, 0.20, 0.42, m_card, fill, seed=sx * 30)
    # Hanging balance scale from front beam
    HD.add_cyl(bm_vis, (0.85, -0.85, 2.04), (0.85, -0.85, 1.48), 0.006, 0.006, 6, m_metal)
    HD.add_cyl(bm_vis, (0.68, -0.85, 1.48), (1.02, -0.85, 1.48), 0.010, 0.010, 6, m_metal)
    for px in (0.68, 1.02):
        HD.add_cyl(bm_vis, (px, -0.85, 1.48), (px, -0.85, 1.24), 0.004, 0.004, 6, m_metal)
        HD.add_cyl(bm_vis, (px, -0.85, 1.22), (px, -0.85, 1.24), 0.11, 0.12, 12, m_metal)
    HD.add_hd_box(bm_col, 0.0, -0.15, 0.45, 2.65, 1.65, 0.92, 0, cuts=0, bevel=0)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.22, 3.0, 1.9, 0.14, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def market_hardware_kettle_stall(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_green = HD.get_mat_idx(me, "Bamiyan_Cloth_Green")
    m_card = HD.get_mat_idx(me, "Bamiyan_Cardboard")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")
    m_blue = HD.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_rust = HD.get_mat_idx(me, "Bamiyan_Rust")

    for i, (px, py, ph) in enumerate([(-1.35, -0.85, 2.05), (1.35, -0.85, 2.05), (-1.35, 0.85, 2.38), (1.35, 0.85, 2.38)]):
        HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.052, 0.036, segs=10, rings=6, bend=0.025, mat_idx=m_wood, seed=i + 20)
    HD.add_gnarled_log(bm_vis, (-1.50, -0.85, 2.04), (1.50, -0.85, 2.04), 0.038, 0.034, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=21)
    HD.add_gnarled_log(bm_vis, (-1.50, 0.85, 2.36), (1.50, 0.85, 2.36), 0.038, 0.034, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=22)
    add_sagging_tarp(bm_vis, (-1.48, -0.95, 2.06), (1.48, -0.95, 2.06), (1.48, 0.92, 2.40), (-1.48, 0.92, 2.40),
                     segs_u=16, segs_v=12, sag=0.15, ripple=0.025, mat_idx=m_green, seed=630)
    add_sagging_tarp(bm_vis, (-1.42, -0.80, 2.08), (-1.42, 0.80, 2.36), (-1.48, 0.80, 0.45), (-1.48, -0.80, 0.42),
                     segs_u=10, segs_v=10, sag=0.06, ripple=0.03, mat_idx=m_card, seed=631)

    # Wooden counter + hanging metal kettles, plastic buckets & tin cans
    HD.add_hd_box(bm_vis, 0.0, 0.0, 0.76, 2.48, 0.80, 0.05, m_wood, cuts=2, bevel=0.008, disp=0.004, seed=632)
    for lx in (-1.10, 1.10):
        for ly in (-0.32, 0.32):
            HD.add_gnarled_log(bm_vis, (lx, ly, 0.0), (lx, ly, 0.74), 0.038, 0.032, segs=8, rings=3, bend=0.01, mat_idx=m_wood, seed=lx + ly)
    # 3 hanging aluminum/brass kettles from front beam
    for kx in (-0.85, -0.25, 0.35):
        HD.add_cyl(bm_vis, (kx, -0.85, 2.04), (kx, -0.85, 1.72), 0.005, 0.005, 6, m_metal)
        HD.add_lathe(bm_vis, kx, -0.85, [(0.01, 1.48), (0.09, 1.48), (0.12, 1.56), (0.09, 1.66), (0.05, 1.70), (0.01, 1.72)], segs=14, mat_idx=m_metal)
    # Plastic buckets & jerrycan on counter + ground
    for bx, bz, mat in [(-0.65, 0.79, m_blue), (-0.30, 0.79, m_rust), (0.75, 0.0, m_blue)]:
        HD.add_lathe(bm_vis, bx, 0.0 if bz > 0 else -0.65, [(0.01, bz), (0.11, bz), (0.14, bz + 0.28), (0.13, bz + 0.28), (0.10, bz + 0.02), (0.01, bz + 0.02)], segs=16, mat_idx=mat)
    for tx in (0.15, 0.32, 0.48, 0.64):
        HD.add_tin_can(bm_vis, tx, -0.10, 0.86, r=0.05, h=0.14, mat_idx=m_metal, seed=tx * 10)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.45, 2.65, 1.45, 0.92, 0, cuts=0, bevel=0)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.22, 3.0, 1.9, 0.14, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def market_rug_cloth_stall(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_white = HD.get_mat_idx(me, "Bamiyan_Whitewash")
    m_rug = HD.get_mat_idx(me, "Bamiyan_Rug")
    m_red = HD.get_mat_idx(me, "Bamiyan_Cloth_Crimson")
    m_green = HD.get_mat_idx(me, "Bamiyan_Cloth_Green")

    for i, (px, py, ph) in enumerate([(-1.45, -0.90, 2.15), (1.45, -0.90, 2.15), (-1.45, 0.90, 2.45), (1.45, 0.90, 2.45)]):
        HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.054, 0.038, segs=10, rings=6, bend=0.025, mat_idx=m_wood, seed=i + 40)
    HD.add_gnarled_log(bm_vis, (-1.60, -0.90, 2.14), (1.60, -0.90, 2.14), 0.038, 0.034, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=41)
    HD.add_gnarled_log(bm_vis, (-1.60, 0.90, 2.43), (1.60, 0.90, 2.43), 0.038, 0.034, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=42)
    add_sagging_tarp(bm_vis, (-1.58, -0.98, 2.16), (1.58, -0.98, 2.16), (1.58, 0.95, 2.47), (-1.58, 0.95, 2.47),
                     segs_u=16, segs_v=12, sag=0.14, ripple=0.025, mat_idx=m_white, seed=640)

    # Draped display rugs on both side rails + hanging colorful cloth bolts + stacked rolled carpets on takht
    add_sagging_tarp(bm_vis, (-1.46, -0.85, 2.12), (-1.46, 0.85, 2.38), (-1.54, 0.85, 0.55), (-1.54, -0.85, 0.52),
                     segs_u=12, segs_v=12, sag=0.08, ripple=0.03, mat_idx=m_rug, seed=641)
    add_sagging_tarp(bm_vis, (1.46, -0.85, 2.12), (1.46, 0.85, 2.38), (1.54, 0.85, 0.65), (1.54, -0.85, 0.62),
                     segs_u=12, segs_v=12, sag=0.08, ripple=0.03, mat_idx=m_red, seed=642)
    for bx, mat in [(-0.85, m_red), (-0.35, m_green), (0.15, m_rug)]:
        HD.add_cloth_ribbon(bm_vis, (bx, -0.90, 2.12), 0.36, 1.15, segs_u=4, segs_v=8, wind=(0.04, -0.06), mat_idx=mat, seed=bx * 10)
    # Low wooden platform + 5 stacked rolled carpets
    HD.add_hd_box(bm_vis, 0.0, 0.05, 0.32, 2.25, 1.35, 0.06, m_wood, cuts=2, bevel=0.008, disp=0.004, seed=643)
    for rz, ry, mat in [(0.45, -0.25, m_rug), (0.45, 0.05, m_red), (0.45, 0.35, m_rug), (0.64, -0.10, m_green), (0.64, 0.20, m_rug)]:
        HD.add_gnarled_log(bm_vis, (-0.75, ry, rz), (0.75, ry, rz), 0.11, 0.11, segs=12, rings=6, bend=0.01, mat_idx=mat, seed=rz * 10 + ry)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.45, 2.9, 1.8, 0.90, 0, cuts=0, bevel=0)
    HD.add_hd_box(bm_col, 0.0, 0.0, 2.30, 3.2, 2.0, 0.14, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def market_chai_kiosk(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_blue = HD.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_rust = HD.get_mat_idx(me, "Bamiyan_Rust")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")
    m_rug = HD.get_mat_idx(me, "Bamiyan_Rug")

    # Compact mudbrick/wood roadside chai counter + corrugated roof + blue tarp front overhang
    HD.add_hd_box(bm_vis, 0.0, 0.72, 0.55, 2.25, 0.26, 1.10, m_mud, cuts=3, bevel=0.03, disp=0.022, seed=650)
    HD.add_hd_box(bm_vis, -1.00, 0.0, 0.55, 0.26, 1.50, 1.10, m_mud, cuts=3, bevel=0.03, disp=0.022, seed=651)
    HD.add_hd_box(bm_vis, 0.0, -0.58, 0.46, 1.95, 0.48, 0.92, m_wood, cuts=2, bevel=0.015, disp=0.008, seed=652)
    for i, (px, py, ph) in enumerate([(-1.05, -0.78, 2.05), (1.05, -0.78, 2.05), (-1.05, 0.72, 2.28), (1.05, 0.72, 2.28)]):
        HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.048, 0.034, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=i + 50)
    HD.add_hd_box(bm_vis, 0.0, 0.0, 2.18, 2.35, 1.70, 0.04, m_rust, rot=(-0.12, 0, 0), cuts=4, bevel=0.008, disp=0.018, seed=653)
    add_sagging_tarp(bm_vis, (-1.18, -0.82, 2.04), (1.18, -0.82, 2.04), (1.18, -1.48, 1.82), (-1.18, -1.48, 1.82),
                     segs_u=12, segs_v=6, sag=0.08, ripple=0.02, mat_idx=m_blue, seed=654)
    # Tall samovar + tray + cups + blue jerrycan + low wooden bench with rug
    HD.add_lathe(bm_vis, -0.45, -0.56, [
        (0.01, 0.92), (0.09, 0.92), (0.05, 1.00), (0.12, 1.10), (0.13, 1.24),
        (0.07, 1.34), (0.09, 1.38), (0.04, 1.40), (0.035, 1.56), (0.01, 1.56)
    ], segs=18, mat_idx=m_metal)
    HD.add_cyl(bm_vis, (0.15, -0.58, 0.92), (0.15, -0.58, 0.94), 0.16, 0.18, segs=16, mat_idx=m_metal)
    for cx in (0.08, 0.22):
        HD.add_lathe(bm_vis, cx, -0.58, [(0.01, 0.94), (0.03, 0.94), (0.045, 1.00), (0.04, 1.00), (0.025, 0.95)], segs=12, mat_idx=m_mud)
    HD.add_hd_box(bm_vis, 0.72, -0.58, 1.12, 0.17, 0.30, 0.40, m_blue, rot=(0, 0, 0.2), cuts=2, bevel=0.02, disp=0.006, seed=655)
    # Grounded wooden bench with 4 legs + woven rug top (NOT floating!)
    HD.add_hd_box(bm_vis, 0.0, -1.35, 0.36, 1.58, 0.48, 0.045, m_wood, cuts=2, bevel=0.008, disp=0.004, seed=657)
    HD.add_hd_box(bm_vis, 0.0, -1.35, 0.395, 1.48, 0.42, 0.025, m_rug, cuts=3, bevel=0.006, disp=0.006, seed=656)
    for lx in (-0.68, 0.68):
        for ly in (-1.52, -1.18):
            HD.add_gnarled_log(bm_vis, (lx, ly, -0.04), (lx, ly, 0.35), 0.036, 0.030, segs=8, rings=3, bend=0.01, mat_idx=m_wood, seed=lx + ly)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.50, 2.30, 1.65, 1.05, 0, cuts=0, bevel=0)
    HD.add_hd_box(bm_col, 0.0, -0.2, 2.12, 2.45, 2.35, 0.15, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


ITEMS = [
    ("Bamiyan_Tarp_Roadside_Blue", tarp_roadside_blue, 0),
    ("Bamiyan_Tarp_Patchwork_Awning", tarp_patchwork_awning, 0),
    ("Bamiyan_Tarp_Wall_LeanTo", tarp_wall_leanto, 0),
    ("Bamiyan_Tarp_Cart_Canopy", tarp_cart_canopy, 1024),
    ("Bamiyan_Market_Produce_Stall", market_produce_stall, 2048),
    ("Bamiyan_Market_Hardware_Kettle_Stall", market_hardware_kettle_stall, 2048),
    ("Bamiyan_Market_Rug_And_Cloth_Stall", market_rug_cloth_stall, 0),
    ("Bamiyan_Market_Chai_Roadside_Kiosk", market_chai_kiosk, 2048),
]

HD.ensure_hd_materials()
os.makedirs(PREFABS_MARKET, exist_ok=True)

for name, fn, bake_res in ITEMS:
    HD.clear_scene()
    bm_vis, bm_col, me_vis = fn(name)
    bmesh.ops.triangulate(bm_vis, faces=bm_vis.faces[:])
    bmesh.ops.recalc_face_normals(bm_vis, faces=bm_vis.faces[:])
    for e in bm_vis.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < math.radians(42.0)
    bm_vis.to_mesh(me_vis)
    bm_vis.free()
    for p in me_vis.polygons:
        p.use_smooth = True
    HD.assign_box_uv(me_vis, scale=0.55)

    ob_vis = bpy.data.objects.new(name + "_LOD0", me_vis)
    bpy.context.scene.collection.objects.link(ob_vis)

    if bake_res > 0:
        HD.bake_prop_pbr(ob_vis, name, res=bake_res)

    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new("stone"))
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    fbx_path = os.path.join(ASSETS_DIR, name + ".fbx")
    ob_vis.select_set(True)
    ob_col.select_set(True)
    bpy.context.view_layer.objects.active = ob_vis
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True, object_types={"MESH"},
        mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=False, path_mode="AUTO"
    )

    et_path = os.path.join(PREFABS_MARKET, name + ".et")
    et = f"""GenericEntity {{
 ID "{HD.guid(name + '.id')}"
 components {{
  MeshObject "{{{HD.guid(name + '.mesh')}}}" {{
   Object "Assets/Props/Bamiyan/{name}.xob"
  }}
  RigidBody "{{{HD.guid(name + '.body')}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
"""
    with open(et_path, "w", newline="\n", encoding="utf-8") as f:
        f.write(et)
    if not os.path.exists(et_path + ".meta"):
        with open(et_path + ".meta", "w", newline="\n", encoding="utf-8") as f:
            f.write(HD.meta_text(HD.guid(name + ".et"), "Prefabs/Props/Bamiyan/Market/%s.et" % name, "EntityTemplateResourceClass"))

    print(f"BUILT MARKET {name}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")

print("ALL_MARKET_TARPS_DONE")
