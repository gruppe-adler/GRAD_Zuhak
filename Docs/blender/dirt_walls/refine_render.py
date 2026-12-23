"""Dirt walls: render engine FBX files laid end to end as GZ_DirtWallTool places them, with a stand-in for MatPBRMulti.

  blender -b --factory-startup --python-exit-code 1 -P refine_render.py -- <config.json>

config: {"fbx": dir, "maps": dir, "export": export.json, "tex": layer dir, "chain": ["LongL", "ShortBR*", ...],
         "overlap": 0.5, "lod": 0, "clay": false, "tint": false, "out": prefix,
         "views": [["front"] or [name, [cam xyz], [target xyz], lens mm] ...], "res": [w, h]}
A name with * is that piece turned half round. A view may give "J<n>" as target x: the middle of joint n.
Uses what the engine gets (the FBX, its UVs, the maps and tilings of export.json), not the working blends.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CFG = json.load(open(sys.argv[sys.argv.index("--") + 1]))
EXPORT = json.load(open(CFG["export"]))
STONE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Prefabs", "Rocks",
                                      "Cliffs", "_Layers", "CliffLayer_StoneDark_NMO.tif"))
DET = CFG.get("det", (0.6, 0.6, 1.0, 1.0))
FACE, BROKEN = ("Mud", "Plates", "Stone", "Straw"), ("Broken", None, "Stone", "Straw")


def gpu(sc):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            return


def material(key, broken):
    name = f"R_{key}_{'B' if broken else 'F'}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, bsdf = N("ShaderNodeOutputMaterial"), N("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs[0], out.inputs[0])
    bsdf.inputs["Specular IOR Level"].default_value = 0.3
    uv = N("ShaderNodeUVMap")

    def tex(path, linear, vec):
        t = N("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        t.image.alpha_mode = "CHANNEL_PACKED"
        if linear:
            t.image.colorspace_settings.name = "Non-Color"
        L(vec, t.inputs[0])
        return t

    def mix(a, b, f):
        m = N("ShaderNodeMix")
        m.data_type = "RGBA"
        L(f, m.inputs["Factor"])
        L(a, m.inputs[6])
        L(b, m.inputs[7])
        return m.outputs[2]

    def vm(op, a, b):
        n = N("ShaderNodeVectorMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, tuple):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def tilt(sock, s=1.0):                     # DirectX normal xy to a tilt around 0
        return vm("MULTIPLY", vm("SUBTRACT", sock, (0.5, 0.5, 0.0)), (s, -s, 0.0))

    M = CFG["maps"]
    if CFG.get("clay"):
        bsdf.inputs["Base Color"].default_value = (0.45, 0.42, 0.38, 1)
        bsdf.inputs["Roughness"].default_value = 0.9
        total = tilt(tex(f"{M}/DirtWall_{key}_NMO.tif", True, uv.outputs[0]).outputs["Color"])
    else:
        tile = {**EXPORT["tile_m"], **EXPORT["models"][key].get("tile_m", {})}
        atlas = EXPORT["models"][key]["atlas_m"]
        sep = N("ShaderNodeSeparateColor")
        L(tex(f"{M}/DirtWall_{key}_MASK.tif", True, uv.outputs[0]).outputs["Color"], sep.inputs[0])
        col = rough = nor = None
        for i, layer in enumerate(BROKEN if broken else FACE):
            if layer is None:
                continue
            mp = N("ShaderNodeMapping")
            k = atlas / tile[layer]
            mp.inputs["Scale"].default_value = (k, k, 1)
            # the engine counts V from the top: same phase as there for whole tilings, and a fixed shift otherwise
            mp.inputs["Location"].default_value = (0, -k, 0)
            L(uv.outputs[0], mp.inputs[0])
            b = tex(f"{CFG['tex']}/DirtWallLayer_{layer}_BCR.tif", False, mp.outputs[0])
            n = tex(STONE if layer == "Stone" else f"{CFG['tex']}/DirtWallLayer_{layer}_NMO.tif", True, mp.outputs[0])
            nt_ = tilt(n.outputs["Color"], DET[i])
            if col is None:
                col, rough, nor = b.outputs["Color"], b.outputs["Alpha"], nt_
            else:
                f = sep.outputs[i - 1]
                col, rough, nor = mix(col, b.outputs["Color"], f), mix(rough, b.outputs["Alpha"], f), mix(nor, nt_, f)
        glob = tex(f"{M}/DirtWall_{key}_NMO.tif", True, uv.outputs[0])
        dsep = N("ShaderNodeSeparateColor")
        L(tex(f"{M}/DirtWall_{key}_DIRT.tif", True, uv.outputs[0]).outputs["Color"], dsep.inputs[0])
        amt = N("ShaderNodeMath")
        amt.operation = "MULTIPLY"
        amt.inputs[1].default_value = EXPORT["dirt_opacity"]
        L(dsep.outputs[0], amt.inputs[0])
        grime = N("ShaderNodeRGB")
        grime.outputs[0].default_value = (*EXPORT["dirt_color"], 1)
        col = mix(col, grime.outputs[0], amt.outputs[0])
        occ = N("ShaderNodeMapRange")
        occ.inputs["To Min"].default_value = 0.45
        L(glob.outputs["Alpha"], occ.inputs["Value"])
        L(vm("MULTIPLY", col, occ.outputs[0]), bsdf.inputs["Base Color"])
        L(rough, bsdf.inputs["Roughness"])
        total = vm("ADD", tilt(glob.outputs["Color"]), nor)
    nm = N("ShaderNodeNormalMap")
    L(vm("ADD", total, (0.5, 0.5, 1.0)), nm.inputs["Color"])
    L(nm.outputs[0], bsdf.inputs["Normal"])
    return mat


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = CFG.get("samples", 48)
sc.cycles.use_denoising = True
gpu(sc)
sc.view_settings.view_transform = "Standard"
sc.view_settings.exposure = CFG.get("exposure", 0.0)
w = sc.world = bpy.data.worlds.new("w")
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.36, 0.45, 0.62, 1)
bg.inputs["Strength"].default_value = 0.75
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.color, sun.data.angle = 3.6, (1.0, 0.94, 0.85), math.radians(0.6)
sun.rotation_euler = [math.radians(a) for a in CFG.get("sun", (58, 0, -30))]
sc.collection.objects.link(sun)
bpy.ops.mesh.primitive_plane_add(size=300)
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
gb.inputs["Base Color"].default_value = (0.24, 0.17, 0.105, 1)
gb.inputs["Roughness"].default_value = 1
bpy.context.object.data.materials.append(gm)

loaded, x, joints = {}, 0.0, []
lod = CFG.get("lod", 0)
for i, name in enumerate(CFG["chain"]):
    turned, key = name.endswith("*"), name.rstrip("*")
    if key not in loaded:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=f"{CFG['fbx']}/DirtWall_01_{key}.fbx")
        new = [o for o in bpy.data.objects if o not in before]
        o = next(o for o in new if o.name.split(".")[0].endswith(f"_LOD{lod}"))
        o.data.transform(o.matrix_world)
        for j, m in enumerate(o.data.materials):
            kind = m.name.split(".")[0].split("_")[-1].rstrip("0123456789")
            if kind in ("Mud", "Broken"):
                o.data.materials[j] = material(key, kind == "Broken")
        loaded[key] = o.data
        for q in new:
            bpy.data.objects.remove(q)
    body = EXPORT["models"][key]["body_m"] if "body_m" in EXPORT["models"][key] else EXPORT["models"][key.split("_")[0]]["body_m"]
    ob = bpy.data.objects.new(f"{i}_{name}", loaded[key])
    sc.collection.objects.link(ob)
    ob.matrix_world = Matrix.Translation((x + body, 0, 0)) @ Matrix.Rotation(math.pi, 4, "Z") if turned else Matrix.Translation((x, 0, 0))
    overlap = CFG.get("overlap", 0.5)
    x += body - overlap
    joints.append(x + overlap / 2)
total = x + CFG.get("overlap", 0.5)
print("[R] total", round(total, 2), "joints", [round(j, 2) for j in joints], flush=True)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
for view in CFG["views"]:
    name = view[0]
    if name in ("front", "back"):
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = total + 0.4
        s = -1 if name == "front" else 1
        cam.location = (total / 2, 20 * s, 1.35)
        cam.rotation_euler = (math.radians(90), 0, 0 if s < 0 else math.pi)
        sc.render.resolution_x = 2400
        sc.render.resolution_y = int(2400 * 3.1 / (total + 0.4))
    else:
        def point(p):
            return Vector([joints[int(c[1:])] if isinstance(c, str) and "+" not in c else
                           joints[int(c[1:].split("+")[0])] + float(c.split("+")[1]) if isinstance(c, str) else c for c in p])
        cam.data.type = "PERSP"
        cam.data.clip_start = 0.02
        cam.data.lens = view[3]
        cam.location = point(view[1])
        cam.rotation_euler = (point(view[2]) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = CFG.get("res", (1600, 1000))
    sc.render.filepath = f"{CFG['out']}_{name}.png"
    bpy.ops.render.render(write_still=True)
print("[R] done", flush=True)
