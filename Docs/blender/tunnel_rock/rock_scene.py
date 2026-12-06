"""The preview scene of the rock crawl pieces (exec'd headless by rock_render.py and in the live Blender).
Needs globals: VAN (folder with decoded vanilla .dds)."""
import bpy, os, math
from mathutils import Vector

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
exec(open(os.path.join(ADDON, 'Docs', 'blender', 'tunnel_rock', 'rock_build.py'), encoding='utf-8').read().replace(
    "if __name__ == '__main__':\n    main()", ''))
exec(open(os.path.join(HERE, 'rock_layers.py'), encoding='utf-8').read())


def preview(mat, layers, mask_path=None, atlas=None):
    """Up to four tiling layers [(bcr, nmo, uv scale, tint)]; the mask's R, G, B lay layers 2-4 over the first"""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out, bsdf, uv = N('ShaderNodeOutputMaterial'), N('ShaderNodeBsdfPrincipled'), N('ShaderNodeUVMap')
    L(bsdf.outputs['BSDF'], out.inputs['Surface'])

    def image(path, data, vector):
        node = N('ShaderNodeTexImage')
        node.image = bpy.data.images.load(path, check_existing=True)
        if data:
            node.image.colorspace_settings.name = 'Non-Color'
        node.image.alpha_mode = 'CHANNEL_PACKED'
        L(vector, node.inputs['Vector'])
        return node.outputs['Color']

    mask = None
    if mask_path:
        mask = N('ShaderNodeSeparateColor')
        L(image(mask_path, True, uv.outputs['UV']), mask.inputs['Color'])
    col = nrm = None
    for i, (bcr, nmo, scale, tint) in enumerate(layers):
        mp = N('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (scale, scale, 1)
        L(uv.outputs['UV'], mp.inputs['Vector'])
        mul = N('ShaderNodeVectorMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = tint
        L(image(bcr, False, mp.outputs['Vector']), mul.inputs[0])
        n_out = image(nmo, True, mp.outputs['Vector'])
        if i == 0:
            col, nrm = mul.outputs['Vector'], n_out
            continue
        mixed = []
        for under, over in ((col, mul.outputs['Vector']), (nrm, n_out)):
            mix = N('ShaderNodeMix')
            mix.data_type = 'VECTOR'
            L(mask.outputs[i - 1], mix.inputs['Factor'])
            L(under, mix.inputs[4])
            L(over, mix.inputs[5])
            mixed.append(mix.outputs[1])
        col, nrm = mixed
    L(col, bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.78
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


def maps(key):
    src = LAYER_SOURCES[key]
    if src.startswith('van:'):
        return os.path.join(VAN, src[4:] + '_BCR.dds'), os.path.join(VAN, src[4:] + '_NMO.dds')
    return os.path.join(ADDON, src + '_BCR.tif'), os.path.join(ADDON, src + '_NMO.tif')


def build_scene(root):
    earth = bpy.data.materials.get('TT_Earth') or bpy.data.materials.new('TT_Earth')
    preview(earth, [maps('soil') + (16.0, (0.46, 0.35, 0.24))])
    ground = bpy.data.materials.get('TT_Ground') or bpy.data.materials.new('TT_Ground')

    def kit_piece(piece, at):
        objs = finish(piece, at, root)
        for o in objs[1:]:
            bpy.data.objects.remove(o)

    def rock_piece(name, at):
        objs, info, shell, _ = build_piece(name, root, at)
        mat = bpy.data.materials.new('TT_Rock_' + name)
        preview(mat, [maps(key) + (info['atlas'] / repeat, tint) for key, repeat, tint in ROCK_LAYERS],
                os.path.join(STAGE, 'masks', name + '_MASK.png'), info['atlas'])
        objs[0].data.materials[2] = mat
        objs[0].data.materials[3] = mat
        for o in objs[1:]:
            bpy.data.objects.remove(o)

    kit_piece(build_straight(4, 'S'), Vector((0, -4, 0)))
    rock_piece('TT_Trans_S_P_Rock', Vector((0, 0, 0)))
    kit_piece(build_straight(4, 'P'), Vector((0, 3, 0)))
    rock_piece('TT_P_Straight_4_Rock', Vector((10, 0, 0)))
    kit_piece(build_straight(2, 'P'), Vector((10, 4, 0)))
    kit_piece(build_straight(2, 'P'), Vector((10, -2, 0)))
