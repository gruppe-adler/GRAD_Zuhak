"""The demo scene of the support kit: kit tunnel pieces (Straight_4 x3, Turn90) with frames, wiring, lamps, wall detail and
the collapse states. exec'd both headless (ts_render.py) and in the live Blender.

Needs globals: TS_TEX (folder with the Poly Haven jpgs), TS_VAN (folder with decoded vanilla .dds, may lack files)."""
import bpy, os, sys, math, importlib.util
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
HERE = os.path.join(ADDON, 'Docs', 'blender', 'tunnel_support')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_kit():
    g = {'__name__': 'tt_lib', 'CL_NORUN': True, '__file__': os.path.join(ADDON, 'Docs', 'blender', 'tunnelkit_build_asym.py')}
    exec(compile(open(g['__file__'], encoding='utf-8').read(), g['__file__'], 'exec'), g)
    return g


lib = load_module('ts_lib', os.path.join(HERE, 'ts_lib.py'))

TINT = {        # the same numbers as the emats' Color
    'TT_Sup_EndGrain': (0.46, 0.34, 0.21), 'TT_Sup_Bark': (0.72, 0.62, 0.50), 'TT_Sup_Rope': (0.95, 0.76, 0.48),
    'TT_Sup_Iron': (0.30, 0.22, 0.17), 'TT_Sup_Rubble': (0.84, 0.64, 0.44), 'TT_Sup_Stone': (0.64, 0.52, 0.40),
    'TT_Sup_Cable': (0.022, 0.020, 0.018), 'TT_Sup_GlassOff': (0.12, 0.11, 0.09), 'TT_Sup_Wall': (0.80, 0.68, 0.54),
}


def texture_paths(mat):
    j = lambda i: (os.path.join(TS_TEX, i + '_diff.jpg'), os.path.join(TS_TEX, i + '_nor.jpg'), os.path.join(TS_TEX, i + '_rough.jpg'))
    van = lambda s: (os.path.join(TS_VAN, s + '_BCR.dds'), os.path.join(TS_VAN, s + '_NMO.dds'), None)
    return {
        'TT_Sup_Bark': van('ST_Wood_Bark_01'), 'TT_Sup_Rope': van('ST_Rope_BW'), 'TT_Sup_Rubble': j('rocks_ground_08'),
        'TT_Sup_Stone': j('rocky_trail'), 'TT_Sup_Wall': j('brown_mud_dry'), 'TT_Sup_EndGrain': van('ST_Wood_Ends_01'),
        'TT_Sup_Iron': van('ST_Metal_Rust_Coarse01_1m'), 'TT_Sup_Cable': (None, None, None), 'TT_Sup_GlassOff': (None, None, None),
        'TT_Old_Wall': van('ST_Soil_01_1m'),
    }[mat]


def setup_material(m, key=None, tint=None, scale=1.0, rough=None):
    key = key or m.name
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    if key == 'TT_Sup_Glass':
        bsdf.inputs['Base Color'].default_value = (1.0, 0.75, 0.45, 1)
        bsdf.inputs['Emission Color'].default_value = (1.0, 0.62, 0.28, 1)
        bsdf.inputs['Emission Strength'].default_value = 14.0
        return m
    tint = tint or TINT.get(key, (1, 1, 1))
    diff, nor, rgh = texture_paths(key)
    uv = nt.nodes.new('ShaderNodeUVMap')
    mapping = nt.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (scale, scale, 1)
    nt.links.new(uv.outputs['UV'], mapping.inputs['Vector'])

    def image(path, data):
        node = nt.nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(path, check_existing=True)
        if data:
            node.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(mapping.outputs['Vector'], node.inputs['Vector'])
        return node

    mul = nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = tint
    if diff and os.path.exists(diff):
        d = image(diff, False)
        if diff.endswith('.dds'):
            d.image.alpha_mode = 'CHANNEL_PACKED'
        nt.links.new(d.outputs['Color'], mul.inputs[0])
        if rgh:
            nt.links.new(image(rgh, True).outputs['Color'], bsdf.inputs['Roughness'])
        else:
            nt.links.new(d.outputs['Alpha'], bsdf.inputs['Roughness'])
    else:
        mul.inputs[0].default_value = (1, 1, 1)
        bsdf.inputs['Roughness'].default_value = 0.55
    nt.links.new(mul.outputs['Vector'], bsdf.inputs['Base Color'])
    if nor and os.path.exists(nor):
        n = image(nor, True)
        if nor.endswith('.dds'):
            n.image.alpha_mode = 'CHANNEL_PACKED'
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        comb = nt.nodes.new('ShaderNodeCombineColor')
        inv = nt.nodes.new('ShaderNodeMath')
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        nt.links.new(n.outputs['Color'], sep.inputs['Color'])
        nt.links.new(sep.outputs['Red'], comb.inputs['Red'])
        nt.links.new(sep.outputs['Green'], inv.inputs[1])
        nt.links.new(inv.outputs['Value'], comb.inputs['Green'])
        comb.inputs['Blue'].default_value = 1.0
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = 1.0
        nt.links.new(comb.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def cull_backfaces(m):
    """As in the engine: a face seen from behind isn't there. Without this an inside-out part renders as if it were whole"""
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    surface = out.inputs['Surface'].links[0].from_socket
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(geo.outputs['Backfacing'], mix.inputs['Fac'])
    nt.links.new(surface, mix.inputs[1])
    nt.links.new(clear.outputs['BSDF'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])


def layer_maps(key):
    if key == 'rough_wood':
        return os.path.join(TS_TEX, 'rough_wood_diff.jpg'), os.path.join(TS_TEX, 'rough_wood_nor.jpg')
    if key == 'mud':
        return os.path.join(TS_TEX, 'brown_mud_dry_diff.jpg'), os.path.join(TS_TEX, 'brown_mud_dry_nor.jpg')
    stem = {'dead': 'bark_dead', 'fresh': 'ST_WoodPlain_Rough_01'}[key]
    return os.path.join(TS_VAN, stem + '_BCR.dds'), os.path.join(TS_VAN, stem + '_NMO.dds')


def wood_material(m, mask_path, atlas, board):
    """Preview of the MatPBRMulti: four tiling layers over the atlas, picked by the mask's R, G, B"""
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N('ShaderNodeOutputMaterial')
    bsdf = N('ShaderNodeBsdfPrincipled')
    L(bsdf.outputs['BSDF'], out.inputs['Surface'])
    uv = N('ShaderNodeUVMap')

    def image(path, data, vector):
        node = N('ShaderNodeTexImage')
        node.image = bpy.data.images.load(path, check_existing=True)
        if data:
            node.image.colorspace_settings.name = 'Non-Color'
        if path.endswith('.dds'):
            node.image.alpha_mode = 'CHANNEL_PACKED'
        L(vector, node.inputs['Vector'])
        return node.outputs['Color']

    mask = N('ShaderNodeSeparateColor')
    L(image(mask_path, True, uv.outputs['UV']), mask.inputs['Color'])
    col = nrm = None
    for i, (key, ru, rv, rot, tint_a, tint_b) in enumerate(lib.LAYERS):
        mp = N('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (atlas / ru, atlas / rv, 1)
        mp.inputs['Rotation'].default_value = (0, 0, math.radians(rot))
        L(uv.outputs['UV'], mp.inputs['Vector'])
        diff, nor = layer_maps(key)
        mul = N('ShaderNodeVectorMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = tint_b if board else tint_a
        L(image(diff, False, mp.outputs['Vector']), mul.inputs[0])
        n_out = image(nor, True, mp.outputs['Vector'])
        if i == 0:
            col, nrm = mul.outputs['Vector'], n_out
            continue
        fac = mask.outputs[i - 1]
        mixed = []
        for under, over in ((col, mul.outputs['Vector']), (nrm, n_out)):
            mix = N('ShaderNodeMix')
            mix.data_type = 'VECTOR'
            L(fac, mix.inputs['Factor'])
            L(under, mix.inputs[4])
            L(over, mix.inputs[5])
            mixed.append(mix.outputs[1])
        col, nrm = mixed
    L(col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.72
    sep, comb, inv = N('ShaderNodeSeparateColor'), N('ShaderNodeCombineColor'), N('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    L(nrm, sep.inputs['Color'])
    L(sep.outputs['Red'], comb.inputs['Red'])
    L(sep.outputs['Green'], inv.inputs[1])
    L(inv.outputs['Value'], comb.inputs['Green'])
    comb.inputs['Blue'].default_value = 1.0
    nm = N('ShaderNodeNormalMap')
    L(comb.outputs['Color'], nm.inputs['Color'])
    L(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def wood_up(model, mask_dir):
    """atlas, mask and preview materials of a model with wood in it"""
    lib.prepare(model, mask_dir)
    mask = os.path.join(mask_dir, 'TT_Sup_%s_MASK.png' % model.key)
    for part in ('WoodA', 'WoodB'):
        mat = lib.blender_mat('TT_Sup_%s_%s' % (model.key, part))
        cull_backfaces(wood_material(mat, mask, model.atlas, part == 'WoodB'))
    return model


def materials():
    for name in lib.MATS:
        if not name.startswith('Wood'):
            cull_backfaces(setup_material(lib.blender_mat(name)))
    setup_material(lib.blender_mat('TT_Demo_Wall_New'), 'TT_Sup_Wall', scale=24.0)
    setup_material(lib.blender_mat('TT_Demo_Wall_Old'), 'TT_Old_Wall', tint=(0.46, 0.35, 0.24), scale=16.0)
    ground = lib.blender_mat('TT_Demo_Outside')
    ground.use_nodes = True
    return ground


def sub(coll, name):
    c = bpy.data.collections.new(name)
    coll.children.link(c)
    return c


def build(root_name='TunnelSupport_Demo', origin=Vector((0, 0, 0))):
    kit = load_kit()
    materials()
    root = bpy.data.collections.new(root_name)
    bpy.context.scene.collection.children.link(root)
    groups = {k: sub(root, root_name + '_' + k) for k in ('tunnel', 'frames', 'wire', 'detail', 'crouch', 'prone', 'blocked')}
    wall_new = bpy.data.materials['TT_Demo_Wall_New']
    outside = bpy.data.materials['TT_Demo_Outside']
    layout = [('Straight_4', Vector((0, 0, 0))), ('Straight_4', Vector((0, 4, 0))), ('Straight_4', Vector((0, 8, 0))), ('Turn90', Vector((0, 12, 0)))]
    details, paths = {}, {}
    for idx, (shape, at) in enumerate(layout):
        piece = kit['build_straight'](4) if shape == 'Straight_4' else kit['build_turn']('S', '')
        path = piece.path
        objs = kit['finish'](piece, origin + at, groups['tunnel'])
        lod = objs[0]
        for o in objs[1:]:
            data = o.data
            bpy.data.objects.remove(o)
            if data and data.users == 0:
                bpy.data.meshes.remove(data)
        lod.name = 'Demo_%s_%d' % (shape, idx)
        lod.data.materials[0] = wall_new
        lod.data.materials[1] = outside
        paths[shape] = [(p.copy(), t.copy()) for p, t in path]
        if shape not in details:
            bvh = BVHTree.FromPolygons([v.co.copy() for v in lod.data.vertices], [list(p.vertices) for p in lod.data.polygons])
            details[shape] = lib.detail_model(bvh, path, seed=3 if shape == 'Straight_4' else 11,
                                              n_wall=170 if shape == 'Straight_4' else 120, n_floor=260 if shape == 'Straight_4' else 190)
        lib.to_object(details[shape], 'Demo_Detail_%d' % idx, groups['detail'], origin + at)
    mask_dir = os.path.join(HERE, 'staging', 'masks')
    frames = {v: wood_up(lib.frame_model(v), mask_dir) for v in 'ABC'}
    near, far = lib.STATIONS
    for y, v in ((near, 'A'), (4 + near, 'A'), (8 + near, 'B'), (8 + far, 'C')):
        lib.to_object(frames[v], 'Demo_Frame_%s_y%.1f' % (v, y), groups['frames'], origin + Vector((0, y, 0)))
    turn = next(o for o in groups['tunnel'].objects if o.name.startswith('Demo_Turn90'))
    turn_bvh = BVHTree.FromPolygons([v.co.copy() for v in turn.data.vertices], [list(p.vertices) for p in turn.data.polygons])
    wires = {'Straight_4': lib.wire_model(paths['Straight_4'], pins=lib.STATIONS),
             'Turn90': lib.wire_model(paths['Turn90'], sags=0.05, clip_every=1.4, bvh=turn_bvh)}
    for idx, (shape, at) in enumerate(layout):
        lib.to_object(wires[shape], 'Demo_Wire_%d' % idx, groups['wire'], origin + at)
    lamp = lib.lamp_model()
    for y in (4 + near, 8 + far):
        pos = origin + Vector((0, y, 0)) + lib.LAMP_AT
        lib.to_object(lamp, 'Demo_Lamp_y%d' % y, groups['wire'], pos)
        light = bpy.data.lights.new('Demo_LampLight_y%d' % y, 'POINT')
        light.energy, light.color, light.shadow_soft_size = 24.0, (1.0, 0.64, 0.34), 0.03
        lo = bpy.data.objects.new(light.name, light)
        lo.location = pos + Vector((0, 0, -0.215))
        groups['wire'].objects.link(lo)
    crouch = wood_up(lib.collapse_model('Crouch'), mask_dir)
    lib.to_object(crouch, 'Demo_Collapse_Crouch', groups['crouch'], origin + Vector((0, 8 + near, 0)))
    prone = wood_up(lib.collapse_model('Prone'), mask_dir)
    blocked = wood_up(lib.collapse_model('Blocked'), mask_dir)
    lib.to_object(prone, 'Demo_Collapse_Prone', groups['prone'], origin + Vector((0, 8 + near, 0)))
    lib.to_object(blocked, 'Demo_Collapse_Blocked', groups['blocked'], origin + Vector((0, 8 + near, 0)))
    return root, groups, {'frame_A': frames['A'], 'frame_B': frames['B'], 'frame_C': frames['C'], 'crouch': crouch, 'prone': prone, 'blocked': blocked, 'lamp': lamp,
                          'wire4': wires['Straight_4'], 'wire90': wires['Turn90'], 'detail4': details['Straight_4']}
