"""Finds small holes right through a finished cliff: a narrow channel, rock all round, open air for 2 m at both ends. Writes the list plug_see_through.py takes.
  blender -b --factory-startup --python-exit-code 1 -P check_see_through.py -- <out dir> <cliff fbx> [<cliff fbx> ...]
Passages on purpose (dwelling, karez, tunnel entries) turn up too when they are narrower than WIDEST: sort them out by hand."""
import json, math, os, sys
import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
WIDEST, SAMPLES, FREE = 0.9, 90000, 2.0
out, *files = sys.argv[sys.argv.index('--') + 1:]
ring = [(math.cos(j * math.pi / 6), math.sin(j * math.pi / 6)) for j in range(12)]
for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    o = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0'))
    X, me = o.matrix_world, o.data
    co = [X @ v.co for v in me.vertices]
    t = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in me.polygons])
    N = X.to_3x3().inverted().transposed()
    rnd = np.random.default_rng(1)
    area = np.array([p.area for p in me.polygons])
    found = []
    for i in rnd.choice(len(area), SAMPLES, p=area / area.sum()):
        q = me.polygons[int(i)]
        n = (N @ q.normal).normalized()
        w = rnd.dirichlet((1, 1, 1))
        p = sum((co[v] * float(k) for v, k in zip(q.vertices, w)), V((0, 0, 0)))
        h = t.ray_cast(p + n * 0.004, n, WIDEST)
        if h[0] is None or h[3] < 0.05:
            continue
        c = p + n * (h[3] / 2)
        a = n.orthogonal().normalized()
        b = n.cross(a)
        for x, y in ring[:6]:
            ax = a * x + b * y
            s = n.cross(ax)
            if t.ray_cast(c, ax, FREE)[0] is None and t.ray_cast(c, -ax, FREE)[0] is None:
                r = [t.ray_cast(c, n * u + s * v, 1.5)[3] for u, v in ring]
                if None not in r:
                    found.append((c, ax, h[3], max(r)))
                    break
    groups = []
    for c, ax, w, r in sorted(found, key=lambda e: e[3]):
        g = next((g for g in groups if (g[0] - c).length < 1.0), None)
        if g:
            g[4] += 1
            g[2] = max(g[2], w)
        else:
            groups.append([c, ax, w, r, 1])
    name = os.path.basename(f)[:-4]
    json.dump([[*c, *ax, w] for c, ax, w, r, k in groups], open(os.path.join(out, 'h_%s.json' % name), 'w'))
    print('THROUGH', name, len(groups), ' ; '.join('(%.1f %.1f %.1f) %.2f m wide, %.2f long side, %d hits' % (*c, w, 2 * r, k) for c, ax, w, r, k in groups[:8]), flush=True)
