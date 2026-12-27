"""Small extra models of the river pieces: FBX with LODs."""
import bpy, os
import numpy as np
import ch_wood
OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_river_pieces', 'build')


def model(name, levels, extra=()):
    """writes <name>.fbx with its LODs and nothing else of the scene; extra = colliders already in the scene"""
    os.makedirs(OUT, exist_ok=True); used = sorted({int(m) for l in levels for m in np.unique(l[3])}); nm = lambda m: ch_wood.SLOTS[m - 4]; obs = []
    for i, (V, F, U, M, N) in enumerate([l[:5] for l in levels]):
        me = bpy.data.meshes.new('%s_LOD%d' % (name, i)); me.from_pydata(np.asarray(V).tolist(), [], np.asarray(F).tolist()); [me.materials.append(bpy.data.materials.get(nm(m)) or bpy.data.materials.new(nm(m))) for m in used]; me.polygons.foreach_set('material_index', [used.index(int(m)) for m in M]); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(U, np.float32).ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); me.update(); assert len(me.polygons) == len(F); me.normals_split_custom_set(np.asarray(N).reshape(-1, 3).tolist()); o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); obs.append(o)
    for o in bpy.context.scene.objects: o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    for o in obs: bpy.data.objects.remove(o)
    return dict(lods=[len(l[1]) for l in levels], slots=[nm(m) for m in used])
