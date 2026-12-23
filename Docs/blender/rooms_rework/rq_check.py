"""Short checks of a rebuilt room (rq_build.py) against the installed one, every LOD and the collider:
  holes / back   rays from the room's air: leave the model other than through an opening / hit a face from behind
  creases        share of inside edge length bent over 45 deg, slivers (triangles thinner than 1:15), as seen from the air (visible faces)
  ring_mm        largest distance of the installed model's opening (joint plane, 0.8 x 2.2 m profile + 3 cm) to the mesh
  headroom       0.25 m grid: spots that had 2.0 m or more and lost it; width of the doorways at 1.0 m
  walls          how far the collider's walls moved against the installed ones (nearest distance, p50 / p95 / max)
  sections       triangles per material slot (must stay under 65k)
  blender --factory-startup -b --python-exit-code 1 --python rq_check.py -- <room> <old.fbx> <new.fbx>"""
import bpy, json, math, os, sys, random
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOM, OLD, NEW = sys.argv[sys.argv.index('--') + 1:][:3]
Z = Vector((0, 0, 1))


def load(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=p)
    D, S = {}, []
    for o in bpy.data.objects:
        if o.type == 'EMPTY' and o.name.split('.')[0].isdigit():
            u = o.matrix_world.to_3x3() @ Z; u.z = 0
            S.append((o.name, o.matrix_world.translation.copy(), u.normalized()))
        elif o.type == 'MESH':
            me = o.data
            co = np.array([(o.matrix_world @ v.co)[:] for v in me.vertices]); F = np.array([p.vertices[:] for p in me.polygons])
            m = [me.materials[p.material_index].name.split('.')[0] for p in me.polygons]
            D[o.name] = (co, F, np.array(m), BVHTree.FromPolygons([Vector(c) for c in co], F.tolist()))
    return D, sorted(S, key=lambda x: x[0])


def eyes(D, S):
    co, F, m, t = D
    lo, hi = co.min(0), co.max(0)
    E = []
    for x in np.arange(lo[0] + .2, hi[0], .45):
        for y in np.arange(lo[1] + .2, hi[1], .45):
            for z in (.4, 1.0, 1.6, 2.1):
                p = Vector((x, y, z))
                if any((p - sp).dot(u) > -0.25 for _, sp, u in S):
                    continue
                ok = 0
                for d in (Z, -Z, Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))):
                    h = t.ray_cast(p, d, 30)
                    if h[0] is None:
                        continue
                    if h[1].dot(d) > 0 or (h[0] - p).length < .15:
                        ok = -9; break
                    ok += 1
                if ok >= 4:
                    E.append(p)
    # only the air that hangs together with the doorways (not the dead space behind the walls)
    seen = [sp - u * 0.7 for _, sp, u in S]
    left = E
    while left:
        new = [p for p in left if any((p - q).length < 2.5 and t.ray_cast(q, (p - q).normalized(), (p - q).length)[0] is None for q in seen[-400:])]
        if not new:
            break
        seen += new
        ids = {id(p) for p in new}
        left = [p for p in left if id(p) not in ids]
    return seen[len(S):]


def thru(o, d, S):
    for _, sp, u in S:
        dn = d.dot(u)
        if dn > 0.02:
            t = (sp - o).dot(u) / dn
            q = o + d * t - sp
            if t > 0 and math.hypot(q.x, q.y) < 1.05 and -1.25 < q.z < 1.45:
                return True
    return False


def rays(D, E, S, n=60):
    rg = random.Random(4)
    co, F, m, t = D
    h_ = b_ = 0; ex = []; vis = set()
    for e in E:
        for _ in range(n):
            d = Vector((rg.gauss(0, 1), rg.gauss(0, 1), rg.gauss(0, 1))).normalized()
            h = t.ray_cast(e, d, 60)
            if h[0] is None:
                if not thru(e, d, S):
                    h_ += 1; ex.append(('hole', [round(x, 2) for x in e], [round(x, 2) for x in d]))
            else:
                vis.add(h[2])
                if h[1].dot(d) > 0:
                    b_ += 1; ex.append(('back', [round(x, 2) for x in h[0]]))
    return dict(rays=len(E) * n, holes=h_, back=b_, examples=ex[:6]), vis


def creases(D, vis):
    co, F, m, t = D
    fn = np.cross(co[F[:, 1]] - co[F[:, 0]], co[F[:, 2]] - co[F[:, 0]])
    a = np.linalg.norm(fn, axis=1); fn = fn / np.maximum(a, 1e-12)[:, None]
    e = {}
    for i in vis:
        for k in range(3):
            p, q = F[i][k], F[i][(k + 1) % 3]
            e.setdefault((min(p, q), max(p, q)), []).append(i)
    tot = sharp = 0.0; hard = 0.0
    for (p, q), fs in e.items():
        if len(fs) == 2:
            L = np.linalg.norm(co[p] - co[q]); tot += L
            c = fn[fs[0]] @ fn[fs[1]]
            sharp += L * (c < math.cos(math.radians(45))); hard += L * (c < 0)
    v = np.array(sorted(vis))
    P = co[F[v]]
    lm = np.max([np.linalg.norm(P[:, k] - P[:, (k + 1) % 3], axis=1) for k in range(3)], 0)
    thin = (a[v] / np.maximum(lm, 1e-9) ** 2) < 1 / 15
    return dict(visible=len(v), sharp_edge_m=round(sharp, 1), folded_edge_m=round(hard, 2), slivers=int(thin.sum()), sliver_area_pct=round(100 * a[v][thin].sum() / a[v].sum(), 2))


o, so = load(OLD)
n, sn = load(NEW)
R = dict(room=ROOM)
R['sockets_same'] = len(so) == len(sn) and all(a[0] == b[0] and (a[1] - b[1]).length < 1e-4 and (a[2] - b[2]).length < 1e-4 for a, b in zip(so, sn))
L0 = ROOM + '_LOD0'
Eo, En = eyes(o[L0], so), eyes(n[L0], sn)
R['eyes'] = [len(Eo), len(En)]
R['tris_old'] = {k: len(v[1]) for k, v in sorted(o.items())}
R['tris'] = {k: {m: int((v[2] == m).sum()) for m in set(v[2])} | {'all': len(v[1])} for k, v in sorted(n.items())}
R['old'], vo = rays(o[L0], Eo, so)
R['old']['creases'] = creases(o[L0], vo)
co = o[L0][0]
par = list(range(len(co)))                                   # the joint parts only, not the old room shell (largest loose part)


def fd(x):
    while par[x] != x:
        par[x] = par[par[x]]; x = par[x]
    return x


for f in o[L0][1]:
    a_, b_, c_ = fd(f[0]), fd(f[1]), fd(f[2]); par[b_] = a_; par[fd(c_)] = a_
rt = np.array([fd(i) for i in range(len(co))])
ids_, cn_ = np.unique(np.array([rt[f[0]] for f in o[L0][1]]), return_counts=True)
co = co[rt != ids_[cn_.argmax()]]
ring = []
for _, sp, u in so:
    t = (co - np.array(sp)) @ np.array(u); lat = np.abs((co - np.array(sp)) @ np.array([-u.y, u.x, 0]))
    ring.append(co[(np.abs(t) < 0.02) & (lat < 0.83) & (co[:, 2] < 2.23) & (co[:, 2] > -0.03)])
ring = np.concatenate(ring)
R['old_ring_mm'] = {k: round(max(o[k][3].find_nearest(Vector(p))[3] for p in ring) * 1000, 1) for k in sorted(o)}
R['old_lods'] = {k: {q: w for q, w in rays(o[k], Eo, so, 25)[0].items() if q != 'examples'} for k in sorted(o) if k != L0}
for k in sorted(n):
    r, v = rays(n[k], En, sn)
    if k == L0:
        r['creases'] = creases(n[k], v)
    d = [n[k][3].find_nearest(Vector(p))[3] for p in ring]
    r['ring_worst_at'] = [round(float(x), 2) for x in ring[int(np.argmax(d))]]
    r['ring_mm'] = round(max(d) * 1000, 2)
    R[k] = r


def head(t):
    H = {}
    for i in range(-24, 25):
        for j in range(-24, 25):
            p = Vector((i * .25, j * .25, 1.0))
            a, b = t.ray_cast(p, Z, 6), t.ray_cast(p, -Z, 3)
            if a[0] and b[0] and a[1].z < 0 and b[1].z > 0:
                H[(i, j)] = a[0].z - b[0].z
    return H


Ho, Hn = head(o[L0][3]), head(n['UTM_' + ROOM][3])
lost = [(i * .25, j * .25, round(Ho[i, j], 2), round(Hn[i, j], 2)) for i, j in Ho if (i, j) in Hn and Ho[i, j] >= 2 > Hn[i, j]]
R['headroom'] = dict(standing_old=sum(h >= 2 for h in Ho.values()), standing_new=sum(h >= 2 for h in Hn.values()), lost=len(lost), lost_at=lost[:12])
W = []
for _, sp, u in sn:
    lat = Vector((-u.y, u.x, 0)); w = []
    for T in (o[L0][3], n['UTM_' + ROOM][3]):
        b = 9
        for s in (0.1, 0.4, 0.7, 1.0, 1.2):
            for z in (0.6, 1.2, 1.7):
                p = sp - u * s; p = Vector((p.x, p.y, z))
                a, c = T.ray_cast(p, lat, 5), T.ray_cast(p, -lat, 5)
                if a[0] and c[0]:
                    b = min(b, (a[0] - c[0]).length)
        w.append(round(b, 3))
    W.append(w)
R['doorway_width_old_new'] = W
co, F, m, t = n['UTM_' + ROOM]
_, vis = rays(n['UTM_' + ROOM], En, sn, 20)
d = np.array([o[L0][3].find_nearest(Vector(co[F[i]].mean(0)))[3] for i in vis]) * 1000
R['wall_move_mm_p50_p95_max'] = [round(float(x)) for x in (np.median(d), np.percentile(d, 95), d.max())]
json.dump(R, open(os.path.splitext(NEW)[0] + '_rqcheck.json', 'w'), indent=1)
print('RQ', json.dumps(R), flush=True)
