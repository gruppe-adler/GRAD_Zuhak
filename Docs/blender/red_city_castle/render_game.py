"""Renders the game meshes with an imitation of the engine materials.

    blender --background --factory-startup --python render_game.py -- <views...>

Reads _scratch/game.blend plus the textures that build_game.py and write_wb.py
wrote, so what is shown is the shipped data: tiled layers, mask, dirt, global
normal and occlusion. Writes previews/game_<view>.png.
"""
import bpy, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path).read(), path, "exec"), ns)
    return ns


ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
NAME = "ZohakCastle_01"
DEST = os.path.join(ADDON, "Prefabs", "Structures", NAME)
CLIFF = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Layers")
PIVOT_Z = 2.2


def image(path, data=False):
    img = bpy.data.images.load(path, check_existing=True)
    if data:
        img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    return img


def layer_files(name, layers):
    kind, key = layers[name][0].split(":")
    stem = (os.path.join(ADDON, *key.split("/")) if kind == "ref"
            else os.path.join(DEST, "_Layers", "ZohakLayer_%s" % name))
    return stem + "_BCR.tif", stem + "_NMO.tif"


def material(section, kind, metres, kinds, layers):
    stem = "%s_%s_%s" % (NAME, section, kind)
    mat = bpy.data.materials.new("R_" + stem)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    uv = new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    def tex(path, scale, data):
        t = new("ShaderNodeTexImage")
        t.image = image(path, data)
        m = new("ShaderNodeMapping")
        m.inputs["Scale"].default_value = (scale, scale, 1)
        link(uv.outputs["UV"], m.inputs["Vector"])
        link(m.outputs["Vector"], t.inputs["Vector"])
        return t

    def math(op, a, b=None):
        n = new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]

    def mix(a, b, fac, blend="MIX"):
        n = new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        n.clamp_factor = True
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float, tuple)):
                sock.default_value = v
            else:
                link(v, sock)
        return n.outputs[2]

    def split(socket):
        n = new("ShaderNodeSeparateColor")
        link(socket, n.inputs["Color"])
        return n.outputs

    mask = split(tex(os.path.join(DEST, stem + "_MASK.tif"), 1, True).outputs["Color"])
    dirt = split(tex(os.path.join(DEST, stem + "_DirtMASK.tif"), 1, True).outputs["Color"])[0]
    names, dirt_colour, opacity = kinds[kind]
    colour = rough = nx = ny = None
    for i, (name, tint) in enumerate(names):
        tiling = metres / layers[name][1]
        bcr_path, nmo_path = layer_files(name, layers)
        bcr = tex(bcr_path, tiling, False)
        tinted = mix(bcr.outputs["Color"], (*tint, 1.0), 1.0, "MULTIPLY")
        nmo = split(tex(nmo_path, tiling, True).outputs["Color"])
        r = bcr.outputs["Alpha"]
        x = math("SUBTRACT", math("MULTIPLY", nmo[0], 2.0), 1.0)
        y = math("SUBTRACT", 1.0, math("MULTIPLY", nmo[1], 2.0))     # DirectX green back to OpenGL
        if i == 0:
            colour, rough, nx, ny = tinted, r, x, y
        else:
            w = mask[i - 1]
            colour = mix(colour, tinted, w)
            lerp = lambda a, b: math("ADD", a, math("MULTIPLY", math("SUBTRACT", b, a), w))
            rough, nx, ny = lerp(rough, r), lerp(nx, x), lerp(ny, y)
    amount = math("MINIMUM", math("MULTIPLY", dirt, opacity), 1.0)
    colour = mix(colour, (*dirt_colour, 1.0), amount)

    glob = tex(os.path.join(DEST, stem + "_NMO.tif"), 1, True)
    g = split(glob.outputs["Color"])
    ao = glob.outputs["Alpha"]
    gx = math("SUBTRACT", math("MULTIPLY", g[0], 2.0), 1.0)
    gy = math("SUBTRACT", 1.0, math("MULTIPLY", g[1], 2.0))
    tx = math("ADD", gx, math("MULTIPLY", nx, 0.9))
    ty = math("ADD", gy, math("MULTIPLY", ny, 0.9))
    gz = math("SQRT", math("MAXIMUM", math("SUBTRACT", 1.0, math("ADD", math("MULTIPLY", gx, gx), math("MULTIPLY", gy, gy))), 0.04))
    comb = new("ShaderNodeCombineColor")
    link(math("ADD", math("MULTIPLY", tx, 0.5), 0.5), comb.inputs[0])
    link(math("ADD", math("MULTIPLY", ty, 0.5), 0.5), comb.inputs[1])
    link(math("ADD", math("MULTIPLY", gz, 0.5), 0.5), comb.inputs[2])
    normal = new("ShaderNodeNormalMap")
    normal.uv_map = "UVMap"
    link(comb.outputs["Color"], normal.inputs["Color"])

    shade = math("ADD", math("MULTIPLY", ao, 0.65), 0.35)
    colour = mix((0.0, 0.0, 0.0, 1.0), colour, shade)
    bsdf = new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    link(colour, bsdf.inputs["Base Color"])
    link(rough, bsdf.inputs["Roughness"])
    link(normal.outputs["Normal"], bsdf.inputs["Normal"])
    out = new("ShaderNodeOutputMaterial")
    link(bsdf.outputs["BSDF"], out.inputs["Surface"])
    debug = os.environ.get("ZOHAK_DEBUG")
    if debug:
        flat = new("ShaderNodeEmission")
        source = {"albedo": colour, "ao": ao, "gnormal": glob.outputs["Color"]}.get(debug)
        if debug == "mask":
            source = tex(os.path.join(DEST, stem + "_MASK.tif"), 1, True).outputs["Color"]
        if debug == "id":
            n = new("ShaderNodeRGB")
            tint = {"Wall": (0.8, 0.2, 0.1), "Ground": (0.2, 0.6, 0.15), "Cave": (0.15, 0.25, 0.8)}[kind]
            n.outputs[0].default_value = (*tint, 1)
            source = n.outputs[0]
        link(source, flat.inputs["Color"])
        link(flat.outputs["Emission"], out.inputs["Surface"])
    return mat


def main(views):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))
    # the layer table lives in write_wb.py; read it without running that script
    source = open(os.path.join(HERE, "write_wb.py")).read()
    start, end = source.index("CLIFF_L = "), source.index("guid_file =")
    table = {}
    exec(source[start:end], table)
    layers, kinds = table["LAYERS"], table["KINDS"]
    report = json.load(open(os.path.join(HERE, "_scratch", "game_report.json")))["sections"]
    objects = []
    for section, parts in report.items():
        for kind, stats in parts.items():
            ob = bpy.data.objects["P_%s_%s" % (section, kind)]
            ob.data.materials[0] = material(section, kind, stats["metres_per_uv"], kinds, layers)
            objects.append(ob)
    scene = bpy.context.scene
    for o in scene.objects:
        o.hide_render = o not in objects
        o.hide_set(o not in objects)
    # light and cameras as in the sculpt previews, moved to the engine pivot
    sculpt = load("render_textured.py")
    look = load("preview_material.py")
    sun = look["lights"]()
    cam = bpy.data.objects.new("CAM_view", bpy.data.cameras.new("CAM_view"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform = "AgX"
    from mathutils import Vector
    from math import pi
    for name in views:
        eye, target, lens = sculpt["VIEWS"][name]
        eye, target = Vector(eye) - Vector((0, 0, PIVOT_Z)), Vector(target) - Vector((0, 0, PIVOT_Z))
        cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, 0.03, 1000
        cam.location = eye
        cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = (0.92, 0.0, -0.85 + (pi if eye.y > target.y else 0.0))
        wide = name in ("front", "rear", "west")
        scene.render.resolution_x, scene.render.resolution_y = (1920, 900) if wide else (1600, 900)
        prefix = os.environ.get("ZOHAK_DEBUG", "game")
        scene.render.filepath = os.path.join(HERE, "_scratch" if os.environ.get("ZOHAK_DEBUG") else "previews", "%s_%s.png" % (prefix, name))
        bpy.ops.render.render(write_still=True)
        print("rendered", name, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
