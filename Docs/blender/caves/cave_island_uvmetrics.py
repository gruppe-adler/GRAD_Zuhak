"""UV quality of an exported island FBX (LOD0, UV1): texel density spread, anisotropy and seam length, area weighted, planar pad and pendants together.
  blender --factory-startup -b --python-exit-code 1 --python cave_island_uvmetrics.py -- <fbx>
Density = sqrt(UV area / 3D area) (UV per metre); relative to the area-weighted median. Anisotropy = ratio of the two singular values of the UV->3D map.
Seam = interior edge whose two triangles disagree on the UV of a shared vertex (> 1e-4); its 3D length is summed. Mirrored = UV triangles whose winding is opposite to the majority (a mirror fold makes them; they flip the tangent frame)."""
import sys, numpy as np, bpy
fbx = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_LOD0'))
me = ob.data
nv = len(me.vertices)
V = np.empty(nv * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
L = np.empty(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', L); T = L.reshape(-1, 3)
uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
a3 = 0.5 * np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
sa = 0.5 * (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
dens = np.sqrt(np.abs(sa) / np.maximum(a3, 1e-12))
# singular values from the first fundamental form
p1, p2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
det = np.where(np.abs(det) < 1e-14, 1e-14, det)
# Jacobian J (3x2) with J @ [e1 e2] = [p1 p2]; solve per triangle
inv = np.stack([np.stack([e2[:, 1], -e2[:, 0]], 1), np.stack([-e1[:, 1], e1[:, 0]], 1)], 1) / det[:, None, None]    # inverse of [e1 e2] (2x2)
J = np.einsum('nia,nab->nib', np.stack([p1, p2], 2), inv)
sv = np.linalg.svd(J, compute_uv=False)
aniso = sv[:, 0] / np.maximum(sv[:, 1], 1e-12)
def wq(x, q):
    o = np.argsort(x); c = np.cumsum(a3[o]) / a3.sum()
    return [float(x[o][np.searchsorted(c, qq)]) for qq in q]
med = wq(dens, [0.5])[0]
rel = dens / med
print('tris', len(T), 'slots', np.bincount(mi).tolist(), 'median density UV/m %.4f' % med)
print('density rel to median p1/p10/p50/p90/p99: ', np.round(wq(rel, [0.01, 0.1, 0.5, 0.9, 0.99]), 2))
print('anisotropy p50/p90/p99: ', np.round(wq(aniso, [0.5, 0.9, 0.99]), 2), ' area share > 1.5: %.3f  > 2: %.3f' % (a3[aniso > 1.5].sum() / a3.sum(), a3[aniso > 2].sum() / a3.sum()))
print('mirrored (minority winding) UV triangles: %d (area share %.4f)' % ((sa < 0).sum() if np.median(sa) > 0 else (sa > 0).sum(), a3[(sa < 0) if np.median(sa) > 0 else (sa > 0)].sum() / a3.sum()))
ed = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); ek = np.concatenate([np.arange(len(T))] * 3); ec = np.concatenate([[0, 1]] * 0 + [np.tile([0, 1], (len(T), 1)), np.tile([1, 2], (len(T), 1)), np.tile([2, 0], (len(T), 1))])
srt = np.sort(ed, 1); key = srt[:, 0] * nv + srt[:, 1]; o = np.argsort(key, kind='stable'); ks = key[o]
same = ks[1:] == ks[:-1]
i1, i2 = o[:-1][same], o[1:][same]
def uvof(i):
    t, c = ek[i], ec[i]; r = np.stack([uv[t, c[:, 0]], uv[t, c[:, 1]]], 1); v = np.stack([T[t, c[:, 0]], T[t, c[:, 1]]], 1); return r, v
r1, v1 = uvof(i1); r2, v2 = uvof(i2)
sw = v1[:, 0] != v2[:, 0]
r2s = np.where(sw[:, None, None], r2[:, ::-1], r2)
diff = np.abs(r1 - r2s).max(axis=(1, 2))
seam = diff > 1e-4
ln = np.linalg.norm(V[v1[:, 0]] - V[v1[:, 1]], axis=1)
print('seam edges %d, seam length %.2f m, per m2 %.3f' % (seam.sum(), ln[seam].sum(), ln[seam].sum() / a3.sum()))
print('seam length by UV jump >0.05: %.2f m (hard texture jumps), 1e-4..0.05: %.2f m' % (ln[diff > 0.05].sum(), ln[seam & (diff <= 0.05)].sum()))

mid = 0.5 * (V[v1[:, 0]] + V[v1[:, 1]])
hard = np.nonzero(diff > 0.05)[0]
print('hard UV jumps (jump > 0.05 UV): %d edges; their mid points x y z, jump, length (first 40 by z):' % len(hard))
for h in hard[np.argsort(mid[hard, 2])][:40]:
    print('  %6.2f %6.2f %6.2f  jump %.3f  len %.3f' % (mid[h, 0], mid[h, 1], mid[h, 2], diff[h], ln[h]))

minor = (sa < 0) if np.median(sa) > 0 else (sa > 0)
cen3 = V[T].mean(1)
print('minority-winding triangles by xy cell (0.25 m) and z band (centre, count):')
from collections import Counter
cnt = Counter((round(float(x) / 0.25) * 0.25, round(float(y) / 0.25) * 0.25, round(float(z) / 0.2) * 0.2) for x, y, z in cen3[minor])
for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])[:14]:
    print('  x %.2f y %.2f z %.1f : %d' % (k[0], k[1], k[2], v))
