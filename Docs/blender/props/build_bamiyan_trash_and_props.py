"""Builds 10 Roadside Trash / Trashpile objects + 4 additional Bamiyan example props:
Trash (Assets/Props/Bamiyan + Prefabs/Props/Bamiyan/Trash):
  1. Bamiyan_TrashPile_Mixed_01
  2. Bamiyan_TrashPile_Rubble_02
  3. Bamiyan_TrashPile_Burned_03
  4. Bamiyan_Trash_Tires_01
  5. Bamiyan_Trash_FuelDrum_Crushed
  6. Bamiyan_Trash_Jerrycans_Old
  7. Bamiyan_Trash_BurlapSacks
  8. Bamiyan_Trash_CorrugatedSheet
  9. Bamiyan_Trash_BrokenCart
 10. Bamiyan_Trash_CardboardAndCans

Additional Bamiyan Props (Assets/Props/Bamiyan + Prefabs/Props/Bamiyan):
 11. Bamiyan_Cairn_Marker
 12. Bamiyan_GrainStack_Mud
 13. Bamiyan_LogBridge_Small
 14. Bamiyan_Terrace_DryWall

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_trash_and_props.py
"""
import os, sys, math, hashlib, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bamiyan_props as BP  # reuse helpers & ensure_materials()

ADDON = BP.ADDON
ASSETS_DIR = BP.ASSETS_DIR
DATA_DIR = BP.DATA_DIR
PREFABS_PROPS = BP.PREFABS_PROPS
PREFABS_TRASH = os.path.join(PREFABS_PROPS, "Trash")

EXTRA_MATERIALS = {
    "Bamiyan_Rust": """MatPBRBasic {
 Color 0.24 0.11 0.06 1
 MetalnessScale 0.45
 RoughnessScale 1.35
 BCRMap "{A0A88751471D1A32}Assets/Structures/Castle3/Textures/lehm_albedo.edds"
}
""",
    "Bamiyan_Rubber": """MatPBRBasic {
 Color 0.05 0.05 0.05 1
 RoughnessScale 1.4
}
""",
    "Bamiyan_Plastic_Blue": """MatPBRBasic {
 Color 0.12 0.26 0.42 1
 RoughnessScale 0.85
}
""",
    "Bamiyan_Cardboard": """MatPBRBasic {
 Color 0.48 0.37 0.24 1
 RoughnessScale 1.45
 BCRMap "{A0A88751471D1A32}Assets/Structures/Castle3/Textures/lehm_albedo.edds"
}
""",
    "Bamiyan_Ash": """MatPBRBasic {
 Color 0.07 0.06 0.06 1
 RoughnessScale 1.8
 BCRMap "{A0A88751471D1A32}Assets/Structures/Castle3/Textures/lehm_albedo.edds"
}
""",
    "Bamiyan_Straw": """MatPBRBasic {
 Color 0.62 0.50 0.28 1
 RoughnessScale 1.6
 BCRMap "{A0A88751471D1A32}Assets/Structures/Castle3/Textures/lehm_albedo.edds"
}
""",
}


def ensure_extra_materials():
    os.makedirs(DATA_DIR, exist_ok=True)
    for mname, content in EXTRA_MATERIALS.items():
        ep = os.path.join(DATA_DIR, mname + ".emat")
        mp = ep + ".meta"
        with open(ep, "w", newline="\n", encoding="utf-8") as f:
            f.write(content)
        if not os.path.exists(mp):
            with open(mp, "w", newline="\n", encoding="utf-8") as f:
                f.write(BP.meta_text(BP.guid("emat." + mname), "Assets/Props/Bamiyan/Data/%s.emat" % mname, "EMATResourceClass"))


def add_mound(bm, cx, cy, rx, ry, h, mat_idx, seed=1, z_base=-0.12):
    rng = random.Random(seed)
    res = bmesh.ops.create_uvsphere(
        bm, u_segments=14, v_segments=7, radius=1.0,
        matrix=Matrix.Translation((cx, cy, z_base)) @ Matrix.Diagonal((rx, ry, h, 1.0))
    )
    for v in res["verts"]:
        if v.co.z < z_base - 0.02:
            v.co.z = z_base - 0.02
        else:
            v.co.x += rng.uniform(-0.04, 0.04) * rx
            v.co.y += rng.uniform(-0.04, 0.04) * ry
            v.co.z += rng.uniform(-0.03, 0.03) * h
        for f in v.link_faces:
            f.material_index = mat_idx


def add_tire(bm, cx, cy, cz, r_maj=0.34, r_min=0.11, rot=(0.0, 0.0, 0.0), mat_idx=0):
    segs, rsegs = 16, 8
    xf = Matrix.Translation((cx, cy, cz)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(rsegs):
            b = 2.0 * math.pi * j / rsegs
            rr = r_maj + r_min * math.cos(b)
            p = xf @ Vector((rr * ca, rr * sa, r_min * math.sin(b)))
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for i in range(segs):
        i2 = (i + 1) % segs
        for j in range(rsegs):
            j2 = (j + 1) % rsegs
            f = bm.faces.new((rings[i][j], rings[i2][j], rings[i2][j2], rings[i][j2]))
            f.material_index = mat_idx


# ---------------------------------------------------------------------------------------------------------------------
# 10 Roadside Trash / Trashpile Builders

def trash_mixed_01(name):
    rng = random.Random(401)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = BP.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_card = BP.get_mat_idx(me, "Bamiyan_Cardboard")
    m_blue = BP.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    m_wood = BP.get_mat_idx(me, "Bamiyan_Wood")

    add_mound(bm_vis, 0.0, 0.0, 1.35, 1.05, 0.34, m_mud, seed=401)
    add_mound(bm_col, 0.0, 0.0, 1.30, 1.00, 0.34, 0, seed=401)
    BP.add_box(bm_vis, -0.35, 0.10, 0.28, 0.55, 0.42, 0.32, m_card, rot=(0.15, -0.2, 0.4), jitter=0.02, rng=rng)
    BP.add_box(bm_vis, 0.25, -0.15, 0.24, 0.48, 0.36, 0.24, m_blue, rot=(-0.2, 0.3, -0.5), jitter=0.03, rng=rng)
    BP.add_cyl(bm_vis, (0.45, 0.25, 0.14), (0.62, 0.35, 0.42), 0.11, 0.11, 10, m_rust)
    BP.add_box(bm_vis, -0.10, -0.40, 0.18, 0.95, 0.12, 0.04, m_wood, rot=(0.1, 0.25, 0.8))
    BP.add_box(bm_col, 0.0, 0.0, 0.24, 1.1, 0.9, 0.45, 0)
    return bm_vis, bm_col, me


def trash_rubble_02(name):
    rng = random.Random(402)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = BP.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_sand = BP.get_mat_idx(me, "Bamiyan_Sandstone")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")

    add_mound(bm_vis, 0.0, 0.0, 1.50, 1.20, 0.42, m_mud, seed=402)
    add_mound(bm_col, 0.0, 0.0, 1.40, 1.10, 0.42, 0, seed=402)
    for _ in range(10):
        px, py = rng.uniform(-0.85, 0.85), rng.uniform(-0.65, 0.65)
        pz = rng.uniform(0.10, 0.36)
        sx, sy, sz = rng.uniform(0.18, 0.38), rng.uniform(0.14, 0.30), rng.uniform(0.10, 0.22)
        BP.add_box(bm_vis, px, py, pz, sx, sy, sz, rng.choice([m_mud, m_sand]),
                   rot=(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 3.14)), jitter=0.02, rng=rng)
    BP.add_box(bm_vis, 0.30, 0.10, 0.34, 0.90, 0.55, 0.025, m_rust, rot=(0.35, -0.25, 0.6))
    return bm_vis, bm_col, me


def trash_burned_03(name):
    rng = random.Random(403)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_ash = BP.get_mat_idx(me, "Bamiyan_Ash")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    m_rub = BP.get_mat_idx(me, "Bamiyan_Rubber")

    add_mound(bm_vis, 0.0, 0.0, 1.25, 1.15, 0.26, m_ash, seed=403)
    add_mound(bm_col, 0.0, 0.0, 1.20, 1.10, 0.26, 0, seed=403)
    for i in range(5):
        a = i * 1.2
        BP.add_cyl(bm_vis, (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.12), (math.cos(a) * 0.7, math.sin(a) * 0.7, 0.20), 0.05, 0.03, 6, m_ash)
    BP.add_cyl(bm_vis, (-0.25, 0.20, 0.22), (0.15, 0.35, 0.26), 0.14, 0.14, 10, m_rust)
    add_tire(bm_vis, 0.35, -0.25, 0.18, 0.30, 0.09, rot=(0.4, -0.3, 0.2), mat_idx=m_rub)
    return bm_vis, bm_col, me


def trash_tires_01(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rub = BP.get_mat_idx(me, "Bamiyan_Rubber")
    m_mud = BP.get_mat_idx(me, "Bamiyan_Mudbrick")
    add_mound(bm_vis, 0.0, 0.0, 0.95, 0.85, 0.14, m_mud, seed=404)
    add_tire(bm_vis, -0.15, 0.0, 0.11, 0.36, 0.11, rot=(0.05, 0.08, 0.0), mat_idx=m_rub)
    add_tire(bm_vis, 0.05, 0.10, 0.32, 0.35, 0.11, rot=(-0.10, 0.12, 0.4), mat_idx=m_rub)
    add_tire(bm_vis, 0.42, -0.18, 0.32, 0.35, 0.11, rot=(1.15, 0.20, -0.4), mat_idx=m_rub)
    BP.add_box(bm_col, 0.05, 0.0, 0.28, 1.25, 1.05, 0.56, 0)
    return bm_vis, bm_col, me


def trash_fuel_drum(name):
    rng = random.Random(405)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    verts, _ = BP.add_cyl(bm_vis, (-0.44, 0.0, 0.26), (0.44, 0.0, 0.28), 0.28, 0.28, 16, m_rust)
    for v in verts:
        if v.co.z > 0.35 and abs(v.co.x) < 0.25:
            v.co.z -= 0.09
        v.co.x += rng.uniform(-0.01, 0.01)
    BP.add_cyl(bm_col, (-0.44, 0.0, 0.26), (0.44, 0.0, 0.28), 0.29, 0.29, 10, 0)
    return bm_vis, bm_col, me


def trash_jerrycans(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    m_blue = BP.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    BP.add_box(bm_vis, -0.16, 0.0, 0.22, 0.17, 0.32, 0.44, m_rust, rot=(0.05, 0.08, 0.25))
    BP.add_box(bm_vis, 0.18, 0.08, 0.12, 0.32, 0.44, 0.17, m_blue, rot=(0.08, -0.05, -0.6))
    BP.add_box(bm_col, 0.0, 0.02, 0.22, 0.72, 0.62, 0.44, 0)
    return bm_vis, bm_col, me


def trash_burlap_sacks(name):
    rng = random.Random(407)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_card = BP.get_mat_idx(me, "Bamiyan_Cardboard")
    m_mud = BP.get_mat_idx(me, "Bamiyan_Mudbrick")
    add_mound(bm_vis, 0.0, 0.0, 0.90, 0.75, 0.14, m_mud, seed=407)
    for sx, sy, sz, rz in [(-0.20, 0.05, 0.16, 0.2), (0.22, -0.08, 0.15, -0.5), (0.02, 0.08, 0.34, 0.9)]:
        res = bmesh.ops.create_uvsphere(bm_vis, u_segments=10, v_segments=6, radius=1.0,
                                        matrix=Matrix.Translation((sx, sy, sz)) @ Euler((0, 0, rz)).to_matrix().to_4x4() @ Matrix.Diagonal((0.36, 0.24, 0.14, 1.0)))
        for v in res["verts"]:
            v.co += Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), rng.uniform(-0.015, 0.015)))
            for f in v.link_faces:
                f.material_index = m_card
    BP.add_box(bm_col, 0.0, 0.0, 0.22, 1.0, 0.85, 0.44, 0)
    return bm_vis, bm_col, me


def trash_corrugated_sheet(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    m_wood = BP.get_mat_idx(me, "Bamiyan_Wood")
    # Corrugated sheet (wavy strip)
    nx, ny = 14, 4
    w, l = 1.60, 0.90
    grid = []
    for i in range(nx):
        row = []
        x = -w * 0.5 + w * i / (nx - 1)
        for j in range(ny):
            y = -l * 0.5 + l * j / (ny - 1)
            z = 0.08 + 0.03 * math.sin(i * 1.8) + 0.04 * (y * y)
            row.append(bm_vis.verts.new((x, y, z)))
        grid.append(row)
    for i in range(nx - 1):
        for j in range(ny - 1):
            f = bm_vis.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = m_rust
    BP.add_box(bm_vis, -0.25, 0.25, 0.04, 1.10, 0.14, 0.04, m_wood, rot=(0.0, 0.0, 0.35))
    BP.add_box(bm_vis, 0.20, -0.20, 0.04, 0.95, 0.12, 0.04, m_wood, rot=(0.0, 0.0, -0.45))
    BP.add_box(bm_col, 0.0, 0.0, 0.08, 1.65, 1.0, 0.18, 0)
    return bm_vis, bm_col, me


def trash_broken_cart(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = BP.get_mat_idx(me, "Bamiyan_Wood")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    # Tilted wooden cart bed (missing right wheel, resting in dirt)
    tilt = (0.18, -0.22, 0.35)
    BP.add_box(bm_vis, 0.0, 0.0, 0.34, 1.45, 0.95, 0.06, m_wood, rot=tilt)
    BP.add_box(bm_vis, 0.0, 0.44, 0.52, 1.45, 0.06, 0.34, m_wood, rot=tilt)
    BP.add_box(bm_vis, 0.0, -0.44, 0.52, 1.45, 0.06, 0.34, m_wood, rot=tilt)
    # 2 handles
    BP.add_cyl(bm_vis, (-0.70, -0.35, 0.24), (-1.45, -0.38, 0.08), 0.035, 0.03, 7, m_wood)
    BP.add_cyl(bm_vis, (-0.70, 0.35, 0.34), (-1.45, 0.32, 0.18), 0.035, 0.03, 7, m_wood)
    # 1 remaining spoked wheel on +Y side
    add_tire(bm_vis, 0.15, 0.58, 0.40, 0.38, 0.04, rot=(1.57, 0.0, 0.35), mat_idx=m_rust)
    for k in range(6):
        a = k * math.pi / 3.0
        BP.add_cyl(bm_vis, (0.15, 0.58, 0.40), (0.15 + 0.36 * math.cos(a), 0.58, 0.40 + 0.36 * math.sin(a)), 0.02, 0.02, 6, m_wood)
    BP.add_box(bm_col, -0.15, 0.05, 0.38, 2.0, 1.25, 0.76, 0)
    return bm_vis, bm_col, me


def trash_cardboard_cans(name):
    rng = random.Random(410)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_card = BP.get_mat_idx(me, "Bamiyan_Cardboard")
    m_rust = BP.get_mat_idx(me, "Bamiyan_Rust")
    m_blue = BP.get_mat_idx(me, "Bamiyan_Plastic_Blue")
    BP.add_box(bm_vis, -0.15, 0.05, 0.14, 0.45, 0.35, 0.28, m_card, rot=(0.05, 0.12, 0.4), jitter=0.02, rng=rng)
    BP.add_box(bm_vis, 0.22, -0.12, 0.04, 0.48, 0.38, 0.07, m_card, rot=(0.0, 0.0, -0.3))
    BP.add_cyl(bm_vis, (0.05, 0.30, 0.05), (0.18, 0.34, 0.05), 0.045, 0.045, 8, m_rust)
    BP.add_cyl(bm_vis, (-0.36, -0.22, 0.04), (-0.18, -0.26, 0.04), 0.04, 0.03, 8, m_blue)
    BP.add_cyl(bm_vis, (0.35, 0.18, 0.0), (0.35, 0.18, 0.24), 0.11, 0.13, 10, m_blue)
    BP.add_box(bm_col, 0.0, 0.0, 0.14, 0.95, 0.80, 0.28, 0)
    return bm_vis, bm_col, me


# ---------------------------------------------------------------------------------------------------------------------
# 4 Additional Bamiyan Example Props

def build_cairn(name):
    rng = random.Random(411)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = BP.get_mat_idx(me, "Bamiyan_Sandstone")
    m_wood = BP.get_mat_idx(me, "Bamiyan_Wood")
    m_cloth = BP.get_mat_idx(me, "Bamiyan_Cloth_Crimson")
    for z, r in [(0.12, 0.48), (0.32, 0.38), (0.50, 0.30), (0.66, 0.22), (0.80, 0.15)]:
        BP.add_box(bm_vis, rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), z, r * 1.9, r * 1.7, 0.20, m_sand,
                   rot=(0, 0, rng.uniform(0, 3.14)), jitter=0.03, rng=rng)
    BP.add_cyl(bm_vis, (0.0, 0.0, 0.4), (0.08, -0.05, 1.85), 0.025, 0.015, 6, m_wood)
    v0 = bm_vis.verts.new((0.08, -0.05, 1.85))
    v1 = bm_vis.verts.new((0.46, 0.02, 1.55))
    v2 = bm_vis.verts.new((0.05, -0.03, 1.32))
    bm_vis.faces.new((v0, v1, v2)).material_index = m_cloth
    BP.add_cyl(bm_col, (0.0, 0.0, 0.0), (0.0, 0.0, 1.1), 0.48, 0.20, 8, 0)
    return bm_vis, bm_col, me


def build_grain_stack(name):
    rng = random.Random(412)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_mud = BP.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_straw = BP.get_mat_idx(me, "Bamiyan_Straw")
    add_mound(bm_vis, 0.0, 0.0, 1.65, 1.65, 0.25, m_mud, seed=412)
    verts, _ = BP.add_cyl(bm_vis, (0.0, 0.0, 0.15), (0.0, 0.0, 2.25), 1.35, 0.18, 16, m_straw)
    for v in verts:
        v.co.x += rng.uniform(-0.04, 0.04)
        v.co.y += rng.uniform(-0.04, 0.04)
    BP.add_cyl(bm_col, (0.0, 0.0, 0.0), (0.0, 0.0, 2.25), 1.35, 0.20, 10, 0)
    return bm_vis, bm_col, me


def build_log_bridge(name):
    rng = random.Random(413)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood = BP.get_mat_idx(me, "Bamiyan_Wood")
    m_mud = BP.get_mat_idx(me, "Bamiyan_Mudbrick")
    # 5 poplar stringer logs spanning Y (-2.3..+2.3)
    for lx in (-0.72, -0.36, 0.0, 0.36, 0.72):
        BP.add_cyl(bm_vis, (lx, -2.35, -0.05), (lx + rng.uniform(-0.02, 0.02), 2.35, -0.05), 0.12, 0.11, 8, m_wood)
    # Cross branches + compacted earth deck
    BP.add_box(bm_vis, 0.0, 0.0, 0.10, 1.78, 4.65, 0.14, m_mud, jitter=0.02, rng=rng)
    BP.add_box(bm_col, 0.0, 0.0, 0.05, 1.80, 4.70, 0.28, 0)
    return bm_vis, bm_col, me


def build_terrace_wall(name):
    rng = random.Random(414)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = BP.get_mat_idx(me, "Bamiyan_Sandstone")
    for row in range(4):
        z = -0.10 + row * 0.26
        n = 7
        for i in range(n):
            x = -1.75 + i * (3.5 / (n - 1)) + (0.15 if row % 2 else 0.0)
            BP.add_box(bm_vis, x, rng.uniform(-0.03, 0.03), z, 0.56, 0.44 - row * 0.03, 0.25, m_sand,
                       rot=(0, 0, rng.uniform(-0.08, 0.08)), jitter=0.02, rng=rng)
    BP.add_box(bm_col, 0.0, 0.0, 0.35, 4.10, 0.50, 1.15, 0)
    return bm_vis, bm_col, me


# ---------------------------------------------------------------------------------------------------------------------
# Export all 14

BP.ensure_materials()
ensure_extra_materials()
os.makedirs(PREFABS_TRASH, exist_ok=True)
os.makedirs(PREFABS_PROPS, exist_ok=True)

ITEMS = [
    ("Bamiyan_TrashPile_Mixed_01", trash_mixed_01, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_TrashPile_Rubble_02", trash_rubble_02, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_TrashPile_Burned_03", trash_burned_03, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_Tires_01", trash_tires_01, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_FuelDrum_Crushed", trash_fuel_drum, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_Jerrycans_Old", trash_jerrycans, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_BurlapSacks", trash_burlap_sacks, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_CorrugatedSheet", trash_corrugated_sheet, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_BrokenCart", trash_broken_cart, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Trash_CardboardAndCans", trash_cardboard_cans, PREFABS_TRASH, "Trash/"),
    ("Bamiyan_Cairn_Marker", build_cairn, PREFABS_PROPS, ""),
    ("Bamiyan_GrainStack_Mud", build_grain_stack, PREFABS_PROPS, ""),
    ("Bamiyan_LogBridge_Small", build_log_bridge, PREFABS_PROPS, ""),
    ("Bamiyan_Terrace_DryWall", build_terrace_wall, PREFABS_PROPS, ""),
]

for name, fn, pdir, psub in ITEMS:
    BP.clear_scene()
    bm_vis, bm_col, me_vis = fn(name)
    bmesh.ops.triangulate(bm_vis, faces=bm_vis.faces[:])
    bmesh.ops.recalc_face_normals(bm_vis, faces=bm_vis.faces[:])
    bm_vis.to_mesh(me_vis)
    bm_vis.free()

    for p in me_vis.polygons:
        p.use_smooth = False
    BP.assign_box_uv(me_vis, scale=0.6)

    ob_vis = bpy.data.objects.new(name + "_LOD0", me_vis)
    bpy.context.scene.collection.objects.link(ob_vis)

    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    m_col = bpy.data.materials.new("stone")
    me_col.materials.append(m_col)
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

    et_path = os.path.join(pdir, name + ".et")
    et = f"""GenericEntity {{
 ID "{BP.guid(name + '.id')}"
 components {{
  MeshObject "{{{BP.guid(name + '.mesh')}}}" {{
   Object "Assets/Props/Bamiyan/{name}.xob"
  }}
  RigidBody "{{{BP.guid(name + '.body')}}}" {{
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
            f.write(BP.meta_text(BP.guid(name + ".et"), "Prefabs/Props/Bamiyan/%s%s.et" % (psub, name), "EntityTemplateResourceClass"))

    print(f"BUILT {name}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")

print("ALL_TRASH_AND_PROPS_DONE")
