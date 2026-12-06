"""Exports the support kit's FBX into staging/ (outside Assets; ts_install.py copies them in).
  blender --factory-startup -b --python Docs/blender/tunnel_support/ts_build.py
Also writes staging/manifest.json: per model its material slots (FBX order) and colliders with their surface kind.
The wall detail is fitted to the INSTALLED tunnel pieces (their FBX is only read)."""
import bpy, os, json, math, importlib.util
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, 'ts_scene.py'), encoding='utf-8').read())
STAGE = os.path.join(HERE, 'staging')
os.makedirs(STAGE, exist_ok=True)
MASKS = os.path.join(STAGE, 'masks')
LOD_RES = (1.0, 0.45, 0.18)
LODDED = ('TT_Sup_Frame_A', 'TT_Sup_Frame_B', 'TT_Sup_Frame_C', 'TT_Sup_Collapse_Crouch', 'TT_Sup_Collapse_Prone', 'TT_Sup_Collapse_Blocked')


def piece_bvh(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(ADDON, 'Assets', 'Tunnels', 'TT', name + '.fbx'))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    lod = next(o for o in new if o.type == 'MESH' and o.name.startswith(name) and 'LOD0' in o.name)
    verts = [lod.matrix_world @ v.co for v in lod.data.vertices]
    faces = [list(p.vertices) for p in lod.data.polygons]
    tree = BVHTree.FromPolygons(verts, faces)
    for o in new:
        bpy.data.objects.remove(o)
    return tree


def export(name, make, manifest):
    """make(res) -> model; a model that takes no res is exported as LOD0 only"""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    coll = bpy.context.scene.collection
    levels = [make(res) for res in LOD_RES] if name in LODDED else [make(1.0)]
    m0, layout, objs, tris = levels[0], None, [], []
    for i, m in enumerate(levels):
        if m.strips:                        # wood: lay out the atlas, bake LOD0's mask, lower levels reuse the layout
            layout = lib.prepare(m, MASKS, layout)
        ob = lib.to_object(m, '%s_LOD%d' % (name, i), coll)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
        bm.to_mesh(ob.data)
        bm.free()
        objs.append(ob)
        tris.append(len(ob.data.polygons))
        for slot, mat in enumerate(ob.data.materials):           # the engine's per-section count wraps at 65k
            n = sum(1 for p in ob.data.polygons if p.material_index == slot)
            assert n < 65000, (name, i, mat.name, n)
    cols = lib.collider_objects(m0, name, coll)
    bpy.ops.object.select_all(action='SELECT')
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=os.path.join(STAGE, name + '.fbx'), use_selection=True, object_types={'MESH', 'EMPTY'},
                             use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    mats = []
    for ob in objs:
        mats += [s.name for s in ob.data.materials if s.name not in mats]
    manifest[name] = {'materials': mats, 'colliders': [[o.name, kind] for o, kind in cols], 'tris': tris[0], 'lods': tris,
                      'mask': m0.key if m0.strips else None, 'atlas': m0.atlas if m0.strips else 0}
    print('EXPORT', name, tris, 'tris', len(cols), 'colliders', mats, flush=True)


import bmesh
kit = load_kit()
s4 = kit['path_straight'](4.0)
t90 = kit['path_arc'](kit['TURN_RADIUS'], steps=24)
manifest = {}
wall4, wall90 = piece_bvh('TT_Straight_4'), piece_bvh('TT_Turn90')
once = lambda m: (lambda res: m)
models = {
    'TT_Sup_Frame_A': lambda res: lib.frame_model('A', res),
    'TT_Sup_Frame_B': lambda res: lib.frame_model('B', res),
    'TT_Sup_Frame_C': lambda res: lib.frame_model('C', res),
    'TT_Sup_Collapse_Crouch': lambda res: lib.collapse_model('Crouch', res),
    'TT_Sup_Collapse_Prone': lambda res: lib.collapse_model('Prone', res),
    'TT_Sup_Collapse_Blocked': lambda res: lib.collapse_model('Blocked', res),
    'TT_Sup_Lamp': once(lib.lamp_model()),
    'TT_Sup_Lamp_Dst': once(lib.lamp_model(broken=True)),
    'TT_Sup_Wire_Straight_4': once(lib.wire_model(s4, pins=lib.STATIONS)),
    'TT_Sup_Wire_Turn90': once(lib.wire_model(t90, sags=0.05, clip_every=1.4, bvh=wall90)),
    'TT_Sup_Detail_Straight_4': once(lib.detail_model(wall4, s4, seed=3, n_wall=170, n_floor=260)),
    'TT_Sup_Detail_Turn90': once(lib.detail_model(wall90, t90, seed=11, n_wall=120, n_floor=190)),
}
for name, make in models.items():
    export(name, make, manifest)
json.dump(manifest, open(os.path.join(STAGE, 'manifest.json'), 'w'), indent=1)
json.dump(lib.LAYERS, open(os.path.join(STAGE, 'layers.json'), 'w'), indent=1)
