"""Pack Nano Banana Enhanced 2K PBR (BCR + multi-scale Sobel/Tripo NMO + Metalness + Cavity AO)
for Bamiyan_Well_Pulley_01 and Bamiyan_Well_Pulley_02, then render overview + 35cm raking-sunlight
first-person PBR close-ups for visual inspection.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/pack_tripo_wells_pbr.py
"""
import os
import math
import bpy
import numpy as np
from mathutils import Vector

ADDON = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ASSETS_DIR = os.path.join(ADDON, "Assets", "Props", "Bamiyan")
TEX_DIR = os.path.join(ASSETS_DIR, "Textures")
BRAIN = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", "6c785114-7254-4a19-9998-b8728c631b9e")
TRIPO_TEX = os.path.join(BRAIN, "scratch", "tripo_wells_tex")
OUT_RENDERS = os.path.join(BRAIN, "scratch", "tripo_wells_pbr_renders")
os.makedirs(OUT_RENDERS, exist_ok=True)

WELLS = [
    ("Bamiyan_Well_Pulley_01", os.path.join(BRAIN, "bamiyan_well_pulley_01_albedo_enhanced_v2_1798165008621.jpg")),
    ("Bamiyan_Well_Pulley_02", os.path.join(BRAIN, "bamiyan_well_pulley_02_albedo_enhanced_1798164989896.jpg")),
]


def load_rgba_np(path, size=2048):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    if img.size[0] != size or img.size[1] != size:
        img.scale(size, size)
    buf = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape((size, size, 4))


def save_tif_rgba(arr, out_path):
    h, w, _ = arr.shape
    img = bpy.data.images.new(os.path.basename(out_path), width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).ravel())
    scene = bpy.context.scene
    scene.render.image_settings.file_format = 'TIFF'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.tiff_codec = 'DEFLATE'
    scene.view_settings.view_transform = 'Standard'
    img.save_render(out_path, scene=scene)
    bpy.data.images.remove(img)


def box_blur_2d(a, radius):
    r = max(1, int(round(radius)))
    k = 2 * r + 1
    out = a
    for _ in range(2):
        p = np.pad(out, ((0, 0), (r, r)), mode='edge')
        cs = np.pad(np.cumsum(p, axis=1, dtype=np.float64), ((0, 0), (1, 0)), mode='constant')
        out = ((cs[:, k:] - cs[:, :-k]) / k).astype(np.float32)
        p = np.pad(out, ((r, r), (0, 0)), mode='edge')
        cs = np.pad(np.cumsum(p, axis=0, dtype=np.float64), ((1, 0), (0, 0)), mode='constant')
        out = ((cs[k:, :] - cs[:-k, :]) / k).astype(np.float32)
    return out


def sobel_normal_dx(h, strength=2.6):
    p = np.pad(h, 1, mode='edge')
    gx = (-p[:-2, :-2] + p[:-2, 2:] - 2.0 * p[1:-1, :-2] + 2.0 * p[1:-1, 2:] - p[2:, :-2] + p[2:, 2:]) * (strength / 4.0)
    gy = (-p[:-2, :-2] - 2.0 * p[:-2, 1:-1] - p[:-2, 2:] + p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]) * (strength / 4.0)
    nx = -gx
    ny_dx = +gy  # DirectX Y-flipped (Blender row 0 is bottom -> +row = +V -> G_dx = +gy)
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny_dx * ny_dx + nz * nz + 1e-8)
    return nx * inv_len, ny_dx * inv_len, nz * inv_len


def blend_udn(n1, n2, w2=1.0):
    nx = n1[0] + n2[0] * w2
    ny = n1[1] + n2[1] * w2
    nz = n1[2] * np.clip(n2[2], 0.15, 1.0)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return nx * inv_len, ny * inv_len, nz * inv_len


def pack_wells():
    for stem, nb_path in WELLS:
        orig_alb = load_rgba_np(os.path.join(TRIPO_TEX, f"{stem}_albedo.png"), 2048)[:, :, :3]
        orig_nrm = load_rgba_np(os.path.join(TRIPO_TEX, f"{stem}_normal.png"), 2048)[:, :, :3]
        orig_rgh = load_rgba_np(os.path.join(TRIPO_TEX, f"{stem}_roughness.png"), 2048)[:, :, 0]
        orig_met = load_rgba_np(os.path.join(TRIPO_TEX, f"{stem}_metallic.png"), 2048)[:, :, 0]
        nb_rgb = load_rgba_np(nb_path, 2048)[:, :, :3]

        # Check 1:1 UV alignment correlation
        corr = float(np.corrcoef(orig_alb[::8, ::8].ravel(), nb_rgb[::8, ::8].ravel())[0, 1])

        # Gentle exposure calibration toward original Tripo diffuse mean (preserves 100% of NB crisp grain)
        ratio = np.clip(np.mean(orig_alb, axis=(0, 1), keepdims=True) / (np.mean(nb_rgb, axis=(0, 1), keepdims=True) + 1e-4), 0.85, 1.25)
        albedo = np.clip(nb_rgb * (0.70 + 0.30 * ratio), 0.02, 0.96)

        # Tripo exported normal is OpenGL (+Y up) -> convert to DirectX (G_dx = 1 - G_gl)
        t_nx = orig_nrm[:, :, 0] * 2.0 - 1.0
        t_ny_dx = (1.0 - orig_nrm[:, :, 1]) * 2.0 - 1.0
        t_nz = np.sqrt(np.clip(1.0 - t_nx * t_nx - t_ny_dx * t_ny_dx, 0.05, 1.0))

        # Multi-scale Sobel PBR normal & micro-bump from sharpened Nano Banana stone/brick/wood/rope relief!
        lum = 0.299 * albedo[:, :, 0] + 0.587 * albedo[:, :, 1] + 0.114 * albedo[:, :, 2]
        lum_med = box_blur_2d(lum, 2)
        lum_broad = box_blur_2d(lum, 9)

        n_fine = sobel_normal_dx(lum, strength=3.0)
        n_med = sobel_normal_dx(lum_med, strength=1.8)

        n_comb = blend_udn((t_nx, t_ny_dx, t_nz), n_med, w2=0.80)
        n_comb = blend_udn(n_comb, n_fine, w2=0.70)

        # Cavity AO from stone crevices, wood splits, mortar seams, and rope coils
        cavity = np.clip(1.0 - np.maximum(0.0, lum_broad - lum) * 1.65, 0.52, 1.0)
        # Roughness: Tripo roughness modulated by micro-crevice relief (crevices slightly rougher, raised stone/iron slightly smoother)
        rough = np.clip(orig_rgh * 0.78 + 0.18 - (lum - lum_broad) * 0.22, 0.38, 0.96)
        metal = np.clip(orig_met, 0.0, 1.0)

        bcr_out = np.empty((2048, 2048, 4), dtype=np.float32)
        bcr_out[:, :, :3] = albedo
        bcr_out[:, :, 3] = rough

        nmo_out = np.empty((2048, 2048, 4), dtype=np.float32)
        nmo_out[:, :, 0] = n_comb[0] * 0.5 + 0.5
        nmo_out[:, :, 1] = n_comb[1] * 0.5 + 0.5
        nmo_out[:, :, 2] = metal
        nmo_out[:, :, 3] = cavity

        save_tif_rgba(bcr_out, os.path.join(TEX_DIR, f"{stem}_BCR.tif"))
        save_tif_rgba(nmo_out, os.path.join(TEX_DIR, f"{stem}_NMO.tif"))
        print(f"PACKED {stem}: UV_corr={corr:.4f} metal_max={float(np.max(metal)):.2f} -> BCR + NMO (2048x2048)")


def render_pbr_closeups():
    shots = [
        ("Bamiyan_Well_Pulley_01", "overview", (2.5, -2.5, 1.75), (0.0, 0.0, 0.95)),
        ("Bamiyan_Well_Pulley_01", "closeup",  (0.75, -0.95, 0.98), (0.0, -0.25, 0.72)),
        ("Bamiyan_Well_Pulley_02", "overview", (2.6, -2.6, 1.85), (0.0, 0.0, 1.08)),
        ("Bamiyan_Well_Pulley_02", "closeup",  (0.85, -1.05, 1.15), (0.0, -0.20, 0.95)),
    ]
    for stem, tag, cpos, ctgt in shots:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(ASSETS_DIR, f"{stem}.fbx"))
        lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith("_LOD0")][0]
        for o in list(bpy.data.objects):
            if o.type == 'MESH' and o != lod0:
                bpy.data.objects.remove(o, do_unlink=True)

        bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0, 0, 0))
        gnd = bpy.context.active_object
        gmat = bpy.data.materials.new("Ground"); gmat.use_nodes = True
        gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.37, 0.27, 1.0)
        gmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
        gnd.data.materials.append(gmat)

        bcr_img = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_BCR.tif"))
        nmo_img = bpy.data.images.load(os.path.join(TEX_DIR, f"{stem}_NMO.tif"))
        nmo_img.colorspace_settings.name = 'Non-Color'

        mat = bpy.data.materials.new("WellPBR"); mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = bcr_img
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = nmo_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor"); comb.inputs['Blue'].default_value = 1.0
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs['Strength'].default_value = 1.15

        nt.links.new(tb.outputs['Color'], bsdf.inputs['Base Color'])
        nt.links.new(tb.outputs['Alpha'], bsdf.inputs['Roughness'])
        nt.links.new(tn.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Red'], comb.inputs['Red'])
        nt.links.new(sep.outputs['Green'], inv.inputs[1])
        nt.links.new(inv.outputs['Value'], comb.inputs['Green'])
        nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
        nt.links.new(comb.outputs['Color'], nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
        nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
        lod0.data.materials[0] = mat

        sun_data = bpy.data.lights.new("Sun", 'SUN'); sun_data.energy = 4.2
        sun = bpy.data.objects.new("Sun", sun_data); bpy.context.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(46), math.radians(22), math.radians(-48))

        scene = bpy.context.scene
        scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.68, 0.76, 0.88, 1.0)
        scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.72

        cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 45
        cam = bpy.data.objects.new("Cam", cam_data); bpy.context.collection.objects.link(cam)
        cam.location = Vector(cpos)
        cam.rotation_euler = (Vector(ctgt) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam

        scene.render.engine = 'BLENDER_EEVEE'
        scene.render.resolution_x = 1024; scene.render.resolution_y = 768
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = os.path.join(OUT_RENDERS, f"{stem}_{tag}.png")
        bpy.ops.render.render(write_still=True)
    print("TRIPO_WELLS_PBR_DONE")


if __name__ == "__main__":
    pack_wells()
    render_pbr_closeups()
