"""Cable hook in two parts (2026-12-21, replaces the one-piece TT_Cave_Wire_Hook): GZ_CaveWire places at every hook point
  TT_Cave_Wire_Ring      an upright ring around the cable point; the cable runs through it along the model's forward axis,
  TT_Cave_Wire_Pin_<cm>  a shaft from the ring outwards along the model's up axis with a plate at <cm> from the cable point;
                         the generator turns that axis to the nearest rock and picks the length.
Blender +Z = Enfusion up, Blender +Y = Enfusion forward.

  blender --factory-startup -b --python-exit-code 1 --python cave_wirering_build.py -- <out folder>
Output: the FBX files (one object <name>_LOD0, slot TT_Earth) and wirering_build.json."""
import json, math, os, sys
import bpy, bmesh

OUT = sys.argv[sys.argv.index('--') + 1]
R_RING, r_RING = 0.030, 0.007
R_SHAFT, R_PLATE, T_PLATE = 0.011, 0.040, 0.014
PINS = (10, 18, 30, 45, 65)
UV_SCALE = 1.0 / 2.2 / 16.0


def cyl(bm, r, z0, z1, n):
    a = [bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z0)) for i in range(n)]
    b = [bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z1)) for i in range(n)]
    c0, c1 = bm.verts.new((0, 0, z0)), bm.verts.new((0, 0, z1))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new((c0, a[j], a[i]))
        bm.faces.new((c1, b[i], b[j]))


def ring(bm):
    """torus standing upright: its axis is Blender +Y"""
    g = []
    for i in range(20):
        t = 2 * math.pi * i / 20
        g.append([bm.verts.new(((R_RING + r_RING * math.cos(2 * math.pi * j / 8)) * math.cos(t),
                                r_RING * math.sin(2 * math.pi * j / 8),
                                (R_RING + r_RING * math.cos(2 * math.pi * j / 8)) * math.sin(t))) for j in range(8)])
    for i in range(20):
        for j in range(8):
            bm.faces.new((g[i][j], g[(i + 1) % 20][j], g[(i + 1) % 20][(j + 1) % 8], g[i][(j + 1) % 8]))


def make(name, build):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name + '_LOD0')
    ob = bpy.data.objects.new(name + '_LOD0', me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    build(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    uv1, uv2 = me.uv_layers.new(name='UVMap'), me.uv_layers.new(name='UVMap.001')
    uv1, uv2 = me.uv_layers[0], me.uv_layers[1]
    for p in me.polygons:
        n = p.normal
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            if abs(n.z) >= max(abs(n.x), abs(n.y)):
                u, v = c.x, c.y
            elif abs(n.y) >= abs(n.x):
                u, v = c.x, c.z
            else:
                u, v = c.y, c.z
            uv1.data[li].uv = (u * UV_SCALE, v * UV_SCALE)
            uv2.data[li].uv = (0.5, 0.5)
    me.materials.append(bpy.data.materials.new('TT_Earth'))
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + '.fbx'), use_selection=True, object_types={'MESH'},
                             use_mesh_modifiers=True, mesh_smooth_type='EDGE', add_leaf_bones=False, bake_anim=False, path_mode='AUTO')
    print('RING %s %d tris' % (name, len(me.polygons)))
    return len(me.polygons)


os.makedirs(OUT, exist_ok=True)
rep = {'TT_Cave_Wire_Ring': make('TT_Cave_Wire_Ring', ring)}
for cm in PINS:
    top = cm / 100.0

    def pin(bm, top=top):
        cyl(bm, R_SHAFT, R_RING, top, 10)
        cyl(bm, R_PLATE, top - T_PLATE / 2, top + T_PLATE / 2, 12)

    rep['TT_Cave_Wire_Pin_%d' % cm] = make('TT_Cave_Wire_Pin_%d' % cm, pin)
json.dump(rep, open(os.path.join(OUT, 'wirering_build.json'), 'w'), indent=1)
