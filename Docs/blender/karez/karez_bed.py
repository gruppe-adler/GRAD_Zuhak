"""The visible sand of the cave mouth as its own small model K_Outlet_Bed (user 2026-12-23: blend it like the cliff tops).

blender(4.5) -b --factory-startup --python-exit-code 1 -P karez_bed.py -- <out dir> <K_Outlet.fbx> <Cliff_Karez.fbx> <Karez.json>

Own model because the blend needs vertex colours and the river water in K_Outlet.fbx most likely loses its flow with them. It lies LIFT
over K_Outlet's own streambed (which stays for the collision). Vertex colour R: 1 = the cliff's rock at the foot of the walls and where
the sand meets the gallery's floor, 0 = the painted ground. No collider."""
import bpy, bmesh, json, math, os, sys
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import types  # noqa: E402
K = types.ModuleType('karez_build')
K.KZ_NORUN = True                      # a plain import would start the whole kit's build
K.__file__ = os.path.join(HERE, 'karez_build.py')
exec(compile(open(K.__file__, encoding='utf-8').read(), K.__file__, 'exec'), K.__dict__)

LIFT, FADE = 0.008, 0.5
out = sys.argv[sys.argv.index('--') + 1]
outlet_p, cliff_p, info_p = sys.argv[sys.argv.index('--') + 2:][:3]
info = json.load(open(info_p))
R2C = Matrix.Translation(Vector(info['room_t'])) @ Matrix.Rotation(math.radians(info['room_yaw_deg']), 4, 'Z')


def walls(path, to_piece, slots=None):
    """BVH of the model's walls round the mouth (no floors), in the piece's frame"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    o = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0'))
    M = to_piece @ o.matrix_world
    co = [M @ v.co for v in o.data.vertices]
    tris = []
    for p in o.data.polygons:
        if slots and o.data.materials[p.material_index].name.split('.')[0] not in slots:
            continue
        a, b, c = (co[i] for i in p.vertices)
        if max(abs(a.x), abs(a.z)) > 3.5 or not -7 < a.y < 2.5:
            continue
        n = (b - a).cross(c - a)
        if n.length > 0 and n.normalized().z < 0.6:
            tris.append(tuple(p.vertices))
    print('BED walls', os.path.basename(path), len(tris))
    return BVHTree.FromPolygons(co, tris)


TREES = [walls(outlet_p, Matrix(), ('TT_Earth', 'TT_KarezBed')), walls(cliff_p, R2C.inverted())]


def foot_distance(co):
    """Along the floor from the visible foot of the wall: outward ray from the middle of the floor, a hand above the sand"""
    s = -1 if co.x < 0 else 1
    best = 9.0
    for h in (0.02, 0.07):
        o = Vector((0, co.y, K.outlet_z(co.y) + h))
        for tree in TREES:
            hit = tree.ray_cast(o, Vector((s, 0, 0)), 4.0)
            if hit[0]:
                best = min(best, abs(hit[0].x))
    return best - abs(co.x)


def weight(co):
    n = noise.noise(co * 3.1) * 0.55 + noise.noise(co * 8.0) * 0.25
    foot = 1 - K.smooth(K.clamp01((foot_distance(co) - 0.06) / (FADE * (1 + n))))
    foot *= K.smooth(K.clamp01((co.y + 4.4) / 1.4))                        # out in the open: all painted ground
    back = K.smooth(K.clamp01((co.y + 0.35 + 0.3 * n) / 0.55))             # to the gallery's floor
    return max(foot, back)


bpy.ops.wm.read_factory_settings(use_empty=True)
bm = K.streambed(None)
bm.verts.ensure_lookup_table()
s01 = lambda v: K.smooth(K.clamp01(v))
for i, v in enumerate(bm.verts):               # flat up to the wall where the gallery begins (the strip dipped too early: slivers of its floor)
    at = abs(2 * (i % 35) / 34 - 1)
    v.co.z += 0.22 * (s01((at - 0.80) / 0.20) - s01((at - 0.94) / 0.06)) * s01((v.co.y + 2.4) / 0.9)
col = bm.loops.layers.float_color.new('Col')
for f in bm.faces:
    for l in f.loops:
        w = weight(l.vert.co)
        l[col] = (w, w, w, 1.0)
for v in bm.verts:
    v.co.z += LIFT
me = bpy.data.meshes.new('K_Outlet_Bed_LOD0')
bm.to_mesh(me)
me.materials.append(bpy.data.materials.new('TT_OutletSand'))
o = bpy.data.objects.new('K_Outlet_Bed_LOD0', me)
bpy.context.scene.collection.objects.link(o)
o.select_set(True)
v = [c.color[0] for c in me.color_attributes[0].data]
print('BED faces', len(me.polygons), 'weight mean %.2f min %.2f max %.2f' % (sum(v) / len(v), min(v), max(v)), 'up', all(p.normal.z > 0 for p in me.polygons))
bpy.ops.export_scene.fbx(filepath=os.path.join(out, 'K_Outlet_Bed.fbx'), use_selection=True, object_types={'MESH'}, use_mesh_modifiers=True,
                         mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO', colors_type='LINEAR')
