"""Pictures of the staged river pieces with their stones, water level and the wood materials as the game mixes them.
  blender --factory-startup -b --python-exit-code 1 --python rp_render.py -- <name> <out dir> name=ex,ey,ez,tx,ty,tz,fov ..."""
import ast, bpy, glob, math, os, sys
from mathutils import Euler, Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); CH = os.path.join(HERE, '..', 'clay_houses'); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, CH]
from ch_layers import *
from rp_layout import STONES, pieces
a = sys.argv[sys.argv.index('--') + 1:]; NAME, OUTD = a[:2]; ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); KIT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); ST = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_river_pieces', 'build'); B, MODE, ID = ST, 'full', ''
tree = ast.parse(open(os.path.join(CH, 'ch_render.py'), encoding='utf-8').read()); exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('img', 'mat')], []), 'render', 'exec'))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene


def load(f, lod='LOD0'):
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f); keep = None
    for o in set(bpy.data.objects) - old:
        if o.type == 'MESH' and lod in o.name: o.data.transform(o.matrix_world); keep = o.data
        bpy.data.objects.remove(o)
    return keep


def plain(name, col, rough=0.9, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Alpha'].default_value = alpha; return m


def add(me, M): o = bpy.data.objects.new('o', me); o.matrix_world = M; sc.collection.objects.link(o); return o


f = os.path.join(ST, NAME + '.fbx')
if os.path.exists(f):
    me = load(f, 'LOD' + os.environ.get('RP_LOD', '0'))
    for i, m in enumerate(me.materials): m.name = m.name.split('.')[0]; me.uv_layers[0].name = 'Float2'; mat(m, m.name)
    add(me, Matrix())
D = {}; grey = plain('stone', (0.30, 0.27, 0.23))
for m, x, y, top, size, yaw, p, r in pieces()[NAME].get('stones', []):
    L, H, _, n = STONES[m]
    if m not in D: D[m] = load(os.path.join(ADDON, 'Prefabs/Rocks/Debris', n, n + '.fbx')); D[m].materials.clear(); D[m].materials.append(grey)
    s = size / L; add(D[m], Matrix.Translation((x, y, top - H * s)) @ Matrix.Rotation(-math.radians(yaw), 4, 'Z') @ Euler((math.radians(p), math.radians(r), 0)).to_matrix().to_4x4() @ Matrix.Scale(s, 4))
b = 9; bridge = 'Bridge' in NAME; hw = 1.25 if NAME.endswith('_01') else 2.0
if bridge: prof = [(-b, 0), (-hw, -0.03), (-hw + 0.45, -0.75), (hw - 0.45, -0.75), (hw, -0.03), (b, 0)]; v = [(x, y, z) for y, z in prof for x in (-b, b)]; fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(5)]
else: v = [(x, y, -0.42) for x, y in ((-b, -b), (b, -b), (b, b), (-b, b))]; fs = [(0, 1, 2, 3)]
g = bpy.data.meshes.new('g'); g.from_pydata(v, [], fs); g.materials.append(plain('ground', (0.23, 0.18, 0.12))); add(g, Matrix()); wz = -0.42 if bridge else 0; w = bpy.data.meshes.new('w'); w.from_pydata([(x, y, wz) for x, y in ((-b, -b), (b, -b), (b, b), (-b, b))], [], [(0, 1, 2, 3)]); w.materials.append(plain('water', (0.05, 0.08, 0.08), 0.08, 0.55)); add(w, Matrix())
sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences
try: pr.compute_device_type = 'HIP'; pr.get_devices(); [setattr(d, 'use', d.type == 'HIP') for d in pr.devices]; sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1100, 700; sc.view_settings.view_transform = 'AgX'; wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; bg = next(n for n in wd.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.5, 0.62, 0.85, 1); bg.inputs[1].default_value = 0.6
sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 4; sun.data.angle = 0.01; sun.rotation_euler = Vector((-0.5, 0.55, -0.7)).to_track_quat('-Z', 'Y').to_euler()
for q in a[2:]:
    n, c = q.split('='); c = [float(x) for x in c.split(',')]; cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); cam.location = c[:3]; cam.rotation_euler = (Vector(c[3:6]) - Vector(c[:3])).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(c[6]); cam.data.clip_start = 0.03; sc.camera = cam; sc.render.filepath = os.path.join(OUTD, '%s_%s.png' % (NAME, n)); bpy.ops.render.render(write_still=True)
print('RENDERED')
