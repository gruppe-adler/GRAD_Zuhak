"""cave_rebake_prep.py - reduces an INSTALLED cave piece (link) to the zone densities, so shape, sockets and collider stay exactly as they are.
  blender --factory-startup -b --python-exit-code 1 --python cave_rebake_prep.py -- <installed fbx> <out folder OUTSIDE the addon>
Writes <model>_high.fbx (the installed LOD0, the bake's high poly) and <model>.fbx (reduced LOD0, LOD1 35 %, LOD2 12 %, the installed UTM_ collider and empties)
for cave_shell_bake.py. The outer skin counts as seen within 2 m of a socket plane, where the neighbouring cave looks at it."""
import os, sys
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cave_zone_reduce as zr

SRC, OUT = sys.argv[sys.argv.index('--') + 1:][:2]
os.makedirs(OUT, exist_ok=True)
name = os.path.splitext(os.path.basename(SRC))[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
bpy.context.view_layer.update()
objs = {o.name: o for o in bpy.data.objects}
lp = objs[name + '_LOD0']
for o in bpy.data.objects:
    if o.type == 'MESH':
        assert max(abs(a - b) for ra, rb in zip(o.matrix_world, Matrix.Identity(4)) for a, b in zip(ra, rb)) < 1e-4, 'object transform is not identity: ' + o.name
socks = []
for o in bpy.data.objects:
    if o.type == 'EMPTY' and o.name.startswith('socket_'):
        into = (o.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
        socks.append((o.matrix_world.translation - Vector((0, 0, 1)), into))
assert socks, 'no socket empties'


def visible_outer(c):
    return any((c - p).dot(i) < 2.0 for p, i in socks)


def export(path, objects):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                             mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')


export(os.path.join(OUT, name + '_high.fbx'), [lp])
print('PREP installed %s: %d tris, sockets %s' % (name, len(lp.data.polygons), [tuple(round(x, 2) for x in p) for p, _ in socks]))
low = zr.reduce_by_zone(lp, name + '_new', visible_outer, lambda m: print('PREP', m))
print('PREP zones', zr.stats(low.data, visible_outer))


def decimate(src, ratio, nm):
    o2 = src.copy()
    o2.data = src.data.copy()
    o2.name = nm
    bpy.context.scene.collection.objects.link(o2)
    d = o2.modifiers.new('dec', 'DECIMATE')
    d.decimate_type, d.ratio, d.use_collapse_triangulate = 'COLLAPSE', ratio, True
    d.delimit = {'MATERIAL'}
    for o in bpy.context.view_layer.objects:
        o.select_set(o is o2)
    bpy.context.view_layer.objects.active = o2
    bpy.ops.object.modifier_apply(modifier=d.name)
    return o2


for nm in (name + '_LOD0', name + '_LOD1', name + '_LOD2'):
    bpy.data.objects.remove(objs[nm])
bpy.context.view_layer.update()
low.name = name + '_LOD0'
low.data.name = name + '_LOD0'
lod1 = decimate(low, 0.35, name + '_LOD1')
lod2 = decimate(low, 0.12, name + '_LOD2')
utm = objs['UTM_' + name]
export(os.path.join(OUT, name + '.fbx'), [low, lod1, lod2, utm] + [o for o in bpy.data.objects if o.type == 'EMPTY'])
print('PREP done', name, len(low.data.polygons), len(lod1.data.polygons), len(lod2.data.polygons))
