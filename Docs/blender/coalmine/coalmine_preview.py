"""Render 1:1 vanilla-PBR textured Cycles (HIP GPU) previews of the 9-piece Bauform-A Coal Mine MVP Pack.

Uses the real decoded vanilla .dds textures (BCR/NMO/NHO/DetailMask) from vanilla_edds.py AND
each piece's baked UV2 GLOBAL_MASK.tif + MCR.tif to preview true MatPBRMulti weathering layers.

Run headless:
  "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe" --factory-startup -b --python Docs/blender/coalmine/coalmine_preview.py
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
PREVIEWS = os.path.join(HERE, "previews")
TEX_DIR = os.path.join(HERE, "staging", "textures")
os.makedirs(PREVIEWS, exist_ok=True)

import vanilla_edds  # noqa: E402
DDS_CACHE = vanilla_edds.ensure_vanilla_cache()

BUILD_PY = os.path.join(HERE, "coalmine_build.py")
g = {"CM_NORUN": True, "__file__": BUILD_PY}
exec(compile(open(BUILD_PY, encoding="utf-8").read(), BUILD_PY, "exec"), g)


_IMG_MEMO = {}


def load_img(path, non_color=False):
    key = (path, non_color)
    if key in _IMG_MEMO and _IMG_MEMO[key].name in bpy.data.images:
        return _IMG_MEMO[key]
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    _IMG_MEMO[key] = img
    return img


def build_pbr_multi_material(mat_name, piece_name=None):
    """Build a Cycles shader replicating Enfusion MatPBRMulti (UV1 tiled PBR + UV2 GLOBAL_MASK + MCR AO)."""
    full_name = f"{piece_name}_{mat_name}" if piece_name else mat_name
    mat = bpy.data.materials.get(full_name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(full_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    # UV1 & UV2 coords
    uv1 = nt.nodes.new("ShaderNodeUVMap")
    uv1.uv_map = "UVMap"
    uv2 = nt.nodes.new("ShaderNodeUVMap")
    uv2.uv_map = "UVMap_Global"

    # Helper to sample a vanilla BCR + NMO pair on UV1
    def sample_pbr(bcr_key, nmo_key, tint=(1.0, 1.0, 1.0, 1.0), rough_mul=1.0, metal_val=0.0, tile=1.0):
        vec_in = uv1.outputs["UV"]
        if tile != 1.0:
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (tile, tile, 1.0)
            nt.links.new(uv1.outputs["UV"], mp.inputs["Vector"])
            vec_in = mp.outputs["Vector"]

        tb = nt.nodes.new("ShaderNodeTexImage")
        tb.image = load_img(DDS_CACHE[bcr_key], non_color=False)
        nt.links.new(vec_in, tb.inputs["Vector"])

        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = load_img(DDS_CACHE[nmo_key], non_color=True)
        nt.links.new(vec_in, tn.inputs["Vector"])

        # Tint BaseColor
        mul_c = nt.nodes.new("ShaderNodeMix")
        mul_c.data_type = "RGBA"
        mul_c.blend_type = "MULTIPLY"
        mul_c.inputs["Factor"].default_value = 1.0
        mul_c.inputs["B"].default_value = tint
        nt.links.new(tb.outputs["Color"], mul_c.inputs["A"])

        # Roughness from BCR.Alpha * rough_mul
        r_mul = nt.nodes.new("ShaderNodeMath")
        r_mul.operation = "MULTIPLY"
        r_mul.use_clamp = True
        r_mul.inputs[1].default_value = rough_mul
        nt.links.new(tb.outputs["Alpha"], r_mul.inputs[0])

        # DirectX Normal (R, 1-G, B=1)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs["Blue"].default_value = 1.0
        nt.links.new(tn.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
        nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 1.15
        nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])

        return mul_c.outputs["Result"], r_mul.outputs["Value"], nmap.outputs["Normal"], metal_val

    # Spec per material: (base_bcr, base_nmo, tint, rough_mul, metallic, uv_tile, wear_bcr, wear_nmo, wear_tint, wear_rough, wear_metal)
    specs = {
        "CM_Concrete":      ("ST_Concrete_Wood_01_BCR", "ST_Concrete_Wood_01_NMO", (0.28, 0.27, 0.26, 1), 1.05, 0.0, 1.0,
                             "ST_Mud_01_BCR", "ST_Mud_01_NMO", (0.10, 0.09, 0.08, 1), 0.72, 0.0),
        "CM_ConcreteBlock": ("ST_Concrete_Blocks_02_BCR", "ST_concrete_blocks_bare_NMO", (0.38, 0.35, 0.31, 1), 1.05, 0.0, 1.0,
                             "ST_Mud_01_BCR", "ST_Mud_01_NMO", (0.12, 0.10, 0.09, 1), 0.75, 0.0),
        "CM_MetalRust":     ("ST_Metal_Rust_Coarse01_1m_BCR", "ST_Metal_Rust_Coarse01_1m_NMO", (0.42, 0.36, 0.32, 1), 0.88, 0.78, 1.0,
                             "ST_Metal_Rust_Rough01_1m_BCR", "ST_Metal_Rust_Rough01_1m_NMO", (0.28, 0.21, 0.16, 1), 0.95, 0.35),
        "CM_MetalRail":     ("ST_Metal_Worn_01_BCR", "ST_MetalBare_01_NMO", (0.48, 0.48, 0.50, 1), 0.48, 0.88, 1.0,
                             "ST_Metal_Rust_Rough01_1m_BCR", "ST_Metal_Rust_Rough01_1m_NMO", (0.30, 0.22, 0.16, 1), 0.85, 0.35),
        "CM_Wood":          ("ST_WoodPlain_Rough_01_BCR", "ST_WoodPlain_Rough_01_NMO", (0.20, 0.15, 0.11, 1), 1.0, 0.0, 1.0,
                             "Debris_Coal_02_BCR", "Debris_Coal_02_NHO", (0.08, 0.08, 0.08, 1), 0.95, 0.0),
        "CM_GroundCoal":    ("Debris_Coal_02_BCR", "Debris_Coal_02_NHO", (0.48, 0.48, 0.48, 1), 0.95, 0.0, 1.0,
                             "ST_Mud_01_BCR", "ST_Mud_01_NMO", (0.14, 0.12, 0.10, 1), 0.50, 0.0),
        "CM_Rock":          ("Granite_08_BCR", "Granite_08_NMO", (0.24, 0.24, 0.24, 1), 1.0, 0.0, 1.0,
                             "Debris_Coal_02_BCR", "Debris_Coal_02_NHO", (0.10, 0.10, 0.10, 1), 0.95, 0.0),
        "CM_SumpWater":     ("ST_Mud_01_BCR", "ST_Mud_01_NMO", (0.04, 0.05, 0.045, 1), 0.16, 0.0, 1.0,
                             "Debris_Coal_02_BCR", "Debris_Coal_02_NHO", (0.03, 0.03, 0.03, 1), 0.18, 0.0),
        "TT_Earth":         ("ST_Soil_01_1m_BCR", "ST_Soil_01_1m_NMO", (0.46, 0.35, 0.24, 1), 1.05, 0.0, 16.0,
                             "ST_Mud_01_BCR", "ST_Mud_01_NMO", (0.15, 0.12, 0.09, 1), 0.85, 0.0),
        "TT_Ground":        ("ST_Soil_01_1m_BCR", "ST_Soil_01_1m_NMO", (0.35, 0.32, 0.22, 1), 1.05, 0.0, 16.0,
                             "ST_Mud_01_BCR", "ST_Mud_01_NMO", (0.18, 0.15, 0.11, 1), 0.90, 0.0),
    }

    sp = specs.get(mat_name, specs["CM_Concrete"])
    c1, r1, n1, m1 = sample_pbr(sp[0], sp[1], sp[2], sp[3], sp[4], sp[5])
    c2, r2, n2, m2 = sample_pbr(sp[6], sp[7], sp[8], sp[9], sp[10], sp[5])

    # Load piece's baked UV2 GLOBAL_MASK + MCR if present
    mask_path = os.path.join(TEX_DIR, f"{piece_name}_GLOBAL_MASK.tif") if piece_name else ""
    mcr_path = os.path.join(TEX_DIR, f"{piece_name}_MCR.tif") if piece_name else ""

    if mask_path and os.path.exists(mask_path):
        t_mask = nt.nodes.new("ShaderNodeTexImage")
        t_mask.image = load_img(mask_path, non_color=True)
        nt.links.new(uv2.outputs["UV"], t_mask.inputs["Vector"])
        sep_m = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_mask.outputs["Color"], sep_m.inputs["Color"])

        # Combine R (damp/rust) + G (coal dust) + B (seepage streaks) with detail mask breakup
        t_det = nt.nodes.new("ShaderNodeTexImage")
        t_det.image = load_img(DDS_CACHE["ST_Leaks_02_Mask1"], non_color=True)
        nt.links.new(uv1.outputs["UV"], t_det.inputs["Vector"])

        w_mul = nt.nodes.new("ShaderNodeMath")
        w_mul.operation = "MULTIPLY"
        w_mul.use_clamp = True
        nt.links.new(sep_m.outputs["Red"], w_mul.inputs[0])
        nt.links.new(t_det.outputs["Color"], w_mul.inputs[1])

        w_add = nt.nodes.new("ShaderNodeMath")
        w_add.operation = "MAXIMUM"
        w_add.use_clamp = True
        nt.links.new(w_mul.outputs["Value"], w_add.inputs[0])
        nt.links.new(sep_m.outputs["Blue"], w_add.inputs[1])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        nt.links.new(w_add.outputs["Value"], mix_c.inputs["Factor"])
        nt.links.new(c1, mix_c.inputs["A"])
        nt.links.new(c2, mix_c.inputs["B"])

        # Coal dust layer (G channel) darkening & dulling
        t_coal = nt.nodes.new("ShaderNodeTexImage")
        t_coal.image = load_img(DDS_CACHE["Debris_Coal_02_BCR"], non_color=False)
        nt.links.new(uv1.outputs["UV"], t_coal.inputs["Vector"])
        dust_fac = nt.nodes.new("ShaderNodeMath")
        dust_fac.operation = "MULTIPLY"
        dust_fac.inputs[1].default_value = 0.45
        nt.links.new(sep_m.outputs["Green"], dust_fac.inputs[0])
        mix_dust = nt.nodes.new("ShaderNodeMix")
        mix_dust.data_type = "RGBA"
        nt.links.new(dust_fac.outputs["Value"], mix_dust.inputs["Factor"])
        nt.links.new(mix_c.outputs["Result"], mix_dust.inputs["A"])
        nt.links.new(t_coal.outputs["Color"], mix_dust.inputs["B"])

        # Multiply by baked MCR AO
        if mcr_path and os.path.exists(mcr_path):
            t_mcr = nt.nodes.new("ShaderNodeTexImage")
            t_mcr.image = load_img(mcr_path, non_color=True)
            nt.links.new(uv2.outputs["UV"], t_mcr.inputs["Vector"])
            ao_mul = nt.nodes.new("ShaderNodeMix")
            ao_mul.data_type = "RGBA"
            ao_mul.blend_type = "MULTIPLY"
            ao_mul.inputs["Factor"].default_value = 0.85
            nt.links.new(mix_dust.outputs["Result"], ao_mul.inputs["A"])
            nt.links.new(t_mcr.outputs["Alpha"], ao_mul.inputs["B"])
            nt.links.new(ao_mul.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(mix_dust.outputs["Result"], bsdf.inputs["Base Color"])

        mix_r = nt.nodes.new("ShaderNodeMix")
        mix_r.data_type = "FLOAT"
        nt.links.new(w_add.outputs["Value"], mix_r.inputs["Factor"])
        nt.links.new(r1, mix_r.inputs["A"])
        nt.links.new(r2, mix_r.inputs["B"])
        nt.links.new(mix_r.outputs["Result"], bsdf.inputs["Roughness"])

        mix_m = nt.nodes.new("ShaderNodeMix")
        mix_m.data_type = "FLOAT"
        nt.links.new(w_add.outputs["Value"], mix_m.inputs["Factor"])
        mix_m.inputs["A"].default_value = m1
        mix_m.inputs["B"].default_value = m2
        nt.links.new(mix_m.outputs["Result"], bsdf.inputs["Metallic"])

        nt.links.new(n1, bsdf.inputs["Normal"])
    else:
        nt.links.new(c1, bsdf.inputs["Base Color"])
        nt.links.new(r1, bsdf.inputs["Roughness"])
        bsdf.inputs["Metallic"].default_value = m1
        nt.links.new(n1, bsdf.inputs["Normal"])

    return mat


def apply_pbr_materials_to_obj(ob, piece_name=None):
    for i, m in enumerate(list(ob.data.materials)):
        base_name = m.name.split(".")[-1]
        for k in ("CM_ConcreteBlock", "CM_Concrete", "CM_MetalRust", "CM_MetalRail", "CM_Wood", "CM_GroundCoal", "CM_Rock", "CM_SumpWater", "TT_Earth", "TT_Ground"):
            if k in m.name:
                base_name = k
                break
        ob.data.materials[i] = build_pbr_multi_material(base_name, piece_name=piece_name)


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for l in list(bpy.data.lights):
        if l.users == 0:
            bpy.data.lights.remove(l)
    for c in list(bpy.data.cameras):
        if c.users == 0:
            bpy.data.cameras.remove(c)


def place_piece(builder_fn, loc=Vector((0, 0, 0)), rot_z_deg=0.0, cut_plane=None):
    pc = builder_fn()
    objs, _ = g["build_blender_objects"](pc, at=Vector((0, 0, 0)), with_uv2=True)
    lod = objs[0]
    for o in objs:
        if o is not lod:
            o.hide_render = True
            o.hide_set(True)
    m_rot = Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
    lod.location = Vector(loc)
    lod.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    world_sockets = {}
    for idx, (spos, sdir) in enumerate(pc.sockets):
        wpos = Vector(loc) + (m_rot @ (spos + Vector((0.0, 0.0, g["TT_MP_Z"]))))
        wdir = (m_rot.to_3x3() @ sdir).normalized()
        world_sockets[str(idx + 1)] = (wpos, wdir)
    if cut_plane is not None:
        co, no = cut_plane
        bm = bmesh.new()
        bm.from_mesh(lod.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(co) - Vector(loc), plane_no=Vector(no), clear_outer=True)
        bm.to_mesh(lod.data)
        bm.free()
    apply_pbr_materials_to_obj(lod, piece_name=pc.name)
    return lod, world_sockets


def place_tt_straight_4_at_socket(sock_pos, sock_dir, cut_plane=None):
    fbx = os.path.join(ADDON, "Assets", "Tunnels", "TT", "TT_Straight_4.fbx")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx)
    imported = [o for o in bpy.data.objects if o not in before]
    lod, s1_loc = None, Vector((0.0, 0.0, 1.0))
    for o in imported:
        if o.name.startswith("TT_Straight_4_LOD0"):
            lod = o
        else:
            if o.type == "EMPTY" and o.name.split(".")[0] == "1":
                s1_loc = o.location.copy()
            o.hide_render = True
            o.hide_set(True)
    target_dir = -sock_dir.normalized()
    yaw = math.atan2(target_dir.x, -target_dir.y)
    m_rot = Matrix.Rotation(yaw, 4, "Z")
    lod.rotation_euler = (0.0, 0.0, yaw)
    lod.location = sock_pos - (m_rot @ s1_loc)
    if cut_plane is not None:
        co, no = cut_plane
        bm = bmesh.new()
        bm.from_mesh(lod.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(co) - lod.location, plane_no=Vector(no), clear_outer=True)
        bm.to_mesh(lod.data)
        bm.free()
    apply_pbr_materials_to_obj(lod, piece_name=None)
    return lod


def set_cycles(samples=48, res=(1280, 720), world_bright=0.012, exposure=0.45):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "HIP"
        prefs.get_devices()
        gpu_ok = False
        for d in prefs.devices:
            d.use = d.type == "HIP"
            if d.use:
                gpu_ok = True
        sc.cycles.device = "GPU" if gpu_ok else "CPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = exposure
    w = bpy.data.worlds.get("BA_World") or bpy.data.worlds.new("BA_World")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (world_bright, world_bright * 1.1, world_bright * 1.3, 1.0)
        bg.inputs[1].default_value = 0.5
    sc.world = w


def add_point_light(loc, energy=220.0, color=(1.0, 0.85, 0.65), radius=0.18):
    ld = bpy.data.lights.new("MineLamp", type="POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    lo = bpy.data.objects.new("MineLamp", ld)
    lo.location = Vector(loc)
    bpy.context.scene.collection.objects.link(lo)
    return lo


def add_sun_light(energy=2.2):
    ld = bpy.data.lights.new("CutSun", type="SUN")
    ld.energy = energy
    lo = bpy.data.objects.new("CutSun", ld)
    lo.rotation_euler = (math.radians(42.0), math.radians(18.0), math.radians(-35.0))
    bpy.context.scene.collection.objects.link(lo)
    return lo


def render_cam(loc, look_at, filename, lens=24.0, ortho=None):
    only = os.environ.get("CM_SHOTS", "")
    if only and not any(s.strip() in filename for s in only.split(",") if s.strip()):
        return
    cam_data = bpy.data.cameras.new("BA_Cam")
    cam_data.clip_start = 0.02
    cam_data.clip_end = 250.0
    if ortho:
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho
    else:
        cam_data.lens = lens
    cam_obj = bpy.data.objects.new("BA_Cam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(loc)
    d = Vector(look_at) - Vector(loc)
    cam_obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj
    bpy.context.scene.render.filepath = os.path.join(PREVIEWS, filename)
    bpy.ops.render.render(write_still=True)
    print("RENDERED:", filename, flush=True)


# -------------------------------------------------------------------------------------------------
# 1. Full Bauform-A Vertical Stack Cutaway (Z=0 Bottom -> 8 Tube -> 16 MidLanding -> 20 Tube -> 28 Top)
# -------------------------------------------------------------------------------------------------
clear_scene()
set_cycles(samples=36, res=(1400, 1000), world_bright=0.35, exposure=0.0)
add_sun_light(2.4)
cut = ((0.0, 2.2, 0.0), (0.0, -1.0, 0.0))  # Slice front south wall away? Better: slice -Y<0? Actually slice X < 1.2 or Y < 4.5?
# Slice along Y = +4.8 looking from South (-Y) -> shows full shaft hoistway, ladderway, cages & landings!
cut_y = ((0.0, 4.9, 0.0), (0.0, -1.0, 0.0))
_, bot_socks = place_piece(g["build_shaft_bottom"], loc=(0, 0, 0.0), cut_plane=cut_y)
place_piece(g["build_mine_cage"], loc=(g["CAGE_CENTER_X"], g["CAGE_CENTER_Y"], 0.0))
place_piece(g["build_shaft_tube_4m"], loc=(0, 0, 8.0), cut_plane=cut_y)
_, mid_socks = place_piece(g["build_shaft_mid_landing"], loc=(0, 0, 16.0), cut_plane=cut_y)
place_piece(g["build_mine_cage"], loc=(g["CAGE_CENTER_X"], g["CAGE_CENTER_Y"], 16.0))
place_piece(g["build_shaft_tube_4m"], loc=(0, 0, 20.0), cut_plane=cut_y)
place_piece(g["build_blind_shaft_top"], loc=(0, 0, 28.0), cut_plane=cut_y)
place_tt_straight_4_at_socket(*bot_socks["1"])
place_tt_straight_4_at_socket(*mid_socks["1"])
render_cam((-12.0, -34.0, 19.0), (-0.5, 4.5, 16.5), "BA_vertical_stack_cutaway.png", ortho=46.0)

# -------------------------------------------------------------------------------------------------
# 2-4. Textured First-Person Shots Inside Top, MidLanding, Bottom (full closed stack)
# -------------------------------------------------------------------------------------------------
clear_scene()
set_cycles(samples=48, res=(1280, 720), world_bright=0.004, exposure=0.65)
_, bot_socks = place_piece(g["build_shaft_bottom"], loc=(0, 0, 0.0))
place_piece(g["build_mine_cage"], loc=(g["CAGE_CENTER_X"], g["CAGE_CENTER_Y"], 0.0))
place_piece(g["build_shaft_tube_4m"], loc=(0, 0, 8.0))
_, mid_socks = place_piece(g["build_shaft_mid_landing"], loc=(0, 0, 16.0))
place_piece(g["build_shaft_tube_4m"], loc=(0, 0, 20.0))
place_piece(g["build_blind_shaft_top"], loc=(0, 0, 28.0))
place_tt_straight_4_at_socket(*bot_socks["1"])
place_tt_straight_4_at_socket(*bot_socks["2"])
place_tt_straight_4_at_socket(*mid_socks["1"])

# Interior mine lamps for Bottom (Z~0), MidLanding (Z~16), and BlindShaftTop (Z~28)
add_point_light((-0.5, -1.5, 2.8), 260.0)
add_point_light((0.5, 1.5, 5.4), 380.0)
add_point_light((-1.0, 5.4, 2.2), 180.0)
add_point_light((3.8, 5.2, 5.2), 260.0)
add_point_light((-4.4, 1.5, 2.2), 180.0)
add_point_light((-7.8, 1.5, 1.8), 110.0)
add_point_light((0.0, 12.2, 1.8), 110.0)
add_point_light((-0.8, 5.4, 10.5), 140.0, color=(0.75, 0.88, 1.0))

# MidLanding lights (Z=16)
add_point_light((-0.5, 0.0, 18.7), 280.0)
add_point_light((2.0, 2.5, 18.7), 220.0)
add_point_light((-4.5, 1.5, 18.0), 180.0)

# BlindShaftTop lights (Z=28)
add_point_light((0.0, 0.5, 31.2), 340.0)
add_point_light((0.0, 5.4, 34.8), 320.0, color=(0.82, 0.90, 1.0))
add_point_light((4.2, 4.5, 31.4), 320.0)

render_cam((-2.4, -1.8, 29.65), (2.2, 5.4, 32.0), "BA_fp_top_winch.png", lens=20.0)
render_cam((1.6, -2.5, 17.65), (-1.4, 4.8, 17.4), "BA_fp_midlanding.png", lens=21.0)
render_cam((0.4, -3.5, 1.65), (-0.4, 6.2, 2.2), "BA_fp_bottom_open.png", lens=20.0)

# Close-up 1 (35-45cm): Mine_Cage_01 interior rails meeting station track + slipper shoe & I-beam
render_cam((-0.42, 3.48, 0.62), (-0.95, 4.18, 0.24), "BA_closeup_cage_shoes.png", lens=28.0)

# Close-up 2 (45cm): BlindShaftTop hoist drum, cable wraps, pillow block & brake rim
render_cam((2.20, 2.75, 29.85), (4.05, 5.20, 29.25), "BA_closeup_winch_ladder.png", lens=26.0)

# -------------------------------------------------------------------------------------------------
# 5. TrackSwitch + Airlock + Curve30 PBR First-Person & Rail Close-Up
# -------------------------------------------------------------------------------------------------
clear_scene()
set_cycles(samples=48, res=(1280, 720), world_bright=0.004, exposure=0.65)
place_piece(g["build_track_switch"], loc=(0, 0, 0))
place_piece(g["build_airlock"], loc=(0, 10, 0))
place_piece(g["build_curve30"], loc=(0, 20, 0))

add_point_light((0.0, -3.0, 2.75), 180.0)
add_point_light((0.0, 0.5, 2.75), 220.0)
add_point_light((-1.5, -2.5, 1.70), 95.0)
add_point_light((0.0, 4.5, 2.75), 180.0)
add_point_light((0.0, 10.0, 2.75), 220.0)
add_point_light((-3.1, 10.0, 2.15), 80.0)
add_point_light((0.0, 15.5, 2.75), 180.0)
add_point_light((1.0, 24.5, 2.75), 200.0)

render_cam((0.35, -3.6, 1.65), (-0.10, 11.5, 1.35), "BA_fp_switch_airlock.png", lens=22.0)

# Close-up 3 (40cm): TrackSwitch cast-iron stand, bolted tie-plates, rail clips & beveled sleepers
render_cam((-1.15, -4.15, 0.78), (-1.68, -3.40, 0.36), "BA_closeup_rails_switch.png", lens=28.0)

# Close-up 4 (35cm): Track & 3D coal ballast close-up matching user screenshot angle
render_cam((-0.88, -4.45, 0.46), (-0.70, -3.55, 0.18), "BA_closeup_track_ballast.png", lens=28.0)
