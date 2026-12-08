"""Option D2 geological breakup for all 38 cliffs in Prefabs/Rocks/Cliffs/.

Refinements over Option D v1:
  - Strictly horizontal World-Z strata shifted per ~12 m rock buttress via pure 2D XY
    subsidence noise z_sub(X, Y) in [-1.35, +1.35] m (zero diagonal tilt).
  - Independent lateral interruption masks break horizontal bands every ~6-14 m
    and distribute secondary beds vertically across the full cliff height.
  - Layer 4 (SandstonePale / worn_rock_natural_01) repeat tightened from 3.5 m to 2.1 m
    with DetNormal_4 1.45 & MaskSharpness_4 0.85 for crisp close-up rock grain.

Modes:
  --pilot-only   Write ONLY to brain/opt34_benchmark/d2_pilot/ (zero addon edits) and build D1v1 vs D2 grids.
  --all          Roll out 2K <Cliff>_MCR.tif, 4K <Cliff>_MASK.tif, .edds.meta, and .emat updates across all 38 cliffs.
  --only A,B     Roll out only specific cliffs.

Run inside Blender 5.2 GPU (--factory-startup --python-exit-code 1):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/apply_cliffs_option_d2.py -- --pilot-only
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLIFFS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs")
sys.path.insert(0, HERE)
import integrate_meshy_cliffs as imc
import upgrade_existing_cliffs_d3 as ued

BACKUP_MASK_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\fd129480-ef92-42c0-9507-aab2ba2b6533\scratch\old_cliffs_mask_backup"
BENCH_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\fd129480-ef92-42c0-9507-aab2ba2b6533\opt34_benchmark"
PILOT_DIR = os.path.join(BENCH_DIR, "d2_pilot")

SANDSTONE_4 = ued.SANDSTONE_4

FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["10010", "10010", "10010", "11111", "00010", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def log(msg: str):
    print(f"[OPT_D2] {msg}", flush=True)


def upsample2x_bilinear(arr2d: np.ndarray) -> np.ndarray:
    """Fast 2x bilinear upsample of a (H, W) float32 array -> (2H, 2W)."""
    H, W = arr2d.shape
    a = arr2d
    ax = np.empty((H, W * 2), dtype=np.float32)
    ax[:, 0::2] = a
    ax[:, 1:-1:2] = 0.5 * (a[:, :-1] + a[:, 1:])
    ax[:, -1] = a[:, -1]
    out = np.empty((H * 2, W * 2), dtype=np.float32)
    out[0::2, :] = ax
    out[1:-1:2, :] = 0.5 * (ax[:-1, :] + ax[1:, :])
    out[-1, :] = ax[-1, :]
    return out


def generate_d2_maps(cliff: str, mcr_out: str, mask_out: str, src_mask_path: str):
    """Bake 3 seamless 2K passes on LOD0 and synthesize 2K <Cliff>_MCR + 4K <Cliff>_MASK."""
    res = 2048
    folder = os.path.join(CLIFFS_DIR, cliff)
    fbx_path = os.path.join(folder, f"{cliff}.fbx")

    imc.clear_scene()
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    lod0 = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_LOD0")), None)
    if lod0 is None:
        lod0 = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    for o in list(bpy.data.objects):
        if o is not lod0 and o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    lod0.data.uv_layers.active_index = 0
    fade_w = ued.compute_terrain_border_fade(lod0, res, res, width=1.5)

    imc.configure_cycles_gpu(samples=1)
    mat = bpy.data.materials.new(f"{cliff}_D2Bake")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    tex_target = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_target
    lod0.data.materials.clear()
    lod0.data.materials.append(mat)

    g = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.outputs["Position"], sep_p.inputs["Vector"])

    # Pure 2D XY subsidence z_sub(X, Y): horizontal buttresses slumping +/-1.35 m vertically
    mx_sub = nt.nodes.new("ShaderNodeMath"); mx_sub.operation = "MULTIPLY"; mx_sub.inputs[1].default_value = 0.085
    nt.links.new(sep_p.outputs["X"], mx_sub.inputs[0])
    my_sub = nt.nodes.new("ShaderNodeMath"); my_sub.operation = "MULTIPLY"; my_sub.inputs[1].default_value = 0.085
    nt.links.new(sep_p.outputs["Y"], my_sub.inputs[0])
    cmb_sub = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(mx_sub.outputs["Value"], cmb_sub.inputs["X"])
    nt.links.new(my_sub.outputs["Value"], cmb_sub.inputs["Y"])
    cmb_sub.inputs["Z"].default_value = 0.0
    n_sub = nt.nodes.new("ShaderNodeTexNoise")
    n_sub.inputs["Scale"].default_value = 1.0; n_sub.inputs["Detail"].default_value = 1.5; n_sub.inputs["Roughness"].default_value = 0.35
    nt.links.new(cmb_sub.outputs["Vector"], n_sub.inputs["Vector"])
    mr_sub = nt.nodes.new("ShaderNodeMapRange"); mr_sub.clamp = True; mr_sub.interpolation_type = "SMOOTHSTEP"
    mr_sub.inputs["From Min"].default_value = 0.28; mr_sub.inputs["From Max"].default_value = 0.72
    mr_sub.inputs["To Min"].default_value = -1.35; mr_sub.inputs["To Max"].default_value = 1.35
    nt.links.new(n_sub.outputs["Fac"], mr_sub.inputs["Value"])

    # Gentle geological wave z_und
    n_und = nt.nodes.new("ShaderNodeTexNoise")
    n_und.inputs["Scale"].default_value = 0.07; n_und.inputs["Detail"].default_value = 2.0
    nt.links.new(g.outputs["Position"], n_und.inputs["Vector"])
    u_sub = nt.nodes.new("ShaderNodeMath"); u_sub.operation = "SUBTRACT"; u_sub.inputs[1].default_value = 0.5
    nt.links.new(n_und.outputs["Fac"], u_sub.inputs[0])
    z_und = nt.nodes.new("ShaderNodeMath"); z_und.operation = "MULTIPLY"; z_und.inputs[1].default_value = 0.30
    nt.links.new(u_sub.outputs["Value"], z_und.inputs[0])

    # z_eff = Pos.Z + z_sub + z_und
    z_a = nt.nodes.new("ShaderNodeMath"); z_a.operation = "ADD"
    nt.links.new(sep_p.outputs["Z"], z_a.inputs[0]); nt.links.new(mr_sub.outputs["Result"], z_a.inputs[1])
    z_eff = nt.nodes.new("ShaderNodeMath"); z_eff.operation = "ADD"
    nt.links.new(z_a.outputs["Value"], z_eff.inputs[0]); nt.links.new(z_und.outputs["Value"], z_eff.inputs[1])

    def make_noise(sx, sy, sz_sock, sz_mul, off_x=0.0, off_y=0.0, detail=2.5, rough=0.45):
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MULTIPLY_ADD"; mx.inputs[1].default_value = sx; mx.inputs[2].default_value = off_x
        nt.links.new(sep_p.outputs["X"], mx.inputs[0])
        my = nt.nodes.new("ShaderNodeMath"); my.operation = "MULTIPLY_ADD"; my.inputs[1].default_value = sy; my.inputs[2].default_value = off_y
        nt.links.new(sep_p.outputs["Y"], my.inputs[0])
        mz = nt.nodes.new("ShaderNodeMath"); mz.operation = "MULTIPLY"; mz.inputs[1].default_value = sz_mul
        nt.links.new(sz_sock, mz.inputs[0])
        cmb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(mx.outputs["Value"], cmb.inputs["X"])
        nt.links.new(my.outputs["Value"], cmb.inputs["Y"])
        nt.links.new(mz.outputs["Value"], cmb.inputs["Z"])
        tn = nt.nodes.new("ShaderNodeTexNoise")
        tn.inputs["Scale"].default_value = 1.0; tn.inputs["Detail"].default_value = detail; tn.inputs["Roughness"].default_value = rough
        nt.links.new(cmb.outputs["Vector"], tn.inputs["Vector"])
        return tn.outputs["Fac"]

    sock_sbroad = make_noise(0.045, 0.045, z_eff.outputs["Value"], 0.95, detail=2.5, rough=0.45)
    sock_smed = make_noise(0.065, 0.065, z_eff.outputs["Value"], 2.15, detail=2.5, rough=0.48)
    sock_brkb = make_noise(0.13, 0.13, sep_p.outputs["Z"], 0.16, off_x=17.3, off_y=5.1, detail=2.2, rough=0.45)
    sock_brkg = make_noise(0.14, 0.14, sep_p.outputs["Z"], 0.18, off_x=-11.7, off_y=23.4, detail=2.2, rough=0.45)
    sock_patch = make_noise(0.065, 0.065, sep_p.outputs["Z"], 0.045, detail=2.5, rough=0.52)
    sock_str = make_noise(0.85, 0.85, sep_p.outputs["Z"], 0.085, detail=3.5, rough=0.55)

    bpy.ops.object.select_all(action="DESELECT")
    lod0.select_set(True)
    bpy.context.view_layer.objects.active = lod0

    def bake_rgb(r_s, g_s, b_s, name):
        cmb = nt.nodes.new("ShaderNodeCombineColor")
        if r_s is not None: nt.links.new(r_s, cmb.inputs["Red"])
        if g_s is not None: nt.links.new(g_s, cmb.inputs["Green"])
        if b_s is not None: nt.links.new(b_s, cmb.inputs["Blue"])
        else: cmb.inputs["Blue"].default_value = 1.0
        nt.links.new(cmb.outputs["Color"], em.inputs["Color"])
        img = imc.make_bake_image(name, res, is_float=True)
        tex_target.image = img
        bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
        arr = imc.img_to_np(img, res)
        bpy.data.images.remove(img)
        return arr

    p1 = bake_rgb(sock_sbroad, sock_smed, sock_brkb, "_bk_p1")
    p2 = bake_rgb(sock_brkg, sock_patch, sock_str, "_bk_p2")

    pz_scaled = nt.nodes.new("ShaderNodeMath"); pz_scaled.operation = "MULTIPLY"; pz_scaled.inputs[1].default_value = 0.025
    nt.links.new(sep_p.outputs["Z"], pz_scaled.inputs[0])
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(g.outputs["Normal"], sep_n.inputs["Vector"])
    nz_01 = nt.nodes.new("ShaderNodeMath"); nz_01.operation = "MULTIPLY_ADD"; nz_01.inputs[1].default_value = 0.5; nz_01.inputs[2].default_value = 0.5
    nt.links.new(sep_n.outputs["Z"], nz_01.inputs[0])
    p3 = bake_rgb(pz_scaled.outputs["Value"], nz_01.outputs["Value"], None, "_bk_p3")

    valid_2k = p3[..., 2] > 0.5
    s_broad, s_med, brk_b = p1[..., 0], p1[..., 1], p1[..., 2]
    brk_g, n_patch, n_str = p2[..., 0], p2[..., 1], p2[..., 2]
    pz = p3[..., 0] * 40.0
    nz = p3[..., 1] * 2.0 - 1.0

    # Read 4K AO and original 4K MASK
    orig_mask_4k = imc.read_tif_np(src_mask_path)[..., :3]
    ao_4k = imc.read_tif_np(os.path.join(folder, f"{cliff}_NMO.tif"))[..., 3]
    ao_2k = ao_4k.reshape(res, 2, res, 2).mean(axis=(1, 3))

    w_top = np.clip((0.72 - nz) / 0.34, 0.0, 1.0)
    w_bot = np.clip((pz - 0.15) / 1.0, 0.0, 1.0)
    w_wall = w_top * w_bot * (1.0 - fade_w)
    steep_w = np.clip((0.55 - np.abs(nz)) / 0.35, 0.0, 1.0)

    # Lateral interruption masks (break beds every ~6-14 m)
    m_brk_b = np.clip((brk_b - 0.36) / 0.24, 0.0, 1.0)
    m_brk_g = np.clip((brk_g - 0.38) / 0.24, 0.0, 1.0)

    # ---- 1. 2K GlobalMCRMap ----
    sb_c = np.clip((s_broad - 0.5) * 3.6, -1.0, 1.0) * (0.25 + 0.75 * m_brk_b)
    sm_c = np.clip((s_med - 0.5) * 3.2, -1.0, 1.0) * (0.25 + 0.75 * m_brk_g)
    strata_delta = 0.20 * sb_c + 0.10 * sm_c
    patch_delta = np.clip((n_patch - 0.5) * 3.0, -1.0, 1.0) * 0.13

    streak_mask = np.clip((n_str - 0.52) / 0.13, 0.0, 1.0) ** 1.3
    crev_w = 0.45 + 0.55 * np.clip((0.92 - ao_2k) / 0.25, 0.0, 1.0)
    streak_delta = -0.22 * streak_mask * steep_w * crev_w

    dust_w = np.clip((2.3 - pz) / 2.1, 0.0, 1.0) * w_top * (1.0 - fade_w)
    dust_delta = 0.11 * dust_w

    r_d = (strata_delta * 1.18 + patch_delta * 1.08 + streak_delta * 0.88 + dust_delta * 1.12) * (w_wall + dust_w * (1.0 - w_wall))
    g_d = (strata_delta * 0.90 + patch_delta * 0.95 + streak_delta * 1.00 + dust_delta * 0.96) * (w_wall + dust_w * (1.0 - w_wall))
    b_d = (strata_delta * 0.62 + patch_delta * 0.82 + streak_delta * 1.12 + dust_delta * 0.72) * (w_wall + dust_w * (1.0 - w_wall))

    for arr_d in (r_d, g_d, b_d):
        if valid_2k.any():
            arr_d -= float(arr_d[valid_2k].mean()) * 0.75

    mcr_r = np.clip(0.5 + r_d, 0.18, 0.82)
    mcr_g = np.clip(0.5 + g_d, 0.18, 0.82)
    mcr_b = np.clip(0.5 + b_d, 0.18, 0.82)
    mcr_a = np.clip(0.5 + (-0.10 * strata_delta - 0.13 * streak_mask * steep_w + 0.11 * dust_w) * w_wall, 0.28, 0.72)

    mcr = np.stack([mcr_r, mcr_g, mcr_b, mcr_a], axis=-1).astype(np.float32)
    mcr[~valid_2k] = (0.5, 0.5, 0.5, 0.5)
    mcr = imc.dilate_rgb_or_rgba(mcr, valid_2k, passes=8)
    imc.save_tiff_8bit(mcr, mcr_out, has_alpha=True)

    # ---- 2. 4K Horizontal Subsided & Interrupted _MASK.tif ----
    sb_4k = upsample2x_bilinear(s_broad)
    sm_4k = upsample2x_bilinear(s_med)
    mb_4k = upsample2x_bilinear(m_brk_b)
    mg_4k = upsample2x_bilinear(m_brk_g)
    ww_4k = upsample2x_bilinear(w_wall)
    # Valid 4K mask derived from valid_2k upsampled cleanly (or coverage near seams)
    valid_4k = np.repeat(np.repeat(valid_2k, 2, axis=0), 2, axis=1)

    orig_r = orig_mask_4k[..., 0]
    orig_g = orig_mask_4k[..., 1]
    orig_b = orig_mask_4k[..., 2]

    # B (Layer 4 - SandstonePale @ 2.1m): primary broken beds + offset thinner vertical-distributed beds
    b_prim = np.clip((sb_4k - 0.45) / 0.08, 0.0, 1.0) * (0.15 + 0.85 * mb_4k)
    b_sec = np.clip((sm_4k - 0.52) / 0.075, 0.0, 1.0) * (0.20 + 0.80 * (1.0 - mb_4k)) * 0.55
    b_add = np.clip(np.maximum(b_prim, b_sec), 0.0, 0.82) * ww_4k
    new_b = np.maximum(orig_b * (1.0 - 0.20 * ww_4k), b_add)

    # G (Layer 3 - Scree @ 2.8m): recessed beds interrupted independently + crevices
    g_bed = (np.clip((0.43 - sb_4k) / 0.075, 0.0, 1.0) * 0.70 + np.clip((0.42 - sm_4k) / 0.07, 0.0, 1.0) * 0.45) * (0.20 + 0.80 * mg_4k)
    g_crev = np.clip((0.82 - ao_4k) / 0.22, 0.0, 1.0) * 0.45
    g_add = np.clip(g_bed + g_crev, 0.0, 0.88) * ww_4k
    new_g = np.maximum(orig_g, g_add)

    budget = np.maximum(0.0, 0.97 - orig_r)
    gb_sum = new_g + new_b
    scale_gb = np.where(gb_sum > budget, budget / np.maximum(gb_sum, 1e-6), 1.0)
    new_g *= scale_gb
    new_b *= scale_gb

    mask_4k = np.stack([orig_r, new_g, new_b], axis=-1).astype(np.float32)
    mask_4k[~valid_4k] = 0.0
    mask_4k = imc.dilate_rgb_or_rgba(mask_4k, valid_4k, passes=12)
    imc.save_tiff_8bit(mask_4k, mask_out, has_alpha=False)

    om = orig_mask_4k[valid_4k].mean(axis=0)
    nm = mask_4k[valid_4k].mean(axis=0)
    log(
        f"  {cliff}: MCR mean={mcr[valid_2k,:3].mean(0).round(3).tolist()} std={mcr[valid_2k,:3].std(0).round(3).tolist()} | "
        f"MASK Base/R/G/B=({1-om.sum():.3f}/{om[0]:.3f}/{om[1]:.3f}/{om[2]:.3f}) -> ({1-nm.sum():.3f}/{nm[0]:.3f}/{nm[1]:.3f}/{nm[2]:.3f})"
    )


def _setup_cycles(res_x=1152, res_y=720, samples=24):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("HIP", "OPTIX", "CUDA", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type != "CPU")
                scene.cycles.device = "GPU"
                break
        except Exception:
            continue
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -1.1

    world = bpy.data.worlds.new("Sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(34)
    sky.sun_rotation = math.radians(42)
    bg.inputs["Strength"].default_value = 0.25
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun = bpy.data.lights.new("Sun", type="SUN")
    sun.energy = 2.4
    sun.angle = math.radians(1.5)
    sun_ob = bpy.data.objects.new("Sun", sun)
    scene.collection.objects.link(sun_ob)
    sun_ob.rotation_euler = (math.radians(56), 0.0, math.radians(-38))

    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


def _edds_to_tif(ref: str) -> str:
    clean = re.sub(r'^\{[0-9A-F]{16}\}', '', ref.strip('"'))
    return os.path.join(ADDON, clean.replace(".edds", ".tif").replace("/", os.sep))


def _load_img(path, cs="Non-Color"):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = cs
    return img


def _parse_emat(emat_path: str) -> dict:
    txt = open(emat_path, encoding="utf-8").read()
    m_par = re.match(r'^MatPBRMulti\s*:\s*"([^"]+)"', txt)
    merged = {}
    if m_par:
        par = _edds_to_tif(m_par.group(1)).replace(".tif", ".emat")
        if os.path.exists(par):
            merged = _parse_emat(par)
    mc = re.search(r'^ Color\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)', txt, re.MULTILINE)
    merged["Color"] = tuple(float(mc.group(k)) for k in (1, 2, 3)) if mc else merged.get("Color", (1.0, 1.0, 1.0))
    for k in ("MaskMap", "GlobalNMOMap"):
        m = re.search(rf'^ {k}\s+"([^"]+)"', txt, re.MULTILINE)
        if m: merged[k] = m.group(1)
    for k in ("NormalPower", "GlobalLayerGlobalAO", "CavityFromAO"):
        m = re.search(rf'^ {k}\s+([0-9.]+)', txt, re.MULTILINE)
        if m: merged[k] = float(m.group(1))
    for i in range(1, 5):
        mb = re.search(rf'^ BCR_{i}\s+"([^"]+)"', txt, re.MULTILINE)
        mn = re.search(rf'^ NMO_{i}\s+"([^"]+)"', txt, re.MULTILINE)
        mc_i = re.search(rf'^ Color_{i}\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)', txt, re.MULTILINE)
        md = re.search(rf'^ DetNormal_{i}\s+([0-9.]+)', txt, re.MULTILINE)
        mu = re.search(rf'^ UVTransform_{i} MatUVTransform[^\n]*\n(.*?)^\s*\}}', txt, re.MULTILINE | re.DOTALL)
        if mb: merged[f"BCR_{i}"] = _edds_to_tif(mb.group(1))
        if mn: merged[f"NMO_{i}"] = _edds_to_tif(mn.group(1))
        if mc_i: merged[f"Color_{i}"] = tuple(float(mc_i.group(k)) for k in (1, 2, 3))
        elif f"Color_{i}" not in merged: merged[f"Color_{i}"] = (1.0, 1.0, 1.0)
        if md: merged[f"DetNormal_{i}"] = float(md.group(1))
        elif f"DetNormal_{i}" not in merged: merged[f"DetNormal_{i}"] = 1.25
        if mu:
            tu = re.search(r'TilingU ([0-9.]+)', mu.group(1))
            rot = re.search(r'Rotation ([0-9.]+)', mu.group(1))
            merged[f"Tiling_{i}"] = float(tu.group(1)) if tu else 20.0
            merged[f"Rot_{i}"] = float(rot.group(1)) if rot else 0.0
    return merged


def _build_d2_mat(asset: str, variant: str, uv_names: list, mcr_path: str, mask_path: str, t4_override: float):
    dd = os.path.join(CLIFFS_DIR, asset, "Data")
    ep = os.path.join(dd, f"{asset}.emat" if variant == "Red" else f"{asset}_Sandstone.emat")
    cfg = _parse_emat(ep)
    cfg["Tiling_4"] = t4_override
    cfg["DetNormal_4"] = 1.45

    mat = bpy.data.materials.new(f"{asset}_{variant}_D2")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uv_node = nt.nodes.new("ShaderNodeUVMap"); uv_node.uv_map = uv_names[0]
    tex_mask = nt.nodes.new("ShaderNodeTexImage"); tex_mask.image = _load_img(mask_path, "Non-Color")
    nt.links.new(uv_node.outputs["UV"], tex_mask.inputs["Vector"])
    sep_mask = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex_mask.outputs["Color"], sep_mask.inputs["Color"])

    global_tint = cfg["Color"]
    cols, rghs, nrms = [], [], []
    for i in range(1, 5):
        mp = nt.nodes.new("ShaderNodeMapping")
        til = cfg[f"Tiling_{i}"]
        mp.inputs["Scale"].default_value = (til, til, 1.0)
        if cfg.get(f"Rot_{i}", 0.0):
            mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(cfg[f"Rot_{i}"]))
        nt.links.new(uv_node.outputs["UV"], mp.inputs["Vector"])
        tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = _load_img(cfg[f"BCR_{i}"], "sRGB")
        nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
        ci = cfg[f"Color_{i}"]
        mul.inputs[7].default_value = tuple(ci[k] * global_tint[k] for k in range(3)) + (1.0,)
        nt.links.new(tb.outputs["Color"], mul.inputs[6])
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = _load_img(cfg[f"NMO_{i}"], "Non-Color")
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
        cols.append(mul.outputs[2]); rghs.append(tb.outputs["Alpha"]); nrms.append(tn.outputs["Color"])

    def blend(socks, is_col=True):
        cur = socks[0]
        for idx, ch in enumerate(("Red", "Green", "Blue"), 1):
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA" if is_col else "FLOAT"
            nt.links.new(sep_mask.outputs[ch], mx.inputs["Factor"])
            if is_col: nt.links.new(cur, mx.inputs[6]); nt.links.new(socks[idx], mx.inputs[7]); cur = mx.outputs[2]
            else: nt.links.new(cur, mx.inputs[2]); nt.links.new(socks[idx], mx.inputs[3]); cur = mx.outputs[0]
        return cur

    col_mix = blend(cols, True)
    rgh_mix = blend(rghs, False)
    nrm_det = blend(nrms, True)

    tex_mcr = nt.nodes.new("ShaderNodeTexImage"); tex_mcr.image = _load_img(mcr_path, "Non-Color")
    nt.links.new(uv_node.outputs["UV"], tex_mcr.inputs["Vector"])
    ov_c = nt.nodes.new("ShaderNodeMix"); ov_c.data_type = "RGBA"; ov_c.blend_type = "OVERLAY"; ov_c.inputs["Factor"].default_value = 0.90
    nt.links.new(col_mix, ov_c.inputs[6]); nt.links.new(tex_mcr.outputs["Color"], ov_c.inputs[7])
    ov_r = nt.nodes.new("ShaderNodeMix"); ov_r.data_type = "FLOAT"; ov_r.inputs["Factor"].default_value = 0.25
    nt.links.new(rgh_mix, ov_r.inputs[2]); nt.links.new(tex_mcr.outputs["Alpha"], ov_r.inputs[3])

    def dx_to_gl(sock, strength):
        sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(sock, sep.inputs["Color"])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        nt.links.new(sep.outputs["Green"], inv.inputs[1])
        cmb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(sep.outputs["Red"], cmb.inputs["Red"]); nt.links.new(inv.outputs["Value"], cmb.inputs["Green"]); cmb.inputs["Blue"].default_value = 1.0
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.space = "TANGENT"; nm.inputs["Strength"].default_value = strength
        nt.links.new(cmb.outputs["Color"], nm.inputs["Color"])
        return nm.outputs["Normal"]

    n_det = dx_to_gl(nrm_det, 1.5)
    tex_gnmo = nt.nodes.new("ShaderNodeTexImage"); tex_gnmo.image = _load_img(_edds_to_tif(cfg["GlobalNMOMap"]), "Non-Color")
    nt.links.new(uv_node.outputs["UV"], tex_gnmo.inputs["Vector"])
    ao_pow = nt.nodes.new("ShaderNodeMath"); ao_pow.operation = "POWER"; ao_pow.inputs[1].default_value = cfg.get("GlobalLayerGlobalAO", 1.2)
    nt.links.new(tex_gnmo.outputs["Alpha"], ao_pow.inputs[0])
    ao_tint = nt.nodes.new("ShaderNodeMix"); ao_tint.data_type = "RGBA"; ao_tint.blend_type = "MULTIPLY"
    ao_tint.inputs["Factor"].default_value = min(0.82, 0.45 + cfg.get("CavityFromAO", 0.2))
    nt.links.new(ov_c.outputs[2], ao_tint.inputs[6]); nt.links.new(ao_pow.outputs["Value"], ao_tint.inputs[7])
    nt.links.new(ao_tint.outputs[2], bsdf.inputs["Base Color"])

    n_glob = dx_to_gl(tex_gnmo.outputs["Color"], cfg.get("NormalPower", 1.25))
    vadd = nt.nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"; nt.links.new(n_glob, vadd.inputs[0]); nt.links.new(n_det, vadd.inputs[1])
    vnorm = nt.nodes.new("ShaderNodeVectorMath"); vnorm.operation = "NORMALIZE"; nt.links.new(vadd.outputs["Vector"], vnorm.inputs[0])
    nt.links.new(vnorm.outputs["Vector"], bsdf.inputs["Normal"])
    nt.links.new(ov_r.outputs[0], bsdf.inputs["Roughness"])
    return mat


def _draw_bar(img_rgba: np.ndarray, text: str, scale=4):
    text = text.upper()
    pad_x, pad_y = 14, 12
    w_txt = len(text) * 6 * scale
    h_bar = 7 * scale + pad_y * 2
    w_bar = min(img_rgba.shape[1], w_txt + pad_x * 2)
    img_rgba[:h_bar, :w_bar, :3] = img_rgba[:h_bar, :w_bar, :3] * 0.22 + np.array((0.06, 0.06, 0.07), dtype=np.float32) * 0.78
    img_rgba[h_bar - 2:h_bar, :w_bar, :3] = (0.85, 0.55, 0.30)
    cx = pad_x
    for ch in text:
        for gy, row in enumerate(FONT_5X7.get(ch, FONT_5X7[" "])):
            for gx, bit in enumerate(row):
                if bit == "1":
                    y0, x0 = pad_y + gy * scale, cx + gx * scale
                    if y0 + scale <= h_bar and x0 + scale <= w_bar:
                        img_rgba[y0:y0 + scale, x0:x0 + scale, :3] = (0.98, 0.98, 0.96)
        cx += 6 * scale


def _save_1x2_cmp(left_png: str, right_png: str, out_png: str):
    W, H = 1152, 720
    canvas = np.zeros((H, W * 2, 4), dtype=np.float32)
    for col, (png, lbl) in enumerate(((left_png, "D V1 (DURCHGEHEND / 3.5M L4)"), (right_png, "D2 (VERSATZ + UNTERBRUCH / 2.1M L4)"))):
        img = bpy.data.images.load(png, check_existing=False)
        px = np.empty(W * H * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        arr = px.reshape(H, W, 4)[::-1].copy()
        _draw_bar(arr, lbl, scale=4)
        canvas[:, col * W:(col + 1) * W] = arr
    canvas[:, W - 2:W + 2, :3] = (0.12, 0.12, 0.14)
    out_img = bpy.data.images.new("_cmp", width=W * 2, height=H, alpha=False, float_buffer=False)
    out_img.pixels.foreach_set(canvas[::-1].ravel())
    out_img.filepath_raw = out_png
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    log(f"  saved 1x2 comparison {out_png}")


def run_pilot():
    os.makedirs(PILOT_DIR, exist_ok=True)
    pilot_specs = [
        ("Cliff_ErodedSandstoneWall", {"Red": ["front18m", "mid", "closeup40cm"]}),
        ("Cliff_DesertCliffSolid04", {"Red": ["front18m", "mid", "closeup40cm"], "Sandstone": ["front18m", "mid"]}),
    ]
    for asset, cam_plan in pilot_specs:
        mcr_p = os.path.join(PILOT_DIR, f"{asset}_MCR_d2.tif")
        mask_p = os.path.join(PILOT_DIR, f"{asset}_MASK_d2.tif")
        orig_mask_p = os.path.join(CLIFFS_DIR, asset, f"{asset}_MASK.tif")
        generate_d2_maps(asset, mcr_p, mask_p, orig_mask_p)

        m_per_uv = float(json.load(open(os.path.join(CLIFFS_DIR, asset, f"{asset}_report.json"), encoding="utf-8"))["m_per_uv_unit"])
        t4 = round(m_per_uv / 2.1, 1)

        imc.clear_scene()
        scene, cam = _setup_cycles(1152, 720, 24)
        bpy.ops.import_scene.fbx(filepath=os.path.join(CLIFFS_DIR, asset, f"{asset}.fbx"))
        lod0 = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_LOD0")), None)
        if lod0 is None:
            lod0 = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
        for o in list(bpy.data.objects):
            if o not in (lod0, cam) and o.type == "MESH":
                bpy.data.objects.remove(o, do_unlink=True)
        uv_names = [u.name for u in lod0.data.uv_layers]

        nv = len(lod0.data.vertices)
        co = np.empty(nv * 3, dtype=np.float32)
        lod0.data.vertices.foreach_get("co", co)
        M = np.array(lod0.matrix_world, dtype=np.float32)
        w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        lo, hi = w.min(axis=0), w.max(axis=0)
        dims = hi - lo
        center = Vector(((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, (lo[2] + hi[2]) * 0.5))

        M_w, R_w = lod0.matrix_world, lod0.matrix_world.to_3x3()
        target_z = lo[2] + dims[2] * 0.42
        best_poly, best_score = None, 1e18
        for p in lod0.data.polygons:
            wn = (R_w @ p.normal).normalized()
            if wn.y < -0.55 and abs(wn.z) < 0.45:
                wc = M_w @ p.center
                sc = abs(wc.x - center.x) * 0.7 + abs(wc.z - target_z) * 1.2 + (wc.y - lo[1]) * 0.7
                if sc < best_score:
                    best_score = sc; best_poly = (wc, wn)
        hit, hn = best_poly if best_poly else (center, Vector((0.0, -1.0, 0.0)))
        front_dist = max(20.0, dims[0] * 0.52)
        cameras = {
            "front18m": (Vector((center.x, lo[1] - front_dist, lo[2] + dims[2] * 0.48)), center, 35.0),
            "mid": (hit + Vector((hn.x, hn.y, 0.12)).normalized() * 10.5 + Vector((0.0, 0.0, 1.0)), hit, 35.0),
            "closeup40cm": (hit + hn * 0.44, hit, 28.0),
        }

        for var, cks in cam_plan.items():
            mat = _build_d2_mat(asset, var, uv_names, mcr_p, mask_p, t4)
            for i in range(len(lod0.data.materials)):
                lod0.data.materials[i] = mat
            for ck in cks:
                eye, look, lens = cameras[ck]
                cam.location = eye
                cam.rotation_euler = (look - eye).to_track_quat("-Z", "Y").to_euler()
                cam.data.lens = lens
                d2_png = os.path.join(PILOT_DIR, f"{asset}_{ck}_{var}_D2.png")
                scene.render.filepath = d2_png
                bpy.ops.render.render(write_still=True)
                d1v1_png = os.path.join(BENCH_DIR, f"{asset}_{ck}_{var}_D_Opt34_Combo.png")
                if os.path.exists(d1v1_png):
                    _save_1x2_cmp(d1v1_png, d2_png, os.path.join(PILOT_DIR, f"cmp_{asset}_{ck}_{var}.png"))
    log("PILOT_D2_DONE")


def update_single_uv_emats_d2(cliff: str, m_per_uv: float, mcr_guid: str):
    data_dir = os.path.join(CLIFFS_DIR, cliff, "Data")
    mcr_ref = f"{{{mcr_guid}}}Prefabs/Rocks/Cliffs/{cliff}/{cliff}_MCR.edds"
    t4 = round(m_per_uv / 2.1, 1)
    updated = 0
    for ep in sorted(glob.glob(os.path.join(data_dir, "*.emat"))):
        if "_terrain" in os.path.basename(ep):
            continue
        raw = open(ep, encoding="utf-8").read()
        nl = "\r\n" if "\r\n" in raw else "\n"
        txt = raw.replace("\r\n", "\n").rstrip()
        first = txt.splitlines()[0]
        if re.match(r'^MatPBRMulti\s*:', first) or not first.startswith("MatPBRMulti"):
            continue

        txt = ued._update_uvtransform_block(txt, 4, t4)
        lines = txt.splitlines()
        # Insert GlobalMCRMap, OverlayBlackPower, OverlayWhitePower right before MaskMap
        lines = [ln for ln in lines if not re.match(r'^ (GlobalMCRMap|OverlayBlackPower|OverlayWhitePower)\s+', ln)]
        mask_idx = next((i for i, ln in enumerate(lines) if re.match(r'^ MaskMap\s+', ln)), 2)
        lines.insert(mask_idx, f' GlobalMCRMap "{mcr_ref}"')
        lines.insert(mask_idx + 1, " OverlayBlackPower 0.55")
        lines.insert(mask_idx + 2, " OverlayWhitePower 0.45")

        ued._upsert_slot_prop(lines, 4, "DetNormal_4", "1.45")
        ued._upsert_slot_prop(lines, 4, "MaskSharpness_4", "0.85")

        with open(ep, "w", newline="", encoding="utf-8") as f:
            f.write(("\n".join(lines) + "\n").replace("\n", nl))
        updated += 1
    log(f"  updated {updated} .emat file(s) (GlobalMCRMap + L4 @ 2.1m -> Tiling {t4})")


def update_sandstone4_d2(cliff: str):
    ep = os.path.join(CLIFFS_DIR, cliff, "Data", f"{cliff}.emat")
    raw = open(ep, encoding="utf-8").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    txt = ued._update_uvtransform_block(raw.replace("\r\n", "\n").rstrip(), 4, 4.8)
    lines = txt.splitlines()
    ued._upsert_slot_prop(lines, 4, "DetNormal_4", "1.45")
    ued._upsert_slot_prop(lines, 4, "MaskSharpness_4", "0.85")
    with open(ep, "w", newline="", encoding="utf-8") as f:
        f.write(("\n".join(lines) + "\n").replace("\n", nl))
    log(f"  {cliff}: material-only D2 Layer 4 update (Tiling 4.8, DetNormal_4 1.45)")


def rollout_cliff(cliff: str):
    if cliff in SANDSTONE_4:
        update_sandstone4_d2(cliff)
        return
    folder = os.path.join(CLIFFS_DIR, cliff)
    mask_tif = os.path.join(folder, f"{cliff}_MASK.tif")
    backup_mask = os.path.join(BACKUP_MASK_DIR, f"{cliff}_MASK.tif")
    os.makedirs(BACKUP_MASK_DIR, exist_ok=True)
    if not os.path.exists(backup_mask):
        shutil.copy2(mask_tif, backup_mask)
        log(f"  backed up original MASK -> {backup_mask}")

    mcr_tif = os.path.join(folder, f"{cliff}_MCR.tif")
    generate_d2_maps(cliff, mcr_tif, mask_tif, backup_mask)

    mcr_guid = imc.guid(f"{cliff}_MCR")
    mcr_meta = os.path.join(folder, f"{cliff}_MCR.edds.meta")
    with open(mcr_meta, "w", newline="\n", encoding="utf-8") as f:
        f.write(imc.tex_meta_text(mcr_guid, f"Prefabs/Rocks/Cliffs/{cliff}/{cliff}_MCR.edds", "TextureMask.conf"))

    m_per_uv = float(json.load(open(os.path.join(folder, f"{cliff}_report.json"), encoding="utf-8"))["m_per_uv_unit"])
    update_single_uv_emats_d2(cliff, m_per_uv, mcr_guid)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot-only", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)

    if args.pilot_only:
        run_pilot()
        return

    all_cliffs = sorted(d for d in os.listdir(CLIFFS_DIR) if d.startswith("Cliff_") and os.path.isdir(os.path.join(CLIFFS_DIR, d)))
    only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
    todo = [c for c in all_cliffs if (args.all and only_set is None) or (only_set and c in only_set)]
    if not todo:
        raise SystemExit("Pass --pilot-only, --all, or --only <Cliff1,Cliff2>")

    log(f"Rolling out Option D2 across {len(todo)} cliff(s) ...")
    for cliff in todo:
        t0 = time.time()
        log(f"=== {cliff} ===")
        rollout_cliff(cliff)
        log(f"=== DONE {cliff} in {time.time()-t0:.1f}s ===")
    log("OPT_D2_ROLLOUT_DONE")


if __name__ == "__main__":
    main()
