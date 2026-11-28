"""Shared Photogrammetry-Grade High-Poly -> Low-Poly Cycles HIP Pipeline for Bamiyan Props.
Provides:
  - Voxel-Remesh + 2-stage 3D Displace sculpt helpers (stones, mudbrick, bread, fruit, mounds, kiln shells)
  - Object-space procedural + PBR Cycles shaders (100% invariant to exploded bake offsets)
  - Exploded-Mesh High-to-Low 2K Cycles HIP baking (BCR + NMO with Normal.XY, Metallic, Roughness)
  - Clean FBX + .emat + .et export and photorealistic Cycles HIP contact-sheet rendering.
"""
import os, sys, math, random
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_bamiyan_props_hd as HD

ADDON = HD.ADDON
ASSETS_DIR = HD.ASSETS_DIR
DATA_DIR = HD.DATA_DIR
TEX_DIR = HD.TEX_DIR
BAKED_TEX_DIR = HD.BAKED_TEX_DIR
CAVE_TEX_DIR = HD.CAVE_TEX_DIR
PREFABS_PROPS = HD.PREFABS_PROPS


# ---------------------------------------------------------------------------------------------------------------------
# High-Poly Voxel Sculpt Helpers (all leave object origin at world 0,0,0 so TexCoord->Object matches world coords!)

def _apply_mods_and_place(ob, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, flatten_bottom=False):
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    if flatten_bottom and len(ob.data.vertices) > 0:
        zs = [v.co.z for v in ob.data.vertices]
        z_min = min(zs)
        for v in ob.data.vertices:
            if v.co.z < z_min + 0.010:
                v.co.z = z_min + (v.co.z - z_min) * 0.25
    ob.rotation_euler = rot
    ob.location = loc
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for p in ob.data.polygons:
        p.use_smooth = True
    if mat:
        ob.data.materials.clear()
        ob.data.materials.append(mat)
    return ob


def make_voxel_rock(name, loc, dims, rot=(0, 0, 0), voxel=0.006, disp_macro=0.022, disp_micro=0.005,
                    seed=1, mat=None, flatten_bottom=True):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = dims
    bpy.ops.object.transform_apply(scale=True)

    bev = ob.modifiers.new("Bevel", "BEVEL")
    bev.width = min(dims) * 0.16
    bev.segments = 2

    rem = ob.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.use_smooth_shade = True

    if disp_macro > 0:
        t1 = bpy.data.textures.new(name + "_T1", type="CLOUDS")
        t1.noise_scale = max(0.015, min(dims) * (0.55 + (seed % 5) * 0.08))
        t1.noise_depth = 4
        d1 = ob.modifiers.new("DispMacro", "DISPLACE")
        d1.texture = t1
        d1.texture_coords = "OBJECT"
        d1.strength = disp_macro

    if disp_micro > 0:
        t2 = bpy.data.textures.new(name + "_T2", type="VORONOI")
        t2.noise_scale = max(0.008, min(dims) * 0.18)
        t2.distance_metric = "DISTANCE_SQUARED"
        d2 = ob.modifiers.new("DispMicro", "DISPLACE")
        d2.texture = t2
        d2.texture_coords = "OBJECT"
        d2.strength = disp_micro

    return _apply_mods_and_place(ob, loc, rot, mat, flatten_bottom=flatten_bottom)


def make_voxel_mound(name, loc, rx, ry, h, voxel=0.0045, noise_scale=0.022, disp=0.010, seed=1, mat=None):
    """Organic sculpted heap (rice, spices, nuts, chutney, mud mound) via Voxel Remesh + Displace."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    for v in ob.data.vertices:
        if v.co.z < 0.0:
            v.co.z *= 0.12
        v.co.x *= rx
        v.co.y *= ry
        v.co.z *= h
    rem = ob.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.use_smooth_shade = True

    t1 = bpy.data.textures.new(name + "_T1", type="STUCCI")
    t1.noise_scale = noise_scale + (seed % 4) * 0.003
    d1 = ob.modifiers.new("Disp", "DISPLACE")
    d1.texture = t1
    d1.texture_coords = "OBJECT"
    d1.strength = disp
    return _apply_mods_and_place(ob, loc, (0, 0, 0), mat, flatten_bottom=False)


def make_voxel_bread(name, loc, rx=0.22, ry=0.13, h=0.022, rot_z=0.0, voxel=0.004, seed=1, mat=None, bolani=False):
    """Sculpted Afghan Naan (puffy crust rim + dimpled center) or crispy blistered Bolani."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=16, radius=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    for v in ob.data.vertices:
        p = v.co
        r_norm = math.hypot(p.x, p.y)
        px, py, pz = p.x * rx, p.y * ry, p.z * h
        if p.z > 0.05:
            if bolani:
                # Half-moon / folded crispy flatbread with blister bumps
                pz += 0.004 * math.sin(px * 45.0 + seed) * math.cos(py * 45.0)
            else:
                rim = 0.011 * math.exp(-((r_norm - 0.80) ** 2) / 0.028)
                dimple = 0.0045 * math.cos(px * 42.0) * math.cos(py * 30.0) * max(0.0, 1.0 - r_norm)
                pz += rim + dimple
        elif pz < -h * 0.30:
            pz = -h * 0.30
        v.co = Vector((px, py, pz))

    rem = ob.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.use_smooth_shade = True

    t1 = bpy.data.textures.new(name + "_T1", type="CLOUDS")
    t1.noise_scale = 0.028 + (seed % 3) * 0.005
    t1.noise_depth = 3
    d1 = ob.modifiers.new("Disp", "DISPLACE")
    d1.texture = t1
    d1.texture_coords = "OBJECT"
    d1.strength = 0.0045
    return _apply_mods_and_place(ob, loc, (0, 0, rot_z), mat, flatten_bottom=False)


def make_voxel_from_bmesh(name, bm, voxel=0.022, disp_macro=0.028, disp_micro=0.008, seed=1, mat=None):
    """Voxel-remeshes and sculpts any arbitrary bmesh (kiln dome, mudbrick arch, clay jar)."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    rem = ob.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.use_smooth_shade = True

    if disp_macro > 0:
        t1 = bpy.data.textures.new(name + "_T1", type="CLOUDS")
        t1.noise_scale = 0.28 + (seed % 4) * 0.05
        t1.noise_depth = 4
        d1 = ob.modifiers.new("DispMacro", "DISPLACE")
        d1.texture = t1
        d1.texture_coords = "OBJECT"
        d1.strength = disp_macro

    if disp_micro > 0:
        t2 = bpy.data.textures.new(name + "_T2", type="STUCCI")
        t2.noise_scale = 0.06
        d2 = ob.modifiers.new("DispMicro", "DISPLACE")
        d2.texture = t2
        d2.texture_coords = "OBJECT"
        d2.strength = disp_micro

    return _apply_mods_and_place(ob, (0, 0, 0), (0, 0, 0), mat, flatten_bottom=False)


def bmesh_to_obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    for m in mats:
        me.materials.append(m)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    for p in ob.data.polygons:
        p.use_smooth = True
    bpy.context.scene.collection.objects.link(ob)
    return ob


def add_curved_tube(bm, pts, r0, r1, segs=16, mat_idx=0, cap_end=True):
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
        ring = [bm.verts.new(p + (u * math.cos(2 * math.pi * s / segs) + v * math.sin(2 * math.pi * s / segs)) * r)
                for s in range(segs)]
        rings.append(ring)
    for i in range(len(rings) - 1):
        rA, rB = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))
            f.material_index = mat_idx
            f.smooth = True
    if cap_end:
        tip = Vector(pts[-1]) - (Vector(pts[-1]) - Vector(pts[-2])).normalized() * (r1 * 0.8)
        vc = bm.verts.new(tip)
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[-1][s], rings[-1][sn], vc))
            f.material_index = mat_idx
            f.smooth = True


def add_wooden_spoon(bm, p_bowl, p_tip, bowl_len=0.068, bowl_w=0.036, bowl_d=0.014, mat_idx=0):
    """Carved Afghan wooden spoon: tapered rounded handle + hollowed oval spoon scoop (watertight solid)."""
    p0 = Vector(p_bowl)
    p1 = Vector(p_tip)
    axis = (p1 - p0)
    total_len = axis.length
    d = axis.normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.92 else Vector((0, 1, 0))
    right = d.cross(up).normalized()
    up_loc = right.cross(d).normalized()
    if up_loc.z < 0:
        up_loc = -up_loc
        right = -right

    # 1. Tapered wooden handle from neck of bowl to handle tip
    p_neck = p0 + d * (bowl_len * 0.45)
    HD.add_cyl(bm, p_neck, p1, 0.0085, 0.011, segs=12, mat_idx=mat_idx, cap=True)

    # 2. Hollowed oval wooden spoon scoop (watertight lofted shell)
    res = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0)
    verts = res["verts"]
    new_faces = list({f for v in verts for f in v.link_faces})
    for v in verts:
        lx = v.co.x * (bowl_len * 0.52)
        ly = v.co.y * (bowl_w * 0.52)
        lz = v.co.z * (bowl_d * 0.55)
        # Concave top scoop, rounded convex underside
        r2 = min(1.0, v.co.x * v.co.x + v.co.y * v.co.y)
        if v.co.z > 0.0:
            lz = (bowl_d * 0.25) - (1.0 - r2) * (bowl_d * 0.55)
        v.co = p0 + d * lx + right * ly + up_loc * lz
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


# ---------------------------------------------------------------------------------------------------------------------
# Photorealistic Object-Space Cycles Shaders (100% invariant to exploded bake offsets!)

def _add_ao(nt, color_socket, dist=0.14, strength=0.65):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = dist
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = "MULTIPLY"
    m.inputs["Factor"].default_value = strength
    nt.links.new(color_socket, m.inputs[6])
    nt.links.new(ao.outputs["AO"], m.inputs[7])
    return m.outputs[2]


def _wire_pbr_roughness(nt, bsdf, vec_socket, base_rough, spread=0.16, scale=22.0):
    """Drives Principled BSDF Roughness with multi-octave procedural variation (true PBR, never flat scalar!)."""
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 10.0
    n.inputs["Roughness"].default_value = 0.72
    nt.links.new(vec_socket, n.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.78
    mr.inputs["To Min"].default_value = max(0.14, base_rough - spread)
    mr.inputs["To Max"].default_value = min(0.98, base_rough + spread)
    nt.links.new(n.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])


def mat_pbr_tex(name, tex_base, tint=(1, 1, 1), rough=0.88, met=0.0, scale=2.5, bump_str=1.1, ao_str=0.65, from_cave=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = met
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], 0.90, spread=0.12, scale=10.0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], rough, spread=0.15, scale=scale * 6.0)

    tdir = CAVE_TEX_DIR if from_cave else TEX_DIR
    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(os.path.join(tdir, tex_base + "_BCR.tif"), check_existing=True)
    tb.projection = "BOX"
    tb.projection_blend = 0.35
    nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
    nt.links.new(tb.outputs["Color"], mix.inputs[6])
    nt.links.new(_add_ao(nt, mix.outputs[2], dist=0.16, strength=ao_str), bsdf.inputs["Base Color"])

    nmo_p = os.path.join(tdir, tex_base + "_NMO.tif")
    if os.path.exists(nmo_p):
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(nmo_p, check_existing=True)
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
        nm.inputs["Strength"].default_value = bump_str
        nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_metal_weathered(name, base_col=(0.82, 0.62, 0.26), dark_col=(0.30, 0.20, 0.08),
                        rough_lo=0.22, rough_hi=0.52, met=0.90, hammer_scale=55.0, hammer_str=0.18):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = met
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], bsdf.inputs["Roughness"].default_value, spread=0.16, scale=24.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 24.0
    n.inputs["Detail"].default_value = 10.0
    n.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    cm = nt.nodes.new("ShaderNodeMix")
    cm.data_type = "RGBA"
    cm.inputs[6].default_value = (*dark_col, 1.0)
    cm.inputs[7].default_value = (*base_col, 1.0)
    nt.links.new(n.outputs["Fac"], cm.inputs["Factor"])
    nt.links.new(_add_ao(nt, cm.outputs[2], dist=0.10, strength=0.65), bsdf.inputs["Base Color"])

    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.inputs["To Min"].default_value = rough_hi
    rm.inputs["To Max"].default_value = rough_lo
    nt.links.new(n.outputs["Fac"], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = hammer_scale
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = max(hammer_str, 0.24)
    bump.inputs["Distance"].default_value = 0.0020
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_food_naan(name="HP_Naan", crispy_bolani=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.58 if crispy_bolani else 0.78
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], bsdf.inputs["Roughness"].default_value, spread=0.16, scale=24.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 28.0 if crispy_bolani else 22.0
    n.inputs["Detail"].default_value = 10.0
    n.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.28
    e0.color = (0.78, 0.56, 0.30, 1.0) if not crispy_bolani else (0.72, 0.48, 0.18, 1.0)
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.68
    e1.color = (0.45, 0.24, 0.09, 1.0)
    e2 = ramp.color_ramp.elements.new(0.84)
    e2.color = (0.14, 0.06, 0.02, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(_add_ao(nt, ramp.outputs["Color"], dist=0.06, strength=0.55), bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_food_rice(name="HP_Rice"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.52
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], 0.90, spread=0.12, scale=10.0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.2, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 180.0
    nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.46, 0.28, 0.12, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.86, 0.68, 0.36, 1.0)
    e2 = ramp.color_ramp.elements.new(0.92)
    e2.color = (0.95, 0.86, 0.62, 1.0)
    nt.links.new(vor.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(_add_ao(nt, ramp.outputs["Color"], dist=0.06, strength=0.55), bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.85
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_food_meat(name="HP_Meat"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.40
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], bsdf.inputs["Roughness"].default_value, spread=0.16, scale=24.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 48.0
    n.inputs["Detail"].default_value = 12.0
    n.inputs["Roughness"].default_value = 0.78
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.04, 0.018, 0.010, 1.0)
    ramp.color_ramp.elements[1].position = 0.70
    ramp.color_ramp.elements[1].color = (0.32, 0.12, 0.05, 1.0)
    e2 = ramp.color_ramp.elements.new(0.88)
    e2.color = (0.52, 0.26, 0.11, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(_add_ao(nt, ramp.outputs["Color"], dist=0.05, strength=0.5), bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.65
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_food_organic(name, col_lo, col_hi, rough=0.36, scale=35.0, bump_str=0.45):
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
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], bsdf.inputs["Roughness"].default_value, spread=0.16, scale=24.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 10.0
    n.inputs["Roughness"].default_value = 0.7
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (*col_lo, 1.0)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (*col_hi, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(_add_ao(nt, ramp.outputs["Color"], dist=0.06, strength=0.5), bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_food_melon(name="HP_Watermelon", striped=True):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.32 if striped else 0.44
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    if striped:
        wv = nt.nodes.new("ShaderNodeTexWave")
        wv.wave_type = "BANDS"
        wv.bands_direction = "X"
        wv.inputs["Scale"].default_value = 16.0
        wv.inputs["Distortion"].default_value = 4.5
        wv.inputs["Detail"].default_value = 6.0
        nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.32
        ramp.color_ramp.elements[0].color = (0.04, 0.16, 0.04, 1.0)
        ramp.color_ramp.elements[1].position = 0.68
        ramp.color_ramp.elements[1].color = (0.28, 0.50, 0.16, 1.0)
        nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
        src_col = ramp.outputs["Color"]
        src_h = wv.outputs["Fac"]
    else:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 38.0
        n.inputs["Detail"].default_value = 10.0
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.30
        ramp.color_ramp.elements[0].color = (0.68, 0.52, 0.14, 1.0)
        ramp.color_ramp.elements[1].position = 0.72
        ramp.color_ramp.elements[1].color = (0.94, 0.78, 0.24, 1.0)
        nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
        src_col = ramp.outputs["Color"]
        src_h = n.outputs["Fac"]

    nt.links.new(_add_ao(nt, src_col, dist=0.08, strength=0.5), bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(src_h, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def mat_ash_charcoal(name="HP_Charcoal", dark=True):
    return mat_food_organic(
        name,
        (0.015, 0.014, 0.014) if dark else (0.14, 0.13, 0.12),
        (0.10, 0.095, 0.09) if dark else (0.52, 0.50, 0.46),
        rough=0.96, scale=42.0, bump_str=0.75
    )


def mat_mud_kiln(name="HP_KilnMud", tex_base="Bamiyan_ClayPlaster", tint=(0.88, 0.76, 0.62),
                 soot_centers=((0.0, -1.2, 0.45, 0.55), (0.0, 0.0, 2.55, 0.65)), scale=1.4):
    """Photorealistic weathered Afghan mud-plaster with localized wood-smoke soot around firebox & flue."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.94
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    _wire_pbr_roughness(nt, bsdf, tc.outputs["Object"], 0.90, spread=0.12, scale=10.0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = bpy.data.images.load(os.path.join(TEX_DIR, tex_base + "_BCR.tif"), check_existing=True)
    tb.projection = "BOX"
    tb.projection_blend = 0.35
    nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])

    cur_col = tb.outputs["Color"]
    mix_t = nt.nodes.new("ShaderNodeMix")
    mix_t.data_type = "RGBA"
    mix_t.blend_type = "MULTIPLY"
    mix_t.inputs["Factor"].default_value = 1.0
    mix_t.inputs[7].default_value = (*tint, 1.0)
    nt.links.new(cur_col, mix_t.inputs[6])
    cur_col = mix_t.outputs[2]

    n_soot = nt.nodes.new("ShaderNodeTexNoise")
    n_soot.inputs["Scale"].default_value = 4.5
    n_soot.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n_soot.inputs["Vector"])

    for cx, cy, cz, rad in soot_centers:
        vd = nt.nodes.new("ShaderNodeVectorMath")
        vd.operation = "DISTANCE"
        vd.inputs[1].default_value = (cx, cy, cz)
        nt.links.new(tc.outputs["Object"], vd.inputs[0])

        mn = nt.nodes.new("ShaderNodeMath")
        mn.operation = "MULTIPLY"
        mn.inputs[1].default_value = rad * 0.35
        nt.links.new(n_soot.outputs["Fac"], mn.inputs[0])

        ad = nt.nodes.new("ShaderNodeMath")
        ad.operation = "ADD"
        nt.links.new(vd.outputs["Value"], ad.inputs[0])
        nt.links.new(mn.outputs["Value"], ad.inputs[1])

        sr = nt.nodes.new("ShaderNodeValToRGB")
        sr.color_ramp.elements[0].position = rad * 0.55
        sr.color_ramp.elements[0].color = (0.08, 0.075, 0.07, 1.0)
        sr.color_ramp.elements[1].position = rad * 1.25
        sr.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
        nt.links.new(ad.outputs["Value"], sr.inputs["Fac"])

        sm = nt.nodes.new("ShaderNodeMix")
        sm.data_type = "RGBA"
        sm.blend_type = "MULTIPLY"
        sm.inputs["Factor"].default_value = 0.92
        nt.links.new(cur_col, sm.inputs[6])
        nt.links.new(sr.outputs["Color"], sm.inputs[7])
        cur_col = sm.outputs[2]

    nt.links.new(_add_ao(nt, cur_col, dist=0.35, strength=0.72), bsdf.inputs["Base Color"])

    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(os.path.join(TEX_DIR, tex_base + "_NMO.tif"), check_existing=True)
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
    nm.inputs["Strength"].default_value = 1.25
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ---------------------------------------------------------------------------------------------------------------------
# Exploded-Mesh High-to-Low 2K Cycles HIP Baker & FBX Exporter

def _switch_mats_to_input_emission(mats, input_name):
    """Temporarily routes a Principled BSDF input (e.g. 'Base Color' or 'Metallic') directly to Emission.
    Essential for Metallic PBR assets because Cycles DIFFUSE bake multiplies Albedo by (1 - Metallic)!
    """
    saved = []
    seen = set()
    for mat in mats:
        if not mat or not mat.use_nodes or mat.name in seen:
            continue
        seen.add(mat.name)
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
            if isinstance(v, float):
                em.inputs["Color"].default_value = (v, v, v, 1.0)
            else:
                em.inputs["Color"].default_value = tuple(v)
        old_links = [(l.from_socket, l.to_socket) for l in out.inputs["Surface"].links]
        for l in list(out.inputs["Surface"].links):
            nt.links.remove(l)
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        saved.append((mat, em, old_links))
    return saved


def _switch_mats_to_metallic(mats):
    return _switch_mats_to_input_emission(mats, "Metallic")


def _restore_mats(saved):
    for mat, em, old_links in saved:
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out:
            for l in list(out.inputs["Surface"].links):
                nt.links.remove(l)
            for src, dst in old_links:
                nt.links.new(src, dst)
        nt.nodes.remove(em)


def _rig_and_animate_cloth_vgroup(ob_vis, vgroup_name, name, mode="ziyarat_flags"):
    """Rigs all connected cloth islands belonging to vertex group `vgroup_name` with 3-bone wind-sway chains."""
    me = ob_vis.data
    vg_idx = ob_vis.vertex_groups[vgroup_name].index
    cloth_verts = {
        v.index for v in me.vertices
        if any(g.group == vg_idx and g.weight > 0.5 for g in v.groups)
    }
    if not cloth_verts:
        return None

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited or not all(v.index in cloth_verts for v in f.verts):
            continue
        stack = [f]
        comp = set()
        while stack:
            cur = stack.pop()
            if cur.index in visited:
                continue
            visited.add(cur.index)
            for v in cur.verts:
                comp.add(v.index)
                for nf in v.link_faces:
                    if nf.index not in visited and all(nv.index in cloth_verts for nv in nf.verts):
                        stack.append(nf)
        if len(comp) >= 6:
            islands.append(sorted(comp))
    bm.free()
    if not islands:
        return None

    # Remove helper mask vertex group before adding clean bone vertex groups
    ob_vis.vertex_groups.remove(ob_vis.vertex_groups[vgroup_name])

    arm_data = bpy.data.armatures.new("Arm_" + name)
    arm_obj = bpy.data.objects.new("Arm_" + name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones
    root = eb.new("Root")
    root.head = (0.0, 0.0, 0.0)
    root.tail = (0.0, 0.0, 0.25)

    assigned_cloth = set()
    island_chains = []
    for idx, v_idxs in enumerate(islands):
        assigned_cloth.update(v_idxs)
        pts = [me.vertices[vi].co for vi in v_idxs]
        if mode == "ziyarat_flags":
            p_anchor = min(pts, key=lambda p: p.x)
            p_tip = max(pts, key=lambda p: p.x)
            span = max((p_tip - p_anchor).length, 0.15)
            d_vec = (p_tip - p_anchor).normalized()
            p0 = Vector((p_anchor.x, p_anchor.y, sum(p.z for p in pts) / len(pts)))
        else:
            z_max = max(p.z for p in pts)
            z_min = min(p.z for p in pts)
            span = max(z_max - z_min, 0.20)
            cx = sum(p.x for p in pts) / len(pts)
            cy = sum(p.y for p in pts) / len(pts)
            p0 = Vector((cx, cy, z_max))
            d_vec = Vector((0.0, 0.0, -1.0))

        chain = []
        parent = root
        for seg in range(3):
            b = eb.new(f"Cloth_{idx}_{seg}")
            b.parent = parent
            b.head = p0 + d_vec * (span * (seg / 3.0))
            b.tail = p0 + d_vec * (span * ((seg + 1) / 3.0))
            b.use_connect = (seg > 0)
            chain.append((b.name, seg))
            parent = b
        island_chains.append((idx, v_idxs, p0, d_vec, span, chain))

    bpy.ops.object.mode_set(mode="OBJECT")

    vg_root = ob_vis.vertex_groups.new(name="Root")
    non_cloth = [v.index for v in me.vertices if v.index not in assigned_cloth]
    if non_cloth:
        vg_root.add(non_cloth, 1.0, "REPLACE")

    for idx, v_idxs, p0, d_vec, span, chain in island_chains:
        vgs = [ob_vis.vertex_groups.new(name=bname) for bname, _ in chain]
        for vi in v_idxs:
            t = max(0.0, min(1.0, (me.vertices[vi].co - p0).dot(d_vec) / span))
            if t < 0.08:
                vg_root.add([vi], 1.0, "REPLACE")
            elif t < 0.45:
                w1 = (t - 0.08) / 0.37
                vgs[0].add([vi], 1.0 - w1 * 0.5, "REPLACE")
                vgs[1].add([vi], w1 * 0.5, "REPLACE")
            elif t < 0.78:
                w2 = (t - 0.45) / 0.33
                vgs[1].add([vi], 1.0 - w2, "REPLACE")
                vgs[2].add([vi], w2, "REPLACE")
            else:
                vgs[2].add([vi], 1.0, "REPLACE")

    ob_vis.parent = arm_obj
    mod = ob_vis.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = 96
    arm_obj.animation_data_create()
    act = bpy.data.actions.new("WindLoop_" + name)
    arm_obj.animation_data.action = act

    for idx, v_idxs, p0, d_vec, span, chain in island_chains:
        freq = 2 if span < 0.7 else 1
        amp_base = 0.22 if mode == "ziyarat_flags" else 0.14
        phase = idx * 0.95
        for bname, seg in chain:
            pb = arm_obj.pose.bones[bname]
            pb.rotation_mode = "XYZ"
            seg_amp = amp_base * (0.45 + 0.45 * seg)
            seg_phase = phase - seg * 0.85
            for f in range(1, 98, 6):
                t_ang = 2.0 * math.pi * ((f - 1) / 96.0) * freq + seg_phase
                pb.rotation_euler = (
                    seg_amp * math.sin(t_ang),
                    seg_amp * 0.55 * math.cos(t_ang + 0.7),
                    seg_amp * 0.45 * math.sin(t_ang + 1.4),
                )
                pb.keyframe_insert(data_path="rotation_euler", frame=f)
    scene.frame_set(1)
    print(f"RIGGED CLOTH {name}: {len(island_chains)} banners -> {1 + len(island_chains) * 3} bones")
    return arm_obj


def bake_and_export_photogram(name, components, bm_col, res=2048, prefab_dir=None, prefab_rel=None,
                              explode_step=6.0, samples=12, rig_cloth_names=(), rig_mode="ziyarat_flags",
                              extra_empties=None):
    """
    components: list of (hp_obj, lp_target_tris_or_None, cage_extrusion_override_or_None)
    """
    HD._setup_cycles_hip()
    pairs = []
    all_hp_mats = []
    total_hp, total_lp = 0, 0

    for item in components:
        hp_ob = item[0]
        target_tris = item[1]
        cage = item[2] if len(item) > 2 else None
        for m in hp_ob.data.materials:
            if m:
                all_hp_mats.append(m)
        total_hp += len(hp_ob.data.polygons)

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
        total_lp += len(lp_ob.data.polygons)
        pairs.append((hp_ob, lp_ob, target_tris is not None, cage))

    # Jointly Smart-UV-Project all LP meshes into one clean 2K atlas
    bpy.ops.object.select_all(action="DESELECT")
    for _, lp_ob, _, _ in pairs:
        lp_ob.select_set(True)
    bpy.context.view_layer.objects.active = pairs[0][1]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55.0), island_margin=0.005, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    bcr_img = bpy.data.images.new(name + "_BCR", width=res, height=res, alpha=True)
    nrm_img = bpy.data.images.new(name + "_NRM", width=res, height=res, alpha=False)
    rgh_img = bpy.data.images.new(name + "_RGH", width=res, height=res, alpha=False)
    met_img = bpy.data.images.new(name + "_MET", width=res, height=res, alpha=False)
    ao_img  = bpy.data.images.new(name + "_AO",  width=res, height=res, alpha=False)
    nrm_img.colorspace_settings.name = "Non-Color"
    rgh_img.colorspace_settings.name = "Non-Color"
    met_img.colorspace_settings.name = "Non-Color"
    ao_img.colorspace_settings.name = "Non-Color"

    lp_mat = bpy.data.materials.new(name + "_Baked")
    lp_mat.use_nodes = True
    lnt = lp_mat.node_tree
    bake_node = lnt.nodes.new("ShaderNodeTexImage")
    bake_node.image = bcr_img
    lnt.nodes.active = bake_node
    bake_node.select = True
    for _, lp_ob, _, _ in pairs:
        lp_ob.data.materials.clear()
        lp_ob.data.materials.append(lp_mat)

    # Explode pairs along X so zero cross-object ray bleed occurs!
    for idx, (hp_ob, lp_ob, _, _) in enumerate(pairs):
        hp_ob.location.x = idx * explode_step
        lp_ob.location.x = idx * explode_step

    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.margin = 6

    def _run_pass(bake_type, img, is_diffuse=False):
        bake_node.image = img
        sc.cycles.bake_type = bake_type
        if is_diffuse:
            sc.render.bake.use_pass_direct = False
            sc.render.bake.use_pass_indirect = False
            sc.render.bake.use_pass_color = True
        elif bake_type == "NORMAL":
            sc.render.bake.normal_space = "TANGENT"
        for idx, (hp_ob, lp_ob, is_dec, cage_ov) in enumerate(pairs):
            sc.render.bake.use_clear = (idx == 0)
            c = cage_ov if cage_ov is not None else (0.018 if is_dec else 0.004)
            sc.render.bake.cage_extrusion = c
            sc.render.bake.max_ray_distance = c * 2.2
            bpy.ops.object.select_all(action="DESELECT")
            hp_ob.select_set(True)
            lp_ob.select_set(True)
            bpy.context.view_layer.objects.active = lp_ob
            bpy.ops.object.bake(type=bake_type)

    # Bake true PBR Base Color via Emission routing (so Metallic=0.9 surfaces don't bake black in DIFFUSE!)
    saved_bc = _switch_mats_to_input_emission(all_hp_mats, "Base Color")
    _run_pass("EMIT", bcr_img)
    _restore_mats(saved_bc)

    _run_pass("NORMAL", nrm_img)
    _run_pass("ROUGHNESS", rgh_img)
    _run_pass("AO", ao_img)

    saved_met = _switch_mats_to_metallic(all_hp_mats)
    _run_pass("EMIT", met_img)
    _restore_mats(saved_met)

    # Enfusion MatPBRBasic exact channel packing:
    #   BCRMap: R,G,B = BaseColor (Albedo), A = Roughness
    #   NMOMap: R = Normal.X, G = 1.0 - Normal.Y (DirectX), B = Metalness, A = Real Baked AO (drives CavityFromAO!)
    bcr_px = np.array(bcr_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
    nrm_px = np.array(nrm_img.pixels[:], dtype=np.float32).reshape(res, res, 4)
    rgh = np.array(rgh_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
    met = np.array(met_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]
    ao_ = np.array(ao_img.pixels[:], dtype=np.float32).reshape(res, res, 4)[:, :, 0]

    bcr_px[:, :, 3] = np.clip(rgh, 0.16, 0.98)
    bcr_img.pixels.foreach_set(bcr_px.ravel())
    bcr_path = os.path.join(BAKED_TEX_DIR, name + "_BCR.tif")
    bcr_img.filepath_raw = bcr_path
    bcr_img.file_format = "TIFF"
    bcr_img.save()

    # DirectX normal convention for Enfusion NMOMap: flip Green channel (1.0 - G)
    nrm_px[:, :, 1] = 1.0 - nrm_px[:, :, 1]
    nrm_px[:, :, 2] = np.clip(met, 0.0, 0.96)
    nrm_px[:, :, 3] = np.clip(ao_, 0.15, 1.0)
    nmo_img = bpy.data.images.new(name + "_NMO", width=res, height=res, alpha=True)
    nmo_img.colorspace_settings.name = "Non-Color"
    nmo_img.pixels.foreach_set(nrm_px.ravel())
    nmo_path = os.path.join(BAKED_TEX_DIR, name + "_NMO.tif")
    nmo_img.filepath_raw = nmo_path
    nmo_img.file_format = "TIFF"
    nmo_img.save()

    # Un-explode LP, tag cloth vertices before join, delete HP, join LP -> NAME_LOD0
    for hp_ob, lp_ob, _, _ in pairs:
        lp_ob.location.x = 0.0
        if rig_cloth_names and hp_ob.name in rig_cloth_names:
            vg = lp_ob.vertex_groups.new(name="_ClothMask")
            vg.add(list(range(len(lp_ob.data.vertices))), 1.0, "REPLACE")
        bpy.data.objects.remove(hp_ob, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    for _, lp_ob, _, _ in pairs:
        lp_ob.select_set(True)
    bpy.context.view_layer.objects.active = pairs[0][1]
    if len(pairs) > 1:
        bpy.ops.object.join()
    lp = bpy.context.active_object
    lp.name = name + "_LOD0"

    arm_obj = None
    if rig_cloth_names and "_ClothMask" in lp.vertex_groups:
        arm_obj = _rig_and_animate_cloth_vgroup(lp, "_ClothMask", name, mode=rig_mode)

    # Write / update _Baked.emat with MetalnessScale 1.0 + RoughnessScale 1.0 (+ Dirt DetailNormal for outdoor props)
    emat_path = os.path.join(DATA_DIR, name + "_Baked.emat")
    bcr_guid = HD.guid(name + "_BCR.edds")
    nmo_guid = HD.guid(name + "_NMO.edds")
    use_dirt = (not name.startswith("Bamiyan_Food_")) or ("Kebab_Skewers_Grill" in name)
    dirt_block = " NormalPower 1.3\n CavityFromAO 1\n"
    if use_dirt:
        d_uv_guid = HD.guid("dirtuv." + name + "_Baked")
        if "CookingPot" in name:
            d_pow = "0.18"
        elif "Market_" in name or "Tarp_" in name or "Kebab_" in name:
            d_pow = "0.35"
        else:
            d_pow = "0.55"
        d_tile = "12" if d_pow == "0.18" else ("8" if d_pow == "0.35" else "10")
        dirt_block = (
            f' NormalPower 1.3\n CavityFromAO 1\n DetailNormalPower {d_pow}\n'
            f' DetailNormalMap "{{96EF3CD8C8E643BA}}Assets/_SharedData/Dirt/ST_Mud_01_NMO.edds"\n'
            f' DetailNormalMapUVTransform MatUVTransform "{{{d_uv_guid}}}" {{\n  TilingU {d_tile}\n  TilingV {d_tile}\n }}\n'
        )
    if os.path.exists(emat_path):
        txt = open(emat_path, "r", encoding="utf-8").read()
        if "MetalnessScale" not in txt:
            txt = txt.replace("RoughnessScale 1.0", "MetalnessScale 1.0\n RoughnessScale 1.0")
        if "NormalPower" not in txt:
            txt = txt.replace("RoughnessScale 1.0", "RoughnessScale 1.0\n NormalPower 1.3")
        if "CavityFromAO" not in txt:
            txt = txt.rstrip()
            if txt.endswith("}"):
                txt = txt[:-1] + (dirt_block if (use_dirt and "DetailNormalMap" not in txt) else " CavityFromAO 1\n") + "}\n"
        with open(emat_path, "w", newline="\n", encoding="utf-8") as f:
            f.write(txt)
    else:
        with open(emat_path, "w", newline="\n", encoding="utf-8") as f:
            f.write(
                f'MatPBRBasic {{\n Color 1 1 1 1\n MetalnessScale 1.0\n RoughnessScale 1.0\n'
                f' BCRMap "{{{bcr_guid}}}Assets/Props/Bamiyan/Textures/Baked/{name}_BCR.edds"\n'
                f' NMOMap "{{{nmo_guid}}}Assets/Props/Bamiyan/Textures/Baked/{name}_NMO.edds"\n'
                f'{dirt_block}}}\n'
            )

    # Collider + FBX export
    bmesh.ops.triangulate(bm_col, faces=bm_col.faces[:])
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces[:])
    me_col = bpy.data.meshes.new("UTM_" + name)
    bm_col.to_mesh(me_col)
    bm_col.free()
    me_col.materials.append(bpy.data.materials.new("stone"))
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)

    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    ob_col.select_set(True)
    obj_types = {"MESH", "ARMATURE"} if arm_obj else {"MESH"}
    if arm_obj:
        arm_obj.select_set(True)
    if extra_empties:
        obj_types.add("EMPTY")
        for ename, eloc, erot in extra_empties:
            se = bpy.data.objects.new(ename, None)
            se.empty_display_type = "SINGLE_ARROW"
            se.empty_display_size = 0.6
            se.location = eloc
            se.rotation_euler = erot
            bpy.context.scene.collection.objects.link(se)
            se.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj if arm_obj else lp
    fbx_path = os.path.join(ASSETS_DIR, name + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True,
        object_types=obj_types,
        mesh_smooth_type="EDGE", add_leaf_bones=False,
        bake_anim=bool(arm_obj), path_mode="AUTO"
    )

    if prefab_dir and prefab_rel:
        os.makedirs(prefab_dir, exist_ok=True)
        et_path = os.path.join(prefab_dir, name + ".et")
        wind_block = ""
        if arm_obj:
            wind_block = f"""  SP_ClothWindComponent "{{{HD.guid(name + '.wind')}}}" {{
   m_fAmplitudeDeg 16.0
   m_fFrequency 2.8
  }}
"""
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
{wind_block} }}
}}
"""
        with open(et_path, "w", newline="\n", encoding="utf-8") as f:
            f.write(et)
        if not os.path.exists(et_path + ".meta"):
            with open(et_path + ".meta", "w", newline="\n", encoding="utf-8") as f:
                f.write(HD.meta_text(HD.guid(name + ".et"), f"{prefab_rel}/{name}.et", "EntityTemplateResourceClass"))

    print(f"PHOTOGRAM {name}: HP={total_hp} tris -> LP={total_lp} tris | Exported {fbx_path}")
    return fbx_path


# ---------------------------------------------------------------------------------------------------------------------
# Photorealistic Cycles HIP Contact-Sheet Renderer (reads real baked BCR + NMO with Metallic + Roughness!)

def render_photogram_grid(names, out_png, cols=5, tile_w=640, tile_h=480, samples=32):
    HD._setup_cycles_hip()
    tmp_dir = os.path.join(os.path.dirname(out_png), "_tmp_tiles")
    os.makedirs(tmp_dir, exist_ok=True)
    tiles = []

    for name in names:
        HD.clear_scene()
        HD._setup_cycles_hip()
        fbx_path = os.path.join(ASSETS_DIR, name + ".fbx")
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        vis_objs = []
        for o in list(bpy.context.scene.objects):
            if o.type != "MESH" or o.name.startswith("UTM_"):
                bpy.data.objects.remove(o, do_unlink=True)
            else:
                vis_objs.append(o)

        # Wire baked BCR + NMO (R/G + 1.0 -> Normal, B -> Metallic, A -> Roughness)
        bcr_p = os.path.join(BAKED_TEX_DIR, name + "_BCR.tif")
        nmo_p = os.path.join(BAKED_TEX_DIR, name + "_NMO.tif")
        mat = bpy.data.materials.new(name + "_Preview")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        tb = nt.nodes.new("ShaderNodeTexImage")
        tb.image = bpy.data.images.load(bcr_p, check_existing=True)
        nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(nmo_p, check_existing=True)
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
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        nt.links.new(tb.outputs["Alpha"], bsdf.inputs["Roughness"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

        pts = []
        for o in vis_objs:
            o.data.materials.clear()
            o.data.materials.append(mat)
            for p in o.data.polygons:
                p.use_smooth = True
            for c in o.bound_box:
                pts.append(o.matrix_world @ Vector(c))

        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr = (mn + mx) * 0.5
        rad = max(0.18, (mx - mn).length * 0.5)

        # Ground plane
        bpy.ops.mesh.primitive_plane_add(size=max(6.0, rad * 18.0), location=(ctr.x, ctr.y, mn.z - 0.002))
        gnd = bpy.context.active_object
        gnd.data.materials.append(mat_pbr_tex("EnvGround", "Bamiyan_ClayPlaster", (0.86, 0.78, 0.68), 0.95, 0.0, 1.8))

        sc = bpy.context.scene
        w = bpy.data.worlds.new("SunWorld")
        sc.world = w
        w.use_nodes = True
        sky = w.node_tree.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(38.0)
        sky.sun_rotation = math.radians(45.0)
        w.node_tree.links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
        w.node_tree.nodes["Background"].inputs[1].default_value = 0.14

        sd = bpy.data.lights.new("Sun", "SUN")
        sd.energy = 3.2
        sd.color = (1.0, 0.95, 0.86)
        sd.angle = math.radians(1.2)
        so = bpy.data.objects.new("Sun", sd)
        sc.collection.objects.link(so)
        so.rotation_euler = (math.radians(48), math.radians(16), math.radians(42))

        cd = bpy.data.cameras.new("Cam")
        cd.lens = 50
        co = bpy.data.objects.new("Cam", cd)
        sc.collection.objects.link(co)
        dist = rad * 2.55
        co.location = ctr + Vector((dist * 0.52, -dist * 0.85, dist * 0.58))
        co.rotation_euler = (ctr - co.location).to_track_quat("-Z", "Y").to_euler()
        sc.camera = co
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.render.resolution_x = tile_w
        sc.render.resolution_y = tile_h
        tp = os.path.join(tmp_dir, name + ".png")
        sc.render.filepath = tp
        bpy.ops.render.render(write_still=True)
        tiles.append((name, tp))

    rows = math.ceil(len(tiles) / cols)
    W, H = cols * tile_w, rows * tile_h
    grid = np.full((H, W, 4), (0.09, 0.09, 0.09, 1.0), dtype=np.float32)
    for i, (nm, tp) in enumerate(tiles):
        r, c = divmod(i, cols)
        im = bpy.data.images.load(tp, check_existing=False)
        px = np.array(im.pixels[:], dtype=np.float32).reshape(tile_h, tile_w, 4)
        # Blender images are bottom-to-top; row 0 is at the top of the grid
        y0 = (rows - 1 - r) * tile_h
        x0 = c * tile_w
        grid[y0:y0 + tile_h, x0:x0 + tile_w, :] = px
        bpy.data.images.remove(im)
    g_img = bpy.data.images.new("PhotogramGrid", width=W, height=H, alpha=True)
    g_img.pixels.foreach_set(grid.ravel())
    g_img.filepath_raw = out_png
    g_img.file_format = "PNG"
    g_img.save()
    print("RENDERED_PHOTOGRAM_GRID", out_png)
