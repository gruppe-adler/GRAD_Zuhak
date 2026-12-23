"""Where the UV is stretched: renders the island LOD0 coloured by UV anisotropy (green 1, yellow 1.5, red >= 3) and by texel density relative to the median
(blue = too coarse, red = too fine), looking up from below. blender --factory-startup -b --python-exit-code 1 --python cave_island_uvheat.py -- <fbx> <out prefix>"""
import sys, math, numpy as np, bpy
from mathutils import Vector
fbx, outp = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_LOD0'))
me = ob.data
nv = len(me.vertices)
V = np.empty(nv * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
L = np.empty(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', L); T = L.reshape(-1, 3)
uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
p1, p2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
det = np.where(np.abs(det) < 1e-14, 1e-14, det)
inv = np.stack([np.stack([e2[:, 1], -e2[:, 0]], 1), np.stack([-e1[:, 1], e1[:, 0]], 1)], 1) / det[:, None, None]
J = np.einsum('nia,nab->nib', np.stack([p1, p2], 2), inv)
sv = np.linalg.svd(J, compute_uv=False)          # sv = 3D metres per UV unit
aniso = sv[:, 0] / np.maximum(sv[:, 1], 1e-12)
a3 = 0.5 * np.linalg.norm(np.cross(p1, p2), axis=1)
dens = np.sqrt(np.abs(0.5 * det) / np.maximum(a3, 1e-12))
med = np.median(dens)
def ramp(t):
    t = np.clip(t, 0, 1)
    return np.stack([t, 1 - 0.6 * t, 0.1 * np.ones_like(t)], 1)
cols = {'aniso': ramp((aniso - 1.0) / 2.0), 'dens': ramp(np.abs(np.log2(np.maximum(dens / med, 1e-3))) / 1.5)}
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'FLAT'
sc.display.shading.color_type = 'VERTEX'
sc.render.resolution_x, sc.render.resolution_y = 1400, 900
sc.world = bpy.data.worlds.new('w'); sc.world.color = (0.4, 0.4, 0.4)
sc.view_settings.view_transform = 'Standard'
bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
cx = sum(v.x for v in bb) / 8; cy = sum(v.y for v in bb) / 8; zmin = min(v.z for v in bb)
cd = bpy.data.cameras.new('c'); cd.lens = 24
cam = bpy.data.objects.new('c', cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (cx - 0.3, cy - 1.8, zmin - 0.4)
cam.rotation_euler = (Vector((cx, cy, 0.0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
for name, c in cols.items():
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    att = me.color_attributes.new(name='c', type='FLOAT_COLOR', domain='CORNER')
    rgba = np.concatenate([np.repeat(c, 3, axis=0), np.ones((len(T) * 3, 1))], 1).astype(np.float32)
    att.data.foreach_set('color', rgba.reshape(-1))
    sc.render.filepath = outp + '_' + name + '.png'
    bpy.ops.render.render(write_still=True)
print('HEAT done')
