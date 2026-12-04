"""Poplar 6: check renders - source tree and game LOD0 from the same camera, plus close-ups at 40 cm.

Run inside Blender after p6_build.py. Images go to WORK/preview.
"""
import bpy
import math
import os
from mathutils import Vector

NAME = bpy.app.driver_namespace.get('p6_name', 'GZ_Poplar_8m')
SOURCE = bpy.app.driver_namespace['p6']['tree']
OUT = "C:/Users/nomisum/Documents/GZ_Poplar_work/preview/" + NAME
os.makedirs(OUT, exist_ok=True)

scene = bpy.data.scenes.get('p6_preview') or bpy.data.scenes.new('p6_preview')
for o in list(scene.collection.objects):
    bpy.data.objects.remove(o)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 32
scene.cycles.transparent_max_bounces = 64
scene.cycles.device = bpy.data.scenes['Scene'].cycles.device
scene.render.film_transparent = False
scene.view_settings.view_transform = 'Standard'
scene.render.image_settings.file_format = 'PNG'

world = bpy.data.worlds.get('p6_sky') or bpy.data.worlds.new('p6_sky')
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs['Color'].default_value = (0.5, 0.62, 0.8, 1)
bg.inputs['Strength'].default_value = 0.8
scene.world = world
sun = bpy.data.lights.new('p6_sun', 'SUN')
sun.energy = 3.5
sun.angle = 0.02
sun_obj = bpy.data.objects.new('p6_sun', sun)
sun_obj.rotation_euler = (math.radians(50), 0, math.radians(30))
scene.collection.objects.link(sun_obj)
cam = bpy.data.cameras.new('p6_pcam')
cam_obj = bpy.data.objects.new('p6_pcam', cam)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

game = bpy.data.objects.new('p6_game', bpy.data.objects[NAME + '_LOD0'].data)
source = bpy.data.objects.new('p6_source', bpy.data.objects[SOURCE].data)
d = bpy.app.driver_namespace['p6']
foot = d['co'][d['co'][:, 2] < d['co'][:, 2].min() + 0.05].mean(0)
source.location = (-float(foot[0]), -float(foot[1]), -float(d['co'][:, 2].min()))
scene.collection.objects.link(game)
scene.collection.objects.link(source)


def shot(name, eye, target, lens, res, which):
    game.hide_render, source.hide_render = which != 'game', which != 'source'
    cam.lens = lens
    cam.clip_start = 0.02
    cam_obj.location = eye
    cam_obj.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = "%s/%s_%s.png" % (OUT, name, which)
    bpy.ops.render.render(write_still=True, scene=scene.name)


# a point on the outer crown at head height of the crown base, for the 40 cm leaf shot
mesh = game.data
outer = min((v.co for v in mesh.vertices if 3.0 < v.co.z < 3.3), key=lambda p: p.y)
k = max(v.co.z for v in mesh.vertices) / 8.2
for which in ('source', 'game'):
    shot('full', (0, -16.0 * k, 4.1 * k), (0, 0, 4.1 * k), 60, (500, 1100), which)
    shot('leaves', (outer.x, outer.y - 0.4, outer.z), (outer.x, outer.y, outer.z), 30, (800, 800), which)
    shot('bark', (0.05, -0.45, 1.5), (0.0, 0.0, 1.5), 35, (600, 800), which)
    shot('mid', (0.5, -4.0, 1.7), (0, 0, 4.0), 40, (700, 900), which)
# all LODs side by side
game.hide_render, source.hide_render = True, True
extra = []
for i in range(8):
    o = bpy.data.objects.new('p6_lod%d' % i, bpy.data.objects[NAME + '_LOD%d' % i].data)
    o.location = ((i - 3.5) * 2.3 * k, 0, 0)
    scene.collection.objects.link(o)
    extra.append(o)
cam.lens = 50
cam_obj.location = (0, -24.0 * k, 4.1 * k)
cam_obj.rotation_euler = (math.radians(90), 0, 0)
scene.render.resolution_x, scene.render.resolution_y = 2200, 1000
scene.render.filepath = OUT + "/lods.png"
bpy.ops.render.render(write_still=True, scene=scene.name)
for o in extra:
    bpy.data.objects.remove(o)
print('renders in', OUT)
