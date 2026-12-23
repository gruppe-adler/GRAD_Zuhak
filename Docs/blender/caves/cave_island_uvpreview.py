"""Offline preview of the island texture mapping: imports an exported island FBX (LOD0), puts the real Cave_Dripstone BCR on UV1 and renders
flat-lit texture views from below (like the in-engine screenshots), so seams in the texture can be judged without going through Workbench.

  blender --factory-startup -b --python-exit-code 1 --python cave_island_uvpreview.py -- <fbx> <out prefix> [key]

Views: _up (looking up at the pad from 1.6 m below, 60 degrees off vertical), _root (30-50 cm from a pendant root), _side.
"""
import math, os, sys
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
fbx, outp = args[0], args[1]
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'Assets', 'Tunnels', 'Cave', 'Textures', os.environ.get('ISL_PREV_TEX', 'Cave_Chalk_BCR') + '.tif'))   # the island emats use Cave_Chalk since 2026-12-19; ISL_PREV_TEX=Cave_Dripstone_BCR for the old look

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
lod0 = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_LOD0')]
assert lod0, [o.name for o in bpy.data.objects]
ob = lod0[0]
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o is not ob:
        bpy.data.objects.remove(o, do_unlink=True)

img = bpy.data.images.load(TEX)
mat = bpy.data.materials.new('prev')
mat.use_nodes = True
nt = mat.node_tree
for n in list(nt.nodes):
    nt.nodes.remove(n)
out = nt.nodes.new('ShaderNodeOutputMaterial')
bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
tex = nt.nodes.new('ShaderNodeTexImage')
tex.image = img
uvn = nt.nodes.new('ShaderNodeUVMap')
uvn.uv_map = ob.data.uv_layers[0].name
nt.links.new(uvn.outputs[0], tex.inputs[0])
nt.links.new(tex.outputs[0], bsdf.inputs['Base Color'])
nt.links.new(bsdf.outputs[0], out.inputs[0])
bsdf.inputs['Roughness'].default_value = 0.9
ob.data.materials.clear()
ob.data.materials.append(mat)
for p in ob.data.polygons:
    p.material_index = 0

sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'FLAT'
sh.color_type = 'TEXTURE'
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
sc.render.film_transparent = False
sc.world = bpy.data.worlds.new('w')
sc.world.color = (0.5, 0.5, 0.5)
sc.display.render_aa = '8'
sc.view_settings.view_transform = 'Standard'


def shot(name, cam_pos, target, lens=35):
    cam_d = bpy.data.cameras.new('c')
    cam_d.lens = lens
    cam = bpy.data.objects.new('c', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = cam_pos
    d = Vector(target) - Vector(cam_pos)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = outp + '_' + name + '.png'
    bpy.ops.render.render(write_still=True)


bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
cx = sum(v.x for v in bb) / 8
cy = sum(v.y for v in bb) / 8
zmin = min(v.z for v in bb)
shot('up', (cx - 0.3, cy - 1.8, zmin - 0.4), (cx, cy, 0.0), 24)
shot('side', (cx, cy - 4.0, zmin * 0.5), (cx, cy, zmin * 0.5), 40)
# close-ups around the longest pendant (its tip is the lowest vertex): four azimuths, half way down, 0.9 m away, and a look up at its root
import numpy as _np
_V = _np.array([(ob.matrix_world @ v.co)[:] for v in ob.data.vertices])
_t = _V[_V[:, 2].argmin()]
_mid = _t[2] * 0.5
for _a in (0, 90, 180, 270):
    _r = math.radians(_a)
    shot('p%d' % _a, (_t[0] + 0.9 * math.cos(_r), _t[1] + 0.9 * math.sin(_r), _mid), (_t[0], _t[1], _mid), 35)
shot('root', (_t[0] + 0.45, _t[1] - 0.45, _t[2] * 0.25), (_t[0], _t[1], 0.0), 30)
# any other pendant: PREV_PEND="x,y,L" (island frame, as in cave_island_proto.ISLANDS): four azimuths at 0.25 L below the ceiling, 0.9 m away
if os.environ.get('PREV_PEND'):
    _px, _py, _pl = [float(v) for v in os.environ['PREV_PEND'].split(',')]
    for _a in (0, 90, 180, 270):
        _r = math.radians(_a)
        shot('q%d' % _a, (_px + 0.9 * math.cos(_r), _py + 0.9 * math.sin(_r), -0.3 * _pl), (_px, _py, -0.3 * _pl), 35)
print('PREVIEW', outp)
