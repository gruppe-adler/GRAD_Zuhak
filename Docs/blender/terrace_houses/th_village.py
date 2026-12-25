"""The sample village of th_write.py from the built models: gaps between neighbours (rays) and plain pictures.  blender --factory-startup -b --python-exit-code 1 --python th_village.py"""
import bpy, math, os
import numpy as np, sys
sys.stdout.reconfigure(line_buffering=True)
from mathutils import Vector
from mathutils.bvhtree import BVHTree
S = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_terrace_houses'); R, T = 3.4, 6.4; W = dict(A=10, B=12, C=8, D=10)
HS = [('A', 0, 0), ('B', 12, 0), ('D', 24, 0), ('D', 0, 1), ('C', 12, 1), ('A', 20, 1), ('C', 2, 2), ('B', 12, 2)]
PS = [('Lane', 10, 0, -T), ('Lane', 10, R, 0), ('Lane', 10, 2 * R, T), ('Front', -.45, 0, 0), ('Front', 12.6, 0, 0), ('Front', 21.8, 0, 0), ('Kerb', .02, 2 * R, 4.5), ('Kerb', 33.7, 2 * R, 4.5), ('Kerb', .02, 3 * R, T + 4.5), ('Kerb', 29.7, 3 * R, T + 4.5)]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; ME = {}
for k in 'ABCD': 
    f = os.path.join(S, 'build', 'TerraceHouse_' + k, 'TerraceHouse_%s_engine.fbx' % k); bpy.ops.import_scene.fbx(filepath=f); o = bpy.data.objects['TerraceHouse_%s_LOD0' % k]; o.data.transform(o.matrix_world); ME[k] = o.data; [bpy.data.objects.remove(q) for q in list(bpy.data.objects)]
for k in ('Lane', 'Front', 'Kerb'): bpy.ops.import_scene.fbx(filepath=os.path.join(S, 'build', 'TerraceHouse_' + k, 'TerraceHouse_%s.fbx' % k)); o = bpy.data.objects['TerraceHouse_%s_LOD0' % k]; o.data.transform(o.matrix_world); ME[k] = o.data; [bpy.data.objects.remove(q) for q in list(bpy.data.objects)]
V, F, G, n = [], [], [], 0
for i, (k, x, z, y) in enumerate([(k, x, r * R, r * T) for k, x, r in HS] + PS):
    o = bpy.data.objects.new(k, ME[k]); o.location = (x, y, z); sc.collection.objects.link(o); co = np.array([v.co for v in ME[k].vertices]) + [x, y, z]; V.append(co); F += [tuple(q + n for q in p.vertices) for p in ME[k].polygons]; G += [i] * len(ME[k].polygons); n += len(co)
t = BVHTree.FromPolygons(np.concatenate(V).tolist(), F)
# joints side by side: from the front into the seam; how wide is what one can see into deeper than 25 cm
for r, x in ((0, 24), (1, 20)):          # the joints of the sample; 10-12 is the lane
    w = []
    for z in np.arange(0.25, 6.6, 0.25):
        q = [(round(float(u) * 1000), round(float(d) - 3, 2)) for u in np.arange(-0.12, 0.121, 0.005) if (d := (t.ray_cast(Vector((x + u, r * T - 3, r * R + z)), Vector((0, 1, 0)))[3] or 99)) > 3.45]; w.append(len(q) * 5)
        if q: print('  z %.2f: open from %d to %d mm, depth %.2f to %.2f m' % (z, q[0][0], q[-1][0], min(d for _, d in q), max(d for _, d in q)))
    print('SEAM row %d x %d: widest slit deeper than 45 cm %d mm, at %d of %d heights over 10 mm' % (r, x, max(w), sum(a > 10 for a in w), len(w)))
# floor joint: roof of one row to the foot of the next
for r, a, b in ((1, 0.5, 9.5), (1, 12.5, 29.5), (2, 2.5, 9.5), (2, 12.5, 23.5)):
    d = []
    for x in np.arange(a, b, 0.25):
        z = [t.ray_cast(Vector((x, r * T + v, r * R + R + 1.0)), Vector((0, 0, -1)))[3] for v in np.arange(-0.6, 0.0, 0.03)]; d.append(max((q or 99) for q in z) - 1.0)
    print('YARD row %d x %.1f-%.1f: deepest spot in front of the wall %.2f m under the living floor' % (r, a, b, max(d)))
if os.environ.get('TH_NOPICS'): raise SystemExit(0)      # measurements only
m = bpy.data.materials.new('c'); m.use_nodes = True; next(q for q in m.node_tree.nodes if q.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.44, .33, .22, 1); wd = bpy.data.materials.new('w'); wd.use_nodes = True; next(q for q in wd.node_tree.nodes if q.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.2, .16, .12, 1)
for me in ME.values():
    for i, q in enumerate(me.materials): me.materials[i] = wd if q and ('Wood' in q.name or 'Mat' in q.name) else m
pr = [(-60, -60, 0), (90, -60, 0), (90, 0.4, 0), (-60, .4, 0)]; pv, pf = [], []
for x0, x1, y0, y1, z0, z1 in [(-60, 90, -60, .3, 0, 0), (-60, 0.15, .3, 26, 0.0, 13.6), (33.85, 90, .3, 26, 0.0, 13.6), (-60, 90, 19.0, 60, 10.2, 20)]: b = len(pv); pv += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)]; pf.append((b, b + 1, b + 2, b + 3))
g = bpy.data.meshes.new('g'); g.from_pydata(pv, [], pf); o = bpy.data.objects.new('g', g); g.materials.append(m); sc.collection.objects.link(o)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1500, 900
try: p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'HIP'; p.get_devices(); [setattr(d, 'use', d.type == 'HIP') for d in p.devices]; sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; b = next(q for q in w.node_tree.nodes if q.type == 'BACKGROUND'); b.inputs[0].default_value = (.5, .62, .85, 1); b.inputs[1].default_value = 0.55
s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sc.collection.objects.link(s); s.data.energy = 4; s.rotation_euler = Vector((0.55, 0.62, -0.62)).to_track_quat('-Z', 'Y').to_euler()
for nm, e, tg, f in (('over', (-9, -24, 17), (16, 8, 4), 52), ('yard', (10.9, 0.6, 8.6), (22, 6.8, 7.6), 74), ('seam', (22.6, -3.2, 5.2), (24.1, 0.3, 4.3), 62)):
    if nm not in os.environ.get('TH_PICS', nm): continue
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); c.location = e; c.rotation_euler = (Vector(tg) - Vector(e)).to_track_quat('-Z', 'Y').to_euler(); c.data.angle = math.radians(f); sc.camera = c; c.data.clip_start = 0.02; sc.render.filepath = os.path.join(S, 'pics', 'village_%s.png' % nm); bpy.ops.render.render(write_still=True)
