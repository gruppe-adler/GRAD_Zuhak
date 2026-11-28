"""Hero Photogrammetry Builder for Bamiyan_Food_Kebab_Skewers_Grill (Afghan Mangal Brazier):
- Detailed riveted & heat-weathered Mangal brazier with rolled rim, corner brackets, side handles, draft vents, lower shelf
- ZERO-FLOATING Voxel-Sculpted granular ash bed seated solidly into the steel floor + 65 embedded charcoal & glowing ember chunks
- Dedicated 2K EmissiveMap (Bamiyan_Food_Kebab_Skewers_Grill_EM.tif) for molten glowing coals at night!
- 5 flat steel skewers with brass ferrules, turned wooden handles, Voxel-Sculpted seared lamb chunks, grilled tomatoes & green chilies
- Sharp 2K Exploded High-to-Low PBR bake (BCR + NMO + EM) + Dirt DetailNormal + Day & Night Cycles HIP verification render.
"""
import os, sys, math, random
import numpy as np
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

NAME = "Bamiyan_Food_Kebab_Skewers_Grill"
PREFABS_FOOD = os.path.join(HD.PREFABS_PROPS, "Food")
OUT_PNG = r"C:\Users\nomisum\.gemini\antigravity\brain\89a38052-76fe-4c3b-9c64-9ce32327ce5f\prop_renders\kebab_grill_day_night.png"


def make_mangal_iron_mat(name="HP_MangalWeatheredIron"):
    """Weathered rusted & soot-blackened forged steel brazier with crisp pitting and dirt."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.8, 3.8, 3.8)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(os.path.join(PL.TEX_DIR, "Bamiyan_RustCoarse_BCR.tif"), check_existing=True)
    tb.projection = "BOX"
    tb.projection_blend = 0.35
    nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])

    # Blend dark forged iron with coarse rust patches
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 14.0
    n.inputs["Detail"].default_value = 10.0
    n.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    cm = nt.nodes.new("ShaderNodeMix")
    cm.data_type = "RGBA"
    cm.inputs[6].default_value = (0.06, 0.055, 0.055, 1.0)  # soot-blackened steel
    nt.links.new(n.outputs["Fac"], cm.inputs["Factor"])
    # Tint rust darker so it reads as heat-scorched iron + rust
    rmul = nt.nodes.new("ShaderNodeMix")
    rmul.data_type = "RGBA"
    rmul.blend_type = "MULTIPLY"
    rmul.inputs["Factor"].default_value = 1.0
    rmul.inputs[7].default_value = (0.42, 0.24, 0.16, 1.0)
    nt.links.new(tb.outputs["Color"], rmul.inputs[6])
    nt.links.new(rmul.outputs[2], cm.inputs[7])

    nt.links.new(PL._add_ao(nt, cm.outputs[2], dist=0.14, strength=0.72), bsdf.inputs["Base Color"])

    # Metallic: high on dark steel (0.82), lower on rust patches (0.28)
    mm = nt.nodes.new("ShaderNodeMapRange")
    mm.inputs["From Min"].default_value = 0.30
    mm.inputs["From Max"].default_value = 0.72
    mm.inputs["To Min"].default_value = 0.84
    mm.inputs["To Max"].default_value = 0.28
    nt.links.new(n.outputs["Fac"], mm.inputs["Value"])
    nt.links.new(mm.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness: 0.42 on worn steel -> 0.92 on rust/soot
    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.inputs["From Min"].default_value = 0.25
    rm.inputs["From Max"].default_value = 0.75
    rm.inputs["To Min"].default_value = 0.42
    rm.inputs["To Max"].default_value = 0.92
    nt.links.new(n.outputs["Fac"], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])

    # Sharp rust normal map
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(os.path.join(PL.TEX_DIR, "Bamiyan_RustCoarse_NMO.tif"), check_existing=True)
    tn.image.colorspace_settings.name = "Non-Color"
    tn.projection = "BOX"
    tn.projection_blend = 0.35
    nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], comb.inputs["Green"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.35
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_glowing_coal_mat(name="HP_GlowingCoal", hot_intensity=1.0):
    """Porous black/grey wood charcoal with glowing molten orange-red ember cracks for night-time emission!"""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    PL._wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], 0.92, spread=0.07, scale=48.0)

    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 44.0
    n.inputs["Detail"].default_value = 12.0
    n.inputs["Roughness"].default_value = 0.80
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    # Albedo: dark charcoal + white ash dusting on edges
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.015, 0.014, 0.014, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.28, 0.26, 0.24, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # Emissive glow concentrated in hot cracks & central bed (distance from (0,0,0.32))
    vd = nt.nodes.new("ShaderNodeVectorMath")
    vd.operation = "DISTANCE"
    vd.inputs[1].default_value = (0.0, 0.0, 0.32)
    nt.links.new(tc.outputs["Object"], vd.inputs[0])

    # Falloff from center of coal bed (0.0 at center -> 1.0 at edges)
    mr_d = nt.nodes.new("ShaderNodeMapRange")
    mr_d.inputs["From Min"].default_value = 0.05
    mr_d.inputs["From Max"].default_value = 0.34
    mr_d.inputs["To Min"].default_value = 1.0
    mr_d.inputs["To Max"].default_value = 0.15
    nt.links.new(vd.outputs["Value"], mr_d.inputs["Value"])

    # Voronoi cracks for glowing ember veins
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 58.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    em_ramp = nt.nodes.new("ShaderNodeValToRGB")
    em_ramp.color_ramp.elements[0].position = 0.00
    em_ramp.color_ramp.elements[0].color = (1.0, 0.42, 0.04, 1.0)   # bright molten orange-yellow crack
    em_ramp.color_ramp.elements[1].position = 0.26
    em_ramp.color_ramp.elements[1].color = (0.85, 0.10, 0.01, 1.0)  # deep glowing cherry red
    e2 = em_ramp.color_ramp.elements.new(0.46)
    e2.color = (0.0, 0.0, 0.0, 1.0)                                 # dark crust
    nt.links.new(vor.outputs["Distance"], em_ramp.inputs["Fac"])

    em_mul = nt.nodes.new("ShaderNodeMix")
    em_mul.data_type = "RGBA"
    em_mul.blend_type = "MULTIPLY"
    em_mul.inputs["Factor"].default_value = 1.0
    nt.links.new(em_ramp.outputs["Color"], em_mul.inputs[6])
    nt.links.new(mr_d.outputs["Result"], em_mul.inputs[7])
    nt.links.new(em_mul.outputs[2], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = hot_intensity

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.85
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


HD.clear_scene()
HD._setup_cycles_hip()
rng = random.Random(954)

m_iron = make_mangal_iron_mat("HP_MangalIron")
m_steel = PL.mat_metal_weathered("HP_SkewerSteel", (0.56, 0.57, 0.59), (0.22, 0.23, 0.24), 0.22, 0.44, 0.92, 62.0, 0.24)
m_brass = PL.mat_metal_weathered("HP_BrassFerrule", (0.70, 0.50, 0.18), (0.28, 0.18, 0.06), 0.22, 0.42, 0.92, 60.0, 0.22)
m_wood = PL.mat_pbr_tex("HP_HandleWood", "Bamiyan_WeatheredPlanks", (0.66, 0.48, 0.30), 0.76, 0.0, 4.5, 1.2)
m_ember_bed = make_glowing_coal_mat("HP_EmberBed", hot_intensity=1.0)
m_coal = make_glowing_coal_mat("HP_GlowingCoal", hot_intensity=1.0)
m_meat = PL.mat_food_meat("HP_KebabLamb")
m_tom = PL.mat_food_organic("HP_GrilledTomato", (0.42, 0.04, 0.02), (0.82, 0.12, 0.04), 0.24, 42.0, 0.35)
m_chili = PL.mat_food_organic("HP_GreenChili", (0.04, 0.22, 0.03), (0.18, 0.44, 0.07), 0.28, 38.0, 0.30)

comps = []

# 1. Detailed riveted Afghan Mangal Brazier (trough + rolled rim + corner brackets + rivets + side handles + lower shelf)
bm_gr = bmesh.new()
# Solid floor plate (top at z = 0.310)
HD.add_hd_box(bm_gr, 0.0, 0.0, 0.300, 0.72, 0.32, 0.020, 0, cuts=2, bevel=0.003)
# Front/back & left/right walls (z = 0.30 to 0.435)
for sy in (-0.152, 0.152):
    HD.add_hd_box(bm_gr, 0.0, sy, 0.368, 0.72, 0.016, 0.136, 0, cuts=4, bevel=0.003, disp=0.0020, seed=int((sy + 1) * 50))
    # Rolled top rim lip
    HD.add_hd_box(bm_gr, 0.0, sy * 1.03, 0.436, 0.74, 0.026, 0.012, 0, cuts=1, bevel=0.003)
    # 5 draft vent reinforcement ribs along lower side
    for vx in (-0.24, -0.12, 0.0, 0.12, 0.24):
        HD.add_hd_box(bm_gr, vx, sy * 1.06, 0.338, 0.026, 0.006, 0.028, 0, cuts=0, bevel=0.001)
for sx in (-0.352, 0.352):
    HD.add_hd_box(bm_gr, sx, 0.0, 0.368, 0.016, 0.32, 0.136, 0, cuts=4, bevel=0.003, disp=0.0020, seed=int((sx + 2) * 50))
    HD.add_hd_box(bm_gr, sx * 1.02, 0.0, 0.436, 0.026, 0.33, 0.012, 0, cuts=1, bevel=0.003)
    # Forged side carrying handles
    HD.add_hd_tire(bm_gr, sx * 1.09, 0.0, 0.382, 0.036, 0.007, rot=(1.57, 0.25 * (1 if sx > 0 else -1), 1.57), mat_idx=0)
# 4 sturdy steel angle legs + lower cross-frame + lower ash/utensil shelf (z = 0.11)
for lx in (-0.332, 0.332):
    for ly in (-0.136, 0.136):
        HD.add_hd_box(bm_gr, lx, ly, 0.155, 0.026, 0.026, 0.310, 0, cuts=1, bevel=0.003)
        # Corner rivet studs
        for rz in (0.335, 0.405):
            HD.add_rock(bm_gr, lx * 1.045, ly * 1.08, rz, 0.007, 0.007, 0.007, 0, detail=1, angular=0.1, seed=rz * 10)
    HD.add_hd_box(bm_gr, lx, 0.0, 0.11, 0.018, 0.28, 0.018, 0, cuts=1, bevel=0.002)
HD.add_hd_box(bm_gr, 0.0, 0.0, 0.11, 0.66, 0.26, 0.012, 0, cuts=2, bevel=0.002)
comps.append((PL.bmesh_to_obj("Brazier", bm_gr, [m_iron]), None, 0.005))

# 2. ZERO-FLOATING Voxel-Sculpted ash & glowing ember base bed (seated solidly from z=0.304 into floor!)
bm_bed = bmesh.new()
HD.add_hd_box(bm_bed, 0.0, 0.0, 0.322, 0.67, 0.275, 0.036, 0, cuts=4, bevel=0.012)
ob_bed = PL.make_voxel_from_bmesh("EmberBaseBed", bm_bed, voxel=0.007, disp_macro=0.012, disp_micro=0.004, seed=955, mat=m_ember_bed)
# Clamp bottom vertices cleanly to z=0.305 so it never pokes below the trough bottom (z=0.290) and never floats above z=0.310!
for v in ob_bed.data.vertices:
    if v.co.z < 0.306:
        v.co.z = 0.306
comps.append((ob_bed, 1600, 0.014))

# 3. 65 dense angular charcoal & glowing ember chunks embedded DIRECTLY into the ash bed (z=0.324..0.346 -> ZERO floating!)
bm_c = bmesh.new()
for k in range(65):
    cx = rng.uniform(-0.31, 0.31)
    cy = rng.uniform(-0.118, 0.118)
    cz = rng.uniform(0.324, 0.346)
    HD.add_rock(bm_c, cx, cy, cz,
                rng.uniform(0.018, 0.036), rng.uniform(0.014, 0.028), rng.uniform(0.012, 0.022),
                mat_idx=0, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                detail=2, angular=0.45, seed=k * 3.1)
comps.append((PL.bmesh_to_obj("GlowingCoals", bm_c, [m_coal]), None, 0.006))

# 4. 5 Flat steel skewers + brass ferrules + turned wooden handles resting solidly on rolled rim (z = 0.446)
bm_sk = bmesh.new()
for i in range(5):
    sx = -0.24 + i * 0.12
    HD.add_hd_box(bm_sk, sx, 0.03, 0.446, 0.010, 0.46, 0.0038, 0, cuts=1, bevel=0.001)
    # Brass ferrule collar
    HD.add_cyl(bm_sk, (sx, -0.205, 0.446), (sx, -0.185, 0.446), 0.0115, 0.0115, 14, 1, cap=True)
    # Turned wooden handle
    HD.add_cyl(bm_sk, (sx, -0.305, 0.446), (sx, -0.205, 0.446), 0.014, 0.011, 14, 2, cap=True)
comps.append((PL.bmesh_to_obj("Skewers", bm_sk, [m_steel, m_brass, m_wood]), None, 0.004))

# 5. Voxel-Sculpted seared lamb kebab chunks + grilled tomatoes + green chilies on the 5 skewers!
bm_kb = bmesh.new()
for i in range(5):
    sx = -0.24 + i * 0.12
    for p in range(4):
        py = -0.095 + p * 0.066
        HD.add_rock(bm_kb, sx, py, 0.447, 0.025, 0.027, 0.022, 0,
                    rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                    detail=3, angular=0.34, seed=i * 10 + p)
    # Grilled crimson tomato on rear end of alternating skewers, green chili on others
    if i % 2 == 0:
        HD.add_rock(bm_kb, sx, 0.155, 0.448, 0.022, 0.020, 0.020, 1, detail=3, angular=0.10, seed=i + 40)
    else:
        HD.add_cyl(bm_kb, (sx, 0.135, 0.447), (sx + 0.008, 0.205, 0.449), 0.010, 0.004, 10, 2, cap=True)
comps.append((PL.bmesh_to_obj("KebabMeatAndVeg", bm_kb, [m_meat, m_tom, m_chili]), None, 0.006))

bm_col = bmesh.new()
HD.add_hd_box(bm_col, 0, 0, 0.24, 0.80, 0.54, 0.48, 0, cuts=0, bevel=0)

# Custom bake: BCR + NMO + EM (EmissiveMap for glowing coals at night!)
# First run standard photogram bake (BCR + NMO + FBX + .et)
# Wait: we also want EM baked on the exact same UV layout, so let's bake EM right after UV unwrap or via a small extension!
# Let's bake EM cleanly by passing a quick helper right here using the same UV-unwrapped pairs:
res = 2048
pairs = []
all_hp_mats = []
for item in comps:
    hp_ob, target_tris, cage = item
    for m in hp_ob.data.materials:
        if m:
            all_hp_mats.append(m)
    lp_ob = hp_ob.copy()
    lp_ob.data = hp_ob.data.copy()
    lp_ob.name = hp_ob.name + "_LP"
    bpy.context.scene.collection.objects.link(lp_ob)
    if target_tris is not None and len(lp_ob.data.polygons) > target_tris:
        bpy.ops.object.select_all(action="DESELECT")
        lp_ob.select_set(True)
        bpy.context.view_layer.objects.active = lp_ob
        dec = lp_ob.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = target_tris / len(lp_ob.data.polygons)
        bpy.ops.object.modifier_apply(modifier="Decimate")
    bpy.ops.object.select_all(action="DESELECT")
    lp_ob.select_set(True)
    bpy.context.view_layer.objects.active = lp_ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    pairs.append((hp_ob, lp_ob, cage))

bpy.ops.object.select_all(action="DESELECT")
for _, lp_ob, _ in pairs:
    lp_ob.select_set(True)
bpy.context.view_layer.objects.active = pairs[0][1]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(55.0), island_margin=0.004, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")

bcr_img = bpy.data.images.new(NAME + "_BCR", width=res, height=res, alpha=True)
nrm_img = bpy.data.images.new(NAME + "_NRM", width=res, height=res, alpha=False)
rgh_img = bpy.data.images.new(NAME + "_RGH", width=res, height=res, alpha=False)
met_img = bpy.data.images.new(NAME + "_MET", width=res, height=res, alpha=False)
ao_img  = bpy.data.images.new(NAME + "_AO",  width=res, height=res, alpha=False)
em_img  = bpy.data.images.new(NAME + "_EM",  width=res, height=res, alpha=False)
for im in (nrm_img, rgh_img, met_img, ao_img):
    im.colorspace_settings.name = "Non-Color"

lp_mat = bpy.data.materials.new(NAME + "_Baked")
lp_mat.use_nodes = True
lnt = lp_mat.node_tree
bake_node = lnt.nodes.new("ShaderNodeTexImage")
bake_node.image = bcr_img
lnt.nodes.active = bake_node
bake_node.select = True
for _, lp_ob, _ in pairs:
    lp_ob.data.materials.clear()
    lp_ob.data.materials.append(lp_mat)

for idx, (hp_ob, lp_ob, _) in enumerate(pairs):
    hp_ob.location.x = idx * 3.0
    lp_ob.location.x = idx * 3.0

sc = bpy.context.scene
sc.cycles.samples = 16
sc.render.bake.use_selected_to_active = True
sc.render.bake.margin = 6

def _run(btype, img):
    bake_node.image = img
    sc.cycles.bake_type = btype
    if btype == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
    for idx, (hp_ob, lp_ob, c) in enumerate(pairs):
        sc.render.bake.use_clear = (idx == 0)
        sc.render.bake.cage_extrusion = c
        sc.render.bake.max_ray_distance = c * 2.2
        bpy.ops.object.select_all(action="DESELECT")
        hp_ob.select_set(True)
        lp_ob.select_set(True)
        bpy.context.view_layer.objects.active = lp_ob
        bpy.ops.object.bake(type=btype)

# 1. True Emission-routed Base Color
s_bc = PL._switch_mats_to_input_emission(all_hp_mats, "Base Color")
_run("EMIT", bcr_img)
PL._restore_mats(s_bc)

# 2. Normal, Roughness & Real Ambient Occlusion (drives Enfusion CavityFromAO!)
_run("NORMAL", nrm_img)
_run("ROUGHNESS", rgh_img)
_run("AO", ao_img)

# 3. True Emission-routed Metallic
s_met = PL._switch_mats_to_metallic(all_hp_mats)
_run("EMIT", met_img)
PL._restore_mats(s_met)

# 4. Real Emissive pass (ONLY glowing coals & ember bed emit!)
_run("EMIT", em_img)

# Pack BCR (RGB + A=Roughness), NMO (RG=DirectX Normal, B=Metallic, A=Real Baked AO), EM (RGB Emissive)
bcr_px = np.array(bcr_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
nrm_px = np.array(nrm_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
rgh = np.array(rgh_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
met = np.array(met_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
ao_ = np.array(ao_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]

bcr_px[:, :, 3] = np.clip(rgh, 0.16, 0.98)
bcr_img.pixels.foreach_set(bcr_px.ravel())
bcr_path = os.path.join(PL.BAKED_TEX_DIR, NAME + "_BCR.tif")
bcr_img.filepath_raw = bcr_path; bcr_img.file_format = "TIFF"; bcr_img.save()

nrm_px[:, :, 1] = 1.0 - nrm_px[:, :, 1]
nrm_px[:, :, 2] = np.clip(met, 0.0, 0.95)
nrm_px[:, :, 3] = np.clip(ao_, 0.15, 1.0)
nmo_img = bpy.data.images.new(NAME + "_NMO", width=res, height=res, alpha=True)
nmo_img.colorspace_settings.name = "Non-Color"
nmo_img.pixels.foreach_set(nrm_px.ravel())
nmo_path = os.path.join(PL.BAKED_TEX_DIR, NAME + "_NMO.tif")
nmo_img.filepath_raw = nmo_path; nmo_img.file_format = "TIFF"; nmo_img.save()

em_path = os.path.join(PL.BAKED_TEX_DIR, NAME + "_EM.tif")
em_img.filepath_raw = em_path; em_img.file_format = "TIFF"; em_img.save()

# Un-explode, remove HP, join LP -> LOD0, export FBX
for hp_ob, lp_ob, _ in pairs:
    lp_ob.location.x = 0.0
    bpy.data.objects.remove(hp_ob, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
for _, lp_ob, _ in pairs:
    lp_ob.select_set(True)
bpy.context.view_layer.objects.active = pairs[0][1]
bpy.ops.object.join()
lp = bpy.context.active_object
lp.name = NAME + "_LOD0"

bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
me_col = bpy.data.meshes.new("UTM_" + NAME)
bm_col.to_mesh(me_col); bm_col.free()
me_col.materials.append(bpy.data.materials.new("Bamiyan_Mudbrick"))
ob_col = bpy.data.objects.new("UTM_" + NAME, me_col)
bpy.context.scene.collection.objects.link(ob_col)

bpy.ops.object.select_all(action="DESELECT")
lp.select_set(True); ob_col.select_set(True)
bpy.context.view_layer.objects.active = lp
fbx_path = os.path.join(PL.ASSETS_DIR, NAME + ".fbx")
bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, object_types={"MESH"},
                         mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
print(f"EXPORTED HERO KEBAB GRILL: tris={len(lp.data.polygons)} -> {fbx_path}")

# Update Bamiyan_Food_Kebab_Skewers_Grill_Baked.emat with Dirt DetailNormal + Glowing Night EmissiveMap!
emat_path = os.path.join(PL.DATA_DIR, NAME + "_Baked.emat")
# Preserve existing BCR/NMO GUIDs from .edds.meta if present
import re
def _meta_ref(tex_name):
    mp = os.path.join(PL.BAKED_TEX_DIR, tex_name + ".edds.meta")
    if os.path.exists(mp):
        m = re.search(r'Name\s+"(\{[0-9A-Fa-f]+\}[^"]+)"', open(mp, encoding="utf-8").read())
        if m:
            return m.group(1)
    return f"{{{HD.guid(tex_name + '.edds')}}}Assets/Props/Bamiyan/Textures/Baked/{tex_name}.edds"

bcr_ref = _meta_ref(NAME + "_BCR")
nmo_ref = _meta_ref(NAME + "_NMO")
em_ref  = _meta_ref(NAME + "_EM")
d_uv_guid = HD.guid("dirtuv." + NAME + "_Baked")
emat_txt = f"""MatPBRBasic {{
 Color 1 1 1 1
 MetalnessScale 1.0
 RoughnessScale 1.0
 NormalPower 1.35
 BCRMap "{bcr_ref}"
 NMOMap "{nmo_ref}"
 Emissive 1 0.30 0.05 1
 EmissiveLV 6.5
 EmissiveMap "{em_ref}"
 ApplyAlbedoToEmissive 0
 CavityFromAO 1
 DetailNormalPower 0.35
 DetailNormalMap "{{96EF3CD8C8E643BA}}Assets/_SharedData/Dirt/ST_Mud_01_NMO.edds"
 DetailNormalMapUVTransform MatUVTransform "{{{d_uv_guid}}}" {{
  TilingU 10
  TilingV 10
 }}
}}
"""
with open(emat_path, "w", newline="\n", encoding="utf-8") as f:
    f.write(emat_txt)

# Render DAY & NIGHT side-by-side verification shot!
bpy.data.objects.remove(ob_col, do_unlink=True)
lnt.nodes.clear()
out = lnt.nodes.new("ShaderNodeOutputMaterial")
bsdf = lnt.nodes.new("ShaderNodeBsdfPrincipled")
lnt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
tb = lnt.nodes.new("ShaderNodeTexImage"); tb.image = bpy.data.images.load(bcr_path, check_existing=False)
lnt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
lnt.links.new(tb.outputs["Alpha"], bsdf.inputs["Roughness"])
tn = lnt.nodes.new("ShaderNodeTexImage"); tn.image = bpy.data.images.load(nmo_path, check_existing=False); tn.image.colorspace_settings.name = "Non-Color"
sep = lnt.nodes.new("ShaderNodeSeparateColor"); comb = lnt.nodes.new("ShaderNodeCombineColor"); comb.inputs["Blue"].default_value = 1.0
inv_g = lnt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
lnt.links.new(tn.outputs["Color"], sep.inputs["Color"])
lnt.links.new(sep.outputs["Red"], comb.inputs["Red"])
lnt.links.new(sep.outputs["Green"], inv_g.inputs[1]); lnt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
lnt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
nm = lnt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.2
lnt.links.new(comb.outputs["Color"], nm.inputs["Color"]); lnt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
te = lnt.nodes.new("ShaderNodeTexImage"); te.image = bpy.data.images.load(em_path, check_existing=False)
lnt.links.new(te.outputs["Color"], bsdf.inputs["Emission Color"])
bsdf.inputs["Emission Strength"].default_value = 7.5

bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, -0.002))
gnd = bpy.context.active_object
gnd.data.materials.append(PL.mat_pbr_tex("EnvGround", "Bamiyan_ClayPlaster", (0.84, 0.76, 0.66), 0.94, 0.0, 1.8))

w = bpy.data.worlds.new("SunWorld"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
sky = w.node_tree.nodes.new("ShaderNodeTexSky"); sky.sky_type = "NISHITA"; sky.sun_elevation = math.radians(36.0)
w.node_tree.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.14

sd = bpy.data.lights.new("Sun", "SUN"); sd.energy = 3.2; sd.color = (1.0, 0.95, 0.86); sd.angle = math.radians(1.2)
so = bpy.data.objects.new("Sun", sd); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(48), math.radians(16), math.radians(42))

cd = bpy.data.cameras.new("Cam"); cd.lens = 50
co = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(co)
co.location = Vector((0.52, -0.92, 0.74))
co.rotation_euler = (Vector((0.0, 0.0, 0.30)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = co; sc.cycles.samples = 36; sc.cycles.use_denoising = True
sc.render.resolution_x = 800; sc.render.resolution_y = 600

os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
p_day = OUT_PNG.replace(".png", "_day.png")
p_ngt = OUT_PNG.replace(".png", "_night.png")
sc.render.filepath = p_day; bpy.ops.render.render(write_still=True)

# Night shot: dim moonlight so glowing coals pop!
bg.inputs[1].default_value = 0.006
sd.energy = 0.08; sd.color = (0.55, 0.68, 1.0)
sc.render.filepath = p_ngt; bpy.ops.render.render(write_still=True)

# Combine Day + Night side by side
im1 = bpy.data.images.load(p_day); im2 = bpy.data.images.load(p_ngt)
p1 = np.array(im1.pixels[:], dtype=np.float32).reshape(600, 800, 4)
p2 = np.array(im2.pixels[:], dtype=np.float32).reshape(600, 800, 4)
comb_px = np.concatenate([p1, p2], axis=1)
gi = bpy.data.images.new("DayNight", width=1600, height=600, alpha=True)
gi.pixels.foreach_set(comb_px.ravel()); gi.filepath_raw = OUT_PNG; gi.file_format = "PNG"; gi.save()
print("RENDERED_KEBAB_DAY_NIGHT", OUT_PNG)
