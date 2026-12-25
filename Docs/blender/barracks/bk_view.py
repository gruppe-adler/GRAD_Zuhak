"""Pictures of the barracks with real engine materials: MatPBRMulti mixed the way the game's shader does it (bk_mat.py)
  blender --factory-startup -b --python-exit-code 1 --python bk_view.py -- <mesh .npz> <json: material number -> .emat> <out dir> <tag> "<{name: (eye, target, fov)}>"
The mesh: P, F, U0, U1 (as in the game: v runs down), M, one per triangle. Textures are looked for in BK_ROOTS, first match wins, as .tif or .png."""
import bpy, json, math, os, re, sys
import numpy as np
from mathutils import Vector
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); W = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_barracks')
MESH, MATS, OUT, TAG, SHOTS = sys.argv[sys.argv.index('--') + 1:][:5]; import bk_mat; bk_mat.ROOTS = [r for r in os.environ.get('BK_ROOTS', '').split(';') if r] + [os.path.join(W, 'engine'), ADDON, os.path.join(W, 'vanilla')]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene


Z = np.load(MESH); F, mats, mi = Z['F'], {int(k): v for k, v in json.loads(open(MATS).read()).items()}, Z['M']; keep = np.isin(mi, list(mats)); F, mi = F[keep], mi[keep]; P = Z['P'] * (1, 1, 1); P = np.stack([P[:, 0], P[:, 2], P[:, 1]], 1); F = F[:, ::int(os.environ.get('BK_FLIP', '1'))]
me = bpy.data.meshes.new('b'); me.from_pydata(P.tolist(), [], F.tolist()); order = sorted(mats)
for k in ('U0', 'U1'): me.uv_layers.new(name=k).data.foreach_set('uv', (Z[k] * (1, -1))[F].astype(np.float32).ravel())
for k in order: m = bpy.data.materials.new(str(k)); bk_mat.build(m, bk_mat.res(mats[k])); me.materials.append(m)
me.polygons.foreach_set('material_index', np.array([order.index(x) for x in mi], np.int32)); me.update(); o = bpy.data.objects.new('b', me); sc.collection.objects.link(o)
sc.render.engine = 'CYCLES'
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'HIP'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'HIP'
    sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
sc.cycles.samples = int(os.environ.get('BK_SAMPLES', '32')); sc.cycles.use_denoising = True; sc.render.use_persistent_data = True; sc.render.resolution_x, sc.render.resolution_y = [int(v) for v in os.environ.get('BK_RES', '1400x700').split('x')]; sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.50, 0.62, 0.85, 1); bg.inputs[1].default_value = 0.9
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 4.2; sun.data.angle = 0.01; sun.data.color = (1, 0.93, 0.82); sun.rotation_euler = Vector((-0.55, 0.62, -0.72)).to_track_quat('-Z', 'Y').to_euler()
gm = bpy.data.meshes.new('g'); gm.from_pydata([(-80, -80, 0), (80, -80, 0), (80, 80, 0), (-80, 80, 0)], [], [(0, 1, 2, 3)]); gr = bpy.data.objects.new('g', gm); sc.collection.objects.link(gr); m = bpy.data.materials.new('g'); m.use_nodes = True; next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.36, 0.29, 0.21, 1); gm.materials.append(m)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = 0.02
os.makedirs(OUT, exist_ok=True)
for k, (e, t, fov) in eval(SHOTS).items(): e, t = Vector(e), Vector(t); cam.location = e; cam.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov); sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (TAG, k)); bpy.ops.render.render(write_still=True); print('SHOT', k)
