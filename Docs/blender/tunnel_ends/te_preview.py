"""Pictures of the staged tunnel ends with the engine's textures, the props of the json and a straight tunnel in front.
  blender --factory-startup -b -P te_preview.py -- <stage folder> <picture folder> <name> [<name> ...]     (name = TT_C_Plug_Collapse ...)"""
import bpy, json, math, os, re, sys
from mathutils import Vector as V, Euler
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from te_layers import LAYERS
R = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
STAGE, PICS, *NAMES = sys.argv[sys.argv.index('--') + 1:]
os.makedirs(PICS, exist_ok=True)


def tex(nt, path, uv, tile, color=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    t, u, m = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeUVMap'), nt.nodes.new('ShaderNodeMapping')
    t.image, u.uv_map = im, uv
    m.inputs['Scale'].default_value = (tile, tile, 1)
    nt.links.new(u.outputs[0], m.inputs[0])
    nt.links.new(m.outputs[0], t.inputs[0])
    return t


def nmap(nt, t, uv, strength=1.0):
    s, i, c, n = (nt.nodes.new('ShaderNode' + x) for x in ('SeparateColor', 'Math', 'CombineColor', 'NormalMap'))
    nt.links.new(t.outputs[0], s.inputs[0])
    i.operation = 'SUBTRACT'
    i.inputs[0].default_value = 1
    nt.links.new(s.outputs[1], i.inputs[1])
    nt.links.new(s.outputs[0], c.inputs[0])
    nt.links.new(i.outputs[0], c.inputs[1])
    c.inputs[2].default_value = 1
    nt.links.new(c.outputs[0], n.inputs['Color'])
    n.uv_map = uv
    n.inputs[0].default_value = strength
    return n


def material(kind, folder, name):
    m = bpy.data.materials.new('p')
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    ms = nt.nodes.new('ShaderNodeSeparateColor')
    col = rough = nor = None
    for k, (base, tint, tile) in enumerate(LAYERS[kind]):
        t, n = tex(nt, os.path.join(R, base + '_BCR.tif'), 'UVMap', tile, True), tex(nt, os.path.join(R, base + '_NMO.tif'), 'UVMap', tile)
        mu = nt.nodes.new('ShaderNodeMix')
        mu.data_type, mu.blend_type = 'RGBA', 'MULTIPLY'
        mu.inputs[0].default_value = 1
        nt.links.new(t.outputs[0], mu.inputs[6])
        mu.inputs[7].default_value = (*tint, 1)
        c, r, nn = mu.outputs[2], t.outputs[1], nmap(nt, n, 'UVMap').outputs[0]
        if k == 0:
            col, rough, nor = c, r, nn
            continue
        new = []
        for old, x, dt, ia, ib, o in ((col, c, 'RGBA', 6, 7, 2), (rough, r, 'FLOAT', 2, 3, 0), (nor, nn, 'VECTOR', 4, 5, 1)):
            q = nt.nodes.new('ShaderNodeMix')
            q.data_type = dt
            nt.links.new(ms.outputs[k - 1], q.inputs[0])
            nt.links.new(old, q.inputs[ia])
            nt.links.new(x, q.inputs[ib])
            new.append(q.outputs[o])
        col, rough, nor = new
    if name:
        mk, gn = tex(nt, os.path.join(folder, name + '_MASK.tif'), 'Atlas', 1), tex(nt, os.path.join(folder, name + '_NMO.tif'), 'Atlas', 1)
        nt.links.new(mk.outputs[0], ms.inputs[0])
        g = nmap(nt, gn, 'Atlas')
        add, sub, norm = (nt.nodes.new('ShaderNodeVectorMath') for _ in range(3))
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        sub.operation, norm.operation = 'SUBTRACT', 'NORMALIZE'
        nt.links.new(nor, add.inputs[0])
        nt.links.new(g.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], sub.inputs[0])
        nt.links.new(geo.outputs['Normal'], sub.inputs[1])
        nt.links.new(sub.outputs[0], norm.inputs[0])
        nor = norm.outputs[0]
        ao = nt.nodes.new('ShaderNodeMix')
        ao.data_type, ao.blend_type = 'RGBA', 'MULTIPLY'
        ao.inputs[0].default_value = 0.7
        nt.links.new(col, ao.inputs[6])
        nt.links.new(gn.outputs[1], ao.inputs[7])
        col = ao.outputs[2]
    else:
        ms.inputs[0].default_value = (0, 0, 0, 1)
    nt.links.new(col, b.inputs['Base Color'])
    nt.links.new(rough, b.inputs['Roughness'])
    nt.links.new(nor, b.inputs['Normal'])
    return m


def fbx_of(prefab, depth=0):
    s = open(os.path.join(R, prefab), encoding='utf-8').read()
    m = re.search(r'\}([^"]+)\.xob"', s)
    if m:
        return m[1] + '.fbx'
    b = re.search(r'\}(Prefabs[^"]+\.et)"', s)
    return fbx_of(b[1], depth + 1) if b and depth < 4 else None


def simple(path):
    """a prop with its own colour texture where one is found, else plain stone"""
    m = bpy.data.materials.new('s')
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.22, 0.15, 0.09, 1)
    b.inputs['Roughness'].default_value = 0.9
    if 'Rock' in path:
        t = tex(m.node_tree, os.path.join(R, 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_StoneTan_BCR.tif'), 'UVMap', 1, True)
        t.inputs[0].links and m.node_tree.links.remove(t.inputs[0].links[0])
        mu = m.node_tree.nodes.new('ShaderNodeMix')
        mu.data_type, mu.blend_type = 'RGBA', 'MULTIPLY'
        mu.inputs[0].default_value = 1
        mu.inputs[7].default_value = (0.55, 0.44, 0.34, 1)
        m.node_tree.links.new(t.outputs[0], mu.inputs[6])
        m.node_tree.links.new(mu.outputs[2], b.inputs['Base Color'])
    return m


def load(path, want):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    ms = [o for o in set(bpy.data.objects) - old if o.type == 'MESH' and len(o.data.uv_layers) and not o.name.startswith(('UTM', 'UCX', 'UBX'))]
    first = [o for o in ms if o.name.split('.')[0].endswith(want)] or [o for o in ms if 'LOD' not in o.name]
    keep = first[0] if first else None
    for o in set(bpy.data.objects) - old:
        if o.type == 'MESH' and o is not keep:
            o.hide_render = True
    return keep


for name in NAMES:
    folder = os.path.join(STAGE, name)
    info = json.load(open(os.path.join(folder, name + '.json')))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    H, D = {'S': 2.2, 'C': 1.64, 'P': 0.965}[info['cls']], info['depth']
    ob = load(os.path.join(folder, name + '.fbx'), '_LOD0')
    ob.data.materials[0] = material(info['kind'], folder, name)
    p = {'S': '', 'C': 'C_', 'P': 'P_'}[info['cls']]
    st = load(os.path.join(R, 'Assets/Tunnels/TT/TT_%sStraight_2.fbx' % p), '_LOD0') if os.path.exists(os.path.join(R, 'Assets/Tunnels/TT/TT_%sStraight_2.fbx' % p)) else None
    if st:
        st.data.uv_layers[0].name = 'UVMap'
        st.data.materials.clear()
        st.data.materials.append(material(info['kind'], None, None))
        hi = next(o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.split('.')[0] == '2').matrix_world.translation.y          # joint at the origin
        st.location.y -= hi
    for q in info['props']:
        f = fbx_of(q['prefab'])
        o = load(os.path.join(R, f), '_LOD0') if f and os.path.exists(os.path.join(R, f)) else None
        if not o:
            print('PREVIEW no model for', q['prefab'])
            continue
        o.matrix_world = __import__('mathutils').Matrix.LocRotScale(V(q['pos']), Euler((math.radians(q['pitch']), math.radians(q['roll']), math.radians(-q['yaw']))), V((q['scale'],) * 3)) @ o.matrix_world
        mt = simple(f)
        for i in range(len(o.data.materials)):
            o.data.materials[i] = mt
    w = sc.world = bpy.data.worlds.new('w')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.004, 0.004, 0.005, 1)
    for loc, e in (((-0.35 * H / 2.2, -0.9, H * 0.85), 60 * H / 2.2), ((0.3 * H / 2.2, D * 0.25, H * 0.75), 16 * H / 2.2)):
        ld = bpy.data.lights.new('l', 'POINT')
        ld.energy, ld.color, ld.shadow_soft_size = e, (1, 0.86, 0.66), 0.06
        lo = bpy.data.objects.new('l', ld)
        lo.location = loc
        sc.collection.objects.link(lo)
    pr = bpy.context.preferences.addons['cycles'].preferences
    dev = 'CPU'
    for t in ('OPTIX', 'CUDA', 'HIP'):
        try:
            pr.compute_device_type = t
            pr.get_devices()
            if any(d.type == t for d in pr.devices):
                for d in pr.devices:
                    d.use = d.type == t
                dev = 'GPU'
                break
        except TypeError:
            pass
    sc.render.engine, sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = 'CYCLES', dev, 48 if dev == 'GPU' else 20, True
    sc.render.resolution_x, sc.render.resolution_y = 960, 720
    sc.render.threads_mode, sc.render.threads = 'FIXED', 4
    sc.view_settings.exposure = 0.6
    cd = bpy.data.cameras.new('c')
    cam = bpy.data.objects.new('c', cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cd.clip_start = 0.02
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()

    def shot(tag, eye, tgt, fov):
        cam.location = eye
        cam.rotation_euler = (V(tgt) - V(eye)).to_track_quat('-Z', 'Y').to_euler()
        cd.angle = math.radians(fov)
        sc.render.filepath = os.path.join(PICS, '%s_%s.png' % (name, tag))
        bpy.ops.render.render(write_still=True)

    shot('view', (0.1, -1.5 * H / 2.2 - 0.1, H * 0.74), (0, D, H * 0.40), 74)
    e = V((0.05, D * 0.42, H * 0.62))
    hit = sc.ray_cast(dg, e, V((0.25, 1, -0.10)).normalized())
    if hit[0]:
        shot('close', tuple(hit[1] - V((0.25, 1, -0.10)).normalized() * 0.45), tuple(hit[1]), 62)
    print('PREVIEW', name, 'done')
