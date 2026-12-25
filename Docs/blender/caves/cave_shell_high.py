"""High poly for a re-bake of an installed cave shell: the generator's full mesh plus the installed faces it does not have (rocks and roots added later).
  blender --factory-startup -b --python-exit-code 1 --python cave_shell_high.py -- <installed fbx> <shellgen fbx> <out fbx OUTSIDE the addon> [far 0.04]
Then cave_shell_bake.py -- <installed fbx> <out fbx> <shell_mask.json> <bake folder> <model>"""
import bpy, os, sys
import numpy as np
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]; LOW, HIGH, OUT = a[:3]; FAR = float(a[3]) if len(a) > 3 else 0.04
assert 'addons' not in os.path.abspath(OUT).lower(), 'stage outside the addon'
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=LOW); lo = next(o for o in bpy.data.objects if o.name.endswith('_LOD0')); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o is not lo]
lo.name = 'low'; bpy.ops.import_scene.fbx(filepath=HIGH); hi = next(o for o in bpy.data.objects if o.name.endswith('_LOD0'))
V = [hi.matrix_world @ v.co for v in hi.data.vertices]; t = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in hi.data.polygons]); W = [lo.matrix_world @ v.co for v in lo.data.vertices]
F = [tuple(p.vertices) for p in lo.data.polygons if t.find_nearest(sum((W[i] for i in p.vertices), W[0] * 0) / 3)[3] > FAR]
near = np.array(sorted({i for f in F for i in f})); m = {int(v): i for i, v in enumerate(near)}; inv = hi.matrix_world.inverted(); me = bpy.data.meshes.new('add'); me.from_pydata([inv @ W[i] for i in near], [], [tuple(m[i] for i in f) for f in F]); me.uv_layers.new(name=hi.data.uv_layers[0].name)
for s in hi.data.materials: me.materials.append(s)
me.shade_smooth(); ad = bpy.data.objects.new('add', me); bpy.context.scene.collection.objects.link(ad); ad.matrix_world = hi.matrix_world; n = len(hi.data.polygons); bpy.data.objects.remove(lo)
bpy.ops.object.select_all(action='DESELECT'); hi.select_set(True); ad.select_set(True); bpy.context.view_layer.objects.active = hi; bpy.ops.object.join(); print('HIGH', os.path.basename(LOW), n, '+', len(F), 'faces')
os.makedirs(os.path.dirname(OUT), exist_ok=True); bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'MESH'}, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
