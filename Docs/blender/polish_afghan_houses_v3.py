"""Clean Micro-Detail Weathering Bake v3 for AfghanHouse_01..04:
- ZERO random mid-wall camo blobs!
- Crisp, restrained architectural MASK:
    B = solid RubbleStone plinth along bottom (Z < 0.62 m)
    R = restrained MudBrick erosion strictly at exterior corners & plinth transition edge
    G = subtle CrackedPlaster along sun-baked upper roof lip & roof deck
- Crisp DirtMASK:
    Pure raytraced Cycles AmbientOcclusion (crevice darkening under rafters, sills, doorways, stairs)
    + gentle ground-dust splash at base (Z < 0.45 m), DirtOpacity 0.50-0.58 (clean, never muddy).
- Natural, balanced MatPBRMulti tints & DetNormal (1.15-1.25) so 2K photo-scanned clay/stone/brick
  micro-detail stays sharp at 30-50 cm first-person inspection!

Run headless:
  blender --background --factory-startup --python-exit-code 1 --python Docs/blender/polish_afghan_houses_v3.py
"""
import bpy
import os
import re

ADDON = r"c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HOUSE_DIR = os.path.join(ADDON, "Prefabs", "Structures", "AfghanHouses")
TEX_DIR = os.path.join(HOUSE_DIR, "textures")
DATA_DIR = os.path.join(HOUSE_DIR, "Data")

HOUSE_CFG = {
    "01": {
        "x1": 2.50, "y1": 2.40, "plinth_z": 0.60, "roof_z": 2.38, "parapet_z": 2.62, "seed": 11.3,
        "tint1": "1.00 0.95 0.88 1",
        "tint2": "0.82 0.70 0.58 1",
        "tint3": "0.96 0.90 0.82 1",
        "tint4": "0.86 0.84 0.80 1",
        "dirt_op": "0.54",
        "dirt_col": "0.110 0.075 0.042 1",
    },
    "02": {
        "x1": 3.40, "y1": 3.00, "plinth_z": 0.62, "roof_z": 4.65, "parapet_z": 4.92, "seed": 23.7,
        "tint1": "0.96 0.93 0.88 1",
        "tint2": "0.80 0.70 0.59 1",
        "tint3": "0.93 0.89 0.83 1",
        "tint4": "0.85 0.84 0.82 1",
        "dirt_op": "0.50",
        "dirt_col": "0.115 0.082 0.048 1",
    },
    "03": {
        "x1": 3.93, "y1": 2.70, "plinth_z": 0.70, "roof_z": 2.65, "parapet_z": 2.88, "seed": 37.1,
        "tint1": "0.98 0.90 0.81 1",
        "tint2": "0.78 0.64 0.52 1",
        "tint3": "0.94 0.86 0.77 1",
        "tint4": "0.85 0.82 0.77 1",
        "dirt_op": "0.56",
        "dirt_col": "0.105 0.068 0.038 1",
    },
    "04": {
        "x1": 4.50, "y1": 4.60, "plinth_z": 0.64, "roof_z": 2.52, "parapet_z": 3.36, "seed": 53.9,
        "tint1": "0.94 0.91 0.85 1",
        "tint2": "0.79 0.68 0.56 1",
        "tint3": "0.91 0.87 0.80 1",
        "tint4": "0.84 0.83 0.79 1",
        "dirt_op": "0.52",
        "dirt_col": "0.112 0.078 0.044 1",
    },
}


def build_clean_bake_nodes(nt, cfg, mode):
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.60
    ao_inv = nt.nodes.new("ShaderNodeMath")
    ao_inv.operation = 'SUBTRACT'
    ao_inv.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], ao_inv.inputs[1])

    vec_seed = nt.nodes.new("ShaderNodeVectorMath")
    vec_seed.operation = 'ADD'
    vec_seed.inputs[1].default_value = (cfg["seed"], cfg["seed"] * 0.7, cfg["seed"] * 0.3)
    nt.links.new(geom.outputs["Position"], vec_seed.inputs[0])

    # Gentle high-detail edge perturbation ONLY for organic plaster-to-stone transition line
    n_soft = nt.nodes.new("ShaderNodeTexNoise")
    n_soft.inputs["Scale"].default_value = 1.4
    n_soft.inputs["Detail"].default_value = 5.0
    n_soft.inputs["Roughness"].default_value = 0.60
    nt.links.new(vec_seed.outputs["Vector"], n_soft.inputs["Vector"])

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

    ax = math_node('ABSOLUTE', sep_p.outputs["X"])
    ay = math_node('ABSOLUTE', sep_p.outputs["Y"])
    near_x = map_range(ax, cfg["x1"] - 0.75, cfg["x1"] - 0.08, 0.0, 1.0)
    near_y = map_range(ay, cfg["y1"] - 0.75, cfg["y1"] - 0.08, 0.0, 1.0)
    corner = math_node('MULTIPLY', near_x, near_y, clamp=True)
    is_ext = math_node('MAXIMUM', map_range(ax, cfg["x1"] - 0.42, cfg["x1"] - 0.14),
                                  map_range(ay, cfg["y1"] - 0.42, cfg["y1"] - 0.14), clamp=True)

    # Subtle 12 cm wavy height offset for natural plaster line
    z_pert = math_node('ADD', sep_p.outputs["Z"],
                       math_node('MULTIPLY', math_node('SUBTRACT', n_soft.outputs["Fac"], 0.5), 0.22))

    if mode == "MASK":
        # B = Clean RubbleStone foundation plinth (exterior base only)
        plinth = map_range(z_pert, cfg["plinth_z"] + 0.08, cfg["plinth_z"] - 0.08, 0.0, 1.0)
        b_ch = math_node('MULTIPLY', plinth, is_ext, clamp=True)

        # R = Restrained MudBrick ONLY at exterior corners & thin transition right above plinth (NO mid-wall camo blobs!)
        plinth_band = math_node('MULTIPLY',
                                map_range(z_pert, cfg["plinth_z"] + 0.28, cfg["plinth_z"] + 0.02, 0.0, 0.45),
                                is_ext, clamp=True)
        corner_wear = math_node('MULTIPLY', corner,
                                map_range(n_soft.outputs["Fac"], 0.35, 0.70, 0.10, 0.55), clamp=True)
        r_raw = math_node('MAXIMUM', plinth_band, corner_wear, clamp=True)
        r_ch = math_node('MULTIPLY', r_raw, math_node('SUBTRACT', 1.0, b_ch), clamp=True)

        # G = Subtle CrackedPlaster along upper roof lip / sun-baked parapet only
        upper_band = math_node('MULTIPLY', map_range(z_pert, cfg["roof_z"] - 0.20, cfg["parapet_z"], 0.0, 0.45), is_ext, clamp=True)
        g_ch = math_node('MULTIPLY', upper_band, math_node('SUBTRACT', 1.0, math_node('MAXIMUM', b_ch, r_ch, clamp=True)), clamp=True)

        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(r_ch, comb.inputs["Red"])
        nt.links.new(g_ch, comb.inputs["Green"])
        nt.links.new(b_ch, comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    else:
        # DirtMASK = Clean raytraced crevice AO + gentle ground-dust splash at base
        splash = map_range(z_pert, 0.55, 0.05, 0.0, 0.72)
        splash_w = math_node('MULTIPLY', splash, math_node('ADD', 0.30, math_node('MULTIPLY', is_ext, 0.70)), clamp=True)
        ao_grime = map_range(ao_inv.outputs["Value"], 0.15, 0.70, 0.0, 0.88)
        dirt = math_node('MAXIMUM', splash_w, ao_grime, clamp=True)

        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(dirt, comb.inputs["Red"])
        nt.links.new(dirt, comb.inputs["Green"])
        nt.links.new(dirt, comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])

    return nt.nodes.new("ShaderNodeTexImage")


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
    txt = re.sub(r"DetNormal_1 [0-9.]+", "DetNormal_1 1.15", txt)
    txt = re.sub(r"DetNormal_2 [0-9.]+", "DetNormal_2 1.25", txt)
    txt = re.sub(r"DetNormal_3 [0-9.]+", "DetNormal_3 1.20", txt)
    txt = re.sub(r"DetNormal_4 [0-9.]+", "DetNormal_4 1.30", txt)
    with open(emat_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"  UPDATED {os.path.basename(emat_path)}")


for hnum in ("01", "02", "03", "04"):
    fbx_path = os.path.join(HOUSE_DIR, f"AfghanHouse_{hnum}.fbx")
    print(f"\n=== Clean Micro-Detail Bake v3: AfghanHouse_{hnum} ===")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path)

    lod0 = None
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH' and "_LOD0" in o.name:
            lod0 = o
        else:
            bpy.data.objects.remove(o, do_unlink=True)

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 4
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
        img_node = build_clean_bake_nodes(wall_mat.node_tree, HOUSE_CFG[hnum], mode)
        for mi in range(1, len(lod0.data.materials)):
            m = lod0.data.materials[mi]
            nt = m.node_tree; nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (0, 0, 0, 1)
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

        img = bpy.data.images.new(f"Bake_{hnum}_{mode}", width=2048, height=2048, alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        img_node.image = img
        wall_mat.node_tree.nodes.active = img_node
        bpy.ops.object.bake(type='EMIT')
        img.filepath_raw = out_file
        img.file_format = 'TIFF'
        img.save()
        bpy.data.images.remove(img)
        print(f"  BAKED {os.path.basename(out_file)}")

    update_wall_emat(hnum)

print("POLISH_V3_DONE")
