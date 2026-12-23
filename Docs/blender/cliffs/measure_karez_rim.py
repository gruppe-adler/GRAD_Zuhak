"""The rock surface in the neck of Cliff_Karez's cave mouth, in K_Outlet's frame, for build_k_outlet (the gallery's front follows it).
Rerun after the cliff is changed.

  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/measure_karez_rim.py -- <Cliff_Karez.fbx> <Karez.json> <out: Docs/blender/karez/outlet_rim.json>
"""
import bpy, json, math, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
fbx, info, out = sys.argv[sys.argv.index('--') + 1:][:3]
info = json.load(open(info))
bpy.ops.import_scene.fbx(filepath=fbx)
inv = (Matrix.Translation(Vector(info['room_t'])) @ Matrix.Rotation(math.radians(info['room_yaw_deg']), 4, 'Z')).inverted()
o = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0'))
tree = BVHTree.FromPolygons([inv @ (o.matrix_world @ v.co) for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
Z0, STEP = 0.85, 5
ys = [round(-1.5 + 0.05 * i, 3) for i in range(33)]          # to 0.10: from 0.15 on the bore is wide
rows = []
for y in ys:
    row = []
    for a in range(0, 360, STEP):
        h = tree.ray_cast(Vector((0, y, Z0)), Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a)))), 4)
        assert h[0], (y, a)
        row.append(round(h[3], 4))
    rows.append(row)
# the rock's x beside the floor (left, right), for the loose stones (karez_install.outlet_stones)
wall = []
for i in range(41):
    y = -4 + 0.1 * i
    xs = []
    for s in (-1, 1):
        hits = [tree.ray_cast(Vector((0, y, 0.045 * y + h)), Vector((s, 0, 0)), 4)[3] or 4.0 for h in (0.05, 0.12, 0.2)]
        xs.append(round(min(hits), 3))
    wall.append([round(y, 2)] + xs)
json.dump({'wall': wall, 'z0': Z0, 'deg': STEP, 'y': ys, 'r': rows}, open(out, 'w'))
print('RIM', len(ys), 'rows, r', min(map(min, rows)), max(map(max, rows)))
