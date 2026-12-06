"""Adds LOD1..n to finished cave / room FBX files that have none (or fewer than wanted), with the cave exporter's own
seam-protected decimation (newrooms/NR_export.py: lod_mesh): no triangle spans two mask islands, the vertices on UV seams and open
borders never collapse, tiny formation bodies drop out of the far LODs, UV triangles that fold are repaired.
LOD0, the collider and the memory points are written back as they were read.
  blender --factory-startup -b --python cave_lods.py -- <out folder> <model name> [<model name> ...]
Environment: CAVE_LODS = ratios of LOD0 for LOD1, LOD2, ... (default 0.30,0.10,0.035), CAVE_MASK_RES (default 4096),
CAVE_FORCE=1 rebuilds the LODs of a model that has some already (the old ones are dropped).
The addon is not touched: copy the FBX from the out folder yourself (metas stay)."""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
SRC = os.path.join(ADDON, 'Assets', 'Tunnels', 'Cave')
RES = int(os.environ.get('CAVE_MASK_RES', '4096'))
RATIOS = [float(x) for x in os.environ.get('CAVE_LODS', '0.30,0.10,0.035').split(',')]
out_dir, *names = sys.argv[sys.argv.index('--') + 1:]
os.makedirs(out_dir, exist_ok=True)

# the exporter's helpers, taken from its source so the two cannot drift apart
text = open(os.path.join(HERE, 'newrooms', 'NR_export.py'), encoding='utf-8').read()
cut = lambda a, b: text[text.index(a):text.index(b)]
helpers = cut('def uv_raster_overlap', 'def repair_uv2')
lod_src = cut('def lod_mesh', 'if n0 > int(os.environ.get(\'CAVE_LOD_MIN\'')
G = {'bpy': bpy, 'bmesh': bmesh, 'np': np, 'Vector': Vector, 'math': math, 'os': os, 'RES': RES, '_math2': math}
exec(helpers, G)


def island_ids(bm0, uv0):
    """Mask island of every LOD0 face: faces joined through edges whose mask UV agree at both ends."""
    par = list(range(len(bm0.faces)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for e in bm0.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces
        same = True
        for v in e.verts:
            u0 = [l[uv0].uv for l in f0.loops if l.vert is v][0]
            u1 = [l[uv0].uv for l in f1.loops if l.vert is v][0]
            if (u0 - u1).length > 1e-6:
                same = False
                break
        if same:
            par[find(f0.index)] = find(f1.index)
    return [find(f.index) for f in bm0.faces]


def hit_uv(F, loc, uv0):
    """Mask UV of the point loc on LOD0 face F (a zero-area face has no barycentric map: its first corner's UV then)."""
    from mathutils import geometry as geo
    va, vb, vc = [q.vert.co for q in F.loops]
    ua, ub, uc = [Vector((q[uv0].uv.x, q[uv0].uv.y, 0.0)) for q in F.loops]
    r = geo.barycentric_transform(loc, va, vb, vc, ua, ub, uc)
    if not all(math.isfinite(x) for x in r):
        return ua.copy()
    return r


def lod_free(level, ratio):
    """A LOD that is decimated freely across the mask's UV seams (the mask atlas is made of 20000 tiny islands, so protecting
    them freezes more than half of the vertices). Protected stay: open borders, the first UV set's seams (the tiling layers),
    material borders and formation slots. The mask UV of every LOD corner is then read back from the LOD0 surface under it;
    where the three corners of a triangle land in different mask islands the triangle samples one point (a tiny UV triangle on
    the LOD0 hit of its centre) instead of smearing over the atlas."""
    from mathutils import geometry as geo
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(me)
    uvm = bm.loops.layers.uv['UVMask']
    uv1 = bm.loops.layers.uv[me.uv_layers[0].name]
    # tiny separate bodies (kept formations) drop out of the far LODs
    seen, drop = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        comp, stack = [], [f0]
        seen.add(f0)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        if len(comp) > 3000:
            continue
        vs = [v.co for g in comp for v in g.verts]
        ext = max(max(c[k] for c in vs) - min(c[k] for c in vs) for k in range(3))
        if (level >= 2) or (ext < 0.6 and all(g.calc_area() < 0.003 for g in comp)):
            drop.extend(comp)
    bmesh.ops.delete(bm, geom=drop, context='FACES')
    bm.verts.ensure_lookup_table()
    prot = set()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            prot.update(v.index for v in e.verts)
            continue
        f0, f1 = e.link_faces
        if f0.material_index != f1.material_index:
            prot.update(v.index for v in e.verts)
            continue
        for v in e.verts:
            u0 = [l[uv1].uv for l in f0.loops if l.vert is v][0]
            u1 = [l[uv1].uv for l in f1.loops if l.vert is v][0]
            if (u0 - u1).length > 1e-6:
                prot.update(vv.index for vv in e.verts)
                break
    for f in bm.faces:
        if f.material_index == MAT_FORM:
            prot.update(v.index for v in f.verts)
    tri_now = len(bm.faces)
    name_ = '%s_LOD%d' % (name, level)
    me_l = bpy.data.meshes.new(name_)
    bm.to_mesh(me_l)
    bm.free()
    ob = bpy.data.objects.new(name_, me_l)
    bpy.context.scene.collection.objects.link(ob)
    ob.matrix_world = lod.matrix_world
    for mt in me.materials:
        me_l.materials.append(mt)
    vg = ob.vertex_groups.new(name='prot')
    vg.add(list(range(len(me_l.vertices))), 1.0, 'REPLACE')
    vg.add(sorted(prot), 0.0, 'REPLACE')
    d = ob.modifiers.new('dec', 'DECIMATE')
    d.ratio = min(1.0, max(0.01, ratio * n0 / max(tri_now, 1)))
    d.use_collapse_triangulate = True
    d.vertex_group = 'prot'
    d.vertex_group_factor = 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    me_d = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me_d
    bpy.data.meshes.remove(old)
    ob.data.name = ob.name
    for p_ in ob.data.polygons:
        p_.use_smooth = True
    # mask UV from the LOD0 surface
    bm0 = bmesh.new()
    bm0.from_mesh(me)
    bm0.faces.ensure_lookup_table()
    uv0 = bm0.loops.layers.uv['UVMask']
    isl = island_ids(bm0, uv0)
    tree = BVHTree.FromBMesh(bm0)
    bml = bmesh.new()
    bml.from_mesh(ob.data)
    uvl = bml.loops.layers.uv['UVMask']
    half = 0.5 / RES
    flat = 0
    for f in bml.faces:
        hits = []
        for l in f.loops:
            loc, nor, idx, dist = tree.find_nearest(l.vert.co)
            F = bm0.faces[idx]
            hits.append((idx, hit_uv(F, loc, uv0)))
        if len({isl[h[0]] for h in hits}) == 1:
            for l, h in zip(f.loops, hits):
                l[uvl].uv = (min(max(h[1].x, 0.0), 1.0), min(max(h[1].y, 0.0), 1.0))
        else:
            flat += 1
            loc, nor, idx, dist = tree.find_nearest(f.calc_center_median())
            F = bm0.faces[idx]
            c = hit_uv(F, loc, uv0)
            for l, (dx, dy) in zip(f.loops, ((-half, -half), (half, -half), (0.0, half))):
                l[uvl].uv = (min(max(c.x + dx, 0.0), 1.0), min(max(c.y + dy, 0.0), 1.0))
    bml.to_mesh(ob.data)
    nf = len(bml.faces)
    bml.free()
    bm0.free()
    print('LOD%d: %d triangles (%.0f percent), %d of %d vertices protected, %d triangles (%.0f percent) sample one mask point' % (
        level, nf, 100.0 * nf / n0, len(prot), len(me_l.vertices) if False else len(prot), flat, 100.0 * flat / max(nf, 1)))
    return ob


MODE = os.environ.get('CAVE_MODE', 'free')


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + '.fbx'))
    objs = list(bpy.data.objects)
    lod = next(o for o in objs if o.type == 'MESH' and o.name == name + '_LOD0')
    have = [o for o in objs if o.type == 'MESH' and '_LOD' in o.name and not o.name.endswith('_LOD0') and 'Water' not in o.name]
    if have and not os.environ.get('CAVE_FORCE'):
        print('SKIP', name, 'has', len(have) + 1, 'LODs already')
        return False
    for o in have:
        bpy.data.objects.remove(o)
    utm = bpy.data.objects.get('UTM_' + name)
    empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
    me = lod.data
    n0 = len(me.polygons)
    assert all(len(p.vertices) == 3 for p in me.polygons), 'triangles only'
    assert 'UVMask' in me.uv_layers, 'no UVMask'
    forms = [s.material.name for s in lod.material_slots if s.material]
    G.update(me=me, name=name, lod=lod, n0=n0, MAT_FORM=forms.index('TT_CalciteGlow') if 'TT_CalciteGlow' in forms else 2)
    globals().update(me=me, name=name, lod=lod, n0=n0, MAT_FORM=G['MAT_FORM'])
    exec(lod_src, G)
    made = []
    prev = n0
    for level, ratio in enumerate(RATIOS, 1):
        ob = lod_free(level, ratio) if MODE == 'free' else G['lod_mesh'](level, ratio)
        if len(ob.data.polygons) > 0.9 * prev:            # protected vertices stop the reduction: a LOD like the one before is no LOD
            print('LOD%d dropped: %d triangles against %d of the one before' % (level, len(ob.data.polygons), prev))
            bpy.data.objects.remove(ob)
            break
        prev = len(ob.data.polygons)
        made.append(ob)
    # shading of the new LODs: smooth except across sharp turns, as the exporter does
    bm = bmesh.new()
    for ob in made:
        bm.clear()
        bm.from_mesh(ob.data)
        for e in bm.edges:
            e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(50))
        bm.to_mesh(ob.data)
    bm.free()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in [lod, utm] + made + empties:
        if o:
            o.hide_set(False)
            o.select_set(True)
    bpy.context.view_layer.objects.active = lod
    bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                             use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    print('DONE', name, 'LOD0', n0, 'LODs', [len(o.data.polygons) for o in made], flush=True)
    return True


for n in names:
    try:
        build(n)
    except Exception as e:                      # one broken model must not stop the batch
        import traceback
        traceback.print_exc()
        print('FAILED', n, e, flush=True)
