"""Lower ceiling/roof heights of AfghanHouse_01..04 to authentic low-roofed Afghan proportions
(~2.30-2.35 m clear interior height, keeping all doorways/windows/shutters/bars 100% untouched)
and bake architecturally-driven 2048x2048 MASK + DirtMASK textures (plinth stone, corner & sill
mudbrick spalling, parapet/window/spout rain streaks, ground splash, hearth soot) + per-house tints.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/rework_afghan_houses_heights_and_masks.py
"""
import bpy
import bmesh
import math
import os
import re
import numpy as np
from mathutils import Vector

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HOUSE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses")
TEX_DIR = os.path.join(HOUSE_DIR, "textures")
DATA_DIR = os.path.join(HOUSE_DIR, "Data")

# Back up originals once outside resource extensions (.fbx.bak)
def backup_once(path):
    bak = path + ".prelower.bak"
    if not os.path.exists(bak) and os.path.exists(path):
        import shutil
        shutil.copyfile(path, bak)
    return bak if os.path.exists(bak) else path


def smoothstep(a, b, x):
    if x <= a:
        return 0.0
    if x >= b:
        return 1.0
    t = (x - a) / (b - a)
    return t * t * (3.0 - 2.0 * t)


def remap_z(hnum, x, y, z):
    """Smooth piecewise Z-lowering that keeps all doorways/windows/iron bars 100% untouched
    and lowers ceilings/roofs/parapets to authentic low-roofed Afghan heights (~2.30-2.35 m clear)."""
    if hnum == "01":
        # Floor 0.14, door/win top 2.10, ceiling 2.81 -> 2.46 (2.32 m clear)
        dz = -0.35 * smoothstep(2.20, 2.75, z)
        return z + dz
    elif hnum == "02":
        # Two-story: ground floor 0.16, ceil 2.69 -> 2.47 (2.31 m clear); upper ceil 5.41 -> 5.01 (2.22 m clear)
        dz1 = -0.22 * smoothstep(2.16, 2.65, z)
        dz2 = -0.18 * smoothstep(4.90, 5.35, z)
        return z + dz1 + dz2
    elif hnum == "03":
        # Two-room stepped: floor 0.34, door/win top 2.30, East ceil 2.86 -> 2.66 (2.32 m), West ceil 3.40 -> 2.88 (2.54 m)
        dz1 = -0.20 * smoothstep(2.34, 2.72, z)
        dz2 = -0.32 * smoothstep(2.90, 3.35, z)
        return z + dz1 + dz2
    elif hnum == "04":
        # Large terrace house: floor 0.16, door/win top 2.12, ceil 3.16 -> 2.51 (2.35 m clear), roof 3.50 -> 2.85
        # Exterior staircase on East side (X > 2.85): scale linearly 0..3.50 so every step stays even!
        if x > 2.85 and z > 0.0:
            if z <= 3.50:
                return z * (2.85 / 3.50)
            else:
                return z - 0.65
        else:
            dz = -0.65 * smoothstep(2.18, 3.10, z)
            return z + dz
    return z


# Architectural landmarks per house (post-lowering approximate Z) for realistic weathering masks
HOUSE_WEATHER = {
    "01": {
        "bounds": (-2.50, 2.50, -2.40, 2.40),
        "roof_z": 3.05,
        "parapet_z": 3.79,
        "plinth_z": 0.70,
        "hearth": (1.50, 1.50, 0.42),
        "openings": [(-0.6, -2.4, 0.14, 2.10), (1.15, -2.4, 1.08, 1.96), (2.4, 0.25, 1.14, 1.98)],
        "tint1": "1.00 0.94 0.86 1",
        "tint2": "0.96 0.88 0.80 1",
        "tint3": "0.98 0.92 0.84 1",
        "tint4": "0.92 0.90 0.86 1",
        "dirt_op": "0.78",
        "seed": 11,
    },
    "02": {
        "bounds": (-3.40, 3.40, -3.00, 3.00),
        "roof_z": 5.15,
        "parapet_z": 6.18,
        "plinth_z": 0.72,
        "hearth": None,
        "openings": [(-1.11, -3.0, 0.16, 2.08), (1.45, -3.0, 1.09, 1.93), (-3.3, 0.20, 1.12, 1.96)],
        "tint1": "0.96 0.94 0.89 1",
        "tint2": "0.92 0.86 0.79 1",
        "tint3": "0.94 0.91 0.86 1",
        "tint4": "0.90 0.89 0.86 1",
        "dirt_op": "0.68",
        "seed": 23,
    },
    "03": {
        "bounds": (-3.93, 3.93, -2.70, 2.70),
        "roof_z": 2.95,
        "parapet_z": 3.42,
        "plinth_z": 0.82,
        "hearth": None,
        "openings": [(-1.9, -2.7, 0.34, 2.30), (-0.9, -2.7, 1.34, 2.18), (0.85, -2.3, 1.31, 2.13), (2.1, -2.4, 0.34, 2.30)],
        "tint1": "0.98 0.88 0.78 1",
        "tint2": "0.95 0.82 0.72 1",
        "tint3": "0.96 0.87 0.78 1",
        "tint4": "0.92 0.87 0.81 1",
        "dirt_op": "0.82",
        "seed": 37,
    },
    "04": {
        "bounds": (-4.50, 4.58, -4.60, 4.60),
        "roof_z": 2.85,
        "parapet_z": 4.09,
        "plinth_z": 0.74,
        "hearth": (-2.40, 2.30, 0.44),
        "openings": [(-2.79, -4.6, 0.16, 2.08), (-0.1, -4.6, 1.14, 2.02), (1.6, -4.6, 0.16, 2.08), (-4.4, 0.6, 1.17, 2.05)],
        "tint1": "0.93 0.90 0.84 1",
        "tint2": "0.90 0.84 0.76 1",
        "tint3": "0.92 0.88 0.82 1",
        "tint4": "0.89 0.87 0.83 1",
        "dirt_op": "0.74",
        "seed": 53,
    },
}


def bake_architectural_masks(hnum, lod0_obj):
    """Bake 2048x2048 UV-space MASK (R=MudBrick, G=CrackedPlaster, B=RubbleStone) and DirtMASK
    directly from the 3D geometry of the Wall material slot using Cycles emission baking."""
    cfg = HOUSE_WEATHER[hnum]
    x0, x1, y0, y1 = cfg["bounds"]
    plinth_z = cfg["plinth_z"]
    roof_z = cfg["roof_z"]
    parapet_z = cfg["parapet_z"]
    hearth = cfg["hearth"]
    openings = cfg["openings"]
    seed = cfg["seed"]

    # Build a clean copy of ONLY the Wall faces with vertex color layers encoding
    # architectural MASK (RGB) and DirtMASK (RGB grayscale)!
    bm = bmesh.new()
    bm.from_mesh(lod0_obj.data)
    del_f = [f for f in bm.faces if f.material_index != 0]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context='FACES')

    col_mask = bm.loops.layers.color.new("ArchMask")
    col_dirt = bm.loops.layers.color.new("ArchDirt")

    def hnoise(px, py, pz, freq=1.0):
        return (
            0.55 * math.sin(px * freq * 1.7 + py * freq * 1.3 + seed) * math.cos(pz * freq * 1.9 - px * freq * 0.8) +
            0.30 * math.sin(px * freq * 3.9 - py * freq * 3.1 + pz * freq * 2.3 + seed * 1.7) +
            0.15 * math.cos(py * freq * 7.3 + pz * freq * 6.1 + seed * 2.3)
        )

    for f in bm.faces:
        fn = f.normal
        is_horiz = abs(fn.z) > 0.65
        for loop in f.loops:
            p = loop.vert.co
            px, py, pz = p.x, p.y, p.z

            # Distance to exterior corners (convex vertical edges erode first!)
            dx_edge = min(abs(px - x0), abs(px - x1))
            dy_edge = min(abs(py - y0), abs(py - y1))
            corner_prox = max(0.0, 1.0 - math.hypot(dx_edge, dy_edge) / 0.95)
            # Is exterior wall vs interior
            is_ext = (dx_edge < 0.35 or dy_edge < 0.35)

            n_macro = hnoise(px, py, pz, freq=0.55)
            n_mid = hnoise(px, py, pz, freq=1.45)

            # 1. B channel = RubbleStone plinth along bottom (Z < plinth_z, organic wavy top line!)
            plinth_top = plinth_z + 0.14 * n_macro + 0.06 * n_mid
            if is_ext and pz < plinth_top + 0.18:
                stone_b = 1.0 - smoothstep(plinth_top - 0.16, plinth_top + 0.14, pz)
            else:
                stone_b = 0.0

            # 2. R channel = MudBrick exposed at corners, under parapet coping, around sills/jambs,
            #    plus a few coherent weathered mid-wall patches (NOT uniform global noise!)
            parapet_prox = smoothstep(parapet_z - 0.55, parapet_z - 0.05, pz) if is_ext else 0.0
            opening_prox = 0.0
            sill_streak = 0.0
            for (ox, oy, oz0, oz1) in openings:
                d_xy = math.hypot(px - ox, py - oy)
                if d_xy < 0.85 and (oz0 - 0.25) <= pz <= (oz1 + 0.25):
                    opening_prox = max(opening_prox, (1.0 - d_xy / 0.85) * 0.75)
                # Rainwater streak running straight down below window sills!
                if oz0 > 0.6 and d_xy < 0.55 and pz < oz0 + 0.05 and pz > 0.2:
                    sill_streak = max(sill_streak, (1.0 - d_xy / 0.55) * smoothstep(0.2, oz0, pz) * 0.85)

            patch_erosion = max(0.0, (n_macro * 0.7 + n_mid * 0.3) - 0.32) * 1.4
            brick_r = min(1.0, (
                corner_prox * (0.65 + 0.35 * max(0.0, n_mid)) +
                parapet_prox * (0.45 + 0.35 * max(0.0, n_macro)) +
                opening_prox * 0.55 +
                patch_erosion * (0.55 if is_ext else 0.20)
            )) * (1.0 - stone_b * 0.85)

            # 3. G channel = CrackedPlaster on sun-baked upper walls, parapet top, and roof terrace
            upper_crack = smoothstep(roof_z - 0.90, parapet_z, pz) * (0.45 + 0.40 * max(0.0, n_mid))
            roof_wear = (0.50 + 0.30 * max(0.0, n_macro)) if (is_horiz and pz > roof_z - 0.3) else 0.0
            crack_g = min(1.0, max(upper_crack, roof_wear) * (1.0 - stone_b) * (1.0 - brick_r * 0.6))

            # Normalize so R+G+B <= 1.0 (leaving ClayPlaster as clean base)
            s = brick_r + crack_g + stone_b
            if s > 1.0:
                brick_r /= s
                crack_g /= s
                stone_b /= s

            loop[col_mask] = (brick_r, crack_g, stone_b, 1.0)

            # 4. DirtMASK = Ground splash + Parapet rainwater streaks + Sill streaks + Hearth soot + Floor/Ceil AO
            ground_splash = (1.0 - smoothstep(0.05, 0.72 + 0.12 * n_mid, pz)) * (0.92 if is_ext else 0.45)
            # Vertical rain streaks running down from parapet (frequency varies along X/Y, stretches vertically!)
            streak_wave = max(0.0, math.sin((px + py) * 4.7 + seed) * math.cos((px - py) * 3.1 - seed))
            parapet_streak = smoothstep(roof_z - 1.35, parapet_z - 0.1, pz) * streak_wave * (0.85 if is_ext else 0.0)
            # Hearth soot rising above interior stone hearth
            soot = 0.0
            if hearth is not None:
                hx, hy, hz = hearth
                dh = math.hypot(px - hx, py - hy)
                if dh < 1.15 and pz >= hz - 0.1 and not is_ext:
                    soot = (1.0 - dh / 1.15) * smoothstep(hz - 0.1, hz + 1.6, pz) * 0.95

            dirt = min(1.0, max(ground_splash, parapet_streak, sill_streak, soot) + corner_prox * 0.18)
            loop[col_dirt] = (dirt, dirt, dirt, 1.0)

    bake_m = bpy.data.meshes.new(f"BakeWall_{hnum}")
    bm.to_mesh(bake_m)
    bm.free()
    bake_obj = bpy.data.objects.new(f"BakeWall_{hnum}", bake_m)
    bpy.context.scene.collection.objects.link(bake_obj)

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 1
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    mat = bpy.data.materials.new("BakeMat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    img_node = nt.nodes.new("ShaderNodeTexImage")
    nt.links.new(vcol.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    bake_obj.data.materials.append(mat)

    bpy.ops.object.select_all(action='DESELECT')
    bake_obj.select_set(True)
    bpy.context.view_layer.objects.active = bake_obj

    for attr_name, out_file in (
        ("ArchMask", os.path.join(TEX_DIR, f"AfghanHouse_{hnum}_Wall_MASK.tif")),
        ("ArchDirt", os.path.join(TEX_DIR, f"AfghanHouse_{hnum}_Wall_DirtMASK.tif")),
    ):
        vcol.layer_name = attr_name
        img = bpy.data.images.new(attr_name, width=2048, height=2048, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        img_node.image = img
        nt.nodes.active = img_node
        bpy.ops.object.bake(type='EMIT')
        img.filepath_raw = out_file
        img.file_format = 'TIFF'
        img.save()
        bpy.data.images.remove(img)
        print(f"  BAKED {os.path.basename(out_file)}")

    bpy.data.objects.remove(bake_obj, do_unlink=True)
    bpy.data.meshes.remove(bake_m, do_unlink=True)


def update_wall_emat(hnum):
    cfg = HOUSE_WEATHER[hnum]
    emat_path = os.path.join(DATA_DIR, f"AfghanHouse_{hnum}_Wall.emat")
    with open(emat_path, "r", encoding="utf-8") as f:
        txt = f.read()
    txt = re.sub(r"DirtOpacity [0-9.]+", f"DirtOpacity {cfg['dirt_op']}", txt)
    txt = re.sub(r"Color_1 [0-9. ]+", f"Color_1 {cfg['tint1']}", txt)
    txt = re.sub(r"Color_2 [0-9. ]+", f"Color_2 {cfg['tint2']}", txt)
    txt = re.sub(r"Color_3 [0-9. ]+", f"Color_3 {cfg['tint3']}", txt)
    txt = re.sub(r"Color_4 [0-9. ]+", f"Color_4 {cfg['tint4']}", txt)
    with open(emat_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"  UPDATED {os.path.basename(emat_path)}")


for hnum in ("01", "02", "03", "04"):
    fbx_path = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx")
    src_path = backup_once(fbx_path)
    print(f"\n=== Processing AfghanHouse_{hnum} ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=src_path)

    lod0 = None
    export_objs = []
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            export_objs.append(o)
            bm = bmesh.new()
            bm.from_mesh(o.data)
            for v in bm.verts:
                v.co.z = remap_z(hnum, v.co.x, v.co.y, v.co.z)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()
            if "_LOD0" in o.name:
                lod0 = o
                zs = [v.co.z for v in o.data.vertices]
                print(f"  LOWERED LOD0 Z=[{min(zs):.2f}, {max(zs):.2f}]")

    # Bake architectural weathering masks from the lowered mesh!
    bake_architectural_masks(hnum, lod0)
    update_wall_emat(hnum)

    # Export lowered FBX back to AfghanHouse_01..04.fbx
    bpy.ops.object.select_all(action='DESELECT')
    for o in export_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = lod0
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='EDGE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )
    print(f"  EXPORTED {os.path.basename(fbx_path)}")

print("ALL_HOUSES_LOWERED_AND_MASKED")
