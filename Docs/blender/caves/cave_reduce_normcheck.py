"""Numbers for a result of cave_reduce.py (run it with CAVE_SAVE_BLEND=1): from the same cameras, the shading normal of
  HP    the old mesh with the added relief (what the bake aims at)
  OLD   the old mesh as it is now in the addon
  LP    the new low poly without the map
  NEW   the new low poly with the baked NMO
is rendered as colour (world space), and the angle between each of OLD / LP / NEW and HP is measured. NEW should sit far below OLD.
  blender --factory-startup -b --python-exit-code 1 --python cave_reduce_normcheck.py -- <result folder> <model> <out folder> [x y z tx ty tz]...
Prints one line per camera: mean and p90 angle in degrees, and the share of pixels more than 20 degrees off."""
import math, os, sys
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave'))
res_dir, name, out = sys.argv[sys.argv.index('--') + 1:][:3]
cams = [float(x) for x in sys.argv[sys.argv.index('--') + 4:]]
os.makedirs(out, exist_ok=True)
RES = 480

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
sc.cycles.samples = 16
sc.cycles.use_denoising = False
sc.render.resolution_x = sc.render.resolution_y = RES
sc.render.film_transparent = False
sc.view_settings.view_transform = 'Raw'
sc.view_settings.look = 'None'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_depth = '16'
sc.world = bpy.data.worlds.new('w')

bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + '.fbx'))
old = bpy.data.objects[name + '_LOD0']
old.name = 'OLD'
for o in list(bpy.data.objects):
    if o is not old:
        bpy.data.objects.remove(o)
bpy.ops.import_scene.fbx(filepath=os.path.join(res_dir, name, name + '.fbx'))
new = bpy.data.objects[name + '_LOD0']
new.name = 'NEW'
for o in list(bpy.data.objects):
    if o not in (old, new):
        bpy.data.objects.remove(o)
with bpy.data.libraries.load(os.path.join(res_dir, name, name + '_hp.blend'), link=False) as (src_, dst_):
    dst_.objects = ['HP']
hp = dst_.objects[0]
bpy.context.scene.collection.objects.link(hp)
lp = new.copy()
lp.data = new.data.copy()
lp.name = 'LP'
bpy.context.scene.collection.objects.link(lp)


def emit_normal(mat, normal_socket_fn):
    nt = mat.node_tree
    out_ = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    em = nt.nodes.new('ShaderNodeEmission')
    vm = nt.nodes.new('ShaderNodeVectorMath')
    vm.operation = 'MULTIPLY_ADD'
    vm.inputs[1].default_value = (0.5, 0.5, 0.5)
    vm.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt.links.new(normal_socket_fn(nt), vm.inputs[0])
    nt.links.new(vm.outputs[0], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out_.inputs['Surface'])


def geo_normal(nt):
    return nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal']


def bump_normal(nt):
    return next(n for n in nt.nodes if n.type == 'BUMP').outputs['Normal']


for m in hp.data.materials:
    emit_normal(m, bump_normal if any(n.type == 'BUMP' for n in m.node_tree.nodes) else geo_normal)


def single(ob, fn):
    m = bpy.data.materials.new('n_' + ob.name)
    m.use_nodes = True
    ob.data.materials.clear()
    ob.data.materials.append(m)
    for p in ob.data.polygons:
        p.material_index = 0
    return m


single(old, None)
emit_normal(old.data.materials[0], geo_normal)
single(lp, None)
emit_normal(lp.data.materials[0], geo_normal)
mn = single(new, None)
nt = mn.node_tree
im = bpy.data.images.load(os.path.join(res_dir, name, name + '_NMO.tif'))
im.colorspace_settings.name = 'Non-Color'
tx = nt.nodes.new('ShaderNodeTexImage')
tx.image = im
uvn = nt.nodes.new('ShaderNodeUVMap')
uvn.uv_map = 'UVMask'
nt.links.new(uvn.outputs['UV'], tx.inputs['Vector'])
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
nmn = nt.nodes.new('ShaderNodeNormalMap')
nmn.uv_map = 'UVMask'
nt.links.new(cb.outputs['Color'], nmn.inputs['Color'])
emit_normal(mn, lambda nt_: nmn.outputs['Normal'])

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
bpy.context.scene.collection.objects.link(cam)
cam.data.lens = 28
sc.camera = cam
shots = [(Vector(cams[i:i + 3]), Vector(cams[i + 3:i + 6])) for i in range(0, len(cams), 6)]


def render(ob, path):
    for o in (old, new, lp, hp):
        o.hide_render = o is not ob
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    a = np.empty(RES * RES * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(RES, RES, 4)[..., :3] * 2 - 1


tot = {k: [] for k in ('OLD', 'LP', 'NEW')}
for k, (eye, tgt) in enumerate(shots):
    cam.location = eye
    cam.rotation_euler = (tgt - eye).to_track_quat('-Z', 'Y').to_euler()
    ref = render(hp, os.path.join(out, 'n%d_HP.png' % k))
    ref /= np.maximum(np.linalg.norm(ref, axis=2, keepdims=True), 1e-6)
    line = ['cam %d (%.2f m)' % (k, (tgt - eye).length)]
    for key, ob in (('OLD', old), ('LP', lp), ('NEW', new)):
        v = render(ob, os.path.join(out, 'n%d_%s.png' % (k, key)))
        v /= np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6)
        ang = np.degrees(np.arccos(np.clip((v * ref).sum(axis=2), -1, 1)))
        tot[key].append(ang.ravel())
        line.append('%s mean %.1f p90 %.1f >20deg %.0f%%' % (key, ang.mean(), np.percentile(ang, 90), 100 * (ang > 20).mean()))
    print('NORM', ' | '.join(line), flush=True)
print('NORM all', ' | '.join('%s mean %.1f p90 %.1f >20deg %.0f%%' % (k, np.concatenate(v).mean(), np.percentile(np.concatenate(v), 90), 100 * (np.concatenate(v) > 20).mean()) for k, v in tot.items()), flush=True)
