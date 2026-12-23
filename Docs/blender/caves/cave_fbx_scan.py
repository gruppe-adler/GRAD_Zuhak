"""Scan engine FBXes for the probe box: LOD0 bounding box (Blender frame), empties, triangles.
  blender --factory-startup -b --python-exit-code 1 --python cave_fbx_scan.py -- <out.json> <fbx> [<fbx> ...]
Writes {<file name>: {aabb: [[x0,y0,z0],[x1,y1,z1]], empties: {...}, tris, mesh}}; the format cave_probe_install.py / cave_et6_install.py read."""
import bpy, sys, json, os, math
import numpy as np
args = sys.argv[sys.argv.index('--') + 1:]
out, files = args[0], args[1:]
res = {}
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0')]
    r = {'empties': {}}
    for o in bpy.data.objects:
        if o.type == 'EMPTY':
            m = o.matrix_world
            r['empties'][o.name] = [round(v, 3) for v in m.translation] + [round(math.degrees(m.to_euler().z), 1)]
    if meshes:
        mo = meshes[0]
        co = np.array([(mo.matrix_world @ v.co)[:] for v in mo.data.vertices])
        r['aabb'] = [co.min(0).round(3).tolist(), co.max(0).round(3).tolist()]
        r['tris'] = len(mo.data.polygons)
        r['mesh'] = mo.name
    res[os.path.basename(f)] = r
json.dump(res, open(out, 'w'), indent=0)
print('DONE', len(res))
