"""Builds 10 high-detail photorealistic Bamiyan agricultural / field props
(Assets/Props/Bamiyan + Prefabs/Props/Bamiyan/Fields):
  1. Bamiyan_Field_SluiceGate_Wood
  2. Bamiyan_Field_WoodenPlow
  3. Bamiyan_Field_Scarecrow
  4. Bamiyan_Field_HayBales_Small
  5. Bamiyan_Field_TerraceCorner
  6. Bamiyan_Field_Wheelbarrow_Wood
  7. Bamiyan_Field_ThreshingSledge
  8. Bamiyan_Field_WovenBaskets
  9. Bamiyan_Field_WaterTrough_Stone
 10. Bamiyan_Field_Tools_Rack

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_field_props.py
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
PREFABS_FIELDS = os.path.join(HD.PREFABS_PROPS, "Fields")


def field_sluice_gate(name):
    rng = random.Random(501)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")
    # Dry-stone channel cheeks built from stacked fractured boulders
    for sx in (-0.58, 0.58):
        for row in range(3):
            for ky in (-0.32, 0.0, 0.32):
                HD.add_rock(bm_vis, sx + rng.uniform(-0.04, 0.04), ky + rng.uniform(-0.04, 0.04), 0.08 + row * 0.21,
                            0.22, 0.21, 0.13, m_sand, rot=(rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(0, 3.14)),
                            detail=2, angular=0.38, flat_z=0.65, seed=row * 10 + ky * 7 + sx)
    HD.add_hd_mound(bm_vis, 0.0, 0.0, 0.65, 0.72, 0.12, m_mud, seed=503, z_base=-0.06)
    for px in (-0.34, 0.34):
        HD.add_gnarled_log(bm_vis, (px, 0.0, -0.05), (px, 0.0, 1.15), 0.048, 0.038, segs=10, rings=6, bend=0.015, mat_idx=m_wood, seed=px)
    HD.add_gnarled_log(bm_vis, (-0.44, 0.0, 1.10), (0.44, 0.0, 1.10), 0.042, 0.038, segs=10, rings=5, bend=0.01, mat_idx=m_wood, seed=505)
    # Planked sliding gate + iron strap + handle
    for pz in (0.16, 0.34, 0.52):
        HD.add_hd_box(bm_vis, 0.0, 0.0, pz, 0.66, 0.045, 0.17, m_wood, cuts=2, bevel=0.006, disp=0.004, seed=pz * 10)
    HD.add_hd_box(bm_vis, 0.0, 0.0, 0.78, 0.065, 0.038, 0.55, m_wood, cuts=1, bevel=0.005)
    HD.add_hd_box(bm_vis, 0.0, 0.03, 0.34, 0.62, 0.015, 0.04, m_metal, cuts=1, bevel=0.002)
    HD.add_hd_box(bm_col, -0.55, 0.0, 0.25, 0.44, 1.10, 0.72, 0, cuts=0, bevel=0)
    HD.add_hd_box(bm_col, 0.55, 0.0, 0.25, 0.44, 1.10, 0.72, 0, cuts=0, bevel=0)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.36, 0.68, 0.12, 0.65, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_wooden_plow(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")
    HD.add_gnarled_log(bm_vis, (-0.15, 0.0, 0.14), (1.75, 0.0, 0.58), 0.050, 0.035, segs=12, rings=8, bend=0.025, mat_idx=m_wood, seed=511)
    HD.add_hd_box(bm_vis, -0.10, 0.0, 0.08, 0.78, 0.12, 0.10, m_wood, cuts=2, bevel=0.015, disp=0.007, seed=512)
    HD.add_gnarled_log(bm_vis, (-0.42, 0.0, 0.10), (-0.78, 0.0, 0.92), 0.040, 0.030, segs=10, rings=6, bend=0.03, mat_idx=m_wood, seed=513)
    HD.add_gnarled_log(bm_vis, (-0.78, -0.15, 0.92), (-0.78, 0.15, 0.92), 0.024, 0.024, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=514)
    HD.add_gnarled_log(bm_vis, (0.28, 0.0, 0.10), (0.38, 0.0, 0.26), 0.03, 0.03, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=515)
    HD.add_cyl(bm_vis, (0.25, 0.0, 0.06), (0.54, 0.0, 0.03), 0.062, 0.008, 10, m_metal, disp=0.004, seed=516)
    HD.add_hd_box(bm_col, 0.45, 0.0, 0.35, 2.35, 0.35, 0.85, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_scarecrow(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_cloth = HD.get_mat_idx(me, "Bamiyan_Cloth_Crimson")
    m_straw = HD.get_mat_idx(me, "Bamiyan_Straw")
    m_rust = HD.get_mat_idx(me, "Bamiyan_Rust")
    HD.add_gnarled_log(bm_vis, (0.0, 0.0, -0.25), (0.06, 0.04, 1.92), 0.046, 0.032, segs=10, rings=8, bend=0.03, mat_idx=m_wood, seed=521)
    HD.add_gnarled_log(bm_vis, (-0.78, 0.02, 1.44), (0.82, -0.02, 1.48), 0.034, 0.026, segs=10, rings=6, bend=0.025, mat_idx=m_wood, seed=522)
    HD.add_burlap_sack_hd(bm_vis, 0.05, 0.03, 1.76, 0.16, 0.15, 0.19, m_straw, m_wood, rot=(0.1, 0.0, 1.57), seed=523)
    HD.add_lathe(bm_vis, 0.04, 0.02, [(0.28, 0.82), (0.21, 1.12), (0.25, 1.48), (0.14, 1.56)], segs=20, mat_idx=m_cloth, disp=0.028, seed=524)
    HD.add_cloth_ribbon(bm_vis, (-0.18, -0.08, 0.90), 0.36, 0.25, segs_u=5, segs_v=5, wind=(0.04, -0.08), mat_idx=m_cloth, seed=525)
    HD.add_gnarled_log(bm_vis, (-0.72, 0.02, 1.44), (-0.18, 0.02, 1.45), 0.095, 0.115, segs=12, rings=6, bend=0.04, mat_idx=m_cloth, seed=526)
    HD.add_gnarled_log(bm_vis, (0.18, 0.0, 1.46), (0.74, -0.02, 1.47), 0.115, 0.095, segs=12, rings=6, bend=0.04, mat_idx=m_cloth, seed=527)
    HD.add_tin_can(bm_vis, -0.68, 0.02, 1.28, r=0.045, h=0.11, rot=(0.1, 0.1, 0.4), mat_idx=m_rust, seed=528)
    HD.add_tin_can(bm_vis, 0.70, -0.02, 1.30, r=0.042, h=0.10, rot=(-0.1, 0.1, 1.2), mat_idx=m_rust, seed=529)
    HD.add_cyl(bm_col, (0.0, 0.0, 0.0), (0.04, 0.02, 1.92), 0.25, 0.18, 8, 0)
    return bm_vis, bm_col, me


def field_hay_bales(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_straw = HD.get_mat_idx(me, "Bamiyan_Straw")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    HD.add_hd_mound(bm_vis, 0.0, 0.0, 1.15, 0.95, 0.10, m_mud, seed=530)
    for idx, (bx, by, bz, rz) in enumerate([(-0.35, -0.10, 0.20, 0.18), (0.38, 0.08, 0.20, -0.35), (0.0, 0.0, 0.54, 0.72)]):
        HD.add_hay_bundle_hd(bm_vis, bx, by, bz, 0.88, 0.50, 0.36, m_straw, m_wood, rot=(0, 0, rz), seed=531 + idx)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.36, 1.35, 1.05, 0.76, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_terrace_corner(name):
    rng = random.Random(540)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    # L-shaped corner of ~60 irregular fractured boulders + uneven terraced earth
    for row in range(4):
        z = -0.08 + row * 0.23
        x = -0.10 + (0.12 if row % 2 else 0.0)
        while x < 2.25:
            rx = rng.uniform(0.18, 0.30)
            HD.add_rock(bm_vis, x, -1.10 + rng.uniform(-0.04, 0.04), z + rng.uniform(-0.02, 0.02),
                        rx, 0.21, rng.uniform(0.11, 0.15), m_sand,
                        rot=(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(-0.2, 0.2)),
                        detail=2, angular=0.40, flat_z=0.68, seed=row * 30 + x * 10)
            x += rx * 1.65
        y = -0.95 + (0.12 if row % 2 else 0.0)
        while y < 1.25:
            ry = rng.uniform(0.18, 0.30)
            HD.add_rock(bm_vis, -0.10 + rng.uniform(-0.04, 0.04), y, z + rng.uniform(-0.02, 0.02),
                        0.21, ry, rng.uniform(0.11, 0.15), m_sand,
                        rot=(rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(-0.2, 0.2)),
                        detail=2, angular=0.40, flat_z=0.68, seed=100 + row * 30 + y * 10)
            y += ry * 1.65
    HD.add_hd_mound(bm_vis, 1.05, 0.05, 1.35, 1.35, 0.62, m_mud, seed=545, z_base=0.10)
    HD.add_hd_box(bm_col, 0.95, 0.0, 0.30, 2.45, 2.45, 1.05, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_wheelbarrow(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_rust = HD.get_mat_idx(me, "Bamiyan_Rust")
    for sy in (-0.28, 0.28):
        HD.add_gnarled_log(bm_vis, (-0.78, sy, 0.56), (0.65, sy * 0.62, 0.26), 0.032, 0.026, segs=10, rings=6, bend=0.015, mat_idx=m_wood, seed=sy * 10)
        HD.add_gnarled_log(bm_vis, (-0.32, sy, 0.44), (-0.36, sy, 0.0), 0.028, 0.022, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=sy * 20)
    # Open flared wooden hopper tray (hollow!)
    HD.add_open_tray(bm_vis, 0.05, 0.0, 0.48, 0.78, 0.52, 0.26, 0.030, m_wood, rot=(0, -0.18, 0), flare=0.08, seed=551)
    HD.add_hd_tire(bm_vis, 0.65, 0.0, 0.26, 0.24, 0.032, rot=(1.57, 0.0, 0.0), mat_idx=m_rust)
    HD.add_cyl(bm_vis, (0.65, -0.07, 0.26), (0.65, 0.07, 0.26), 0.055, 0.055, 10, m_wood)
    for k in range(8):
        a = k * math.pi / 4.0
        HD.add_cyl(bm_vis, (0.65, 0.0, 0.26), (0.65 + 0.23 * math.cos(a), 0.0, 0.26 + 0.23 * math.sin(a)), 0.015, 0.014, 6, m_wood)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.35, 1.65, 0.68, 0.70, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_threshing_sledge(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")
    for ix in (-0.36, -0.12, 0.12, 0.36):
        HD.add_hd_box(bm_vis, ix, 0.0, 0.04, 0.21, 1.45, 0.055, m_wood, cuts=2, bevel=0.01, disp=0.006, seed=ix * 10)
        HD.add_hd_box(bm_vis, ix, 0.72, 0.11, 0.21, 0.38, 0.055, m_wood, rot=(-0.44, 0, 0), cuts=1, bevel=0.01, disp=0.005, seed=ix * 20)
    for cy in (-0.45, 0.45):
        HD.add_hd_box(bm_vis, 0.0, cy, 0.09, 0.98, 0.10, 0.05, m_wood, cuts=1, bevel=0.008)
    HD.add_rock(bm_vis, 0.05, -0.10, 0.19, 0.22, 0.18, 0.13, m_sand, detail=2, angular=0.40, flat_z=0.7, seed=565)
    HD.add_rock(bm_vis, -0.18, 0.15, 0.15, 0.14, 0.12, 0.09, m_sand, detail=1, angular=0.40, seed=566)
    HD.add_hd_box(bm_col, 0.0, 0.1, 0.16, 1.02, 1.75, 0.34, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_woven_baskets(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_straw = HD.get_mat_idx(me, "Bamiyan_Straw")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    for bx, by, sc, fill in [(-0.28, -0.10, 1.0, True), (0.28, 0.15, 0.85, False)]:
        prof = [(0.01, 0.0), (0.22 * sc, 0.0), (0.30 * sc, 0.38 * sc), (0.27 * sc, 0.38 * sc), (0.20 * sc, 0.03), (0.01, 0.03)]
        HD.add_lathe(bm_vis, bx, by, prof, segs=24, mat_idx=m_straw, disp=0.010, seed=bx * 10)
        HD.add_hd_tire(bm_vis, bx, by, 0.38 * sc, 0.285 * sc, 0.018 * sc, mat_idx=m_straw)
        if fill:
            HD.add_hd_mound(bm_vis, bx, by, 0.25 * sc, 0.25 * sc, 0.14 * sc, m_mud, seed=571, z_base=0.30 * sc)
    HD.add_lathe(bm_vis, 0.12, -0.35, [(0.01, 0.0), (0.30, 0.01), (0.34, 0.06), (0.32, 0.06), (0.28, 0.025), (0.01, 0.025)], segs=22, mat_idx=m_straw, disp=0.005, seed=572)
    HD.add_hd_box(bm_col, 0.0, -0.05, 0.20, 1.05, 0.95, 0.42, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_water_trough(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    # Single sculpted hollowed sandstone boulder trough (NOT 5 boxes!)
    segs_x, segs_y = 28, 18
    res = bmesh.ops.create_icosphere(bm_vis, subdivisions=4, radius=1.0)
    verts = res["verts"]
    co = np.array([[v.co.x, v.co.y, v.co.z] for v in verts], dtype=np.float32)
    n = HD.WH.fbm(co[:, 0] * 2.5 + 58.1, co[:, 1] * 2.5, co[:, 2] * 2.5, octaves=3)
    for k, v in enumerate(verts):
        p = v.co
        # Stretch into monolithic boulder trough shape
        px = p.x * 0.92 * (1.0 + n[k] * 0.12)
        py = p.y * 0.46 * (1.0 + n[k] * 0.14)
        pz = (p.z * 0.25 + 0.24) * (1.0 + n[k] * 0.08)
        if pz < 0.0:
            pz *= 0.2
        # Smoothly carve hollow basin in top
        if pz > 0.22 and abs(px) < 0.70 and abs(py) < 0.28:
            depth = max(0.0, 1.0 - (px / 0.70) ** 2) * max(0.0, 1.0 - (py / 0.28) ** 2)
            pz = max(0.14, pz - 0.26 * depth)
        v.co = Vector((px, py, pz))
    for v in verts:
        for f in v.link_faces:
            f.material_index = m_sand
    # Dark damp water/moss surface inside the hollowed stone basin + supported wooden feed chute
    m_ash = HD.get_mat_idx(me, "Bamiyan_Ash")
    HD.add_hd_mound(bm_vis, 0.0, 0.0, 0.48, 0.18, 0.015, m_ash, seed=587, z_base=0.27)
    HD.add_open_tray(bm_vis, -1.16, 0.0, 0.45, 0.76, 0.18, 0.09, 0.022, m_wood, rot=(0, 0.14, 0), flare=0.0, seed=586)
    for sy in (-0.08, 0.08):
        HD.add_gnarled_log(bm_vis, (-1.44, sy, -0.02), (-1.40, sy, 0.46), 0.022, 0.018, segs=6, rings=4, bend=0.01, mat_idx=m_wood, seed=588 + sy)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.24, 1.80, 0.80, 0.48, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def field_tools_rack(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    HD.add_hd_mound(bm_vis, 0.0, 0.0, 0.65, 0.55, 0.16, m_mud, seed=590)
    for sx in (-0.42, 0.42):
        HD.add_gnarled_log(bm_vis, (sx, 0.22, -0.05), (sx, 0.0, 0.95), 0.034, 0.026, segs=8, rings=5, bend=0.02, mat_idx=m_wood, seed=sx)
    HD.add_gnarled_log(bm_vis, (-0.52, 0.0, 0.92), (0.52, 0.0, 0.92), 0.028, 0.024, segs=8, rings=5, bend=0.015, mat_idx=m_wood, seed=591)
    HD.add_gnarled_log(bm_vis, (-0.24, -0.22, 0.22), (-0.22, 0.05, 1.35), 0.022, 0.018, segs=8, rings=5, bend=0.01, mat_idx=m_wood, seed=592)
    HD.add_hd_box(bm_vis, -0.24, -0.24, 0.12, 0.22, 0.016, 0.26, m_metal, rot=(0.22, 0, 0), cuts=2, bevel=0.005, disp=0.004, seed=593)
    HD.add_gnarled_log(bm_vis, (0.02, -0.20, 0.18), (0.04, 0.05, 1.25), 0.022, 0.018, segs=8, rings=5, bend=0.01, mat_idx=m_wood, seed=594)
    HD.add_cyl(bm_vis, (0.02, -0.28, 0.14), (0.02, -0.22, 0.18), 0.10, 0.09, 12, m_metal)
    HD.add_gnarled_log(bm_vis, (0.28, -0.24, 0.24), (0.26, 0.05, 1.42), 0.020, 0.016, segs=8, rings=5, bend=0.01, mat_idx=m_wood, seed=595)
    for tx in (0.20, 0.28, 0.36):
        HD.add_cyl(bm_vis, (tx, -0.26, 0.04), (tx, -0.24, 0.24), 0.008, 0.006, 6, m_metal)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.50, 1.05, 0.55, 1.0, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


ITEMS = [
    ("Bamiyan_Field_SluiceGate_Wood", field_sluice_gate, 1024),
    ("Bamiyan_Field_WoodenPlow", field_wooden_plow, 1024),
    ("Bamiyan_Field_Scarecrow", field_scarecrow, 1024),
    ("Bamiyan_Field_HayBales_Small", field_hay_bales, 1024),
    ("Bamiyan_Field_TerraceCorner", field_terrace_corner, 0),
    ("Bamiyan_Field_Wheelbarrow_Wood", field_wheelbarrow, 1024),
    ("Bamiyan_Field_ThreshingSledge", field_threshing_sledge, 1024),
    ("Bamiyan_Field_WovenBaskets", field_woven_baskets, 1024),
    ("Bamiyan_Field_WaterTrough_Stone", field_water_trough, 2048),
    ("Bamiyan_Field_Tools_Rack", field_tools_rack, 1024),
]

HD.ensure_hd_materials()
os.makedirs(PREFABS_FIELDS, exist_ok=True)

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

    et_path = os.path.join(PREFABS_FIELDS, name + ".et")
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
            f.write(HD.meta_text(HD.guid(name + ".et"), "Prefabs/Props/Bamiyan/Fields/%s.et" % name, "EntityTemplateResourceClass"))

    print(f"BUILT FIELD {name}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")

print("ALL_FIELD_PROPS_DONE")
