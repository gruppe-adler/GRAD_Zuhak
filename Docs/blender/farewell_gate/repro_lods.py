"""Reproduce the in-game look of the gate per LOD: import the exported FBX, textured plaque slot, render from the road.

    blender --background --factory-startup --python repro_lods.py

Writes _scratch/repro/lod<N>_overview.png and lod<N>_arch.png (and prints per-LOD arch strip triangle counts).
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "_scratch", "repro")
os.makedirs(OUT, exist_ok=True)
FBX = os.environ.get("GATE_FBX") or os.path.join(HERE, "_scratch", "export", "FarewellGate_01.fbx")
TEX = os.environ.get("GATE_TEX") or os.path.join(HERE, "_scratch", "tex_out", "FarewellGate_01_Plaques_BCR.tif")
LODS = [int(v) for v in os.environ.get("LODS", "0,1,2").split(",")]
DIST = float(os.environ.get("DIST", "24"))                  # camera distance from the gate (m)
CLIP = (float(os.environ.get("CLIP_START", "0.1")), float(os.environ.get("CLIP_END", "1000")))   # a tiny near clip reproduces coarse game depth
TAG = os.environ.get("TAG", "")

bpy.ops.wm.read_factory_settings(use_empty=True)
if hasattr(bpy.ops.wm, "fbx_import"):
    bpy.ops.wm.fbx_import(filepath=FBX)
else:
    bpy.ops.import_scene.fbx(filepath=FBX)

lod_objs = {}
for ob in bpy.data.objects:
    if ob.type == "MESH" and "_LOD" in ob.name:
        lod_objs[int(ob.name.rsplit("LOD", 1)[1])] = ob
print("imported LODs:", sorted(lod_objs), "colliders:", [o.name for o in bpy.data.objects if o.name.startswith(("UTM", "UCX"))])

# --- materials: plaque slot gets the real atlas, the rest flat colours
img = bpy.data.images.load(TEX)
img.colorspace_settings.name = "sRGB"
flat = {"Brick": (0.62, 0.34, 0.24), "Plinth": (0.65, 0.66, 0.68), "Trim": (0.80, 0.80, 0.78), "TrimB": (0.80, 0.80, 0.78),
        "WoodYellow": (0.7, 0.55, 0.1), "Glass": (0.15, 0.25, 0.4), "Metal": (0.5, 0.5, 0.52)}
for m in bpy.data.materials:
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    key = m.name.split("FarewellGate_01_")[-1].split(".")[0]
    if key == "Plaques":
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = "Linear"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.7
    else:
        bsdf.inputs["Base Color"].default_value = (*flat.get(key, (0.6, 0.6, 0.6)), 1.0)

# --- ground, light, camera
scene = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -0.35))
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 4.0
sun_ob = bpy.data.objects.new("sun", sun)
sun_ob.rotation_euler = (math.radians(50), 0, math.radians(-25))
scene.collection.objects.link(sun_ob)
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.62, 0.85, 1.0)
scene.world = world
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 1753, 925
scene.view_settings.view_transform = "Standard"
cam_d = bpy.data.cameras.new("cam")
cam_d.clip_start, cam_d.clip_end = CLIP
cam = bpy.data.objects.new("cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam


def aim(location, target, lens):
    cam.location = location
    cam_d.lens = lens
    direction = Vector(target) - Vector(location)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def arch_strip_tris(ob):
    """Triangles whose material is the plaque slot and that lie on the arch band (z 5.2 .. 7.0)."""
    me = ob.data
    me.calc_loop_triangles()
    slots = [i for i, m in enumerate(me.materials) if m and "Plaques" in m.name]
    n = 0
    for t in me.loop_triangles:
        if t.material_index in slots:
            c = sum((me.vertices[v].co for v in t.vertices), Vector()) / 3.0
            if 5.0 < c.z < 7.2 and abs(c.x) < 5.3:
                n += 1
    return n


for lvl in LODS:
    for n, ob in lod_objs.items():
        ob.hide_render = n != lvl
        ob.hide_viewport = n != lvl
    ob = lod_objs[lvl]
    print("LOD%d: %d tris, arch-band plaque tris %d" % (lvl, len(ob.data.loop_triangles) or (ob.data.calc_loop_triangles() or len(ob.data.loop_triangles)), arch_strip_tris(ob)))
    aim((0.0, -DIST, 1.7), (0.0, 0.0, 5.0), 29.0)
    scene.render.filepath = os.path.join(OUT, "lod%d_overview%s.png" % (lvl, TAG))
    bpy.ops.render.render(write_still=True)
    aim((0.0, -DIST * 0.6, 1.7), (0.0, 0.0, 6.6), 55.0)
    scene.render.filepath = os.path.join(OUT, "lod%d_arch%s.png" % (lvl, TAG))
    bpy.ops.render.render(write_still=True)
print("done")
