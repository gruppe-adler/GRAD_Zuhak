"""Light cover of a compound: every indoor surface must lie inside a probe volume by a margin, or it gets daylight (bright arches, dotted lines at joints).
  blender --factory-startup -b --python-exit-code 1 --python ch_cover.py -- <id>      volumes: BOXVOL_ of the FBX"""
import bpy, os, sys
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, HERE)
from ch_layout import *
ID = sys.argv[sys.argv.index('--') + 1]; H = HOUSES[ID]; N = PREFIX + ID; MARG = 0.015
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.expanduser('~'), 'Documents', STAGE, 'build', N, N + '.fbx'))
PL = []
for o in bpy.data.objects:
    if o.name.startswith('BOXVOL'): m = o.matrix_world; r = m.to_3x3(); PL.append((o.name, np.array([(r @ p.normal).normalized()[:] for p in o.data.polygons]), np.array([(r @ p.normal).normalized().dot(m @ p.center) for p in o.data.polygons])))
for L in (0, 2):
    ob = bpy.data.objects['%s_LOD%d' % (N, L)]; mw = np.array(ob.matrix_world); me = ob.data; V = np.array([v.co[:] for v in me.vertices]) @ mw[:3, :3].T + mw[:3, 3]; F = np.array([p.vertices[:] for p in me.polygons]); nm = [m.name.split('.')[0].replace(N + '_', '') for m in me.materials]; M = np.array([nm[p.material_index] for p in me.polygons])
    T = BVHTree.FromPolygons(V.tolist(), F.tolist()); X = V[F]; n = np.cross(X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]); A = np.linalg.norm(n, axis=1) / 2; n /= np.maximum(2 * A, 1e-12)[:, None]
    # what a person indoors can see: hit by rays from the rooms, passages and the stair
    seen = np.zeros(len(F), bool); who = {}; rs = np.random.RandomState(3); D = rs.normal(size=(2500, 3)); D /= np.linalg.norm(D, axis=1)[:, None]; eyes = []
    for r in H['rooms'].values():
        if r[6] != 'porch': eyes += [(r[0] + (r[1] - r[0]) * a, r[2] + (r[3] - r[2]) * b, r[4] + 1.4) for a, b in ((.25, .3), (.75, .7), (.3, .75), (.7, .25))]
    eyes += [(o[0], o[1], o[5] + 1.4) for o in H['openings'] if o[6] == 'pass']; s = H['stairs'][0]; eyes += [(s['start'][0] + s['dir'][0] * i * s['run'], s['start'][1] + s['dir'][1] * i * s['run'], s['z'] - i * s['rise'] + 1.4) for i in range(-1, s['n'] + 1, 3)]
    for e in eyes:
        for d in D:
            h, _, i, _ = T.ray_cast(Vector(e), Vector(d))
            if h and not seen[i]: seen[i] = True; who[i] = e
    use = seen & np.isin(M, ('Inside', 'Cellar', 'ClayCompound_Wood', 'ClayCompound_Mat', 'TT_Ground')) & (A < 2)
    idx = np.where(use)[0]; B = np.array([(0.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (1 / 3, 1 / 3, 1 / 3), (.45, .45, .1), (.45, .1, .45), (.1, .45, .45)]); P = np.einsum('bk,fkc->fbc', B, X[idx]); best = np.full(P.shape[:2], 9.0)
    for _, q, d in PL: best = np.minimum(best, (P @ q.T - d).max(2))
    bad = best > -MARG
    out = np.zeros(P.shape[:2], bool)                             # really outdoors: the outer part of door and window reveals, beam ends in front of the wall, what is seen through a door
    for o in H['openings']:
        if o[6] == 'pass': continue
        q = P - np.array([o[0], o[1], o[5]]); a = q[..., 0] * o[2][0] + q[..., 1] * o[2][1]; l = np.abs(-q[..., 0] * o[2][1] + q[..., 1] * o[2][0]); out |= (a > (0.12 if o[6] == 'door' else 0.0)) & (a < 1.2) & (l < o[3] / 2 + 0.45) & (q[..., 2] > -0.45) & (q[..., 2] < o[4] + 0.5)
    if 'skylight' in H: kx, ky, kh = H['skylight']; out |= (np.maximum(np.abs(P[..., 0] - kx), np.abs(P[..., 1] - ky)) < kh + 0.4) & (P[..., 2] > 3.2)
    for r in H['rooms'].values():
        if r[6] == 'porch': out |= (P[..., 0] > r[0] - 0.5) & (P[..., 0] < r[1] + 0.5) & (P[..., 1] > r[2] - 0.5) & (P[..., 1] < r[3] + 0.5) & (P[..., 2] < 3)
    out |= ((M[idx] == 'Cellar') & (A[idx] > 0.3))[:, None]          # the buried hull, seen through an open door where the ground will be
    ib = np.zeros(P.shape[:2], bool)
    for b in H['bodies']: ib |= (P[..., 0] > b[0] + 0.12) & (P[..., 0] < b[1] - 0.12) & (P[..., 1] > b[2] + 0.12) & (P[..., 1] < b[3] - 0.12)
    wood = np.isin(M[idx], ('ClayCompound_Wood', 'ClayCompound_Mat'))[:, None]; bad &= ~out & (ib | ~wood) & (M[idx] != 'TT_Ground')[:, None]
    clay_ = np.isin(M[idx], ('Inside', 'Cellar'))
    ar = (bad.mean(1) * A[idx]); o = np.argsort(-ar * (0.01 + clay_)); print('COVER', ID, 'LOD%d' % L, 'clay %.3f' % ar[clay_].sum(), 'seen indoors %.0f m2, without a volume %.3f m2' % (A[idx].sum(), ar.sum()), [(M[idx][k][:7], np.round(X[idx][k].mean(0), 2).tolist(), round(float(best[k].max()), 3), round(float(ar[k]), 3), 'from', np.round(who[idx[k]], 1).tolist()) for k in o[:40 if os.environ.get('CH_LIST') else 7] if ar[k] > 0])
    if L: continue
    # the other way round: what is seen from outside must not lie in a volume, or it is black in the sun. Rays from a sphere of points round the house
    b0 = np.min([b[:5:2] for b in [(c[0], 0, c[2], 0, FLOOR_C) for c in H['bodies']]], 0); X0, X1, Y0, Y1 = min(b[0] for b in H['bodies']), max(b[1] for b in H['bodies']), min(b[2] for b in H['bodies']), max(b[3] for b in H['bodies']); mid = np.array([(X0 + X1) / 2, (Y0 + Y1) / 2, 0.5]); vis = {}; low = -ZO if ZO else -0.25
    for _ in range(260000):
        e = rs.normal(size=3); e[2] = abs(e[2]) * 0.8; e /= np.linalg.norm(e); e = mid + e * 22; q = np.array([rs.uniform(X0 - 0.6, X1 + 0.6), rs.uniform(Y0 - 0.6, Y1 + 0.6), rs.uniform(low, 6.5)]); h, _, i, _ = T.ray_cast(Vector(e), Vector(q - e).normalized())
        if h and h.z > low: vis.setdefault(i, []).append(h[:])
    Q = np.array([p for v in vis.values() for p in v]); QI = np.array([i for i, v in vis.items() for _ in v]); inn = np.zeros(len(Q), bool)
    for nm_, q, d in PL: inn |= (Q @ q.T - d).max(1) < -0.002
    ok = np.zeros(len(Q), bool)                                   # through a door, a gate, a window or the skylight one does look indoors
    for o in H['openings']:
        if o[6] == 'pass': continue
        p = Q - np.array([o[0], o[1], o[5]]); a = p[:, 0] * o[2][0] + p[:, 1] * o[2][1]; l = np.abs(-p[:, 0] * o[2][1] + p[:, 1] * o[2][0]); ok |= (a < 0.16) & (a > -0.6) & (l < o[3] / 2 + 0.30) & (p[:, 2] > -0.2) & (p[:, 2] < o[4] + 0.2)
    ok |= (M[QI] == 'Inside') | (M[QI] == 'Cellar') | (M[QI] == 'ClayCompound_Mat')
    if 'skylight' in H: ok |= np.maximum(np.abs(Q[:, 0] - kx), np.abs(Q[:, 1] - ky)) < kh + 0.05
    w_ = inn & ~ok; print('OUTSIDE', ID, 'points', len(Q), 'in a volume', int(w_.sum()), 'about %.3f m2' % (w_.mean() * A[list(vis)].sum()), [(M[QI[k]][:8], np.round(Q[k], 2).tolist(), [n for n, q, d in PL if (q @ Q[k] - d).max() < -0.002]) for k in np.flatnonzero(w_)[:: max(1, int(w_.sum()) // 6)]])
