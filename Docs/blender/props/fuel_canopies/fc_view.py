"""Pictures of the canopies with their engine materials (bk_mat.py of the barracks).
  blender --factory-startup -b --python-exit-code 1 --python fc_view.py -- <staging or addon root> "<Blue,Gray>" <out dir> <tag> "<{name: (eye, target, fov)}>"
With both, they stand as at the fuel station: 3.565 m apart. FC_LOD 0..3, FC_RES, FC_SAMPLES, FC_GROUND 0 = without ground"""
import bpy, math, os, re, sys
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'barracks')]; import bk_mat, fc_wind
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')); DOCS = os.path.join(os.path.expanduser('~'), 'Documents'); ROOT, WHO, OUT, TAG, SHOTS = sys.argv[sys.argv.index('--') + 1:][:5]; bk_mat.ROOTS = [ROOT, ADDON] + [os.path.join(DOCS, d, 'vanilla') for d in ('Shashpul_barracks', 'Shashpul_wells')]; LOD = os.environ.get('FC_LOD', '0')
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; P = 'Assets/Props/Bamiyan/'
WIND = eval(os.environ.get('FC_WIND', 'None'))                 # (speed, degrees, phase): the roof as the wind bends it
for i, k in enumerate(WHO.split(',')):
    for part in ('_Frame', '_Cloth'):
        n = 'Bamiyan_FuelCanopy_' + k + part; old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, P + n + '.fbx'), colors_type='LINEAR'); new = [o for o in bpy.data.objects if o not in old]; asg = dict(re.findall(r'SourceMaterial "([^"]+)"\s+AssignedMaterial "([^"]+)"', open(os.path.join(ROOT, P + n + '.xob.meta'), encoding='utf-8').read())); rest = {}
        for o in new:
            if o.type == 'ARMATURE': rest = {b.name: o.matrix_world @ b.head_local for b in o.data.bones}
        names = [b for b in rest if b != 'root']
        for o in new:
            if o.type != 'MESH': continue
            if not o.name.split('.')[0].endswith('LOD' + LOD): bpy.data.objects.remove(o); continue
            o.modifiers.clear(); M = o.matrix_world.copy(); o.parent = None; o.data.transform(M); o.matrix_world = Matrix.Translation((3.565 * i, 0, 0)); bk_mat.UV = [u.name for u in o.data.uv_layers]; bk_mat.TINT = o.data.color_attributes[0].name if len(o.data.color_attributes) else None
            if WIND and rest:
                sp, dg, ph = WIND; a = math.radians(dg); off = {b: fc_wind.offset(b, x, (rest[b][0], rest[b][2], rest[b][1]), (math.cos(a), math.sin(a)), fc_wind.blow(sp), ph) for x, b in enumerate(names)}; gn = {g.index: g.name for g in o.vertex_groups}; NN = [tuple(c.vector) for c in o.data.corner_normals]; print('largest shift mm', round(1000 * max(math.hypot(*v) for v in off.values()), 1))
                for v in o.data.vertices:
                    for g in v.groups:
                        d = off.get(gn[g.group])
                        if d: v.co += Vector((d[0], d[2], d[1])) * g.weight
                o.data.normals_split_custom_set(NN)
            for j, m in enumerate(o.data.materials): m2 = bpy.data.materials.new(m.name + k); bk_mat.build(m2, bk_mat.res(asg[m.name.split('.')[0]])); o.data.materials[j] = m2
        for o in new:
            try: o.type == 'ARMATURE' and bpy.data.objects.remove(o)
            except ReferenceError: pass
sc.render.engine = 'CYCLES'
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'HIP'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'HIP'
    sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
sc.cycles.samples = int(os.environ.get('FC_SAMPLES', '24')); sc.cycles.use_denoising = True; sc.render.use_persistent_data = True; sc.render.resolution_x, sc.render.resolution_y = [int(v) for v in os.environ.get('FC_RES', '1100x760').split('x')]; sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.50, 0.62, 0.85, 1); bg.inputs[1].default_value = 0.9
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 4.2; sun.data.angle = 0.01; sun.data.color = (1, 0.93, 0.82); sun.rotation_euler = Vector((-0.45, 0.62, -0.80)).to_track_quat('-Z', 'Y').to_euler()
if os.environ.get('FC_GROUND') != '0':
    gm = bpy.data.meshes.new('g'); gm.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)]); gr = bpy.data.objects.new('g', gm); sc.collection.objects.link(gr); m = bpy.data.materials.new('g'); m.use_nodes = True; next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.36, 0.29, 0.21, 1); gm.materials.append(m)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = 0.02; os.makedirs(OUT, exist_ok=True)
for k, (e, t, fov) in eval(SHOTS).items(): e, t = Vector(e), Vector(t); cam.location = e; cam.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov); sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (TAG, k)); bpy.ops.render.render(write_still=True); print('SHOT', k)
