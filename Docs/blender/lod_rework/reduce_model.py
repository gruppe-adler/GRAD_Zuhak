"""Lighter LOD chain for a finished model, from its installed FBX (2026-12-23).
  blender --factory-startup -b --python-exit-code 1 --python reduce_model.py -- <out folder OUTSIDE the addon> <fbx inside the addon> <tris LOD0> <LOD1> ...
Fewer triangles, but every corner takes its shading normal from the original surface, so the shape keeps its look. UVs, slots and
colliders stay. An aim of -1, -2 ... takes out that many whole subdivision steps instead: for evenly subdivided cloth, whose weave would
warp under a free reduction. REDUCE_PIN="0.12,0.36" (walls) leaves every point that far (m) from the model's two ends along X where it is, so that the
joints with the neighbouring pieces stay closed; the report then says how far any of them moved. REDUCE_KEEP_REST=1 keeps the installed detail levels after the ones that
are given here (held ends stop far levels from getting light). Straw cards (materials with 'Alpha', regular grids) lose whole grid lines instead, so they keep their outline."""
import bpy, bmesh, json, math, os, re, sys, time
from mathutils import Vector, geometry
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
args = sys.argv[sys.argv.index('--') + 1:]
OUT, FBX, AIMS = os.path.abspath(args[0]), args[1], [int(a) for a in args[2:]]
assert not OUT.lower().startswith(ADDON.lower()), 'stage outside the addon'
os.makedirs(OUT, exist_ok=True)
NAME = os.path.basename(FBX)[:-4]
PIN = [float(x) for x in os.environ['REDUCE_PIN'].split(',')] if os.environ.get('REDUCE_PIN') else None
t0 = time.time()
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
bpy.ops.import_scene.fbx(filepath=os.path.join(ADDON, FBX))
objs = list(bpy.data.objects)
collider = [o for o in objs if o.type == 'MESH' and re.match(r'U(TM|CX|BX|SP|CL|CS)_', o.name)]
visual = [o for o in objs if o.type == 'MESH' and o not in collider]
first = [o for o in visual if o.name.endswith('_LOD0')] or (visual if len(visual) == 1 else [])
assert len(first) == 1, [o.name for o in visual]
src = first[0]
others = [o for o in objs if o.type != 'MESH']
REST = []
for o in visual:
    k = int(o.name.rsplit('_LOD', 1)[-1]) if '_LOD' in o.name else 0
    if os.environ.get('REDUCE_KEEP_REST') and k >= len(AIMS):
        REST.append((k, o))
    elif o is not src:
        bpy.data.objects.remove(o)
tris = lambda me: sum(len(p.vertices) - 2 for p in me.polygons)

sm = src.data
sm.calc_loop_triangles()
corners = [Vector(c.vector) for c in sm.corner_normals]
tri = [(tuple(t.vertices), tuple(t.loops), t.normal.copy(), t.material_index) for t in sm.loop_triangles]
co = [v.co.copy() for v in sm.vertices]
tree = BVHTree.FromPolygons(co, [t[0] for t in tri])
size = max(src.dimensions)


def normal_at(p, face_n, mat):
    """Shading normal of the original at p, from a face that looks the same way and has the same material"""
    best = None
    for reach in (0.003, 0.02):
        for loc, _, i, d in tree.find_nearest_range(p, size * reach) or ():
            ids, loops, n, m = tri[i]
            fit = n.dot(face_n)
            if m == mat and fit > 0.35:
                cost = d + size * 0.004 * (1 - fit)
                if best is None or cost < best[0]:
                    best = (cost, loc, ids, loops)
        if best:
            break
    if not best:
        return None
    _, loc, (a, b, c), loops = best
    ab, ac = co[b] - co[a], co[c] - co[a]
    area = ab.cross(ac)
    if area.length_squared < 1e-16:
        return corners[loops[0]]
    k = area / area.length_squared
    w1, w2 = (loc - co[a]).cross(ac).dot(k), ab.cross(loc - co[a]).dot(k)
    n = corners[loops[0]] * (1 - w1 - w2) + corners[loops[1]] * w1 + corners[loops[2]] * w2
    return n.normalized() if n.length > 1e-6 else None


def is_card(mat):
    return 'Alpha' in sm.materials[mat].name


def cards(bm, uv, level):
    """Every card is a grid of 4 x 5 points: keep its rim lines and some between; far away fewer, larger cards"""
    todo, groups = {f for f in bm.faces if is_card(f.material_index)}, []
    while todo:
        stack, g = [todo.pop()], []
        while stack:
            f = stack.pop()
            g.append(f)
            for e in f.edges:
                for h in e.link_faces:
                    if h in todo:
                        todo.remove(h)
                        stack.append(h)
        groups.append(g)
    groups.sort(key=lambda g: tuple(round(x, 4) for x in g[0].verts[0].co))
    share, grow = [(1, 1.0), (1, 1.0), (3, 1.5), (6, 2.0)][min(level, 3)]
    gone = []
    for i, g in enumerate(groups):
        verts = {v for f in g for v in f.verts}
        if i % share == 0:
            at = {}
            for f in g:
                for l in f.loops:
                    at[(round(l[uv].uv.x, 3), round(l[uv].uv.y, 3))] = l.vert
            us, vs = sorted({u for u, _ in at}), sorted({v for _, v in at})
            assert len(at) == len(us) * len(vs), 'not a grid'
            ku, kv = ([us[0], us[len(us) // 2], us[-1]], [vs[0], vs[len(vs) // 2], vs[-1]]) if level == 0 else ([us[0], us[-1]], [vs[0], vs[len(vs) // 2], vs[-1]])
            if level > 1:
                kv = [vs[0], vs[-1]]
            mid = sum((v.co for v in verts), Vector()) / len(verts)
            want = sum((f.normal * f.calc_area() for f in g), Vector())
            new = {(u, v): bm.verts.new(mid + (at[u, v].co - mid) * grow) for u in ku for v in kv}
            for a, b in zip(ku, ku[1:]):
                for c, d in zip(kv, kv[1:]):
                    q = [(a, c), (b, c), (b, d), (a, d)]
                    f = bm.faces.new([new[k] for k in q])
                    f.normal_update()
                    if f.normal.dot(want) < 0:
                        f.normal_flip()
                    f.material_index, f.smooth = g[0].material_index, True
                    back = {new[k]: k for k in q}
                    for l in f.loops:
                        l[uv].uv = back[l.vert]
        gone += verts
    bmesh.ops.delete(bm, geom=gone, context='VERTS')


def uv_from_original(me):
    """Un-subdivide keeps original points but shifts their texture position: give each its own back, from the side it is seen from"""
    kd = KDTree(len(co))
    for k, c in enumerate(co):
        kd.insert(c, k)
    kd.balance()
    for p in me.polygons:
        for li in p.loop_indices:
            q = me.vertices[me.loops[li].vertex_index].co
            _, v, d = kd.find(q)
            assert d < 1e-5, 'not an original point'
            best = None
            for _, _, i, d in tree.find_nearest_range(q.lerp(p.center, 0.15), size * 0.05):
                if v in tri[i][0] and (best is None or d < best[0]):
                    best = (d, tri[i][1][tri[i][0].index(v)])
            assert best, 'no face of the original here'
            for a, b in zip(sm.uv_layers, me.uv_layers):
                b.data[li].uv = a.data[best[1]].uv


if PIN:
    wx = [(src.matrix_world @ c).x for c in co]
    x0, x1 = min(wx), max(wx)
    pinned = {k for k, x in enumerate(wx) if PIN[0] <= x - x0 <= PIN[1] or PIN[0] <= x1 - x <= PIN[1]}


def pin_drift(me):
    at = KDTree(len(me.vertices))
    for k, v in enumerate(me.vertices):
        at.insert(v.co, k)
    at.balance()
    return round(max(at.find(co[k])[2] for k in pinned), 6)


def level_mesh(i, aim):
    me = sm.copy()
    ob = bpy.data.objects.new('%s_LOD%d' % (NAME, i), me)
    me.name = ob.name
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = src.matrix_world
    straw = any(is_card(m) for m in range(len(sm.materials)))
    spent = 0
    if straw:
        bm = bmesh.new()
        bm.from_mesh(me)
        cards(bm, bm.loops.layers.uv[0], i)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        spent = sum(is_card(f.material_index) for f in bm.faces)
        bm.to_mesh(me)
        bm.free()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    free = tris(me) - spent
    if aim < 0:
        bm = bmesh.new()                    # Blender's triangulate writes all first halves, then all second ones
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        half, inner = len(bm.faces) // 2, []
        for k in range(half):
            shared = set(bm.faces[k].edges) & set(bm.faces[k + half].edges)
            assert len(shared) == 1, ('not the halves of a quad', k)
            inner += shared
        bmesh.ops.dissolve_edges(bm, edges=inner, use_verts=False)
        bm.to_mesh(me)
        bm.free()
        assert all(len(p.vertices) == 4 for p in ob.data.polygons), 'not a quad grid'
        full = len(ob.data.polygons)
        dec = ob.modifiers.new('u', 'DECIMATE')
        dec.decimate_type, dec.iterations = 'UNSUBDIV', -2 * aim
        bpy.ops.object.modifier_apply(modifier='u')
        got = len(ob.data.polygons)
        uv_from_original(ob.data)
        assert abs(got * 4 ** -aim / full - 1) < 0.1, ('steps not regular', full, got)
    elif free > aim - spent > 0:
        dec = ob.modifiers.new('d', 'DECIMATE')
        dec.use_collapse_triangulate = True
        if straw:
            g = ob.vertex_groups.new(name='solid')
            g.add(sorted({v for p in me.polygons if not is_card(p.material_index) for v in p.vertices}), 1.0, 'REPLACE')
            dec.vertex_group = 'solid'
        if PIN:                     # a point with weight 0 is never moved or merged
            assert not straw
            g = ob.vertex_groups.new(name='free')
            g.add([v.index for v in me.vertices if v.index not in pinned], 1.0, 'REPLACE')
            dec.vertex_group = 'free'
        dec.ratio = aim / tris(me)
        bpy.ops.object.modifier_apply(modifier='d')
    t = ob.modifiers.new('t', 'TRIANGULATE')
    t.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier='t')
    ob.vertex_groups.clear()
    me = ob.data
    out, kept = [Vector(c.vector) for c in me.corner_normals], 0
    for p in me.polygons:
        p.use_smooth = True
    for p in me.polygons:
        centre = p.center
        for li in p.loop_indices:
            q = me.vertices[me.loops[li].vertex_index].co
            n = normal_at(q.lerp(centre, 0.08), p.normal, p.material_index)
            if n is not None:
                out[li] = n
                kept += 1
    # one normal per point wherever the corners nearly agree: the engine stores a point once for every different normal, and
    # corners that differ by a degree made a model with fewer triangles bigger than before
    at = {}
    for l in me.loops:
        at.setdefault(l.vertex_index, []).append(l.index)
    for ring in at.values():
        groups = []
        for li in ring:
            for g in groups:
                if g[0].normalized().dot(out[li]) > 0.87:           # 30 degrees; real creases stay
                    g[0] += out[li]
                    g[1].append(li)
                    break
            else:
                groups.append([out[li].copy(), [li]])
        for n, ls in groups:
            for li in ls:
                out[li] = n.normalized()
    me.normals_split_custom_set(out)
    seen = {(l.vertex_index, tuple(round(x, 3) for x in out[l.index]), tuple(round(x, 5) for x in me.uv_layers[0].data[l.index].uv)) for l in me.loops}
    print('POINTS', i, len(me.vertices), 'in the engine', len(seen), flush=True)
    count = [0] * len(me.materials)
    for p in me.polygons:
        count[p.material_index] += 1
    print('LEVEL', i, len(me.polygons), 'normals from the original %.3f' % (kept / max(1, len(out))), flush=True)
    return ob, count


def uv_drift(me):
    """Texture position on the new surface against the original at the same place: 95 % and worst, as a share of one repeat"""
    a, b, off = sm.uv_layers[0].data, me.uv_layers[0].data, []
    for p in list(me.polygons)[::max(1, len(me.polygons) // 1500)]:
        loc, _, i, _ = tree.find_nearest(p.center)
        ids, loops, n, _ = tri[i]
        if n.dot(p.normal) < 0.5:
            continue
        w = geometry.barycentric_transform(loc, *[co[v] for v in ids], *[a[l].uv.to_3d() for l in loops])
        off.append((w.to_2d() - sum((b[l].uv for l in p.loop_indices), Vector((0, 0))) / p.loop_total).length)
    off.sort()
    return [round(off[int(len(off) * 0.95)], 4), round(off[-1], 4)] if off else None


levels = [level_mesh(i, a) for i, a in enumerate(AIMS)]
used = [k for k in range(len(sm.materials)) if any(p.material_index == k for p in sm.polygons)]
for ob, count in levels[:1]:
    assert all(count[k] for k in used), ('a slot ran empty', count)
box = lambda o: [round(x, 3) for x in o.dimensions]
bpy.context.view_layer.update()
report = {'model': NAME, 'fbx': FBX, 'before': tris(sm), 'lods': [sum(c) for _, c in levels], 'slots': [m.name for m in sm.materials],
          'counts': [c for _, c in levels], 'kept_lods': {k: tris(o.data) for k, o in sorted(REST, key=lambda r: r[0])}, 'uv_drift': [uv_drift(o.data) for o, _ in levels], 'colliders': [o.name for o in collider], 'size_before': box(src), 'size': [box(o) for o, _ in levels],
          'pin_drift_m': [pin_drift(o.data) for o, _ in levels] if PIN else None, 'pinned_points': len(pinned) if PIN else 0, 'seconds': round(time.time() - t0)}
bpy.data.objects.remove(src)
bpy.data.meshes.remove(sm)
for i, (o, _) in enumerate(levels):             # the source carried the same names, so Blender had added '.001'
    o.name = o.data.name = '%s_LOD%d' % (NAME, i)
    assert o.name.endswith('_LOD%d' % i), o.name
bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active = levels[0][0]
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='OFF', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
json.dump(report, open(os.path.join(OUT, NAME + '.json'), 'w'), indent=1)
print('DONE', json.dumps(report), flush=True)
