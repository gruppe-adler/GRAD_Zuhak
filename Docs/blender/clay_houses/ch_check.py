"""Checks a staged compound FBX by rays (about a minute).  blender --factory-startup -b --python-exit-code 1 --python ch_check.py -- <id>"""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
ID = sys.argv[sys.argv.index('--') + 1]; H = HOUSES[ID]; N = PREFIX + ID
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', N, N + '.fbx')); O = {o.name: o for o in bpy.data.objects}; R = {}


def tree(o, skip=()):
    me = o.data; mw = o.matrix_world; V = [mw @ v.co for v in me.vertices]; nm = [m.name.split('.')[0] if m else '' for m in me.materials]; ps = [p for p in me.polygons if not any(s in nm[p.material_index] for s in skip)]
    return BVHTree.FromPolygons(V, [tuple(p.vertices) for p in ps]), [nm[p.material_index] for p in ps]


rs = np.random.RandomState(1); D = rs.normal(size=(1500, 3)); D /= np.linalg.norm(D, axis=1)[:, None]
pts = {}
for n, r in H['rooms'].items():
    if r[6] == 'porch': continue
    for k, (fx, fy) in enumerate(((.5, .5), (.25, .3), (.75, .7), (.3, .75))): pts['%s%d' % (n, k)] = (r[0] + (r[1] - r[0]) * fx, r[2] + (r[3] - r[2]) * fy, r[4] + 1.35)
sx, sy, sd = H['socket']; ups = [o for o in H['openings'] if o[6] != 'pass']; R_TOP = max(b[4] for b in H['bodies'])
for L in range(4):
    t, m = tree(O['%s_LOD%d' % (N, L)]); esc, back, bad = 0, 0, []
    for n, p in pts.items():
        p = Vector(p)
        if t.find_nearest(p)[3] < 0.12: continue
        up, nr, _, _ = t.ray_cast(p, Vector((0, 0, 1)))
        if up is None or nr.z > 0: bad.append(n + ':start in clay'); continue
        for d in D:
            d = Vector(d); h, nr, i, s = t.ray_cast(p, d)
            if h is None:
                # through a door, a window or the tunnel is fine
                ok = False
                for o in ups + ([] if H.get('closed') else [(sx, sy, sd, 1.62, 2.22, FLOOR_C, 'tunnel')]):
                    k = d.x * o[2][0] + d.y * o[2][1]
                    if abs(k) < 1e-6: continue
                    s = ((o[0] - p.x) * o[2][0] + (o[1] - p.y) * o[2][1]) / k; q = p + d * s; u = abs((q.x - o[0]) * -o[2][1] + (q.y - o[1]) * o[2][0]); ok |= s > 0 and u < o[3] / 2 + 0.28 and o[5] - 0.25 < q.z < o[5] + o[4] + 0.25
                if 'skylight' in H and d.z > 0: kx, ky, kh = H['skylight']; q = p + d * ((R_TOP - p.z) / d.z); ok |= max(abs(q.x - kx), abs(q.y - ky)) < kh + 0.3
                if not ok: esc += 1; bad.append('%s escapes %s' % (n, [round(x, 2) for x in d]))
            elif nr.dot(d) > 0.05 and m[i] != 'ClayCompound_Mat': back += 1; bad.append('%s back %s %s' % (n, m[i], [round(x, 1) for x in h]))
    R['LOD%d' % L] = dict(escapes=esc, back=back, first=bad[:5])
t, m = tree(O['UTM_%s_Clay' % N]); W = []
for o in H['openings']:                                          # clear width at knee, hip and shoulder; clear height
    if o[6] == 'win': continue
    c, q = Vector((o[0], o[1], 0)), Vector((-o[2][1], o[2][0], 0)); w = 9; hh = 9
    for f in (-0.2, 0, 0.2):
        b = c + Vector((*o[2], 0)) * f
        for z in (0.5, 0.95, 1.4): a = b + Vector((0, 0, o[5] + z)); w = min(w, sum((t.ray_cast(a, s * q)[3] or 9) for s in (1, -1)))
        a = b + Vector((0, 0, o[5] + 0.6)); hh = min(hh, (t.ray_cast(a, Vector((0, 0, 1)))[3] or 9) + (t.ray_cast(a, Vector((0, 0, -1)))[3] or 9))
    W.append((o[6], round(w, 2), round(hh, 2)))
R['door_pass_width_height'] = W
s = H['stairs'][0]; q = Vector((-s['dir'][1], s['dir'][0], 0)); st = []; pv = None; rise = []
seen, _ = tree(O[N + '_LOD0'])                                  # matting and poles count too, not only the clay
for i in range(-2, s['n'] * 4 + (0 if s.get('solid') else 4)):          # solid flights of the terrace houses end at a wall
    p = Vector((s['start'][0] + s['dir'][0] * i * s['run'] / 4, s['start'][1] + s['dir'][1] * i * s['run'] / 4, 0)); z = s['z'] - max(0, min(s['n'], i / 4)) * s['rise'] + 0.7; dn = t.ray_cast(p + Vector((0, 0, z)), Vector((0, 0, -1)))[3]; fl = z - (dn or 9)
    up = min((t.ray_cast(p + q * u + Vector((0, 0, z)), Vector((0, 0, 1)))[3] or 9) for u in (-0.2, 0, 0.2)); up = min([up] + [(seen.ray_cast(p + q * u + Vector((0, 0, z + 0.1)), Vector((0, 0, 1)))[3] or 9) + 0.1 for u in (-0.2, 0, 0.2)]); wd = sum((t.ray_cast(p + Vector((0, 0, z + e)), v * q)[3] or 9) for v in (1, -1) for e in (0.2,)); st.append((up + (dn or 9), wd)); rise.append(fl)
R['stairs'] = dict(head_min=round(min(a for a, _ in st), 2), width_min=round(min(b for _, b in st), 2), biggest_step=round(max(abs(a - b) for a, b in zip(rise, rise[1:])), 3), ends_at=round(rise[-1], 2))
# over the roofs: up the outer stair, then the walk; ground under the feet, room for head and shoulders
s = H['stairs'][1] if 'landing' in H else {'start': H['walk'][0][:2], 'dir': (1, 0)}; way = s.get('foot') or [(s['start'][k] - s['dir'][k] * 0.6) for k in (0, 1)]; pts_ = list(H['walk']) if 'landing' not in H else [(*way, 0.3)] + ([(*s['start'], 0.2)] if 'foot' in s else []) + [(*[s['start'][k] + s['dir'][k] * (s['n'] * s['run'] + 0.35) for k in (0, 1)], H['landing'][4])] + list(H['walk']); z = None; rf = dict(steepest_step=0, head_min=9, side_min=9, gaps=[])
tw, _ = tree(O['UTM_%s_Wood' % N])
for (ax, ay, az), (bx, by, bz) in zip(pts_, pts_[1:]):
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.06)); q = Vector((-(by - ay), bx - ax, 0)).normalized()
    for i in range(n + 1):
        f = i / n; p = Vector((ax + (bx - ax) * f, ay + (by - ay) * f, 0)); ref = z if z is not None else pts_[0][2] if 'landing' not in H else 0.0; h = [t.ray_cast(p + Vector((0, 0, ref + 0.65)), Vector((0, 0, -1)), 1.6)[0]]
        fz = h[0].z if h[0] else (0.0 if ref < 0.3 else None)
        if fz is None: rf['gaps'].append([round(p.x, 1), round(p.y, 1), round(ref, 1)]); continue
        if z is not None: st_ = abs(fz - z); (st_ > rf['steepest_step']) and rf.update(steepest_step=round(st_, 2), at=[round(p.x, 1), round(p.y, 1), round(fz, 2)])
        z = fz
        for T_ in (t, tw):
            u = T_.ray_cast(p + Vector((0, 0, fz + 0.3)), Vector((0, 0, 1)), 3); hd = u[3] + 0.3 if u[0] else 3; hd < rf['head_min'] and rf.update(head_min=round(hd, 2), head_at=[round(p.x, 1), round(p.y, 1)])
            for e in (0.5, 1.2):
                w_ = min((T_.ray_cast(p + Vector((0, 0, fz + e)), v * q, 2)[3] or 2) for v in (1, -1)); w_ < rf['side_min'] and rf.update(side_min=round(w_, 2), side_at=[round(p.x, 1), round(p.y, 1)])
    if abs((z if z is not None else 9) - bz) > 0.25: rf['gaps'].append('at %s z %.2f, planned %.2f' % ((round(bx, 1), round(by, 1)), z, bz))
rf['gaps'] = rf['gaps'][:8]; R['roof_walk'] = rf
# box volumes against surfaces
lod = O[N + '_LOD0']; me = lod.data; mw = lod.matrix_world; nm = [x.name.split('.')[0] for x in me.materials]; C = np.array([(mw @ p.center)[:] for p in me.polygons]); M = np.array([nm[p.material_index].replace(N + '_', '') for p in me.polygons]); A = np.array([p.area for p in me.polygons]); inn = np.zeros(len(C), bool)
for n, o in O.items():
    if n.startswith('BOXVOL'): mo = o.matrix_world; inn |= np.all([((C - np.array(mo @ p.center)) @ np.array((mo.to_3x3() @ p.normal).normalized())) < 0 for p in o.data.polygons], axis=0)      # the real convex solid
out = (M == 'Outside'); ins = (M == 'Inside')
R['volumes'] = dict(outside_faces_in_a_volume_m2=round(float(A[out & inn].sum()), 2), inside_not_covered_m2=round(float(A[ins & ~inn].sum()), 2), inside_m2=round(float(A[ins].sum()), 1), roof_side_m2=round(float(A[out & inn & (C[:, 2] > 2.75)].sum()), 2), where_out=np.round(C[out & inn][np.argsort(-A[out & inn])[:4]], 1).tolist(), where_in=np.round(C[ins & ~inn][np.argsort(-A[ins & ~inn])[:6]], 1).tolist())
P = [o for n, o in O.items() if n.startswith('PRT_')]; bt, _ = tree(O['BSP_01']); R['portals'] = dict(n=len(P), open=sum(bt.ray_cast(o.matrix_world @ o.data.polygons[0].center, -(o.matrix_world.to_3x3() @ o.data.polygons[0].normal).normalized(), 0.6)[0] is None for o in P))
R['objects'] = sorted({n.rstrip('0123456789') for n in O})
print('CHECK', ID, json.dumps(R, indent=0).replace('\n', ' '))
