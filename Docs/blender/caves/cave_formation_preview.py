"""Clay preview of the formation prototype (Phase 0c): imports the FBXs from <folder>, places the three stalactites at the heights in
formtest.json under the test slab and renders an overview from below and a close-up of each root (~45 cm).

  blender --factory-startup -b --python-exit-code 1 --python cave_formation_preview.py -- <folder> <out folder>
"""
import json, math, os, sys
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
src, out = args[0], args[1]
os.makedirs(out, exist_ok=True)
info = json.load(open(os.path.join(src, 'formtest.json')))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def load(fn):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(src, fn))
    return [o for o in bpy.data.objects if o not in before]


clay = bpy.data.materials.new('clay')
clay.use_nodes = True
bsdf = next(n for n in clay.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
bsdf.inputs['Base Color'].default_value = (0.62, 0.58, 0.52, 1)
bsdf.inputs['Roughness'].default_value = 0.8

slab = load('TT_FormTest_Slab.fbx')
for o in slab:
    if o.name.startswith('UTM_'):
        bpy.data.objects.remove(o, do_unlink=True)
    else:
        o.data.materials.clear()
        o.data.materials.append(clay)
for h in info['hang']:
    name = 'TT_Form_Stalactite_' + h['variant']
    objs = load(name + '.fbx')
    for o in objs:
        if o.name.startswith('UTM_') or 'LOD1' in o.name or 'LOD2' in o.name:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        o.data.materials.clear()
        o.data.materials.append(clay)
        o.location = (h['x'], h['y'], h['z'])

# lights: a warm lamp below the ceiling and a weak fill
bpy.ops.object.light_add(type='POINT', location=(0.0, -1.5, -1.0))
lamp = bpy.context.object
lamp.data.energy = 900
lamp.data.shadow_soft_size = 0.1
bpy.ops.object.light_add(type='POINT', location=(1.0, 2.0, -0.3))
bpy.context.object.data.energy = 150
scene.world = bpy.data.worlds.new('w')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.02, 0.02, 0.025, 1)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 48
scene.cycles.device = 'CPU'
scene.render.resolution_x, scene.render.resolution_y = 1100, 700


def shot(name, loc, target, lens=28):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    scene.collection.objects.link(cam)
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    scene.render.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    print('shot', name, flush=True)


hang = {h['variant']: h for h in info['hang']}
shot('overview_below', (-0.5, -4.2, -1.55), (0.7, 0.0, 0.0), 24)
shot('overview_side', (0.5, -5.0, -0.9), (0.7, 0.0, -0.2), 30)
for k, h in hang.items():
    p = Vector((h['x'], h['y'], h['z']))
    # the first-person close-up: ~45 cm from the root, looking up at it from below
    shot('root_%s' % k, p + Vector((0.0, -0.45, -0.55)), p + Vector((0.0, 0.0, -0.15)), 32)
    shot('body_%s' % k, p + Vector((0.0, -0.55, -0.55 - 0.25 * info['TT_Form_Stalactite_' + k]['L'])), p + Vector((0.0, 0.0, -0.45 * info['TT_Form_Stalactite_' + k]['L'])), 32)
