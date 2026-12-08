"""Procedural 3D drip-sandstone cliff generator for 4 distinct silhouettes:
  1. Cliff_Sandstone_OverhangArch
  2. Cliff_Sandstone_HoodooTowers
  3. Cliff_Sandstone_SteppedCanyonWall
  4. Cliff_Sandstone_SlottedFin

Run headless in Blender 4.5:
  blender.exe --factory-startup -b --python Docs/blender/cliffs/build_sandstone_cliffs.py
"""
import os, sys, math, re, hashlib, time
import numpy as np
import bpy, bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
W2_DIR = os.path.join(ADDON, "Docs", "blender", "caves", "wave2")
sys.path.insert(0, W2_DIR)
import W2_helpers as WH

CLIFFS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs")
LAYERS_DIR = os.path.join(CLIFFS_DIR, "_Layers")
CONFIGS = ("PC", "XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS", "Xbox")


def guid(key):
    return hashlib.md5(("SP_CLIFF_SS_" + key).encode()).hexdigest()[:16].upper()


def layer_res(filename):
    meta = os.path.join(LAYERS_DIR, filename + ".meta")
    t = open(meta, encoding="utf-8").read()
    return re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', t).group(1)


def meta_text(guid_, path, cls):
    lines = ["MetaFileClass {", ' Name "{%s}%s"' % (guid_, path), " Configurations {"]
    for c in CONFIGS:
        lines.append("  %s %s {" % (cls, c if c == "PC" else c + " : PC"))
        lines.append("  }")
    lines += [" }", "}", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------------
# SDF primitives (negative = inside rock, positive = air)

def smin(a, b, k=0.8):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k=0.8):
    return -smin(-a, -b, k)


def sd_ellipsoid(X, Y, Z, cx, cy, cz, rx, ry, rz):
    nx = (X - cx) / rx
    ny = (Y - cy) / ry
    nz = (Z - cz) / rz
    r = np.sqrt(nx * nx + ny * ny + nz * nz)
    return (r - 1.0) * min(rx, ry, rz)


def sd_box(X, Y, Z, cx, cy, cz, hx, hy, hz):
    dx = np.abs(X - cx) - hx
    dy = np.abs(Y - cy) - hy
    dz = np.abs(Z - cz) - hz
    return np.sqrt(np.maximum(dx, 0.0) ** 2 + np.maximum(dy, 0.0) ** 2 + np.maximum(dz, 0.0) ** 2) + np.minimum(np.maximum(dx, np.maximum(dy, dz)), 0.0)


def sd_taper_col(X, Y, Z, cx, cy, z0, z1, r_fn):
    """Vertical column from z0 to z1 with height-varying radius r_fn(t) where t in [0,1]."""
    t = np.clip((Z - z0) / max(z1 - z0, 1e-4), 0.0, 1.0)
    rr = r_fn(t)
    dr = np.hypot(X - cx, Y - cy) - rr
    dz = np.maximum(z0 - Z, Z - z1)
    return np.maximum(dr, dz)


def sandstone_detail(X, Y, Z, seed_off=0.0):
    """Layered horizontal sandstone strata + vertical drip/erosion flutes + macro rock noise."""
    macro = WH.fbm(X * 0.14 + seed_off, Y * 0.14 - seed_off, Z * 0.16, octaves=3) * 0.85
    # Horizontal sedimentary bedding ledges
    strata = (0.32 * np.sin(Z * 2.1 + macro * 1.4)
              + 0.16 * np.sin(Z * 5.3 + WH.perlin(X * 0.25, Y * 0.25, Z * 0.4) * 2.0))
    # Vertical water-drip / wind-flute gullies
    flutes = WH.fbm(X * 0.55 + seed_off * 2.0, Y * 0.55, Z * 0.08, octaves=2) * 0.42
    fine = WH.perlin(X * 0.9, Y * 0.9, Z * 1.1) * 0.16
    return macro + strata + flutes + fine


# ---------------------------------------------------------------------------------------------------------------------
# 4 Distinct Cliff Shapes

def sdf_overhang_arch(X, Y, Z):
    # Main plateau slab + right buttress + left overhanging wing
    left_wing = sd_box(X, Y, Z, -5.5, 0.2, 8.2, 6.2, 4.2, 2.8)
    right_pillar = sd_box(X, Y, Z, 6.8, -0.3, 4.8, 3.8, 4.6, 6.5)
    left_pillar = sd_box(X, Y, Z, -7.8, 0.6, 3.2, 2.8, 3.8, 5.2)
    bridge = sd_box(X, Y, Z, 0.5, 0.0, 8.6, 7.6, 3.8, 2.6)
    base_skirt = sd_ellipsoid(X, Y, Z, 0.0, 0.0, -0.6, 13.5, 7.5, 2.4)

    body = smin(left_wing, bridge, 1.4)
    body = smin(body, right_pillar, 1.5)
    body = smin(body, left_pillar, 1.4)
    body = smin(body, base_skirt, 1.2)

    # Carve deep undercut under the left overhang + the natural rock arch opening
    arch_hole = sd_ellipsoid(X, Y, Z, -0.6, 0.0, 1.4, 4.2, 8.0, 4.3)
    undercut = sd_ellipsoid(X, Y, Z, -5.4, -2.4, 1.4, 3.5, 3.6, 3.4)
    body = smax(body, -arch_hole, 0.9)
    body = smax(body, -undercut, 1.0)

    # Talus boulders around pillar bases
    for bx, by, bz, br in [(-8.5, -2.5, 0.4, 1.5), (-6.2, 2.6, 0.2, 1.3), (4.6, -3.2, 0.5, 1.8), (8.2, 2.4, 0.3, 1.6)]:
        body = smin(body, sd_ellipsoid(X, Y, Z, bx, by, bz, br * 1.2, br, br * 0.8), 0.35)

    body = body + sandstone_detail(X, Y, Z, 1.7) * 0.72
    # Solid flat bottom at z = -1.5
    return smax(body, -1.5 - Z, 0.4)


def sdf_hoodoo_towers(X, Y, Z):
    # Broad asymmetrical talus mound base
    mound = sd_ellipsoid(X, Y, Z, 0.0, 0.0, -0.4, 10.5, 8.2, 3.2)
    mound = smin(mound, sd_ellipsoid(X, Y, Z, -3.5, 1.2, 0.2, 6.0, 5.2, 2.6), 1.4)

    # 5 asymmetric wind-carved hoodoo spires with pinched necks and wider mushroom caps
    spires = [
        (-4.8, -0.8, 0.5, 12.6, 1.85, 0.72, 1.45),
        (-1.2, 1.6,  0.8, 13.8, 2.10, 0.82, 1.65),
        (2.4,  -1.4, 0.4, 9.6,  1.60, 0.62, 1.25),
        (5.5,  0.9,  0.3, 11.4, 1.90, 0.74, 1.50),
        (-0.5, -3.4, 0.2, 7.8,  1.45, 0.58, 1.15),
    ]
    body = mound
    for cx, cy, z0, z1, r_base, r_neck, r_cap in spires:
        def r_fn(t, rb=r_base, rn=r_neck, rc=r_cap):
            # Flared base -> pinched stratified neck (t~0.68) -> mushroom cap (t~0.88) -> beveled top
            base = rb * np.exp(-3.2 * t)
            shaft = rn * (1.0 + 0.14 * np.sin(t * 14.0))
            cap = (rc - rn) * np.exp(-((t - 0.88) / 0.10) ** 2)
            top_bevel = np.where(t > 0.94, (1.0 - (t - 0.94) / 0.06) * 0.55 + 0.45, 1.0)
            return (base + shaft + cap) * top_bevel

        col = sd_taper_col(X, Y, Z, cx, cy, z0, z1, r_fn)
        body = smin(body, col, 0.9)

    body = body + sandstone_detail(X, Y, Z, 11.3) * 0.48
    return smax(body, -1.5 - Z, 0.4)


def sdf_stepped_canyon_wall(X, Y, Z):
    # 3 stepped asymmetric escarpment tiers receding in +Y as Z rises
    tier1 = sd_box(X, Y, Z, 0.0, -1.2, 1.5, 13.2, 5.5, 3.0)
    tier2 = sd_box(X, Y, Z, -1.0, 0.8, 5.2, 11.4, 4.4, 2.6)
    tier3 = sd_box(X, Y, Z, 0.8, 2.4, 9.0, 9.2, 3.4, 2.8)
    buttress_l = sd_box(X, Y, Z, -9.5, -0.5, 4.5, 3.4, 4.8, 5.5)
    buttress_r = sd_box(X, Y, Z, 8.8, 0.4, 5.0, 3.8, 4.5, 6.0)

    body = smin(tier1, tier2, 1.1)
    body = smin(body, tier3, 1.1)
    body = smin(body, buttress_l, 1.3)
    body = smin(body, buttress_r, 1.3)

    # Carve 3 vertical erosion gullies into the front (-Y) face
    for gx, gw in [(-5.2, 1.4), (0.6, 1.7), (5.8, 1.3)]:
        gully = sd_ellipsoid(X, Y, Z, gx, -4.6, 6.0, gw, 2.8, 7.5)
        body = smax(body, -gully, 0.8)

    # Tumbled angular talus blocks at the foot
    for bx, by, bz, br in [(-7.2, -5.8, 0.5, 1.7), (-2.0, -6.2, 0.3, 1.5), (3.4, -5.9, 0.6, 2.0), (7.6, -5.1, 0.4, 1.6)]:
        body = smin(body, sd_box(X, Y, Z, bx, by, bz, br, br * 0.8, br * 0.7), 0.25)

    body = body + sandstone_detail(X, Y, Z, 23.1) * 0.68
    return smax(body, -1.5 - Z, 0.4)


def sdf_slotted_fin(X, Y, Z):
    # Tall asymmetric knife-edged sandstone fin split by a narrow vertical cleft
    left_slab = sd_box(X, Y, Z, -3.2, 0.2, 6.2, 2.6, 3.8, 7.8)
    right_slab = sd_box(X, Y, Z, 3.0, -0.3, 5.2, 2.4, 3.5, 6.8)
    side_spur = sd_box(X, Y, Z, 5.8, 0.5, 2.4, 1.6, 2.6, 4.0)
    base = sd_ellipsoid(X, Y, Z, 0.0, 0.0, -0.5, 8.5, 5.8, 2.2)

    body = smin(left_slab, base, 1.0)
    body = smin(body, right_slab, 1.0)
    body = smin(body, side_spur, 0.8)

    # Taper the top ridge asymmetrically
    tilt_cut = (Z - (12.8 - 0.28 * X - 0.15 * Y))
    body = smax(body, tilt_cut, 0.7)

    # Carve the narrow central vertical fissure/cleft (~1.4 m wide)
    cleft = sd_box(X + 0.12 * Z - 0.6, Y, Z, 0.0, 0.0, 7.2, 0.82, 6.0, 7.4)
    body = smax(body, -cleft, 0.45)

    # 2 wedged chockstone boulders jammed inside the cleft
    body = smin(body, sd_ellipsoid(X, Y, Z, -0.1, 0.1, 8.6, 1.35, 1.25, 1.05), 0.25)
    body = smin(body, sd_ellipsoid(X, Y, Z, 0.2, -0.6, 3.8, 1.15, 1.10, 0.90), 0.25)

    body = body + sandstone_detail(X, Y, Z, 37.9) * 0.58
    return smax(body, -1.5 - Z, 0.4)


CLIFFS = [
    ("Cliff_Sandstone_OverhangArch", sdf_overhang_arch, (-14, -9, -2.0), (14, 9, 12.5), 0.22, 45000, 7000),
    ("Cliff_Sandstone_HoodooTowers", sdf_hoodoo_towers, (-12, -10, -2.0), (12, 10, 15.2), 0.20, 44000, 7000),
    ("Cliff_Sandstone_SteppedCanyonWall", sdf_stepped_canyon_wall, (-15, -9, -2.0), (15, 9, 13.5), 0.22, 48000, 7500),
    ("Cliff_Sandstone_SlottedFin", sdf_slotted_fin, (-10, -8, -2.0), (10, 8, 15.0), 0.18, 42000, 6500),
]


# ---------------------------------------------------------------------------------------------------------------------
# Mesh processing, UVMap, UVMask + numpy mask bake, FBX + .emat + .et generation

def keep_largest_component(bm):
    """Remove any detached floating mesh islands, keeping only the largest connected component."""
    seen = set()
    comps = []
    for f in bm.faces:
        if f in seen:
            continue
        stack = [f]
        comp = []
        seen.add(f)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        comps.append(comp)
    if len(comps) <= 1:
        return
    comps.sort(key=len, reverse=True)
    drop_faces = [f for comp in comps[1:] for f in comp]
    bmesh.ops.delete(bm, geom=drop_faces, context="FACES")
    orphan_verts = [v for v in bm.verts if not v.link_faces]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for item in list(col):
            col.remove(item)


def decimate_obj(ob, target_tris):
    cur = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if cur <= target_tris:
        return
    m = ob.modifiers.new("dec", "DECIMATE")
    m.ratio = target_tris / max(cur, 1)
    m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me2
    bpy.data.meshes.remove(old)


def assign_world_box_uv(me, scale=0.10):
    """Box-projected world UVs (UVMap) so MatPBRMulti tiled textures align across all faces."""
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    uvd = uv.data
    verts = me.vertices
    for poly in me.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = verts[me.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uvd[li].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                uvd[li].uv = (co.y * scale, co.z * scale)
            else:
                uvd[li].uv = (co.x * scale, co.z * scale)


def bake_mask_from_geometry(me, z_min, z_max, out_tif, res=2048):
    """Rasterizes per-vertex geological layer weights directly onto UVMask (zero overlaps, crisp 2048px TIFF):
      R = SandCream (ledges / gentle slopes)
      G = ScreeCream (crevices / undercuts / vertical drip channels / lower talus)
      B = SandstonePaleCream (weathered upper caps & ridges)
    """
    n_v = len(me.vertices)
    co = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n_v, 3)

    nm = np.empty(n_v * 3, dtype=np.float32)
    me.vertices.foreach_get("normal", nm)
    nm = nm.reshape(n_v, 3)

    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    nz = nm[:, 2]
    zt = np.clip((z - z_min) / max(z_max - z_min, 1e-4), 0.0, 1.0)

    # Vertical drip streaks + crevice noise
    drip = np.clip(0.5 + 0.5 * WH.fbm(x * 0.48, y * 0.48, z * 0.06, octaves=2), 0.0, 1.0)
    undercut = np.clip((-nz - 0.10) / 0.45, 0.0, 1.0)
    low_talus = np.clip(1.0 - (z - 0.2) / 2.2, 0.0, 1.0)

    w_sand = np.clip((nz - 0.48) / 0.35, 0.0, 1.0) * (1.0 - 0.5 * zt)
    w_scree = np.clip(np.maximum(low_talus * 0.85, np.maximum(undercut * 0.9, (drip - 0.52) / 0.32)), 0.0, 1.0)
    w_pale = np.clip((zt - 0.52) / 0.35, 0.0, 1.0) * np.clip((nz + 0.15) / 0.6, 0.0, 1.0)

    v_rgb = np.stack([w_sand, w_scree, w_pale], axis=1)

    uvd = me.uv_layers["UVMask"].data
    img = np.zeros((res, res, 3), dtype=np.float32)
    cnt = np.zeros((res, res), dtype=np.float32)

    for poly in me.polygons:
        lis = poly.loop_indices
        if len(lis) != 3:
            continue
        vis = [me.loops[li].vertex_index for li in lis]
        pts = np.array([[uvd[li].uv[0] * res, uvd[li].uv[1] * res] for li in lis], dtype=np.float32)
        cols = v_rgb[vis]
        x0 = max(0, int(math.floor(pts[:, 0].min())))
        x1 = min(res - 1, int(math.ceil(pts[:, 0].max())))
        y0 = max(0, int(math.floor(pts[:, 1].min())))
        y1 = min(res - 1, int(math.ceil(pts[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        a, b, c = pts[0], pts[1], pts[2]
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5, indexing="ij")
        w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / den
        w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / den
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not inside.any():
            continue
        ii, jj = np.nonzero(inside)
        px, py = ii + x0, jj + y0
        bw = np.stack([w0[ii, jj], w1[ii, jj], w2[ii, jj]], axis=1)
        bw = np.clip(bw, 0.0, 1.0)
        col = bw @ cols
        img[py, px] += col
        cnt[py, px] += 1.0

    hit = cnt > 0
    img[hit] /= cnt[hit, None]
    # 3-pass dilation into empty margin texels to avoid dark mip seams
    arr = np.clip(img, 0.0, 1.0).astype(np.float32)
    mask_empty = ~hit
    for _ in range(3):
        if not mask_empty.any():
            break
        padded = np.pad(arr, ((1, 1), (1, 1), (0, 0)), mode="edge")
        pad_hit = np.pad(hit, ((1, 1), (1, 1)), mode="constant", constant_values=False)
        acc = np.zeros_like(arr, dtype=np.float32)
        nh = np.zeros_like(cnt)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                sh = pad_hit[1 + dy:res + 1 + dy, 1 + dx:res + 1 + dx]
                acc[sh] += padded[1 + dy:res + 1 + dy, 1 + dx:res + 1 + dx][sh]
                nh[sh] += 1.0
        fill = mask_empty & (nh > 0)
        arr[fill] = acc[fill] / nh[fill, None]
        hit |= fill
        mask_empty = ~hit

    rgba = np.ones((res, res, 4), dtype=np.float32)
    rgba[..., :3] = arr
    bimg = bpy.data.images.new("_mask_tmp", width=res, height=res, alpha=False)
    bimg.pixels.foreach_set(rgba.ravel())
    bimg.filepath_raw = out_tif
    bimg.file_format = "TIFF"
    bimg.save()
    bpy.data.images.remove(bimg)


def write_emat_and_prefab(name, folder, mask_tif):
    data_dir = os.path.join(folder, "Data")
    os.makedirs(data_dir, exist_ok=True)
    emat_path = os.path.join(data_dir, name + ".emat")
    emat_meta = emat_path + ".meta"

    # If mask_tif is already imported, use its GUID, else path
    mask_meta = os.path.join(folder, name + "_MASK.edds.meta")
    if os.path.exists(mask_meta):
        mask_ref = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', open(mask_meta, encoding="utf-8").read()).group(1)
    else:
        mask_ref = "Prefabs/Rocks/Cliffs/%s/%s_MASK.edds" % (name, name)

    def uvt(k, t, rot=0):
        extra = ("\n  Rotation %d" % rot) if rot else ""
        return 'MatUVTransform "{%s}" {\n  TilingU %s\n  TilingV %s%s\n }' % (guid(k), t, t, extra)

    emat = f"""MatPBRMulti {{
 Color 0.397 0.352 0.279 1
 SurfaceProperties "{{78A2340C9A594A54}}Prefabs/Rocks/_Shared/Rock_Hard.gamemat"
 MaskMap "{mask_ref}"
 Enabled_4 1
 BCR_4 "{layer_res('CliffLayer_SandstonePaleCream_BCR.edds')}"
 NMO_4 "{layer_res('CliffLayer_SandstonePale_NMO.edds')}"
 UVTransform_4 {uvt(name + '.uv4', 15.9, 90)}
 Enabled_3 1
 BCR_3 "{layer_res('CliffLayer_ScreeCream_BCR.edds')}"
 NMO_3 "{layer_res('CliffLayer_Scree_NMO.edds')}"
 UVTransform_3 {uvt(name + '.uv3', 19.7)}
 Enabled_2 1
 BCR_2 "{layer_res('CliffLayer_SandCream_BCR.edds')}"
 NMO_2 "{layer_res('CliffLayer_Sand_NMO.edds')}"
 UVTransform_2 {uvt(name + '.uv2', 24.1)}
 BCR_1 "{layer_res('CliffLayer_RockPorousCream_BCR.edds')}"
 NMO_1 "{layer_res('CliffLayer_RockPorous_NMO.edds')}"
 UVTransform_1 {uvt(name + '.uv1', 32.5)}
}}
"""
    with open(emat_path, "w", newline="\n", encoding="utf-8") as f:
        f.write(emat)
    if not os.path.exists(emat_meta):
        with open(emat_meta, "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_text(guid(name + ".emat"), "Prefabs/Rocks/Cliffs/%s/Data/%s.emat" % (name, name), "EMATResourceClass"))

    # Prefab (.et + .et.meta)
    xob_meta = os.path.join(folder, name + ".xob.meta")
    if os.path.exists(xob_meta):
        xob_ref = re.search(r'Name "(\{[0-9A-F]{16}\}[^"]+)"', open(xob_meta, encoding="utf-8").read()).group(1)
    else:
        xob_ref = "Prefabs/Rocks/Cliffs/%s/%s.xob" % (name, name)

    et_path = os.path.join(CLIFFS_DIR, name + ".et")
    et = f"""GenericEntity {{
 ID "{guid(name + '.id')}"
 components {{
  MeshObject "{{{guid(name + '.mesh')}}}" {{
   Object "{xob_ref}"
  }}
  RigidBody "{{{guid(name + '.body')}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
"""
    with open(et_path, "w", newline="\n", encoding="utf-8") as f:
        f.write(et)
    if not os.path.exists(et_path + ".meta"):
        with open(et_path + ".meta", "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_text(guid(name + ".et"), "Prefabs/Rocks/Cliffs/%s.et" % name, "EntityTemplateResourceClass"))


for name, sdf_fn, lo, hi, step, lod_tris, col_tris in CLIFFS:
    t0 = time.time()
    clear_scene()
    S, org = WH.eval_grid(sdf_fn, lo, hi, step)
    verts, tris = WH.mt_surface(S, org, step, level=0.0)
    bm = WH.to_bmesh(verts, tris)
    keep_largest_component(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Smooth slightly to remove marching-tetrahedra faceting
    bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    me_lod = bpy.data.meshes.new(name + "_LOD0")
    bm.to_mesh(me_lod)
    bm.free()
    ob_lod = bpy.data.objects.new(name + "_LOD0", me_lod)
    bpy.context.scene.collection.objects.link(ob_lod)

    decimate_obj(ob_lod, lod_tris)
    bm_clean = bmesh.new()
    bm_clean.from_mesh(ob_lod.data)
    keep_largest_component(bm_clean)
    bm_clean.to_mesh(ob_lod.data)
    bm_clean.free()
    ob_lod.data.update()

    # Collider copy before final UV work
    me_col = ob_lod.data.copy()
    me_col.name = "UTM_" + name
    ob_col = bpy.data.objects.new("UTM_" + name, me_col)
    bpy.context.scene.collection.objects.link(ob_col)
    decimate_obj(ob_col, col_tris)

    # Smooth shading on LOD0
    for p in ob_lod.data.polygons:
        p.use_smooth = True

    mat = bpy.data.materials.new(name)
    ob_lod.data.materials.append(mat)
    ob_col.data.materials.append(mat)

    assign_world_box_uv(ob_lod.data, scale=0.10)

    # Unique UVMask unwrap
    uv_mask = ob_lod.data.uv_layers.new(name="UVMask")
    ob_lod.data.uv_layers.active = uv_mask
    bpy.context.view_layer.objects.active = ob_lod
    ob_lod.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002, area_weight=0.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    folder = os.path.join(CLIFFS_DIR, name)
    os.makedirs(folder, exist_ok=True)
    mask_tif = os.path.join(folder, name + "_MASK.tif")
    bake_mask_from_geometry(ob_lod.data, lo[2], hi[2], mask_tif, res=2048)

    fbx_path = os.path.join(folder, name + ".fbx")
    ob_lod.select_set(True)
    ob_col.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="EDGE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )

    write_emat_and_prefab(name, folder, mask_tif)
    print(f"BUILT {name}: LOD0={len(ob_lod.data.polygons)} tris, UTM={len(ob_col.data.polygons)} tris ({time.time()-t0:.1f}s)")

print("ALL_CLIFFS_DONE")
