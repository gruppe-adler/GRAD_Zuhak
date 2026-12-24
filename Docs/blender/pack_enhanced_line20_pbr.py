"""Pack Enhanced 2K PBR (BCR + NMO) for all 20 Bamiyan_Line_* assets using Blender + NumPy (no PIL needed),
then render 30 cm first-person PBR close-ups (with NEW BCR + NEW NMO normal maps!) for visual verification.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/pack_enhanced_line20_pbr.py
"""
import os
import shutil
import bpy
import numpy as np
from mathutils import Vector

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
BRAIN_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\6c785114-7254-4a19-9998-b8728c631b9e"
ORIG_BACKUP = os.path.join(BRAIN_DIR, "scratch", "tripo_line_orig_tex")
OUT_RENDERS = os.path.join(BRAIN_DIR, "scratch", "pbr_v2_renders")
os.makedirs(ORIG_BACKUP, exist_ok=True)
os.makedirs(OUT_RENDERS, exist_ok=True)

WOOD_BCR_TIF = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses", "_Layers", "HouseLayer_WeatheredPlanks_BCR.tif")

NANO_BANANA_MAP = {
    "Bamiyan_Line_Kuchi_Emerald":   os.path.join(BRAIN_DIR, "bamiyan_line_kuchi_emerald_bcr_enhanced_v2_1798112507257.jpg"),
    "Bamiyan_Line_Perahan_Indigo":  os.path.join(BRAIN_DIR, "bamiyan_line_perahan_indigo_bcr_enhanced_v2_1798112497676.jpg"),
    "Bamiyan_Line_Kilim_Crimson":   os.path.join(BRAIN_DIR, "bamiyan_line_kilim_crimson_bcr_enhanced_v2_1798112506713.jpg"),
    "Bamiyan_Line_Quilt_Patchwork": os.path.join(BRAIN_DIR, "bamiyan_line_quilt_patchwork_bcr_enhanced_v3_1798112693251.jpg"),
    "Bamiyan_Line_Chapan_Striped":  os.path.join(BRAIN_DIR, "bamiyan_line_chapan_striped_bcr_enhanced_1798112822155.jpg"),
    "Bamiyan_Line_Patu_Charcoal":   os.path.join(BRAIN_DIR, "bamiyan_line_patu_charcoal_bcr_enhanced_1798112986751.jpg"),
}

ALL_STEMS = [
    "Bamiyan_Line_Perahan_White",
    "Bamiyan_Line_Perahan_Indigo",
    "Bamiyan_Line_Perahan_Olive",
    "Bamiyan_Line_Perahan_Slate",
    "Bamiyan_Line_Partug_Tan",
    "Bamiyan_Line_Partug_Navy",
    "Bamiyan_Line_Chapan_Striped",
    "Bamiyan_Line_Waskat_Brown",
    "Bamiyan_Line_Kuchi_Emerald",
    "Bamiyan_Line_Kuchi_Saffron",
    "Bamiyan_Line_Child_Terracotta",
    "Bamiyan_Line_Burqa_SkyBlue",
    "Bamiyan_Line_Kilim_Crimson",
    "Bamiyan_Line_Kilim_Ochre",
    "Bamiyan_Line_Kilim_Indigo",
    "Bamiyan_Line_Carpet_Brown",
    "Bamiyan_Line_Patu_Camel",
    "Bamiyan_Line_Patu_Charcoal",
    "Bamiyan_Line_Dupatta_Saffron",
    "Bamiyan_Line_Quilt_Patchwork",
]


def load_rgba_np(path, target_size=2048):
    """Load image via Blender into (H, W, 4) float32 [0..1] in sRGB-encoded space (direct pixel buffer)."""
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    if img.size[0] != target_size or img.size[1] != target_size:
        img.scale(target_size, target_size)
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape((h, w, 4))


def save_tif_rgba(arr_f32, out_path):
    """Save (H, W, 4) float32 [0..1] directly as 8-bit RGBA TIFF via Blender (Non-Color so zero gamma shift!)."""
    h, w, _ = arr_f32.shape
    img = bpy.data.images.new(os.path.basename(out_path), width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.clip(arr_f32, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = out_path
    img.file_format = 'TIFF'
    # Save via render settings (8-bit RGBA TIFF)
    scene = bpy.context.scene
    scene.render.image_settings.file_format = 'TIFF'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.tiff_codec = 'DEFLATE'
    scene.view_settings.view_transform = 'Standard'
    img.save_render(out_path, scene=scene)
    bpy.data.images.remove(img)


def box_blur_2d(a, radius):
    """Fast O(N) separable 2-pass box blur on 2D float32 array using cumsum (approximates Gaussian!)."""
    r = max(1, int(round(radius)))
    k = 2 * r + 1
    out = a
    for _ in range(2):
        # Horizontal pass
        p = np.pad(out, ((0, 0), (r, r)), mode='edge')
        cs = np.cumsum(p, axis=1, dtype=np.float64)
        cs = np.pad(cs, ((0, 0), (1, 0)), mode='constant')
        out = ((cs[:, k:] - cs[:, :-k]) / k).astype(np.float32)
        # Vertical pass
        p = np.pad(out, ((r, r), (0, 0)), mode='edge')
        cs = np.cumsum(p, axis=0, dtype=np.float64)
        cs = np.pad(cs, ((1, 0), (0, 0)), mode='constant')
        out = ((cs[k:, :] - cs[:-k, :]) / k).astype(np.float32)
    return out


def box_blur_rgb(rgb, radius):
    out = np.empty_like(rgb)
    for c in range(3):
        out[:, :, c] = box_blur_2d(rgb[:, :, c], radius)
    return out


def sobel_normal_dx(h, strength=2.2):
    """Compute DirectX tangent-space normal (Nx, Ny_dx, Nz) from Blender bottom-up (H, W) heightfield [0..1].
    Note: Blender image rows are bottom-to-top (row 0 = bottom, +row = UP in UV V).
    So dH/dV = +gy (upward), and DirectX G channel = -dH/dV flipped -> +gy? Let's check:
    In OpenGL: R = -dH/dU, G = -dH/dV (upward slope -> negative G? No: if ridge is at top, dH/dV > 0, normal points DOWN (-V), so G_gl = -dH/dV).
    DirectX flips G relative to OpenGL -> G_dx = +dH/dV!"""
    p = np.pad(h, 1, mode='edge')
    gx = (
        -p[:-2, :-2] + p[:-2, 2:]
        - 2.0 * p[1:-1, :-2] + 2.0 * p[1:-1, 2:]
        - p[2:, :-2] + p[2:, 2:]
    ) * (strength / 4.0)
    gy = (
        -p[:-2, :-2] - 2.0 * p[:-2, 1:-1] - p[:-2, 2:]
        + p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]
    ) * (strength / 4.0)

    nx = -gx
    ny_dx = +gy  # DirectX Y-flipped (Blender row 0 is bottom, so +row is +V upward -> G_gl = -gy -> G_dx = +gy)
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny_dx * ny_dx + nz * nz + 1e-8)
    return nx * inv_len, ny_dx * inv_len, nz * inv_len


def blend_udn(n1, n2, w2=1.0):
    nx = n1[0] + n2[0] * w2
    ny = n1[1] + n2[1] * w2
    nz = n1[2] * np.clip(n2[2], 0.15, 1.0)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return nx * inv_len, ny * inv_len, nz * inv_len


def load_tiled_scan(path, size=2048, tiles=6):
    tile_sz = size // tiles
    arr = load_rgba_np(path, target_size=tile_sz)
    tiled = np.tile(arr, (tiles, tiles, 1))
    # Pad/crop to exact size
    if tiled.shape[0] < size:
        tiled = np.pad(tiled, ((0, size - tiled.shape[0]), (0, size - tiled.shape[1]), (0, 0)), mode='wrap')
    return tiled[:size, :size, :]


def pack_all_20():
    scan_bcr = load_tiled_scan(os.path.join(TEX_DIR, "Bamiyan_RugFabric_BCR.tif"), 2048, tiles=6)
    scan_nmo = load_tiled_scan(os.path.join(TEX_DIR, "Bamiyan_RugFabric_NMO.tif"), 2048, tiles=6)

    scan_lum = 0.299 * scan_bcr[:, :, 0] + 0.587 * scan_bcr[:, :, 1] + 0.114 * scan_bcr[:, :, 2]
    scan_hp = scan_lum - box_blur_2d(scan_lum, 5)

    scan_nx = scan_nmo[:, :, 0] * 2.0 - 1.0
    scan_ny = scan_nmo[:, :, 1] * 2.0 - 1.0
    scan_nz = np.sqrt(np.clip(1.0 - scan_nx * scan_nx - scan_ny * scan_ny, 0.01, 1.0))

    nb_count = 0
    scan_count = 0

    for stem in ALL_STEMS:
        bcr_path = os.path.join(TEX_DIR, f"{stem}_BCR.tif")
        nmo_path = os.path.join(TEX_DIR, f"{stem}_NMO.tif")

        orig_bcr_path = os.path.join(ORIG_BACKUP, f"{stem}_BCR.tif")
        orig_nmo_path = os.path.join(ORIG_BACKUP, f"{stem}_NMO.tif")
        if not os.path.exists(orig_bcr_path):
            shutil.copyfile(bcr_path, orig_bcr_path)
        if not os.path.exists(orig_nmo_path):
            shutil.copyfile(nmo_path, orig_nmo_path)

        orig_bcr = load_rgba_np(orig_bcr_path, 2048)
        orig_nmo = load_rgba_np(orig_nmo_path, 2048)

        orig_nx = orig_nmo[:, :, 0] * 2.0 - 1.0
        orig_ny = orig_nmo[:, :, 1] * 2.0 - 1.0
        orig_nz = np.sqrt(np.clip(1.0 - orig_nx * orig_nx - orig_ny * orig_ny, 0.01, 1.0))
        orig_ao = orig_nmo[:, :, 3]

        is_heavy_rug = any(k in stem for k in ("Kilim", "Carpet", "Patu", "Quilt", "Chapan"))

        if stem in NANO_BANANA_MAP and os.path.exists(NANO_BANANA_MAP[stem]):
            nb_rgba = load_rgba_np(NANO_BANANA_MAP[stem], 2048)
            nb_rgb = nb_rgba[:, :, :3]
            orig_rgb = orig_bcr[:, :, :3]

            # Gentle exposure match (preserves 100% of Nano Banana crisp weave/stitching without crushing darks)
            nb_mean = np.mean(nb_rgb, axis=(0, 1), keepdims=True)
            orig_mean = np.mean(orig_rgb, axis=(0, 1), keepdims=True)
            ratio = np.clip(orig_mean / (nb_mean + 1e-4), 0.85, 1.35)
            albedo = np.clip(nb_rgb * (0.65 + 0.35 * ratio), 0.02, 0.96)

            weave_gain = 0.18 if is_heavy_rug else 0.12
            albedo = np.clip(albedo + scan_hp[:, :, None] * weave_gain, 0.02, 0.96)

            lum = 0.299 * albedo[:, :, 0] + 0.587 * albedo[:, :, 1] + 0.114 * albedo[:, :, 2]
            lum_med = box_blur_2d(lum, 2)
            lum_broad = box_blur_2d(lum, 7)

            n_fine = sobel_normal_dx(lum, strength=2.6 if is_heavy_rug else 1.9)
            n_med = sobel_normal_dx(lum_med, strength=1.5 if is_heavy_rug else 1.0)

            n_comb = blend_udn((orig_nx, orig_ny, orig_nz), n_med, w2=0.75)
            n_comb = blend_udn(n_comb, n_fine, w2=0.65)
            n_comb = blend_udn(n_comb, (scan_nx, scan_ny, scan_nz), w2=0.25 if is_heavy_rug else 0.16)

            cavity = np.clip(1.0 - np.maximum(0.0, lum_broad - lum) * 1.4, 0.65, 1.0)
            ao = np.clip(orig_ao * 0.5 + cavity * 0.5, 0.55, 1.0)
            base_rough = 0.88 if is_heavy_rug else 0.83
            rough = np.clip(base_rough - (lum - lum_broad) * 0.16, 0.72, 0.96)

            tag = "NANO_BANANA+PBR"
            nb_count += 1
        else:
            # Multi-scale unsharp + real CC0 photo-scanned fabric weave micro-detail + full PBR normal
            orig_rgb = orig_bcr[:, :, :3]
            blur_fine = box_blur_rgb(orig_rgb, 2)
            blur_med = box_blur_rgb(orig_rgb, 5)
            albedo = np.clip(orig_rgb + (orig_rgb - blur_fine) * 1.35 + (orig_rgb - blur_med) * 0.45, 0.02, 0.96)

            weave_gain = 0.42 if is_heavy_rug else 0.26
            albedo = np.clip(albedo + scan_hp[:, :, None] * weave_gain, 0.02, 0.96)

            lum = 0.299 * albedo[:, :, 0] + 0.587 * albedo[:, :, 1] + 0.114 * albedo[:, :, 2]
            lum_med = box_blur_2d(lum, 2)
            lum_broad = box_blur_2d(lum, 7)

            n_fine = sobel_normal_dx(lum, strength=2.2 if is_heavy_rug else 1.5)
            n_med = sobel_normal_dx(lum_med, strength=1.4 if is_heavy_rug else 0.9)

            n_comb = blend_udn((orig_nx, orig_ny, orig_nz), n_med, w2=0.65)
            n_comb = blend_udn(n_comb, n_fine, w2=0.50)
            n_comb = blend_udn(n_comb, (scan_nx, scan_ny, scan_nz), w2=0.55 if is_heavy_rug else 0.35)

            cavity = np.clip(1.0 - np.maximum(0.0, lum_broad - lum) * 1.2, 0.68, 1.0)
            ao = np.clip(orig_ao * 0.55 + cavity * 0.45, 0.58, 1.0)
            base_rough = 0.88 if is_heavy_rug else 0.83
            rough = np.clip(base_rough - (lum - lum_broad) * 0.14, 0.74, 0.96)

            tag = "CC0_WEAVE+PBR"
            scan_count += 1

        bcr_out = np.empty((2048, 2048, 4), dtype=np.float32)
        bcr_out[:, :, :3] = albedo
        bcr_out[:, :, 3] = rough

        nmo_out = np.empty((2048, 2048, 4), dtype=np.float32)
        nmo_out[:, :, 0] = n_comb[0] * 0.5 + 0.5
        nmo_out[:, :, 1] = n_comb[1] * 0.5 + 0.5
        nmo_out[:, :, 2] = 0.0
        nmo_out[:, :, 3] = ao

        save_tif_rgba(bcr_out, bcr_path)
        save_tif_rgba(nmo_out, nmo_path)
        print(f"PACKED {stem:32s} [{tag}]")

    print(f"ALL_20_PBR_PACKED: nano_banana={nb_count}, cc0_weave={scan_count}")


def render_pbr_closeups():
    """Render 35 cm first-person close-ups with BOTH new BCR and new NMO normal maps under raking sunlight!"""
    targets = [
        ("Bamiyan_Line_Kuchi_Emerald",   (0.42, 0.0, -0.35), (0.0, 0.0, -0.38)),
        ("Bamiyan_Line_Quilt_Patchwork", (0.42, 0.0, -0.30), (0.0, 0.0, -0.32)),
        ("Bamiyan_Line_Perahan_Indigo",  (0.40, 0.0, -0.14), (0.0, 0.0, -0.16)),
        ("Bamiyan_Line_Kilim_Crimson",   (0.45, 0.0, -0.40), (0.0, 0.0, -0.42)),
    ]
    for stem, cam_pos, tgt_pos in targets:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
        lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith("_LOD0")][0]
        for o in list(bpy.data.objects):
            if o != lod0 and o.type == 'MESH':
                bpy.data.objects.remove(o, do_unlink=True)

        # Hook up NEW BCR + NEW NMO (DirectX G flipped back to OpenGL for Blender preview!)
        bcr_img = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_BCR.tif"))
        nmo_img = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_NMO.tif"))
        nmo_img.colorspace_settings.name = 'Non-Color'

        mat = bpy.data.materials.new("PreviewPBR")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tex_bcr = nt.nodes.new("ShaderNodeTexImage"); tex_bcr.image = bcr_img
        tex_nmo = nt.nodes.new("ShaderNodeTexImage"); tex_nmo.image = nmo_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = 'SUBTRACT'; inv_g.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs['Blue'].default_value = 1.0
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs['Strength'].default_value = 1.0

        nt.links.new(tex_bcr.outputs['Color'], bsdf.inputs['Base Color'])
        nt.links.new(tex_bcr.outputs['Alpha'], bsdf.inputs['Roughness'])
        nt.links.new(tex_nmo.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Red'], comb.inputs['Red'])
        nt.links.new(sep.outputs['Green'], inv_g.inputs[1])
        nt.links.new(inv_g.outputs['Value'], comb.inputs['Green'])
        nt.links.new(comb.outputs['Color'], nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        lod0.data.materials[0] = mat

        if len(lod0.data.materials) > 1 and os.path.exists(WOOD_BCR_TIF):
            wmat = bpy.data.materials.new("WoodPreview")
            wmat.use_nodes = True
            wnt = wmat.node_tree
            wbsdf = wnt.nodes.get("Principled BSDF")
            wtex = wnt.nodes.new("ShaderNodeTexImage")
            wtex.image = bpy.data.images.load(WOOD_BCR_TIF)
            wnt.links.new(wtex.outputs['Color'], wbsdf.inputs['Base Color'])
            wbsdf.inputs['Roughness'].default_value = 0.85
            lod0.data.materials[1] = wmat

        # Rope at Z=0
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0045, depth=1.2, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
        rope = bpy.context.active_object
        rmat = bpy.data.materials.new("Rope"); rmat.use_nodes = True
        rmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.28, 0.20, 1.0)
        rope.data.materials.append(rmat)

        # Raking sunlight to showcase PBR normal relief!
        sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 4.2
        sun = bpy.data.objects.new("Sun", sun_data); bpy.context.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(48), math.radians(22), math.radians(-52))

        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.50, 0.58, 1.0)
        scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.65

        cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 50
        cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam)
        cam.location = Vector(cam_pos)
        cam.rotation_euler = (Vector(tgt_pos) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam

        scene.render.engine = 'BLENDER_EEVEE'
        scene.render.resolution_x = 1024; scene.render.resolution_y = 768
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = os.path.join(OUT_RENDERS, f"pbr_closeup_{stem}.png")
        bpy.ops.render.render(write_still=True)

    print("PBR_CLOSEUPS_DONE")


if __name__ == "__main__":
    import math
    pack_all_20()
    render_pbr_closeups()
