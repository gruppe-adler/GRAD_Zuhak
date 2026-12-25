"""Checks a finished well: faces seen from behind, holes, thin triangles, how many texels a metre the layers get, how wide the way in is.
  blender --factory-startup -b --python-exit-code 1 --python we_check.py -- <fbx> [ray origins as [(x, y, z), ...]]"""
import bpy, sys, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index('--') + 1:]; O = eval(a[1]) if len(a) > 1 else [(3 * math.cos(t), 3 * math.sin(t), z) for t in np.linspace(0, 6.28, 9)[:-1] for z in (0.5, 1.7)] + [(0.1, 0, 3.5), (0.5, 0.4, 2.6), (-0.4, 0.2, 2.4)]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=a[0]); rng = np.random.RandomState(1)
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if o.type != 'MESH': print('OBJ', o.name, o.type, [round(x, 3) for x in o.matrix_world.translation]); continue
    M = np.array(o.matrix_world); me = o.data; V = np.array([v.co[:] for v in me.vertices]) @ M[:3, :3].T + M[:3, 3]; F = np.array([p.vertices[:] for p in me.polygons]); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(n, axis=1) / 2; n /= np.maximum(2 * ar, 1e-12)[:, None]; mi = np.array([p.material_index for p in me.polygons]); nm = [m.name for m in me.materials]
    print('OBJ', o.name, len(F), 'tris, box', V.min(0).round(2), V.max(0).round(2), 'zero area', int((ar < 1e-9).sum()), 'nan', int(np.isnan(V).sum()))
    if not o.name.endswith(('LOD0', 'LOD2')): continue
    if me.uv_layers and o.name.endswith('LOD0'):
        u = np.array([d.uv[:] for d in me.uv_layers[0].data]).reshape(-1, 3, 2); ua = np.abs(np.cross(u[:, 1] - u[:, 0], u[:, 2] - u[:, 0])) / 2
        print('  units per metre', {nm[i]: np.percentile(np.sqrt(ua[(mi == i) & (ar > 1e-6)] / ar[(mi == i) & (ar > 1e-6)]), [5, 50, 95]).round(2).tolist() for i in range(len(nm)) if (mi == i).any()})
    N = np.array([c.vector[:] for c in me.corner_normals]).reshape(-1, 3, 3) @ M[:3, :3].T; N /= np.linalg.norm(N, axis=2, keepdims=True); bad = ((N * n[:, None]).sum(2) < 0.0).any(1); print('  corner normals against the face', {nm[i]: int((bad & (mi == i)).sum()) for i in range(len(nm)) if (bad & (mi == i)).any()})
    b = BVHTree.FromPolygons(V.tolist(), F.tolist()); back = {}; tot = 0
    for p in O:
        for f in rng.choice(len(F), 900, p=ar / ar.sum()):
            t = V[F[f]].mean(0); d = Vector(t - np.array(p)); h = b.ray_cast(Vector(p), d.normalized())
            if h[0] is None or h[0].z < -0.0 and a[1:] == []: continue
            tot += 1
            if n[h[2]] @ np.array(d.normalized()) > 0.03: back.setdefault(nm[mi[h[2]]], []).append([round(x, 2) for x in h[0]])
    print('  seen from behind, of', tot, {k: (len(v), v[:4]) for k, v in back.items()})
# where a bucket can stand on the rim
import json
o = next((o for o in bpy.data.objects if o.name.endswith('_Stone') or o.name.endswith('_Clay')), None)
if o:
    M = o.matrix_world; b = BVHTree.FromPolygons([M @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons]); R = {}
    for rm in (0.68, 0.84, 1.29):
        for d in range(0, 360, 15):
            c = Vector((rm * math.cos(math.radians(d)), rm * math.sin(math.radians(d)), 3)); h = [b.ray_cast(c + Vector((0.10 * math.cos(k), 0.10 * math.sin(k), 0)), Vector((0, 0, -1)))[0] for k in np.linspace(0, 6.28, 9)[:-1]]
            z = [x.z for x in h if x]
            if len(z) == 8 and max(z) - min(z) < 0.035: R['%g@%d' % (rm, d)] = (round(max(z), 3), round(max(z) - min(z), 3))
    print('RIM', R)
