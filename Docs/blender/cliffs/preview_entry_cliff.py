"""Cycles preview of a cliff entry (size from the name of the json: Walk, Crouch, Prone) with the cliff's real .emat layers, put together as the prefab does, ground at the mouth's height with the terrain hole.
  [CLIFF_STAGE_DIR=<stage>] <Blender 5.2> -b --factory-startup --python-exit-code 1 -P preview_entry_cliff.py -- <tunnel fbx> <Size>.json <out prefix> <view,view> [variant]"""
import json, math, os, sys
import bpy
from mathutils import Vector as V, Matrix as M
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview_platforms as pp
tun, info_p, out, views, *rest = sys.argv[sys.argv.index('--') + 1:]
var = rest[0] if rest else 'Sandstone'
info = json.load(open(info_p))
SZ = os.path.basename(info_p)[:-5]
ASSET, K, WH = 'Cliff_Tunnel' + SZ, {'Walk': 2.28, 'Crouch': 1.70}.get(SZ, 1.0), {'Walk': 1.1, 'Crouch': 1.0}.get(SZ, 0.9)          # height against the crawl entry, half width of the terrain hole
_tif = pp.d2._edds_to_tif


def staged_tif(ref):
    """the staged cliff's own mask and relief map; without this the new model wears the installed textures (jagged dark patches)"""
    p = _tif(ref)
    q = os.path.join(pp.CLIFFS_DIR, ASSET, os.path.basename(p))
    return q if ASSET + '_' in os.path.basename(p) and os.path.exists(q) else p


pp.d2._edds_to_tif = staged_tif
pp.d2.imc.clear_scene()
scene, cam = pp.d2._setup_cycles(960, 640, 28)
scene.render.threads_mode, scene.render.threads = 'FIXED', 3
pr = bpy.context.preferences.addons['cycles'].preferences
for t in ('OPTIX', 'CUDA', 'HIP'):          # the graphics card if there is one
    try:
        pr.compute_device_type = t
        pr.get_devices()
        if any(d.type == t for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == t
            scene.cycles.device = 'GPU'
            break
    except TypeError:
        pass
dx, dy = info['heading']
C = M.Rotation(math.radians(90) - math.atan2(dy, dx), 4, 'Z') @ M.Translation(-V(info['mouth']))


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


cliff = imp(os.path.join(pp.CLIFFS_DIR, ASSET, ASSET + '.fbx'))
mat = pp.build_mat(ASSET, var, cliff.data.uv_layers[0].name)
for i in range(len(cliff.data.materials)):
    cliff.data.materials[i] = mat
cliff.matrix_world = C @ cliff.matrix_world
cliff.cycles.shadow_terminator_geometry_offset, cliff.cycles.shadow_terminator_offset = 0.4, 0.2          # else Cycles draws triangle-shaped shadow spikes that are not in the model
t = imp(tun)
m = bpy.data.materials.new('tunnel')
m.use_nodes = True
n, l = m.node_tree.nodes, m.node_tree.links
b = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
b.inputs['Roughness'].default_value = 0.9
tex = n.new('ShaderNodeTexImage')
tex.image = bpy.data.images.load(os.path.join(pp.d2.__dict__.get('ADDON', os.getcwd()), 'Prefabs/Rocks/Cliffs/_Layers/CliffLayer_CliffBlocksCream_BCR.tif'))
mp = n.new('ShaderNodeMapping')
mp.inputs['Scale'].default_value = (8, 8, 8)
uv = n.new('ShaderNodeUVMap')
uv.uv_map = t.data.uv_layers[0].name
mix = n.new('ShaderNodeMixRGB')
mix.blend_type, mix.inputs[0].default_value, mix.inputs[2].default_value = 'MULTIPLY', 1.0, (0.385, 0.225, 0.172, 1)
l.new(uv.outputs[0], mp.inputs[0]), l.new(mp.outputs[0], tex.inputs[0]), l.new(tex.outputs[0], mix.inputs[1]), l.new(mix.outputs[0], b.inputs['Base Color'])
for i in range(len(t.data.materials)):
    t.data.materials[i] = m
# ground with the hole of the terrain: 0.3 to 3.8 m, 1.8 m wide
g = bpy.data.meshes.new('ground')
X, Y = (-60, -WH, WH, 60), (-60, 0.3, 3.8, 60)
g.from_pydata([(x, y, 0) for y in Y for x in X], [], [(j * 4 + i, j * 4 + i + 1, j * 4 + i + 5, j * 4 + i + 4) for j in range(3) for i in range(3) if not (i == 1 and j == 1)])
go = bpy.data.objects.new('ground', g)
scene.collection.objects.link(go)
gm = bpy.data.materials.new('ground')
gm.use_nodes = True
next(x for x in gm.node_tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.24, 0.17, 0.11, 1)
g.materials.append(gm)
# the lower end is closed by the next piece
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, {'Walk': 13.0, 'Crouch': 12.0}.get(SZ, 10.55), -2.4), rotation=(math.radians(90), 0, 0))
bpy.context.object.data.materials.append(m)
base_exposure = scene.view_settings.exposure
CAMS = {'near': ((-1.2, -7.0, 1.7), (0, 0, 0.7), 24), 'mouth': ((-0.3, -2.7, 1.1), (0.05, 1.0, 0.45), 22), 'crawl': ((0.0, -0.4, 0.42), (0.0, 3.0, 0.15), 20), 'wall': ((0.1, 0.5, 0.5), (0.7, 0.85, 0.55), 26)}
for k in views.split(','):
    eye, look, lens = CAMS[k]
    if K > 1:          # eye level and target go up with the size of the passage
        eye, look = (eye[0], eye[1] - 0.6 * (K - 1), max(eye[2], eye[2] * K * 0.72)), (look[0], look[1], look[2] * K)
    cam.location, cam.data.lens, cam.data.clip_start = eye, lens, 0.02
    cam.rotation_euler = (V(look) - V(eye)).to_track_quat('-Z', 'Y').to_euler()
    if k in ('crawl', 'wall'):          # daylight from behind plus a little lamp, or it is black
        lt = bpy.data.objects.get('lamp') or bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT'))
        if lt.name not in scene.collection.objects:
            scene.collection.objects.link(lt)
        lt.data.energy, lt.data.shadow_soft_size, lt.location = 40, 0.1, V(eye) + V((-0.1, -0.1, 0.12))
    scene.view_settings.exposure = base_exposure + {'mouth': 1.5, 'crawl': 1.5, 'wall': 1.0}.get(k, 0.0)
    scene.render.filepath = out + '_' + k + '.png'
    bpy.ops.render.render(write_still=True)
    print('PREVIEW', k, flush=True)
