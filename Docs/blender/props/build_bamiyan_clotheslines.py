"""Builds 6 high-detail Afghan clotheslines with traditional garments
(Assets/Props/Bamiyan + Prefabs/Props/Bamiyan/Market):
  1. Bamiyan_Clothesline_Long_Mixed       (3.8 m 2-pole village line, 6 garments)
  2. Bamiyan_Clothesline_Wall_Span        (2.6 m wall-to-wall sagging rope, no poles, 5 garments)
  3. Bamiyan_Clothesline_Double_Tier      (2.8 m 2-tier courtyard line, 7 garments)
  4. Bamiyan_Clothesline_Rug_And_Blankets (3.2 m heavy line for kilim rugs & patu blankets)
  5. Bamiyan_Clothesline_Corner_L         (2.6 x 2.2 m 3-pole L-shaped line, 8 garments)
  6. Bamiyan_Clothesline_Short_Compound   (1.8 m compact 2-stake line, 3 garments)

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_clotheslines.py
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

# Extend HD._MAT_TEX_MAP with authentic Afghan garment fabric colors for Cycles baking
HD._MAT_TEX_MAP.update({
    "Bamiyan_Cloth_White": ("Bamiyan_Burlap", (0.92, 0.89, 0.82), 0.92, 0.0),
    "Bamiyan_Cloth_Indigo": ("Bamiyan_Burlap", (0.14, 0.22, 0.40), 0.92, 0.0),
    "Bamiyan_Cloth_Olive": ("Bamiyan_Burlap", (0.28, 0.34, 0.20), 0.92, 0.0),
    "Bamiyan_Cloth_Ochre": ("Bamiyan_Burlap", (0.68, 0.48, 0.20), 0.92, 0.0),
    "Bamiyan_Cloth_Charcoal": ("Bamiyan_Burlap", (0.18, 0.18, 0.19), 0.92, 0.0),
})


def rope_point(p0, p1, t, sag):
    v0, v1 = Vector(p0), Vector(p1)
    p = v0.lerp(v1, t)
    p.z -= sag * 4.0 * t * (1.0 - t)
    return p


def add_sagging_rope(bm, p0, p1, sag=0.18, segs=18, r=0.008, mat_idx=0):
    pts = [rope_point(p0, p1, i / segs, sag) for i in range(segs + 1)]
    for i in range(segs):
        HD.add_cyl(bm, pts[i], pts[i + 1], r, r, segs=6, mat_idx=mat_idx, cap=False)
    return pts


def add_garment_sheet(bm, p_line, tangent, width, length, mat_idx, wind_dir=Vector((0.18, 0.28, 0.0)), fold_over=False, seed=0.0):
    """Draped cloth panel/shawl/blanket hanging from a clothesline with wind billow & vertical folds."""
    t_dir = Vector((tangent.x, tangent.y, 0.0)).normalized()
    w_dir = Vector(wind_dir)
    segs_u, segs_v = 7, 10
    grid = []
    for i in range(segs_u + 1):
        u = i / segs_u - 0.5
        row = []
        for j in range(segs_v + 1):
            v = j / segs_v
            # Pinch slightly at top clothespins, flare and billow at bottom
            pinch = 1.0 - 0.14 * (1.0 - v) * math.sin(v * math.pi)
            ripple = 0.035 * math.sin(u * 14.0 + v * 3.5 + seed) * (0.15 + 0.85 * v)
            pos = Vector(p_line) + t_dir * (u * width * pinch) + w_dir * (v ** 1.35) + w_dir.normalized() * ripple
            pos.z -= v * length
            if fold_over:
                # Back side of folded blanket/rug
                pos -= w_dir.normalized() * 0.03
            row.append(bm.verts.new(pos))
        grid.append(row)
    for i in range(segs_u):
        for j in range(segs_v):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])).material_index = mat_idx


def add_perahan_tunic(bm, p_line, tangent, mat_idx, scale=1.0, wind_dir=Vector((0.16, 0.24, 0.0)), seed=0.0):
    """Afghan Perahan (long knee-length tunic with hanging sleeves) on a clothesline."""
    # Main tunic body (0.48m wide x 0.92m long)
    add_garment_sheet(bm, p_line, tangent, 0.48 * scale, 0.92 * scale, mat_idx, wind_dir=wind_dir, seed=seed)
    t_dir = Vector((tangent.x, tangent.y, 0.0)).normalized()
    w_dir = Vector(wind_dir)
    # Two hanging sleeves drooping down from the shoulders
    for sgn in (-1.0, 1.0):
        sh_top = Vector(p_line) + t_dir * (sgn * 0.25 * scale) - Vector((0, 0, 0.06 * scale))
        sh_tip = sh_top + t_dir * (sgn * 0.16 * scale) + w_dir * 0.35 - Vector((0, 0, 0.44 * scale))
        HD.add_gnarled_log(bm, sh_top, sh_tip, 0.085 * scale, 0.055 * scale, segs=8, rings=4, bend=0.04, mat_idx=mat_idx, seed=seed + sgn)


def add_tunban_trousers(bm, p_line, tangent, mat_idx, scale=1.0, wind_dir=Vector((0.15, 0.22, 0.0)), seed=0.0):
    """Wide Afghan Tunban drawstring trousers hanging by the waistband."""
    t_dir = Vector((tangent.x, tangent.y, 0.0)).normalized()
    # Waistband + two wide trouser legs
    add_garment_sheet(bm, p_line, tangent, 0.44 * scale, 0.32 * scale, mat_idx, wind_dir=wind_dir * 0.3, seed=seed)
    for sgn in (-1.0, 1.0):
        leg_p = Vector(p_line) + t_dir * (sgn * 0.12 * scale) - Vector((0, 0, 0.28 * scale))
        add_garment_sheet(bm, leg_p, tangent, 0.21 * scale, 0.68 * scale, mat_idx, wind_dir=wind_dir * 0.9, seed=seed + sgn * 2.0)


def add_pole_with_stones(bm_vis, bm_col, px, py, ph, m_wood, m_sand, seed=0.0):
    rng = random.Random(int(seed * 100) + 13)
    HD.add_gnarled_log(bm_vis, (px, py, -0.05), (px, py, ph), 0.048, 0.032, segs=10, rings=7, bend=0.03, mat_idx=m_wood, seed=seed)
    HD.add_cyl(bm_col, (px, py, 0.0), (px, py, ph), 0.05, 0.04, segs=6, mat_idx=0)
    for k in range(4):
        a = k * 1.57 + rng.uniform(-0.3, 0.3)
        HD.add_rock(bm_vis, px + math.cos(a) * 0.12, py + math.sin(a) * 0.12, 0.06, 0.11, 0.09, 0.07, m_sand, detail=1, seed=seed + k)


def hang_garments_along_line(bm, p0, p1, sag, items, seed=0.0):
    """items: list of (t, kind, mat_idx, scale)"""
    tang = (Vector(p1) - Vector(p0)).normalized()
    for idx, (t, kind, mat, sc) in enumerate(items):
        pos = rope_point(p0, p1, t, sag)
        wind = Vector((0.12 + 0.05 * math.sin(idx), 0.24 + 0.04 * math.cos(idx), 0.0))
        if kind == "perahan":
            add_perahan_tunic(bm, pos, tang, mat, scale=sc, wind_dir=wind, seed=seed + idx * 1.7)
        elif kind == "tunban":
            add_tunban_trousers(bm, pos, tang, mat, scale=sc, wind_dir=wind, seed=seed + idx * 1.7)
        elif kind == "chador":
            add_garment_sheet(bm, pos, tang, 0.62 * sc, 1.15 * sc, mat, wind_dir=wind, seed=seed + idx * 1.7)
        elif kind == "scarf":
            add_garment_sheet(bm, pos, tang, 0.36 * sc, 0.65 * sc, mat, wind_dir=wind * 1.2, seed=seed + idx * 1.7)
        elif kind == "rug":
            add_garment_sheet(bm, pos, tang, 0.95 * sc, 0.78 * sc, mat, wind_dir=wind * 0.35, seed=seed + idx * 1.7)
            add_garment_sheet(bm, pos + Vector((0, 0.04, 0)), tang, 0.95 * sc, 0.76 * sc, mat, wind_dir=wind * 0.25, fold_over=True, seed=seed + idx * 2.3)


# ---------------------------------------------------------------------------------------------------------------------
# 6 Clothesline Builders

def clothesline_long_mixed(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_sand, m_rope = HD.get_mat_idx(me, "Bamiyan_Wood"), HD.get_mat_idx(me, "Bamiyan_Sandstone"), HD.get_mat_idx(me, "Bamiyan_Straw")
    m_wh, m_in, m_cr, m_ol, m_oc = (HD.get_mat_idx(me, k) for k in ("Bamiyan_Cloth_White", "Bamiyan_Cloth_Indigo", "Bamiyan_Cloth_Crimson", "Bamiyan_Cloth_Olive", "Bamiyan_Cloth_Ochre"))

    add_pole_with_stones(bm_vis, bm_col, -1.85, 0.0, 2.08, m_wood, m_sand, seed=1.1)
    add_pole_with_stones(bm_vis, bm_col, 1.85, 0.0, 2.12, m_wood, m_sand, seed=2.2)
    add_sagging_rope(bm_vis, (-1.85, 0.0, 1.96), (1.85, 0.0, 2.00), sag=0.20, mat_idx=m_rope)
    hang_garments_along_line(bm_vis, (-1.85, 0.0, 1.96), (1.85, 0.0, 2.00), 0.20, [
        (0.16, "perahan", m_wh, 1.0),
        (0.32, "tunban", m_in, 1.0),
        (0.48, "chador", m_cr, 1.0),
        (0.64, "perahan", m_ol, 0.92),
        (0.78, "scarf", m_oc, 1.0),
        (0.89, "tunban", m_wh, 0.90),
    ], seed=701)
    HD.add_hd_box(bm_col, 0.0, 0.0, 1.05, 3.85, 0.45, 2.1, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def clothesline_wall_span(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_rope = HD.get_mat_idx(me, "Bamiyan_Straw")
    m_wh, m_in, m_cr, m_ch, m_oc = (HD.get_mat_idx(me, k) for k in ("Bamiyan_Cloth_White", "Bamiyan_Cloth_Indigo", "Bamiyan_Cloth_Crimson", "Bamiyan_Cloth_Charcoal", "Bamiyan_Cloth_Ochre"))

    add_sagging_rope(bm_vis, (-1.30, 0.0, 1.95), (1.30, 0.0, 1.95), sag=0.18, mat_idx=m_rope)
    hang_garments_along_line(bm_vis, (-1.30, 0.0, 1.95), (1.30, 0.0, 1.95), 0.18, [
        (0.18, "chador", m_ch, 1.0),
        (0.38, "perahan", m_wh, 1.0),
        (0.56, "tunban", m_in, 0.95),
        (0.73, "scarf", m_cr, 1.0),
        (0.87, "scarf", m_oc, 0.9),
    ], seed=702)
    HD.add_hd_box(bm_col, 0.0, 0.0, 1.35, 2.65, 0.35, 1.2, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def clothesline_double_tier(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_sand, m_rope = HD.get_mat_idx(me, "Bamiyan_Wood"), HD.get_mat_idx(me, "Bamiyan_Sandstone"), HD.get_mat_idx(me, "Bamiyan_Straw")
    m_wh, m_in, m_cr, m_ol, m_oc = (HD.get_mat_idx(me, k) for k in ("Bamiyan_Cloth_White", "Bamiyan_Cloth_Indigo", "Bamiyan_Cloth_Crimson", "Bamiyan_Cloth_Olive", "Bamiyan_Cloth_Ochre"))

    for px in (-1.35, 1.35):
        add_pole_with_stones(bm_vis, bm_col, px, 0.0, 2.15, m_wood, m_sand, seed=px * 5)
        HD.add_gnarled_log(bm_vis, (px, -0.35, 1.95), (px, 0.35, 1.95), 0.028, 0.024, segs=8, rings=4, bend=0.01, mat_idx=m_wood, seed=px)
    for ry, sag, items in [
        (-0.30, 0.14, [(0.20, "perahan", m_wh, 1.0), (0.48, "tunban", m_in, 1.0), (0.76, "scarf", m_cr, 1.0)]),
        (0.30, 0.16, [(0.18, "chador", m_ol, 1.0), (0.44, "perahan", m_oc, 0.9), (0.68, "tunban", m_wh, 0.9), (0.86, "scarf", m_in, 0.9)]),
    ]:
        add_sagging_rope(bm_vis, (-1.35, ry, 1.95), (1.35, ry, 1.95), sag=sag, mat_idx=m_rope)
        hang_garments_along_line(bm_vis, (-1.35, ry, 1.95), (1.35, ry, 1.95), sag, items, seed=703 + ry * 10)
    HD.add_hd_box(bm_col, 0.0, 0.0, 1.08, 2.85, 0.85, 2.15, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def clothesline_rug_blankets(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_sand, m_rope = HD.get_mat_idx(me, "Bamiyan_Wood"), HD.get_mat_idx(me, "Bamiyan_Sandstone"), HD.get_mat_idx(me, "Bamiyan_Straw")
    m_rug, m_cr, m_oc = HD.get_mat_idx(me, "Bamiyan_Rug"), HD.get_mat_idx(me, "Bamiyan_Cloth_Crimson"), HD.get_mat_idx(me, "Bamiyan_Cloth_Ochre")

    add_pole_with_stones(bm_vis, bm_col, -1.55, 0.0, 1.85, m_wood, m_sand, seed=4.1)
    add_pole_with_stones(bm_vis, bm_col, 1.55, 0.0, 1.88, m_wood, m_sand, seed=4.2)
    HD.add_gnarled_log(bm_vis, (-1.65, 0.0, 1.72), (1.65, 0.0, 1.75), 0.042, 0.036, segs=10, rings=7, bend=0.02, mat_idx=m_wood, seed=4.3)
    hang_garments_along_line(bm_vis, (-1.55, 0.0, 1.72), (1.55, 0.0, 1.75), 0.02, [
        (0.22, "rug", m_rug, 1.05),
        (0.54, "rug", m_cr, 0.90),
        (0.82, "rug", m_oc, 0.85),
    ], seed=704)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.95, 3.25, 0.45, 1.9, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def clothesline_corner_l(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_sand, m_rope = HD.get_mat_idx(me, "Bamiyan_Wood"), HD.get_mat_idx(me, "Bamiyan_Sandstone"), HD.get_mat_idx(me, "Bamiyan_Straw")
    m_wh, m_in, m_cr, m_ol, m_oc = (HD.get_mat_idx(me, k) for k in ("Bamiyan_Cloth_White", "Bamiyan_Cloth_Indigo", "Bamiyan_Cloth_Crimson", "Bamiyan_Cloth_Olive", "Bamiyan_Cloth_Ochre"))

    p_c = (-1.10, -0.90, 2.08)
    p_x = (1.45, -0.90, 2.05)
    p_y = (-1.10, 1.30, 2.10)
    for idx, (px, py, ph) in enumerate([p_c, p_x, p_y]):
        add_pole_with_stones(bm_vis, bm_col, px, py, ph, m_wood, m_sand, seed=5.0 + idx)
    add_sagging_rope(bm_vis, (-1.10, -0.90, 1.96), (1.45, -0.90, 1.94), sag=0.16, mat_idx=m_rope)
    hang_garments_along_line(bm_vis, (-1.10, -0.90, 1.96), (1.45, -0.90, 1.94), 0.16, [
        (0.20, "perahan", m_wh, 1.0),
        (0.46, "tunban", m_in, 1.0),
        (0.70, "chador", m_cr, 0.95),
        (0.88, "scarf", m_oc, 1.0),
    ], seed=705)
    add_sagging_rope(bm_vis, (-1.10, -0.90, 1.96), (-1.10, 1.30, 1.98), sag=0.15, mat_idx=m_rope)
    hang_garments_along_line(bm_vis, (-1.10, -0.90, 1.96), (-1.10, 1.30, 1.98), 0.15, [
        (0.22, "perahan", m_ol, 0.95),
        (0.48, "scarf", m_wh, 1.0),
        (0.72, "tunban", m_cr, 0.90),
        (0.88, "scarf", m_in, 0.90),
    ], seed=706)
    HD.add_hd_box(bm_col, 0.15, 0.15, 1.05, 2.75, 2.40, 2.1, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


def clothesline_short_compound(name):
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_wood, m_sand, m_rope = HD.get_mat_idx(me, "Bamiyan_Wood"), HD.get_mat_idx(me, "Bamiyan_Sandstone"), HD.get_mat_idx(me, "Bamiyan_Straw")
    m_wh, m_in, m_cr = HD.get_mat_idx(me, "Bamiyan_Cloth_White"), HD.get_mat_idx(me, "Bamiyan_Cloth_Indigo"), HD.get_mat_idx(me, "Bamiyan_Cloth_Crimson")

    add_pole_with_stones(bm_vis, bm_col, -0.88, 0.0, 1.85, m_wood, m_sand, seed=6.1)
    add_pole_with_stones(bm_vis, bm_col, 0.88, 0.0, 1.88, m_wood, m_sand, seed=6.2)
    add_sagging_rope(bm_vis, (-0.88, 0.0, 1.76), (0.88, 0.0, 1.78), sag=0.12, mat_idx=m_rope)
    hang_garments_along_line(bm_vis, (-0.88, 0.0, 1.76), (0.88, 0.0, 1.78), 0.12, [
        (0.26, "perahan", m_wh, 0.95),
        (0.55, "tunban", m_in, 0.92),
        (0.80, "scarf", m_cr, 1.0),
    ], seed=707)
    HD.add_hd_box(bm_col, 0.0, 0.0, 0.95, 1.85, 0.40, 1.9, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


ITEMS = [
    ("Bamiyan_Clothesline_Long_Mixed", clothesline_long_mixed, 1024),
    ("Bamiyan_Clothesline_Wall_Span", clothesline_wall_span, 1024),
    ("Bamiyan_Clothesline_Double_Tier", clothesline_double_tier, 1024),
    ("Bamiyan_Clothesline_Rug_And_Blankets", clothesline_rug_blankets, 1024),
    ("Bamiyan_Clothesline_Corner_L", clothesline_corner_l, 1024),
    ("Bamiyan_Clothesline_Short_Compound", clothesline_short_compound, 1024),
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

    # Rig & animate garments BEFORE baking PBR (keep cloth material names intact for rigging)
    arm_obj = HD.rig_and_animate_cloth(ob_vis, ("Bamiyan_Cloth_", "Bamiyan_Rug"), name, mode="clothesline")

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
    bpy.ops.object.select_all(action="DESELECT")
    ob_vis.select_set(True)
    ob_col.select_set(True)
    if arm_obj is not None:
        arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = ob_vis
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True, object_types=({"MESH", "ARMATURE"} if arm_obj else {"MESH"}),
        mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=(arm_obj is not None), path_mode="AUTO"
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

    print(f"BUILT CLOTHESLINE {name}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")

print("ALL_CLOTHESLINES_DONE")
