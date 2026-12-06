"""No new vertex may leave the old surface, and cutting must not open edges.  blender -b --python checkgeo.py -- before after ..."""
import bpy, bmesh, sys
from mathutils.bvhtree import BVHTree


def grab(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    bpy.context.view_layer.update()
    out = {}
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        V = [o.matrix_world @ v.co for v in o.data.vertices]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
        open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
        bm.free()
        out[o.name] = (V, [list(p.vertices) for p in o.data.polygons], open_e)
    return out


args = sys.argv[sys.argv.index('--') + 1:]
for a, b in zip(args[::2], args[1::2]):
    A, B = grab(a), grab(b)
    for name in A:
        tree = BVHTree.FromPolygons(A[name][0], A[name][1])
        far = max(tree.find_nearest(B[name][0][i])[3] for i in {i for f in B[name][1] for i in f})
        tree2 = BVHTree.FromPolygons(B[name][0], B[name][1])
        lost = max(tree2.find_nearest(A[name][0][i])[3] for i in {i for f in A[name][1] for i in f})
        print('GEO %s: farthest new point from old surface %.2f mm, old point from new %.2f mm; open edges %d -> %d' %
              (name, far * 1000, lost * 1000, A[name][2], B[name][2]), flush=True)
