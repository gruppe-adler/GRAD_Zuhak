"""Close the small holes (open edge loops) of installed cave shell FBXs, in every mesh (LODs and UTM_ collider).
  blender --factory-startup -b --python-exit-code 1 --python cave_fill_holes.py -- <out folder> <fbx> [<fbx> ...]
Writes <out folder>/<name>.fbx and prints per mesh the open edges before and after. Loops with a bounding box diagonal over MAX_HOLE (1.2 m) are left alone.
The filled faces take material, smoothing and UVs from the faces around the hole; in the atlas layer 'UVMask' a patch never spans two islands."""
import bpy, bmesh, sys, os, json
from mathutils import Vector

MAX_HOLE, WELD, ATLAS = 1.2, 1e-4, 'UVMask'
args = sys.argv[sys.argv.index('--') + 1:]
out, files = args[0], args[1:]
os.makedirs(out, exist_ok=True)


def open_loops(bm):
    left = set(e for e in bm.edges if len(e.link_faces) == 1)
    while left:
        e = left.pop()
        grp, stack = [e], [e]
        while stack:
            for v in stack.pop().verts:
                for n in v.link_edges:
                    if n in left:
                        left.remove(n)
                        grp.append(n)
                        stack.append(n)
        yield grp


def diag(edges, mw):
    vs = [mw @ v.co for e in edges for v in e.verts]
    return Vector([max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]).length


def cycles(edges):
    """the simple vertex cycles of a set of boundary edges (bmesh.ops.holes_fill skips loops whose neighbours disagree in winding)"""
    adj = {}
    for e in edges:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)

    def drop(a, b):
        adj[a].remove(b)
        adj[b].remove(a)

    for start in list(adj):
        while adj[start]:
            path = [start]
            while path and adj[path[-1]]:
                v = path[-1]
                n = adj[v][0]
                drop(v, n)
                if n in path:
                    i = path.index(n)
                    yield path[i:]
                    del path[i + 1:]
                else:
                    path.append(n)


def fill(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=WELD)
    before = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    # first the flaps: decimation leaves single triangles hanging from an edge that already has two faces; they are no hole, just a splinter
    flaps = 0
    while True:
        bad = [f for f in bm.faces if sum(1 for e in f.edges if len(e.link_faces) == 1) >= 2 and any(len(e.link_faces) > 2 for e in f.edges)]
        if not bad:
            break
        flaps += len(bad)
        bmesh.ops.delete(bm, geom=bad, context='FACES')
    todo = [e for g in open_loops(bm) if diag(g, ob.matrix_world) <= MAX_HOLE for e in g]
    old = set(bm.faces)
    for ring in list(cycles(todo)):
        if len(ring) >= 3:
            try:
                bm.faces.new(ring)
            except ValueError:
                pass      # that face exists already
    new = [f for f in bm.faces if f not in old]
    if new:
        new = bmesh.ops.triangulate(bm, faces=new)['faces']
    uvs = list(bm.loops.layers.uv.values())
    newset = set(new)
    for f in new:
        near = [n for e in f.edges for n in e.link_faces if n not in newset] or [n for v in f.verts for n in v.link_faces if n not in newset]
        if not near:
            continue
        ref = near[0]
        f.material_index, f.smooth = ref.material_index, ref.smooth
        # winding must continue the neighbour's: a shared edge runs in opposite directions on its two faces
        for loop in f.loops:
            other = [l for l in loop.edge.link_loops if l.face in near]
            if other:
                if other[0].vert == loop.vert:
                    f.normal_flip()
                break
        for layer in uvs:
            vals = []
            for loop in f.loops:
                src = [l for l in loop.vert.link_loops if l.face not in newset]
                pick = next((l for l in src if l.face == ref), src[0] if src else None)
                vals.append(pick[layer].uv.copy() if pick else ref.loops[0][layer].uv.copy())
            if layer.name == ATLAS and max((a - b).length for a in vals for b in vals) > 0.02:
                vals = [ref.loops[i % len(ref.loops)][layer].uv.copy() for i in range(3)]
            for loop, uv in zip(f.loops, vals):
                loop[layer].uv = uv
    after = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    return before, after, len(new), flaps


for path in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    name = os.path.splitext(os.path.basename(path))[0]
    for o in bpy.data.objects:
        if o.type == 'MESH':
            b, a, n, fl = fill(o)
            print('RESULT %s %s open %d -> %d, removed %d flaps, added %d tris, total %d' % (name, o.name.replace(name, ''), b, a, fl, n, len(o.data.polygons)))
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
