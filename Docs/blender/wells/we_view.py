"""Pictures of a model with the materials its .xob.meta names (MatPBRBasic and MatPBRMulti, as the engine mixes them).
  blender --factory-startup -b --python-exit-code 1 --python we_view.py -- <fbx> <xob.meta> <out dir> <tag> "<{name: (eye, target, fov[, lamp energy])}>"
Env: WE_ROOTS folders to look for resources in, first match wins (staging before addon), WE_RES 1100x850, WE_SAMPLES 32, WE_PROPS json [[fbx, meta, [x, y, z], yaw, scale]], WE_GREY 1, WE_LOD 0, WE_PIT 0.9 = no ground inside that radius, WE_SLOPE degrees the ground falls towards +x"""
import bpy, json, math, os, re, sys
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); GAME = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_wells', 'vanilla')
a = sys.argv[sys.argv.index('--') + 1:]; FBX, META, OUT, TAG = a[:4]; SHOTS = eval(a[4]); LOD = os.environ.get('WE_LOD', '0'); GREY = os.environ.get('WE_GREY') == '1'
ROOTS = [r for r in os.environ.get('WE_ROOTS', '').split(';') if r] + [ADDON, GAME]; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene


TERRAIN = 'Assets/Props/Bamiyan/Data/Bamiyan_Mudbrick.emat'


def res(p):
    p = re.sub(r'^\{\w+\}', '', p)
    for r in ROOTS:
        for q in ([p[:-5] + e for e in ('.tif', '.png', '.tga')] if p.endswith('.edds') else [p]):
            f = os.path.join(r, q)
            if os.path.exists(f): return f
    print('MISSING', p)


def parse(f):
    """emat or meta text -> nested dict; repeated keys get #n"""
    tk = re.findall(r'"[^"]*"|[{}]|[^\s{}"]+|\n', open(f, encoding='utf-8').read()); st = [{}]; line = []; n = 0
    for t in tk + ['\n']:
        if t == '{':
            k = line[0] if line else '_'; d = {'_h': line}; n += 1; st[-1][k if k not in st[-1] else '%s#%d' % (k, n)] = d; st.append(d); line = []
        elif t in ('}', '\n'):
            if line: k = line[0]; n += 1; st[-1][k if k not in st[-1] else '%s#%d' % (k, n)] = [v.strip('"') for v in line[1:]]; line = []
            if t == '}': st.pop()
        else: line.append(t)
    return st[0]


def build(m, f):
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new; out = N('ShaderNodeOutputMaterial'); bs = N('ShaderNodeBsdfPrincipled'); L(bs.outputs[0], out.inputs[0]); bs.inputs['Roughness'].default_value = 0.9
    bs.inputs['Base Color'].default_value = (0.4, 0.38, 0.36, 1)
    if not f: bs.inputs['Base Color'].default_value = (0.8, 0, 0.8, 1); return
    r = parse(f); kind = next(k for k in r); r = r[kind]; g = lambda k, d=1.0: float(r[k][0]) if k in r else d

    def uvm(k):
        t = r.get(k); return (float(t.get('TilingU', [1])[0]), float(t.get('TilingV', [1])[0]), float(t.get('OffsetU', [0])[0]), float(t.get('OffsetV', [0])[0])) if t else (1, 1, 0, 0)

    def tex(p, cs, s=(1, 1, 0, 0), ch=0):
        t = N('ShaderNodeTexImage'); q = res(p)
        if q: t.image = bpy.data.images.load(q, check_existing=True); t.image.colorspace_settings.name = cs; t.image.alpha_mode = 'CHANNEL_PACKED'
        u = N('ShaderNodeUVMap'); u.uv_map = UV[min(ch, len(UV) - 1)]; mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (s[0], s[1], 1); mp.inputs['Location'].default_value = (s[2], s[3], 0); L(u.outputs[0], mp.inputs[0]); L(mp.outputs[0], t.inputs[0]); return t

    def mth(op, x, y=None, clamp=False):
        n = N('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for k, v in enumerate((x, y)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L(v, n.inputs[k])
        return n.outputs[0]

    def nrm(col, ch, p=1.0):
        s, c = N('ShaderNodeSeparateColor'), N('ShaderNodeCombineColor'); L(col, s.inputs[0]); x, y = s.outputs[0], mth('SUBTRACT', 1.0, s.outputs[1]); X, Y = mth('SUBTRACT', mth('MULTIPLY', x, 2.0), 1.0), mth('SUBTRACT', mth('MULTIPLY', y, 2.0), 1.0)
        z = mth('SQRT', mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('ADD', mth('MULTIPLY', X, X), mth('MULTIPLY', Y, Y))), 0.0)); L(x, c.inputs[0]); L(y, c.inputs[1]); L(mth('ADD', mth('MULTIPLY', z, 0.5), 0.5), c.inputs[2]); n = N('ShaderNodeNormalMap'); n.uv_map = UV[min(ch, len(UV) - 1)]; n.inputs['Strength'].default_value = p; L(c.outputs[0], n.inputs['Color']); return n.outputs[0]

    def mix(w, p, q, mode='MIX'):
        x = N('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = mode
        for k, v in ((0, w), (6, p), (7, q)):
            if isinstance(v, (float, tuple)): x.inputs[k].default_value = v
            else: L(v, x.inputs[k])
        return x.outputs[2]
    vm = lambda op, p, q=None: (lambda n: (setattr(n, 'operation', op), L(p, n.inputs[0]), q is not None and L(q, n.inputs[1]), n.outputs[0])[-1])(N('ShaderNodeVectorMath')); GN = N('ShaderNodeNewGeometry').outputs['Normal']
    add = lambda n1, n2: vm('NORMALIZE', vm('ADD', n1, vm('SUBTRACT', n2, GN)))
    col = lambda k: tuple(float(v) for v in (r[k] if k in r else [1, 1, 1])[:3]) + (1.0,)
    if kind == 'MatTerrainObject':                             # vertex colour 1 = its own maps, 0 = the terrain (here: the same material as the plane around it)
        t = tex(r['BCRMap'][0], 'sRGB', uvm('GlobalMapsUVTransform')); q = tex(r['NMOMap'][0], 'Non-Color', uvm('GlobalMapsUVTransform')); T = parse(res(TERRAIN))['MatPBRBasic']; t2 = N('ShaderNodeTexImage'); t2.image = bpy.data.images.load(res(T['BCRMap'][0]), check_existing=True); po = N('ShaderNodeNewGeometry'); sc_ = N('ShaderNodeVectorMath'); sc_.operation = 'SCALE'; sc_.inputs['Scale'].default_value = 0.5; L(po.outputs['Position'], sc_.inputs[0]); L(sc_.outputs[0], t2.inputs[0])
        vc = N('ShaderNodeVertexColor'); vc.layer_name = 'Col'; se = N('ShaderNodeSeparateColor'); L(vc.outputs[0], se.inputs[0]); own = mix(0.8, mix(1.0, t.outputs[0], col('Color'), 'MULTIPLY'), q.outputs[1], 'MULTIPLY'); c = mix(se.outputs[0], mix(1.0, t2.outputs[0], tuple(float(x) for x in T.get('Color', [1, 1, 1])[:3]) + (1.0,), 'MULTIPLY'), own); L(mth('ADD', mth('MULTIPLY', se.outputs[0], t.outputs[1]), mth('MULTIPLY', mth('SUBTRACT', 1.0, se.outputs[0]), t2.outputs[1])), bs.inputs['Roughness']); n = nrm(q.outputs[0], 0)
        if not GREY: L(c, bs.inputs['Base Color'])
        L(n, bs.inputs['Normal']); return
    if kind == 'MatPBRBasic':
        s = uvm('GlobalMapsUVTransform'); sn = uvm('GlobalNMOUVTransform') if 'GlobalNMOUVTransform' in r else s; t = tex(r['BCRMap'][0], 'sRGB', s); c = mix(1.0, t.outputs[0], col('Color'), 'MULTIPLY'); rough = mth('MULTIPLY', t.outputs[1], g('RoughnessScale'), True); n = GN
        if 'NMOMap' in r:
            q = tex(r['NMOMap'][0], 'Non-Color', sn); n = nrm(q.outputs[0], 0, g('NormalPower')); sp = N('ShaderNodeSeparateColor'); L(q.outputs[0], sp.inputs[0]); L(mth('MULTIPLY', sp.outputs[2], g('MetalnessScale', 1.0)), bs.inputs['Metallic']); c = mix(0.7, c, q.outputs[1], 'MULTIPLY')
        if 'DetailNormalMap' in r and res(r['DetailNormalMap'][0]): n = add(n, nrm(tex(r['DetailNormalMap'][0], 'Non-Color', uvm('DetailNormalMapUVTransform')).outputs[0], 0, g('DetailNormalPower')))
    else:
        set_ = lambda k: 1 if r.get(k, ['', '1'])[-1].strip('" ') in ('2', 'set 2') or ' '.join(r.get(k, [])).endswith('2') else 0; cm, cn = set_('UVSrcGlobalMaps'), set_('UVSrcGlobNormal'); q = tex(r['GlobalNMOMap'][0], 'Non-Color', uvm('GlobalNMOUVTransform'), cn); mk = N('ShaderNodeSeparateColor'); L(tex(r['MaskMap'][0], 'Non-Color', uvm('GlobalMapsUVTransform'), cm).outputs[0], mk.inputs[0]); cur = None
        for i in range(1, 5):
            if 'BCR_%d' % i not in r: continue
            s = uvm('UVTransform_%d' % i); c1, n1 = tex(r['BCR_%d' % i][0], 'sRGB', s), tex(r['NMO_%d' % i][0], 'Non-Color', s); v = (mix(0.8, mix(1.0, c1.outputs[0], col('Color_%d' % i), 'MULTIPLY'), n1.outputs[1], 'MULTIPLY'), n1.outputs[0], mth('MULTIPLY', c1.outputs[1], g('Roughness_%d' % i)))
            cur = v if cur is None else tuple(mix(mk.outputs[i - 2], p, w) for p, w in zip(cur, v))
        c = mix(g('GlobalLayerGlobalAO', 0.7), cur[0], q.outputs[1], 'MULTIPLY'); rough = cur[2]; n = add(nrm(q.outputs[0], cn, g('NormalPower')), nrm(cur[1], 0))
    if not GREY: L(c, bs.inputs['Base Color']); L(rough, bs.inputs['Roughness'])
    L(n, bs.inputs['Normal'])


def put(fbx, meta, M=Matrix(), col=False):
    global UV
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=fbx, colors_type='LINEAR'); new = [o for o in bpy.data.objects if o not in old]; vis = [o for o in new if o.type == 'MESH' and not re.match(r'U(BX|TM|CX|CS|SP|CL)_|BOXVOL|BSP|PRT', o.name)]; vis = [o for o in vis if re.search('LOD%s$' % LOD, o.name)] or [o for o in vis if 'LOD' not in o.name]
    asg = dict(re.findall(r'SourceMaterial "([^"]+)"\s+AssignedMaterial "([^"]+)"', open(meta, encoding='utf-8').read()))
    for o in vis:
        o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = M; UV = [u.name for u in o.data.uv_layers] or ['UVMap']
        for m in o.data.materials: k = m.name.split('.')[0]; f = asg.get(k); f = f and res(f); build(m, f)
    for o in new:
        if o not in vis: bpy.data.objects.remove(o)


put(FBX, META)
for f, m, p, yaw, s in json.loads(os.environ.get('WE_PROPS', '[]')): put(f, m, Matrix.Translation(p) @ Matrix.Rotation(-math.radians(yaw), 4, 'Z') @ Matrix.Scale(s, 4))
sc.render.engine = 'CYCLES'
try:
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'HIP'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'HIP'
    sc.cycles.device = 'GPU'
except Exception as e: print('no GPU', e)
sc.cycles.samples = int(os.environ.get('WE_SAMPLES', '32')); sc.cycles.use_denoising = True; sc.render.use_persistent_data = True; sc.render.resolution_x, sc.render.resolution_y = [int(v) for v in os.environ.get('WE_RES', '1100x850').split('x')]; sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.50, 0.62, 0.85, 1); bg.inputs[1].default_value = 0.9
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.data.energy = 4.2; sun.data.angle = 0.01; sun.data.color = (1, 0.93, 0.82); sun.rotation_euler = Vector((-0.55, 0.62, -0.72)).to_track_quat('-Z', 'Y').to_euler()
n = 64; b = 30; r0 = float(os.environ.get('WE_PIT', 0)); sl = math.tan(math.radians(float(os.environ.get('WE_SLOPE', 0)))); P = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), -sl * r * math.cos(2 * math.pi * i / n)) for r in (r0, b) for i in range(n)]; gm = bpy.data.meshes.new('gr'); gm.from_pydata(P, [], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]); gm.flip_normals(); gr = bpy.data.objects.new('gr', gm); sc.collection.objects.link(gr); gm.uv_layers.new(name='UVMap')
for l in gm.loops: v = gm.vertices[l.vertex_index].co; gm.uv_layers[0].data[l.index].uv = (v.x / 2, v.y / 2)
m = bpy.data.materials.new('gr'); gm.materials.append(m); UV = ['UVMap']; build(m, res(TERRAIN)) if not GREY else build(m, None)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = 0.02; lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT')); sc.collection.objects.link(lamp); lamp.data.shadow_soft_size = 0.2
for k, s in SHOTS.items():
    e, t, fov = Vector(s[0]), Vector(s[1]), s[2]; cam.location = e; cam.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler(); cam.data.angle = math.radians(fov); lamp.location = e + Vector((0.1, 0, 0.15)); lamp.data.energy = s[3] if len(s) > 3 else 0.0
    sc.render.filepath = os.path.join(OUT, '%s_%s.png' % (TAG, k)); bpy.ops.render.render(write_still=True); print('SHOT', k)
