"""Round water surface of the wells, 1 m across: the cave's water plane (two sheets, water and its colour) with every quad turned into a disc.
  blender --factory-startup -b --python-exit-code 1 --python we_water.py"""
import bpy, math, os
HERE = os.path.dirname(os.path.abspath(__file__)); ADDON = os.path.abspath(os.path.join(HERE, '..', '..', '..')); OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Shashpul_wells', 'build', 'Bamiyan_Well_Water.fbx'); N = 28
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(ADDON, 'Assets/Tunnels/Cave/TT_Cave_WaterPlane.fbx'))
for o in list(bpy.data.objects):
    o.data.transform(o.matrix_world); o.matrix_world.identity(); me = o.data; V, F, M, L = [], [], [], {}; uvs = [u.name for u in me.uv_layers]; z_ = {}
    for p in me.polygons: z_.setdefault((round(me.vertices[p.vertices[0]].co.z, 4), p.material_index, p.normal.z > 0), p)
    for (z, m, up), p in z_.items():
        b = len(V); V += [(0, 0, z)] + [(0.5 * math.cos(6.283185 * k / N), 0.5 * math.sin(6.283185 * k / N), z) for k in range(N)]
        for k in range(N): t = (b, b + 1 + k, b + 1 + (k + 1) % N); F.append(t if up else t[::-1]); M.append(m)
    print('SHEETS', [(k, me.materials[k[1]].name) for k in z_], 'uv', uvs, 'colours', [a.name for a in me.color_attributes]); n = bpy.data.meshes.new(o.name.replace('TT_Cave_WaterPlane', 'Bamiyan_Well_Water')); n.from_pydata(V, [], F); [n.materials.append(x) for x in me.materials]; n.polygons.foreach_set('material_index', M)
    for u in uvs:
        d = n.uv_layers.new(name=u).data
        for l in n.loops: c = n.vertices[l.vertex_index].co; d[l.index].uv = (c.x + 0.5, c.y + 0.5)
    q = bpy.data.objects.new(n.name, n); bpy.context.scene.collection.objects.link(q); bpy.data.objects.remove(o)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False)
