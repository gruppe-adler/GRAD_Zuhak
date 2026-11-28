"""Fade the rock wall to its plain base layer next to the terrain slot.

python fade_wall_to_base.py <Asset> [width_m]          e.g. Cliff_DesertFortress 1.5

MatTerrainObject on the top has only the base rock texture. Within `width_m` of the border this
edits <Asset>_MASK.tif (layers 2-4 -> 0) and <Asset>_NMO.tif (normal -> flat, AO -> 1) on the
rock faces there (and under the top faces, which don't use these textures), so both sides match there. Geometry and materials are not touched.
Run once on the committed textures (git checkout them before re-running), then reimport both.
Needs numpy and Pillow; Blender is used to read the FBX.
"""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

BLENDER = os.environ.get('BLENDER', r'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe')
GEOMETRY = r'''
import bpy, sys, heapq, numpy as np
from mathutils import noise
fbx, out, width = sys.argv[-3], sys.argv[-2], float(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
obj = next(o for o in bpy.data.objects if o.name.endswith('LOD0'))
me, M = obj.data, obj.matrix_world
pos = [M @ v.co for v in me.vertices]
key = [tuple(round(c, 3) for c in p) for p in pos]
at = dict(zip(key, pos))
edges, top, wall = {}, set(), set()
me.calc_loop_triangles()
is_top = [me.materials[t.material_index].name.endswith('_terrain') for t in me.loop_triangles]
for tri, t in zip(me.loop_triangles, is_top):
    ks = [key[v] for v in tri.vertices]
    (top if t else wall).update(ks)
    if not t:
        for i in range(3):
            edges.setdefault(ks[i], set()).add(ks[i - 1])
            edges.setdefault(ks[i - 1], set()).add(ks[i])
dist = {k: 0.0 for k in top & wall}
queue = [(0.0, k) for k in dist]
heapq.heapify(queue)
while queue:
    d, k = heapq.heappop(queue)
    if d > dist[k] or d > width * 2:
        continue
    for other in edges.get(k, ()):
        nd = d + (at[k] - at[other]).length
        if nd < dist.get(other, 1e9):
            dist[other] = nd
            heapq.heappush(queue, (nd, other))
eff = {k: d * (1.0 + 0.45 * noise.noise(at[k] / 1.2)) for k, d in dist.items()}
uv = me.uv_layers[0].data
U = np.array([[uv[l].uv[:] for l in t.loops] for t in me.loop_triangles])
# top faces: distance 0. Their material never reads these textures, and edge texels are shared with the wall
D = np.array([[0.0 if top_face else eff.get(key[v], width * 10) for v in t.vertices]
              for t, top_face in zip(me.loop_triangles, is_top)])
np.savez(out, U=U, D=D)
'''

asset = sys.argv[1]
width = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), asset)

with tempfile.TemporaryDirectory() as tmp:
    script, data = os.path.join(tmp, 'geometry.py'), os.path.join(tmp, 'geometry.npz')
    with open(script, 'w') as f:
        f.write(GEOMETRY)
    subprocess.run([BLENDER, '-b', '--factory-startup', '-P', script, '--',
                    os.path.join(folder, asset + '.fbx'), data, str(width)], check=True, capture_output=True)
    with np.load(data) as z:
        U, D = z['U'], z['D']

mask_path, nmo_path = (os.path.join(folder, asset + s) for s in ('_MASK.tif', '_NMO.tif'))
mask = np.array(Image.open(mask_path).convert('RGB'), dtype=np.float32)
nmo = np.array(Image.open(nmo_path).convert('RGBA'), dtype=np.float32)
H, W = mask.shape[:2]
assert nmo.shape[:2] == (H, W)

weight = np.zeros((H, W), np.float32)   # 1 = fully faded to the base layer
used = np.zeros((H, W), bool)           # texels some triangle owns
for tri, dist in zip(U, D):
    p = np.stack([tri[:, 0] * W - 0.5, (1 - tri[:, 1]) * H - 0.5], axis=1)
    x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int), (W - 1, H - 1))
    if x1 < x0 or y1 < y0:
        continue
    (ax, ay), (bx, by), (cx, cy) = p
    area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    if abs(area) < 1e-9:
        continue
    xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    l1 = ((xs - ax) * (cy - ay) - (cx - ax) * (ys - ay)) / area
    l2 = ((bx - ax) * (ys - ay) - (xs - ax) * (by - ay)) / area
    l0 = 1 - l1 - l2
    inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
    used[ys[inside], xs[inside]] = True
    if dist.min() < width:
        t = np.clip((l0 * dist[0] + l1 * dist[1] + l2 * dist[2]) / width, 0, 1)
        w = (1 - t * t * (3 - 2 * t)).astype(np.float32)
        weight[ys[inside], xs[inside]] = np.maximum(weight[ys[inside], xs[inside]], w[inside])

# bleed into the unused padding around UV islands, so mipmaps don't bring the old values back
for _ in range(8):
    grown, filled = weight.copy(), used.copy()
    for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
        near_used = np.roll(used, step, axis)
        take = ~used & near_used
        grown[take] = np.maximum(grown[take], np.roll(weight, step, axis)[take])
        filled |= near_used
    weight, used = grown, filled

w = weight[..., None]
mask_new = mask * (1 - w)
nmo_new = nmo.copy()
nmo_new[..., :2] = nmo[..., :2] * (1 - w) + 127.5 * w
nmo_new[..., 3] = nmo[..., 3] * (1 - weight) + 255 * weight
for path, arr, mode in ((mask_path, mask_new, 'RGB'), (nmo_path, nmo_new, 'RGBA')):
    Image.fromarray(np.rint(arr).astype(np.uint8), mode).save(path, compression='tiff_lzw')
print('%s: %.1f%% of the texture touched, %.1f%% fully faded (width %.1f m)' % (
    asset, (weight > 0.02).mean() * 100, (weight > 0.98).mean() * 100, width))
