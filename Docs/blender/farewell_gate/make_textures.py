"""Generate photo-scanned 2K PBR tiling layers + 4K sculpted relief/calligraphy Plaque PBR set.

    blender --background --factory-startup --python make_textures.py

Follows AGENTS.md & Docs/Enfusion_PBR_Quality_Rules.md strictly:
  - 100% real photo-scanned PBR base textures (Poly Haven CC0 red_brick, fine_grained_wood +
    project MosqueLayer_Marble & MosqueV5Layer_Plaster scans). Zero procedural Wave/Noise stripes.
  - Exact Enfusion MatPBRBasic / MatPBRMulti channel packing:
      BCR.RGB = sRGB Base Color, BCR.A = Roughness
      NMO.R = Normal.X, NMO.G = 1 - Normal.Y (DirectX), NMO.B = Metalness, NMO.A = Real AO
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.join(HERE, "_scratch")
TEX_SRC = os.path.join(SCRATCH, "tex")
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
DEST = os.path.join(ADDON, "Prefabs", "Structures", "FarewellGate_01")
LAYERS_OUT = os.path.join(DEST, "_Layers")
PREVIEWS = os.path.join(HERE, "previews")
os.makedirs(LAYERS_OUT, exist_ok=True)
os.makedirs(PREVIEWS, exist_ok=True)

sys.path.insert(0, HERE)
from tiff_io import load_image_rgba, save_tiff
from persian_shaper import shape_rtl


def to_linear(s):
    return np.where(s <= 0.04045, s / 12.92, np.power(np.maximum(s + 0.055, 0.0) / 1.055, 2.4))


def to_srgb(l):
    l = np.clip(l, 0.0, 1.0)
    return np.where(l <= 0.0031308, l * 12.92, 1.055 * np.power(l, 1.0 / 2.4) - 0.055)


def rnm_blend(n_base_dx, n_detail_dx):
    """Blend two DirectX [0..1] normal maps (R=+X, G=-Y_gl) via Reoriented Normal Mapping."""
    # Convert from DirectX [0..1] to OpenGL tangent vectors [-1..1]
    bx = n_base_dx[..., 0] * 2.0 - 1.0
    by = (1.0 - n_base_dx[..., 1]) * 2.0 - 1.0
    bz = np.sqrt(np.maximum(0.0, 1.0 - bx * bx - by * by))

    dx = n_detail_dx[..., 0] * 2.0 - 1.0
    dy = (1.0 - n_detail_dx[..., 1]) * 2.0 - 1.0
    dz = np.sqrt(np.maximum(0.0, 1.0 - dx * dx - dy * dy))

    t0, t1, t2 = bx, by, bz + 1.0
    u0, u1, u2 = -dx, -dy, dz
    dot = t0 * u0 + t1 * u1 + t2 * u2
    rx = t0 * dot - u0 * t2
    ry = t1 * dot - u1 * t2
    rz = t2 * dot - u2 * t2
    inv_len = 1.0 / np.maximum(np.sqrt(rx * rx + ry * ry + rz * rz), 1e-6)
    nx = rx * inv_len
    ny = ry * inv_len
    # Convert back to DirectX [0..1]: G = 0.5 - 0.5 * ny = 1 - (0.5 + 0.5 * ny)
    return np.stack([0.5 + 0.5 * nx, 0.5 - 0.5 * ny], axis=-1)


# ==============================================================================
# PART 1: PHOTO-SCANNED 2K TILING LAYERS
# ==============================================================================
print("Building 2K photo-scanned PBR layers...")

# 1A & 1B: GateLayer_BrickTan & GateLayer_BrickWarm from Poly Haven CC0 red_brick scan
rb_diff = to_linear(load_image_rgba(os.path.join(TEX_SRC, "red_brick", "diff.png"))[..., :3])
rb_nor = load_image_rgba(os.path.join(TEX_SRC, "red_brick", "nor_dx.png"))[..., :2]
rb_rough = load_image_rgba(os.path.join(TEX_SRC, "red_brick", "rough.png"))[..., 0]
rb_ao = load_image_rgba(os.path.join(TEX_SRC, "red_brick", "ao.png"))[..., 0]

# Distinguish brick face vs mortar joint directly from the photo scan's natural redness/chroma!
# Mortar is neutral grey (R - B ~ 0.01..0.04), fired clay brick has high warmth (R - B > 0.07)
chroma = rb_diff[..., 0] - rb_diff[..., 2]
brick_mask = np.clip((chroma - 0.035) / 0.095, 0.0, 1.0)[..., None]

# Grade brick face to sun-baked Bamiyan buff-terracotta (Photos 1 & 2) while brightening mortar to warm lime mortar!
brick_mean = (rb_diff * brick_mask).sum((0, 1)) / np.maximum(brick_mask.sum(), 1.0)
mortar_mask = 1.0 - brick_mask
mortar_mean = (rb_diff * mortar_mask).sum((0, 1)) / np.maximum(mortar_mask.sum(), 1.0)

for stem, goal_brick_srgb, goal_mortar_srgb, contrast, n_strength in (
    ("GateLayer_BrickTan",  (186, 141, 107), (212, 202, 186), 0.88, 0.92),
    ("GateLayer_BrickWarm", (162, 114,  84), (198, 186, 170), 0.95, 1.00),
):
    gb = to_linear(np.array(goal_brick_srgb, np.float32) / 255.0)
    gm = to_linear(np.array(goal_mortar_srgb, np.float32) / 255.0)
    b_col = gb + (rb_diff * (gb / brick_mean) - gb) * contrast
    m_col = gm + (rb_diff * (gm / mortar_mean) - gm) * 0.70
    col_lin = brick_mask * b_col + mortar_mask * m_col
    rough = np.clip(rb_rough * 0.92 + 0.06, 0.58, 0.98)
    nor = 0.5 + (rb_nor - 0.5) * n_strength
    ao = np.clip(rb_ao, 0.35, 1.0)
    save_tiff(os.path.join(LAYERS_OUT, f"{stem}_BCR.tif"), np.dstack([to_srgb(col_lin), rough]))
    save_tiff(os.path.join(LAYERS_OUT, f"{stem}_NMO.tif"), np.dstack([nor[..., 0], nor[..., 1], np.zeros_like(ao), ao]))

# 1C: GateLayer_WoodYellow from Poly Haven CC0 fine_grained_wood scan (no plank gaps!)
wd_diff = to_linear(load_image_rgba(os.path.join(TEX_SRC, "fine_grained_wood", "diff.png"))[..., :3])
wd_nor = load_image_rgba(os.path.join(TEX_SRC, "fine_grained_wood", "nor_dx.png"))[..., :2]
wd_rough = load_image_rgba(os.path.join(TEX_SRC, "fine_grained_wood", "rough.png"))[..., 0]
wd_ao = load_image_rgba(os.path.join(TEX_SRC, "fine_grained_wood", "ao.png"))[..., 0]

# Grade to Bamiyan ochre-yellow painted window wood, keeping wood grain luminance variations
wd_lum = wd_diff.mean(-1, keepdims=True)
wd_rel = wd_lum / np.maximum(wd_lum.mean(), 1e-4)
goal_yellow = to_linear(np.array([204.0, 160.0, 66.0], np.float32) / 255.0)
# Paint covers raw wood slightly, keeping 45% grain contrast and real wood pore normal/roughness
wd_painted = goal_yellow * (0.65 + 0.35 * wd_rel)
wd_paint_rough = np.clip(0.42 + 0.36 * wd_rough, 0.38, 0.84)
wd_paint_nor = 0.5 + (wd_nor - 0.5) * 0.75
save_tiff(os.path.join(LAYERS_OUT, "GateLayer_WoodYellow_BCR.tif"), np.dstack([to_srgb(wd_painted), wd_paint_rough]))
save_tiff(os.path.join(LAYERS_OUT, "GateLayer_WoodYellow_NMO.tif"),
          np.dstack([wd_paint_nor[..., 0], wd_paint_nor[..., 1], np.zeros_like(wd_ao), np.clip(wd_ao, 0.55, 1.0)]))

# 1D: GateLayer_MetalGalv (512x512 weathered galvanized steel, linear albedo ~0.40 per Enfusion PBR Rule 3)
mg_r = wd_rough[::4, ::4]  # 512x512 organic scanned surface micro-variation
mg_n = 0.5 + (wd_nor[::4, ::4] - 0.5) * 0.25
mg_lin = np.stack([0.39 + 0.06 * (mg_r - 0.5), 0.40 + 0.06 * (mg_r - 0.5), 0.42 + 0.06 * (mg_r - 0.5)], axis=-1)
mg_rough = np.clip(0.36 + 0.22 * mg_r, 0.30, 0.65)
mg_metal = np.full_like(mg_r, 0.85)
mg_ao = np.clip(0.85 + 0.15 * wd_ao[::4, ::4], 0.75, 1.0)
save_tiff(os.path.join(LAYERS_OUT, "GateLayer_MetalGalv_BCR.tif"), np.dstack([to_srgb(mg_lin), mg_rough]))
save_tiff(os.path.join(LAYERS_OUT, "GateLayer_MetalGalv_NMO.tif"), np.dstack([mg_n[..., 0], mg_n[..., 1], mg_metal, mg_ao]))

# 1E: GateLayer_DarkInterior (128x128 dark room backing behind window glass)
dk_lin = np.full((128, 128, 3), 0.012, np.float32)
dk_rough = np.full((128, 128), 0.95, np.float32)
dk_nmo = np.dstack([np.full((128, 128), 0.5, np.float32), np.full((128, 128), 0.5, np.float32),
                    np.zeros((128, 128), np.float32), np.full((128, 128), 0.5, np.float32)])
save_tiff(os.path.join(LAYERS_OUT, "GateLayer_DarkInterior_BCR.tif"), np.dstack([to_srgb(dk_lin), dk_rough]))
save_tiff(os.path.join(LAYERS_OUT, "GateLayer_DarkInterior_NMO.tif"), dk_nmo)


# ==============================================================================
# PART 2: 4096x4096 HERO SCULPTED PLAQUES & CALLIGRAPHY SHEET
# ==============================================================================
print("Building 4K 3D orthographic relief & calligraphy stage...")

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)

FONT_SERIF = bpy.data.fonts.load(r"C:\Windows\Fonts\timesbd.ttf")
FONT_PERSIAN = bpy.data.fonts.load(r"C:\Windows\Fonts\arialbd.ttf")

COLL = bpy.context.scene.collection


def make_emissive_mat(name, rgb):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


# Encode (height_01, ink_mask, sandstone_vs_marble_mask) directly into raw RGB emission!
# R = height (0.50 = flat base plane, <0.50 = carved groove/alcove, >0.50 = raised relief)
# G = dark ink/paint in carved letters (1.0 = dark carved calligraphy, 0.0 = natural stone)
# B = stone material selector (0.0 = white veined marble, 1.0 = warm Bamiyan carved sandstone, 0.5 = emblem accent)
MAT_BASE_MARBLE = make_emissive_mat("BaseMarble", (0.50, 0.0, 0.0))
MAT_BASE_SAND   = make_emissive_mat("BaseSand",   (0.50, 0.0, 1.0))
MAT_CARVED_INK  = make_emissive_mat("CarvedInk",  (0.32, 1.0, 0.0))
MAT_CARVED_SAND = make_emissive_mat("CarvedSand", (0.34, 0.65, 1.0))
MAT_GROOVE_M    = make_emissive_mat("GrooveM",    (0.36, 0.15, 0.0))
MAT_RAISED_M    = make_emissive_mat("RaisedM",    (0.68, 0.0, 0.0))
MAT_EMBLEM_DARK = make_emissive_mat("EmblemDark", (0.66, 0.85, 0.5))

# Background plane [0..1] x [0..1] at Z = -0.50 so no relief or negative-offset element ever hides behind it!
bm_bg = bmesh.new()
vs = [bm_bg.verts.new((0, 0, -0.50)), bm_bg.verts.new((1, 0, -0.50)), bm_bg.verts.new((1, 1, -0.50)), bm_bg.verts.new((0, 1, -0.50))]
bm_bg.faces.new(vs)
me_bg = bpy.data.meshes.new("BG")
bm_bg.to_mesh(me_bg)
bm_bg.free()
me_bg.materials.append(MAT_BASE_MARBLE)
COLL.objects.link(bpy.data.objects.new("BG", me_bg))


def add_rect_2d(u0, v0, u1, v1, z, mat):
    bm = bmesh.new()
    vs = [bm.verts.new((u0, v0, z)), bm.verts.new((u1, v0, z)), bm.verts.new((u1, v1, z)), bm.verts.new((u0, v1, z))]
    bm.faces.new(vs)
    me = bpy.data.meshes.new("r")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    COLL.objects.link(bpy.data.objects.new("r", me))


def add_border_2d(u0, v0, u1, v1, thick_u, thick_v, z, mat):
    add_rect_2d(u0, v1 - thick_v, u1, v1, z, mat)
    add_rect_2d(u0, v0, u1, v0 + thick_v, z, mat)
    add_rect_2d(u0, v0, u0 + thick_u, v1, z, mat)
    add_rect_2d(u1 - thick_u, v0, u1, v1, z, mat)


def add_text_2d(body, cx, cy, size, font, mat, z=0.02, max_w=None, align_x="CENTER"):
    cu = bpy.data.curves.new(name="txt", type="FONT")
    cu.body = body
    cu.font = font
    cu.size = size
    cu.align_x = align_x
    cu.align_y = "CENTER"
    cu.extrude = 0.0
    ob = bpy.data.objects.new("txt", cu)
    COLL.objects.link(ob)
    bpy.context.view_layer.update()
    # Fit within max_w if needed so text never overflows a plaque border
    if max_w and ob.dimensions.x > max_w and ob.dimensions.x > 1e-5:
        ob.scale.x = max_w / ob.dimensions.x
        ob.scale.y = min(1.0, (max_w / ob.dimensions.x) * 1.12)
    ob.location = (cx, cy, z)
    ob.data.materials.append(mat)
    return ob


def add_emblem_crest(cx, cy, w, h, z=0.025):
    """Carved Bamiyan heritage crest: outer oval ring, light field, inner trilobed arch, standing figure."""
    n = 48
    for rad_s, z_off, mat in (
        (1.00, 0.000, MAT_EMBLEM_DARK),
        (0.84, 0.008, MAT_BASE_MARBLE),
        (0.72, 0.016, MAT_EMBLEM_DARK),
        (0.62, 0.022, MAT_BASE_MARBLE),
    ):
        bm = bmesh.new()
        pts = [bm.verts.new((cx + w * 0.5 * rad_s * math.cos(2 * math.pi * i / n),
                             cy + h * 0.5 * rad_s * math.sin(2 * math.pi * i / n), z + z_off)) for i in range(n)]
        bm.faces.new(pts)
        me = bpy.data.meshes.new("crest_ring")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        COLL.objects.link(bpy.data.objects.new("crest_ring", me))

    # Inner arched Buddha niche + standing figure in center of crest
    bm_f = bmesh.new()
    fig = [
        (-0.18, -0.40), (0.18, -0.40), (0.22, 0.10), (0.11, 0.22),
        (0.13, 0.32), (0.0, 0.42), (-0.13, 0.32), (-0.11, 0.22), (-0.22, 0.10)
    ]
    bm_f.faces.new([bm_f.verts.new((cx + w * px * 0.5, cy + h * py * 0.5, z + 0.030)) for px, py in fig])
    me_f = bpy.data.meshes.new("crest_fig")
    bm_f.to_mesh(me_f)
    bm_f.free()
    me_f.materials.append(MAT_EMBLEM_DARK)
    COLL.objects.link(bpy.data.objects.new("crest_fig", me_f))


# 1. Welcome Architrave (+Y): u in [0.02, 0.98], v in [0.86, 0.98]
add_border_2d(0.024, 0.868, 0.976, 0.972, 0.003, 0.004, 0.01, MAT_GROOVE_M)
add_text_2d("Welcome to Bamiyan City", 0.25, 0.920, 0.036, FONT_SERIF, MAT_CARVED_INK, z=0.02, max_w=0.38)
add_emblem_crest(0.50, 0.920, 0.048, 0.088)
add_text_2d(shape_rtl("به شهر باستانی بامیان خوش آمدید"), 0.75, 0.920, 0.040, FONT_PERSIAN, MAT_CARVED_INK, z=0.02, max_w=0.39)

# 2. Farewell Architrave (-Y): u in [0.02, 0.98], v in [0.72, 0.84]
add_border_2d(0.024, 0.728, 0.976, 0.832, 0.003, 0.004, 0.01, MAT_GROOVE_M)
add_text_2d("Good bye", 0.26, 0.780, 0.042, FONT_SERIF, MAT_CARVED_INK, z=0.02, max_w=0.26)
add_emblem_crest(0.50, 0.780, 0.048, 0.088)
add_text_2d(shape_rtl("خدا نگهدار"), 0.74, 0.780, 0.046, FONT_PERSIAN, MAT_CARVED_INK, z=0.02, max_w=0.28)

# 3. Welcome Buddha Relief Panels (+Y): buddha_left (0.02..0.21, 0.02..0.69), buddha_right (0.23..0.42, 0.02..0.69)
BUDDHA_SPECS = [
    (0.02, 0.02, 0.21, 0.69, "تندیس صلصل - بامیان باستانی", [
        "بامیان مهد تمدن و فرهنگ کهن",
        "گذرگاه تاریخی جاده ابریشم",
        "سرزمین صلصل و شمامه سرفراز",
        "نگین درخشان کوه پایه های بابا",
        "میراث جاودان تاریخ بشریت",
    ], "SALSAL NICHE - ANCIENT BAMIYAN", 1.0),
    (0.23, 0.02, 0.42, 0.69, "تندیس شمامه - دره بامیان", [
        "خوش آمدید به شهر باستانی بامیان",
        "دیار بند امیر و شهر غلغله",
        "سرزمین مهمان نوازی و همدلی",
        "یادگار هزاران سال هنر و معرفت",
        "سفر خوش در دره سبز بامیان",
    ], "SHAMAMA NICHE - BAMIYAN VALLEY", 0.93),
]

for (u0, v0, u1, v1, title_fa, lines_fa, sub_en, stature) in BUDDHA_SPECS:
    # Warm Bamiyan sandstone base at Z = -0.30 so 3D Buddha alcove [-0.14..+0.16] sits cleanly in front!
    add_rect_2d(u0, v0, u1, v1, -0.30, MAT_BASE_SAND)
    uc = (u0 + u1) * 0.5
    uw = (u1 - u0)
    # Upper cliff niche region: v in [0.24, 0.68], lower inscription tablet: v in [0.03, 0.21]
    add_rect_2d(u0 + 0.004, v0 + 0.008, u1 - 0.004, v0 + 0.212, 0.00, MAT_BASE_SAND)
    add_border_2d(u0 + 0.008, v0 + 0.012, u1 - 0.008, v0 + 0.205, 0.003, 0.003, 0.012, MAT_CARVED_SAND)
    add_text_2d(shape_rtl(title_fa), uc, v0 + 0.175, 0.015, FONT_PERSIAN, MAT_CARVED_SAND, z=0.02, max_w=uw * 0.84)
    for li, line in enumerate(lines_fa):
        vy = v0 + 0.142 - li * 0.022
        add_text_2d(shape_rtl(line), uc, vy, 0.0125, FONT_PERSIAN, MAT_CARVED_SAND, z=0.02, max_w=uw * 0.84)
    add_text_2d(sub_en, uc, v0 + 0.028, 0.0085, FONT_SERIF, MAT_CARVED_SAND, z=0.02, max_w=uw * 0.84)

    # Detailed 2.5D heightfield mesh for the Bamiyan Cliff Niche + Standing Buddha drapery folds!
    bm_b = bmesh.new()
    NX, NY = 96, 160
    vb_lo, vb_hi = v0 + 0.23, v1 - 0.015
    ub_lo, ub_hi = u0 + 0.008, u1 - 0.008
    # We'll bake vertex-height into vertex colors? Even simpler: create per-face emissive shades? No!
    # Wait: EEVEE renders Z-buffer / Mist pass natively!
    # Let's place REAL 3D Z-displacement on bm_b (Z in [-0.25 .. +0.25]) and read the camera Z/Mist pass for 16-bit smooth relief normals!
    grid = []
    for iy in range(NY + 1):
        fy = iy / NY
        vy = vb_lo + (vb_hi - vb_lo) * fy
        row = []
        for ix in range(NX + 1):
            fx = ix / NX
            ux = ub_lo + (ub_hi - ub_lo) * fx
            dx = (fx - 0.5) * 2.0  # -1..+1
            zn = fy                # 0..1
            # Cliff rock stratification & small monastic caves around outer cliff margin
            strata = 0.012 * math.sin(zn * 42.0 + 0.3 * math.sin(dx * 9.0))
            niche_hw = (0.74 - 0.07 * zn) if zn < 0.72 else 0.69 * math.sqrt(max(0.0, 1.0 - ((zn - 0.72) / 0.28) ** 2))
            # Trilobed shoulder lobes characteristic of Salsal & Shamama niches
            if 0.62 < zn < 0.82:
                niche_hw += 0.06 * math.sin((zn - 0.62) / 0.20 * math.pi)
            inside = niche_hw - abs(dx)
            if inside > 0.0:
                h_z = -0.14 * min(1.0, inside / 0.08)
                zb = (zn - 0.03) / (0.88 * stature)
                # Lotus pedestal
                if 0.0 <= zb < 0.08 and abs(dx) < 0.36:
                    p = math.sqrt(max(0.0, 1.0 - (dx / 0.36) ** 2))
                    petals = 0.008 * abs(math.cos(dx * 32.0))
                    h_z += 0.11 * p + petals
                # Standing Buddha body & draped sanghati folds
                elif 0.08 <= zb < 0.70:
                    t_body = (zb - 0.08) / 0.62
                    sw = 0.24 + 0.13 * math.sin(t_body * math.pi * 0.88)
                    if abs(dx) < sw:
                        prof = math.sqrt(max(0.0, 1.0 - (dx / sw) ** 2))
                        # Classic Bamiyan concentric U-shaped robe pleats hanging from shoulders
                        u_dist = math.hypot(dx * 1.35, (t_body - 0.86) * 0.75)
                        pleats = 0.012 * math.cos(u_dist * 58.0) * prof
                        # Raised forearms at waist/chest level
                        arms = 0.0
                        if 0.45 < t_body < 0.68 and 0.11 < abs(dx) < 0.25:
                            arms = 0.028 * math.sin((t_body - 0.45) / 0.23 * math.pi)
                        h_z += 0.145 * prof + pleats + arms
                # Neck, head, serene halo ring & ushnisha
                elif 0.70 <= zb < 0.96:
                    # Carved halo ring on back wall behind head
                    hr_dist = math.hypot(dx, (zb - 0.80) * 1.35)
                    if 0.20 < hr_dist < 0.25:
                        h_z += 0.025
                    head_w = 0.145 if zb < 0.87 else 0.085
                    r2 = (dx / head_w) ** 2 + ((zb - 0.79) / 0.12) ** 2
                    if r2 < 1.0:
                        h_z += 0.14 * math.sqrt(1.0 - r2)
            else:
                h_z = 0.02 + strata
                # Small cliffside monastic cave cells flanking the niche
                for cy_cave in (0.18, 0.38, 0.58, 0.76):
                    for cx_cave in (-0.86, 0.86):
                        if (dx - cx_cave) ** 2 / 0.006 + (zn - cy_cave) ** 2 / 0.004 < 1.0:
                            h_z = -0.09
            row.append(bm_b.verts.new((ux, vy, h_z)))
        grid.append(row)

    for iy in range(NY):
        for ix in range(NX):
            f = bm_b.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.smooth = True
    me_b = bpy.data.meshes.new("buddha_relief")
    bm_b.to_mesh(me_b)
    bm_b.free()
    me_b.materials.append(MAT_BASE_SAND)
    COLL.objects.link(bpy.data.objects.new("buddha_relief", me_b))

# 4. Farewell White Veined Marble Poem Tablets (-Y): poem_left (0.44..0.63), poem_right (0.65..0.84), v in [0.02, 0.69]
POEMS = [
    (0.44, 0.02, 0.63, 0.69, "خدا نگهدار ای مسافر دیار کهن", [
        "سفر بخیر مسافر دیار بامیان",
        "به یاد دار شکوه بلند کوه بابا",
        "زلال آبی بند امیر و دره سبز",
        "سکوت پر ز حکایت به سینه صخره ها",
        "دیار مهر و وفا مسکن دلیرمردان",
        "گذرگه کاروان های دانش و فرهنگ",
        "سلام ما برسان هر کجا که ره سپری",
        "ز شهر باستانی و مردمان صبور",
        "بهار بامیان همیشه در دل تو باد",
        "شکوفه های بادام و عطر کوهستان",
        "امید باز شدن سوی این دیار عزیز",
        "پناه حق به رهت باد در همه دوران",
        "خدا نگهدار و یار و یاور تان باد",
    ]),
    (0.65, 0.02, 0.84, 0.69, "به امید دیدار دوباره در بامیان", [
        "وداع نیک به مهمان شهر باستانی",
        "قدم به خیر نهادی به وادی تاریخ",
        "نشان صلصل و شمامه در دل کهسار",
        "گواه عظمت فرهنگ و هنر نیاکان",
        "ز شهر غلغله تا شهر سرخ ضحاک",
        "هزار قصه ز تاریخ جاودان دارد",
        "هوای پاک کهستان و چشمه سارانش",
        "صفای جان و دل هر مسافر خسته",
        "سفرتان بی خطر و راهتان روشن",
        "دعای مردم بامیان بدرقه راهت",
        "به تندرستی و شادی رسی به منزل خویش",
        "همیشه سبز بماند به یادها بامیان",
        "سفر بخیر و خدا نگهدار شما باد",
    ]),
]

for (u0, v0, u1, v1, header, verses) in POEMS:
    uc = (u0 + u1) * 0.5
    uw = (u1 - u0)
    add_rect_2d(u0, v0, u1, v1, 0.00, MAT_BASE_MARBLE)
    # Double carved marble frame border (placed at Z=+0.01..+0.02 in front of base; MAT_GROOVE_M carves negative height!)
    add_border_2d(u0 + 0.007, v0 + 0.012, u1 - 0.007, v1 - 0.012, 0.003, 0.003, 0.010, MAT_GROOVE_M)
    add_border_2d(u0 + 0.014, v0 + 0.020, u1 - 0.014, v1 - 0.020, 0.0018, 0.0018, 0.012, MAT_GROOVE_M)
    # Header title + decorative divider rule
    add_text_2d(shape_rtl(header), uc, v1 - 0.058, 0.016, FONT_PERSIAN, MAT_CARVED_INK, z=0.020, max_w=uw * 0.80)
    add_rect_2d(u0 + 0.025, v1 - 0.082, u1 - 0.025, v1 - 0.079, 0.015, MAT_GROOVE_M)
    for li, verse in enumerate(verses):
        vy = v1 - 0.115 - li * 0.041
        add_text_2d(shape_rtl(verse), uc, vy, 0.0135, FONT_PERSIAN, MAT_CARVED_INK, z=0.020, max_w=uw * 0.80)

# 5. 4 Turret Emblem Plaques (u in [0.86, 0.98])
for (u0, v0, u1, v1, label) in (
    (0.86, 0.52, 0.98, 0.69, "بامیان"),
    (0.86, 0.35, 0.98, 0.51, "شاروالی بامیان"),
    (0.86, 0.18, 0.98, 0.34, "بامیان باستانی"),
    (0.86, 0.02, 0.98, 0.17, "خدا نگهدار"),
):
    add_rect_2d(u0, v0, u1, v1, 0.00, MAT_BASE_MARBLE)
    add_border_2d(u0 + 0.006, v0 + 0.008, u1 - 0.006, v1 - 0.008, 0.0025, 0.003, 0.010, MAT_GROOVE_M)
    uc, vc = (u0 + u1) * 0.5, (v0 + v1) * 0.5
    add_emblem_crest(uc, vc + 0.018, (u1 - u0) * 0.62, (v1 - v0) * 0.56, z=0.020)
    add_text_2d(shape_rtl(label), uc, v0 + 0.026, 0.013, FONT_PERSIAN, MAT_CARVED_INK, z=0.020, max_w=(u1 - u0) * 0.78)

# Ensure extruded/recessed text & borders affect Z height too: set Z on all objects consistently
# Let's render TWO 4096x4096 orthographic passes:
#   1) Mask pass (RGB emissive: R=base_h, G=ink, B=sand_vs_marble)
#   2) Z-height pass via world-Z shader `(Position.Z + 0.20) / 0.40` so both Buddha 3D sculpt AND carved grooves/letters produce smooth float height!
RES_P = 4096
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = RES_P
scene.render.resolution_y = RES_P
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "16"

world = bpy.data.worlds.new("Black")
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.50, 0.0, 0.0, 1.0)
scene.world = world

cam_d = bpy.data.cameras.new("Ortho")
cam_d.type = "ORTHO"
cam_d.ortho_scale = 1.0
cam_o = bpy.data.objects.new("Ortho", cam_d)
cam_o.location = (0.5, 0.5, 2.0)
cam_o.rotation_euler = (0.0, 0.0, 0.0)
COLL.objects.link(cam_o)
scene.camera = cam_o

mask_png = os.path.join(SCRATCH, "plaque_mask.png")
scene.render.filepath = mask_png
bpy.ops.render.render(write_still=True)

# Switch all materials to world-Z height shader: h = clamp((Z + 0.20) / 0.40, 0, 1)
# Wait: for flat 2D text/grooves, convert their R channel offset (R - 0.50)*0.30 + Position.Z!
for m in list(bpy.data.materials):
    nt = m.node_tree
    em = next((n for n in nt.nodes if n.type == "EMISSION"), None)
    if not em:
        continue
    base_r = em.inputs["Color"].default_value[0]
    if m.name in ("BaseMarble",):
        # Flat reference plane -> height 0.50 regardless of Z=-0.50 background depth
        em.inputs["Color"].default_value = (0.50, 0.50, 0.50, 1.0)
        continue
    if m.name in ("CarvedInk", "CarvedSand", "GrooveM", "RaisedM", "EmblemDark"):
        # Explicit chiseled depth / raised relief height
        em.inputs["Color"].default_value = (base_r, base_r, base_r, 1.0)
        continue
    # For BaseSand (used on sculpted 3D Buddha relief mesh where Z is in [-0.14 .. +0.16], and flat -0.30/0.00 base):
    # Clamp Z >= -0.15 so flat -0.30 backing maps to 0.50? No: Z=-0.30 is covered everywhere except outside niche,
    # Wait: outside niche, buddha_relief covers [ub_lo..ub_hi, vb_lo..vb_hi] with Z=+0.02, and lower tablet has Z=0.00 -> 0.50!
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    clamp_min = nt.nodes.new("ShaderNodeMath")
    clamp_min.operation = "MAXIMUM"
    clamp_min.inputs[1].default_value = -0.15
    math_add = nt.nodes.new("ShaderNodeMath")
    math_add.operation = "ADD"
    math_add.inputs[1].default_value = 0.20
    math_div = nt.nodes.new("ShaderNodeMath")
    math_div.operation = "DIVIDE"
    math_div.inputs[1].default_value = 0.40
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], clamp_min.inputs[0])
    nt.links.new(clamp_min.outputs["Value"], math_add.inputs[0])
    nt.links.new(math_add.outputs["Value"], math_div.inputs[0])
    nt.links.new(math_div.outputs["Value"], em.inputs["Color"])

height_png = os.path.join(SCRATCH, "plaque_height.png")
scene.render.filepath = height_png
bpy.ops.render.render(write_still=True)

# Composite 4096x4096 Plaque BCR + NMO over real photo-scanned Marble & Sandstone!
print("Compositing 4K Plaque BCR & DirectX NMO over photo-scanned Marble & Sandstone...")
mask_img = load_image_rgba(mask_png)[..., :3]
h_img = load_image_rgba(height_png)[..., 0]

# Slight 1px anti-aliased bevel filter on heightmap so carved calligraphy has crisp chiseled 45-deg walls!
h_pad = np.pad(h_img, 1, mode="edge")
h_smooth = (
    h_pad[1:-1, 1:-1] * 0.40 +
    (h_pad[:-2, 1:-1] + h_pad[2:, 1:-1] + h_pad[1:-1, :-2] + h_pad[1:-1, 2:]) * 0.15
)

# Compute tangent-space DirectX normal from heightmap (top-to-bottom row 0 = top -> dy_down = row+1 - row-1)
hp = np.pad(h_smooth, 1, mode="edge")
dh_dx = (hp[1:-1, 2:] - hp[1:-1, :-2]) * 14.0
dh_dy_down = (hp[2:, 1:-1] - hp[:-2, 1:-1]) * 14.0
# OpenGL normal would be (-dh_dx, +dh_dy_up, 1) = (-dh_dx, -dh_dy_down, 1)
# DirectX normal G = 1 - G_gl -> vector is (-dh_dx, +dh_dy_down, 1) -> 0.5 + 0.5 * v!
inv_l = 1.0 / np.sqrt(dh_dx * dh_dx + dh_dy_down * dh_dy_down + 1.0)
rel_nor_dx = np.stack([0.5 - 0.5 * dh_dx * inv_l, 0.5 + 0.5 * dh_dy_down * inv_l], axis=-1)

# Compute multi-scale cavity Ambient Occlusion from heightmap!
ao_rel = np.ones_like(h_smooth)
for step in (2, 5, 12):
    hs = np.pad(h_smooth, step, mode="edge")
    nbr_mean = 0.25 * (
        hs[:-2 * step, step:-step] + hs[2 * step:, step:-step] +
        hs[step:-step, :-2 * step] + hs[step:-step, 2 * step:]
    )
    cavity = np.maximum(0.0, nbr_mean - h_smooth)
    ao_rel -= np.clip(cavity * 4.5, 0.0, 0.32)
ao_rel = np.clip(ao_rel, 0.32, 1.0)

# Load real 2048x2048 photo-scanned Marble & Plaster/Sandstone from Mosque_01/_Layers and tile 2x2 -> 4096x4096!
MOS_L = os.path.join(ADDON, "Prefabs", "Structures", "Mosque_01", "_Layers")
marb_bcr = np.tile(load_image_rgba(os.path.join(MOS_L, "MosqueLayer_Marble_BCR.tif")), (2, 2, 1))
marb_nmo = np.tile(load_image_rgba(os.path.join(MOS_L, "MosqueLayer_Marble_NMO.tif")), (2, 2, 1))
sand_bcr = np.tile(load_image_rgba(os.path.join(MOS_L, "MosqueV5Layer_Plaster_BCR.tif")), (2, 2, 1))
sand_nmo = np.tile(load_image_rgba(os.path.join(MOS_L, "MosqueV5Layer_Plaster_NMO.tif")), (2, 2, 1))

marb_lin = to_linear(marb_bcr[..., :3]) * np.array([0.96, 0.95, 0.94], np.float32)  # natural white veined marble
sand_lin = to_linear(sand_bcr[..., :3]) * np.array([0.82, 0.67, 0.50], np.float32)  # rich warm Bamiyan cliff sandstone

ink_mask = mask_img[..., 1][..., None]
sand_sel = np.clip((mask_img[..., 2] - 0.60) / 0.35, 0.0, 1.0)[..., None]
emblem_sel = np.clip(1.0 - np.abs(mask_img[..., 2] - 0.50) * 6.0, 0.0, 1.0)[..., None]

stone_lin = marb_lin * (1.0 - sand_sel) + sand_lin * sand_sel
stone_rough = marb_bcr[..., 3] * (1.0 - sand_sel[..., 0]) + np.clip(sand_bcr[..., 3] * 1.05, 0.72, 0.95) * sand_sel[..., 0]
stone_nor = marb_nmo[..., :2] * (1.0 - sand_sel) + sand_nmo[..., :2] * sand_sel
stone_ao = marb_nmo[..., 3] * (1.0 - sand_sel[..., 0]) + sand_nmo[..., 3] * sand_sel[..., 0]

# Rich sculptural alcove depth + cavity patina on carved sandstone Buddha niches
alcove_shade = (1.0 - sand_sel) + sand_sel * (np.clip(0.54 + 0.86 * h_smooth, 0.52, 1.12)[..., None] * (0.55 + 0.45 * ao_rel[..., None]))
stone_lin = stone_lin * alcove_shade

# Dark charcoal-slate carved calligraphy ink (linear ~0.024) + warm bronze-slate on sand tablets (linear ~0.045)
ink_col = np.array([0.022, 0.024, 0.028], np.float32) * (1.0 - sand_sel) + np.array([0.055, 0.036, 0.024], np.float32) * sand_sel
# Subtle heritage slate-teal tint on emblem crest
emblem_col = np.array([0.045, 0.095, 0.085], np.float32)
final_lin = stone_lin * (1.0 - ink_mask * 0.92) + ink_col * (ink_mask * 0.92)
final_lin = final_lin * (1.0 - emblem_sel * 0.65) + emblem_col * (emblem_sel * 0.65)

final_rough = np.clip(stone_rough * (1.0 - ink_mask[..., 0] * 0.5) + 0.84 * (ink_mask[..., 0] * 0.5), 0.34, 0.96)
final_nor = rnm_blend(stone_nor, rel_nor_dx)
final_ao = np.clip(stone_ao * ao_rel, 0.28, 1.0)

save_tiff(os.path.join(DEST, "FarewellGate_01_Plaques_BCR.tif"), np.dstack([to_srgb(final_lin), final_rough]))
save_tiff(os.path.join(DEST, "FarewellGate_01_Plaques_NMO.tif"),
          np.dstack([final_nor[..., 0], final_nor[..., 1], np.zeros_like(final_ao), final_ao]))

# Save a 2048x2048 PNG preview of the Plaque BCR so we can visually inspect typography & Buddha reliefs!
prev_img = bpy.data.images.new("PrevPlaque", 2048, 2048, alpha=False)
sub_srgb = to_srgb(final_lin)[::2, ::2][::-1]  # flip back bottom-to-top for bpy
rgba_flat = np.dstack([sub_srgb, np.ones((2048, 2048, 1), np.float32)]).ravel()
prev_img.pixels.foreach_set(rgba_flat)
prev_img.filepath_raw = os.path.join(PREVIEWS, "plaques_4k_preview.png")
prev_img.file_format = "PNG"
prev_img.save()
print("Saved preview", prev_img.filepath_raw)
