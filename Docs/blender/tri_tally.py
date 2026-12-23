import bpy, sys, re, json
import numpy as np
lst, out = sys.argv[sys.argv.index('--') + 1:]
rows = []
for f in open(lst, encoding='utf-8').read().splitlines():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.import_scene.fbx(filepath=f)
    except Exception as e:
        rows.append(dict(f=f, err=str(e))); continue
    lods, col, area = {}, 0, 0.0
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        o.data.calc_loop_triangles()
        n = len(o.data.loop_triangles)
        name = o.name.split('.')[0]
        m = re.search(r'_LOD(\d+)$', name)
        if re.match(r'(?i)(utm|ubx|ucx|usp|ucs|ucl|com|occ|boxvol|sphvol)', name):
            col += n
            continue
        k = int(m.group(1)) if m else 0
        lods[k] = lods.get(k, 0) + n
        if k == 0:
            s = o.matrix_world.to_scale()
            area += sum(t.area for t in o.data.loop_triangles) * abs(s.x * s.y)
    rows.append(dict(f=f, lods=[lods[k] for k in sorted(lods)], col=col, area=round(area, 1)))
json.dump(rows, open(out, 'w'))
print('TALLY', len(rows))
