"""Holes and back faces seen from inside.  blender -b --python cave_ray_check.py -- <built fbx> <shellgen.json>
From random standing points on the collider (eye height) rays go in random directions against LOD0. Bad: the first hit is a back face, or the ray
leaves the model without passing near a socket (outlets are open on purpose)."""
import bpy, sys, json, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree

fbx, info = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)


def tree_of(o):
    me = o.data
    me.calc_loop_triangles()
    mw = o.matrix_world
    return BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles])


lod0 = next(o for o in bpy.data.objects if o.name.endswith('_LOD0'))
utm = next(o for o in bpy.data.objects if o.name.startswith('UTM_'))
vis, col = tree_of(lod0), tree_of(utm)
socks = [Vector(s['loc']) for s in json.load(open(info))['socket_empties']]
rnd = random.Random(4)
floor = [Vector(c) for c in json.load(open(sys.argv[sys.argv.index('--') + 4]))]      # reachable on foot (cave_walk_check.py)
floor = [c for c in floor if all(math.hypot(c.x - s.x, c.y - s.y) > 4.0 for s in socks)]      # not inside the outlet bays
rnd.shuffle(floor)
floor = floor[:250]
n = back = esc = 0
bad_pts = []
samples = {}
for c in floor:
    o = c + Vector((0, 0, 1.35))
    for _ in range(600):
        z = rnd.uniform(-1, 1)
        a = rnd.uniform(0, 2 * math.pi)
        d = Vector((math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z))
        hit = vis.ray_cast(o, d)
        n += 1
        far = hit[0] if hit[0] is not None else o + d * 60
        through = any(0 < (s - o).dot(d) < (far - o).length + 3.0 and ((s - o) - d * (s - o).dot(d)).length < 4.6 for s in socks)
        if through:
            continue
        if hit[0] is None:
            esc += 1
            bad_pts.append(o + d * 8)
            samples.setdefault(('esc', round(d.x), round(d.y), round(d.z)), []).append((list(o), list(d)))
        elif hit[1].dot(d) > 0.02:
            back += 1
            bad_pts.append(hit[0])
            samples.setdefault(('back', round(hit[0].x / 3), round(hit[0].y / 3), round(hit[0].z / 3)), []).append((list(o), list(d)))
print('RAY points %d rays %d  back-face hits %d (%.4f%%)  escaped %d (%.4f%%)' % (len(floor), n, back, 100 * back / max(n, 1), esc, 100 * esc / max(n, 1)))
cells = {}
for p in bad_pts:
    k = (round(p.x / 2) * 2, round(p.y / 2) * 2, round(p.z / 2) * 2)
    cells[k] = cells.get(k, 0) + 1
print('RAY worst places', sorted(cells.items(), key=lambda t: -t[1])[:6])
best = sorted(samples.items(), key=lambda t: -len(t[1]))[:3]
if len(sys.argv[sys.argv.index('--') + 1:]) > 2:
    json.dump([[k[0], len(v), v[len(v) // 2]] for k, v in best], open(sys.argv[sys.argv.index('--') + 3], 'w'))
