"""Low poly input for ../caves/cave_shell_bake.py from an installed cave shell (2026-12-23): its LOD1 becomes LOD0, LOD2 becomes LOD1, and a
new LOD2 is decimated from that (PREP_LAST, share of LOD2's triangles kept; the joints stay as they are).
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_prep.py -- <out folder OUTSIDE the addon> Collapse [Lake ...]
Then, per shell: cave_shell_bake.py -- <out>/<model>.fbx <installed fbx> <a shell_mask.json> <bake folder> <model>
The shells are closed meshes: what must not move is the surface at the joints (JOINT m around each socket), reported per LOD as the
distance to the installed LOD0. Single missing triangles (holes of 3-4 edges) are filled, folded ones removed
(reported as cm2 and count, before and after, then the edges that do not have two faces)."""
import bpy, bmesh, json, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
JOINT, LAST = float(os.environ.get('PREP_JOINT', '1.6')), float(os.environ.get('PREP_LAST', '0.5'))
args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
assert not OUT.lower().startswith(ADDON.lower()), 'stage outside the addon'
os.makedirs(OUT, exist_ok=True)


def fill(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    n = len(bm.faces)
    layers = list(bm.loops.layers.uv.values())
    border = [e for e in bm.edges if len(e.link_faces) == 1]
    if border:
        new = bmesh.ops.holes_fill(bm, edges=border, sides=4)['faces']
        for f in new:
            mate = next(g for e in f.edges for g in e.link_faces if g is not f)
            f.material_index, f.smooth = mate.material_index, True
            for l in f.loops:
                src = next(k for k in l.vert.link_loops if k.face is not f)
                for uv in layers:
                    l[uv].uv = src[uv].uv
        bmesh.ops.triangulate(bm, faces=[f for f in new if len(f.verts) > 3])
    left = sum(len(e.link_faces) == 1 for e in bm.edges)
    n = len(bm.faces) - n
    bm.to_mesh(me)
    bm.free()
    return n, left


def bad_area(tree, tri):
    """Area of a triangle that faces against the original surface around it (a fold), else 0"""
    a, b, c = tri
    n = (b - a).cross(c - a)
    area = n.length / 2
    if area < 1e-9:
        return 0.0
    n.normalize()
    near = tree.find_nearest_range((a + b + c) / 3, 0.03)
    return area if near and max(h[1].dot(n) for h in near) < 0.1 else 0.0


def unfold(me, tree, rounds=12):
    """Folded triangles (left by the collapse) go: the edge collapse next to each that leaves the least folded area is taken. Every
    face keeps its own UV mapping, extended to the moved corner. Returns the folded area in cm2 and count, before and after."""
    bm = bmesh.new()
    bm.from_mesh(me)
    uvs = list(bm.loops.layers.uv.values())
    tri = lambda f, v=None, to=None: [to if l.vert is v else l.vert.co for l in f.loops]
    bad = lambda: [(a, f) for f in bm.faces if (a := bad_area(tree, tri(f))) > 0]
    first = found = bad()
    first = (round(sum(a for a, _ in first) * 1e4), len(first))
    for _ in range(rounds):
        done = 0
        for _, f in sorted(found, key=lambda x: -x[0]):
            if not f.is_valid or not bad_area(tree, tri(f)):
                continue
            around = {f} | {g for e in f.edges for g in e.link_faces}
            best = None
            for e in {e for g in around for e in g.edges}:
                for v, w in (e.verts, reversed(e.verts)):
                    faces = [g for g in v.link_faces if w not in g.verts]
                    ring = {g for g in v.link_faces} | {g for g in w.link_faces}
                    if len({x.other_vert(v) for x in v.link_edges} & {x.other_vert(w) for x in w.link_edges}) != 2:
                        continue                                   # would tear or pinch the surface
                    old = sum(bad_area(tree, tri(g)) for g in ring)
                    new = 0.0
                    for g in faces:
                        k = tri(g, v, w.co)
                        n = (k[1] - k[0]).cross(k[2] - k[0])
                        new += bad_area(tree, k) + (1.0 if n.length < 1e-8 else 0.0)
                        off = tree.find_nearest((k[0] + k[1] + k[2]) / 3)[3]
                        new += max(0.0, off - 0.03)                # and it must stay on the original surface
                    if new < old * 0.7 and (best is None or old - new > best[0]):
                        best = (old - new, v, w, faces)
            if best is None:
                continue
            _, v, w, faces = best
            for g in faces:
                k = [l.vert.co.copy() for l in g.loops]
                if (k[1] - k[0]).cross(k[2] - k[0]).length < 1e-9:
                    continue
                for uv in uvs:
                    q = [Vector((l[uv].uv.x, l[uv].uv.y, 0.0)) for l in g.loops]
                    r = barycentric_transform(w.co, *k, *q)
                    l = next(l for l in g.loops if l.vert is v)
                    if r == r and (r - q[0]).length < 4 * max((q[1] - q[0]).length, (q[2] - q[0]).length, 1e-6):
                        l[uv].uv = (r.x, r.y)
            bmesh.ops.weld_verts(bm, targetmap={v: w})
            done += 1
        found = bad()
        if not done or not found:
            break
    assert all(len(f.verts) == 3 for f in bm.faces)
    last = (round(sum(a for a, _ in found) * 1e4), len(found))
    left = sum(len(e.link_faces) != 2 for e in bm.edges)
    bm.to_mesh(me)
    bm.free()
    return first, last, left


for key in args[1:]:
    name = 'TT_Cave_Shell_' + key
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave', 'Modular', name + '.fbx'))
    ob = [bpy.data.objects['%s_LOD%d' % (name, i)] for i in range(3)]
    assert '%s_LOD3' % name not in bpy.data.objects
    sockets = [o.matrix_world.translation.copy() for o in bpy.data.objects if o.type == 'EMPTY']
    base = ob[0].data
    slots = lambda me: np.bincount([p.material_index for p in me.polygons], minlength=len(me.materials)).tolist()
    s0 = slots(base)
    tree = BVHTree.FromPolygons([v.co.copy() for v in base.vertices], [tuple(p.vertices) for p in base.polygons])
    filled = [fill(o.data) for o in ob[1:]]
    last = ob[2].copy()
    last.data = ob[2].data.copy()
    bpy.context.scene.collection.objects.link(last)
    vg = last.vertex_groups.new(name='free')
    few = {k for k, c in enumerate(slots(last.data)) if c < 50}      # a slot of a single triangle must not run empty
    hold = {v for p in last.data.polygons if p.material_index in few for v in p.vertices}
    vg.add([v.index for v in last.data.vertices if v.index not in hold and min((v.co - s).length for s in sockets) > JOINT + 0.3], 1.0, 'REPLACE')
    m = last.modifiers.new('d', 'DECIMATE')
    m.ratio, m.vertex_group, m.vertex_group_factor, m.use_collapse_triangulate = LAST, 'free', 1000.0, True
    bpy.context.view_layer.objects.active = last
    bpy.ops.object.select_all(action='DESELECT')
    last.select_set(True)
    bpy.ops.object.modifier_apply(modifier='d')
    last.vertex_groups.clear()
    new = [ob[1], ob[2], last]
    unfolded = [unfold(o.data, tree) for o in new]
    bpy.data.objects.remove(ob[0])
    rep = dict(shell=key, tris=[len(base.polygons)] + [len(o.data.polygons) for o in new], filled=filled, unfolded=unfolded, slot_tris=[s0] + [slots(o.data) for o in new],
               uv=[l.name for l in new[0].data.uv_layers], joint_mm=[], off_mm=[])
    for i, o in enumerate(new):
        o.name = 'tmp%d' % i
    for i, o in enumerate(new):
        o.name = o.data.name = '%s_LOD%d' % (name, i)
        d = [(tree.find_nearest(v.co)[3] * 1000, min((v.co - s).length for s in sockets)) for v in o.data.vertices]
        near = [a for a, b in d if b < JOINT] or [-1]
        rep['joint_mm'].append([len(near), round(float(np.percentile(near, 99)), 2), round(max(near), 1)])
        rep['off_mm'].append([round(float(np.percentile([a for a, _ in d], q)), 1) for q in (50, 95, 100)])
        assert all(b > 0 for a, b in zip(rep['slot_tris'][0], rep['slot_tris'][i + 1]) if a), ('a slot ran empty', rep)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    json.dump(rep, open(os.path.join(OUT, name + '_prep.json'), 'w'), indent=1)
    print('PREP', json.dumps(rep), flush=True)
