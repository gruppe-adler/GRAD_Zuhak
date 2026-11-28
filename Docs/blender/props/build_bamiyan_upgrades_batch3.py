"""Photogrammetry Upgrade Batch 3 (4 Hard-Surface Metal & Tire Roadside Props):
  1. Bamiyan_Trash_FuelDrum_Crushed  (48-seg ribbed 200L steel oil drum with organic crushed dents, chime rims, bung caps & rusted paint PBR)
  2. Bamiyan_Trash_Jerrycans_Old     (2 detailed stamped-steel 20L Jerrycans with X-recessed panels, 3-bar handle, hinged spout & chipped olive/rust paint)
  3. Bamiyan_Trash_CorrugatedSheet   (High-res sinusoidal rusted corrugated iron sheet with bent corners + 4 Voxel-sculpted sandstone weights)
  4. Bamiyan_Trash_Tires_01          (3 weathered off-road truck tires with real 3D lugged tread blocks + dusty rubber PBR, zero smooth donuts!)
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

PREFABS_TRASH = os.path.join(HD.PREFABS_PROPS, "Trash")
RENDER_OUT = r"C:\Users\nomisum\.gemini\antigravity\brain\826a9b10-0071-4ac0-b880-33b82c32ab7b\upgrade_batch3_grid.png"


def make_rusted_paint_mat(name, paint_col=(0.18, 0.28, 0.24), rust_col=(0.34, 0.14, 0.06)):
    """Weathered painted steel with chipped rust patches & exposed metallic wear."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 9.5
    n.inputs["Detail"].default_value = 12.0
    n.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    # Rust mask: 0 = chipped paint, 1 = rough rust
    rm = nt.nodes.new("ShaderNodeValToRGB")
    rm.color_ramp.elements[0].position = 0.42
    rm.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    rm.color_ramp.elements[1].position = 0.62
    rm.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n.outputs["Fac"], rm.inputs["Fac"])

    cm = nt.nodes.new("ShaderNodeMix")
    cm.data_type = "RGBA"
    cm.inputs[6].default_value = (*paint_col, 1.0)
    cm.inputs[7].default_value = (*rust_col, 1.0)
    nt.links.new(rm.outputs["Color"], cm.inputs["Factor"])
    nt.links.new(PL._add_ao(nt, cm.outputs[2], dist=0.14, strength=0.65), bsdf.inputs["Base Color"])

    # Metallic: 0.72 on painted/worn steel -> 0.15 on flaky rust
    mm = nt.nodes.new("ShaderNodeMapRange")
    mm.inputs["To Min"].default_value = 0.72
    mm.inputs["To Max"].default_value = 0.12
    nt.links.new(rm.outputs["Color"], mm.inputs["Value"])
    nt.links.new(mm.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness: 0.42 on painted steel -> 0.92 on coarse rust
    rg = nt.nodes.new("ShaderNodeMapRange")
    rg.inputs["To Min"].default_value = 0.42
    rg.inputs["To Max"].default_value = 0.92
    nt.links.new(rm.outputs["Color"], rg.inputs["Value"])
    nt.links.new(rg.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.48
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_fuel_drum_crushed(name):
    m_drum = make_rusted_paint_mat("HP_FuelDrum", (0.14, 0.24, 0.30), (0.36, 0.15, 0.06))
    m_cap = PL.mat_metal_weathered("HP_DrumCap", (0.55, 0.56, 0.58), (0.20, 0.16, 0.14), 0.35, 0.75, 0.88, 50.0, 0.18)

    bm = bmesh.new()
    # High-detail 48-seg 200L drum (r=0.29, h=0.88) with 2 rolling hoops + chime rims + top bung caps
    prof = [
        (0.005, 0.00), (0.285, 0.00), (0.298, 0.012), (0.298, 0.025), (0.288, 0.032),
        (0.288, 0.27), (0.306, 0.285), (0.306, 0.305), (0.288, 0.320),
        (0.288, 0.56), (0.306, 0.575), (0.306, 0.595), (0.288, 0.610),
        (0.288, 0.848), (0.298, 0.855), (0.298, 0.875), (0.284, 0.880), (0.278, 0.862), (0.005, 0.862)
    ]
    HD.add_lathe(bm, 0.0, 0.0, prof, segs=48, mat_idx=0)
    # 2 top bung caps
    HD.add_cyl(bm, (0.15, 0.0, 0.860), (0.15, 0.0, 0.882), 0.030, 0.028, 16, 1)
    HD.add_cyl(bm, (-0.15, 0.04, 0.860), (-0.15, 0.04, 0.878), 0.016, 0.015, 14, 1)

    # Organic crushed dent on one side before laying drum on its side!
    for v in bm.verts:
        # Dent centered at (x=0.29, y=0.0, z=0.44)
        d = Vector((v.co.x - 0.29, v.co.y, (v.co.z - 0.44) * 0.85)).length
        if d < 0.34 and v.co.x > 0.0:
            dent = 0.135 * math.exp(-(d * d) / 0.032)
            v.co.x -= dent
            v.co.y *= (1.0 + 0.14 * math.exp(-(d * d) / 0.05))
    # Lay drum on its side cleanly grounded at z=0
    xf = Matrix.Translation((0.0, 0.0, 0.292)) @ Euler((0.0, math.radians(90.0), math.radians(18.0)), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=xf, verts=bm.verts[:])
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z

    ob = PL.bmesh_to_obj("FuelDrum", bm, [m_drum, m_cap])
    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.28, 0.90, 0.62, 0.56, 0, cuts=0, bevel=0)
    return [(ob, None, 0.006)], bm_col


def add_jerrycan(bm, loc, rot=(0, 0, 0), mat_body=0, mat_cap=1):
    """Detailed 20L stamped-steel Jerrycan with recessed X-side panels, 3-bar handle & hinged spout."""
    sub = bmesh.new()
    # Main stamped body (0.34 x 0.165 x 0.44)
    HD.add_hd_box(sub, 0.0, 0.0, 0.22, 0.34, 0.165, 0.44, mat_body, cuts=4, bevel=0.022)
    # Recessed X-emboss ribs on both broad faces (y = +-0.082)
    for sy in (-1.0, 1.0):
        for ang in (0.68, -0.68):
            HD.add_hd_box(sub, 0.0, sy * 0.084, 0.22, 0.22, 0.012, 0.032, mat_body, rot=(0, ang, 0), cuts=1, bevel=0.004)
    # Center welded seam flange around perimeter
    HD.add_hd_box(sub, 0.0, 0.0, 0.22, 0.352, 0.010, 0.450, mat_body, cuts=1, bevel=0.002)
    # 3-bar tubular top handle (z=0.44..0.485)
    for hy in (-0.042, 0.0, 0.042):
        HD.add_cyl(sub, (-0.12, hy, 0.472), (0.06, hy, 0.472), 0.009, 0.009, 10, mat_body)
    for hx in (-0.115, 0.055):
        HD.add_hd_box(sub, hx, 0.0, 0.452, 0.014, 0.105, 0.045, mat_body, cuts=1, bevel=0.003)
    # Angled spout & hinged locking cap
    HD.add_cyl(sub, (0.105, 0.0, 0.432), (0.145, 0.0, 0.476), 0.024, 0.021, 14, mat_cap)
    HD.add_hd_box(sub, 0.148, 0.0, 0.484, 0.052, 0.046, 0.018, mat_cap, rot=(0, -0.55, 0), cuts=1, bevel=0.004)

    xf = Matrix.Translation(loc) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=xf, verts=sub.verts[:])
    vmap = {v.index: bm.verts.new(v.co) for v in sub.verts}
    for f in sub.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = f.material_index
        nf.smooth = True
    sub.free()


def build_jerrycans_old(name):
    m_olive = make_rusted_paint_mat("HP_JerryOlive", (0.20, 0.24, 0.14), (0.36, 0.16, 0.06))
    m_red = make_rusted_paint_mat("HP_JerryRed", (0.40, 0.14, 0.10), (0.30, 0.13, 0.06))
    m_cap = PL.mat_metal_weathered("HP_JerryCap", (0.48, 0.48, 0.50), (0.18, 0.14, 0.12), 0.35, 0.72, 0.88, 50.0, 0.16)

    bm = bmesh.new()
    add_jerrycan(bm, (-0.16, 0.0, 0.0), (0.0, 0.0, 0.25), 0, 2)
    add_jerrycan(bm, (0.22, -0.05, 0.083), (math.radians(90.0), 0.0, math.radians(-32.0)), 1, 2)
    ob = PL.bmesh_to_obj("Jerrycans", bm, [m_olive, m_red, m_cap])

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0.04, -0.02, 0.24, 0.86, 0.54, 0.50, 0, cuts=0, bevel=0)
    return [(ob, None, 0.005)], bm_col


def build_corrugated_sheet(name):
    m_corr = make_rusted_paint_mat("HP_CorrIron", (0.46, 0.47, 0.48), (0.38, 0.16, 0.07))
    m_stone = PL.mat_pbr_tex("HP_WeightStone", "Cave_Sandstone", (0.86, 0.76, 0.62), 0.93, 0.0, 2.2, 1.35, from_cave=True)

    comps = []
    # High-res sinusoidal corrugated steel sheet (1.85 x 0.95 m) with natural warp
    bm_sh = bmesh.new()
    su, sv = 56, 20
    W, L = 1.85, 0.96
    thick = 0.004
    top_g, bot_g = [], []
    for iv in range(sv + 1):
        v = iv / sv
        y = (v - 0.5) * L
        rt, rb = [], []
        for iu in range(su + 1):
            u = iu / su
            x = (u - 0.5) * W
            # 11 full sinusoidal corrugations + subtle bent corner warp
            z = 0.024 + 0.020 * math.sin(u * 22.0 * math.pi)
            if u > 0.72 and v > 0.62:
                z += 0.085 * ((u - 0.72) / 0.28) * ((v - 0.62) / 0.38)
            rt.append(bm_sh.verts.new((x, y, z)))
            rb.append(bm_sh.verts.new((x, y, z - thick)))
        top_g.append(rt)
        bot_g.append(rb)
    for iv in range(sv):
        for iu in range(su):
            bm_sh.faces.new((top_g[iv][iu], top_g[iv][iu + 1], top_g[iv + 1][iu + 1], top_g[iv + 1][iu])).material_index = 0
            bm_sh.faces.new((bot_g[iv][iu], bot_g[iv + 1][iu], bot_g[iv + 1][iu + 1], bot_g[iv][iu + 1])).material_index = 0
    comps.append((PL.bmesh_to_obj("CorrugatedSheet", bm_sh, [m_corr]), None, 0.005))

    # 4 Voxel-Sculpted sandstone rocks weighing down the sheet
    for idx, (rx, ry, sc) in enumerate([(-0.62, -0.22, 1.0), (-0.18, 0.24, 0.9), (0.32, -0.18, 1.05), (0.68, -0.24, 0.85)]):
        ob_r = PL.make_voxel_rock(f"WeightRock_{idx}", (rx, ry, 0.095), (0.20 * sc, 0.16 * sc, 0.12 * sc),
                                  (0.05, -0.04, idx * 1.1), 0.006, 0.016, 0.004, idx + 20, m_stone, flatten_bottom=True)
        comps.append((ob_r, 420, 0.018))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.08, 1.90, 1.00, 0.16, 0, cuts=0, bevel=0)
    return comps, bm_col


def add_treaded_tire(bm, loc, rot=(0, 0, 0), R=0.38, r_tube=0.125, mat_idx=0):
    """Off-road truck tire with real 3D staggered lugged tread blocks & sidewall ribs (zero smooth donuts!)."""
    sub = bmesh.new()
    # Base tire carcass (36 major x 16 minor segs, slightly flattened tread crown)
    maj, min_s = 36, 16
    rings = []
    for i in range(maj):
        a = 2.0 * math.pi * i / maj
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(min_s):
            b = 2.0 * math.pi * j / min_s
            cb, sb = math.cos(b), math.sin(b)
            # Square off outer tread crown slightly
            rr = R + r_tube * cb * (0.94 if cb > 0.5 else 1.0)
            zz = r_tube * 0.86 * sb
            ring.append(sub.verts.new((rr * ca, rr * sa, zz)))
        rings.append(ring)
    for i in range(maj):
        i2 = (i + 1) % maj
        for j in range(min_s):
            j2 = (j + 1) % min_s
            f = sub.faces.new((rings[i][j], rings[i2][j], rings[i2][j2], rings[i][j2]))
            f.material_index = mat_idx
            f.smooth = True

    # 28 staggered 3D off-road tread lug blocks around the outer circumference
    n_lugs = 28
    for k in range(n_lugs):
        a = 2.0 * math.pi * k / n_lugs
        for side, a_off in ((-0.052, 0.0), (0.052, math.pi / n_lugs)):
            ang = a + a_off
            lx = (R + r_tube * 0.94) * math.cos(ang)
            ly = (R + r_tube * 0.94) * math.sin(ang)
            HD.add_hd_box(sub, lx, ly, side, 0.024, 0.055, 0.068, mat_idx,
                          rot=(0.0, 0.0, ang + (0.22 if side > 0 else -0.22)), cuts=1, bevel=0.004)

    xf = Matrix.Translation(loc) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=xf, verts=sub.verts[:])
    vmap = {v.index: bm.verts.new(v.co) for v in sub.verts}
    for f in sub.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = f.material_index
        nf.smooth = True
    sub.free()


def build_tires_01(name):
    m_rub = PL.mat_pbr_tex("HP_DustyTire", "Bamiyan_Rubber", (0.28, 0.27, 0.25), 0.86, 0.0, 3.2, 1.30)
    bm = bmesh.new()
    # 2 flat-stacked tires + 1 leaning cleanly AGAINST the outside (NO interlocking!)
    add_treaded_tire(bm, (-0.18, 0.0, 0.115), (0.0, 0.0, 0.2), 0.37, 0.125, 0)
    add_treaded_tire(bm, (-0.12, 0.04, 0.340), (0.04, -0.04, 1.1), 0.37, 0.125, 0)
    add_treaded_tire(bm, (0.58, -0.06, 0.44), (math.radians(68.0), math.radians(-18.0), math.radians(-78.0)), 0.37, 0.125, 0)
    min_z = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= min_z
    ob = PL.bmesh_to_obj("OffroadTires", bm, [m_rub])

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, 0.10, 0.0, 0.42, 1.45, 1.05, 0.86, 0, cuts=0, bevel=0)
    return [(ob, None, 0.006)], bm_col


ITEMS = [
    ("Bamiyan_Trash_FuelDrum_Crushed", build_fuel_drum_crushed),
    ("Bamiyan_Trash_Jerrycans_Old", build_jerrycans_old),
    ("Bamiyan_Trash_CorrugatedSheet", build_corrugated_sheet),
    ("Bamiyan_Trash_Tires_01", build_tires_01),
]

for name, fn in ITEMS:
    HD.clear_scene()
    comps, bm_col = fn(name)
    PL.bake_and_export_photogram(
        name, comps, bm_col, res=2048,
        prefab_dir=PREFABS_TRASH, prefab_rel="Prefabs/Props/Bamiyan/Trash",
        explode_step=6.0, samples=12
    )

PL.render_photogram_grid([n for n, _ in ITEMS], RENDER_OUT, cols=2, tile_w=720, tile_h=540, samples=28)
print("ALL_UPGRADE_BATCH3_DONE")
