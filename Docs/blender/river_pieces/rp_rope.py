"""Ropes of the river pieces: the simulated ones of the wells (../wells/we_rope.py: tension, stiffness, contact with the real wood, real knots) on the poles and boards of ch_wood.Wood."""
import math, os, sys
import numpy as np
from mathutils import Vector
from mathutils.geometry import convex_hull_2d
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, '..', 'wells')]
from we_rope import Ropes, TAU, eased, reef, settle, spaced, tree, unit


class Rigging(Ropes):
    """ropes round what stands in the Wood w"""
    def __init__(s, w): s.w, s.r, s.lines = w, w.r, []
    v, f, m, t = [property(lambda s, k=k: getattr(s.w, k)) for k in 'vfmt']

    def shell(s, near, low):
        """what the rope touches; the boards low..high count as their common hull: where boards overlap a rope cannot tell inside from outside"""
        import bmesh
        P = np.unique(np.round(np.array([s.v[i] for f in s.f[low[0]:low[1]] for i in f]), 5), axis=0); b = bmesh.new(); [b.verts.new(p) for p in P]; bmesh.ops.convex_hull(b, input=list(b.verts)); bmesh.ops.triangulate(b, faces=list(b.faces)); bmesh.ops.recalc_face_normals(b, faces=list(b.faces)); b.verts.index_update()
        v = [tuple(x.co) for x in b.verts]; f = [[x.index for x in q.verts] for q in b.faces]; b.free(); n = len(s.v); rest = [q for i, q in enumerate(s.f) if not low[0] <= i < low[1]]
        return tree(list(s.v) + v, rest + [[n + i for i in q] for q in f], near)

    def sling(s, c, beam, low, u, w, out, r=0.0045, tails=(0.07, 0.10), rounds=1, lean=1.05):
        """hangs a long thing under a beam that crosses it: under the thing and over the beam, on both diagonals, pulled tight, a reef knot on the upper outer side of the beam
        (out = which side that is, lean = how far it sits from the top).
        beam, low = (first, last) face of the two in w; u, w = their directions; c = a point between them"""
        c, u, w = np.array(c, float), unit(u), unit(w); w = w if w @ u >= 0 else -w; e = np.array([0, 0, 1.0]); out = unit(out); g = 1 if w @ out > 0 else -1; V = np.array(s.v); line = []
        T = V[np.concatenate([np.array(s.f[a:b]) for a, b in (beam, low)])]; T = T[np.linalg.norm(T.mean(1) - c, axis=1) < 1.6] - c
        for sg in (1, -1):                                     # start: loose turns on the hull of both, one on top of the other
            t0 = unit(u + w * sg); n = np.cross(e, t0); d = T @ n; X = []
            for i, j in ((0, 1), (1, 2), (2, 0)): m = d[:, i] * d[:, j] < 0; f = (d[m, i] / (d[m, i] - d[m, j]))[:, None]; X.append(T[m, i] + (T[m, j] - T[m, i]) * f)
            X = np.concatenate(X); xy = np.c_[X @ e, X @ t0]; xy = xy[(np.abs(xy[:, 0]) < 0.30) & (np.abs(xy[:, 1]) < 0.17)]; xy = xy[convex_hull_2d([tuple(p) for p in xy])]; m_ = xy.mean(0); lift = r * (1.6 if sg == 1 else 4.0)
            a0, a1 = (g * lean, TAU * (rounds + 0.5) - 0.25) if sg == 1 else (math.pi + 0.25, TAU * (rounds + 1) - g * lean); A = np.arange(a0, a1, 0.06); D = np.c_[np.cos(A), np.sin(A)]; h = (xy @ D.T).max(0) - m_ @ D.T; dh = np.gradient(h, A)
            Y = m_ + D * (h + lift)[:, None] + np.c_[-D[:, 1], D[:, 0]] * dh[:, None]; off = ((A - a0) / (a1 - a0) - 0.5) * rounds * 2.6 * r; line.append(c + np.outer(Y[:, 0], e) + np.outer(Y[:, 1], t0) + np.outer(off, n))
        L = np.concatenate(line); wood = s.shell(L, low); still = s.done(L); e = unit(e * math.cos(lean) + out * math.sin(lean)); x = unit(unit(L[1] - L[0]) + unit(L[-1] - L[-2])); x = unit(x - e * (x @ e)); y = np.cross(e, x)
        m = (L[0] + L[-1]) / 2; hit = wood.ray_cast(Vector(m + e * 0.10), Vector(-e), 0.5)[0]; p = np.array(hit) if hit else m
        a, b = p + e * r * 1.2 + x * r * 7, p + e * r * 1.2 - x * r * 7; L = L[3:-3]; far = np.linalg.norm(L[0] - a) + np.linalg.norm(L[-1] - b) > np.linalg.norm(L[0] - b) + np.linalg.norm(L[-1] - a); a, b = (b, a) if far else (a, b); X = np.r_[[a], L, [b]]
        for h, steps, mu, T_ in ((2.6, 420, 0.03, 0.9), (1.5, 260, 0.06, 0.8)): X = settle([X], r, wood, steps=steps, T=T_, stiff=0.03, mu=mu, h=h, hold=1, still=still)[0]
        k = p + e * r * 2.45; A, B = [k + (o * r) @ np.array([x, y, e]) for o in reef()]; A, B = (A, B) if np.linalg.norm(A[0] - X[-1]) + np.linalg.norm(B[0] - X[0]) <= np.linalg.norm(A[0] - X[0]) + np.linalg.norm(B[0] - X[-1]) else (B, A)
        cut = lambda K_: K_[int(np.argmax(np.linalg.norm(K_ - k, axis=1) < 7.5 * r)):]; A, B = cut(A), cut(B); trim = lambda Z, end: Z[int(np.argmax(np.linalg.norm(Z - end, axis=1) > 2.0 * r)):] if np.linalg.norm(Z[0] - end) < 6 * r else Z
        X = trim(X, B[0]); X = trim(X[::-1], A[0])[::-1]; X = settle([np.r_[B[::-1], spaced([B[0], X[0]], r)[1:-1], X, spaced([X[-1], A[0]], r)[1:-1], A]], r, wood, steps=200, T=0.6, stiff=0.03, mu=0.25, still=still)[0]
        end = lambda Z: int(np.argmax(np.linalg.norm(Z - Z[0], axis=1) > 8.0 * r)); i, j = end(X), end(X[::-1]); body = X[i + 5:len(X) - j - 5]; body = body if still is None else np.r_[body, still]; ends = []
        for l, m, sd in ((tails[0], X[:i + 3][::-1], 0), (tails[1], X[len(X) - j - 3:], 1)): t = unit(m[2] - m[0]); ends.append(s.tail(np.r_[m[:3], spaced([m[2], m[2] + t * l], r)[1:]], r, wood, body, s.r.randint(999), away=e))
        s.lay(eased(np.r_[ends[0][::-1][:-1], X[i + 2:len(X) - j - 2], ends[1][1:]], r, 2), r)
        Z = s.lines[-1]['P']; D = np.diff(Z, axis=0); l = np.linalg.norm(D, axis=1); near = np.array([wood.find_nearest(Vector(z))[3] for z in Z]) / r; k = int(near.argmin())
        return dict(through_wood=sum(wood.ray_cast(Vector(a), Vector(b), c)[0] is not None for a, b, c in zip(Z, D, l)), nearest=round(float(near[k]), 2), at=Z[k].round(3).tolist(), under=round(float((near < 0.7).mean()), 3))      # nearest: 1 = lies on the wood; under = share of the rope that is pressed in deeper than a third of its radius

    def mesh(s, lod):
        """as a level of ch_wood: vertices, faces, uvs, material numbers, corner normals. The rope picture has 8 strands across, one turn every 7 cm"""
        for l in s.lines: l['off'] = (0.0, 0.0)
        V, F, U, M, N = s.rope_mesh(lod); return V, F, U * (0.75, 13.2 * max(l['r'] for l in s.lines) / 0.07), M, N


def joined(a, b): k = len(a[0]); return tuple(np.concatenate([np.asarray(p), np.asarray(q) + (k if c == 1 else 0)]) for c, (p, q) in enumerate(zip(a[:5], b)))
