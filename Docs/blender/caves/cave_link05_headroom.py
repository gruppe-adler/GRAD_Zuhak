"""Raise the ceiling of cave link 05 (Blister) by 0.3 m along its whole length; players got stuck in it even when prone (2026-12-22).

  blender --factory-startup -b --python-exit-code 1 --python cave_link05_headroom.py -- <in.fbx> <out.fbx>

All LODs and the collider get the same smooth vertical shift: nothing below z 0.5 (floor), full height from 0.9 to 1.45 (ceiling), nothing above 2.6 (outer skin).
UVs, materials, sockets and triangle order stay, normals follow the shift. Run it once only, on the model from before the change."""
import bpy, sys
import numpy as np
SRC, DST = sys.argv[sys.argv.index('--') + 1:]
UP = 0.3


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t), np.where((t > 0) & (t < 1), 6 * t * (1 - t), 0)


def shift(p):
    """height added at each point, and its slope in x and z"""
    x, z = p[:, 0], p[:, 2]
    a, da = smooth((z - 0.5) / 0.4)
    b, db = smooth((2.6 - z) / 1.15)
    c, dc = smooth(3 - np.abs(x))
    return UP * a * b * c, UP * a * b * dc * -np.sign(x), UP * c * (da / 0.4 * b - a * db / 1.15)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC, colors_type='LINEAR')
for im in list(bpy.data.images):
    bpy.data.images.remove(im)
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    me = o.data
    M = np.array(o.matrix_world)
    R = M[:3, :3]
    v = np.empty(3 * len(me.vertices)); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    n = np.empty(3 * len(me.loops)); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3)
    li = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', li)
    w = v @ R.T + M[:3, 3]
    dz, gx, gz = shift(w)
    assert gz.min() > -0.9, 'surface would fold over'
    w[:, 2] += dz
    v2 = (w - M[:3, 3]) @ np.linalg.inv(R).T
    N = n @ np.linalg.inv(R)
    N[:, 2] /= 1 + gz[li]
    N[:, 0] -= gx[li] * N[:, 2]
    N = N @ R
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    me.vertices.foreach_set('co', v2.astype(np.float32).ravel())
    me.update()
    me.normals_split_custom_set(N.tolist())
    print('L5UP', o.name, 'moved', int((dz > 0.01).sum()), 'of', len(dz), 'points, custom props', list(o.keys()))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=DST, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False,
                         bake_anim=False, path_mode='STRIP', colors_type='LINEAR')
