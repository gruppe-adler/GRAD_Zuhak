"""The gate lintel's sawn ends, close up (30-50 cm) and from the front, with the real timber textures.

  blender -b --factory-startup --python-exit-code 1 -P render_gate_ends.py -- <tex dir> <out dir> [--no-end-slot]

<tex dir> holds DirtWallLayer_Wood_{BCR,NMO}.tif and DirtWallLayer_WoodEnd_{BCR,NMO}.tif (staging/dirt_walls/tex).
Writes ends_overview.png, ends_left.png, ends_right.png and ends_low.png (a view from below, along the underside).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_frame

args = sys.argv[sys.argv.index("--") + 1:]
TEX, OUT = args[0], args[1]
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"


def material(name, bcr, nmo):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def image(path, colour):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path)
        n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        n.image.alpha_mode = "CHANNEL_PACKED"
        return n
    a, b = image(os.path.join(TEX, bcr), True), image(os.path.join(TEX, nmo), False)
    nt.links.new(a.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(a.outputs["Alpha"], bsdf.inputs["Roughness"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(b.outputs["Color"], sep.inputs["Color"])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], comb.inputs["Green"])
    comb.inputs["Blue"].default_value = 1.0
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(comb.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


side = material("side", "DirtWallLayer_Wood_BCR.tif", "DirtWallLayer_Wood_NMO.tif")
end = material("end", "DirtWallLayer_WoodEnd_BCR.tif", "DirtWallLayer_WoodEnd_NMO.tif")
iron = bpy.data.materials.new("iron")

o = gate_frame.lintel("lintel", 0)
me = o.data
for i, m in enumerate((side, end, iron)):    # slot 0 side grain, slot 1 the end grain (lintel(.., 0) puts its ends in slot 1)
    me.materials[i] = m                      # (clear() would reset every face to slot 0)
if "--no-end-slot" in args:
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
print("lintel tris", len(me.polygons), "end faces", sum(1 for p in me.polygons if p.material_index == 1))

world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.55, 0.62, 0.72, 1)
bg.inputs["Strength"].default_value = 0.9
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.0
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
sc.collection.objects.link(sun)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 1400, 900


def shot(name, eye, target, lens=35):
    cam.data.lens = lens
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


z = gate_frame.LINTEL_UNDER + 0.078
shot("ends_overview.png", (0.0, -3.4, z + 0.4), (0.0, 0.0, z), 40)
shot("ends_left.png", (-1.45, -0.42, z + 0.05), (-1.11, 0.0, z), 35)         # about 45 cm from the end face, a little off-axis
shot("ends_right.png", (1.40, -0.40, z - 0.12), (1.07, 0.0, z), 35)
shot("ends_low.png", (-1.0, -0.6, z - 0.55), (-1.11, 0.0, z), 35)
