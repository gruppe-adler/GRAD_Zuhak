"""Cycles preview of K_Outlet in Cliff_Karez with the cliff's real layers; the piece's walls in the kit's earth, the streambed in scree,
the debris as karez_install.outlet_stones() places it.

  CLIFF_STAGE_DIR=<stage> blender(5.2) -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/preview_karez_outlet.py --
      <Karez.json> <K_Outlet.fbx> <out dir> <variant: Red|Sandstone|SandstoneGrey> <views,..>
"""
import glob, json, math, os, re, sys
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'karez'))
import preview_platforms as pp  # noqa: E402
import karez_install as KI  # noqa: E402

info_p, piece_fbx, out, var, views = sys.argv[sys.argv.index('--') + 1:][:5]
info = json.load(open(info_p))
os.makedirs(out, exist_ok=True)
pp.d2.imc.clear_scene()
scene, cam = pp.d2._setup_cycles(1000, 640, 24)


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    keep = next(o for o in new if o.type == 'MESH' and o.name.endswith('LOD0'))
    for o in new:
        if o is not keep:
            bpy.data.objects.remove(o, do_unlink=True)
    keep.parent = None
    return keep


cliff = imp(os.path.join(pp.CLIFFS_DIR, 'Cliff_Karez', 'Cliff_Karez.fbx'))
mat = pp.build_mat('Cliff_Karez', var, cliff.data.uv_layers[0].name)
for i in range(len(cliff.data.materials)):
    cliff.data.materials[i] = mat
R2C = Matrix.Translation(Vector(info['room_t'])) @ Matrix.Rotation(math.radians(info['room_yaw_deg']), 4, 'Z')
piece = imp(piece_fbx)
piece.matrix_world = R2C @ piece.matrix_world
ROOT = KI.ADDON


def tiled(name, layer, dark=1.0):
    bcr, nmo, til, col, _ = KI.LAYER_EMAT[layer] if isinstance(layer, int) else layer
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = piece.data.uv_layers[0].name
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (til, til, 1)
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ROOT, bcr.split('}')[1].replace('.edds', '.tif'))); t.image.alpha_mode = 'CHANNEL_PACKED'
    mu = nt.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = tuple(c * dark for c in col) + (1,)
    nt.links.new(uv.outputs[0], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0]); nt.links.new(t.outputs[0], mu.inputs[6]); nt.links.new(mu.outputs[2], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.9
    return m


water = bpy.data.materials.new('w')
water.use_nodes = True
b = next(n for n in water.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value = (0.03, 0.035, 0.025, 1), 0.06
flow = bpy.data.materials.new('f')
flow.use_nodes = True
nt = flow.node_tree
nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
earth, bed = tiled('earth', 0), tiled('bed', 3)
mask_p = piece_fbx[:-4] + '_MASK.tif'
if os.path.exists(mask_p):                  # the layer blend: earth, over it the cliff stone where the mask's red is (the start of the gallery)
    nt = earth.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    src = b.inputs['Base Color'].links[0].from_socket
    u2 = nt.nodes.new('ShaderNodeUVMap'); u2.uv_map = piece.data.uv_layers[1].name
    mk = nt.nodes.new('ShaderNodeTexImage'); mk.image = bpy.data.images.load(mask_p); mk.image.colorspace_settings.name = 'Non-Color'
    sp = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(u2.outputs[0], mk.inputs[0]); nt.links.new(mk.outputs[0], sp.inputs[0])
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = piece.data.uv_layers[0].name
    for ch, (bcr, nmo, til, col, _) in zip((0, 2), KI.OUTLET_STONE['K_Outlet' + ('' if var == 'Red' else '_' + var)]):
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (til, til, 1)
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ROOT, bcr.split('}')[1].replace('.edds', '.tif'))); t.image.alpha_mode = 'CHANNEL_PACKED'
        mu = nt.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = tuple(col) + (1,)
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
        for x, y in ((uv.outputs[0], mp.inputs[0]), (mp.outputs[0], t.inputs[0]), (t.outputs[0], mu.inputs[6]), (sp.outputs[ch], mx.inputs[0]), (src, mx.inputs[6]), (mu.outputs[2], mx.inputs[7]), (mx.outputs[2], b.inputs['Base Color'])):
            nt.links.new(x, y)
        src = mx.outputs[2]
    nm = nt.nodes.new('ShaderNodeTexImage'); nm.image = bpy.data.images.load(piece_fbx[:-4] + '_NMO.tif'); nm.image.colorspace_settings.name = 'Non-Color'; nm.image.alpha_mode = 'CHANNEL_PACKED'
    s2 = nt.nodes.new('ShaderNodeSeparateColor'); iv = nt.nodes.new('ShaderNodeMath'); iv.operation = 'SUBTRACT'; iv.inputs[0].default_value = 1
    cb = nt.nodes.new('ShaderNodeCombineColor'); cb.inputs[2].default_value = 1; nn = nt.nodes.new('ShaderNodeNormalMap'); nn.uv_map = piece.data.uv_layers[1].name
    for x, y in ((u2.outputs[0], nm.inputs[0]), (nm.outputs[0], s2.inputs[0]), (s2.outputs[1], iv.inputs[1]), (s2.outputs[0], cb.inputs[0]), (iv.outputs[0], cb.inputs[1]), (cb.outputs[0], nn.inputs['Color']), (nn.outputs[0], b.inputs['Normal'])):
        nt.links.new(x, y)
    if os.environ.get('KZ_NOAO') != '1':                    # the AO in the albedo, as preview_platforms.build_mat does it for the cliff
        pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 0.6 if var == 'Red' else 1.2
        am = nt.nodes.new('ShaderNodeMix'); am.data_type = 'RGBA'; am.blend_type = 'MULTIPLY'; am.inputs[0].default_value = 0.65
        for x, y in ((nm.outputs[1], pw.inputs[0]), (src, am.inputs[6]), (pw.outputs[0], am.inputs[7]), (am.outputs[2], b.inputs['Base Color'])):
            nt.links.new(x, y)
if os.environ.get('KZ_NOAO') == '1':                        # bare rock colours: the cliff's AO off too
    for n in mat.node_tree.nodes:
        if n.type == 'MIX' and n.blend_type == 'MULTIPLY' and abs(n.inputs[0].default_value - 0.65) < 1e-4:
            n.inputs[0].default_value = 0
            print('cliff AO off')
# the bed: the ground's material where the vertex colour is 0, the gravel where it is 1
GROUND = KI.LAYER_EMAT[2][:3] + ((0.62, 0.5, 0.4), 1.0)
nt = bed.node_tree
b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
src = b.inputs['Base Color'].links[0].from_socket
uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = piece.data.uv_layers[0].name
mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (GROUND[2], GROUND[2], 1)
t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ROOT, GROUND[0].split('}')[1].replace('.edds', '.tif'))); t.image.alpha_mode = 'CHANNEL_PACKED'
mu = nt.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = GROUND[3] + (1,)
vc = nt.nodes.new('ShaderNodeValue'); vc.outputs[0].default_value = 0       # no vertex colours: the painted ground everywhere
mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
for x, y in ((uv.outputs[0], mp.inputs[0]), (mp.outputs[0], t.inputs[0]), (t.outputs[0], mu.inputs[6]), (vc.outputs[0], mx.inputs[0]), (mu.outputs[2], mx.inputs[6]), (src, mx.inputs[7]), (mx.outputs[2], b.inputs['Base Color'])):
    nt.links.new(x, y)
for i, m in enumerate(piece.data.materials):
    n = m.name.split('.')[0]
    piece.data.materials[i] = water if n == 'TT_WaterSurface' else flow if n == 'TT_WaterFlow' else bed if n == 'TT_OutletBed' else earth
colour = '' if var == 'Red' else '_' + var
sand_p = os.path.join(os.path.dirname(piece_fbx), 'K_Outlet_Bed.fbx')
if os.path.exists(sand_p):                                   # the sand over it: vertex colour 1 = the cliff's scree, darkened like its AO
    so = imp(sand_p)
    so.matrix_world = R2C @ so.matrix_world
    ly = KI.OUTLET_STONE['K_Outlet' + colour][1]
    sm = tiled('sand', (ly[0], ly[1], 16, ly[3], 1.0), KI.SAND_DARK)
    nt = sm.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    src = b.inputs['Base Color'].links[0].from_socket
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = so.data.uv_layers[0].name
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (GROUND[2], GROUND[2], 1)
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ROOT, GROUND[0].split('}')[1].replace('.edds', '.tif'))); t.image.alpha_mode = 'CHANNEL_PACKED'
    mu = nt.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = GROUND[3] + (1,)
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = so.data.color_attributes[0].name
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    for x, y in ((uv.outputs[0], mp.inputs[0]), (mp.outputs[0], t.inputs[0]), (t.outputs[0], mu.inputs[6]), (vc.outputs[0], mx.inputs[0]), (mu.outputs[2], mx.inputs[6]), (src, mx.inputs[7]), (mx.outputs[2], b.inputs['Base Color'])):
        nt.links.new(x, y)
    so.data.materials[0] = sm
cache = {}
for m_ in re.finditer(r'GenericEntity : "\{\w+\}([^"]+)".*?coords (\S+) (\S+) (\S+)\n   angles 0 (\S+) 0\n(?:   scale (\S+))?', KI.outlet_stones('K_Outlet' + colour), re.S):
    f, x, y, z, yaw, k = m_.groups()
    n = re.sub('_Sandstone(Grey)?$', '', os.path.basename(f)[:-3])
    if n not in cache:
        o = imp(os.path.join(ROOT, 'Prefabs', 'Rocks', 'Debris', n, n + '.fbx'))
        o.hide_render = True
        o.data.materials.clear()
        o.data.materials.append(earth if False else bpy.data.materials.new(n))
        o.data.materials[0].use_nodes = True
        next(q for q in o.data.materials[0].node_tree.nodes if q.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = {'Red': (.24, .12, .08, 1), 'Sandstone': (.36, .27, .18, 1)}.get(var, (.3, .27, .23, 1))
        cache[n] = (o.data, o.matrix_world.copy())
    o = bpy.data.objects.new('stone', cache[n][0])
    scene.collection.objects.link(o)
    o.matrix_world = R2C @ Matrix.Translation((float(x), float(z), float(y))) @ Matrix.Rotation(-math.radians(float(yaw)), 4, 'Z') @ Matrix.Scale(float(k or 1), 4) @ cache[n][1]
# the ground: 12 cm under the strip's end, a hole where the cave is
import bmesh
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=90, y_segments=90, size=22)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.calc_center_median().x) < 1.6 and -2.8 < f.calc_center_median().y < 14], context='FACES')
uv = bm.loops.layers.uv.new(piece.data.uv_layers[0].name)
for f in bm.faces:
    for l in f.loops:
        l[uv].uv = (l.vert.co.x / 32, l.vert.co.y / 32)
me = bpy.data.meshes.new('ground')
bm.to_mesh(me)
g = bpy.data.objects.new('ground', me)
scene.collection.objects.link(g)
me.materials.append(tiled('ground', GROUND))
g.matrix_world = R2C @ Matrix.Translation((0, 0, -0.23))
P = lambda *p: R2C @ Vector(p)
cams = {'foot': (P(0.1, -1.7, 0.7), P(-0.9, -1.0, 0.1), 28), 'fan': (P(0.9, -6.4, 1.5), P(0, -2.6, 0.1), 24), 'overview': (P(-9, -24, 6), P(0, -2, 2.5), 32), 'front': (P(1.6, -9, 1.5), P(0, -2.5, 1.3), 28), 'crouch': (P(0.2, -4.6, 0.95), P(0, 0.5, 0.75), 20),
        'close': (P(0.15, -1.35, 0.8), P(-0.7, -0.55, 0.65), 28), 'out': (P(0.2, 3.4, 1.0), P(0, -4, 0.8), 20), 'back': (P(3, 22, 5), P(0, 8, 1.5), 28), 'backin': (P(0.4, 15.5, 1.5), P(0, 4.5, 0.9), 26), 'rear': (P(4.5, 17, 2.4), P(0, 10, 1.1), 26), 'rim': (P(0.1, -2.0, 1.0), P(0, 1.5, 0.8), 20)}
lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT'))
scene.collection.objects.link(lamp)
for k in views.split(','):
    eye, look, lens = cams[k]
    lamp.location, lamp.data.energy = eye + Vector((0, 0, 0.15)), 300 if k in ('close', 'rim', 'foot') else 0      # a torch for the close-up
    cam.location = eye
    cam.rotation_euler = (look - eye).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.02
    scene.render.filepath = os.path.join(out, f'outlet_{k}_{var}.png')
    bpy.ops.render.render(write_still=True)
    print('wrote', k, flush=True)
