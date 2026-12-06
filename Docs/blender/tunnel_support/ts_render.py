"""Renders the demo shots.
  blender --factory-startup -b --python ts_render.py -- <jpg folder> <dds folder> <out folder> <samples> [shot name ...]"""
import bpy, os, sys, math
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
TS_TEX, TS_VAN, OUT, SAMPLES = args[0], args[1], os.path.abspath(args[2]), int(args[3])
ONLY = args[4:]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ts_scene.py'), encoding='utf-8').read())

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
root, groups, models = build()
scene = bpy.context.scene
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
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1)
scene.view_settings.view_transform = 'AgX'

cam = bpy.data.cameras.new('c')
camo = bpy.data.objects.new('c', cam)
scene.collection.objects.link(camo)
scene.camera = camo
fill = bpy.data.lights.new('torch', 'AREA')       # the man's own torch
fill.size = 0.12
fillo = bpy.data.objects.new('torch', fill)
scene.collection.objects.link(fillo)


def show(**on):
    for name, coll in groups.items():
        vis = on.get(name, False)
        for o in coll.objects:
            o.hide_render = o.hide_viewport = not vis


def shot(name, eye, target, lens, torch, res=(1280, 720), ambient=0.0, exposure=0.0):
    if ONLY and name not in ONLY:
        return
    eye, target = Vector(eye), Vector(target)
    camo.location = eye
    camo.rotation_euler = (target - eye).to_track_quat('-Z', 'Y').to_euler()
    cam.lens = lens
    scene.view_settings.exposure = exposure
    cam.clip_start = 0.02
    fill.energy = torch
    fillo.location = eye + Vector((0.14, 0, 0.1))
    fillo.rotation_euler = (target - fillo.location).to_track_quat('-Z', 'Y').to_euler()
    bg.inputs['Color'].default_value = (ambient, ambient, ambient, 1)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', name, flush=True)


normal = dict(tunnel=True, frames=True, wire=True, detail=True)
run_crouch = dict(tunnel=True, frames=True, wire=True, detail=True, crouch=True)
run_prone = dict(tunnel=True, frames=True, wire=True, detail=True, prone=True)
run_blocked = dict(tunnel=True, frames=True, wire=True, detail=True, blocked=True)


def hide_joint8():
    for o in list(groups['frames'].objects) + list(groups['wire'].objects):
        if o.name.startswith('Demo_Frame_B'):
            o.hide_render = True


# before / after, the same eye
show(tunnel=True)
if not ONLY or 'before' in ONLY:
    for o in groups['tunnel'].objects:
        o.data.materials[0] = bpy.data.materials['TT_Demo_Wall_Old']
    shot('before', (-0.1, 1.2, 1.62), (0.08, 8.0, 1.2), 18, 30)
    for o in groups['tunnel'].objects:
        o.data.materials[0] = bpy.data.materials['TT_Demo_Wall_New']
show(tunnel=True, detail=True)
shot('before_same_light_new_wall', (-0.1, 1.2, 1.62), (0.08, 8.0, 1.2), 18, 30)
show(**normal)
shot('after', (-0.1, 1.2, 1.62), (0.08, 8.0, 1.2), 18, 14)
shot('close_joint', (0.28, 4.35, 1.72), (0.76, 4.9, 1.74), 22, 1.0, exposure=-1.4)
shot('close_endgrain_lag', (0.30, 4.50, 2.05), (0.30, 4.9, 2.28), 20, 1.2)
shot('close_wall', (0.34, 5.75, 1.15), (0.92, 6.05, 0.95), 24, 2.0)
shot('close_floor', (0.20, 5.7, 0.50), (0.55, 6.05, 0.02), 24, 2.0)
shot('close_lamp', (0.05, 4.30, 1.78), (0.52, 4.9, 1.90), 24, 0.3, exposure=-1.6)
shot('close_plank', (0.35, 4.45, 1.15), (0.85, 4.92, 0.90), 22, 1.5)
shot('close_wood', (0.30, 4.45, 1.05), (-0.78, 4.9, 1.28), 28, 4.0)
shot('close_roof', (-0.1, 4.35, 1.65), (0.05, 4.95, 2.3), 20, 3.0)
shot('close_foot', (0.18, 8.35, 0.75), (-0.76, 8.92, 0.25), 26, 3.0)
shot('close_splint', (0.12, 10.45, 1.2), (-0.76, 11.0, 0.9), 24, 3.0)
shot('turn', (-0.15, 10.6, 1.65), (0.9, 13.5, 1.35), 17, 8)
shot('close_strap', (0.43, 4.60, 1.66), (0.755, 4.9, 1.54), 30, 0.5)           # 0.45 m
shot('close_band', (-0.34, 8.55, 1.93), (-0.12, 8.84, 2.2), 26, 0.6)           # 0.45 m, variant B's cap
shot('close_break', (-0.50, 10.42, 0.86), (-0.88, 10.74, 0.68), 28, 0.6)       # 0.5 m
show(**run_crouch)
hide_joint8()
shot('crouch_standing', (-0.05, 6.1, 1.65), (0.0, 8.9, 0.95), 20, 22)
shot('crouch_eye', (-0.2, 7.45, 1.18), (0.05, 8.9, 1.05), 17, 9)
shot('crouch_under', (-0.25, 8.55, 1.05), (0.2, 9.15, 1.45), 18, 3.0)
shot('crouch_close', (0.12, 7.9, 1.2), (0.18, 8.55, 1.42), 26, 1.5)
show(**run_prone)
hide_joint8()
shot('prone_standing', (-0.05, 6.0, 1.62), (0.0, 8.9, 0.8), 19, 22)
shot('prone_low', (-0.2, 7.35, 0.4), (-0.12, 8.9, 0.5), 18, 9)
shot('prone_eye', (-0.15, 7.0, 1.15), (0.0, 8.9, 0.6), 18, 12)
shot('prone_close', (0.12, 7.65, 0.8), (-0.2, 8.2, 0.95), 24, 3.0)
show(**run_blocked)
hide_joint8()
shot('blocked_standing', (-0.05, 6.0, 1.62), (0.0, 8.9, 0.9), 19, 24)
shot('close_rubble', (0.1, 7.15, 0.95), (-0.15, 7.9, 0.65), 24, 4.0)

# the models alone, evenly lit
if not ONLY or 'sheet' in ONLY:
    show()
    studio = bpy.data.collections.new('studio')
    scene.collection.children.link(studio)
    for i, key in enumerate(('frame_A', 'frame_C', 'crouch', 'prone', 'blocked')):
        lib.to_object(models[key], 'Studio_' + key, studio, ((i - 2) * 2.35, 0, 0))
    sun = bpy.data.lights.new('sun', 'SUN')
    sun.energy = 2.5
    so = bpy.data.objects.new('sun', sun)
    so.rotation_euler = (math.radians(48), 0, math.radians(32))
    studio.objects.link(so)
    shot('sheet', (0.9, -14.0, 3.4), (0, 0, 1.15), 44, 0, res=(1920, 720), ambient=0.18)

for key, m in models.items():
    print('MODEL', key, 'tris', m.tris(), 'colliders', len(m.hulls))
