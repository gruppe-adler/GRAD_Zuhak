"""Photogrammetry-grade High-Poly -> Low-Poly builder for Bamiyan_CookingPot_StoneFire (Degdan) & Standalone Modular Child Props:
- Splits the cooking pot assembly into 7 standalone, origin-centered (0, 0, 0) (`z_min = 0.0`) `.fbx` + `.xob.meta` + `.et` assets:
    1. Bamiyan_CookingPot_StoneFire (6 sculpted soot-blackened hearth stones + granular 3D ash clumps + 45 charcoal chunks + firebed twigs)
    2. Bamiyan_CookingPot_Deg       (48-seg hand-hammered sooty aluminum cooking pot with riveted loop handles, local origin at bottom center)
    3. Bamiyan_CookingPot_Spoon     (Carved wooden cooking spoon centered at (0,0,0), assigned full-res 2K `Bamiyan_Wood.emat` with grain-aligned UVs)
    4. Bamiyan_CookingPot_Kettle    (48-seg sooty aluminum Chayjosh tea kettle centered at (0,0,0), `z_min = 0.0`)
    5. Bamiyan_CookingPot_Basin     (48-seg shallow weathered metal basin centered at (0,0,0), `z_min = 0.0`)
    6. Bamiyan_CookingPot_DungCake  (Single hand-patted straw dung cake Tappi centered at (0,0,0), `z_min = 0.0`, full-res 2K `Bamiyan_Straw.emat`)
    7. Bamiyan_CookingPot_Kindling  (Single dense desert-scrub brushwood bundle centered at (0,0,0), `z_min = 0.0`, full-res 2K `Bamiyan_Chaikhana_Canopy_Baked.emat`)
- Jointly UV-unwraps and exploded-bakes ONLY the 4 sooty stone/metal meshes into the registered 2048x2048 `Bamiyan_CookingPot_StoneFire_BCR.tif` + `_NMO.tif`
  (preserving all registered `.edds.meta` and `.emat` GUIDs with higher texel density!).
- Composes all 7 assets inside `Prefabs/Props/Bamiyan/Bamiyan_CookingPot_StoneFire.et` as child `GenericEntity` blocks with exact Enfusion `coords` and `angles`.
- Renders both overview (`bamiyan_cooking_pot_photogram.png`) and 35cm first-person close-up (`bamiyan_cooking_pot_closeup.png`) of the composed prefab scene.
"""
import os, sys, math, random, re
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD
import bamiyan_photogram_lib as PL

ASSETS_DIR = HD.ASSETS_DIR
DATA_DIR = HD.DATA_DIR
TEX_DIR = HD.TEX_DIR
BAKED_TEX_DIR = HD.BAKED_TEX_DIR
CAVE_TEX_DIR = HD.CAVE_TEX_DIR
PREFABS_PROPS = HD.PREFABS_PROPS

RENDER_OVERVIEW = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_cooking_pot_photogram.png"
RENDER_CLOSEUP  = r"C:\Users\nomisum\.gemini\antigravity\brain\120bbf9b-a302-4aad-86cf-4ca9143a5793\prop_renders\bamiyan_cooking_pot_closeup.png"

EMAT_REFS = {
    "Bamiyan_CookingPot_StoneFire_Baked": "{B9231B970431002A}Assets/Props/Bamiyan/Data/Bamiyan_CookingPot_StoneFire_Baked.emat",
    "Bamiyan_Wood":                       "{1B8A7F538A72A24D}Assets/Props/Bamiyan/Data/Bamiyan_Wood.emat",
    "Bamiyan_Straw":                      "{B0801486ABB7608F}Assets/Props/Bamiyan/Data/Bamiyan_Straw.emat",
    "Bamiyan_Chaikhana_Canopy_Baked":     "{189BABBB98262638}Assets/Props/Bamiyan/Data/Bamiyan_Chaikhana_Canopy_Baked.emat",
}

GAMEMAT_REFS = {
    "stone":     "{D745FD8FC67DB26A}Common/Materials/Game/stone.gamemat",
    "metal":     "{96BE4D22E5F37E32}Common/Materials/Game/metal.gamemat",
    "wood":      "{B8F2C38B26E19C0C}Common/Materials/Game/wood.gamemat",
    "grass_dry": "{8DE3F38D55B5CAB4}Common/Materials/Game/grass_dry.gamemat",
}


def make_photogram_stone(name, loc, dims, rot=(0, 0, 0), voxel=0.0055, seed=1, mat=None):
    """Creates a true high-poly sculpted sandstone/mudbrick block via Voxel Remesh + 2-stage 3D Displace."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = dims
    bpy.ops.object.transform_apply(scale=True)

    bev = ob.modifiers.new("Bevel", "BEVEL")
    bev.width = min(dims) * 0.14
    bev.segments = 2

    rem = ob.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.use_smooth_shade = True

    t1 = bpy.data.textures.new(name + "_T1", type="CLOUDS")
    t1.noise_scale = 0.12 + (seed % 5) * 0.015
    t1.noise_depth = 4
    d1 = ob.modifiers.new("DispMacro", "DISPLACE")
    d1.texture = t1
    d1.texture_coords = "OBJECT"
    d1.strength = 0.026

    t2 = bpy.data.textures.new(name + "_T2", type="VORONOI")
    t2.noise_scale = 0.030
    t2.distance_metric = "DISTANCE_SQUARED"
    d2 = ob.modifiers.new("DispMicro", "DISPLACE")
    d2.texture = t2
    d2.texture_coords = "OBJECT"
    d2.strength = 0.0065

    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)

    me = ob.data
    zs = [v.co.z for v in me.vertices]
    z_min = min(zs)
    for v in me.vertices:
        if v.co.z < z_min + 0.012:
            v.co.z = z_min + (v.co.z - z_min) * 0.25

    ob.rotation_euler = rot
    ob.location = loc
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for p in ob.data.polygons:
        p.use_smooth = True
    if mat:
        ob.data.materials.append(mat)
    return ob


def add_branching_twig(bm, p0, direction, length, r0, depth, rng, mat_idx):
    """Recursive branching thin desert scrub brushwood twig."""
    if depth <= 0 or length < 0.014 or r0 < 0.0010:
        return
    segs = 4
    cur = Vector(p0)
    d = Vector(direction).normalized()
    for s in range(segs):
        t0, t1 = s / segs, (s + 1) / segs
        d = (d + Vector((rng.uniform(-0.34, 0.34), rng.uniform(-0.34, 0.34), rng.uniform(-0.14, 0.24)))).normalized()
        nxt = cur + d * (length / segs)
        if nxt.z < 0.004:
            nxt.z = 0.004
        ra = r0 * (1.0 - 0.38 * t0)
        rb = r0 * (1.0 - 0.38 * t1)
        HD.add_cyl(bm, cur, nxt, ra, rb, segs=5, mat_idx=mat_idx, cap=(s == segs - 1))
        if s >= 1 and rng.random() < 0.72:
            side = (d + Vector((rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), rng.uniform(0.0, 0.55)))).normalized()
            add_branching_twig(bm, nxt, side, length * rng.uniform(0.42, 0.68), rb * 0.70, depth - 1, rng, mat_idx)
        cur = nxt


def add_curved_spout(bm, pts, r0, r1, segs=16, mat_idx=0):
    """Smooth curved tubular spout along a polyline."""
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        if i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == len(pts) - 1:
            t = (p - Vector(pts[i - 1])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((0, 1, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        r = r0 + (r1 - r0) * (i / max(1, len(pts) - 1))
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            co = p + (u * math.cos(a) + v * math.sin(a)) * r
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for i in range(len(rings) - 1):
        rA, rB = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))
            f.material_index = mat_idx
            f.smooth = True
    tip_c = Vector(pts[-1]) - (Vector(pts[-1]) - Vector(pts[-2])).normalized() * 0.008
    vc = bm.verts.new(tip_c)
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((rings[-1][s], rings[-1][sn], vc))
        f.material_index = mat_idx
        f.smooth = True


# ---------------------------------------------------------------------------------------------------------------------
# Photorealistic Cycles Shaders (ALL use TexCoord->Object so they are 100% invariant to exploded bake offsets!)

def make_stone_soot_mat(name="HP_HearthStone"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.93
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.6, 2.6, 2.6)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    img_b = bpy.data.images.load(os.path.join(CAVE_TEX_DIR, "Cave_Sandstone_BCR.tif"), check_existing=True)
    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = img_b
    tb.projection = "BOX"
    tb.projection_blend = 0.35
    nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])

    vec_dist = nt.nodes.new("ShaderNodeVectorMath")
    vec_dist.operation = "DISTANCE"
    vec_dist.inputs[1].default_value = (0.0, 0.0, 0.12)
    nt.links.new(tc.outputs["Object"], vec_dist.inputs[0])

    n_soot = nt.nodes.new("ShaderNodeTexNoise")
    n_soot.inputs["Scale"].default_value = 10.0
    n_soot.inputs["Detail"].default_value = 10.0
    nt.links.new(tc.outputs["Object"], n_soot.inputs["Vector"])

    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = "MULTIPLY"
    mul_n.inputs[1].default_value = 0.11
    nt.links.new(n_soot.outputs["Fac"], mul_n.inputs[0])

    add_n = nt.nodes.new("ShaderNodeMath")
    add_n.operation = "ADD"
    nt.links.new(vec_dist.outputs["Value"], add_n.inputs[0])
    nt.links.new(mul_n.outputs["Value"], add_n.inputs[1])

    soot_ramp = nt.nodes.new("ShaderNodeValToRGB")
    soot_ramp.color_ramp.elements[0].position = 0.17
    soot_ramp.color_ramp.elements[0].color = (0.035, 0.033, 0.030, 1.0)
    soot_ramp.color_ramp.elements[1].position = 0.33
    soot_ramp.color_ramp.elements[1].color = (0.96, 0.90, 0.78, 1.0)
    nt.links.new(add_n.outputs["Value"], soot_ramp.inputs["Fac"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(tb.outputs["Color"], mix.inputs[6])
    nt.links.new(soot_ramp.outputs["Color"], mix.inputs[7])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.16
    ao_m = nt.nodes.new("ShaderNodeMix")
    ao_m.data_type = "RGBA"
    ao_m.blend_type = "MULTIPLY"
    ao_m.inputs["Factor"].default_value = 0.72
    nt.links.new(mix.outputs[2], ao_m.inputs[6])
    nt.links.new(ao.outputs["AO"], ao_m.inputs[7])
    nt.links.new(ao_m.outputs[2], bsdf.inputs["Base Color"])

    img_n = bpy.data.images.load(os.path.join(CAVE_TEX_DIR, "Cave_Sandstone_NMO.tif"), check_existing=True)
    img_n.colorspace_settings.name = "Non-Color"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = img_n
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
    nm.inputs["Strength"].default_value = 1.25
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_sooty_aluminum_mat(name="HP_SootyAluminum", z_soot_lo=0.075, z_soot_hi=0.20, base_met=0.88):
    """Heavily wood-smoke-blackened Afghan aluminum (Deg / Chayjosh / Basin) with brushed metallic rim."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep_z = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep_z.inputs["Vector"])

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 10.0
    n1.inputs["Detail"].default_value = 10.0
    n1.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    n_mul = nt.nodes.new("ShaderNodeMath")
    n_mul.operation = "MULTIPLY"
    n_mul.inputs[1].default_value = 0.11
    nt.links.new(n1.outputs["Fac"], n_mul.inputs[0])

    z_add = nt.nodes.new("ShaderNodeMath")
    z_add.operation = "ADD"
    nt.links.new(sep_z.outputs["Z"], z_add.inputs[0])
    nt.links.new(n_mul.outputs["Value"], z_add.inputs[1])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = z_soot_lo
    map_r.inputs["From Max"].default_value = z_soot_hi
    nt.links.new(z_add.outputs["Value"], map_r.inputs["Value"])

    n_sc = nt.nodes.new("ShaderNodeTexNoise")
    n_sc.inputs["Scale"].default_value = 42.0
    n_sc.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_sc.inputs["Vector"])

    al_col = nt.nodes.new("ShaderNodeValToRGB")
    al_col.color_ramp.elements[0].position = 0.25
    al_col.color_ramp.elements[0].color = (0.28, 0.29, 0.31, 1.0)
    al_col.color_ramp.elements[1].position = 0.78
    al_col.color_ramp.elements[1].color = (0.54, 0.56, 0.58, 1.0)
    nt.links.new(n_sc.outputs["Fac"], al_col.inputs["Fac"])

    col_mix = nt.nodes.new("ShaderNodeMix")
    col_mix.data_type = "RGBA"
    col_mix.inputs[6].default_value = (0.010, 0.010, 0.009, 1.0)
    nt.links.new(map_r.outputs["Result"], col_mix.inputs["Factor"])
    nt.links.new(al_col.outputs["Color"], col_mix.inputs[7])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.14
    ao_m = nt.nodes.new("ShaderNodeMix")
    ao_m.data_type = "RGBA"
    ao_m.blend_type = "MULTIPLY"
    ao_m.inputs["Factor"].default_value = 0.55
    nt.links.new(col_mix.outputs[2], ao_m.inputs[6])
    nt.links.new(ao.outputs["AO"], ao_m.inputs[7])
    nt.links.new(ao_m.outputs[2], bsdf.inputs["Base Color"])

    met_map = nt.nodes.new("ShaderNodeMapRange")
    met_map.inputs["To Min"].default_value = 0.02
    met_map.inputs["To Max"].default_value = base_met
    nt.links.new(map_r.outputs["Result"], met_map.inputs["Value"])
    nt.links.new(met_map.outputs["Result"], bsdf.inputs["Metallic"])

    rgh_map = nt.nodes.new("ShaderNodeMapRange")
    rgh_map.inputs["To Min"].default_value = 0.95
    rgh_map.inputs["To Max"].default_value = 0.34
    nt.links.new(map_r.outputs["Result"], rgh_map.inputs["Value"])
    nt.links.new(rgh_map.outputs["Result"], bsdf.inputs["Roughness"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 48.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_ash_charcoal_mat(name="HP_AshCharcoal", dark=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.96
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 42.0
    n.inputs["Detail"].default_value = 12.0
    n.inputs["Roughness"].default_value = 0.82
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    if dark:
        ramp.color_ramp.elements[0].position = 0.32
        ramp.color_ramp.elements[0].color = (0.012, 0.012, 0.012, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (0.11, 0.10, 0.095, 1.0)
    else:
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (0.10, 0.098, 0.095, 1.0)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (0.56, 0.54, 0.50, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.75
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_organic_pbr_mat(name, base_tex, tint, rough=0.88, scale=3.2):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(os.path.join(TEX_DIR, base_tex + "_BCR.tif"), check_existing=True)
    tb.projection = "BOX"
    tb.projection_blend = 0.35
    nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
    nt.links.new(tb.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(os.path.join(TEX_DIR, base_tex + "_NMO.tif"), check_existing=True)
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
    nm.inputs["Strength"].default_value = 1.2
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_uv_tileable_preview_mat(slot_name, tex_prefix, tint_srgb=(1.0, 1.0, 1.0), rough=0.88):
    """Creates a UV-mapped Cycles preview material wired directly to the 2048x2048 photo-scanned BCR/NMO .tif files."""
    mat = bpy.data.materials.new(slot_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(os.path.join(TEX_DIR, tex_prefix + "_BCR.tif"), check_existing=True)
    lin_tint = tuple((c ** 2.2) for c in tint_srgb) + (1.0,)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[7].default_value = lin_tint
    nt.links.new(tb.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(os.path.join(TEX_DIR, tex_prefix + "_NMO.tif"), check_existing=True)
    tn.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    nt.links.new(tn.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.25
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _switch_materials_to_input_emission(mats, input_name):
    saved = []
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not out or not bsdf:
            continue
        em = nt.nodes.new("ShaderNodeEmission")
        inp = bsdf.inputs[input_name]
        if inp.is_linked:
            nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
        else:
            v = inp.default_value
            em.inputs["Color"].default_value = (v, v, v, 1.0) if isinstance(v, float) else tuple(v)
        old_links = [(l.from_socket, l.to_socket) for l in out.inputs["Surface"].links]
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        saved.append((mat, em, old_links))
    return saved


def _restore_materials(saved):
    for mat, em, old_links in saved:
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out:
            for l in list(out.inputs["Surface"].links):
                nt.links.remove(l)
            for src, dst in old_links:
                nt.links.new(src, dst)
        nt.nodes.remove(em)


def export_standalone_prop(name, lp_ob, col_dims, col_center, slot_name, gamemat_key="stone", write_simple_et=True):
    """Exports `<name>.fbx` (`<name>_LOD0` + `UTM_<name>`), writes `.xob.meta`, and optionally writes standalone `.et` + `.et.meta`."""
    lp_ob.name = name + "_LOD0"
    lp_ob.location = Vector((0.0, 0.0, 0.0))
    lp_ob.rotation_euler = Euler((0.0, 0.0, 0.0))

    bm_col = bmesh.new()
    HD.add_hd_box(bm_col, col_center[0], col_center[1], col_center[2], col_dims[0], col_dims[1], col_dims[2], 0, cuts=0, bevel=0)
    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new(gamemat_key))
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    bpy.ops.object.select_all(action="DESELECT")
    lp_ob.select_set(True)
    ob_col.select_set(True)
    bpy.context.view_layer.objects.active = lp_ob
    fbx_path = os.path.join(ASSETS_DIR, name + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True, object_types={"MESH"},
        mesh_smooth_type="EDGE", add_leaf_bones=False, bake_anim=False, path_mode="AUTO"
    )
    bpy.data.objects.remove(ob_col, do_unlink=True)

    # Preserve existing XOB GUID if .xob.meta already exists
    xob_meta_p = os.path.join(ASSETS_DIR, name + ".xob.meta")
    xob_guid = None
    if os.path.exists(xob_meta_p):
        m = re.search(r'Name\s+"\{([0-9A-Fa-f]{16})\}', open(xob_meta_p, "r", encoding="utf-8").read())
        if m:
            xob_guid = m.group(1)
    if not xob_guid:
        xob_guid = HD.guid("xob." + name)

    emat_ref = EMAT_REFS[slot_name]
    gmat_ref = GAMEMAT_REFS[gamemat_key]
    ag = HD.guid(f"assign.{name}.{slot_name}")

    meta_txt = f"""MetaFileClass {{
 Name "{{{xob_guid}}}Assets/Props/Bamiyan/{name}.xob"
 Configurations {{
  FBXResourceClass PC {{
   MaterialAssigns {{
     MaterialAssignClass "{{{ag}}}" {{
      SourceMaterial "{slot_name}"
      AssignedMaterial "{emat_ref}"
     }}
   }}
   MeshParams {{
    MeshParam {name} {{
    }}
   }}
   GeometryParams {{
    GeometryParam UTM_{name} {{
     SurfaceProperties {{
      "{gmat_ref}"
     }}
     Mass 0
     Margin 0
    }}
   }}
   Common TXOCommonClass "{{{HD.guid(name + '.txo.pc')}}}" : "{{0877E7C4BB2B2C9A}}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {{
   }}
   ApplicationVendor "Blender Foundation"
   ApplicationName "Blender (stable FBX IO)"
   ApplicationVersion "4.5.14 LTS"
  }}
  FBXResourceClass XBOX_ONE : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.xb1')}}}" : "{{9D5B6207F7628CE2}}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass XBOX_SERIES : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.xbs')}}}" : "{{DD9F02115C764647}}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS4 : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.ps4')}}}" : "{{53EC476BC921D99A}}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS5 : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.ps5')}}}" : "{{F62AA8E7B8EA9D26}}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass HEADLESS : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.hl')}}}" : "{{3A5B3356978039E8}}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass Xbox : PC {{
   Common TXOCommonClass "{{{HD.guid(name + '.txo.xb')}}}" {{
   }}
  }}
 }}
}}
"""
    with open(xob_meta_p, "w", newline="\n", encoding="utf-8") as f:
        f.write(meta_txt)

    et_path = os.path.join(PREFABS_PROPS, name + ".et")
    et_meta_p = et_path + ".meta"
    et_guid = None
    if os.path.exists(et_meta_p):
        m = re.search(r'Name\s+"\{([0-9A-Fa-f]{16})\}', open(et_meta_p, "r", encoding="utf-8").read())
        if m:
            et_guid = m.group(1)
    if not et_guid:
        et_guid = HD.guid(name + ".et")

    if write_simple_et:
        et_txt = f"""GenericEntity {{
 ID "{HD.guid(name + '.id')}"
 components {{
  MeshObject "{{{HD.guid(name + '.mesh')}}}" {{
   Object "{{{xob_guid}}}Assets/Props/Bamiyan/{name}.xob"
  }}
  RigidBody "{{{HD.guid(name + '.body')}}}" {{
   LayerPreset "PropFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
"""
        with open(et_path, "w", newline="\n", encoding="utf-8") as f:
            f.write(et_txt)
        if not os.path.exists(et_meta_p):
            with open(et_meta_p, "w", newline="\n", encoding="utf-8") as f:
                f.write(HD.meta_text(et_guid, f"Prefabs/Props/Bamiyan/{name}.et", "EntityTemplateResourceClass"))

    print(f"EXPORTED STANDALONE {name}: {len(lp_ob.data.polygons)} tris -> {fbx_path} (xob={xob_guid}, et={et_guid})", flush=True)
    return xob_guid, et_guid


# ---------------------------------------------------------------------------------------------------------------------
# Build All 7 Standalone Origin-Centered Components

ROOT_NAME = "Bamiyan_CookingPot_StoneFire"
HD.clear_scene()
HD._setup_cycles_hip()
rng = random.Random(999)

m_stone  = make_stone_soot_mat("HP_HearthStone")
m_pot    = make_sooty_aluminum_mat("HP_PotMetal",    z_soot_lo=0.075, z_soot_hi=0.200, base_met=0.90)
m_kettle = make_sooty_aluminum_mat("HP_KettleMetal", z_soot_lo=0.055, z_soot_hi=0.175, base_met=0.88)
m_basin  = make_sooty_aluminum_mat("HP_BasinMetal",  z_soot_lo=-0.05, z_soot_hi=0.030, base_met=0.82)
m_ash    = make_ash_charcoal_mat("HP_WoodAsh", dark=False)
m_coal   = make_ash_charcoal_mat("HP_Charcoal", dark=True)
m_scrub  = make_organic_pbr_mat("HP_Scrub", "Bamiyan_PoplarBark", (0.78, 0.70, 0.56), 0.92, 5.0)
all_hp_mats = [m_stone, m_pot, m_kettle, m_basin, m_ash, m_coal, m_scrub]

# ---------------------------------------------------------------------------------------------------------------------
# A) 4 Baked Sooty Stone/Metal Components (each built centered at its own local (0, 0, 0), z_min = 0.0!)

# 1. Bamiyan_CookingPot_StoneFire (6 hearth stones + 3D ash clumps + 45 charcoal chunks + firebed twigs under pot)
hearth_subpairs = []
stone_specs = [
    ("St_L1", (-0.23, 0.00, 0.062), (0.20, 0.28, 0.125), (0.02, -0.02, 0.08), 0.0055, 1),
    ("St_L2", (-0.22, 0.01, 0.185), (0.19, 0.27, 0.122), (-0.01, 0.02, -0.05), 0.0055, 2),
    ("St_R1", (0.23, 0.00, 0.062), (0.20, 0.28, 0.125), (-0.02, 0.01, -0.07), 0.0055, 3),
    ("St_R2", (0.22, 0.01, 0.185), (0.19, 0.27, 0.122), (0.01, -0.02, 0.06), 0.0055, 4),
    ("St_B1", (0.00, 0.22, 0.068), (0.26, 0.16, 0.135), (0.0, 0.0, 0.04), 0.0060, 5),
    ("St_B2", (0.00, 0.23, 0.190), (0.24, 0.15, 0.115), (0.0, 0.0, -0.05), 0.0060, 6),
]
for sn, sloc, sdim, srot, svox, sseed in stone_specs:
    ob = make_photogram_stone(sn, sloc, sdim, srot, svox, sseed, m_stone)
    hearth_subpairs.append((ob, 1100))

bm_fire = bmesh.new()
me_fire = bpy.data.meshes.new("HP_FireBed")
me_fire.materials.append(m_ash)
me_fire.materials.append(m_coal)
me_fire.materials.append(m_scrub)

for k in range(36):
    a = rng.uniform(0, 6.28)
    rr = rng.uniform(0.0, 0.17)
    ax = math.cos(a) * rr * 0.82
    ay = math.sin(a) * rr * 0.95 - 0.04
    HD.add_rock(bm_fire, ax, ay, rng.uniform(0.005, 0.016),
                rng.uniform(0.022, 0.052), rng.uniform(0.018, 0.045), rng.uniform(0.008, 0.020),
                mat_idx=0, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                detail=2, angular=0.35, flat_z=0.55, seed=100 + k * 2.3)

for k in range(45):
    a = rng.uniform(0, 6.28)
    rr = rng.uniform(0.01, 0.19)
    HD.add_rock(bm_fire, math.cos(a) * rr * 0.85, math.sin(a) * rr - 0.04, rng.uniform(0.010, 0.032),
                rng.uniform(0.012, 0.028), rng.uniform(0.009, 0.022), rng.uniform(0.007, 0.016),
                mat_idx=1, rot=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)),
                detail=2, angular=0.48, seed=200 + k * 3.1)

for k in range(7):
    add_branching_twig(bm_fire, (rng.uniform(-0.09, 0.09), -0.25, 0.010),
                       (rng.uniform(-0.22, 0.22), 1.0, 0.16), rng.uniform(0.20, 0.27),
                       rng.uniform(0.0045, 0.0065), 3, rng, 1 if k < 4 else 2)

bm_fire.to_mesh(me_fire)
bm_fire.free()
ob_fire = bpy.data.objects.new("HP_FireBed", me_fire)
for p in ob_fire.data.polygons:
    p.use_smooth = True
bpy.context.scene.collection.objects.link(ob_fire)
hearth_subpairs.append((ob_fire, None))

# 2. Bamiyan_CookingPot_Deg (48-seg hand-hammered sooty aluminum pot centered at local (0, 0, 0), z_min = 0.0!)
bm_pot = bmesh.new()
me_pot = bpy.data.meshes.new("HP_Deg")
me_pot.materials.append(m_pot)
z_pot_off = 0.252
HD.add_lathe(bm_pot, 0.0, 0.0, [
    (0.005, 0.252 - z_pot_off), (0.168, 0.254 - z_pot_off), (0.196, 0.280 - z_pot_off),
    (0.206, 0.355 - z_pot_off), (0.214, 0.442 - z_pot_off), (0.229, 0.466 - z_pot_off),
    (0.222, 0.472 - z_pot_off), (0.208, 0.466 - z_pot_off), (0.200, 0.452 - z_pot_off),
    (0.192, 0.288 - z_pot_off), (0.005, 0.284 - z_pot_off)
], segs=48, mat_idx=0, disp=0.0048, seed=91)
for sgn in (-1.0, 1.0):
    HD.add_hd_box(bm_pot, sgn * 0.211, 0.0, 0.425 - z_pot_off, 0.012, 0.056, 0.032, 0, cuts=1, bevel=0.003)
    HD.add_hd_tire(bm_pot, sgn * 0.232, 0.0, 0.435 - z_pot_off, 0.034, 0.0075, rot=(1.57, 0.30 * sgn, 1.57), mat_idx=0)
bm_pot.to_mesh(me_pot)
bm_pot.free()
ob_pot = bpy.data.objects.new("HP_Deg", me_pot)
for p in ob_pot.data.polygons:
    p.use_smooth = True
bpy.context.scene.collection.objects.link(ob_pot)

# 3. Bamiyan_CookingPot_Kettle (48-seg sooty aluminum Chayjosh centered at local (0, 0, 0), z_min = 0.0!)
bm_ket = bmesh.new()
me_ket = bpy.data.meshes.new("HP_Kettle")
me_ket.materials.append(m_kettle)
HD.add_lathe(bm_ket, 0.0, 0.0, [
    (0.004, 0.000), (0.098, 0.000), (0.118, 0.028), (0.122, 0.095), (0.114, 0.148),
    (0.082, 0.178), (0.072, 0.185), (0.078, 0.194), (0.068, 0.200), (0.030, 0.206),
    (0.024, 0.218), (0.028, 0.228), (0.004, 0.230)
], segs=48, mat_idx=0, disp=0.0036, seed=93)
add_curved_spout(bm_ket, [
    (0.105, 0.0, 0.075),
    (0.142, 0.0, 0.112),
    (0.168, 0.0, 0.158),
    (0.184, 0.0, 0.185),
], 0.018, 0.009, segs=16, mat_idx=0)
HD.add_hd_tire(bm_ket, 0.0, 0.0, 0.192, 0.092, 0.0075, rot=(1.57, 0.0, 1.57), mat_idx=0)
bm_ket.to_mesh(me_ket)
bm_ket.free()
ob_ket = bpy.data.objects.new("HP_Kettle", me_ket)
for p in ob_ket.data.polygons:
    p.use_smooth = True
bpy.context.scene.collection.objects.link(ob_ket)

# 4. Bamiyan_CookingPot_Basin (48-seg shallow metal basin centered at local (0, 0, 0), z_min = 0.0!)
bm_bas = bmesh.new()
me_bas = bpy.data.meshes.new("HP_Basin")
me_bas.materials.append(m_basin)
HD.add_lathe(bm_bas, 0.0, 0.0, [
    (0.005, 0.000), (0.148, 0.000), (0.195, 0.038), (0.218, 0.076),
    (0.224, 0.082), (0.214, 0.084), (0.206, 0.076), (0.145, 0.010), (0.005, 0.010)
], segs=48, mat_idx=0, disp=0.0032, seed=94)
bm_bas.to_mesh(me_bas)
bm_bas.free()
ob_bas = bpy.data.objects.new("HP_Basin", me_bas)
for p in ob_bas.data.polygons:
    p.use_smooth = True
bpy.context.scene.collection.objects.link(ob_bas)

# Create LP pairs for the 4 baked components
all_bake_components = hearth_subpairs + [(ob_pot, None), (ob_ket, None), (ob_bas, None)]
pairs = []
hearth_lps = []
for hp_ob, target_tris in all_bake_components:
    lp_ob = hp_ob.copy()
    lp_ob.data = hp_ob.data.copy()
    lp_ob.name = hp_ob.name.replace("HP_", "LP_") + "_LP"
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
    pairs.append((hp_ob, lp_ob))
    if hp_ob in [h[0] for h in hearth_subpairs]:
        hearth_lps.append(lp_ob)

lp_deg = pairs[-3][1]
lp_ket = pairs[-2][1]
lp_bas = pairs[-1][1]

# Jointly UV-unwrap ONLY the 4 baked sooty stone/metal assets into the 2048x2048 atlas (even higher texel density!)
bpy.ops.object.select_all(action="DESELECT")
for _, lp_ob in pairs:
    lp_ob.select_set(True)
bpy.context.view_layer.objects.active = pairs[0][1]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(55.0), island_margin=0.005, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")

res = 2048
bcr_img = bpy.data.images.new(ROOT_NAME + "_BCR", width=res, height=res, alpha=True)
nrm_img = bpy.data.images.new(ROOT_NAME + "_NRM", width=res, height=res, alpha=False)
rgh_img = bpy.data.images.new(ROOT_NAME + "_RGH", width=res, height=res, alpha=False)
met_img = bpy.data.images.new(ROOT_NAME + "_MET", width=res, height=res, alpha=False)
ao_img  = bpy.data.images.new(ROOT_NAME + "_AO",  width=res, height=res, alpha=False)
for im in (nrm_img, rgh_img, met_img, ao_img):
    im.colorspace_settings.name = "Non-Color"

lp_mat = bpy.data.materials.new(ROOT_NAME + "_Baked")
lp_mat.use_nodes = True
lnt = lp_mat.node_tree
bake_node = lnt.nodes.new("ShaderNodeTexImage")
bake_node.image = bcr_img
lnt.nodes.active = bake_node
bake_node.select = True
for _, lp_ob in pairs:
    lp_ob.data.materials.clear()
    lp_ob.data.materials.append(lp_mat)

for idx, (hp_ob, lp_ob) in enumerate(pairs):
    hp_ob.location.x = idx * 3.0
    lp_ob.location.x = idx * 3.0

sc = bpy.context.scene
sc.cycles.samples = 16
sc.render.bake.use_selected_to_active = True
sc.render.bake.margin = 6


def bake_all_pairs(bake_type, img):
    bake_node.image = img
    sc.cycles.bake_type = bake_type
    if bake_type == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
    for idx, (hp_ob, lp_ob) in enumerate(pairs):
        sc.render.bake.use_clear = (idx == 0)
        is_decimated = ("St_" in hp_ob.name)
        sc.render.bake.cage_extrusion = 0.016 if is_decimated else 0.004
        sc.render.bake.max_ray_distance = 0.032 if is_decimated else 0.010
        bpy.ops.object.select_all(action="DESELECT")
        hp_ob.select_set(True)
        lp_ob.select_set(True)
        bpy.context.view_layer.objects.active = lp_ob
        bpy.ops.object.bake(type=bake_type)


saved_bc = _switch_materials_to_input_emission(all_hp_mats, "Base Color")
bake_all_pairs("EMIT", bcr_img)
_restore_materials(saved_bc)

bake_all_pairs("NORMAL", nrm_img)
bake_all_pairs("ROUGHNESS", rgh_img)
bake_all_pairs("AO", ao_img)

saved_mats = _switch_materials_to_input_emission(all_hp_mats, "Metallic")
bake_all_pairs("EMIT", met_img)
_restore_materials(saved_mats)

bcr_px = np.array(bcr_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
px = np.array(nrm_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
rgh = np.array(rgh_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
met = np.array(met_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
ao_ = np.array(ao_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
bcr_px[:, :, 3] = np.clip(rgh, 0.18, 0.98)
bcr_img.pixels.foreach_set(bcr_px.ravel())
bcr_path = os.path.join(BAKED_TEX_DIR, ROOT_NAME + "_BCR.tif")
bcr_img.filepath_raw = bcr_path
bcr_img.file_format = "TIFF"
bcr_img.save()

px[:, :, 1] = 1.0 - px[:, :, 1]
px[:, :, 2] = np.clip(met, 0.0, 0.95)
px[:, :, 3] = np.clip(ao_, 0.15, 1.0)
nmo_img = bpy.data.images.new(ROOT_NAME + "_NMO", width=res, height=res, alpha=True)
nmo_img.colorspace_settings.name = "Non-Color"
nmo_img.pixels.foreach_set(px.ravel())
nmo_path = os.path.join(BAKED_TEX_DIR, ROOT_NAME + "_NMO.tif")
nmo_img.filepath_raw = nmo_path
nmo_img.file_format = "TIFF"
nmo_img.save()

for hp_ob, lp_ob in pairs:
    lp_ob.location.x = 0.0
    bpy.data.objects.remove(hp_ob, do_unlink=True)

# Join the 6 stones + firebed into `Bamiyan_CookingPot_StoneFire_LOD0`
bpy.ops.object.select_all(action="DESELECT")
for h_lp in hearth_lps:
    h_lp.select_set(True)
bpy.context.view_layer.objects.active = hearth_lps[0]
bpy.ops.object.join()
lp_hearth = bpy.context.active_object

# ---------------------------------------------------------------------------------------------------------------------
# B) 3 Standalone Tileable 2K Multi-Material Child Props (Spoon, DungCake, Kindling) centered at (0, 0, 0), z_min = 0.0!

m_prev_wood  = make_uv_tileable_preview_mat("Bamiyan_Wood",                   "Bamiyan_WeatheredPlanks", (0.78, 0.64, 0.48), 0.85)
m_prev_straw = make_uv_tileable_preview_mat("Bamiyan_Straw",                  "Bamiyan_ReedThatch",      (0.74, 0.65, 0.48), 0.94)
m_prev_bark  = make_uv_tileable_preview_mat("Bamiyan_Chaikhana_Canopy_Baked", "Bamiyan_PoplarBark",      (0.80, 0.72, 0.58), 0.92)

# 5. Bamiyan_CookingPot_Spoon (centered at local (0, 0, 0), resting flat on z = 0.0, grain-aligned single-plank UVs!)
bm_sp = bmesh.new()
PL.add_wooden_spoon(bm_sp, (-0.17, 0.0, 0.024), (0.18, 0.0, 0.032), bowl_len=0.090, bowl_w=0.052, bowl_d=0.022, mat_idx=0)
bmesh.ops.triangulate(bm_sp, faces=bm_sp.faces[:])
bmesh.ops.recalc_face_normals(bm_sp, faces=bm_sp.faces[:])
zs_sp = [v.co.z for v in bm_sp.verts]
z_min_sp = min(zs_sp)
uv_sp = bm_sp.loops.layers.uv.new("UVMap")
for v in bm_sp.verts:
    v.co.z -= z_min_sp
for f in bm_sp.faces:
    f.material_index = 0
    f.smooth = True
    for l in f.loops:
        co = l.vert.co
        # Keep U inside single board [0.34, 0.46] of Bamiyan_WeatheredPlanks and V along spoon length (~2000 px/m!)
        u_w = 0.36 + ((co.y + co.z) * 1.4) % 0.10
        v_w = (co.x + 0.25) * 1.8
        l[uv_sp].uv = (u_w, v_w)
me_sp = bpy.data.meshes.new("Bamiyan_CookingPot_Spoon_LOD0")
bm_sp.to_mesh(me_sp)
bm_sp.free()
me_sp.materials.append(m_prev_wood)
lp_spoon = bpy.data.objects.new("Bamiyan_CookingPot_Spoon_LOD0", me_sp)
bpy.context.scene.collection.objects.link(lp_spoon)

# 6. Bamiyan_CookingPot_DungCake (Single hand-patted straw dung cake Tappi centered at local (0, 0, 0), z_min = 0.0!)
bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.100, depth=0.032, location=(0, 0, 0.016))
lp_dung = bpy.context.active_object
lp_dung.name = "Bamiyan_CookingPot_DungCake_LOD0"
bev_d = lp_dung.modifiers.new("Bevel", "BEVEL")
bev_d.width = 0.011
bev_d.segments = 2
rem_d = lp_dung.modifiers.new("Remesh", "REMESH")
rem_d.mode = "VOXEL"
rem_d.voxel_size = 0.0052
rem_d.use_smooth_shade = True
t_d = bpy.data.textures.new("DungDisp", type="STUCCI")
t_d.noise_scale = 0.024
d_d = lp_dung.modifiers.new("Disp", "DISPLACE")
d_d.texture = t_d
d_d.strength = 0.009
for m in list(lp_dung.modifiers):
    bpy.ops.object.modifier_apply(modifier=m.name)
dec_d = lp_dung.modifiers.new("Dec", "DECIMATE")
dec_d.ratio = min(1.0, 420.0 / max(1, len(lp_dung.data.polygons)))
bpy.ops.object.modifier_apply(modifier="Dec")

bm_d = bmesh.new()
bm_d.from_mesh(lp_dung.data)
bmesh.ops.triangulate(bm_d, faces=bm_d.faces[:])
bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces[:])
z_min_d = min(v.co.z for v in bm_d.verts)
uv_d = bm_d.loops.layers.uv.new("UVMap")
for v in bm_d.verts:
    v.co.z -= z_min_d
for f in bm_d.faces:
    f.material_index = 0
    f.smooth = True
    for l in f.loops:
        co = l.vert.co
        l[uv_d].uv = ((co.x + 0.15) * 2.2, (co.y + co.z + 0.15) * 2.2)
bm_d.to_mesh(lp_dung.data)
bm_d.free()
lp_dung.data.materials.clear()
lp_dung.data.materials.append(m_prev_straw)

# 7. Bamiyan_CookingPot_Kindling (Single dense desert-scrub brushwood bundle centered at local (0, 0, 0), z_min = 0.0!)
bm_kd = bmesh.new()
rng_k = random.Random(777)
for k in range(8):
    bx_k = rng_k.uniform(-0.11, 0.11)
    by_k = rng_k.uniform(-0.08, 0.08)
    add_branching_twig(bm_kd, (bx_k, by_k, 0.006),
                       (rng_k.uniform(-1.0, 1.0), rng_k.uniform(-1.0, 1.0), rng_k.uniform(0.14, 0.42)),
                       rng_k.uniform(0.15, 0.24), rng_k.uniform(0.0032, 0.0052), 3, rng_k, 0)
bmesh.ops.triangulate(bm_kd, faces=bm_kd.faces[:])
bmesh.ops.recalc_face_normals(bm_kd, faces=bm_kd.faces[:])
z_min_k = min(v.co.z for v in bm_kd.verts)
uv_k = bm_kd.loops.layers.uv.new("UVMap")
for v in bm_kd.verts:
    v.co.z -= z_min_k
for f in bm_kd.faces:
    f.material_index = 0
    f.smooth = True
    for l in f.loops:
        co = l.vert.co
        l[uv_k].uv = ((co.x + 0.25) * 2.5, (co.y + co.z + 0.25) * 2.5)
me_kd = bpy.data.meshes.new("Bamiyan_CookingPot_Kindling_LOD0")
bm_kd.to_mesh(me_kd)
bm_kd.free()
me_kd.materials.append(m_prev_bark)
lp_kindling = bpy.data.objects.new("Bamiyan_CookingPot_Kindling_LOD0", me_kd)
bpy.context.scene.collection.objects.link(lp_kindling)

# ---------------------------------------------------------------------------------------------------------------------
# Export All 7 Standalone `.fbx` + `.xob.meta` + Child `.et` Prefabs!

xob_hearth, et_hearth = export_standalone_prop(
    "Bamiyan_CookingPot_StoneFire", lp_hearth,
    col_dims=(0.68, 0.60, 0.26), col_center=(0.0, 0.02, 0.13),
    slot_name="Bamiyan_CookingPot_StoneFire_Baked", gamemat_key="stone", write_simple_et=False
)
xob_deg, et_deg = export_standalone_prop(
    "Bamiyan_CookingPot_Deg", lp_deg,
    col_dims=(0.46, 0.46, 0.22), col_center=(0.0, 0.0, 0.11),
    slot_name="Bamiyan_CookingPot_StoneFire_Baked", gamemat_key="metal", write_simple_et=True
)
xob_spoon, et_spoon = export_standalone_prop(
    "Bamiyan_CookingPot_Spoon", lp_spoon,
    col_dims=(0.36, 0.07, 0.04), col_center=(0.0, 0.0, 0.02),
    slot_name="Bamiyan_Wood", gamemat_key="wood", write_simple_et=True
)
xob_kettle, et_kettle = export_standalone_prop(
    "Bamiyan_CookingPot_Kettle", lp_ket,
    col_dims=(0.30, 0.25, 0.23), col_center=(0.02, 0.0, 0.115),
    slot_name="Bamiyan_CookingPot_StoneFire_Baked", gamemat_key="metal", write_simple_et=True
)
xob_basin, et_basin = export_standalone_prop(
    "Bamiyan_CookingPot_Basin", lp_bas,
    col_dims=(0.45, 0.45, 0.085), col_center=(0.0, 0.0, 0.042),
    slot_name="Bamiyan_CookingPot_StoneFire_Baked", gamemat_key="metal", write_simple_et=True
)
xob_dung, et_dung = export_standalone_prop(
    "Bamiyan_CookingPot_DungCake", lp_dung,
    col_dims=(0.20, 0.20, 0.034), col_center=(0.0, 0.0, 0.017),
    slot_name="Bamiyan_Straw", gamemat_key="grass_dry", write_simple_et=True
)
xob_kind, et_kind = export_standalone_prop(
    "Bamiyan_CookingPot_Kindling", lp_kindling,
    col_dims=(0.34, 0.28, 0.12), col_center=(0.0, 0.0, 0.06),
    slot_name="Bamiyan_Chaikhana_Canopy_Baked", gamemat_key="wood", write_simple_et=True
)

# ---------------------------------------------------------------------------------------------------------------------
# Write Composite Prefab `Prefabs/Props/Bamiyan/Bamiyan_CookingPot_StoneFire.et`
# Enfusion coords mapping: Blender (X_bl, Y_bl, Z_bl) -> Enfusion `coords X_bl Z_bl Y_bl`
# Child placements (in Blender coordinates X_bl, Y_bl, Z_bl and Enfusion angles Pitch, Yaw, Roll in deg):
child_instances = [
    ("deg",       et_deg,    "Bamiyan_CookingPot_Deg",      ( 0.000,  0.000, 0.252), (  0.0,   0.0,   0.0), lp_deg),
    ("spoon",     et_spoon,  "Bamiyan_CookingPot_Spoon",    ( 0.085,  0.015, 0.422), (  0.0, -14.0, -32.0), lp_spoon),
    ("kettle",    et_kettle, "Bamiyan_CookingPot_Kettle",   (-0.500, -0.180, 0.000), (  0.0,   0.0,   0.0), lp_ket),
    ("basin",     et_basin,  "Bamiyan_CookingPot_Basin",    (-0.870, -0.380, 0.000), (  0.0,   0.0,   0.0), lp_bas),
    ("dung_1",    et_dung,   "Bamiyan_CookingPot_DungCake", (-0.900, -0.400, 0.014), (  2.5,  24.0,   2.0), lp_dung),
    ("dung_2",    et_dung,   "Bamiyan_CookingPot_DungCake", (-0.830, -0.350, 0.048), ( -4.0,  72.0,  -3.5), lp_dung),
    ("dung_3",    et_dung,   "Bamiyan_CookingPot_DungCake", (-0.890, -0.370, 0.082), (  3.5, 125.0,  -4.0), lp_dung),
    ("kindling1", et_kind,   "Bamiyan_CookingPot_Kindling", ( 0.340, -0.340, 0.000), (  0.0,   0.0,   0.0), lp_kindling),
    ("kindling2", et_kind,   "Bamiyan_CookingPot_Kindling", ( 0.040, -0.440, 0.000), (  0.0,  55.0,   0.0), lp_kindling),
]

child_blocks = []
for tag, c_guid, c_name, (xb, yb, zb), (ap, ay, ar), _ in child_instances:
    cid = HD.guid(f"cookingpot.child.{tag}")
    ang_line = f"\n   angles {ap:.1f} {ay:.1f} {ar:.1f}" if (abs(ap) + abs(ay) + abs(ar)) > 0.01 else ""
    child_blocks.append(
        f'  GenericEntity : "{{{c_guid}}}Prefabs/Props/Bamiyan/{c_name}.et" {{\n'
        f'   ID "{cid}"\n'
        f'   coords {xb:.4f} {zb:.4f} {yb:.4f}{ang_line}\n'
        f'  }}'
    )
children_str = "\n".join(child_blocks)

root_et_path = os.path.join(PREFABS_PROPS, ROOT_NAME + ".et")
root_et_txt = f"""GenericEntity {{
 ID "6F4D2BE7DA43DF43"
 components {{
  MeshObject "{{BC161C1BFEBEBE79}}" {{
   Object "{{{xob_hearth}}}Assets/Props/Bamiyan/{ROOT_NAME}.xob"
  }}
  RigidBody "{{2C9C2CADFB963E1A}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
 coords 0 0 0
 {{
{children_str}
 }}
}}
"""
with open(root_et_path, "w", newline="\n", encoding="utf-8") as f:
    f.write(root_et_txt)
print(f"WROTE COMPOSITE PREFAB -> {root_et_path} with {len(child_instances)} child entities!", flush=True)

# ---------------------------------------------------------------------------------------------------------------------
# Place the Standalone Objects at Their Exact Prefab Child Transforms & Render Both Overview + 35cm Close-Up!

lnt.nodes.clear()
out = lnt.nodes.new("ShaderNodeOutputMaterial")
bsdf = lnt.nodes.new("ShaderNodeBsdfPrincipled")
lnt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

tb = lnt.nodes.new("ShaderNodeTexImage")
tb.image = bpy.data.images.load(bcr_path, check_existing=True)
lnt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])

tn = lnt.nodes.new("ShaderNodeTexImage")
tn.image = bpy.data.images.load(nmo_path, check_existing=True)
tn.image.colorspace_settings.name = "Non-Color"
sep = lnt.nodes.new("ShaderNodeSeparateColor")
comb = lnt.nodes.new("ShaderNodeCombineColor")
comb.inputs["Blue"].default_value = 1.0
lnt.links.new(tn.outputs["Color"], sep.inputs["Color"])
lnt.links.new(sep.outputs["Red"], comb.inputs["Red"])
inv_g = lnt.nodes.new("ShaderNodeMath")
inv_g.operation = "SUBTRACT"
inv_g.inputs[0].default_value = 1.0
lnt.links.new(sep.outputs["Green"], inv_g.inputs[1])
lnt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
lnt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
lnt.links.new(tb.outputs["Alpha"], bsdf.inputs["Roughness"])

nm = lnt.nodes.new("ShaderNodeNormalMap")
nm.inputs["Strength"].default_value = 1.0
lnt.links.new(comb.outputs["Color"], nm.inputs["Color"])
lnt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

# Position each standalone asset instance in Blender exactly as composed in the .et prefab
used_primary = set()
for tag, _, _, (xb, yb, zb), (ap, ay, ar), src_ob in child_instances:
    if src_ob not in used_primary:
        inst = src_ob
        used_primary.add(src_ob)
    else:
        inst = src_ob.copy()
        bpy.context.scene.collection.objects.link(inst)
    inst.location = Vector((xb, yb, zb))
    inst.rotation_euler = Euler((math.radians(ap), math.radians(-ar), math.radians(-ay)), "XYZ")

bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, -0.002))
gnd = bpy.context.active_object
gnd.data.materials.append(make_organic_pbr_mat("EnvGround", "Bamiyan_ClayPlaster", (0.86, 0.78, 0.68), 0.95, 1.8))

w = bpy.data.worlds.new("BamiyanSun")
sc.world = w
w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
sky.sky_type = "NISHITA"
sky.sun_elevation = math.radians(36.0)
sky.sun_rotation = math.radians(45.0)
w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
w.node_tree.nodes["Background"].inputs[1].default_value = 0.14

sd = bpy.data.lights.new("Sun", "SUN")
sd.energy = 3.2
sd.color = (1.0, 0.95, 0.86)
sd.angle = math.radians(1.2)
so = bpy.data.objects.new("Sun", sd)
sc.collection.objects.link(so)
so.rotation_euler = (math.radians(52), math.radians(14), math.radians(42))

cd = bpy.data.cameras.new("Cam")
co = bpy.data.objects.new("Cam", cd)
sc.collection.objects.link(co)
sc.camera = co
sc.cycles.samples = 48
sc.cycles.use_denoising = True

# 1) Overview Render of the Composed Prefab Assembly
cd.lens = 50
co.location = Vector((-0.24, -2.05, 0.92))
co.rotation_euler = (Vector((-0.20, -0.10, 0.18)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1500
sc.render.resolution_y = 1000
sc.render.filepath = RENDER_OVERVIEW
bpy.ops.render.render(write_still=True)

# 2) 38cm First-Person Close-Up Verification Render inspecting Deg, Wooden Spoon, Hearth Stones, Kettle & Dung Cakes!
cd.lens = 40
co.location = Vector((-0.18, -0.62, 0.56))
co.rotation_euler = (Vector((-0.06, -0.05, 0.24)) - co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.resolution_x = 1400
sc.render.resolution_y = 900
sc.render.filepath = RENDER_CLOSEUP
bpy.ops.render.render(write_still=True)

print("SPLIT_COOKING_POT_DONE", flush=True)
