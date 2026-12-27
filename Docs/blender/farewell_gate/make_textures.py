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
OUT_TEX = os.environ.get("GATE_TEX_OUT") or DEST
if os.environ.get("GATE_TEX_OUT"):
    LAYERS_OUT = os.path.join(OUT_TEX, "_layers_unchanged")      # the layer textures do not change: keep them out of the prefab
    os.makedirs(OUT_TEX, exist_ok=True)
PREVIEWS = os.path.join(HERE, "previews")
os.makedirs(LAYERS_OUT, exist_ok=True)
os.makedirs(PREVIEWS, exist_ok=True)

sys.path.insert(0, HERE)
from tiff_io import load_image_rgba, save_tiff
from persian_shaper import shape_rtl
import plaque_layout as PL   # equal texel density atlas layout, shared with build_gate.py
from adler_relief import build_adler_height_and_masks, blur2d, _bilinear_resample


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
        ob.scale.y = ob.scale.x      # uniform: glyphs keep their proportions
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


# ---- metre based drawing helpers: every piece of the atlas has the same px/m in both directions (plaque_layout.py),
# so a circle drawn here is a circle on the model and text is not stretched.
UM = PL.UM


def P(key, x_m, y_m):
    return PL.to_uv(key, x_m, y_m)


def rect_m(key, x0, y0, x1, y1, z, mat):
    (ua, va), (ub, vb) = P(key, x0, y0), P(key, x1, y1)
    add_rect_2d(ua, va, ub, vb, z, mat)


def border_m(key, x0, y0, x1, y1, t, z, mat):
    (ua, va), (ub, vb) = P(key, x0, y0), P(key, x1, y1)
    add_border_2d(ua, va, ub, vb, t * UM, t * UM, z, mat)


def text_m(key, body, x_m, y_m, size_m, font, mat, z=0.02, max_w_m=None):
    u, v = P(key, x_m, y_m)
    return add_text_2d(body, u, v, size_m * UM, font, mat, z=z, max_w=(max_w_m * UM if max_w_m else None))


def crest_m(key, x_m, y_m, diameter_m, z=0.025):
    u, v = P(key, x_m, y_m)
    add_emblem_crest(u, v, diameter_m * UM, diameter_m * UM, z)      # w == h in a square atlas: a true circle


STRIP_H = PL.STRIP_H


def strip_frame(key, left_cap=False, right_cap=False):
    w, h = PL.PIECES[key]
    rect_m(key, 0.0, 0.040, w, 0.052, 0.010, MAT_GROOVE_M)
    rect_m(key, 0.0, h - 0.052, w, h - 0.040, 0.010, MAT_GROOVE_M)
    if left_cap:
        rect_m(key, 0.040, 0.040, 0.052, h - 0.040, 0.010, MAT_GROOVE_M)
    if right_cap:
        rect_m(key, w - 0.052, 0.040, w - 0.040, h - 0.040, 0.010, MAT_GROOVE_M)


# 1./2. Architraves: Welcome (+Y) and Farewell (-Y), each in three pieces: text | crest | text (left to right for the viewer)
for tag, latin, persian, latin_size, persian_size in (
    ("welcome", "Welcome to Bamiyan City", "به شهر باستانی بامیان خوش آمدید", 0.21, 0.22),
    ("farewell", "Good bye", "خدا نگهدار", 0.24, 0.24),
):
    kL, kC, kR = "arch_%s_L" % tag, "arch_%s_C" % tag, "arch_%s_R" % tag
    strip_frame(kL, left_cap=True)
    strip_frame(kC)
    strip_frame(kR, right_cap=True)
    text_m(kL, latin, PL.SIDE_W * 0.5, STRIP_H * 0.5, latin_size, FONT_SERIF, MAT_CARVED_INK, z=0.02, max_w_m=PL.SIDE_W * 0.86)
    crest_m(kC, PL.CREST_W * 0.5, STRIP_H * 0.5, 0.40)
    text_m(kR, shape_rtl(persian), PL.SIDE_W * 0.5, STRIP_H * 0.5, persian_size, FONT_PERSIAN, MAT_CARVED_INK, z=0.02,
           max_w_m=PL.SIDE_W * 0.86)

# 3. Welcome Monk-Eagle Relief Panels (+Y): buddha_left (0.02..0.21, 0.02..0.69), buddha_right (0.23..0.42, 0.02..0.69)
ADLER_SPECS = [
    (*PL.UV_RECTS["buddha_left"], "نگهبان دره بامیان - یادگار کهن", [
        "بامیان مهد تمدن و فرهنگ کهن",
        "گذرگاه تاریخی جاده ابریشم",
        "نگهبان صخره‌ها و دره بامیان",
        "نگین درخشان کوهپایه‌های بابا",
        "میراث جاودان تاریخ بشریت",
    ], "ADLER GUARDIAN NICHE - BAMIYAN"),
    (*PL.UV_RECTS["buddha_right"], "دروازه باستانی بامیان", [
        "خوش آمدید به شهر باستانی بامیان",
        "دیار بند امیر و شهر غلغله",
        "سرزمین مهمان‌نوازی و همدلی",
        "یادگار هزاران سال هنر و معرفت",
        "سفر خوش در دره سبز بامیان",
    ], "ADLER GUARDIAN NICHE - BAMIYAN"),
]

V_NICHE_BOT_FRAC = (3.56 - 2.45) / (5.80 - 2.45)  # matches build_gate.py lower tablet / upper relief split

PANEL_W, PANEL_H = PL.PANEL_W, PL.PANEL_H
for key, (u0, v0, u1, v1, title_fa, lines_fa, sub_en) in zip(("buddha_left", "buddha_right"), ADLER_SPECS):
    # Warm Bamiyan sandstone base over entire panel (upper relief heightfield stamped at 4K float32 after render!)
    rect_m(key, 0.0, 0.0, PANEL_W, PANEL_H, 0.00, MAT_BASE_SAND)
    # Lower inscription tablet: 0.05 m .. 0.98 m from the bottom of the panel (the relief niche starts at 1.11 m)
    border_m(key, 0.05, 0.05, PANEL_W - 0.05, 0.98, 0.017, 0.012, MAT_CARVED_SAND)
    text_m(key, shape_rtl(title_fa), PANEL_W * 0.5, 0.84, 0.075, FONT_PERSIAN, MAT_CARVED_SAND, z=0.02, max_w_m=PANEL_W * 0.84)
    for li, line in enumerate(lines_fa):
        text_m(key, shape_rtl(line), PANEL_W * 0.5, 0.68 - li * 0.105, 0.061, FONT_PERSIAN, MAT_CARVED_SAND, z=0.02,
               max_w_m=PANEL_W * 0.84)
    text_m(key, sub_en, PANEL_W * 0.5, 0.13, 0.041, FONT_SERIF, MAT_CARVED_SAND, z=0.02, max_w_m=PANEL_W * 0.84)

# 4. Farewell White Veined Marble Poem Tablets (-Y): poem_left (0.44..0.63), poem_right (0.65..0.84), v in [0.02, 0.69]
POEMS = [
    (*PL.UV_RECTS["poem_left"], "خدا نگهدار ای مسافر دیار کهن", [
        "سفر بخیر مسافر دیار بامیان",
        "به یاد دار شکوه بلند کوه بابا",
        "زلال آبی بند امیر و دره سبز",
        "سکوت پر ز حکایت به سینه صخره‌ها",
        "دیار مهر و وفا مسکن دلیرمردان",
        "گذرگه کاروان‌های دانش و فرهنگ",
        "سلام ما برسان هر کجا که ره سپری",
        "ز شهر باستانی و مردمان صبور",
        "بهار بامیان همیشه در دل تو باد",
        "شکوفه‌های بادام و عطر کوهستان",
        "امید بازگشتن سوی این دیار عزیز",
        "پناه حق به رهت باد در همه دوران",
        "خدا نگهدار و یار و یاورتان باد",
    ]),
    (*PL.UV_RECTS["poem_right"], "به امید دیدار دوباره در بامیان", [
        "وداع نیک به مهمان شهر باستانی",
        "قدم به خیر نهادی به وادی تاریخ",
        "نشان صلصل و شهمامه در دل کهسار",
        "گواه عظمت فرهنگ و هنر نیاکان",
        "ز شهر غلغله تا شهر سرخ ضحاک",
        "هزار قصه ز تاریخ جاودان دارد",
        "هوای پاک کوهستان و چشمه‌سارانش",
        "صفای جان و دل هر مسافر خسته",
        "سفرتان بی‌خطر و راهتان روشن",
        "دعای مردم بامیان بدرقه راهت",
        "به تندرستی و شادی رسی به منزل خویش",
        "همیشه سبز بماند به یادها بامیان",
        "سفر بخیر و خدا نگهدار شما باد",
    ]),
]

for key, (u0, v0, u1, v1, header, verses) in zip(("poem_left", "poem_right"), POEMS):
    rect_m(key, 0.0, 0.0, PANEL_W, PANEL_H, 0.00, MAT_BASE_MARBLE)
    # Double carved marble frame border (placed at Z=+0.01..+0.02 in front of base; MAT_GROOVE_M carves negative height!)
    border_m(key, 0.055, 0.055, PANEL_W - 0.055, PANEL_H - 0.055, 0.020, 0.010, MAT_GROOVE_M)
    border_m(key, 0.110, 0.100, PANEL_W - 0.110, PANEL_H - 0.100, 0.013, 0.012, MAT_GROOVE_M)
    # Header title + decorative divider rule
    text_m(key, shape_rtl(header), PANEL_W * 0.5, PANEL_H - 0.29, 0.080, FONT_PERSIAN, MAT_CARVED_INK, z=0.020, max_w_m=PANEL_W * 0.80)
    rect_m(key, 0.18, PANEL_H - 0.43, PANEL_W - 0.18, PANEL_H - 0.41, 0.015, MAT_GROOVE_M)
    for li, verse in enumerate(verses):
        text_m(key, shape_rtl(verse), PANEL_W * 0.5, PANEL_H - 0.575 - li * 0.205, 0.0675, FONT_PERSIAN, MAT_CARVED_INK, z=0.020,
               max_w_m=PANEL_W * 0.80)

# 5. 4 Turret Emblem Plaques
TW, TH = PL.TURRET_W, PL.TURRET_H
for key, label in (("turret_wl", "بامیان"), ("turret_wr", "شاروالی بامیان"), ("turret_fl", "بامیان باستانی"), ("turret_fr", "خدا نگهدار")):
    rect_m(key, 0.0, 0.0, TW, TH, 0.00, MAT_BASE_MARBLE)
    border_m(key, 0.04, 0.04, TW - 0.04, TH - 0.04, 0.017, 0.010, MAT_GROOVE_M)
    crest_m(key, TW * 0.5, TH * 0.5 + 0.10, 0.42, z=0.020)
    text_m(key, shape_rtl(label), TW * 0.5, 0.13, 0.065, FONT_PERSIAN, MAT_CARVED_INK, z=0.020, max_w_m=TW * 0.78)

# Ensure extruded/recessed text & borders affect Z height too: set Z on all objects consistently
# Let's render TWO 4096x4096 orthographic passes:
#   1) Mask pass (RGB emissive: R=base_h, G=ink, B=sand_vs_marble)
#   2) Z-height pass via world-Z shader `(Position.Z + 0.20) / 0.40` so both Buddha 3D sculpt AND carved grooves/letters produce smooth float height!
RES_P = PL.ATLAS_PX          # 8192
S_RES = RES_P / 4096.0       # pixel-based radii below were tuned at 4096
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

# Composite 4096x4096 Plaque BCR + NMO over photo-scanned Marble & Sandstone!
print("Compositing 4K Plaque BCR & DirectX NMO over photo-scanned Marble & Sandstone...")
mask_img = load_image_rgba(mask_png)[..., :3]
h_img = load_image_rgba(height_png)[..., 0]

# Slight 1px anti-aliased bevel filter on heightmap so carved calligraphy has crisp chiseled 45-deg walls!
h_pad = np.pad(h_img, 1, mode="edge")
h_smooth = (
    h_pad[1:-1, 1:-1] * 0.40 +
    (h_pad[:-2, 1:-1] + h_pad[2:, 1:-1] + h_pad[1:-1, :-2] + h_pad[1:-1, 2:]) * 0.15
)

# Stamp 32-bit float Winged Facepalming Monk-Eagle relief heightfield directly onto both Welcome niches!
adler_cove = np.zeros((RES_P, RES_P), dtype=np.float32)
h_nor = h_smooth.copy()          # what the normals are made of
adler_stamps = []
for (u0, v0, u1, v1, _, _, _) in ADLER_SPECS:
    v_sub0 = v0 + (v1 - v0) * V_NICHE_BOT_FRAC
    px0, px1 = int(round(u0 * RES_P)), int(round(u1 * RES_P))
    py0, py1 = int(round((1.0 - v1) * RES_P)), int(round((1.0 - v_sub0) * RES_P))
    h_adler, h_adler_mesh, stele_m, cove_m = build_adler_height_and_masks(px1 - px0, py1 - py0)
    adler_stamps.append((py0, py1, px0, px1, h_adler - h_adler_mesh, stele_m))
    h_smooth[py0:py1, px0:px1] = np.clip(0.50 + h_adler * 2.4, 0.05, 0.95)
    adler_cove[py0:py1, px0:px1] = cove_m

# relief normals: only what the mesh does not show, at its true slope (a step of 1 px is 1/DENSITY m; the factor 24 below counts two px),
# plus broken stone from the scanned rock, or the picture's 4 mm pixels look soft at arm's length
_rk = load_image_rgba(os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers", "CliffLayer_RockPorous_BCR.tif"))[..., :3].mean(-1)
_rk = _rk - blur2d(_rk, 24)
for (py0, py1, px0, px1, rest, stele_m) in adler_stamps:
    ys, xs = np.arange(py1 - py0) % _rk.shape[0], (np.arange(px1 - px0) + px0) % _rk.shape[1]
    chip = blur2d(_rk[ys[:, None], xs[None, :]], 1) * 0.0045 * (0.35 + 0.65 * stele_m)
    h_nor[py0:py1, px0:px1] = 0.5 + (rest + chip) * PL.DENSITY / 48.0

# Compute tangent-space DirectX normal from heightmap (top-to-bottom row 0 = top -> dy_down = row+1 - row-1)
hp = np.pad(h_nor, 1, mode="edge")
dh_dx = (hp[1:-1, 2:] - hp[1:-1, :-2]) * 24.0
dh_dy_down = (hp[2:, 1:-1] - hp[:-2, 1:-1]) * 24.0
inv_l = 1.0 / np.sqrt(dh_dx * dh_dx + dh_dy_down * dh_dy_down + 1.0)
rel_nor_dx = np.stack([0.5 - 0.5 * dh_dx * inv_l, 0.5 + 0.5 * dh_dy_down * inv_l], axis=-1)

# Compute multi-scale horizon/cavity Ambient Occlusion from heightmap (captures deep Adler alcove & folds!)
ao_rel = np.ones_like(h_smooth)
for step, weight in tuple((max(1, int(round(st * S_RES))), wt) for st, wt in ((1, 6.5), (3, 5.5), (8, 4.5), (20, 3.5), (44, 2.6))):
    hs = np.pad(h_smooth, step, mode="edge")
    nbr_mean = 0.25 * (
        hs[:-2 * step, step:-step] + hs[2 * step:, step:-step] +
        hs[step:-step, :-2 * step] + hs[step:-step, 2 * step:]
    )
    cavity = np.maximum(0.0, nbr_mean - h_smooth)
    ao_rel -= np.clip(cavity * weight, 0.0, 0.30)
ao_rel = np.clip(ao_rel, 0.22, 1.0)

# Load real 2048x2048 photo-scanned Marble & Plaster/Sandstone + Cliff Porous Rock, tiled 3x3 for >1800 px/m micro-grain!
MOS_L = os.path.join(ADDON, "Prefabs", "Structures", "Mosque_01", "_Layers")
CLF_L = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers")
marb_bcr = np.tile(load_image_rgba(os.path.join(MOS_L, "MosqueLayer_Marble_BCR.tif")), (RES_P // 2048, RES_P // 2048, 1))
marb_nmo = np.tile(load_image_rgba(os.path.join(MOS_L, "MosqueV5Layer_Joint_NMO.tif")), (RES_P // 2048, RES_P // 2048, 1))

TILE_PX = int(round(1366 * S_RES))            # same physical tile size as before (1366 px at 4096), more pixels per tile
pl_bcr = _bilinear_resample(load_image_rgba(os.path.join(MOS_L, "MosqueV5Layer_Plaster_BCR.tif")), TILE_PX, TILE_PX)
pl_nmo = _bilinear_resample(load_image_rgba(os.path.join(MOS_L, "MosqueV5Layer_Plaster_NMO.tif")), TILE_PX, TILE_PX)
rk_bcr = _bilinear_resample(load_image_rgba(os.path.join(CLF_L, "CliffLayer_RockPorous_BCR.tif")), TILE_PX, TILE_PX)
rk_nmo = _bilinear_resample(load_image_rgba(os.path.join(CLF_L, "CliffLayer_RockPorous_NMO.tif")), TILE_PX, TILE_PX)
sand_bcr = np.tile(0.75 * pl_bcr + 0.25 * rk_bcr, (3, 3, 1))[:RES_P, :RES_P]
sand_nmo = np.tile(0.75 * pl_nmo + 0.25 * rk_nmo, (3, 3, 1))[:RES_P, :RES_P]

marb_lin = to_linear(marb_bcr[..., :3]) * np.array([0.96, 0.95, 0.94], np.float32)  # natural white veined marble
sand_lin = to_linear(sand_bcr[..., :3]) * np.array([0.84, 0.69, 0.52], np.float32)  # warm Bamiyan cliff sandstone

ink_mask = mask_img[..., 1][..., None]
sand_sel = np.clip((mask_img[..., 2] - 0.60) / 0.35, 0.0, 1.0)[..., None]
emblem_sel = np.clip(1.0 - np.abs(mask_img[..., 2] - 0.50) * 6.0, 0.0, 1.0)[..., None]

stone_lin = marb_lin * (1.0 - sand_sel) + sand_lin * sand_sel
stone_rough = marb_bcr[..., 3] * (1.0 - sand_sel[..., 0]) + np.clip(sand_bcr[..., 3] * 1.05, 0.72, 0.95) * sand_sel[..., 0]
stone_nor = marb_nmo[..., :2] * (1.0 - sand_sel) + sand_nmo[..., :2] * sand_sel
stone_ao = marb_nmo[..., 3] * (1.0 - sand_sel[..., 0]) + sand_nmo[..., 3] * sand_sel[..., 0]

# Rich sculptural alcove depth + cavity patina on carved sandstone Winged Adler niches
alcove_shade = (1.0 - sand_sel) + sand_sel * (
    np.clip(0.52 + 0.94 * h_smooth, 0.44, 1.14)[..., None] * (0.38 + 0.62 * ao_rel[..., None])
)
# Deep back-wall patina inside Adler cove
cove_warm = 1.0 - 0.34 * adler_cove[..., None] * np.clip((0.50 - h_smooth) / 0.22, 0.0, 1.0)[..., None]
stone_lin = stone_lin * alcove_shade * cove_warm

# Dark charcoal-slate carved calligraphy ink + warm bronze-slate on sand tablets
ink_col = np.array([0.022, 0.024, 0.028], np.float32) * (1.0 - sand_sel) + np.array([0.055, 0.036, 0.024], np.float32) * sand_sel
emblem_col = np.array([0.045, 0.095, 0.085], np.float32)
final_lin = stone_lin * (1.0 - ink_mask * 0.92) + ink_col * (ink_mask * 0.92)
final_lin = final_lin * (1.0 - emblem_sel * 0.65) + emblem_col * (emblem_sel * 0.65)

# Realistic plaque rain-drip streaks from top border & dust accumulation in lower corners!
# Derive organic vertical streaks purely from photo-scanned rock luminance blurred vertically (no synthetic Wave!)
from adler_relief import _box_blur_1d
streak_src = np.clip((sand_bcr[..., :3].mean(-1) - 0.35) / 0.40, 0.0, 1.0)
streak_col = _box_blur_1d(_box_blur_1d(streak_src, int(round(90 * S_RES)), axis=0), int(round(90 * S_RES)), axis=0)
streak_col = _box_blur_1d(streak_col, max(1, int(round(3 * S_RES))), axis=1)
streak_pat = np.clip((streak_col - float(np.percentile(streak_col, 38))) * 4.5, 0.0, 1.0)

plaque_drip = np.zeros((RES_P, RES_P), dtype=np.float32)
PLAQUE_BOXES = list(PL.UV_RECTS.values())    # every piece of the layout
for (u0, v0, u1, v1) in PLAQUE_BOXES:
    px0, px1 = int(round(u0 * RES_P)), int(round(u1 * RES_P))
    py0, py1 = int(round((1.0 - v1) * RES_P)), int(round((1.0 - v0) * RES_P))
    ph, pw = py1 - py0, px1 - px0
    v_down = np.linspace(0.0, 1.0, ph, dtype=np.float32)[:, None]
    u_edge = np.abs(np.linspace(-1.0, 1.0, pw, dtype=np.float32))[None, :]
    top_drip = np.exp(-v_down / 0.22) * (0.45 + 0.55 * (u_edge ** 2))
    bot_dust = np.clip((v_down - 0.82) / 0.18, 0.0, 1.0) * (0.35 + 0.65 * (u_edge ** 2)) * 0.45
    plaque_drip[py0:py1, px0:px1] = np.clip(top_drip * streak_pat[py0:py1, px0:px1] + bot_dust, 0.0, 1.0)

final_lin = final_lin * (1.0 - 0.22 * plaque_drip[..., None]) + np.array([0.070, 0.054, 0.038], np.float32) * (0.14 * plaque_drip[..., None])
final_rough = np.clip(stone_rough * (1.0 - ink_mask[..., 0] * 0.5) + 0.84 * (ink_mask[..., 0] * 0.5), 0.34, 0.96)
final_rough = np.clip(final_rough + 0.16 * plaque_drip, 0.34, 0.96)
final_nor = rnm_blend(stone_nor, rel_nor_dx)
final_ao = np.clip(stone_ao * ao_rel, 0.26, 1.0)

save_tiff(os.path.join(OUT_TEX, "FarewellGate_01_Plaques_BCR.tif"), np.dstack([to_srgb(final_lin), final_rough]))
save_tiff(os.path.join(OUT_TEX, "FarewellGate_01_Plaques_NMO.tif"),
          np.dstack([final_nor[..., 0], final_nor[..., 1], np.zeros_like(final_ao), final_ao]))

# Save a 2048x2048 PNG preview of the Plaque BCR so we can visually inspect typography & Buddha reliefs!
prev_img = bpy.data.images.new("PrevPlaque", 2048, 2048, alpha=False)
sub_srgb = to_srgb(final_lin)[::int(RES_P // 2048), ::int(RES_P // 2048)][::-1]  # flip back bottom-to-top for bpy
rgba_flat = np.dstack([sub_srgb, np.ones((2048, 2048, 1), np.float32)]).ravel()
prev_img.pixels.foreach_set(rgba_flat)
prev_img.filepath_raw = os.path.join(PREVIEWS, "plaques_4k_preview.png")
prev_img.file_format = "PNG"
prev_img.save()
print("Saved preview", prev_img.filepath_raw)
