"""Experiment: unwrap one island as a single piece (conformal / angle based) with the seams cut along the back of each pendant, instead of the
planar-pad + mirror-folded-cylinder charts of cave_island_export.py. Writes an FBX (UV1 only, one material) for cave_island_uvpreview.py and
prints the texel-density spread so the unwrap can be judged by numbers as well as by eye.

  blender --factory-startup -b --python-exit-code 1 --python cave_island_unwrap_test.py -- <out folder> <key I1|I2> [method CONFORMAL|ANGLE_BASED]
"""
import heapq, json, math, os, sys
os.environ['ISL_MODE'] = 'export'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy, bmesh
import cave_island_proto as P

args = sys.argv[sys.argv.index('--') + 1:]
out, key = args[0], args[1]
method = args[2] if len(args) > 2 else 'CONFORMAL'
os.makedirs(out, exist_ok=True)
SCALE = 1 / 5.9                                   # texture period of the ceiling chalk: UV per metre
spec = P.ISLANDS[key]
ax, ay = spec['at']
spec['gx'], spec['gy'], _ = P.fit_plane(ax, ay, 0.9)
z0c = float(P.slab_height(ax, ay))
v, t = P.island_mesh(spec, 100 + list(P.ISLANDS).index(key))
v = v.copy()
v[:, 2] -= z0c
ob = P.to_object(key + '_full', v, t)
me = ob.data
n = len(me.vertices)

# graph for the seam paths
E = {}
for p in me.polygons:
    a, b, c = p.vertices
    for i, j in ((a, b), (b, c), (c, a)):
        E.setdefault(i, {})[j] = float(np.linalg.norm(v[i] - v[j]))
        E.setdefault(j, {})[i] = E[i][j]
ed = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
srt = np.sort(ed, 1)
key_e = srt[:, 0] * n + srt[:, 1]
u_, c_ = np.unique(key_e, return_counts=True)
bnd_e = u_[c_ == 1]
bnd = np.unique(np.concatenate([bnd_e // n, bnd_e % n]))
dpl = spec['gx'] * v[:, 0] + spec['gy'] * v[:, 1] - v[:, 2]
cen = np.array([np.mean([p['x'] for p in spec['pend']]), np.mean([p['y'] for p in spec['pend']])])


def dijkstra(src, targets, bias):
    dist = {src: 0.0}
    prev = {}
    pq = [(0.0, src)]
    tset = set(targets)
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e18):
            continue
        if u in tset:
            path = [u]
            while path[-1] != src:
                path.append(prev[path[-1]])
            return path
        for w, l in E[u].items():
            nd = d + l * bias(u, w)
            if nd < dist.get(w, 1e18):
                dist[w] = nd
                prev[w] = u
                heapq.heappush(pq, (nd, w))
    raise RuntimeError('no path')


seam_edges = set()
for i, p in enumerate(spec['pend']):
    tip = int(np.argmax(dpl * (np.hypot(v[:, 0] - p['x'], v[:, 1] - p['y']) < 0.3)))
    out_dir = np.array([p['x'], p['y']]) - cen
    nrm = np.linalg.norm(out_dir)
    out_dir = out_dir / nrm if nrm > 1e-6 else np.array([0.0, -1.0])
    bt = bnd[((v[bnd, 0] - p['x']) * out_dir[0] + (v[bnd, 1] - p['y']) * out_dir[1]) > 0.8]
    if len(bt) == 0:
        bt = bnd
    # prefer the side of the pendant that faces away from the island centre: cheap edges where the path stays on that side
    def bias(u, w, p=p, out_dir=out_dir):
        m = 0.5 * (v[u] + v[w])
        side = (m[0] - p['x']) * out_dir[0] + (m[1] - p['y']) * out_dir[1]
        return 1.0 if side > 0 else 3.0
    path = dijkstra(tip, bt, bias)
    for a, b in zip(path[:-1], path[1:]):
        seam_edges.add((min(a, b), max(a, b)))
print('seams', len(seam_edges), 'edges')

bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bm = bmesh.from_edit_mesh(me)
bm.edges.ensure_lookup_table()
for e in bm.edges:
    a, b = e.verts[0].index, e.verts[1].index
    e.seam = (min(a, b), max(a, b)) in seam_edges
for f in bm.faces:
    f.select = True
bmesh.update_edit_mesh(me)
me.uv_layers.new(name='UVMap')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.unwrap(method=method, margin=0.0, fill_holes=True)
bpy.ops.object.mode_set(mode='OBJECT')

# scale to world texel density: median of (uv area / 3d area) -> SCALE^2
uvl = me.uv_layers[0]
L = np.empty(len(me.loops) * 2)
uvl.data.foreach_get('uv', L)
UV = L.reshape(-1, 3, 2)
A, B, C = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
a3 = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1)
a2 = 0.5 * np.abs((UV[:, 1, 0] - UV[:, 0, 0]) * (UV[:, 2, 1] - UV[:, 0, 1]) - (UV[:, 2, 0] - UV[:, 0, 0]) * (UV[:, 1, 1] - UV[:, 0, 1]))
ok = a3 > 1e-9
ratio = np.sqrt(a2[ok] / a3[ok])              # linear UV scale per metre (per triangle)
med = np.median(ratio)
fac = SCALE / med
UV *= fac
L2 = UV.reshape(-1)
uvl.data.foreach_set('uv', L2)
rr = ratio / med
print('texel density (UV per m, relative to median): p1 %.2f p10 %.2f p50 1 p90 %.2f p99 %.2f' % tuple(np.percentile(rr, [1, 10, 90, 99])))
# shape distortion: ratio of the two singular values of the per-triangle jacobian
J = []
for i in np.nonzero(ok)[0][::7]:
    e1, e2 = B[i] - A[i], C[i] - A[i]
    x1 = np.array([np.dot(e1, e1) ** .5, 0.0])
    ex = e1 / np.linalg.norm(e1)
    n3 = np.cross(e1, e2)
    ey = np.cross(n3, ex)
    ey /= np.linalg.norm(ey)
    p2 = np.array([np.dot(e2, ex), np.dot(e2, ey)])
    M3 = np.array([x1, p2]).T
    M2 = np.array([UV[i, 1] - UV[i, 0], UV[i, 2] - UV[i, 0]]).T
    if abs(np.linalg.det(M3)) < 1e-12:
        continue
    Jm = M2 @ np.linalg.inv(M3)
    s = np.linalg.svd(Jm, compute_uv=False)
    J.append(s[0] / max(s[1], 1e-9))
print('anisotropy (sigma1/sigma2) p50 %.2f p90 %.2f p99 %.2f' % tuple(np.percentile(J, [50, 90, 99])))

ob.name = 'TT_Island_%s_LOD0' % key
me.materials.clear()
mt = bpy.data.materials.new('TT_Island')
me.materials.append(mt)
for p in me.polygons:
    p.use_smooth = True
bpy.ops.object.select_all(action='DESELECT')
ob.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(out, 'TT_Island_%s_unwrap_%s.fbx' % (key, method)), use_selection=True, object_types={'MESH'},
                         add_leaf_bones=False, bake_anim=False, path_mode='AUTO', mesh_smooth_type='EDGE')
print('DONE')
