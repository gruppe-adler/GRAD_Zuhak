"""Bake Cycles GPU Ambient Occlusion + paint MatPBRMulti MaskMaps & DirtMaskMaps + build PBR .blend.

    blender --background --factory-startup _scratch/gate_geo.blend --python bake_masks_ao.py

Writes into Prefabs/Structures/FarewellGate_01/:
  - FarewellGate_01_{Brick,Trim,Plinth}_{NMO,MASK,DirtMASK}.tif (2048x2048)
  - FarewellGate_01_{Flat_VFX,Dirt_BCR}.tif (16x16 helper maps)
  - FarewellGate_01_bake_report.json
And saves Docs/blender/farewell_gate/FarewellGate_01.blend with full multi-layer PBR preview shaders.
"""
import bpy, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DEST = os.path.join(ADDON, "Prefabs", "Structures", "FarewellGate_01")
os.makedirs(DEST, exist_ok=True)

sys.path.insert(0, HERE)
from tiff_io import save_tiff

T0 = time.time()
def log(*a):
    print(f"BAKE {time.time() - T0:5.1f}s:", *a, flush=True)

geo_info = json.load(open(os.path.join(SCRATCH, "geo_metrics.json")))
UV_METRES = geo_info["uv_metres_per_uv"]

MULTI_SECTIONS = {
    "Brick":  ("Gate_Brick",  2048, 0.34),
    "Trim":   ("Gate_Trim",   2048, 0.42),
    "Plinth": ("Gate_Plinth", 2048, 0.34),
}

# 1. Configure Cycles GPU (HIP if available, fallback CPU) for crisp contact Ambient Occlusion
scene = bpy.context.scene
scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "HIP"
    prefs.get_devices()
    used_gpu = False
    for dev in prefs.devices:
        dev.use = (dev.type == "HIP")
        if dev.use:
            used_gpu = True
    scene.cycles.device = "GPU" if used_gpu else "CPU"
    log("Cycles device:", scene.cycles.device)
except Exception as e:
    scene.cycles.device = "CPU"
    log("Cycles CPU fallback:", e)

scene.cycles.samples = 48
scene.cycles.use_denoising = False
if scene.world is None:
    scene.world = bpy.data.worlds.new("AO_World")
scene.world.light_settings.distance = 2.2
scene.render.bake.margin = 6
scene.render.bake.use_clear = True

# Ensure all gate meshes are visible in render so inlays, cornices, frames & plinth cast contact AO onto each other!
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = False
        o.hide_set(False)
    if o.name == "Gate_Glass":
        # Glass should not occlude interior window frames completely
        o.hide_render = True

ao_arrays = {}
for sec_name, (obj_name, res, ao_floor) in MULTI_SECTIONS.items():
    ob = bpy.data.objects[obj_name]
    orig_mat = ob.data.materials[0]

    bake_img = bpy.data.images.new(f"ao_{sec_name}", res, res, alpha=False, float_buffer=True)
    bake_img.colorspace_settings.name = "Non-Color"
    bake_mat = bpy.data.materials.new(f"bakemat_{sec_name}")
    nt = bake_mat.node_tree
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bake_img
    nt.nodes.active = tex_n
    ob.data.materials[0] = bake_mat

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="AO")

    buf = np.empty(res * res * 4, np.float32)
    bake_img.pixels.foreach_get(buf)
    # Flip vertically to standard top-to-bottom TIFF row order!
    ao_raw = buf.reshape(res, res, 4)[::-1, :, 0].copy()
    ao_arrays[sec_name] = np.clip(ao_raw, ao_floor, 1.0)

    ob.data.materials[0] = orig_mat
    bpy.data.materials.remove(bake_mat)
    bpy.data.images.remove(bake_img)
    log(f"Baked AO {sec_name}: min={ao_arrays[sec_name].min():.3f} mean={ao_arrays[sec_name].mean():.3f}")

bpy.data.objects["Gate_Glass"].hide_render = False


# 2. Fast 3D-Position Rasterizer & 3D Value Noise for Seam-Free Multi-Layer Masks
rng = np.random.default_rng(19)
LAT = rng.random((64, 64, 64)).astype(np.float32)


def vnoise3(p):
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    f = f * f * (3.0 - 2.0 * f)
    out = 0.0
    for dx in (0, 1):
        wx = f[:, 0] if dx else (1.0 - f[:, 0])
        ix = (i[:, 0] + dx) & 63
        for dy in (0, 1):
            wxy = wx * (f[:, 1] if dy else (1.0 - f[:, 1]))
            iy = (i[:, 1] + dy) & 63
            for dz in (0, 1):
                w = wxy * (f[:, 2] if dz else (1.0 - f[:, 2]))
                out = out + w * LAT[ix, iy, (i[:, 2] + dz) & 63]
    return out


def fbm3(p, freq, seed=0, octaves=4, stretch=(1.0, 1.0, 1.0)):
    q = p * np.array(stretch, np.float32) * freq + seed * 11.73
    tot, amp, nrm = 0.0, 1.0, 0.0
    for _ in range(octaves):
        tot = tot + amp * vnoise3(q)
        nrm += amp
        amp *= 0.5
        q = q * 2.03 + 3.1
    return tot / nrm


def rasterise_mesh_uv(ob, res):
    """Rasterize world position & normal onto top-to-bottom (res, res) texture space."""
    me = ob.data
    me.calc_loop_triangles()
    n_tri = len(me.loop_triangles)
    loops = np.empty(n_tri * 3, np.int32)
    me.loop_triangles.foreach_get("loops", loops)
    loops = loops.reshape(-1, 3)
    polys = np.empty(n_tri, np.int32)
    me.loop_triangles.foreach_get("polygon_index", polys)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", lv)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    fn = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("normal", fn)
    fn = fn.reshape(-1, 3)

    P = co[lv[loops]]
    # Convert UV (u, v_bottom_up) to top-to-bottom pixel coords (px = u*res - 0.5, py = (1 - v)*res - 0.5)
    T = uv[loops].copy()
    T[..., 0] = T[..., 0] * res - 0.5
    T[..., 1] = (1.0 - T[..., 1]) * res - 0.5
    N = fn[polys]

    pos = np.zeros((res, res, 3), np.float32)
    nrm = np.zeros((res, res, 3), np.float32)
    cov = np.zeros((res, res), bool)

    for t in range(n_tri):
        a, b, c = T[t]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-10:
            continue
        x0 = max(int(min(a[0], b[0], c[0])) - 1, 0)
        x1 = min(int(max(a[0], b[0], c[0])) + 2, res - 1)
        y0 = max(int(min(a[1], b[1], c[1])) - 1, 0)
        y1 = min(int(max(a[1], b[1], c[1])) + 2, res - 1)
        if x0 > x1 or y0 > y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        w2 = 1.0 - w0 - w1
        m = (w0 >= -0.03) & (w1 >= -0.03) & (w2 >= -0.03)
        if not m.any():
            continue
        w0c, w1c = np.clip(w0[m], 0.0, 1.0), np.clip(w1[m], 0.0, 1.0)
        w2c = np.clip(1.0 - w0c - w1c, 0.0, 1.0)
        pos[gy[m], gx[m]] = w0c[:, None] * P[t, 0] + w1c[:, None] * P[t, 1] + w2c[:, None] * P[t, 2]
        nrm[gy[m], gx[m]] = N[t]
        cov[gy[m], gx[m]] = True
    return pos, nrm, cov


def dilate_uv(img, cov, steps=8):
    out, done = img.copy(), cov.copy()
    for _ in range(steps):
        if done.all():
            break
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nbr_done = np.roll(np.roll(done, dy, 0), dx, 1)
            take = (~done) & nbr_done
            if take.any():
                out[take] = np.roll(np.roll(out, dy, 0), dx, 1)[take]
                done |= take
    return out


# 3. Paint MaskMap (RGB = Layers 2..4), DirtMaskMap, and GlobalNMOMap for Brick, Trim, Plinth
for sec_name, (obj_name, res, _) in MULTI_SECTIONS.items():
    ob = bpy.data.objects[obj_name]
    pos, nrm, cov = rasterise_mesh_uv(ob, res)
    ao = ao_arrays[sec_name]

    pts = pos[cov]
    nvec = nrm[cov]
    z = pts[:, 2]
    upward = np.clip(nvec[:, 2], 0.0, 1.0)
    downward = np.clip(-nvec[:, 2], 0.0, 1.0)
    ao_cov = ao[cov]

    mask = np.zeros((res, res, 3), np.float32)
    dirt = np.zeros((res, res), np.float32)

    if sec_name == "Brick":
        # R (Layer 2 = GateLayer_BrickWarm): natural kiln-firing horizontal course bands + regional brick batches
        n_kiln = fbm3(pts, 0.35, seed=1, stretch=(0.45, 0.45, 2.2))
        n_patch = fbm3(pts, 0.16, seed=2)
        r = np.clip((n_kiln * 0.65 + n_patch * 0.35 - 0.36) * 1.9, 0.0, 0.78)
        # G (Layer 3 = MosqueV5Layer_PlasterOld): subtle mortar/efflorescence weathering near parapets & arch soffits
        top_zone = np.clip((z - 6.8) / 2.4, 0.0, 1.0)
        n_eff = fbm3(pts, 0.55, seed=3, stretch=(1.2, 1.2, 0.5))
        g = np.clip((0.18 + 0.45 * top_zone + 0.20 * upward) * (n_eff - 0.32) * 1.8, 0.0, 0.34)
        # B (Layer 4 = CliffLayer_Sand): desert dust settling on lower brickwork above plinth & flat roof decks
        low_dust = np.clip((2.4 - z) / 1.25, 0.0, 1.0) * np.clip((z - 1.05) / 0.2, 0.0, 1.0)
        n_sand = fbm3(pts, 0.42, seed=4)
        b = np.clip((low_dust * 0.45 + upward * 0.65) * (0.45 + 0.75 * n_sand), 0.0, 0.52)
        mask[cov] = np.stack([r, g, b], axis=-1)

        # Dirt: cavity (1 - AO) + arch soffit vehicle exhaust + lower road dust
        arch_exhaust = downward * np.clip(1.0 - np.abs(pts[:, 0]) / 5.5, 0.0, 1.0) * 0.32
        d_val = (1.0 - ao_cov) * 0.85 + arch_exhaust + low_dust * 0.22 * n_sand
        dirt[cov] = np.clip(d_val, 0.0, 0.88)

    elif sec_name == "Trim":
        # R (Layer 2 = MosqueV5Layer_Trim): warm stone tint on moldings & architraves vs pure white diamond tiles
        n_t = fbm3(pts, 0.45, seed=5)
        r = np.clip((n_t - 0.38) * 1.4, 0.0, 0.48)
        # G (Layer 3 = MosqueV5Layer_PlasterOld): slight aging on upper merlon caps (> 7.5m)
        hi = np.clip((z - 7.4) / 2.2, 0.0, 1.0)
        g = np.clip(hi * (fbm3(pts, 0.7, seed=6) - 0.30) * 1.3, 0.0, 0.36)
        # B (Layer 4 = CliffLayer_Sand): fine dust on upward-facing sills & coping tops
        b = np.clip(upward * (0.35 + 0.65 * fbm3(pts, 0.6, seed=7)) * 0.55, 0.0, 0.45)
        mask[cov] = np.stack([r, g, b], axis=-1)
        dirt[cov] = np.clip((1.0 - ao_cov) * 0.68 + upward * 0.14, 0.0, 0.72)

    elif sec_name == "Plinth":
        # R (Layer 2 = MosqueV5Layer_Concrete): subtle cut-stone wear along slab edges & cap molding
        cap_z = np.clip((z - 1.02) / 0.16, 0.0, 1.0)
        n_c = fbm3(pts, 0.65, seed=8)
        r = np.clip(cap_z * 0.45 + (n_c - 0.42) * 0.9, 0.0, 0.50)
        # G (Layer 3 = MosqueV5Layer_ConcreteDark): base scuffing & joint darkening
        low_scuff = np.clip((0.55 - z) / 0.60, 0.0, 1.0)
        g = np.clip(low_scuff * (fbm3(pts, 1.1, seed=9) - 0.35) * 1.2 + (1.0 - ao_cov) * 0.35, 0.0, 0.45)
        # B (Layer 4 = CliffLayer_Sand): highway shoulder dust splash along bottom 0..42cm!
        splash = np.clip((0.44 - z) / 0.52, 0.0, 1.0)
        b = np.clip(splash * (0.45 + 0.70 * fbm3(pts, 0.85, seed=10)), 0.0, 0.68)
        mask[cov] = np.stack([r, g, b], axis=-1)
        dirt[cov] = np.clip((1.0 - ao_cov) * 0.78 + splash * 0.38, 0.0, 0.85)

    mask = dilate_uv(mask, cov, steps=10)
    dirt3 = dilate_uv(np.repeat(dirt[..., None], 3, axis=-1), cov, steps=10)
    ao_dil = dilate_uv(ao[..., None], cov, steps=10)[..., 0]

    # Save MaskMap (RGB), DirtMaskMap (RGB grey), and GlobalNMOMap (flat tangent normal 0.5,0.5, metal=0, A=real AO!)
    save_tiff(os.path.join(DEST, f"FarewellGate_01_{sec_name}_MASK.tif"), mask)
    save_tiff(os.path.join(DEST, f"FarewellGate_01_{sec_name}_DirtMASK.tif"), dirt3)
    nmo = np.dstack([
        np.full((res, res), 0.5, np.float32),
        np.full((res, res), 0.5, np.float32),
        np.zeros((res, res), np.float32),
        ao_dil,
    ])
    save_tiff(os.path.join(DEST, f"FarewellGate_01_{sec_name}_NMO.tif"), nmo)
    log(f"Painted & saved {sec_name} MASK + DirtMASK + GlobalNMO")

# Flat helper maps for Enfusion MatPBRMulti Dirt & VFX slots
save_tiff(os.path.join(DEST, "FarewellGate_01_Dirt_BCR.tif"), np.ones((16, 16, 4), np.float32))
save_tiff(os.path.join(DEST, "FarewellGate_01_Flat_VFX.tif"),
          np.broadcast_to(np.array([128.0 / 255.0, 0.0, 0.0, 1.0], np.float32), (16, 16, 4)).copy())


# ==============================================================================
# 4. BUILD EXACT ENFUSION-EQUIVALENT PBR SHADERS IN BLENDER & SAVE FarewellGate_01.blend
# ==============================================================================
MOS_L = os.path.join(ADDON, "Prefabs", "Structures", "Mosque_01", "_Layers")
CLF_L = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers")
OWN_L = os.path.join(DEST, "_Layers")

LAYER_FILES = {
    "BrickTan":     (os.path.join(OWN_L, "GateLayer_BrickTan_BCR.tif"),     os.path.join(OWN_L, "GateLayer_BrickTan_NMO.tif"),     1.30),
    "BrickWarm":    (os.path.join(OWN_L, "GateLayer_BrickWarm_BCR.tif"),    os.path.join(OWN_L, "GateLayer_BrickWarm_NMO.tif"),    1.30),
    "PlasterOld":   (os.path.join(MOS_L, "MosqueV5Layer_PlasterOld_BCR.tif"), os.path.join(MOS_L, "MosqueV5Layer_PlasterOld_NMO.tif"), 1.80),
    "Sand":         (os.path.join(CLF_L, "CliffLayer_Sand_BCR.tif"),        os.path.join(CLF_L, "CliffLayer_Sand_NMO.tif"),        1.50),
    "Joint":        (os.path.join(MOS_L, "MosqueV5Layer_Joint_BCR.tif"),    os.path.join(MOS_L, "MosqueV5Layer_Joint_NMO.tif"),    1.10),
    "Trim":         (os.path.join(MOS_L, "MosqueV5Layer_Trim_BCR.tif"),     os.path.join(MOS_L, "MosqueV5Layer_Trim_NMO.tif"),     1.00),
    "Marble":       (os.path.join(MOS_L, "MosqueLayer_Marble_BCR.tif"),     os.path.join(MOS_L, "MosqueLayer_Marble_NMO.tif"),     1.20),
    "Concrete":     (os.path.join(MOS_L, "MosqueV5Layer_Concrete_BCR.tif"), os.path.join(MOS_L, "MosqueV5Layer_Concrete_NMO.tif"), 1.60),
    "ConcreteDark": (os.path.join(MOS_L, "MosqueV5Layer_ConcreteDark_BCR.tif"), os.path.join(MOS_L, "MosqueV5Layer_ConcreteDark_NMO.tif"), 1.50),
}

MULTI_RECIPES = {
    "Brick":  ([("BrickTan", (1.0, 1.0, 1.0)), ("BrickWarm", (1.0, 1.0, 1.0)),
                ("PlasterOld", (1.0, 1.0, 1.0)), ("Sand", (0.92, 0.84, 0.74))], (0.075, 0.055, 0.038), 0.72),
    "Trim":   ([("Joint", (1.05, 1.04, 1.02)), ("Trim", (1.02, 1.00, 0.96)),
                ("PlasterOld", (0.98, 0.96, 0.92)), ("Sand", (0.92, 0.85, 0.76))], (0.085, 0.068, 0.050), 0.52),
    "Plinth": ([("Marble", (1.02, 1.02, 1.02)), ("Concrete", (0.96, 0.96, 0.95)),
                ("ConcreteDark", (0.85, 0.84, 0.82)), ("Sand", (0.90, 0.82, 0.72))], (0.075, 0.058, 0.042), 0.74),
}


def load_img_cached(path, non_color=False):
    key = os.path.basename(path)
    img = bpy.data.images.get(key) or bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.alpha_mode = "CHANNEL_PACKED"
    return img


def dx_nmo_to_gl_rgb_node(nt, nmo_out_color):
    """Convert DirectX NMO (R=nx, G=1-ny, B=metal) -> OpenGL Normal RGB (R=nx, G=1-G_dx, B=1.0)."""
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.inputs["Blue"].default_value = 1.0
    nt.links.new(nmo_out_color, sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
    return comb.outputs["Color"], sep.outputs["Blue"]


def build_pbr_basic_shader(mat, bcr_path, nmo_path, metal_scale=0.0, alpha_blend=False):
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bcr = nt.nodes.new("ShaderNodeTexImage")
    bcr.image = load_img_cached(bcr_path, non_color=False)
    nmo = nt.nodes.new("ShaderNodeTexImage")
    nmo.image = load_img_cached(nmo_path, non_color=True)

    # Multiply Base Color subtly by baked/scanned AO (nmo.Alpha) to mirror Enfusion CavityFromAO!
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(bcr.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(nmo.outputs["Alpha"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(bcr.outputs["Alpha"], bsdf.inputs["Roughness"])

    gl_rgb, metal_ch = dx_nmo_to_gl_rgb_node(nt, nmo.outputs["Color"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.15
    nt.links.new(gl_rgb, nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if metal_scale > 0.0:
        m_mul = nt.nodes.new("ShaderNodeMath")
        m_mul.operation = "MULTIPLY"
        m_mul.inputs[1].default_value = metal_scale
        nt.links.new(metal_ch, m_mul.inputs[0])
        nt.links.new(m_mul.outputs["Value"], bsdf.inputs["Metallic"])
    if alpha_blend:
        bsdf.inputs["Alpha"].default_value = 0.42
        bsdf.inputs["Roughness"].default_value = 0.12
        bsdf.inputs["IOR"].default_value = 1.52


def build_pbr_multi_shader(mat, sec_name):
    layers, dirt_col, dirt_op = MULTI_RECIPES[sec_name]
    m_uv = UV_METRES[sec_name]
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "UVMap"

    mask_tex = nt.nodes.new("ShaderNodeTexImage")
    mask_tex.image = load_img_cached(os.path.join(DEST, f"FarewellGate_01_{sec_name}_MASK.tif"), non_color=True)
    nt.links.new(uv_node.outputs["UV"], mask_tex.inputs["Vector"])
    sep_m = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mask_tex.outputs["Color"], sep_m.inputs["Color"])
    mask_outs = [None, sep_m.outputs["Red"], sep_m.outputs["Green"], sep_m.outputs["Blue"]]

    gnmo_tex = nt.nodes.new("ShaderNodeTexImage")
    gnmo_tex.image = load_img_cached(os.path.join(DEST, f"FarewellGate_01_{sec_name}_NMO.tif"), non_color=True)
    nt.links.new(uv_node.outputs["UV"], gnmo_tex.inputs["Vector"])

    dirt_tex = nt.nodes.new("ShaderNodeTexImage")
    dirt_tex.image = load_img_cached(os.path.join(DEST, f"FarewellGate_01_{sec_name}_DirtMASK.tif"), non_color=True)
    nt.links.new(uv_node.outputs["UV"], dirt_tex.inputs["Vector"])

    cur_col, cur_rough, cur_nor = None, None, None
    for idx, (lname, tint) in enumerate(layers):
        bcr_p, nmo_p, rep_m = LAYER_FILES[lname]
        tiling = m_uv / rep_m
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (tiling, tiling, 1.0)
        nt.links.new(uv_node.outputs["UV"], mapping.inputs["Vector"])

        tb = nt.nodes.new("ShaderNodeTexImage")
        tb.image = load_img_cached(bcr_p, non_color=False)
        nt.links.new(mapping.outputs["Vector"], tb.inputs["Vector"])

        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = load_img_cached(nmo_p, non_color=True)
        nt.links.new(mapping.outputs["Vector"], tn.inputs["Vector"])
        gl_n, _ = dx_nmo_to_gl_rgb_node(nt, tn.outputs["Color"])

        # Apply tint
        t_mul = nt.nodes.new("ShaderNodeMix")
        t_mul.data_type = "RGBA"
        t_mul.blend_type = "MULTIPLY"
        t_mul.inputs["Factor"].default_value = 1.0
        t_mul.inputs[7].default_value = (*tint, 1.0)
        nt.links.new(tb.outputs["Color"], t_mul.inputs[6])
        l_col = t_mul.outputs[2]
        l_rough = tb.outputs["Alpha"]

        if idx == 0:
            cur_col, cur_rough, cur_nor = l_col, l_rough, gl_n
        else:
            w = mask_outs[idx]
            mc = nt.nodes.new("ShaderNodeMix")
            mc.data_type = "RGBA"
            nt.links.new(w, mc.inputs["Factor"])
            nt.links.new(cur_col, mc.inputs[6])
            nt.links.new(l_col, mc.inputs[7])
            cur_col = mc.outputs[2]

            mr = nt.nodes.new("ShaderNodeMix")
            mr.data_type = "FLOAT"
            nt.links.new(w, mr.inputs["Factor"])
            nt.links.new(cur_rough, mr.inputs[2])
            nt.links.new(l_rough, mr.inputs[3])
            cur_rough = mr.outputs[0]

            mn = nt.nodes.new("ShaderNodeMix")
            mn.data_type = "RGBA"
            nt.links.new(w, mn.inputs["Factor"])
            nt.links.new(cur_nor, mn.inputs[6])
            nt.links.new(gl_n, mn.inputs[7])
            cur_nor = mn.outputs[2]

    # Blend Dirt layer
    d_fac = nt.nodes.new("ShaderNodeMath")
    d_fac.operation = "MULTIPLY"
    d_fac.inputs[1].default_value = dirt_op
    nt.links.new(dirt_tex.outputs["Color"], d_fac.inputs[0])

    md = nt.nodes.new("ShaderNodeMix")
    md.data_type = "RGBA"
    md.inputs[7].default_value = (*dirt_col, 1.0)
    nt.links.new(d_fac.outputs["Value"], md.inputs["Factor"])
    nt.links.new(cur_col, md.inputs[6])

    # Multiply by baked GlobalNMO.Alpha (real contact & cavity AO!)
    mao = nt.nodes.new("ShaderNodeMix")
    mao.data_type = "RGBA"
    mao.blend_type = "MULTIPLY"
    mao.inputs["Factor"].default_value = 0.85
    nt.links.new(md.outputs[2], mao.inputs[6])
    nt.links.new(gnmo_tex.outputs["Alpha"], mao.inputs[7])
    nt.links.new(mao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(cur_rough, bsdf.inputs["Roughness"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.15
    nt.links.new(cur_nor, nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


build_pbr_multi_shader(bpy.data.materials["FG_BRICK"], "Brick")
build_pbr_multi_shader(bpy.data.materials["FG_TRIM"], "Trim")
build_pbr_multi_shader(bpy.data.materials["FG_PLINTH"], "Plinth")
build_pbr_basic_shader(bpy.data.materials["FG_WOOD"],
                       os.path.join(OWN_L, "GateLayer_WoodYellow_BCR.tif"),
                       os.path.join(OWN_L, "GateLayer_WoodYellow_NMO.tif"))
build_pbr_basic_shader(bpy.data.materials["FG_GLASS"],
                       os.path.join(MOS_L, "MosqueLayer_Glass_BCR.tif"),
                       os.path.join(MOS_L, "MosqueLayer_Glass_NMO.tif"), alpha_blend=True)
build_pbr_basic_shader(bpy.data.materials["FG_DARK"],
                       os.path.join(OWN_L, "GateLayer_DarkInterior_BCR.tif"),
                       os.path.join(OWN_L, "GateLayer_DarkInterior_NMO.tif"))
build_pbr_basic_shader(bpy.data.materials["FG_METAL"],
                       os.path.join(OWN_L, "GateLayer_MetalGalv_BCR.tif"),
                       os.path.join(OWN_L, "GateLayer_MetalGalv_NMO.tif"), metal_scale=1.0)
build_pbr_basic_shader(bpy.data.materials["FG_PLAQUE"],
                       os.path.join(DEST, "FarewellGate_01_Plaques_BCR.tif"),
                       os.path.join(DEST, "FarewellGate_01_Plaques_NMO.tif"))

# Save bake report for write_wb.py
report = {
    "uv_metres_per_uv": UV_METRES,
    "multi_recipes": {
        sec: {
            "layers": [(lname, list(tint), LAYER_FILES[lname][2]) for lname, tint in recs[0]],
            "dirt_color": list(recs[1]),
            "dirt_opacity": recs[2],
        }
        for sec, recs in MULTI_RECIPES.items()
    },
}
with open(os.path.join(DEST, "FarewellGate_01_bake_report.json"), "w") as f:
    json.dump(report, f, indent=2)

final_blend = os.path.join(HERE, "FarewellGate_01.blend")
bpy.ops.wm.save_as_mainfile(filepath=final_blend, compress=False)
log("Saved complete PBR blend:", final_blend)
