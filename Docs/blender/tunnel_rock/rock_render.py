"""Preview renders of the rock crawl pieces.
  blender --factory-startup -b --python rock_render.py -- <folder with decoded ST_Soil_01_1m .dds> <out folder> <samples> [shot ...]"""
import bpy, os, sys, math
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
VAN, SHOTS, SAMPLES, ONLY = args[0], os.path.abspath(args[1]), int(args[2]), args[3:]
ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
exec(open(os.path.join(ADDON, 'Docs', 'blender', 'tunnel_rock', 'rock_scene.py'), encoding='utf-8').read())

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene = bpy.context.scene
build_scene(scene.collection)
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            break
except Exception as e:
    print('cpu render', e)
world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (0, 0, 0, 1)
scene.view_settings.view_transform = 'AgX'
cam = bpy.data.cameras.new('c')
camo = bpy.data.objects.new('c', cam)
scene.collection.objects.link(camo)
scene.camera = camo


def lamp(name, kind, energy, size=0.1):
    light = bpy.data.lights.new(name, kind)
    light.energy = energy
    if kind == 'AREA':
        light.size = size
    else:
        light.shadow_soft_size = size
        light.color = (1.0, 0.64, 0.34)
    ob = bpy.data.objects.new(name, light)
    scene.collection.objects.link(ob)
    return ob


torch, far = lamp('torch', 'AREA', 5), lamp('far', 'POINT', 8, 0.05)


def shot(name, x, eye, target, lens, power, far_at=None, far_power=8):
    if ONLY and name not in ONLY:
        return
    eye, target = Vector(eye) + Vector((x, 0, 0)), Vector(target) + Vector((x, 0, 0))
    camo.location = eye
    camo.rotation_euler = (target - eye).to_track_quat('-Z', 'Y').to_euler()
    cam.lens = lens
    cam.clip_start = 0.02
    torch.data.energy = power
    torch.location = eye + Vector((0.12, 0, 0.07))
    torch.rotation_euler = (target - torch.location).to_track_quat('-Z', 'Y').to_euler()
    far.location = Vector(far_at or (0, 3.3, 0.55)) + Vector((x, 0, 0))
    far.data.energy = far_power
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.filepath = os.path.join(SHOTS, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)


# x 0: standing tunnel into the S->P rock transition; x 10: the 4 m rock crawl
shot('trans_standing', 0, (0.05, -1.5, 1.62), (0.0, 1.6, 0.95), 20, 55, (0, 2.85, 0.6), 6)
shot('trans_lip', 0, (0.15, -0.15, 1.15), (-0.05, 1.5, 0.95), 20, 18, (0, 2.85, 0.6), 6)
shot('crawl_view', 10, (0.0, 0.2, 0.40), (0.0, 2.2, 0.48), 17, 16)
shot('close_bed', 10, (-0.05, 1.0, 0.34), (0.12, 1.32, 0.74), 24, 3.5)
shot('close_wall', 10, (-0.12, 1.45, 0.42), (0.55, 1.8, 0.32), 24, 6)
shot('close_join', 10, (0.25, 0.62, 0.45), (-0.66, 0.9, 0.55), 22, 6)
shot('close_face', 0, (-0.05, 0.50, 1.55), (0.05, 0.95, 1.72), 24, 4, (0, 2.85, 0.6), 6)
