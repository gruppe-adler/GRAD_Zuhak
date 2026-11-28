"""Builds Bamiyan_CookingPot_StoneFire (Degdan / Topf auf Steinfeuer) matching the user's Afghan reference photo:
  - U-shaped hearth of 2-high stacked fieldstone/mudbrick piers + back stone
  - Ash & charcoal bed underneath with protruding dried brushwood twigs
  - Large soot-blackened aluminum/metal cooking pot (deg) with 2 loop handles + wooden stirring spoon
  - Small soot-blackened metal kettle (chayjosh) + dried brushwood fuel bundle beside the hearth

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/props/build_bamiyan_cooking_pot.py
"""
import os, sys, math, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD

ADDON = HD.ADDON
ASSETS_DIR = HD.ASSETS_DIR
PREFABS_PROPS = HD.PREFABS_PROPS


def build_cooking_pot_stonefire(name):
    rng = random.Random(901)
    bm_vis, bm_col = bmesh.new(), bmesh.new()
    me = bpy.data.meshes.new(name + "_LOD0")
    m_sand = HD.get_mat_idx(me, "Bamiyan_Sandstone")
    m_mud = HD.get_mat_idx(me, "Bamiyan_Mudbrick")
    m_ash = HD.get_mat_idx(me, "Bamiyan_Ash")
    m_metal = HD.get_mat_idx(me, "Bamiyan_Metal")
    m_wood = HD.get_mat_idx(me, "Bamiyan_Wood")
    m_straw = HD.get_mat_idx(me, "Bamiyan_Straw")

    # 1. Compact 3D charcoal/ash mound ONLY directly under the pot between the stones (NO fake ground disc!)
    HD.add_hd_mound(bm_vis, 0.0, 0.0, 0.19, 0.21, 0.055, m_ash, seed=901, z_base=-0.02)

    # 2. Stacked 2-high rough stone/mudbrick hearth piers (solidly grounded at z=0, zero gap to pot!)
    for sx, seed_b in [(-0.23, 10), (0.23, 20)]:
        HD.add_rock(bm_vis, sx, 0.0, 0.065, 0.13, 0.18, 0.085, m_sand, rot=(0, 0, rng.uniform(-0.08, 0.08)), detail=2, angular=0.35, flat_z=0.72, seed=seed_b)
        HD.add_rock(bm_vis, sx + rng.uniform(-0.008, 0.008), 0.01, 0.195, 0.125, 0.17, 0.082, m_sand, rot=(0, 0, rng.uniform(-0.08, 0.08)), detail=2, angular=0.35, flat_z=0.72, seed=seed_b + 1)
    HD.add_rock(bm_vis, 0.0, 0.23, 0.08, 0.16, 0.10, 0.10, m_mud, detail=2, angular=0.35, flat_z=0.72, seed=30)
    HD.add_rock(bm_vis, 0.0, 0.23, 0.20, 0.15, 0.09, 0.08, m_mud, detail=2, angular=0.35, flat_z=0.72, seed=31)

    # 3. Charred sticks & brushwood twigs resting on ground into firebox
    for k in range(7):
        a = rng.uniform(-0.45, 0.45)
        HD.add_gnarled_log(bm_vis, (math.sin(a) * 0.11, -0.30 + rng.uniform(-0.04, 0.04), 0.015),
                           (math.sin(a) * 0.04, 0.04, 0.055), 0.016, 0.008, segs=6, rings=3, bend=0.02, mat_idx=m_ash if k < 4 else m_wood, seed=k)

    # 4. Large soot-blackened cooking pot (Deg) seated directly on top of the stones (z = 0.24..0.50)
    HD.add_lathe(bm_vis, 0.0, 0.0, [
        (0.01, 0.24), (0.18, 0.25), (0.22, 0.33), (0.225, 0.39)
    ], segs=32, mat_idx=m_ash, disp=0.002, seed=905)
    HD.add_lathe(bm_vis, 0.0, 0.0, [
        (0.225, 0.385), (0.23, 0.48), (0.245, 0.50), (0.22, 0.50), (0.21, 0.31), (0.01, 0.30)
    ], segs=32, mat_idx=m_metal, disp=0.002, seed=906)
    HD.add_hd_mound(bm_vis, 0.0, 0.0, 0.20, 0.20, 0.02, m_mud, seed=907, z_base=0.41)
    for sgn in (-1.0, 1.0):
        HD.add_hd_tire(bm_vis, sgn * 0.235, 0.0, 0.46, 0.036, 0.009, rot=(1.57, 0.25 * sgn, 1.57), mat_idx=m_metal)
    HD.add_gnarled_log(bm_vis, (-0.04, -0.02, 0.35), (0.25, 0.04, 0.55), 0.012, 0.010, segs=6, rings=4, bend=0.01, mat_idx=m_wood, seed=908)

    # 5. Small soot-blackened kettle (chayjosh) with spout, arched handle & lid knob + brushwood fuel bundle
    HD.add_lathe(bm_vis, -0.54, -0.16, [
        (0.01, 0.0), (0.095, 0.0), (0.125, 0.09), (0.105, 0.18), (0.065, 0.21), (0.075, 0.23), (0.025, 0.245), (0.01, 0.26)
    ], segs=22, mat_idx=m_ash, disp=0.002, seed=909)
    HD.add_cyl(bm_vis, (-0.45, -0.16, 0.10), (-0.38, -0.16, 0.19), 0.015, 0.009, 10, m_ash)
    HD.add_hd_tire(bm_vis, -0.64, -0.16, 0.13, 0.055, 0.009, rot=(1.57, 0.0, 0.0), mat_idx=m_ash)
    # Brushwood fuel bundle grounded on z=0
    for k in range(8):
        HD.add_gnarled_log(bm_vis, (0.45 + rng.uniform(-0.07, 0.07), -0.32, 0.015 + (k % 3) * 0.018),
                           (0.58 + rng.uniform(-0.08, 0.08), -0.04, 0.025 + (k % 3) * 0.018),
                           0.013, 0.006, segs=6, rings=4, bend=0.03, mat_idx=m_straw, seed=920 + k)

    HD.add_hd_box(bm_col, 0.0, 0.0, 0.26, 0.85, 0.72, 0.55, 0, cuts=0, bevel=0)
    return bm_vis, bm_col, me


NAME = "Bamiyan_CookingPot_StoneFire"
HD.ensure_hd_materials()
os.makedirs(HD.PREFABS_PROPS, exist_ok=True)

HD.clear_scene()
bm_vis, bm_col, me_vis = build_cooking_pot_stonefire(NAME)
bmesh.ops.triangulate(bm_vis, faces=bm_vis.faces[:])
bmesh.ops.recalc_face_normals(bm_vis, faces=bm_vis.faces[:])
for e in bm_vis.edges:
    if len(e.link_faces) == 2:
        e.smooth = e.calc_face_angle(0.0) < math.radians(42.0)
bm_vis.to_mesh(me_vis)
bm_vis.free()
for p in me_vis.polygons:
    p.use_smooth = True
HD.assign_box_uv(me_vis, scale=0.8)

ob_vis = bpy.data.objects.new(NAME + "_LOD0", me_vis)
bpy.context.scene.collection.objects.link(ob_vis)
HD.bake_prop_pbr(ob_vis, NAME, res=2048)

bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
me_col = bpy.data.meshes.new("UTM_" + NAME)
bm_col.to_mesh(me_col)
bm_col.free()
me_col.materials.append(bpy.data.materials.new("stone"))
ob_col = bpy.data.objects.new("UTM_" + NAME, me_col)
bpy.context.scene.collection.objects.link(ob_col)

fbx_path = os.path.join(ASSETS_DIR, NAME + ".fbx")
ob_vis.select_set(True)
ob_col.select_set(True)
bpy.context.view_layer.objects.active = ob_vis
bpy.ops.export_scene.fbx(
    filepath=fbx_path, use_selection=True, object_types={"MESH"},
    mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=False, path_mode="AUTO"
)

et_path = os.path.join(PREFABS_PROPS, NAME + ".et")
et = f"""GenericEntity {{
 ID "{HD.guid(NAME + '.id')}"
 components {{
  MeshObject "{{{HD.guid(NAME + '.mesh')}}}" {{
   Object "Assets/Props/Bamiyan/{NAME}.xob"
  }}
  RigidBody "{{{HD.guid(NAME + '.body')}}}" {{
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
        f.write(HD.meta_text(HD.guid(NAME + ".et"), "Prefabs/Props/Bamiyan/%s.et" % NAME, "EntityTemplateResourceClass"))

print(f"BUILT {NAME}: LOD0={len(me_vis.polygons)} tris, UTM={len(me_col.polygons)} tris")
