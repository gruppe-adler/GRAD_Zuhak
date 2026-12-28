"""Pictures of a staged compound: the shipped layers, masks and baked normals as MatPBRMulti mixes them, or plain grey.
  blender --factory-startup -b --python-exit-code 1 --python ch_render.py -- <id> <out dir> <tag> <mode full|clay> [shot,shot...]
Env: CH_SHOTS, CH_LOD 0, CH_RESXY 1280x800, CH_SAMPLES 24, CH_DEV CPU for a busy card"""
import bpy, math, os, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
from ch_layers import *
a = sys.argv[sys.argv.index('--') + 1:]; ID, OUTD, TAG, MODE = a[:4]; WANT = a[4].split(',') if len(a) > 4 else None
H = (HOUSES.get(ID) or EXTRA[ID]); NAME = PREFIX + ID; KIT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'); B = os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', NAME); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); os.makedirs(OUTD, exist_ok=True)
LOD = os.environ.get('CH_LOD', '0')
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(B, NAME + '.fbx')); sc = bpy.context.scene
ob = None
for o in list(bpy.data.objects):
    if o.name == '%s_LOD%s' % (NAME, LOD): ob = o
    else: bpy.data.objects.remove(o)


def img(p, cs):
    if not os.path.isabs(p) and not os.path.exists(os.path.join(ADDON, p)): p = os.path.join(KIT, os.path.basename(p))      # not installed yet
    i = bpy.data.images.load(p if os.path.isabs(p) else os.path.join(ADDON, p), check_existing=True); i.colorspace_settings.name = cs; i.alpha_mode = 'CHANNEL_PACKED'; return i


def mat(m, slot):
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new
    out = N('ShaderNodeOutputMaterial'); bs = N('ShaderNodeBsdfPrincipled'); L(bs.outputs[0], out.inputs[0]); bs.inputs['Roughness'].default_value = 0.92; bs.inputs['Specular IOR Level'].default_value = 0.25; bs.inputs['Base Color'].default_value = (0.42, 0.36, 0.30, 1)

    def tex(p, cs, uv, s=1.0):
        t = N('ShaderNodeTexImage'); t.image = img(p, cs); u = N('ShaderNodeUVMap'); u.uv_map = uv; mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (s, s, 1); L(u.outputs[0], mp.inputs[0]); L(mp.outputs[0], t.inputs[0]); return t

    def mth(op, x, y=None):
        n = N('ShaderNodeMath'); n.operation = op
        for k, v in enumerate((x, y)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L(v, n.inputs[k])
        return n.outputs[0]

    def nrm(col, uv):
        s, c = N('ShaderNodeSeparateColor'), N('ShaderNodeCombineColor'); L(col, s.inputs[0]); x, y = s.outputs[0], mth('SUBTRACT', 1.0, s.outputs[1]); X, Y = mth('SUBTRACT', mth('MULTIPLY', x, 2.0), 1.0), mth('SUBTRACT', mth('MULTIPLY', y, 2.0), 1.0)
        z = mth('SQRT', mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('ADD', mth('MULTIPLY', X, X), mth('MULTIPLY', Y, Y))), 0.0)); L(x, c.inputs[0]); L(y, c.inputs[1]); L(mth('ADD', mth('MULTIPLY', z, 0.5), 0.5), c.inputs[2]); n = N('ShaderNodeNormalMap'); n.uv_map = uv; L(c.outputs[0], n.inputs['Color']); return n.outputs[0]

    def mix(w, p, q, mode='MIX'):
        x = N('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode
        for k, v in ((0, w), (6, p), (7, q)):
            if isinstance(v, (float, tuple)): x.inputs[k].default_value = v
            else: L(v, x.inputs[k])
        return x.outputs[2]
    vm = lambda op, p, q=None: (lambda n: (setattr(n, 'operation', op), L(p, n.inputs[0]), q is not None and L(q, n.inputs[1]), n.outputs[0])[-1])(N('ShaderNodeVectorMath'))
    if slot in SIMPLE and slot not in TILED:
        s = SIMPLE[slot]
        if MODE == 'clay': bs.inputs['Base Color'].default_value = (0.16, 0.11, 0.07, 1); return
        t = tex(s['tif'] + '_BCR' + s.get('ext', '.tif'), 'sRGB', 'Float2', s['tile']); L(mix(1.0, t.outputs[0], (*s['color'], 1), 'MULTIPLY'), bs.inputs['Base Color']); L(nrm(tex(s['tif'] + '_NMO' + s.get('ext', '.tif'), 'Non-Color', 'Float2', s['tile']).outputs[0], 'Float2'), bs.inputs['Normal']); return
    tl = TILED.get(slot); guv, gs = ('Float2', tl['mask']) if tl else ('Atlas', 1.0)      # matting and poles: mask and relief repeat on UV set 1
    door = slot.startswith('ClayCompound_Door') or slot in OWN or bool(tl); fn = os.path.join(KIT, slot) if door else os.path.join(B, '%s_%s' % (NAME, slot)); has = os.path.exists(fn + '_NMO.tif')
    if not has: return
    g = tex(fn + '_NMO.tif', 'Non-Color', guv, gs); nb = nrm(g.outputs[0], guv)
    if MODE == 'clay': L(nb, bs.inputs['Normal']); return
    ms = N('ShaderNodeSeparateColor'); L(tex(fn + '_MASK.tif', 'Non-Color', guv, gs).outputs[0], ms.inputs[0]); cur = None
    for i, ly in enumerate(tl['layers'] if tl else OWN.get(slot, DOOR_LAYERS) if door else layers(ID, slot)):
        c, n = tex(ly['tif'] + '_BCR.tif', 'sRGB', 'Float2', ly['tile']), tex(ly.get('nmo', ly['tif']) + '_NMO.tif', 'Non-Color', 'Float2', ly['tile']); v = (mix(1.0, c.outputs[0], (*ly['color'], 1), 'MULTIPLY'), n.outputs[0], c.outputs[1])
        cur = v if cur is None else tuple(mix(ms.outputs[i - 1], p, q) for p, q in zip(cur, v))
    L(mix(0.7, cur[0], g.outputs[1], 'MULTIPLY'), bs.inputs['Base Color']); L(cur[2], bs.inputs['Roughness']); L(vm('NORMALIZE', vm('ADD', nb, vm('SUBTRACT', nrm(cur[1], 'Float2'), N('ShaderNodeNewGeometry').outputs['Normal']))), bs.inputs['Normal'])


DM = {}                                                        # the doors as the prefab hangs them, every second one open
for k in ('DoorFrame', 'Door_A', 'Door_B'):
    f = os.path.join(KIT, 'ClayCompound_%s.fbx' % k)
    if MODE == 'full' and os.path.exists(f):
        old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f)
        for o in set(bpy.data.objects) - old:
            if o.name.endswith('LOD0'): o.data.transform(o.matrix_world); DM[k] = o.data
            bpy.data.objects.remove(o)
for i, o in enumerate([o for o in H['openings'] if o[6] == 'door'] if len(DM) == 3 else []):
    T = Matrix.Translation((o[0] + o[2][0] * 0.15, o[1] + o[2][1] * 0.15, o[5])) @ Matrix.Rotation(-math.atan2(o[2][0], o[2][1]), 4, 'Z')
    for me, m in ((DM['DoorFrame'], T), (DM['Door_A' if i % 2 else 'Door_B'], T @ Matrix.Translation((-0.4725, 0, 0)) @ Matrix.Rotation(math.radians((0, 82, 0, 35)[i % 4]), 4, 'Z'))): x = bpy.data.objects.new('door', me); x.matrix_world = m; sc.collection.objects.link(x)
if ID == 'Latrine':                                           # its flap (CH_FLAP degrees open) and the pile, as the prefab holds them
    T = Matrix(((0, 0, -1, FLAP[0]), (0, -1, 0, FLAP[1]), (-1, 0, 0, FLAP[2]), (0, 0, 0, 1)))
    for k, m in (('LatrineFlapFrame', T), ('LatrineFlap', T @ Matrix.Rotation(math.radians(float(os.environ.get('CH_FLAP', '0'))), 4, 'Z')), ('LatrinePile', Matrix.Translation(PILE))):
        old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.dirname(B), 'ClayCompound_%s.fbx' % k))
        for o in set(bpy.data.objects) - old:
            if o.name.endswith('LOD0'): o.data.transform(o.matrix_world); o.matrix_world = m; DM[k] = o.data
            else: bpy.data.objects.remove(o)
if os.environ.get('CH_LATRINE') and ID != 'Latrine':          # the latrine where latrine.json puts it, clay colour only
    import json
    x, y, w = json.load(open(os.path.join(HERE, 'latrine.json')))[ID]; old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.dirname(os.path.dirname(FBX)) if 'FBX' in globals() else os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_clay_houses', 'build'), 'ClayCompound_Latrine', 'ClayCompound_Latrine.fbx'))
    for q in set(bpy.data.objects) - old:
        if not q.name.startswith('ClayCompound_Latrine_LOD0'): bpy.data.objects.remove(q); continue
        q.matrix_world = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(-math.radians(w), 4, 'Z') @ q.matrix_world; q.data.materials.clear(); m = bpy.data.materials.new('TT_latrine'); m.use_nodes = True; next(b for b in m.node_tree.nodes if b.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.33, .21, .13, 1); q.data.materials.append(m)
if os.environ.get('CH_PROPS'):                                # npz with prop shapes (plain colours) + kitchens.json: the furnished rooms
    import numpy as np, json, re
    z = np.load(os.environ['CH_PROPS']); COL = [('Mudbrick', (.36, .23, .14)), ('Deg|Kettle|Bucket|Basin|Tea|Jerry', (.10, .10, .11)), ('Kindl', (.20, .13, .08)), ('Dung', (.13, .10, .06)), ('Naan', (.60, .38, .17)), ('Sack', (.42, .34, .22)), ('Cup|Bowl|Dish|Jars', (.30, .42, .48)), ('Melon', (.45, .40, .10)), ('', (.30, .20, .11))]
    for p, x, y, h, yaw, s, n in json.load(open(os.path.join(HERE, *(('..', 'terrace_houses') if ZO else ()), 'kitchens.json'))).get(ID, []):
        k = re.sub(r'\W', '_', p); me = bpy.data.meshes.new('prop'); me.from_pydata(z[k + '|V'].tolist(), [], z[k + '|F'].tolist()); me.validate(); m = bpy.data.materials.new('TT_prop'); m.use_nodes = True; b_ = next(q for q in m.node_tree.nodes if q.type == 'BSDF_PRINCIPLED'); b_.inputs['Base Color'].default_value = (*next(c for r_, c in COL if re.search(r_, n)), 1); b_.inputs['Roughness'].default_value = 0.7; me.materials.append(m)
        w_ = bpy.data.objects.new('prop', me); w_.matrix_world = Matrix.Translation((x, y, h)) @ Matrix.Rotation(-math.radians(yaw), 4, 'Z') @ Matrix.Scale(s, 4); sc.collection.objects.link(w_)
if ID == 'WaterMill':                                         # its turning part and a flume (../river_pieces)
    for k, at in (('GZ_WaterMill_01_Rotor', (1.8, -0.30, 0)), ('GZ_WaterMill_01_Shoe', (1.8, -1.221, 0.8031)), ('GZ_MillFlume_4m', (1.8, -6.55, 1.29))):
        f = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_river_pieces', 'build', k + '.fbx'); old = set(bpy.data.objects)
        if not os.path.exists(f): continue
        bpy.ops.import_scene.fbx(filepath=f)
        for o in set(bpy.data.objects) - old:
            if o.name.endswith('LOD0'): o.data.transform(o.matrix_world); o.matrix_world = Matrix.Translation(at); o.data.uv_layers[0].name = 'Float2'; DM[k] = o.data
            else: bpy.data.objects.remove(o)
for s in list(ob.data.materials) + [m for d in DM.values() for m in d.materials]: mat(s, s.name.split('.')[0].replace(NAME + '_', ''))
sc.render.engine = 'CYCLES'
try:
    assert os.environ.get('CH_DEV') != 'CPU'
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'HIP'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'HIP'
    sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
sc.cycles.samples = int(os.environ.get('CH_SAMPLES', '24')); sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5; sc.render.use_persistent_data = True; sc.render.resolution_x, sc.render.resolution_y = [int(v) for v in os.environ.get('CH_RESXY', '1280x800').split('x')]; sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.50, 0.62, 0.85, 1)
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 4.2; sun.data.angle = 0.01; sun.data.color = (1, 0.93, 0.82); sun.rotation_euler = Vector((-0.55, 0.62 if ZO else -0.62, -0.62)).to_track_quat('-Z', 'Y').to_euler()
# ground with the hole one cuts for the stairs
gm = bpy.data.meshes.new('gr'); b = 60; gm.from_pydata([(-b, -b, -ZO), (b, -b, -ZO), (b, b, -ZO), (-b, b, -ZO)], [], [(0, 1, 2, 3)]); gr = bpy.data.objects.new('gr', gm); sc.collection.objects.link(gr); m = bpy.data.materials.new('gr'); m.use_nodes = True; next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.36, 0.26, 0.16, 1); gm.materials.append(m)
if ID == 'WaterMill':                                         # it stands at a bank: the ditch arrives above and behind, the water leaves 1.3 m below the door
    st = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, (v - a) / (b - a)))); n_ = 201; q = lambda i: -20 + 40 * i / (n_ - 1)
    def hg(x, y): lo_ = -1.32 * st(-1.0, 0.75, x) - 0.02; BK = 4.0 if os.environ.get('CH_FLUME') else 0; bk = st(-5.2 - BK, -6.7 - BK, y); return max(lo_ + (1.13 - lo_) * bk, (0.10 + 1.0 * st(-2.2, -6.2, y + BK)) if x > 2.72 and y < -2.1 else -9) + 0.05 * math.sin(2.1 * x + y) * math.sin(1.7 * y)
    vs = [(q(i), q(j), hg(q(i), q(j))) for i in range(n_) for j in range(n_)]; gm.clear_geometry(); gm.from_pydata(vs, [], [(i * n_ + j, (i + 1) * n_ + j, (i + 1) * n_ + j + 1, i * n_ + j + 1) for i in range(n_ - 1) for j in range(n_ - 1)]); gm.update()
bx = [min(q[0] for q in H['bodies']), max(q[1] for q in H['bodies']), min(q[2] for q in H['bodies']), max(q[3] for q in H['bodies'])]; cx, cy = (bx[0] + bx[1]) / 2, (bx[2] + bx[3]) / 2; R = max(bx[1] - bx[0], bx[3] - bx[2])
SH = {'over': ((cx + R * 0.62, cy + R * 0.95, R * 0.52), (cx, cy, 0.6), 48, 'd'), 'over2': ((cx - R * 0.8, cy + R * 0.75, R * 0.42), (cx, cy, 0.8), 48, 'd'), 'back': ((cx - R * 0.6, cy - R * 0.9, R * 0.35), (cx, cy, 0.8), 48, 'd'), 'top': ((cx, cy - 0.1, R * 1.35), (cx, cy, 0), 44, 'd')}
SH.update({k: (*v, 'd') for k, v in VIEWS.get(ID, {'out': {}, 'in': {}, 'cellar': {}})['out'].items()}); SH.update({k: (*v, 'i') for k, v in VIEWS.get(ID, {'out': {}, 'in': {}, 'cellar': {}})['in'].items()}); SH.update({k: (*v, 'c') for k, v in VIEWS.get(ID, {'out': {}, 'in': {}, 'cellar': {}})['cellar'].items()})
if os.environ.get('CH_SHOTS'): SH = eval(os.environ['CH_SHOTS']); WANT = None      # own cameras: {'name': (eye, target, fov, 'd' outside | 'i' room | 'c' cellar)}
for nm, (eye, tg, fov, kind) in SH.items():
    if WANT and nm not in WANT: continue
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); eye, tg = Vector(eye), Vector(tg); cam.location = eye; cam.rotation_euler = (tg - eye).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov); cam.data.clip_start = 0.03; sc.camera = cam
    gr.hide_render = kind != 'd'; bg.inputs[1].default_value = {'d': 0.55, 'i': 0.55, 'c': 0.0}[kind]; sun.hide_render = kind == 'c'; sc.view_settings.exposure = {'d': -0.1, 'i': float(os.environ.get('CH_EXP', '1.3')), 'c': 1.0}[kind]; ls = []
    if kind != 'd':
        l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT')); sc.collection.objects.link(l); f = (tg - eye).normalized(); l.location = eye + f * 0.35 + Vector((0, 0, 0.30)); l.data.energy = 22 if kind == 'i' else 45; l.data.shadow_soft_size = 0.08; l.data.color = (1, 0.88, 0.72); ls.append(l)
    sc.render.filepath = os.path.join(OUTD, '%s_%s_%s%s.png' % (ID, nm, TAG, '' if LOD == '0' else '_lod' + LOD)); bpy.ops.render.render(write_still=True)
    for o in ls + [cam]: bpy.data.objects.remove(o)
print('RENDERS DONE')
