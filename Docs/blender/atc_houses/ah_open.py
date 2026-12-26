"""How open to the sky every spot of a house is: one 512 px map per wall material in the model's second UV set, saved as <house>_<slot>.npy (0 = closed room, 1 = open field)
  blender --factory-startup -b --python-exit-code 1 --python ah_open.py -- <folder with the decoded meshes> <out folder> "<house>:<slot>,<slot> <house>:<slot> ..."
Mesh: <house>_lod0.npz with P (y up), F, U0, U1 (v runs down), M = material slot of each triangle."""
import bpy, os, sys
import numpy as np
SRC, OUT, LIST = sys.argv[sys.argv.index('--') + 1:][:3]; R = 512; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.world = bpy.data.worlds.new('w'); sc.world.light_settings.distance = 12.0; sc.render.bake.margin = 6; sc.render.bake.use_clear = True
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'HIP'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'HIP'
    sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [], [(0, 1, 2, 3)]); g = bpy.data.objects.new('ground', gm); sc.collection.objects.link(g)


def mat(name, img):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n; return m


for job in LIST.split():
    n, slots = job.split(':'); Z = np.load(os.path.join(SRC, n + '_lod0.npz')); F = Z['F'][:, ::-1]; P = Z['P'][:, [0, 2, 1]]; me = bpy.data.meshes.new(n); me.from_pydata(P.tolist(), [], F.tolist()); me.uv_layers.new(name='U1').data.foreach_set('uv', (Z['U1'] * (1, -1) + (0, 1))[F].astype(np.float32).ravel()); order = sorted(set(Z['M'].tolist())); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o)
    want = [int(s) for s in slots.split(',')]; img = {s: bpy.data.images.new('%s_%d' % (n, s), R, R, float_buffer=True) for s in want}; none = bpy.data.images.new('none', 16, 16)
    for s in order: me.materials.append(mat('%s%d' % (n, s), img.get(s, none)))
    me.polygons.foreach_set('material_index', np.array([order.index(x) for x in Z['M']], np.int32)); me.update()
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.bake(type='AO')
    for s, i in img.items(): a = np.empty(R * R * 4, np.float32); i.pixels.foreach_get(a); np.save(os.path.join(OUT, '%s_%d.npy' % (n, s)), a.reshape(R, R, 4)[::-1, :, 0]); print('BAKED', n, s, float(a.reshape(-1, 4)[:, 0].mean()))
    bpy.data.objects.remove(o)
