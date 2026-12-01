"""Mosque_01 v5: one UV sheet per material section, layer masks and dirt masks painted by position, AO bake.

    blender --factory-startup -b <...>\\mosque_v5.blend --python mosque_v5_bake.py

Saves mosque_v5_baked.blend (preview materials included) and writes Mosque_01_v5_<Section>_{MASK,NMO,DirtMASK}.tif
plus Mosque_01_v5_report.json into the addon. The old Mosque_01_MASK / NMO are left alone.
Global NMO stays flat (only occlusion), as in the old mosque.
"""
import bpy, bmesh, json, math, os, time
import numpy as np
from mathutils import Vector

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul\Prefabs\Structures\Mosque_01"
OUT_BLEND = r"D:\gronom\Auftraege\2016\GruppeAdler\Modding\bamiyan_highway\blender\mosque\mosque_v5_baked.blend"
T0 = time.time()
log = lambda *a: print("V5B %6.1fs" % (time.time() - T0), *a, flush=True)

# material in the blend -> (section name = engine slot Mosque_01_<name>, mask resolution)
SECTIONS = {"MOS_PLASTER": ("Plaster", 4096), "MOS_STONE": ("Stone", 4096), "MOS_ROOF": ("Roof", 2048),
            "MOS_TRIM": ("Trim", 2048), "MOS_DOME": ("Dome", 2048), "MOS_RIB": ("Rib", 1024),
            "MOS_PAINT": ("Paint", 512), "MOS_INTERIOR": ("Interior", 2048), "MOS_FLOOR": ("Floor", 2048)}
# section -> four layers (base, mask R, mask G, mask B): (layer, tint linear)
LAYERS = {
    "Plaster": [("Plaster", 1.0), ("Band", 1.0), ("PlasterOld", 1.0), ("Joint", 1.0)],
    "Stone": [("Concrete", 1.0), ("ConcreteDark", 1.0), ("Trim", 1.0), ("ConcreteDark", 0.55)],
    "Roof": [("Concrete", 1.0), ("ConcreteDark", 1.0), ("PlasterOld", 0.85), ("ConcreteDark", 0.5)],
    "Trim": [("Trim", 1.0), ("Band", 1.0), ("PlasterOld", 1.0), ("Joint", 1.0)],
    "Dome": [("Dome", 1.0), ("Rib", 1.0), ("PlasterOld", 1.0), ("Plaster", 1.0)],
    "Rib": [("Rib", 1.0), ("Band", 1.0), ("PlasterOld", 0.9), ("Dome", 1.0)],
    "Paint": [("Trim", 1.05), ("Plaster", 1.0), ("PlasterOld", 1.0), ("Joint", 1.0)],
    # inside: clean, no wear, no dirt
    "Interior": [("Dome", 1.08), ("Band", 1.05), ("Plaster", 1.0), ("Joint", 0.95)],
    "Floor": [("Trim", 1.0), ("Plaster", 1.0), ("Trim", 0.9), ("Band", 0.75)],
}
REPEAT = {"Plaster": 2.0, "Band": 1.6, "Joint": 1.2, "PlasterOld": 2.0, "Trim": 1.0, "Concrete": 2.0,
          "ConcreteDark": 1.7, "Dome": 2.0, "Rib": 1.2}
DIRT_COLOR = (0.085, 0.066, 0.047)          # linear
DIRT_OPACITY = 0.80
WEATHER = {"Dome": 0.62, "Rib": 0.62, "Roof": 0.65}      # share of the full wear and dirt; others 1.0

o = bpy.data.objects["Mosque_LOD0"]
me = o.data
scene = bpy.context.scene
for other in bpy.data.objects:
    if other != o and other.type == 'MESH':
        other.hide_render = True
        other.hide_set(True)
o.hide_set(False)
o.hide_render = False
bpy.context.view_layer.objects.active = o
for sel in bpy.context.selected_objects:
    sel.select_set(False)
o.select_set(True)
slot_names = [m.name for m in me.materials]

# ---------------------------------------------------------------- 1. UVs: every section fills its own 0..1 sheet
scene.tool_settings.use_uv_select_sync = True
while me.uv_layers:
    me.uv_layers.remove(me.uv_layers[0])
me.uv_layers.new(name="UVMap")
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])     # long n-gons unwrap badly
bm.to_mesh(me); bm.free()
mat_of = np.zeros(len(me.polygons), np.int32)
me.polygons.foreach_get("material_index", mat_of)
for index, name in enumerate(slot_names):
    if not (mat_of == index).any():
        continue
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    me.polygons.foreach_set("select", mat_of == index)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), margin_method='FRACTION', island_margin=0.0,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    # no uv.select_all here: with UV sync on it selects the whole mesh and all sections end up on one sheet
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=False, scale=True, margin_method='FRACTION', margin=0.0022, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
log("unwrapped")

me.calc_loop_triangles()
n_tri = len(me.loop_triangles)
loops = np.zeros(n_tri * 3, np.int32); me.loop_triangles.foreach_get("loops", loops); loops = loops.reshape(-1, 3)
polys = np.zeros(n_tri, np.int32); me.loop_triangles.foreach_get("polygon_index", polys)
loop_vert = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", loop_vert)
co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
face_n = np.zeros(len(me.polygons) * 3, np.float32); me.polygons.foreach_get("normal", face_n); face_n = face_n.reshape(-1, 3)
P = co[loop_vert[loops]]
T = uv[loops]
N = face_n[polys]
tri_mat = mat_of_tri = np.zeros(n_tri, np.int32)
poly_mat = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", poly_mat)
tri_mat = poly_mat[polys]
area3d = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
d1, d2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
areauv = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2

# ---------------------------------------------------------------- 2. occlusion, all sections in one bake
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'HIP'
prefs.get_devices()
for dev in prefs.devices:
    dev.use = dev.type == 'HIP'
scene.cycles.device = 'GPU'
scene.cycles.samples = 64
scene.cycles.use_denoising = False
if scene.world is None:
    scene.world = bpy.data.worlds.new("w")
scene.world.light_settings.distance = 2.5
keep = list(me.materials)
ao_images = {}
for index, name in enumerate(slot_names):
    res = SECTIONS.get(name, ("x", 64))[1]
    img = bpy.data.images.new("ao_" + name, res, res, alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    mat = bpy.data.materials.new("bake_" + name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    me.materials[index] = mat
    ao_images[name] = img
scene.render.bake.margin = 8
scene.render.bake.use_clear = True
bpy.ops.object.bake(type='AO')
for index, mat in enumerate(keep):
    me.materials[index] = mat
log("occlusion baked")


def pixels(img):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


# ---------------------------------------------------------------- 2b. where the rain gets to
# A sky that only shines from within 50 degrees of straight up = falling, wind-driven rain. The light a surface
# collects from it is the rain that can hit it: eaves, hoods, soffits and the porch roof shelter what is below.
world = bpy.data.worlds.new("rain")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
coord = nt.nodes.new("ShaderNodeTexCoord")
xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
cone = nt.nodes.new("ShaderNodeMath"); cone.operation = 'GREATER_THAN'; cone.inputs[1].default_value = math.cos(math.radians(50))
back = nt.nodes.new("ShaderNodeBackground")
wout = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(coord.outputs["Generated"], xyz.inputs[0])
nt.links.new(xyz.outputs["Z"], cone.inputs[0])
nt.links.new(cone.outputs[0], back.inputs["Color"])
nt.links.new(back.outputs[0], wout.inputs["Surface"])
for light in (b for b in bpy.data.objects if b.type == 'LIGHT'):
    light.hide_render = True
rain_images = {}
for index, name in enumerate(slot_names):
    res = SECTIONS.get(name, ("x", 64))[1]
    res = min(res, 2048)                                     # soft by nature, and quicker
    img = bpy.data.images.new("rain_" + name, res, res, alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    mat = bpy.data.materials.new("rainbake_" + name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    me.materials[index] = mat
    rain_images[name] = img
scene.cycles.samples = 192
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT'})
for index, mat in enumerate(keep):
    me.materials[index] = mat
log("rain exposure baked")
OPEN_WALL = 0.13                                             # what a free-standing vertical wall collects


# ---------------------------------------------------------------- 3. helpers
def rasterise(select, res):
    pos = np.zeros((res, res, 3), np.float32)
    nrm = np.zeros((res, res, 3), np.float32)
    cover = np.zeros((res, res), bool)
    for t in np.nonzero(select)[0]:
        a, b, c = T[t] * res - 0.5
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-10:
            continue
        x0, x1 = max(int(min(a[0], b[0], c[0])) - 1, 0), min(int(max(a[0], b[0], c[0])) + 2, res - 1)
        y0, y1 = max(int(min(a[1], b[1], c[1])) - 1, 0), min(int(max(a[1], b[1], c[1])) + 2, res - 1)
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not m.any():
            continue
        pos[gy[m], gx[m]] = w0[m][:, None] * P[t, 0] + w1[m][:, None] * P[t, 1] + w2[m][:, None] * P[t, 2]
        nrm[gy[m], gx[m]] = N[t]
        cover[gy[m], gx[m]] = True
    return pos, nrm, cover


def dilate(img, cover, n=8):
    img, done = img.copy(), cover.copy()
    for _ in range(n):
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            take = ~done & np.roll(np.roll(done, dy, 0), dx, 1)
            img[take] = np.roll(np.roll(img, dy, 0), dx, 1)[take]
            done |= take
    return img


rng = np.random.default_rng(7)
LATTICE = rng.random((64, 64, 64)).astype(np.float32)


def vnoise(p):
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * LATTICE[(i[:, 0] + dx) % 64, (i[:, 1] + dy) % 64, (i[:, 2] + dz) % 64]
    return out


def fbm(p, freq, seed=0, octaves=4, stretch=(1, 1, 1)):
    q = p * np.array(stretch, np.float32) * freq + seed * 7.31
    total, amp, norm = 0.0, 1.0, 0.0
    for _ in range(octaves):
        total = total + amp * vnoise(q)
        norm += amp
        amp *= 0.5
        q = q * 2.03 + 11.7
    return total / norm


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def line(value, at, half, soft=0.006):
    return sm(half + soft, half, np.abs(value - at))


# ---------------------------------------------------------------- 4. what each section looks like
BODY_BANDS = ((1.90, 2.50), (3.45, 3.92), (5.35, 5.65))
DRUM_BANDS = ((6.15, 6.45), (7.72, 7.97), (8.02, 8.46))
WINDOW_OFFSETS = (-1.65, 0.0, 1.65)


def common(p, n, ao):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, y)
    az = np.arctan2(y, x)
    side = np.round((np.degrees(az) - 90.0) / 45.0).astype(int) % 8
    a = np.radians(90.0 + 45.0 * side)
    along = -x * np.sin(a) + y * np.cos(a)                    # metres along the octagon side
    big, mid, fine = fbm(p, 0.35, 1), fbm(p, 1.5, 2), fbm(p, 6.0, 3)
    streak = fbm(p, 1.0, 4, 3, (5.0, 5.0, 0.35))              # long vertical runs
    up = sm(0.55, 0.95, n[:, 2])
    grime = sm(0.78, 0.30, ao)
    return x, y, z, r, az, side, along, big, mid, fine, streak, up, grime


def window_streaks(side, along, z, sill, reach, half=0.78):
    """Dirt washing down below the sills."""
    near = np.zeros_like(z)
    for off in WINDOW_OFFSETS:
        edge = np.maximum(sm(0.16, 0.0, np.abs(along - off - half)), sm(0.16, 0.0, np.abs(along - off + half)))
        under = sm(half + 0.05, half - 0.25, np.abs(along - off)) * 0.45
        near = np.maximum(near, np.maximum(edge, under))
    depth = sill - z
    return near * np.where((depth > 0) & (side != 0), sm(reach, 0.05, depth), 0.0)


def drum_streaks(az, r, z):
    """Short runs below the two ends of each drum sill, down to the roof."""
    pitch = 2 * math.pi / 14
    off = (((az - math.radians(90.0)) + pitch / 2) % pitch - pitch / 2) * r      # metres from the window's middle
    ends = sm(0.13, 0.0, np.abs(np.abs(off) - 0.50))
    return ends * ((z < 6.48) & (z > 6.05) & (r > 5.3) & (r < 5.6)) * sm(0.55, 0.05, 6.48 - z)


def outlets(x, y, z):
    """Splash around the foot of each downpipe."""
    near = np.zeros_like(z)
    for corner in (157.5, 22.5, 247.5, 292.5):
        a = math.radians(corner)
        d = np.hypot(x - 10.15 * math.cos(a), y - 10.15 * math.sin(a))
        near = np.maximum(near, sm(0.9, 0.1, d) * (z < 1.5))
    return near


def paint(section, p, n, ao, rain):
    x, y, z, r, az, side, along, big, mid, fine, streak, up, grime = common(p, n, ao)
    zero = np.zeros_like(z)
    R, G, B = zero.copy(), zero.copy(), zero.copy()
    if section == "Interior":                                    # plain plaster with a painted dado
        wall = (np.abs(n[:, 2]) < 0.5) & (r > 6.0)
        R = sm(1.93, 1.91, z) * wall
        B = np.maximum(line(z, 1.92, 0.018), line(z, 5.30, 0.015)) * wall
        return np.stack([R, G, B], 1).astype(np.float32), zero.astype(np.float32)
    if section == "Floor":                                       # laid stone slabs with fine joints
        tx, ty = np.floor(x / 0.8), np.floor(y / 0.8)
        R = ((tx + ty) % 2 == 0) * 0.45
        B = np.maximum(sm(0.008, 0.003, np.abs((x % 0.8) - 0.4)), sm(0.008, 0.003, np.abs((y % 0.8) - 0.4)))
        return np.stack([R, G, B], 1).astype(np.float32), zero.astype(np.float32)
    E = np.clip(rain / OPEN_WALL, 0, 1)                          # 0 = never gets wet, 1 = fully exposed
    wet = 0.18 + 0.82 * E                                        # sheltered corners only gather a little dust
    D = grime * 0.55 * wet + sm(0.62, 0.80, big + (fine - 0.5) * 0.3) * (0.07 if section == "Dome" else 0.16) * E
    if section == "Plaster":
        body = (r > 8.2) & (z < 5.7)
        drum = (r < 6.4) & (z > 6.05) & (z < 8.6)
        wall = np.abs(n[:, 2]) < 0.5
        for lo, hi in BODY_BANDS:
            R = np.maximum(R, line(z, (lo + hi) / 2, (hi - lo) / 2) * body)
            B = np.maximum(B, np.maximum(line(z, lo, 0.012), line(z, hi, 0.012)) * body * wall)
        for lo, hi in DRUM_BANDS:
            R = np.maximum(R, line(z, (lo + hi) / 2, (hi - lo) / 2) * drum)
            B = np.maximum(B, np.maximum(line(z, lo, 0.009), line(z, hi, 0.009)) * drum * wall)
        for zl in (1.66, 2.98, 4.46, 4.92):                    # thin courses between the bands
            B = np.maximum(B, line(z, zl, 0.007) * body * wall * 0.85)
        for k, (lo, hi) in enumerate(BODY_BANDS[:2]):          # upright joints split the bands into blocks
            phase = np.abs(((along + k * 0.62) % 1.24) - 0.62)
            B = np.maximum(B, sm(0.016, 0.008, phase) * body * wall * (z > lo) * (z < hi) * 0.9)
        old = sm(0.56, 0.72, fbm(p, 0.55, 9) + (fine - 0.5) * 0.35)
        G = old * (0.20 + 0.55 * sm(2.6, 0.9, z)) * (0.35 + 0.65 * E)
        D = np.maximum(D, sm(1.95, 0.95, z + (mid - 0.5) * 0.7) * (0.35 + 0.6 * fine) * E * body)    # splash at the foot
        D = np.maximum(D, window_streaks(side, along, z, 2.82, 1.25) * (0.25 + 0.65 * sm(0.4, 0.65, streak)) * body)
        D = np.maximum(D, drum * sm(6.75, 6.12, z + (mid - 0.5) * 0.3) * (0.3 + 0.6 * fine) * E)     # splash off the roof
        D = np.maximum(D, drum_streaks(az, r, z) * (0.35 + 0.5 * sm(0.4, 0.65, streak)))
        D = np.maximum(D, sm(0.56, 0.80, streak) * sm(0.45, 0.7, big) * wall * 0.18 * E * E)
    elif section == "Trim":
        cap = ((z > 6.318) & (z < 6.40)) | ((z > 4.688) & (z < 4.76) & (y > 8.7) & (np.abs(x) < 3.95))
        R = cap * 1.0
        G = sm(0.58, 0.75, fbm(p, 1.1, 19) + (fine - 0.5) * 0.3) * 0.45
        D = np.maximum(grime * 0.75 * wet, up * (0.25 + 0.45 * mid) * E)         # ledges catch it, soffits do not
        D = np.maximum(D, sm(0.52, 0.72, streak) * sm(0.35, 0.7, big) * 0.40 * E)
    elif section == "Stone":
        R = sm(0.45, 0.70, big + (mid - 0.5) * 0.6) * 0.85
        nosing = (z < 0.93) & (np.abs(n[:, 2]) < 0.6)
        G = np.maximum(nosing * sm(0.3, 0.6, fine) * 0.7, up * sm(0.55, 0.75, fbm(p, 2.2, 29)) * 0.35)
        steps = (z < 0.89) & (y > 9.9) & (up > 0.5)
        B = steps * sm(0.011, 0.005, np.abs(((x + 0.8 * np.floor((y - 14.13) / 0.4)) % 1.8) - 0.9)) * 0.8
        plinth = (z > 0.93) & (z < 1.47) & (r > 8.8) & (up < 0.5)
        B = np.maximum(B, plinth * sm(0.012, 0.005, np.abs((along % 0.95) - 0.475)))
        base_top = (up > 0.5) & (z > 0.85) & (z < 0.96)
        B = np.maximum(B, base_top * np.maximum(sm(0.012, 0.005, np.abs((x % 0.9) - 0.45)),
                                                sm(0.012, 0.005, np.abs((y % 0.9) - 0.45))))
        D = np.maximum(D, sm(1.5, 0.0, z + (mid - 0.5) * 0.9) * (0.35 + 0.6 * fine) * (1.0 - 0.5 * up) * (0.15 + 0.85 * E))
        D = np.maximum(D, up * sm(0.45, 0.72, mid) * 0.45 * E)
        D = np.maximum(D, sm(0.5, 0.7, streak) * (up < 0.5) * 0.35 * E)
        D = np.maximum(D, outlets(x, y, z) * (0.35 + 0.55 * mid))                 # where the downpipes empty
    elif section == "Roof":
        R = sm(0.44, 0.66, fbm(p, 0.45, 31) + (mid - 0.5) * 0.5) * 0.9                            # broad water stains
        G = sm(0.62, 0.74, fbm(p, 0.8, 37) + (fine - 0.5) * 0.4) * 0.55                           # patch repairs
        flat = up > 0.8
        seam = np.abs(((np.degrees(az) - 90.0) % 45.0) - 22.5) * np.radians(1.0) * r
        B = flat * (r > 5.45) * np.maximum(line(seam, 0.0, 0.014), line(r, 7.45, 0.012)) * 0.85
        porch = flat & (z < 5.0)
        B = np.maximum(B, porch * np.maximum(sm(0.014, 0.006, np.abs((x % 1.9) - 0.95)), line(y, 11.3, 0.012)) * 0.85)
        puddle = fbm(p, 0.9, 41)
        D = np.maximum(D, flat * line(puddle, 0.57, 0.008, 0.05) * sm(0.45, 0.65, big) * 0.30)      # faint tide marks
        D = np.maximum(D, flat * sm(0.50, 0.75, puddle) * 0.42)
        D = np.maximum(D, flat * np.maximum(sm(8.3, 9.4, r), sm(6.3, 5.4, r)) * (0.3 + 0.6 * mid) * (z > 5.5))
        D = np.maximum(D, (~flat) * (sm(0.45, 0.7, streak) * 0.6) * E)
        for corner in (157.5, 22.5, 247.5, 292.5):                                              # runs into the drains
            a = math.radians(corner + 1.875)
            near = np.hypot(x - 9.98 * math.cos(a), y - 9.98 * math.sin(a))
            D = np.maximum(D, sm(0.85, 0.16, near) * (z > 6.0) * (0.35 + 0.5 * mid))
    elif section == "Dome":
        R = sm(0.52, 0.75, streak) * 0.30
        G = sm(0.66, 0.80, fbm(p, 0.6, 43) + (fine - 0.5) * 0.4) * 0.28
        B = sm(0.40, 0.70, fbm(p, 0.4, 47)) * 0.65
        meridian = fbm(np.stack([az * 5.5, z * 0.22, r * 0.0], 1).astype(np.float32), 1.0, 53, 3)
        D = np.maximum(D, sm(0.52, 0.80, meridian) * (0.12 + 0.26 * sm(14.0, 9.5, z)))             # rain runs off the apex
        D = np.maximum(D, sm(10.4, 8.8, z) * (0.2 + 0.55 * mid))
    elif section == "Rib":
        R = sm(0.5, 0.72, mid) * 0.5
        G = sm(0.6, 0.76, fine) * 0.5
        D = np.maximum(D, sm(10.6, 9.0, z) * 0.6)
        D = np.maximum(D, sm(0.52, 0.72, streak) * 0.4)
    else:                                                       # Paint: the white porch pilasters
        R = sm(0.55, 0.75, mid) * 0.35
        G = sm(0.58, 0.76, fbm(p, 1.0, 61)) * 0.5
        D = np.maximum(D, sm(1.8, 0.9, z) * 0.6 * E)
    for corner in (157.5, 22.5, 247.5, 292.5):                       # inside the drain shafts it is dark
        a = math.radians(corner + 1.875)
        shaft = (np.hypot(x - 9.98 * math.cos(a), y - 9.98 * math.sin(a)) < 0.14) & (z < 6.085) & (z > 5.7)
        D = np.where(shaft, 1.0, D)
    D = np.clip(D * (0.72 + 0.56 * fine), 0, 1)
    strength = WEATHER.get(section, 1.0)
    D = D * strength
    if section in WEATHER:
        G = G * strength                                       # old patches
        R = R * (strength if section == "Roof" or section == "Rib" else 1.0)
        if section == "Dome":
            R, B = R * strength, B * strength
    return np.stack([R, G, B], 1).astype(np.float32), D.astype(np.float32)


def save_tif(name, rgba, with_alpha):
    res = rgba.shape[0]
    img = bpy.data.images.new(name, res, res, alpha=with_alpha, is_data=True)
    img.colorspace_settings.name = 'Non-Color'
    if with_alpha:
        img.alpha_mode = 'CHANNEL_PACKED'
    img.pixels.foreach_set(np.ascontiguousarray(rgba, np.float32).ravel())
    img.filepath_raw = os.path.join(ADDON, name + ".tif")
    img.file_format = 'TIFF'
    img.save()
    img.source = 'FILE'
    return img


report = {"sections": {}, "dirt": {"color_linear": DIRT_COLOR, "opacity": DIRT_OPACITY}, "repeat_m": REPEAT}
images = {}
for slot, (section, res) in SECTIONS.items():
    index = slot_names.index(slot)
    select = tri_mat == index
    if not select.any():
        continue
    pos, nrm, cover = rasterise(select, res)
    ao = pixels(ao_images[slot])[..., 0]
    rain = pixels(rain_images[slot])[..., 0]
    if rain.shape[0] != res:
        k = res // rain.shape[0]
        rain = np.repeat(np.repeat(rain, k, 0), k, 1)
    floor_ao = 0.75 if section in ("Interior", "Floor") else 0.35     # no blotchy dark patches indoors
    ao = floor_ao + (1.0 - floor_ao) * np.clip(ao, 0, 1) ** 1.05
    rgb, dirt = paint(section, pos[cover], nrm[cover], ao[cover], rain[cover])
    log(section, "rain percentiles 10/50/90", [round(float(v), 3) for v in np.percentile(rain[cover], (10, 50, 90))])
    mask = np.zeros((res, res, 4), np.float32); mask[..., 3] = 1
    dmask = np.zeros((res, res, 4), np.float32); dmask[..., 3] = 1
    m3 = np.zeros((res, res, 3), np.float32); m3[cover] = rgb
    d3 = np.zeros((res, res, 3), np.float32); d3[cover] = dirt[:, None]
    mask[..., :3] = dilate(m3, cover)
    dmask[..., :3] = dilate(d3, cover)
    nmo = np.zeros((res, res, 4), np.float32)
    nmo[..., 0] = nmo[..., 1] = 0.502
    nmo[..., 3] = dilate(np.where(cover, ao, 1.0)[..., None], cover)[..., 0]
    base = "Mosque_01_v5_" + section
    images[section] = (save_tif(base + "_MASK", mask, False), save_tif(base + "_DirtMASK", dmask, False),
                       save_tif(base + "_NMO", nmo, True))
    mpu = math.sqrt(area3d[select].sum() / areauv[select].sum())
    density = res / mpu
    report["sections"][section] = {"metres_per_uv": round(float(mpu), 3), "mask_texels_per_m": round(float(density)),
                                   "tris": int(select.sum()), "area_m2": round(float(area3d[select].sum()), 1),
                                   "layers": LAYERS[section]}
    log(section, report["sections"][section]["metres_per_uv"], "m/uv", round(float(density)), "mask px/m")

with open(os.path.join(ADDON, "Mosque_01_v5_report.json"), "w") as f:
    json.dump(report, f, indent=1)


# ---------------------------------------------------------------- 5. preview materials (imitate MatPBRMulti)
def load(name, data):
    img = bpy.data.images.load(os.path.join(ADDON, "_Layers", name + ".tif"), check_existing=True)
    if data:
        img.colorspace_settings.name = 'Non-Color'
    return img


def preview(slot, section):
    mat = bpy.data.materials[slot]
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    out = new("ShaderNodeOutputMaterial")
    bsdf = new("ShaderNodeBsdfPrincipled")
    link(bsdf.outputs[0], out.inputs[0])
    uvn = new("ShaderNodeUVMap"); uvn.uv_map = "UVMap"

    def tex(img, vector=None):
        t = new("ShaderNodeTexImage"); t.image = img
        link(vector or uvn.outputs[0], t.inputs[0])
        return t

    def mix(a, b, fac, blend='MIX'):
        m = new("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = blend
        if isinstance(fac, float):
            m.inputs[0].default_value = fac
        else:
            link(fac, m.inputs[0])
        for socket, value in ((m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(value, tuple):
                socket.default_value = value
            else:
                link(value, socket)
        return m.outputs[2]

    mask_img, dirt_img, nmo_img = images[section]
    mask = tex(mask_img)
    split = new("ShaderNodeSeparateColor"); link(mask.outputs[0], split.inputs[0])
    mpu = report["sections"][section]["metres_per_uv"]
    colour = normal = rough = None
    for i, (layer, tint) in enumerate(LAYERS[section]):
        mapping = new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (mpu / REPEAT[layer], mpu / REPEAT[layer], 1)
        link(uvn.outputs[0], mapping.inputs[0])
        bcr = tex(load("MosqueV5Layer_%s_BCR" % layer, False), mapping.outputs[0])
        nmo = tex(load("MosqueV5Layer_%s_NMO" % layer, True), mapping.outputs[0])
        c = mix(bcr.outputs["Color"], (tint, tint, tint, 1), 1.0, 'MULTIPLY')
        if colour is None:
            colour, normal, rough = c, nmo.outputs["Color"], bcr.outputs["Alpha"]
        else:
            fac = split.outputs[i - 1]
            colour = mix(colour, c, fac)
            normal = mix(normal, nmo.outputs["Color"], fac)
            r = new("ShaderNodeMix"); r.data_type = 'FLOAT'
            link(fac, r.inputs[0]); link(rough, r.inputs[2]); link(bcr.outputs["Alpha"], r.inputs[3])
            rough = r.outputs[0]
    dirt = tex(dirt_img)
    fac = new("ShaderNodeMath"); fac.operation = 'MULTIPLY'; fac.inputs[1].default_value = DIRT_OPACITY
    link(dirt.outputs[0], fac.inputs[0])
    colour = mix(colour, (*DIRT_COLOR, 1.0), fac.outputs[0])
    occlusion = tex(nmo_img)
    colour = mix(colour, occlusion.outputs["Alpha"], 0.6, 'MULTIPLY')
    link(colour, bsdf.inputs["Base Color"])
    link(rough, bsdf.inputs["Roughness"])
    sep = new("ShaderNodeSeparateColor"); link(normal, sep.inputs[0])
    flip = new("ShaderNodeMath"); flip.operation = 'SUBTRACT'; flip.inputs[0].default_value = 1.0
    link(sep.outputs[1], flip.inputs[1])
    comb = new("ShaderNodeCombineColor")
    link(sep.outputs[0], comb.inputs[0]); link(flip.outputs[0], comb.inputs[1]); comb.inputs[2].default_value = 1.0
    nm = new("ShaderNodeNormalMap"); nm.uv_map = "UVMap"
    link(comb.outputs[0], nm.inputs["Color"])
    link(nm.outputs[0], bsdf.inputs["Normal"])


for slot, (section, _) in SECTIONS.items():
    if section in images:
        preview(slot, section)


def flat(name, colour, rough, metal):
    mat = bpy.data.materials.get(name)
    if not mat:
        return
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal


flat("MOS_GOLD", (0.62, 0.45, 0.17), 0.42, 1.0)            # matte brass
flat("Glas", (0.03, 0.045, 0.06), 0.08, 0.0)
flat("Rahmen_weiss", (0.62, 0.60, 0.55), 0.6, 0.0)
for other in bpy.data.objects:
    if other.name.startswith("Pane_"):
        other.hide_set(False)
        other.hide_render = False
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
log("saved", OUT_BLEND)
