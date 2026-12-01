"""Blender look-dev material: photo scans, box projected in metres, blended by zone.

TEX_DIR holds the Poly Haven downloads (<id>/diff.jpg, nor_gl.jpg, rough.jpg).
The cliff layers already in the project are reused straight from the addon.
Colours are matched to the Gemini references by scaling each scan's mean.
"""
import bpy, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLIFF = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers")
TEX_DIR = os.path.join(HERE, "_scratch", "tex")


def srgb(r, g, b):
    f = lambda c: (c / 255 / 12.92) if c / 255 <= 0.04045 else (((c / 255 + 0.055) / 1.055) ** 2.4)
    return np.array([f(r), f(g), f(b)])


# name: (diffuse file, tile size in m, target mean colour, how much of the target tint, bump)
LAYERS = {
    "plaster": (os.path.join(TEX_DIR, "clay_plaster", "diff.jpg"), 2.0, srgb(150, 107, 86), 1.0, 0.5),
    "pocked": (os.path.join(TEX_DIR, "brown_mud_dry", "diff.jpg"), 1.6, srgb(134, 90, 72), 1.0, 1.0),
    "stony": (os.path.join(TEX_DIR, "red_mud_stones", "diff.jpg"), 1.8, srgb(142, 98, 79), 0.9, 0.9),
    "strata": (os.path.join(TEX_DIR, "cliff_side", "diff.jpg"), 4.5, srgb(178, 138, 102), 0.85, 1.0),
    "pale": (os.path.join(CLIFF, "CliffLayer_SandstonePale_BCR.tif"), 3.0, srgb(180, 148, 118), 0.8, 0.8),
    "earth": (os.path.join(CLIFF, "CliffLayer_Sand_BCR.tif"), 2.4, srgb(152, 122, 108), 1.0, 0.8),
    "scree": (os.path.join(CLIFF, "CliffLayer_Scree_BCR.tif"), 3.2, srgb(108, 76, 66), 0.9, 1.0),
    "cave": (os.path.join(TEX_DIR, "rock_face", "diff.jpg"), 2.4, srgb(132, 98, 78), 0.9, 1.0),
}


def _image(path):
    img = bpy.data.images.load(path, check_existing=True)
    n = img.size[0] * img.size[1] * img.channels
    a = np.empty(n, np.float32)
    img.pixels.foreach_get(a)
    mean_s = a.reshape(-1, img.channels)[::97, :3]
    mean = np.where(mean_s <= 0.04045, mean_s / 12.92, ((mean_s + 0.055) / 1.055) ** 2.4).mean(0)
    return img, mean


def build():
    mat = bpy.data.materials.get("M_Zohak_preview")
    if mat:
        bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new("M_Zohak_preview")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new = nt.nodes.new
    link = nt.links.new
    geo = new("ShaderNodeNewGeometry")

    def vec_scale(scale, offset=0.0):
        m = new("ShaderNodeMapping")
        m.inputs["Scale"].default_value = (scale,) * 3
        m.inputs["Location"].default_value = (offset, offset * 1.7, offset * 0.6)
        link(geo.outputs["Position"], m.inputs["Vector"])
        return m.outputs["Vector"]

    def mix(a, b, fac, kind="MIX"):
        n = new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = kind
        n.clamp_factor = True
        for sock, val in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(val, (int, float)):
                sock.default_value = val
            elif isinstance(val, tuple):
                sock.default_value = val
            else:
                link(val, sock)
        return n.outputs[2]

    def noise(scale, lo, hi, offset=0.0):
        t = new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = 1.0
        t.inputs["Detail"].default_value = 5.0
        t.inputs["Roughness"].default_value = 0.62
        link(vec_scale(scale, offset), t.inputs["Vector"])
        r = new("ShaderNodeMapRange")
        r.inputs["From Min"].default_value = lo
        r.inputs["From Max"].default_value = hi
        link(t.outputs["Fac"], r.inputs["Value"])
        return r.outputs["Result"]

    layer = {}
    for i, (name, (path, tile, target, strength, bump)) in enumerate(LAYERS.items()):
        img, mean = _image(path)
        t = new("ShaderNodeTexImage")
        t.image = img
        t.projection = "BOX"
        t.projection_blend = 0.25
        link(vec_scale(1.0 / tile, i * 0.37), t.inputs["Vector"])
        gain = 1 + strength * (target / np.maximum(mean, 1e-3) - 1)
        layer[name] = (mix(t.outputs["Color"], (*gain.tolist(), 1.0), 1.0, "MULTIPLY"), t.outputs["Color"], bump)

    zone = new("ShaderNodeAttribute")
    zone.attribute_name = "zone"
    sep = new("ShaderNodeSeparateColor")
    link(zone.outputs["Color"], sep.inputs["Color"])
    w_mud, w_rock, w_carved = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    sepn = new("ShaderNodeSeparateXYZ")
    link(geo.outputs["True Normal"], sepn.inputs[0])
    flat = new("ShaderNodeMapRange")
    flat.inputs["From Min"].default_value = 0.55
    flat.inputs["From Max"].default_value = 0.85
    link(sepn.outputs["Z"], flat.inputs["Value"])
    flat = flat.outputs["Result"]

    def blend_pair(a, b, fac):
        return mix(layer[a][0], layer[b][0], fac), mix(layer[a][1], layer[b][1], fac)

    mud_col, mud_h = blend_pair("plaster", "pocked", noise(0.28, 0.36, 0.5, 3.0))
    patch = noise(0.17, 0.62, 0.68, 9.0)
    mud_col, mud_h = mix(mud_col, layer["stony"][0], patch), mix(mud_h, layer["stony"][1], patch)

    rock_col, rock_h = blend_pair("strata", "pale", noise(0.14, 0.44, 0.58, 5.0))
    ledge = new("ShaderNodeMath")
    ledge.operation = "MULTIPLY"
    ledge.inputs[1].default_value = 0.75
    link(flat, ledge.inputs[0])
    dust = ledge.outputs[0]
    rock_col, rock_h = mix(rock_col, layer["earth"][0], dust), mix(rock_h, layer["earth"][1], dust)

    ground_col, ground_h = blend_pair("earth", "scree", noise(0.16, 0.45, 0.55, 13.0))
    gravel = noise(0.55, 0.42, 0.55, 31.0)
    ground_col, ground_h = mix(ground_col, layer["stony"][0], gravel), mix(ground_h, layer["stony"][1], gravel)
    slope = new("ShaderNodeMapRange")
    slope.inputs["From Min"].default_value = 0.75
    slope.inputs["From Max"].default_value = 0.35
    link(sepn.outputs["Z"], slope.inputs["Value"])
    ground_col = mix(ground_col, layer["stony"][0], slope.outputs["Result"])
    ground_h = mix(ground_h, layer["stony"][1], slope.outputs["Result"])

    col = mix(ground_col, rock_col, w_rock)
    hgt = mix(ground_h, rock_h, w_rock)
    col = mix(col, mud_col, w_mud)
    hgt = mix(hgt, mud_h, w_mud)
    cave_col, cave_h = blend_pair("cave", "earth", flat)
    col = mix(col, cave_col, w_carved)
    hgt = mix(hgt, cave_h, w_carved)

    # large scale colour drift so no stretch of wall looks like the next
    drift = mix((0.80, 0.74, 0.72, 1.0), (1.16, 1.12, 1.08, 1.0), noise(0.09, 0.35, 0.68, 21.0))
    col = mix(col, drift, 1.0, "MULTIPLY")
    # rain streaks on the mud walls
    streak = new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value = 1.0
    streak.inputs["Detail"].default_value = 4.0
    m = new("ShaderNodeMapping")
    m.inputs["Scale"].default_value = (1.1, 1.1, 0.09)
    link(geo.outputs["Position"], m.inputs["Vector"])
    link(m.outputs["Vector"], streak.inputs["Vector"])
    sr = new("ShaderNodeMapRange")
    sr.inputs["From Min"].default_value = 0.52
    sr.inputs["From Max"].default_value = 0.68
    link(streak.outputs["Fac"], sr.inputs["Value"])
    fac = new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    link(sr.outputs["Result"], fac.inputs[0])
    link(w_mud, fac.inputs[1])
    col = mix(col, mix(col, (0.62, 0.55, 0.52, 1.0), 1.0, "MULTIPLY"), fac.outputs[0])

    # cavities, doorways and tunnels: stands in for the baked occlusion map
    ao = new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 2.2
    ao.samples = 16
    occ = new("ShaderNodeMapRange")
    occ.inputs["From Min"].default_value = 0.15
    occ.inputs["From Max"].default_value = 0.95
    occ.inputs["To Min"].default_value = 0.28
    link(ao.outputs["AO"], occ.inputs["Value"])
    col = mix(col, mix((0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0, 1.0), occ.outputs["Result"]), 1.0, "MULTIPLY")

    bsdf = new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.93
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    link(col, bsdf.inputs["Base Color"])
    bw = new("ShaderNodeRGBToBW")
    link(hgt, bw.inputs["Color"])
    bump = new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.065
    link(bw.outputs["Val"], bump.inputs["Height"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    out = new("ShaderNodeOutputMaterial")
    link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign(obj):
    mat = bpy.data.materials.get("M_Zohak_preview") or build()
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def lights():
    """Late morning sun plus a neutral sky, like the grey-backdrop references."""
    scene = bpy.context.scene
    sun = bpy.data.objects.get("LGT_sun")
    if not sun:
        sun = bpy.data.objects.new("LGT_sun", bpy.data.lights.new("LGT_sun", "SUN"))
        scene.collection.objects.link(sun)
    sun.data.energy = 4.2
    sun.data.color = (1.0, 0.95, 0.88)
    sun.data.angle = 0.02
    sun.rotation_euler = (0.92, 0.0, -0.85)
    world = bpy.data.worlds.get("W_zohak") or bpy.data.worlds.new("W_zohak")
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.42, 0.47, 0.55, 1)
    bg.inputs["Strength"].default_value = 0.6
    scene.world = world
    return sun
