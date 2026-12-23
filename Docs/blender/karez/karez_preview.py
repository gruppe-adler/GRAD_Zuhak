"""Textured Cycles previews of karez pieces (built here from karez_build.py, two joined to show the seam).
blender --factory-startup -b --python-exit-code 1 --python Docs/blender/karez/karez_preview.py
Env: KZ_PREVIEW_DIR (output folder), KZ_PIECE (default K_Straight_4), KZ_VIEWS=a,b (subset)"""
import bpy, math, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
KZ_NORUN = True
exec(compile(open(os.path.join(HERE, 'karez_build.py'), encoding='utf-8').read(), 'karez_build.py', 'exec'))

OUTP = os.environ.get('KZ_PREVIEW_DIR', os.path.join(KZ_OUT, 'preview'))
os.makedirs(OUTP, exist_ok=True)
VIEWS = [s for s in os.environ.get('KZ_VIEWS', '').split(',') if s]
TEX = os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', 'Support', 'Textures')

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

PIECE = os.environ.get('KZ_PIECE', 'K_Straight_4')
FBX_DIR = os.environ.get('KZ_FBX_DIR', KZ_OUT)       # the exported model and its _NMO / _MASK tifs (karez_build.py with KZ_BAKE=1)
objs = []
for at in ((Vector((0, 0, 0)),) if PIECE == 'Trans_K_C' else (Vector((0, 0, 0)), Vector((0, 4, 0)))):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(FBX_DIR, PIECE + '.fbx'))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:
            o.location += at
    objs += new
for o in objs:
    if o.name.startswith('UTM_') or o.type == 'EMPTY':
        o.hide_render = True
MULTI = os.path.exists(os.path.join(FBX_DIR, PIECE + '_NMO.tif'))


def img(name, cs):
    im = bpy.data.images.load(name if os.path.isabs(name) else os.path.join(TEX, name), check_existing=True)
    im.colorspace_settings.name = cs
    return im


def earth_mat(m, tint, rough_mul=1.0):
    """MatPBRBasic as the engine reads it: BCR.rgb x Color, BCR.a roughness, NMO.rg DirectX normal, tiling 24 on the UVs"""
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    tc = nt.nodes.new('ShaderNodeUVMap')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (24, 24, 1)
    nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
    bcr = nt.nodes.new('ShaderNodeTexImage'); bcr.image = img('TT_Sup_Wall_BCR.tif', 'sRGB')
    nmo = nt.nodes.new('ShaderNodeTexImage'); nmo.image = img('TT_Sup_Wall_NMO.tif', 'Non-Color')
    for t in (bcr, nmo):
        nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
    mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    mul.inputs['Factor'].default_value = 1.0
    nt.links.new(bcr.outputs['Color'], mul.inputs[6])
    mul.inputs[7].default_value = tint
    nt.links.new(mul.outputs[2], bs.inputs['Base Color'])
    rm = nt.nodes.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = rough_mul
    nt.links.new(bcr.outputs['Alpha'], rm.inputs[0])
    nt.links.new(rm.outputs[0], bs.inputs['Roughness'])
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(nmo.outputs['Color'], sep.inputs['Color'])
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs[1], inv.inputs[1])
    cmb = nt.nodes.new('ShaderNodeCombineColor')
    nt.links.new(sep.outputs[0], cmb.inputs[0]); nt.links.new(inv.outputs[0], cmb.inputs[1]); cmb.inputs[2].default_value = 1.0
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(cmb.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])


def water_mat(m, flow):
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    if flow:
        bs.inputs['Base Color'].default_value = (0.8, 0.9, 0.95, 1)
        bs.inputs['Transmission Weight'].default_value = 1.0
        bs.inputs['Roughness'].default_value = 0.03
        bs.inputs['IOR'].default_value = 1.33
    else:
        bs.inputs['Base Color'].default_value = (0.05, 0.07, 0.06, 1)
        bs.inputs['Roughness'].default_value = 0.08
        bs.inputs['Alpha'].default_value = 0.75


def dx_normal(nt, sock, strength=1.0):
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(sock, sep.inputs['Color'])
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs[1], inv.inputs[1])
    cmb = nt.nodes.new('ShaderNodeCombineColor')
    nt.links.new(sep.outputs[0], cmb.inputs[0]); nt.links.new(inv.outputs[0], cmb.inputs[1]); cmb.inputs[2].default_value = 1.0
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = strength
    nt.links.new(cmb.outputs['Color'], nm.inputs['Color'])
    return nm


def multi_mat(m):
    """MatPBRMulti as in the engine (as far as known): layer 1 under R/G/B-masked layers 2..4 on UV 1, mask and global NMO
    (normal + AO in A) on UV 2"""
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    uv1 = nt.nodes.new('ShaderNodeUVMap'); uv1.uv_map = 'UVMap'
    uv2 = nt.nodes.new('ShaderNodeUVMap'); uv2.uv_map = 'Atlas'
    mask = nt.nodes.new('ShaderNodeTexImage'); mask.image = img(os.path.join(FBX_DIR, PIECE + '_MASK.tif'), 'Non-Color')
    nt.links.new(uv2.outputs['UV'], mask.inputs['Vector'])
    sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(mask.outputs['Color'], sep.inputs['Color'])
    cols, rghs, nrms = [], [], []
    for L in LAYERS:
        bcr_p, nmo_p = [os.path.join(ADDON, q) for q in layer_paths(L)]
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (L['tiling'], L['tiling'], 1)
        nt.links.new(uv1.outputs['UV'], mp.inputs['Vector'])
        tb = nt.nodes.new('ShaderNodeTexImage'); tb.image = img(bcr_p, 'sRGB')
        tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img(nmo_p, 'Non-Color')
        for t in (tb, tn):
            nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
        mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 1
        nt.links.new(tb.outputs['Color'], mul.inputs[6]); mul.inputs[7].default_value = tuple(L['color']) + (1,)
        rm = nt.nodes.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = L['rough']
        nt.links.new(tb.outputs['Alpha'], rm.inputs[0])
        cols.append(mul.outputs[2]); rghs.append(rm.outputs[0]); nrms.append(tn.outputs['Color'])

    def blend(socks, col):
        cur = socks[0]
        for i, ch in enumerate(('Red', 'Green', 'Blue'), 1):
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA' if col else 'FLOAT'
            nt.links.new(sep.outputs[ch], mx.inputs['Factor'])
            if col:
                nt.links.new(cur, mx.inputs[6]); nt.links.new(socks[i], mx.inputs[7]); cur = mx.outputs[2]
            else:
                nt.links.new(cur, mx.inputs[2]); nt.links.new(socks[i], mx.inputs[3]); cur = mx.outputs[0]
        return cur

    col, rgh, ndet = blend(cols, True), blend(rghs, False), blend(nrms, True)
    g = nt.nodes.new('ShaderNodeTexImage'); g.image = img(os.path.join(FBX_DIR, PIECE + '_NMO.tif'), 'Non-Color')
    g.image.alpha_mode = 'CHANNEL_PACKED'
    nt.links.new(uv2.outputs['UV'], g.inputs['Vector'])
    ng = dx_normal(nt, g.outputs['Color'])
    ng.uv_map = 'Atlas'
    nd = dx_normal(nt, ndet, 0.8)
    nd.uv_map = 'UVMap'
    add = nt.nodes.new('ShaderNodeVectorMath'); add.operation = 'ADD'
    nt.links.new(ng.outputs['Normal'], add.inputs[0]); nt.links.new(nd.outputs['Normal'], add.inputs[1])
    nrm = nt.nodes.new('ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'
    nt.links.new(add.outputs['Vector'], nrm.inputs[0])
    nt.links.new(nrm.outputs['Vector'], bs.inputs['Normal'])
    ao = nt.nodes.new('ShaderNodeMix'); ao.data_type = 'RGBA'; ao.blend_type = 'MULTIPLY'; ao.inputs['Factor'].default_value = 0.8
    nt.links.new(col, ao.inputs[6]); nt.links.new(g.outputs['Alpha'], ao.inputs[7])
    nt.links.new(ao.outputs[2], bs.inputs['Base Color'])
    nt.links.new(rgh, bs.inputs['Roughness'])


def mats_named(prefix):
    return [m for m in bpy.data.materials if m.name.split('.')[0] == prefix]


for m in mats_named('TT_Earth') + mats_named('TT_KarezBed'):
    if MULTI:
        multi_mat(m)
    else:
        earth_mat(m, (0.8, 0.68, 0.54, 1))
for m in mats_named('TT_Ground'):
    earth_mat(m, (0.55, 0.5, 0.4, 1))
for m in mats_named('TT_WaterSurface'):
    water_mat(m, False)
for m in mats_named('TT_WaterFlow'):
    water_mat(m, True)

scene = bpy.context.scene
try:
    scene.render.engine = 'CYCLES'
except TypeError:
    pass
scene.cycles.samples = int(os.environ.get('KZ_SAMPLES', '96'))
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1100, 700
scene.view_settings.view_transform = 'AgX'
world = bpy.data.worlds.new('kz_w')
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs['Color'].default_value = (0.02, 0.02, 0.025, 1)
scene.world = world

cam_data = bpy.data.cameras.new('kz_cam')
cam = bpy.data.objects.new('kz_cam', cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
lamp_data = bpy.data.lights.new('kz_torch', 'POINT')
lamp_data.shadow_soft_size = 0.05
lamp = bpy.data.objects.new('kz_torch', lamp_data)
scene.collection.objects.link(lamp)


def shot(name, loc, look, lens=24, clip=0.05, light=None, watts=25, size=None):
    if VIEWS and name not in VIEWS:
        return
    cam.location = Vector(loc)
    d = Vector(look) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam_data.lens = lens
    cam_data.clip_start = clip
    lamp.location = Vector(light) if light else Vector(loc) + Vector((0.15, 0, 0.12))
    lamp_data.energy = watts
    if size:
        scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(OUTP, 'karez_%s.png' % name)
    bpy.ops.render.render(write_still=True)
    print('wrote', scene.render.filepath, flush=True)


if PIECE == 'Trans_K_C':
    shot('trans_section', (3.6, 1.5, 1.1), (0, 1.5, 0.5), lens=18, clip=3.3, light=(0.0, 1.5, 1.2), watts=120)
    shot('trans_inside', (0.2, -0.2, 1.0), (0.0, 3.0, 0.2), lens=20, watts=30)
    shot('trans_close_sump', (0.25, 0.75, 0.35), (0.0, 1.15, -0.15), lens=28, watts=6)
    shot('trans_back', (0.0, 2.8, 1.0), (0.0, 0.0, 0.3), lens=20, watts=30)
    VIEWS = ['none']
if PIECE.startswith('K_Side'):
    sx = 1 if PIECE.endswith('_R') else -1
    shot('side_junction', (-0.25 * sx, 0.2, 1.05), (1.0 * sx, 2.3, 0.6), lens=20, watts=60)
    shot('side_close', (0.35 * sx, 2.15, 0.75), (0.8 * sx, 2.75, 0.4), lens=28, watts=14)
    shot('side_back', (2.0 * sx, 2.0, 1.0), (0.0, 2.0, 0.5), lens=20, watts=20)
    VIEWS = ['none']
if PIECE == 'K_Shaft':
    shot('shaft_up', (0.1, 1.4, 0.5), (0.0, 2.05, 2.3), lens=20, watts=25)
    VIEWS = ['none']
# overview: from the side, the near wall clipped away by the camera's start distance
shot('section', (3.6, 4.0, 1.1), (0, 4.0, 0.7), lens=18, clip=3.3, light=(0.0, 4.0, 1.2), watts=120)
# a player crouching in the gallery, looking downstream over the joint at y 4
shot('inside', (0.25, 0.6, 1.0), (0.0, 8.0, 0.55), lens=20, watts=30)
# looking back upstream (the other way round)
shot('inside_back', (-0.2, 7.4, 1.0), (0.0, 0.0, 0.5), lens=20, watts=30)
# 40 cm close-ups: the channel with its water at the joint, and the wall
shot('close_channel', (0.18, 3.75, 0.28), (0.0, 4.1, -0.12), lens=28, watts=6)
shot('close_wall', (0.15, 2.0, 0.85), (0.6, 2.05, 0.75), lens=28, watts=6)
# the section of the ring at an opening, from outside the end
shot('ring', (0.0, -2.2, 0.8), (0.0, 1.0, 0.75), lens=30, clip=0.05, light=(0.0, -0.2, 0.9), watts=40)
print('karez preview done', flush=True)
