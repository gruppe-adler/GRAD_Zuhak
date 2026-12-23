"""Ray checks of the dwelling in its cliff, put together as the prefab does (room at the origin, cliff child by Dwelling.json):
1. from inside the room: no ray meets the cliff before the room's own shell (rock poking into the room);
2. from the niche and the terrace towards the mouth: no ray meets the shell's outer skin (it would show as a gap in the rock);
3. along the cut behind the room: inside the walk ring's clear space no ray meets the cliff (a wall across the tunnel).

  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/check_dwelling_cliff.py -- <room fbx> <cliff fbx> <Dwelling.json> <room report>
"""
import json, math, sys
import bmesh, bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

room_fbx, cliff_fbx, info_p, rep_p = sys.argv[sys.argv.index('--') + 1:][:4]
info = json.load(open(info_p))
rep = json.load(open(rep_p))
cl = rep['cliff']
bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path, tag):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    ob = next((o for o in new if o.name.endswith('LOD0')), None) or max(new, key=lambda o: len(o.data.polygons))
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    print(tag, ob.name, len(bm.faces), 'faces')
    return bm, ob


room_bm, room_ob = load(room_fbx, 'room')
cliff_bm, _ = load(cliff_fbx, 'cliff')
a = math.radians(info['room_yaw_deg'])
t = Vector(info['room_t'])
M = Matrix.Rotation(-a, 4, 'Z') @ Matrix.Translation(-t)          # cliff -> room frame
cliff_bm.transform(M)
outer = {i for i, m in enumerate(room_ob.data.materials) if 'Outer' in m.name}
room_bm.faces.ensure_lookup_table()
rt = BVHTree.FromBMesh(room_bm)
ct = BVHTree.FromBMesh(cliff_bm)


def first(o, d, far=60.0):
    hr = rt.ray_cast(o, d, far)
    hc = ct.ray_cast(o, d, far)
    dr = hr[3] if hr[0] else 1e9
    dc = hc[3] if hc[0] else 1e9
    return ('room', hr[2], dr) if dr < dc else ('cliff', hc[2], dc) if dc < 1e9 else (None, None, None)


def dirs(n, seed):
    rng = np.random.default_rng(seed)
    v = rng.normal(size=(n, 3))
    return [Vector(x).normalized() for x in v]


res = {}
OUT_L = [Vector((x, y, 0)) for x, y in cl['outline']]


def in_room(q):
    """q inside the room's outline (5 cm in from the inner wall line) and below the crown"""
    if not (0.03 < q.z < cl['crown'] - 0.05):
        return False
    inside = False
    n = len(OUT_L)
    for i in range(n):
        a_, b_ = OUT_L[i], OUT_L[(i + 1) % n]
        if (a_.y > q.y) != (b_.y > q.y) and q.x < a_.x + (q.y - a_.y) * (b_.x - a_.x) / (b_.y - a_.y):
            inside = not inside
    if not inside:
        return False
    for i in range(n):              # distance to the outline
        a_, b_ = OUT_L[i], OUT_L[(i + 1) % n]
        e = b_ - a_
        t_ = max(0.0, min(1.0, (Vector((q.x, q.y, 0)) - a_).dot(e) / e.length_squared))
        if (a_ + e * t_ - Vector((q.x, q.y, 0))).length < 0.05:
            return False
    return True


def in_rock(p):
    h = ct.ray_cast(p, Vector((0, 0, 1)), 200.0)
    return h[0] is not None and h[1].z > 0


# 1. inside
pts = [Vector(p) for p in [(-1.8, -0.9, 1.2), (1.9, -0.6, 1.2), (-1.4, 1.6, 1.2), (1.9, 1.6, 1.2), (0.1, 1.0, 1.2), (-2.4, 0.0, 1.2), (0.9, -1.6, 1.2),
                            (0.0, 0.0, 2.4), (0.0, -1.8, 0.4)]]
bad1 = []
for p in pts:
    for d in dirs(400, 1):
        who, f, dist = first(p, d)
        if who == 'cliff' and in_room(p + d * dist):     # rays that leave by the mouth, the flue or the back socket may meet rock outside
            bad1.append((tuple(round(x, 2) for x in p), tuple(round(x, 2) for x in d), round(dist, 2)))
res['inside_rays'] = len(pts) * 400
res['inside_hits_cliff_first'] = len(bad1)
res['inside_examples'] = bad1[:6]
# 2. outside, looking at the mouth: viewpoints on the niche floor and the terrace in front, aimed at points round the mouth's rim
c = Vector((cl['c'][0], cl['c'][1], 0))
out = Vector((cl['out'][0], cl['out'][1], 0))
across = Vector((out.y, -out.x, 0))
nb = cl['niche_back']
views = [c + out * s + across * x + Vector((0, 0, z)) for s in (1.5, 3.0, 5.0, 8.0) for x in (-2.5, -1.0, 0.0, 1.0, 2.5) for z in (0.6, 1.7, 3.0)]
views = [v for v in views if not in_rock(v) and not ct.find_nearest(v, 0.15)[0]]
res['mouth_viewpoints'] = len(views)
targets = []
for x, z in cl['mouth']:
    for k in (0.95, 1.0, 1.04, 1.1, 1.2):
        targets.append(c + across * (x * k) + out * (cl['shell'] + 0.02) + Vector((0, 0, max(z * k, 0.02))))
hw0 = abs(cl['mouth'][0][0])
for x in np.linspace(-hw0 * 1.15, hw0 * 1.15, 11):          # the sill: the room floor's end at the shell's outer face
    targets.append(c + across * float(x) + out * (cl['shell'] + 0.01) + Vector((0, 0, -0.03)))
bad2, seen2 = [], 0
for v in views:
    for tg in targets:
        d = (tg - v)
        if d.length < 1e-3:
            continue
        d.normalize()
        who, f, dist = first(v, d)
        if who is None:
            continue
        seen2 += 1
        if who == 'room' and room_bm.faces[f].material_index in outer:
            bad2.append((tuple(round(x, 2) for x in v), tuple(round(x, 2) for x in (v + d * dist))))
res['mouth_rays'] = seen2
res['mouth_rays_on_shell_outer_skin'] = len(bad2)
res['mouth_examples'] = bad2[:6]
# 3. behind: the walk ring's clear space along the cut (hw 0.8, floor 0 .. 2.2), from the socket to the exit
s0 = rep['sockets'][0]
sp = Vector(s0[:3])
sd = Vector((s0[3], s0[4], 0)).normalized()
side = Vector((sd.y, -sd.x, 0))
L = info['back_exit_m']
bad3 = []
for k in np.arange(0.0, L + 1.0, 0.5):
    o = sp + sd * float(k)
    for x in (-0.55, 0.0, 0.55):
        for z in (0.3, 1.1, 1.9):
            p = o + side * x + Vector((0, 0, z))
            for d, lim in ((side, 0.8 - x), (-side, 0.8 + x), (Vector((0, 0, 1)), 2.2 - z), (Vector((0, 0, -1)), z), (sd, 0.5)):
                h = ct.ray_cast(p, d, max(lim, 0.01))
                if h[0] is not None:
                    bad3.append((round(float(k), 1), round(x, 2), z, tuple(round(q, 2) for q in d)))
res['back_samples'] = int(len(np.arange(0.0, L + 1.0, 0.5)) * 9 * 5)
res['back_cliff_inside_ring'] = len(bad3)
res['back_examples'] = bad3[:6]
# 4. the stove pipe (optional 5th argument), placed as the room prefab places it: at the flue's foot, local +Y along the flue's run
args = sys.argv[sys.argv.index('--') + 1:]
if len(args) > 4:
    pipe_bm, _ = load(args[4], 'pipe')
    fl = [Vector(q) for q in cl['flue']]
    run = Vector((fl[-1].x - fl[0].x, fl[-1].y - fl[0].y, 0))
    run = run.normalized() if run.length > 0.05 else out
    yaw = math.atan2(-run.x, run.y)                 # rotation that takes +Y to run
    pipe_bm.transform(Matrix.Translation(fl[0]) @ Matrix.Rotation(yaw, 4, 'Z'))
    inside = [v.co.copy() for v in pipe_bm.verts if in_rock(v.co)]
    res['pipe_verts'] = len(pipe_bm.verts)
    res['pipe_verts_in_rock'] = len(inside)
    res['pipe_in_rock_examples'] = [tuple(round(x, 2) for x in q) for q in inside[:8]]
    top = max(pipe_bm.verts, key=lambda v: v.co.z).co
    res['pipe_top'] = [round(x, 2) for x in top]
print('CHECK', json.dumps(res))
