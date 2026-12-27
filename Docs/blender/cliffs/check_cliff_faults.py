"""Two faults one only sees up close: small holes right through thin rock, and black spots baked where the rock was folded into itself.
  blender -b --factory-startup --python-exit-code 1 -P check_cliff_faults.py -- <cliff fbx> <NMO tif> [<fbx> <tif> ...]
holes: tunnels through the closed LOD0 mesh (a cliff with a tunnel passage has 1 on purpose). black: faces baked nearly black (AO < 0.08) although a fair part
of the 1.5 m around them is open air."""
import math, os, random, sys
from collections import Counter
import bmesh, bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]
R = random.Random(1)
DIRS = []
while len(DIRS) < 40:
    d = V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()
    DIRS.append(d)
for f, nmo in zip(a[::2], a[1::2]):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    o = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0'))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    uvl = bm.loops.layers.uv[0]
    im = bpy.data.images.load(os.path.abspath(nmo))
    im.colorspace_settings.name = 'Non-Color'
    W, H = im.size
    px = np.empty(W * H * 4, np.float32)
    im.pixels.foreach_get(px)
    ao = px.reshape(H, W, 4)[..., 3]
    t = BVHTree.FromBMesh(bm)
    bad, area = [], 0.0
    for fc in bm.faces:
        u = [l[uvl].uv for l in fc.loops]
        c = (sum(u, V((0, 0))) / 3)
        pts = [c] + [(q + c) / 2 for q in u]
        v = np.mean([ao[int(q.y % 1 * H) % H, int(q.x % 1 * W) % W] for q in pts])
        if v > 0.08:
            continue
        p = fc.calc_center_median() + fc.normal * 0.01
        ds = [d if d.dot(fc.normal) > 0 else -d for d in DIRS]
        w = sum(d.dot(fc.normal) for d in ds)
        op = sum(d.dot(fc.normal) for d in ds if t.ray_cast(p, d, 1.5)[0] is None) / w
        if op > 0.25:
            bad.append(tuple(round(x) for x in p))
            area += fc.calc_area()
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    left, comp = set(bm.verts), 0
    while left:
        comp += 1
        st = [left.pop()]
        while st:
            for e in st.pop().link_edges:
                for v in e.verts:
                    if v in left:
                        left.remove(v)
                        st.append(v)
    holes = comp - (len(bm.verts) - len(bm.edges) + len(bm.faces)) // 2
    print('FAULTS %s holes %d | black although open: %d faces, %.2f m2 %s' % (o.name, holes, len(bad), area, Counter(bad).most_common(5)), flush=True)
