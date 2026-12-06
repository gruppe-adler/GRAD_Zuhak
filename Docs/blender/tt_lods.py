"""Adds LOD1..n to finished tunnel kit FBX files (Assets/Tunnels/TT/*.fbx) that have none.
The kit pieces have one tiling UV set, a corner colour (terrain blend) and two materials, no mask atlas, so the LOD is a plain
decimation that keeps what must not move: the vertices on UV seams (the tiling would stretch), on a material border, and on the
joints (every vertex within TT_BAND of a socket's joint plane, so the joint ring stays exact).
LOD0, the collider (UTM_), the occluders (OCC_) and the sockets are written back as they were read.
  blender --factory-startup -b --python tt_lods.py -- <out folder> <model name> [<model name> ...]
Environment: TT_SRC = folder of the source FBX (default Assets/Tunnels/TT), TT_LODS = ratios of LOD0 for LOD1, LOD2, ...
(default 0.35,0.12,0.04), TT_FORCE=1 rebuilds the LODs of a model that has some already, TT_BAND (default 0.05 m), TT_FREE_FROM (default 2: from LOD2 on the UV seams may collapse).
A LOD that is not below 80 percent of the one before it is dropped (the protected vertices stop the reduction).
The addon is not touched: copy the FBX from the out folder yourself (metas stay)."""
import math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, '..', '..'))
SRC = os.environ.get('TT_SRC', os.path.join(ADDON, 'Assets', 'Tunnels', 'TT'))
RATIOS = [float(x) for x in os.environ.get('TT_LODS', '0.35,0.12,0.04').split(',')]
BAND = float(os.environ.get('TT_BAND', '0.05'))
FREE_FROM = int(os.environ.get('TT_FREE_FROM', '2'))       # from this LOD on the UV seams may collapse (far away, the tiling smear is not seen)
out_dir, *names = sys.argv[sys.argv.index('--') + 1:]
os.makedirs(out_dir, exist_ok=True)


def joint_planes(empties):
    """(point, horizontal outward axis) of every numbered socket: its local Z axis is the way out of the piece."""
    res = []
    for e in empties:
        if not e.name.split('.')[0].isdigit():
            continue
        m = e.matrix_world
        d = m.to_3x3() @ Vector((0, 0, 1))
        d.z = 0.0
        res.append((m.translation.copy(), d.normalized()))
    return res


def make_lod(lod, planes, level, ratio, n0, name):
    me = lod.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv[me.uv_layers[0].name]
    prot = set()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            prot.update(v.index for v in e.verts)
            continue
        f0, f1 = e.link_faces
        if f0.material_index != f1.material_index:
            prot.update(v.index for v in e.verts)
            continue
        if level >= FREE_FROM:
            continue
        for v in e.verts:
            u0 = [l[uvl].uv for l in f0.loops if l.vert is v][0]
            u1 = [l[uvl].uv for l in f1.loops if l.vert is v][0]
            if (u0 - u1).length > 1e-6:
                prot.update(vv.index for vv in e.verts)
                break
    wm = lod.matrix_world
    for v in bm.verts:
        p = wm @ v.co
        for pt, ax in planes:
            if abs((p - pt).dot(ax)) < BAND and (p - pt).length < 6.0:
                prot.add(v.index)
                break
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
    d.ratio = min(1.0, max(0.01, ratio))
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
    smooth = sum(1 for p in me.polygons if p.use_smooth) > 0.5 * len(me.polygons)
    for p_ in ob.data.polygons:
        p_.use_smooth = smooth
    print('LOD%d: %d triangles (%.0f percent), %d of %d vertices protected' % (level, len(ob.data.polygons), 100.0 * len(ob.data.polygons) / n0, len(prot), len(me.vertices)))
    return ob


def deviation(lod, ob):
    """Distance of the LOD's vertices to the LOD0 surface (metres): mean and maximum."""
    bm0 = bmesh.new()
    bm0.from_mesh(lod.data)
    tree = BVHTree.FromBMesh(bm0)
    ds = np.array([tree.find_nearest(v.co)[3] for v in ob.data.vertices])
    bm0.free()
    return float(ds.mean()), float(ds.max())


def stretch(lod, ob):
    """Share of the LOD's area whose UV area per m2 is more than 2x off the LOD0 median (texture stretch or squeeze)."""
    def ratios(o):
        me = o.data
        uv = me.uv_layers[0].data
        r, a = [], []
        for p in me.polygons:
            q = [uv[i].uv for i in p.loop_indices]
            ua = 0.5 * abs((q[1].x - q[0].x) * (q[2].y - q[0].y) - (q[2].x - q[0].x) * (q[1].y - q[0].y))
            if p.area > 1e-9:
                r.append(ua / p.area)
                a.append(p.area)
        return np.array(r), np.array(a)
    r0, a0 = ratios(lod)
    med = np.median(r0)
    r1, a1 = ratios(ob)
    bad = (r1 > 2 * med) | (r1 < 0.5 * med)
    return 100.0 * a1[bad].sum() / a1.sum(), 100.0 * a0[(r0 > 2 * med) | (r0 < 0.5 * med)].sum() / a0.sum()


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + '.fbx'))
    objs = list(bpy.data.objects)
    lod = next(o for o in objs if o.type == 'MESH' and o.name == name + '_LOD0')
    have = [o for o in objs if o.type == 'MESH' and '_LOD' in o.name and not o.name.endswith('_LOD0')]
    if have and not os.environ.get('TT_FORCE'):
        print('SKIP', name, 'has', len(have) + 1, 'LODs already')
        return False
    for o in have:
        bpy.data.objects.remove(o)
    empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
    keep = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(name + '_LOD')]
    planes = joint_planes(empties)
    n0 = len(lod.data.polygons)
    assert all(len(p.vertices) == 3 for p in lod.data.polygons), 'triangles only'
    made, prev = [], n0
    for level, ratio in enumerate(RATIOS, 1):
        ob = make_lod(lod, planes, level, ratio, n0, name)
        if len(ob.data.polygons) > 0.8 * prev:
            print('LOD%d dropped: %d triangles against %d of the one before' % (level, len(ob.data.polygons), prev))
            bpy.data.objects.remove(ob)
            break
        prev = len(ob.data.polygons)
        mean, worst = deviation(lod, ob)
        st, st0 = stretch(lod, ob)
        print('LOD%d surface deviation: mean %.1f mm, max %.0f mm; area with UV stretch over 2x: %.1f percent (LOD0 %.1f)' % (level, mean * 1000, worst * 1000, st, st0))
        made.append(ob)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in [lod] + keep + made + empties:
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
