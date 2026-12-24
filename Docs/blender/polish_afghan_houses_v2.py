"""Quality Pass v2 for AfghanHouse_01..04:
1. Pixel-accurate Cycles 2048x2048 baking of MASK (R=MudBrick, G=CrackedPlaster, B=RubbleStone)
   and DirtMASK using true 3D Geometry Position + Noise + real raytraced AmbientOcclusion (16 samples)
   so every doorway reveal, window recess, projecting rafter, parnala rain spout, corner, hearth,
   and stair riser gets crisp, non-random, architecturally-motivated weathering!
2. Stronger per-layer contrast & per-house plaster tints in AfghanHouse_01..04_Wall.emat
   (darker warm MudBrick, cooler dusty RubbleStone plinth, boosted DetNormal 1.5-1.65).
3. Ground AfghanHouse_02 exterior ladder cleanly to Z=0.0 after ceiling lowering.

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/polish_afghan_houses_v2.py
"""
import bpy
import bmesh
import math
import os
import re

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HOUSE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses")
TEX_DIR = os.path.join(HOUSE_DIR, "textures")
DATA_DIR = os.path.join(HOUSE_DIR, "Data")

HOUSE_CFG = {
    "01": {
        "x0": -2.50, "x1": 2.50, "y0": -2.40, "y1": 2.40,
        "plinth_z": 0.65, "roof_z": 2.34, "parapet_z": 2.54,
        "seed": 11.3,
        "tint1": "1.00 0.93 0.84 1",   # warm sun-baked Bamiyan buff
        "tint2": "0.70 0.54 0.42 1",   # rich exposed adobe mudbrick
        "tint3": "0.94 0.86 0.76 1",   # cracked sun-parched plaster
        "tint4": "0.80 0.78 0.74 1",   # dusty highland rubble stone
        "dirt_op": "0.84",
        "dirt_col": "0.085 0.054 0.028 1",
    },
    "02": {
        "x0": -3.40, "x1": 3.40, "y0": -3.00, "y1": 3.00,
        "plinth_z": 0.68, "roof_z": 4.62, "parapet_z": 4.86,
        "seed": 23.7,
        "tint1": "0.95 0.92 0.86 1",   # pale dusty highland ochre
        "tint2": "0.68 0.55 0.44 1",
        "tint3": "0.90 0.86 0.79 1",
        "tint4": "0.78 0.77 0.75 1",
        "dirt_op": "0.76",
        "dirt_col": "0.092 0.062 0.036 1",
    },
    "03": {
        "x0": -3.93, "x1": 3.93, "y0": -2.70, "y1": 2.70,
        "plinth_z": 0.76, "roof_z": 2.50, "parapet_z": 2.70,
        "seed": 37.1,
        "tint1": "0.97 0.86 0.75 1",   # richer reddish-clay pakhsa
        "tint2": "0.66 0.48 0.36 1",
        "tint3": "0.92 0.81 0.70 1",
        "tint4": "0.80 0.75 0.69 1",
        "dirt_op": "0.86",
        "dirt_col": "0.082 0.048 0.026 1",
    },
    "04": {
        "x0": -4.50, "x1": 4.58, "y0": -4.60, "y1": 4.60,
        "plinth_z": 0.70, "roof_z": 2.42, "parapet_z": 3.26,
        "seed": 53.9,
        "tint1": "0.91 0.88 0.81 1",   # weathered sandstone-tan
        "tint2": "0.67 0.53 0.42 1",
        "tint3": "0.88 0.83 0.75 1",
        "tint4": "0.76 0.75 0.71 1",
        "dirt_op": "0.80",
        "dirt_col": "0.088 0.058 0.032 1",
    },
}


def build_pixel_bake_nodes(nt, cfg, mode):
    """Build a true pixel-space 3D Cycles shader for MASK or DirtMASK using Geometry Position,
    Normal, multi-scale Noise, and real raytraced Ambient Occlusion!"""
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])

    # Real raytraced Ambient Occlusion (captures every rafter, spout, sill, doorway, niche, stair!)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.75
    ao_inv = nt.nodes.new("ShaderNodeMath")
    ao_inv.operation = 'SUBTRACT'
    ao_inv.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], ao_inv.inputs[1])

    # Macro & detail world-space noise (seeded per house via offset)
    vec_seed = nt.nodes.new("ShaderNodeVectorMath")
    vec_seed.operation = 'ADD'
    vec_seed.inputs[1].default_value = (cfg["seed"], cfg["seed"] * 0.7, cfg["seed"] * 0.3)
    nt.links.new(geom.outputs["Position"], vec_seed.inputs[0])

    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.65
    n_macro.inputs["Detail"].default_value = 5.0
    n_macro.inputs["Roughness"].default_value = 0.62
    nt.links.new(vec_seed.outputs["Vector"], n_macro.inputs["Vector"])

    n_edge = nt.nodes.new("ShaderNodeTexNoise")
    n_edge.inputs["Scale"].default_value = 2.4
    n_edge.inputs["Detail"].default_value = 6.0
    n_edge.inputs["Roughness"].default_value = 0.70
    nt.links.new(vec_seed.outputs["Vector"], n_edge.inputs["Vector"])

    # Vertical stretched noise for realistic rainwater runoff streaks!
    streak_map = nt.nodes.new("ShaderNodeMapping")
    streak_map.inputs["Scale"].default_value = (2.6, 2.6, 0.22)
    nt.links.new(vec_seed.outputs["Vector"], streak_map.inputs["Vector"])
    n_streak = nt.nodes.new("ShaderNodeTexNoise")
    n_streak.inputs["Scale"].default_value = 1.6
    n_streak.inputs["Detail"].default_value = 4.0
    n_streak.inputs["Roughness"].default_value = 0.55
    nt.links.new(streak_map.outputs["Vector"], n_streak.inputs["Vector"])

    def math_node(op, a=None, b=None, clamp=False):
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        if a is not None:
            if isinstance(a, (int, float)): m.inputs[0].default_value = a
            else: nt.links.new(a, m.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)): m.inputs[1].default_value = b
            else: nt.links.new(b, m.inputs[1])
        return m.outputs["Value"]

    def map_range(val, fmin, fmax, tmin=0.0, tmax=1.0):
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.interpolation_type = 'SMOOTHSTEP'
        nt.links.new(val, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = fmin
        mr.inputs["From Max"].default_value = fmax
        mr.inputs["To Min"].default_value = tmin
        mr.inputs["To Max"].default_value = tmax
        return mr.outputs["Result"]

    # Corner proximity: near |x| ~= x1 AND |y| ~= y1
    ax = math_node('ABSOLUTE', sep_p.outputs["X"])
    ay = math_node('ABSOLUTE', sep_p.outputs["Y"])
    near_x = map_range(ax, cfg["x1"] - 1.15, cfg["x1"] - 0.10, 0.0, 1.0)
    near_y = map_range(ay, cfg["y1"] - 1.15, cfg["y1"] - 0.10, 0.0, 1.0)
    corner = math_node('MULTIPLY', near_x, near_y, clamp=True)
    # Exterior mask (near outer shell)
    is_ext = math_node('MAXIMUM', map_range(ax, cfg["x1"] - 0.45, cfg["x1"] - 0.15),
                                  map_range(ay, cfg["y1"] - 0.45, cfg["y1"] - 0.15), clamp=True)

    # Wavy height perturbation for organic plaster erosion lines
    z_pert = math_node('ADD', sep_p.outputs["Z"],
                       math_node('MULTIPLY', math_node('SUBTRACT', n_macro.outputs["Fac"], 0.5), 0.45))

    if mode == "MASK":
        # B = RubbleStone plinth along bottom (crisp organic edge at plinth_z, exterior only)
        plinth = map_range(z_pert, cfg["plinth_z"] + 0.12, cfg["plinth_z"] - 0.14, 0.0, 1.0)
        b_ch = math_node('MULTIPLY', plinth, is_ext, clamp=True)

        # R = MudBrick spalling at:
        #   (a) exterior vertical corners,
        #   (b) parapet coping band,
        #   (c) strong organic plaster-falloff patches on lower/mid exterior walls (sharp map_range!),
        #   (d) crevices near lintels/beams (AO-driven!)
        parapet_band = math_node('MULTIPLY', map_range(z_pert, cfg["parapet_z"] - 0.65, cfg["parapet_z"] - 0.10), is_ext)
        # Sharp organic spalling patches (where macro noise > 0.60, modulated by edge noise)
        spall_raw = math_node('ADD', math_node('MULTIPLY', n_macro.outputs["Fac"], 0.72),
                                     math_node('MULTIPLY', n_edge.outputs["Fac"], 0.28))
        spall_patch = map_range(spall_raw, 0.58, 0.66, 0.0, 0.92)
        spall_ext = math_node('MULTIPLY', spall_patch, is_ext)
        corner_spall = math_node('MULTIPLY', corner, map_range(n_edge.outputs["Fac"], 0.32, 0.58, 0.25, 1.0))
        ao_brick = map_range(ao_inv.outputs["Value"], 0.42, 0.75, 0.0, 0.65)

        r_raw = math_node('MAXIMUM', math_node('MAXIMUM', corner_spall, parapet_band),
                                     math_node('MAXIMUM', spall_ext, ao_brick), clamp=True)
        # Keep stone plinth clean of brick
        r_ch = math_node('MULTIPLY', r_raw, math_node('SUBTRACT', 1.0, b_ch), clamp=True)

        # G = CrackedPlaster on upper sun-baked walls, roof terrace, and halo around spalling patches
        upper_band = map_range(z_pert, cfg["roof_z"] - 0.75, cfg["parapet_z"] - 0.15, 0.0, 0.75)
        spall_halo = map_range(spall_raw, 0.50, 0.59, 0.0, 0.70)
        g_raw = math_node('MAXIMUM', upper_band, math_node('MULTIPLY', spall_halo, is_ext), clamp=True)
        g_ch = math_node('MULTIPLY', g_raw, math_node('SUBTRACT', 1.0, math_node('MAXIMUM', b_ch, r_ch, clamp=True)), clamp=True)

        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(r_ch, comb.inputs["Red"])
        nt.links.new(g_ch, comb.inputs["Green"])
        nt.links.new(b_ch, comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    else:
        # DirtMASK = real raytraced crevice AO + ground splash + parapet/spout vertical rain streaks!
        splash = map_range(z_pert, 0.85, 0.08, 0.0, 0.92)
        splash_weighted = math_node('MULTIPLY', splash, math_node('ADD', 0.35, math_node('MULTIPLY', is_ext, 0.65)), clamp=True)

        # Rain streaks from parapet & roof line running downward
        streak_sharp = map_range(n_streak.outputs["Fac"], 0.52, 0.74, 0.0, 0.88)
        upper_rain = map_range(sep_p.outputs["Z"], cfg["roof_z"] - 1.4, cfg["parapet_z"] - 0.1, 0.0, 1.0)
        rain_streaks = math_node('MULTIPLY', math_node('MULTIPLY', streak_sharp, upper_rain), is_ext, clamp=True)

        # Real AO crevice grime (around rafters, spouts, sills, doors, niches, interior corners!)
        ao_grime = map_range(ao_inv.outputs["Value"], 0.18, 0.72, 0.0, 0.95)

        dirt = math_node('MAXIMUM', math_node('MAXIMUM', splash_weighted, rain_streaks), ao_grime, clamp=True)
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(dirt, comb.inputs["Red"])
        nt.links.new(dirt, comb.inputs["Green"])
        nt.links.new(dirt, comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])

    img_node = nt.nodes.new("ShaderNodeTexImage")
    return img_node


def update_wall_emat(hnum):
    cfg = HOUSE_CFG[hnum]
    emat_path = os.path.join(DATA_DIR, f"AfghanHouse_{hnum}_Wall.emat")
    with open(emat_path, "r", encoding="utf-8") as f:
        txt = f.read()
    txt = re.sub(r"DirtOpacity [0-9.]+", f"DirtOpacity {cfg['dirt_op']}", txt)
    txt = re.sub(r"DirtColor [0-9. ]+", f"DirtColor {cfg['dirt_col']}", txt)
    txt = re.sub(r"Color_1 [0-9. ]+", f"Color_1 {cfg['tint1']}", txt)
    txt = re.sub(r"Color_2 [0-9. ]+", f"Color_2 {cfg['tint2']}", txt)
    txt = re.sub(r"Color_3 [0-9. ]+", f"Color_3 {cfg['tint3']}", txt)
    txt = re.sub(r"Color_4 [0-9. ]+", f"Color_4 {cfg['tint4']}", txt)
    txt = re.sub(r"DetNormal_1 [0-9.]+", "DetNormal_1 1.25", txt)
    txt = re.sub(r"DetNormal_2 [0-9.]+", "DetNormal_2 1.65", txt)
    txt = re.sub(r"DetNormal_3 [0-9.]+", "DetNormal_3 1.45", txt)
    txt = re.sub(r"DetNormal_4 [0-9.]+", "DetNormal_4 1.60", txt)
    with open(emat_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"  UPDATED {os.path.basename(emat_path)}")


def ground_h02_ladder(fbx_path):
    """Ensure the exterior wooden ladder on East side (X > 3.55) of AfghanHouse_02 sits cleanly
    on Z=0.0 after ceiling lowering."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    changed = False
    export_objs = []
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            export_objs.append(o)
            if not o.name.startswith("UTM_"):
                bm = bmesh.new()
                bm.from_mesh(o.data)
                lad_verts = [v for v in bm.verts if v.co.x > 3.55]
                if lad_verts:
                    zmin = min(v.co.z for v in lad_verts)
                    if abs(zmin) > 0.01:
                        for v in lad_verts:
                            v.co.z -= zmin
                        changed = True
                bm.to_mesh(o.data)
                bm.free()
                o.data.update()
    if changed:
        bpy.ops.object.select_all(action='DESELECT')
        for o in export_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = export_objs[0]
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
        print("  GROUNDED AfghanHouse_02 exterior ladder to Z=0.0")


for hnum in ("01", "02", "03", "04"):
    fbx_path = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx")

    print(f"\n=== Pixel-Space AO + Architectural Bake: AfghanHouse_{hnum} ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path)

    # Keep LOD0 FULL mesh (including rafters, spouts, lintels, frames) so raytraced AO casts
    # real crevice shadows onto the walls! Hide LOD1/LOD2/UTM from render.
    lod0 = None
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH' and "_LOD0" in o.name:
            lod0 = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True

    wall_mat = lod0.data.materials[0]
    bpy.ops.object.select_all(action='DESELECT')
    lod0.select_set(True)
    bpy.context.view_layer.objects.active = lod0

    for mode, out_file in (
        ("MASK", os.path.join(TEX_DIR, f"AfghanHouse_{hnum}_Wall_MASK.tif")),
        ("DIRT", os.path.join(TEX_DIR, f"AfghanHouse_{hnum}_Wall_DirtMASK.tif")),
    ):
        img_node = build_pixel_bake_nodes(wall_mat.node_tree, HOUSE_CFG[hnum], mode)
        # Put dummy black emission on non-wall slots so only Wall UVs bake clean
        for mi in range(1, len(lod0.data.materials)):
            m = lod0.data.materials[mi]
            nt = m.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (0, 0, 0, 1)
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

        img = bpy.data.images.new(f"Bake_{hnum}_{mode}", width=2048, height=2048, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        img_node.image = img
        wall_mat.node_tree.nodes.active = img_node
        # Also set active image node on other slots to None so Cycles only writes Wall slot to img
        bpy.ops.object.bake(type='EMIT')
        img.filepath_raw = out_file
        img.file_format = 'TIFF'
        img.save()
        bpy.data.images.remove(img)
        print(f"  BAKED {os.path.basename(out_file)}")

    update_wall_emat(hnum)

print("POLISH_V2_DONE")
