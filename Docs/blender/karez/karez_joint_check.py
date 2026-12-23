"""What a player sees AT THE JOINTS of the karez: two installed pieces put together as the snap tool does, rays from the gallery on both
sides. Reported per joint: rays to nothing (light leak), first hits on TT_Ground (terrain material, takes sky light: a glowing ring), first
hits on faces that look along the gallery (the rim of a ring: how wide the step is).

  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/karez/karez_joint_check.py -- <folder with the FBX>[;<folder first>] A:sa+B:sb ...
  e.g. K_Straight_4:2+K_Straight_4:1   (piece : its opening)
"""
import bpy, math, os, sys, collections
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
dirs, *pairs = sys.argv[sys.argv.index('--') + 1:]
dirs = dirs.split(';')
C30, S30, R = math.cos(math.radians(30)), math.sin(math.radians(30)), 4 / math.radians(30)
STR = {'1': ((0, 0, 0), (0, -1, 0)), '2': ((0, 4, 0), (0, 1, 0))}
SOCK = {'K_Straight_4': STR, 'K_Shaft': STR, 'K_Side_C_R': STR, 'K_Side_C_L': STR,
        'K_Curve_30_R': {'1': STR['1'], '2': ((R * (1 - C30), R * S30, 0), (S30, C30, 0))},
        'K_Curve_30_L': {'1': STR['1'], '2': ((-R * (1 - C30), R * S30, 0), (-S30, C30, 0))},
        'Trans_K_C': {'1': STR['1']}, 'K_Outlet': {'1': ((0, 10.8, 0.1), (0, 1, 0))}}
cache = {}


def load(name):
    if name not in cache:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        bpy.ops.import_scene.fbx(filepath=next(p for p in (os.path.join(d, name + '.fbx') for d in dirs) if os.path.exists(p)))
        o = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('LOD0'))
        me = o.data
        names = [m.name.split('.')[0] for m in me.materials]
        cache[name] = ([o.matrix_world @ v.co for v in me.vertices], [(p.vertices[:], names[p.material_index]) for p in me.polygons])
    return cache[name]


for pair in pairs:
    (a, sa), (b, sb) = [x.split(':') for x in pair.split('+')]
    (pa, da), (pb, db) = SOCK[a][sa], SOCK[b][sb]
    pa, da, pb, db = map(Vector, (pa, da, pb, db))

    def frame(p, d):                                 # joint frame: +y out of the piece
        return Matrix.Translation(p) @ Matrix.Rotation(math.atan2(-d.x, d.y), 4, 'Z')
    MA = frame(pa, da).inverted()
    MB = Matrix.Rotation(math.pi, 4, 'Z') @ frame(pb, db).inverted()
    vs, fs, tag = [], [], []
    for who, (name, M) in enumerate(((a, MA), (b, MB))):
        v, f = load(name)
        n0 = len(vs)
        vs += [M @ x for x in v]
        for idx, m in f:
            if m.startswith('TT_Water'):
                continue
            fs.append([i + n0 for i in idx])
            tag.append((who, m))
    tree = BVHTree.FromPolygons(vs, fs)
    res, where, rims = collections.Counter(), collections.defaultdict(list), []
    for ey in (-1.6, -0.9, -0.4, -0.1, 0.1, 0.4, 0.9, 1.6):
        for ez in (0.35, 0.8, 1.25):
            e = Vector((0.02, ey, ez))
            for ty in [i * 0.02 for i in range(-20, 21)]:
                for ang in range(0, 360, 4):
                    d = Vector((0.85 * math.cos(math.radians(ang)), ty, 0.8 + 1.0 * math.sin(math.radians(ang)))) - e
                    d.normalize()
                    q, n, i, dist = tree.ray_cast(e, d, 30)
                    if q is None:
                        res['NOTHING'] += 1
                        where['NOTHING'].append((ey, round(ty, 2), ang))
                        continue
                    if abs(q.y) > 0.5:
                        continue
                    who, m = tag[i]
                    back = n.dot(d) > 0
                    k = '%s%s %s%s' % ('AB'[who], '' if abs(n.y) < 0.75 else ' RIM', m, ' BACK' if back else '')
                    res[k] += 1
                    where[k].append((round(q.x, 2), round(q.y, 3), round(q.z, 2)))
    print('JOINT', pair)
    for k, c in res.most_common():
        w = where[k]
        ys = sorted(p[1] for p in w)
        print('JOINT    %6d %-28s y %.3f..%.3f  e.g. %s' % (c, k, ys[0], ys[-1], w[len(w) // 2]))
