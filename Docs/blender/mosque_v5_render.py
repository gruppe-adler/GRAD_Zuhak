"""Review renders of Mosque_01 v5 (Cycles, preview only).

    blender --factory-startup -b mosque_v5_baked.blend --python mosque_v5_render.py -- <out_dir> <tag> [view ...]
"""
import bpy, math, os, sys
from mathutils import Vector

# name: (eye, target, lens)
VIEWS = {
    "front": ((21.0, 36.0, 17.0), (0.0, 2.0, 5.5), 50),
    "back": ((-25.0, -33.0, 18.0), (0.0, 0.0, 5.5), 50),
    "wall": ((17.5, 6.5, 4.6), (8.9, 0.2, 3.5), 38),
    "porch": ((8.5, 24.5, 5.2), (0.0, 12.0, 2.2), 38),
    "roof": ((15.0, 8.0, 17.0), (3.0, 0.0, 6.5), 35),
    "dome": ((13.0, 19.0, 13.5), (0.0, 0.0, 11.0), 50),
    "close": ((10.4, 1.5, 2.0), (8.9, 0.2, 2.4), 35),
    "drain": ((10.9, 3.4, 8.6), (8.85, 4.0, 6.05), 40),
    "step": ((3.4, 18.6, 3.4), (-0.4, 12.6, 0.9), 35),
    "inside": ((1.0, 7.4, 2.6), (-2.0, -6.0, 2.2), 20),
    "inside_floor": ((3.5, 4.0, 2.6), (-0.5, -1.0, 0.9), 28),
    "plan": ((0.0, 3.0, 75.0), (0.0, 3.01, 0.0), 80),
}

args = sys.argv[sys.argv.index("--") + 1:]
out, tag, views = args[0], args[1], args[2:] or list(VIEWS)
scene = bpy.context.scene
for o in list(scene.objects):
    if o.type in ('LIGHT', 'CAMERA'):
        o.hide_render = True
    if o.name in ("Boden", "tmpcam"):
        o.hide_render = True
ground = bpy.data.meshes.new("g")
ground.from_pydata([(-150, -150, -0.03), (150, -150, -0.03), (150, 150, -0.03), (-150, 150, -0.03)], [], [(0, 1, 2, 3)])
gm = bpy.data.materials.new("g")
gm.use_nodes = True
next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.22, 0.17, 0.12, 1)
ground.materials.append(gm)
scene.collection.objects.link(bpy.data.objects.new("judge_ground", ground))
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.50, 0.62, 0.80, 1)
bg.inputs[1].default_value = 0.65
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN'))
sun.data.energy = 3.4
sun.data.angle = math.radians(0.8)
sun.rotation_euler = (Vector((0.0, 0.0, 0.0)) - Vector((0.55, 0.45, 0.70))).to_track_quat('-Z', 'Y').to_euler()
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'HIP'
prefs.get_devices()
for dev in prefs.devices:
    dev.use = dev.type == 'HIP'
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x, scene.render.resolution_y = 1400, 1000
scene.render.image_settings.file_format = 'PNG'
lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", 'POINT'))
lamp.data.energy = 500.0
lamp.data.shadow_soft_size = 1.5
lamp.location = (0.0, 0.0, 4.6)
scene.collection.objects.link(lamp)
for name in views:
    eye, target, lens = VIEWS[name]
    lamp.hide_render = not name.startswith("inside")
    cam.location = Vector(eye)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    scene.render.filepath = os.path.join(out, "%s_%s.png" % (tag, name))
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)
