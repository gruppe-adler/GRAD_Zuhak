"""360 degree views from the user's marker barrels.

    blender --background --factory-startup --python diag_markers.py -- probe|look|id [marker ...]

probe: what the probe volumes of volumes.json darken (red tint where the sky
       does not reach is irrelevant: black = fully inside a volume, grey = fade).
look:  the shipped materials, lit evenly, to see seams and stretched textures.
id:    material kind per face (Wall red, Ground green, Cave blue).
Writes _scratch/diag/<mode>_<marker>.png.
"""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_scratch", "diag")
PIVOT_Z = 2.2


def load(name):
    path = os.path.join(HERE, name)
    ns = {"__file__": path, "__name__": "x"}
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
    return ns


def weights(points, boxes):
    """Assumed engine blend: max over volumes of depth below the nearest face / lerp."""
    w = np.zeros(len(points))
    for centre, axes, half, lerp in boxes:
        depth = np.min(half - np.abs((points - centre) @ axes.T), axis=1)
        w = np.maximum(w, np.where(depth > 0, 1.0 if lerp == 0 else np.clip(depth / lerp, 0, 1), 0.0))
    return w


def volume_boxes():
    out, seen = [], set()
    for section in json.load(open(os.path.join(HERE, "volumes.json")))["sections"].values():
        for b in section["boxes"]:
            key = (tuple(b["center"]), tuple(b["size"]))
            if key not in seen:
                seen.add(key)
                out.append((np.array(b["center"]), np.array(b["axes"]), np.array(b["size"]) / 2, b["lerp"] / 100))
    return out


def flat_material(name, attribute=None, colour=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    # simple form shading so the geometry stays readable
    geo = new("ShaderNodeNewGeometry")
    dot = new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.35, -0.5, 0.8)
    link(geo.outputs["Normal"], dot.inputs[0])
    shade = new("ShaderNodeMapRange")
    shade.inputs["From Min"].default_value = -1
    shade.inputs["To Min"].default_value = 0.35
    link(dot.outputs["Value"], shade.inputs["Value"])
    mul = new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    if attribute:
        a = new("ShaderNodeAttribute")
        a.attribute_name = attribute
        link(a.outputs["Color"], mul.inputs[0])
    else:
        mul.inputs[0].default_value = colour
    link(shade.outputs["Result"], mul.inputs["Scale"])
    em = new("ShaderNodeEmission")
    link(mul.outputs["Vector"], em.inputs["Color"])
    out = new("ShaderNodeOutputMaterial")
    link(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def main(mode, wanted):
    markers = dict(load("markers.py")["MARKERS"])
    if os.environ.get("TOUR"):                     # self review: the middle of every passage
        plan = load("tunnel_plan.py")
        markers = {"e%02d_%s_%s" % (i, a, b): tuple((plan["NODES"][a][0][k] + plan["NODES"][b][0][k]) / 2 for k in range(3))
                   for i, (a, b, *_) in enumerate(plan["EDGES"])}
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "_scratch", "game.blend"))
    objects = [o for o in bpy.data.objects if o.name.startswith("P_")]
    scene = bpy.context.scene
    for o in scene.objects:
        o.hide_render = o not in objects
        o.hide_set(o not in objects)

    if mode == "probe":
        boxes = volume_boxes()
        mat = flat_material("probe", attribute="probe")
        for o in objects:
            me = o.data
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            w = weights(co.reshape(-1, 3).astype(np.float64), boxes)
            lit = np.array([0.55, 0.30, 0.20])
            rgba = np.ones((len(w), 4), np.float32)
            rgba[:, :3] = lit * (1 - w)[:, None]
            attr = me.color_attributes.new("probe", "FLOAT_COLOR", "POINT")
            attr.data.foreach_set("color", rgba.ravel())
            me.materials[0] = mat
    elif mode == "id":
        tints = {"Wall": (0.8, 0.2, 0.1), "Ground": (0.25, 0.6, 0.15), "Cave": (0.15, 0.25, 0.85)}
        mats = {k: flat_material("id_" + k, colour=v) for k, v in tints.items()}
        for o in objects:
            o.data.materials[0] = mats[o.name.rsplit("_", 1)[1]]
    else:
        game = load("render_game.py")
        source = open(os.path.join(HERE, "write_wb.py"), encoding="utf-8").read()
        table = {}
        exec(source[source.index("CLIFF_L = "):source.index("guid_file =")], table)
        report = json.load(open(os.path.join(HERE, "_scratch", "game_report.json")))["sections"]
        for o in objects:
            _, section, kind = o.name.split("_")
            o.data.materials[0] = game["material"](section, kind, report[section][kind]["metres_per_uv"],
                                                   table["KINDS"], table["LAYERS"])
        world = bpy.data.worlds.new("w")
        world.use_nodes = True
        bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs["Color"].default_value = (0.8, 0.85, 0.95, 1)
        bg.inputs["Strength"].default_value = 0.5
        scene.world = world

    cam = bpy.data.objects.new("pano", bpy.data.cameras.new("pano"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "PANO"
    cam.data.panorama_type = "EQUIRECTANGULAR"
    cam.data.clip_start = 0.05
    cam.rotation_euler = (math.radians(90), 0, 0)
    lamp = bpy.data.objects.new("head", bpy.data.lights.new("head", "POINT"))
    scene.collection.objects.link(lamp)
    G = load("build_game.py")
    scene.render.engine = "CYCLES"
    G["gpu"]()
    scene.cycles.samples = 8 if mode != "look" else 48
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 1800, 700
    os.makedirs(OUT, exist_ok=True)
    for name, p in markers.items():
        if wanted and name not in wanted:
            continue
        # eye height above the barrel, but stay below whatever ceiling is there
        base = Vector((p[0], p[1], p[2] - PIVOT_Z))
        height = 1.45
        for o in objects:
            hit, point, *_ = o.ray_cast(base + Vector((0, 0, 0.35)), Vector((0, 0, 1)), distance=2.0)
            if hit:
                height = min(height, max(point.z - base.z - 0.25, 0.4))
        eye = base + Vector((0, 0, height))
        cam.location = eye
        lamp.location = eye + Vector((0, 0, 0.3))
        lamp.data.energy = 90 if mode == "look" else 0
        scene.render.filepath = os.path.join(OUT, "%s_%s.png" % (mode, name))
        # only the middle band of the sphere: floor to ceiling
        cam.data.latitude_min, cam.data.latitude_max = math.radians(-55), math.radians(45)
        bpy.ops.render.render(write_still=True)
        print("rendered", name, flush=True)


args = sys.argv[sys.argv.index("--") + 1:]
main(args[0], args[1:])
