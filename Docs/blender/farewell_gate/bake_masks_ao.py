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
# textures go to a staging folder when GATE_TEX_OUT is set: Workbench imports a .tif the moment it appears in DEST
OUT = os.environ.get("GATE_TEX_OUT") or DEST
# the plaque atlas comes from the staging folder when make_textures.py wrote it there, else from the prefab
PLAQUE_SRC = OUT if os.path.exists(os.path.join(OUT, "FarewellGate_01_Plaques_BCR.tif")) else DEST
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, HERE)
from tiff_io import save_tiff
from adler_relief import _bilinear_resample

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

# Ensure all visual gate meshes are visible in render while Gate_Collider & Gate_Glass stay hidden during bakes!
for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = (o.name in ("Gate_Collider", "Gate_Glass"))
        o.hide_set(o.name == "Gate_Collider")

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

# 1B. Cycles GPU Rain-Cone Exposure Bake (50 deg cone around +Z sky -> 1024x1024 upsampled to 2048x2048)
rain_world = bpy.data.worlds.new("Rain_World")
scene.world = rain_world
rnt = rain_world.node_tree
rnt.nodes.clear()
r_coord = rnt.nodes.new("ShaderNodeTexCoord")
r_sep = rnt.nodes.new("ShaderNodeSeparateXYZ")
r_cone = rnt.nodes.new("ShaderNodeMath")
r_cone.operation = "GREATER_THAN"
r_cone.inputs[1].default_value = math.cos(math.radians(50.0))
r_bg = rnt.nodes.new("ShaderNodeBackground")
r_out = rnt.nodes.new("ShaderNodeOutputWorld")
rnt.links.new(r_coord.outputs["Generated"], r_sep.inputs["Vector"])
rnt.links.new(r_sep.outputs["Z"], r_cone.inputs[0])
rnt.links.new(r_cone.outputs["Value"], r_bg.inputs["Color"])
rnt.links.new(r_bg.outputs["Background"], r_out.inputs["Surface"])

for light in (b for b in bpy.data.objects if b.type == "LIGHT"):
    light.hide_render = True

rain_arrays = {}
RAIN_RES = 1024
scene.cycles.samples = 96
for sec_name, (obj_name, res, _) in MULTI_SECTIONS.items():
    ob = bpy.data.objects[obj_name]
    orig_mat = ob.data.materials[0]

    r_img = bpy.data.images.new(f"rain_{sec_name}", RAIN_RES, RAIN_RES, alpha=False, float_buffer=True)
    r_img.colorspace_settings.name = "Non-Color"
    r_mat = bpy.data.materials.new(f"rainmat_{sec_name}")
    nt = r_mat.node_tree
    bsdf_r = nt.nodes.get("Principled BSDF")
    if bsdf_r:
        bsdf_r.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bsdf_r.inputs["Roughness"].default_value = 1.0
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = r_img
    nt.nodes.active = tex_n
    ob.data.materials[0] = r_mat

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT"})

    buf = np.empty(RAIN_RES * RAIN_RES * 4, np.float32)
    r_img.pixels.foreach_get(buf)
    rain_raw = buf.reshape(RAIN_RES, RAIN_RES, 4)[::-1, :, 0].copy()
    rain_arrays[sec_name] = np.clip(_bilinear_resample(rain_raw, res, res), 0.0, 1.0)

    ob.data.materials[0] = orig_mat
    bpy.data.materials.remove(r_mat)
    bpy.data.images.remove(r_img)
    log(f"Baked Rain Exposure {sec_name}: mean={rain_arrays[sec_name].mean():.3f}")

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


def z_rampart_vec(ax):
    """Upper concave rampart height profile matching build_gate.py."""
    t = np.clip((ax - 3.92) / (5.32 - 3.92), 0.0, 1.0)
    return np.where(ax <= 3.92, 8.28, np.where(ax >= 5.32, 9.42, 8.28 + (9.42 - 8.28) * (t * t * (0.75 + 0.25 * t))))


def compute_rain_drips(pts, nvec, is_plinth=False):
    """Physical vertical rain-drip streaks beneath window sills, plaque frames, niche sills, merlon valleys, and plinth caps."""
    vert_face = np.clip((0.45 - np.abs(nvec[:, 2])) / 0.25, 0.0, 1.0)
    # the mask has one pixel per 2 cm: streaks finer than about 6 cm turn into a barcode of hard vertical steps
    wob = pts + np.stack([0.035 * (fbm3(pts, 1.7, seed=51, octaves=2) - 0.5), np.zeros(len(pts), np.float32), np.zeros(len(pts), np.float32)], 1).astype(np.float32)
    s1 = np.clip((fbm3(wob, 1.0, seed=21, octaves=2, stretch=(5.0, 5.0, 0.30)) - 0.30) * 1.9, 0.0, 1.0)
    s2 = np.clip((fbm3(wob, 1.0, seed=37, octaves=1, stretch=(13.0, 13.0, 0.45)) - 0.25) * 1.5, 0.0, 1.0)
    stripes = np.clip(0.62 * s1 + 0.45 * s2, 0.0, 1.0)
    run = 0.45 + 0.75 * np.clip((fbm3(pts * np.array([1.0, 1.0, 0.0], np.float32), 1.0, seed=63, octaves=2, stretch=(7.0, 7.0, 1.0)) - 0.2) * 1.7, 0.0, 1.0)   # every streak has its own length
    side = 0.10 * (fbm3(pts, 2.2, seed=71, octaves=2) - 0.5)          # m, the sides of a stain are not plumb lines

    def tail(dz, length):
        t = np.clip(1.0 - dz / (length * run), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    ax, ay = np.abs(x), np.abs(y)

    if is_plinth:
        dz = 1.14 - z
        in_z = (dz > 0.0) & (dz < 0.75)
        d = np.where(in_z, np.exp(-np.maximum(dz, 0.0) / 0.58) * tail(np.maximum(dz, 0.0), 0.75), 0.0) * (0.55 + 0.85 * stripes)
        return np.clip(d * vert_face, 0.0, 1.0)

    ext = (ay > 1.35)
    acc = np.zeros(len(pts), dtype=np.float32)

    def soft(dist, half_width, feather=0.45):
        """1 inside, falling smoothly to 0 over the outer `feather` share of the half width (no hard rectangular edges)."""
        half_width = half_width + side * min(half_width / 0.4, 1.0)
        t = np.clip((half_width - dist) / np.maximum(np.maximum(half_width, 0.02) * feather, 1e-4), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    def add_ledge(mask_x, z_lip, len_m, corner_boost=0.0):
        wx = np.asarray(mask_x, dtype=np.float32)          # float weight (soft) or a boolean mask
        dz = z_lip - z
        m = ext & (wx > 0.0) & (dz > 0.0) & (dz < len_m * 1.2)
        acc[m] += np.exp(-dz[m] / len_m) * tail(dz, len_m)[m] * 1.25 * wx[m] * (0.62 + 0.95 * corner_boost[m] if np.ndim(corner_boost) else 0.62 + corner_boost) * stripes[m]

    # 1. 4 Arched Window Sills (|x| in [7.70, 8.72], z_lip = 4.16, corner-boosted at sill ends)
    win_dx = np.abs(ax - 8.21)
    win_cb = np.clip((win_dx - 0.32) / 0.14, 0.0, 1.0) * np.clip((0.52 - win_dx) / 0.06, 0.0, 1.0)
    add_ledge(soft(win_dx, 0.51), 4.16, 1.45, win_cb)

    # 1B. Stepped diamond medallions drip traces beneath lower corners
    for dx_c in (6.34, 10.17):
        for dz_lip in (2.05, 3.65, 6.45):
            add_ledge(soft(np.abs(ax - dx_c), 0.45), dz_lip, 0.55, 0.25)

    # 2. 4 Outer Plaque Lower Frames & Upper Frame Side Drips
    pl_dx = np.abs(ax - 10.17)
    pl_cb = np.clip((pl_dx - 0.62) / 0.14, 0.0, 1.0) * np.clip((0.82 - pl_dx) / 0.08, 0.0, 1.0)
    add_ledge(soft(pl_dx, 0.79), 2.36, 1.20, pl_cb)
    add_ledge(soft(np.abs(pl_dx - 0.78), 0.07), 5.90, 1.50, 0.75)

    # 3. 4 Turret Plaque Lower Frames
    tp_dx = np.abs(ax - 6.34)
    tp_cb = np.clip((tp_dx - 0.30) / 0.10, 0.0, 1.0)
    add_ledge(soft(tp_dx, 0.44), 7.65, 1.15, tp_cb)

    # 4. 4 Upper Spandrel Niche Sills (x near -3.10, -1.65, +1.65, +3.10)
    for nx in (-3.10, -1.65, 1.65, 3.10):
        add_ledge(soft(np.abs(x - nx), 0.28), 7.51, 0.95, 0.65)

    # 5. 4 Turret Crown Niche Sills (|x| near 5.96, 6.72)
    for tx in (5.96, 6.72):
        add_ledge(soft(np.abs(ax - tx), 0.21), 8.94, 1.15, 0.55)

    # 6. Wing & Turret Merlon V-Valleys + Concave Ramparts
    for vx in (8.17, 8.98, 9.79, 10.60):
        add_ledge(soft(np.abs(ax - vx), 0.055), 8.00, 1.35, 0.70)
    for tx in (6.01, 6.67):
        add_ledge(soft(np.abs(ax - tx), 0.05), 9.50, 1.10, 0.65)

    z_rc = z_rampart_vec(ax)
    dz_r = z_rc - z
    m_ramp = ext & (ax >= 3.92) & (ax <= 5.32) & (dz_r > 0.0) & (dz_r < 0.95)
    acc[m_ramp] += np.exp(-dz_r[m_ramp] / 0.85) * tail(dz_r, 0.85)[m_ramp] * 0.70 * stripes[m_ramp]

    # 7. Galvanized Downpipe & Architrave Springing Streaks
    m_pipe = ext & (z < 5.35)
    acc[m_pipe] += 0.42 * stripes[m_pipe] * soft(np.abs(ax - 5.17), 0.17)[m_pipe] * np.clip((5.35 - z[m_pipe]) / 0.15, 0.0, 1.0)

    return np.clip(acc * vert_face, 0.0, 1.0)


# 3. Paint MaskMap (RGB = Layers 2..4), DirtMaskMap, and GlobalNMOMap for Brick, Trim, Plinth
for sec_name, (obj_name, res, _) in MULTI_SECTIONS.items():
    ob = bpy.data.objects[obj_name]
    pos, nrm, cov = rasterise_mesh_uv(ob, res)
    ao = ao_arrays[sec_name]
    rain = rain_arrays[sec_name]

    pts = pos[cov]
    nvec = nrm[cov]
    z = pts[:, 2]
    upward = np.clip(nvec[:, 2], 0.0, 1.0)
    downward = np.clip(-nvec[:, 2], 0.0, 1.0)
    ao_cov = ao[cov]
    rain_cov = rain[cov]
    drip = compute_rain_drips(pts, nvec, is_plinth=(sec_name == "Plinth"))

    mask = np.zeros((res, res, 3), np.float32)
    dirt = np.zeros((res, res), np.float32)

    if sec_name == "Brick":
        # R (Layer 2 = GateLayer_BrickWarm): kiln-fired horizontal brick bands + damp rain-drip darkening
        n_kiln = fbm3(pts, 0.35, seed=1, stretch=(0.45, 0.45, 2.2))
        n_patch = fbm3(pts, 0.16, seed=2)
        r = np.clip((n_kiln * 0.65 + n_patch * 0.35 - 0.36) * 1.9 + drip * 0.45, 0.0, 0.85)
        # G (Layer 3 = MosqueV5Layer_PlasterOld): mortar efflorescence along rain-washed parapet/roof & leached drip borders
        top_zone = np.clip((z - 6.8) / 2.4, 0.0, 1.0)
        n_eff = fbm3(pts, 0.55, seed=3, stretch=(1.2, 1.2, 0.5))
        leach = np.clip(drip * (1.0 - drip) * 2.4, 0.0, 0.55)
        g = np.clip((0.18 + 0.45 * top_zone + 0.25 * rain_cov) * (n_eff - 0.30) * 1.8 + leach * 0.40, 0.0, 0.48)
        # B (Layer 4 = CliffLayer_Sand): highway dust on lower brickwork + rooftop walkway & interior stair dust
        low_dust = np.clip((2.85 - z) / 1.65, 0.0, 1.0) * np.clip((z - 1.10) / 0.2, 0.0, 1.0)
        road_prox = 0.65 + 0.55 * np.clip(1.0 - np.abs(pts[:, 0]) / 6.4, 0.0, 1.0)
        n_sand = fbm3(pts, 0.42, seed=4)
        b = np.clip((low_dust * road_prox * 0.48 + upward * 0.58) * (0.45 + 0.75 * n_sand), 0.0, 0.62)
        mask[cov] = np.stack([r, g, b], axis=-1)

        # Dirt: cavity AO + physical rain-drip streaks + arch diesel soot + lower highway dust
        arch_exhaust = downward * np.clip(1.0 - np.abs(pts[:, 0]) / 5.5, 0.0, 1.0) * 0.45
        d_val = (1.0 - ao_cov) * 0.82 + drip * 0.82 + arch_exhaust + low_dust * road_prox * 0.28 * n_sand
        dirt[cov] = np.clip(d_val, 0.0, 0.92)

    elif sec_name == "Trim":
        # R (Layer 2 = MosqueV5Layer_Trim): warm stone patina on moldings & architraves
        n_t = fbm3(pts, 0.45, seed=5)
        r = np.clip((n_t - 0.38) * 1.4 + drip * 0.25, 0.0, 0.52)
        # G (Layer 3 = MosqueV5Layer_PlasterOld): rain-exposed upper merlon & coping weathering
        hi = np.clip((z - 7.4) / 2.2, 0.0, 1.0)
        g = np.clip((hi * 0.7 + rain_cov * 0.4) * (fbm3(pts, 0.7, seed=6) - 0.28) * 1.3, 0.0, 0.42)
        # B (Layer 4 = CliffLayer_Sand): fine desert dust on upward-facing sills, coping tops, and stair nosings
        b = np.clip(upward * (0.38 + 0.65 * fbm3(pts, 0.6, seed=7)) * 0.58, 0.0, 0.52)
        mask[cov] = np.stack([r, g, b], axis=-1)
        dirt[cov] = np.clip((1.0 - ao_cov) * 0.68 + drip * 0.65 + upward * 0.22, 0.0, 0.82)

    elif sec_name == "Plinth":
        # R (Layer 2 = MosqueV5Layer_Concrete): cut-stone wear along slab edges & cap molding
        cap_z = np.clip((z - 1.02) / 0.16, 0.0, 1.0)
        n_c = fbm3(pts, 0.65, seed=8)
        r = np.clip(cap_z * 0.45 + (n_c - 0.42) * 0.9, 0.0, 0.52)
        # G (Layer 3 = MosqueV5Layer_ConcreteDark): base scuffing, cap drips & joint darkening
        low_scuff = np.clip((0.55 - z) / 0.60, 0.0, 1.0)
        g = np.clip(low_scuff * (fbm3(pts, 1.1, seed=9) - 0.35) * 1.2 + (1.0 - ao_cov) * 0.35 + drip * 0.35, 0.0, 0.55)
        # B (Layer 4 = CliffLayer_Sand): highway tire-splash & mud dust along Z < 0.70m
        splash = np.clip((0.70 - z) / 0.70, 0.0, 1.0)
        road_boost = 0.68 + 0.52 * np.clip(1.0 - np.abs(pts[:, 0]) / 5.6, 0.0, 1.0)
        b = np.clip(splash * road_boost * (0.45 + 0.70 * fbm3(pts, 0.85, seed=10)), 0.0, 0.78)
        mask[cov] = np.stack([r, g, b], axis=-1)
        dirt[cov] = np.clip((1.0 - ao_cov) * 0.78 + drip * 0.72 + splash * road_boost * 0.48, 0.0, 0.90)

    mask = dilate_uv(mask, cov, steps=10)
    dirt3 = dilate_uv(np.repeat(dirt[..., None], 3, axis=-1), cov, steps=10)
    ao_dil = dilate_uv(ao[..., None], cov, steps=10)[..., 0]

    # Save MaskMap (RGB), DirtMaskMap (RGB grey), and GlobalNMOMap (flat tangent normal 0.5,0.5, metal=0, A=real AO!)
    save_tiff(os.path.join(OUT, f"FarewellGate_01_{sec_name}_MASK.tif"), mask)
    save_tiff(os.path.join(OUT, f"FarewellGate_01_{sec_name}_DirtMASK.tif"), dirt3)
    nmo = np.dstack([
        np.full((res, res), 0.5, np.float32),
        np.full((res, res), 0.5, np.float32),
        np.zeros((res, res), np.float32),
        ao_dil,
    ])
    save_tiff(os.path.join(OUT, f"FarewellGate_01_{sec_name}_NMO.tif"), nmo)
    log(f"Painted & saved {sec_name} MASK + DirtMASK + GlobalNMO")

# Flat helper maps for Enfusion MatPBRMulti Dirt & VFX slots
save_tiff(os.path.join(OUT, "FarewellGate_01_Dirt_BCR.tif"), np.ones((16, 16, 4), np.float32))
save_tiff(os.path.join(OUT, "FarewellGate_01_Flat_VFX.tif"),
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
    "PlasterOld":   (os.path.join(MOS_L, "..", "..", "AfghanHouses", "_Layers", "HouseLayer_PlasterWorn_BCR.tif"), os.path.join(MOS_L, "..", "..", "AfghanHouses", "_Layers", "HouseLayer_PlasterWorn_NMO.tif"), 4.0),
    "Sand":         (os.path.join(CLF_L, "CliffLayer_Sand_BCR.tif"),        os.path.join(CLF_L, "CliffLayer_Sand_NMO.tif"),        1.50),
    "Joint":        (os.path.join(MOS_L, "MosqueV5Layer_Joint_BCR.tif"),    os.path.join(MOS_L, "MosqueV5Layer_Joint_NMO.tif"),    1.10),
    "Trim":         (os.path.join(MOS_L, "MosqueV5Layer_Trim_BCR.tif"),     os.path.join(MOS_L, "MosqueV5Layer_Trim_NMO.tif"),     1.00),
    "Marble":       (os.path.join(MOS_L, "MosqueLayer_Marble_BCR.tif"),     os.path.join(MOS_L, "MosqueV5Layer_Joint_NMO.tif"),     1.20),
    "Concrete":     (os.path.join(MOS_L, "MosqueV5Layer_Concrete_BCR.tif"), os.path.join(MOS_L, "MosqueV5Layer_Concrete_NMO.tif"), 1.60),
    "ConcreteDark": (os.path.join(MOS_L, "MosqueV5Layer_ConcreteDark_BCR.tif"), os.path.join(MOS_L, "MosqueV5Layer_Concrete_NMO.tif"), 1.50),
}

MULTI_RECIPES = {
    "Brick":  ([("BrickTan", (1.0, 1.0, 1.0)), ("BrickWarm", (1.0, 1.0, 1.0)),
                ("PlasterOld", (1.0, 1.0, 1.0)), ("Sand", (0.92, 0.84, 0.74))], (0.050, 0.036, 0.025), 0.84),
    "Trim":   ([("Joint", (1.05, 1.04, 1.02)), ("Trim", (1.02, 1.00, 0.96)),
                ("PlasterOld", (0.98, 0.96, 0.92)), ("Sand", (0.92, 0.85, 0.76))], (0.075, 0.058, 0.042), 0.62),
    "Plinth": ([("Marble", (1.02, 1.02, 1.02)), ("Concrete", (0.96, 0.96, 0.95)),
                ("ConcreteDark", (0.85, 0.84, 0.82)), ("Sand", (0.90, 0.82, 0.72))], (0.068, 0.052, 0.036), 0.80),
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
    mask_tex.image = load_img_cached(os.path.join(OUT, f"FarewellGate_01_{sec_name}_MASK.tif"), non_color=True)
    nt.links.new(uv_node.outputs["UV"], mask_tex.inputs["Vector"])
    sep_m = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mask_tex.outputs["Color"], sep_m.inputs["Color"])
    mask_outs = [None, sep_m.outputs["Red"], sep_m.outputs["Green"], sep_m.outputs["Blue"]]

    gnmo_tex = nt.nodes.new("ShaderNodeTexImage")
    gnmo_tex.image = load_img_cached(os.path.join(OUT, f"FarewellGate_01_{sec_name}_NMO.tif"), non_color=True)
    nt.links.new(uv_node.outputs["UV"], gnmo_tex.inputs["Vector"])

    dirt_tex = nt.nodes.new("ShaderNodeTexImage")
    dirt_tex.image = load_img_cached(os.path.join(OUT, f"FarewellGate_01_{sec_name}_DirtMASK.tif"), non_color=True)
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
build_pbr_basic_shader(bpy.data.materials["FG_METAL"],
                       os.path.join(OWN_L, "GateLayer_MetalGalv_BCR.tif"),
                       os.path.join(OWN_L, "GateLayer_MetalGalv_NMO.tif"), metal_scale=1.0)
build_pbr_basic_shader(bpy.data.materials["FG_PLAQUE"],
                       os.path.join(PLAQUE_SRC, "FarewellGate_01_Plaques_BCR.tif"),
                       os.path.join(PLAQUE_SRC, "FarewellGate_01_Plaques_NMO.tif"))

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
