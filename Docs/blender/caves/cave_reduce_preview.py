"""Looks at a result of cave_reduce.py: the old LOD0 (clay), the new LOD0 without the normal map, and the new LOD0 with the baked NMO
(DirectX green flipped back for Blender), from the same cameras: an overview and 30-50 cm close-ups. A torch light sits next to the camera.
  blender --factory-startup -b --python-exit-code 1 --python cave_reduce_preview.py -- <result folder> <model name> <out folder> [x y z  tx ty tz]...
Camera arguments come in groups of six: eye position and target. Without any, a default set is used."""
import math, os, sys
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave'))
res_dir, name, out = sys.argv[sys.argv.index('--') + 1:][:3]
cams = [float(x) for x in sys.argv[sys.argv.index('--') + 4:]]
os.makedirs(out, exist_ok=True)
RES = int(os.environ.get('PV_RES', '900'))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
for backend in ('HIP', 'OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = backend
        prefs.get_devices()
        if [d for d in prefs.devices if d.type != 'CPU']:
            for d in prefs.devices:
                d.use = d.type != 'CPU'
            sc.cycles.device = 'GPU'
            break
    except Exception:
        continue
sc.cycles.samples = 48
sc.cycles.use_denoising = False
sc.render.resolution_x = sc.render.resolution_y = RES
sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w')
sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.02

# old model
bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + '.fbx'))
old = bpy.data.objects[name + '_LOD0']
old.name = 'OLD'
for o in list(bpy.data.objects):
    if o is not old:
        bpy.data.objects.remove(o)
# new model
bpy.ops.import_scene.fbx(filepath=os.path.join(res_dir, name, name + '.fbx'))
new = bpy.data.objects[name + '_LOD0']
new.name = 'NEW'
for o in list(bpy.data.objects):
    if o not in (old, new):
        bpy.data.objects.remove(o)


def clay(ob, nmo_path=None, nm='clay'):
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = (0.55, 0.5, 0.44, 1)
    bs.inputs['Roughness'].default_value = 0.85
    if nmo_path:
        im = bpy.data.images.load(nmo_path)
        im.colorspace_settings.name = 'Non-Color'
        tx = nt.nodes.new('ShaderNodeTexImage')
        tx.image = im
        uv = nt.nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'UVMask'
        nt.links.new(uv.outputs['UV'], tx.inputs['Vector'])
        sp = nt.nodes.new('ShaderNodeSeparateColor')
        cb = nt.nodes.new('ShaderNodeCombineColor')
        inv = nt.nodes.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        nt.links.new(tx.outputs['Color'], sp.inputs[0])
        nt.links.new(sp.outputs['Red'], cb.inputs['Red'])
        nt.links.new(sp.outputs['Green'], inv.inputs[1])
        nt.links.new(inv.outputs[0], cb.inputs['Green'])
        cb.inputs['Blue'].default_value = 1.0
        nm_node = nt.nodes.new('ShaderNodeNormalMap')
        nm_node.uv_map = 'UVMask'
        nt.links.new(cb.outputs['Color'], nm_node.inputs['Color'])
        nt.links.new(nm_node.outputs['Normal'], bs.inputs['Normal'])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    for p in ob.data.polygons:
        p.material_index = 0


hp_blend = os.path.join(res_dir, name, name + '_hp.blend')
hp = None
if os.path.exists(hp_blend):
    with bpy.data.libraries.load(hp_blend, link=False) as (src_, dst_):
        dst_.objects = ['HP']
    hp = dst_.objects[0]
    bpy.context.scene.collection.objects.link(hp)
nmo = os.path.join(res_dir, name, name + '_NMO.tif')
clay(old, None, 'old')
clay(new, nmo if os.path.exists(nmo) else None, 'new')
plain = new.copy()
plain.data = new.data.copy()
bpy.context.scene.collection.objects.link(plain)
plain.name = 'PLAIN'
clay(plain, None, 'plain')
for o in (old, new, plain):
    if o.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(o)

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
bpy.context.scene.collection.objects.link(cam)
cam.data.lens = 28
sc.camera = cam
light = bpy.data.objects.new('torch', bpy.data.lights.new('torch', 'POINT'))
bpy.context.scene.collection.objects.link(light)
light.data.energy = 120
light.data.shadow_soft_size = 0.05

if not cams:
    cams = [-9, 1, 3.5, -2, 6, 1.0,               # overview of the hall
            -6.5, 2.0, 0.9, -6.0, 2.4, 0.2,       # floor close-up
            0.0, -9.0, 2.2, 0.0, -11.2, 2.2]      # wall close-up
shots = [(Vector(cams[i:i + 3]), Vector(cams[i + 3:i + 6])) for i in range(0, len(cams), 6)]
for k, (eye, tgt) in enumerate(shots):
    cam.location = eye
    cam.rotation_euler = (tgt - eye).to_track_quat('-Z', 'Y').to_euler()
    right = (tgt - eye).cross(Vector((0, 0, 1))).normalized()
    light.location = eye + right * (0.5 if (tgt - eye).length < 3 else 0.1) + Vector((0, 0, 0.15))
    far = (tgt - eye).length > 3
    light.data.energy = 900 if far else 14
    if far:
        light.location = eye + (tgt - eye).normalized() * 5 + Vector((0, 0, 2.0))
    for label, ob in (('old', old), ('plain', plain), ('new', new)) + ((('hp', hp),) if hp else ()):
        for o in [old, new, plain] + ([hp] if hp else []):
            o.hide_render = o is not ob
        sc.render.filepath = os.path.join(out, 'shot%d_%s.png' % (k, label))
        bpy.ops.render.render(write_still=True)
        print('rendered', sc.render.filepath, flush=True)
