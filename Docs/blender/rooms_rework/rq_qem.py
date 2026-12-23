"""Seam-true edge-collapse decimation (half-edge: every vertex of a lower LOD is a vertex of LOD0, so UVs, atlas and normals stay
exact). Seam, material and chart borders collapse only along themselves, locked vertices never move, faces never turn over and
slivers are refused. Pure Python; ~1 ms per collapse."""
import heapq, math
import numpy as np


class Mesh:
    """co (n,3); F list of (a,b,c); key per corner (wedge key: chart, or a unique uv id); fcat per face (material*1000+chart)"""

    def __init__(s, co, faces, corner_key, locked, fweight=None):
        s.co = [tuple(map(float, c)) for c in co]
        s.F = [list(map(int, f)) for f in faces]
        s.K = [list(k) for k in corner_key]              # hashable per corner
        s.alive = [True] * len(s.F)
        s.vf = [set() for _ in s.co]
        for i, f in enumerate(s.F):
            for v in f:
                s.vf[v].add(i)
        s.locked = np.asarray(locked, bool)
        s.nf = len(s.F)
        fw = np.ones(len(s.F)) if fweight is None else fweight
        s.Q = np.zeros((len(s.co), 10))
        C = np.asarray(s.co)
        f_ = np.asarray(s.F)
        e1, e2 = C[f_[:, 1]] - C[f_[:, 0]], C[f_[:, 2]] - C[f_[:, 0]]
        n = np.cross(e1, e2)
        a = np.linalg.norm(n, axis=1)
        n = n / np.maximum(a, 1e-12)[:, None]
        d = -(n * C[f_[:, 0]]).sum(1)
        q = s._pl(n, d) * (a * 0.5 * fw)[:, None]
        for k in range(3):
            np.add.at(s.Q, f_[:, k], q)
        # borders: a plane through every seam / open edge, square to its faces, keeps its line
        for e, (fs, seam) in s.edges().items():
            if seam:
                p, r = C[e[0]], C[e[1]]
                t = r - p
                L = np.linalg.norm(t)
                if L < 1e-9:
                    continue
                for i in fs[:2]:
                    m = np.cross(t / L, n[i])
                    qq = s._pl(m[None], np.array([-(m * p).sum()]))[0] * L * L * 0.6
                    s.Q[e[0]] += qq
                    s.Q[e[1]] += qq
        s.Q = [tuple(x) for x in s.Q]

    @staticmethod
    def _pl(n, d):
        x, y, z = n[:, 0], n[:, 1], n[:, 2]
        return np.stack([x * x, x * y, x * z, x * d, y * y, y * z, y * d, z * z, z * d, d * d], 1)

    def key(s, f, v):
        return s.K[f][s.F[f].index(v)]

    def edges(s):
        E = {}
        for i, f in enumerate(s.F):
            if not s.alive[i]:
                continue
            for k in range(3):
                a, b = f[k], f[(k + 1) % 3]
                E.setdefault((a, b) if a < b else (b, a), []).append(i)
        out = {}
        for e, fs in E.items():
            seam = len(fs) != 2 or s.key(fs[0], e[0]) != s.key(fs[1], e[0]) or s.key(fs[0], e[1]) != s.key(fs[1], e[1])
            out[e] = (fs, seam)
        return out

    def err(s, u, v):
        x, y, z = s.co[v]
        a, b = s.Q[u], s.Q[v]
        q = [a[i] + b[i] for i in range(10)]
        return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y
                + q[7] * z * z + 2 * q[8] * z + q[9])

    def try_collapse(s, u, v, flip=0.35, qual=0.12):
        """can u go onto v? returns None or (cost, {face: key at v})"""
        if s.locked[u]:
            return None
        fu, fv = s.vf[u], s.vf[v]
        shared = fu & fv
        if not shared or len(shared) > 2:
            return None
        nu, nv = set(), set()
        for f in fu:
            nu.update(s.F[f])
        for f in fv:
            nv.update(s.F[f])
        if len((nu & nv) - {u, v}) != len(shared):
            return None
        # wedges at u: each group needs a face on the edge that tells its key at v
        m = {}
        for f in shared:
            ku, kv = s.key(f, u), s.key(f, v)
            if m.setdefault(ku, kv) != kv:
                return None
        keys = {s.key(f, u) for f in fu}
        if keys != set(m):
            return None
        if len(shared) == 1 and len(fu) != 1:                # open edge: only along the border
            pass
        elif len(shared) == 2:
            # u on an open border may not leave it through the inside
            cnt = {}
            for f in fu:
                for w in s.F[f]:
                    if w != u:
                        cnt[w] = cnt.get(w, 0) + 1
            if any(c == 1 for c in cnt.values()):
                return None
        pv = s.co[v]
        worst = 1.0
        for f in fu:
            if f in shared:
                continue
            a, b, c = s.F[f]
            P = [s.co[a], s.co[b], s.co[c]]
            i = 0 if a == u else 1 if b == u else 2
            n0 = _cr(P)
            P[i] = pv
            n1 = _cr(P)
            l0, l1 = math.sqrt(_d(n0, n0)), math.sqrt(_d(n1, n1))
            if l1 < 1e-9:
                return None
            if l0 > 1e-9 and _d(n0, n1) < flip * l0 * l1:
                return None
            el = sum((P[k][j] - P[(k + 1) % 3][j]) ** 2 for k in range(3) for j in range(3))
            ql = 3.4641 * l1 / el                            # 1 = equilateral
            if l0 > 1e-9:
                P[i] = s.co[u]
                q0 = 3.4641 * l0 / sum((P[k][j] - P[(k + 1) % 3][j]) ** 2 for k in range(3) for j in range(3))
            else:
                q0 = 0
            if ql < qual and ql < q0:
                return None
            worst = min(worst, ql)
        L2 = sum((s.co[u][j] - pv[j]) ** 2 for j in range(3))
        c = max(s.err(u, v), 0.0) + 1e-6 * L2 * L2 / 0.01
        return c * (1.0 + 0.5 * (1 - worst) ** 2 * 4), m

    def run(s, target, log=None, flip=0.35, qual=0.12, max_err=None):
        ver = [0] * len(s.co)
        H = []

        def push(u):
            if s.locked[u] or not s.vf[u]:
                return
            best = None
            nb = {w for f in s.vf[u] for w in s.F[f]} - {u}
            for v in nb:
                r = s.try_collapse(u, v, flip, qual)
                if r and (best is None or r[0] < best[0]):
                    best = (r[0], v)
            if best:
                heapq.heappush(H, (best[0], u, best[1], ver[u]))
        for u in range(len(s.co)):
            push(u)
        while H and s.nf > target:
            c, u, v, k = heapq.heappop(H)
            if k != ver[u] or not s.vf[u] or not s.vf[v]:
                continue
            if max_err is not None and c > max_err:
                break
            r = s.try_collapse(u, v, flip, qual)
            if r is None:
                ver[u] += 1
                push(u)
                continue
            if r[0] > c * 1.0001 + 1e-12:
                ver[u] += 1
                heapq.heappush(H, (r[0], u, v, ver[u]))
                continue
            m = r[1]
            for f in list(s.vf[u]):
                if v in s.F[f]:
                    s.alive[f] = False
                    s.nf -= 1
                    for w in s.F[f]:
                        s.vf[w].discard(f)
                else:
                    i = s.F[f].index(u)
                    s.K[f][i] = m[s.K[f][i]]
                    s.F[f][i] = v
                    s.vf[v].add(f)
            s.vf[u] = set()
            s.Q[v] = tuple(a + b for a, b in zip(s.Q[u], s.Q[v]))
            nb = {w for f in s.vf[v] for w in s.F[f]}
            for w in nb:
                ver[w] += 1
                push(w)
        if log:
            log('qem: %d faces (target %d)' % (s.nf, target))
        return s.nf

    def out(s):
        ids = [i for i in range(len(s.F)) if s.alive[i]]
        return ids, [s.F[i] for i in ids], [s.K[i] for i in ids]


def _cr(P):
    a, b, c = P
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    return (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)


def _d(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
