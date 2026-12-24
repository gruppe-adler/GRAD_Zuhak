"""Before/after pictures of a TT room (rooms quality pass, 2026-12-23). GPU Cycles if there is one.
Unlike rw_preview.py the tiling layers' normals and the baked global normal are both in the shading (as MatPBRMulti adds them),
and the same cameras can be rendered in plain clay to tell mesh faults from map faults.
  blender --factory-startup -b --python-exit-code 1 --python rq_render.py -- <room> <out dir> <tag>=<fbx>[|<texture dir>] ...
Env: RQ_MODES  comma list of full (materials + baked normal), clay (grey + baked normal), geo (grey, no normal map)   [full]
     RQ_SHOTS  comma list of shot names, * allowed (all), RQ_SAMPLES 48, RQ_RES 1280x800, RQ_LOD 0 (or a list 0,1,2), RQ_LIGHT lamp|torch [lamp],
     RQ_DEVICE GPU | CPU [GPU], for a blocked graphics driver
     RQ_CAMS   a json file with extra shots {room: {name: [eye, target, fov]}}
Files: <out dir>/<room>__<shot>__<mode>__<tag>[_lodN].png"""
import bpy, fnmatch, json, math, os, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
a = sys.argv[sys.argv.index('--') + 1:]
ROOM, OUT, MODELS = a[0], a[1], a[2:]
os.makedirs(OUT, exist_ok=True)
MODES = os.environ.get('RQ_MODES', 'full').split(',')
SHOTS = [s for s in os.environ.get('RQ_SHOTS', '').split(',') if s]
SAMPLES = int(os.environ.get('RQ_SAMPLES', '24'))
RX, RY = [int(x) for x in os.environ.get('RQ_RES', '1280x800').split('x')]
LODS_ = [int(x) for x in os.environ.get('RQ_LOD', '0').split(',')]
LIGHT = os.environ.get('RQ_LIGHT', 'lamp')
exec(compile(open(os.path.join(HERE, 'rw_layers.py'), encoding='utf-8').read(), 'rw_layers.py', 'exec'))
LAY = LAYERS.get(ROOM, LAYERS['default'])
# the camera table of rw_preview.py, without running it
_src = open(os.path.join(HERE, 'rw_preview.py'), encoding='utf-8').read()
_src = _src[_src.index('CAMS = {'):_src.index('C = CAMS[ROOM]')]
exec(_src)
C = CAMS[ROOM]
Z = Vector((0, 0, 1))


def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def img(p, cs):
    p = p if os.path.isabs(p) else os.path.join(ADDON, p)
    im = bpy.data.images.load(p, check_existing=True)
    im.colorspace_settings.name = cs
    im.alpha_mode = 'CHANNEL_PACKED'
    return im


def material(uv1, mode, texdir):
    m = bpy.data.materials.new('rq')
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links.new
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Specular IOR Level'].default_value = 0.3
    bs.inputs['Roughness'].default_value = 0.9
    bs.inputs['Base Color'].default_value = (0.32, 0.29, 0.26, 1)

    def nm_node(col, uv):
        s, c = N(nt, 'ShaderNodeSeparateColor'), N(nt, 'ShaderNodeCombineColor')
        i = N(nt, 'ShaderNodeMath', operation='SUBTRACT')
        i.inputs[0].default_value = 1.0
        L(col, s.inputs[0]); L(s.outputs[0], c.inputs[0]); L(s.outputs[1], i.inputs[1]); L(i.outputs[0], c.inputs[1])
        # Z rebuilt from X and Y (the map keeps metalness / AO in B / A)
        def mth(op, x, y=None):
            n = N(nt, 'ShaderNodeMath', operation=op)
            for k, v in enumerate((x, y)):
                if v is None: continue
                if isinstance(v, (int, float)): n.inputs[k].default_value = v
                else: L(v, n.inputs[k])
            return n.outputs[0]
        x = mth('SUBTRACT', mth('MULTIPLY', s.outputs[0], 2.0), 1.0)
        y = mth('SUBTRACT', mth('MULTIPLY', s.outputs[1], 2.0), 1.0)
        z = mth('SQRT', mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('ADD', mth('MULTIPLY', x, x), mth('MULTIPLY', y, y))), 0.0))
        L(mth('ADD', mth('MULTIPLY', z, 0.5), 0.5), c.inputs[2])
        n = N(nt, 'ShaderNodeNormalMap', uv_map=uv)
        L(c.outputs[0], n.inputs['Color'])
        return n.outputs[0]

    def vm(op, x, y=None):
        n = N(nt, 'ShaderNodeVectorMath', operation=op)
        L(x, n.inputs[0])
        if y is not None: L(y, n.inputs[1])
        return n.outputs[0]
    if mode == 'geo':
        return m
    u2 = N(nt, 'ShaderNodeUVMap', uv_map='Atlas').outputs[0]
    tg = N(nt, 'ShaderNodeTexImage'); tg.image = img(os.path.join(texdir, ROOM + '_NMO.tif'), 'Non-Color'); L(u2, tg.inputs[0])
    nb = nm_node(tg.outputs[0], 'Atlas')
    if mode == 'clay':
        L(nb, bs.inputs['Normal'])
        return m
    tm = N(nt, 'ShaderNodeTexImage'); tm.image = img(os.path.join(texdir, ROOM + '_MASK.tif'), 'Non-Color'); L(u2, tm.inputs[0])
    ms = N(nt, 'ShaderNodeSeparateColor'); L(tm.outputs[0], ms.inputs[0])
    u1 = N(nt, 'ShaderNodeUVMap', uv_map=uv1).outputs[0]
    col = nxy = ro = None
    for i, ly in enumerate(LAY):
        mp = N(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (ly['tiling'], ly['tiling'], 1); L(u1, mp.inputs[0])
        tb = N(nt, 'ShaderNodeTexImage'); tb.image = img(ly['tif'][0], 'sRGB'); L(mp.outputs[0], tb.inputs[0])
        tn = N(nt, 'ShaderNodeTexImage'); tn.image = img(ly['tif'][1], 'Non-Color'); L(mp.outputs[0], tn.inputs[0])
        ti = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); ti.inputs[0].default_value = 1
        L(tb.outputs[0], ti.inputs[6]); ti.inputs[7].default_value = tuple(ly['color']) + (1,)
        if col is None:
            col, nxy, ro = ti.outputs[2], tn.outputs[0], tb.outputs[1]
            continue
        w = ms.outputs[i - 1]
        r = []
        for p, q in ((col, ti.outputs[2]), (nxy, tn.outputs[0]), (ro, tb.outputs[1])):
            x = N(nt, 'ShaderNodeMix', data_type='RGBA'); L(w, x.inputs[0]); L(p, x.inputs[6]); L(q, x.inputs[7])
            r.append(x.outputs[2])
        col, nxy, ro = r
    ao = N(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); ao.inputs[0].default_value = 0.7
    L(col, ao.inputs[6]); L(tg.outputs[1], ao.inputs[7]); L(ao.outputs[2], bs.inputs['Base Color'])
    L(ro, bs.inputs['Roughness'])
    geo = N(nt, 'ShaderNodeNewGeometry').outputs['Normal']
    L(vm('NORMALIZE', vm('ADD', nb, vm('SUBTRACT', nm_node(nxy, uv1), geo))), bs.inputs['Normal'])
    return m


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    try:
        assert os.environ.get('RQ_DEVICE', 'GPU') != 'CPU', 'CPU asked for'
        pr = bpy.context.preferences.addons['cycles'].preferences
        pr.compute_device_type = 'HIP'
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == 'HIP'
        s.cycles.device = 'GPU'
    except Exception as e:
        print('no GPU', e)
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 3
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y = RX, RY
    s.view_settings.view_transform = 'AgX'
    s.view_settings.exposure = float(os.environ.get('RQ_EXPOSURE', '1.7'))
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.012, 0.012, 0.014, 1)
    return s


def light(loc, energy, size, col=(1, 1, 1)):
    o = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT'))
    o.data.energy, o.data.shadow_soft_size, o.data.color = energy, size, col
    o.location = loc
    bpy.context.scene.collection.objects.link(o)
    return o


def door_shots(ob_empties, tree):
    """per doorway: the jamb foot, the jamb and the lintel from 45 cm inside the room, and the whole doorway from 2 m"""
    out = {}
    for di, e in enumerate(sorted(ob_empties, key=lambda o: int(o.name.split('.')[0]))):
        o_ = e.matrix_world.to_3x3() @ Z; o_.z = 0; o_.normalize()
        lat = Z.cross(o_); sp = e.matrix_world.translation
        L_ = 1.2
        for side in (1.15, -1.15):
            for h in (1.0, 1.5):
                h_ = tree.ray_cast(sp - o_ * 2.4 + lat * side + Z * (h - sp.z), o_, 2.4)
                if h_[0] is not None and 0.9 < (sp - h_[0]).dot(o_) < 2.2:
                    L_ = (sp - h_[0]).dot(o_)
        wb = Vector((sp.x, sp.y, 0)) - o_ * L_
        out['door%d_foot' % di] = (wb - o_ * 0.42 + lat * 1.05 + Z * 0.62, wb + lat * 0.82 + Z * 0.15, 62)
        out['door%d_footL' % di] = (wb - o_ * 0.42 - lat * 1.05 + Z * 0.62, wb - lat * 0.82 + Z * 0.15, 62)
        out['door%d_jamb' % di] = (wb - o_ * 0.45 + lat * 1.12 + Z * 1.45, wb + lat * 0.84 + Z * 1.2, 62)
        out['door%d_lintel' % di] = (wb - o_ * 0.45 + lat * 0.25 + Z * 1.85, wb + Z * 2.3, 70)
        out['door%d_far6' % di] = (Vector((sp.x, sp.y, 1.6)) + o_ * 6, Vector((sp.x, sp.y, 1.3)), 40)      # LODs: from the next tunnel
        out['door%d_far14' % di] = (Vector((sp.x, sp.y, 1.6)) + o_ * 14, Vector((sp.x, sp.y, 1.3)), 20)
        out['door%d_view' % di] = (wb - o_ * 1.9 + lat * 0.35 + Z * 1.6, wb + Z * 1.1, 80)
    return out


for spec in MODELS:
    tag, rest = spec.split('=', 1)
    path, tex = (rest.split('|') + [None])[:2]
    tex = tex or os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Data')
    for mode, LOD in [(m_, l_) for m_ in MODES for l_ in LODS_]:
        s = setup()
        bpy.ops.import_scene.fbx(filepath=path)
        keep = None
        for o in list(bpy.data.objects):
            if o.type == 'MESH':
                if o.name == '%s_LOD%d' % (ROOM, LOD):
                    keep = o
                else:
                    bpy.data.objects.remove(o)
        me = keep.data
        uv1 = me.uv_layers[0].name
        gm = bpy.data.materials.new('gm'); gm.use_nodes = True
        next(n for n in gm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.12, 0.09, 0.06, 1)
        for i, mt in enumerate(me.materials):
            me.materials[i] = material(uv1, mode, tex) if mt.name.split('.')[0] == 'TT_Earth' else gm
        bpy.context.view_layer.update()
        tree = BVHTree.FromObject(keep, bpy.context.evaluated_depsgraph_get())
        empt = [o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.split('.')[0].isdigit()]
        shots = {}
        cz = C['overview'][0][2]
        shots['overview'] = C['overview']; shots['inside2'] = C['inside2']
        if 'inside3' in C: shots['inside3'] = C['inside3']
        # up into the ceiling edges and corners, from the same two standpoints
        for k in ('overview', 'inside2'):
            e_, t_, _ = C[k]
            e_, t_ = Vector(e_), Vector(t_)
            d = (t_ - e_); d.z = 0; d.normalize()
            shots[k + '_up'] = (e_, e_ + d * 1.6 + Z * 1.0, 85)
            shots[k + '_back'] = (e_ + d * 1.2, e_ + d * 0.2, 90)
        shots.update(door_shots(empt, tree))
        for nm, anchor, dist in C['close']:
            loc, nr, _, _ = tree.find_nearest(Vector(anchor))
            side = nr.cross(Z); side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
            up = Z if abs(nr.z) < 0.7 else side.cross(nr).normalized()
            shots[nm] = (loc + nr * dist + up * 0.12, loc, 55)
        cj = os.environ.get('RQ_CAMS')
        if cj:
            shots.update({k: tuple(v) for k, v in json.load(open(cj)).get(ROOM, {}).items()})
        for nm, (eye, tgt, fov) in shots.items():
            if SHOTS and not any(fnmatch.fnmatch(nm, p) for p in SHOTS):
                continue
            eye, tgt = Vector(eye), Vector(tgt)
            cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); s.collection.objects.link(cam)
            cam.location = eye
            f = (tgt - eye).normalized()
            cam.rotation_euler = f.to_track_quat('-Z', 'Y').to_euler()
            cam.data.angle = math.radians(fov); cam.data.clip_start = 0.02
            s.camera = cam
            right = f.cross(Z); right = right.normalized() if right.length > 1e-3 else Vector((1, 0, 0))
            near = nm.startswith('close') or (nm.startswith('door') and not nm.endswith('view') and '_far' not in nm)
            ls = []
            if LIGHT == 'lamp':
                ls.append(light(Vector(C['lamp']), 25 if near else 60, 0.09, (1, 0.82, 0.6)))
            ls.append(light(eye + right * (0.35 if near else 0.5) + Z * 0.3, 7 if near else 55, 0.08))
            s.render.filepath = os.path.join(OUT, '%s__%s__%s__%s%s.png' % (ROOM, nm, mode, tag, '_lod%d' % LOD if LOD else ''))
            bpy.ops.render.render(write_still=True)
            for o in ls + [cam]:
                bpy.data.objects.remove(o)
print('renders done', flush=True)
