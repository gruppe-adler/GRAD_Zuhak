"""Collision floor that lies above the visible floor at an outlet (players trip over a step they cannot see): lowers it to the visible floor. Nothing else changes.
  blender -b --factory-startup --python-exit-code 1 -P cave_collider_floor.py -- <shell fbx> <out fbx> <outlet empty name> [reach m, default 1.6]"""
import sys
import bmesh
import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]
src, out, name, reach = a[0], a[1], a[2], float(a[3]) if len(a) > 3 else 1.6
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
vis = next(o for o in bpy.data.objects if o.name.endswith('_LOD0'))
col = next(o for o in bpy.data.objects if o.name.startswith('UTM_'))
p = bpy.data.objects[name].matrix_world.translation
tree = lambda o: BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(f.vertices) for f in o.data.polygons])
t, X, inv = tree(vis), col.matrix_world, col.matrix_world.inverted()


def step():
    c, worst = tree(col), 0
    for i in range(-15, 16):
        for j in range(-15, 16):
            q = p + V((i * .1, j * .1, 0.8))
            h, k = c.ray_cast(q, V((0, 0, -1)), 3), t.ray_cast(q, V((0, 0, -1)), 3)
            if h[0] and k[0] and h[1].z > .5 and k[1].z > .5:
                worst = max(worst, h[0].z - k[0].z)
    return round(worst, 3)


print('FLOOR step before', step(), 'm')
moved = 0
# the collider is coarse: first cut its floor near the outlet into pieces of about 0.25 m
bm = bmesh.new()
bm.from_mesh(col.data)
for _ in range(6):
    bm.normal_update()
    long = {e for f in bm.faces if (X.to_3x3() @ f.normal).normalized().z > .35 and min((X @ v.co - p).xy.length for v in f.verts) < reach + 1 and min((X @ v.co).z for v in f.verts) > p.z - 1.8
            for e in f.edges if (X.to_3x3() @ (e.verts[0].co - e.verts[1].co)).length > 0.25}
    if not long:
        break
    bmesh.ops.subdivide_edges(bm, edges=list(long), cuts=1)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
bm.to_mesh(col.data)
bm.free()
print('FLOOR collider triangles', len(col.data.polygons))
for v in col.data.vertices:
    q = X @ v.co
    if (q.xy - p.xy).length > reach or not p.z - 1.6 < q.z < p.z - 0.2:          # floor vertices only, not the walls above
        continue
    k = t.ray_cast(q + V((0, 0, 0.5)), V((0, 0, -1)), 1.5)
    if k[0] and k[1].z > .5 and 0.02 < q.z - k[0].z < 0.6:
        q.z = k[0].z - 0.01
        v.co = inv @ q
        moved += 1
print('FLOOR moved', moved, 'points, step after', step(), 'm')
bpy.ops.export_scene.fbx(filepath=out, use_selection=False, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=False, mesh_smooth_type='OFF', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
