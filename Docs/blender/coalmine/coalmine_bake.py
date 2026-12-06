"""Cycles HIP-GPU (CPU fallback) UV2 Weathering Mask & Ambient Occlusion baker for Coal Mine MVP Pack.

Bakes on UVSet 2 ('UVMap_Global'):
  - <Piece>_MCR.tif         (1024x1024 RGB): Real Cycles AO + subtle macro tonal variation
  - <Piece>_GLOBAL_MASK.tif (1024x1024 RGBA):
      R = Damp / Rust / Floor Splash (crevices + low Z + organic noise)
      G = Settled Coal Dust / Worn Steel (upward faces + track zone + noise)
      B = Vertical Seepage Streaks / Peeling Grime (steep walls + anisotropic Z-streaks)
      A = 1.0
"""
import math
import os
import sys
import bpy
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_GATE_DIR = os.path.normpath(os.path.join(_HERE, "..", "farewell_gate"))
if _GATE_DIR not in sys.path:
    sys.path.insert(0, _GATE_DIR)
from tiff_io import save_tiff  # noqa: E402

_RNG = np.random.default_rng(42)
_LAT = _RNG.random((64, 64, 64), dtype=np.float32)


def _vnoise3(px, py, pz):
    """Fast vectorized trilinear 3D value noise on (H, W) coordinate grids."""
    ix = np.floor(px).astype(np.int64)
    iy = np.floor(py).astype(np.int64)
    iz = np.floor(pz).astype(np.int64)
    fx = (px - ix).astype(np.float32)
    fy = (py - iy).astype(np.float32)
    fz = (pz - iz).astype(np.float32)
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    fz = fz * fz * (3.0 - 2.0 * fz)
    out = np.zeros_like(fx)
    for dx in (0, 1):
        wx = fx if dx else (1.0 - fx)
        qx = (ix + dx) & 63
        for dy in (0, 1):
            wxy = wx * (fy if dy else (1.0 - fy))
            qy = (iy + dy) & 63
            for dz in (0, 1):
                w = wxy * (fz if dz else (1.0 - fz))
                out += w * _LAT[qx, qy, (iz + dz) & 63]
    return out


def _fbm3(px, py, pz):
    return (
        0.55 * _vnoise3(px, py, pz)
        + 0.30 * _vnoise3(px * 2.1 + 7.3, py * 2.1 + 13.1, pz * 2.1 + 3.7)
        + 0.15 * _vnoise3(px * 4.7 + 19.2, py * 4.7 + 5.9, pz * 4.7 + 11.4)
    )


def configure_cycles_for_bake(samples=24):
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
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 6
    sc.render.bake.use_clear = True
    if sc.world is None:
        sc.world = bpy.data.worlds.new("CM_BakeWorld")
    sc.world.light_settings.distance = 0.55


def _bake_pass(ob, res, node_builder):
    """Temporarily replace ob materials, bake onto UVMap_Global, return (res, res, 4) float32 top-to-bottom."""
    orig_mats = list(ob.data.materials)
    img = bpy.data.images.new("_tmp_bake", res, res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new("_tmp_bake_mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = img
    nt.nodes.active = tex_n
    bake_type = node_builder(nt)

    for i in range(len(ob.data.materials)):
        ob.data.materials[i] = mat

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type=bake_type)

    buf = np.empty(res * res * 4, np.float32)
    img.pixels.foreach_get(buf)
    arr = buf.reshape(res, res, 4)[::-1].copy()

    for i, m in enumerate(orig_mats):
        ob.data.materials[i] = m
    bpy.data.materials.remove(mat)
    bpy.data.images.remove(img)
    return arr


def bake_piece_masks(ob, piece_name, out_tex_dir, res=1024, track_center_x=True):
    """Bake MCR (AO) and GLOBAL_MASK (R=damp/rust, G=coal dust/wear, B=seepage streaks) on UVMap_Global."""
    configure_cycles_for_bake(samples=24)

    # Activate UVMap_Global for baking while keeping UVMap as render/primary UV0
    uv_layers = ob.data.uv_layers
    uv_layers["UVMap_Global"].active = True

    # Ensure collider / empties don't interfere with AO rays
    hidden_prev = []
    for o in bpy.context.scene.objects:
        if o is not ob and not o.hide_render:
            hidden_prev.append(o)
            o.hide_render = True

    try:
        # 1. Ambient Occlusion pass
        def _ao_nodes(nt):
            out_n = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
            return "AO"

        ao_arr = np.clip(_bake_pass(ob, res, _ao_nodes)[:, :, 0], 0.0, 1.0)

        # 2. World-space Position pass (encoded in [-20..+20] -> [0..1])
        def _pos_nodes(nt):
            out_n = nt.nodes.new("ShaderNodeOutputMaterial")
            emit = nt.nodes.new("ShaderNodeEmission")
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            vec_add = nt.nodes.new("ShaderNodeVectorMath")
            vec_add.operation = "ADD"
            vec_add.inputs[1].default_value = (20.0, 20.0, 20.0)
            vec_mul = nt.nodes.new("ShaderNodeVectorMath")
            vec_mul.operation = "SCALE"
            vec_mul.inputs["Scale"].default_value = 1.0 / 40.0
            nt.links.new(geom.outputs["Position"], vec_add.inputs[0])
            nt.links.new(vec_add.outputs["Vector"], vec_mul.inputs[0])
            nt.links.new(vec_mul.outputs["Vector"], emit.inputs["Color"])
            nt.links.new(emit.outputs["Emission"], out_n.inputs["Surface"])
            return "EMIT"

        pos_enc = _bake_pass(ob, res, _pos_nodes)[:, :, :3]
        wx = pos_enc[:, :, 0] * 40.0 - 20.0
        wy = pos_enc[:, :, 1] * 40.0 - 20.0
        wz = pos_enc[:, :, 2] * 40.0 - 20.0

        # 3. World-space Normal pass (encoded [-1..+1] -> [0..1])
        def _nrm_nodes(nt):
            out_n = nt.nodes.new("ShaderNodeOutputMaterial")
            emit = nt.nodes.new("ShaderNodeEmission")
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            vec_mul = nt.nodes.new("ShaderNodeVectorMath")
            vec_mul.operation = "SCALE"
            vec_mul.inputs["Scale"].default_value = 0.5
            vec_add = nt.nodes.new("ShaderNodeVectorMath")
            vec_add.operation = "ADD"
            vec_add.inputs[1].default_value = (0.5, 0.5, 0.5)
            nt.links.new(geom.outputs["Normal"], vec_mul.inputs[0])
            nt.links.new(vec_mul.outputs["Vector"], vec_add.inputs[0])
            nt.links.new(vec_add.outputs["Vector"], emit.inputs["Color"])
            nt.links.new(emit.outputs["Emission"], out_n.inputs["Surface"])
            return "EMIT"

        nrm_enc = _bake_pass(ob, res, _nrm_nodes)[:, :, :3]
        nz = np.clip(nrm_enc[:, :, 2] * 2.0 - 1.0, -1.0, 1.0)
    finally:
        for o in hidden_prev:
            o.hide_render = False
        uv_layers["UVMap"].active = True

    # Procedural 3D world-space weathering modulation (seam-free across UV islands!)
    n_macro = _fbm3(wx * 0.45, wy * 0.45, wz * 0.45)
    n_streak = _fbm3(wx * 2.4, wy * 2.4, wz * 0.32)
    n_dust = _fbm3(wx * 1.1 + 5.0, wy * 1.1 + 5.0, wz * 1.1)

    crevice = np.clip((1.0 - ao_arr) * 1.65, 0.0, 1.0)
    splash = np.clip((0.85 - wz) / 0.85, 0.0, 1.0)
    up_facing = np.clip((nz - 0.20) / 0.70, 0.0, 1.0)
    steep_wall = np.clip(1.0 - np.abs(nz) * 1.4, 0.0, 1.0)

    # Channel R: Dampness, rust, corner seepage
    mask_r = np.clip(0.55 * crevice + 0.45 * splash * (0.55 + 0.7 * n_macro) + 0.18 * (n_macro - 0.3), 0.0, 1.0)
    # Channel G: Coal dust & track grime (floor, horizontal ledges, rail corridor)
    track_band = np.clip(1.0 - np.maximum(np.abs(wx) - 1.4, 0.0) / 0.9, 0.0, 1.0) if track_center_x else 0.3
    mask_g = np.clip(0.55 * up_facing * (0.4 + 0.6 * n_dust) + 0.35 * track_band * up_facing + 0.25 * crevice, 0.0, 1.0)
    # Channel B: Vertical seepage streaks & peeling paint
    mask_b = np.clip(steep_wall * np.clip((n_streak - 0.35) * 2.1, 0.0, 1.0) + 0.22 * crevice, 0.0, 1.0)

    global_mask = np.stack([mask_r, mask_g, mask_b, np.ones_like(mask_r)], axis=-1).astype(np.float32)

    # MCR (RGBA linear): RGB = neutral 0.50 macro color modulation, A = Cycles AO [0.35..1.0]
    mcr_macro = np.clip(0.50 * (0.88 + 0.24 * n_macro), 0.42, 0.58)
    mcr_ao = np.clip(0.35 + 0.65 * ao_arr, 0.35, 1.0)
    mcr_rgba = np.stack([mcr_macro, mcr_macro, mcr_macro, mcr_ao], axis=-1).astype(np.float32)

    os.makedirs(out_tex_dir, exist_ok=True)
    mcr_path = os.path.join(out_tex_dir, f"{piece_name}_MCR.tif")
    mask_path = os.path.join(out_tex_dir, f"{piece_name}_GLOBAL_MASK.tif")
    save_tiff(mcr_path, mcr_rgba)
    save_tiff(mask_path, global_mask)
    print(
        f"BAKED {piece_name}: AO_mean={ao_arr.mean():.3f} R={mask_r.mean():.3f} G={mask_g.mean():.3f} B={mask_b.mean():.3f}",
        flush=True,
    )
    return mcr_path, mask_path
