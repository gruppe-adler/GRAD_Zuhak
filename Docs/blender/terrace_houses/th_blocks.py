"""Quick block model of the houses straight from th_layout.py, before anything is built: outer shape, openings, outside stairs, foundation.
  blender --factory-startup -b --python-exit-code 1 --python th_blocks.py -- E_Closed,F_Closed <out.png>"""
import bpy, math, os, sys
from mathutils import Vector
os.environ['CH_SET'] = 'terrace'; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from th_layout import *
from th_layout import WIDTH, T
IDS, OUTP = sys.argv[sys.argv.index('--') + 1:][:2]; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene


def mat(n, c): m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = 0.95; return m


DARK, WOOD, STONE = mat('dark', (0.015, 0.012, 0.01)), mat('wood', (0.16, 0.10, 0.06)), mat('stone', (0.27, 0.24, 0.20))


NB = [0]


def box(x0, x1, y0, y1, z0, z1, m, col=None):
    NB[0] += 1; e = 0.002 * (NB[0] % 12); x0, x1, y0, y1, z1 = x0 + e, x1 - e, y0 + e, y1 - e, z1 - e      # no two blocks share a face
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]; me = bpy.data.meshes.new('b'); me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); me.materials.append(m)
    o = bpy.data.objects.new('b', me); (col or sc.collection).objects.link(o); return o


def cyl(x, y, r, z0, z1, m): bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=z1 - z0, location=(x, y, (z0 + z1) / 2)); o = bpy.context.object; o.data.materials.append(m); return o


X = 0.0
for ID in IDS.split(','):
    H, W = HOUSES[ID], WIDTH[ID]; clay = mat(ID, tuple(a * b for a, b in zip((0.47, 0.34, 0.22), H['tint']))); solid, cut = [], bpy.data.collections.new('cut' + ID)
    for b in H['bodies']: solid.append(box(X + b[0], X + b[1], b[2], b[3], -R - 0.4, b[4], clay))
    for p in H['parapets']: solid.append(box(X + p[0], X + p[1], p[2], p[3], p[4] - 0.02, p[4] + p[5], clay))
    for a in H['adds']:
        if a[3] < 0.45 or a[4] > 1 or a[1] <= 0.3: solid.append(box(X + a[0], X + a[1], a[2], a[3], a[4], a[5], clay))
    for x, y, r, z, h in H.get('rounds', []): solid.append(cyl(X + x, y, r, -R - 0.4, z, clay)); w = cyl(X + x, y, r, z - 0.02, z + h, clay); c = cyl(X + x, y, r - 0.3, z - 0.01, z + h + 1, clay); q = w.modifiers.new('c', 'BOOLEAN'); q.operation = 'DIFFERENCE'; q.object = c; c.hide_render = True
    for s in H['stairs']:
        if s.get('out'):
            for i in range(s['n']): a = s['start'][1] + i * s['run']; solid.append(box(X + s['start'][0] - s['w'] / 2, X + s['start'][0] + s['w'] / 2, a, T, -0.1, s['z'] + (i + 1) * s['rise'], clay))
    for r in H['rooms'].values():
        if r[6] == 'porch': box(X + r[0], X + r[1], r[2] - 0.9 if 'loggia' in H['rooms'] and r[4] > 1 else r[2], r[3] + 0.1, r[4], r[5], clay, cut)
    for x, y, d, w, h, z, k in H['openings']:
        if k == 'pass' : continue
        a, b = (w / 2, 0.30) if d[1] else (0.30, w / 2); m = WOOD if k in ('door', 'gate') else DARK; box(X + x - a, X + x + a, y - b, y + b, z, z + h, m); box(X + x - a * (1.12 if d[1] else 1) , X + x + a * (1.12 if d[1] else 1), y - b * (1 if d[1] else 1.12) - 0.02, y + b, z + h, z + h + 0.12, WOOD)
    if cut.objects:
        for o in solid: q = o.modifiers.new('c', 'BOOLEAN'); q.operation = 'DIFFERENCE'; q.operand_type = 'COLLECTION'; q.collection = cut
    for x, y, z0, z1 in H['posts']: cyl(X + x, y, 0.09, z0, z1 + 0.2, WOOD)
    box(X - 0.05, X + W + 0.05, -0.05, T + 0.05, -R - 7.4, -R - 0.3, STONE); X += W + 2.5
X -= 2.5; g = bpy.data.meshes.new('g'); s = 0.45; g.from_pydata([(-60, -40, -R - 0.1 - 40 * s), (X + 60, -40, -R - 0.1 - 40 * s), (X + 60, 0, -R - 0.1), (-60, 0, -R - 0.1), (X + 60, 50, -R + 50 * s), (-60, 50, -R + 50 * s)], [], [(0, 1, 2, 3), (3, 2, 4, 5)]); g.materials.append(mat('g', (0.33, 0.27, 0.19))); sc.collection.objects.link(bpy.data.objects.new('g', g))
su = bpy.data.lights.new('s', 'SUN'); su.energy = 3.6; su.angle = 0.02; so = bpy.data.objects.new('s', su); so.rotation_euler = (0.85, 0.1, -0.6); sc.collection.objects.link(so)
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes['Background'].inputs[0].default_value = (0.45, 0.58, 0.78, 1); wd.node_tree.nodes['Background'].inputs[1].default_value = 0.65
c = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); e, t = Vector((X * 0.36, -X * 0.74, 12.0)), Vector((X * 0.485, 2.5, 0.6)); co.location = e; co.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler(); c.angle = math.radians(68); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1920, 760; sc.view_settings.view_transform = 'AgX'; sc.render.filepath = OUTP
p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'HIP'; p.get_devices()
for d in p.devices: d.use = d.type != 'CPU'
sc.cycles.device = 'GPU'
bpy.ops.render.render(write_still=True)
