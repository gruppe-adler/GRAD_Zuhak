"""Make the terrain slot of a cliff fade fully into the rock before it reaches the wall.

blender -b --factory-startup -P fix_terrain_fade.py -- <in.fbx> <out.fbx> [width_m]

Only vertex colours of the <material>_terrain faces change (every LOD): 1 = the emat's own rock
texture, 0 = terrain. Along the border with the rock slot the value becomes exactly 1 and falls off
over `width_m` (default 1.5), with a little noise so the transition is not a copy of the triangle
edge. Values are never lowered. Rock faces, geometry and UVs stay as they are.
"""
import bpy, sys, heapq
from mathutils import noise

args = sys.argv[sys.argv.index('--') + 1:]
src, dst = args[:2]
WIDTH = float(args[2]) if len(args) > 2 else 1.5

bpy.ops.wm.read_factory_settings(use_empty=True)
# LINEAR: the default would run the stored blend weights through an sRGB conversion
bpy.ops.import_scene.fbx(filepath=src, colors_type='LINEAR')

for obj in sorted((o for o in bpy.data.objects if o.type == 'MESH' and '_LOD' in o.name), key=lambda o: o.name):
    me, M = obj.data, obj.matrix_world
    col = me.color_attributes[0]
    pos = [M @ v.co for v in me.vertices]
    key = [tuple(round(c, 3) for c in p) for p in pos]        # weld split vertices
    at = {k: p for k, p in zip(key, pos)}
    edges, top_keys, rock_keys, corners = {}, set(), set(), []
    for poly in me.polygons:
        top = me.materials[poly.material_index].name.endswith('_terrain')
        ks = [key[v] for v in poly.vertices]
        (top_keys if top else rock_keys).update(ks)
        if top:
            for i, k in enumerate(ks):
                other = ks[(i + 1) % len(ks)]
                edges.setdefault(k, set()).add(other)
                edges.setdefault(other, set()).add(k)
            for loop in poly.loop_indices:
                v = me.loops[loop].vertex_index
                corners.append((loop if col.domain == 'CORNER' else v, key[v]))
    border = top_keys & rock_keys
    dist = {k: 0.0 for k in border}
    queue = [(0.0, k) for k in border]
    heapq.heapify(queue)
    while queue:
        d, k = heapq.heappop(queue)
        if d > dist[k] or d > WIDTH * 2:
            continue
        for other in edges.get(k, ()):
            nd = d + (at[k] - at[other]).length
            if nd < dist.get(other, 1e9):
                dist[other] = nd
                heapq.heappush(queue, (nd, other))

    def stats():
        values = {}
        for index, k in corners:
            if k in border:
                values[k] = col.data[index].color[0]
        return sum(values.values()) / len(values), sum(v >= 0.98 for v in values.values()) / len(values)

    def mean_top():
        return sum(col.data[i].color[0] for i, k in corners) / len(corners)

    before, mean_before = stats(), mean_top()
    new = {}
    for index, k in corners:
        d = dist.get(k)
        if d is None:
            continue
        t = min(1.0, d * (1.0 + 0.45 * noise.noise(at[k] / 1.2)) / WIDTH)
        weight = 1.0 - t * t * (3.0 - 2.0 * t)
        if weight > col.data[index].color[0]:
            new[index] = weight
    for index, weight in new.items():
        col.data[index].color = (weight, weight, weight, weight)
    me.update()
    print('FADE %s  border mean %.2f -> %.2f, at full rock %.0f%% -> %.0f%%, top mean %.2f -> %.2f' % (
        obj.name, before[0], stats()[0], before[1] * 100, stats()[1] * 100, mean_before, mean_top()))

bpy.ops.export_scene.fbx(filepath=dst, use_selection=False, object_types={'MESH'}, apply_unit_scale=True,
                         apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z', axis_up='Y',
                         use_mesh_modifiers=False, mesh_smooth_type='FACE', add_leaf_bones=False,
                         bake_anim=False, path_mode='AUTO', use_custom_props=True, colors_type='LINEAR')
print('FADE exported', dst)
