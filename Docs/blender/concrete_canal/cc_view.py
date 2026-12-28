"""Preview with the engine's own way of mixing the layers (../barracks/bk_mat.py).
  blender --factory-startup -b --python-exit-code 1 --python cc_view.py -- <points.npz> <line> <metres along> <out.png> <shot>      shot: over, near, joint, side"""
import bpy, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', 'barracks')]
import bk_mat, cc_layout, cc_place
A = sys.argv[sys.argv.index('--') + 1:]; ST = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_concrete_canal'); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); bpy.ops.wm.open_mainfile(filepath=os.path.join(ST, 'build', 'canal.blend')); S = bpy.context.scene
bk_mat.ROOTS, bk_mat.UV = [os.path.join(ST, 'engine'), ADDON], ['UVMap', 'Mask']; bk_mat.build(bpy.data.materials['GZ_ConcreteCanal'], os.path.join(ST, 'engine', 'Prefabs/Structures/Irrigation/ConcreteCanal/Data/GZ_ConcreteCanal.emat')); src = {o.name: o for o in S.objects}
for o in src.values(): o.hide_render = True
P = cc_layout.line(np.load(A[0]), A[1]) if A[1] in cc_layout.OWN else np.load(A[0])[A[1]]; c = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, [0, 2]], axis=0).T))]; mid = np.array([np.interp(float(A[2]), c, P[:, k]) for k in range(3)]); lod = int(os.environ.get('LOD', 0)); k = np.abs(c - float(A[2])).argmin(); fw = P[min(k + 1, len(P) - 1)] - P[max(k - 1, 0)]; fw /= np.linalg.norm(fw); rt = np.array([fw[2], 0, -fw[0]])
LAID, PARTS = cc_layout.layout(P, **cc_layout.OWN.get(A[1], {}))
if 'DROP' in os.environ: LAID = LAID + [b for Q in PARTS for b in cc_layout.blocks(Q, lambda x, z: mid[1] - 0.05 - float(os.environ['DROP']))[0]]
for i, (n, p, yaw, pitch) in enumerate(LAID):
    q = p - mid
    if np.hypot(q[0], q[2]) > 28: continue
    o = bpy.data.objects.new('i%d' % i, src['%s_LOD%d' % (n, lod)].data); S.collection.objects.link(o); o.rotation_mode = 'ZXY'; o.location = (q[0], q[2], q[1]); o.rotation_euler = (math.radians(-pitch), 0, math.radians(-yaw))


def flat(name, vs, fs, bcr, color, rough, uvs=1.5, alpha=None):
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); u = me.uv_layers.new(name='UVMap'); [setattr(u.data[l.index], 'uv', (me.vertices[l.vertex_index].co.x / uvs, me.vertices[l.vertex_index].co.y / uvs)) for l in me.loops]; m = bpy.data.materials.new(name); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Roughness'].default_value = rough
    if bcr: t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ADDON, bcr)); t.image.alpha_mode = 'CHANNEL_PACKED'; mx = m.node_tree.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; mx.inputs[7].default_value = (*color, 1); m.node_tree.links.new(t.outputs[0], mx.inputs[6]); m.node_tree.links.new(mx.outputs[2], b.inputs['Base Color'])
    else: b.inputs['Base Color'].default_value = (*color, 1)
    if alpha: b.inputs['Alpha'].default_value = alpha
    me.materials.append(m); o = bpy.data.objects.new(name, me); S.collection.objects.link(o)


SCENE = np.load(os.environ['SCENE']) if os.environ.get('SCENE') else None      # ground and neighbours, see the note in README of this folder
if SCENE is None: g = -0.05 - float(os.environ.get('DROP', 0)); flat('ground', [(-60, -60, g), (60, -60, g), (60, 60, g), (-60, 60, g)], [(0, 1, 2, 3)], 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandCream_BCR.tif', (0.62, 0.52, 0.42), 1, 2.0)
else:
    X, Z_, Y = SCENE['gx'], SCENE['gz'], SCENE['gy'].copy(); nx = len(X)
    for x0, z0, dy in json.loads(os.environ.get('SCULPT', '[]')): Y[int(round(z0 - Z_[0])), int(round(x0 - X[0]))] += dy
    flat('ground', [(X[i] - mid[0], Z_[j] - mid[2], Y[j, i] - mid[1]) for j in range(len(Z_)) for i in range(nx)], [q for j in range(len(Z_) - 1) for i in range(nx - 1) for q in ((j * nx + i, j * nx + i + 1, j * nx + i + 1 + nx), (j * nx + i, j * nx + i + 1 + nx, j * nx + i + nx))], 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandCream_BCR.tif', (0.62, 0.52, 0.42), 1, 2.0)
    for n in range(int(SCENE['n'])):
        w = SCENE['v%d' % n] - mid; k = str(SCENE['k%d' % n]); flat('n%d' % n, [(q[0], q[2], q[1]) for q in w.tolist()], SCENE['f%d' % n][:, ::-1].tolist(), 'Prefabs/Structures/%s.tif' % ('Mosque_01/_Layers/MosqueV5Layer_ConcreteDark_BCR' if 'Stone' in k else 'Mosque_01/_Layers/MosqueV5Layer_Concrete_BCR'), (0.75, 0.75, 0.75), 0.9, 2.0); me = bpy.data.objects['n%d' % n].data
        for q in me.polygons:                                  # stand-in for the game's own UVs: laid on from the side the face looks to
            N_ = q.normal; ax = max(range(3), key=lambda c: abs(N_[c]))
            for l in q.loop_indices: c = me.vertices[me.loops[l].vertex_index].co; me.uv_layers[0].data[l].uv = ((c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)); me.uv_layers[0].data[l].uv /= 2
WD = [0.5] * len(P)
if A[1] == 'canal_north_middle': WD[-4:] = [q[1 if os.environ.get('NOW') else 2] or 0.5 for q in cc_place.END[1:]]
v, f = [], []                                                  # water as the river entity draws it: 0.5 m wide on the line's own points
for i, p in enumerate(P): a = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; a /= np.linalg.norm(a[[0, 2]]); r = np.array([a[2], 0, -a[0]]) * WD[i] / 2; v += [tuple((p - mid - r)[[0, 2, 1]]), tuple((p - mid + r)[[0, 2, 1]])]; f += [(2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i)] if i else []
if not os.environ.get('DRY'): flat('water', v, f, None, (0.10, 0.12, 0.09), 0.04, 1, 0.45)
sh = {'over': (-5.5 * fw + 1.3 * rt, 1.75, 3.0 * fw, 26), 'near': (-1.0 * fw - 0.95 * rt, 0.62, 0.35 * fw + 0.25 * rt, 32), 'joint': (-0.30 * fw + 0.05 * rt, 0.50, 0.12 * fw + 0.26 * rt, 35), 'side': (2.2 * rt - 1.6 * fw, 0.75, 0.3 * fw, 30), 'top': (0 * fw, 7.0, 0.01 * fw, 30)}.get(A[4])
if sh is None: q = json.loads(A[4]); sh = (np.array([q[0] - mid[0], 0, q[2] - mid[2]]), q[1] - mid[1], np.array([q[3] - mid[0], 0, q[5] - mid[2]]), q[6]); AIM = q[4] - mid[1]
else: AIM = 0.05
from mathutils import Vector
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); S.collection.objects.link(cam); S.camera = cam; L_ = lambda q, h: Vector((q[0], q[2], q[1] + h)); cam.location = L_(sh[0], sh[1]); cam.rotation_euler = (L_(sh[2], AIM) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = sh[3]; cam.data.clip_start = 0.02
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.68, 0.9, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.65; sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.6; sun.data.color = (1, 0.93, 0.82); sun.data.angle = 0.009; sun.rotation_euler = (math.radians(48), 0, math.radians(35)); S.collection.objects.link(sun)
S.render.engine = 'CYCLES'; S.cycles.samples = int(os.environ.get('SAMPLES', 40)); S.cycles.use_denoising = True; S.render.resolution_x, S.render.resolution_y = 1280, 800; S.view_settings.view_transform = 'AgX'; S.view_settings.exposure = 0.15
try: pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices(); [setattr(q, 'use', True) for q in pr.devices]; S.cycles.device = 'GPU'
except Exception as e: print('cpu', e)
S.render.filepath = A[3]; bpy.ops.render.render(write_still=True)
